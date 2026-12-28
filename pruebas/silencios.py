"""La monotonía de las secuencias (0.279.0): sin agujeros ni notas largas fijas en los estilos llenos,
una frase de 8 compases donde pasa algo distinto cada vez, sin los mismos huecos al pasar de un estilo
a otro con la misma seed, y largas y ambient sostenidas.

  python3 -m pruebas.silencios
"""

import sys
import tomllib
from pathlib import Path

from goa import estudio
from goa.config import normalizar

SEEDS = [f"{k * 2654435761 % 65536:04X}-{k * 40503 % 65536:04X}" for k in range(1, 41)]


def ok(cond, texto):
    print(("  ok   " if cond else "  FALLA ") + texto)
    return bool(cond)


def main():
    raiz = Path(__file__).resolve().parent.parent
    fabrica = estudio.de_fabrica(normalizar(tomllib.loads((raiz / "config.ejemplo.toml").read_text("utf-8"))), "sec0")

    def notas(estilo, seed, compases=8, **x):
        return estudio.capturar(fabrica, "sec0", compases, None, dict({"estilo": estilo, "seed": seed, "gestos": 0.5}, **x),
                                {"tonica": "F", "escala": "frigio"}, 0, pura=True)["notas"]

    def callados(ns):
        son = {k for t, _, _, d in ns for k in range(t, t + d)}
        return [p for p in range(128) if not any(p * 6 + k in son for k in range(6))]

    def fijos(mudos):
        return {r for r in range(16) if all(r + 16 * c in mudos for c in range(8))}
    todo, huecos = True, {}
    for estilo in ("rolling", "arpegio3"):
        lineas = {s: notas(estilo, s) for s in SEEDS}
        mudos = {s: callados(ns) for s, ns in lineas.items()}
        todo &= ok(not any(fijos(m) for m in mudos.values()), f"{estilo}: ninguna seed calla el mismo paso en todos los compases")
        con = sum(bool(m) for m in mudos.values())
        todo &= ok(all(p % 64 >= 60 for m in mudos.values() for p in m) and con < 40, f"{estilo}: solo respira al cerrar los compases 4 u 8 ({con} de 40 seeds)")
        todo &= ok(all(d <= 6 for ns in lineas.values() for *_, d in ns), f"{estilo}: ninguna nota larga tapa un hueco")
        compas = {s: [tuple((t % 96, n, v, d) for t, n, v, d in ns if t // 96 == c) for c in range(8)] for s, ns in lineas.items()}
        distintos = sorted(len(set(c)) for c in compas.values())
        todo &= ok(distintos[0] >= 3 and sum(distintos) / 40 >= 4.5, f"{estilo}: compases distintos en cada frase de 8: de {distintos[0]} a {distintos[-1]}, media {sum(distintos) / 40:.1f}")
        igual = sum(len(set(c[0]) & set(x)) / len(c[0]) for c in compas.values() for x in c[1:]) / (40 * 7)
        todo &= ok(0.55 <= igual <= 0.95, f"{estilo}: y el motivo se reconoce ({igual:.0%} de las notas igual que en el 1.º)")
        todo &= ok(len({tuple(map(tuple, ns)) for ns in lineas.values()}) == 40, f"{estilo}: 40 secuencias distintas")
        huecos[estilo] = lineas
    una = [len({tuple((t % 96, n, v) for t, n, v, _ in notas("rolling", s, gestos=0.0) if t // 96 == c) for c in range(8)}) for s in SEEDS]
    todo &= ok(set(una) == {1}, "con «gestos» en 0 el compás se repite tal cual")
    mas = [sum(len({tuple((t % 96, n, v, d) for t, n, v, d in notas("rolling", s, gestos=g) if t // 96 == c) for c in range(8)}) for s in SEEDS) / 40 for g in (0.2, 0.5, 1.0)]
    todo &= ok(mas[0] < mas[1] < mas[2], f"y subirlo suma cambios ({', '.join(f'{x:.1f}' for x in mas)} compases distintos de 8)")
    quitados = [[tuple(t for t, *_ in notas(e, s, densidad=0.7) if t < 96) for s in SEEDS] for e in ("rolling", "arpegio3")]
    iguales = sum(a == b for a, b in zip(*quitados))
    todo &= ok(iguales <= 2, f"con densidad 70 % tampoco ({iguales} de 40)")
    for posicion in ("offbeat",):
        mudos = [callados(notas("rolling", s, posicion=posicion)) for s in SEEDS]
        todo &= ok(all(fijos(m) <= {0, 4, 8, 12} for m in mudos), f"rolling {posicion}: solo calla en los bombos")
    for estilo in ("largas", "ambient"):
        mudo = sum(len(callados(notas(estilo, s))) for s in SEEDS) / (40 * 128)
        todo &= ok(mudo < 0.02, f"{estilo}: las notas llegan hasta la siguiente (callado {mudo:.0%})")
        corto = sum(len(callados(notas(estilo, s, gate=0.2))) for s in SEEDS) / (40 * 128)
        todo &= ok(corto > 0.3, f"{estilo}: bajar el gate las acorta (callado {corto:.0%})")
    print("Todo bien" if todo else "HAY FALLAS")
    return todo


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
