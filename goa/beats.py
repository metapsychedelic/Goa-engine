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

from . import vocabulario_beats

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
    "breaks": "Breaks híbrido: el break en caja y hats (cortado y reordenado) sobre el bombo psy en negras",
    "medio_tiempo": "Medio tiempo: bombo en el 1 y antes del 3, caja en el 3 (intros, breakdowns)",
    "break": "Break puro: el break completo, sin bombo psy (intros, breakdowns)",
}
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
        return {p: notas[list(papeles).index(p)] for p in PAPELES + ("tom",) if p in papeles}
    return {p: NOTAS[_drum(list(papeles), p)] for p in PAPELES}


def _patron(texto):
    return [int(c) for c in texto]


# Roles de más para un kit con un sonido por nota (la MC-101): suman capas sobre las 4 Drums de la Circuit.
ROLES = PAPELES + ("shaker", "ride", "perc", "perc2", "tom")
NOMBRES_ROL = {"bombo": "Bombo", "caja": "Caja", "hat": "Hat", "capa": "Capa (abierto, perc)", "shaker": "Shaker",
               "ride": "Ride", "perc": "Percusión", "perc2": "Percusión 2"}

# Breaks escritos como ritmo (no samples): K bombo, S caja (s = ghost), H hat. 16 pasos.
BREAKS = {
    "amen":    ("K.K.......KK....", "....S..s.S..S..S", "H.H.H.H.H.H.H.H."),
    "funky":   ("K.....K...K.....", "....S..s.s.sS..s", "HHHHHHHHHHHHHHHH"),
    "think":   ("K..K......K.....", "....S..s....S.s.", "H.H.H.H.H.H.H.H."),
    "apache":  ("K.....K.K.K.....", "....S.......S...", "H.HHH.HHH.HHH.HH"),
    "two_step": ("K.........K.....", "....S.......S..s", "H.H.HHH.H.H.HHH."),
    "arrastrado": ("K......KK.K.....", "....S.s....sS...", "H.HH..H.H.HH..H."),
    "saltado": ("K..K..K...K..K..", "....S......sS.s.", "H..H..H.H..H..H."),
    "rodado":  ("K.....KK..K.....", "....S.sss.s.S.sS", "H.H.H.H.HHH.H.HH"),
    "seco":    ("K......K..K.....", "....S.......S...", "..H...H...H...H."),
    "doble":   ("KK......K.K.....", "....S..S.s..S..S", "HH.HHH.HHH.HHH.H"),
}
# Medio tiempo: dónde cae el bombo (la caja va en el 3). Minimal: la caja, por compás, [(paso, fuerza)].
MEDIOS = ((0, 10), (0, 6, 10), (0, 7, 10), (0, 3, 10), (0, 10, 11), (0, 6), (0, 3, 6), (0, 11, 14), (0, 2, 10), (0, 7, 14))
MINIMAS = (((), ((12, 96),)), (((4, 90),), ((12, 96),)), (((12, 92),),), ((), ((4, 88), (12, 96))), ((), (), (), ((12, 98), (15, 48))),
           ((), ((12, 94), (14, 46))), (((4, 92),), ()), ((), ((7, 50), (12, 96))))
CONDICIONES = ("siempre", "siempre", "1:2", "2:2", "1:4", "ultima")


def _cond(tipo, c, cada):
    """¿Suena en el compás `c`? (como las condiciones por paso de un secuenciador)."""
    return {"siempre": True, "1:2": c % 2 == 0, "2:2": c % 2 == 1, "1:4": c % 4 == 0,
            "ultima": c % cada == cada - 1}.get(tipo, True)


def _mapa_roles(papeles, notas):
    """Rol → nota. Con `notas` (filas del kit o slots), cada papel con su nota; si no, las Drums de la Circuit."""
    if notas:
        res = {}
        for p, n in zip(papeles, notas):
            if p in ROLES and p not in res:
                res[p] = n
        return res
    return {p: NOTAS[_drum(list(papeles), p)] for p in PAPELES}


# Voces con seed propia (candado y ← → por voz). El kit de la MC-101 usa las mismas seeds que la Circuit
# en el mismo beat: así sus capas acompañan ese beat.
VOCES = ("bombo", "caja", "hats", "capa", "shaker", "ride", "perc")
VOZ_DE = {"bombo": "bombo", "caja": "caja", "hat": "hats", "capa": "capa", "shaker": "shaker", "ride": "ride",
          "perc": "perc", "perc2": "perc", "tom": "perc"}
NOMBRES_VOZ = {"bombo": "Bombo", "caja": "Caja y ghosts", "hats": "Hats", "capa": "Capa", "shaker": "Shaker",
               "ride": "Ride", "perc": "Percusiones"}


def seeds_de(seed, seeds=None):
    """Una seed por voz: las de `seeds` (dict) y, las que falten, derivadas de `seed`."""
    seeds = seeds if isinstance(seeds, dict) else {}
    return {v: str(seeds.get(v) or f"{seed}") for v in VOCES}


def beat(estilo, compases, seed, papeles=PAPELES, densidad=0.6, ghost=0.5, notas=None, caja="firme",
         variacion=0.4, cada=4, swing=0.0, humano=0.3, solo_capas=False, seeds=None, energia=4, quiebre=""):
    """Notas de un beat de `compases` compases.

    Reglas (lo que pidió el usuario): en los estilos psy el bombo está SIEMPRE en las 4 negras; la
    variación solo suma golpes (pickup, doble, ghost) o desplaza uno 1-2 pasos, y lo que desplaza va al
    final de la frase (`cada` compases). Caja firme en 2 y 4 (no clap) con ghost notes que tienen
    condiciones (cada 2, cada 4, la última vuelta) para que no suene a loop. Hats estrictos con acentos,
    swing solo en las semicorcheas débiles (nunca corre el bombo) y fuerza humana. Una capa encima con
    otro ritmo. En un kit (MC-101), shaker, ride y percusiones (euclidianas, 3 contra 4 solo en ellas).
    Aparte, estilos que se salen del bombo parejo a propósito: medio tiempo, breaks híbridos (el break
    en caja y hats sobre el bombo psy) y break puro."""
    sd = seeds_de(seed, seeds)
    R = {v: random.Random(f"beat:{estilo}:{v}:{sd[v]}") for v in VOCES}
    D = _mapa_roles(papeles, notas)
    if solo_capas:
        D = {k: v for k, v in D.items() if k not in ("bombo", "caja", "hat")}
    # Capas por energía: 1 bombo · 2 + hats y shaker · 3 + caja y percusiones · 4 + capa (abierto) y ride.
    fuera = {1: ("hat", "shaker", "caja", "perc", "perc2", "capa", "ride"), 2: ("caja", "perc", "perc2", "capa", "ride"),
             3: ("capa", "ride")}.get(int(energia), ())
    D = {k: v for k, v in D.items() if k not in fuera}
    solo_ghosts = caja == "ghosts"
    cada = max(1, int(cada))
    res = []

    H = {v: random.Random(f"humano:{v}:{sd[v]}") for v in VOCES}   # la fuerza humana, también por voz

    def g(paso, papel, vel, dur=3, sub=0):
        if papel in D and paso >= 0:
            v = vel + (H[VOZ_DE[papel]].uniform(-1, 1) * 12 * humano if vel < 120 else 0)
            res.append([paso * PASO + sub, D[papel], max(1, min(127, int(round(v)))), dur])

    def sw(t):   # swing: las semicorcheas débiles se atrasan (hasta media semicorchea)
        return int(round(swing * (PASO // 2))) if t % 2 == 1 else 0

    def eucl(k, giro=0):
        return [2 if x else 0 for x in _euclides(k, 16, giro)]

    # --- Lo que elige la seed para todo el beat ---
    # Hats, capa, shaker y ride: una línea del vocabulario del estilo, con su respuesta (goa/vocabulario_beats.py).
    sincopa = vocabulario_beats.ESTILOS[estilo][0]

    def linea(voz, opciones=None):
        por = {}
        for p, v in vocabulario_beats.linea(opciones or vocabulario_beats.lista(estilo, voz), voz, R[VOZ_DE[voz]], densidad, sincopa, compases):
            por.setdefault(p // 16, []).append((p % 16, v))
        return por

    # Ghost notes de caja: dónde caen (lugares típicos) y cuándo suenan.
    lugares = (7, 9, 10, 14, 15, 3, 6, 11)
    pesos = (5, 4, 3, 4, 5, 2, 2, 3)
    n_ghost = int(round(ghost * 4 * (0.5 + R['caja'].random() / 2)))
    ghosts = []
    for _ in range(n_ghost):
        x = R['caja'].choices(lugares, pesos)[0]
        if x not in [gg[0] for gg in ghosts]:
            ghosts.append((x, R['caja'].choice(CONDICIONES), 30 + R['caja'].randrange(0, 22)))
    if solo_ghosts and len(ghosts) < 2:
        ghosts += [(x, "siempre", 40) for x in (7, 15) if x not in [gg[0] for gg in ghosts]]
    # Por compás: cada voz con su propio azar (cambiar una seed no mueve las demás).
    RB = random.Random(f"bombo-c:{sd['bombo']}")
    RC = random.Random(f"caja-c:{sd['caja']}")
    RH = random.Random(f"hats-c:{sd['hats']}")
    # Bombo: su «carácter» de variación (qué suma y qué desplaza).
    suma = R["bombo"].choice(("pickup", "doble", "ghost", "galope", "pickup"))
    desplaza = R["bombo"].choice(((12, 1), (12, 2), (8, 1), (12, -1), (4, 1)))
    var_caja = R["caja"].choice(("caja_doble", "ghost_final", "drag", "nada"))
    var_hat = R["hats"].choice(("hat_hueco", "abierto_final", "nada"))
    vel_hat = R["hats"].choice((78, 86, 94))
    # Kit: shaker, ride y percusiones.
    perc_k, perc_g = R["perc"].choice((3, 5, 7)), R["perc"].randrange(16)
    perc_cond = R["perc"].choice(("siempre", "siempre", "1:2"))
    perc2 = R["perc"].choice(("tres_contra_cuatro", "respuesta", "eucl", "ciclo", "ciclo"))
    ciclo = R["perc"].choice((5, 7))   # un loop de 5 o 7 pasos que se desfasa y vuelve a calzar
    brk = R["caja"].choice(list(BREAKS))     # se sortea siempre, para no mover el resto de la voz
    brk = BREAKS[quiebre if quiebre in BREAKS else brk]
    cortes = [R["caja"].sample(range(1, 4), 3) for _ in range(4)]   # reordenar las negras 2-4 del break
    # En un break, la mitad de las seeds llevan los hats del propio break (variados) y el resto, los del vocabulario.
    del_break = "".join("6" if x == "H" and t % 4 else "8" if x == "H" else "0" for t, x in enumerate(brk[2]))
    propio = estilo in ("breaks", "break") and R["hats"].random() < 0.5
    hats, capas = linea("hat", [del_break] if propio else None), linea("capa")
    shakers, rides = linea("shaker"), linea("ride")
    medio = RB.sample(MEDIOS, 2)             # medio tiempo: los bombos del compás impar y del par
    seca = RC.choice(MINIMAS)                # minimal: dónde cae su única caja

    def bombo_psy(c, base):
        fin_frase = c % cada == cada - 1
        golpes = [0, 4, 8, 12]
        if c > 0 and fin_frase and RB.random() < variacion:
            # Desplazar un golpe 1 o 2 pasos (sigue habiendo 4: nunca deja de acompañar).
            k, d = desplaza
            golpes = [x + d if x == k else x for x in golpes]
        for t in golpes:
            g(base + t, "bombo", 114 if t == 0 else 106)
        if c > 0 and c % 2 == 1 and RB.random() < variacion * (1.0 if fin_frase else 0.3):   # solo en compases pares
            if suma == "pickup":
                g(base + 15, "bombo", 74)
            elif suma == "doble":
                g(base + 14, "bombo", 70); g(base + 15, "bombo", 84)
            elif suma == "ghost":
                g(base + RB.choice((3, 7, 11)), "bombo", 52)
            elif suma == "galope" and fin_frase:
                g(base + 13, "bombo", 72); g(base + 14, "bombo", 82)

    for c in range(compases):
        base = c * 16
        fin_frase = c % cada == cada - 1
        # --- Bombo ---
        if estilo in ("psy", "rolling", "goa", "climax", "minimal", "breaks"):
            bombo_psy(c, base)
        elif estilo == "intro_bombo":
            for t in (0, 4, 8, 12):
                g(base + t, "bombo", 86 + min(30, c * 4))
        elif estilo == "medio_tiempo":
            for t in medio[c % 2]:
                g(base + t, "bombo", 112 if t == 0 else 96)
        elif estilo == "break":
            for t, x in enumerate(brk[0]):
                if x == "K":
                    g(base + t, "bombo", 110 if t == 0 else 98)
        # --- Caja ---
        if estilo in ("psy", "rolling", "goa", "climax"):
            if not solo_ghosts:
                for t in (4, 12):
                    g(base + t, "caja", 108)
            for t, cond, v in ghosts:
                if _cond(cond, c, cada):
                    g(base + t, "caja", v)
            if fin_frase and var_caja == "caja_doble":
                g(base + 14, "caja", 80); g(base + 15, "caja", 92)
            elif fin_frase and var_caja == "ghost_final":
                g(base + 13, "caja", 50)
            elif fin_frase and var_caja == "drag" and not solo_ghosts:
                g(base + 11, "caja", 40, sub=PASO // 2); g(base + 11, "caja", 46, sub=PASO * 3 // 4)
        elif estilo == "minimal" and not solo_ghosts:
            for t, v in seca[c % len(seca)]:
                g(base + t, "caja", v)
        elif estilo == "medio_tiempo":
            g(base + 8, "caja", 110)
            for t, cond, v in ghosts[:2]:
                if _cond(cond, c, cada):
                    g(base + t, "caja", v)
        elif estilo in ("breaks", "break"):
            orden = [0] + (cortes[c % 4] if c % cada == cada - 1 or RC.random() < 0.3 else [1, 2, 3])
            for nueva, vieja in enumerate(orden):
                for k in range(4):
                    x = brk[1][vieja * 4 + k]
                    if x == "S" and not solo_ghosts:
                        g(base + nueva * 4 + k, "caja", 106)
                    elif x == "s" and RC.random() < 0.4 + ghost * 0.6:
                        g(base + nueva * 4 + k, "caja", 44)
        # --- Hats ---
        for t, v in hats.get(c, ()):
            if fin_frase and var_hat == "hat_hueco" and t >= 12:
                continue
            if estilo == "intro_bombo" and RH.random() > min(1.0, 0.25 + c * 0.2):
                continue
            g(base + t, "hat", (26 + v * 9.5) * vel_hat / 94, 2, sw(t))
        # Ráfaga de fusas en los hats al final de cada 4 u 8 compases (sensación de velocidad).
        if fin_frase and (c + 1) % 4 == 0 and estilo not in ("intro_bombo", "sin_bombo") and RH.random() < 0.6:
            for k, t in enumerate(range(12, 16)):
                g(base + t, "hat", 60 + k * 12, 1, PASO // 2)
        # --- Capa (Drum 4 de la Circuit) ---
        if estilo not in ("intro_bombo",):
            golpes = [(14, 8)] if fin_frase and var_hat == "abierto_final" else capas.get(c, ())
            for t, v in golpes:
                g(base + t, "capa", 24 + v * 8.5, 4, sw(t))
        # --- Kit: shaker, ride, percusiones ---
        if estilo in ("intro_bombo",) and c < compases // 2:
            continue
        for t, v in shakers.get(c, ()):
            g(base + t, "shaker", 26 + v * 7, 2, sw(t))
        for t, v in rides.get(c, ()):
            g(base + t, "ride", 24 + v * 8, 4, sw(t))
        if _cond(perc_cond, c, cada):
            for t, v in enumerate(eucl(perc_k, perc_g)):
                if v and t % 4 != 0:   # nunca encima del bombo
                    g(base + t, "perc", 74 + (10 if t % 4 == 2 else 0), 3, sw(t))
        if perc2 == "tres_contra_cuatro":
            for t in range(16):
                if (base + t) % 3 == 0 and t % 4 != 0:   # 3 contra 4 corrido a lo largo de los compases
                    g(base + t, "perc2", 66, 3)
        elif perc2 == "respuesta" and (c % 2 == 1 or fin_frase):
            for t in (10, 11, 14):
                g(base + t, "perc2", 76, 3)
        elif perc2 == "ciclo":
            for t in range(16):
                if (base + t) % ciclo == 0 and t % 4 != 0:   # nunca encima del bombo
                    g(base + t, "perc2", 68 + (10 if (base + t) % (ciclo * 2) == 0 else 0), 3)
        elif perc2 == "eucl" and c % 2 == 0:
            for t, v in enumerate(eucl(3, (perc_g + 5) % 16)):
                if v and t % 4 != 0:
                    g(base + t, "perc2", 70, 3)
    return sorted(res)


def distancia(a, b):
    """Cuánto cambia el ritmo entre dos beats, de 0 (los mismos pasos) a 1: media por sonido, sin contar el bombo."""
    pasos = [{} for _ in range(2)]
    for k, notas in enumerate((a, b)):
        for t, n, *_r in notas:
            if n not in (NOTAS[1], 36):
                pasos[k].setdefault(n, set()).add(t // PASO)
    voces = set(pasos[0]) | set(pasos[1])
    return sum(1 - len(pasos[0].get(n, set()) & pasos[1].get(n, set())) / len(pasos[0].get(n, set()) | pasos[1].get(n, set()))
               for n in voces) / len(voces) if voces else 0


def variadas(opciones, cuantas, notas_de):
    """De muchas opciones, las `cuantas` que más se diferencian entre sí (la primera queda)."""
    elegidas, resto = list(opciones[:1]), list(opciones[1:])
    while resto and len(elegidas) < cuantas:
        mejor = max(resto, key=lambda x: min(distancia(notas_de(x), notas_de(y)) for y in elegidas))
        elegidas.append(mejor)
        resto.remove(mejor)
    return elegidas


def entrelazar(notas, papeles, filas, principales, papeles_p, notas_p, estilo, compases, sd, densidad):
    """El beat de la segunda máquina con su propio hat y su propio abierto: en los huecos de la principal, no doblados."""
    suyo, otro = _mapa_roles(papeles, filas), _mapa_roles(papeles_p, notas_p)
    for papel in ("hat", "capa"):
        if papel not in suyo or papel not in otro:
            continue
        pasos = {n[0] // PASO for n in principales if n[1] == otro[papel]}
        if not any(n[1] == suyo[papel] for n in notas):
            continue
        r = random.Random(f"segunda:{estilo}:{papel}:{sd[VOZ_DE[papel]]}")
        linea = vocabulario_beats.segunda(papel, pasos, r, densidad, vocabulario_beats.ESTILOS[estilo][0], compases)
        if linea:
            notas = [n for n in notas if n[1] != suyo[papel]] + [[p * PASO, suyo[papel], 22 + v * 7, 3] for p, v in linea]
    return sorted(notas)


def fill(tipo, pasos, seed, papeles=PAPELES, compases=None, notas=None, voces=("bombo", "caja")):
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
