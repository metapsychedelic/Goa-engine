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
FORMACIONES = {
    "arpegio": {
        "nombre": "Arpegio protagonista",
        "lead": [("arpegio3", {}), ("rolling", {}), ("clasico", {"figura": "ciclo"}), ("psytrance", {"figura": "piano"})],
        "contra": [("largas", {}), ("psytrance", {"figura": "espacio"}), ("ambient", {})],
        "pulso": [("euclidiano", {}), ("psytrance", {"figura": "pulsos"})],
        "bajo": ("rolling", "offbeat", "fullon"),
        "pads": {"textura": "acordes", "pulso": 0},
    },
    "riff": {
        "nombre": "Riff Goa",
        "lead": [("clasico", {"figura": "pedal"}), ("clasico", {"figura": "acordes"}), ("psytrance", {"figura": "riff"}), ("psytrance", {"figura": "descenso"}), ("psytrance", {"figura": "puntillo"})],
        "contra": [("psytrance", {"figura": "espacio"}), ("psytrance", {"figura": "mantra"}), ("largas", {})],
        "pulso": [("galope", {}), ("euclidiano", {})],
        "bajo": ("offbeat", "galope", "rolling"),
        "pads": {"textura": "acordes", "pulso": 3, "ritmo": "stabs"},
    },
    "acido": {
        "nombre": "Ácido",
        "lead": [("acido", {})],
        "contra": [("euclidiano", {}), ("largas", {}), ("psytrance", {"figura": "octavas"})],
        "pulso": [("psy_chill", {}), ("galope", {})],
        "bajo": ("rolling", "sincopado", "fullon"),
        "pads": {"textura": "nota", "pulso": 0},
    },
    "hipnotico": {
        "nombre": "Hipnótico",
        "lead": [("marbles", {}), ("psy_chill", {}), ("psytrance", {"figura": "mantra"})],
        "contra": [("ambient", {}), ("largas", {})],
        "pulso": [("euclidiano", {}), ("psytrance", {"figura": "pulsos"})],
        "bajo": ("zenon", "dub", "sub", "rolling"),
        "pads": {"textura": "acordes", "pulso": 0},
    },
    "dialogo": {
        "nombre": "Pregunta y respuesta",
        "lead": [("psytrance", {"figura": f}) for f in ("riff", "rafaga", "descenso", "melodia") if f in anclas.FIGURAS_PSY_SEED] or [("rolling", {})],
        "contra": [("largas", {}), ("ambient", {})],
        "pulso": [("euclidiano", {})],
        "bajo": ("rolling", "zenon", "offbeat"),
        "pads": {"textura": "acordes", "pulso": 0},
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
        lead_denso = bool(secs) and cfg["secuencia"][int(secs[0][3:])]["estilo"] in ("arpegio3", "rolling", "acido", "galope", "clasico")
        cfg["pads"].update(activo=True, suenan=True, ancla="", seed=f"{seed}-P{k}", voces=r.choice((3, 4)), octava=0, **f["pads"])
        if lead_denso:
            cfg["pads"].update(pulso=0, ritmo="euclides")   # con un lead denso, el colchón queda quieto (sin stabs)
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
