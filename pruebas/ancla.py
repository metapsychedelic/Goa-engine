"""La seed cambia más (también el ritmo) y «La seed también decide» (anclas por módulo).

  python3 -m pruebas.ancla
"""

import itertools
import sys

from goa import generador as g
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
        ritmos = len({tuple(x["suena"] for x in p) for p in pats})
        minimo_ritmos = 4 if figura in ("pulsos", "mantra", "piano") else 15   # negras sostenidas: el ritmo es la figura
        bien &= ok(distintos >= 33 and ritmos >= minimo_ritmos and all(any(x["suena"] for x in p) for p in pats),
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
    bien &= ok(a["ancla"] == "notas,ritmo,movimiento", f"guarda solo módulos que existen ({a['ancla']})")
    otros = []
    for seed in SEEDS[:12]:
        c = normalizar(dict(c1, secuencia=[dict(a, seed=seed)] + c1["secuencia"][1:]))["secuencia"][0]
        otros.append(c)
    anclados = [k for m in ("notas", "ritmo", "movimiento") for k in g.CLAVES_ANCLA[m] if k in a]
    bien &= ok(len({tuple(c[k] for k in anclados) for c in otros}) >= 10, "otra seed, otros valores en lo anclado")
    bien &= ok(all(c["swing"] == 0.2 and c["octava"] == 1 and c["posicion"] == "offbeat" and c["largo"] == 16 for c in otros),
               "posición, swing, octava y largo quedan tuyos")
    bien &= ok(all(c["gate"] == a["gate"] and c["remate"] == a["remate"] for c in otros), "lo no marcado (articulación, figura) no cambia")
    bien &= ok(all(0.7 <= c["densidad"] <= 1 and 0.2 <= c["pedal"] <= 0.8 and c["mutacion"] <= 0.35 and c["mutar_cada"] in (4, 8, 16)
                   for c in otros), "valores en rangos que no rompen la secuencia")
    figs = {normalizar(dict(c1, secuencia=[dict(a, seed=x, ancla="figura")] + c1["secuencia"][1:]))["secuencia"][0]["figura"] for x in SEEDS}
    bien &= ok(len(figs) >= 6 and "tresillo" not in figs, f"la figura también ({len(figs)} distintas, sin tresillo)")
    sin = dict(a, ancla="")
    c = normalizar(dict(c1, secuencia=[dict(sin, seed="OTRA", pedal=0.9)] + c1["secuencia"][1:]))["secuencia"][0]
    bien &= ok(c["pedal"] == 0.9, "al desmarcar, lo eliges tú (queda lo que tenía)")
    roll = normalizar(dict(c1, secuencia=[dict(a, estilo="roll", pedal=0.9)] + c1["secuencia"][1:]))["secuencia"][0]
    bien &= ok(roll["pedal"] == 0.9, "piano roll y biblioteca no se anclan")
    for m in g.ANCLAS:
        for e in ("rolling", "clasico", "psytrance"):
            v = g.ANCLAS[m](__import__("random").Random(1), {"estilo": e})
            bien &= ok(set(v) <= set(g.CLAVES_ANCLA[m]), f"{m}/{e}: solo toca sus claves") if not set(v) <= set(g.CLAVES_ANCLA[m]) else True

    print("\nEl nanoKONTROL2 (y la app) nunca quedan bloqueados")
    s0 = dict(a, ancla="ritmo,notas")
    m = g.soltar(s0, "pedal")
    bien &= ok(m == "notas" and s0["ancla"] == "ritmo", "mover el pedal suelta solo «Notas»")
    bien &= ok(g.soltar(s0, "swing") is None and s0["ancla"] == "ritmo", "un ajuste que no es de la seed no suelta nada")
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
    shutil.rmtree(carpeta, ignore_errors=True)

    print("\n" + ("Todo bien" if bien else "HAY FALLAS"))
    sys.exit(0 if bien else 1)


if __name__ == "__main__":
    main()
