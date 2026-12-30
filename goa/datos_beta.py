"""La beta guarda lo suyo aparte: proyectos independientes de la versión estable.

El servicio siempre arranca con ~/.config/goa/config.toml. En la beta, todo (config, estudio.json,
estudio_temas, vivo_temas, proyectos…) vive en la carpeta `beta/` al lado, porque cada módulo guarda
junto a su config. La primera vez se copian las conexiones y las bibliotecas; los temas del Estudio y los
proyectos parten vacíos. Lo de la estable no se toca nunca.

Este archivo existe solo en la rama de la beta (develop/yantra-2)."""

import logging
import os
import shutil
from pathlib import Path

log = logging.getLogger("goa")
CARPETA = "beta"
# Lo que sirve igual en las dos: tus MIDIs, grooves y nombres de sonidos.
BIBLIOTECAS = ("biblioteca.json", "beats_libreria.json", "bancos_circuit.json", "kit_mc.json", "patches_circuit.json", "estructuras.json")


def _copiar(origen, destino):
    """Copia entera o nada (un corte de luz no deja un archivo a medias)."""
    tmp = destino.with_name(destino.name + ".tmp")
    shutil.copyfile(origen, tmp)
    os.replace(tmp, destino)


def separar(ruta):
    """La ruta del config de la beta (la crea la primera vez a partir del de la estable)."""
    estable = Path(ruta).resolve()
    if estable.parent.name == CARPETA:
        return str(estable)
    beta = estable.parent / CARPETA / estable.name
    if beta.exists():
        return str(beta)
    beta.parent.mkdir(parents=True, exist_ok=True)
    for nombre in BIBLIOTECAS:
        origen, destino = estable.parent / nombre, beta.parent / nombre
        if origen.is_file() and not destino.exists():
            _copiar(origen, destino)
    # El config va al final: si algo falla antes, la próxima vez se completa la copia.
    if estable.is_file():
        _copiar(estable, beta)
    log.info("Beta: proyectos aparte en %s", beta.parent)
    return str(beta)


def de_la_estable(ruta):
    """El config de la estable a partir del de la beta (para probar la versión a la que se cambia)."""
    r = Path(ruta).resolve()
    if r.parent.name == CARPETA and (r.parent.parent / r.name).is_file():
        return str(r.parent.parent / r.name)
    return str(r)
