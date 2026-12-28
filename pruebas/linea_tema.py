"""La línea de tiempo del tema (goa/web/pantalla-tema.js): escala, loop libre entre escenas, ir a un punto, zoom y gestos.
En un navegador, con el reloj simulado."""

import os
import shutil
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

os.environ.setdefault("GOA_BEATS", str(Path(tempfile.mkdtemp()) / "beats.json"))

from goa.config import cargar, salidas
from goa.motor import Motor
from goa.web import Contexto, crear_servidor

from .app import PuertosFalsos, RAIZ


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Falta playwright: se salta")
        return 0
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    config = cargar(ruta)
    candado = threading.RLock()
    motor = Motor(config, lambda *a: None)
    ctx = Contexto(motor, PuertosFalsos(salidas(config)), candado, ruta, config)
    crear_servidor(ctx, puerto)
    motor.start()

    def reloj():
        while True:
            time.sleep(60 / 142 / 24)
            with candado:
                motor.reloj()
    from goa import tiempos
    tiempos.ubicar(Path(ruta).parent)
    threading.Thread(target=reloj, daemon=True).start()
    fallas, errores = [], []

    def revisa(nombre, ok, detalle=""):
        print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:500]}"))
        if not ok:
            fallas.append(nombre)

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        pg = b.new_page(viewport={"width": 1600, "height": 1000})
        pg.on("pageerror", lambda e: errores.append(str(e)))
        js = pg.evaluate

        def quieto():
            pg.wait_for_timeout(130)
            pg.wait_for_function("!enVuelo && !relojG && !pendiente && (!Q() || FI().tipo === 'looper' || (F && F.escena === U.esc && F.fila === U.fila))", timeout=20000)
            pg.wait_for_timeout(40)

        def aviso_malo():
            return js("$('aviso').className === 'mal' && $('aviso').textContent")

        pg.goto(f"http://127.0.0.1:{puerto}/pantalla")
        pg.click("text=Empezar un tema")
        pg.click("dialog >> text=Empezar")
        pg.wait_for_selector("#p-sec0")
        for f in ("bat", "sec1", "bajo", "pads", "sec0"):
            pg.click(f"#p-{f}")
            pg.click("#crea")
            quieto()
        revisa("crear cinco pistas con una seed", js("['bat','sec0','sec1','bajo','pads'].every((f) => V[U.esc+'|'+f].n.length > 5)"), aviso_malo())

        fotos = Path(sys.argv[1]) if len(sys.argv) > 1 else None

        def foto(n):
            if fotos:
                pg.screenshot(path=str(fotos / f"{n}.png"))

        pg.wait_for_selector("#lt-regla")
        js("(async () => { for (const k of [1, 2]) { abre(T.escenas[k].id, 'pista'); for (const f of ['bat', 'sec0', 'bajo']) { U.fila = f; if (!Q()) crea(); } } abre(T.escenas[1].id); })()")
        quieto()
        revisa("nunca dos nombres iguales", js("new Set(Array.from({length: 1000}, () => uid())).size") == 1000)
        anchos = js("T.escenas.map((e, i) => (document.querySelectorAll('.es')[i].offsetWidth + 1) / e.compases)")
        revisa("cada escena mide lo que dura", max(anchos) - min(anchos) < 0.15, anchos)
        revisa("el tema entero cabe a lo ancho", js("$('tira').scrollWidth <= $('tira').clientWidth"))
        caja = lambda: js("(() => { const r = $('lt-regla').getBoundingClientRect(); return [r.left, r.top]; })()")

        def arrastra(a, b, y=29, shift=False):
            (x, t), w = caja(), js("Linea.pb()")
            sc = js("$('tira').scrollLeft")
            if shift:
                pg.keyboard.down("Shift")
            pg.mouse.move(x + a * w - sc, t + y)
            pg.mouse.down()
            pg.mouse.move(x + (a + b) / 2 * w - sc, t + y, steps=3)
            pg.mouse.move(x + b * w - sc, t + y, steps=3)
            pg.mouse.up()
            if shift:
                pg.keyboard.up("Shift")
            quieto()

        n0, n1 = js("[inicio(T.escenas[1]) + T.escenas[1].compases, T.escenas[2].compases]")
        js("(U.loop = false, todo())")
        arrastra(n0 - 4, n0 + 4)
        revisa("un loop a caballo entre dos escenas", js("rangoLoop()") == [n0 - 4, n0 + 4], js("rangoLoop()"))
        foto("loop")
        pg.click("#play")
        pg.wait_for_function("U.tocando")
        vistos = set()
        fin = time.time() + 16
        while time.time() < fin:
            e = js("api('/api/estudio/estado')")
            if e["compas"] != n0 + 4:                # justo en la vuelta se puede leer el borde
                vistos.add(int(e["compas"]))
            time.sleep(0.1)
        vistos -= {0}                              # antes de que el reproductor salte al loop
        revisa("y las máquinas lo repiten, pasando de una escena a otra", vistos == set(range(n0 - 4, n0 + 4)), sorted(vistos))
        arrastra(n0 + 4, n0 + 8)
        revisa("se estira de un borde", js("rangoLoop()") == [n0 - 4, n0 + 8], js("rangoLoop()"))
        arrastra(n0, n0 - 8)
        revisa("se corre entero", js("rangoLoop()") == [n0 - 12, n0], js("rangoLoop()"))
        js("cambia(() => largoEscena(T.escenas[0], T.escenas[0].compases + 4))")
        quieto()
        revisa("sigue en su lugar si alargas una escena de antes", js("rangoLoop()") == [n0 - 8, n0 + 4], js("rangoLoop()"))
        (x, t), w = caja(), js("Linea.pb()")
        pg.mouse.click(x + 60.5 * w, t + 10)
        quieto()
        pg.wait_for_timeout(500)
        e = js("api('/api/estudio/estado')")
        revisa("un clic en los números lleva a ese compás", 60 <= e["compas"] < 63 and js("rangoLoop()") is None, e["compas"])
        pg.wait_for_timeout(1200)
        foto("tema")
        js("abre(T.escenas[1].id)")
        pg.click("#e-" + js("T.escenas[3].id"), modifiers=["Shift"])
        quieto()
        revisa("Shift y clic: loop desde la escena abierta hasta otra", js("rangoLoop()") == js("[inicio(T.escenas[1]), inicio(T.escenas[3]) + T.escenas[3].compases]"))
        pg.click("#m-escena")
        quieto()
        revisa("«Esta escena» vuelve al loop de la escena", js("rangoLoop()") == js("[inicio(), inicio() + S().compases]"))
        c = pg.query_selector("#lt-pistas").bounding_box()
        k = js("(inicio(T.escenas[2]) + 3) * Linea.pb()")
        pg.mouse.click(c["x"] + k, c["y"] + 17 * js("D.filas.findIndex((f) => f.id === 'bajo')") + 8)
        quieto()
        revisa("un clic en una pista abre esa pista en esa escena", js("[idx(), U.fila]") == [2, "bajo"], js("[idx(), U.fila]"))
        a = js("T.escenas[2].compases")
        b0 = pg.query_selector(".es:nth-child(3) .asa").bounding_box()
        pg.mouse.move(b0["x"] + 4, b0["y"] + 10)
        pg.mouse.down()
        pg.mouse.move(b0["x"] + 4 + 8 * js("Linea.pb()"), b0["y"] + 10, steps=4)
        pg.mouse.up()
        quieto()
        revisa("una escena se alarga tirando de su borde", js("T.escenas[2].compases") == a + 8, js("T.escenas[2].compases"))
        # Armonía, tónica y cambios: bloques en la línea
        def en_fila(k, a, b, dy=8):
            c, w = pg.query_selector(f".lb[data-l={k}]").bounding_box(), js("Linea.pb()")
            pg.mouse.move(c["x"] + a * w, c["y"] + dy)
            pg.mouse.down()
            pg.mouse.move(c["x"] + (a + b) / 2 * w, c["y"] + dy, steps=3)
            pg.mouse.move(c["x"] + b * w, c["y"] + dy, steps=3)
            pg.mouse.up()
            quieto()

        bl = lambda: js("T.escenas.map((e) => e.bl.map((x) => [x.k, x.a / 16, x.b / 16]))")
        f0 = js("T.escenas[0].compases")
        f1 = f0 + js("T.escenas[1].compases")
        en_fila("arm", f0 + 8.2, f0 + 16.1)
        revisa("dibujar una armonía arriba", bl()[1] == [["arm", 8, 16]] and js("U.que === 'bloque' && idx() === 1"), bl())
        en_fila("arm", f0 + 12, f0 + 20)
        revisa("se corre", bl()[1] == [["arm", 16, 24]], bl())
        en_fila("arm", f0 + 23.7, f1 + 6)
        revisa("y estirada pasa a la escena que sigue", bl()[1] == [["arm", 16, js("T.escenas[1].compases")]] and bl()[2] == [["arm", 0, 6]], bl())
        en_fila("cam", f1 - 2.1, f1)
        revisa("arrastrar hasta el borde de la escena pone una transición", bl()[1][-1] == ["tr", js("T.escenas[1].compases") - 3, js("T.escenas[1].compases")] or bl()[1][-1][0] == "tr", bl()[1])
        t0 = bl()[1][-1]
        f2 = f1 + js("T.escenas[2].compases")
        en_fila("cam", f1 - 1.5, f2 - 1.5)
        revisa("y se puede llevar al cambio de otra escena", bl()[2][-1][0] == "tr" and bl()[2][-1][2] == js("T.escenas[2].compases") and all(x[0] != "tr" for x in bl()[1]), bl())
        pg.click(".lb[data-l=arm] .bq >> nth=0")
        quieto()
        revisa("un clic abre el bloque y su escena", js("U.que === 'bloque' && BL().k === 'arm' && idx() === 1"))
        foto("bloques")
        pg.click("text=↻ Loop aquí")
        revisa("«Loop aquí» repite el bloque", js("U.modo === 'tema' && rangoLoop() && rangoLoop()[1] - rangoLoop()[0] === (BL().b - BL().a) / 16"), js("rangoLoop()"))
        for _ in range(2):
            pg.click("#undo")
            quieto()
        orden = js("T.escenas.map((e) => e.id)")
        m = pg.query_selector("#e-" + orden[1]).bounding_box()
        z = pg.query_selector("#e-" + orden[3]).bounding_box()
        pg.mouse.move(m["x"] + 20, m["y"] + 12)
        pg.mouse.down()
        pg.mouse.move(z["x"] + z["width"] - 10, m["y"] + 12, steps=6)
        pg.mouse.up()
        quieto()
        revisa("y se cambia de lugar arrastrándola", js("T.escenas.map((e) => e.id)") == [orden[0], orden[2], orden[3], orden[1], *orden[4:]], js("T.escenas.map((e) => e.nombre)"))
        for _ in range(3):
            pg.click("#lt\\+")
        pg.wait_for_timeout(200)
        revisa("se acerca y se desplaza", js("$('tira').scrollWidth > $('tira').clientWidth * 2"))
        js("$('tira').scrollLeft = 0")
        arrastra(1, 3, shift=True)
        revisa("acercado también se pone el loop, compás a compás", js("rangoLoop()") == [1, 3], js("rangoLoop()"))
        foto("cerca")
        pg.click("#lt-todo")
        js("(U.que = 'pista', todo())")
        pg.click("#lt-gr")
        quieto()
        foto("grande")
        revisa("en grande ocupa la pantalla y las pistas crecen", js("$('tema').clientHeight > innerHeight * .8 && $('lt-pistas').clientHeight > innerHeight * .5 && $('centro').offsetHeight === 0"), js("[$('tema').clientHeight, $('lt-pistas').clientHeight]"))
        pg.click(".lb[data-l=arm] .bq >> nth=0")
        quieto()
        foto("grande2")
        revisa("al elegir un bloque ahí mismo salen sus ajustes", js("$('abajo').offsetHeight > 80 && !!U.grande"))
        for _ in range(4):
            pg.keyboard.press("+")
        pg.wait_for_timeout(100)
        foto("grande3")
        revisa("con + se acerca", js("Linea.pb()") > 40, js("Linea.pb()"))
        pg.click("#lt-todo")
        pg.keyboard.press("Escape")
        pg.keyboard.press("Escape")
        quieto()
        revisa("Esc vuelve", js("!U.grande && $('centro').offsetHeight > 100"))
        pg.click("#lt-plega")
        quieto()
        revisa("las pistas se pueden plegar", js("$('lt-pistas').style.display") == "none")
        pg.click("#lt-plega")
        # Los recorridos de tónica son los del Estudio: grados de la escala, no semitonos
        js("(() => { const s = S(); cambia(() => { s.bl = s.bl.filter((b) => b.k !== 'ton'); s.bl.push({id: 'tonp', k: 'ton', a: 0, b: s.compases * 16, on: true, d: {notas: [0, -1, 0], cada: 2, fase: 0, modo: 'notas', acordes: false, anuncia: true}}); }); U.que = 'bloque'; U.bl = 'tonp'; todo(); })()")
        quieto()
        iv = js("E.escalas[D.tema.escala]")
        bien = [-((-iv[g % 7]) % 12) for g in (0, -1, 0)]
        bien = [x + 12 if x < -7 else x for x in bien]
        foto("tonica")
        pg.click("#corrige-ton")
        quieto()
        revisa("un recorrido viejo se corrige a los grados de la escala", js("BL().d.notas") == bien, (js("BL().d.notas"), bien))
        pg.fill("#c-bloque-Notas", "F# E C#")
        pg.keyboard.press("Tab")
        quieto()
        ton = js("NOTA.indexOf(D.tema.tonica)")
        revisa("se pueden escribir las notas", [(ton + x) % 12 for x in js("BL().d.notas")] == [6, 4, 1], js("BL().d.notas"))
        # Una combinación de armonía mueve las secuencias, y se elige hacia dónde
        js("(() => { const s = T.escenas.find((x) => x.nombre === 'Groove'); cambia(() => { s.bl = s.bl.filter((b) => !['arm', 'ton'].includes(b.k)); s.bl.push({id: 'armp', k: 'arm', a: 0, b: s.compases * 16, on: true, d: {modo: 'progresion', progresion: 'i_bII', cada: 4, junto: true}}); }); U.esc = s.id; U.fila = 'sec0'; U.que = 'bloque'; U.bl = 'armp'; todo(); })()")
        quieto()
        pg.select_option("#abajo select[aria-label='Combinación']", "batalla")
        quieto()
        alto = "[0, 4, 8].map((k) => { const l = V[U.esc + '|sec0'].n.filter((n) => n[0] >= k * 96 && n[0] < (k + 4) * 96); return l.reduce((a, n) => a + n[1], 0) / l.length; })"
        v0 = js(alto)
        foto("batalla")
        pg.select_option("#c-bloque-Secuencias", "1")
        quieto()
        v1 = js(alto)
        revisa("«Batalla»: por lo más corto baja, y puede saltar hacia arriba", js("BL().d.escala") == "menor" and v0[1] < v0[0] - 1 and v1[1] > v1[0] + 4 and v1[2] > v1[0] + 4, (v0, v1))
        js("(() => { const s = S(); cambia(() => { s.bl.push({id: 'tonq', k: 'ton', a: 0, b: s.compases * 16, on: true, d: {notas: [0, -2, 0], cada: 8, fase: 0, modo: 'notas', acordes: false, anuncia: true}}); }); U.bl = 'tonq'; todo(); })()")
        quieto()
        foto("pausa")
        v2 = js(alto)
        revisa("con una Tónica encima avisa que Batalla queda en pausa", "Batalla" in pg.locator("#pausa").inner_text() and abs(v2[1] - v2[0]) < 3, v2)
        js("(U.bl = 'armp', todo())")
        revisa("también lo dice el bloque de armonía", pg.locator("#pausa").count() == 1)
        pg.click("#los-dos")
        quieto()
        v3 = js(alto)
        revisa("«Que suenen los dos» devuelve los acordes", pg.locator("#pausa").count() == 0 and v3[1] > v3[0] + 4, v3)
        cuad = js("(() => { let t = performance.now(); for (let i = 0; i < 60; i++) Linea.pinta(); return (performance.now() - t) / 60; })()")
        print(f"      dibujarla cuesta {cuad:.2f} ms")
        revisa("sin errores en la página", not errores, errores)
        b.close()
    print("Todo bien" if not fallas else f"Fallas: {fallas}")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
