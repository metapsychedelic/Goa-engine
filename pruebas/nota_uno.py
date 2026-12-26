"""Nota en el 1 de los bajos Goa 90, con su velocidad, sin hardware.

  python3 -m pruebas.nota_uno            desde la carpeta goa-engine
"""

from goa import bajo as gb
from goa import estudio
from goa.escalas import Tonalidad

from .bajo import armar, colgadas, correr, ok, solapes_largos

T = Tonalidad("D", "frigio")


def tocar(estilo, compases=4, **extra):
    b = gb.Bajo(dict({"activo": True, "estilo": estilo, "remates": False, "movimiento": 0, "velocidad": 100}, **extra), T)
    ons = []
    for paso in range(compases * 16):
        for k in range(6):
            env = lambda s, tipo, c, n, v, p=paso: ons.append((p, n, v)) if tipo == "note_on" else None  # noqa: E731
            b.tick(paso * 6 + k, env)
            if k == 0:
                b.paso(paso, paso * 6, 38, None, False, env)
    return ons


if __name__ == "__main__":
    todo = True
    en = lambda x: {p % 16 for p, _, _ in x if p % 4 == 0}  # noqa: E731
    for e in gb.ESTILOS:
        if e not in gb.GOA90:
            todo &= ok(tocar(e) == tocar(e, nota_uno=True, nota_uno_vel=50), f"{e}: fuera de los Goa 90 no cambia nada")
    for e in sorted(gb.GOA90 - {"goa90_grave"}):
        y = tocar(e, 16, nota_uno=True, nota_uno_vel=50)
        todo &= ok(en(y) == {0, 4, 8, 12} and all(v == 50 for p, _, v in y if p % 4 == 0)
                   and {(p, n) for p, n, _ in tocar(e, 16)} <= {(p, n) for p, n, _ in y}, f"{e}: nota en cada bombo, con la velocidad elegida (50)")
    g = tocar("goa90", nota_uno=True, nota_uno_vel=30)
    todo &= ok([(p, n) for p, n, _ in g] == [(p, n) for p, n, _ in tocar("goa90")] and all(v == 30 for p, _, v in g if p % 4 == 0),
               "goa90: ya toca en el bombo, así que solo cambia la velocidad de esas notas")
    todo &= ok(max(n for p, n, _ in tocar("goa90_lsd", nota_uno=True) if p == 36) == 39, "la nota partida sigue en su altura")
    gr = tocar("goa90_grave", nota_uno=True)
    todo &= ok([(p, n) for p, n, _ in gr] == [(p, n) for p, n, _ in tocar("goa90_grave")], "capa grave: su 3+3+2 no se parte")
    malas = []
    for e in gb.ESTILOS:
        for modo in ("guiada", "libre"):
            s, _ = correr(armar("goa", modo=modo, estilo=e, nota_uno=True, slide=0.3, swing=0.3, fantasmas=0.3, evolucion=0.5), compases=16)
            if colgadas(s) or solapes_largos(s):
                malas.append((e, modo))
    todo &= ok(not malas, f"todos los estilos con todo a la vez: sin colgadas ni encimadas {malas or ''}")
    ns = estudio.capturar(armar("goa"), "bajo", compases=2, ajustes={"estilo": "goa90_lsd", "nota_uno": True, "remates": False}, pura=True,
                          armonia={"tonica": "D", "escala": "frigio"})["notas"]
    todo &= ok(len(ns) == 26, "Estudio: el clip sale con las notas de los cuatro bombos")
    print("\nTodo bien" if todo else "\nHay errores")
    raise SystemExit(0 if todo else 1)
