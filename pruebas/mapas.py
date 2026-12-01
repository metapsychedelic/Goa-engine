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
# Con contexto, en todas las plantillas: hay subida y clímax, y el primero es intro
for clave_p in plantillas.PLANTILLAS:
    t = mapas.tipos_de(plantillas.partes_de(clave_p))
    if "rise" not in t or "climax" not in t or t[0] != "intro" or t[-1] != "outro":
        fallas.append(f"{clave_p}: tipos {t}")
t5 = mapas.tipos_de(plantillas.partes_de("template5"))
assert t5[5] == "rise" and t5[7] == "climax" and t5[12] == "climax", t5   # Ascenso, Cumbre A, Cumbre final
# Corregir un tipo a mano
_c = dict(normalizar(ejemplo(True)), parte=plantillas.partes_de("template5"))
_v = mapas.vista("goa_clasico", _c["parte"], tipos=["climax"] * 16)
assert all(x["tipo"] == "climax" for x in _v)

cfg = normalizar(ejemplo(True))
for clave in mapas.MAPAS:
    # Estructura propia
    partes, escenas, tema = mapas.aplicar(cfg, clave, usar_partes=False, sintes=True)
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
    partes, escenas, _ = mapas.aplicar(c, clave, usar_partes=True, sintes=True)
    if [(p["nombre"], p["compases"]) for p in partes] != [(p["nombre"], p["compases"]) for p in propias]:
        fallas.append(f"{clave}: cambió las partes propias")
    if [e["nombre"] for e in escenas] != [p["nombre"] for p in propias] or [p["escena"] for p in partes] != list(range(16)):
        fallas.append(f"{clave}: cada parte con su escena y su nombre")
    nc = normalizar(dict(c, parte=partes, escena=escenas))
    for p0, p1, t in zip(propias, nc["parte"], mapas.tipos_de(propias)):
        if t == "rise" and not p1["riser"]:
            fallas.append(f"{clave}: {p1['nombre']} sin riser")
        if t != "rise" and isinstance(p0, dict) and p0.get("final") and p1["final"] != p0["final"]:
            fallas.append(f"{clave}: {p1['nombre']} perdió su final")
    if len(mapas.vista(clave, propias)) != len(propias):
        fallas.append(f"{clave}: vista")

# El intro del Misterioso: solo cambia el pad, sin B
_, esc, _ = mapas.aplicar(cfg, "misterioso", usar_partes=False, sintes=True)
intro = json.loads(esc[0]["datos"])
assert intro["musica"]["conjunto"] == "solo_pad"
assert intro["secuencia"][0]["activa"] and not intro["secuencia"][1]["activa"]
assert intro["secuencia"][0]["estilo"] == "arpegio3"

# Más de 16 partes: las que no caben comparten la escena de su tipo
_l = plantillas.partes_de("template1") + [dict(p, nombre=p["nombre"] + " bis") for p in plantillas.partes_de("template1")]
_p, _e, _ = mapas.aplicar(dict(normalizar(ejemplo(True)), parte=_l), "misterioso", True, sintes=True)
assert len(_e) == 16 and all(0 <= p["escena"] < 16 for p in _p) and len(_p) == 32
assert _p[16 + 7]["escena"] == 7   # «Rise bis» usa la escena de «Rise»

# --- Hereda (por defecto): solo la armonía; las secuencias siguen como vienen ---
c = normalizar(dict(ejemplo(True), parte=plantillas.partes_de("template1")))
c["secuencia"][0].update(estilo="galope", seed="MIA-1", activa=True)
partes, escenas, tema = mapas.aplicar(c, "oriental", True)
n = normalizar(dict(c, parte=partes, escena=escenas, armonia_tema=tema))
assert len(n["escena"]) == 16 and [e["nombre"] for e in n["escena"]] == [p["nombre"] for p in n["parte"]]
assert all(forma.solo_armonia(e) for e in n["escena"])
assert all(p0.get("final") == p1["final"] for p0, p1 in zip(c["parte"], n["parte"]))   # finales sin tocar
for e in n["escena"]:
    m = normalizar(forma.mezclar(n, e))
    assert m["secuencia"][0]["seed"] == "MIA-1" and m["secuencia"][0]["estilo"] == "galope" and m["secuencia"][0]["activa"]
groove = json.loads(n["escena"][3]["datos"])["musica"]
assert groove["viaje_preset"] == "Hijaz" and groove["escala"] == "frigio_dominante"
assert forma.resumen(n["escena"][0]).startswith("Solo armonía")
m = normalizar(forma.mezclar(n, n["escena"][3])); m["entrada"]["nota_maxima"] = 0
correr(m, 2)

# Partes que ya tenían escena con tus secuencias: se quedan, con la armonía nueva
n["escena"][0] = forma.escena_de(normalizar(dict(c, secuencia=[dict(c["secuencia"][0], seed="INTRO-X")] + c["secuencia"][1:])), "Intro")
partes2, escenas2, _ = mapas.aplicar(n, "misterioso", True)
d0 = json.loads(escenas2[partes2[0]["escena"]]["datos"])
assert d0["secuencia"][0]["seed"] == "INTRO-X" and d0["musica"]["conjunto"] == "solo_pad"

# --- Mezcla: clímax pre-armado y lo de antes copiado de él ---
t = mapas.tipos_de(c["parte"])
cl = t.index("climax")
modos = ["armado" if x == "climax" else (cl if 0 < i < cl else "hereda") for i, x in enumerate(t)]
partes, escenas, tema = mapas.aplicar(c, "goa_clasico", True, sintes=modos)
n = normalizar(dict(c, parte=partes, escena=escenas, armonia_tema=tema))
dcl = json.loads(n["escena"][n["parte"][cl]["escena"]]["datos"])
dg = json.loads(n["escena"][n["parte"][3]["escena"]]["datos"])
assert not forma.solo_armonia(n["escena"][n["parte"][cl]["escena"]]) and dcl["secuencia"][0]["seed"] == "CLA-A"
assert dg["secuencia"] == dcl["secuencia"] and dg["musica"]["viaje_preset"] != dcl["musica"]["viaje_preset"]   # copia, con su armonía
assert n["escena"][n["parte"][3]["escena"]]["nombre"] == n["parte"][3]["nombre"]
assert forma.solo_armonia(n["escena"][n["parte"][0]["escena"]])          # el intro hereda
assert n["parte"][7]["final"] == c["parte"][7]["final"]                   # el rise copiado no cambia su final
# Copiar de una parte que no está pre-armada: hereda
partes, escenas, _ = mapas.aplicar(c, "goa_clasico", True, sintes=[5] * 16)
assert all(forma.solo_armonia(e) for e in escenas)

# El pre-armado deja las secuencias puras y con tu octava/registro
c = normalizar(dict(ejemplo(True), parte=plantillas.partes_de("template1")))
c["secuencia"][0].update(octava=1, registro=3)
c["secuencia"][1].update(octava=2)
for clave in mapas.MAPAS:
    _p, _e, _ = mapas.aplicar(c, clave, True, sintes=True)
    for e in _e:
        for k, sq in enumerate(json.loads(e["datos"])["secuencia"][:2]):
            if sq["eco"] != "no" or sq["operadores"] or sq["tresillo_subida"] or sq["tresillo"] or sq["octava"] != (1, 2)[k] or (k == 0 and sq["registro"] != 3):
                fallas.append(f"{clave} {e['nombre']}: secuencia {'AB'[k]} no pura o sin tu octava")

print("fallas:", fallas if fallas else "ninguna")
assert not fallas
