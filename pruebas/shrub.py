"""Parches de la FM-1 (Shrub) desde cero: que salgan completos, repetibles y dentro de rango, y que la prueba no deje notas pegadas.

  python3 -m pruebas.shrub
"""
import base64
import contextlib
import io
import json
import math
import struct
import tempfile
from pathlib import Path

from goa import shrub as S, shrub_banco, shrub_prueba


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


def banco(carpeta):
    """Un banco inventado: dos tablas en USER 1, nada en USER 2 y una en USER 3, con un parche de lead que usa la segunda."""
    def user(tablas):
        cab, datos = b"", b""
        for n, c in tablas:
            cab += struct.pack("<6sHI", n.encode(), c, len(datos))
            datos += b"".join(bytes(round(100 * math.sin(math.tau * (f + 1) * i / 256)) & 255 for i in range(256)) + bytes(288) for f in range(c))
        return base64.b64encode((b"SHWT" + struct.pack("<HBB8sII8x", 1, len(tablas), 0, b"USER", len(datos), 0) + cab).ljust(512, b"\0") + datos).decode()
    parche = bytes([0, 1, 9, 255, 6, 61]) + b"DOS  "
    slot = bytes([3, 1]) + b"MI LEAD".ljust(16, b"\0") + struct.pack("<H", len(parche)) + parche
    ruta = carpeta / "mio.shrubbank"
    ruta.write_text(json.dumps({"format": "shrub-bank", "version": 1, "slots": [base64.b64encode(slot).decode(), None], "banks": [user([("UNO", 1), ("DOS", 6)]), None, user([("ACID", 9)])]}))
    return ruta


def propias():
    d = Path(tempfile.mkdtemp())
    ruta, guardado = banco(d), d / "t.json"
    ts = shrub_banco.elegir(str(ruta), guardado)
    assert [(t["n"], t["c"]) for t in ts] == [("UNO", 1), ("DOS", 6), ("ACID (2)", 9)] and ts[1]["p"] == ["lead", "psico"] and -20 < ts[0]["db"] < -10, ts
    assert shrub_banco.elegir("", guardado) == ts == shrub_banco.de_codigo(shrub_banco.codigo(ts)), "se recuerda, y el código dice lo mismo que el archivo"
    for malo in ("xx", str(d / "no.shrubbank"), "eJw"):
        try:
            shrub_banco.elegir(malo, guardado)
            raise AssertionError("debió avisar")
        except ValueError:
            pass
    assert shrub_banco.elegir("", guardado) == ts, "un código malo no borra lo que había"
    assert S.tablas(ts)[64:] == ["SHRUBBY", "UNO", "DOS", "ACID (2)", "ADDITIVE"] and S.tablas() == S.TABLAS
    lugar = lambda p: round(dict(map(tuple, S.pares(p, ts)))[0] / 16383 * 68)      # noqa: E731
    assert lugar({"v": {"a_tabla": "OOH YAH OO"}, "mods": []}) == 29 and lugar({"v": {"a_tabla": "DOS"}, "mods": []}) == 66, "el número de cada tabla cuenta las propias"
    for t in S.TIPOS:
        usa = 0
        for i in range(200):
            a, b = S.generar(t, i), S.generar(t, i, 50, ts)
            assert b == S.generar(t, i, 50, ts) and {k for k in a["v"] if a["v"][k] != b["v"][k]} <= {"a_tabla", "b_tabla", "vol"} and a["mods"] == b["mods"]
            assert all(0 <= x <= 16383 for _, x in S.pares(b, ts))
            usa += b["v"]["a_tabla"] in ("UNO", "DOS", "ACID (2)")
        assert 80 < usa < 160, (t, usa)
    assert shrub_banco.elegir("no", guardado) == [] == shrub_banco.elegir("", guardado)
    print("ok   tablas propias: se leen del banco, corren la lista y entran en los parches sin tocar lo demás")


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
                m1 = p["mods"][-1]
                assert m1[:2] == ["MACRO 1", "CUTOFF"] and m1[2] >= .08 and m1[3] == 0 and q and dict(map(tuple, q))[272] == 0, "la Macro 1 abre el filtro y parte en cero"
                assert t not in ("lead", "psico") or not p["v"].get("sigue"), "siguiendo la nota, el filtro de los leads queda siempre abierto"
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
    sale, teclas = Sale(), iter(["", "", "", "", "3", "g", "+", "7", "r", "x", "f", "p", "", "1", "f", "a", "q"])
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
    macro = [m.value for m in sale.m if m.type == "control_change" and m.control == 16]
    assert max(macro) == 127 and macro[-1] == 0, "la macro abre y vuelve a cero"
    print("ok   la prueba en la máquina: canal, preset base, guardar, y ninguna nota pegada")
    propias()
    print("TODO OK")


if __name__ == "__main__":
    main()
