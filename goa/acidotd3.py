"""Ácido TD-3: líneas ácidas de 8 compases escritas para una TB-303 (o una TD-3).

Hecho con el usuario en tres rondas a ciegas (30-12-2026). Lo que votó, y que aquí es regla:
- La casa manda (dos tercios de las notas o más) y muerden pocas: la b2, la octava, la b7. Casi nada de quintas.
- La primera mitad del compás no cambia; contesta el final. Nada de compases con material ajeno.
- Los acentos van en las notas que muerden, nunca en el 1. Un solo gesto por línea.
Se compone como Alexander Robotnick: la grilla llena de la casa, y se talla con ligados, octavas y acentos.

Tres formas de partir: una seed nueva, una al estilo MarOS (el sorteo del x0xb0x), o una «madre» (las 20 líneas que le gustaron), que la seed varía.
Sale con el formato del PsyGoaEngine (goa/psygoa), como goa/goapsy.py: el motor respeta largos, fuerza y slides.
"""

import functools
import random

from .psygoa import _grado, _silencio

PASOS, COMPASES, TICKS_PASO = 16, 8, 6
RAIZ = 42                       # F#2: donde se escribe; el motor la lleva a la raíz de la armonía
FRIGIO = (0, 1, 3, 5, 7, 8, 10)
NOTA, LIGADO = 4, 2             # pulsos de una nota normal; cuánto pisa un slide a la siguiente
NORMAL, ACENTO = 96, 124
GUIAS = ("yantra", "original")
PULSOS = ("recto", "aire")
# «Recto» (31-12-2026, el usuario probándolo: «le falta ataque», «más straight», «los slides y acentos no son muy claros»):
CORTA = 3                       # media semicorchea: lo que dura cada nota en el secuenciador de la propia TD-3 (3 de 6 pulsos)
SE_OYE = 5                      # un slide de menos semitonos casi no se nota: mejor que la nota ataque

# Las que votó «Me gusta»: (id, nombre, orden de los compases, compases distintos).
# Semitonos desde la casa · a = acento · ~ = slide a la siguiente · - = ligada · . = silencio
MADRES = (
    ("r1-05", "Colmillo", "AABCADBE", (
        "0 1 1a 12a~ 7 0 . 12a 0 1 1 12 12 3 . 12",
        "0 1 1a 12a~ 7 0 . 12a 0 1 0 12 12 3 . 1",
        "0 1 1a 12a 12 3 . 12a 0 0 0 10 12 0~ 12a 0",
        "0 1 1a 12a~ 7 0 . 12a 0 1 0 12 12 0~ 12a 0",
        "0 1 1a 12a~ 7 0 . 12a 0 1 1 10a 10a 0a . .",
    )),
    ("r1-06", "Hipnótica", "ABACABCD", (
        "0 0 12a 0 0 0~ 1a 0 0 0 12a 0 . 0 10~ 12a",
        "0 0 12a 0 0 0~ 1a 0 0 0 12a 0 . 7~ 3~ 1a",
        "0 0 12a 12a 0 0~ 1a 0 0 0 12a 15a~ 12 . 10~ 7a",
        "0 0 12a 0 0 0~ 1a 0 12a 12a 12a - 10~ 7~ 1~ 0",
    )),
    ("r1-07", "Trepadora", "ABACBBCD", (
        "0 . 0a~ 7~ 12~ 10 12a 8a 0 0 12 . 0 . 12 8",
        "0 . 0a~ 7~ 12~ 10 12a 8a 0 0 12 . 0 . 12~ 8",
        "0 . 12a 8 0 . 12a 8a 0 1 13 . 0 10a 10a 10a",
        "0 . 0a~ 7~ 12~ 10 12a 8a 0 0 12 12a~ 7 0 12 .",
    )),
    ("r1-14", "Terca", "ABABCBCD", (
        "0 0 0a 0 0 0 0a 3~ 0 0 0a 0 10a . 0 0",
        "0 0 0a 0 0 0 0a 3~ 0 0 0a 0 10a . 12~ 0",
        "0 0 12a 0 0 0 12a 3~ 0 0 12a 0 10a . 13a~ 12",
        "0 0 12a 0 0 0 12a 15~ 12 10 8 7 12a 12a 12a .",
    )),
    ("r1-20", "Rasante", "ABBCCDDE", (
        "0 0 0 1 0 3a 1 1a 0 0 0 1 0 3a~ 1~ 0a",
        "0 0 0 1 0 3a 1 1a 0 3 1 0 0 3a~ 1~ 0a",
        "0 0 0 12 0 3a 1 1a 0 0 1 0 0 3a~ 0 -",
        "0 0 3 12 0 0a 1 1a 0 0 1 0 0 3a~ 0 -",
        "0 3 3 12 0 0a 1 1a 0 0 1 0 0 3a~ 0 -",
    )),
    ("r2-02", "Vaivén", "ABACBBCD", (
        "0 . 12a 12 12 1 0a 0 0 0~ 1a~ 0 12 1 0 0a",
        "0 . 12a 12 12 1 12a 0 0 0~ 1a~ 0 12 1 0 0a",
        "0 . 12a 12 12 1 13a~ 12~ 1~ 0 13 . 12 3 1 1",
        "0 . 12a 12 12 1 0a 0 0 0~ 1a~ 12a~ 0 0 0 .",
    )),
    ("r2-03", "Sierra", "ABACABCD", (
        "0 0 1a 0 0 0 12a 0 0 0 1a 0 0~ 12a 0 .",
        "0 0 1a 0 0 0 12a 0 0 0 1a 0 0~ 13a~ 12 10",
        "0 0 1a 0 0 0 12a 0 12 12 13a 12 0~ 12a 10 .",
        "0 0 1a 0 0 0 12a 0 0 0 12a - 13~ 12~ 1a .",
    )),
    ("r2-10", "Aguijón", "ABACDBCE", (
        "0 1 0 0a 0 1 0a 12a~ 7 0 0 0a . 1 0a 0",
        "0 1 0 0 0 8 0a 12a~ 7 0 0 0a . 1 0a 0",
        "0 1 0 0a 0 1 0a 0a 0 5 3 3 . 0~ 12a 0",
        "0 1 0 0 0 8 0a 12a~ 7 0 0 0a . 0~ 12a 0",
        "0 1 0 0a 0 1 0a 12a~ 7 0 0 0 0 0a 0a 0",
    )),
    ("r2-11", "Culebra", "ABACABCD", (
        "0 0~ 1~ 0 0 0 10a 12a~ 0 0~ 1~ 0 . 0 0a 0",
        "0 0~ 1~ 0 0 0 10a 12a~ 0 0 8a~ 7~ 1 0 0a 0",
        "0 0~ 12~ 0 0 0 10a 12a~ 0 0~ 12~ 0 . 1 1a 0",
        "0 0~ 1~ 0 0 0 10a 12a~ 13 12 10a 8~ 1a - 0 .",
    )),
    ("r2-13", "Doble filo", "ABACDBCE", (
        "0 0 0a 13 0 0 0a - 0 1a 0a 13 0 0 . 13a",
        "0 0 0a 13~ 0 0 0a - 0 1a 0a 13 0 0 . 13a",
        "0 0 0a 13 0 0 0a . 0 3 0a~ 7~ 12~ 10 . 17",
        "0 0 0a 13~ 0 0 0a - 0 1a 12a~ 10~ 1~ 0 . 13a",
        "0 0 0a 13 0 0 0a - 0 1a 0a 0 0 0a . .",
    )),
    ("r2-14", "Martillo", "ABACACBD", (
        "0 0 0 0a 0 0 0 1a~ 0 0 0 0a 0 . 12a 0",
        "0 0 0 0a 0 0 0 1a~ 0 0 0 0a 12a 12a 12a 0",
        "0 0 0 12a 0 0 0 13a~ 12 0 0 12a 0 . 10a~ 0",
        "0 0 0 0a 0 0 0 1a~ 0 -2 0 0a 1a~ 3~ 1~ 0",
    )),
    ("r2-15", "Relámpago", "ABACBBCD", (
        "0 . 1a 15a~ 7 0 1 0a 0 0 1 . 0 0 1a 0",
        "0 . 1a 15a~ 7 0 1 0a 0 0 12 . 0 0 1a 0",
        "0 . 1a 0a 0 0 1 0a 0 -2 0 . 0 12a 12a 0a",
        "0 . 1a 15a~ 7 0 1 0a 0 0 1 0~ 12a 0 1a .",
    )),
    ("r3-01", "Goteo", "ABCDABDE", (
        "0 0 0 0a 0 0~ 1~ 0 . 0 0 1a - 12a 0 10a",
        "0 0 0 0a 0 0~ 1~ 0 . 0 0 1a 0 1a 0 12a",
        "0 0 0 0a 0 0~ 1~ 0 . 0 0 0a 1 12a 0 1a",
        "0 0 0 12a 0 0~ 1~ 0 . 0 0 13a 10a~ 12 0 .",
        "0 0 0 0a 0 0~ 1~ 0 . 0 0 0a 1a~ 3~ 1~ 0",
    )),
    ("r3-02", "Resorte", "ABACABDE", (
        "0 0 10a 0 0 3a~ 1~ 0 0 0 10a 0 0 . 0 1a",
        "0 0 10a 0 0 3a~ 1~ 0 0 0 0a 0 0 . 0 10a",
        "0 0 10a 0 0 3a~ 1~ 0 0 0 10a 0 0 0~ 12~ 0",
        "0 0 10a 0 0 3a~ 1~ 0 0 0 10a 0 1a~ 0 0 0a",
        "0 0 10a 0 0 3a~ 1~ 0 0 0 0 0a 1a~ 3~ 1~ 0",
    )),
    ("r3-03", "Remolino", "AABCADCE", (
        "0 0~ 1~ 0a 0 0 1a 0 - 0 0 3a 0 0 12a 0",
        "0 0~ 1~ 0a 0 0 1a 0 - 1 0 3a 0 0 12a 0",
        "0 0~ 1~ 0a 0 0 1a 0 - 0 0 3a 0~ 13a~ 12 10",
        "0 0~ 1~ 0a 0 0 13a 0 - 0 0 15a 0 0~ 12~ 0",
        "0 0~ 1~ 0a 0 0 1a 0 - 0 0a 0 0a 0 . .",
    )),
    ("r3-04", "Pocos acentos", "ABACABCD", (
        "0 0 0 0 0 0 12a 0 0 0 0 0 0 . 1a 0",
        "0 0 0 0 0 0 12a 0 0 0 0 0 3~ 1~ 0 0",
        "0 0 0 0 0 0 13a~ 12 0 0 0 0 0 . 10a 12",
        "0 0 0 0 0 0 12a 0 0 0 0~ 12~ 0 0 1a .",
    )),
    ("r3-05", "Mordida", "ABCDABDE", (
        "0 0 1a 0 0 0 0 12a . 0 3a~ 1~ 0 . 0 12a",
        "0 0 1a 0 0 0 0 12a . 0 3a~ 1 1a~ 0 0 0a",
        "0 0 1a 0 0 0 0 12a . 10 3a~ 1~ 0 . 1 12a",
        "0 0 13a 0 0 0 0 12a . 0 3a~ 1~ 0 0 3a~ 1",
        "0 0 1a 0 0 0 0 12a . 0 0a 0 0a 0 . .",
    )),
    ("r3-06", "Grave", "ABACABCD", (
        "0 1a 0 0 -12 0 0a 0 0 1a 0 0 -12 0 12a 0",
        "0 1a 0 0 -12 0 0a 0 0 1a 0 0 10a~ 12 12a 0",
        "0 1a 0 0 -12 0 12a 0 0 13a 0 0 -12 0 12a 13",
        "0 1a 0 0 -12 0 0a 0 0 1a 0~ 1~ 0 0a 0 .",
    )),
    ("r3-11", "Atada", "ABACABCD", (
        "0 0 0~ 12~ 0 0 0 1a 0 0 0~ 12~ 0 . 0 10a",
        "0 0 0~ 12~ 0 0 0 1a 0 0 0~ 12~ 0 13a~ 12 1a",
        "0 0 0~ 12~ 0 0 0 13a 0 0 0~ 12~ 0 . 12a 10",
        "0 0 0~ 12~ 0 0 0 1a 0 0 12a - 12~ 10~ 1a .",
    )),
    ("r3-13", "Zarpazo", "ABACABDE", (
        "0 3a~ 1~ 0 0 0 0a . 0 0 1a 0 -12 12a 0 0",
        "0 3a~ 1~ 0 0 0 0a . 1 0 1a 0 -12 12a 0 0",
        "0 3a~ 1~ 0 0 0 0a . 0 0 1a 0 0 0 3a~ 1",
        "0 3a~ 1~ 0 0 0 12a . 0 0 13a 0 0 0~ 12~ 0",
        "0 3a~ 1~ 0 0 0 0a . 0 0 0 0a 1a~ 3~ 1~ 0",
    )),
)


def _n(g, a=0, s=0, t=0):
    return {"g": g, "a": a, "s": s, "t": t}


def _leer(texto):
    res = []
    for x in texto.split():
        if x == ".":
            res.append(None)
        elif x == "-":
            res.append(_n(res[-1]["g"], t=1))
        else:
            res.append(_n(int(x.strip("a~")), int("a" in x), int("~" in x)))
    return res


def _copia(c):
    return [dict(p) if p else None for p in c]


# --- De la seed ------------------------------------------------------------------------------

# Qué muerde en cada tiempo del compás, y en qué semicorchea del tiempo.
RESPUESTAS = ((1, 12, 1, 12), (12, 1, 12, 1), (0, 1, 0, 12), (0, 0, 1, 10), (12, 12, 1, 12), (1, 1, 12, 1), (0, 12, 0, 1),
              (10, 12, 10, 1), (0, 3, 0, 1), (1, 0, 1, 12), (12, 10, 12, 13), (0, 0, 0, 12), (3, 1, 3, 12))
LUGARES = ((2, 2, 2, 2), (3, 3, 3, 3), (2, 3, 2, 3), (3, 2, 3, 2), (2, 2, 2, 1), (1, 3, 1, 3), (3, 3, 3, 2), (2, 1, 2, 3))
# «cae» (13 -> 12 -> 1) quedó fuera: 4 de las 5 tibias de la última ronda lo llevaban y ninguna de las que gustaron.
GESTOS = (("octava atada", 3), ("octava abajo", 1), ("muerde", 2), ("vecina", 2), ("larga", 1.5))
COLAS = ("0 12a 12a 12a", "0~ 13a~ 12 10", "0 0 3a~ 1", "0 0~ 12~ 0", "12a . 0 1a", "0 1a 0 12a", "10a~ 12 0 .", "1a~ 0 0 0a", "0 0 0a 0a")
REMATES = ("0 0 13~ 12~ 1a .", "0 0a 1a~ 3~ 1~ 0", "12a 12a 12a . 1a~ 0", "12a~ 10~ 1~ 0 0 .", "0 0 12a 13a~ 12 .", "0a 0 0a 0 . .")


def _gesto(nombre, r):
    if nombre == "octava atada":            # Robotnick: ligado de tres con la del medio en otra octava
        b = r.choice((0, 0, 1))
        return [_n(b, 0, 1), _n(b + 12, 0, 1), _n(b)]
    if nombre == "octava abajo":
        return [_n(0, 0, 1), _n(-12, 0, 1), _n(0)]
    if nombre == "muerde":
        return [_n(3, 1, 1), _n(1, 0, 1), _n(0)]
    if nombre == "vecina":
        return [_n(0, 0, 1), _n(1, 0, 1), _n(0)]
    g = r.choice((0, 12))
    return [_n(g, 1), _n(g, t=1), _n(0)]


def _pega(c, lugar, pasos):
    for i, p in enumerate(pasos):
        if lugar + i < PASOS:
            c[lugar + i] = dict(p) if p else None


def _ata(c, i):
    if c[i - 1]:
        c[i - 1]["s"] = 0
        c[i] = _n(c[i - 1]["g"], t=1)


def _limpiar(L):
    """Ninguna ligadura ni slide queda colgando, y nada desliza sobre la misma nota."""
    for i, p in enumerate(L):
        if not p:
            continue
        antes, sigue = L[i - 1] if i else None, L[(i + 1) % len(L)]
        if p["t"] and (not antes or antes["g"] != p["g"]):
            p["t"] = 0
        if p["s"] and (not sigue or sigue["t"] or sigue["g"] == p["g"]):
            p["s"] = 0
    return L


def _componer(r, locura):
    manso = locura < 0.35
    muerdes, lugar = r.choice(RESPUESTAS), r.choice(LUGARES)
    A, bocas = [_n(0) for _ in range(PASOS)], []
    for t in range(4):
        if manso and t % 2 == 0:            # hipnótica: muerde una vez por medio compás
            continue
        i = t * 4 + lugar[t]
        A[i]["g"] = muerdes[t]
        bocas.append(i)
    if r.random() < .3 * (not manso) + .3 * locura:
        i = r.choice([x for x in range(1, PASOS) if x not in bocas and x % 4])
        A[i]["g"] = r.choice((12, 1, 10))
        bocas.append(i)
    firma = r.choices([g for g, _ in GESTOS], [w for _, w in GESTOS])[0]
    lg = r.choice((1, 5, 6, 9, 10))
    _pega(A, lg, _gesto(firma, r))
    firmes = set(range(lg, lg + 3))
    libres = [i for i in (4, 7, 8, 11, 12, 13, 15) if i not in firmes and i not in bocas]
    for i in r.sample(libres, min(len(libres), 1 if locura < .4 else r.choice((1, 2)))):   # respira: silencio, ligada o muy grave
        q = r.random()
        if q < .65:
            A[i] = None
        elif q < .85:
            _ata(A, i)
        else:
            A[i]["g"] = -12
    cuantos = 2 if manso else 4
    puestos = [i for i in sorted(bocas) if A[i] and not A[i]["t"] and i not in firmes]
    for i in puestos[:cuantos]:
        A[i]["a"] = 1
    faltan = cuantos - sum(bool(p and p["a"]) for p in A)
    otros = [i for i in (3, 7, 11, 14, 15, 10, 6) if A[i] and not A[i]["a"] and not A[i]["t"]]
    for i in r.sample(otros, max(0, min(faltan, len(otros)))):
        A[i]["a"] = 1
    cola1, cola2 = r.sample(COLAS, 2)
    B = _copia(A)
    _pega(B, 12, _leer(cola1))
    G = _copia(A)                           # el giro: las mismas mordidas suben una octava
    for i in bocas:
        if G[i] and i not in firmes and not G[i]["t"] and G[i]["g"] < 10 and i >= 4 - 4 * (locura > .7):
            G[i]["g"] += 12
    if not manso:
        _pega(G, 12, _leer(cola2))
    D = _copia(A)                           # el detalle: cambia una nota de la segunda mitad (dos con locura)
    cand = [i for i in range(8, PASOS) if D[i] and i not in firmes and not D[i]["t"]]
    for i in r.sample(cand, min(len(cand), 1 + (locura > .6))):
        D[i]["g"] = r.choice([x for x in (0, 1, 12, 10) if x != D[i]["g"]])
    R = _copia(A)
    _pega(R, 10, _leer(r.choice(REMATES)))
    forma = r.choice(((A, B, A, G, A, B, G, R), (A, D, A, B, A, D, G, R), (A, A, D, B, A, G, B, R), (A, B, D, G, A, B, G, R)))
    L = [dict(p) if p else None for c in forma for p in c]
    if not manso and r.random() < .3 and L[63] and not L[63]["t"] and L[64]["g"] != L[63]["g"]:
        L[63]["s"] = 1                      # una sola vez, el slide cruza la vuelta
    return _limpiar(L)


def _tramo(x, a, b, margen):
    return max(0.0, 1 - max(a - x, x - b, 0) / margen)


def medir(L):
    cs = [L[i:i + PASOS] for i in range(0, len(L), PASOS)]
    at = [p for p in L if p and not p["t"]]
    g = [p["g"] for p in at]
    N = len(at)
    racha = m = 1
    for a, b in zip(at, at[1:]):
        racha = racha + 1 if (a["g"], a["a"], a["s"]) == (b["g"], b["a"], b["s"]) else 1
        m = max(m, racha)
    igual = lambda c: sum((a and a["g"]) == (b and b["g"]) for a, b in zip(cs[0][:8], c[:8])) / 8   # noqa: E731
    return {"dens": N / len(cs), "acentos": sum(p["a"] for p in at) / len(cs), "slides": sum(p["s"] for p in at) / len(cs),
            "casa": sum(x % 12 == 0 for x in g) / N, "b2": sum(x % 12 == 1 for x in g) / len(cs),
            "color": sum(x % 12 not in (0, 1, 3, 10) for x in g) / N, "repite": sum(a == b for a, b in zip(g, g[1:])) / N,
            "salto": sum(abs(a - b) for a, b in zip(g, g[1:])) / max(1, N - 1), "racha": m,
            "primera": sum(igual(c) for c in cs[1:]) / (len(cs) - 1), "nuevos": sum(a != b for a, b in zip(cs, cs[1:]))}


def juzgar(m, locura):
    """Cuánto se parece a lo que votó. La hipnótica lleva menos acentos y más casa, a propósito."""
    manso = locura < 0.35
    return (2.0 * (_tramo(m["casa"], .76, .92, .1) if manso else _tramo(m["casa"], .66, .8, .1)) + 1.0 * _tramo(m["color"], 0, .05, .1)
            + 1.8 * _tramo(m["primera"], .86, 1, .2) + 1.5 * _tramo(m["repite"], .34, .7 if manso else .58, .12)
            + 1.4 * _tramo(m["b2"], .5 if manso else .9, 3.2, .8) + 1.2 * _tramo(m["acentos"], 1.6 if manso else 3, 3 if manso else 4.6, 1.2)
            + 1.2 * _tramo(m["slides"], .9, 3.4, 1) + 1.0 * _tramo(m["dens"], 13.8, 15.6, 1.5) + .8 * _tramo(m["salto"], 1.5 if manso else 2.4, 5, 1.5)
            + .8 * _tramo(m["racha"], 1, 8 if manso else 4, 2) + .8 * _tramo(m["nuevos"], 5, 7, 2))


TOPE = 13.5     # el puntaje completo; con esto ya no hace falta seguir buscando


def _nueva(seed, locura):
    mejor = None
    for k in range(120):
        L = _componer(random.Random(f"td3:{seed}:{k}"), locura)
        p = juzgar(medir(L), locura)
        if mejor is None or p > mejor[0]:
            mejor = (p, L)
        if p >= TOPE - .05:
            break
    return mejor[1]


# --- De una madre ------------------------------------------------------------------------------

def _hija(madre, seed, cambia):
    """La madre, con cambios solo en la segunda mitad del compás (0 = tal cual)."""
    _, _, forma, compases = madre
    cs = {letra: _leer(t) for letra, t in zip("ABCDEFGH", compases)}
    if cambia > 0:
        r = random.Random(f"td3:{seed}:{madre[0]}")
        letras = [x for x in cs if x != "A"]
        for x in r.sample(letras, max(1, round(len(letras) * cambia))) if letras else []:   # otra respuesta al final
            _pega(cs[x], 12, _leer(r.choice(COLAS)))
        cand = [i for i in range(8, PASOS) if all(c[i] and not c[i]["t"] and not c[i]["s"] and not (c[i - 1] or {"s": 1})["s"] for c in cs.values())]
        for i in r.sample(cand, min(len(cand), round(3 * cambia))):                          # y una mordida nueva, igual en todos
            g = r.choice((0, 1, 12, 10))
            for c in cs.values():
                c[i]["g"] = g
        if cambia > .6:
            _pega(cs[forma[-1]], 10, _leer(r.choice(REMATES)))
    return _limpiar([dict(p) if p else None for x in forma for p in cs[x]])


# --- Al estilo MarOS ------------------------------------------------------------------------------
# El sorteo del firmware MarOS 1.5 para el x0xb0x (randomizer.c; NeoB0x usa el mismo), pasado a Python y adaptado.
# Licencia MIT, (c) 2005 Limor Fried; MarOS: mario1089 y Nordcore. Se permite usar, copiar y modificar conservando este
# aviso; se entrega «tal cual», sin garantías.
# Probabilidades en %: otra nota, octava, y que sea abajo, silencio, larga, de 3, de 4, acento, slide, repetir, media escala, «waup»
MAROS = ((20, 20, 20, 0, 0, 0, 0, 25, 0, 35, 40, 10), (20, 20, 20, 0, 0, 0, 0, 25, 25, 30, 30, 20), (50, 40, 20, 0, 0, 0, 0, 25, 35, 25, 30, 15),
         (30, 20, 20, 20, 10, 0, 0, 25, 25, 25, 30, 10), (50, 40, 0, 30, 30, 0, 0, 35, 35, 25, 30, 10), (35, 25, 20, 15, 30, 30, 30, 25, 25, 25, 30, 10))
LLENAS = 3                      # las primeras no llevan silencios ni largas


def _maros_compas(r, receta, octavas, tope):
    otra, sube, abajo, calla, larga, tres, cuatro, acento, slide, _, _, waup = receta
    si = lambda p: r.random() * 100 < p                                                      # noqa: E731
    c, i, antes = [], 0, None
    while len(c) < PASOS:
        i = len(c)
        hay_waup = i < PASOS - 1 and si(waup)
        largo = 1 if hay_waup or not si(larga) else 3 if si(tres) else 4 if si(cuatro) else 2
        if not hay_waup and si(calla):
            c += [None] * largo
            antes = None
            continue
        g = r.choice([x for x in FRIGIO[1:] if x <= tope]) if si(otra) else 0
        if si(sube * octavas):
            g += -12 if si(abajo) else 12
        if g in (0, 8, 10) and si(50 * octavas):    # allá también baja la mitad de las raíces
            g -= 12
        if hay_waup:                                # la nota salta arriba, acentuada, y se desliza una octava abajo
            g -= 12 * (g > 3)                       # sin pasarse de dos octavas sobre la más grave
            c += [_n(g + 12, 1, 1), _n(g)]
            antes = g
            continue
        c.append(_n(g, int(si(acento)), int(antes is not None and g != antes and si(slide))))
        c += [_n(g, t=1) for _ in range(largo - 1)]
        antes = g
    return c[:PASOS]


def _maros(seed, octavas, aire):
    """Un compás sorteado que se repite, como en el x0xb0x; cada cuatro, el último tiempo se sortea de nuevo."""
    r = random.Random(f"td3:maros:{seed}")
    receta = r.choice(MAROS if aire else MAROS[:LLENAS])
    tope = 6 if r.random() * 100 < receta[10] else 12
    A = _maros_compas(r, receta, octavas, tope)
    if r.random() * 100 < receta[9]:                # una célula de 4 pasos, o medio compás, que se repite
        cuanto, hasta = r.choice(((4, 8), (4, 12), (8, 16)))
        for i in range(cuanto, hasta):
            A[i] = dict(A[i % cuanto]) if A[i % cuanto] else None
    A[0] = _n(A[0]["g"] if A[0] else 0)             # el 1 siempre suena, sin acento
    faltan = 2 - sum(bool(p and p["a"]) for p in A)
    if faltan > 0:                                  # alguno tiene que llevar: sin acentos no muerde
        libres = [i for i in (2, 3, 6, 7, 10, 11, 14) if A[i] and not A[i]["a"] and not A[i]["t"]]
        for i in r.sample(libres, min(faltan, len(libres))):
            A[i]["a"] = 1
    if not aire:                                    # su slide va en la parte que se repite
        A = _con_slide(_llenar(A), seed, True, 12)
    L = []
    for k in range(COMPASES):
        c = _copia(A)
        if k % 4 == 3:
            _pega(c, 12, _maros_compas(r, receta, octavas, tope)[:4])
        L += c
    return _limpiar(L)


# --- Cuántos slides y acentos ---------------------------------------------------------------------

def _dosis(L, seed, slides, acentos):
    """0.5 = como se escribió. Menos: se sacan (siempre las mismas primero). Más: se suman donde calzan, igual en cada compás."""
    r = random.Random(f"td3:dosis:{seed}")
    orden = r.sample(range(PASOS), PASOS)
    ataca = lambda i: L[i] and not L[i]["t"]                                                 # noqa: E731
    for clave, cuanto in (("s", slides), ("a", acentos)):
        if cuanto < .5:
            fuera = set(orden[:round(PASOS * (1 - 2 * cuanto))])
            for i, p in enumerate(L):
                if p and i % PASOS in fuera:
                    p[clave] = 0
        elif cuanto > .5:
            donde = [k for k in orden if k % 4 != 3] if clave == "s" else [k for k in orden if k % 4]   # el 1 y el bombo se atacan limpios
            dentro = set(donde[:round(len(donde) * (cuanto - .5) * (1.6 if clave == "s" else 1.2))])
            for i, p in enumerate(L):
                if i % PASOS in dentro and ataca(i) and (clave == "a" or i + 1 < len(L) and ataca(i + 1)):
                    p[clave] = 1
    return _limpiar(L)


# --- Recto: la grilla llena ------------------------------------------------------------------------

def _llenar(L):
    """Las 16 semicorcheas atacan: donde había un silencio va la casa, y lo ligado vuelve a atacar."""
    L = [_n(0) if p is None else _n(p["g"]) if p["t"] else dict(p) for p in L]
    for i, p in enumerate(L):
        if p["s"] and abs(L[(i + 1) % len(L)]["g"] - p["g"]) < SE_OYE:
            p["s"] = 0
    return L


def _con_slide(L, seed, nueva, hasta=PASOS):
    """Al menos un slide que se oiga por compás: el salto que la línea ya tiene, en el mismo lugar cada vez. Si una línea
    nueva no tiene ninguno, un salto de octava."""
    orden = random.Random(f"td3:recto:{seed}").sample([i for i in range(1, PASOS - 1) if i % 4 != 3], 11)
    orden = [i for i in orden if i < hasta - 1]
    for c in range(0, len(L), PASOS):
        if any(p["s"] for p in L[c:c + min(hasta, PASOS)]):
            continue
        k = next((c + i for i in orden if abs(L[c + i + 1]["g"] - L[c + i]["g"]) >= 7), None)
        if k is None and nueva:
            k = next((c + i for i in orden if L[c + i]["g"] == L[c + i + 1]["g"] == 0 and not L[c + i]["a"] and not L[c + i + 1]["a"]), None)
            if k is None:                   # nada quieto donde ponerlo: la misma nota, una octava arriba
                k = next((c + i for i in orden if L[c + i]["g"] <= 7 and not L[c + i + 1]["a"]), None)
            if k is not None:
                L[k + 1]["g"] = L[k]["g"] + 12
        if k is not None:
            L[k]["s"] = 1
    return L


def _acentos_claros(L):
    """El acento se oye en el ataque: si cae en una nota a la que se llega deslizando, pasa a la que parte. Y nunca dos
    seguidos: el segundo no contrasta con nada. El 1 va siempre sin acento."""
    for i, p in enumerate(L):
        antes = L[i - 1]
        if p["a"] and antes["s"]:
            p["a"] = 0
            if (i - 1) % PASOS and not L[i - 2]["s"]:
                antes["a"] = 1
    for i, p in enumerate(L):
        if p["a"] and L[i - 1]["a"]:
            (L[i - 1] if p["s"] else p)["a"] = 0    # se queda el que parte un slide: ahí es donde más se oye
    return L


# --- Para el motor --------------------------------------------------------------------------------

def opciones(cfg):
    def num(k, d):
        try:
            return max(0.0, min(1.0, float(cfg.get(k, d))))
        except (TypeError, ValueError):
            return d
    madre = str(cfg.get("atd3_madre", "") or "")
    guia = cfg.get("atd3_guia", "yantra")
    return {"madre": madre if madre == "maros" or any(m[0] == madre for m in MADRES) else "", "cambia": num("atd3_cambia", .3), "slides": num("atd3_slides", .5),
            "acentos": num("atd3_acentos", .5), "locura": num("atd3_locura", .5), "guia": guia if guia in GUIAS else "yantra", "octavas": num("atd3_octavas", .3),
            "pulso": "aire" if cfg.get("atd3_pulso") == "aire" else "recto"}


@functools.lru_cache(maxsize=256)
def _linea(seed, madre, cambia, slides, acentos, locura, pulso, octavas):
    m = next((x for x in MADRES if x[0] == madre), None)
    L = _maros(seed, octavas, pulso == "aire") if madre == "maros" else _hija(m, seed, cambia) if m else _nueva(seed, locura)
    if pulso == "aire":
        return tuple(_dosis(L, seed, slides, acentos))
    L = _acentos_claros(_con_slide(_llenar(L), seed, not m))
    L = _dosis(L, seed, slides, acentos)
    if slides > .5:                         # los que se sumaron, solo si se oyen
        for i, p in enumerate(L):
            p["s"] = int(p["s"] and abs(L[(i + 1) % len(L)]["g"] - p["g"]) >= SE_OYE)
    return tuple(L)


def linea(seed, op):
    """Los 128 pasos: None o {g: semitonos desde la casa, a: acento, s: slide, t: ligada}."""
    return _linea(str(seed), op["madre"], op["cambia"], op["slides"], op["acentos"], op["locura"], op.get("pulso", "recto"), op.get("octavas", .3))


def patron(seed, op):
    L = linea(seed, op)
    pasos = [_silencio() for _ in L]
    larga = NOTA if op.get("pulso") == "aire" else CORTA
    for i, x in enumerate(L):
        if not x or x["t"]:
            continue
        k = i + 1
        while k < len(L) and L[k] and L[k]["t"]:
            k += 1
        desliza = bool(L[k - 1]["s"]) and k < len(L)
        dur = (k - i) * TICKS_PASO + LIGADO if desliza else (k - i - 1) * TICKS_PASO + larga
        nota = RAIZ + x["g"]
        pasos[i].update(suena=True, acento=bool(x["a"]), psygoa_raiz=RAIZ, psygoa_guia=op["guia"], psygoa=[
            {"nota": nota, "ini": 0, "dur": dur, "vel": ACENTO if x["a"] else NORMAL, "slide": desliza, "acento": bool(x["a"]),
             "grado": _grado(nota, RAIZ, FRIGIO)}])
    return pasos


def lista():
    return {"madres": [[m[0], m[1]] for m in MADRES]}
