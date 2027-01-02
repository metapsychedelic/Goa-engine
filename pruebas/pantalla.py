"""«Una pantalla» de punta a punta en un navegador, con la Circuit simulada.

  python3 -m pruebas.pantalla        (necesita: pip install playwright && playwright install chromium)
"""

import os
import shutil
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

from goa.config import cargar, salidas
from goa.motor import Motor
from goa.web import Contexto, crear_servidor

from .app import PuertosFalsos, RAIZ


FOTO = os.environ.get("FOTO")      # guarda una captura de la página de sonidos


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
        # La TD-3: elegirla en «Máquina» prende su modo, y cambiar de máquina lo apaga.
        pg.click("#p-sec0")
        pg.click("#pg-sonido")
        maq = "#abajo select:has(option:text-is('TD-3'))"
        pg.wait_for_selector(maq, timeout=8000)
        otra = pg.locator(maq).first.input_value()
        pg.locator(maq).first.select_option(label="TD-3")
        pg.wait_for_selector("#td3-lista", timeout=8000)
        t = ctx.config["td3"]
        revisa("elegir la TD-3 en «Máquina» la prende sola", t["activo"] and t["salida"] == "TD-3", t)
        if FOTO:
            pg.screenshot(path=FOTO + ".td3.png")
        pg.locator(maq).first.select_option(otra)
        pg.wait_for_selector("#td3-lista", state="detached", timeout=8000)
        revisa("y elegir otra máquina la apaga", not ctx.config["td3"]["activo"], ctx.config["td3"])
        pg.click("#pg-idea")
        revisa("crear cinco pistas con una seed", js("['bat','sec0','sec1','bajo','pads'].every((f) => V[U.esc+'|'+f].n.length > 5)"), aviso_malo())

        # Seeds y lo hecho a mano
        antes = js("JSON.stringify(V[U.esc+'|sec0'].n)")
        pg.keyboard.press("g")
        quieto()
        revisa("otra seed cambia las notas", js("JSON.stringify(V[U.esc+'|sec0'].n)") != antes)
        caja = pg.locator("#cv-sec0").bounding_box()

        def en(t, s):
            x, y = js(f"(() => {{ const z = geo($('cv-sec0')); return [z.X({t}), z.Y({s}) + z.ph / 2]; }})()")
            return caja["x"] + x, caja["y"] + y

        def libre():
            return js("(() => { const z = geo($('cv-sec0')); for (let p = 1; p < 40; p++) for (let s = z.r.b - 2; s > z.r.a + 2; s--) if (enEscala(p * 6, s) && !NE.some((n) => Math.abs(n.t - p * 6) < 12) ) return [p * 6 + 2, s]; for (let s = z.r.b - 1; s > z.r.a; s--) if (enEscala(20, s) && !NE.some((n) => n.t < 60 && n.s === s)) return [20, s]; })()")
        t, s = libre()
        pg.mouse.click(*en(t, s))
        quieto()
        mia = js("NE.filter((n) => n.h).map((n) => [n.t, n.s])")
        revisa("poner una nota: queda donde la pongo", [t // 6 * 6, s] in mia, (t, s, mia))
        revisa("y se escucha", js(f"V[U.esc+'|sec0'].n.some((n) => n[0] === {t // 6 * 6} && n[1] === {s})"))
        pg.keyboard.press("g")
        quieto()
        revisa("la nota sigue con otra seed", [t // 6 * 6, s] in js("NE.filter((n) => n.h).map((n) => [n.t, n.s])"))
        x, y = en(t // 6 * 6 + 2, s)
        x2, _ = en(t // 6 * 6 + 14, s)
        pg.mouse.move(x, y)
        pg.mouse.down()
        pg.mouse.move(x2 - 5, y, steps=4)
        pg.mouse.move(x2, y, steps=4)
        pg.mouse.up()
        quieto()
        revisa("arrastrar mueve la nota", js(f"NE.some((n) => n.h && !n.rep && n.s === {s} && n.t === {t // 6 * 6 + 12})"), js("NE.filter((n) => n.h).map((n) => [n.t, n.s])"))
        revisa("al elegirla salen sus ajustes", pg.locator(".bl.nota").count() == 1)
        js("document.querySelector('#c-pista-Golpes').value = 3; document.querySelector('#c-pista-Golpes').onchange({target: {value: 3}})")
        quieto()
        revisa("golpes por nota", js("Object.values(Q().ed).some((x) => x && x.rp === 3)"))
        n0 = js("NE.filter((n) => n.t < 768).length")
        pg.keyboard.press("Delete")
        quieto()
        revisa("Supr la borra", js("NE.filter((n) => n.t < 768).length") <= n0 and not js("NE.some((n) => n.h)"))
        pg.keyboard.press("Control+z")
        quieto()
        revisa("deshacer la devuelve", js("NE.some((n) => n.h)"))
        gen = js("(() => { const n = NE.find((x) => !x.h && x.t > 96 && x.t < 300); return [n.t, n.s, n.id]; })()")
        pg.mouse.dblclick(*en(gen[0] + 1, gen[1]))
        quieto()
        revisa("doble toque borra una generada y queda en silencio", js(f"!NE.some((n) => n.id === '{gen[2]}')") and js(f"Q().ed['{gen[2]}'] === null"), js("Q().ed"))
        pg.click("#h-contorno")
        pg.mouse.move(*en(110, js("geo($('cv-sec0')).r.b - 3")))
        pg.mouse.down()
        pg.mouse.move(*en(280, js("geo($('cv-sec0')).r.a + 3")), steps=12)
        pg.mouse.up()
        quieto()
        rec = js("NE.filter((n) => n.h && !n.rep && n.t > 100 && n.t < 280).map((n) => n.s)")
        revisa("contorno: las notas siguen la línea", len(rec) > 2 and rec == sorted(rec, reverse=True), rec)
        pg.click("#h-nota")
        y0 = caja["y"] + caja["height"] - 10
        pg.click("#k-c")
        caja = pg.locator("#cv-sec0").bounding_box()
        pg.mouse.move(caja["x"] + 20, caja["y"] + caja["height"] - 6)
        pg.mouse.down()
        pg.mouse.move(caja["x"] + 500, caja["y"] + caja["height"] - 40, steps=15)
        pg.mouse.up()
        quieto()
        revisa("dibujar la curva del filtro", js("curvaDe().length") > 8 and js("Object.keys(D.pistas.find((p) => p.id === 'sec0').auto).length") == 1, js("Q().cu"))
        pg.click("#k-f")
        del y0

        # Tramos
        ln = pg.locator('.ln[data-l="tm"]').bounding_box()
        pg.mouse.move(ln["x"] + 10, ln["y"] + 12)
        pg.mouse.down()
        pg.mouse.move(ln["x"] + ln["width"] / 2 - 6, ln["y"] + 12, steps=6)
        pg.mouse.up()
        quieto()
        revisa("arrastrar en Tramos crea uno con su seed", js("Q().tm.length === 1 && Q().tm[0].r.seed !== Q().r.seed && Q().tm[0].b === 32"), js("Q().tm"))
        pg.click("#pg-ritmo")
        js("(() => { const s = $('c-pista-Densidad'); s.value = 40; s.onchange({target: s}); })()")
        quieto()
        revisa("lo que muevo cambia solo el tramo", js("Q().tm[0].r.dens === 40 && Q().r.dens === 100"))
        pg.keyboard.press("Escape")
        pg.select_option("#rep", "ed|2")
        quieto()
        revisa("repartir cada 2 compases", js("Q().tm.length") == 16 and js("new Set(Q().tm.map((x) => x.r.seed)).size") == 16)
        sd = js("Q().tm.map((x) => x.r.seed).join()")
        pg.click("#dadotm")
        quieto()
        revisa("otra seed a todos los tramos", js("Q().tm.map((x) => x.r.seed).join()") != sd and js("Q().tm.length") == 16)
        # Lo que un tramo tiene por su cuenta se dice, y se iguala sin perder su seed
        sd, n0 = js("Q().tm.map((x) => x.r.seed).join()"), js("Q().tm.filter((x) => x.r.control && 'gate' in x.r.control).length")
        pg.click("#pg-toque")
        revisa("avisa qué tramos tienen lo suyo", n0 == 16 and "Largo · 16 tramos" in pg.locator("#propios").inner_text(), n0)
        pg.click("#propios button[data-k='control.gate']")
        quieto()
        media = "(() => { const o = []; for (let k = 0; k < 16; k++) { const l = V[U.esc+'|sec0'].n.filter((n) => n[0] >= k * 192 && n[0] < (k + 1) * 192 && !n[5]); o.push(l.length ? l.reduce((a, n) => a + n[3], 0) / l.length : null); } return o; })()"
        l1 = js(media)
        js("cambia(() => pon('control.gate', .95))")
        quieto()
        l2 = js(media)
        revisa("igualado, el largo de la pista mueve todos los tramos", all(b > a for a, b in zip(l1, l2) if a is not None and b is not None), (l1, l2))
        revisa("igualar conserva las seeds y lo demás", js("Q().tm.map((x) => x.r.seed).join()") == sd and js("Q().tm.every((x) => 'dens' in x.r)"))
        pg.click("#igualar") if pg.locator("#igualar").count() else pg.locator("#propios button").first.click()
        quieto()
        revisa("igualar todo deja a los tramos solo con su seed", js("Q().tm.every((x) => !('dens' in x.r) && !('estilo' in x.r))") and pg.locator("#propios").count() == 0 and js("Q().tm.map((x) => x.r.seed).join()") == sd)
        js("cambia(() => pon('control.gate', .55))")
        quieto()
        pg.select_option("#rep", "ab|4")
        quieto()
        a, c = js("[0, 8].map((k) => JSON.stringify(V[U.esc+'|sec0'].n.filter((n) => n[0] >= k * 96 && n[0] < (k + 4) * 96 && n[0]).map((n) => [n[0] - k * 96, n[1]])))")
        revisa("A y B alternan de verdad", len(a) > 20 and js("Q().tm[0].r.seed === Q().tm[2].r.seed"), (a[:80], c[:80]))

        # Todas las páginas de todas las pistas
        for f in ("bat", "sec0", "bajo", "pads"):
            pg.click(f"#p-{f}")
            quieto()
            for k in js("[...document.querySelectorAll('[id^=pg-]')].map((x) => x.id)"):
                pg.click(f"#{k}")
                quieto()
                if not pg.locator("#abajo .bl, #abajo .fm").count():      # la FM-1 trae su propio panel
                    revisa(f"página {k} de {f}", False)
            pg.click("#pg-prin" if f == "bat" else "#pg-idea")
        revisa("todas las páginas de cada pista se dibujan", not errores, errores[:3])
        # Todos los controles de cada página responden
        n = 0
        for f, ks in (("sec0", ("idea", "ritmo", "notas", "toque", "frase", "variar", "sonido")), ("bat", ("prin", "groove", "fills", "voces", "kit")), ("bajo", ("idea", "ritmo", "frase")), ("pads", ("idea", "ritmo", "notas", "toque"))):
            pg.click(f"#p-{f}")
            for k in ks:
                pg.click(f"#pg-{k}")
                pg.wait_for_timeout(30)
                for i in js("[...document.querySelectorAll('#abajo select, #abajo input[type=range], #abajo input[type=checkbox]')].map((x) => x.id)"):
                    if any(z in i for z in ("Máquina", "Canal", "Salida", "Traer")):
                        continue
                    r = js("""(i) => { const x = document.getElementById(i); if (!x) return 0; if (x.tagName === 'SELECT') { if (x.options.length < 2) return 0; x.selectedIndex = (x.selectedIndex + 1) % x.options.length; } else if (x.type === 'checkbox') x.checked = !x.checked; else x.value = +x.max * .6; x.onchange({target: x}); return 1; }""", i)
                    n += r
                    if n % 4 == 0:
                        quieto()
                    malo = aviso_malo()
                    if malo:
                        revisa(f"{f} · {k} · {i}", False, malo)
                        js("di('')")
                quieto()
        revisa(f"{n} controles movidos sin errores", n > 80 and not errores, errores[:3])
        for f in ("bat", "sec0", "bajo", "pads"):
            revisa(f"{f} sigue sonando", js(f"V[U.esc+'|{f}'].n.length") > 0)
        # Pareja: una secuencia se acomoda a otra, y se busca por seeds
        js("cambia(() => { const a = Q(S(), 'sec0'), b = Q(S(), 'sec1'); for (const q of [a, b]) { q.tm = []; q.ed = {}; delete q.fijo; q.r.oct = 0; q.r.comp = 8; q.r.dens = 100; q.r.extra = {}; q.r.control = {}; q.r.motivo = 0; q.r.ambito = 0; q.lock = false; delete q.mods; delete q.tarjetas; } S().bl = []; delete S().rel; S().on.sec0 = S().on.sec1 = true; a.r.estilo = 'psytrance'; a.r.control = {figura: 'melodia', lead_tipo: 'psy'}; b.r.estilo = 'clasico'; })")
        quieto()
        pg.click("#p-sec1")
        quieto()
        pg.click("#pg-pareja")
        madre = js("JSON.stringify(V[U.esc+'|sec0'].n)")
        pg.select_option("#c-pista-Vacon", "sec0")
        quieto()
        pisa = """(() => { const o = new Set(); for (const [t, , , d] of V[U.esc+'|sec0'].n) for (let p = t / 6 | 0; p < Math.ceil((t + d - 2) / 6); p++) o.add(p); const n = V[U.esc+'|sec1'].n; return [n.length, n.filter((x) => o.has(x[0] / 6 | 0)).length]; })()"""
        n, pisadas = js(pisa)
        revisa("con pareja, la secuencia contesta en los silencios de la otra", n > 5 and pisadas == 0 and js("JSON.stringify(V[U.esc+'|sec0'].n)") == madre, (n, pisadas, aviso_malo()))
        pg.click("#pj-busca")
        pg.wait_for_selector("#pjc0", timeout=60000)
        quieto()
        una = js("[Q().r.seed, JSON.stringify(V[U.esc+'|sec1'].n)]")
        pg.click("#pj-s")
        quieto()
        dos = js("[Q().r.seed, JSON.stringify(V[U.esc+'|sec1'].n)]")
        revisa("busca seeds y ▶ pasa a la siguiente", una[0] != dos[0] and una[1] != dos[1] and js(pisa)[1] == 0, (una[0], dos[0], aviso_malo()))
        pg.select_option("#c-pista-Estilo", "acido")
        quieto()
        pg.keyboard.press("g")
        quieto()
        n, pisadas = js(pisa)
        revisa("con otro estilo y otra seed sigue calzando", n > 5 and pisadas == 0 and js("Q().r.estilo") == "acido", (n, pisadas, aviso_malo()))
        antes = js("JSON.stringify(V[U.esc+'|sec1'].n)")
        pg.select_option("#c-pista-Giraen", "5")
        quieto()
        revisa("girar en otra raíz cambia las notas", js("JSON.stringify(V[U.esc+'|sec1'].n)") != antes and js("F.pareja.gira") == 5, aviso_malo())
        pg.click("#c-pista-Laeligelaseed")
        quieto()
        pg.click("#pj-busca")
        pg.wait_for_selector("#pjc0", timeout=60000)
        quieto()
        revisa("la seed elige raíz y escala, y la opción lo dice", js("(() => { const x = document.querySelector('.cand[aria-pressed=true]').textContent.split('· ')[1]; return !!x && [...document.querySelectorAll('.mut')].some((m) => m.textContent === 'Ahora: ' + x); })()") and js("!!F.pareja") and js(pisa)[1] == 0, aviso_malo())
        if FOTO:
            pg.screenshot(path=FOTO + ".pareja.png")
        pg.click("#c-pista-Laeligelaseed")
        quieto()
        pg.select_option("#c-pista-Estilo", "psygoa")
        quieto()
        pg.wait_for_selector("#c-pista-Especialista")
        pg.select_option("#c-pista-Especialista", "galactic_enigma_voyage")
        quieto()
        n, pisadas = js(pisa)
        revisa("con un especialista de Gemini elegido ahí mismo también responde", n > 3 and pisadas == 0 and js("Q().r.control.psygoa_modo") == "galactic_enigma_voyage", (n, pisadas, aviso_malo()))
        pg.select_option("#c-pista-Estilo", "acido")
        quieto()
        for m in ("encaja", "engrana", "sostiene"):
            pg.click(f"#pj-{m}")
            quieto()
            revisa(f"«{m}» suena y no toca a la otra", js("V[U.esc+'|sec1'].n.length") > 5 and js("JSON.stringify(V[U.esc+'|sec0'].n)") == madre, aviso_malo())
        pg.click("#pj-responde")
        quieto()
        pg.click("#pj-busca")
        pg.wait_for_selector("#pjc0", timeout=60000)
        quieto()
        pg.select_option("#c-pista-Vacon", "")
        quieto()
        revisa("sin pareja vuelve a sonar entera", js("V[U.esc+'|sec1'].n.length") > n and js("!Q().pareja"), aviso_malo())
        # El molde: lo escrito suena tal cual, las capas suman y el largo es libre
        pg.click("#p-bat")
        js("cambia(() => { const q = Q(); q.tm = []; q.ed = {}; q.r.comp = 8; delete q.r.lib; delete q.fijo; q.r.bat = Controles.beatNuevo('rolling'); componBat(q); })")
        quieto()
        pg.click("#pg-molde")
        pg.click("#mo-clasico")
        quieto()
        golpes = """(k) => V[U.esc+'|bat'].n.filter((x) => (k < 0 || x[1] === k) && x[0] < 96).map((x) => x[0] / 6)"""
        revisa("el molde clásico suena tal cual", js(golpes, 60) == [0, 4, 8, 12] and js(golpes, 62) == [4, 12] and js(golpes, 65) == [2, 6, 10, 14] and js(golpes, 64) == list(range(16)) and js("V[U.esc+'|bat'].n.every((x) => [60, 62, 64, 65].includes(x[1]))"), js("JSON.stringify(V[U.esc+'|bat'].n.slice(0, 30))"))
        pg.click("#mp-65-3")
        quieto()
        revisa("un clic escribe un paso", js(golpes, 65) == [2, 3, 6, 10, 14], js(golpes, 65))
        for capa in ("acentos", "ghosts", "mc", "bombo"):
            pg.click(f"#ml-{capa} h4 button")
            quieto()
        revisa("las capas suman encima de lo escrito", js("(() => { const n = V[U.esc+'|bat'].n; return n.some((x) => [165, 172].includes(x[1])) && n.filter((x) => x[1] === 62).length > 16 && n.filter((x) => x[1] === 60).length > 32; })()") and js(golpes, 65) == [2, 3, 6, 10, 14], js("(() => { const r = {}; for (const x of V[U.esc+'|bat'].n) r[x[1]] = (r[x[1]] || 0) + 1; return [r, S().compases, Q().r.bat.off.m, Q().r.bat.molde.capas]; })()"))
        largo = min(12, js("S().compases"))
        pg.fill("#c-pista-Compases", str(largo))
        pg.keyboard.press("Enter")
        quieto()
        revisa("el largo es libre", js("Q().r.comp") == largo and js("Math.max(...Q().r.golpes.c.map((x) => x[0]))") >= (largo - 1) * 96, js("Q().r.comp"))
        pg.select_option("#ml-ghosts select", "m:38")
        quieto()
        revisa("los ghosts pueden sonar en la caja de la MC-101, aunque esté apagada", js("(() => { const n = V[U.esc+'|bat'].n; return n.some((x) => x[1] === 166) && n.filter((x) => x[1] === 166).every((x) => x[2] < 80) && Q().r.bat.off.m.includes(38); })()"), aviso_malo())
        pg.select_option("#ml-ghosts select", "c:62")
        quieto()
        # El kit de la MC-101: pad, nombre y papel de cada sonido
        from goa import kit_mc
        kit_mc.guardar({})                    # las pruebas de arriba mueven todos los controles
        js("Controles.ponKit(E.kit_mc = {pads: {}, nombres: {}, papeles: {}})")
        pg.click("#pg-kit")
        pg.fill("#kn-56", "Shaker orgánico")
        pg.keyboard.press("Tab")
        pg.click("#kmas-56")
        pg.wait_for_timeout(200)
        if FOTO:
            pg.screenshot(path=FOTO + ".kit.png")
        pg.select_option("#kr-54", "perc")
        quieto()
        pg.wait_for_timeout(200)
        revisa("el pad, el nombre y el papel quedan guardados", kit_mc.leer() == {"pads": {"56": 57}, "nombres": {"56": "Shaker orgánico"}, "papeles": {"54": "perc"}}, kit_mc.leer())
        revisa("y el nombre se ve en la batería", js("Controles.SONIDOS.some((x) => x[1] === 56 && x[0] === 'Shaker orgánico')"))
        pg.click("#kz-56")
        pg.click("#kz-54")
        quieto()
        pg.wait_for_timeout(200)
        revisa("↺ lo deja como venía", kit_mc.leer() == {"pads": {}, "nombres": {}, "papeles": {}} and js("Controles.SONIDOS.some((x) => x[1] === 56 && x[0] === 'Shaker')"), kit_mc.leer())
        pg.click("#pg-molde")
        pg.click("#mk-ghosts")
        quieto()
        sd = js("JSON.stringify(Q().r.bat.molde.capas)")
        pg.keyboard.press("g")
        quieto()
        revisa("otra seed cambia las capas, no el molde ni la del candado", js("(a) => { const m = Q().r.bat.molde, x = JSON.parse(a); return m.on && m.capas.ghosts.seed === x.ghosts.seed && m.capas.acentos.seed !== x.acentos.seed; }", sd) and js(golpes, 65) == [2, 3, 6, 10, 14])
        if FOTO:
            pg.screenshot(path=FOTO + ".molde.png")
        pg.click("#pg-prin")
        pg.select_option("#c-pista-Estilo", "psy")
        quieto()
        revisa("elegir un estilo guarda el molde", js("!Q().r.bat.molde.on && Q().r.bat.partida === 'psy' && Molde.fila(Q().r.bat.molde, 'c:65')[3] > 0"), aviso_malo())
        pg.click("#pg-molde")
        pg.click("#mo-pon")
        quieto()
        revisa("y se vuelve a poner con un clic", js(golpes, 65) == [2, 3, 6, 10, 14], aviso_malo())
        # Los sonidos de la batería: encendido, volumen, densidad, rol y seed en su fila; sumar no quita
        pg.click("#p-bat")
        pg.click("#pg-prin")
        js("cambia(() => { const q = Q(); q.tm = []; q.r.comp = 8; delete q.r.lib; q.r.bat = Controles.beatNuevo('rolling'); componBat(q); })")
        quieto()
        suenan = """(n) => JSON.stringify(V[U.esc+'|bat'].n.filter((x) => n < 0 || x[1] === n).map((x) => x.slice(0, 3)))"""
        otros = """(n) => JSON.stringify(V[U.esc+'|bat'].n.filter((x) => x[1] !== n).map((x) => x.slice(0, 3)))"""
        antes = js(suenan, -1)
        revisa("la batería escucha al bajo", js("Array.isArray((Q().r.bat.bajo || {}).f)"), js("JSON.stringify(Q().r.bat.bajo)"))
        pg.click("#sn-m42")
        quieto()
        revisa("sumar el hat de la MC-101 no le quita nada a nadie", js(otros, 170) == antes and len(js(suenan, 170)) > 50)
        for i, v in (("d", 30), ("v", 60)):
            js("([i, v]) => { const x = document.getElementById(i); x.value = v; x.dispatchEvent(new Event('input', {bubbles: true})); x.dispatchEvent(new Event('change', {bubbles: true})); }", [f"sn-m42-{i}", v])
            quieto()
        revisa("su densidad y su volumen, en la misma fila", js("Q().r.bat.ajustes['m:42'].dens === 30 && D.pistas.find((p) => p.id === FI().m).mezcla_drum[42] === 60") and js(otros, 170) == antes)
        js("(() => { const x = document.getElementById('Densidad') || [...document.querySelectorAll('#abajo input[type=range]')].find((r) => /Densidad$/.test(r.id)); x.value = 71; x.dispatchEvent(new Event('change', {bubbles: true})); })()")
        quieto()
        js("(() => { const x = [...document.querySelectorAll('#abajo select')].find((r) => /Estilo$/.test(r.id)); x.value = 'forest'; x.dispatchEvent(new Event('change', {bubbles: true})); })()")
        quieto()
        revisa("cambiar de estilo respeta la densidad y los ajustes por sonido", js("(() => { const b = Q().r.bat; return b.partida === 'forest' && b.densidad === 71 && b.ajustes['m:42'].dens === 30; })()"), js("JSON.stringify([Q().r.bat.partida, Q().r.bat.densidad])"))
        pasos = js("JSON.stringify([Q().r.golpes.c, Q().r.golpes.m].map((l) => l.map((n) => [n[0], n[1]])))")
        js("cambia(() => { const q = Q(S(), 'bajo'); q.tm = []; delete q.fijo; q.r.estilo = q.r.estilo === 'offbeat' ? 'galope' : 'offbeat'; })")
        quieto()
        js("todo()")
        revisa("si cambia el bajo, el beat no se mueve solo y ofrece ajustarse", not js("document.getElementById('ajbajo').disabled") and pasos == js("JSON.stringify([Q().r.golpes.c, Q().r.golpes.m].map((l) => l.map((n) => [n[0], n[1]])))"))
        pg.click("#ajbajo")
        quieto()
        revisa("«Ajustar al bajo» solo mueve acentos", pasos == js("JSON.stringify([Q().r.golpes.c, Q().r.golpes.m].map((l) => l.map((n) => [n[0], n[1]])))") and js("document.getElementById('ajbajo').disabled"))
        js("ideaEscena()")
        quieto()
        quieto()
        revisa("otra idea en toda la escena: el beat escucha al bajo nuevo", js("(todo(), document.getElementById('ajbajo').disabled)"))
        if FOTO:
            js("di('')")
            pg.screenshot(path=FOTO)
        # Intenciones y estilos: cada uno genera
        pg.click("#p-sec0")
        js("cambia(() => { T.secs[sid()] = secNueva(recetaNueva(FI())); D.pistas.find((p) => p.id === 'sec0').fin = {activo: false}; })")
        quieto()
        mudos = []
        for e in js("Controles.estilos('sec0').map((x) => x[0])"):
            js(f"cambia(() => {{ pon('estilo', '{e}'); }})")
            quieto()
            if not js("V[U.esc+'|sec0'].n.length") or aviso_malo():
                mudos.append((e, aviso_malo()))
                js("di('')")
        revisa("cada estilo genera notas", [m[0] for m in mudos] in ([], ["biblioteca"]), mudos)
        js("cambia(() => { pon('estilo', 'arpegio3'); })")
        quieto()
        pg.click("#pg-variar")
        pg.click("text=Ocho nuevas")
        pg.wait_for_selector("#cand7")
        pg.click("#cand3")
        quieto()
        revisa("seeds en fila: la elegida queda", js("$('cand3').ariaPressed") == "true")
        pg.click("#pg-variar")
        pg.click("text=Ocho variantes")
        pg.wait_for_selector("#mu5")
        pg.click("#mu5")
        quieto()
        revisa("mutar: la variante queda y suena", js("!!Q().fijo && V[U.esc+'|sec0'].n.length > 5"))
        js("cambia(() => { delete Q().fijo; })")
        quieto()

        # La franja
        for k, v in (("arm", "+"), ("ton", "+"), ("tr", "Trans."), ("mz", "Mezcla"), ("vo", "Voces")):
            pg.click(f"#mas-{k}")
            quieto()
            revisa(f"bloque {k}: se crea y muestra sus ajustes", js("U.que === 'bloque' && BL().k") == k and pg.locator("#abajo .bl").count() > 1 and not aviso_malo(), aviso_malo())
            for i in js("[...document.querySelectorAll('#abajo select, #abajo input[type=range], #abajo input[type=checkbox]')].map((x) => x.id)"):
                js("""(i) => { const x = document.getElementById(i); if (!x || x.id === 'mz-t') return; if (x.tagName === 'SELECT') { if (x.options.length < 2) return; x.selectedIndex = (x.selectedIndex + 1) % x.options.length; } else if (x.type === 'checkbox') x.checked = !x.checked; else x.value = +x.max * .6; x.onchange({target: x}); }""", i)
            quieto()
            if aviso_malo():
                revisa(f"controles del bloque {k}", False, aviso_malo())
                js("di('')")
        js("cambia(() => { S().bl = []; })")
        quieto()
        limpio = js("JSON.stringify(D.filas.map((f) => (V[U.esc+'|'+f.id] || {}).n))")
        js("(() => { for (const f of D.filas) if (Q(S(), f.id)) { T.escenas[2].q[f.id] = sid(S(), f.id); } })()")
        sin = []
        for t in js("Object.keys({evolucion:1,suave:1,eco:1,meta:1,llamada:1,teaser:1,roll:1,echo:1,sinbombo:1,medio:1,mutacion:1,entrada:1,hueco:1,rafaga:1,crece:1,aparece:1,platillo:1,anticipa:1})"):
            js(f"(() => {{ nuevoB('mz'); cambia(() => {{ BL().d.tipo = '{t}'; }}); }})()")
            quieto()
            if js("JSON.stringify(D.filas.map((f) => (V[U.esc+'|'+f.id] || {}).n))") == limpio:
                sin.append(t)
            js("cambia(() => { S().bl = []; U.que = 'pista'; })")
            quieto()
        revisa("las herramientas de Mezcla cambian lo que suena", set(sin) <= {"eco", "suave", "meta", "llamada", "evolucion", "teaser", "anticipa"}, sin)
        js("cambia(() => { delete T.escenas[2].q; T.escenas[2].q = {}; })")
        quieto()

        # Escenas
        pg.click("#b-esc")
        pg.click("text=Dividir y seedear")
        quieto()
        revisa("secciones en todas las pistas", js("['sec0','sec1','bajo','bat'].every((f) => Q(S(), f).tm.length === 4)"), js("D.filas.map((f) => (Q(S(), f.id) || {tm: []}).tm.length)"))
        sd = js("JSON.stringify(V[U.esc+'|bat'].n)")
        pg.click("text=⟳ Otra seed a todo")
        quieto()
        revisa("y resortearlas todas a la vez", js("JSON.stringify(V[U.esc+'|bat'].n)") != sd)
        pg.click("text=Las vacías")
        quieto()
        revisa("llenar las vacías según su energía", js("T.escenas.every((e) => D.filas.some((f) => sid(e, f.id)))") and js("V[T.escenas[3].id+'|sec0'].n.length") > 0, js("T.escenas.map((e) => Object.keys(e.q).length)"))
        pg.click("text=+ Versión")
        quieto()
        js("cambia(() => { Q(S(), 'bajo').r.seed = 'BBBB'; Q(S(), 'bajo').tm = []; })")
        quieto()
        vb = js("JSON.stringify(V[U.esc+'|bajo'].n)")
        pg.locator("#x-escenaA").click()
        quieto()
        va = js("JSON.stringify(V[U.esc+'|bajo'].n)")
        pg.locator("#x-escenaB").click()
        quieto()
        revisa("versiones A y B: ir y volver", va != vb and js("JSON.stringify(V[U.esc+'|bajo'].n)") == vb)
        madre = js("U.esc")
        pg.click("text=Crear hija")
        quieto()
        revisa("escena hija: suena como su madre", js(f"U.esc !== '{madre}' && V[U.esc+'|sec1'].n.length === V['{madre}|sec1'].n.length"))
        js("cambia(() => { const m = T.escenas.find((e) => e.id === '%s'); Q(m, 'sec1').tm = []; Q(m, 'sec1').r.seed = 'MADRE'; })" % madre)
        quieto()
        revisa("y la sigue cuando cambia", js(f"JSON.stringify(V[U.esc+'|sec1'].n.map((n) => n[0]).slice(0, 30)) === JSON.stringify(V['{madre}|sec1'].n.map((n) => n[0]).slice(0, 30))"))
        pg.click("#p-sec1")
        quieto()
        pg.click("text=Hacerla propia")
        quieto()
        pg.keyboard.press("g")
        quieto()
        revisa("hacerla propia: deja de seguirla", js(f"Q().r.seed !== Q(T.escenas.find((e) => e.id === '{madre}')).r.seed"))
        n = js("T.escenas.length")
        js("abre(T.escenas[2].id, 'cambio')")
        pg.click("text=Break y drop")
        quieto()
        revisa("puente: una escena más con sus bloques", js("T.escenas.length") == n + 1 and js("S().nombre") == "Puente" and not aviso_malo(), aviso_malo())
        js("abre(T.escenas[0].id, 'cambio')")
        pg.locator("#abajo >> text=Según la energía").nth(1).click()
        quieto()
        revisa("transiciones en todos los cambios", js("T.escenas.slice(0, -1).every((e) => alFinal(e).some((x) => x.k === 'tr'))"))
        pg.click("#b-tema")
        js("(() => { const s = $('c-tema-Escala'); s.value = 'menor_armonica'; s.onchange({target: s}); })()")
        quieto()
        pg.wait_for_timeout(300)
        revisa("cambiar la escala del tema", js("T.casa.escala === 'menor_armonica' && D.tema.escala === 'menor_armonica'") and not aviso_malo(), (js("T.casa"), aviso_malo()))

        # Sonar: en las máquinas y en el navegador
        js("U.que = 'pista'; abre(T.escenas[1].id)")
        pg.click("#m-escena")
        pg.click("#play")
        pg.wait_for_timeout(2500)
        i0 = js("inicio(T.escenas[1])")
        est = js("fetch('/api/estudio/estado').then((r) => r.json())")
        revisa("toca la escena en las máquinas", est["activo"] and i0 <= est["compas"] < i0 + 32 and js("pos && pos.id === T.escenas[1].id"), (est, i0, js("pos")))
        pg.click(f"#e-{js('T.escenas[3].id')}")
        pg.wait_for_timeout(2600)
        est = js("fetch('/api/estudio/estado').then((r) => r.json())")
        i0 = js("inicio(T.escenas[3])")
        revisa("al abrir otra escena, sigue en esa", i0 <= est["compas"] < i0 + js("T.escenas[3].compases"), (est["compas"], i0))
        pg.click("#play")
        pg.wait_for_timeout(300)
        revisa("parar", not js("fetch('/api/estudio/estado').then((r) => r.json())")["activo"])
        pg.select_option("#salida", "web")
        pg.click("#play")
        pg.wait_for_timeout(1200)
        revisa("sonido de prueba en el navegador", js("web && pos && pos.t > 20"), js("pos"))
        pg.click("#play")

        # Guardar de verdad: al recargar está todo
        antes = js("JSON.stringify([T.escenas.length, Object.keys(T.secs).length, D.tema.escala])")
        pg.reload()
        pg.wait_for_selector("#p-sec0")
        pg.wait_for_timeout(500)
        revisa("al recargar está todo", js("JSON.stringify([T.escenas.length, Object.keys(T.secs).length, D.tema.escala])") == antes, (antes, js("JSON.stringify([T.escenas.length, Object.keys(T.secs).length, D.tema.escala])")))
        # Pasos, pista nueva, temas y el Estudio de siempre
        js("(() => { const e = T.escenas.find((x) => sid(x, 'sec0') && !x.madre); U.fila = 'sec0'; U.que = 'pista'; U.sel = null; abre(e.id); })()")
        quieto()
        pg.click("#pg-escribir")
        pg.click("text=Escribir sobre lo que suena")
        marco = pg.frame_locator("#hoja iframe")
        marco.locator("body").wait_for()
        pg.wait_for_timeout(1500)
        cuadro = next(f for f in pg.frames if "/pasos" in f.url)
        cuadro.evaluate("""() => parent.postMessage({tipo: 'yantra-roll-cambio', recorrido: 'adelante', roll: JSON.stringify({largo: 16, notas: [{p: 0, g: 0, l: 2}, {p: 6, g: 4, l: 1}], rot: 0, vel: 'x1'})}, location.origin)""")
        pg.wait_for_timeout(500)
        pg.click("#hoja >> text=Listo")
        quieto()
        revisa("step sequencer: suena lo escrito", js("Q().r.estilo") == "roll" and js("NE.filter((n) => n.t < 96).map((n) => n.t).join()") == "0,36", js("NE.filter((n) => n.t < 96)"))
        pg.click("#maspista")
        pg.locator("#hoja .lista button").first.click()
        quieto()
        pg.wait_for_timeout(300)
        nueva = js("D.filas[D.filas.length - 1].id")
        revisa("agregar una pista", js("D.filas.length") == 7, js("D.filas.map((f) => f.id)"))
        pg.click(f"#p-{nueva}")
        pg.click("#crea")
        quieto()
        revisa(f"y crearle una secuencia ({nueva})", not aviso_malo(), aviso_malo())
        pg.click("#b-temas")
        pg.fill("#hoja input", "Prueba uno")
        pg.click("#hoja >> text=Guardar como")
        pg.wait_for_function("!$('hoja').open")
        n = js("T.escenas.length")
        pg.click("#b-temas")
        pg.click("text=Tema nuevo…")
        ops = js("[...document.querySelectorAll('#hoja select')].pop().options.length")
        js("(() => { const x = [...document.querySelectorAll('#hoja select')].pop(); x.selectedIndex = 2; x.onchange({target: x}); })()")
        pg.click("#hoja >> text=Empezar")
        pg.wait_for_function("!$('hoja').open", timeout=30000)
        pg.wait_for_timeout(900)
        revisa("tema nuevo desde una plantilla", ops > 2 and js("D.tema.nombre") == "Tema nuevo" and js("T.escenas.length") > 2 and not aviso_malo(), (ops, js("T.escenas.map((e) => e.nombre)"), aviso_malo()))
        pg.click("#b-temas")
        pg.locator("#hoja .lista > div", has_text="Prueba uno").locator("button").click()
        pg.wait_for_function("!$('hoja').open")
        pg.wait_for_timeout(400)
        revisa("volver a abrir el guardado", js("T.escenas.length") == n and js("D.tema.nombre") == "Prueba uno", js("[T.escenas.length, D.tema.nombre]"))
        js("fetch('/api/estudio').then((r) => r.json()).then((d) => { d.arreglo.regiones.splice(3, 1); return fetch('/api/estudio', {method: 'POST', body: JSON.stringify({arreglo: d.arreglo})}); }).then((r) => r.json())")
        pg.reload()
        pg.wait_for_selector("#hoja[open]")
        pg.click("text=Seguir con esto")
        quieto()
        revisa("cambiado en el Estudio de siempre: avisa y se puede seguir con esto", js("fetch('/api/obra').then((r) => r.json()).then((d) => d.ajena)") is False)
        ms = js("(async () => { const t = []; for (let i = 0; i < 6; i++) { U.sel = null; pon('dens', 40 + i * 9); const a = performance.now(); await enviar(); t.push(Math.round(performance.now() - a)); } return t; })()")
        print(f"      de mover un control a tener las notas: {ms} ms aquí")

        # El tamaño de un teléfono
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(400)
        revisa("sin desbordar en el teléfono", js("document.documentElement.scrollWidth") <= 391, js("document.documentElement.scrollWidth"))
        pg.set_viewport_size({"width": 1600, "height": 1000})
        if len(sys.argv) > 1:
            pg.wait_for_timeout(400)
            pg.screenshot(path=sys.argv[1])
        b.close()
    revisa("sin errores de la página", not errores, errores[:5])
    print(f"\n{len(fallas)} fallas" if fallas else "\nTodo bien")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
