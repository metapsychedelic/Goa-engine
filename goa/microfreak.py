"""El módulo de la MicroFreak: parches con seed, su movimiento, percusión, FX y librería.

No usa la matriz de modulación de Yantra (goa/modulacion.py): trabaja con los parámetros y la matriz de la propia
MicroFreak. Un parche es un objeto chico que se guarda en el clip (`clip.freak`), en un bloque de FX
(`arreglo.freak_fx`) o en la librería:

  {nombre, tipo, seed, aventura, osc, v: {clave: 0-100}, m: {"env>cut": -100..100}, mueve: [...], candados: [...],
   por_nota: {...}, golpes: {...}, fx: {...}}

Todo sale por USB con el comando de texto que ya trae el firmware 5.0 («synth param <id> <valor>», SysEx). Lo
manda goa/salida_freak.py en un hilo aparte y con una pausa entre mensajes: en ráfaga la máquina pierde algunos.
Los números de parámetro salen de github.com/gbryant/microfreak-emu (docs/FORMATS.md) y de
github.com/ThisFreakDoesntExist/ThisFirmwareDoesNotExist (issue 5).

  python3 -m pruebas.microfreak
"""
import json
import math
import os
import random
import tempfile
import threading

from .freak_clasicos import CLASICOS

COMPAS, PASO = 96, 6

# --- Parámetros: clave → (número, nombre, CC o None) ---------------------------------------------------------
PARAMS = {
    "wave": (0x001, "Wave", 10), "timbre": (0x003, "Timbre", 12), "shape": (0x005, "Shape", 13),
    "cut": (0x101, "Corte", 23), "reso": (0x102, "Resonancia", 83),
    "atk": (0x601, "Ataque", 105), "dec": (0x602, "Decay / release", 106), "sus": (0x603, "Sustain", 29),
    "rise": (0x201, "Cíclica: subida", 102), "fall": (0x203, "Cíclica: bajada", 103), "hold": (0x204, "Cíclica: hold", 28),
    "amount": (0x206, "Cíclica: cantidad", 24), "lforate": (0x502, "LFO: velocidad", 93), "glide": (0x300, "Glide", 5),
}
# Los que eligen entre opciones: clave → (número, [(nombre, valor)])
OPCIONES = {
    "filtro": (0x100, [("Pasa bajos", 0), ("Pasa banda", 16384), ("Pasa altos", 32767)]),
    "egmode": (0x200, [("Una vez", 0), ("Mientras dura", 16384), ("En ciclo", 32767)]),
    "lfoshape": (0x500, [("Seno", 0), ("Triángulo", 0x1999), ("Diente", 0x3333), ("Cuadrada", 0x4CCC), ("Azar", 0x6666), ("Azar suave", 0x7FFF)]),
}
OSC = 0x000
OSCILADORES = [  # clave, nombre, valor, (Wave, Timbre, Shape)
    ("basic", "Basic Waves", 1489, ("Morph", "Simetría", "Sub")), ("superw", "Superwave", 2979, ("Onda", "Desafinado", "Volumen")),
    ("wt", "Wavetable", 4468, ("Tabla", "Posición", "Chorus")), ("harmo", "Harmonic", 5958, ("Contenido", "Esculpir", "Chorus")),
    ("karplus", "KarplusStrong", 7447, ("Arco", "Posición", "Decay")), ("va", "V. Analog", 8936, ("Desafinado", "Forma", "Onda")),
    ("shaper", "Waveshaper", 10426, ("Onda", "Cantidad", "Asimetría")), ("fm", "Two Op. FM", 11915, ("Razón", "Cantidad", "Feedback")),
    ("formant", "Formant", 13405, ("Intervalo", "Formante", "Forma")), ("chords", "Chords", 14894, ("Tipo", "Inversión", "Onda")),
    ("modal", "Modal", 17873, ("Inarmonía", "Timbre", "Decay")), ("noise", "Noise", 19362, ("Tipo", "Rate", "Balance")),
    ("bass", "Bass", 22341, ("Saturación", "Plegado", "Ruido")), ("sawx", "SawX", 23831, ("SawMod", "Forma", "Ruido")),
    ("harm", "Harm", 25320, ("Apertura", "Rectificar", "Ruido")), ("wu", "WaveUser (tus tablas)", 26809, ("Tabla", "Posición", "Bits")),
]
# Los que tocan los samples guardados en la máquina (desde el firmware 5). Van aparte para que las seeds de antes den lo mismo.
GRANULARES = [
    ("sample", "Sample", 28299, ("Inicio", "Largo (al centro, nada; a la izquierda, al revés)", "Repetir")), ("scan", "Scan Grains", 29788, ("Velocidad", "Densidad", "Caos")),
    ("cloud", "Cloud Grains", 31278, ("Inicio", "Densidad", "Caos")), ("hit", "Hit Grains", 32767, ("Inicio", "Densidad", "Forma")),
]
DE_SINTESIS = [k for k, _n, _v, _m in OSCILADORES]
DE_SAMPLES = tuple(k for k, _n, _v, _m in GRANULARES)
OSC_VALOR = {k: v for k, _n, v, _m in OSCILADORES + GRANULARES}
SMP, LUGARES = 0x009, 128                   # el sample que tocan: 0-127, un lugar cada 258, como los osciladores
# El kit «Ritual» del usuario, en el orden en que va en la máquina (los audios no están en el repositorio).
SAMPLES = ("Canto agudo", "Canto grave", "Voces de montaña", "Coro místico A", "Coro místico B", "Garganta", "Aah", "Formantes", "Cristal", "Alien",
           "Tanpura", "Bansuri", "Cuerda", "Susurro (ella)", "Susurro (él)", "Respiración", "Fonemas", "Exhalación", "Murmullo", "Cueva", "Selva",
           "Tambor de agua", "Madera", "Metal")
CANTOS, NOTAS, SUSURROS, LUGAR_AIRE, GOLPES = (1, 2, 3, 4, 5), (6, 7, 8, 9, 10, 11, 12, 13), (14, 15, 16, 17, 18, 19), (20, 21), (22, 23, 24)
FUENTES = [("ceg", "Env. cíclica"), ("env", "Envolvente"), ("lfo", "LFO"), ("press", "Presión"), ("key", "Tecla / arp")]
DESTINOS = [("pitch", "Afinación"), ("wave", "Wave"), ("timbre", "Timbre"), ("cut", "Corte")]
# La matriz tiene además tres destinos asignables: el módulo los deja en cero (no los ofrece todavía).
MATRIZ = {f"{f}>{d}": ((10 + j) << 8) | i for i, (f, _a) in enumerate(FUENTES) for j, (d, _b) in enumerate(DESTINOS)}
MATRIZ_OTROS = [((10 + j) << 8) | i for j in (4, 5, 6) for i in range(5)]
VOLUMEN = 0x703                             # el volumen del parche (Preset Vol), después del filtro: siempre a tope
APAGADOS = (0x400, 0x409, 0x700)            # arpegiador, secuenciador y parafónico: el parche parte limpio
FORMAS = ("sube", "baja", "arco", "vaiven", "rampa", "cae", "azar")
GRUPOS = {"osc": ("osc",), "timbre": ("wave", "timbre", "shape"), "filtro": ("cut", "reso", "filtro"),
          "env": ("atk", "dec", "sus", "glide"), "ciclica": ("rise", "fall", "hold", "amount", "egmode"),
          "lfo": ("lforate", "lfoshape"), "matriz": ("m",), "mueve": ("mueve",)}
MODOS_FX = ("larga", "golpes", "golpe", "caida", "escala")
TIPOS = ("lead", "psico", "morph", "acido", "perc", "rise", "fx")
NOMBRES = {"lead": "Lead melódico", "psico": "Lead psicodélico", "morph": "Morph evolutivo", "acido": "Ácido / trip",
           "perc": "Percusión", "rise": "Rise", "fx": "FX"}
DE_FX = ("rise", "fx")
NEUTRO = {"wave": 0, "timbre": 0, "shape": 0, "cut": 60, "reso": 20, "atk": 0, "dec": 30, "sus": 50, "rise": 30, "fall": 30,
          "hold": 0, "amount": 100, "lforate": 20, "glide": 0, "filtro": 0, "egmode": 0, "lfoshape": 0}

# --- Recetas: de aquí sale la variedad. La seed elige primero la receta (oscilador, filtro, rutas y movimiento) y
# después los valores dentro de sus rangos. R(a, b) es un rango; un número, un valor fijo.
R = lambda a, b: (a, b)   # noqa: E731
_FILTROS_LEAD = [  # gestos de filtro que respetan el compás
    [("cut", 0, 20, "arco", 8)], [("cut", 0, 24, "arco", 4)], [("cut", -6, 18, "rampa", 1)],
    [("cut", -8, 20, "cae", 0.5)], [("cut", -4, 22, "sube", 8)], [("cut", -8, 14, "rampa", 0.5), ("reso", 0, 12, "arco", 4)],
    [("cut", 16, -4, "vaiven", 2)],
]
RECETAS = {
    "lead": [
        {"osc": ("superw", "va"), "v": {"wave": R(0, 14), "timbre": R(16, 38), "shape": R(62, 85), "cut": R(40, 56), "reso": R(24, 46), "dec": R(28, 44), "sus": R(20, 50)},
         "m": [("env>cut", 12, 30), ("lfo>timbre", 3, 10), ("key>cut", 5, 18)], "mueve": [("timbre", 0, 14, "vaiven", 4)]},
        {"osc": ("sawx", "bass", "basic"), "v": {"wave": R(20, 65), "timbre": R(5, 40), "shape": R(0, 18), "cut": R(38, 54), "reso": R(28, 52), "dec": R(24, 40), "sus": R(12, 42)},
         "m": [("env>cut", 18, 36), ("env>wave", 6, 20), ("key>cut", 5, 18)], "mueve": [("wave", 0, 22, "arco", 8)]},
        {"osc": ("wu",), "tabla": (9, 16), "v": {"timbre": R(15, 55), "shape": 0, "cut": R(44, 60), "reso": R(24, 46), "dec": R(28, 42), "sus": R(18, 45)},
         "m": [("env>cut", 14, 28), ("env>timbre", 5, 16), ("lfo>timbre", 2, 8)], "mueve": [("timbre", 0, 32, "arco", 8)]},
        {"osc": ("harmo", "wt"), "v": {"wave": R(15, 80), "timbre": R(15, 60), "shape": R(0, 40), "cut": R(44, 62), "reso": R(24, 48), "dec": R(28, 44), "sus": R(18, 45)},
         "m": [("env>cut", 14, 28), ("env>timbre", 8, 22), ("lfo>wave", 2, 8)], "mueve": [("timbre", 0, 28, "vaiven", 8)]},
        {"osc": ("shaper", "fm"), "v": {"wave": R(10, 50), "timbre": R(8, 40), "shape": R(5, 45), "cut": R(40, 58), "reso": R(26, 50), "dec": R(26, 40), "sus": R(10, 35)},
         "m": [("env>cut", 18, 34), ("env>timbre", 12, 34)], "mueve": [("timbre", 0, 24, "arco", 4)]},
    ],
    "psico": [
        {"osc": ("superw",), "v": {"wave": R(0, 20), "timbre": R(12, 34), "shape": R(70, 88), "cut": R(38, 50), "reso": R(42, 64), "dec": R(18, 32), "sus": R(5, 24), "lforate": R(30, 70)},
         "m": [("env>cut", 24, 46), ("env>timbre", 8, 26), ("lfo>timbre", 8, 30), ("ceg>wave", 8, 35)], "mueve": [("timbre", 0, 34, "arco", 4), ("wave", 0, 18, "sube", 8)]},
        {"osc": ("formant", "harmo"), "v": {"wave": R(15, 70), "timbre": R(20, 65), "shape": R(15, 75), "cut": R(44, 60), "reso": R(36, 58), "dec": R(28, 46), "sus": R(15, 35), "lforate": R(25, 60)},
         "m": [("env>cut", 20, 38), ("lfo>timbre", 15, 42), ("ceg>wave", 15, 42)], "mueve": [("timbre", 0, 30, "vaiven", 2), ("shape", 0, 25, "arco", 8)], "filtros": ("filtro", (0, 0, 1))},
        {"osc": ("wu",), "tabla": (9, 16), "v": {"timbre": R(10, 45), "shape": 0, "cut": R(42, 56), "reso": R(40, 60), "dec": R(20, 34), "sus": R(8, 26), "lforate": R(30, 65)},
         "m": [("env>cut", 22, 40), ("env>timbre", 12, 34), ("lfo>timbre", 8, 24), ("ceg>timbre", 8, 28)], "mueve": [("timbre", 0, 45, "arco", 4)]},
        {"osc": ("shaper", "fm", "sawx"), "v": {"wave": R(10, 70), "timbre": R(10, 45), "shape": R(10, 55), "cut": R(36, 52), "reso": R(42, 62), "dec": R(20, 34), "sus": R(5, 22), "lforate": R(30, 65)},
         "m": [("env>cut", 24, 42), ("env>timbre", 20, 45), ("lfo>wave", 8, 28), ("key>timbre", 8, 25)], "mueve": [("wave", 0, 35, "vaiven", 4)]},
    ],
    "morph": [
        {"osc": ("wu",), "tabla": (1, 8), "v": {"timbre": R(4, 22), "shape": 0, "cut": R(36, 50), "reso": R(28, 48), "atk": R(1, 12), "dec": R(42, 70), "sus": R(35, 70), "glide": R(6, 26), "lforate": R(10, 26)},
         "m": [("env>cut", 10, 26), ("lfo>timbre", 3, 12), ("ceg>cut", 3, 12)], "mueve": [("timbre", 0, 66, "arco", 8)]},
        {"osc": ("wt",), "v": {"wave": R(5, 95), "timbre": R(5, 25), "shape": R(0, 35), "cut": R(36, 50), "reso": R(28, 48), "atk": R(1, 12), "dec": R(42, 70), "sus": R(35, 70), "glide": R(6, 26), "lforate": R(10, 26)},
         "m": [("env>cut", 10, 26), ("lfo>timbre", 3, 12), ("ceg>cut", 3, 12)], "mueve": [("timbre", 0, 65, "arco", 16), ("shape", 0, 30, "sube", 16)]},
        {"osc": ("harmo", "formant", "harm"), "v": {"wave": R(10, 60), "timbre": R(10, 45), "shape": R(10, 50), "cut": R(38, 54), "reso": R(26, 46), "atk": R(2, 18), "dec": R(45, 75), "sus": R(40, 80), "glide": R(8, 30), "lforate": R(8, 22)},
         "m": [("env>cut", 8, 22), ("lfo>wave", 6, 20), ("ceg>timbre", 8, 28)], "mueve": [("wave", 0, 45, "arco", 16), ("timbre", 0, 30, "vaiven", 8)]},
        {"osc": ("modal", "karplus"), "v": {"wave": R(8, 50), "timbre": R(25, 65), "shape": R(50, 88), "cut": R(40, 58), "reso": R(20, 42), "atk": R(0, 8), "dec": R(55, 85), "sus": R(40, 80), "glide": R(0, 15), "lforate": R(6, 18)},
         "m": [("env>cut", 6, 20), ("lfo>timbre", 8, 24), ("ceg>wave", 6, 22)], "mueve": [("wave", 0, 40, "arco", 16), ("shape", 0, 12, "vaiven", 8)]},
    ],
    "acido": [
        {"osc": ("bass", "sawx"), "v": {"wave": R(15, 50), "timbre": R(15, 45), "shape": R(0, 30), "cut": R(24, 38), "reso": R(60, 80), "dec": R(16, 32), "sus": R(0, 8), "lforate": R(18, 45)},
         "m": [("env>cut", 34, 52), ("lfo>timbre", 6, 22)], "mueve": [("cut", 0, 20, "sube", 8)], "por_nota": {"wave": R(5, 65), "timbre": R(5, 70)}},
        {"osc": ("wt", "wu"), "tabla": (9, 16), "v": {"wave": R(10, 60), "timbre": R(5, 40), "shape": R(0, 25), "cut": R(26, 40), "reso": R(55, 76), "dec": R(18, 34), "sus": R(0, 10), "lforate": R(18, 45)},
         "m": [("env>cut", 30, 48), ("env>timbre", 10, 35), ("key>timbre", 8, 25)], "mueve": [("cut", 0, 18, "arco", 8)], "por_nota": {"timbre": R(0, 65)}},
        {"osc": ("fm", "shaper"), "v": {"wave": R(12, 55), "timbre": R(8, 40), "shape": R(5, 45), "cut": R(26, 42), "reso": R(52, 74), "dec": R(18, 34), "sus": R(0, 14), "lforate": R(25, 60)},
         "m": [("env>cut", 30, 46), ("env>timbre", 25, 50), ("lfo>wave", 5, 25)], "mueve": [("cut", 0, 22, "sube", 8)], "por_nota": {"wave": R(8, 90), "timbre": R(5, 60)}},
        {"osc": ("formant", "harmo"), "v": {"wave": R(20, 60), "timbre": R(25, 60), "shape": R(20, 60), "cut": R(36, 52), "reso": R(42, 62), "dec": R(30, 50), "sus": R(12, 36), "lforate": R(30, 60)},
         "m": [("env>cut", 20, 36), ("lfo>timbre", 25, 50), ("ceg>wave", 20, 45)], "mueve": [("cut", 0, 18, "arco", 4)], "por_nota": {"wave": R(12, 82), "shape": R(10, 80)}},
    ],
    "perc": [
        {"osc": ("modal",), "v": {"wave": R(15, 60), "timbre": R(25, 60), "shape": R(12, 40), "cut": R(44, 64), "reso": R(28, 48), "dec": R(11, 22), "sus": 0},
         "m": [("env>cut", 14, 32), ("env>pitch", 2, 8)], "mueve": []},
        {"osc": ("karplus",), "v": {"wave": R(0, 12), "timbre": R(25, 65), "shape": R(18, 42), "cut": R(42, 62), "reso": R(32, 52), "dec": R(11, 22), "sus": 0},
         "m": [("env>cut", 18, 36), ("env>pitch", 2, 9)], "mueve": []},
        {"osc": ("modal", "karplus"), "v": {"wave": R(8, 45), "timbre": R(30, 75), "shape": R(20, 50), "cut": R(50, 70), "reso": R(36, 58), "dec": R(9, 18), "sus": 0},
         "m": [("env>cut", 10, 28), ("env>pitch", 3, 10), ("env>timbre", 8, 30)], "mueve": [], "filtros": ("filtro", (0, 1, 1))},
    ],
    "rise": [
        {"osc": ("sawx", "superw"), "v": {"wave": R(5, 25), "timbre": R(25, 50), "shape": R(25, 60), "cut": R(24, 36), "reso": R(38, 58), "atk": R(20, 45), "dec": R(28, 42), "sus": 100, "glide": R(8, 50), "lforate": R(8, 18), "rise": R(50, 70), "fall": R(55, 72)},
         "m": [("lfo>wave", 15, 40), ("ceg>timbre", 20, 50), ("lfo>cut", 4, 12)], "mueve": [("cut", 0, 56, "sube", 0), ("lforate", 0, 58, "sube", 0), ("wave", 0, 65, "sube", 0)], "fx": ("larga", "golpes")},
        {"osc": ("wu", "wt"), "tabla": (1, 16), "v": {"wave": R(5, 95), "timbre": R(2, 12), "shape": 0, "cut": R(30, 42), "reso": R(34, 54), "atk": R(15, 40), "dec": R(28, 42), "sus": 100, "glide": R(0, 40), "lforate": R(8, 20)},
         "m": [("lfo>cut", 5, 14), ("lfo>timbre", 2, 8)], "mueve": [("cut", 0, 48, "sube", 0), ("timbre", 0, 85, "sube", 0), ("lforate", 0, 55, "sube", 0)], "fx": ("golpes", "escala", "larga")},
        {"osc": ("noise",), "v": {"wave": R(5, 80), "timbre": R(10, 40), "shape": R(15, 60), "cut": R(18, 32), "reso": R(48, 70), "atk": R(30, 55), "dec": R(24, 38), "sus": 100, "lforate": R(6, 16)},
         "m": [("lfo>cut", 6, 16), ("ceg>timbre", 20, 45), ("lfo>wave", 8, 25)], "mueve": [("cut", 0, 60, "sube", 0), ("lforate", 0, 62, "sube", 0), ("timbre", 0, 50, "sube", 0)], "fx": ("larga",), "filtros": ("filtro", (1, 1, 2))},
        {"osc": ("harm", "harmo", "formant"), "v": {"wave": R(5, 30), "timbre": R(15, 45), "shape": R(20, 55), "cut": R(30, 42), "reso": R(34, 52), "atk": R(20, 45), "dec": R(28, 42), "sus": 100, "glide": R(15, 60), "lforate": R(8, 18)},
         "m": [("lfo>wave", 12, 35), ("ceg>timbre", 15, 45)], "mueve": [("cut", 0, 48, "sube", 0), ("wave", 0, 60, "sube", 0), ("lforate", 0, 55, "sube", 0)], "fx": ("escala", "larga", "golpes")},
    ],
    "fx": [
        {"osc": ("sawx", "superw", "harm"), "v": {"wave": R(40, 80), "timbre": R(25, 70), "shape": R(25, 70), "cut": R(70, 90), "reso": R(30, 55), "atk": 0, "dec": R(45, 75), "sus": R(70, 100), "glide": R(60, 85), "lforate": R(45, 80)},
         "m": [("lfo>cut", 6, 18)], "mueve": [("cut", 0, -62, "sube", 0), ("lforate", 0, -45, "sube", 0)], "fx": ("caida",)},
        {"osc": ("noise",), "v": {"wave": R(5, 80), "timbre": R(5, 30), "shape": R(10, 60), "cut": R(10, 20), "reso": R(30, 60), "atk": R(20, 45), "dec": R(12, 25), "sus": 100, "lforate": R(20, 60)},
         "m": [("lfo>wave", 8, 25)], "mueve": [("cut", 0, 68, "sube", 0), ("timbre", 0, 60, "sube", 0)], "fx": ("larga",), "filtros": ("filtro", (0, 1))},
        {"osc": ("karplus", "modal"), "v": {"wave": R(20, 70), "timbre": R(40, 85), "shape": R(60, 90), "cut": R(40, 60), "reso": R(25, 50), "atk": 0, "dec": R(45, 70), "sus": 0, "lforate": R(5, 25)},
         "m": [("env>cut", 15, 35), ("lfo>timbre", 5, 25)], "mueve": [("wave", 0, 25, "sube", 0)], "fx": ("golpe",)},
        {"osc": ("fm", "shaper"), "v": {"wave": R(15, 60), "timbre": R(20, 55), "shape": R(20, 60), "cut": R(30, 48), "reso": R(35, 60), "atk": 0, "dec": R(42, 65), "sus": 0, "glide": R(45, 75), "lforate": R(15, 50)},
         "m": [("env>timbre", 30, 60), ("env>cut", 25, 45)], "mueve": [("cut", 0, -18, "sube", 0)], "fx": ("caida", "golpe")},
        {"osc": ("wu", "wt"), "tabla": (1, 16), "v": {"wave": R(5, 95), "timbre": R(2, 20), "shape": 0, "cut": R(28, 40), "reso": R(35, 58), "atk": R(0, 6), "dec": R(18, 32), "sus": R(80, 100), "lforate": R(15, 45)},
         "m": [("lfo>cut", 6, 18)], "mueve": [("timbre", 0, 80, "sube", 0), ("cut", 0, 48, "sube", 0)], "fx": ("escala", "golpes")},
    ],
}
# Las recetas de los samples. En Cloud y Hit, Wave es el lugar del sample (al final del todo no suena); la densidad va de
# 2 granos por segundo a unos 50, y desde la mitad ya se oye continuo. En Scan, Wave es la velocidad: 75 es la original.
RECETAS_SAMPLES = {
    "lead": [
        {"osc": ("cloud",), "smp": (12, 12, 7, 9, 13), "v": {"wave": R(18, 55), "timbre": R(82, 100), "shape": R(0, 16), "cut": R(56, 72), "reso": R(12, 30), "atk": R(0, 4), "dec": R(38, 52), "sus": R(45, 75), "glide": R(8, 24), "lforate": R(28, 42)},
         "m": [("env>cut", 8, 20), ("key>cut", 5, 18), ("lfo>pitch", 0.4, 1.2)], "mueve": [("wave", 0, 18, "arco", 8)]},
        {"osc": ("cloud", "hit"), "smp": NOTAS, "v": {"wave": R(12, 50), "timbre": R(78, 98), "shape": R(4, 24), "cut": R(48, 64), "reso": R(22, 42), "dec": R(30, 46), "sus": R(25, 55), "glide": R(0, 14)},
         "m": [("env>cut", 14, 30), ("env>timbre", 5, 16), ("key>cut", 5, 18)], "mueve": [("wave", 0, 28, "arco", 4)]},
    ],
    "psico": [
        {"osc": ("cloud",), "smp": (1, 3, 6, 7, 8, 10), "v": {"wave": R(10, 55), "timbre": R(60, 90), "shape": R(20, 50), "cut": R(44, 60), "reso": R(36, 56), "dec": R(24, 40), "sus": R(12, 40), "lforate": R(28, 62), "glide": R(0, 20)},
         "m": [("env>cut", 18, 38), ("lfo>wave", 6, 24), ("ceg>timbre", 8, 28)], "mueve": [("wave", 0, 34, "vaiven", 4), ("shape", 0, 30, "arco", 8)]},
        {"osc": ("hit",), "smp": (6, 7, 8, 9, 10, 17), "v": {"wave": R(8, 55), "timbre": R(45, 85), "shape": R(20, 75), "cut": R(42, 58), "reso": R(38, 60), "dec": R(22, 36), "sus": R(8, 30), "lforate": R(30, 66)},
         "m": [("env>cut", 22, 40), ("env>timbre", 12, 34), ("lfo>wave", 6, 20)], "mueve": [("timbre", 0, 36, "arco", 4), ("wave", 0, 25, "sube", 8)]},
    ],
    "morph": [
        {"osc": ("cloud",), "smp": CANTOS, "v": {"wave": R(3, 15), "timbre": R(80, 100), "shape": R(6, 28), "cut": R(46, 62), "reso": R(14, 36), "atk": R(12, 25), "dec": R(55, 78), "sus": R(60, 90), "glide": R(6, 26), "lforate": R(8, 22)},
         "m": [("env>cut", 6, 18), ("lfo>cut", 3, 10), ("ceg>timbre", 4, 14)], "mueve": [("wave", 0, 68, "arco", 16), ("shape", 0, 24, "vaiven", 8)]},
        {"osc": ("cloud",), "smp": (4, 5, 11, 6, 20, 21), "v": {"wave": R(8, 40), "timbre": R(70, 95), "shape": R(15, 45), "cut": R(40, 56), "reso": R(20, 42), "atk": R(10, 25), "dec": R(55, 80), "sus": R(60, 95), "glide": R(8, 30), "lforate": R(6, 18)},
         "m": [("env>cut", 6, 18), ("lfo>wave", 4, 16), ("ceg>cut", 3, 12)], "mueve": [("wave", 0, 42, "arco", 16), ("timbre", 0, -30, "arco", 8)]},
        {"osc": ("scan",), "smp": CANTOS + (19,), "v": {"wave": R(22, 60), "timbre": R(78, 100), "shape": R(0, 25), "cut": R(48, 64), "reso": R(14, 36), "atk": R(4, 18), "dec": R(55, 80), "sus": R(65, 95), "glide": R(0, 20), "lforate": R(8, 22)},
         "m": [("env>cut", 6, 18), ("lfo>cut", 3, 12)], "mueve": [("shape", 0, 35, "arco", 8)]},
    ],
    "acido": [
        {"osc": ("cloud", "hit"), "smp": CANTOS + (6, 8, 17), "v": {"wave": R(10, 50), "timbre": R(70, 95), "shape": R(5, 35), "cut": R(34, 48), "reso": R(48, 70), "dec": R(18, 32), "sus": R(0, 12), "lforate": R(18, 45)},
         "m": [("env>cut", 28, 46), ("env>timbre", 8, 26)], "mueve": [("cut", 0, 18, "sube", 8)], "por_nota": {"wave": R(3, 85)}},
        {"osc": ("hit",), "smp": (9, 10, 13, 24), "v": {"wave": R(8, 40), "timbre": R(55, 95), "shape": R(15, 70), "cut": R(30, 44), "reso": R(54, 74), "dec": R(16, 30), "sus": R(0, 8), "lforate": R(18, 45)},
         "m": [("env>cut", 30, 48), ("lfo>timbre", 6, 22)], "mueve": [("cut", 0, 20, "arco", 8)], "por_nota": {"wave": R(3, 70), "timbre": R(45, 100)}},
    ],
    "perc": [
        {"osc": ("hit",), "smp": GOLPES, "v": {"wave": R(0, 12), "timbre": R(25, 70), "shape": R(10, 60), "cut": R(54, 76), "reso": R(16, 40), "dec": R(12, 24), "sus": 0},
         "m": [("env>cut", 8, 24), ("env>pitch", 1, 7)], "mueve": []},
        {"osc": ("hit", "cloud"), "smp": SUSURROS, "v": {"wave": R(5, 70), "timbre": R(45, 90), "shape": R(10, 60), "cut": R(56, 78), "reso": R(22, 48), "dec": R(11, 20), "sus": 0},
         "m": [("env>cut", 8, 24), ("env>timbre", 6, 24)], "mueve": [("wave", 0, 20, "azar", 1)], "filtros": ("filtro", (0, 1, 1))},
    ],
    "rise": [
        {"osc": ("cloud",), "smp": CANTOS + (7, 14, 19), "v": {"wave": R(3, 20), "timbre": R(8, 30), "shape": R(10, 35), "cut": R(34, 46), "reso": R(28, 50), "atk": R(20, 45), "dec": R(28, 42), "sus": 100, "glide": R(8, 50), "lforate": R(8, 18)},
         "m": [("lfo>cut", 4, 12), ("lfo>wave", 4, 14)], "mueve": [("timbre", 0, 72, "sube", 0), ("cut", 0, 46, "sube", 0), ("wave", 0, 60, "sube", 0)], "fx": ("larga", "golpes")},
        {"osc": ("hit",), "smp": (9, 10, 17, 22, 24), "v": {"wave": R(3, 25), "timbre": R(5, 25), "shape": R(20, 70), "cut": R(32, 44), "reso": R(34, 54), "atk": R(10, 30), "dec": R(28, 42), "sus": 100, "glide": R(0, 40), "lforate": R(8, 20)},
         "m": [("lfo>cut", 5, 14)], "mueve": [("timbre", 0, 76, "sube", 0), ("cut", 0, 50, "sube", 0), ("shape", 0, -20, "sube", 0)], "fx": ("golpes", "escala", "larga")},
    ],
    "fx": [
        {"osc": ("cloud",), "smp": CANTOS + SUSURROS, "v": {"wave": R(10, 50), "timbre": R(80, 100), "shape": R(5, 20), "cut": R(60, 80), "reso": R(20, 42), "atk": R(0, 10), "dec": R(50, 75), "sus": R(75, 100), "glide": R(30, 70), "lforate": R(20, 50)},
         "m": [("lfo>wave", 4, 14)], "mueve": [("timbre", 0, -78, "sube", 0), ("shape", 0, 65, "sube", 0), ("cut", 0, -26, "sube", 0)], "fx": ("larga", "caida")},
        {"osc": ("scan",), "smp": CANTOS + (15, 18, 20, 21), "v": {"wave": R(35, 80), "timbre": R(80, 100), "shape": R(0, 30), "cut": R(54, 74), "reso": R(18, 40), "atk": R(0, 12), "dec": R(55, 80), "sus": 100, "lforate": R(8, 30)},
         "m": [("lfo>cut", 5, 16)], "mueve": [("cut", 0, 20, "arco", 0)], "fx": ("larga", "golpe")},
        {"osc": ("hit",), "smp": GOLPES, "v": {"wave": R(0, 10), "timbre": R(20, 60), "shape": R(0, 30), "cut": R(50, 70), "reso": R(20, 44), "atk": 0, "dec": R(50, 72), "sus": 0, "lforate": R(5, 25)},
         "m": [("env>cut", 10, 28), ("env>timbre", 10, 35)], "mueve": [("wave", 0, 12, "sube", 0)], "fx": ("golpe", "caida")},
    ],
}


def _n(v, defecto, lo, hi, tipo=int):
    try:
        v = tipo(v)
        if v != v:
            return defecto
    except (TypeError, ValueError, OverflowError):
        return defecto
    return max(lo, min(hi, v))


def tabla(n):
    """La posición de Wave (0-100) que elige la tabla 1-16 del oscilador WaveUser."""
    return (max(1, min(16, n)) - 0.5) / 16 * 100


# --- Validar -------------------------------------------------------------------------------------------------
def validar(p):
    """Un parche limpio, o None. Lo que falte toma su valor neutro."""
    if not isinstance(p, dict):
        return None
    tipo = p.get("tipo") if p.get("tipo") in TIPOS else "lead"
    v0 = p.get("v") if isinstance(p.get("v"), dict) else {}
    v = {k: round(_n(v0.get(k), NEUTRO[k], 0.0, 100.0, float), 2) for k in PARAMS}
    for k, (_id, ops) in OPCIONES.items():
        v[k] = _n(v0.get(k), 0, 0, len(ops) - 1)
    m0 = p.get("m") if isinstance(p.get("m"), dict) else {}
    m = {k: round(x, 2) for k, x in ((k, _n(m0.get(k), 0, -100.0, 100.0, float)) for k in MATRIZ) if x}
    mueve = []
    for x in (p.get("mueve") if isinstance(p.get("mueve"), list) else [])[:6]:
        if isinstance(x, dict) and x.get("p") in PARAMS and not any(y["p"] == x["p"] for y in mueve):
            mueve.append({"p": x["p"], "de": round(_n(x.get("de"), v[x["p"]], 0.0, 100.0, float), 2), "a": round(_n(x.get("a"), v[x["p"]], 0.0, 100.0, float), 2),
                          "forma": x.get("forma") if x.get("forma") in FORMAS else "arco",
                          "compases": _n(x.get("compases"), 8, 0.0, 64.0, float), "on": x.get("on", True) is not False})
    res = {"nombre": str(p.get("nombre") or "")[:40], "tipo": tipo, "seed": str(p.get("seed") or "")[:20],
           "aventura": _n(p.get("aventura"), 50, 0, 100), "osc": p.get("osc") if p.get("osc") in OSC_VALOR else "superw",
           "v": v, "m": m, "mueve": mueve, "candados": [g for g in GRUPOS if g in (p.get("candados") or [])]}
    if res["osc"] in DE_SAMPLES:
        res["smp"] = _n(p.get("smp"), 1, 1, LUGARES)          # el lugar del sample en la máquina
    pn = p.get("por_nota") if isinstance(p.get("por_nota"), dict) else {}
    pn = {k: [_n(x[0], 0, 0, 100), _n(x[1], 100, 0, 100)] for k, x in pn.items() if k in PARAMS and isinstance(x, (list, tuple)) and len(x) == 2}
    if pn:
        res["por_nota"] = pn
    if tipo == "perc":
        g0 = p.get("golpes") if isinstance(p.get("golpes"), dict) else {}
        res["golpes"] = {g: {k: _n((g0.get(g) or {}).get(k), d, -60, 60) for k, d in ds.items()}
                         for g, ds in (("acento", {"cut": 16, "timbre": 24, "dec": 7}), ("fantasma", {"cut": -10, "timbre": -16, "dec": -7}))}
        r0 = p.get("ritmo") if isinstance(p.get("ritmo"), dict) else {}
        res["ritmo"] = {"seed": str(r0.get("seed") or "ACIDO-3")[:20], "densidad": _n(r0.get("densidad"), 60, 10, 100),
                        "melodia": _n(r0.get("melodia"), 40, 0, 100), "cierre": r0.get("cierre", True) is not False,
                        "escucha": r0.get("escucha", True) is not False}
    if tipo in DE_FX:
        f0 = p.get("fx") if isinstance(p.get("fx"), dict) else {}
        res["fx"] = {"modo": f0.get("modo") if f0.get("modo") in MODOS_FX else "larga", "octava": _n(f0.get("octava"), 3, 1, 6),
                     "sube": _n(f0.get("sube"), 12, 0, 36), "corte": _n(f0.get("corte"), 1 if tipo == "rise" else 0, 0, 16)}
    return res


# --- Generar -------------------------------------------------------------------------------------------------
def _entre(rng, r, ancho, lo=0.0, hi=100.0):
    """Un valor del rango `r`; `ancho` (1 = tal cual) lo abre hacia los lados."""
    if not isinstance(r, tuple):
        return float(r)
    c, w = (r[0] + r[1]) / 2, (r[1] - r[0]) / 2 * ancho
    return max(lo, min(hi, rng.uniform(c - w, c + w)))


def generar(tipo, seed, aventura=50, base=None, candados=(), samples=False):
    """El parche que da esa seed. La aventura (0-100) dice qué tan lejos se va:
    hasta 40 se queda cerca de `base` (tu parche, o el de partida del tipo); de 40 a 90 recorre las recetas del tipo,
    cada vez con rangos más anchos; desde 95 es «locura total»: cualquier oscilador, ruta y movimiento.
    `samples`: el sonido sale de los samples de la máquina (Sample, Scan, Cloud y Hit) y no de sus osciladores."""
    tipo = tipo if tipo in TIPOS else "lead"
    aventura = _n(aventura, 50, 0, 100)
    rng = random.Random(f"freak:{tipo}:{seed}" + (":samples" if samples else ""))
    loco = aventura >= 95
    receta = rng.choice((RECETAS_SAMPLES if samples else RECETAS)[tipo])
    smp = rng.choice(receta["smp"]) if samples else None
    ancho = 0.8 + max(0, aventura - 40) / 60 * 0.9
    osc = rng.choice(receta["osc"])
    v = dict(NEUTRO)
    for k, r in receta["v"].items():
        v[k] = _entre(rng, r, ancho)
    for k in ("rise", "fall"):
        if k not in receta["v"]:
            v[k] = rng.uniform(20, 65)
    v["egmode"] = rng.choice((2, 2, 1)) if tipo != "perc" else 0
    v["lfoshape"] = rng.choice((0, 0, 1, 1, 2, 5)) if tipo in ("lead", "morph") else rng.choice((0, 1, 2, 3, 4, 5))
    if "filtros" in receta:
        v["filtro"] = rng.choice(receta["filtros"][1])
    if osc == "wu" or receta.get("tabla") and osc == "wu":
        a, b = receta.get("tabla", (1, 16))
        v["wave"] = tabla(rng.randint(a, b))
    m = {}
    rutas = list(receta["m"])
    fija = rutas[:1] if tipo != "fx" else []
    otras = rng.sample(rutas[len(fija):], rng.randint(min(1, len(rutas) - len(fija)), len(rutas) - len(fija)))
    for clave, a, b in fija + otras:
        m[clave] = _entre(rng, (a, b), ancho, -100, 100) * (-1 if clave.startswith("env>timbre") and rng.random() < 0.2 else 1)
    movs = list(receta["mueve"])
    if tipo in ("lead", "psico", "morph"):
        movs = [x for x in movs if x[0] != "cut"] + list(rng.choice(_FILTROS_LEAD if tipo != "morph" else _FILTROS_LEAD[:2] + _FILTROS_LEAD[4:5]))
    if loco:
        osc = rng.choice([k for k in DE_SINTESIS if k != "chords"]) if not samples else rng.choice(DE_SAMPLES)
        smp = rng.randint(1, len(SAMPLES)) if samples else None
        for k in PARAMS:
            v[k] = rng.uniform(0, 100)
        for k, (_id, ops) in OPCIONES.items():
            v[k] = rng.randrange(len(ops))
        if osc == "wu":
            v["wave"] = tabla(rng.randint(1, 16))
        m = {k: rng.uniform(-70, 70) for k in rng.sample(sorted(MATRIZ), rng.randint(2, 7))}
        movs = [(k, 0, rng.uniform(-60, 60), rng.choice(FORMAS), 0 if tipo in DE_FX else rng.choice((0.5, 1, 2, 4, 8)))
                for k in rng.sample(("wave", "timbre", "shape", "cut", "reso", "lforate"), rng.randint(1, 4))]
    # Con `base` y poca aventura, a mitad de camino entre la base y lo nuevo.
    ref = validar(base) if base else None
    if ref is not None and (ref["osc"] in DE_SAMPLES) != bool(samples):
        ref = None                              # se cambió de síntesis a samples, o al revés: la base ya no sirve de partida
    if ref is None and aventura < 40:
        ref = validar((DE_FABRICA_SAMPLES if samples else DE_FABRICA)[tipo])
    if ref is not None and aventura < 40:
        k = 0.25 + aventura / 40 * 0.6
        osc, smp = ref["osc"], ref.get("smp")
        elige = ("filtro", "egmode", "lfoshape")
        for c in PARAMS:
            v[c] = ref["v"][c] + (v[c] - ref["v"][c]) * k if not (osc in ("wu", "wt") and c == "wave") else ref["v"][c]
        for c in elige:
            v[c] = ref["v"][c]
        m = {c: ref["m"].get(c, 0) * (1 - k) + m.get(c, 0) * k for c in set(ref["m"]) | set(m)}
        movs = None
    mueve = []
    for x in movs or ():
        c, a, b, forma, compases = x
        mueve.append({"p": c, "de": v[c] + a, "a": v[c] + b, "forma": forma, "compases": compases})
    if movs is None:
        for x in ref["mueve"]:
            d = v[x["p"]] - ref["v"][x["p"]]
            mueve.append(dict(x, de=x["de"] + d, a=x["a"] + d + rng.uniform(-12, 12) * k * 2))
    p = {"tipo": tipo, "seed": str(seed), "aventura": aventura, "osc": osc, "v": v, "m": m, "mueve": mueve, "candados": list(candados)}
    if smp:
        p["smp"] = smp
    if "por_nota" in receta and not loco:
        p["por_nota"] = {c: sorted((_entre(rng, r, 1) for _ in range(2))) for c, r in receta["por_nota"].items()}
        p["por_nota"] = {c: [a, max(b, min(100, a + 25))] for c, (a, b) in p["por_nota"].items()}
    if tipo == "perc":
        p["golpes"] = {"acento": {"cut": rng.randint(8, 24), "timbre": rng.randint(8, 40), "dec": rng.randint(3, 12)},
                       "fantasma": {"cut": -rng.randint(6, 18), "timbre": -rng.randint(4, 28), "dec": -rng.randint(4, 9)}}
        p["ritmo"] = dict((ref or validar(base) or {}).get("ritmo") or {})
    if tipo in DE_FX:
        p["fx"] = {"modo": rng.choice(receta["fx"]), "octava": rng.choice((3, 4, 4) if samples else (2, 3, 3, 4)), "sube": rng.choice((0, 7, 12, 12, 19, 24)), "corte": 1 if tipo == "rise" else 0}
        if ref is not None and aventura < 40:
            p["fx"] = dict(ref.get("fx") or p["fx"])
    p = cuidar(validar(p))
    vieja = validar(base) if base else None
    return respetar(p, vieja, candados) if vieja else p


def respetar(p, vieja, candados):
    """Lo que tiene candado queda como en `vieja`."""
    for g in candados or ():
        for c in GRUPOS.get(g, ()):
            if c == "osc":
                p["osc"], p["smp"] = vieja["osc"], vieja.get("smp")
            elif c == "m":
                p["m"] = dict(vieja["m"])
            elif c == "mueve":
                p["mueve"] = [dict(x) for x in vieja["mueve"]]
            else:
                d = vieja["v"][c] - p["v"][c]
                p["v"][c] = vieja["v"][c]
                if "mueve" not in candados:     # su movimiento se corre con el valor
                    for x in p["mueve"]:
                        if x["p"] == c:
                            x["de"], x["a"] = max(0, min(100, x["de"] + d)), max(0, min(100, x["a"] + d))
    if "timbre" in (candados or ()) and "osc" not in candados:
        p["osc"], p["smp"] = vieja["osc"], vieja.get("smp")     # Wave, Timbre y Shape significan otra cosa en otro oscilador
    if "osc" in (candados or ()) and "timbre" not in candados and p["osc"] == "wu":
        p["v"]["wave"] = vieja["v"]["wave"]     # la tabla es parte del oscilador
    p["candados"] = [g for g in GRUPOS if g in (candados or ())]
    p["nombre"] = vieja.get("nombre", "")
    return validar(p)


def mutar(p, seed, cuanto=25):
    """Un parche cercano a `p`: mueve algunos valores, rutas y el fin de cada movimiento."""
    p = validar(p)
    vieja, rng, k = validar(p), random.Random(f"muta:{seed}"), _n(cuanto, 25, 1, 100) / 100
    for c in PARAMS:
        if c == "wave" and p["osc"] in ("wu", "wt"):
            continue                            # cambiar de tabla no es mutar: es otro sonido
        if rng.random() < 0.7:
            d = rng.gauss(0, 22 * k)
            p["v"][c] = max(0, min(100, p["v"][c] + d))
            for x in p["mueve"]:
                if x["p"] == c:
                    x["de"], x["a"] = max(0, min(100, x["de"] + d)), max(0, min(100, x["a"] + d + rng.gauss(0, 14 * k)))
    for c in list(p["m"]):
        p["m"][c] = max(-100, min(100, p["m"][c] + rng.gauss(0, 22 * k)))
    if rng.random() < k:
        c = rng.choice([x for x in sorted(MATRIZ) if not x.endswith("pitch")])
        p["m"][c] = rng.uniform(-30, 30) * (0.5 + k)
    p["seed"] = str(seed)
    return respetar(cuidar(validar(p)), vieja, p["candados"])


def cuidar(p):
    """Que siempre se oiga y no se desafine, por loca que sea la seed."""
    v, tipo = p["v"], p["tipo"]
    afinado = 1.5 if tipo in ("lead", "psico", "morph", "acido") else 12 if tipo == "perc" else 100
    for c in list(p["m"]):
        if c.endswith(">pitch"):
            p["m"][c] = max(-afinado, min(afinado, p["m"][c]))
    # Presión y tecla dependen de cómo se toca: nunca abren solas un filtro cerrado.
    abre = max(0, p["m"].get("env>cut", 0))
    mov = next((x for x in p["mueve"] if x["p"] == "cut"), None)
    techo = max([v["cut"]] + ([mov["de"], mov["a"]] if mov else []))
    minimo = 30 if v["filtro"] == 0 else 0
    if techo + abre * 0.6 < minimo + 18:
        falta = min(100, minimo + 18 - abre * 0.6)
        v["cut"] = max(v["cut"], falta)
        if mov:
            mov["a"] = max(mov["a"], falta)
    if v["filtro"] == 2:
        v["cut"] = min(v["cut"], 62)             # un pasa altos muy arriba deja solo aire
        for x in p["mueve"]:
            if x["p"] == "cut":
                x["de"], x["a"] = min(x["de"], 68), min(x["a"], 68)
    v["reso"] = min(v["reso"], 82)
    if tipo not in DE_FX:
        v["atk"] = min(v["atk"], 25)
    if tipo in ("lead", "psico", "acido", "perc"):
        v["atk"] = min(v["atk"], 4)
    if v["sus"] < 5 and v["dec"] < 8:
        v["dec"] = 8.0
    if p["osc"] == "superw":
        v["shape"] = max(v["shape"], 45)         # Shape es el volumen de las voces de al lado
    if p["osc"] in ("cloud", "hit", "sample"):   # Wave es el lugar del sample: al final ya no queda qué tocar
        v["wave"] = min(v["wave"], 88)
        for x in p["mueve"]:
            if x["p"] == "wave":
                x["de"], x["a"] = min(x["de"], 88), min(x["a"], 88)
    if p["osc"] == "scan":                       # aquí es la velocidad: casi en cero no avanza
        v["wave"] = max(v["wave"], 12)
    if p["osc"] == "sample" and 35 < v["timbre"] < 65:
        v["timbre"] = 65.0 if v["timbre"] >= 50 else 35.0        # al centro el largo es cero
    if tipo == "perc":
        v["sus"], v["dec"] = 0.0, min(v["dec"], 30)
    return validar(p)


def distancia(a, b):
    """Qué tan distintos son dos parches (0 = iguales, 1 = muy lejos). Para medir la variedad de las seeds."""
    a, b = validar(a), validar(b)
    peso = {"cut": 1.5, "timbre": 1.4, "wave": 1.4, "reso": 1.0, "shape": 0.8, "dec": 1.0, "sus": 0.7}
    s = sum(peso.get(c, 0.3) * abs(a["v"][c] - b["v"][c]) / 100 for c in PARAMS) / sum(peso.get(c, 0.3) for c in PARAMS)
    m = sum(abs(a["m"].get(c, 0) - b["m"].get(c, 0)) for c in set(a["m"]) | set(b["m"])) / 200
    g = {(x["p"], x["forma"], x["compases"]) for x in a["mueve"]} ^ {(x["p"], x["forma"], x["compases"]) for x in b["mueve"]}
    return min(1.0, 0.35 * (a["osc"] != b["osc"]) + 0.2 * (a.get("smp") != b.get("smp")) + 0.1 * (a["v"]["filtro"] != b["v"]["filtro"]) + s * 0.9 + min(0.2, m * 0.4) + min(0.2, len(g) * 0.05))


# --- A la máquina --------------------------------------------------------------------------------------------
def crudo(x):
    return max(0, min(32767, round(x * 327.67)))


def con_signo(x):
    return max(-32767, min(32767, round(x * 327.67)))


def pares(p, con_movimiento=True):
    """[[número, valor]] de todo el parche: deja la máquina igual venga de donde venga. `con_movimiento`: lo que se
    mueve parte donde empieza su curva."""
    p = validar(p)
    v = dict(p["v"])
    if con_movimiento:
        for x in p["mueve"]:
            if x["on"]:
                v[x["p"]] = valor_mov(x, 0, COMPAS)
    res = [[i, 0] for i in APAGADOS] + [[VOLUMEN, 32767]] + [[OSC, OSC_VALOR[p["osc"]]]]
    if "smp" in p:
        res.append([SMP, (p["smp"] - 1) * 258])
    res += [[PARAMS[c][0], crudo(v[c])] for c in PARAMS] + [[n, ops[v[c]][1]] for c, (n, ops) in OPCIONES.items()]
    res += [[0x503, 0]]                                     # el LFO libre: su velocidad la da «lforate»
    res += [[n, con_signo(p["m"].get(c, 0))] for c, n in MATRIZ.items()] + [[n, 0] for n in MATRIZ_OTROS]
    # Env → Corte y Filter Amt son lo mismo en la máquina: el valor queda por la matriz.
    return res


def sysex(numero, valor, seq=0):
    """Los datos (sin F0 ni F7) que ponen un parámetro. El firmware ignora el signo menos: va en complemento a dos."""
    texto = f"synth param {int(numero)} {int(valor) & 0xFFFF}".encode("ascii")
    return [0x00, 0x20, 0x6B, 0x07, 0x01, seq & 0x7F, len(texto), 0x53] + list(texto)


CC_DE = {n: cc for n, _nom, cc in PARAMS.values()}


def como_cc(numero, valor):
    """(cc, 0-127) para el modo de respaldo por CC, o None si ese parámetro no tiene CC (la matriz, casi entera)."""
    if numero == OSC:
        return 9, max(0, min(127, round(valor / 258)))
    if numero == MATRIZ["env>cut"]:
        return 26, max(0, min(127, round(64 + valor / 512)))
    cc = CC_DE.get(numero)
    return None if cc is None else (cc, max(0, min(127, round(valor / 258))))


# --- Movimiento ----------------------------------------------------------------------------------------------
def valor_mov(x, t, total):
    """El valor (0-100) del movimiento `x` en el pulso `t` de su zona. compases = 0: una vuelta en toda la zona."""
    L = max(1.0, x["compases"] * COMPAS if x["compases"] else total)
    u, de, a, f = t / L, x["de"], x["a"], x["forma"]
    q = u % 1.0
    if f in ("sube", "baja"):
        k = min(1.0, u) if not x["compases"] else (q if u < 1 or L < total else min(1.0, u))
        k = k ** 1.5 if not x["compases"] else k
        k = 1 - k if f == "baja" else k
    elif f == "arco":
        k = 0.5 - 0.5 * math.cos(2 * math.pi * q)
    elif f == "vaiven":
        k = 0.5 + 0.5 * math.sin(2 * math.pi * q)
    elif f == "rampa":
        k = q ** 1.4
    elif f == "cae":
        k = math.exp(-q * 3.2)
    else:                                                   # azar suave: un punto nuevo por vuelta
        r = lambda n: random.Random(f"mov:{x['p']}:{n}").random()   # noqa: E731
        n, w = int(u), q * q * (3 - 2 * q)
        k = r(n) + (r(n + 1) - r(n)) * w
    return max(0.0, min(100.0, de + (a - de) * k))


def curva(p, largo, cada=2, desde=0):
    """[(pulso, número, valor)] del movimiento en una zona de `largo` pulsos; solo cuando cambia."""
    res = []
    for x in p["mueve"]:
        if not x["on"]:
            continue
        n, antes = PARAMS[x["p"]][0], None
        for t in range(0, largo, cada):
            v = crudo(valor_mov(x, t + desde, largo + desde))
            if antes is None or abs(v - antes) >= 90:
                res.append((t, n, v))
                antes = v
    return sorted(res)


# --- Percusión: su propio ritmo ------------------------------------------------------------------------------
def ritmo(r, compases=8, raiz=50, escala=(0, 1, 3, 5, 7, 8, 10), ocupados=()):
    """Notas [[pulso, nota, fuerza, largo]] de la percusión: golpe (95), acento (120) y fantasma (60). Un patrón de dos
    compases que se repite, con cierre cada 4. El uno queda para el bombo. `ocupados`: pasos (0-15) donde ya suena la
    caja o un hat fuerte; ahí toca menos."""
    seed, dens = str(r.get("seed") or "ACIDO-3"), _n(r.get("densidad"), 60, 10, 100) / 100
    mel = _n(r.get("melodia"), 40, 0, 100) / 100
    if seed.upper() == "ACIDO-3":                           # el ritmo del ácido 3 de las primeras pruebas, tal cual
        rng, grados, pat = random.Random(37), [0, 0, 0, 1, 3, 6, 7, 12], []
        for i in range(32):
            on = (i % 4 == 0 and i % 16 != 0) or rng.random() < 0.66
            g = rng.choice(grados) if i % 8 else 0
            ac, sl = rng.random() < 0.25, rng.random() < 0.2
            rng.random(), rng.random()
            peso = random.Random(f"d:{i}").random()
            pat.append((on and (dens >= 0.6 or i % 4 == 0 or peso < dens / 0.6), {3: 5, 6: 7}.get(g, g) if g > 1 else 0, ac, sl))
    else:
        rng = random.Random(f"perc:{seed}")
        celda = [rng.random() for _ in range(rng.choice((6, 8, 16)))]
        acentos = set(rng.sample((3, 6, 10, 11, 13, 14), 3))
        pat = []
        for i in range(32):
            k, q = i % 16, celda[i % len(celda)] * 0.7 + rng.random() * 0.3
            prob = dens * (1.15 if k % 4 == 2 else 1.0 if k % 2 else 0.75)
            on = k != 0 and (q < prob * (0.45 if k in ocupados else 1) or k in acentos and rng.random() < 0.8)
            g = rng.choice((5, 7, 12, 7)) if rng.random() < mel * 0.8 else 0
            pat.append((on, g, k in acentos, k not in acentos and rng.random() < 0.3))
    cabe = sorted({x % 12 for x in escala}) or [0]
    fija = lambda g: g if g % 12 == 0 or g % 12 in cabe else g + 1 if (g + 1) % 12 in cabe else g - 1   # noqa: E731
    notas = []
    for c in range(compases):
        for k in range(16):
            on, g, ac, sl = pat[(c % 2) * 16 + k]
            if r.get("cierre", True) is not False and c % 4 == 3 and k in (12, 14):
                on, g, ac, sl = True, 0 if k == 12 else 7, k == 14, False
            if on:
                notas.append([(c * 16 + k) * PASO, max(0, min(127, raiz + fija(g))), 120 if ac else 60 if sl else 95, 3])
    return notas


def articular(p, notas):
    """[(pulso, número, valor)]: lo que cambia en cada nota (acento y fantasma en la percusión; Wave o Timbre por paso
    en los ácidos). Va un pulso antes de la nota, para que ya suene así."""
    res = []
    if p["tipo"] == "perc":
        base = p["v"]
        antes = None
        for t, vel in notas:
            g = "acento" if vel >= 112 else "fantasma" if vel <= 72 else None
            if g == antes:
                continue
            antes = g
            for c in ("cut", "timbre", "dec"):
                x = base[c] + (p["golpes"][g][c] if g else 0)
                res.append((max(0, t - 1), PARAMS[c][0], crudo(max(4 if c == "dec" else 0, min(100, x)))))
    for c, (a, b) in (p.get("por_nota") or {}).items():
        for t, _vel in notas:
            k = random.Random(f"pn:{p['seed']}:{c}:{t // PASO % 32}").random()
            res.append((max(0, t - 1), PARAMS[c][0], crudo(a + (b - a) * k)))
    return res


# --- FX y rises: sus notas -----------------------------------------------------------------------------------
def notas_fx(p, largo, tonica=2, escala=(0, 1, 3, 5, 7, 8, 10)):
    """[(pulso, nota, fuerza, largo)] del FX en su zona. Un rise sube hasta su final y calla los últimos `corte` pasos."""
    f = p["fx"]
    base, sube = 12 * (f["octava"] + 1) + tonica % 12, f["sube"]
    fin = max(PASO, largo - f["corte"] * PASO)
    grados = [o * 12 + g for o in range(4) for g in sorted(escala)]
    esc = [g for g in grados if g <= max(12, sube)] or [0]
    if f["modo"] == "golpe":
        return [(0, base, 120, fin)]
    if f["modo"] == "caida":
        return [(0, min(127, base + max(12, sube)), 115, min(PASO + 3, fin)), (min(PASO, fin - 1), base, 115, max(1, fin - PASO))]
    if f["modo"] == "escala":
        n = max(1, fin // (PASO * 2)) if fin <= 2 * COMPAS else max(1, fin // (PASO * 4))
        paso = fin / n
        return [(int(k * paso), min(127, base + esc[min(len(esc) - 1, k * len(esc) // n)]), 105, max(1, min(int(paso) + 1, fin - int(k * paso)))) for k in range(n)]
    if f["modo"] == "larga":
        tramos = [(0.0, 0)] + ([(0.5, 7), (0.8, 12)] if sube >= 12 else [(0.6, sube)] if sube else [])
        res = []
        for k, (x, g) in enumerate(tramos):
            a, b = int(x * fin), int(tramos[k + 1][0] * fin) + 1 if k + 1 < len(tramos) else fin
            res.append((a, min(127, base + g), 100, max(1, b - a)))
        return res
    # golpes: sostenido y después cada vez más rápido y más arriba
    ini = int(fin * 0.55) // PASO * PASO
    res = [(0, base, 100, ini)] if ini else []
    t = ini
    while t < fin:
        x = (t - ini) / max(1, fin - ini)
        d = PASO * 2 if x < 0.4 else PASO if x < 0.85 else PASO // 2
        res.append((t, min(127, base + esc[min(len(esc) - 1, int(x * len(esc)))]), int(90 + 30 * x), max(1, min(d - 2, fin - t))))
        t += d
    return res


# --- En el arreglo del Estudio -------------------------------------------------------------------------------
def validar_fx(datos, total):
    """`arreglo.freak_fx`: bloques {id, desde, hasta (pasos), on, p}. No se enciman: la máquina hace un sonido a la vez."""
    res, fin, ids = [], 0, set()
    lista = [d for d in (datos if isinstance(datos, list) else [])[:128] if isinstance(d, dict)]
    for x in sorted(lista, key=lambda d: _n(d.get("desde"), 0, 0, 65536)):
        p = validar(x.get("p"))
        if p is None or p["tipo"] not in DE_FX:
            continue
        a = max(fin, _n(x.get("desde"), 0, 0, 65536))
        b = min(_n(x.get("hasta"), a + 16, 1, 65536), total * 16)
        if b <= a:
            continue
        bid = str(x.get("id") or f"ff{len(res)}")[:16]
        while bid in ids:
            bid = f"ff{len(res)}_{len(ids)}"[:16]
        ids.add(bid)
        res.append({"id": bid, "desde": a, "hasta": b, "on": x.get("on", True) is not False, "p": p})
        fin = b
    return res


def es_freak(pista):
    return bool(pista.get("freak")) or "microfreak" in str(pista.get("salida", "")).lower()


ANTES = PASO     # se carga un paso antes de la zona (unos 100 ms): es lo que tarda en llegar entero


def aplicar(a, eventos, mensajes, pistas, hay_solo, tono_en):
    """Los parches de los clips y los bloques de FX, sobre lo ya compilado. Agrega mensajes (salida, "freak", canal,
    [[número, valor], …], 0). `tono_en(pulso)` → (tónica 0-11, escala). Sin parches ni FX no toca nada."""
    clips = a.get("clips") or {}
    fx = [b for b in a.get("freak_fx") or [] if b["on"]]
    for p in pistas.values():
        if not es_freak(p) or not p.get("salida") or p.get("mute") or (hay_solo and not p.get("solo")) or p.get("tipo") != "notas":
            continue
        otra = pistas.get(p.get("comparte"))
        if otra and es_freak(otra) and not otra.get("mute") and (not hay_solo or otra.get("solo")):
            continue                                        # va con la otra secuencia de la máquina, abajo
        dest = (p["salida"], p["canal"] - 1)
        suyas = {p["id"]} | {i for i, x in pistas.items() if x.get("comparte") == p["id"] and not x.get("mute") and not (hay_solo and not x.get("solo"))}
        zonas = []                                          # (ini, fin, parche, recorte en pulsos)
        for r in sorted((r for r in a.get("regiones") or [] if r["pista"] in suyas and not r.get("inactiva")), key=lambda r: r["desde"]):
            fk = (clips.get(r["clip"]) or {}).get("freak")
            if fk:
                zonas.append((r["desde"] * PASO, (r["desde"] + r["pasos"]) * PASO, fk, r.get("recorte", 0) * PASO if a.get("obra") else 0))
        if not zonas and not fx:
            continue
        cortadas = {(z[0], z[3]) for z in zonas if z[3]}
        for b in fx:
            A, B = b["desde"] * PASO, b["hasta"] * PASO
            cortar(eventos, dest, A, B)
            tonica, escala = tono_en(A)
            for t, nota, vel, d in notas_fx(b["p"], B - A, tonica, escala):
                eventos.setdefault(A + t, []).append((*dest, nota, vel, d))
            nuevas = []
            for ini, fin, fk, rec in zonas:                 # lo que tapa el FX calla; después la zona sigue donde iba
                if fin <= A or ini >= B:
                    nuevas.append((ini, fin, fk, rec))
                    continue
                if ini < A:
                    nuevas.append((ini, A, fk, rec))
                if fin > B:
                    nuevas.append((B, fin, fk, rec + B - ini))
            zonas = nuevas + [(A, B, b["p"], 0)]
        zonas.sort(key=lambda z: z[0])
        fx = []                                             # los FX van en una sola pista: la primera que sea la MicroFreak
        poner = lambda t, lista: mensajes.setdefault(max(0, t), []).append((dest[0], "freak", dest[1], lista, 0))   # noqa: E731
        previo, fin_previo = None, 0
        for k, (ini, fin, fk, rec) in enumerate(zonas):
            clave = json.dumps(fk, sort_keys=True)
            if clave != previo or ini != fin_previo:
                # el parche de otra secuencia, a la mitad: parte donde va su movimiento
                poner(ini - ANTES, en_curso(fk, rec) if (ini, rec) in cortadas else pares(fk))
            previo, fin_previo = clave, fin
            porpulso = {}
            notas = sorted((t - ini, e[3]) for t in eventos if ini <= t < fin for e in eventos[t] if (e[0], e[1]) == dest)
            mueve = curva(fk, fin - ini, desde=rec)
            vistos = {n for _t, n, _v in articular(fk, notas)}
            for t, n, v in [x for x in mueve if x[1] not in vistos] + articular(fk, notas):
                porpulso.setdefault(ini + t, {})[n] = v
            sigue = zonas[k + 1] if k + 1 < len(zonas) else None
            hasta = sigue[0] - ANTES if sigue and json.dumps(sigue[2], sort_keys=True) != clave else fin    # ya entró el parche siguiente
            for t, d in porpulso.items():
                if t < hasta:
                    poner(t, [[n, v] for n, v in d.items()])


def en_curso(fk, rec):
    """El parche entero, con lo que se mueve en el valor que lleva a los `rec` pulsos."""
    v = {PARAMS[x["p"]][0]: crudo(valor_mov(x, rec, COMPAS)) for x in fk["mueve"] if x["on"] and x["compases"]}
    return [[n, v.get(n, y)] for n, y in pares(fk)]


def cortar(eventos, dest, a, b):
    """Calla `dest` en [a, b): quita lo que empieza ahí y acorta lo que venía sonando."""
    for t in list(eventos):
        if t < a:
            eventos[t] = [e[:4] + (a - t,) if (e[0], e[1]) == dest and t + e[4] > a else e for e in eventos[t]]
        elif t < b:
            eventos[t] = [e for e in eventos[t] if (e[0], e[1]) != dest]


def estado_en(mensajes, pos):
    """{(salida, canal): [[número, valor]]}: cómo tiene que estar la máquina en `pos` (al saltar o partir a la mitad)."""
    res = {}
    for t in sorted(k for k in mensajes if k < pos):
        for m in mensajes[t]:
            if m[1] == "freak":
                res.setdefault((m[0], m[2]), {}).update((n, v) for n, v in m[3])
    return {k: [[n, v] for n, v in d.items()] for k, d in res.items()}


# --- Parches de fábrica (los que se fueron aprobando de oído) ------------------------------------------------
def _f(nombre, tipo, osc, v, m, mueve=(), **mas):
    return dict({"nombre": nombre, "tipo": tipo, "seed": "", "osc": osc, "v": dict(NEUTRO, **v), "m": m,
                 "mueve": [{"p": a, "de": b, "a": c, "forma": f, "compases": n} for a, b, c, f, n in mueve]}, **mas)


FABRICA = [
    _f("Lead melódico", "lead", "superw", {"wave": 3, "timbre": 24, "shape": 78, "cut": 44, "reso": 32, "dec": 36, "sus": 45},
       {"env>cut": 18}, [("cut", 44, 64, "arco", 8), ("timbre", 24, 34, "arco", 4)]),
    _f("Lead psicodélico", "psico", "superw", {"wave": 3, "timbre": 16, "shape": 80, "cut": 42, "reso": 48, "dec": 24, "sus": 16},
       {"env>cut": 28, "env>timbre": 12}, [("cut", 42, 68, "arco", 4), ("timbre", 16, 48, "arco", 4), ("wave", 3, 20, "sube", 8)]),
    _f("Morph evolutivo A", "morph", "wt", {"wave": 22, "timbre": 8, "cut": 40, "reso": 42, "atk": 2, "dec": 45, "sus": 35, "rise": 60, "fall": 60, "lforate": 22, "glide": 12, "egmode": 2},
       {"env>cut": 22, "lfo>timbre": 6}, [("timbre", 8, 82, "arco", 12), ("cut", 40, 60, "arco", 12), ("shape", 0, 35, "arco", 12)]),
    _f("Morph evolutivo B", "morph", "wt", {"wave": 60, "timbre": 85, "shape": 10, "cut": 36, "reso": 38, "atk": 2, "dec": 60, "sus": 50, "rise": 65, "fall": 70, "lforate": 16, "glide": 22, "egmode": 2},
       {"env>cut": 18, "lfo>timbre": 8, "ceg>cut": 5}, [("timbre", 85, 15, "arco", 12), ("cut", 36, 58, "arco", 12), ("shape", 10, 45, "arco", 12)]),
    _f("Morph RiseUp (tabla 1)", "morph", "wu", {"wave": tabla(1), "timbre": 4, "cut": 44, "reso": 40, "atk": 2, "dec": 48, "sus": 38, "rise": 60, "fall": 60, "lforate": 20, "glide": 12, "egmode": 2},
       {"env>cut": 20, "lfo>timbre": 4}, [("timbre", 4, 80, "arco", 12), ("cut", 44, 62, "arco", 12)]),
    _f("Lead Convolve (tabla 9)", "lead", "wu", {"wave": tabla(9), "timbre": 5, "cut": 44, "reso": 42, "dec": 26, "sus": 22},
       {"env>cut": 24}, [("cut", 44, 70, "arco", 8), ("timbre", 5, 62, "arco", 4)]),
    _f("Lead Arithmetic (tabla 10)", "lead", "wu", {"wave": tabla(10), "timbre": 24, "cut": 46, "reso": 36, "dec": 34, "sus": 40},
       {"env>cut": 20, "env>timbre": 8}, [("cut", 46, 70, "arco", 8), ("timbre", 24, 92, "arco", 4)]),
    _f("Trip 6", "acido", "shaper", {"wave": 30, "timbre": 30, "shape": 40, "cut": 38, "reso": 50, "dec": 36, "sus": 15, "rise": 30, "fall": 50, "lforate": 52, "egmode": 2},
       {"env>cut": 32, "env>timbre": 40, "lfo>timbre": 25}, [("cut", 38, 60, "sube", 6)], por_nota={"wave": [10, 90], "timbre": [10, 60]}, seed="TRIP-6"),
    _f("Ácido 1", "acido", "bass", {"wave": 30, "timbre": 30, "shape": 20, "cut": 26, "reso": 74, "dec": 24, "sus": 0, "lforate": 25},
       {"env>cut": 42, "lfo>timbre": 15}, [("cut", 26, 44, "sube", 6)], por_nota={"wave": [10, 60], "timbre": [10, 70]}, seed="ACID-1"),
    _f("Ácido 3", "acido", "fm", {"wave": 25, "timbre": 15, "shape": 10, "cut": 28, "reso": 68, "dec": 26, "sus": 0, "lforate": 35},
       {"env>cut": 40, "env>timbre": 45, "lfo>wave": 10}, [("cut", 28, 46, "sube", 6)], por_nota={"wave": [15, 50], "timbre": [5, 45], "shape": [0, 30]}, seed="ACID-3"),
    _f("Percusión madera", "perc", "modal", {"wave": 30, "timbre": 38, "shape": 24, "cut": 52, "reso": 38, "dec": 17, "sus": 0},
       {"env>cut": 22, "env>pitch": 5}, golpes={"acento": {"cut": 16, "timbre": 24, "dec": 7}, "fantasma": {"cut": -10, "timbre": -16, "dec": -7}}),
    _f("Percusión cuerda", "perc", "karplus", {"wave": 4, "timbre": 45, "shape": 30, "cut": 50, "reso": 42, "dec": 16, "sus": 0},
       {"env>cut": 26, "env>pitch": 6}, golpes={"acento": {"cut": 18, "timbre": 27, "dec": 6}, "fantasma": {"cut": -10, "timbre": -20, "dec": -7}}),
    _f("Rise textura", "rise", "sawx", {"wave": 15, "timbre": 40, "shape": 35, "cut": 32, "reso": 50, "atk": 40, "dec": 38, "sus": 100, "glide": 8, "rise": 62, "fall": 66, "lforate": 12, "egmode": 2},
       {"lfo>wave": 35, "ceg>timbre": 45, "lfo>cut": 9, "lfo>pitch": 1}, [("cut", 32, 90, "sube", 0), ("lforate", 12, 78, "sube", 0), ("wave", 12, 82, "sube", 0)],
       fx={"modo": "golpes", "octava": 3, "sube": 24, "corte": 1}),
    _f("Caída", "fx", "sawx", {"wave": 70, "timbre": 50, "shape": 40, "cut": 82, "reso": 46, "atk": 0, "dec": 60, "sus": 90, "glide": 75, "lforate": 70},
       {"lfo>cut": 12}, [("cut", 82, 18, "sube", 0), ("wave", 70, 10, "sube", 0), ("lforate", 70, 15, "sube", 0)], fx={"modo": "caida", "octava": 2, "sube": 24, "corte": 0}),
    _f("Barrido de ruido", "fx", "noise", {"wave": 20, "timbre": 20, "shape": 20, "cut": 12, "reso": 46, "atk": 30, "dec": 20, "sus": 100, "lforate": 30},
       {"lfo>wave": 15}, [("cut", 12, 88, "sube", 0), ("timbre", 10, 80, "sube", 0)], fx={"modo": "larga", "octava": 3, "sube": 0, "corte": 0}),
    _f("Golpe metálico", "fx", "karplus", {"wave": 60, "timbre": 70, "shape": 80, "cut": 45, "reso": 46, "atk": 0, "dec": 50, "sus": 0, "lforate": 10},
       {"env>cut": 25}, fx={"modo": "golpe", "octava": 1, "sube": 0, "corte": 0}),
    _f("Impacto que cae", "fx", "fm", {"wave": 30, "timbre": 30, "shape": 30, "cut": 35, "reso": 46, "atk": 0, "dec": 55, "sus": 0, "lforate": 20, "glide": 60},
       {"env>timbre": 40, "env>cut": 35}, fx={"modo": "caida", "octava": 1, "sube": 24, "corte": 0}),
    # Con los samples de la máquina (no aprobados de oído en ella todavía)
    _f("Flauta de nubes", "lead", "cloud", {"wave": 30, "timbre": 92, "shape": 6, "cut": 64, "reso": 18, "atk": 2, "dec": 46, "sus": 62, "glide": 14, "lforate": 34},
       {"env>cut": 14, "key>cut": 10, "lfo>pitch": 0.8}, [("wave", 26, 46, "arco", 8)], smp=12),
    _f("Garganta que gira", "psico", "cloud", {"wave": 25, "timbre": 74, "shape": 32, "cut": 50, "reso": 46, "dec": 32, "sus": 26, "rise": 40, "fall": 45, "lforate": 44, "egmode": 2},
       {"env>cut": 28, "lfo>wave": 14, "ceg>timbre": 16}, [("wave", 20, 62, "vaiven", 4), ("shape", 25, 55, "arco", 8)], smp=6),
    _f("Canto en la nube", "morph", "cloud", {"wave": 6, "timbre": 90, "shape": 14, "cut": 54, "reso": 24, "atk": 20, "dec": 66, "sus": 80, "rise": 60, "fall": 62, "glide": 14, "lforate": 14, "egmode": 2},
       {"env>cut": 12, "lfo>cut": 5}, [("wave", 6, 78, "arco", 16), ("shape", 10, 34, "vaiven", 8)], smp=1),
    _f("Canto picado", "acido", "cloud", {"wave": 30, "timbre": 86, "shape": 12, "cut": 42, "reso": 56, "dec": 26, "sus": 4, "lforate": 25},
       {"env>cut": 36, "env>timbre": 10}, [("cut", 42, 60, "sube", 8)], por_nota={"wave": [4, 80]}, seed="CANTO-1", smp=2),
    _f("Tambor de agua", "perc", "hit", {"wave": 2, "timbre": 40, "shape": 20, "cut": 64, "reso": 24, "dec": 20, "sus": 0},
       {"env>cut": 14, "env>pitch": 3}, golpes={"acento": {"cut": 14, "timbre": 20, "dec": 7}, "fantasma": {"cut": -12, "timbre": -12, "dec": -7}}, smp=22),
    _f("Coro que se junta", "rise", "cloud", {"wave": 5, "timbre": 14, "shape": 24, "cut": 40, "reso": 36, "atk": 30, "dec": 38, "sus": 100, "glide": 20, "lforate": 12},
       {"lfo>cut": 7}, [("timbre", 14, 96, "sube", 0), ("cut", 40, 88, "sube", 0), ("wave", 5, 70, "sube", 0)], fx={"modo": "larga", "octava": 4, "sube": 12, "corte": 1}, smp=4),
    _f("Voz que se deshace", "fx", "cloud", {"wave": 28, "timbre": 94, "shape": 8, "cut": 72, "reso": 28, "dec": 62, "sus": 90, "glide": 50, "lforate": 30},
       {}, [("timbre", 94, 12, "sube", 0), ("shape", 8, 80, "sube", 0), ("cut", 72, 44, "sube", 0)], fx={"modo": "larga", "octava": 4, "sube": 0, "corte": 0}, smp=3),
]
# Los inspirados en sintes clásicos van al final: el primero de cada tipo, del que parten las seeds, sigue siendo el de antes.
FABRICA += [_f(n, t, o, dict({"sus": 0} if t in ("acido", "perc") else {}, **v), m, **mas) for n, t, o, v, m, mas in CLASICOS]
DE_FABRICA, DE_FABRICA_SAMPLES = {}, {}
for _x in FABRICA:
    (DE_FABRICA_SAMPLES if _x["osc"] in DE_SAMPLES else DE_FABRICA).setdefault(_x["tipo"], _x)


# --- Librería ------------------------------------------------------------------------------------------------
MAX_LIBRERIA = 600
VIAS = ("sysex", "cc")
_candado = threading.Lock()


def _ruta():
    from . import estudio
    return os.path.join(os.path.dirname(str(estudio.ruta())), "microfreak_parches.json")


def _leer():
    """La librería. Un archivo dañado no se pisa: se aparta con «.dañada» y se parte de cero."""
    try:
        with open(_ruta(), encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            raise ValueError("no es un objeto")
    except FileNotFoundError:
        d = {}
    except (OSError, ValueError):
        try:
            os.replace(_ruta(), _ruta() + ".dañada")
        except OSError:
            pass
        d = {}
    parches = []
    for x in (d.get("parches") if isinstance(d.get("parches"), list) else [])[:MAX_LIBRERIA]:
        p = validar(x)
        if p and x.get("id"):
            parches.append(dict(p, id=str(x["id"])[:16], fav=bool(x.get("fav"))))
    aj = d.get("ajustes") if isinstance(d.get("ajustes"), dict) else {}
    return {"parches": parches, "ajustes": {"via": aj.get("via") if aj.get("via") in VIAS else "sysex"}}


def _escribir(d):
    ruta = _ruta()
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(ruta) or ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, ruta)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def libreria():
    with _candado:
        return _leer()


def guardar(p, nombre="", fav=None, pid=None):
    """Guarda un parche (con `pid`, encima de ese). Devuelve su id."""
    limpio = validar(p)
    if limpio is None:
        raise ValueError("Ese parche no se puede leer")
    with _candado:
        d = _leer()
        viejo = next((x for x in d["parches"] if x["id"] == pid), None) if pid else None
        limpio["nombre"] = str(nombre or limpio["nombre"] or NOMBRES[limpio["tipo"]]).strip()[:40]
        if viejo is None and len(d["parches"]) >= MAX_LIBRERIA:
            raise ValueError(f"La librería está llena ({MAX_LIBRERIA} parches): borra alguno")
        nuevo = dict(limpio, id=viejo["id"] if viejo else f"{random.SystemRandom().getrandbits(48):012x}",
                     fav=bool(fav) if fav is not None else bool(viejo and viejo["fav"]))
        d["parches"] = [nuevo if x is viejo else x for x in d["parches"]] if viejo else d["parches"] + [nuevo]
        _escribir(d)
        return nuevo["id"]


def borrar(pid):
    with _candado:
        d = _leer()
        d["parches"] = [x for x in d["parches"] if x["id"] != pid]
        _escribir(d)


def ajustar(via):
    if via not in VIAS:
        raise ValueError("Elige SysEx o CC")
    with _candado:
        d = _leer()
        d["ajustes"]["via"] = via
        _escribir(d)


def opciones():
    """Lo que necesita la pantalla para dibujar el panel."""
    return {"tipos": [[k, NOMBRES[k]] for k in TIPOS], "de_fx": list(DE_FX), "params": {k: v[1] for k, v in PARAMS.items()},
            "opciones": {k: [n for n, _v in ops] for k, (_i, ops) in OPCIONES.items()},
            "osc": [[k, n, list(m)] for k, n, _v, m in OSCILADORES + GRANULARES], "de_samples": list(DE_SAMPLES), "samples": list(SAMPLES), "lugares": LUGARES, "fuentes": FUENTES, "destinos": DESTINOS, "formas": list(FORMAS),
            "grupos": list(GRUPOS), "modos_fx": list(MODOS_FX), "fabrica": [dict(validar(x), id=f"f{i}", fabrica=True) for i, x in enumerate(FABRICA)]}
