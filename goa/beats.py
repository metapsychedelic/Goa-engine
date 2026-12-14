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
    "redoble": "Rise: redoble de caja y bombo que se acelera (corcheas, semis, fusas) y crece",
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


def _mapa(papeles, notas):
    """Papel → nota. Con `notas` (los slots de samples) solo valen los papeles que estén."""
    if notas:
        return {p: notas[list(papeles).index(p)] for p in PAPELES if p in papeles}
    return {p: NOTAS[_drum(list(papeles), p)] for p in PAPELES}


# Patrones de hats y de la capa de encima (16 pasos; 1 = golpe, 2 = acento). La seed elige uno de cada
# lista y una variación cada 2 o 4 compases: así dos seeds suenan distinto sin salirse del psy.
HATS = {
    "contra": "0020002000200020",
    "contra_doble": "0021002100210021",
    "semis_acento4": "1121112111211121",
    "semis_huecos": "0121012101210121",
    "galope": "0211021102110211",
    "semis_3": "2112112112112112",
    "semis_5": "2111121111211112",
    "casi_todo": "1121112111211120",
    "contra_y_16": "0020002000200121",
}
CAPAS = {
    "abierto_contra": "0020002000200020",
    "ride_332": "2002002020020020",
    "ride_negras": "2000200020002000",
    "perc_7_15": "0000000200000002",
    "cowbell": "0002001000020010",
    "shaker_3": "1001001001001001",
    "perc_respuesta": "0000002000000120",
    "nada": "0000000000000000",
}


def _patron(texto):
    return [int(c) for c in texto]


def beat(estilo, compases, seed, papeles=PAPELES, densidad=0.6, ghost=0.5, notas=None, caja="firme"):
    """Notas de un beat de `compases` compases. Bombo en negras siempre (salvo break e intro que lo
    van metiendo), caja firme en 2 y 4 (o solo en el 4), hats estrictos y una capa con otro ritmo
    encima; la seed elige cada parte y una variación cada 2 o 4 compases."""
    rng = random.Random(f"beat:{estilo}:{seed}")
    D = _mapa(papeles, notas)
    # caja="ghosts": la caja firme la lleva otra máquina (el Looper); acá van solo ghosts y remates.
    solo_ghosts = caja == "ghosts"
    notas = []

    def g(paso, papel, vel, dur=3):
        if papel in D:
            notas.append([paso * PASO, D[papel], max(1, min(127, int(vel))), dur])

    def eucl(k, giro=0):
        return [2 if x else 0 for x in _euclides(k, 16, giro)]

    # Elecciones de la seed (fijas en todo el beat).
    hats = list(HATS.values()) + ["E7", "E9", "E11"]
    hat = rng.choice(hats)
    hat = eucl(int(hat[1:]), rng.randrange(4)) if hat.startswith("E") else _patron(hat)
    if densidad < 0.4:
        hat = [v if i % 4 == 2 else 0 for i, v in enumerate(hat)]          # pocos: solo los contratiempos
    elif densidad > 0.8:
        hat = [v or (1 if i % 2 else 0) for i, v in enumerate(hat)]        # muchos: rellena corcheas
    capas = list(CAPAS.values()) + ["E5", "E7"]
    capa = rng.choice(capas)
    capa = eucl(int(capa[1:]), rng.randrange(4)) if capa.startswith("E") else _patron(capa)
    caja_modo = rng.choice(("2y4", "2y4", "2y4", "solo4"))
    ghosts = sorted(rng.sample((3, 6, 7, 9, 10, 11, 14, 15), k=int(round(ghost * 3 * rng.random()))))
    if solo_ghosts and len(ghosts) < 2:
        ghosts = sorted(rng.sample((3, 6, 7, 9, 10, 11, 14, 15), k=2 + int(round(ghost * 2))))
    cada = rng.choice((2, 4))
    variacion = rng.choice(("bombo_pickup", "hat_hueco", "caja_doble", "capa_cambia", "ghost_final"))
    vel_hat = rng.choice((78, 86, 94))
    for c in range(compases):
        base = c * 16
        ultimo = (c % cada) == cada - 1
        # Bombo: negras firmes
        if estilo != "sin_bombo":
            for t in (0, 4, 8, 12):
                vel = (114 if t == 0 else 106) if estilo != "intro_bombo" else 86 + min(30, c * 4)
                g(base + t, "bombo", vel)
            if ultimo and variacion == "bombo_pickup" and estilo not in ("intro_bombo", "minimal"):
                g(base + 15, "bombo", 72)
        # Caja
        if estilo in ("psy", "rolling", "goa", "climax") or (solo_ghosts and estilo not in ("intro_bombo", "sin_bombo")):
            for t in ((4, 12) if caja_modo == "2y4" or estilo == "climax" else (12,)) if not solo_ghosts else ():
                g(base + t, "caja", 108)
            for t in ghosts:
                g(base + t, "caja", 34 + rng.randrange(0, 16))
            if ultimo and variacion == "caja_doble":
                g(base + 14, "caja", 80)
                g(base + 15, "caja", 92)
            if ultimo and variacion == "ghost_final":
                g(base + 13, "caja", 50)
        elif estilo == "minimal" and c % 2 == 1 and not solo_ghosts:
            g(base + 12, "caja", 96)
        # Hats
        patron = hat if estilo not in ("minimal",) else _patron(HATS["contra"])
        for t, v in enumerate(patron):
            if not v:
                continue
            if ultimo and variacion == "hat_hueco" and t >= 12:
                continue
            if estilo == "intro_bombo" and rng.random() > min(1.0, 0.25 + c * 0.2):
                continue
            g(base + t, "hat", vel_hat + (24 if v == 2 else 0) - (0 if t % 2 == 0 else 8), 2)
        # Capa
        if estilo != "intro_bombo":
            cp = capa
            if ultimo and variacion == "capa_cambia":
                cp = _patron(CAPAS["perc_respuesta"])
            if estilo == "goa" and not any(cp):
                cp = _patron(CAPAS["abierto_contra"])
            if estilo == "climax" and not any(cp):
                cp = _patron(CAPAS["ride_332"])
            for t, v in enumerate(cp):
                if v:
                    g(base + t, "capa", 72 + (18 if v == 2 else 0), 6 if cp == _patron(CAPAS["abierto_contra"]) else 3)
    return sorted(notas)


def fill(tipo, pasos, seed, papeles=PAPELES, compases=None, notas=None):
    """Un fill de `pasos` semicorcheas (4-32) que termina justo antes del uno siguiente.
    Si `compases` es mayor, el fill va al final y antes suena un beat psy."""
    rng = random.Random(f"fill:{tipo}:{seed}")
    D = _mapa(papeles, notas)
    mapa_notas = notas
    notas = []
    largo_total = (compases or 0) * 16
    inicio = max(0, largo_total - pasos)
    if largo_total > pasos:
        notas = [n for n in beat("psy", compases, seed, papeles, notas=mapa_notas) if n[0] < inicio * PASO]

    def g(paso, papel, vel, medio=False, dur=3, sub=0):
        if papel in D:
            t = (inicio + paso) * PASO + (PASO // 2 if medio else 0) + sub
            notas.append([t, D[papel], max(1, min(127, int(vel))), dur])

    # Lo que decide la seed (antes casi todos los fills salían iguales con cualquier seed): cómo crece la
    # fuerza, dónde van los acentos, si respira antes del uno, cómo remata y el «dibujo» de cada tipo.
    curva = rng.choice(("lineal", "explota", "escalones", "plano_fuerte"))
    piso = rng.choice((45, 60, 72))
    acentos = rng.choice(("ninguno", "negras", "332", "azar"))
    respira = rng.random() < 0.3 and pasos >= 8          # un hueco justo antes del último golpe
    remate = rng.choice(("fuerte", "flam", "triple", "corte"))

    def crece(i):
        x = i / max(1, pasos - 1)
        if curva == "explota":
            x = x ** 2.2
        elif curva == "escalones":
            x = int(x * 4) / 3
        elif curva == "plano_fuerte":
            x = 0.7 + 0.3 * x
        v = piso + int((127 - piso) * min(1.0, x))
        if acentos == "negras" and i % 4 == 0 or acentos == "332" and i % 8 in (0, 3, 6) or acentos == "azar" and rng.random() < 0.25:
            v += 14
        return min(127, v)

    def rematar(papel):
        if remate == "flam":
            g(pasos - 1, papel, 124, medio=True)
        elif remate == "triple":
            g(pasos - 1, papel, 118, sub=PASO // 3)
            g(pasos - 1, papel, 124, sub=2 * PASO // 3)
        elif remate == "fuerte":
            g(pasos - 1, papel, 127)

    vivo = (lambda i: not (respira and i == pasos - 2)) if remate != "corte" else (lambda i: i < pasos - 1)
    if tipo == "bombo":
        calla = rng.choice((pasos // 2, pasos // 4 * 3, pasos // 4))
        dibujo = rng.choice(("semis", "corcheas_semis", "tresillo", "galope"))
        for i in range(pasos):
            if i < calla:
                if i % 4 == 0:
                    g(i, "bombo", 100)
                if i % 4 == 2 and dibujo != "galope":
                    g(i, "hat", 76, dur=2)
            elif vivo(i):
                k = i - calla
                if dibujo == "semis" or (dibujo == "corcheas_semis" and (i >= (calla + pasos) // 2 or k % 2 == 0)) \
                        or (dibujo == "tresillo" and (k % 3 != 2 or i >= pasos - 3)) or (dibujo == "galope" and k % 4 != 1):
                    g(i, "bombo", crece(i))
        rematar("bombo")
    elif tipo == "bombo_corrido":
        corre = rng.choice((2, 3, 1))
        largo_redoble = rng.choice((2, 4, 6))
        for i in range(pasos):
            if i < pasos - largo_redoble:
                if i % 4 == corre:
                    g(i, "bombo", 96)
                if i % 4 == 0 and rng.random() < 0.85:
                    g(i, "hat", 70, dur=2)
            elif vivo(i):
                g(i, "bombo", crece(i))
        rematar("bombo")
    elif tipo == "caja":
        dibujo = rng.choice(("semis", "corcheas_semis", "332", "ghost_crece"))
        bombo = rng.choice(("negras", "final", "nada"))
        for i in range(pasos):
            if not vivo(i):
                continue
            if dibujo == "semis" or (dibujo == "corcheas_semis" and (i >= pasos // 2 or i % 2 == 0)) or (dibujo == "332" and i % 8 in (0, 3, 6, 7)) \
                    or dibujo == "ghost_crece":
                g(i, "caja", (crece(i) - (20 if i % 2 else 0)) if dibujo != "ghost_crece" else (35 + int(80 * i / max(1, pasos - 1))))
            if bombo == "negras" and i % 4 == 0 or bombo == "final" and i >= pasos - 4 and i % 2 == 0:
                g(i, "bombo", 100)
        rematar("caja")
    elif tipo == "corte":
        dibujo = rng.choice(("corcheas", "contras", "semis_baja", "abierto"))
        for i in range(pasos):
            if dibujo == "corcheas" and i % 2 == 0 or dibujo == "contras" and i % 4 == 2:
                g(i, "hat", 70 + (i % 4 == 2) * 20, dur=2)
            elif dibujo == "semis_baja":
                g(i, "hat", max(30, 100 - int(70 * i / max(1, pasos - 1))), dur=2)
            elif dibujo == "abierto" and i % 4 == 2:
                g(i, "capa", 90, dur=6)
        if rng.random() < 0.4:
            g(pasos - 1, "caja", 110)
    elif tipo == "redoble":
        # Se acelera: corcheas, semis y fusas; la seed elige dónde cambia cada velocidad y cómo crece.
        u1, u2 = rng.choice(((0.5, 0.75), (0.33, 0.66), (0.25, 0.75), (0.5, 0.875), (0.0, 0.5)))
        con_bombo = rng.choice(("negras", "segunda_mitad", "nada", "cada_golpe_final"))
        for i in range(pasos):
            frac = i / max(1, pasos)
            vel = crece(i)
            if not vivo(i):
                continue
            if frac < u1:
                if i % 2 == 0:
                    g(i, "caja", vel)
            elif frac < u2:
                g(i, "caja", vel)
            else:
                g(i, "caja", vel)
                g(i, "caja", vel - 6, sub=PASO // 2)
            if (con_bombo == "negras" and i % 4 == 0 or con_bombo == "segunda_mitad" and frac >= 0.5 and i % 2 == 0
                    or con_bombo == "cada_golpe_final" and i >= pasos - 4):
                g(i, "bombo", 70 + int(50 * frac))
        rematar("caja")
    else:   # bombo_caja
        orden = rng.choice((("bombo", "caja"), ("bombo", "bombo", "caja"), ("caja", "caja", "bombo"), ("bombo", "caja", "caja")))
        desde = rng.choice((pasos // 2, pasos // 4, 0))
        for i in range(pasos):
            papel = orden[i % len(orden)]
            if vivo(i) and (i >= desde or i % 4 in (0, 3)):
                g(i, papel, crece(i))
        rematar("caja" if rng.random() < 0.5 else "bombo")
    return sorted(notas)
