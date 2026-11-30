"""Red de seguridad de las actualizaciones (solo biblioteca estándar: corre antes que el resto).

Antes de reiniciar con una versión nueva, la app deja una marca (`.actualizacion.json`) con
el commit en que estaba. Cada arranque del servicio suma un intento; la app la borra cuando
el teléfono confirma que la app cargó bien (/api/app_ok). Si la versión nueva no llega a eso
en INTENTOS_MAXIMOS arranques seguidos (se cae al arrancar, la app no carga), este módulo
vuelve solo a la versión de antes, deja un aviso para la app (`.rescate_aviso.json`) y sigue
arrancando con el código viejo.

Lo llama goa/__init__.py solo cuando el motor arranca como servicio (`python -m goa.main`
bajo systemd), antes de importar nada más de goa: así un error en cualquier otro archivo
de la versión nueva no lo impide.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

CARPETA = Path(__file__).resolve().parent.parent
MARCA = CARPETA / ".actualizacion.json"
AVISO = CARPETA / ".rescate_aviso.json"
INTENTOS_MAXIMOS = 3
VIGENCIA = 30 * 60        # una marca de hace más de media hora ya no cuenta (se olvidó de borrarse)


def _leer(ruta):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _escribir(ruta, datos):
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, ruta)


def marcar(commit_antes, version_antes, version_nueva):
    """Antes de reiniciar con otra versión: de dónde venimos, por si hay que volver."""
    _escribir(MARCA, {"antes": commit_antes, "version_antes": version_antes, "version_nueva": version_nueva,
                      "hora": time.time(), "intentos": 0})


def confirmar():
    """La app cargó bien con esta versión: la marca ya no hace falta."""
    try:
        MARCA.unlink()
    except FileNotFoundError:
        pass


def aviso():
    """El aviso de la última vuelta atrás automática (o None)."""
    return _leer(AVISO)


def olvidar_aviso():
    try:
        AVISO.unlink()
    except FileNotFoundError:
        pass


def _git(*args):
    return subprocess.run(["git", *args], cwd=CARPETA, capture_output=True, text=True, timeout=60)


def revisar(registro=print):
    """En cada arranque del servicio: suma un intento y, si ya van demasiados, vuelve a la
    versión de antes. Devuelve True si volvió."""
    marca = _leer(MARCA)
    if not marca:
        return False
    if time.time() - marca.get("hora", 0) > VIGENCIA:
        confirmar()
        return False
    marca["intentos"] = int(marca.get("intentos", 0)) + 1
    if marca["intentos"] <= INTENTOS_MAXIMOS:
        _escribir(MARCA, marca)
        return False
    antes = marca.get("antes")
    if not antes:
        confirmar()
        return False
    # checkout (no reset): main sigue apuntando a la nueva, y la app la ofrece de nuevo como «hay versión nueva».
    r = _git("checkout", "-q", "-f", antes)
    if r.returncode != 0:
        r = _git("reset", "-q", "--hard", antes)
    confirmar()
    texto = (f"La versión {marca.get('version_nueva', 'nueva')} no logró arrancar la app "
             f"({INTENTOS_MAXIMOS} intentos): volví sola a la {marca.get('version_antes', 'anterior')}.")
    if r.returncode != 0:
        texto = (f"La versión {marca.get('version_nueva', 'nueva')} no arrancó y no pude volver a la anterior "
                 f"({(r.stderr or r.stdout).strip()[:200]}). Abre /rescate o corre goa-update --anterior.")
    _escribir(AVISO, {"texto": texto, "hora": time.time(), "volvio": r.returncode == 0})
    registro(texto)
    return r.returncode == 0
