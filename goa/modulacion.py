"""Matriz de modulación del Estudio: mueve un CC de la máquina con una fuente (LFO, envolvente por nota,
velocidad de la nota o azar por nota). Se calcula aquí, en el Estudio, y sale como CC (los mismos que la
automatización por pista), así que sirve igual en la Circuit, el FM-1 (Shrub), la MC-101 y el MicroFreak.

El filtro por nota en el ataque (lo típico del psytrance) va por la fuente «nota»: un golpe de apertura que
cae solo, en cada nota. El barrido lento va por el LFO.

  python3 -m pruebas.modulacion
"""
import math
import random

TICKS_POR_COMPAS = 96
TICKS_PASO = 6
PASO_CC = 3                     # cada cuántos pulsos se manda un CC como mucho (un 32avo)
MAX_FILAS = 8

FUENTES = ("lfo", "nota", "velocidad", "azar")
FORMAS = ("seno", "triangulo", "diente", "cuadrada", "azar")

# Destinos por máquina: (nombre, CC). Salen de las tablas MIDI de cada una (ver docs/shrub-nrpn-matriz.md
# para lo del Shrub). «libre» deja escribir el CC a mano.
MAQUINAS = {
    "libre": {"nombre": "Libre (CC a mano)", "destinos": []},
    "circuit": {"nombre": "Circuit Tracks (sinte)", "destinos": [
        ("Filtro: frecuencia", 74), ("Filtro: resonancia", 71), ("Filtro: drive", 63),
        ("Env 1: ataque", 73), ("Env 1: decay", 75), ("Env 1: sustain", 70), ("Env 1: release", 72),
        ("Macro 1", 80), ("Macro 2", 81), ("Macro 3", 82), ("Macro 4", 83),
        ("Macro 5", 84), ("Macro 6", 85), ("Macro 7", 86), ("Macro 8", 87)]},
    "shrub": {"nombre": "FM-1 Shrub", "destinos": [
        ("Filtro: cutoff", 74), ("Filtro: resonancia", 71), ("Filtro: drive", 70),
        ("ENV 2 → cutoff (cuánto)", 80), ("Env 1: ataque", 73), ("Env 1: decay", 75),
        ("Env 1: sustain", 78), ("Env 1: release", 72),
        ("Env 2: ataque", 81), ("Env 2: decay", 82), ("Env 2: sustain", 83), ("Env 2: release", 85),
        ("LFO 1: velocidad", 76), ("LFO 2: velocidad", 77), ("LFO 3: velocidad", 86), ("LFO 4: velocidad", 87),
        ("Macro 1", 16), ("Macro 2", 17), ("Macro 3", 18), ("Macro 4", 19),
        ("Glide", 5), ("Nivel", 7),
        ("Bajo 303: cutoff", 115), ("Bajo 303: resonancia", 116), ("Bajo 303: env mod", 117),
        ("Bajo 303: decay", 118), ("Bajo 303: acento", 119), ("Bajo 303: nivel", 12)]},
    "mc101": {"nombre": "Roland MC-101", "destinos": [
        ("Filtro: cutoff", 74), ("Filtro: resonancia", 71), ("Ataque", 73), ("Decay", 75), ("Release", 72),
        ("Perilla FILTER", 80), ("Perilla MOD", 81), ("Perilla FX", 82), ("Perilla SOUND", 83),
        ("Reverb", 91), ("Chorus", 93), ("Modulación (rueda)", 1), ("Portamento", 5), ("Volumen", 7), ("Pan", 10)]},
    "microfreak": {"nombre": "Arturia MicroFreak", "destinos": [
        ("Filtro: cutoff", 23), ("Filtro: resonancia", 83),
        ("Cycling env: subida", 102), ("Cycling env: bajada", 103), ("Cycling env: hold", 28), ("Cycling env: cantidad", 24),
        ("LFO: velocidad", 93), ("LFO: velocidad (sync)", 94),
        ("Env: ataque", 105), ("Env: decay", 106), ("Env: sustain", 29), ("Glide", 5),
        ("Arp: velocidad", 91), ("Seq: velocidad", 92)]},
}

COMPASES_LFO = (0.0625, 0.125, 0.25, 0.5, 1, 2, 4, 8, 16, 32)


def _num(v, defecto, lo, hi, tipo=int):
    try:
        v = tipo(v)
    except (TypeError, ValueError):
        return defecto
    return max(lo, min(hi, v))


def validar(datos):
    """{"maquina": str, "filas": [fila]} limpio. Una fila: {on, fuente, forma, compases, fase, caida, cc,
    centro, cantidad, semilla}."""
    if not isinstance(datos, dict):
        return {"maquina": "libre", "filas": []}
    maquina = datos.get("maquina") if datos.get("maquina") in MAQUINAS else "libre"
    filas = []
    for f in (datos.get("filas") or [])[:MAX_FILAS]:
        if not isinstance(f, dict):
            continue
        filas.append({"on": bool(f.get("on", True)),
                      "fuente": f.get("fuente") if f.get("fuente") in FUENTES else "lfo",
                      "forma": f.get("forma") if f.get("forma") in FORMAS else "seno",
                      "compases": _num(f.get("compases"), 4, 0.0625, 64, float),
                      "fase": _num(f.get("fase"), 0.0, 0.0, 1.0, float),
                      "caida": _num(f.get("caida"), 4, 1, 64),
                      "cc": _num(f.get("cc"), 74, 0, 127),
                      "centro": _num(f.get("centro"), 64, 0, 127),
                      "cantidad": _num(f.get("cantidad"), 40, -100, 100),
                      "semilla": _num(f.get("semilla"), 1, 0, 99999)})
    return {"maquina": maquina, "filas": filas}


def _onda(forma, fase, azar):
    """Una vuelta del LFO, de -1 a 1. `fase` 0..1 (con la vuelta entera para el azar)."""
    x = fase % 1.0
    if forma == "seno":
        return math.sin(2 * math.pi * x)
    if forma == "triangulo":
        return 1 - 4 * abs(((x + 0.25) % 1.0) - 0.5)
    if forma == "diente":
        return 2 * x - 1
    if forma == "cuadrada":
        return 1.0 if x < 0.5 else -1.0
    return azar(int(fase // 1))


def _azar(semilla):
    def f(k):
        return random.Random(semilla * 7919 + k * 104729).uniform(-1, 1)
    return f


def _aporte(fila, notas, largo):
    """Lo que suma una fila en cada instante: función t -> valor en pasos de CC (puede ser negativo).
    `notas`: [(pulso, velocidad)] ordenadas."""
    k = fila["cantidad"] / 100.0
    if fila["fuente"] == "lfo":
        periodo = max(1.0, fila["compases"] * TICKS_POR_COMPAS)
        azar = _azar(fila["semilla"])
        return lambda t: k * 63.5 * _onda(fila["forma"], t / periodo + fila["fase"], azar)
    ts = [n[0] for n in notas]

    def ultima(t):
        lo, hi = 0, len(ts)
        while lo < hi:
            m = (lo + hi) // 2
            if ts[m] <= t:
                lo = m + 1
            else:
                hi = m
        return lo - 1
    if fila["fuente"] == "nota":
        tau = max(1.0, fila["caida"] * TICKS_PASO / 2.3)       # a los `caida` pasos queda en ~10 %

        def env(t):
            i = ultima(t)
            return k * 127 * math.exp(-(t - ts[i]) / tau) if i >= 0 else 0.0
        return env
    if fila["fuente"] == "velocidad":
        return lambda t: (k * 127 * notas[ultima(t)][1] / 127.0) if ultima(t) >= 0 else 0.0
    azar = _azar(fila["semilla"])
    return lambda t: (k * 63.5 * azar(ultima(t))) if ultima(t) >= 0 else 0.0


def generar(filas, notas, largo, base=None):
    """Las curvas que salen de las filas: {cc: [[pulso, valor]]} (solo donde el valor cambia).
    `notas`: [(pulso, velocidad)] de la pista; `base`: {cc: [[pulso, valor]]} la automatización que ya
    tenía la pista (la modulación se suma a esa curva en vez de pelear con ella)."""
    from .estudio import valor_en
    notas = sorted(notas)
    por_cc = {}
    for f in filas:
        if f["on"]:
            por_cc.setdefault(f["cc"], []).append(f)
    res = {}
    for cc, fs in por_cc.items():
        aportes = [_aporte(f, notas, largo) for f in fs]
        curva = (base or {}).get(str(cc)) or (base or {}).get(cc)
        puntos, ultimo = [], None
        for t in range(0, max(largo, 1), PASO_CC):
            centro = valor_en(curva, t) if curva else fs[0]["centro"]
            v = centro + sum(a(t) for a in aportes)
            v = max(0, min(127, int(round(v))))
            if v != ultimo:
                puntos.append([t, v])
                ultimo = v
        res[cc] = puntos
    return res
