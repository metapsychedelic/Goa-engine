"""El módulo de la FM-1 (Shrub) dentro de Yantra: el parche de cada secuencia, su librería y lo que se manda al compilar.

Gemelo del de la MicroFreak (`goa/microfreak.py`), con los parches de `goa/shrub.py` y los presets de `goa/shrub_presets.py`. El
parche va en la secuencia (`secs[].shrub` → `clip.shrub`) y sale por `goa/salida_shrub.py`, en su propio hilo.

  python3 -m pruebas.shrub_modulo
"""
import json
import os
import random
import re
import tempfile
import threading
import time
from pathlib import Path

from . import shrub, shrub_banco, shrub_presets

PASO, COMPAS = 6, 96
MAX_LIBRERIA = 600
_candado = threading.RLock()
# Lo que se puede dejar quieto al pedir otra seed: grupo -> (título, prefijos de los parámetros)
GRUPOS = {"osc": ("Osciladores", ("a_", "b_", "sub", "ruido")), "filtro": ("Filtro", ("filtro", "corte", "reso", "drive", "fat", "env2", "f_mix", "sigue")),
          "env": ("Envolventes", ("e1_", "e2_", "e3_", "glide", "mono", "legato")), "mueve": ("Movimiento", ("l1", "l2", "l3", "l4")), "fx": ("Efectos", ("dly", "rev", "cho", "pha", "dist"))}
# Los que se mueven a mano en la pantalla, por grupo: [(clave, nombre)]
CONTROLES = {
    "osc": [("a_tabla", "Tabla A"), ("a_pos", "Posición A"), ("a_warp", "Warp A"), ("a_warp_q", "Cuánto warp"), ("a_voces", "Voces A"), ("a_detune", "Desafinación A"), ("a_nivel", "Nivel A"),
            ("b_tabla", "Tabla B"), ("b_pos", "Posición B"), ("b_oct", "Octava B"), ("b_nivel", "Nivel B"), ("sub", "Sub"), ("ruido", "Ruido"), ("vol", "Volumen")],
    "filtro": [("filtro", "Tipo"), ("corte", "Corte"), ("reso", "Resonancia"), ("env2", "Envolvente"), ("drive", "Drive")],
    "env": [("e1_a", "Ataque"), ("e1_d", "Decay"), ("e1_s", "Sustain"), ("e1_r", "Release"), ("e2_a", "Ataque del filtro"), ("e2_d", "Decay del filtro"), ("e2_s", "Sustain del filtro"), ("glide", "Glide")],
    "mueve": [("l1", "LFO 1"), ("l2", "LFO 2"), ("l3", "LFO 3")],
    "fx": [("dist_mix", "Distorsión"), ("cho_mix", "Chorus"), ("pha_mix", "Phaser"), ("dly_mix", "Delay"), ("dly_fb", "Repeticiones"), ("rev_mix", "Reverb"), ("rev_tam", "Tamaño")],
}
SUAVES = ("a_pos", "b_pos", "a_warp_q", "a_detune", "a_nivel", "b_nivel", "corte", "reso", "env2", "drive", "e1_d", "e1_s", "e1_r", "e2_d", "e2_s", "dly_mix", "rev_mix")


def es_fm1(pista):
    return pista.get("tipo", "notas") == "notas" and (bool(pista.get("fm1")) or bool(re.search(r"fm-?1|shrub", str(pista.get("salida", "")), re.I)))


def _num(x, defecto, lo, hi):
    return max(lo, min(hi, x)) if isinstance(x, (int, float)) and not isinstance(x, bool) and x == x else defecto


def validar(p):
    """El parche limpio, o None. Una tabla que esta lista no conoce se respeta: puede ser del usuario y estar en otro banco."""
    if not isinstance(p, dict) or p.get("tipo") not in shrub.TIPOS or not isinstance(p.get("v"), dict):
        return None
    v = {}
    for k, x in p["v"].items():
        if k not in shrub.P:
            continue
        if k in shrub.LISTAS:
            if isinstance(x, str) and (x in shrub.LISTAS[k] or k in ("a_tabla", "b_tabla")):
                v[k] = x[:24]
            elif isinstance(x, (int, float)) and not isinstance(x, bool):      # un LFO suelto, en Hz
                v[k] = round(_num(x, 0, 0, 1), 4)
        elif k in shrub.ENTEROS:
            v[k] = int(_num(x, 0, *shrub.ENTEROS[k]))
        else:
            v[k] = round(_num(x, 0, 0, 1), 4) if isinstance(x, float) else int(_num(x, 0, 0, 1))
    m = []
    for c in p.get("mods") if isinstance(p.get("mods"), list) else []:
        if isinstance(c, list) and len(c) == 4 and c[0] in shrub.FUENTES[1:] and c[1] in shrub.DESTINOS[1:]:
            m.append([c[0], c[1], round(_num(c[2], 0, -1, 1), 3), 1 if c[3] else 0])
    return {"nombre": str(p.get("nombre") or "")[:40], "tipo": p["tipo"], "seed": str(p.get("seed") or "")[:20], "aventura": int(_num(p.get("aventura"), 50, 0, 100)),
            "v": v, "mods": m[:shrub.MAX_MODS], "candados": [g for g in GRUPOS if g in (p.get("candados") or [])]}


def _del_grupo(k, g):
    return k.startswith(GRUPOS[g][1]) and not (g == "osc" and k == "a_suelta")


def generar(tipo, seed, aventura=50, base=None, candados=(), propias=()):
    """Un parche por seed. De `base` queda tal cual lo que tenga candado."""
    p = dict(shrub.generar(tipo if tipo in shrub.TIPOS else "lead", str(seed)[:20], int(_num(aventura, 50, 0, 100)), propias), nombre="", candados=list(candados))
    vieja = validar(base)
    if vieja and candados:
        for g in candados:
            p["v"] = {**{k: x for k, x in p["v"].items() if not _del_grupo(k, g)}, **{k: x for k, x in vieja["v"].items() if _del_grupo(k, g)}}
        if "mueve" in candados:
            p["mods"] = vieja["mods"]
        nivelar(p, propias)
    return validar(p)


def nivelar(p, propias=()):
    """La Macro 1 y el volumen, otra vez, para el corte, la tabla y el filtro que quedaron."""
    v = p["v"]
    p["mods"] = [m for m in p["mods"] if m[:2] != ["MACRO 1", "CUTOFF"]][:shrub.MAX_MODS - 1] + [shrub.macro_filtro(v)]
    if v["a_tabla"] in shrub.tablas(propias):
        v["vol"] = shrub.volumen(p["tipo"], v, propias)


def mutar(p, seed, cuanto=20):
    """El mismo sonido, apenas corrido: no cambia de tablas, de filtro ni de volumen."""
    p = validar(p)
    if p is None:
        raise ValueError("Falta el parche")
    r, c, libres = random.Random(f"shrub-muta:{seed}"), _num(cuanto, 20, 1, 100) / 100, [k for k in SUAVES if not any(_del_grupo(k, g) for g in p["candados"])]
    for k in libres:
        if k in p["v"]:
            ancho = c * (.12 if k in ("corte", "env2") else .3)
            p["v"][k] = round(max(.02, min(.95, p["v"][k] + r.uniform(-ancho, ancho))), 4)
    if "mueve" not in p["candados"]:
        p["mods"] = [[a, b, round(q * (1 + r.uniform(-c, c)), 3) if a != "MACRO 1" else q, d] for a, b, q, d in p["mods"]]
    return validar(dict(p, seed="", nombre=""))


# --- En el tema -----------------------------------------------------------------------------------------------
def lista(p, propias=(), bpm=None, nivel=100):
    """Lo que se manda: el nivel de la pista (100 = el volumen del parche), el sonido entero y, para los efectos con pulso, el tempo."""
    return [[-1, nivel]] + shrub.pares(p, propias) + ([[394, round(_num((bpm - 20) / 280, .4, 0, 1) * 16383)]] if bpm else [])


def _antes(antes, ahora, salida, pulso):
    """Con cuántos pulsos partir para llegar entero al cambio: solo viaja lo distinto. Por el cable DIN tarda más."""
    viejo = dict(map(tuple, antes or []))
    n = sum(viejo.get(k) != v for k, v in ahora) + 8
    return max(3, min(24, int(n * (.0044 if re.search(r"ch345|dongle", salida, re.I) else .0016) / pulso) + 2))


def aplicar(a, mensajes, pistas, hay_solo):
    """Agrega (salida, "shrub", canal, [[número, valor], …], 0) cada vez que cambia el parche. Una secuencia sin parche suelta la
    máquina (lista vacía). Sin parches no toca nada."""
    clips, zonas = a.get("clips") or {}, {}
    for r in a.get("regiones") or []:
        p = pistas.get(r["pista"])
        if p and es_fm1(p) and p.get("salida") and not (r.get("inactiva") or p.get("mute") or (hay_solo and not p.get("solo"))):
            zonas.setdefault((p["salida"], p["canal"] - 1), []).append((r["desde"] * PASO, (clips.get(r["clip"]) or {}).get("shrub"), p.get("nivel", 100)))
    if not any(x[1] for z in zonas.values() for x in z):
        return
    bpm = (a.get("tema") or {}).get("bpm") or 140
    propias = shrub_banco.elegir("")
    for (salida, canal), zs in zonas.items():
        if not any(x[1] for x in zs):
            continue
        previo, puesto = "", None
        for ini, s, nivel in sorted(zs, key=lambda z: z[0]):
            clave = json.dumps([s["v"], s["mods"], nivel], sort_keys=True) if s else ""
            if clave == previo:
                continue
            ahora = lista(s, propias, bpm, nivel) if s else []
            t = max(0, ini - (_antes(puesto, ahora, salida, 60 / bpm / 24) if s else 0))
            mensajes.setdefault(t, []).append((salida, "shrub", canal, ahora, 0))
            previo, puesto = clave, ahora or puesto


def estado_en(mensajes, pos):
    """{(salida, canal): lista}: el parche que tiene que estar puesto en `pos`."""
    res = {}
    for t in sorted(k for k in mensajes if k < pos):
        res.update({(m[0], m[2]): m[3] for m in mensajes[t] if m[1] == "shrub"})
    return res


FRASE = (54, 54, 66, 57, 54, 61, 54, 60, 54, 54, 66, 57, 61, 60, 57, 55)
_toca = threading.Lock()


def tocar(ctx, salida, canal, tipo, bpm):
    """Una frase corta con el tema detenido, para oír el parche. Una a la vez; si el tema parte, se calla."""
    paso = 60 / bpm / 4
    notas = [(FRASE[0], 48)] if tipo == "rise" else [(FRASE[0], 12), (FRASE[5], 12)] if tipo in ("morph", "fx") else [(n, 1) for n in FRASE]

    def va():
        if not _toca.acquire(blocking=False):
            return
        try:
            time.sleep(.35)                          # que alcance a llegar el parche
            for i, (n, largo) in enumerate(notas):
                if ctx.estudio.activo and ctx.estudio.corriendo:
                    return
                ctx.motor._enviar_crudo(salida, "note_on", canal, n, 112 if i % 4 == 0 else 92)
                try:
                    time.sleep(paso * largo * .75)
                finally:
                    ctx.motor._enviar_crudo(salida, "note_off", canal, n, 0)
                time.sleep(paso * largo * .25)
        finally:
            _toca.release()
    threading.Thread(target=va, name="fm1-prueba", daemon=True).start()


# --- Librería -------------------------------------------------------------------------------------------------
def _ruta():
    from . import estudio
    return os.path.join(os.path.dirname(str(estudio.ruta())), "shrub_parches.json")


def _leer():
    """La librería. Un archivo dañado se aparta con «.dañada». La primera vez trae los guardados desde la consola."""
    d = {}
    try:
        with open(_ruta(), encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            raise ValueError("no es un objeto")
    except FileNotFoundError:
        try:
            viejos = json.loads((Path.home() / "fm1_favoritos.json").read_text())
            d = {"parches": [dict(x, id=f"consola{i}", nombre=x.get("nombre") or f"{shrub.NOMBRES[x['tipo']]} {x['seed']}", fav=True) for i, x in enumerate(viejos)]}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            d = {}
    except (OSError, ValueError):
        d = {}
        try:
            os.replace(_ruta(), _ruta() + ".dañada")
        except OSError:
            pass
    ps = [dict(p, id=str(x["id"])[:16], fav=bool(x.get("fav"))) for x in (d.get("parches") if isinstance(d.get("parches"), list) else [])[:MAX_LIBRERIA] if (p := validar(x)) and x.get("id")]
    aj = d.get("ajustes") if isinstance(d.get("ajustes"), dict) else {}
    return {"parches": ps, "ajustes": {"base": int(_num(aj.get("base"), 0, 0, 128))}}


def _escribir(d):
    ruta = _ruta()
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(ruta) or ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, ruta)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def libreria():
    with _candado:
        return _leer()


def guardar(p, nombre="", fav=None, pid=None):
    """Guarda un parche (con `pid`, encima de ese). Devuelve su id."""
    limpio = validar(p)
    if limpio is None:
        raise ValueError("Ese parche no se puede leer")
    with _candado:
        d = _leer()
        viejo = next((x for x in d["parches"] if x["id"] == pid), None) if pid else None
        limpio["nombre"] = str(nombre or limpio["nombre"] or f"{shrub.NOMBRES[limpio['tipo']]} {limpio['seed']}").strip()[:40]
        if viejo is None and len(d["parches"]) >= MAX_LIBRERIA:
            raise ValueError(f"La librería está llena ({MAX_LIBRERIA} parches): borra alguno")
        nuevo = dict(limpio, id=viejo["id"] if viejo else f"{random.SystemRandom().getrandbits(48):012x}", fav=bool(fav) if fav is not None else bool(viejo and viejo["fav"]))
        d["parches"] = [nuevo if x is viejo else x for x in d["parches"]] if viejo else d["parches"] + [nuevo]
        _escribir(d)
        return nuevo["id"]


def borrar(pid):
    with _candado:
        d = _leer()
        d["parches"] = [x for x in d["parches"] if x["id"] != pid]
        _escribir(d)


def ajustar(base):
    with _candado:
        d = _leer()
        d["ajustes"]["base"] = int(_num(base, 0, 0, 128))
        _escribir(d)


def opciones():
    """Lo que necesita la pantalla para dibujar el panel."""
    propias = shrub_banco.elegir("")
    listas = {k: list(shrub.LISTAS[k]) for g in CONTROLES.values() for k, _ in g if k in shrub.LISTAS}
    listas["a_tabla"] = listas["b_tabla"] = list(shrub.tablas(propias))
    return {"tipos": [[k, shrub.NOMBRES[k]] for k in shrub.TIPOS], "grupos": {g: t for g, (t, _) in GRUPOS.items()}, "controles": {g: [list(x) for x in c] for g, c in CONTROLES.items()}, "listas": listas,
            "enteros": {k: list(r) for k, r in shrub.ENTEROS.items()}, "parte": {k: x for k, (_, x) in shrub.P.items()}, "propias": [t["n"] for t in propias],
            "fabrica": [dict(validar(x), id=f"f{i}") for i, x in enumerate(shrub_presets.PRESETS)]}
