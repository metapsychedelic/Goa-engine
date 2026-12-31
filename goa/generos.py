"""Perfiles de género para cada motor: pads, llamada y respuesta y cada secuencia.

Cada motor tiene su propio selector de género, independiente de los demás: se
puede tener pads ambient, un diálogo chillgressive y un bajo psy chill. Elegir
un género escribe sus valores en la configuración de ese motor, así después se
ajusta todo a mano. Nunca toca destinos, canales, fuerza ni variantes.

La escala es común a todos (en Música), para que nada choque. El género de
Música es un atajo: pone la escala y el mismo género en todos los motores.
"""

from . import copia
from .generador import ESTILOS_POR_GENERO

GENEROS = {
    "goa": {
        "nombre": "Goa",
        "musica": {"escala": "frigio", "desplazamiento": 0.0, "tension": 0.4},
        "pads": {"progresion": "i_bII", "acorde": "menor_add9", "cambia_cada": 16, "apertura": "abierta",
                 "ataque": "ligado", "drone": False, "rasgueo": 1, "pulso": 0, "variacion": 0.15, "suspensiones": 0.3},
        "dialogo": {"rejilla": "corcheas", "espacio": 1, "evolucion": 0.5, "mutar_cada": 4},
        "llamada": {"golpes": 3, "gate": 0.5, "oscuridad": 0.7},
        "respuesta": {"golpes": 2, "gate": 0.6, "oscuridad": 0.7},
    },
    "psytrance": {
        "nombre": "Psytrance",
        "musica": {"escala": "frigio", "desplazamiento": 0.0, "tension": 0.5},
        "pads": {"progresion": "i_bII", "acorde": "menor_add9", "cambia_cada": 16, "apertura": "abierta",
                 "ataque": "ligado", "drone": False, "rasgueo": 1, "pulso": 0, "variacion": 0.1, "suspensiones": 0.2},
        "dialogo": {"rejilla": "semicorcheas", "espacio": 2, "evolucion": 0.5, "mutar_cada": 4},
        "llamada": {"golpes": 3, "gate": 0.35, "oscuridad": 0.8},
        "respuesta": {"golpes": 2, "gate": 0.35, "oscuridad": 0.8},
    },
    "psy_chill": {
        "nombre": "Psy chill",
        "musica": {"escala": "dorico", "desplazamiento": 0.2, "tension": 0.3},
        "pads": {"progresion": "i_IV_i_bVII", "acorde": "menor_add9", "cambia_cada": 4, "apertura": "abierta",
                 "ataque": "ligado", "drone": False, "rasgueo": 2, "pulso": 3, "variacion": 0.1, "suspensiones": 0.4},
        "dialogo": {"rejilla": "corcheas", "espacio": 1, "evolucion": 0.4, "mutar_cada": 4},
        "llamada": {"golpes": 3, "gate": 0.45, "oscuridad": 0.45},
        "respuesta": {"golpes": 3, "gate": 0.5, "oscuridad": 0.45},
    },
    "chillgressive": {
        "nombre": "Chillgressive",
        "musica": {"escala": "menor", "desplazamiento": 0.1, "tension": 0.5},
        "pads": {"progresion": "i_bVI_bVII_v", "acorde": "menor_add9", "cambia_cada": 8, "apertura": "abierta",
                 "ataque": "ligado", "drone": False, "rasgueo": 1, "pulso": 0, "variacion": 0.1, "suspensiones": 0.2},
        "dialogo": {"rejilla": "semicorcheas", "espacio": 2, "evolucion": 0.4, "mutar_cada": 8},
        "llamada": {"golpes": 5, "gate": 0.4, "oscuridad": 0.7},
        "respuesta": {"golpes": 4, "gate": 0.4, "oscuridad": 0.7},
    },
    "chillout": {
        "nombre": "Chillout",
        "musica": {"escala": "menor", "desplazamiento": 0.5, "tension": 0.2},
        "pads": {"progresion": "i_bVI_iv_v", "acorde": "novena", "cambia_cada": 4, "apertura": "cerrada",
                 "ataque": "ligado", "drone": False, "rasgueo": 3, "pulso": 0, "variacion": 0.1, "suspensiones": 0.5},
        "dialogo": {"rejilla": "corcheas", "espacio": 2, "evolucion": 0.3, "mutar_cada": 4},
        "llamada": {"golpes": 3, "gate": 0.7, "oscuridad": 0.45},
        "respuesta": {"golpes": 2, "gate": 0.8, "oscuridad": 0.45},
    },
    # Zenon / dark prog (0.96): de lo aprendido de Dekel y del zenonesque: bajo de notas largas
    # que dejan libre el bombo, armonía quieta (va y vuelve cada 16), secuencias escasas en ciclos
    # impares y una sola cosa que cambia a la vez. Pide 132-138 BPM en la Circuit.
    "zenon": {
        "nombre": "Zenon / dark prog",
        "musica": {"escala": "frigio", "desplazamiento": 0.1, "tension": 0.4},
        "forma": {"un_cambio": True, "espacio_bombo": 0.3},
        "pads": {"progresion": "i_bVII_bVI_bVII", "acorde": "menor_add9", "cambia_cada": 16, "apertura": "abierta",
                 "ataque": "ligado", "drone": False, "rasgueo": 1, "pulso": 0, "variacion": 0.05, "suspensiones": 0.3},
        "dialogo": {"rejilla": "semicorcheas", "espacio": 3, "evolucion": 0.3, "mutar_cada": 8},
        "llamada": {"golpes": 3, "gate": 0.35, "oscuridad": 0.85},
        "respuesta": {"golpes": 2, "gate": 0.35, "oscuridad": 0.85},
    },
    # Full-on (0.162): de la colección analizada (Outsiders, Imaginarium, Avalon): 142-146 BPM,
    # bajo full-on que camina, armonía casi pedal (la i y cada tanto la iv), secuencias que
    # esquivan el bombo. Pide 142-146 BPM en la Circuit.
    "fullon": {
        "nombre": "Full-on",
        "musica": {"escala": "menor", "desplazamiento": 0.0, "tension": 0.5},
        "pads": {"progresion": "pedal_iv", "acorde": "menor_add9", "cambia_cada": 4, "apertura": "abierta",
                 "ataque": "ligado", "drone": False, "rasgueo": 1, "pulso": 0, "variacion": 0.1, "suspensiones": 0.2},
        "dialogo": {"rejilla": "semicorcheas", "espacio": 2, "evolucion": 0.5, "mutar_cada": 4},
        "llamada": {"golpes": 3, "gate": 0.45, "oscuridad": 0.7},
        "respuesta": {"golpes": 2, "gate": 0.45, "oscuridad": 0.7},
    },
    # UK psy / hipnótico (0.162): Braincell, Tristan, Spirit Architect: 143-146 BPM, rolling,
    # riff en ciclo de 3 que gira sobre el compás, armonía quieta, algo cambia cada 4 compases
    # (prende la rotación del director). Pide 145 BPM en la Circuit.
    "uk_psy": {
        "nombre": "UK psy / hipnótico",
        "musica": {"escala": "frigio", "desplazamiento": 0.0, "tension": 0.4},
        "forma": {"rotacion": True},
        "pads": {"progresion": "pedal_VII", "acorde": "menor_add9", "cambia_cada": 4, "apertura": "abierta",
                 "ataque": "ligado", "drone": False, "rasgueo": 1, "pulso": 0, "variacion": 0.05, "suspensiones": 0.2},
        "dialogo": {"rejilla": "semicorcheas", "espacio": 2, "evolucion": 0.4, "mutar_cada": 4},
        "llamada": {"golpes": 2, "gate": 0.4, "oscuridad": 0.85},
        "respuesta": {"golpes": 2, "gate": 0.4, "oscuridad": 0.85},
    },
    "ambient": {
        "nombre": "Ambient",
        "musica": {"escala": "lidio", "desplazamiento": 0.6, "tension": 0.1},
        "pads": {"progresion": "pedal_I_II", "acorde": "novena", "cambia_cada": 16, "apertura": "amplia",
                 "ataque": "ligado", "drone": True, "rasgueo": 24, "pulso": 0, "variacion": 0.0, "suspensiones": 0.6},
        "dialogo": {"rejilla": "corcheas", "espacio": 3, "evolucion": 0.3, "mutar_cada": 8},
        "llamada": {"golpes": 2, "gate": 1.0, "oscuridad": 0.3},
        "respuesta": {"golpes": 1, "gate": 1.0, "oscuridad": 0.3},
    },
}

# Carácter de una secuencia por género (el estilo es el primero de su lista).
SECUENCIAS = {
    "goa": {"posicion": "offbeat", "largo": 16, "gate": 0.55, "pedal": 0.5, "swing": 0.0, "largas": 0.0},
    "psytrance": {"posicion": "todos", "largo": 16, "gate": 0.5, "pedal": 0.6, "swing": 0.0, "largas": 0.0},
    "psy_chill": {"posicion": "offbeat", "largo": 16, "gate": 0.5, "pedal": 0.6, "swing": 0.05, "largas": 0.0},
    "chillgressive": {"posicion": "offbeat", "largo": 16, "gate": 0.45, "pedal": 0.55, "swing": 0.0, "largas": 0.0},
    "chillout": {"posicion": "todos", "largo": 16, "gate": 0.9, "pedal": 0.5, "swing": 0.1, "largas": 0.6},
    "zenon": {"posicion": "todos", "largo": 16, "gate": 0.4, "pedal": 0.6, "swing": 0.08, "largas": 0.0,
              "figura": "ciclo", "ciclo": 5, "respuesta_par": 0.4},
    "ambient": {"posicion": "todos", "largo": 13, "gate": 1.0, "pedal": 0.4, "swing": 0.0, "largas": 1.0},
    "fullon": {"posicion": "offbeat", "largo": 16, "gate": 0.55, "pedal": 0.5, "swing": 0.0, "largas": 0.0},
    "uk_psy": {"posicion": "todos", "largo": 16, "gate": 0.45, "pedal": 0.6, "swing": 0.0, "largas": 0.0,
               "figura": "ciclo", "ciclo": 3},
}
for _g, _s in SECUENCIAS.items():
    _s["estilo"] = ESTILOS_POR_GENERO[_g][0]

# Bajo por género: su estilo y cuánto camina.
BAJO = {
    "goa": {"estilo": "rolling", "gate": 0.6, "movimiento": 0.3, "frase": 4, "octava": 0,
            "evolucion": 0.3, "swing": 0.0, "slide": 0.0, "arco": 0.0},
    "psytrance": {"estilo": "rolling", "gate": 0.5, "movimiento": 0.2, "frase": 4, "octava": 0,
                  "evolucion": 0.2, "swing": 0.0, "slide": 0.0, "arco": 0.0},
    "psy_chill": {"estilo": "galope", "gate": 0.7, "movimiento": 0.4, "frase": 4, "octava": 0,
                  "evolucion": 0.3, "swing": 0.05, "slide": 0.1, "arco": 0.0},
    "chillgressive": {"estilo": "chillgressive", "gate": 0.45, "movimiento": 0.3, "frase": 8, "octava": 0,
                      "evolucion": 0.2, "swing": 0.0, "slide": 0.0, "arco": 0.0},
    "chillout": {"estilo": "dub", "gate": 0.9, "movimiento": 0.5, "frase": 4, "octava": 0,
                 "evolucion": 0.3, "swing": 0.1, "slide": 0.0, "arco": 0.0},
    "zenon": {"estilo": "zenon", "gate": 0.95, "movimiento": 0.0, "frase": 4, "octava": 0,
              "evolucion": 0.15, "swing": 0.08, "slide": 0.0, "arco": 0.5},
    "ambient": {"estilo": "sub", "gate": 1.0, "movimiento": 0.0, "frase": 4, "octava": -1,
                "evolucion": 0.2, "swing": 0.0, "slide": 0.0, "arco": 0.0},
    "fullon": {"estilo": "fullon", "gate": 0.5, "movimiento": 0.4, "frase": 4, "octava": 0,
               "evolucion": 0.3, "swing": 0.0, "slide": 0.0, "arco": 0.0},
    "uk_psy": {"estilo": "rolling", "gate": 0.5, "movimiento": 0.1, "frase": 4, "octava": 0,
               "evolucion": 0.2, "swing": 0.0, "slide": 0.0, "arco": 0.0},
}

# Estilos de bajo que muestra cada género (el primero es el que pone al elegir el género).
ESTILOS_BAJO_POR_GENERO = {
    "goa": ("rolling", "fullon", "tresillo", "galope", "saltado", "offbeat",
            "goa90", "goa90_var", "goa90_mezcla", "goa90_lsd", "goa90_303",
            "goa90_capas", "goa90_grave", "goa90_alta"),
    "psytrance": ("rolling", "fullon", "galope", "saltado", "tresillo", "sincopado", "trote", "zenon"),
    "psy_chill": ("galope", "offbeat", "saltado", "dub", "zenon"),
    "chillgressive": ("chillgressive", "rolling", "offbeat", "galope", "sincopado", "trote"),
    "chillout": ("dub", "offbeat", "sub"),
    "zenon": ("zenon", "trote", "offbeat", "sincopado", "dub"),
    "ambient": ("sub", "dub"),
    "fullon": ("fullon", "rolling", "galope", "saltado"),
    "uk_psy": ("rolling", "galope", "fullon", "saltado"),
}

# Estilos de secuencia que necesitan sonar también en el tiempo.
POSICION_NECESARIA = {"largas": "todos", "ambient": "todos", "clasico": "todos", "psytrance": "todos", "roll": "todos",
                      "biblioteca": "todos", "psygoa": "todos", "goapsy": "todos", "acidotd3": "todos", "flauta": "todos"}

ORDEN = tuple(GENEROS)
PARTES = ("pads", "dialogo", "secuencia", "bajo", "fx")


def aplicar(cfg, genero, parte=None, indice=None):
    """Copia de `cfg` con el perfil del género aplicado.

    parte = None: atajo de Música (escala, desplazamiento y el perfil completo de todos los motores).
    parte = "pads" o "dialogo": el perfil de ese motor (su género son sus acordes o su diálogo).
    parte = "bajo" o "secuencia" (con su índice): solo cambia el estilo; tus ajustes se quedan."""
    if genero not in GENEROS:
        raise ValueError(f"Género desconocido: {genero!r}. Opciones: {', '.join(ORDEN)}")
    if parte is not None and parte not in PARTES:
        raise ValueError(f"Motor desconocido: {parte!r}. Opciones: {', '.join(PARTES)}")
    perfil = GENEROS[genero]
    nueva = copia.config(cfg)
    if parte in (None, "pads"):
        nueva["pads"].update(perfil["pads"], genero=genero)
    if parte in (None, "dialogo"):
        nueva["dialogo"].update(perfil["dialogo"], genero=genero)
        for voz in ("llamada", "respuesta"):
            nueva[voz].update(perfil[voz])
    if parte is None and "bajo" in nueva:
        nueva["bajo"].update(BAJO[genero], genero=genero)
    if parte == "bajo" and "bajo" in nueva:
        # El género de la tarjeta solo cambia el estilo: tus ajustes (swing, largo,
        # movimiento…) se quedan como los dejaste.
        nueva["bajo"].update(estilo=BAJO[genero]["estilo"], genero=genero)
    if parte in (None, "fx") and "fx" in nueva:
        nueva["fx"]["genero"] = genero  # cambia qué gestos aparecen y cuántos
    if parte == "secuencia":
        secuencias = nueva.get("secuencia") or []
        if not isinstance(indice, int) or not 0 <= indice < len(secuencias):
            raise ValueError("Secuencia desconocida")
        s = secuencias[indice]
        s.update(estilo=SECUENCIAS[genero]["estilo"], genero=genero)
        if s["estilo"] in POSICION_NECESARIA:  # sin esto, sus notas en el tiempo no sonarían
            s["posicion"] = POSICION_NECESARIA[s["estilo"]]
    if parte is None:
        nueva["musica"].update(perfil["musica"], genero=genero)
        # Lo del género que vive en la forma (Zenon: un cambio a la vez y espacio para el
        # bombo; UK psy: rotación cada 4 compases); los otros géneros lo apagan.
        nueva["forma"].update({"un_cambio": False, "espacio_bombo": 0.0, "rotacion": False, **perfil.get("forma", {})})
        for s in nueva.get("secuencia") or []:
            s.update(SECUENCIAS[genero], genero=genero)
    return nueva


def clips_fabrica(motor):
    """Clips de fábrica de un motor, uno por género, sacados de los perfiles de arriba.
    Sin variante: al tocarlos, el motor sigue con su seed. motor: secuencia, bajo, pads o dialogo."""
    clips = []
    for g in ORDEN:
        if motor == "secuencia":
            valores = dict(SECUENCIAS[g], genero=g)
            if valores["estilo"] in POSICION_NECESARIA:
                valores["posicion"] = POSICION_NECESARIA[valores["estilo"]]
        elif motor == "bajo":
            valores = dict(BAJO[g], genero=g)
        elif motor == "pads":
            valores = dict(GENEROS[g]["pads"], genero=g)
        elif motor == "dialogo":
            valores = dict(GENEROS[g]["dialogo"], genero=g)
            for voz in ("llamada", "respuesta"):
                valores.update({f"{voz}_{k}": v for k, v in GENEROS[g][voz].items()})
        else:
            raise ValueError(f"Motor sin clips de fábrica: {motor!r}")
        clips.append(dict(valores, nombre=GENEROS[g]["nombre"], con_variante=False, fabrica=g))
    return clips


def clip_fabrica(motor, genero):
    for c in clips_fabrica(motor):
        if c["fabrica"] == genero:
            return {k: v for k, v in c.items() if k != "fabrica"}
    raise ValueError(f"Clip de fábrica desconocido: {genero!r}")
