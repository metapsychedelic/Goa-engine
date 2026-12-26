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

FUENTES = ("lfo", "nota", "velocidad", "azar", "deriva", "pasos", "dibujo", "parte", "bombo")
FORMAS = ("seno", "triangulo", "diente", "cuadrada", "azar")
DIVISIONES = (0.5, 1, 1.5, 2, 3, 4, 6, 8, 12, 16)   # en pasos (un paso = 1/16): 3 = 3/16, 6 = 3/8, 16 = un compás
RITMOS = ("compases", "paso")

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


def _pasos(v):
    """16 valores de -100 a 100: uno por paso del compás."""
    res = []
    for x in (v if isinstance(v, list) else [])[:16]:
        res.append(_num(x, 0, -100, 100))
    return res + [0] * (16 - len(res))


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
                      "semilla": _num(f.get("semilla"), 1, 0, 99999),
                      "ritmo": f.get("ritmo") if f.get("ritmo") in RITMOS else "compases",
                      "division": _num(f.get("division"), 3, 0.5, 64, float),
                      "pasos": _pasos(f.get("pasos")),
                      "curva": f.get("curva") if f.get("curva") in ("lineal", "suave") else "suave",
                      "toda": bool(f.get("toda")),      # «dibujo»: una vuelta = la parte (o la escena) entera
                      "partes_tipo": str(f.get("partes_tipo") or "")[:60],
                      "fuente_pista": str(f.get("fuente_pista") or "")[:24],
                      "espejo_cc": _num(f.get("espejo_cc"), -1, -1, 127),
                      "espejo_centro": _num(f.get("espejo_centro"), 64, 0, 127)})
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


def _deriva(semilla):
    """Ruido suave: un valor al azar en cada entero, unidos con una curva sin saltos. x en vueltas."""
    def f(x):
        k = math.floor(x)
        u = x - k
        u = u * u * (3 - 2 * u)
        a = random.Random(semilla * 7919 + k * 104729).uniform(-1, 1)
        b = random.Random(semilla * 7919 + (k + 1) * 104729).uniform(-1, 1)
        return a + (b - a) * u
    return f


def _azar(semilla):
    def f(k):
        return random.Random(semilla * 7919 + k * 104729).uniform(-1, 1)
    return f


def _periodo(fila):
    if fila.get("ritmo") == "paso":
        return max(1.0, fila["division"] * TICKS_PASO)
    return max(1.0, fila["compases"] * TICKS_POR_COMPAS)


def _ultima(ts, t):
    lo, hi = 0, len(ts)
    while lo < hi:
        m = (lo + hi) // 2
        if ts[m] <= t:
            lo = m + 1
        else:
            hi = m
    return lo - 1


def _aporte(fila, notas, largo, partes=(), bombos=None):
    """Lo que suma una fila en cada instante: función t -> valor en pasos de CC (puede ser negativo).
    `notas`: [(pulso, velocidad)] ordenadas."""
    k = fila["cantidad"] / 100.0
    fuente = fila["fuente"]
    if fuente == "lfo":
        periodo = _periodo(fila)
        azar = _azar(fila["semilla"])
        return lambda t: k * 63.5 * _onda(fila["forma"], t / periodo + fila["fase"], azar)
    if fuente == "deriva":
        periodo = _periodo(fila)
        d = _deriva(fila["semilla"])
        return lambda t: k * 63.5 * d(t / periodo + fila["fase"])
    if fuente == "pasos":
        vals = fila["pasos"]
        return lambda t: k * 127 * vals[(t % TICKS_POR_COMPAS) // TICKS_PASO] / 100.0
    if fuente == "dibujo":          # 16 puntos unidos a lo largo de la vuelta: automatización dibujada
        vals, periodo = fila["pasos"], max(1.0, fila["compases"] * TICKS_POR_COMPAS)

        def dibujo(t):
            ini, dura = 0, periodo
            if fila.get("toda"):
                ini, fin = next(((a, b) for a, b, _t in partes if a <= t < b), (0, periodo))
                dura = max(1, fin - ini)
            x = ((t - ini) % dura) / dura * 15
            i = min(14, int(x))
            u = x - i
            if fila["curva"] == "suave":
                u = u * u * (3 - 2 * u)
            return k * 127 * (vals[i] + (vals[i + 1] - vals[i]) * u) / 100.0
        return dibujo
    if fuente == "parte":
        tipos = [x.strip().lower() for x in fila["partes_tipo"].split(",") if x.strip()]

        def rampa(t):
            for ini, fin, tipo in partes:
                if ini <= t < fin:
                    if tipos and not any(x in str(tipo).lower() for x in tipos):
                        return 0.0
                    u = (t - ini) / max(1, fin - ini)
                    if fila["curva"] == "suave":
                        u = u * u * (3 - 2 * u)
                    return k * 127 * u
            return 0.0
        return rampa
    if fuente == "bombo":
        kicks = sorted((bombos or {}).get(fila["fuente_pista"]) or [])
        kts = [x[0] for x in kicks]
        tau = max(1.0, fila["caida"] * TICKS_PASO / 2.3)

        def pump(t):
            i = _ultima(kts, t)
            return -k * 127 * (kicks[i][1] / 127.0) * math.exp(-(t - kts[i]) / tau) if i >= 0 else 0.0
        return pump
    ts = [n[0] for n in notas]
    if fuente == "nota":
        tau = max(1.0, fila["caida"] * TICKS_PASO / 2.3)       # a los `caida` pasos queda en ~10 %

        def env(t):
            i = _ultima(ts, t)
            return k * 127 * math.exp(-(t - ts[i]) / tau) if i >= 0 else 0.0
        return env
    if fuente == "velocidad":
        return lambda t: (k * 127 * notas[_ultima(ts, t)][1] / 127.0) if _ultima(ts, t) >= 0 else 0.0
    azar = _azar(fila["semilla"])
    return lambda t: (k * 63.5 * azar(_ultima(ts, t))) if _ultima(ts, t) >= 0 else 0.0


def _por_cc(filas):
    """{cc: [fila]} de las encendidas, con el espejo: el mismo movimiento al revés en otro CC (cutoff abre, resonancia cierra)."""
    por_cc = {}
    for f in filas:
        if f["on"]:
            por_cc.setdefault(f["cc"], []).append(f)
    for f in filas:
        if f["on"] and f.get("espejo_cc", -1) >= 0:
            por_cc.setdefault(f["espejo_cc"], []).append(dict(f, cc=f["espejo_cc"], cantidad=-f["cantidad"],
                                                              centro=f["espejo_centro"], espejo_cc=-1))
    return por_cc


def en_clip(filas, notas, largo, bombos=None, desfase=0, entero=None, centro=None):
    """La modulación de una escena del Taller, dentro de su clip: {cc: [[pulso, valor]]} de 0 a `largo`, siempre con un
    valor en 0. `desfase`: por dónde del clip empieza a sonar (recorte); `entero`: cuánto dura el clip (para lo que va a
    lo largo de la escena); `centro(cc, t)`: el valor de base ahí (curva o filtro de la escena) o None = el de la fila."""
    partes = [(0, max(largo + desfase, entero or 0), "")]
    notas = sorted((t + desfase, v) for t, v in notas)
    bombos = {k: [(t + desfase, v) for t, v in xs] for k, xs in (bombos or {}).items()}
    res = {}
    for cc, fs in _por_cc(filas).items():
        aportes = [_aporte(dict(f, partes_tipo=""), notas, largo + desfase, partes, bombos) for f in fs]
        puntos, ultimo = [], None
        for t in range(0, max(largo, 1), PASO_CC):
            c = centro(cc, t) if centro else None
            v = max(0, min(127, int(round((fs[0]["centro"] if c is None else c) + sum(a(t + desfase) for a in aportes)))))
            if v != ultimo:
                puntos.append([t, v])
                ultimo = v
        res[cc] = puntos
    return res


def generar(filas, notas, largo, base=None, partes=(), bombos=None):
    """Las curvas que salen de las filas: {cc: [[pulso, valor]]} (solo donde el valor cambia).
    `notas`: [(pulso, velocidad)] de la pista; `base`: {cc: [[pulso, valor]]} la automatización que ya
    tenía la pista (la modulación se suma a esa curva en vez de pelear con ella)."""
    from .estudio import valor_en
    notas = sorted(notas)
    res = {}
    for cc, fs in _por_cc(filas).items():
        aportes = [_aporte(f, notas, largo, partes, bombos) for f in fs]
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
