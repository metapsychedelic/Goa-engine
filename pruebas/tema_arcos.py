"""Yantra 2: el tema por arcos, la anti-repetición y las entradas con apoyo de la MC-101.

  python3 -m pruebas.tema_arcos            desde la carpeta goa-engine
"""
import copy
import json

from goa import arcos, forma, formacion
from goa.config import normalizar
from goa.motor import Motor

from .dialogo import ok
from .huella_sonora import ejemplo

TIPOS16 = ["intro", "intro_bombo", "groove", "groove", "build", "break", "rise", "climax", "bajada",
           "groove", "build", "break", "rise", "climax", "climax", "outro"]


def tema():
    cfg = normalizar(ejemplo(True))
    cfg["parte"] = [{"nombre": f"P{i + 1} {t}", "compases": 8 if t == "rise" else 16, "escena": -1, "energia": 0.5,
                     "energia_fin": 0.5, "entrada": "suave", "tipo": t} for i, t in enumerate(TIPOS16)]
    for s in cfg["secuencia"][:3]:
        s["activa"] = True
    cfg["bajo"]["activo"] = True
    return normalizar(cfg)


def suena(c, rol, roles):
    for mid, r in roles.items():
        if r == rol:
            return c["secuencia"][int(mid[3:])]["activa"] if mid.startswith("sec") else c[mid]["activo"]
    return None


if __name__ == "__main__":
    todo = True
    base = tema()
    print("Arcos")
    ts = arcos.tipos(base["parte"])
    lista = arcos.arcos(ts)
    todo &= ok(len(lista) == 2 and lista[0][-1] == 8 and lista[1][-1] == 15, f"dos arcos: {lista}")
    motores = arcos.motores_activos(base)
    cfg, roles, nombre, _, _ = formacion.armar(base, "ARCO-1", motores)
    plan, _, _ = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", semitono=True)
    todo &= ok(len(plan) == 16 and all(c is not None for c, _ in plan), f"{nombre}: una configuración por parte")
    brk = plan[5][0]
    todo &= ok(not suena(brk, "bajo", roles) and (suena(brk, "pulso", roles) in (None, False)), "el break va sin bajo ni pulso")
    cl = plan[7][0]
    todo &= ok(all(suena(cl, r, roles) in (True, None) for r in ("lead", "bajo", "climax")), "en el clímax suenan el lead, el gancho y el bajo")
    print("\nComposición (COMPOSICION.md)")
    ids = lambda c: [m for m in roles if (c["secuencia"][int(m[3:])]["activa"] if m.startswith("sec") else c[m]["activo"])]
    todo &= ok(all(not formacion.compartidos(c, roles, ids(c)) for c, _ in plan), "nunca dos voces por el mismo sinte")
    todo &= ok(all(sum(1 for m in ids(c) if roles[m] in arcos.MELODICAS) <= arcos.MAX_LINEAS[ts[k]] for k, (c, _) in enumerate(plan)),
               "líneas melódicas a la vez dentro del máximo de cada tipo")
    def octavas(c):
        o = [c["secuencia"][int(m[3:])]["octava"] for m in ids(c) if m.startswith("sec") and roles[m] != "pulso"]
        return len(o) == len(set(o))
    todo &= ok(all(octavas(c) for c, _ in plan), "registros separados (dos voces no comparten octava)")
    arco_de = {k: a for a, idx in enumerate(lista) for k in idx}
    def callan(k, c):
        orden = arcos.prioridad(ts[k], arco_de[k])
        secs = sorted((m for m in ids(c) if m.startswith("sec")), key=lambda m: orden.index(roles[m]))
        if not secs:
            return True
        p0 = c["secuencia"][int(secs[0][3:])]
        minimo = 0.5 if ts[k] in ("climax", "rise") else 0.8   # en el clímax y el rise ceden en los acentos
        return all(c["secuencia"][int(m[3:])]["complementar"] >= minimo or
                   p0["turno"] in [a for a, _ in arcos.TURNOS] for m in secs[1:])
    plan_m, _, _ = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", True, "", {"arco2": "motivo"})
    todo &= ok(all(callan(k, c) for k, (c, _) in enumerate(plan_m)),
               "pregunta y respuesta: la respuesta contesta en su turno (compás a compás, A A A B o de a 2) o calla donde ataca la protagonista")
    todo &= ok(plan[2][0]["secuencia"] != plan[10][0]["secuencia"], "el 2.º arco no repite al 1.º (otro orden y relevo)")
    t13, t14 = plan[13][0]["musica"]["tonica"], plan[14][0]["musica"]["tonica"]
    todo &= ok(t13 != t14, f"el último clímax sube un semitono ({t13} → {t14})")
    todo &= ok(all(s["swing"] == 0 and not s["tresillo"] for c, _ in plan for s in c["secuencia"] if s.get("activa")), "todo en la rejilla")
    sin = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", semitono=False)[0]
    todo &= ok(sin[14][0]["musica"]["tonica"] == t13, "sin semitono, el tono no cambia")

    cuantas = lambda c: sum(1 for m in roles if suena(c, roles[m], roles))
    def voces(c):
        return {m for m in roles if (c["secuencia"][int(m[3:])]["activa"] if m.startswith("sec") else c[m]["activo"])}
    n = [len(voces(c)) for c, _ in plan]
    todo &= ok(n[0] < n[2] < n[7] and n[5] < n[4], f"las voces entran y salen: {n}")
    todo &= ok("bajo" not in voces(plan[0][0]) and "bajo" not in voces(plan[6][0]) and "bajo" in voces(plan[7][0]), "sin bajo en la intro ni en el rise; vuelve en el clímax")
    todo &= ok(n[15] < n[14] and n[8] < n[7], "la bajada y el outro sacan voces")
    for clave in formacion.FORMACIONES:
        _, _, nom, _, _ = formacion.armar(base, "ARCO-1", motores, clave)
        todo &= ok(nom == formacion.FORMACIONES[clave]["nombre"], f"estilo elegido: {nom}")
    print("\nEl 2.º arco, otro tema")
    pt, tt, lt = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", False, "")
    est = lambda c: [(x["estilo"], x["figura"], x["seed"]) for x in c["secuencia"]]
    todo &= ok(est(pt[lt[1][0]][0]) != est(pt[lt[0][2]][0]) and "otro tema" in pt[lt[1][0]][1], "por defecto el 2.º arco es otro tema (otras figuras y seeds)")
    todo &= ok(len({c["bajo"]["estilo"] for c, _ in pt}) == 1 and len({c["musica"]["tonica"] for c, _ in pt}) == 1, "con el mismo bajo y el mismo tono")
    ids_t = lambda c: [m for m in roles if (c["secuencia"][int(m[3:])]["activa"] if m.startswith("sec") else c[m]["activo"])]
    todo &= ok(all(not formacion.compartidos(c, roles, ids_t(c)) for c, _ in pt), "y sigue sin dos voces por el mismo sinte")
    print("\nCanto (melodía de notas largas, rol elegido a mano)")
    cc_, rc_, _, _, _ = formacion.armar(base, "ARCO-1", motores, "goa", {"sec1": "canto"})
    sc_ = cc_["secuencia"][1]
    todo &= ok(rc_.get("sec1") == "canto" and sc_["pulso"] == 4 and sc_["largas"] == 1.0 and sc_["gate"] >= 0.9,
               "el rol elegido se respeta: melodía a ¼ de tiempo, notas largas y ligadas")
    pc_, tc_, _ = arcos.evolucion_arcos(cc_, rc_, base["parte"], "ARCO-1", False, "goa", {"roles": {"sec1": "canto"}, "arco2": "motivo"})
    suena_c = [pc_[k][0]["secuencia"][1]["activa"] for k in range(len(pc_))]
    todo &= ok(suena_c[tc_.index("break")] and not suena_c[tc_.index("bajada")] and not suena_c[tc_.index("outro")],
               "canta sola en el break; no suena en la bajada ni en el outro")
    print("\nVariedad y giros")
    sec_seeds = lambda c: [x["seed"] for x in c["secuencia"]]
    p2, _, l2 = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", False, "", {"arco2": "motivo_tono", "tono2": 5, "giros": "no", "bajo": "fijo"})
    todo &= ok(sec_seeds(p2[9][0]) != sec_seeds(p2[2][0]) and p2[9][0]["musica"]["tonica"] != p2[2][0]["musica"]["tonica"],
               f"el 2.º arco cambia de motivo y de tono ({p2[2][0]['musica']['tonica']} → {p2[9][0]['musica']['tonica']})")
    p3, _, _ = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", False, "", {"arco2": "igual", "giros": "no", "bajo": "fijo"})
    todo &= ok(sec_seeds(p3[9][0]) == sec_seeds(p3[2][0]), "con «igual», el 2.º arco usa el mismo motivo")
    p4, _, _ = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", False, "", {"bajo": "parte", "bajo_estilos": ["offbeat", "tresillo", "galope"], "giros": "no"})
    bajos = [c["bajo"]["estilo"] for c, _ in p4 if c["bajo"]["activo"]]
    todo &= ok(set(bajos) <= {"offbeat", "tresillo", "galope"} and len(set(bajos)) >= 2, f"bajo por parte con los estilos marcados: {bajos}")
    tre = [k for k, (c, _) in enumerate(p4) if c["bajo"]["activo"] and c["bajo"]["estilo"] == "tresillo"]
    todo &= ok(len(tre) <= len(l2) and all(arcos.tipos(base["parte"])[k] in arcos.TRESILLO_EN for k in tre),
               f"tresillo restringido: una parte tranquila por arco (partes {[k + 1 for k in tre]})")
    pd, _, _ = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", False, "")
    todo &= ok(not any("giro:" in t for _, t in pd) and len({c["bajo"]["estilo"] for c, _ in pd}) == 1,
               f"por defecto: sin giros y el bajo fijo en todo el tema ({pd[0][0]['bajo']['estilo']})")
    todo &= ok(all(c["bajo"]["estilo"] == "galope" for c, _ in p4 if c["bajo"]["activo"] and _ and "clímax" in _), "en el clímax, el bajo más fuerte de los marcados")
    for g in ("pocos", "muchos"):
        p5, _, l5 = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", False, "", {"giros": g, "giros_tipos": list(arcos.GIROS)})
        con = [k for k, (c, t) in enumerate(p5) if "giro:" in t]
        todo &= ok(all(any(k in idx for k in con) for idx in l5), f"giros {g}: {len(con)}, al menos uno por arco (partes {[k + 1 for k in con]})")
        todo &= ok(all(s["swing"] == 0 and not s["tresillo"] for c, _ in p5 for s in c["secuencia"]), "los giros no salen de la rejilla")
    p6, _, _ = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", False, "", {"giros": "no", "bajo": "fijo", "arco2": "igual"})
    todo &= ok(not any("giro:" in t for _, t in p6), "sin giros cuando se apagan")
    print("\nQue suene escrito (ejemplo B: frases y entradas)")
    pe, tse, _ = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", False, "")
    ex = [c.get("_parte", {}) for c, _ in pe]
    todo &= ok(all(ex[k]["tension"] == (tse[k] == "rise" and tse[k + 1] == "climax") for k in range(len(ex) - 1)), "tensión solo en el rise antes del clímax")
    todo &= ok(all(ex[k]["resolver"] for k in range(len(ex) - 1) if not ex[k]["tension"]) and not ex[-1]["resolver"], "las demás partes resuelven antes del cambio")
    todo &= ok(all(c["secuencia"][int(m[3:])]["frase"] == 4 for c, _ in pe for m in roles if m.startswith("sec") and roles[m] in ("lead", "contra")), "frases de 4 compases con remate")
    todo &= ok(all(c["bajo"]["calla_antes"] == (8 if tse[k + 1] == "climax" else 4) for k, (c, _) in enumerate(pe[:-1]) if c["bajo"]["activo"]), "el bajo calla antes de cada cambio (8 antes del clímax)")
    # el motor: un tema de 2 partes de 2 compases
    from goa.escalas import nombre_a_clase
    c2 = copy.deepcopy(base)
    a = forma.escena_de(normalizar(dict(c2, secuencia=[dict(x, activa=(i == 0)) for i, x in enumerate(c2["secuencia"])])), "uno")
    b2 = forma.escena_de(normalizar(dict(c2, secuencia=[dict(x, activa=True) for x in c2["secuencia"]])), "dos")
    c2["escena"] = [a, b2]
    c2["parte"] = [dict(base["parte"][0], compases=2, escena=0, resolver=True), dict(base["parte"][1], compases=2, escena=1, anticipa=True)]
    c2["cancion"]["activa"] = True
    c2 = normalizar(c2)
    notas = []
    m2 = Motor(dict(c2, entrada=dict(c2["entrada"], nota_maxima=0)), lambda sal, tipo, canal, n, v: notas.append((m2.tick, sal, canal, n, v)) if tipo == "note_on" and v > 0 else None)
    m2.start(); m2.conductor.cancion = {"origen": 1, "lanzada": None, "loop": None}
    for tick in range(4 * 96):
        m2.reloj()
        if tick % 96 == 1:
            for cc in sorted(m2.disparos):
                if m2.disparos[cc].raiz is None:
                    m2.nota_on(cc, 41)
    m2.stop()
    sB = (c2["secuencia"][1]["salida"], c2["secuencia"][1]["canal"] - 1)
    sA = (c2["secuencia"][0]["salida"], c2["secuencia"][0]["canal"] - 1)
    ult = 96 * 2   # último compás de la parte 1
    anti = [x for x in notas if x[0] == ult + 11 * 6 and x[4] == 64]
    todo &= ok(len(anti) == 1 and (anti[0][1], anti[0][2]) == sB, "la voz que entra anticipa una sola nota suave en el paso 11")
    fin_a = [x for x in notas if (x[1], x[2]) == sA and ult + 48 <= x[0] < ult + 96]
    ton = nombre_a_clase(c2["musica"]["tonica"])
    todo &= ok(fin_a and fin_a[-1][3] % 12 == ton, "la frase resuelve en la tónica antes del cambio")
    print("\nDentro de la parte (cambios a mitad de escena)")
    c3 = copy.deepcopy(base)
    for mm in ("dialogo", "fx", "texturas"):
        c3[mm]["activo"] = False   # el diálogo toca por los mismos sintes: aquí solo las secuencias
    todas_on = forma.escena_de(normalizar(dict(c3, secuencia=[dict(x, activa=True) for x in c3["secuencia"]])), "todo")
    c3["escena"] = [todas_on]
    import json as _json
    n3 = len(c3["secuencia"])
    c3["parte"] = [dict(base["parte"][0], compases=4, escena=0, anticipa=True,
                        cambios=_json.dumps([{"desde": 0, "hasta": 2, "datos": {"secuencia": [{} if i != 1 else {"activa": False} for i in range(n3)]}}]))]
    c3["cancion"]["activa"] = True
    c3 = normalizar(c3)
    notas3 = []
    m3 = Motor(dict(c3, entrada=dict(c3["entrada"], nota_maxima=0)), lambda sal, tipo, canal, n, v: notas3.append((m3.tick, sal, canal, n, v)) if tipo == "note_on" and v > 0 else None)
    m3.start(); m3.conductor.cancion = {"origen": 1, "lanzada": None, "loop": None}
    for tick in range(5 * 96):
        m3.reloj()
        if tick % 96 == 1:
            for cc in sorted(m3.disparos):
                if m3.disparos[cc].raiz is None:
                    m3.nota_on(cc, 41)
    m3.stop()
    sB3 = (c3["secuencia"][1]["salida"], c3["secuencia"][1]["canal"] - 1)
    de_b = [(x[0] - 96) // 96 for x in notas3 if (x[1], x[2]) == sB3 and x[4] != 64 and x[0] >= 96]
    todo &= ok(de_b and min(de_b) >= 2, f"B calla en los compases 1 y 2 y entra en el 3 (compases con B: {sorted(set(x + 1 for x in de_b))})")
    anti3 = [x for x in notas3 if (x[1], x[2]) == sB3 and x[4] == 64 and x[0] == 96 + 96 + 11 * 6]
    todo &= ok(len(anti3) == 1, "y anticipa una nota suave en el paso 11 del compás 2")
    pl, tsl, _ = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", False, "")
    con = [k for k, (c, _) in enumerate(pl) if c.get("_parte", {}).get("cambios")]
    todo &= ok(any(tsl[k] in ("groove", "build") for k in con), f"el dado arma cambios dentro de las partes ({len(con)} partes)")
    print("\nEl dado pasa el filtro de partes parecidas")
    for est, sd in (("goa", "4711"), ("fullon", "2208"), ("acido", "303")):
        cf, rl, nm, _, _ = formacion.armar(base, sd, motores, est)
        pf, tf, _ = arcos.evolucion_arcos(cf, rl, base["parte"], sd, True, est)
        c4 = copy.deepcopy(base)
        c4["escena"] = [forma.escena_de({k: v for k, v in c.items() if k != "_parte"}, f"P{j + 1}") for j, (c, _) in enumerate(pf)]
        c4["parte"] = [dict(base["parte"][j], escena=j) for j in range(len(pf))]
        todo &= ok(not arcos.parecidas(normalizar(c4)), f"{nm} {sd}: ninguna parte se parece a otra (≥ 88 %)")
    print("\nAnti-repetición")
    c2 = copy.deepcopy(base)
    c2["escena"] = [forma.escena_de(c, f"E{j}") for j, (c, _) in enumerate(plan)]
    for j, p in enumerate(c2["parte"]):
        p["escena"] = j
    c2["escena"][10] = dict(c2["escena"][3])   # la parte 11 igual a la 4
    par = arcos.parecidas(c2)
    todo &= ok(any(a == 3 and b == 10 for a, b, _ in par), f"detecta las partes 4 y 11 iguales ({par[:4]})")
    cfg11 = forma.mezclar(c2, c2["escena"][10])
    nueva, texto = arcos.variar(cfg11, "V1")
    h0, h1 = arcos.huella(forma.foto(cfg11)), arcos.huella(forma.foto(nueva))
    todo &= ok(h0 != h1 and len(h0 & h1) / len(h0 | h1) < 0.88, f"variar la aleja: {texto}")

    print("\nEntradas con apoyo (kit de la MC-101)")
    c3 = copy.deepcopy(base)
    c3["kit"]["activo"] = True
    c3["cancion"]["activa"] = True
    c3["parte"][7]["apoyo"] = "redoble_crash"   # clímax
    c3["parte"][5]["apoyo"] = "reverso"         # break
    c3["parte"][1]["apoyo"] = "auto"
    c3 = normalizar(c3)
    m = Motor(c3, lambda *a: None)
    m.conductor.cancion = {"origen": 0, "lanzada": None, "loop": None}
    inicio = lambda k: forma.inicio_parte(c3["parte"], k) * 16
    pedidos = {p: m._apoyos_pedidos(p) for p in range(inicio(8))}
    ini7 = inicio(7)
    todo &= ok([k for k, _ in pedidos[ini7]] == ["nota_crash"], "crash en el uno del clímax")
    red = [p for p in range(ini7 - 4, ini7) if any(k == "nota_redoble" for k, _ in pedidos[p])]
    fuerzas = [x for p in red for k, x in pedidos[p] if k == "nota_redoble"]
    todo &= ok(red == list(range(ini7 - 4, ini7)) and fuerzas == sorted(fuerzas), "redoble en los 4 pasos de antes, creciendo")
    rev = [p for p, v in pedidos.items() if any(k == "nota_reverso" for k, _ in v)]
    todo &= ok(rev == [inicio(5) - 16], "el crash al revés empieza 16 pasos antes del break")
    todo &= ok([k for k, _ in pedidos[inicio(1)]] == ["nota_crash"], "auto: crash al entrar")
    salidas = []
    m.enviar = lambda *a: salidas.append(a)
    m._paso_apoyo(ini7)
    todo &= ok(salidas and salidas[0][1] == "note_on" and salidas[0][2] == c3["kit"]["canal"] - 1 and salidas[0][3] == c3["kit"]["nota_crash"],
               "manda la nota del crash por el canal del kit")
    c4 = copy.deepcopy(c3); c4["kit"]["activo"] = False
    m4 = Motor(normalizar(c4), lambda *a: None); m4.conductor.cancion = {"origen": 0, "lanzada": None, "loop": None}
    todo &= ok(not any(m4._apoyos_pedidos(p) for p in range(inicio(8))), "con el kit apagado no suena nada (huella intacta)")
    print("\nTurnos de pregunta y respuesta que cambian de parte en parte")
    en = Motor._en_su_turno
    todo &= ok([en("frase", x) for x in range(8)] == [True, True, True, False] * 2 and [en("remate", x) for x in range(4)] == [False, False, False, True],
               "A A A B: la pregunta 3 compases y la respuesta remata el 4.º")
    todo &= ok([en("dos", x) for x in range(4)] == [True, True, False, False] and [en("impares", x) for x in range(2)] == [True, False],
               "de a 2 compases y compás a compás")
    seguidos = [k for k in range(1, len(plan)) if ts[k] == ts[k - 1] == "groove"]
    turno_de = lambda c: sorted(x["turno"] for x in c["secuencia"] if x["activa"] and x["turno"])
    todo &= ok(all(turno_de(plan[k][0]) != turno_de(plan[k - 1][0]) for k in seguidos if turno_de(plan[k][0])),
               "dos grooves seguidos no reparten los turnos igual")
    print("\nLo que haces a mano en una parte (el dado lo respeta)")
    # «Intro bombo» sin tipo: se deduce intro con bombo (entra el bajo), no intro sin ritmo
    pi = [{"nombre": "Intro", "energia": 0.2}, {"nombre": "Intro bombo", "energia": 0.35}, {"nombre": "Groove", "energia": 0.6},
          {"nombre": "Break", "energia": 0.3}, {"nombre": "Rise", "energia": 0.7, "compases": 8}, {"nombre": "Clímax", "energia": 1.0}]
    todo &= ok(arcos.tipos(pi)[:2] == ["intro", "intro_bombo"], f"«Intro bombo» es intro con bombo: {arcos.tipos(pi)}")
    b5 = tema()
    b5["parte"][1].update(tipo="", nombre="Intro bombo", energia=0.2)
    mot = arcos.motores_activos(b5)
    c5, r5, _, _, _ = formacion.armar(b5, "MANO-1", mot)
    plan5, ts5, _ = arcos.evolucion_arcos(c5, r5, b5["parte"], "MANO-1")
    todo &= ok(ts5[1] == "intro_bombo" and plan5[1][0]["bajo"]["activo"], "en la intro con bombo suena el bajo")
    todo &= ok(not plan5[5][0]["bajo"]["activo"], "el break, por regla, sin bajo")
    # el usuario prende el bajo en el break y apaga una secuencia en el clímax: se anota y se respeta
    b6 = copy.deepcopy(b5)
    b6["escena"] = [arcos.escena_para(c, b6["parte"][k]["nombre"], 0.5) for k, (c, _) in enumerate(plan5)]
    for k, (c, _) in enumerate(plan5):
        b6["parte"][k]["escena"] = k
        b6["parte"][k]["dado_voces"] = json.dumps(arcos.voces_de(c))
    sec_cl = next(m for m in r5 if m.startswith("sec") and plan5[7][0]["secuencia"][int(m[3:])]["activa"])
    for k, cambia in ((5, lambda d: d["bajo"].update(activo=True)),
                      (7, lambda d: d["secuencia"][int(sec_cl[3:])].update(activa=False))):
        d = json.loads(b6["escena"][k]["datos"]) if isinstance(b6["escena"][k]["datos"], str) else b6["escena"][k]["datos"]
        cambia(d)
        b6["escena"][k]["datos"] = json.dumps(d)
    b6 = normalizar(b6)
    todo &= ok(arcos.recordar_lo_tuyo(b6) == 2, f"se anotan los 2 cambios a mano: {b6['parte'][5]['a_mano']} · {b6['parte'][7]['a_mano']}")
    for sd in ("MANO-2", "MANO-3"):
        c6, r6, _, _, _ = formacion.armar(b6, sd, mot)
        plan6, _, _ = arcos.evolucion_arcos(c6, r6, b6["parte"], sd)
        todo &= ok(plan6[5][0]["bajo"]["activo"], f"otra seed ({sd}): el bajo sigue en el break")
        todo &= ok(not plan6[7][0]["secuencia"][int(sec_cl[3:])]["activa"], f"otra seed ({sd}): la secuencia apagada sigue apagada en el clímax")
        todo &= ok(not plan6[3][0]["bajo"]["activo"] or ts5[3] != "break", "las demás partes siguen las reglas")
    b6["parte"][5]["a_mano"] = ""
    c7, r7, _, _, _ = formacion.armar(b6, "MANO-2", mot)
    todo &= ok(not arcos.evolucion_arcos(c7, r7, b6["parte"], "MANO-2")[0][5][0]["bajo"]["activo"], "«Que decida el dado»: el break vuelve a ir sin bajo")
    print("\nTODO BIEN" if todo else "\nHAY FALLAS")
