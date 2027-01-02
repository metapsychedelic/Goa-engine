"""El módulo de la FM-1 en Yantra: el parche va con la secuencia, sale solo lo que cambia y a su tiempo, y la página funciona.

  python3 -m pruebas.shrub_modulo      (la parte del navegador necesita playwright)
"""
import copy
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

os.environ.setdefault("GOA_ESTUDIO", tempfile.mkdtemp() + "/estudio.json")
from goa import estudio, obra, shrub as S, shrub_banco, shrub_modulo as M, shrub_presets as R
from goa.config import cargar, salidas
from goa.motor import Motor
from goa.salida_shrub import SalidaShrub
from goa.web import Contexto, crear_servidor

from .app import PuertosFalsos, RAIZ
from .shrub import banco, leer

shrub_banco.RUTA = Path(tempfile.mkdtemp()) / "fm1_tablas.json"
fallas = []


def revisa(nombre, ok, detalle=""):
    print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:400]}"))
    if not ok:
        fallas.append(nombre)


def parches():
    revisa("los presets pasan enteros por la pantalla y el disco", all(M.validar(json.loads(json.dumps(p)))["v"] == p["v"] and M.validar(p)["mods"] == p["mods"] for p in R.PRESETS))
    for malo in (None, 3, {}, {"tipo": "lead"}, {"tipo": "x", "v": {}}, {"tipo": "lead", "v": {"a_tabla": 9e99, "corte": float("nan"), "b_oct": "x", "filtro": "NO"}, "mods": [["x"], 3, ["LFO 1", "CUTOFF", 9, 0]]}):
        p = M.validar(malo)
        if p:
            assert all(0 <= x <= 16383 for _, x in S.pares(p))
    revisa("lo dañado no rompe nada", M.validar({"tipo": "lead", "v": {"x": 1}})["v"] == {})
    a = M.validar(S.generar("lead", "A"))
    b = M.generar("lead", "B", 50, a, ["osc"])
    osc = lambda p: {k: x for k, x in p["v"].items() if M._del_grupo(k, "osc")}   # noqa: E731
    revisa("con candado en los osciladores, otra seed los deja iguales", osc(a) == osc(b) and a["v"]["corte"] != b["v"]["corte"] and b["mods"][-1] == S.macro_filtro(b["v"]))
    m = M.mutar(a, "1", 25)
    revisa("mutar corre el sonido sin cambiar tablas, filtro ni volumen", m["v"] != a["v"] and all(m["v"][k] == a["v"][k] for k in ("a_tabla", "filtro", "vol")) and M.mutar(a, "1", 25) == m)
    pid = M.guardar(a, "Uno", True)
    M.guardar(b, "Dos")
    M.guardar(a, "Uno bis", None, pid)
    revisa("la librería guarda, reemplaza y recuerda el favorito", [(x["nombre"], x["fav"]) for x in M.libreria()["parches"]] == [("Uno bis", True), ("Dos", False)] and M.libreria()["parches"][0]["v"] == a["v"])
    for x in M.libreria()["parches"]:
        M.borrar(x["id"])
    revisa("borra", M.libreria()["parches"] == [])


class Puertos:
    def __init__(self):
        self.s = []

    def _mandar(self, salida, tipo, canal, a, b):
        self.s.append((time.monotonic(), salida, tipo, canal, a, b))


def estado(p, desde=0):
    return leer([type("M", (), {"type": x[2], "control": x[4], "value": x[5]}) for x in p.s[desde:]])


def envio():
    p, D = Puertos(), ("FM-1", 3)
    f = SalidaShrub(p, pausa=0)
    a, b = (M.lista(M.validar(x), (), 142) for x in R.PRESETS[:2])
    quieto = lambda s=.15: time.sleep(s)   # noqa: E731
    f.poner(a, *D)
    quieto()
    revisa("la primera vez va entero", estado(p) == {n: v for n, v in a if n >= 0} and {x[3] for x in p.s} == {3})
    n = len(p.s)
    f.poner(list(a), *D)
    quieto()
    revisa("el mismo parche no se repite: la vuelta del loop no pisa lo que mueves en vivo", len(p.s) == n)
    f.poner(b, *D)
    quieto()
    dif = {k for k, v in dict(map(tuple, b)).items() if dict(map(tuple, a)).get(k) != v}
    revisa("otro parche manda solo lo distinto", dif <= set(estado(p, n)) and len(estado(p, n)) < len(dif) + 12 and estado(p) == {k: v for k, v in b if k >= 0}, len(estado(p, n)))
    vol = dict(map(tuple, b))[89]
    n = len(p.s)
    revisa("el CC 7 lo toma el módulo", f.nivela(*D, 50))
    quieto()
    revisa("nivel 50: la mitad del volumen del parche", estado(p, n) == {89: round(vol / 2)}, estado(p, n))
    f.nivela(*D, 100)
    quieto()
    revisa("volver a 100 es volver al volumen del parche, no más fuerte", estado(p)[89] == vol)
    revisa("sin parche de Yantra, el CC 7 pasa como siempre", not f.nivela("FM-1", 9, 50))
    f.movio(*D, 74)
    f.poner(a, *D)
    quieto()
    revisa("después de mover el corte, el próximo parche lo vuelve a poner", estado(p)[32] == dict(map(tuple, a))[32])
    n = len(p.s)
    t = time.monotonic()
    f.poner(b, *D, falta=.15)
    quieto(.3)
    revisa("lo preparado con ventaja espera su momento", .14 < p.s[n][0] - t < .2, p.s[n][0] - t)
    n = len(p.s)
    f.poner(a, *D, falta=.1)
    f.poner(b, *D)
    quieto(.25)
    revisa("al saltar, lo que quedaba preparado no sale", len(p.s) == n)
    f.programa(*D)
    quieto(.5)
    revisa("si cambia el preset de la máquina, el parche vuelve entero", estado(p, n) == {k: v for k, v in b if k >= 0})
    n = len(p.s)
    f.base = 128
    f.poner(b, *D, forzar=True)
    quieto(.5)
    revisa("«Mandar entero» elige antes el preset de base", p.s[n][2] == "program_change" and p.s[n][4] == 127 and estado(p, n + 1) == {k: v for k, v in b if k >= 0})
    f.poner([], *D)
    quieto()
    n = len(p.s)
    f.programa(*D)
    quieto(.4)
    revisa("una escena sin parche suelta la máquina", len(p.s) == n)
    f.cerrar()


def tema(cfg):
    base = obra.con_kit(estudio.validar(estudio.nuevo(cfg)), cfg)
    o = obra.validar(obra.nueva(base["tema"], base["pistas"], [("A", 4, "groove", .6), ("B", 4, "drop", .8), ("C", 4, "drop", .8)]), base["pistas"])
    for k, e in enumerate(o["escenas"]):
        o["secs"][f"s{k}"] = {"r": {**obra.receta_nueva("sec", "rolling"), "seed": f"S{k}", "comp": 4}}
        e["q"]["sec0"], e["on"]["sec0"] = f"s{k}", True

    def toca(cambio=lambda o, a: None):
        o2, a2 = copy.deepcopy(o), copy.deepcopy(base)
        next(x for x in a2["pistas"] if x["id"] == "sec0").update(salida="FM-1", canal=4)
        cambio(o2, a2)
        listo, _ = obra.compilar(obra.validar(o2, a2["pistas"]), a2, cfg)
        e = estudio.Estudio(None)
        e.cfg = cfg
        e.poner(estudio.validar(listo))
        return e
    suyos = lambda e: [(t, x) for t, l in sorted(e.mensajes.items()) for x in l if x[1] == "shrub"]   # noqa: E731
    otros = lambda e: {t: [x for x in l if x[1] != "shrub"] for t, l in e.mensajes.items() if any(x[1] != "shrub" for x in l)}   # noqa: E731
    sola = toca()
    revisa("sin parches no sale nada nuevo", not suyos(sola))
    a, b = R.PRESETS[0], R.PRESETS[20]

    def pone(*ps, **pista):
        def f(o, ar):
            for k, p in enumerate(ps):
                if p:
                    o["secs"][f"s{k}"]["shrub"] = p
            next(x for x in ar["pistas"] if x["id"] == "sec0").update(pista)
        return f
    e = toca(pone(a, b, b))
    ms = suyos(e)
    revisa("cada escena pone su parche, un poco antes, y el mismo no se repite", len(ms) == 2 and ms[0][0] == 0 and 4 * 96 - 24 <= ms[1][0] < 4 * 96 and ms[0][1][:3] == ("FM-1", "shrub", 3), [x[0] for x in ms])
    revisa("las notas y todo lo demás quedan iguales", e.eventos == sola.eventos and otros(e) == otros(sola))
    revisa("partir a la mitad pone el que corresponde", M.estado_en(e.mensajes, 6 * 96) == {("FM-1", 3): ms[1][1][3]})
    suelta = suyos(toca(pone(a, None, b)))
    revisa("una escena sin parche suelta la máquina en el cambio", [(t, bool(x[3])) for t, x in suelta][:2] == [(0, True), (4 * 96, False)] and len(suelta) == 3, [(t, len(x[3])) for t, x in suelta])
    din = suyos(toca(pone(a, b, b, salida="CH345", fm1=True)))
    revisa("por el dongle parte con más ventaja", din[1][0] < ms[1][0] and din[1][1][0] == "CH345", (din[1][0], ms[1][0]))
    revisa("por el dongle sin marcar la pista, nada", not suyos(toca(pone(a, b, b, salida="CH345"))))
    revisa("callada no manda", not suyos(toca(pone(a, b, b, mute=True))))


def entero():
    """El programa completo con el mensajero aparte: los parches salen por la FM-1 y las notas siguen parejas."""
    from .tiempos import correr, desfases, resumen

    def pone(o):
        for k, s in enumerate(o["secs"].values()):
            s["shrub"] = R.PRESETS[k % len(R.PRESETS)]
    nota = lambda b: b[0] >> 4 == 9 and b[2]   # noqa: E731
    suyo = os.environ.pop("GOA_ESTUDIO", None)
    sin, con = correr(False, pulsos=400), correr(False, pulsos=400, cambia=pone)
    if suyo:
        os.environ["GOA_ESTUDIO"] = suyo
    nr = [(t, p) for t, p, b in con["log"] if b[0] >> 4 == 0xB and b[1] == 99]
    revisa("los parches salen por la FM-1", len(nr) > 200 and all("FM-1" in p for _, p in nr), (len(nr), {p for _, p in nr}))
    for quien in ("FM-1", "CH345", "Circuit"):
        a, b = resumen(desfases(sin, nota, quien)), resumen(desfases(con, nota, quien))
        print(f"      {quien}: 99 % de las notas dentro de {a[1]:.2f} ms sin parches y {b[1]:.2f} con ellos")
        revisa(f"{quien} sigue pareja", b[1] < max(1.5, a[1] * 2), (a, b))
    revisa("sin errores en el programa", not con["errores"], con["errores"])


def navegador(ruta, config):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Falta playwright: se salta")
        return
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    salio, errores = [], []
    motor = Motor(config, lambda *a: salio.append(a))
    ctx = Contexto(motor, PuertosFalsos(salidas(config)), threading.RLock(), ruta, config)
    crear_servidor(ctx, puerto)
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": os.environ["CHROME"], "args": ["--no-sandbox"]} if os.environ.get("CHROME") else {}))
        pg = b.new_page(viewport={"width": 1600, "height": 1000})
        pg.on("pageerror", lambda e: errores.append(str(e)))
        pg.on("dialog", lambda d: d.accept())

        def quieto():
            pg.wait_for_timeout(200)
            pg.wait_for_function("!enVuelo && !relojG && !pendiente && (!Q() || FI().tipo === 'looper' || (F && F.escena === U.esc && F.fila === U.fila))", timeout=30000)
            pg.wait_for_timeout(80)
        guardado = lambda: json.loads(json.dumps(ctx.estudio.arreglo))   # noqa: E731
        suyo = lambda: [c.get("shrub") for c in guardado()["clips"].values() if c["motor"] == "sec0"][0]   # noqa: E731
        notas = lambda: [c["notas"] for c in guardado()["clips"].values() if c["motor"] == "sec0"]   # noqa: E731
        foto = lambda n: os.environ.get("FOTO") and pg.screenshot(path=f"{os.environ['FOTO']}_{n}.png")   # noqa: E731
        pg.goto(f"http://127.0.0.1:{puerto}/pantalla")
        pg.click("text=Empezar un tema")
        pg.click("dialog >> text=Empezar")
        pg.click("#p-sec0")
        pg.click("#crea")
        quieto()
        pg.click("#pg-sonido")
        if pg.locator("#pg-fm1").count() == 0:
            pg.get_by_label("Suena en la FM-1").first.click()
            quieto()
        pg.click("#pg-fm1")
        antes = notas()
        pg.click(".fm >> text=Morph evolutivo" if pg.locator(".fm >> text=Morph evolutivo").count() else ".fm >> text=Morph")
        quieto()
        revisa("elegir un tipo pone su primer preset, con las mismas notas", suyo()["nombre"] == M.opciones()["fabrica"][[x["tipo"] for x in M.opciones()["fabrica"]].index("morph")]["nombre"] and notas() == antes, suyo())
        pg.wait_for_timeout(150)
        revisa("y lo manda a la máquina al tiro", any(x[1] == "shrub" and len(x[3]) > 200 for x in salio))
        primero = suyo()["nombre"]
        pg.get_by_label("Preset siguiente").click()
        quieto()
        segundo = suyo()["nombre"]
        pg.get_by_label("Preset anterior").click()
        quieto()
        revisa("‹ y › recorren la librería", segundo != primero == suyo()["nombre"])
        pg.get_by_label("Preset", exact=True).select_option(label="Coro de vocales")
        quieto()
        revisa("se elige por su nombre", suyo()["nombre"] == "Coro de vocales")
        foto("presets")
        pg.click(".fm >> text=Otro sonido")
        quieto()
        azar = suyo()
        revisa("otro sonido: seed nueva, sin nombre, mismas notas", azar["seed"] and not azar["nombre"] and azar["tipo"] == "morph" and notas() == antes)
        pg.get_by_label("Volver al anterior").click()
        quieto()
        revisa("↶ vuelve", suyo()["nombre"] == "Coro de vocales")
        pg.get_by_label("Abrir filtro (Macro 1)").fill("127")
        pg.wait_for_timeout(200)
        revisa("la macro abre en vivo por CC 16", any(x[1] == "control_change" and x[3:5] == (16, 127) for x in salio), salio[-3:])
        pg.get_by_label("Corte", exact=True).fill("20")
        pg.get_by_label("Corte", exact=True).dispatch_event("change")
        quieto()
        revisa("mover el corte queda guardado", suyo()["v"]["corte"] == .2, suyo()["v"]["corte"])
        pg.get_by_label("Nombre del parche").fill("Mi coro")
        pg.click(".fm >> text=Guardar")
        quieto()
        revisa("guardar en la librería", [x["nombre"] for x in M.libreria()["parches"]] == ["Mi coro"] and suyo()["nombre"] == "Mi coro")
        salio.clear()
        pg.click(".fm >> text=▶ Tocar")
        pg.wait_for_timeout(1500)
        revisa("Tocar suena con el tema detenido", any(x[1] == "note_on" for x in salio))
        pg.set_input_files(".fm input[type=file]", str(banco(Path(tempfile.mkdtemp()))))
        pg.wait_for_selector("text=Con 3 tablas tuyas")
        revisa("cargar el banco: aparecen sus tablas", "DOS (tuya)" in pg.get_by_label("Tabla A", exact=True).text_content())
        foto("tablas")
        pg.set_viewport_size({"width": 400, "height": 800})
        pg.wait_for_timeout(200)
        revisa("en el celular no se sale de ancho", pg.evaluate("document.querySelector('.fm') ? document.querySelector('.fm').scrollWidth <= document.querySelector('.fm').clientWidth + 1 : true"))
        foto("celular")
        pg.set_viewport_size({"width": 1600, "height": 1000})
        pg.click("text=Quitar el sonido")
        quieto()
        revisa("quitar el sonido", suyo() is None and notas() == antes)
        revisa("sin errores en la página", not errores, errores)
        b.close()


def main():
    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    config = cargar(ruta)
    parches()
    envio()
    tema(config)
    entero()
    navegador(ruta, config)
    print("TODO OK" if not fallas else f"{len(fallas)} fallas")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
