"""El arpegio es de tres notas: el ciclo corre contra el 4/4, también cuando muta, y «Variado» es el de antes de la 0.301.

  python3 -m pruebas.arpegio
"""
from goa import generador as g


def main():
    fallas = []

    def ok(que, bien, extra=""):
        print(("OK    " if bien else "FALLA ") + que + (f" · {extra}" if extra else ""))
        if not bien:
            fallas.append(que)
    seeds = [f"T{i:02d}" for i in range(60)]
    pats = {s: g.generar(s, "arpegio3") for s in seeds}
    cada3 = lambda p: all(p[i]["grado"] == p[i + 3]["grado"] for i in range(len(p) - 3))   # noqa: E731
    ok("ciclo de tres notas en todas las seeds", all(cada3(p) and len({x["grado"] for x in p}) == 3 for p in pats.values()))
    raices = [any(x["grado"] % 7 == 0 for x in p) for p in pats.values()]
    ok("siempre con la raíz", all(raices))
    clasicos = sum(tuple(x["grado"] for x in p[:3]) in ((0, 2, 4), (0, 4, 7)) for p in pats.values())
    ok("cerca de la mitad es el de siempre (tríada que sube)", 20 <= clasicos <= 40, f"{clasicos} de 60")
    ok("las seeds se distinguen", len({str(p) for p in pats.values()}) >= 25, f"{len({str(p) for p in pats.values()})} versiones de 60")
    malas = 0
    for s in seeds[:20]:
        for fuerza in (.2, .8):
            p = pats[s]
            for c in range(8, 72, 8):
                q = g.mutar(p, s, c, fuerza)
                malas += not cada3(q) or [x["grado"] for x in q] == [x["grado"] for x in p] or not any(x["grado"] % 7 == 0 for x in q)
                p = q
    ok("al mutar cambia de notas y sigue siendo de tres", not malas, malas or "")
    ok("«Variado» sigue teniendo ciclos de 4 y 6", any(not cada3(g.generar(s, "arpegio3", arpegio="variado")) for s in seeds))
    print("\nTodo bien" if not fallas else f"\nFallas: {len(fallas)}")
    return len(fallas)


if __name__ == "__main__":
    raise SystemExit(main())
