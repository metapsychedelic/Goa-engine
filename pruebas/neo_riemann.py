"""Neo-Riemann (0.121.0): P, L, R en la Obertura y «una nota por vez» en los pads.

  python3 -m pruebas.neo_riemann
"""

import random

from goa import obertura as ob
from goa import pads
from goa.config import normalizar
from goa.escalas import Tonalidad


def transformaciones():
    do, dom = (0, True), (0, False)
    assert ob._plr(do, "P") == dom and ob._plr(dom, "P") == do
    assert ob._plr(do, "R") == (9, False) and ob._plr((9, False), "R") == do          # C ↔ Am
    assert ob._plr(do, "L") == (4, False) and ob._plr((4, False), "L") == do          # C ↔ Em
    for a in [(r, q) for r in range(12) for q in (True, False)]:
        for t in "PLR":
            assert ob._plr(ob._plr(a, t), t) == a                                     # cada una es su inversa
            notas = lambda x: {x[0], (x[0] + (4 if x[1] else 3)) % 12, (x[0] + 7) % 12}  # noqa: E731
            assert len(notas(a) & notas(ob._plr(a, t))) == 2                          # comparten dos notas
    print("OK    P, L y R: cada una se deshace a sí misma y conserva dos notas")


def camino():
    vuelta = {ob._plr((0, False), t) for t in "PLR"}
    cromaticos = {}
    for audacia in (0.1, 0.9):
        fuera = 0
        for k in range(300):
            c = ob.plr_camino(random.Random(k), audacia)
            assert c[0] == "i" and len(c) == 4 and len(set(c)) == 4
            for n in c[1:]:
                raiz, mayor = int(n.split(":")[1]), n.endswith("M")
                diatonico = (raiz, mayor) in {(3, True), (8, True), (5, False), (7, False), (10, True), (0, False)}
                fuera += not diatonico
        cromaticos[audacia] = fuera / 900
    cierra = sum(tuple(int(x) if x.isdigit() else x == "M" for x in ob.plr_camino(random.Random(k), 0.5)[-1].split(":")[1:])
                 in vuelta for k in range(300)) / 300
    assert cromaticos[0.9] > cromaticos[0.1] + 0.15, cromaticos
    assert cierra > 0.85, cierra
    print(f"OK    camino desde la i: acordes fuera de la escala {cromaticos[0.1]:.0%} (suave) → {cromaticos[0.9]:.0%} (audaz); "
          f"cierra a un paso de la i el {cierra:.0%}")


def obertura():
    from pruebas.huella_sonora import correr, ejemplo
    base = ejemplo()
    base["obertura"].update(activo=True, modo="cine", caracter="neon", secciones=True, repetir=True)
    for s in base["secuencia"]:
        s["activa"] = False
    con = normalizar(dict(base, obertura=dict(base["obertura"], neo_riemann=0.8)))
    o = ob.Obertura(con["obertura"], Tonalidad("F", "frigio"))
    b = o.plan("B")
    assert b[0] == "i" and all(n.startswith("plr:") for n in b[2:]) and o.plan("A") == ob.Obertura(
        normalizar(base)["obertura"], Tonalidad("F", "frigio")).plan("A")
    assert ob.Obertura(normalizar(base)["obertura"], Tonalidad("F", "frigio")).plan("B") != b
    for n in b[2:]:
        assert ob._color_cine(n)[1] in (3, 4) and ob._escala_plr(n)
    # El lead sobre un acorde neo-riemanniano queda en su pentatónica.
    o._plr_notas = ob._escala_plr("plr:4:M")   # III mayor (en F: A mayor)
    o.pendientes = []
    o._t0 = 0
    o._mudas = set()
    o._transp = 0
    antes = len(o.pendientes)
    o._nota("cuernos", 0, 10, o.tonica_grave() + 24 + 3, 0.7)   # ♭3 (A♭) choca con la 3.ª mayor (A)
    notas = [p for p in o.pendientes[antes:] if p[1] == "note_on"]
    assert notas and (notas[0][3] - o.tonica_grave()) % 12 in o._plr_notas
    print(f"OK    Obertura: la sección B es {' – '.join(b[::2])}; el lead se ajusta al acorde")
    a = correr(normalizar(base), 96)
    c = correr(con, 96)
    assert a != c and len(c) > 100
    print(f"OK    la Obertura toca 96 compases con desarrollo neo-riemanniano ({len(c)} mensajes)")


def pads_una_nota():
    cfg = normalizar({"pads": {"progresion": "i_iv_bVI_bIII", "azar": True, "azar_cada": 1, "seed": "n",
                               "azar_modo": "una_nota"}})["pads"]
    for escala in ("menor", "dorico", "frigio"):
        p = pads.Pads(cfg, Tonalidad("F", escala))
        iv = p.tonalidad.intervalos
        n = len(p.progresion)
        cambios = comunes = 0
        for v in range(1, 120):
            lista = p.lista(v * n)
            for a, b in zip(lista, lista[1:]):
                cambios += 1
                comunes += len(set(pads._triada(iv, a)) & set(pads._triada(iv, b))) == 2
        assert comunes / cambios > 0.8, (escala, comunes / cambios)
    print("OK    pads «una nota por vez»: más del 80 % de los cambios comparten dos notas (menor, dórico, frigio)")


def main():
    transformaciones()
    camino()
    obertura()
    pads_una_nota()
    print("\nTodo bien")


if __name__ == "__main__":
    main()
