"""Conversación de sintes: una frase corta repartida entre cuatro sonidos (MicroFreak, FM-1 y dos de la MC-101).

Una pregunta de un compás y una respuesta de otro, con aire entre medio, delay a 1/4 y mutaciones mientras suena. Va en la
escena (`escena.conv`, apagada de fábrica); `obra.compilar` la deja en `arreglo.conv` por zonas.

Dos partes:
  - Lo que se prepara al compilar (`preparar`): de quién es cada sonido, la armonía de cada compás y los parches.
  - Lo que se decide en vivo (`Charla`, dentro del Estudio): la frase de cada vuelta. La siguiente se arma un compás antes; si
    algo falla se repite la que iba. Un cambio de parche solo sale si cabe en un silencio: si no, sigue con el que tiene.

También puede sonar entera en una sola pista Drum de la MC-101 (`pads`): 16 pads seguidos, 4 por personaje, uno por palabra.

Reglas de oído (REGLAS.md): nunca dos golpes en pasos vecinos, ninguna repetición al lado de un golpe, el remate de la pregunta
y el primer golpe de la respuesta no se mueven ni los quita el aire.

  python3 -m pruebas.conversacion
"""
import json
import logging
import random
import re
import zlib

from . import microfreak, shrub_banco, shrub_modulo

log = logging.getLogger("goa")
PASO, COMPAS = 6, 96
VOCES = ("freak", "fm1", "mc1", "mc2")
NOMBRES = {"freak": "MicroFreak", "fm1": "FM-1", "mc1": "MC-101 A", "mc2": "MC-101 B"}
LETRA = {"k": "freak", "f": "fm1", "a": "mc1", "m": "mc2"}
CON_PARCHES = ("freak", "fm1")
# Los grados que toca cada sonido, desde la raíz del acorde: cada uno en su registro.
GRADOS = {"freak": (0, 4, 0, 2), "fm1": (4, 2, 5, 4), "mc1": (0, 2, 1, 0), "mc2": (7, 4, 9, 6)}
# «paso sonido», * = con delay
PREGUNTAS = ("10a* 12k", "7m 10a* 12k", "4a 7m 10f*", "1a 4m 7f 10m* 12k", "10m* 12k", "2k* 6f 10m*", "3m 6a 10f*", "0a 5f 10a*")
RESPUESTAS = ("0m* 6k*", "0m* 6a* 10k", "0m* 6f* 8k", "0a* 6f* 8k", "0m* 2k", "10k*", "0m* 2k 10f*", "4a* 10m*")
MAX_BOLSA = 8
# En una sola pista Drum: el primer pad de cada uno. Un pad tiene su altura fija: no sigue los acordes.
PADS = {"mc1": 0, "fm1": 4, "mc2": 8, "freak": 12}
PAD_LARGO = 16            # pasos que se deja sonar un pad, para que salga entero aunque no esté en ONESHOT
CALLA = 3                 # pulsos de silencio antes de cambiar un parche
LARGA = 8                 # un FX dura hasta el próximo golpe, y no más que estos pasos


def _n(x, defecto, lo, hi):
    return max(lo, min(hi, int(x))) if isinstance(x, (int, float)) and not isinstance(x, bool) and x == x else defecto


def _de(x, ops, defecto):
    return x if not isinstance(x, bool) and x in ops else defecto


def lee(texto):
    r = [None] * 16
    for s, v, e in re.findall(r"(\d+)(\w)(\*?)", texto):
        r[int(s)] = {"v": LETRA[v], "e": bool(e)}
    return r


def _mitad(xs):
    r = [None] * 16
    for i, c in enumerate(xs[:16] if isinstance(xs, list) else []):
        if isinstance(c, dict) and c.get("v") in VOCES:
            r[i] = {"v": c["v"], "e": bool(c.get("e"))}
            if isinstance(c.get("n"), int) and not isinstance(c["n"], bool):
                r[i]["n"] = c["n"] % 4
            if isinstance(c.get("fx"), int) and not isinstance(c["fx"], bool) and 0 <= c["fx"] < MAX_BOLSA and c["v"] in CON_PARCHES:
                r[i]["fx"] = c["fx"]                  # este golpe, siempre con ese FX. Sin «fx», se sortea
    return r


def _canal(pid):
    """Un sonido de la MC-101 sin pista propia: «canal:3» → 3. Si no, 0."""
    m = re.fullmatch(r"canal:(\d+)", pid)
    return int(m[1]) if m and 1 <= int(m[1]) <= 16 else 0


def salida_mc(pistas):
    """Por dónde se le habla a la MC-101: por donde va su looper o su batería; si no, por la pista que la nombre."""
    ps = [p for p in pistas if p.get("salida")]
    return next((p["salida"] for p in ps if p.get("tipo") in ("looper", "kit")), "") or next((p["salida"] for p in ps if re.search(r"mc-?101", p["salida"], re.I)), "") or "MC-101"


def validar(d, ids=None):
    """La conversación de una escena, limpia, o None. `ids`: las pistas que existen."""
    if not isinstance(d, dict):
        return None
    voces = {}
    for v in VOCES:
        x = (d.get("voces") or {}).get(v) if isinstance(d.get("voces"), dict) else None
        x = x if isinstance(x, dict) else {}
        pid = str(x.get("pista") or "")[:24]
        voces[v] = {"pista": pid if ids is None or pid in ids or v not in CON_PARCHES and _canal(pid) else "", "oct": _n(x.get("oct"), 0, -3, 3), "nivel": _n(x.get("nivel"), 100, 10, 127),
                    "larga": bool(x.get("larga", v == "freak"))}
    bolsas = {}
    for v, mod in (("freak", microfreak), ("fm1", shrub_modulo)):
        xs = (d.get("bolsas") or {}).get(v) if isinstance(d.get("bolsas"), dict) else None
        bolsas[v] = [p for p in (mod.validar(x) for x in (xs if isinstance(xs, list) else [])[:MAX_BOLSA]) if p]
    y = d.get("pads") if isinstance(d.get("pads"), dict) else {}
    return {"on": d.get("on") is True, "pads": {"canal": _n(y.get("canal"), 0, 0, 15), "desde": _n(y.get("desde"), 36, 0, 112)}, "q": _mitad(d.get("q")), "r": _mitad(d.get("r")), "cada": _de(d.get("cada"), (2, 4, 8), 4), "espera": _de(d.get("espera"), (0, 1), 0),
            "aire": _n(d.get("aire"), 0, 0, 100), "fb": _n(d.get("fb"), 80, 0, 95), "brillo": _n(d.get("brillo"), 50, 0, 100), "mcada": _de(d.get("mcada"), (0, 1, 2, 4, 8), 2),
            "cuanto": _n(d.get("cuanto"), 40, 0, 100), "scada": _de(d.get("scada"), (1, 2, 4, 8), 1), "seed": _n(d.get("seed"), 1, 0, 999999),
            "suelto": d.get("suelto", True) is not False, "lq": bool(d.get("lq")), "lr": bool(d.get("lr")), "voces": voces, "bolsas": bolsas}


def validar_zonas(xs, ids, total):
    """`arreglo.conv`: [{esc, desde, compases, c}] sin encimarse."""
    res, fin = [], 0
    for x in sorted((x for x in (xs if isinstance(xs, list) else [])[:256] if isinstance(x, dict)), key=lambda x: _n(x.get("desde"), 0, 0, 4096)):
        c, a = validar(x.get("c"), ids), _n(x.get("desde"), 0, 0, 4096)
        n = min(_n(x.get("compases"), 1, 1, 256), total - a)
        if c and c["on"] and a >= fin and n > 0:
            res.append({"esc": str(x.get("esc") or "")[:16], "desde": a, "compases": n, "c": c})
            fin = a + n
    return res


def frase_nueva(parte, suelto=True, antes=None, rng=None):
    """Otra pregunta («q») o respuesta («r»), distinta de la que había. `suelto` False: todo en pasos pares, más firme."""
    rng = rng or random.Random()
    lista = PREGUNTAS if parte == "q" else RESPUESTAS
    forma = lambda m: [(i, c["v"], c["e"]) for i, c in enumerate(m or []) if c]   # noqa: E731
    for _ in range(20):
        m = lee(rng.choice(lista))
        if parte == "q":
            a = ["fm1", "mc1", "mc2"]
            b = a[:]
            rng.shuffle(b)
            cambio = dict(zip(a, b))
            m = [c and dict(c, v=cambio.get(c["v"], c["v"])) for c in m]
        if not suelto:
            r = [None] * 16
            for i, c in enumerate(m):
                if c:
                    r[i - i % 2] = c
            m = r
        if forma(m) != forma(_mitad(antes)):
            break
    return m


# --- La frase --------------------------------------------------------------------------------------------------
def largo(c):
    return c["cada"] * 16


def donde_r(c):
    return 32 if c["espera"] and c["cada"] > 2 else 16


def lista(f):
    return [dict(c, k=k, i=i) for k in "qr" for i, c in enumerate(f[k]) if c]


def copia(f):
    return {k: [c and dict(c) for c in f[k]] for k in "qr"}


def pilares(l):
    """Los dos que sostienen la frase: el remate de la pregunta y el primer golpe de la respuesta."""
    u = None
    for j, x in enumerate(l):
        if x["k"] == "q" and (x["e"] or u is None):
            u = j
    return {j for j in (u, next((j for j, x in enumerate(l) if x["k"] == "r"), None)) if j is not None}


def _suerte(*x):
    return zlib.crc32(":".join(map(str, x)).encode()) * 2654435761 % 2**32 / 2**32


def _nota0(x, j, c):
    return x.get("n", (j + c["seed"]) % 4)


def callados(f, c):
    """{(mitad, paso)}: lo que saca el aire, de a uno y siempre en el mismo orden. Nunca los pilares."""
    l = lista(f)
    p = pilares(l)
    o = sorted((x for j, x in enumerate(l) if j not in p), key=lambda x: _suerte(x["k"], x["i"]))
    return {(x["k"], x["i"]) for x in o[round(len(o) * (1 - c["aire"] / 100)):]}


def mutar(f, c, rng, voces=VOCES):
    """(frase, [lo que cambió]). Parte de lo que suena y cambia de a poco. Nunca queda igual, no junta dos golpes y no mueve los
    pilares. Una mitad fija («lq», «lr») no se toca."""
    d, libre, L, R = c["cuanto"] / 100, [k for k in "qr" if not c["l" + k]], largo(c), donde_r(c)
    sintes, base0 = [v for v in voces if v != "freak"], len(lista(c))
    if not libre or not lista(f):
        return copia(f), []
    for _ in range(12):
        m, l, ch = copia(f), lista(f), []
        p, quedan = pilares(l), len(l)
        ocupa = {x["i"] + (R if x["k"] == "r" else 0) for x in l}

        def cabe(k, i, sin=None):
            s = i + (R if k == "r" else 0)
            return 0 <= i < 16 and not any((s + e) % L in ocupa - {sin} for e in (-1, 0, 1))
        for j, x in enumerate(l):
            if x["k"] not in libre or rng.random() > .15 + d * .65:
                continue
            k, i, q = x["k"], x["i"], rng.random()
            s, cel = i + (R if k == "r" else 0), m[x["k"]][x["i"]]
            if q < .4 or d < .2 and q < .6:
                cel["n"] = (_nota0(x, j, c) + 1 + rng.randrange(3)) % 4
                ch.append(f"{k}{i}")
            elif q < .7:
                otras = [v for v in sintes if v != x["v"]] if x["v"] != "freak" else []
                if otras:
                    cel["v"] = rng.choice(otras)
                    cel.pop("fx", None)
                    ch.append(f"{k}{i}")
            elif j in p:
                continue
            elif q < .88:
                n = i + rng.choice((-2, 2))
                if cabe(k, n, s):
                    m[k][n], m[k][i] = cel, None
                    ocupa = ocupa - {s} | {s + n - i}
                    ch.append(f"{k}{n}")
            elif quedan > max(3, base0 - 2):
                m[k][i] = None
                ocupa.discard(s)
                quedan -= 1
                ch.append("-")
        if quedan < base0 + 1 and rng.random() < d * .6 and voces:
            k, i = ("r" if "r" in libre and (rng.random() < .65 or "q" not in libre) else "q"), 2 * rng.randrange(8)
            if cabe(k, i) and not _adelanta(m, k, i, f):
                m[k][i] = {"v": rng.choice(list(voces)), "e": rng.random() < .4, "n": rng.randrange(4)}
                ch.append(f"{k}{i}")
        if ch:
            return m, ch
    return copia(f), []


def _adelanta(m, k, i, f):
    """¿Ese golpe nuevo le quitaría el lugar a un pilar (antes del primero de la respuesta, o después del remate)?"""
    l = lista(f)
    suyos = [l[j]["i"] for j in pilares(l) if l[j]["k"] == k]
    return bool(suyos) and (i < suyos[0] if k == "r" else i > suyos[0])


def golpes(f, c, fx=None):
    """Lo que suena en una vuelta: [{s (paso), v, e, n, g (grado), k, i, fx}]. Nunca la misma altura dos veces seguidas."""
    fuera, R, res, antes = callados(f, c), donde_r(c), [], None
    for j, x in enumerate(lista(f)):
        if (x["k"], x["i"]) in fuera:
            continue
        ops, n = GRADOS[x["v"]], _nota0(x, j, c)
        alto = lambda n: PADS[x["v"]] + n if c["pads"]["canal"] else ops[n] + 7 * c["voces"][x["v"]]["oct"]   # noqa: E731,B023
        if alto(n) == antes:
            n = next((y for y in ((n + e) % 4 for e in (1, 2, 3)) if alto(y) != antes), n)
        antes = alto(n)
        res.append({"s": x["i"] + (R if x["k"] == "r" else 0), "v": x["v"], "e": x["e"], "n": n, "g": ops[n], "k": x["k"], "i": x["i"], "fx": (fx or {}).get(f"{x['k']}{x['i']}", 0)})
    return sorted(res, key=lambda h: h["s"])


def repeticiones(h, hits, L, fb, desde=0, pads=False):
    """Los pasos donde repite el delay de un golpe: [(paso, fuerza)], cada 1/4. Se corta antes de quedar al lado de otro golpe.
    `pads`: todos suenan a la vez en la pista Drum, así que nadie corta las repeticiones de nadie."""
    res, s, g = [], h["s"] + 4, .7
    mios = {x["s"] for x in hits if x is not h}
    suyo = min((x["s"] for x in hits if x is not h and x["v"] == h["v"] and x["s"] > h["s"]), default=10**6) if h["v"] in CON_PARCHES and not pads else 10**6
    while h["e"] and fb > 0 and g > .05 and s < L - 1 and s < suyo:
        if s - 1 in mios or s + 1 in mios:
            break
        if s >= desde and s not in {x["s"] for x in hits if x["v"] == h["v"]}:
            res.append((s, g))
        s, g = s + 4, g * fb / 100
    return res


def planear(z, f, fx, previa, puesto):
    """Una vuelta lista para tocar. → {"t": {pulso: [acción]}, "golpes", "puesto" (con qué parche termina cada máquina)}.
    Acciones: ("nota", voz, grado, fuerza, largo) · ("fx", voz, nota sobre la raíz, fuerza, largo) · ("parche", voz, cuál) · ("vol", voz, 0-1) ·
    ("pad", voz, nota, fuerza, largo)."""
    c = z["c"]
    L, hits, plan, puesto = largo(c), golpes(f, c, fx), {}, dict(puesto)
    # Lo que viene sonando de la vuelta anterior, visto desde esta: sus repeticiones siguen si no chocan.
    pads = bool(c["pads"]["canal"])
    viejos = [dict(h, s=h["s"] - L) for h in previa or []]
    todos = viejos + hits
    notas = [{"s": h["s"], "v": h["v"], "h": h, "f": 1.0 if h["e"] else .85, "eco": False} for h in hits]
    for h in todos:
        notas += [{"s": s, "v": h["v"], "h": h, "f": g, "eco": True} for s, g in repeticiones(h, todos, L, c["fb"], pads=pads) if s >= 0]
    for v in VOCES:
        if not z["dest"].get(v):
            continue
        xs, x0 = sorted((x for x in notas if x["v"] == v), key=lambda x: x["s"]), c["voces"][v]
        todo = sorted({h["s"] for h in hits} | {L})
        for n in xs:
            h, t = n["h"], n["s"] * PASO
            if n["eco"]:
                d = PASO
            elif x0["larga"] and not h["e"]:
                d = min(LARGA, next(s for s in todo if s > n["s"]) - n["s"]) * PASO - 2
            else:
                d = round((1.4 if h["e"] else .7) * PASO)
            n.update(t=t, d=d)
        if pads:
            for i, n in enumerate(xs):
                otra = next((m["t"] for m in xs[i + 1:] if m["h"]["n"] == n["h"]["n"]), 10**6)
                fuerza = max(1, min(127, round((112 if n["h"]["e"] else 100) * n["f"] * x0["nivel"] / 100)))
                plan.setdefault(n["t"], []).append(("pad", v, c["pads"]["desde"] + PADS[v] + n["h"]["n"], fuerza, max(2, min(PAD_LARGO * PASO, otra - n["t"] - 1))))
            continue
        for n, m in zip(xs, xs[1:]):
            n["d"] = max(2, min(n["d"], m["t"] - n["t"] - 1))
        bolsa = z["parches"].get(v) or []
        va = puesto.get(v, 0) if bolsa else 0
        quedan, cambios = [], []
        for n in xs:
            quiere = n["h"]["fx"] % len(bolsa) if bolsa and not n["eco"] else va
            if bolsa and quiere != va:
                # Solo si cabe en un silencio: se sueltan antes las repeticiones, pero nunca un golpe.
                t0 = n["t"] - _demora(z, v, va, quiere)
                while quedan and quedan[-1]["eco"] and quedan[-1]["t"] + 3 > t0 - CALLA:
                    quedan.pop()
                if t0 >= 0 and (not quedan or quedan[-1]["t"] + PASO // 2 <= t0 - CALLA):
                    if quedan:
                        quedan[-1]["d"] = min(quedan[-1]["d"], t0 - CALLA - quedan[-1]["t"])
                    cambios.append((t0, quiere))
                    va = quiere
            n["p"] = va
            quedan.append(n)
        for t0, cual in cambios:
            plan.setdefault(t0, []).append(("parche", v, cual))
        for n in quedan:
            fuerza = round((112 if n["h"]["e"] else 100) * n["f"] * x0["nivel"] / 100)
            fuerza = max(1, min(127, fuerza))
            fk = bolsa[n["p"]]["p"] if v == "freak" and bolsa else None
            if fk:
                plan.setdefault(max(0, n["t"] - 2), []).append(("vol", v, n["f"] if n["eco"] else 1.0))
                partida = {k: b for k, b in bolsa[n["p"]]["pares"] if k in bolsa[n["p"]]["mueve"]}
                if partida:
                    plan.setdefault(max(0, n["t"] - 2), []).append(("mueve", v, [[k, b] for k, b in partida.items()]))
            if fk and fk.get("fx") and not n["eco"]:
                for a, nota, vel, d in microfreak.notas_fx(fk, n["d"], 0, (0,)):
                    plan.setdefault(n["t"] + a, []).append(("fx", v, nota + 12 * x0["oct"], max(1, min(127, vel * fuerza // 112)), d))
            else:
                plan.setdefault(n["t"], []).append(("nota", v, n["h"]["g"], fuerza, n["d"]))
            if fk and not n["eco"]:
                por = {}
                for a, k, b in microfreak.curva(bolsa[n["p"]]["p"], n["d"]):
                    if a:
                        por.setdefault(a, []).append([k, b])
                for a, ps in por.items():
                    plan.setdefault(n["t"] + a, []).append(("mueve", v, ps))
        if bolsa:
            puesto[v] = va
    return {"t": plan, "golpes": hits, "puesto": puesto}


def _demora(z, v, a, b):
    """Con cuántos pulsos hay que partir para que el parche llegue entero antes del golpe."""
    x, y = z["parches"][v][a]["pares"], z["parches"][v][b]["pares"]
    if v == "fm1":
        return shrub_modulo._antes(x, y, z["dest"][v][0], z["pulso"])
    viejo = dict(map(tuple, x))
    return int(sum(viejo.get(k) != w for k, w in y) * .0045 / z["pulso"]) + 3


def sortear(z, f, antes, rng):
    """{"q10": cuál}: el FX de cada golpe. El fijo manda; los demás salen de la bolsa sin repetir el anterior de esa máquina."""
    res, ultimo = {}, {}
    for x in lista(f):
        n = len(z["parches"].get(x["v"]) or [])
        if not n:
            continue
        k = f"{x['k']}{x['i']}"
        if "fx" in x:
            res[k] = x["fx"] if x["fx"] < n else 0
        else:
            no = {ultimo.get(x["v"]), (antes or {}).get(k)}
            ops = [i for i in range(n) if i not in no] or [i for i in range(n) if i != ultimo.get(x["v"])] or [0]
            res[k] = rng.choice(ops)
        ultimo[x["v"]] = res[k]
    return res


# --- Al compilar -------------------------------------------------------------------------------------------------
def _con_brillo(v, p, brillo):
    """El parche con su filtro más abierto o más cerrado. En la mitad queda tal cual."""
    k = (brillo - 50) / 50
    if not k:
        return p
    if v == "fm1":
        x = p["v"].get("corte")
        return p if not isinstance(x, (int, float)) else dict(p, v=dict(p["v"], corte=round(max(0.0, min(1.0, x + .25 * k)), 4)))
    abre = lambda x: max(0, min(100, x + 25 * k))   # noqa: E731
    return dict(p, v=dict(p["v"], cut=abre(p["v"]["cut"])), mueve=[dict(m, de=abre(m["de"]), a=abre(m["a"])) if m["p"] == "cut" else m for m in p["mueve"]])


def _sin(mensajes, tipo, dest, a, b):
    """Saca los parches de esa máquina en [a, b)."""
    for t in [t for t in mensajes if a <= t < b]:
        mensajes[t] = [m for m in mensajes[t] if not (m[1] == tipo and (m[0], m[2]) == dest)]


def preparar(a, eventos, mensajes, autos, pistas, hay_solo, armonia, ton_de, cutoff_de):
    """Las zonas listas para tocar. Ahí callan las secuencias de las pistas que conversan, y sus parches vuelven al salir.
    `armonia(compás)` → (tónica, raíz del acorde, Tonalidad) o None; `ton_de()` la de casa; `cutoff_de(pista)` el CC de su filtro."""
    zonas = []
    bpm = (a.get("tema") or {}).get("bpm") or 140
    pulso = 60 / bpm / 24
    vivos = {t: list(ms) for t, ms in mensajes.items() if any(m[1] in ("freak", "shrub") for m in ms)}
    propias = None
    for x in a.get("conv") or []:
        c, ini, fin = x["c"], x["desde"] * COMPAS, (x["desde"] + x["compases"]) * COMPAS
        dest, parches, hasta, brillo = {}, {}, {}, []
        d = (salida_mc(pistas.values()), c["pads"]["canal"] - 1)
        libre = c["pads"]["canal"] and not any(p.get("tipo", "notas") != "notas" and (p.get("salida"), p.get("canal", 0) - 1) == d for p in pistas.values())
        if libre:                                   # (donde ya toca la batería o el looper no se mete)
            dest, hasta = dict.fromkeys(VOCES, d), dict.fromkeys(VOCES, fin)
            microfreak.cortar(eventos, d, ini, fin)
        for v in () if c["pads"]["canal"] else VOCES:
            pid = c["voces"][v]["pista"]
            p = pistas.get(pid) or (_canal(pid) and {"salida": salida_mc(pistas.values()), "canal": _canal(pid), "solo": True})
            if not p or not p.get("salida") or p.get("mute") or (hay_solo and not p.get("solo")) or p.get("tipo", "notas") != "notas":
                continue
            d = dest[v] = (p["salida"], p["canal"] - 1)
            microfreak.cortar(eventos, d, ini, fin)
            hasta[v] = fin
            es = microfreak.es_freak(p) if v == "freak" else shrub_modulo.es_fm1(p) if v == "fm1" else False
            bolsa = [_con_brillo(v, y, c["brillo"]) for y in c["bolsas"].get(v) or []] if es else []
            if not bolsa:
                if c["brillo"] != 50:                      # sin parches de Yantra: el filtro va por su CC
                    cc, k = cutoff_de(p), (c["brillo"] - 50) / 50
                    vuelve = 110
                    for t in sorted(autos):
                        if t >= fin:
                            break
                        for y in autos[t]:
                            if (y[2], y[3], y[1]) == (*d, cc):
                                vuelve = int(y[4])
                        if t >= ini:
                            autos[t] = [y for y in autos[t] if (y[2], y[3], y[1]) != (*d, cc)]
                    brillo.append((*d, cc, round(110 + (17 if k > 0 else 80) * k), vuelve))
                continue
            if v == "freak":
                parches[v] = [{"p": y, "pares": microfreak.pares(y), "mueve": {microfreak.PARAMS[m["p"]][0] for m in y["mueve"] if m["on"]}} for y in bolsa]
                antes, tipo, estado = microfreak.ANTES, "freak", microfreak.estado_en
                sale = antes
            else:
                propias = shrub_banco.elegir("") if propias is None else propias
                parches[v] = [{"p": y, "pares": shrub_modulo.lista(y, propias, bpm, p.get("nivel", 100))} for y in bolsa]
                antes, tipo, estado, sale = 24, "shrub", shrub_modulo.estado_en, 24
            hasta[v] = fin - sale
            _sin(mensajes, tipo, d, max(0, ini - antes), fin - sale)
            entra = ini - (antes if v == "freak" else shrub_modulo._antes(estado(vivos, ini - antes).get(d), parches[v][0]["pares"], d[0], pulso))
            mensajes.setdefault(max(0, entra), []).append((d[0], tipo, d[1], parches[v][0]["pares"], 0))
            vuelve = estado(vivos, fin - sale).get(d)
            if vuelve:
                mensajes.setdefault(fin - sale, []).insert(0, (d[0], tipo, d[1], vuelve, 0))
        if not dest:
            continue
        alturas = []
        for k in range(x["desde"], x["desde"] + x["compases"]):
            _tonica, raiz, ton = armonia(k) or ton_de()
            raiz = ton.nota(55 + (raiz - 55) % 12, 0, "escala")
            alturas.append((raiz % 12, [ton.nota(raiz, g, "escala") for g in range(0, 15)]))
        zonas.append({"esc": x["esc"], "ini": ini, "fin": fin, "c": c, "dest": dest, "parches": parches, "hasta": hasta, "brillo": brillo, "alturas": alturas, "pulso": pulso,
                      "base": json.dumps([c["q"], c["r"], c["seed"]], sort_keys=True)})
    return zonas


# --- En vivo -------------------------------------------------------------------------------------------------------
class Charla:
    """Lo que se decide mientras suena. La llama `Estudio.tick`; todo con el candado del motor."""

    def __init__(self):
        self.st = None                # {esc, base, frase, cambios, fx, ronda, plan, previa, sig, listo}
        self.z = None                 # la zona que suena ahora
        self.puesto = {}              # máquina → cuál de su bolsa tiene puesto
        self.helado = False
        self.movidos = {}             # (salida, canal, cc) → valor al que vuelve
        self.bajitas = {}             # la MicroFreak, con el volumen bajado por una repetición: voz → destino
        self.suenan = []              # [(fin, salida, canal, nota)]
        self.salto = True
        self.azar = random.Random()

    def partir(self):
        """Play: parte de la frase escrita, salvo que esté congelada."""
        self.salto = True
        if not self.helado:
            self.st = None

    def zona_en(self, zonas, pos):
        return next((z for z in zonas if z["ini"] <= pos < z["fin"]), None)

    def parche(self, zonas, pos, salida, canal, pares):
        """Al dar la vuelta el loop: la máquina sigue con el FX que tenía, sin volver al primero."""
        z = self.zona_en(zonas, pos)
        for v, xs in (z or {}).get("parches", {}).items():
            if z["dest"][v] == (salida, canal):
                if self.st and self.st["esc"] == z["esc"] and self.puesto.get(v, 0) < len(xs):
                    return xs[self.puesto.get(v, 0)]["pares"]
                self.puesto[v] = 0
        return pares

    def se_queda(self, zonas, pos, loop, salida, canal):
        """La escena se repite en loop: al final no hace falta devolver el parche de la pista, porque vuelve a conversar."""
        z = self.zona_en(zonas, pos) if loop else None
        return bool(z) and loop[1] == z["fin"] and loop[0] >= z["ini"] and any(z["dest"][v] == (salida, canal) and pos >= z["hasta"][v] for v in z["parches"])

    def soltar(self, enviar):
        for (salida, canal, cc), v in self.movidos.items():
            enviar(salida, "control_change", canal, cc, v)
        for salida, canal in self.bajitas.values():
            enviar(salida, "freak", canal, [[microfreak.VOLUMEN, 32767]], 0)
        self.movidos, self.bajitas, self.suenan, self.salto = {}, {}, [], True

    # La vuelta siguiente: (frase, cambios, sorteo, plan)
    def _siguiente(self, z):
        st, c = self.st, z["c"]
        r, f, ch = st["ronda"] + 1, st["frase"], []
        if st["sig"]:
            f, ch = st["sig"], []
        elif not self.helado and c["mcada"] and r % c["mcada"] == 0:
            f, ch = mutar(f, c, self.azar, [v for v in VOCES if z["dest"].get(v)])
        fx = st["fx"]
        if not self.helado and r % c["scada"] == 0 or any(f"{x['k']}{x['i']}" not in fx for x in lista(f) if z["parches"].get(x["v"])):
            nuevo = sortear(z, f, fx, self.azar)
            fx = nuevo if not self.helado and r % c["scada"] == 0 else {**nuevo, **{k: v for k, v in fx.items() if k in nuevo}}
        return f, ch, fx, planear(z, f, fx, st["plan"]["golpes"], st["plan"]["puesto"])

    def _empezar(self, z):
        f = copia(z["c"])
        fx = sortear(z, f, None, self.azar)
        self.st = {"esc": z["esc"], "base": z["base"], "frase": f, "cambios": [], "fx": fx, "ronda": 0, "previa": [], "sig": None, "listo": None,
                   "plan": planear(z, f, fx, [], self.puesto)}

    def _rehacer(self, z):
        """Cambiaste algo mientras suena: lo que falta de esta vuelta ya va con lo nuevo."""
        st = self.st
        st["listo"] = None
        st["fx"] = {**sortear(z, st["frase"], st["fx"], self.azar), **{k: v for k, v in st["fx"].items() if not any("fx" in x and f"{x['k']}{x['i']}" == k for x in lista(st["frase"]))}}
        st["plan"] = planear(z, st["frase"], st["fx"], st["previa"], self.puesto)

    def antes(self, zonas, pos, enviar):
        """Antes de las notas de este pulso: entrar, salir, pasar de vuelta y cambiar parches."""
        z = self.zona_en(zonas, pos) if zonas else None
        if z is None:
            if self.z is not None:
                self.soltar(enviar)
                self.z = None
            return
        try:
            self._pulso(z, pos, enviar)
        except Exception:  # noqa: BLE001 — una vuelta que no sale no puede parar el reloj: sigue la que iba
            log.exception("Conversación: sigo con la vuelta que iba")
            if self.st:
                self.st["listo"], self.st["sig"] = None, None
        self.z, self.salto = z, False

    def _pulso(self, z, pos, enviar):
        L, rel = largo(z["c"]) * PASO, pos - z["ini"]
        t, entra = rel % L, self.z is None or self.z["esc"] != z["esc"]
        if entra:
            if self.z is not None:
                self.soltar(enviar)
            if not self.salto and rel == 0:
                self.puesto = {}                          # entró con el primer parche de cada bolsa
        if entra or self.z is not z or self.salto:
            quiero = {(s, ch, cc): (v, vuelve) for s, ch, cc, v, vuelve in z["brillo"]}
            for k, v in list(self.movidos.items()):
                if k not in quiero:
                    enviar(k[0], "control_change", k[1], k[2], v)
                    del self.movidos[k]
            for k, (v, vuelve) in quiero.items():
                enviar(k[0], "control_change", k[1], k[2], v)
                self.movidos[k] = vuelve
        st = self.st
        if st is None or st["esc"] != z["esc"]:
            self._empezar(z)
        elif st["base"] != z["base"]:                     # escribiste otra frase: desde ya
            st.update(base=z["base"], frase=copia(z["c"]), cambios=[], sig=None)
            self._rehacer(z)
        elif t == 0 or self.salto:                        # otra vuelta
            if self.salto:
                st["listo"], st["plan"] = None, dict(st["plan"], golpes=[], puesto=self.puesto)
            antes = st["plan"]["golpes"]
            f, ch, fx, plan = st["listo"][:4] if st["listo"] and st["listo"][4] is z else self._siguiente(z)
            st.update(frase=f, cambios=ch, fx=fx, plan=plan, previa=antes, ronda=st["ronda"] + 1, sig=None, listo=None)
        elif self.z is not z:
            self._rehacer(z)
        if t == L - COMPAS and not self.st["listo"]:       # la que viene, con un compás de ventaja
            self.st["listo"] = (*self._siguiente(z), z)
        for x in self.st["plan"]["t"].get(t, ()):
            if x[0] not in ("parche", "vol", "mueve") or pos >= z["hasta"].get(x[1], 0):
                continue
            salida, canal = z["dest"][x[1]]
            if x[0] == "parche":
                self.puesto[x[1]] = x[2]
                if x[1] == "fm1":
                    enviar(salida, "shrub", canal, z["parches"]["fm1"][x[2]]["pares"], 0)
                else:                                       # de a poco: una lista larga se manda dos veces y no alcanzaría
                    pares = z["parches"]["freak"][x[2]]["pares"]
                    for i in range(0, len(pares), 15):
                        enviar(salida, "freak", canal, pares[i:i + 15], 0)      # (la salida deja fuera lo que ya está puesto)
            elif x[0] == "vol":
                enviar(salida, "freak", canal, [[microfreak.VOLUMEN, round(32767 * x[2])]], 0)
                if x[2] < 1:
                    self.bajitas[x[1]] = (salida, canal)
                else:
                    self.bajitas.pop(x[1], None)
            else:
                enviar(salida, "freak", canal, x[2], 0)

    def notas(self, pos):
        """Las notas de este pulso: [(salida, canal, nota, fuerza, largo)]."""
        z, st = self.z, self.st
        self.suenan = [x for x in self.suenan if x[0] > pos]
        if z is None or st is None or not z["ini"] <= pos < z["fin"]:
            return []
        res, (pc, alturas) = [], z["alturas"][(pos - z["ini"]) // COMPAS]
        for x in st["plan"]["t"].get((pos - z["ini"]) % (largo(z["c"]) * PASO), ()):
            if x[0] not in ("nota", "fx", "pad") or x[1] not in z["dest"] or pos >= z["hasta"][x[1]]:
                continue
            if x[0] == "pad":
                n = x[2]
            elif x[0] == "fx":
                n = x[2] + pc
            else:
                oct_ = 12 * z["c"]["voces"][x[1]]["oct"]
                n = alturas[x[2]] + oct_
            d = min(x[4], z["hasta"][x[1]] - pos)
            n = max(0, min(127, n))
            res.append((*z["dest"][x[1]], n, x[3], d))
            self.suenan.append((pos + d, *z["dest"][x[1]], n))
        return res

    def vigentes(self, zonas, pos):
        """{(salida, canal, nota): fin} de lo que sigue sonando después de un cambio del tema."""
        z = self.zona_en(zonas, pos)
        return {} if z is None else {x[1:]: x[0] for x in self.suenan if x[0] > pos and (x[1], x[2]) in z["dest"].values()}

    # Los botones en vivo
    def hacer(self, accion, pos):
        """«muta», «volver» o «congelar». Lo que todavía no suena de esta vuelta cambia ya; la siguiente, entera."""
        if accion == "congelar":
            self.helado = not self.helado
            if self.st:
                self.st["listo"] = None
            return True
        z, st = self.z, self.st
        if z is None or st is None:
            return False
        if accion == "volver":
            n, ch = copia(z["c"]), []
        elif accion == "muta":
            n, ch = mutar(st["frase"], z["c"], self.azar, [v for v in VOCES if z["dest"].get(v)])
        else:
            return False
        ya, R, f = (pos - z["ini"]) % (largo(z["c"]) * PASO) // PASO, donde_r(z["c"]), copia(st["frase"])
        for k in "qr":
            for i in range(16):
                if i + (R if k == "r" else 0) > ya:
                    f[k][i] = n[k][i] and dict(n[k][i])
        f = sin_vecinos(f, z["c"], ya)
        st.update(frase=f, cambios=ch, sig=n)
        self._rehacer(z)
        return True

    def estado(self):
        """Para dibujar la frase que de verdad está sonando."""
        st = self.st
        if self.z is None or st is None:
            return {"helado": self.helado} if self.helado else None
        return {"esc": st["esc"], "ronda": st["ronda"], "q": st["frase"]["q"], "r": st["frase"]["r"], "cambios": st["cambios"], "fx": st["fx"], "helado": self.helado,
                "original": st["frase"]["q"] == self.z["c"]["q"] and st["frase"]["r"] == self.z["c"]["r"]}


def sin_vecinos(f, c, ya):
    """Al cambiar a mitad de vuelta, lo nuevo no puede quedar pegado a lo que ya sonó: sale el nuevo."""
    R, L, hay = donde_r(c), largo(c), set()
    for x in sorted(lista(f), key=lambda x: x["i"] + (R if x["k"] == "r" else 0)):
        s = x["i"] + (R if x["k"] == "r" else 0)
        if s > ya and s - 1 in hay and s - 1 <= ya:
            f[x["k"]][x["i"]] = None
        else:
            hay.add(s)
    return f
