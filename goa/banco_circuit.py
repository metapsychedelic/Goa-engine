"""Nombres de los 64 samples de batería de la Circuit, por pack.

El Estudio elige los samples por nombre: el número que manda (CC de patch select) es la posición en
el pack que tiene cargado la Circuit. Viene el pack del usuario «FROM GOA TO PSYTRANCE_yantra» (los
mismos nombres que el editor de templates, datos/nombres_banco.json) y el banco viejo medido
(goa/muestras_circuit.py). Se pueden sumar otros subiendo un nombres_banco.json desde el Estudio
(queda en bancos_circuit.json junto al config).
"""

import json
import os
from pathlib import Path

from .muestras_circuit import MUESTRAS

POR_DEFECTO = "FROM GOA TO PSYTRANCE_yantra"
FIJOS = {
    POR_DEFECTO: ["Mecha CHH 8", "Kick 2", "Mecha OHH 3", "Kick 4 click", "Kick 5 click", "Kick 6", "Kick 7 largo", "Kick 8",
                  "Mecha OHH 9", "Mecha OHH 14", "Mecha Meta 14", "Mecha Meta 12", "Mecha Meta 15", "Kick 14 boom", "Mecha Meta 13",
                  "Tom grave largo", "Clap 1", "Clap 2 largo", "Clap 3", "Clap 4", "Clap 5", "Snare 1", "Snare 2", "Snare 3",
                  "Clap 6 corto", "Snare 4 cuerpo", "Triangle", "Cowbell", "SEPT Ride", "Tambourine", "Hi Hat Wet", "Tom 1",
                  "Hat cerrado 1", "Hat cerrado 2", "Hat cerrado 3", "Hat abierto 1", "Hat medio 1", "Hat cerrado 4", "Hat cerrado 5",
                  "Hat abierto 2", "Ride-crash", "Platillo swell", "Hat cerrado 6", "Hat cerrado 7", "Perc 1", "Perc 2 corta",
                  "Kick-tom grave", "Perc 3", "Boom 1", "Sub boom largo", "Sub drop", "Swell grave", "Ruido-redoble", "Perc 4",
                  "Perc 5", "Tom 2", "Mecha3 Perc 26", "Mecha Perc FX 6", "Mecha Perc FX 8", "Mecha Perc FX 5", "FX atmos",
                  "FX reverse", "Zap", "Riser reverse"],
    "FROM GOA TO PSYT (banco viejo)": [MUESTRAS[i] for i in range(64)],
}

_RUTA = Path(os.environ.get("GOA_BANCOS") or "bancos_circuit.json")


def ubicar(carpeta):
    global _RUTA
    if not os.environ.get("GOA_BANCOS"):
        _RUTA = Path(carpeta) / "bancos_circuit.json"


def _subidos():
    try:
        d = json.loads(_RUTA.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def todos():
    res = dict(FIJOS)
    res.update(_subidos())
    return res


def nombres(pack=None):
    t = todos()
    return t.get(pack) or t[POR_DEFECTO]


def sumar(datos):
    """{pack: [64 nombres]} (el nombres_banco.json del editor). Devuelve los packs que entraron."""
    if not isinstance(datos, dict):
        raise ValueError("El archivo de nombres tiene que ser {pack: [nombres]}")
    sub = _subidos()
    nuevos = []
    for pack, lista in list(datos.items())[:20]:
        if isinstance(lista, list) and lista:
            nombre = str(pack).replace(".circuittrackspack", "")[:60]
            sub[nombre] = [str(x)[:40] for x in lista[:64]] + [f"Sample {i}" for i in range(len(lista), 64)]
            nuevos.append(nombre)
    if not nuevos:
        raise ValueError("No encontré nombres de samples")
    _RUTA.write_text(json.dumps(sub, ensure_ascii=False), encoding="utf-8")
    return nuevos
