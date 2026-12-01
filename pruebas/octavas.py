"""Octava por máquina: transpone lo melódico de una salida y canal, nunca baterías ni Looper,
y apaga la misma nota que prendió aunque la octava cambie entre medio."""
from goa import ruteo
from goa.config import normalizar
from goa.motor import Motor
from pruebas.huella_sonora import ejemplo

assert ruteo.octavas("FM-1@4:1;CH345@3:-1;malo;X@99:1") == {("FM-1", 3): 1, ("CH345", 2): -1}
cfg = normalizar(ejemplo(True))
cfg["ruteo"]["octavas"] = "FM-1@4:1;MC-101@4:2"
cfg["looper"]["salida"], cfg["looper"]["canal"] = "MC-101", 4
enviados = []
m = Motor(cfg, lambda s, t, c, n, v: enviados.append((s, t, c, n)))
m.enviar("FM-1", "note_on", 3, 60, 100)
m.enviar("FM-1", "note_on", 2, 60, 100)      # otro canal: igual
m.enviar("MC-101", "note_on", 3, 36, 100)    # el Looper: nunca
cfg["ruteo"]["octavas"] = ""
m._fijar_octavas(cfg)
m.enviar("FM-1", "note_off", 3, 60, 0)       # apaga la que prendió (72)
m.enviar("FM-1", "note_on", 3, 120, 100)
m.enviar("FM-1", "note_off", 3, 120, 0)
assert enviados == [("FM-1", "note_on", 3, 72), ("FM-1", "note_on", 2, 60), ("MC-101", "note_on", 3, 36),
                    ("FM-1", "note_off", 3, 72), ("FM-1", "note_on", 3, 120), ("FM-1", "note_off", 3, 120)], enviados
cfg["ruteo"]["octavas"] = "FM-1@4:2"
m._fijar_octavas(cfg); enviados.clear()
m.enviar("FM-1", "note_on", 3, 120, 100)     # no se sale del rango MIDI
assert enviados[0][3] == 120 and enviados[0][3] <= 127
print("fallas: ninguna")
