"""Pareja: una secuencia que se acomoda a otra. La madre no se toca nunca; la que cambia es la pareja.

Las notas van como en los clips: [pulso, nota MIDI, fuerza, largo] (96 pulsos por compás). La pareja llega generada con
el estilo que sea (o es una que ya existía) y `ajustar` la calza con la madre de una de cuatro maneras:

- responde: suena solo en los huecos de la madre, con el comienzo de su propia frase, y calla antes de que ella vuelva.
- encaja: suenan juntas (un arp y un riff). Cede los golpes que tapan a la madre, comparte los fuertes, va en otra altura
  y no choca con lo que suena.
- engrana: ataca solo donde la madre no ataca: las dos hacen una línea que viaja entre dos sintes.
- sostiene: pocas notas largas por debajo, que cambian cuando la madre acentúa.

`buscar` prueba muchas seeds y deja las que mejor calzan, distintas entre sí. La misma entrada da siempre lo mismo.
"""

import random
from bisect import bisect_left
from statistics import median

PASO, TPC = 6, 96
MANERAS = {"responde": "Responde", "encaja": "Encaja", "engrana": "Engrana", "sostiene": "Sostiene"}
DEFECTO = {"manera": "responde", "hueco": 4, "pisan": 0.5, "separa": None, "imita": True}
SEPARA = {"responde": 0, "encaja": 12, "engrana": 0, "sostiene": -12}      # semitonos entre las dos, si no lo eliges


def validar(x):
    """Lo que elige la pantalla: {con, manera, hueco, pisan, separa, imita}. None si no hay pareja."""
    if not isinstance(x, dict) or not x.get("con"):
        return None
    num = lambda k, a, b: min(b, max(a, x[k])) if isinstance(x.get(k), (int, float)) and not isinstance(x.get(k), bool) else None   # noqa: E731
    res = {"con": str(x["con"])[:24], "manera": x.get("manera") if x.get("manera") in MANERAS else "responde", "imita": x.get("imita") is not False}
    for k, a, b in (("hueco", 2, 32), ("pisan", 0, 1), ("separa", -36, 36)):
        v = num(k, a, b)
        if v is not None:
            res[k] = v if k == "pisan" else int(v)
    return res
CHOCAN = (1, 2, 6, 10, 11)           # segundas, tritono y séptimas


def _pasos(notas, total):
    """(dónde ataca, dónde suena y qué): {paso: nota}, {paso: nota}. Una nota corta ocupa solo su paso."""
    ataca, suena = {}, {}
    for t, n, v, d in notas:
        p = t // PASO
        if p < total:
            ataca[p] = max(ataca.get(p, (0, 0)), (v, n))
            for q in range(p, min(total, max(p + 1, -(-(t + d - 2) // PASO)))):
                suena[q] = n
    return ataca, suena


def huecos(madre, compases, minimo=4):
    """Los silencios de la madre, [(desde, hasta)] en pasos, de al menos `minimo`. El patrón da la vuelta."""
    total = compases * 16
    _, suena = _pasos(madre, total)
    res, a = [], None
    for p in range(total + 1):
        libre = p < total and p not in suena
        if libre and a is None:
            a = p
        elif not libre and a is not None:
            if p - a >= minimo:
                res.append((a, p))
            a = None
    return res


def _octava(notas, centro):
    """La línea entera a la octava que la deja más cerca de `centro`: su dibujo no cambia."""
    if not notas:
        return []
    k = round((centro - median(n for _, n, _, _ in notas)) / 12) * 12
    return [[t, n + k, v, d] for t, n, v, d in notas]


def _calza(n, contra, esc):
    """La nota de la escala más cercana a n que no choca con lo que suena (la misma, si ya no choca)."""
    if not contra or all(abs(n - c) % 12 not in CHOCAN for c in contra):
        return n
    i = bisect_left(esc, n)
    for x in sorted(esc[max(0, i - 4):i + 4], key=lambda x: (abs(x - n), x)):
        if all(abs(x - c) % 12 not in CHOCAN for c in contra):
            return x
    return n


def ajustar(madre, otra, compases, esc, seed="1", **o):
    """La `otra` acomodada a la `madre`. Devuelve sus notas nuevas; la madre no se toca."""
    o = {**DEFECTO, **o}
    if o["separa"] is None:
        o["separa"] = SEPARA[o["manera"]]
    total, manera = compases * 16, o["manera"]
    otra = sorted([list(x) for x in otra if x[0] < total * PASO])
    if not madre or not otra:
        return otra
    ataca, suena = _pasos(madre, total)
    centro = median(n for _, n, _, _ in madre)
    rng = random.Random(f"pareja:{seed}:{manera}")
    if manera == "responde":
        return _responde(madre, otra, compases, esc, o, ataca, centro)
    if manera == "sostiene":
        return _sostiene(otra, total, esc, o, ataca, suena, centro)
    if manera == "engrana":
        linea = _octava(otra, centro + o["separa"])
        libres = [p for p in range(total) if p not in ataca]
        res, i = [], 0
        for p in libres:
            while i + 1 < len(linea) and linea[i + 1][0] <= p * PASO:
                i += 1
            _, n, v, _ = linea[i]
            res.append([p * PASO, _calza(n, [suena[p]] if p in suena else [], esc), max(40, min(118, v)), 4])
        return res
    # encaja
    linea, res = _octava(otra, centro + o["separa"]), []
    fuerte = sorted((v for v, _ in ataca.values()), reverse=True)
    corte = fuerte[max(0, len(fuerte) // 4 - 1)]
    for t, n, v, d in linea:
        p = t // PASO
        if p in ataca and not (ataca[p][0] >= corte and p % 4 == 0) and rng.random() >= o["pisan"]:
            continue
        fin = max(p + 1, -(-(t + d) // PASO))
        res.append([t, _calza(n, {suena[q] for q in range(p, min(fin, total)) if q in suena}, esc), v, d])
    return res


def _responde(madre, otra, compases, esc, o, ataca, centro):
    total, res = compases * 16, []
    linea = _octava(otra, centro + o["separa"])
    for a, b in huecos(madre, compases, o["hueco"]):
        fin = b - 1 if b - a > 3 else b                      # un respiro antes de que vuelva la madre
        base = a // 16 * 16
        desde = base + a % 4                                 # el comienzo de su frase, con sus acentos en el mismo lugar del tiempo
        trozo = [x for x in linea if desde * PASO <= x[0] < (desde + fin - a) * PASO]
        corre = (a - desde) * PASO
        if o["imita"] and base // 16 % 4 != 3:               # contesta con el ritmo de lo que acaba de oír; en el 4.º compás se suelta
            eco = {a + (p - (2 * a - fin)) for p in range(max(0, 2 * a - fin), a) if p in ataca}
            quedan = [x for x in trozo if (x[0] + corre) // PASO in eco]
            trozo = quedan if len(quedan) > 1 else trozo
        for k, (t, n, v, d) in enumerate(trozo):
            t += corre
            if k == len(trozo) - 1 and o.get("casa") is not None and base // 16 % 4 == 3:  # al cerrar la frase de 4 compases, resuelve en la tónica
                n = min((x for x in esc if x % 12 == o["casa"] % 12), key=lambda x: abs(x - n), default=n)
            res.append([t, n, v, max(2, min(d, fin * PASO - t))])
    return res


def _sostiene(otra, total, esc, o, ataca, suena, centro):
    linea, res = _octava(otra, centro + o["separa"]), []
    a = 0
    while a < total:
        b = min(total, a + 16)
        medio = [p for p in range(a + 6, min(a + 11, total)) if p in ataca and p % 2 == 0]
        cortes = [a] + ([max(medio, key=lambda p: ataca[p][0])] if medio and a // 16 % 2 else []) + [b]
        for x, y in zip(cortes, cortes[1:]):
            cerca = min(linea, key=lambda n: abs(n[0] - x * PASO))[1]
            contra = [suena[p] for p in range(x, y) if p in suena]
            peso = lambda n: sum(abs(n - c) % 12 in CHOCAN for c in contra) / max(1, len(contra)) * 12 + abs(n - cerca)   # noqa: E731,B023
            n = min((n for n in esc if abs(n - cerca) <= 7), key=peso)
            res.append([x * PASO, n, 78, (y - x) * PASO - 3])
        a = b
    return res


def medir(madre, res, compases, manera, hueco=4):
    """Qué tan bien calza: más es mejor. Y los datos con que se decidió."""
    total = compases * 16
    A, S = _pasos(madre, total)
    a, s = _pasos(res, total)
    if not a:
        return -99.0, {}
    juntas = sum(p in A for p in a) / len(a)
    choca = sum(abs(s[p] - S[p]) % 12 in CHOCAN for p in s if p in S) / max(1, sum(p in S for p in s))
    hs = huecos(madre, compases, hueco)
    lleno = sum(any(p in a for p in range(x, y)) for x, y in hs) / len(hs) if hs else 0.0
    alturas = len({n for _, n in a.values()})
    por = len(a) / compases
    quiere = {"responde": sum(y - x for x, y in hs) / compases * 0.6, "encaja": 7, "engrana": 16 - len(A) / compases, "sostiene": 1.5}[manera]
    p = -3 * choca - abs(por - quiere) / max(2, quiere) + min(alturas, 6) * 0.12
    if manera == "responde":
        p += 2 * lleno - 4 * juntas
    elif manera == "encaja":
        p -= abs(juntas - 0.3)
    return p, {"juntas": juntas, "choca": choca, "huecos": len(hs), "lleno": lleno, "por_compas": por}


def buscar(madre, candidatas, compases, esc, cuantas=8, **o):
    """De `candidatas` ([(seed, notas)]) las `cuantas` que mejor calzan ya ajustadas, distintas entre sí: [{seed, notas, puntos}]."""
    manera = o.get("manera", DEFECTO["manera"])
    todas = []
    for seed, notas in candidatas:
        res = ajustar(madre, notas, compases, esc, seed, **o)
        p, datos = medir(madre, res, compases, manera, o.get("hueco", 4))
        todas.append({"seed": seed, "notas": res, "puntos": p, "datos": datos})
    todas.sort(key=lambda x: -x["puntos"])
    clave = lambda x: {(t, n) for t, n, _, _ in x["notas"]}   # noqa: E731
    sal = []
    for x in todas:
        if x["notas"] and all(len(clave(x) & clave(y)) / max(1, len(clave(x) | clave(y))) < 0.7 for y in sal):
            sal.append(x)
        if len(sal) == cuantas:
            break
    return sal
