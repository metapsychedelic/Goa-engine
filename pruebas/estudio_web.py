"""Escuchar notas y guardar en el Estudio por HTTP, con el reloj ya andando (como en la Pi).

  python3 -m pruebas.estudio_web
"""

import json
import logging
import shutil
import socket
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

from goa.config import cargar, salidas
from goa.motor import Motor
from goa.web import Contexto, crear_servidor

from .app import PuertosFalsos, RAIZ


def main():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    config = cargar(ruta)
    motor = Motor(config, lambda *a: None)
    ctx = Contexto(motor, PuertosFalsos(salidas(config)), threading.RLock(), ruta, config)
    crear_servidor(ctx, puerto)
    errores = []

    class Anota(logging.Handler):
        def emit(self, r):
            if r.levelno >= logging.ERROR:
                errores.append(r.getMessage())

    logging.getLogger("goa").addHandler(Anota())
    ctx.estudio.start()
    for _ in range(48):     # tras los primeros pulsos quedan puestas las banderas del reproductor
        ctx.estudio.tick(lambda *a: None)

    def pide(ruta_, datos=None):
        cuerpo = None if datos is None else json.dumps(datos).encode()
        req = urllib.request.Request(f"http://127.0.0.1:{puerto}{ruta_}", data=cuerpo, headers={"Content-Type": "application/json"})
        try:
            return json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as e:
            return {"ok": False, "error": e.read().decode()}

    fallas = []

    def revisa(nombre, ok, detalle=""):
        print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {detalle}"))
        if not ok:
            fallas.append(nombre)

    nota = {"pista": "sec0", "compases": 1, "notas": [[0, 60, 90, 6]]}
    for nombre, datos in (("escuchar notas", nota), ("escuchar solo la escena", dict(nota, solo=True, loop=True)), ("dejar de escuchar", {})):
        r = pide("/api/estudio/escuchar", datos)
        revisa(nombre, r.get("ok") is True, r)
    r = pide("/api/estudio")
    arreglo = r.get("arreglo", r)
    r = pide("/api/estudio", {"arreglo": arreglo})
    revisa("guardar el tema", r.get("ok") is True, r)
    revisa("sin errores en el registro", not errores, errores)
    sys.exit(1 if fallas else 0)


if __name__ == "__main__":
    main()
