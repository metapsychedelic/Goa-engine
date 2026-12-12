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

IDS_MOTORES = ("bajo", "pads", "dialogo", "fx", "texturas", "armonia")   # «armonia»: la escala del tema

# Formaciones: qué puede tocar cada rol (estilo y ajustes de figura). El primero de la lista
# de cada rol no es más probable: la seed elige entre todos.
def _psy(*figuras):
    return [("psytrance", {"figura": f}) for f in figuras if f in anclas.FIGURAS_PSY_SEED]


# Caracteres de tema: cada seed elige uno y con él la receta completa. Solo Psy/Goa (riffs y
# figuras de Goa clásico y psytrance, ácido, arpegios, rolling, galope). Los pads no son parte
# de la formación: suenan como tú los tienes.
#   escalas      la escala del tema (si «Escala del tema» participa)
#   caracter     el carácter melódico de las secuencias (generador.CARACTERES)
#   intro        con quién entra el lead en la intro (además de los pads)
#   orden        en qué orden entran los demás (la seed puede cambiar dos vecinos)
#   novedades    las novedades que prefiere, en orden de preferencia (la seed las baraja un poco)
#   lead_max     cuánto llega a llenar el lead (Oscuro minimal no llena nunca)
#   lead_pos     dónde cae el lead respecto del bombo
#   respiro      probabilidad de un respiro (sin bajo ni pulso) antes del clímax
#   climax       «pared» (todo a fondo) o «contenido» (fuerte pero con espacio)
FORMACIONES = {
    "fullon": {
        "nombre": "Full-on", "gancho": [("acido", {})] + _psy("rafaga", "riff"), "escalas": ("frigio_dominante", "frigio"), "caracter": "fullon",
        "lead": _psy("riff", "rafaga", "puntillo") + [("acido", {})],
        "contra": _psy("octavas", "descenso"), "pulso": [("rolling", {}), ("galope", {})] + _psy("puntillo"), "adorno": _psy("rafaga", "octavas"),
        "bajo": ("fullon", "rolling"), "intro": "bajo", "orden": ("pulso", "contra", "adorno", "dialogo", "texturas", "fx"),
        "novedades": ("pulso_todos", "lead_acentos", "eco_lead", "contra_octava", "bajo_fantasmas", "adorno_octava"),
        "lead_max": 1.0, "lead_pos": ("todos",), "respiro": 0.3, "climax": "pared",
    },
    "oscuro": {
        "nombre": "Oscuro minimal", "gancho": _psy("octavas", "puntillo"), "escalas": ("frigio",), "caracter": "dark",
        "lead": _psy("espacio", "octavas", "puntillo", "riff"),
        "contra": [("clasico", {"figura": "pedal", "registro": 1})] + _psy("octavas"), "pulso": [("galope", {}), ("euclidiano", {})], "adorno": _psy("espacio", "mantra"),
        "bajo": ("offbeat", "zenon"), "intro": "contra", "orden": ("bajo", "pulso", "adorno", "dialogo", "texturas", "fx"),
        "novedades": ("contra_offbeat", "eco_lead_8", "bajo_fantasmas", "lead_variar", "pulso_acentos"),
        "lead_max": 0.65, "lead_pos": ("offbeat", "desplazado"), "respiro": 0.2, "climax": "contenido",
    },
    "goa": {
        "nombre": "Goa melódico", "gancho": [("clasico", {"figura": "acordes"}), ("clasico", {"figura": "ciclo"})], "escalas": ("menor_armonica", "frigio_dominante"), "caracter": "goa",
        "lead": [("clasico", {"figura": "acordes"}), ("clasico", {"figura": "ciclo"})] + _psy("melodia"),
        "contra": _psy("descenso", "octavas") + [("clasico", {"figura": "pedal"})], "pulso": [("rolling", {}), ("galope", {})],
        "adorno": _psy("rafaga") + [("arpegio3", {})],
        "bajo": ("rolling", "offbeat"), "intro": "contra", "orden": ("bajo", "pulso", "adorno", "dialogo", "texturas", "fx"),
        "novedades": ("contra_octava", "lead_variar", "eco_lead", "lead_acentos", "pulso_todos", "adorno_octava"),
        "lead_max": 1.0, "lead_pos": ("todos",), "respiro": 0.8, "climax": "pared",
    },
    "oriental": {
        "nombre": "Oriental", "gancho": _psy("melodia", "rafaga"), "escalas": ("hungara_menor", "doble_armonica", "frigio_dominante"), "caracter": "goa",
        "lead": _psy("melodia", "riff", "descenso"), "contra": _psy("octavas", "espacio"), "pulso": [("galope", {}), ("rolling", {}), ("euclidiano", {})],
        "adorno": _psy("octavas", "rafaga"),
        "bajo": ("galope", "rolling"), "intro": "pulso", "orden": ("bajo", "contra", "adorno", "dialogo", "texturas", "fx"),
        "novedades": ("lead_deslices", "contra_octava", "eco_lead_8", "lead_acentos", "bajo_fantasmas"),
        "lead_max": 0.9, "lead_pos": ("todos", "offbeat"), "respiro": 0.6, "climax": "pared", "deslices": 0.3,
    },
    "acido": {
        "nombre": "Ácido", "gancho": [("acido", {})], "escalas": ("frigio", "menor"), "caracter": "dark",
        "lead": [("acido", {})], "contra": [("clasico", {"figura": "pedal"})] + _psy("espacio", "octavas"),
        "pulso": [("rolling", {}), ("galope", {})], "adorno": [("acido", {})] + _psy("rafaga"),
        "bajo": ("rolling", "sincopado"), "intro": "bajo", "orden": ("contra", "pulso", "adorno", "dialogo", "texturas", "fx"),
        "novedades": ("lead_muta", "lead_acentos", "eco_lead", "pulso_todos", "contra_offbeat", "bajo_fantasmas"),
        "lead_max": 1.0, "lead_pos": ("offbeat", "todos"), "respiro": 0.4, "climax": "pared",
    },
    "progresivo": {
        "nombre": "Psy progresivo", "gancho": [("arpegio3", {})] + _psy("riff"), "escalas": ("menor", "dorico"), "caracter": "progresivo",
        "lead": [("arpegio3", {})] + _psy("puntillo", "octavas"), "contra": _psy("espacio", "descenso"),
        "pulso": [("galope", {}), ("euclidiano", {})] + _psy("puntillo"), "adorno": _psy("octavas") + [("arpegio3", {})],
        "bajo": ("saltado", "trote", "offbeat"), "intro": "pulso", "orden": ("bajo", "contra", "adorno", "dialogo", "texturas", "fx"),
        "novedades": ("contra_offbeat", "lead_variar", "eco_lead_8", "pulso_acentos", "adorno_octava"),
        "lead_max": 0.85, "lead_pos": ("offbeat", "todos"), "respiro": 0.5, "climax": "contenido",
    },
}
ROLES_SECUENCIA = ("lead", "contra", "pulso", "climax")   # la 4.ª es el gancho del clímax; la 5.ª en adelante, adornos
NOMBRES_ROL = {"lead": "lead", "contra": "contrapunto", "pulso": "pulso", "climax": "gancho del clímax", "adorno": "adorno", "canto": "canto (notas largas)", "bajo": "bajo",
               "pads": "colchón", "dialogo": "pregunta y respuesta", "fx": "efectos de fondo", "texturas": "texturas"}
CANDIDATAS = 8
COMPASES = 9   # 1 para entrar + 8 que se miden (frases de 2 y 4 compases)


def ids_de(cfg):
    """Los motores que pueden participar: «sec0», «sec1»… y los motores con seed."""
    return [f"sec{i}" for i in range(len(cfg["secuencia"]))] + list(IDS_MOTORES)


def clave_de(seed, estilo=""):
    """El estilo (carácter) del tema: el elegido o, si no hay, el que sortea la seed."""
    return estilo if estilo in FORMACIONES else random.Random(f"formacion:{seed}").choice(sorted(FORMACIONES))


def de_la_seed(seed, estilo=""):
    """El carácter del tema que corresponde a una seed (o el estilo elegido)."""
    return FORMACIONES[clave_de(seed, estilo)]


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
    elif rol == "climax":   # el gancho del clímax: protagonista, arriba
        s.update(octava=2 if estilo in ("acido", "arpegio3") else 1, densidad=1.0, complementar=0.0,
                 gate=_uno(r, 0.35, 0.6), posicion="todos", acentos=_uno(r, 0.5, 0.8))
    elif rol == "canto":   # melodía de notas largas, cantada, sobre el riff (la elige el usuario)
        s.update(octava=1, densidad=_uno(r, 0.6, 0.8), complementar=0.0, complementa="", gate=0.95,
                 posicion="todos", slide=_uno(r, 0.2, 0.4), frase=4, remate=0.7)
    else:   # adorno: pocas notas, arriba, en los huecos
        s.update(octava=r.choice((1, 2)), densidad=_uno(r, 0.4, 0.65), complementar=_uno(r, 0.8, 1.0),
                 gate=_uno(r, 0.3, 0.6), posicion="todos")
    if estilo in POSICION_NECESARIA:
        s["posicion"] = POSICION_NECESARIA[estilo]
    s.update(eco="no", swing=0.0, tresillo=0.0, poli=False, mutacion=_uno(r, 0.0, 0.15))


def candidata(base, seed, motores, k, estilo="", fijos=None):
    """Una combinación (configuración entera) y su descripción {id: rol}."""
    r = random.Random(f"formacion:{seed}:{k}")
    clave = clave_de(seed, estilo)   # la formación es de la seed (o la elegida)
    f = FORMACIONES[clave]
    cfg = copy.deepcopy(base)
    roles = {}
    secs = [m for m in motores if m.startswith("sec")]
    secs.sort(key=lambda m: int(m[3:]))   # el lead es la primera marcada (toca antes en cada paso: los demás lo escuchan)
    # roles fijos (los elige el usuario): esos se respetan; el resto toma los que quedan, en orden
    fijos = {m: r for m, r in (fijos or {}).items() if m in secs and r in ROLES_SECUENCIA + ("adorno", "canto")}
    libres = [x for x in ROLES_SECUENCIA if x not in fijos.values()]
    rol_de = {}
    for mid in secs:
        if mid in fijos:
            rol_de[mid] = fijos[mid]
        else:
            rol_de[mid] = libres.pop(0) if libres else "adorno"
    con_lead = [m for m in secs if rol_de[m] == "lead"]
    lead_nombre = cfg["secuencia"][int((con_lead or secs)[0][3:])]["nombre"] if secs else ""
    tema = random.Random(f"formacion:{seed}:tema")   # lo que es del tema (igual en todas las candidatas)
    if "armonia" in motores:
        cfg["musica"]["escala"] = tema.choice(f["escalas"])
        roles["armonia"] = "armonia"
    pos_lead = tema.choice(f["lead_pos"])
    for n, mid in enumerate(secs):
        rol = rol_de[mid]
        opciones = [("psy_chill", {"pulso": 4, "largas": 1.0})] if rol == "canto" else (f.get("gancho" if rol == "climax" else rol) or f["contra"])
        estilo, extra = r.choice(opciones)
        s = cfg["secuencia"][int(mid[3:])]
        s["seed"] = f"{seed}-{rol[0].upper()}{n}{k}"
        _secuencia(s, rol, r, estilo, dict(extra))
        s["caracter"] = f["caracter"]
        if rol == "adorno" and s.get("figura") == "mantra":
            s["octava"] = max(s["octava"], 2)   # el dron, arriba: abajo se oye como un zumbido
        if rol in ("contra", "pulso", "adorno"):
            s["corrimiento"] = r.choice((0, 0, 1, 2, 3))   # el mismo patrón, corrido por semicorcheas: otro groove
        if rol == "lead":
            from .generos import POSICION_NECESARIA
            if estilo not in POSICION_NECESARIA:
                s["posicion"] = pos_lead
            s["deslices"] = f.get("deslices", 0.0)
        s["complementa"] = "" if rol in ("lead", "canto") else lead_nombre   # calla donde ataca el lead, aunque haya otra antes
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
                            roles=",".join(f"{m}:{r}" for m, r in roles.items() if m != "armonia"))
    roles.pop("armonia", None)
    return normalizar(cfg), roles, f["nombre"]


def instrumentos(cfg, mid):
    """Los (salida, canal 1-16) por los que toca un motor (el diálogo toca por dos)."""
    if mid.startswith("sec"):
        x = cfg["secuencia"][int(mid[3:])]
        return [(x["salida"], x["canal"])]
    if mid == "dialogo":
        return [(cfg[v]["salida"], cfg[v]["canal"]) for v in ("llamada", "respuesta")]
    x = cfg.get(mid) or {}
    return [(x["salida"], x["canal"])] if "salida" in x and "canal" in x else []


def _activo(cfg, mid):
    if mid.startswith("sec"):
        return bool(cfg["secuencia"][int(mid[3:])].get("activa"))
    return bool((cfg.get(mid) or {}).get("activo"))


def compartidos(cfg, roles, activos=None):
    """Pares de motores que tocan por el mismo sinte y canal: se cortan las notas (un sinte
    monofónico solo da una a la vez) y se pisan. [(a, b)]"""
    ids = sorted(roles if activos is None else activos)
    res = []
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            if set(instrumentos(cfg, ids[i])) & set(instrumentos(cfg, ids[j])):
                res.append((ids[i], ids[j]))
    return res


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
    d["compartidos"] = len(compartidos(cfg, roles, [m for m in roles if _activo(cfg, m)]))
    total = (d["choques"] * 1.0 + d["disonancias"] * 0.6 + d["pisadas"] * 12 + d["registro"] * 6
             + d["densidad"] * 20 + d["mudos"] * 40 + d["compartidos"] * 60)
    return round(-total / max(1, (COMPASES - 1)), 2), d


def armar(base, seed, motores, estilo="", fijos=None):
    """La mejor combinación para esa seed: (cfg, roles, nombre, puntaje, detalle)."""
    validos = [m for m in motores if m in ids_de(base)]
    if not validos:
        raise ValueError("Marca al menos un motor para la formación")
    mejor = None
    for k in range(CANDIDATAS):
        cfg, roles, nombre = candidata(base, seed, validos, k, estilo, fijos)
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
ENTRA = {"contra": 0.0, "lead": 0.4, "pulso": 0.6, "adorno": 0.85, "climax": 0.9, "bajo": 0.25, "pads": 0.0,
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
    hay_gancho = "climax" in roles.values()
    for mid, rol in roles.items():
        if mid.startswith("sec"):
            s = c["secuencia"][int(mid[3:])]
            if rol == "climax":   # el gancho: protagonista, con eco que empuja
                s.update(densidad=1.0, complementar=0.0, acentos=_mezcla(0.6, 0.85, y), activa=True,
                         velocidad=min(127, s.get("velocidad", 100) + 14), eco="3/16", eco_huecos=True, eco_repeticiones=1, eco_caida=0.5)
                continue
            if rol == "lead" and hay_gancho:   # con gancho, el lead da un paso atrás
                s.update(densidad=0.8, acentos=0.4, eco="no")
                continue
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
            c["bajo"].update(densidad=1.0, acentos=0.5, velocidad=min(127, c["bajo"]["velocidad"] + 10))   # con su estilo
        elif mid == "fx":
            c["fx"]["locura"] = max(c["fx"]["locura"], 0.5)


# --- Evolución por partes: cada parte suma un elemento y trae una novedad ---
# Con partes largas (16 compases), crecer de a poco no se nota: cada parte tiene que sumar algo
# claro. Lo que entra, en qué orden, qué novedades trae, si hay un respiro antes del clímax y
# cómo es el clímax lo decide el carácter del tema (FORMACIONES), así cada tema es distinto.
# Siempre: los pads y el lead (con muy pocas notas) desde la intro, y a mitad de cada parte lo
# recién entrado crece. Los pads no cambian nunca.
# El lead desde la intro, con pocas notas, y creciendo. La densidad del motor no es lineal
# (0,4 deja ~8 % de las notas, 0,7 la mitad): por eso empieza en 0,62 y nunca baja de 0,6.
LEAD_DENSIDAD = (0.62, 0.7, 0.78, 0.86, 0.94)
FIGURAS_ESCASAS = ("espacio", "octavas", "pulsos", "mantra")   # ya dejan mucho aire: no se adelgazan más


def _entradas(roles, partes, f, seed):
    """{id: parte en que entra}: en la intro pads, lead y quien diga el carácter; después, uno o
    más por parte en el orden del carácter (la seed puede cambiar dos vecinos)."""
    por_rol = {}
    for mid, rol in sorted(roles.items()):
        por_rol.setdefault(rol, []).append(mid)
    intro = por_rol.get("pads", []) + por_rol.get("lead", []) + por_rol.get(f["intro"], [])
    orden_roles = [r for r in ("contra", "bajo", "pulso", "adorno", "dialogo", "texturas", "fx") if r != f["intro"]]
    orden_roles.sort(key=lambda r: f["orden"].index(r) if r in f["orden"] else 99)
    rng = random.Random(f"formacion:{seed}:orden")
    if len(orden_roles) > 2 and rng.random() < 0.5:
        i = rng.randrange(len(orden_roles) - 1)
        orden_roles[i], orden_roles[i + 1] = orden_roles[i + 1], orden_roles[i]
    resto = [mid for r in orden_roles for mid in por_rol.get(r, [])]
    res = {mid: 0 for mid in intro}
    huecos = max(1, partes - 2)   # partes 2…(anterior al clímax)
    i = 0
    for parte in range(1, partes - 1):
        cuantos = -(-(len(resto) - i) // max(1, huecos - (parte - 1)))
        for mid in resto[i:i + cuantos]:
            res[mid] = parte
        i += cuantos
    for mid in resto[i:]:
        res[mid] = partes - 1
    for mid in por_rol.get("climax", []):
        res[mid] = max(1, partes - 2)   # el gancho asoma antes del clímax (respiro o rise: ver evolucion)
    return res


NOVEDADES = {
    "eco_lead": ("lead", "suma eco de 3/16", lambda s: s.update(eco="3/16", eco_huecos=True, eco_repeticiones=1, eco_caida=0.5)),
    "eco_lead_8": ("lead", "suma eco de corchea", lambda s: s.update(eco="1/8", eco_huecos=True, eco_repeticiones=1, eco_caida=0.45)),
    "lead_acentos": ("lead", "más acentos y muta", lambda s: s.update(acentos=max(s["acentos"], 0.55), mutacion=max(s["mutacion"], 0.2))),
    "lead_muta": ("lead", "muta fuerte y con slides", lambda s: s.update(mutacion=0.35, slide=0.3, acentos=max(s["acentos"], 0.5))),
    "lead_variar": ("lead", "cambia la respuesta de la frase", lambda s: s.update(variar=0.6, remate=0.8)),
    "lead_deslices": ("lead", "suma deslices orientales", lambda s: s.update(deslices=0.45, slide=0.2)),
    "contra_octava": ("contra", "sube una octava", lambda s: s.update(octava=s["octava"] + 1)),
    "contra_offbeat": ("contra", "pasa a contratiempo", lambda s: s.update(posicion="offbeat")),
    "pulso_todos": ("pulso", "suena en todas las semicorcheas", lambda s: s.update(posicion="todos", complementar=min(s["complementar"], 0.3))),
    "pulso_acentos": ("pulso", "marca acentos", lambda s: s.update(acentos=0.6)),
    "adorno_octava": ("adorno", "sube una octava", lambda s: s.update(octava=s["octava"] + 1)),
    "bajo_fantasmas": ("bajo", "suma fantasmas y remates", lambda s: s.update(fantasmas=0.25, remates=True, fusas=0.3, acentos=max(s["acentos"], 0.4))),
}


def _novedades(roles, f, seed):
    """Las novedades del carácter que aplican, en su orden de preferencia (la seed lo baraja un poco)."""
    por_rol = {rol: mid for mid, rol in roles.items()}
    lista = [(por_rol[NOVEDADES[n][0]], NOVEDADES[n][1], NOVEDADES[n][2]) for n in f["novedades"] if NOVEDADES[n][0] in por_rol]
    rng = random.Random(f"formacion:{seed}:novedades")
    for _ in range(2):
        if len(lista) > 2:
            i = rng.randrange(len(lista) - 1)
            lista[i], lista[i + 1] = lista[i + 1], lista[i]
    return lista


def _filtro_entra(s, largo):
    """El sinte entra con el filtro cerrado y lo abre a lo largo de su parte (LFO «sube» del largo
    de la parte, en fase con el compás): termina de abrir en el fill o rise del final."""
    s.update(lfo=True, lfo_forma="sube", lfo_compases=float(largo), lfo_cc=s["cc_filtro"], lfo_min=55, lfo_max=s["filtro_reposo"])   # 55: se oye el sinte, apagado (no solo el grave)


def _filtro_abierto(s):
    s["lfo"] = False   # ya abrió: queda en reposo (abierto)


def evolucion(cfg, roles, partes, seed="", largo=16, filtro=False, variante="", estilo=""):
    """La formación (`cfg`, armada en el clímax) en `partes` partes de `largo` compases:
    [(cfg 1.ª mitad, cfg 2.ª mitad, texto)]. Cada parte suma lo que entra en ella y trae una
    novedad; a mitad, lo nuevo crece. Con `filtro` (opcional), lo que entra lo hace con el filtro
    cerrado que se abre durante su parte."""
    partes = max(2, int(partes))
    f = de_la_seed(seed, estilo)   # el carácter es del tema; `variante` (p. ej. el 2.º arco) cambia el orden y las novedades
    entra = _entradas(roles, partes, f, seed + variante)
    novedades = _novedades(roles, f, seed + variante)
    respiro = partes >= 4 and random.Random(f"formacion:{seed}{variante}:respiro").random() < f["respiro"]
    hechas, res = [], []
    for p in range(partes):
        x = p / (partes - 1)
        if p == partes - 1:
            if f["climax"] == "pared":
                final = con_intensidad(cfg, roles, 1.0, seed)
                res.append((final, final, "Clímax: todo a fondo"))
            else:   # contenido: fuerte pero con espacio (el lead no llena)
                final = con_intensidad(cfg, roles, 0.85, seed)
                for mid, rol in roles.items():
                    if mid.startswith("sec"):
                        sx = final["secuencia"][int(mid[3:])]
                        sx["activa"] = True
                        if rol == "lead":
                            sx["densidad"] = f["lead_max"]
                    elif mid in final and "activo" in final[mid]:
                        final[mid]["activo"] = True
                for mid, _, fn in hechas:
                    fn(final["secuencia"][int(mid[3:])] if mid.startswith("sec") else final[mid])
                final = normalizar(final)
                res.append((final, final, "Clímax contenido: todos, con espacio"))
            break
        c = con_intensidad(cfg, roles, max(0.5, x), seed)   # densidades y espacio según avanza
        nuevos = [mid for mid, q in entra.items() if q == p]
        for mid, rol in roles.items():
            suena = entra.get(mid, partes) <= p
            if mid.startswith("sec"):
                s = c["secuencia"][int(mid[3:])]
                s["activa"] = suena
                if rol == "lead":
                    s["octava"] = cfg["secuencia"][int(mid[3:])]["octava"]   # en su octava desde la intro (abajo sonaba sordo)
                    escasa = s["estilo"] == "psytrance" and s["figura"] in FIGURAS_ESCASAS
                    s["densidad"] = round(max(0.6, LEAD_DENSIDAD[min(p, len(LEAD_DENSIDAD) - 1)] * (0.7 + 0.3 * f["lead_max"])), 2) if not escasa else 1.0
            elif mid in c and "activo" in c[mid]:
                c[mid]["activo"] = suena
        if "bajo" in roles:
            c["bajo"].update(estilo=cfg["bajo"]["estilo"], densidad=1.0)   # entra con su estilo: que se escuche
        texto_nov = ""
        candidatas = [n for n in novedades if entra.get(n[0], partes) < p and n not in hechas]
        if p >= 1 and candidatas:
            hechas.append(candidatas[0])
            texto_nov = f"{candidatas[0][0]} {candidatas[0][1]}"
        for mid, _, fn in hechas:
            fn(c["secuencia"][int(mid[3:])] if mid.startswith("sec") else c[mid])
        if filtro:
            for mid in roles:
                if mid.startswith("sec"):
                    sx = c["secuencia"][int(mid[3:])]
                    _filtro_entra(sx, largo) if mid in nuevos else _filtro_abierto(sx)
        a = normalizar(c)
        b = copy.deepcopy(a)
        for mid, rol in roles.items():   # el lead también crece a mitad de cada parte
            if rol == "lead" and mid.startswith("sec") and mid not in nuevos:
                ls = b["secuencia"][int(mid[3:])]
                ls["densidad"] = min(f["lead_max"], ls["densidad"] + 0.08)
        for mid in nuevos:
            if mid.startswith("sec") and roles[mid] in ("lead", "climax"):
                continue   # el lead entra escaso (crece parte a parte); el gancho tiene su propia entrada
            if mid.startswith("sec"):
                s = b["secuencia"][int(mid[3:])]
                s.update(densidad=1.0, acentos=max(s["acentos"], 0.5), complementar=max(0.0, s["complementar"] - 0.25))
            elif mid == "bajo":
                b["bajo"].update(densidad=1.0, fantasmas=0.2)
        texto = f"Entra {', '.join(nuevos) or 'nada'}" + (f" · novedad: {texto_nov}" if texto_nov else "")
        gancho = [mid for mid, rol in roles.items() if rol == "climax" and mid.startswith("sec")]
        if gancho and p == partes - 2:
            for mid in gancho:
                b["secuencia"][int(mid[3:])]["activa"] = bool(respiro)   # sin respiro: entra en el rise (eventos)
                a["secuencia"][int(mid[3:])]["activa"] = bool(respiro)
            b = normalizar(b)
            texto = texto.replace(", " + gancho[0], "").replace(gancho[0] + ", ", "").replace("Entra " + gancho[0], "Entra nada")
            texto += " · el gancho del clímax entra en el respiro" if respiro else ""
        if respiro and p == partes - 2:
            # Respiro antes del clímax: la primera mitad sin bajo ni pulso ni adornos (el lead y el
            # contrapunto solos sobre los pads); vuelven en la segunda mitad.
            for mid, rol in roles.items():
                if rol in ("bajo", "pulso", "adorno"):
                    if mid.startswith("sec"):
                        a["secuencia"][int(mid[3:])]["activa"] = False
                    else:
                        a[mid]["activo"] = False
            a = normalizar(a)
            texto += " · respiro: la 1.ª mitad sin bajo ni pulso"
        res.append((a, normalizar(b), texto))
    return res


# --- Eventos dentro de cada parte: que no sea plano ---
# Una parte de 16 compases que se repite igual se siente plana. Cada parte elige 2-3 eventos
# (según la seed, en lugares distintos y siempre en límites de 2 compases): silencios y
# regresos, pregunta y respuesta, cortes antes del fill, saltos de octava, un segundo motivo,
# adelantos de lo que viene, remates de sinte. Ninguno saca nada de la rejilla.
def _cambio(cfg, roles, rol, fn):
    """Aplica `fn` a las secuencias con ese rol (in situ). Devuelve si encontró alguna."""
    hay = False
    for mid, r in roles.items():
        if r == rol and mid.startswith("sec"):
            fn(cfg["secuencia"][int(mid[3:])])
            hay = True
    return hay


def _activos(cfg, roles):
    return {r for mid, r in roles.items() if mid.startswith("sec") and cfg["secuencia"][int(mid[3:])]["activa"]} | \
           {r for mid, r in roles.items() if not mid.startswith("sec") and cfg.get(mid, {}).get("activo", True)}


EVENTOS = ("silencio_lead", "pregunta_respuesta", "corte", "octava_lead", "segundo_motivo", "adelanto", "remate_pulso", "contra_sola")


def evolucion_con_eventos(cfg, roles, partes, seed="", largo=16, filtro=False):
    """Como `evolucion`, pero cada parte es una lista de cambios [(compás dentro de la parte, cfg)]
    con sus eventos. Devuelve [(cambios, texto)]."""
    base = evolucion(cfg, roles, partes, seed, largo, filtro)
    entra = _entradas(roles, partes, de_la_seed(seed), seed)
    res = []
    for p, (a, b, texto) in enumerate(base):
        r = random.Random(f"formacion:{seed}:eventos:{p}")
        mitad = largo // 2
        linea = {0: a, mitad: b}   # compás → cfg (se completa con los eventos)
        ultima = p == partes - 1
        activos = _activos(a, roles)
        posibles = [e for e in EVENTOS if not (ultima and e in ("adelanto", "corte"))]
        if "lead" not in activos:
            posibles = [e for e in posibles if e not in ("silencio_lead", "octava_lead", "segundo_motivo", "contra_sola", "pregunta_respuesta")]
        if "contra" not in activos:
            posibles = [e for e in posibles if e not in ("pregunta_respuesta", "contra_sola")]
        if "pulso" not in activos:
            posibles = [e for e in posibles if e != "remate_pulso"]
        proximos = [mid for mid, q in entra.items() if q == p + 1 and mid.startswith("sec")]
        if not proximos:
            posibles = [e for e in posibles if e != "adelanto"]
        cuantos = r.choice((2, 2, 3))
        r.shuffle(posibles)
        hechos, ocupado = [], []
        gancho = [mid for mid, rol in roles.items() if rol == "climax" and mid.startswith("sec")]
        entra_en_rise = p == partes - 2 and gancho and not a["secuencia"][int(gancho[0][3:])]["activa"]

        def en(compas_ini, compas_fin, fn):
            """Desde compas_ini aplica fn sobre lo que sonaba; en compas_fin vuelve a lo de antes."""
            ini = max(k for k in linea if k <= compas_ini)
            nuevo = copy.deepcopy(linea[ini])
            fn(nuevo)
            antes_fin = max(k for k in linea if k <= compas_fin) if compas_fin < largo else None
            vuelta = copy.deepcopy(linea[antes_fin]) if antes_fin is not None else None
            for k in [k for k in linea if compas_ini < k < compas_fin]:
                fn(linea[k])
            linea[compas_ini] = nuevo
            if vuelta is not None and compas_fin not in linea:
                linea[compas_fin] = vuelta

        def cortar(x):
            for rol in ("contra", "pulso", "adorno"):
                _cambio(x, roles, rol, lambda s: s.update(activa=False))
            if "bajo" in roles:
                x["bajo"]["activo"] = False

        def asomar(x):
            for mid in proximos:
                s = x["secuencia"][int(mid[3:])]
                s.update(activa=True, densidad=min(s["densidad"], 0.75))
                if filtro:
                    s.update(lfo=True, lfo_forma="sube", lfo_compases=4.0, lfo_cc=s["cc_filtro"], lfo_min=55, lfo_max=s["filtro_reposo"])

        if entra_en_rise:
            def gancho_entra(x):
                for mid in gancho:
                    x["secuencia"][int(mid[3:])]["activa"] = True
            ocupado.append((largo - 4, largo))
            hechos.append(f"el gancho del clímax entra en el rise ({largo - 3}-{largo})")
            cuantos += 1

        for e in posibles:
            if len(hechos) >= cuantos:
                break
            # (desde, hasta, qué hace) de cada evento; los turnos son varios tramos
            if e == "silencio_lead":
                c = r.choice((4, 6, 10, 12))
                tramos = [(c, c + 2, lambda x: _cambio(x, roles, "lead", lambda s: s.update(activa=False)))]
                texto_e = f"el lead calla en {c + 1}-{c + 2}"
            elif e == "pregunta_respuesta":
                c = r.choice((0, 8)) if not ultima else 8
                tramos = [(k, k + 2, (lambda calla: lambda x: _cambio(x, roles, calla, lambda s: s.update(activa=False)))(
                    "contra" if (k - c) % 4 == 0 else "lead")) for k in range(c, c + 8, 2)]
                texto_e = f"lead y contrapunto se turnan en {c + 1}-{c + 8}"
            elif e == "corte":
                tramos = [(largo - 2, largo, cortar)]
                texto_e = f"corte: solo lead y pads en {largo - 1}-{largo}"
            elif e == "octava_lead":
                tramos = [(largo - 4, largo, lambda x: _cambio(x, roles, "lead", lambda s: s.update(octava=s["octava"] + 1)))]
                texto_e = f"el lead sube una octava en {largo - 3}-{largo}"
            elif e == "segundo_motivo":
                c = r.choice((mitad, mitad + 4))
                tramos = [(c, largo, lambda x: _cambio(x, roles, "lead", lambda s: s.update(seed=s["seed"] + "·2")))]
                texto_e = f"segundo motivo del lead desde {c + 1}"
            elif e == "adelanto":
                tramos = [(largo - 4, largo, asomar)]
                texto_e = f"asoma lo que viene en {largo - 3}-{largo}"
            elif e == "remate_pulso":
                tramos = [(largo - 1, largo, lambda x: _cambio(x, roles, "pulso", lambda s: s.update(
                    densidad=1.0, posicion="todos", eco="1/8", eco_huecos=False, eco_repeticiones=2, eco_caida=0.5)))]
                texto_e = f"el pulso remata en {largo}"
            else:   # contra_sola
                c = r.choice((4, 8)) if not ultima else 4
                tramos = [(c, c + 4, lambda x: _cambio(x, roles, "lead", lambda s: s.update(activa=False)))]
                texto_e = f"el contrapunto solo en {c + 1}-{c + 4}"
            desde, hasta = min(t[0] for t in tramos), max(t[1] for t in tramos)
            if any(desde < h and d < hasta for d, h in ocupado):
                continue   # se pisaría con otro evento: prueba el siguiente
            ocupado.append((desde, hasta))
            for ini_, fin_, fn_ in tramos:
                en(ini_, fin_, fn_)
            hechos.append(texto_e)
        if entra_en_rise:
            en(largo - 4, largo, gancho_entra)
        cambios = [(k, normalizar(linea[k])) for k in sorted(linea)]
        res.append((cambios, texto + (" · eventos: " + "; ".join(hechos) if hechos else "")))
    return res
