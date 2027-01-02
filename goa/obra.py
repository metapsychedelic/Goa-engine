"""Una pantalla (beta 2.0): el tema como una sola cosa, sin copias que sincronizar.

`arreglo["obra"]` guarda la idea: escenas, y por cada pista de cada escena una secuencia = receta (seed, estilo,
densidad, octava, largo…) + tramos (compases con su propia seed y sus propios ajustes; lo que no cambian lo heredan)
+ lo hecho a mano (encima, por paso: sobrevive a otra seed) + curvas. Todo lo demás del arreglo (clips, regiones,
partes, armonía, transiciones, mezcla) se *compila* desde ahí con `compilar`, y lo toca el reproductor de siempre
(goa/estudio.py). Aquí no hay motores nuevos: las notas las sigue haciendo `estudio.capturar`.

  obra = {version, casa: {tonica, escala}, arm: armonía base, filas: [...], escenas: [...], secs: {id: secuencia}}
  escena = {id, nombre, compases, tipo, energia, q: {fila: id de secuencia}, on: {fila: bool}, bl: [bloques], rel,
            madre, propias: [fila], ver: {act, l: {letra: {q, on, bl, compases}}}, fx, delay}
  En una escena, una fila puede ir en bloques (`blo[fila]`: [{id, a, b, o}], en pasos): suena de `a` a `b` y ahí se oye
  desde el paso `o` de su secuencia. Sin bloques suena en toda la escena. Son de la escena, no de la secuencia: cortarla
  en una no la corta en las otras que la usan.
  secuencia = {r: receta, tm: [{id, a, b (pasos), r, ed}], ed: {paso: None | nota}, cu: {cc: [[pulso, valor]]}, …}

Las notas se generan siempre en la tónica y la escala de `casa` y al sonar siguen la armonía (contexto del clip):
cambiar la armonía no toca la secuencia ni lo hecho a mano."""

import copy
import hashlib
import json
import random
import threading
from collections import OrderedDict

from . import pareja, beats, calculo, cierres, conversacion, estudio, fin_frase, goapsy, microfreak, modulacion, shrub_modulo

COMPAS, PASO = 96, 6
MAX_ESCENAS, MAX_TRAMOS, MAX_ED, MAX_TROZOS = 64, 64, 4000, 128
VOCES = ("igual", "calla", "medio", "stutter", "gate", "sube", "insiste", "arpegio", "entra_b", "agudos", "redoble", "redoble_bombo", "bombo")
COLAS = ("", "remate", "eco", "sostiene", "reversa")
BOMBOS, CAJAS = (36, 60), (38, 62)


def _n(v, d, a, b, t=int):
    try:
        return max(a, min(b, t(v)))
    except (TypeError, ValueError):
        return d


def _limpio(x, tope=200_000):
    """Una copia que cabe en JSON y no pesa más de `tope`; si no, vacía."""
    try:
        s = json.dumps(x)
        return json.loads(s) if len(s) <= tope else {}
    except (TypeError, ValueError):
        return {}


# ---------------------------------------------------------------- validar

def _receta(r, tramo=False):
    r = r if isinstance(r, dict) else {}
    res = {}
    pon = lambda k, v: res.__setitem__(k, v) if (not tramo or k in r) else None   # noqa: E731
    pon("seed", str(r.get("seed") or "")[:24])
    pon("estilo", str(r.get("estilo") or "")[:32])
    pon("dens", _n(r.get("dens"), 100, 0, 100))
    pon("oct", _n(r.get("oct"), 0, -4, 4))
    pon("comp", _n(r.get("comp"), 8, 0, 64))         # compases del patrón; 0 = todo el largo
    pon("motivo", _n(r.get("motivo"), 0, 0, 8))
    pon("ambito", _n(r.get("ambito"), 0, 0, 48))
    pon("patch", _n(r.get("patch"), 0, 0, 128))
    pon("calla", bool(r.get("calla")))
    for k in ("filtro", "reso"):
        pon(k, None if r.get(k) is None else _n(r.get(k), 64, 0, 127))
    for k in ("control", "extra"):
        pon(k, _limpio(r.get(k) if isinstance(r.get(k), dict) else {}, 60_000))
    pon("slot", _n(r.get("slot"), 1, 1, 16))
    for k in ("bat", "golpes"):                      # el beat: cómo lo compuso la página, y sus notas
        if isinstance(r.get(k), dict):
            res[k] = _limpio(r[k], 400_000)
    if isinstance(r.get("lib"), dict):               # un beat de la librería puesto encima (la página arma sus golpes)
        res["lib"] = _limpio(r["lib"], 20_000)
    if "golpes" in res:
        res["golpes"] = {d: _notas(res["golpes"].get(d), 64) for d in ("c", "m")}
    return res


def _notas(lista, compases):
    res = []
    for x in (lista if isinstance(lista, list) else [])[:compases * 96]:
        if isinstance(x, (list, tuple)) and len(x) >= 4:
            res.append([_n(x[0], 0, 0, compases * COMPAS - 1), _n(x[1], 60, 0, 127), _n(x[2], 100, 1, 127), _n(x[3], 6, 1, compases * COMPAS)])
    return sorted(res)


def _ediciones(ed):
    res = {}
    for k, x in list((ed if isinstance(ed, dict) else {}).items())[:MAX_ED]:
        k = str(k)[:24]
        if not isinstance(x, dict):
            res[k] = None
            continue
        res[k] = {"t": _n(x.get("t"), 0, 0, 256 * COMPAS), "n": _n(x.get("n"), 60, -48, 175), "v": _n(x.get("v"), 100, 1, 127), "d": _n(x.get("d"), 6, 1, 64 * COMPAS)}
        for c, a, b, d in (("pr", 0, 100, 100), ("rp", 1, 8, 1), ("co", 0, 9, 0), ("ds", 0, 256, 0)):
            if c in x and _n(x[c], d, a, b) != d:
                res[k][c] = _n(x[c], d, a, b)
        if x.get("g"):
            res[k]["g"] = 1                          # retoca una generada (al borrarla queda en silencio, no vuelve)
    return res


def _trozos(xs):
    """Los bloques de una secuencia, limpios: en orden y sin encimarse (el que llega después parte donde termina el otro)."""
    res, fin, ids = [], 0, set()
    for x in sorted((x for x in (xs if isinstance(xs, list) else [])[:MAX_TROZOS] if isinstance(x, dict)), key=lambda x: _n(x.get("a"), 0, 0, 65536)):
        a0, b, o = _n(x.get("a"), 0, 0, 65536), _n(x.get("b"), 0, 0, 65536), _n(x.get("o"), 0, 0, 65536)
        a = max(a0, fin)
        if b <= a:
            continue
        i = str(x.get("id") or f"z{len(res)}")[:16]
        while i in ids:
            i = f"z{len(res)}_{len(ids)}"
        ids.add(i)
        res.append({"id": i, "a": a, "b": b, "o": o + a - a0})
        fin = b
    return res


def _secuencia(q, largo):
    q = q if isinstance(q, dict) else {}
    tm, fin = [], 0
    for x in sorted((x for x in (q.get("tm") or [])[:MAX_TRAMOS] if isinstance(x, dict)), key=lambda x: _n(x.get("a"), 0, 0, 65536)):
        a = max(fin, _n(x.get("a"), 0, 0, 65536) // 16 * 16)
        b = _n(x.get("b"), a + 16, 0, 65536) // 16 * 16
        if b > a:
            tm.append({"id": str(x.get("id") or f"tm{len(tm)}")[:16], "a": a, "b": b, "r": _receta(x.get("r"), True), "ed": _ediciones(x.get("ed"))})
            fin = b
    res = {"r": _receta(q.get("r")), "tm": tm, "ed": _ediciones(q.get("ed")), "lock": bool(q.get("lock")),
           "cu": {str(_n(k, 74, 0, 127)): v for k, v in estudio.validar_auto(q.get("cu")).items()},
           "mods": estudio.validar_mods(q.get("mods")), "tarjetas": estudio.validar_tarjetas(q.get("tarjetas"), 256 * COMPAS),
           "hist": [_limpio(h, 60_000) for h in (q.get("hist") or [])[-12:] if isinstance(h, dict)]}
    if isinstance(q.get("cub"), dict):               # las curvas de la batería dicen de qué máquina son: «m:74»
        res["cub"] = {f"{d}:{cc}": v for d in ("c", "m") for cc, v in estudio.validar_auto({k[2:]: x for k, x in q["cub"].items() if str(k)[:2] == d + ":"}).items()}
    fs = q.get("fines")
    if isinstance(fs, dict):                         # fines de frase distintos: por el compás donde terminan (desde 1)
        fs = {k.partition("@")[2]: v for k, v in fin_frase.validar_zonas({f"x@{k}": v for k, v in fs.items()}, {"x"}).items() if int(k.partition("@")[2])}
        if fs:
            res["fines"] = fs
    tc = q.get("tocado")
    if isinstance(tc, dict):                         # lo tocado en el teclado: los golpes, para rehacerlos con otro estilo o seed
        res["tocado"] = {**_limpio({k: tc[k] for k in ("modo", "estilo", "seed", "cuantizar") if isinstance(tc.get(k), str)}, 400),
                         "largo": _n(tc.get("largo"), 0, 0, 256 * COMPAS),
                         "golpes": [[_n(x, 0, 0, 256 * COMPAS) for x in g[:4]] for g in (tc.get("golpes") or [])[:2000] if isinstance(g, list) and len(g) >= 4]}
    if isinstance(q.get("modula"), dict) and q["modula"].get("filas"):
        res["modula"] = modulacion.validar(q["modula"])
    fk = microfreak.validar(q.get("freak"))
    if fk and fk["tipo"] not in microfreak.DE_FX:    # su sonido en la MicroFreak (goa/microfreak.py)
        res["freak"] = fk
    fm = shrub_modulo.validar(q.get("shrub"))
    if fm:                                           # su sonido en la FM-1 (goa/shrub_modulo.py)
        res["shrub"] = fm
    pj = pareja.validar(q.get("pareja"))
    if pj:                                           # se acomoda a otra secuencia de la escena (goa/pareja.py)
        res["pareja"] = pj
    fl = q.get("fills")
    if isinstance(fl, dict) and _n(fl.get("cada"), 0, 0, 64):
        res["fills"] = {"cada": _n(fl.get("cada"), 8, 1, 64), "tipo": fl.get("tipo") if fl.get("tipo") in beats.FILLS else "",
                        "largo": _n(fl.get("largo"), 8, 2, 32), "seed": str(fl.get("seed") or "F")[:16]}
    fj = q.get("fijo")
    if isinstance(fj, dict):          # notas tal cual (traídas del tema de antes o tocadas): mandan hasta cambiar la receta
        c = _n(fj.get("compases"), 8, 1, 256)
        res["fijo"] = {"compases": c, "notas": _notas(fj.get("notas"), c), "contexto": estudio.validar_contexto(fj.get("contexto"))}
        curva = estudio.validar_auto({"0": fj.get("filtro")}).get("0")
        if curva:                                    # el filtro que movía el motor al congelar
            res["fijo"]["filtro"] = curva
        if fj.get("dens") is not None:               # densidad y largo sobre esas mismas notas, sin botarlas
            res["fijo"]["dens"] = _n(fj["dens"], 100, 0, 100)
        if isinstance(fj.get("suelta"), dict):       # lo que ya traían puesto (octava…), para cuando se vuelva a generar
            res["fijo"]["suelta"] = {"oct": _n(fj["suelta"].get("oct"), 0, -4, 4), "motivo": _n(fj["suelta"].get("motivo"), 0, 0, 8), "ambito": _n(fj["suelta"].get("ambito"), 0, 0, 48)}
        if fj.get("gate") is not None:
            res["fijo"]["gate"] = max(0.05, min(1.0, float(fj["gate"]))) if isinstance(fj["gate"], (int, float)) else 0.55
        if isinstance(fj.get("golpes"), dict):
            res["fijo"]["golpes"] = {d: _notas(fj["golpes"].get(d), c) for d in ("c", "m")}
    return res


def _bloque(x, pasos):
    k = x.get("k")
    if k not in ("arm", "ton", "tr", "mz", "vo", "mf"):
        return None
    a = _n(x.get("a"), 0, 0, pasos - 1)
    b = _n(x.get("b"), pasos, a + 1, pasos)
    if k in ("arm", "ton"):
        a = a // 16 * 16
        b = max(a + 16, b // 16 * 16)
    return {"id": str(x.get("id") or f"{k}{a}")[:14], "k": k, "a": a, "b": b, "on": x.get("on", True) is not False, "d": _limpio(x.get("d") if isinstance(x.get("d"), dict) else {}, 20_000)}


def _bloques(lista, pasos):
    res, fin = [], {}
    for x in sorted((x for x in (lista or [])[:64] if isinstance(x, dict)), key=lambda x: _n(x.get("a"), 0, 0, 65536)):
        if _n(x.get("a"), 0, 0, 65536) >= pasos:
            continue
        b = _bloque(x, pasos)
        if b is None:
            continue
        carril = b["k"] if b["k"] in ("arm", "ton") else None
        if carril:                                   # armonía y tónica: sin encimas
            if b["a"] < fin.get(carril, 0):
                b["a"] = fin[carril]
            if b["b"] <= b["a"]:
                continue
            fin[carril] = b["b"]
        res.append(b)
    return res


def validar(o, pistas):
    """`o` limpio. `pistas`: las del arreglo (de ahí salen los ids que existen)."""
    if not isinstance(o, dict) or not isinstance(o.get("escenas"), list) or not o["escenas"]:
        raise ValueError("El tema no trae escenas")
    casa = o.get("casa") if isinstance(o.get("casa"), dict) else {}
    casa = estudio.validar_tema({"tonica": casa.get("tonica"), "escala": casa.get("escala")})
    casa = {"tonica": casa["tonica"], "escala": escala_base(casa["escala"])}
    filas = filas_de(pistas)
    ids = {f["id"] for f in filas}
    crudas = o.get("secs") if isinstance(o.get("secs"), dict) else {}
    escenas, vistos, usadas = [], set(), {}

    def contenido(x, compases):
        q = {f: str(i)[:16] for f, i in (x.get("q") or {}).items() if f in ids and str(i)[:16] in crudas}
        for i in q.values():
            usadas[i] = max(usadas.get(i, 1), compases)
        blo = {f: z for f, v in (x["blo"] if isinstance(x.get("blo"), dict) else {}).items() if f in ids and (z := _trozos(v))}
        return {"q": q, "on": {f: bool(v) for f, v in (x.get("on") or {}).items() if f in ids}, "bl": _bloques(x.get("bl"), compases * 16), **({"blo": blo} if blo else {})}

    for e in [e for e in o["escenas"] if isinstance(e, dict)][:MAX_ESCENAS]:
        eid = str(e.get("id") or "")[:16] or f"e{len(escenas)}"
        if eid in vistos:
            continue
        vistos.add(eid)
        c = _n(e.get("compases"), 16, 1, 256)
        x = {"id": eid, "nombre": str(e.get("nombre") or f"Escena {len(escenas) + 1}")[:32], "compases": c, "tipo": str(e.get("tipo") or "")[:16],
             "energia": _n(e.get("energia"), 0.5, 0, 1, float), **contenido(e, c)}
        if e.get("madre"):
            x["madre"] = str(e["madre"])[:16]
            x["propias"] = [f for f in (e.get("propias") or []) if f in ids]
        ver = e.get("ver")
        if isinstance(ver, dict) and isinstance(ver.get("l"), dict):
            letras = {k: {"compases": _n(v.get("compases"), c, 1, 256), **contenido(v, _n(v.get("compases"), c, 1, 256))}
                      for k, v in ver["l"].items() if k in "ABCDEF" and len(k) == 1 and isinstance(v, dict)}
            act = ver.get("act") if ver.get("act") in tuple("ABCDEF") else "A"
            letras.pop(act, None)
            if letras:
                x["ver"] = {"act": act, "l": letras}
        rel = e.get("rel")
        if isinstance(rel, dict) and rel.get("activa"):
            x["rel"] = {"activa": True, "estilo": str(rel.get("estilo") or "")[:24], "seed": str(rel.get("seed") or "vinculo")[:24],
                        "registro": _n(rel.get("registro"), 0.6, 0, 1, float), "densidad": _n(rel.get("densidad"), 0, -1, 1, float),
                        "roles": {f: str(v)[:16] for f, v in (rel.get("roles") or {}).items() if f in ids and v and v != "libre"},
                        "ajustes": _limpio(rel.get("ajustes") if isinstance(rel.get("ajustes"), dict) else {}, 4000)}
        for k in ("fx", "delay", "punto"):
            if e.get(k):
                x[k] = _limpio(e[k], 4000) if k == "fx" else e[k]
        conv = conversacion.validar(e.get("conv"), {p["id"] for p in pistas})
        if conv:
            x["conv"] = conv
        pedal = validar_pedal(e.get("stomp"))
        if pedal:
            x["stomp"] = pedal
        escenas.append(x)
    for x in escenas:                                # una madre que no existe, o en círculo, no cuenta
        m, camino = x.get("madre"), {x["id"]}
        while m:
            if m in camino or m not in vistos:
                x.pop("madre", None), x.pop("propias", None)
                break
            camino.add(m)
            m = next(y for y in escenas if y["id"] == m).get("madre")
    arm = o.get("arm") if isinstance(o.get("arm"), dict) else {}
    return {"version": 1, "casa": casa, "arm": _limpio(arm, 4000), "escenas": escenas,
            "secs": {i: _secuencia(crudas[i], c * 16) for i, c in usadas.items()}, "favs": (_limpio(o.get("favs"), 400_000) or [])[:200] if isinstance(o.get("favs"), list) else []}


validar_pedal = estudio.validar_pedal


# ---------------------------------------------------------------- filas y tipos

def tipo_de(pid):
    return ("sec" if pid.startswith("sec") or pid in ("llamada", "respuesta") else pid if pid in ("bajo", "pads") else "otro")


def filas_de(pistas):
    """Las filas de la pantalla: la Circuit (canal 10) y el kit de la MC-101 son una sola, la batería."""
    c = next((p for p in pistas if p.get("tipo") == "bateria"), None)
    m = next((p for p in pistas if p.get("tipo") == "kit"), None)
    res = []
    if c or m:
        res.append({"id": "bat", "tipo": "bat", "nombre": "Batería", "c": c and c["id"], "m": m and m["id"], "pistas": [p["id"] for p in (c, m) if p]})
    for p in pistas:
        if p in (c, m):
            continue
        t = p.get("tipo", "notas")
        res.append({"id": p["id"], "tipo": tipo_de(p["id"]) if t == "notas" else "golpes" if t in ("kit", "samples", "bateria") else t, "nombre": p["nombre"], "pistas": [p["id"]]})
    return res


def secuencia_en(obra, escena, fila):
    """(id de secuencia, prendida) de una fila en una escena; una escena hija usa la de su madre si no tiene la suya."""
    on = escena["on"].get(fila)
    e, vistas = escena, set()
    while e.get("madre") and fila not in (e.get("propias") or []) and e["id"] not in vistas:
        vistas.add(e["id"])
        e = next((x for x in obra["escenas"] if x["id"] == e["madre"]), e)
        if on is None:
            on = e["on"].get(fila)
    return e["q"].get(fila), on is not False


# ---------------------------------------------------------------- generar (con memoria)

_memo, _llave = OrderedDict(), threading.Lock()
MAX_MEMO = 1500


def _huella(*x):
    return hashlib.blake2b(json.dumps(x, sort_keys=True, default=str).encode(), digest_size=12).hexdigest()


def _recuerda(k, v):
    with _llave:
        _memo[k] = v
        _memo.move_to_end(k)
        while len(_memo) > MAX_MEMO:
            _memo.popitem(last=False)


def mezclada(r, encima):
    """La receta de un tramo: la de la pista con lo que el tramo cambia encima."""
    x = {**r, **encima}
    for k in ("control", "extra"):
        x[k] = {**(r.get(k) or {}), **(encima.get(k) or {})}
    if "estilo" in encima and encima["estilo"] != r.get("estilo") and "extra" not in encima:
        x["extra"] = {}                              # los ajustes ocultos de otro estilo no aplican
    return x


def _con_pasos(r):
    return r["estilo"] == "roll" and bool((r.get("extra") or {}).get("pasos"))


FIGURAS = ("clasico", "psytrance")


PADS = ("textura", "pulso", "azar", "azar_modo", "azar_cada", "profundo", "voces", "apertura", "variacion", "ataque", "drone", "rasgueo", "ritmo", "golpe", "suspensiones", "velocidad")


CIERRE = ("cierre", "cierre_a", "cierre_frase", "cierre_cuanto", "cierre_largo", "cierre_final")


def su_color(q, tipo):
    """La escala propia de una secuencia («Escala de color»): se aplica al sonar, grado por grado y encima de la armonía."""
    esc = (q["r"].get("control") or {}).get("escala_color")
    return {"color": esc} if tipo == "sec" and esc and not q.get("fijo") and not _con_pasos(q["r"]) else {}


def como_sigue(q, f, filas, manos):
    """Cómo sigue la armonía al sonar (`goa/guia.py`): qué voz del viaje es, si se apoya en los acordes (lo generado; no
    lo fijo ni el lead, que escribe sus tensiones a propósito), si conduce al que viene y qué notas puso la mano."""
    r = q["r"]
    c = r.get("control") or {}
    res = {"voz": [x["id"] for x in filas if x["tipo"] == "sec"].index(f["id"])} if f["tipo"] == "sec" else {}
    if q.get("fijo") or _con_pasos(r) or r["estilo"] in ("roll", "biblioteca", "goapsy", "psygoa", "acidotd3", "flauta") or c.get("figura") == "melodia":
        return res
    # Una secuencia con su propio cierre ya decide dónde llega cada frase.
    return {**res, "guiada": True, **({} if c.get("cierre") else {"anticipa": True}), **({"manos": sorted(set(manos))} if manos else {})}


def ajustes_de(tipo, r, motor):
    """De la receta a los ajustes del motor (lo mismo que arma el Taller en `ajustesDe`)."""
    c, extra, dens = r.get("control") or {}, dict(r.get("extra") or {}), r["dens"] / 100
    if tipo == "pads":
        return {**{k: c[k] for k in PADS if k in c}, **({"acorde": r["estilo"]} if r["estilo"] else {}), "densidad": dens}
    if tipo == "otro":
        return {"densidad": dens}
    if _con_pasos(r):
        extra.pop("pasos")
        return {"estilo": "roll", "posicion": "todos", **extra, **({"densidad": dens} if dens < 1 else {})}
    if tipo == "sec" and motor == "bajo":
        return {"estilo": r["estilo"], "densidad": dens, "gate": c.get("gate", 0.55), "aires": c.get("aires", 0), "conversa": c.get("conversa", 0),
                "nota_uno": bool(c.get("nota_uno")), "nota_uno_vel": c.get("nota_uno_vel") or 90,
                "tras_bombo": bool(c.get("tras_bombo")), "alto_max": c.get("alto_max", 24)}
    a = {**extra, **c, "estilo": r["estilo"], "densidad": dens}
    a.pop("seed", None)
    if tipo == "bajo":
        a.pop("remate_final", None)                  # lo lee `con_cierres`; el motor no lo conoce
        a.setdefault("aires", 0.0)
        a.pop("gestos", None)
    elif r["estilo"] == "roll":
        a.pop("gestos", None)
    else:
        a.setdefault("gestos", 0.5)
    if tipo == "sec":
        for k in CIERRE:                             # los pone `cierres.poner` sobre la escena
            a.pop(k, None)
        a.pop("escala_color", None)                  # `su_color`: el motor, siguiendo la armonía del tema, mezclaba las dos
        if a.get("raga"):
            a["raga_escala"] = False                 # la raga adorna; la escala es la del tema
    if "fusas_frase" in a:                           # un solo largo de frase para el remate y la variación
        a["operador_frase"] = a["fusas_frase"]
    if r["estilo"] not in FIGURAS:
        a.pop("figura", None)
    if r["estilo"] in ("goapsy", "biblioteca", "psygoa", "acidotd3", "flauta"):
        for k in ("figura", "posicion", "gate", "fusas", "fusas_frase", "operadores", "operador_frase", "frase", "remate"):
            a.pop(k, None)
    if r["estilo"] == "psygoa":
        a.setdefault("psygoa_guia", "yantra")
        a.setdefault("psygoa_compases", 4)
        macros = {k[4:]: a.pop(k) for k in list(a) if k.startswith("pgm_")}
        if a.get("psygoa_vincular") in (False, "false"):
            a["psygoa_vincular"], a["psygoa_macros"] = False, json.dumps(macros)
        else:
            a["psygoa_vincular"] = True
            a.pop("psygoa_escala", None), a.pop("psygoa_macros", None)
    return a


def _motor(pid, r):
    return "bajo" if tipo_de(pid) == "sec" and r["estilo"] == "goa90_alta" else pid


SIN_VIDA = ("goapsy", "psygoa", "biblioteca", "acidotd3", "flauta")      # traen su propia frase: no mutan ni tienen gestos


def avance_de(tipo, r, en):
    """Desde qué compás sigue una vuelta del patrón que empieza en el compás `en` de la escena: 0 si se repite igual.
    Lo que cambia con el tiempo (mutación, Déjà vu, la vida de la frase, los turnos, el filtro automático…) seguía la
    cuenta en la app; aquí el patrón se genera una vez y se repetía desde cero en cada vuelta."""
    a = {**(r.get("extra") or {}), **(r.get("control") or {})}
    if not en or tipo not in ("sec", "bajo"):
        return 0
    if tipo == "bajo":
        sigue = r["estilo"] != "roll" and (a.get("evolucion") or a.get("dejavu") or a.get("filtro") or (a.get("zenon") and r["estilo"] == "zenon"))
        return en if sigue else en % 8 if r["dens"] < 100 or a.get("aires") else 0     # un patrón corto no repite sus huecos
    if r["estilo"] in SIN_VIDA or r["estilo"] == "goa90_alta":
        return 0
    escrita = _con_pasos(r) or r["estilo"] == "roll"
    if not escrita and (a.get("mutacion") or a.get("mutacion_ritmo") or a.get("dejavu")):
        return en
    vida = not escrita and float(a.get("gestos", 0.5) or 0) > 0
    return en % (8 * max(1, int(a.get("pulso") or 1))) if vida or a.get("respuesta_par") or a.get("turno") else 0


class Notas(list):
    """Las notas de un trozo, con la curva de filtro que tocó el motor (si movió la suya)."""
    filtro = ()


def pedido(cfg, pid, r, compases, armonia, en_bloque=0, lead=None, avance=0):
    """Los argumentos de `estudio.capturar` y lo que va después (densidad, largo de nota, octava)."""
    tipo, motor = tipo_de(pid), _motor(pid, r)
    aj = ajustes_de(tipo, r, motor)
    if tipo == "pads" and armonia:                   # el pad del bloque, donde la pista no tiene puesto lo suyo
        for k in ("acorde", "textura", "pulso", "azar"):
            if armonia.get(k) is not None:
                aj.setdefault(k, armonia[k])
    genera = "sec0" if motor == "bajo" and aj.get("estilo") == "roll" else motor
    if genera != motor:
        for k in ("conversa", "nota_uno", "nota_uno_vel", "tras_bombo", "alto_max"):
            aj.pop(k, None)
    dens, gate = aj.pop("densidad", None), aj.pop("gate", None)
    if dens is not None and (genera == "bajo" or genera.startswith("sec")) and aj.get("estilo") != "roll":
        aj["densidad"], dens = float(dens), None
    elif dens is not None:
        aj["densidad"] = 1.0
    if genera == "bajo" and not (lead and lead.get("notas")):
        aj["conversa"], lead = 0.0, None
    if gate is None and tipo in ("sec", "bajo"):     # Gemini, Goa to Psy, biblioteca y pasos escritos: el largo, sobre sus notas
        gate = (r.get("control") or {}).get("gate")
        gate = None if gate is None or abs(gate - 0.55) < 0.01 else gate
    aj["seed"] = r["seed"] or "1"
    return (estudio.de_fabrica(cfg, genera), genera, compases, None, aj, armonia, en_bloque, pid != "pads", None, lead if genera == "bajo" else None, avance), (dens, gate, genera != motor, r["seed"], r["estilo"] in ("acidotd3", "flauta"))


def terminar(clip, compases, luego):
    dens, gate, baja, seed, *slides = luego
    notas = [[t, max(0, n - 12), v, d] for t, n, v, d in clip["notas"]] if baja else clip["notas"]
    res = Notas(estudio.exacto(notas, compases, None if dens is None else float(dens), None if gate is None else float(gate), seed, clip.get("frase", 0), bool(slides and slides[0])))
    res.filtro = clip.get("filtro") or ()
    return res


class Taller:
    """Junta todo lo que falta generar, lo calcula de una vez en los procesos aparte y lo recuerda."""

    def __init__(self, cfg, casa):
        self.cfg, self.casa = cfg, casa
        self.hcfg = _huella({k: cfg.get(k) for k in ("secuencia", "bajo", "pads", "dialogo", "fx", "texturas", "obertura", "musica", "entrada")})
        self.faltan = {}

    def base(self):
        return {"desde": 0, "compases": 256, **self.casa, "guia": "solo", "modo": "progresion"}

    def clave(self, pid, r, compases, arm, en, lead, avance=0):
        util = {k: r.get(k) for k in ("seed", "estilo", "dens", "extra")}
        util["control"] = {k: v for k, v in (r.get("control") or {}).items() if k not in CIERRE}
        return _huella("g", self.hcfg, pid, util, compases, arm, en, lead, avance)

    def notas(self, pid, r, compases, arm=None, en=0, lead=None, avance=0):
        """[[t, nota, vel, dur]], o None si todavía no está (queda pedido)."""
        arm = arm or self.base()
        if not ((r.get("control") or {}).get("conversa")):
            lead = None
        k = self.clave(pid, r, compases, arm, en, lead, avance)
        with _llave:
            if k in _memo:
                _memo.move_to_end(k)
                return _memo[k]
        self.faltan[k] = (pid, r, compases, arm, en, lead, avance)
        return None

    def resolver(self):
        """Calcula lo pedido. True si había algo."""
        if not self.faltan:
            return False
        items, self.faltan = list(self.faltan.items()), {}
        pedidos = [pedido(self.cfg, *x) for _, x in items]
        try:
            clips = calculo.mapear(estudio.capturar, [p[0] for p in pedidos])
        except ValueError:                           # uno solo con un ajuste raro no deja sin notas a los demás
            clips = []
            for p in pedidos:
                try:
                    clips.append(estudio.capturar(*p[0]))
                except ValueError:
                    clips.append({"notas": []})
        for (k, x), (_, luego), clip in zip(items, pedidos, clips):
            _recuerda(k, terminar(clip, x[2], luego))
        return True


# ---------------------------------------------------------------- de la secuencia a las notas

def _condicion(co, k):
    return (True, k % 2 == 0, k % 2 == 1, k % 4 == 0, k % 4 == 3, k == 0, k > 0, k % 8 == 7, k % 3 == 0, k % 3 == 2)[co]


def _repite(x, vuelta, seed):
    """Una nota hecha a mano, como suena en esa vuelta: probabilidad, condición y repeticiones."""
    if x.get("co") and not _condicion(x["co"], vuelta):
        return []
    if x.get("pr", 100) < 100 and random.Random(f"{seed}:{x['t']}:{x['n']}:{vuelta}").random() * 100 >= x["pr"]:
        return []
    rp = x.get("rp", 1)
    if rp <= 1:
        return [(x["t"], x["d"], x["v"])]
    paso = max(1, max(PASO, x["d"]) / rp)
    return [(round(x["t"] + i * paso), max(1, int(paso) - 1), max(1, round(x["v"] * (1 - 0.35 * i / rp)))) for i in range(rp)]


def con_ids(notas, tipo):
    """Cada nota con su nombre por posición: lo hecho a mano se cuelga de ahí y vale con cualquier seed."""
    vistos, res = {}, []
    for t, n, v, d in notas:
        k = f"{t // PASO}" if tipo != "bat" else f"{t // PASO}.{n}"
        i = vistos.get(k, 0)
        vistos[k] = i + 1
        res.append((k if not i else f"{k}_{i}", t, n, v, d))
    return res


def dar_forma(notas, r, compases, tipo):
    """Motivo (repetir los primeros compases) y ámbito (plegar por octavas), como en el Taller."""
    notas = [list(x) for x in notas]
    if tipo in ("sec", "bajo", "otro"):
        m = r.get("motivo") or 0
        if m and m < compases:
            base = [x for x in notas if x[0] < m * COMPAS]
            notas = [[t + b * COMPAS, *y] for b in range(0, compases, m) for t, *y in base if t + b * COMPAS < compases * COMPAS]
        a = r.get("ambito") or 0
        if a and notas:
            alt = sorted(x[1] for x in notas)
            c = alt[len(alt) // 2]
            for x in notas:
                while x[1] > c + a / 2:
                    x[1] -= 12
                while x[1] < c - a / 2:
                    x[1] += 12
    return notas


def trozo(notas, ed, r, compases, tipo, vuelta=0):
    """Las notas de un trozo con lo hecho a mano encima: [(id, t, nota sin octava, vel, dur, marca)], sin repetir."""
    res, puestas = [], set()
    for i, t, n, v, d in con_ids(dar_forma(notas, r, compases, tipo), tipo):
        if i in ed:
            x = ed[i]
            if x is not None:
                res.append((i, x["t"], x["n"], x["v"], x["d"], 1))
            puestas.add(i)
        else:
            res.append((i, t, n, v, d, 0))
    res += [(i, x["t"], x["n"], x["v"], x["d"], 1) for i, x in ed.items() if x is not None and i not in puestas]
    return sorted((x for x in res if x[1] < compases * COMPAS), key=lambda x: (x[1], x[2]))


def remata(q, r=None):
    """¿Este bajo cierra sus frases con los remates propios del bajo (`bajo.REMATES`)? No si las notas vienen fijas o
    escritas paso a paso: ahí el remate lo pone, si se quiere, la capa «Fin de frase»."""
    r = r or q["r"]
    a = {**(r.get("extra") or {}), **(r.get("control") or {})}
    return not q.get("fijo") and not _con_pasos(r) and r["estilo"] != "roll" and a.get("remates", True) is not False


def _de_la_capa(q, f):
    """Lo que la capa «Fin de frase» tiene que saber de una secuencia: que ya cierra sola y en qué escala está."""
    c = q["r"].get("control") or {}
    if f["tipo"] != "sec" or q.get("fijo") or _con_pasos(q["r"]):
        return {}
    return {**({"remates": True} if c.get("cierre") else {}), **({"su_escala": c["escala_color"]} if c.get("escala_color") else {})}


def gestos_bajo(r):
    """Lo del bajo que no son notas y se pone al sonar: caída, arco (pitch bend) y portamento. Solo si algo está puesto."""
    c = r.get("control") or {}
    if not (c.get("arco") or c.get("porta") or (c.get("caida") and c.get("zenon"))):
        return {}
    return {"seed_bajo": r.get("seed") or "", **{k: c[k] for k in ("arco", "arco_alto", "caida", "zenon", "bend_rango", "porta", "porta_tiempo") if k in c}}


LARGO_CIERRES = 16      # compases de donde se sacan los remates: 4 frases de 4, cada una con el suyo


def _sin_motivo(notas, r, P):
    """El «Motivo» ya repetido en las notas: lo que se ponga al final del patrón queda encima y no se repite con él."""
    m = r.get("motivo") or 0
    if not 0 < m < P:
        return notas
    base = [x for x in notas if x[0] < m * COMPAS]
    return [[t + b * COMPAS, *y] for b in range(0, P, m) for t, *y in base if t + b * COMPAS < P * COMPAS]


def con_cierres(notas, r, P, en, C, pide, tipo="bajo"):
    """El patrón del bajo (`P` compases, puesto en el compás `en` de una escena de `C`) con cada remate donde va EN LA
    ESCENA. El motor los escribe en el último compás de cada frase del patrón, y así se perdían: con un patrón más corto
    que la frase o con «Motivo» no había ninguno, y si la escena no dura frases completas el compás antes del cambio
    quedaba sin cerrar. Las figuras son las del motor, con su seed. None si falta calcular algo."""
    a = {**(r.get("extra") or {}), **(r.get("control") or {})}
    largo, ultimo = ("frase", "remate_final") if tipo == "bajo" else ("fusas_frase", "cierre_final")
    F, final, m = int(a.get(largo) or 4), a.get(ultimo, True) is not False, r.get("motivo") or 0
    m = m if 0 < m < P else 0
    notas = _sin_motivo(notas, r, P)                 # el motivo se repite antes: los remates van encima
    control = {**(r.get("control") or {}), **({"conversa": 0} if tipo == "bajo" else {})}
    en_compas = lambda ns, c: [[x[0] - c * COMPAS, *x[1:]] for x in ns if c * COMPAS <= x[0] < (c + 1) * COMPAS]   # noqa: E731
    F2 = F if F > 1 else 4
    con = sin = None
    for l in range(min(P, C - en)):
        c, suyo = en + l, l % m if m else l
        tiene = F > 1 and suyo % F == F - 1
        toca = (F > 1 and c % F == F - 1) or (final and c == C - 1 and C > 1)
        if tiene == toca:
            continue
        if con is None:
            con = pide({**r, "motivo": 0, "control": {**control, largo: F2, **({"remates": True} if tipo == "bajo" else {})}}, LARGO_CIERRES, 0)
            sin = pide({**r, "motivo": 0, "control": {**control, largo: F2, "fusas": 0, **({"remates": False} if tipo == "bajo" else {"operadores": 0})}}, LARGO_CIERRES, 0)
            if con is None or sin is None:
                return None
        de = (c // F2 % (LARGO_CIERRES // F2)) * F2 + F2 - 1
        x, y = en_compas(con, de), en_compas(sin, de)
        distintas = [n[0] for n in x if n not in y] + [n[0] for n in y if n not in x]
        if not distintas:
            continue                                 # el estilo no remata (sub) o cierra solo
        desde = min(distintas) // (4 * PASO) * 4 * PASO
        pone = x if toca else y
        ini = l * COMPAS
        notas = [[t, n, v, min(d, ini + desde - t) if t < ini + desde < t + d else d] for t, n, v, d in notas if not ini + desde <= t < ini + COMPAS]
        notas += [[ini + t, n, v, d] for t, n, v, d in pone if t >= desde]
    return sorted(notas)


AJUSTAN = {"dens", "oct", "patch", "filtro", "reso", "calla", "motivo", "ambito"}


def fijas(q, r=None, a=0, L=None):
    """Las notas fijas (`_fijas`) con la curva de filtro que tenían al congelarlas."""
    res, P = Notas(_fijas(q, r, a, L)), q["fijo"]["compases"]
    pts = q["fijo"].get("filtro") or []
    if L is not None and pts:                        # el trozo de un tramo: entra con el valor que llevaba
        pts = [[t + k * P * COMPAS - a * COMPAS, v] for k in range(a // P, (a + L - 1) // P + 1) for t, v in pts]
        antes = [v for t, v in pts if t <= 0]
        pts = ([[0, antes[-1]]] if antes else []) + [x for x in pts if 0 < x[0] < L * COMPAS]
    res.filtro = pts
    return res


def _fijas(q, r=None, a=0, L=None):
    """Las notas fijas de una secuencia con su densidad y su largo. Con `L`: el trozo de `L` compases desde `a`, para un
    tramo que solo ajusta (densidad, largo, octava…) y no trae idea propia."""
    f = q["fijo"]
    P, notas = f["compases"], f["notas"]
    dens, gate = f.get("dens"), f.get("gate")
    if L is not None:
        notas = [[t + k * P * COMPAS - a * COMPAS, n, v, d] for k in range(a // P, (a + L - 1) // P + 1) for t, n, v, d in notas if 0 <= t + k * P * COMPAS - a * COMPAS < L * COMPAS]
        P, dens, gate = L, r.get("dens", dens), (r.get("control") or {}).get("gate", gate)
    if (dens is None or dens >= 100) and (gate is None or abs(gate - 0.55) < 0.01):
        return notas
    return sorted(estudio.exacto(sorted(notas), P, None if dens is None or dens >= 100 else dens / 100, None if gate is None or abs(gate - 0.55) < 0.01 else gate, "fijo"))


def solo_ajusta(q, r):
    """True si ese tramo va sobre notas fijas y solo las ajusta."""
    return bool(q.get("fijo")) and not (set(r) - AJUSTAN - {"control"}) and not (set(r.get("control") or {}) - {"gate"})


def tramos_de(q, compases):
    """[(a, b en compases, tramo o None)] que cubren la escena."""
    res, x = [], 0
    for t in q["tm"]:
        a, b = t["a"] // 16, min(compases, t["b"] // 16)
        if a >= compases or b <= a:
            continue
        if a > x:
            res.append((x, a, None))
        res.append((a, b, t))
        x = b
    if x < compases:
        res.append((x, compases, None))
    return res


def bloques_en(obra, escena, fila):
    """Los bloques de una fila en una escena; una hija usa los de su madre mientras no tenga los suyos ni otra secuencia."""
    e, vistas = escena, set()
    while fila not in (e.get("blo") or {}) and e.get("madre") and fila not in (e.get("propias") or []) and e["id"] not in vistas:
        vistas.add(e["id"])
        e = next((x for x in obra["escenas"] if x["id"] == e["madre"]), e)
    return (e.get("blo") or {}).get(fila)


def ventanas(blo, compases, tipo="", ocupado=()):
    """[(a, b, o)] en pasos: dónde suena la secuencia y desde qué paso suyo. None si suena en toda la escena.
    `ocupado`: [(a, b)] donde ya toca otra secuencia de la misma máquina. Los pads se cortan, pero sus acordes son los
    de la armonía de ese lugar: no se corren."""
    C = compases * 16
    if not blo and not ocupado:
        return None
    vs = [(x["a"], min(x["b"], C), x["a"] if tipo == "pads" else x["o"] % C) for x in blo or [] if x["a"] < C] if blo else [(0, C, 0)]
    for x, y in ocupado:
        quedan = []
        for a, b, o in vs:
            if a < min(b, x):
                quedan.append((a, min(b, x), o))
            if max(a, y) < b:
                quedan.append((max(a, y), b, (o + max(a, y) - a) % C))
        vs = quedan
    return vs


def piezas(vs, compases):
    """[(a, b, fin del bloque, corrimiento)] en pulsos: el paso `t` suena lo que la secuencia toca en `t + corrimiento`.
    Un bloque que pasa del final de la secuencia sigue desde su comienzo."""
    C, res = compases * 16, []
    for a, b, o in vs:
        x = a
        while x < b:
            y = min(b, x + C - o)
            res.append((x * PASO, y * PASO, b * PASO, (o - x) * PASO))
            x, o = y, 0
    return res


def colocar(notas, ps):
    """Las notas de la secuencia puestas en sus bloques: solo lo que empieza dentro, cortado donde el bloque termina."""
    return sorted([t - d, n, v, min(largo, fin - (t - d))] for a, b, fin, d in ps for t, n, v, largo in notas if a + d <= t < b + d)


def _valor(pts, t):
    antes = None
    for x, v in pts:
        if x >= t:
            return v if antes is None or x == t else round(antes[1] + (v - antes[1]) * (t - antes[0]) / (x - antes[0]))
        antes = (x, v)
    return antes[1]


def curva_en(pts, ps):
    """Una curva puesta en los bloques: [[pulso, valor]], un tramo por pieza. Entre bloques queda quieta."""
    res = []
    for a, b, _fin, d in ps if pts else ():
        suya = [[a, _valor(pts, a + d)]] + [[t - d, v] for t, v in pts if a + d < t < b + d - 1] + [[b - 1, _valor(pts, b + d - 1)]]
        if res and res[-1][0] < a - 1:
            res.append([a - 1, res[-1][1]])
        res += suya
    return res


def tramos_puestos(q, compases, vs):
    """Como `tramos_de`, pero en el lugar de la escena donde caen los bloques (en compases, con fracción)."""
    if vs is None:
        return tramos_de(q, compases)
    res = []
    for a, b, _fin, d in piezas(vs, compases):
        for x, y, tm in tramos_de(q, compases):
            x, y = max(a, x * COMPAS - d), min(b, y * COMPAS - d)
            if x < y:
                res.append((x / COMPAS, y / COMPAS, tm))
    return res


def expandir(q, compases, tipo, pide, crudas=False, casa=None, manos=None, filtros=None, grupo=None):
    """Una secuencia a lo largo de su escena. `pide(receta, compases, donde, avance)` da las notas de un trozo o None
    (`avance` solo en las vueltas que siguen cambiando, `avance_de`). `filtros`: ahí deja las curvas de filtro de los
    motores, [(compás, hasta, curva)]. `grupo(compás)`: con Relación, el avance lo deciden entre todas.
    Devuelve ([[t, nota, vel, dur]], notas del editor o None, ¿faltan?)."""
    sal, ids, falta, calla = [], [], False, []
    P = q["r"]["comp"] or compases
    if q.get("fijo"):
        P = q["fijo"]["compases"]
    base = None

    def cierra_sec(r):
        c = r.get("control") or {}
        return tipo == "sec" and casa and not q.get("fijo") and not _con_pasos(r) and bool(c.get("cierre") or c.get("operadores") or c.get("fusas"))

    cierra = tipo == "bajo" or cierra_sec(q["r"]) or any(cierra_sec(mezclada(q["r"], t["r"])) for t in q["tm"])

    def cerrado(notas, r, en, P):
        """(notas, receta) de una vuelta del patrón, con los remates del bajo puestos por la escena."""
        if notas is None:
            return notas, r
        if cierra_sec(r):                            # los del motor (varía, fusas) donde van en la escena, y encima su cierre
            c = r["control"]
            if c.get("operadores") or c.get("fusas"):
                notas = con_cierres(notas, r, P, en, compases, pide, "sec")
            else:
                notas = _sin_motivo(notas, r, P)
            return notas and cierres.poner(notas, c, r["seed"], P, en, compases, estudio._ton(casa["tonica"], casa["escala"])), {**r, "motivo": 0}
        if tipo != "bajo" or not remata(q, r):
            return notas, r
        return con_cierres(notas, r, P, en, compases, pide), {**r, "motivo": 0}

    def de_vuelta(primera, r, en, P, donde):
        """Las notas de la vuelta que empieza en `en`: las de la primera, o las suyas si la secuencia ya cambió."""
        av = 0 if q.get("fijo") else grupo(en) if grupo and r is q["r"] else avance_de(tipo, r, en)
        return pide(r, P, donde, av) if av else primera

    def filtra(ns, a, b, en):
        """La curva del motor entre los compases `a` y `b`; `en`: dónde empieza esta vuelta."""
        if filtros is not None and getattr(ns, "filtro", ()):
            filtros.append((a, b, [[t + en * COMPAS, v] for t, v in ns.filtro]))

    def poner(xs, r, en, L, vuelta, tm):
        o = 12 * r["oct"] if tipo not in ("bat", "golpes") else 0
        for i, t, n, v, d, h in xs:
            if t >= L * COMPAS:
                continue
            suenan = _repite({**(ed_[i] if h else {}), "t": t, "n": n, "v": v, "d": d}, vuelta, r["seed"]) if h else ((t, d, v),)
            if h and ed_[i].get("ds"):
                calla.append((en * COMPAS + t, n, ed_[i]["ds"] * PASO))
            for t2, d2, v2 in suenan:
                if h and manos is not None:
                    manos.append(en * COMPAS + t2)
                if t2 < L * COMPAS:
                    sal.append([en * COMPAS + t2, max(0, min(127, n + o)), v2, min(d2, (compases - en) * COMPAS - t2)])
            if crudas:
                ids.append([tm or "", i, en * COMPAS + t, n + o, v, d, h, 1 if vuelta else 0])

    for a, b, tm in tramos_de(q, compases):
        if tm is None:
            r = q["r"]
            if r["calla"]:
                continue
            if base is None:
                notas = fijas(q) if q.get("fijo") else pide(r, P, a if tipo == "pads" else 0)
                if notas is None:
                    falta, notas = True, []
                base, listo = notas, trozo(notas, q["ed"], r, P, tipo)
            ed_ = q["ed"]
            c = a
            while c < b:                             # el patrón sigue su cuenta desde el 1 de la escena, también después de un tramo
                en = c // P * P
                hasta = min(b, en + P)
                suyas = de_vuelta(base, r, en, P, 0)
                if suyas is None:
                    falta, suyas = True, []
                filtra(suyas, c, hasta, en)
                if cierra:
                    ns, rr = cerrado(suyas, r, en, P)
                    if ns is None:
                        falta, ns = True, []
                    vuelta = trozo(ns, ed_, rr, P, tipo)
                else:
                    vuelta = listo if suyas is base else trozo(suyas, ed_, r, P, tipo)
                xs = [(i, t - (c - en) * COMPAS, n, v, d, h) for i, t, n, v, d, h in vuelta if (c - en) * COMPAS <= t < (hasta - en) * COMPAS]
                for i, t, n, v, d, h in xs:
                    o = 12 * r["oct"] if tipo not in ("bat", "golpes") else 0
                    k = en // P
                    if h:
                        e = {**ed_[i], "t": t}
                        suenan = _repite(e, k, r["seed"])
                        if e.get("ds"):
                            calla.append((c * COMPAS + t, n, e["ds"] * PASO))
                    else:
                        suenan = ((t, d, v),)
                    for t2, d2, v2 in suenan:
                        if h and manos is not None:
                            manos.append(c * COMPAS + t2)
                        sal.append([c * COMPAS + t2, max(0, min(127, n + o)), v2, min(d2, (b - c) * COMPAS - t2) if tipo != "pads" else d2])
                    if crudas:
                        ids.append(["", i, c * COMPAS + t, n + o, v, d, h, 1 if k else 0])
                c = hasta
        else:
            r = mezclada(q["r"], tm["r"])
            if r["calla"]:
                continue
            L = b - a
            PT = min(L, r["comp"]) if "comp" in tm["r"] and r["comp"] else L
            notas = pide(r, PT, a) if not solo_ajusta(q, tm["r"]) else fijas(q, tm["r"], a, PT)
            if notas is None:
                falta = True
                continue
            ed_ = tm["ed"]
            primera = None if cierra else trozo(notas, ed_, r, PT, tipo)
            for k in range(0, L, PT):
                suyas = de_vuelta(notas, r, k, PT, a)
                if suyas is None:
                    falta, suyas = True, []
                filtra(suyas, a + k, min(b, a + k + PT), a + k)
                xs = primera if suyas is notas else None if cierra else trozo(suyas, ed_, r, PT, tipo)
                if cierra:
                    ns, rr = cerrado(suyas, r, a + k, PT)
                    if ns is None:
                        falta, ns = True, []
                    xs = trozo(ns, ed_, rr, PT, tipo)
                poner(xs, r, a + k, min(PT, L - k), k // PT, tm["id"])
    for t, n, d in calla:                            # «deja sonar»: ese sonido no vuelve a golpear mientras dura la cola
        sal = [x for x in sal if not (x[1] == n and t < x[0] < t + d)]
    return sorted(x for x in sal if x[3] > 0), ids if crudas else None, falta


# ---------------------------------------------------------------- lo que hace la escena encima: voces, silencio y cola

def _rampa(a, b):
    """Golpes que se aceleran entre a y b (pulsos): [(t, avance 0-1)]."""
    t = a
    while t < b:
        u = (t - a) / max(1, b - a)
        yield t, u
        t += 24 if u < 0.4 else 12 if u < 0.75 else 6


def voz_en_zona(notas, modo, a, b, sig, bat, raiz_b=None):
    """Una voz dentro de un cambio de escena (goa/web/conector.js hacía esto como escena aparte)."""
    dentro = [n for n in notas if a <= n[0] < b]
    fuera = [[t, n, v, min(d, a - t) if t < a else d] for t, n, v, d in notas if not a <= t < b]
    W = max(1, b - a)
    if modo in ("igual", "") or modo not in VOCES:
        return notas
    if modo == "calla":
        nuevas = []
    elif modo == "medio":
        nuevas = [[a + (t - a) * 2, n, v, d if bat else d * 2] for t, n, v, d in dentro if a + (t - a) * 2 < b]
    elif modo == "stutter":
        nuevas, p, c, k = [], a, min(48, W // 2), 0
        while p < b and c:
            nuevas += [[p + t - a, n, min(127, round(v * (0.75 + 0.3 * (p - a) / W))), min(d, c)] for t, n, v, d in dentro if t - a < c and p + t - a < b]
            p, k = p + c, k + 1
            if k % 2 == 0:
                c = max(6, c // 2)
    elif modo == "gate":
        nuevas = [[t, n, v, max(1, min(d, round(6 * (1.1 - (t - a) / W))))] for t, n, v, d in dentro]
    elif modo == "sube" and not bat:
        nuevas = [[t, min(127, n + 12 * int((t - a) / W * 1.99 + 0.01)), v, d] for t, n, v, d in dentro]
    elif modo == "insiste" and dentro and not bat:
        alt = [n[1] for n in dentro]
        c = max(set(alt), key=alt.count)
        nuevas = [[t, c, round(60 + 60 * u), 5] for t, u in _rampa(a, b)]
    elif modo == "arpegio" and dentro and not bat:
        c = sorted(n[1] for n in dentro)[len(dentro) // 2]
        r = c if raiz_b is None else c + ((raiz_b - c + 6) % 12 - 6)
        nuevas = [[t, min(127, r + (0, 7, 12, 7)[(t - a) // 6 % 4]), round(60 + 55 * (t - a) / W), 5] for t in range(a, b, 6) if (t - a) / W > 0.5 or (t - a) // 6 % 2 == 0]
    elif modo == "entra_b":
        nuevas = [[a + t, n, v, d] for t, n, v, d in sig if t < W]
    elif bat and modo == "agudos":
        nuevas = [x for x in dentro if x[1] not in BOMBOS + CAJAS]
    elif bat and modo in ("redoble", "redoble_bombo", "bombo"):
        cuales = {"redoble": CAJAS, "bombo": BOMBOS, "redoble_bombo": BOMBOS + CAJAS}[modo]
        hay = {x[1] for x in notas} & set(cuales)
        nuevas = [[t, n, round(55 + 65 * u), 3] for t, u in _rampa(a, b) for n in hay]
    else:
        nuevas = dentro
    return sorted(fuera + nuevas)


def silencio_y_cola(notas, d, f, b, soy_cola, reversa=False):
    """El silencio antes del uno (de `f` a `b`) y lo que queda sonando en él."""
    ult = [n for n in notas if n[0] < f][-1:]
    res = [[t, n, v, min(x, f - t)] for t, n, v, x in notas if t < f] + [n for n in notas if n[0] >= b]
    c = d.get("cola") or {}
    if reversa and b > f:                            # un sample al revés que crece y termina justo en el uno
        res.append([f, _n(c.get("nota"), 60, 0, 127), 112, b - f])
    elif soy_cola and ult and b > f:
        _, n, v, _x = ult[0]
        if c.get("t") == "eco":
            paso, k, t = {1: 6, 2: 12, 3: 18, 4: 24}.get(_n(c.get("eco"), 3, 1, 4), 18), 1, f
            while t < b:
                res.append([t, n, max(1, round(v * 0.7 ** k)), 5])
                t, k = t + paso, k + 1
        elif c.get("t") == "sostiene":
            res.append([f, n, max(1, round(v * 0.7)), b - f])
        elif c.get("t") == "remate":
            res += [[t, max(0, n - (0, 1, 3, 5)[(t - f) // 6 % 4]), min(127, 75 + (t - f) // 3), 5] for t in range(f, b, 6)]
    return sorted(res)


def con_silencio(t, pistas):
    """Una transición con silencio son dos: la que prepara, que termina donde empieza el silencio, y la que lo deja
    limpio y pone el crash, el bombo y lo que entra en el uno."""
    sil = min(t.pop("_sil", 0), t["hasta"] - t["desde"] - 1)
    if sil <= 0:
        return [t]
    corte, bat, voces, fx = t["hasta"] - sil, t.get("bateria") or {}, t.get("voces") or {}, t.get("fx") or {}
    en_uno, cola = fx.get("cuando") == "uno", t.get("cola") or {}
    libres = {voces.get("puente") if voces.get("on") else None, (cola.get("pista") if cola.get("t") == "reversa" else cola.get("voz")) if cola.get("t") else None}
    antes = {**t, "hasta": corte, "bateria": {**bat, "crash": -1, "bombo": False}, "voces": {**voces, "entra": []}, "fx": {**fx, "on": bool(fx.get("on")) and not en_uno}}
    uno = {"id": f"{t['id'][:14]}_u", "on": t["on"], "receta": "corte_seco", "seed": t.get("seed", 0), "desde": corte, "hasta": t["hasta"], "hueco": [i for i in pistas if i not in libres],
           "bateria": bat, "voces": {**voces, "sale": []}, "fx": {**fx, "on": bool(fx.get("on")) and en_uno}}
    return [antes, uno]


def con_fills(golpes, q, compases, tapa_final):
    fl = q.get("fills")
    if not fl:
        return golpes
    res, largo = golpes, fl["largo"] * PASO
    for k, c in enumerate(range(fl["cada"], compases + 1, fl["cada"])):
        if c == compases and tapa_final:
            continue                                 # ahí hay una transición: gana ella
        fin = c * COMPAS
        rng = random.Random(f"{fl['seed']}:{k % 4}")
        tipo = fl["tipo"] or rng.choice([t for t in beats.FILLS if t != "corte"])
        notas = beats.fill(tipo, fl["largo"], f"{fl['seed']}:{k % 4}")
        res = [x for x in res if not (fin - largo <= x[0] < fin and x[1] in (60, 62))] + [[fin - largo + t, n, v, d] for t, n, v, d in notas]
    return sorted(res)


# ---------------------------------------------------------------- compilar: obra → arreglo

BLOQUE_ARM = ("tonica", "escala", "modo", "progresion", "cada", "viaje", "tono", "guia", "acordes", "forma", "acorde", "textura", "pulso", "azar", "profundo",
              "giro", "giro_cada", "junto", "sube", "fase", "voces", "cromatico", "suelta", "pega")


def armonias(obra, escena, tema):
    """Los bloques de armonía de una escena (en compases), sin huecos: donde no hay uno propio, la del tema."""
    base = {"tonica": tema["tonica"], "escala": tema["escala"], "junto": True, **{k: v for k, v in obra["arm"].items() if k in BLOQUE_ARM and v not in (None, "")}}
    res, x, C = [], 0, escena["compases"]
    for b in (b for b in escena["bl"] if b["k"] == "arm" and b["on"]):
        a, z = b["a"] // 16, b["b"] // 16
        if a > x:
            res.append(estudio.validar_bloque({**base, "desde": x, "compases": a - x}, tema))
        res.append(estudio.validar_bloque({**base, **{k: v for k, v in b["d"].items() if k in BLOQUE_ARM and v is not None and v != "" or k in ("giro", "acordes", "voces")}, "desde": a, "compases": z - a}, tema))
        x = z
    if x < C:
        res.append(estudio.validar_bloque({**base, "desde": x, "compases": C - x}, tema))
    return res


def cc_filtro(pista):
    """(cutoff, resonancia) según la máquina de la pista."""
    s = pista["salida"].lower()
    k = "shrub" if "fm-1" in s or "fm1" in s or "shrub" in s else next((m for x, m in (("microfreak", "microfreak"), ("mc-101", "mc101"), ("mc101", "mc101"), ("circuit", "circuit")) if x in s), "")
    k = k or (pista.get("mod") or {}).get("maquina") or ""      # detrás de un dongle el nombre no dice cuál es: lo dices tú
    dest = [(d[0].lower(), d[1]) for d in (modulacion.MAQUINAS.get(k) or {}).get("destinos", [])]
    f = next((c for n, c in dest if "cutoff" in n or "frecuencia" in n), 74)
    return f, next((c for n, c in dest if "resonancia" in n), 71)


CRUZAN = ("evolucion", "suave", "meta", "llamada")        # las de Mezcla que pueden seguir después del cambio


def ritmo_freak(p, compases, casa, bat, C):
    """La percusión de la MicroFreak: su propio ritmo. Escucha el beat: toca menos donde caen la caja y los golpes fuertes."""
    cuenta = [0] * 16
    if (p.get("ritmo") or {}).get("escucha", True):
        for ns in bat.values():
            for t, n, v, _d in ns:
                if n % 128 in CAJAS or v >= 112 and n % 128 not in BOMBOS:
                    cuenta[t // PASO % 16] += 1
    ton = estudio._ton(casa["tonica"], casa["escala"])
    return microfreak.ritmo(p["ritmo"], compases, 48 + ton.tonica, ton.intervalos, [i for i, x in enumerate(cuenta) if x >= C * 0.75])


def compilar(obra, arreglo, cfg, foco=None, solo=None):
    """El arreglo que toca el reproductor. `arreglo`: de ahí quedan el tema, las pistas (salida, canal, mute, sidechain,
    fin de frase…) y el loop. `foco`: (escena, fila) cuyas notas van con nombre para el editor.
    Devuelve (arreglo sin validar, {"crudas": [...], "falta": bool})."""
    a = {k: v for k, v in arreglo.items() if k not in ("clips", "regiones", "partes", "armonia", "armonia_tema", "tonica", "transiciones", "mezcla", "freak_fx", "conv", "taller", "obra")}
    pistas = {p["id"]: copy.deepcopy(p) for p in arreglo["pistas"]}
    a["pistas"] = list(pistas.values())
    tema, filas = arreglo["tema"], filas_de(arreglo["pistas"])
    casa, taller = obra["casa"], Taller(cfg, obra["casa"])
    ctx_sec = {"tonica": casa["tonica"], "escala": casa["escala"], "tono": 0, "raices": [0], "cerca": True}
    ctx_bajo = {"tonica": casa["tonica"], "escala": casa["escala"], "tono": 0, "raices": [0], "pura": True}
    arms = {e["id"]: armonias(obra, e, tema) for e in obra["escenas"]}
    escenas = obra["escenas"]

    def juntas(e, avance=0):
        """Con la Relación prendida, las secuencias de la escena se generan escuchándose. `avance`: la vuelta que
        empieza en ese compás, si alguna de ellas sigue cambiando."""
        rel = e.get("rel")
        if not rel:
            return {}
        ped, L = [], 1
        for f in filas:
            i, on = secuencia_en(obra, e, f["id"])
            q = obra["secs"].get(i)
            if f["tipo"] == "sec" and q and on and not q.get("fijo") and not _con_pasos(q["r"]) and _motor(f["id"], q["r"]) != "bajo":
                aj = ajustes_de("sec", q["r"], f["id"])
                gate = aj.pop("gate", None)
                L = max(L, q["r"]["comp"] or e["compases"])
                ped.append(({"motor": f["id"], "ajustes": dict(aj, seed=q["r"]["seed"])}, gate))
        if len(ped) < 2:
            return {}
        vin = {"roles": rel["roles"], "estilo": rel["estilo"], "seed": rel["seed"], "registro": rel["registro"], "densidad": rel["densidad"], **rel["ajustes"]}
        k = _huella("j", taller.hcfg, [p for p, _ in ped], L, vin, casa, avance)
        if k not in _memo:
            r = calculo.ejecutar(estudio.capturar_juntas, cfg, [p for p, _ in ped], L, vin, taller.base(), avance)
            _recuerda(k, {p["motor"]: terminar({**r[p["motor"]], "compases": L}, L, (None, g, False, p["ajustes"]["seed"], p["ajustes"].get("estilo") in ("acidotd3", "flauta"))) for p, g in ped if p["motor"] in r})
        return _memo[k]

    hechas, crudas, a_mano, filtros = {}, [], {}, {}
    orden = sorted(filas, key=lambda f: f["tipo"] == "bajo")          # el bajo al final: puede conversar con el lead

    def madre_de(e, fid):
        """La fila a la que se acomoda `fid` en esa escena. None si no está, o si se persiguen en círculo."""
        def con(x):
            c = ((obra["secs"].get(secuencia_en(obra, e, x)[0]) or {}).get("pareja") or {}).get("con")
            return c if tipos.get(c) in ("sec", "otro") and obra["secs"].get(secuencia_en(obra, e, c)[0]) else None
        visto, x = {fid}, con(fid)
        while x:
            if x in visto:
                return None
            visto.add(x)
            x = con(x)
        return con(fid)

    def fondo(e):
        """Las notas que ponen los pads (sus acordes) y el bajo (sus raíces) de una escena, en la escala de la casa."""
        hay = {f["tipo"] for f in filas if f["tipo"] in ("pads", "bajo") and (s := secuencia_en(obra, e, f["id"]))[1] and obra["secs"].get(s[0])}
        if not hay:
            return set()
        ns, res = ton_casa.notas, set()
        j = next(j for j, n in enumerate(ns) if n >= 36 and n % 12 == ton_casa.tonica)
        for b in arms[e["id"]]:
            for g in set(estudio.raices_de(estudio.validar_bloque({**b, "desde": 0, "compases": 256}, tema), e["compases"])):
                res |= {ns[j + g % len(ton_casa.intervalos) + x] % 12 for x in ((0, 2, 4) if "pads" in hay else (0,))}
        return res

    def cola(e):
        """El orden en que se arma la escena: cada madre antes que su pareja, y el bajo al final."""
        res, faltan = [], list(orden)
        while faltan:
            quedan = {x["id"] for x in faltan}
            f = next((f for f in faltan if madres[e["id"]].get(f["id"]) not in quedan), faltan[0])
            faltan.remove(f)
            res.append(f)
        return res

    tipos = {f["id"]: f["tipo"] for f in filas}
    madres = {e["id"]: {f["id"]: m for f in filas if f["tipo"] in ("sec", "otro") and (m := madre_de(e, f["id"]))} for e in escenas}
    tablas, colores = tablas_de_color(casa), {}      # las escalas que puede usar una pareja, y con cuál quedó cada una
    calladas = {}                                    # una madre apagada no suena, pero su pareja la sigue escuchando
    ton_casa = estudio._ton(casa["tonica"], casa["escala"])

    vent = {}

    def ventanas_de(e, fid):
        """Dónde suena esa fila en la escena. Si comparte máquina con otra (`pista.comparte`), donde la otra toca, calla."""
        if (e["id"], fid) in vent:
            return vent[(e["id"], fid)]
        i, on = secuencia_en(obra, e, fid)
        q, ocupado = obra["secs"].get(i), []
        grupo = (pistas.get(fid) or {}).get("comparte")
        if grupo and q:
            for g in filas:
                if g["id"] == fid:
                    break
                if g["id"] == grupo or (pistas.get(g["id"]) or {}).get("comparte") == grupo:
                    j, suena = secuencia_en(obra, e, g["id"])
                    if suena and obra["secs"].get(j):
                        otras = ventanas_de(e, g["id"])
                        ocupado += [(0, e["compases"] * 16)] if otras is None else [(a_, b_) for a_, b_, _ in otras]
        vent[(e["id"], fid)] = ventanas(bloques_en(obra, e, fid), e["compases"], tipos.get(fid, ""), sorted(ocupado)) if q else None
        return vent[(e["id"], fid)]

    def crudas_en(ids, ps):
        """Las notas del editor donde suenan. Si un trozo se oye dos veces, la segunda va como repetida."""
        res, vistas = [], set()
        for a, b, _fin, d in ps:
            for tm, i, t, *y in ids or []:
                if a + d <= t < b + d:
                    k = (tm, i, t)
                    res.append([tm, i, t - d, *y[:-1], 1 if k in vistas else y[-1]])
                    vistas.add(k)
        return res

    def pasada():
        """Expande todo lo que ya tiene notas; lo que falta queda pedido."""
        falta = False
        for e in escenas:
            C, rel = e["compases"], juntas(e)
            if rel:                                  # se escuchan entre todas: si una sigue cambiando, todas van a su vuelta
                suyas = [obra["secs"][secuencia_en(obra, e, x)[0]]["r"] for x in rel]
                a_su_vuelta = lambda en, suyas=suyas: max(avance_de("sec", r, en) for r in suyas)   # noqa: E731
            for f in cola(e):
                fid, tipo = f["id"], f["tipo"]
                if (e["id"], fid) in hechas or (e["id"], fid) in calladas:
                    continue
                i, on = secuencia_en(obra, e, fid)
                q = obra["secs"].get(i)
                if q is None or tipo == "looper" or not on and fid not in madres[e["id"]].values():
                    continue
                vs = ventanas_de(e, fid)
                ps = None if vs is None else piezas(vs, C)
                con = madres[e["id"]].get(fid)
                if con and (e["id"], con) not in hechas and (e["id"], con) not in calladas:
                    falta = True
                    continue                         # primero la madre
                es_foco = foco == (e["id"], fid)
                if tipo == "bat":
                    res = {}
                    for d in ("c", "m"):
                        if not f[d]:
                            continue
                        qd = q if not q.get("fijo") else {**q, "fijo": {**q["fijo"], "notas": (q["fijo"].get("golpes") or {}).get(d, [])}}
                        qd = {**qd, "ed": {k: x for k, x in q["ed"].items() if k.partition(".")[2].startswith(d)}}
                        # los nombres de los golpes llevan su máquina: «paso.c60»
                        dame = lambda r, L, _en, _av=0, d=d: (r.get("golpes") or {}).get(d) or []   # noqa: E731
                        notas, ids, _ = expandir(_drum(qd, d), C, "bat", dame, es_foco)
                        if ps is not None:
                            notas, ids = colocar(notas, ps), crudas_en(ids, ps)
                        res[d] = notas
                        if es_foco:
                            crudas.extend([x[0], _nombre(x[1], d), *x[2:]] for x in ids)
                    hechas[(e["id"], fid)] = res
                    continue
                lead, en_arm = None, arms[e["id"]]
                if tipo == "bajo" and _conversa(q):
                    con = (q["r"]["control"] or {}).get("conversa_con")
                    vs = [g["id"] for g in filas if g["tipo"] == "sec" and hechas.get((e["id"], g["id"]))]
                    v = con if con in vs else vs[0] if vs else None
                    if v:
                        lead = {"notas": hechas[(e["id"], v)], "compases": C}
                    elif any(g["tipo"] == "sec" and secuencia_en(obra, e, g["id"])[0] and secuencia_en(obra, e, g["id"])[1] for g in filas) and taller.faltan:
                        falta = True
                        continue                     # primero el lead
                if tipo == "pads" and not q.get("fijo"):
                    trozos, todo, ids, ff = [], [], [], False
                    for b in en_arm:                  # un clip por bloque de armonía: cada uno con sus acordes
                        qb = recorta(q, b["desde"], b["compases"])
                        arm = {**b, "desde": 0}
                        ns, idb, fb = expandir(qb, b["compases"], "pads", lambda r, L, en, _av=0, arm=arm: taller.notas("pads", r, L, {**arm, "compases": 256, "fase": 0, **_pad_de(r)}, en + arm.get("fase", 0)), es_foco)
                        ff = ff or fb
                        raices = estudio.raices_de(estudio.validar_bloque({**arm, "compases": 256}, tema), b["compases"])
                        trozos.append((b["desde"], b["compases"], ns, {"tonica": b["tonica"], "escala": escala_base(b["escala"]), "tono": b["tono"], "raices": raices}))
                        ids += [_sin_correr(x, b["desde"], q["tm"]) for x in idb or []]
                    if ff:
                        falta = True
                        continue
                    if ps is not None:
                        trozos = [(x, L, [n for a_, b_, fin_, _ in ps for n in ([t, k_, v, min(d, fin_ - x * COMPAS - t)] for t, k_, v, d in ns if a_ <= x * COMPAS + t < b_)], ctx) for x, L, ns, ctx in trozos]
                        ids = crudas_en(ids, ps)
                    hechas[(e["id"], fid)] = {"trozos": trozos}
                    crudas.extend(ids)
                    continue
                def dame(r, L, en, avance=0):   # noqa: E306
                    if tipo == "golpes":              # samples y otros kits: solo lo que pones a mano
                        return []
                    if tipo == "sec" and (q.get("freak") or {}).get("tipo") == "perc" and microfreak.es_freak(pistas[fid]):
                        return Notas(ritmo_freak(q["freak"], L, casa, hechas.get((e["id"], "bat")) or {}, C))
                    if (r is q["r"] or r is sola["r"]) and fid in rel:
                        todas = juntas(e, avance)[fid] if avance else rel[fid]
                        res = Notas(x for x in todas if x[0] < L * COMPAS)
                        res.filtro = [x for x in todas.filtro if x[0] < L * COMPAS]
                        return res
                    ld = lead and {"notas": [[t - en * COMPAS, *y] for t, *y in lead["notas"] if en * COMPAS <= t < (en + L) * COMPAS], "compases": L}
                    return taller.notas(fid, r, L, lead=ld, avance=avance)
                a_mano[(e["id"], fid)], filtros[(e["id"], fid)] = [], []
                sola = _sin_manos(q) if con else q       # con pareja: primero como sería sola, después acomodada, y lo tuyo encima
                notas, ids, ff = expandir(sola, C, tipo, dame, es_foco and not con, casa, a_mano[(e["id"], fid)], filtros[(e["id"], fid)], a_su_vuelta if fid in rel else None)
                if ff:
                    falta = True
                    continue
                if con:
                    madre = como_se_oye(obra, e, con, hechas.get((e["id"], con), calladas.get((e["id"], con))), casa, (colores.get((e["id"], con)) or {}).get("escala"))
                    pj = {k: v for k, v in q["pareja"].items() if k != "con"}
                    calzan = pareja.escalas_que_calzan(madre, tablas, fondo(e))
                    todas, color = pareja.acomodar(madre, notas, C, ton_casa.notas, ton_casa.tonica, q["r"]["seed"], tablas, calzan, suya=su_color(q, tipo).get("color"), **pj)
                    colores[(e["id"], fid)] = {**color, "calzan": calzan}
                    corta = lambda r, L, en, _av=0, ns=todas: [[t - en * COMPAS, *y] for t, *y in ns if en * COMPAS <= t < (en + L) * COMPAS]   # noqa: E731
                    a_mano[(e["id"], fid)] = []
                    notas, ids, _ = expandir(_ya_puesta(q), C, tipo, corta, es_foco, None, a_mano[(e["id"], fid)])
                if ps is not None:                       # en sus bloques: lo que oyen el bajo, las parejas y el editor
                    notas, ids = colocar(notas, ps), crudas_en(ids, ps)
                    a_mano[(e["id"], fid)] = [t - d for a_, b_, _, d in ps for t in a_mano[(e["id"], fid)] if a_ + d <= t < b_ + d]
                    filtros[(e["id"], fid)] = [(max(a_, x * COMPAS - d) / COMPAS, min(b_, y * COMPAS - d) / COMPAS, [[t - d, v] for t, v in pts])
                                               for a_, b_, _, d in ps for x, y, pts in filtros[(e["id"], fid)] if x * COMPAS - d < b_ and y * COMPAS - d > a_]
                if not on:
                    calladas[(e["id"], fid)] = notas
                    continue
                hechas[(e["id"], fid)] = notas
                crudas.extend(ids or [])
        return falta

    for _ in range(6 + max((len(set(m.values())) for m in madres.values()), default=0)):                               # lead → bajo que conversa → sus remates: a lo más unas pocas vueltas
        if not pasada():
            break
        if not taller.resolver():
            break

    clips, regiones, partes, armonia, tonica, trans, mezcla, freak_fx, conv = {}, [], [], [], [], [], [], [], []
    patches = {i: [] for i in pistas}
    autos = {i: {} for i in pistas}
    fines, movidos, curvas_motor = {}, {}, {}

    def filtro_del_motor(e, f, q, cf, C, ini):
        """La curva con que el motor abre su filtro (leads, Gemini, un piano roll con curva, el filtro automático del
        bajo), al corte de su máquina. Manda lo que pusiste tú: el filtro de la escena, una curva dibujada o una fila
        de modulación en ese control. En un tramo con filtro propio, el de ese tramo."""
        cc = str(cf)
        ocupado = cc in q["cu"] or any(x.get("on") and x.get("cc") == cf for m in (q.get("modula"), pistas[f["id"]].get("mod")) for x in (m or {}).get("filas", []))
        if ocupado:
            return
        fijos = [(x, y) for x, y, tm in tramos_puestos(q, C, vent.get((e["id"], f["id"]))) if (mezclada(q["r"], tm["r"]) if tm else q["r"])["filtro"] is not None]
        for a_, b_, pts in filtros.get((e["id"], f["id"])) or []:
            if any(x < b_ and a_ < y for x, y in fijos):
                continue
            x, y = round((ini + a_) * COMPAS), round((ini + b_) * COMPAS)
            pts = [[ini * COMPAS + t, v] for t, v in pts]
            antes = [v for t, v in pts if t <= x]
            pts = [[x, antes[-1] if antes else pts[0][1]]] + [p for p in pts if x < p[0] < y]
            curvas_motor.setdefault((e["id"], f["id"]), []).extend([t - ini * COMPAS, v] for t, v in pts)
            autos[f["id"]].setdefault(cc, []).extend(_escalones(pts, y - 1))
            movidos.setdefault(f["id"], []).append((cc, y))

    ini = 0
    for k, e in enumerate(escenas):
        C, base = e["compases"], ini * 16
        sig = escenas[k + 1] if k + 1 < len(escenas) else None
        parte = {"nombre": e["nombre"], "compases": C, "tipo": e["tipo"], "energia": e["energia"], "escena": e["id"]}
        for c in ("fx", "delay", "punto", "stomp"):
            if e.get(c):
                parte[c] = e[c]
        partes.append(parte)
        if (e.get("conv") or {}).get("on"):
            conv.append({"esc": e["id"], "desde": ini, "compases": C, "c": e["conv"]})
        armonia += [{**b, "desde": b["desde"] + ini, "propia": True} for b in arms[e["id"]]]
        fin_tr = any(b["k"] == "tr" and b["on"] and b["b"] >= C * 16 for b in e["bl"])
        for b in e["bl"]:
            d = b["d"]
            if b["k"] == "ton" and b["on"]:
                tonica.append({**d, "id": b["id"], "desde": ini + b["a"] // 16, "compases": (b["b"] - b["a"]) // 16})
            elif b["k"] == "tr":
                sil = _n(d.get("sil"), 0, 0, 16)
                bt = d.get("bateria") or {}
                if (pistas.get(bt.get("pista")) or {}).get("tipo") == "bateria":
                    d = {**d, "bateria": {**bt, "crash_en": next((i for i, p in pistas.items() if p.get("tipo") == "kit"), "")}}
                trans.append({**d, "id": b["id"], "on": b["on"], "desde": base + b["a"], "hasta": base + b["b"], "_sil": sil})
            elif b["k"] == "mz" and b["on"]:
                mas = min(_n(d.get("mas"), 0, 0, 4096), sig["compases"] * 16 - 16) if sig and d.get("tipo") in CRUZAN and b["b"] >= C * 16 else 0
                corte = base + C * 16 if mas > 0 else base if d.get("viene") and k and not b["a"] and b["b"] < C * 16 else -1
                mezcla.append({**d, "id": b["id"], "desde": base + b["a"], "hasta": base + b["b"] + max(0, mas), "corte": corte})
            elif b["k"] == "mf" and b["on"] and isinstance(d.get("p"), dict):
                x, y = b["a"], b["b"]
                if d["p"].get("tipo") == "rise":         # termina siempre en el cambio de escena
                    x, y = max(0, C * 16 - (y - x)), C * 16
                freak_fx.append({"id": b["id"], "desde": base + x, "hasta": base + y, "on": True, "p": d["p"]})
        raiz_b = None
        if sig:
            b0 = arms[sig["id"]][0]
            raiz_b = (estudio.NOTAS.index(b0["tonica"]) + b0["tono"]) % 12
        for f in filas:
            fid = f["id"]
            i, on = secuencia_en(obra, e, fid)
            q = obra["secs"].get(i)
            if q is None or not on:
                continue
            pre = f"o{k}.{fid}"[:20]
            vs = vent.get((e["id"], fid))
            if f["tipo"] == "looper":
                regiones.append({"id": pre, "pista": fid, "slot": q["r"]["slot"], "desde": base, "pasos": C * 16})
                continue
            h = hechas.get((e["id"], fid))
            if h is None:
                continue
            despues = hechas.get((sig["id"], fid)) if sig else None

            def encima(notas, prox, bat, desfase=0, L=C, pid=fid):
                """Las voces del cambio, el silencio y la cola, sobre las notas de la escena."""
                for b in e["bl"]:
                    if not b["on"] or b["k"] not in ("vo", "tr"):
                        continue
                    x, y = b["a"] * PASO - desfase * COMPAS, b["b"] * PASO - desfase * COMPAS
                    if y <= 0 or x >= L * COMPAS:
                        continue
                    if b["k"] == "vo":
                        notas = voz_en_zona(notas, (b["d"].get("m") or {}).get(fid, "igual"), max(0, x), min(y, L * COMPAS), prox or [], bat, raiz_b)
                    else:
                        s = _n(b["d"].get("sil"), 0, 0, 16) * PASO
                        v = b["d"].get("voces") or {}
                        cola = b["d"].get("cola") or {}
                        if s and not (v.get("on") and v.get("puente") == fid):
                            notas = silencio_y_cola(notas, b["d"], max(0, y - s), min(y, L * COMPAS), cola.get("voz") == fid,
                                                    b["on"] and cola.get("t") == "reversa" and cola.get("pista") == pid)
                return notas

            def clip(cid, pid, notas, L, ctx, desde, estilo=""):
                c = {"nombre": f"{pistas[pid]['nombre']} · {e['nombre']}", "motor": pid, "compases": L, "notas": notas, "contexto": ctx, "estilo": estilo, "seed": q["r"]["seed"]}
                if ctx is not None or f["tipo"] != "bat":
                    c["gen"] = {"motor": pid, "ajustes": {"estilo": estilo, **({"remates": True} if f["tipo"] == "bajo" and remata(q) else {}), **(gestos_bajo(q["r"]) if f["tipo"] == "bajo" else {}), **_de_la_capa(q, f)}}
                for x in ("mods", "tarjetas", "modula", "freak", "shrub"):
                    if q.get(x):
                        c[x] = q[x]
                if q["r"]["estilo"] == "goapsy" and fid.startswith("sec"):      # su curva de filtro viaja con el clip
                    m = goapsy.modula(q["r"]["seed"], ajustes_de("sec", q["r"], fid), pistas[pid]["salida"])
                    if m and not any(x.get("semilla") == goapsy.MARCA for x in (q.get("modula") or {}).get("filas", [])):
                        c["modula"] = {"maquina": m["maquina"], "filas": m["filas"] + (q.get("modula") or {}).get("filas", [])}
                clips[cid] = c
                if vs is None:
                    regiones.append({"id": cid, "pista": pid, "clip": cid, "desde": base + desde * 16, "pasos": L * 16, "sigue": True})
                for j_, (x, y, _o) in enumerate(vs or []):      # las notas del clip ya van en su lugar: cada bloque es una ventana
                    x, y = max(x, desde * 16), min(y, (desde + L) * 16)
                    if x < y:
                        regiones.append({"id": f"{cid}~{j_}"[:24], "pista": pid, "clip": cid, "desde": base + x, "pasos": y - x, "recorte": x - desde * 16, "sigue": True})

            def curva(pid, cc, pts):
                pts = [p for p in pts if p[0] < C * COMPAS]
                if pts and vs is not None:
                    va = autos[pid].setdefault(cc, [])
                    for t, v in curva_en(pts, piezas(vs, C)):
                        if va and va[-1][0] < ini * COMPAS + t - 1 and va[-1][1] != v and va[-1][0] < ini * COMPAS:
                            va.append([ini * COMPAS + t - 1, va[-1][1]])
                        va.append([ini * COMPAS + t, v])
                elif pts:
                    pts = ([[0, pts[0][1]]] if pts[0][0] else []) + pts
                    if pts[-1][0] < C * COMPAS - 1:
                        pts = pts + [[C * COMPAS - 1, pts[-1][1]]]
                    autos[pid].setdefault(cc, []).extend([ini * COMPAS + t, v] for t, v in pts)

            fines.update({f"{fid}@{(ini + int(c)) * COMPAS}": z for c, z in (q.get("fines") or {}).items() if int(c) <= C})
            if f["tipo"] == "bat":
                for d in ("c", "m"):
                    if d in h:
                        ns = con_fills(h[d], q, C, fin_tr) if d == "c" else h[d]
                        clip(f"{pre}.{d}", f[d], encima(ns, (despues or {}).get(d), True, pid=f[d]), C, None, 0)
                for k_, pts in (q.get("cub") or {}).items():
                    if f[k_[0]]:
                        curva(f[k_[0]], k_[2:], pts)
                continue
            if isinstance(h, dict):
                for j, (desde, L, ns, ctx) in enumerate(h["trozos"]):
                    prox = despues["trozos"][0][2] if isinstance(despues, dict) and despues.get("trozos") else []
                    clip(f"{pre}.{j}", fid, encima(ns, prox, False, desde, L), L, ctx, desde, q["r"]["estilo"])
            else:
                ctx = None if f["tipo"] in ("golpes",) else (q.get("fijo") or {}).get("contexto") or (ctx_bajo if f["tipo"] == "bajo" else {**ctx_sec, **su_color(q, f["tipo"])})
                if ctx and colores.get((e["id"], fid), {}).get("escala"):       # la escala con que quedó la pareja
                    ctx = {**ctx, "color": colores[(e["id"], fid)]["escala"]}
                if ctx:
                    ctx = {**ctx, **como_sigue(q, f, filas, a_mano.get((e["id"], fid)))}
                clip(pre, fid, encima(h, despues if isinstance(despues, list) else [], False), C, ctx, 0, q["r"]["estilo"])
            # El sonido: patch y filtro de la escena, y los de cada tramo.
            cf, cr = cc_filtro(pistas[fid])
            for x, y, tm in tramos_puestos(q, C, vs):
                r = mezclada(q["r"], tm["r"]) if tm else q["r"]
                if r["patch"]:
                    patches[fid].append([base + round(x * 16), r["patch"], ""])
                for cc, v in ((cf, r["filtro"]), (cr, r["reso"])):
                    if v is not None and str(cc) not in q["cu"]:
                        va = autos[fid].setdefault(str(cc), [])
                        t0 = round((ini + x) * COMPAS)
                        if vs is not None and va and va[-1][0] < t0 - 1:
                            va.append([t0 - 1, va[-1][1]])      # entre dos bloques queda quieto: no va subiendo de uno a otro
                        va.extend([[t0, v], [round((ini + y) * COMPAS) - 1, v]])
            for cc, pts in q["cu"].items():
                curva(fid, cc, pts)
            filtro_del_motor(e, f, q, cf, C, ini)
        ini += C
    for fid, suyos in movidos.items():
        soltar_filtro(autos[fid], suyos, ini * COMPAS)
    trans = [x for t in trans for x in con_silencio(t, pistas)]
    for i, p in pistas.items():
        comparten = p.get("comparte") or any(x.get("comparte") == i for x in pistas.values())
        p["patches"] = sorted(patches[i]) if comparten else _sin_repetir(patches[i])      # otra secuencia pudo cambiarle el sonido
        p["auto"] = autos[i]
        if i == "pads":
            p["vivo"] = False
    a.update(clips=clips, regiones=regiones, partes=partes, armonia=armonia, tonica=tonica, transiciones=trans, mezcla=mezcla, freak_fx=freak_fx, conv=conv, fines=fines, obra=obra)
    return a, {"crudas": sorted(crudas, key=lambda x: x[2]), "armonias": arms, "obra": obra, "hechas": hechas, "calladas": calladas, "colores": colores, "tablas": tablas, "filtros": curvas_motor}


REPOSO = 110        # donde la app deja el filtro de una secuencia cuando nadie lo mueve (`filtro_reposo`)


def _escalones(pts, fin):
    """Los puntos de una curva que el motor manda por escalones: un salto grande llega en su momento, no de a poco."""
    res = []
    for t, v in pts:
        if res and abs(v - res[-1][1]) > 8 and t - 1 > res[-1][0]:
            res.append([t - 1, res[-1][1]])
        res.append([t, v])
    return res + ([[fin, res[-1][1]]] if res and res[-1][0] < fin else [])


def soltar_filtro(auto, suyos, total):
    """Donde termina la curva de un motor y nada la sigue, el filtro vuelve a su reposo (como al apagarla en la app)."""
    for cc, y in suyos:
        pts = auto[cc]
        if any(y <= t <= y + 1 for t, _ in pts):
            continue
        sigue = min((t for t, _ in pts if t > y), default=None)
        t = min(y, total - 1)
        antes = [p for p in pts if p[0] < t - 1]
        pts[:] = antes + [p for p in pts if p[0] > t] + [[t - 1, antes[-1][1]], [t, REPOSO]] + ([[sigue - 1, REPOSO]] if sigue and sigue - 1 > t else [])
        pts.sort()


def escala_base(esc):
    """La escala en que los motores generan de verdad: las de color y las ragas pasan por la más parecida (como `con_armonia`)."""
    from . import escalas
    return esc if esc in escalas.ESCALAS else "frigio_dominante" if 4 in estudio._escalas()[esc] else "frigio"


def _pad_de(r):
    """El pad de la receta manda sobre el del bloque de armonía."""
    c = r.get("control") or {}
    return {**({"acorde": r["estilo"]} if r["estilo"] else {}), **{k: c[k] for k in ("textura", "pulso", "azar", "profundo") if k in c}}


def _conversa(q):
    return any((x.get("control") or {}).get("conversa") for x in [q["r"], *(t["r"] for t in q["tm"])])


def _sin_repetir(xs):
    res = []
    for x in sorted(xs):
        if not res or res[-1][1] != x[1]:
            res.append(x)
    return res


def _nombre(i, d):
    p, _, n = i.partition(".")
    return f"{p}.{d}{n}"


def tablas_de_color(casa):
    """{escala: {nota de la casa: la que suena en esa escala}}, igual que al tocar (`estudio.mapear`)."""
    k = (casa["tonica"], casa["escala"])
    if k not in _tablas:
        notas = estudio._ton(*k).notas
        _tablas[k] = {e: {n: estudio.mapear(n, (casa["tonica"], casa["escala"], 0, 0), (casa["tonica"], e, 0, 0)) for n in notas} for e in DE_COLOR}
    return _tablas[k]


# Las que una pareja puede usar: las mismas de «Su propia escala».
DE_COLOR = ("raga:hijaz", "raga:bhairav", "raga:todi", "raga:marwa", "doble_armonica", "persa", "enigmatica", "locrio", "octatonica", "menor", "menor_armonica", "dorico")
_tablas = {}


def como_se_oye(obra, e, fid, notas, casa, color=""):
    """Las notas de una madre con sus modificadores y tarjetas, que se aplican recién al sonar: la pareja calza con eso."""
    q, C = obra["secs"][secuencia_en(obra, e, fid)[0]], e["compases"]
    ctx = {"tonica": casa["tonica"], "escala": casa["escala"], "tono": 0, "raices": [0]}
    if q.get("mods"):
        notas = estudio.aplicar_mods(notas, C, q["mods"], ctx)
    if q.get("tarjetas"):
        notas = estudio.aplicar_tarjetas(notas, C, q["tarjetas"], ctx)
    color = color or su_color(q, tipo_de(fid)).get("color")
    if color:                                        # la madre con su propia escala se oye en esa
        t = tablas_de_color(casa).get(color) or {}
        notas = [[x[0], t.get(x[1], x[1]), *x[2:]] for x in notas]
    return [list(x[:4]) for x in notas]


def _sin_manos(q):
    """La secuencia como la hace su receta: sin lo hecho a mano ni la octava (se ponen después de acomodarla)."""
    quita = lambda r: {k: v for k, v in r.items() if k != "oct"}   # noqa: E731
    return {**q, "ed": {}, "r": {**q["r"], "oct": 0}, "tm": [{**t, "ed": {}, "r": quita(t["r"])} for t in q["tm"]]}


def _ya_puesta(q):
    """Para poner encima lo tuyo cuando las notas ya vienen acomodadas a toda la escena: nada se repite ni se vuelve a formar."""
    r = {**q["r"], "comp": 0, "motivo": 0, "ambito": 0, "control": {}, "extra": {}}
    return {**{k: v for k, v in q.items() if k != "fijo"}, "r": r,
            "tm": [{**t, "r": {k: v for k, v in t["r"].items() if k in ("oct", "calla", "seed")}} for t in q["tm"]]}


def _drum(q, d):
    """Los nombres «paso.c60» como «paso.60» para esta máquina."""
    quita = lambda ed: {f"{k.partition('.')[0]}.{k.partition('.')[2][1:]}": x for k, x in ed.items() if k.partition(".")[2][:1] == d}   # noqa: E731
    return {**q, "ed": quita(q["ed"]), "tm": [{**t, "ed": quita(t["ed"])} for t in q["tm"]]}


def _corre(ed, pasos, hasta=65536):
    """Lo hecho a mano, corrido `pasos` hacia la izquierda (solo lo que queda dentro de [0, hasta))."""
    res = {}
    for k, x in ed.items():
        cab = k.partition("_")[0].partition(".")[0]
        if cab.isdigit() and 0 <= int(cab) - pasos < hasta:
            res[f"{int(cab) - pasos}{k[len(cab):]}"] = None if x is None else {**x, "t": max(0, x["t"] - pasos * PASO)}
    return res


def recorta(q, desde, largo):
    """La parte de una secuencia de acordes que cae en un bloque de armonía."""
    a, b = desde * 16, (desde + largo) * 16
    tm = [{**t, "a": max(t["a"], a) - a, "b": min(t["b"], b) - a, "ed": _corre(t["ed"], max(0, a - t["a"]))} for t in q["tm"] if t["b"] > a and t["a"] < b]
    return {**q, "r": {**q["r"], "comp": 0}, "tm": tm, "ed": _corre(q["ed"], a, b - a)}


def _sin_correr(x, desde, tramos):
    """El nombre de una nota de los pads, contado desde donde empieza su tramo o la escena."""
    tm, i, t, *resto = x
    d = desde * 16 if not tm else max(0, desde * 16 - next((y["a"] for y in tramos if y["id"] == tm), 0))
    cab = i.partition("_")[0].partition(".")[0]
    return [tm, f"{int(cab) + d}{i[len(cab):]}", t + desde * COMPAS, *resto]


# ---------------------------------------------------------------- lo que ve la pantalla

def huella(arreglo):
    """Para saber si el tema se cambió en el Estudio de siempre después de guardarlo aquí."""
    return _huella([arreglo.get(k) for k in ("partes", "clips", "regiones", "transiciones", "mezcla", "tonica", "armonia")])


def lo_que_suena(tocador, obra, filas, pistas):
    """{escena: {fila: [[t, nota, vel, dur]]}} desde los eventos ya compilados (con transiciones, mezcla y armonía)."""
    dueno = {}
    por_id = {p["id"]: p for p in pistas}
    for f in filas:
        for pid in f["pistas"]:
            p = por_id[pid]
            if not p.get("mute"):
                dueno.setdefault((p["salida"], p["canal"] - 1), []).append((f["id"], "m" if pid == f.get("m") else ""))
    bordes, x = [], 0
    for e in obra["escenas"]:
        bordes.append((x, x + e["compases"] * COMPAS, e))
        x += e["compases"] * COMPAS
    res = {e["id"]: {} for e in obra["escenas"]}
    tiene = {(e["id"], f["id"]): (lambda s: bool(s[0] and s[1]))(secuencia_en(obra, e, f["id"])) for e in obra["escenas"] for f in filas}
    zonas = {}
    for r in (tocador.arreglo or {}).get("regiones") or []:
        zonas.setdefault(r["pista"], []).append((r["desde"] * PASO, (r["desde"] + r["pasos"]) * PASO))
    k = 0
    for t in sorted(tocador.eventos):
        while k < len(bordes) and t >= bordes[k][1]:
            k += 1
        if k >= len(bordes):
            break
        a, _, e = bordes[k]
        for s, c, n, v, d in tocador.eventos[t]:
            ds = dueno.get((s, c)) or ()
            q = next((y for y in ds if tiene.get((e["id"], y[0]))), ds[0] if ds else None)   # dos pistas en el mismo canal
            if len(ds) > 1 and any(por_id.get(y[0], {}).get("comparte") for y in ds):        # por turnos: la que toca ahí
                q = next((y for y in ds if any(a_ <= t < b_ for a_, b_ in zonas.get(y[0], ()))), q)
            if q:
                res[e["id"]].setdefault(q[0], []).append([t - a, n + (128 if q[1] else 0), v, d])
    return res


def mapa(obra, arreglo, escena, fila, cfg):
    """Por compás de una escena: a qué nota lleva la armonía cada nota escrita ([24..119] → nota). Sale de compilar
    un clip con todas las notas, así que es exactamente lo que hace el reproductor."""
    p = next((p for p in arreglo["pistas"] if p["id"] == fila), None)
    if p is None or p.get("tipo", "notas") != "notas":
        return None
    ini = 0
    for e in arreglo["partes"]:
        if e.get("escena") == escena:
            C = e["compases"]
            break
        ini += e["compases"]
    else:
        return None
    r = next((r for r in arreglo["regiones"] if r["pista"] == fila and ini * 16 <= r["desde"] < (ini + C) * 16), None)
    if r is None:
        return None
    a = {k: arreglo[k] for k in ("tema", "armonia", "tonica", "partes")}
    a["pistas"] = [{**p, "mute": False, "solo": False, "fin": None, "sidechain": None, "mod": None, "patches": [], "auto": {}, "vivo": False}]
    a["clips"], a["regiones"] = {}, []
    enteras = {}                                     # en bloques, el clip va por partes: aquí se mira completo
    for r in (r for r in arreglo["regiones"] if r["pista"] == fila and ini * 16 <= r["desde"] < (ini + C) * 16):
        if "~" in r["id"]:
            r = {**r, "id": r["clip"], "desde": r["desde"] - r.get("recorte", 0), "pasos": arreglo["clips"][r["clip"]]["compases"] * 16, "recorte": 0}
        enteras.setdefault(r["id"], r)
    for r in enteras.values():
        L = r["pasos"] // 16
        ctx = arreglo["clips"][r["clip"]].get("contexto")
        ctx = ctx and {**{k: v for k, v in ctx.items() if k not in ("guiada", "anticipa", "manos")}, "por_compas": True}
        a["clips"][r["id"]] = {"motor": fila, "compases": L, "contexto": ctx,
                               "notas": [[b * COMPAS + i, 24 + i, 100, 1] for b in range(L) for i in range(COMPAS)]}
        a["regiones"].append({**r, "clip": r["id"]})
    e = estudio.Estudio(None)
    e.cfg, e.arreglo, e.escucha = cfg, a, {"pista": "", "limpio": True}
    e.compilar()
    todos, indice, visto = [], [], {}
    for b in range(C):
        fila_ = tuple((e.eventos.get((ini + b) * COMPAS + i) or [(0, 0, 24 + i)])[0][2] for i in range(COMPAS))
        indice.append(visto.setdefault(fila_, len(visto)))
    todos = [list(x) for x in visto]
    # Las que no van con su compás (apoyadas en el acorde, conducidas al que viene, una voz del viaje con desfase): una por una.
    suyas = [r for r in arreglo["regiones"] if r["pista"] == fila and ini * 16 <= r["desde"] < (ini + C) * 16]
    e.arreglo = {**a, "clips": {r["clip"]: arreglo["clips"][r["clip"]] for r in suyas}, "regiones": suyas}
    e.traza = {}
    e.compilar()
    x = [[t - ini * COMPAS, n, y] for (t, n), y in sorted(e.traza.items())
         if 24 <= n < 24 + COMPAS and todos[indice[min(C - 1, (t // COMPAS) - ini)]][n - 24] != y]
    return {"m": todos, "i": indice, **({"x": x} if x else {})}


# ---------------------------------------------------------------- empezar

def _azar():
    return "%04X-%04X" % (random.randrange(65536), random.randrange(65536))


def receta_nueva(tipo, estilo="", **x):
    r = {"seed": _azar(), "estilo": estilo, "dens": 100, "oct": 0, "comp": 0 if tipo == "pads" else 8, "motivo": 0, "ambito": 0, "patch": 0, "calla": False,
         "filtro": None, "reso": None, "control": {}, "extra": {}, "slot": 1}
    r.update(x)
    return r


def tramo_auto(pista, a, b, solo=None):
    """Las curvas de una pista entre dos pulsos del tema, contadas desde `a`: {cc: puntos}."""
    res = {}
    for cc, pts in (pista.get("auto") or {}).items():
        if (solo is None or cc in solo) and pts and any(a <= x[0] < b for x in pts):
            v = estudio.valor_en(pts, a)             # None: la curva empieza más adelante
            res[cc] = [*([] if v is None else [[0, round(v)]]), *[[x[0] - a, x[1]] for x in pts if (a if v is None else a + 1) <= x[0] < b]]
    return res


def recoger_toma(a, claves, desde, hasta):
    """Lo grabado moviendo perillas quedó en las pistas del arreglo: pasa a las secuencias de las escenas por donde
    pasó la toma, así sigue ahí al guardar y viaja con ellas. `claves`: [(pista, cc)]."""
    obra, ini, n = a["obra"], 0, 0
    pistas = {p["id"]: p for p in a["pistas"]}
    for e in obra["escenas"]:
        x, y = ini * COMPAS, (ini + e["compases"]) * COMPAS
        ini += e["compases"]
        if y <= desde or x > hasta:
            continue
        for f in filas_de(a["pistas"]):
            q = obra["secs"].get(secuencia_en(obra, e, f["id"])[0])
            for pid in f["pistas"]:
                cu = tramo_auto(pistas[pid], x, y, {str(cc) for p, cc in claves if p == pid}) if q else {}
                if not cu:
                    continue
                n += len(cu)
                if f["tipo"] == "bat":
                    d = "m" if pid == f["m"] else "c"
                    q.setdefault("cub", {}).update({f"{d}:{cc}": pts for cc, pts in cu.items()})
                else:
                    q["cu"].update(cu)
    return n


def para_traer(a, cfg, tonica, escala):
    """Las secuencias de otro tema, listas para copiar aquí: {filas, escenas: [{nombre, compases, q}], secs}."""
    a = con_kit(a, cfg)
    o = validar(a.get("obra") or desde_arreglo(a), a["pistas"])
    o = remapear(o, tonica, escala_base(escala))
    for q in o["secs"].values():
        q["hist"] = []
    res = []
    for e in o["escenas"]:
        qs = {f["id"]: secuencia_en(o, e, f["id"])[0] for f in filas_de(a["pistas"])}
        res.append({"nombre": e["nombre"], "compases": e["compases"], "q": {k: v for k, v in qs.items() if v}})
    return {"filas": filas_de(a["pistas"]), "escenas": res, "secs": o["secs"]}


def desde_arreglo(a):
    """El tema de antes, como escenas: cada parte, una escena; lo que suena queda tal cual (notas fijas) hasta que
    cambies su receta. Los estados del Taller, si están, dejan puesta la seed y el estilo."""
    filas, tema = filas_de(a["pistas"]), a["tema"]
    secs, escenas, ini, n = {}, [], 0, 0
    for k, p in enumerate(a["partes"]):
        C, a0, a1 = p["compases"], ini * 16, (ini + p["compases"]) * 16
        e = {"id": str(p.get("escena") or f"e{k}")[:16], "nombre": p["nombre"] or f"Escena {k + 1}", "compases": C, "tipo": p.get("tipo", ""), "energia": p.get("energia", 0.5),
             "q": {}, "on": {}, "bl": []}
        for c in ("fx", "delay", "punto", "stomp"):
            if p.get(c):
                e[c] = p[c]
        if any(x["id"] == e["id"] for x in escenas):
            e["id"] = f"e{k}"
        inst = {t.get("pista"): t for t in ((a.get("taller") or {}).get(p.get("escena")) or {}).get("inst", []) if isinstance(t, dict)}
        for f in filas:
            golpes, ctx, sec = {}, None, {}
            for pid in f["pistas"]:
                rs = [r for r in a["regiones"] if r["pista"] == pid and r["desde"] < a1 and r["desde"] + r["pasos"] > a0 and not r.get("inactiva")]
                if not rs:
                    continue
                if f["tipo"] == "looper":
                    sec = {"r": receta_nueva("looper", slot=rs[0].get("slot", 1))}
                    continue
                ns = []
                for r in sorted(rs, key=lambda r: r["desde"]):
                    cl = a["clips"].get(r["clip"])
                    if not cl:
                        continue
                    c2 = cl.get("contexto") if r.get("sigue", True) else None
                    ctx = ctx or c2
                    src = estudio.aplicar_mods(cl["notas"], cl["compases"], cl.get("mods"), cl.get("contexto")) if cl.get("mods") else cl["notas"]
                    if cl.get("tarjetas"):
                        src = estudio.aplicar_tarjetas(src, cl["compases"], cl["tarjetas"], cl.get("contexto"))
                    if cl.get("freak") and "freak" not in sec:
                        sec["freak"] = cl["freak"]
                    if cl.get("shrub") and "shrub" not in sec:
                        sec["shrub"] = cl["shrub"]
                    if cl.get("modula") and "modula" not in sec:
                        sec["modula"] = cl["modula"]
                    V, x0 = cl["compases"] * COMPAS, r["desde"] * PASO
                    calla = [(x * PASO, y * PASO) for x, y in r.get("silencios") or []] + ([((r["pasos"] - r["calla_fin"]) * PASO, r["pasos"] * PASO)] if r.get("calla_fin") else [])
                    for v0 in range(-r.get("recorte", 0) * PASO, r["pasos"] * PASO, V):
                        for t, m, v, d in src:
                            q = v0 + t
                            if not 0 <= q < r["pasos"] * PASO or not a0 * PASO <= x0 + q < a1 * PASO or any(x <= q < y for x, y in calla):
                                continue
                            if c2 and ctx and c2 != ctx:      # todo el trozo queda escrito en un solo contexto
                                o = (c2["tonica"], c2["escala"], c2["raices"][t // COMPAS % len(c2["raices"])], c2["tono"])
                                m = estudio.mapear(m, o, (ctx["tonica"], ctx["escala"], 0, ctx["tono"]))
                            elif ctx and len(set(ctx["raices"])) > 1:
                                o = (ctx["tonica"], ctx["escala"], ctx["raices"][t // COMPAS % len(ctx["raices"])], ctx["tono"])
                                m = estudio.mapear(m, o, (ctx["tonica"], ctx["escala"], 0, ctx["tono"]))
                            ns.append([x0 + q - a0 * PASO, max(0, min(127, m + r.get("transponer", 0))), v, min(d, a1 * PASO - x0 - q)])
                golpes["m" if pid == f.get("m") and f["id"] == "bat" else "c"] = sorted(ns)
            if f["tipo"] == "looper" and sec or any(golpes.values()):
                t = inst.get(f["id"]) or {}
                r = sec.get("r") or receta_nueva(f["tipo"], str(t.get("estilo") or ""), dens=t.get("densidad", 100), control=t.get("control") or {}, extra=t.get("extra") or {}, comp=t.get("compases") or 8)
                if t.get("seed"):
                    r["seed"] = t["seed"]
                q = {**sec, "r": r}
                if golpes:
                    q["fijo"] = {"compases": C, "notas": golpes.get("c", []) if f["id"] != "bat" else [], "contexto": {**ctx, "raices": [0]} if ctx else None}
                    if any(t.get(c) for c in ("octava", "motivo", "ambito")):
                        q["fijo"]["suelta"] = {"oct": t.get("octava"), "motivo": t.get("motivo"), "ambito": t.get("ambito")}
                    if f["id"] == "bat":
                        q["fijo"]["golpes"] = golpes
                pid = f["pistas"][0]
                pista = next(p for p in a["pistas"] if p["id"] == pid)
                pt = [x for x in pista.get("patches") or [] if a0 <= x[0] < a1]
                if pt:
                    r["patch"] = pt[0][1]
                cu = tramo_auto(pista, a0 * PASO, a1 * PASO)
                if f["tipo"] == "bat":
                    q["cub"] = {}
                    for d in ("c", "m"):
                        px = next((p for p in a["pistas"] if p["id"] == f[d]), None)
                        q["cub"].update({f"{d}:{cc}": pts for cc, pts in tramo_auto(px or {}, a0 * PASO, a1 * PASO).items()})
                else:
                    q["cu"] = cu
                q["fines"] = {str(int(t) // COMPAS - ini): z for x, _, t in (k.rpartition("@") for k in a.get("fines") or {}) if x == pid and a0 * PASO < int(t) <= a1 * PASO and int(t) % COMPAS == 0
                              for z in [a["fines"][f"{x}@{t}"]]}
                n += 1
                secs[f"q{n}"], e["q"][f["id"]], e["on"][f["id"]] = q, f"q{n}", True
        pads = next((p for p in a["pistas"] if p["id"] == "pads"), None)
        if pads and pads.get("vivo") and "pads" not in e["q"]:       # el pad en vivo sigue sonando: ahora es una secuencia más
            n += 1
            secs[f"q{n}"], e["q"]["pads"], e["on"]["pads"] = {"r": receta_nueva("pads")}, f"q{n}", True
        for i, b in enumerate(a["armonia"]):
            x, y = max(b["desde"], ini), min(b["desde"] + b["compases"], ini + C)
            if y > x:
                e["bl"].append({"id": f"a{k}_{i}", "k": "arm", "a": (x - ini) * 16, "b": (y - ini) * 16, "d": {**{c: b[c] for c in BLOQUE_ARM if c in b}, **({"fase": b.get("fase", 0) + x - b["desde"]} if x > b["desde"] or b.get("fase") else {})}})
        for i, b in enumerate(a.get("tonica") or []):
            x, y = max(b["desde"], ini), min(b["desde"] + b["compases"], ini + C)
            if y > x:
                e["bl"].append({"id": f"t{k}_{i}", "k": "ton", "a": (x - ini) * 16, "b": (y - ini) * 16, "d": {**{c: v for c, v in b.items() if c not in ("id", "desde", "compases")}, "fase": b.get("fase", 0) + x - b["desde"]}})
        for c, lista in (("tr", a.get("transiciones") or []), ("mz", a.get("mezcla") or [])):
            for t in lista:
                if a0 < t["hasta"] <= a1:            # vive en la escena donde termina
                    e["bl"].append({"id": t["id"], "k": c, "a": max(0, t["desde"] - a0), "b": t["hasta"] - a0, "on": t.get("on", True), "d": {x: v for x, v in t.items() if x not in ("id", "desde", "hasta", "on")}})
                    d, bt = e["bl"][-1]["d"], t.get("bateria") or {}
                    if c == "tr" and next((p.get("tipo") for p in a["pistas"] if p["id"] == bt.get("pista")), "") == "bateria":
                        d["bateria"] = {**bt, "crash": -1}   # en la Circuit no sonaba: traído, sigue igual (se puede elegir en el bloque)
        escenas.append(e)
        ini += C
    b0 = (a["armonia"] or [{}])[0]
    return {"casa": {"tonica": tema["tonica"], "escala": tema["escala"]}, "arm": {c: b0[c] for c in BLOQUE_ARM if c in b0 and c not in ("tonica", "escala")},
            "escenas": escenas or [{"id": "e0", "nombre": "Escena 1", "compases": 16}], "secs": secs}


FORMA = (("Intro", 16, "intro", 0.2), ("Groove", 32, "groove", 0.55), ("Descanso", 16, "break", 0.3), ("Clímax", 32, "climax", 0.95), ("Bajada", 16, "break", 0.4),
         ("Groove 2", 32, "drop", 0.75), ("Outro", 16, "outro", 0.15))


def nueva(tema, pistas, forma=FORMA):
    """Un tema vacío con su forma: las escenas listas, sin pistas dentro."""
    return {"casa": {"tonica": tema["tonica"], "escala": tema["escala"]}, "arm": {"modo": "progresion", "progresion": "i_bII", "cada": 4, "junto": True},
            "escenas": [{"id": f"n{k}", "nombre": n, "compases": c, "tipo": t, "energia": x, "q": {}, "on": {}, "bl": []} for k, (n, c, t, x) in enumerate(forma)], "secs": {}}


def con_kit(arreglo, cfg):
    """La batería de la MC-101 (canal 8) como el Taller: si falta el kit, se agrega."""
    if any(p.get("tipo") == "kit" for p in arreglo["pistas"]):
        return arreglo
    sal = next((p["salida"] for p in arreglo["pistas"] if p.get("tipo") == "looper"), None) or next((m[2] for m in estudio.motores_de(cfg) if "mc-101" in m[2].lower() or "ch345" in m[2].lower()), "MC-101")
    filas = [{"nombre": n, "nota": m, "papel": p} for n, m, p in (("Bombo", 36, "bombo"), ("Rim", 37, "perc"), ("Caja", 38, "caja"), ("Clap", 39, "perc2"), ("Hat cerrado", 42, "hat"),
             ("Hat pedal", 44, "shaker"), ("Hat abierto", 46, "capa"), ("Tom bajo", 41, "tom"), ("Tom medio", 45, "tom"), ("Tom alto", 48, "tom"), ("Crash", 49, ""), ("Ride", 51, "ride"), ("FX 1", 60, ""), ("FX 2", 62, ""))]
    return {**arreglo, "pistas": arreglo["pistas"] + [{"id": "kit-taller", "nombre": "Batería MC-101", "salida": sal, "canal": 8, "tipo": "kit", "color": "#f0a46b", "nivel": 100, "filas": filas}]}


def remapear(obra, tonica, escala):
    """Cambió la escala del tema: lo escrito a mano pasa a la nueva por grados."""
    de, a = (obra["casa"]["tonica"], obra["casa"]["escala"], 0, 0), (tonica, escala, 0, 0)
    for q in obra["secs"].values():
        if (q["r"].get("golpes") or (q.get("fijo") or {}).get("golpes")):
            continue
        for ed in [q["ed"], *(t["ed"] for t in q["tm"])]:
            for x in ed.values():
                if x and 0 <= x["n"] <= 127:
                    x["n"] = estudio.mapear(x["n"], de, a)
    obra["casa"] = {"tonica": tonica, "escala": escala}
    return obra


def para_la_pantalla(tocador, arreglo, hecho, vistos=None, solo=None):
    """{"escena|fila": {h, n: [[t, nota, vel, dur]]}} de lo que cambió desde `vistos` ({clave: h}). Los golpes de la
    MC-101 van con 128 encima de su nota. Una pista callada se ve igual, con lo escrito."""
    o, filas = arreglo["obra"], filas_de(arreglo["pistas"])
    suena = lo_que_suena(tocador, o, filas, arreglo["pistas"])
    por_id = {p["id"]: p for p in arreglo["pistas"]}
    hay_solo = any(p.get("solo") for p in arreglo["pistas"])
    res, vistos = {}, vistos or {}
    for e in o["escenas"]:
        for f in filas:
            i, on = secuencia_en(o, e, f["id"])
            k = f"{e['id']}|{f['id']}"
            ns = suena[e["id"]].get(f["id"], [])
            if i and all(por_id[x].get("mute") or (hay_solo and not por_id[x].get("solo")) for x in f["pistas"]):
                h = hecho["hechas"].get((e["id"], f["id"])) or []
                if isinstance(h, dict):
                    ns = sorted([[t + d * COMPAS, *y] for d, _, xs, _ in h["trozos"] for t, *y in xs] if "trozos" in h else [[t, n + (128 if d == "m" else 0), v, x] for d, xs in h.items() for t, n, v, x in xs])
                else:
                    ns = h
            if not i or not on:
                ns = []
            c = hecho.get("filtros", {}).get((e["id"], f["id"])) or []      # el filtro que mueve su motor (para congelarlo con las notas)
            h = _huella(ns, c)[:10] if c else _huella(ns)[:10]
            if vistos.get(k) != h:
                res[k] = {"h": h, "n": ns, **({"f": c} if c else {})}
    return res
