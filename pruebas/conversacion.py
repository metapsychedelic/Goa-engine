"""La conversación de sintes (goa/conversacion.py): la frase cumple las reglas de oído mute lo que mute, el parche cambia solo en un
silencio, apagada no cambia nada, y al parar, saltar o editar mientras suena no queda nada colgado.

  python3 -m pruebas.conversacion      (la pantalla necesita playwright)
"""
import copy
import json
import os
import random
import shutil
import socket
import sys
import tempfile
import threading
import time

os.environ.setdefault("GOA_ESTUDIO", tempfile.mkdtemp() + "/estudio.json")
from goa import conversacion as C, estudio, microfreak, obra, shrub_modulo, shrub_presets
from goa.config import cargar, salidas
from goa.motor import Motor
from goa.web import Contexto, crear_servidor

from .app import PuertosFalsos, RAIZ

fallas = []
FX = [p for p in microfreak.FABRICA if p["tipo"] == "fx"]
FM = [p for p in shrub_presets.PRESETS if p["tipo"] == "fx"]


def revisa(nombre, ok, detalle=""):
    print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:500]}"))
    if not ok:
        fallas.append(nombre)


def conv(**k):
    d = {"on": True, "q": C.lee("1a 4m 7f 10m* 12k"), "r": C.lee("0m* 6k* 8f"), "voces": {"freak": {"pista": "sec0"}, "fm1": {"pista": "sec1"}, "mc1": {"pista": "sec2"}, "mc2": {"pista": "pads"}}}
    return dict(d, **k)


def base():
    cfg = cargar(RAIZ / "config.ejemplo.toml")
    a = estudio.nuevo(cfg)
    donde = {"sec0": ("MicroFreak", 1), "sec1": ("FM-1", 2), "sec2": ("MC-101", 3), "pads": ("MC-101", 2)}
    nombres = [p["id"] for p in a["pistas"]]
    for i in donde:
        if i not in nombres:
            a["pistas"].append({"id": i, "nombre": i, "salida": "", "canal": 1, "tipo": "notas", "color": "#fff", "nivel": 100})
    for p in a["pistas"]:
        if p["id"] in donde:
            p["salida"], p["canal"] = donde[p["id"]]
    a = estudio.validar(a)
    o, R = obra.nueva(a["tema"], a["pistas"], [("Una", 8, "groove", .6), ("Dos", 8, "groove", .8)]), obra.receta_nueva
    o["secs"] = {"sec0": {"r": R("sec", "arpegio3", seed="A1"), "freak": microfreak.FABRICA[0]}, "sec1": {"r": R("sec", "acido", seed="B1"), "shrub": shrub_presets.PRESETS[0]},
                 "sec2": {"r": R("sec", "arpegio3", seed="C1")}, "bajo": {"r": R("bajo", "rolling", seed="D1")}, "pads": {"r": R("pads", seed="P1")}}
    for e in o["escenas"]:
        e["q"] = {k: k for k in o["secs"]}
    return cfg, a, o


CFG, BASE, IDEA = base()


def arreglo(c=None, idea=None):
    o = copy.deepcopy(idea or IDEA)
    if c is not None:
        o["escenas"][0]["conv"] = c
    o = obra.validar(o, BASE["pistas"])
    return estudio.validar(json.loads(json.dumps(obra.compilar(o, BASE, CFG)[0])))


def toca(e, n, hace=None):
    """[(pulso de reloj, pos, mensaje)]"""
    res = []
    for k in range(n):
        if hace:
            hace(k, e, lambda *m: res.append((k, e.pos, m)))
        p = e.pos
        e.tick(lambda *m: res.append((k, p, m)))  # noqa: B023
    return res


def colgadas(ms):
    hay = set()
    for _k, _p, (s, tipo, c, n, _v) in ms:
        if tipo == "note_on":
            hay.add((s, c, n))
        elif tipo == "note_off":
            hay.discard((s, c, n))
    return hay


def zona(c):
    e = estudio.Estudio(arreglo(c))
    return e.conv_zonas[0]


def frases():
    rng, mal, iguales, pegados, altura, cambio_pilar, tmax, n = random.Random(4), [], 0, 0, 0, 0, 0, 0
    for caso in range(24):
        c = C.validar(conv(q=C.frase_nueva("q", rng=rng), r=C.frase_nueva("r", rng=rng), cada=(2, 4, 8)[caso % 3], espera=caso % 2, aire=(0, 30, 70)[caso % 3], cuanto=(10, 40, 100)[caso // 3 % 3], fb=(40, 80, 95)[caso % 3]))
        z = zona(c)
        c, f, previa, L = z["c"], C.copia(c), [], C.largo(c)
        for _ in range(40):
            t0 = time.perf_counter()
            g, ch = C.mutar(f, c, rng)
            p = C.planear(z, g, {}, previa, {})
            tmax = max(tmax, time.perf_counter() - t0)
            n += 1
            iguales += g == f or not ch
            f = g
            s = [h["s"] for h in p["golpes"]]
            pegados += any((b - a) % L == 1 for a in s for b in s)
            altura += any(a["g"] + 7 * 0 == b["g"] for a, b in zip(p["golpes"], p["golpes"][1:]))
            todos = [dict(h, s=h["s"] - L) for h in previa] + p["golpes"]
            pasos = {h["s"] for h in todos}
            ecos = [x for h in todos for x, _ in C.repeticiones(h, todos, L, c["fb"])]
            if any(x + d in pasos for x in ecos for d in (-1, 1)):
                mal.append((caso, ecos, s))
            l = C.lista(g)
            pil = C.pilares(l)
            cambio_pilar += len(pil) != 2 or any((l[j]["k"], l[j]["i"]) in C.callados(g, dict(c, aire=100)) for j in pil)
            previa = p["golpes"]
    revisa(f"{n} vueltas mutadas: ninguna repetición queda al lado de un golpe", not mal, mal[:2])
    revisa("y nunca dos golpes pegados, tampoco entre una vuelta y la siguiente", pegados == 0, pegados)
    revisa("ni la misma altura dos veces seguidas", altura == 0, altura)
    revisa("cada mutación cambia algo", iguales == 0, iguales)
    revisa("el aire nunca saca los dos pilares", cambio_pilar == 0, cambio_pilar)
    print(f"      (la vuelta más lenta: {tmax * 1000:.1f} ms)")
    c = C.validar(conv(lq=True))
    revisa("una mitad fija no muta", all(C.mutar(c, c, random.Random(i))[0]["q"] == c["q"] for i in range(60)))
    revisa("con las dos fijas queda igual", C.mutar(c, dict(c, lr=True), rng)[1] == [])
    pil = lambda f: [(x["k"], x["i"]) for j, x in enumerate(C.lista(f)) if j in C.pilares(C.lista(f))]   # noqa: E731
    f = C.copia(c)
    for i in range(300):
        f = C.mutar(f, dict(c, lq=False, cuanto=100), random.Random(i))[0]
    revisa("los pilares siguen en su lugar después de 300 mutaciones", pil(f) == pil(c), (pil(f), pil(c)))
    revisa("el delay en 0 no repite", not C.repeticiones({"s": 0, "v": "mc1", "e": True}, [], 64, 0))
    revisa("«Firme» deja todo en pasos pares", all(i % 2 == 0 for k in range(40) for i, x in enumerate(C.frase_nueva("qr"[k % 2], False, rng=rng)) if x))
    for malo in (None, 3, [], {}, {"q": "x", "r": [3] * 99, "cada": "4", "voces": 3, "bolsas": {"freak": [1, {}]}, "aire": float("nan")}, {"q": [{"v": "z"}, {"v": "freak", "fx": 99, "n": True}]}):
        y = C.validar(malo)
        if y:
            assert C.validar(json.loads(json.dumps(y))) == y and not y["on"]
    revisa("lo dañado no rompe nada, y de fábrica viene apagada", C.validar({})["on"] is False)


def apagada():
    a, b = estudio.Estudio(arreglo()), estudio.Estudio(arreglo(conv(on=False)))
    revisa("apagada no cambia nada: los mismos eventos y mensajes", (a.eventos, a.mensajes, a.autos, a.largo) == (b.eventos, b.mensajes, b.autos, b.largo) and not b.conv_zonas and a.eventos)
    c = estudio.Estudio(arreglo(conv()))
    voces = {("MicroFreak", 0), ("FM-1", 1), ("MC-101", 2), ("MC-101", 1)}
    fuera = lambda e, x: {t: y for t, ns in e.eventos.items() if (y := [n for n in ns if (n[0], n[1]) not in voces or t >= x])}   # noqa: E731
    revisa("prendida, solo callan sus pistas y solo en su escena", fuera(a, 768) == fuera(c, 768))
    d = estudio.Estudio(arreglo(conv(bolsas={"freak": FX[:3], "fm1": FM[:2]})))
    puesto = lambda e, t: (microfreak.estado_en(e.mensajes, t)[("MicroFreak", 0)], shrub_partido(e, t))   # noqa: E731
    igual = lambda x, y: (dict(map(tuple, x[0])), x[1]) == (dict(map(tuple, y[0])), y[1])   # noqa: E731
    revisa("los FX entran a tiempo y al salir vuelven los parches de la escena siguiente", igual(puesto(a, 768), puesto(d, 768)) and not igual(puesto(a, 1), puesto(d, 1)))
    revisa("sin máquinas asignadas no toca ni calla nada", estudio.Estudio(arreglo(conv(voces={}))).eventos == a.eventos)


def shrub_partido(e, t):
    return shrub_modulo.estado_en(e.mensajes, t)[("FM-1", 1)]


def suena():
    c = conv(mcada=1, cada=2, bolsas={"freak": FX[:5], "fm1": FM[:3]})
    e = estudio.Estudio(arreglo(c))
    e.charla.azar = random.Random(3)
    e.activo = True
    e.arreglo["loop"] = {"activo": True, "desde": 0, "hasta": 8}
    e.start()
    ronda, parches = [], []

    def mira(k, e, _env):
        if e.charla.st and (not ronda or ronda[-1][0] != e.charla.st["ronda"]):
            ronda.append((e.charla.st["ronda"], json.dumps([e.charla.st["frase"]["q"], e.charla.st["frase"]["r"]]), json.dumps(e.charla.st["fx"])))
        if e.charla.puesto.get("freak") is not None:
            parches.append(e.charla.puesto["freak"])
    ms = toca(e, 768 * 4, mira)
    revisa("sigue mutando aunque la escena se repita en loop", len({r[1] for r in ronda}) >= 12 and ronda[-1][0] >= 15, [r[0] for r in ronda])
    revisa("los FX se sortean solos", len(set(parches)) >= 2 and len({r[2] for r in ronda}) > 6, set(parches))
    # ningún parche cae con una nota de esa máquina sonando ni pegado a la siguiente
    abiertas, mal, n = {}, [], 0
    for k, p, (s, tipo, ch, a, v) in ms:
        if tipo == "note_on":
            abiertas.setdefault(s, set()).add(a)
        elif tipo == "note_off":
            abiertas.get(s, set()).discard(a)
        elif s == "FM-1" and tipo == "shrub" and p % 768 and a:
            n += 1
            mal += [(k, p)] if abiertas.get(s) else []
    revisa(f"el parche cambia solo en un silencio ({n} cambios)", n > 0 and not mal, mal[:5])
    largas = [len(m[3]) for _k, p, m in ms if m[1] == "freak" and p % 768]
    revisa("a la MicroFreak nunca le llega de una vez una lista que se manda doble", max(largas) < 20, max(largas))
    fin = []
    e.stop(lambda *m: fin.append((0, 0, m)))
    revisa("detenida no muestra una frase que no suena, y «Muta ya» no hace nada", not (e.charla.estado() or {}).get("esc") and not e.charla.hacer("muta", e.pos))
    revisa("al parar no queda ninguna nota sonando", not colgadas(ms + fin), colgadas(ms + fin))
    vol = [v for _k, _p, m in ms + fin if m[1] == "freak" for n, v in m[3] if n == microfreak.VOLUMEN]
    revisa("las repeticiones de la MicroFreak bajan y el volumen vuelve al máximo", min(vol) < 30000 and vol[-1] == 32767, vol[-3:])
    # un FX solo
    e = estudio.Estudio(arreglo(conv(bolsas={"freak": FX[:1]})))
    e.start()
    ms = toca(e, 700)
    revisa("con un solo FX no se cambia nunca de parche", not any(x[0] == "parche" for x in sum(e.charla.st["plan"]["t"].values(), [])))
    sin, con = estudio.Estudio(arreglo()), estudio.Estudio(arreglo(conv()))
    revisa("sin bolsa cada máquina sigue con el sonido que ya tenía su pista", microfreak.estado_en(con.mensajes, 1) == microfreak.estado_en(sin.mensajes, 1) and shrub_partido(con, 1) == shrub_partido(sin, 1))
    # sin tiempo: se queda con el que tiene
    c = C.validar(conv(q=C.lee("0k* 2k* 4k* 6k* 8k* 10k* 12k* 14k*"), r=C.lee("0k* 2k* 4k*"), bolsas={"freak": FX[:5]}, voces={"freak": {"pista": "sec0", "larga": False}}))
    z = zona(c)
    z["pulso"] = .004                                   # tan rápido que nunca alcanza
    p = C.planear(z, c, {f"{k}{i}": (i // 2) % 5 for k in "qr" for i in range(16)}, [], {})
    revisa("si no alcanza el tiempo, sigue con un solo sonido y toca todos los golpes", not any(x[0] == "parche" for x in sum(p["t"].values(), [])) and len(p["golpes"]) == 11)


def en_vivo():
    e = estudio.Estudio(arreglo(conv(mcada=0, cada=2)))
    e.activo = True
    e.start()
    ms = toca(e, 100)
    revisa("sin mutación suena lo escrito", e.charla.estado()["original"])
    assert e.charla.hacer("muta", e.pos)
    st = e.charla.estado()
    revisa("«Muta ya» no toca lo que ya sonó", st["q"] == e.conv_zonas[0]["c"]["q"] and not (st["original"] and not e.charla.st["sig"]))
    ms += toca(e, 192)
    revisa("y la vuelta siguiente va entera con lo nuevo", not e.charla.estado()["original"] and e.charla.st["sig"] is None)
    e.charla.hacer("volver", e.pos)
    ms += toca(e, 192)
    revisa("«Volver» regresa a lo escrito", e.charla.estado()["original"])
    e = estudio.Estudio(arreglo(conv(mcada=1, cada=2, bolsas={"freak": FX[:5]})))
    e.activo = True
    e.arreglo["loop"] = {"activo": True, "desde": 0, "hasta": 8}
    e.start()
    ms = toca(e, 500)
    e.charla.hacer("congelar", e.pos)
    ms += toca(e, 192)
    a = json.dumps([e.charla.st["frase"], e.charla.st["fx"]])
    ms += toca(e, 768 * 2)
    revisa("congelada no muta ni sortea", a == json.dumps([e.charla.st["frase"], e.charla.st["fx"]]))
    e.charla.hacer("congelar", e.pos)
    ms += toca(e, 400)
    revisa("al soltarla sigue mutando", a != json.dumps([e.charla.st["frase"], e.charla.st["fx"]]))
    # cambiar el tema con la conversación sonando: nada colgado, y apagarla devuelve su pista
    rng = random.Random(1)
    for k in range(24):
        ms += toca(e, rng.randrange(5, 90))
        e.adoptar(e.compilar_aparte(dict(arreglo(conv(aire=rng.randrange(100), cada=rng.choice((2, 4)), on=k % 5 != 4, mcada=1, bolsas={"freak": FX[:3]})), activo=True, loop=e.arreglo["loop"]), None))
        e.soltar_lo_quitado(lambda *m: ms.append((0, 0, m)))
    ms += toca(e, 50)
    e.stop(lambda *m: ms.append((0, 0, m)))
    revisa("editarla mientras suena no deja notas colgadas", not colgadas(ms), colgadas(ms))
    # una falla a mitad de camino no para el reloj
    e = estudio.Estudio(arreglo(conv(mcada=1, cada=2)))
    e.start()
    toca(e, 50)
    bueno, C.mutar = C.mutar, lambda *a, **k: 1 / 0
    nivel, C.log.disabled = C.log.disabled, True
    try:
        ms = toca(e, 600)
    finally:
        C.mutar, C.log.disabled = bueno, nivel
    revisa("si una mutación falla, sigue sonando la vuelta que iba", sum(m[1] == "note_on" and m[0] == "MC-101" and m[2] == 1 for _k, p, m in ms if p > 300) > 2)


def armonia():
    e = estudio.Estudio(arreglo(conv(mcada=0)))
    z = e.conv_zonas[0]
    revisa("sigue los acordes del tema", len({x[0] for x in z["alturas"]}) > 1, [x[0] for x in z["alturas"]])
    e.start()
    ms = toca(e, 760)
    esc = {n % 12 for _, xs in z["alturas"] for n in xs}
    revisa("y sus notas son de la escala", all(m[3] % 12 in esc for _k, _p, m in ms if m[1] == "note_on" and (m[0], m[2]) in z["dest"].values()))
    filtro = lambda b: [m for _k, _p, m in toca_con(b) if m[1] == "control_change" and m[0] == "MC-101" and m[3] == 74]   # noqa: E731
    revisa("el brillo abre el filtro de la MC-101 y al salir vuelve", filtro(90)[0][4] > 110 and len(filtro(90)) >= 2)


def en_pads():
    revisa("los pads vienen apagados, también en lo ya guardado", C.validar(conv())["pads"] == {"canal": 0, "desde": 36})
    sin = estudio.Estudio(arreglo())
    c = conv(mcada=1, cada=2, pads={"canal": 5}, voces={}, bolsas={"freak": FX[:3]}, brillo=90)
    e = estudio.Estudio(arreglo(c))
    revisa("en una sola pista Drum no toca ninguna otra máquina", (e.eventos, e.mensajes, e.autos) == (sin.eventos, sin.mensajes, sin.autos))
    suyas = lambda ms: [(k, m) for k, _p, m in ms if (m[0], m[2]) == ("MC-101", 4)]   # noqa: E731
    e.charla.azar = random.Random(2)
    e.activo = True
    e.arreglo["loop"] = {"activo": True, "desde": 0, "hasta": 8}
    e.start()
    ms = toca(e, 768 * 4)
    on = [(k, m[3], m[4]) for k, m in suyas(ms) if m[1] == "note_on" and m[4]]
    revisa("toda la conversación sale por ese canal, en los 16 pads", {n for _, n, _ in on} <= set(range(36, 52)) and len({n for _, n, _ in on}) >= 12 and {(n - 36) // 4 for _, n, _ in on} == {0, 1, 2, 3}, sorted({n for _, n, _ in on}))
    pasos = sorted({k // C.PASO for k, _, _ in on})
    fuertes = sorted({k for k, _, v in on if v >= 85})
    revisa("sin golpes pegados, y las repeticiones bajan", not any(b - a == C.PASO for a, b in zip(fuertes, fuertes[1:])) and min(v for _, _, v in on) < 60, pasos[:20])
    e.stop(lambda *m: ms.append((0, 0, m)))
    revisa("y no queda ningún pad sonando", not colgadas(ms), colgadas(ms))
    z = estudio.Estudio(arreglo(dict(c, q=C.lee("10a*"), r=C.lee("0m 6k"), mcada=0))).conv_zonas[0]
    f = C.copia(z["c"])
    f["q"][10]["n"] = 2
    p = C.planear(z, f, {}, [], {})
    revisa("un golpe puede quedar en su pad, y suena entero", p["t"][60][0][:3] == ("pad", "mc1", 38) and sum(p["t"].values(), [])[-1][4] > 48, p["t"])
    for vel in (0, 1, 15):
        assert C.validar(conv(pads={"canal": vel, "desde": 999}))["pads"] == {"canal": vel, "desde": 112}
    a = arreglo(c)
    a["pistas"].append(dict(a["pistas"][0], id="kit-x", tipo="kit", salida="MC-101", canal=5))
    k = estudio.Estudio(a)
    revisa("no se mete en el canal de la batería", not k.conv_zonas, [p for p in k.arreglo["pistas"] if p["id"] == "kit-x"])


def toca_con(b):
    e = estudio.Estudio(arreglo(conv(brillo=b)))
    e.start()
    return toca(e, 780)


def navegador():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Falta playwright: se salta la pantalla")
        return
    ruta = tempfile.mkdtemp() + "/config.toml"
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    config = cargar(ruta)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    salio, errores = [], []
    ctx = Contexto(Motor(config, lambda *a: salio.append(a)), PuertosFalsos(salidas(config)), threading.RLock(), ruta, config)
    crear_servidor(ctx, puerto)
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": os.environ["CHROME"], "args": ["--no-sandbox"]} if os.environ.get("CHROME") else {}))
        pg = b.new_page(viewport={"width": 1600, "height": 1000})
        pg.on("pageerror", lambda e: errores.append(str(e)))

        def quieto():
            pg.wait_for_timeout(150)
            pg.wait_for_function("!enVuelo && !relojG && !pendiente", timeout=30000)
            pg.wait_for_timeout(60)
        conv_ = lambda: next(e for e in ctx.estudio.arreglo["obra"]["escenas"] if e["id"] == pg.evaluate("U.esc")).get("conv")   # noqa: E731
        ve = lambda: pg.evaluate("api('/api/estudio/estado').then((e) => Conversa.mira(e.conv))")   # noqa: E731
        foto = lambda n: os.environ.get("FOTO") and pg.screenshot(path=f"{os.environ['FOTO']}_{n}.png")   # noqa: E731

        def anda(n):
            with ctx.candado:
                for _ in range(n):
                    ctx.estudio.tick(lambda *a: salio.append(a))
        pg.goto(f"http://127.0.0.1:{puerto}/pantalla")
        pg.click("text=Empezar un tema")
        pg.click("dialog >> text=Empezar")
        quieto()
        antes = json.dumps(ctx.estudio.arreglo["regiones"])
        pg.click("#b-conv")
        revisa("abrir el panel no cambia el tema", conv_() is None and json.dumps(ctx.estudio.arreglo["regiones"]) == antes)
        pg.click("#cv-on")
        quieto()
        v = conv_()["voces"]
        revisa("al prenderla, cada sonido queda en su máquina", ctx.estudio.conv_zonas[0]["dest"]["freak"][0] == "MicroFreak" and ctx.estudio.conv_zonas[0]["dest"]["fm1"][0] == "FM-1"
               and {ctx.estudio.conv_zonas[0]["dest"][x][0] for x in ("mc1", "mc2")} == {"MC-101"} and v["mc1"]["pista"] != v["mc2"]["pista"], v)
        pg.click("#cv-bmc2")
        for _ in range(2):
            pg.click("#cv-q14")
            quieto()
        uno = conv_()["q"][14]
        pg.click("#cv-q14")
        quieto()
        revisa("un toque pone, otro le da delay, otro borra", uno == {"v": "mc2", "e": True} and conv_()["q"][14] is None, uno)
        pg.wait_for_selector("#cv-masfreak option:nth-child(1)", state="attached")
        for i in range(3):
            pg.select_option("#cv-masfreak", value=pg.evaluate("String(Freak.lista().map((x, i) => [x, i]).filter(([x]) => x.tipo === 'fx')[%d][1])" % i))
            quieto()
        revisa("la bolsa junta varios FX de la MicroFreak", len(conv_()["bolsas"]["freak"]) == 3)
        pg.click("#cv-bfreak")
        pg.select_option("#cv-fx", "1")
        pg.click("#cv-q12")
        quieto()
        revisa("un golpe puede quedar siempre con el mismo", conv_()["q"][12].get("fx") == 1, conv_()["q"][12])
        for x in ("#cv-cada-2", "#cv-mcada-1"):
            pg.click(x)
            quieto()
        with ctx.candado:
            ctx.estudio.activo = ctx.estudio.arreglo["activo"] = True
            desde = ctx.estudio.conv_zonas[0]["ini"] // 96
            ctx.estudio.arreglo["loop"] = {"activo": True, "desde": desde, "hasta": desde + 8}
            ctx.estudio.start()
        anda(192 * 3 + 10)
        ve()
        st = ctx.estudio.charla.estado()
        dibuja = pg.evaluate("[...'qr'].map((k) => [...Array(16)].map((_, i) => document.getElementById('cv-' + k + i).classList.contains('on')))")
        revisa("la pantalla muestra la frase ya mutada que suena", dibuja == [[bool(c) for c in st[k]] for k in "qr"] and not st["original"])
        foto("viva")
        pg.click("#cv-hielo")
        pg.wait_for_timeout(200)
        revisa("«Congelar» llega al motor", ctx.estudio.charla.helado and pg.get_attribute("#cv-hielo", "aria-pressed") == "true")
        st = ctx.estudio.charla.estado()
        pg.click("#cv-queda")
        quieto()
        revisa("«Quedarme con esta» la deja escrita", (conv_()["q"], conv_()["r"]) == (st["q"], st["r"]))
        pg.click("#cv-oq")
        quieto()
        revisa("«Otra» cambia solo la pregunta", conv_()["q"] != st["q"] and conv_()["r"] == st["r"])
        pg.click("#undo")
        quieto()
        revisa("y se deshace", conv_()["q"] == st["q"])
        pg.click("#cv-lr")
        quieto()
        revisa("«Fijar» apaga «Otra» en esa mitad", conv_()["lr"] and pg.is_disabled("#cv-or") and not pg.is_disabled("#cv-oq"))
        pg.click("#cv-drum")
        quieto()
        pg.click("#cv-bmc2")
        pg.select_option("#cv-pal", "1")
        pg.click("#cv-q2")
        quieto()
        z = ctx.estudio.conv_zonas[0]
        revisa("«Todo en una pista Drum» deja todo en un canal libre de la MC-101", len(set(z["dest"].values())) == 1 and z["dest"]["freak"][0] == "MC-101" and not pg.query_selector("#cv-pfreak") and conv_()["q"][2] == {"v": "mc2", "e": False, "n": 1}, (z["dest"], conv_()["q"][2]))
        foto("pads")
        for ancho in (390, 820):
            pg.set_viewport_size({"width": ancho, "height": 844})
            pg.wait_for_timeout(150)
            revisa(f"cabe a {ancho} px", pg.evaluate("document.documentElement.scrollWidth <= innerWidth && document.getElementById('cv-frase').scrollWidth <= document.getElementById('cv-frase').clientWidth + 1"))
            foto(f"{ancho}")
        b.close()
    revisa("sin errores en la página", not errores, errores)


if __name__ == "__main__":
    for f in (frases, apagada, suena, en_vivo, armonia, en_pads, navegador):
        f()
    print("\n" + (f"{len(fallas)} FALLAS: " + ", ".join(fallas) if fallas else "Todo bien"))
    sys.exit(bool(fallas))
