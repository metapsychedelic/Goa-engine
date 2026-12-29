"""Armonía y tónica en «Una pantalla», enteras: cada progresión, viaje, combinación, escala y recorrido lleva las secuencias,
el bajo y los pads a los acordes que tocan (comparado con la teoría, no con el propio código), y cada control del bloque cambia
lo que suena.

  python3 -m pruebas.armonia_pantalla [carpeta para capturas]
"""

import copy
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path

os.environ.setdefault("GOA_BEATS", str(Path(tempfile.mkdtemp()) / "beats.json"))

from goa import conjunto, escalas, estudio, obra, pads
from goa.config import cargar, salidas

RAIZ = Path(__file__).resolve().parent.parent
COMPAS = 96
N = estudio.NOTAS
fallas = []


def revisa(nombre, ok, detalle=""):
    print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:700]}"))
    if not ok:
        fallas.append(nombre)


# ------------------------------------------------------------------ el motor contra la teoría

def motor():
    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    cfg = cargar(ruta)
    base = obra.con_kit(estudio.validar(estudio.nuevo(cfg)), cfg)
    base["tema"].update(tonica="F#", escala="frigio")
    ESC = estudio._escalas()

    def suena(bl, arm=None, C=16, escenas=None, tema=None, bajo="F#"):
        """{fila: [[t, nota…]]} de una secuencia y un bajo que solo tocan la tónica escrita, y un pad."""
        fijo = lambda n: {"compases": 1, "notas": [[t, n, 100, 12] for t in range(0, 96, 24)]}   # noqa: E731
        ctx = {"tonica": "F#", "escala": "frigio", "tono": 0, "raices": [0]}
        secs = {"sec0": {"r": obra.receta_nueva("sec", "acido", seed="A"), "tm": [], "fijo": {**fijo(66), "contexto": {**ctx, "cerca": True}}},
                "bajo": {"r": obra.receta_nueva("bajo", "rolling", seed="B"), "tm": [], "fijo": {**fijo(42), "contexto": {**ctx, "pura": True}}},
                "pads": {"r": obra.receta_nueva("pads", "", seed="P", control={"variacion": 0, "suspensiones": 0}), "tm": []}}
        o = {"casa": {"tonica": "F#", "escala": "frigio"}, "arm": arm or {"modo": "progresion", "progresion": "i_bII", "cada": 4, "junto": True},
             "escenas": [{"id": f"e{i}", "nombre": str(i), "compases": c, "q": {k: k for k in secs}, "bl": b} for i, (c, b) in enumerate(escenas or [(C, bl)])], "secs": secs}
        a, _ = obra.compilar(obra.validar(o, base["pistas"]), base, cfg, None)
        a = estudio.validar(a)
        e = estudio.Estudio(None)
        e.cfg, e.arreglo = cfg, a
        e.compilar()
        s = obra.lo_que_suena(e, a["obra"], obra.filas_de(a["pistas"]), a["pistas"])
        res, ini = {k: [] for k in secs}, 0
        for x in a["obra"]["escenas"]:
            for k in secs:
                res[k] += [[n[0] + ini * COMPAS, *n[1:]] for n in s[x["id"]].get(k, [])]
            ini += x["compases"]
        return res

    def bl(k, a, b, d):
        return {"id": f"{k}{a}", "k": k, "a": a * 16, "b": b * 16, "on": True, "d": d}

    def alturas(ns, C):
        """La nota más tocada de cada compás."""
        r = []
        for c in range(C):
            x = [n[1] for n in ns if c * COMPAS <= n[0] < (c + 1) * COMPAS]
            r.append(Counter(x).most_common(1)[0][0] if x else None)
        return r

    def grado(esc, g):
        iv = ESC[esc]
        return iv[g % len(iv)] + 12 * (g // len(iv))

    def mira(nom, bloque, camino, C, esc="frigio", ton="F#", tono=0, sube=False, bajo=True, pad=True, sec=True, mal=None):
        """Las secuencias, el bajo y el pad van a la raíz de cada acorde, por el camino pedido."""
        s = suena([bl("arm", 0, C, bloque)], C=C)
        cada, n = bloque.get("cada", 2), len(ESC[esc])
        t0 = N.index(ton) - 6
        malos = []
        for k, fila in (("sec0", sec), ("bajo", bajo)):
            al = alturas(s[k], C)
            for c in range(C):
                g = camino[(c // cada) % len(camino)] if fila else 0
                pc = (6 + t0 + grado(esc, g) + tono) % 12
                if al[c] is None or al[c] % 12 != pc:
                    malos.append((k, c, None if al[c] is None else N[al[c] % 12], N[pc]))
                elif k == "sec0" and fila and bloque.get("modo") != "viaje":
                    g2 = g % n
                    g2 = g2 if sube or g2 <= n // 2 else g2 - n
                    debe = al[0] + grado(esc, g2) - grado(esc, (camino[0] % n) if sube or camino[0] % n <= n // 2 else camino[0] % n - n)
                    if al[c] != debe:
                        malos.append((k, c, al[c], debe, "registro"))
        if pad:
            for c in range(0, C, cada):
                g = camino[(c // cada) % len(camino)]
                pc = (6 + t0 + grado(esc, g) + tono) % 12
                x = {n[1] % 12 for n in s["pads"] if n[0] < (c + 1) * COMPAS - 12 and n[0] + n[3] > c * COMPAS + 12}
                if pc not in x:
                    malos.append(("pads", c, sorted(N[i] for i in x), N[pc]))
        if malos and mal is not None:
            mal.append((nom, malos[:3]))
        return malos

    mal = []
    for p, camino in pads.PROGRESIONES.items():
        if p != "aleatoria":
            for sube in (False, True):
                mira(f"{p} {'sube' if sube else ''}", {"modo": "progresion", "progresion": p, "cada": 2, "junto": True, "acorde": "quintas", "sube": sube}, camino, 2 * len(camino), sube=sube, mal=mal)
    revisa("cada progresión lleva secuencias, bajo y pads a sus acordes, por el camino elegido", not mal, mal)

    js = subprocess.run(["node", "-e", "const c=require('./goa/web/combinaciones.js');console.log(JSON.stringify(c.LISTA.map(x=>[x.clave,c.bloque(x)])))"], cwd=RAIZ, capture_output=True, text=True)
    mal = []
    lista = json.loads(js.stdout)
    for clave, b in lista:
        camino = pads.PROGRESIONES[b["progresion"]]
        mira(clave, b, camino, b["cada"] * len(camino), esc=b["escala"], mal=mal)
    revisa(f"las {len(lista)} combinaciones suenan en su escala y con sus acordes", not mal, mal)

    mal = []
    for v in conjunto.PRESETS:
        camino = [int(x) for x in v["viaje"].split()]
        mira(v["nombre"], {"modo": "viaje", "viaje": v["viaje"], "cada": v["cada"], "escala": v["escala"], "forma": v["pads"]}, camino, v["cada"] * len(camino), esc=v["escala"],
             pad=v["pads"] not in ("drone", "mudos"), mal=mal)
    revisa("cada viaje mueve a todos por su camino", not mal, mal)

    mal = []
    for esc in ESC:
        if len(ESC[esc]) == 7:
            mira(esc, {"modo": "progresion", "acordes": "0 5 6 3", "cada": 1, "escala": esc, "junto": True, "acorde": "quintas"}, [0, 5, 6, 3], 4, esc=esc, mal=mal)
    for ton in N:
        mira(ton, {"modo": "progresion", "progresion": "i_bVI_bVII", "cada": 1, "tonica": ton, "junto": True, "acorde": "quintas"}, [0, 5, 6], 3, ton=ton, mal=mal)
    for tono in (-5, -1, 1, 7):
        mira(f"tono {tono}", {"modo": "progresion", "progresion": "i_bVI_bVII", "cada": 1, "tono": tono, "junto": True, "acorde": "quintas"}, [0, 5, 6], 3, tono=tono, mal=mal)
    revisa("acordes propios en cada escala de 7 notas, cada tónica y cada tono", not mal, mal)

    mal = []
    B = {"modo": "progresion", "progresion": "i_bVI_bVII", "cada": 1, "acorde": "quintas"}
    mira("solo el pad", {**B, "guia": "solo", "junto": True}, [0, 5, 6], 3, sec=False, bajo=False, mal=mal)
    mira("bajo aparte", {**B, "junto": False}, [0, 5, 6], 3, bajo=False, mal=mal)
    revisa("«solo el pad» y «bajo con ellos» apagado dejan en casa a quien corresponde", not mal, mal)

    for g, debe in (("bII", {7: 1}), ("bVI_bII", {6: 8, 7: 1}), ("bVII_bII", {6: 10, 7: 1}), ("tritono", {7: 6})):
        al = alturas(suena([bl("arm", 0, 8, {"modo": "progresion", "acordes": "0", "cada": 1, "giro": g, "giro_cada": 8})], C=8)["bajo"], 8)
        revisa(f"giro {g}", all((al[c] - 42) % 12 == debe.get(c, 0) for c in range(8)), al)

    # Tónica
    mal = []
    for notas in ([0, -2, 0], [0, -7, -2, 0], [0, -2, -7, -4], [0, 1, 0], [0, -1, 0], [0, 3]):
        for modo in ("notas", "transportar"):
            for ac in (False, True):
                C = 2 * len(notas)
                s = suena([bl("arm", 0, C, {**B, "junto": True}), bl("ton", 0, C, {"notas": notas, "cada": 2, "fase": 0, "modo": modo, "acordes": ac, "anuncia": False})], C=C)
                for k in ("sec0", "bajo"):
                    al = alturas(s[k], C)
                    for c in range(C):
                        st = notas[c // 2]
                        g = [0, 5, 6][c % 3] if ac else 0
                        en = st % 12 in ESC["frigio"]
                        if modo == "notas" and en:           # en grados: el bajo va a la casa nueva; la secuencia queda
                            g2 = g + (ESC["frigio"].index(st % 12) if k == "bajo" else 0)
                            pc = grado("frigio", g2)
                        else:
                            pc = grado("frigio", g) + st
                        if (al[c] - 6 - pc) % 12:
                            mal.append((notas, modo, ac, k, c, N[al[c] % 12], N[(6 + pc) % 12]))
    revisa("tónica: el bajo va a cada nota y las secuencias quedan o se transportan, con y sin acordes", not mal, mal[:6])
    s = suena([bl("ton", 0, 8, {"notas": [0, -2], "cada": 4, "fase": 0, "modo": "notas", "acordes": False, "anuncia": True})], C=8)
    antes = [n for n in s["bajo"] if 3 * COMPAS + 78 <= n[0] < 4 * COMPAS]
    pad = {n[1] for n in s["pads"] if n[0] == 4 * COMPAS - 24}
    revisa("anuncia: el pad entra un tiempo antes", bool(pad), (antes, s["pads"][:8]))

    # Un bloque que cruza de una escena a otra sigue la cuenta
    d = {"modo": "progresion", "progresion": "i_bVI_bVII", "cada": 4, "junto": True, "acorde": "quintas"}
    una = suena([bl("arm", 0, 24, d)], C=24)
    dos = suena(None, escenas=[(8, [bl("arm", 0, 8, d)]), (16, [bl("arm", 0, 16, {**d, "fase": 8})])])
    revisa("un bloque de armonía que cruza escenas no parte de nuevo", all(alturas(una[k], 24) == alturas(dos[k], 24) for k in ("sec0", "bajo")), (alturas(una["bajo"], 24), alturas(dos["bajo"], 24)))
    corte = lambda ns: [sorted({n[1] % 12 for n in ns if n[0] < (c + 1) * COMPAS - 12 and n[0] + n[3] > c * COMPAS + 12}) for c in range(24)]   # noqa: E731
    revisa("tampoco el pad", all(set(x) & set(y) for x, y in zip(corte(una["pads"]), corte(dos["pads"]))) and
           all((6 + grado("frigio", [0, 5, 6][c // 4 % 3])) % 12 in corte(dos["pads"])[c] for c in range(0, 24, 4)), corte(dos["pads"]))
    # Traer un tema del Estudio con una progresión que cruza partes
    a = copy.deepcopy(base)
    a["partes"] = [{"nombre": "A", "compases": 8, "tipo": "", "energia": 0.5}, {"nombre": "B", "compases": 16, "tipo": "", "energia": 0.5}]
    a["armonia"] = [estudio.validar_bloque({**d, "desde": 0, "compases": 24, "propia": True}, a["tema"])]
    o = obra.desde_arreglo(a) if hasattr(obra, "desde_arreglo") else None
    if o:
        fs = [b["d"].get("fase", 0) for e in o["escenas"] for b in e["bl"] if b["k"] == "arm"]
        revisa("al traer un tema, la progresión que cruza partes sigue la cuenta", fs == [0, 8], fs)
    return cfg


# ------------------------------------------------------------------ la pantalla

def pantalla():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Falta playwright: se salta")
        return
    from goa.motor import Motor
    from goa.web import Contexto, crear_servidor
    from .app import PuertosFalsos
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    config, candado = cargar(ruta), threading.RLock()
    m = Motor(config, lambda *a: None)
    crear_servidor(Contexto(m, PuertosFalsos(salidas(config)), candado, ruta, config), puerto)
    m.start()
    fotos, errores = Path(sys.argv[1]) if len(sys.argv) > 1 else None, []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1600, "height": 1000})
        pg.on("pageerror", lambda e: errores.append(str(e)))
        js = pg.evaluate

        def quieto():
            pg.wait_for_timeout(130)
            pg.wait_for_function("!enVuelo && !relojG && !pendiente && (!Q() || FI().tipo === 'looper' || (F && F.escena === U.esc && F.fila === U.fila))", timeout=20000)
            pg.wait_for_timeout(40)

        def foto(n):
            if fotos:
                pg.screenshot(path=str(fotos / f"{n}.png"))
        pg.goto(f"http://127.0.0.1:{puerto}/pantalla")
        pg.click("text=Empezar un tema")
        pg.click("dialog >> text=Empezar")
        pg.wait_for_selector("#p-sec0")
        js("(() => { abre(T.escenas[1].id, 'pista'); })()")
        for f in ("bat", "bajo", "pads", "sec1", "sec0"):
            pg.click(f"#p-{f}")
            pg.click("#crea")
            quieto()
        todo_ = "JSON.stringify(['sec0', 'sec1', 'bajo', 'pads', 'bat'].map((f) => (V[U.esc + '|' + f] || {n: []}).n))"

        def pon(k, d, otro=""):
            js(f"(() => {{ const s = S(); cambia(() => {{ s.bl = [{{id: 'xx', k: '{k}', a: 0, b: s.compases * 16, on: true, d: {json.dumps(d)}}}{otro}]; }}); U.que = 'bloque'; U.bl = 'xx'; todo(); }})()")
            quieto()

        def mueve(nom, k, d, exc=()):
            """Mueve cada control del bloque y mira si cambia algo de lo que suena."""
            muertos, n = [], 0
            pon(k, d)
            foto(nom)
            cuantos = pg.locator("#abajo .cadena select, #abajo .cadena input, #abajo .cadena button").count()
            for i in range(cuantos):
                pon(k, d)
                h = pg.locator("#abajo .cadena select, #abajo .cadena input, #abajo .cadena button").nth(i)
                rot = h.evaluate("(h) => (h.closest('.fi') ? h.closest('.fi').querySelector('span').textContent + ' ' : '') + (h.ariaLabel || h.title || h.textContent || '').slice(0, 40)")
                tarjeta = h.evaluate("(h) => { const b = h.closest('.bl'); return b ? b.textContent.slice(0, 12) : ''; }")
                if tarjeta.startswith("Largo") or any(x in rot for x in exc) or h.is_disabled():
                    continue
                v0, tag = js(todo_), h.evaluate("(h) => h.tagName + (h.type || '')")
                n += 1
                if tag.startswith("SELECT"):
                    ops = h.evaluate("(h) => [...h.options].filter((o) => !o.selected).map((o) => o.value)")
                    cambio = False
                    for o in ops[:3]:
                        h = pg.locator("#abajo .cadena select, #abajo .cadena input, #abajo .cadena button").nth(i)
                        h.select_option(o)
                        quieto()
                        if js(todo_) != v0:
                            cambio = True
                            break
                        pon(k, d)
                    if not cambio:
                        muertos.append(rot)
                    continue
                if tag == "INPUTcheckbox" or tag.startswith("BUTTON"):
                    h.click()
                elif tag == "INPUTrange":
                    h.evaluate("(h) => { h.value = +h.value > 50 ? 0 : 100; h.onchange({target: h}); }")
                elif tag == "INPUTnumber":
                    h.fill("3")
                    pg.keyboard.press("Tab")
                else:
                    h.fill("0 3 1@1" if rot.startswith("Su camino") else "0 -4 -2")
                    pg.keyboard.press("Tab")
                quieto()
                if js(todo_) == v0:
                    muertos.append(rot)
            revisa(f"{nom}: los controles actúan ({n})", not muertos, muertos)

        P = {"modo": "progresion", "progresion": "i_bVI_bVII", "cada": 4, "junto": True, "escala": "menor", "acorde": "quintas"}
        mueve("progresion", "arm", P)
        mueve("acordes", "arm", {**P, "acordes": "0 3 5 6", "giro": "bII"}, exc=("Bajo con ellos",))
        mueve("solo_pad", "arm", {**P, "guia": "solo"})
        mueve("viaje", "arm", {"modo": "viaje", "viaje": "0 2 3 4", "cada": 2, "escala": "frigio", "forma": "quintas"})
        mueve("viaje_voces", "arm", {"modo": "viaje", "viaje": "0 2 3 4", "cada": 2, "escala": "frigio", "forma": "quintas", "voces": "quinta:contra:0:0:0.3;sexta:reves:4:0"})
        mueve("viaje_propio", "arm", {"modo": "viaje", "viaje": "0 2 3 4", "cada": 2, "escala": "frigio", "forma": "quintas", "voces": "raiz:propio:0:0:0 1 2 1@2;octava:mitad:0:1"})
        mueve("tonica_real", "ton", {"notas": [0, -2, 0], "cada": 4, "fase": 0, "modo": "cambia", "acordes": True, "anuncia": True})
        # Lo que se ve en el editor es lo que suena, también con una voz del viaje a destiempo y apoyada en el acorde
        for k, d in (("arm", {"modo": "viaje", "viaje": "0 2 3 4", "cada": 1, "forma": "quintas", "voces": "quinta:bajo:4:1;raiz:bajo:0:0"}), ("arm", {**P, "cada": 1}), ("ton", {"notas": [0, -2, 0], "cada": 4, "fase": 0, "modo": "cambia", "acordes": True, "anuncia": False}), ("ton", {"notas": [0, 5, 0], "escalas": ["", "menor_armonica", "frigio_dominante"], "cada": 4, "fase": 0, "modo": "cambia", "acordes": True, "anuncia": False})):
            pon(k, d)
            js("(() => { U.que = 'pista'; U.fila = 'sec0'; todo(); })()")
            quieto()
            ve = js("NE.map((n) => [Math.round(n.t), n.s]).sort((a, b) => a[0] - b[0] || a[1] - b[1])")
            oye = js("V[U.esc + '|sec0'].n.map((n) => [n[0], n[1]]).sort((a, b) => a[0] - b[0] || a[1] - b[1])")
            revisa(f"lo que se ve en el editor es lo que suena ({k} {d['modo']})", ve == oye, [x for x in zip(ve, oye) if x[0] != x[1]][:4])
        mueve("tonica", "ton", {"notas": [0, -2, 0], "cada": 4, "fase": 0, "modo": "notas", "acordes": False, "anuncia": True})
        # El del tema: lo mismo que un bloque, donde no hay ninguno
        js("(() => { cambia(() => { S().bl = []; }); U.que = 'tema'; todo(); })()")
        pg.click("#pt-armonia")
        quieto()
        v0 = js(todo_)
        pg.select_option("#abajo select[aria-label='Combinación']", "drop")
        quieto()
        foto("tema")
        revisa("la armonía del tema tiene lo mismo que un bloque, y suena", js(todo_) != v0 and js("T.arm.progresion") == "i_iv_bVI_bIII")
        # Los del pad mandan: se dice y se suelta
        pon("arm", P)
        js("cambia(() => { const q = Q(S(), 'pads'); q.r.estilo = 'sus4'; todo(); })")
        quieto()
        revisa("dice cuando la pista Pads manda sobre el bloque", pg.locator("#manda-bloque").count() == 1)
        pg.click("#manda-bloque")
        quieto()
        revisa("y se le puede devolver al bloque", pg.locator("#manda-bloque").count() == 0 and js("Q(S(), 'pads').r.estilo") == "")
        # Cambiar los acordes suelta la Tónica de encima, como en el Estudio
        ton = ", {id: 'tt', k: 'ton', a: 0, b: s.compases * 16, on: true, d: {notas: [0, -2, 0], cada: 8, fase: 0, modo: 'notas', acordes: false, anuncia: false}}"
        pon("arm", P, ton)
        revisa("con una Tónica encima avisa la pausa", pg.locator("#pausa").count() == 1)
        pg.select_option("#abajo select[aria-label='Combinación']", "marcha")
        quieto()
        revisa("al cambiar los acordes, la Tónica los suelta", js("S().bl.find((x) => x.id === 'tt').d.acordes") is True and pg.locator("#pausa").count() == 0)
        # Los recorridos probados: ponen la Tónica y su armonía debajo, se recorren con ‹ › y se deshacen de una vez
        js("(() => { cambia(() => { S().bl = []; }); nuevoB('ton'); })()")
        quieto()
        revisa("una Tónica nueva: de verdad, con acordes y sin anunciar", js("(() => { const d = BL().d; return d.modo === 'cambia' && d.acordes && d.anuncia === false; })()"))
        v0 = js(todo_)
        menu = "#abajo select[aria-label='Recorrido probado']"
        pg.select_option(menu, "noria")
        quieto()
        foto("recorridos")
        b2 = js("S().bl.map((x) => [x.k, x.a, x.b, x.d.escala || '', x.d.acordes, x.d.cada])")
        revisa("un recorrido probado trae su armonía en un bloque del mismo largo", sorted(x[0] for x in b2) == ["arm", "ton"] and b2[0][1:3] == b2[1][1:3] and js(todo_) != v0, b2)
        revisa("el menú lo reconoce", pg.locator(menu).input_value() == "noria" and "da la vuelta entera" in pg.locator("#abajo").inner_text())
        pg.click("#abajo button[aria-label='Combinación siguiente: Recorrido probado']")
        quieto()
        revisa("‹ › pasa al que sigue, sin sumar bloques", js("BL().d.notas.join()") == "0,-2,0,-5" and js("S().bl.length") == 2, js("S().bl.length"))
        pg.click("#undo")
        quieto()
        revisa("se deshace entero", js(todo_) == v0 and js("S().bl.length") == 1, js("S().bl.length"))
        # Cada tónica con su escala: la misma casa en Hijaz solo cambia el color, y el menú reconoce el recorrido armado a mano
        pg.select_option(menu, "velo")
        quieto()
        foto("escalas")
        n_ = lambda a: set(js(f"(() => {{ const t = NOTA.indexOf(D.tema.tonica); return V[U.esc + '|sec0'].n.filter((n) => n[0] >= {a} * 96 && n[0] < {a + 7} * 96).map((n) => mod(n[1] - t, 12)); }})()"))   # noqa: E731
        revisa("la misma tónica pasa de frigio a Hijaz: cambia la escala y no la casa", n_(0) <= {0, 1, 3, 5, 7, 8, 10} and n_(8) <= {0, 1, 4, 5, 7, 8, 10} and n_(0) != n_(8), (n_(0), n_(8)))
        pg.select_option("#tt-e1", "menor")
        quieto()
        pg.select_option("#tt-n1", "5")
        quieto()
        revisa("a mano, nota y escala de cada tónica", js("[BL().d.notas.join(), BL().d.escalas.join()].join(' ')") == "0,5 ,menor" and pg.locator(menu).input_value() == "", js("JSON.stringify(BL().d)"))
        pg.click("#tt-mas")
        quieto()
        revisa("sumar una tónica", js("BL().d.notas.length") == 3 and pg.locator("#tt-e2").count() == 1)
        # Un bloque dibujado a través de dos escenas
        js("(() => { cambia(() => { for (const e of T.escenas) e.bl = []; }); U.que = 'pista'; todo(); })()")
        quieto()
        ln = pg.locator(".lb[data-l=arm]").bounding_box()
        w, i0 = js("Linea.pb()"), js("inicio()")
        pg.mouse.move(ln["x"] + (i0 + 26) * w, ln["y"] + 9)
        pg.mouse.down()
        pg.mouse.move(ln["x"] + (i0 + 40) * w, ln["y"] + 9, steps=8)
        pg.mouse.up()
        quieto()
        bs = js("T.escenas.flatMap((e) => e.bl.filter((x) => x.k === 'arm').map((x) => [(x.b - x.a) / 16, x.d.fase || 0]))")
        revisa("dibujado entre dos escenas, el segundo trozo sigue la cuenta", len(bs) == 2 and bs[1][1] == bs[0][0], bs)
        revisa("sin errores en la página", not errores, errores)
        b.close()


def main():
    t = time.time()
    motor()
    if not os.environ.get("SOLO_MOTOR"):
        pantalla()
    print("Todo bien" if not fallas else f"Fallas: {len(fallas)}", f"({time.time() - t:.0f} s)")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
