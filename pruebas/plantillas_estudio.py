"""python3 -m pruebas.plantillas_estudio"""
from goa import config, estudio, plantillas_estudio as pe

cfg = config.cargar("config.ejemplo.toml")
base = estudio.nuevo(cfg)
firmas = set()
for k in pe.PLANTILLAS:
    for seed in range(40):
        esc = ("frigio", "frigio_mayor", "eolico", "menor_armonica")[seed % 4]
        esc = esc if esc in estudio._escalas() else "frigio"
        c = pe.componer(k, base["pistas"], estudio._escalas()[esc], seed)
        a = estudio.tema_nuevo(cfg, "x", "F", esc, 142, k, seed=seed)
        total = sum(p["compases"] for p in c["partes"])
        for campo in ("partes", "transiciones", "mezcla", "clips", "regiones", "tonica", "armonia"):
            assert len(a[campo]) == len(c[campo]), (k, seed, campo, len(c[campo]), len(a[campo]), "se pierde algo al validar")
        assert all(0 <= x["desde"] < x["hasta"] <= total * 16 for x in a["transiciones"] + a["mezcla"]), (k, seed)
        fin = {}
        for r in sorted(a["regiones"], key=lambda r: r["desde"]):
            assert fin.get(r["pista"], 0) <= r["desde"] and r["desde"] + r["pasos"] <= total * 16, (k, seed, "clips encimados", r)
            fin[r["pista"]] = r["desde"] + r["pasos"]
        if seed < 6:
            e = estudio.Estudio(None)
            e.arreglo = dict(a, activo=True)
            e.compilar()
        firmas.add(str((c["partes"], c["transiciones"], c["mezcla"], c["regiones"])))
    assert pe.componer(k, base["pistas"], estudio._escalas()["frigio"], 7) == pe.componer(k, base["pistas"], estudio._escalas()["frigio"], 7)
    print(f"{k}: {len(a['partes'])} partes, {total} compases, {len(a['transiciones'])} transiciones, {len(a['mezcla'])} de mezcla, {len(a['tonica'])} viajes")
assert len(firmas) == 40 * len(pe.PLANTILLAS), len(firmas)
print(f"{len(firmas)} temas distintos de {40 * len(pe.PLANTILLAS)}. plantillas del estudio: TODO OK")
