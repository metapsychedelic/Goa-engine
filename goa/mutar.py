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

QUE = ("notas", "ritmo", "octava", "largos", "acentos", "slides")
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
            "remate": bool(o.get("remate")),
            # Candados por paso: las notas que empiezan en esos pasos (semicorcheas del trozo) no cambian.
            "pasos_fijos": sorted({int(x) for x in (o.get("pasos_fijos") or []) if str(x).lstrip("-").isdigit() and 0 <= int(x) < 1024})}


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

    fijos = set(o["pasos_fijos"])

    def fija(x):
        return ((o["primero"] and x[0] == primera) or (o["raiz"] and (x[1] - ton.tonica) % 12 == 0)
                or x[0] // PASO in fijos)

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

    # Slides: algunas notas se ligan a la siguiente (se pisan un poco: el sinte hace el portamento).
    if "slides" in o["que"] and len(res) > 1:
        res.sort()
        for i, x in enumerate(res[:-1]):
            sig = res[i + 1]
            if sig[0] > x[0] and sig[1] != x[1] and not fija(x) and rng.random() < p * 0.5:
                x[3] = sig[0] - x[0] + 2

    # Remate: la última nota resuelve en la tónica más cercana y respira hasta el final.
    if o["remate"] and res:
        res.sort()
        u = res[-1]
        tonicas = [m for m in ton.notas if (m - ton.tonica) % 12 == 0]
        u[1] = min(tonicas, key=lambda m: abs(m - u[1]))
        u[3] = max(u[3], min(largo - u[0], TPC // 4))
    return _limpiar(res, largo)


def _en(x, zona):
    return zona[0] <= x[0] < zona[1]


def pincel(notas, largo, tipo, zona, seed, ton, params=None, opciones=None):
    """Un pincel sobre la zona [a, b) (pulsos) de una frase. Siempre con seed: el mismo trazo con la
    misma seed da lo mismo; con otra seed, otra versión. Lo de fuera de la zona no se toca.
      contorno: las notas van hacia la curva dibujada (params.curva [[pulso, nota], …]) sin calcarla:
        conservan su ritmo y algo de su movimiento, y quedan en la escala.
      mutar: una mutación (con las opciones del explorador) solo en la zona.
      densidad: params.dir «mas» o «menos».
      largos: params.dir «largas» o «cortas».
      acentos: acentos en ciclo (cada 3 o 4 semicorcheas, según la seed) y lo demás más suave."""
    params = params or {}
    rng = random.Random(f"pincel:{tipo}:{seed}")
    a, b = max(0, int(zona[0])), min(largo, int(zona[1]))
    base = _limpiar([list(x) for x in notas], largo)
    fuera = [x for x in base if not a <= x[0] < b]
    dentro = [x for x in base if a <= x[0] < b]
    if tipo == "contorno":
        curva = sorted([int(t), int(n)] for t, n in (params.get("curva") or []))
        if not curva or not dentro:
            return base

        def objetivo(t):
            if t <= curva[0][0]:
                return curva[0][1]
            for (t0, n0), (t1, n1) in zip(curva, curva[1:]):
                if t0 <= t <= t1:
                    return n0 + (n1 - n0) * (t - t0) / max(1, t1 - t0)
            return curva[-1][1]
        fuerza = 0.55 + 0.35 * rng.random()
        for x in dentro:
            meta = objetivo(x[0]) + rng.choice((-2, -1, 0, 0, 1, 2))
            nueva = x[1] + (meta - x[1]) * fuerza
            x[1] = min(ton.notas, key=lambda m: abs(m - nueva)) if ton.notas else round(nueva)
        return _limpiar(fuera + dentro, largo)
    if tipo == "mutar":
        trozo = [[t - a, n, v, d] for t, n, v, d in dentro]
        nuevo = mutar(trozo, b - a, seed, opciones or {"que": ["notas", "ritmo"], "intensidad": 0.5}, ton)
        return _limpiar(fuera + [[t + a, n, v, d] for t, n, v, d in nuevo], largo)
    if tipo == "densidad":
        trozo = [[t - a, n, v, d] for t, n, v, d in dentro]
        o = {"que": [], "densidad": "mas" if params.get("dir") == "mas" else "menos", "intensidad": 0.5 + 0.4 * rng.random()}
        nuevo = mutar(trozo, b - a, seed, o, ton) if trozo else []
        return _limpiar(fuera + [[t + a, n, v, d] for t, n, v, d in nuevo], largo)
    if tipo == "largos":
        dentro.sort()
        todas = sorted(base)
        for x in dentro:
            sig = next((y[0] for y in todas if y[0] > x[0]), largo)
            if params.get("dir") == "cortas":
                x[3] = max(1, min(x[3], rng.choice((2, 3, 4))))
            else:
                x[3] = max(x[3], min(sig - x[0], rng.choice((2, 3, 4)) * PASO))
        return _limpiar(fuera + dentro, largo)
    if tipo == "acentos":
        ciclo, giro = rng.choice((3, 4, 3)), rng.randrange(0, 3)
        for x in dentro:
            s = (x[0] - a) // PASO
            x[2] = 118 if (s + giro) % ciclo == 0 else max(45, min(90, x[2] - 20))
        return _limpiar(fuera + dentro, largo)
    raise ValueError("Pincel desconocido")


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
