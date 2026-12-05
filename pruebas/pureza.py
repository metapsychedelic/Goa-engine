"""Una secuencia nueva o restaurada suena pura: toca exactamente el patrón de su seed (mismos
pasos, mismas alturas) aunque los otros motores estén sonando, con o sin seguir pads o modo
según energía. Si algún ajuste de fábrica empieza a tocar las notas, esta prueba lo dice.

  python3 -m pruebas.pureza
"""

import sys

from goa.motor import REGISTRO_MELODICO
from goa import generador
from goa.config import normalizar, secuencia_nueva
from goa.escalas import Tonalidad
from pruebas.huella_sonora import correr, ejemplo


def ok(cond, texto):
    print(("OK    " if cond else "FALLA ") + texto)
    return cond


def tocadas(cfg, compases):
    s = cfg["secuencia"][0]
    res = {}
    for t, sal, tipo, ch, n, v in correr(cfg, compases):
        if (sal, ch) == (s["salida"], s["canal"] - 1) and tipo == "note_on" and v > 0:
            res.setdefault(t // 6, n)
    return res


def esperadas(seed, estilo, pasos):
    pat = generador.generar(seed, estilo, 16, 0.5)
    ton = Tonalidad("F", "frigio")
    return {k: ton.nota(41 + REGISTRO_MELODICO, pat[k % 16]["grado"], "escala") + 12 * pat[k % 16].get("octava", 0)
            for k in range(pasos) if pat[k % 16]["suena"]}


def caso(todos=False, **musica):
    cfg = ejemplo(todos)
    cfg["entrada"]["nota_maxima"] = 0          # la simulación mantiene la nota larga todo el rato
    cfg["musica"].update(musica)
    return cfg


def main():
    bien = True
    compases = 12
    escenarios = {
        "sola": caso(),
        "con todos los motores (pads, bajo, diálogo, FX, texturas)": caso(True),
        "con todos y seguir pads": caso(True, seguir_pads=True),
    }
    con_energia = caso(True)
    # Modo según energía prendido, en energía media (sin modo propio). En el pico cambia la
    # escala de la melodía a propósito (frigio dominante): eso es elegir otra escala, no ensuciar.
    con_energia["forma"].update(modo_energia=True, energia=0.5)
    escenarios["con todos y modo según energía (media)"] = con_energia
    # El director (variación) y la energía de la parte no tocan una secuencia nueva (0.138.0).
    duro = caso(True)
    duro["forma"].update(variacion=0.9, energia=0.1)
    escenarios["con todos, director al 90 % y energía baja"] = duro
    for estilo in ("rolling", "galope", "arpegio3", "acido"):
        for nombre, base in escenarios.items():
            cfg = normalizar(base)
            nueva = dict(secuencia_nueva(cfg["secuencia"][-1]), seed=f"PURA-{estilo}", estilo=estilo, nombre="A")
            cfg["secuencia"] = [nueva] + [dict(s, activa=False) for s in cfg["secuencia"]]
            cfg["secuencia"][1]["nombre"] = "Z"
            cfg = normalizar(cfg)
            toc, esp = tocadas(cfg, compases), esperadas(nueva["seed"], estilo, compases * 16)
            if estilo == "acido":   # el ácido tiene slides y acentos propios: solo las alturas
                malas = [k for k in esp if k in toc and toc[k] != esp[k]]
            elif nombre != "sola":   # con todos, otro motor puede tocar en el mismo canal en un hueco de la seed
                malas = [k for k in esp if toc.get(k) != esp[k]]
            else:
                malas = [k for k in set(esp) | set(toc) if toc.get(k) != esp.get(k)]
            bien &= ok(not malas, f"{estilo}, {nombre}: {len(esp)} notas tal cual el patrón"
                       + (f" (distintas en {sorted(malas)[:5]})" if malas else ""))
    cfg = normalizar(caso())
    nueva = secuencia_nueva(dict(cfg["secuencia"][0], mutacion=0.8, dejavu=True, swing=0.3, salida="MicroFreak", canal=7))
    bien &= ok(nueva["salida"] == "MicroFreak" and nueva["canal"] == 7 and nueva["mutacion"] == 0
               and not nueva["dejavu"] and nueva["swing"] == 0 and nueva["armonia"] == "libre" and nueva["posicion"] == "todos",
               "la nueva toma salida y canal de la última, pero ninguno de sus ajustes")
    print("\nTodo bien" if bien else "\nHAY FALLAS")
    sys.exit(0 if bien else 1)


if __name__ == "__main__":
    main()
