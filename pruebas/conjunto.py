"""Conjunto armónico (goa/conjunto.py): solo cambia el pad, y el viaje del bajo con los
papeles de cada secuencia.

  python3 -m pruebas.conjunto
"""

import copy
import sys
from collections import Counter

from goa.motor import REGISTRO_MELODICO
from goa import conjunto, forma
from goa.config import normalizar, secuencia_nueva
from goa.escalas import Tonalidad
from goa.pads import _cerca
from pruebas.huella_sonora import correr, ejemplo


def ok(cond, texto):
    print(("OK    " if cond else "FALLA ") + texto)
    return cond


def base(todos=True, **musica):
    c = ejemplo(todos)
    c["entrada"]["nota_maxima"] = 0
    c["musica"].update(musica)
    return c


def notas(cfg, ev, seccion, indice=None):
    m = cfg[seccion][indice] if indice is not None else cfg[seccion]
    lugar = (m["salida"], m["canal"] - 1)
    return [(t, n) for t, sal, tipo, ch, n, v in ev if (sal, ch) == lugar and tipo == "note_on" and v > 0]


def probar_solo_pad():
    bien = True
    def armar(pads_on):
        c = base(conjunto="solo_pad")
        c["pads"].update(activo=pads_on, progresion="i_bII_bIII_bII", cambia_cada=2)
        return normalizar(c)
    a, b = armar(True), armar(False)
    lugar = (a["pads"]["salida"], a["pads"]["canal"] - 1)
    ea = [e for e in correr(a, 16) if (e[1], e[3]) != lugar and e[2] in ("note_on", "note_off")]
    eb = [e for e in correr(b, 16) if (e[1], e[3]) != lugar and e[2] in ("note_on", "note_off")]
    distintos = [e for e in ea if e not in eb]
    bien &= ok(not distintos, f"solo cambia el pad: bajo, secuencias, diálogo, texturas y FX no se mueven con los pads "
               f"({len(ea)} notas; {len(distintos)} distintas)")
    pads = {t // 384 for t, n in notas(a, correr(a, 16), "pads")}
    bien &= ok(len(pads) >= 4, "y los pads sí cambian de acorde")
    c = base(conjunto="motores")
    c["pads"].update(activo=True, progresion="i_bII_bIII_bII", cambia_cada=2)
    d = normalizar(c)
    c2 = copy.deepcopy(c); c2["pads"]["activo"] = False
    d2 = normalizar(c2)
    ec = [e for e in correr(d, 16) if (e[1], e[3]) != lugar and e[2] == "note_on"]
    ed = [e for e in correr(d2, 16) if (e[1], e[3]) != lugar and e[2] == "note_on"]
    bien &= ok(any(e not in ed for e in ec), "(con «por motor», como antes, los otros sí siguen a los pads)")
    return bien


def viaje_cfg(voces, viaje="0 2 3 4", cada=1, pads="quintas", escala="frigio"):
    c = base(conjunto="viaje", viaje=viaje, viaje_cada=cada, viaje_pads=pads, voces=voces, escala=escala)
    c["pads"]["activo"] = True
    nueva = dict(secuencia_nueva(c["secuencia"][0]), seed="VIAJE-1", estilo="rolling", nombre="A")
    otra = dict(secuencia_nueva(c["secuencia"][1]), seed="VIAJE-2", estilo="galope", nombre="B")
    c["secuencia"] = [nueva, otra]
    c["dialogo"]["activo"] = False
    return normalizar(c)


def probar_viaje():
    bien = True
    t = Tonalidad("F", "frigio")
    grados = [0, 2, 3, 4]
    cfg = viaje_cfg("quinta:bajo:0:0;oncena:fijo:0:0")
    ev = correr(cfg, 8)
    # El bajo: la nota más tocada de cada compás es la raíz del camino.
    por_compas = {}
    for tt, n in notas(cfg, ev, "bajo"):
        por_compas.setdefault(tt // 96, Counter())[n % 12] += 1
    esperado = [t.nota(41, grados[k % 4], "escala") % 12 for k in range(8)]
    bien &= ok([por_compas[k].most_common(1)[0][0] for k in range(8)] == esperado,
               "el bajo recorre el camino, un acorde por compás (i, ♭III, iv, v)")
    # Los pads acompañan con quintas sobre cada raíz.
    pads = {}
    for tt, n in notas(cfg, ev, "pads"):
        pads.setdefault(tt // 96, set()).add(n % 12)
    bien &= ok(all(esperado[k] in pads.get(k, {esperado[k]}) for k in range(8)) and len({frozenset(v) for v in pads.values()}) >= 3,
               "los pads cambian con el bajo")
    # Secuencia A: su motivo entero desde la quinta del acorde; B fija en la tónica (oncena).
    from goa import generador
    pat_a = generador.generar("VIAJE-1", "rolling", 16, cfg["secuencia"][0]["pedal"])
    tocadas = {tt // 6: n for tt, n in notas(cfg, ev, "secuencia", 0)}
    iguales = movidas = 0
    for k, n in tocadas.items():
        p = pat_a[k % 16]
        raiz = _cerca(t.nota(41, grados[(k // 16) % 4], "escala") % 12, 41 + REGISTRO_MELODICO)   # cerca de la raíz, una octava arriba (registro de los leads)
        esperada = t.nota(raiz, p["grado"] + 4, "escala") + 12 * p.get("octava", 0)
        if n == esperada:
            iguales += 1
        elif k % 2 == 0 and abs(n - esperada) <= 3:
            movidas += 1
    bien &= ok(iguales + movidas == len(tocadas) and iguales >= 0.85 * len(tocadas),
               f"A toca su motivo desde la quinta de cada acorde ({iguales} iguales, {movidas} corridas por choque, de {len(tocadas)})")
    b = {}
    for tt, n in notas(cfg, ev, "secuencia", 1):
        b.setdefault(tt // 96, set()).add(n % 12)
    bien &= ok(len({frozenset(v) for v in b.values()}) <= 2, "B, fija, no cambia con el bajo")
    # Desfase: un tiempo tarde, el cambio de A llega 4 pasos después.
    cfg2 = viaje_cfg("quinta:bajo:4:0")
    ev2 = correr(cfg2, 4)
    a1 = {tt // 6: n for tt, n in notas(cfg, ev, "secuencia", 0)}
    a2 = {tt // 6: n for tt, n in notas(cfg2, ev2, "secuencia", 0)}
    bien &= ok(all(a2[k] == a1[k - 16] or k - 16 not in a1 for k in range(16, 20) if k in a2) and any(a2.get(k) != a1.get(k) for k in range(16, 20)),
               "con desfase, la voz llega un tiempo tarde al acorde nuevo")
    # Mitad: cambia cada 2 compases.
    cfg3 = viaje_cfg("quinta:mitad:0:0")
    a3 = {}
    for tt, n in notas(cfg3, correr(cfg3, 4), "secuencia", 0):
        a3.setdefault(tt // 96, []).append(n)
    bien &= ok(a3[0] == a3[1] and a3[2] != a3[1], "«la mitad» cambia de acorde cada 2 compases")
    # Mudos: el viaje sigue igual pero los pads no suenan.
    cfg4 = viaje_cfg("quinta:bajo:0:0", pads="mudos")
    ev4 = correr(cfg4, 4)
    bien &= ok(not notas(cfg4, ev4, "pads") and {tt // 6: n for tt, n in notas(cfg4, ev4, "secuencia", 0)}
               == {k: v for k, v in a1.items() if k < 64}, "pads mudos: no suenan y el viaje es el mismo")
    # Choques: en corchea ninguna nota de A queda a medio tono del acorde (salvo ♭2 sobre el bajo).
    malas = 0
    for k, n in tocadas.items():
        if k % 2:
            continue
        rb = t.nota(41, grados[(k // 16) % 4], "escala")
        clases = conjunto.estables(t, rb, (0, 4, 7)) | {rb % 12}   # lo que tocan los pads (sin quintas falsas)
        malas += any((n - c) % 12 in (1, 11) and not ((n - rb) % 12 == 1 and c == rb % 12) for c in clases)
    bien &= ok(malas == 0, "en las corcheas no hay choques de medio tono con el acorde ni el bajo")
    # Pads sin quintas falsas: en frigio dominante (♭VI y v) ningún acorde de los pads lleva
    # tritono ni quinta aumentada sobre su raíz, ni medio tono dentro del acorde.
    cfg5 = viaje_cfg("quinta:bajo:0:0", viaje="0 -1 -3 -2 -1 0 2 4", escala="frigio_dominante", pads="sus2")
    ev5 = correr(cfg5, 8)
    lugar = (cfg5["pads"]["salida"], cfg5["pads"]["canal"] - 1)
    sonando, malos = {}, 0
    tf = Tonalidad("F", "frigio_dominante")
    camino = [0, -1, -3, -2, -1, 0, 2, 4]
    muestras = iter(range(48, 8 * 96, 96))   # a mitad de cada compás (no en el cambio, donde se ligan)
    proxima = next(muestras)
    for tt, sal, tipo, ch, n, v in ev5 + [[10 ** 9, None, None, None, None, None]]:
        while proxima is not None and tt > proxima:
            raiz = tf.nota(41, camino[(proxima // 96) % 8], "escala") % 12
            suenan = sorted(sonando)
            malos += any((x - raiz) % 12 in (6, 8) for x in suenan) or any((b - a) % 12 in (1, 11) for i, a in enumerate(suenan) for b in suenan[i + 1:])
            proxima = next(muestras, None)
        if (sal, ch) != lugar:
            continue
        if tipo == "note_on" and v > 0:
            sonando[n] = tt
        else:
            sonando.pop(n, None)
    bien &= ok(malos == 0, "los pads del viaje no tocan quintas falsas ni medio tono (frigio dominante, con sus2)")
    a5 = {tt // 6: n for tt, n in notas(cfg5, ev5, "secuencia", 0)}
    tritonos = sum(1 for k, n in a5.items() if k % 4 == 0 and (n - tf.nota(41, camino[(k // 16) % 8], "escala")) % 12 == 6)
    bien &= ok(tritonos == 0, "en los tiempos, las secuencias no quedan a un tritono del bajo")
    return bien


def probar_contracanto():
    bien = True
    t = Tonalidad("F", "frigio")
    v = conjunto.Viaje({"viaje": "0 2 3 4", "viaje_cada": 1, "voces": "quinta:contra:0:0:0;decima:contra:0:0:0"})
    a = [v._ancla(0, k, t) for k in range(8)]
    b = [v._ancla(1, k, t) for k in range(8)]
    bien &= ok(a == [4, 4, 3, 4, 4, 4, 3, 4] and b[:4] == [9, 9, 7, 6],
               "contracanto quieto: el de la demo elegida (A Do–Do–Si♭–Do…, B baja mientras el bajo sube)")
    m = conjunto.Viaje({"viaje": "0 2 3 4", "viaje_cada": 1, "voces": "quinta:contra:0:0:1"})
    am = [m._ancla(0, k, t) for k in range(16)]
    bien &= ok(sum(1 for x, y in zip(am, am[1:]) if x != y) > sum(1 for x, y in zip(a, a[1:]) if x != y) and max(am) - min(am) <= 7,
               "contracanto melódico: se mueve más, sin alejarse más de una octava de su registro")
    estables = lambda r: {r % 7, (r + 2) % 7, (r + 4) % 7}   # noqa: E731
    bien &= ok(all(x % 7 in estables([0, 2, 3, 4][k % 4]) for k, x in enumerate(am)), "cada ancla es una nota del acorde del bajo")
    # En el motor: las notas de A cambian solo donde cambia su ancla.
    cfg = viaje_cfg("quinta:contra:0:0:0")
    por_compas = {}
    for tt, n in notas(cfg, correr(cfg, 8), "secuencia", 0):
        por_compas.setdefault(tt // 96, []).append(n)
    iguales = [por_compas[k] == por_compas[k + 1] for k in range(6)]
    esperado = [a[k] == a[k + 1] for k in range(6)]
    bien &= ok(iguales == esperado, "en el motor, la secuencia en contracanto sigue sus anclas (no las del bajo)")
    # Camino propio: cambia cada 2 compases con su camino aunque el bajo cambie cada compás.
    cfg2 = viaje_cfg("quinta:propio:0:0:0 1@2")
    pc = {}
    for tt, n in notas(cfg2, correr(cfg2, 6), "secuencia", 0):
        pc.setdefault(tt // 96, []).append(n)
    bien &= ok(pc[0] == pc[1] and pc[2] != pc[1] and pc[2] == pc[3], "camino propio: su progresión y su ritmo armónico")
    # Bajo cromático: la nota antes de cada cambio queda a un semitono de la raíz que viene.
    cfg3 = viaje_cfg("raiz:bajo:0:0", viaje="0 -2")
    cfg3["musica"]["viaje_cromatico"] = True
    cfg3["musica"]["viaje_cada"] = 2
    cfg3 = normalizar(cfg3)
    ev3 = notas(cfg3, correr(cfg3, 8), "bajo")
    raices = {k: t.nota(41, [0, -2][(k // 32) % 2], "escala") % 12 for k in range(8 * 16)}
    ultimas = [max(((tt, n) for tt, n in ev3 if (k + 1) * 192 - 48 <= tt < (k + 1) * 192), default=None) for k in range(3)]
    bien &= ok(all(u is not None and (u[1] - raices[(k + 1) * 32]) % 12 in (1, 11) for k, u in enumerate(ultimas)),
               "con acercamiento cromático, el bajo llega a cada acorde por semitono")
    return bien


def probar_presets_y_parte():
    bien = True
    for p in conjunto.PRESETS:
        c = base(conjunto="viaje", viaje=p["viaje"], viaje_cada=p["cada"], viaje_pads=p["pads"], voces=p["voces"], escala=p["escala"],
                 viaje_cromatico=bool(p.get("cromatico")))
        for k, sg in enumerate(p.get("sugeridos", [])):
            if k < len(c["secuencia"]):
                c["secuencia"][k].update(sg)
        c = normalizar(c)
        try:
            correr(c, 2)
        except Exception as e:  # noqa: BLE001
            bien &= ok(False, f"{p['nombre']}: {e}")
    bien &= ok(len(conjunto.PRESETS) >= 20, f"{len(conjunto.PRESETS)} presets de fábrica (Oscuro, Misterioso y Clásicos) suenan sin errores")
    # Una parte con su propio conjunto y el tema en «motores».
    c = normalizar(base())
    tema = dict(c["musica"])
    clima = dict(tema, conjunto="viaje", viaje="0 1 2 1", voces="quinta:bajo:0:0")
    c["armonia_tema"] = tema
    c["escena"] = [forma.escena_de(dict(c, musica=tema), "Intro"), forma.escena_de(dict(c, musica=clima), "Clímax")]
    c = normalizar(c)
    m0 = forma.mezclar(c, c["escena"][0])["musica"]
    m1 = forma.mezclar(c, c["escena"][1])["musica"]
    bien &= ok(m0["conjunto"] == "motores" and m1["conjunto"] == "viaje" and m1["viaje"] == "0 1 2 1",
               "cada parte guarda su conjunto (el intro sigue el del tema, el clímax tiene el suyo)")
    bien &= ok(conjunto.leer_viaje("0, 2 x 99") == [0, 2, 7] and conjunto.leer_voces("nada:raro:z:1")[0] == conjunto.Voz("raiz", "bajo", 0, True),
               "lo inválido se limpia")
    return bien


def main():
    bien = probar_solo_pad()
    bien &= probar_viaje()
    bien &= probar_contracanto()
    bien &= probar_presets_y_parte()
    print("\nTodo bien" if bien else "\nHAY FALLAS")
    sys.exit(0 if bien else 1)


if __name__ == "__main__":
    main()
