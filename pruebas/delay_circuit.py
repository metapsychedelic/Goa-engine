"""Delay propio de la Circuit por NRPN.

  python3 -m pruebas.delay_circuit
"""
import sys
from goa.config import normalizar, a_toml
from pruebas.circuit import base, arrancar, compases, cambiar, ok
import tomllib
from goa import estudio
r = []
cfg = base(delay_figura="n1_4", delay_feedback=60, delay_width=100, delay_ratio=0)
m, reg = arrancar(cfg); compases(m, 1)
r.append(ok([b for _, a, b in reg.cc(98)] == [8, 9, 10], f"sin número de sync no manda el 1:7 {reg.cc(98)}"))
cfg = base(delay_figura="n1_4", delay_feedback=60); cfg["delay_sync"]["n1_4"] = 11; cfg = normalizar(cfg)
m, reg = arrancar(cfg); compases(m, 2)
r.append(ok([b for _, a, b in reg.cc(98)] == [7, 8] and [b for _, a, b in reg.cc(6)] == [11, 60], "manda sync y feedback una sola vez"))
reg.msgs.clear(); cambiar(m, delay_feedback=90) ; compases(m, 1)
r.append(ok([b for _, a, b in reg.cc(98)] == [8] and [b for _, a, b in reg.cc(6)] == [90], "al cambiar manda solo lo que cambió"))
r.append(ok(not reg.cc(98, 0) and not [1 for _, a, b in reg.cc(98) if b in (18, 19, 20)], "no toca la reverb"))
r.append(ok(normalizar(tomllib.loads(a_toml(cfg)))["delay_sync"]["n1_4"] == 11, "se guarda y se vuelve a leer"))
a = {"tema": {"delay": "goa"}, "partes": [{"compases": 16}, {"compases": 16, "delay": "rise"}]}
ms = {}; estudio.aplicar_delay(a, cfg, ms)
r.append(ok(sorted(ms) == [0, 16 * estudio.TICKS_POR_COMPAS] and [x[4] for x in ms[0] if x[3] == 6] == [70, 110, 0], f"Estudio: tema y parte {sorted(ms)}"))
v = estudio.validar(estudio.tema_nuevo(cfg, "x", "F", "frigio", 140) | {})
v["tema"]["delay"] = "goa"; v["partes"][1]["delay"] = "rise"; v = estudio.validar(v)
r.append(ok(v["tema"]["delay"] == "goa" and v["partes"][1]["delay"] == "rise", "el Estudio lo conserva al guardar"))
print("TODO OK" if all(r) else "HAY FALLAS")

cfg = base(activo=False)
cfg["delay_tema"].update(activo=True, delay_feedback=70, delay_s1=50)
cfg = normalizar(cfg)
m, reg = arrancar(cfg); compases(m, 2)
ok([b for _, a, b in reg.cc(6)] == [70] and [b for _, a, b in reg.cc(111)] == [50] and not reg.cc(88), "delay del tema funciona con la Circuit apagada y no toca la reverb") or sys.exit(1)
ms = {}
estudio.aplicar_delay({"tema": {"delay_figura": "n1_4", "delay_s1": 40}, "partes": [{"compases": 4}]}, dict(cfg, delay_sync={"n1_4": 9}), ms)
ok([x[3:] for x in ms[0]] == [(111, 40), (99, 1), (98, 7), (6, 9)], "Estudio: figura y envío del tema") or sys.exit(1)
m = estudio.delay_en({"tema": {"delay_s1": 40}, "partes": [{"compases": 4, "delay": "goa"}, {"compases": 4, "delay": "negra"}]}, dict(cfg, delay_sync={"n1_4": 9, "n1_8p": 8}), 500)
ok([x[2:] for x in m] == [(111, 40), (99, 1), (98, 7), (6, 9), (99, 1), (98, 8), (6, 60), (99, 1), (98, 9), (6, 100), (99, 1), (98, 10), (6, 0)], "Estudio: en Play a mitad de la parte 2 repone envíos y su preset") or sys.exit(1)
