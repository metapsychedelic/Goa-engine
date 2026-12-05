"""Biblioteca de MIDIs: el analizador (pistas separadas, tonalidad, tipo, grados) y el estilo
«biblioteca» en el motor (sigue la nota larga y la armonía, muta, «como viene», notas exactas).

  python3 -m pruebas.biblioteca
"""

import json
import os
import struct
import sys
import tempfile
import tomllib
from pathlib import Path

from goa.motor import REGISTRO_MELODICO
from goa import biblioteca, generador
from goa.config import normalizar
from goa.escalas import ESCALAS

from .simular import correr

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))
import biblioteca_midi  # noqa: E402


def ok(cond, texto):
    print(("  ok   " if cond else "  FALLA ") + texto)
    return cond


# --- MIDIs de prueba ---------------------------------------------------------------------------

def _vl(n):
    b = [n & 0x7F]
    n >>= 7
    while n:
        b.insert(0, (n & 0x7F) | 0x80)
        n >>= 7
    return bytes(b)


def _pista(nombre, notas, canal=0):
    ev = []
    for paso, largo, nota, vel in notas:
        ev += [(paso * 120, 0x90 | canal, nota, vel), ((paso + largo) * 120, 0x80 | canal, nota, 0)]
    ev.sort(key=lambda e: (e[0], e[1] & 0xF0 == 0x90))
    datos, t = b"\x00\xff\x03" + _vl(len(nombre)) + nombre.encode(), 0
    for tt, st, n, v in ev:
        datos += _vl(tt - t) + bytes([st, n, v])
        t = tt
    datos += b"\x00\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(datos)) + datos


def _midi(ruta, pistas):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(b"MThd" + struct.pack(">IHHH", 6, 1, len(pistas), 480) + b"".join(pistas))


def _clip(id_, tipo, notas, escala="menor", compases=1, pk="Prueba"):
    """notas: (paso, largo, grado, octava, st, vel)."""
    return {"id": id_, "n": id_, "pk": pk, "tipo": tipo, "tags": [], "tonica": "C", "escala": escala,
            "compases": compases, "bpm": 140, "voces": {"alta": [list(n) for n in notas]}}


# Un riff en do menor: do, mi♭, sol, re (grados 0, 2, 4, 1) y un si natural cromático (grado 6 + 1).
RIFF = _clip("riff1", "riff", [(0, 1, 0, 0, 0, 120), (2, 1, 2, 0, 3, 90), (4, 2, 4, 0, 7, 90),
                               (8, 1, 1, 0, 2, 90), (12, 1, 6, 0, 11, 90)])
BAJO = _clip("bajo1", "bajo", [(p, 1, 0, 0, 0, 100) for p in range(16) if p % 4], pk="Otro")
LARGO = _clip("largo1", "largas", [(0, 16, 0, 0, 0, 100), (16, 16, 4, 0, 7, 100), (32, 16, 2, 0, 3, 100),
                                   (48, 16, 1, 0, 2, 100)], compases=4)


def config(_pads=False, **extra):
    with open(RAIZ / "config.ejemplo.toml", "rb") as f:
        cfg = tomllib.load(f)
    cfg["musica"].update({"tonica": "F", "escala": "frigio", "seguir_pads": _pads})
    s = cfg["secuencia"][0]
    s.update({"estilo": "biblioteca", "posicion": "todos", "densidad": 1.0, "armonia": "libre", "activa": True,
              "mutacion": 0, "mutacion_ritmo": 0, "swing": 0, "acentos": 0, "slide": 0, "saltos": 0, "repeticion": 0,
              "largas": 0, "gate_random": 0, "vel_random": 0, "filtro": False, "deslices": 0, "semitono": 0,
              "corrimiento": 0, "raga": "", "doble": "", "octava": 0, "relacion": "unisono", "escala_color": "",
              "bib_clip": "riff1"})
    s.update(extra)
    for o in cfg["secuencia"][1:]:
        o["activa"] = False
    for m in ("pads", "bajo", "dialogo", "fx", "texturas", "tocado", "obertura", "looper"):
        if isinstance(cfg.get(m), dict) and not (m == "pads" and _pads):
            cfg[m]["activo"] = False
    if _pads:
        cfg["pads"].update({"activo": True, "cambia_cada": 1, "progresion": "i_bVI_bVII", "disparo": 0})
    return normalizar(cfg)


def tocar(compases=4, nota_larga=41, cambio=None, _pads=False, **extra):
    """Notas que toca la secuencia A. `cambio` = (compás, otra nota larga)."""
    cfg = config(_pads, **extra)
    eventos = {0: ("on", nota_larga)}
    if cambio:
        eventos[cambio[0] * 16 - 1] = ("off", nota_larga)
        eventos[cambio[0] * 16] = ("on", cambio[1])
    salida = correr(cfg, eventos, compases=compases)
    sal = cfg["secuencia"][0]["salida"]
    return [(t // 6, n) for t, s, tipo, _, n, v in salida if s == sal and tipo == "note_on"]


def main():
    todo = True
    carpeta = Path(tempfile.mkdtemp())

    print("Analizador de MIDIs (herramientas/biblioteca_midi.py)")
    bajo = [(i * 4 + k, 1, 33, 100) for i in range(8) for k in (1, 2, 3)]                 # la, rolling
    arpegio = [(i, 1, [69, 72, 76, 69, 72, 74][i % 6], 100) for i in range(32)]
    acordes = [(0, 16, 57, 90), (0, 16, 60, 90), (0, 16, 64, 90), (16, 16, 55, 90), (16, 16, 58, 90), (16, 16, 62, 90)]
    _midi(carpeta / "Big EDM - Psytrance Chakra" / "Kit Am 140 bpm.mid",
          [_pista("Bass", bajo), _pista("Arp", arpegio), _pista("Chords", acordes, 1)])
    _midi(carpeta / "Big EDM - Psytrance Chakra" / "Uno solo.mid", [_pista("", [(0, 1, 60, 100)] * 1 + [(4, 1, 63, 100)])])
    (carpeta / "roto.mid").write_bytes(b"esto no es un midi")
    datos = biblioteca_midi.analizar(str(carpeta))
    kit = [c for c in datos["clips"] if c["n"].startswith("Kit Am")]
    todo &= ok(len(kit) == 3, "un MIDI de 3 pistas da 3 clips separados")
    tipos = {c["n"].split(" · ")[1]: c["tipo"] for c in kit}
    todo &= ok(tipos == {"Bass": "bajo", "Arp": "arpegio", "Chords": "acordes"}, f"cada pista con su tipo ({tipos})")
    todo &= ok(all(c["tonica"] == "A" and c["tono_de"] == "nombre" for c in kit), "la tónica sale del nombre (Am)")
    todo &= ok(all(c["pk"] == "Chakra" for c in kit), "el pack sale de la carpeta")
    b = next(c for c in kit if c["tipo"] == "bajo")
    todo &= ok(all(n[2] == 0 and n[4] == 0 for n in b["voces"]["alta"]) and "rolling" in b["tags"],
               "el bajo en la tónica queda en el grado 0 y se reconoce rolling")
    a = next(c for c in kit if c["tipo"] == "acordes")
    todo &= ok(set(a["voces"]) == {"alta", "baja"}, "los acordes guardan una voz alta y una baja")
    todo &= ok(len(datos["errores"]) == 1 and "roto" in datos["errores"][0], "un archivo roto se anota y no frena el resto")
    todo &= ok(biblioteca_midi.tonica_del_nombre("Big_EDM_Bass_Loop10_C#_minor")[0] == 1
               and biblioteca_midi.tonica_del_nombre("004 Midi 140bpm F# - ANALOG")[0] == 6
               and biblioteca_midi.tonica_del_nombre("WA Chord 3 Em 140 bpm")[0] == 4
               and biblioteca_midi.tonica_del_nombre("002 (a) Bass midi - APEXPSY Zenhiser") is None,
               "lee la tónica de los nombres de los packs (C#_minor, 140bpm F#, Em) y no inventa una")

    print("\nBiblioteca en el motor (goa/biblioteca.py)")
    ruta = carpeta / "biblioteca.json"
    biblioteca._RUTA = ruta
    todo &= ok(biblioteca.resumen()["total"] == 0 and not any(p["suena"] for p in generador.generar("x", "biblioteca")),
               "sin biblioteca: un compás en silencio, sin errores")
    try:
        biblioteca.guardar(json.dumps({"hola": 1}))
        todo &= ok(False, "un JSON que no es biblioteca se rechaza")
    except ValueError:
        todo &= ok(not ruta.exists(), "un JSON que no es biblioteca se rechaza y no se escribe")
    res = biblioteca.guardar(json.dumps({"version": 1, "clips": [RIFF, BAJO, LARGO, {"id": "malo"}]}))
    todo &= ok(res["total"] == 3 and res["tipos"]["riff"] == 1, "se guarda y descarta los clips mal formados")
    op = biblioteca.opciones({"bib_clip": "riff1"})
    pat, clip = biblioteca.patron("s", op)
    todo &= ok(len(pat) == 16 and [i for i, p in enumerate(pat) if p["suena"]] == [0, 2, 4, 8, 12],
               "el patrón pone cada nota en su semicorchea")
    todo &= ok(pat[4].get("sostener") == 2 and pat[0]["acento"] and not pat[2]["acento"],
               "las notas largas se sostienen y la más fuerte lleva acento")
    elegidos = {biblioteca.elegir(f"s{k}", biblioteca.opciones({"bib_tipo": "bajo"}))["id"] for k in range(20)}
    todo &= ok(elegidos == {"bajo1"}, "sin clip fijado, la seed elige entre los del tipo")
    varios = {biblioteca.elegir(f"s{k}", biblioteca.opciones({}))["id"] for k in range(40)}
    todo &= ok(len(varios) == 3 and biblioteca.elegir("s7", biblioteca.opciones({}))["id"]
               == biblioteca.elegir("s7", biblioteca.opciones({}))["id"], "la misma seed, el mismo clip; otra seed, otro")
    pat, _ = biblioteca.patron("s", biblioteca.opciones({"bib_clip": "largo1", "bib_desde": 2, "bib_compases": 1}))
    todo &= ok(len(pat) == 16 and pat[0]["grado"] == 2, "un tramo: 1 compás desde el compás 3")
    todo &= ok(len(biblioteca.lista("riff")) == 1 and "voces" in biblioteca.lista()[0], "la lista para la app")

    print("\nSigue la armonía")
    f2 = 41 + REGISTRO_MELODICO   # fa (la tónica), en el registro de los leads
    esc = ESCALAS["frigio"]
    notas = tocar(compases=1)
    esperado = [f2 + esc[g] for g in (0, 2, 4, 1, 6)]
    todo &= ok([n for _, n in notas] == esperado,
               f"en la escala del tema (fa frigio): los grados del MIDI sobre la nota larga {[n for _, n in notas]}")
    notas = tocar(compases=1, bib_notas="exactas")
    todo &= ok([n for _, n in notas] == [f2 + st for st in (0, 3, 7, 2, 11)],
               "con «notas exactas»: los intervalos del MIDI (re natural, si natural) sobre la nota larga")
    notas = tocar(compases=2, cambio=(1, 46))   # la nota larga pasa a si♭: solo dispara
    segundo = [n for p, n in notas if p >= 16]
    todo &= ok(segundo == [n for p, n in notas if p < 16],
               "cuando cambia la nota larga, el loop sigue en la tónica (la Circuit solo dispara)")
    notas = tocar(compases=2, cambio=(1, 46), bib_notas="exactas")
    segundo = [n for p, n in notas if p >= 16]
    todo &= ok(segundo == [f2 + st for st in (0, 3, 7, 2, 11)], "también con notas exactas")
    quietos = [n for _, n in tocar(compases=8)]
    con_pads = [n for _, n in tocar(compases=8, _pads=True)]
    todo &= ok(con_pads != quietos and con_pads[:5] == quietos[:5],
               "con «seguir pads», el loop sigue los acordes de la progresión (parte igual, en la i)")

    print("\nMutación y «como viene»")
    base = [n for _, n in tocar(compases=16)]
    muta = [n for _, n in tocar(compases=16, mutacion=0.6, mutar_cada=1)]
    tal = [n for _, n in tocar(compases=16, mutacion=0.6, mutar_cada=1, bib_tal_cual=True)]
    todo &= ok(muta != base, "con mutación el loop va cambiando como cualquier secuencia")
    todo &= ok(tal == base, "«como viene»: aunque la mutación esté arriba, suena tal cual")
    dv = [n for _, n in tocar(compases=16, dejavu=True, dejavu_valor=0.0, dejavu_cambio=0.8)]
    todo &= ok(dv != base, "el Déjà vu también lo varía")

    print("\nConfig")
    cfg = config(bib_tipo="riff", bib_clip="", bib_voz="baja", bib_compases=2)
    s = cfg["secuencia"][0]
    todo &= ok(s["estilo"] == "biblioteca" and s["bib_voz"] == "baja" and s["bib_compases"] == 2, "las claves bib_* pasan")
    try:
        config(bib_tipo="cualquiera")
        todo &= ok(False, "un tipo desconocido se rechaza")
    except ValueError:
        todo &= ok(True, "un tipo desconocido se rechaza")

    print("\nTODO OK" if todo else "\nHAY FALLAS")
    return 0 if todo else 1


if __name__ == "__main__":
    os.environ.pop("GOA_BIBLIOTECA", None)
    sys.exit(main())
