"""Filtro grupal (Estudio): beat y bajo se filtran juntos.

Cada bloque «Filtro» de la regla (como los de transición, y puede ir encima de ellos) mueve a la vez:
- el filtro maestro de la Circuit (CC 74 en su canal de proyecto, 16): 64 = neutro, menos = pasa bajos, más = pasa altos;
- un CC en el canal del bajo (MC-101), que en la máquina se asigna con MFX CONTROL al corte de un MFX de filtro
  (Super Filter, pasa bajos, corte abierto y Sens negativo): 0 = abierto, 127 = cerrado del todo.

Al terminar el clip vuelve a abierto. `claves` guarda el valor abierto de cada uno, para que el Estudio lo mande
también al parar, al saltar el loop o si se borra el clip.
"""
import math

FORMAS = ("cierra", "abre", "vaiven")
COMPAS, PASO = 96, 6


def _cierre(forma, x):
    """Cuánto está cerrado (0-1) en el punto x (0-1) del clip."""
    if forma == "vaiven":
        return math.sin(math.pi * x)
    return x ** 1.6 if forma == "cierra" else 1 - x ** 1.6


def aplicar(clips, mensajes, pistas, circuit, cc_bajo, destino=None, reposo=64):
    """`circuit` = (salida, canal 0-15). Devuelve {(salida, canal, cc): valor abierto}."""
    claves = {}
    bajo = pistas.get("bajo")
    # Aunque la pista Bajo esté muteada se manda igual: el bajo puede estar sonando desde la máquina.
    if destino:
        bajo = destino
    for c in clips:
        destinos = []
        altos = c["tipo"] == "altos"
        if c["beat"]:            # 64 = neutro; hacia abajo pasa bajos, hacia arriba pasa altos
            destinos.append((circuit[0], circuit[1], 74, lambda k, s=1 if altos else -1: 64 + s * round(k * 54), 64))
        if c["bajo"] and bajo and bajo.get("salida") and not altos:      # el MFX del bajo es pasa bajos: con pasa altos no se toca
            cerrado = 127 if reposo == 0 else 0      # MFX: 0 abierto → 127; knob FILTER: desde su neutro hacia 0
            destinos.append((bajo["salida"], bajo["canal"] - 1, cc_bajo, lambda k: round(reposo + (cerrado - reposo) * k), reposo))
        A, B = c["desde"] * PASO, c["hasta"] * PASO
        for salida, canal, cc, valor, abierto in destinos:
            claves[(salida, canal, cc)] = abierto
            for t in range(A, B, PASO):
                k = _cierre(c["forma"], (t - A) / max(1, B - A - PASO)) * c["fondo"] / 100
                mensajes.setdefault(t, []).append((salida, "control_change", canal, cc, valor(k)))
            mensajes.setdefault(B, []).insert(0, (salida, "control_change", canal, cc, abierto))   # antes que el clip que sigue
    return claves
