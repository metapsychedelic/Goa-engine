"""Formación: una seed para todos los motores que participan, con roles que se complementan.

Una sola seed elige una formación (p. ej. «Arpegio protagonista»: lead en arpegio,
contrapunto en notas largas que calla donde ataca el lead, pulso a contratiempo, colchón
de pads y bajo rolling) y reparte los roles entre los motores marcados. Después arma varias
combinaciones (cada una con sus propias seeds por rol), las toca por dentro unos compases y
se queda con la que mejor se complementa:

- choques: dos motores en el mismo paso y a menos de una tercera mayor;
- registro: dos voces con el centro a menos de una cuarta;
- huecos: el contrapunto y los adornos que caen donde ataca el lead;
- disonancias: segundas menores, tritonos y séptimas mayores sonando juntas (más en el tiempo);
- densidad: demasiadas o muy pocas notas por paso;
- presencia: cada motor que participa tiene que sonar.

Es por escena: lo que arma queda en la escena que suena (como cualquier cambio), y la seed y
los motores marcados se guardan en la sección «formacion» de la escena. Todo en la rejilla:
los estilos y ajustes son los de las anclas (goa/anclas.py), sin swing ni tresillos.
"""

import copy
import random

from . import anclas
from .config import normalizar

IDS_MOTORES = ("bajo", "pads", "dialogo", "fx", "texturas")

# Formaciones: qué puede tocar cada rol (estilo y ajustes de figura). El primero de la lista
# de cada rol no es más probable: la seed elige entre todos.
def _psy(*figuras):
    return [("psytrance", {"figura": f}) for f in figuras if f in anclas.FIGURAS_PSY_SEED]


# Solo combinaciones Psy/Goa: riffs y figuras de Goa clásico y psytrance, ácido, rolling y
# galope. Fuera lo chill y lo ambiental (psy chill, ambient, marbles, euclidiano, notas largas).
# Los pads no son parte de la formación: suenan como tú los tienes.
FORMACIONES = {
    "goa": {
        "nombre": "Goa clásico",
        "lead": [("clasico", {"figura": "pedal"}), ("clasico", {"figura": "ciclo"}), ("clasico", {"figura": "acordes"})],
        "contra": _psy("octavas", "espacio", "mantra"),
        "pulso": [("galope", {}), ("rolling", {})],
        "adorno": _psy("rafaga", "octavas"),
        "bajo": ("rolling", "offbeat"),
    },
    "riff": {
        "nombre": "Riff psy",
        "lead": _psy("riff", "puntillo", "descenso", "melodia"),
        "contra": [("clasico", {"figura": "ciclo", "registro": 1})] + _psy("mantra", "espacio"),
        "pulso": [("galope", {}), ("rolling", {})],
        "adorno": _psy("octavas", "rafaga"),
        "bajo": ("rolling", "fullon", "offbeat"),
    },
    "acido": {
        "nombre": "Ácido Goa",
        "lead": [("acido", {})],
        "contra": [("clasico", {"figura": "pedal"})] + _psy("espacio", "octavas"),
        "pulso": [("rolling", {}), ("galope", {})],
        "adorno": _psy("rafaga", "descenso"),
        "bajo": ("rolling", "sincopado", "fullon"),
    },
    "arpegio": {
        "nombre": "Arpegio Goa",
        "lead": [("arpegio3", {}), ("clasico", {"figura": "ciclo"})],
        "contra": _psy("octavas", "espacio", "descenso"),
        "pulso": [("galope", {}), ("rolling", {})],
        "adorno": [("acido", {})] + _psy("rafaga"),
        "bajo": ("rolling", "offbeat", "fullon"),
    },
    "dialogo": {
        "nombre": "Pregunta y respuesta",
        "lead": _psy("riff", "rafaga", "descenso", "melodia"),
        "contra": [("clasico", {"figura": "pedal"})] + _psy("espacio"),
        "pulso": [("galope", {}), ("rolling", {})],
        "adorno": _psy("octavas"),
        "bajo": ("rolling", "offbeat"),
        "dialogo": True,
    },
}
ROLES_SECUENCIA = ("lead", "contra", "pulso")   # la 4.ª en adelante: adornos
NOMBRES_ROL = {"lead": "lead", "contra": "contrapunto", "pulso": "pulso", "adorno": "adorno", "bajo": "bajo",
               "pads": "colchón", "dialogo": "pregunta y respuesta", "fx": "efectos de fondo", "texturas": "texturas"}
CANDIDATAS = 8
COMPASES = 9   # 1 para entrar + 8 que se miden (frases de 2 y 4 compases)


def ids_de(cfg):
    """Los motores que pueden participar: «sec0», «sec1»… y los motores con seed."""
    return [f"sec{i}" for i in range(len(cfg["secuencia"]))] + list(IDS_MOTORES)


def _uno(r, a, b):
    return round(r.uniform(a, b) * 20) / 20


def _secuencia(s, rol, r, estilo, extra):
    """Ajusta una secuencia a su rol (in situ)."""
    from .generos import POSICION_NECESARIA
    s.update(activa=True, estilo=estilo, ancla="", **extra)
    if rol == "lead":
        s.update(octava=1, densidad=1.0 if r.random() < 0.6 else _uno(r, 0.85, 0.95), complementar=0.0,
                 gate=_uno(r, 0.4, 0.7), posicion=r.choice(("todos", "todos", "offbeat")))
    elif rol == "contra":
        s.update(octava=r.choice((0, 0, 1)), densidad=_uno(r, 0.7, 0.95), complementar=_uno(r, 0.6, 1.0),
                 gate=_uno(r, 0.6, 0.95), posicion="todos", relacion=r.choice(("unisono", "quinta")))
    elif rol == "pulso":
        s.update(octava=0, densidad=_uno(r, 0.6, 0.85), complementar=_uno(r, 0.4, 0.8),
                 gate=_uno(r, 0.25, 0.45), posicion=r.choice(("offbeat", "offbeat", "onbeat")))
    else:   # adorno: pocas notas, arriba, en los huecos
        s.update(octava=r.choice((1, 2)), densidad=_uno(r, 0.4, 0.65), complementar=_uno(r, 0.8, 1.0),
                 gate=_uno(r, 0.3, 0.6), posicion="todos")
    if estilo in POSICION_NECESARIA:
        s["posicion"] = POSICION_NECESARIA[estilo]
    s.update(eco="no", swing=0.0, tresillo=0.0, poli=False, mutacion=_uno(r, 0.0, 0.15))


def candidata(base, seed, motores, k):
    """Una combinación (configuración entera) y su descripción {id: rol}."""
    r = random.Random(f"formacion:{seed}:{k}")
    clave = random.Random(f"formacion:{seed}").choice(sorted(FORMACIONES))   # la formación es de la seed
    f = FORMACIONES[clave]
    cfg = copy.deepcopy(base)
    roles = {}
    secs = [m for m in motores if m.startswith("sec")]
    secs.sort(key=lambda m: int(m[3:]))   # el lead es la primera marcada (toca antes en cada paso: los demás lo escuchan)
    lead_nombre = cfg["secuencia"][int(secs[0][3:])]["nombre"] if secs else ""
    for n, mid in enumerate(secs):
        rol = ROLES_SECUENCIA[n] if n < len(ROLES_SECUENCIA) else "adorno"
        opciones = f.get(rol) or f["contra"]
        estilo, extra = r.choice(opciones)
        s = cfg["secuencia"][int(mid[3:])]
        s["seed"] = f"{seed}-{rol[0].upper()}{n}{k}"
        _secuencia(s, rol, r, estilo, dict(extra))
        s["complementa"] = "" if rol == "lead" else lead_nombre   # calla donde ataca el lead, aunque haya otra antes
        roles[mid] = rol
    if "bajo" in motores:
        cfg["bajo"].update(activo=True, ancla="", estilo=r.choice(f["bajo"]), octava=0, densidad=1.0, swing=0.0,
                           seed=f"{seed}-B{k}", gate=_uno(r, 0.45, 0.75))
        roles["bajo"] = "bajo"
    if "pads" in motores:
        cfg["pads"].update(activo=True, suenan=True)   # los pads suenan como los tienes: la formación no los toca
        roles["pads"] = "pads"
    if "dialogo" in motores:
        cfg["dialogo"].update(activo=True, ancla="", seed=f"{seed}-D{k}", densidad=_uno(r, 0.55, 0.8), espacio=r.choice((1, 2)),
                              forma="entrelazado" if f.get("dialogo") else r.choice(("entrelazado", "turnos")))
        roles["dialogo"] = "dialogo"
    if "fx" in motores:
        cfg["fx"].update(activo=True, ancla="", seed=f"{seed}-X{k}", locura=_uno(r, 0.15, 0.4), fondo=False)
        roles["fx"] = "fx"
    if "texturas" in motores:
        cfg["texturas"].update(activo=True, ancla="", seed=f"{seed}-T{k}", densidad=_uno(r, 0.25, 0.45), largas=_uno(r, 0.6, 0.9))
        roles["texturas"] = "texturas"
    cfg["formacion"] = dict(cfg.get("formacion") or {}, seed=seed, motores=",".join(motores), nombre=f["nombre"],
                            roles=",".join(f"{m}:{r}" for m, r in roles.items()))
    return normalizar(cfg), roles, f["nombre"]


def _salidas(cfg, roles):
    """(salida, canal 0-15) → id del motor, de los que participan."""
    res = {}
    for mid in roles:
        if mid.startswith("sec"):
            s = cfg["secuencia"][int(mid[3:])]
            res[(s["salida"], s["canal"] - 1)] = mid
        elif mid == "dialogo":
            for v in ("llamada", "respuesta"):
                res[(cfg[v]["salida"], cfg[v]["canal"] - 1)] = mid
        else:
            res[(cfg[mid]["salida"], cfg[mid]["canal"] - 1)] = mid
    return res


def tocar(cfg, compases=COMPASES):
    """Las notas que suenan (tick, salida, canal, nota), con todos los disparos sostenidos."""
    from .motor import Motor
    notas = []
    ref = {}
    # La nota larga queda sostenida (como la Circuit que la repite en cada vuelta): sin
    # «nota máxima», que la soltaría a los 4 compases y dejaría un compás mudo en la prueba.
    cfg = dict(cfg, entrada=dict(cfg["entrada"], nota_maxima=0))
    m = Motor(cfg, lambda sal, tipo, canal, n, v: notas.append((ref["m"].tick, sal, canal, n))
              if tipo == "note_on" and v > 0 and "m" in ref else None)
    ref["m"] = m
    m.start()
    for tick in range(compases * 96):
        m.reloj()
        if tick % 96 == 1:
            for c in sorted(m.disparos):
                if m.disparos[c].raiz is None:
                    m.nota_on(c, 41)
    m.stop()
    return notas


DISONANTES = {1, 6, 11}


def puntaje(cfg, roles, notas=None):
    """Más alto = se complementan mejor. Devuelve (puntaje, detalle)."""
    notas = tocar(cfg) if notas is None else notas
    por_salida = _salidas(cfg, roles)
    por_motor = {mid: [] for mid in roles}
    por_paso = {}
    suenan = set()   # quién sonó alguna vez (un colchón ataca una vez y sostiene)
    for t, sal, canal, n in notas:
        mid = por_salida.get((sal, canal))
        if mid is not None:
            suenan.add(mid)
        if mid is None or t < 96:
            continue
        paso = t // 6
        por_motor[mid].append((paso, n))
        por_paso.setdefault(paso, []).append((mid, n))
    medidos = (COMPASES - 1) * 16
    d = {"choques": 0, "disonancias": 0.0, "pisadas": 0.0, "registro": 0, "densidad": 0.0, "mudos": 0}
    for paso, lista in por_paso.items():
        fuerte = 2.0 if paso % 4 == 0 else 1.0
        for i in range(len(lista)):
            for j in range(i + 1, len(lista)):
                (a, na), (b, nb) = lista[i], lista[j]
                if a == b:
                    continue
                if abs(na - nb) <= 4 and "pads" not in (a, b):
                    d["choques"] += 1
                if abs(na - nb) % 12 in DISONANTES:
                    d["disonancias"] += fuerte
    lead = next((m for m, rol in roles.items() if rol == "lead"), None)
    if lead and por_motor[lead]:
        ataques = {p for p, _ in por_motor[lead]}
        for mid, rol in roles.items():
            if rol in ("contra", "pulso", "adorno", "dialogo") and por_motor[mid]:
                d["pisadas"] += sum(1 for p, _ in por_motor[mid] if p in ataques) / len(por_motor[mid])
    centros = {}
    for mid, lista in por_motor.items():
        if lista and mid not in ("pads", "fx"):
            alturas = sorted(n for _, n in lista)
            centros[mid] = alturas[len(alturas) // 2]
    ids = sorted(centros)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            if abs(centros[ids[i]] - centros[ids[j]]) < 5:
                d["registro"] += 1
    promedio = sum(len(v) for v in por_paso.values()) / medidos
    d["densidad"] = round(max(0.0, promedio - 2.2) + max(0.0, 0.6 - promedio), 3)
    sostenidos = ("pads", "texturas", "fx")   # pocas notas largas: basta con que suenen
    for mid, lista in por_motor.items():
        if (mid not in suenan) if mid in sostenidos else len(lista) < COMPASES - 1:
            d["mudos"] += 1
    total = (d["choques"] * 1.0 + d["disonancias"] * 0.6 + d["pisadas"] * 12 + d["registro"] * 6
             + d["densidad"] * 20 + d["mudos"] * 40)
    return round(-total / max(1, (COMPASES - 1)), 2), d


def armar(base, seed, motores):
    """La mejor combinación para esa seed: (cfg, roles, nombre, puntaje, detalle)."""
    validos = [m for m in motores if m in ids_de(base)]
    if not validos:
        raise ValueError("Marca al menos un motor para la formación")
    mejor = None
    for k in range(CANDIDATAS):
        cfg, roles, nombre = candidata(base, seed, validos, k)
        p, d = puntaje(cfg, roles)
        if mejor is None or p > mejor[3]:
            mejor = (cfg, roles, nombre, p, d)
    return mejor


def describir(roles, cfg):
    """Para la app: «lead · arpegio 3», «contrapunto · notas largas»…"""
    res = []
    for mid, rol in roles.items():
        if mid.startswith("sec"):
            s = cfg["secuencia"][int(mid[3:])]
            fig = f" {s['figura']}" if s["estilo"] in ("clasico", "psytrance") else ""
            res.append({"id": mid, "nombre": s["nombre"], "rol": NOMBRES_ROL[rol], "que": s["estilo"] + fig})
        else:
            que = cfg["bajo"]["estilo"] if mid == "bajo" else ""
            res.append({"id": mid, "nombre": anclas.NOMBRES.get(mid, mid), "rol": NOMBRES_ROL[rol], "que": que})
    return res


# --- Intensidad: la misma formación de la intro al clímax ---
# La seed fija roles, estilos y seeds; la intensidad (0-1) solo decide cuánto se abre:
# quién entra, densidad, espacio, largo de nota, acentos, mutación, octava del lead, el bajo
# (de notas largas a su estilo) y los pads (de colchón quieto a golpes en el clímax).
ENTRA = {"contra": 0.0, "lead": 0.4, "pulso": 0.6, "adorno": 0.85, "bajo": 0.25, "pads": 0.0,
         "dialogo": 0.5, "fx": 0.2, "texturas": 0.0}
BAJO_TRANQUILO = ("sub", "dub", "zenon")


def _mezcla(a, b, x):
    return round((a + (b - a) * x) * 20) / 20


def con_intensidad(cfg, roles, x, seed=""):
    """La formación armada (`cfg`, en el clímax) a intensidad `x` (0 = intro, 1 = clímax)."""
    x = max(0.0, min(1.0, float(x)))
    c = copy.deepcopy(cfg)
    r = random.Random(f"formacion:{seed}:intensidad")
    bajo_calmo = r.choice(BAJO_TRANQUILO)
    for mid, rol in roles.items():
        suena = x >= ENTRA.get(rol, 0.0)
        if mid.startswith("sec"):
            s = c["secuencia"][int(mid[3:])]
            s["activa"] = suena
            s["densidad"] = max(0.3, _mezcla(s["densidad"] * 0.55, s["densidad"], x))
            if rol != "lead":
                s["complementar"] = min(1.0, _mezcla(1.0, s["complementar"], x))
            s["gate"] = _mezcla(min(0.95, s["gate"] + 0.25), s["gate"], x)
            s["acentos"] = _mezcla(0.0, 0.6, x)
            s["mutacion"] = _mezcla(0.0, max(s["mutacion"], 0.25), x)
            if rol == "lead":
                s["octava"] = s["octava"] if x >= 0.8 else s["octava"] - 1
        elif mid == "bajo":
            c["bajo"]["activo"] = suena
            if x < 0.5:
                c["bajo"]["estilo"] = bajo_calmo
            c["bajo"]["densidad"] = _mezcla(0.7, 1.0, x)
            c["bajo"]["fantasmas"] = _mezcla(0.0, 0.3, x)
        elif mid == "pads":
            pass   # los pads no cambian
        else:
            c[mid]["activo"] = suena
            if mid == "fx":
                c["fx"]["locura"] = _mezcla(0.1, c["fx"]["locura"], x)
            if mid == "dialogo":
                c["dialogo"]["densidad"] = _mezcla(0.5, c["dialogo"]["densidad"], x)
    if x >= CLIMAX:
        _climax(c, roles, (x - CLIMAX) / (1 - CLIMAX))
    c["formacion"] = dict(c["formacion"], intensidad=round(x, 2))
    return normalizar(c)


CLIMAX = 0.9   # desde aquí, todo a fondo


def _climax(c, roles, y):
    """El clímax: todas las voces a fondo, menos espacio entre ellas, más acentos y fuerza; el
    lead con un eco de 3/16 que empuja; el bajo full-on; los pads en golpes. `y` 0-1 dentro del clímax."""
    for mid, rol in roles.items():
        if mid.startswith("sec"):
            s = c["secuencia"][int(mid[3:])]
            s["densidad"] = 1.0
            s["acentos"] = _mezcla(0.6, 0.85, y)
            s["velocidad"] = min(127, s.get("velocidad", 100) + 14)
            s["gate"] = min(s["gate"], 0.55)   # más corto: más golpe
            if rol != "lead":
                # En el clímax ya no hay espacio que cuidar: el pulso empuja en todas las
                # semicorcheas y el contrapunto cede poco.
                from .generos import POSICION_NECESARIA
                s["complementar"] = 0.0 if rol in ("pulso", "adorno") else min(s["complementar"], _mezcla(0.35, 0.15, y))
                if s["estilo"] not in POSICION_NECESARIA:
                    s["posicion"] = "todos"
            else:
                s.update(eco="3/16", eco_huecos=True, eco_repeticiones=1, eco_caida=0.5)
        elif mid == "bajo":
            c["bajo"].update(estilo="fullon", densidad=1.0, acentos=0.5, velocidad=min(127, c["bajo"]["velocidad"] + 10))
        elif mid == "fx":
            c["fx"]["locura"] = max(c["fx"]["locura"], 0.5)


# --- Evolución por partes: cada parte suma un elemento y trae una novedad ---
# Con partes largas (16 compases), crecer de a poco no se nota: cada parte tiene que sumar algo
# claro. Los elementos entran enteros (con su carácter), en este orden; en la intro, dos. En
# cada parte, además, algo de lo que ya sonaba cambia (NOVEDADES), y a mitad de la parte lo
# recién entrado crece (más densidad y acentos). La última parte es el clímax: todo a fondo.
ORDEN_ENTRADA = ("pads", "lead", "bajo", "contra", "pulso", "adorno", "dialogo", "texturas", "fx")
LEAD_DENSIDAD = (0.25, 0.4, 0.55, 0.7, 0.85)   # el lead desde la intro, con muy pocas notas, y creciendo


def _entradas(roles, partes):
    """{id: parte en que entra}: dos en la intro y después uno o más por parte, hasta la anterior al clímax."""
    orden = [mid for rol in ORDEN_ENTRADA for mid, r in sorted(roles.items(), key=lambda x: x[0]) if r == rol]
    if not orden:
        return {}
    huecos = max(1, partes - 1)   # el clímax no suma: pone todo a fondo
    res, i = {}, 0
    for parte in range(huecos):
        cuantos = 2 if parte == 0 else 1
        restantes_partes = huecos - parte
        cuantos = max(cuantos, -(-(len(orden) - i) // restantes_partes)) if restantes_partes else len(orden) - i
        for mid in orden[i:i + cuantos]:
            res[mid] = parte
        i += cuantos
    for mid in orden[i:]:
        res[mid] = partes - 1
    return res


def _novedades(roles):
    """Cambios en las secuencias que ya suenan, uno por parte (los pads no cambian)."""
    por_rol = {rol: mid for mid, rol in roles.items()}
    lista = []
    if "lead" in por_rol:
        lista.append((por_rol["lead"], "suma eco de 3/16", lambda c, s: s.update(eco="3/16", eco_huecos=True, eco_repeticiones=1, eco_caida=0.5)))
    if "contra" in por_rol:
        lista.append((por_rol["contra"], "sube una octava", lambda c, s: s.update(octava=s["octava"] + 1)))
    if "lead" in por_rol:
        lista.append((por_rol["lead"], "más acentos y muta", lambda c, s: s.update(acentos=max(s["acentos"], 0.55), mutacion=max(s["mutacion"], 0.2))))
    if "pulso" in por_rol:
        lista.append((por_rol["pulso"], "suena en todas las semicorcheas", lambda c, s: s.update(posicion="todos", complementar=min(s["complementar"], 0.3))))
    if "bajo" in por_rol:
        lista.append((por_rol["bajo"], "suma fantasmas y remates", lambda c, s: s.update(fantasmas=0.25, remates=True, fusas=0.3, acentos=max(s["acentos"], 0.4))))
    return lista


def evolucion(cfg, roles, partes, seed=""):
    """La formación (`cfg`, armada en el clímax) en `partes` partes: [(cfg 1.ª mitad, cfg 2.ª mitad,
    texto)]. Cada parte suma lo que entra en ella, trae una novedad y a mitad crece."""
    partes = max(2, int(partes))
    entra = _entradas(roles, partes)
    novedades = _novedades(roles)
    hechas, res = [], []
    for p in range(partes):
        x = p / (partes - 1)
        if p == partes - 1:
            final = con_intensidad(cfg, roles, 1.0, seed)
            res.append((final, final, "Clímax: todo a fondo"))
            break
        c = con_intensidad(cfg, roles, max(0.5, x), seed)   # densidades y espacio según avanza
        nuevos = [mid for mid, q in entra.items() if q == p]
        # Quién suena: lo que ya entró; entra entero (no a media densidad).
        for mid, rol in roles.items():
            suena = entra.get(mid, partes) <= p
            if mid.startswith("sec"):
                s = c["secuencia"][int(mid[3:])]
                s["activa"] = suena
                if rol == "lead":
                    s["octava"] = cfg["secuencia"][int(mid[3:])]["octava"] - 1   # el lead sube recién en el clímax
                    s["densidad"] = LEAD_DENSIDAD[min(p, len(LEAD_DENSIDAD) - 1)]   # pocas notas al inicio, crece
            elif mid in c and "activo" in c[mid]:
                c[mid]["activo"] = suena
        if "bajo" in roles:
            c["bajo"].update(estilo=cfg["bajo"]["estilo"], densidad=1.0)   # entra con su estilo: que se escuche
        # Novedad: algo de lo que ya sonaba (desde la 3.ª parte), acumulando las de antes.
        texto_nov = ""
        candidatas = [n for n in novedades if entra.get(n[0], partes) < p and n not in hechas]
        if p >= 1 and candidatas:
            hechas.append(candidatas[0])
            texto_nov = f"{candidatas[0][0]} {candidatas[0][1]}"
        for mid, _, f in hechas:
            f(c, c["secuencia"][int(mid[3:])] if mid.startswith("sec") else c[mid])
        a = normalizar(c)
        # A mitad: lo recién entrado crece.
        b = copy.deepcopy(a)
        for mid, rol in roles.items():   # el lead también crece a mitad de cada parte
            if rol == "lead" and mid.startswith("sec") and mid not in nuevos:
                ls = b["secuencia"][int(mid[3:])]
                ls["densidad"] = min(1.0, ls["densidad"] + 0.08)
        for mid in nuevos:
            if mid.startswith("sec") and roles[mid] == "lead":
                continue   # el lead entra escaso: su crecimiento es parte a parte
            if mid.startswith("sec"):
                s = b["secuencia"][int(mid[3:])]
                s.update(densidad=1.0, acentos=max(s["acentos"], 0.5), complementar=max(0.0, s["complementar"] - 0.25))
            elif mid == "bajo":
                b["bajo"].update(densidad=1.0, fantasmas=0.2)
        texto = f"Entra {', '.join(nuevos) or 'nada'}" + (f" · novedad: {texto_nov}" if texto_nov else "")
        res.append((a, normalizar(b), texto))
    return res
