"""Nota en el bombo y bajo parejo (straight), sin hardware.

  python3 -m pruebas.bajo_parejo            desde la carpeta goa-engine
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
    for e in ("rolling", "fullon", "galope", "saltado", "offbeat", "tresillo", "trote"):
        x, y = tocar(e), tocar(e, en_bombo=0.5)
        todo &= ok(not en(x) and en(y) == {0, 4, 8, 12} and all((n, v) == (38, 50) for p, n, v in y if p % 4 == 0)
                   and [q for q in y if q[0] % 4] == x, f"{e}: la raíz en cada bombo a la mitad de la fuerza; el resto no cambia")
    todo &= ok(en(tocar("rolling", en_bombo=0.5, en_bombo_donde="medios")) == {0, 8}
               and en(tocar("rolling", en_bombo=0.5, en_bombo_donde="uno")) == {0}, "se elige: 1 y 3, o solo el 1")
    g = tocar("goa90", en_bombo=0.3)
    todo &= ok([(p, n) for p, n, _ in g] == [(p, n) for p, n, _ in tocar("goa90")] and all(v == 30 for p, _, v in g if p % 4 == 0),
               "goa90: ya toca en el bombo, así que solo cambia la fuerza de esas notas")
    l = tocar("goa90_lsd", en_bombo=0.6)
    todo &= ok([(p, n) for p, n, _ in l] == [(p, n) for p, n, _ in tocar("goa90_lsd")], "goa90_lsd: no corta las notas ligadas")
    rango = lambda x: max(v for *_, v in x) - min(v for *_, v in x)  # noqa: E731
    r = [rango(tocar("rolling", acentos=0.5, vel_random=0.5, parejo=k)) for k in (0, 0.5, 1)]
    todo &= ok(r[0] > r[1] > r[2] == 0, f"parejo: la fuerza se empareja ({r})")
    malas = []
    for e in gb.ESTILOS:
        for modo in ("guiada", "libre"):
            s, _ = correr(armar("goa", modo=modo, estilo=e, en_bombo=0.6, parejo=0.8, slide=0.3, swing=0.3, fantasmas=0.3, evolucion=0.5), compases=16)
            if colgadas(s) or solapes_largos(s):
                malas.append((e, modo))
    todo &= ok(not malas, f"todos los estilos con todo a la vez: sin colgadas ni encimadas {malas or ''}")
    ns = estudio.capturar(armar("goa"), "bajo", compases=2, ajustes={"estilo": "rolling", "en_bombo": 0.5, "remates": False}, pura=True,
                          armonia={"tonica": "D", "escala": "frigio"})["notas"]
    todo &= ok(len(ns) == 32, "Estudio: el clip sale con las 16 notas por compás")
    print("\nTodo bien" if todo else "\nHay errores")
    raise SystemExit(0 if todo else 1)
