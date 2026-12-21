"""Identidad chillgressive del compositor: espacio, groove y motivos cantables.

Los IDs de escena se conservan para que los editores, presets y regeneración
selectiva sigan utilizando el mismo contrato. El bajo y las baterías son
motores nativos; las voces principales usan frases originales en grados.
"""
import random

# nombre, energía, bajo, armonía, beat, progresión, duración de acorde
ESCENAS = {
    "portal": ("Bruma", .12, "none", "solo_pad", "sin_bombo", "i_bVI_bVII_v", 8),
    "entrada": ("Corriente", .32, "offbeat", "pad_guia", "intro_bombo", "pedal_iv", 8),
    "trenza": ("Órbita", .46, "chillgressive", "pad_guia", "chillgressive", "i_bVI_bVII_v", 8),
    "mantra": ("Ascenso líquido", .62, "chillgressive", "pad_guia", "chillgressive", "i_IV_i_bVII", 8),
    "pico1": ("Horizonte abierto", .78, "chillgressive", "pad_guia", "chillgressive", "i_bVI_bVII_v", 4),
    "descenso": ("Contracorriente", .43, "offbeat", "pad_guia", "chillgressive", "pedal_iv", 8),
    "vacio": ("Suspensión", .16, "none", "solo_pad", "sin_bombo", "i_bVI_iv_v", 8),
    "retorno": ("Segundo pulso", .36, "offbeat", "pad_guia", "intro_bombo", "pedal_iv", 8),
    "contraluz": ("Luz refractada", .51, "chillgressive", "pad_guia", "chillgressive", "i_IV_i_bVII", 8),
    "memoria": ("Marea creciente", .67, "chillgressive", "pad_guia", "chillgressive", "i_bVI_bVII_v", 8),
    "pico2": ("Expansión", .88, "chillgressive", "pad_guia", "chillgressive", "i_bVI_iv_v", 4),
    "fragmentos": ("Eco del viaje", .55, "chillgressive", "pad_guia", "chillgressive", "i_bVI_bVII_v", 8),
    "disolucion": ("Desvanecer", .33, "offbeat", "pad_guia", "minimal", "pedal_iv", 8),
    "salida": ("Orilla", .17, "offbeat", "solo_pad", "intro_bombo", "i_v", 8),
}

# El peso de los descansos y el groove es mayor que en un tema Goa.
PESOS = (24, 16, 24, 16, 24, 16, 24, 16, 24, 16, 32, 16, 16, 16)
PERFILES = (
    ("rolling", "auto", 0, .48, .48, 0, 1),
    ("euclidiano", "auto", 0, .38, .64, 1, 1),
    ("arpegio3", "auto", 0, .42, .56, 1, 2),
    ("psytrance", "melodia", 0, .48, .77, 1, 2),
    ("acido", "auto", 0, .43, .45, 0, 1),
    ("psytrance", "espacio", 0, .33, .80, 1, 2),
    ("psytrance", "puntillo", 0, .30, .36, 1, 1),
    ("clasico", "ciclo", 5, .40, .58, 1, 1),
)

PAGINAS = {
    "portal": (("arp",), ("eco",)),
    "entrada": (("pulso",), ("pulso", "stabs")),
    "trenza": (("pulso", "contra"), ("pulso", "arp")),
    "mantra": (("pulso", "arp"), ("pulso", "lead")),
    "pico1": (("pulso", "lead"), ("arp", "eco"), ("pulso", "lead", "contra"), ("pulso", "eco")),
    "descenso": (("pulso", "eco"), ("pulso",)),
    "vacio": (("eco",), ("eco",), ("arp",), ("lead",)),
    "retorno": (("pulso",), ("pulso", "stabs")),
    "contraluz": (("pulso", "acido"), ("pulso", "arp")),
    "memoria": (("pulso", "contra"), ("pulso", "lead")),
    "pico2": (("pulso", "lead", "arp"), ("pulso", "eco"), ("pulso", "lead", "acido"), ("arp", "eco")),
    "fragmentos": (("pulso", "eco"), ("pulso", "contra")),
    "disolucion": (("pulso", "stabs"), ("pulso",)),
    "salida": (("arp",), ("eco",), ("eco",)),
}
FAMILIAS = {
    "contra": ("pedal", "espacio", "puntillo"),
    "arp": ("arpegio", "acordes", "ciclo"),
    "acido": ("acido", "riff"),
    "eco": ("espacio", "melodia"),
    "stabs": ("puntillo", "espacio"),
    "espiral": ("ciclo", "arpegio"),
}
PROGRESIONES = ("i_bVI_bVII_v", "i_IV_i_bVII", "i_bVI_iv_v", "pedal_iv", "i_v")


def ventanas(sid, largo, complejidad, seed):
    """Relevos cada 4c, no un incremento de voces con cada subida."""
    rng = random.Random(seed + "/orquestacion")
    paginas = PAGINAS[sid]
    res = []
    for i in range(largo // 4):
        vs = list(paginas[i % len(paginas)])
        if "contra" in vs and rng.random() < .4:
            vs[vs.index("contra")] = "espiral"
        if complejidad < 40 and len(vs) > 2:
            vs = vs[:2]
        res.append(vs)
    return res


def motivos(seed):
    rng = random.Random(seed + "/chillgressive")
    a = (0, rng.choice((2, 3, 4)), rng.choice((4, 5, 6)), rng.choice((1, 2, 3)))
    b = (a[1], a[2], rng.choice((2, 3, 5)), 0)
    pregunta = rng.choice(((2, 8, 14), (0, 6, 12), (2, 6, 12)))
    respuesta = rng.choice(((0, 10), (4, 12), (2, 10)))
    return dict(A=list(a), B=list(b), pregunta=list(pregunta), respuesta=list(respuesta))


def componer(plan, notas, protegida):
    """Frases lead/eco: el mismo motivo vuelve transformado, con aire entre notas.

    No escribe donde no hay rol autorizado. Los overrides individuales y la
    voz de biblioteca siguen siendo responsabilidad del generador original.
    """
    from .escalas import Tonalidad
    from .estudio import raices_de
    o = plan["opciones"]
    if o["raga"]:
        return
    m = plan["motivos_chillgressive"]
    ton = Tonalidad(o["tonica"], o["escala"])
    for sec in plan["secciones"]:
        sid, inicio, largo = sec["id"], sec["desde"], sec["compases"]
        if sid == "portal" and plan.get("obertura"):
            continue
        raices = [0]*largo if sec["armonia"]=="solo_pad" else raices_de(dict(sec,modo=sec["armonia"]),largo)
        for pid, rol in plan["roles"].items():
            if rol not in ("lead", "eco"):
                continue
            manual=o["secciones"].get(sid,{}).get("voces",{}).get(rol,{})
            if protegida(plan,sec,rol) and (not manual.get("seed") or manual.get("familia") not in (None,"","auto") or rol==plan.get("voz_biblioteca")):
                continue
            motivo=motivos(manual["seed"]) if manual.get("seed") else m
            if o["reparto"] is not None and pid not in o["reparto"]:
                continue
            notas[pid] = [n for n in notas.get(pid, []) if not inicio*96 <= n[0] < (inicio+largo)*96]
            # La semilla de escena varía la respuesta, sin reemplazar el motivo madre.
            giro = random.Random(sec["seed"] + "/" + rol).choice((-1, 0, 1))
            for b in range(largo):
                if rol not in sec["ventanas"][b//4]:
                    continue
                local = b%4
                if rol=="eco" and local in (0,2):
                    continue
                if rol=="lead" and local==3:
                    continue
                apogeo = sec["tipo"]=="climax"
                patron = motivo["pregunta"] if local in (0,2) and rol=="lead" else motivo["respuesta"]
                if apogeo and local==2 and rol=="lead":
                    patron = sorted(set(patron+[15]))
                grados = motivo["B"] if sid in ("retorno","contraluz","memoria","pico2","fragmentos") or rol=="eco" else motivo["A"]
                for k, paso in enumerate(patron):
                    grado = grados[(k+local)%len(grados)]
                    if local>=2 and k==len(patron)-1:
                        grado += giro
                    if local==3:
                        grado=0
                    # Altura relativa al acorde, dentro del registro medio/agudo.
                    n = ton.nota(60+ton.tonica, raices[b]+grado, "escala")
                    while n>83: n-=12
                    while n<60: n+=12
                    distancia = (patron[k+1] if k+1<len(patron) else 16)-paso
                    dur = max(1, distancia*6-(8 if distancia>=3 else 2))
                    if rol=="eco": dur=max(1,distancia*6-2)
                    vel = (93 if apogeo else 84) if rol=="lead" else 69
                    notas[pid].append([(inicio+b)*96+paso*6,n,vel+(4 if k==0 else 0),dur])
