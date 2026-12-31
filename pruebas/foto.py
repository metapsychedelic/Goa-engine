"""La «foto» del sonido de fábrica: qué toca cada estilo y subestilo, tal como sale en la pantalla, con seeds fijas.
La usa `herramientas/comparar.py`, que la corre también dentro de versiones antiguas: por eso solo pide lo que ya existía
(obra.ajustes_de, estudio.capturar) y se salta lo que esa versión no conozca.

  python3 pruebas/foto.py salida.json      (desde la carpeta de la versión)
"""
import json
import logging
import os
import shutil
import sys
import tempfile
from pathlib import Path

COMPASES, SEEDS = 16, ("F0", "F1", "F2", "F3", "F4", "F5")


def variantes():
    """[(nombre, motor, estilo, control, densidad)]"""
    from goa import bajo, generador, lead, pads
    res = []
    sec = lambda n, e, c=None, d=100: res.append((n, "sec0", e, c or {}, d))   # noqa: E731
    for e in ("rolling", "galope", "arpegio3", "acido", "psy_chill", "euclidiano", "largas", "ambient", "marbles"):
        for d in (100, 70):
            sec(f"sec {e}" + ("" if d == 100 else " al 70"), e, {}, d)
    for f in generador.FIGURAS:
        sec(f"sec clasico {f}", "clasico", {"figura": f})
    for f in generador.FIGURAS_PSY:
        if f != "melodia":
            sec(f"sec psytrance {f}", "psytrance", {"figura": f})
    for t in (*lead.TIPOS, "noventa", "psy"):
        sec(f"lead {t}", "psytrance", {"figura": "melodia", "lead_tipo": t})
    for r in ("sincopado", "straight", "loco"):
        sec(f"lead noventa {r}", "psytrance", {"figura": "melodia", "lead_tipo": "noventa", "lead90_ritmo": r})
        sec(f"lead psy {r}", "psytrance", {"figura": "melodia", "lead_tipo": "psy", "leadpsy_ritmo": r})
    try:
        from goa import goapsy, psygoa
        for t in goapsy.TIPOS:
            sec(f"goapsy {t}", "goapsy", {"goapsy_tipo": t})
        for m in psygoa.modos():
            i = m["id"] if isinstance(m, dict) else m[0] if isinstance(m, (list, tuple)) else m
            sec(f"gemini {i}", "psygoa", {"psygoa_modo": i})
    except (ImportError, AttributeError):
        pass
    try:
        from goa import acidotd3   # desde la 0.308
        sec("acido td3", "acidotd3", {})
        sec("con aire acido td3", "acidotd3", {"atd3_pulso": "aire"})   # como se votó: no debe cambiar
        sec("maros acido td3", "acidotd3", {"atd3_madre": "maros"})
        for m in acidotd3.MADRES:
            sec(f"acido td3 madre {m[1]}", "acidotd3", {"atd3_madre": m[0], "atd3_cambia": 0})
    except ImportError:
        pass
    try:
        from goa import flautas    # desde la 0.311
        for t in flautas.TIPOS:
            sec(f"flauta {t}", "flauta", {"flauta_tipo": t})
    except ImportError:
        pass
    for n, c in (("mutacion", {"mutacion": .5, "mutar_cada": 2}), ("mutacion ritmo", {"mutacion_ritmo": .6, "mutar_cada": 2}), ("dejavu", {"dejavu": True}),
                 ("varia al final", {"operadores": 1}), ("fusas", {"fusas": 1}), ("entre bombos", {"posicion": "offbeat"}), ("adornos raga", {"raga": "hijaz"})):
        for e, x in (("rolling", {}), ("arpegio3", {}), ("clasico", {"figura": "pedal"})):
            sec(f"{n}: {e}", e, {**x, **c})
    for e in bajo.ESTILOS:
        for d in (100, 70):
            res.append((f"bajo {e}" + ("" if d == 100 else " al 70"), "bajo", e, {}, d))
        res.append((f"bajo evoluciona: {e}", "bajo", e, {"evolucion": .7}, 100))
    for a in list(pads.ACORDES)[:8]:
        res.append((f"pads {a}", "pads", a, {}, 100))
    return res


def main(salida):
    sys.path.insert(0, os.getcwd())
    logging.disable(50)
    from goa import calculo, estudio, obra
    from goa.config import cargar
    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy("config.ejemplo.toml", ruta)
    cfg = cargar(ruta)
    casa = {"tonica": "F", "escala": "frigio", "guia": "solo", "modo": "progresion", "progresion": "i_bII", "cada": 4, "desde": 0, "compases": 256}
    nombres, pedidos, luego = [], [], []
    for n, motor, estilo, control, dens in variantes():
        tipo = "sec" if motor.startswith("sec") else motor
        for s in SEEDS:
            r = obra.receta_nueva(tipo, estilo, seed=s, comp=COMPASES, dens=dens, control=control)
            p = obra.pedido(cfg, motor, r, COMPASES, casa)
            nombres.append(n)
            pedidos.append(p[0])
            luego.append(p[1])
    res = {}
    try:
        clips = calculo.mapear(estudio.capturar, pedidos)
    except ValueError:
        clips = []
        for p in pedidos:
            try:
                clips.append(estudio.capturar(*p))
            except ValueError:
                clips.append(None)
    for n, clip, x in zip(nombres, clips, luego):
        res.setdefault(n, []).append(None if clip is None else [list(y) for y in obra.terminar(clip, COMPASES, x)])
    Path(salida).write_text(json.dumps(res))


if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    main(sys.argv[1])
