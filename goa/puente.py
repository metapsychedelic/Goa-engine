"""Puente entre dos escenas: qué tan duro es el salto de una a otra y qué herramientas conviene usar.

Mide sobre el tema ya compilado (sin transiciones): los 4 compases antes de la zona contra los 4 después del uno.
Cuatro cosas: tónica (armonía), densidad (notas por compás), registro (altura media) y energía (fuerza media).
"""
from . import estudio

TICKS = estudio.TICKS_POR_COMPAS
VENTANA = 4          # compases a cada lado


def _lado(eventos, pistas_por_canal, a, b):
    """(notas por compás, altura media, fuerza media, notas por pista) de los pulsos [a, b) en pistas con tono."""
    n, alt, vel, por = 0, 0.0, 0.0, {}
    for t, xs in eventos.items():
        if not a <= t < b:
            continue
        for sal, ch, nota, v, _d in xs:
            p = pistas_por_canal.get((sal, ch))
            if p is None or p.get("tipo") not in ("notas",):
                continue
            n += 1
            alt += nota
            vel += v
            por[p["id"]] = por.get(p["id"], 0) + 1
    compases = max(1, (b - a) // TICKS)
    return n / compases, (alt / n if n else 0.0), (vel / n if n else 0.0), por


def medir(arreglo, desde, hasta):
    """Medidor de salto de la unión: zona [desde, hasta) en pasos, el uno cae en `hasta`."""
    a = {k: v for k, v in arreglo.items() if k != "transiciones"}
    a["activo"] = False
    ev = estudio.Estudio(estudio.validar(a)).eventos
    pistas = {(p["salida"], p["canal"] - 1): p for p in arreglo.get("pistas", []) if p.get("salida") is not None}
    ca, cb = desde // estudio.PASOS, -(-hasta // estudio.PASOS)
    izq = _lado(ev, pistas, max(0, ca - VENTANA) * TICKS, ca * TICKS)
    der = _lado(ev, pistas, cb * TICKS, (cb + VENTANA) * TICKS)
    ta, tb = estudio._tonica_en(arreglo, max(0, ca - 1)), estudio._tonica_en(arreglo, cb)
    d_tono = min((ta - tb) % 12, (tb - ta) % 12)
    dens_a, dens_b = izq[0], der[0]
    razon = (dens_b + 1) / (dens_a + 1)
    d_reg = abs(izq[1] - der[1]) if izq[1] and der[1] else 0.0
    d_fza = der[2] - izq[2] if izq[2] and der[2] else 0.0
    # Cada medida pesa de 0 a 1; el salto es su mezcla.
    m_tono = min(1.0, d_tono / 6)
    m_dens = min(1.0, abs(razon - 1) / 1.5) if razon >= 1 else min(1.0, (1 / razon - 1) / 1.5)
    m_reg = min(1.0, d_reg / 12)
    m_fza = min(1.0, abs(d_fza) / 40)
    salto = round(0.3 * m_tono + 0.35 * m_dens + 0.15 * m_reg + 0.2 * m_fza, 2)
    nivel = "suave" if salto < 0.25 else "medio" if salto < 0.55 else "duro"
    sube = (der[2] - izq[2]) > 5 or razon > 1.2
    sug = []
    if d_tono >= 1:
        sug.append({"capa": "pivote", "motivo": f"la tónica cambia {d_tono} semitono(s): una nota larga en la tónica de la escena que viene"})
    if razon > 1.8 or razon < 0.55:
        sug.append({"capa": "densidad", "motivo": "la densidad cambia mucho: acércala poco a poco en la zona"})
    if d_reg >= 7:
        sug.append({"capa": "voces", "motivo": "el registro salta: deja una voz (el pad, por ejemplo) sonando por encima del corte"})
    if nivel == "duro":
        sug.append({"capa": "hueco", "motivo": "el salto es grande: un corte con silencio y golpe en el uno"})
    if sube:
        sug.append({"capa": "filtro", "motivo": "la energía sube: un barrido de filtro hacia el uno"})
    receta = ("drop" if nivel == "duro" and sube else "corte_seco" if nivel == "duro"
              else "rise_largo" if sube and hasta - desde >= 64 else "redoble_crash")
    # Voces que sugiere: sale la que más notas toca antes, entra la que más suma después.
    sale = sorted(izq[3], key=lambda k: -izq[3][k])[:2]
    entra = sorted((k for k in der[3] if der[3][k] > izq[3].get(k, 0)), key=lambda k: -der[3][k])[:2]
    return {"salto": salto, "nivel": nivel, "receta": receta, "sugerencias": sug, "sale": sale, "entra": entra,
            "tonica": {"antes": ta, "despues": tb, "semitonos": d_tono},
            "densidad": {"antes": round(dens_a, 1), "despues": round(dens_b, 1), "razon": round(razon, 2)},
            "registro": {"antes": round(izq[1], 1), "despues": round(der[1], 1)},
            "energia": {"antes": round(izq[2]), "despues": round(der[2])},
            "objetivo_densidad": max(20, min(200, int(100 * dens_b / max(1.0, dens_a))))}
