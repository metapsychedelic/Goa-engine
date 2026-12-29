"""La seed cambia más (también el ritmo) y «La seed también decide» (anclas por módulo).

  python3 -m pruebas.ancla
"""

import itertools
import sys

from goa import anclas, generador as g
from goa.config import cargar, normalizar
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SEEDS = [f"S{k:03d}" for k in range(40)]


def ok(cond, texto):
    print(("OK    " if cond else "FALLA ") + texto)
    return cond


def clave(p):
    return tuple((x["suena"], x["grado"] if x["suena"] else None, x.get("octava", 0) if x["suena"] else None) for x in p)


def main():
    bien = True
    print("La seed cambia el patrón entero (40 seeds)")
    casos = [(e, None) for e in ("rolling", "galope", "arpegio3", "psy_chill", "euclidiano", "largas", "ambient")]
    casos += [("clasico", f) for f in g.FIGURAS] + [("psytrance", f) for f in g.FIGURAS_PSY]
    for estilo, figura in casos:
        pats = [g.generar(s, estilo, 16, 0.5, clasico_opciones={"figura": figura} if figura else None) for s in SEEDS]
        distintos = len({clave(p) for p in pats})
        ritmos = len({tuple((x["suena"], x.get("sostener"), x.get("gate_mult")) for x in p) for p in pats})   # ataques y largos
        minimo_ritmos = 4 if figura in ("pulsos", "mantra", "piano") else 15   # negras sostenidas: el ritmo es la figura
        minimo = 14 if estilo == "arpegio3" else 33     # un ciclo de tres notas: la mitad de las seeds es el de la 0.124
        minimo_ritmos = 4 if estilo == "arpegio3" else minimo_ritmos
        minimo_ritmos = {"tresillo": 1, "pulsos": 1, "mantra": 1, "octavas": 2, "rafaga": 4}.get(figura, minimo_ritmos)   # 100 % de densidad: su dibujo completo (el ritmo cambia al bajarla)
        bien &= ok(distintos >= minimo and ritmos >= minimo_ritmos and all(any(x["suena"] for x in p) for p in pats),
                   f"{estilo}{' · ' + figura if figura else ''}: {distintos} versiones, {ritmos} ritmos")
    pat = g.generar("goa", "rolling", 16, 0.5)
    bien &= ok(pat == g.generar("goa", "rolling", 16, 0.5), "misma seed, mismo patrón")
    sostenidas = [g.generar(s, "psytrance", 16, 0.5, clasico_opciones={"figura": "tresillo"}) for s in SEEDS]
    base = [g.clasico(s, "tresillo", familia="psytrance") for s in SEEDS]
    bien &= ok(all(sum(x.get("retraso", 0) > 0 for x in a) <= sum(x.get("retraso", 0) > 0 for x in b) for a, b in zip(sostenidas, base)),
               "las notas nuevas no traen retrasos: todo en la rejilla")

    print("\nLa seed también decide (anclas)")
    cfg = normalizar(cargar(RAIZ / "config.ejemplo.toml"))
    s = cfg["secuencia"][0]
    s.update(estilo="psytrance", ancla="notas, ritmo,nada,movimiento", swing=0.2, octava=1, posicion="offbeat", largo=16)
    c1 = normalizar(cfg)
    a = c1["secuencia"][0]
    bien &= ok(a["ancla"] == "ritmo,notas,movimiento", f"guarda solo módulos que existen, en orden ({a['ancla']})")
    otros = []
    for seed in SEEDS[:12]:
        c = normalizar(dict(c1, secuencia=[dict(a, seed=seed)] + c1["secuencia"][1:]))["secuencia"][0]
        otros.append(c)
    anclados = [k for m in ("notas", "ritmo", "movimiento") for k in anclas.claves("secuencia", m) if k in a]
    bien &= ok(len({tuple(c[k] for k in anclados) for c in otros}) >= 10, "otra seed, otros valores en lo anclado")
    bien &= ok(all(c["swing"] == 0.2 and c["posicion"] == "offbeat" and c["largo"] == 16 for c in otros),
               "sin «Groove», posición, swing y largo quedan tuyos")
    bien &= ok(all(c["gate"] == a["gate"] and c["remate"] == a["remate"] for c in otros), "lo no marcado (articulación, figura) no cambia")
    bien &= ok(all(0.7 <= c["densidad"] <= 1 and 0.2 <= c["pedal"] <= 0.8 and c["mutacion"] <= 0.35 and c["mutar_cada"] in (4, 8, 16)
                   for c in otros), "valores en rangos que no rompen la secuencia")
    figs = {normalizar(dict(c1, secuencia=[dict(a, seed=x, ancla="figura")] + c1["secuencia"][1:]))["secuencia"][0]["figura"] for x in SEEDS}
    bien &= ok(len(figs) >= 6 and "tresillo" not in figs, f"la figura también ({len(figs)} distintas, sin tresillo)")
    print("\nLa seed elige el estilo")
    vistos = []
    for x in SEEDS:
        e = normalizar(dict(c1, secuencia=[dict(a, estilo="clasico", figura="pedal", seed=x, ancla="estilo,figura")] + c1["secuencia"][1:]))["secuencia"][0]
        vistos.append(e)
    estilos = {e["estilo"] for e in vistos}
    bien &= ok(len(estilos) >= 8 and not estilos & {"roll", "biblioteca"}, f"desde Goa clásico salta a otros estilos ({len(estilos)}: {sorted(estilos)})")
    bien &= ok(all(e["figura"] in (g.FIGURAS if e["estilo"] == "clasico" else g.FIGURAS_PSY) for e in vistos if e["estilo"] in g.FRASEADOS)
               and all(e["figura"] != "tresillo" for e in vistos), "la figura siempre es del estilo que salió (y nunca tresillo)")
    bien &= ok(any(e["estilo"] == "psytrance" and e["figura"] == "piano" for e in vistos) or len({e["figura"] for e in vistos if e["estilo"] == "psytrance"}) >= 3,
               "psytrance sale con varias figuras")
    bien &= ok(all(e["posicion"] == "todos" for e in vistos if e["estilo"] in ("clasico", "psytrance", "largas", "ambient")),
               "los estilos que lo necesitan quedan en «todas las semicorcheas»")
    s1 = dict(a, ancla="estilo,figura,notas")
    anclas.soltar("secuencia", s1, "figura")
    bien &= ok(s1["ancla"] == "notas", "elegir la figura a mano suelta Estilo y «Del estilo»")
    print("\nGroove: en la rejilla y en sincronía con el beat")
    gs = [normalizar(dict(c1, secuencia=[dict(a, estilo="rolling", seed=x, ancla="groove")] + c1["secuencia"][1:]))["secuencia"][0] for x in SEEDS]
    bien &= ok(len({x["posicion"] for x in gs}) >= 3 and all(x["largo"] in (8, 16, 32) for x in gs) and all(x["swing"] == a["swing"] for x in gs)
               and all(x["eco"] in ("no", "3/16", "1/8") for x in gs) and all(x["tresillo"] == 0 and not x["poli"] for x in gs),
               f"posición varía ({sorted({x['posicion'] for x in gs})}), largo 8/16/32, eco en la rejilla, sin swing ni tresillo")
    cl = normalizar(dict(c1, secuencia=[dict(a, estilo="clasico", seed="X", ancla="groove")] + c1["secuencia"][1:]))["secuencia"][0]
    bien &= ok(cl["posicion"] == "todos", "Goa clásico queda en «todas» (lo necesita)")
    pi = [normalizar(dict(c1, secuencia=[dict(a, estilo="psytrance", figura="piano", seed=x, ancla="figura")] + c1["secuencia"][1:]))["secuencia"][0] for x in SEEDS[:20]]
    bien &= ok(any(x["figura"] == "piano" and x["piano_notas"] != 4 for x in pi) or len({(x["figura"], x["huecos"]) for x in pi}) >= 10,
               "«Del estilo» recorre lo propio del estilo (figuras psy, piano, huecos…)")

    print("\nTodos los motores con seed")
    for motor, mods in anclas.MOTORES.items():
        if motor == "secuencia":
            continue
        vistos = []
        for x in SEEDS[:12]:
            cc = dict(c1); cc[motor] = dict(c1[motor], seed=x, ancla=",".join(mods))
            n = normalizar(cc)
            vistos.append(tuple(str(anclas._valor(n, n[motor], k)) for m in mods for k in anclas.claves(motor, m)))
        bien &= ok(len(set(vistos)) >= 10, f"{motor}: otra seed, otros valores en {len(mods)} módulos")
    bj = normalizar(dict(c1, bajo=dict(c1["bajo"], seed="Z", ancla="estilo")))["bajo"]
    bien &= ok(all(normalizar(dict(c1, bajo=dict(c1["bajo"], seed=x, ancla="estilo")))["bajo"]["estilo"] != "tresillo" for x in SEEDS),
               "el bajo nunca sale en tresillo")
    dl = normalizar(dict(c1, dialogo=dict(c1["dialogo"], seed="Y", ancla="voces")))
    bien &= ok(dl["llamada"]["golpes"] in range(2, 6) and dl["respuesta"]["golpes"] in range(1, 5), "el diálogo ancla también sus voces")

    print("\nMover a mano cualquier control (no solo los deslizadores) suelta el módulo")
    actual = normalizar(dict(c1, bajo=dict(c1["bajo"], ancla="estilo,remates")))
    enviada = __import__("copy").deepcopy(actual); enviada["bajo"]["estilo"] = "dub" if actual["bajo"]["estilo"] != "dub" else "sub"
    sueltos = anclas.soltar_movidos(enviada, actual)
    bien &= ok(sueltos == [("bajo", "estilo")] and enviada["bajo"]["ancla"] == "remates", "elegir el estilo del bajo suelta «Estilo» y deja «Remates»")
    enviada2 = __import__("copy").deepcopy(actual); enviada2["bajo"]["seed"] = "OTRA"
    bien &= ok(anclas.soltar_movidos(enviada2, actual) == [], "cambiar la seed no suelta nada")
    sin = dict(a, ancla="")
    c = normalizar(dict(c1, secuencia=[dict(sin, seed="OTRA", pedal=0.9)] + c1["secuencia"][1:]))["secuencia"][0]
    bien &= ok(c["pedal"] == 0.9, "al desmarcar, lo eliges tú (queda lo que tenía)")
    roll = normalizar(dict(c1, secuencia=[dict(a, estilo="roll", pedal=0.9)] + c1["secuencia"][1:]))["secuencia"][0]
    bien &= ok(roll["pedal"] == 0.9, "piano roll y biblioteca no se anclan")
    print("\nLa seed elige el estilo")
    vistos = []
    for x in SEEDS:
        e = normalizar(dict(c1, secuencia=[dict(a, estilo="clasico", figura="pedal", seed=x, ancla="estilo,figura")] + c1["secuencia"][1:]))["secuencia"][0]
        vistos.append(e)
    estilos = {e["estilo"] for e in vistos}
    bien &= ok(len(estilos) >= 8 and not estilos & {"roll", "biblioteca"}, f"desde Goa clásico salta a otros estilos ({len(estilos)}: {sorted(estilos)})")
    bien &= ok(all(e["figura"] in (g.FIGURAS if e["estilo"] == "clasico" else g.FIGURAS_PSY) for e in vistos if e["estilo"] in g.FRASEADOS)
               and all(e["figura"] != "tresillo" for e in vistos), "la figura siempre es del estilo que salió (y nunca tresillo)")
    bien &= ok(any(e["estilo"] == "psytrance" and e["figura"] == "piano" for e in vistos) or len({e["figura"] for e in vistos if e["estilo"] == "psytrance"}) >= 3,
               "psytrance sale con varias figuras")
    bien &= ok(all(e["posicion"] == "todos" for e in vistos if e["estilo"] in ("clasico", "psytrance", "largas", "ambient")),
               "los estilos que lo necesitan quedan en «todas las semicorcheas»")
    s1 = dict(a, ancla="estilo,figura,notas")
    anclas.soltar("secuencia", s1, "figura")
    bien &= ok(s1["ancla"] == "notas", "elegir la figura a mano suelta Estilo y «Del estilo»")
    print("\nGroove: en la rejilla y en sincronía con el beat")
    gs = [normalizar(dict(c1, secuencia=[dict(a, estilo="rolling", seed=x, ancla="groove")] + c1["secuencia"][1:]))["secuencia"][0] for x in SEEDS]
    bien &= ok(len({x["posicion"] for x in gs}) >= 3 and all(x["largo"] in (8, 16, 32) for x in gs) and all(x["swing"] == a["swing"] for x in gs)
               and all(x["eco"] in ("no", "3/16", "1/8") for x in gs) and all(x["tresillo"] == 0 and not x["poli"] for x in gs),
               f"posición varía ({sorted({x['posicion'] for x in gs})}), largo 8/16/32, eco en la rejilla, sin swing ni tresillo")
    cl = normalizar(dict(c1, secuencia=[dict(a, estilo="clasico", seed="X", ancla="groove")] + c1["secuencia"][1:]))["secuencia"][0]
    bien &= ok(cl["posicion"] == "todos", "Goa clásico queda en «todas» (lo necesita)")
    pi = [normalizar(dict(c1, secuencia=[dict(a, estilo="psytrance", figura="piano", seed=x, ancla="figura")] + c1["secuencia"][1:]))["secuencia"][0] for x in SEEDS[:20]]
    bien &= ok(any(x["figura"] == "piano" and x["piano_notas"] != 4 for x in pi) or len({(x["figura"], x["huecos"]) for x in pi}) >= 10,
               "«Del estilo» recorre lo propio del estilo (figuras psy, piano, huecos…)")

    print("\nTodos los motores con seed")
    for motor, mods in anclas.MOTORES.items():
        if motor == "secuencia":
            continue
        vistos = []
        for x in SEEDS[:12]:
            cc = dict(c1); cc[motor] = dict(c1[motor], seed=x, ancla=",".join(mods))
            n = normalizar(cc)
            vistos.append(tuple(str(anclas._valor(n, n[motor], k)) for m in mods for k in anclas.claves(motor, m)))
        bien &= ok(len(set(vistos)) >= 10, f"{motor}: otra seed, otros valores en {len(mods)} módulos")
    bj = normalizar(dict(c1, bajo=dict(c1["bajo"], seed="Z", ancla="estilo")))["bajo"]
    bien &= ok(all(normalizar(dict(c1, bajo=dict(c1["bajo"], seed=x, ancla="estilo")))["bajo"]["estilo"] != "tresillo" for x in SEEDS),
               "el bajo nunca sale en tresillo")
    dl = normalizar(dict(c1, dialogo=dict(c1["dialogo"], seed="Y", ancla="voces")))
    bien &= ok(dl["llamada"]["golpes"] in range(2, 6) and dl["respuesta"]["golpes"] in range(1, 5), "el diálogo ancla también sus voces")

    print("\nMover a mano cualquier control (no solo los deslizadores) suelta el módulo")
    actual = normalizar(dict(c1, bajo=dict(c1["bajo"], ancla="estilo,remates")))
    enviada = __import__("copy").deepcopy(actual); enviada["bajo"]["estilo"] = "dub" if actual["bajo"]["estilo"] != "dub" else "sub"
    sueltos = anclas.soltar_movidos(enviada, actual)
    bien &= ok(sueltos == [("bajo", "estilo")] and enviada["bajo"]["ancla"] == "remates", "elegir el estilo del bajo suelta «Estilo» y deja «Remates»")
    enviada2 = __import__("copy").deepcopy(actual); enviada2["bajo"]["seed"] = "OTRA"
    bien &= ok(anclas.soltar_movidos(enviada2, actual) == [], "cambiar la seed no suelta nada")
    sin = dict(a, ancla="")
    c = normalizar(dict(c1, secuencia=[dict(sin, seed="OTRA", pedal=0.9)] + c1["secuencia"][1:]))["secuencia"][0]
    bien &= ok(c["pedal"] == 0.9, "al desmarcar, lo eliges tú (queda lo que tenía)")
    roll = normalizar(dict(c1, secuencia=[dict(a, estilo="roll", pedal=0.9)] + c1["secuencia"][1:]))["secuencia"][0]
    bien &= ok(roll["pedal"] == 0.9, "piano roll y biblioteca no se anclan")
    import random as _r
    for motor, mods in anclas.MOTORES.items():
        for m in mods:
            _, _, como, _ = anclas._partes(mods[m])
            for e in ("rolling", "clasico", "psytrance", "acido", "marbles"):
                obj = dict(a, estilo=e, figura="piano") if motor == "secuencia" else {}
                v = como(_r.Random(1), obj) if callable(como) else {k: f(_r.Random(1), obj) for k, f in como.items()}
                if not set(v) <= set(anclas.claves(motor, m)):
                    bien &= ok(False, f"{motor}/{m}/{e}: toca claves que no declara {set(v) - set(anclas.claves(motor, m))}")

    print("\nEl nanoKONTROL2 (y la app) nunca quedan bloqueados")
    s0 = dict(a, ancla="ritmo,notas")
    m = anclas.soltar("secuencia", s0, "pedal")
    bien &= ok(m == ["notas"] and s0["ancla"] == "ritmo", "mover el pedal suelta solo «Notas»")
    bien &= ok(anclas.soltar("secuencia", s0, "swing") == [] and s0["ancla"] == "ritmo", "un ajuste que no es de la seed no suelta nada")
    import shutil, tempfile, threading
    from goa.motor import Motor
    from goa.web import Contexto, crear_servidor
    from .app import PuertosFalsos
    from . import proyectos
    from .proyectos import get, post
    proyectos.PUERTO = 18437
    carpeta = Path(tempfile.mkdtemp())
    ruta = carpeta / "config.toml"
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    c0 = normalizar(cargar(ruta))
    ctx = Contexto(Motor(c0, lambda *x: None), PuertosFalsos([]), threading.RLock(), str(ruta), c0)
    crear_servidor(ctx, proyectos.PUERTO)
    cfg = get("/api/config"); cfg["secuencia"][0]["ancla"] = "ritmo,movimiento"; post("/api/config", cfg)
    antes = get("/api/config")["secuencia"][0]
    codigo, _ = post("/api/ajuste", {"cambios": [["secuencia", 0, "mutacion", 0.9]], "juntar": True})
    d = get("/api/config")["secuencia"][0]
    bien &= ok(codigo == 200 and d["mutacion"] == 0.9, f"el nano pone la mutación en 0.9 y queda ({d['mutacion']})")
    bien &= ok(d["ancla"] == "ritmo" and d["densidad"] == antes["densidad"], "«Movimiento» pasa a ser tuyo; «Ritmo» sigue de la seed")
    bien &= ok(d["mutar_cada"] == antes["mutar_cada"], "lo demás del módulo queda como lo dejó la seed")
    post("/api/ajuste", {"cambios": [["secuencia", 0, "mutacion", 0.4]], "juntar": True})
    bien &= ok(get("/api/config")["secuencia"][0]["mutacion"] == 0.4, "y lo sigues moviendo")

    print("\nPresets (clips): cargar uno y volver a «sin clip»")
    cfg = get("/api/config"); cfg["secuencia"][0].update(estilo="clasico", figura="pedal", ancla=""); post("/api/config", cfg)
    post("/api/clip/guardar", {"fila": 0, "nombre": "Mi Goa"})
    cfg = get("/api/config"); cfg["secuencia"][0].update(estilo="rolling"); post("/api/config", cfg)
    i = next(k for k, c in enumerate(get("/api/config")["clip"]) if c["nombre"] == "Mi Goa")
    post("/api/lanzar", {"fila": 0, "clip": i})
    e = get("/api/estado")["filas"][0]
    d = get("/api/config")["secuencia"][0]
    bien &= ok(e["clip"] == "Mi Goa" and d["estilo"] == "clasico", "cargar el preset lo pone tal cual (Goa clásico)")
    codigo, _ = post("/api/clip/soltar", {"fila": 0})
    e2 = get("/api/estado")["filas"][0]
    bien &= ok(codigo == 200 and not e2["clip"] and get("/api/config")["secuencia"][0] == d, "«Sin clip» lo suelta sin cambiar lo que suena")
    cfg = get("/api/config"); cfg["secuencia"][0]["ancla"] = "estilo"
    estilos = set()
    for x in SEEDS[:10]:
        cfg["secuencia"][0]["seed"] = x; post("/api/config", cfg)
        estilos.add(get("/api/config")["secuencia"][0]["estilo"])
    bien &= ok(len(estilos) >= 4, f"y con «Estilo» marcado, otra seed sale de Goa clásico ({sorted(estilos)})")
    codigo, _ = post("/api/clip/soltar", {"motor": "bajo"})
    bien &= ok(codigo == 200, "también en el bajo, los pads y el diálogo")
    shutil.rmtree(carpeta, ignore_errors=True)

    print("\n" + ("Todo bien" if bien else "HAY FALLAS"))
    sys.exit(0 if bien else 1)


if __name__ == "__main__":
    main()
