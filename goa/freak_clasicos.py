"""Parches de la MicroFreak inspirados en los sintes clásicos del goa y el psytrance.

Son aproximaciones originales, hechas desde cómo está armado cada sinte; no copian parches de nadie y no están aprobadas
de oído todavía. No llevan movimiento («mueve»): todo sale de las envolventes, el LFO y la matriz de la propia MicroFreak,
así que suenan igual si se guardan en la máquina.

Cada uno: (nombre, tipo, oscilador, valores, matriz, lo demás). Los agrega goa/microfreak.py al final de FABRICA.

  python3 -m pruebas.freak_clasicos
"""
# Basic Waves: Wave 0 = cuadrada, 50 = diente de sierra, 100 = doble diente; Shape = sub una octava abajo.
# Superwave: Wave 0 = diente, 33 = cuadrada, 67 = triángulo, 100 = seno. Chords: 11 acordes, de 10 en 10.
TIRON, GIRA = 0, 2        # la envolvente cíclica: una vez por nota, o en ciclo
SENO, TRIANGULO, DIENTE, CUADRADA, AZAR, AZAR_SUAVE = range(6)
BANDA, ALTOS = 1, 2

CLASICOS = [
    # --- Roland TB-303 -----------------------------------------------------------------------------------------
    ("303 diente", "acido", "basic", {"wave": 50, "cut": 27, "reso": 76, "dec": 24, "glide": 6}, {"env>cut": 42}, {}),
    ("303 cuadrada", "acido", "basic", {"wave": 0, "cut": 25, "reso": 78, "dec": 26, "glide": 6}, {"env>cut": 44}, {}),
    ("303 chillona", "acido", "basic", {"wave": 50, "cut": 36, "reso": 82, "dec": 34, "glide": 8}, {"env>cut": 48, "press>cut": 25}, {}),
    ("303 cerrada, hipnótica", "acido", "basic", {"wave": 12, "cut": 32, "reso": 70, "dec": 17, "glide": 5}, {"env>cut": 28}, {}),
    ("303 con distorsión", "acido", "bass", {"wave": 62, "timbre": 30, "shape": 0, "cut": 30, "reso": 78, "dec": 27, "glide": 7}, {"env>cut": 42, "env>wave": 15}, {}),
    # --- Roland SH-101 y SH-5 ----------------------------------------------------------------------------------
    ("SH-101 lead goa", "lead", "basic", {"wave": 50, "shape": 35, "cut": 42, "reso": 48, "dec": 32, "sus": 30, "glide": 8}, {"env>cut": 30, "key>cut": 15}, {}),
    ("SH-101 pulso que respira", "lead", "basic", {"wave": 0, "timbre": 30, "shape": 30, "cut": 44, "reso": 42, "dec": 34, "sus": 35, "lforate": 30, "lfoshape": TRIANGULO}, {"env>cut": 26, "lfo>timbre": 22, "key>cut": 12}, {}),
    ("SH-101 secuencia seca", "lead", "basic", {"wave": 50, "shape": 50, "cut": 34, "reso": 46, "dec": 20, "sus": 0}, {"env>cut": 38}, {}),
    ("SH-101 bajo", "lead", "basic", {"wave": 15, "timbre": 15, "shape": 75, "cut": 30, "reso": 28, "dec": 22, "sus": 10}, {"env>cut": 32}, {}),
    ("SH-101 burbujas", "psico", "basic", {"wave": 0, "timbre": 20, "shape": 20, "cut": 46, "reso": 74, "dec": 30, "sus": 25, "lforate": 62, "lfoshape": AZAR}, {"env>cut": 12, "lfo>cut": 28}, {}),
    ("SH-5 banda que grita", "psico", "basic", {"wave": 50, "shape": 15, "cut": 44, "reso": 68, "dec": 34, "sus": 20, "filtro": BANDA}, {"env>cut": 36, "key>cut": 15}, {}),
    # --- Korg MS-20 y Mono/Poly --------------------------------------------------------------------------------
    ("MS-20 lead sucio", "psico", "va", {"wave": 10, "timbre": 55, "shape": 80, "cut": 42, "reso": 72, "dec": 32, "sus": 28, "glide": 10}, {"env>cut": 34, "press>cut": 20}, {}),
    ("MS-20 pasa altos", "psico", "sawx", {"wave": 35, "timbre": 25, "shape": 15, "cut": 32, "reso": 72, "dec": 30, "sus": 20, "filtro": ALTOS}, {"env>cut": 22}, {}),
    ("MS-20 bajo que ruge", "acido", "bass", {"wave": 70, "timbre": 48, "shape": 8, "cut": 30, "reso": 60, "dec": 28, "sus": 6}, {"env>cut": 36, "env>timbre": 18}, {}),
    ("Mono/Poly cuatro voces", "lead", "superw", {"wave": 0, "timbre": 22, "shape": 70, "cut": 42, "reso": 40, "dec": 36, "sus": 38, "glide": 12}, {"env>cut": 26, "key>cut": 10}, {}),
    # --- OSCar, Pro-One, Minimoog, Odyssey ---------------------------------------------------------------------
    ("OSCar armónico", "lead", "harmo", {"wave": 45, "timbre": 40, "shape": 10, "cut": 46, "reso": 50, "dec": 32, "sus": 30, "glide": 10}, {"env>cut": 26, "env>timbre": 15}, {}),
    ("OSCar gordo", "psico", "va", {"wave": 14, "timbre": 30, "shape": 60, "cut": 38, "reso": 58, "dec": 30, "sus": 18, "glide": 14}, {"env>cut": 38}, {}),
    ("Pro-One secuencia", "lead", "va", {"wave": 8, "timbre": 50, "shape": 90, "cut": 36, "reso": 44, "dec": 22, "sus": 8}, {"env>cut": 40}, {}),
    ("Pro-One metálico", "psico", "fm", {"wave": 62, "timbre": 28, "shape": 15, "cut": 46, "reso": 42, "dec": 26, "sus": 15}, {"env>cut": 26, "env>timbre": 35}, {}),
    ("Minimoog lead", "lead", "va", {"wave": 9, "timbre": 50, "shape": 100, "cut": 46, "reso": 22, "dec": 42, "sus": 65, "glide": 26, "lforate": 48}, {"env>cut": 18, "lfo>pitch": 0.5}, {}),
    ("Minimoog bajo", "lead", "va", {"wave": 7, "timbre": 50, "shape": 70, "cut": 30, "reso": 18, "dec": 26, "sus": 15}, {"env>cut": 34}, {}),
    ("Odyssey filoso", "psico", "va", {"wave": 25, "timbre": 70, "shape": 90, "cut": 46, "reso": 56, "dec": 28, "sus": 22, "glide": 12}, {"env>cut": 28, "env>timbre": 30}, {}),
    # --- Nord Lead, Virus, Supernova, JP-8000 ------------------------------------------------------------------
    ("Nord Lead FM", "psico", "fm", {"wave": 50, "timbre": 30, "shape": 20, "cut": 48, "reso": 44, "dec": 26, "sus": 16}, {"env>cut": 26, "env>timbre": 40, "key>cut": 12}, {}),
    ("Nord Lead pluck", "lead", "va", {"wave": 11, "timbre": 62, "shape": 85, "cut": 40, "reso": 42, "dec": 22, "sus": 6}, {"env>cut": 36, "key>cut": 14}, {}),
    ("Nord Lead banda", "psico", "sawx", {"wave": 30, "timbre": 40, "shape": 0, "cut": 48, "reso": 60, "dec": 30, "sus": 24, "lforate": 36, "lfoshape": TRIANGULO, "filtro": BANDA}, {"env>cut": 26, "lfo>wave": 18}, {}),
    ("Virus lead full-on", "lead", "superw", {"wave": 0, "timbre": 30, "shape": 76, "cut": 50, "reso": 42, "dec": 32, "sus": 34, "glide": 6}, {"env>cut": 28, "env>timbre": 8, "key>cut": 15}, {}),
    ("Virus retorcido", "psico", "shaper", {"wave": 35, "timbre": 34, "shape": 30, "cut": 42, "reso": 58, "dec": 26, "sus": 12, "lforate": 44, "lfoshape": AZAR_SUAVE}, {"env>cut": 34, "env>timbre": 32, "lfo>timbre": 18}, {}),
    ("Virus gruñido", "acido", "harm", {"wave": 30, "timbre": 45, "shape": 5, "cut": 34, "reso": 62, "dec": 28, "sus": 10, "lforate": 50, "lfoshape": DIENTE}, {"env>cut": 32, "lfo>timbre": 30}, {}),
    ("Virus bajo rolling", "lead", "basic", {"wave": 50, "shape": 45, "cut": 28, "reso": 20, "dec": 18, "sus": 0}, {"env>cut": 36}, {}),
    ("Supernova líquida", "psico", "wt", {"wave": 33, "timbre": 30, "shape": 25, "cut": 46, "reso": 54, "dec": 32, "sus": 25, "rise": 35, "fall": 45, "egmode": GIRA}, {"env>cut": 26, "ceg>timbre": 30}, {}),
    ("JP-8000 supersaw", "lead", "superw", {"wave": 0, "timbre": 46, "shape": 92, "cut": 66, "reso": 12, "dec": 46, "sus": 75}, {"env>cut": 14, "key>cut": 12}, {}),
    ("JP-8000 feedback", "psico", "fm", {"wave": 50, "timbre": 45, "shape": 72, "cut": 56, "reso": 34, "dec": 44, "sus": 60, "glide": 34, "lforate": 50}, {"env>cut": 12, "lfo>pitch": 0.7, "press>timbre": 25}, {}),
    # --- Pads, coros y digitales -------------------------------------------------------------------------------
    ("Juno-106 pad", "morph", "superw", {"wave": 33, "timbre": 16, "shape": 65, "cut": 46, "reso": 12, "atk": 22, "dec": 66, "sus": 85, "lforate": 20}, {"env>cut": 10, "lfo>timbre": 5}, {}),
    ("Jupiter-8 barrido", "morph", "va", {"wave": 11, "timbre": 50, "shape": 75, "cut": 36, "reso": 34, "atk": 14, "dec": 68, "sus": 70, "rise": 72, "fall": 74, "egmode": GIRA}, {"env>cut": 20, "ceg>cut": 18}, {}),
    ("JD-800 cristal", "morph", "modal", {"wave": 20, "timbre": 62, "shape": 82, "cut": 68, "reso": 14, "atk": 2, "dec": 70, "sus": 45, "lforate": 18}, {"env>cut": 10, "lfo>timbre": 8}, {}),
    ("JD-800 lamento", "lead", "wt", {"wave": 53, "timbre": 48, "shape": 20, "cut": 54, "reso": 36, "atk": 3, "dec": 48, "sus": 70, "glide": 38, "lforate": 49}, {"env>cut": 14, "lfo>pitch": 0.9, "press>timbre": 25}, {}),
    ("K2000 coro oscuro", "morph", "formant", {"wave": 30, "timbre": 35, "shape": 30, "cut": 50, "reso": 18, "atk": 24, "dec": 72, "sus": 85, "lforate": 16}, {"env>cut": 8, "lfo>timbre": 14}, {}),
    ("Wavestation en viaje", "morph", "wt", {"wave": 73, "timbre": 15, "shape": 40, "cut": 52, "reso": 22, "atk": 12, "dec": 70, "sus": 80, "rise": 78, "fall": 78, "egmode": GIRA}, {"env>cut": 8, "ceg>timbre": 55}, {}),
    ("DX7 campana goa", "morph", "fm", {"wave": 72, "timbre": 22, "shape": 0, "cut": 76, "reso": 6, "dec": 62, "sus": 10}, {"env>timbre": 30}, {}),
    ("Microwave digital", "psico", "wt", {"wave": 87, "timbre": 25, "shape": 0, "cut": 44, "reso": 52, "dec": 30, "sus": 20, "lforate": 34, "lfoshape": TRIANGULO}, {"env>cut": 30, "env>timbre": 35, "lfo>timbre": 10}, {}),
    ("Rave-O-Lution acorde menor", "lead", "chords", {"wave": 30, "timbre": 20, "shape": 30, "cut": 46, "reso": 30, "dec": 26, "sus": 8}, {"env>cut": 30}, {}),
    # --- Percusión: zaps de sintes analógicos ------------------------------------------------------------------
    ("SH-101 zap", "perc", "basic", {"wave": 50, "cut": 56, "reso": 50, "dec": 15}, {"env>cut": 24, "env>pitch": 12}, {}),
    ("MS-20 gota", "perc", "shaper", {"wave": 15, "timbre": 15, "shape": 10, "cut": 46, "reso": 76, "dec": 13}, {"env>cut": 34, "env>pitch": 8}, {}),
    ("Nord Modular metal", "perc", "fm", {"wave": 78, "timbre": 50, "shape": 30, "cut": 62, "reso": 36, "dec": 14, "filtro": BANDA}, {"env>timbre": 30, "env>pitch": 4}, {}),
    # --- FX y rises --------------------------------------------------------------------------------------------
    ("VCS3 nave que sube", "rise", "basic", {"wave": 50, "cut": 48, "reso": 66, "atk": 35, "dec": 40, "sus": 100, "glide": 45, "rise": 82, "fall": 40, "lforate": 46, "lfoshape": TRIANGULO}, {"ceg>cut": 40, "lfo>pitch": 6}, {"fx": {"modo": "larga", "octava": 3, "sube": 24, "corte": 1}}),
    ("System-100 láser", "fx", "basic", {"wave": 50, "cut": 66, "reso": 64, "dec": 48, "sus": 30, "glide": 62, "lforate": 72, "lfoshape": DIENTE}, {"lfo>pitch": 18, "lfo>cut": 15}, {"fx": {"modo": "caida", "octava": 2, "sube": 24, "corte": 0}}),
    ("SH-101 viento", "fx", "noise", {"wave": 10, "timbre": 60, "shape": 50, "cut": 40, "reso": 74, "atk": 40, "dec": 60, "sus": 100, "lforate": 14, "lfoshape": AZAR_SUAVE, "filtro": BANDA}, {"lfo>cut": 30}, {"fx": {"modo": "larga", "octava": 3, "sube": 0, "corte": 0}}),
    ("Odyssey sirena", "fx", "va", {"wave": 8, "timbre": 50, "shape": 50, "cut": 58, "reso": 48, "atk": 10, "dec": 50, "sus": 100, "lforate": 32, "lfoshape": SENO}, {"lfo>pitch": 25, "lfo>cut": 12}, {"fx": {"modo": "larga", "octava": 4, "sube": 0, "corte": 0}}),
]
