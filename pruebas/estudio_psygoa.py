"""PsyGoaEngine en el Estudio: el clip capturado trae las mismas notas que el original (altura y ataque)."""
import sys
from goa import estudio
from . import psygoa as T

MODOS = ("authentic_tb303", "galactic_enigma_voyage", "trance_gate_pad_stabs", "riser_transition_fill", "hypnotic_drone_ostinato")
fallos = 0
for modo in MODOS:
    cfg, _ = T.config(modo, "PRUEBA-1")
    clip = estudio.capturar(cfg, "sec0", 4, None, {"estilo": "psygoa", "psygoa_modo": modo, "psygoa_compases": 4, "seed": "PRUEBA-1"},
                            {"tonica": "F#", "escala": "frigio"}, 0, pura=True)
    orig, _ = T.original(modo, "PRUEBA-1")
    a = {(t, n) for t, n, v, d in clip["notas"]}
    b = {(t, n) for t, n, v, d in orig}
    if a == b:
        print("ok", modo, len(b), "notas")
    else:
        fallos += 1
        print("FALLA", modo, "difieren", len(a ^ b))
op = estudio.opciones()
if "psygoa" in op["secuencia"]["estilo"]:
    print("ok psygoa está en las opciones del Estudio")
else:
    fallos += 1
    print("FALLA psygoa no está en las opciones")
sys.exit(1 if fallos else 0)
