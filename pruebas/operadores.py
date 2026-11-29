"""Variación del motivo al final de la frase (0.116.0): corrido, abierto y octavas.

  python3 -m pruebas.operadores
"""

from collections import Counter

from goa import generador
from goa.azar import azar
from goa.config import normalizar


def unidad():
    p = {"suena": True, "grado": 4, "octava": 0}
    assert generador.operar("abierto", p, 3, 0.0)["grado"] == 6
    assert generador.operar("abierto", dict(p, grado=-1), 3, 0.0)["grado"] == -1
    assert generador.operar("abierto", dict(p, grado=0), 3, 0.0)["grado"] == 0
    grados = list(range(-1, 8))
    abiertos = [generador.operar("abierto", dict(p, grado=g), 0, 0)["grado"] for g in grados]
    assert abiertos == sorted(abiertos) and len(set(abiertos)) == len(abiertos)   # mismo contorno
    assert generador.operar("octavas", p, 3, 0.2)["octava"] == 1
    assert generador.operar("octavas", p, 4, 0.2)["octava"] == 0   # solo semicorcheas débiles
    assert generador.operar("corrido", p, 3, 0.0) is p
    print("OK    abierto conserva el contorno; octavas solo en débiles")


def motor():
    from pruebas.huella_sonora import correr, ejemplo

    def cfg(**extra):
        c = ejemplo()
        for i, s in enumerate(c["secuencia"]):
            s["activa"] = i == 0
        c["secuencia"][0].update(dict(dict(estilo="rolling", seed="op", posicion="todos", mutacion=0, pedal=0.3), **extra))
        return normalizar(c)

    base = cfg()
    salida, canal = base["secuencia"][0]["salida"], base["secuencia"][0]["canal"] - 1
    notas = lambda ev: [(t, n) for t, sal, tipo, ch, n, v in ev if (sal, ch) == (salida, canal) and tipo == "note_on" and v > 0]  # noqa: E731
    a = notas(correr(base, 16))
    b = notas(correr(cfg(operadores=1.0, operador_frase=2), 16))
    compas = lambda t: t // 96  # noqa: E731
    pares_a = [x for x in a if compas(x[0]) % 2 == 0]
    pares_b = [x for x in b if compas(x[0]) % 2 == 0]
    assert pares_a == pares_b
    impares = [c for c in range(1, 16, 2) if [x for x in a if compas(x[0]) == c] != [x for x in b if compas(x[0]) == c]]
    assert len(impares) >= 6, impares
    print(f"OK    solo cambia el último compás de cada frase ({len(impares)} de 8)")
    ops = Counter(generador.OPERADORES[int(azar(f"op:op-cual:{f}") * 3)] for f in range(60))
    assert all(ops[o] > 8 for o in generador.OPERADORES), ops
    print(f"OK    las frases reparten los tres operadores {dict(ops)}")
    assert notas(correr(cfg(operadores=0.0), 16)) == a
    print("OK    en cero, nada cambia")


def main():
    unidad()
    motor()
    print("\nTodo bien")


if __name__ == "__main__":
    main()
