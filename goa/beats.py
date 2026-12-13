"""Baterías del Estudio (beta, etapa 2): beats y fills psy para las 4 Drums de la Circuit.

Cada pista de batería tiene 4 carriles con un papel: bombo, caja, hat (cerrado o shaker) y
capa (hat abierto, ride, percusión). Un beat o un fill son notas de clip: [pulso, nota, fuerza,
duración] con la nota de la Drum en la Circuit (60/62/64/65, canal 10).

Lo que el usuario fue pidiendo para sus templates psy (ver ESTADO.md 0.146 y la memoria):
beat sólido con caja (no clap) salvo intros y descansos; hats y shakers estrictos con una capa
rítmica distinta encima (ride, euclidiano) sin salirse del psy; caja con ghost notes; fills
SOLO de bombo y caja (sin toms ni claps): el bombo se corre o calla y antes del uno un
redoble corto de bombos con variación de fuerza.
"""

import random

TPC = 96
PASO = 6
NOTAS = {1: 60, 2: 62, 3: 64, 4: 65}
PAPELES = ("bombo", "caja", "hat", "capa")

ESTILOS = {
    "psy": "Psy: bombo en negras, caja en 2 y 4, hats a contratiempo",
    "rolling": "Rolling: hats en semicorcheas con acentos, caja con ghost notes",
    "goa": "Goa: shaker corrido, hat abierto a contratiempo, caja firme",
    "intro_bombo": "Intro bombo: bombo suave y hats que van entrando, sin caja",
    "sin_bombo": "Sin bombo (break): hats y capa, sin bombo ni caja",
    "climax": "Clímax: todo, ride encima y ghost notes",
    "minimal": "Minimal: bombo, un hat y la capa euclidiana",
}
FILLS = {
    "bombo": "Redoble de bombo: el bombo calla y entra un redoble que crece",
    "bombo_corrido": "Bombo corrido: el bombo se corre a contratiempo y redobla al final",
    "caja": "Redoble de caja con bombo de remate",
    "corte": "Corte: calla todo y quedan solo los hats",
    "bombo_caja": "Bombo y caja alternados que crecen hasta el uno",
}


def _euclides(golpes, pasos, giro=0):
    res, b = [], -1
    for i in range(pasos):
        a = (i * golpes) // pasos
        res.append(a != b)
        b = a
    return res[-giro:] + res[:-giro] if giro else res


def _drum(papeles, papel):
    """La Drum (1-4) que tiene ese papel en la pista (de fábrica: bombo 1, caja 2, hat 3, capa 4)."""
    return (papeles.index(papel) + 1) if papel in papeles else PAPELES.index(papel) + 1


def beat(estilo, compases, seed, papeles=PAPELES, densidad=0.6, ghost=0.5):
    """Notas de un beat de `compases` compases (un compás que se repite con variaciones chicas)."""
    rng = random.Random(f"beat:{estilo}:{seed}")
    D = {p: NOTAS[_drum(list(papeles), p)] for p in PAPELES}
    notas = []

    def g(paso, papel, vel, dur=3):
        notas.append([paso * PASO, D[papel], max(1, min(127, int(vel))), dur])

    # Elecciones de la seed (fijas en todo el beat: no suena a random).
    hat_modo = rng.choice(("contra", "semis", "semis_acento", "contra_mas", "euclides"))
    capa_modo = rng.choice(("contra_abierto", "ride_332", "euclides5", "euclides7", "ride_negras", "nada"))
    capa_giro = rng.randrange(0, 4)
    acento_ciclo = rng.choice((3, 4, 6))
    ghosts = [p for p in (3, 7, 9, 11, 13, 15, 14, 6) if rng.random() < ghost * 0.5]
    caja_extra = rng.random() < 0.3   # una caja más al final del 2.º compás de cada 2
    for c in range(compases):
        base = c * 16
        ultimo_de_4 = (c % 4) == 3
        # Bombo
        if estilo not in ("sin_bombo",):
            for t in (0, 4, 8, 12):
                vel = 112 if t == 0 else 104
                if estilo == "intro_bombo":
                    vel = 88 + (c * 4)
                g(base + t, "bombo", vel)
        # Caja (no en intro ni sin bombo; en minimal solo en el 4)
        if estilo in ("psy", "rolling", "goa", "climax"):
            for t in (4, 12):
                g(base + t, "caja", 108)
            for t in ghosts:
                if t not in (4, 12) and rng.random() < 0.85:
                    g(base + t, "caja", 38 + rng.randrange(0, 18))
            if caja_extra and c % 2 == 1:
                g(base + 15, "caja", 70)
        elif estilo == "minimal" and c % 2 == 1:
            g(base + 12, "caja", 96)
        # Hats estrictos
        dens = densidad if estilo != "intro_bombo" else min(1.0, 0.2 + c * 0.15)
        for t in range(16):
            on = False
            vel = 80
            if hat_modo == "contra":
                on = t % 4 == 2
            elif hat_modo == "contra_mas":
                on = t % 4 == 2 or (t % 4 == 3 and dens > 0.5)
            elif hat_modo in ("semis", "semis_acento"):
                on = dens > 0.35 or t % 2 == 0
                vel = 96 if t % 4 == 2 else 62 if hat_modo == "semis" else (100 if t % acento_ciclo == 0 else 58)
            else:
                on = _euclides(9 if dens > 0.5 else 7, 16)[t]
                vel = 90 if t % 4 == 2 else 64
            if estilo == "minimal":
                on = t % 4 == 2
            if on and (estilo != "intro_bombo" or rng.random() < dens):
                g(base + t, "hat", vel, 2)
        # Capa (otro ritmo encima, sin salirse del beat)
        if estilo in ("climax", "goa", "rolling", "sin_bombo", "minimal") or (estilo == "psy" and capa_modo != "nada"):
            modo = capa_modo if estilo != "goa" else "contra_abierto"
            if estilo == "climax" and modo == "nada":
                modo = "ride_332"
            patron = {"contra_abierto": [t % 4 == 2 for t in range(16)],
                      "ride_332": [t in (0, 3, 6, 8, 11, 14) for t in range(16)],
                      "euclides5": _euclides(5, 16, capa_giro),
                      "euclides7": _euclides(7, 16, capa_giro),
                      "ride_negras": [t % 4 == 0 for t in range(16)],
                      "nada": [False] * 16}[modo]
            for t in range(16):
                if patron[t]:
                    g(base + t, "capa", 84 if t % 4 == 0 else 70, 6 if modo == "contra_abierto" else 3)
        # Cada 4 compases, un detalle chico en el último (no un fill: eso va aparte)
        if ultimo_de_4 and estilo in ("psy", "rolling", "goa", "climax") and rng.random() < 0.5:
            g(base + 14, "bombo", 70)
    return sorted(notas)


def fill(tipo, pasos, seed, papeles=PAPELES, compases=None):
    """Un fill de `pasos` semicorcheas (4-16) que termina justo antes del uno siguiente.
    Si `compases` es mayor, el fill va al final y antes suena un beat psy."""
    rng = random.Random(f"fill:{tipo}:{seed}")
    D = {p: NOTAS[_drum(list(papeles), p)] for p in PAPELES}
    notas = []
    largo_total = (compases or 0) * 16
    inicio = max(0, largo_total - pasos)
    if largo_total > pasos:
        notas = [n for n in beat("psy", compases, seed, papeles) if n[0] < inicio * PASO]

    def g(paso, papel, vel, medio=False, dur=3):
        notas.append([(inicio + paso) * PASO + (PASO // 2 if medio else 0), D[papel], max(1, min(127, int(vel))), dur])

    crece = lambda i: 70 + int(57 * i / max(1, pasos - 1))  # noqa: E731
    if tipo == "bombo":
        calla = rng.choice((pasos // 2, pasos // 4 * 3, pasos // 4))
        for i in range(pasos):
            if i < calla:
                if i % 4 == 0:
                    g(i, "bombo", 100)
                if i % 4 == 2:
                    g(i, "hat", 76, dur=2)
            else:
                g(i, "bombo", crece(i))
                if i >= pasos - 2 and rng.random() < 0.6:
                    g(i, "bombo", crece(i) - 10, medio=True)
    elif tipo == "bombo_corrido":
        for i in range(pasos):
            if i < pasos - 4:
                if i % 4 == 2:
                    g(i, "bombo", 96)
                if i % 4 == 0:
                    g(i, "hat", 70, dur=2)
            else:
                g(i, "bombo", crece(i))
    elif tipo == "caja":
        for i in range(pasos):
            g(i, "caja", crece(i) - (20 if i % 2 else 0))
            if i % 4 == 0:
                g(i, "bombo", 100)
        if rng.random() < 0.5:
            g(pasos - 1, "caja", 120, medio=True)
    elif tipo == "corte":
        for i in range(pasos):
            if i % 2 == 0:
                g(i, "hat", 70 + (i % 4 == 2) * 20, dur=2)
    else:   # bombo_caja
        for i in range(pasos):
            papel = "bombo" if i % 2 == 0 else "caja"
            if i >= pasos // 2 or i % 4 in (0, 3):
                g(i, papel, crece(i))
    return sorted(notas)
