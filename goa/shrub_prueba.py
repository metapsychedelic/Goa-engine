"""`goa-ports --fm1`: toca en la FM-1 (Shrub) sonidos armados desde cero, para confirmar que recibe todo y elegir los que sirven."""
import json
import random
import time
from pathlib import Path

import mido

from . import shrub

BPM = 142
FAVORITOS = Path.home() / "fm1_favoritos.json"
FRASE = (54, 54, 66, 57, 54, 61, 54, 60, 54, 54, 66, 57, 61, 60, 57, 55)
# Cuatro sonidos imposibles de confundir: si los cuatro calzan, la FM-1 recibe tablas, filtro, envolventes y conexiones.
PRUEBAS = [
    ("Un tono suave y redondo, parejo", {"a_nivel": 0, "sub": .85, "sub_oct": 0, "vol": .6}, []),
    ("Una sierra brillante que se apaga rápido en cada nota (filtro que se cierra)", {"a_tabla": "BASIC MG", "a_pos": .2, "corte": shrub.hz(250), "reso": .35, "env2": .76, "e2_a": 0, "e2_d": shrub.seg(.15), "vol": .55}, []),
    ("Una nota larga con voz de coro que va cambiando de vocal", {"a_tabla": "OOH YAH OO", "l1": "bar", "l1_lado": .5, "vol": .7}, [["LFO 1", "A WT POS", .9, 0]]),
    ("Golpes cortos de ruido, sin nota", {"a_nivel": 0, "ruido": .8, "e1_a": 0, "e1_d": shrub.seg(.06), "e1_s": 0, "e1_r": shrub.seg(.03), "vol": .55}, []),
]


def mandar(out, canal, ps):
    for i, (cc, v) in enumerate(shrub.como_cc(ps)):
        out.send(mido.Message("control_change", channel=canal, control=cc, value=v))
        if i % 16 == 15:
            time.sleep(.001)


def poner(out, canal, parche, base=0, propias=()):
    if base:
        out.send(mido.Message("program_change", channel=canal, program=max(1, min(128, base)) - 1))
        time.sleep(.25)
    mandar(out, canal, shrub.pares(parche, propias) + [[394, round((BPM - 20) / 280 * 16383)]])
    time.sleep(.15)


def tocar(out, canal, tipo):
    paso = 60 / BPM / 4
    notas = [(FRASE[0], 64)] if tipo in ("rise", "larga") else [(FRASE[0], 16), (FRASE[5], 16)] if tipo in ("morph", "fx") else [(n, 1) for n in FRASE * 2]
    for i, (n, largo) in enumerate(notas):
        out.send(mido.Message("note_on", channel=canal, note=n, velocity=112 if i % 4 == 0 else 92))
        try:
            time.sleep(paso * largo * .75)
        finally:                                     # Ctrl+C a la mitad no deja la nota pegada
            out.send(mido.Message("note_off", channel=canal, note=n, velocity=0))
        time.sleep(paso * largo * .25)


def guardar(parche, ruta=FAVORITOS):
    try:
        lista = json.loads(ruta.read_text())
    except (OSError, ValueError):
        lista = []
    lista.append(parche)
    ruta.write_text(json.dumps(lista, ensure_ascii=False, indent=1))
    return len(lista)


AYUDA = "Enter = otro · r = repetir · g = guardar · + o - = más o menos aventura · q = salir\n" + " · ".join(f"{i} {shrub.NOMBRES[t]}" for i, t in enumerate(shrub.TIPOS, 1))


def correr(out, canal, base=0, pide=input, propias=()):
    print(f"FM-1 con Shrub, canal {canal + 1}" + (f", preset base {base}" if base else "") + ". Nada se guarda en la máquina.")
    print(f"Con {len(propias)} tablas tuyas, de {propias[0]['n']} a {propias[-1]['n']}.\n" if propias else
          "Sin tablas tuyas. Si la FM-1 tiene tablas cargadas por ti, agrega --tablas: sin eso suenan otras.\n")
    try:
        print("Primero, cuatro sonidos de prueba. ¿Se oye lo que dice?")
        for i, (que, v, mods) in enumerate(PRUEBAS, 1):
            poner(out, canal, {"v": v, "mods": mods}, base, propias)
            print(f"  {i}. {que}")
            tocar(out, canal, "larga" if i in (1, 3) else "lead")
            if pide("     Enter para seguir, q para salir: ").strip().lower() == "q":
                return
        print("\nAhora, sonidos al azar.\n" + AYUDA)
        tipo, aventura, parche = "lead", 50, None
        while True:
            if parche is None:
                parche = shrub.generar(tipo, f"{random.randrange(16 ** 4):04X}", aventura, propias)
                poner(out, canal, parche, base, propias)
                print(f"\n{shrub.NOMBRES[tipo]} · seed {parche['seed']} · aventura {aventura} · {parche['v']['a_tabla']}"
                      + (" (tuya)" if parche["v"]["a_tabla"] in [t["n"] for t in propias] else ""))
            tocar(out, canal, tipo)
            r = pide("> ").strip().lower()
            if r == "q":
                return
            if r == "g":
                print(f"Guardado ({guardar(parche)} en {FAVORITOS})")
            elif r in ("+", "-"):
                aventura = max(0, min(100, aventura + (20 if r == "+" else -20)))
                parche = None
            elif r.isdigit() and 1 <= int(r) <= len(shrub.TIPOS):
                tipo, parche = shrub.TIPOS[int(r) - 1], None
            elif r == "":
                parche = None
            elif r != "r":
                print(AYUDA)
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        out.send(mido.Message("control_change", channel=canal, control=123, value=0))
