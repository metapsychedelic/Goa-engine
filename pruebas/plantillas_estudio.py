"""python3 -m pruebas.plantillas_estudio"""
from goa import config, estudio, plantillas_estudio as pe

cfg = config.cargar("config.ejemplo.toml")
base = estudio.nuevo(cfg)
for k in pe.PLANTILLAS:
    trans, mz = pe.vestir(k, base["pistas"])
    a = estudio.tema_nuevo(cfg, "x", "F", "frigio", 142, k)
    assert len(a["transiciones"]) == len(trans) and len(a["mezcla"]) == len(mz), (k, "no se pierde ningún bloque al validar")
    assert all(0 <= t["desde"] < t["hasta"] <= sum(p["compases"] for p in a["partes"]) * 16 for t in a["transiciones"] + a["mezcla"])
    cl, rg = pe.clips(k, base["pistas"])
    assert len(a["clips"]) == len(cl) and len(a["regiones"]) == len(rg) > 0 and not any(c["notas"] for c in a["clips"].values()), (k, "clips vacíos")
    e = estudio.Estudio(None)
    e.arreglo = dict(a, activo=True)
    e.compilar()
    print(k, sum(p["compases"] for p in a["partes"]), "compases,", len(trans), "transiciones,", len(mz), "bloques de mezcla")
print("plantillas del estudio: TODO OK")
