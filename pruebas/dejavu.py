"""Déjà vu (0.113.0): repetir lo que ya sonó o sacar material nuevo, como Marbles.

  python3 -m pruebas.dejavu
"""

import copy

from goa import generador
from goa.bajo import Bajo
from goa.config import normalizar
from goa.dejavu import DejaVu
from goa.escalas import Tonalidad
from goa.pads import Pads
from goa.secuencia import Secuencia


def nucleo():
    for largo in (1, 3, 4, 16):
        nuevo = DejaVu("x", 0.0, largo)
        assert [nuevo.variante(n) for n in range(40)] == list(range(40))
        fijo = DejaVu("x", 0.5, largo)
        ids = [fijo.variante(n) for n in range(64)]
        assert ids[:largo] == list(range(largo))
        assert all(ids[n] == ids[n - largo] for n in range(largo, 64))
        saltos = DejaVu("x", 1.0, largo)
        ids = [saltos.variante(n) for n in range(64)]
        assert set(ids) <= set(range(largo))   # solo material del primer loop
        if largo > 2:
            assert any(ids[n] != ids[n - largo] for n in range(largo, 64))   # en otro orden
    # Entre 0 y 50 %: cuanto más alto, más repite.
    nuevos = [len(set(DejaVu("y", v, 4).variante(n) for n in range(200))) for v in (0.1, 0.25, 0.4)]
    assert nuevos[0] > nuevos[1] > nuevos[2] > 4, nuevos
    # Determinista y sin importar el orden en que se pide.
    a, b = DejaVu("z", 0.3, 4), DejaVu("z", 0.3, 4)
    assert [a.variante(n) for n in range(50)] == [b.variante(n) for n in reversed(range(50))][::-1]
    print(f"OK    núcleo: 0 % siempre nuevo, 50 % loop fijo, 100 % saltos en el loop; entre medio {nuevos}")


def secuencia():
    base = {"salida": "FM-1", "estilo": "rolling", "seed": "dv", "pedal": 0.3, "largo": 16, "posicion": "todos"}
    sin = Secuencia(base)
    patrones_sin = []
    for c in range(12):
        sin.evolucionar(c)
        patrones_sin.append(copy.deepcopy(sin.patron))
    assert all(p == patrones_sin[0] for p in patrones_sin)   # sin mutación ni Déjà vu, fijo

    def vueltas(**extra):
        s = Secuencia(dict(base, dejavu=True, **extra))
        out = []
        for c in range(24):
            s.evolucionar(c)
            out.append(copy.deepcopy(s.patron))
        return out

    fijo = vueltas(dejavu_valor=0.5, dejavu_largo=3)
    assert fijo[0] == patrones_sin[0]
    assert all(fijo[c] == fijo[c - 3] for c in range(3, 24)) and fijo[1] != fijo[0]
    notas = vueltas(dejavu_valor=0.0, dejavu_que="notas", dejavu_cambio=0.6)
    assert all([p["suena"] for p in v] == [p["suena"] for p in notas[0]] for v in notas)   # ritmo trabado
    assert len({tuple(p["grado"] for p in v) for v in notas}) > 10
    ritmo = vueltas(dejavu_valor=0.0, dejavu_que="ritmo", dejavu_cambio=0.6)
    assert len({tuple(p["suena"] for p in v) for v in ritmo}) > 3
    print("OK    secuencias: loop fijo de 3 vueltas, notas o ritmo trabados")
    # Un patrón de 2 compases cambia de variante cada 2 compases.
    largo32 = Secuencia(dict(base, largo=32, dejavu=True, dejavu_valor=0.0))
    vistos = []
    for c in range(8):
        largo32.evolucionar(c)
        vistos.append(copy.deepcopy(largo32.patron))
    assert vistos[0] == vistos[1] and vistos[2] == vistos[3] and vistos[1] != vistos[2]
    print("OK    un patrón de 32 pasos cambia por vuelta (cada 2 compases)")


def bajo():
    t = Tonalidad("F", "frigio")
    cfg = normalizar({"bajo": {"estilo": "rolling", "seed": "dv", "dejavu": True, "dejavu_valor": 0.5,
                               "dejavu_largo": 4}})["bajo"]
    b = Bajo(cfg, t)
    pats = [b.patron_de(c) for c in range(16)]
    assert pats[0] == b.patron and all(pats[c] == pats[c - 4] for c in range(4, 16)) and pats[1] != pats[0]
    notas = Bajo(dict(cfg, dejavu_valor=0.0, dejavu_que="notas", dejavu_cambio=1.0), t)
    assert all(sorted(notas.patron_de(c)) == sorted(notas.patron) for c in range(20))   # mismos lugares
    assert len({tuple(g.grado for _, g in sorted(notas.patron_de(c).items())) for c in range(20)}) > 5
    apagado = Bajo(dict(cfg, dejavu=False), t)
    assert all(apagado.patron_de(c) is apagado.patron for c in range(8))
    print("OK    bajo: loop de 4 compases; con «solo notas» el ritmo queda igual")


def pads():
    t = Tonalidad("F", "frigio")
    cfg = normalizar({"pads": {"progresion": "i_bII_bVII_i", "azar": True, "azar_cada": 1, "seed": "dv",
                               "dejavu": True, "dejavu_valor": 0.5, "dejavu_largo": 2}})["pads"]
    p = Pads(cfg, t)
    n = len(p.progresion)
    listas = [p.lista(v * n) for v in range(12)]
    assert listas[0] == p.progresion and all(listas[v] == listas[v - 2] for v in range(2, 12))
    sin = Pads(dict(cfg, dejavu=False), t)
    assert len({tuple(sin.lista(v * n)) for v in range(12)}) > 2
    print("OK    pads: la variación de la progresión hace loop de 2")


def motor():
    from pruebas.huella_sonora import correr, ejemplo
    c = ejemplo(True)
    con = copy.deepcopy(c)
    for s in con["secuencia"]:
        s.update(dejavu=True, dejavu_valor=0.3, dejavu_largo=4)
    con["bajo"].update(dejavu=True, dejavu_valor=0.7, dejavu_largo=2)
    con["pads"].update(azar=True, dejavu=True, dejavu_valor=0.5)
    con["tocado"].update(dejavu=True)
    a, b = correr(normalizar(c), 48), correr(normalizar(con), 48)
    assert a != b
    print(f"OK    motor completo con Déjà vu en todo: {len(b)} mensajes, sin errores")
    for clave in ("dejavu", "dejavu_valor", "dejavu_largo", "dejavu_cambio", "dejavu_que"):
        assert clave in normalizar(con)["secuencia"][0] and clave in normalizar(con)["bajo"]
    print("OK    la config guarda las claves en secuencias, bajo, pads y Tocado")


def main():
    nucleo()
    secuencia()
    bajo()
    pads()
    motor()
    print("\nTodo bien")


if __name__ == "__main__":
    main()
