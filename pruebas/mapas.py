"""Mapas: definiciones válidas, aplicar sobre la estructura propia y sobre partes de plantilla."""
import json

from goa import conjunto, forma, generador, mapas, plantillas
from goa.config import normalizar
from pruebas.huella_sonora import correr, ejemplo

fallas = []
nombres = {p["nombre"] for p in conjunto.PRESETS}
for clave, m in mapas.MAPAS.items():
    assert m["mood"] in mapas.MOODS, clave
    for tipo in mapas.TIPOS:
        if tipo not in m["tipos"]:
            fallas.append(f"{clave}: falta {tipo}")
    for vs in m["tipos"].values():
        for v in vs:
            if v["armonia"] not in ("solo_pad", "pedal") and v["armonia"] not in nombres:
                fallas.append(f"{clave}: armonía {v['armonia']}")
            for k in "ab":
                if v[k] and v[k]["estilo"] not in generador.ESTILOS:
                    fallas.append(f"{clave}: estilo {v[k]['estilo']}")

assert mapas.tipo_de("Groove B") == "groove" and mapas.tipo_de("Drop") == "climax" and mapas.tipo_de("Outro") == "outro"
assert mapas.tipo_de("Rise 2") == "rise" and mapas.tipo_de("Break") == "break" and mapas.tipo_de("Cualquiera") == "groove"

cfg = normalizar(ejemplo(True))
for clave in mapas.MAPAS:
    # Estructura propia
    partes, escenas, tema = mapas.aplicar(cfg, clave, usar_partes=False)
    n = normalizar(dict(cfg, parte=partes, escena=escenas, armonia_tema=tema))
    if len(n["parte"]) != len(mapas.ESTRUCTURA) or len(n["escena"]) > forma.MAX_ESCENAS:
        fallas.append(f"{clave}: partes/escenas")
    if not all(0 <= p["escena"] < len(n["escena"]) for p in n["parte"]):
        fallas.append(f"{clave}: escena fuera de rango")
    if not any(p.get("riser") for p in n["parte"]):
        fallas.append(f"{clave}: sin riser")
    for e in n["escena"]:
        d = json.loads(e["datos"])
        if not e["armonia_propia"] or "musica" not in d:
            fallas.append(f"{clave}: escena sin armonía propia")
        m = normalizar(forma.mezclar(n, e)); m["entrada"]["nota_maxima"] = 0
        notas = correr(m, 2)
    # Las partes de una plantilla conservan nombres y largos
    propias = plantillas.partes_de("template1")
    c = dict(cfg, parte=propias)
    partes, escenas, _ = mapas.aplicar(c, clave, usar_partes=True)
    if [(p["nombre"], p["compases"]) for p in partes] != [(p["nombre"], p["compases"]) for p in propias]:
        fallas.append(f"{clave}: cambió las partes propias")
    if len(mapas.vista(clave, propias)) != len(propias):
        fallas.append(f"{clave}: vista")

# El intro del Misterioso: solo cambia el pad, sin B
_, esc, _ = mapas.aplicar(cfg, "misterioso", usar_partes=False)
intro = json.loads(esc[0]["datos"])
assert intro["musica"]["conjunto"] == "solo_pad"
assert intro["secuencia"][0]["activa"] and not intro["secuencia"][1]["activa"]
assert intro["secuencia"][0]["estilo"] == "arpegio3"

print("fallas:", fallas if fallas else "ninguna")
assert not fallas
