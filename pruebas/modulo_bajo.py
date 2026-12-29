"""El módulo del bajo en «Una pantalla»: cierra cada frase de la escena, se ven sus alturas y sus controles suenan.

  python3 -m pruebas.modulo_bajo [captura.png]
"""

import os
import shutil
import socket
import sys
import tempfile
import threading
from pathlib import Path

os.environ.setdefault("GOA_BEATS", str(Path(tempfile.mkdtemp()) / "beats.json"))

from goa import bajo
from goa.config import cargar, salidas
from goa.motor import Motor
from goa.web import Contexto, crear_servidor

from .app import PuertosFalsos, RAIZ


def main():
    fallas, errores = [], []

    def revisa(nombre, ok, detalle=""):
        print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:400]}"), flush=True)
        if not ok:
            fallas.append(nombre)

    x = bajo.expresion([(54, 42), (96, 24), (120, 6)], {"estilo": "zenon", "zenon": 1, "caida": 12, "bend_rango": 12, "arco": 1, "arco_alto": 7}, "S")
    revisa("la nota larga cae, la media hace arco, la corta queda quieta y todo vuelve a 0",
           min(v for t, v in x if t < 96) < -7000 and max(v for t, v in x if 96 <= t < 120) > 4000 and (96, 0) in x and x[-1] == (120, 0), x[-4:])
    revisa("sin caída ni arco no hay pitch bend", bajo.expresion([(54, 42)], {"estilo": "rolling"}, "S") == [])
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Falta playwright: se salta lo de la pantalla")
        return len(fallas)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    config, candado = cargar(ruta), threading.RLock()
    m = Motor(config, lambda *a: None)
    ctx = Contexto(m, PuertosFalsos(salidas(config)), candado, ruta, config)
    crear_servidor(ctx, puerto)
    m.start()
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1600, "height": 1100})
        pg.on("pageerror", lambda e: errores.append(str(e)))
        js = pg.evaluate

        def quieto():
            pg.wait_for_timeout(150)
            pg.wait_for_function("!enVuelo && !relojG && !pendiente", timeout=30000)
            pg.wait_for_timeout(50)

        def pone(control, comp=16, largo=16, **r):
            js("([c, comp, largo, r]) => { cambia(() => { const s = S(), q = Q(); largoEscena(s, largo); q.r.comp = comp; q.r.control = c; Object.assign(q.r, r); }); todo(); }", [control, comp, largo, r])
            quieto()

        compases = lambda: js("(() => { const o = {}; for (const [t, n, v, d] of V[`${U.esc}|bajo`].n) (o[Math.floor(t / 96)] = o[Math.floor(t / 96)] || []).push([t % 96, n]); return o; })()")   # noqa: E731
        cierran = lambda con, sin: [c + 1 for c in range(32) if con.get(str(c)) != sin.get(str(c))]   # noqa: E731
        pg.goto(f"http://127.0.0.1:{puerto}/pantalla")
        pg.click("text=Empezar un tema")
        pg.click("dialog >> text=Empezar")
        pg.wait_for_selector("#p-bajo")
        js("(() => { cambia(() => { T.escenas = T.escenas.slice(1, 2); largoEscena(T.escenas[0], 16); }); abre(T.escenas[0].id, 'pista'); })()")
        quieto()
        pg.click("#p-bajo")
        pg.click("#crea")
        quieto()
        base = {"aires": 0, "movimiento": 0}
        for nombre, comp, largo, motivo, espera in (("patrón de 16", 16, 16, 0, [4, 8, 12, 16]), ("patrón de 2", 2, 16, 0, [4, 8, 12, 16]), ("escena de 14", 0, 14, 0, [4, 8, 12, 14]), ("motivo de 1", 8, 16, 1, [4, 8, 12, 16])):
            pone(dict(base, remates=False), comp, largo, estilo="rolling", motivo=motivo, seed="S1")
            sin = compases()
            pone(base, comp, largo, estilo="rolling", motivo=motivo, seed="S1")
            con = cierran(compases(), sin)
            revisa(f"cierra cada frase y el último compás: {nombre}", con == espera, con)
        js("(() => { U.pag.bajo = 'idea'; todo(); })()")
        quieto()
        revisa("el módulo tiene su dibujo y sus grupos", js("!!document.getElementById('cv-modbajo') && ['Alturas', 'Remates del bajo', 'Variación', 'Notas largas y glide'].every((n) => document.querySelector('#abajo .cadena').innerText.includes(n))"), js("document.querySelector('#abajo').innerText.slice(0, 300)"))
        pinta = "(() => { const c = document.getElementById('cv-modbajo'); return c.toDataURL(); })()"
        a = js(pinta)
        caja = pg.locator("#cv-modbajo").bounding_box()
        pg.locator("#cv-modbajo").click(position={"x": 160, "y": 150})
        revisa("tocar el cierre de otra frase la muestra", js("U.frBajo") == 1 and js(pinta) != a, caja)
        plano = compases()
        pone(dict(base, ciclo=5), estilo="rolling", motivo=0, seed="S1")
        ciclo = compases()
        revisa("el ciclo cambia las alturas y no el ritmo", ciclo != plano and [t for t, _ in ciclo["0"]] == [t for t, _ in plano["0"]], ciclo["0"])
        if len(sys.argv) > 1:
            pone({"ciclo": 0, "sube": .4, "movimiento": .3, "remate_var": .5}, estilo="rolling", seed="S1")
            pg.locator("#cv-modbajo").scroll_into_view_if_needed()
            pg.screenshot(path=sys.argv[1])
            pg.locator("#abajo .cadena").evaluate("(e) => { e.scrollIntoView(false); e.parentElement.scrollTop = 9999; document.getElementById('abajo').scrollTop = 9999; }")
            pg.screenshot(path=sys.argv[1].replace(".png", "2.png"))
        manda = lambda: str(sorted((t, x) for t, xs in ctx.estudio.mensajes.items() for x in xs))   # noqa: E731
        pone({"zenon": 1, "caida": 12, "gate": .9}, estilo="zenon", seed="S1")
        revisa("la caída llega al pitch bend", "pitchwheel" in manda(), manda()[:200])
        pone({"porta": True, "porta_tiempo": 40}, estilo="rolling", seed="S1")
        revisa("el portamento manda CC 65 y CC 5", "65, 127" in manda() and "5, 40" in manda() and "pitchwheel" not in manda(), manda()[:200])
        curva = lambda f: next((max((len(v) for v in (p.get("auto") or {}).values()), default=0) for p in ctx.estudio.arreglo["pistas"] if p["id"] == f), 0)   # noqa: E731
        pone({"filtro": True, "filtro_ciclo": 16}, estilo="rolling", seed="S1")
        js("(() => { U.pag.bajo = 'idea'; todo(); })()")
        quieto()
        revisa("el filtro automático del bajo se ve y suena", js("document.querySelector('#abajo .cadena').innerText.includes('Golpe en cada nota')") and curva("bajo") > 30, curva("bajo"))
        pone({}, estilo="rolling", seed="S1")
        revisa("apagado no manda nada", curva("bajo") == 0, curva("bajo"))
        # El de las secuencias
        js("(() => { U.fila = 'sec0'; todo(); })()")
        quieto()
        if pg.locator("#crea").count():
            pg.click("#crea")
            quieto()
        sec = lambda: js("V[`${U.esc}|sec0`].n.map((n) => [n[0], n[1]])")   # noqa: E731

        def pone_sec(**c):
            js("(c) => { cambia(() => { const r = Q().r; r.seed = 'S1'; r.estilo = 'clasico'; r.comp = 2; r.control = {figura: 'pedal', ...c}; }); U.pag.sec = 'idea'; todo(); }", c)
            quieto()
        pone_sec()
        plano = sec()
        revisa("la secuencia tiene su módulo", js("!!$('cv-modbajo') && document.querySelector('#abajo .cadena').innerText.includes('Remate y resolución')"))
        pone_sec(cierre="corrida")
        c = sorted({t // 96 + 1 for t, n in sec() if [t, n] not in plano})
        revisa("la secuencia remata al final de cada frase con un patrón de 2", c == [4, 8, 12, 16], c)
        js("(() => { cambia(() => { const r = Q().r; r.estilo = 'psytrance'; r.comp = 0; r.control = {figura: 'melodia', lead_tipo: 'psy'}; }); todo(); })()")
        quieto()
        revisa("el lead abre su filtro y se puede apagar", curva("sec0") > 30 and js("document.querySelector('#abajo .cadena').innerText.includes('Abre el filtro solo')"), curva("sec0"))
        antes = curva("sec0")
        js("(() => { U.pag.sec = 'escribir'; todo(); })()")
        pg.click("text=Congelar")
        quieto()
        revisa("congelar el lead guarda su filtro", js("!!(Q().fijo || {}).filtro") and abs(curva("sec0") - antes) <= 2, [antes, curva("sec0")])
        js("cambia(() => { delete Q().fijo; })")
        pone_sec(escala_color="raga:hijaz")
        propia = sec()
        js("(() => { U.pag.sec = 'escribir'; todo(); })()")
        pg.click("text=Congelar")
        quieto()
        revisa("congelar una secuencia con escala propia no le cambia una nota", js("!!Q().fijo") and propia != plano and sec() == propia, [x for x in sec() if x not in propia][:4])
        js("cambia(() => { delete Q().fijo; })")
        # También con lo hecho a mano y con el bajo que conduce al acorde que viene
        js("(() => { U.fila = 'bajo'; U.pag.bajo = 'escribir'; todo(); })()")
        quieto()
        antes = js("V[`${U.esc}|bajo`].n.map((n) => [n[0], n[1]])")
        pg.click("text=Congelar")
        quieto()
        ahora = js("V[`${U.esc}|bajo`].n.map((n) => [n[0], n[1]])")
        revisa("congelar el bajo tampoco", antes == ahora, [x for x in ahora if x not in antes][:4])
        js("(() => { cambia(() => { delete Q().fijo; }); U.fila = 'sec0'; todo(); })()")
        quieto()
        pone_sec()
        js("(() => { U.pag.sec = 'frase'; todo(); })()")
        quieto()
        pg.click("#abajo label:has-text('Activo') input")
        quieto()
        revisa("activar «Fin de frase» no cambia una nota por sí solo", js("pistaDe().fin.activo") and sec() == plano, [x for x in sec() if x not in plano][:4])
        revisa("sin errores en la página", not errores, errores)
        b.close()
    print("Todo bien" if not fallas else f"{len(fallas)} fallas")
    return len(fallas)


if __name__ == "__main__":
    n = main()
    sys.stdout.flush()
    os._exit(1 if n else 0)
