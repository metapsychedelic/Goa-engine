"""Flautas: frases de 8 compases que respiran, con adornos y deslices, para una flauta (o lo que quieras que cante).

Pedido del usuario (31-12-2026), que oyó estas frases en el probador granular: «estilo encantador de serpientes o
secuencias más flautísticas». Cinco maneras:

- **encantador**: notas largas que se mecen entre la casa y sus vecinas, con notas de gracia y trinos; en Hijaz.
- **bansuri**: pocas notas, muy largas, unidas con deslices.
- **danza**: rápida y sincopada, con aire al final de cada frase.
- **llamado**: una frase arriba y su respuesta más abajo.
- **semis**: semicorcheas hipnóticas alrededor de la casa.

Las frases tienen forma: se dicen, se repiten con otro final, suben y vuelven a la casa. Los silencios son la
respiración: van por diseño y no se rellenan (REGLAS.md). Un desliz es una nota que pisa a la siguiente: el sinte
desliza si tiene glide. El temblor de las notas largas lo pone el sinte (LFO); aquí van solo notas.
Sale con el formato del PsyGoaEngine, como goa/goapsy.py y goa/acidotd3.py: el motor respeta largos, fuerza y slides.
"""
import functools
import math
import random

from .psygoa import _grado, _silencio

PASOS, COMPASES, T = 16, 8, 6
TOTAL = PASOS * COMPASES
RAIZ = 60
HIJAZ, FRIGIO = (0, 1, 4, 5, 7, 8, 10), (0, 1, 3, 5, 7, 8, 10)
TIPOS = ("encantador", "bansuri", "danza", "llamado", "semis")
NOMBRES = {"encantador": "Encantador de serpientes", "bansuri": "Bansuri lenta, con deslices", "danza": "Flauta que baila",
           "llamado": "Llamado y respuesta", "semis": "Flauta en semicorcheas"}
ESCALAS = ("hijaz", "tema")
PARTE = {"tercera": 2, "quinta": 4, "octava": 7}      # «Parte desde»: en Hijaz lo pone la frase; en la escala del tema, el motor
Q = 4                           # el grado de la quinta

# Ritmos de dos compases, en semicorcheas; el negativo es aire.
CELDAS = {
    "encantador": ((6, 2, 4, 4, 10, -6), (3, 1, 4, 2, 2, 2, 12, -6), (8, 2, 2, 2, 2, 10, -6), (4, 1, 1, 2, 8, 2, 2, 6, -6), (2, 2, 2, 2, 6, 2, 10, -6)),
    "bansuri": ((14, 2, 10, -6), (10, 6, 12, -4), (4, 12, 4, 6, -6), (20, 2, 4, -6)),
    "danza": ((1, 1, 2, 1, 1, 2, 3, 1, 4, -2, 2, 2, 6, -4), (3, 3, 2, 1, 1, 1, 1, 4, 2, 2, 8, -4),
              (2, 1, 1, 2, 2, -1, 1, 1, 1, 4, 3, 3, 6, -4), (1, 1, 1, 1, 4, 1, 1, 1, 1, 4, 2, 2, 8, -4)),
}
LLAMADOS = ((3, 1, 4, 8), (2, 2, 2, 2, 8), (6, 2, 8), (1, 1, 2, 4, 8))
# (de dónde parte, por dónde camina)
CAMINO = {"encantador": ((0, 2, Q), (1, 1, -1, -1, 0, -1, 2)), "bansuri": ((0, Q, 2), (1, -1, 2, -2, 1)),
          "danza": ((Q, 0, 7), (1, -1, 1, -1, -1, 2, -2)), "llamado": ((Q, 7), (1, -1, -1, 2))}


def _num(cfg, k, d):
    try:
        return max(0.0, min(1.0, float(cfg.get(k, d))))
    except (TypeError, ValueError):
        return d


def opciones(cfg):
    return {"tipo": cfg.get("flauta_tipo") if cfg.get("flauta_tipo") in TIPOS else TIPOS[0],
            "escala": cfg.get("flauta_escala") if cfg.get("flauta_escala") in ESCALAS else ESCALAS[0],
            "parte": PARTE.get(cfg.get("relacion"), 0),
            "adornos": _num(cfg, "flauta_adornos", 0.5), "deslices": _num(cfg, "flauta_deslices", 0.4)}


def _camina(r, tipo, n):
    parte, saltos = CAMINO[tipo]
    g, res = r.choice(parte), []
    for _ in range(n):
        res.append(g)
        g = max(-1, min(9, g + r.choice(saltos)))
    return res


@functools.lru_cache(maxsize=256)
def frase(seed, tipo):
    """[(paso, largo en pasos, grado)]: la melodía sin adornos."""
    r, res = random.Random(f"flauta:{tipo}:{seed}"), []

    def dice(celdas, grados, p):
        for largo, g in zip(celdas, grados):
            if largo > 0:
                res.append((p, largo, g))
            p += abs(largo)

    if tipo in CELDAS:
        a, b = r.choice(CELDAS[tipo]), r.choice(CELDAS[tipo])
        ga, gb = _camina(r, tipo, len(a)), _camina(r, tipo, len(b))
        # B sube como un arco: es la parte alta de la frase
        gb = [min(11, g + round(2 + 2 * math.sin(math.pi * i / len(b)))) for i, g in enumerate(gb)]
        ultima = max(i for i, x in enumerate(a) if x > 0)

        def cierra(donde):
            g = list(ga)
            g[ultima] = donde
            g[ultima - 1] = donde + 1
            return g
        dice(a, cierra(r.choice((1, Q))), 0)
        dice(a, cierra(0), 32)
        dice(b, gb, 64)
        dice(a, cierra(0), 96)
    elif tipo == "llamado":
        c = r.choice(LLAMADOS)
        pregunta = c[:-1] + (7,)                    # y toma aire antes de responder
        for k in range(4):
            g = _camina(r, tipo, len(c))
            arriba = g[:-1] + [r.choice((Q, 1))]
            dice(pregunta, arriba, k * 32)
            abajo = [max(-1, x - Q) for x in g[:-1]] + [0 if k == 3 else r.choice((0, 1))]
            dice(c[:-1] + (4,), abajo, k * 32 + 18)
    else:                                            # semis: un compás que se repite, con la casa en los tiempos
        g, saltos, vuelta = 0, (1, 2, -1, -2, 1), []
        for i in range(PASOS):
            vuelta.append(0 if i % 4 == 0 and r.random() < 0.75 else g)
            g = max(0, min(7, g + r.choice(saltos)))
        for p in range(TOTAL):
            if p % 32 > 28:
                continue                             # respira cada dos compases
            res.append((p, 1, vuelta[p % 16] + (2 if p // 16 % 4 == 3 and p % 16 > 7 else 0)))
    # una sola voz
    res.sort()
    return tuple((p, min(largo, (res[i + 1][0] if i + 1 < len(res) else TOTAL) - p), g) for i, (p, largo, g) in enumerate(res) if p < TOTAL)


def notas(seed, op):
    """[(tick, largo en ticks, grado, fuerza, desliza)] con las notas de gracia, los trinos y los deslices puestos."""
    r = random.Random(f"flauta:{op['tipo']}:{seed}:adornos")
    base, res, semis = frase(str(seed), op["tipo"]), [], op["tipo"] == "semis"
    for i, (p, largo, g) in enumerate(base):
        # Los dados se tiran siempre, para que mover una perilla no cambie lo demás.
        gracia, trino, desliza, donde = r.random(), r.random(), r.random(), r.random()
        t, L = p * T, largo * T
        sigue = i + 1 < len(base) and base[i + 1][0] == p + largo and base[i + 1][2] != g
        fuerza = 108 if p % 8 == 0 else 98 if largo >= 4 else 90
        if semis:
            fuerza = 104 if p % 4 == 2 else 86
        liga = sigue and desliza < op["deslices"] * (0.45 if semis else 1)
        fin = L + 2 if liga else max(3, L - (2 if largo < 4 else 4))
        if largo >= 5 and trino < op["adornos"] * 0.7:
            # trino con la vecina en la segunda mitad; la nota vuelve antes de terminar
            a = L // 2 // 3 * 3
            n = max(2, min(6, (L * 7 // 8 - a) // 3 // 2 * 2))
            res.append((t, a, g, fuerza, False))
            for k in range(n):
                res.append((t + a + k * 3, 3, g + (k + 1) % 2, fuerza - 14, False))
            resto = a + n * 3
            res.append((t + resto, max(3, fin - resto), g, fuerza - 8, liga))
        elif not semis and largo >= 2 and gracia < op["adornos"] * 0.8:
            corta = 2 if largo < 4 else 3
            res.append((t, corta + 1, g + (1 if donde < 0.75 else -1), fuerza - 10, True))
            res.append((t + corta, fin - corta, g, fuerza, liga))
        else:
            res.append((t, fin, g, fuerza, liga))
    # Deslizar a la misma nota no se oye: ahí se ataca de nuevo.
    for i, (a, b) in enumerate(zip(res, res[1:])):
        if a[4] and a[2] == b[2]:
            res[i] = (a[0], max(1, b[0] - a[0] - 1), *a[2:4], False)
    return res


def _semis(g, escala):
    o, k = divmod(g, 7)
    return escala[k] + 12 * o


def patron(seed, op):
    pasos = [_silencio() for _ in range(TOTAL)]
    escala = HIJAZ if op["escala"] == "hijaz" else FRIGIO      # «tema»: escrita en frigio y llevada, grado por grado, a la del tema
    guia = "original" if op["escala"] == "hijaz" else "yantra"
    sube = op["parte"] if guia == "original" else 0
    for t, largo, g, v, desliza in notas(seed, op):
        g += sube
        x = pasos[t // T]
        nota = RAIZ + _semis(g, escala)
        if "psygoa" not in x:
            x.update(suena=True, acento=v >= 104, psygoa_raiz=RAIZ, psygoa_guia=guia, psygoa=[])
        x["psygoa"].append({"nota": nota, "ini": t % T, "dur": largo, "vel": v, "slide": desliza, "acento": v >= 104, "grado": _grado(nota, RAIZ, escala)})
    return pasos


def lista():
    return {"tipos": [[k, NOMBRES[k]] for k in TIPOS]}
