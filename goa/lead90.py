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
RITMOS = ("sincopado", "straight")      # straight: células pares, en el tiempo con el bombo, acentos en 1-5-9-13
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
          largo=32, fase="evoluciona", filtro=True, ritmo="sincopado"):
    """Pasos del lead: lista de largo*16 con None o {g, v, slide, fusa, pico}, y la curva de filtro (CC por paso o None)."""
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


def patron(seed, celula="auto", ciclo=1, pedal=0.4, saltos=0.6, silencio=0.25, slides=0.25, fusas=0.12,
           largo=32, fase="evoluciona", filtro=True, ritmo="sincopado"):
    """El patrón para el motor (pasos libres de la posición y de la armonía, como el lead)."""
    pasos, cc = notas(seed, celula, ciclo, pedal, saltos, silencio, slides, fusas, largo, fase, filtro, ritmo)
    res = []
    for i, n in enumerate(pasos):
        if not n:
            p = {"suena": False, "grado": 0, "acento": False, "slide": False, "octava": 0}
        else:
            p = {"suena": True, "libre": True, "grado": n["g"] % 7, "octava": n["g"] // 7, "acento": n["v"] >= 116,
                 "slide": n["slide"], "vel_mult": round(max(0.45, min(1.25, n["v"] / 100)), 2)}
            if n["fusa"]:
                p["fusa"] = n["fusa"]
        if cc is not None and (i == 0 or cc[i] != cc[i - 1]):
            p["cc"] = cc[i]
        res.append(p)
    return res
