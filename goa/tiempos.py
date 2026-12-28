"""El ajuste fino de cada salida, en ms (`tiempos.json` junto al config): + atrasa, − adelanta. Compensa lo que tarda
cada máquina en sonar desde que le llega la nota; lo aplica el mensajero (goa/mensajero.py)."""

import json
import os
from pathlib import Path

from .mensajero import AJUSTE_MAX

_ruta = None


def ubicar(carpeta):
    global _ruta
    _ruta = Path(carpeta) / "tiempos.json"


def validar(d):
    res = {}
    for k, v in list((d if isinstance(d, dict) else {}).items())[:16]:
        try:
            v = max(-AJUSTE_MAX, min(AJUSTE_MAX, round(float(v), 1)))
        except (TypeError, ValueError):
            continue
        if v:
            res[str(k)[:40]] = v
    return res


def leer():
    try:
        return validar(json.loads(_ruta.read_text(encoding="utf-8")))
    except (AttributeError, OSError, ValueError):
        return {}


def guardar(d):
    d = validar(d)
    if _ruta is not None:
        tmp = _ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(d), encoding="utf-8")
        os.replace(tmp, _ruta)
    return d
