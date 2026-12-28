"""PsyGoaEngine v3.9 (los 14 especialistas de Gemini) como módulo de Yantra.

El motor original (`PsyGoaEngine-v3.9.js`) queda tal cual, sin una línea cambiada: lo corre Node
(`runner.js`) una vez por seed y este módulo pasa lo que sale al patrón de Yantra. Las notas llegan
como las escribió el original (altura, ataque, largo, velocidad, slide, acento, la curva del filtro):
el motor las toca sin pasarlas por la escala del tema; solo se transponen a la raíz que manda la
nota larga / la armonía, conservando su octava y todos sus intervalos y cromatismos.

Hace falta Node en la Raspberry: `sudo apt install -y nodejs`.
"""

import functools
import json
import shutil
import subprocess
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PASOS_COMPAS = 16
TICKS_ORIGINAL_POR_PASO = 120   # el original va a 480 ppq: una semicorchea = 120 ticks
TICKS_ORIGINAL_POR_TICK = 20    # y Yantra a 24 ppq: 6 ticks por semicorchea
VARIACIONES = ("A", "B", "C", "D")
RAIZ_FIJA = 42   # la raíz con que se pide al original (F#2); en el motor se transpone a la de la armonía
GUIAS = ("yantra", "original")   # yantra: las notas pasan a grados y siguen la escala y la armonía del tema; original: tal cual


class NodeNoDisponible(RuntimeError):
    pass


def _node():
    ruta = shutil.which("node") or shutil.which("nodejs")
    if not ruta:
        raise NodeNoDisponible("Falta Node: sudo apt install -y nodejs")
    return ruta


def _correr(args, entrada=None):
    r = subprocess.run([_node(), str(AQUI / "runner.js"), *args], input=entrada, capture_output=True,
                       text=True, timeout=30, check=False)
    if r.returncode != 0:
        raise RuntimeError(f"PsyGoaEngine falló: {r.stderr.strip()[:300]}")
    return json.loads(r.stdout)


@functools.lru_cache(maxsize=1)
def info():
    """Los modos (con sus macros y escalas) y los intervalos de cada escala del original."""
    return _correr(["--modos"])


def modos():
    return [m["id"] for m in info()["modos"]]


def _modo(id_):
    return next((m for m in info()["modos"] if m["id"] == id_), None)


def opciones(cfg):
    """Las claves psygoa_* de una secuencia (o de cualquier dict de config), validadas."""
    modo = cfg.get("psygoa_modo", "") or "narrative_talking_lead"
    var = cfg.get("psygoa_variacion", "A")
    try:
        macros = json.loads(cfg.get("psygoa_macros", "") or "{}")
    except (TypeError, ValueError):
        macros = {}
    guia = cfg.get("psygoa_guia", "yantra")
    return {"guia": guia if guia in GUIAS else "yantra", "modo": modo, "compases": max(1, min(32, int(cfg.get("psygoa_compases", 8) or 8))),
            "variacion": var if var in VARIACIONES else "A", "escala": cfg.get("psygoa_escala", "") or "",
            "macros": macros if isinstance(macros, dict) else {}, "vincular": bool(cfg.get("psygoa_vincular", True))}


@functools.lru_cache(maxsize=256)
def _generar(seed, modo, compases, variacion, escala, macros, vincular):
    return _correr([], json.dumps({"modo": modo, "seed": seed, "compases": compases, "variacion": variacion,
                                    "escala": escala or None, "raiz": RAIZ_FIJA, "macros": json.loads(macros) or None,
                                    "vincular": vincular}))


def clip(seed, op):
    """La salida cruda del original para esta seed y estas opciones (cacheada)."""
    return _generar(str(seed), op["modo"], op["compases"], op["variacion"], op["escala"],
                    json.dumps(op["macros"], sort_keys=True), op["vincular"])


def _grado(nota, raiz, intervalos):
    """La nota del original como grado de su escala (las cromáticas, al grado más cercano; en empate, abajo)."""
    o, pc = divmod(nota - raiz, 12)
    mejor = min(range(len(intervalos)), key=lambda i: (min(abs(pc - intervalos[i]), 12 - abs(pc - intervalos[i])), intervalos[i] > pc))
    d = abs(pc - intervalos[mejor])
    if 12 - d < d:                                        # la más cercana está en la octava de al lado
        o += 1 if pc > intervalos[mejor] else -1
    return mejor + 7 * o if len(intervalos) == 7 else round((mejor / len(intervalos)) * 7) + 7 * o


def _silencio():
    return {"suena": False, "grado": 0, "acento": False, "slide": False, "octava": 0}


def patron(seed, op):
    """Un paso por semicorchea (compases × 16). Cada paso con notas lleva `psygoa`: la lista de sus
    notas con la altura original, el desfase dentro del paso (ticks de Yantra, así caben las fusas),
    el largo, la velocidad y el slide; y `cc` con el último valor del filtro del paso."""
    c = clip(seed, op)
    try:
        intervalos = info()["escalas"].get(c.get("escala"), [0, 1, 3, 5, 7, 8, 10])
    except Exception:
        intervalos = [0, 1, 3, 5, 7, 8, 10]
    total = op["compases"] * PASOS_COMPAS
    pasos = [_silencio() for _ in range(total)]
    por_paso = {}
    for n in c["notas"]:
        t = round(n["t"] / TICKS_ORIGINAL_POR_TICK)       # ticks de Yantra desde el comienzo
        paso, ini = divmod(t, 6)
        if not 0 <= paso < total:
            continue
        por_paso.setdefault(paso, []).append({"nota": n["p"], "ini": ini, "dur": max(1, round(n["d"] / TICKS_ORIGINAL_POR_TICK)),
                                              "vel": n["v"], "slide": n["s"], "acento": n["a"],
                                              "grado": _grado(n["p"], c["raiz"], intervalos)})
    for paso, notas in por_paso.items():
        p = pasos[paso]
        p.update(suena=True, acento=any(n["acento"] for n in notas), slide=any(n["slide"] for n in notas),
                 psygoa=notas, psygoa_raiz=c["raiz"], psygoa_guia=op.get("guia", "yantra"))
    for e in sorted(c["cc"], key=lambda e: e["tick"]):
        paso = e["tick"] // TICKS_ORIGINAL_POR_PASO
        if not 0 <= paso < total:
            continue
        valor = max(0, min(127, int(e["value"])))
        if e["cc"] == 74:
            pasos[paso]["cc"] = valor   # el filtro: sale por el CC de filtro de la secuencia (cc_filtro)
        else:
            pasos[paso].setdefault("psygoa_cc", {})[int(e["cc"])] = valor   # p. ej. la resonancia (71)
    return pasos, c
