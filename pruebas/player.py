"""El player del celular (/vivo) en un teléfono simulado, con la Circuit simulada.

  python3 -m pruebas.player [captura.png]
"""

import json
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from goa import obra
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
            time.sleep(60 / 200 / 24)
            with candado:
                motor.reloj()
    fallas, errores = [], []

    def revisa(nombre, ok, detalle=""):
        print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:400]}"))
        if not ok:
            fallas.append(nombre)

    def pide(r, datos=None):
        q = urllib.request.Request(f"http://127.0.0.1:{puerto}{r}", data=None if datos is None else json.dumps(datos).encode(), headers={"Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(q, timeout=30))
    R = obra.receta_nueva
    for nombre, semilla in (("Portal", "1"), ("Olas", "2"), ("Ritual", "3")):
        pide("/api/obra/crear", {"de": "nuevo", "tema": {"nombre": nombre, "bpm": 142, "tonica": "F", "escala": "frigio"}, "forma": [{"nombre": n, "compases": c, "tipo": "", "energia": x} for n, c, x in (("Intro", 4, .2), ("Groove", 8, .6), ("Clímax", 8, .95), ("Outro", 4, .2))]})
        o = pide("/api/obra")
        o["obra"]["secs"] = {"sec0": {"r": R("sec", "rolling", seed=semilla)}, "bajo": {"r": R("bajo", "rolling", seed=semilla)}, "pads": {"r": R("pads", seed=semilla)}, "sec1": {"r": R("sec", "acido", seed=semilla)},
                             "bat": {"r": {**R("bat"), "golpes": {"c": [[t, 60, 110, 3] for t in range(0, 768, 24)] + [[t, 62, 100, 3] for t in range(24, 768, 48)], "m": [[t, 42, 80, 3] for t in range(12, 768, 24)]}}}}
        for i, e in enumerate(o["obra"]["escenas"]):
            e["q"] = {k: k for k in (("pads", "sec0") if i in (0, 3) else ("sec0", "sec1", "bajo", "pads", "bat"))}
        pide("/api/obra", {"obra": o["obra"], "rev": o["rev"]})
        pide("/api/estudio/tema/guardar", {})
    with sync_playwright() as p:
        b = p.chromium.launch()
        c = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True, user_agent="Mozilla/5.0 (Linux; Android 14; Pixel) AppleWebKit Chrome/120 Mobile Safari")
        pg = c.new_page()
        pg.on("pageerror", lambda e: errores.append(str(e)))
        pg.on("dialog", lambda d: d.accept())
        js = pg.evaluate
        pg.goto(f"http://127.0.0.1:{puerto}/")
        pg.wait_for_selector(".v-proyectos > div")
        revisa("el celular abre en el player", pg.url.endswith("/vivo"), pg.url)
        revisa("lo guardado en el Estudio aparece solo", sorted(js("V.disponibles.map((d) => d.nombre)")) == ["Olas", "Portal", "Ritual"], js("V.disponibles"))
        for n in ("Portal", "Ritual"):
            pg.click(f"[aria-label='Agregar {n} al setlist']")
            pg.wait_for_timeout(200)
        revisa("armar el setlist", js("V.setlist.map((x) => x.archivo)") == ["Portal", "Ritual"])
        pg.click("[aria-label='Tocar Portal']")
        pg.wait_for_function("lineaDe() && V.estado.activo")
        threading.Thread(target=reloj, daemon=True).start()
        try:
            pg.wait_for_function("V.estado.corriendo && V.estado.compas > 1", timeout=9000)
        except Exception:
            print(js("JSON.stringify(V.estado)"), motor.tick, motor.corriendo, ctx.vivo.corriendo)
            raise
        pg.wait_for_timeout(300)
        pix = js("(() => { const c = $('v-lienzo'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, s = new Set(); for (let i = 0; i < d.length; i += 4) s.add(d[i] >> 4 << 8 | d[i + 1] >> 4 << 4 | d[i + 2] >> 4); return s.size; })()")
        revisa("toca, con su línea de tiempo dibujada", js("V.estado.idx") == 0 and pix > 25, (js("V.estado"), pix))
        x0 = js("V.estado.compas")
        pg.wait_for_timeout(1200)
        revisa("el cursor avanza", js("V.estado.compas") > x0)
        r = pg.locator("#v-lienzo").bounding_box()
        pg.click("[data-cuando='compas']", force=True) if pg.locator("[data-cuando='compas']").is_visible() else js("document.querySelector(\"[data-cuando='compas']\").click()")
        pg.touchscreen.tap(r["x"] + r["width"] * 0.6, r["y"] + 60)
        pg.wait_for_function("V.estado.parte === 2", timeout=8000)
        revisa("tocar una parte salta a ella", js("V.estado.compas") >= 12)
        antes = js("JSON.stringify(V.setlist)")
        pg.touchscreen.tap(r["x"] + r["width"] * 0.9, r["y"] + 60)
        js("V.cuando = 'no'")
        pg.wait_for_function("V.estado.parte === 3", timeout=8000)
        pg.touchscreen.tap(r["x"] + 10, r["y"] + 60)
        pg.wait_for_timeout(500)
        revisa("con «solo mirar» no salta, y nada se edita", js("V.estado.salto") is None and js("JSON.stringify(V.setlist)") == antes)
        if len(sys.argv) > 1:
            pg.screenshot(path=sys.argv[1], full_page=True)
        pg.click("#v-siguiente")
        pg.wait_for_function("V.estado.estado === 'puente'", timeout=15000)
        pg.wait_for_function("V.estado.idx === 1 && V.estado.estado === 'tema'", timeout=25000)
        revisa("pasa al siguiente con su puente", js("V.tema.nombre") == "Ritual")
        pg.click("[aria-label='Tocar Olas']")
        pg.wait_for_function("V.tema.nombre === 'Olas'", timeout=8000)
        pg.wait_for_function("V.estado.parte === 3", timeout=60000)
        pg.wait_for_function("V.estado.parte === 0", timeout=20000)
        revisa("un proyecto fuera del setlist se repite solo", js("V.tema.nombre") == "Olas")
        pg.click("#v-modo")
        pg.wait_for_timeout(400)
        revisa("parar", not js("V.estado.activo"))
        revisa("sin desbordar", js("document.documentElement.scrollWidth") <= 390)
        pg.goto(f"http://127.0.0.1:{puerto}/?app")
        pg.wait_for_timeout(500)
        revisa("la app de siempre sigue en /?app", "vivo" not in pg.url and pg.title() != "Yantra · player", pg.title())
        pc = b.new_page()
        pc.goto(f"http://127.0.0.1:{puerto}/")
        revisa("en el PC no cambia", not pc.url.endswith("/vivo"))
        b.close()
    revisa("sin errores", not errores, errores[:3])
    print(f"\n{len(fallas)} fallas" if fallas else "\nTodo bien")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
