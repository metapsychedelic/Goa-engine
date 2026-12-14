"""Datos raros en el arreglo: validar nunca revienta con un error de Python (o limpia o da un ValueError
claro), lo validado siempre compila y validar dos veces da lo mismo. Toma un arreglo realista y le cambia
campos al azar por valores de otro tipo."""
import copy
import json
import logging
import random

from goa import estudio

logging.disable(logging.CRITICAL)


def base():
    from pruebas.estudio import CFG
    a = estudio.nuevo(CFG)
    llenas = [[t * 6, 60 + t % 7, 100, 6] for t in range(64)]
    ctx = {"tonica": "F", "escala": "frigio", "tono": 0, "raices": [0]}
    a["clips"] = {"c": {"nombre": "x", "compases": 4, "notas": llenas, "contexto": ctx,
                        "mods": [{"tipo": "densidad", "curva": [[0, 0.2], [1, 1]]}, {"tipo": "largo", "factor": 1.5}],
                        "tarjetas": [{"desde": 0, "hasta": 192, "seed": 5, "params": {"notas": 0.4, "densidad": [[0, 1], [1, 0.3]], "rotar": 1}}]}}
    a["regiones"] = [{"id": "r", "pista": "sec0", "clip": "c", "desde": 0, "pasos": 64}]
    a["transiciones"] = [{"desde": 16, "hasta": 32, "receta": "rise_largo", "seed": 3, "hueco": ["bajo"], "bateria": {"on": True, "pista": "bateria"},
                          "fx": {"on": True, "pista": "sec0", "nota": 60}, "sinte": {"on": True, "pista": "sec0", "modo": "stutter"},
                          "filtro": {"on": True, "pista": "sec0", "cc": 74}}]
    for p in a["pistas"]:
        if p["tipo"] == "bateria":
            p["golpes"] = [[16, 2, 40, 120, 16]]
        p["patches"] = [[0, 5, "x"]]
        p["auto"] = {"74": [[0, 0], [96, 127]]}
    return json.loads(json.dumps(estudio.validar(a)))


def caminos(o, ruta=()):
    yield ruta
    if isinstance(o, dict):
        for k, v in o.items():
            yield from caminos(v, ruta + (k,))
    elif isinstance(o, list):
        for i, v in enumerate(o[:3]):
            yield from caminos(v, ruta + (i,))


RAROS = [None, 0, -5, 3.7, "x", "", [], {}, [1, 2], {"a": 1}, True, 10 ** 9, [[0, 1], [1, 0.5]], [[None]]]

if __name__ == "__main__":
    b = base()
    todos = [r for r in caminos(b) if r]
    rng = random.Random(11)
    fallas = []
    for _ in range(3000):
        a = copy.deepcopy(b)
        for _k in range(rng.randint(1, 3)):
            r = rng.choice(todos)
            o = a
            try:
                for k in r[:-1]:
                    o = o[k]
                o[r[-1]] = copy.deepcopy(rng.choice(RAROS))
            except (KeyError, IndexError, TypeError):
                pass
        try:
            v = estudio.validar(a)
        except ValueError:
            continue
        except Exception as e:  # noqa: BLE001
            fallas.append(("validar", repr(e)))
            continue
        try:
            estudio.Estudio(dict(v, activo=True))
            if estudio.validar(json.loads(json.dumps(v))) != v:
                fallas.append(("validar dos veces cambia", r))
        except Exception as e:  # noqa: BLE001
            fallas.append(("compilar", repr(e)))
    print("fallas:", fallas[:5] if fallas else "ninguna")
