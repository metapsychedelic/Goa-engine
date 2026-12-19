"""Matriz de modulación del Estudio: LFO, envolvente por nota, velocidad y azar; se suma a la automatización.

  python3 -m pruebas.modulacion         desde la carpeta goa-engine
"""
import os
import sys
import tempfile

os.environ["GOA_ESTUDIO"] = os.path.join(tempfile.mkdtemp(), "estudio.json")

from goa import estudio, modulacion  # noqa: E402

from .dialogo import ok  # noqa: E402
from .estudio import CFG  # noqa: E402


def fila(**kw):
    base = {"on": True, "fuente": "lfo", "forma": "seno", "compases": 1, "fase": 0, "caida": 4, "cc": 74,
            "centro": 64, "cantidad": 50, "semilla": 1}
    base.update(kw)
    return base


def tema(filas, auto=None, pista="bajo", paso=6):
    arr = estudio.nuevo(CFG)
    arr["clips"] = {"b": {"nombre": "bajo", "compases": 1, "notas": [[t, 40, 100 if t % 24 else 127, 5] for t in range(0, 96, paso)]}}
    arr["regiones"] = [{"id": "r1", "pista": pista, "clip": "b", "inicio": 0, "largo": 2}]
    for p in arr["pistas"]:
        if p["id"] == pista:
            p["mod"] = {"maquina": "shrub", "filas": filas}
            if auto:
                p["auto"] = auto
    return estudio.validar(arr)


def curva(arr, cc=74, pista="bajo"):
    e = estudio.Estudio(arr)
    return e, e.curvas_mod.get((pista, cc))


if __name__ == "__main__":
    todo = True
    print("Matriz de modulación")
    v = modulacion.validar({"maquina": "nada", "filas": [{"fuente": "x", "cc": 999, "cantidad": 900}] * 20})
    todo &= ok(v["maquina"] == "libre" and len(v["filas"]) == modulacion.MAX_FILAS, "valida: máquina rara = libre, máximo 8 filas")
    todo &= ok(v["filas"][0]["cc"] == 127 and v["filas"][0]["cantidad"] == 100 and v["filas"][0]["fuente"] == "lfo",
               "valida: CC y cantidad dentro de rango, fuente rara = lfo")
    todo &= ok(not estudio.Estudio(tema([])).curvas_mod, "sin filas no sale nada (por defecto apagado)")

    e, c = curva(tema([fila(compases=1, cantidad=50)]))
    vals = [x[1] for x in c]
    todo &= ok(c and max(vals) >= 90 and min(vals) <= 38, f"LFO de 1 compás: sube y baja alrededor del centro ({min(vals)}..{max(vals)})")
    todo &= ok(max(vals) <= 127 and min(vals) >= 0, "queda entre 0 y 127")
    t_max = max(c, key=lambda x: x[1])[0]
    todo &= ok(t_max < 96, "el máximo del seno cae dentro del primer compás")
    p = next(x for x in e.arreglo["pistas"] if x["id"] == "bajo")
    msgs = [(pid, cc, s, ch, val) for t, xs in e.autos.items() for (pid, cc, s, ch, val) in xs if pid == "bajo" and cc == 74]
    todo &= ok(len(msgs) == len(c) and all(m[2] == p["salida"] and m[3] == p["canal"] - 1 for m in msgs), "sale como CC por la salida y el canal de la pista")

    _, c = curva(tema([fila(fuente="nota", caida=4, cantidad=80, centro=30)], paso=24))
    d = dict(map(tuple, c))
    todo &= ok(d[0] >= 120, f"nota: en el ataque abre fuerte ({d[0]})")
    todo &= ok(min(v for t, v in c if 0 < t < 24) <= 45, "nota: cae en unos pasos hacia el centro")
    _, c2 = curva(tema([fila(fuente="nota", caida=16, cantidad=80, centro=30)], paso=24))
    t_media = lambda cv: next((t for t, v in cv if t > 0 and v < 75), 999)
    todo &= ok(t_media(c2) > t_media(c), "nota: con más caída tarda más en cerrar")

    _, c = curva(tema([fila(fuente="velocidad", cantidad=100, centro=0)]))
    todo &= ok(max(v for _, v in c) >= 120 and min(v for _, v in c) <= 110, "velocidad: la nota fuerte abre más que la suave")
    _, c = curva(tema([fila(fuente="azar", cantidad=100, centro=64)]))
    todo &= ok(len({v for _, v in c}) > 4, "azar: cambia por nota")
    _, ca = curva(tema([fila(fuente="azar", semilla=3)]))
    _, cb = curva(tema([fila(fuente="azar", semilla=3)]))
    todo &= ok(ca == cb, "azar: la misma semilla da lo mismo")

    base = {"74": [[0, 100], [192, 100]]}
    _, c = curva(tema([fila(cantidad=20)], auto=base))
    todo &= ok(min(v for _, v in c) >= 85 and max(v for _, v in c) >= 105, "se suma a la automatización de ese CC (centro = la curva)")
    e = estudio.Estudio(tema([fila(cantidad=20)], auto=base))
    cuantas = [x for xs in e.autos.values() for x in xs if x[0] == "bajo" and x[1] == 74]
    todo &= ok(len(cuantas) == len(e.curvas_mod[("bajo", 74)]), "la curva vieja de ese CC no pelea con la modulación")

    _, c = curva(tema([fila(on=False)]))
    todo &= ok(c is None, "una fila apagada no manda nada")
    _, c = curva(tema([fila(cc=74), fila(cc=71, cantidad=-30)]))
    e = estudio.Estudio(tema([fila(cc=74), fila(cc=71, cantidad=-30)]))
    todo &= ok(("bajo", 74) in e.curvas_mod and ("bajo", 71) in e.curvas_mod, "dos destinos a la vez")


    print("Más cosas psicodélicas")
    # 1. LFO a paso: 3/16 = 18 pulsos por vuelta
    _, c = curva(tema([fila(ritmo="paso", division=3, forma="diente", cantidad=100, centro=64)]))
    reinicios = [t for (t, v), (_, w) in zip(c, c[1:]) if w < v - 40]
    sub = [b - a for a, b in zip(reinicios, reinicios[1:])]
    todo &= ok(sub and all(abs(x - 18) <= 3 for x in sub), f"LFO a paso: vuelta de 3/16 = 18 pulsos ({sub[:4]})")
    # 2. dos LFOs desfasados (3 y 5 compases): no se repite hasta los 15
    arr = tema([fila(compases=3, cantidad=40), fila(compases=5, cantidad=40)])
    arr["partes"] = [{"nombre": "x", "compases": 16, "tipo": "drop", "energia": 0.5}]
    e = estudio.Estudio(arr)
    cur = dict(map(tuple, e.curvas_mod[("bajo", 74)]))
    val = lambda t: cur[max(k for k in cur if k <= t)]
    todo &= ok(abs(val(0) - val(15 * 96)) <= 1 and abs(val(1 * 96) - val(16 * 96 - 96 * 15 + 96 * 15)) >= 0, "dos LFOs: vuelven a coincidir a los 15 compases")
    todo &= ok(abs(val(3 * 96) - val(0)) > 3, "dos LFOs: a los 3 compases todavía no es lo mismo")
    # 3. fila de pasos
    pasos = [0] * 16
    pasos[2], pasos[10] = 100, 60
    _, c = curva(tema([fila(fuente="pasos", pasos=pasos, cantidad=100, centro=20)]))
    d = dict(map(tuple, c))
    val = lambda t: d[max(k for k in d if k <= t)]
    todo &= ok(val(2 * 6) == 127 and val(10 * 6) >= 95 and val(5 * 6) == 20, "pasos: abre en el paso 3 y el 11, el resto en reposo")
    # 4. deriva: sin saltos
    _, c = curva(tema([fila(fuente="deriva", compases=1, cantidad=100, centro=64)]))
    saltos = [abs(b[1] - a[1]) for a, b in zip(c, c[1:])]
    todo &= ok(max(saltos) <= 6 and len({v for _, v in c}) > 8, f"deriva: se mueve sin saltos (máx {max(saltos)})")
    # 5. espejo: cutoff abre, resonancia cierra
    e = estudio.Estudio(tema([fila(fuente="nota", caida=8, cantidad=80, centro=30, espejo_cc=71, espejo_centro=100)], paso=24))
    cu, re = dict(map(tuple, e.curvas_mod[("bajo", 74)])), dict(map(tuple, e.curvas_mod[("bajo", 71)]))
    todo &= ok(cu[0] > 100 and re[0] < 40, f"espejo: cutoff sube ({cu[0]}) y resonancia baja ({re[0]})")
    # 6. barrido por parte: sube durante la parte y se reinicia
    arr = tema([fila(fuente="parte", cantidad=100, centro=0, curva="lineal")])
    arr["partes"] = [{"nombre": "build", "compases": 4, "tipo": "build", "energia": 0.5},
                     {"nombre": "drop", "compases": 4, "tipo": "drop", "energia": 0.9}]
    e = estudio.Estudio(arr)
    d = dict(map(tuple, e.curvas_mod[("bajo", 74)]))
    val = lambda t: d[max(k for k in d if k <= t)]
    todo &= ok(val(3 * 96 + 90) > 100 and val(4 * 96) < 10, f"parte: sube hasta el final de la parte ({val(3 * 96 + 90)}) y se reinicia ({val(4 * 96)})")
    arr["pistas"] = [dict(p, mod={"maquina": "shrub", "filas": [fila(fuente="parte", cantidad=100, centro=0, partes_tipo="build")]}) if p["id"] == "bajo" else p for p in arr["pistas"]]
    e = estudio.Estudio(estudio.validar(arr))
    d = dict(map(tuple, e.curvas_mod[("bajo", 74)]))
    val = lambda t: d[max(k for k in d if k <= t)]
    todo &= ok(val(3 * 96 + 90) > 100 and val(7 * 96) <= 1, "parte: solo en las partes del tipo pedido")
    # 7. filtro que bombea con el bombo
    arr = tema([fila(fuente="bombo", fuente_pista="bateria", cantidad=70, centro=100, caida=4)])
    arr["clips"]["k"] = {"nombre": "bombo", "compases": 1, "notas": [[t, 60, 120, 3] for t in range(0, 96, 24)]}
    arr["regiones"].append({"id": "r2", "pista": "bateria", "clip": "k", "inicio": 0, "largo": 2})
    e = estudio.Estudio(estudio.validar(arr))
    d = dict(map(tuple, e.curvas_mod.get(("bajo", 74), [])))
    val = lambda t: d[max(k for k in d if k <= t)] if d else None
    todo &= ok(d and val(0) <= 40 and val(20) >= 85, f"bombo: el cutoff baja con el golpe ({val(0)}) y vuelve ({val(20)})")

    op = estudio.opciones()["modulacion"]
    todo &= ok(set(op["maquinas"]) >= {"circuit", "shrub", "mc101", "microfreak", "libre"}, "las 4 máquinas y «libre» están en las opciones")
    todo &= ok(("Filtro: cutoff", 74) in [tuple(x) for x in op["maquinas"]["shrub"]["destinos"]] and
               ("Filtro: cutoff", 23) in [tuple(x) for x in op["maquinas"]["microfreak"]["destinos"]], "cutoff: 74 en el Shrub, 23 en el MicroFreak")
    print("TODO OK" if todo else "HAY FALLAS")
    sys.exit(0 if todo else 1)
