"""Una secuencia en bloques: cortar, correr, borrar partes, y dos secuencias por turnos en la misma máquina.

  python3 -m pruebas.bloques
"""
import copy
import os
import random
import tempfile

os.environ.setdefault("GOA_ESTUDIO", tempfile.mkdtemp() + "/estudio.json")
from goa import estudio, microfreak, obra  # noqa: E402
from goa.config import cargar  # noqa: E402

from .app import RAIZ  # noqa: E402

CFG = cargar(str(RAIZ / "config.ejemplo.toml"))
C16 = 8 * 16
fallas = []


def revisa(nombre, bien, detalle=""):
    print(("ok   " if bien else "FALLA ") + nombre + ("" if bien else f"  {str(detalle)[:500]}"))
    if not bien:
        fallas.append(nombre)


def base(filas=("bat", "sec0", "bajo", "pads"), estilo="rolling"):
    a = obra.con_kit(estudio.validar(estudio.nuevo(CFG)), CFG)
    o = obra.nueva(a["tema"], a["pistas"], [("A", 8, "groove", .6), ("B", 8, "drop", .8)])
    for k, e in enumerate(o["escenas"]):
        for f in filas:
            t = {"sec0": "sec", "sec1": "sec"}.get(f, f)
            r = {**obra.receta_nueva(t, estilo if t == "sec" else "auto" if t == "bajo" else ""), "seed": f"{f}{k}", "comp": 0 if f == "pads" else 4}
            if f == "bat":
                r["golpes"] = {"c": [[t, 60, 110, 3] for t in range(0, 384, 24)], "m": [[t, 42, 90, 3] for t in range(12, 384, 24)]}
            o["secs"][f"{f}{k}"] = {"r": r}
            e["q"][f], e["on"][f] = f"{f}{k}", True
    return o, a


def toca(o, a, foco=None):
    o2 = obra.validar(copy.deepcopy(o), a["pistas"])
    listo, hecho = obra.compilar(o2, copy.deepcopy(a), CFG, foco)
    listo = estudio.validar(listo)
    e = estudio.Estudio(None)
    e.cfg = CFG
    e.poner(listo)
    return e, listo, hecho


def de(e, a, pista):
    p = next(x for x in a["pistas"] if x["id"] == pista)
    return sorted((t, x[2], x[3], x[4]) for t, l in e.eventos.items() for x in l if (x[0], x[1]) == (p["salida"], p["canal"] - 1))


def pone(o, sec, *blo):
    """Bloques de una fila: «sec00» es la fila sec0 en la escena 0."""
    o = copy.deepcopy(o)
    o["escenas"][int(sec[-1])].setdefault("blo", {})[sec[:-1]] = [{"id": f"b{i}", "a": a, "b": b, "o": s} for i, (a, b, s) in enumerate(blo)]
    return o


def en(ns, a, b):
    return [x[:3] for x in ns if a * 6 <= x[0] < b * 6]


def escritas(o, a, sec="sec0"):
    """Las notas de la primera escena antes de seguir la armonía: al sonar, un bloque corrido toma los acordes de su nuevo lugar."""
    return sorted(tuple(x) for x in toca(o, a)[2]["hechas"][(o["escenas"][0]["id"], sec)])


def una_fila():
    for fila in ("sec0", "bajo", "bat"):
        o, a = base()
        # sola en lo suyo: sin otras pistas que la cambien (el pad y el bajo no comparten salida)
        e, _, _ = toca(o, a)
        pista = "bateria" if fila == "bat" else fila
        ref = de(e, a, pista)
        igual, _, _ = toca(pone(o, f"{fila}0", (0, C16, 0)), a)
        revisa(f"{fila}: un bloque entero suena igual que sin bloques", de(igual, a, pista) == ref)
        e, _, _ = toca(pone(o, f"{fila}0", (0, 40, 0), (40, C16, 40)), a)
        revisa(f"{fila}: cortarla sin mover nada no cambia las notas", en(de(e, a, pista), 0, 2 * C16) == en(ref, 0, 2 * C16))
        e, _, _ = toca(pone(o, f"{fila}0", (0, 32, 0), (64, 100, 64)), a)
        ns = de(e, a, pista)
        revisa(f"{fila}: al borrar un trozo calla ahí y lo demás queda", not en(ns, 32, 64) and not en(ns, 100, C16) and en(ns, 0, 32) == en(ref, 0, 32) and en(ns, 64, 100) == en(ref, 64, 100) and en(ns, C16, 2 * C16) == en(ref, C16, 2 * C16))
        revisa(f"{fila}: ninguna nota pasa del final de su bloque", all(t + d <= (32 if t < 192 else 100) * 6 for t, _n, _v, d in ns if t < C16 * 6))


def correr():
    o, a = base(("sec0",))
    ref = escritas(o, a)
    ns = escritas(pone(o, "sec00", (64, C16, 0)), a)
    corrida = [(t + 384, *y) for t, *y in en(ref, 0, 64)]
    revisa("entra a la mitad de la escena y parte desde su comienzo", not en(ns, 0, 64) and en(ns, 64, C16) == corrida, (en(ns, 64, 80), corrida[:4]))
    ns = escritas(pone(o, "sec00", (0, 16, 0), (70, 86, 0)), a)
    revisa("una copia puesta en cualquier paso suena igual que el original", [(t - 420, *y) for t, *y in en(ns, 70, 86)] == en(ns, 0, 16) and en(ns, 0, 16) == en(ref, 0, 16))
    revisa("cortada por la izquierda: no vuelve a empezar, sigue desde donde se cortó", en(escritas(pone(o, "sec00", (32, 64, 48)), a), 32, 48) == [(t - 96, *y) for t, *y in en(ref, 48, 64)])
    revisa("si pasa del final de la secuencia, sigue desde su comienzo", en(escritas(pone(o, "sec00", (0, C16, 96)), a), 32, 64) == [(t + 192, *y) for t, *y in en(ref, 0, 32)])
    e, _, _ = toca(pone(o, "sec00", (40, 60, 40), (50, 80, 0), (900, 950, 0)), a)
    r = [x for x in e.arreglo["regiones"] if x["pista"] == "sec0" and x["desde"] < C16]
    revisa("los bloques nunca se enciman ni salen de la escena", [(x["desde"], x["pasos"]) for x in r] == [(40, 20), (60, 20)], r)


def escenas():
    o, a = base(("sec0",))
    o["escenas"][1]["q"]["sec0"] = "sec00"                      # la misma secuencia en las dos
    ref = de(toca(o, a)[0], a, "sec0")
    ns = de(toca(pone(o, "sec00", (0, 16, 0)), a)[0], a, "sec0")
    revisa("cortarla en una escena no la corta en la otra que la usa", en(ns, C16, 2 * C16) == en(ref, C16, 2 * C16) and not en(ns, 16, C16))
    o["escenas"][1].update(madre=o["escenas"][0]["id"], propias=[], q={}, on={})
    q = pone(o, "sec00", (0, 16, 0))
    ns = de(toca(q, a)[0], a, "sec0")
    revisa("una hija sigue los cortes de su madre", en(ns, C16, C16 + 16) and not en(ns, C16 + 16, 2 * C16))
    ns = de(toca(pone(q, "sec01", (0, C16, 0)), a)[0], a, "sec0")
    revisa("y puede tener los suyos", en(ns, C16 + 16, 2 * C16) and not en(ns, 16, C16))


def lo_demas():
    o, a = base(("sec0", "pads", "bajo"))
    ref = de(toca(o, a)[0], a, "pads")
    e, _, _ = toca(pone(o, "pads0", (64, C16, 0)), a)
    ns = de(e, a, "pads")
    revisa("los pads corridos tocan los acordes de ese lugar, no los de antes", not en(ns, 0, 64) and {n % 12 for _t, n, _v in en(ns, 64, C16)} <= {n % 12 for t, n, _v, d in ref if t + d > 384 and t < C16 * 6}, (en(ns, 64, C16)[:5]))
    # patch, filtro y curva viajan con el bloque
    o, a = base(("sec0",))
    o["secs"]["sec00"]["r"].update(patch=7)
    o["secs"]["sec00"]["cu"] = {"74": [[0, 20], [384, 100]]}
    e, listo, _ = toca(pone(o, "sec00", (64, C16, 0)), a)
    p = next(x for x in listo["pistas"] if x["id"] == "sec0")
    auto = [x for x in p["auto"]["74"] if x[0] < C16 * 6]
    revisa("el patch entra con el bloque y la curva se corre con él", p["patches"][0][:2] == [64, 7] and auto[0] == [384, 20] and max(v for _t, v in auto) == 100 and [767, 100] in auto, (p["patches"], auto))
    o["secs"]["sec00"]["r"]["filtro"] = None
    e, listo, _ = toca(pone(o, "sec00", (0, 32, 0), (96, C16, 0)), a)
    auto = [x for x in next(x for x in listo["pistas"] if x["id"] == "sec0")["auto"]["74"]]
    revisa("entre dos bloques la curva queda quieta", [v for t, v in auto if t == 575] == [v for t, v in auto if t == 191], auto)
    # el editor ve las notas donde suenan
    o, a = base(("sec0",))
    _, _, h0 = toca(o, a, ("e0" if o["escenas"][0]["id"] == "e0" else o["escenas"][0]["id"], "sec0"))
    q = pone(o, "sec00", (0, 16, 0), (64, 96, 0))
    e, listo, h = toca(q, a, (o["escenas"][0]["id"], "sec0"))
    sue = {t for t, *_ in de(e, a, "sec0") if t < C16 * 6}
    revisa("el editor las muestra donde suenan, y la segunda vez como repetidas", {x[2] for x in h["crudas"]} == sue and all(x[-1] for x in h["crudas"] if 384 <= x[2] < 480) and len(h0["crudas"]) > len(h["crudas"]) > 5)
    m = obra.mapa(listo["obra"], listo, o["escenas"][0]["id"], "sec0", CFG)
    revisa("y sabe a qué nota lleva la armonía cada compás", m and len(m["i"]) == 8)


def turnos():
    o, a = base(("sec0", "sec1"))
    s0, s1 = (next(p for p in a["pistas"] if p["id"] == x) for x in ("sec0", "sec1"))
    antes = {k: s1.get(k) for k in ("salida", "canal")}
    solas = de(toca(o, a)[0], a, "sec0")
    s1.update(salida=s0["salida"], canal=s0["canal"])
    revisa("dos pistas en la misma máquina, como hasta ahora: suenan juntas", len(de(toca(o, a)[0], a, "sec0")) > len(solas), antes)
    s1["comparte"] = "sec0"
    o["secs"]["sec00"]["r"]["patch"], o["secs"]["sec10"]["r"]["patch"] = 3, 9
    e, listo, _ = toca(o, a)
    revisa("por turnos: si la primera ocupa todo, la otra calla", de(e, a, "sec0") == solas)
    q = pone(pone(o, "sec00", (0, 32, 0), (96, C16, 96)), "sec10", (24, 110, 0))
    e, listo, hecho = toca(q, a)
    ns = de(e, a, "sec0")
    revisa("la primera manda en su lugar y la otra toca en el hueco", en(ns, 0, 32) == en(solas, 0, 32) and en(ns, 96, C16) == en(solas, 96, C16) and en(ns, 32, 96))
    r = sorted((x["desde"], x["desde"] + x["pasos"], x["pista"]) for x in listo["regiones"] if x["desde"] < C16)
    revisa("sin pisarse", r == [(0, 32, "sec0"), (32, 96, "sec1"), (96, C16, "sec0")], r)
    pc = sorted((t, m[3] + 1) for t, l in e.mensajes.items() for m in l if m[1] == "program_change" and (m[0], m[2]) == (s0["salida"], s0["canal"] - 1) and t < C16 * 6 - 3)
    revisa("cada una entra con su patch, también al volver", pc == [(0, 3), (190, 9), (574, 3)], pc)
    v = obra.lo_que_suena(e, listo["obra"], obra.filas_de(listo["pistas"]), listo["pistas"])[o["escenas"][0]["id"]]
    revisa("cada una se dibuja en su fila", all(192 <= x[0] < 576 for x in v["sec1"]) and all(not 192 <= x[0] < 576 for x in v["sec0"]))
    # en la MicroFreak, cada una con su parche
    for x in (s0, s1):
        x["freak"] = True
    q["secs"]["sec00"]["freak"], q["secs"]["sec10"]["freak"] = microfreak.generar("lead", "A"), microfreak.generar("psico", "B")
    e, listo, _ = toca(q, a)
    est = lambda t: dict(map(tuple, microfreak.estado_en(e.mensajes, t)[(s0["salida"], s0["canal"] - 1)]))   # noqa: E731
    osc = {k: microfreak.OSC_VALOR[q["secs"][k]["freak"]["osc"]] for k in ("sec00", "sec10")}
    pa, pb = (dict(map(tuple, microfreak.pares(q["secs"][k]["freak"]))) for k in ("sec00", "sec10"))
    fijo = [n for n in pa if pa[n] != pb[n] and n not in {microfreak.PARAMS[x["p"]][0] for k in ("sec00", "sec10") for x in q["secs"][k]["freak"]["mueve"]}]
    revisa("en la MicroFreak, el parche de cada una entra en su turno y vuelve", osc and fijo and all(est(100)[n] == pa[n] and est(400)[n] == pb[n] and est(700)[n] == pa[n] for n in fijo))
    s0["mute"] = True
    e, _, _ = toca(q, a)
    revisa("si callas la primera, el parche de la otra igual llega", any(m[1] == "freak" for l in e.mensajes.values() for m in l))


def azar():
    """Muchos bloques al azar en todas las filas: nunca fuera de lugar, y las otras filas de otra máquina siguen igual."""
    rng, malos = random.Random(5), []
    o, a = base()
    ref = escritas(o, a)
    for k in range(40):
        bs, x = [], 0
        while x < C16 and len(bs) < 6:
            x += rng.randrange(0, 40)
            y = x + rng.randrange(1, 60)
            if x < C16:
                bs.append((x, y, rng.randrange(0, C16)))
            x = y
        q = pone(o, "sec00", *bs)
        e, listo, hecho = toca(q, a, (o["escenas"][0]["id"], "sec0"))
        ns = [n for n in de(e, a, "sec0") if n[0] < C16 * 6]
        dentro = all(any(x * 6 <= t and t + d <= min(y, C16) * 6 for x, y, _ in bs) for t, _n, _v, d in ns)
        fuente = {}
        for t, n, v, _d in ref:
            fuente.setdefault(t, set()).add((n, v))
        esc = escritas(q, a)
        debe = sorted((x * 6 + i, n, v) for x, y, s in bs for i in range((min(y, C16) - x) * 6) for n, v in fuente.get((s * 6 + i) % (C16 * 6), ()))
        if not dentro or debe != [n[:3] for n in esc] or [n[0] for n in esc] != [n[0] for n in ns] or obra.validar(listo["obra"], listo["pistas"])["escenas"][0]["blo"] != listo["obra"]["escenas"][0]["blo"]:
            malos.append((k, bs))
    revisa("40 cortes al azar: cada nota sale de donde debe y ninguna fuera de su bloque", not malos, malos[:2])


if __name__ == "__main__":
    una_fila()
    correr()
    escenas()
    lo_demas()
    turnos()
    azar()
    print("TODO OK" if not fallas else f"{len(fallas)} fallas")
    raise SystemExit(1 if fallas else 0)
