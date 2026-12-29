"""Cómo cierra una secuencia cada frase de su escena: el remate (la figura) y la resolución (dónde llega).

Nace del Lead (`goa/lead.py`: remates y resolución) y sirve para cualquier estilo: se pone encima de las notas ya
generadas, por la posición EN LA ESCENA, así cierra igual con un patrón de 1 compás, con «Motivo» o en una escena que no
dura frases completas. Todo sale de la escala que se le pasa; el registro, el largo y la fuerza, de la propia secuencia.

- Figuras: acerca (sus notas con su ritmo, cada vez más cerca del final), corrida, intercalada con el destino, redoble,
  nota larga, caída desde la octava y raga (la frase típica de la raga, en los grados de la escala).
- Resolución: pregunta (una frase queda abierta y la siguiente resuelve), tónica, quinta o tensión (♭2). La última frase
  antes del cambio de escena responde siempre en la pregunta.
"""
import random

from . import raga

PASO, COMPAS = 6, 96
FIGURAS = ("acerca", "corrida", "intercalada", "redoble", "larga", "caida")
TIPOS = ("", "auto") + FIGURAS + ("raga",)
RESUELVE = ("pregunta", "tonica", "quinta", "tension")
GRADO = {"tonica": 0, "quinta": 4, "tension": 1}


def acercar(indices, destino):
    """Las mismas notas (índices en la escala) llevadas de a poco al destino: cada una puede estar a lo más tan lejos en
    grados como notas faltan. La última es el destino y ninguna se repite pegada: se oye llegar, no una nota plana."""
    res, sig = [], None
    for j, i in enumerate(reversed(indices)):
        d = max(-j, min(j, i - destino))
        x = destino + d
        if sig is not None and x == sig:
            x += 1 if i >= destino else -1
        res.append(x)
        sig = x
    return res[::-1]


def _figura(tipo, rng, n, D, rg):
    """[(paso, índice de escala, largo en pasos o None = el de la secuencia, fuerza ±)] en `n` pasos, hasta el destino `D`."""
    if tipo == "corrida":
        forma = rng.choice(("baja", "baja", "terrazas", "sube"))
        if forma == "sube":
            return [(k, D - (n - 1 - k), None, k) for k in range(n)]
        if forma == "terrazas":                      # de a pares cruzados: 6 7 4 5 2 3 0
            return [(k, D + (n - 2 - k if k % 2 == 0 else n - k) if k < n - 1 else D, None, k) for k in range(n)]
        return [(k, D + n - 1 - k, None, k) for k in range(n)]
    if tipo == "intercalada":
        alto = D + rng.choice((4, 5, 6))
        return [(k, max(D + 1, alto - k // 2) if k % 2 == 0 else D, None, 6 if k % 2 == 0 else -6) for k in range(n)]
    if tipo == "redoble":
        m, g = n // 2, D + rng.choice((2, 4))
        return [(0, g, m, 0)] + [(m + k, D + 1 if k < n - m - 1 else D, None, 4 + 6 * k - 3 * (n - m)) for k in range(n - m)]
    if tipo == "larga":
        return [(0, D + 1, 1, 0), (1, D, n - 1, 8)]
    if tipo == "caida":
        a, b = n // 2, n // 4
        return [(0, D + 7, a, 6), (a, D + rng.choice((4, 2)), b, 0), (a + b, D, n - a - b, 6)]
    gs = raga.pakad_en_grados(rg)                     # raga: su frase típica, en los grados de esta escala
    cada = 2 if len(gs) * 2 <= n else 1
    gs = gs[-(n // cada):]
    ini = n - len(gs) * cada
    return [(ini + k * cada, D + g, None, 4) for k, g in enumerate(gs)]


def tipo_de(tipo, seed, k):
    """La figura de la frase `k`. En auto salen todas antes de repetir y nunca dos iguales seguidas."""
    if tipo != "auto":
        return tipo
    def bolsa(v):   # noqa: E306
        xs = list(FIGURAS)
        random.Random(f"cierre:{seed}:bolsa:{v}").shuffle(xs)
        return xs
    v, i = divmod(k, len(FIGURAS))
    xs = bolsa(v)
    if v and xs[0] == bolsa(v - 1)[-1]:
        xs = xs[1:] + xs[:1]
    return xs[i]


def poner(notas, control, seed, P, en, C, ton):
    """Las notas de una vuelta del patrón (`P` compases, puesta en el compás `en` de una escena de `C`) con sus cierres."""
    tipo = control.get("cierre") or ""
    if tipo not in TIPOS or not tipo or not notas:
        return notas
    F, n = max(1, int(control.get("cierre_frase") or 4)), max(4, min(16, int(control.get("cierre_largo") or 8)))
    a = control.get("cierre_a") if control.get("cierre_a") in RESUELVE else "pregunta"
    cuanto = float(control.get("cierre_cuanto", 1.0))
    rg = control.get("raga") if control.get("raga") in raga.RAGAS else "hijaz"
    escala = ton.notas
    cerca = lambda x: min(range(len(escala)), key=lambda i: (abs(escala[i] - x), i))   # noqa: E731
    originales = sorted(notas)
    med = lambda xs: sorted(xs)[len(xs) // 2]   # noqa: E731
    ref, vel, dur = med([x[1] for x in originales]), med([x[2] for x in originales]), min(PASO, med([x[3] for x in originales]))
    for l in range(min(P, C - en)):
        c = en + l
        ultimo = c == C - 1 and C > 1 and control.get("cierre_final", True) is not False
        if not ultimo and ((c + 1) % F or random.Random(f"cierre:{seed}:va:{c // F}").random() >= cuanto):
            continue
        fin = (l + 1) * COMPAS
        if not any(fin - COMPAS <= x[0] < fin for x in notas):
            continue                                 # ese compás calla a propósito (turnos, silencios)
        k = c // F
        rng = random.Random(f"cierre:{seed}:{k}")
        if a == "pregunta":
            grado = 0 if ultimo or k % 2 else rng.choice((4, 4, 1, 6))
        else:
            grado = GRADO[a]
        clase = (ton.tonica + ton.intervalos[min(grado, len(ton.intervalos) - 1)]) % 12
        base = ref - (ref - clase) % 12              # el destino queda bajo el centro de la secuencia: la frase baja a él
        D = cerca(base if ref - base <= 7 else base + 12)
        ini, t0 = fin - n * PASO, tipo_de(tipo, seed, k)
        dentro = [x for x in notas if ini <= x[0] < fin]
        if t0 == "acerca" and len(dentro) >= 2:
            tiempos = sorted({x[0] for x in dentro})
            voz = {t: max(x[1] for x in dentro if x[0] == t) for t in tiempos}
            nuevas = dict(zip(tiempos, acercar([cerca(voz[t]) for t in tiempos], D)))
            notas = [x for x in notas if not ini <= x[0] < fin] + [[x[0], escala[max(0, min(len(escala) - 1, nuevas[x[0]]))], *x[2:]] for x in dentro if x[1] == voz[x[0]]]
            continue
        fig = _figura("corrida" if t0 == "acerca" else t0, rng, n, D, rg)
        desde = ini + fig[0][0] * PASO
        notas = [[t, m, v, min(d, desde - t) if t < desde < t + d else d] for t, m, v, d in notas if not desde <= t < fin]
        notas += [[ini + p * PASO, escala[max(0, min(len(escala) - 1, i))], max(1, min(127, vel + f)), dur if largo is None else largo * PASO - 1] for p, i, largo, f in fig]
    return sorted(notas)
