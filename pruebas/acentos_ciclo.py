"""Acentos en ciclo y remate en fusas de las secuencias (ideas del Beatnik Modular 001 «Trance & Goa»).

  python3 -m pruebas.acentos_ciclo
"""

import sys

from pruebas.eco_tresillo import cfg_con, notas_a, ok
from pruebas.huella_sonora import correr

TICKS_PASO = 6


def main():
    bien = True
    base = dict(estilo="rolling", posicion="todos", velocidad=90, acento=124)

    # Acentos en ciclo de 3: el acento cae cada 3 semicorcheas desde el inicio del tema.
    c3 = cfg_con(acentos_ciclo=3, acentos=0.0, **base)
    n3 = notas_a(c3, correr(c3, 4))
    fuertes = sorted({t // TICKS_PASO for t, _, v in n3 if v >= 110})
    bien &= ok(len(fuertes) > 10 and all(p % 3 == 0 for p in fuertes),
               f"ciclo 3: todos los acentos en pasos múltiplos de 3 ({fuertes[:8]}…)")
    bien &= ok(any(p % 16 not in (0, 3, 6, 9, 12, 15) for p in fuertes),
               "el ciclo cruza la barra: en el compás 2 los acentos caen en otros lugares que en el 1")
    suaves = [v for t, _, v in n3 if (t // TICKS_PASO) % 3 != 0]
    bien &= ok(suaves and max(suaves) < 110, "fuera del ciclo no hay acentos (aunque el patrón los tenga)")

    d = cfg_con(acentos_ciclo=3, acentos_desfase=1, **base)
    fd = sorted({t // TICKS_PASO for t, _, v in notas_a(d, correr(d, 2)) if v >= 110})
    bien &= ok(fd and all((p - 1) % 3 == 0 for p in fd), "desfase 1: el ciclo corre un paso")

    # Octava en los acentos: algunas notas acentuadas suben una octava, las demás quedan iguales.
    sin = notas_a(c3, correr(c3, 4))
    oc = cfg_con(acentos_ciclo=3, acentos_octava=1.0, techo=127, **base)
    con = notas_a(oc, correr(oc, 4))
    dif = [(a, b) for a, b in zip(sin, con) if a[1] != b[1]]
    bien &= ok(dif and all(b[1] - a[1] == 12 and (a[0] // TICKS_PASO) % 3 == 0 for a, b in dif),
               f"octava 100 %: {len(dif)} notas del ciclo suben justo una octava, ninguna otra cambia")

    # Apagado (0) = como siempre: mismas notas y velocidades.
    a = cfg_con(**base)
    b = cfg_con(acentos_ciclo=0, fusas=0.0, **base)
    bien &= ok(notas_a(a, correr(a, 4)) == notas_a(b, correr(b, 4)), "ciclo 0 y fusas 0: idéntico a antes")

    # Remate en fusas en el compás que cierra la frase de 4, en crescendo.
    f = cfg_con(fusas=1.0, fusas_frase=4, **base)
    nf = notas_a(f, correr(f, 8))
    fusas = [(t, v) for t, _, v in nf if t % TICKS_PASO == 3]   # la 2.ª fusa cae a mitad del paso
    compases = {t // 96 for t, _ in fusas}
    bien &= ok(compases == {3, 7}, f"fusas solo en el último compás de cada frase de 4 (compases {sorted(compases)})")
    lugares = sorted({(t % 96) // TICKS_PASO for t, _ in fusas})
    bien &= ok(lugares and min(lugares) >= 8, f"con más de 60 %: desde el tiempo 3 (pasos {lugares})")
    ult = [v for t, _, v in nf if t // 96 == 3 and (t % 96) // TICKS_PASO >= 8]
    bien &= ok(ult == sorted(ult) and ult[-1] > ult[0] + 20, f"crescendo hacia el uno ({ult[0]} → {ult[-1]})")
    poco = cfg_con(fusas=0.5, fusas_frase=2, **base)
    lp = sorted({(t % 96) // TICKS_PASO for t, _, v in notas_a(poco, correr(poco, 16)) if t % TICKS_PASO == 3})
    bien &= ok(not lp or min(lp) >= 12, "con 60 % o menos: solo el último tiempo")

    print("\nTodo bien." if bien else "\nHay fallas.")
    sys.exit(0 if bien else 1)


if __name__ == "__main__":
    main()
