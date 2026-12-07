"""La seed escribe el step sequencer / piano roll.

Con «La seed escribe el patrón» (`roll_seed`) prendido, una secuencia de estilo «roll» saca
sus notas de su seed en vez de tener solo lo que escribiste a mano. Lo que sale queda escrito
en la secuencia (`roll`, el mismo formato de los dos editores): se ve en la grilla y se puede
retocar a mano. Solo se vuelve a generar cuando la seed cambia (`roll_gen` guarda la seed que
escribió lo que hay): tus retoques no se pisan hasta que pides otra.

La figura de base la arma uno de los generadores de Yantra (Goa clásico, figuras de psytrance,
rolling, galope, arpegio, ácido, euclidiano, marbles), elegido por la seed, siempre en la
rejilla. Encima, lo propio del step sequencer / piano roll, también por seed: notas largas y
cortas, acentos, slides y gates, probabilidad y condiciones, nota al azar dentro de la escala,
ratchets y adornos, la curva del filtro, el largo del loop, la velocidad, el sentido y las
variantes que se alternan.

`roll_decide` dice qué aspectos decide la seed (ASPECTOS). Lo que no decide queda como estaba
en lo escrito (p. ej. sin «ritmo», la seed cambia las notas pero no dónde caen).

Molde (`roll_molde`, «Desde un clip»): un clip tuyo (escrito, grabado o importado) que la seed
respeta. Cada seed toca exactamente su ritmo, sus largos y su articulación, y solo escribe otras
alturas: el mismo dibujo (sube, baja, repite) con otros intervalos, en el rango del clip, o el
motivo entero corrido por la escala. Así el carácter lo pones tú con un ejemplo real y la seed
hace variaciones sin inventar ritmos. Sin molde, todo como siempre.
"""

import json
import random

ASPECTOS = {
    "ritmo": "Ritmo (dónde caen las notas)",
    "alturas": "Alturas",
    "largos": "Largos (notas largas y cortas)",
    "articulacion": "Acentos, slides y gate",
    "azar": "Probabilidad, condiciones y nota al azar",
    "adornos": "Ratchets y adornos",
    "filtro": "Curva del filtro",
    "variantes": "Variantes (muta cada N vueltas)",
    "largo": "Largo del loop",
    "velocidad": "Velocidad (½ · ×1 · ×2)",
    "sentido": "Sentido (adelante, atrás, péndulo…)",
}
DECIDE_FABRICA = "ritmo,alturas,largos,articulacion,azar,adornos,filtro,variantes"

# Estilos que puede usar de base: solo Psy/Goa (el clásico y las figuras psy pesan doble).
BASES = ("psytrance", "psytrance", "clasico", "clasico", "rolling", "galope", "arpegio3", "acido",
         "euclidiano", "marbles")
LARGOS = (16, 16, 16, 32, 12, 24, 14, 8)
SENTIDOS = ("adelante", "adelante", "adelante", "pendulo", "atras", "caminata")
CONDICIONES = ("1:2", "2:2", "4:4", "No primera", "Sin fill")
ORNAMENTOS = ("Mordente", "Gracia", "Desliz abajo", "Trino")


def decide_de(texto):
    """El conjunto de aspectos que decide la seed (los desconocidos se ignoran)."""
    return {a for a in str(texto or "").split(",") if a.strip() in ASPECTOS}


def _leer(roll):
    try:
        d = json.loads(roll) if roll else {}
    except (TypeError, ValueError):
        d = {}
    return d if isinstance(d, dict) else {}


def _base(sec, seed, r):
    """La figura de base: [(paso, grado, largo, acento, slide, gate, fuerza)] y su largo."""
    from . import anclas
    from .generos import POSICION_NECESARIA
    from .secuencia import Secuencia
    estilo = r.choice(BASES)
    d = dict(sec, estilo=estilo, seed=f"{seed}:base", largo=16, molde="", corrimiento=0)
    if estilo == "clasico":
        d["figura"] = r.choice(anclas.g.FIGURAS)
    elif estilo == "psytrance":
        d["figura"] = r.choice(anclas.FIGURAS_PSY_SEED)
    d.update(anclas._sec_del_estilo(r, d))
    posicion = POSICION_NECESARIA.get(estilo) or r.choice(("offbeat", "offbeat", "todos", "desplazado"))
    from . import generador
    try:
        patron = Secuencia(d).patron
    except Exception:   # un ajuste raro de la base: un rolling, que nunca falla
        estilo, posicion = "rolling", "offbeat"
        patron = generador.generar(f"{seed}:base", "rolling", 16)
    largo = max(1, min(64, len(patron)))
    notas = []
    for i, p in enumerate(patron[:largo]):
        if not p.get("suena") or not generador.pasa_posicion(posicion, i):
            continue
        g = int(p.get("grado", 0)) + 7 * int(p.get("octava", 0))
        notas.append({"p": i, "g": max(-7, min(14, g)), "l": max(1, int(round(p.get("sostener", 1) or 1))),
                      "A": bool(p.get("acento")), "S": bool(p.get("slide")),
                      "gt": p.get("gate_mult"), "v": p.get("vel_mult")})
    return notas, largo, estilo


def _ajustar_largo(notas, largo, nuevo):
    """Lleva la figura a otro largo: corta lo que sobra o repite el comienzo."""
    if nuevo == largo or not notas:
        return [n for n in notas if n["p"] < nuevo]
    res = [dict(n) for n in notas if n["p"] < nuevo]
    k = largo
    while k < nuevo:
        res += [dict(n, p=n["p"] + k) for n in notas if n["p"] + k < nuevo]
        k += largo
    return res


def _largos(notas, largo, r):
    """Mezcla de notas largas y cortas: algunas se sostienen sobre los silencios que siguen."""
    ocupados = sorted(n["p"] for n in notas)
    prob = r.choice((0.15, 0.3, 0.45))
    for n in notas:
        sig = next((p for p in ocupados if p > n["p"]), ocupados[0] + largo if ocupados else largo)
        hueco = sig - n["p"]
        if hueco > 1 and r.random() < prob:
            n["l"] = max(n["l"], min(hueco, r.choice((2, 3, 4, hueco))))
        elif hueco >= 1:
            n["l"] = min(n["l"], hueco)
    return notas


def molde_de_clip(clip, voz="alta", desde=0, compases=4):
    """Un clip de la biblioteca de MIDIs como molde (el roll en grados sobre la nota larga):
    hasta 4 compases desde `desde`. Las notas guardan su paso, su largo y su fuerza; las más
    fuertes del clip van con acento."""
    notas = clip["voces"].get(voz) or clip["voces"]["alta"]
    total = clip["compases"]
    compases = max(1, min(4, compases, total))
    desde = max(0, min(desde, total - compases))
    largo, inicio = compases * 16, desde * 16
    fuerzas = [n[5] for n in notas]
    acento = max(fuerzas) - 4 if fuerzas and max(fuerzas) - min(fuerzas) >= 8 else 999
    res, usados = [], set()
    for paso, dura, grado, octava, _st, vel in sorted(notas, key=lambda n: (n[0], -n[2] - 7 * n[3])):
        k = paso - inicio
        if not 0 <= k < largo or k in usados:   # una nota por paso (la más aguda)
            continue
        usados.add(k)
        q = {"p": k, "g": max(-7, min(14, grado + 7 * octava)), "l": max(1, min(largo - k, dura))}
        if vel >= acento:
            q["art"] = "A"
        if vel != 100:
            q["v"] = max(1, min(127, vel))
        res.append(q)
    return {"largo": largo, "notas": res, "rot": 0, "vel": "x1"}


def desde_molde(molde, seed):
    """Alturas nuevas sobre el ritmo del molde (dict del roll). Devuelve el roll nuevo (dict).
    Las notas guardan todo lo del molde (paso, largo, acentos, slides, gate, probabilidad…) y
    cambian su grado: o el mismo contorno con otros saltos (1 o 2 grados, la repetición se
    respeta), o el motivo corrido por la escala. Siempre dentro del rango del molde ± 2 grados."""
    r = random.Random(f"rollmolde:{seed}")
    notas = sorted((dict(n) for n in molde.get("notas") or [] if isinstance(n, dict)), key=lambda n: n.get("p", 0))
    if not notas:
        return dict(molde)
    gs = [int(n.get("g", 0)) for n in notas]
    lo, hi = max(-7, min(gs) - 2), min(14, max(gs) + 2)
    if r.random() < 0.35 and hi > lo:
        corre = r.choice((-2, -1, 1, 2, 3))   # el motivo entero, corrido por la escala
        nuevos = [max(lo, min(hi, g + corre)) for g in gs]
    else:
        g = max(lo, min(hi, gs[0] + r.choice((-2, -1, 0, 1, 2))))
        nuevos = [g]
        for a, b in zip(gs, gs[1:]):
            sentido = (b > a) - (b < a)
            if sentido == 0:
                paso = 0 if r.random() < 0.8 else r.choice((-1, 1))
            else:
                paso = sentido * r.choice((1, 1, 2, abs(b - a))) if abs(b - a) <= 7 else sentido * abs(b - a)
            g = g + paso
            if g > hi or g < lo:   # se sale del rango: vuelve hacia adentro (mismo dibujo, otra octava)
                g = g - 7 if g > hi else g + 7
                g = max(lo, min(hi, g))
            nuevos.append(g)
    res = []
    for n, g in zip(notas, nuevos):
        q = dict(n, g=int(g))
        if isinstance(q.get("al"), list):   # nota al azar: se corre con la nota
            q["al"] = [int(x) + int(g) - int(n.get("g", 0)) for x in q["al"]]
        res.append(q)
    out = {k: v for k, v in molde.items() if k not in ("notas", "variantes")}
    out["notas"] = res
    return out


def generar(sec, seed, decide=None, actual=None):
    """El patrón de una secuencia roll para esa seed: (roll como dict, recorrido).
    `sec`: la secuencia (normalizada). `actual`: lo escrito hasta ahora (dict del roll).
    Con molde, la seed solo escribe alturas sobre el ritmo del molde (`desde_molde`)."""
    molde = _leer(sec.get("roll_molde", ""))
    if molde.get("notas"):
        return desde_molde(molde, seed), sec.get("recorrido") or "adelante"
    decide = decide_de(sec.get("roll_decide", DECIDE_FABRICA)) if decide is None else set(decide)
    actual = actual if actual is not None else _leer(sec.get("roll", ""))
    r = random.Random(f"rollseed:{seed}")
    notas, largo, _estilo = _base(sec, seed, r)
    # Largo del loop: el de la base, otro (polimetría) o el que ya tenías.
    previo = max(1, min(64, int(actual.get("largo", 16) or 16)))
    nuevo = r.choice(LARGOS) if "largo" in decide else (previo if actual.get("notas") else largo)
    notas = _ajustar_largo(notas, largo, nuevo)
    largo = nuevo
    viejas = sorted((n for n in actual.get("notas") or [] if isinstance(n, dict)), key=lambda n: n.get("p", 0))
    if viejas and "ritmo" not in decide:
        # Sin ritmo: donde caían tus notas, con las alturas de la seed (en orden).
        alturas = [n["g"] for n in notas] or [0]
        notas = [{"p": int(v.get("p", 0)), "g": alturas[k % len(alturas)], "l": int(v.get("l", 1) or 1),
                  "A": v.get("art") == "A", "S": v.get("art") == "S", "gt": None, "v": None}
                 for k, v in enumerate(viejas) if 0 <= int(v.get("p", 0)) < largo]
    if viejas and "alturas" not in decide:
        for k, n in enumerate(notas):
            n["g"] = int(viejas[k % len(viejas)].get("g", 0))
    if "largos" in decide:
        notas = _largos(notas, largo, r)
    por_paso = {int(v.get("p", -1)): v for v in viejas}
    res = []
    acentos = r.choice((0.0, 0.15, 0.3))
    slides = r.choice((0.0, 0.08, 0.15, 0.25))
    corta = r.choice((0.0, 0.2, 0.4))
    prob_n = r.choice((0, 1, 2, 3))
    cond_n = r.choice((0, 0, 1, 2))
    al_n = r.choice((0, 0, 1, 1, 2))
    rat_n = r.choice((0, 0, 1, 2))
    orn_n = r.choice((0, 0, 1))
    debiles = [k for k, n in enumerate(notas) if n["p"] % 4]
    elegir = lambda n: set(r.sample(debiles, min(n, len(debiles))))  # noqa: E731
    con_prob, con_cond, con_al, con_rat = elegir(prob_n), elegir(cond_n), elegir(al_n), elegir(rat_n)
    largas = [k for k, n in enumerate(notas) if n["l"] >= 2]
    con_orn = set(r.sample(largas, min(orn_n, len(largas))))
    for k, n in enumerate(notas):
        q = {"p": n["p"], "g": n["g"], "l": max(1, min(largo - n["p"], n["l"]))}
        vieja = por_paso.get(n["p"])
        if "articulacion" in decide:
            if n["S"] or r.random() < slides:
                q["art"] = "S"
            elif n["A"] or (n["p"] % 4 == 0 and r.random() < acentos * 2) or r.random() < acentos * 0.5:
                q["art"] = "A"
            elif q["l"] == 1 and r.random() < corta:
                q["art"] = "C"
            if n.get("gt") not in (None, 1, 1.0) and "art" not in q:
                q["gt"] = round(max(0.05, min(1.0, 0.8 * n["gt"])), 2)
            if n.get("v") not in (None, 1, 1.0):
                q["v"] = max(1, min(127, round(100 * n["v"])))
        elif vieja:
            for c in ("art", "gt", "v"):
                if c in vieja:
                    q[c] = vieja[c]
        if "azar" in decide:
            if k in con_prob:
                q["pr"] = r.choice((50, 60, 70, 80))
            if k in con_cond:
                q["cd"] = r.choice(CONDICIONES)
            if k in con_al:
                g = q["g"]
                q["al"], q["dw"] = ([g - 1, g, g + 1], "vez") if r.random() < 0.6 else ([g, g + 7], "vuelta")
        elif vieja:
            for c in ("pr", "cd", "al", "dw"):
                if c in vieja:
                    q[c] = vieja[c]
        if "adornos" in decide:
            if k in con_rat and q.get("art") != "S":
                q["ra"] = r.choice((2, 2, 3))
            if k in con_orn and q.get("art") != "S":
                q["orn"] = r.choice(ORNAMENTOS)
        elif vieja:
            for c in ("ra", "orn"):
                if c in vieja:
                    q[c] = vieja[c]
        res.append(q)
    out = {"largo": largo, "notas": res, "rot": 0,
           "vel": r.choice(("x1", "x1", "x1", "½")) if "velocidad" in decide else (actual.get("vel") or "x1")}
    if "filtro" in decide:
        curva = _curva(largo, r)
        if curva:
            out["lane"] = curva
    elif isinstance(actual.get("lane"), list):
        out["lane"] = actual["lane"][:largo]
    if "variantes" in decide:
        if r.random() < 0.6 and res:
            out["variantes"] = [_mutar(res, random.Random(f"rollseed:{seed}:var{v}")) for v in range(3)]
            out["cada"] = r.choice((2, 4, 4, 8))
    elif actual.get("variantes"):
        out["variantes"], out["cada"] = actual["variantes"], actual.get("cada", 4)
    recorrido = r.choice(SENTIDOS) if "sentido" in decide else (sec.get("recorrido") or "adelante")
    return out, recorrido


def _curva(largo, r):
    """Un gesto de filtro que acompaña el loop (0-1 por paso): sube, baja, triángulo o escalones."""
    forma = r.choice(("sube", "triangulo", "escalones", "baja", "nada"))
    if forma == "nada":
        return None
    lo, hi = r.choice((0.2, 0.3, 0.4)), r.choice((0.7, 0.85, 1.0))
    res = []
    for i in range(largo):
        t = i / max(1, largo - 1)
        if forma == "sube":
            v = lo + (hi - lo) * t
        elif forma == "baja":
            v = hi - (hi - lo) * t
        elif forma == "triangulo":
            v = lo + (hi - lo) * (1 - abs(2 * t - 1))
        else:
            v = lo + (hi - lo) * ((i // 4) % 3) / 2
        res.append(round(v, 3))
    return res


def _mutar(notas, r):
    """Una variante: una o dos notas que se mueven uno o dos grados (misma forma)."""
    res = [dict(n) for n in notas]
    for _ in range(min(len(res), r.choice((1, 2)))):
        n = res[r.randrange(len(res))]
        n["g"] = max(-7, min(14, n["g"] + r.choice((-2, -1, 1, 2))))
        n.pop("al", None)
    return res


def al_dia(sec):
    """Si la seed escribe el patrón y cambió desde la última vez, lo vuelve a escribir (en `sec`).
    Devuelve True si escribió. El estado del piano roll pierde su figura (no sus favoritas): así
    el editor abre lo nuevo."""
    if sec.get("estilo") != "roll" or not sec.get("roll_seed") or sec.get("roll_gen") == sec.get("seed"):
        return False
    roll, recorrido = generar(sec, sec.get("seed", ""))
    sec["roll"] = json.dumps(roll, separators=(",", ":"))
    sec["recorrido"] = recorrido
    sec["roll_gen"] = sec.get("seed", "")
    estado = _leer(sec.get("roll_estado", ""))
    if estado:
        estado.pop("cur", None)
        sec["roll_estado"] = json.dumps(estado, separators=(",", ":")) if estado else ""
    return True
