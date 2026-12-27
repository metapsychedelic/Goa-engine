"""Delay de la Circuit Tracks: presets propios, mandados por NRPN al canal de proyecto.

NRPN 1:7 sync (0-35), 1:8 feedback, 1:9 width, 1:10 ratio izquierda/derecha (0-12),
1:11 slew. Novation publica la tabla del ratio (0 = 1:1, 2 = 3:4, 4 = 2:3) pero no qué
número de sync es cada figura: esos se buscan de oído una vez (sección «delay_sync»).
La reverb va en otros NRPN (1:18-20): no se toca.
"""

FIGURAS = (("n1_16", "1/16"), ("n1_16p", "1/16 con puntillo"), ("n1_8", "1/8"),
           ("n1_8p", "1/8 con puntillo"), ("n1_4", "1/4"))

# clave -> (nombre, figura, feedback, width, ratio)
PRESETS = {
    "galope": ("Lead galope", "n1_16p", 55, 127, 0),
    "goa": ("Clásico Goa", "n1_8p", 70, 110, 0),
    "negra": ("Negra espacial", "n1_4", 60, 100, 0),
    "cruzado": ("Cruzado 3:4", "n1_8", 65, 127, 2),
    "zenon": ("Zenon seco", "n1_16", 30, 60, 0),
    "rise": ("Cola de rise", "n1_8p", 100, 127, 4),
}


def valores_preset(clave):
    """Los ajustes de un preset con las claves de la sección «circuit» ({} si no existe)."""
    if clave not in PRESETS:
        return {}
    _, figura, feedback, width, ratio = PRESETS[clave]
    return {"delay_figura": figura, "delay_feedback": feedback, "delay_width": width, "delay_ratio": ratio}


# Ajustes finos que el Estudio pone encima del preset del tema: clave -> máximo.
FINOS = {"delay_feedback": 127, "delay_width": 127, "delay_ratio": 12, "delay_slew": 127}


# Envíos de delay de los sintes (CC del canal de proyecto).
ENVIOS = (("delay_s1", 111), ("delay_s2", 112))


def figura_valida(f):
    return f if f in dict(FIGURAS) else ""


def envios(tema):
    """[(cc, valor)] de los envíos que el tema fija (-1 = no lo toca)."""
    return [(cc, int(tema[k])) for k, cc in ENVIOS if int((tema or {}).get(k, -1)) >= 0]


def valores_tema(tema):
    """El preset del tema con sus ajustes finos encima (-1 = lo del preset)."""
    valores = valores_preset((tema or {}).get("delay", ""))
    valores.update({k: tema[k] for k in FINOS if int((tema or {}).get(k, -1)) >= 0})
    if figura_valida((tema or {}).get("delay_figura")):
        valores["delay_figura"] = tema["delay_figura"]
    return valores


def parametros(c, numeros):
    """[(número NRPN 1:x, valor)] de lo que hay que fijar; -1 o vacío = no se toca."""
    figura = c.get("delay_figura") or ""
    pares = ((7, (numeros or {}).get(figura, -1) if figura else -1), (8, c.get("delay_feedback", -1)),
             (9, c.get("delay_width", -1)), (10, c.get("delay_ratio", -1)), (11, c.get("delay_slew", -1)))
    return [(n, int(v)) for n, v in pares if int(v) >= 0]


def nrpn(numero, valor):
    """Los tres CC de un NRPN del banco 1: [(cc, valor)]."""
    return [(99, 1), (98, numero), (6, valor)]
