"""Canon (0.122.0): una secuencia lee la melodía de otra (idea de Fugue Machine).

  python3 -m pruebas.canon
"""

import copy

from goa import generador as g
from goa.config import normalizar


def unidad():
    assert [g.paso_canon(k, 2, "igual") for k in range(5)] == [None, None, 0, 1, 2]
    assert [g.paso_canon(k, 0, "media") for k in range(6)] == [0, None, 1, None, 2, None]
    assert [g.paso_canon(k, 0, "doble") for k in range(4)] == [0, 2, 4, 6]
    p = {"suena": True, "grado": 2, "octava": 0}
    assert g.nota_canon(p, 4)["grado"] == 6 and g.nota_canon(p, 7) == dict(p, octava=1)
    inv = g.nota_canon(p, 0, True)
    assert inv["grado"] + 7 * inv["octava"] == -2
    print("OK    retraso, velocidad, transporte e inversión")


def motor():
    from pruebas.huella_sonora import correr, ejemplo
    base = ejemplo()
    a = base["secuencia"][0]
    a.update(activa=True, estilo="rolling", seed="canon", posicion="todos", mutacion=0, pedal=0.3, densidad=1.0)
    while len(base["secuencia"]) < 2:
        base["secuencia"].append(copy.deepcopy(a))
    for s in base["secuencia"][2:]:
        s["activa"] = False

    def con(**k):
        c = copy.deepcopy(base)
        b = copy.deepcopy(a)
        b.update(nombre="B", canal=a["canal"] % 16 + 1, estilo="galope", seed="otra", canon=True, canon_de=0, **k)
        c["secuencia"][1] = b
        return normalizar(c)

    def notas(ev, cfg, cual):
        s = cfg["secuencia"][cual]
        return [(t, n) for t, sal, tipo, ch, n, v in ev if (sal, ch) == (s["salida"], s["canal"] - 1) and tipo == "note_on" and v > 0]

    c0 = con(canon_retraso=0)
    ev = correr(c0, 8)
    na, nb = notas(ev, c0, 0), notas(ev, c0, 1)
    assert na and na == nb, (na[:5], nb[:5])
    nb0 = nb
    print(f"OK    sin retraso, la B toca las mismas notas que la A ({len(nb)}), aunque su estilo es otro")
    c4 = con(canon_retraso=4)
    ev = correr(c4, 8)
    na, nb = notas(ev, c4, 0), notas(ev, c4, 1)
    corridas = {(t + 24, n) for t, n in na}
    assert sum(x in corridas for x in nb) >= 0.9 * len(nb)
    print("OK    con 4 pasos de retraso, la misma melodía una negra después")
    c7 = con(canon_retraso=0, canon_transporte=7)
    ev = correr(c7, 8)
    assert [(t, n + 12) for t, n in notas(ev, c7, 0)] == notas(ev, c7, 1)
    print("OK    +7 grados = una octava arriba")
    cm = con(canon_retraso=0, canon_velocidad="media")
    ev = correr(cm, 8)
    assert 0.4 < len(notas(ev, cm, 1)) / len(notas(ev, cm, 0)) < 0.6
    print("OK    a media velocidad, la mitad de notas")
    mudo = con(canon_retraso=0)
    mudo["secuencia"][0]["activa"] = False
    ev = correr(mudo, 8)
    assert not notas(ev, mudo, 0) and notas(ev, mudo, 1) == nb0
    print("OK    con la A muda, la B la sigue leyendo (la A como partitura)")


def main():
    unidad()
    motor()
    print("\nTodo bien")


if __name__ == "__main__":
    main()
