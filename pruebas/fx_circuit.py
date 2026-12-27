"""Efectos de cada sinte de la Circuit (distorsión, chorus, EQ, macros).

  python3 -m pruebas.fx_circuit
"""
import sys
from goa.config import normalizar, a_toml
from pruebas.circuit import base, arrancar, compases, ok
import tomllib
from goa import estudio

r = []
cfg = base(); cfg["fx_circuit"].update(s1_dist=80, s1_dist_tipo=5, s2_macro1=30); cfg = normalizar(cfg)
m, reg = arrancar(cfg); compases(m, 2)
r.append(ok([b for _, a, b in reg.cc(91, 0)] == [80] and [b for _, a, b in reg.cc(80, 1)] == [30], "manda una vez, cada uno a su sinte"))
r.append(ok(not reg.cc(93, 0) and not reg.cc(80, 0), "lo que está en «no tocar» no se manda"))
r.append(ok(normalizar(tomllib.loads(a_toml(cfg)))["fx_circuit"]["s1_dist"] == 80, "se guarda y se vuelve a leer"))
v = estudio.validar(estudio.tema_nuevo(cfg, "x", "F", "frigio", 140) | {})
v["tema"]["fx"] = {"s1_dist": 80, "s2_chorus": -1, "otro": 3}; v = estudio.validar(v)
r.append(ok(v["tema"]["fx"] == {"s1_dist": 80}, f"el Estudio lo conserva al guardar {v['tema']['fx']}"))
e = estudio.Estudio(dict(v, activo=True)); e.cfg = cfg
out = []; e.start(); e.tick(lambda *x: out.append(x))
r.append(ok(("Circuit", "control_change", 0, 91, 80) in out, "Estudio: se manda en cada Play"))
out.clear(); e._patch(lambda *x: out.append(x), "Circuit", 0, 7)
r.append(ok([x[1] for x in out][:2] == ["program_change", "control_change"] and out[1][3:] == (91, 80), "Estudio: tras cargar un patch se repone"))
print("TODO OK" if all(r) else "HAY FALLAS"); sys.exit(0 if all(r) else 1)
