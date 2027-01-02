"""Yantra Estudio (etapa 1): el arreglo del tema en una línea de tiempo y su reproductor.

El Estudio se abre en el navegador del PC (`/estudio`); la Raspberry toca. Mientras el modo
Estudio está prendido, el motor no genera: cada pulso del reloj toca lo que dice el arreglo.

El arreglo (estudio.json, junto al config):
- `partes`: [{nombre, compases, tipo}] copiadas del tema (la regla de arriba).
- `pistas`: [{id, nombre, salida, canal, color, mute, solo}] — a qué máquina va cada pista.
- `clips`: {id: {nombre, origen, compases, notas: [[tick, nota, velocidad, duración], …]}}
  Las notas van en pulsos (24 por negra, 96 por compás), ya en la octava de la máquina.
- `regiones`: [{id, pista, clip, desde, pasos, recorte, transponer, calla_fin, silencios}] — en pasos
  (semicorcheas): dónde empieza, cuánto dura y cuántos pasos del clip se salta al inicio (recortar).
  Si la región es más larga que el clip, el clip se repite.
- `loop`: {activo, desde, hasta} en compases (hasta = exclusivo) · `desde`: compás donde parte el Play.

Los clips se capturan simulando el motor (como `formacion.tocar`): lo que toca una secuencia,
el bajo o los pads de una parte del tema, nota por nota, con su seed.
"""

import bisect
import collections
import copy
import functools
import json
import math
import logging
import os
import threading
import time
from pathlib import Path

from . import kit_mc, delay_circuit, fx_circuit
from . import conjunto, conversacion, guia
from . import bajo as motor_bajo, beats, filtro_grupal, fin_frase, forma, mezcla as dj, microfreak, modulacion, shrub_modulo
from . import goapsy
from . import td3
from .patches_circuit import Reposo

log = logging.getLogger("goa.estudio")

TICKS_POR_COMPAS = 96
PASOS = 16                 # pasos (semicorcheas) por compás
TICKS_PASO = 6
MAX_COMPASES_CLIP = 256   # una escena del Taller puede durar lo que su parte (hasta 256)
MAX_REGIONES = 2000
MAX_CLIPS = 500
COLORES = ["#b9a6ff", "#8fb8ff", "#f0a46b", "#7fd1c0", "#d9c27a", "#e58fb8", "#a7adc2", "#c7e07f"]

_RUTA = Path(os.environ.get("GOA_ESTUDIO") or "estudio.json")


def ubicar(carpeta):
    """estudio.json vive junto al config.toml (como la biblioteca y las estructuras)."""
    global _RUTA
    if not os.environ.get("GOA_ESTUDIO"):
        _RUTA = Path(carpeta) / "estudio.json"


def ruta():
    return _RUTA


# --- El arreglo ---

OBERTURA = (("cuerdas", "Cuerdas"), ("cuernos", "Cuernos"), ("coro", "Coro"), ("percusion", "Percusión"))


def motores_de(cfg, con_looper=False):
    """Los motores de Yantra que el Estudio conoce: [(id, nombre, salida, canal, tipo)].
    tipo «notas» se captura como clip; «looper» (la pista Looper de la MC-101) va por slots."""
    res = []
    for i, s in enumerate(cfg.get("secuencia", [])):
        res.append((f"sec{i}", f"Secuencia {s.get('nombre', i + 1)}", s["salida"], int(s["canal"]), "notas"))
    for k, nombre in (("bajo", "Bajo"), ("pads", "Pads"), ("llamada", "Diálogo · llamada"),
                      ("respuesta", "Diálogo · respuesta"), ("fx", "FX"), ("texturas", "Texturas")):
        if k in cfg and cfg[k].get("salida") and cfg[k].get("canal"):
            res.append((k, nombre, cfg[k]["salida"], int(cfg[k]["canal"]), "notas"))
    ob = cfg.get("obertura") or {}
    if ob.get("salida"):
        for k, nombre in OBERTURA:
            if ob.get(f"canal_{k}"):
                res.append((f"obertura:{k}", f"Obertura · {nombre}", ob["salida"], int(ob[f"canal_{k}"]), "notas"))
    lp = cfg.get("looper") or {}
    if con_looper and lp.get("salida"):
        res.append(("looper", "Looper", lp["salida"], int(lp.get("canal", 4)), "looper"))
    bt = cfg.get("bateria") or {}
    if con_looper and bt.get("salida"):
        res.append(("bateria", "Batería (Circuit)", bt["salida"], int(bt.get("canal", 10)), "bateria"))
    return res


def partes_de(cfg):
    return [{"nombre": p.get("nombre", f"Parte {i + 1}"), "compases": int(p.get("compases", 16)),
             "tipo": p.get("tipo", "")} for i, p in enumerate(cfg.get("parte", []))] or \
        [{"nombre": f"Parte {i + 1}", "compases": 16, "tipo": ""} for i in range(8)]


PAPELES_DRUM = ("bombo", "caja", "hat", "capa")
PAPELES_SAMPLE = ("bombo", "caja", "hat", "capa", "fx", "rise", "otro")
MAX_SLOTS = 8
NOTA_SLOT = 36          # en una pista de samples, la nota 36 + k es el slot k


def nuevo(cfg):
    """Un arreglo vacío con una pista por motor y las partes del tema."""
    pistas = []
    principales = {"bajo", "pads", "looper", "bateria"}
    for k, (mid, nombre, salida, canal, tipo) in enumerate(motores_de(cfg, con_looper=True)):
        if mid.startswith("sec") or mid in principales:
            pistas.append({"id": mid, "nombre": nombre, "salida": salida, "canal": canal, "tipo": tipo,
                           "color": COLORES[k % len(COLORES)], "mute": False, "solo": False, "calla_antes": 0})
            if mid == "pads":
                pistas[-1]["vivo"] = True   # el pad toca en vivo la armonía (como en la app)
            if tipo == "bateria":
                bt = cfg.get("bateria") or {}
                pistas[-1]["samples"] = [int(bt.get(f"sample_d{d}", -1)) for d in (1, 2, 3, 4)]
    m = cfg.get("musica", {})
    tema = validar_tema({"nombre": (cfg.get("cancion") or {}).get("nombre") or "Tema", "tonica": m.get("tonica", "F"),
                         "escala": m.get("escala", "frigio"), "bpm": 140})
    partes = partes_de(cfg)
    total = sum(p["compases"] for p in partes)
    armonia = [validar_bloque({"desde": 0, "compases": total, "progresion": (cfg.get("pads") or {}).get("progresion", "i_bII"),
                               "cada": 2, "junto": True}, tema)]
    return {"version": 1, "activo": False, "tema": tema, "armonia": armonia, "partes": partes, "pistas": pistas,
            "clips": {}, "regiones": [], "loop": {"activo": False, "desde": 0, "hasta": 16}, "desde": 0}


def tema_nuevo(cfg, nombre, tonica, escala, bpm, plantilla=None, partes=8, compases=16, seed=None):
    """Un tema desde cero: partes de una plantilla (o N partes iguales), una pista por motor
    principal y un solo bloque de armonía con la tónica y la escala elegidas."""
    from . import plantillas, plantillas_estudio
    base = nuevo(cfg)
    tema = validar_tema({"nombre": nombre, "tonica": tonica, "escala": escala, "bpm": bpm})
    vestida = plantilla in plantillas_estudio.PLANTILLAS
    if vestida:
        import random
        c = plantillas_estudio.componer(plantilla, base["pistas"], _escalas()[tema["escala"]],
                                        random.randrange(10 ** 6) if seed is None else seed)
        lista = c.pop("partes")
        base.update(c)
        base["energia_suena"] = True
    elif plantilla:
        lista = [{"nombre": p["nombre"], "compases": p["compases"], "tipo": p.get("tipo", ""),
                  "energia": round((p.get("energia", 0.5) + p.get("energia_fin", p.get("energia", 0.5))) / 2, 2)}
                 for p in plantillas.partes_de(plantilla)]
    else:
        lista = [{"nombre": f"Parte {i + 1}", "compases": compases, "tipo": ""} for i in range(partes)]
    total = sum(p["compases"] for p in lista)
    armonia = [dict(b, junto=True) for b in (base["armonia"] if vestida else [{"desde": 0, "compases": total}])]
    return validar(dict(base, tema=tema, partes=lista, armonia=armonia, activo=False))


# --- Temas guardados (estudio_temas/ junto al config) ---

def _carpeta_temas():
    c = _RUTA.parent / "estudio_temas"
    c.mkdir(exist_ok=True)
    return c


def _archivo_tema(nombre):
    import re
    limpio = re.sub(r"[^\w\- ]", "", str(nombre)).strip()[:48] or "Tema"
    return _carpeta_temas() / f"{limpio}.json"


def archivos_de_temas():
    return sorted(_carpeta_temas().glob("*.json"))


def temas():
    res = []
    for f in sorted(_carpeta_temas().glob("*.json")):
        try:
            a = json.loads(f.read_text(encoding="utf-8"))
            t = a.get("tema") or {}
            res.append({"archivo": f.stem, "nombre": t.get("nombre", f.stem), "tonica": t.get("tonica"), "escala": t.get("escala"),
                        "bpm": t.get("bpm"), "compases": sum(p.get("compases", 0) for p in a.get("partes", [])),
                        "fecha": int(f.stat().st_mtime)})
        except (OSError, ValueError):
            continue
    return res


def guardar_tema(arreglo, nombre=None):
    a = dict(arreglo, activo=False)
    if nombre:
        a["tema"] = dict(a["tema"], nombre=str(nombre)[:48])
    f = _archivo_tema(a["tema"]["nombre"])
    f.write_text(json.dumps(a, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return f.stem


def abrir_tema(archivo):
    f = _archivo_tema(archivo)
    if not f.exists():
        raise ValueError("Ese tema no existe")
    return validar(json.loads(f.read_text(encoding="utf-8")))


def _num(x, defecto, minimo=None, maximo=None, tipo=int):
    try:
        v = tipo(x)
    except (TypeError, ValueError):
        v = defecto
    if minimo is not None:
        v = max(minimo, v)
    if maximo is not None:
        v = min(maximo, v)
    return v


def validar(datos, salidas_validas=None):
    """Limpia un arreglo que llega de la app (nunca confiar en lo que llega). Un dato con un formato
    que no se esperaba da un ValueError claro (la app lo muestra) en vez de un error de Python."""
    try:
        return _validar(datos, salidas_validas)
    except (TypeError, KeyError, AttributeError, IndexError) as e:
        log.exception("Arreglo con un dato raro")
        raise ValueError(f"El tema trae un dato con un formato raro ({type(e).__name__}: {e}); no se guardó. Avísale a Claude con este texto") from e


def validar_cria(c):
    """Opciones de «Rellenar tramo», del Taller (goa/web/criar.js)."""
    c = c if isinstance(c, dict) else {}
    return {"seed": _num(c.get("seed"), 1, 0, 65535), "reservar": [str(x)[:24] for x in (c.get("reservar") or [])[:32]],
            "octava": bool(c.get("octava")), "sin_final": bool(c.get("sin_final")), "vaciar": bool(c.get("vaciar")),
            "intruso": bool(c.get("intruso"))}


def _validar(datos, salidas_validas=None):
    if not isinstance(datos, dict):
        raise ValueError("El arreglo tiene que ser un objeto")
    partes = []
    for p in (datos.get("partes") or [])[:64]:
        partes.append({"nombre": str(p.get("nombre", ""))[:32], "compases": _num(p.get("compases"), 16, 1, 256),
                       "tipo": str(p.get("tipo", ""))[:16], "energia": _num(p.get("energia"), 0.5, 0.0, 1.0, float)})
        if p.get("escena"):
            partes[-1]["escena"] = str(p["escena"])[:24]      # la escena del Taller que arma esta parte
        if p.get("punto"):
            partes[-1]["punto"] = _num(p.get("punto"), 0, 0, 3)   # ★1, ★2, ★3: las escenas que se componen a mano
        if str(p.get("delay")) in delay_circuit.PRESETS:
            partes[-1]["delay"] = str(p["delay"])      # delay propio de la parte (si no, el del tema)
        fx = p.get("fx") if isinstance(p.get("fx"), dict) else {}
        fx = {k: v for k, v in ((k, _num(fx.get(k), -1, -1, m)) for k, m in fx_circuit.CLAVES.items()) if v >= 0}
        if fx:
            partes[-1]["fx"] = fx      # efectos de sinte propios de la escena (encima de los del tema)
        pedal = validar_pedal(p.get("stomp"))
        if pedal:
            partes[-1]["stomp"] = pedal      # el pedal Zoom en esta escena (si no, el del tema)
        cr = p.get("cria")
        if isinstance(cr, dict):      # rellenada desde la ★ (Taller): su seed y su candado
            partes[-1]["cria"] = {"seed": _num(cr.get("seed"), 0, 0, 65535), "candado": bool(cr.get("candado"))}
    pistas, ids = [], set()
    for p in (datos.get("pistas") or [])[:32]:
        pid = str(p.get("id", ""))[:24] or f"p{len(pistas)}"
        if pid in ids:
            continue
        ids.add(pid)
        salida = str(p.get("salida", ""))[:40]
        if salidas_validas is not None and salida not in salidas_validas:
            raise ValueError(f"La pista {p.get('nombre', pid)} va a una salida que no existe: {salida}")
        pistas.append({"id": pid, "nombre": str(p.get("nombre", pid))[:40], "salida": salida,
                       "canal": _num(p.get("canal"), 1, 1, 16), "color": str(p.get("color", "#b9a6ff"))[:16],
                       "mute": bool(p.get("mute")), "solo": bool(p.get("solo")),
                       "tipo": p.get("tipo") if p.get("tipo") in ("looper", "bateria", "samples", "kit") else "notas",
                       "nivel": _num(p.get("nivel"), 100, 0, 127),
                       "calla_antes": _num(p.get("calla_antes"), 0, 0, 16),
                       "fin": fin_frase.validar_capa(p.get("fin"), p.get("resolver"))})
        mezcla = p.get("mezcla_drum")
        if p.get("tipo") in ("kit", "bateria") and isinstance(mezcla, dict):
            niveles = {str(n): _num(mezcla[str(n)], 100, 0, 150) for n in range(128) if str(n) in mezcla}
            if niveles:
                pistas[-1]["mezcla_drum"] = niveles
        pistas[-1]["rec"] = bool(p.get("rec"))
        sc = p.get("sidechain") if isinstance(p.get("sidechain"), dict) else {}
        pistas[-1]["sidechain"] = {"on": bool(sc.get("on", False)), "fuente": str(sc.get("fuente") or "")[:24],
                                   "profundidad": _num(sc.get("profundidad"), 60, 0, 100), "recuperacion": _num(sc.get("recuperacion"), 4, 1, 32)}
        if pid == "pads" and pistas[-1]["tipo"] == "notas":
            pistas[-1]["vivo"] = bool(p.get("vivo"))   # el pad toca en vivo la fila Armonía (sin clips)
        pistas[-1]["patches"] = validar_patches(p.get("patches"))
        pistas[-1]["auto"] = validar_auto(p.get("auto"))
        pistas[-1]["mod"] = modulacion.validar(p.get("mod"))
        if p.get("freak"):
            pistas[-1]["freak"] = True      # esta pista suena en la MicroFreak (aunque salga por el dongle)
        if p.get("fm1"):
            pistas[-1]["fm1"] = True        # y esta en la FM-1
        if p.get("comparte") and str(p["comparte"]) != pid:
            pistas[-1]["comparte"] = str(p["comparte"])[:24]      # otra secuencia de la misma máquina: tocan por turnos (goa/obra.py)
        if pistas[-1]["tipo"] == "samples":
            slots = []
            for x in (p.get("slots") or [])[:MAX_SLOTS]:
                if not isinstance(x, dict):
                    continue
                slots.append({"muestra": str(x.get("muestra") or "")[:64],
                              "papel": x.get("papel") if x.get("papel") in PAPELES_SAMPLE else "fx",
                              "lado": x.get("lado") if x.get("lado") in ("ambos", "izq", "der") else "ambos"})
            pistas[-1]["slots"] = slots
        if pistas[-1]["tipo"] == "kit":
            pistas[-1]["filas"] = validar_filas_kit(p.get("filas"))
            golpes = validar_golpes(p.get("golpes"), kit=True)
            if golpes:
                pistas[-1]["golpes"] = golpes
        if pistas[-1]["tipo"] == "bateria":
            smp = (list(p.get("samples") or []) + [-1] * 4)[:4]
            pap = (list(p.get("papeles") or []) + [""] * 4)[:4]
            pistas[-1]["samples"] = [_num(x, -1, -1, 63) for x in smp]
            pistas[-1]["papeles"] = [x if x in PAPELES_DRUM else PAPELES_DRUM[k] for k, x in enumerate(pap)]
            golpes = validar_golpes(p.get("golpes"))
            if golpes:
                pistas[-1]["golpes"] = golpes
    clips = {}
    for cid, c in list((datos.get("clips") or {}).items())[:MAX_CLIPS]:
        compases = _num(c.get("compases"), 1, 1, MAX_COMPASES_CLIP)
        notas = []
        for n in (c.get("notas") or [])[:compases * 96]:
            if not isinstance(n, (list, tuple)) or len(n) < 4:
                continue
            t, nota, vel, dur = (_num(n[0], 0, 0, compases * TICKS_POR_COMPAS - 1), _num(n[1], 60, 0, 127),
                                 _num(n[2], 100, 1, 127), _num(n[3], 6, 1, compases * TICKS_POR_COMPAS))
            notas.append([t, nota, vel, dur])
        notas.sort()
        origen = str(c.get("origen", ""))[:80]
        clips[str(cid)[:24]] = {"nombre": str(c.get("nombre", cid))[:48], "origen": origen,
                                "motor": str(c.get("motor") or origen.split("@")[0])[:24],
                                "parte": str(c.get("parte", ""))[:32], "estilo": str(c.get("estilo", ""))[:24],
                                "seed": str(c.get("seed", ""))[:24], "fav": bool(c.get("fav")),
                                "familia": str(c.get("familia") or "")[:24],
                                "contexto": validar_contexto(c.get("contexto")),
                                "compases": compases, "notas": notas}
        mods = validar_mods(c.get("mods"))
        if mods:
            clips[str(cid)[:24]]["mods"] = mods
        if isinstance(c.get("modula"), dict) and c["modula"].get("filas"):
            clips[str(cid)[:24]]["modula"] = modulacion.validar(c["modula"])      # LFO y matriz de la escena (Taller)
        fk = microfreak.validar(c.get("freak"))
        if fk and fk["tipo"] not in microfreak.DE_FX:
            clips[str(cid)[:24]]["freak"] = fk      # su parche de la MicroFreak
        fm = shrub_modulo.validar(c.get("shrub"))
        if fm:
            clips[str(cid)[:24]]["shrub"] = fm      # y el de la FM-1
        gen = c.get("gen")
        if isinstance(gen, dict) and isinstance(gen.get("ajustes"), dict):
            # Con qué se generó (motor y ajustes, con su seed): para rehacerlo igual si cambia la armonía.
            aj = {str(k)[:24]: v for k, v in list(gen["ajustes"].items())[:40]
                  if isinstance(v, (str, int, float, bool)) and not (isinstance(v, str) and len(v) > 60)}
            clips[str(cid)[:24]]["gen"] = {"motor": str(gen.get("motor") or "")[:24], "ajustes": aj}
        tarjetas = validar_tarjetas(c.get("tarjetas"), compases * TICKS_POR_COMPAS)
        if tarjetas:
            clips[str(cid)[:24]]["tarjetas"] = tarjetas
        if isinstance(c.get("celulas"), list):
            # Explorador de mutaciones: de dónde salió cada compás (Madre, M3, M3.1…) y su transposición.
            clips[str(cid)[:24]]["celulas"] = [{"etq": str((x or {}).get("etq", ""))[:20], "tr": _num((x or {}).get("tr"), 0, -48, 48),
                                                "u": (x or {}).get("u") if (x or {}).get("u") in ("gr", "st", "oct") else "gr"}
                                               for x in c["celulas"][:MAX_COMPASES_CLIP]]
    regiones = []
    tipos = {p["id"]: p["tipo"] for p in pistas}
    for r in (datos.get("regiones") or [])[:MAX_REGIONES]:
        if str(r.get("pista")) not in ids:
            continue
        if tipos[str(r["pista"])] == "looper":
            # Una región del Looper: qué slot (1-16) suena de `desde` a `desde + pasos`.
            regiones.append({"id": str(r.get("id", f"r{len(regiones)}"))[:24], "pista": str(r["pista"]), "clip": "",
                             "slot": _num(r.get("slot"), 1, 1, 16),
                             "desde": _num(r.get("desde"), 0, 0, 4096 * PASOS) // PASOS * PASOS,   # en el uno
                             "pasos": max(PASOS, _num(r.get("pasos"), PASOS, PASOS, 1024 * PASOS) // PASOS * PASOS),
                             "recorte": 0, "transponer": 0,
                             "calla_fin": 0, "silencios": []})
            continue
        if str(r.get("clip")) not in clips:
            continue
        # En pasos (semicorcheas): `desde` dónde empieza, `pasos` cuánto dura y `recorte` cuántos
        # pasos del clip se saltan al inicio (recortar por la izquierda). Las regiones de la 0.171
        # venían en compases (`inicio`, `largo`).
        if "desde" in r:
            desde, pasos = _num(r.get("desde"), 0, 0, 4096 * PASOS), _num(r.get("pasos"), PASOS, 1, 1024 * PASOS)
        else:
            desde, pasos = _num(r.get("inicio"), 0, 0, 4096) * PASOS, _num(r.get("largo"), 1, 1, 1024) * PASOS
        vuelta = clips[str(r["clip"])]["compases"] * PASOS
        silencios = []
        for z in (r.get("silencios") or [])[:64]:
            if isinstance(z, (list, tuple)) and len(z) == 2:
                a, b = _num(z[0], 0, 0, pasos), _num(z[1], 0, 0, pasos)
                if b > a:
                    silencios.append([a, b])
        regiones.append({"id": str(r.get("id", f"r{len(regiones)}"))[:24], "pista": str(r["pista"]),
                         "clip": str(r["clip"]), "desde": desde, "pasos": pasos,
                         "recorte": _num(r.get("recorte"), 0, -100000, 100000) % vuelta,
                         "transponer": _num(r.get("transponer"), 0, -24, 24), "sigue": r.get("sigue", True) is not False, "inactiva": bool(r.get("inactiva")),
                         "calla_fin": _num(r.get("calla_fin"), 0, 0, 64), "silencios": sorted(silencios)})
    tema = validar_tema(datos.get("tema") or {})
    del_tema = validar_armonia_tema(datos.get("armonia_tema"), tema) if isinstance(datos.get("armonia_tema"), dict) else None
    armonia = validar_armonia(datos.get("armonia"), tema, sum(p["compases"] for p in partes) or 128, del_tema)
    crudos = datos.get("armonia") if isinstance(datos.get("armonia"), list) else []
    armonia, viejos = limpiar_recorrido_viejo(crudos, armonia, tema)
    lp = datos.get("loop") or {}
    desde = _num(lp.get("desde"), 0, 0, 4096)
    loop = {"activo": bool(lp.get("activo")), "desde": desde, "hasta": _num(lp.get("hasta"), desde + 8, desde + 1, 4097)}
    return {"version": 1, "activo": bool(datos.get("activo")), "tema": tema, "armonia": armonia, "partes": partes,
            "tonica": validar_tonica(datos.get("tonica"), sum(p["compases"] for p in partes) or 128),
            "mezcla": dj.validar(datos, sum(p["compases"] for p in partes) or 128),
            **({"freak_fx": fx_mf} if (fx_mf := microfreak.validar_fx(datos.get("freak_fx"), sum(p["compases"] for p in partes) or 128)) else {}),
            **({"conv": cv} if (cv := conversacion.validar_zonas(datos.get("conv"), {p["id"] for p in pistas}, sum(p["compases"] for p in partes) or 128)) else {}),
            "energia_suena": bool(datos.get("energia_suena")),   # los temas de antes suenan igual hasta activarla
            "cria": validar_cria(datos.get("cria")),
            # Sin «reposo» guardado (0.237 y antes) pasa al knob FILTER (CC 80, neutro 64).
            "filtro_bajo_cc": _num(datos.get("filtro_bajo_cc"), 80, 1, 95) if "filtro_bajo_reposo" in datos else 80,
            "filtro_bajo_reposo": datos["filtro_bajo_reposo"] if datos.get("filtro_bajo_reposo") in (0, 64, 127) else 64,
            "filtro_bajo": ({"salida": str(datos["filtro_bajo"]["salida"])[:64], "canal": _num(datos["filtro_bajo"].get("canal"), 1, 1, 16)}
                            if isinstance(datos.get("filtro_bajo"), dict) and datos["filtro_bajo"].get("salida") else None),

            "pistas": pistas, "clips": clips, "regiones": regiones, "loop": loop, "desde": _num(datos.get("desde"), 0, 0, 4096),
            "aprender": validar_aprender(datos.get("aprender"), {p["id"] for p in pistas}), "rev": _num(datos.get("rev"), 0, 0, 10 ** 9),
            "banco": str(datos.get("banco") or "")[:60],
            "transiciones": [t for t in validar_transiciones(datos.get("transiciones"), {p["id"] for p in pistas})
                             if not (viejos and t["id"].startswith("rec"))],
            "fines": fin_frase.validar_zonas(datos.get("fines"), {p["id"] for p in pistas}),
            **({"armonia_tema": del_tema} if del_tema else {}),
            **_validar_obra(datos.get("obra"), pistas),
            **({"taller": _validar_taller(datos.get("taller"), partes)} if isinstance(datos.get("taller"), dict) else {})}


def _validar_obra(o, pistas):
    """La idea del tema en «Una pantalla» (goa/obra.py): viaja dentro del arreglo, así se guarda, se abre y se respalda con él."""
    if not isinstance(o, dict):
        return {}
    from . import obra
    limpia = obra.validar(o, pistas)
    if o.get("huella"):
        limpia["huella"] = str(o["huella"])[:32]
    return {"obra": limpia}


def _validar_taller(taller, partes):
    """El estado de cada escena del Taller (lo que hace falta para rehacerla): {id: objeto}. Solo las que
    siguen en alguna parte, y con un tope de tamaño (es configuración, no notas)."""
    import json
    vivas = {p.get("escena") for p in partes if p.get("escena")}
    res = {}
    favs = taller.get("_favs")
    if isinstance(favs, list):   # ★ Mis ideas del Taller (de todo el tema, no de una escena)
        try:
            if len(json.dumps(favs)) <= 300_000:
                res["_favs"] = json.loads(json.dumps(favs[:200]))
        except (TypeError, ValueError):
            pass
    for k, v in list(taller.items())[:64]:
        k = str(k)[:24]
        if k in vivas and isinstance(v, dict):
            try:
                if len(json.dumps(v)) <= 600_000:
                    res[k] = json.loads(json.dumps(v))
            except (TypeError, ValueError):
                continue
    return res


# --- Transiciones: un bloque sobre una zona del tema que abre el hueco (callan el bajo y la batería
# principal), mete el fill con el crash en el uno y suma FX, un sinte y el filtro. Todo sale de la
# receta y la seed al tocar (como las tarjetas, no destructivo): se mueve, se copia y se varía entero.
RECETAS = {
    "redoble_crash": "Redoble y crash: fill de 1 compás y en el uno el crash con el bombo",
    "corte_seco": "Corte seco: todo calla y entra el crash con el bombo en el uno",
    "rise_largo": "Rise largo: el redoble acelera, el filtro sube y el sinte crece",
    "drop": "Drop: silencio total y entra todo de golpe en el uno",
    "respiro": "Respiro: sin batería; el FX y el sinte llevan al uno",
}
MODOS_SINTE = ("swell", "stutter", "nota_larga")
FORMAS_FILTRO = ("sube", "cierra_abre")
CUANDO_FX = ("empieza", "ultimo", "uno")
CAPAS_T = ("bateria", "fx", "sinte", "filtro", "voces", "densidad", "pivote")   # las que llevan candado (su seed queda fija)


def _capa(d, ids, **defecto):
    d = d if isinstance(d, dict) else {}
    res = {"on": bool(d.get("on", defecto.get("on", False))), "pista": str(d.get("pista") or "")[:24]}
    if res["pista"] not in ids:
        res["pista"] = ""
    for k, v in defecto.items():
        if k in ("on",):
            continue
        x = d.get(k, v)
        if isinstance(v, bool):
            res[k] = bool(x)
        elif isinstance(v, int):
            res[k] = _num(x, v, -1, 127)
        elif isinstance(v, tuple):
            res[k] = x if x in v else v[0]
        else:
            res[k] = str(x)[:24] if isinstance(x, str) else v
    return res


def limpiar_recorrido_viejo(crudos, armonia, tema):
    """0.228–0.229 escribían el recorrido dentro de los bloques y los cortaban. Si quedan marcas, devuelve cada
    bloque a como estaba (progresión, escala, tono) y junta los trozos iguales. (bloques, había marcas)"""
    def marcado(b):
        return isinstance(b, dict) and any(b.get(k) for k in ("centro", "anuncia", "prog_antes", "color"))
    if not any(map(marcado, crudos)):
        return armonia, False
    res = []
    for b in armonia:
        o = next((x for x in crudos if isinstance(x, dict) and _num(x.get("desde"), 0, 0, 4096) == b["desde"]), {})
        b = dict(b)
        if o.get("prog_antes"):
            modo, prog, acordes, giro = (str(o["prog_antes"]).split("|") + ["", "", "", ""])[:4]
            b.update(validar_bloque(dict(b, modo=modo, progresion=prog, acordes=acordes, giro=giro), tema))
        if o.get("color"):
            b["escala"] = tema["escala"]
        if o.get("anuncia") or o.get("prog_antes"):
            b["tono"] = 0
        u = res[-1] if res else None
        if u and {k: v for k, v in u.items() if k not in ("desde", "compases")} == {k: v for k, v in b.items() if k not in ("desde", "compases")}:
            u["compases"] += b["compases"]
        else:
            res.append(b)
    return res, True


def validar_transiciones(datos, ids):
    res = []
    for t in (datos if isinstance(datos, list) else [])[:128]:
        if not isinstance(t, dict):
            continue
        a = _num(t.get("desde"), 0, 0, 65536)
        b = _num(t.get("hasta"), a + 16, a + 1, 65536 + 256)
        voces = t.get("voces") if isinstance(t.get("voces"), dict) else {}
        lista = lambda k: [x for x in (voces.get(k) if isinstance(voces.get(k), list) else []) if x in ids][:16]   # noqa: E731
        dens = t.get("densidad") if isinstance(t.get("densidad"), dict) else {}
        piv = t.get("pivote") if isinstance(t.get("pivote"), dict) else {}
        res.append({
            "id": str(t.get("id") or f"x{len(res)}")[:16], "desde": a, "hasta": b,
            "receta": t.get("receta") if t.get("receta") in RECETAS else "redoble_crash",
            "seed": _num(t.get("seed"), 0, 0, 65535), "on": t.get("on", True) is not False,
            "hueco": [x for x in (t.get("hueco") if isinstance(t.get("hueco"), list) else []) if x in ids][:16],
            "bateria": {**_capa(t.get("bateria"), ids, on=True, fill="", crash=49, bombo=True),
                        **({"crash_en": t["bateria"]["crash_en"]} if isinstance(t.get("bateria"), dict) and t["bateria"].get("crash_en") in ids else {})},
            "fx": _capa(t.get("fx"), ids, nota=60, cuando=CUANDO_FX),
            "sinte": _capa(t.get("sinte"), ids, modo=MODOS_SINTE),
            "filtro": _capa(t.get("filtro"), ids, cc=74, forma=FORMAS_FILTRO, final=127),
            # Puente entre escenas muy distintas: quién sale, quién entra de a poco, quién sigue por encima del corte.
            "voces": {"on": bool(voces.get("on", False)), "sale": lista("sale"), "entra": lista("entra"),
                      "puente": voces.get("puente") if voces.get("puente") in ids else "",
                      "entra_compases": _num(voces.get("entra_compases"), 2, 1, 16)},
            # La densidad de una pista baja o sube hacia el objetivo (% de notas) a lo largo de la zona.
            "densidad": {"on": bool(dens.get("on", False)), "pista": dens.get("pista") if dens.get("pista") in ids else "",
                         "objetivo": _num(dens.get("objetivo"), 40, 0, 200)},
            # Nota larga en el último compás sobre la tónica de la escena que viene (b) o la que se va (a).
            "pivote": {"on": bool(piv.get("on", False)), "pista": piv.get("pista") if piv.get("pista") in ids else "",
                       "de": piv.get("de") if piv.get("de") in ("a", "b") else "b"},
            "candados": [k for k in (t.get("candados") if isinstance(t.get("candados"), list) else []) if k in CAPAS_T][:8],
            "semillas": {k: _num(v, 0, 0, 65535) for k, v in (t.get("semillas") if isinstance(t.get("semillas"), dict) else {}).items() if k in CAPAS_T},
        })
    return res


PISO_BAJO = 28      # E1 (41 Hz): más abajo la raíz del bajo casi no se oye


def validar_tonica(datos, total):
    """Los clips de la franja «Tónica»: en cada uno la casa cambia cada `cada` compases siguiendo `notas`
    (semitonos desde la tónica de la armonía; negativos bajan). Sin encimas: cada clip empieza donde termina el anterior
    o después. La armonía de abajo no se toca."""
    clips = [x for x in (datos if isinstance(datos, list) else [])[:64] if isinstance(x, dict)]
    res, fin = [], 0
    for x in sorted(clips, key=lambda x: _num(x.get("desde"), 0, 0, 4096)):
        desde = max(fin, _num(x.get("desde"), 0, 0, 4096))
        compases = _num(x.get("desde"), 0, 0, 4096) + _num(x.get("compases"), 16, 1, 1024) - desde
        notas = [_num(n, 0, -12, 12) for n in (x.get("notas") if isinstance(x.get("notas"), list) else [])[:32]]
        if compases < 1 or not notas:
            continue
        res.append({"id": str(x.get("id") or f"t{len(res)}")[:16], "desde": desde, "compases": compases, "notas": notas,
                    "cada": _num(x.get("cada"), 4, 1, 64), "fase": _num(x.get("fase"), 0, 0, 4096),
                    "modo": x["modo"] if x.get("modo") in ("transportar", "cambia") else "notas", **({"puente": False} if x.get("puente") is False else {}),
                    **_escalas_de(x, len(notas)),
                    "acordes": bool(x.get("acordes")), "anuncia": x.get("anuncia", True) is not False})
        fin = desde + compases
    return res


def _escalas_de(x, n):
    """La escala propia de cada tónica del recorrido («»: la de la armonía), solo donde todos cambian de tónica."""
    es = x.get("escalas") if isinstance(x.get("escalas"), list) and x.get("modo") == "cambia" else []
    es = [e if isinstance(e, str) and e in _escalas() else "" for e in es[:n]]
    return {"escalas": es + [""] * (n - len(es))} if any(es) else {}


def casas_por_compas(arreglo):
    """Por compás del tema: None o (clip de tónica, semitonos de la casa que toca, su escala o «» si es la de la armonía)."""
    res = []
    for x in arreglo.get("tonica") or []:
        while len(res) < x["desde"]:
            res.append(None)
        for k in range(x["compases"]):
            i = ((k + x.get("fase", 0)) // x["cada"]) % len(x["notas"])
            res.append((x, x["notas"][i], (x.get("escalas") or {i: ""})[i]))
    return res


def _casa(escala, semis, modo):
    """(grados, semitonos) con que se llega a la casa. Con «mismas notas» se cuenta en grados de la escala; una
    nota de fuera de la escala solo se puede alcanzar transportando."""
    iv = _escalas()[escala]
    if modo == "notas" and semis % 12 in iv:   # «transportar» y «cambia» mueven todo
        g = iv.index(semis % 12) - (len(iv) if semis < 0 else 0)
        return (g + len(iv) if g < -4 else g), 0     # el bajo no se hunde
    return 0, semis


def aplicar_delay(a, cfg, mensajes):
    """Al empezar cada parte, el delay de la Circuit que le toca (el suyo o el del tema)."""
    c = (cfg or {}).get("circuit") or {}
    destino = (c.get("salida", "Circuit"), int(c.get("canal_control", 16)) - 1)
    tema, x = a.get("tema") or {}, 0
    for cc, v in delay_circuit.envios(tema):
        mensajes.setdefault(0, []).append((destino[0], "control_change", destino[1], cc, v))
    for parte in a.get("partes") or []:
        propio = parte.get("delay")     # con preset propio, la parte no lleva los ajustes del tema
        valores = delay_circuit.valores_preset(propio) if propio else delay_circuit.valores_tema(tema)
        for numero, valor in delay_circuit.parametros(valores, (cfg or {}).get("delay_sync")):
            mensajes.setdefault(x, []).extend((destino[0], "control_change", destino[1], cc, v)
                                              for cc, v in delay_circuit.nrpn(numero, valor))
        x += parte["compases"] * TICKS_POR_COMPAS


def delay_en(a, cfg, pos):
    """Lo que el delay debe tener en el pulso `pos`: [(salida, canal, cc, valor)]. Se manda en cada Play,
    porque en la Circuit se puede haber pisado con un preset de la máquina."""
    mensajes = {}
    aplicar_delay(a, cfg, mensajes)
    envios, numeros = {}, {}
    for t in sorted(t for t in mensajes if t <= pos):
        lista = mensajes[t]
        for i, (salida, _tipo, canal, cc, v) in enumerate(lista):
            if cc == 99:          # un NRPN son tres CC seguidos: 99, 98 y 6
                numeros[lista[i + 1][4]] = [(salida, canal, c, x) for salida, _t, canal, c, x in lista[i:i + 3]]
            elif cc not in (98, 6):
                envios[cc] = (salida, canal, cc, v)
    return list(envios.values()) + [m for n in sorted(numeros) for m in numeros[n]]


def anunciar_cambios(a, eventos, pistas):
    """Antes de cada cambio de casa de un clip con `anuncia`: las tres últimas semicorcheas del bajo van al semitono
    vecino de la nota a la que llega y el acorde nuevo del pad entra un tiempo antes."""
    for c in cambios_de_casa(a):
        B = c * TICKS_POR_COMPAS
        for pid in ("bajo", "pads"):
            p = pistas.get(pid)
            if p is None or p.get("tipo") != "notas":
                continue
            suyo = lambda e: (e[0], e[1]) == (p["salida"], p["canal"] - 1)   # noqa: E731
            llegan = [t for t in eventos if B <= t < B + (TICKS_POR_COMPAS if pid == "bajo" else TICKS_PASO)
                      and any(suyo(e) for e in eventos[t])]
            if not llegan:
                continue
            if pid == "bajo":
                meta = next(e[2] for e in eventos[min(llegan)] if suyo(e))
                previas = [t for t in eventos if t < B and any(suyo(e) for e in eventos[t])]
                if not previas:
                    continue
                previa = next(e[2] for e in eventos[max(previas)] if suyo(e))
                paso = max(0, min(127, meta + (1 if meta < previa else -1)))
                for t in range(B - 3 * TICKS_PASO, B):
                    if t in eventos:
                        eventos[t] = [(e[0], e[1], paso, e[3], e[4]) if suyo(e) else e for e in eventos[t]]
                continue
            A = B - 4 * TICKS_PASO
            acorde = [(t - A, e) for t in llegan for e in eventos[t] if suyo(e)]
            for t in llegan:
                eventos[t] = [e for e in eventos[t] if not suyo(e)]
            for t in [t for t in eventos if t < B]:
                eventos[t] = [(e[0], e[1], e[2], e[3], min(e[4], A - t)) if suyo(e) else e
                              for e in eventos[t] if not (suyo(e) and t >= A)]
            for corrido, e in acorde:
                eventos.setdefault(A, []).append((e[0], e[1], e[2], e[3], e[4] + corrido))


def cambios_de_casa(a):
    """Los compases donde un clip con `anuncia` cambia de casa (también al entrar en él y al salir)."""
    casas = casas_por_compas(a)
    res = []
    for c in range(1, len(casas) + 1):
        antes, ahora = casas[c - 1], casas[c] if c < len(casas) else None
        if (antes[1:] if antes else (0, "")) != (ahora[1:] if ahora else (0, "")) and any(x and x[0].get("anuncia") for x in (antes, ahora)):
            res.append(c)
    return res


def fills_de_tonica(a, pistas):
    """Un fill de un compás antes de cada cambio anunciado, donde no hayas puesto ya una transición."""
    bateria = next((p for t in ("kit", "bateria") for p in pistas.values() if p.get("tipo") == t), None)
    if bateria is None:
        return []
    ocupados = {t["hasta"] for t in a.get("transiciones") or []}
    crash = next((f["nota"] for f in bateria.get("filas") or [] if "crash" in str(f.get("nombre", "")).lower()), -1)
    return validar_transiciones([{"id": f"ton{c}", "desde": c * PASOS - PASOS, "hasta": c * PASOS, "receta": "redoble_crash", "seed": c,
                                  "bateria": {"on": True, "pista": bateria["id"], "crash": crash, "bombo": True, "fill": ""}}
                                 for c in cambios_de_casa(a) if c * PASOS not in ocupados], set(pistas))


def aplicar_energia(a, eventos, pistas, hay_solo):
    """La energía de cada parte, al tocar (no cambia los clips). 50 % deja todo como está; más o menos sube o baja la
    fuerza de secuencias, bajo y batería (±25 %). En el beat: con 35 % o menos sale la capa, con 20 % o menos también
    la caja, y con 80 % o más entra la capa a contratiempo. El pad no se toca."""
    import bisect
    from .bateria import NOTAS as NOTAS_DRUM
    partes = a.get("partes") or []
    if not a.get("energia_suena") or not partes:
        return
    inicios, x = [], 0
    for parte in partes:
        inicios.append(x)
        x += parte["compases"] * TICKS_POR_COMPAS
    energia = lambda t: partes[bisect.bisect_right(inicios, t) - 1].get("energia", 0.5)   # noqa: E731
    papel_de = {}                        # (destino, nota) → papel (se pregunta por cada golpe)
    voces, papeles = set(), {}           # destinos con notas; destino de batería → {papel: nota}
    for p in pistas.values():
        if not p.get("salida") or p.get("mute") or (hay_solo and not p.get("solo")) or p["id"] == "pads":
            continue
        d = (p["salida"], p["canal"] - 1)
        if p.get("tipo") == "notas":
            voces.add(d)
        elif p.get("tipo") == "kit":
            for f in p.get("filas") or []:
                papeles.setdefault(d, {}).setdefault(f.get("papel"), set()).add(f["nota"])
        elif p.get("tipo") == "bateria":
            for k, papel in enumerate((p.get("papeles") or list(beats.PAPELES))[:4]):
                papeles.setdefault(d, {}).setdefault(papel, set()).add(NOTAS_DRUM[k + 1])
    for t in list(eventos):
        if t >= x:
            continue
        e, quedan = energia(t), []
        for ev in eventos[t]:
            d = (ev[0], ev[1])
            if d in papeles:
                clave = (d, ev[2])
                if clave not in papel_de:
                    papel_de[clave] = next((k for k, notas in papeles[d].items() if ev[2] in notas), None)
                papel = papel_de[clave]
                if (papel == "capa" and e <= 0.35) or (papel == "caja" and e <= 0.2):
                    continue
            if d in papeles or d in voces:
                ev = ev[:3] + (max(1, min(127, round(ev[3] * (1 + 0.5 * (e - 0.5))))), ev[4])
            quedan.append(ev)
        eventos[t] = quedan
    for d, por_papel in papeles.items():
        if not por_papel.get("capa") or not por_papel.get("bombo"):
            continue
        capa = min(por_papel["capa"])
        con_bombo = {t // TICKS_POR_COMPAS for t, xs in eventos.items() if any((v[0], v[1]) == d and v[2] in por_papel["bombo"] for v in xs)}
        for c in sorted(con_bombo):
            if c * TICKS_POR_COMPAS >= x or energia(c * TICKS_POR_COMPAS) < 0.8:
                continue
            for paso in (2, 6, 10, 14):              # el contratiempo, si ahí no hay ya una capa
                t = c * TICKS_POR_COMPAS + paso * TICKS_PASO
                if not any((v[0], v[1]) == d and v[2] in por_papel["capa"] for v in eventos.get(t, [])):
                    eventos.setdefault(t, []).append((d[0], d[1], capa, 84, TICKS_PASO))


def compases_del_bajo(a, pistas, suenan, bloques):
    """Los compases donde el bajo se mueve con los acordes: donde el bloque lo pide (`junto`, el pad guía) y en
    esa parte algún sinte los sigue. Si los sintes se quedan en la tónica, el bajo también: juntos o ninguno.
    `suenan`: [(pista, contexto, desde, hasta)] en compases."""
    sigue = [(d, h) for pid, ctx, d, h in suenan if ctx and not ctx.get("pura") and pid not in ("bajo", "pads")
             and (pistas.get(pid) or {}).get("tipo") == "notas" and not pistas[pid].get("mute")]
    res, x = set(), 0
    for p in a.get("partes", []):
        y = x + p["compases"]
        if any(d < y and h > x for d, h in sigue):
            res |= {c for c in range(x, min(y, len(bloques))) if (b := bloques[c]) is not None and b.get("junto")
                    and b["modo"] == "progresion" and b.get("guia", "pad") == "pad"}
        x = y
    return res


def bajo_en_armonia(eventos, pistas, armonia_en, generadas, bloques):
    """El bajo sale de la raíz solo si calza: si su nota queda a medio tono o en tritono de lo que tocan los sintes
    mientras suena, va a la raíz del acorde (o a su quinta, si la raíz también choca) en el mismo registro. Solo
    donde el bloque lo pide y solo en lo generado (`generadas`: {(pulso, nota)}): lo escrito a mano no se toca."""
    import bisect
    b = pistas.get("bajo")
    if b is None or not generadas:
        return
    propio = (b["salida"], b["canal"] - 1)
    voces = {(p["salida"], p["canal"] - 1) for i, p in pistas.items() if p.get("tipo") == "notas" and i not in ("bajo", "pads")} - {propio}
    otras = sorted((t, t + e[4], e[2]) for t, xs in eventos.items() for e in xs if (e[0], e[1]) in voces)
    inicios, largo = [o[0] for o in otras], max((o[1] - o[0] for o in otras), default=0)
    for t, n in generadas:
        c = t // TICKS_POR_COMPAS
        if c >= len(bloques) or not (bloques[c] or {}).get("junto"):
            continue
        arm = armonia_en(c)
        if arm is None or n % 12 == arm[1]:
            continue
        for k, e in enumerate(eventos.get(t, [])):
            if (e[0], e[1]) != propio or e[2] != n:
                continue
            cerca = otras[bisect.bisect_left(inicios, t - largo):bisect.bisect_left(inicios, t + e[4])]
            suenan = [m for x, y, m in cerca if y > t]

            def choca(x):
                return any((m - x) % 12 in (1, 6, 11) for m in suenan)
            if not choca(n):
                continue
            raiz = n - (n - arm[1]) % 12
            raiz = raiz + 12 if n - raiz > 6 else raiz
            quinta = raiz + 7
            firme = (quinta - arm[0]) % 12 in arm[2].intervalos
            eventos[t][k] = (e[0], e[1], quinta if choca(raiz) and firme and not choca(quinta) else raiz, e[3], e[4])


def aplicar_sidechain(eventos, pistas, hay_solo):
    """Sidechain por velocidad de nota (opcional por pista): cada golpe de bombo de la fuente baja la fuerza de las
    notas de la pista que vienen justo después, tanto más cuanto más fuerte es el golpe, y la fuerza vuelve en
    `recuperacion` pasos. Solo cambia la velocidad: no toca notas, tiempos ni duraciones."""
    import bisect
    for p in pistas.values():
        sc = p.get("sidechain") or {}
        fuente = pistas.get(sc.get("fuente"))
        if td3.es(p["salida"], p["canal"] - 1):   # en la TD-3 la fuerza solo decide el acento: bajarla los borra
            continue
        if not sc.get("on") or fuente is None or fuente is p or p.get("tipo") != "notas":
            continue
        if p.get("mute") or (hay_solo and not p.get("solo")):
            continue
        bombos = _notas_bombo(fuente)
        origen = (fuente["salida"], fuente["canal"] - 1)
        golpe = {}
        for t, xs in eventos.items():
            for e in xs:
                if (e[0], e[1]) == origen and e[2] in bombos and e[3] > 0:
                    golpe[t] = max(golpe.get(t, 0), e[3])
        if not golpe:
            continue
        tiempos = sorted(golpe)
        largo = sc["recuperacion"] * TICKS_PASO
        prof = sc["profundidad"] / 100.0
        propio = (p["salida"], p["canal"] - 1)
        for t in list(eventos):
            if not any((e[0], e[1]) == propio for e in eventos[t]):
                continue
            i = bisect.bisect_right(tiempos, t) - 1
            if i < 0 or t - tiempos[i] >= largo:
                continue
            baja = prof * (golpe[tiempos[i]] / 127.0) * (1 - (t - tiempos[i]) / largo) ** 2
            eventos[t] = [(e[0], e[1], e[2], max(1, int(e[3] * (1 - baja))), e[4]) if (e[0], e[1]) == propio else e for e in eventos[t]]


def _notas_bombo(fuente):
    """Las notas que son el bombo en la pista fuente: la fila «bombo» de un kit, el bombo de la Circuit, o cualquier
    nota si la pista es de sintes (un bombo tocado desde un clip)."""
    from .bateria import NOTAS as NOTAS_DRUM
    if fuente.get("tipo") == "kit":
        return {f["nota"] for f in fuente.get("filas") or [] if f.get("papel") == "bombo"}
    if fuente.get("tipo") == "bateria":
        pap = fuente.get("papeles") or list(beats.PAPELES)
        return {NOTAS_DRUM[pap.index("bombo") + 1]} if "bombo" in pap else set()
    return set(range(128))


def aplicar_transiciones(a, eventos, mensajes, pistas, hay_solo):
    """Las transiciones del tema sobre lo ya compilado (eventos y mensajes, en pulsos)."""
    import random
    from . import beats
    from .bateria import NOTAS as NOTAS_DRUM

    def suena(p):
        return p is not None and not p.get("mute") and not (hay_solo and not p.get("solo"))

    def de(p):
        return (p["salida"], p["canal"] - 1)

    for tr in a.get("transiciones") or []:
        if not tr.get("on", True):
            continue
        A, B = tr["desde"] * TICKS_PASO, tr["hasta"] * TICKS_PASO
        rng = random.Random(f"transicion:{tr['receta']}:{tr['seed']}")
        # Una capa con candado conserva su seed aunque cambies la de la transición.
        semilla = lambda k: tr["semillas"].get(k, tr["seed"]) if k in tr.get("candados", ()) else tr["seed"]   # noqa: E731
        puente = tr["voces"]["puente"] if tr["voces"]["on"] else ""
        # 1. El hueco: lo de esas pistas calla en la zona (y lo que venía sonando se corta al entrar).
        for pid in tr["hueco"]:
            if pid == puente:
                continue                 # la voz puente sigue sonando por encima del corte
            p = pistas.get(pid)
            if p is None:
                continue
            if p.get("tipo") == "looper":
                mensajes.setdefault(A, []).append((p["salida"], "control_change", p["canal"] - 1, 7, 0))
                mensajes.setdefault(B, []).append((p["salida"], "control_change", p["canal"] - 1, 7, p.get("nivel", 100)))
                continue
            sc = de(p)
            for t in list(eventos):
                if t >= B:
                    continue
                quedan = []
                for e in eventos[t]:
                    if (e[0], e[1]) == sc:
                        if A <= t < B:
                            continue
                        if t < A < t + e[4]:
                            e = (e[0], e[1], e[2], e[3], A - t)
                    quedan.append(e)
                eventos[t] = quedan
        # 2. Batería: el fill termina justo antes del uno; en el uno, el crash y el bombo.
        cb = tr["bateria"]
        p = pistas.get(cb["pista"])
        if cb["on"] and suena(p) and p.get("tipo") in ("bateria", "kit"):
            if p.get("tipo") == "kit":
                filas = [f for f in p.get("filas") or [] if f["papel"] in beats.PAPELES]
                papeles, notas_k = [f["papel"] for f in filas], [f["nota"] for f in filas]
            else:
                papeles, notas_k = p.get("papeles") or list(beats.PAPELES), None
            receta = tr["receta"]
            pasos = tr["hasta"] - tr["desde"]
            if receta not in ("corte_seco", "drop", "respiro") and papeles and any(x in ("bombo", "caja") for x in papeles):
                tipo = cb["fill"] if cb["fill"] in beats.FILLS else ("redoble" if receta == "rise_largo"
                                                                       else rng.choice(("redoble", "caja", "bombo", "bombo_caja")))
                largo = min(pasos, 64)
                for t, n, v, d in beats.fill(tipo, max(2, largo), f"{semilla('bateria')}", papeles, notas=notas_k):
                    eventos.setdefault(B - largo * TICKS_PASO + t, []).append((p["salida"], p["canal"] - 1, n, v, d))
            if p.get("tipo") == "kit":
                if cb["crash"] >= 0:
                    eventos.setdefault(B, []).append((p["salida"], p["canal"] - 1, cb["crash"], 124, TICKS_PASO * 4))
                bombo = next((f["nota"] for f in p.get("filas") or [] if f["papel"] == "bombo"), None)
            else:
                pap = p.get("papeles") or list(beats.PAPELES)
                bombo = NOTAS_DRUM[pap.index("bombo") + 1] if "bombo" in pap else None
                otro = pistas.get(cb.get("crash_en"))      # el fill en la Circuit, que no tiene crash: lo pone el kit de la MC-101
                if cb["crash"] >= 0 and otro is not None and otro.get("tipo") == "kit" and suena(otro):
                    eventos.setdefault(B, []).append((otro["salida"], otro["canal"] - 1, cb["crash"], 124, TICKS_PASO * 4))
            if cb["bombo"] and bombo is not None:
                eventos.setdefault(B, []).append((p["salida"], p["canal"] - 1, bombo, 120, 3))
        # 3. FX: una nota (un riser, un swell…) al empezar, en el último compás o en el uno.
        cf = tr["fx"]
        p = pistas.get(cf["pista"])
        if cf["on"] and suena(p) and p.get("salida"):
            t0 = A if cf["cuando"] == "empieza" else max(A, B - TICKS_POR_COMPAS) if cf["cuando"] == "ultimo" else B
            dur = (B - t0) if t0 < B else TICKS_POR_COMPAS
            eventos.setdefault(t0, []).append((p["salida"], p["canal"] - 1, max(0, cf["nota"]), 110, max(TICKS_PASO, dur)))
        # 4. Sinte: lo que toca esa pista en la zona crece (swell), se repite cada vez más rápido
        # (stutter), o suena una nota larga en la tónica que crece hacia el uno.
        cs = tr["sinte"]
        p = pistas.get(cs["pista"])
        if cs["on"] and suena(p) and p.get("salida"):
            sc = de(p)
            if cs["modo"] == "swell":
                for t in [t for t in eventos if A <= t < B]:
                    eventos[t] = [(e[0], e[1], e[2], max(1, min(127, int(e[3] * (0.35 + 0.65 * (t - A) / max(1, B - A))))), e[4])
                                  if (e[0], e[1]) == sc else e for e in eventos[t]]
            elif cs["modo"] == "stutter":
                ini = max(A, B - TICKS_POR_COMPAS // 2)
                antes = sorted((t, e) for t in eventos if t < ini for e in eventos[t] if (e[0], e[1]) == sc and t >= ini - TICKS_POR_COMPAS)
                if antes:
                    nota, vel = antes[-1][1][2], antes[-1][1][3]
                    for t in [t for t in eventos if ini <= t < B]:
                        eventos[t] = [e for e in eventos[t] if (e[0], e[1]) != sc]
                    t, paso = ini, 12
                    while t < B:
                        eventos.setdefault(t, []).append((sc[0], sc[1], nota, max(1, min(127, vel - 10 + (t - ini) * 30 // max(1, B - ini))), max(2, paso - 1)))
                        t += paso
                        paso = 12 if t < ini + 24 else 6 if t < ini + 36 else 3
            else:
                bq = (bloques_por_compas(a) or [None])
                b0 = bq[min(len(bq) - 1, tr["desde"] // PASOS)] if bq else None
                ton = (NOTAS.index(b0["tonica"]) + b0["tono"]) % 12 if b0 else NOTAS.index(a["tema"]["tonica"])
                for k in range(8):
                    t = A + (B - A) * k // 8
                    eventos.setdefault(t, []).append((sc[0], sc[1], 60 + ton, 50 + k * 10, (B - A) // 8))
        # 5. Filtro (CC): sube durante la zona, o se cierra y se abre de golpe en el uno.
        cl = tr["filtro"]
        p = pistas.get(cl["pista"])
        if cl["on"] and suena(p) and p.get("salida") and 0 <= cl["cc"] <= 127:
            for t in range(A, B, TICKS_PASO):
                x = (t - A) / max(1, B - A)
                tope = max(0, cl.get("final", 127))
                v = 10 + int((tope - 10) * x) if cl["forma"] == "sube" else tope - int((tope - 10) * x)
                mensajes.setdefault(t, []).append((p["salida"], "control_change", p["canal"] - 1, cl["cc"], v))
            # En el uno queda donde digas (127 = abierto del todo; baja si tu sonido va más cerrado).
            mensajes.setdefault(B, []).append((p["salida"], "control_change", p["canal"] - 1, cl["cc"], max(0, cl.get("final", 127))))
        _puente_extra(a, tr, eventos, pistas, suena, de, semilla, A, B)


def _tonica_en(a, compas):
    """La tónica (0-11) del bloque de armonía que cubre ese compás; la del tema si no hay."""
    bq = bloques_por_compas(a)
    b0 = bq[max(0, min(len(bq) - 1, compas))] if bq else None
    return (NOTAS.index(b0["tonica"]) + b0["tono"]) % 12 if b0 else NOTAS.index(a["tema"]["tonica"])


def _puente_extra(a, tr, eventos, pistas, suena, de, semilla, A, B):
    """Las capas del puente entre escenas: voces que salen y entran, densidad hacia un objetivo y nota pivote."""
    import random
    vz = tr["voces"]
    if vz["on"]:
        for pid in vz["sale"]:               # la voz se apaga hacia el uno
            p = pistas.get(pid)
            if suena(p) and pid != vz["puente"]:
                sc = de(p)
                for t in [t for t in eventos if A <= t < B]:
                    k = 1 - 0.85 * (t - A) / max(1, B - A)
                    eventos[t] = [(e[0], e[1], e[2], max(1, int(e[3] * k)), e[4]) if (e[0], e[1]) == sc else e for e in eventos[t]]
        fin = B + vz["entra_compases"] * TICKS_POR_COMPAS
        for pid in vz["entra"]:              # la voz entra de a poco después del uno
            p = pistas.get(pid)
            if suena(p):
                sc = de(p)
                for t in [t for t in eventos if B <= t < fin]:
                    k = 0.35 + 0.65 * (t - B) / max(1, fin - B)
                    eventos[t] = [(e[0], e[1], e[2], max(1, int(e[3] * k)), e[4]) if (e[0], e[1]) == sc else e for e in eventos[t]]
    dn = tr["densidad"]
    p = pistas.get(dn["pista"])
    if dn["on"] and suena(p):
        rng = random.Random(f"densidad:{semilla('densidad')}")
        sc = de(p)
        meta = dn["objetivo"] / 100.0
        for t in sorted(t for t in eventos if A <= t < B):
            x = (t - A) / max(1, B - A)
            if meta >= 1 or t % TICKS_POR_COMPAS == 0:
                continue                      # el primer tiempo de cada compás queda: la identidad se conserva
            pasa = 1 - (1 - meta) * x          # de 100 % al objetivo
            eventos[t] = [e for e in eventos[t] if (e[0], e[1]) != sc or rng.random() < pasa]
    pv = tr["pivote"]
    p = pistas.get(pv["pista"])
    if pv["on"] and suena(p) and p.get("salida"):
        ton = _tonica_en(a, (B // TICKS_POR_COMPAS) if pv["de"] == "b" else max(0, A // TICKS_POR_COMPAS - 1))
        t0 = max(A, B - TICKS_POR_COMPAS)
        eventos.setdefault(t0, []).append((p["salida"], p["canal"] - 1, 48 + ton, 82, max(TICKS_PASO, B - t0)))


MAX_PUNTOS = 20000


def validar_patches(datos):
    """Cambios de patch de una pista: [[paso, programa 1-128, nombre]] ordenados (uno por paso)."""
    res = {}
    for x in (datos or [])[:256]:
        try:
            paso, prog = _num(x[0], 0, 0, 4096 * PASOS), _num(x[1], 1, 1, 128)
        except (TypeError, IndexError, KeyError):
            continue
        res[paso] = [paso, prog, str(x[2] if len(x) > 2 and x[2] is not None else "")[:32]]
    return [res[k] for k in sorted(res)]


def validar_auto(datos):
    """Automatización de una pista: {cc: [[pulso, valor 0-127]]} (curva por puntos, uno por pulso)."""
    res = {}
    if not isinstance(datos, dict):
        return res
    for cc, puntos in list(datos.items())[:16]:
        try:
            cc = int(cc)
        except (TypeError, ValueError):
            continue
        if not 0 <= cc <= 127 or not isinstance(puntos, list):
            continue
        pts = {}
        for x in puntos[:MAX_PUNTOS]:
            try:
                pts[_num(x[0], 0, 0, 4096 * TICKS_POR_COMPAS)] = _num(x[1], 0, 0, 127)
            except (TypeError, IndexError):
                continue
        if pts:
            res[str(cc)] = [[t, pts[t]] for t in sorted(pts)]
    return res


def validar_aprender(datos, pistas):
    """MIDI learn: [{puerto, canal 1-16, cc, pista, cc_destino}]: una perilla de cualquier máquina (o el
    nanoKONTROL2) mueve ese CC de esa pista (y se graba como suyo)."""
    res = []
    for x in (datos or [])[:64]:
        if not isinstance(x, dict) or x.get("pista") not in pistas:
            continue
        res.append({"puerto": str(x.get("puerto", ""))[:60], "canal": _num(x.get("canal"), 1, 1, 16), "cc": _num(x.get("cc"), 0, 0, 127),
                    "pista": x["pista"], "cc_destino": _num(x.get("cc_destino"), 74, 0, 127)})
    return res


def valor_en(puntos, t):
    """El valor de una curva en el pulso t (lineal entre puntos; antes del primero: None)."""
    if not puntos or t < puntos[0][0]:
        return None
    lo, hi = 0, len(puntos) - 1
    while lo < hi:
        m = (lo + hi + 1) // 2
        if puntos[m][0] <= t:
            lo = m
        else:
            hi = m - 1
    if lo + 1 >= len(puntos):
        return puntos[lo][1]
    (t0, v0), (t1, v1) = puntos[lo], puntos[lo + 1]
    return round(v0 + (v1 - v0) * (t - t0) / (t1 - t0)) if t1 > t0 else v1


def curva_a_mensajes(puntos, hasta=None, cada=3):
    """Los CC que manda una curva: en cada punto y, entre dos puntos, cada `cada` pulsos si el valor
    cambia. Devuelve [(pulso, valor)]."""
    res, ultimo = [], None
    for k, (t, v) in enumerate(puntos):
        if ultimo != v:
            res.append((t, v))
            ultimo = v
        if k + 1 < len(puntos):
            t1, v1 = puntos[k + 1]
            if v1 != v and t1 - t > cada:
                for x in range(t + cada, t1, cada):
                    val = round(v + (v1 - v) * (x - t) / (t1 - t))
                    if val != ultimo:
                        res.append((x, val))
                        ultimo = val
    return res


def mezclar_toma(viejos, nuevos, modo, desde, hasta, pegado=48):
    """Une lo grabado con la curva que había. `nuevos`: {pulso: valor} de la toma; `desde`/`hasta`:
    los pulsos que sonaron mientras grababa. Modos (como un DAW):
      escribir: reemplaza todo lo que sonó en la toma (antes de tocar, con el primer valor);
      latch: reemplaza desde que tocaste la perilla hasta que paraste;
      touch: reemplaza solo mientras la movías (después vuelve a la curva de antes)."""
    if not nuevos:
        return viejos
    ts = sorted(nuevos)
    if modo == "touch":
        tramos, a, b = [], ts[0], ts[0]
        for t in ts[1:]:
            if t - b > pegado:
                tramos.append((a, b + 1))
                a = t
            b = t
        tramos.append((a, b + 1))
    elif modo == "latch":
        tramos = [(ts[0], max(hasta, ts[-1] + 1))]
    else:
        tramos = [(min(desde, ts[0]), max(hasta, ts[-1] + 1))]
    dentro = lambda t: any(a <= t < b for a, b in tramos)  # noqa: E731
    res = {t: v for t, v in viejos if not dentro(t)}
    for a, b in tramos:
        vals = [(t, nuevos[t]) for t in ts if a <= t < b]
        if modo != "touch":
            res[a] = vals[0][1]        # desde el comienzo del tramo, con el primer valor
            res[b - 1] = vals[-1][1]   # y se queda en el último hasta el final
        if modo == "touch":
            antes = valor_en(viejos, b) if viejos else None
            if antes is not None and b not in res:
                res[b] = antes         # vuelve a la curva de antes
        for t, v in vals:
            res[t] = v
    # Solo los puntos donde la curva cambia de dirección o de valor (las tomas vienen densas).
    pts = [[t, res[t]] for t in sorted(res)]
    limpio = []
    for k, pt in enumerate(pts):
        if 0 < k < len(pts) - 1 and pts[k - 1][1] == pt[1] == pts[k + 1][1]:
            continue
        limpio.append(pt)
    return limpio[:MAX_PUNTOS]


def leer(cfg=None):
    try:
        datos = json.loads(_RUTA.read_text(encoding="utf-8"))
        if cfg is not None and "tema" not in datos:
            # Un arreglo de antes de la armonía del Estudio: toma la tónica y la escala del tema de Yantra.
            m = cfg.get("musica", {})
            datos["tema"] = {"nombre": (cfg.get("cancion") or {}).get("nombre") or "Tema", "tonica": m.get("tonica", "F"),
                             "escala": m.get("escala", "frigio")}
        return validar(datos)
    except (OSError, ValueError) as e:
        if _RUTA.exists():
            log.warning("No pude leer %s: %s", _RUTA, e)
        return None


def escribir(arreglo):
    tmp = _RUTA.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(arreglo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(_RUTA)


# --- Armonía del tema (tónica, escala, progresión o viaje y tono, por bloques de compases) ---

def _escalas():
    from . import escalas, raga
    return escalas.ESCALAS | escalas.ESCALAS_COLOR | {f"raga:{k}": v["escala"] for k, v in raga.RAGAS.items()}


NOTAS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
MODOS_ARMONIA = ("progresion", "viaje")


def validar_pedal(d):
    """Lo que pide una escena (o el tema) al pedal Zoom: un patch guardado en él, o una cadena de efectos. None = no lo toca."""
    if not isinstance(d, dict) or d.get("modo") not in ("patch", "cadena"):
        return None
    if d["modo"] == "patch":
        return {"modo": "patch", "patch": _num(d.get("patch"), 1, 1, 50)}
    from . import stomp
    c = d.get("cadena")
    cadena = stomp.validar_cadena(c if isinstance(c, str) else json.dumps(c or []))
    return {"modo": "cadena", "cadena": cadena, "nombre": str(d.get("nombre") or "")[:48]}


def validar_tema(t):
    ton = str(t.get("tonica", "F"))
    if ton not in NOTAS:
        ton = "F"
    esc = str(t.get("escala", "frigio"))
    if esc not in _escalas():
        esc = "frigio"
    return {"nombre": str(t.get("nombre", "Tema nuevo"))[:48] or "Tema nuevo", "bpm": _num(t.get("bpm"), 140, 60, 200),
            "tonica": ton, "escala": esc,
            # Para el vivo: el proyecto de la Circuit de este tema (1-64, 0 = no cambia) y la escena de la MC-101
            # (1-128, 0 = no cambia; un proyecto de la MC-101 para todo el set, una escena por tema).
            "circuit_proyecto": _num(t.get("circuit_proyecto"), 0, 0, 64), "mc_escena": _num(t.get("mc_escena"), 0, 0, 128),
            # Delay de la Circuit para todo el tema (goa/delay_circuit.py; "" = no lo toca).
            "delay": str(t.get("delay")) if str(t.get("delay")) in delay_circuit.PRESETS else "",
            **{k: _num(t.get(k), -1, -1, m) for k, m in delay_circuit.FINOS.items()},
            "delay_figura": delay_circuit.figura_valida(t.get("delay_figura")),
            **({"stomp": validar_pedal(t.get("stomp"))} if validar_pedal(t.get("stomp")) else {}),
            **{k: _num(t.get(k), -1, -1, 127) for k, _ in delay_circuit.ENVIOS},
            # Efectos de cada sinte de la Circuit (goa/fx_circuit.py); lo que no está, no se toca.
            "fx": {k: int(v) for k, v in ((k, _num((t.get("fx") or {}).get(k), -1, -1, m))
                                          for k, m in fx_circuit.CLAVES.items()) if v >= 0}}


def _grados(texto):
    try:
        g = [int(x) for x in str(texto).replace(",", " ").split()]
    except ValueError:
        g = []
    return [max(-7, min(14, x)) for x in g][:16] or [0]


def validar_bloque(b, tema):
    from . import pads
    ton = b.get("tonica", tema["tonica"])
    esc = b.get("escala", tema["escala"])
    return {"desde": _num(b.get("desde"), 0, 0, 4096), "compases": _num(b.get("compases"), 16, 1, 1024),
            "tonica": ton if ton in NOTAS else tema["tonica"], "escala": esc if esc in _escalas() else tema["escala"],
            "modo": b.get("modo") if b.get("modo") in MODOS_ARMONIA else "progresion",
            "progresion": b.get("progresion") if b.get("progresion") in pads.PROGRESIONES and b.get("progresion") != "aleatoria" else "i_bII",
            "cada": _num(b.get("cada"), 2, 1, 16), "viaje": " ".join(map(str, _grados(b.get("viaje", "0 2 3 4")))),
            "tono": _num(b.get("tono"), 0, -12, 12),
            # Quién manda (como el «conjunto» de Yantra): con «pad» el pad guía y las secuencias y el bajo
            # se ajustan a cada acorde; con «solo», solo el pad cambia de acorde y lo demás queda en la tónica.
            "guia": "solo" if b.get("guia") == "solo" else "pad",
            # Acordes propios (grados) en vez de los de la progresión: se editan acorde por acorde.
            "acordes": " ".join(map(str, _grados(b["acordes"]))) if isinstance(b.get("acordes"), str) and b["acordes"].strip() else "",
            # En un viaje: qué acorde toca el pad (quintas, sus2…, drone o mudos).
            "forma": b.get("forma") if b.get("forma") in _formas_pad() else "quintas",
            # El pad en vivo de este bloque (como los pads de la app): tipo de acorde, textura, pulso y al azar.
            "acorde": b.get("acorde") if b.get("acorde") in _pads_mod().ACORDES else "menor_add9",
            "textura": b.get("textura") if b.get("textura") in _pads_mod().TEXTURAS else "acordes",
            "pulso": _num(b.get("pulso"), 0, 0, 8), "azar": bool(b.get("azar")),
            # Pad grave: voces juntas, una octava abajo, sin sorpresas ni suspensiones.
            "profundo": bool(b.get("profundo")),
            # False: usa la armonía del tema (como «armonía propia» apagada en una escena de la app).
            "propia": b.get("propia", True) is not False,
            # Giro al cerrar la frase (como en el psy): todo se desplaza en paralelo en los últimos compases
            # de cada frase de `giro_cada` y vuelve a la i (♭II, ♭VI→♭II, ♭VII→♭II o tritono sin resolver).
            "giro": b.get("giro") if b.get("giro") in GIROS else "",
            "giro_cada": 16 if b.get("giro_cada") == 16 else 8,
            # Bajo y sintes en armonía: si los sintes siguen los acordes, el bajo también; y si una nota suya
            # choca con ellos, vuelve a la raíz o a la quinta (ver bajo_en_armonia). Apagado en lo de antes.
            "junto": bool(b.get("junto")),
            # Las secuencias siguen los acordes saltando hacia arriba, en vez de por el camino más corto.
            **({"sube": True} if b.get("sube") else {}),
            # Una pantalla: las voces del viaje (papel, a quién sigue, desfase, al revés; ver conjunto.leer_voces), el bajo que
            # llega por semitono, y cuánto se apoyan las secuencias en cada acorde (`suelta`: nada, van en bloque).
            **({"voces": conjunto.texto_voces(conjunto.leer_voces(b["voces"]))} if isinstance(b.get("voces"), str) and b["voces"].strip() else {}),
            **({"cromatico": True} if b.get("cromatico") else {}), **({"suelta": True} if b.get("suelta") else {}),
            **({"pega": max(0.0, min(1.0, float(b["pega"])))} if isinstance(b.get("pega"), (int, float)) and b["pega"] else {}),
            # Compases que la progresión ya lleva al empezar el bloque (el trozo de uno que sigue desde antes).
            **({"fase": _num(b.get("fase"), 0, 0, 4096)} if b.get("fase") else {})}


# Giros de cierre: (compases antes del fin de la frase, semitonos que se desplaza todo).
GIROS = {"": (), "bII": ((1, 1),), "bVI_bII": ((2, 8), (1, 1)), "bVII_bII": ((2, 10), (1, 1)), "tritono": ((1, 6),)}


def giro_en(b, k):
    """Semitonos de más en el compás `k` del bloque por su giro de cierre (0 si no hay)."""
    cada = b.get("giro_cada", 8)
    falta = cada - (k + b.get("fase", 0)) % cada
    return next((st for antes, st in GIROS.get(b.get("giro", ""), ()) if antes == falta), 0)


def _pads_mod():
    from . import pads
    return pads


CAMPOS_TEMA_ARMONIA = ("tonica", "escala", "modo", "progresion", "cada", "viaje", "tono", "guia", "acordes", "forma",
                       "acorde", "textura", "pulso", "azar", "profundo", "giro", "giro_cada", "junto")


def validar_armonia_tema(d, tema):
    b = validar_bloque(d if isinstance(d, dict) else {}, tema)
    return {k: b[k] for k in CAMPOS_TEMA_ARMONIA}


def _formas_pad():
    from . import conjunto
    return conjunto.PADS


def validar_armonia(lista, tema, total, del_tema=None):
    """Bloques seguidos que cubren el tema (sin huecos ni encimas). Los que no tienen armonía propia
    toman la del tema (`del_tema`)."""
    bloques = sorted((validar_bloque(b, tema) for b in (lista if isinstance(lista, list) else [])[:128] if isinstance(b, dict)), key=lambda b: b["desde"])
    if del_tema:
        for b in bloques:
            if not b["propia"]:
                b.update(del_tema)
    res, x = [], 0
    for b in bloques:
        if b["desde"] + b["compases"] <= x:
            continue
        b["compases"] -= max(0, x - b["desde"])
        b["desde"] = x
        res.append(b)
        x = b["desde"] + b["compases"]
    if not res:
        res = [validar_bloque({"desde": 0, "compases": total, "junto": True}, tema)]
    elif x < total:
        res[-1]["compases"] += total - x   # el último llega hasta el final del tema
    return res


def validar_contexto(c):
    if not isinstance(c, dict):
        return None
    esc = c.get("escala")
    if c.get("tonica") not in NOTAS or esc not in _escalas():
        return None
    return {"tonica": c["tonica"], "escala": esc, "tono": _num(c.get("tono"), 0, -12, 12),
            "raices": [_num(x, 0, -7, 14) for x in (c.get("raices") or [0])[:256]] or [0],
            **({"pura": True} if c.get("pura") else {}), **({"cerca": True} if c.get("cerca") else {}),
            **({k: True for k in ("guiada", "anticipa", "por_compas") if c.get(k)}), **({"voz": _num(c["voz"], 0, 0, 7)} if isinstance(c.get("voz"), int) else {}),
            **({"manos": [int(x) for x in c["manos"][:4096] if isinstance(x, (int, float))]} if isinstance(c.get("manos"), list) and c["manos"] else {}),
            **({"color": c["color"]} if c.get("color") in _escalas() else {})}      # la escala propia de una secuencia, encima de la armonía


def _cerca(ctx, destino, bloque=None):
    """El destino con el acorde por el camino más corto (♭VI baja dos grados en vez de subir cinco): lo compuesto en
    el Taller (`cerca`) sigue los acordes sin salirse de su registro. Si el bloque pide `sube`, los sintes saltan hacia
    arriba desde la tónica (♭VI sube cinco grados), como lo que se genera en el Estudio; el bajo no."""
    if destino is None or not ctx.get("cerca"):
        return destino
    n = len(_ton(destino[0], destino[1]).intervalos)
    g = destino[2] % n
    if bloque and bloque.get("sube") and "tonica" in ctx:      # el contexto del bajo «junto» no trae tónica
        return (destino[0], destino[1], g, destino[3])
    return (destino[0], destino[1], g - n if g > n // 2 else g, destino[3])


def raices_de(bloque, compases):
    """El grado (de la escala) del acorde en cada compás del bloque."""
    f = bloque.get("fase", 0)
    return [camino_de(bloque)[((k + f) // bloque["cada"]) % len(camino_de(bloque))] for k in range(compases)]


def _es_drone(b):
    """En un viaje con el pad en «drone», el pad no recorre el camino: se queda en la tónica."""
    return b is not None and b["modo"] == "viaje" and b.get("forma") == "drone"


def camino_de(bloque):
    """Los grados de los acordes del bloque, en orden (la progresión, sus acordes propios o el viaje)."""
    from . import pads
    if bloque["modo"] == "viaje":
        return _grados(bloque["viaje"])
    if bloque.get("acordes"):
        return _grados(bloque["acordes"])
    return pads.PROGRESIONES[bloque["progresion"]]


_pad_cache = {}


def pad_vivo(cfg, bloque):
    """El pad que toca un bloque de armonía en vivo (como los pads de la app), como clip. Se guarda en
    caché: solo se vuelve a armar si cambia el bloque o el pad de la configuración."""
    compases = min(MAX_COMPASES_CLIP, bloque["compases"])
    clave = json.dumps([bloque, compases, (cfg or {}).get("pads")], sort_keys=True, default=str)
    if clave not in _pad_cache:
        ajustes = {"acorde": bloque["acorde"], "textura": bloque["textura"], "pulso": bloque["pulso"], "azar": bloque["azar"],
                   "seed": f"P-{bloque['desde']:04d}"}
        try:
            clip = capturar(cfg, "pads", compases, None, ajustes, bloque, 0, pura=False)
        except Exception:  # noqa: BLE001 - sin config de pads válida: el pad no suena
            log.exception("No pude armar el pad en vivo")
            clip = None
        if len(_pad_cache) > 64:
            _pad_cache.clear()
        _pad_cache[clave] = clip
    return _pad_cache[clave]


def bloques_por_compas(arreglo):
    """Por compás del tema: el bloque de armonía que lo cubre (o None)."""
    res = []
    for b in arreglo.get("armonia") or []:
        while len(res) < b["desde"]:
            res.append(None)
        res.extend([b] * b["compases"])
    return res


def _momento(bloque, grado, grado_sig, falta):
    """El acorde que suena (como en Yantra: raíz y notas del acorde), el que viene y cuántos pasos faltan."""
    from .armonia import Momento
    t = _ton(NOTAS[(NOTAS.index(bloque["tonica"]) + bloque["tono"]) % 12], bloque["escala"])
    base = 48 + t.tonica

    def acorde(g):
        r = t.nota(base, g, "escala")
        return r, frozenset(t.nota(r, k, "escala") % 12 for k in (0, 2, 4))
    r, cl = acorde(grado)
    rs, cls = acorde(grado_sig)
    return Momento(r, cl, rs, cls, falta), t


def armonia_por_compas(arreglo, pura=False, centro=False):
    """Por compás del tema: (tonica, escala, grado del acorde, tono) o None. Con `pura`, el grado de
    los acordes de una progresión no cuenta (una secuencia pura no los sigue); el de un viaje sí.
    Donde hay un clip de tónica, «transportando» mueve a todos; con «mismas notas» solo lo que pida `centro`
    (bajo, pad y remates). Sin `acordes`, la progresión, el viaje, el giro y el tono del bloque quedan en pausa."""
    res, casas, bloques = [], casas_por_compas(arreglo), bloques_por_compas(arreglo)
    cuenta = guia.cuentas(bloques, casas)

    def casa_en(c):
        return casas[c] if c < len(casas) else None
    for c, b in enumerate(bloques):
        if b is None:
            res.append(None)
        else:
            lleva, puente = cuenta[c]
            camino = camino_de(b)
            g = camino[(lleva // b["cada"]) % len(camino)]
            g, tono = 0 if pura and b["modo"] != "viaje" else g, b["tono"] + giro_en(b, lleva - b.get("fase", 0))
            casa = casa_en(c)
            esc = (casa[2] if casa else "") or b["escala"]
            if puente:                                       # el compás antes de cambiar de tonalidad: un acorde de las dos
                b2, de, a = bloques[c + 1], casa, casa_en(c + 1)
                st = lambda x: x[1] if x and x[0]["modo"] == "cambia" else 0   # noqa: E731
                nom = lambda bq, s: NOTAS[(NOTAS.index(bq["tonica"]) + bq["tono"] + s) % 12]   # noqa: E731
                esc2 = (a[2] if a else "") or b2["escala"]
                res.append((b2["tonica"], esc2, guia.grado_puente(_ton(nom(b, st(de)), esc), _ton(nom(b2, st(a)), esc2)), b2["tono"] + st(a)))
                continue
            if casa is not None:
                clip, semis, _e = casa
                grados, st = _casa(b["escala"], semis, clip["modo"])
                if not clip.get("acordes"):
                    g, tono = 0, 0
                g, tono = g + (grados if centro else 0), tono + st
            res.append((b["tonica"], esc, g, tono))
    return res


_tons = {}


def _ton(tonica, escala):
    from .escalas import Tonalidad
    clave = (tonica, escala)
    if clave not in _tons:
        _tons[clave] = Tonalidad(tonica, escala)
    return _tons[clave]


@functools.lru_cache(maxsize=65536)
def mapear(n, origen, destino):
    """Una nota de un clip, de su armonía (`origen`) a la del lugar donde suena (`destino`):
    (tonica, escala, grado del acorde, tono). Conserva su distancia en grados al acorde y su
    octava respecto de la tónica; lo cromático (fuera de la escala) se mantiene como adorno."""
    if origen is None or destino is None or origen == destino:
        return n
    ts, es_, gs, tos = origen
    td, ed, gd, tod = destino
    so, de = _ton(ts, es_), _ton(td, ed)
    m = n - tos
    i = min(range(len(so.notas)), key=lambda j: abs(so.notas[j] - m))
    croma = m - so.notas[i]
    ks, kd = len(so.intervalos), len(de.intervalos)
    base_s = next(j for j, x in enumerate(so.notas) if (x - so.tonica) % 12 == 0)
    base_d = next(j for j, x in enumerate(de.notas) if (x - de.tonica) % 12 == 0)
    o, d = divmod(i - base_s - gs, ks)
    if kd != ks:
        d = min(kd - 1, round(d * kd / ks))
    j = base_d + gd + o * kd + d
    j = max(0, min(len(de.notas) - 1, j))
    return max(0, min(127, de.notas[j] + croma + tod))


def con_armonia(cfg, bloque, motor_id):
    """La configuración para generar dentro de un bloque de la armonía del tema."""
    from . import escalas
    c = copy.deepcopy(cfg)
    esc = bloque["escala"]
    if esc not in escalas.ESCALAS:
        # Escalas de color y ragas (persa, enigmática, locrio, octatónica, raga:…): los motores generan en
        # la escala base más parecida y al sonar las notas se llevan a la del bloque (`mapear`).
        esc = "frigio_dominante" if 4 in _escalas()[esc] else "frigio"
    c["musica"]["tonica"], c["musica"]["escala"] = bloque["tonica"], esc
    if c.get("armonia_tema"):
        c["armonia_tema"] = dict(c["armonia_tema"], tonica=bloque["tonica"], escala=esc)
    if bloque["modo"] == "viaje":
        c["musica"]["conjunto"] = "viaje"
        c["musica"]["viaje"], c["musica"]["viaje_cada"] = bloque["viaje"], bloque["cada"]
        c["musica"]["viaje_pads"] = bloque.get("forma", "quintas")
    else:
        c["musica"]["conjunto"] = "motores"
        c["pads"]["progresion"], c["pads"]["cambia_cada"] = bloque["progresion"], bloque["cada"]
        c["pads"]["azar"] = False
        if bloque.get("profundo"):
            c["pads"].update(apertura="cerrada", octava=-1, variacion=0.0, suspensiones=0.0, drone=False)
        if motor_id != "pads":
            c["pads"]["activo"], c["pads"]["suenan"] = True, False   # guían la armonía sin sonar
    return c


# --- Captura: lo que toca un motor, nota por nota ---

def config_de_parte(cfg, parte=None):
    """La configuración que suena en una parte del tema (su escena), sin modo canción."""
    c = copy.deepcopy(cfg)
    if parte is not None:
        partes = c.get("parte", [])
        if not 0 <= parte < len(partes):
            raise ValueError("Esa parte no existe")
        e = partes[parte].get("escena", -1)
        if 0 <= e < len(c.get("escena", [])):
            c = forma.mezclar(c, c["escena"][e])
    c.setdefault("cancion", {})["activa"] = False
    return c


def opciones():
    """Lo que se puede elegir al generar en el Estudio (lo valida igual `config.normalizar`)."""
    from . import anclas, bajo, generador, lead, lead90, pads, raga
    return {"secuencia": {"lead_tipo": [[t, lead.NOMBRES[t]] for t in lead.TIPOS] + [["noventa", "Lead 90s"], ["psy", "Lead Psy"]],
                          "lead90_fase": list(lead90.FASES), "lead_remate": list(lead.REMATES),
                          "lead_resolucion": list(lead.RESOLUCIONES),
                          "piano": {"forma": list(generador.FORMAS_PIANO), "ritmo": list(generador.RITMOS_PIANO),
                                    "ajuste": list(generador.AJUSTES_PIANO), "suena": list(generador.SUENA_PIANO),
                                    "rango": list(generador.RANGOS_PIANO)},
                          "estilo": [e for e in generador.ESTILOS if e != "roll"],
                          "figura_clasico": list(generador.FIGURAS), "figura_psy": list(generador.FIGURAS_PSY),
                          "posicion": list(generador.POSICIONES), "raga": list(raga.NOMBRES),
                          "ancla": list(anclas.MOTORES["secuencia"])},
            "bajo": {"estilo": [e for e in bajo.ESTILOS if e != "tresillo"], "ancla": list(anclas.MOTORES["bajo"])},
            "pads": {"progresion": [p for p in pads.PROGRESIONES if p != "aleatoria"], "ancla": list(anclas.MOTORES["pads"])},
            "modulacion": {"maquinas": {k: {"nombre": m["nombre"], "destinos": m["destinos"]} for k, m in modulacion.MAQUINAS.items()},
                           "fuentes": list(modulacion.FUENTES), "formas": list(modulacion.FORMAS),
                           "compases": list(modulacion.COMPASES_LFO), "divisiones": list(modulacion.DIVISIONES)}}


# Al generar con «la seed decide todo» la velocidad y la densidad no las decide la seed: van con lo
# elegido en el Estudio (normal y el deslizador), como al generar en la app.
SIN_SEED_AL_GENERAR = ("velocidad", "ritmo")


# --- Modificadores no destructivos del clip (las notas guardadas no cambian; se aplican al sonar) ---
# Igual que aplicarMods en estudio.js: lo que ves en el editor es lo que suena.
MODS = ("densidad", "largo", "velocidad", "transponer")


def _curva(puntos, defecto):
    res = []
    for p in (puntos if isinstance(puntos, list) else [])[:64]:
        try:
            res.append([max(0.0, min(1.0, float(p[0]))), max(0.0, min(1.0, float(p[1])))])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
    res.sort()
    return res or [[0.0, defecto], [1.0, defecto]]


# Kit de batería de una máquina con un sonido por nota (la pista Drum de la MC-101): cada fila es un
# sonido con su nota y, si se quiere, un papel (para generar beats sobre ese kit).
FILAS_KIT = [{"nombre": "Bombo", "nota": 36, "papel": "bombo"}, {"nombre": "Caja", "nota": 38, "papel": "caja"},
             {"nombre": "Hat cerrado", "nota": 42, "papel": "hat"}, {"nombre": "Hat abierto", "nota": 46, "papel": "capa"},
             {"nombre": "Crash", "nota": 49, "papel": ""}, {"nombre": "Ride", "nota": 51, "papel": "ride"},
             {"nombre": "FX 1", "nota": 60, "papel": ""}, {"nombre": "FX 2", "nota": 62, "papel": ""}]


def validar_filas_kit(datos):
    res = []
    for f in (datos if isinstance(datos, list) else [])[:16]:
        if not isinstance(f, dict):
            continue
        res.append({"nombre": str(f.get("nombre") if isinstance(f.get("nombre"), str) else "Sonido")[:24] or "Sonido",
                    "nota": _num(f.get("nota"), 36, 0, 127),
                    "papel": f.get("papel") if f.get("papel") in beats.ROLES + ("fx",) else ""})
    return res or [dict(x) for x in FILAS_KIT]


def _mezcla_kit(pistas, eventos):
    """Mixer de las baterías (Circuit y kit de la MC-101): escala la fuerza de cada sonido (0-150 %; 0 lo calla). No toca los clips."""
    ganancia = {(p["salida"], p["canal"] - 1, int(n)): g for p in pistas.values()
                if p.get("tipo") in ("kit", "bateria") and not p.get("mute") for n, g in (p.get("mezcla_drum") or {}).items()}
    if not ganancia:
        return
    for t, es in eventos.items():
        eventos[t] = [(s, c, n, min(127, max(1, round(v * ganancia.get((s, c, n), 100) / 100))), d)
                      for s, c, n, v, d in es if ganancia.get((s, c, n), 100)]


def validar_golpes(datos, kit=False):
    """El carril FX de una batería: golpes sueltos en la línea de tiempo, cada uno con su sample.
    [[paso, drum 1-4, sample 0-63, fuerza, deja_sonar (pasos: calla esa Drum después)]]."""
    res = {}
    for g in (datos if isinstance(datos, list) else [])[:512]:
        try:
            # (en un kit, el segundo valor es la nota del sonido, 0-127)
            paso, drum, smp = _num(g[0], 0, 0, 100000), _num(g[1], 2, 0, 127) if kit else _num(g[1], 2, 1, 4), _num(g[2], 0, 0, 63)
            vel = _num(g[3], 110, 1, 127) if len(g) > 3 else 110
            deja = _num(g[4], 0, 0, 256) if len(g) > 4 else 0
        except (TypeError, IndexError):
            continue
        res[(paso, drum)] = [paso, drum, smp, vel, deja]
    return [res[k] for k in sorted(res)]


def golpes_fx(eventos, mensajes, p):
    """Pone los golpes del carril FX de una batería (sueltos en la línea de tiempo, en la Drum que
    eligió). Lo que «deja sonar» calla los otros golpes de esa Drum para que la cola no se corte."""
    from .bateria import NOTAS
    salida, canal = p["salida"], p["canal"] - 1
    fx, callar = {}, {}
    for paso, drum, smp, vel, deja in p.get("golpes") or []:
        t, n = paso * TICKS_PASO, NOTAS[drum]
        fx[(t, n)] = (smp, vel)
        if deja:
            callar.setdefault(n, []).append((t, t + deja * TICKS_PASO))
    # Fuera los golpes normales que caen donde hay uno FX o mientras deja sonar.
    for t in list(eventos):
        quedan = []
        for e in eventos[t]:
            if e[0] == salida and e[1] == canal and e[2] in NOTAS.values():
                if (t, e[2]) in fx or any(a < t < b for a, b in callar.get(e[2], ())):
                    continue
            quedan.append(e)
        eventos[t] = quedan
    for (t, n), (smp, vel) in fx.items():
        eventos.setdefault(t, []).append((salida, canal, n, vel, 3))
    # (Sin cambiar el sample: la Circuit Tracks no hace caso al CC de patch select de las Drums; suena
    # el sample que esa Drum tenga en la Circuit.)


def validar_mods(datos):
    res = []
    for m in (datos if isinstance(datos, list) else [])[:12]:
        if not isinstance(m, dict) or m.get("tipo") not in MODS:
            continue
        x = {"tipo": m["tipo"], "on": m.get("on", True) is not False}
        if m["tipo"] == "densidad":
            x["curva"] = _curva(m.get("curva"), 1.0)
        elif m["tipo"] == "velocidad":
            x["curva"] = _curva(m.get("curva"), 0.8)
        elif m["tipo"] == "largo":
            x["factor"] = _num(m.get("factor"), 1.0, 0.1, 4.0, float)
            x["ligado"] = bool(m.get("ligado"))
        else:
            x["semitonos"] = _num(m.get("semitonos"), 0, -36, 36)
            x["grados"] = _num(m.get("grados"), 0, -14, 14)
        res.append(x)
    return res


def valor_curva(curva, x):
    if x <= curva[0][0]:
        return curva[0][1]
    for (x0, y0), (x1, y1) in zip(curva, curva[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 > x0 else y1
    return curva[-1][1]


def fuerza_nota(n):
    """Cuánto pesa una nota al sacar notas: el 1 de cada tiempo, después el contratiempo, después el
    resto; más fuerte si es acento; un desempate fijo (sin azar: siempre las mismas)."""
    paso = (n[0] // TICKS_PASO) % 16
    return (3 if paso % 4 == 0 else 2 if paso % 4 == 2 else 1) + n[2] / 254 + ((n[0] * 7919 + n[1] * 104729) % 1000) / 2500


def aplicar_mods(notas, compases, mods, contexto=None):
    """Las notas como suenan con los modificadores prendidos (no cambia `notas`)."""
    res = [list(n) for n in notas]
    if not mods:
        return res
    total = max(1, compases * TICKS_POR_COMPAS)
    for m in mods:
        if not m.get("on", True) or not res:
            continue
        if m["tipo"] == "densidad":
            orden = sorted(range(len(res)), key=lambda i: (-fuerza_nota(res[i]), res[i][0], res[i][1]))
            rango = {i: (k + 0.5) / len(res) for k, i in enumerate(orden)}
            res = [n for i, n in enumerate(res) if rango[i] <= valor_curva(m["curva"], n[0] / total) + 1e-9]
        elif m["tipo"] == "velocidad":
            for n in res:
                n[2] = max(1, min(127, round(n[2] * valor_curva(m["curva"], n[0] / total) / 0.8)))
        elif m["tipo"] == "largo":
            res.sort()
            for i, n in enumerate(res):
                sig = next((x[0] for x in res[i + 1:] if x[0] > n[0]), total)
                n[3] = sig - n[0] if m.get("ligado") else max(1, min(max(sig - n[0], n[3]), round(n[3] * m["factor"])))
        elif m["tipo"] == "transponer":
            esc = None
            if m.get("grados") and contexto:
                t = _ton(contexto["tonica"], contexto["escala"])
                esc = t.notas
            for n in res:
                v = n[1]
                if esc:
                    i = min(range(len(esc)), key=lambda j: abs(esc[j] - v))
                    v = esc[max(0, min(len(esc) - 1, i + m["grados"]))] + (v - esc[i])
                n[1] = max(0, min(127, v + m.get("semitonos", 0)))
    return sorted(res)


# --- Tarjetas: esculpir un pedazo del clip sin tocar sus notas (cada una con su seed) ---
# Una tarjeta va sobre una zona [desde, hasta) del clip (pulsos) y suma parámetros con su «cuánto».
# Las mutaciones respetan el molde: lo que cambia se decide por la posición dentro del motivo
# (cada `periodo` compases) y se repite igual en cada vuelta. La app hace exactamente lo mismo en JS
# (aplicarTarjetas): el azar sale de un hash (FNV-1a) de la seed, no de random.
PARAMS_TARJETA = ("notas", "ritmo", "octava", "largos", "densidad", "velocidad", "transponer", "rotar", "reves")


def validar_tarjetas(datos, largo):
    res = []
    for t in (datos if isinstance(datos, list) else [])[:32]:
        if not isinstance(t, dict):
            continue
        a = _num(t.get("desde"), 0, 0, largo - 1)
        b = _num(t.get("hasta"), largo, a + 1, largo)
        pr = t.get("params") if isinstance(t.get("params"), dict) else {}
        params = {}
        for k in ("notas", "ritmo", "octava", "largos"):
            if k in pr:
                params[k] = _num(pr[k], 0.3, 0.0, 1.0, float)
        # La curva llega como lista de puntos (así la guarda la app) o como {"curva": [...]}.
        for k, defecto in (("densidad", 1.0), ("velocidad", 0.8)):
            if k in pr:
                v = pr[k]
                params[k] = _curva(v.get("curva") if isinstance(v, dict) else v if isinstance(v, list) else None, defecto)
        if "transponer" in pr:
            params["transponer"] = _num(pr["transponer"], 0, -14, 14)
        if "rotar" in pr:
            params["rotar"] = _num(pr["rotar"], 0, -32, 32)
        if "reves" in pr:
            params["reves"] = True
        res.append({"id": str(t.get("id") or f"t{len(res)}")[:16], "nombre": str(t.get("nombre") if isinstance(t.get("nombre"), str) else "Tarjeta")[:32] or "Tarjeta",
                    "desde": a, "hasta": b, "on": t.get("on", True) is not False, "seed": _num(t.get("seed"), 0, 0, 65535),
                    "periodo": _num(t.get("periodo"), 1, 0, 16), "tiempos": t.get("tiempos", True) is not False, "params": params})
    return res


def _azar(seed, que, k):
    """Un número 0-1 fijo para (seed, qué, posición): el mismo en Python y en la app."""
    h = 2166136261
    for c in f"{seed}|{que}|{k}":
        h = ((h ^ ord(c)) * 16777619) & 0xFFFFFFFF
    return h / 4294967296


def _redondo(x):
    return int(math.floor(x + 0.5))


def aplicar_tarjetas(notas, compases, tarjetas, contexto=None):
    res = [list(n) for n in notas]
    if not tarjetas:
        return res
    total = compases * TICKS_POR_COMPAS
    esc = _ton(contexto["tonica"], contexto["escala"]).notas if contexto and contexto.get("tonica") else []

    def grado(n, k):
        if not esc:
            return n + 2 * k
        i = min(range(len(esc)), key=lambda j: abs(esc[j] - n))
        return esc[max(0, min(len(esc) - 1, i + k))] + (n - esc[i])

    for t in tarjetas:
        if not t.get("on", True):
            continue
        a, b = t["desde"], min(t["hasta"], total)
        if b <= a:
            continue
        pr, sd = t["params"], t["seed"]
        per = t.get("periodo", 1) * TICKS_POR_COMPAS
        fuera = [n for n in res if not a <= n[0] < b]
        zona = sorted([n for n in res if a <= n[0] < b])
        orig = [list(n) for n in zona]

        def clave(n):
            return (n[0] - a) % per if per else n[0] - a

        def fija(n):
            return t.get("tiempos", True) and n[0] % 24 == 0
        # Notas: a grados vecinos, sin dar vuelta el contorno (si subía a esta nota, sigue subiendo).
        if pr.get("notas"):
            for i, n in enumerate(zona):
                k = clave(n)
                if fija(n) or _azar(sd, "n", k) >= pr["notas"]:
                    continue
                paso = (1 if _azar(sd, "nd", k) < 0.7 else 2) * (1 if _azar(sd, "ns", k) < 0.5 else -1)
                nueva = grado(n[1], paso)
                if i > 0:
                    antes = (orig[i][1] > orig[i - 1][1]) - (orig[i][1] < orig[i - 1][1])
                    if antes and ((nueva > zona[i - 1][1]) - (nueva < zona[i - 1][1])) != antes:
                        nueva = grado(n[1], -paso)
                        if ((nueva > zona[i - 1][1]) - (nueva < zona[i - 1][1])) != antes:
                            continue
                n[1] = max(0, min(127, nueva))
        if pr.get("octava"):
            lo, hi = min(x[1] for x in orig) if orig else 0, max(x[1] for x in orig) if orig else 127
            for n in zona:
                k = clave(n)
                if fija(n) or _azar(sd, "o", k) >= pr["octava"] * 0.5:
                    continue
                n[1] = n[1] + 12 if (n[1] - lo) < (hi - n[1]) or n[1] - 12 < 0 else n[1] - 12
                n[1] = max(0, min(127, n[1]))
        if pr.get("ritmo"):
            ocupado = {n[0] for n in zona}
            for n in zona:
                k = clave(n)
                if fija(n) or _azar(sd, "r", k) >= pr["ritmo"] * 0.6:
                    continue
                d = TICKS_PASO if _azar(sd, "rd", k) < 0.5 else -TICKS_PASO
                nuevo = n[0] + d
                if a <= nuevo < b and nuevo not in ocupado:
                    ocupado.discard(n[0]); ocupado.add(nuevo); n[0] = nuevo
            zona.sort()
        if pr.get("largos"):
            largos = (3, 6, 6, 12, 18, 24, 36)
            for i, n in enumerate(zona):
                k = clave(n)
                if _azar(sd, "l", k) >= pr["largos"]:
                    continue
                sig = next((x[0] for x in zona[i + 1:] if x[0] > n[0]), b)
                n[3] = max(1, min(largos[int(_azar(sd, "lc", k) * len(largos))], sig - n[0]))
        if pr.get("densidad") and zona:
            orden = sorted(range(len(zona)), key=lambda i: (-fuerza_nota(zona[i]), zona[i][0], zona[i][1]))
            rango = {i: (j + 0.5) / len(zona) for j, i in enumerate(orden)}
            zona = [n for i, n in enumerate(zona) if rango[i] <= valor_curva(pr["densidad"], (n[0] - a) / (b - a)) + 1e-9]
        if pr.get("velocidad"):
            for n in zona:
                n[2] = max(1, min(127, _redondo(n[2] * valor_curva(pr["velocidad"], (n[0] - a) / (b - a)) / 0.8)))
        if pr.get("transponer"):
            for n in zona:
                n[1] = max(0, min(127, grado(n[1], pr["transponer"])))
        if pr.get("rotar"):
            L = b - a
            for n in zona:
                n[0] = a + ((n[0] - a + pr["rotar"] * TICKS_PASO) % L)
        if pr.get("reves"):
            for n in zona:
                n[0] = max(a, min(b - 1, a + b - n[0] - min(n[3], TICKS_PASO)))
        res = fuera + zona
        res.sort()
    return sorted(res)


def exacto(notas, compases, densidad=None, largo=None, seed="", frase=0, slides=False):
    """Densidad y largo de nota exactos sobre lo generado (el motor los usa al azar por frase).
    densidad 0-1: quedan exactamente esa parte de las notas. En una línea se van notas sueltas y repartidas
    (`fraseo.raleo`); en acordes quedan primero las fuertes y, entre iguales, la seed decide. (Las secuencias no pasan
    por aquí para la densidad: la aplica el motor como fraseo, goa/fraseo.py.) largo 0-1: 0,55 deja los largos del estilo
    como los hace la app; menos o más los acorta o estira en proporción; desde 95 %, ligadas."""
    import random
    res = [list(n) for n in notas]
    total = compases * TICKS_POR_COMPAS
    if densidad is not None and res:
        quedan = max(1 if densidad > 0 else 0, round(len(res) * max(0.0, min(1.0, densidad))))
        ataques = {n[0] // TICKS_PASO for n in res}
        if quedan < len(res) < 1.5 * len(ataques):            # una línea: notas sueltas repartidas, como los motores
            from .fraseo import raleo
            corte = raleo([(k, 0) for k in ataques], f"fijas:{seed}", compases * 16)
            return exacto(sorted(sorted(res, key=lambda n: corte[n[0] // TICKS_PASO])[:quedan]), compases, None, largo, seed, frase, slides)
        rng = random.Random(f"densidad:{seed}")

        def fuerza(n):
            paso = (n[0] // TICKS_PASO) % 16
            f = (3 if paso % 4 == 0 else 2 if paso % 4 == 2 else 1) + n[2] / 254 + rng.random() * 0.5
            # El remate (2.ª mitad del último compás de cada frase) queda antes que el relleno: con menos
            # densidad la frase se adelgaza, pero sigue rematando.
            compas = n[0] // TICKS_POR_COMPAS
            if frase > 1 and compas % frase == frase - 1 and paso >= 8:   # (con frase de 1, dejaba x.x.x.x. fijo en la 1.ª mitad)
                f += 1.5
            return f
        elegidas = sorted(res, key=fuerza, reverse=True)[:quedan]
        res = sorted(elegidas, key=lambda n: n[0])
    if largo is not None and res:
        # Como el «gate» de la app: la parte de una semicorchea; al máximo, ligadas hasta la siguiente.
        largo = max(0.05, min(1.0, largo))
        res.sort(key=lambda n: n[0])
        for i, n in enumerate(res):
            sig = next((m[0] for m in res[i + 1:] if m[0] > n[0]), total)
            if slides and n[3] > sig - n[0]:       # Ácido TD-3: la nota que pisa a la siguiente es un slide, y sigue siéndolo
                continue
            # 55 % (el de fábrica) deja los largos del estilo tal cual (mantra largo, riff con cortas y
            # largas…); más o menos los estira o acorta en proporción; desde 95 %, ligadas.
            n[3] = sig - n[0] if largo >= 0.95 else max(1, min(max(sig - n[0], n[3]), round(n[3] * largo / 0.55)))
    return res


def de_fabrica(cfg, motor_id):
    """`cfg` con el motor que va a generar en sus ajustes de fábrica (salida, canal y género se quedan)."""
    from .config import fabrica_motor
    try:
        if motor_id.startswith("sec"):
            return fabrica_motor(cfg, "secuencia", int(motor_id[3:]))
        if motor_id in ("bajo", "pads"):
            return fabrica_motor(cfg, motor_id)
        if motor_id in ("llamada", "respuesta"):
            return fabrica_motor(cfg, "dialogo")
    except (ValueError, IndexError):
        pass
    return cfg


def _con_ajustes(c, motor_id, ajustes):
    """Pone los ajustes elegidos en el Estudio (estilo, figura, seed…) en la sección del motor y
    deja que `normalizar` los valide y aplique «La seed también decide» (anclas)."""
    from .config import ConfigError, normalizar
    if not ajustes:
        return c
    if motor_id.startswith("sec"):
        sec = c["secuencia"][int(motor_id[3:])]
    elif motor_id in ("llamada", "respuesta"):
        sec = c["dialogo"]
    else:
        sec = c.get(motor_id.split(":")[0])
    if sec is None:
        return c
    for k, v in ajustes.items():
        if isinstance(k, str) and k in sec and k not in ("salida", "canal", "nombre", "activo", "activa"):
            sec[k] = v
    if "ancla" in sec:
        sec["ancla"] = ",".join(m for m in str(ajustes.get("ancla", "")).split(",") if m and m not in SIN_SEED_AL_GENERAR)
    try:
        return normalizar(c)
    except ConfigError as e:
        raise ValueError(str(e)) from e


def frase_de(c, motor_id):
    """Compases de la frase del motor (donde remata): el bajo por su `frase`; una secuencia por las de
    sus figuras, remate en fusas y variación del final (la menor que las contiene). Al menos 1, a lo más 16."""
    from math import lcm
    largos = []
    if motor_id == "bajo":
        b = c.get("bajo", {})
        if b.get("remates", True) or b.get("fusas"):
            largos.append(int(b.get("frase", 4)))
    elif motor_id.startswith("sec"):
        try:
            s = c["secuencia"][int(motor_id[3:])]
        except (ValueError, IndexError):
            s = {}
        if s.get("estilo") in ("clasico", "psytrance"):
            largos.append(int(s.get("frase", 2)))
            if s.get("estilo") == "psytrance" and s.get("figura") == "melodia" and s.get("lead_tipo") == "psy":
                largos.append(32 if int(s.get("leadpsy_largo", 16)) >= 32 else 16)   # bloques de 16 (o dos)
            elif s.get("estilo") == "psytrance" and s.get("figura") == "melodia" and s.get("lead_tipo") == "noventa":
                largos.append(int(s.get("lead90_largo", 32)) if int(s.get("lead90_largo", 32)) >= 32 else 16)   # su evolución
            elif s.get("estilo") == "psytrance" and s.get("figura") == "melodia":
                largos.append(16)           # el lead: dos vueltas de 8 compases (pregunta que queda abierta y respuesta)
            elif s.get("estilo") == "psytrance" and s.get("figura") == "piano":
                largos.append(4)            # el piano gira en ciclos de 4 compases
        if s.get("estilo") == "psygoa":   # el clip empieza donde empieza el loop del original
            largos.append(int(s.get("psygoa_compases", 8)) * max(1, int(s.get("pulso", 1) or 1)))   # a ½ o ¼ el loop dura más
        if s.get("estilo") in ("goapsy", "biblioteca", "acidotd3", "flauta"):   # su línea dura 8 compases (un clip de la biblioteca, 1, 2, 4 u 8)
            largos.append(8 * max(1, int(s.get("pulso", 1) or 1)))
        if s.get("fusas"):
            largos.append(int(s.get("fusas_frase", 4)))
        if s.get("operadores"):
            largos.append(int(s.get("operador_frase", 4)))
    res = 1
    for x in largos:
        res = lcm(res, max(1, x))
    return res if res <= 16 or res == 32 else 4


def _lead_de_clip(lead, previos, tono):
    """Función paso -> nota del lead (o None) desde las notas de un clip, que se repite cada tantos
    compases. `previos`: compases de arranque que se descartan. Si caen varias, la más aguda."""
    if not isinstance(lead, dict) or not lead.get("notas"):
        return None        # sin clip: conversa con la secuencia de la app, como en vivo
    vuelta = _num(lead.get("compases"), 8, 1, MAX_COMPASES_CLIP) * 16
    notas = {}
    for n in (lead.get("notas") or [])[:20000]:
        try:
            paso, alt = round(float(n[0]) / TICKS_PASO) % vuelta, int(n[1]) - tono
        except (TypeError, ValueError, IndexError):
            continue
        notas[paso] = max(notas.get(paso, 0), alt)
    return lambda p: notas.get((p - previos * 16) % vuelta)


def _largo_escrito(c, motor_id):
    """El largo, en fusas, del patrón escrito (step sequencer, piano roll) de una secuencia; 0 si no lo es."""
    if not motor_id.startswith("sec"):
        return 0
    s = c["secuencia"][int(motor_id[3:])]
    if s.get("estilo") != "roll":
        return 0
    try:
        d = json.loads(s.get("roll_molde") or s.get("roll") or "{}") if s.get("roll_seed") else json.loads(s.get("roll") or "{}")
        return max(0, min(64, int(d.get("largo") or 0))) * {"½": 4, "x2": 1}.get(d.get("vel"), 2)
    except (ValueError, TypeError, AttributeError):
        return 0


def capturar(cfg, motor_id, compases=4, parte=None, ajustes=None, armonia=None, desde_bloque=0, pura=False, en_parte=None, lead=None, avance=0):
    """Las notas que toca `motor_id` (sec0…, bajo, pads) durante `compases` compases.

    Devuelve un clip {nombre, origen, compases, notas}. Simula el motor con la nota larga
    sostenida (como la Circuit), descarta el primer compás (arranque) y toma los siguientes.
    `lead`: {notas, compases} del clip con que conversa el bajo (si su «conversa» está sobre 0).
    `avance`: compases que ese patrón ya lleva repitiéndose en la escena: lo que cambia con el tiempo sigue desde ahí.
    Si el motor mueve su filtro, el clip trae la curva en `filtro`: [[pulso, valor]]."""
    from .motor import Motor
    compases = _num(compases, 4, 1, MAX_COMPASES_CLIP)
    c = config_de_parte(cfg, parte)
    motores = {m[0]: m for m in motores_de(c)}
    if motor_id not in motores:
        raise ValueError("Ese motor no existe")
    _mid, nombre, salida, canal, _tipo = motores[motor_id]
    bloque, previos = None, 1
    if armonia and pura:
        # Pura (como una secuencia nueva de la app): solo la tónica y la escala del bloque; los acordes
        # no la tocan (al sonar en el tema sigue el tono y, en un «viaje», al bajo).
        bloque = validar_bloque(armonia, validar_tema({"tonica": armonia.get("tonica"), "escala": armonia.get("escala")}))
        c = copy.deepcopy(c)
        c["musica"]["tonica"], c["musica"]["escala"] = bloque["tonica"], bloque["escala"]
        if c.get("armonia_tema"):
            c["armonia_tema"] = dict(c["armonia_tema"], tonica=bloque["tonica"], escala=bloque["escala"])
        c["musica"]["conjunto"] = "motores"
        if motor_id != "pads":
            c["pads"]["activo"] = False
    elif armonia:
        bloque = validar_bloque(armonia, validar_tema({"tonica": armonia.get("tonica"), "escala": armonia.get("escala")}))
        c = con_armonia(c, bloque, motor_id)
        # Los compases de arranque que se descartan se eligen para que el clip quede con los
        # mismos acordes que el tramo donde va (empieza en el compás `desde_bloque` del bloque).
        camino = camino_de(bloque)
        vuelta = bloque["cada"] * len(camino)
        previos = max(0, int(desde_bloque or 0)) % vuelta or vuelta
    if pura:
        previos = 1
    c = _con_ajustes(c, motor_id, ajustes)
    # Frases alineadas con la parte: el motor remata en el último compás de cada frase contando desde
    # su arranque, y aquí se descartan los compases de arranque. Sin esto el remate del bajo caía un
    # compás antes (en el 3.º de cada 4). Se eligen los compases descartados para que la frase del clip
    # empiece donde va en la parte (`en_parte`) sin perder los acordes del tramo (si se puede).
    frase = frase_de(c, motor_id)
    en = int(desde_bloque or 0) if en_parte is None else int(en_parte)
    vuelta_arm = None if (pura or not armonia) else bloque["cada"] * len(camino_de(bloque))
    opciones_p = [p for p in range(1, 4 * 16 + 1) if p % frase == en % frase]
    con_arm = [p for p in opciones_p if vuelta_arm is None or p % vuelta_arm == previos % vuelta_arm]
    previos = (con_arm or opciones_p or [previos])[0]
    escrito = _largo_escrito(c, motor_id)
    if escrito:      # pasos escritos: el patrón parte en su paso 1 (si no, uno de 2 o 4 compases salía corrido uno)
        justos = [p for p in range(1, 129) if p * 32 % escrito == 0 and (vuelta_arm is None or p % vuelta_arm == previos % vuelta_arm)]
        previos = (justos or [previos])[0]      # el más corto: tras muchos compases el motor cambia de octava
    canal0 = canal - 1
    # Solo suena lo que se captura (los pads siguen guiando la armonía aunque no suenen).
    for i, s in enumerate(c.get("secuencia", [])):
        if f"sec{i}" != motor_id and (s["salida"], int(s["canal"])) == (salida, canal):
            s["activa"] = False
    if motor_id.startswith("sec"):
        c["secuencia"][int(motor_id[3:])]["activa"] = True
    elif motor_id == "bajo":
        c["bajo"]["activo"] = True
        c["bajo"]["capa_canal"] = 0   # el clip es de una pista: las dos capas juntas (o elige «grave» y «alta»)
    elif motor_id == "pads":
        c["pads"]["activo"] = True
        c["pads"]["suenan"] = True
    elif motor_id in ("llamada", "respuesta"):
        c["dialogo"]["activo"] = True
    elif motor_id in ("fx", "texturas"):
        c[motor_id]["activo"] = True
    elif motor_id.startswith("obertura:"):
        c["obertura"]["activo"] = True
    for k in ("fx", "texturas"):
        if k != motor_id and (c[k].get("salida"), int(c[k].get("canal", 0) or 0)) == (salida, canal):
            c[k]["activo"] = False
    c["entrada"] = dict(c["entrada"], nota_maxima=0)
    eventos = []
    ref = {}

    def enviar(sal, tipo, ch, n, v):
        if "m" in ref and sal == salida and ch == canal0 and tipo in ("note_on", "note_off"):
            eventos.append((ref["m"].tick, tipo if (tipo == "note_on" and v > 0) else "note_off", n, v))
        elif "m" in ref and sal == salida and ch == canal0 and tipo == "control_change" and n == cc_suyo:
            filtro.append((ref["m"].tick, int(v)))

    filtro, cc_suyo = [], _cc_del_filtro(c, motor_id)
    m = Motor(c, enviar)
    ref["m"] = m
    if bloque is not None and not pura and bloque["modo"] == "progresion" and bloque.get("acordes"):
        # Acordes propios: el pad los toca (y guía a los demás con ellos) en vez de la progresión de la lista.
        propios = _grados(bloque["acordes"])
        m.pads.doblada = m.pads.azar and len(propios) == 2
        m.pads.progresion = propios * 2 if m.pads.doblada else propios
    m.origen_frase = previos - en   # los gestos de la seed (frase de 8 compases) parten con la parte
    m.bajo.origen_frase = m.origen_frase
    if m.bajo.alta:
        m.bajo.alta.origen_frase = m.origen_frase
    if motor_id == "bajo":
        m.lead_externo = _lead_de_clip(lead, previos, bloque["tono"] if bloque else 0)
    m.start()
    _avanzar(m, max(0, int(avance or 0)), previos - en)
    total = (compases + previos) * TICKS_POR_COMPAS
    for tick in range(total):
        m.reloj()
        if tick % TICKS_POR_COMPAS == 1:
            for ch in sorted(m.disparos):
                if m.disparos[ch].raiz is None:
                    m.nota_on(ch, 41)
    m.stop()
    inicio, fin = previos * TICKS_POR_COMPAS, total
    abiertas, notas = {}, []
    for t, tipo, n, v in eventos:
        if tipo == "note_on":
            if n in abiertas:   # la misma nota otra vez: termina la anterior
                t0, v0 = abiertas.pop(n)
                notas.append((t0, n, v0, max(1, t - t0)))
            abiertas[n] = (t, v)
        elif n in abiertas:
            t0, v0 = abiertas.pop(n)
            notas.append((t0, n, v0, max(1, t - t0)))
    for n, (t0, v0) in abiertas.items():
        notas.append((t0, n, v0, max(1, fin - t0)))
    res = []
    for t0, n, v0, dur in sorted(notas):
        if inicio <= t0 < fin:
            res.append([t0 - inicio, n, v0, min(dur, fin - t0)])
        elif t0 < inicio < t0 + dur:   # una nota sostenida desde el arranque (los pads): entra en el uno
            res.append([0, n, v0, min(t0 + dur, fin) - inicio])
    res.sort()
    nombre_parte = ""
    if parte is not None:
        nombre_parte = cfg["parte"][parte].get("nombre", f"Parte {parte + 1}")
    clave = "dialogo" if motor_id in ("llamada", "respuesta") else motor_id.split(":")[0]
    sec = c["secuencia"][int(motor_id[3:])] if motor_id.startswith("sec") else c.get(clave, {})
    estilo = str(sec.get("estilo") or sec.get("progresion") or "")
    if estilo in ("clasico", "psytrance") and sec.get("figura") not in (None, "", "auto"):
        estilo += f" {sec['figura']}"
    contexto = None
    # La escala en que de verdad se generó (con una de color o una raga, la base; al sonar se lleva a la del bloque).
    base_esc = c["musica"]["escala"] if bloque else None
    if bloque is not None and pura:
        contexto = {"tonica": bloque["tonica"], "escala": base_esc, "tono": bloque["tono"], "raices": [0] * compases, "pura": True}
    elif bloque is not None:
        raices = raices_de(bloque, compases + previos)[previos:]   # los compases de arranque se descartan
        contexto = {"tonica": bloque["tonica"], "escala": base_esc, "tono": bloque["tono"], "raices": raices}
    if bloque is not None and bloque["tono"]:
        # Generado en la tónica del bloque: el tono del bloque se suma aquí (el contexto lo dice), pura o no.
        res = [[t, max(0, min(127, n + bloque["tono"])), v, d] for t, n, v, d in res]
    return {"contexto": contexto, "nombre": " · ".join(x for x in (estilo or nombre, nombre_parte, f"{compases}c") if x),
            "origen": f"{motor_id}" + (f"@{parte}" if parte is not None else ""),
            "motor": motor_id, "parte": nombre_parte, "estilo": estilo, "seed": str(sec.get("seed", "")),
            "fav": False, "compases": compases, "frase": frase, "notas": res, **_curva_del_filtro(filtro, inicio, fin)}


def _cc_del_filtro(c, motor_id):
    """El CC con que ese motor mueve su filtro mientras toca (los leads, Gemini, un piano roll con curva y el bajo)."""
    if motor_id == "bajo":
        return int(c["bajo"].get("filtro_cc", 74))
    return int(c["secuencia"][int(motor_id[3:])].get("cc_filtro", 74)) if motor_id.startswith("sec") else None


def _curva_del_filtro(eventos, inicio, fin):
    """{"filtro": [[pulso, valor]]} con lo que el motor movió su filtro en el clip, o nada si lo dejó quieto."""
    antes = [v for t, v in eventos if t <= inicio]
    puntos = {t - inicio: v for t, v in eventos if inicio < t < fin}
    if antes:
        puntos[0] = antes[-1]
    elif puntos:
        puntos.setdefault(0, puntos[min(puntos)])
    return {"filtro": [[t, puntos[t]] for t in sorted(puntos)]} if len(set(puntos.values())) > 1 else {}


def _avanzar(m, avance, arranque):
    """Pone los motores en el compás de la escena donde va esta vuelta del patrón."""
    m.avance = m.bajo.avance = avance
    m.bajo.reiniciar_filtro(arranque - avance)      # el filtro automático del bajo parte cerrado con la escena
    if m.bajo.alta:
        m.bajo.alta.avance = avance
    for s in m.secuencias:
        s.avance = avance


def capturar_juntas(cfg, pedidos, compases=4, vinculo_cfg=None, armonia=None, avance=0):
    """Las notas de varios motores tocando juntos en una sola simulación (como suenan en vivo), para que
    la Relación entre secuencias (goa/vinculo.py) los haga escucharse. `pedidos`: [{motor, ajustes}];
    `vinculo_cfg`: {roles: {motor: papel}, estilo, seed, densidad, registro, encuentro…}. Pura: con la
    tónica y la escala del tema, sin acordes (como el Taller genera cada clip). Devuelve {motor: notas}."""
    from .motor import Motor
    from .config import ConfigError, normalizar
    compases = _num(compases, 4, 1, MAX_COMPASES_CLIP)
    mids = [str(p["motor"]) for p in pedidos]
    c = copy.deepcopy(cfg)
    for m in mids:
        c = de_fabrica(c, m)
    motores = {m[0]: m for m in motores_de(c)}
    for m in mids:
        if m not in motores:
            raise ValueError(f"El motor {m} no existe")
    for p in pedidos:
        c = _con_ajustes(c, str(p["motor"]), dict(p.get("ajustes") or {}))
    c = copy.deepcopy(c)
    c["musica"]["conjunto"] = "motores"
    bloque = None
    if armonia:
        # La tónica y la escala de la parte donde va (pura, como capturar): al sonar sigue su armonía.
        bloque = validar_bloque(armonia, validar_tema({"tonica": armonia.get("tonica"), "escala": armonia.get("escala")}))
        c["musica"]["tonica"], c["musica"]["escala"] = bloque["tonica"], bloque["escala"]
        if c.get("armonia_tema"):
            c["armonia_tema"] = dict(c["armonia_tema"], tonica=bloque["tonica"], escala=bloque["escala"])
    for i, s in enumerate(c.get("secuencia", [])):
        s["activa"] = f"sec{i}" in mids
    c["bajo"]["activo"] = "bajo" in mids
    c["pads"]["activo"] = "pads" in mids
    if "pads" in mids:
        c["pads"]["suenan"] = True
    c["dialogo"]["activo"] = any(m in ("llamada", "respuesta") for m in mids)
    for k in ("fx", "texturas"):
        c[k]["activo"] = k in mids
    v = dict(vinculo_cfg or {})
    if v:
        from . import vinculo as vin
        nombres = {f"sec{i}": s["nombre"] for i, s in enumerate(c.get("secuencia", []))}
        roles = {nombres[m]: r for m, r in (v.get("roles") or {}).items() if m in nombres and r in vin.ROLES}
        c["vinculo"] = dict(c.get("vinculo") or {}, activo=True, roles=vin.roles_a_texto(roles),
                            **{k: v[k] for k in ("seed", "estilo", "densidad", "registro", *vin.AJUSTES) if k in v})
    else:
        c["vinculo"] = dict(c.get("vinculo") or {}, activo=False)
    c["entrada"] = dict(c["entrada"], nota_maxima=0)
    try:
        c = normalizar(c)
    except ConfigError as e:
        raise ValueError(str(e)) from e
    from math import lcm
    frase = 1
    for m in mids:
        frase = min(16, lcm(frase, max(1, frase_de(c, m))))
    previos = frase
    por_canal = {}
    for m in mids:
        _mid, _n, salida, canal, _t = motores[m]
        por_canal.setdefault((salida, canal - 1), []).append(m)
    eventos = {m: [] for m in mids}
    ref = {}

    def enviar(sal, tipo, ch, n, vel):
        if "m" in ref and tipo in ("note_on", "note_off"):
            for m in por_canal.get((sal, ch), ()):
                eventos[m].append((ref["m"].tick, tipo if (tipo == "note_on" and vel > 0) else "note_off", n, vel))
        elif "m" in ref and tipo == "control_change":
            for m in por_canal.get((sal, ch), ()):
                if n == ccs[m]:
                    filtros[m].append((ref["m"].tick, int(vel)))

    filtros, ccs = {m: [] for m in mids}, {m: _cc_del_filtro(c, m) for m in mids}
    mo = Motor(c, enviar)
    ref["m"] = mo
    mo.origen_frase = previos
    mo.start()
    _avanzar(mo, max(0, int(avance or 0)), previos)
    total = (compases + previos) * TICKS_POR_COMPAS
    for tick in range(total):
        mo.reloj()
        if tick % TICKS_POR_COMPAS == 1:
            for ch in sorted(mo.disparos):
                if mo.disparos[ch].raiz is None:
                    mo.nota_on(ch, 41)
    mo.stop()
    inicio, fin = previos * TICKS_POR_COMPAS, total
    res = {}
    for m in mids:
        abiertas, notas = {}, []
        for t, tipo, n, vel in eventos[m]:
            if tipo == "note_on":
                if n in abiertas:
                    t0, v0 = abiertas.pop(n)
                    notas.append((t0, n, v0, max(1, t - t0)))
                abiertas[n] = (t, vel)
            elif n in abiertas:
                t0, v0 = abiertas.pop(n)
                notas.append((t0, n, v0, max(1, t - t0)))
        for n, (t0, v0) in abiertas.items():
            notas.append((t0, n, v0, max(1, fin - t0)))
        lista = []
        for t0, n, v0, dur in sorted(notas):
            if inicio <= t0 < fin:
                lista.append([t0 - inicio, n, v0, min(dur, fin - t0)])
            elif t0 < inicio < t0 + dur:
                lista.append([0, n, v0, min(t0 + dur, fin) - inicio])
        if bloque is not None and bloque["tono"]:
            lista = [[t, max(0, min(127, n + bloque["tono"])), v, d] for t, n, v, d in lista]
        res[m] = {"notas": sorted(lista), **_curva_del_filtro(filtros[m], inicio, fin), "frase": frase_de(c, m), "compartido": len(por_canal[(motores[m][2], motores[m][3] - 1)]) > 1,
                  "contexto": ({"tonica": bloque["tonica"], "escala": c["musica"]["escala"], "tono": bloque["tono"],
                                "raices": [0] * compases, "pura": True} if bloque is not None else None)}
    return res


def silencios_de(r, pista, finales):
    """Tramos callados de una región, en pulsos desde su inicio: los que pintaste, su final
    (`calla_fin`) y los últimos pasos antes de cada cambio de parte (`calla_antes` de la pista)."""
    largo = r["pasos"] * TICKS_PASO
    res = [(a * TICKS_PASO, b * TICKS_PASO) for a, b in r.get("silencios", [])]
    if r.get("calla_fin"):
        res.append((max(0, largo - r["calla_fin"] * TICKS_PASO), largo))
    n = pista.get("calla_antes", 0)
    if n:
        base = r["desde"] * TICKS_PASO
        for f in finales:
            if base < f <= base + largo:
                res.append((max(0, f - base - n * TICKS_PASO), f - base))
    return sorted(res)


def como_en_la_linea(a, voz, pista, ini, vuelta, finales):
    """Lo que el Taller prueba, tal como está puesto en la línea: si su clip ya tiene regiones ahí, con el recorte, los
    silencios, la transposición y los modificadores que les pusiste. [(pulso, nota, vel, dur, pulso en el clip, transponer)]"""
    regiones = [r for r in a.get("regiones") or [] if voz.get("clip") and r.get("clip") == voz["clip"] and not r.get("inactiva")
                and r["desde"] * TICKS_PASO < ini + vuelta and (r["desde"] + r["pasos"]) * TICKS_PASO > ini]
    corte = voz.get("corte") or 0
    clip = (a.get("clips") or {}).get(voz.get("clip")) or {}
    if not regiones or not clip.get("compases"):
        return [(t - corte, n, v, d, t, 0) for t, n, v, d in voz["notas"] if 0 <= t - corte < (vuelta if voz.get("clip") else 10 ** 9)]
    sin_tono = pista.get("tipo") in ("bateria", "samples", "kit")
    notas, comp, res = voz["notas"], clip["compases"], []
    if clip.get("mods"):
        notas = aplicar_mods(notas, comp, clip["mods"], clip.get("contexto"))
    if clip.get("tarjetas"):
        notas = aplicar_tarjetas(notas, comp, clip["tarjetas"], clip.get("contexto"))
    for r in regiones:
        base, largo, calla = r["desde"] * TICKS_PASO, r["pasos"] * TICKS_PASO, silencios_de(r, pista, finales)
        for k in range(-r.get("recorte", 0) * TICKS_PASO, largo, comp * TICKS_POR_COMPAS):
            for t, n, v, d in notas:
                x = k + t
                if not 0 <= x < largo or not ini <= base + x < ini + vuelta or any(p <= x < q for p, q in calla):
                    continue
                d = min([d, largo - x] + [p - x for p, _q in calla if p > x])
                res.append((base + x - ini, n, v, d, t, 0 if sin_tono else r.get("transponer", 0)))
    return sorted(res)


# --- El reproductor ---

class Estudio:
    """Toca el arreglo con el reloj del motor. Todo se llama con el candado del motor."""

    def __init__(self, arreglo=None):
        self.historia = collections.deque(maxlen=256)
        self.arreglo = arreglo
        self.activo = bool(arreglo and arreglo.get("activo"))
        self.charla = conversacion.Charla()      # la conversación de sintes: lo que se decide mientras suena
        self.conv_zonas = []
        self.pos = 0              # pulso del arreglo que suena ahora
        self.corriendo = False
        self.sonando = []         # [(fin, salida, canal, nota)]
        self.eventos = {}         # pulso -> [(salida, canal, nota, vel, dur)]
        self.mensajes = {}        # pulso -> [(salida, tipo, canal, a, b)]: Program Change y CC (el Looper)
        self.escucha = None       # {pista, notas, compases}: el explorador prueba algo en esa pista (en loop)
        self.largo = 0            # pulsos del arreglo (las partes o la última región)
        self._lock = threading.Lock()
        self.autos = {}           # pulso -> [(pista, cc, salida, canal, valor)]: la automatización
        self.curvas_mod = {}      # (pista, cc) -> [[pulso, valor]]: lo que sale de la matriz de modulación
        self.grabando = False
        self.modo_toma = "touch"
        self.toma = {}            # (pista, cc) -> {pulso: valor}
        self.toma_rango = None    # [desde, hasta] pulsos que sonaron mientras grababa
        self.tocado = {}          # (pista, cc) -> pulso en que se movió por última vez
        self.aprendiendo = None   # {pista, cc_destino}: la próxima perilla que muevas queda asignada
        self.monitor = []         # los últimos CC que llegaron: [puerto, canal, cc, valor]
        self.al_cambiar = None    # guarda el arreglo cuando cambia desde acá (una toma, un aprender)
        self.dac = {}             # pulso -> [(muestra, vel, lado)]: los samples de la Raspberry
        self.sampler = None       # goa.sampler.Sampler (lo pone la app)
        self.dac_ult = -1         # último pulso (virtual) de samples ya disparado
        self.t_pulso = 60 / 140 / 24
        self._t_ultimo = None
        self.compilar()

    # El arreglo puede cambiar con el tema sonando: se recompila y lo que suena sigue.
    # Lo que arma `compilar`: se puede armar aparte y cambiar de una vez.
    _COMPILADO = ("eventos", "mensajes", "curvas_mod", "largo", "bend_canales", "dac", "autos", "filtro_claves", "reposos", "conv_zonas")

    # Con el mensajero (goa/mensajero.py) los pulsos se preparan antes de que suenen: `pos` va `adelanto` más allá.
    adelanto, t_externo = 0, None

    def pos_viva(self, mas=0):
        """El pulso que de verdad está sonando (en `pos` va lo que se está preparando)."""
        h = self.historia
        if not self.adelanto or not h:
            return self.pos + mas
        return h[max(0, len(h) - 1 - self.adelanto)] + 1 + mas

    def compilar_aparte(self, arreglo, escucha):
        """Compila `arreglo` en una copia, sin tocar lo que suena. Se puede (y se debe) llamar sin el
        candado del reloj: compilar un tema grande en la Raspberry dura varios pulsos."""
        aparte = copy.copy(self)
        aparte.arreglo, aparte.escucha = arreglo, escucha
        aparte.compilar()
        return aparte

    def adoptar(self, aparte):
        """Pone a sonar lo que dejó listo `compilar_aparte` (instantáneo)."""
        self.arreglo, self.escucha = aparte.arreglo, aparte.escucha
        for nombre in self._COMPILADO:
            if hasattr(aparte, nombre):
                setattr(self, nombre, getattr(aparte, nombre))

    def poner(self, arreglo):
        # Si el arreglo nuevo no compila (un dato raro que pasó la validación), queda el anterior
        # sonando y la app recibe un error claro en vez de quedar el motor a medias.
        antes, activo_antes = self.arreglo, self.activo
        self.arreglo = arreglo
        self.activo = bool(arreglo.get("activo"))
        try:
            self.compilar()
        except Exception as e:  # noqa: BLE001
            log.exception("El arreglo no compila")
            self.arreglo, self.activo = antes, activo_antes
            try:
                self.compilar()
            except Exception:  # noqa: BLE001
                pass
            raise ValueError(f"El tema no se pudo preparar para tocar ({type(e).__name__}: {e}). Avísale a Claude con este texto") from e

    @staticmethod
    def _guiar(nota, t, destinos, dest, bq, pista, ultimas, ctx, seed):
        """La nota ya llevada a su acorde, apoyada en él y conduciendo al que viene (`goa/guia.py`)."""
        def de(x):
            return _ton(NOTAS[(NOTAS.index(x[0]) + x[3]) % 12], x[1]), x[2]
        ton, g = de(destinos[dest])
        sig = destinos[dest + 1] if dest + 1 < len(destinos) else None
        en, c = t % TICKS_POR_COMPAS, t // TICKS_POR_COMPAS
        ultima = sig is not None and sig != destinos[dest] and en >= 12 * TICKS_PASO and ultimas.get(c) == t
        if pista == "bajo":
            raiz = guia.acorde(ton, g)[0]
            if not ultima or (nota - raiz) % 12 or not ctx.get("anticipa"):
                return nota                              # un remate o una nota propia no se toca: solo la raíz que se repite
            ton2, g2 = de(sig)
            meta = guia.armonia.nota_del_acorde(nota, frozenset({guia.acorde(ton2, g2)[0] % 12}))
            if meta == nota:
                return nota
            lado = -1 if meta > nota else 1
            return meta + lado if bq.get("cromatico") else ton2.nota(meta, lado, "escala")
        if ultima and ctx.get("anticipa"):
            return guia.hacia(nota, *de(sig))
        if g % len(ton.intervalos) == 0:
            return nota                                  # sobre la i, el riff tal cual
        import random
        pega = bq.get("pega", 0.0)
        return guia.sobre_acorde(nota, en, ton, g, pega, random.Random(f"guia:{seed}:{t}").random() if pega else 1.0)

    @staticmethod
    def _pad_en_trozos(nota, t, en, dur, ctx, destinos, bloques, transp):
        """[(pulso, nota, largo)] de una nota larga del pad, partida donde su acorde pasa a ser otro."""
        res, x, fin = [], en, en + dur
        while x < fin:
            c = x // TICKS_POR_COMPAS
            cc = ((t + x - en) // TICKS_POR_COMPAS) % len(ctx["raices"])
            n = nota
            if c < len(destinos) and destinos[c] is not None:
                quieto = _es_drone(bloques[c])
                d_ = _cerca(ctx, destinos[c], bloques[c])
                n = mapear(nota, (ctx["tonica"], ctx["escala"], 0 if quieto else ctx["raices"][cc], ctx["tono"]), (*d_[:2], 0, d_[3]) if quieto else d_)
            n, y = max(0, min(127, n + transp)), min(fin, (c + 1) * TICKS_POR_COMPAS)
            if res and res[-1][1] == n:
                res[-1][2] += y - x
            else:
                res.append([x, n, y - x])
            x = y
        return res

    def compilar(self):
        a = self.arreglo or {}
        pistas = {p["id"]: p for p in a.get("pistas", [])}
        esc = self.escucha
        if esc and esc.get("solo"):     # el Taller: suena solo la escena que se está armando
            suyas = {esc["pista"]} | {j.get("pista") for j in esc.get("junto") or []}
            pistas = {i: dict(p, mute=i not in suyas, solo=False) for i, p in pistas.items()}
        hay_solo = any(p.get("solo") for p in pistas.values())
        eventos = {}
        fin_regiones = 0
        # Dónde termina cada parte (pulsos): una pista con «calla antes» calla los últimos N pasos.
        finales, x = [], 0
        for parte in a.get("partes", []):
            x += parte["compases"] * TICKS_POR_COMPAS
            finales.append(x)
        mensajes = {}
        loops = sorted((r for r in a.get("regiones", []) if (pistas.get(r["pista"]) or {}).get("tipo") == "looper" and not r.get("inactiva")),
                       key=lambda r: r["desde"])
        for k, r in enumerate(loops):
            p = pistas[r["pista"]]
            fin_regiones = max(fin_regiones, -(-(r["desde"] + r["pasos"]) // PASOS))
            if p.get("mute") or (hay_solo and not p.get("solo")):
                continue
            ini, fin = r["desde"] * TICKS_PASO, (r["desde"] + r["pasos"]) * TICKS_PASO
            # Como el motor: el Program Change en la mitad del compás anterior (la MC-101 lo
            # cambia en el uno siguiente) y el volumen justo en el uno.
            previa = loops[k - 1] if k else None
            pegada = previa is not None and previa["desde"] + previa["pasos"] == r["desde"] and previa["pista"] == r["pista"]
            if not (pegada and previa["slot"] == r["slot"]):
                mensajes.setdefault(max(0, ini - TICKS_POR_COMPAS // 2), []).append((p["salida"], "program_change", p["canal"] - 1, r["slot"] - 1, 0))
            mensajes.setdefault(ini, []).append((p["salida"], "control_change", p["canal"] - 1, 7, p.get("nivel", 100)))
            sigue = loops[k + 1] if k + 1 < len(loops) else None
            if not (sigue is not None and sigue["desde"] == r["desde"] + r["pasos"] and sigue["pista"] == r["pista"]):
                mensajes.setdefault(fin, []).append((p["salida"], "control_change", p["canal"] - 1, 7, 0))   # calla al terminar
        esc = self.escucha
        # Bajo y sintes en armonía: dónde el bajo sigue los acordes y qué notas suyas son generadas.
        bloques_b, junto_en, del_bajo = bloques_por_compas(a), set(), set()
        if any((b or {}).get("junto") for b in a.get("armonia") or []):
            clips_b = a.get("clips") or {}
            suenan_b = [(r["pista"], (clips_b.get(r.get("clip")) or {}).get("contexto") if r.get("sigue", True) else None,
                         r["desde"] / PASOS, (r["desde"] + r["pasos"]) / PASOS) for r in a.get("regiones", []) if not r.get("inactiva")]
            if esc and esc.get("pasos"):
                suenan_b += [(v["pista"], v.get("contexto"), esc["desde"] / PASOS, (esc["desde"] + esc["pasos"]) / PASOS)
                             for v in [esc] + (esc.get("junto") or [])]
            junto_en = compases_del_bajo(a, pistas, suenan_b, bloques_b)
        dac_esc = {}
        tapas = {}   # pista → (desde, hasta) en pulsos: lo que se prueba reemplaza ese tramo
        if esc and esc["pista"] in pistas:
            if esc.get("pasos"):
                # Una propuesta en su lugar: suena en el tramo (repitiendo sus compases), y lo que
                # había ahí en esa pista calla mientras se prueba.
                ini, fin = esc["desde"] * TICKS_PASO, (esc["desde"] + esc["pasos"]) * TICKS_PASO
            else:
                # Lo que se prueba suena en loop en toda la pista (en lugar de sus regiones).
                lp = (a.get("loop") or {})
                ini = (lp["desde"] if lp.get("activo") else 0) * TICKS_POR_COMPAS
                fin = (lp["hasta"] if lp.get("activo") else max(finales[-1] // TICKS_POR_COMPAS if finales else 0, 16)) * TICKS_POR_COMPAS
            vuelta = esc["compases"] * TICKS_POR_COMPAS
            # Lo que se prueba puede sonar en varias pistas a la vez (un beat: la Circuit y la MC-101).
            juntas = [(v["pista"], como_en_la_linea(a, v, pistas[v["pista"]], ini, vuelta, finales), v.get("contexto"))
                      for v in [esc] + [j for j in esc.get("junto") or [] if j.get("pista") in pistas]]
            bloques_e = bloques_por_compas(a)
            arm_esc, arm_esc_pura = armonia_por_compas(a), armonia_por_compas(a, pura=True)
            arm_esc_c, arm_esc_c_pura = armonia_por_compas(a, centro=True), armonia_por_compas(a, pura=True, centro=True)
            for pid, notas_p, ctx_e in juntas:
                # El Taller manda el contexto armónico de lo que prueba: suena con la armonía de la parte donde
                # está (viaje, tono, acordes), igual que cuando queda como región en la línea de tiempo.
                ctx_e = ctx_e if ctx_e and arm_esc and (pistas[pid].get("tipo") not in ("bateria", "samples", "kit")) else None
                de_casa = pid in ("pads", "bajo")     # solo ellos siguen el centro del recorrido
                destinos_e = ((arm_esc_c if de_casa else arm_esc) if (ctx_e and (not ctx_e.get("pura") or pid == "pads"))
                              else (arm_esc_c_pura if de_casa else arm_esc_pura))
                p = pistas[pid]
                tapas[pid] = (ini, fin) if esc.get("pasos") else (0, 10 ** 9)
                slots = p.get("slots") or []
                for k in range(ini, fin, vuelta):
                    for t, nota, vel, dur, t_clip, transp in notas_p:
                        if k + t >= fin:
                            continue
                        if ctx_e is not None:
                            cc_e = (t_clip // TICKS_POR_COMPAS) % len(ctx_e["raices"])
                            dest = (k + t) // TICKS_POR_COMPAS
                            # «Solo el pad»: lo demás queda en la tónica, igual que en la línea de tiempo.
                            solo_pad = pid != "pads" and dest < len(bloques_e) and (bloques_e[dest] or {}).get("modo") == "progresion" and bloques_e[dest].get("guia") == "solo"
                            des = (arm_esc_c_pura if de_casa else arm_esc_pura) if solo_pad else destinos_e
                            ctx_n = ctx_e
                            if pid == "bajo" and dest in junto_en and ctx_e.get("pura"):
                                des, ctx_n = arm_esc_c, {"cerca": True}   # con los sintes, por el camino más corto
                            nota = max(0, min(127, mapear(nota, (ctx_e["tonica"], ctx_e["escala"], ctx_e["raices"][cc_e], ctx_e["tono"]),
                                                          _cerca(ctx_n, des[dest], bloques_e[dest] if dest < len(bloques_e) else None) if dest < len(des) else None)))
                            if pid == "bajo" and not transp % 12:
                                del_bajo.add((k + t, max(0, min(127, nota + transp))))
                        if transp:
                            nota = max(0, min(127, nota + transp))
                        if p.get("tipo") == "samples":
                            j = nota - NOTA_SLOT
                            if 0 <= j < len(slots) and slots[j]["muestra"]:
                                dac_esc.setdefault(k + t, []).append((slots[j]["muestra"], vel, slots[j]["lado"]))
                        else:
                            eventos.setdefault(k + t, []).append((p["salida"], p["canal"] - 1, nota, vel, min(dur, fin - k - t)))
        por_compas = armonia_por_compas(a)
        por_compas_pura = armonia_por_compas(a, pura=True)
        con_centro = armonia_por_compas(a, centro=True)
        con_centro_pura = armonia_por_compas(a, pura=True, centro=True)
        bloques = bloques_por_compas(a)
        tema = a.get("tema") or {}
        bend_canales = set()
        # Portamento del bajo: si alguna escena lo prende, las otras lo apagan.
        con_porta = bool(a.get("obra")) and any(((c.get("gen") or {}).get("ajustes") or {}).get("porta") for c in (a.get("clips") or {}).values())

        def armonia_en(compas):
            """(tónica, raíz del acorde, Tonalidad) del compás, para la capa de fin de frase."""
            arm = con_centro[compas] if compas < len(con_centro) else None
            if arm is None:
                if tema.get("tonica") not in NOTAS:
                    return None
                arm = (tema["tonica"], tema.get("escala", "frigio"), 0, 0)
            ton_nom = NOTAS[(NOTAS.index(arm[0]) + arm[3]) % 12]
            t = _ton(ton_nom, arm[1])
            raiz = t.nota(48 + t.tonica, arm[2], "escala") % 12
            return t.tonica, raiz, t
        cuenta = guia.cuentas(bloques, casas_por_compas(a))
        casas, traza = casas_por_compas(a), getattr(self, "traza", None)

        def guiada_en(bq, destinos, dest):
            """Donde las secuencias siguen los acordes: progresión con el pad guiando, o un viaje sin voces propias."""
            return destinos is por_compas or destinos is con_centro or bq["modo"] == "viaje"     # en el viaje el bajo «puro» también va
        dac = dac_esc
        regiones_c, clips_c = list(a.get("regiones", [])), dict(a.get("clips") or {})
        pp = pistas.get("pads")
        if pp is not None and pp.get("vivo") and getattr(self, "cfg", None):
            # El pad en vivo: en cada bloque de armonía sin una región congelada en la pista del pad.
            propias = [r for r in regiones_c if r["pista"] == "pads" and not r.get("inactiva")]
            for i, b in enumerate(a.get("armonia") or []):
                a0, b0 = b["desde"] * PASOS, (b["desde"] + b["compases"]) * PASOS
                if any(r["desde"] < b0 and a0 < r["desde"] + r["pasos"] for r in propias):
                    continue
                clip = pad_vivo(self.cfg, b)
                if clip and clip.get("notas"):
                    clips_c[f"_pad{i}"] = dict(clip, motor="pads")
                    regiones_c.append({"id": f"_pad{i}", "pista": "pads", "clip": f"_pad{i}", "desde": a0, "pasos": b0 - a0, "sigue": True})
        for r in regiones_c:
            if r.get("inactiva"):
                continue          # desactivada (tecla 0, como en Ableton): queda en la pista pero no suena
            p, clip = pistas.get(r["pista"]), clips_c.get(r["clip"])
            if p is None or clip is None:
                continue
            sin_tono = p.get("tipo") in ("bateria", "samples", "kit")
            ctx = clip.get("contexto") if r.get("sigue", True) and por_compas and not sin_tono else None
            transp = 0 if sin_tono else r.get("transponer", 0)
            fin_regiones = max(fin_regiones, -(-(r["desde"] + r["pasos"]) // PASOS))
            if p.get("mute") or (hay_solo and not p.get("solo")):
                continue
            base, largo = r["desde"] * TICKS_PASO, r["pasos"] * TICKS_PASO
            vuelta = clip["compases"] * TICKS_POR_COMPAS
            if not clip["notas"] or vuelta <= 0:
                continue
            calla = silencios_de(r, p, finales)
            recorte = r.get("recorte", 0) * TICKS_PASO
            es_pad = clip.get("motor") == "pads" or r["pista"] == "pads"
            notas_clip = aplicar_mods(clip["notas"], clip["compases"], clip.get("mods"), clip.get("contexto")) if clip.get("mods") else clip["notas"]
            if clip.get("tarjetas"):
                notas_clip = aplicar_tarjetas(notas_clip, clip["compases"], clip["tarjetas"], clip.get("contexto"))
            emitidas = []
            # Lo que en la app hacía el motor en vivo (ver goa/guia.py): solo con el contexto que pone «Una pantalla».
            apoya, manos = bool(ctx and ctx.get("guiada")), set((ctx or {}).get("manos") or ())
            ultimas = {}
            if apoya:
                for t, *_ in notas_clip:
                    ultimas[t // TICKS_POR_COMPAS] = max(t, ultimas.get(t // TICKS_POR_COMPAS, 0))
            for k in range(-recorte, largo, vuelta):   # el clip se repite; el recorte salta su comienzo
                for i_n, (t, nota, vel, dur) in enumerate(notas_clip):
                    ini = k + t
                    if ini < 0:
                        continue
                    if ini >= largo:
                        break
                    d = min(dur, largo - ini)   # la nota no pasa el final de la región
                    if any(a <= ini < b for a, b in calla):
                        continue                 # cae en un tramo callado
                    corte = min((a for a, _b in calla if a > ini), default=None)
                    if corte is not None:
                        d = min(d, corte - ini)  # una nota larga se corta donde empieza el silencio
                    tapa = tapas.get(r["pista"])
                    if tapa and tapa[0] <= base + ini < tapa[1]:
                        continue                 # tapado por lo que se está probando
                    if tapa and base + ini < tapa[0] < base + ini + d:
                        d = tapa[0] - base - ini
                    if ctx is not None:
                        # Sigue la armonía: de la del clip (en su compás) a la del tema (donde suena).
                        cc = (t // TICKS_POR_COMPAS) % len(ctx["raices"])
                        dest = (base + ini) // TICKS_POR_COMPAS
                        bq = bloques[dest] if dest < len(bloques) else None
                        guiada = bq is not None and bq["modo"] == "progresion" and bq.get("guia", "pad") == "pad"
                        solo_pad = bq is not None and bq["modo"] == "progresion" and bq.get("guia") == "solo"
                        de_casa = es_pad or r["pista"] == "bajo"
                        if es_pad:
                            destinos = por_compas          # el pad siempre toca los acordes
                        elif solo_pad:
                            destinos = por_compas_pura     # solo el pad cambia: lo demás queda en la tónica
                        elif guiada:
                            # El pad guía: lo generado siguiendo los acordes va con ellos; una secuencia pura
                            # queda en su lugar y se ajusta al acorde (abajo), como hace Yantra.
                            destinos = por_compas_pura if ctx.get("pura") else por_compas
                        else:
                            destinos = por_compas_pura if ctx.get("pura") else por_compas
                        if de_casa:
                            destinos = con_centro_pura if destinos is por_compas_pura else con_centro
                        ctx_n = ctx
                        if r["pista"] == "bajo" and dest in junto_en and ctx.get("pura"):
                            destinos, ctx_n = con_centro, {"cerca": True}   # con los sintes, por el camino más corto
                        conduce, original, origen = False, nota, (ctx["tonica"], ctx["escala"], ctx["raices"][cc], ctx["tono"])
                        d_ = _cerca(ctx_n, destinos[dest], bq) if dest < len(destinos) else None
                        if es_pad and d_ is not None and _es_drone(bq):
                            origen, d_ = (*origen[:2], 0, origen[3]), (*d_[:2], 0, d_[3])
                        en_viaje = d_ is not None and "voz" in ctx and bq is not None and bq["modo"] == "viaje" and bool(bq.get("voces")) and not cuenta[dest][1]
                        if en_viaje and any((not x[0].get("acordes")) for x in (casas[dest:dest + 1] or [None]) if x):
                            en_viaje = False             # una Tónica encima, sin acordes: el viaje está en pausa
                        if en_viaje:
                            paso_v = cuenta[dest][0] * PASOS + (8 if ctx.get("por_compas") else (base + ini) % TICKS_POR_COMPAS // TICKS_PASO)
                            ton_v = _ton(NOTAS[(NOTAS.index(d_[0]) + d_[3]) % 12], d_[1])
                            g_v, alreves = guia.voz_de_viaje(bq, ctx["voz"], paso_v, ton_v)
                            if alreves:
                                nota = guia.contraria(nota, _ton(NOTAS[(NOTAS.index(origen[0]) + origen[3]) % 12], origen[1]))
                            d_ = (d_[0], d_[1], g_v, d_[3])
                        nota = mapear(nota, origen, d_)
                        # Un recorrido que baja más de lo que el bajo alcanza a sonar: el bajo sube su octava y los demás siguen bajando.
                        baja = r["pista"] == "bajo" and d_ is not None and dest < len(casas) and casas[dest] is not None and casas[dest][0]["modo"] == "cambia" and casas[dest][1] < 0
                        if baja and 36 + NOTAS.index(d_[0]) + d_[3] < PISO_BAJO:
                            nota += 12
                        if en_viaje and not ctx.get("por_compas"):
                            nota = guia.sin_choque_viaje(nota, bq, paso_v, ton_v) if apoya and t not in manos else nota
                        elif apoya and d_ is not None and t not in manos and bq is not None and not bq.get("suelta") and guiada_en(bq, destinos, dest):
                            llevada = nota
                            nota = self._guiar(nota, t, destinos, dest, bq, r["pista"], ultimas, ctx, clip.get("seed"))
                            conduce = nota != llevada      # la nota de paso del bajo hacia el acorde que viene no se corrige
                        if baja and nota < PISO_BAJO:
                            nota += 12                   # una nota de paso bajo el piso
                        if traza is not None:
                            traza[(base + ini, original)] = nota
                        if ctx.get("color") and dest < len(destinos) and destinos[dest]:
                            # Escala propia: al final, grado por grado desde la que suena. Antes de la armonía se mezclaban las dos.
                            to, es, _g, tn = destinos[dest]
                            nota = mapear(nota, (to, es, 0, tn), (to, ctx["color"], 0, tn))
                        if r["pista"] == "bajo" and not transp % 12 and not conduce:
                            del_bajo.add((base + ini, max(0, min(127, nota + transp))))
                    n = max(0, min(127, nota + transp))
                    if p.get("tipo") == "samples":
                        slots = p.get("slots") or []
                        j = n - NOTA_SLOT
                        if 0 <= j < len(slots) and slots[j]["muestra"]:
                            dac.setdefault(base + ini, []).append((slots[j]["muestra"], vel, slots[j]["lado"]))
                        continue
                    if es_pad and ctx is not None and d > TICKS_POR_COMPAS - (base + ini) % TICKS_POR_COMPAS:
                        # Un acorde largo no se queda atrás si la armonía cambia mientras suena (una Tónica, un puente).
                        trozos = self._pad_en_trozos(notas_clip[i_n][1], t, base + ini, d, ctx, destinos, bloques, transp)
                        emitidas += [[x, p["salida"], p["canal"] - 1, y, vel, z] for x, y, z in trozos]
                        continue
                    emitidas.append([base + ini, p["salida"], p["canal"] - 1, n, vel, d])
            capa = p.get("fin") or {}
            if capa.get("activo") and not (self.escucha or {}).get("limpio") and not es_pad and p.get("tipo") == "notas":
                capa = dict(capa, _fines=fin_frase.fines(a.get("partes", []), capa))
                estilo_clip = str(((clip.get("gen") or {}).get("ajustes") or {}).get("estilo") or clip.get("estilo") or "").split(" ")[0]
                suya = str(((clip.get("gen") or {}).get("ajustes") or {}).get("su_escala") or "") if a.get("obra") else ""

                def en_su_tono(c, suya=suya):   # una secuencia con escala propia se adorna y resuelve en la suya
                    x = armonia_en(c)
                    return x if x is None or suya not in _escalas() else (x[0], x[1], _ton(NOTAS[x[0]], suya))
                bends = fin_frase.aplicar(emitidas, base, base + largo, p["id"], capa, a.get("fines") or {}, en_su_tono,
                                          estilo_clip, p["salida"], p["canal"] - 1,
                                          bool(((clip.get("gen") or {}).get("ajustes") or {}).get("remates")) and bool(a.get("obra")))
                for t_b, v in bends:
                    mensajes.setdefault(t_b, []).append((p["salida"], "pitchwheel", p["canal"] - 1, v, 0))
                if bends:
                    bend_canales.add((p["salida"], p["canal"] - 1))
                emitidas = [n for n in emitidas if base <= n[0] < base + largo]
            gb = ((clip.get("gen") or {}).get("ajustes") or {}) if p["id"] == "bajo" and a.get("obra") else {}
            if gb.get("arco") or gb.get("caida"):
                curva = motor_bajo.expresion([(x[0] - base, x[5]) for x in emitidas], gb, gb.get("seed_bajo"))
                for t_b, v in curva:
                    mensajes.setdefault(base + t_b, []).append((p["salida"], "pitchwheel", p["canal"] - 1, v, 0))
                if curva:
                    bend_canales.add((p["salida"], p["canal"] - 1))
            if p["id"] == "bajo" and con_porta:
                for cc, v in ((65, 127 if gb.get("porta") else 0), *(((5, max(0, min(127, int(gb.get("porta_tiempo", 30))))),) if gb.get("porta") else ())):
                    mensajes.setdefault(max(0, base - 1), []).append((p["salida"], "control_change", p["canal"] - 1, cc, v))
            for t_abs, sal, ch, n, vel, d in emitidas:
                eventos.setdefault(t_abs, []).append((sal, ch, n, vel, d))
        autos = {}
        for p in pistas.values():
            if p.get("mute") or (hay_solo and not p.get("solo")) or p.get("tipo") in ("looper", "samples"):
                continue
            for k, (paso, prog, _n) in enumerate(p.get("patches") or []):
                # Un poquito antes del paso, para que la primera nota ya suene con el patch nuevo.
                mensajes.setdefault(max(0, paso * TICKS_PASO - 2), []).append((p["salida"], "program_change", p["canal"] - 1, prog - 1, 0))
            for cc, pts in (p.get("auto") or {}).items():
                for t, v in curva_a_mensajes(pts):
                    autos.setdefault(t, []).append((p["id"], int(cc), p["salida"], p["canal"] - 1, v))
        for p in pistas.values():
            if p.get("tipo") == "bateria" and p.get("golpes") and not (self.escucha or {}).get("limpio") and not p.get("mute") and not (hay_solo and not p.get("solo")):
                golpes_fx(eventos, mensajes, p)
            if p.get("tipo") == "kit" and p.get("golpes") and not (self.escucha or {}).get("limpio") and not p.get("mute") and not (hay_solo and not p.get("solo")):
                # Un kit toca varios sonidos a la vez: el golpe es solo una nota (crash, swell…), sin cortar nada.
                for paso, nota, _s, vel, _d in p["golpes"]:
                    eventos.setdefault(paso * TICKS_PASO, []).append((p["salida"], p["canal"] - 1, nota, vel, TICKS_PASO * 4))
        bajo_en_armonia(eventos, pistas, armonia_en, del_bajo, bloques_b)
        limpio = bool((self.escucha or {}).get("limpio"))   # el Taller componiendo: sin efectos ni modificadores
        if not limpio:
            aplicar_energia(a, eventos, pistas, hay_solo)
        aplicar_sidechain(eventos, pistas, hay_solo)   # también componiendo en el Taller: ahí está su control
        bloques_mz = [] if limpio else a.get("mezcla") or []
        if bloques_mz:
            def a_la_armonia_de_a(nota, de, donde):
                """Una nota que B toca en el compás `de`, llevada a la armonía del compás `donde` (de A)."""
                if de >= len(por_compas_pura) or donde >= len(por_compas_pura):
                    return nota
                o, d = por_compas_pura[de], por_compas_pura[donde]
                return nota if o is None or d is None or o == d else max(0, min(127, mapear(nota, o, d)))
            cfg_sc = (getattr(self, "cfg", None) or {}).get("scatter") or {}
            cortes = [0] + finales[:-1]
            dj.aplicar(bloques_mz, eventos, mensajes, pistas, hay_solo, a_la_armonia_de_a, cortes,
                           (cfg_sc.get("salida", "MC-101"), int(cfg_sc.get("canal", 16)) - 1), finales[-1] if finales else None)
        fills = [] if limpio else fills_de_tonica(a, pistas)
        transiciones = [] if limpio else a.get("transiciones") or []
        if transiciones or fills:
            aplicar_transiciones(dict(a, transiciones=transiciones + fills), eventos, mensajes, pistas, hay_solo)
        if not limpio:
            anunciar_cambios(a, eventos, pistas)
        aplicar_delay(a, getattr(self, "cfg", None), mensajes)

        def tono_en(pulso):
            arm = armonia_en(pulso // TICKS_POR_COMPAS)
            if arm is None:
                return 2, (0, 1, 3, 5, 7, 8, 10)
            return arm[0], tuple(sorted({(n - arm[0]) % 12 for n in arm[2].notas}))
        microfreak.aplicar(dict(a, freak_fx=[]) if limpio else a, eventos, mensajes, pistas, hay_solo, tono_en)
        shrub_modulo.aplicar(a, mensajes, pistas, hay_solo)
        cc_ci = (getattr(self, "cfg", None) or {}).get("circuit") or {}
        self.filtro_claves = filtro_grupal.aplicar([dict(b, tipo=b["paso"]) for b in bloques_mz if b["tipo"] == "filtro"], mensajes, pistas,
                                                   (cc_ci.get("salida", "Circuit"), int(cc_ci.get("canal_control", 16)) - 1),
                                                   a.get("filtro_bajo_cc", 80), a.get("filtro_bajo"), a.get("filtro_bajo_reposo", 64))
        # Lo que mueve una transición también vuelve a su sitio al parar o al saltar el loop: su mensaje de
        # vuelta cae justo al final, y si ahí termina el loop no alcanzaba a salir.
        for tr in transiciones:
            cl, p = tr.get("filtro") or {}, pistas.get((tr.get("filtro") or {}).get("pista"))
            if tr.get("on", True) and cl.get("on") and p and p.get("salida"):
                self.filtro_claves.setdefault((p["salida"], p["canal"] - 1, cl["cc"]), max(0, cl.get("final", 127)))
            for pid in tr.get("hueco") or []:
                p = pistas.get(pid)
                if p and p.get("tipo") == "looper":
                    self.filtro_claves.setdefault((p["salida"], p["canal"] - 1, 7), p.get("nivel", 100))
        self.curvas_mod = self._modulacion(pistas, hay_solo, eventos, autos, finales, fin_regiones)
        # El valor de reposo de cada control que mueven la modulación o las curvas: vuelve ahí al parar.
        self.reposos = {}
        for p in pistas.values():
            if not p.get("salida") or p.get("mute") or (hay_solo and not p.get("solo")) or p.get("tipo") in ("looper", "samples"):
                continue
            base, curvas = {}, {int(cc) for cc, pts in (p.get("auto") or {}).items() if pts}
            for f in (p.get("mod") or {}).get("filas", []):
                if f.get("on"):
                    base.setdefault(f["cc"], f["centro"])
                    if f.get("espejo_cc", -1) >= 0:
                        base.setdefault(f["espejo_cc"], f["espejo_centro"])
            for cc, v in base.items():
                if cc in curvas:
                    continue      # ese control ya lo lleva una curva (el filtro de la escena, del Taller)
                self.reposos[(p["salida"], p["canal"] - 1, cc)] = v
        if limpio:      # sin modulación: esos controles se quedan en su centro. Las curvas (filtro de la escena) suenan.
            autos, self.curvas_mod = {}, {}
            for p in pistas.values():
                if not p.get("salida") or p.get("mute") or (hay_solo and not p.get("solo")) or p.get("tipo") in ("looper", "samples"):
                    continue
                for cc, pts in (p.get("auto") or {}).items():
                    for t, v in curva_a_mensajes(pts):
                        autos.setdefault(t, []).append((p["id"], int(cc), p["salida"], p["canal"] - 1, v))
        self._modula_clips(pistas, hay_solo, eventos, autos)
        if not limpio:
            self._cede_a_transiciones(transiciones, pistas, autos, mensajes)
        def ton_de():
            t = a["tema"]
            return NOTAS.index(t["tonica"]), NOTAS.index(t["tonica"]), _ton(t["tonica"], t["escala"])
        self.conv_zonas = [] if limpio or (self.escucha or {}).get("solo") or not a.get("conv") else conversacion.preparar(
            a, eventos, mensajes, autos, pistas, hay_solo, armonia_en, ton_de, self._cutoff)
        self.autos = autos
        self.bend_canales = bend_canales
        self.dac = dac
        _mezcla_kit(pistas, eventos)
        self.eventos = eventos
        self.mensajes = mensajes
        self.largo = max(finales[-1] // TICKS_POR_COMPAS if finales else 0, fin_regiones) * TICKS_POR_COMPAS

    def _modulacion(self, pistas, hay_solo, eventos, autos, finales, fin_regiones):
        """La matriz de modulación de cada pista: sus CC salen como la automatización (y reemplazan a la
        curva de ese CC, que pasa a ser su centro)."""
        largo = max(finales[-1] // TICKS_POR_COMPAS if finales else 0, fin_regiones) * TICKS_POR_COMPAS
        curvas = {}
        partes, x = [], 0
        for parte in (self.arreglo or {}).get("partes", []):
            partes.append((x, x + parte["compases"] * TICKS_POR_COMPAS, parte.get("tipo", "")))
            x += parte["compases"] * TICKS_POR_COMPAS
        bombos = {}
        for q in pistas.values():           # los golpes de bombo de las pistas que alguna fila pide como fuente
            if any(f.get("on") and f.get("fuente") == "bombo" and f.get("fuente_pista") == q["id"]
                   for r in pistas.values() for f in (r.get("mod") or {}).get("filas", [])):
                nb = _notas_bombo(q)
                bombos[q["id"]] = sorted((t, v) for t, xs in eventos.items() for (s, c, n, v, d) in xs
                                         if s == q["salida"] and c == q["canal"] - 1 and n in nb)
        for p in pistas.values():
            mod = p.get("mod") or {}
            filas = [f for f in mod.get("filas", []) if f.get("on")]
            if not filas or p.get("mute") or (hay_solo and not p.get("solo")) or p.get("tipo") in ("looper", "samples") or largo <= 0:
                continue
            notas = sorted((t, v) for t, xs in eventos.items() for (s, c, n, v, d) in xs
                           if s == p["salida"] and c == p["canal"] - 1)
            for cc, pts in modulacion.generar(filas, notas, largo, p.get("auto"), partes, bombos).items():
                curvas[(p["id"], cc)] = pts
        if curvas:
            for t in list(autos):
                autos[t] = [x for x in autos[t] if (x[0], x[1]) not in curvas]
            for (pid, cc), pts in curvas.items():
                p = pistas[pid]
                for t, v in pts:
                    autos.setdefault(t, []).append((pid, cc, p["salida"], p["canal"] - 1, v))
        return curvas

    def _cede_a_transiciones(self, transiciones, pistas, autos, mensajes):
        """Mientras barre el filtro de una transición, ese control es solo de ella: la curva de la pista (la que mueve su
        motor, la de la escena o la dibujada) espera, y en el uno sigue donde va, no donde terminó el barrido."""
        for tr in transiciones:
            cl = tr.get("filtro") or {}
            p = pistas.get(cl.get("pista"))
            if not tr.get("on", True) or not cl.get("on") or not p or not p.get("salida"):
                continue
            A, B, cc, destino = tr["desde"] * TICKS_PASO, tr["hasta"] * TICKS_PASO, cl["cc"], (p["salida"], p["canal"] - 1)
            for t in [t for t in autos if A <= t < B]:
                autos[t] = [x for x in autos[t] if (x[0], x[1]) != (p["id"], cc)]
            pts = self.curvas_mod.get((p["id"], cc)) or (p.get("auto") or {}).get(str(cc)) or []
            if pts and pts[0][0] <= B <= pts[-1][0]:
                sigue = next((v for t, v in pts if t == B), None)
                sigue = valor_en(pts, B) if sigue is None else sigue
                mensajes[B] = [(*m[:4], int(sigue)) if (m[0], m[1], m[2], m[3]) == (destino[0], "control_change", destino[1], cc) else m for m in mensajes.get(B, [])]

    def _modula_clips(self, pistas, hay_solo, eventos, autos):
        """La modulación que cada escena del Taller lleva en sus clips: vale solo mientras suena su región, parte de cero
        con ella y se suma a lo que ya haya ahí (el filtro de la escena, una curva dibujada o la matriz de la pista).
        Al terminar, el control vuelve a lo que diga la línea o a su base."""
        clips = (self.arreglo or {}).get("clips") or {}
        filas_de = lambda r: [f for f in ((clips.get(r.get("clip")) or {}).get("modula") or {}).get("filas", []) if f.get("on")]
        suenan = lambda p: p and p.get("salida") and not p.get("mute") and not (hay_solo and not p.get("solo")) and p.get("tipo") not in ("looper", "samples")
        regiones = sorted((r for r in (self.arreglo or {}).get("regiones") or [] if not r.get("inactiva") and suenan(pistas.get(r.get("pista"))) and filas_de(r)),
                          key=lambda r: r["desde"])
        if not regiones:
            return
        previos = {}            # (pista, cc) -> [(pulso, valor)] de antes: curvas y matriz de la pista
        for t in sorted(autos):
            for pid, cc, _s, _c, v in autos[t]:
                previos.setdefault((pid, cc), []).append((t, v))
        solo_clip = {}          # lo nuevo, por (pista, cc): {pulso: valor}
        fuentes = {f["fuente_pista"] for r in regiones for f in filas_de(r) if f["fuente"] == "bombo"}
        golpes = {}
        for q in pistas.values():
            if q["id"] in fuentes:
                nb = _notas_bombo(q)
                golpes[q["id"]] = sorted((t, v) for t, xs in eventos.items() for (s, c, n, v, _d) in xs
                                         if s == q["salida"] and c == q["canal"] - 1 and n in nb)
        for r in regiones:
            p, ini = pistas[r["pista"]], r["desde"] * TICKS_PASO
            fin = ini + r["pasos"] * TICKS_PASO
            notas = [(t - ini, v) for t, xs in eventos.items() if ini <= t < fin for (s, c, _n, v, _d) in xs
                     if s == p["salida"] and c == p["canal"] - 1]
            bombos = {k: [(t - ini, v) for t, v in xs if ini <= t < fin] for k, xs in golpes.items()}

            def antes(cc, t, pid=p["id"]):
                """El valor que ya tenía el control en `t` (el último mandado), o None."""
                xs = previos.get((pid, cc)) or []
                i = bisect.bisect_right(xs, (t, 999)) - 1
                return xs[i][1] if i >= 0 else None

            def dibujado(cc, a=ini, b=fin, pid=p["id"]):
                """¿Hay algo puesto aquí mismo? Si la curva es de otra parte, no cuenta: manda la base de la fila."""
                return (pid, cc) in self.curvas_mod or any(a <= x[0] < b for x in ((pistas[pid].get("auto") or {}).get(str(cc)) or []))
            filas, desfase = filas_de(r), r.get("recorte", 0) * TICKS_PASO
            de_aqui = {cc: dibujado(cc) for cc in modulacion._por_cc(filas)}
            salen = modulacion.en_clip(filas, notas, fin - ini, bombos, desfase, clips[r["clip"]]["compases"] * TICKS_POR_COMPAS,
                                       lambda cc, t, a=ini: antes(cc, a + t) if de_aqui[cc] else None)
            for cc, fs in modulacion._por_cc(filas).items():
                clave, canal = (p["id"], cc), (p["salida"], p["canal"] - 1, cc)
                d = solo_clip.setdefault(clave, dict(previos.get(clave) or []))
                vuelve = antes(cc, fin)
                for t in [t for t in d if ini <= t < fin]:
                    del d[t]
                for t, v in salen[cc]:
                    d[ini + t] = v
                # Lo que dibuja «Goa to Psytrance» parte de 0: al terminar vuelve abierto (o al punto del patch), no a 0.
                base = Reposo(110) if fs[0].get("semilla") == goapsy.MARCA else fs[0]["centro"]
                d.setdefault(fin, base if vuelve is None else vuelve)
                aqui = antes(cc, ini) if de_aqui[cc] else None
                self.reposos.setdefault(canal, base if aqui is None else aqui)
        for t in list(autos):
            autos[t] = [x for x in autos[t] if (x[0], x[1]) not in solo_clip]
        for (pid, cc), d in solo_clip.items():
            p, pts, ultimo = pistas[pid], [], None
            for t, v in sorted(d.items()):
                if v == ultimo and not isinstance(v, Reposo):
                    continue
                if pts and t - pts[-1][0] > modulacion.PASO_CC:
                    pts.append([t - 1, ultimo])      # se mantiene hasta aquí (al saltar el loop no se inventa una rampa)
                pts.append([t, v])
                autos.setdefault(t, []).append((pid, cc, p["salida"], p["canal"] - 1, v))
                ultimo = v
            self.curvas_mod[(pid, cc)] = pts

    @staticmethod
    def _cutoff(pista):
        from . import obra
        return obra.cc_filtro(pista)[0]

    def _loop(self):
        esc = self.escucha
        if esc and esc.get("loop") and esc.get("pasos"):
            # Probando algo en un tramo: el loop se ajusta solo a sus compases.
            return (esc["desde"] // PASOS) * TICKS_POR_COMPAS, -(-(esc["desde"] + esc["pasos"]) // PASOS) * TICKS_POR_COMPAS
        lp = (self.arreglo or {}).get("loop") or {}
        if lp.get("activo"):
            return lp["desde"] * TICKS_POR_COMPAS, lp["hasta"] * TICKS_POR_COMPAS
        return None

    def start(self):
        self.historia.clear()
        self.dac_ult = -1
        self._t_ultimo = None
        self.charla.partir()
        self.preparar = True      # en el primer pulso: los samples del kit de cada pista de batería
        a = self.arreglo or {}
        lp = self._loop()
        self.pos = lp[0] if lp else int(a.get("desde", 0)) * TICKS_POR_COMPAS
        self.dac_ult = self.pos - 1
        self.reponer_delay = True    # en el primer pulso: el delay completo, partas donde partas
        self.corriendo = True

    def _al_pad(self, enviar):
        """Las notas de la batería de la MC-101 salen al pad que elegiste para cada sonido (goa/kit_mc.py)."""
        abiertos = self.__dict__.setdefault("pads_abiertos", {})
        if getattr(enviar, "al_pad", False) or not (kit_mc.leer()["pads"] or abiertos):
            return enviar
        kits = {(p.get("salida"), p.get("canal", 0) - 1) for p in (self.arreglo or {}).get("pistas", []) if p.get("tipo") == "kit"}

        def manda(salida, tipo, canal, a, b):
            if tipo == "note_on" and (salida, canal) in kits:
                abiertos[(salida, canal, a)] = a = kit_mc.pad(a)
            elif tipo == "note_off":                      # se suelta el pad que se tocó, aunque lo hayas cambiado entremedio
                a = abiertos.pop((salida, canal, a), a)
            return enviar(salida, tipo, canal, a, b)
        manda.al_pad = True
        return manda

    def _abrir_filtros(self, enviar):
        """Lo que el filtro grupal dejó cerrado vuelve a abierto (Stop, salto del loop, clip borrado)."""
        movidos = getattr(self, "filtro_movido", {})
        for (salida, canal, cc), abierto in movidos.items():
            enviar(salida, "control_change", canal, cc, abierto)
        movidos.clear()

    def _movio(self, salida, canal, cc):
        v = getattr(self, "reposos", {}).get((salida, canal, cc))
        if v is not None:
            if not hasattr(self, "mod_movido"):
                self.mod_movido = {}
            self.mod_movido[(salida, canal, cc)] = v

    def soltar(self, enviar):
        enviar = self._al_pad(enviar)
        self._abrir_filtros(enviar)
        self.charla.soltar(enviar)
        movidos = getattr(self, "mod_movido", {})      # modulación y curvas: a su reposo
        for (salida, canal, cc), v in movidos.items():
            enviar(salida, "control_change", canal, cc, v)
        movidos.clear()
        for _fin, salida, canal, nota in self.sonando:
            enviar(salida, "note_off", canal, nota, 0)
        self.sonando = []
        for salida, canal in getattr(self, "bend_canales", ()):
            enviar(salida, "pitchwheel", canal, 0, 0)   # el pitch bend de los adornos vuelve siempre a 0

    def soltar_lo_quitado(self, enviar):
        """Después de cambiar el arreglo: apaga solo las notas que ya no deberían estar sonando aquí
        (borradas, movidas, calladas); las demás siguen y terminan donde diga el arreglo nuevo."""
        enviar = self._al_pad(enviar)
        self._abrir_filtros(enviar)      # si el clip de filtro sigue ahí, vuelve a cerrar en el próximo paso
        for clave, v in list(getattr(self, "mod_movido", {}).items()):
            if clave in self.reposos:
                continue                 # sigue modulado (o con su reposo): no se corta
            # Se quitó esa modulación mientras sonaba: el control vuelve a su curva o a su base, no queda donde lo pilló.
            salida, canal, cc = clave
            curva = next((pts for p in (self.arreglo or {}).get("pistas", []) if (p.get("salida"), p.get("canal", 0) - 1) == (salida, canal)
                          for c, pts in (p.get("auto") or {}).items() if int(c) == cc and pts), None)
            enviar(salida, "control_change", canal, cc, v if curva is None else curva[0][1] if self.pos < curva[0][0] else valor_en(curva, self.pos))
            del self.mod_movido[clave]
        if self.sonando:
            vigentes = {}
            for t, eventos in self.eventos.items():
                if t < self.pos:
                    for salida, canal, nota, _vel, dur in eventos:
                        if t + dur > self.pos:
                            vigentes[(salida, canal, nota)] = t + dur
            vigentes.update(self.charla.vigentes(self.conv_zonas, self.pos))
            quedan = []
            for _fin, salida, canal, nota in self.sonando:
                fin = vigentes.get((salida, canal, nota))
                if fin is None or not self.activo:
                    enviar(salida, "note_off", canal, nota, 0)
                else:
                    quedan.append((fin, salida, canal, nota))
            self.sonando = quedan
        for salida, canal in getattr(self, "bend_canales", ()):
            enviar(salida, "pitchwheel", canal, 0, 0)

    def stop(self, enviar):
        enviar = self._al_pad(enviar)
        if self.sampler is not None:
            self.sampler.callar()
        if self.grabando:
            self.cerrar_toma()    # parar cierra la toma (la grabación sigue armada para la próxima)
        self.corriendo = False
        self.soltar(enviar)
        self.charla.z = None      # detenida: no hay nada sonando que mutar

    def tick(self, enviar):
        """Un pulso del reloj (24 por negra)."""
        enviar = self._al_pad(enviar)
        if not self.corriendo:
            return
        ahora = time.monotonic()
        if self.t_externo:
            self.t_pulso = self.t_externo
        elif self._t_ultimo is not None and 0 < ahora - self._t_ultimo < 0.1:
            self.t_pulso += (ahora - self._t_ultimo - self.t_pulso) * 0.05   # el tempo real, suavizado
        self._t_ultimo = ahora
        lp = self._loop()
        if lp and not lp[0] <= self.pos < lp[1]:
            self.soltar(enviar)
            if self.pos >= lp[1] or self.pos % TICKS_POR_COMPAS == 0:
                vuelta = self.pos >= lp[1]
                fin = self.pos
                self.pos = lp[0]   # (fuera del loop: espera el uno para saltar, sin cortar a mitad de compás)
                self.preparar = True
                # Los samples del comienzo del loop ya se pidieron por adelantado (después del final).
                self.dac_ult = lp[0] + (self.dac_ult - fin) if vuelta and self.dac_ult >= fin else self.pos - 1
        elif not lp and self.largo and self.pos >= self.largo:
            self.soltar(enviar)
            self.pos = 0     # al final vuelve a empezar (como la cadena de escenas de la Circuit)
            self.preparar = True
            self.dac_ult = -1
        if getattr(self, "preparar", False):
            self.preparar = False
            self._preparar(enviar)
        if getattr(self, "reponer_delay", False):
            self.reponer_delay = False
            for salida, canal, cc, v in delay_en(self.arreglo or {}, getattr(self, "cfg", None), self.pos):
                enviar(salida, "control_change", canal, cc, v)
            self._fx(enviar, forzar=True)
        else:
            self._fx(enviar)      # entró otra parte (o cambiaste sus efectos): solo lo distinto
        self._enviar = enviar
        if self.dac and self.sampler is not None:
            self._disparar_dac(lp)
        if self.grabando:
            r = self.toma_rango
            self.toma_rango = [self.pos, self.pos + 1] if r is None else [min(r[0], self.pos), max(r[1], self.pos + 1)]
        self.charla.antes(self.conv_zonas, self.pos, enviar)
        for pid, cc, salida, canal, v in self.autos.get(self.pos, ()):
            if self.grabando and self._tocando(pid, cc):
                continue      # la perilla manda: no pelear con la curva que había
            enviar(salida, "control_change", canal, cc, v)
            self._movio(salida, canal, cc)
        if self.sonando:
            quedan = []
            for s in self.sonando:
                if s[0] <= self.pos:
                    enviar(s[1], "note_off", s[2], s[3], 0)
                else:
                    quedan.append(s)
            self.sonando = quedan
        for salida, tipo, canal, a, b in self.mensajes.get(self.pos, ()):
            if tipo == "program_change":
                self._patch(enviar, salida, canal, a)
                continue
            if tipo in ("freak", "shrub") and self.charla.se_queda(self.conv_zonas, self.pos, lp, salida, canal):
                continue
            enviar(salida, tipo, canal, a, b)
            if tipo in ("freak", "shrub"):
                continue
            abierto = getattr(self, "filtro_claves", {}).get((salida, canal, a))
            if tipo == "control_change" and abierto is not None:
                if not hasattr(self, "filtro_movido"):
                    self.filtro_movido = {}
                if b == abierto:
                    self.filtro_movido.pop((salida, canal, a), None)
                else:
                    self.filtro_movido[(salida, canal, a)] = abierto
        for salida, canal, nota, vel, dur in [*self.eventos.get(self.pos, ()), *self.charla.notas(self.pos)]:
            # La misma nota que ya suena en esa máquina: se corta antes de volver a tocarla.
            for s in [s for s in self.sonando if s[1:] == (salida, canal, nota)]:
                enviar(salida, "note_off", canal, nota, 0)
                self.sonando.remove(s)
            enviar(salida, "note_on", canal, nota, vel)
            self.sonando.append((td3.fin(salida, canal, self.pos, self.pos + dur), salida, canal, nota))
        self.historia.append(self.pos)
        self.pos += 1

    def _disparar_dac(self, lp):
        """Los samples van por adelantado (lo que tarda el audio de la Raspberry): se piden unos
        pulsos antes, con el retraso justo para que suenen en su lugar."""
        comp = self.sampler.ajustes.get("compensa_ms", 45) / 1000
        antes = self.adelanto * self.t_pulso       # lo que falta para que suene este pulso
        k = max(1, int(comp / max(0.004, self.t_pulso)) + 1 - self.adelanto)
        hasta = self.pos + k
        v = max(self.dac_ult + 1, self.pos)
        while v <= hasta:
            real = v
            if lp and v >= lp[1]:
                real = lp[0] + (v - lp[1])
            elif not lp and self.largo and v >= self.largo:
                real = v - self.largo
            for muestra, vel, lado in self.dac.get(real, ()):
                self.sampler.disparar(muestra, vel, lado, max(0.0, (v - self.pos) * self.t_pulso + antes - comp))
            v += 1
        self.dac_ult = hasta

    def _patch(self, enviar, salida, canal, prog):
        """Manda el patch solo si cambia: al dar la vuelta el loop no se vuelve a mandar el mismo, así
        no pisa lo que se está probando o editando en la máquina."""
        if not hasattr(self, "patch_enviado"):
            self.patch_enviado = {}
        if self.patch_enviado.get((salida, canal)) != prog:
            self.patch_enviado[(salida, canal)] = prog
            enviar(salida, "program_change", canal, prog, 0)
            c = (getattr(self, "cfg", None) or {}).get("circuit") or {}
            if salida == c.get("salida", "Circuit") and canal + 1 in fx_circuit.SINTES:
                getattr(self, "fx_puesto", {}).pop(canal, None)     # el patch pisó sus efectos: se reponen
                self._fx(enviar, (canal,), forzar=True)

    def _fx_de_parte(self, n):
        """Efectos del Synth n en la parte que suena: los del tema y, encima, los de la escena."""
        a = self.arreglo or {}
        valores, x = dict((a.get("tema") or {}).get("fx") or {}), 0
        for parte in a.get("partes") or []:
            x += parte["compases"] * TICKS_POR_COMPAS
            if self.pos < x:
                valores.update(parte.get("fx") or {})
                break
        return {clave: (v, lista) for clave, v, lista in fx_circuit.de_sinte(valores, n)}

    def _fx(self, enviar, canales=(0, 1), forzar=False):
        """Pone los efectos de cada sinte al cambiar de parte. Si la escena deja de usar alguno, recarga el patch
        (es la única forma de que vuelva a como viene) y vuelve a poner los suyos."""
        salida = ((getattr(self, "cfg", None) or {}).get("circuit") or {}).get("salida", "Circuit")
        if not hasattr(self, "fx_puesto"):
            self.fx_puesto = {}
        for canal in canales:
            quiero = self._fx_de_parte(canal + 1)
            antes = self.fx_puesto.get(canal, {})
            ahora = {clave: v for clave, (v, _l) in quiero.items()}
            if ahora == antes and not forzar:
                continue
            todo = forzar
            patch = getattr(self, "patch_enviado", {}).get((salida, canal))
            if set(antes) - set(ahora) and patch is not None:
                enviar(salida, "program_change", canal, patch, 0)
                todo = True
            for clave, (v, lista) in quiero.items():
                if todo or antes.get(clave) != v:
                    for cc, x in lista:
                        enviar(salida, "control_change", canal, cc, x)
            self.fx_puesto[canal] = ahora

    def _preparar(self, enviar):
        """Al empezar a tocar o al saltar (loop, vuelta al comienzo): los samples del kit de las
        baterías, el patch y el valor de cada automatización que valen en este punto."""
        from .bateria import CC_SAMPLE
        for (salida, canal), lista in microfreak.estado_en(self.mensajes, self.pos).items():
            enviar(salida, "freak", canal, self.charla.parche(self.conv_zonas, self.pos, salida, canal, lista), 0)     # la MicroFreak, como tiene que estar en este punto
        for (salida, canal), lista in shrub_modulo.estado_en(self.mensajes, self.pos).items():
            enviar(salida, "shrub", canal, self.charla.parche(self.conv_zonas, self.pos, salida, canal, lista), 0)     # y la FM-1
        a = self.arreglo or {}
        pistas = a.get("pistas", [])
        hay_solo = any(p.get("solo") for p in pistas)
        for p in pistas:
            if p.get("mute") or (hay_solo and not p.get("solo")) or p.get("tipo") in ("looper", "samples"):
                continue
            if p.get("tipo") == "bateria":
                for k, smp in enumerate(p.get("samples") or []):
                    if smp is not None and smp >= 0:
                        enviar(p["salida"], "control_change", p["canal"] - 1, CC_SAMPLE[k + 1], smp)
            vale = [x for x in (p.get("patches") or []) if x[0] * TICKS_PASO - 2 < self.pos]
            if vale:
                self._patch(enviar, p["salida"], p["canal"] - 1, vale[-1][1] - 1)
            if (self.escucha or {}).get("limpio"):
                for (salida, canal, cc), v in self.reposos.items():
                    if (salida, canal) == (p["salida"], p["canal"] - 1):
                        enviar(salida, "control_change", canal, cc, v)
            for cc, pts in (p.get("auto") or {}).items():
                # Antes del primer punto vale el primero: si quedó cerrado de una escucha anterior (paraste
                # a mitad de un break, por ejemplo), al volver a tocar la máquina recupera su valor.
                v = valor_en(pts, self.pos) if pts and self.pos >= pts[0][0] else (pts[0][1] if pts else None)
                if v is not None:
                    enviar(p["salida"], "control_change", p["canal"] - 1, int(cc), v)
                    self._movio(p["salida"], p["canal"] - 1, int(cc))
            for (pid_m, cc_m), pts in self.curvas_mod.items():
                if pid_m == p["id"]:
                    v = valor_en(pts, self.pos)
                    if v is not None:
                        enviar(p["salida"], "control_change", p["canal"] - 1, int(cc_m), v)
                        self._movio(p["salida"], p["canal"] - 1, int(cc_m))

    # --- Grabar perillas (automatización) y MIDI learn ---

    def _tocando(self, pid, cc):
        t = self.tocado.get((pid, cc))
        if t is None:
            return False
        return self.modo_toma != "touch" or abs(self.pos - t) <= 48

    def recibir(self, puerto, canal, cc, valor, enviar=None):
        """Un CC que llega de cualquier máquina (canal 1-16). Lo muestra en el monitor; si estás
        aprendiendo, queda asignado; si una asignación lo usa, lo reenvía; y si estás grabando,
        se graba en la pista de esa máquina (o en la asignada)."""
        self.monitor = (self.monitor + [[puerto, canal, cc, valor]])[-12:]
        a = self.arreglo or {}
        if self.aprendiendo:
            ap = self.aprendiendo
            self.aprendiendo = None
            lista = [x for x in a.get("aprender", []) if not (x["puerto"] == puerto and x["canal"] == canal and x["cc"] == cc)]
            lista.append({"puerto": puerto, "canal": canal, "cc": cc, "pista": ap["pista"], "cc_destino": ap["cc_destino"]})
            a["aprender"] = lista
            self._cambio()
            return
        destinos = []
        for x in a.get("aprender", []):
            if x["canal"] == canal and x["cc"] == cc and x["puerto"] and x["puerto"].lower() in puerto.lower():
                p = next((q for q in a.get("pistas", []) if q["id"] == x["pista"]), None)
                if p:
                    destinos.append((p, x["cc_destino"]))
                    if enviar:
                        enviar(p["salida"], "control_change", p["canal"] - 1, x["cc_destino"], valor)
        if not destinos:
            for p in a.get("pistas", []):
                if p.get("tipo") != "looper" and p["canal"] == canal and p["salida"] and p["salida"].lower() in puerto.lower():
                    destinos.append((p, cc))
        if not (self.grabando and self.corriendo):
            return
        armadas = [p for p in a.get("pistas", []) if p.get("rec")]
        for p, c in destinos:
            if armadas and not p.get("rec"):
                continue
            self.toma.setdefault((p["id"], c), {})[self.pos_viva()] = valor
            self.tocado[(p["id"], c)] = self.pos_viva()

    def grabar(self, si, modo=None):
        """Prende o apaga la grabación de perillas. Al apagar (o al parar) la toma queda en el arreglo."""
        if modo in ("escribir", "latch", "touch"):
            self.modo_toma = modo
        if si and not self.grabando:
            self.toma, self.toma_rango, self.tocado = {}, None, {}
        elif not si and self.grabando:
            self.cerrar_toma()
        self.grabando = bool(si)

    def cerrar_toma(self):
        if not self.toma:
            return False
        a = self.arreglo or {}
        pistas = {p["id"]: p for p in a.get("pistas", [])}
        desde, hasta = self.toma_rango or (0, 0)
        for (pid, cc), nuevos in self.toma.items():
            p = pistas.get(pid)
            if p is None:
                continue
            auto = p.setdefault("auto", {})
            auto[str(cc)] = mezclar_toma(auto.get(str(cc), []), nuevos, self.modo_toma, desde, hasta)
        if a.get("obra"):
            from . import obra                       # el tema vive en escenas: la toma queda en sus secuencias
            obra.recoger_toma(a, list(self.toma), desde, hasta)
        self.toma, self.toma_rango, self.tocado = {}, None, {}
        self._cambio()
        return True

    def pedal(self):
        """Lo que el tema le pide al pedal Zoom donde va sonando: lo de la escena o, si no tiene, lo del tema."""
        a = self.arreglo or {}
        if not self.activo:
            return None
        c, ini = self.pos_viva() // TICKS_POR_COMPAS, 0
        for p in a.get("partes", []):
            ini += p["compases"]
            if c < ini:
                return p.get("stomp") or (a.get("tema") or {}).get("stomp")
        return (a.get("tema") or {}).get("stomp")

    def _cambio(self):
        a = self.arreglo or {}
        a["rev"] = a.get("rev", 0) + 1
        self.compilar()
        if self.al_cambiar:
            self.al_cambiar(a)

    def estado(self):
        pos = self.pos_viva()
        return {"activo": self.activo, "corriendo": self.corriendo, "pos": pos,
                "compas": pos / TICKS_POR_COMPAS, "largo": self.largo // TICKS_POR_COMPAS,
                "grabando": self.grabando, "modo_toma": self.modo_toma, "aprendiendo": self.aprendiendo,
                "monitor": self.monitor, "rev": (self.arreglo or {}).get("rev", 0),
                "toma": sum(len(v) for v in self.toma.values()),
                "escuchando": bool(self.escucha), "escucha_solo": bool((self.escucha or {}).get("solo")),
                **({"conv": cv} if (cv := self.charla.estado()) else {})}
