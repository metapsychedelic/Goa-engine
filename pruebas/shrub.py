"""Parches de la FM-1 (Shrub) desde cero: que salgan completos, repetibles y dentro de rango, y que la prueba no deje notas pegadas.

  python3 -m pruebas.shrub
"""
import contextlib
import io
import json
import tempfile
from pathlib import Path

from goa import shrub as S, shrub_prueba


class Sale:
    def __init__(self):
        self.m = []

    def send(self, m):
        self.m.append(m)


def leer(msgs):
    """Lo que queda en la máquina después de los CC."""
    n, alto, res = [127, 127], 0, {}
    for m in msgs:
        if m.type != "control_change":
            continue
        if m.control in (99, 98):
            n[m.control == 98] = m.value
        elif m.control == 6:
            alto = m.value
        elif m.control == 38:
            res[n[0] * 128 + n[1]] = alto * 128 + m.value
    return res


def main():
    fijos = {n for n, _ in S.P.values()} | {x for s in range(1, 17) for x in (*S.ranura(s), *S.aux(s))}
    assert len(fijos) == len(S.P) + 16 * 8 and max(fijos) < 411, "ningún NRPN repetido"
    assert S.ranura(1) == (65, 66, 67, 194) and S.ranura(2)[2] == 70 and S.ranura(9)[2] == 234 and S.ranura(16) == (253, 254, 255, 263) and S.aux(1)[0] == 298, "los leídos en el editor"
    assert (len(S.TABLAS), len(S.WARPS), len(S.FILTROS), len(S.FUENTES), len(S.RITMOS)) == (66, 50, 85, 26, 43) == (len(S.TABLA_DB), 50, len(S.FILTRO_DB), 26, 43)
    for t in S.TIPOS:
        distintos = set()
        for i in range(300):
            for av in (0, 50, 100):
                p = S.generar(t, i, av)
                q = S.pares(p)
                assert p == S.generar(t, i, av) and json.loads(json.dumps(p)) == p
                assert set(p["v"]) <= set(S.P) and {n for n, _ in q} == fijos and all(0 <= x <= 16383 for _, x in q), (t, i)
                assert q[0] == [89, 0] and q[-1][0] == 89 and .28 <= p["v"]["vol"] <= .95, "calla mientras cambia"
                assert all(a in S.FUENTES and b in S.DESTINOS and -1 <= c <= 1 for a, b, c, _ in p["mods"])
            distintos.add(json.dumps(p["v"], sort_keys=True))
        assert len(distintos) == 300
        print(f"ok   {S.NOMBRES[t]}: 300 seeds, todas distintas, completas y en rango")
    x = leer([type("M", (), {"type": "control_change", "control": c, "value": v}) for c, v in S.como_cc(S.pares(S.generar("lead", "A")))])
    assert x == dict(map(tuple, S.pares(S.generar("lead", "A")))), "los CC dicen lo mismo que los números"
    assert abs(S.hz(425) - .5) < .01 and abs(S.seg(1) - .5) < .01, "Hz y segundos como los muestra el editor"
    shrub_prueba.time = type("T", (), {"sleep": staticmethod(lambda s: None)})
    shrub_prueba.FAVORITOS = Path(tempfile.mkdtemp()) / "f.json"
    shrub_prueba.guardar.__defaults__ = (shrub_prueba.FAVORITOS,)
    sale, teclas = Sale(), iter(["", "", "", "", "3", "g", "+", "7", "r", "x", "q"])
    with contextlib.redirect_stdout(io.StringIO()):
        shrub_prueba.correr(sale, 3, 128, lambda _: next(teclas))
    suenan = set()
    for m in sale.m:
        assert m.channel == 3
        if m.type == "note_on":
            suenan.add(m.note)
        elif m.type == "note_off":
            suenan.discard(m.note)
    assert not suenan and json.loads(shrub_prueba.FAVORITOS.read_text())[0]["tipo"] == "morph" and next(m for m in sale.m if m.type == "program_change").program == 127
    q = dict(map(tuple, S.pares(S.generar("morph", "A"))))
    assert all(q[S.aux(s)[2]] == q[S.aux(s)[3]] == 8192 for s in range(1, 17)), "las curvas de las conexiones van al centro: en 0 casi no modulan"
    print("ok   la prueba en la máquina: canal, preset base, guardar, y ninguna nota pegada")
    print("TODO OK")


if __name__ == "__main__":
    main()
