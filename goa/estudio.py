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

import copy
import json
import logging
import os
import threading
from pathlib import Path

from . import forma

log = logging.getLogger("goa.estudio")

TICKS_POR_COMPAS = 96
PASOS = 16                 # pasos (semicorcheas) por compás
TICKS_PASO = 6
MAX_COMPASES_CLIP = 64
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
    return res


def partes_de(cfg):
    return [{"nombre": p.get("nombre", f"Parte {i + 1}"), "compases": int(p.get("compases", 16)),
             "tipo": p.get("tipo", "")} for i, p in enumerate(cfg.get("parte", []))] or \
        [{"nombre": f"Parte {i + 1}", "compases": 16, "tipo": ""} for i in range(8)]


def nuevo(cfg):
    """Un arreglo vacío con una pista por motor y las partes del tema."""
    pistas = []
    principales = {"bajo", "pads", "looper"}
    for k, (mid, nombre, salida, canal, tipo) in enumerate(motores_de(cfg, con_looper=True)):
        if mid.startswith("sec") or mid in principales:
            pistas.append({"id": mid, "nombre": nombre, "salida": salida, "canal": canal, "tipo": tipo,
                           "color": COLORES[k % len(COLORES)], "mute": False, "solo": False, "calla_antes": 0})
    return {"version": 1, "activo": False, "partes": partes_de(cfg), "pistas": pistas,
            "clips": {}, "regiones": [], "loop": {"activo": False, "desde": 0, "hasta": 16}, "desde": 0}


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
    """Limpia un arreglo que llega de la app (nunca confiar en lo que llega)."""
    if not isinstance(datos, dict):
        raise ValueError("El arreglo tiene que ser un objeto")
    partes = []
    for p in (datos.get("partes") or [])[:64]:
        partes.append({"nombre": str(p.get("nombre", ""))[:32], "compases": _num(p.get("compases"), 16, 1, 256),
                       "tipo": str(p.get("tipo", ""))[:16]})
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
                       "tipo": "looper" if p.get("tipo") == "looper" else "notas",
                       "nivel": _num(p.get("nivel"), 100, 0, 127),
                       "calla_antes": _num(p.get("calla_antes"), 0, 0, 16)})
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
                                "compases": compases, "notas": notas}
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
                         "transponer": _num(r.get("transponer"), 0, -24, 24),
                         "calla_fin": _num(r.get("calla_fin"), 0, 0, 64), "silencios": sorted(silencios)})
    lp = datos.get("loop") or {}
    desde = _num(lp.get("desde"), 0, 0, 4096)
    loop = {"activo": bool(lp.get("activo")), "desde": desde, "hasta": _num(lp.get("hasta"), desde + 8, desde + 1, 4097)}
    return {"version": 1, "activo": bool(datos.get("activo")), "partes": partes, "pistas": pistas, "clips": clips,
            "regiones": regiones, "loop": loop, "desde": _num(datos.get("desde"), 0, 0, 4096)}


def leer():
    try:
        return validar(json.loads(_RUTA.read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        if _RUTA.exists():
            log.warning("No pude leer %s: %s", _RUTA, e)
        return None


def escribir(arreglo):
    tmp = _RUTA.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(arreglo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(_RUTA)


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
    from . import anclas, bajo, generador, pads, raga
    return {"secuencia": {"estilo": [e for e in generador.ESTILOS if e not in ("roll", "biblioteca")],
                          "figura_clasico": list(generador.FIGURAS), "figura_psy": list(generador.FIGURAS_PSY),
                          "posicion": list(generador.POSICIONES), "raga": list(raga.NOMBRES),
                          "ancla": list(anclas.MOTORES["secuencia"])},
            "bajo": {"estilo": [e for e in bajo.ESTILOS if e != "tresillo"], "ancla": list(anclas.MOTORES["bajo"])},
            "pads": {"progresion": [p for p in pads.PROGRESIONES if p != "aleatoria"], "ancla": list(anclas.MOTORES["pads"])}}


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
    try:
        return normalizar(c)
    except ConfigError as e:
        raise ValueError(str(e)) from e


def capturar(cfg, motor_id, compases=4, parte=None, ajustes=None):
    """Las notas que toca `motor_id` (sec0…, bajo, pads) durante `compases` compases.

    Devuelve un clip {nombre, origen, compases, notas}. Simula el motor con la nota larga
    sostenida (como la Circuit), descarta el primer compás (arranque) y toma los siguientes."""
    from .motor import Motor
    compases = _num(compases, 4, 1, MAX_COMPASES_CLIP)
    c = config_de_parte(cfg, parte)
    motores = {m[0]: m for m in motores_de(c)}
    if motor_id not in motores:
        raise ValueError("Ese motor no existe")
    _mid, nombre, salida, canal, _tipo = motores[motor_id]
    c = _con_ajustes(c, motor_id, ajustes)
    canal0 = canal - 1
    # Solo suena lo que se captura (los pads siguen guiando la armonía aunque no suenen).
    for i, s in enumerate(c.get("secuencia", [])):
        if f"sec{i}" != motor_id and (s["salida"], int(s["canal"])) == (salida, canal):
            s["activa"] = False
    if motor_id.startswith("sec"):
        c["secuencia"][int(motor_id[3:])]["activa"] = True
    elif motor_id == "bajo":
        c["bajo"]["activo"] = True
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

    m = Motor(c, enviar)
    ref["m"] = m
    m.start()
    total = (compases + 1) * TICKS_POR_COMPAS
    for tick in range(total):
        m.reloj()
        if tick % TICKS_POR_COMPAS == 1:
            for ch in sorted(m.disparos):
                if m.disparos[ch].raiz is None:
                    m.nota_on(ch, 41)
    m.stop()
    inicio, fin = TICKS_POR_COMPAS, total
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
    return {"nombre": " · ".join(x for x in (estilo or nombre, nombre_parte, f"{compases}c") if x),
            "origen": f"{motor_id}" + (f"@{parte}" if parte is not None else ""),
            "motor": motor_id, "parte": nombre_parte, "estilo": estilo, "seed": str(sec.get("seed", "")),
            "fav": False, "compases": compases, "notas": res}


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


# --- El reproductor ---

class Estudio:
    """Toca el arreglo con el reloj del motor. Todo se llama con el candado del motor."""

    def __init__(self, arreglo=None):
        self.arreglo = arreglo
        self.activo = bool(arreglo and arreglo.get("activo"))
        self.pos = 0              # pulso del arreglo que suena ahora
        self.corriendo = False
        self.sonando = []         # [(fin, salida, canal, nota)]
        self.eventos = {}         # pulso -> [(salida, canal, nota, vel, dur)]
        self.mensajes = {}        # pulso -> [(salida, tipo, canal, a, b)]: Program Change y CC (el Looper)
        self.escucha = None       # {pista, notas, compases}: el explorador prueba algo en esa pista (en loop)
        self.largo = 0            # pulsos del arreglo (las partes o la última región)
        self._lock = threading.Lock()
        self.compilar()

    # El arreglo puede cambiar con el tema sonando: se recompila y lo que suena sigue.
    def poner(self, arreglo):
        self.arreglo = arreglo
        self.activo = bool(arreglo.get("activo"))
        self.compilar()

    def compilar(self):
        a = self.arreglo or {}
        pistas = {p["id"]: p for p in a.get("pistas", [])}
        hay_solo = any(p.get("solo") for p in pistas.values())
        eventos = {}
        fin_regiones = 0
        # Dónde termina cada parte (pulsos): una pista con «calla antes» calla los últimos N pasos.
        finales, x = [], 0
        for parte in a.get("partes", []):
            x += parte["compases"] * TICKS_POR_COMPAS
            finales.append(x)
        mensajes = {}
        loops = sorted((r for r in a.get("regiones", []) if (pistas.get(r["pista"]) or {}).get("tipo") == "looper"),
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
        tapa = None   # (pista, desde, hasta) en pulsos: lo que se prueba reemplaza ese tramo
        if esc and esc["pista"] in pistas:
            p = pistas[esc["pista"]]
            if esc.get("pasos"):
                # Una propuesta en su lugar: suena en el tramo (repitiendo sus compases), y lo que
                # había ahí en esa pista calla mientras se prueba.
                ini, fin = esc["desde"] * TICKS_PASO, (esc["desde"] + esc["pasos"]) * TICKS_PASO
                tapa = (esc["pista"], ini, fin)
            else:
                # Lo que se prueba suena en loop en toda la pista (en lugar de sus regiones).
                lp = (a.get("loop") or {})
                ini = (lp["desde"] if lp.get("activo") else 0) * TICKS_POR_COMPAS
                fin = (lp["hasta"] if lp.get("activo") else max(finales[-1] // TICKS_POR_COMPAS if finales else 0, 16)) * TICKS_POR_COMPAS
                tapa = (esc["pista"], 0, 10 ** 9)
            vuelta = esc["compases"] * TICKS_POR_COMPAS
            for k in range(ini, fin, vuelta):
                for t, nota, vel, dur in esc["notas"]:
                    if k + t < fin:
                        eventos.setdefault(k + t, []).append((p["salida"], p["canal"] - 1, nota, vel, min(dur, fin - k - t)))
        for r in a.get("regiones", []):
            p, clip = pistas.get(r["pista"]), (a.get("clips") or {}).get(r["clip"])
            if p is None or clip is None:
                continue
            fin_regiones = max(fin_regiones, -(-(r["desde"] + r["pasos"]) // PASOS))
            if p.get("mute") or (hay_solo and not p.get("solo")):
                continue
            base, largo = r["desde"] * TICKS_PASO, r["pasos"] * TICKS_PASO
            vuelta = clip["compases"] * TICKS_POR_COMPAS
            if not clip["notas"] or vuelta <= 0:
                continue
            calla = silencios_de(r, p, finales)
            recorte = r.get("recorte", 0) * TICKS_PASO
            for k in range(-recorte, largo, vuelta):   # el clip se repite; el recorte salta su comienzo
                for t, nota, vel, dur in clip["notas"]:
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
                    if tapa and tapa[0] == r["pista"] and tapa[1] <= base + ini < tapa[2]:
                        continue                 # tapado por lo que se está probando
                    if tapa and tapa[0] == r["pista"] and base + ini < tapa[1] < base + ini + d:
                        d = tapa[1] - base - ini
                    n = max(0, min(127, nota + r.get("transponer", 0)))
                    eventos.setdefault(base + ini, []).append((p["salida"], p["canal"] - 1, n, vel, d))
        self.eventos = eventos
        self.mensajes = mensajes
        self.largo = max(finales[-1] // TICKS_POR_COMPAS if finales else 0, fin_regiones) * TICKS_POR_COMPAS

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
        a = self.arreglo or {}
        lp = self._loop()
        self.pos = lp[0] if lp else int(a.get("desde", 0)) * TICKS_POR_COMPAS
        self.corriendo = True

    def soltar(self, enviar):
        for _fin, salida, canal, nota in self.sonando:
            enviar(salida, "note_off", canal, nota, 0)
        self.sonando = []

    def stop(self, enviar):
        self.corriendo = False
        self.soltar(enviar)

    def tick(self, enviar):
        """Un pulso del reloj (24 por negra)."""
        if not self.corriendo:
            return
        lp = self._loop()
        if lp and not lp[0] <= self.pos < lp[1]:
            self.soltar(enviar)
            if self.pos >= lp[1] or self.pos % TICKS_POR_COMPAS == 0:
                self.pos = lp[0]   # (fuera del loop: espera el uno para saltar, sin cortar a mitad de compás)
        elif not lp and self.largo and self.pos >= self.largo:
            self.soltar(enviar)
            self.pos = 0     # al final vuelve a empezar (como la cadena de escenas de la Circuit)
        if self.sonando:
            quedan = []
            for s in self.sonando:
                if s[0] <= self.pos:
                    enviar(s[1], "note_off", s[2], s[3], 0)
                else:
                    quedan.append(s)
            self.sonando = quedan
        for salida, tipo, canal, a, b in self.mensajes.get(self.pos, ()):
            enviar(salida, tipo, canal, a, b)
        for salida, canal, nota, vel, dur in self.eventos.get(self.pos, ()):
            # La misma nota que ya suena en esa máquina: se corta antes de volver a tocarla.
            for s in [s for s in self.sonando if s[1:] == (salida, canal, nota)]:
                enviar(salida, "note_off", canal, nota, 0)
                self.sonando.remove(s)
            enviar(salida, "note_on", canal, nota, vel)
            self.sonando.append((self.pos + dur, salida, canal, nota))
        self.pos += 1

    def estado(self):
        return {"activo": self.activo, "corriendo": self.corriendo, "pos": self.pos,
                "compas": self.pos / TICKS_POR_COMPAS, "largo": self.largo // TICKS_POR_COMPAS}
