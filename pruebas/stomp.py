"""Stomp (goa/stomp.py): el patch del MS-50G con MIDISTOMP, medido en el pedal del usuario.

El volcado es el de su patch «Yantra1» con GRDELAY, Sweep (apagado) y SGNL (apagado).
python3 -m pruebas.stomp
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "falso_mido"))

from goa import forma, stomp, stomp_efectos  # noqa: E402
from goa.config import normalizar  # noqa: E402
from pruebas.huella_sonora import ejemplo  # noqa: E402

CABEZA = ("43 5F 03 00 10 00 30 01 30 16 40 63 01 20 13 00 04 00 00 01 00 60 03 00 11 10 00 34 01 23 20 03 00 "
          "02 20 43 06 00 00 00 25 00 52 03 00 50 03 20 09 00 0F 10 60 41 01 60 00 01 00 00 64 00").split()
COLA = "40 00 0D 0F 59 00 61 6E 74 72 61 31 20 00 20 20 00".split()
RAW = [int(x, 16) for x in CABEZA + ["00"] * (140 - len(CABEZA) - len(COLA)) + COLA]
fallas = []


def revisar(cond, texto):
    if not cond:
        fallas.append(texto)


# Formato
datos = stomp.unpack7(RAW)
revisar(stomp.pack7(datos, len(RAW)) == RAW, "empaquetar de vuelta da lo mismo")
p = stomp.leer_patch(datos)
revisar(p["nombre"] == "Yantra1" and p["cantidad"] == 3, f"nombre y cantidad: {p['nombre']} {p['cantidad']}")
pos = p["posiciones"]
revisar([(s["fx"], s["on"]) for s in pos[:4]] == [(495, True), (496, False), (489, False), (0, False)], "efectos")
revisar(pos[0]["v"] == [0, 108, 45, 60, 30, 0, 50, 1, 1], f"GRDELAY de fábrica: {pos[0]['v']}")
revisar(pos[1]["v"][:8] == [0, 109, 70, 50, 40, 0, 50, 100], f"Sweep de fábrica: {pos[1]['v']}")

cadena = [{"fx": s["fx"], "on": s["on"], "v": s["v"][:len(stomp_efectos.efecto(s["fx"])[2])]} if s["fx"] else
          {"fx": 0, "on": False, "v": []} for s in pos]
revisar(stomp.armar_patch(datos, cadena) == datos, "armar la misma cadena deja el patch igual")

# Otra cadena: GRDELAY en 1/4 y Takeoff en la 2; cantidad 2 y lo demás vacío.
nueva = [{"fx": 495, "on": True, "v": [2, 109, 60, 60, 30, 0, 50, 1, 1]}, {"fx": 494, "on": False, "v": []}]
armado = stomp.leer_patch(stomp.armar_patch(datos, nueva))
revisar(armado["cantidad"] == 2, "cantidad 2")
revisar(armado["posiciones"][0]["v"] == [2, 109, 60, 60, 30, 0, 50, 1, 1], "valores escritos")
revisar(armado["posiciones"][1]["fx"] == 494 and armado["posiciones"][1]["v"][:9] == [q[2] for q in stomp_efectos.efecto(494)[2]],
        "Takeoff con sus perillas de fábrica")
revisar(all(s["fx"] == 0 for s in armado["posiciones"][2:]), "el resto vacío")
revisar(armado["nombre"] == "Yantra1", "la cabecera queda")
# Scrub Pos (hasta 600) cabe en la primera perilla.
revisar(stomp.leer_patch(stomp.armar_patch(datos, [{"fx": 490, "on": True, "v": [600]}]))["posiciones"][0]["v"][0] == 600, "600 en la perilla 1")

# Mensajes
revisar(stomp.parametro(0, 2, 103) == [0x52, 0, 0x61, 0x31, 0, 3, 0x67, 0], "perilla 2 = parámetro 3")
revisar(stomp.parametro(1, 0, 1) == [0x52, 0, 0x61, 0x31, 1, 0, 1, 0], "on/off = parámetro 0")
revisar(stomp.parametro(0, 1, 600)[-2:] == [600 & 0x7F, 600 >> 7], "valor de 14 bits")
revisar(stomp.guardar_en(49) == [0x52, 0, 0x61, 0x32, 1, 0, 0, 48, 0, 0, 0, 0, 0], "guardar en el 49 = índice 48")

# Catálogo
grd = stomp_efectos.efecto(495)[2]
revisar(stomp_efectos.etiqueta(grd[1], 109) == "1/4" and stomp_efectos.etiqueta(grd[1], 113) == "2 compases", "notas de GRDELAY")
revisar(stomp_efectos.etiqueta(stomp_efectos.efecto(502)[2][0], 100) == "0", "DJFilter centrado")
revisar(stomp_efectos.etiqueta(stomp_efectos.efecto(494)[2][1], 2) == "4 compases", "Takeoff 4 compases")
revisar(len(stomp_efectos.catalogo()) == 18, "18 efectos")

# Configuración y escenas
cfg = normalizar(ejemplo(True))
cfg["stomp"].update(activo=True, cadena=json.dumps(nueva), presets=json.dumps([{"nombre": "Dub", "cadena": nueva}]))
cfg = normalizar(cfg)
revisar(stomp.cadena_de(cfg["stomp"]["cadena"])[0]["v"][1] == 109, "la cadena se guarda")
foto = forma.foto(cfg)["stomp"]
revisar("cadena" in foto and "presets" not in foto and "puerto" not in foto and "borrador" not in foto, f"la escena guarda la cadena: {sorted(foto)}")

# Stomp del tema y propio por escena
viejo = normalizar(ejemplo(True))
viejo_raw = dict(viejo, stomp=dict(viejo["stomp"], activo=True, modo="patch", patch=5))
del viejo_raw["stomp_tema"]
revisar(normalizar(viejo_raw)["stomp_tema"]["patch"] == 5, "una configuración de antes: el Stomp del tema es el que suena")
tema = dict(cfg, stomp_tema=dict(cfg["stomp_tema"], activo=True, modo="patch", patch=12))
del_tema = forma.escena_de(dict(tema, stomp=dict(tema["stomp"], propio=False)), "Tema")
propia = forma.escena_de(dict(tema, stomp=dict(tema["stomp"], propio=True, modo="patch", patch=30)), "Propia")
antigua = dict(del_tema, datos=json.dumps({k: v for k, v in json.loads(del_tema["datos"]).items() if k != "stomp"}))
revisar(forma.mezclar(tema, del_tema)["stomp"]["patch"] == 12, "escena del tema: el del tema")
revisar(forma.mezclar(tema, propia)["stomp"]["patch"] == 30 and forma.mezclar(tema, propia)["stomp"]["propio"], "escena propia: la suya")
revisar(forma.mezclar(tema, antigua)["stomp"]["patch"] == 12, "escena de antes (sin Stomp): el del tema")
tema2 = dict(tema, stomp_tema=dict(tema["stomp_tema"], patch=40))
revisar(forma.mezclar(tema2, del_tema)["stomp"]["patch"] == 40 and forma.mezclar(tema2, propia)["stomp"]["patch"] == 30,
        "cambiar el del tema cambia las escenas del tema y no la propia")

# Sets de fábrica: perillas válidas y dentro de rango
for s_ in stomp_efectos.sets():
    for c in s_["cadena"]:
        info = stomp_efectos.efecto(c["fx"])
        revisar(len(c["v"]) == len(info[2]) and all(0 <= v <= q[1] for v, q in zip(c["v"], info[2])), f"set {s_['nombre']}")
    revisar(len(s_["cadena"]) <= 3, f"set {s_['nombre']}: hasta 3 efectos")
lead = next(s_ for s_ in stomp_efectos.sets() if s_["clave"] == "lead_eco")
revisar(stomp_efectos.etiqueta(stomp_efectos.efecto(495)[2][1], lead["cadena"][1]["v"][1]) == "1/16.", "lead: eco 1/16.")
revisar(stomp_efectos.etiqueta(stomp_efectos.efecto(480)[2][0], 54) == "+12 st", "DualShft +12")

# El pedal: cadena nueva → borrador; solo perillas → mensajes 31.
import mido  # noqa: E402  (el falso)

stomp.ESPERA_GUARDAR = 0
st = stomp.Stomp(lambda: None)
st._parar.set()
enviados = []


class Pedal:
    name = "ZOOM MS Series"

    def send(self, msg):
        enviados.append(msg)


st.salida = Pedal()
st.base, st._largo = list(datos), len(RAW)
st.aplicar(dict(cfg["stomp"]))
tipos = [(m.type, list(m.data[3:4]) if m.type == "sysex" else m.program) for m in enviados]
revisar(("sysex", [0x28]) in tipos and ("sysex", [0x32]) in tipos and ("program_change", 49) in tipos, f"escribe el borrador: {tipos}")
escrito = next(m for m in enviados if m.type == "sysex" and m.data[3] == 0x28)
revisar(stomp.leer_patch(stomp.unpack7(list(escrito.data[4:])))["posiciones"][0]["v"][1] == 109, "lo escrito tiene el 1/4")
enviados.clear()
otra = json.loads(cfg["stomp"]["cadena"])
otra[0]["v"][1] = 103
st.aplicar(dict(cfg["stomp"], cadena=json.dumps(otra)))
cambios = [list(m.data) for m in enviados if m.type == "sysex" and m.data[3] == 0x31]
revisar(cambios == [stomp.parametro(0, 2, 103)] and not any(m.type == "program_change" for m in enviados),
        f"solo la perilla cambiada, en vivo: {cambios}")
enviados.clear()
st.aplicar(dict(cfg["stomp"], modo="patch", patch=7))
revisar([m.program for m in enviados if m.type == "program_change"] == [7], "modo patch: Program Change")
enviados.clear()
st.aplicar(dict(cfg["stomp"], activo=False, modo="patch", patch=9))
revisar(not enviados, "apagado no toca el pedal")

print("fallas:", "; ".join(fallas) if fallas else "ninguna")
