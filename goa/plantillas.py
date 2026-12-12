"""Plantillas de canción: estructuras listas para el modo canción.

Cada plantilla tiene su proyecto gemelo en la Circuit (mismos nombres y compases),
armado con herramientas/circuit_cancion.py a partir de esta misma lista, así que
los dos lados nunca se desfasan. Las partes vienen sin escena: cada una «sigue lo
que suena» hasta que le guardas lo que quieres con «Guardar lo que suena».
"""

PLANTILLAS = {
    "template1": {
        "nombre": "Template 1 · Psytrance · slot 32",
        "descripcion": "Psytrance a 140 BPM, 16 escenas, 240 compases (unos 6:51; las subidas de 8). En la Circuit: proyecto 32.",
        "bpm": 140,
        "circuit_proyecto": 32,
        # (nombre, compases, energía al empezar, al terminar, entrada)
        "partes": [
            ("Intro", 16, 0.2, 0.3, "suave"),
            ("Intro bombo", 16, 0.35, 0.45, "suave"),
            ("Build", 16, 0.45, 0.75, "suave"),
            ("Groove A", 16, 0.65, 0.65, "suave"),
            ("Groove B", 16, 0.7, 0.7, "suave"),
            ("Groove C", 16, 0.75, 0.75, "suave"),
            ("Break", 16, 0.25, 0.2, "golpe"),
            ("Rise", 8, 0.3, 0.85, "suave"),
            ("Climax A", 16, 0.85, 0.85, "golpe"),
            ("Climax B", 16, 0.9, 0.9, "suave"),
            ("Groove D", 16, 0.8, 0.8, "suave"),
            ("Break 2", 16, 0.3, 0.25, "golpe"),
            ("Rise 2", 8, 0.35, 0.9, "suave"),
            ("Drop", 16, 0.95, 0.9, "golpe"),
            ("Groove E", 16, 0.75, 0.7, "suave"),
            ("Outro", 16, 0.5, 0.25, "suave"),
        ],
    },
    "template2": {
        "nombre": "Template 2 · Dark minimal · slot 33",
        "descripcion": "Dark minimal estilo Zenonesque a 142 BPM, 16 escenas, 240 compases (unos 6:46; las subidas de 8). Pocos elementos que entran de a uno, percusión glitch solo aguda (el grave queda para bombo y bajo), sin grandes drops. En la Circuit: proyecto 33.",
        "bpm": 142,
        "circuit_proyecto": 33,
        "partes": [
            ("Intro", 16, 0.15, 0.25, "suave"),
            ("Intro 2", 16, 0.25, 0.3, "suave"),
            ("Pulso", 16, 0.35, 0.4, "suave"),
            ("Groove A", 16, 0.45, 0.45, "suave"),
            ("Groove B", 16, 0.5, 0.5, "suave"),
            ("Groove C", 16, 0.55, 0.55, "suave"),
            ("Break", 16, 0.3, 0.3, "golpe"),
            ("Rise", 8, 0.35, 0.75, "suave"),
            ("Climax A", 16, 0.75, 0.75, "golpe"),
            ("Climax B", 16, 0.8, 0.8, "suave"),
            ("Break 2", 16, 0.35, 0.35, "golpe"),
            ("Rise 2", 8, 0.4, 0.85, "suave"),
            ("Climax C", 16, 0.85, 0.85, "golpe"),
            ("Groove D", 16, 0.75, 0.7, "suave"),
            ("Outro", 16, 0.5, 0.3, "suave"),
            ("Final", 16, 0.25, 0.1, "suave"),
        ],
    },
    "template3": {
        "nombre": "Template 3 · Goa clásico · slot 34",
        "descripcion": "Goa clásico a 140 BPM, 16 escenas, 240 compases (unos 6:51; las subidas de 8). Bombo tipo 909, snare, toms que rematan, breakdown largo y ride. En la Circuit: proyecto 34.",
        "bpm": 140,
        "circuit_proyecto": 34,
        "partes": [
            ("Intro", 16, 0.2, 0.3, "suave"),
            ("Intro bombo", 16, 0.35, 0.5, "suave"),
            ("Groove A", 16, 0.6, 0.6, "suave"),
            ("Groove B", 16, 0.65, 0.65, "suave"),
            ("Toms", 16, 0.7, 0.7, "suave"),
            ("Breakdown", 16, 0.25, 0.3, "golpe"),
            ("Rise", 8, 0.35, 0.85, "suave"),
            ("Climax A", 16, 0.85, 0.85, "golpe"),
            ("Climax B", 16, 0.9, 0.9, "suave"),
            ("Groove C", 16, 0.7, 0.7, "suave"),
            ("Break 2", 16, 0.3, 0.3, "golpe"),
            ("Rise 2", 8, 0.35, 0.9, "suave"),
            ("Drop", 16, 0.95, 0.9, "golpe"),
            ("Groove D", 16, 0.75, 0.7, "suave"),
            ("Groove E", 16, 0.7, 0.6, "suave"),
            ("Outro", 16, 0.5, 0.25, "suave"),
        ],
    },
    "template4": {
        "nombre": "Template 4 · Goa tribal · slot 35",
        "descripcion": "Goa tribal a 140 BPM, 16 escenas, 240 compases (unos 6:51; las subidas de 8). Congas y toms tejidos, tambores antes del bombo, ceremonia a medio tiempo. En la Circuit: proyecto 35.",
        "bpm": 140,
        "circuit_proyecto": 35,
        "partes": [
            ("Llamado", 16, 0.2, 0.3, "suave"),
            ("Tambores", 16, 0.35, 0.45, "suave"),
            ("Entra el bombo", 16, 0.55, 0.55, "golpe"),
            ("Danza A", 16, 0.6, 0.65, "suave"),
            ("Danza B", 16, 0.7, 0.7, "suave"),
            ("Ceremonia", 16, 0.4, 0.45, "golpe"),
            ("Fuego", 8, 0.45, 0.85, "suave"),
            ("Trance A", 16, 0.85, 0.85, "golpe"),
            ("Trance B", 16, 0.9, 0.9, "suave"),
            ("Circulo", 16, 0.35, 0.35, "golpe"),
            ("Fuego 2", 8, 0.4, 0.9, "suave"),
            ("Trance C", 16, 0.95, 0.9, "golpe"),
            ("Trance D", 16, 0.9, 0.85, "suave"),
            ("Danza C", 16, 0.75, 0.7, "suave"),
            ("Danza final", 16, 0.7, 0.6, "suave"),
            ("Despedida", 16, 0.45, 0.2, "suave"),
        ],
    },
    "template5": {
        "nombre": "Template 5 · Goa épico · slot 40",
        "descripcion": "Goa épico a 140 BPM, 224 compases (unos 6:24). Arcos largos, redobles en dos olas, crash cada 8 compases, valles largos. En la Circuit: proyecto 40.",
        "bpm": 140,
        "circuit_proyecto": 40,
        "partes": [
            ("Amanecer", 16, 0.15, 0.25, "suave"),
            ("Despertar", 16, 0.3, 0.45, "suave"),
            ("Camino", 16, 0.55, 0.6, "suave"),
            ("Camino 2", 16, 0.65, 0.7, "suave"),
            ("Valle", 16, 0.3, 0.25, "golpe"),
            ("Ascenso", 8, 0.3, 0.6, "suave"),
            ("Ascenso 2", 8, 0.6, 0.9, "suave"),
            ("Cumbre A", 16, 0.9, 0.9, "golpe"),
            ("Cumbre B", 16, 0.9, 0.9, "suave"),
            ("Meseta", 16, 0.75, 0.7, "suave"),
            ("Valle 2", 8, 0.3, 0.35, "golpe"),
            ("Ascenso 3", 8, 0.45, 0.9, "suave"),
            ("Cumbre final", 16, 0.95, 0.95, "golpe"),
            ("Cumbre final 2", 16, 0.95, 0.9, "suave"),
            ("Descenso", 16, 0.65, 0.45, "suave"),
            ("Ocaso", 16, 0.35, 0.15, "suave"),
        ],
    },
    "template6": {
        "nombre": "Template 6 · Psy chill · slot 41",
        "descripcion": "Psy chill a 104 BPM con shuffle, 16 escenas, 240 compases (unos 9:14; las subidas de 8). Bombo redondo, clap largo, congas y blips. Para el género Psy chill (escala dórica). En la Circuit: proyecto 41.",
        "bpm": 104,
        "genero": "psy_chill",
        "escala_circuit": "dorian",
        "circuit_proyecto": 41,
        "partes": [
            ("Intro", 16, 0.15, 0.2, "suave"),
            ("Intro 2", 16, 0.2, 0.3, "suave"),
            ("Entra bombo", 16, 0.3, 0.4, "suave"),
            ("Groove A", 16, 0.5, 0.55, "suave"),
            ("Groove B", 16, 0.6, 0.6, "suave"),
            ("Groove C", 16, 0.65, 0.65, "suave"),
            ("Break", 16, 0.25, 0.25, "golpe"),
            ("Rise", 8, 0.3, 0.75, "suave"),
            ("Viaje A", 16, 0.7, 0.7, "golpe"),
            ("Viaje B", 16, 0.75, 0.75, "suave"),
            ("Respiro", 16, 0.3, 0.3, "golpe"),
            ("Rise 2", 8, 0.35, 0.8, "suave"),
            ("Viaje C", 16, 0.8, 0.8, "golpe"),
            ("Viaje D", 16, 0.75, 0.7, "suave"),
            ("Outro", 16, 0.45, 0.3, "suave"),
            ("Final", 16, 0.25, 0.1, "suave"),
        ],
    },
    "template7": {
        "nombre": "Template 7 · Chillgressive · slot 42",
        "descripcion": "Chillgressive a 120 BPM, 16 escenas, 240 compases (unos 8:00; las subidas de 8). Groove progresivo de hats en semicorcheas, clap en 2 y 4, breaks largos. Para el género Chillgressive (escala menor). En la Circuit: proyecto 42.",
        "bpm": 120,
        "genero": "chillgressive",
        "escala_circuit": "natural minor",
        "circuit_proyecto": 42,
        "partes": [
            ("Intro", 16, 0.15, 0.2, "suave"),
            ("Intro 2", 16, 0.2, 0.3, "suave"),
            ("Pulso", 16, 0.3, 0.4, "suave"),
            ("Groove A", 16, 0.5, 0.55, "suave"),
            ("Groove B", 16, 0.6, 0.65, "suave"),
            ("Groove C", 16, 0.65, 0.65, "suave"),
            ("Break", 16, 0.25, 0.3, "golpe"),
            ("Rise", 8, 0.35, 0.8, "suave"),
            ("Drive A", 16, 0.75, 0.75, "golpe"),
            ("Drive B", 16, 0.8, 0.8, "suave"),
            ("Drive C", 16, 0.8, 0.8, "suave"),
            ("Break 2", 16, 0.3, 0.3, "golpe"),
            ("Rise 2", 8, 0.35, 0.85, "suave"),
            ("Drive D", 16, 0.85, 0.8, "golpe"),
            ("Outro", 16, 0.45, 0.3, "suave"),
            ("Final", 16, 0.25, 0.1, "suave"),
        ],
    },
    "template8": {
        "nombre": "Template 8 · Chillout · slot 43",
        "descripcion": "Chillout downtempo a 92 BPM con swing, 16 escenas, 240 compases (unos 10:26; las subidas de 8). Beat quebrado, snare con cuerpo, shaker y congas. Para el género Chillout (escala menor). En la Circuit: proyecto 43.",
        "bpm": 92,
        "genero": "chillout",
        "escala_circuit": "natural minor",
        "circuit_proyecto": 43,
        "partes": [
            ("Intro", 16, 0.15, 0.2, "suave"),
            ("Intro 2", 16, 0.2, 0.3, "suave"),
            ("Llega el beat", 16, 0.3, 0.4, "suave"),
            ("Tema A", 16, 0.45, 0.5, "suave"),
            ("Tema B", 16, 0.55, 0.6, "suave"),
            ("Tema C", 16, 0.55, 0.55, "suave"),
            ("Pausa", 16, 0.25, 0.25, "golpe"),
            ("Vuelta", 8, 0.3, 0.6, "suave"),
            ("Tema D", 16, 0.6, 0.65, "golpe"),
            ("Tema E", 16, 0.6, 0.6, "suave"),
            ("Tema F", 16, 0.55, 0.55, "suave"),
            ("Pausa 2", 16, 0.25, 0.25, "golpe"),
            ("Vuelta 2", 8, 0.3, 0.65, "suave"),
            ("Tema G", 16, 0.65, 0.6, "golpe"),
            ("Final", 16, 0.4, 0.25, "suave"),
            ("Cierre", 16, 0.2, 0.1, "suave"),
        ],
    },
    "template9": {
        "nombre": "Template 9 · Ambient · slot 44",
        "descripcion": "Ambient a 76 BPM, 16 escenas, 240 compases (unos 12:38; las subidas de 8, suaves). Sin bombo fijo: latidos suaves, percusión casi inaudible, texturas, swells y mucha reverb. Para el género Ambient. En la Circuit: proyecto 44.",
        "bpm": 76,
        "genero": "ambient",
        "escala_circuit": "major",
        "circuit_proyecto": 44,
        "partes": [
            ("Intro", 16, 0.1, 0.12, "suave"),
            ("Intro 2", 16, 0.12, 0.15, "suave"),
            ("Pulso", 16, 0.18, 0.2, "suave"),
            ("Groove A", 16, 0.25, 0.3, "suave"),
            ("Groove B", 16, 0.3, 0.35, "suave"),
            ("Groove C", 16, 0.35, 0.4, "suave"),
            ("Break", 16, 0.2, 0.2, "suave"),
            ("Rise", 8, 0.25, 0.45, "suave"),
            ("Climax A", 16, 0.45, 0.45, "suave"),
            ("Climax B", 16, 0.5, 0.5, "suave"),
            ("Break 2", 16, 0.3, 0.3, "suave"),
            ("Rise 2", 8, 0.3, 0.5, "suave"),
            ("Climax C", 16, 0.5, 0.45, "suave"),
            ("Groove D", 16, 0.35, 0.35, "suave"),
            ("Outro", 16, 0.25, 0.15, "suave"),
            ("Final", 16, 0.1, 0.05, "suave"),
        ],
    },
    "template10": {
        "nombre": "Template 10 · Psy fills · slot 46",
        "descripcion": "Psytrance a 140 BPM con la batería del template corregido (banco original): intro sin ritmo con reversa, la caja entra con crash en el Groove A, ghosts que crecen dentro de cada escena y fill de bombo solo al final; el Drop con el ride que conversa. 16 escenas, 240 compases (unos 6:51). En la Circuit: proyecto 46.",
        "bpm": 140,
        "circuit_proyecto": 46,
        "partes": [
            ("Intro", 16, 0.15, 0.25, "suave"),
            ("Intro bombo", 16, 0.3, 0.4, "suave"),
            ("Build", 16, 0.45, 0.6, "suave"),
            ("Groove A", 16, 0.7, 0.7, "suave"),
            ("Groove B", 16, 0.7, 0.7, "suave"),
            ("Groove C", 16, 0.7, 0.7, "suave"),
            ("Break", 16, 0.25, 0.2, "golpe"),
            ("Rise", 8, 0.3, 0.85, "suave"),
            ("Climax A", 16, 0.9, 0.9, "golpe"),
            ("Climax B", 16, 0.9, 0.9, "golpe"),
            ("Groove D", 16, 0.7, 0.7, "suave"),
            ("Break 2", 16, 0.25, 0.2, "golpe"),
            ("Rise 2", 8, 0.3, 0.85, "suave"),
            ("Drop", 16, 0.95, 0.9, "golpe"),
            ("Groove E", 16, 0.7, 0.7, "suave"),
            ("Outro", 16, 0.45, 0.2, "suave"),
        ],
    },
    "template11": {
        "nombre": "Template 11 · Metal Goa · slot 47",
        "descripcion": "Goa a 142 BPM donde los metales hacen el groove (banco nuevo): metal en ciclo de 3, triángulos, el ride que conversa en los clímax; breaks de metal y tonal con delay; fills de bombo «retrasado» y «galope». 16 escenas, 240 compases (unos 6:46). En la Circuit: proyecto 47.",
        "bpm": 142,
        "circuit_proyecto": 47,
        "partes": [
            ("Intro", 16, 0.15, 0.25, "suave"),
            ("Intro bombo", 16, 0.3, 0.4, "suave"),
            ("Build", 16, 0.45, 0.6, "suave"),
            ("Groove A", 16, 0.7, 0.7, "suave"),
            ("Groove B", 16, 0.7, 0.7, "suave"),
            ("Break", 16, 0.25, 0.2, "golpe"),
            ("Rise", 8, 0.3, 0.85, "suave"),
            ("Climax A", 16, 0.9, 0.9, "golpe"),
            ("Climax B", 16, 0.9, 0.9, "golpe"),
            ("Groove C", 16, 0.7, 0.7, "suave"),
            ("Groove D", 16, 0.7, 0.7, "suave"),
            ("Break 2", 16, 0.25, 0.2, "golpe"),
            ("Rise 2", 8, 0.3, 0.85, "suave"),
            ("Drop", 16, 0.95, 0.9, "golpe"),
            ("Groove E", 16, 0.7, 0.7, "suave"),
            ("Outro", 16, 0.45, 0.2, "suave"),
        ],
    },
    "template12": {
        "nombre": "Template 12 · Ceremonia tonal · slot 48",
        "descripcion": "Psy a 138 BPM con una línea de percusión afinada (los cuatro tonales del banco nuevo) que conversa con los hats; cencerro y pandereta; breaks de tonales con delay; fills «cada 3» y «tartamudo». 16 escenas, 240 compases (unos 6:57). En la Circuit: proyecto 48.",
        "bpm": 138,
        "circuit_proyecto": 48,
        "partes": [
            ("Intro", 16, 0.15, 0.25, "suave"),
            ("Llamado", 16, 0.3, 0.4, "suave"),
            ("Camino", 16, 0.45, 0.6, "suave"),
            ("Ritual A", 16, 0.7, 0.7, "suave"),
            ("Ritual B", 16, 0.7, 0.7, "suave"),
            ("Respiro", 16, 0.25, 0.2, "golpe"),
            ("Rise", 8, 0.3, 0.85, "suave"),
            ("Trance A", 16, 0.9, 0.9, "golpe"),
            ("Trance B", 16, 0.9, 0.9, "golpe"),
            ("Ritual C", 16, 0.7, 0.7, "suave"),
            ("Valle", 16, 0.25, 0.2, "golpe"),
            ("Rise 2", 8, 0.3, 0.85, "suave"),
            ("Cumbre", 16, 0.95, 0.9, "golpe"),
            ("Ritual D", 16, 0.8, 0.75, "suave"),
            ("Descenso", 16, 0.65, 0.55, "suave"),
            ("Final", 16, 0.45, 0.2, "suave"),
        ],
    },
    "template13": {
        "nombre": "Template 13 · Sombra minimal · slot 49",
        "descripcion": "Dark minimal estilo Zenonesque a 140 BPM (banco nuevo): muy pocos elementos, contratiempo casi susurrado, el ride solo en las escenas «Noche»; la intro llega con un swell; breaks con el hat con reverb y un tonal grave; fills «silencio y tres» y «uno solo». 16 escenas, 240 compases (unos 6:51). En la Circuit: proyecto 49.",
        "bpm": 140,
        "circuit_proyecto": 49,
        "partes": [
            ("Intro", 16, 0.15, 0.25, "suave"),
            ("Pulso", 16, 0.3, 0.4, "suave"),
            ("Pulso 2", 16, 0.45, 0.6, "suave"),
            ("Sombra A", 16, 0.7, 0.7, "suave"),
            ("Sombra B", 16, 0.7, 0.7, "suave"),
            ("Sombra C", 16, 0.7, 0.7, "suave"),
            ("Hueco", 16, 0.25, 0.2, "golpe"),
            ("Rise", 8, 0.3, 0.85, "suave"),
            ("Noche A", 16, 0.9, 0.9, "golpe"),
            ("Noche B", 16, 0.9, 0.9, "golpe"),
            ("Sombra D", 16, 0.7, 0.7, "suave"),
            ("Hueco 2", 16, 0.25, 0.2, "golpe"),
            ("Rise 2", 8, 0.3, 0.85, "suave"),
            ("Noche C", 16, 0.95, 0.9, "golpe"),
            ("Disolucion", 16, 0.65, 0.55, "suave"),
            ("Final", 16, 0.45, 0.2, "suave"),
        ],
    },
    "template14": {
        "nombre": "Template 14 · Full-on solar · slot 50",
        "descripcion": "Full-on a 145 BPM (banco nuevo): pandereta en semicorcheas, la campana del ride de a 3, OHH 3 y OHH 14 que se turnan, triángulos; dos drops seguidos; fills «contratiempo» y «hueco y fusas». 16 escenas, 240 compases (unos 6:37). En la Circuit: proyecto 50.",
        "bpm": 145,
        "circuit_proyecto": 50,
        "partes": [
            ("Intro", 16, 0.15, 0.25, "suave"),
            ("Intro bombo", 16, 0.3, 0.4, "suave"),
            ("Build", 16, 0.45, 0.6, "suave"),
            ("Drive A", 16, 0.7, 0.7, "suave"),
            ("Drive B", 16, 0.7, 0.7, "suave"),
            ("Break", 16, 0.25, 0.2, "golpe"),
            ("Rise", 8, 0.3, 0.85, "suave"),
            ("Climax A", 16, 0.9, 0.9, "golpe"),
            ("Climax B", 16, 0.9, 0.9, "golpe"),
            ("Drive C", 16, 0.7, 0.7, "suave"),
            ("Break 2", 16, 0.25, 0.2, "golpe"),
            ("Rise 2", 8, 0.3, 0.85, "suave"),
            ("Drop", 16, 0.95, 0.9, "golpe"),
            ("Drop 2", 16, 0.9, 0.9, "golpe"),
            ("Drive D", 16, 0.8, 0.75, "suave"),
            ("Outro", 16, 0.45, 0.2, "suave"),
        ],
    },
}


# --- Estructuras del editor de templates (app del PC) ---
# El editor manda la estructura de cada template (escenas, tipo, compases, energía) a
# POST /api/estructura; aquí se guarda en estructuras.json (junto al config.toml) y aparece
# como una plantilla más. La estructura la decide el editor: Yantra solo la lee.
import json as _json
import os as _os
import re as _re
import time as _time
from pathlib import Path as _Path

_RUTA_EST = _Path(_os.environ.get("GOA_ESTRUCTURAS") or (_Path.home() / ".config" / "goa" / "estructuras.json"))
_cache_est = {"clave": None, "datos": {}}
TIPOS = ("intro", "intro_bombo", "groove", "build", "break", "rise", "climax", "bajada", "outro")
MAX_ESCENAS_EDITOR = 32


def ubicar(carpeta):
    """Las estructuras viven junto al config.toml que usa el motor (como la biblioteca)."""
    global _RUTA_EST
    if not _os.environ.get("GOA_ESTRUCTURAS"):
        _RUTA_EST = _Path(carpeta) / "estructuras.json"


def _cargar_editor():
    try:
        st = _RUTA_EST.stat()
        clave = (str(_RUTA_EST), st.st_mtime_ns, st.st_size)
    except OSError:
        return {}
    if clave != _cache_est["clave"]:
        try:
            datos = _json.loads(_RUTA_EST.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            datos = {}
        _cache_est.update(clave=clave, datos=datos if isinstance(datos, dict) else {})
    return _cache_est["datos"]


def _partes_de_escenas(escenas):
    """Escenas del editor → partes (nombre, compases, energía al empezar y al terminar, entrada).
    La energía sale del tipo de escena; el rise sube, los breaks y clímax entran de golpe."""
    rango = {"intro": (0.15, 0.25), "intro_bombo": (0.3, 0.45), "groove": (0.6, 0.65), "build": (0.5, 0.75),
             "break": (0.25, 0.2), "rise": (0.3, 0.85), "climax": (0.85, 0.9), "bajada": (0.5, 0.4),
             "outro": (0.45, 0.2)}
    golpe = {"break", "climax"}
    partes = []
    for e in escenas:
        tipo = e["tipo"]
        a, b = rango[tipo]
        partes.append((e["nombre"], e["compases"], a, b, "golpe" if tipo in golpe else "suave"))
    return partes


def guardar_estructura(datos):
    """Guarda la estructura que manda el editor. Devuelve (clave, nueva, versión).
    Una estructura con el mismo nombre reemplaza a la anterior (sube de versión)."""
    if not isinstance(datos, dict):
        raise ValueError("Estructura inválida")
    nombre = str(datos.get("nombre") or "").strip()[:48]
    if not nombre:
        raise ValueError("La estructura no tiene nombre")
    escenas = datos.get("escenas")
    if not isinstance(escenas, list) or not 1 <= len(escenas) <= MAX_ESCENAS_EDITOR:
        raise ValueError(f"La estructura necesita entre 1 y {MAX_ESCENAS_EDITOR} escenas")
    limpias = []
    for i, e in enumerate(escenas):
        if not isinstance(e, dict):
            raise ValueError(f"Escena {i + 1} inválida")
        tipo = e.get("tipo") if e.get("tipo") in TIPOS else "groove"
        try:
            compases = int(e.get("compases", 16))
        except (TypeError, ValueError):
            raise ValueError(f"Escena {i + 1}: compases inválidos") from None
        if not 1 <= compases <= 256:
            raise ValueError(f"Escena {i + 1}: compases fuera de rango")
        limpias.append({"nombre": str(e.get("nombre") or f"Escena {i + 1}")[:32], "tipo": tipo, "compases": compases,
                        "fill": str(e.get("fill") or "")[:40] or None,
                        "entradas": [int(x) for x in e.get("entradas", []) if isinstance(x, (int, float))][:8]})
    try:
        bpm = max(40, min(240, int(datos.get("bpm") or 140)))
    except (TypeError, ValueError):
        bpm = 140
    slot = datos.get("circuit_proyecto")
    slot = int(slot) if isinstance(slot, (int, float)) and 1 <= int(slot) <= 64 else None
    clave = "editor_" + (_re.sub(r"[^a-z0-9]+", "_", nombre.lower()).strip("_") or "sin_nombre")
    todas_ed = dict(_cargar_editor())
    previa = todas_ed.get(clave)
    version = (previa or {}).get("version", 0) + 1
    try:
        version = max(version, int(datos.get("version") or 0))
    except (TypeError, ValueError):
        pass
    todas_ed[clave] = {"nombre": nombre, "bpm": bpm, "version": version, "circuit_proyecto": slot,
                       "escenas": limpias, "recibida": _time.strftime("%Y-%m-%d %H:%M")}
    _RUTA_EST.parent.mkdir(parents=True, exist_ok=True)
    tmp = _RUTA_EST.with_suffix(".tmp")
    tmp.write_text(_json.dumps(todas_ed, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(_RUTA_EST)
    return clave, previa is None, version


def todas():
    """Las plantillas de Yantra más las estructuras del editor (con el mismo formato)."""
    d = dict(PLANTILLAS)
    for clave, e in _cargar_editor().items():
        slot = e.get("circuit_proyecto")
        total = sum(x["compases"] for x in e["escenas"])
        d[clave] = {"nombre": f"Editor · {e['nombre']}" + (f" · slot {slot}" if slot else ""),
                    "descripcion": f"Del editor de templates · versión {e.get('version', 1)} · {len(e['escenas'])} escenas, {total} compases."
                                   + (f" En la Circuit: proyecto {slot}." if slot else ""),
                    "bpm": e["bpm"], "circuit_proyecto": slot, "origen": "editor", "version": e.get("version", 1),
                    "partes": _partes_de_escenas(e["escenas"]), "tipos": [x["tipo"] for x in e["escenas"]]}
    return d


def partes_de(clave):
    """Las partes de una plantilla, listas para la configuración (sin escena)."""
    p = todas()[clave]
    tipos = p.get("tipos") or [""] * len(p["partes"])
    return [{"nombre": n, "compases": c, "escena": -1, "energia": a, "energia_fin": b, "entrada": e, "tipo": t}
            for (n, c, a, b, e), t in zip(p["partes"], tipos)]


def actualizar(partes, clave):
    """Pone al día una canción ya armada con su plantilla sin perder lo tuyo.

    Sigue el orden de la plantilla: cada parte que ya tenías (por nombre) conserva su
    escena, energía, entrada y apoyos, y solo toma los compases de la plantilla; las
    partes nuevas de la plantilla entran sin escena. Las tuyas que la plantilla no
    tiene quedan al final. Devuelve (partes, cambios) con un texto por cada cambio.
    """
    tuyas = [dict(p) for p in partes]
    usadas = set()
    nuevas, cambios = [], []
    for base in partes_de(clave):
        i = next((i for i, p in enumerate(tuyas) if i not in usadas and p.get("nombre") == base["nombre"]), None)
        if i is None:
            nuevas.append(base)
            cambios.append(f"{base['nombre']}: nueva ({base['compases']} compases, sin escena)")
            continue
        usadas.add(i)
        p = tuyas[i]
        if p.get("compases") != base["compases"]:
            cambios.append(f"{base['nombre']}: {p.get('compases')} → {base['compases']} compases")
            p["compases"] = base["compases"]
        nuevas.append(p)
    for i, p in enumerate(tuyas):
        if i not in usadas:
            nuevas.append(p)
            cambios.append(f"{p.get('nombre')}: no está en la plantilla, queda al final")
    return nuevas, cambios


def clave_de(nombre):
    """La plantilla de una canción por su nombre («Template 6 · Psy chill …» → template6)."""
    import re
    m = re.match(r"\s*Template\s+(\d+)", nombre or "")
    clave = f"template{m.group(1)}" if m else None
    if clave in PLANTILLAS:
        return clave
    for k, p in todas().items():
        if p.get("origen") == "editor" and (nombre or "").split(" · slot")[0] == p["nombre"].split(" · slot")[0]:
            return k
    return None


def lista():
    """Para la app: clave, nombre, descripción, partes y compases totales."""
    return [{"clave": k, "nombre": p["nombre"], "descripcion": p["descripcion"], "partes": len(p["partes"]),
             "compases": sum(x[1] for x in p["partes"]), "bpm": p["bpm"], "origen": p.get("origen", "yantra"),
             "version": p.get("version"),
             "energias": [[x[1], round((x[2] + x[3]) / 2, 2)] for x in p["partes"]]} for k, p in todas().items()]
