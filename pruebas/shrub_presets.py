"""Los presets de la FM-1: completos, parejos de forma, todos distintos y con la Macro 1 abriendo el filtro.

  python3 -m pruebas.shrub_presets
"""
import json

from goa import shrub as S
from goa.shrub_presets import DE_TIPO, PRESETS, VOLUMEN, de_tipo

NO_ABREN = ("PHS", "PHASE", "COMB", "FLANGE", "FLG", "L+B")


def main():
    nombres = [p["nombre"] for p in PRESETS]
    assert len(set(nombres)) == len(nombres) and all(len(n) <= 40 for n in nombres) and set(VOLUMEN) == set(nombres), "nombres distintos, y cada uno con su volumen medido"
    assert set(DE_TIPO) == set(S.TIPOS) and all(len(de_tipo(t)) >= 3 for t in S.TIPOS) and sum(len(de_tipo(t)) for t in S.TIPOS) == len(PRESETS)
    vistos = {}
    for p in PRESETS:
        v, m, n = p["v"], p["mods"], p["nombre"]
        assert json.loads(json.dumps(p)) == p and set(v) <= set(S.P), (n, set(v) - set(S.P))
        q = S.pares(p)
        assert all(0 <= x <= 16383 for _, x in q) and q[0] == [89, 0] and q[-1][0] == 89, n
        assert {v["a_tabla"], v.get("b_tabla", v["a_tabla"])} <= set(S.TABLAS), f"{n}: solo tablas de fábrica, para que sirva en cualquier FM-1"
        assert all(a in S.FUENTES and b in S.DESTINOS and -1 <= c <= 1 for a, b, c, _ in m), n
        assert m[-1][:2] == ["MACRO 1", "CUTOFF"] and m[-1][2] > .05 and [x[0] for x in m].count("MACRO 1") == 1, n
        assert not v["filtro"].startswith(NO_ABREN) and not v.get("sigue"), f"{n}: el filtro tiene que poder abrirse"
        assert all(0 <= x <= 1 for k, x in v.items() if isinstance(x, float) and k not in S.ENTEROS), n
        clave = json.dumps([v, m], sort_keys=True)
        assert clave not in vistos, (n, vistos.get(clave))
        vistos[clave] = n
    print(f"ok   {len(PRESETS)} presets: " + ", ".join(f"{S.NOMBRES[t]} {len(de_tipo(t))}" for t in S.TIPOS))
    print("TODO OK")


if __name__ == "__main__":
    main()
