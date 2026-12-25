"""python3 -m pruebas.mezcla"""
import copy

from goa import estudio, mezcla as m
from goa.relevo import NOTAS_DRUM

pistas = {"bajo": {"id": "bajo", "tipo": "notas", "salida": "c", "canal": 1}, "pads": {"id": "pads", "tipo": "notas", "salida": "c", "canal": 2},
          "a": {"id": "a", "tipo": "notas", "salida": "s", "canal": 3},
          "bat": {"id": "bat", "tipo": "bateria", "salida": "c", "canal": 10}}
BOMBO, HAT = NOTAS_DRUM[1], NOTAS_DRUM[3]
X = 16 * 96


def tema():
    ev = {}
    for t in range(0, 24 * 96, 6):
        b = t >= X
        ev[t] = [("c", 0, 40, 100, 5), ("c", 9, HAT, 80, 3)]
        if not b or t % 12 == 0:
            ev[t].append(("s", 2, (70 if b else 60) + (t // 6) % 4, 100, 5))
        if t % 24 == 0:
            ev[t].append(("c", 9, BOMBO, 100, 3))
    return ev


def voz(ev, a, z, ch=2):
    return [(t, e[2]) for t in sorted(ev) if a <= t < z for e in ev[t] if e[1] == ch]


def aplicar(tipo, desde, hasta, **k):
    ev, ms = tema(), {}
    b = m.validar({"mezcla": [dict(k, tipo=tipo, desde=desde, hasta=hasta)]}, 24)
    m.aplicar(b, ev, ms, pistas, False, lambda n, x, y: n, [0, X], ("MC", 15))
    return ev


base = tema()
NUEVAS = ("crece", "aparece", "anticipa", "entrada", "hueco", "rafaga", "platillo")
for tipo in [t for t in m.TIPOS if t not in NUEVAS]:   # todas compilan, y nada cambia antes de su zona
    ev = aplicar(tipo, 8 * 16, 16 * 16)
    assert voz(ev, 0, 8 * 96 - 96) == voz(base, 0, 8 * 96 - 96), tipo
    assert all(e[4] >= 1 for v in ev.values() for e in v), tipo
    if tipo != "filtro":
        assert ev != base, tipo

ev = aplicar("evolucion", 8 * 16, 16 * 16)
parecido = [sum(n >= 70 for _t, n in voz(ev, c * 96, (c + 2) * 96)) / max(1, len(voz(ev, c * 96, (c + 2) * 96))) for c in (8, 10, 12, 14)]
assert parecido == sorted(parecido) and parecido[-1] > parecido[0], parecido
assert voz(ev, 14 * 96, 15 * 96) == [(t - 96, n) for t, n in voz(ev, 15 * 96, 16 * 96)]          # cada etapa se repite
ev = aplicar("llamada", 8 * 16, 16 * 16)
assert voz(ev, 15 * 96, X)[0][1] >= 70 and voz(ev, 14 * 96, 15 * 96)[0][1] < 70
ev = aplicar("sinbombo", 14 * 16, 16 * 16)
assert not [1 for t in ev if 14 * 96 <= t < X for e in ev[t] if e[1] == 9 and e[2] == BOMBO]
ev = aplicar("roll", 15 * 16, 16 * 16)
assert len(voz(ev, X - 24, X)) >= 4 and len(set(n for _t, n in voz(ev, X - 24, X))) == 1
ev = aplicar("echo", 15 * 16, 16 * 16)
assert not [1 for t in ev if X - 96 <= t < X for e in ev[t] if e[1] in (0, 9)]
ev = aplicar("scatter", 15 * 16, 16 * 16, pad=8)
assert ("MC", 15, 67, 100, 96) in ev[X - 96]
ev = aplicar("teaser", 8 * 16, 16 * 16)
assert voz(ev, 8 * 96, 9 * 96)[0][1] >= 70 and voz(ev, 9 * 96, 10 * 96) == voz(base, 9 * 96, 10 * 96)

# Lo de antes (relevos y filtros) se convierte.
viejo = m.validar({"relevos": [{"en": 16, "compases": 8, "estilo": "suave"}], "filtros": [{"desde": 0, "hasta": 64, "tipo": "altos"}]}, 24)
assert [(b["tipo"], b["desde"], b["hasta"], b["paso"]) for b in viejo] == [("filtro", 0, 64, "altos"), ("suave", 128, 256, "bajos")]

# En el Estudio: el filtro vuelve a abierto al parar a mitad del bloque.
e = estudio.Estudio(None)
e.arreglo = {"activo": True, "pistas": [dict(pistas["bajo"])], "partes": [{"compases": 8}], "regiones": [], "clips": {},
             "mezcla": m.validar({"mezcla": [{"tipo": "filtro", "desde": 0, "hasta": 32}]}, 8), "filtro_bajo_cc": 16, "filtro_bajo_reposo": 0}
e.activo = True
e.compilar()
out = []
env = lambda *a: out.append(a)
e.start()
for _ in range(100):
    e.tick(env)
assert [x for x in out if x[1] == "control_change"][-1][-1] not in (0, 64)
out.clear()
e.stop(env)
assert sorted(x for x in out if x[1] == "control_change") == [("Circuit", "control_change", 15, 74, 64), ("c", "control_change", 0, 16, 0)]
# El CC del bajo se puede mandar a otro destino, y va aunque la pista esté muteada.
e.arreglo["pistas"][0]["mute"] = True
e.arreglo["filtro_bajo"] = {"salida": "CH345", "canal": 6}
e.compilar()
assert ("CH345", "control_change", 5, 16) in [x[:4] for v in e.mensajes.values() for x in v]
e.arreglo["filtro_bajo_cc"], e.arreglo["filtro_bajo_reposo"] = 80, 64
e.compilar()
v = [x[4] for t in sorted(e.mensajes) for x in e.mensajes[t] if x[0] == "CH345"]
assert v[0] == 64 and min(v) < 20 and v[-1] == 64 and max(v) == 64
print("mezcla: TODO OK")

# Las de dentro del compás y las sutiles
pistas["kit"] = {"id": "kit", "tipo": "kit", "salida": "k", "canal": 8, "filas": [{"papel": "crash", "nombre": "Crash", "nota": 49}, {"papel": "caja", "nombre": "Caja", "nota": 38}]}
for tipo in NUEVAS:
    ev = aplicar(tipo, 8 * 16, 8 * 16 + 8)
    assert voz(ev, 0, 8 * 96 - 96) == voz(base, 0, 8 * 96 - 96), tipo
    assert all(e[4] >= 1 and 1 <= e[3] <= 127 for v in ev.values() for e in v), tipo
A = 8 * 96
ev = aplicar("entrada", 8 * 16, 8 * 16 + 8)
assert not voz(ev, A, A + 48) and voz(ev, A + 48, A + 96) == voz(base, A + 48, A + 96)
assert not voz(ev, A + 36, A + 48, 0) and any(e[2] == 49 for e in ev[A + 48])
ev = aplicar("hueco", 9 * 16 - 8, 9 * 16)
assert not voz(ev, 9 * 96 - 48, 9 * 96, 0) and NOTAS_DRUM[2] in [n for _t, n in voz(ev, 9 * 96 - 48, 9 * 96, 9)]
ev = aplicar("rafaga", 9 * 16 - 4, 9 * 16)
assert len(voz(ev, 9 * 96 - 24, 9 * 96)) == 4
ev = aplicar("crece", 8 * 16, 16 * 16)
assert len(voz(ev, A, A + 96)) < len(voz(ev, X - 96, X))
print("mezcla (por dentro y sutiles): TODO OK")
