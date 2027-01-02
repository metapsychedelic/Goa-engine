"""FM-1 con Shrub (Xfer Records): parches armados desde cero, por NRPN.

Pedido del usuario (1-1-2027): inventar sonidos al azar sin partir de ninguno hecho. Cada parámetro de Shrub tiene su
número NRPN, que su editor muestra con clic derecho. Steve Duda autorizó al usuario a usarlos y a que estén aquí; no hay
código de Shrub en este repositorio. Las listas (tablas, warps, filtros…) van en el orden del editor del 1-1-2027: si una
versión agrega nombres, cambia el valor que le toca a cada uno (`VERSION`).

Un parche es {tipo, seed, aventura, v: {parámetro: valor}, mods: [[fuente, destino, cantidad -1…1, bipolar]]}. Los valores
van de 0 a 1, o por su nombre en las listas. `pares` manda SIEMPRE todos los parámetros del sonido, así no queda nada del
preset que estaba. Lo único que no llega por NRPN es qué efectos tiene puestos el preset (su «rack»): distorsión, phaser,
chorus, delay y reverb solo suenan si el preset de base los trae. Por eso conviene un preset base, vacío pero con esos
efectos puestos (`goa-ports --fm1 --base 128` lo elige antes de mandar). No toca canales MIDI, batería ni bajo 303, y no guarda nada en la máquina.
"""
import math
import random

VERSION = "editor del 1-1-2027"
TIPOS = ("lead", "psico", "morph", "acido", "perc", "rise", "fx")
NOMBRES = {"lead": "Lead melódico", "psico": "Lead psicodélico", "morph": "Morph", "acido": "Ácido", "perc": "Percusión", "rise": "Rise", "fx": "FX"}

TABLAS = ("DEFAULT|BASIC SHAPES|SAW>SQUARE|MODEL D|SOLINA VIOLA|BIG SLAB|808 SUB|TRI SUB|ACID|4088|BASIC MG|JNO|HARMONICS|FFT ADD 3RDS|LONGREECE|REESE|"
          "RAZOR|SCREAM|FMFM|BASIC OPL|DX BRASS 2|FM PIANO|MEMORY ORGAN|HARDWARE|MARIO|YOY64|MONSTER 1|REESEY MESS|BOWED METAL|OOH YAH OO|ICANHASKICK|"
          "DUDA CHOIR|S1 PACK 1|S1 PACK 2|PWM JUNO|HARM SERIES|MATRIXY C64|PERFECT SQ|SUBBASS 1|PWM C64|NATIVE CURSE|BOTTLEBLOW|DEBUSSY|PWM MDC|"
          "VINTAGESYNTH|FFT ADD 4THS|SWEEP20|FRED BASS|E YEAH|FM SPLAT|PRIME|SAW ROUNDED|FFT ADD 2NDS|RETRO SPEAK|NICE PLUGGER|NU SKOOL RAV|"
          "S1 PRESETS 1|S1 PRESETS 2|RULE 90|RULE 90 ZOOM|RULE 60 ROT|RULE 150|RULE 90 TWIN|RULE 30|SHRUBBY|ADDITIVE").split("|")
WARPS = ("OFF|SYNC|SYNC WIN|BEND+|BEND-|BEND+/-|PWM|ASYM+|ASYM-|ASYM+/-|FLIP|MIRROR|REMAP 8SQR|REMAP 16SQR|REMAP FLAT|REMAP BLACK|QUANTIZE|PD (B)|"
         "FM (NOISE)|FM (SUB)|AM (B)|AM (NOISE)|AM (SUB)|RM (B)|RM (NOISE)|RM (SUB)|SYNC 1/2 WIN|FM (B)|REMAP 2SAW|REMAP 3SAW|REMAP 4SAW|REMAP 8SAW|"
         "REMAP 12SAW|REMAP 16SAW|REMAP 4TRI|REMAP 8TRI|REMAP 12TRI|REMAP 16TRI|REMAP KNEE|REMAP PEAK|REMAP PEAK2|REMAP PEAK4|REMAP PEAK8|REMAP 1SIN|"
         "REMAP 2SIN|REMAP 3SIN|REMAP 4DOWN|REMAP HOLD|REMAP CHIRP|REMAP RAND").split("|")
FILTROS = ("LP 6|LP 12|LP 24|MG LOW 6|MG LOW 12|MG LOW 18|MG LOW 24|MG LADDER|MG DIRTY|ACID LADDER|FRENCH LP|HP 6|HP 12|HP 24|BP 12|BP 24|PEAK 12|PEAK 24|"
           "NOTCH 12|NOTCH 24|BANDREJECT|ALLPASSES|REVERB|COMB +|COMB -|COMB L6+|COMB L6-|COMB H6+|COMB H6-|COMB HL6+|COMB HL6-|FLANGE +|FLANGE -|"
           "FLANGE L6+|FLANGE L6-|FLANGE H6+|FLANGE H6-|FLANGE HL6+|FLANGE HL6-|PHASE 12+|PHASE 12-|PHASE 24+|PHASE 24-|PHASE 36+|PHASE 36-|PHASE 48+|"
           "PHASE 48-|PHS48 L6+|PHS48 L6-|PHS48 H6+|PHS48 H6-|PHS48 HL6+|PHS48 HL6-|FLG PHS +|FLG PHS -|L+H 6|L+H 12|L+B 12|L+P 12|L+N 12|H+B 12|H+P 12|"
           "H+N 12|B+P 12|B+N 12|P+P 12|P+N 12|N+N 12|L/B/H 12|L/B/H 24|L/P/H 12|L/P/H 24|L/N/H 12|L/N/H 24|B/P/N 12|B/P/N 24|FORMANT I|FORMANT II|"
           "FORMANT III|POLY LP 12|POLY LP 24|POLY BP 12|POLY BP 24|POLY HP 12|POLY HP 24").split("|")
DISTORSION = "OFF|TUBE|SOFT CLIP|HARD CLIP|DIODE 1|DIODE 2|LINEAR FOLD|SINE FOLD|ZERO-SQUARE|DOWNSAMPLE|ASYM|RECTIFY|SINE SHAPER|STOMP BOX|TAPE SAT.|SOFT SAT.".split("|")
RITMOS = ("32 bar|24 bar|32 bar t|16 bar|12 bar|16 bar t|8 bar|6 bar|8 bar t|4 bar|3 bar|4 bar t|2 bar|1.5 bar|2 bar t|bar|1/2.|bar t|1/2|1/4.|1/2 t|1/4|"
          "1/8.|1/4 t|1/8|1/16.|1/8 t|1/16|1/32.|1/16 t|1/32|1/64.|1/32 t|1/64|1/128.|1/64 t|1/128|1/256.|1/128 t|1/256|1/512.|1/256 t|fast").split("|")
TIEMPOS = "1/64 t|1/128.|1/64|1/32 t|1/64.|1/32|1/16 t|1/32.|1/16|1/8 t|1/16.|1/8|1/4 t|1/8.|1/4|1/2 t|1/4.|1/2".split("|")
FUENTES = ("-|ENV 1|ENV 2|ENV 3|LFO 1|LFO 2|LFO 3|LFO 4|MACRO 1|MACRO 2|MACRO 3|MACRO 4|CHAOS 1X|CHAOS 1Y|CHAOS 2X|CHAOS 2Y|VELOCITY|NOTE|MOD WHEEL|AFTERTOUCH|"
           "BEND|CC2 BREATH|CC5 GLIDE|RAND|VOICE MOD|FIXED").split("|")
DESTINOS = ("-|A WT POS|A WARP|A SEMI|A FINE|B WT POS|B WARP|B SEMI|B FINE|CUTOFF|RES|DRIVE|FAT|LFO1 RATE|LFO1 SKEW|LFO2 RATE|LFO2 SKEW|HYP RATE|HYP DETUNE|"
            "HYP MIX|DIM SIZE|DIM MIX|DIST DRIVE|DIST MIX|DIST FREQ|FLG RATE|FLG DEPTH|FLG FDBK|FLG MIX|PHS RATE|PHS FREQ|PHS DEPTH|PHS FDBK|PHS MIX|"
            "CHO RATE|CHO DEPTH|CHO FDBK|CHO MIX|DLY FDBK|DLY FREQ|DLY MIX|COMP THRESH|OTT DEPTH|COMP MIX|REV SIZE|REV DECAY|REV HICUT|REV MIX|EQ FREQ 1|"
            "EQ GAIN 1|EQ FREQ 2|EQ GAIN 2|FXF CUTOFF|FXF RES|FXF DRIVE|FXF MIX|LFO3 RATE|LFO3 SKEW|LFO4 RATE|LFO4 SKEW|A OCT|B OCT|A COARSE|B COARSE|"
            "MAST TUNE|A LEVEL|B LEVEL|SUB LEVEL|NOISE LEVEL|A DETUNE|B DETUNE|FILTER MIX|AMP").split("|")
N_DESTINOS = 205

# nombre -> (NRPN, valor de partida). Un valor de lista va por su posición entre 0 y 1.
LISTAS = {"a_tabla": TABLAS, "b_tabla": TABLAS, "a_warp": WARPS, "b_warp": WARPS, "filtro": FILTROS, "dist": DISTORSION, "l1": RITMOS, "l2": RITMOS,
          "l3": RITMOS, "l4": RITMOS, "dly_l": TIEMPOS, "dly_r": TIEMPOS, "dly": "OFF|NORMAL|PING-PONG|TAP|LOFI|LOFI PP|LOFI TAP".split("|"),
          "rev": ["OFF", "PLATE", "HALL"], "sub_forma": "SINE|TRIANGLE|SQUARE|SAW|ROUND RECT|PULSE".split("|"),
          "ruido_color": "WHITE|PINK|BROWN|BLUE|CRUSH|RADIO|SID".split("|")}
for _k in ("l1", "l2", "l3", "l4"):
    LISTAS[_k + "_modo"], LISTAS[_k + "_azar"] = ["FREE", "RETRIG", "ENVELOPE"], ["OFF", "S&H", "SMOOTH"]
ENTEROS = {"a_voces": (1, 8), "b_voces": (1, 8), "a_oct": (-4, 4), "b_oct": (-4, 4), "a_semi": (-12, 12), "b_semi": (-12, 12), "a_fino": (-100, 100),
           "b_fino": (-100, 100), "a_rango": (0, 48), "b_rango": (0, 48), "sub_oct": (-4, 4)}
P = {}
for _o, _b in (("a", 0), ("b", 13)):
    for _i, (_k, _v) in enumerate((("tabla", "BASIC SHAPES"), ("pos", 0), ("warp", "OFF"), ("warp_q", 0), ("nivel", .75 if _o == "a" else 0), ("voces", 1), ("detune", .25),
                                   ("blend", .75), ("ancho", 1), ("oct", 0), ("semi", 0), ("fino", 0), ("rango", 2))):
        P[f"{_o}_{_k}"] = (_b + _i, _v)
P.update({"sub_forma": (26, "SINE"), "sub_oct": (27, -1), "sub": (28, 0), "ruido_color": (29, "WHITE"), "ruido": (30, 0), "filtro": (31, "MG LOW 24"),
          "corte": (32, 1), "reso": (33, .1), "drive": (34, 0), "fat": (35, 0), "f_mix": (36, 1), "sigue": (37, 0), "env2": (38, .5)})
for _e, _b in (("e1", 39), ("e2", 47), ("e3", 280)):
    for _i, (_k, _v) in enumerate((("a", .11), ("h", 0), ("d", .5), ("s", 1 if _e == "e1" else 0), ("r", .3), ("ca", .5), ("cd", .665), ("cr", .665))):
        P[f"{_e}_{_k}"] = (_b + _i, _v)
for _n, (_b, _forma, _azar, _suave, _hondo) in enumerate(((55, 212, 264, 288, 292), (60, 217, 265, 289, 293), (202, 222, 266, 290, 294), (207, 227, 267, 291, 295)), 1):
    for _i, (_k, _v) in enumerate((("", "bar"), ("_bpm", 1), ("_modo", "FREE"), ("_lado", .5), ("_fase", 0))):
        P[f"l{_n}{_k}"] = (_b + _i, _v)
    for _i, (_k, _v) in enumerate((("_desde", 0), ("_alto", 1), ("_hasta", 0), ("_px", 0), ("_py", 0))):
        P[f"l{_n}{_k}"] = (_forma + _i, _v)
    P.update({f"l{_n}_azar": (_azar, "OFF"), f"l{_n}_suave": (_suave, 0), f"l{_n}_hondo": (_hondo, 1)})
P.update({"vol": (89, .45), "mono": (90, 0), "legato": (91, 0), "glide": (92, 0), "glide_siempre": (93, 0), "glide_parejo": (94, 0), "escala_llave": (95, 0),
          "dist": (97, "OFF"), "dist_drive": (98, .2), "dist_mix": (99, .5), "dist_nivel": (100, .5), "dist_f": (101, 0), "dist_fr": (102, .5), "dist_q": (103, .5), "dist_lh": (104, 0),
          "cho": (105, 0), "cho_vel": (106, .35), "cho_hondo": (107, .5), "cho_fb": (108, .1), "cho_mix": (109, .3), "cho_d1": (110, .25), "cho_d2": (111, .1), "cho_lp": (112, .7),
          "dly": (113, "OFF"), "dly_l": (114, "1/8."), "dly_r": (115, "1/8"), "dly_fb": (116, .4), "dly_mix": (117, .2), "dly_bpm": (118, 1), "dly_link": (119, 0), "dly_fr": (120, .55), "dly_bw": (121, .6),
          "comp": (122, 0), "rev": (129, "OFF"), "rev_tam": (130, .5), "rev_cola": (131, .45), "rev_ancho": (132, 1), "rev_mix": (133, .18), "rev_bajos": (134, .35), "rev_agudos": (135, .35),
          "rev_gira": (136, .25), "arp": (137, 0), "arp_latch": (145, 0), "rev_damp": (146, .3), "az_corte": (147, 0), "az_tono": (148, 0), "az_pan": (149, 0), "az_vol": (150, 0),
          "hyper": (151, 0), "dim_mix": (157, 0), "flanger": (158, 0), "phaser": (165, 0), "pha_bpm": (166, 1), "pha_vel": (167, .1), "pha_hondo": (168, .5), "pha_fr": (169, .4),
          "pha_fb": (170, .6), "pha_ancho": (171, .5), "pha_mix": (173, .5), "ott": (174, 0), "eq": (179, 0), "fx_filtro": (188, 0),
          "m1": (272, 0), "m2": (273, 0), "m3": (274, 0), "m4": (275, 0), "fa": (276, 1), "fb": (277, 1), "fn": (278, 1), "fs": (279, 1),
          "f_estereo": (296, .5), "a_pan": (362, .5), "b_pan": (363, .5), "a_fase": (364, .5), "b_fase": (365, .5), "a_suelta": (366, 1), "b_suelta": (367, 1), "ruido_tono": (368, .5),
          "acorde": (369, 0), "pump": (371, 0), "clip_mix": (399, 0), "a_salta": (403, 0), "b_salta": (404, 0)})
MAX_MODS = 16


def ranura(s):
    """Los cuatro NRPN de una conexión (1 a 16): fuente, destino, cantidad y si va a los dos lados."""
    return (65 + 3 * (s - 1), 66 + 3 * (s - 1), 67 + 3 * (s - 1), 194 + s - 1) if s <= 8 else (232 + 3 * (s - 9), 233 + 3 * (s - 9), 234 + 3 * (s - 9), 256 + s - 9)


def aux(s):
    """Segunda fuente, su modo, y las curvas de la conexión y de la segunda fuente. Las curvas al centro: en 0 casi no modulan."""
    return tuple(298 + 4 * (s - 1) + k for k in range(4))


# --- De oído a perilla --------------------------------------------------------------------------------------------------
def hz(f):
    return max(0.0, min(1.0, math.log(max(8, f) / 8) / math.log(22094 / 8)))


def seg(t):
    return max(0.0, min(1.0, (t / 32) ** .2))


def glide(t):
    return max(0.0, min(1.0, (t / 8) ** .2))


def tablas(propias=()):
    """La lista de tablas como la tiene la máquina: las del usuario van antes de la última de fábrica (`shrub_banco`)."""
    return TABLAS[:-1] + [t["n"] for t in propias] + TABLAS[-1:]


def valor(k, v, propias=()):
    """El valor de un parámetro, de 0 a 1."""
    if k in LISTAS:
        lista = tablas(propias) if k in ("a_tabla", "b_tabla") else LISTAS[k]
        if v not in lista:                           # una tabla propia que ya no está cargada: una parecida, no un error
            v = "BASIC MG" if k in ("a_tabla", "b_tabla") else P[k][1]
        return lista.index(v) / (len(lista) - 1)
    if k in ENTEROS:
        lo, hi = ENTEROS[k]
        return (max(lo, min(hi, v)) - lo) / (hi - lo)
    return max(0.0, min(1.0, float(v)))


# --- Las recetas --------------------------------------------------------------------------------------------------------
# Las tablas, por carácter: las orgánicas primero, que es lo que el usuario prefiere.
CALIDAS = ("BASIC MG", "MODEL D", "JNO", "SAW>SQUARE", "SAW ROUNDED", "SOLINA VIOLA", "PWM JUNO", "VINTAGESYNTH")
MORPHS = ("SOLINA VIOLA", "HARMONICS", "DUDA CHOIR", "OOH YAH OO", "BOWED METAL", "DEBUSSY", "HARM SERIES", "FFT ADD 3RDS", "FFT ADD 4THS", "LONGREECE", "MEMORY ORGAN", "BOTTLEBLOW", "PRIME")
PSICO = ("FMFM", "MATRIXY C64", "E YEAH", "RETRO SPEAK", "SWEEP20", "OOH YAH OO", "NATIVE CURSE", "BASIC OPL", "HARMONICS", "SHRUBBY", "S1 PACK 1", "FM SPLAT")
ACIDAS = ("ACID", "BASIC MG", "SAW>SQUARE", "MODEL D", "FMFM", "PWM C64")
GOLPES = ("FM PIANO", "BOWED METAL", "BASIC OPL", "BOTTLEBLOW", "HARMONICS", "TRI SUB", "FM SPLAT", "DX BRASS 2")
LOCAS = ("SCREAM", "RAZOR", "MARIO", "YOY64", "MONSTER 1", "HARDWARE", "REESE", "SHRUBBY")


# Cuánto suena cada tabla y cada filtro (dB, medido en el motor del editor con la misma nota): para que los parches salgan parejos.
TABLA_DB = (-19, -24, -20, -22, -23, -18, -19, -27, -31, -27, -22, -27, -41, -32, -27, -33, -30, -28, -27, -25, -32, -25, -26, -23, -24, -25, -25, -39, -49, -24, -24, -31, -27, -27, -24,
            -41, -28, -43, -20, -30, -46, -27, -26, -24, -25, -33, -30, -46, -29, -35, -24, -21, -28, -40, -21, -33, -34, -31, -76, -75, -76, -75, -51, -76, -34, -31)
FILTRO_DB = (-20, -26, -26, -25, -25, -26, -26, -21, -25, -19, -30, -30, -35, -36, -34, -37, -26, -26, -20, -20, -19, -23, -13, -27, -28, -28, -28, -27, -28, -27, -28, -23, -26, -28, -28, -23, -26, -26,
             -29, -25, -25, -31, -19, -27, -23, -20, -31, -28, -28, -20, -31, -19, -33, -27, -27, -20, -19, -47, -19, -19, -68, -28, -28, -27, -27, -19, -19, -20, -19, -19, -19, -19, -19, -19, -27, -30,
             -32, -38, -17, -26, -26, -34, -37, -35, -36)
TIPO_DB = {"lead": 4, "psico": 5, "morph": -5, "acido": 6, "perc": -3, "rise": -8, "fx": 0}


def volumen(tipo, v, propias=()):
    """El volumen que deja el parche parejo con los demás."""
    db = next((t["db"] for t in propias if t["n"] == v["a_tabla"]), None)
    db = (TABLA_DB[TABLAS.index(v["a_tabla"])] if db is None else db) + FILTRO_DB[FILTROS.index(v.get("filtro", "MG LOW 24"))] + 26 + TIPO_DB[tipo]
    return max(.28, min(.95, .5 * 10 ** ((-20 - db) / 40)))


def _lead(r, v, m, w):
    dos = r.random() < .7
    v.update(a_tabla=r.choice(CALIDAS), a_pos=r.uniform(.05, .6), a_voces=r.choice((2, 3, 4)), a_detune=r.uniform(.12, .28), a_nivel=.62, mono=1, legato=1,
             glide=glide(r.uniform(.01, .05)), filtro=r.choice(("MG LOW 18", "MG LOW 24", "MG LADDER", "LP 12", "FRENCH LP")), corte=hz(r.uniform(140, 420)), reso=r.uniform(.15, .38),
             env2=.5 + r.uniform(.05, .1), e2_a=seg(r.choice((.0005, .0005, .03))), e2_d=seg(r.uniform(.18, .45)), e2_s=r.uniform(.05, .3), e2_r=seg(.2),
             e1_a=seg(r.uniform(.001, .006)), e1_d=seg(r.uniform(.4, .9)), e1_s=r.uniform(.55, .8), e1_r=seg(r.uniform(.08, .2)), drive=r.uniform(.05, .3),
             l1=r.choice(("4 bar", "8 bar", "2 bar")), l2_bpm=0, l2_modo="RETRIG", dly=r.choice(("PING-PONG", "NORMAL")), dly_mix=r.uniform(.12, .24), dly_fb=r.uniform(.3, .48), rev=r.choice(("PLATE", "HALL")), rev_mix=r.uniform(.08, .18))
    v["l2_hz"] = r.uniform(4.6, 5.8)
    if dos:
        v.update(b_tabla=r.choice(CALIDAS), b_pos=r.uniform(0, .5), b_nivel=r.uniform(.3, .5), b_oct=r.choice((-1, 0, 0, 1)), b_fino=r.randint(-9, 9), b_voces=r.choice((1, 2)))
    m += [["LFO 1", "CUTOFF", r.uniform(.05, .11) * w, 1], ["LFO 1", "A WT POS", r.uniform(.08, .22) * w, 1], ["LFO 2", "A FINE", r.uniform(.015, .04), 1], ["VELOCITY", "CUTOFF", r.uniform(.05, .12), 0]]


def _psico(r, v, m, w):
    _lead(r, v, m, w)
    v.update(a_tabla=r.choice(PSICO), a_pos=r.uniform(.1, .7), a_warp=r.choice(("SYNC", "BEND+/-", "ASYM+", "FM (B)", "PWM", "MIRROR", "REMAP 2SIN")), a_warp_q=r.uniform(.08, .4), a_voces=r.choice((1, 2, 2)),
             b_tabla=r.choice(("BASIC SHAPES", "HARMONICS")), b_nivel=r.uniform(0, .25), b_oct=r.choice((0, 1)), filtro=r.choice(("MG LADDER", "BP 12", "PHS48 L6+", "FORMANT I", "MG LOW 18", "LP 24")),
             corte=hz(r.uniform(140, 390)), reso=r.uniform(.3, .55), l3=r.choice(("1/4", "1/8.", "1/2", "1/8")), l3_lado=r.uniform(.3, .7), phaser=int(r.random() < .45), pha_mix=r.uniform(.25, .5))
    m += [["LFO 3", "A WARP", r.uniform(.08, .26) * w, 1], ["ENV 2", "A WT POS", r.uniform(-.3, .35) * w, 0]]


def _morph(r, v, m, w):
    a, b = r.sample(MORPHS, 2)
    v.update(a_tabla=a, a_pos=r.uniform(.02, .2), b_tabla=b, b_pos=r.uniform(.1, .6), a_nivel=.6, b_nivel=r.uniform(.3, .5), b_oct=r.choice((-1, 0, 0)), b_fino=r.randint(-7, 7), a_voces=r.choice((2, 3)), b_voces=2,
             a_detune=r.uniform(.1, .24), b_detune=r.uniform(.1, .24), filtro=r.choice(("LP 12", "MG LOW 12", "MG LOW 18", "LP 24", "PHS48 L6+")), corte=hz(r.uniform(700, 2200)), reso=r.uniform(.08, .28), env2=.5 + r.uniform(.03, .1),
             e1_a=seg(r.uniform(.02, .35)), e1_s=r.uniform(.75, 1), e1_r=seg(r.uniform(.3, 1.2)), e2_a=seg(r.uniform(.1, .8)), e2_d=seg(r.uniform(1, 4)), e2_s=.4, mono=1, legato=1, glide=glide(r.uniform(.02, .12)),
             l1=r.choice(("8 bar", "16 bar", "4 bar")), l2=r.choice(("6 bar", "3 bar", "12 bar")), l3=r.choice(("2 bar", "bar")), cho=1, cho_mix=r.uniform(.15, .35), rev="HALL", rev_mix=r.uniform(.2, .34), rev_tam=.7,
             dly="PING-PONG", dly_mix=r.uniform(.1, .22))
    m += [["LFO 1", "A WT POS", r.uniform(.35, .75) * w, 0], ["LFO 2", "B WT POS", r.uniform(.15, .35) * w, 1], ["LFO 2", "CUTOFF", r.uniform(.05, .12) * w, 1], ["LFO 3", "B LEVEL", r.uniform(.08, .2), 1]]


def _acido(r, v, m, w):
    v.update(a_tabla=r.choice(ACIDAS), a_pos=r.uniform(0, .5), a_nivel=.7, a_warp=r.choice(("OFF", "OFF", "SYNC", "PWM", "FM (SUB)")), a_warp_q=r.uniform(.05, .3), mono=1, legato=1, glide=glide(r.uniform(.03, .07)),
             filtro=r.choice(("ACID LADDER", "ACID LADDER", "MG DIRTY", "MG LADDER")), corte=hz(r.uniform(180, 480)), reso=r.uniform(.55, .78), drive=r.uniform(.2, .5), env2=.5 + r.uniform(.13, .24), e2_d=seg(r.uniform(.12, .32)),
             e1_d=seg(r.uniform(.2, .5)), e1_s=r.uniform(.1, .4), e1_r=seg(.05), dist=r.choice(("TUBE", "DIODE 1", "TAPE SAT.", "SOFT CLIP")), dist_drive=r.uniform(.15, .45), dist_mix=r.uniform(.4, .8),
             l1=r.choice(("4 bar", "8 bar")), dly="NORMAL", dly_l="1/8.", dly_mix=r.uniform(.06, .16))
    m += [["LFO 1", "CUTOFF", r.uniform(.08, .17) * w, 1], ["VELOCITY", "CUTOFF", r.uniform(.1, .2), 0], ["VELOCITY", "RES", r.uniform(.05, .15), 0], ["LFO 1", "A WT POS", r.uniform(.1, .35) * w, 1]]


def _perc(r, v, m, w):
    v.update(a_tabla=r.choice(GOLPES), a_pos=r.uniform(0, .7), a_nivel=.8, b_tabla="BASIC SHAPES", b_nivel=0, a_warp=r.choice(("OFF", "FM (B)", "FM (NOISE)", "ASYM+")), a_warp_q=r.uniform(.05, .3), a_suelta=0, ruido=r.uniform(0, .3),
             ruido_color=r.choice(("PINK", "WHITE", "BROWN")), filtro=r.choice(("BP 12", "LP 12", "COMB L6+", "MG LOW 12")), corte=hz(r.uniform(700, 2600)), reso=r.uniform(.15, .45), env2=.5 + r.uniform(.03, .12), e2_d=seg(r.uniform(.03, .09)),
             e1_a=0, e1_d=seg(r.uniform(.08, .26)), e1_s=0, e1_r=seg(.07), mono=1, rev="PLATE", rev_mix=r.uniform(.05, .14), rev_tam=.25)
    m += [["ENV 2", "A COARSE", r.uniform(.02, .2), 0], ["ENV 2", "A WT POS", r.uniform(-.3, .4) * w, 0], ["VELOCITY", "CUTOFF", r.uniform(.08, .2), 0], ["RAND", "A WT POS", r.uniform(.03, .1) * w, 1]]


def _rise(r, v, m, w):
    v.update(a_tabla=r.choice(MORPHS + PSICO), a_pos=.05, a_voces=r.choice((3, 5)), a_detune=r.uniform(.2, .4), a_nivel=.55, ruido=r.uniform(.2, .5), ruido_color=r.choice(("WHITE", "PINK")), filtro=r.choice(("LP 24", "BP 12", "MG LADDER", "PHS48 L6+")),
             corte=hz(r.uniform(250, 480)), reso=r.uniform(.25, .5), e1_a=seg(r.uniform(.3, 1)), e1_s=1, e1_r=seg(.4), env2=.5 + r.uniform(.2, .28), e2_s=1, l1="4 bar", l1_modo="ENVELOPE", l1_lado=1, l2=r.choice(("1/8", "1/16", "1/4")), l2_modo="RETRIG",
             rev="HALL", rev_mix=r.uniform(.25, .4), rev_tam=.8, dly="PING-PONG", dly_mix=.18)
    v["e2_a"] = seg(6.8)                             # el filtro sube con la envolvente 2, de a poco, en unos cuatro compases
    m += [["LFO 1", "CUTOFF", r.uniform(.1, .2), 0], ["ENV 2", "A WT POS", r.uniform(.5, .9), 0], ["ENV 2", "MAST TUNE", r.choice((.0, .12, .25)), 0], ["LFO 2", "AMP", r.uniform(.1, .4) * w, 1]]


def _fx(r, v, m, w):
    v.update(a_tabla=r.choice(PSICO + LOCAS), a_pos=r.random(), a_warp=r.choice([x for x in WARPS if x != "OFF"]), a_warp_q=r.uniform(.2, .8), a_nivel=.7, b_tabla=r.choice(LOCAS), b_nivel=r.uniform(0, .4), b_semi=r.choice((0, 7, -5, 12)),
             filtro=r.choice(("BP 12", "COMB L6+", "PHS48 L6+", "FORMANT II", "LP 24", "FLANGE L6+")), corte=hz(r.uniform(900, 4000)), reso=r.uniform(.3, .6), env2=.5 - r.uniform(.05, .25), e2_d=seg(r.uniform(.6, 2.5)), e1_d=seg(r.uniform(1, 4)), e1_s=.15,
             e1_r=seg(r.uniform(.5, 1.5)), l1=r.choice(("1/8", "1/16", "1/8 t", "1/4")), l1_modo="RETRIG", l2="bar", l2_modo="ENVELOPE", l2_lado=0, l3=r.choice(("1/16", "1/8")), l3_azar="S&H", dly="PING-PONG", dly_mix=r.uniform(.2, .35), dly_fb=r.uniform(.45, .62),
             rev="HALL", rev_mix=r.uniform(.25, .4))
    m += [["LFO 1", "A WARP", r.uniform(.2, .6) * w, 1], ["LFO 2", "MAST TUNE", r.uniform(-.3, .3) * w, 0], ["LFO 3", "A WT POS", r.uniform(.1, .5) * w, 1], ["LFO 3", "CUTOFF", r.uniform(.05, .2), 1]]


RECETAS = {"lead": _lead, "psico": _psico, "morph": _morph, "acido": _acido, "perc": _perc, "rise": _rise, "fx": _fx}


def _con_propias(tipo, seed, v, propias):
    """Cambia la tabla del oscilador A (y a veces la del B) por una del usuario. Con azar propio: lo demás del parche queda igual."""
    r = random.Random(f"shrub-propias:{tipo}:{seed}")
    # las que ya usa en parches de este tipo pesan el triple; las casi mudas no entran
    bolsa = [t["n"] for t in propias if t["db"] > -45 for _ in range(3 if tipo in t["p"] else tipo in t["u"])]
    a, b, na, nb = r.random(), r.random(), r.choice(bolsa or [""]), r.choice(bolsa or [""])
    if bolsa and a < .6:
        v["a_tabla"] = na
    if bolsa and b < .35 and v.get("b_nivel", 0) > .1 and nb != v["a_tabla"]:
        v["b_tabla"] = nb


def macro_filtro(v):
    """La Macro 1 abre el filtro: se suma a lo que ya lo mueva (envolvente, LFO o el corte automatizado) y en cero no cambia nada.
    Llega a unos 6 kHz, como en los parches del usuario; el pasabanda menos, porque más arriba el sonido se adelgaza. En los filtros
    de fase, peine y flanger el corte mueve el color, no abre."""
    f, c = v.get("filtro", P["filtro"][1]), v.get("corte", 1)
    return ["MACRO 1", "CUTOFF", round(max(.08, .68 - c) if f.startswith("BP") else max(.2, .84 - c), 3), 0]


def generar(tipo, seed, aventura=50, propias=()):
    """Un parche desde cero. La misma seed (con las mismas tablas propias) da siempre el mismo. `aventura`: cuánto se mueve y,
    arriba de 70, tablas y warps raros."""
    r = random.Random(f"shrub:{tipo}:{seed}")
    v, m, w = {}, [], .4 + aventura / 83
    RECETAS[tipo](r, v, m, w)
    raro, otra, warp = r.random(), r.choice(LOCAS + PSICO), r.choice(WARPS[1:])
    if aventura > 70 and raro < (aventura - 70) / 40:
        v.update(a_tabla=otra, a_warp=warp, a_warp_q=max(.15, v.get("a_warp_q", .2)))
    if v.get("l2_hz"):
        v["l2"] = (v.pop("l2_hz") / 100) ** .25        # suelto, en Hz: el vibrato no va con el pulso
    if propias:
        _con_propias(tipo, seed, v, propias)
    v["vol"] = volumen(tipo, v, propias)
    return {"tipo": tipo, "seed": str(seed), "aventura": aventura, "v": {k: round(x, 4) if isinstance(x, float) else x for k, x in v.items()},
            "mods": [[a, b, round(max(-1.0, min(1.0, c)), 3), d] for a, b, c, d in m if c][:MAX_MODS - 1] + [macro_filtro(v)]}


def pares(p, propias=()):
    """[[NRPN, valor de 14 bits]]: el sonido entero. Primero calla el volumen y al final lo sube, para que el cambio no salte."""
    crudo = lambda x: round(max(0.0, min(1.0, x)) * 16383)      # noqa: E731
    res, v = [[P["vol"][0], 0]], p["v"]
    # el reloj o los Hz de cada LFO antes que su velocidad, que se lee según eso
    for k in sorted(P, key=lambda k: not k.endswith("_bpm")):
        if k == "vol":
            continue
        x = v.get(k, P[k][1])
        res.append([P[k][0], crudo(x if k in LISTAS and not isinstance(x, str) else valor(k, x, propias))])
    for s in range(1, MAX_MODS + 1):
        f, d, q, b = p["mods"][s - 1] if s <= len(p["mods"]) else ("-", "-", 0, 0)
        n = ranura(s)
        res += [[n[2], 8192]] + [[x, y] for x, y in zip(aux(s), (0, 0, 8192, 8192))] + [[n[0], crudo(FUENTES.index(f) / (len(FUENTES) - 1))], [n[1], crudo(DESTINOS.index(d) / (N_DESTINOS - 1))], [n[3], 16383 if b else 0],
                                                            [n[2], crudo(.5 + q / 2)]]
    return res + [[P["vol"][0], crudo(v.get("vol", P["vol"][1]))]]


def como_cc(ps):
    """Los NRPN como CC: [(cc, valor)]. Al final se suelta el NRPN, para que otro CC 6 no mueva nada."""
    return [c for n, x in ps for c in ((99, n >> 7), (98, n & 127), (6, x >> 7), (38, x & 127))] + [(99, 127), (98, 127)]
