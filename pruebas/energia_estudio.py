"""python3 -m pruebas.energia_estudio"""
from goa import config, estudio
from goa.bateria import NOTAS as DRUM

cfg = config.cargar("config.ejemplo.toml")
a = estudio.tema_nuevo(cfg, "x", "F", "frigio", 142, None, 3, 8)
assert a["energia_suena"] is False
bat = next(p for p in a["pistas"] if p.get("tipo") in ("bateria", "kit"))
assert bat["tipo"] == "bateria"
pap = bat.get("papeles") or ["bombo", "caja", "hat", "capa"]
nota = {p: DRUM[pap.index(p) + 1] for p in ("bombo", "caja", "capa")}
for p, e in zip(a["partes"], (0.5, 0.15, 1.0)):
    p["energia"] = e
a["clips"] = {"b": {"nombre": "b", "compases": 1, "notas": [[0, nota["bombo"], 100, 6], [24, nota["caja"], 100, 6], [30, nota["capa"], 100, 6]]}}
a["regiones"] = [{"id": "r", "pista": bat["id"], "clip": "b", "desde": 0, "pasos": 24 * 16}]


def compilar(suena):
    e = estudio.Estudio(None)
    e.arreglo = estudio.validar(dict(a, energia_suena=suena, activo=True))
    e.compilar()
    d = (bat["salida"], bat["canal"] - 1)
    return lambda compas: {(t % 96, v[2], v[3]) for t, xs in e.eventos.items() if t // 96 == compas for v in xs if (v[0], v[1]) == d}


igual, cambia = compilar(False), compilar(True)
assert igual(0) == igual(8) == igual(16) and cambia(0) == igual(0), "apagada o al 50 % no cambia nada"
assert {n for _t, n, _v in cambia(8)} == {nota["bombo"]} and all(v < 100 for _t, _n, v in cambia(8)), "calma: solo bombo y más suave"
alto = cambia(16)
assert {(t, n) for t, n, _v in alto} >= {(12, nota["capa"]), (36, nota["capa"]), (60, nota["capa"]), (84, nota["capa"])}
assert any(n == nota["bombo"] and v > 100 for _t, n, v in alto)
assert estudio.tema_nuevo(cfg, "x", "F", "frigio", 142, "portal", seed=1)["energia_suena"] is True
print("energía del estudio: TODO OK")
