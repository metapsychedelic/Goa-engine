"""Lo que se suma en «Una pantalla» (goa/web/pantalla-mas.js): tocar, perillas, librería, pinceles, armonizar, tarjetas,
fines, samples, pedal, delay, traer de otro tema y ajustes. En un navegador, con las máquinas simuladas.

  python3 -m pruebas.pantalla_mas        (necesita: pip install playwright && playwright install chromium)
"""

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

        def pagina(f, x):
            pg.click(f"#p-{f}")
            js("(U.sel = null, todo())")
            if x:
                pg.click(f"#pg-{x}")
            quieto()

        notas = lambda f: js(f"JSON.stringify((V[U.esc+'|{f}']||{{n:[]}}).n)")
        clip = lambda f: js(f"[...document.querySelectorAll('#abajo .bl')].map((x) => x.scrollWidth - x.clientWidth).filter((x) => x > 2)")

        # Librería de beats
        beats = [{"nombre": f"Beat {k}", "tipo": "beat", "energia": "media", "carriles": {"K": [110 if s % 4 == 0 else 0 for s in range(32)], "S": [100 if s % 8 == 4 else 0 for s in range(32)], "H": [80 if s % (k + 2) == 0 else 0 for s in range(32)], "P": [0] * 32}} for k in range(3)]
        beats.append({"nombre": "Fill A", "tipo": "fill", "energia": "alta", "desde": 24, "carriles": {"K": [0] * 32, "S": [0] * 24 + [120] * 8, "H": [0] * 32, "P": [0] * 32}})
        js("(b) => api('/api/estudio/beats/guardar', {beat: b[0]}).then(() => api('/api/estudio/beats/guardar', {beat: b[1]})).then(() => api('/api/estudio/beats/guardar', {beat: b[2]})).then(() => api('/api/estudio/beats/guardar', {beat: b[3]}))", beats)
        pagina("bat", "lib")
        pg.wait_for_selector("#li\\+")
        antes = notas("bat")
        pg.click("#li\\+")
        quieto()
        uno = notas("bat")
        pg.click("#li\\+")
        quieto()
        revisa("la librería pone un beat y ▶ prueba el siguiente", len({antes, uno, notas("bat")}) == 3 and js("!!Q().r.lib"), aviso_malo())
        foto("lib")
        js("Mas.ponLib(Mas.estado().LB.find((b) => b.tipo === 'fill'))")
        quieto()
        revisa("un fill va al final, en su tramo, y antes sigue el beat", js("(() => { const t = Q().tm[0], c = t.r.golpes.c.filter((n) => n[1] === 62); return t.b === S().compases * 16 && c.filter((n) => n[0] >= 144).length === 8 && t.r.golpes.c.some((n) => n[0] < 144); })()"), js("JSON.stringify(Q().tm)"))
        js("(U.sel = null, todo())")
        pg.click("#pg-groove")
        pg.click("#abajo button:has-text('Rolling') >> nth=0") if pg.query_selector("#abajo button:has-text('Rolling')") else js("Paneles.sonido('c', 65)")
        quieto()
        revisa("tocar el groove suelta el de la librería", js("!Q().r.lib"))

        # Las familias A a J: golpes exactos, capa de la MC-101 y el fill encima del beat que ya suena
        pagina("bat", "lib")
        js("(U.sel = null, Q().tm = [], todo())")
        mal = js("""(() => { const LB = Mas.estado().LB.filter((b) => b.origen === 'yantra'), N = {K: 60, S: 62, H: 64, P: 65}, r = {bat: cl(Q().r.bat)}, mal = []; r.bat.off = {c: [], m: []};
          for (const b of LB) { const g = conLib({bat: r.bat, lib: {...b, en: 'cm'}}, 4), clave = (l) => l.map((n) => n.slice(0, 3).join()).sort().join('|');
            const c = b.golpes.c.map(([t, k, v]) => [t, N[k], v]), d = (b.desde || 0) * 6, dos = (l) => [0, 192].flatMap((o) => l.filter((n) => !(o && b.parte === 'entrada' && n[1] === 49)).map(([t, k, v]) => [t + o, k, v]));
            const esC = b.desde != null ? c.filter((n) => n[0] >= d).map(([t, k, v]) => [t + 192, k, v]) : dos(c), ten = b.desde != null ? g.c.filter((n) => n[0] >= 192 + d) : g.c;
            if (clave(esC) !== clave(ten) || (b.desde == null && clave(dos(b.golpes.m)) !== clave(g.m)) || (b.desde != null && g.m.some((n) => n[0] >= 192 + d))) mal.push(b.id); }
          return LB.length === 320 ? mal : ['faltan']; })()""")
        revisa("los 320 beats de las familias suenan golpe a golpe como la librería", mal == [], mal)
        js("(FI_ => { const b = Mas.estado().LB.find((x) => x.id === 'y-climax-F01'); Mas.ponLib(b); })()")
        quieto()
        revisa("lo apagado sigue apagado y ofrece prenderlo", js("!!$('li-m')") or js("Q().r.lib.golpes.m.every((n) => !Q().r.bat.off.m.includes(n[1]))"), aviso_malo())
        js("Mas.ponLib(Mas.estado().LB.find((x) => x.id === 'y-climax-A01'))")
        quieto()
        antes = js("Q().r.golpes.m.filter((n) => n[1] === 51).length")
        pg.click("#li-m")
        quieto()
        revisa("prender el ride lo hace sonar sin soltar el beat", antes == 0 and js("Q().r.golpes.m.some((n) => n[1] === 51) && Q().r.lib.parte === 'climax'"), aviso_malo())
        foto("familias")
        base = js("JSON.stringify(Q().r.golpes.c.filter((n) => n[0] < 144).map((n) => n.slice(0, 3)))")
        js("Mas.ponLib(Mas.estado().LB.find((x) => x.id === 'y-fill-A03'))")
        quieto()
        revisa("el fill entra encima del beat puesto, no del de la seed", js("JSON.stringify(Q().tm[0].r.golpes.c.filter((n) => n[0] < 144).map((n) => n.slice(0, 3)))") == base, aviso_malo())
        revisa("y sus fusas llegan a lo que suena", js("(() => { const fin = S().compases * 96, k = V[U.esc+'|bat'].n.filter((n) => n[1] === 60 && n[0] >= fin - 48).map((n) => n[0] - fin + 48); return JSON.stringify(k); })()") == "[24,30,36,39,42,45]",
               js("JSON.stringify(V[U.esc+'|bat'].n.filter((n) => n[1] === 60 && n[0] >= S().compases * 96 - 48))"))
        js("Mas.ponLib(Mas.estado().LB.find((x) => x.id === 'y-fill-A05'))")
        quieto()
        revisa("al probar otro fill el beat de abajo sigue siendo el mismo", js("JSON.stringify(Q().tm[0].r.golpes.c.filter((n) => n[0] < 144).map((n) => n.slice(0, 3)))") == base, aviso_malo())
        pg.select_option("#abajo select >> nth=0", label="H · Mantra")
        quieto()
        revisa("filtrar por familia", js("[...document.querySelectorAll('#abajo .lista span')].length === 24 && [...document.querySelectorAll('#abajo .lista span')].every((x) => x.textContent.startsWith('H · '))"))
        foto("familia_h")
        # Puras de fábrica: los remates y fills los pone Yantra
        puro = "(g) => ['c', 'm'].every((d) => { const f = (a) => g[d].filter((n) => (n[0] % 192 >= 96) === a).map((n) => n[0] % 96 + '.' + n[1]).sort().join(); return f(false) === f(true) && !g[d].some((n) => n[1] === 49); })"
        js("(cambia(() => { Q().tm = []; delete Q().r.lib; componBat(Q()); }), U.sel = null, Mas.ponLib(Mas.estado().LB.find((x) => x.id === 'y-principal-H05')))")
        quieto()
        revisa("un beat de las familias suena sin remate", js(f"({puro})(Q().r.golpes)"), aviso_malo())
        revisa("sin fills ni entradas a la vista", js("![...document.querySelectorAll('#abajo .lista span')].some((x) => /Fill|Entrada/.test(x.textContent))"))
        pg.locator("#abajo").get_by_text("Con remates").click()
        quieto()
        revisa("«Con remates» los trae de vuelta", js("[...document.querySelectorAll('#abajo .lista span')].length === 32"), aviso_malo())
        js("Mas.ponLib(Mas.estado().LB.find((x) => x.id === 'y-principal-H05'))")
        quieto()
        revisa("y el beat vuelve a traer el suyo", not js(f"({puro})(Q().r.golpes)"), aviso_malo())
        pg.locator("#abajo").get_by_text("Con remates").click()
        quieto()
        pg.click("#li-p")
        quieto()
        revisa("a uno ya puesto se le puede sacar", js(f"({puro})(Q().r.golpes) && !$('li-p')"), aviso_malo())
        js("(cambia(() => { Q().tm = []; delete Q().r.lib; componBat(Q()); }), U.sel = null, todo())")
        quieto()

        # Deja sonar: un golpe largo calla a los que siguen en ese sonido
        js("cambia(() => { const n = NE.filter((x) => x.s === 60 && !x.rep).sort((a, b) => a.t - b.t)[0]; const z = trozoEn(n.t); z.ed[n.id] = Object.assign(valorEd(n), {ds: 16}); })")
        quieto()
        revisa("«deja sonar» calla ese sonido mientras dura", js("(() => { const k = V[U.esc+'|bat'].n.filter((n) => n[1] === 60).map((n) => n[0]); return !k.some((t) => t > k[0] && t < k[0] + 96); })()"))

        # Curvas de la batería (la MC-101)
        js("(U.cc = 'm:74', U.carril = 'curva', cambia(() => { curvas()['m:74'] = [[0, 10], [384, 120]]; }))")
        quieto()
        pistas = lambda: {p["id"]: p for p in ctx.estudio.arreglo["pistas"]}
        mc = js("FI('bat').m")
        revisa("la batería también tiene curvas, por máquina", bool(pistas()[mc].get("auto", {}).get("74")))

        # Pinceles, variaciones, armonizar
        pagina("sec0", "variar")
        antes = notas("sec0")
        pg.click("#abajo button:has-text('Menos notas')")
        quieto()
        menos = notas("sec0")
        revisa("el pincel quita notas y queda como hecho a mano", len(menos) < len(antes) and js("manos(Q())") > 0, aviso_malo())
        pg.click("#undo")
        quieto()
        revisa("y se deshace", notas("sec0") == antes)
        js("(U.sel = [1, 1], todo())")
        pg.click("#abajo button:has-text('Mutar') >> nth=-1") if False else js("Mas.pincel('acentos', {})")
        pg.wait_for_timeout(300)
        quieto()
        dif = js("(a) => { const b = V[U.esc+'|sec0'].n, x = JSON.parse(a); const k = (n) => n.join(); const s = new Set(x.map(k)); return b.filter((n) => !s.has(k(n))).map((n) => Math.floor(n[0] / 96)); }", antes)
        revisa("en los compases elegidos toca solo esos (y sus repeticiones)", dif and all(c % 8 == 1 for c in dif), dif)
        js("(U.sel = null, todo())")
        pg.click("#va")
        pg.wait_for_selector("#mu0")
        n = pg.locator(".cand").count()
        pg.click("#mu0")
        quieto()
        revisa("variaciones del motivo", n >= 4 and js("!!Q().fijo"))
        pg.click("#ar")
        pg.wait_for_selector("#ar0")
        otra = js("$('ar-p').value")
        a0 = notas(otra)
        pg.click("#ar3")
        quieto()
        pg.wait_for_timeout(200)
        revisa("armonizar deja una voz en otra pista", notas(otra) != a0 and js(f"!!Q(S(), '{otra}').fijo"), aviso_malo())
        foto("mutar")
        a0 = notas("sec0")
        pg.click("#tj\\+")
        quieto()
        js("cambia(() => { Q().tarjetas[0].params = {notas: 1, ritmo: .6}; })")
        quieto()
        a1 = notas("sec0")
        js("cambia(() => { Q().tarjetas[0].on = false; })")
        quieto()
        revisa("una tarjeta varía sin tocar la secuencia, y se apaga", a1 != a0 and notas("sec0") == a0, (a1 != a0, js("JSON.stringify(Q().tarjetas)"), js("[Q().r.motivo, S().compases]"), aviso_malo()))
        foto("tarjetas")

        # Fin de frase distinto en un punto
        pagina("bajo", "frase")
        js("cambia(() => { pistaDe().fin = {activo: true, seed: 'F1', frase: 4, donde: 'frase', remate: true, var: .8, resolver: 'tonica', llegada: 'octava', zona: 8, usada: true}; Q().r.control = {...Q().r.control, remates: false}; })")   # con sus remates propios, la capa no toca el cierre
        quieto()
        a0 = js("V[U.esc+'|bajo'].n")
        js("(U.fin = 8, todo())")
        pg.select_option("#c-pista-Ahí", "sin")
        quieto()
        a1 = js("V[U.esc+'|bajo'].n")
        d = [x for x in a1 if x not in a0]
        revisa("un fin de frase se puede apagar en un solo punto", bool(d) and all(7 * 96 - 1 <= x[0] < 8 * 96 for x in d), d[:4])
        foto("fin")
        js("cambia(() => { const e = T.escenas[0]; e.compases += 4; })")
        quieto()
        ini = js("inicio() + 8")
        revisa("y sigue a su escena si cambia lo de antes", f"bajo@{ini * 96}" in ctx.estudio.arreglo["fines"], ctx.estudio.arreglo["fines"])

        # Tocar desde el teclado
        pagina("sec1", "escribir")
        js("(U.grabaN = 1, U.br[U.esc] = [0, 1], todo())")
        pg.click("#te-rec")
        pg.wait_for_function("Mas.estado().TE && Mas.estado().TE.estado === 'grabando'", timeout=15000)
        for tecla in (60, 63, 65):
            with candado:
                motor.tocado_est.tecla_on(ctx.estudio, tecla, 100, motor._enviar_crudo)
            time.sleep(0.12)
            with candado:
                motor.tocado_est.tecla_off(ctx.estudio, tecla, motor._enviar_crudo)
            time.sleep(0.1)
        pg.wait_for_function("(Q().tocado || {golpes: []}).golpes.length === 3 && Q().fijo && Q().fijo.compases === 1", timeout=15000)
        quieto()
        revisa("lo tocado en la MicroFreak queda como notas de la pista", js("V[U.esc+'|sec1'].n.length") == 3 * js("S().compases"), js("V[U.esc+'|sec1'].n.length"))
        a0 = notas("sec1")
        pg.click("#abajo button:has-text('Otra seed')")
        pg.wait_for_timeout(500)
        quieto()
        a1 = notas("sec1")
        revisa("otra seed: otras notas, el mismo ritmo", a0 != a1 and js("([a, b]) => JSON.stringify(JSON.parse(a).map((n) => n[0])) === JSON.stringify(JSON.parse(b).map((n) => n[0]))", [a0, a1]))
        foto("tocar")
        pg.click("#te-on")

        # Grabar perillas y aprender
        pagina("sec0", "sonido")
        sal, canal = pistas()["sec0"]["salida"], pistas()["sec0"]["canal"]
        js("(U.br[U.esc] = [0, 1], ponLoop(true))")
        pg.click("#k-rec2")
        pg.wait_for_function("Mas.estado().RE.on")
        for v in range(20, 110, 6):
            with candado:
                ctx.estudio.recibir(f"{sal} MIDI 1", canal, 74, v)
            time.sleep(0.06)
        js("Mas.perilla()")
        pg.wait_for_function("!Mas.estado().RE.on && (Q().cu['74'] || []).length > 5", timeout=8000)
        quieto()
        revisa("mover una perilla queda como curva de la escena", js("Q().cu['74'].length") > 5)
        js("cambia(() => { Q().r.dens = 90; })")
        quieto()
        revisa("y sigue ahí al guardar otra cosa", len(pistas()["sec0"]["auto"].get("74") or []) > 5)
        pg.click("#undo")
        quieto()
        pg.click("#undo")
        quieto()
        revisa("se deshace como todo lo demás", js("!(Q().cu['74'] || []).length"), js("JSON.stringify([Q().cu, Q().r.dens, typeof atras === 'undefined' ? null : atras.length])"))
        pg.click("#k-apr")
        pg.wait_for_timeout(500)
        with candado:
            ctx.estudio.recibir("nanoKONTROL2", 1, 16, 64)
        pg.wait_for_function("D.aprender.length === 1", timeout=5000)
        quieto()
        revisa("una perilla cualquiera queda asignada", js("D.aprender[0].cc") == 16)
        foto("curvas")
        js("cambia(() => { D.aprender = []; })")
        quieto()
        revisa("y se quita", ctx.estudio.arreglo["aprender"] == [])

        # Reversa antes del uno
        js("cambia(() => { const s = S(); s.bl = s.bl.filter((x) => x.k !== 'tr'); const x = Paneles.bloqueNuevo('tr', s.compases * 16 - 16, s.compases * 16, s); Object.assign(x.d, {sil: 8, cola: {t: 'reversa', pista: FI('bat').c, nota: 65}}); poneB(s, x); U.que = 'bloque'; U.bl = x.id; })")
        quieto()
        foto("reversa")
        revisa("un sample en reversa llena el silencio hasta el uno", js("V[U.esc+'|bat'].n.some((n) => n[1] === 65 && n[0] === (S().compases * 16 - 8) * 6 && n[3] === 48)"), js("JSON.stringify(V[U.esc+'|bat'].n.slice(-6))"))

        # Pedal, delay, samples
        js("(U.que = 'tema', todo())")
        pg.wait_for_function("(Controles.listaDe('/api/stomp').sets || []).length > 2")
        pg.wait_for_timeout(200)
        foto("tema")
        op = "c-tema-Efectos"
        pg.select_option(f"#{op}", index=3)
        quieto()
        js("cambia(() => { S().stomp = {modo: 'patch', patch: 7}; })")
        quieto()
        pedidos = set()
        for _ in range(8):
            x = ctx.estudio.pedal() or {}
            pedidos.add((x.get("modo"), x.get("patch")))
            time.sleep(0.05)
        revisa("el pedal sigue a la escena que suena, y el tema tiene el suyo", pedidos == {("patch", 7)} and (ctx.estudio.arreglo["tema"].get("stomp") or {}).get("modo") == "cadena", (pedidos, ctx.estudio.arreglo["tema"].get("stomp")))
        js("(sumar.push('samples'), cambia(() => {}))")
        pg.wait_for_selector("#p-samples")
        pg.click("#p-samples")
        pg.click("#crea")
        quieto()
        pg.click("#pg-sonidos")
        pg.wait_for_selector("#sl\\+")
        pg.click("#sl\\+")
        quieto()
        foto("samples")
        revisa("una pista de samples con su carril", js("carriles().length") == 1 and len(pistas()["samples"]["slots"]) == 1)

        # Traer de otro tema
        js("api('/api/estudio/tema/guardar', {nombre: 'Otro tema'})")
        pg.wait_for_timeout(600)
        js("cargar()")
        pg.wait_for_timeout(600)
        pagina("sec0", "idea")
        a0 = notas("sec0")
        pg.click("text=Traer de otro tema")
        pg.click("dialog >> text=Ver >> nth=0")
        pg.wait_for_selector("dialog >> text=Volver")
        foto("traer")
        pg.click("dialog .lista button >> nth=-1")
        quieto()
        revisa("traer una secuencia de otro tema", notas("sec0") != a0 and js("Q().hist.length") >= 1, aviso_malo())

        # Ajustes
        pg.click("#b-aj")
        pg.wait_for_selector("#aj input[type=range]")
        foto("ajustes")
        js("(() => { const i = document.querySelector('#aj input[type=range]'); i.value = 6.5; i.onchange(); })()")
        pg.wait_for_timeout(300)
        revisa("el ajuste de tiempos por máquina se guarda", 6.5 in js("api('/api/tiempos')")["ajuste"].values())
        for x in ("circuit", "midis", "delay"):
            pg.click(f"#aj-{x}")
            pg.wait_for_timeout(400)
        pg.click("#aj-todo")
        pg.wait_for_timeout(1800)
        fr = pg.frames[-1]
        revisa("los ajustes de siempre se abren ahí mismo", fr.evaluate("!document.getElementById('v-ajustes').hidden"))
        foto("ajustes2")
        pg.keyboard.press("Escape")
        revisa("sin errores en la página", not errores, errores)
        b.close()
    print("Todo bien" if not fallas else f"Fallas: {fallas}")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
