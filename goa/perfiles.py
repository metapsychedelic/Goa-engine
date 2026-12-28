"""«Otra, buscando…»: seeds de secuencia para una parte del tema (Intro, Groove, Drop, Break, Clímax).

Un perfil NO es un patrón hecho: es un criterio. Yantra prueba seeds nuevas (con los ajustes del
perfil, que también varían dentro de su rango), mide lo que suena de verdad en 4 compases (notas
por compás, saltos, registro) y se queda con las que lo cumplen. Entre las que sirven elige la más
distinta de las que ya sonaron, así cada «Otra» trae algo nuevo para explorar dentro del perfil.
"""
import random

from . import anclas, generador
from .config import ESQUEMA_SECUENCIA, _valor
from .secuencia import Secuencia, celda_molde

COMPASES = 4
INTENTOS = 300     # seeds que prueba como máximo (cada una mide 4 compases: ~1 ms)
BUENAS = 8         # con estas que cumplen, elige la más distinta


def _f(a, b):
    return lambda r: round(r.uniform(a, b), 2)


def _c(*op):
    return lambda r: r.choice(op)


# nombre, ayuda, ajustes (rango del que sale cada uno), criterio sobre la medida.
PERFILES = {
    "intro": ("Intro", "pocas notas, lenta (½ o ¼), largas y sin saltos grandes",
              {"pulso": _c(2, 4, 4), "densidad": _f(0.45, 0.85), "gate": _f(0.6, 0.95), "largas": _f(0.2, 0.6)},
              lambda m: 1.25 <= m["por_compas"] <= 4 and m["salto"] <= 2.2 and m["rango"] <= 7),
    "groove": ("Groove", "densidad media, a tiempo normal, pocas notas distintas que se repiten",
               {"pulso": _c(1), "densidad": _f(0.6, 0.9)},
               lambda m: 5 <= m["por_compas"] <= 9 and m["distintas"] <= 5),
    "drop": ("Drop", "llena, a tiempo normal, con movimiento",
             {"pulso": _c(1), "densidad": _f(0.85, 1.0)},
             lambda m: 8 <= m["por_compas"] <= 13 and m["rango"] >= 3),
    "break": ("Break", "aire: muy pocas notas, muy lenta (½, ¼ u ⅛) y largas",
              {"pulso": _c(2, 4, 8), "densidad": _f(0.4, 0.8), "gate": _f(0.8, 1.0), "largas": _f(0.5, 0.9)},
              lambda m: 0.5 <= m["por_compas"] <= 2.5 and m["salto"] <= 3),
    "climax": ("Clímax", "casi todas las notas, saltos y registro amplio",
               {"pulso": _c(1), "densidad": _f(0.92, 1.0)},
               lambda m: m["por_compas"] >= 10.5 and m["rango"] >= 6),
}
ORDEN = ("intro", "groove", "drop", "break", "climax")
SIN_PERFIL = ("roll",)   # el step sequencer / piano roll no depende de la seed


def para_app():
    return [{"id": k, "nombre": PERFILES[k][0], "ayuda": PERFILES[k][1]} for k in ORDEN]


def _limpia(s):
    return {k: _valor(k, s.get(k), e) for k, e in ESQUEMA_SECUENCIA.items()}


def medir(cfg, compases=COMPASES):
    """Lo que suena de verdad en `compases`: [(paso, grado)] y la medida."""
    from .motor import _indice   # aquí: motor importa media app
    s = Secuencia(cfg)
    notas = []
    for paso in range(compases * 16):
        if paso % 16 == 0:
            s.evolucionar(paso // 16)
        if (paso - s.corrimiento) % s.pulso:
            continue
        i = _indice(s, paso)
        p = s.patron[i]
        x = s.extra[p.get("fuente", i) % len(s.extra)]
        if (not p.get("suena") or s.corte(paso // s.pulso, i) >= s.densidad
                or not generador.pasa_posicion(s.posicion, paso // s.pulso)
                or celda_molde(s.molde_vivo, s.molde_prob, s.seed, paso // s.pulso, s.filtro) == "-"):
            continue
        notas.append((paso, p.get("grado", 0) + 7 * p.get("octava", 0)))
    grados = [g for _, g in notas]
    saltos = [abs(b - a) for a, b in zip(grados, grados[1:])]
    m = {"por_compas": len(notas) / compases,
         "salto": sum(saltos) / len(saltos) if saltos else 0.0,
         "rango": (max(grados) - min(grados)) if grados else 0,
         "distintas": len(set(grados))}
    return notas, m


def _firma(notas):
    """Ritmo (pasos del compás) y contorno de los 2 primeros compases: para comparar ideas."""
    ritmo = frozenset(p % 32 for p, _ in notas if p < 32)
    contorno = tuple((b > a) - (b < a) for (_, a), (_, b) in zip(notas, notas[1:]))[:12]
    return ritmo, contorno


def _distancia(a, b):
    ra, ca = a
    rb, cb = b
    union = ra | rb
    ritmo = 1 - (len(ra & rb) / len(union)) if union else 0
    largo = max(len(ca), len(cb), 1)
    contorno = sum(1 for k in range(largo) if (ca[k] if k < len(ca) else 9) != (cb[k] if k < len(cb) else 9)) / largo
    return ritmo + contorno


def _seed_nueva(r):
    letras = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    return "".join(r.choice(letras) for _ in range(2)) + "-" + str(r.randint(10, 999))


def buscar(sec, perfil, evitar=(), rng=None, fijos=None):
    """Una seed nueva para `sec` (la secuencia como la tiene la app) dentro de `perfil`.
    Devuelve {"seed", "cambios" (claves a poner en la secuencia), "resumen", "cumple", "probadas"}."""
    if perfil not in PERFILES:
        raise ValueError(f"Perfil desconocido: {perfil!r}")
    if (sec or {}).get("estilo") in SIN_PERFIL:
        raise ValueError("El step sequencer no depende de la seed: escribe las notas en el editor")
    rng = rng or random.Random()
    _, _, ajustes, cumple = PERFILES[perfil]
    fijos = {k: v for k, v in (fijos or {}).items() if k in ("pulso",)}   # lo que elegiste a mano manda
    base = _limpia(sec or {})
    # Lo que fija el perfil pasa a ser tuyo: se sueltan los módulos de la seed que lo deciden.
    for clave in ajustes:
        anclas.soltar("secuencia", base, clave)
    vistas = set(evitar or ()) | {base.get("seed")}
    firmas_previas = []
    for s in list(evitar or ())[-6:]:
        try:
            firmas_previas.append(_firma(medir(anclas.anclar("secuencia", dict(base, seed=s)))[0]))
        except Exception:   # noqa: BLE001 — una seed vieja rara no frena la búsqueda
            pass
    buenas, mejor = [], None
    probadas = 0
    for _ in range(INTENTOS):
        seed = _seed_nueva(rng)
        if seed in vistas:
            continue
        vistas.add(seed)
        valores = dict({k: f(rng) for k, f in ajustes.items()}, **fijos)
        cand = anclas.anclar("secuencia", _limpia(dict(base, seed=seed, **valores)))
        for k, v in valores.items():   # el perfil manda sobre lo que quedó anclado
            cand[k] = v
        notas, m = medir(cand)
        probadas += 1
        if cumple(m):
            buenas.append((seed, valores, notas, m, cand))
            if len(buenas) >= BUENAS:
                break
        elif notas:
            # La más cercana por si ninguna cumple: distancia en notas por compás.
            lejos = abs(m["por_compas"] - _centro(perfil))
            if mejor is None or lejos < mejor[0]:
                mejor = (lejos, (seed, valores, notas, m, cand))
    if buenas:
        if firmas_previas:
            elegida = max(buenas, key=lambda b: min(_distancia(_firma(b[2]), f) for f in firmas_previas))
        else:
            elegida = rng.choice(buenas)
    elif mejor is not None:
        elegida = mejor[1]
    else:
        raise ValueError("No encontré seeds que suenen con esta secuencia (¿filtro cerrado o densidad en 0?)")
    seed, valores, notas, m, cand = elegida
    cambios = dict(valores, seed=seed, ancla=cand.get("ancla", ""))
    vel = {1: "normal", 2: "½", 4: "¼", 8: "⅛"}[cand.get("pulso", 1)]
    resumen = f"{m['por_compas']:.1f} notas por compás · {vel}"
    return {"seed": seed, "cambios": cambios, "resumen": resumen, "cumple": bool(buenas),
            "probadas": probadas, "perfil": PERFILES[perfil][0]}


def _centro(perfil):
    return {"intro": 2.5, "groove": 7, "drop": 10.5, "break": 1.5, "climax": 13}[perfil]


# --- Desarrollar una idea a lo largo del tema --------------------------------------------------
#
# La misma seed (el mismo motivo) en las cinco secciones: solo cambian velocidad, densidad y largo.
# La densidad quita notas siempre en el mismo orden (las de la seed), así cada versión con menos
# notas cabe dentro de la que tiene más: de una Intro sale su Clímax y de un Clímax su Intro.

DENSIDADES = [round(0.2 + 0.05 * k, 2) for k in range(17)]   # 0.2 … 1.0
# Al desarrollar, el motivo es el mismo (sus saltos y su registro no cambian): manda cuántas notas suenan.
NOTAS_POR_COMPAS = {"intro": (1.25, 4), "groove": (5, 9), "drop": (8, 13), "break": (0.5, 2.5), "climax": (10.5, 16)}


# El groove propio de cada sección (sin tocar las notas): la variante 0 usa el primero de cada
# lista; las demás eligen al azar (con la seed, la sección y el número de variante).
GROOVES = {
    "intro": {"eco": ["3/16", "1/8", "3/8"], "eco_huecos": [True], "eco_repeticiones": [2, 3], "corrimiento": [0, 0, 2],
              "acentos": [0.1, 0.2], "fusas": [0.0], "tresillo": [0.0], "acentos_ciclo": [0]},
    "groove": {"eco": ["no", "no", "3/16"], "corrimiento": [0], "acentos": [0.2, 0.3], "fusas": [0.0, 0.0, 0.15],
               "tresillo": [0.0], "acentos_ciclo": [0, 0, 3]},
    "drop": {"eco": ["no"], "corrimiento": [0], "acentos": [0.3, 0.4], "fusas": [0.25, 0.15, 0.35],
             "tresillo": [0.0, 0.0, 0.1], "acentos_ciclo": [0, 3, 5]},
    "break": {"eco": ["3/8", "1/4", "3/16"], "eco_huecos": [True], "eco_repeticiones": [3, 2, 4], "corrimiento": [0, 0, 2],
              "acentos": [0.1], "fusas": [0.0], "tresillo": [0.0], "acentos_ciclo": [0]},
    "climax": {"eco": ["no"], "corrimiento": [0], "acentos": [0.4, 0.5], "fusas": [0.35, 0.25, 0.5],
               "tresillo": [0.0, 0.15, 0.25], "acentos_ciclo": [3, 3, 5], "acentos_octava": [0.3, 0.5]},
}
CLAVES_DESARROLLO = ("pulso", "densidad", "gate", "largas", "posicion", "filtro", "molde",
                     "eco", "eco_huecos", "eco_repeticiones", "corrimiento", "acentos", "fusas", "tresillo",
                     "acentos_ciclo", "acentos_octava")
POCAS = ("intro", "break", "groove")   # en estas, una variante también cambia QUÉ notas se caen


def _opciones(perfil, base):
    """Los ajustes que prueba para `perfil`: cada velocidad del perfil × cada densidad."""
    _, _, ajustes, _ = PERFILES[perfil]
    r = random.Random(0)
    pulsos = sorted({ajustes["pulso"](r) for _ in range(40)})
    fijos = {}
    for clave in ("gate", "largas"):
        if clave in ajustes:   # el centro de su rango
            a = [ajustes[clave](random.Random(k)) for k in range(40)]
            fijos[clave] = round((min(a) + max(a)) / 2, 2)
    posiciones = [base.get("posicion")] + (["todos"] if perfil == "climax" and base.get("posicion") != "todos" else [])
    for posicion in posiciones:   # el clímax puede abrir las notas a todos los pasos
        for pulso in pulsos:
            for d in DENSIDADES:
                yield dict(fijos, pulso=pulso, densidad=d, posicion=posicion)


def version(sec, perfil, variante=0):
    """La idea de `sec` (su seed: las mismas notas) en la sección `perfil`.
    variante 0: la de siempre; 1, 2…: otro groove, otra velocidad y otras notas que se caen."""
    if perfil not in PERFILES:
        raise ValueError(f"Perfil desconocido: {perfil!r}")
    if (sec or {}).get("estilo") in SIN_PERFIL:
        raise ValueError("El step sequencer no depende de la seed: escribe las notas en el editor")
    variante = max(0, int(variante or 0))
    base = _limpia(sec or {})
    for clave in CLAVES_DESARROLLO:
        anclas.soltar("secuencia", base, clave)
    original = anclas.anclar("secuencia", _limpia(sec or {}))
    _, medida_original = medir(original)
    r = random.Random(f"{base.get('seed', '')}:{perfil}:{variante}")
    groove = {k: (ops[0] if variante == 0 else r.choice(ops)) for k, ops in GROOVES[perfil].items()}
    if variante and perfil in POCAS and not original.get("filtro"):
        # Otras notas que se caen: un filtro al azar (con sentido) sobre los pasos de la idea.
        groove.update(filtro=True, molde=generador.molde_al_azar(r, "goa"))
    lo, hi = NOTAS_POR_COMPAS[perfil]
    cumple = lambda m: lo <= m["por_compas"] <= hi   # noqa: E731
    previos = {k: original[k] for k in CLAVES_DESARROLLO}
    if variante == 0 and cumple(medida_original):
        valores, m, ok = dict(previos, **{k: v for k, v in groove.items() if k not in ("filtro", "molde")}), medida_original, True
        valores.update({k: original[k] for k in ("pulso", "densidad", "gate", "largas", "posicion")})
    else:
        candidatos = []
        for opcion in _opciones(perfil, base):
            valores = dict(previos, **groove, **opcion)
            cand = anclas.anclar("secuencia", _limpia(dict(base, **valores)))
            cand.update(valores)
            _, m = medir(cand)
            candidatos.append((cumple(m), abs(m["por_compas"] - _centro(perfil)), -valores["densidad"], valores, m))
        buenos = [c for c in candidatos if c[0]]
        if buenos and variante:
            elegido = r.choice(buenos)   # variedad: cualquiera que sirva
        else:
            elegido = min(buenos or candidatos, key=lambda c: (c[1], c[2]))
        ok, _, _, valores, m = elegido
    vel = {1: "normal", 2: "½", 4: "¼", 8: "⅛"}[valores["pulso"]]
    detalle = [vel]
    if valores.get("eco", "no") != "no":
        detalle.append(f"eco {valores['eco']}")
    if valores.get("fusas"):
        detalle.append("fusas")
    if valores.get("tresillo"):
        detalle.append("tresillos")
    if valores.get("acentos_ciclo"):
        detalle.append(f"acentos de {valores['acentos_ciclo']}")
    if valores.get("filtro") and not original.get("filtro"):
        detalle.append("otras notas")
    return {"perfil": perfil, "nombre": PERFILES[perfil][0], "variante": variante,
            "cambios": dict(valores, ancla=base.get("ancla", ""), seed=base.get("seed", "")),
            "resumen": f"{m['por_compas']:.1f} notas por compás · " + " · ".join(detalle), "cumple": bool(ok)}


def desarrollar(sec):
    """Las cinco versiones de la idea (misma seed), de Intro a Clímax, variante 0."""
    return [version(sec, perfil, 0) for perfil in ORDEN]
