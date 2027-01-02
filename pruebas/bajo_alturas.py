"""«Hasta dónde sube» (todos los estilos de bajo) y «Después del bombo» (los que tocan en el tiempo), sin hardware.

  python3 -m pruebas.bajo_alturas            desde la carpeta goa-engine
"""

from goa import bajo as gb
from goa import config, obra

from .bajo import armar, colgadas, correr, ok, solapes_largos
from .nota_uno import tocar

MUCHO = {"movimiento": 1, "sube": 1, "evolucion": 1, "mutar_cada": 1, "remates": True, "remate_var": 1, "fusas": 1, "ciclo": 7, "slide": 0.3}


if __name__ == "__main__":
    todo = True
    for e in gb.ESTILOS:
        casa = 38 + (12 if gb.CASA.get(e) else 0)
        libre, alturas = tocar(e, 32, **MUCHO), {}
        for tope in (0, 1, 3, 5, 7, 10, 12):
            x = tocar(e, 32, alto_max=tope, **MUCHO)
            alturas[tope] = max(n for _, n, _ in x) - casa
            # En dub, dos raíces seguidas por encima de la barra se ligan (ya era así): con todo en la raíz puede faltar ese ataque.
            ritmo = {p for p, _, _ in x} <= {p for p, _, _ in libre} if e == "dub" else [p for p, _, _ in x] == [p for p, _, _ in libre]
            todo &= ok(alturas[tope] <= tope and ritmo, f"{e}: tope {tope}, llega a {alturas[tope]} y el ritmo no cambia")
        todo &= ok(sorted(alturas.values()) == list(alturas.values()), f"{e}: a más tope, más arriba")
        todo &= ok(tocar(e, 32, alto_max=24, **MUCHO) == libre, f"{e}: «Como el estilo» no cambia nada")
    for e in gb.ESTILOS:
        for extra in ({}, MUCHO, {"nota_uno": True}):
            antes, x = tocar(e, 16, **extra), tocar(e, 16, tras_bombo=True, **extra)
            if e in gb.SOBRE_BOMBO:
                todo &= ok(x and not [p for p, _, _ in x if p % 4 == 0] and min(p for p, _, _ in x) == (1 if e != "goa90_303" else min(p for p, _, _ in x)),
                           f"{e}: nada parte en el bombo")
            else:
                todo &= ok(x == antes, f"{e}: ya entra después del bombo, no cambia")
    base, x = tocar("goa90", 2), tocar("goa90", 2, tras_bombo=True)
    todo &= ok([(p - 1, n, v > 105) for p, n, v in x] == [(p, n, v > 105) for p, n, v in base], "goa90: las tres notas de cada tiempo se corren un paso, sin borrar ninguna")
    for e in ("goa90", "goa90_var", "goa90_mezcla", "goa90_lsd"):
        por = [{}, {}]
        for i, k in enumerate((False, True)):
            for p, _, _ in tocar(e, 16, tras_bombo=k):
                por[i][p // 4] = por[i].get(p // 4, 0) + 1
        todo &= ok(all(por[1].get(t, 0) == min(3, n) for t, n in por[0].items()), f"{e}: solo pierde una nota el tiempo que traía cuatro")
    for e in sorted(gb.GOA90 - {"goa90_grave"}):
        s, _ = correr(armar("goa", modo="libre", estilo=e, tras_bombo=True, slide=1), compases=8)
        sonando, cruza = {}, 0
        for ev in s:
            t, tipo, n = ev[0], next(z for z in ev if z in ("note_on", "note_off", "control_change", "pitchwheel", "program_change")), ev
            if tipo == "note_on":
                sonando[n[-2]] = t
            elif tipo == "note_off" and n[-2] in sonando:
                a = sonando.pop(n[-2])
                cruza += a // 24 != (t - 1) // 24
        todo &= ok(not cruza, f"{e}: ninguna nota tapa el bombo siguiente ({cruza})")
    malas = []
    for e in gb.ESTILOS:
        s, _ = correr(armar("goa", estilo=e, tras_bombo=True, alto_max=3, slide=0.3, swing=0.3, fantasmas=0.3, evolucion=0.5), compases=16)
        if colgadas(s) or solapes_largos(s):
            malas.append(e)
    todo &= ok(not malas, f"todo a la vez: sin colgadas ni encimadas {malas or ''}")
    r = {"estilo": "goa90_alta", "dens": 100, "control": {"alto_max": 0, "tras_bombo": True}}
    a = obra.ajustes_de("sec", r, "bajo")
    todo &= ok(a["alto_max"] == 0 and a["tras_bombo"] and obra.ajustes_de("sec", {**r, "control": {}}, "bajo")["alto_max"] == 24, "la capa alta en otra máquina también los recibe")
    todo &= ok(config.ESQUEMA_SECCIONES["bajo"]["alto_max"][1] == 24 and not config.ESQUEMA_SECCIONES["bajo"]["tras_bombo"][1], "de fábrica, todo suena como antes")
    print("\nTodo bien" if todo else "\nHay errores")
    raise SystemExit(0 if todo else 1)
