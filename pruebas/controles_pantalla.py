"""Todos los controles de «Una pantalla», página por página: mueve cada uno y mira TODO lo que el reproductor va a mandar
(notas, filtros, curvas, patches, samples), no solo las notas. El que no cambia nada es un adorno y sale en la lista.

  python3 -m pruebas.controles_pantalla [carpeta para capturas]      SOLO=tr,mz… para algunas páginas
"""

import hashlib
import json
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

SEL = "#abajo .cadena select, #abajo .cadena input, #abajo .cadena button"
# Lo que no cambia notas porque es otra cosa: grabar, oír, navegar, guardar.
NUNCA = ("Otra secuencia aquí", "Grabar perillas", "● Grabar", "Aprender", "Que mueva", "Al grabar", "Solo estas", "Oírlo", "› Oír ", "Cómo se hablan", "Buscar voces", "▶", "Dibujar", "Sumar archivos", "Filtrar", "Guardar", "Prender las teclas", "andado", "Medir", "Probar", "Volver", "Copiar", "Pegar", "Loop aquí", "Ver variaciones", "Formación", "Secciones", "Las vacías", "+ Versión", "Versiones › A", "Congelar", "Lo que hay en este cambio", "Directa", "Mutar lo que suena", "Hacia dónde", "Ocho", "Escribir sobre", "Cómo suenan tus teclas", "› Graba ", "Matriz", "Sonido › Cuál", "Otra idea solo")
CAMPOS = ("eventos", "mensajes", "autos", "curvas_mod", "dac", "reposos", "filtro_claves")


def huella(ctx):
    """Lo que sale por MIDI del tema entero."""
    e = ctx.estudio
    a = e.arreglo
    x = [sorted((str(k), sorted(map(str, v)) if isinstance(v, (list, tuple)) else str(v)) for k, v in (getattr(e, c, None) or {}).items()) if isinstance(getattr(e, c, None), dict)
         else str(getattr(e, c, None)) for c in CAMPOS]
    x.append([str(p.get("fx")) + str(p.get("delay")) + str(p.get("stomp")) + str(p.get("tipo")) for p in a.get("partes") or []])
    x.append(str({k: v for k, v in (a.get("tema") or {}).items() if k != "nombre"}))
    x.append([str((p.get("salida"), p.get("canal"), p.get("nivel"), p.get("samples"), [(f["nota"], f["papel"], f["nombre"]) for f in p.get("filas") or []])) for p in a.get("pistas") or []])
    return hashlib.md5(json.dumps(x, default=str).encode()).hexdigest()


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
    config, candado = cargar(ruta), threading.RLock()
    m = Motor(config, lambda *a: None)
    ctx = Contexto(m, PuertosFalsos(salidas(config)), candado, ruta, config)
    crear_servidor(ctx, puerto)
    m.start()
    fotos, errores, fallas = Path(sys.argv[1]) if len(sys.argv) > 1 else None, [], []
    solo = [x for x in os.environ.get("SOLO", "").split(",") if x]

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1600, "height": 1000})
        pg.on("pageerror", lambda e: errores.append(str(e)))
        js = pg.evaluate
        pg.set_default_timeout(6000)

        def quieto():
            pg.wait_for_timeout(110)
            pg.wait_for_function("!enVuelo && !relojG && !pendiente && (!Q() || FI().tipo === 'looper' || (F && F.escena === U.esc && F.fila === U.fila))", timeout=20000)
            pg.wait_for_timeout(30)

        pg.goto(f"http://127.0.0.1:{puerto}/pantalla")
        pg.click("text=Empezar un tema")
        pg.click("dialog >> text=Empezar")
        pg.wait_for_selector("#p-sec0")
        # Un tema corto: dos escenas de 16, con todo puesto
        js("(() => { cambia(() => { T.escenas = T.escenas.slice(1, 3); T.escenas.forEach((e) => largoEscena(e, 16)); }); abre(T.escenas[0].id, 'pista'); })()")
        quieto()
        for e in (0, 1):
            js(f"abre(T.escenas[{e}].id, 'pista')")
            quieto()
            for f in ("bat", "sec0", "sec1", "bajo", "pads"):
                pg.click(f"#p-{f}")
                pg.click("#crea")
                quieto()
        js("abre(T.escenas[0].id, 'pista')")
        quieto()
        cuantos_total = 0
        BOTON = {x['n'] for x in json.loads((RAIZ / 'pruebas' / 'controles_pantalla.json').read_text()) if x.get('soloboton')}      # sin filas, su menú de máquina no mueve nada

        def audita(nom, prepara, exc=(), tarjetas=()):
            nonlocal cuantos_total
            if solo and not any(nom.startswith(x) for x in solo):
                return
            js("window.__T = JSON.stringify({T, D: {tema: D.tema, pistas: D.pistas, fb: D.fb}})")

            def vuelve():
                js("(() => { const o = JSON.parse(window.__T); cambia(() => { T = o.T; D.fb = o.D.fb; Object.assign(D.tema, o.D.tema); D.pistas.forEach((p, i) => { for (const k of Object.keys(p)) if (!(k in o.D.pistas[i])) delete p[k]; Object.assign(p, o.D.pistas[i]); }); }); })()")
                js("document.querySelectorAll('dialog').forEach((d) => d.open && d.close()); U.son = ''; U.b0 = 0")
                js(prepara)
                quieto()
            vuelve()
            if fotos:
                pg.screenshot(path=str(fotos / f"{nom}.png"))
            muertos, n, rotos = [], 0, []
            if nom[:3] in ("tr_", "mz_") or nom == "vo":      # el bloque mismo: quitarlo tiene que cambiar lo que suena
                con = huella(ctx)
                js("cambia(() => { S().bl = []; })")
                quieto()
                if huella(ctx) == con and nom != "vo":
                    muertos.append("EL BLOQUE ENTERO")
                vuelve()
            for i in range(pg.locator(SEL).count()):
                try:
                    vuelve()
                    h = pg.locator(SEL).nth(i)
                    rot = h.evaluate("(h) => ((h.closest('.bl') || {textContent: ''}).querySelector?.('h4')?.textContent || '').slice(0, 26) + ' › ' + (h.closest('.fi') ? h.closest('.fi').querySelector('span').textContent + ' ' : '') + (h.tagName === 'SELECT' ? '' : (h.ariaLabel || h.textContent || h.title || '').slice(0, 40))")
                    if any(x in rot for x in NUNCA) or rot.startswith('○ ') and not rot.split(' › ')[1].startswith('○') or any(x in rot for x in exc) or (tarjetas and not any(x in rot for x in tarjetas)) or h.is_disabled() or not h.is_visible() or (nom in BOTON and h.evaluate('(h) => h.tagName') == 'SELECT'):
                        continue
                    tag, v0 = h.evaluate("(h) => h.tagName + (h.type || '')"), huella(ctx)
                    n += 1
                    vivo = False
                    if tag.startswith("SELECT"):
                        quietas = []
                        ops = h.evaluate("(h) => [...h.options].filter((o) => !o.selected).map((o) => [o.value, o.textContent])")
                        for o, tx in ops[:24]:
                            vuelve()
                            pg.locator(SEL).nth(i).select_option(o)
                            quieto()
                            if huella(ctx) != v0:
                                vivo = True
                            else:
                                quietas.append(tx)
                        if vivo and quietas:
                            rotos.append(f"{rot}: {quietas}")
                    elif tag == "INPUTcheckbox" or tag.startswith("BUTTON"):
                        h.click()
                        quieto()
                        vivo = huella(ctx) != v0
                    elif tag == "INPUTrange":
                        for x in ("min", "max"):
                            pg.locator(SEL).nth(i).evaluate(f"(h) => {{ h.value = h.{x}; h.oninput && h.oninput({{target: h}}); h.onchange({{target: h}}); }}")
                            quieto()
                            vivo = vivo or huella(ctx) != v0
                    elif tag == "INPUTnumber":
                        h.evaluate("(h) => { h.value = +h.value >= +h.max ? +h.min : Math.min(+h.max, +h.value + 3); h.onchange({target: h}); }")
                        quieto()
                        vivo = huella(ctx) != v0
                    else:
                        continue
                    if not vivo:
                        muertos.append(rot)
                except Exception as ex:   # noqa: BLE001
                    muertos.append(f"[{i}] {str(ex)[:120]}")
            cuantos_total += n
            print(("OK    " if not muertos else "FALLA ") + f"{nom}: {n} controles", flush=True)
            for x in muertos:
                print("        sin efecto:", x, flush=True)
            for x in rotos:
                print("        opciones iguales:", x[:400], flush=True)
            if muertos:
                fallas.append(nom)
            vuelve()

        PAG = json.loads((RAIZ / "pruebas" / "controles_pantalla.json").read_text())
        for x in PAG:
            audita(x["n"], x["js"], tuple(x.get("exc", ())), tuple(x.get("tarjetas", ())))
        print(f"      {cuantos_total} controles movidos")

        def revisa(nombre, ok, detalle=""):
            print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:400]}"))
            if not ok:
                fallas.append(nombre)

        def toca(salida, canal, tipo=None):
            """[(pulso, nota o cc, valor)] que salen por ahí."""
            if tipo:
                return sorted((t, x[3], x[4]) for t, l in ctx.estudio.mensajes.items() for x in l if x[0] == salida and x[1] == tipo and x[2] == canal - 1)
            return sorted((t, x[2], x[3]) for t, l in ctx.estudio.eventos.items() for x in l if x[0] == salida and x[1] == canal - 1)

        if not solo or "final" in solo:
            js("(() => { document.querySelectorAll('dialog').forEach((d) => d.open && d.close()); U.esc = T.escenas[0].id; U.sel = null; })()")
            uno = js("T.escenas[0].compases") * 96
            kit = js("(() => { const p = D.pistas.find((x) => x.tipo === 'kit'); return [p.salida, p.canal]; })()")
            for r in ("redoble_crash", "corte_seco", "rise_largo", "drop", "respiro"):
                js(f"(() => {{ const s = S(); cambia(() => {{ s.bl = []; Paneles.rapida('{r}'); }}); }})()")
                quieto()
                enuno = [n for t, n, _v in toca(*kit) if t == uno]
                revisa(f"{r}: en el uno suena el crash" if r != "respiro" else "respiro: sin crash", (49 in enuno) == (r != "respiro"), enuno)
            js("(() => { cambia(() => Paneles.rapida('redoble_crash')); const x = alFinal(S()).find((y) => y.k === 'tr'); U.que = 'bloque'; U.bl = x.id; todo(); })()")
            quieto()
            pg.click("#mide")
            pg.wait_for_selector("#propone")
            v0 = huella(ctx)
            pg.click("#propone")
            quieto()
            revisa("medir el salto y proponer un puente", huella(ctx) != v0 or js("BL().d.receta") == "redoble_crash", js("BL().d"))
            # Dos cambios seguidos sobre la pista, con un guardado entre medio: los dos valen
            js("(() => { cambia(() => { S().bl = []; }); U.que = 'pista'; U.fila = 'sec0'; U.pag.sec = 'toque'; todo(); })()")
            quieto()
            for v in (50, 90):
                pg.locator("#c-pista-Nivel").evaluate(f"(h) => {{ h.value = {v}; h.onchange({{target: h}}); }}")
                quieto()
                revisa(f"el nivel llega a la pista ({v})", next(p["nivel"] for p in ctx.estudio.arreglo["pistas"] if p["id"] == "sec0") == v)
            js("(() => { cambia(() => { const p = pistaDe(FI()); p.salida = 'CH345'; p.canal = 5; p.mod = {maquina: 'microfreak', filas: []}; Q().r.filtro = 90; }); })()")
            quieto()
            ccs = {x[1] for t, l in ctx.estudio.autos.items() for x in l if x[0] == "sec0"}
            revisa("detrás del dongle, el filtro usa el control de la máquina que dijiste", ccs == {23}, ccs)
        if errores:
            fallas.append("errores")
            print("FALLA sin errores en la página", errores[:5])
        b.close()
    print("Todo bien" if not fallas else f"Fallas: {fallas}")
    return 1 if fallas else 0


if __name__ == "__main__":
    t = time.time()
    r = main()
    print(f"({time.time() - t:.0f} s)")
    sys.exit(r)
