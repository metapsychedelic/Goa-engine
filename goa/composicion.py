"""Herramientas de composición del Estudio: variaciones de un motivo y armonizador.

Las notas van como en los clips: [pulso, nota MIDI, velocidad, duración] (96 pulsos por compás).
Todo es determinista: la misma entrada y la misma seed dan lo mismo.

- `variaciones`: lo que se hace con un motivo en la composición clásica (inversión, retrógrado,
  aumentación, rotación, cambio de modo) más un par de gestos propios del psytrance.
- `armonizar`: a partir de una melodía, genera una voz que la acompaña (octavas, terceras, quintas,
  contrapunto en movimiento contrario, bajo galopante, bajo a contratiempo, pedal).
"""

import random
from bisect import bisect_left

from .mutar import _limpiar

TPC = 96
PASO = 6

CONSONANCIAS = (3, 4, 7, 8, 9)       # terceras, quinta y sextas (en semitonos sobre la voz de abajo)


def _indice(esc, n):
    """Índice de la nota de la escala más cercana a n (en empate, la de abajo)."""
    i = bisect_left(esc, n)
    if i >= len(esc) or (i > 0 and n - esc[i - 1] <= esc[i] - n):
        i -= 1
    return max(0, i)


def _grados(esc, n, k):
    """n movida k grados de la escala; lo que está fuera de la escala se acomoda a la más cercana."""
    if not esc:
        return n + 2 * k
    i = _indice(esc, n)
    return esc[max(0, min(len(esc) - 1, i + k))]


def _ordenar(notas):
    """Una nota por pulso (la más aguda), por orden de aparición."""
    res, ult = [], None
    for x in sorted(notas, key=lambda x: (x[0], -x[1])):
        if x[0] != ult:
            res.append(list(x))
            ult = x[0]
    return res


def _igual(a, b):
    return sorted((x[0], x[1]) for x in a) == sorted((x[0], x[1]) for x in b)


# --- Variaciones de un motivo ---------------------------------------------------------------

def _invertir(notas, esc):
    base = _ordenar(notas)
    if not base:
        return []
    eje = _indice(esc, base[0][1])
    res = []
    for t, n, v, d in notas:
        i = _indice(esc, n)
        res.append([t, esc[max(0, min(len(esc) - 1, eje - (i - eje)))] if esc else n, v, d])
    return res


def _retrogrado(notas, largo):
    return [[max(0, largo - (t + d)), n, v, d] for t, n, v, d in notas]


def _rotar(notas, largo, pasos):
    return [[(t + pasos * PASO) % largo, n, v, d] for t, n, v, d in notas]


def _lento(notas, largo):
    return [[t * 2, n, v, d * 2] for t, n, v, d in notas if t * 2 < largo]


def _rapido(notas, largo):
    mitad = largo // 2
    res = []
    for t, n, v, d in notas:
        t2, d2 = t // 2, max(1, d // 2)
        res.append([t2, n, v, d2])
        res.append([t2 + mitad, n, v, d2])
    return res


def _octavas_alternas(notas):
    res = []
    for i, (t, n, v, d) in enumerate(_ordenar(notas)):
        res.append([t, n + 12 if i % 2 else n, v, d])
    return res


def _pregunta_respuesta(notas, largo, esc):
    mitad = largo // 2
    ini = [list(x) for x in notas if x[0] < mitad]
    resp = [[t, n, v, d] for t, n, v, d in _invertir([[t, n, v, d] for t, n, v, d in notas if t >= mitad] or ini, esc)]
    if not any(x[0] >= mitad for x in notas):       # el motivo ocupa solo la primera mitad: la respuesta es su inversión
        resp = [[t + mitad, n, v, d] for t, n, v, d in _invertir(ini, esc)]
    return ini + resp


def _otra_escala(notas, ton, destino):
    """Cada nota pasa al mismo grado de la escala `destino` (misma tónica); lo que no es de la escala queda."""
    a, b = list(ton.intervalos), list(destino.intervalos)
    if len(a) != len(b) or a == b:
        return None
    res = []
    for t, n, v, d in notas:
        pc = (n - ton.tonica) % 12
        if pc in a:
            n = n - pc + b[a.index(pc)]
        res.append([t, max(0, min(127, n)), v, d])
    return res


def _eco(notas, largo, pasos=3):
    res = [list(x) for x in notas]
    ocupado = {(x[0], x[1]) for x in notas}
    for t, n, v, d in notas:
        t2 = t + pasos * PASO
        if t2 < largo and (t2, n) not in ocupado:
            res.append([t2, n, max(1, int(v * 0.55)), d])
    return res


def variaciones(notas, largo, ton, destinos=()):
    """Lista de {nombre, notas}: las variaciones del motivo que de verdad cambian algo.
    `destinos`: escalas alternativas (objetos Tonalidad con su nombre) para «mismo motivo en otro modo»."""
    base = _limpiar([list(x) for x in notas], largo)
    if not base:
        return []
    esc = ton.notas
    cand = [("Inversión (espejo)", _invertir(base, esc)),
            ("Al revés (retrógrado)", _retrogrado(base, largo)),
            ("Al revés e invertido", _retrogrado(_invertir(base, esc), largo)),
            ("Pregunta y respuesta invertida", _pregunta_respuesta(base, largo, esc)),
            ("Mitad de velocidad", _lento(base, largo)),
            ("Doble velocidad (dos veces)", _rapido(base, largo)),
            ("Octavas alternas", _octavas_alternas(base)),
            ("Rotado 1 paso", _rotar(base, largo, 1)),
            ("Rotado 3 pasos (3/16)", _rotar(base, largo, 3)),
            ("Rotado 4 pasos", _rotar(base, largo, 4)),
            ("Eco en 3/16", _eco(base, largo, 3))]
    for nombre, destino in destinos:
        m = _otra_escala(base, ton, destino)
        if m:
            cand.append((f"En {nombre}", m))
    res = []
    for nombre, ns in cand:
        ns = _limpiar(ns, largo)
        if not ns or _igual(ns, base) or any(_igual(ns, r["notas"]) for r in res):
            continue
        res.append({"nombre": nombre, "notas": ns})
    return res


# --- Armonizador ------------------------------------------------------------------------------

def _paralela(base, esc, k, nombre, vel=0.85):
    return {"nombre": nombre, "notas": _limpiar([[t, _grados(esc, n, k), max(1, int(v * vel)), d] for t, n, v, d in base], 1 << 20)}


def _contrapunto(base, esc, rng):
    """Voz de abajo, en movimiento contrario cuando se puede, con intervalos consonantes y sin quintas/octavas paralelas."""
    mel = _ordenar(base)
    res, h_prev, m_prev, int_prev = [], None, None, None
    for t, m, v, d in mel:
        cands = [x for x in esc if m - 19 <= x <= m - 3 and (m - x) % 12 in CONSONANCIAS]
        if not cands:
            cands = [x for x in esc if m - 19 <= x <= m - 3] or [m - 12]
        dir_m = 0 if m_prev is None else (m > m_prev) - (m < m_prev)

        def costo(x):
            c = rng.random() * 1.2
            if h_prev is not None:
                dir_h = (x > h_prev) - (x < h_prev)
                if dir_m and dir_h == dir_m:
                    c += 3                         # mismo sentido que la melodía
                if dir_m and dir_h == 0:
                    c += 1
                if int_prev is not None and (m - x) % 12 == int_prev and int_prev in (0, 7) and dir_m and dir_h == dir_m:
                    c += 20                        # quintas u octavas paralelas
                c += abs(x - h_prev) * 0.25        # voz que se mueve poco
            c += abs((m - x) - 9) * 0.1            # cerca de una sexta
            return c
        h = min(cands, key=costo)
        res.append([t, h, max(1, int(v * 0.8)), d])
        h_prev, m_prev, int_prev = h, m, (m - h) % 12
    return res


def _raiz_por_compas(base, esc, ton):
    """Nota de la escala (en la octava grave 36–47) que más pesa en cada compás (duración × velocidad)."""
    pesos = {}
    for t, n, v, d in base:
        c = t // TPC
        pesos.setdefault(c, {})
        pc = n % 12
        pesos[c][pc] = pesos[c].get(pc, 0) + d * v
    raices = {}
    for c, p in pesos.items():
        pc = max(p, key=p.get)
        n = 36 + (pc - 36) % 12
        raices[c] = esc[_indice(esc, n)] if esc and abs(esc[_indice(esc, n)] - n) <= 1 else n
    return raices


def _bajo(base, esc, ton, largo, patron, rng):
    raices = _raiz_por_compas(base, esc, ton)
    res = []
    for c in range(largo // TPC):
        if c not in raices:
            continue
        r = raices[c]
        for paso in range(16):
            s = paso % 4
            t = c * TPC + paso * PASO
            if patron == "galope" and s != 0:
                res.append([t, r + (12 if s == 3 and (paso // 4) % 2 else 0), 118 if s == 2 else 92, 5])
            elif patron == "offbeat" and s == 2:
                res.append([t, r, 110, 8])
            elif patron == "pedal" and paso == 0:
                res.append([t, r, 105, TPC - 2])
    return res


def armonizar(notas, largo, ton, seed="1"):
    """Lista de {nombre, notas}: voces que acompañan la melodía (en el mismo tramo, pulsos desde 0)."""
    base = _limpiar([list(x) for x in notas], largo)
    if not base:
        return []
    esc = ton.notas
    rng = lambda s: random.Random(f"armonizar:{seed}:{s}")
    res = [
        {"nombre": "Octava abajo", "notas": _limpiar([[t, n - 12, max(1, int(v * 0.9)), d] for t, n, v, d in base], largo)},
        {"nombre": "Octava arriba", "notas": _limpiar([[t, n + 12, max(1, int(v * 0.8)), d] for t, n, v, d in base], largo)},
        {"nombre": "Terceras arriba", "notas": _limpiar(_paralela(base, esc, 2, "")["notas"], largo)},
        {"nombre": "Terceras abajo", "notas": _limpiar(_paralela(base, esc, -2, "")["notas"], largo)},
        {"nombre": "Quintas (poder)", "notas": _limpiar(_paralela(base, esc, 4, "")["notas"], largo)},
        {"nombre": "Contrapunto A", "notas": _limpiar(_contrapunto(base, esc, rng("a")), largo)},
        {"nombre": "Contrapunto B", "notas": _limpiar(_contrapunto(base, esc, rng("b")), largo)},
        {"nombre": "Bajo galopante", "notas": _limpiar(_bajo(base, esc, ton, largo, "galope", rng("g")), largo)},
        {"nombre": "Bajo a contratiempo", "notas": _limpiar(_bajo(base, esc, ton, largo, "offbeat", rng("o")), largo)},
        {"nombre": "Pedal de la raíz", "notas": _limpiar(_bajo(base, esc, ton, largo, "pedal", rng("p")), largo)},
    ]
    vistas, sal = [], []
    for r in res:
        if r["notas"] and not any(_igual(r["notas"], v) for v in vistas):
            vistas.append(r["notas"])
            sal.append(r)
    return sal
