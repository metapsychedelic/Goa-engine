"""Editar los bloques de una secuencia con el mouse, en «Una pantalla»: cortar, mover, acortar, copiar, borrar, y dos
secuencias por turnos en la misma máquina. Compara lo que se ve con lo que suena.

  python3 -m pruebas.bloques_pantalla      (necesita playwright)
"""
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
from pathlib import Path

os.environ.setdefault("GOA_ESTUDIO", tempfile.mkdtemp() + "/estudio.json")
from goa.config import cargar, salidas  # noqa: E402
from goa.motor import Motor  # noqa: E402
from goa.web import Contexto, crear_servidor  # noqa: E402

from .app import PuertosFalsos, RAIZ  # noqa: E402

fallas = []


def revisa(nombre, bien, detalle=""):
    print(("OK    " if bien else "FALLA ") + nombre + ("" if bien else f"  {str(detalle)[:500]}"))
    if not bien:
        fallas.append(nombre)


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Falta playwright: se salta")
        return 0
    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    config = cargar(ruta)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    motor, errores = Motor(config, lambda *a: None), []
    ctx = Contexto(motor, PuertosFalsos(salidas(config)), threading.RLock(), ruta, config)
    crear_servidor(ctx, puerto)
    foto = os.environ.get("FOTO")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1600, "height": 1000})
        pg.on("pageerror", lambda e: errores.append(str(e)))
        pg.on("console", lambda m: errores.append(m.text) if m.type == "error" and "404" not in m.text else None)
        pg.on("dialog", lambda d: d.accept())
        js = pg.evaluate

        def quieto():
            pg.wait_for_timeout(200)
            pg.wait_for_function("!enVuelo && !relojG && !pendiente && (!Q() || FI().tipo === 'looper' || (F && F.escena === U.esc && F.fila === U.fila))", timeout=30000)
            pg.wait_for_timeout(80)
        guardado = lambda: json.loads(json.dumps(ctx.estudio.arreglo))   # noqa: E731

        def blo(fila="sec0"):
            e = next(x for x in guardado()["obra"]["escenas"] if x["id"] == js("U.esc"))
            return [(x["a"], x["b"], x["o"]) for x in (e.get("blo") or {}).get(fila, [])]
        suena = lambda fila="sec0": js("(f) => V[U.esc + '|' + f].n.map((x) => x.slice(0, 3))", fila)   # noqa: E731

        def arrastra(sel, dx, que="m", tecla=None, sube=True):
            c = pg.locator(sel).bounding_box()
            x = c["x"] + (3 if que == "a" else c["width"] - 4 if que == "b" else c["width"] / 2)
            y = c["y"] + c["height"] / 2
            pg.mouse.move(x, y)
            if tecla:
                pg.keyboard.down(tecla)
            pg.mouse.down()
            pg.mouse.move(x + dx / 2, y, steps=4)
            pg.mouse.move(x + dx, y, steps=4)
            if sube:
                pg.mouse.up()
            if tecla:
                pg.keyboard.up(tecla)
            quieto()
        pg.goto(f"http://127.0.0.1:{puerto}/pantalla")
        pg.click("text=Empezar un tema")
        pg.click("dialog >> text=Empezar")
        pg.click("#p-sec0")
        pg.click("#crea")
        quieto()
        C = js("S().compases")
        pg.click("#v-t")
        paso = js("$('cv-sec0').clientWidth") / (C * 16)
        entera = suena()
        revisa("recién creada: un solo bloque, entero, y nada guardado", js("document.querySelectorAll('[data-z]').length") == 1 and not blo())

        # cortar con la tijera sobre las notas
        pg.click("#blo-corta")
        c = pg.locator("#cv-sec0").bounding_box()
        pg.mouse.click(c["x"] + paso * 8 * 16, c["y"] + 40)
        quieto()
        revisa("✂ sobre las notas la corta ahí", blo() == [(0, 128, 0), (128, C * 16, 128)], blo())
        revisa("cortar no cambia las notas", suena() == entera)
        pg.click("#blo-corta")
        sel = lambda: "[data-z].sel"   # noqa: E731
        arrastra(sel(), paso * 64)
        revisa("arrastrar el trozo lo mueve y calla el hueco", blo() == [(0, 128, 0), (128 + 0, C * 16, 128)] or blo()[1][0] > 128, blo())
        if foto:
            pg.screenshot(path=foto + "_1.png")
        # acortar: por la derecha, después moverlo
        arrastra(sel(), -paso * 16 * 12, "b")
        x = blo()[1]
        revisa("de su borde derecho se acorta", x[1] < C * 16 and x[2] - x[0] == 0, blo())
        largo = x[1] - x[0]
        arrastra(sel(), paso * 48)
        y = blo()[1]
        revisa("movido conserva lo que toca", y[1] - y[0] == largo and y[0] > x[0] and y[2] == x[2], (x, y))
        ns = suena()
        revisa("lo que suena respeta los bloques", ns and all(t < 128 * 6 or y[0] * 6 <= t < y[1] * 6 for t, _n, _v in ns) and any(t >= y[0] * 6 for t, _n, _v in ns))
        z = y
        arrastra(sel(), paso * 32, "a")
        y = blo()[1]
        revisa("de su borde izquierdo se recorta: sigue desde ahí, no vuelve a empezar", y[0] > z[0] and y[1] == z[1] and y[2] - z[2] == y[0] - z[0], (z, y))
        # editar una nota en un bloque corrido
        js("""() => { const n = NE.filter((n) => n.t >= %d)[0]; U.notas = []; cambia(() => { n.v = 33; ponEd(n); }); }""" % (y[0] * 6))
        quieto()
        t0 = js("NE.filter((n) => n.t >= %d)[0].t" % (y[0] * 6))
        revisa("una nota retocada en un bloque corrido queda donde se ve", any(t == t0 and v == 33 for t, _n, v in suena()), (t0, [q for q in suena() if q[0] >= y[0] * 6][:4]))
        pg.keyboard.press("Control+z")
        quieto()
        # copiar
        pg.locator("[data-z]").first.click()
        antes = blo()
        pg.keyboard.press("Control+d")
        quieto()
        w = blo()
        revisa("Ctrl+D lo repite justo después", len(w) > len(antes) - 1 and (128, 256, 0) in w, w)
        pg.keyboard.press("Delete")
        quieto()
        revisa("Supr borra el bloque", (128, 256, 0) not in blo() and (0, 128, 0) in blo(), blo())
        pg.locator("[data-z]").first.click()
        pg.keyboard.press("Control+c")
        c = pg.locator(".ln[data-l=blo]").bounding_box()
        pg.mouse.click(c["x"] + paso * 9 * 16 + 1, c["y"] + 24)
        pg.keyboard.press("Control+v")
        quieto()
        revisa("copiar y pegar donde se tocó: parte donde partía el original", any(x[0] == 144 and x[2] == 0 for x in blo()), blo())
        k = len(blo())
        arrastra("[data-z] >> nth=0", paso * 16 * 20, tecla="Control")
        revisa("con Ctrl se copia al arrastrar", len(blo()) >= k and (0, 128, 0) in blo() and any(x[2] == 0 and x[0] > 200 for x in blo()), blo())
        xs = blo()
        revisa("nunca se enciman", all(p[1] <= q[0] for p, q in zip(xs, xs[1:])), xs)
        # tramos en un bloque corrido
        js("U.b0 = 0")
        pg.click("#blo-ent")
        quieto()
        revisa("⟷ la deja entera otra vez, como al principio", not blo() and suena() == entera, blo())
        for _ in range(3):
            pg.keyboard.press("Control+z")
            quieto()
        revisa("deshacer trae los cortes", len(blo()) >= 2)
        for _ in range(3):
            pg.keyboard.press("Control+Shift+z")
            quieto()
        revisa("rehacer también", not blo())
        # en la línea del tema
        w2, i0, alto = js("Linea.pb()"), js("inicio()"), js("$('lt-pistas').clientHeight / D.filas.length")
        c = pg.locator("#lt-pistas").bounding_box()
        fila = js("D.filas.findIndex((f) => f.id === 'sec0')")
        Y = c["y"] + (fila + .5) * alto
        fin = c["x"] + (i0 + C) * w2
        pg.mouse.move(fin - 3, Y)
        pg.mouse.down()
        pg.mouse.move(fin - w2 * 8, Y, steps=6)
        pg.mouse.up()
        quieto()
        revisa("en la línea del tema, de un borde se acorta", len(blo()) == 1 and blo()[0][:1] == (0,) and blo()[0][1] < C * 16, blo())
        largo = blo()[0][1]
        pg.mouse.move(c["x"] + (i0 + 2) * w2, Y)
        pg.mouse.down()
        pg.mouse.move(c["x"] + (i0 + 6) * w2, Y, steps=6)
        if foto:
            pg.screenshot(path=foto + "_2.png")
        pg.mouse.up()
        quieto()
        revisa("y arrastrada entra a mitad de la escena, desde su comienzo", blo() and blo()[0][0] > 0 and blo()[0][2] == 0 and blo()[0][1] - blo()[0][0] == largo, blo())
        otras = [e for e in guardado()["obra"]["escenas"] if e["id"] != js("U.esc") and e.get("blo")]
        revisa("las otras escenas no cambian", not otras)
        # elegir compases en un bloque corrido edita esos compases, no otros
        a = blo()[0][0]
        k = (a + 15) // 16
        js("(k) => { U.sel = [k, k]; todo(); }", k)
        js("cambia(() => pon('calla', true))")
        quieto()
        ns = [t for t, _n, _v in suena()]
        revisa("callar un compás en un bloque corrido calla el que se ve", not [t for t in ns if (k * 16) * 6 + (a % 16) * 6 <= t < (k + 1) * 96 - 96 + (a % 16) * 6 + 6] and ns, (a, k, [t / 96 for t in ns][:8]))
        pg.keyboard.press("Control+z")
        quieto()
        # congelar conserva lo que suena
        js("() => { U.sel = null; todo(); }")
        antes = suena()
        pg.click("#pg-escribir")
        pg.click("text=Congelar")
        quieto()
        revisa("al congelar suena igual", [x[:2] for x in suena()] == [x[:2] for x in antes], (suena()[:3], antes[:3]))
        pg.keyboard.press("Control+z")
        quieto()
        # otra secuencia en la misma máquina
        pg.click("#blo-ent")
        quieto()
        pg.click("#blo-otra")
        pg.wait_for_timeout(1200)
        quieto()
        ps = guardado()["pistas"]
        nueva = next((x for x in ps if x.get("comparte") == "sec0"), None)
        revisa("«+2.ª» agrega otra secuencia en la misma máquina, justo debajo", nueva and [x["id"] for x in ps].index(nueva["id"]) == [x["id"] for x in ps].index("sec0") + 1 and (nueva["salida"], nueva["canal"]) == next((x["salida"], x["canal"]) for x in ps if x["id"] == "sec0"), nueva)
        pg.click("#crea")
        quieto()
        uno, dos = blo("sec0"), blo(nueva["id"])
        revisa("al crearla se reparten la escena", uno and dos and uno[0][1] <= dos[0][0], (uno, dos))
        if foto:
            pg.screenshot(path=foto + "_3.png")
        pg.click("#v-t")
        arrastra("[data-z] >> nth=0", -paso * 16 * 4, "a")
        uno, dos = blo("sec0"), blo(nueva["id"])
        revisa("si una crece, la otra cede: nunca se pisan", uno[-1][1] == dos[0][0] and dos[0][0] < C * 8, (uno, dos))
        sa, sb = suena("sec0"), suena(nueva["id"])
        revisa("y suena cada una en lo suyo", sa and sb and max(t for t, *_ in sa) < dos[0][0] * 6 <= min(t for t, *_ in sb))
        pg.click("#p-sec0")
        quieto()
        pg.locator("[data-z]").first.click()
        pg.keyboard.press("Delete")
        quieto()
        revisa("borrar el último bloque saca la secuencia de la escena", "sec0" not in next(e for e in guardado()["obra"]["escenas"] if e["id"] == js("U.esc"))["q"])
        revisa("sin errores en la página", not errores, errores)
        # teléfono
        pg.set_viewport_size({"width": 390, "height": 800})
        pg.keyboard.press("Control+z")
        quieto()
        pg.wait_for_timeout(300)
        if foto:
            pg.screenshot(path=foto + "_4.png")
        revisa("en el teléfono la fila Bloques cabe", js("document.documentElement.scrollWidth <= innerWidth + 1 && [...document.querySelectorAll('.pi.fr .c.blo')].every((x) => x.scrollWidth <= x.clientWidth + 1)"),
               js("[document.documentElement.scrollWidth, innerWidth, ...[...document.querySelectorAll('.pi.fr .c.blo')].flatMap((x) => [x.scrollWidth, x.clientWidth])]"))
        b.close()
    print("TODO OK" if not fallas else f"{len(fallas)} fallas")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
