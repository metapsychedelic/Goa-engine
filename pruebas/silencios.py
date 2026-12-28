"""Los silencios de las secuencias (0.279.0): sin agujeros fijos en los estilos llenos, sin los
mismos huecos al pasar de un estilo a otro con la misma seed, y largas y ambient sostenidas.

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

    def notas(estilo, seed, **x):
        return estudio.capturar(fabrica, "sec0", 4, None, dict({"estilo": estilo, "seed": seed}, **x),
                                {"tonica": "F", "escala": "frigio"}, 0, pura=True)["notas"]

    def callados(ns):
        son = {k for t, _, _, d in ns for k in range(t, t + d)}
        return [p for p in range(64) if not any(p * 6 + k in son for k in range(6))]

    def fijos(mudos):
        return {r for r in range(16) if all(r + 16 * c in mudos for c in range(4))}
    todo, huecos = True, {}
    for estilo in ("rolling", "arpegio3"):
        lineas = {s: notas(estilo, s) for s in SEEDS}
        mudos = {s: callados(ns) for s, ns in lineas.items()}
        todo &= ok(not any(fijos(m) for m in mudos.values()), f"{estilo}: ninguna seed calla el mismo paso en todos los compases")
        todo &= ok(all(p >= 48 + 13 for m in mudos.values() for p in m), f"{estilo}: solo respira al final del 4.º compás")
        con = sum(bool(m) for m in mudos.values())
        todo &= ok(5 <= con <= 30, f"{estilo}: respiran algunas seeds, no todas ({con} de 40)")
        ritmos = {tuple((t, d) for t, _, _, d in ns if t < 96) for ns in lineas.values()}
        todo &= ok(len(ritmos) >= 25, f"{estilo}: la seed sigue cambiando el fraseo ({len(ritmos)} de 40)")
        todo &= ok(len({tuple(map(tuple, ns)) for ns in lineas.values()}) == 40, f"{estilo}: 40 secuencias distintas")
        huecos[estilo] = lineas
    ataques = {e: [tuple(t for t, *_ in huecos[e][s] if t < 96) for s in SEEDS] for e in huecos}
    iguales = sum(a == b and len(a) < 16 for a, b in zip(ataques["rolling"], ataques["arpegio3"]))
    todo &= ok(iguales <= 3, f"la misma seed no lleva su ritmo de rolling a arpegio 3 ({iguales} de 40)")
    quitados = [[tuple(t for t, *_ in notas(e, s, densidad=0.7) if t < 96) for s in SEEDS] for e in ("rolling", "arpegio3")]
    iguales = sum(a == b for a, b in zip(*quitados))
    todo &= ok(iguales <= 2, f"con densidad 70 % tampoco ({iguales} de 40)")
    for posicion in ("offbeat",):
        mudos = [callados(notas("rolling", s, posicion=posicion)) for s in SEEDS]
        todo &= ok(all(fijos(m) <= {0, 4, 8, 12} for m in mudos), f"rolling {posicion}: solo calla en los bombos")
    for estilo in ("largas", "ambient"):
        mudo = sum(len(callados(notas(estilo, s))) for s in SEEDS) / (40 * 64)
        todo &= ok(mudo < 0.02, f"{estilo}: las notas llegan hasta la siguiente (callado {mudo:.0%})")
        corto = sum(len(callados(notas(estilo, s, gate=0.2))) for s in SEEDS) / (40 * 64)
        todo &= ok(corto > 0.3, f"{estilo}: bajar el gate las acorta (callado {corto:.0%})")
    print("Todo bien" if todo else "HAY FALLAS")
    return todo


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
