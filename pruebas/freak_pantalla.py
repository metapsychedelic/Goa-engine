"""La MicroFreak y las transformaciones que cruzan el cambio de escena, en «Una pantalla».

  python3 -m pruebas.freak_pantalla      (la parte del navegador necesita playwright)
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
from goa import estudio, microfreak, obra
from goa.config import cargar, salidas
from goa.motor import Motor
from goa.salida_freak import SalidaFreak
from goa.web import Contexto, crear_servidor

from .app import PuertosFalsos, RAIZ

fallas = []


def revisa(nombre, ok, detalle=""):
    print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:400]}"))
    if not ok:
        fallas.append(nombre)


def modelo(cfg):
    base = obra.con_kit(estudio.validar(estudio.nuevo(cfg)), cfg)
    o = obra.nueva(base["tema"], base["pistas"], [("A", 8, "groove", .6), ("B", 8, "drop", .8), ("C", 8, "drop", .8)])
    o = obra.validar(o, base["pistas"])
    for k, e in enumerate(o["escenas"]):
        o["secs"][f"s{k}"] = {"r": {**obra.receta_nueva("sec", "rolling"), "seed": f"S{k}", "comp": 4}}
        e["q"]["sec0"], e["on"]["sec0"] = f"s{k}", True

    def toca(cambio=lambda o, a: None):
        o2, a2 = copy.deepcopy(o), copy.deepcopy(base)
        cambio(o2, a2)
        o2 = obra.validar(o2, a2["pistas"])
        listo, hecho = obra.compilar(o2, a2, cfg)
        e = estudio.Estudio(None)
        e.cfg = cfg
        e.poner(estudio.validar(listo))
        return e
    notas = lambda e, a, z: sorted((t, *x) for t, l in e.eventos.items() if a * 96 <= t < z * 96 for x in l)   # noqa: E731
    sola = toca()

    def bloque(k, a, b, d, escena=0):
        return lambda o, _a: o["escenas"][escena]["bl"].append({"id": "x1", "k": k, "a": a, "b": b, "on": True, "d": d})

    for tipo in ("evolucion", "suave", "meta", "llamada"):
        d = {"tipo": tipo, "seed": "7"}
        antes = toca(bloque("mz", 64, 128, d))
        cruza = toca(bloque("mz", 96, 128, {**d, "mas": 32}))
        despues = toca(bloque("mz", 0, 64, {**d, "viene": True}, 1))
        entera = toca(bloque("mz", 0, 128, {**d, "mas": 96}, 1))
        revisa(f"{tipo}: antes no toca la escena que sigue", notas(antes, 8, 24) == notas(sola, 8, 24) and notas(antes, 4, 8) != notas(sola, 4, 8))
        revisa(f"{tipo}: cruza el cambio y queda en su zona", notas(cruza, 0, 6) == notas(sola, 0, 6) and notas(cruza, 6, 10) != notas(sola, 6, 10) and notas(cruza, 10, 24) == notas(sola, 10, 24))
        revisa(f"{tipo}: después no toca la de antes", notas(despues, 0, 8) == notas(sola, 0, 8) and notas(despues, 8, 12) != notas(sola, 8, 12) and notas(despues, 12, 24) == notas(sola, 12, 24))
        revisa(f"{tipo}: una escena entera que sigue en la otra cruza el cambio correcto", notas(entera, 0, 8) == notas(sola, 0, 8) and notas(entera, 22, 24) == notas(sola, 22, 24) and notas(entera, 8, 16) != notas(sola, 8, 16) and (tipo == "suave" or notas(entera, 16, 22) != notas(sola, 16, 22)))      # con una sola voz, el relevo ya pasó antes del cambio
    revisa("«mas» en una herramienta que no cruza no hace nada", notas(toca(bloque("mz", 96, 128, {"tipo": "crece", "mas": 32})), 8, 24) == notas(sola, 8, 24))

    def con(p, **k):
        def f(o, a):
            for s in ("s0", "s1", "s2"):
                o["secs"][s]["freak"] = p
            next(x for x in a["pistas"] if x["id"] == "sec0")["freak"] = True
            for g in k.get("extra", ()):
                g(o, a)
        return f
    lead, perc = microfreak.generar("lead", "A1"), microfreak.generar("perc", "A1")
    e = toca(con(lead))
    msj = [x for l in e.mensajes.values() for x in l if x[1] == "freak"]
    revisa("el sonido sale con la secuencia y no cambia sus notas", bool(msj) and [x[:2] for x in notas(e, 0, 24)] == [x[:2] for x in notas(sola, 0, 24)])
    sin = toca(lambda o, a: [o["secs"][s].__setitem__("freak", lead) for s in ("s0", "s1", "s2")] and None)
    revisa("sin marcar la pista no sale nada a la MicroFreak", not [1 for l in sin.mensajes.values() for x in l if x[1] == "freak"] and notas(sin, 0, 24) == notas(sola, 0, 24))
    e = toca(con(perc))
    pista = next(p for p in e.arreglo["pistas"] if p["id"] == "sec0")
    golpes = [x for x in notas(e, 0, 8) if x[1] == pista["salida"] and x[2] == pista["canal"] - 1]
    revisa("la percusión trae su ritmo y deja el uno al bombo", golpes and not [1 for x in golpes if x[0] % 96 == 0], golpes[:4])
    rise = {"p": microfreak.generar("rise", "B2")}
    for a, b in ((64, 128), (32, 96)):                 # aunque se guarde a medio camino, termina en el cambio
        e = toca(con(lead, extra=[bloque("mf", a, b, rise)]))
        fx = e.arreglo["freak_fx"]
        revisa(f"el rise termina en el cambio ({a}-{b})", [(x["desde"], x["hasta"]) for x in fx] == [(64, 128)], fx)
    revisa("fuera del rise todo sigue igual", [x[:4] for x in notas(e, 8, 24)] == [x[:4] for x in notas(toca(con(lead)), 8, 24)])


def adelantado():
    """El motor prepara 12 pulsos antes: el parche espera su momento, y un salto borra lo preparado."""
    salio = []

    class P:
        class ruteo:
            microfreak = "MicroFreak"
        abiertos = {"MicroFreak": "MicroFreak:1"}
        disponibles = []

        def pedir_freak(self):
            pass

        def sysex(self, clave, b):
            salio.append((time.monotonic(), bytes(b)))
            return True
    f = SalidaFreak(P(), pausa=0.0005)
    t = time.monotonic()
    f.poner([[1, 5]], falta=0.15)
    f.poner([[2, 6]], falta=0.05)
    f.poner([[3, 7]])
    time.sleep(0.3)
    cuando = {b.split(b"param ")[1].split()[0]: x - t for x, b in salio}
    revisa("cada parámetro sale en su momento", cuando[b"3"] < 0.03 and 0.045 < cuando[b"2"] < 0.09 and 0.145 < cuando[b"1"] < 0.19, cuando)
    revisa("el mensaje va entero (F0 … F7)", all(b[0] == 0xF0 and b[-1] == 0xF7 for _, b in salio))
    salio.clear()
    f.poner([[1, 9]], falta=0.08)
    f.poner([[n, 1] for n in range(100, 130)])
    time.sleep(0.25)
    revisa("al saltar, lo que quedaba preparado no sale", not [1 for _, b in salio if b"param 1 " in b])
    f.cerrar()


def entero():
    """El programa completo, con el mensajero aparte: el parche y el FX salen por el USB de la MicroFreak a su tiempo, y las
    notas de los demás siguen tan parejas como antes."""
    from .tiempos import correr, desfases, resumen

    def pone(o):
        o["secs"]["sec1"]["freak"] = microfreak.generar("lead", "A1")
        o["escenas"][0]["bl"].append({"id": "f1", "k": "mf", "a": 32, "b": 48, "on": True, "d": {"p": microfreak.generar("fx", "C3")}})
    nota = lambda b: b[0] >> 4 == 9 and b[2]   # noqa: E731
    suyo = os.environ.pop("GOA_ESTUDIO", None)      # el programa aparte guarda en su propia carpeta
    sin = correr(False, pulsos=400)
    con = correr(False, pulsos=400, cambia=pone)
    if suyo:
        os.environ["GOA_ESTUDIO"] = suyo
    pulso = lambda t: (t - con["ideal"]["0"]) / con["T"]   # noqa: E731
    sx = [(pulso(t), p) for t, p, b in con["log"] if b[0] == 0xF0]
    en = sorted(x for x, _ in sx)
    revisa("los parches salen solo por la MicroFreak", sx and {p for _, p in sx} == {"MicroFreak"}, sx[:3])
    revisa("el FX se carga justo antes de su zona, no 12 pulsos antes", len([x for x in en if 185.5 <= x < 192]) > 15 > len([x for x in en if 175 <= x < 185.5]), [round(x) for x in en if 150 < x < 300])      # antes solo hay movimiento del lead
    revisa("al terminar vuelve su sonido", bool([x for x in en if 281 <= x < 305]), [round(x) for x in en if 240 < x < 330])
    for quien in ("FM-1", "CH345", "Circuit"):
        a, b = resumen(desfases(sin, nota, quien)), resumen(desfases(con, nota, quien))
        print(f"      {quien}: 99 % de las notas dentro de {a[1]:.2f} ms sin MicroFreak y {b[1]:.2f} con ella")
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
    motor, errores = Motor(config, lambda *a: None), []
    ctx = Contexto(motor, PuertosFalsos(salidas(config)), threading.RLock(), ruta, config)
    crear_servidor(ctx, puerto)
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": os.environ["CHROME"], "args": ["--no-sandbox"]} if os.environ.get("CHROME") else {}))
        pg = b.new_page(viewport={"width": 1600, "height": 1000})
        pg.on("pageerror", lambda e: errores.append(str(e)))
        pg.on("dialog", lambda d: d.accept())
        js = pg.evaluate

        def quieto():
            pg.wait_for_timeout(200)
            pg.wait_for_function("!enVuelo && !relojG && !pendiente && (!Q() || FI().tipo === 'looper' || (F && F.escena === U.esc && F.fila === U.fila))", timeout=30000)
            pg.wait_for_timeout(80)
        guardado = lambda: json.loads(json.dumps(ctx.estudio.arreglo))   # noqa: E731
        pg.goto(f"http://127.0.0.1:{puerto}/pantalla")
        pg.click("text=Empezar un tema")
        pg.click("dialog >> text=Empezar")
        for f in ("bat", "sec0"):
            pg.click(f"#p-{f}")
            pg.click("#crea")
            quieto()
        revisa("sin marcar, no hay página MicroFreak", pg.locator("#pg-freak").count() == 0)
        pg.click("#pg-sonido")
        pg.get_by_label("Suena en la MicroFreak").first.click()
        quieto()
        revisa("marcarla queda guardado y abre su página", [p["id"] for p in guardado()["pistas"] if p.get("freak")] == ["sec0"] and pg.locator(".fk").count() == 1)
        suyo = lambda: [c.get("freak") for c in guardado()["clips"].values() if c["motor"] == "sec0"][0]   # noqa: E731
        antes = [c["notas"] for c in guardado()["clips"].values() if c["motor"] == "sec0"]
        pg.click(".fk >> text=Lead psicodélico")
        quieto()
        pg.click(".fk >> text=Otro sonido")
        quieto()
        revisa("otro sonido: seed nueva, mismas notas", suyo()["tipo"] == "psico" and suyo()["seed"] and [c["notas"] for c in guardado()["clips"].values() if c["motor"] == "sec0"] == antes, suyo())
        if os.environ.get("FOTO"):
            pg.screenshot(path=os.environ["FOTO"] + "_sonido.png")
        pg.click(".fk >> text=Mis samples")
        quieto()
        revisa("Mis samples: el sonido sale de un sample y las notas quedan", suyo()["osc"] in microfreak.DE_SAMPLES and suyo()["smp"] and [c["notas"] for c in guardado()["clips"].values() if c["motor"] == "sec0"] == antes, suyo())
        pg.get_by_label("Sample", exact=True).select_option(label="12 · Bansuri")
        quieto()
        revisa("se elige por su nombre", suyo()["smp"] == 12, suyo())
        if os.environ.get("FOTO"):
            pg.screenshot(path=os.environ["FOTO"] + "_samples.png")
        pg.locator(".fk").get_by_text("Síntesis", exact=True).click()
        quieto()
        revisa("Síntesis: vuelve a los osciladores", suyo()["osc"] not in microfreak.DE_SAMPLES and "smp" not in suyo(), suyo())
        pg.click(".fk >> text=Percusión")
        quieto()
        revisa("percusión: cambia el ritmo", [c["notas"] for c in guardado()["clips"].values() if c["motor"] == "sec0"] != antes)
        pg.click(".fk >> text=Morph evolutivo")
        quieto()
        revisa("al salir de percusión vuelve la secuencia", [c["notas"] for c in guardado()["clips"].values() if c["motor"] == "sec0"] == antes)
        pg.keyboard.press("Escape")
        pg.click("#mas-mf")
        quieto()
        fx, C = guardado()["freak_fx"], js("(inicio(S()) + S().compases) * 16")
        revisa("+ MF pone un rise que termina en el cambio", len(fx) == 1 and fx[0]["hasta"] == C and fx[0]["p"]["tipo"] == "rise", fx)
        pg.click("#abajo .fk >> text=Otro sonido")
        quieto()
        revisa("el rise busca otra seed", guardado()["freak_fx"][0]["p"]["seed"] != fx[0]["p"]["seed"])
        if os.environ.get("FOTO"):
            pg.screenshot(path=os.environ["FOTO"] + "_rise.png")
        pg.click("#mas-mz")
        quieto()
        z = lambda: [(x["desde"], x["hasta"]) for x in guardado()["mezcla"]]   # noqa: E731
        revisa("Mezcla parte antes del cambio, como siempre", len(z()) == 1 and z()[0][1] == C, z())
        pg.click("#mz-cruza")
        quieto()
        revisa("Cruza", len(z()) == 1 and z()[0][0] < C < z()[0][1], z())
        if os.environ.get("FOTO"):
            pg.screenshot(path=os.environ["FOTO"] + "_cruza.png")
        largo = z()[0]
        caja = pg.locator(".bq.sel").first.bounding_box()
        w = js("Linea.pb()")
        y = caja["y"] + caja["height"] / 2
        pg.mouse.move(caja["x"] + caja["width"] - 2, y)
        pg.mouse.down()
        pg.mouse.move(caja["x"] + caja["width"] - 2 + w * 2, y, steps=6)
        pg.mouse.up()
        quieto()
        revisa("arrastrar su borde lo alarga en la otra escena", z()[0][0] == largo[0] and z()[0][1] > largo[1], (largo, z()))
        pg.click("#mz-despues")
        quieto()
        revisa("Después", len(z()) == 1 and z()[0][0] == C, z())
        pg.click("#mz-antes")
        quieto()
        revisa("Solo antes", len(z()) == 1 and z()[0][1] == C, z())
        pg.keyboard.press("Control+z")
        quieto()
        revisa("deshacer", z()[0][0] == C, z())
        revisa("sin errores en la página", not errores, errores)
        b.close()


def main():
    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    config = cargar(ruta)
    modelo(config)
    adelantado()
    entero()
    navegador(ruta, config)
    print("TODO OK" if not fallas else f"{len(fallas)} fallas")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
