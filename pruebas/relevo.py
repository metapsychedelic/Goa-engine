from goa import relevo as r

pistas = {"bajo": {"id": "bajo", "tipo": "notas", "salida": "c", "canal": 1}, "pads": {"id": "pads", "tipo": "notas", "salida": "c", "canal": 2},
          "a": {"id": "a", "tipo": "notas", "salida": "s", "canal": 3}, "b": {"id": "b", "tipo": "notas", "salida": "s", "canal": 4},
          "bat": {"id": "bat", "tipo": "bateria", "salida": "c", "canal": 10}}
BOMBO, CAJA, HAT = r.NOTAS_DRUM[1], r.NOTAS_DRUM[2], r.NOTAS_DRUM[3]
X = 8 * 96


def tema():
    ev = {}
    for t in range(0, 16 * 96, 6):
        b = t >= X
        ev[t] = [("s", 2, 70 if b else 60, 100, 5), ("c", 0, 41 if b else 40, 100, 5), ("c", 9, HAT, 90 if b else 70, 3)]
        if b:
            ev[t].append(("s", 3, 80, 100, 5))
        if t % 24 == 0:
            ev[t].append(("c", 9, BOMBO, 110 if b else 100, 3))
    return ev


def de(ev, ch, desde, hasta, nota=None):
    return [(t, e) for t in sorted(ev) if desde <= t < hasta for e in ev[t] if e[1] == ch and (nota is None or e[2] == nota)]


def aplicar(estilo, filtro=False, largo=8):
    ev, m = tema(), {}
    r.aplicar(r.validar([{"en": 8, "compases": largo, "estilo": estilo, "filtro": filtro}], 16), ev, m, pistas, False, lambda n, x, y: n - 1)
    return ev, m


assert r.validar([{"en": 4, "compases": 16, "estilo": "suave"}, {"en": 4, "estilo": "eco"}, {"en": 99, "estilo": "eco"}], 16) == [
    {"id": "rl0", "en": 4, "compases": 4, "estilo": "suave", "filtro": False}]
ev, m = aplicar("suave", True)
assert de(ev, 0, 0, 16 * 96) == de(tema(), 0, 0, 16 * 96)                 # el bajo no se toca
assert {e[2] for _t, e in de(ev, 2, 0, 96)} == {60} and 69 in {e[2] for _t, e in de(ev, 2, 7 * 96, X)}   # B entra, ajustado
assert all(e[3] == 100 for _t, e in de(ev, 9, 0, X, BOMBO))               # el bombo de A hasta el 1 de B
assert {e[3] for _t, e in de(ev, 9, 96, 96 * 2, HAT)} == {70} and {e[3] for _t, e in de(ev, 9, 7 * 96, X, HAT)} == {90}
assert de(ev, 3, 0, X) and m and all(x[0][3] == 74 for x in m.values())
assert de(ev, 2, X, 16 * 96) == de(tema(), 2, X, 16 * 96)                  # B queda como es
ev, _ = aplicar("meta")
pri, ult = [e[2] for _t, e in de(ev, 2, 0, 96)], [e[2] for _t, e in de(ev, 2, 7 * 96, X)]
assert pri.count(60) > pri.count(69) and ult.count(69) > ult.count(60)
ev, _ = aplicar("eco")
assert de(ev, 2, 0, X) == de(tema(), 2, 0, X)                               # A igual hasta el cambio
ev2 = tema()
for t in list(ev2):
    if t >= X:
        ev2[t] = [e for e in ev2[t] if e[1] != 2]
r.aplicar(r.validar([{"en": 8, "compases": 8, "estilo": "eco"}], 16), ev2, {}, pistas, False, lambda n, x, y: n)
eco = de(ev2, 2, X, 16 * 96)
assert eco and eco[0][1][3] > eco[-1][1][3] and max(t for t, _e in eco) < X + 4 * 96
print("relevo: TODO OK")
