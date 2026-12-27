"""Yantra Estudio (etapa 1): captura de clips, el arreglo y el reproductor con el reloj del motor.

  python3 -m pruebas.estudio            desde la carpeta goa-engine
"""
import os
import tempfile

os.environ["GOA_ESTUDIO"] = os.path.join(tempfile.mkdtemp(), "estudio.json")

from goa import estudio  # noqa: E402
from goa.config import cargar  # noqa: E402
from goa.motor import Motor  # noqa: E402

from .dialogo import ok  # noqa: E402

CFG = cargar(os.path.join(os.path.dirname(__file__), "..", "config.ejemplo.toml"))


def motor_que_anota(cfg):
    notas = []
    ref = {}
    m = Motor(cfg, lambda sal, tipo, canal, n, v: notas.append((ref["m"].tick, sal, tipo, canal, n, v)) if "m" in ref else None)
    ref["m"] = m
    m.estudio = estudio.Estudio(None)
    return m, notas


def tocar(m, pulsos, disparo=True):
    for t in range(pulsos):
        m.reloj()
        if disparo and t % 96 == 1:
            for c in sorted(m.disparos):
                if m.disparos[c].raiz is None:
                    m.nota_on(c, 41)


if __name__ == "__main__":
    todo = True
    print("Captura")
    a = estudio.capturar(CFG, "sec0", 4)
    b = estudio.capturar(CFG, "sec0", 4)
    todo &= ok(a["notas"] and a == b, f"la secuencia A da {len(a['notas'])} notas en 4 compases, igual cada vez (misma seed)")
    todo &= ok(all(0 <= t < 4 * 96 and d >= 1 for t, _n, _v, d in a["notas"]), "todas las notas caen dentro del clip")
    p = estudio.capturar(CFG, "pads", 2)
    todo &= ok(p["notas"] and all(t == 0 for t, *_ in p["notas"]), f"los pads sostenidos entran en el uno ({len(p['notas'])} notas)")
    try:
        estudio.capturar(CFG, "nada", 2)
        todo &= ok(False, "un motor que no existe se rechaza")
    except ValueError:
        todo &= ok(True, "un motor que no existe se rechaza")

    print("Arreglo")
    arr = estudio.nuevo(CFG)
    todo &= ok([x["id"] for x in arr["pistas"]] == ["sec0", "sec1", "bajo", "pads", "looper", "bateria"], "una pista por motor, con el Looper y la batería")
    arr["clips"]["c1"] = estudio.capturar(CFG, "sec0", 2)
    arr["regiones"] = [{"id": "r1", "pista": "sec0", "clip": "c1", "inicio": 1, "largo": 3, "transponer": 2},
                       {"id": "r2", "pista": "fantasma", "clip": "c1", "inicio": 0, "largo": 1}]
    v = estudio.validar(arr)
    todo &= ok(len(v["regiones"]) == 1, "una región en una pista que no existe se descarta")
    sucio = dict(arr, regiones=[{"id": "x", "pista": "sec0", "clip": "c1", "inicio": -5, "largo": 99999, "transponer": 300}])
    r = estudio.validar(sucio)["regiones"][0]
    todo &= ok(r["desde"] == 0 and r["pasos"] == 1024 * 16 and r["transponer"] == 24, "los números fuera de rango se acotan (y lo viejo en compases pasa a pasos)")
    estudio.escribir(v)
    todo &= ok(estudio.leer() == v, "se guarda y se lee igual")

    print("Reproductor")
    m, notas = motor_que_anota(CFG)
    v["activo"] = True
    m.estudio.poner(v)
    m.start()
    tocar(m, 96 * 5)
    ons = [x for x in notas if x[2] == "note_on" and x[5] > 0]
    clip = v["clips"]["c1"]["notas"]
    esperado = [96 + t for t, *_ in clip] + [96 + 192 + t for t, *_ in clip if t < 96]
    todo &= ok([x[0] for x in ons] == esperado, f"toca la región desde el compás 2 y repite el clip ({len(ons)} notas)")
    todo &= ok(all(x[1] == "FM-1" and x[3] == 3 for x in ons), "por la salida y el canal de la pista")
    todo &= ok([x[4] for x in ons][:len(clip)] == [n + 2 for _t, n, *_ in clip], "con la transposición de la región")
    offs = [x for x in notas if x[2] == "note_off" or (x[2] == "note_on" and x[5] == 0)]
    todo &= ok(len(offs) >= len(ons), "cada nota se apaga")
    generadas = [x for x in notas if x[1] != "FM-1"]
    todo &= ok(not generadas, "con el modo Estudio el motor no genera nada más")

    print("Mute, solo y loop")
    m, notas = motor_que_anota(CFG)
    w = estudio.validar(dict(v, pistas=[dict(x, mute=x["id"] == "sec0") for x in v["pistas"]]))
    w["activo"] = True
    m.estudio.poner(w)
    m.start()
    tocar(m, 96 * 4)
    todo &= ok(not [x for x in notas if x[2] == "note_on"], "la pista en mute no suena")
    m, notas = motor_que_anota(CFG)
    w = estudio.validar(dict(v, loop={"activo": True, "desde": 1, "hasta": 2}))
    w["activo"] = True
    m.estudio.poner(w)
    m.start()
    tocar(m, 96 * 3)
    ons = [x[0] for x in notas if x[2] == "note_on" and x[5] > 0]
    primeras = [t for t, *_ in clip if t < 96]
    todo &= ok(ons == primeras + [96 + t for t in primeras] + [192 + t for t in primeras],
               "el loop de un compás parte en su inicio y repite")

    print("Prender el modo con el tema sonando")
    m, notas = motor_que_anota(CFG)
    w = estudio.validar(v)
    m.estudio.poner(w)
    m.start()
    tocar(m, 96 + 40)
    antes = len(notas)
    todo &= ok(antes > 0, f"sin el modo, el motor genera ({antes} mensajes)")
    m.apagar_todo()
    m.estudio.activo = True
    m.estudio.corriendo = False
    notas.clear()
    tocar(m, 56 + 96 * 2)
    ons = [x[0] for x in notas if x[2] == "note_on" and x[5] > 0]
    todo &= ok(ons and min(ons) >= 192 and all(x[1] == "FM-1" for x in notas if x[2] == "note_on" and x[5] > 0),
               "entra en el compás siguiente, alineado con el reloj")

    print("Silencios (cortar el bajo antes del fill)")
    largas = {"nombre": "largas", "compases": 1, "notas": [[t, 40, 100, 24] for t in range(0, 96, 24)]}
    base = estudio.validar(dict(v, clips={"b": largas}, partes=[{"nombre": "A", "compases": 2}, {"nombre": "B", "compases": 2}],
                                regiones=[{"id": "r", "pista": "bajo", "clip": "b", "inicio": 0, "largo": 4}]))

    def notas_de(arr):
        e = estudio.Estudio(arr)
        return sorted((t, d) for t, evs in e.eventos.items() for (_s, _c, _n, _v, d) in evs)

    todas = notas_de(base)
    todo &= ok(len(todas) == 16, "sin silencios: 16 negras en 4 compases")
    con_fin = notas_de(dict(base, regiones=[dict(base["regiones"][0], calla_fin=4)]))
    todo &= ok(con_fin[-1] == (4 * 96 - 48, 24) and len(con_fin) == 15, "calla al final 4 pasos: la última negra no suena")
    antes = estudio.validar(dict(base, pistas=[dict(x, calla_antes=4) if x["id"] == "bajo" else x for x in base["pistas"]]))
    a = notas_de(antes)
    todo &= ok((168, 24) not in a and (360, 24) not in a and len(a) == 14,
               "la pista calla 4 pasos antes de cada cambio de parte (el fill suena solo)")
    corte = notas_de(dict(base, regiones=[dict(base["regiones"][0], silencios=[[2, 8]])]))
    todo &= ok(corte[0] == (0, 12) and (24, 24) not in corte and corte[1] == (48, 24),
               "un tramo pintado calla lo que cae adentro y corta la nota que entra en él")

    print("Recortar (trim)")
    reg = base["regiones"][0]
    t = notas_de(dict(base, regiones=[dict(reg, desde=2, pasos=10, recorte=4)]))
    todo &= ok(t == [(12, 24), (36, 24), (60, 12)], f"recortado por los dos lados: empieza en el paso 2 con el clip desde su paso 4 y dura 10 pasos ({t})")
    t = notas_de(dict(base, regiones=[dict(reg, desde=0, pasos=32, recorte=8)]))
    todo &= ok([x for x, _ in t] == [0, 24, 48, 72, 96, 120, 144, 168], "con recorte el clip igual se repite entero después")

    print("Otros motores y el Looper")
    for mid in ("llamada", "respuesta", "texturas"):
        k = estudio.capturar(CFG, mid, 4)
        todo &= ok(k["notas"] and k["motor"] == mid, f"se captura {mid} ({len(k['notas'])} notas)")
    lp = estudio.validar(dict(base, regiones=[{"id": "l1", "pista": "looper", "slot": 3, "desde": 16, "pasos": 32},
                                              {"id": "l2", "pista": "looper", "slot": 3, "desde": 48, "pasos": 16},
                                              {"id": "l3", "pista": "looper", "slot": 7, "desde": 64, "pasos": 16}]))
    e = estudio.Estudio(lp)
    msgs = sorted((t, tipo, a, b) for t, ms in e.mensajes.items() for (_s, tipo, _c, a, b) in ms)
    todo &= ok(msgs == [(48, "program_change", 2, 0), (96, "control_change", 7, 100), (288, "control_change", 7, 100),
                        (336, "program_change", 6, 0), (384, "control_change", 7, 100), (480, "control_change", 7, 0)],
               "Looper: el slot se pide medio compás antes, sube el volumen en el uno, no repite el mismo slot y calla al terminar")
    out = []
    e.activo = True
    e.start()
    for _ in range(500):
        e.tick(lambda *x: out.append(x))
    todo &= ok(("MC-101", "program_change", 3, 2, 0) in out, "y el reproductor los manda por la pista del Looper")

    print("Generar con lo elegido en el Estudio")
    g1 = estudio.capturar(CFG, "sec0", 2, None, {"estilo": "psytrance", "figura": "rafaga", "seed": "G-1"})
    g2 = estudio.capturar(CFG, "sec0", 2, None, {"estilo": "psytrance", "figura": "rafaga", "seed": "G-1"})
    g3 = estudio.capturar(CFG, "sec0", 2, None, {"estilo": "psytrance", "figura": "rafaga", "seed": "G-2"})
    todo &= ok(g1 == g2 and g1["notas"] != g3["notas"] and g1["estilo"] == "psytrance rafaga" and g1["seed"] == "G-1",
               "estilo y figura elegidos: misma seed = mismo clip, otra seed = otro")
    b1 = estudio.capturar(CFG, "bajo", 2, None, {"estilo": "galope", "seed": "B-9"})
    todo &= ok(b1["estilo"] == "galope" and bool(b1["notas"]), "el bajo con el estilo elegido")
    try:
        estudio.capturar(CFG, "sec0", 2, None, {"estilo": "no_existe"})
        todo &= ok(False, "un estilo que no existe se rechaza")
    except ValueError:
        todo &= ok(True, "un estilo que no existe se rechaza")

    print("Explorador de mutaciones")
    from goa import mutar
    ton = mutar.tonalidad_de(CFG)
    madre = estudio.capturar(CFG, "sec0", 1)["notas"]
    a1 = mutar.mutar(madre, 96, "x1", {}, ton)
    todo &= ok(a1 == mutar.mutar(madre, 96, "x1", {}, ton) and a1 != madre, "misma seed, misma variante (y distinta de la madre)")
    todo &= ok(a1[0][:2] == sorted(madre)[0][:2], "el candado de la primera nota la deja igual")
    todo &= ok(all(n in ton.notas for _t, n, _v, _d in a1), "las notas cambiadas quedan en la escala del tema")
    menos = mutar.mutar(madre, 96, "x1", {"densidad": "menos"}, ton)
    todo &= ok(len(menos) < len(madre), f"menos densidad: {len(madre)} → {len(menos)} notas")
    largas = mutar.mutar(madre, 96, "x1", {"largo": "largas", "que": []}, ton)
    prom = lambda ns: sum(d for *_x, d in ns) / max(1, len(ns))  # noqa: E731
    todo &= ok(prom(largas) > prom(madre), f"notas largas: duración promedio {prom(madre):.0f} → {prom(largas):.0f} pulsos")
    media = mutar.mutar(madre, 96, "x1", {"velocidad": 0.5, "que": []}, ton)
    todo &= ok(media and all(t % 12 == 0 for t, *_r in media) and len(media) <= len(madre), "a ½: el trozo se estira al doble")
    cs = mutar.candidatas(madre, 96, "S", {"densidad": "menos", "largo": "largas", "velocidad": 0.5, "ritmo": "contra"}, ton, 8)
    todo &= ok(len(cs) == 8 and len({tuple(map(tuple, c["notas"])) for c in cs}) == 8, "8 candidatas distintas aunque la dirección sea extrema")

    print("Escuchar en el Estudio")
    e = estudio.Estudio(dict(base, activo=True))
    e.escucha = {"pista": "bajo", "notas": [[0, 50, 100, 6]], "compases": 1}
    e.compilar()
    ev = sorted((t, n) for t, xs in e.eventos.items() for (_s, _c, n, _v, _d) in xs)
    todo &= ok(ev[:3] == [(0, 50), (96, 50), (192, 50)] and all(n == 50 for _t, n in ev), "lo que se prueba suena en loop en su pista, en lugar de sus regiones")

    e.escucha = {"pista": "bajo", "notas": [[0, 55, 100, 6]], "compases": 1, "desde": 16, "pasos": 16, "loop": True}
    e.compilar()
    ev = sorted((t, n) for t, xs in e.eventos.items() for (_s, _c, n, _v, _d) in xs)
    todo &= ok((96, 55) in ev and (96, 40) not in ev and (0, 40) in ev and (192, 40) in ev,
               "una propuesta en un tramo suena solo ahí; antes y después sigue lo que había")
    todo &= ok(e._loop() == (96, 192), "y el loop se ajusta solo a sus compases mientras se prueba")

    print("Tema desde cero y armonía")
    t = estudio.tema_nuevo(CFG, "Viaje", "E", "frigio", 145, "template1")
    todo &= ok(len(t["partes"]) == 16 and t["armonia"][0]["compases"] == sum(p["compases"] for p in t["partes"]) and t["tema"]["tonica"] == "E",
               "tema nuevo desde una plantilla: 16 partes y un bloque de armonía que cubre todo")
    bl = dict(t["armonia"][0], compases=8)
    k = estudio.capturar(CFG, "sec0", 4, None, {"estilo": "clasico", "seed": "H1"}, bl)
    ton = mutar.tonalidad_de({"musica": {"tonica": "E", "escala": "frigio"}})
    todo &= ok(k["contexto"]["tonica"] == "E" and all(n in ton.notas for _t, n, _v, _d in k["notas"]),
               f"lo generado en un bloque queda en su escala y guarda su armonía ({k['contexto']['raices']})")
    todo &= ok(estudio.mapear(64, ("E", "frigio", 0, 0), ("E", "frigio", 1, 0)) == 65 and estudio.mapear(64, ("E", "frigio", 0, 0), ("E", "frigio", 0, 2)) == 66
               and estudio.mapear(67, ("E", "frigio", 0, 0), ("F", "frigio", 0, 0)) == 68, "mapear: otro acorde, otro tono, otra tónica")
    arr = dict(t, clips={"k": k}, regiones=[{"id": "r", "pista": "sec0", "clip": "k", "desde": 0, "pasos": 64}],
               armonia=[dict(t["armonia"][0], compases=240)])
    antes = sorted((tt, n) for tt, xs in estudio.Estudio(estudio.validar(arr)).eventos.items() for (_s, _c, n, _v, _d) in xs)
    arr2 = dict(arr, armonia=[dict(t["armonia"][0], compases=240, tono=2)])
    despues = sorted((tt, n) for tt, xs in estudio.Estudio(estudio.validar(arr2)).eventos.items() for (_s, _c, n, _v, _d) in xs)
    todo &= ok(len(antes) == len(despues) and all(b == a + 2 for (_x, a), (_y, b) in zip(antes, despues)), "subir el tono del bloque sube la región (sigue la armonía)")
    arr3 = dict(arr2, regiones=[dict(arr["regiones"][0], sigue=False)])
    quieto = sorted((tt, n) for tt, xs in estudio.Estudio(estudio.validar(arr3)).eventos.items() for (_s, _c, n, _v, _d) in xs)
    todo &= ok(quieto == antes, "con «sigue la armonía» apagado suena como se grabó")
    k2 = estudio.capturar(CFG, "sec1", 4, None, {"estilo": "clasico", "seed": "H7"}, bl)
    largos = t["partes"][0]["compases"]
    arr4 = dict(arr, clips={"k": k, "k2": k2}, regiones=[{"id": "r", "pista": "sec0", "clip": "k", "desde": 0, "pasos": largos * 16},
                                                         {"id": "r2", "pista": "sec1", "clip": "k2", "desde": largos * 16, "pasos": 256}])
    X = largos * 96
    def notas(a):
        return sorted((tt, s_, c, n) for tt, xs in estudio.Estudio(estudio.validar(a)).eventos.items() for (s_, c, n, _v, _d) in xs)
    sin = notas(arr4)
    for estilo in ("suave", "eco", "meta"):
        con = notas(dict(arr4, mezcla=[{"id": "x", "desde": (largos - 4) * 16, "hasta": largos * 16, "tipo": estilo, "filtro": True}]))
        zona = (X, X + 384) if estilo == "eco" else (X - 384, X)
        dentro = lambda xs: [e for e in xs if zona[0] <= e[0] < zona[1]]
        todo &= ok(dentro(con) != dentro(sin) and [e for e in con if e[0] < X - 384] == [e for e in sin if e[0] < X - 384],
                   f"relevo {estilo}: cambia la mezcla solo alrededor del cambio de parte")
    fill = {"id": "t", "desde": largos * 16 - 16, "hasta": largos * 16, "hueco": ["sec0", "sec1"]}
    con = notas(dict(arr4, mezcla=[{"id": "x", "desde": (largos - 4) * 16, "hasta": largos * 16, "tipo": "suave"}], transiciones=[fill]))
    todo &= ok(not [e for e in con if X - 96 <= e[0] < X], "un corte puesto encima del relevo sigue mandando")
    estudio.guardar_tema(estudio.validar(arr), "Mi viaje")
    lista = estudio.temas()
    todo &= ok(any(x["nombre"] == "Mi viaje" for x in lista) and estudio.abrir_tema("Mi viaje")["tema"]["nombre"] == "Mi viaje", "guardar y abrir temas")

    print("Baterías de la Circuit")
    from goa import beats
    b = beats.beat("psy", 4, "S1")
    todo &= ok(b == beats.beat("psy", 4, "S1") and b != beats.beat("psy", 4, "S2"), "beat: misma seed, mismo beat; otra seed, otro")
    bombos = [t for t, n, _v, _d in b if n == 60 and t < 96]
    cajas = [t for t, n, v, _d in b if n == 62 and v > 90 and t < 96]
    todo &= ok(bombos[:4] == [0, 24, 48, 72] and cajas == [24, 72], "psy: bombo en negras y caja en 2 y 4")
    todo &= ok(not [1 for _t, n, *_r in beats.beat("intro_bombo", 4, "S1") if n == 62], "intro: sin caja")
    todo &= ok(not [1 for _t, n, *_r in beats.beat("sin_bombo", 4, "S1") if n in (60, 62)], "break: sin bombo ni caja")
    f = beats.fill("bombo", 8, "F", compases=1)
    todo &= ok(all(n in (60, 62, 64, 65) for _t, n, *_r in f) and max(t for t, *_r in f) < 96 and any(n == 60 and t >= 48 for t, n, *_r in f),
               "fill de bombo al final del compás, solo con las Drums")
    todo &= ok(any(t < 48 and n == 62 for t, n, *_r in f), "antes del fill sigue el beat")
    k2 = beats.beat("psy", 1, "K", papeles=["caja", "bombo", "hat", "capa"])
    todo &= ok([n for t, n, *_r in k2 if t == 0 and n in (60, 62)] == [62], "el papel de cada Drum se respeta (bombo en la Drum 2)")
    ba = dict(base, pistas=[x for x in base["pistas"] if x["id"] != "bateria"] + [{"id": "bateria", "nombre": "Batería", "salida": "Circuit", "canal": 10, "tipo": "bateria", "samples": [3, 21, 32, -1]}],
              clips=dict(base["clips"], kb={"nombre": "Beat", "motor": "bateria", "compases": 1, "notas": b[:20]}),
              regiones=base["regiones"] + [{"id": "rb", "pista": "bateria", "clip": "kb", "desde": 0, "pasos": 16, "transponer": 5}])
    ba = estudio.validar(ba)
    todo &= ok(ba["pistas"][-1]["tipo"] == "bateria" and ba["pistas"][-1]["samples"] == [3, 21, 32, -1], "la pista de batería guarda su kit")
    e = estudio.Estudio(dict(ba, activo=True))
    out = []
    e.start()
    for _ in range(100):
        e.tick(lambda *x: out.append(x))
    todo &= ok(("Circuit", "control_change", 9, 8, 3) in out and ("Circuit", "control_change", 9, 18, 21) in out
               and not [x for x in out if x[1] == "control_change" and x[3] == 50],
               "al empezar elige los samples del kit (y deja la Drum que no sabe)")
    todo &= ok(any(x[:4] == ("Circuit", "note_on", 9, 60) for x in out) and not [x for x in out if x[0] == "Circuit" and x[1] == "note_on" and x[3] == 65 + 5],
               "toca las Drums por el canal 10 sin transponer ni seguir la armonía")

    # Carril FX: un crash en la Drum 2 (la caja) con su sample, que deja sonar 1 compás y después vuelve el sample del kit.
    caja = [[t * 6, 62, 40, 3] for t in range(0, 32, 2)]
    bf = estudio.validar(dict(ba, pistas=[dict(x, golpes=[[16, 2, 40, 120, 16], [16, 2, 41, 99], ["x"]]) if x["id"] == "bateria" else x for x in ba["pistas"]],
                              clips=dict(ba["clips"], kb={"nombre": "Ghosts", "motor": "bateria", "compases": 2, "notas": caja}),
                              regiones=[r for r in ba["regiones"] if r["id"] != "rb"] + [{"id": "rb", "pista": "bateria", "clip": "kb", "desde": 0, "pasos": 64}]))
    pb = bf["pistas"][-1]
    e = estudio.Estudio(dict(bf, activo=True)); out = []; e.start()
    for _ in range(4 * 96):
        e.tick(lambda *x: out.append((e.pos,) + x))
    todo &= ok(pb["golpes"] == [[16, 2, 41, 99, 0]] or pb["golpes"] == [[16, 2, 40, 120, 16]], "golpes FX: uno por paso y Drum")
    pb2 = dict(pb, golpes=[[16, 2, 40, 120, 16]])
    bf2 = dict(bf, pistas=bf["pistas"][:-1] + [pb2])
    e = estudio.Estudio(dict(bf2, activo=True)); out = []; e.start()
    for _ in range(4 * 96):
        e.tick(lambda *x: out.append((e.pos,) + x))
    cc = [(o[0], o[5]) for o in out if o[2] == "control_change" and o[4] == 18]
    golpes = [o[0] for o in out if o[2] == "note_on" and o[4] == 62]
    todo &= ok(not [c for c in cc if c[0] > 0] and 96 in golpes and not [t for t in golpes if 96 < t < 192] and 204 in golpes,
               "el golpe FX suena en su Drum (sin cambiar sample) y deja sonar 1 compás (calla la caja)")
    gh = beats.beat("psy", 2, "G", caja="ghosts")
    todo &= ok(not [n for t, n, *_r in gh if n == 62 and (t // 6) % 16 in (4, 12)] and bool([n for t, n, *_r in gh if n == 62]),
               "caja «la lleva el Looper»: solo ghosts, sin el 2 y el 4")

    # Motor de ritmos (0.201.0): el bombo nunca deja de acompañar; varía sumando o desplazando 1-2 pasos.
    bv = beats.beat("psy", 16, "V1", variacion=1.0, cada=4)
    por_c = [[(t // 6) % 16 for t, n, *_r in bv if n == 60 and t // 96 == c] for c in range(16)]
    negras_ok = all(sum(1 for x in pc if x in (0, 4, 8)) == 3 and any(x in (11, 12, 13, 14) for x in pc) for pc in por_c)
    despl = [c for c, pc in enumerate(por_c) if 12 not in pc and 8 in pc]
    todo &= ok(negras_ok and all(c % 4 == 3 for c in despl), "bombo: 4 golpes en todos los compases; lo desplazado, solo al final de la frase")
    todo &= ok(len({str(beats.beat("psy", 4, f"S{k}", variacion=0.8)) for k in range(8)}) == 8, "8 seeds, 8 beats distintos")
    kit = beats.beat("goa", 4, "K1", papeles=list(beats.ROLES), notas=list(range(36, 44)), solo_capas=True, densidad=0.7)
    usadas = {n for _t, n, *_r in kit}
    todo &= ok(not usadas & {36, 37, 38} and len(usadas & {39, 40, 41, 42, 43}) >= 3, "kit sobre la Circuit: sin bombo, caja ni hats; con shaker, ride y percusiones")
    perc_sobre_bombo = [t for t, n, *_r in kit if n in (42, 43) and (t // 6) % 4 == 0 and t % 6 == 0]
    todo &= ok(not perc_sobre_bombo, "las percusiones no caen encima del bombo")
    sw = beats.beat("psy", 2, "W", swing=1.0)
    todo &= ok(all(t % 6 == 0 for t, n, v, _d in sw if n == 60 or (n == 62 and v > 90)) and any(t % 6 for t, n, *_r in sw if n == 64),
               "swing: corre los hats, no el bombo ni la caja")
    mt = beats.beat("medio_tiempo", 2, "M")
    todo &= ok([t // 6 for t, n, v, _d in mt if n == 62 and v > 100 and t < 96] == [8], "medio tiempo: caja en el 3")
    br = beats.beat("breaks", 4, "B")
    todo &= ok([(t // 6) % 16 for t, n, *_r in br if n == 60 and t < 96][:4] == [0, 4, 8, 12], "breaks híbrido: el break va sobre el bombo psy")

    # Seeds por voz (0.202.0): cambiar la de una voz no mueve las demás; la MC-101 sigue al mismo beat.
    k = lambda x, n: [e for e in x if e[1] == n]
    s1, s2 = beats.beat("goa", 4, "X", seeds={"hats": "H1"}), beats.beat("goa", 4, "X", seeds={"hats": "H2"})
    todo &= ok(k(s1, 60) == k(s2, 60) and k(s1, 62) == k(s2, 62) and k(s1, 64) != k(s2, 64), "otra seed de hats: el bombo y la caja quedan")
    filas_mc = list(beats.ROLES)
    mc1 = beats.beat("goa", 4, "X", papeles=filas_mc, notas=list(range(36, 44)), solo_capas=True, seeds={"hats": "H1"})
    mc2 = beats.beat("goa", 4, "X", papeles=filas_mc, notas=list(range(36, 44)), solo_capas=True, seeds={"hats": "H2", "perc": "P9"})
    todo &= ok(k(mc1, 40) == k(mc2, 40) and (k(mc1, 42) + k(mc1, 43)) != (k(mc2, 42) + k(mc2, 43)), "el kit de la MC: sus voces con su propia seed")
    # Variedad (0.274.0): en todos los estilos las opciones son ritmos distintos, no la misma línea con otros acentos.
    NK = list(range(36, 44))
    for est in beats.ESTILOS:
        ops = beats.variadas([beats.beat(est, 8, f"V{q}", papeles=filas_mc, notas=NK) for q in range(24)], 6, lambda x: x)
        dif = [beats.distancia(x, y) for q, x in enumerate(ops) for y in ops[q + 1:]]
        lineas = {n: len({str([t for t, m_, *_r in beats.beat(est, 4, f"L{q}", papeles=filas_mc, notas=NK) if m_ == n]) for q in range(20)}) for n in (38, 40)}
        todo &= ok(sum(dif) / len(dif) > 0.45 and (est == "intro_bombo" or lineas[40] >= 10) and lineas[38] >= 10, f"variedad de «{est}»: {round(100 * sum(dif) / len(dif))} % {lineas}")
    pc_ = beats.beat("goa", 4, "D")
    sd_ = beats.seeds_de("D")
    mc_ = beats.entrelazar(beats.beat("goa", 4, "D", papeles=filas_mc, notas=NK), filas_mc, NK, pc_, list(beats.PAPELES), None, "goa", 4, sd_, 0.6)
    hc, hm = {t // 6 for t, n, *_r in pc_ if n == 64}, {t // 6 for t, n, *_r in mc_ if n == 38}
    todo &= ok(bool(hm) and (len(hc) > 44 or not hc & hm), "Circuit + MC: el hat de la MC va en los huecos, no doblado")
    # Escuchar un beat en dos pistas a la vez (Circuit + MC-101) en el tramo.
    bj = estudio.validar(dict(ba, pistas=ba["pistas"] + [{"id": "mc", "nombre": "MC kit", "salida": "MC-101", "canal": 8, "tipo": "kit"}]))
    e = estudio.Estudio(dict(bj, activo=True))
    e.escucha = {"pista": "bateria", "notas": [[0, 60, 110, 3]], "compases": 1, "desde": 0, "pasos": 16, "loop": True,
                 "junto": [{"pista": "mc", "notas": [[12, 42, 80, 3]]}]}
    e.compilar()
    suenan = {(x[0], x[2]) for t in e.eventos for x in e.eventos[t] if t < 96}
    todo &= ok(("Circuit", 60) in suenan and ("MC-101", 42) in suenan, "la propuesta de beat suena en la Circuit y en la MC-101 a la vez")

    # Giro al cerrar la frase (0.206.0): todo se desplaza en paralelo en el último compás y vuelve a la i.
    TPC, TP = estudio.TICKS_POR_COMPAS, estudio.TICKS_PASO
    ag = estudio.nuevo(CFG)
    ag["partes"] = [{"nombre": "A", "compases": 16}]
    ag["clips"]["g"] = {"nombre": "g", "compases": 1, "notas": [[k * TP * 4, 40, 100, TP] for k in range(4)],
                        "contexto": {"tonica": "E", "escala": "frigio", "tono": 0, "raices": [0]}}
    ag["regiones"] = [{"id": "r", "pista": "bajo", "clip": "g", "desde": 0, "pasos": 256}]
    ag["armonia"] = [{"desde": 0, "compases": 16, "tonica": "E", "escala": "frigio", "modo": "progresion", "progresion": "i_bII",
                      "cada": 16, "giro": "bVI_bII", "giro_cada": 8}]
    ag = estudio.validar(ag)
    eg = estudio.Estudio(dict(ag, activo=True)); eg.cfg = CFG; eg.compilar()
    pb = next(x for x in ag["pistas"] if x["id"] == "bajo")
    nota_en = lambda c: next(x[2] for x in eg.eventos.get(c * TPC, []) if (x[0], x[1]) == (pb["salida"], pb["canal"] - 1))
    todo &= ok([nota_en(c) for c in range(9)] == [40, 40, 40, 40, 40, 40, 48, 41, 40],
               f"giro ♭VI → ♭II → i en los dos últimos compases de cada 8 ({[nota_en(c) for c in range(9)]})")

    print("Patches, automatización y MIDI learn")
    ep = estudio.Estudio({"activo": True})
    salen = []
    for _ in range(3):   # tres vueltas del loop con el mismo patch
        ep._patch(lambda *m: salen.append(m), "FM-1", 3, 7)
    ep._patch(lambda *m: salen.append(m), "FM-1", 3, 9)
    todo &= ok(len(salen) == 2, "el patch se manda solo cuando cambia (la vuelta del loop no lo pisa)")
    pa = estudio.validar(dict(base, pistas=[dict(x, patches=[[16, 12, "Acid"], [0, 5, ""], [16, 13, "Otro"]],
                                                 auto={"74": [[0, 0], [96, 96], [50, 999]], "300": [[0, 1]]}) if x["id"] == "bajo" else x
                                          for x in base["pistas"]]))
    bj = next(x for x in pa["pistas"] if x["id"] == "bajo")
    todo &= ok(bj["patches"] == [[0, 5, ""], [16, 13, "Otro"]] and bj["auto"] == {"74": [[0, 0], [50, 127], [96, 96]]},
               "patches y curvas se limpian (uno por paso, CC válidos, valores 0-127)")
    todo &= ok(estudio.valor_en([[0, 0], [96, 96]], 48) == 48 and estudio.valor_en([[10, 5]], 3) is None and estudio.valor_en([[10, 5]], 500) == 5,
               "el valor de la curva entre puntos, antes y después")
    e = estudio.Estudio(dict(pa, activo=True, pistas=[dict(x, auto={"74": [[0, 0], [96, 96]]}) if x["id"] == "bajo" else x for x in pa["pistas"]]))
    out = []
    e.start()
    for _ in range(200):
        e.tick(lambda *x: out.append(x))
    sal = next(x for x in pa["pistas"] if x["id"] == "bajo")["salida"]
    ccs = [x[4] for x in out if x[:4] == (sal, "control_change", 3, 74)]
    pcs = [x[3] for x in out if x[:3] == (sal, "program_change", 3)]
    todo &= ok(ccs[:3] == [0, 0, 3] and ccs[-1] == 96 and ccs == sorted(ccs), f"la automatización sube el filtro de a poco ({len(ccs)} CC)")
    todo &= ok(pcs[:2] == [4, 12], "el patch se manda al empezar y cambia en su paso")
    # Grabar perillas
    e2 = estudio.Estudio(dict(pa, activo=True))
    guardado = []
    e2.al_cambiar = lambda a: guardado.append(a["rev"])
    e2.grabar(True, "touch")
    e2.start()
    for t in range(192):
        if 24 <= t < 48:
            e2.recibir(f"{sal} MIDI 1", 4, 74, t * 2)
        e2.tick(lambda *x: None)
    e2.stop(lambda *x: None)
    cur = next(x for x in e2.arreglo["pistas"] if x["id"] == "bajo")["auto"]["74"]
    todo &= ok(cur[0] == [0, 0] and [24, 48] in cur and cur[-1] == [96, 96] and bool(guardado),
               "touch: graba solo mientras se mueve la perilla (lo de antes y después queda) y se guarda")
    todo &= ok(estudio.valor_en(cur, 30) == 60, "la toma tiene los valores de la perilla")
    viejos = [[0, 10], [200, 10]]
    ts = {50: 80, 60: 90}
    todo &= ok(estudio.valor_en(estudio.mezclar_toma(viejos, ts, "touch", 0, 300), 150) == 10, "touch: después vuelve la curva de antes")
    todo &= ok(estudio.valor_en(estudio.mezclar_toma(viejos, ts, "latch", 0, 300), 150) == 90, "latch: se queda en el último valor hasta parar")
    esc = estudio.mezclar_toma(viejos, ts, "escribir", 0, 300)
    todo &= ok(estudio.valor_en(esc, 5) == 80 and estudio.valor_en(esc, 250) == 90, "escribir: reemplaza todo lo que sonó")
    # Que otra máquina no grabe en la pista que no es suya
    e3 = estudio.Estudio(dict(pa, activo=True))
    e3.grabar(True)
    e3.start()
    e3.tick(lambda *x: None)
    e3.recibir("Otra cosa", 4, 74, 50)
    e3.recibir(f"{sal} 1", 9, 74, 50)
    todo &= ok(not e3.toma, "un CC de otra máquina u otro canal no se graba en la pista")
    # MIDI learn
    e3.aprendiendo = {"pista": "bajo", "cc_destino": 71}
    e3.recibir("nanoKONTROL2 SLIDER/KNOB", 1, 16, 40)
    todo &= ok(e3.arreglo["aprender"][-1] == {"puerto": "nanoKONTROL2 SLIDER/KNOB", "canal": 1, "cc": 16, "pista": "bajo", "cc_destino": 71},
               "aprender: la próxima perilla queda asignada a la pista y el CC")
    mandado = []
    e3.recibir("nanoKONTROL2 SLIDER/KNOB", 1, 16, 99, lambda *x: mandado.append(x))
    todo &= ok(mandado == [(sal, "control_change", 3, 71, 99)] and bool(e3.toma.get(("bajo", 71))), "y después la perilla mueve ese CC en la máquina y se graba")
    todo &= ok(estudio.validar(e3.arreglo)["aprender"] == e3.arreglo["aprender"], "las asignaciones se guardan con el arreglo")

    print("Samples en la Raspberry (DAC)")
    import io
    import struct
    import wave as _wave
    from goa import sampler as smp

    def wav(n=2000, canales=1, tasa=44100, valor=16000):
        b = io.BytesIO()
        with _wave.open(b, "wb") as w:
            w.setnchannels(canales)
            w.setsampwidth(2)
            w.setframerate(tasa)
            w.writeframes(struct.pack("<" + "h" * n * canales, *([valor] * n * canales)))
        return b.getvalue()
    sp = smp.Sampler(tempfile.mkdtemp())
    nombre = sp.guardar("../Riser largo!.wav", wav())
    todo &= ok(nombre == "Riser largo.wav" and [x["nombre"] for x in sp.lista()] == ["Riser largo.wav"], "subir un .wav: nombre seguro y queda en la carpeta")
    try:
        sp.guardar("malo.wav", b"no es audio")
        todo &= ok(False, "un archivo que no es WAV se rechaza")
    except ValueError:
        todo &= ok(True, "un archivo que no es WAV se rechaza")
    todo &= ok(smp.leer_wav(wav(1000, 2, 22050)).shape == (2000, 2), "otra tasa y estéreo: se pasa a 44.1 kHz")
    sp.voces = [[sp.cargar(nombre), 0, 1.0, 0.0, sp.frame + 10]]
    bloque = struct.unpack("<" + "h" * smp.BLOQUE * 2, sp.mezclar_bloque())
    todo &= ok(bloque[0] == 0 and bloque[20] > 10000 and bloque[21] == 0, "la mezcla: empieza en su frame y va solo a la izquierda (Input 1)")
    sp.borrar(nombre)
    todo &= ok(sp.lista() == [], "borrar un sample")

    class FalsoSampler:
        ajustes = {"compensa_ms": 45}

        def __init__(self):
            self.disparos = []

        def disparar(self, nombre, vel, lado, retraso):
            self.disparos.append((pos_actual[0], nombre, vel, lado, round(retraso, 3)))

        def callar(self):
            pass
    pos_actual = [0]
    sa = estudio.validar(dict(base, pistas=base["pistas"] + [{"id": "samples", "nombre": "Samples", "salida": "DAC", "canal": 1, "tipo": "samples",
                                                               "slots": [{"muestra": "bombo.wav", "papel": "bombo"}, {"muestra": "fx.wav", "papel": "fx", "lado": "der"}]}],
                              clips=dict(base["clips"], ks={"nombre": "FX", "motor": "samples", "compases": 1, "notas": [[0, 36, 100, 3], [48, 37, 90, 3], [60, 40, 90, 3]]}),
                              regiones=base["regiones"] + [{"id": "rs", "pista": "samples", "clip": "ks", "desde": 0, "pasos": 16, "transponer": 3}],
                              loop={"activo": True, "desde": 0, "hasta": 1}))
    todo &= ok(sa["pistas"][-1]["slots"][1] == {"muestra": "fx.wav", "papel": "fx", "lado": "der"}, "la pista de samples guarda sus slots (sample, papel y lado)")
    e = estudio.Estudio(dict(sa, activo=True))
    fs = FalsoSampler()
    e.sampler = fs
    todo &= ok(e.dac == {0: [("bombo.wav", 100, "ambos")], 48: [("fx.wav", 90, "der")]}, "compila los disparos al DAC (sin transponer; un slot vacío no suena)")
    e.t_pulso = 60 / 140 / 24
    e.start()
    midi = []
    for t in range(300):
        pos_actual[0] = e.pos
        e._t_ultimo = None   # (que no mida el tempo de la prueba, que va sin esperar)
        e.tick(lambda *x: midi.append(x))
    todo &= ok(not [x for x in midi if x[0] == "DAC"], "los samples no salen por MIDI")
    fx = [d for d in fs.disparos if d[1] == "fx.wav"]
    todo &= ok(fx and fx[0][0] < 48 and abs(fx[0][0] + (fx[0][4] + 0.045) / e.t_pulso - 48) < 0.1,
               f"se pide por adelantado con el retraso justo para caer en su pulso ({fx[0] if fx else None})")
    bombos = [d[0] for d in fs.disparos if d[1] == "bombo.wav"]
    todo &= ok(bombos[0] == 0 and len(bombos) == 4 and all(b > 90 for b in bombos[1:]), f"en loop: el sample del comienzo se pide antes de volver (una vez por vuelta: {bombos})")
    rd = beats.fill("redoble", 16, "R", papeles=["bombo", "caja", "fx"], notas=[36, 37, 38])
    todo &= ok({n for _t, n, *_r in rd} <= {36, 37} and 37 in {n for _t, n, *_r in rd} and any(n == 37 and t >= 72 and t % 6 for t, n, *_r in rd),
               "rise de redoble: caja y bombo de los slots, en fusas al final")

    print("Librería de beats y nombres del pack")
    os.environ["GOA_BEATS"] = os.path.join(tempfile.mkdtemp(), "beats.json")
    os.environ["GOA_BANCOS"] = os.path.join(tempfile.mkdtemp(), "bancos.json")
    import importlib
    from goa import libreria_beats as lb, banco_circuit as bc
    importlib.reload(lb)
    importlib.reload(bc)
    k = [100] + [0] * 3 + [100] + [0] * 27
    fill = {"id": "f1", "nombre": "Redoble", "tipo": "fill", "desde": 28, "carriles": {"K": [0] * 28 + [70, 80, 90, 120], "S": [0] * 32, "H": [0] * 32, "P": [0] * 32}}
    n = lb.sumar([{"id": "b1", "nombre": "Groove", "tipo": "beat", "carriles": {"K": k, "S": [0] * 32, "H": [0, 0, 90, 0] * 8, "P": [0] * 32}},
                  fill, {"id": "vacio", "carriles": {"K": [0] * 32}}, "basura"])
    todo &= ok(n == 2 and [b["id"] for b in lb.cargar()] == ["b1", "f1"], "sumar beats del editor (descarta los vacíos y lo que no sirve)")
    lb.sumar([dict(fill, nombre="Redoble 2")])
    todo &= ok(len(lb.cargar()) == 2 and lb.cargar()[1]["nombre"] == "Redoble 2", "el mismo id se reemplaza")
    np = {"bombo": 62, "caja": 60, "hat": 64, "capa": 65}
    nb = lb.a_notas(lb.cargar()[0], np, 0, 64)
    todo &= ok([t for t, n_, *_r in nb if n_ == 62] == [0, 24, 192, 216] and len([1 for _t, n_, *_r in nb if n_ == 64]) == 16,
               "un beat va a la Drum de cada papel y se repite cada 2 compases")
    nf = lb.a_notas(lb.cargar()[1], np, 0, 16)
    todo &= ok([(t, v) for t, _n, v, _d in nf] == [(72, 70), (78, 80), (84, 90), (90, 120)], "un fill va pegado al final del tramo")
    mio = lb.de_notas(nb, np, "Mío", "top")
    todo &= ok(mio["origen"] == "mio" and mio["carriles"]["K"] == k and mio["tipo"] == "top", "lo del tramo vuelve a la librería como beat tuyo")
    todo &= ok(bc.nombres()[0] == "Mecha CHH 8" and bc.nombres()[1] == "Kick 2", "los nombres son los de tu pack (el 0 es un hat, no un bombo)")
    bc.sumar({"Otro.circuittrackspack": ["A", "B"]})
    todo &= ok(bc.nombres("Otro")[:3] == ["A", "B", "Sample 2"] and len(bc.nombres("Otro")) == 64, "subir los nombres de otro pack")

    print("Enviar a Yantra Vivo y a la Circuit")
    from goa import exportar
    ex = estudio.validar(dict(ba, tema=dict(ba["tema"], nombre="Viaje/1", circuit_proyecto=7, mc_escena=3)))
    todo &= ok(ex["tema"]["circuit_proyecto"] == 7 and ex["tema"]["mc_escena"] == 3, "el tema guarda su proyecto de la Circuit y su escena de la MC-101")
    archivo, av = exportar.exportar_vivo(ex, salidas={x["salida"] for x in ex["pistas"]}, muestras=set())
    lista = exportar.temas_vivo()
    todo &= ok(archivo == "Viaje1" and lista[0]["nombre"] == "Viaje/1" and lista[0]["circuit_proyecto"] == 7, "exportar a Yantra Vivo deja una copia del tema")
    todo &= ok(exportar.abrir_vivo("Viaje1")["regiones"] == ex["regiones"], "y se abre igual (las notas congeladas en los clips)")
    av = exportar.chequeo(dict(ex, pistas=ex["pistas"] + [{"id": "s", "nombre": "Samples", "tipo": "samples", "salida": "DAC", "canal": 1,
                                                            "slots": [{"muestra": "no_esta.wav"}]}]), salidas={"Circuit"}, muestras=set())
    textos = " | ".join(t for _n, t in av)
    todo &= ok("falta el sample no_esta.wav" in textos and "no está en la configuración" in textos, f"el chequeo avisa samples y salidas que faltan")
    cc = exportar.cancion_circuit(ex)
    todo &= ok(cc["sounds"]["drum1"]["sample"] == 3 and "drum4" not in cc["sounds"] and cc["scale"]["type"] == "phrygian" and cc["bpm"] == ex["tema"]["bpm"],
               "el proyecto de la Circuit lleva el kit, la escala y el BPM del tema")
    exportar.borrar_vivo("Viaje1")
    todo &= ok(exportar.temas_vivo() == [], "sacar un tema del vivo")

    print("Yantra Vivo: setlist, partes y puentes")
    from goa import vivo as vv
    def tema_vivo(nombre, nota, proyecto):
        a = estudio.validar(dict(base, tema=dict(base["tema"], nombre=nombre, circuit_proyecto=proyecto, mc_escena=proyecto),
                                 partes=[{"nombre": "A", "compases": 2}, {"nombre": "B", "compases": 2}],
                                 clips={"c": {"nombre": "x", "motor": "bajo", "compases": 1, "notas": [[0, nota, 100, 6]]}},
                                 regiones=[{"id": "r1", "pista": "bajo", "clip": "c", "desde": 0, "pasos": 64},
                                           {"id": "r2", "pista": "pads", "clip": "c", "desde": 0, "pasos": 64}]))
        return exportar.exportar_vivo(a)[0]
    t1, t2 = tema_vivo("Uno", 40, 3), tema_vivo("Dos", 50, 9)
    sl = vv.guardar_setlist([{"archivo": t1, "puente": {"voces": ["pads"], "material": 1, "compases": 2}}, t2])
    todo &= ok(len(sl) == 2 and sl[1]["puente"] == {"voces": [], "material": 4, "compases": 8}, "el setlist se guarda (con el puente de fábrica)")
    v = vv.Vivo({"circuit": {"salida": "Circuit", "canal_control": 16}, "looper": {"salida": "MC-101"}, "obertura": {"canal_control": 16}})
    v.activo = True
    v.cargar(0)
    out = []
    v.start()
    v.tick(lambda *x: None)
    v.ir_a_parte(1, "parte")
    for _ in range(95):
        v.tick(lambda *x: out.append((v.pos, x)))
    todo &= ok(v.salto is not None and v.parte_actual()[0] == 0, "saltar de parte espera el final de la parte que suena")
    for _ in range(97):
        v.tick(lambda *x: out.append((v.pos, x)))
    todo &= ok(v.salto is None and v.parte_actual()[0] == 1, "y al cambio de parte salta")
    v.pedir_siguiente()
    out = []
    puente_ticks = 0
    for _ in range(96 * 6):
        v.tick(lambda *x: out.append((v.estado_vivo, v.idx, x)))
        puente_ticks += v.estado_vivo == "puente"
    pcs = [x for _e, _i, x in out if x[1] == "program_change"]
    todo &= ok(("Circuit", "program_change", 15, 63 + 9, 0) in pcs and ("MC-101", "program_change", 15, 8, 0) in pcs,
               "en el puente la Circuit recibe el proyecto del tema siguiente en cola y la MC-101 su escena")
    pads = next(p for p in base["pistas"] if p["id"] == "pads")
    en_puente = {(x[0], x[2]) for e, _i, x in out if e == "puente" and x[1] == "note_on"}
    todo &= ok(en_puente == {(pads["salida"], pads["canal"] - 1)}, f"en el puente solo suenan sus voces ({en_puente})")
    todo &= ok(v.idx == 1 and v.estado_vivo == "tema" and v.tema["tema"]["nombre"] == "Dos" and 2 * 96 - 2 <= puente_ticks <= 2 * 96 + 2,
               f"el puente dura sus 2 compases y entra el tema siguiente desde el compás 1 ({puente_ticks} pulsos)")
    v.mute("bajo")
    todo &= ok(next(p for p in v.arreglo["pistas"] if p["id"] == "bajo")["mute"], "mute de una pista en vivo")

    print("Explorador: candados por paso, slides y pinceles")
    ton = mutar.tonalidad_de(CFG)
    frase = [[t, 53 + (t // 24) % 3, 100, 6] for t in range(0, 384, 12)]
    fj = mutar.mutar(frase, 384, "F1", {"que": ["notas", "ritmo"], "intensidad": 1.0, "primero": False, "raiz": False, "pasos_fijos": [2, 4]}, ton)
    todo &= ok([12, 53, 100, 6] in fj and [24, 54, 100, 6] in fj and fj != frase, "un candado de paso deja esas notas como estaban")
    sl = mutar.mutar(frase, 384, "S1", {"que": ["slides"], "intensidad": 1.0}, ton)
    todo &= ok(any(d > 12 for _t, _n, _v, d in sl), "slides: algunas notas se ligan a la siguiente")
    c1 = mutar.pincel(frase, 384, "contorno", (96, 192), "b-1", ton, {"curva": [[96, 70], [191, 76]]})
    todo &= ok(c1 == mutar.pincel(frase, 384, "contorno", (96, 192), "b-1", ton, {"curva": [[96, 70], [191, 76]]}), "pincel: mismo trazo y seed, mismo resultado")
    dentro = [n for t, n, *_r in c1 if 96 <= t < 192]
    todo &= ok(min(dentro) > 60 and all(x in frase for x in c1 if not 96 <= x[0] < 192), "contorno: las notas de la zona van hacia la curva y lo de fuera no se toca")
    todo &= ok(all(n in ton.notas for n in dentro) and len({t for t, *_r in c1}) == len({t for t, *_r in frase}), "contorno: quedan en la escala y conservan el ritmo")
    d1 = mutar.pincel(frase, 384, "densidad", (192, 384), "b-2", ton, {"dir": "menos"})
    todo &= ok(len(d1) < len(frase) and [x for x in d1 if x[0] < 192] == [x for x in frase if x[0] < 192], "densidad: menos notas solo en la zona")
    a1 = mutar.pincel(frase, 384, "acentos", (0, 96), "b-3", ton)
    todo &= ok({v for t, _n, v, _d in a1 if t < 96} >= {118}, "acentos: en ciclo en la zona")
    todo &= ok(estudio.validar({"clips": {"x": {"compases": 2, "notas": [], "celulas": [{"etq": "Madre"}, {"etq": "M3.1", "tr": 2, "u": "st"}]}}})["clips"]["x"]["celulas"][1] == {"etq": "M3.1", "tr": 2, "u": "st"},
               "las células (de dónde sale cada compás y su transposición) se guardan con el clip")

    print("Generar en el Estudio suena como la app (chequeo de notas)")
    fab = estudio.de_fabrica(CFG, "sec0")
    a0 = estudio.nuevo(CFG)
    a0["armonia"] = [dict(b, guia="solo") for b in a0["armonia"]]   # «solo el pad»: la secuencia pura queda en la tónica
    bq = a0["armonia"][0]
    iguales = 0
    casos = [("psytrance", "riff"), ("psytrance", "mantra"), ("clasico", "ciclo"), ("clasico", "pedal"), ("acido", "auto"), ("rolling", "auto")]
    for est, fig in casos:
        app = estudio.capturar(fab, "sec0", 2, None, {"estilo": est, "figura": fig, "seed": "7712"})["notas"]
        clip = estudio.capturar(fab, "sec0", 2, None, {"estilo": est, "figura": fig, "posicion": "todos", "pulso": 1, "octava": 0,
                                                      "densidad": 1.0, "raga": "", "seed": "7712"}, bq, 0, pura=True)
        clip["notas"] = estudio.exacto(clip["notas"], 2, 1.0, 0.55, "7712")
        arr = estudio.validar(dict(a0, clips={"c": clip}, regiones=[{"id": "r", "pista": "sec0", "clip": "c", "desde": 0, "pasos": 32}],
                                   loop={"activo": False}))
        e = estudio.Estudio(dict(arr, activo=True))
        sono = []
        e.start()
        for _ in range(2 * 96):
            e.tick(lambda *x: sono.append(x[3]) if x[1] == "note_on" else None)
        iguales += clip["notas"] == app and sono == [n for _t, n, *_r in app]
    todo &= ok(iguales == len(casos), f"con la armonía del tema (i-bII) y valores de fábrica, lo generado y lo que suena es igual a la app ({iguales}/{len(casos)})")
    vi = estudio.validar(dict(a0, armonia=[dict(bq, modo="viaje", viaje="0 2", cada=1, compases=a0["armonia"][0]["compases"])]))
    pc = estudio.armonia_por_compas(vi, pura=True)
    todo &= ok(pc[0][2] == 0 and pc[1][2] == 2 and estudio.armonia_por_compas(a0, pura=True)[2][2] == 0,
               "una secuencia pura no sigue los acordes de la progresión pero sí el viaje del bajo")

    # Modificadores no destructivos: el clip guarda sus notas; lo que suena sale de los modificadores.
    llenas = [[t * 6, 60 + (t % 5), 100, 6] for t in range(64)]
    mods = estudio.validar_mods([{"tipo": "densidad", "curva": [[0, 0.2], [1, 1]]}, {"tipo": "transponer", "semitonos": 12}, {"tipo": "raro"}])
    ef = estudio.aplicar_mods(llenas, 4, mods)
    por_compas = [sum(1 for n in ef if n[0] // 96 == c) for c in range(4)]
    mitad = {(n[0], n[1]) for n in estudio.aplicar_mods(llenas, 4, [{"tipo": "densidad", "on": True, "curva": [[0, 0.5], [1, 0.5]]}])}
    tres = {(n[0], n[1]) for n in estudio.aplicar_mods(llenas, 4, [{"tipo": "densidad", "on": True, "curva": [[0, 0.75], [1, 0.75]]}])}
    todo &= ok(len(mods) == 2 and por_compas[0] < por_compas[3] and all(n[1] >= 72 for n in ef) and mitad <= tres
               and estudio.aplicar_mods(llenas, 4, [dict(mods[0], on=False)]) == llenas,
               f"densidad en curva saca notas de a poco (por compás {por_compas}), es acumulativa y apagada no toca nada")
    arr = estudio.validar(dict(a0, clips={"c": {"nombre": "x", "compases": 4, "notas": llenas, "mods": mods}},
                               regiones=[{"id": "r", "pista": "sec0", "clip": "c", "desde": 0, "pasos": 64}], loop={"activo": False}))
    e = estudio.Estudio(dict(arr, activo=True)); sono = []; e.start()
    for _ in range(4 * 96):
        e.tick(lambda *x: sono.append(x[3]) if x[1] == "note_on" else None)
    todo &= ok(arr["clips"]["c"]["notas"] == llenas and len(sono) == len(ef) and min(sono) >= 72,
               "el clip guarda las notas intactas y suena con los modificadores")

    # Tarjetas: esculpen una zona del clip sin tocar sus notas, con su seed; el motor toca lo mismo que la app.
    ctx = {"tonica": "F", "escala": "frigio", "tono": 0, "raices": [0]}
    tj = estudio.validar_tarjetas([{"desde": 192, "hasta": 384, "seed": 77, "periodo": 1, "params": {"notas": 0.6, "octava": 0.4, "largos": 0.5}}, {"nada": 1}, "x"], 384)
    ef = estudio.aplicar_tarjetas(llenas, 4, tj, ctx)
    todo &= ok(len(tj) == 2 and [n for n in ef if n[0] < 192] == [n for n in llenas if n[0] < 192] and ef != llenas
               and estudio.aplicar_tarjetas(llenas, 4, tj, ctx) == ef and estudio.aplicar_tarjetas(llenas, 4, [dict(tj[0], seed=78)], ctx) != ef,
               "tarjeta: fuera de su zona no cambia nada; misma seed = mismo resultado; otra seed = otro")
    tc = estudio.validar_tarjetas([{"desde": 0, "hasta": 384, "params": {"densidad": [[0, 0.2], [1, 1]], "velocidad": [[0, 1], [1, 0.4]]}}], 384)
    todo &= ok(tc[0]["params"]["densidad"] == [[0.0, 0.2], [1.0, 1.0]] and len(estudio.aplicar_tarjetas(llenas, 4, tc, ctx)) < len(llenas),
               "tarjeta con curvas tal como las guarda la app (lista de puntos)")
    arr = estudio.validar(dict(a0, clips={"c": {"nombre": "x", "compases": 4, "notas": llenas, "contexto": ctx, "tarjetas": tj[:1]}},
                               regiones=[{"id": "r", "pista": "sec0", "clip": "c", "desde": 0, "pasos": 64}], loop={"activo": False}))
    e = estudio.Estudio(dict(arr, activo=True)); sono = []; e.start()
    for _ in range(4 * 96):
        e.tick(lambda *x: sono.append(x[3]) if x[1] == "note_on" else None)
    todo &= ok(arr["clips"]["c"]["notas"] == llenas and len(sono) == len(estudio.aplicar_tarjetas(llenas, 4, arr["clips"]["c"]["tarjetas"], arr["clips"]["c"]["contexto"])),
               "el clip guarda sus notas y suena con sus tarjetas")

    # El pad y la armonía: «solo el pad» deja lo demás en la tónica; «el pad guía» lleva lo generado con acordes.
    ctx_g = {"tonica": "F", "escala": "frigio", "tono": 0, "raices": [0, 0, 0, 0]}
    riff = [[t * 24, 65, 100, 12] for t in range(16)]
    def suena(guia, pura):
        arm = [dict(a0["armonia"][0], progresion="i_bII", cada=1, guia=guia, acordes="")]
        arr = estudio.validar(dict(a0, armonia=arm, clips={"c": {"nombre": "x", "compases": 4, "notas": riff, "contexto": dict(ctx_g, pura=pura)}},
                                   regiones=[{"id": "r", "pista": "sec0", "clip": "c", "desde": 0, "pasos": 64}], loop={"activo": False}))
        e = estudio.Estudio(dict(arr, activo=True)); out = []; e.start()
        for _ in range(4 * 96):
            e.tick(lambda *x: out.append(x[3]) if x[1] == "note_on" else None)
        return out
    todo &= ok(set(suena("solo", False)) == {65} and set(suena("pad", False)) != {65} and set(suena("pad", True)) == {65},
               "solo el pad: lo demás queda en la tónica; el pad guía: lo generado con acordes los sigue (lo puro no se mueve)")
    # Lo del Taller (`cerca`): sigue los acordes por el camino más corto; ♭VI baja a La♭/Re♭ en vez de subir una sexta.
    def cerca(guia, escucha):
        arm = [dict(a0["armonia"][0], progresion="i_bVI_bVII", cada=1, guia=guia, acordes="", tonica="F", escala="frigio", tono=0)]
        ctx_c = estudio.validar_contexto(dict(ctx_g, cerca=True))
        arr = estudio.validar(dict(a0, armonia=arm, tonica=[], clips={} if escucha else {"c": {"nombre": "x", "compases": 4, "notas": riff, "contexto": ctx_c}},
                                   regiones=[] if escucha else [{"id": "r", "pista": "sec0", "clip": "c", "desde": 0, "pasos": 64}], loop={"activo": False}))
        e = estudio.Estudio(dict(arr, activo=True))
        if escucha:
            e.escucha = {"pista": "sec0", "notas": riff, "compases": 4, "contexto": ctx_c, "desde": 0, "pasos": 64, "loop": False, "junto": []}
        e.compilar()
        return [n for t in sorted(e.eventos) for _s, _c, n, _v, _d in e.eventos[t]]
    linea = cerca("pad", False)
    todo &= ok(set(linea[:4]) == {65} and set(linea[4:8]) == {61} and set(linea[8:12]) == {63} and linea == cerca("pad", True)
               and set(cerca("solo", False)) == {65} and set(cerca("solo", True)) == {65},
               "lo compuesto en el Taller sigue los acordes en su registro, igual en la línea y al escuchar")
    b2 = estudio.validar_bloque({"modo": "progresion", "progresion": "i_bII", "acordes": "0 3 6", "guia": "x", "forma": "sus2"}, a0["tema"])
    todo &= ok(b2["acordes"] == "0 3 6" and b2["guia"] == "pad" and b2["forma"] == "sus2" and estudio.raices_de(dict(b2, cada=1), 4) == [0, 3, 6, 0],
               "bloque con acordes propios, quién manda y la forma del pad en el viaje")

    # Transiciones: el hueco calla el bajo en la zona; el fill va justo antes del uno y en el uno el crash y el bombo.
    at = dict(a0, pistas=a0["pistas"] + [{"id": "k", "nombre": "Kit", "salida": "MC", "canal": 8, "tipo": "kit"}],
              clips={"b": {"nombre": "bajo", "compases": 1, "notas": [[t * 6, 41, 100, 6] for t in range(16)]}},
              regiones=[{"id": "r", "pista": "bajo", "clip": "b", "desde": 0, "pasos": 64}], loop={"activo": False},
              transiciones=[{"desde": 16, "hasta": 32, "receta": "redoble_crash", "seed": 5, "hueco": ["bajo", "nada"],
                             "bateria": {"on": True, "pista": "k"}, "filtro": {"on": True, "pista": "sec0", "cc": 74, "forma": "sube"}}])
    at = estudio.validar(at)
    e = estudio.Estudio(dict(at, activo=True)); out = []; e.start()
    for _ in range(4 * 96):
        e.tick(lambda *x: out.append((e.pos,) + x))
    bajo = [o[0] for o in out if o[2] == "note_on" and o[4] == 41]
    kit = [(o[0], o[4]) for o in out if o[1] == "MC" and o[2] == "note_on"]
    todo &= ok(at["transiciones"][0]["hueco"] == ["bajo"] and not [t for t in bajo if 96 <= t < 192] and len(bajo) == 48
               and kit and all(96 <= t <= 192 for t, _n in kit) and (192, 49) in kit and (192, 36) in kit
               and len([o for o in out if o[2] == "control_change" and o[4] == 74]) == 17,
               "transición: el bajo calla en la zona, el fill termina en el uno con el crash y el bombo, el filtro sube")

    # Pad en vivo y armonía del tema: los bloques sin armonía propia toman la del tema; el pad toca cada bloque.
    av = dict(a0, armonia_tema={"progresion": "i_bVI_bVII", "guia": "solo", "acorde": "quintas"},
              armonia=[dict(a0["armonia"][0], compases=16, propia=False), dict(a0["armonia"][0], desde=16, compases=112, progresion="i_bII")],
              pistas=[dict(p, vivo=True) if p["id"] == "pads" else p for p in a0["pistas"]], regiones=[], clips={}, loop={"activo": False})
    av = estudio.validar(av)
    e = estudio.Estudio(dict(av, activo=True)); e.cfg = CFG; e.compilar()
    pp = next(p for p in av["pistas"] if p["id"] == "pads")
    notas_pad = [ev for t in e.eventos for ev in e.eventos[t] if (ev[0], ev[1]) == (pp["salida"], pp["canal"] - 1)]
    todo &= ok(av["armonia"][0]["progresion"] == "i_bVI_bVII" and av["armonia"][0]["guia"] == "solo" and av["armonia"][1]["progresion"] == "i_bII"
               and pp["vivo"] and len(notas_pad) > 8, "el bloque sin armonía propia toma la del tema y el pad toca en vivo cada bloque")

    # Remates (0.199.0): el remate del bajo cae en el último compás de cada frase de la parte (antes, uno antes).
    print("Remates y resolver")
    TPC, TP = estudio.TICKS_POR_COMPAS, estudio.TICKS_PASO
    fb = estudio.de_fabrica(CFG, "bajo")

    def remata(clip, compas):
        base = [n[1] for n in clip["notas"] if 0 <= n[0] < TPC and n[0] // TP >= 8]
        ahi = [n[1] for n in clip["notas"] if compas * TPC <= n[0] < (compas + 1) * TPC and (n[0] - compas * TPC) // TP >= 8]
        return ahi != base
    cb = estudio.capturar(fb, "bajo", 8, None, {"seed": "AB12"}, pura=True)
    todo &= ok(cb["frase"] == 4 and remata(cb, 3) and remata(cb, 7) and not remata(cb, 2) and not remata(cb, 6),
               "el remate del bajo cae en el 4.º compás de cada frase (no en el 3.º)")
    cb2 = estudio.capturar(fb, "bajo", 8, None, {"seed": "AB12"}, pura=True, en_parte=2)
    todo &= ok(remata(cb2, 1) and remata(cb2, 5) and not remata(cb2, 3), "un clip que empieza en el compás 3 de la parte remata donde termina la frase")
    menos = estudio.exacto(cb["notas"], 8, 0.5, None, "AB12", cb["frase"])
    en_remate = [n for n in menos if n[0] // TPC in (3, 7) and (n[0] % TPC) // TP >= 8]
    todo &= ok(len(menos) == round(len(cb["notas"]) * 0.5) and len(en_remate) >= 6, "con menos densidad la frase sigue rematando")
    cs = estudio.capturar(CFG, "sec0", 4, None, {"seed": "R1", "fusas": 1.0, "fusas_frase": 4})
    todo &= ok(cs["frase"] == 4, "la frase de una secuencia sale de su remate en fusas")
    ar = estudio.nuevo(CFG)
    ar["partes"] = [{"nombre": "A", "compases": 8}]
    ar["clips"]["s"] = {"nombre": "s", "compases": 1, "notas": [[k * TP, 62 + (k % 5), 100, TP] for k in range(16)]}
    ar["regiones"] = [{"id": "r", "pista": "sec0", "clip": "s", "desde": 0, "pasos": 128}]
    ar["armonia"] = []
    ar["tema"] = dict(ar.get("tema") or {}, tonica="E", escala="frigio")
    for pr in ar["pistas"]:
        pr["resolver"] = "frase" if pr["id"] == "sec0" else ""
    ar = estudio.validar(ar)
    e = estudio.Estudio(dict(ar, activo=True)); e.cfg = CFG; e.compilar()
    ps = next(x for x in ar["pistas"] if x["id"] == "sec0")
    def notas_en(c0, p0, p1):
        return [ev[2] for t in sorted(e.eventos) for ev in e.eventos[t] if (ev[0], ev[1]) == (ps["salida"], ps["canal"] - 1)
                and c0 * TPC + p0 * TP <= t < c0 * TPC + p1 * TP]
    fin1, fin2, medio = notas_en(3, 12, 16), notas_en(7, 12, 16), notas_en(1, 12, 16)
    todo &= ok(all(n % 12 == 4 for n in fin1 + fin2) and any(n % 12 != 4 for n in medio),
               "«Resuelve cada 4 compases»: la frase cierra en la tónica antes de cada fin de frase, no en medio")

    # Capa «Fin de frase» (0.200.0): al sonar, por zona, con seed; el pitch bend vuelve a 0.
    print("Capa de fin de frase")

    def compilar_con(capas, fines=None, clip_notas=None, pista="sec0"):
        ar2 = estudio.nuevo(CFG)
        ar2["partes"] = [{"nombre": "A", "compases": 8}]
        ar2["clips"]["s"] = {"nombre": "s", "compases": 1, "notas": clip_notas or [[k * TP, 62 + (k % 5), 100, TP] for k in range(16)]}
        ar2["regiones"] = [{"id": "r", "pista": pista, "clip": "s", "desde": 0, "pasos": 128}]
        ar2["armonia"] = []
        ar2["tema"] = dict(ar2.get("tema") or {}, tonica="E", escala="frigio")
        for pr in ar2["pistas"]:
            pr["fin"] = capas if pr["id"] == pista else {}
        ar2["fines"] = fines or {}
        ar2 = estudio.validar(ar2)
        e2 = estudio.Estudio(dict(ar2, activo=True)); e2.cfg = CFG; e2.compilar()
        px = next(x for x in ar2["pistas"] if x["id"] == pista)
        ev = sorted((t, x[2]) for t in e2.eventos for x in e2.eventos[t] if (x[0], x[1]) == (px["salida"], px["canal"] - 1))
        pb = sorted((t, x[3]) for t in e2.mensajes for x in e2.mensajes[t] if x[1] == "pitchwheel")
        return e2, ev, pb, px

    _e, ev, _pb, _px = compilar_con({"activo": True, "frase": 4, "resolver": "tonica"})
    todo &= ok(all(n % 12 == 4 for t, n in ev if 3 * TPC + 12 * TP <= t < 4 * TPC) and any(n % 12 != 4 for t, n in ev if TPC + 12 * TP <= t < 2 * TPC),
               "la capa resuelve en la tónica al final de cada frase de 4 compases")
    _e, ev2, _pb, _px = compilar_con({"activo": True, "frase": 4, "resolver": "tonica"}, {"sec0@384": {"modo": "sin"}})
    todo &= ok(any(n % 12 != 4 for t, n in ev2 if 3 * TPC + 12 * TP <= t < 4 * TPC) and all(n % 12 == 4 for t, n in ev2 if 7 * TPC + 12 * TP <= t < 8 * TPC),
               "una zona «sin» no se toca y las demás siguen con la capa")
    _e, ev3, _pb, _px = compilar_con({"activo": True, "frase": 4, "resolver": "", "cierre": True, "raga": "hijaz"})
    cola = [n for t, n in ev3 if 3 * TPC + 10 * TP <= t < 4 * TPC]
    todo &= ok([(n - cola[-1]) % 12 for n in cola] == [8, 7, 5, 4, 1, 0] and cola[-1] % 12 == 4,
               "el cierre con Hijaz cae ♭6 5 4 3 ♭2 1 a la tónica")
    bajo_notas = [[k * TP, 40, 100, 4] for k in range(16) if k % 4]
    _e, evb, _pb, _px = compilar_con({"activo": True, "frase": 4, "resolver": "", "remate": True, "estilo": "rolling", "seed": "B1"}, pista="bajo", clip_notas=bajo_notas)
    rem = [n for t, n in evb if 3 * TPC + 8 * TP <= t < 4 * TPC]
    normal = [n for t, n in evb if 2 * TPC + 8 * TP <= t < 3 * TPC]
    todo &= ok(rem != normal and len(set(rem)) > 1 and len(set(normal)) == 1, "el bajo remata con la figura de su estilo al final de la frase")
    _e, evs1, _pb, _px = compilar_con({"activo": True, "frase": 4, "resolver": "", "remate": True, "estilo": "rolling", "var": 1, "seed": "S1"}, pista="bajo", clip_notas=bajo_notas)
    _e, evs2, _pb, _px = compilar_con({"activo": True, "frase": 4, "resolver": "", "remate": True, "estilo": "rolling", "var": 1, "seed": "S2"}, pista="bajo", clip_notas=bajo_notas)
    todo &= ok(evs1 != evs2, "otra seed, otro remate (sin tocar el clip)")
    largas = [[k * 4 * TP, 65, 100, 4 * TP - 1] for k in range(4)]   # F (♭2 de E): la raga la adorna
    e5, ev5, pb5, px5 = compilar_con({"activo": True, "frase": 4, "resolver": "", "adornos": 1, "raga": "hijaz", "bend": True, "bend_rango": 2}, clip_notas=largas)
    gestos_ok = pb5 and pb5[-1][1] == 0 and all(v == 0 for t, v in pb5 if t == max(tt for tt, _ in pb5))
    todo &= ok(bool(pb5) and gestos_ok and (px5["salida"], px5["canal"] - 1) in e5.bend_canales,
               f"adornos con pitch bend ({len(pb5)} mensajes): cada gesto termina en 0")
    enviados = []
    e5.soltar(lambda *m: enviados.append(m))
    todo &= ok(any(m[1] == "pitchwheel" and m[3] == 0 for m in enviados), "al parar, el pitch bend vuelve a 0")
    _e, ev6, pb6, _px = compilar_con({"activo": True, "frase": 4, "resolver": "", "adornos": 1, "raga": "hijaz", "bend": False}, clip_notas=largas)
    todo &= ok(not pb6 and len(ev6) > 8, "sin pitch bend: kan y trino como notas")
    base = {"activo": True, "frase": 4, "resolver": "tonica"}
    _e, sin, _pb, _px = compilar_con(base)
    _e, con, _pb, _px = compilar_con(dict(base, trino=1))
    ventana = lambda ev: [(t, n) for t, n in ev if 3 * TPC + 8 * TP <= t < 4 * TPC]
    raf = [n for t, n in ventana(con)][-7:]
    todo &= ok(len(ventana(con)) > len(ventana(sin)) and {n % 12 for n in raf} == {4, 5} and raf[-1] % 12 == 4,
               "trino de semitono: en E frigio alterna E y F al final de la frase y termina en E")
    todo &= ok([x for x in con if x[0] < 3 * TPC] == [x for x in sin if x[0] < 3 * TPC], "el trino no toca el resto de la frase")

    print("TODO OK" if todo else "HAY FALLAS")
