"""Las secuencias en «Una pantalla»: en cada estilo mueve cada control visible y comprueba que cambian las notas (que no
quede ninguno de adorno), que nada quede fuera y que las notas fijas se ajusten sin perderse. En un navegador."""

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

        js("(async () => { abre(T.escenas[1].id, 'pista'); for (const f of ['bat', 'sec0', 'bajo', 'pads']) { U.fila = f; if (!Q()) crea(); } todo(); })()")
        quieto()
        js("""() => { window.mide = async (fila, r, pares, dep) => {
          U.fila = fila; U.que = 'pista'; U.sel = null; const q = Q(); q.r = Object.assign(q.r, {dens: 100, motivo: 0, ambito: 0, oct: 0, comp: 8}, r); delete q.fijo; q.tm = []; q.ed = {}; q.mods = []; todo(); await new Promise((r) => setTimeout(r, 60));
          const base = cl(q.r), casos = [], fuera = [], gris = [], real = [cambia, todo]; const paso = document.getElementById('abajo');
          for (const pa of ['idea', 'ritmo', 'notas', 'toque', 'frase']) {
            const b = $('pg-' + pa); if (!b) continue; U.pag[FI().tipo] = pa; real[1]();
            for (const s of paso.querySelectorAll('.fi > span:first-child')) if (s.scrollWidth > s.clientWidth + 1 || s.offsetHeight > 38) fuera.push(pa + ': ' + s.textContent);
            for (const h of paso.querySelectorAll('.fi')) {
              const x = h.querySelector('select, input[type=range], input[type=checkbox], input[type=number]'), k = h.dataset.k; if (!x) continue; const n = h.firstChild.textContent;
              if (['Se repite', 'Conversa con el lead', 'Lead', 'Bloque', 'Rango'].includes(n) || (n === 'Ámbito' && ['sub', 'goa90_grave'].includes(base.estilo)) || (n === 'Frase de' && base.control.figura === 'piano') || (n === 'Motivo' && !Ajustes.actua('sec', 'gestos', base))) continue; if (x.disabled) { gris.push(k); continue; } if (dep && !dep.includes(k)) continue;
              const vs = x.type === 'checkbox' ? [!x.checked] : x.tagName === 'SELECT' ? [...x.options].map((o) => o.value).filter((v) => v !== x.value).slice(0, 4) : [+x.min + (x.max - x.min) * .9 | 0, +x.min + (x.max - x.min) * .12 | 0, +x.min + (x.max - x.min) * .5 | 0].filter((v) => String(v) !== x.value);
              const rs = []; for (const v of vs) { cambia = (fn) => fn(); todo = () => {}; const q = Q(), antes = cl(q), viejo = x.type === 'checkbox' ? x.checked : x.value; try { if (x.type === 'checkbox') x.checked = v; else x.value = v; x.onchange({target: x}); } finally { [cambia, todo] = real; } const nr = cl(Q().r), mz = JSON.stringify(Q().mods || []) !== JSON.stringify(antes.mods || []); if (x.type === 'checkbox') x.checked = viejo; else x.value = viejo; T.secs[sid()] = antes; if (mz || JSON.stringify(nr) === JSON.stringify(base)) continue; rs.push(nr); }
              if (rs.length) casos.push([pa, n, k, rs]);
            }
          }
          const arm = fila === 'pads' ? Object.assign({tonica: D.tema.tonica, escala: D.tema.escala}, T.arm) : undefined, notas = async (r) => JSON.stringify((await api('/api/obra/probar', {fila, r, compases: 16, seeds: [r.seed, '77F0-1E2D', '9C3A-0B11'], arm})).seeds.map((x) => [x.notas, x.filtro]));
          const ref = await notas(base), muertos = []; let j = 0;
          await Promise.all(Array.from({length: 4}, async () => { while (j < casos.length) { const [pa, n, k, rs] = casos[j++]; if (k === undefined && ['Estilo', 'Para', 'Todos', 'Tipo', 'Clip', 'Traer'].includes(n)) continue; let ok = false; for (const r of rs) if (await notas(r) !== ref) { ok = true; break; } if (!ok) muertos.push(`${pa}: ${n}`); } }));
          return {n: casos.length, muertos, fuera, gris, notas: JSON.parse(ref)[0].length};
        }; }""")
        PADRES = {"sec0": {"dejavu": True, "acentos_ciclo": 3, "operadores": 1, "poli": True, "eco": "3/16", "raga": "hijaz", "semitono": 1, "mutacion": 0.8, "cierre": "corrida"}, "bajo": {"dejavu": True, "evolucion": 0.8, "remate_largas": 1, "filtro": True}, "pads": {"pulso": 2}}
        HIJOS = {"sec0": ["dejavu_valor", "dejavu_largo", "dejavu_cambio", "dejavu_que", "poli_ritmo", "poli_notas", "poli_avance", "eco_repeticiones", "eco_caida", "eco_huecos", "ornamentos", "semitono_vecina", "mutar_cada", "acentos_octava", "fusas_frase", "cierre_a", "cierre_frase", "cierre_largo", "cierre_cuanto"],
                 "bajo": ["dejavu_valor", "dejavu_largo", "dejavu_cambio", "dejavu_que", "mutar_cada", "remate_largo", "filtro_forma", "filtro_ciclo", "filtro_min", "filtro_max", "filtro_nota"], "pads": ["ritmo", "golpe"]}
        INT = js("Controles.INTENCIONES.filter((x) => x[1] !== 'biblioteca')")
        lista = [("sec0", x[0], x[1], {"figura": (x + [None])[2] or "auto", **({"lead_tipo": x[3]} if len(x) > 3 and x[3] else {})}) for x in INT] + [("sec0", x, "psytrance", {"figura": x}) for x in ("arpegio", "pulsos", "espacio", "tresillo", "puntillo", "auto")] + [("sec0", "Acordes", "clasico", {"figura": "acordes"}), ("sec0", "Marbles", "marbles", {}), ("sec0", "Psy chill", "psy_chill", {})]
        lista += [("bajo", e, e, {}) for e, _ in js("Controles.estilos('bajo')")] + [("pads", "Pads", "", {})]
        total = 0
        for fila, nom, e, ct in lista if not os.environ.get('CORTA') else lista[:1]:
            r = js("(a) => mide(...a)", [fila, {"seed": "A1B2-C3D4", "estilo": e, "control": ct, "extra": {}}, None, None])
            muertos, gris = r["muertos"], set(x for x in r["gris"] if x)
            total += r["n"]
            for k, v in PADRES[fila].items():
                hs = [h for h in HIJOS[fila] if h in gris and (h.startswith(k) or {"ornamentos": "raga", "acentos_octava": "acentos_ciclo", "fusas_frase": "operadores", "mutar_cada": "mutacion" if fila == "sec0" else "evolucion", "ritmo": "pulso", "golpe": "pulso", "remate_largo": "remate_largas"}.get(h) == k)]
                if hs:
                    r2 = js("(a) => mide(...a)", [fila, {"seed": "A1B2-C3D4", "estilo": e, "control": {**ct, k: v}, "extra": {}}, None, hs])
                    muertos += r2["muertos"]
                    total += r2["n"]
            # Dos mandan CC o pitch bend, no notas; el otro solo se nota si la escena no dura frases completas (pruebas/modulo_bajo.py)
            muertos = [x for x in muertos if x not in ("idea: Portamento", "idea: Arco de altura", "idea: Antes del cambio")]
            # El remate, la resolución y la escala propia se ponen sobre la escena, no al generar (pruebas/cierres_sec.py)
            DE_LA_ESCENA = ("Cómo remata", "Dónde resuelve", "Frase de", "Cuánto dura", "En cuántas frases", "Su propia escala")
            muertos = [x for x in muertos if not (fila == "sec0" and x.partition(": ")[2] in DE_LA_ESCENA)]
            if nom == "Ácido TD-3":                                   # la línea se escribe en frigio y este tema es frigio: da lo mismo (pruebas/acidotd3.py, en menor)
                muertos = [x for x in muertos if x != "idea: Escala"]
            if nom in ("auto", "Descenso", "tresillo", "puntillo"):   # sus raíces vecinas son pocas: con esta seed hay que subir «Cuánto adorna»
                muertos = [x for x in muertos if x not in ("notas: Adornos de raga", "notas: Cuánto adorna")]
            revisa(f"{fila} · {nom}: los controles actúan ({r['n']}, {r['notas']} notas)", not muertos, muertos)
            if r["fuera"]:
                revisa(f"{fila} · {nom}: rótulos completos", False, r["fuera"])
        print(f"      {total} controles movidos")

        # Todo lo que cambia las notas está a la vista en algún estilo
        # Notas fijas: densidad y largo sobre ellas, sin botarlas
        js("(() => { U.fila = 'sec0'; const q = Q(); q.tm = []; q.r = Object.assign(q.r, {seed: 'A1B2-C3D4', estilo: 'rolling', dens: 100, control: {}, extra: {}}); cambia(() => { pistaDe().fin = null; }); })()")
        quieto()
        pg.click("#pg-escribir")
        pg.click("text=Congelar")
        quieto()
        a = js("V[U.esc+'|sec0'].n")
        pg.click("#pg-ritmo")
        mueve = lambda i, v: js("([i, v]) => { const x = document.getElementById(i); x.value = v; x.onchange({target: x}); }", [i, v])
        mueve("c-pista-Densidad", 50)
        quieto()
        b2 = js("V[U.esc+'|sec0'].n")
        todas = {tuple(x[:2]) for x in a}
        revisa("con notas fijas, Densidad deja la mitad de esas mismas notas", 0.4 < len(b2) / len(a) < 0.6 and all(tuple(x[:2]) in todas for x in b2) and js("!!Q().fijo"), (len(a), len(b2), js("!!Q().fijo"), [x[:2] for x in b2 if tuple(x[:2]) not in todas][:6], a[:5], b2[:5]))
        mueve("c-pista-Densidad", 100)
        pg.click("#pg-toque")
        mueve("c-pista-Largo", 20)
        quieto()
        b2 = js("V[U.esc+'|sec0'].n")
        revisa("y Largo las acorta", len(b2) == len(a) and sum(x[3] for x in b2) < sum(x[3] for x in a) * 0.6)
        js("(U.sel = [2, 3], todo())")
        mueve("c-pista-Largo", 100)
        quieto()
        b3 = js("V[U.esc+'|sec0'].n")
        dif = {int(x[0] // 96) % 100 for x in b3 if x not in b2}
        revisa("en unos compases elegidos, solo ahí", dif and dif <= {2, 3} and {x[1] for x in b3} == {x[1] for x in b2}, dif)
        js("(U.sel = null, todo())")
        foto("fijas")
        pg.click("#suelta")
        quieto()
        revisa("«Generar de nuevo» las suelta y quedan en Variar", js("!Q().fijo && Q().hist.length > 0"))
        # Gemini: las perillas muestran lo que eligió la seed, y tomar el mando no cambia nada hasta que mueves una
        pg.click("#pg-idea")
        pg.click("#in-Gemini")
        quieto()
        pg.wait_for_timeout(1500)
        foto("gemini")
        a = js("JSON.stringify(V[U.esc+'|sec0'].n)")
        pg.click("#gem-y")
        quieto()
        revisa("Gemini: tomar sus perillas no cambia lo que suena", js("JSON.stringify(V[U.esc+'|sec0'].n)") == a and js("efe().control.psygoa_vincular === false"))
        for f in ("sec0", "bajo", "pads"):
            js(f"(() => {{ U.fila = '{f}'; todo(); }})()")
            for k in ("idea", "ritmo", "notas", "toque", "frase", "variar", "escribir", "sonido"):
                if pg.query_selector(f"#pg-{k}"):
                    pg.click(f"#pg-{k}")
                    foto(f"s_{f}_{k}")
        revisa("sin errores en la página", not errores, errores)
        b.close()
    print("Todo bien" if not fallas else f"Fallas: {len(fallas)}")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
