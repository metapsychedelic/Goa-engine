# python3 -m pruebas.escucha_limpia: el Taller compone sin efectos, y el loop no deja controles movidos.
import shutil, tempfile, threading
from goa import estudio
from goa.config import cargar, salidas
from goa.motor import Motor
from goa.web import Contexto
from pruebas.app import PuertosFalsos, RAIZ

ruta = tempfile.mkdtemp() + "/config.toml"
shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
cfg = cargar(ruta)
e = Contexto(Motor(cfg, lambda *a: None), PuertosFalsos(salidas(cfg)), threading.RLock(), ruta, cfg).estudio
a = estudio.tema_nuevo(cfg, "x", "A", "frigio", 142, "portal", seed=3)
lead = next(p for p in a["pistas"] if p["tipo"] == "notas" and p["id"] not in ("bajo", "pads"))
clip = {"compases": 1, "origen": "", "notas": [[k * 24, 69, 100, 6] for k in range(4)]}
a["clips"]["yo"] = clip
a["transiciones"] = [{"id": "t", "desde": 3 * 16, "hasta": 4 * 16, "receta": "rise", "seed": 1, "hueco": [], "bateria": {"on": False},
                      "sinte": {"on": False}, "filtro": {"on": True, "pista": lead["id"], "cc": 74, "forma": "baja", "final": 127}}]
a = estudio.validar(a)
e.poner(a)
escucha = {"pista": lead["id"], "notas": clip["notas"], "compases": 1, "desde": 0, "pasos": 4 * 16, "loop": True, "solo": True, "junto": []}


def vueltas(limpio):
    e.adoptar(e.compilar_aparte(e.arreglo, dict(escucha, limpio=limpio)))
    out = []
    e.start()
    for _ in range(4 * 96 + 1):      # una vuelta y el primer pulso de la siguiente
        e.tick(lambda *m: out.append(m))
    e.stop(lambda *m: out.append(m))
    return out


con = [m[4] for m in vueltas(False) if m[1] == "control_change" and m[3] == 74]
assert con and min(con) < 40 and con[-1] == 127, con[-4:]
sin = vueltas(True)
assert not [m for m in sin if m[1] == "control_change" and m[3] == 74]
assert len([m for m in sin if m[1] == "note_on"]) == 17, "solo las 4 notas por compás que compuse"
# Modulación: con efectos se mueve y al parar vuelve a su centro; componiendo no actúa
a["transiciones"] = []
next(p for p in a["pistas"] if p["id"] == lead["id"])["mod"] = {"maquina": "libre", "filas": [{"on": True, "fuente": "lfo", "forma": "diente", "compases": 2, "cc": 71, "centro": 50, "cantidad": 60}]}
e.poner(estudio.validar(a))
cc71 = lambda ms: [m[4] for m in ms if m[1] == "control_change" and m[3] == 71]
con = cc71(vueltas(False))
assert len(set(con)) > 5 and con[-1] == 50, con[-5:]
assert set(cc71(vueltas(True))) == {50}
# El filtro de cada escena (curva del Taller) suena al componer, y ni al parar se cambia por el de otra
pista = next(p for p in a["pistas"] if p["id"] == lead["id"])
pista["mod"], pista["auto"] = {"maquina": "libre", "filas": []}, {"74": [[0, 20], [383, 20], [384, 100], [767, 100]]}
e.poner(estudio.validar(a))
escucha["desde"] = 4 * 16
assert set(m[4] for m in vueltas(True) if m[1] == "control_change" and m[3] == 74) == {100}
# Sidechain: su control está en el Taller, así que se oye también componiendo
bat = next(p for p in a["pistas"] if p["tipo"] == "bateria")
escucha["junto"] = [{"pista": bat["id"], "notas": [[k * 24, 60, 127, 6] for k in range(4)]}]
vel = lambda ms: {m[4] for m in ms if m[1] == "note_on" and m[3] == 69}
antes = vel(vueltas(True))
pista["sidechain"] = {"on": True, "fuente": bat["id"], "profundidad": 60, "recuperacion": 4}
e.poner(estudio.validar(a))
con = vel(vueltas(True))
assert antes == {100} and con == {40}, (antes, con)
print("escucha limpia: TODO OK")
