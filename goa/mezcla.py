"""Mezcla: las herramientas de DJ del Estudio, en un solo módulo.

`arreglo.mezcla` = bloques {id, desde, hasta (en pasos, 16 por compás), tipo, seed, fuerza, ...}. Se ponen en la
regla, como las transiciones, y no tocan los clips: actúan al compilar sobre las notas ya armadas, antes de las
transiciones (así los rises, fills y breaks quedan encima). A es lo que suena en el bloque; B, lo que viene.

Entre escenas:   evolucion, suave, eco, meta (goa/relevo.py), llamada, teaser
Antes del cambio: roll, echo, sinbombo, medio, mutacion
Por dentro:       entrada (una voz entra a mitad de compás), hueco (calla el bajo y contesta la caja),
                  rafaga (la melodía remata en semicorcheas), crece (la secuencia suma notas por etapas)
Sutiles:          aparece (de suave a fuerte), platillo, anticipa (el pad adelanta el acorde que viene)
De máquina:       filtro (goa/filtro_grupal.py), scatter (MC-101)
"""
import random

from . import beats, filtro_grupal, relevo
from .relevo import COMPAS, PASO

TIPOS = ("evolucion", "suave", "eco", "meta", "llamada", "teaser", "roll", "echo", "sinbombo", "medio", "mutacion", "filtro", "scatter",
         "crece", "aparece", "anticipa", "entrada", "hueco", "rafaga", "platillo")
RELEVOS = ("suave", "eco", "meta")


def _n(v, defecto, lo, hi):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return defecto


def _viejos(datos, total):
    """Los relevos (0.233) y filtros (0.234-0.235) de antes, como bloques de Mezcla."""
    res = []
    for x in datos.get("relevos") or []:
        if isinstance(x, dict):
            en, largo = _n(x.get("en"), 0, 0, 4096), _n(x.get("compases"), 8, 1, 32)
            res.append({"id": x.get("id"), "desde": max(0, en - largo) * 16, "hasta": en * 16, "tipo": x.get("estilo"), "filtro": x.get("filtro")})
    for x in datos.get("filtros") or []:
        if isinstance(x, dict):
            a = _n(x.get("desde"), 0, 0, 65536)
            if "hasta" in x:
                b = x.get("hasta")
            else:
                a, b = a * 16, (a + _n(x.get("compases"), 8, 1, 256)) * 16
            res.append(dict(x, desde=a, hasta=b, tipo="filtro", paso=x.get("tipo")))
    return res


def validar(datos, total):
    """`datos` = el arreglo entero. Dos bloques de la misma herramienta no se enciman."""
    lista = [d for d in (datos.get("mezcla") if isinstance(datos.get("mezcla"), list) else [])[:256] if isinstance(d, dict)]
    lista += _viejos(datos, total)
    res, fin, ids = [], {}, set()
    for x in sorted(lista, key=lambda d: _n(d.get("desde"), 0, 0, 65536)):
        tipo = x.get("tipo")
        if tipo not in TIPOS:
            continue
        desde = max(fin.get(tipo, 0), _n(x.get("desde"), 0, 0, 65536))
        hasta = min(_n(x.get("hasta"), desde + 16, 1, 65536), total * 16)
        if hasta <= desde:
            continue
        bid = str(x.get("id") or f"mz{len(res)}")[:16]
        while bid in ids:
            bid = f"mz{len(res)}_{len(ids)}"[:16]
        ids.add(bid)
        res.append({"id": bid, "desde": desde, "hasta": hasta, "tipo": tipo,
                    "seed": _n(x.get("seed"), 0, 0, 65535), "fuerza": _n(x.get("fuerza"), 75, 25, 100),
                    "filtro": bool(x.get("filtro")),
                    "forma": x.get("forma") if x.get("forma") in filtro_grupal.FORMAS else "cierra",
                    "fondo": _n(x.get("fondo"), 75, 10, 100), "paso": "altos" if x.get("paso") == "altos" else "bajos",
                    "beat": x.get("beat", True) is not False, "bajo": x.get("bajo", True) is not False,
                    "pad": _n(x.get("pad"), 1, 1, 16),
                    # «Una pantalla» dice qué cambio de escena cruza (en pasos), o -1: ninguno. Sin decirlo, se busca solo.
                    **({"corte": _n(x["corte"], -1, -1, 65536)} if x.get("corte") is not None else {})})
        fin[tipo] = hasta
    return res


class _Tema:
    """Las notas compiladas y a quién pertenece cada salida."""

    def __init__(self, eventos, pistas, hay_solo):
        self.ev = eventos
        vivas = [p for p in pistas.values() if p.get("salida") and not p.get("mute") and not (hay_solo and not p.get("solo"))]
        self.baterias = [p for p in vivas if p.get("tipo") in ("bateria", "kit")]
        self.drums = list(dict.fromkeys(relevo._destino(p) for p in self.baterias))
        fijos = {relevo._destino(p) for p in vivas if p["id"] in ("bajo", "pads")}
        self.voces = [d for d in dict.fromkeys(relevo._destino(p) for p in vivas if p.get("tipo") == "notas") if d not in fijos]
        self.fijos = list(fijos)
        self.bombos = relevo._bombos(self.baterias)
        self.bajo = [relevo._destino(p) for p in vivas if p["id"] == "bajo"]
        self.pad = [relevo._destino(p) for p in vivas if p["id"] == "pads"]

    def zona(self, d, a, b):
        return [(t, e) for t in sorted(self.ev) if a <= t < b for e in self.ev[t] if (e[0], e[1]) == d]

    def quitar(self, d, a, b):
        for t in [t for t in self.ev if a <= t < b]:
            self.ev[t] = [e for e in self.ev[t] if (e[0], e[1]) != d]

    def cortar(self, d, a, b):
        """Calla `d` en [a, b): quita lo que empieza ahí y acorta lo que venía sonando."""
        for t in [t for t in self.ev if t < a]:
            self.ev[t] = [e[:4] + (a - t,) if (e[0], e[1]) == d and t + e[4] > a else e for e in self.ev[t]]
        self.quitar(d, a, b)

    def crash(self, t, largo, fuerza):
        for p in self.baterias:
            if p.get("tipo") != "kit":
                continue
            nota = next((f["nota"] for f in p.get("filas") or [] if "crash" in str(f.get("nombre", "")).lower()), None)
            if nota is not None:
                self.ev.setdefault(t, []).append((*relevo._destino(p), nota, fuerza, largo))
                return

    def poner(self, d, a, b, nuevos):
        self.quitar(d, a, b)
        for t, e in nuevos:
            self.ev.setdefault(t, []).append(e)


def _de_b(tema, d, X, largo, donde, ajustar):
    """El comienzo de B (`largo` pulsos desde X), llevado al pulso `donde` y a la armonía de ahí."""
    res = []
    for t, e in tema.zona(d, X, X + largo):
        u = donde + t - X
        nota = e[2] if d in tema.drums else ajustar(e[2], t // COMPAS, u // COMPAS)
        res.append((u, (e[0], e[1], nota, e[3], min(e[4], donde + largo - u))))
    return res


def _dado(*clave):
    return random.Random(":".join(str(c) for c in clave)).random()


def _evolucion(b, tema, A, X, ajustar):
    """El riff de A se va convirtiendo en el de B por etapas: cada una es una frase estable que se repite. Primero
    cambia el ritmo y después las notas; lo que cambió en una etapa sigue cambiado en la siguiente."""
    L, F = X - A, COMPAS           # F: la frase (un compás), que se repite dentro de cada etapa
    S = max(COMPAS, min(2 * COMPAS, L // 4 // COMPAS * COMPAS))
    n = max(1, L // S)
    for d in tema.voces:
        ref_a = {t - A: e for t, e in tema.zona(d, A, A + F)}
        ref_b = {t - A: e for t, e in _de_b(tema, d, X, F, A, ajustar)}
        if not ref_a and not ref_b:
            continue
        for k in range(n):
            p = (k + 1) / (n + 1)
            ritmo, notas = min(1.0, p * 1.7), max(0.0, p * 1.7 - 0.6)
            frase = []
            for t in sorted(set(ref_a) | set(ref_b)):
                de_b = _dado("ritmo", b["seed"], t) < ritmo
                base = (ref_b if de_b else ref_a).get(t)
                if base is None:
                    continue
                otra = ref_b if _dado("nota", b["seed"], t) < notas else ref_a
                nota = otra[min(otra, key=lambda u: abs(u - t))][2] if otra else base[2]
                frase.append((t, (base[0], base[1], nota, base[3], base[4])))
            ini = A + k * S
            fin = X if k == n - 1 else ini + S
            nuevos = []
            for o in range(ini, fin, F):
                nuevos += [(o + t, e[:4] + (max(1, min(e[4], fin - o - t)),)) for t, e in frase if o + t < fin]
            tema.poner(d, ini, fin, nuevos)


def _llamada(b, tema, A, X, ajustar):
    """A y B se contestan: cada 2 compases en la primera mitad, cada 1 en la segunda, y termina en B."""
    L = X - A
    tramos, t = [], A
    while t < X:
        paso = 2 * COMPAS if t + 2 * COMPAS <= A + L // 2 else COMPAS
        tramos.append((t, min(X, t + paso)))
        t += paso
    for d in tema.voces + tema.drums:
        if not tema.zona(d, X, X + 2 * COMPAS):
            continue                     # no suena en B: sigue como está
        for k, (a, z) in enumerate(tramos):
            if (len(tramos) - 1 - k) % 2 == 0:
                tema.poner(d, a, z, _de_b(tema, d, X, z - a, a, ajustar))


def _teaser(b, tema, A, Z, cortes, ajustar):
    """Un compás del lead de B asoma, más suave, al empezar el bloque (y otra vez a la mitad si es largo)."""
    X = next((c for c in cortes if c >= Z), None)
    if X is None:
        return
    lead = max(tema.voces, key=lambda d: len(tema.zona(d, X, X + COMPAS)), default=None)
    if lead is None or not tema.zona(lead, X, X + COMPAS):
        return
    donde = [A] + ([A + (Z - A) // 2 // COMPAS * COMPAS] if Z - A >= 8 * COMPAS else [])
    for u in donde:
        nuevos = [(t, e[:3] + (max(1, int(e[3] * 0.7)), e[4])) for t, e in _de_b(tema, lead, X, min(COMPAS, Z - u), u, ajustar)]
        tema.poner(lead, u, min(Z, u + COMPAS), nuevos)


def _roll(b, tema, A, Z):
    """Loop roll: el comienzo del bloque se repite en trozos cada vez más cortos."""
    L = Z - A
    largos = (48, 24, 12, 6) if L >= 2 * COMPAS else (24, 12, 12, 6)
    for d in tema.voces + tema.drums + tema.fijos:
        semilla = tema.zona(d, A, A + largos[0])
        if not semilla:
            continue
        nuevos = []
        for k, largo in enumerate(largos):
            a, z = A + L * k // 4, A + L * (k + 1) // 4
            for o in range(a, z, largo):
                nuevos += [(o + t - A, e[:4] + (max(1, min(e[4], largo - 1, z - o - t + A)),)) for t, e in semilla if t - A < largo and o + t - A < z]
        tema.poner(d, A, Z, nuevos)


def _echo(b, tema, A, Z):
    """Echo out: A se corta y el último tiempo de sus secuencias queda rebotando, apagándose, sobre lo que viene."""
    pulso = COMPAS // 4
    colas = {d: tema.zona(d, max(0, A - pulso), A) for d in tema.voces}
    for d in tema.voces + tema.drums + tema.fijos:
        tema.quitar(d, A, Z)
    fin = Z + COMPAS
    vueltas = max(1, (fin - A) // pulso)
    for d, cola in colas.items():
        ocupado = {t // PASO for t, _e in tema.zona(d, Z, fin)}
        for k in range(vueltas):
            for t, e in cola:
                u = t + (k + 1) * pulso
                if u >= fin or u // PASO in ocupado:
                    continue
                tema.ev.setdefault(u, []).append(e[:3] + (max(1, int(e[3] * 0.8 * (1 - k / vueltas))), min(e[4], pulso)))


def _sinbombo(b, tema, A, Z):
    for t in [t for t in tema.ev if A <= t < Z]:
        tema.ev[t] = [e for e in tema.ev[t] if ((e[0], e[1]), e[2]) not in tema.bombos]


def _medio(b, tema, A, Z):
    """Medio tiempo: la batería de la primera mitad del bloque, estirada al doble."""
    for d in tema.drums:
        nuevos = [(A + 2 * (t - A), e) for t, e in tema.zona(d, A, A + (Z - A) // 2)]
        tema.poner(d, A, Z, [(t, e) for t, e in nuevos if t < Z])


def _mutacion(b, tema, A, Z):
    """Las secuencias se transforman solas, cada vez más: saltos de octava, repeticiones rápidas, silencios y
    medios compases cambiados de orden. Solo octavas y orden: no salen de la escala."""
    for d in tema.voces:
        nuevos = []
        for c in range(A, Z, COMPAS):
            k = (c - A + COMPAS) / (Z - A) * b["fuerza"] / 100
            notas = tema.zona(d, c, min(Z, c + COMPAS))
            girar = _dado("giro", b["seed"], c) < 0.35 * k
            for t, e in notas:
                pos, nota = t - c, e[2]
                if girar and c + COMPAS <= Z:
                    pos = (pos + COMPAS // 2) % COMPAS
                azar = _dado("mut", b["seed"], c, t - c)
                if azar < 0.15 * k:
                    continue
                if azar < 0.45 * k:
                    nota += 12 if _dado("oct", b["seed"], c, t - c) < 0.65 else -12
                    nota = nota - 12 if nota > 108 else nota + 12 if nota < 24 else nota
                veces = 3 if azar > 1 - 0.1 * k else 2 if azar > 1 - 0.25 * k else 1
                largo = max(1, min(e[4], Z - c - pos) // veces)
                nuevos += [(c + pos + i * largo, (e[0], e[1], nota, max(1, e[3] - 12 * i), largo)) for i in range(veces)]
        tema.poner(d, A, Z, nuevos)


def _crece(b, tema, A, Z):
    """La secuencia parte con los apoyos y suma notas en 4 etapas; al final sube algunas de octava."""
    for d in tema.voces:
        nuevos = []
        for t, e in tema.zona(d, A, Z):
            pos = (t - A) % COMPAS
            etapa = min(3, (t - A) * 4 // (Z - A))
            orden = 0.0 if pos == 0 else 0.25 if pos % (COMPAS // 4) == 0 else _dado("crece", b["seed"], pos)
            if orden > (etapa + 1) / 4:
                continue
            nota = e[2]
            if etapa == 3 and pos % (COMPAS // 4) and nota <= 115 and _dado("sube", b["seed"], pos) < 0.2 * b["fuerza"] / 100:
                nota += 12
            nuevos.append((t, (e[0], e[1], nota, e[3], e[4])))
        tema.poner(d, A, Z, nuevos)


def _aparece(b, tema, A, Z):
    """Lo que suena en el bloque entra de muy suave a su fuerza (el bombo no se toca)."""
    for t in [t for t in tema.ev if A <= t < Z]:
        k = 0.25 + 0.75 * (t - A) / (Z - A)
        tema.ev[t] = [e if (e[0], e[1]) not in tema.voces + tema.drums or ((e[0], e[1]), e[2]) in tema.bombos
                      else e[:3] + (max(1, int(e[3] * k)),) + e[4:] for e in tema.ev[t]]


def _anticipa(b, tema, A, Z):
    """El pad toca antes el acorde que empieza donde termina el bloque."""
    for d in tema.pad:
        nuevos = [(A + t - Z, e[:4] + (Z - A,)) for t, e in tema.zona(d, Z, Z + PASO * 2)]
        if nuevos:
            tema.cortar(d, A, Z)
            for t, e in nuevos:
                if t < Z:
                    tema.ev.setdefault(t, []).append(e[:4] + (Z - t,))


def _entrada(b, tema, A, Z):
    """Una voz espera hasta el final del bloque (a mitad de compás) y entra con apoyo: el bajo respira
    dos pasos antes y suena un crash suave."""
    voces = [d for d in tema.voces if tema.zona(d, Z, Z + COMPAS)]
    if not voces:
        return
    voz = voces[int(_dado("entra", b["seed"]) * len(voces))]
    tema.cortar(voz, A, Z)
    for d in tema.bajo:
        tema.cortar(d, max(A, Z - 2 * PASO), Z)
    tema.crash(Z, PASO * 4, 88)


def _hueco(b, tema, A, Z):
    """El bajo calla y la caja contesta en el espacio que deja."""
    for d in tema.bajo:
        tema.cortar(d, A, Z)
    for p in tema.baterias:
        if p.get("tipo") == "kit":
            filas = [f for f in p.get("filas") or [] if f["papel"] in beats.PAPELES]
            papeles, notas = [f["papel"] for f in filas], [f["nota"] for f in filas]
        else:
            papeles, notas = list(p.get("papeles") or beats.PAPELES), None
        if "caja" not in papeles:
            continue
        pasos = max(4, min(16, (Z - A) // PASO))
        for t, n, v, dur in beats.fill("caja", pasos, f"hueco:{b['seed']}", papeles, notas=notas):
            u = Z - pasos * PASO + t
            if u >= A:
                tema.ev.setdefault(u, []).append((*relevo._destino(p), n, v, dur))
        return


def _rafaga(b, tema, A, Z):
    """La melodía remata repitiendo su última nota en semicorcheas que crecen."""
    lead = max(tema.voces, key=lambda d: len(tema.zona(d, max(0, A - COMPAS), Z)), default=None)
    notas = tema.zona(lead, max(0, A - COMPAS), Z) if lead else []
    if not notas:
        return
    previas = [x for x in notas if x[0] <= A]
    _t, e = previas[-1] if previas else notas[0]
    tema.cortar(lead, A, Z)
    n = max(1, (Z - A) // PASO)
    for k in range(n):
        tema.ev.setdefault(A + k * PASO, []).append((e[0], e[1], e[2], int(60 + 55 * (k + 1) / n), PASO - 1))


def _platillo(b, tema, A, Z):
    tema.crash(A, Z - A, 70)


def corte_dentro(A, Z, cortes, fin=None):
    """El cambio de escena que el bloque cruza (o donde parte), o None. Si termina justo en un cambio, o cubre la última
    escena hasta el final del tema (`fin`), va como siempre."""
    if Z in cortes:
        return None
    return next((c for c in cortes if c and A <= c < Z and not (Z == fin and c == A)), None)


def _cruza(b, tema, A, X, Z, cortes, ajustar):
    """Una transformación que cruza el cambio de escena (en X) o que parte en él. Antes de X suena A y va apareciendo B;
    después suena B y quedan restos de A, cada vez menos. El avance es uno solo, de A a Z: arrastrar los bordes decide
    cuánto pasa a cada lado. Bajo y pad no se tocan."""
    tipo, L = b["tipo"], Z - A
    ini_a = max([c for c in cortes if c < X] or [0])
    fin_b = min([c for c in cortes if c > X] or [X + max(COMPAS, Z - X)])
    vuelta = lambda disponible: next(n * COMPAS for n in (4, 2, 1) if n * COMPAS <= max(COMPAS, disponible))   # noqa: E731
    P, Q = vuelta(X - ini_a), vuelta(fin_b - X)
    umbral = [_dado("cruza", b["seed"], k) for k in range(COMPAS // PASO)]

    def materiales(d):
        """(A, B) de punta a punta del bloque: cada una sigue sonando, repetida, del otro lado del cambio."""
        frase_a, frase_b = tema.zona(d, X - P, X), tema.zona(d, X, X + Q)
        a, z = tema.zona(d, A, X), tema.zona(d, X, Z)

        def copia(t, e, u):
            nota = e[2] if d in tema.drums else ajustar(e[2], t // COMPAS, u // COMPAS)
            return (u, (e[0], e[1], nota, e[3], e[4]))
        for o in range(X, Z, P):
            a += [copia(t, e, o + t - (X - P)) for t, e in frase_a if o + t - (X - P) < Z]
        o = X - Q
        antes = []
        while o > A - Q:
            antes += [copia(t, e, o + t - X) for t, e in frase_b if A <= o + t - X < X]
            o -= Q
        return a, sorted(antes, key=lambda x: x[0]) + z

    def dejar(d, notas):
        notas.sort(key=lambda x: x[0])
        res = []
        for i, (t, e) in enumerate(notas):
            sig = next((u for u, _e in notas[i + 1:i + 9] if u > t), Z)
            largo = e[4] if d in tema.drums else min(e[4], sig - t)
            res.append((t, e[:4] + (max(1, min(largo, Z - t)),)))
        tema.poner(d, A, Z, res)

    todo = {d: materiales(d) for d in tema.voces + (tema.drums if tipo in ("suave", "llamada") else [])}
    voces = [d for d in tema.voces if any(todo[d])]
    if tipo == "llamada":
        tramos, t = [], A
        while t < Z:
            paso = 2 * COMPAS if t + 2 * COMPAS <= A + L // 2 else COMPAS
            tramos.append((t, min(Z, t + paso)))
            t += paso
        for d, (a, z) in todo.items():
            notas = []
            for k, (u, w) in enumerate(tramos):
                notas += [x for x in (z if (len(tramos) - 1 - k) % 2 == 0 or u >= A + L * 3 // 4 else a) if u <= x[0] < w]
            if a or z:
                dejar(d, notas)
        return
    if tipo == "suave":
        for k, d in enumerate(voces):                       # cambian una a una, repartidas en el bloque
            cuando = A + round(L * (0.2 + 0.6 * k / max(1, len(voces) - 1) if len(voces) > 1 else 0.35) / COMPAS) * COMPAS
            a, z = todo[d]
            dejar(d, [x for x in a if x[0] < cuando] + [x for x in z if x[0] >= cuando])
        agudos = relevo._agudos(tema.baterias)
        c1, c2 = (A + round(L * k / COMPAS) * COMPAS for k in (0.25, 0.65))
        for d in tema.drums:
            a, z = todo[d]
            cambia = lambda e: X if ((e[0], e[1]), e[2]) in tema.bombos else c1 if ((e[0], e[1]), e[2]) in agudos else c2   # noqa: E731
            if a and z:
                dejar(d, [x for x in a if x[0] < cambia(x[1])] + [x for x in z if x[0] >= cambia(x[1])])
        return
    S = max(COMPAS, min(2 * COMPAS, L // 4 // COMPAS * COMPAS))
    for d in voces:
        a, z = todo[d]
        if tipo == "meta":
            de_b = lambda t: (t - A) / L >= 0.05 + 0.9 * umbral[(t % COMPAS) // PASO]   # noqa: E731
            dejar(d, [x for x in a if not de_b(x[0])] + [x for x in z if de_b(x[0])])
            continue
        notas = []                                          # evolución: por etapas, primero el ritmo y después las notas
        n = max(1, L // S)
        for c in range(A, Z, COMPAS):
            p = (min(n - 1, (c - A) // S) + 1) / (n + 1)
            ritmo, alturas = min(1.0, p * 1.7), max(0.0, p * 1.7 - 0.6)
            ra = {t - c: e for t, e in a if c <= t < c + COMPAS}
            rb = {t - c: e for t, e in z if c <= t < c + COMPAS}
            for t in sorted(set(ra) | set(rb)):
                base = (rb if _dado("ritmo", b["seed"], t) < ritmo else ra).get(t)
                if base is None or c + t >= Z:
                    continue
                otra = rb if _dado("nota", b["seed"], t) < alturas else ra
                nota = otra[min(otra, key=lambda u: abs(u - t))][2] if otra else base[2]
                notas.append((c + t, (base[0], base[1], nota, base[3], base[4])))
        dejar(d, notas)


def aplicar(bloques, eventos, mensajes, pistas, hay_solo, ajustar, cortes, scatter, fin=None):
    """`cortes` = pulsos donde empieza cada parte; `scatter` = (salida, canal 0-15) de la MC-101."""
    tema = _Tema(eventos, pistas, hay_solo)
    orden = {t: i for i, t in enumerate(("teaser", "evolucion", "suave", "eco", "meta", "crece", "mutacion", "llamada", "medio", "sinbombo", "roll", "echo",
                                       "anticipa", "entrada", "hueco", "rafaga", "platillo", "aparece"))}
    for b in sorted(bloques, key=lambda b: (orden.get(b["tipo"], 99), b["desde"])):
        tipo, A, Z = b["tipo"], b["desde"] * PASO, b["hasta"] * PASO
        if tipo in RELEVOS + ("evolucion", "llamada"):      # van por compases enteros: B empieza en un uno
            A, Z = A // COMPAS * COMPAS, -(-Z // COMPAS) * COMPAS
            X = corte_dentro(A, Z, cortes, fin) if "corte" not in b else b["corte"] * PASO if b["corte"] >= 0 else None
            if X is not None:                                # cruza el cambio de escena, o parte en él
                if tipo == "eco":                            # el eco ya nace en el cambio: solo cuánto dura
                    relevo.aplicar([{"id": b["id"], "en": X // COMPAS, "compases": max(1, 2 * (Z - X) // COMPAS), "estilo": tipo, "filtro": False}],
                                   eventos, mensajes, pistas, hay_solo, ajustar)
                else:
                    _cruza(b, tema, A, X, Z, cortes, ajustar)
                continue
        if tipo in RELEVOS:
            relevo.aplicar([{"id": b["id"], "en": Z // COMPAS, "compases": (Z - A) // COMPAS, "estilo": tipo, "filtro": b["filtro"]}],
                           eventos, mensajes, pistas, hay_solo, ajustar)
        elif tipo == "evolucion":
            _evolucion(b, tema, A, Z, ajustar)
        elif tipo == "llamada":
            _llamada(b, tema, A, Z, ajustar)
        elif tipo == "teaser":
            _teaser(b, tema, A, Z, cortes, ajustar)
        elif tipo == "scatter":
            nota = 59 + b["pad"]                  # pads 1-16 = notas 60-75, suenan mientras se aprietan
            eventos.setdefault(A, []).append((scatter[0], scatter[1], nota, 100, Z - A))
        elif tipo != "filtro":
            {"roll": _roll, "echo": _echo, "sinbombo": _sinbombo, "medio": _medio, "mutacion": _mutacion,
             "crece": _crece, "aparece": _aparece, "anticipa": _anticipa, "entrada": _entrada, "hueco": _hueco,
             "rafaga": _rafaga, "platillo": _platillo}[tipo](b, tema, A, Z)
