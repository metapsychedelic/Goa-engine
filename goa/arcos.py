"""Yantra 2: el tema por arcos, la revisión anti-repetición y las variaciones.

Un tema largo (p. ej. 16 escenas) tiene uno o más arcos: sube, llega al clímax y baja; el
arco siguiente es distinto (otro orden de entrada, otras novedades y relevo de roles: el
contrapunto lleva la idea y el lead acompaña). Se arma sobre la Formación (goa/formacion.py):
la seed elige el carácter, los roles y los estilos; aquí se reparte su evolución por las
partes según el tipo de cada una (intro, groove, build, break, rise, clímax, bajada, outro).

- break: lo de la etapa anterior sin bajo, pulso ni adornos, el lead escaso (respiro).
- rise: lo de la etapa anterior ya crecido (la subida la hacen los apoyos de la parte).
- clímax: todo a fondo; un 2.º clímax seguido cambia la respuesta de la frase del lead.
- bajada y outro: la formación a poca intensidad.
- semitono (opcional): el último clímax del tema sube un semitono.

Nada sale de la rejilla: son los mismos estilos y ajustes de la Formación y las anclas.
"""

import copy
import hashlib
import re
import json
import random

from . import forma, formacion, mapas
from .config import normalizar

TIPOS = ("intro", "intro_bombo", "groove", "build", "break", "rise", "climax", "bajada", "outro")
SUBEN = ("intro", "intro_bombo", "groove", "build")
NOTAS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
MOTORES_EXTRA = ("bajo", "pads", "dialogo", "fx", "texturas")


_ES_INTRO_BOMBO = re.compile(r"bombo|beat|kick|ritmo|drums?\b")


def tipos(partes):
    """El tipo de cada parte: el que trae (estructura del editor) o el que se deduce (mapas)."""
    deducidos = mapas.tipos_de(partes)
    res = []
    for i, p in enumerate(partes):
        if p.get("tipo") in TIPOS:
            res.append(p["tipo"])
            continue
        t = deducidos[i] if deducidos[i] in TIPOS else "groove"
        # «Intro bombo», «Intro con beat»…: es la intro con bombo (entra el bajo), no la intro sin ritmo
        if t == "intro" and _ES_INTRO_BOMBO.search(p.get("nombre", "").lower()):
            t = "intro_bombo"
        res.append(t)
    return res


def a_mano(parte):
    """Las voces que elegiste a mano en una parte: {"bajo": True, "sec2": False, …} (campo `a_mano`)."""
    try:
        d = json.loads((parte or {}).get("a_mano") or "{}")
    except (ValueError, TypeError):
        return {}
    return {str(m): bool(v) for m, v in d.items()} if isinstance(d, dict) else {}


def voces_de(c):
    """Qué voces suenan en una config o en los datos de una escena: {"bajo": True, "sec0": False, …}."""
    res = {"sec%d" % i: bool(sq.get("activa")) for i, sq in enumerate(c.get("secuencia") or []) if isinstance(sq, dict)}
    for m in MOTORES_EXTRA:
        if isinstance(c.get(m), dict) and "activo" in c[m]:
            res[m] = bool(c[m]["activo"])
    return res


def con_lo_tuyo(c, parte):
    """Aplica a la config de una parte las voces que prendiste o apagaste a mano: mandan sobre las
    reglas del dado (p. ej. el bajo en el break), así otra seed no las vuelve a cambiar."""
    mano = a_mano(parte)
    cambia = [(m, v) for m, v in mano.items()
              if (m.startswith("sec") and m[3:].isdigit() and int(m[3:]) < len(c["secuencia"])
                  or not m.startswith("sec") and isinstance(c.get(m), dict)) and _activo(c, m) != v]
    if not cambia:
        return c
    c = copy.deepcopy(c)
    for m, v in cambia:
        if m.startswith("sec"):
            c["secuencia"][int(m[3:])]["activa"] = v
        else:
            c[m]["activo"] = v
    extra = c.get("_parte")
    c = normalizar(c)
    if extra is not None:
        c["_parte"] = extra
    return c


def _turno_base(seed):
    return int(hashlib.md5(f"turnos:{seed}".encode()).hexdigest(), 16) % len(TURNOS)


def recordar_lo_tuyo(cfg):
    """Antes de tirar el dado: lo que cambiaste a mano en cada parte desde el último dado (voces
    prendidas o apagadas en su escena) queda anotado en `a_mano`, para que el dado lo respete.
    Arregla además el tipo de las partes «Intro bombo» que un dado anterior dejó como intro.
    Modifica `cfg["parte"]`; devuelve cuántas voces nuevas anotó."""
    nuevas = 0
    for p in cfg.get("parte", []):
        if p.get("tipo") == "intro" and _ES_INTRO_BOMBO.search(p.get("nombre", "").lower()):
            p["tipo"] = "intro_bombo"
        e = p.get("escena", -1)
        if not p.get("dado_voces") or not 0 <= e < len(cfg.get("escena", [])):
            continue
        try:
            antes = json.loads(p["dado_voces"])
            d = cfg["escena"][e]["datos"]
            datos = json.loads(d) if isinstance(d, str) else d
        except (ValueError, TypeError, KeyError):
            continue
        ahora, mano = voces_de(datos or {}), a_mano(p)
        for m, v in ahora.items():
            if m in antes and bool(antes[m]) != v and mano.get(m) != v:
                mano[m] = v
                nuevas += 1
        if mano:
            p["a_mano"] = json.dumps(mano, sort_keys=True)
    return nuevas


def _aplicar_lo_tuyo(plan, partes, texto=False):
    for k in range(min(len(plan), len(partes))):
        if plan[k]:
            c = con_lo_tuyo(plan[k][0], partes[k])
            if c is not plan[k][0]:
                plan[k] = (c, plan[k][1] + (" · tus voces a mano" if texto else ""))


def arcos(ts):
    """Los arcos: listas de índices. Cada arco termina en su racha de clímax y la bajada que la
    sigue; un outro (o bajada) al final se suma al último arco."""
    res, cur, i, n = [], [], 0, len(ts)
    while i < n:
        cur.append(i)
        if ts[i] == "climax" and (i + 1 == n or ts[i + 1] != "climax"):
            j = i + 1
            while j < n and ts[j] == "bajada":
                cur.append(j)
                j += 1
            res.append(cur)
            cur, i = [], j
            continue
        i += 1
    if cur:
        if res and all(ts[k] in ("outro", "bajada") for k in cur):
            res[-1] += cur
        else:
            res.append(cur)
    return res


def motores_activos(cfg, fuera=()):
    """Los que participan en el dado: todas las secuencias, el bajo y los pads (aunque estén
    apagados: el tema los prende en las partes que corresponda), más el diálogo, los fx y las
    texturas si están prendidos o marcados en Formación. `fuera`: los que el usuario sacó."""
    marcados = {m for m in str(cfg.get("formacion", {}).get("motores", "")).split(",") if m and m != "armonia"}
    res = [f"sec{i}" for i in range(len(cfg["secuencia"]))] + ["bajo", "pads"]
    res += [m for m in ("dialogo", "fx", "texturas") if cfg.get(m, {}).get("activo") or m in marcados]
    return [m for m in res if m not in set(fuera)]


def _por_rol(c, roles, rol, fn):
    for mid, r in roles.items():
        if r == rol:
            fn(c["secuencia"][int(mid[3:])] if mid.startswith("sec") else c[mid])


def _break(c, roles):
    c = copy.deepcopy(c)
    for mid, r in roles.items():
        if r in ("bajo", "pulso", "adorno"):
            if mid.startswith("sec"):
                c["secuencia"][int(mid[3:])]["activa"] = False
            elif mid in c:
                c[mid]["activo"] = False
    _por_rol(c, roles, "lead", lambda s: s.update(densidad=round(max(0.3, s["densidad"] * 0.6), 2)))
    return normalizar(c)


def _relevo(c, roles):
    """2.º arco: el contrapunto lleva la idea (lo ordena `componer`: quién es protagonista)."""
    return c


def _otro_climax(c, roles):
    c = copy.deepcopy(c)
    _por_rol(c, roles, "lead", lambda s: s.update(variar=0.6, remate=0.8))
    _por_rol(c, roles, "contra", lambda s: s.update(octava=s["octava"] + 1))
    return normalizar(c)


def _semitono(c):
    c = copy.deepcopy(c)
    t = c["musica"]["tonica"]
    try:
        from .escalas import nombre_a_clase
        c["musica"]["tonica"] = NOTAS[(nombre_a_clase(t) + 1) % 12]
    except ValueError:
        return c
    return normalizar(c)


# Quién suena en cada tipo de parte (por rol). Las voces entran y salen: así el tema respira.
# Las que suben entran de a una en el orden del carácter (formacion._entradas); el bajo entra con
# el bombo (desde intro_bombo; en la intro no suena) y el gancho del clímax solo en el rise y el clímax.
SALEN = {
    "break": {"bajo", "pulso", "adorno", "contra", "climax", "fx"},   # queda el lead escaso (o el canto), pads y texturas
    "rise": {"bajo", "adorno"},                                       # sube sin bajo; vuelve en el clímax
    "bajada": {"lead", "climax", "adorno", "canto"},                  # se va el gancho: groove sin melodía
    "outro": {"lead", "climax", "adorno", "contra", "dialogo", "fx", "canto"},  # bajo, pulso y pads
}


def _orden_entrada(roles, f, seed, primero_fuera=()):
    """Las voces que suben, en el orden en que entran (sin el gancho del clímax ni el bajo)."""
    # como en los ejemplos: primero el lead (pocas notas), después el motor (pulso), la respuesta
    # (contrapunto) y el adorno; luego texturas y fx en el orden del carácter
    entra = formacion._entradas(roles, 8, f, seed)
    primero = {"lead": 0, "pulso": 1, "contra": 2, "canto": 3, "adorno": 4}
    ids = [m for m in sorted(roles, key=lambda m: (primero.get(roles[m], 9), entra.get(m, 9), m)) if roles[m] not in ("climax", "bajo", "pads", "dialogo")]
    return [m for m in ids if roles[m] not in primero_fuera] + [m for m in ids if roles[m] in primero_fuera]


# --- La mezcla de voces (COMPOSICION.md): un sinte por voz, pocas líneas, espacio y registros ---
MELODICAS = ("lead", "climax", "contra", "canto", "adorno", "dialogo")
MAX_LINEAS = {"intro": 1, "intro_bombo": 1, "groove": 2, "build": 3, "break": 1, "rise": 3, "climax": 4, "bajada": 2, "outro": 1}
DENS_LEAD = {"intro": 0.45, "intro_bombo": 0.55, "groove": 0.7, "build": 0.8, "break": 0.4, "rise": 0.85, "climax": 1.0, "bajada": 0.5, "outro": 0.4}
DIALOGO_EN = ("break", "bajada")
# el motor (pulso) necesita una figura que llene el compás; si la de la formación es rala, la de
# su carácter (medido: 12-13 de 16 pasos solas)
FIGURAS_MOTOR = {"goa": ("arpegio3", "auto"), "oriental": ("rolling", "auto"), "fullon": ("psytrance", "octavas"),
                 "acido": ("acido", "auto"), "oscuro": ("psytrance", "octavas"), "progresivo": ("rolling", "auto")}
FIGURAS_RALAS = {("psytrance", "puntillo"), ("psytrance", "melodia"), ("psytrance", "riff")}
ESTILOS_RALOS = ("psy_chill", "euclidiano", "largas", "ambient", "clasico")   # la frase de pregunta y respuesta, sola


def prioridad(t, arco):
    """Roles en orden de importancia para esa parte (el primero es el protagonista)."""
    if t == "break":
        mel = ["canto", "dialogo", "lead", "contra", "climax", "adorno"]   # el canto, solo sobre los pads
    elif t in DIALOGO_EN:
        mel = ["dialogo", "lead", "contra", "climax", "canto", "adorno"]
    elif arco and t != "climax":
        mel = ["contra", "canto", "lead", "climax", "adorno", "dialogo"]   # relevo (el canto, si lo elegiste, se oye)
    elif t == "climax":
        mel = ["lead", "climax", "canto", "contra", "adorno", "dialogo"]
    else:
        mel = ["lead", "canto", "climax", "contra", "adorno", "dialogo"]
    return mel[:1] + ["bajo"] + mel[1:] + ["pulso", "pads", "texturas", "fx"]


def _activo(c, mid):
    return c["secuencia"][int(mid[3:])]["activa"] if mid.startswith("sec") else bool((c.get(mid) or {}).get("activo"))


def _apagar(c, mid):
    if mid.startswith("sec"):
        c["secuencia"][int(mid[3:])]["activa"] = False
    elif mid in c:
        c[mid]["activo"] = False


TURNOS = (("impares", "pares"), ("frase", "remate"), ("dos", "dos_b"))


def componer(c, roles, t, arco, motor=None, turnos_n=0):
    """Aplica las reglas de COMPOSICION.md a la configuración de una parte. `turnos_n`: qué
    reparto de pregunta y respuesta usa (va cambiando de parte en parte)."""
    c = copy.deepcopy(c)
    orden = prioridad(t, arco)
    rango = lambda m: orden.index(roles[m]) if roles[m] in orden else 99
    activos = sorted((m for m in roles if _activo(c, m)), key=rango)
    # 1. un sinte por voz: de dos que tocan por el mismo sinte queda el más importante
    for a, b in formacion.compartidos(c, roles, activos):
        if _activo(c, a) and _activo(c, b):
            _apagar(c, max(a, b, key=rango))
    # 2. pocas líneas melódicas a la vez
    mel = [m for m in sorted(roles, key=rango) if _activo(c, m) and roles[m] in MELODICAS]
    for m in mel[MAX_LINEAS.get(t, 2):]:
        _apagar(c, m)
    # 3. espacio: el protagonista deja huecos; los demás callan donde él ataca
    secs = {m: c["secuencia"][int(m[3:])] for m in roles if m.startswith("sec") and _activo(c, m)}
    prot = next((m for m in sorted(secs, key=rango) if roles[m] in ("lead", "contra", "climax")), None)
    if not prot:
        # sin frase (bajada, outro): el motor sigue rodando, más suave, sin callar ante nadie
        for m, x in secs.items():
            if roles[m] == "pulso":
                x.update(posicion="todos", complementa="", complementar=0.0, turno="",
                         densidad=max(x["densidad"], 0.7 if t == "bajada" else 0.6))
                if motor and (x["estilo"] in ESTILOS_RALOS or (x["estilo"], x["figura"]) in FIGURAS_RALAS):
                    x["estilo"], x["figura"] = motor
    if prot:
        p = secs[prot]
        acompanado = len(secs) > 1
        p["densidad"] = round(min(p["densidad"], DENS_LEAD.get(t, 0.8) if acompanado or t in ("intro", "break", "outro") else 1.0), 2)
        # como en los ejemplos (14b): el pulso es el MOTOR de semicorcheas que empuja el groove y
        # solo calla donde atacan la frase (protagonista) y su respuesta; la respuesta (contrapunto,
        # o el lead en el relevo) toca pocas notas en los huecos del protagonista; el gancho del
        # clímax refuerza al protagonista (cede a medias); el adorno, solo en los huecos de todos
        por_rol = {}
        for m in secs:
            por_rol.setdefault(roles[m], []).append(m)
        respuesta = [m for m in secs if m != prot and roles[m] in ("contra", "lead")]
        # pregunta y respuesta POR COMPÁS (como en 14b): el protagonista pregunta en los compases
        # impares y la respuesta contesta en los pares, cada una con su frase entera; en el clímax
        # el protagonista toca todo y la respuesta va en sus huecos
        turnos = bool(respuesta) and t != "climax"
        for x in secs.values():
            x["turno"] = ""
        if turnos:
            # el reparto cambia de parte en parte (si no, son 64 compases de A-B-A-B iguales):
            # compás a compás, A A A B (la respuesta remata la frase) o de a 2 compases. La
            # respuesta no se apaga en los compases de la pregunta: ahí toca en sus huecos (los
            # sintes se aprovechan; antes el contrapunto sonaba en un tercio del tema)
            secs[prot]["turno"] = TURNOS[turnos_n % len(TURNOS)][0]
        for m, x in secs.items():
            if m == prot:
                antes = [secs[y]["nombre"] for y in secs if int(y[3:]) < int(m[3:])]
                x["complementa"] = ",".join(antes) + "," if antes else ""
                x["complementar"] = 0.5 if antes else 0.0
                continue
            rol = roles[m]
            if rol in ("contra", "lead"):
                if turnos and m == respuesta[0]:
                    # contesta entera cuando la pregunta calla y en sus huecos cuando pregunta
                    refs, fuerza = [prot], 1.0
                    x["densidad"] = round(max(x["densidad"], 0.75), 2)
                else:
                    # en el clímax el protagonista toca todo: si la respuesta calla en cada ataque suyo
                    # se queda muda; cede solo en sus acentos (medido: de 0-3 notas por compás a 4-6)
                    refs, fuerza = [prot], 0.5 if t in ("climax", "rise") else 1.0
                    x["densidad"] = round(min(x["densidad"], 0.7 if t == "climax" else 0.55), 2)
            elif rol == "pulso":
                # con el protagonista y la respuesta llenos (clímax, rise) el motor callaba casi entero
                # (1 nota por compás): ahí cede solo en los acentos del protagonista
                refs, fuerza = ([prot], 0.5) if t in ("climax", "rise") else ([prot] + respuesta, 1.0)
                x.update(posicion="todos", densidad=max(x["densidad"], 0.9 if t in ("climax", "build", "rise") else 0.8))
                if motor and (x["estilo"] in ESTILOS_RALOS or (x["estilo"], x["figura"]) in FIGURAS_RALAS):
                    x["estilo"], x["figura"] = motor
            elif rol == "climax":
                refs, fuerza = [prot], 0.5
            elif rol == "canto":
                refs, fuerza = [], 0.0   # notas largas por encima: no busca huecos, se sostiene sobre el riff
                x.update(pulso=4, largas=1.0, gate=max(x["gate"], 0.95), densidad=round(max(0.6, min(x["densidad"], 0.75)), 2))   # a ¼: cada nota dura una negra o más; la frase, 4 compases
            else:   # adorno: pocas notas arriba, en los huecos del protagonista (que se oiga)
                refs, fuerza = [prot], 0.8
                x["densidad"] = max(0.6, min(x["densidad"], 0.75))
            nombres = [secs[y]["nombre"] for y in refs if y in secs]
            x["complementa"] = ",".join(nombres) + ("," if len(nombres) == 1 else "") if nombres else ""
            x["complementar"] = fuerza
    return _registros(normalizar(c), roles, rango)


def _registros(c, roles, rango=None):
    """Registros separados entre las voces melódicas (sin pasar de -1 a 2; el pulso puede compartir)."""
    c = copy.deepcopy(c)
    rango = rango or (lambda m: 0)
    secs = {m: c["secuencia"][int(m[3:])] for m in roles if m.startswith("sec") and _activo(c, m)}
    usadas = set()
    for m in sorted(secs, key=rango):
        s = secs[m]
        if roles[m] == "pulso":
            continue   # a contratiempo, en otros pasos: puede compartir octava
        oct_ = s["octava"]
        for cand in (oct_, oct_ - 1, oct_ + 1, oct_ - 2, oct_ + 2):
            if -1 <= cand <= 2 and cand not in usadas:
                oct_ = cand
                break
        s["octava"] = oct_
        usadas.add(oct_)
    return normalizar(c)


def quien_suena(roles, t, n, orden):
    """El conjunto de motores (de la formación) que suenan en una parte de tipo `t`; en las partes
    que suben suenan las primeras `n` voces de `orden` (entra una por parte)."""
    sin_dialogo = {mid for mid, r in roles.items() if r != "dialogo" or t in DIALOGO_EN}
    if t == "climax":
        return set(roles) & sin_dialogo
    if t in SALEN:
        return {mid for mid, r in roles.items() if r not in SALEN[t]} & sin_dialogo
    res = set(orden[:n]) | {mid for mid, r in roles.items() if r == "pads"}
    if t != "intro":
        res |= {mid for mid, r in roles.items() if r == "bajo"}
    return res & sin_dialogo


def _poner(c, roles, suenan):
    c = copy.deepcopy(c)
    for mid in roles:
        if mid.startswith("sec"):
            c["secuencia"][int(mid[3:])]["activa"] = mid in suenan
        elif mid in c:
            c[mid]["activo"] = mid in suenan
    return normalizar(c)


def _voces(c, roles):
    return {m for m in roles if _activo(c, m)}


# --- Variedad y giros (opcionales; COMPOSICION.md) ---
OPCIONES = {
    "arco2": "otro_tema",     # igual | motivo | motivo_tono | otro_tema: el 2.º arco cambia el tema
    "tono2": 2,               # semitonos del 2.º arco con motivo_tono (-5…7)
    "bajo": "fijo",           # fijo | arco | parte: el estilo del bajo (los cambios no le funcionaron: fijo)
    "bajo_estilos": [],       # los permitidos (vacío = los del carácter del tema)
    "giros": "no",            # no | pocos | muchos (apagados: no le gustaron como regla general)
    "giros_tipos": ["medio", "corrido", "doble", "eco"],   # el polímetro, solo si se marca
    "roles": {},              # roles fijos por voz (los elige el usuario): {"sec0": "lead", …}
}
GIROS = {
    "polimetro": "polímetro",
    "medio": "medio tiempo",
    "corrido": "corrida",
    "doble": "doblada",
    "eco": "con eco",
}
ESTILOS_BAJO_FUERTES = ("rolling", "fullon", "galope")   # para el clímax
TRESILLO_EN = ("groove", "bajada", "outro")             # el tresillo, solo en partes tranquilas


def _opciones(o):
    res = dict(OPCIONES)
    res.update({k: v for k, v in (o or {}).items() if k in OPCIONES and v is not None})
    if res["arco2"] not in ("igual", "motivo", "motivo_tono", "otro_tema"):
        res["arco2"] = "otro_tema"
    res["tono2"] = max(-5, min(7, int(res["tono2"])))
    if res["bajo"] not in ("fijo", "arco", "parte"):
        res["bajo"] = "fijo"
    if res["giros"] not in ("no", "pocos", "muchos"):
        res["giros"] = "pocos"
    from . import bajo as _bajo
    res["bajo_estilos"] = [e for e in res["bajo_estilos"] if e in _bajo.ESTILOS]
    res["giros_tipos"] = [g for g in res["giros_tipos"] if g in GIROS]
    res["roles"] = {str(m): str(r) for m, r in (res["roles"] or {}).items()} if isinstance(res["roles"], dict) else {}
    return res


def _transponer(c, semis):
    c = copy.deepcopy(c)
    from .escalas import nombre_a_clase
    try:
        c["musica"]["tonica"] = NOTAS[(nombre_a_clase(c["musica"]["tonica"]) + semis) % 12]
    except ValueError:
        return c
    return normalizar(c)


def _giro(c, roles, tipo, r, t, prot):
    """Aplica un giro a una voz que no es la protagonista (salvo doble y eco, que son del lead).
    Devuelve (cfg, texto) o (None, "") si no hay a quién."""
    c = copy.deepcopy(c)
    secs = [m for m in sorted(roles) if m.startswith("sec") and _activo(c, m)]
    if tipo in ("doble", "eco"):
        cand = [m for m in secs if m == prot]
    else:
        cand = [m for m in secs if m != prot and roles[m] != "climax"]
    if not cand:
        return None, ""
    m = r.choice(cand)
    s = c["secuencia"][int(m[3:])]
    if tipo == "polimetro":
        s["largo"] = r.choice((3, 5, 6, 7, 12))
        txt = f"{s['nombre']} en polímetro de {s['largo']} contra 16"
    elif tipo == "medio":
        if s.get("pulso", 1) != 1:
            return None, ""
        s["pulso"] = 2
        txt = f"{s['nombre']} a medio tiempo"
    elif tipo == "corrido":
        s["corrimiento"] = r.choice((1, 2, 3))
        txt = f"{s['nombre']} corrida {s['corrimiento']} semicorchea{'s' if s['corrimiento'] > 1 else ''}"
    elif tipo == "doble":
        s["doble"] = r.choice(("quinta", "octava"))
        txt = f"{s['nombre']} doblada a la {s['doble']}"
    else:
        s["eco"], s["eco_huecos"], s["eco_repeticiones"] = r.choice(("3/16", "1/8")), True, 2
        txt = f"{s['nombre']} con eco de {s['eco']}"
    return normalizar(c), txt


def evolucion_arcos(cfg, roles, partes, seed, semitono=False, estilo="", opciones=None):
    """Por parte: (cfg, texto). `cfg` es la formación armada en el clímax. `opciones`: ver OPCIONES
    (el 2.º arco, el bajo y los giros)."""
    op = _opciones(opciones)
    ts = tipos(partes)
    plan = [None] * len(partes)
    lista = arcos(ts)
    # el 2.º arco puede ser prácticamente otro tema: otra formación (otra seed: otros roles,
    # estilos, figuras, orden de entrada y novedades), con el mismo bajo y el mismo carácter elegido
    seeds, cfgs, rols = [seed], [cfg], [roles]
    if op["arco2"] == "otro_tema" and len(lista) > 1:
        s2 = f"{seed}·2"
        c2, r2, _, _, _ = formacion.armar(cfg, s2, list(roles), estilo, op["roles"])
        c2["bajo"]["estilo"] = cfg["bajo"]["estilo"]
        seeds.append(s2); cfgs.append(normalizar(c2)); rols.append(r2)
    de = lambda a, lst: lst[min(a, len(lst) - 1)]
    f = formacion.de_la_seed(seed, estilo)
    novedades = list(dict.fromkeys([n for sd in seeds for n in formacion.de_la_seed(sd, estilo).get("novedades", ())]))
    rp = [roles] * len(partes)   # los roles de cada parte (el 2.º arco puede tener otros)
    for a, idx in enumerate(lista):
        C, R, sd = de(a, cfgs), de(a, rols), de(a, seeds)
        otro = sd != seed
        sube = [k for k in idx if ts[k] in SUBEN]
        etapas = len(sube) + 1 + (1 if a else 0)
        evo = formacion.evolucion(C, R, max(2, etapas), sd, variante=f":arco{a}" if a and not otro else "", estilo=estilo)
        if a:
            evo = evo[1:]   # el 2.º arco no vuelve a la intro: parte de una etapa más arriba
        e, ultima = 0, evo[0][1]
        climax_previos = 0
        for k in idx:
            rp[k] = R
            t = ts[k]
            if t in SUBEN:
                c0, c1, texto = evo[min(e, len(evo) - 2)]
                plan[k] = (_relevo(c0, R) if a else c0, f"Arco {a + 1} · {texto}")
                ultima, e = c1, e + 1
            elif t == "break":
                plan[k] = (_break(ultima, R), f"Arco {a + 1} · break: sin bajo ni pulso, el lead escaso")
            elif t == "rise":
                plan[k] = (ultima, f"Arco {a + 1} · rise: lo de la etapa anterior, crecido")
            elif t == "climax":
                c = evo[-1][0] if not climax_previos else _otro_climax(evo[-1][0], R)
                plan[k] = (c, f"Arco {a + 1} · " + ("clímax" if not climax_previos else "clímax: cambia la respuesta del lead"))
                climax_previos += 1
            else:   # bajada, outro
                x = 0.45 if t == "bajada" else 0.3
                c = formacion.con_intensidad(C, R, x, sd)
                plan[k] = (c, f"Arco {a + 1} · {'bajada' if t == 'bajada' else 'outro'}: poca intensidad")
    # quién entra y quién sale en cada parte
    for a, idx in enumerate(lista):
        R, sd = de(a, rols), de(a, seeds)
        fa = formacion.de_la_seed(sd, estilo)
        motor = FIGURAS_MOTOR.get(formacion.clave_de(sd, estilo))
        relevo = a and sd == seed
        orden = _orden_entrada(R, fa, sd + (f":arco{a}" if relevo else ""), ("lead",) if relevo else ())
        # los arcos que siguen parten casi llenos (todas las voces menos una, que entra después):
        # partir de una voz dejaba sintes sin sonar en toda la segunda mitad del tema
        n = 0 if not a else max(1, len(orden) - 2)
        for k in idx:
            c, texto = plan[k]
            if ts[k] in SUBEN and ts[k] != "intro_bombo":   # con el bombo, la novedad es el bajo
                n += 1
            c = componer(_poner(c, R, quien_suena(R, ts[k], max(1, n), orden)), R, ts[k], a if relevo else 0, motor,
                         turnos_n=k + _turno_base(sd))
            # una novedad: si repite el tipo y las voces de la anterior, una voz cambia de octava
            if k and ts[k] == ts[k - 1] and plan[k - 1] and _voces(plan[k - 1][0], R) == _voces(c, R):
                otra = next((m for m in sorted(R) if m.startswith("sec") and _activo(c, m) and R[m] in ("pulso", "contra", "adorno")), None)
                if otra:
                    c["secuencia"][int(otra[3:])]["octava"] = min(2, c["secuencia"][int(otra[3:])]["octava"] + 1)
                    texto += " · una voz sube de octava"
            plan[k] = (c, texto)
        if a and sd != seed:
            plan[idx[0]] = (plan[idx[0]][0], plan[idx[0]][1] + " · otro tema")
    # el 2.º arco cambia el tema: otro motivo (otras seeds en los sintes) y, si se pide, otro tono
    for a, idx in enumerate(lista):
        if not a or op["arco2"] in ("igual", "otro_tema"):
            continue
        for k in idx:
            c, texto = plan[k]
            c = copy.deepcopy(c)
            for m in roles:
                if m.startswith("sec"):
                    x = c["secuencia"][int(m[3:])]
                    x["seed"] = (f"{x['seed']}·{a + 1}")[-40:]
            if k == idx[0]:
                texto += " · otro motivo" + (f", tono {'+' if op['tono2'] > 0 else ''}{op['tono2']}" if op["arco2"] == "motivo_tono" and op["tono2"] else "")
            if op["arco2"] == "motivo_tono" and op["tono2"]:
                c = _transponer(c, op["tono2"])
            plan[k] = (normalizar(c), texto)
    # el bajo: fijo (el mismo en todo el tema, también en bajada y outro), uno por arco o uno por parte
    if op["bajo"] == "fijo" and "bajo" in roles:
        fijo = cfg["bajo"]["estilo"]
        for k, (c, texto) in enumerate(plan):
            if c["bajo"]["estilo"] != fijo:
                c = copy.deepcopy(c)
                c["bajo"]["estilo"] = fijo
                plan[k] = (normalizar(c), texto)
    if op["bajo"] != "fijo" and "bajo" in roles:
        r = random.Random(f"arcos:{seed}:bajo")
        principal = plan[0][0]["bajo"]["estilo"]
        pool = op["bajo_estilos"] or list(dict.fromkeys([principal] + [e for e in f.get("bajo", ()) if e != "tresillo"] + ["offbeat", "galope", "saltado"]))
        otros = [e for e in pool if e != principal] or pool
        sin_tresillo = [e for e in otros if e != "tresillo"] or [principal]
        por_arco = [principal] + [r.choice(sin_tresillo) for _ in lista[1:]]
        # el tresillo es restrictivo: solo si está marcado, en una sola parte tranquila por arco
        tresillo_en = set()
        if "tresillo" in pool:
            for idx in lista:
                calmas = [k for k in idx if ts[k] in TRESILLO_EN and plan[k][0]["bajo"]["activo"]]
                if calmas:
                    tresillo_en.add(r.choice(calmas))
        pool_sin = [e for e in pool if e != "tresillo"] or [principal]
        previo = None
        for a, idx in enumerate(lista):
            for k in idx:
                c, texto = plan[k]
                if not c["bajo"]["activo"]:
                    continue
                if k in tresillo_en:
                    e = "tresillo"
                elif ts[k] == "climax" and (por_arco[a] not in ESTILOS_BAJO_FUERTES or op["bajo"] == "parte"):
                    e = next((x for x in pool if x in ESTILOS_BAJO_FUERTES), por_arco[a])   # el clímax, con el más fuerte
                elif op["bajo"] == "arco":
                    e = por_arco[a]
                else:
                    e = r.choice([x for x in pool_sin if x != previo] or pool_sin)
                if e != c["bajo"]["estilo"]:
                    c = copy.deepcopy(c)
                    c["bajo"]["estilo"] = e
                    plan[k] = (normalizar(c), texto + f" · bajo {e}")
                previo = e
    # giros: pocos o muchos, donde diga la seed; nunca dos en la misma parte ni el mismo seguido
    if op["giros"] != "no" and op["giros_tipos"]:
        r = random.Random(f"arcos:{seed}:giros")
        # por todo el tema (es la esencia del psy): al menos uno en cada arco, el resto donde caiga
        candidatas = [k for k, t in enumerate(ts) if t in ("intro_bombo", "groove", "build", "rise", "climax", "bajada")]
        cuantos = max(len(lista), len(candidatas) // 4) if op["giros"] == "pocos" else max(2 * len(lista), len(candidatas) // 2)
        elegidas = set()
        for idx in lista:
            en_arco = [k for k in candidatas if k in idx]
            if en_arco:
                elegidas.add(r.choice(en_arco))
        resto = [k for k in candidatas if k not in elegidas]
        r.shuffle(resto)
        elegidas |= set(resto[:max(0, min(cuantos, len(candidatas)) - len(elegidas))])
        previo = None
        for k in sorted(elegidas):
            c, texto = plan[k]
            a = next(i for i, idx in enumerate(lista) if k in idx)
            orden = prioridad(ts[k], a)
            R = rp[k]
            secs = sorted((m for m in R if m.startswith("sec") and _activo(c, m)), key=lambda m: orden.index(R[m]) if R[m] in orden else 99)
            prot = secs[0] if secs else None
            # doblar el lead suma fuerza (build y clímax); el eco necesita espacio (no va en lo lleno)
            tipos_ok = [g for g in op["giros_tipos"] if g != previo and (g != "doble" or ts[k] in ("climax", "build"))
                        and (g != "eco" or ts[k] in ("intro_bombo", "groove", "bajada"))]
            r.shuffle(tipos_ok)
            for g in tipos_ok:
                nuevo, txt = _giro(c, R, g, r, ts[k], prot)
                if nuevo is not None:
                    plan[k] = (nuevo, texto + f" · giro: {txt}")
                    previo = g
                    break
    # lo que prendiste o apagaste a mano en cada parte manda sobre las reglas (antes de escribir
    # las frases y las entradas, para que cuenten con esas voces)
    _aplicar_lo_tuyo(plan, partes, texto=True)
    _armonia(plan, ts, seed)
    _escribir(plan, ts, rp)
    _linea_interna(plan, ts, rp, partes, seed, novedades)
    _sin_repetir(plan, ts, rp, seed)
    if semitono:
        climax = [k for k, t in enumerate(ts) if t == "climax"]
        racha = [k for k in climax if lista and k in lista[-1]]
        if len(racha) >= 2:
            k = racha[-1]
            extra = plan[k][0].get("_parte")
            c = _semitono(plan[k][0])
            if extra is not None:
                c["_parte"] = extra
            plan[k] = (c, plan[k][1] + " · +1 semitono")
    _aplicar_lo_tuyo(plan, partes)   # por si algo de lo de arriba las tocó
    return plan, ts, lista


# --- La armonía se mueve (como en los ejemplos: un acorde cada 4 compases, otro recorrido por parte) ---

PROG_MUEVEN = ("i_bII_bVII_i", "i_bIII_bII_i", "i_iv_bII_i", "i_bVI_bII", "iv_bVII_i_bVII", "i_iv_bVI_bIII",
               "i_bII_bIII_bII", "i_bIII_iv_bVII", "i_bIII_bVII_iv", "i_bII")
PROG_FUERTES = ("andaluza", "i_bVI_bVII", "i_bVII_bVI_bVII", "i_bVI_iv_v", "i_v_bVI_bVII")
PROG_SUBEN = ("i_bII_bIII_bII", "i_ii_bIII_iv", "iv_bVII_i_bVII")
PROG_QUIETAS = ("pedal_iv", "pedal_VII", "i_bII")


def _armonia(plan, ts, seed):
    """Cada parte con su progresión, cambiando de acorde cada 4 compases (antes todo el tema
    quedaba en i–♭II cada 16: cada parte sobre un solo acorde). Las tranquilas, sobre la raíz;
    el clímax con las fuertes; el rise sube; sin repetir las de las 3 partes anteriores."""
    r = random.Random(f"arcos:{seed}:armonia")
    recientes = []
    for k, (c, texto) in enumerate(plan):
        t = ts[k]
        grupo = (PROG_FUERTES if t == "climax" else PROG_SUBEN if t == "rise"
                 else PROG_QUIETAS if t in ("intro", "intro_bombo", "break", "bajada", "outro") else PROG_MUEVEN)
        opciones = [x for x in grupo if x not in recientes[-3:]] or list(grupo)
        prog = r.choice(opciones)
        recientes.append(prog)
        extra = c.get("_parte")
        c = copy.deepcopy(c)
        c["pads"].update(progresion=prog, cambia_cada=4 if t not in ("intro", "break", "outro") else 8, azar=False)
        c = normalizar(c)
        if extra is not None:
            c["_parte"] = extra
        plan[k] = (c, texto + f" · armonía {prog.replace('_', '–')}")


# --- Que suene escrito (ejemplo «B - con frases y entradas») ---

def _escribir(plan, ts, roles):
    """Frases de 4 compases que rematan y resuelven en el último compás (A A A' B: el generador
    arma A-B-A-C con el remate fuerte al final, cerca de la raíz); antes del clímax la frase queda
    en tensión y el último compás va a un acorde que resuelve en el uno del clímax; el bajo calla
    los últimos pasos antes de cada cambio (8 antes del clímax, 4 en el resto); y la voz que
    entra anticipa una nota en el paso 11 del compás anterior. Los campos de la parte (tensión,
    anticipa) van en `cfg["_parte"]`, que la app copia a la parte."""
    for k, (c, texto) in enumerate(plan):
        c = copy.deepcopy(c)
        t = ts[k]
        sig = ts[k + 1] if k + 1 < len(ts) else None
        for m, rol in (roles[k] if isinstance(roles, list) else roles).items():
            if m.startswith("sec") and rol in ("lead", "contra", "climax"):
                x = c["secuencia"][int(m[3:])]
                x["frase"] = 4
                x["remate"] = 0.2 if t == "rise" else (0.9 if t == "climax" else 0.8)
        if c["bajo"]["activo"]:
            c["bajo"]["calla_antes"] = 0 if sig is None else (8 if sig == "climax" else 4)
        c = normalizar(c)
        antes = plan[k - 1][0] if k else None
        entra = antes is not None and any(c["secuencia"][i]["activa"] and not antes["secuencia"][i]["activa"]
                                          for i in range(min(len(c["secuencia"]), len(antes["secuencia"]))))
        tension = t == "rise" and sig == "climax"
        c["_parte"] = {"tension": tension, "anticipa": bool(entra) and ts[k - 1] not in ("break", "bajada"),
                       "resolver": sig is not None and not tension}
        plan[k] = (c, texto)


TIPO_TEXTO = {"intro": "intro: el lead con pocas notas", "intro_bombo": "entra el bajo con el bombo", "groove": "groove",
              "build": "build", "break": "break: la frase sola", "rise": "rise: tensión hacia el clímax",
              "climax": "clímax", "bajada": "bajada: se va el lead", "outro": "outro: las voces se van"}


# --- Dentro de la parte: los sonidos se suman de a poco, en los remates (ejemplo B) ---

def _retener(idx, n, datos):
    """Agrega a `datos` que la secuencia `idx` (de `n`) quede con estos ajustes."""
    lista = datos.setdefault("secuencia", [{} for _ in range(n)])
    lista[idx].update(datos.pop("_sec", {}))
    return datos


def _linea_interna(plan, ts, roles, partes, seed, propias=None):
    """Cada parte evoluciona por dentro, en los bordes de las frases de 4 compases (justo después
    del remate): la voz nueva entra a mitad (con su nota anticipada en el compás anterior), si
    entran dos, la primera en el compás 5; en el último cuarto llega una novedad; el gancho entra
    a mitad del rise; el clímax suma su novedad a mitad; en el outro las voces se van. La escena
    de la parte queda con todo lo que suena en ella y los cambios solo lo retienen hasta su
    compás (campo de parte «cambios»)."""
    r = random.Random(f"arcos:{seed}:dentro")
    previa = None
    lista_arcos = arcos(ts)
    todos = roles
    for k, (c, texto) in enumerate(plan):
        roles = todos[k] if isinstance(todos, list) else todos
        t = ts[k]
        # el texto: el arco y el tipo, más lo que de verdad cambió (no lo que planeaba la formación)
        a = next((i for i, idx in enumerate(lista_arcos) if k in idx), 0)
        quedan = [x for x in texto.split(" · ")[1:] if x.startswith(("armonía ", "otro motivo", "otro tema", "bajo ", "giro:", "+1 semitono", "una voz sube de octava", "se diferencia"))]
        texto = " · ".join([f"Arco {a + 1}", TIPO_TEXTO.get(t, t)] + quedan)
        largo = int(partes[k].get("compases", 16)) if k < len(partes) else 16
        if largo < 8:
            continue
        q, mitad = largo // 4, largo // 2
        n = len(c["secuencia"])
        antes = plan[k - 1][0] if k else None
        orden = prioridad(t, 0)
        rango = lambda m: orden.index(roles[m]) if roles[m] in orden else 99
        entran = sorted((m for m in roles if m.startswith("sec") and _activo(c, m)
                         and (antes is None or not antes["secuencia"][int(m[3:])]["activa"])), key=rango)
        cambios, notas = [], []
        if t in ("groove", "build", "intro_bombo") and entran:
            # la respuesta que recién entra necesita espacio para presentarse: si la pregunta
            # tomaba 3 de cada 4 compases, en esta parte toma 2
            if any(x.get("turno") == "frase" for x in c["secuencia"] if x["activa"]):
                c = copy.deepcopy(c)
                for y in c["secuencia"]:
                    y["turno"] = "dos" if y["turno"] == "frase" else y["turno"]
            tiempos = [mitad] if len(entran) == 1 else [q, mitad, 3 * q][:len(entran)]
            for m, cuando in zip(entran, tiempos):
                cambios.append({"desde": 0, "hasta": cuando, "datos": {"secuencia": [{"activa": False} if i == int(m[3:]) else {} for i in range(n)]}})
                notas.append(f"{c['secuencia'][int(m[3:])]['nombre']} entra en el compás {cuando + 1}")
        elif t == "rise":
            gancho = [m for m in entran if roles[m] == "climax"]
            for m in gancho[:1]:
                cambios.append({"desde": 0, "hasta": mitad, "datos": {"secuencia": [{"activa": False} if i == int(m[3:]) else {} for i in range(n)]}})
                notas.append(f"el gancho entra en el compás {mitad + 1}")
        elif t == "outro":
            van = sorted((m for m in roles if m.startswith("sec") and _activo(c, m)), key=rango, reverse=True)
            for j, m in enumerate(van[:2]):
                if len(van) == 1:
                    j = 1   # la última voz se va recién en el último cuarto
                cambios.append({"desde": mitad + j * q, "datos": {"secuencia": [{"activa": False} if i == int(m[3:]) else {} for i in range(n)]}})
                notas.append(f"{c['secuencia'][int(m[3:])]['nombre']} se va en el compás {mitad + j * q + 1}")
        # la novedad: en el último cuarto (a mitad en el clímax, o si no entra nadie), sobre una voz
        # que ya sonaba. En el psy cada parte trae algo nuevo: si las novedades del carácter no
        # sirven en esta parte, se usa cualquiera (antes muchas partes quedaban sin novedad)
        if t in ("groove", "build", "climax", "intro_bombo"):
            cuando = mitad if t == "climax" or not cambios else 3 * q
            por_rol = {roles[m]: m for m in roles if m.startswith("sec") and _activo(c, m) and m not in entran}
            todas = [(nom, rol, fn) for nom, (rol, txt, fn) in formacion.NOVEDADES.items() if rol in por_rol]
            suyas = [o for o in todas if o[0] != previa and (not propias or o[0] in propias)]
            otras = [o for o in todas if o[0] != previa and o not in suyas]
            r.shuffle(suyas)
            r.shuffle(otras)
            for nom, rol, fn in suyas + otras + [o for o in todas if o[0] == previa]:
                m = por_rol[rol]
                i = int(m[3:])
                previo = dict(c["secuencia"][i])
                prueba = copy.deepcopy(c)
                fn(prueba["secuencia"][i])
                prueba = normalizar(prueba) | {"_parte": c.get("_parte")}
                octs = [prueba["secuencia"][int(x[3:])]["octava"] for x in roles
                        if x.startswith("sec") and _activo(prueba, x) and roles[x] != "pulso"]
                if len(octs) != len(set(octs)):
                    continue   # la novedad juntaría dos voces en la misma octava: otra
                diff = {kk: previo[kk] for kk, v in prueba["secuencia"][i].items() if kk in previo and previo[kk] != v}
                if not diff:
                    continue
                c = prueba
                previa = nom
                cambios.append({"desde": 0, "hasta": cuando, "datos": {"secuencia": [diff if j == i else {} for j in range(n)]}})
                notas.append(f"{c['secuencia'][i]['nombre']} {formacion.NOVEDADES[nom][1]} en el compás {cuando + 1}")
                break
        extra = dict(c.get("_parte") or {})
        extra["cambios"] = json.dumps(cambios, ensure_ascii=False) if cambios else ""
        if any(x.get("hasta") for x in cambios):
            extra["anticipa"] = True
        c = dict(c, _parte=extra)
        plan[k] = (c, texto + ("" if not notas else " · " + ", ".join(notas)))


# --- Anti-repetición ---

FIGURAS_VARIAR = {"psytrance": ("octavas", "rafaga", "riff", "arpegio", "descenso", "mantra"),
                  "clasico": ("pedal", "ciclo", "acordes")}


def _variar_parte(c, roles, seed, rango):
    """Una novedad clara para una parte que se parece a otra: una voz que no es la protagonista
    cambia de idea (otra seed y otra figura) y el protagonista cambia la respuesta de su frase."""
    c = copy.deepcopy(c)
    r = random.Random(f"arcos:{seed}:variar")
    secs = sorted((m for m in roles if m.startswith("sec") and _activo(c, m)), key=rango)
    if not secs:
        return c, ""
    otras = secs[1:] or secs
    pref = [m for m in otras if roles[m] in ("climax", "contra", "adorno")] or otras
    m = r.choice(pref)
    x = c["secuencia"][int(m[3:])]
    x["seed"] = f"{x['seed']}~{r.randrange(1000):03d}"[-40:]
    figs = [f for f in FIGURAS_VARIAR.get(x["estilo"], ()) if f != x.get("figura")]
    if figs:
        x["figura"] = r.choice(figs)
    x["acentos"] = round(min(1.0, x.get("acentos", 0) + 0.25), 2)
    p = c["secuencia"][int(secs[0][3:])]
    p["variar"], p["remate"] = max(p.get("variar", 0), 0.6), max(p.get("remate", 0.5), 0.85)
    extra = c.get("_parte")
    c = _registros(normalizar(c), roles, rango)
    if extra is not None:
        c["_parte"] = extra
    return c, f"{x['nombre']} cambia de idea{' (' + x['figura'] + ')' if figs else ''}"


def _sin_repetir(plan, ts, roles, seed, umbral=0.88):
    """El filtro de partes parecidas, aplicado por el dado: varía la parte posterior de cada par
    que se parece demasiado (hasta 3 vueltas)."""
    for vuelta in range(3):
        hs = [huella(forma.foto({k: v for k, v in c.items() if k != "_parte"})) for c, _ in plan]
        pares = []
        for i in range(len(plan)):
            for j in range(i + 2, len(plan)):
                if ts[i] in ("rise", "break") or ts[j] in ("rise", "break") or not hs[i] or not hs[j]:
                    continue
                if len(hs[i] & hs[j]) / len(hs[i] | hs[j]) >= umbral:
                    pares.append(j)
        if not pares:
            return
        for j in sorted(set(pares)):
            R = roles[j] if isinstance(roles, list) else roles
            orden = prioridad(ts[j], 0)
            rango = lambda m, R=R: orden.index(R[m]) if R[m] in orden else 99
            c, txt = _variar_parte(plan[j][0], R, f"{seed}:{j}:{vuelta}", rango)
            if txt:
                plan[j] = (c, plan[j][1] + f" · se diferencia: {txt}")

def huella(datos):
    """Rasgos de una escena para comparar: qué suena y cómo."""
    if not datos or "secuencia" not in datos:
        return set()
    r = set()
    for i, s in enumerate(datos.get("secuencia") or []):
        if s.get("activa"):
            r |= {f"s{i}", f"s{i}:{s.get('estilo')}", f"s{i}:{s.get('figura')}", f"s{i}:seed:{s.get('seed')}",
                  f"s{i}:oct:{s.get('octava')}", f"s{i}:pulso:{s.get('pulso')}", f"s{i}:pos:{s.get('posicion')}",
                  f"s{i}:den:{round(float(s.get('densidad', 1)) * 4)}", f"s{i}:eco:{s.get('eco')}",
                  f"s{i}:ac:{round(float(s.get('acentos', 0)) * 4)}", f"s{i}:mut:{round(float(s.get('mutacion', 0)) * 10)}",
                  f"s{i}:sl:{round(float(s.get('slide', 0)) * 4)}", f"s{i}:var:{round(float(s.get('variar', 0)) * 4)}",
                  f"s{i}:des:{round(float(s.get('deslices', 0)) * 4)}", f"s{i}:lfo:{bool(s.get('lfo'))}"}
    for m in ("bajo", "pads", "dialogo", "fx", "texturas"):
        d = datos.get(m) or {}
        if d.get("activo"):
            r |= {m, f"{m}:{d.get('estilo', '')}", f"{m}:{d.get('seed', '')}", f"{m}:{d.get('progresion', '')}",
                  f"{m}:fan:{round(float(d.get('fantasmas', 0) or 0) * 4)}"}
    mu = datos.get("musica") or {}
    r.add(f"tono:{mu.get('tonica')}:{mu.get('escala')}")
    return r


def parecidas(cfg, umbral=0.88):
    """Pares de partes (no seguidas) que suenan casi igual: [(i, j, parecido)]."""
    partes, escenas = cfg.get("parte", []), cfg.get("escena", [])
    ts = tipos(partes)   # el rise y el break repiten a propósito lo de antes: no cuentan
    hs = []
    for p in partes:
        e = escenas[p["escena"]] if 0 <= p.get("escena", -1) < len(escenas) else None
        hs.append(huella(json.loads(e["datos"])) if e else set())
    res = []
    for i in range(len(partes)):
        for j in range(i + 2, len(partes)):
            a, b = hs[i], hs[j]
            if not a or not b or ts[i] in ("rise", "break") or ts[j] in ("rise", "break"):
                continue
            if partes[i].get("escena") == partes[j].get("escena"):
                x = 1.0
            else:
                x = len(a & b) / len(a | b)
            if x >= umbral:
                res.append((i, j, round(x, 2)))
    return res


def variar(cfg_parte, seed):
    """Una novedad clara para una parte que se parece a otra: cambia la idea de una voz que no
    sea la protagonista (otra seed y otra octava) y el bajo suma fantasmas."""
    c = copy.deepcopy(cfg_parte)
    r = random.Random(f"variar:{seed}")
    activas = [i for i, s in enumerate(c["secuencia"]) if s.get("activa")]
    texto = []
    if len(activas) > 1:
        i = r.choice(activas[1:])
        s = c["secuencia"][i]
        s["seed"] = f"{s.get('seed', '')}~{r.randrange(1000):03d}"[-40:]
        s["octava"] = max(-2, min(3, s["octava"] + r.choice((-1, 1))))
        s["posicion"] = "offbeat" if s.get("posicion") != "offbeat" else "todos"
        s["acentos"] = round(min(1.0, s.get("acentos", 0) + 0.3), 2)
        texto.append(f"{s.get('nombre', 'secuencia')}: otra idea, otra octava y {'a contratiempo' if s['posicion'] == 'offbeat' else 'en todas las semicorcheas'}")
    elif activas:
        s = c["secuencia"][activas[0]]
        s.update(variar=0.6, remate=0.8)
        texto.append(f"{s.get('nombre', 'secuencia')}: cambia la respuesta de la frase")
    if c["bajo"].get("activo"):
        c["bajo"]["fantasmas"] = max(c["bajo"].get("fantasmas", 0.0), 0.25)
        texto.append("bajo con fantasmas")
    return normalizar(c), " · ".join(texto) or "sin voces para variar"


def escena_para(cfg, nombre, energia):
    e = forma.escena_de(cfg, nombre)
    e["energia"] = energia
    return e
