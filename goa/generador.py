"""Generación de patrones Goa.

Combina tres técnicas probadas:
- Ritmo: plantillas de estilo y el algoritmo euclidiano (Toussaint).
- Notas: cadena de Markov sobre grados de la escala, con pesos que
  imitan las líneas Goa (la raíz como pedal, saltos a ♭2, 5, ♭7, octava).
- Evolución al estilo Turing Machine: cada cierto número de compases,
  cada paso tiene una probabilidad de cambiar de nota.

Todo sale de un random.Random con la seed, así la misma seed da
siempre el mismo patrón y la misma evolución.
"""

import json
import math
import random
from functools import lru_cache

from .azar import azar as azar_fijo

# Grados de la escala relativos a la raíz: 0 raíz, 1 segunda (♭2 en frigio),
# 2 tercera, 3 cuarta, 4 quinta, 6 séptima, 7 octava, -1 séptima abajo.
TRANSICIONES = {
    0: {0: 3.0, 1: 3.0, 4: 2.0, 6: 1.5, 7: 1.5, 2: 1.0, -1: 1.0},
    1: {0: 6.0, 1: 1.0, 2: 1.0, -1: 1.0},
    2: {0: 3.0, 1: 2.0, 3: 1.0, 4: 2.0},
    3: {4: 3.0, 2: 2.0, 0: 2.0},
    4: {0: 4.0, 3: 1.0, 6: 1.0, 7: 1.0, 4: 1.0},
    6: {7: 3.0, 4: 2.0, 0: 3.0},
    7: {0: 4.0, 6: 2.0, 4: 2.0, 7: 1.0},
    -1: {0: 6.0, 1: 1.0},
}

# Melodía de estilo 303: movimientos cortos, mucho ♭2 y ♭3, saltos a quinta, séptima y octava.
TRANSICIONES_ACIDO = {
    0: {0: 1.5, 1: 2.5, 2: 2.0, 4: 2.0, 6: 1.2, 7: 1.5},
    1: {0: 4.0, 2: 1.0, 1: 1.0},
    2: {0: 2.0, 1: 1.5, 3: 1.0, 4: 1.5},
    3: {2: 2.0, 4: 2.0, 0: 1.0},
    4: {0: 2.0, 3: 1.0, 6: 1.5, 7: 1.0, 4: 1.0},
    6: {7: 2.0, 4: 1.5, 0: 2.0},
    7: {6: 2.0, 0: 3.0, 4: 1.0},
}

ESTILOS = ("rolling", "galope", "arpegio3", "acido", "psy_chill", "euclidiano", "largas", "ambient", "clasico",
           "psytrance", "roll", "marbles", "biblioteca", "psygoa", "goapsy", "acidotd3", "flauta")

# Estilos que muestra cada género (el primero es el que pone al elegir el género).
ESTILOS_POR_GENERO = {
    "goa": ("rolling", "galope", "arpegio3", "acido", "clasico", "psytrance"),
    "psytrance": ("psytrance", "rolling", "galope", "acido"),
    "psy_chill": ("psy_chill", "galope", "arpegio3"),
    "chillgressive": ("rolling", "euclidiano", "acido"),
    "chillout": ("largas", "euclidiano", "arpegio3"),
    "zenon": ("clasico", "psytrance", "euclidiano"),
    "ambient": ("ambient", "largas", "arpegio3"),
    "fullon": ("psytrance", "rolling", "acido", "arpegio3"),
    "uk_psy": ("clasico", "psytrance", "acido", "rolling"),
}

# Notas para los estilos lentos: casi siempre raíz y quinta, algo de octava y color.
PESOS_LARGAS = {0: 4.0, 4: 3.0, 7: 1.5, 2: 1.0, 6: 0.7}
PESOS_AMBIENT = {0: 3.0, 4: 2.5, 7: 2.0, 1: 1.0, 2: 1.0, 6: 1.0}
POSICIONES = ("onbeat", "offbeat", "todos", "desplazado")
RELACIONES = {"unisono": 0, "tercera": 2, "quinta": 4, "octava": 7}


def euclidiano(golpes, pasos, rotacion=0):
    """Reparte `golpes` lo más parejo posible en `pasos`."""
    if pasos <= 0:
        return []
    golpes = max(0, min(golpes, pasos))
    patron = [((i * golpes) % pasos) < golpes for i in range(pasos)]
    rotacion %= pasos
    return patron[-rotacion:] + patron[:-rotacion] if rotacion else patron


def _elegir(rng, pesos):
    total = sum(pesos.values())
    r = rng.random() * total
    acumulado = 0.0
    for estado, peso in pesos.items():
        acumulado += peso
        if r < acumulado:
            return estado
    return next(iter(pesos))


# Carácter de la melodía (opcional; "" = el de siempre). Idea tomada de PsyMelody (EDEN, AGPLv3):
# cada subgénero mueve la melodía con otros intervalos y se apoya más o menos en el acorde.
# Reescrito sobre los grados de este motor (no copia sus tablas): multiplica los pesos de
# TRANSICIONES según el tamaño del movimiento y si el grado de llegada es del acorde.
CARACTERES = ("", "goa", "fullon", "dark", "progresivo")
GRADOS_ACORDE = (0, 2, 4, 7)
PESOS_CARACTER = {
    # (mismo grado, paso de 1, salto de 2-3, salto de 4 o más, ♭2 y -1, llegar al acorde)
    "goa": (1.0, 1.5, 1.0, 0.9, 1.6, 1.3),        # frigio: mucho ♭2 y vuelta a la raíz
    "fullon": (1.6, 0.8, 1.1, 1.8, 0.5, 1.5),     # repite y salta a 5.ª y octava: ganchos
    "dark": (0.8, 1.4, 1.0, 0.6, 2.4, 0.8),       # cromático y frigio, poco apoyo en el acorde
    "progresivo": (2.5, 1.6, 0.6, 0.35, 1.0, 1.2),  # casi por grado y muy repetitivo
}


def _pesos_caracter(anterior, caracter):
    base = TRANSICIONES.get(anterior, TRANSICIONES[0])
    k = PESOS_CARACTER.get(caracter)
    if not k:
        return base
    mismo, paso, medio, salto, frigio, acorde = k
    pesos = {}
    for g, w in base.items():
        d = abs(g - anterior)
        w *= mismo if d == 0 else paso if d == 1 else medio if d <= 3 else salto
        if g in (1, -1):
            w *= frigio
        if g in GRADOS_ACORDE:
            w *= acorde
        pesos[g] = w
    return pesos


def _con_inercia(pesos, anterior, previo, inercia):
    """Inercia melódica (Narmour, implicación-realización): después de un salto grande
    (3 grados o más) la melodía tiende a volver en dirección contraria y por paso; después
    de un paso chico tiende a seguir para el mismo lado."""
    salto = anterior - previo
    nuevos = {}
    for g, w in pesos.items():
        d = g - anterior
        if abs(salto) >= 3:
            if d and (d > 0) != (salto > 0):
                w *= 1 + 2.0 * inercia * (1.5 if abs(d) <= 2 else 1.0)
            elif d and (d > 0) == (salto > 0):
                w *= 1 - 0.7 * inercia
        elif salto and d and (d > 0) == (salto > 0) and abs(d) <= 2:
            w *= 1 + inercia
        nuevos[g] = w
    return nuevos


def _siguiente_grado(rng, anterior, pedal, caracter="", previo=None, inercia=0.0):
    if rng.random() < pedal:
        return 0
    if not caracter and not (inercia and previo is not None):
        return _elegir(rng, TRANSICIONES.get(anterior, TRANSICIONES[0]))
    pesos = _pesos_caracter(anterior, caracter)
    if inercia and previo is not None:
        pesos = _con_inercia(pesos, anterior, previo, inercia)
    return _elegir(rng, pesos)


# Células rítmicas de un tiempo (4 semicorcheas) para líneas ácidas, con su peso.
# Sin las células más sincopadas (x..x, .x.x, .xx.): corren la línea respecto al bombo.
CELULAS_ACIDO = {
    "x.xx": 3.0, "xx.x": 3.0, "xxx.": 2.5, ".xxx": 1.5, "x.x.": 2.0, "x...": 1.5, "xx..": 1.5, "xxxx": 0.7,
}

# Final del motivo (el tiempo "C"): más chance de dejar espacio o una nota larga.
CELULAS_FINAL = dict(CELULAS_ACIDO, **{"x...": 3.0, "xx..": 2.0, "....": 1.5})


# Ácido estricto (opcional; reglas del género medidas por Phosphene, reescritas): casi todas
# las semicorcheas suenan (13-14 de 16; los silencios en los bombos de los tiempos 2 y 4 y a
# veces al final del motivo), 3 a 5 notas distintas alrededor de 1, 5, ♭3 y ♭7, ninguna nota
# tres veces seguidas en la misma octava (la octava cuenta como cambio), acentos solo en la
# «e» y la «a» y más slides.
GRADOS_ACIDO_ESTRICTO = (0, 4, 2, 6, 1)   # 1, 5, ♭3, ♭7 y la ♭2 de color, en ese orden


def _acido_estricto(compas, rng):
    """Ajusta un compás de _acido a las reglas del ácido estricto (en el lugar)."""
    silencios = {4, 12} | ({rng.choice((7, 15))} if rng.random() < 0.5 else set())
    cuantas = rng.choice((3, 4, 4, 5))
    pool = GRADOS_ACIDO_ESTRICTO[:cuantas]
    orden = {g: i for i, g in enumerate(GRADOS_ACIDO_ESTRICTO)}

    def al_pool(g):
        if g in pool:
            return g
        return min(pool, key=lambda x: (abs(x - g), orden[x]))

    for i, p in enumerate(compas):
        p["suena"] = i not in silencios
        if p["grado"] == 7:   # la octava: raíz una octava arriba
            p["grado"], p["octava"] = 0, min(1, p["octava"] + 1)
        p["grado"] = al_pool(p["grado"] % 7 if p["grado"] >= 0 else 6)
        p["pref_acento"] = 2.0 if i % 2 == 1 else 0.0
        p["pref_slide"] = p["pref_slide"] * 1.6
    # Menos de 3 notas: algunas semicorcheas débiles toman las del grupo que faltan (en el
    # motivo y en su repetición, para que se repita igual), sin borrar la única de otra nota.
    debiles = [i for i in range(1, 8, 2) if compas[i]["suena"]]
    rng.shuffle(debiles)
    for g in pool:
        usadas = [p["grado"] for p in compas if p["suena"]]
        if len(set(usadas)) >= 3:
            break
        if g in usadas:
            continue
        for i in debiles:
            lugares = (i, i + 8) if i + 8 < 12 else (i,)
            if usadas.count(compas[i]["grado"]) > len(lugares):
                for j in lugares:
                    compas[j]["grado"] = g
                debiles.remove(i)
                break
    sonando = [p for p in compas if p["suena"]]
    for a, b, c in zip(sonando, sonando[1:], sonando[2:]):
        if a["grado"] == b["grado"] == c["grado"] and a["octava"] == b["octava"] == c["octava"]:
            c["octava"] = 1 if c["octava"] <= 0 else 0   # la tercera salta de octava
    for i, p in enumerate(compas):
        if i in silencios and p.get("fuente", i) != i:
            p["fuente"] = i   # el silencio no copia la articulación de otro paso
    return compas


def _acido(rng, largo, pedal, estricto=False):
    """Línea estilo 303 con estructura musical.

    Un compás se arma como A B A C: un motivo de dos tiempos que se repite
    y cambia su final, como pregunta y respuesta. Los acentos caen sobre todo
    en las semicorcheas débiles, los slides unen notas seguidas y los saltos
    de octava acompañan a los acentos, como en las líneas clásicas de 303.
    """
    celulas = list(CELULAS_ACIDO)
    a = _elegir(rng, CELULAS_ACIDO)
    b = _elegir(rng, CELULAS_ACIDO)
    c = _elegir(rng, {k: v for k, v in CELULAS_FINAL.items() if k != b} or CELULAS_FINAL)
    ritmo = [ch == "x" for ch in a + b + a + c]

    def melodia(n, anterior, primero_raiz):
        grados = []
        for i in range(n):
            if i == 0 and primero_raiz:
                g = 0
            elif rng.random() < pedal * 0.25:
                g = 0
            else:
                g = _elegir(rng, TRANSICIONES_ACIDO.get(anterior, TRANSICIONES_ACIDO[0]))
            grados.append(g)
            anterior = g
        return grados

    motivo = melodia(8, 0, True)
    respuesta = melodia(4, motivo[3], False)
    grados = motivo + motivo[:4] + respuesta

    # Los acentos y slides no quedan fijos: cada paso dice cuánto le calzan
    # (pesos) y la cantidad la regula el usuario. "fuente" hace que la parte
    # repetida del motivo use los mismos valores al azar, así se repiten igual.
    fuente = list(range(8)) + list(range(4)) + list(range(12, 16))
    compas = []
    for i in range(16):
        siguiente = ritmo[(i + 1) % 16]
        cambia = grados[(i + 1) % 16] != grados[i]
        r = rng.random()
        compas.append({
            "suena": ritmo[i], "grado": grados[i], "acento": False, "slide": False,
            "octava": 1 if r < 0.06 else (-1 if r < 0.09 else 0),
            # Algunas notas muy cortas (staccato) para contrastar con las largas.
            "gate_mult": 0.45 if rng.random() < 0.3 else 1.0,
            "fuente": fuente[i],
            "pref_acento": 1.6 if i % 2 == 1 else 0.6,  # mejor en las semicorcheas débiles
            # Slides solo hacia el contratiempo o la última semicorchea del tiempo:
            # nunca hacia el golpe del bombo ni saliendo de él, y nunca hacia un silencio.
            "pref_slide": ((1.5 if cambia else 0.5) if siguiente and i % 4 in (1, 2) else 0.0),
        })
    for i in range(12):  # la repetición del motivo copia también sus saltos de octava y articulación
        if fuente[i] != i:
            compas[i]["octava"] = compas[fuente[i]]["octava"]
            compas[i]["gate_mult"] = compas[fuente[i]]["gate_mult"]
    if estricto:
        _acido_estricto(compas, random.Random(f"acido-estricto:{rng.random()}"))
    return [dict(compas[i % 16]) for i in range(largo)]


# --- Goa clásico -------------------------------------------------------------------------
# Sacado de secuencias Goa de los 90 (análisis de MIDIs de referencia, 0.53): grilla
# de semicorcheas sin swing, la raíz manda (40-85 % de las notas) saltando entre dos
# octavas, adornos breves que vuelven (♭2 sobre todo, ♭7, 4.ª, 5.ª), frases de 2 o 4
# compases (A B o A B A C) donde la variación cae en la segunda mitad del último compás.
# Tres figuras:
#   pedal   · rodante: las 16 semicorcheas, raíz en dos octavas y adornos que se repiten.
#   ciclo   · motivo de 3, 5, 6 o 7 notas en varias octavas que corre sobre los 16
#             pasos (el acento se va corriendo) y vuelve a empezar con la frase.
#   acordes · arpegio por tiempo (raíz, octava, tercera o segunda arriba) que sigue el
#             acorde que suena (pads o armonía guiada).

FIGURAS = ("pedal", "ciclo", "acordes")
# Psytrance (análisis del pack Zenhiser Analog Psytrance, 0.54): ver _psy_*.
FIGURAS_PSY = ("riff", "rafaga", "octavas", "arpegio", "pulsos", "espacio", "mantra", "tresillo", "descenso",
               "puntillo", "melodia", "piano")
FIGURAS_CON_AUTO = ("auto",) + FIGURAS + FIGURAS_PSY
FRASEADOS = ("clasico", "psytrance")   # estilos cuyo patrón dura una frase de 2 o 4 compases
CICLOS = (0, 3, 5, 6, 7)  # 0 = lo elige la seed

# Octavas de la raíz por tiempo (1 = arriba): las alternancias de las referencias.
CELDAS_OCTAVA = {"1001": 3, "0101": 2, "1010": 2, "0110": 1.5, "1011": 1, "0010": 1, "1000": 1}
# Adornos sobre la raíz: ♭2 (1), ♭7 abajo (-1), 4.ª (3), 5.ª (4), 3.ª (2).
ADORNOS = {1: 4.0, -1: 2.5, 3: 2.0, 4: 2.0, 2: 1.0}
# Notas del motivo del ciclo (grados desde la raíz, pueden pasar la octava).
NOTAS_CICLO = {7: 3.0, 4: 2.5, 11: 2.0, 8: 2.0, 6: 1.5, 14: 1.5, 9: 1.0, 1: 1.0, 2: 1.0, 13: 1.0}
CORRIDAS_ACORDE = ([7, 9, 11, 14], [11, 9, 8, 7], [14, 11, 9, 7], [7, 8, 9, 11], [9, 7, 9, 11], [11, 14, 11, 9])
CELDAS_ACORDE = {"x.xx": 4.0, "xx.x": 1.5, "xxx.": 1.5, "x.x.": 1.0, "xxxx": 1.0}


def figura_de(seed, figura="auto", familia="clasico"):
    """Qué figura toca: la elegida o, en «auto», la que elige la seed."""
    if familia == "psytrance":
        if figura in FIGURAS_PSY:
            return figura
        return _elegir(random.Random(f"psy:figura:{seed}"),
                       {"riff": 4.0, "rafaga": 1.5, "octavas": 1.5, "arpegio": 2.0, "pulsos": 1.0,
                        "espacio": 1.5, "mantra": 1.0, "tresillo": 1.5, "descenso": 1.5,
                        "puntillo": 2.5, "melodia": 1.5})
    if figura in FIGURAS:
        return figura
    r = random.Random(f"clasico:figura:{seed}").random()
    return "pedal" if r < 0.4 else "ciclo" if r < 0.75 else "acordes"


def _forma_frase(frase):
    """Qué compás es cada uno de la frase: A, B (respuesta) o C (remate fuerte)."""
    return ["A", "B"] if frase <= 2 else ["A", "B", "A", "C"]


def _paso(grado, octava=0, suena=True, acento=False, fuente=None):
    p = {"suena": suena, "grado": grado, "acento": acento, "slide": False, "octava": octava}
    if fuente is not None:
        p["fuente"] = fuente
    return p


def _corrida(rng, desde_paso, final):
    """Corrida del remate: escalera que baja o con la raíz intercalada (como en las
    referencias), siempre terminando cerca de la raíz para volver al uno."""
    n = 16 - desde_paso
    tope = rng.choice([4, 4, 6, 7]) if final else rng.choice([3, 4])
    if rng.random() < 0.5:   # escalera: grados seguidos que bajan
        grados = [max(0, tope - k) for k in range(n)]
    else:                    # intercalada: nota, raíz, nota más abajo, raíz…
        grados, g = [], tope
        for k in range(n):
            grados.append(g if k % 2 == 0 else 0)
            if k % 2 == 1:
                g = max(1, g - 1)
    return grados


def _clasico_pedal(rng, frase, remate, pedal, rr=None):
    rr = rr or rng  # azar de la respuesta (otra vuelta = otra respuesta, mismo compás A)
    celdas = [_elegir(rng, CELDAS_OCTAVA) for _ in range(4)]
    octavas = [int(c) for celda in celdas for c in celda]
    raiz = 0.55 + 0.35 * pedal                       # parte de raíz (pedal 0.5 → 72 %)
    adornos = max(1, round(16 * (1 - raiz)))
    color = [_elegir(rng, ADORNOS)]                   # uno o dos adornos que se repiten en el compás
    if rng.random() < 0.6:
        color.append(_elegir(rng, {k: v for k, v in ADORNOS.items() if k != color[0]}))
    pesos_lugar = {i: (0.4 if i % 4 == 0 else 1.6 if i % 4 in (2, 3) else 1.0) for i in range(1, 16)}
    lugares = set()
    while len(lugares) < adornos:
        lugares.add(_elegir(rng, {k: v for k, v in pesos_lugar.items() if k not in lugares}))
    silencio = rng.choice([i for i in range(1, 16) if i not in lugares and i % 4]) if rng.random() < 0.5 else None

    def compas(lugares_adorno, colores, octs):
        c = []
        for i in range(16):
            if i == silencio:
                c.append(_paso(0, suena=False, fuente=i))
            elif i in lugares_adorno:
                c.append(_paso(lugares_adorno[i], 0, fuente=i))
            else:
                c.append(_paso(0, octs[i], acento=(i == 0), fuente=i))
        return c

    base = {i: color[k % len(color)] for k, i in enumerate(sorted(lugares))}
    a = compas(base, color, octavas)
    resultado = []
    for tipo in _forma_frase(frase):
        if tipo == "A" or remate <= 0:
            resultado += [dict(p) for p in a]
            continue
        # Respuesta: la primera mitad igual (a veces con otro color), la segunda mitad nueva.
        nuevo = dict(base)
        otros = [g for g in ADORNOS if g not in color] or list(ADORNOS)
        if rr.random() < remate * 0.6:
            g = rr.choice(otros)
            for i in [i for i in nuevo if i < 8][:2]:
                nuevo[i] = g
        mitad = {i: g for i, g in nuevo.items() if i < 8}
        extra = round(adornos * (0.5 + remate)) + (1 if tipo == "C" else 0)
        sube = rr.random() < 0.35
        libres = [i for i in range(8, 16) if i != silencio]
        elegidos = sorted(rr.sample(libres, min(len(libres), max(1, extra))))
        for k, i in enumerate(elegidos):
            mitad[i] = (1 + k) if sube else _elegir(rr, {g: ADORNOS[g] for g in otros + color})
        c = compas(mitad, color, octavas)
        if (tipo == "C" or remate >= 0.75) and rr.random() < 0.4 + 0.6 * remate:
            desde = 12 if remate < 0.9 else 10
            for k, g in enumerate(_corrida(rr, desde, tipo == "C")):
                c[desde + k] = _paso(g, 0 if g else 1, fuente=desde + k)
        for p in c[8:]:
            p.pop("fuente", None)  # la respuesta tiene sus propios matices
        resultado += c
    return resultado


def _clasico_ciclo(rng, frase, remate, ciclo, registro, rr=None):
    rr = rr or rng
    largo_ciclo = ciclo if ciclo in CICLOS[1:] else rng.choice([3, 3, 5, 6, 6, 7])
    tope = 7 * max(1, registro)
    if largo_ciclo == 3 and rng.random() < 0.4:
        motivo = [0, 7, 14 if tope >= 14 else 4]       # octavas puras (G#3 G#4 G#5)
    else:
        motivo = [0]
        posibles = {g: p for g, p in NOTAS_CICLO.items() if g <= tope}
        while len(motivo) < largo_ciclo:
            g = _elegir(rng, {k: v for k, v in posibles.items() if k != motivo[-1]})
            motivo.append(g)
    # Variantes de la respuesta: una nota sube medio paso de escala (♭2) y, en la
    # segunda mitad, las notas altas bajan a su vecina (como la ♭7 de las referencias).
    i_sube = rr.randrange(1, largo_ciclo)
    resultado = []
    for b, tipo in enumerate(_forma_frase(frase)):
        for i in range(16):
            k = (b * 16 + i) % largo_ciclo
            g = motivo[k]
            if tipo != "A" and remate > 0:
                fuerza = remate * (1.3 if tipo == "C" else 1.0)
                if i < 8 and k == i_sube and fuerza >= 0.25 and g + 1 <= tope:
                    g += 1
                elif i >= 8 and g > 0 and rr.random() < fuerza:
                    g -= 1
            resultado.append(_paso(g, acento=(k == 0), fuente=k))
    return resultado


def _clasico_acordes(rng, frase, remate, rr=None):
    otra = rr is not None
    rr = rr or rng
    celda = _elegir(rng, CELDAS_ACORDE)
    sonantes = [i for i, ch in enumerate(celda) if ch == "x"]
    # Arriba alterna tercera y segunda sobre la octava (A3 C4 / A3 B3), o tercera y quinta.
    altos = rng.choice([(9, 8), (9, 8), (9, 11), (8, 9)])
    baja = rng.random() < 0.25          # algunos arpegios bajan en vez de subir
    resultado = []
    for tipo in _forma_frase(frase):
        for t in range(4):
            notas = [0, altos[t % 2]] if len(sonantes) == 2 else [0, 7, altos[t % 2], 11][:len(sonantes)]
            if baja:
                notas = [notas[0]] + sorted(notas[1:], reverse=True)
            ultimo = t == 3 and tipo != "A" and rr.random() < min(1.0, remate * 1.6)
            if ultimo:
                corrida = rr.choice(CORRIDAS_ACORDE) if otra else ([11, 9, 8, 7] if tipo == "C" else [7, 9, 11, 14])
            for i in range(4):
                paso = t * 4 + i
                if ultimo:   # remate: el último tiempo corre hacia arriba o abajo
                    g = corrida[i]
                    resultado.append(_paso(g))
                elif i in sonantes:
                    g = notas[sonantes.index(i)]
                    resultado.append(_paso(g, acento=(i == 0 and t == 0), fuente=paso))
                else:
                    resultado.append(_paso(0, suena=False, fuente=paso))
    return resultado


def clasico(seed, figura="auto", frase=2, remate=0.5, ciclo=0, registro=2, pedal=0.5, vuelta=0, raga="",
            familia="clasico", huecos=0.5, piano=None, lead=None):
    """Patrón «Goa clásico» de `frase` compases (16 pasos cada uno).

    `vuelta` > 0 da otra respuesta para la misma frase: el compás A y la figura
    quedan iguales, cambian los compases B y C (ver `con_respuesta`).
    `raga`: la respuesta cierra con la frase típica (pakad) de esa raga."""
    frase = 4 if frase >= 4 else 2
    rng = random.Random(f"clasico:{seed}")
    rr = random.Random(f"clasico:{seed}:respuesta:{vuelta}") if vuelta else None
    figura = figura_de(seed, figura, familia)
    if familia == "psytrance" and figura == "piano":
        return piano_psy(seed, **(piano or {}))   # 4 compases, no usa frase ni respuesta
    if familia == "psytrance" and figura == "melodia":
        from . import lead as voz          # el lead: 16 compases (dos vueltas de una frase de 8), no usa frase
        aj = dict(lead or {})
        if aj.get("tipo") == "psy":        # el lead del psytrance moderno: silencio, ancla, diálogo y corte
            from . import leadpsy
            n = {k[4:]: v for k, v in aj.items() if k.startswith("psy_")}
            return leadpsy.patron(seed, n.get("ritmo", "sincopado"), n.get("rol", "ambos"), str(n.get("ancla", "15")),
                                  float(n.get("raiz", 0.6)), float(n.get("silencio", 0.52)), float(n.get("disparos", 0.4)),
                                  float(n.get("rafagas", 0.6)), n.get("tipo_rafaga", "auto"), float(n.get("caidas", 0.5)),
                                  int(n.get("largo", 16)), n.get("fase", "evoluciona"), bool(n.get("filtro", True)),
                                  n.get("respiros", "auto"), float(n.get("cortas", 0.55)), float(n.get("largas", 0.5)),
                                  float(n.get("variacion", 0.5)))
        if aj.get("tipo") == "noventa":    # el lead 90s: 16 o 32 compases con su evolución
            from . import lead90
            n = {k[3:]: v for k, v in aj.items() if k.startswith("90_")}
            return lead90.patron(seed, n.get("celula", "auto"), int(n.get("ciclo", 1)), float(n.get("pedal", 0.4)),
                                 float(n.get("saltos", 0.6)), float(n.get("silencio", 0.25)), float(n.get("slides", 0.25)),
                                 float(n.get("fusas", 0.12)), int(n.get("largo", 32)), n.get("fase", "evoluciona"),
                                 bool(n.get("filtro", True)), n.get("ritmo", "sincopado"),
                                 n.get("respiros", "auto"), float(n.get("tonica", 0.75)))
        return voz.patron(seed, aj.get("tipo", "auto"), float(aj.get("tension", 0.3)), aj.get("resolucion", "tonica"),
                          aj.get("remate", "auto"), float(remate), float(aj.get("adornos", 0.5)), float(aj.get("tonica", 0.5)))
    if familia == "psytrance":
        rng = random.Random(f"psy:{seed}")
        rr = random.Random(f"psy:{seed}:respuesta:{vuelta}") if vuelta else None
        patron = PSY[figura](rng, frase, remate, huecos, rr or rng)
    elif figura == "ciclo":
        patron = _clasico_ciclo(rng, frase, remate, ciclo, registro, rr)
    elif figura == "acordes":
        patron = _clasico_acordes(rng, frase, remate, rr)
    else:
        patron = _clasico_pedal(rng, frase, remate, pedal, rr)
    if raga and remate > 0:
        _cerrar_con_pakad(patron, frase, raga)
    return patron


def _cerrar_con_pakad(patron, frase, raga):
    """El último compás de la frase termina con la frase típica de la raga (G m r S
    en Bhairav…), cayendo en la raíz justo antes de volver al uno. Va una octava
    sobre la raíz, como un canto sobre el pedal."""
    from . import raga as ragas
    grados = ragas.pakad_en_grados(raga)
    inicio = frase * 16 - len(grados)
    for k, g in enumerate(grados):
        patron[inicio + k] = _paso(g + 7)


def con_respuesta(patron, otra, frase):
    """El patrón que suena con los compases de respuesta (B, C) de `otra`; los A
    quedan como estaban (con lo que hayan mutado)."""
    frase = 4 if frase >= 4 else 2
    if len(patron) != len(otra) or len(patron) != frase * 16:
        return patron
    nuevo = [dict(p) for p in patron]
    for b, tipo in enumerate(_forma_frase(frase)):
        if tipo != "A":
            nuevo[b * 16:(b + 1) * 16] = [dict(p) for p in otra[b * 16:(b + 1) * 16]]
    return nuevo


def mutar_clasico(patron, seed, compas, probabilidad, audibles=None):
    """Mutación del Goa clásico: cambia una nota del vocabulario de la figura (o su
    vecina de escala) y el cambio se aplica a todas sus repeticiones (mismo «fuente»),
    así el ciclo sigue siendo ciclo y la frase sigue siendo A B. La raíz no cambia."""
    if probabilidad <= 0 or not patron:
        return patron
    rng = random.Random(f"mutacion:clasico:{seed}:{compas}")
    nuevo = [dict(p) for p in patron]
    vocabulario = sorted({p["grado"] for p in nuevo if p["suena"]})
    veces = 1 + (1 if rng.random() < probabilidad else 0) + (1 if rng.random() < probabilidad - 0.5 else 0)
    for _ in range(veces):
        # La raíz no muta: es el pedal que sostiene la figura.
        candidatos = [i for i, p in enumerate(nuevo)
                      if p["suena"] and p["grado"] != 0 and i % 16 and (not audibles or i in audibles)]
        if not candidatos:
            break
        i = rng.choice(candidatos)
        actual = nuevo[i]["grado"]
        opciones = [g for g in vocabulario + [actual + 1, actual - 1] if g != actual and g >= -1]
        g = rng.choice(opciones or [0])
        clave = nuevo[i].get("fuente")
        for j, p in enumerate(nuevo):
            if j == i or (clave is not None and p.get("fuente") == clave and p["grado"] == actual and j % 16):
                p["grado"] = g
    return nuevo


# --- Psytrance ----------------------------------------------------------------------------
# Del pack Zenhiser Analog Psytrance (25 loops a 140 BPM): el riff deja huecos fijos
# (sobre todo los pasos 5 y 9, donde cae el bombo); 60-90 % de raíz saltando de
# octava; el color (♭7 sobre todo, luego ♭3, ♭2, 4.ª) cae en los pasos de cierre de
# cada medio compás (8, 11, 15, 16); notas muy cortas con alguna larga de acento;
# frases A/B donde el B cambia de uno a tres pasos.

# Máscaras de riff del pack, de la más llena a la más vacía (el control «huecos» elige).
MASCARAS_PSY = ("xxx.xxxx.xx.x.xx", "x.x..xxxxxx.xxxx", "x.x..xxx.xxx.xxx", "x.x..xxx.xx.xxxx",
                "xxxxx.x..xxxx.x.", "xxx.x.xxx.x.xxx.", "x.x..xxx.xx..xxx", ".xx..xxx.xx..xxx",
                "x..xx.xx.xx..xxx", "x.x..xxx.xx.x.x.", "xxxx.x.x..x...xx", "x...x.x.x...x.x.")
# Color sobre la raíz alta: ♭7 (abajo), ♭3, ♭2, 4.ª, 5.ª, ♭6 (grados de la escala).
COLOR_PSY = {-1: 4.0, 2: 3.0, 1: 2.0, 3: 2.0, 4: 0.7, 5: 0.7}
CIERRES_PSY = (7, 10, 14, 15, 13, 6)          # dónde cae el color, en orden de preferencia
CELDAS_ARPEGIO_PSY = ("xxxxx.x.", "xx.xx.x.", "xxx.xxx.", "x.xxx.x.", "xx.x.xx.", "x.x.x.x.")


def _corto(grado, octava, fuente=None, largo=False):
    p = _paso(grado, octava, fuente=fuente)
    p["gate_mult"] = 1.8 if largo else 0.55   # staccato; las notas antes de un hueco se alargan
    return p


def _mascara_psy(rng, huecos, opciones=MASCARAS_PSY):
    i = round(huecos * (len(opciones) - 1)) + rng.choice((-2, -1, 0, 0, 1, 2))
    return opciones[max(0, min(len(opciones) - 1, i))]


def _psy_riff(rng, frase, remate, huecos, rr):
    mascara = _mascara_psy(rng, huecos)
    sonantes = [i for i, c in enumerate(mascara) if c == "x"]
    abajo = {sonantes[0]} if rng.random() < 0.75 else set()
    abajo |= {i for i in sonantes[1:] if rng.random() < 0.12}
    cierres = [i for i in CIERRES_PSY if i in sonantes]
    n_color = min(len(cierres), 1 + (rng.random() < 0.6) + (rng.random() < 0.25))
    color = {i: _elegir(rng, COLOR_PSY) for i in cierres[:n_color]}
    largos = {i for i in sonantes if (i + 1) % 16 not in sonantes and rng.random() < 0.5}  # acento antes de un hueco

    def compas(colores):
        c = []
        for i in range(16):
            if i not in sonantes:
                c.append(_paso(0, suena=False, fuente=i))
                continue
            if i in colores:
                c.append(_corto(colores[i], 1, i, largo=i in largos))
            else:
                c.append(_corto(0, 0 if i in abajo else 1, i, largo=i in largos))
        return c

    a = compas(color)
    resultado = []
    for tipo in _forma_frase(frase):
        if tipo == "A" or remate <= 0:
            resultado += [dict(p) for p in a]
            continue
        nuevo = dict(color)
        cambios = 1 + round(remate * (2 if tipo == "C" else 1))
        candidatos = [i for i in cierres if i >= 6] or cierres
        for i in rr.sample(candidatos, min(len(candidatos), cambios)):
            nuevo[i] = _elegir(rr, {g: p for g, p in COLOR_PSY.items() if g != color.get(i)})
        c = compas(nuevo)
        for p in c[6:]:
            p.pop("fuente", None)
        resultado += c
    return resultado


def _psy_rafaga(rng, frase, remate, huecos, rr):
    """Ráfaga transpuesta: un bloque de notas iguales a mitad de compás que cambia de
    altura cada compás (4.ª → raíz → ♭7 → raíz), como una progresión hecha con el riff."""
    largo_bloque = 5 if huecos < 0.5 else 4
    desde = 5
    progresion = rng.choice(([3, 0, -1, 0], [-1, 0, 3, 0], [2, 0, -1, 1], [4, 3, 0, -1], [3, -1, 0, 1]))
    cola = rng.choice(([2, 1], [1, 2], [2, -1], [-1, 1]))
    resultado = []
    for b in range(frase):
        bloque = progresion[b % 4] if frase == 4 else progresion[(b * 2) % 4]
        if remate > 0 and b == frase - 1 and rr is not rng and rr.random() < remate:
            bloque = _elegir(rr, {g: p for g, p in COLOR_PSY.items() if g != bloque})
        for i in range(16):
            if i in (1, 3, 4) or i == desde + largo_bloque + 1:
                resultado.append(_paso(0, suena=False))
            elif desde <= i < desde + largo_bloque:
                resultado.append(_corto(bloque, 1))
            elif i == desde + largo_bloque:
                resultado.append(_corto(cola[b % 2], 1, largo=True))
            else:
                resultado.append(_corto(0, 0 if i == 0 else 1))
    return resultado


def _psy_octavas(rng, frase, remate, huecos, rr):
    """Rolling de octavas: raíz alta y baja alternadas (semicorcheas, o corcheas con
    más huecos); el color del paso 15 cambia cada compás."""
    corcheas = huecos >= 0.6
    colores = rng.choice(([-1, 1, -1, 2], [-1, 2, -1, 1], [1, -1, 2, -1], [-1, -1, 1, 2]))
    segundo = rng.random() < 0.35            # a veces también un color en el paso 7
    resultado = []
    for b in range(frase):
        c = colores[b % 4] if frase == 4 else colores[(b * 2) % 4]
        if remate > 0 and b == frase - 1 and rr is not rng and rr.random() < remate:
            c = _elegir(rr, {g: p for g, p in COLOR_PSY.items() if g != c})
        for i in range(16):
            if corcheas and i % 2:
                resultado.append(_paso(0, suena=False))
                continue
            alto = (i // 2) % 2 == 0 if corcheas else i % 2 == 0
            if i == 14:
                resultado.append(_corto(c, 1))
            elif segundo and i == 6:
                resultado.append(_corto(-1, 1))
            else:
                p = _paso(0, 1 if alto else 0)
                p["gate_mult"] = 1.0 if corcheas else 0.9
                resultado.append(p)
    return resultado


def _psy_arpegio(rng, frase, remate, huecos, rr):
    """Arpegio con huecos: una célula de 8 pasos (dos por compás) con la raíz alta y
    color de acorde (♭3, 5.ª, ♭7, 4.ª) en sus notas interiores."""
    celda = _mascara_psy(rng, huecos, CELDAS_ARPEGIO_PSY)
    sonantes = [i for i, c in enumerate(celda) if c == "x"]
    acorde = {2: 3.0, 4: 2.5, -1: 2.5, 3: 1.5, 1: 0.8}
    # Color en algunas notas interiores (al menos una, a lo más la mitad): la raíz manda.
    interiores = sonantes[1:]
    cuantas = max(1, min(len(sonantes) // 2, sum(rng.random() < 0.55 for _ in interiores)))
    notas = {i: _elegir(rng, acorde) for i in sorted(rng.sample(interiores, min(cuantas, len(interiores))))}
    abajo = sonantes[-1] if rng.random() < 0.4 else None    # la última de la célula, raíz baja
    resultado = []
    for tipo in _forma_frase(frase):
        mitad2 = dict(notas)
        if tipo != "A" and remate > 0 and notas:
            i = rr.choice(list(notas))
            mitad2[i] = _elegir(rr, {g: p for g, p in acorde.items() if g != notas[i]})
            if tipo == "C" and rr.random() < remate:
                mitad2[sonantes[-1]] = rr.choice((1, -1, 2))
        for m, tabla in enumerate((notas, mitad2)):
            for i in range(8):
                if i not in sonantes:
                    resultado.append(_paso(0, suena=False, fuente=i))
                elif i in tabla:
                    resultado.append(_corto(tabla[i], 1, i if m == 0 else None))
                else:
                    resultado.append(_corto(0, 0 if i == abajo else 1, i if m == 0 else None))
    return resultado


def _psy_pulsos(rng, frase, remate, huecos, rr):
    """Pulsos: negras de raíz en octavas que se sostienen; el último tiempo cambia de
    nota cada compás (♭2, ♭3, ♭7, ♭6). Para bajo, stabs o un lead que respira."""
    octavas = rng.choice(([1, 0, 1, 1], [0, 1, 1, 0], [1, 0, 1, 0]))
    ultimos = rng.choice(([1, 2, 1, 2], [0, 1, -1, -2], [1, 2, -1, 5], [2, 1, 2, 4]))
    resultado = []
    for b in range(frase):
        u = ultimos[b % 4] if frase == 4 else ultimos[(b * 2 + 1) % 4]
        for i in range(16):
            if i % 4:
                resultado.append(_paso(0, suena=False))
                continue
            t = i // 4
            g, o = (u, 1) if t == 3 else (0, octavas[t])
            p = _paso(g, o, acento=(t == 0))
            p["sostener"] = 4 if 0 < huecos < 0.5 else 2   # corcheas con aire (o negras sostenidas)
            resultado.append(p)
    return resultado


# --- Psytrance místico (LD Magic, LD Mystic, LD Protest, SY Supernova) ---------------------

def _nota(grado, octava=0, sostener=None, retraso=0, acento=False, fuente=None, gate_mult=None):
    p = _paso(grado, octava, acento=acento, fuente=fuente)
    if sostener:
        p["sostener"] = sostener
    if retraso:
        p["retraso"] = retraso
    if gate_mult:
        p["gate_mult"] = gate_mult
    return p


def _silencios(n=16):
    return [_paso(0, suena=False) for _ in range(n)]


def _psy_espacio(rng, frase, remate, huecos, rr):
    """Espacio: por medio compás, raíz baja y octava largas (un tiempo y medio) y una
    nota corta (5.ª, ♭7 o 4.ª) en el contratiempo. Solo tres notas: lo místico es el aire."""
    largo = rng.choice((1.5, 1.5, 2.5))
    tercera = _elegir(rng, {4: 4.0, 6: 1.5, 3: 1.5})       # la nota corta (sobre la raíz baja)
    lugar = rng.choice((6, 6, 7))
    resultado = []
    for tipo in _forma_frase(frase):
        c = _silencios()
        for m in (0, 8):
            c[m] = _nota(0, 0, largo, fuente=m, acento=m == 0)
            quita_octava = m == 8 and (tipo != "A" or huecos > 0.6)   # el compás B respira más
            if not quita_octava:
                c[m + 4] = _nota(0, 1, largo, fuente=m + 4)
            if not (huecos > 0.85 and m == 0):
                g = tercera
                if tipo == "C" and m == 8 and rr.random() < remate:
                    g = _elegir(rr, {k: v for k, v in {4: 1, 6: 1, 3: 1, 1: 1}.items() if k != tercera})
                c[m + lugar - (0 if m + lugar < 16 else 1)] = _nota(g, 0, gate_mult=0.9, fuente=m + lugar)
        resultado += c
    return resultado


def _psy_mantra(rng, frase, remate, huecos, rr):
    """Mantra: un drone de raíz de tres tiempos y, al final de la frase, un canto lento en
    negras (1 ♭2 3 ♭2 en Hijaz) que entra con una ♭7 de anacrusa."""
    cantos = ([0, 1, 2, 1], [0, 1, 0, -1], [2, 1, 0, 1], [0, 1, 2, 3], [-1, 0, 1, 0])
    canto = rng.choice(cantos)
    resultado = []
    for b in range(frase):
        c = _silencios()
        ultimo = b == frase - 1
        if ultimo:
            melodia = canto
            if remate > 0 and rr is not rng and rr.random() < remate:
                melodia = rr.choice([x for x in cantos if x != canto])
            for t, g in enumerate(melodia):
                c[t * 4] = _nota(g, 1, 4 if huecos < 0.6 else 3, acento=t == 0)
        elif b % 2 == 0 or huecos < 0.4:
            c[0] = _nota(0, 0, 12 if huecos < 0.7 else 8, acento=True, fuente=0)
            if b == frase - 2:
                c[12] = _nota(-1, 1, 4)                      # anacrusa: la ♭7 antes del canto
        resultado += c
    return resultado


def _psy_tresillo(rng, frase, remate, huecos, rr):
    """Tresillos sobre el 4/4: tresillos de corchea (raíz, ♭2, 4.ª / raíz, ♭2, ♭7) en los
    primeros tiempos y tresillos de negra al final del compás. Un pulso = 1/24 de negra:
    el tresillo de corchea cae en los pulsos 0, 8 y 16 (paso 0, paso 1 + 2, paso 2 + 4)."""
    t1 = rng.choice(([0, 1, 3], [0, 1, 2], [0, 2, 3]))
    t2 = rng.choice(([0, 1, -1], [0, -1, -2], [0, 1, 0]))
    fin = rng.choice(([0, 0], [0, -1], [1, 0]))
    resultado = []
    for tipo in _forma_frase(frase):
        a, d, f = list(t1), list(t2), list(fin)
        if tipo != "A" and remate > 0:
            if rr.random() < remate:
                a[2] = a[2] + rr.choice((1, 2))             # el tresillo sube (E3, C#3 en la referencia)
            if tipo == "C" and rr.random() < remate:
                d = [x + 2 for x in d]
                f = [rr.choice((1, -1)), 0]
        c = _silencios()
        for k, g in enumerate(a):
            c[k] = _nota(g, 0, retraso=2 * k, gate_mult=1.2, acento=k == 0, fuente=k if tipo == "A" else None)
        if huecos < 0.75:
            for k, g in enumerate(d):
                c[4 + k] = _nota(g, 0, retraso=2 * k, gate_mult=1.2, fuente=4 + k if tipo == "A" else None)
        c[8] = _nota(0, 0, gate_mult=1.4)
        # tresillo de negra: pulsos 64 y 80 del compás (paso 10 + 4, paso 13 + 2)
        c[10] = _nota(f[0], 0, 1.1, retraso=4)
        if huecos < 0.5 or tipo != "A":
            c[13] = _nota(f[1], 0, 1.1, retraso=2)
        resultado += c
    return resultado


def _psy_descenso(rng, frase, remate, huecos, rr):
    """Descenso: la raíz en cada tiempo y, entre medio, una línea que baja por la escala
    (♭7 ♭6 5 4); acento en el tiempo 3."""
    lineas = ([-1, -2, -3, -4], [1, -1, -2, -3], [-1, -3, -2, -4], [-2, -1, -3, -4])
    linea = rng.choice(lineas)
    corcheas = huecos < 0.6
    resultado = []
    for tipo in _forma_frase(frase):
        ln = list(linea)
        if tipo == "C" and remate > 0 and rr.random() < remate:
            ln = rr.choice([x for x in lineas if x != linea])
        elif tipo == "B" and remate > 0 and rr.random() < remate * 0.6:
            ln[-1] = ln[-1] - 1
        c = _silencios()
        for t in range(4):
            c[t * 4] = _nota(0, 1, gate_mult=1.6, acento=t == 2, fuente=t * 4)
            if corcheas or t % 2 == 1:
                c[t * 4 + 2] = _nota(ln[t], 1, gate_mult=1.6, fuente=t * 4 + 2 if tipo == "A" else None)
        resultado += c
    return resultado


# --- De la carpeta completa de MIDIs (413 loops, 0.54) ---------------------------------------

# Puntillo: agrupar de a 3 semicorcheas (el acento cruza el 4/4 sin salir de la rejilla).
# Máscaras de Ghosthack (Riff 3, Riff 5), Apex (010, 011, 041) y Progressive (019),
# de la más llena a la más vacía.
MASCARAS_PUNTILLO = ("x..x..x..x..x.xx", "x..x..x.x..x..x.", "x..x..x..x..x.x.", "..x..x..x.xx..xx",
                     "x..x..x..x...x.x", "x.x..x..x.x..x..", "x....x..x..x..x.", "x..x..x.........")


def _psy_puntillo(rng, frase, remate, huecos, rr):
    """Puntillo: notas cada 3 semicorcheas (3-3-2, 3-3-3-3-2-2…). Raíz con alguna octava
    y el color en las últimas notas del compás, que cambian en la respuesta."""
    mascara = _mascara_psy(rng, huecos, MASCARAS_PUNTILLO)
    sonantes = [i for i, c in enumerate(mascara) if c == "x"]
    arriba = {i for i in sonantes[1:] if rng.random() < 0.3}
    colores_a = {i: _elegir(rng, COLOR_PSY) for i in sonantes[-(1 + (rng.random() < 0.5)):] if i != sonantes[0]}
    resultado = []
    for tipo in _forma_frase(frase):
        colores = dict(colores_a)
        if tipo != "A" and remate > 0:
            for i in list(colores) or sonantes[-1:]:
                if rr.random() < remate:
                    colores[i] = _elegir(rr, {g: p for g, p in COLOR_PSY.items() if g != colores_a.get(i)})
            if tipo == "C" and rr.random() < remate and len(sonantes) > 3:
                colores[sonantes[-3]] = _elegir(rr, COLOR_PSY)
        for i in range(16):
            if i not in sonantes:
                resultado.append(_paso(0, suena=False, fuente=i))
            elif i in colores:
                resultado.append(_nota(colores[i], 1, gate_mult=1.6, fuente=i if tipo == "A" else None))
            else:
                resultado.append(_nota(0, 1 if i in arriba else 0, gate_mult=1.6, acento=i == sonantes[0], fuente=i))
    return resultado


# Melodía con progresión: líneas por grados (drop leads de Impact, Chakra 13/14/18,
# Progressive 004). Suben por grados en el compás A, bajan desde el ♭6 en el B y
# resuelven en la raíz al cerrar la frase. Con armonía guiada caen en el acorde.
RITMOS_MELODIA = ("x.x.x.x.x.x.x.x.", "x...x...x...x...", "x.x.x...x.x.x...", "x.x.x.x.x...x...",
                  "x..x..x.x..x..x.")
CONTORNOS_A = ([0, 0, 2, 2, 1, 1, 0, 0], [0, 1, 2, 3, 2, 1, 0, 0], [0, 2, 4, 2, 3, 1, 0, 0], [0, 0, 1, 1, 2, 2, 4, 4],
               [4, 3, 2, 1, 2, 3, 4, 2])
CONTORNOS_B = ([5, 5, 4, 4, 3, 3, 0, 0], [5, 4, 3, 2, 1, 0, -1, 0], [6, 5, 4, 3, 4, 2, 1, 0], [4, 5, 4, 3, 2, 1, 0, 0],
               [2, 3, 4, 5, 4, 3, 1, 0])


def _psy_melodia(rng, frase, remate, huecos, rr):
    ritmo = _mascara_psy(rng, huecos, RITMOS_MELODIA)
    sonantes = [i for i, c in enumerate(ritmo) if c == "x"]
    a, bajada = rng.choice(CONTORNOS_A), rng.choice(CONTORNOS_B)
    largo = 1.8 if len(sonantes) <= 6 else 1.4

    def compas(contorno, fuente):
        c = _silencios()
        for k, i in enumerate(sonantes):
            # el contorno se reparte en las notas del ritmo: la primera y la última siempre caen
            g = contorno[round(k * (len(contorno) - 1) / max(1, len(sonantes) - 1))]
            c[i] = _nota(g, 1, gate_mult=largo, acento=k == 0, fuente=i if fuente else None)
        return c

    resultado = []
    for b, tipo in enumerate(_forma_frase(frase)):
        if tipo == "A":
            resultado += compas(a, True)
        else:
            contorno = list(bajada)
            if remate > 0 and rr.random() < remate:
                contorno = rr.choice([x for x in CONTORNOS_B if x != bajada])
            if tipo == "C" or b == frase - 1:
                contorno[-1] = 0          # la frase resuelve en la raíz
            resultado += compas(contorno, False)
    return resultado


# --- Piano (psytrance) ----------------------------------------------------------------------
# Golpes de 2 a 5 notas una tras otra, 1 a 4 veces por compás, centrados en su espacio y
# ajustados a la grilla; en un ciclo de 4 compases donde algunos descansan. Grados sobre la
# raíz del acorde que suena (0 raíz, 2 tercera, 4 quinta, 6 séptima, 7 octava). Dos
# caracteres que suman recursos en orden: melancolía (última larga y suave, séptima, final
# en la tercera, suspiro) y psy (staccato, eco, ♭2 frigia, síncopa). Igual al prototipo
# que aprobó el usuario.
FORMAS_PIANO = ("arp_sube", "arp_baja", "abierto", "grados_baja", "grados_sube", "bordado", "repetida", "salto")
RITMOS_PIANO = ("parejo", "ultima", "primera", "corta_larga", "medio", "anacrusa")
SUENA_PIANO = {"todos": "xxxx", "medio": "x.x.", "uno4": "x...", "dos2": "xx..", "tres1": "xxx."}
AJUSTES_PIANO = {"tiempo": 4, "corchea": 2, "libre": 1}
RANGOS_PIANO = ("compacto", "normal", "abierto")
SALTO_PIANO = {"tiempo": 4, "corchea": 2, "libre": 3}   # síncopa y eco: un tiempo, una corchea o 3/16


def _piano_base(forma, n, giro, centro):
    if forma == "arp_sube":
        a = ([0, 2, 4][giro:] + [x + 7 for x in [0, 2, 4][:giro]] + [7, 9])[:n]
        return [x + 7 if i and x <= a[i - 1] else x for i, x in enumerate(a)]
    if forma == "arp_baja":
        a = [0, 2, 4][giro:] + [x + 7 for x in [0, 2, 4][:giro]] + [7]
        return (sorted(a, reverse=True) + [-3])[:n]
    if forma == "abierto":
        return [x + (2 if giro else 0) for x in [0, 4, 7, 9, 11][:n]]
    if forma == "grados_baja":
        return [x + centro for x in [4, 3, 2, 1, 0][5 - n:]]
    if forma == "grados_sube":
        return [x + centro for x in [0, 1, 2, 3, 4][5 - n:]]
    if forma == "bordado":
        return [centro, centro + 1, centro, centro - 1, centro][:n]
    if forma == "repetida":
        return [centro] * (n - 1) + [centro + (2 if centro == 2 else 3)]
    return {2: [7, 4], 3: [7, 4, 2], 4: [7, 4, 3, 2], 5: [7, 4, 3, 2, 0]}[n]


def _piano_melancolia(g, m):
    g = list(g)
    n = len(g)
    if m >= 0.35:
        g[:-1] = [6 if x == 7 else x for x in g[:-1]]        # séptima en vez de octava
    if m >= 0.55 and g[-1] % 7 == 0:
        g[-1] = g[-1] // 7 * 7 + 2                           # termina en la tercera, sin resolver
    if m >= 0.75 and n >= 3:
        g[-2] = g[-1] + 1                                    # suspiro: cae un grado a la última
    return g


def _piano_duraciones(ritmo, n, melancolia):
    d = [1] * n
    if ritmo == "ultima":
        d[-1] = 3
    elif ritmo == "primera":
        d[0] = 3
    elif ritmo == "corta_larga":
        d = [2 if i % 2 else 1 for i in range(n)]
    elif ritmo == "medio":
        d[n // 2] = 3
    elif ritmo == "anacrusa":
        d[min(1, n - 1)] = 3
    if melancolia >= 0.15 and ritmo not in ("primera", "medio"):
        d[-1] = max(d[-1], 3)
    return d


def piano_psy(seed, notas=4, golpes=1, separacion=1, desplazar=0, forma="seed", ritmo="seed",
              ajuste="tiempo", suena="medio", inicio=0, melancolia=0.6, psy=0.5, rango="compacto"):
    """Patrón «piano» de 4 compases (64 pasos)."""
    n = max(2, min(5, int(notas)))
    golpes = max(1, min(4, int(golpes)))
    sep = max(1, min(4, int(separacion)))
    rng = random.Random(f"piano:{seed}")
    f = rng.choice(FORMAS_PIANO)
    f = forma if forma in FORMAS_PIANO else f
    r = rng.choice(RITMOS_PIANO)
    r = ritmo if ritmo in RITMOS_PIANO else r
    giro, centro, frig = int(rng.random() * 3), rng.choice((0, 2, 4)), rng.random()
    grados = _piano_melancolia(_piano_base(f, n, giro, centro), melancolia)
    if rango != "abierto":
        # Compacto: el golpe cabe en una octava (lo que pasa se dobla hacia abajo) y queda
        # cerca de la raíz; normal: hasta una novena y media. La forma se mantiene si cabe.
        ancho, techo = (6, 9) if rango == "compacto" else (9, 11)
        piso = min(grados)
        grados = [x - 7 if x > piso + ancho else x for x in grados]
        while max(grados) > techo:
            grados = [x - 7 for x in grados]
    notas_g = [{"grado": x, "semi": False} for x in grados]
    if psy >= 0.55 and n >= 3:
        notas_g[1 + int(frig * (n - 2))] = {"grado": 0, "semi": True}   # ♭2 frigia en una nota interior
    hueco = 16 / golpes
    d = _piano_duraciones(r, n, melancolia)
    largo = sum(d) * sep
    if largo > hueco:
        d, largo = [1] * n, n * sep
    if largo > hueco:
        sep = max(1, int(hueco // n))
        largo = n * sep
    q = AJUSTES_PIANO.get(ajuste, 4)
    salto = SALTO_PIANO.get(ajuste, 4)
    mascara = SUENA_PIANO.get(suena, "x.x.")
    suave = 1 - melancolia / 4
    patron = _silencios(64)
    fuentes = {}          # nota k del golpe -> su primer paso: la mutación la cambia en todos los golpes
    vez = 0
    for b in range(4):
        if mascara[(b - int(inicio)) % 4] != "x":
            continue
        corre = salto if psy >= 0.75 and vez % 2 == 1 else 0
        vez += 1
        for g in range(golpes):
            pos = round((g * hueco + (hueco - largo) / 2) / q) * q + int(desplazar) + corre
            if r == "anacrusa":
                pos -= sep
            for k, nota in enumerate(notas_g):
                if k * sep >= hueco:
                    break
                i = b * 16 + pos % 16
                ultima = k == n - 1
                larga = min(d[k] * sep, hueco)
                if d[k] > 1 and not (psy >= 0.15 and not (ultima and melancolia >= 0.15)):
                    p = _nota(nota["grado"], 0, sostener=larga, fuente=fuentes.setdefault(k, i))
                else:
                    p = _nota(nota["grado"], 0, gate_mult=0.7 if psy >= 0.15 else 1.4, fuente=fuentes.setdefault(k, i))
                p["acento"] = k == 0 and g == 0
                if nota["semi"]:
                    p["semi"] = True
                if suave < 1:
                    p["vel_mult"] = round(suave, 3)
                patron[i] = p
                if ultima and psy >= 0.35:
                    # Eco: con «libre», el 3/16 del delay psy; si no, en el tiempo (o corchea)
                    # que sigue a la última nota y el siguiente: no se sale de la grilla.
                    primero = 3 if ajuste == "libre" else (pos // salto + 1) * salto - pos
                    for j, o in enumerate((primero, primero + salto)):
                        e = b * 16 + (pos + o) % 16
                        if not patron[e]["suena"]:
                            eco = _nota(nota["grado"], 0, gate_mult=0.7)
                            eco["eco"] = True
                            eco["vel_mult"] = round((0.3 if j else 0.5) * suave, 3)
                            if nota["semi"]:
                                eco["semi"] = True
                            patron[e] = eco
                pos += d[k] * sep
    return patron


PSY = {"riff": _psy_riff, "rafaga": _psy_rafaga, "octavas": _psy_octavas,
       "arpegio": _psy_arpegio, "pulsos": _psy_pulsos, "espacio": _psy_espacio, "mantra": _psy_mantra,
       "tresillo": _psy_tresillo, "descenso": _psy_descenso, "puntillo": _psy_puntillo, "melodia": _psy_melodia}


def _ritmo(estilo, largo, rng):
    """Lista de (suena, acento) por paso, antes del filtro de posición."""
    pasos = []
    for i in range(largo):
        if estilo == "rolling":
            pasos.append((True, i % 4 == 1))
        elif estilo == "galope":
            pasos.append((i % 4 != 1, i % 4 == 0))
        elif estilo == "arpegio3":
            pasos.append((True, i % 3 == 0))
        elif estilo == "psy_chill":                 # bombo, silencio, bajo, bajo
            pasos.append((i % 4 in (2, 3), i % 4 == 2))
        elif estilo in ("euclidiano", "largas", "ambient"):
            pasos.append(None)
        else:
            raise ValueError(f"Estilo desconocido: {estilo!r}. Opciones: {', '.join(ESTILOS)}")
    if pasos and pasos[0] is None:
        # Euclidiano: 7 de 16 en cualquier lugar; largas: 3 de 16 desde el uno;
        # ambient: 1 de cada 8, para notas muy largas (con largo primo se desfasa).
        if estilo == "ambient" and largo == 16:
            # Ambient de un compás: la seed elige dónde cae la segunda nota (en la rejilla de corcheas).
            lugares = rng.choice(((0, 8), (0, 8), (0, 12), (0, 10), (0, 6, 12), (0, 8, 14), (0, 4, 12)))
            return [(i in lugares, i == 0) for i in range(16)]
        proporcion, rotar = {"euclidiano": (7 / 16, True), "largas": (3 / 16, False), "ambient": (1 / 8, False)}[estilo]
        golpes = max(1, round(largo * proporcion))
        patron = euclidiano(golpes, largo, rng.randrange(largo) if rotar else 0)
        primero = patron.index(True)
        pasos = [(suena, i == primero) for i, suena in enumerate(patron)]
    return pasos


def pasa_posicion(posicion, i):
    """Filtro de posición rítmica. `i` es el paso global, para quedar en la grilla del compás."""
    if posicion == "onbeat":
        return i % 4 == 0
    if posicion == "offbeat":
        return i % 4 != 0
    if posicion == "desplazado":
        return i % 2 == 1
    if posicion == "todos":
        return True
    raise ValueError(f"Posición desconocida: {posicion!r}. Opciones: {', '.join(POSICIONES)}")


# Lugar fuerte de cada tiempo según la posición: ahí la armonía guiada pone una nota
# del acorde. Entre bombos no suena el tiempo, así que el fuerte es el contratiempo.
FUERTE = {"onbeat": 0, "todos": 0, "offbeat": 2, "desplazado": 1}


def es_fuerte(posicion, i):
    return i % 4 == FUERTE[posicion]


RECORRIDOS = ("adelante", "atras", "pendulo", "azar", "pendulo_ext", "caminata", "azar_paso")

# Pesos para armar o mutar un molde (filtro: x pasa, ? a veces, - bloquea), por lugar
# del tiempo: (tiempo, contratiempo, semicorchea débil). Goa: rolling lleno, casi todo
# pasa. Psy: deja los tiempos al bombo y al bajo y vive en contratiempos y síncopas.
PESOS_MOLDE = {
    "goa": ((("x", 7), ("?", 2), ("-", 1)), (("x", 5), ("?", 3), ("-", 2)), (("x", 4), ("?", 3), ("-", 3))),
    "psy": ((("-", 6), ("x", 2), ("?", 1)), (("x", 7), ("?", 2), ("-", 1)), (("x", 2), ("?", 3), ("-", 5))),
}
ESTILOS_MOLDE = tuple(PESOS_MOLDE)


def _pesos_paso(estilo, i):
    tiempo, contra, debil = PESOS_MOLDE.get(estilo, PESOS_MOLDE["goa"])
    return tiempo if i % 4 == 0 else contra if i % 4 == 2 else debil


def _elegir_peso(rng, pesos):
    r = rng.random() * sum(p for _, p in pesos)
    for c, p in pesos:
        r -= p
        if r < 0:
            return c
    return pesos[-1][0]


def molde_al_azar(rng, estilo="goa"):
    """Un molde de 16 pasos al azar pero con sentido; siempre con al menos un «x»."""
    m = [_elegir_peso(rng, _pesos_paso(estilo, i)) for i in range(16)]
    if "x" not in m:
        m[rng.choice([2, 6, 10, 14] if estilo == "psy" else [0, 4, 8, 12])] = "x"
    return "".join(m)


def mutar_molde(molde, rng, cantidad, estilo="goa"):
    """Cambia uno o dos pasos del molde con probabilidad `cantidad`, sin tocar los del
    bombo. Se llama siempre sobre el molde original (no sobre el ya mutado): el filtro
    se aleja a lo más uno o dos pasos de lo que pintaste y vuelve, así no pierde el
    tiempo. Nunca deja el molde sin ningún «x» si tenía alguno."""
    if cantidad <= 0 or rng.random() >= cantidad:
        return molde
    m = list((molde or "").ljust(16, "-")[:16])
    for _ in range(2 if cantidad >= 0.66 else 1):
        # Los pasos del bombo (1, 2, 3, 4) no mutan: son el ancla que mantiene la
        # secuencia pegada al tiempo.
        i = rng.choice([k for k in range(16) if k % 4])
        opciones = [(c, p) for c, p in _pesos_paso(estilo, i) if c != m[i]]
        m[i] = _elegir_peso(rng, opciones)
    if "x" not in m and "x" in (molde or ""):
        m[molde.index("x")] = "x"
    return "".join(m)


def recorrer(recorrido, k, largo, seed):
    """Qué elemento (paso del patrón o nota del motivo) toca en la vuelta `k`.

    adelante: 0, 1, 2…; atrás: al revés; péndulo: va y vuelve sin repetir los
    extremos; azar: cada vuelta completa en otro orden (sin repetir dentro de la vuelta).
    """
    if largo <= 1:
        return 0
    if recorrido == "atras":
        return largo - 1 - k % largo
    if recorrido == "pendulo":
        n = 2 * largo - 2
        j = k % n
        return j if j < largo else n - j
    if recorrido == "azar":
        vuelta, j = divmod(k, largo)
        return _orden_azar(str(seed), vuelta, largo)[j]
    if recorrido == "pendulo_ext":   # va y vuelve repitiendo los extremos
        n = 2 * largo
        j = k % n
        return j if j < largo else n - 1 - j
    if recorrido == "azar_paso":     # cada paso al azar, nunca el mismo de recién (no se traba)
        vuelta, j = divmod(k, 64)
        return _azar_paso(str(seed), vuelta, largo)[j]
    if recorrido == "caminata":      # caminata: cada paso avanza, retrocede o se queda
        vuelta, j = divmod(k, largo)
        return _caminata(str(seed), vuelta, largo)[j]
    return k % largo


@lru_cache(maxsize=512)
def _azar_paso(seed, vuelta, largo):
    """64 pasos al azar: cada uno salta a cualquier otro paso (nunca se queda en el mismo)."""
    pos = 0 if vuelta == 0 else (_azar_paso(seed, vuelta - 1, largo)[-1] if vuelta < 64 else 0)
    out = []
    for j in range(64):
        pos = (pos + 1 + int(azar_fijo(f"{seed}:paso-azar:{vuelta}:{j}") * (largo - 1))) % largo
        out.append(pos)
    return tuple(out)


@lru_cache(maxsize=512)
def _caminata(seed, vuelta, largo):
    """Una vuelta de la caminata (largo pasos) que parte donde terminó la anterior."""
    pos = 0 if vuelta == 0 else (_caminata(seed, vuelta - 1, largo)[-1] if vuelta < 64 else 0)
    out = []
    for j in range(largo):
        if vuelta or j:
            u = azar_fijo(f"{seed}:caminata:{vuelta}:{j}")
            pos = (pos + (1 if u < 0.6 else -1 if u < 0.9 else 0)) % largo
        out.append(pos)
    return tuple(out)


@lru_cache(maxsize=4096)
def _orden_azar(seed, vuelta, largo):
    orden = list(range(largo))
    random.Random(f"{seed}:orden:{vuelta}").shuffle(orden)
    return tuple(orden)


# --- La seed también mueve el ritmo (0.137.0) ---
# Medido con 40 seeds: en la mayoría de los estilos y figuras el ritmo era siempre el mismo
# (psy chill, arpegio 3, ambient, ciclo y casi todas las figuras psy: un solo ritmo) y algunas
# figuras daban 5-8 versiones. Ahora, sobre el patrón del estilo, la seed decide qué
# semicorcheas calla o agrega (en cualquier lugar del compás, también en los tiempos), alguna
# octava, alguna nota de color y dónde van los acentos. Todo en la rejilla de semicorcheas.
# Las notas nuevas copian la nota de al lado (como un redoble del mismo riff); en las figuras
# de notas sostenidas o en tresillo no se agregan (se pisarían), solo se callan o cambian.
# La decisión es por lugar del compás: cada compás de la frase cambia igual (el motivo se
# reconoce) y la respuesta del estilo sigue siendo la suya.
COLOR_SEED = {0: 1.5, 1: 2.0, 2: 3.0, 3: 2.0, 4: 2.5, -1: 3.0, 6: 1.0}   # grados de TRANSICIONES (la mutación los sigue)


# Desde 0.279.0 esta capa no deja agujeros fijos. Antes callaba 0-3 lugares del compás con un azar
# que no miraba el estilo: rolling, arpegio 3 y clásico salían con los mismos silencios para la
# misma seed, repetidos en cada compás (33 de 40 seeds). Ahora el azar es de cada estilo y:
# - una línea llena (LLENA notas o más por compás) no calla ni liga: cambia el largo de algunas
#   notas, y lo que se mueve compás a compás lo ponen los `gestos` de la frase;
# - las figuras del clásico con silencios propios conservan los suyos, sin otros encima;
# - los demás ritmos (galope, psy chill, psytrance, euclidiano…) siguen moviendo sus silencios.
LLENA = 13


def variar_seed(patron, seed, lento=False, estilo="", figura=""):
    if not patron:
        return patron
    rng = random.Random(f"varia:{estilo}:{seed}")
    pos = lambda i: i % 16
    suenan = [i for i, p in enumerate(patron) if p["suena"]]
    if len(suenan) < 2:
        return patron
    lugares = sorted({pos(i) for i in suenan})
    por_compas = len(suenan) / max(1, (len(patron) + 15) // 16)
    sostenidas = any(p.get("sostener") or p.get("retraso") for p in patron)
    llena = por_compas >= LLENA and not sostenidas
    quitar, agregar, octavas, colores = set(), set(), set(), {}
    largos = {}
    if llena or (por_compas >= 6 and not sostenidas):
        if rng.random() < 0.65:     # articulación: qué notas del ciclo van llenas y cuáles cortas
            ciclo = rng.choice((3, 4, 6, 8, 16))
            llenas = set(rng.sample(range(ciclo), max(1, round(ciclo * rng.choice((0.25, 0.4, 0.6))))))
            largos = {q: 1.7 if q % ciclo in llenas else 0.8 for q in range(16)}
    if por_compas >= 3 and estilo != "clasico" and (not llena or estilo == "psytrance"):
        k = min(len(lugares) - 1, rng.choice((0, 1, 1, 2, 2, 3)), max(1, int(por_compas * 0.4)))
        quitar = set(rng.sample(lugares, k))
    if not sostenidas and not llena and estilo != "galope":      # el galope es su silencio: no se rellena
        huecos = sorted({pos(i) for i in range(len(patron)) if not patron[i]["suena"]
                         and (patron[i - 1]["suena"] or patron[(i + 1) % len(patron)]["suena"])} - quitar)
        if huecos:
            agregar = set(rng.sample(huecos, min(len(huecos), rng.choice((0, 1, 1, 2, 2) if not lento else (0, 1)))))
    resto = [q for q in lugares if q not in quitar]
    if resto:
        octavas = set(rng.sample(resto, min(len(resto), rng.choice((0, 1, 1, 2)))))
        for q in rng.sample(resto, min(len(resto), rng.choice((0, 1, 1, 2)))):
            colores[q] = _elegir(rng, COLOR_SEED)
    acentos = None
    if rng.random() < 0.6 and resto + sorted(agregar):
        donde = resto + sorted(agregar)
        acentos = set(rng.sample(donde, min(len(donde), rng.choice((1, 2, 3)))))
    nuevo = []
    for i, p in enumerate(patron):
        q = dict(p)
        if q["suena"] and pos(i) in quitar:
            # Largas y ambient: la nota anterior se estira y no queda hueco. Espacio y piano: el silencio es su dibujo.
            if lento or figura in ("espacio", "piano"):
                q["suena"] = False
            q["cede"] = 0.35       # con la densidad al 100 % suena; al bajarla es de las primeras en irse
        elif not q["suena"] and pos(i) in agregar:
            vecina = patron[i - 1] if patron[i - 1]["suena"] else patron[(i + 1) % len(patron)]
            if vecina["suena"]:
                q = {k: v for k, v in vecina.items() if k not in ("fuente", "acento", "sostener", "retraso")}
                q.update(suena=True, acento=False, gate_mult=0.55, cede=0.3)
        if q["suena"]:
            if pos(i) in octavas:
                q["octava"] = 0 if q.get("octava", 0) > 0 else q.get("octava", 0) + 1
            if pos(i) in colores:
                q["grado"] = colores[pos(i)]
        if acentos is not None and q["suena"]:
            q["acento"] = pos(i) in acentos
        if q["suena"] and largos and "gate_mult" not in q:
            q["gate_mult"] = largos[pos(i)]
        nuevo.append(q)
    if not any(q["suena"] for q in nuevo):
        return patron
    return nuevo


# --- 100 % de densidad = la línea completa (0.280.0) ---
# En estos estilos suenan las 16 semicorcheas; los pasos que el estilo dejaba en silencio van sin acento
# y son los primeros en irse al bajar la densidad (`cede`, ver goa/fraseo.py). En los demás el ritmo es
# el estilo (galope, euclidiano, puntillo…): 100 % es su dibujo completo, sin huecos de más.
STRAIGHT = ("acido", "clasico")      # marbles tiene su propia perilla «Notas» (de fábrica, 100 %)


def completar(patron, estilo, figura=""):
    if not (estilo in STRAIGHT or (estilo == "psytrance" and figura == "octavas")):
        return patron
    if not any(p["suena"] for p in patron) or any(p.get(k) for p in patron for k in ("sostener", "retraso", "libre")):
        return patron
    nuevo = [dict(p) for p in patron]
    previo = next(p for p in reversed(patron) if p["suena"])
    for p, q in zip(patron, nuevo):
        if p["suena"]:
            previo = p
            continue
        if estilo != "acido":      # este ya trae su nota en los pasos callados
            q.update(grado=previo["grado"], octava=previo.get("octava", 0))
        q.update(suena=True, acento=False, slide=False, cede=0.5)
        if "pref_acento" in q:
            q.update(pref_acento=0.3, pref_slide=0.0)
        q.setdefault("gate_mult", 0.8)
    return nuevo


# --- Los gestos de la frase (0.279.0) ---
# Un patrón de un compás se repite igual, y todo lo que cae siempre en el mismo paso (un silencio, una
# nota larga) termina sonando monótono. La seed compone una frase de 8 compases sobre el motivo: el 1.º
# lo dice tal cual, después pasa algo distinto cada vez (otro gesto, en otro lugar) y los compases 4 y 8
# cierran con algo más grande. El motivo no cambia: cada gesto toca pocos pasos y dura un compás.
# `cantidad` (ajuste «gestos»): 0 = el compás se repite tal cual, 0.5 = el plan de la seed, 1 = más.
# Todo en semicorcheas (nada de fusas).
CON_GESTOS = ("rolling", "galope", "arpegio3", "clasico", "psytrance")
COMPASES_GESTOS = 8
# Cuántos gestos lleva cada compás de la frase, según el plan que saca la seed.
PLANES_GESTOS = ((0, 0, 1, 1, 0, 1, 0, 2), (0, 1, 0, 1, 0, 1, 1, 2), (0, 0, 0, 2, 0, 0, 1, 2), (0, 1, 1, 1, 0, 1, 1, 2),
                 (0, 0, 1, 2, 0, 1, 1, 1))
CHICOS = {"octava": 3, "vecina": 3, "acentos": 2, "corte": 2, "llena": 2, "corrido": 2, "relleno": 3}
GRANDES = {"giro": 4, "espejo": 3, "escalera": 3, "respiro": 2, "octava": 2, "corrido": 2}


def gestos(patron, seed, estilo, cantidad=0.5):
    """{(compás 0-7, paso 0-15): lo que cambia en ese paso} de la frase de esta seed."""
    if cantidad <= 0 or estilo not in CON_GESTOS or not patron or len(patron) % 16:
        return {}
    if any(p.get(k) for p in patron for k in ("libre", "sostener", "retraso", "semi")):
        return {}       # el lead y las figuras sostenidas o en tresillo ya traen su frase
    rng = random.Random(f"gestos:{estilo}:{seed}")
    n = len(patron)
    plan = rng.choice(PLANES_GESTOS)
    cambios, usados, lugares, respiros = {}, [], [], 0
    for c, cuantos in enumerate(plan):
        base = [patron[(c * 16 + i) % n] for i in range(16)]
        suena = [i for i in range(16) if base[i]["suena"]]
        ocupados = set()
        tirada = random.Random(f"gestos-n:{estilo}:{seed}:{c}").random()
        if cantidad < 0.5:
            cuantos = sum(1 for k in range(cuantos) if (tirada + k * 0.5) % 1 < cantidad * 2)
        elif c and tirada < (cantidad - 0.5) * 2:
            cuantos += 1
        for _ in range(cuantos):
            cierre = c % 4 == 3
            bolsa = dict(GRANDES if cierre else CHICOS)
            for g in usados[-3:]:
                bolsa.pop(g, None)          # no el mismo gesto dos veces seguidas
            if patron[0].get("de_tres"):    # estos rompen el ciclo de tres notas
                for g in ("vecina", "corrido", "espejo"):
                    bolsa.pop(g, None)
                bolsa = bolsa or {"acentos": 1}
            if respiros >= 2 or not cierre:
                bolsa.pop("respiro", None)
            if len(suena) == 16 or estilo == "galope":
                bolsa.pop("relleno", None)
            gesto = _elegir(rng, bolsa)
            largo = {"octava": rng.choice((1, 2, 3)), "vecina": 1, "acentos": 16, "corte": rng.choice((3, 4, 6)),
                     "llena": rng.choice((3, 4)), "corrido": rng.choice((4, 6)), "relleno": 1, "giro": rng.choice((4, 6, 8)),
                     "espejo": rng.choice((6, 8)), "escalera": rng.choice((3, 4)), "respiro": rng.choice((1, 2, 2, 3))}[gesto]
            if gesto == "acentos":
                inicio = 0
            elif gesto == "respiro":
                inicio = 16 - largo - rng.choice((0, 0, 1))
            elif gesto == "relleno":
                libres = [i for i in range(1, 16) if not base[i]["suena"] and base[i - 1]["suena"]]
                if not libres:
                    continue
                inicio = rng.choice(libres)
            else:
                # En un lugar que la frase no haya usado hace poco; los de cierre, en la segunda mitad.
                desde = 6 if cierre else 1
                posibles = [i for i in range(desde, 17 - largo) if base[i]["suena"] and i not in lugares[-4:]
                            and not ocupados & set(range(i, i + largo))]
                if not posibles:
                    continue
                inicio = rng.choice(posibles)
            pasos = [i for i in range(inicio, inicio + largo) if base[i]["suena"]]
            nuevo = {}
            if gesto == "octava":
                nuevo = {i: {"octava": 0 if base[i].get("octava", 0) > 0 else 1} for i in pasos}
            elif gesto == "vecina":
                nuevo = {i: {"grado": base[i]["grado"] + rng.choice((1, 1, -1, 2))} for i in pasos}
            elif gesto == "acentos":
                marca = rng.choice(({0, 3, 6, 9, 12, 14}, {0, 3, 6, 8, 11, 14}, {2, 5, 8, 11, 14}, {0, 5, 10, 13}))
                nuevo = {i: {"acento": i in marca} for i in suena}
            elif gesto in ("corte", "llena"):
                nuevo = {i: {"gate_mult": 0.5 if gesto == "corte" else 1.8} for i in pasos}
            elif gesto == "corrido":        # el motivo entra una o dos semicorcheas antes
                k = rng.choice((1, 2))
                nuevo = {i: {x: base[(i + k) % 16].get(x, 0) for x in ("grado", "octava")} for i in pasos if base[(i + k) % 16]["suena"]}
            elif gesto == "relleno":
                nuevo = {inicio: {**{x: v for x, v in base[inicio - 1].items() if x not in ("fuente", "sostener")}, "acento": False, "gate_mult": 0.6}}
            elif gesto == "giro":           # el mismo dibujo, uno a tres grados más arriba o abajo
                k = rng.choice((1, 2, 3, -1, -2))
                nuevo = {i: {"grado": base[i]["grado"] + k} for i in pasos}
            elif gesto == "espejo":         # el dibujo al revés
                for i, j in zip(pasos, reversed(pasos)):
                    nuevo[i] = {x: base[j].get(x, 0) for x in ("grado", "octava")}
            elif gesto == "escalera":       # sube o baja por grados y cae en la nota que sigue
                k, meta = rng.choice((1, -1)), patron[(c * 16 + inicio + largo) % n]
                nuevo = {i: {"grado": meta["grado"] - k * (inicio + largo - i), "octava": meta.get("octava", 0)} for i in pasos}
            elif gesto == "respiro":
                nuevo = {i: {"suena": False} for i in pasos}
                respiros += 1
            for i, x in nuevo.items():
                cambios.setdefault((c, i), {}).update(x)
            ocupados |= set(pasos) if gesto != "acentos" else set()
            usados.append(gesto)
            lugares.append(inicio)
    return cambios


def _sostenidas(patron):
    """Largas y ambient: cada nota dura hasta la siguiente (`hasta_otra`: el gate la acorta)."""
    suenan = [i for i, p in enumerate(patron) if p["suena"]]
    for i, j in zip(suenan, suenan[1:] + [suenan[0] + len(patron)] if suenan else ()):
        patron[i] = {k: v for k, v in patron[i].items() if k != "gate_mult"} | {"sostener": j - i, "hasta_otra": True}
    return patron


# --- Lo que decide la seed: ver goa/anclas.py ---


def generar(seed, estilo="rolling", largo=16, pedal=0.5, clasico_opciones=None, caracter="", inercia=0.0,
            estricto=False, marbles=None, arpegio="tres"):
    """Devuelve una lista de pasos: dict(suena, grado, acento).

    La posición rítmica (onbeat, offbeat...) no se aplica aquí sino al tocar,
    con el paso global, para que un patrón de 13 pasos siga en la grilla.
    «clasico» ignora `largo`: dura su frase (32 o 64 pasos).
    """
    if estilo == "roll":
        return roll_patron((clasico_opciones or {}).get("roll", ""))[0]
    if estilo == "psygoa":
        from . import psygoa   # los 14 especialistas del PsyGoaEngine v3.9 (goa/psygoa/)
        return psygoa.patron(seed, psygoa.opciones(clasico_opciones or {}))[0]
    if estilo == "goapsy":
        from . import goapsy   # Goa to Psytrance: moldes de línea y su variación por tipo (goa/goapsy.py)
        return goapsy.patron(seed, goapsy.opciones(clasico_opciones or {}))[0]
    if estilo == "acidotd3":
        from . import acidotd3   # Ácido TD-3: líneas de 303 por seed o desde una madre (goa/acidotd3.py)
        return acidotd3.patron(seed, acidotd3.opciones(clasico_opciones or {}))
    if estilo == "flauta":
        from . import flautas    # frases de flauta que respiran (goa/flautas.py)
        return flautas.patron(seed, flautas.opciones(clasico_opciones or {}))
    if estilo == "biblioteca":
        from . import biblioteca   # un loop de tus MIDIs (goa/biblioteca.py)
        return biblioteca.patron(seed, (clasico_opciones or {}).get("bib") or biblioteca.opciones({}))[0]
    if estilo in FRASEADOS:
        opciones = dict(clasico_opciones or {})
        opciones["familia"] = estilo
        patron = clasico(seed, pedal=pedal, **opciones)
        if any(p.get("libre") for p in patron):
            return patron   # el lead ya trae su fraseo de 16 compases: callar por lugar del compás le rompería la frase
        figura = figura_de(seed, opciones.get("figura", "auto"), estilo)
        return completar(variar_seed(patron, seed, estilo=estilo, figura=figura), estilo, figura)
    if estilo == "arpegio3" and arpegio != "variado":
        return _arpegio_de_tres(random.Random(f"patron:{seed}"), largo)
    if estilo in ("rolling", "galope", "psy_chill", "arpegio3", "largas", "ambient", "euclidiano"):
        lento = estilo in ("largas", "ambient")
        patron = variar_seed(_generar(seed, estilo, largo, pedal, caracter, inercia), seed, lento=lento, estilo=estilo)
        return _sostenidas(patron) if lento else patron
    patron = _generar(seed, estilo, largo, pedal, caracter, inercia, estricto, marbles)
    return patron if estricto and estilo == "acido" else completar(patron, estilo)   # el ácido estricto trae sus 13-14 notas


def _generar(seed, estilo, largo, pedal, caracter="", inercia=0.0, estricto=False, marbles=None):
    rng = random.Random(f"patron:{seed}")
    if estilo == "acido":
        return _acido(rng, largo, pedal, estricto)
    if estilo == "marbles":
        return _marbles(rng, largo, marbles or dict(MARBLES_DEFECTO))
    if estilo in ("rolling", "galope", "psy_chill"):
        return _motivo(rng, estilo, largo, pedal, caracter, inercia)
    if estilo == "arpegio3":
        return _arpegio(rng, largo)
    ritmo = _ritmo(estilo, largo, rng)
    if estilo == "largas":
        ritmo = _ritmo_largas(rng, largo)
    color = _color(rng) if estilo in ("largas", "ambient") else None
    patron = []
    anterior = 0
    previo = None   # la nota antes de `anterior` (para la inercia)
    for i, (suena, acento) in enumerate(ritmo):
        if estilo in ("largas", "ambient"):
            pesos = PESOS_AMBIENT if estilo == "ambient" else PESOS_LARGAS
            grado = 0 if i == 0 else _elegir(rng, {g: w * color.get(g, 1.0) for g, w in pesos.items()})
            if i and suena and grado not in (0, 7) and rng.random() < 0.3:
                patron.append({"suena": suena, "grado": grado, "acento": acento, "slide": False, "octava": 1})
                continue
        elif i == 0:
            grado = 0
        else:
            grado = _siguiente_grado(rng, anterior, pedal, caracter, previo, inercia)
        if suena:
            if i:
                previo = anterior
            anterior = grado
        patron.append({"suena": suena, "grado": grado, "acento": acento, "slide": False, "octava": 0})
    if color:
        suenan = [p for p in patron if p["suena"]]
        if len(suenan) > 1 and all(p["grado"] == 0 and not p["octava"] for p in suenan):
            suenan[-1]["grado"] = max(color, key=color.get)   # nunca solo raíz: el color de esta seed
    return patron


# --- La seed arma un motivo (0.125.0) ---
# Antes, en rolling, galope y psy chill la seed solo cambiaba notas sueltas sobre un ritmo
# fijo: con el pedal, la mitad volvía a la raíz y las seeds sonaban parecidas. Ahora la seed
# elige un motivo corto (3 a 8 notas) que se repite sobre el ritmo del estilo (con 3 o 5 notas
# sobre un ritmo de 4 se corre y hace un gancho largo), su registro (octavas), su contorno,
# dónde cae el acento y una respuesta al final del compás. El ritmo base
# del estilo no cambia: rolling sigue siendo rolling.
LARGOS_MOTIVO = {3: 3.0, 4: 2.0, 5: 2.5, 6: 2.0, 8: 1.5}
CONTORNOS = ("libre", "sube", "baja", "ola")
# Cuánto sube cada grado en el contorno (para «sube», «baja» y «ola»).
_ALTURA = {-1: -1, 0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 6: 6, 7: 7}


def _motivo_notas(rng, n, pedal, caracter, inercia, contorno):
    notas, anterior, previo = [0], 0, None
    for k in range(1, n):
        pedal_k = pedal * (0.35 if contorno != "libre" else 0.5)   # el motivo ya empieza y vuelve a la raíz al repetirse
        if contorno == "libre":
            g = _siguiente_grado(rng, anterior, pedal_k, caracter, previo, inercia)
        else:
            # Varias candidatas y se queda con la que mejor sigue el contorno.
            cand = [_siguiente_grado(rng, anterior, pedal_k, caracter, previo, inercia) for _ in range(3)]
            fase = k / max(1, n - 1)
            if contorno == "sube":
                meta = 7 * fase
            elif contorno == "baja":
                meta = 7 * (1 - fase)
            else:
                meta = 3.5 - 3.5 * math.cos(fase * 2 * math.pi)
            g = min(cand, key=lambda c: abs(_ALTURA.get(c, c) - meta))
        previo, anterior = anterior, g
        notas.append(g)
    return notas


def _motivo(rng, estilo, largo, pedal, caracter, inercia):
    ritmo = _ritmo(estilo, largo, rng)
    n = _elegir(rng, LARGOS_MOTIVO)
    contorno = rng.choice(CONTORNOS)
    # Un motivo con al menos dos notas que no son la raíz (si el pedal no pide casi todo raíz):
    # si no, todas las seeds suenan a «raíz, raíz, ♭2, raíz».
    for _ in range(8):
        notas = _motivo_notas(rng, n, pedal, caracter, inercia, contorno)
        if pedal >= 0.8 or len({g for g in notas if g != 0}) >= 2:
            break
    saltos = rng.choice((0.0, 0.0, 0.2, 0.35))           # octavas arriba en el motivo
    octavas = [1 if g not in (0, -1) and rng.random() < saltos else 0 for g in notas]
    if rng.random() < 0.3:                                  # o la raíz de arriba como respuesta
        k = rng.randrange(1, n)
        notas[k], octavas[k] = 0, 1
    # Respuesta: el final del compás con otras notas (la mitad de las seeds).
    respuesta = None
    if rng.random() < 0.5:
        for _ in range(8):
            respuesta = _motivo_notas(rng, 3, pedal, caracter, inercia, rng.choice(CONTORNOS))
            if any(g != 0 for g in respuesta[1:]):
                break
        respuesta = respuesta[1:] + respuesta[:1]   # la respuesta no empieza en la raíz
    # Acento: el del estilo o en el comienzo del motivo.
    acento_motivo = rng.random() < 0.4
    patron, k = [], 0
    inicio_respuesta = largo - 4 if largo >= 12 else largo
    for i, (suena, acento) in enumerate(ritmo):
        if i >= inicio_respuesta and respuesta:
            j = k % 3
            grado, octava = respuesta[j], 0
        else:
            grado, octava = notas[k % n], octavas[k % n]
        if acento_motivo:
            acento = suena and k % n == 0
        patron.append({"suena": suena, "grado": grado, "acento": acento, "slide": False, "octava": octava})
        if suena:
            k += 1
    return patron


# Arpegios: la seed elige la forma del acorde, cuántas notas, la dirección y la octava.
FORMAS_ARPEGIO = ((0, 2, 4), (0, 4, 7), (0, 2, 4, 7), (0, 4, 6), (0, 1, 4), (0, 3, 4), (0, 2, 6), (-1, 0, 4))


def _arpegio(rng, largo):
    forma = list(rng.choice(FORMAS_ARPEGIO))
    direccion = rng.choice(("sube", "sube", "baja", "va_y_vuelve", "salta"))
    if direccion == "baja":
        forma = forma[::-1]
    elif direccion == "va_y_vuelve" and len(forma) > 2:
        forma = forma + forma[-2:0:-1]
    elif direccion == "salta":
        forma = forma[::2] + forma[1::2]
    octava_arriba = rng.random() < 0.35           # la última nota del ciclo, una octava arriba
    ciclo = len(forma)
    acento_cada = rng.choice((ciclo, 3, 4))
    patron = []
    for i in range(largo):
        k = i % ciclo
        grado = forma[k]
        octava = 1 if octava_arriba and k == ciclo - 1 and grado not in (7,) else 0
        patron.append({"suena": True, "grado": grado, "acento": i % acento_cada == 0, "slide": False, "octava": octava})
    return patron


# El arpegio de tres (0.301.0): lo que define al estilo es un ciclo de TRES notas corriendo contra el 4/4. Hasta la
# 0.124 era eso; desde la 0.125 la seed sacaba también ciclos de 4 y 6 y le cambiaba notas sueltas, y a los tres pasos
# la nota volvía 41 % de las veces en vez de 82 %. El usuario prefirió el de antes. La primera tirada es la misma de la
# 0.124: la mitad de las seeds da exactamente aquel arpegio; las demás varían sin salir de tres notas.
COLOR_DE_TRES = {(0, 2, 4): ((0, 2, 7), (0, 2, 6)), (0, 4, 7): ((0, 4, 6), (0, 3, 7))}


def _arpegio_de_tres(rng, largo):
    forma = (0, 2, 4) if rng.random() < 0.5 else (0, 4, 7)
    if rng.random() >= 0.5:                    # la otra mitad: baja, entra por otra nota o lleva una nota de color
        baja, entra, color = rng.choice(((1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (1, 0, 1), (0, 1, 1)))
        if color:
            forma = rng.choice(COLOR_DE_TRES[forma])
        if baja:
            forma = forma[::-1]
        if entra:
            k = rng.choice((1, 2))
            forma = forma[k:] + forma[:k]
    larga = rng.randrange(3) if rng.random() < 0.5 else None     # cuál de las tres canta
    return [{"suena": True, "grado": forma[i % 3], "acento": i % 3 == 0, "slide": False, "octava": 0, "de_tres": True,
             **({} if larga is None else {"gate_mult": 1.7 if i % 3 == larga else 0.8})} for i in range(largo)]


def _ritmo_largas(rng, largo):
    """Notas largas: de 2 a 4 golpes desde el uno, repartidos según la seed."""
    golpes = max(1, round(largo * rng.choice((2, 3, 3, 4)) / 16))
    patron = euclidiano(golpes, largo, 0)
    if golpes > 1 and rng.random() < 0.5:   # corre los de después del uno un paso
        resto = [i for i, x in enumerate(patron) if x and i]
        patron = [False] * largo
        patron[0] = True
        for i in resto:
            patron[min(largo - 1, i + rng.choice((-1, 1)))] = True
    primero = patron.index(True)
    return [(x, i == primero) for i, x in enumerate(patron)]


def _color(rng):
    """Qué colores prefiere esta seed en las notas largas: tercera, ♭2, séptima o cuarta."""
    return {rng.choice((2, 1, 6, 3)): 5.0, rng.choice((4, 7)): 2.0, 0: rng.choice((0.8, 0.3))}


# Operadores de variación del motivo (Phosphene, desde la «variación en desarrollo» de
# Schoenberg): se aplican al tocar, en el último compás de cada frase.
OPERADORES = ("corrido", "abierto", "octavas")


def operar(op, p, paso, azar):
    """El paso `p` transformado por el operador. «corrido» ya llega con el paso anterior del
    patrón (el motivo entra una semicorchea tarde); «abierto» abre los intervalos desde la
    raíz sin cambiar el contorno (función creciente); «octavas» sube una octava la mitad de
    las semicorcheas débiles que suenan."""
    if op == "abierto" and p.get("grado"):
        g = p["grado"]
        return dict(p, grado=g + (g // 2 if g > 0 else -((-g) // 2)))
    if op == "octavas" and paso % 2 == 1 and p.get("suena") and azar < 0.5:
        return dict(p, octava=p.get("octava", 0) + 1)
    return p


# --- Marbles (Mutable Instruments, Émilie Gillet; MIT, ver docs/TERCEROS.md) ---
# La sección X de Marbles: cada nota es un valor al azar con forma de distribución beta
# (DISPERSIÓN = qué tan ancha, SESGO = hacia el grave o el agudo; en los extremos, una nota fija
# o dos notas que se turnan) pasado por un cuantizador que, al subir PASOS, deja solo las notas
# más importantes de la escala. Marbles interpola tablas de la beta inversa; aquí se interpolan
# sus mismos parámetros (ν y μ) y se toma la beta de random (mismo resultado con la misma seed).
MARBLES_NU = tuple(2 ** e for e in (9, 5, 3, 2.5, 2, 1.5, 1, 0.5, -1))   # de angosta a ancha
MARBLES_MU = (0.05, 0.125, 0.25, 0.375, 0.5)                              # sesgo (hasta el medio)
MARBLES_UMBRALES = (0, 16, 32, 64, 128, 192, 255)
# Peso de cada grado de la escala (como los pesos de las escalas de Marbles, con el ♭2 del psy
# más alto que en su menor): tónica, 5.ª, 3.ª y 7.ª, ♭2, 4.ª y 6.ª.
MARBLES_PESOS = {0: 255, 4: 192, 2: 128, 6: 128, 1: 96, 3: 64, 5: 32}
MARBLES_RANGO = 7          # grados hacia cada lado de la raíz (una octava)
MARBLES_DEFECTO = {"dispersion": 0.5, "sesgo": 0.5, "pasos": 0.6, "notas": 1.0}


def marbles_parametros(dispersion, sesgo):
    """(α, β, dar vuelta) de la beta, con el mismo mapa de Marbles (lookup_tables.py)."""
    vuelta = sesgo > 0.5
    b = 1.0 - sesgo if vuelta else sesgo
    xs = max(0.0, min(1.0, dispersion)) * (len(MARBLES_NU) - 1)
    i = min(int(xs), len(MARBLES_NU) - 2)
    f = xs - i
    nu = 2 ** (math.log2(MARBLES_NU[i]) * (1 - f) + math.log2(MARBLES_NU[i + 1]) * f)
    xm = b * 2 * (len(MARBLES_MU) - 1)
    j = min(int(xm), len(MARBLES_MU) - 2)
    g = xm - j
    mu = MARBLES_MU[j] * (1 - g) + MARBLES_MU[j + 1] * g
    error = math.exp(-(math.log2(nu) - 1) ** 2 / 20.0)
    mu_c = 0.5 * (2 * mu) ** (1 / (1 + 3.0 * error))
    return mu_c * nu, (1 - mu_c) * nu, vuelta


def marbles_valor(rng, dispersion, sesgo):
    """Un valor entre 0 y 1 como la salida X de Marbles (output_channel.cc)."""
    u = rng.random()
    alfa, beta, vuelta = marbles_parametros(dispersion, sesgo)
    valor = rng.betavariate(max(alfa, 1e-3), max(beta, 1e-3))
    if vuelta:
        valor = 1.0 - valor
    degenerada = max(0.0, min(1.0, 1.25 - dispersion * 25.0))      # casi cero: una nota fija
    bernoulli = max(0.0, min(1.0, dispersion * 25.0 - 23.75))      # al máximo: dos notas
    valor += degenerada * (sesgo - valor)
    valor += bernoulli * ((0.999999 if u >= 1.0 - sesgo else 0.0) - valor)
    return valor


def marbles_grados(pasos):
    """Los grados que deja el cuantizador: de 50 % para abajo, todos (con más deslices);
    de ahí para arriba cada vez menos, hasta quedar solo la tónica (quantizer.cc)."""
    if pasos <= 0.5:
        return sorted(MARBLES_PESOS)
    nivel = min(len(MARBLES_UMBRALES) - 1, int((pasos - 0.5) * 2 * len(MARBLES_UMBRALES)))
    return sorted(g for g, w in MARBLES_PESOS.items() if w >= MARBLES_UMBRALES[nivel])


def marbles_grado(rng, op):
    """(grado, octava) de una nota nueva."""
    x = (marbles_valor(rng, op["dispersion"], op["sesgo"]) - 0.5) * 2 * MARBLES_RANGO
    permitidos = marbles_grados(op["pasos"])
    candidatos = [g + 7 * o for o in (-2, -1, 0, 1, 2) for g in permitidos]
    elegido = min(candidatos, key=lambda c: (abs(c - x), c))
    return elegido % 7, elegido // 7


def marbles_opciones(cfg):
    return {k: max(0.0, min(1.0, float(cfg.get(f"marbles_{k}", v)))) for k, v in MARBLES_DEFECTO.items()}


def _marbles(rng, largo, op):
    """Patrón del estilo Marbles: cada semicorchea suena con probabilidad «notas» (la sección T
    en modo moneda) y lleva una nota de la sección X. Con PASOS bajo, más deslices."""
    slide = 1.0 + max(0.0, 0.5 - op["pasos"]) * 6.0
    patron = []
    for i in range(largo):
        grado, octava = marbles_grado(rng, op)
        suena = rng.random() < op["notas"] or i == 0
        p = _paso(grado, octava, suena)
        p["pref_acento"], p["pref_slide"] = 1.0, slide
        patron.append(p)
    return patron


def mutar_marbles(patron, seed, compas, probabilidad, op, audibles=None):
    """Mutación del estilo Marbles: las notas que cambian sacan otra de la misma distribución."""
    rng = random.Random(f"{seed}:marbles-mutar:{compas}")
    nuevo = [dict(p) for p in patron]
    for i, p in enumerate(nuevo):
        if p["suena"] and (audibles is None or i in audibles) and rng.random() < probabilidad:
            p["grado"], p["octava"] = marbles_grado(rng, op)
    return nuevo


# --- Canon (idea de Fugue Machine: varios cabezales leyendo la misma melodía) ---
VELOCIDADES_CANON = ("media", "igual", "doble")


def paso_canon(paso, retraso, velocidad):
    """El paso de la secuencia original que lee el canon en este paso (o None: silencio).
    Media velocidad: cada nota dura el doble (lee en los pasos pares); doble: salta una."""
    k = paso - retraso
    if k < 0:
        return None
    if velocidad == "media":
        return k // 2 if k % 2 == 0 else None
    if velocidad == "doble":
        return 2 * k
    return k


def nota_canon(p, transporte=0, inversion=False):
    """La nota del original, invertida desde la raíz (espejo) y corrida en grados."""
    if not p.get("suena"):
        return p
    g = p.get("grado", 0) + 7 * p.get("octava", 0)
    g = (-g if inversion else g) + transporte
    return dict(p, grado=g % 7, octava=g // 7)


# --- Polimetría por parámetro (idea de Kria, monome) ---
# El ritmo (qué pasos suenan) y la melodía (qué notas) del patrón con largos propios, que se
# corren uno contra otro. La melodía puede avanzar con cada nota que suena (como la opción de
# Kria «el reloj avanza la nota solo cuando hay golpe») o con cada paso.
AVANCES_POLI = ("nota", "paso")


def paso_poli(patron, paso, largo_ritmo, largo_notas, avance="nota"):
    """(paso del ritmo, paso de la melodía) del patrón que mandan en este paso."""
    n = len(patron)
    largo_ritmo = max(1, largo_ritmo)
    largo_notas = max(1, largo_notas)
    r = paso % largo_ritmo
    if avance == "paso":
        return r % n, (paso % largo_notas) % n
    suenan_vuelta = [k for k in range(largo_ritmo) if patron[k % n]["suena"]]
    if not suenan_vuelta:
        return r % n, r % n
    antes = (paso // largo_ritmo) * len(suenan_vuelta) + sum(1 for k in suenan_vuelta if k < r)
    melodia = [k for k in range(n) if patron[k]["suena"]] or list(range(n))
    return r % n, melodia[(antes % largo_notas) % len(melodia)]


QUE_DEJAVU = ("ambos", "notas", "ritmo")


def variante_dejavu(base, seed, k, cambio, que="ambos", pedal=0.5, fraseado=False, posicion="todos",
                    ritmo_base=None, caracter="", inercia=0.0, marbles=None):
    """La variante número k de un patrón para el Déjà vu (0 = el patrón tal cual).
    `que` elige qué cambia en el material nuevo: las notas, el ritmo o los dos (lo otro
    queda trabado). `cambio` = cuánto se aleja del patrón (0-1)."""
    if k == 0 or cambio <= 0:
        return base
    semilla = f"{seed}~dejavu"
    nuevo = base
    if que in ("ambos", "notas"):
        if fraseado:
            nuevo = mutar_clasico(nuevo, semilla, k, cambio)
        elif marbles is not None:
            nuevo = mutar_marbles(nuevo, semilla, k, cambio, marbles)
        else:
            nuevo = mutar(nuevo, semilla, k, cambio, pedal, None, caracter, inercia)
    if que in ("ambos", "ritmo") and ritmo_base is not None and len(nuevo) == len(ritmo_base):
        nuevo = mutar_ritmo(nuevo, semilla, k, cambio, posicion, ritmo_base)
    return nuevo


def extras(seed, largo, estilo=""):
    """Valores al azar fijos por paso, uno por cada control de afinación.

    Como cada paso tiene su número fijo, subir la densidad (o los slides,
    o los saltos) agrega notas sin cambiar las que ya estaban: ideal para
    subir la intensidad de a poco en un rise.
    """
    rng = random.Random(f"extras:{seed}")
    largo = max(largo, 16)  # el ácido referencia pasos de su compás de 16
    # Qué notas quita la densidad: propio de cada estilo (si no, al bajarla todos quedaban con los mismos huecos).
    quita = random.Random(f"densidad:{estilo}:{seed}")
    return [{"densidad": quita.random(), "slide": rng.random(), "acento": rng.random(),
             "salto": rng.random(), "direccion": 1 if rng.random() < 0.7 else -1,
             "repeticion": rng.random(), "larga": rng.random()} for _ in range(largo)]


def mutar_ritmo(patron, seed, compas, probabilidad, posicion, ritmo_base):
    """Mutación de ritmo: mueve una nota a un lugar vecino, agrega o quita una, o
    devuelve un lugar a como estaba. Determinista por seed y compás.

    Respeta dónde caen las notas (offbeat no pasa al bombo) y no se aleja demasiado
    de la cantidad de notas original: entre la mitad y una vez y media."""
    if probabilidad <= 0 or not patron:
        return patron
    rng = random.Random(f"ritmo:{seed}:{compas}")
    veces = (1 if rng.random() < probabilidad else 0) + (1 if rng.random() < probabilidad - 0.5 else 0)
    if not veces:
        return patron
    largo = len(patron)
    # Con largo múltiplo de 4 cada paso cae siempre en el mismo lugar del compás;
    # con 13, 11 o 7 va girando, así que cualquier paso suena en algún momento.
    valido = (lambda i: pasa_posicion(posicion, i)) if largo % 4 == 0 else (lambda i: True)
    nuevo = [dict(p) for p in patron]
    originales = max(1, sum(1 for i, b in enumerate(ritmo_base) if b and valido(i)))
    for _ in range(veces):
        notas = [i for i, p in enumerate(nuevo) if p["suena"] and valido(i)]
        vacios = [i for i, p in enumerate(nuevo) if not p["suena"] and valido(i)]
        distintos = [i for i in range(largo) if bool(nuevo[i]["suena"]) != bool(ritmo_base[i]) and valido(i)]
        vecinos = lambda i: [j % largo for j in (i - 1, i + 1, i - 2, i + 2)]  # noqa: E731
        ops = []
        if any(not nuevo[j]["suena"] and valido(j) for i in notas for j in vecinos(i)):
            ops += ["mover"] * 3
        if vacios and len(notas) < originales * 1.5:
            ops += ["agregar"] * 2
        if len(notas) > max(1, originales * 0.5):
            ops += ["quitar"] * 2
        # «Volver» que quitaría una nota respeta el mismo piso que «quitar» (con un ritmo libre,
        # como el de Marbles, podía dejar la secuencia muda).
        distintos = [i for i in distintos if ritmo_base[i] or len(notas) > max(1, originales * 0.5)]
        if distintos:
            ops += ["volver"]
        if not ops:
            break
        op = rng.choice(ops)
        silencio = lambda p: dict(p, suena=False, acento=False, slide=False)  # noqa: E731
        if op == "mover":
            origenes = [i for i in notas if any(not nuevo[j]["suena"] and valido(j) for j in vecinos(i))]
            i = rng.choice(origenes)
            j = rng.choice([j for j in vecinos(i) if not nuevo[j]["suena"] and valido(j)])
            nota = dict(nuevo[i])
            nota.pop("fuente", None)  # la densidad sigue al lugar nuevo
            nuevo[j], nuevo[i] = nota, silencio(nuevo[i])
        elif op == "agregar":
            cerca = [j for j in vacios if any(nuevo[k]["suena"] for k in vecinos(j))] or vacios
            j = rng.choice(cerca)
            modelo = next((nuevo[k] for k in vecinos(j) if nuevo[k]["suena"]), None)
            nota = dict(modelo or nuevo[j], suena=True, acento=False, slide=False)
            nota["grado"] = modelo["grado"] if modelo and rng.random() < 0.5 else 0
            nota.pop("fuente", None)
            nuevo[j] = nota
        elif op == "quitar":
            i = rng.choice(notas)
            nuevo[i] = silencio(nuevo[i])
        else:  # volver: un lugar vuelve al ritmo original
            i = rng.choice(distintos)
            if ritmo_base[i]:
                nuevo[i] = dict(nuevo[i], suena=True, grado=nuevo[i].get("grado", 0))
                nuevo[i].pop("fuente", None)
            else:
                nuevo[i] = silencio(nuevo[i])
    if any(p.get("hasta_otra") for p in patron):
        return _sostenidas(nuevo)       # largas y ambient: al mover una nota, la de antes llega igual hasta la que sigue
    return nuevo


def mutar(patron, seed, compas, probabilidad, pedal=0.5, audibles=None, caracter="", inercia=0.0):
    """Evolución tipo Turing Machine, determinista para cada seed y compás. `audibles`
    (opcional): los pasos que deja pasar el filtro de notas; el cambio garantizado cae
    en uno de ellos, para que la mutación se oiga."""
    if probabilidad <= 0:
        return patron
    rng = random.Random(f"mutacion:{seed}:{compas}")
    nuevo = [dict(p) for p in patron]
    if patron and patron[0].get("de_tres"):
        # El arpegio de tres cambia una de sus notas en todo el ciclo (dos, si muta mucho): sigue siendo de tres.
        ciclo = [p["grado"] for p in patron[:3]]
        for _ in range(2 if probabilidad >= 0.6 else 1):
            movibles = [j for j, g in enumerate(ciclo) if g % 7 or sum(x % 7 == 0 for x in ciclo) > 1]   # una raíz queda siempre
            j = rng.choice(movibles or [len(ciclo) - 1])
            ciclo[j] = rng.choice([g for g in (0, 1, 2, 3, 4, 6, 7) if g not in ciclo and g not in [p["grado"] for p in patron[:3]]])
        for i, paso in enumerate(nuevo):
            paso["grado"] = ciclo[i % 3]
        return nuevo
    for i, paso in enumerate(nuevo):
        if paso["suena"] and rng.random() < probabilidad:
            anterior = nuevo[i - 1]["grado"] if i > 0 else 0
            previo = nuevo[i - 2]["grado"] if i > 1 else None
            paso["grado"] = _siguiente_grado(rng, anterior, pedal, caracter, previo, inercia)
    sonando = [i for i, p in enumerate(nuevo) if p["suena"]]
    if audibles:
        sonando = [i for i in sonando if i in audibles] or sonando
    if sonando and pedal < 1 and all(nuevo[i]["grado"] == patron[i]["grado"] for i in sonando):
        # Cada mutación cambia al menos una nota. Sin esto, un patrón de pocas notas
        # con el pedal alto se quedaba pegado en la nota larga y dejaba de evolucionar.
        i = rng.choice(sonando)
        actual = nuevo[i]["grado"]
        anterior = nuevo[i - 1]["grado"] if i > 0 else 0
        for _ in range(12):
            g = _siguiente_grado(rng, anterior, pedal if actual != 0 else 0.0, caracter,
                                 nuevo[i - 2]["grado"] if i > 1 else None, inercia)
            if g != actual:
                nuevo[i]["grado"] = g
                break
    return nuevo


# --- Piano roll (estilo «roll»): las notas que escribiste o generaste en el editor ---------
# La app guarda en la secuencia `roll` (JSON): {"largo": pasos, "notas": [...], "variantes":
# [[...], ...], "cada": vueltas entre variante y variante, "lane": [64 valores 0-1 o None],
# "rot": rotación, "vel": "½", "x1" o "x2"}. Cada nota: p = paso, g = grado sobre la nota
# larga (0 = la raíz), l = largo en pasos, gt = largo dentro de su espacio (0-1, None = el gate
# de la secuencia), art = "" / "C" corta / "L" larga / "S" slide / "A" acento, v = fuerza (%),
# pr = probabilidad (%), cd = condición, ra = repeticiones dentro del paso, orn = ornamento,
# al = grados posibles (nota aleatoria), dw = "vez" o "vuelta" (cuándo se sortea).
CONDICIONES_ROLL = ("Siempre", "1:2", "2:2", "1:4", "4:4", "Primera", "No primera", "Fill", "Sin fill", "No anterior")
ORNAMENTOS_ROLL = ("Ninguno", "Mordente", "Gracia", "Desliz abajo", "Trino")
LARGO_ROLL_MAX = 128


def _roll_pasos(notas, largo, rot, vel, lane):
    largo = max(1, int(largo))
    f = 2 if vel == "½" else 0.5 if vel == "x2" else 1
    total = max(1, min(LARGO_ROLL_MAX, round(largo * f)))
    patron = [_paso(0, suena=False) for _ in range(total)]
    if lane:
        for i in range(total):
            v = lane[int(i / f) % len(lane)] if int(i / f) < len(lane) else None
            if v is not None and (f >= 1 or i == int(i / f) * f):
                patron[i]["cc"] = max(0, min(127, round(float(v) * 127)))
    for n in sorted(notas or [], key=lambda n: n.get("p", 0)):
        try:
            p0 = int(n.get("p", 0))
        except (TypeError, ValueError):
            continue
        if not 0 <= p0 < largo:
            continue
        if f < 1 and p0 % 2:
            continue   # al doble de velocidad, los pasos impares no caben en la rejilla
        i = (int(round(p0 * f)) - int(round(int(rot or 0) * f))) % total   # como el prototipo: el loop parte en el paso «rot»
        art = n.get("art", "") or ""
        g = int(n.get("g", 0))
        paso = {"suena": True, "grado": g, "acento": art == "A", "slide": art == "S", "octava": 0,
                "roll": max(1, round(float(n.get("l", 1)) * f))}
        gt = n.get("gt")
        paso["roll_gate"] = 0.28 if art == "C" else 0.98 if art == "L" else (None if gt is None else max(0.05, min(1.0, float(gt))))
        v = float(n.get("v", 100))
        if v != 100:
            paso["vel_mult"] = max(0.05, min(1.6, v / 100))
        pr = float(n.get("pr", 100))
        if pr < 100:
            paso["prob"] = max(0.0, pr) / 100
        cd = n.get("cd", "Siempre")
        if cd in CONDICIONES_ROLL and cd != "Siempre":
            paso["cond"] = cd
        ra = int(n.get("ra", 1) or 1)
        if ra > 1:
            paso["ratchet"] = max(1, min(4, ra))
        orn = n.get("orn", "Ninguno")
        if orn in ORNAMENTOS_ROLL and orn != "Ninguno":
            paso["orn"] = orn
        al = n.get("al")
        if al:
            paso["al"] = [int(x) for x in al][:16]
            paso["dw"] = "vuelta" if n.get("dw") == "vuelta" else "vez"
        if "cc" in patron[i]:
            paso["cc"] = patron[i]["cc"]
        patron[i] = paso
    # El largo de cada nota no pisa la siguiente.
    sonando = [k for k, q in enumerate(patron) if q["suena"]]
    for a, b in zip(sonando, sonando[1:] + [sonando[0] + total if sonando else 0]):
        patron[a]["roll"] = max(1, min(patron[a]["roll"], b - a))
    return patron


def roll_pulso(texto):
    """Semicorcheas que dura cada paso del editor: 2 a media velocidad («½»), si no 1."""
    try:
        d = json.loads(texto) if texto else {}
    except (TypeError, ValueError):
        d = {}
    return 2 if isinstance(d, dict) and d.get("vel") == "½" else 1


def roll_patron(texto):
    """El patrón del piano roll y sus variantes (cada `cada` vueltas suena la siguiente).
    Devuelve (patron, variantes, cada). Sin datos: un compás en silencio."""
    try:
        d = json.loads(texto) if texto else {}
    except (TypeError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    largo = max(1, min(64, int(d.get("largo", 16) or 16)))
    rot, vel, lane = d.get("rot", 0), d.get("vel", "x1"), d.get("lane")
    patron = _roll_pasos(d.get("notas", []), largo, rot, vel, lane)
    variantes = [_roll_pasos(v, largo, rot, vel, lane) for v in (d.get("variantes") or [])[:8] if isinstance(v, list)]
    return patron, variantes, max(0, int(d.get("cada", 0) or 0))
