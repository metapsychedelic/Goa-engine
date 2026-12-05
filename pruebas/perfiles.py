"""«Otra, buscando…»: seeds de secuencia por perfil (Intro, Groove, Drop, Break, Clímax).

    python3 -m pruebas.perfiles
"""
import random

from goa import perfiles
from goa.config import normalizar
from pruebas.huella_sonora import ejemplo


def ok(cond, texto):
    print(("ok   " if cond else "FALLA ") + texto)
    return cond


def main():
    bien = True
    cfg = normalizar(ejemplo())
    for estilo in ("rolling", "arpegio3", "acido", "psytrance"):
        sec = dict(cfg["secuencia"][0], estilo=estilo, ancla="ritmo,notas,articulacion")
        for perfil in perfiles.ORDEN:
            hist, firmas, cumplen = [], set(), 0
            for k in range(5):
                r = perfiles.buscar(sec, perfil, hist, random.Random(f"{estilo}{perfil}{k}"))
                hist.append(r["seed"])
                cumplen += r["cumple"]
                # Lo que la app guarda: la secuencia con los cambios, normalizada (la seed vuelve a
                # decidir lo anclado): lo que puso el perfil tiene que quedar.
                c = dict(cfg, secuencia=[dict(sec, **r["cambios"])])
                n = normalizar(c)["secuencia"][0]
                bien &= ok(all(n[k2] == v for k2, v in r["cambios"].items()), f"{estilo}/{perfil}: lo del perfil queda al guardar") if k == 0 else True
                notas, m = perfiles.medir(n)
                firmas.add(perfiles._firma(notas))
            bien &= ok(cumplen >= 4, f"{estilo}/{perfil}: {cumplen} de 5 cumplen el perfil")
            bien &= ok(len(set(hist)) == 5 and len(firmas) >= 4, f"{estilo}/{perfil}: variedad ({len(firmas)} ideas distintas en 5)")
    intro = perfiles.buscar(dict(cfg["secuencia"][0]), "intro", rng=random.Random(1))
    drop = perfiles.buscar(dict(cfg["secuencia"][0]), "drop", rng=random.Random(1))
    bien &= ok(intro["cambios"]["pulso"] in (2, 4) and drop["cambios"]["pulso"] == 1, "Intro lenta, Drop a tiempo normal")
    try:
        perfiles.buscar(dict(cfg["secuencia"][0], estilo="roll"), "intro")
        bien &= ok(False, "el step sequencer no busca seeds")
    except ValueError:
        bien &= ok(True, "el step sequencer no busca seeds")
    # Desarrollar: la misma idea en las cinco secciones, en los dos sentidos.
    for estilo in ("rolling", "arpegio3", "acido"):
        sec = dict(cfg["secuencia"][0], estilo=estilo, seed="DES-1")
        for desde in ("climax", "intro"):
            punto = perfiles.buscar(sec, desde, rng=random.Random(estilo))   # una idea de esa sección
            idea = dict(sec, **punto["cambios"])
            v = {x["perfil"]: x for x in perfiles.desarrollar(idea)}
            cuenta = {k: perfiles.medir(normalizar(dict(cfg, secuencia=[dict(idea, **x["cambios"])]))["secuencia"][0])[1]["por_compas"] for k, x in v.items()}
            bien &= ok(cuenta["intro"] < cuenta["groove"] <= cuenta["drop"] <= cuenta["climax"] and cuenta["break"] <= cuenta["intro"],
                       f"{estilo}, desde {desde}: de menos a más notas {cuenta}")
            bien &= ok(all(x["cambios"]["pulso"] == 1 for k, x in v.items() if k in ("groove", "drop", "climax")), f"{estilo}, desde {desde}: groove, drop y clímax a tiempo normal")
            g, d = (normalizar(dict(cfg, secuencia=[dict(idea, **v[k]["cambios"])]))["secuencia"][0] for k in ("groove", "drop"))
            ng, nd = (set(perfiles.medir(x)[0]) for x in (g, d))
            bien &= ok(ng <= nd, f"{estilo}, desde {desde}: el groove cabe dentro del drop (misma idea, menos notas)")
    # Variantes de una sección del desarrollo: otro groove / velocidad / notas que se caen, misma seed.
    sec = dict(cfg["secuencia"][0], seed="VAR-1")
    for perfil in perfiles.ORDEN:
        vs = [perfiles.version(sec, perfil, n) for n in range(5)]
        distintas = {repr(sorted(v["cambios"].items())) for v in vs}
        bien &= ok(all(v["cambios"]["seed"] == "VAR-1" for v in vs) and len(distintas) >= 3 and sum(v["cumple"] for v in vs) >= 4,
                   f"{perfil}: {len(distintas)} variantes distintas de 5, misma idea")
    intro = perfiles.version(sec, "intro", 0)["cambios"]
    clim = perfiles.version(sec, "climax", 0)["cambios"]
    bien &= ok(intro["eco"] != "no" and clim["acentos_ciclo"] > 0 and clim["fusas"] > 0, "cada sección con su groove (eco en la intro; fusas y acentos en el clímax)")
    print("\nTodo bien" if bien else "\nHAY FALLAS")
    return 0 if bien else 1


if __name__ == "__main__":
    raise SystemExit(main())
