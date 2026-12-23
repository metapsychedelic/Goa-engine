"""Lead 90s: el lead hipnótico del Goa y el full-on clásico de fines de los 90.

Siete reglas, en grados de la escala sobre la raíz que suena (sirve con cualquier escala):

1. Célula impar (3, 5 o 7 semicorcheas) que gira sobre la rejilla de 16: los acentos rotan
   contra el bombo (la espiral). Se reinicia cada 1, 2 o 4 compases.
2. Frase de 4 compases A · A' · A · B: A planta la célula; A' mismo ritmo con las notas 1 o 2
   grados arriba (o la de arriba salta la octava); A se repite igual; B rompe con más notas y
   un arpegio que sube o síncopas agudas en los últimos pasos.
3. Pedal: 35-45 % de las notas vuelven a la raíz grave; el resto canta una octava arriba, con
   saltos de +12 y algún latigazo aislado de +24 en una semicorchea acentuada.
4. Contra el bombo (1, 5, 9, 13) y el bajo rolling: casi nunca toca en el tiempo (salvo la
   entrada del compás 1); los acentos van en 3, 7, 11, 15 y después en 4, 8, 12, 16.
5. Silencios para el delay de 3/16: 20-30 % de los pasos callan, y 1 o 2 semicorcheas de
   silencio justo después de cada pico.
6. Dinámica ácida: fuerza máxima solo en las síncopas y los picos; la raíz y las notas de paso
   suaves. Doble golpe en fusas al final de frase (misma nota o medio tono) y 20-30 % de slides,
   primero en los saltos grandes.
Con ritmo «loco» (locura psy) una sola secuencia cambia de sensación cada 2 compases: sincopado,
straight, medio tiempo (la frase estirada al doble, acento en el 3) y notas largas que cantan con
golpes cortos de pedal entre medio. Todo sale de la misma seed; la fase elige qué sensaciones pesan
más (hipnosis: largas y medio; clímax: tiempo completo, con algún medio tiempo de quiebre).

Respiros: huecos que dejan sonar el delay y dan forma (media pausa después de un acento, un compás
casi vacío con una sola nota larga que llama, un tiempo callado en medio de la frase y medio compás
de silencio justo antes del clímax). Más en la hipnosis, menos en el clímax; nunca en el remate.

Con ritmo «straight» la regla 1 y la 4 se dan vuelta: células de 4 u 8 semicorcheas, la nota en
   cada tiempo junto al bombo, acentos en 1, 5, 9, 13 y corcheas firmes en 3, 7, 11, 15.
7. Evolución en 16 o 32 compases: hipnosis (poca densidad, una octava, pedal), apertura (la
   forma entera, saltos, más slides) y clímax (rellena los compases pares, sube el centro una
   octava y abre el filtro de a poco por CC). O una sola fase fija para la escena.
"""

import random

CELULAS = ("auto", "3", "5", "7")
CICLOS = (1, 2, 4)
FASES = ("evoluciona", "hipnosis", "apertura", "climax")
RITMOS = ("sincopado", "straight", "loco")   # straight: células pares, en el tiempo con el bombo; loco: mezcla todo
SENSACIONES = ("sincopado", "straight", "medio", "largas")
RESPIROS = ("auto", "sin", "pocos", "varios", "muchos")   # auto: varios en la locura, sin en los demás
CUANTO_RESPIRA = {"sin": 0.0, "pocos": 0.25, "varios": 0.5, "muchos": 0.8}
LARGOS = (16, 32)
MEL = 7                     # el registro que canta: una octava sobre el pedal
TOPE = 21                   # lo más alto (tres octavas sobre la raíz)


def _celula(r, largo, pedal):
    """Una célula de `largo` lugares: ("P",) pedal, ("M", grado) canta, None silencio."""
    while True:
        cel, g = [("P",)], MEL + r.choice([0, 2, 4])
        for _ in range(largo - 1):
            x = r.random()
            if x < 0.1:
                cel.append(None)
            elif x < 0.1 + pedal * 0.8:
                cel.append(("P",))
            else:
                g = max(MEL - 1, min(MEL + 6, g + r.choice([-2, -1, 1, 1, 2, 3])))
                cel.append(("M", g))
        if sum(1 for c in cel if c and c[0] == "M") >= max(1, largo // 3):
            return cel


def _compas(cel, compas, ciclo):
    """Los 16 pasos de un compás con la célula girando desde el último reinicio."""
    desde = (compas % ciclo) * 16
    return [cel[(desde + p) % len(cel)] for p in range(16)]


def _nota(c, vel=None):
    if c is None:
        return None
    return {"g": 0 if c[0] == "P" else c[1], "pedal": c[0] == "P", "v": vel, "slide": False, "fusa": None, "pico": False}


def _frase(r, cel, ciclo, op, recto=False):
    """Cuatro compases A A' A B (listas de 16 pasos con dict o None)."""
    a = [_nota(c) for c in _compas(cel, 0, ciclo)]
    a2 = [_nota(c) for c in _compas(cel, 1, ciclo)]
    if r.random() < 0.6 or not op["saltos"]:
        sube = r.choice([1, 2])
        for n in a2:
            if n and not n["pedal"]:
                n["g"] += sube
    else:
        cantan = [n for n in a2 if n and not n["pedal"]]
        if cantan:
            max(cantan, key=lambda n: n["g"])["g"] += 7
    a3 = [dict(n) if n else None for n in a]
    b = [_nota(c) for c in _compas(cel, 3, ciclo)]
    for p in range(1, 12):                        # B: más notas (rellena fuera del bombo)
        if b[p] is None and p % 4 and r.random() < 0.6:
            b[p] = {"g": MEL + r.choice([0, 2, 4]), "pedal": False, "v": None, "slide": False, "fusa": None, "pico": False}
    if recto:                                     # straight: el último tiempo en semicorcheas que suben al uno
        base = MEL + r.choice([0, 2])
        for k, p in enumerate((12, 13, 14, 15)):
            b[p] = {"g": base + (0, 2, 4, 7)[k], "pedal": False, "v": (124, 96, 112, 127)[k], "slide": False, "fusa": None, "pico": k == 3}
    elif r.random() < 0.55:                       # arpegio rápido que sube al uno
        base = MEL + r.choice([0, 2])
        b[12] = None
        for k, p in enumerate((13, 14, 15)):
            b[p] = {"g": base + (2, 4, 7)[k], "pedal": False, "v": 110 + 7 * k, "slide": False, "fusa": None, "pico": k == 2}
    else:                                         # síncopas agudas
        alto = MEL + r.choice([4, 6, 7])
        b[12], b[13] = None, None
        b[14] = {"g": alto, "pedal": False, "v": 127, "slide": False, "fusa": None, "pico": True}
        b[15] = {"g": alto + r.choice([1, 2, -1]), "pedal": False, "v": 118, "slide": False, "fusa": None, "pico": False}
    return [a, a2, a3, b]


def _bombo(compases):
    """Regla 4: el lead deja el tiempo al bombo (salvo la entrada del compás 1 de la frase)."""
    for i, comp in enumerate(compases):
        for p in range(0, 16, 4):
            if comp[p] is None or (i == 0 and p == 0):
                continue
            comp[p] = None
        if comp[0] is None and i == 0:
            comp[0] = {"g": 0, "pedal": True, "v": 100, "slide": False, "fusa": None, "pico": False}


def _recto(r, comp):
    """Straight: cada tiempo tiene su nota (el lead marca el pulso con el bombo)."""
    for p in range(0, 16, 4):
        if comp[p] is None:
            comp[p] = {"g": 0, "pedal": True, "v": None, "slide": False, "fusa": None, "pico": False}


def _picos(r, comp, saltos, latigazo, recto=False):
    """Regla 3 y 5: el pico del compás salta la octava (o dos) y deja aire detrás para el delay."""
    cantan = [p for p in range(16) if comp[p] and not comp[p]["pedal"] and p % 4 in ((0, 2) if recto else (2, 3)) and p < 14]
    if cantan and r.random() < saltos:
        p = r.choice(cantan)
        comp[p]["g"] = min(TOPE, comp[p]["g"] + (14 if latigazo else 7))
        comp[p]["pico"] = True
    for p in range(16):
        if comp[p] and comp[p]["pico"] and p < 13:
            for q in range(p + 1, min(16, p + 1 + r.choice([1, 2]))):
                comp[q] = None


def _balance(r, comp, silencio, pedal, recto=False):
    """Regla 3 y 5: silencios (fuera del bombo) y proporción de pedal dentro de lo pedido."""
    meta = round(16 * silencio)
    vacios = [p for p in range(16) if comp[p] is None]
    picos = {p + k for p in range(16) if comp[p] and comp[p]["pico"] for k in (1, 2)}
    while len(vacios) > meta + 1:                 # demasiado silencio: entra el pedal en los débiles
        libres = [p for p in vacios if (p % 2 == 0 if recto else p % 4) and p not in picos]
        if not libres:
            break
        p = r.choice(libres)
        comp[p] = {"g": 0, "pedal": True, "v": None, "slide": False, "fusa": None, "pico": False}
        vacios.remove(p)
    while len(vacios) < meta - 1:                 # poco silencio: calla una nota de paso suave
        quitar = [p for p in range(16) if comp[p] and not comp[p]["pico"] and p % 4 in ((1, 3) if recto else (1,))]
        if not quitar:
            break
        p = r.choice(quitar)
        comp[p] = None
        vacios.append(p)
    notas = [p for p in range(16) if comp[p]]
    if not notas:
        return
    for _ in range(16):
        ped = [p for p in notas if comp[p]["pedal"]]
        if len(ped) / len(notas) > pedal + 0.06:
            p = r.choice(ped)
            comp[p].update(pedal=False, g=MEL + r.choice([0, 2, 3, 4]))
        elif len(ped) / len(notas) < pedal - 0.06:
            canta = [p for p in notas if not comp[p]["pedal"] and not comp[p]["pico"] and p % 4 != (0 if recto else 2)]
            if not canta:
                break
            comp[r.choice(canta)].update(pedal=True, g=0, v=None)
        else:
            break


def _fase_de(compas, largo, fase):
    if fase != "evoluciona":
        return fase
    corte = (8, 16) if largo == 32 else (4, 8)
    return "hipnosis" if compas < corte[0] else "apertura" if compas < corte[1] else "climax"


def notas(seed, celula="auto", ciclo=1, pedal=0.4, saltos=0.6, silencio=0.25, slides=0.25, fusas=0.12,
          largo=32, fase="evoluciona", filtro=True, ritmo="sincopado", respiros="auto", tonica=0.75):
    """Pasos del lead: lista de largo*16 con None o {g, v, slide, fusa, pico[, d]}, y la curva de filtro (CC por paso o None)."""
    if tonica > 0:
        pasos, cc = notas(seed, celula, ciclo, pedal, saltos, silencio, slides, fusas, largo, fase, filtro, ritmo, respiros, 0)
        return _a_tonica(random.Random(f"lead90-tonica:{seed}"), pasos, tonica, fase), cc
    cuanto = CUANTO_RESPIRA.get(respiros, 0.5 if ritmo == "loco" else 0.0)
    if cuanto > 0:
        pasos, cc = notas(seed, celula, ciclo, pedal, saltos, silencio, slides, fusas, largo, fase, filtro, ritmo, "sin", 0)
        return _respirar(random.Random(f"lead90-respira:{seed}"), pasos, cuanto, len(pasos) // 16, fase), cc
    if ritmo == "loco":
        return _loco(seed, celula, ciclo, pedal, saltos, silencio, slides, fusas, largo, fase, filtro)
    r = random.Random(f"lead90:{seed}")
    largo = 32 if int(largo) >= 32 else 16
    ciclo = int(ciclo) if int(ciclo) in CICLOS else 1
    recto = ritmo == "straight"
    L = int(celula) if str(celula) in ("3", "5", "7") else r.choice([4, 8] if recto else [3, 5, 7])
    cel = _celula(r, L, pedal)
    pasos, cc = [], []
    clima = [c for c in range(largo) if _fase_de(c, largo, fase) == "climax"]
    for f in range(largo // 4):
        op = {"saltos": saltos > 0}
        frase = _frase(r, cel, ciclo, op, recto)
        if recto:
            for comp in frase:
                _recto(r, comp)
        else:
            _bombo(frase)
        for i, comp in enumerate(frase):
            c = f * 4 + i
            ph = _fase_de(c, largo, fase)
            x = (clima.index(c) + 1) / len(clima) if c in clima else 0.0
            if ph == "hipnosis":                  # una octava, más pedal, más aire
                for p, n in enumerate(comp):
                    if n and not n["pedal"]:
                        n["g"] = min(n["g"], MEL + 6)
                        n["pico"] = False
                        if p % 4 != (0 if recto else 2) and r.random() < 0.35:
                            comp[p] = None
                _balance(r, comp, min(0.45, silencio + 0.12), min(0.6, pedal + 0.15), recto)
            else:
                _picos(r, comp, saltos, r.random() < saltos * 0.18, recto)
                if ph == "climax" and i % 2 == 1:   # compases pares: semicorcheas rápidas en los huecos
                    for p in range(16):
                        if comp[p] is None and (p % 2 if recto else p % 4) and r.random() < 0.25 + 0.5 * x and not (p > 0 and comp[p - 1] and comp[p - 1]["pico"]):
                            comp[p] = {"g": MEL + r.choice([0, 2, 4, 5]), "pedal": False, "v": None, "slide": False, "fusa": None, "pico": False}
                _balance(r, comp, silencio * (1 - 0.4 * x), pedal, recto)
                if ph == "climax":                # el centro sube una octava (el pedal queda abajo)
                    for n in comp:
                        if n and not n["pedal"]:
                            n["g"] = min(TOPE, n["g"] + 7)
            pasos += comp
            nivel = {"hipnosis": 46, "apertura": 64}.get(ph, 70)
            cc += [round(nivel + (57 * x if ph == "climax" else 6 * (p / 16) if ph == "apertura" else 0)) for p in range(16)]
    _dinamica(r, pasos, slides, fusas, largo, fase, recto)
    return pasos, (cc if filtro else None)


def _dinamica(r, pasos, slides, fusas, largo, fase, recto=False):
    """Regla 6: fuerzas, slides (primero en los saltos grandes) y dobles golpes en fusas al final de frase."""
    for i, n in enumerate(pasos):
        if not n:
            continue
        p = i % 16
        if n["v"] is None:
            if n["pico"]:
                n["v"] = 127
            elif recto and p % 4 == 0:            # straight: el tiempo manda (también la raíz)
                n["v"] = r.randint(112, 122) if n["pedal"] else r.randint(118, 127)
            elif recto and p % 4 == 2:
                n["v"] = r.randint(96, 108)
            elif n["pedal"]:
                n["v"] = r.randint(62, 78)
            elif p % 4 == 2 and not recto:
                n["v"] = r.randint(116, 127)
            elif p % 4 == 3 and not recto:
                n["v"] = r.randint(98, 110)
            else:
                n["v"] = r.randint(80, 92)
    for c in range(len(pasos) // 16):              # slides compás a compás, primero en los saltos grandes
        ph = _fase_de(c, largo, fase)
        cuota = slides * {"hipnosis": 0.5, "apertura": 1.15}.get(ph, 1.0)
        idx = range(c * 16, min(c * 16 + 16, len(pasos) - 1))
        pares = sorted(((i, abs(pasos[i + 1]["g"] - pasos[i]["g"])) for i in idx if pasos[i] and pasos[i + 1]),
                       key=lambda x: (-x[1], r.random()))
        n_notas = sum(1 for i in idx if pasos[i])
        meta = round(n_notas * cuota + r.random() - 0.5)
        for i, salto in pares[:max(0, meta)]:
            if salto >= 1:
                pasos[i]["slide"] = True
    for f in range(len(pasos) // 64):              # fusas: en el compás 4 de cada frase
        for i in range(f * 64 + 56, f * 64 + 64):
            n = pasos[i]
            if n and not n["slide"] and r.random() < fusas:
                n["fusa"] = "semi" if r.random() < 0.35 else "igual"


# Locura psy: qué sensaciones pesan en cada fase (bloques de 2 compases).
PESOS_LOCO = {"hipnosis": {"largas": 3, "medio": 3, "sincopado": 2, "straight": 1},
              "apertura": {"sincopado": 3, "straight": 3, "largas": 2, "medio": 2},
              "climax": {"straight": 4, "sincopado": 4, "medio": 1, "largas": 1}}
LARGO_MAX = 3               # las largas: a lo más una corchea con puntillo (cuadra con el delay de 3/16)
LARGAS = [[(2, 3, "L"), (6, 1, "P"), (7, 1, "C"), (10, 3, "L"), (14, 1, "P"), (15, 1, "C")],
          [(2, 3, "L"), (6, 3, "L"), (11, 1, "P"), (14, 1, "P"), (15, 1, "C")],
          [(1, 1, "P"), (3, 3, "L"), (7, 1, "C"), (9, 1, "P"), (11, 1, "C"), (14, 2, "L")],
          [(2, 3, "L"), (6, 1, "C"), (7, 1, "C"), (10, 1, "P"), (11, 1, "C"), (13, 3, "L")],
          [(3, 3, "L"), (7, 1, "P"), (9, 1, "C"), (10, 3, "L"), (15, 1, "P")]]


def _n(g, v, d=1, pedal=False, pico=False):
    return {"g": g, "pedal": pedal, "v": v, "slide": False, "fusa": None, "pico": pico, "d": d}


def _medio(fuente, c, r):
    """Medio tiempo: la primera mitad del compás de origen, estirada al doble (corcheas), acento en el 3."""
    out = [None] * 16
    for k in range(8):
        n = fuente[k]
        if not n:
            continue
        sig_vacia = k + 1 < 8 and fuente[k + 1] is None
        m = dict(n, d=2 if sig_vacia else 1, fusa=None, slide=False)
        if 2 * k == 8:
            m["v"] = 127
        elif 2 * k in (0, 4, 12) and m["pedal"]:
            m["v"] = min(m["v"], 84)
        out[2 * k] = m
    if out[8] is None:                            # el quiebre: el 3 siempre suena
        out[8] = _n(7 + r.choice([0, 2, 4]), 127)
    return out


def _largas(fuente, r):
    """Notas largas que cantan arriba (los grados de ese compás) con golpes cortos de pedal y alguna corta."""
    cantan = sorted({n["g"] for n in fuente if n and not n["pedal"]}, reverse=True) or [MEL + 4, MEL + 2]
    out, i = [None] * 16, 0
    for t, d, k in r.choice(LARGAS):
        if k == "L":
            out[t] = _n(min(TOPE, max(MEL, cantan[i % len(cantan)])), r.randint(108, 122), d, pico=(i == 0))
            i += 1
        elif k == "P":
            out[t] = _n(0, r.randint(64, 76), 1, pedal=True)
        else:
            out[t] = _n(cantan[-1], r.randint(96, 106))
    return out


def _loco(seed, celula, ciclo, pedal, saltos, silencio, slides, fusas, largo, fase, filtro):
    r = random.Random(f"lead90-loco:{seed}")
    sinc, cc = notas(seed, celula, ciclo, pedal, saltos, silencio, slides, fusas, largo, fase, filtro, "sincopado", "sin", 0)
    rect, _ = notas(f"{seed}:recto", "auto", ciclo, pedal, saltos, silencio, slides, fusas, largo, fase, filtro, "straight", "sin", 0)
    largo = len(sinc) // 16
    plan, pasos = [], []
    for b in range(largo // 2):
        ph = _fase_de(b * 2, largo, fase)
        pesos = dict(PESOS_LOCO[ph])
        if b == 0:
            pesos = {"sincopado": 1}                  # entra reconocible
        if len(plan) >= 2 and plan[-1] == plan[-2]:
            pesos.pop(plan[-1], None)                 # nunca tres bloques iguales seguidos
        elif plan:
            pesos[plan[-1]] = pesos.get(plan[-1], 1) * 0.5
        plan.append(r.choices(list(pesos), list(pesos.values()))[0])
    for faltan in [m for m in SENSACIONES if m not in plan]:   # la locura muestra las cuatro sensaciones
        libres = [b for b in range(1, len(plan)) if plan.count(plan[b]) > 1
                  and not (b >= 2 and plan[b - 1] == plan[b - 2] == faltan) and not (0 < b < len(plan) - 1 and plan[b - 1] == plan[b + 1] == faltan)]
        if libres:
            plan[r.choice(libres)] = faltan
    for c in range(largo):
        modo = plan[c // 2]
        if modo == "sincopado":
            comp = [dict(n) if n else None for n in sinc[c * 16:c * 16 + 16]]
        elif modo == "straight":
            comp = [dict(n) if n else None for n in rect[c * 16:c * 16 + 16]]
        elif modo == "medio":
            comp = _medio(sinc[(c - c % 2) * 16:(c - c % 2) * 16 + 16], c, r)
        else:
            comp = _largas(sinc[c * 16:c * 16 + 16], r)
        if c % 4 == 3 and modo in ("medio", "largas"):   # fin de frase: el remate vuelve a tiempo completo
            fin = (rect if r.random() < 0.5 else sinc)[c * 16 + 12:c * 16 + 16]
            comp[12:16] = [dict(n) if n else None for n in fin]
        pasos += comp
    for i, n in enumerate(pasos):                     # una nota larga deja callar lo que tapa; las largas seguidas se ligan
        if n and n.get("d", 1) > 1:
            for k in range(1, n["d"]):
                if i + k < len(pasos):
                    pasos[i + k] = None
    for i, n in enumerate(pasos):
        if n and n.get("d", 1) > 1:
            j = i + n["d"]
            if j < len(pasos) and pasos[j] and pasos[j].get("d", 1) > 1 and r.random() < slides * 2:
                n["slide"] = True
    _loco.ultimo_plan = plan
    return pasos, cc


def _a_tonica(r, pasos, cuanto, fase="evoluciona"):
    """Las largas y las fuertes (acentos y picos) caen en la tónica, en la octava más cercana; las quintas
    de las cadencias de los respiros se quedan (dejan la frase abierta)."""
    largo = len(pasos) // 16
    for i, n in enumerate(pasos):
        if not n or n["pedal"] or n.get("cad") or n["g"] % 7 == 0:
            continue
        if (n.get("d", 1) > 1 or n["v"] >= 118 or n["pico"]) and r.random() < cuanto:
            techo = MEL + 6 if _fase_de(i // 16, largo, fase) == "hipnosis" else TOPE   # la hipnosis no sale de su octava
            g = 7 * round(n["g"] / 7 + 0.01)
            n["g"] = max(MEL, g if g <= techo else g - 7)
    return pasos


def _respirar(r, pasos, cuanto, largo, fase):
    """Huecos con intención. La última nota antes del silencio cae en un tiempo (con el bombo) y resuelve
    la frase: tónica en el 3.er compás (cierre), tónica o quinta en el 1.º y 2.º (queda abierta). A veces
    vuelve con una anacrusa suave en la semicorchea antes del tiempo: el silencio queda dentro del groove."""
    def callar(a, b):
        for i in range(a, b):
            pasos[i] = None
        for i in range(max(0, a - 8), a):          # una larga de antes no se mete en el hueco
            if pasos[i] and i + pasos[i].get("d", 1) > a:
                pasos[i]["d"] = max(1, a - i)

    def cerca(clase, i):
        """El grado de esa clase (0 tónica, 4 quinta) más cerca de lo que venía cantando."""
        antes = [pasos[k]["g"] for k in range(max(0, i - 8), i) if pasos[k] and not pasos[k]["pedal"]]
        ref = antes[-1] if antes else MEL
        return min((clase + 7 * o for o in range(4) if clase + 7 * o <= TOPE), key=lambda g: (abs(g - ref), -g))

    def cadencia(t, clase, d, fin):
        """Nota que resuelve en el tiempo `t` y silencio hasta `fin` (con anacrusa a veces)."""
        callar(t, fin)
        pasos[t] = {"g": cerca(clase, t), "pedal": False, "v": r.randint(118, 126), "slide": False, "fusa": None, "pico": False, "d": d, "cad": True}
        if fin % 16 == 0 and fin < len(pasos) and r.random() < 0.45 and fin - 1 > t + d:
            pasos[fin - 1] = {"g": cerca(r.choice([2, 4]), fin), "pedal": False, "v": r.randint(72, 86), "slide": False, "fusa": None, "pico": False}

    clima = next((c for c in range(largo) if _fase_de(c, largo, fase) == "climax"), None)
    if clima and fase == "evoluciona":
        b = (clima - 1) * 16                       # cierra en la tónica en el 3 y calla hasta que entra el clímax
        callar(b + 8, clima * 16)
        pasos[b + 8] = {"g": cerca(0, b + 8), "pedal": False, "v": 127, "slide": False, "fusa": None, "pico": True, "d": 2}
    huecos = []
    for f in range(largo // 4):
        ph = _fase_de(f * 4, largo, fase)
        peso = {"hipnosis": 1.6, "apertura": 1.2}.get(ph, 0.6)
        cuantos = (r.random() < cuanto * peso) + (r.random() < cuanto * peso * 0.5)
        huecos += [(f * 4 + c, ph) for c in r.sample([0, 1, 2], cuantos) if not (f == 0 and c == 0)]   # nunca el remate (4.º)
    for c, ph in huecos:
        if clima and c in (clima - 1, clima):
            continue
        clase = 0 if c % 4 == 2 or r.random() < 0.5 else 4
        tipo = r.choices(["media", "llama", "tiempo"], [3, 2 if ph != "climax" else 0.5, 3])[0]
        b = c * 16
        if tipo == "media":                        # resuelve en el 3 y calla el resto del compás
            cadencia(b + 8, clase, 2, b + 16)
        elif tipo == "llama":                      # el compás respira: una sola nota que resuelve en el 1… o en el 2
            t = r.choice([0, 4])
            callar(b, b + 16)
            cadencia(b + t, clase, LARGO_MAX, b + 16)
        else:                                      # un tiempo callado después de resolver en el 2 o el 3
            t = r.choice([4, 8])
            cadencia(b + t, clase, 1, b + t + 5 if t + 5 <= 16 else b + 16)
    return pasos


def patron(seed, celula="auto", ciclo=1, pedal=0.4, saltos=0.6, silencio=0.25, slides=0.25, fusas=0.12,
           largo=32, fase="evoluciona", filtro=True, ritmo="sincopado", respiros="auto", tonica=0.75):
    """El patrón para el motor (pasos libres de la posición y de la armonía, como el lead)."""
    pasos, cc = notas(seed, celula, ciclo, pedal, saltos, silencio, slides, fusas, largo, fase, filtro, ritmo, respiros, tonica)
    res = []
    for i, n in enumerate(pasos):
        if not n:
            p = {"suena": False, "grado": 0, "acento": False, "slide": False, "octava": 0}
        else:
            p = {"suena": True, "libre": True, "grado": n["g"] % 7, "octava": n["g"] // 7, "acento": n["v"] >= 116,
                 "slide": n["slide"], "vel_mult": round(max(0.45, min(1.25, n["v"] / 100)), 2)}
            if n["fusa"]:
                p["fusa"] = n["fusa"]
            if n.get("d", 1) > 1:
                p["sostener"] = n["d"]
        if cc is not None and (i == 0 or cc[i] != cc[i - 1]):
            p["cc"] = cc[i]
        res.append(p)
    return res
