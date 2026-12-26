"""Modulación de cada escena del Taller (va en sus clips): dónde vale, sobre qué se suma y cómo deja los controles.

  python3 -m pruebas.modula_escena         desde la carpeta goa-engine
"""
import sys

from goa import estudio, modulacion

from .dialogo import ok
from .estudio import CFG
from .modulacion import fila

C = 96


def tema(filas, auto=None, mod=None, segunda=None, **region):
    """Tres partes de 4 compases; la escena está en la segunda (compases 4 a 8), en el bajo."""
    a = estudio.nuevo(CFG)
    a["partes"] = [{"nombre": x, "compases": 4, "energia": 0.5} for x in "ABC"]
    a["armonia"], a["tonica"], a["mezcla"], a["transiciones"] = [], [], [], []
    notas = [[t, 40, 100, 5] for t in range(0, 4 * C, 24)]
    a["clips"] = {"n": {"compases": 4, "notas": notas}, "m": {"compases": 4, "notas": notas, "modula": {"maquina": "shrub", "filas": filas}}}
    a["regiones"] = [{"id": "1", "pista": "bajo", "clip": "n", "desde": 0, "pasos": 64},
                     dict({"id": "2", "pista": "bajo", "clip": "m", "desde": 64, "pasos": 64}, **region)]
    if segunda:
        a["clips"]["m2"] = {"compases": 4, "notas": notas, "modula": {"maquina": "shrub", "filas": segunda}}
        a["regiones"].append({"id": "3", "pista": "bajo", "clip": "m2", "desde": 128, "pasos": 64})
    p = next(p for p in a["pistas"] if p["id"] == "bajo")
    p["auto"], p["mod"] = auto or {}, {"maquina": "shrub", "filas": mod or []}
    return estudio.validar(a)


def suena(a, limpio=False, cc=74, escucha=None):
    e = estudio.Estudio(dict(a, activo=True))
    if limpio:
        e.escucha = dict({"pista": "bajo", "notas": [], "compases": 4, "desde": 64, "pasos": 64, "loop": True, "solo": True, "limpio": True, "junto": []}, **(escucha or {}))
        e.compilar()
    return e, sorted((t, v) for t, xs in e.autos.items() for (pid, c, _s, _ch, v) in xs if pid == "bajo" and c == cc)


def en(pts, a, b):
    return [v for t, v in pts if a * C <= t < b * C]


if __name__ == "__main__":
    todo = True
    lfo = fila(compases=1, cantidad=50, centro=60)
    e, p = suena(tema([lfo]))
    todo &= ok(not en(p, 0, 4) and len(en(p, 4, 8)) > 50 and max(en(p, 4, 8)) > 85 and min(en(p, 4, 8)) < 35, "el LFO suena solo en su escena")
    todo &= ok([x for x in p if x[0] >= 8 * C] == [(8 * C, 60)], "al terminar la escena el control vuelve a su base")
    todo &= ok(suena(tema([lfo]), True)[1] == p, "se oye igual con «Efectos y modificadores» apagado")
    todo &= ok(not suena(tema([dict(lfo, on=False)]))[1] and not suena(tema([lfo], inactiva=True))[1], "apagado, o con la región desactivada, no manda nada")
    # Filtro fijo de la escena y de la siguiente
    auto = {"74": [[4 * C, 90], [8 * C - 1, 90], [8 * C, 30], [12 * C - 1, 30]]}
    _, p = suena(tema([dict(lfo, cantidad=20)], auto))
    todo &= ok(75 <= min(en(p, 4, 8)) < 90 < max(en(p, 4, 8)) <= 104 and en(p, 8, 12) == [30], "se mueve alrededor del filtro de la escena y respeta el de la siguiente")
    # La curva de otra parte no cambia la base de esta
    _, p = suena(tema([dict(lfo, cantidad=20)], {"74": [[0, 10], [2 * C, 10]]}))
    todo &= ok(45 <= min(en(p, 4, 8)) and p[-1] == (8 * C, 10), "una curva dibujada en otra parte no es la base, pero a ella se vuelve")
    # Se suma a la matriz de la pista, que sigue en las demás partes
    pista = [fila(compases=4, cantidad=10, centro=50)]
    solo, junto = suena(tema([], mod=pista))[1], suena(tema([dict(lfo, cantidad=30)], mod=pista))[1]
    todo &= ok(en(solo, 0, 4) == en(junto, 0, 4) and max(en(junto, 4, 8)) > max(en(solo, 4, 8)) + 10 and en(junto, 9, 12) == en(solo, 9, 12), "se suma a la matriz de la pista y no la cambia afuera")
    # Dos escenas seguidas: cada una con lo suyo, sin salto a la base entre medio
    e, p = suena(tema([lfo], segunda=[fila(compases=2, cantidad=20, centro=100)]))
    todo &= ok(min(en(p, 8, 12)) >= 85 and [v for t, v in p if t == 8 * C] == [100] and p[-1] == (12 * C, 100), "dos escenas seguidas: cada una con su modulación")
    # Parte de cero con la escena; el recorte la corre igual que a las notas
    base = [(t - 4 * C, v) for t, v in suena(tema([lfo]))[1] if t < 8 * C]
    corrida = tema([lfo]); corrida["regiones"][1]["desde"] = 72
    todo &= ok([(t - 4 * C - 48, v) for t, v in suena(estudio.validar(corrida))[1] if t < 8 * C + 48][:60] == base[:60], "la vuelta empieza con la región, esté donde esté")
    rec = [v for t, v in suena(tema([dict(lfo, forma="diente")], pasos=48, recorte=4))[1]]
    todo &= ok(abs(rec[0] - (60 + 0.5 * 63.5 * (2 * 0.25 - 1))) <= 2, "con recorte sigue por donde iba")
    # Fuentes a lo largo de la escena
    _, p = suena(tema([fila(fuente="parte", cantidad=100, centro=0, curva="lineal", partes_tipo="nada")]))
    todo &= ok(en(p, 4, 5)[0] == 0 and en(p, 7, 8)[-1] > 120, "«Sube durante la escena» va de punta a punta")
    dib = fila(fuente="dibujo", toda=True, cantidad=100, centro=0, curva="lineal", pasos=[0] * 8 + [100] * 8)
    _, p = suena(tema([dib]))
    todo &= ok(max(en(p, 4, 5)) == 0 and en(p, 4, 8)[-1] == 127, "dibujo: 16 puntos a lo largo de la escena")
    _, p = suena(tema([dict(dib, toda=False, compases=1)]))
    todo &= ok(max(en(p, 4, 5)) == 127 and min(en(p, 5, 6)) == 0, "dibujo: también por vueltas de N compases")
    todo &= ok(max(en(suena(tema([fila(fuente="nota", cantidad=60, centro=20)]))[1], 4, 5)) > 90, "golpe por nota: toma las notas de la escena")
    _, p = suena(tema([lfo, ]), cc=71)
    todo &= ok(not p and bool(suena(tema([dict(lfo, espejo_cc=71, espejo_centro=64)]), cc=71)[1]), "espejo en otro control")
    # Tocar de verdad: parar deja el control en su base; quitar la modulación mientras suena, también
    def toca(a, n):
        e = estudio.Estudio(dict(a, activo=True)); e.poner(dict(a, activo=True, desde=4)); sale = []
        env = lambda s, t, c, x, y: sale.append((t, x, y))
        e.start()
        for _ in range(n):
            e.tick(env)
        return e, sale, env
    e, sale, env = toca(tema([lfo]), 30)
    ult = [y for t, x, y in sale if t == "control_change" and x == 74][-1]
    e.stop(env)
    todo &= ok(ult != 60 and [y for t, x, y in sale if t == "control_change" and x == 74][-1] == 60, "al parar vuelve a la base")
    e, sale, env = toca(tema([lfo]), 30)
    e.poner(dict(tema([]), activo=True)); e.soltar_lo_quitado(env)
    todo &= ok([y for t, x, y in sale if t == "control_change" and x == 74][-1] == 60, "si se quita mientras suena, no queda donde estaba")
    v = estudio.validar(dict(tema([lfo]), clips={"x": {"compases": 1, "notas": [], "modula": {"maquina": "?", "filas": [{"cc": 999}] * 20}}, "y": {"compases": 1, "notas": [], "modula": 3}}))
    todo &= ok(len(v["clips"]["x"]["modula"]["filas"]) == modulacion.MAX_FILAS and "modula" not in v["clips"]["y"], "valida lo que llega")
    print("TODO OK" if todo else "HAY FALLAS")
    sys.exit(0 if todo else 1)
