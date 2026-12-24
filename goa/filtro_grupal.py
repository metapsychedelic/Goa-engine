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


def _n(v, defecto, lo, hi):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return defecto


def validar(datos, total):
    """Bloques {desde, hasta} en pasos (16 por compás), como las transiciones; sin encimarse entre ellos.
    Los de la 0.234 venían en compases ({desde, compases}): se convierten."""
    lista = []
    for d in (datos if isinstance(datos, list) else [])[:128]:
        if not isinstance(d, dict):
            continue
        if "hasta" not in d:
            a = _n(d.get("desde"), 0, 0, 4096) * 16
            d = dict(d, desde=a, hasta=a + _n(d.get("compases"), 8, 1, 256) * 16)
        lista.append(d)
    res, fin = [], 0
    for x in sorted(lista, key=lambda d: _n(d.get("desde"), 0, 0, 65536)):
        desde = max(fin, _n(x.get("desde"), 0, 0, 65536))
        hasta = min(_n(x.get("hasta"), desde + 16, 1, 65536), total * 16)
        if hasta <= desde:
            continue
        res.append({"id": str(x.get("id") or f"fg{len(res)}")[:16], "desde": desde, "hasta": hasta,
                    "forma": x.get("forma") if x.get("forma") in FORMAS else "cierra", "fondo": _n(x.get("fondo"), 75, 10, 100),
                    "tipo": "altos" if x.get("tipo") == "altos" else "bajos",
                    "beat": x.get("beat", True) is not False, "bajo": x.get("bajo", True) is not False})
        fin = hasta
    return res


def _cierre(forma, x):
    """Cuánto está cerrado (0-1) en el punto x (0-1) del clip."""
    if forma == "vaiven":
        return math.sin(math.pi * x)
    return x ** 1.6 if forma == "cierra" else 1 - x ** 1.6


def aplicar(clips, mensajes, pistas, hay_solo, circuit, cc_bajo):
    """`circuit` = (salida, canal 0-15). Devuelve {(salida, canal, cc): valor abierto}."""
    claves = {}
    bajo = pistas.get("bajo")
    suena = bajo is not None and bajo.get("salida") and not bajo.get("mute") and not (hay_solo and not bajo.get("solo"))
    for c in clips:
        destinos = []
        altos = c["tipo"] == "altos"
        if c["beat"]:            # 64 = neutro; hacia abajo pasa bajos, hacia arriba pasa altos
            destinos.append((circuit[0], circuit[1], 74, lambda k, s=1 if altos else -1: 64 + s * round(k * 54), 64))
        if c["bajo"] and suena and not altos:      # el MFX del bajo es pasa bajos: con pasa altos no se toca
            destinos.append((bajo["salida"], bajo["canal"] - 1, cc_bajo, lambda k: round(k * 127), 0))
        A, B = c["desde"] * PASO, c["hasta"] * PASO
        for salida, canal, cc, valor, abierto in destinos:
            claves[(salida, canal, cc)] = abierto
            for t in range(A, B, PASO):
                k = _cierre(c["forma"], (t - A) / max(1, B - A - PASO)) * c["fondo"] / 100
                mensajes.setdefault(t, []).append((salida, "control_change", canal, cc, valor(k)))
            mensajes.setdefault(B, []).insert(0, (salida, "control_change", canal, cc, abierto))   # antes que el clip que sigue
    return claves
