"""Baterías del Estudio: los fills y los papeles de cada sonido. Los beats los compone goa/web/baterista.js.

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

FILLS = {
    "bombo": "Redoble de bombo: el bombo calla y entra un redoble que crece",
    "bombo_corrido": "Bombo corrido: el bombo se corre a contratiempo y redobla al final",
    "caja": "Redoble de caja con bombo de remate",
    "corte": "Corte: calla todo y quedan solo los hats",
    "bombo_caja": "Bombo y caja alternados que crecen hasta el uno",
    "redoble": "Rise: redoble de caja y bombo que se acelera (corcheas, semis, fusas) y crece",
    "baterista": "Baterista: un ritmo en conjunto (bombo, caja, toms) que crece y vuelve con un crash en el uno",
    "mezcla": "Mezcla: tú eliges quién redobla (bombo, caja, toms); el bombo sigue en negras si no está en el redoble",
}


def _drum(papeles, papel):
    """La Drum (1-4) que tiene ese papel en la pista (de fábrica: bombo 1, caja 2, hat 3, capa 4)."""
    return (papeles.index(papel) + 1) if papel in papeles else PAPELES.index(papel) + 1


def _mapa(papeles, notas):
    """Papel → nota. Con `notas` (los slots de samples) solo valen los papeles que estén."""
    if notas:
        return {p: notas[list(papeles).index(p)] for p in PAPELES + ("tom",) if p in papeles}
    return {p: NOTAS[_drum(list(papeles), p)] for p in PAPELES}


# Roles de más para un kit con un sonido por nota (la MC-101): suman capas sobre las 4 Drums de la Circuit.
ROLES = PAPELES + ("shaker", "ride", "perc", "perc2", "tom")
NOMBRES_ROL = {"bombo": "Bombo", "caja": "Caja", "hat": "Hat", "capa": "Capa (abierto, perc)", "shaker": "Shaker",
               "ride": "Ride", "perc": "Percusión", "perc2": "Percusión 2"}


def fill(tipo, pasos, seed, papeles=PAPELES, notas=None, voces=("bombo", "caja")):
    """Un fill de `pasos` semicorcheas (4-32) que termina justo antes del uno siguiente."""
    rng = random.Random(f"fill:{tipo}:{seed}")
    D = _mapa(papeles, notas)
    notas = []

    def g(paso, papel, vel, medio=False, dur=3, sub=0):
        if papel in D:
            t = paso * PASO + (PASO // 2 if medio else 0) + sub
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
    if tipo == "baterista":
        # Frases de 4 pasos como las tocaría un baterista; la seed las elige y crecen hacia el uno.
        celdas = ["K.S.", "KSKS", "S.SS", "SSTT", "TTKK", "K.TT", "S.T.", "STST", "KK.S", "sSsS", "K.SK", "TsTs"]
        puede = {"K": "bombo" in voces, "S": "caja" in voces, "s": "caja" in voces, "T": "tom" in voces and "tom" in D}
        frase = [rng.choice(celdas) for _ in range(-(-pasos // 4))]
        for i in range(pasos):
            x = frase[i // 4][i % 4]
            if not puede.get(x, False):
                x = "S" if x == "T" and puede["S"] else "T" if x in "Ss" and puede["T"] else "."
            if i % 4 == 0 and "bombo" not in voces:
                g(i, "bombo", 104)                       # sin bombo en el fill, sigue en negras
            if not vivo(i) or x == ".":
                continue
            g(i, {"K": "bombo", "S": "caja", "s": "caja", "T": "tom"}[x], crece(i) - (40 if x == "s" else 0))
        rematar("caja" if puede["S"] else "bombo")
    elif tipo == "mezcla":
        # El redoble lo hacen las voces elegidas (sin toms en la Circuit: van en una fila «tom» del kit).
        quienes = [v for v in ("caja", "tom", "bombo") if v in voces and v in D] or ["bombo"]
        empieza = rng.choice((pasos // 2, pasos // 4, 0))
        dibujo = rng.choice(("alterna", "baja", "azar"))
        for i in range(pasos):
            if "bombo" not in quienes and i % 4 == 0:
                g(i, "bombo", 104)                       # el bombo sigue acompañando
            if i < empieza:
                if "bombo" in quienes and i % 4 == 0:
                    g(i, "bombo", 100)
                continue
            if not vivo(i):
                continue
            k = i - empieza
            if dibujo == "alterna":
                v = quienes[k % len(quienes)]
            elif dibujo == "baja":   # de la caja a los toms y al bombo, hacia el uno
                v = quienes[min(len(quienes) - 1, k * len(quienes) // max(1, pasos - empieza))]
            else:
                v = rng.choice(quienes)
            g(i, v, crece(i))
        rematar(quienes[-1])
    elif tipo == "bombo":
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
