"""Templates 11-14 para Circuit Tracks / Web Tracks con el banco FROM GOA TO PSYT modificado.

Los nombres y compases de las escenas salen de goa/plantillas.py (la canción de Yantra y la de
la Circuit son la misma); cada template aquí solo dice el papel y los hats de cada escena.

Uso (con circuit-tracks-tools instalado):
  python3 herramientas/circuit_fills.py carpeta/

Reglas (acordadas con el usuario):
- Intro sin ritmo, con una transición que llega al uno de la escena siguiente.
- «Intro bombo» suave; el beat crece hasta que entra la caja (con crash) en el primer groove.
- Caja (no clap) en 2 y 4; dentro de cada escena de 16 empieza limpia y suma ghosts hasta abrirse en el fill.
- Fill de bombo SOLO en el último compás de cada escena (patrones a distinta velocidad).
- Breaks limpios: pocos sonidos suaves con reverb y delay. Sin congas ni toms. Hats en la grilla.

Pistas (8 patrones cada una):
  Drum 1 bombo: P1 vacío · P2-P5 16 compases con fill A · P6-P8 16 compases con fill B (rise: P3-P5)
  Drum 2 caja:  C1 vacío · C2 crash (1 compás) · C3 2 y 4 a 1/4 (7) · C4-C7 ghosts que crecen (8)
  Drum 3 hats:  H1 vacío · H2 intro bombo · H3 build · H4-H7 grooves · H8 subida
  Drum 4 perc:  Q1 vacío · Q2-Q4 transición de la intro (16) · Q5 break · Q6-Q8 redoble del rise (8)
Lugares del banco en numeración interna (0-63); en Components son uno más.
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

# --- Banco (interno) ---
CHH8, OHH3, OHH9, OHH14, META14, META12, META15, META13 = 0, 2, 8, 9, 10, 11, 12, 14
TRIANGULO, CENCERRO, RIDE, PANDERETA, HAT_WET = 26, 27, 28, 29, 30
TON_A, TON_B, TON_C, TON_D = 56, 57, 58, 59          # Mecha3 Perc 26 · Perc FX 6 · Perc FX 8 · Perc FX 5
SHAKER, HAT_CERRADO, HAT_MEDIO, HAT_CORTO, HAT_FINO = 37, 32, 36, 38, 42
CRASH, SWELL, REVERSA, SNARE_ROLL = 40, 41, 61, 22


class Azar:
    def __init__(self, seed):
        self.r = random.Random(seed)

    def v(self, base, rango=5):
        return max(1, min(127, round(base + self.r.randint(-rango, rango))))


def h(vel, sample=None, prob=None, micro=None):
    d = {"velocity": max(1, min(127, round(vel)))}
    if sample is not None:
        d["sample"] = sample
    if prob is not None:
        d["probability"] = prob
    if micro is not None:
        d["micro_step"] = micro
    return d


# =========================== Bombo ===========================
# Fills de bombo para el último compás (pasos 0-15 del compás): (paso, fuerza, afinación +, fusa)
FILLS = {
    "retrasado": [(0, 118, 0, 0), (4, 118, 0, 0), (9, 108, 0, 0), (12, 62, 2, 0), (13, 82, 6, 0), (14, 102, 10, 0), (15, 126, 14, 0)],
    "silencio_tres": [(0, 118, 0, 0), (4, 118, 0, 0), (8, 118, 0, 0), (13, 70, 2, 0), (14, 92, 6, 0), (15, 124, 10, 0)],
    "cada_3": [(0, 118, 0, 0), (4, 118, 0, 0), (8, 116, 0, 0), (11, 100, 0, 0), (14, 80, 6, 1), (15, 124, 12, 1)],
    "hueco_fusas": [(0, 118, 0, 0), (4, 118, 0, 0), (13, 72, 2, 0), (14, 92, 8, 1), (15, 126, 16, 1)],
    "contratiempo": [(0, 118, 0, 0), (4, 118, 0, 0), (8, 118, 0, 0), (10, 84, 0, 0), (13, 66, 2, 0), (14, 88, 6, 0), (15, 124, 10, 0)],
    "tartamudo": [(0, 118, 0, 0), (4, 118, 0, 0), (8, 118, 0, 0), (12, 120, 0, 0), (13, 46, 0, 0), (14, 84, 4, 0), (15, 124, 8, 1)],
    "galope": [(0, 118, 0, 0), (4, 118, 0, 0), (8, 118, 0, 0), (10, 72, 2, 0), (11, 92, 2, 0), (13, 72, 4, 0), (14, 96, 6, 0), (15, 124, 10, 0)],
    "uno_solo": [(0, 118, 0, 0), (4, 118, 0, 0), (8, 118, 0, 0), (11, 104, 0, 0), (15, 124, 12, 1)],
}


def bombo_pistas(fill_a, fill_b, vel=118):
    def recto(pasos, cada):
        return {str(i): h(vel) for i in range(0, pasos, cada)}

    def con_fill(nombre):
        s = recto(16, 4)
        pitch, fusas = {"0": 64}, []
        for paso, v, sube, fusa in FILLS[nombre]:
            s[str(16 + paso)] = h(v)
            pitch[str(16 + paso)] = 64 + sube
            if fusa:
                fusas.append(16 + paso)
        return {"steps": s, "params": {"pitch": pitch}, "fusas": fusas}

    K = [{}, {"steps": recto(32, 1)}, {"steps": recto(32, 2)}, {"steps": recto(32, 4)}, con_fill(fill_a),
         {"steps": recto(32, 1)}, {"steps": recto(24, 1)}, con_fill(fill_b)]
    ajustes = {1: (CUARTO, 31), 2: (MITAD, 31), 5: (CUARTO, 31), 6: (CUARTO, 23)}
    return K, ajustes


# =========================== Caja ===========================
GHOSTS = {
    "ninguno": (), "uno": (11,), "despues": (1, 2, 9, 10), "antes": (2, 3, 10, 11, 14, 15),
    "ambos": (2, 3, 6, 7, 10, 11, 14, 15), "arrastre": (3, 11, 14, 15), "puntillo": (6, 11, 15),
}


def caja_pistas(az, evolucion, vel=100, ghost_vel=34, apertura=((8, 40), (10, 48), (12, 58), (13, 70), (14, 86), (15, 104))):
    """evolucion: 4 pares (ghosts compás 1, ghosts compás 2) para C4-C7; el último compás de C7 se abre."""
    def compas(ghosts, desde=0):
        s = {str(desde + p): h(az.v(vel, 4)) for p in (4, 12)}
        for p in GHOSTS[ghosts]:
            s[str(desde + p)] = h(az.v(ghost_vel, 5), micro=1)
        return s

    C = [{}, {"steps": {"0": h(115, CRASH), "12": h(vel)}},
         {"steps": {str(p): h(az.v(vel - 2, 3)) for p in range(1, 28, 2)}}]
    for i, (g1, g2) in enumerate(evolucion):
        if i < 3:
            C.append({"steps": compas(g1) | compas(g2, 16)})
        else:
            s = compas(g1) | {"20": h(vel)}
            for p, v in apertura:
                s[str(16 + p)] = h(v)
            C.append({"steps": s})
    C.append({})
    ajustes = {1: (NORMAL, 15), 2: (CUARTO, 27)}
    return C, ajustes


# =========================== Hats (2 compases, grilla) ===========================
def contra(az, v, sample, fuerte_13=True):
    """Contratiempo: el del 1 y el 3 más fuerte que el del 2 y el 4 (de los loops analizados)."""
    return {str(p): h(az.v(v * (1.0 if (p % 16) in (2, 10) or not fuerte_13 else 0.82), 4), sample) for p in range(2, 32, 4)}


def en(az, pasos, v, sample, prob=None, rango=4):
    return {str(p): h(az.v(v, rango), sample, prob) for p in pasos}


def subida(sample, desde=40):
    return {str(p): h(desde + p * (127 - desde) / 31, sample) for p in range(32)}


E = [p for p in range(32) if p % 4 == 1]      # «e»
A = [p for p in range(32) if p % 4 == 3]      # «a»
CONTRA = [p for p in range(32) if p % 4 == 2]


def ride_conversa(v=1.0):
    frase = "..X.....x.X....." + "..X...x...x..Xx."
    return [(i, 110 * v if c == "X" else 80 * v) for i, c in enumerate(frase) if c != "."]


def ride_baterista(az, sample=RIDE):
    s = {}
    for p in range(0, 32, 2):
        k = p % 16
        s[str(p)] = h(az.v(105 if k in (4, 12) else 82 if k in (2, 10) else 68 if p % 4 == 2 else 52, 4), sample)
    s["31"] = h(66, sample, prob=0.625)
    return s


# =========================== Percusión ===========================
def perc_pistas(transicion, break_toques, break_pitch, rise_sample=SNARE_ROLL, rise_pitch=True):
    def red(pasos, a, b):
        n = len(pasos)
        return {str(p): h(a + (b - a) * i / max(1, n - 1), rise_sample) for i, p in enumerate(pasos)}

    envios = {"reverb_send": {k: 95 for k in break_toques}, "delay_send": {k: 78 for k in break_toques}}
    Q = [{}, {"steps": {}}, {"steps": {}}, transicion,
         {"steps": break_toques, "params": envios | {"pitch": break_pitch}},
         {"steps": red(range(16), 45, 66)}, {"steps": red(range(16), 68, 90)},
         {"steps": red(range(32), 92, 127)} | ({"params": {"pitch": {str(p): 64 + p for p in range(0, 32, 2)}}} if rise_pitch else {})]
    ajustes = {1: (CUARTO, 31), 2: (CUARTO, 23), 5: (CUARTO, 15), 6: (MITAD, 15)}
    fusas = {7: tuple(range(26, 32))}
    return Q, ajustes, fusas


# =========================== Escenas ===========================
# papel → (bombo, caja, perc); los hats los elige cada escena
PAPEL = {
    "intro": ((1, 1), (1, 1), (2, 4)),
    "intro_bombo": ("A", (1, 1), (1, 1)),
    "build": ("B", (1, 1), (1, 1)),
    "groove": (None, (2, 7), (1, 1)),
    "break": ((1, 1), (1, 1), (5, 5)),
    "rise": ((3, 5), (1, 1), (6, 8)),
    "outro": (None, (1, 1), (1, 1)),
}


def armar(t, ruta):
    az = Azar(t["nombre"])
    K, aj_k = bombo_pistas(*t["fills"], vel=t.get("vel_bombo", 118))
    C, aj_c = caja_pistas(az, t["ghosts"], vel=t.get("vel_caja", 100))
    H = t["hats"](az)
    assert len(H) == 8
    Q, aj_q, fusas_q = perc_pistas(t["transicion"], t["break"], t["break_pitch"], t.get("rise_sample", SNARE_ROLL))
    patrones = {}
    for i in range(8):
        pistas = {}
        for nombre, lista in (("drum1", K), ("drum2", C), ("drum3", H), ("drum4", Q)):
            if lista[i]:
                datos = cc.pista(lista[i]["steps"], {"drum2": 22, "drum3": 8, "drum4": 15}.get(nombre, 0), 0)
                if "params" in lista[i]:
                    datos.setdefault("params", {}).update(lista[i]["params"])
                pistas[nombre] = datos
        if i == 0:
            pistas["midi1"] = {"steps": cc.nota_larga()}
            pistas["midi2"] = {"steps": cc.nota_larga()}
        patrones[f"p{i + 1}"] = {"length": 32, "tracks": pistas}
    cancion = {
        "name": t["nombre"][:16].upper(), "bpm": PLANTILLAS[t["clave"]]["bpm"], "swing": 50, "scale": {"root": "F", "type": "phrygian"},
        "sounds": {"drum1": {"sample": t["bombo"], "level": 110}, "drum2": {"sample": t["caja"], "level": 92},
                   "drum3": {"sample": t.get("hat_base", HAT_MEDIO), "level": 86}, "drum4": {"sample": t.get("rise_sample", SNARE_ROLL), "level": 82}},
        "fx": {"reverb_preset": "hall", "delay_preset": "8th dotted ping pong",
               "reverb_sends": {"drum2": 22, "drum3": 8, "drum4": 15}, "delay_sends": {}},
        "patterns": patrones,
    }
    p = ncs.parse_ncs_from_bytes(song_to_ncs(parse_song(cancion)))
    for pista_i, ajustes in ((0, aj_k), (1, aj_c), (3, aj_q)):
        for pat, (vel, fin) in ajustes.items():
            st = ncs.get_drum_pattern(p, pista_i, pat).settings
            st.sync_rate, st.playback_start, st.playback_end = vel, 0, fin
    for pista_i, lista in ((1, C), (2, H), (3, Q)):
        for pat, datos in enumerate(lista):
            for paso, golpe in (datos or {}).get("steps", {}).items():
                if golpe.get("micro_step"):
                    ncs.get_drum_pattern(p, pista_i, pat).steps[int(paso)].micro_hits = 1 << golpe["micro_step"]
    for pat, datos in enumerate(K):
        for paso in (datos or {}).get("fusas", []):
            ncs.get_drum_pattern(p, 0, pat).steps[paso].micro_hits = 0b001001
    for pat, pasos in fusas_q.items():
        for paso in pasos:
            ncs.get_drum_pattern(p, 3, pat).steps[paso].micro_hits = 0b001001
    alterna = 0
    partes = PLANTILLAS[t["clave"]]["partes"]
    assert len(partes) == len(t["escenas"]) <= 16, f"{t['clave']}: {len(partes)} partes, {len(t['escenas'])} escenas"
    for i, ((nombre, compases, *_), (esperado, papel, hat)) in enumerate(zip(partes, t["escenas"])):
        assert nombre == esperado, f"{t['clave']}: escena {i + 1} es «{nombre}» en la plantilla y «{esperado}» aquí"
        assert compases == (8 if papel == "rise" else 16), f"{t['clave']}: «{nombre}» dura {compases} compases"
        k, c, q = PAPEL[papel]
        if k is None or k in ("A", "B"):
            k = (2, 5) if (k == "A" or (k is None and alterna % 2 == 0)) else (6, 8)
            alterna += 1
        pistas = {tt: (0, 0) for tt in range(8)}
        pistas[0] = (0, 7) if compases == 16 else (0, 3)
        pistas[4], pistas[5], pistas[7] = (k[0] - 1, k[1] - 1), (c[0] - 1, c[1] - 1), (q[0] - 1, q[1] - 1)
        pistas[6] = (hat - 1, hat - 1)
        ncs.set_scene(p, i, pistas)
    ncs.set_scene_chain(p, 0, len(t["escenas"]) - 1)
    p.timing.tempo = PLANTILLAS[t["clave"]]["bpm"]
    with open(ruta, "wb") as f:
        f.write(ncs.serialize_ncs(p))


def con_pitch(golpes, pitches):
    """Pasos tonales: la afinación por paso (los demás golpes de la pista vuelven a 64)."""
    return golpes, {str(k): v for k, v in pitches.items()}


def transicion(sample=REVERSA, paso=24, extra=None):
    s = {str(paso): h(100, sample)}
    s.update(extra or {})
    return {"steps": s, "params": {"reverb_send": {k: 70 for k in s}, "delay_send": {k: 30 for k in s}}}


# =================================================================
# 1 · METAL GOA (142) — los metales hacen el groove; ride que conversa en el clímax
# =================================================================
def hats_metal(az):
    m3 = {}
    for k in range(0, 32):
        if (k - 1) % 3 == 0 and k % 4 != 0 and k % 4 != 2:
            m3[str(k)] = h(az.v(70 if ((k - 1) // 3) % 2 == 0 else 44), META14)
    return [
        {},
        {"steps": contra(az, 56, META12)},
        {"steps": contra(az, 66, META12) | en(az, (15, 31), 40, META15, 0.75)},
        {"steps": contra(az, 96, OHH3) | m3},
        {"steps": contra(az, 90, CHH8) | en(az, A, 48, META12) | {"14": h(84, TRIANGULO), "30": h(96, TRIANGULO)}},
        {"steps": ride_baterista(az) | en(az, [p for p in A if p % 8 == 7], 46, META15)},
        {"steps": contra(az, 92, OHH14) | en(az, A, 50, META15) | {str(i): h(v, RIDE) for i, v in ride_conversa()}},
        {"steps": subida(META12)},
    ]


METAL = {
    "clave": "template11", "nombre": "Metal Goa", "bombo": 4, "caja": 23, "fills": ("retrasado", "galope"),
    "ghosts": [("ninguno", "uno"), ("despues", "uno"), ("antes", "despues"), ("ambos", None)],
    "hats": hats_metal,
    "transicion": transicion(REVERSA, 24, {"8": h(40, META13), "17": h(34, META13)}),
    "break": {"2": h(40, META13), "8": h(34, TON_B, 0.75), "14": h(30, META13, 0.625), "22": h(38, TON_B), "28": h(30, META13, 0.5)},
    "break_pitch": {"2": 58, "8": 64, "14": 52, "22": 60, "28": 50},
    "escenas": [("Intro", "intro", 1), ("Intro bombo", "intro_bombo", 2), ("Build", "build", 3),
                ("Groove A", "groove", 4), ("Groove B", "groove", 5), ("Break", "break", 1),
                ("Rise", "rise", 8), ("Climax A", "groove", 7), ("Climax B", "groove", 6),
                ("Groove C", "groove", 4), ("Groove D", "groove", 5), ("Break 2", "break", 1),
                ("Rise 2", "rise", 8), ("Drop", "groove", 7), ("Groove E", "groove", 6), ("Outro", "outro", 3)],
}


# =================================================================
# 2 · CEREMONIA TONAL (138) — una línea de percusión afinada conversa con los hats
# =================================================================
def hats_ceremonia(az):
    # Los tonales van en la pista de hats con afinación por paso; la pista vuelve a 64 en los otros golpes.
    def tonal(base, notas):
        s = dict(base)
        pitch = {k: 64 for k in s}
        for paso, sample, v, tono in notas:
            s[str(paso)] = h(az.v(v, 3), sample)
            pitch[str(paso)] = tono
        return {"steps": s, "params": {"pitch": pitch}}

    return [
        {},
        {"steps": contra(az, 52, CHH8)},
        tonal(contra(az, 62, CHH8), [(14, TON_A, 56, 64), (30, TON_A, 50, 59)]),
        tonal(contra(az, 88, OHH9) | en(az, A, 40, PANDERETA),
              [(3, TON_A, 70, 64), (6, TON_A, 58, 67), (19, TON_C, 66, 64), (22, TON_C, 54, 61), (29, TON_A, 62, 57)]),
        tonal(contra(az, 90, OHH3) | en(az, A, 44, PANDERETA) | {"9": h(74, CENCERRO), "25": h(64, CENCERRO)},
              [(13, TON_B, 60, 64), (30, TON_B, 66, 69)]),
        tonal(ride_baterista(az), [(7, TON_A, 56, 64), (23, TON_A, 56, 67), (29, TON_C, 60, 60)]),
        tonal(contra(az, 92, OHH14) | {str(i): h(v, RIDE) for i, v in ride_conversa(0.95)},
              [(5, TON_A, 58, 64), (21, TON_A, 58, 67), (31, TON_C, 52, 59)]),
        {"steps": subida(CHH8)},
    ]


CEREMONIA = {
    "clave": "template12", "nombre": "Ceremonia tonal", "bombo": 6, "caja": 25, "fills": ("cada_3", "tartamudo"),
    "ghosts": [("ninguno", "puntillo"), ("puntillo", "antes"), ("antes", "despues"), ("arrastre", None)],
    "hats": hats_ceremonia,
    "transicion": transicion(REVERSA, 24, {"4": h(44, TON_D), "12": h(36, TON_A)}),
    "break": {"0": h(46, TON_A), "3": h(36, TON_A, 0.75), "6": h(42, TON_C), "16": h(40, TON_D), "22": h(34, TON_A, 0.625), "27": h(30, TON_C, 0.5)},
    "break_pitch": {"0": 64, "3": 67, "6": 60, "16": 57, "22": 64, "27": 62},
    "escenas": [("Intro", "intro", 1), ("Llamado", "intro_bombo", 2), ("Camino", "build", 3),
                ("Ritual A", "groove", 4), ("Ritual B", "groove", 5), ("Respiro", "break", 1),
                ("Rise", "rise", 8), ("Trance A", "groove", 7), ("Trance B", "groove", 6),
                ("Ritual C", "groove", 4), ("Valle", "break", 1), ("Rise 2", "rise", 8),
                ("Cumbre", "groove", 7), ("Ritual D", "groove", 5), ("Descenso", "groove", 6), ("Final", "outro", 2)],
}


# =================================================================
# 3 · SOMBRA MINIMAL (140, zenonesque) — muy pocos elementos, el ride solo en la noche
# =================================================================
def hats_sombra(az):
    return [
        {},
        {"steps": contra(az, 44, CHH8)},
        {"steps": contra(az, 52, CHH8) | en(az, (31,), 38, META15)},
        {"steps": contra(az, 62, CHH8) | {str(p): h(az.v(36), META15, 0.75) for p in range(1, 32, 3) if p % 4 not in (0, 2)}},
        {"steps": {str(p): h(az.v(58 if p % 8 == 2 else 70), CHH8 if p % 8 == 2 else OHH14) for p in CONTRA} | en(az, (15,), 44, META13)},
        {"steps": contra(az, 72, OHH9) | en(az, (7, 23), 40, META15) | {"30": h(60, META13)}},
        {"steps": contra(az, 70, CHH8) | {str(i): h(v, RIDE) for i, v in ride_conversa(0.85)}},
        {"steps": subida(CHH8, 30)},
    ]


SOMBRA = {
    "clave": "template13", "nombre": "Sombra minimal", "bombo": 7, "caja": 21, "vel_caja": 92, "fills": ("silencio_tres", "uno_solo"),
    "ghosts": [("ninguno", "ninguno"), ("ninguno", "uno"), ("uno", "puntillo"), ("puntillo", None)],
    "hats": hats_sombra,
    "transicion": transicion(SWELL, 23),
    "break": {"4": h(40, HAT_WET), "20": h(34, TON_D, 0.75), "28": h(26, HAT_WET, 0.5)},
    "break_pitch": {"4": 58, "20": 55, "28": 52},
    "escenas": [("Intro", "intro", 1), ("Pulso", "intro_bombo", 2), ("Pulso 2", "build", 3),
                ("Sombra A", "groove", 4), ("Sombra B", "groove", 4), ("Sombra C", "groove", 5),
                ("Hueco", "break", 1), ("Rise", "rise", 8), ("Noche A", "groove", 7), ("Noche B", "groove", 6),
                ("Sombra D", "groove", 5), ("Hueco 2", "break", 1), ("Rise 2", "rise", 8),
                ("Noche C", "groove", 7), ("Disolucion", "groove", 4), ("Final", "outro", 2)],
}


# =================================================================
# 4 · FULL-ON SOLAR (145) — pandereta en semicorcheas, campana del ride de a 3, triángulos
# =================================================================
def hats_solar(az):
    campana3 = {str(p): h(az.v(92 if (p // 6) % 2 == 0 else 70), RIDE) for p in range(0, 32, 6) if p % 4 != 0}
    pandereta = {str(p): h(az.v(52 if p % 4 == 3 else 34), PANDERETA) for p in range(32) if p % 4 in (1, 3)}
    return [
        {},
        {"steps": contra(az, 60, OHH14)},
        {"steps": contra(az, 76, OHH14) | en(az, A, 42, PANDERETA)},
        {"steps": pandereta | contra(az, 100, OHH3) | {"30": h(92, OHH9)}},
        {"steps": pandereta | contra(az, 96, OHH14) | campana3},
        {"steps": ride_baterista(az) | en(az, A, 46, PANDERETA)},
        {"steps": pandereta | contra(az, 94, OHH3) | {str(i): h(v, RIDE) for i, v in ride_conversa()} | {"14": h(80, TRIANGULO)}},
        {"steps": subida(PANDERETA, 36)},
    ]


SOLAR = {
    "clave": "template14", "nombre": "Full-on solar", "bombo": 4, "caja": 22, "fills": ("contratiempo", "hueco_fusas"),
    "ghosts": [("uno", "despues"), ("despues", "antes"), ("ambos", "antes"), ("ambos", None)],
    "hats": hats_solar,
    "transicion": transicion(REVERSA, 24, {"16": h(50, TRIANGULO)}),
    "break": {"2": h(44, TRIANGULO), "10": h(36, META14, 0.75), "18": h(40, TRIANGULO), "23": h(32, META14, 0.625), "28": h(30, TON_B, 0.5)},
    "break_pitch": {"2": 64, "10": 60, "18": 67, "23": 57, "28": 62},
    "escenas": [("Intro", "intro", 1), ("Intro bombo", "intro_bombo", 2), ("Build", "build", 3),
                ("Drive A", "groove", 4), ("Drive B", "groove", 5), ("Break", "break", 1),
                ("Rise", "rise", 8), ("Climax A", "groove", 7), ("Climax B", "groove", 6),
                ("Drive C", "groove", 5), ("Break 2", "break", 1), ("Rise 2", "rise", 8),
                ("Drop", "groove", 7), ("Drop 2", "groove", 6), ("Drive D", "groove", 4), ("Outro", "outro", 3)],
}


TEMPLATES = (METAL, CEREMONIA, SOMBRA, SOLAR)

if __name__ == "__main__":
    carpeta = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(carpeta, exist_ok=True)
    for t in TEMPLATES:
        ruta = os.path.join(carpeta, f"goa_{t['clave']}.ncs")
        armar(t, ruta)
        partes = PLANTILLAS[t["clave"]]["partes"]
        print(f"{t['clave']} · {t['nombre']}: {len(partes)} escenas, {sum(p[1] for p in partes)} compases → {ruta}")
