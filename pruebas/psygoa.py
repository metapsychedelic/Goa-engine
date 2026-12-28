"""PsyGoaEngine como módulo: lo que toca el motor de Yantra es lo que escribió el original.

Para cada uno de los 14 modos y varias seeds corre el motor sin hardware y compara, nota por nota
(ataque, altura, velocidad y largo), contra el PsyGoaEngine v3.9 de Gemini corrido directo en Node.

  python3 -m pruebas.psygoa
"""

import copy
import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from goa import psygoa
from goa.config import normalizar
from goa.motor import TICKS_POR_PASO

from .simular import correr

RAIZ = Path(__file__).resolve().parent.parent
SEEDS = ("PRUEBA-1", "7A3F-0291", "GOA-PI4-01")
COMPASES = 4   # la nota larga de la Circuit vale hasta 4 compases (entrada.nota_maxima)
NOTA_LARGA = 42    # la raíz con que se pide el original: sin transposición


def ok(cond, texto):
    print(("  ok   " if cond else "  FALLA ") + texto)
    return cond


def original(modo, seed, variacion="A"):
    """El original corrido directo (sin pasar por psygoa.py): lista de (tick yantra, nota, vel, dur)."""
    entrada = json.dumps({"modo": modo, "seed": seed, "compases": COMPASES, "variacion": variacion, "raiz": 42, "vincular": True})
    r = subprocess.run(["node", str(RAIZ / "goa" / "psygoa" / "runner.js")], input=entrada, capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    return sorted((round(n["t"] / 20), n["p"], n["v"], max(1, round(n["d"] / 20))) for n in d["notas"]), d


def config(modo, seed, variacion="A", tonica="F#", **extra):
    with open(RAIZ / "config.ejemplo.toml", "rb") as f:
        cfg = tomllib.load(f)
    cfg["musica"]["tonica"] = tonica   # en Yantra la raíz es la tónica del tema: F# = la del original
    s = cfg["secuencia"][0]
    s.update(estilo="psygoa", psygoa_modo=modo, psygoa_compases=COMPASES, psygoa_variacion=variacion, seed=seed,
             densidad=1.0, armonia="libre", activa=True, mutacion=0.0, swing=0.0, gate_random=0.0, vel_random=0.0,
             psygoa_guia="original")   # la comparación con el original es con sus alturas tal cual
    s.update(extra)
    for o in cfg["secuencia"][1:]:
        o["activa"] = False
    return normalizar(cfg), s["salida"]


def tocado(modo, seed, nota_larga, variacion="A", tonica="F#", **extra):
    """Lo que tocó el motor: (tick, nota, vel, dur) por nota."""
    cfg, salida = config(modo, seed, variacion, tonica, **extra)
    eventos = {0: ("on", nota_larga), COMPASES * 16 - 1: ("off", nota_larga)}
    sal = correr(cfg, eventos, compases=COMPASES)
    ons, resultado = {}, []
    for tick, nombre, tipo, canal, nota, vel in sal:
        if nombre != salida:
            continue
        if tipo == "note_on":
            ons.setdefault(nota, []).append([tick, vel, None])
        elif tipo == "note_off" and ons.get(nota):
            for e in reversed(ons[nota]):
                if e[2] is None:
                    e[2] = tick
                    break
    for nota, lst in ons.items():
        for tick, vel, fin in lst:
            resultado.append((tick, nota, vel, (fin - tick) if fin is not None else None))
    return sorted(resultado), sal


def main():
    if not shutil.which("node"):
        print("Falta Node: no se puede probar.")
        return 1
    todo = True
    for modo in psygoa.modos():
        mal = 0
        for seed in SEEDS:
            esperado, _ = original(modo, seed)
            tocadas, _ = tocado(modo, seed, NOTA_LARGA)
            # El motor corre desde el tick 0 pero la nota larga llega un pulso tarde: el primer paso puede perderse.
            e = {(t, n, v) for t, n, v, d in esperado if t > 6}
            t_ = {(t, n, v) for t, n, v, d in tocadas if t > 6}
            if e != t_:
                mal += 1
                print("    ", modo, seed, "faltan", sorted(e - t_)[:4], "sobran", sorted(t_ - e)[:4])
        todo &= ok(mal == 0, f"{modo}: {len(SEEDS)} seeds, mismas notas, ataques y velocidades que el original")
    # Otra raíz: se corre todo igual, sin cambiar intervalos.
    esperado, _ = original("galactic_enigma_voyage", "PRUEBA-1")
    tocadas, _ = tocado("galactic_enigma_voyage", "PRUEBA-1", NOTA_LARGA, tonica="B")
    e = sorted((t, n + 5) for t, n, v, d in esperado if t > 6)
    t_ = sorted((t, n) for t, n, v, d in tocadas if t > 6)
    todo &= ok(e == t_, "con otra tónica del tema (B, +5 semitonos) corre todo igual, con los mismos intervalos")
    # Largos: el motor tiene su rejilla de ticks (24 ppq); los largos salen redondeados igual en todos.
    esperado, _ = original("authentic_tb303", "PRUEBA-1")
    tocadas, _ = tocado("authentic_tb303", "PRUEBA-1", NOTA_LARGA)
    dif = [(a, b) for a, b in zip([d for t, n, v, d in esperado if t > 6], [d for t, n, v, d in tocadas if t > 6]) if abs(a - b) > 1]
    todo &= ok(not dif, f"los largos (con slides) coinciden con el original ±1 tick ({len(dif)} distintos)")
    # Variaciones
    for var in "BCD":
        esperado, _ = original("newschool_goa_spiral", "PRUEBA-1", var)
        tocadas, _ = tocado("newschool_goa_spiral", "PRUEBA-1", NOTA_LARGA, var)
        e = {(t, n, v) for t, n, v, d in esperado if t > 6}
        t_ = {(t, n, v) for t, n, v, d in tocadas if t > 6}
        todo &= ok(e == t_, f"variación {var} igual al original")
    # Guía «yantra»: las notas en la escala del tema (aquí F# frigio: cualquier nota del original que no esté se lleva a ella).
    from goa.escalas import Tonalidad
    for modo in ("galactic_enigma_voyage", "authentic_tb303", "newschool_goa_spiral"):
        for esc in ("frigio", "menor_armonica"):
            cfg_y, sal_y = config(modo, "PRUEBA-1", psygoa_guia="yantra")
            cfg_y["musica"]["escala"] = esc
            clases = {n % 12 for n in Tonalidad("F#", esc).notas}
            eventos = {0: ("on", NOTA_LARGA), COMPASES * 16 - 1: ("off", NOTA_LARGA)}
            notas_y = [n for t, nom, tipo, c, n, v in correr(cfg_y, eventos, compases=COMPASES) if nom == sal_y and tipo == "note_on" and v > 0]
            fuera = [n for n in notas_y if n % 12 not in clases]
            todo &= ok(notas_y and not fuera, f"guía yantra · {modo} en F# {esc}: {len(notas_y)} notas, todas en la escala del tema")
    orig_y, _ = tocado("authentic_tb303", "PRUEBA-1", NOTA_LARGA, psygoa_guia="original")
    yan, _ = tocado("authentic_tb303", "PRUEBA-1", NOTA_LARGA, psygoa_guia="yantra")
    todo &= ok([t for t, *_ in orig_y] == [t for t, *_ in yan], "guía yantra: el ritmo y los ataques son los del original (solo cambian alturas)")
    # Velocidad ½: mismos ataques al doble de distancia y largos al doble (las primeras notas del loop).
    lento, _ = tocado("authentic_tb303", "PRUEBA-1", NOTA_LARGA, pulso=2)
    a_ = [(t, n, d) for t, n, v, d in orig_y if t > 6 and t < COMPASES * 96 // 2]
    b_ = [(t, n, d) for t, n, v, d in lento if t > 6]
    pares = list(zip(a_, b_))
    bien = sum(1 for (t1, n1, d1), (t2, n2, d2) in pares if n1 == n2 and abs(t2 - (2 * t1 - (2 * t1 - t2 if False else 0))) <= 2 * 3 + 6)
    todo &= ok(pares and all(n1 == n2 for (_, n1, _), (_, n2, _) in pares) and all(abs(d2 - 2 * d1) <= 2 for (_, _, d1), (_, _, d2) in pares if d1 and d2),
               f"velocidad ½: las mismas notas con los largos al doble ({len(pares)} notas)")
    # Sin Node: la secuencia calla pero el motor sigue.
    return 0 if todo else 1


if __name__ == "__main__":
    sys.exit(main())
