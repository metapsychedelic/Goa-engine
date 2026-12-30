"""El kit de la MC-101: qué pad toca cada sonido de Yantra, cómo se llama y qué papel lleva en el beat.

Yantra escribe los golpes con un número fijo por sonido (36 bombo, 56 shaker…). Aquí se dice a qué nota de la MC-101
sale cada uno, y se cambia recién al enviar: los temas, los volúmenes y los fills siguen valiendo tal cual.
Es de la máquina y no del tema: vale para todos. Vive en `kit_mc.json`, junto al config. Vacío = todo como siempre.
"""

import json
import os
from pathlib import Path

PAPELES = ("hat", "shaker", "capa", "ride", "perc", "perc2", "tom", "pandereta", "fx", "crash")
_RUTA = Path(os.environ.get("GOA_KIT_MC") or "kit_mc.json")
_kit = None


def ubicar(carpeta):
    global _RUTA, _kit
    if not os.environ.get("GOA_KIT_MC"):
        _RUTA = Path(carpeta) / "kit_mc.json"
    _kit = None


def limpiar(x):
    x = x if isinstance(x, dict) else {}
    res = {"pads": {}, "nombres": {}, "papeles": {}}
    for clave in res:
        for k, v in (x.get(clave) if isinstance(x.get(clave), dict) else {}).items():
            try:
                k = int(k)
                if not 0 <= k <= 127:
                    continue
                if clave == "pads":
                    v = int(v)
                    if 0 <= v <= 127 and v != k:
                        res["pads"][str(k)] = v
                elif clave == "nombres":
                    v = str(v or "").strip()[:24]
                    if v:
                        res["nombres"][str(k)] = v
                elif v in PAPELES and k not in (36, 38):      # el bombo y la caja siguen siendo eso
                    res["papeles"][str(k)] = v
            except (TypeError, ValueError):
                continue
    return res


def leer():
    global _kit
    if _kit is None:
        try:
            _kit = limpiar(json.loads(_RUTA.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            _kit = limpiar(None)
    return _kit


def guardar(x):
    global _kit
    nuevo = limpiar(x)
    tmp = _RUTA.with_suffix(".tmp")
    tmp.write_text(json.dumps(nuevo, ensure_ascii=False), encoding="utf-8")
    tmp.replace(_RUTA)
    _kit = nuevo
    return nuevo


def pad(nota):
    return leer()["pads"].get(str(nota), nota)
