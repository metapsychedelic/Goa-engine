"""Template 10 · Psy fills (banco FROM GOA TO PSYT original). 16 escenas, 240 compases a 140 BPM.

Los nombres y compases deben coincidir con goa/plantillas.py «template10» (se comprueba al armar).
Uso: python3 herramientas/circuit_fills_t10.py salida.ncs

Antes: template de prueba (16 escenas, 240 compases a 140 BPM) con fills de bombo al final de cada
escena, caja con ghost notes que evoluciona y crash a la vuelta. Para Web Tracks / Circuit Tracks.

Pistas de batería (8 patrones cada una):
  Drum 1 bombo · P1 vacío · P2-P5 groove de 16 con fill A · P6-P8 groove de 16 con fill B
          (patrones a 1/4 y 1/8 de velocidad para que 16 compases quepan en pocos patrones)
  Drum 2 caja  · C1 vacío · C2-C7 escena de 16: crash + caja limpia que va sumando ghosts
          hasta abrirse en el fill · C8 libre
  Drum 3 hats  · H1 vacío · H2-H8 variaciones de 2 compases (contratiempo, semicorcheas,
          acento de a 3, ride de baterista, ride que conversa, subida)
  Drum 4 perc  · Q1 vacío · Q2-Q4 shaker y percusión · Q5-Q8 redoble de caja del rise (8 compases)
Synth 1 = regla del largo (vacío) · MIDI 1 y 2 = nota larga F2 que dispara a Yantra.
"""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import circuit_cancion as cc                                       # noqa: E402
from circuit_tracks import ncs_parser as ncs                       # noqa: E402
from circuit_tracks.song import parse_song, song_to_ncs           # noqa: E402
from goa.plantillas import PLANTILLAS                              # noqa: E402

NORMAL, MITAD, CUARTO = 3, 5, 7
r = random.Random(140)

# Samples FROM GOA TO PSYT
BOMBO, SNARE, CRASH, HAT_MEDIO, HAT_CERRADO, HAT_ABIERTO, RIDE = 4, 23, 40, 36, 32, 35, 39
SHAKER, CONGA, PERC, SNARE_RED = 37, 44, 45, 21
# Lugares nuevos del banco (carpeta «banco final»)
# Con el banco ACTUAL (sin los lugares nuevos): equivalentes de lo que ya tiene FROM GOA TO PSYT
CHH8, OHH3, OHH9, OHH14, META15 = 38, 35, 39, 42, 34     # hat corto · hat abierto · abierto largo · hat fino · cerrado 3
RIDE2, PANDERETA = 39, 43                                  # ride (hat abierto largo) · shaker 2
TONAL_A, TONAL_B = 42, 39                                  # breaks: hat fino y ride muy suaves, afinados, con delay


def h(vel, sample=None, prob=None, micro=None):
    d = {"velocity": max(1, min(127, round(vel)))}
    if sample is not None:
        d["sample"] = sample
    if prob is not None:
        d["probability"] = prob
    if micro is not None:
        d["micro_step"] = micro
    return d


def humano(v, rango=6):
    return v + r.randint(-rango, rango)


# ---------------- Bombo ----------------
def bombo(pasos, cada):
    return {str(i): h(118) for i in range(0, pasos, cada)}


def fill_a():   # compás 15 normal · compás 16: x...x....x..xxxx (retrasado y redoble, afinación que sube)
    s = bombo(16, 4)
    s.update({"16": h(118), "20": h(118), "25": h(108), "28": h(62), "29": h(82, prob=0.75), "30": h(102), "31": h(126)})
    return {"steps": s, "params": {"pitch": {"0": 64, "28": 66, "29": 70, "30": 74, "31": 78}}}


def fill_b():   # compás 15 normal · compás 16: x...x........x + fusas al final
    s = bombo(16, 4)
    s.update({"16": h(118), "20": h(118), "29": h(72), "30": h(92), "31": h(126)})
    return {"steps": s, "params": {"pitch": {"0": 64, "29": 66, "30": 72, "31": 80}}}


K = [{}, {"steps": bombo(32, 1)}, {"steps": bombo(32, 2)}, {"steps": bombo(32, 4)}, fill_a(),
     {"steps": bombo(32, 1)}, {"steps": bombo(24, 1)}, fill_b()]
AJUSTES_K = {1: (CUARTO, 31), 2: (MITAD, 31), 5: (CUARTO, 31), 6: (CUARTO, 23)}   # (velocidad, fin) por patrón
FUSAS_K = {7: (30, 31)}   # pasos del P8 con dos golpes (fusas)


# ---------------- Caja: entra en el Groove A y evoluciona dentro de cada escena ----------------
def compas_caja(ghosts, desde=0):
    """Un compás: caja en 2 y 4 + ghosts (pasos dentro del compás), ghosts suaves y 1 microstep tarde."""
    s = {str(desde + p): h(humano(100, 4)) for p in (4, 12)}
    for p in ghosts:
        s[str(desde + p)] = h(humano(34, 5), micro=1)
    return s


LIMPIO, UNO, DESPUES, ANTES, AMBOS = (), (11,), (1, 2, 9, 10), (2, 3, 10, 11, 14, 15), (2, 3, 6, 7, 10, 11, 14, 15)
c2 = {"0": h(115, CRASH), "12": h(100)}                 # compás 1: crash; la caja calla hasta el 4 para no cortarlo
C = [
    {},
    {"steps": c2},                                                                           # C2: 1 compás
    {"steps": {str(p): h(humano(98, 3)) for p in range(1, 28, 2)}},                          # C3: 2 y 4 a 1/4 (7 compases)
    {"steps": compas_caja(LIMPIO) | compas_caja(UNO, 16)},                                   # C4: casi limpia
    {"steps": compas_caja(DESPUES) | compas_caja(UNO, 16)},                                  # C5: ghosts después del 1 y del 3
    {"steps": compas_caja(ANTES) | compas_caja(DESPUES, 16)},                                # C6: pares antes de cada tiempo
    {"steps": compas_caja(AMBOS)                                                             # C7: compás 15 lleno de ghosts…
     | {"20": h(100), "24": h(40), "26": h(48), "28": h(58), "29": h(70), "30": h(86), "31": h(104)}},   # …16: la caja se abre
    {},
]
AJUSTES_C = {1: (NORMAL, 15), 2: (CUARTO, 27)}   # C2 dura 1 compás, C3 7: 1 + 7 + 4 × 2 = 16


# ---------------- Hats y shaker (una sola pista, 2 compases a velocidad normal) ----------------
# De tus loops: la «a» de cada tiempo se adelanta ~10 %: aquí todo va 1 microstep tarde salvo la «a».
# Contratiempo del 1 y del 3 más fuerte que el del 2 y del 4; la «e» es lo más suave.
def hats(contra_v=100, a_v=0, e_v=0, shaker_ea=False, extra=None, contra=HAT_MEDIO, shaker=SHAKER, empuje=False):
    m = 1 if empuje else None
    s = {}
    for p in range(32):
        b, k = p % 4, p % 16
        if b == 2:
            v = contra_v * (1.0 if k in (2, 10) else 0.82)
            s[str(p)] = h(humano(v, 4), contra, micro=m)
        elif b == 3 and a_v:
            s[str(p)] = h(humano(a_v, 4), shaker if shaker_ea else HAT_CERRADO)   # la «a», sin atraso: empuja
        elif b == 1 and e_v:
            s[str(p)] = h(humano(e_v, 3), shaker if shaker_ea else HAT_CERRADO, micro=m)
    s.update(extra or {})
    return s


ride_caja = {}
for p in range(0, 32, 2):
    k = p % 16
    ride_caja[str(p)] = h(humano(105 if k in (4, 12) else 82 if k in (2, 10) else 68 if p % 4 == 2 else 52, 4), RIDE2)
for p in range(32):
    if p % 4 == 3:
        ride_caja[str(p)] = h(humano(44, 3), SHAKER)

frase = "..X.....x.X....." + "..X...x...x..Xx."
ride_conversa = hats(96, 52, 34, True, empuje=True) | {str(i): h(110 if c == "X" else 80, RIDE) for i, c in enumerate(frase) if c != "."}

ciclo3 = hats(96, 46, 30, contra=META15)
ciclo3.update({str(p): h(humano(92, 4), HAT_CERRADO) for p in range(1, 32, 3) if p % 4})

H = [
    {},
    {"steps": hats(58, contra=CHH8)},                                                     # H2 Intro bombo: cerrado corto y suave
    {"steps": hats(62, contra=OHH14) | {str(p): h(humano(30, 3), SHAKER, prob=0.75) for p in (7, 15, 23, 31)}},   # H3 Build: hat fino suave + shaker en la «a» del 2 y el 4
    {"steps": hats(96, 56, 34, True, {"30": h(90, OHH9)}, contra=OHH3, shaker=PANDERETA)},  # H4 groove: abierto corto, pandereta en la «e» y la «a»
    {"steps": ciclo3},                                                                    # H5 acento de a 3 sobre metal corto
    {"steps": ride_caja},                                                                 # H6 ride de baterista (ride nuevo)
    {"steps": ride_conversa},                                                             # H7 = la escena 14 (Drop), tal cual
    {"steps": {str(p): h(40 + p * 2.6, CHH8) for p in range(32)}},                        # H8 subida: semicorcheas en crescendo
]

# ---------------- Percusión: transición de la intro, toques del break y redoble del rise ----------------
REVERSA, PERC_SUAVE, HAT_CORTO = 61, 45, 38
ZAP_S, BLIP_S = TONAL_B, TONAL_A
# Break: motivo de pocos sonidos (blips y un zap) separados de a 3 semicorcheas, para que el delay
# en corchea con puntillo los encadene; afinaciones distintas por golpe y algunos con probabilidad.
toques = {"2": h(44, BLIP_S), "5": h(34, BLIP_S, prob=0.75), "8": h(40, BLIP_S),
          "22": h(36, ZAP_S), "27": h(28, BLIP_S, prob=0.43), "30": h(34, BLIP_S, prob=0.625)}
envio_toques = {"reverb_send": {k: 95 for k in toques}, "delay_send": {k: 75 for k in toques}}


def redoble_rise(pasos, desde, hasta):
    n = len(pasos)
    return {str(p): h(desde + (hasta - desde) * i / max(1, n - 1), SNARE_RED) for i, p in enumerate(pasos)}


Q = [
    {},
    {"steps": {}},                                                          # Q2: 8 compases de silencio (1/4)
    {"steps": {}},                                                          # Q3: 6 compases de silencio (1/4)
    {"steps": {"24": h(100, REVERSA)}, "params": {"reverb_send": {"24": 70}, "delay_send": {"24": 30}}},  # Q4: reversa al uno
    {"steps": toques, "params": envio_toques | {"pitch": {"2": 52, "5": 52, "8": 60, "22": 46, "27": 48, "30": 56, "31": 64}}},                              # Q5: toques del break
    {"steps": redoble_rise(range(16), 45, 66)},                             # Q6: negras (1/4, 4 compases)
    {"steps": redoble_rise(range(16), 68, 90)},                             # Q7: corcheas (1/8, 2 compases)
    {"steps": redoble_rise(range(32), 92, 127), "params": {"pitch": {str(p): 64 + p for p in range(0, 32, 2)}}},  # Q8: semicorcheas
]
AJUSTES_Q = {1: (CUARTO, 31), 2: (CUARTO, 23), 5: (CUARTO, 15), 6: (MITAD, 15)}
FUSAS_Q = {7: tuple(range(26, 32))}

# ---------------- Canción ----------------
PARTES = [  # (nombre, compases, bombo, caja, hats, perc)
    ("Intro", 16, (1, 1), (1, 1), 1, (2, 4)),
    ("Intro bombo", 16, (2, 5), (1, 1), 2, (1, 1)),
    ("Build", 16, (6, 8), (1, 1), 3, (1, 1)),
    ("Groove A", 16, (2, 5), (2, 7), 4, (1, 1)),
    ("Groove B", 16, (6, 8), (2, 7), 5, (1, 1)),
    ("Groove C", 16, (2, 5), (2, 7), 6, (1, 1)),
    ("Break", 16, (1, 1), (1, 1), 1, (5, 5)),
    ("Rise", 8, (3, 5), (1, 1), 8, (6, 8)),
    ("Climax A", 16, (6, 8), (2, 7), 7, (1, 1)),
    ("Climax B", 16, (2, 5), (2, 7), 6, (1, 1)),
    ("Groove D", 16, (6, 8), (2, 7), 5, (1, 1)),
    ("Break 2", 16, (1, 1), (1, 1), 1, (5, 5)),
    ("Rise 2", 8, (3, 5), (1, 1), 8, (6, 8)),
    ("Drop", 16, (6, 8), (2, 7), 7, (1, 1)),
    ("Groove E", 16, (2, 5), (2, 7), 4, (1, 1)),
    ("Outro", 16, (6, 8), (1, 1), 3, (1, 1)),
]


def armar(ruta):
    patrones = {}
    for i in range(8):
        pistas = {}
        for nombre, lista in (("drum1", K), ("drum2", C), ("drum3", H), ("drum4", Q)):
            if lista[i]:
                datos = cc.pista(lista[i]["steps"], {"drum2": 22, "drum4": 15}.get(nombre, 0), 0)
                if "params" in lista[i]:
                    datos.setdefault("params", {}).update(lista[i]["params"])
                pistas[nombre] = datos
        if i == 0:
            pistas["midi1"] = {"steps": cc.nota_larga()}
            pistas["midi2"] = {"steps": cc.nota_larga()}
        patrones[f"p{i + 1}"] = {"length": 32, "tracks": pistas}
    cancion = {
        "name": "PSY TEMPLATE V3B", "bpm": 140, "swing": 50, "scale": {"root": "F", "type": "phrygian"},
        "sounds": {"drum1": {"sample": BOMBO, "level": 110}, "drum2": {"sample": SNARE, "level": 92},
                   "drum3": {"sample": HAT_MEDIO, "level": 84}, "drum4": {"sample": SNARE_RED, "level": 82}},
        "fx": {"reverb_preset": "hall", "delay_preset": "8th dotted ping pong",
               "reverb_sends": {"drum2": 22, "drum4": 15}, "delay_sends": {}},
        "patterns": patrones,
    }
    p = ncs.parse_ncs_from_bytes(song_to_ncs(parse_song(cancion)))
    # Velocidad y fin por patrón (lo que el formato de canción no tiene)
    for pista_i, ajustes in ((0, AJUSTES_K), (1, AJUSTES_C), (3, AJUSTES_Q)):
        for pat, (vel, fin) in ajustes.items():
            st = ncs.get_drum_pattern(p, pista_i, pat).settings
            st.sync_rate, st.playback_start, st.playback_end = vel, 0, fin
    # Microsteps (el formato de canción no los escribe): atraso = bit del micro tick
    for pista_i, lista in ((1, C), (2, H), (3, Q)):
        for pat, datos in enumerate(lista):
            for paso, golpe in (datos or {}).get("steps", {}).items():
                if golpe.get("micro_step"):
                    ncs.get_drum_pattern(p, pista_i, pat).steps[int(paso)].micro_hits = 1 << golpe["micro_step"]
    # Fusas: dos golpes en el mismo paso (micro ticks 1 y 4)
    for pista_i, fusas in ((0, FUSAS_K), (3, FUSAS_Q)):
        for pat, pasos in fusas.items():
            for s in pasos:
                ncs.get_drum_pattern(p, pista_i, pat).steps[s].micro_hits = 0b001001
    plantilla = PLANTILLAS["template10"]["partes"]
    assert [(n, c) for n, c, *_ in plantilla] == [(n, c) for n, c, *_ in PARTES], "template10: las escenas no coinciden con la plantilla"
    for i, (_, compases, k, c, hh, q) in enumerate(PARTES):
        pistas = {t: (0, 0) for t in range(8)}
        pistas[0] = (0, 7) if compases == 16 else (0, 3)
        for t, (a, b) in zip((4, 5, 7), (k, c, q)):
            pistas[t] = (a - 1, b - 1)
        pistas[6] = (hh - 1, hh - 1)
        ncs.set_scene(p, i, pistas)
    ncs.set_scene_chain(p, 0, len(PARTES) - 1)
    datos = ncs.serialize_ncs(p)
    with open(ruta, "wb") as f:
        f.write(datos)
    return p


if __name__ == "__main__":
    armar(sys.argv[1] if len(sys.argv) > 1 else "goa_template10.ncs")
    print("template10 · Psy fills: 16 escenas, 240 compases")
