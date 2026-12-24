"""Relevo: mezcla la escena que sale (A) con la que entra (B) como un DJ, sin parar ni agregar compases.

Es un clip de la línea de tiempo anclado en una frontera (`en`, el primer compás de B): no toca tus clips. Actúa al
compilar, sobre las notas ya armadas y antes de las transiciones, así los rises, fills y breaks quedan encima.
Los eventos son {pulso: [(salida, canal, nota, fuerza, largo)]}.

- suave: en los últimos compases de A van entrando las voces de B (una a una, creciendo), la batería cambia por
  capas (primero hats, luego caja; el bombo recién en el 1 de B) y lo que no sigue se va apagando.
- eco: B entra en su 1 y el último compás del lead de A sigue repitiéndose sobre B, cada vez más suave.
- meta: el riff de A se transforma nota a nota en el de B.

El bajo y el pad no se tocan: el bajo cambia de golpe en el 1 de B (nunca hay dos) y el pad es lo que queda en común.
"""
import random

from .bateria import NOTAS as NOTAS_DRUM

ESTILOS = ("suave", "eco", "meta")
COMPAS, PASO = 96, 6
AGUDOS = ("hat", "shaker", "ride", "open", "clap off")


def validar(datos, total):
    res, fin = [], 0
    for x in sorted((d for d in (datos if isinstance(datos, list) else [])[:64] if isinstance(d, dict)),
                    key=lambda d: _entero(d.get("en"), 0)):
        en, largo = _entero(x.get("en"), 0), _entero(x.get("compases"), 8)
        largo = max(1, min(32, largo, en - fin))
        if en <= fin or en >= total or x.get("estilo") not in ESTILOS:
            continue
        res.append({"id": str(x.get("id") or f"rl{len(res)}")[:16], "en": en, "compases": largo,
                    "estilo": x["estilo"], "filtro": bool(x.get("filtro"))})
        fin = en
    return res


def _entero(v, defecto):
    try:
        return max(0, min(4096, int(v)))
    except (TypeError, ValueError):
        return defecto


def _destino(p):
    return (p["salida"], p["canal"] - 1)


def _agudos(pistas):
    """(destino, nota) de los sonidos de batería que cambian primero (hats, shakers, rides)."""
    res = set()
    for p in pistas:
        if p.get("tipo") == "kit":
            for f in p.get("filas") or []:
                nombre = f"{f.get('papel', '')} {f.get('nombre', '')}".lower()
                if any(a in nombre for a in AGUDOS):
                    res.add((_destino(p), f["nota"]))
        else:
            for i, papel in enumerate(p.get("papeles") or ("bombo", "caja", "hat", "capa")):
                if papel == "hat" and i + 1 < len(NOTAS_DRUM):
                    res.add((_destino(p), NOTAS_DRUM[i + 1]))
    return res


def _bombos(pistas):
    res = set()
    for p in pistas:
        if p.get("tipo") == "kit":
            res.update((_destino(p), f["nota"]) for f in p.get("filas") or [] if f.get("papel") == "bombo")
        else:
            papeles = p.get("papeles") or ("bombo", "caja", "hat", "capa")
            res.update((_destino(p), NOTAS_DRUM[i + 1]) for i, x in enumerate(papeles) if x == "bombo" and i + 1 < len(NOTAS_DRUM))
    return res


def aplicar(relevos, eventos, mensajes, pistas, hay_solo, ajustar):
    """`ajustar(nota, compás_de_origen, compás_donde_suena)` lleva una nota de B a la armonía de A."""
    vivas = [p for p in pistas.values() if p.get("salida") and not p.get("mute") and not (hay_solo and not p.get("solo"))]
    bateria = [p for p in vivas if p.get("tipo") in ("bateria", "kit")]
    voces = []                                   # destinos de las secuencias, en el orden de las pistas
    for p in vivas:
        if p.get("tipo") == "notas" and p["id"] not in ("bajo", "pads") and _destino(p) not in voces:
            voces.append(_destino(p))
    fijos = {_destino(p) for p in vivas if p["id"] in ("bajo", "pads")}
    voces = [v for v in voces if v not in fijos]
    agudos, bombos = _agudos(bateria), _bombos(bateria)
    drums = {_destino(p) for p in bateria}
    for r in relevos:
        X = r["en"] * COMPAS
        L = r["compases"] * COMPAS
        W = X - L

        def zona(dest, desde, hasta):
            return [(t, e) for t in sorted(eventos) if desde <= t < hasta for e in eventos[t] if (e[0], e[1]) == dest]

        def poner(dest, desde, hasta, nuevos):
            for t in list(eventos):
                if desde <= t < hasta:
                    eventos[t] = [e for e in eventos[t] if (e[0], e[1]) != dest]
            for t, e in nuevos:
                eventos.setdefault(t, []).append(e)

        def de_b(dest):        # el comienzo de B, traído a la ventana y a la armonía de A
            res = []
            for t, e in zona(dest, X, X + L):
                u = t - L
                nota = e[2] if dest in drums else ajustar(e[2], t // COMPAS, u // COMPAS)
                res.append((u, (e[0], e[1], nota, e[3], min(e[4], X - u))))
            return res

        material = {d: (zona(d, W, X), de_b(d)) for d in voces + sorted(drums)}
        if r["estilo"] == "eco":
            _eco(r, voces, material, eventos, zona, X, L)
            continue
        rng = random.Random(f"relevo:{r['id']}:{r['en']}")
        umbral = [rng.random() for _ in range(COMPAS // PASO)]
        entran = [d for d in voces if material[d][1]]
        entran.sort(key=lambda d: bool(material[d][0]))      # primero las voces nuevas, después las que se reemplazan
        momento = {d: 0.25 + 0.5 * k / max(1, len(entran) - 1) if len(entran) > 1 else 0.5 for k, d in enumerate(entran)}

        for d in voces:
            a, b = material[d]
            if not a and not b:
                continue
            nuevos = []
            if r["estilo"] == "meta":
                # Paso a paso (el mismo paso del compás cambia igual en todos): cada vez más son de B.
                for fuente, lista in (("a", a), ("b", b)):
                    for t, e in lista:
                        toma_b = (t - W) / L >= 0.05 + 0.9 * umbral[(t % COMPAS) // PASO]
                        if toma_b == (fuente == "b"):
                            nuevos.append((t, e))
                nuevos.sort(key=lambda x: x[0])
                nuevos = [(t, e[:4] + (max(1, min(e[4], (nuevos[i + 1][0] - t) if i + 1 < len(nuevos) and nuevos[i + 1][0] > t else e[4])),))
                          for i, (t, e) in enumerate(nuevos)]
            elif b:
                corte = W + int(L * momento[d] / COMPAS + 0.5) * COMPAS
                nuevos = [(t, e[:4] + (min(e[4], corte - t),)) for t, e in a if t < corte]
                for t, e in b:
                    if t >= corte:
                        k = 0.5 + 0.5 * (t - corte) / max(1, X - corte)      # B entra creciendo
                        nuevos.append((t, (e[0], e[1], e[2], max(1, int(e[3] * k)), e[4])))
            else:
                for t, e in a:                   # no sigue en B: se va apagando
                    p = (t - W) / L
                    if p < 0.85:
                        k = 1 - 0.7 * max(0, p - 0.5) / 0.35
                        nuevos.append((t, (e[0], e[1], e[2], max(1, int(e[3] * k)), e[4])))
            poner(d, W, X, nuevos)

        # La batería por capas: los agudos de B desde el primer cuarto, la caja y percusión desde el 60 %;
        # el bombo de A sigue hasta el 1 de B.
        for d in sorted(drums):
            a, b = material[d]
            if not b:
                continue
            c1, c2 = W + int(r["compases"] * 0.25 + 0.5) * COMPAS, W + int(r["compases"] * 0.6 + 0.5) * COMPAS

            def desde_b(e, t):
                if (d, e[2]) in bombos:
                    return False
                return t >= (c1 if (d, e[2]) in agudos else c2)

            poner(d, W, X, [(t, e) for t, e in a if not desde_b(e, t)] + [(t, e) for t, e in b if desde_b(e, t)])

        if r["filtro"]:
            # La voz que cambia de dueño en el mismo sinte: se cierra hacia el cambio y se abre ya siendo B.
            for d in entran:
                if not material[d][0]:
                    continue
                corte = W + int(L * momento[d] / COMPAS + 0.5) * COMPAS
                for t in range(W, X + 1, PASO):
                    x = (t - W) / max(1, corte - W) if t < corte else 1 - (t - corte) / max(1, X - corte)
                    mensajes.setdefault(t, []).append((d[0], "control_change", d[1], 74, int(127 - 77 * max(0, min(1, x)))))


def _eco(r, voces, material, eventos, zona, X, L):
    """El último compás del lead de A (la voz que más toca ahí) sigue sonando sobre B, apagándose."""
    ultimos = {d: [(t, e) for t, e in material[d][0] if t >= X - COMPAS] for d in voces}
    lead = max((d for d in voces if ultimos[d]), key=lambda d: len(ultimos[d]), default=None)
    if lead is None:
        return
    vueltas = max(2, min(4, r["compases"] // 2))
    de_b = zona(lead, X, X + vueltas * COMPAS)
    ocupado = {t // PASO for t, _e in de_b}       # si B usa el mismo sinte, el eco solo llena sus huecos
    nuevos = []
    for k in range(vueltas):
        for t, e in ultimos[lead]:
            u = t + (k + 1) * COMPAS
            if u // PASO in ocupado:
                continue
            siguiente = min((t_b for t_b, _e in de_b if t_b > u), default=u + e[4])
            nuevos.append((u, (e[0], e[1], e[2], max(1, int(e[3] * (1 - (k + 0.5) / (vueltas + 0.5)))), max(1, min(e[4], siguiente - u)))))
    for t, e in nuevos:
        eventos.setdefault(t, []).append(e)
