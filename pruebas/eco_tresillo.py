"""Eco MIDI, tresillo (y su morph en la subida) y el bajo que acentúa con el lead.

  python3 -m pruebas.eco_tresillo
"""

import random
import sys

from goa.config import normalizar, secuencia_nueva
from goa.motor import Motor
from pruebas.huella_sonora import correr, ejemplo


def ok(cond, texto):
    print(("OK    " if cond else "FALLA ") + texto)
    return cond


def cfg_con(**seq):
    c = ejemplo(True)
    c["entrada"]["nota_maxima"] = 0
    for k in ("dialogo", "fx", "texturas"):
        c[k]["activo"] = False
    a = dict(secuencia_nueva(c["secuencia"][0]), **dict({"seed": "ECO-1", "estilo": "euclidiano", "nombre": "A"}, **seq))
    c["secuencia"] = [a]
    return normalizar(c)


def notas_a(cfg, ev):
    s = cfg["secuencia"][0]
    return [(t, n, v) for t, sal, tipo, ch, n, v in ev if (sal, ch) == (s["salida"], s["canal"] - 1) and tipo == "note_on" and v > 0]


def correr_con_subida(cfg, compases, desde, hasta):
    random.seed(1234)
    ev, ref = [], {}
    m = Motor(cfg, lambda sal, tipo, canal, n, v: ev.append([ref["m"].tick, sal, tipo, canal, n, v]))
    ref["m"] = m
    m.start()
    for tick in range(compases * 96):
        if tick == desde * 6:
            m.subida = {"desde": desde, "hasta": hasta, "origen": "manual"}
        if tick == hasta * 6:
            m._drop(hasta)
        m.reloj()
        if tick % 96 == 1:
            for c in sorted(m.disparos):
                if m.disparos[c].raiz is None:
                    m.nota_on(c, 41)
    return ev


def main():
    bien = True
    base = cfg_con()
    nb = notas_a(base, correr(base, 4))
    eco = cfg_con(eco="3/16", eco_repeticiones=2, eco_caida=0.4)
    ne = notas_a(eco, correr(eco, 4))
    extra = [x for x in ne if x not in nb]
    patron = {t for t, _, _ in nb}
    bien &= ok(len(extra) > 0 and all(v < 110 for _, _, v in extra), f"eco 3/16: agrega {len(extra)} repeticiones más suaves")
    bien &= ok(all(any(t - 18 * r == t0 and n == n0 for t0, n0, _ in nb for r in (1, 2)) for t, n, _ in extra),
               "cada repetición cae 3/16 (o 6/16) después de una nota, con la misma altura")
    bien &= ok(all(t not in patron for t, _, _ in extra), "en los huecos: donde el patrón toca, no hay eco")
    bien &= ok([x for x in ne if x in nb] == nb, "las notas del patrón no cambian")

    tres = cfg_con(tresillo=1.0, estilo="rolling", posicion="todos")
    nt = notas_a(tres, correr(tres, 2))
    lugares = sorted({(t % 24) for t, _, _ in nt} - {1})   # el golpe del tiempo sale en el tick 0 o 1
    bien &= ok(lugares == [0, 8, 16],
               f"tresillo 100 %: 3 notas por tiempo en el tresillo (ticks dentro del tiempo: {lugares})")
    medio = cfg_con(tresillo=0.5, estilo="rolling", posicion="todos")
    lm = sorted({(t % 24) for t, _, _ in notas_a(medio, correr(medio, 2))} - {1})
    bien &= ok(lm == [0, 7, 14], f"tresillo 50 %: a mitad de camino ({lm})")

    morph = cfg_con(tresillo_subida=True, estilo="rolling", posicion="todos")
    ev = correr_con_subida(morph, 12, 0, 8 * 16)
    corrimientos = {}
    for t, n, v in notas_a(morph, ev):
        compas, lugar = divmod(t, 96)
        if lugar % 24 in range(6, 9):             # la 2.ª nota del tiempo (6 = semicorchea, 8 = tresillo)
            corrimientos.setdefault(compas, []).append(lugar % 24 - 6)
    medias = [sum(v) / len(v) for k, v in sorted(corrimientos.items()) if k < 8]
    bien &= ok(len(medias) >= 6 and medias[0] > medias[-1] and medias[0] >= 1.5 and medias[-1] <= 0.5,
               f"en la subida, de tresillos a semicorcheas (corrimiento de la 2.ª nota por compás: {[round(x, 1) for x in medias]})")
    despues = [t for t, _, _ in notas_a(morph, ev) if t >= 8 * 96]
    bien &= ok(any(t % 24 == 18 for t in despues), "después de la subida vuelve el patrón entero (el 4.º paso suena)")

    def bajo_vels(sigue):
        c = cfg_con(estilo="euclidiano")
        c["bajo"]["sigue_lead"] = sigue
        c = normalizar(c)
        ev = correr(c, 4)
        lead = {t // 6 for t, _, _ in notas_a(c, ev)}
        b = c["bajo"]
        vb = [(t // 6, v) for t, sal, tipo, ch, n, v in ev if (sal, ch) == (b["salida"], b["canal"] - 1) and tipo == "note_on" and v > 0]
        return lead, vb
    lead, v0 = bajo_vels(0.0)
    _, v1 = bajo_vels(1.0)
    con = [v for p, v in v1 if p in lead]
    sin = [v for p, v in v1 if p not in lead]
    bien &= ok(con and sin and sum(con) / len(con) > sum(sin) / len(sin) + 20,
               f"bajo que sigue al lead: más fuerte donde el lead ataca ({round(sum(con) / len(con))}) que donde calla ({round(sum(sin) / len(sin))})")
    bien &= ok([p for p, _ in v0] == [p for p, _ in v1], "y toca las mismas notas (solo cambia la intensidad)")
    print("\nTodo bien" if bien else "\nHAY FALLAS")
    sys.exit(0 if bien else 1)


if __name__ == "__main__":
    main()
