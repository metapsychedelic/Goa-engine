"""Goa to Psytrance: secuencias que parten de una línea (molde) y la varían según su tipo.

Un molde es una línea entera: ritmo, largos, fuerza, acordes y, si la trae, su curva de filtro. No
hay una regla común: cada tipo cambia lo suyo y conserva lo que lo hace funcionar.

- hipnotico: una o dos notas; cambia dónde caen los acentos (y el filtro hace el viaje).
- grupos3:   figura de 3 pasos sobre el bombo; cambia el recorrido de la nota que encabeza.
- pedal:     la raíz insiste; cambia el arco de la melodía que va entre medio.
- octavas:   ácido de octavas; cambia el orden de los saltos y la salida.
- oriental:  frase larga de color; cambia la respuesta y los finales.
- dosvoces:  dos notas a la vez; la de arriba cambia y siempre calza con la de abajo.

Los moldes salen de `moldes` en biblioteca.json (no va al repositorio: son líneas de tus packs, los
pone herramientas/actualizar_biblioteca.py). Sin ellos suenan los de respaldo de este archivo. El
patrón dura 8 compases y sale con el mismo formato que el PsyGoaEngine (goa/psygoa): el motor respeta
acordes, largos y fuerza, y la armonía lo mueve como a las demás secuencias.
"""

import functools
import random

from . import biblioteca
from .psygoa import _grado, _silencio

TIPOS = ("hipnotico", "grupos3", "pedal", "octavas", "oriental", "dosvoces")
NOMBRES = {"hipnotico": "Hipnótico", "grupos3": "Grupos de 3", "pedal": "Pedal con melodía", "octavas": "Ácido de octavas",
           "oriental": "Melodía oriental", "dosvoces": "Dos voces"}
AL_AZAR = TIPOS[:5]    # «dos voces» es más áspero: solo si se elige
CAMBIOS = ("nada", "final", "medio", "todo")   # cuánto se aleja del molde
FILTROS = ("molde", "rampa", "no")
GUIAS = ("yantra", "original")
COMPASES = 8
TICKS_PASO, TICKS_COMPAS = 6, 96
RAIZ = 54              # F#3: donde se escribe la línea; el motor la lleva a la raíz de la armonía
LIGADO = 2             # ticks que una nota ligada pisa a la siguiente
ROCES = {1, 2, 6, 10, 11}


def opciones(cfg):
    def de(clave, lista, defecto):
        v = cfg.get(clave, defecto)
        return v if v in lista else defecto

    def num(clave, defecto, lo, hi):
        try:
            return max(lo, min(hi, int(cfg.get(clave, defecto))))
        except (TypeError, ValueError):
            return defecto
    return {"tipo": de("goapsy_tipo", ("",) + TIPOS, ""), "molde": str(cfg.get("goapsy_molde", "") or ""),
            "cambio": de("goapsy_cambio", CAMBIOS, "todo"), "filtro": de("goapsy_filtro", FILTROS, "molde"),
            "filtro_min": num("goapsy_filtro_min", 35, 0, 127), "filtro_max": num("goapsy_filtro_max", 100, 0, 127),
            "techo": num("goapsy_techo", 24, 7, 48), "guia": de("goapsy_guia", GUIAS, "yantra")}


# --- Moldes ------------------------------------------------------------------------------------

def _escrito(texto, corto=4, largo=9):
    """Un molde escrito a mano: un número (semitonos desde la tónica) por semicorchea, «.» silencio y
    «-» sostiene la anterior."""
    notas = []
    for k, x in enumerate(texto.split()):
        if x == "-":
            notas[-1][2] = largo if notas[-1][2] == corto else notas[-1][2] + TICKS_PASO
        elif x != ".":
            for v in x.split("+"):
                notas.append([k * TICKS_PASO, int(v), corto, 112 if k % 4 == 0 else 100])
    return notas


RESPALDO = [
    {"id": "r-hip", "n": "Pulso", "tipo": "hipnotico", "escala": "frigio", "compases": 1,
     "notas": _escrito("0 0 0 1 - 0 0 0 0 0 1 - 0 0 10 0")},
    {"id": "r-gr3", "n": "Rueda", "tipo": "grupos3", "escala": "frigio", "compases": 2,
     "notas": _escrito("12 0 0 12 0 0 12 0 13 0 0 13 0 0 12 0 10 0 0 10 0 0 10 0 8 0 0 8 0 0 7 0")},
    {"id": "r-ped", "n": "Escalera", "tipo": "pedal", "escala": "frigio", "compases": 2,
     "notas": _escrito("0 0 3 0 0 5 0 7 0 0 8 0 0 7 0 0 0 0 7 0 0 10 0 8 0 0 7 0 0 5 0 0")},
    {"id": "r-oct", "n": "Rebote", "tipo": "octavas", "escala": "frigio", "compases": 1,
     "notas": _escrito("0 12 0 -12 . 0 12 0 10 0 . 12 -12 0 -2 10")},
    {"id": "r-ori", "n": "Bazar", "tipo": "oriental", "escala": "frigio_dominante", "compases": 2,
     "notas": _escrito("0 . 4 5 - 4 1 0 . 7 8 - 7 5 4 1 0 . 4 5 - 7 8 10 - 8 7 5 4 - 1 0")},
    {"id": "r-dos", "n": "Trenza", "tipo": "dosvoces", "escala": "frigio", "compases": 1,
     "notas": _escrito("0+7 12 0 0+15 . 0+12 0 0+8 12 0+7 0 . 0+12 0 0+15 12")},
]


def moldes(tipo=""):
    todos = biblioteca.cargar().get("moldes") or RESPALDO
    faltan = set(TIPOS) - {m["tipo"] for m in todos}
    todos = todos + [m for m in RESPALDO if m["tipo"] in faltan]
    return [m for m in todos if not tipo or m["tipo"] == tipo]


def lista():
    """Para la app: tipos y moldes, sin las notas."""
    return {"tipos": [[t, NOMBRES[t]] for t in TIPOS], "propios": bool(biblioteca.cargar().get("moldes")),
            "moldes": [{"id": m["id"], "n": m["n"], "tipo": m["tipo"], "filtro": bool(m.get("filtro"))} for m in moldes()]}


def elegir(seed, op):
    """El molde de esta seed: el fijado o uno del tipo (el tipo también lo elige la seed si no se fija)."""
    if op["molde"]:
        m = next((m for m in moldes() if m["id"] == op["molde"]), None)
        if m is not None:
            return m
    rng = random.Random(f"goapsy:{seed}:molde")
    return rng.choice(moldes(op["tipo"] or rng.choice(AL_AZAR)))


# --- Variaciones por tipo. Una nota: (tick, semitonos desde la tónica, largo en ticks, fuerza) ----

def _llenar(m):
    """El molde repetido hasta 8 compases."""
    vuelta = m["compases"] * TICKS_COMPAS
    return sorted((t + v, o, d, f) for v in range(0, COMPASES * TICKS_COMPAS, vuelta) for t, o, d, f in m["notas"]
                  if t + v < COMPASES * TICKS_COMPAS)


def _pool(notas):
    """Las alturas de la propia línea, en todas sus octavas y sin salir de su rango."""
    clases = {o % 12 for _, o, _, _ in notas}
    lo, hi = min(n[1] for n in notas), max(n[1] for n in notas)
    return [x for x in range(lo, hi + 1) if x % 12 in clases]


def _mover(o, pool, k):
    """`k` grados más arriba o abajo dentro de la línea; en el borde rebota (no se queda pegada al techo)."""
    i, tope = pool.index(o) + k, len(pool) - 1
    if i < 0:
        i = -i
    if i > tope:
        i = 2 * tope - i
    return pool[max(0, min(tope, i))]


def _comun(notas):
    cuenta = {}
    for _, o, _, _ in notas:
        cuenta[o] = cuenta.get(o, 0) + 1
    return max(sorted(cuenta), key=cuenta.get)


def _compas(notas, b):
    return [(t - b * TICKS_COMPAS, o, d, f) for t, o, d, f in notas if t // TICKS_COMPAS == b]


def _hipnotico(notas, rng):
    """Baraja las «fichas» del compás (altura, largo y silencio que sigue): mismas notas y mismo aire,
    con los acentos en otro lugar. Los compases 4 y 8 barajan además su segunda mitad."""
    base = _comun(notas)

    def fichas(compas):
        fin = [n[0] for n in compas[1:]] + [TICKS_COMPAS]
        return [(o, d, f, sig - t) for (t, o, d, f), sig in zip(compas, fin)]

    def armar(fs, desde):
        res, t = [], desde
        for o, d, f, hueco in fs:
            res.append((t, o, d, f))
            t += hueco
        return res

    def barajar(compas):
        if len(compas) < 3:
            return compas
        fs = fichas(compas)
        mejor, puntos = fs, None
        for _ in range(24):
            resto = fs[1:]
            rng.shuffle(resto)
            prueba = fs[:1] + resto
            marcas = [i for i, x in enumerate(prueba) if x[0] != base or x[3] > TICKS_PASO]
            juntas = sum(b - a == 1 for a, b in zip(marcas, marcas[1:]))
            iguales = sum(a == b for a, b in zip(prueba, fs)) / len(fs)
            p = juntas + 2 * iguales
            if puntos is None or p < puntos:
                mejor, puntos = prueba, p
        return armar(mejor, compas[0][0])

    memoria, res = {}, []
    for b in range(COMPASES):
        c = _compas(notas, b)
        clave = tuple(c)
        if clave not in memoria:
            memoria[clave] = barajar(c)
        nuevo = memoria[clave]
        if b % 4 == 3:
            corte = next((i for i, n in enumerate(nuevo) if n[0] >= TICKS_COMPAS // 2), len(nuevo))
            cola = [(t - 0, o, d, f) for t, o, d, f in nuevo[corte:]]
            nuevo = nuevo[:corte] + barajar(cola)
        res += [(t + b * TICKS_COMPAS, o, d, f) for t, o, d, f in nuevo]
    return res


def _grupos3(notas, rng):
    """El relleno queda; las notas que encabezan cada grupo hacen otro recorrido, por medio compás."""
    pool, relleno = _pool(notas), _comun(notas)
    if len(pool) < 3:   # dos alturas: no hay recorrido que cambiar, el grupo parte en otra semicorchea
        parte = [rng.randrange(3) for _ in range(3)]
        if not any(parte):
            parte[0] = 1
        res = []
        for b in range(COMPASES):
            c = _compas(notas, b)
            k = parte[0 if b % 4 < 2 else b % 4 - 1]
            res += [(t + b * TICKS_COMPAS, c[(i - k) % len(c)][1], d, f) for i, (t, _o, d, f) in enumerate(c)]
        return res
    pasos = [rng.choice((0, 0, -1, 1))] + [rng.choice((-2, -1, 1, 2)) for _ in range(7)]
    if not any(pasos[:4]):
        pasos[1] = rng.choice((-1, 1))
    res = []
    for t, o, d, f in notas:
        mitad = (t // (TICKS_COMPAS // 2)) % 8
        if o != relleno:
            x = _mover(o, pool, pasos[mitad])
            if mitad == 7 and t % (TICKS_COMPAS // 2) >= 30:   # la salida del 4.º compás baja un grado más
                x = _mover(x, pool, -1)
            o = x if x != relleno else o
        res.append((t, o, d, f))
    return res


def _pedal(notas, rng):
    """La raíz que insiste no se toca; la melodía de cada 4 compases toma otro arco."""
    pedal = _comun(notas)
    grados = [x for x in _pool(notas) if x != pedal]
    vuelta = 4 * TICKS_COMPAS
    mel = [n for n in notas if n[1] != pedal and n[0] < vuelta]
    if len(mel) < 2 or len(grados) < 2:
        return _hipnotico(notas, rng)
    idx = [grados.index(n[1]) for n in mel]
    forma, k, giro = rng.choice(("espejo", "sube", "baja", "pregunta", "corrida", "cruzada")), rng.choice((1, 2)), rng.randint(1, len(idx) - 1)
    frase = max(1, len(idx) // rng.choice((2, 4)))
    nuevo = []
    for i, q in enumerate(idx):
        lejos, tarde = i % frase >= frase / 2, (i // frase) % 2
        z = {"espejo": max(idx) + min(idx) - q if tarde else q, "sube": q + (k if tarde else 0) + (1 if lejos else 0),
             "baja": q - (k if tarde else 0) - (1 if lejos else 0), "pregunta": q + ((-k if tarde else k) if lejos else 0),
             "corrida": idx[(i + giro) % len(idx)], "cruzada": idx[(i + frase) % len(idx)] + (k if lejos else 0)}[forma]
        tope = len(grados) - 1
        z = -z if z < 0 else z
        nuevo.append(grados[max(0, min(tope, 2 * tope - z if z > tope else z))])
    cae = sorted(range(len(grados)), key=lambda i: abs(grados[i] - pedal))[:3]    # la salida vuelve cerca de la raíz
    nuevo[-1] = grados[rng.choice(cae)]
    cambio = {(n[0], n[1]): x for n, x in zip(mel, nuevo)}
    return [(t, cambio.get((t % vuelta, o), o), d, f) for t, o, d, f in notas]


def _octavas(notas, rng):
    """Mismo ritmo: los saltos del medio del compás cambian de orden y los finales de 4 tienen otra salida."""
    alturas = sorted({n[1] for n in notas})
    raices = [x for x in alturas if x % 12 == 0] or alturas
    ordenes, res = {}, []
    salida = [raices[-1], rng.choice(alturas), rng.choice(raices), rng.choice(alturas)]
    if salida[1] == salida[0]:
        salida[1] = raices[0]
    for b in range(COMPASES):
        c = _compas(notas, b)
        medio = [i for i, n in enumerate(c) if 18 <= n[0] < 78]
        clave = tuple(n[1] for n in c)
        if clave not in ordenes and len({c[i][1] for i in medio}) > 1:
            for _ in range(40):
                orden = medio[:]
                rng.shuffle(orden)
                alt = [c[i][1] for i in orden]
                if alt != [c[i][1] for i in medio] and not any(x == y == z for x, y, z in zip(alt, alt[1:], alt[2:])):
                    break
            ordenes[clave] = dict(zip(medio, alt))
        plan = ordenes.get(clave, {})
        for i, (t, o, d, f) in enumerate(c):
            o = plan.get(i, o)
            if b % 4 == 3 and t >= 72:
                o = salida[(t - 72) // TICKS_PASO % 4]
            elif b % 4 == 1 and t >= 90:
                o = salida[0]
            res.append((t + b * TICKS_COMPAS, o, d, f))
    return res


def _oriental(notas, rng):
    """La frase queda; el tercer compás contesta con otros colores y los compases 2 y 4 cierran distinto."""
    pool = _pool(notas)
    contornos = ((0, 2, 1, 0), (2, 1, 0, -1), (3, 2, 1, 0), (1, 0, -1, 0), (0, 1, 2, 1), (1, 2, 1, 0), (-1, 1, 0, 0))
    cierre = rng.sample(contornos, 2)
    corre = [rng.choice((-1, 0, 1)) for _ in range(16)]
    if not any(corre[4:12]):
        corre[rng.randrange(4, 12)] = rng.choice((-1, 1))
    res = []
    for b in range(COMPASES):
        c = _compas(notas, b)
        cola = [n[1] for n in c if n[0] >= 72]
        centro = min((x for x in pool if x % 12 == 0), key=lambda x: abs(x - sum(cola) / len(cola)), default=pool[0]) if cola else pool[0]
        for t, o, d, f in c:
            p = t // TICKS_PASO
            if b % 2 and p >= 12:
                o = _mover(centro, pool, cierre[(b % 4) // 2][p - 12])
            elif o % 12 and (b % 4 == 2 and p >= 4 or p >= 8 and b % 4 == 1):
                o = _mover(o, pool, corre[p])
            res.append((t + b * TICKS_COMPAS, o, d, f))
    return res


def _dosvoces(notas, rng):
    """La voz de abajo queda; la de arriba busca notas de la línea que calcen con ella (sin segundas,
    séptimas ni tritonos)."""
    pool, ataques = _pool(notas), {}
    for n in notas:
        ataques.setdefault(n[0], []).append(n)
    desde = [rng.choice((4, 6, 8)) for _ in range(4)]
    memoria, res, antes = {}, [], None
    for t in sorted(ataques):
        g = sorted(ataques[t], key=lambda n: n[1])
        vuelta, p = t % (4 * TICKS_COMPAS), (t % TICKS_COMPAS) // TICKS_PASO
        if len(g) > 1:
            bajo, alto = g[0], g[-1]
            roza = (alto[1] - bajo[1]) % 12 in ROCES
            if roza or p >= desde[vuelta // TICKS_COMPAS]:
                sirven = [x for x in pool if x > bajo[1] + 2 and (x - bajo[1]) % 12 not in ROCES and abs(x - alto[1]) <= 9
                          and (antes is None or abs(x - antes) <= 12)] or [bajo[1] + 12]
                clave = (vuelta, bajo[1])
                x = memoria.setdefault(clave, rng.choice(sirven))
                alto = (t, x, alto[2], alto[3])
            g = [bajo, alto]
        antes = g[-1][1]
        res += g
    return res


VARIAR = {"hipnotico": _hipnotico, "grupos3": _grupos3, "pedal": _pedal, "octavas": _octavas, "oriental": _oriental, "dosvoces": _dosvoces}


def _mezclar(molde, nueva, cambio):
    """Cuánto entra de la variación: solo los finales de 4 compases, las segundas mitades de los pares o todo."""
    if cambio == "nada":
        return molde
    if cambio == "todo":
        return nueva

    def entra(t):
        b, medio = (t // TICKS_COMPAS) % 4, t % TICKS_COMPAS >= TICKS_COMPAS // 2
        return b == 3 and medio if cambio == "final" else b in (1, 3) and medio or b == 2
    return sorted([n for n in molde if not entra(n[0])] + [n for n in nueva if entra(n[0])])


def _registro(notas, techo):
    """La línea en su octava cómoda (el centro cerca de la raíz) y bajo el techo: primero baja entera, para
    no perder su melodía, y solo lo que aún se pase se pliega."""
    alturas = sorted(n[1] for n in notas)
    corre = -12 * round((alturas[len(alturas) // 2] - 5) / 12)
    while alturas[-1] + corre > techo and alturas[0] + corre - 12 >= -24:
        corre -= 12
    res = []
    for t, o, d, f in notas:
        o += corre
        while o > techo:
            o -= 12
        res.append((t, o, d, f))
    return res


def _sin_pisar(notas):
    """Cada nota termina, a más tardar, cuando ataca la siguiente, salvo los ligados del molde: si la nota original
    pisaba a la que sigue, aquí la pisa LIGADO ticks (como los slides de Yantra) y un sinte mono con glide se
    desliza. Con acordes de por medio no se liga. Sin repetidas en el mismo paso."""
    unicas = {}
    for t, o, d, f in sorted(notas):
        unicas.setdefault((t, o), (d, f))
    ataques = sorted({t for t, _ in unicas}) + [COMPASES * TICKS_COMPAS]
    sigue = dict(zip(ataques, ataques[1:]))
    voces = {}
    for t, o in unicas:
        voces.setdefault(t, []).append(o)

    def largo(t, o, d):
        hueco = sigue[t] - t
        liga = d > hueco and len(voces[t]) == 1 and voces.get(sigue[t], (o,)) != [o] and len(voces.get(sigue[t], ())) == 1
        return max(1, hueco + LIGADO if liga else min(d, hueco))
    return [(t, o, largo(t, o, d), f) for (t, o), (d, f) in sorted(unicas.items())]


@functools.lru_cache(maxsize=128)
def _linea(seed, molde_id, cambio, techo, _version):
    m = next(m for m in moldes() if m["id"] == molde_id)
    base = _llenar(m)
    nueva = base if cambio == "nada" else VARIAR[m["tipo"]](base, random.Random(f"goapsy:{seed}:{m['id']}"))
    return tuple(_sin_pisar(_registro(_mezclar(base, nueva, cambio), techo)))


def linea(seed, op):
    """(molde, notas de la línea en semitonos desde la tónica)."""
    m = elegir(seed, op)
    return m, _linea(str(seed), m["id"], op["cambio"], op["techo"], biblioteca.version())


# --- Filtro -------------------------------------------------------------------------------------

def filtro(seed, op, m=None):
    """El corte por semicorchea (128 valores) o None. Con «molde», la curva de la línea si la trae (corrida
    según la seed); si no, una rampa que abre lento y se mueve más en el último compás."""
    if op["filtro"] == "no":
        return None
    m = m or elegir(seed, op)
    lo, hi = sorted((op["filtro_min"], op["filtro_max"]))
    total = COMPASES * 16
    curva = m.get("filtro") if op["filtro"] == "molde" else None
    if curva and max(curva) > min(curva):
        corre = random.Random(f"goapsy:{seed}:filtro").choice((0, 32, 64)) if op["cambio"] == "todo" else 0
        a, b = min(curva), max(curva)
        return [round(lo + (hi - lo) * (curva[(k + corre) % len(curva)] - a) / (b - a)) for k in range(total)]
    return [round(lo + (hi - lo) * (0.5 * k / 112 if k < 112 else 0.5 + 0.5 * (k - 112) / 15)) for k in range(total)]


def dibujo(seed, op):
    """La misma curva en los 16 puntos de «Dibujo» de la matriz de modulación (Estudio y Taller)."""
    c = filtro(seed, op)
    return None if c is None else [round(c[min(127, round(k * 127 / 15))] / 127 * 100) for k in range(16)]


def patron(seed, op):
    """Los 128 pasos para el motor y qué molde suena."""
    m, notas = linea(seed, op)
    intervalos = biblioteca.ESCALAS_CLIP[m["escala"]]
    pasos = [_silencio() for _ in range(COMPASES * 16)]
    for t, o, d, f in notas:
        p = pasos[t // TICKS_PASO]
        if "psygoa" not in p:
            p.update(suena=True, acento=False, psygoa=[], psygoa_raiz=RAIZ, psygoa_guia=op["guia"])
        p["psygoa"].append({"nota": RAIZ + o, "ini": t % TICKS_PASO, "dur": d, "vel": f, "slide": False, "acento": f >= 112,
                            "grado": _grado(RAIZ + o, RAIZ, intervalos)})
        p["acento"] = p["acento"] or f >= 112
    for p, v in zip(pasos, filtro(seed, op, m) or ()):
        p["cc"] = v
    return pasos, {"id": m["id"], "n": m["n"], "tipo": m["tipo"], "nombre_tipo": NOMBRES[m["tipo"]]}


MARCA = 77077   # semilla de la fila de modulación que pone este estilo: así se reemplaza la suya y no las tuyas


def modula(seed, ajustes, salida):
    """El filtro para un clip del Estudio o del Taller: una fila «Dibujo» de la matriz de modulación sobre el
    corte de la máquina de esa salida. None si no lleva filtro o no se sabe qué máquina es."""
    from .modulacion import MAQUINAS
    nombre = str(salida or "").lower().replace("-", "").replace(" ", "")
    maquina = next((k for k, xs in (("shrub", ("fm1", "shrub")), ("microfreak", ("microfreak",)), ("mc101", ("mc101",)), ("circuit", ("circuit",)))
                    if any(x in nombre for x in xs)), None)
    puntos = dibujo(seed, opciones(ajustes))
    if maquina is None or puntos is None:
        return None
    try:
        pulso = max(p for p in (1, 2, 4, 8) if p <= int(ajustes.get("pulso", 1) or 1))
    except (TypeError, ValueError):
        pulso = 1
    return {"maquina": maquina, "filas": [{"on": True, "fuente": "dibujo", "compases": COMPASES * pulso, "cc": MAQUINAS[maquina]["destinos"][0][1],
                                           "centro": 0, "cantidad": 100, "pasos": puntos, "curva": "lineal", "toda": False, "semilla": MARCA}]}
