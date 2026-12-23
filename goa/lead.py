"""Lead: la voz cantante del motor de secuencias (figura «melodía» del psytrance).

Una frase de 8 compases con forma, contorno con un punto alto, ritmo cantado (notas largas y cortas,
silencios), notas del acorde en los tiempos fuertes (los grados 0, 2 y 4 sobre la raíz que suena,
así sigue la armonía de Yantra sola), adornos que caben en un paso (mordente, trino, slide), y la
forma de Yantra: remate al final de la frase (corrida, intercalada, redoble, nota larga, caída),
tensión (apoyaturas, la mitad que queda colgando) y resolución del cierre (tónica, quinta o colgada).

La frase se toca dos veces: la primera vuelta queda abierta (pregunta) y la segunda resuelve, así
el patrón dura 16 compases (256 pasos). Tipos: Goa clásico, pregunta y respuesta, full-on,
hipnótico, oriental, secuencia que sube, lamento y ácido lento. Prototipo aprobado en
/home/claude/lead (renders «Leads 1» y «Leads 2»)."""
import copy
import random

TIPOS = ("goa_clasico", "pregunta_respuesta", "fullon", "hipnotico", "oriental", "secuencia_sube", "lamento", "acido_lento")
NOMBRES = {"goa_clasico": "Goa clásico", "pregunta_respuesta": "Pregunta y respuesta", "fullon": "Full-on", "hipnotico": "Hipnótico",
           "oriental": "Oriental", "secuencia_sube": "Secuencia que sube", "lamento": "Lamento", "acido_lento": "Ácido lento"}
REMATES = ("corrida", "intercalada", "redoble", "larga", "caida")
RESOLUCIONES = ("tonica", "quinta", "colgada")

RITMOS = {
    "largo": [[(0, 6), (6, 2), (8, 8)], [(0, 4), (4, 4), (8, 8)], [(0, 12), (12, 4)], [(0, 2), (2, 2), (4, 12)],
              [(0, 8), (8, 6), (14, 2)], [(0, 3), (3, 5), (8, 8)]],
    "cantado": [[(0, 3), (3, 3), (6, 2), (8, 6), (14, 2)], [(0, 2), (2, 4), (6, 2), (8, 4), (12, 4)],
                [(0, 4), (6, 2), (8, 3), (11, 5)], [(2, 2), (4, 4), (8, 2), (10, 6)], [(0, 3), (3, 3), (6, 4), (10, 6)]],
    "corchea": [[(0, 2), (2, 2), (4, 2), (6, 2), (8, 4), (12, 2), (14, 2)], [(0, 2), (3, 2), (6, 2), (8, 2), (10, 2), (12, 4)],
                [(0, 3), (3, 3), (6, 2), (8, 2), (10, 2), (12, 2), (14, 2)], [(2, 2), (4, 2), (6, 2), (8, 2), (11, 2), (14, 2)]],
    "semi": [[(0, 1), (2, 1), (3, 1), (5, 1), (6, 2), (8, 1), (10, 1), (11, 1), (13, 1), (14, 2)],
             [(0, 2), (3, 1), (4, 1), (6, 1), (7, 1), (8, 2), (11, 1), (12, 1), (14, 1), (15, 1)],
             [(0, 1), (1, 1), (3, 2), (6, 1), (7, 1), (8, 1), (9, 1), (11, 2), (14, 2)]],
}
ACORDE = {0, 2, 4}   # grados del acorde sobre la raíz que suena


class _F:
    def __init__(self, seed):
        self.r = random.Random(seed)

    def al_acorde(self, g):
        for d in (0, -1, 1, -2, 2, 3, -3):
            if (g + d) % 7 in ACORDE:
                return g + d
        return g

    def caminar(self, g, n, sube=0.0, lim=(-3, 10)):
        res, ultimo = [], 0
        for _ in range(n):
            if abs(ultimo) >= 3:
                paso = -1 if ultimo > 0 else 1
            else:
                paso = self.r.choices([-1, 1, -2, 2, 0, -3, 3, 4, -4], [26, 26, 12, 12, 7, 4, 4, 3, 2])[0]
                if self.r.random() < abs(sube):
                    paso = abs(paso) * (1 if sube > 0 else -1) or (1 if sube > 0 else -1)
            g = max(lim[0], min(lim[1], g + paso))
            ultimo = paso
            res.append(g)
        return res


def _frase(f, ritmos, grados, compas0=0, acentos=(0, 8), fuerza=100):
    """[inicio, largo, grado, fuerza, adornos] con los tiempos fuertes en una nota del acorde; ninguna pisa a la siguiente."""
    res, k = [], 0
    for c, ritmo in enumerate(ritmos):
        for (t, d) in ritmo:
            g = grados[min(k, len(grados) - 1)]
            if t in (0, 8):
                g = f.al_acorde(g)
            v = fuerza + (12 if t in acentos else 0) + f.r.randint(-6, 6)
            res.append([(compas0 + c) * 16 + t, d, g, max(40, min(127, v)), {}])
            k += 1
    res.sort(key=lambda n: n[0])
    for a, b in zip(res, res[1:]):
        a[1] = min(a[1], b[0] - a[0])
    return res


def _goa_clasico(f):
    rA = [f.r.choice(RITMOS["largo"]), f.r.choice(RITMOS["cantado"])]
    gA = f.caminar(2, 8, sube=0.2)
    A = _frase(f, rA, gA, 0)
    A2 = _frase(f, rA, gA[:-2] + f.caminar(gA[-3], 2, sube=-0.6), 2)
    rB = [f.r.choice(RITMOS["cantado"]), f.r.choice(RITMOS["largo"])]
    alto = max(gA) + f.r.choice([2, 3])
    B = _frase(f, rB, f.caminar(max(gA), 3, sube=0.7) + [alto] + f.caminar(alto, 5, sube=-0.4), 4)
    A3 = _frase(f, rA, gA[:3] + f.caminar(gA[2], 6, sube=-0.6), 6)
    return A + A2 + B + A3


def _pregunta_respuesta(f):
    r = [f.r.choice(RITMOS["corchea"]), f.r.choice(RITMOS["cantado"])]
    g = f.caminar(0, 9, sube=0.35)
    preg = _frase(f, r + r, g + f.caminar(g[-1], 9, sube=0.3), 0)
    resp = _frase(f, r + r, g[:5] + f.caminar(g[4], 13, sube=-0.45), 4)
    return preg + resp


def _fullon(f):
    r = f.r.choice(RITMOS["semi"])
    g = f.caminar(4, len(r), sube=0.0, lim=(0, 9))

    def motivo(c, sub=0, fin=None):
        gs = [x + sub for x in g]
        if fin:
            gs = gs[:len(gs) - 3] + f.caminar(gs[-4], 3, sube=-0.8 if fin == "baja" else 0.6)
        return _frase(f, [r], gs, c, acentos=(0, 3, 6, 10, 14), fuerza=96)
    out = motivo(0) + motivo(1) + motivo(2, sub=f.r.choice([2, -1, 3])) + motivo(3, fin="sube")
    out += motivo(4) + motivo(5) + motivo(6, sub=f.r.choice([2, 3])) + motivo(7, fin="baja")
    for n in out:
        n[1] = 1                                    # staccato
    return out


def _hipnotico(f):
    ciclo = f.r.choice([3, 5, 7])
    alturas = [4 + x for x in f.r.choice([[0, 1, 2], [0, 1, -1], [0, 2, 1], [0, -1, 1], [0, 1, 3]])]
    patron = [alturas[i % 3] if f.r.random() < 0.8 else None for i in range(ciclo)]
    patron[0] = alturas[0]
    paso = 1 if ciclo == 3 else 2
    out = []
    for p in range(0, 128, paso):
        x = patron[(p // paso) % ciclo]
        if x is None:
            continue
        if p >= 64 and x == alturas[1]:
            x = alturas[1] + f.r.choice([1, 2])
        out.append([p, paso, x, 88 + (12 if p % 16 == 0 else 0) + f.r.randint(-5, 5), {}])
    return out


def _oriental(f):
    out = []
    for c in range(0, 8, 2):
        alto = f.r.choice([5, 6, 7]) - (c // 4)
        r = [f.r.choice(RITMOS["largo"]), f.r.choice(RITMOS["cantado"])]
        out += _frase(f, r, [alto] + f.caminar(alto, 9, sube=-0.55), c)
    return out


def _secuencia_sube(f):
    r = f.r.choice(RITMOS["corchea"])
    g = f.caminar(0, len(r), sube=0.1, lim=(-2, 6))
    out = []
    for c in range(8):
        sub = (c % 4) + (1 if c >= 4 else 0)
        gs = [x + sub for x in g[:3]] + f.caminar(g[2] + sub, len(r) - 3, sube=-0.8) if c % 4 == 3 else [x + sub for x in g]
        out += _frase(f, [r], gs, c)
    return out


def _lamento(f):
    out, g = [], 7
    for c in range(8):
        ritmo = f.r.choice([[(0, 8), (8, 8)], [(0, 6), (6, 2), (8, 8)], [(0, 10), (10, 2), (12, 4)], [(0, 12), (12, 4)]])
        out += _frase(f, [ritmo], [g + (1 if f.r.random() < 0.4 else 0)] + [g - 1] * 3, c, fuerza=92)
        g = g - 1 if c % 2 else g
    return out


def _acido_lento(f):
    import math
    r = [f.r.choice(RITMOS["corchea"]) for _ in range(2)]
    g = f.caminar(0, 14, sube=0.0, lim=(-2, 8))
    ola = [x + round(2 * math.sin(i / 14 * math.pi)) for i, x in enumerate(g)]
    out = _frase(f, r + r, ola + ola, 0, acentos=(0, 6, 10), fuerza=94)
    g2 = ola[:7] + f.caminar(ola[6], 7, sube=-0.5)
    return out + _frase(f, r + r, g2 + g2, 4, acentos=(0, 6, 10), fuerza=94)


_GEN = {"goa_clasico": _goa_clasico, "pregunta_respuesta": _pregunta_respuesta, "fullon": _fullon, "hipnotico": _hipnotico,
        "oriental": _oriental, "secuencia_sube": _secuencia_sube, "lamento": _lamento, "acido_lento": _acido_lento}


# --- Forma: tensión, remate y resolución -------------------------------------------------------------

def _apoyaturas(f, notas, tension):
    out = []
    for n in notas:
        t, d, g, v, a = n
        if t % 8 == 0 and d >= 3 and f.r.random() < tension * 0.55:
            corta = 1 if d < 4 else 2
            out.append([t, corta, g + 1, min(127, v + 8), {"apoyatura": True}])
            out.append([t + corta, d - corta, g, v - 6, a])
        else:
            out.append(n)
    return out


def _cierre(f, notas, fin_t, como, largo=6):
    previas = [n for n in notas if n[0] < fin_t]
    if not previas:
        return notas
    n = max(previas, key=lambda x: x[0])
    octava = (n[2] // 7) * 7
    n[2] = octava + {"tonica": 0, "quinta": 4, "colgada": f.r.choice([1, 6, 4])}[como]
    if largo:
        n[1] = max(min(largo, fin_t - n[0]), n[1])
    n[3] = min(127, n[3] + 6)
    return notas


def _remate(f, notas, compas, tipo, fuerza):
    """Segunda mitad del compás: corrida que baja a la raíz, intercalada con la raíz, redoble, nota larga o caída (slide abajo)."""
    ini, fin = compas * 16 + 8, compas * 16 + 16
    previas = [n for n in notas if n[0] < ini]
    base = ((previas[-1][2] if previas else 0) // 7) * 7
    notas = [n for n in notas if not (ini <= n[0] < fin)]
    for n in notas:
        if n[0] < ini < n[0] + n[1]:
            n[1] = ini - n[0]
    v = 96 + int(16 * fuerza)
    if tipo == "corrida":
        tope = base + f.r.choice([4, 6, 7])
        notas += [[ini + k, 1, max(base, tope - k), v - 10 + k * 2, {}] for k in range(8)]
    elif tipo == "intercalada":
        g = base + f.r.choice([4, 5, 6])
        for k in range(8):
            notas.append([ini + k, 1, g if k % 2 == 0 else base, v - 8, {}])
            if k % 2:
                g = max(base + 1, g - 1)
    elif tipo == "redoble":
        g = base + f.r.choice([0, 4, 7])
        notas.append([ini, 4, g, v - 6, {}])
        notas += [[ini + 4 + k, 1, g, 70 + k * 10, {}] for k in range(4)]
    elif tipo == "larga":
        notas.append([ini, 8, base + f.r.choice([4, 7, 2]), v, {}])
    elif tipo == "caida":
        g = base + f.r.choice([4, 7])
        notas.append([ini, 6, g, v, {"slide": True}])
        notas.append([ini + 6, 2, g - f.r.choice([3, 4, 7]), v - 20, {}])
    return sorted(notas, key=lambda n: n[0])


def _con_forma(f, notas, tension, resolucion, remate_tipo, fuerza, acorde_tension=False):
    notas = _apoyaturas(f, notas, tension)
    notas = _cierre(f, notas, 64, "colgada" if f.r.random() < 0.3 + 0.7 * tension else "tonica", largo=5)
    con_remate = bool(remate_tipo) and fuerza >= 0.4
    if remate_tipo:
        tipo = f.r.choice(REMATES) if remate_tipo == "auto" else remate_tipo
        if f.r.random() < fuerza * 0.7:
            notas = _remate(f, notas, 3, tipo if tipo in ("corrida", "intercalada") else "corrida", fuerza * 0.6)
        if con_remate:
            notas = _remate(f, notas, 7, tipo, fuerza)
    if acorde_tension:
        notas = _cierre(f, notas, 112, "colgada", largo=4)
    return _cierre(f, notas, 128, resolucion, largo=None if con_remate else 6)


def _adornos(f, notas, cantidad):
    """Lo que cabe en un paso: slide entre notas pegadas, mordente (la de arriba justo antes) y trino en las largas."""
    ocupados = {n[0] for n in notas}
    extra = []
    for i, n in enumerate(notas):
        t, d, g, v, a = n
        sig = notas[i + 1] if i + 1 < len(notas) else None
        if sig and sig[0] == t + d and d <= 3 and f.r.random() < cantidad * 0.5:
            a["slide"] = True
        if d >= 3 and t - 1 >= 0 and (t - 1) not in ocupados and f.r.random() < cantidad * 0.3:
            extra.append([t - 1, 1, g + 1, max(40, v - 25), {"mordente": True}])
        if d >= 6 and sig is not None and f.r.random() < cantidad * 0.25:   # la nota del cierre no se trina: resuelve limpia
            n[1] = d // 2                           # la nota larga termina en un trino de semicorcheas
            extra += [[t + d // 2 + k, 1, g + (k % 2), max(40, v - 15), {}] for k in range(d - d // 2)]
    return sorted(notas + extra, key=lambda n: n[0])


def notas(seed, tipo="auto", tension=0.3, resolucion="tonica", remate="auto", fuerza=0.6, adornos=0.5, tonica=0.0):
    """Las notas de las dos vueltas (256 pasos): [paso, largo, grado, fuerza, adornos]."""
    f = _F(f"lead:{seed}")
    tipo = tipo if tipo in _GEN else f.r.choice(TIPOS)
    base = _GEN[tipo](f)
    if tipo == "hipnotico":                         # el hipnótico no remata: se repite y cambia de a poco
        remate, tension = "", tension * 0.3
    v1 = _con_forma(f, copy.deepcopy(base), tension, "colgada" if tension >= 0.3 else "quinta", remate, fuerza * 0.8,
                    acorde_tension=tension >= 0.6)
    v2 = _con_forma(f, copy.deepcopy(base), tension * 0.6, resolucion, remate, fuerza)
    todas = _adornos(f, v1, adornos) + [[t + 128, d, g, v, a] for t, d, g, v, a in _adornos(f, v2, adornos)]
    todas.sort(key=lambda n: n[0])
    for a, b in zip(todas, todas[1:]):
        if a[0] == b[0]:
            a[1] = 0                                # dos en el mismo paso: queda la última
        else:
            a[1] = min(a[1], b[0] - a[0])
    todas = [n for n in todas if n[1] > 0 and n[0] < 256]
    for a, b in zip(todas, todas[1:]):              # sin saltos de más de una octava: la nota se acerca (misma nota, otra octava)
        while b[2] - a[2] > 9:
            b[2] -= 7
        while a[2] - b[2] > 9:
            b[2] += 7
    if tonica > 0:
        # Largas y fuertes a la tónica (la octava más cercana). No se tocan las apoyaturas (la tensión es a
        # propósito) ni los cierres: el de cada vuelta (la resolución elegida) y el del compás 7 con mucha tensión.
        r = random.Random(f"lead-tonica:{seed}")
        cierres = {max((n[0] for n in todas if n[0] < fin), default=-1) for fin in (128, 256)}
        if tension >= 0.6 and tipo != "hipnotico":
            cierres.add(max((n[0] for n in todas if n[0] < 112), default=-1))
        for n in todas:
            if n[0] in cierres or n[4].get("apoyatura") or n[2] % 7 == 0:
                continue
            destino = 7 * round(n[2] / 7 + 0.01)
            if abs(destino - n[2]) <= 2 and (n[1] >= 4 or n[3] >= 108) and r.random() < tonica:   # cerca: no rompe el canto
                n[2] = destino
    return todas, tipo


def patron(seed, tipo="auto", tension=0.3, resolucion="tonica", remate="auto", fuerza=0.6, adornos=0.5, tonica=0.0):
    """El patrón para el motor: 256 pasos (16 compases) con grado y octava sobre la raíz que suena."""
    lista, _tipo = notas(seed, tipo, tension, resolucion, remate, fuerza, adornos, tonica)
    bajo = min((n[2] for n in lista), default=0)
    if bajo < 0:                                    # una frase que baja de la raíz sube entera una octava (no se hunde)
        sube = 7 * (-(bajo // 7))
        for n in lista:
            n[2] += sube
    pasos = [{"suena": False, "grado": 0, "acento": False, "slide": False, "octava": 0} for _ in range(256)]
    for t, d, g, v, a in lista:
        p = {"suena": True, "libre": True, "grado": g % 7, "octava": g // 7, "acento": v >= 108, "slide": bool(a.get("slide")),
             "vel_mult": round(max(0.45, min(1.25, v / 100)), 2)}
        if d > 1:
            p["sostener"] = d
        pasos[int(t)] = p
    return pasos
