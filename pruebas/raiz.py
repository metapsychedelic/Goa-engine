"""La Circuit solo dispara: su nota larga dice cuándo suena; la nota es la tónica del tema.

  python3 -m pruebas.raiz
"""

import copy
import sys

from goa.config import normalizar
from goa.motor import Motor

from .huella_sonora import ejemplo


def ok(cond, texto):
    print(("OK    " if cond else "FALLA ") + texto)
    return cond


def tocar(cfg, nota_circuit, compases=6, cambia_en=None, otra=None):
    eventos, ref = [], {}
    m = Motor(cfg, lambda sal, tipo, canal, n, v: eventos.append((ref["m"].tick, sal, tipo, canal, n, v)) if "m" in ref else None)
    ref["m"] = m
    m.start()
    for tick in range(compases * 96):
        if tick % 96 == 1:
            nota = otra if (cambia_en is not None and tick // 96 >= cambia_en) else nota_circuit
            for c in sorted(m.disparos):
                if m.disparos[c].raiz is None or (cambia_en is not None and tick // 96 == cambia_en):
                    m.nota_on(c, nota)
        m.reloj()
    m.stop()
    return [e for e in eventos if e[2] == "note_on"]


def main():
    bien = True
    base = ejemplo(True)
    base["entrada"]["nota_maxima"] = 0
    base["musica"]["tonica"] = "E"
    e_mi = tocar(normalizar(base), 40)                             # la Circuit manda E2
    e_la = tocar(normalizar(base), 45)                             # la Circuit manda A2
    bien &= ok(len(e_mi) > 50 and e_mi == e_la, f"la nota de la Circuit no cambia nada: E2 y A2 suenan igual ({len(e_mi)} notas)")
    bajo = tocar(normalizar(base), 29)                             # la Circuit manda F1, una octava abajo
    bien &= ok(bajo == e_mi, "tampoco la octava de la nota de la Circuit")
    cambio = tocar(normalizar(base), 45, cambia_en=3, otra=47)
    bien &= ok(cambio == e_la, "aunque la Circuit cambie de nota, nada cambia de altura")
    fa = normalizar(dict(copy.deepcopy(base), musica=dict(base["musica"], tonica="F")))
    e_fa = tocar(fa, 40)
    bien &= ok(e_fa != e_mi, "la raíz es la tónica del tema: en F suena distinto que en E")
    vacio = normalizar(copy.deepcopy(base))
    eventos = []
    m = Motor(vacio, lambda sal, tipo, canal, n, v: eventos.append(tipo) if tipo == "note_on" and v > 0 else None)
    m.start()
    for _ in range(4 * 96):
        m.reloj()
    bien &= ok(not eventos, "sin nota larga de la Circuit no suena nada (sigue siendo el disparo)")
    print("\n" + ("Todo bien" if bien else "HAY FALLAS"))
    sys.exit(0 if bien else 1)


if __name__ == "__main__":
    main()
