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
import json
import random

from . import forma, formacion, mapas
from .config import normalizar

TIPOS = ("intro", "intro_bombo", "groove", "build", "break", "rise", "climax", "bajada", "outro")
SUBEN = ("intro", "intro_bombo", "groove", "build")
NOTAS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
MOTORES_EXTRA = ("bajo", "pads", "dialogo", "fx", "texturas")


def tipos(partes):
    """El tipo de cada parte: el que trae (estructura del editor) o el que se deduce (mapas)."""
    deducidos = mapas.tipos_de(partes)
    return [p.get("tipo") if p.get("tipo") in TIPOS else (deducidos[i] if deducidos[i] in TIPOS else "groove")
            for i, p in enumerate(partes)]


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


def motores_activos(cfg):
    """Los que participan por defecto: los marcados en Formación; si no hay, las secuencias que
    suenan y los motores prendidos; y si queda una sola voz, todas las secuencias y el bajo (un
    tema de una voz no tiene con qué evolucionar)."""
    marcados = [m for m in str(cfg.get("formacion", {}).get("motores", "")).split(",") if m and m != "armonia"]
    if marcados:
        return marcados
    secs = [f"sec{i}" for i, s in enumerate(cfg["secuencia"]) if s.get("activa")]
    res = secs + [m for m in MOTORES_EXTRA if cfg.get(m, {}).get("activo")]
    if len(res) < 2:
        res = [f"sec{i}" for i in range(len(cfg["secuencia"]))] + ["bajo"]
    return res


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
    """2.º arco: el contrapunto lleva la idea y el lead acompaña (fuera del clímax)."""
    c = copy.deepcopy(c)
    _por_rol(c, roles, "contra", lambda s: s.update(densidad=max(s["densidad"], 0.9), complementar=0.2, acentos=max(s["acentos"], 0.4)))
    _por_rol(c, roles, "lead", lambda s: s.update(densidad=round(max(0.35, s["densidad"] * 0.6), 2), complementar=0.6))
    return normalizar(c)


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
    "break": {"bajo", "pulso", "adorno", "contra", "climax", "fx"},   # queda el lead escaso, pads y texturas
    "rise": {"bajo", "adorno"},                                       # sube sin bajo; vuelve en el clímax
    "bajada": {"lead", "climax", "adorno"},                           # se va el gancho: groove sin melodía
    "outro": {"lead", "climax", "adorno", "contra", "dialogo", "fx"},  # bajo, pulso y pads
}


def _orden_entrada(roles, f, seed, primero_fuera=()):
    """Las voces que suben, en el orden en que entran (sin el gancho del clímax ni el bajo)."""
    entra = formacion._entradas(roles, 8, f, seed)
    ids = [m for m in sorted(roles, key=lambda m: (entra.get(m, 9), m)) if roles[m] not in ("climax", "bajo", "pads")]
    return [m for m in ids if roles[m] not in primero_fuera] + [m for m in ids if roles[m] in primero_fuera]


def quien_suena(roles, t, k, m, orden):
    """El conjunto de motores (de la formación) que suenan en una parte de tipo `t`; `k` de `m` es
    la posición entre las partes que suben del arco."""
    if t == "climax":
        return set(roles)
    if t in SALEN:
        return {mid for mid, r in roles.items() if r not in SALEN[t]}
    # sube: entra de a una voz (la última parte que sube ya las tiene todas, menos el gancho)
    n = 1 + round(k * (len(orden) - 1) / max(1, m - 1)) if orden else 0
    res = set(orden[:n]) | {mid for mid, r in roles.items() if r == "pads"}
    if t != "intro":
        res |= {mid for mid, r in roles.items() if r == "bajo"}
    return res


def _poner(c, roles, suenan):
    c = copy.deepcopy(c)
    for mid in roles:
        if mid.startswith("sec"):
            c["secuencia"][int(mid[3:])]["activa"] = mid in suenan
        elif mid in c:
            c[mid]["activo"] = mid in suenan
    return normalizar(c)


def evolucion_arcos(cfg, roles, partes, seed, semitono=False, estilo=""):
    """Por parte: (cfg, texto). `cfg` es la formación armada en el clímax."""
    ts = tipos(partes)
    plan = [None] * len(partes)
    lista = arcos(ts)
    f = formacion.de_la_seed(seed, estilo)
    for a, idx in enumerate(lista):
        sube = [k for k in idx if ts[k] in SUBEN]
        etapas = len(sube) + 1 + (1 if a else 0)
        evo = formacion.evolucion(cfg, roles, max(2, etapas), seed, variante=f":arco{a}" if a else "", estilo=estilo)
        if a:
            evo = evo[1:]   # el 2.º arco no vuelve a la intro: parte de una etapa más arriba
        e, ultima = 0, evo[0][1]
        climax_previos = 0
        for k in idx:
            t = ts[k]
            if t in SUBEN:
                c0, c1, texto = evo[min(e, len(evo) - 2)]
                plan[k] = (_relevo(c0, roles) if a else c0, f"Arco {a + 1} · {texto}")
                ultima, e = c1, e + 1
            elif t == "break":
                plan[k] = (_break(ultima, roles), f"Arco {a + 1} · break: sin bajo ni pulso, el lead escaso")
            elif t == "rise":
                plan[k] = (ultima, f"Arco {a + 1} · rise: lo de la etapa anterior, crecido")
            elif t == "climax":
                c = evo[-1][0] if not climax_previos else _otro_climax(evo[-1][0], roles)
                plan[k] = (c, f"Arco {a + 1} · " + ("clímax" if not climax_previos else "clímax: cambia la respuesta del lead"))
                climax_previos += 1
            else:   # bajada, outro
                x = 0.45 if t == "bajada" else 0.3
                c = formacion.con_intensidad(cfg, roles, x, seed)
                plan[k] = (c, f"Arco {a + 1} · {'bajada' if t == 'bajada' else 'outro'}: poca intensidad")
    # quién entra y quién sale en cada parte
    for a, idx in enumerate(lista):
        sube = [k for k in idx if ts[k] in SUBEN]
        orden = _orden_entrada(roles, f, seed + (f":arco{a}" if a else ""), ("lead",) if a else ())
        for k in idx:
            c, texto = plan[k]
            pos = sube.index(k) if k in sube else 0
            plan[k] = (_poner(c, roles, quien_suena(roles, ts[k], pos, len(sube), orden)), texto)
    if semitono:
        climax = [k for k, t in enumerate(ts) if t == "climax"]
        racha = [k for k in climax if lista and k in lista[-1]]
        if len(racha) >= 2:
            k = racha[-1]
            plan[k] = (_semitono(plan[k][0]), plan[k][1] + " · +1 semitono")
    return plan, ts, lista


# --- Anti-repetición ---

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
