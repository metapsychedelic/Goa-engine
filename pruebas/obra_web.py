"""«Una pantalla» por HTTP, con el reloj andando.

  python3 -m pruebas.obra_web
"""

import json
import logging
import shutil
import socket
import sys
import tempfile
import threading
import urllib.error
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
    errores, fallas = [], []

    class Anota(logging.Handler):
        def emit(self, r):
            if r.levelno >= logging.ERROR:
                errores.append(r.getMessage())

    logging.getLogger("goa").addHandler(Anota())

    def pide(ruta_, datos=None):
        req = urllib.request.Request(f"http://127.0.0.1:{puerto}{ruta_}", data=None if datos is None else json.dumps(datos).encode(), headers={"Content-Type": "application/json"})
        try:
            return json.load(urllib.request.urlopen(req, timeout=60))
        except urllib.error.HTTPError as e:
            return {"ok": False, "error": e.read().decode()}

    def revisa(nombre, ok, detalle=""):
        print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:600]}"))
        if not ok:
            fallas.append(nombre)

    d = pide("/api/obra")
    revisa("un tema de antes todavía no tiene idea", d.get("obra") is None and "rev" in d, d)
    r = pide("/api/obra/crear", {"de": "nuevo", "tema": {"nombre": "Prueba", "bpm": 142, "tonica": "F#", "escala": "frigio"}})
    revisa("empezar un tema", r.get("ok"), r)
    d = pide("/api/obra")
    o = d["obra"]
    revisa("con su forma y sin escenas de más", len(o["escenas"]) == 7 and d["tema"]["tonica"] == "F#" and not d["ajena"], d)
    revisa("la batería es una sola fila", d["filas"][0]["id"] == "bat" and len(d["filas"][0]["pistas"]) == 2, d["filas"])
    e = o["escenas"][1]["id"]
    o["secs"] = {"s": {"r": {"seed": "A1", "estilo": "arpegio3", "dens": 100, "comp": 8, "control": {}}}, "p": {"r": {"seed": "P"}}}
    o["escenas"][1]["q"] = {"sec0": "s", "pads": "p"}
    r = pide("/api/obra", {"obra": o, "rev": d["rev"], "foco": [e, "sec0"]})
    s = r.get("suena") or {}
    revisa("guardar genera y devuelve lo que suena", r.get("ok") and s[f"{e}|sec0"]["n"] and s[f"{e}|pads"]["n"], r)
    revisa("y las notas del editor con su mapa", len(r["foco"]["notas"]) > 60 and len(r["foco"]["mapa"]["i"]) == 32, r.get("foco"))
    vistos = {k: v["h"] for k, v in s.items()}
    o["secs"]["s"]["r"]["seed"] = "B2"
    r2 = pide("/api/obra", {"obra": o, "rev": r["rev"], "vistos": vistos})
    revisa("al cambiar una seed solo viaja eso", list(r2["suena"]) == [f"{e}|sec0"], list(r2.get("suena", r2)))
    revisa("una copia vieja no pisa", pide("/api/obra", {"obra": o, "rev": r["rev"]}).get("recargar") is True)
    r3 = pide("/api/obra", {"obra": o, "rev": r2["rev"], "tema": {"bpm": 150}, "pistas": {"sec0": {"mute": True}}, "vistos": {}})
    revisa("callar una pista: se ve igual y no suena", r3["suena"][f"{e}|sec0"]["n"] and pide("/api/obra")["pistas"][0]["mute"] is True and pide("/api/obra")["tema"]["bpm"] == 150, r3)
    revisa("otra escala: lo compuesto pasa a la nueva", pide("/api/obra", {"obra": o, "rev": r3["rev"], "tema": {"escala": "menor", "tonica": "A"}})["casa"] == {"tonica": "A", "escala": "menor"})
    j = pide("/api/obra/ir", {"loop": [16, 24], "sonar": True})
    revisa("loop y Modo Estudio", j.get("activo") is True and pide("/api/obra")["loop"] == {"activo": True, "desde": 16, "hasta": 24}, j)
    motor.start()
    for _ in range(300):
        motor.reloj()
    est = pide("/api/estudio/estado")
    revisa("toca dentro del loop", est["corriendo"] and 16 <= est["compas"] < 24, est)
    pide("/api/obra/ir", {"loop": None, "saltar": 40})
    motor.reloj()
    est = pide("/api/estudio/estado")
    revisa("salta a otra escena sin perder el pulso", 40 <= est["compas"] < 41, est)
    p = pide("/api/obra/probar", {"fila": "sec0", "r": o["secs"]["s"]["r"], "compases": 4, "seeds": ["1", "2", "3"]})
    revisa("seeds en fila", len(p.get("seeds", [])) == 3 and all(x["notas"] for x in p["seeds"]) and p["seeds"][0]["notas"] != p["seeds"][1]["notas"], p)
    for modo in ("seccion", "ritmo", "todo"):
        i = pide("/api/obra/idea", {"fila": "sec0", "r": o["secs"]["s"]["r"], "modo": modo})
        revisa(f"idea: {modo}", "cambios" in i, i)
    v = pide("/api/obra/ver", {"foco": [e, "pads"]})
    revisa("mirar otra pista no guarda", v.get("ok") and v["foco"]["fila"] == "pads" and v["rev"] == pide("/api/obra")["rev"], v)
    # El Estudio de siempre ve el mismo tema, y si lo cambia allá, aquí se avisa
    a = pide("/api/estudio")["arreglo"]
    revisa("el Estudio de siempre lo abre", len(a["regiones"]) >= 2 and a["obra"]["escenas"], len(a["regiones"]))
    revisa("abrirlo y guardarlo allá no lo cambia", pide("/api/estudio", {"arreglo": a}).get("ok") and pide("/api/obra")["ajena"] is False)
    a = pide("/api/estudio")["arreglo"]
    a["regiones"].pop()
    pide("/api/estudio", {"arreglo": a})
    revisa("si lo cambias allá, aquí avisa", pide("/api/obra")["ajena"] is True)
    n = len(pide("/api/estudio")["arreglo"]["regiones"])
    r = pide("/api/obra/crear", {"de": "este"})
    d = pide("/api/obra")
    revisa("traer lo de allá, con copia del de antes", r.get("ok") and r["copia"] and not d["ajena"] and sum(len(x["q"]) for x in d["obra"]["escenas"]) >= n, r)
    revisa("la copia está en Temas", any("(antes)" in str(t) for t in pide("/api/estudio/temas")["temas"]))
    ab = pide("/api/estudio/tema/guardar", {})
    revisa("guardar y abrir el tema conserva la idea", pide("/api/estudio/tema/abrir", {"archivo": ab["archivo"]}).get("ok") and len(pide("/api/obra")["obra"]["escenas"]) == 7)
    revisa("exportar para Vivo", pide("/api/estudio/exportar", {}).get("ok") is not False)
    revisa("sin errores en el registro", not errores, errores)
    print(f"\n{len(fallas)} fallas" if fallas else "\nTodo bien")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
