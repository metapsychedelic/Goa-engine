"""Los parches de la MicroFreak inspirados en sintes clásicos: que lleguen enteros, que suenen y que no toquen lo de antes.

  python3 -m pruebas.freak_clasicos
"""
import re
import sys

from goa import microfreak as F
from goa.freak_clasicos import CLASICOS


def main():
    fallas = []

    def ok(bien, texto):
        print(("ok    " if bien else "FALLA ") + texto)
        if not bien:
            fallas.append(texto)

    suyos = F.FABRICA[-len(CLASICOS):]
    ok([x["nombre"] for x in suyos] == [c[0] for c in CLASICOS], f"los {len(CLASICOS)} van al final de los de fábrica")
    nombres = [x["nombre"] for x in F.FABRICA]
    ok(len(set(nombres)) == len(nombres) and all(len(n) <= 40 for n in nombres), "nombres distintos y que caben")
    conocidas = set(F.PARAMS) | set(F.OPCIONES)
    ok(all(set(c[3]) <= conocidas and set(c[4]) <= set(F.MATRIZ) and c[2] in F.DE_SINTESIS and c[1] in F.TIPOS for c in CLASICOS),
       "todos los controles, rutas, osciladores y tipos existen")
    for c, x in zip(CLASICOS, suyos):
        p = F.validar(x)
        if any(abs(p["v"][k] - v) > 0.01 for k, v in c[3].items()) or any(abs(p["m"][k] - v) > 0.01 for k, v in c[4].items()):
            ok(False, f"{c[0]}: validar le cambia un valor")
        antes = (dict(p["v"]), dict(p["m"]))
        q = F.cuidar(F.validar(x))                       # las reglas que cuidan que se oiga y que no se desafine
        if (q["v"], q["m"]) != antes:
            dif = {k: (antes[0][k], q["v"][k]) for k in q["v"] if q["v"][k] != antes[0][k]}
            ok(False, f"{c[0]}: no cumple las reglas del módulo {dif} {antes[1]} {q['m']}")
        if p["mueve"]:
            ok(False, f"{c[0]}: lleva movimiento y no sonaría igual guardado en la máquina")
        datos = F.pares(p)
        numeros = [n for n, _v in datos]
        if len(numeros) != len(set(numeros)) or any(not -32768 <= v <= 32767 for _n, v in datos):
            ok(False, f"{c[0]}: lo que se manda está mal")
        for n, v in datos:
            texto = bytes(F.sysex(n, v)[8:]).decode("ascii")
            if texto != f"synth param {n} {v & 0xFFFF}":
                ok(False, f"{c[0]}: mensaje mal escrito: {texto}")
    ok(not fallas, "cada uno llega entero, cumple las reglas y no lleva movimiento")
    cerca = [(a["nombre"], b["nombre"]) for i, a in enumerate(suyos) for b in suyos[i + 1:] if F.distancia(a, b) < 0.03]
    ok(not cerca, f"ninguno repite a otro {cerca}")
    primeros = {"lead": "Lead melódico", "psico": "Lead psicodélico", "morph": "Morph evolutivo A", "acido": "Trip 6", "perc": "Percusión madera",
                "rise": "Rise textura", "fx": "Caída"}
    ok({t: x["nombre"] for t, x in F.DE_FABRICA.items()} == primeros, "las seeds siguen partiendo de los mismos parches")
    ok(all(dict(map(tuple, F.pares(x)))[F.VOLUMEN] == 32767 for x in F.FABRICA), "todos los parches van con el volumen a tope")
    fab = F.opciones()["fabrica"]
    ok(all(re.fullmatch(r"f\d+", x["id"]) for x in fab) and len(fab) == len(F.FABRICA), "la pantalla los recibe todos")
    print("TODO BIEN" if not fallas else f"{len(fallas)} FALLAS")
    return bool(fallas)


if __name__ == "__main__":
    sys.exit(main())
