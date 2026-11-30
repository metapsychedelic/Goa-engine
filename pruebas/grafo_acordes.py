"""Grafo de acordes en los pads «al azar» (0.119.0, idea de Subsequence).

  python3 -m pruebas.grafo_acordes
"""

from collections import Counter

from goa import pads
from goa.config import normalizar
from goa.escalas import Tonalidad


def pads_de(**k):
    cfg = normalizar({"pads": dict({"progresion": "i_bII_bVII_i", "azar": True, "azar_cada": 1, "seed": "g",
                                    "azar_modo": "caminar"}, **k)})["pads"]
    return pads.Pads(cfg, Tonalidad("F", "frigio"))


def main():
    g = pads.GRAFO_ACORDES
    assert g[0] and sum(g[6].values()) and g[6].get(0, 0) >= 3
    print(f"OK    grafo de {sum(len(v) for v in g.values())} transiciones (del ♭VII a la i: {g[6].get(0)})")
    p = pads_de()
    n = len(p.progresion)
    iv = p.tonalidad.intervalos
    vistas = [p.lista(v * n) for v in range(1, 200)]
    for l in vistas:
        assert len(l) == n and l[0] == 0 and l[3] == 0                      # las i quedan
        assert all(a != b for a, b in zip(l, l[1:]))                         # sin repetir el de al lado
        assert all(x == 0 or pads.consonante(iv, x) for x in l)              # sin disminuidos
    assert len({tuple(l) for l in vistas}) > 4
    print(f"OK    caminos válidos: la i en su lugar, sin repetir ni disminuidos ({len({tuple(l) for l in vistas})} distintos)")

    def antes_de_i(atraccion):
        q = pads_de(atraccion=atraccion, progresion="i_iv_bVI_bIII")
        m = len(q.progresion)
        finales = Counter(q.lista(v * m)[-1] for v in range(1, 400))
        a_la_i = {x: g.get(x, {}).get(0, 0) for x in finales}
        return sum(finales[x] * a_la_i[x] for x in finales) / sum(finales.values())

    libre, fuerte = antes_de_i(0.0), antes_de_i(1.0)
    assert fuerte > libre * 1.2, (libre, fuerte)
    print(f"OK    con atracción, el último acorde vuelve mejor a la i ({libre:.2f} → {fuerte:.2f})")
    cambiar = pads_de(azar_modo="cambiar")
    assert cambiar.lista(n) == pads.Pads(normalizar({"pads": {"progresion": "i_bII_bVII_i", "azar": True,
                                                              "azar_cada": 1, "seed": "g"}})["pads"],
                                         Tonalidad("F", "frigio")).lista(n)
    print("OK    en «cambiar», como antes")
    print("\nTodo bien")


if __name__ == "__main__":
    main()
