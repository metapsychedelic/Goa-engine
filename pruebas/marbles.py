"""Estilo Marbles (0.118.0): la sección X de Marbles (Mutable Instruments, MIT).

  python3 -m pruebas.marbles
"""

import math
import random
import statistics

from goa import generador as g
from goa.config import normalizar
from goa.secuencia import Secuencia


def op(**k):
    return dict(g.MARBLES_DEFECTO, **k)


def mapa():
    """En los puntos de la tabla de Marbles, α y β salen igual que en lookup_tables.py."""
    nus = [2 ** e for e in (9, 5, 3, 2.5, 2, 1.5, 1, 0.5, -1)]
    mus = [0.05, 0.125, 0.25, 0.375, 0.5]
    for i, mu in enumerate(mus):
        for j, nu in enumerate(nus):
            error = math.exp(-(math.log2(nu) - 1) ** 2 / 20.0)
            cm = 0.5 * (2 * mu) ** (1 / (1 + 3.0 * error))
            a, b, vuelta = g.marbles_parametros(j / 8, i / 8)
            assert not vuelta and abs(a - cm * nu) < 1e-9 and abs(b - (1 - cm) * nu) < 1e-9
    a, b, vuelta = g.marbles_parametros(0.5, 0.8)
    a2, b2, _ = g.marbles_parametros(0.5, 0.2)
    assert vuelta and abs(a - a2) < 1e-9 and abs(b - b2) < 1e-9
    print("OK    α y β iguales a los de Marbles en los 45 puntos de su tabla; el sesgo alto es el espejo")


def perillas():
    rng = random.Random(1)
    fija = {g.marbles_grado(rng, op(dispersion=0.0)) for _ in range(200)}
    assert fija == {(0, 0)}, fija
    dos = {g.marbles_grado(rng, op(dispersion=1.0, pasos=0.5)) for _ in range(400)}
    assert len(dos) == 2, dos
    alto = [x[0] + 7 * x[1] for x in (g.marbles_grado(rng, op(sesgo=0.85)) for _ in range(400))]
    bajo = [x[0] + 7 * x[1] for x in (g.marbles_grado(rng, op(sesgo=0.15)) for _ in range(400))]
    assert statistics.mean(alto) > statistics.mean(bajo) + 2.5, (statistics.mean(alto), statistics.mean(bajo))
    print("OK    dispersión 0 = una nota; al máximo = dos notas; el sesgo sube o baja la nube")
    assert g.marbles_grados(1.0) == [0]
    assert g.marbles_grados(0.5) == list(range(7)) and g.marbles_grados(0.2) == list(range(7))
    medio = g.marbles_grados(0.85)
    assert 0 in medio and 4 in medio and 5 not in medio and len(medio) < 7
    for pasos in (0.6, 0.75, 0.9, 1.0):
        usados = {x[0] for x in (g.marbles_grado(rng, op(pasos=pasos, dispersion=0.7)) for _ in range(300))}
        assert usados <= set(g.marbles_grados(pasos))
    lisa = g.generar("m", "marbles", 16, marbles=op(pasos=0.1))
    firme = g.generar("m", "marbles", 16, marbles=op(pasos=0.8))
    assert lisa[0]["pref_slide"] > 2 and firme[0]["pref_slide"] == 1.0
    print(f"OK    pasos: de todas las notas con deslices a solo la tónica (en 85 %: {medio})")
    suenan = sum(p["suena"] for k in range(100) for p in g.generar(f"n{k}", "marbles", 16, marbles=op(notas=0.3)))
    assert 0.25 < suenan / 1600 < 0.4, suenan / 1600
    print(f"OK    notas: {suenan / 16:.0f} % de las semicorcheas con «notas» en 30 %")


def secuencia():
    assert g.generar("x", "marbles", 16, marbles=op()) == g.generar("x", "marbles", 16, marbles=op())
    a = Secuencia({"salida": "FM-1", "estilo": "marbles", "seed": "x"})
    b = Secuencia({"salida": "FM-1", "estilo": "marbles", "seed": "x", "marbles_sesgo": 0.8})
    assert a.firma() != b.firma() and a.patron != b.patron
    m = Secuencia({"salida": "FM-1", "estilo": "marbles", "seed": "x", "mutacion": 1.0, "mutar_cada": 1,
                   "marbles_pasos": 0.95})
    for c in range(1, 6):
        m.evolucionar(c)
    assert {p["grado"] for p in m.patron if p["suena"]} <= set(g.marbles_grados(0.95))
    print("OK    la secuencia lo usa; la mutación saca notas de la misma nube y respeta los pasos")
    from pruebas.huella_sonora import correr, ejemplo
    c = ejemplo()
    c["secuencia"][0].update(estilo="marbles", dejavu=True, dejavu_valor=0.3)
    ev = correr(normalizar(c), 16)
    assert any(e[2] == "note_on" for e in ev)
    print(f"OK    el motor lo toca con Déjà vu ({len(ev)} mensajes)")


def main():
    mapa()
    perillas()
    secuencia()
    print("\nTodo bien")


if __name__ == "__main__":
    main()
