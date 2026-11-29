"""Carácter de la melodía, inercia melódica y ♭2 como nota vecina (0.112.0).

Ideas de PsyMelody (pesos de intervalos por subgénero), Subsequence (inercia de Narmour)
y Phosphene (la ♭2 solo como nota vecina), reescritas sobre los grados de este motor.

  python3 -m pruebas.caracter
"""

from collections import Counter

from goa import generador
from goa.config import normalizar
from goa.secuencia import Secuencia

ESTILOS = ("rolling", "galope", "psy_chill", "euclidiano")


def _notas(caracter="", inercia=0.0, seeds=200, pedal=0.0):
    for k in range(seeds):
        yield [p["grado"] for p in generador.generar(f"s{k}", "rolling", 16, pedal, caracter=caracter, inercia=inercia)
               if p["suena"]]


def _movimientos(caracter="", inercia=0.0):
    mismo = grande = total = 0
    for notas in _notas(caracter, inercia):
        for a, b in zip(notas, notas[1:]):
            total += 1
            mismo += a == b
            grande += abs(a - b) >= 4
    return mismo / total, grande / total


def _vuelta_tras_salto(inercia):
    """De los saltos de 3 grados o más, cuántos siguen con un movimiento en contra."""
    saltos = contra = 0
    for notas in _notas(inercia=inercia):
        for a, b, c in zip(notas, notas[1:], notas[2:]):
            if abs(b - a) >= 3 and c != b:
                saltos += 1
                contra += (c - b > 0) != (b - a > 0)
    return contra / saltos


def caracter():
    assert generador.generar("goa", "rolling", 16, 0.5) == generador.generar("goa", "rolling", 16, 0.5, caracter="", inercia=0.0)
    print("OK    sin carácter ni inercia el patrón no cambia")
    frigio = lambda c: (c[1] + c[-1]) / sum(c.values())  # noqa: E731
    base = Counter(g for n in _notas() for g in n)
    dark = Counter(g for n in _notas("dark") for g in n)
    assert frigio(dark) > frigio(base) * 1.3, (frigio(dark), frigio(base))
    print(f"OK    dark: más ♭2 y séptima abajo ({frigio(base):.2f} → {frigio(dark):.2f})")
    m_base, g_base = _movimientos()
    m_prog, g_prog = _movimientos("progresivo")
    _, g_full = _movimientos("fullon")
    assert m_prog > m_base and g_prog < g_base and g_full > g_base
    print(f"OK    progresivo repite más ({m_base:.2f} → {m_prog:.2f}) y salta menos; full-on salta más")
    for car in generador.CARACTERES:
        for estilo in ESTILOS:
            for k in range(30):
                pat = generador.generar(f"x{k}", estilo, 16, 0.5, caracter=car, inercia=0.7)
                assert all(p["grado"] in generador.TRANSICIONES for p in pat)
                mut = generador.mutar(pat, f"x{k}", 8, 0.5, 0.5, caracter=car, inercia=0.7)
                assert len(mut) == len(pat) and all(p["grado"] in generador.TRANSICIONES for p in mut)
    print("OK    todos los carácteres y estilos generan y mutan grados válidos")


def inercia():
    sin, con = _vuelta_tras_salto(0.0), _vuelta_tras_salto(1.0)
    assert con > sin + 0.1, (sin, con)
    print(f"OK    inercia: después de un salto vuelve en contra más seguido ({sin:.2f} → {con:.2f})")
    cfg = {"salida": "FM-1", "estilo": "rolling", "seed": "goa", "pedal": 0.2}
    firmas = {Secuencia(dict(cfg, **e)).firma() for e in ({}, {"caracter": "dark"}, {"inercia": 0.5})}
    assert len(firmas) == 3
    print("OK    carácter e inercia entran en la firma (el patrón se regenera)")


def vecina():
    from pruebas.huella_sonora import correr, ejemplo

    def cfg(**extra):
        c = ejemplo()
        for i, s in enumerate(c["secuencia"]):
            s["activa"] = i == 0
        c["secuencia"][0].update(dict(dict(estilo="rolling", seed="vec", posicion="todos", mutacion=0, pedal=0.4,
                                           semitono=1.0, gate=0.9, deslices=0), **extra))
        return normalizar(c)

    def notas(c):
        salida, canal = c["secuencia"][0]["salida"], c["secuencia"][0]["canal"] - 1
        ev = correr(c, 8)
        ons, durs = [], {}
        for t, sal, tipo, ch, n, v in ev:
            if sal != salida or ch != canal:
                continue
            if tipo == "note_on" and v > 0:
                ons.append((t, n))
                durs[(t, n)] = None
            elif tipo in ("note_off", "note_on"):
                for (t0, n0) in reversed(ons):
                    if n0 == n and durs[(t0, n0)] is None:
                        durs[(t0, n0)] = t - t0
                        break
        return ons, durs

    base, _ = notas(cfg(semitono=0.0))
    libre, dl = notas(cfg())
    vec, dv = notas(cfg(semitono_vecina=True))
    raiz, b2 = 41 % 12, 42 % 12   # la nota larga de la prueba es F (41): ♭2 = F#
    assert [t for t, _ in base] == [t for t, _ in libre] == [t for t, _ in vec]   # mismo ritmo

    def puestas(ons):   # las ♭2 que puso el control (donde la base tenía otra nota)
        return [k for k, ((t, n), (_, nb)) in enumerate(zip(ons, base)) if n != nb and n % 12 == b2]

    def malas(ons, durs):
        return [k for k in puestas(ons)
                if k + 1 < len(ons) and (ons[k + 1][1] % 12 != raiz or (durs[ons[k]] or 99) > 6)]

    assert puestas(vec) and not malas(vec, dv), (len(puestas(vec)), malas(vec, dv))
    assert malas(libre, dl) and len(puestas(vec)) < len(puestas(libre))
    print(f"OK    ♭2 vecina: {len(puestas(vec))} ♭2 (sin la opción {len(puestas(libre))}), "
          "todas de una semicorchea y seguidas de la raíz")
    a = normalizar({"secuencia": [{"semitono_vecina": True, "inercia": 0.3, "caracter": "goa"}]})["secuencia"][0]
    assert a["semitono_vecina"] is True and a["inercia"] == 0.3 and a["caracter"] == "goa"
    print("OK    la config guarda las claves nuevas")


def main():
    caracter()
    inercia()
    vecina()
    print("\nTodo bien")


if __name__ == "__main__":
    main()
