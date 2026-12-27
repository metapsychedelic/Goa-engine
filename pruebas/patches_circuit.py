"""Los sintes de la Circuit según el patch que suena (goa/patches_circuit.py).

  python3 -m pruebas.patches_circuit [pack.circuittrackspack ...]
"""

import copy
import io
import json
import os
import sys
import tempfile
import threading
import zipfile
from pathlib import Path

os.environ.setdefault("GOA_PATCHES", os.path.join(tempfile.mkdtemp(), "patches_circuit.json"))
from goa import estudio, fx_circuit, goapsy, lector_circuit as lc, patches_circuit as pc  # noqa: E402
from goa.main import Puertos  # noqa: E402
from pruebas.goapsy import config, correr  # noqa: E402


def ok(cond, texto):
    print(("  ok   " if cond else "  FALLA ") + texto)
    return bool(cond)


def patch(nombre, modo=1, glide=0, corte=0, macro=5, punto=40, encabezado=9):
    p = bytearray(340)
    p[:16] = nombre.ljust(16).encode()
    p[32], p[33], p[64], p[69], p[74] = modo, glide, corte, 64, 64
    for k in range(8):
        for j in range(4):
            p[204 + 17 * k + 4 + 4 * j] = 64
    if macro:
        b = 204 + 17 * (macro - 1)
        p[b] = punto
        p[b + 1:b + 5] = bytes((21, 0, 127, 127))
    return b"\xf0" + bytes(encabezado - 1) + bytes(p) + b"\xf7"


def pack(patches, nombre="Prueba"):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("index.json", json.dumps({"name": nombre, "patches": [{"name": "x", "url": f"patches/{k}.syx"} for k in range(len(patches))]}))
        for k, x in enumerate(patches):
            z.writestr(f"patches/{k}.syx", x)
    return b.getvalue()


class Puerto:
    name = "Circuit"

    def __init__(self):
        self.msgs = []

    def send(self, m):
        self.msgs.append(m)


class CircuitFalsa(lc.Conexion):
    """Una Circuit que contesta como la de verdad: el sonido puesto en cada sinte y sus patches guardados."""

    def __init__(self, patches, tope=128, lenta=(), muda=False):
        import queue
        self.mido = self
        self.llegan = queue.Queue()
        self.guardados = [tuple(p[-341:-1]) for p in patches]
        self.puesto = {0: self.guardados[2], 1: self.guardados[4]}
        self.tope, self.lenta, self.muda, self.programas, self.cerrada = tope, dict.fromkeys(lenta, 1), muda, [], False
        self.salida = self

    def Message(self, tipo, **k):
        return (tipo, k)

    def send(self, m):
        tipo, k = m
        if tipo == "program_change":
            self.programas.append(k["program"])
            if k["program"] < self.tope and not self.lenta.get(k["program"]):
                self.puesto[k["channel"]] = self.guardados[k["program"]]
        elif k["data"][5] == lc.PEDIR and not self.muda:
            c = k["data"][6]
            self.llegan.put(lc.CABEZA + (0, c, 0) + self.puesto[c])
            if self.programas and self.lenta.pop(self.programas[-1], 0):     # cargó tarde: la próxima ya está
                self.puesto[0] = self.guardados[self.programas[-1]]
        elif k["data"][5] == lc.PONER:
            self.puesto[k["data"][6]] = tuple(k["data"][8:])

    def cerrar(self):
        self.cerrada = True


def lectura(todo):
    print("\nLeer de la Circuit")
    lc.PAUSA = lc.CARGA = 0
    muchos = [patch(f"P{k}", punto=k % 100, encabezado=9) for k in range(128)]
    ci = CircuitFalsa(muchos, lenta=(7,))
    editado = list(ci.puesto[0])
    editado[64] = 99
    ci.puesto[0] = tuple(editado)
    ad, candado = pc.Adaptador(), threading.RLock()
    pc.sumar("Viejo", [pc.leer_patch(p) for p in muchos])
    pc.cambiar({"patch": 9, "octava": 1})
    lector = lc.Lector(lambda: ci)
    lector.empezar("todos", candado, ad, lambda: False).join()
    e = pc.estado(ad)
    todo &= ok(not lector.estado["error"] and e["usar"] == lc.NOMBRE and e["nombres"] == [f"P{k}" for k in range(128)], "los 128, aunque uno cargue tarde")
    todo &= ok(ci.puesto[0] == tuple(editado) and ci.programas[-1] == 2 and ci.cerrada, "devuelve al Synth 1 el sonido que tenía, con sus cambios sin guardar")
    todo &= ok(ad.patch == {0: 2, 1: 4}, "queda sabiendo qué patch suena en cada sinte")
    todo &= ok(pc.ajuste(8) == {"octava": 1, "fuerza": -1}, "la octava que le pusiste a un patch sigue")
    ci.puesto[1] = ci.guardados[70]
    n = len(ci.programas)
    lector.empezar("actual", candado, ad, lambda: True).join()
    todo &= ok(ad.patch == {0: 2, 1: 70} and len(ci.programas) == n, "«qué patch suena» pregunta sin cambiar nada, también tocando")
    todo &= ok(len(lc.leer_todos(CircuitFalsa(muchos, tope=64))[0]) == 64, "si la máquina solo cambia hasta el 64, guarda 64")
    try:
        lector.empezar("todos", candado, ad, lambda: True)
        todo &= ok(False, "tocando no lee")
    except ValueError:
        todo &= ok(True, "tocando no lee los 128")
    ci = CircuitFalsa(muchos)
    antes = ci.puesto[0]
    cuenta = iter(range(1000))
    lector.empezar("todos", candado, ad, lambda: next(cuenta) > 10).join()
    todo &= ok("Se cortó" in lector.estado["error"] and ci.puesto[0] == antes and len(pc.cargar()["packs"][lc.NOMBRE]) == 128, "si le das play a mitad se corta, devuelve el sonido y no pisa lo leído")
    ci = CircuitFalsa(muchos, muda=True)
    ci.pedir = lambda c: lc.Conexion.pedir(ci, c, espera=0.01)
    lector.empezar("todos", candado, ad, lambda: False).join()
    todo &= ok("no contestó" in lector.estado["error"] and not ci.programas and not lector.estado["leyendo"], "si no contesta lo dice, sin tocarle el patch")
    return todo


def main():
    todo = True
    print("El pack")
    datos = pack([patch("Uno", punto=12, glide=90), patch("Dos", modo=2, corte=80, macro=0, encabezado=11), patch("Tres", macro=3, punto=100)])
    nombre, lista = pc.leer_pack(datos)
    todo &= ok(nombre == "Prueba" and [p["n"] for p in lista] == ["Uno", "Dos", "Tres"], "lee los nombres (sysex de 350 y 352 bytes)")
    todo &= ok([(p["cc"], p["punto"]) for p in lista] == [(84, 12), (74, 80), (82, 100)], "sabe por dónde se abre el filtro de cada uno y en qué punto viene")
    todo &= ok(lista[0]["glide"] == 90 and [p["modo"] for p in lista] == [1, 2, 1], "modo y glide")
    malos = 0
    for x in (b"nada", pack([b"\xf0corto\xf7"]), pack([])):
        try:
            pc.leer_pack(x)
        except ValueError:
            malos += 1
    todo &= ok(malos == 3, "un archivo que no es un pack se rechaza")

    print("\nAdaptar")
    pt = Puertos(["Circuit", "MC-101"])
    ci, mc = Puerto(), Puerto()
    pt.abiertos = {"Circuit": ci, "MC-101": mc}

    def manda(*a, a_donde=ci):
        a_donde.msgs.clear()
        pt.enviar(*a)
        return [(m.type, *[getattr(m, k) for k in ("note", "velocity", "control", "value", "program") if hasattr(m, k)]) for m in a_donde.msgs]
    todo &= ok(manda("Circuit", "control_change", 0, 74, 50) == [("control_change", 74, 50)], "sin saber el patch, el filtro sale como siempre")
    pc.sumar(nombre, lista)
    manda("Circuit", "program_change", 0, 0, 0)
    todo &= ok(manda("Circuit", "control_change", 0, 74, 67) == [("control_change", 84, 35)], "con el patch 1, el filtro sale por su macro")
    todo &= ok(manda("Circuit", "control_change", 0, 74, 0) + manda("Circuit", "control_change", 0, 74, 127) == [("control_change", 84, 0), ("control_change", 84, 127)], "cerrado y abierto son los mismos")
    todo &= ok(manda("Circuit", "control_change", 0, 74, pc.Reposo(110)) == [("control_change", 84, 12)], "el reposo vuelve al punto del patch, no a 110")
    manda("Circuit", "control_change", 0, 74, pc.Fijo(90))
    todo &= ok(manda("Circuit", "control_change", 0, 74, pc.Reposo(110)) == [("control_change", 84, pc.filtro(90, 12))], "si fijaste un corte para el patch, vuelve a ese")
    manda("Circuit", "program_change", 0, 2, 0)
    todo &= ok(manda("Circuit", "control_change", 0, 74, pc.Reposo(110)) == [("control_change", 82, 100)], "al cambiar de patch cambia la macro y su punto")
    todo &= ok(manda("Circuit", "control_change", 1, 74, 50) == [("control_change", 74, 50)] and manda("Circuit", "control_change", 15, 74, 50) == [("control_change", 74, 50)], "el otro sinte y el filtro maestro no se tocan")
    todo &= ok(manda("MC-101", "control_change", 0, 74, 50, a_donde=mc) + manda("MC-101", "note_on", 0, 60, 96, a_donde=mc) == [("control_change", 74, 50), ("note_on", 60, 96)], "las otras máquinas tampoco")
    curva = [pc.filtro(v, 12) for v in range(128)]
    todo &= ok(curva == sorted(curva) and curva[0] == 0 and curva[-1] == 127, "la curva siempre sube")

    print("\nFuerza y octava")
    auto = [pc.meta_general({"sensible": s}, -1) for s in (0, 40)]
    todo &= ok(auto == [120, 104] and pc.meta_general(None, -1) == 0, "automática: 120, o 104 si el patch responde a la fuerza; sin saber el patch no la toca")
    todo &= ok([manda("Circuit", "note_on", 0, 60, v)[-1][2] for v in (48, 96, 124, 127)] == [60, 120, 126, 127], "96 sale como 120 y el resto en proporción")
    manda("Circuit", "note_off", 0, 60, 0)
    pc.cambiar({"patch": 3, "octava": 1, "fuerza_patch": 100})
    a = manda("Circuit", "note_on", 0, 60, 96)
    pc.cambiar({"patch": 3, "octava": 0})
    b = manda("Circuit", "note_off", 0, 60, 0)
    todo &= ok(a == [("note_on", 72, 100)] and b[0][:2] == ("note_off", 72), "octava y fuerza propias del patch; la nota se apaga aunque cambies la octava sonando")
    pc.cambiar({"adaptar": False})
    todo &= ok(manda("Circuit", "note_on", 0, 60, 96) + manda("Circuit", "control_change", 0, 74, 50) == [("note_on", 60, 96), ("control_change", 74, 50)], "apagado: todo sale tal cual")
    pc.cambiar({"adaptar": True, "patch": 3, "fuerza_patch": -1})
    manda("Circuit", "program_change", 15, 3, 0)
    todo &= ok(pt.circuit.patch == {0: None, 1: None}, "al cambiar de proyecto deja de suponer el patch")
    pt.circuit.ver("program_change", 1, 0)
    pt.circuit.ver("control_change", 1, 84, 55)
    todo &= ok(manda("Circuit", "control_change", 1, 74, pc.Reposo(1)) == [("control_change", 84, 55)], "si la Circuit avisa el patch o mueves su macro, lo sigue")

    print("\nDe punta a punta")

    def por_puertos(ev):
        ci.msgs.clear()
        pt.enviar("Circuit", "program_change", 0, 0, 0)
        for _t, _s, tipo, _c, n, v in ev:
            pt.enviar("Circuit", tipo, 0, n, v)
        return [m for m in ci.msgs if m.type == "control_change"]
    cfg = config(goapsy_filtro="rampa")
    ev, _ = correr(cfg, 3)
    m = por_puertos(ev)
    todo &= ok(m and all(x.control == 84 for x in m) and m[-1].value == 12, "Goa to Psytrance: su filtro va por la macro y al parar vuelve al patch")

    def otro(mm):
        c = copy.deepcopy(cfg)
        c["secuencia"][0]["estilo"] = "rolling"
        mm.aplicar_config(c)
    ev, _ = correr(cfg, 4, otro)
    todo &= ok(por_puertos(ev)[-1].value == 12, "también al cambiar de estilo")
    todo &= ok(all(isinstance(v, pc.Fijo) for _k, _v, l in fx_circuit.de_sinte({"s1_macro5": 80}, 1) for _c, v in l), "la macro fijada en los efectos queda como punto")
    fila = estudio.capturar(cfg, "sec0", 8, ajustes={"estilo": "goapsy", "seed": "A"})
    todo &= ok(bool(fila["notas"]) and goapsy.modula("A", {}, "Circuit")["filas"][0]["cc"] == 74, "el clip del Estudio guarda el filtro en la escala de Yantra")
    todo &= ok(json.loads(json.dumps(pc.estado(pt.circuit)))["nombres"][0] == "Uno", "el estado para la app")

    todo &= lectura(todo)

    for ruta in sys.argv[1:]:
        nombre, lista = pc.leer_pack(Path(ruta).read_bytes())
        print(f"\n{nombre}: {len(lista)} patches, {sum(p['cc'] != 74 for p in lista)} con el filtro en una macro, "
              f"{sum(p['modo'] < 2 for p in lista)} mono, {sum(p['glide'] > 0 for p in lista)} con glide, {sum(p['sensible'] > 0 for p in lista)} sensibles a la fuerza")
        todo &= ok(len(lista) == 128 and all(p["n"] for p in lista), "los 128 con nombre")
    print("\nTODO OK" if todo else "\nHAY FALLAS")
    return 0 if todo else 1


if __name__ == "__main__":
    sys.exit(main())
