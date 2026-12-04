"""Raíz propia: la Circuit dice cuándo suena (su nota larga), Yantra elige la nota.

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
    e_directo = tocar(normalizar(base), 40)                       # la Circuit manda E2
    fija = copy.deepcopy(base)
    fija["entrada"].update(raiz_fija=True, raiz_nota=40)
    e_fija = tocar(normalizar(fija), 45)                          # la Circuit manda A2, pero la raíz es E2
    bien &= ok(len(e_directo) > 50 and e_directo == e_fija, f"raíz propia E2 con la Circuit en A2 suena igual que la Circuit en E2 ({len(e_fija)} notas)")
    e_libre = tocar(normalizar(base), 45)
    bien &= ok(e_libre != e_fija, "sin raíz propia, la Circuit manda (A2 suena distinto)")
    cambio = tocar(normalizar(fija), 45, cambia_en=3, otra=47)
    bien &= ok(cambio == e_fija, "aunque la Circuit cambie de nota, con raíz propia nada cambia de altura")
    vacio = copy.deepcopy(fija)
    eventos, ref = [], {}
    m = Motor(normalizar(vacio), lambda sal, tipo, canal, n, v: eventos.append(tipo) if tipo == "note_on" and v > 0 else None)
    m.start()
    for _ in range(4 * 96):
        m.reloj()
    bien &= ok(not eventos, "sin nota larga de la Circuit no suena nada (sigue siendo el disparo)")
    print("\n" + ("Todo bien" if bien else "HAY FALLAS"))
    sys.exit(0 if bien else 1)


if __name__ == "__main__":
    main()
