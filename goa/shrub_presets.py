"""Presets de la FM-1 con Shrub, hechos desde cero con los mismos criterios que los de la MicroFreak (`freak_clasicos`).

Pedido del usuario (1-1-2027). Son aproximaciones originales a cómo está armado cada sinte clásico del goa y el psytrance; no
copian parches de nadie ni parten de los del usuario, y no están aprobadas de oído todavía. Usan solo tablas de fábrica, filtros
que se abren de verdad, y la Macro 1 abre el filtro en todos. `vol` viene de medir cada uno en el motor del editor.

  python3 -m pruebas.shrub_presets
"""
from . import shrub
from .shrub import glide, hz, seg

_VOZ = dict(mono=1, legato=1, glide=.02, a1=.002, d1=.6, s1=.7, r1=.12, d2=.3, s2=.15, dly="PING-PONG", dly_mix=.16, dly_fb=.4, rev="PLATE", rev_mix=.12)
DE_TIPO = {
    "lead": _VOZ,
    "psico": _VOZ,
    "acido": dict(mono=1, legato=1, glide=.05, a1=.001, d1=.35, s1=.25, r1=.05, d2=.2, s2=0, dly="NORMAL", dly_l="1/8.", dly_mix=.1),
    "morph": dict(a1=.25, d1=2, s1=.85, r1=.8, a2=.4, d2=3, s2=.5, cho=1, cho_mix=.25, rev="HALL", rev_mix=.26, rev_tam=.7, dly="PING-PONG", dly_mix=.14),
    "perc": dict(mono=1, a1=0, d1=.16, s1=0, r1=.07, d2=.05, s2=0, a_suelta=0, rev="PLATE", rev_mix=.09, rev_tam=.25),
    "rise": dict(a1=.5, d1=1, s1=1, r1=.4, a2=6.8, s2=1, rev="HALL", rev_mix=.32, rev_tam=.8, dly="PING-PONG", dly_mix=.18),
    "fx": dict(a1=.005, d1=2.5, s1=.2, r1=1, d2=1.5, s2=0, dly="PING-PONG", dly_mix=.28, dly_fb=.52, rev="HALL", rev_mix=.3),
}
_TIEMPOS = {"a1": "e1_a", "d1": "e1_d", "r1": "e1_r", "a2": "e2_a", "d2": "e2_d", "r2": "e2_r"}


def _armar(nombre, tipo, A, filtro, corte, reso, env, v, mods=()):
    """De oído a valores. A y B: (tabla, posición…); corte en Hz; env: cuánto abre la envolvente; a1, d1, r1, a2, d2, r2 en segundos;
    l1_hz: un LFO suelto, sin el pulso."""
    d = dict(DE_TIPO[tipo], a_tabla=A[0], a_pos=A[1], filtro=filtro, corte=hz(corte), reso=reso, env2=.5 + env)
    d.update(v)
    for k, k2 in _TIEMPOS.items():
        if k in d:
            d[k2] = seg(d.pop(k))
    for k, k2 in (("s1", "e1_s"), ("s2", "e2_s")):
        if k in d:
            d[k2] = d.pop(k)
    if "B" in d:
        d["b_tabla"], d["b_pos"], d["b_nivel"], d["b_oct"] = d.pop("B")
    if "W" in d:
        d["a_warp"], d["a_warp_q"] = d.pop("W")
    if "glide" in d:
        d["glide"] = glide(d["glide"])
    for n in "1234":
        if f"l{n}_hz" in d:
            d[f"l{n}"], d[f"l{n}_bpm"] = (d.pop(f"l{n}_hz") / 100) ** .25, 0
    m = [[a, b, c, e] for a, b, c, e in mods]
    d["vol"] = VOLUMEN.get(nombre, .5)
    return {"nombre": nombre, "tipo": tipo, "seed": "", "aventura": 0, "v": {k: round(x, 4) if isinstance(x, float) else x for k, x in d.items()}, "mods": m + [shrub.macro_filtro(d)]}


# MODEL D: 0 triángulo, .4 diente, .6 cuadrada, .8 y 1 pulsos. SAW>SQUARE: 0 diente, 1 cuadrada.
_VEL = ["VELOCITY", "CUTOFF", .1, 0]


def _vibra(q=.025):
    return ["LFO 2", "A FINE", q, 1]


_LISTA = [
    # --- Ácidos: TB-303 y los que gruñen -----------------------------------------------------------------------
    ("303 diente", "acido", ("SAW>SQUARE", 0), "ACID LADDER", 70, .68, 0.1, dict(drive=.2), [["VELOCITY", "CUTOFF", .14, 0], ["VELOCITY", "RES", .08, 0]]),
    ("303 cuadrada", "acido", ("SAW>SQUARE", 1), "ACID LADDER", 70, .7, 0.105, dict(drive=.2, d2=.24), [["VELOCITY", "CUTOFF", .14, 0], ["VELOCITY", "RES", .08, 0]]),
    ("303 chillona", "acido", ("SAW>SQUARE", 0), "ACID LADDER", 50, .8, 0.11, dict(drive=.32, d2=.32, glide=.07), [["VELOCITY", "CUTOFF", .18, 0]]),
    ("303 hipnótica", "acido", ("SAW>SQUARE", .8), "ACID LADDER", 180, .62, 0.084, dict(drive=.15, d2=.12), [["LFO 1", "CUTOFF", .08, 1], _VEL]),
    ("303 con distorsión", "acido", ("ACID", .2), "ACID LADDER", 60, .7, 0.1, dict(drive=.4, dist="DIODE 1", dist_drive=.35, dist_mix=.6), [["VELOCITY", "CUTOFF", .16, 0]]),
    ("MS-20 que ruge", "acido", ("MODEL D", .6), "MG DIRTY", 180, .66, 0.14, dict(drive=.5, d2=.26, sub=.25), [_VEL, ["ENV 2", "DRIVE", .2, 0]]),
    ("Virus gruñido", "acido", ("FMFM", .25), "MG LADDER", 110, .55, 0.085, dict(drive=.3, W=("SYNC", .15), l2="1/8"), [["LFO 2", "A WT POS", .2, 1], _VEL]),
    # --- Leads: SH-101, Minimoog, Pro-One, Juno, Virus, JP-8000 --------------------------------------------------
    ("SH-101 lead goa", "lead", ("SAW>SQUARE", 0), "MG LOW 24", 230, .42, 0.08, dict(sub=.3, d2=.32, l2_hz=5.2), [_VEL, _vibra(.02)]),
    ("SH-101 pulso que respira", "lead", ("PWM JUNO", .4), "MG LOW 24", 250, .36, 0.07, dict(sub=.25, l1="2 bar", l2_hz=5), [["LFO 1", "A WT POS", .3, 1], _VEL, _vibra(.02)]),
    ("SH-101 secuencia seca", "lead", ("SAW>SQUARE", 0), "MG LOW 24", 140, .4, 0.1, dict(sub=.35, s1=0, d1=.3, d2=.18, s2=0, rev_mix=.06, dly_mix=.1), [_VEL]),
    ("Minimoog lead", "lead", ("MODEL D", .4), "MG LADDER", 310, .2, 0.05, dict(B=("MODEL D", .6, .5, 0), b_fino=7, glide=.09, s1=.85, s2=.5, d2=.6, l2_hz=5.5), [_vibra(.03), _VEL]),
    ("Pro-One secuencia", "lead", ("MODEL D", .4), "MG LOW 24", 160, .4, 0.1, dict(B=("MODEL D", .8, .5, 0), b_fino=5, s1=.1, d1=.35, d2=.2, s2=.05), [_VEL]),
    ("Pro-One sync", "lead", ("SAW>SQUARE", 0), "MG LOW 24", 420, .25, 0.05, dict(W=("SYNC", .3), d2=.45, glide=.03), [["ENV 2", "A WARP", .35, 0], _VEL]),
    ("Mono/Poly cuatro voces", "lead", ("SAW>SQUARE", .2), "MG LOW 18", 190, .32, 0.07, dict(a_voces=4, a_detune=.17, B=("PWM JUNO", .5, .4, -1), glide=.05), [_VEL]),
    ("OSCar armónico", "lead", ("HARMONICS", .15), "LP 24", 270, .4, 0.06, dict(B=("SAW>SQUARE", 0, .35, -1), d2=.35), [["ENV 2", "A WT POS", .2, 0], _VEL]),
    ("Jupiter-8 brillante", "lead", ("SAW ROUNDED", .2), "MG LOW 24", 310, .2, 0.06, dict(a_voces=2, a_detune=.14, B=("PWM JUNO", .5, .45, 0), b_fino=6, s1=.8, l2_hz=5), [_vibra(.018), _VEL]),
    ("Nord Lead pluck", "lead", ("SAW>SQUARE", 0), "LP 24", 130, .34, 0.11, dict(B=("SAW>SQUARE", .9, .45, 1), b_fino=-6, s1=0, d1=.3, d2=.16, s2=0, dly_mix=.22), [_VEL]),
    ("Virus lead full-on", "lead", ("SAW>SQUARE", 0), "LP 24", 180, .36, 0.075, dict(a_voces=4, a_detune=.2, sub=.2, glide=.015, d2=.3), [["LFO 1", "CUTOFF", .06, 1], _VEL]),
    ("JP-8000 supersaw", "lead", ("SAW>SQUARE", 0), "LP 12", 410, .1, 0.03, dict(a_voces=7, a_detune=.3, a_blend=.85, s1=.9, r1=.25, rev="HALL", rev_mix=.18), [_VEL]),
    ("Solina melancólica", "lead", ("SOLINA VIOLA", .2), "MG LOW 12", 330, .15, 0.03, dict(a_voces=3, a_detune=.16, s1=.9, a1=.03, r1=.3, glide=.06, l1="4 bar", l2_hz=5.2, rev="HALL", rev_mix=.2), [["LFO 1", "A WT POS", .25, 1], _vibra(.03)]),
    # --- Psicodélicos --------------------------------------------------------------------------------------------
    ("Odyssey filoso", "psico", ("MODEL D", .8), "MG LADDER", 230, .5, 0.07, dict(W=("SYNC", .25), d2=.28, glide=.04, l3="1/8."), [["ENV 2", "A WARP", .3, 0], ["LFO 3", "A WARP", .08, 1], _VEL]),
    ("SH-5 banda que grita", "psico", ("SAW>SQUARE", 0), "BP 12", 160, .55, 0.06, dict(B=("SAW>SQUARE", 1, .4, -1), d2=.3, drive=.2), [["LFO 1", "CUTOFF", .05, 1], _VEL]),
    ("Nord Lead FM", "psico", ("BASIC MG", 0), "LP 24", 350, .32, 0.06, dict(W=("FM (B)", .2), B=("BASIC SHAPES", 0, 0, 1), d2=.24, s2=.1), [["ENV 2", "A WARP", .3, 0], _VEL]),
    ("Virus retorcido", "psico", ("FMFM", .2), "LP 24", 180, .5, 0.09, dict(W=("BEND+/-", .3), l3="1/8.", l3_azar="SMOOTH", d2=.26), [["LFO 3", "A WARP", .2, 1], ["ENV 2", "A WT POS", .3, 0], _VEL]),
    ("Supernova líquida", "psico", ("SWEEP20", .15), "MG LADDER", 210, .48, 0.07, dict(l3="bar", d2=.34, B=("SOLINA VIOLA", .2, .25, 0)), [["LFO 3", "A WT POS", .3, 1], ["LFO 1", "CUTOFF", .06, 1], _VEL]),
    ("Microwave digital", "psico", ("MATRIXY C64", .2), "LP 24", 210, .46, 0.08, dict(l3="1/2", d2=.28), [["ENV 2", "A WT POS", .35, 0], ["LFO 3", "A WT POS", .1, 1], _VEL]),
    ("Alienígena que habla", "psico", ("RETRO SPEAK", .2), "LP 24", 530, .3, 0.04, dict(l3="1/4", glide=.05), [["LFO 3", "A WT POS", .3, 1], _VEL]),
    ("SH-101 burbujas", "psico", ("SAW>SQUARE", 1), "ACID LADDER", 200, .68, 0.04, dict(l3="1/16", l3_azar="S&H", sub=.2, s1=.4), [["LFO 3", "CUTOFF", .16, 1], _VEL]),
    # --- Morphs y pads -------------------------------------------------------------------------------------------
    ("Juno-106 pad", "morph", ("JNO", .3), "MG LOW 24", 1000, .12, 0.05, dict(sub=.25, a_voces=2, a_detune=.12, l1="4 bar", cho_mix=.4), [["LFO 1", "A WT POS", .2, 1], ["LFO 1", "CUTOFF", .05, 1]]),
    ("Jupiter-8 barrido", "morph", ("SAW ROUNDED", 0), "MG LOW 24", 240, .32, 0.14, dict(a_voces=3, a_detune=.18, B=("PWM JUNO", .5, .4, 0), b_fino=7, a2=2, l1="8 bar"), [["LFO 1", "CUTOFF", .1, 1]]),
    ("Solina en el cielo", "morph", ("SOLINA VIOLA", .05), "MG LOW 12", 350, .1, 0.02, dict(a_voces=3, a_detune=.2, l1="8 bar", cho_mix=.42), [["LFO 1", "A WT POS", .7, 0]]),
    ("K2000 coro oscuro", "morph", ("DUDA CHOIR", .1), "LP 12", 310, .14, 0.025, dict(a_voces=2, a_detune=.12, B=("SOLINA VIOLA", .2, .3, -1), l1="4 bar"), [["LFO 1", "A WT POS", .55, 0]]),
    ("Coro de vocales", "morph", ("OOH YAH OO", 0), "LP 12", 1010, .12, 0.021, dict(a_voces=3, a_detune=.15, l1="4 bar", l2="3 bar"), [["LFO 1", "A WT POS", .85, 0], ["LFO 2", "CUTOFF", .06, 1]]),
    ("Wavestation en viaje", "morph", ("FFT ADD 3RDS", .1), "LP 12", 420, .16, 0.025, dict(B=("HARM SERIES", .3, .45, 0), a_voces=2, l1="8 bar", l2="3 bar"), [["LFO 1", "A WT POS", .6, 0], ["LFO 2", "B WT POS", .35, 1]]),
    ("DX7 campana goa", "morph", ("FM PIANO", .2), "LP 12", 410, .06, 0.025, dict(B=("BASIC SHAPES", 0, .3, 1), a1=.002, d1=2.2, s1=.15, r1=1.2, a2=.001, d2=.8, s2=0), [["ENV 2", "A WT POS", .35, 0], _VEL]),
    ("Órgano del templo", "morph", ("MEMORY ORGAN", .2), "MG LOW 12", 390, .12, 0.02, dict(a1=.05, l1="6 bar", sub=.2), [["LFO 1", "A WT POS", .5, 0]]),
    # --- Percusión -----------------------------------------------------------------------------------------------
    ("SH-101 zap", "perc", ("SAW>SQUARE", 0), "LP 24", 310, .4, 0.06, dict(d1=.13), [["ENV 2", "MAST TUNE", .3, 0], _VEL]),
    ("MS-20 gota", "perc", ("TRI SUB", .1), "MG LADDER", 250, .6, 0.07, dict(d1=.14, d2=.04), [["ENV 2", "MAST TUNE", .22, 0], _VEL]),
    ("Madera FM", "perc", ("BASIC OPL", .2), "LP 12", 370, .2, 0.04, dict(d1=.11, d2=.03, W=("FM (B)", .12), B=("BASIC SHAPES", 0, 0, 1)), [["ENV 2", "A WARP", .3, 0], _VEL, ["RAND", "A WT POS", .06, 1]]),
    ("Metal modular", "perc", ("BOWED METAL", .2), "LP 12", 530, .2, 0.03, dict(d1=.22, W=("FM (NOISE)", .05)), [["ENV 2", "A WT POS", .3, 0], _VEL]),
    ("Tabla de goma", "perc", ("BASIC SHAPES", 0), "MG LOW 12", 1300, .3, 0.1, dict(sub=.3, d1=.24, d2=.07, ruido=.06), [["ENV 2", "MAST TUNE", .1, 0], _VEL]),
    # --- Rises y FX ----------------------------------------------------------------------------------------------
    ("VCS3 nave que sube", "rise", ("SAW>SQUARE", 0), "MG LADDER", 300, .55, 0.25, dict(l2_hz=5.5), [["ENV 2", "MAST TUNE", .25, 0], ["LFO 2", "MAST TUNE", .02, 1]]),
    ("Viento que crece", "rise", ("SOLINA VIOLA", .2), "LP 24", 320, .4, 0.26, dict(a_nivel=.55, ruido=1, ruido_color="PINK", a_voces=3, l2="1/8", l2_modo="RETRIG"), [["LFO 2", "AMP", .18, 1]]),
    ("Supersaw que se abre", "rise", ("SAW>SQUARE", 0), "LP 24", 280, .25, 0.28, dict(a_voces=7, a_detune=.34, ruido=.15), [["ENV 2", "A DETUNE", .3, 0]]),
    ("System-100 láser", "fx", ("SAW>SQUARE", 0), "LP 24", 620, .45, 0.05, dict(l1="1/16", l1_modo="RETRIG", d2=.9), [["ENV 2", "MAST TUNE", .5, 0], ["LFO 1", "MAST TUNE", .05, 1]]),
    ("SH-101 viento", "fx", ("SAW>SQUARE", 0), "BP 12", 700, .6, 0, dict(a_nivel=0, ruido=1, a1=.6, s1=1, l1="2 bar", l1_azar="SMOOTH"), [["LFO 1", "CUTOFF", .12, 1]]),
    ("Odyssey sirena", "fx", ("SAW>SQUARE", .8), "LP 24", 1010, .36, 0, dict(a1=.05, s1=1, l1="1/2"), [["LFO 1", "MAST TUNE", .09, 1]]),
]

# Medido en el motor del editor, para que suenen parejos entre ellos y con los del azar.
VOLUMEN = {
    "303 diente": 0.31, "303 cuadrada": 0.25, "303 chillona": 0.26, "303 hipnótica": 0.29, "303 con distorsión": 0.37, "MS-20 que ruge": 0.38, "Virus gruñido": 0.37,
    "SH-101 lead goa": 0.66, "SH-101 pulso que respira": 0.74, "SH-101 secuencia seca": 0.75, "Minimoog lead": 0.53, "Pro-One secuencia": 0.87, "Pro-One sync": 0.63,
    "Mono/Poly cuatro voces": 0.71, "OSCar armónico": 0.78, "Jupiter-8 brillante": 0.6, "Nord Lead pluck": 0.68, "Virus lead full-on": 0.7, "JP-8000 supersaw": 0.44,
    "Solina melancólica": 0.65, "Odyssey filoso": 0.46, "SH-5 banda que grita": 0.67, "Nord Lead FM": 0.74, "Virus retorcido": 0.7, "Supernova líquida": 0.62,
    "Microwave digital": 0.98, "Alienígena que habla": 0.97, "SH-101 burbujas": 0.33, "Juno-106 pad": 0.64, "Jupiter-8 barrido": 0.71, "Solina en el cielo": 0.66,
    "K2000 coro oscuro": 0.9, "Coro de vocales": 0.71, "Wavestation en viaje": 0.84, "DX7 campana goa": 0.82, "Órgano del templo": 0.6, "SH-101 zap": 0.73,
    "MS-20 gota": 0.68, "Madera FM": 0.91, "Metal modular": 1.0, "Tabla de goma": 0.55, "VCS3 nave que sube": 0.43, "Viento que crece": 1.0, "Supersaw que se abre": 0.57,
    "System-100 láser": 0.9, "SH-101 viento": 1.0, "Odyssey sirena": 0.48,
}

PRESETS = [_armar(*x) for x in _LISTA]


def de_tipo(tipo):
    return [p for p in PRESETS if p["tipo"] == tipo]
