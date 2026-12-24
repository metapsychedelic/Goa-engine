from goa import estudio, filtro_grupal as f

assert [(c["desde"], c["compases"]) for c in f.validar([{"desde": 0, "compases": 8}, {"desde": 4, "compases": 8}, {"desde": 30, "compases": 8}], 32)] == [(0, 8), (8, 4), (30, 2)]
pistas = {"bajo": {"salida": "MC-101", "canal": 2}}
m = {}
claves = f.aplicar(f.validar([{"desde": 0, "compases": 2}], 8), m, pistas, False, ("Circuit", 15), 16)
assert claves == {("Circuit", 15, 74): 64, ("MC-101", 1, 16): 0}
assert [x[4] for x in m[0]] == [64, 0] and [x[4] for x in m[186]] == [24, 95] and sorted(x[4] for x in m[192]) == [0, 64]
# En el Estudio: al parar a mitad del clip todo vuelve a abierto.
e = estudio.Estudio(None)
e.arreglo = {"activo": True, "pistas": [dict(pistas["bajo"], id="bajo", tipo="notas")], "partes": [{"compases": 8}], "regiones": [], "clips": {},
             "filtros": f.validar([{"desde": 0, "compases": 2}], 8), "filtro_bajo_cc": 16}
e.activo = True
e.compilar()
out = []
env = lambda *a: out.append(a)
e.start()
for _ in range(100):
    e.tick(env)
assert [x for x in out if x[1] == "control_change"][-1][-1] not in (0, 64)
out.clear()
e.stop(env)
assert sorted(x for x in out if x[1] == "control_change") == [("Circuit", "control_change", 15, 74, 64), ("MC-101", "control_change", 1, 16, 0)]
print("filtro grupal: TODO OK")
