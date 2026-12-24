"""Plantillas «vestidas» del Estudio: la estructura de un tema con sus rises, fills, filtros y Mezcla ya puestos,
para llenar las pistas con clips. Son solo del Estudio (no tienen proyecto gemelo en la Circuit).

Cada parte: (nombre, compases, energía, cambio). `cambio` dice cómo se pasa a la parte siguiente. Todo queda como
bloques normales de la regla: se mueven, se cambian o se borran.
"""

PLANTILLAS = {
    "portal": {"nombre": "Portal · goa hipnótico, un viaje largo", "bpm": 142, "partes": [
        ("Umbral", 16, 0.2, "evoluciona"), ("Latido", 16, 0.4, "fill"), ("Espiral", 32, 0.6, "cae"),
        ("Abismo", 16, 0.2, "sigue"), ("Portal", 8, 0.6, "drop"), ("Trance", 32, 0.85, "llamada"),
        ("Mutación", 32, 0.8, "vacio"), ("Vacío", 8, 0.15, "drop"), ("Retorno", 32, 0.95, "cae"), ("Salida", 16, 0.3, "")]},
    "olas": {"nombre": "Olas · progresivo, tres subidas sin frenar", "bpm": 138, "partes": [
        ("Marea", 16, 0.3, "releva"), ("Ola 1", 32, 0.6, "cae"), ("Resaca", 8, 0.35, "sube"),
        ("Ola 2", 32, 0.75, "cae"), ("Resaca 2", 8, 0.4, "drop"), ("Ola 3", 48, 0.95, "releva"), ("Espuma", 16, 0.35, "")]},
    "directo": {"nombre": "Directo · corto para tocar en vivo", "bpm": 144, "partes": [
        ("Golpe", 8, 0.7, "fill"), ("Motor", 32, 0.8, "corte"), ("Corte", 8, 0.45, "llamada"), ("Motor B", 32, 0.85, "cae"),
        ("Sombra", 16, 0.3, "sube"), ("Subida", 8, 0.65, "drop"), ("Cima", 32, 1.0, "evoluciona"), ("Cierre", 8, 0.35, "")]},
}


def lista():
    return [{"clave": k, "nombre": p["nombre"], "bpm": p["bpm"], "partes": len(p["partes"]),
             "compases": sum(x[1] for x in p["partes"])} for k, p in PLANTILLAS.items()]


def partes(clave):
    return [{"nombre": n, "compases": c, "tipo": "", "energia": e} for n, c, e, _x in PLANTILLAS[clave]["partes"]]


def vestir(clave, pistas):
    """(transiciones, mezcla) de la plantilla, apuntando a las pistas que haya."""
    drums = next((p for p in pistas if p.get("tipo") == "kit"), None) or next((p for p in pistas if p.get("tipo") == "bateria"), None)
    ids = [p["id"] for p in pistas]
    sinte = next((p["id"] for p in pistas if p.get("tipo") == "notas" and p["id"] not in ("bajo", "pads")), "")
    trans, mezcla = [], []

    def transicion(fin, compases, receta, hueco=(), sinte_modo="", fill="", crash=True):
        k = len(trans)
        trans.append({"id": f"pt{k}", "desde": fin - int(compases * 16), "hasta": fin, "receta": receta, "seed": (k * 977 + 41) % 65536,
                      "hueco": [i for i in ids if i in hueco],
                      "bateria": {"on": drums is not None, "pista": drums["id"] if drums else "", "fill": fill,
                                  "crash": 49 if crash else -1, "bombo": crash},
                      "sinte": {"on": bool(sinte_modo and sinte), "pista": sinte, "modo": sinte_modo or "swell"}})

    def bloque(fin, compases, tipo, **k):
        mezcla.append(dict(k, id=f"pm{len(mezcla)}", desde=fin - compases * 16, hasta=fin, tipo=tipo, seed=(len(mezcla) * 353 + 7) % 65536))

    ini = 0
    for _nombre, compases, _energia, cambio in PLANTILLAS[clave]["partes"]:
        fin = ini + compases * 16
        for c in range(16, compases, 16):            # dentro de una parte larga: un fill corto cada 16
            transicion(ini + c * 16, 0.5, "redoble_crash", fill="bombo_caja", crash=False)
        largo = min(8, compases)
        if cambio == "drop":
            transicion(fin, min(4, compases), "rise_largo", sinte_modo="swell")
            bloque(fin, 1, "sinbombo")
        elif cambio == "sube":
            bloque(fin, min(4, compases), "filtro", forma="abre", fondo=75)
            transicion(fin, 1, "redoble_crash", sinte_modo="stutter")
        elif cambio == "cae":
            bloque(fin, min(4, compases), "filtro", forma="cierra", fondo=75)
            bloque(fin, 1, "echo")
        elif cambio == "vacio":
            bloque(fin, 2, "roll")
        elif cambio == "corte":
            transicion(fin, 0.5, "corte_seco", hueco=ids)
        elif cambio == "evoluciona":
            bloque(fin, largo, "evolucion")
            transicion(fin, 1, "redoble_crash")
        elif cambio == "releva":
            bloque(fin, largo, "suave")
        elif cambio == "llamada":
            bloque(fin, largo, "llamada")
        elif cambio == "fill":
            transicion(fin, 1, "redoble_crash")
        elif cambio == "sigue":
            bloque(fin, min(4, compases), "filtro", forma="abre", fondo=50)
        ini = fin
    return trans, mezcla


def _suena(p, energia):
    """Si la pista lleva clip en una parte de esa energía. El pad no: toca en vivo la armonía."""
    if p.get("tipo") in ("kit", "bateria"):
        return energia >= 0.3
    if p["id"] == "bajo":
        return energia >= 0.4
    if p["id"] == "sec0":                        # la melodía principal: en los drops y en las calmas
        return energia >= 0.5 or energia <= 0.35
    return p["id"] == "sec1" and energia >= 0.8


def clips(clave, pistas):
    """(clips, regiones) vacíos, uno por pista y parte, listos para dibujar, grabar o soltarles un clip encima."""
    res, regiones, ini = {}, [], 0
    for i, (nombre, compases, energia, _cambio) in enumerate(PLANTILLAS[clave]["partes"]):
        for p in pistas:
            if not _suena(p, energia):
                continue
            cid = f"pc{i}_{p['id']}"[:24]
            res[cid] = {"nombre": f"{nombre} · {p['nombre']}"[:48], "origen": "", "compases": min(4, compases), "notas": [],
                        "motor": p["id"] if p.get("tipo") == "notas" else p.get("tipo"), "parte": nombre}
            regiones.append({"id": f"pr{len(regiones)}", "pista": p["id"], "clip": cid, "desde": ini * 16, "pasos": compases * 16})
        ini += compases
    return res, regiones
