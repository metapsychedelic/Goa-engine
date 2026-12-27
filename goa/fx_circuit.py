"""Efectos propios de cada sinte de la Circuit Tracks: distorsión, chorus/phaser, EQ y macros.

Van en el canal del sinte (1 = Synth 1, 2 = Synth 2), por CC o NRPN. Son ajustes del patch:
cargar otro patch (o el mismo) los pisa. -1 = no se toca. Las claves son «s1_dist», «s2_macro3»…
"""

from .patches_circuit import Fijo

# (clave, nombre, CC o (banco, número) de NRPN, máximo). El tipo va antes que el nivel.
PARAMS = (
    ("dist_tipo", "Distorsión: tipo", (1, 0), 6), ("dist", "Distorsión: nivel", 91, 127),
    ("chorus_tipo", "Chorus o phaser", (1, 24), 1), ("chorus", "Chorus: nivel", 93, 127),
    ("chorus_vel", "Chorus: velocidad", (1, 25), 127), ("chorus_fb", "Chorus: feedback", (1, 27), 127),
    ("chorus_prof", "Chorus: profundidad", (1, 28), 127),
    ("eq_graves", "EQ: graves", (0, 105), 127), ("eq_medios", "EQ: medios", (0, 107), 127), ("eq_agudos", "EQ: agudos", (0, 109), 127),
    *((f"macro{k}", f"Macro {k}", 79 + k, 127) for k in range(1, 9)),
)
SINTES = (1, 2)
CLAVES = {f"s{n}_{clave}": maximo for n in SINTES for clave, _n, _d, maximo in PARAMS}


def mensajes(destino, valor):
    """[(cc, valor)] de un parámetro: un CC, o los tres de un NRPN."""
    return [(99, destino[0]), (98, destino[1]), (6, valor)] if isinstance(destino, tuple) else [(destino, Fijo(valor))]


def de_sinte(valores, n):
    """[(clave, valor, [(cc, v)])] de lo que está fijado para el Synth n."""
    out = []
    for clave, _nombre, destino, maximo in PARAMS:
        v = int((valores or {}).get(f"s{n}_{clave}", -1))
        if 0 <= v <= maximo:
            out.append((clave, v, mensajes(destino, v)))
    return out


def activo(valores):
    return any(de_sinte(valores, n) for n in SINTES)


def ccs(valores, n):
    return [m for _c, _v, lista in de_sinte(valores, n) for m in lista]
