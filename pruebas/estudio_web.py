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
    # Dos pantallas: quien guarda desde una copia vieja no pisa lo nuevo, y puede volver a guardar con la versión al día.
    rev = r["rev"]
    otro = dict(arreglo, tema=dict(arreglo["tema"], nombre="Desde la otra"))
    revisa("una copia vieja no pisa", pide("/api/estudio", {"arreglo": otro}).get("recargar") is True)
    r = pide("/api/estudio", {"arreglo": dict(otro, rev=rev)})
    revisa("con la versión al día guarda", r.get("ok") is True and r["rev"] == rev + 1 and pide("/api/estudio")["arreglo"]["tema"]["nombre"] == "Desde la otra", r)
    # El Taller escucha su clip como está puesto en la línea (recorte y transposición)
    a = pide("/api/estudio")["arreglo"]
    a["clips"]["tl-x-s"] = {"compases": 2, "notas": [[0, 60, 90, 6], [96, 62, 90, 6]]}
    a["regiones"] = [{"id": "z", "pista": "sec0", "clip": "tl-x-s", "desde": 0, "pasos": 16, "transponer": 12, "sigue": True}]
    pide("/api/estudio", {"arreglo": a})
    pide("/api/estudio/escuchar", {"pista": "sec0", "clip": "tl-x-s", "corte": 0, "largo": 2, "compases": 2, "notas": [[0, 64, 90, 6], [96, 62, 90, 6]],
                                   "desde": 0, "pasos": 32, "solo": True, "loop": True, "limpio": True})
    suena = [(t, x[2]) for t, l in sorted(ctx.estudio.eventos.items()) for x in l]
    revisa("se escucha con el recorte y la transposición de la línea", suena == [(0, 76)], suena)
    pide("/api/estudio/escuchar", {})
    revisa("sin errores en el registro", not errores, errores)
    sys.exit(1 if fallas else 0)


if __name__ == "__main__":
    main()
