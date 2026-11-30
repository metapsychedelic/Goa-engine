"""Mapas: temas armados de fábrica, para planificar un tema desde lo armónico.

Un mapa dice, para cada tipo de parte (intro, groove, break, rise, clímax, outro), qué
armonía usa (un conjunto de goa/conjunto.py), qué motores suenan y con qué estilos. Al
aplicarlo, cada parte del tema recibe su escena: lo demás (seeds, sonidos, salidas MIDI) es
tuyo. El mapa se pone sobre las partes que ya tienes (por ejemplo, las de una plantilla de
la Circuit, para seguir en sincronía), reconociendo el tipo de cada una por su nombre, o
arma el tema con su propia estructura.

Las ideas vienen del hilo «The ultimate Goa Trance technique thread» (Gearspace) y de las
búsquedas de combinaciones de noviembre de 2026: el bajo anclado en la raíz que define el
modo (frigio, frigio dominante, doble armónica), dos ácidos que se cruzan, el delay de 3/16,
la subida que pasa de tresillos a semicorcheas, el pad gateado, la cuarta del Hijaz y el
descenso cromático de «LSD» (Hallucinogen).
"""

import copy
import json
import re

from . import conjunto, forma

TIPOS = ("intro", "groove", "break", "rise", "climax", "outro")

# Estructura propia de los mapas (para un tema sin plantilla): (nombre, tipo, compases,
# energía al empezar, al terminar, entrada). 192 compases: unos 5:30 a 140 BPM.
ESTRUCTURA = [
    ("Intro", "intro", 16, 0.2, 0.35, "suave"),
    ("Groove A", "groove", 16, 0.5, 0.55, "suave"),
    ("Groove B", "groove", 16, 0.6, 0.65, "suave"),
    ("Break", "break", 16, 0.25, 0.2, "golpe"),
    ("Rise", "rise", 8, 0.3, 0.85, "suave"),
    ("Clímax A", "climax", 16, 0.85, 0.85, "golpe"),
    ("Clímax B", "climax", 16, 0.9, 0.9, "suave"),
    ("Groove C", "groove", 16, 0.7, 0.7, "suave"),
    ("Break 2", "break", 16, 0.3, 0.25, "golpe"),
    ("Rise 2", "rise", 8, 0.35, 0.9, "suave"),
    ("Drop", "climax", 32, 0.95, 0.9, "golpe"),
    ("Outro", "outro", 16, 0.5, 0.2, "suave"),
]


_POR_NOMBRE = [(r"intro|inicio|comienzo|amanecer|llamado", "intro"), (r"outro|final|cierre|fin\b|despedida|ocaso", "outro"),
               (r"rise|subida|tensi|ascenso|fuego|vuelta", "rise"), (r"break|puente|respiro|pausa|valle|c[ií]rculo|ceremonia", "break"),
               (r"cl[ií]max|drop|pico|peak|cumbre", "climax")]


def tipo_de(nombre):
    """El tipo de una parte solo por su nombre («Groove B» → groove, «Drop» → climax)."""
    for patron, tipo in _POR_NOMBRE:
        if re.search(patron, nombre.lower()):
            return tipo
    return "groove"


def tipos_de(partes):
    """El tipo de cada parte con su contexto: nombre, energía (relativa a la más alta del tema)
    y largo. Una parte corta que lleva a otra más fuerte es una subida; la más intensa, clímax
    («Drive», «Trance», «Viaje»…); un bajón de energía, break; un «final» con toda la energía
    («Cumbre final») es clímax, no outro."""
    if not partes:
        return []
    e = [float(p.get("energia", 0.5)) for p in partes]
    tope = max(e) or 1.0
    res = []
    for i, p in enumerate(partes):
        rel, n = e[i] / tope, p["nombre"].lower()
        siguiente = e[i + 1] if i + 1 < len(partes) else 0.0
        anterior = e[i - 1] if i else e[i]
        tipo = tipo_de(p["nombre"])
        if tipo == "outro" and rel >= 0.8:
            tipo = "climax"
        elif tipo == "intro" and rel >= 0.6:
            tipo = "groove"
        elif tipo == "groove" and not re.search(r"groove|pulso|ritmo|tema|build|bombo|beat|tambor|toms", n) or tipo == "groove" and rel >= 0.88:
            if p.get("compases", 16) <= 8 and siguiente > e[i]:
                tipo = "rise"
            elif rel >= 0.88:
                tipo = "climax"
            elif i <= 1 and rel < 0.4:
                tipo = "intro"
            elif i >= len(partes) - 2 and e[i] < anterior:
                tipo = "outro"
            elif e[i] < anterior - 0.2:
                tipo = "break"
        if tipo == "rise" and siguiente <= e[i] and i + 1 < len(partes):
            tipo = "break"    # una «vuelta» que no sube a nada
        res.append(tipo)
    return res


def _p(armonia, suenan, a=None, b=None, bajo=None, pads=None, **parte):
    """Lo que hace un tipo de parte en un mapa."""
    return {"armonia": armonia, "suenan": set(suenan.split()), "a": a or {}, "b": b or {}, "bajo": bajo or {},
            "pads": pads or {}, "parte": parte}


RISE = {"riser": True, "hueco": True}
SUBE = {"tresillo_subida": True}            # la secuencia va de tresillos a semicorcheas en la subida
ECO = {"eco": "3/16", "eco_repeticiones": 2, "eco_caida": 0.45}
GATE = {"pulso": 7, "ritmo": "euclides", "golpe": 0.55}

# Cada mapa: nombre, mood, escala base, de dónde sale (foro) y un tipo de parte → lista de
# variantes (la 1.ª parte de ese tipo usa la 1.ª, la 2.ª la 2.ª…, y se repite la última).
MAPAS = {
    "misterioso": {
        "nombre": "Misterioso", "mood": "Misterioso", "escala": "frigio",
        "descripcion": "El intro y el groove en la raíz (solo cambian los pads); la subida y el clímax en contracanto: el bajo sube i–♭III–iv–v y los sintes llevan su propio camino. Eco 3/16 en el riff.",
        "seeds": ("MIS-A", "MIS-B"),
        "tipos": {
            "intro": [_p("solo_pad", "pads bajo a", a={"estilo": "arpegio3", "octava": 1}, bajo={"estilo": "rolling"})],
            "groove": [_p("solo_pad", "pads bajo a b", a={"estilo": "arpegio3", "octava": 1}, b=dict({"estilo": "euclidiano", "octava": 1}, **ECO),
                          bajo={"estilo": "rolling", "sigue_lead": 0.8})],
            "break": [_p("pedal", "pads a", a={"estilo": "arpegio3", "octava": 1})],
            "rise": [_p("Misterioso contracanto", "pads a", a=dict({"estilo": "arpegio3", "octava": 1}, **SUBE), **RISE)],
            "climax": [_p("Misterioso contracanto", "pads bajo a b", a={"estilo": "arpegio3", "octava": 1},
                          b=dict({"estilo": "euclidiano", "octava": 1}, **ECO), bajo={"estilo": "rolling", "sigue_lead": 0.8}),
                       _p("Misterioso contracanto melódico", "pads bajo a b", a={"estilo": "arpegio3", "octava": 1},
                          b=dict({"estilo": "acido", "octava": 1}, **ECO), bajo={"estilo": "rolling", "sigue_lead": 0.8})],
            "outro": [_p("solo_pad", "pads bajo a", a={"estilo": "arpegio3", "octava": 1}, bajo={"estilo": "rolling"})],
        },
    },
    "goa_clasico": {
        "nombre": "Goa clásico", "mood": "Clásico", "escala": "frigio",
        "descripcion": "Como en el foro: el bajo anclado en la raíz con giros a la ♭VII y la ♭II y dos ácidos que se cruzan (16 y 12 pasos); en el clímax, el descenso cromático de «LSD» con arpegios de séptima y eco 3/16.",
        "seeds": ("CLA-A", "CLA-B"),
        "tipos": {
            "intro": [_p("pedal", "pads bajo a", a={"estilo": "acido", "largo": 16}, bajo={"estilo": "rolling"})],
            "groove": [_p("Pedal ♭VII–♭II (dos ácidos)", "pads bajo a", a={"estilo": "acido", "largo": 16}, bajo={"estilo": "rolling", "sigue_lead": 0.6}),
                       _p("Pedal ♭VII–♭II (dos ácidos)", "pads bajo a b", a={"estilo": "acido", "largo": 16, "operadores": 1.0, "operador_frase": 4},
                          b={"estilo": "acido", "largo": 12}, bajo={"estilo": "rolling", "sigue_lead": 0.6})],
            "break": [_p("pedal", "pads a", a=dict({"estilo": "arpegio3", "octava": 1}, **ECO))],
            "rise": [_p("Descenso cromático", "pads a", a=dict({"estilo": "arpegio3", "octava": 1}, **SUBE), **RISE)],
            "climax": [_p("Descenso cromático", "pads bajo a b", a=dict({"estilo": "arpegio3", "octava": 1}, **ECO), b={"estilo": "psytrance"},
                          bajo={"estilo": "rolling", "sigue_lead": 0.6}),
                       _p("Descenso cromático", "pads bajo a b", a=dict({"estilo": "arpegio3", "octava": 1}, **ECO), b={"estilo": "acido", "largo": 12},
                          bajo={"estilo": "rolling", "sigue_lead": 0.6})],
            "outro": [_p("Pedal ♭VII–♭II (dos ácidos)", "bajo a", a={"estilo": "acido", "largo": 16}, bajo={"estilo": "rolling"})],
        },
    },
    "doble_acido": {
        "nombre": "Dos ácidos", "mood": "Clásico", "escala": "frigio",
        "descripcion": "Del foro: «dos bajos y dos ácidos» de largos distintos dan 4 combinaciones; los ácidos entran de a uno y en el pico suenan juntos. Armonía casi quieta, en la raíz; frase AAAB en el primero.",
        "seeds": ("ACI-A", "ACI-B"),
        "tipos": {
            "intro": [_p("solo_pad", "bajo a", a={"estilo": "acido", "largo": 16}, bajo={"estilo": "offbeat"})],
            "groove": [_p("pedal", "pads bajo a", a={"estilo": "acido", "largo": 16, "operadores": 1.0, "operador_frase": 4}, bajo={"estilo": "rolling"}),
                       _p("Pedal ♭VII–♭II (dos ácidos)", "pads bajo a b", a={"estilo": "acido", "largo": 16, "operadores": 1.0, "operador_frase": 4},
                          b=dict({"estilo": "acido", "largo": 12}, **ECO), bajo={"estilo": "rolling", "sigue_lead": 0.7})],
            "break": [_p("pedal", "pads b", b=dict({"estilo": "acido", "largo": 12}, **ECO))],
            "rise": [_p("Pedal ♭VII–♭II (dos ácidos)", "pads a b", a=dict({"estilo": "acido", "largo": 16}, **SUBE), b={"estilo": "acido", "largo": 12}, **RISE)],
            "climax": [_p("Pedal ♭VII–♭II (dos ácidos)", "pads bajo a b", a={"estilo": "acido", "largo": 16}, b=dict({"estilo": "acido", "largo": 12}, **ECO),
                          bajo={"estilo": "rolling", "sigue_lead": 0.7})],
            "outro": [_p("solo_pad", "bajo a", a={"estilo": "acido", "largo": 16}, bajo={"estilo": "offbeat"})],
        },
    },
    "oriental": {
        "nombre": "Oriental (Hijaz)", "mood": "Oriental", "escala": "frigio_dominante",
        "descripcion": "Frigio dominante (Hijaz): según el foro, subir una cuarta suena más fuerte que una quinta. Groove en i–iv con el ácido en eco; clímax con el camino i–v–♭VI–♭II.",
        "seeds": ("ORI-A", "ORI-B"),
        "tipos": {
            "intro": [_p("pedal", "pads bajo a", a={"estilo": "arpegio3", "octava": 1}, bajo={"estilo": "offbeat"})],
            "groove": [_p("Hijaz", "pads bajo a b", a={"estilo": "arpegio3", "octava": 1}, b=dict({"estilo": "acido"}, **ECO),
                          bajo={"estilo": "rolling", "sigue_lead": 0.6})],
            "break": [_p("pedal", "pads a", a=dict({"estilo": "largas", "octava": 1}, **ECO))],
            "rise": [_p("Hijaz", "pads a", a=dict({"estilo": "arpegio3", "octava": 1}, **SUBE), **RISE)],
            "climax": [_p("Oscuro 1", "pads bajo a b", a={"estilo": "psytrance", "octava": 1}, b=dict({"estilo": "rolling", "caracter": "fullon"}, **ECO),
                          bajo={"estilo": "rolling", "sigue_lead": 0.6})],
            "outro": [_p("Hijaz", "pads bajo a", a={"estilo": "arpegio3", "octava": 1}, bajo={"estilo": "offbeat"})],
        },
    },
    "doble_armonica": {
        "nombre": "Bhairav", "mood": "Oriental", "escala": "doble_armonica",
        "descripcion": "La doble armónica (el Bhairav que citan en el foro): pads en drone mientras los sintes suben y bajan i–♭II–♭III–♭II; el clímax con el pedal que cae a ♭II.",
        "seeds": ("BHA-A", "BHA-B"),
        "tipos": {
            "intro": [_p("pedal", "pads a", a=dict({"estilo": "largas", "octava": 1}, **ECO))],
            "groove": [_p("Oscuro 2", "pads bajo a b", a={"estilo": "arpegio3", "octava": 1}, b={"estilo": "acido"}, bajo={"estilo": "galope", "sigue_lead": 0.5})],
            "break": [_p("pedal", "pads a", a=dict({"estilo": "largas", "octava": 1}, **ECO))],
            "rise": [_p("Oscuro 2", "pads a", a=dict({"estilo": "arpegio3", "octava": 1}, **SUBE), **RISE)],
            "climax": [_p("Oscuro 5", "pads bajo a b", a={"estilo": "psytrance", "octava": 1}, b=dict({"estilo": "rolling", "caracter": "dark"}, **ECO),
                          bajo={"estilo": "galope", "sigue_lead": 0.5})],
            "outro": [_p("pedal", "pads a", a=dict({"estilo": "largas", "octava": 1}, **ECO))],
        },
    },
    "oscuro_galope": {
        "nombre": "Oscuro galope", "mood": "Oscuro", "escala": "frigio",
        "descripcion": "Oscuro sin pastosidad: el color va de paso y el bajo en galope empuja. Groove con pedal que cae a ♭II; clímax con el viaje oscuro más claro (Oscuro 4: Fa–Mi♭–Re♭–Do).",
        "seeds": ("OSC-A", "OSC-B"),
        "tipos": {
            "intro": [_p("solo_pad", "pads bajo a", a={"estilo": "rolling", "caracter": "dark"}, bajo={"estilo": "galope"})],
            "groove": [_p("Oscuro 3", "pads bajo a b", a={"estilo": "rolling", "caracter": "dark"}, b={"estilo": "euclidiano", "caracter": "dark"},
                          bajo={"estilo": "galope", "sigue_lead": 0.5})],
            "break": [_p("pedal", "pads a", a=dict({"estilo": "euclidiano", "caracter": "dark"}, **ECO))],
            "rise": [_p("Oscuro 4", "pads a", a=dict({"estilo": "acido"}, **SUBE), **RISE)],
            "climax": [_p("Oscuro 4", "pads bajo a b", a={"estilo": "acido"}, b=dict({"estilo": "rolling", "caracter": "dark"}, **ECO),
                          bajo={"estilo": "galope", "sigue_lead": 0.5})],
            "outro": [_p("solo_pad", "pads bajo a", a={"estilo": "rolling", "caracter": "dark"}, bajo={"estilo": "galope"})],
        },
    },
    "hipnotico": {
        "nombre": "Hipnótico (minimal)", "mood": "Oscuro", "escala": "frigio",
        "descripcion": "Modal y casi quieto, como pide el foro para el Goa oscuro: todo en la raíz con el bajo en oom-pah (offbeat) y secuencias euclidianas con eco; solo el clímax se mueve, con el pedal ♭VII–♭II.",
        "seeds": ("HIP-A", "HIP-B"),
        "tipos": {
            "intro": [_p("pedal", "bajo a", a=dict({"estilo": "euclidiano", "caracter": "dark"}, **ECO), bajo={"estilo": "offbeat"})],
            "groove": [_p("pedal", "pads bajo a b", a=dict({"estilo": "euclidiano", "caracter": "dark"}, **ECO), b={"estilo": "largas"},
                          bajo={"estilo": "offbeat", "sigue_lead": 0.4})],
            "break": [_p("pedal", "pads a", a=dict({"estilo": "euclidiano", "caracter": "dark"}, **ECO))],
            "rise": [_p("pedal", "pads a", a=dict({"estilo": "euclidiano", "caracter": "dark"}, **SUBE), **RISE)],
            "climax": [_p("Pedal ♭VII–♭II (dos ácidos)", "pads bajo a b", a=dict({"estilo": "euclidiano", "caracter": "dark"}, **ECO), b={"estilo": "acido", "largo": 12},
                          bajo={"estilo": "rolling", "sigue_lead": 0.5})],
            "outro": [_p("pedal", "bajo a", a=dict({"estilo": "euclidiano", "caracter": "dark"}, **ECO), bajo={"estilo": "offbeat"})],
        },
    },
    "gateado": {
        "nombre": "Pad gateado 96", "mood": "Clásico", "escala": "frigio",
        "descripcion": "El trance gate de los 90: el pad cortado en ritmo sobre i–♭II–i–♭vii, rolling Goa y arpegio en contracanto; en el break el pad queda solo, sostenido.",
        "seeds": ("GAT-A", "GAT-B"),
        "tipos": {
            "intro": [_p("solo_pad", "pads bajo", bajo={"estilo": "rolling"}, pads=GATE)],
            "groove": [_p("Pad gateado", "pads bajo a b", a={"estilo": "rolling", "caracter": "goa"}, b=dict({"estilo": "arpegio3", "octava": 1}, **ECO),
                          bajo={"estilo": "rolling", "sigue_lead": 0.6}, pads=GATE)],
            "break": [_p("Pad gateado", "pads b", b=dict({"estilo": "arpegio3", "octava": 1}, **ECO))],
            "rise": [_p("Pad gateado", "pads b", b=dict({"estilo": "arpegio3", "octava": 1}, **SUBE), pads=GATE, **RISE)],
            "climax": [_p("Pad gateado", "pads bajo a b", a={"estilo": "rolling", "caracter": "goa"}, b=dict({"estilo": "arpegio3", "octava": 1}, **ECO),
                          bajo={"estilo": "rolling", "sigue_lead": 0.6}, pads=GATE)],
            "outro": [_p("solo_pad", "pads bajo", bajo={"estilo": "rolling"}, pads=GATE)],
        },
    },
    "melodico": {
        "nombre": "Viaje melódico", "mood": "Misterioso", "escala": "menor",
        "descripcion": "Misterioso y energético sin oscuridad: menor natural con i–v–iv–ii en el groove (Misterioso 1) y el contracanto melódico en el clímax.",
        "seeds": ("MEL-A", "MEL-B"),
        "tipos": {
            "intro": [_p("solo_pad", "pads bajo a", a={"estilo": "arpegio3", "octava": 1}, bajo={"estilo": "rolling"})],
            "groove": [_p("Misterioso 1", "pads bajo a b", a={"estilo": "galope", "caracter": "goa"}, b=dict({"estilo": "rolling", "caracter": "fullon"}, **ECO),
                          bajo={"estilo": "rolling", "sigue_lead": 0.6})],
            "break": [_p("pedal", "pads a", a=dict({"estilo": "arpegio3", "octava": 1}, **ECO))],
            "rise": [_p("Misterioso contracanto melódico", "pads a", a=dict({"estilo": "arpegio3", "octava": 1}, **SUBE), **RISE)],
            "climax": [_p("Misterioso contracanto melódico", "pads bajo a b", a={"estilo": "arpegio3", "octava": 1}, b=dict({"estilo": "acido", "octava": 1}, **ECO),
                          bajo={"estilo": "rolling", "sigue_lead": 0.6})],
            "outro": [_p("solo_pad", "pads bajo a", a={"estilo": "arpegio3", "octava": 1}, bajo={"estilo": "rolling"})],
        },
    },
    "arpegios_lsd": {
        "nombre": "Arpegios de séptima", "mood": "Clásico", "escala": "frigio",
        "descripcion": "La idea armónica de «LSD» que transcriben en el foro: arpegios de i m7 a ♭VI maj7 con el bajo llegando por semitono, desde el groove; la subida en tresillos.",
        "seeds": ("LSD-A", "LSD-B"),
        "tipos": {
            "intro": [_p("pedal", "pads a", a=dict({"estilo": "arpegio3", "octava": 1}, **ECO))],
            "groove": [_p("Descenso cromático", "pads bajo a", a=dict({"estilo": "arpegio3", "octava": 1}, **ECO), bajo={"estilo": "rolling", "sigue_lead": 0.6}),
                       _p("Descenso cromático", "pads bajo a b", a=dict({"estilo": "arpegio3", "octava": 1}, **ECO), b={"estilo": "psytrance"},
                          bajo={"estilo": "rolling", "sigue_lead": 0.6})],
            "break": [_p("Descenso cromático", "pads a", a=dict({"estilo": "arpegio3", "octava": 1}, **ECO))],
            "rise": [_p("Descenso cromático", "pads a", a=dict({"estilo": "arpegio3", "octava": 1}, **SUBE), **RISE)],
            "climax": [_p("Descenso cromático", "pads bajo a b", a=dict({"estilo": "arpegio3", "octava": 1}, **ECO), b={"estilo": "acido"},
                          bajo={"estilo": "rolling", "sigue_lead": 0.6})],
            "outro": [_p("pedal", "pads a", a=dict({"estilo": "arpegio3", "octava": 1}, **ECO))],
        },
    },
}

MOODS = ("Misterioso", "Clásico", "Oriental", "Oscuro")


# --- Armonía de una parte ---

def _musica(armonia, escala_base):
    """Las claves de `musica` para una armonía del mapa: solo_pad, pedal (drone en la tónica) o un preset."""
    if armonia == "solo_pad":
        return {"conjunto": "solo_pad", "escala": escala_base, "viaje_preset": ""}
    if armonia == "pedal":
        return {"conjunto": "viaje", "escala": escala_base, "viaje": "0", "viaje_cada": 4, "viaje_pads": "drone",
                "voces": "raiz:fijo:0:0;quinta:fijo:0:0", "viaje_cromatico": False, "viaje_preset": "Pedal en la tónica"}
    p = next(x for x in conjunto.PRESETS if x["nombre"] == armonia)
    return {"conjunto": "viaje", "escala": p["escala"], "viaje": p["viaje"], "viaje_cada": p["cada"], "viaje_pads": p["pads"],
            "voces": p["voces"], "viaje_cromatico": bool(p.get("cromatico")), "viaje_preset": p["nombre"]}


def nombre_armonia(armonia):
    return {"solo_pad": "Solo cambia el pad", "pedal": "Pedal en la tónica"}.get(armonia, armonia)


def _variante(mapa, tipo, n):
    lista = mapa["tipos"].get(tipo) or mapa["tipos"]["groove"]
    return lista[min(n, len(lista) - 1)]


def plan(clave, partes=None, tipos=None):
    """Qué va en cada parte: [(parte, tipo, variante, índice de variante)]. Sin `partes`, la
    estructura del mapa; `tipos` (uno por parte) corrige lo que se reconoce solo."""
    mapa = MAPAS[clave]
    if partes is None:
        partes = [{"nombre": n, "compases": c, "energia": a, "energia_fin": b, "entrada": e} for n, _t, c, a, b, e in ESTRUCTURA]
        solos = [t for _n, t, *_r in ESTRUCTURA]
    else:
        solos = tipos_de(partes)
    if tipos:
        solos = [t if t in TIPOS else solos[i] for i, t in enumerate(list(tipos)[:len(partes)])] + solos[len(tipos):]
    vistos, res = {}, []
    for p, tipo in zip(partes, solos):
        n = vistos.get(tipo, 0)
        vistos[tipo] = n + 1
        k = min(n, len(mapa["tipos"].get(tipo) or mapa["tipos"]["groove"]) - 1)
        res.append((p, tipo, _variante(mapa, tipo, n), k))
    return res


def _orden(suenan):
    return [x for x in ("pads", "bajo", "a", "b") if x in suenan]


def lista():
    """Para la app: los mapas con su vista previa sobre la estructura del mapa."""
    res = []
    for clave, m in MAPAS.items():
        res.append({"clave": clave, "nombre": m["nombre"], "mood": m["mood"], "descripcion": m["descripcion"],
                    "partes": [{"nombre": p["nombre"], "compases": p["compases"], "tipo": t, "armonia": nombre_armonia(v["armonia"]),
                                "suenan": _orden(v["suenan"])} for p, t, v, _k in plan(clave)]})
    return res


def vista(clave, partes, tipos=None):
    """Vista previa del mapa sobre tus partes."""
    return [{"nombre": p["nombre"], "compases": p["compases"], "tipo": t, "armonia": nombre_armonia(v["armonia"]),
             "suenan": _orden(v["suenan"])} for p, t, v, _k in plan(clave, partes, tipos)]


# --- Aplicar ---

def _config_de_parte(cfg, mapa, var, energia, seeds):
    """La configuración de una parte: la de ahora con la armonía, los motores y los estilos del mapa."""
    from .config import fabrica_secuencia, secuencia_nueva
    c = copy.deepcopy(cfg)
    c["musica"].update(_musica(var["armonia"], mapa["escala"]))
    while len(c["secuencia"]) < 2:
        nueva = secuencia_nueva(c["secuencia"][-1] if c["secuencia"] else {})
        nueva["nombre"] = "AB"[len(c["secuencia"])]
        c["secuencia"].append(nueva)
    for k, s in enumerate(c["secuencia"]):
        if k < 2:
            limpia = fabrica_secuencia(s)
            limpia.update(var["ab"[k]])
            limpia["seed"] = seeds[k]
            limpia["activa"] = "ab"[k] in var["suenan"]
            c["secuencia"][k] = limpia
        else:
            s["activa"] = False
    c["bajo"].update(var["bajo"])
    c["bajo"]["activo"] = "bajo" in var["suenan"]
    c["pads"]["activo"] = "pads" in var["suenan"]
    c["pads"].update({"pulso": 0} if not var["pads"] else var["pads"])
    c["dialogo"]["activo"] = False
    c["forma"]["energia"] = energia
    return c


def aplicar(cfg, clave, usar_partes=True, tipos=None):
    """Devuelve (partes, escenas, armonia_tema) del tema con el mapa puesto. Con `usar_partes`
    (y si hay partes), las conserva (nombres, compases, energía, entrada) y les cambia la escena;
    si no, arma la estructura del mapa. Cada parte tiene su escena, con su nombre (máximo 16;
    después comparten la de su tipo)."""
    mapa = MAPAS[clave]
    propias = usar_partes and cfg.get("parte")
    base = [dict(p) for p in cfg["parte"]] if propias else None
    escenas, por_variante, partes = [], {}, []
    for p, tipo, var, k in plan(clave, base, tipos if propias else None):
        parte = dict(p) if propias else {"nombre": p["nombre"], "compases": p["compases"], "escena": -1, "energia": p["energia"],
                                         "energia_fin": p["energia_fin"], "entrada": p["entrada"]}
        # El final de la parte: las subidas van con «rise» (si ya tienen uno, se queda el suyo);
        # las demás conservan el que trae tu plantilla. Sin «final», normalizar crea la
        # transición «Subida» desde riser/hueco.
        if tipo == "rise" and not (parte.get("final") == "rise" and parte.get("final_rise")):
            for clave_final in ("final", "final_rise", "final_fill", "final_break"):
                parte.pop(clave_final, None)
            parte.update(riser=True, hueco=True)
        elif not propias:
            parte.update(riser=False, hueco=False)
        # Cada parte con su escena, con el nombre de la parte (así buscas seeds en cada una sin
        # tocar las demás). Si ya no caben (más de 16 partes), comparte la de su mismo tipo.
        llave = (tipo, k)
        if len(escenas) < forma.MAX_ESCENAS:
            c = _config_de_parte(cfg, mapa, var, parte.get("energia", 0.5), mapa["seeds"])
            escena = forma.escena_de(c, parte["nombre"])
            escena["armonia_propia"] = True
            escenas.append(escena)
            por_variante.setdefault(llave, len(escenas) - 1)
            parte["escena"] = len(escenas) - 1
        else:
            parte["escena"] = por_variante.get(llave, por_variante.get((tipo, 0), 0))
        partes.append(parte)
    primera = json.loads(escenas[0]["datos"])
    return partes, escenas, dict(cfg["musica"], **primera.get("musica", {}))
