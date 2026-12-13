"""Explorador de mutaciones (Yantra Estudio, etapa 2): variantes de un trozo de secuencia.

No muta solo cada N compases: el productor pide variantes de una misma frase, escucha, elige
y arma la frase compás a compás. Cada variante sale de una seed (misma seed = misma variante)
y de una «dirección» que la empuja hacia donde se necesita (p. ej. la versión de la intro: menos
notas, más largas, a media velocidad).

Las notas son [pulso, nota MIDI, velocidad, duración] (96 pulsos por compás), como los clips.
"""

import random

from .escalas import Tonalidad

TPC = 96
PASO = 6

QUE = ("notas", "ritmo", "octava", "largos", "acentos")
DENSIDAD = ("menos", "igual", "mas")
LARGO = ("cortas", "igual", "largas")
VELOCIDAD = (2.0, 1.0, 0.5, 0.25)
RITMO = ("igual", "tiempo", "contra", "corrido", "sincopa")


def tonalidad_de(cfg):
    m = cfg.get("musica", {})
    try:
        return Tonalidad(m.get("tonica", "F"), m.get("escala", "frigio"))
    except ValueError:
        return Tonalidad("F", "frigio")


def opciones_limpias(o):
    o = dict(o or {})
    que = [q for q in (o.get("que") or ["notas", "ritmo"]) if q in QUE]
    vel = float(o.get("velocidad", 1) or 1)
    return {"que": que,
            "intensidad": max(0.0, min(1.0, float(o.get("intensidad", 0.35)))),
            "densidad": o.get("densidad") if o.get("densidad") in DENSIDAD else "igual",
            "largo": o.get("largo") if o.get("largo") in LARGO else "igual",
            "velocidad": vel if vel in VELOCIDAD else 1.0,
            "ritmo": o.get("ritmo") if o.get("ritmo") in RITMO else "igual",
            "primero": bool(o.get("primero", True)),
            "raiz": bool(o.get("raiz", True)),
            "remate": bool(o.get("remate"))}


def _limpiar(notas, largo):
    """Ordena, saca lo que cae fuera y las notas repetidas en el mismo pulso."""
    vistas, res = set(), []
    for t, n, v, d in sorted(notas):
        t, n, v, d = int(t), int(n), int(v), int(d)
        if not 0 <= t < largo or (t, n) in vistas:
            continue
        vistas.add((t, n))
        res.append([t, max(0, min(127, n)), max(1, min(127, v)), max(1, min(d, largo - t))])
    return res


def _velocidad(notas, largo, factor):
    """×2 toca el trozo dos veces en el mismo largo; ½ y ¼ lo estiran (queda el comienzo)."""
    if factor == 1.0:
        return notas
    res = []
    if factor > 1:
        mitad = largo // 2
        for k in (0, mitad):
            res += [[k + int(t / 2), n, v, max(1, int(d / 2))] for t, n, v, d in notas]
    else:
        f = int(round(1 / factor))
        res = [[t * f, n, v, d * f] for t, n, v, d in notas]
    return _limpiar(res, largo)


def _ritmo(notas, largo, modo, rng, p):
    if modo == "igual":
        return notas
    res = []
    for t, n, v, d in notas:
        if modo == "tiempo":            # a la corchea más cercana: cae en el beat
            t = int(round(t / 12)) * 12
        elif modo == "contra":           # lo que cae en la negra pasa a su contratiempo
            t = t + 12 if t % 24 == 0 else t
        elif modo == "corrido":          # una semicorchea después
            t = t + PASO
        elif modo == "sincopa" and t % 24 == 0 and t % TPC and rng.random() < 0.4 + 0.5 * p:
            t = t - PASO                 # anticipa algunos tiempos (no el uno)
        res.append([t, n, v, d])
    return _limpiar(res, largo)


def _importancia(nota, ton):
    t, n, v, _d = nota
    return (t == 0) * 4 + ((n - ton.tonica) % 12 == 0) * 3 + (t % 24 == 0) * 2 + v / 127


def mutar(notas, largo, seed, opciones, ton):
    """Una variante de `notas` (un trozo de `largo` pulsos). Devuelve las notas nuevas."""
    o = opciones_limpias(opciones)
    rng = random.Random(f"mutar:{seed}")
    p = o["intensidad"]
    base = _limpiar([list(x) for x in notas], largo)
    base = _velocidad(base, largo, o["velocidad"])
    base = _ritmo(base, largo, o["ritmo"], rng, p)
    primera = min((x[0] for x in base), default=None)

    def fija(x):
        return (o["primero"] and x[0] == primera) or (o["raiz"] and (x[1] - ton.tonica) % 12 == 0)

    rango = (min((x[1] for x in base), default=48), max((x[1] for x in base), default=72))
    res = []
    for t, n, v, d in base:
        x = [t, n, v, d]
        if not fija(x):
            if "notas" in o["que"] and rng.random() < p:
                x[1] = ton.nota(n, rng.choice((-2, -1, 1, 2)), "escala")
            if "octava" in o["que"] and rng.random() < p * 0.4:
                arriba = x[1] + 12 <= rango[1] + 7
                x[1] += 12 if (arriba and rng.random() < 0.5) or x[1] - 12 < rango[0] - 7 else -12
            if "ritmo" in o["que"] and rng.random() < p * 0.6:
                x[0] = max(0, min(largo - 1, t + rng.choice((-PASO, PASO, 2 * PASO))))
        if "largos" in o["que"] and rng.random() < p:
            x[3] = max(2, min(TPC, int(d * rng.choice((0.5, 2.0)))))
        if "acentos" in o["que"] and rng.random() < p:
            x[2] = max(40, min(127, v + rng.choice((-25, -15, 15, 25))))
        res.append(x)
    res = _limpiar(res, largo)

    # Densidad: quitar lo menos importante o sumar notas en los huecos.
    if o["densidad"] == "menos" and len(res) > 1:
        cuantas = max(1, int(round(len(res) * (0.3 + 0.35 * p))))
        orden = sorted(res, key=lambda x: (_importancia(x, ton), rng.random()))
        fuera = {id(x) for x in orden[:cuantas] if not fija(x)}
        res = [x for x in res if id(x) not in fuera]
    elif o["densidad"] == "mas" and res:
        ocupados = {x[0] // PASO for x in res}
        huecos = [s for s in range(largo // PASO) if s not in ocupados]
        rng.shuffle(huecos)
        for s in huecos[:max(1, int(round(len(res) * (0.25 + 0.4 * p))))]:
            antes = max((x for x in res if x[0] < s * PASO), key=lambda x: x[0], default=res[0])
            res.append([s * PASO, ton.nota(antes[1], rng.choice((-1, 0, 1)), "escala"), max(50, antes[2] - 15), PASO - 1])
        res = _limpiar(res, largo)

    # Largo de las notas.
    if o["largo"] != "igual" and res:
        res.sort()
        for i, x in enumerate(res):
            sig = res[i + 1][0] if i + 1 < len(res) else largo
            x[3] = min(x[3], 3) if o["largo"] == "cortas" else max(x[3], min(sig - x[0], 4 * TPC // 4))

    # Remate: la última nota resuelve en la tónica más cercana y respira hasta el final.
    if o["remate"] and res:
        res.sort()
        u = res[-1]
        tonicas = [m for m in ton.notas if (m - ton.tonica) % 12 == 0]
        u[1] = min(tonicas, key=lambda m: abs(m - u[1]))
        u[3] = max(u[3], min(largo - u[0], TPC // 4))
    return _limpiar(res, largo)


def distancia(a, b):
    """0 = iguales, 1 = nada en común (por pulso y nota)."""
    sa, sb = {(x[0], x[1]) for x in a}, {(x[0], x[1]) for x in b}
    if not sa and not sb:
        return 0.0
    return 1 - len(sa & sb) / len(sa | sb)


def candidatas(notas, largo, seed, opciones, ton, cuantas=8):
    """`cuantas` variantes distintas (de seeds seguidas a partir de `seed`)."""
    res, vistas = [], set()
    k, repetidas = 0, 0
    o = opciones_limpias(opciones)
    while len(res) < cuantas and k < cuantas * 6:
        s = f"{seed}-{k}"
        k += 1
        # Si salen repetidas (una dirección muy fuerte deja poco para variar), las siguientes
        # se atreven más: más intensidad, también octava y ritmo, y la raíz deja de estar fija.
        extra = dict(o)
        if repetidas:
            extra["intensidad"] = min(1.0, o["intensidad"] + 0.15 * repetidas)
            extra["que"] = sorted(set(o["que"]) | {"notas", "ritmo", "octava"})
            extra["raiz"] = o["raiz"] and repetidas < 2
        n = mutar(notas, largo, s, extra, ton)
        clave = tuple(map(tuple, n))
        if clave in vistas:
            repetidas += 1
            continue
        vistas.add(clave)
        res.append({"seed": s, "notas": n, "distancia": round(distancia(notas, n), 2)})
    return res
