"""Lead Psy: el lead del psytrance moderno (pegada, silencio y diálogo), en grados sobre la raíz que suena.

Siete reglas:

1. Silencio activo: 45-60 % de la rejilla calla. Micro-frases (ráfagas) de 2 a 6 golpes con pausas entre
   medio; nunca en el tiempo del bombo (pasos 1, 5, 9, 13), para que el bombo pegue limpio.
2. El faro: un golpe ancla fijo (por defecto en el paso 15 de los compases 2 y 4) que no cambia nunca,
   aunque todo lo demás mute: engancha al oyente al groove.
3. Diálogo de 4 compases: la pregunta (Rol A, compases 1 y 3) es seca, percusiva, pegada a la raíz, en los
   tiempos 1 y 2; la respuesta (Rol B, compases 2 y 4) es más expresiva y aguda, solo en los huecos de A
   (tiempos 3 y 4). Con «Rol» se puede tocar solo A o solo B: dos secuencias con la misma seed (p. ej.
   FM-1 la pregunta y MicroFreak la respuesta) se reparten la conversación.
4. Minimalismo: más del 55 % de las notas en la raíz; el resto, fricción cerca de ella (2.ª, 7.ª abajo,
   4.ª y 5.ª, según la escala). La octava (+12) solo como disparo aislado de una nota.
5. Contratiempos acentuados (3, 4, 7, 8, 11, 12, 15, 16) y células impares de 3 o 5 semicorcheas que se
   desplazan sobre el 4/4. En el tiempo 4 de los compases pares, la ametralladora: 3 a 6 golpes rápidos
   (fusas o tresillos) sobre la misma nota, en crescendo hasta el ancla.
6. Articulación: notas cortas en la pregunta (por defecto 55 % de la semicorchea; la regla original pide
   25-40 %, que en sintes con ataque o release no alcanza a dar altura: «Largo de las cortas» lo ajusta), ligadas en la respuesta; velocity en
   saltos bruscos (45-65 contra 120-127); caídas de tono al final de las largas fuertes (slide que baja,
   nunca slides largos que suben).
7. Bloques de 16: 1-4 presentación (silencio amplio), 5-8 tensión (respuestas más agudas y ráfaga en el
   compás 8), 9-15 diálogo máximo (el filtro abre por CC), 16 el corte (tiempos 3 y 4 vacíos o un solo
   disparo agudo).

Controles traídos del Lead 90s, adaptados: ritmo (sincopado · recto en corcheas de contratiempo · straight en el
tiempo con el bombo, que rompe a propósito la regla 1 · locura,
que mezcla sincopado, recto, medio tiempo y largas sin romper las reglas), respiros (resuelven en la raíz
en un contratiempo), peso de la raíz, fase fija o evolución en 16 o 32 compases, disparos de octava,
ráfagas y filtro.
"""

import random

RITMOS = ("sincopado", "recto", "loco", "straight")   # straight rompe a propósito la regla 1: toca en el tiempo con el bombo
ESTRICTO = {"on": False}                                # straight activo en la generación en curso
FASES = ("evoluciona", "presentacion", "tension", "maxima")
ROLES = ("ambos", "pregunta", "respuesta")
ANCLAS = ("15", "16", "12", "sin")
RAFAGAS = ("auto", "fusas", "tresillos")
RESPIROS = ("auto", "sin", "pocos", "varios", "muchos")
CUANTO_RESPIRA = {"sin": 0.0, "pocos": 0.25, "varios": 0.5, "muchos": 0.8}
BOMBO = (0, 4, 8, 12)
CONTRA = (2, 3, 6, 7, 10, 11, 14, 15)
R = 7                                   # la raíz del lead (una octava sobre la raíz del motor)
COLOR = ((1, 4.0), (-1, 3.0), (3, 1.5), (4, 1.0))   # fricción cerca de la raíz: 2.ª, 7.ª abajo, 4.ª, 5.ª
LARGO_MAX = 3


def _nota(g, v, gate=0.55, rol="A", d=1):
    return {"g": g, "v": v, "gate": gate, "d": d, "slide": False, "rafaga": None, "rol": rol, "ancla": False}


def _color(r, alto=0):
    g = r.choices([c for c, _ in COLOR], [p for _, p in COLOR])[0]
    return R + g + alto


def _vel(r, p):
    if ESTRICTO["on"]:                                   # straight: el tiempo manda
        return r.randint(118, 127) if p % 4 == 0 else r.randint(96, 108) if p % 2 == 0 else r.randint(45, 65)
    return r.randint(118, 127) if p % 16 in CONTRA else r.randint(45, 65)


def _fase_de(c, largo, fase):
    if fase != "evoluciona":
        return fase
    b = c % 16
    return "presentacion" if b < 4 else "tension" if b < 8 else "maxima"


def _pregunta(r, cel, protagonista, recto):
    """Rol A en los tiempos 1 y 2: clics secos pegados a la raíz, con la célula girando (o corcheas parejas)."""
    out = [None] * 16
    lugares = [1, 2, 3, 5, 6, 7] if protagonista else [2, 3, 6, 7]
    golpes = [p for k, p in enumerate(lugares) if cel[k % len(cel)]]
    if ESTRICTO["on"]:                                   # straight: corcheas en el tiempo (y alguna semicorchea de la célula)
        golpes = [0, 2, 4, 6] if protagonista else [0, 4]
        if protagonista:
            golpes += [p for k, p in enumerate((1, 3, 5, 7)) if cel[k % len(cel)] and r.random() < 0.35]
            golpes = sorted(golpes)
    elif recto:
        golpes = [p for p in lugares if p in (2, 6) or (protagonista and p in (3, 7) and cel[p % len(cel)])]
    golpes = golpes[:6] if protagonista else golpes[:2]
    if ESTRICTO["on"] and protagonista and len(golpes) > 6:
        golpes = [p for p in golpes if p % 2 == 0] + [p for p in golpes if p % 2][:2]
    for p in golpes:
        g = R if r.random() < 0.78 else _color(r)
        out[p] = _nota(g, _vel(r, p), 0.55, "A")          # gate 0.55 × 0.55 del motor ≈ 30 %: un clic
    if protagonista and r.random() < 0.35:                 # cola corta de la pregunta en el 3
        out[10] = _nota(R, _vel(r, 10), 0.55, "A")
    return out


def _respuesta(r, alto, caidas, largas):
    """Rol B en los tiempos 3 y 4: más agudo y expresivo, alguna ligada que cae al final."""
    out = [None] * 16
    lugares = ([8, 10, 11, 13] if r.random() < 0.6 else [8, 9, 10]) if ESTRICTO["on"] else ([9, 10, 11, 13] if r.random() < 0.6 else [9, 10, 11])
    n = r.randint(2, len(lugares))
    for p in sorted(r.sample(lugares, n)):
        g = R + alto if r.random() < 0.5 else _color(r, alto)
        if g >= R + 7:
            g = R + 6                                        # la octava queda solo para los disparos aislados
        out[p] = _nota(g, _vel(r, p), 0.55, "B")           # corta: la respuesta alterna cortas y alguna ligada
    fuertes = [p for p in range(16) if out[p] and out[p]["v"] >= 118]
    llenas = [p for p in range(16) if out[p]]
    for k, p in enumerate(llenas):                           # una o dos ligadas (85-100 %), alternadas con cortas
        if k % 2 == 0 and k < 4 and r.random() < 0.25 + 0.6 * largas:
            out[p]["gate"] = 1.8
    if fuertes and r.random() < largas:
        p = fuertes[0]
        d = min(LARGO_MAX, 2 + (r.random() < 0.5))
        if all(out[q] is None for q in range(p + 1, min(16, p + d))) and p + d <= 14:
            out[p]["d"] = d
            out[p]["gate"] = 1.8
            if r.random() < caidas and p + d < 14 and out[p + d] is None:   # caída de tono: slide que baja
                out[p]["slide"] = True
                out[p + d] = _nota(out[p]["g"] - r.choice([2, 3, 4]), r.randint(48, 62), 0.55, "B")
    return out


RESPUESTAS = ("canto", "eco", "acida", "disparo", "contraria")


def _respuesta_tipo(r, tipo, a, alto, op):
    """Otras formas de contestar (siempre en los tiempos 3 y 4, fuera del bombo)."""
    if tipo == "canto":
        return _respuesta(r, alto, op["caidas"], op["largas"])
    out = [None] * 16
    if tipo == "eco":                                        # el ritmo de la pregunta, una 3.ª o 4.ª más arriba
        sube = r.choice([2, 3])
        for p in range(8):
            if a[p] and (p + 8) % 4:
                out[p + 8] = _nota(min(R + 6, a[p]["g"] + sube + alto // 2), _vel(r, p + 8), 0.55, "B")
    elif tipo == "acida":                                    # carrera corta que sube y acentúa la última
        inicio = r.choice([9, 13]) if r.random() < 0.3 else 9
        g = R + r.choice([0, 1])
        for k, p in enumerate(q for q in range(inicio, 16) if q % 4):
            if k >= r.choice([3, 3, 4]):
                break
            out[p] = _nota(min(R + 6, g + k + (k > 1)), 62 + 20 * k if k < 2 else 124, 0.55, "B")
    elif tipo == "disparo":                                  # una sola nota y aire
        p = r.choice([10, 11])
        out[p] = _nota(R + r.choice([4, 5, 6]) - (alto == 0), 127, 0.55, "B")
    else:                                                    # contraria: el contorno de la pregunta dado vuelta
        notas_a = [(p, n) for p, n in enumerate(a[:8]) if n]
        for p, n in notas_a:
            if (p + 8) % 4:
                g = R + alto + (R - n["g"]) if n["g"] != R else R + alto
                out[p + 8] = _nota(max(R - 1, min(R + 6, g)), _vel(r, p + 8), 0.55, "B")
    if not any(out):
        return _respuesta(r, alto, op["caidas"], op["largas"])
    llenas = [p for p in range(16) if out[p]]
    if tipo != "disparo" and len(llenas) >= 2 and r.random() < 0.2 + 0.6 * op["largas"]:
        out[r.choice(llenas[:-1])]["gate"] = 1.8               # alguna ligada también aquí
    return out


def _mutar_pregunta(r, a, cuanto):
    """La pregunta cambia sin perder el motivo: se corre, invierte el color, se recorta o deja un eco."""
    a = [dict(n) if n else None for n in a]
    if r.random() >= cuanto:
        return a
    op = r.choice(["correr", "invertir", "recortar", "eco"])
    if op == "correr":
        nuevo = [None] * 16
        for p, n in enumerate(a):
            if n:
                q = p + 1 if (p + 1) % 4 else p + 2
                if q < 16 and nuevo[q] is None:
                    nuevo[q] = n
        a = nuevo
    elif op == "invertir":
        for n in a:
            if n and n["g"] != R:
                n["g"] = max(R - 1, min(R + 4, 2 * R - n["g"]))
    elif op == "recortar":
        llenos = [p for p in range(8) if a[p]]
        for p in llenos[-r.choice([1, 2]):]:
            if len([q for q in range(8) if a[q]]) > 2:
                a[p] = None
    else:
        llenos = [p for p in range(8) if a[p]]
        for p in llenos[-2:]:
            q = p + 8
            if q % 4 and q < 12 and a[q] is None:
                a[q] = dict(a[p], v=max(45, a[p]["v"] - 40))
    return a


def _frase(r, cel, alto, op, recto):
    cuanto = op.get("variacion", 0.5)
    base = _pregunta(r, cel, True, recto)
    a1 = _mutar_pregunta(r, base, cuanto * 0.6)
    cola = max((p for p in range(8) if a1[p]), default=None)
    if cola is not None and r.random() < max(0.0, op["largas"] - 0.6):   # con muchas largas, la pregunta termina ligada
        a1[cola]["gate"] = 1.8
    pesos = {"canto": 3, "eco": 2, "acida": 2, "disparo": 1.5, "contraria": 1.5}
    if cuanto < 0.15:
        pesos = {"canto": 1}
    t1 = r.choices(list(pesos), list(pesos.values()))[0]
    b1 = _respuesta_tipo(r, t1, a1, alto, op)
    a2 = _mutar_pregunta(r, a1, cuanto)                      # la pregunta vuelve (igual con poca variación)
    cambia = [p for p in range(16) if a2[p] and a2[p]["g"] != R]
    if cambia and r.random() < 0.3 + 0.4 * cuanto:
        a2[r.choice(cambia)]["g"] = _color(r)
    pesos2 = {k: v for k, v in pesos.items() if k != t1} or pesos   # la segunda respuesta, de otro tipo
    b2 = _respuesta_tipo(r, r.choices(list(pesos2), list(pesos2.values()))[0], a2, alto + (1 if r.random() < 0.4 else 0), op)
    for comp, a in ((b1, _pregunta(r, cel, False, recto)), (b2, _pregunta(r, cel, False, recto))):
        for p in range(8):                                   # en los compases pares la pregunta queda mínima
            comp[p] = a[p]
    return [a1, b1, a2, b2]


def _ancla(comp, p, nota):
    comp[p] = dict(nota)
    for q in range(p + 1, 16):
        if comp[q] and comp[q].get("rol") != "ancla":
            comp[q] = None


def _rafaga(r, comp, ancla_p, tipo, fuerza):
    """La ametralladora del tiempo 4: n golpes rápidos sobre la misma nota, en crescendo hasta el ancla."""
    fin = ancla_p if ancla_p is not None else 16
    espacio = max(1, min(3, fin - 12)) * 6 - (0 if ESTRICTO["on"] else 3)   # en ticks: arranca una fusa después del bombo (o en el tiempo)
    tipo = r.choice(["fusas", "tresillos"]) if tipo == "auto" else tipo
    t = 3 if tipo == "fusas" else 4
    if espacio // t + 1 < 3:
        t = 3
    n = max(3, min(6, (espacio - 1) // t + 1))
    nota = R if r.random() < 0.6 else R + 7
    for q in range(12, fin):
        comp[q] = None
    comp[12] = _nota(nota, 110 + int(15 * fuerza), 0.4, "B")
    comp[12]["rafaga"] = (n, t, 0 if ESTRICTO["on"] else 3)


def _silencio(r, comp, meta, intocables, no_llenar=()):
    """Regla 1: la rejilla calla lo pedido (sacando lo suave o sumando clics de raíz en contratiempo)."""
    llenos = [p for p in range(16) if comp[p]]
    objetivo = round(16 * (1 - meta))
    while len(llenos) > objetivo + 1:
        quitar = [p for p in llenos if p not in intocables and comp[p]["v"] < 100]
        if not quitar:
            break
        p = r.choice(quitar)
        comp[p] = None
        llenos.remove(p)
    while len(llenos) < objetivo - 1:
        lugares = (0, 2, 4, 6, 8, 10) if ESTRICTO["on"] else CONTRA
        libres = [p for p in lugares if comp[p] is None and p not in intocables and p not in no_llenar and p < 12]
        if not libres:
            break
        p = r.choice(libres)
        comp[p] = _nota(R, _vel(r, p), 0.55, "A")
        llenos.append(p)


def _raiz(r, pasos, peso):
    """Regla 4: más de `peso` de las notas en la raíz (las de color que sobran vuelven a la raíz)."""
    ns = [n for n in pasos if n and not n["ancla"]]
    if not ns:
        return
    color = [n for n in ns if (n["g"] - R) % 7 != 0]
    sobran = len(color) - int(len(ns) * (1 - peso))
    for n in r.sample(color, max(0, sobran)):
        n["g"] = R + 7 * ((n["g"] - R) // 7) if n["g"] >= R else R


def notas(seed, ritmo="sincopado", rol="ambos", ancla="15", raiz=0.6, silencio=0.52, disparos=0.4, rafagas=0.6,
          tipo_rafaga="auto", caidas=0.5, largo=16, fase="evoluciona", filtro=True, respiros="auto", cortas=0.55,
          largas=0.5, variacion=0.5):
    """Pasos del lead: lista de largo*16 con None o {g, v, gate, d, slide, rafaga, rol, ancla}, y la curva de filtro."""
    r = random.Random(f"leadpsy:{seed}")
    largo = 32 if int(largo) >= 32 else 16
    ESTRICTO["on"] = ritmo == "straight"
    recto = ritmo in ("recto", "straight")
    cel = [1] + [r.random() < 0.6 for _ in range((r.choice([2, 4]) if recto else r.choice([3, 5])) - 1)]
    ancla_p = None if ancla == "sin" else int(ancla) - 1
    nota_ancla = _nota(R, 127, 0.5, "ancla")
    nota_ancla["ancla"] = True
    pasos, cc = [], []
    previa_frase, fase_previa = None, None
    for f in range(largo // 4):
        c0 = f * 4
        ph = _fase_de(c0, largo, fase)
        alto = {"presentacion": 0, "tension": 2, "maxima": 3}[ph]
        op = {"caidas": caidas, "largas": largas * {"presentacion": 0.6, "tension": 1.0, "maxima": 1.4}[ph],
              "variacion": variacion * {"presentacion": 0.6, "tension": 1.0, "maxima": 1.3}[ph]}
        nueva = _frase(r, cel, alto, op, recto)                  # se genera siempre (la seed avanza igual)
        if f > 0 and previa_frase is not None and r.random() >= 0.15 + 0.85 * variacion and ph == fase_previa:
            frase = [[dict(n) if n else None for n in comp] for comp in previa_frase]   # hipnosis: la frase se repite
        else:
            frase = nueva
        previa_frase = [[dict(n) if n else None for n in comp] for comp in frase]
        fase_previa = ph
        meta = {"presentacion": min(0.62, silencio + 0.08), "tension": silencio, "maxima": max(0.45, silencio - 0.07)}[ph]
        for i, comp in enumerate(frase):
            c = c0 + i
            intocables = set()
            if i % 2 == 1 and ancla_p is not None:
                _ancla(comp, ancla_p, nota_ancla)
                intocables.add(ancla_p)
            par = i % 2 == 1
            remate = i == 3 and (c % 8 == 7 or r.random() < rafagas)
            if par and (remate or (i == 1 and ph == "maxima" and r.random() < rafagas * 0.5)):
                _rafaga(r, comp, ancla_p, tipo_rafaga, (c % 16) / 15)
                intocables |= {12}
            if ph != "presentacion" and r.random() < disparos:   # un disparo de octava, aislado
                libres = [p for p in (3, 7, 11) if comp[p] is None and comp[p - 1] is None
                          and (p + 1 > 15 or comp[p + 1] is None) and p not in intocables]
                if libres:
                    p = r.choice(libres)
                    comp[p] = _nota(R + 7, 127, 0.4, "B")
                    intocables.add(p)
            _silencio(r, comp, meta, intocables)
            if c % 16 == 15:                                    # el corte del compás 16
                for p in range(8, 16):
                    comp[p] = None
                if r.random() < 0.4:
                    comp[14] = _nota(R + 7 + r.choice([0, 2]), 127, 0.4, "B")
            pasos += comp
            b16 = c % 16
            for p in range(16):
                if b16 == 15:                                   # el corte: el filtro cae con el vacío
                    cc.append(127 if p < 8 and ph == "maxima" else 44)
                elif ph == "maxima":                            # 9-15: abre de a poco hasta arriba
                    cc.append(round(66 + 61 * (((b16 - 8) * 16 + p) / (7 * 16 - 1))))
                else:
                    cc.append({"presentacion": 50, "tension": 60}[ph])
    if ritmo == "loco":
        pasos = _loco(r, pasos, cel, ancla_p, nota_ancla, largo, fase, largas)
    cuanto = CUANTO_RESPIRA.get(respiros, 0.3 if ritmo == "loco" else 0.0)   # auto: pocos en la locura (el silencio ya manda)
    huecos = _respirar(r, pasos, cuanto, ancla_p) if cuanto else set()
    for c in range(largo):                                    # regla 1 al final: el silencio pedido en cada compás
        if c % 16 == 15:
            continue
        b, ph = c * 16, _fase_de(c, largo, fase)
        meta = {"presentacion": min(0.62, silencio + 0.08), "tension": silencio, "maxima": max(0.45, silencio - 0.07)}[ph]
        comp = pasos[b:b + 16]
        fijas = {p for p, n in enumerate(comp) if n and (n["ancla"] or n["rafaga"] or (n["g"] >= R + 7 and n["v"] == 127))}
        ocupadas = {p + k for p, n in enumerate(comp) if n and n.get("d", 1) > 1 for k in range(n["d"] + 1)}
        _silencio(r, comp, meta, fijas | ocupadas, {i - b for i in huecos if b <= i < b + 16})
        pasos[b:b + 16] = comp
    _raiz(r, pasos, raiz)
    for i, n in enumerate(pasos):                              # regla 4: la octava solo como disparo aislado
        if n and n["g"] >= R + 7 and not n["rafaga"]:
            vecinas = [j for j in (i - 1, i + 1) if 0 <= j < len(pasos) and pasos[j]]
            if any(pasos[j]["ancla"] or pasos[j]["rafaga"] for j in vecinas) or n.get("d", 1) > 1:
                n["g"] = R + 6 if n["rol"] == "B" else R
            else:
                for j in vecinas:
                    pasos[j] = None
    previa, fin_previa = False, -9                           # nunca dos largas seguidas (pegadas): la segunda queda corta
    for i, n in enumerate(pasos):
        if not n:
            continue
        larga = n.get("d", 1) > 1 or n["gate"] >= 1.8
        if larga and (largas <= 0 or (previa and i - fin_previa <= 2)):
            n["d"], n["gate"], n["slide"] = 1, 0.55, False
            larga = False
        previa, fin_previa = larga, i + n.get("d", 1) - 1
    escala_gate = max(0.2, min(0.9, cortas)) / 0.3025           # las cortas duran `cortas` de la semicorchea (motor: gate 0.55)
    for n in pasos:
        if n and n["gate"] < 1.8:
            n["gate"] = round(n["gate"] * escala_gate, 3)
    if rol != "ambos":                                         # una sola voz de la conversación
        quien = "A" if rol == "pregunta" else "B"
        pasos = [n if n and (n["rol"] == quien or (n["ancla"] and quien == "B")) else None for n in pasos]
    for i, n in enumerate(pasos):                              # nada en el tiempo del bombo (la ráfaga arranca una fusa después)
        if n and i % 4 == 0 and not n["rafaga"] and not ESTRICTO["on"]:
            pasos[i] = None
    ESTRICTO["on"] = False
    return pasos, (cc if filtro else None)


def _loco(r, pasos, cel, ancla_p, nota_ancla, largo, fase, largas=0.5):
    """Locura: cada 2 compases otra sensación (sincopado, recto, medio tiempo, largas), con el ancla y el corte intactos."""
    plan = []
    for b in range(largo // 2):
        ph = _fase_de(b * 2, largo, fase)
        pesos = {"presentacion": {"sincopado": 3, "medio": 2, "largas": 2, "recto": 1},
                 "tension": {"sincopado": 3, "recto": 2, "medio": 2, "largas": 2},
                 "maxima": {"sincopado": 3, "recto": 3, "medio": 1, "largas": 1}}[ph]
        pesos["largas"] = pesos["largas"] * largas * 2
        if b == 0:
            pesos = {"sincopado": 1}
        if len(plan) >= 2 and plan[-1] == plan[-2]:
            pesos.pop(plan[-1], None)
        if plan and plan[-1] == "largas":
            pesos.pop("largas", None)                        # nunca dos bloques de largas seguidos
        pesos = {k: v for k, v in pesos.items() if v > 0} or {"sincopado": 1}
        plan.append(r.choices(list(pesos), list(pesos.values()))[0])
    for falta in [m for m in ("recto", "medio") + (("largas",) if largas > 0 else ()) if m not in plan]:
        libres = [b for b in range(1, len(plan)) if plan.count(plan[b]) > 1]
        if libres:
            plan[r.choice(libres)] = falta
    out = list(pasos)
    for b, modo in enumerate(plan):
        for c in (2 * b, 2 * b + 1):
            base = c * 16
            if modo == "recto":                               # corcheas parejas de raíz en contratiempo
                for p in range(8):
                    if p in (2, 6):
                        out[base + p] = _nota(R, r.randint(118, 127), 0.55, "A")
                    elif p in (3, 7):
                        out[base + p] = None
            elif modo == "medio":                             # la frase estirada al doble (fuera del bombo)
                orig = pasos[base:base + 8]
                nuevo = [None] * 16
                for k, n in enumerate(orig):
                    if n:
                        q = 2 * k + (1 if (2 * k) % 4 == 0 else 0)
                        if q < 16 and nuevo[q] is None:
                            nuevo[q] = dict(n)            # mismo largo: corcheas secas, no notas largas
                out[base:base + 16] = nuevo
            elif modo == "largas" and c % 2 == 1:             # largas: solo un compás de los dos, mezcladas con cortas
                nuevo = [None] * 16
                for t, d in r.choice([[(2, 3), (10, 2)], [(3, 2), (10, 3)], [(6, 3)], [(2, 2), (11, 2)]]):
                    nuevo[t] = _nota(R + r.choice([0, 1, 3, -1]) + 2, r.randint(110, 124), 1.8, "B", d)
                    if t + d < 16 and r.random() < 0.5:
                        nuevo[t]["slide"] = True
                        nuevo[t + d] = _nota(nuevo[t]["g"] - r.choice([2, 3]), r.randint(48, 60), 0.55, "B")
                for p in (1, 2, 3, 5, 6, 7, 9, 10, 11, 13, 14, 15):   # cortas entre medio (raíz y color, secas)
                    libre = nuevo[p] is None and not any(nuevo[q] and q + nuevo[q].get("d", 1) > p for q in range(max(0, p - 3), p))
                    if libre and r.random() < 0.55:
                        nuevo[p] = _nota(R if r.random() < 0.7 else _color(r), _vel(r, p), 0.55, "A")
                out[base:base + 16] = nuevo
            if c % 2 == 1 and ancla_p is not None:            # el faro no se mueve
                for q in range(ancla_p, 16):
                    out[base + q] = None
                out[base + ancla_p] = dict(nota_ancla)
            if c % 16 == 15:                                  # el corte del compás 16 se respeta
                for p in range(8, 16):
                    out[base + p] = None
    _notas_largas_sin_tapar(out)
    _loco.ultimo_plan = plan
    return out


def _notas_largas_sin_tapar(pasos):
    for i, n in enumerate(pasos):
        if n and n.get("d", 1) > 1:
            for k in range(1, n["d"]):
                if i + k < len(pasos) and pasos[i + k] and not pasos[i + k]["ancla"]:
                    pasos[i + k] = None


def _respirar(r, pasos, cuanto, ancla_p):
    """Respiros: la ráfaga termina en la raíz acentuada en un contratiempo y calla el resto de la mitad del compás."""
    huecos = set()
    for c in range(len(pasos) // 16):
        if c % 16 == 15 or r.random() >= cuanto * 0.6:
            continue
        b = c * 16
        if c % 2 == 0:                                         # en la pregunta: resuelve en el 2 «y» (paso 7) y calla el 3-4
            t, fin = b + 6, b + 16
        else:                                                  # en la respuesta: resuelve en el 3 «y» y calla hasta el ancla
            t, fin = b + 10, b + (ancla_p if ancla_p is not None else 16)
        for i in range(t + 1, fin):
            if pasos[i] and not pasos[i]["ancla"]:
                pasos[i] = None
            huecos.add(i)
        pasos[t] = _nota(R, r.randint(118, 126), 0.55, pasos[t]["rol"] if pasos[t] else ("A" if c % 2 == 0 else "B"))
    return huecos


def patron(seed, ritmo="sincopado", rol="ambos", ancla="15", raiz=0.6, silencio=0.52, disparos=0.4, rafagas=0.6,
           tipo_rafaga="auto", caidas=0.5, largo=16, fase="evoluciona", filtro=True, respiros="auto", cortas=0.55,
           largas=0.5, variacion=0.5):
    """El patrón para el motor (pasos libres de la posición y de la armonía, como los otros leads)."""
    pasos, cc = notas(seed, ritmo, rol, ancla, raiz, silencio, disparos, rafagas, tipo_rafaga, caidas, largo, fase, filtro, respiros, cortas, largas, variacion)
    res = []
    for i, n in enumerate(pasos):
        if not n:
            p = {"suena": False, "grado": 0, "acento": False, "slide": False, "octava": 0}
        else:
            p = {"suena": True, "libre": True, "grado": n["g"] % 7, "octava": n["g"] // 7, "acento": n["v"] >= 118,
                 "slide": n["slide"], "vel_mult": round(max(0.45, min(1.27, n["v"] / 100)), 2), "gate_mult": n["gate"]}
            if n.get("d", 1) > 1:
                p["sostener"] = n["d"]
            if n["rafaga"]:
                p["rafaga"] = list(n["rafaga"])
        if cc is not None and (i == 0 or cc[i] != cc[i - 1]):
            p["cc"] = cc[i]
        res.append(p)
    return res
