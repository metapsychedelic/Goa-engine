"""Plantillas del Estudio: un compositor de estructuras. Cada FORMA es un arco (qué partes, con qué energía); la seed
decide largos, por dónde entra y sale cada capa, con qué se pasa de una parte a otra, qué pasa dentro de las partes
largas, la armonía y el viaje de tónica. La misma forma y seed dan siempre el mismo tema.

Todo queda como bloques normales del Estudio (regiones, transiciones, Mezcla, armonía, tónica): se mueven o se borran.
"""
import random

# Cada parte: (nombre, largos posibles en compases, energía)
_C, _M, _L, _XL = (8, 16), (16, 24), (16, 32), (32, 48)
PLANTILLAS = {
    "portal": {"nombre": "Portal · goa hipnótico, viaje largo", "bpm": 142, "partes": [
        ("Umbral", _M, .2), ("Latido", _L, .4), ("Espiral", _XL, .6), ("Abismo", _C, .2), ("Portal", _C, .65),
        ("Trance", _XL, .85), ("Mutación", _L, .8), ("Vacío", _C, .15), ("Retorno", _XL, .95), ("Salida", _M, .3)]},
    "olas": {"nombre": "Olas · progresivo, tres subidas", "bpm": 138, "partes": [
        ("Marea", _M, .3), ("Ola 1", _L, .6), ("Resaca", _C, .35), ("Ola 2", _L, .75), ("Resaca 2", _C, .4),
        ("Ola 3", _XL, .95), ("Espuma", _M, .3)]},
    "directo": {"nombre": "Directo · corto para tocar en vivo", "bpm": 144, "partes": [
        ("Golpe", (8,), .7), ("Motor", _L, .8), ("Corte", (8,), .45), ("Motor B", _L, .85), ("Sombra", _C, .3),
        ("Cima", _L, 1.0), ("Cierre", (8,), .35)]},
    "ritual": {"nombre": "Ritual · quiebre oscuro al centro", "bpm": 140, "partes": [
        ("Llamado", _M, .25), ("Fuego", _L, .55), ("Danza", _XL, .75), ("Descenso", _C, .4), ("Cueva", _M, .15),
        ("Despertar", _C, .55), ("Éxtasis", _XL, .95), ("Cenizas", _M, .25)]},
    "ascenso": {"nombre": "Ascenso · sube sin parar", "bpm": 143, "partes": [
        ("Base", _M, .3), ("Peldaño 1", _M, .45), ("Peldaño 2", _M, .55), ("Peldaño 3", _L, .7), ("Aire", (8,), .35),
        ("Peldaño 4", _L, .85), ("Cumbre", _XL, 1.0), ("Bajada", _M, .35)]},
    "gemelas": {"nombre": "Gemelas · dos cimas que se contestan", "bpm": 145, "partes": [
        ("Inicio", _C, .35), ("Camino", _L, .65), ("Cima A", _XL, .9), ("Valle", _M, .25), ("Camino B", _L, .65),
        ("Cima B", _XL, 1.0), ("Final", _C, .3)]},
    "nocturno": {"nombre": "Nocturno · dark, mínimo y tenso", "bpm": 148, "partes": [
        ("Niebla", _M, .3), ("Acecho", _L, .55), ("Pulso", _XL, .65), ("Sombra", _C, .3), ("Caza", _XL, .85),
        ("Susurro", _C, .35), ("Jauría", _L, .95), ("Alba", _M, .2)]},
    "amanecer": {"nombre": "Amanecer · luminoso, de menos a más", "bpm": 140, "partes": [
        ("Rocío", _M, .2), ("Primera luz", _L, .45), ("Vuelo", _XL, .7), ("Nubes", _M, .3), ("Sol", _XL, .9),
        ("Horizonte", _L, .7), ("Calma", _C, .2)]},
}


# Puntos de composición (índices de parte), en orden: ★1 el clímax, ★2 el valle, ★3 la otra cima.
PUNTOS = {"portal": (8, 3, 5), "olas": (5, 2, 3), "directo": (5, 4, 1), "ritual": (6, 4, 2), "ascenso": (6, 4, 3),
          "gemelas": (5, 3, 2), "nocturno": (6, 3, 4), "amanecer": (4, 3, 2)}


def lista():
    return [{"clave": k, "nombre": p["nombre"], "bpm": p["bpm"], "partes": len(p["partes"]),
             "compases": sum(x[1][-1] for x in p["partes"])} for k, p in PLANTILLAS.items()]


def _capas(pistas, energias, rng, puntos=()):
    """Por pista, en qué partes suena. El pad no lleva clips (toca en vivo) ni el looper."""
    notas = [p["id"] for p in pistas if p.get("tipo") == "notas" and p["id"] not in ("bajo", "pads")]
    res = {}
    for p in pistas:
        es_bat = p.get("tipo") in ("kit", "bateria")
        if not es_bat and p["id"] != "bajo" and p["id"] not in notas:
            continue
        k = notas.index(p["id"]) if p["id"] in notas else 0
        suena = []
        for i, e in enumerate(energias):
            if es_bat:
                s = e >= 0.3
            elif p["id"] == "bajo":
                s = e >= 0.4
            elif k == 0:                  # la melodía principal: en lo alto y sola en las calmas
                s = e >= 0.5 or e <= 0.3
            else:                         # cada secuencia extra pide más energía
                s = e >= min(0.95, 0.65 + 0.15 * k) or (e >= 0.55 and rng.random() < 0.25)
            # En un punto de composición el bajo, la batería y la melodía tienen clip para escribir.
            suena.append(s or (i in puntos and (es_bat or p["id"] == "bajo" or k == 0)))
        res[p["id"]] = suena
    return res


def _regiones(pistas, partes, inicios, rng):
    """Clips vacíos. Cada capa entra y sale a su ritmo: puede adelantarse al cambio, llegar tarde o irse antes."""
    energias = [p["energia"] for p in partes]
    clips, regiones = {}, []
    nombres = {p["id"]: p["nombre"] for p in pistas}
    tipos = {p["id"]: p.get("tipo") for p in pistas}
    puntos = [i for i, p in enumerate(partes) if p.get("punto")]
    for pid, suena in _capas(pistas, energias, rng, puntos).items():
        for i, parte in enumerate(partes):
            if not suena[i]:
                continue
            largo, a = parte["compases"], inicios[i]
            z = a + largo
            if i and not suena[i - 1]:
                corrido = rng.choice((-8, -4, 0, 0, 4, 8))
                if corrido < 0 and partes[i - 1]["compases"] >= 16 or 0 < corrido and largo >= 16:
                    a += corrido
            if i + 1 < len(partes) and not suena[i + 1] and largo >= 16:
                z -= rng.choice((0, 0, 4, 8)) if z - a > 8 else 0
            cid = f"pc{i}_{pid}"[:24]
            clips[cid] = {"nombre": f"{parte['nombre']} · {nombres[pid]}"[:48], "origen": "", "notas": [],
                          "compases": 4 if largo >= 4 else largo, "parte": parte["nombre"],
                          "motor": pid if tipos[pid] == "notas" else tipos[pid]}
            regiones.append({"id": f"pr{len(regiones)}", "pista": pid, "clip": cid, "desde": a * 16, "pasos": (z - a) * 16})
    return clips, regiones


# Con qué se pasa de una parte a la siguiente, según cuánto cambia la energía.
_SUBE = ("rise", "drop", "abre", "roll", "rise", "drop")
_BAJA = ("cae", "respiro", "eco_final", "medio", "cae")
_IGUAL = ("suave", "eco", "meta", "evoluciona", "llamada", "fill", "corte", "sinbombo")


def _transiciones(pistas, partes, inicios, rng):
    drums = next((p for p in pistas if p.get("tipo") == "kit"), None) or next((p for p in pistas if p.get("tipo") == "bateria"), None)
    ids = [p["id"] for p in pistas]
    lead = next((p["id"] for p in pistas if p.get("tipo") == "notas" and p["id"] not in ("bajo", "pads")), "")
    trans, mezcla = [], []

    def transicion(fin, compases, receta, hueco=(), modo="", fill="", crash=True, pivote=False):
        trans.append({"id": f"pt{len(trans)}", "desde": int((fin - compases) * 16), "hasta": fin * 16, "receta": receta,
                      "seed": rng.randrange(65536), "hueco": [i for i in ids if i in hueco],
                      "bateria": {"on": drums is not None, "pista": drums["id"] if drums else "", "fill": fill,
                                  "crash": 49 if crash else -1, "bombo": crash},
                      "sinte": {"on": bool(modo and lead), "pista": lead, "modo": modo or "swell"},
                      "pivote": {"on": bool(pivote and lead), "pista": lead, "de": "b"}})

    def en_pasos(a, z, tipo, **k):
        # Dos bloques de la misma herramienta no se enciman.
        if a >= 0 and not any(m["tipo"] == tipo and m["desde"] < z and m["hasta"] > a for m in mezcla):
            mezcla.append(dict(k, id=f"pm{len(mezcla)}", desde=a, hasta=z, tipo=tipo, seed=rng.randrange(65536)))

    def bloque(fin, compases, tipo, **k):
        en_pasos(int((fin - compases) * 16), int(fin * 16), tipo, **k)

    def detalle(x, e):
        """Algo chico a nivel de pasos, alrededor del compás `x`."""
        cosa = rng.choice(("entrada", "hueco", "rafaga", "platillo") if e >= 0.6 else ("entrada", "hueco", "platillo"))
        if cosa == "entrada":
            en_pasos(x * 16, x * 16 + 8, cosa)
        elif cosa == "platillo":
            en_pasos(x * 16, x * 16 + 16, cosa)
        else:
            en_pasos(x * 16 - rng.choice((4, 4, 8)), x * 16, cosa)

    def filtro(fin, compases, forma, paso="bajos"):
        bloque(fin, compases, "filtro", forma=forma, fondo=rng.choice((50, 75, 90)), paso=paso)

    antes = ""
    for i, parte in enumerate(partes):
        ini, largo, e = inicios[i], parte["compases"], parte["energia"]
        # Dentro de la parte: algo pasa cada 8 o 16 compases para que no se quede quieta.
        cada = 8 if e >= 0.8 else 16
        suave = i == 0 or e <= 0.35
        if suave:                                          # intro y calmas: cosas que casi no se notan
            en_pasos(ini * 16, (ini + min(8, largo)) * 16, "aparece")
            if largo >= 16:
                en_pasos((ini + 8) * 16, (ini + 9) * 16, "platillo")
            if i + 1 < len(partes):
                en_pasos((ini + largo) * 16 - 8, (ini + largo) * 16, "anticipa")
        else:
            if e < 0.8 and largo >= 16 and rng.random() < 0.5:
                en_pasos(ini * 16, (ini + min(16, largo)) * 16, "crece")
            for c in range(8, largo - 3, 8):               # entre medio de los eventos grandes
                detalle(ini + c, e)
            if e >= 0.8:
                for c in range(4, largo - 3, 8):
                    if rng.random() < 0.4:
                        en_pasos((ini + c) * 16 - 4, (ini + c) * 16, rng.choice(("hueco", "rafaga")))
        for c in range(cada, largo - 7, cada):
            cosa = rng.choice(("fill", "fill", "vaiven", "mutacion", "teaser" if i + 1 < len(partes) else "fill",
                               "scatter" if e >= 0.8 else "fill", "altos" if e >= 0.6 else "vaiven"))
            x = ini + c
            if cosa == "fill":
                transicion(x, 0.5, "redoble_crash", fill=rng.choice(("caja", "bombo_caja", "redoble", "bombo", "corte")), crash=c % 16 == 0)
            elif cosa == "vaiven":
                filtro(x, 4, "vaiven")
            elif cosa == "altos":
                filtro(x, 2, "vaiven", "altos")
            elif cosa == "mutacion":
                bloque(x, 4, "mutacion", fuerza=rng.choice((50, 75)))
            elif cosa == "teaser":
                bloque(x, 4, "teaser")
            else:
                bloque(x, 1, "scatter", pad=rng.randint(1, 16))
        if i + 1 == len(partes):
            filtro(ini + largo, min(8, largo), "cierra")      # el tema se despide cerrándose
            break
        fin, salto = ini + largo, partes[i + 1]["energia"] - e
        opciones = _SUBE if salto >= 0.2 else _BAJA if salto <= -0.2 else _IGUAL
        como = rng.choice([o for o in opciones if o != antes])
        antes = como
        n = min(8, largo)
        if salto >= 0.2:                                   # unión por capas: aviso, hueco y aterrizaje
            if largo >= 16:
                bloque(fin - 4, 4, "teaser")
            en_pasos(fin * 16 - 4, fin * 16, "hueco")
            en_pasos(fin * 16, fin * 16 + 16, "platillo")
        if como == "rise":
            transicion(fin, rng.choice((n, min(4, n))), "rise_largo", modo="swell", pivote=rng.random() < 0.4)
            bloque(fin, 1, "sinbombo")
        elif como == "drop":
            filtro(fin - 1, min(4, largo - 1), "cierra")
            transicion(fin, 1, "drop", hueco=ids)
        elif como == "abre":
            filtro(fin, n, "abre", rng.choice(("bajos", "altos")))
            transicion(fin, 1, "redoble_crash", modo="stutter")
        elif como == "roll":
            bloque(fin, 2, "roll")
            transicion(fin, 0.5, "redoble_crash")
        elif como == "cae":
            filtro(fin, n, "cierra")
            bloque(fin, 1, "echo")
        elif como == "respiro":
            transicion(fin, min(4, n), "respiro", modo="nota_larga")
        elif como == "eco_final":
            bloque(fin, 2, "echo")
        elif como == "medio":
            bloque(fin, min(4, n), "medio")
            transicion(fin, 1, "redoble_crash")
        elif como in ("suave", "eco", "meta"):
            bloque(fin, n, como, filtro=rng.random() < 0.5)
        elif como == "evoluciona":
            bloque(fin, min(16, largo), "evolucion")
            transicion(fin, 1, "redoble_crash")
        elif como == "llamada":
            bloque(fin, n, "llamada")
        elif como == "fill":
            transicion(fin, 1, "redoble_crash", fill=rng.choice(("redoble", "bombo_caja", "bombo")))
        elif como == "corte":
            transicion(fin, 0.5, "corte_seco", hueco=ids)
        else:
            bloque(fin, 2, "sinbombo")
            transicion(fin, 1, "redoble_crash")
    return trans, mezcla


def _armonia(partes, inicios, rng):
    """Tres colores que se repiten (calma, camino, cima) para que el tema tenga identidad."""
    calma = rng.choice(("drone_modal", "pedal_I_II", "pedal_iv", "pedal_VII"))
    camino = rng.choice(("i_bII", "i_bII_bVII_i", "i_v", "i_bVII_bVI_bVII"))
    cima = rng.choice(("i_bVI_bVII", "andaluza", "i_bII_bIII_bII", "i_bVI_bII", "i_bIII_bII_i"))
    res = []
    for i, p in enumerate(partes):
        e = p["energia"]
        previo_a_cima = i + 1 < len(partes) and partes[i + 1]["energia"] - e >= 0.2
        res.append({"desde": inicios[i], "compases": p["compases"], "progresion": calma if e < 0.4 else camino if e < 0.8 else cima,
                    "cada": 4 if e < 0.4 else 2, "giro": rng.choice(("", "bII", "bVII_bII")) if previo_a_cima else "", "giro_cada": 8})
    return res


def _tonica(partes, inicios, intervalos, rng):
    """Viaje de tónica: en una o dos partes baja por la escala y vuelve a la del tema."""
    def semis(grado):
        return intervalos[grado % len(intervalos)] + 12 * (grado // len(intervalos))

    caminos = ([0, -1, -2, -1], [0, -2, -4, -2], [-3, -2, -1, 0], [0, -1, -3, -1], [-2, -1], [0, -3, -2, -1])
    candidatas = [i for i, p in enumerate(partes) if p["compases"] >= 16 and 0 < i < len(partes) - 1]
    res = []
    for i in sorted(rng.sample(candidatas, min(len(candidatas), rng.choice((1, 2, 2))))):
        notas = [semis(g) for g in rng.choice(caminos)]
        largo = partes[i]["compases"]
        res.append({"id": f"pv{len(res)}", "desde": inicios[i], "compases": largo, "notas": notas,
                    "cada": max(2, largo // len(notas)), "modo": "notas", "anuncia": True})
    return res


def componer(clave, pistas, intervalos, seed):
    """El tema entero de la forma `clave`: {partes, armonia, tonica, transiciones, mezcla, clips, regiones}."""
    rng = random.Random(f"{clave}:{seed}")
    partes = [{"nombre": n, "compases": rng.choice(largos), "tipo": "", "energia": e} for n, largos, e in PLANTILLAS[clave]["partes"]]
    for n, i in enumerate(PUNTOS[clave], 1):
        partes[i]["punto"] = n
    inicios = [sum(p["compases"] for p in partes[:i]) for i in range(len(partes))]
    clips, regiones = _regiones(pistas, partes, inicios, rng)
    trans, mezcla = _transiciones(pistas, partes, inicios, rng)
    return {"partes": partes, "armonia": _armonia(partes, inicios, rng), "tonica": _tonica(partes, inicios, intervalos, rng),
            "transiciones": trans, "mezcla": mezcla, "clips": clips, "regiones": regiones}
