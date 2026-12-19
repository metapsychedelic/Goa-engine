"""Sidechain del bajo por velocidad de nota (opcional) y las opciones del Giro del clip.

  python3 -m pruebas.sidechain         desde la carpeta goa-engine
"""
import os
import sys
import tempfile

os.environ["GOA_ESTUDIO"] = os.path.join(tempfile.mkdtemp(), "estudio.json")

from goa import estudio, mutar  # noqa: E402

from .dialogo import ok  # noqa: E402
from .estudio import CFG  # noqa: E402


def tema(kick_vel=120, sidechain=None):
    arr = estudio.nuevo(CFG)
    arr["clips"] = {"b": {"nombre": "bajo", "compases": 1, "notas": [[t, 40, 100, 5] for t in range(0, 96, 6)]},
                    "k": {"nombre": "bombo", "compases": 1, "notas": [[t, 60, kick_vel, 3] for t in range(0, 96, 24)]}}
    arr["regiones"] = [{"id": "r1", "pista": "bajo", "clip": "b", "inicio": 0, "largo": 2},
                       {"id": "r2", "pista": "bateria", "clip": "k", "inicio": 0, "largo": 2}]
    for p in arr["pistas"]:
        if p["id"] == "bajo" and sidechain is not None:
            p["sidechain"] = sidechain
    return estudio.validar(arr)


def vels(arr):
    p = next(x for x in arr["pistas"] if x["id"] == "bajo")
    e = estudio.Estudio(arr)
    return {t: v for t, xs in e.eventos.items() for (s, c, n, v, d) in xs if (s, c) == (p["salida"], p["canal"] - 1)}


if __name__ == "__main__":
    todo = True
    print("Sidechain por velocidad")
    sin = vels(tema())
    todo &= ok(set(sin.values()) == {100}, "apagado (por defecto) no toca la fuerza del bajo")
    con = vels(tema(sidechain={"on": True, "fuente": "bateria", "profundidad": 60, "recuperacion": 4}))
    todo &= ok(con[0] < 60 and con[6] > con[0] and con[18] >= 95, f"el golpe baja el bajo y vuelve ({con[0]} → {con[6]} → {con[18]})")
    todo &= ok(sorted(con) == sorted(sin), "las notas y sus tiempos no cambian, solo la fuerza")
    suave = vels(tema(kick_vel=60, sidechain={"on": True, "fuente": "bateria", "profundidad": 60, "recuperacion": 4}))
    todo &= ok(suave[0] > con[0], f"un golpe más suave baja menos ({suave[0]} contra {con[0]})")
    nada = vels(tema(sidechain={"on": True, "fuente": "fantasma", "profundidad": 60, "recuperacion": 4}))
    todo &= ok(set(nada.values()) == {100}, "sin fuente válida no hace nada")
    prof = vels(tema(sidechain={"on": True, "fuente": "bateria", "profundidad": 0, "recuperacion": 4}))
    todo &= ok(set(prof.values()) == {100}, "profundidad 0: sin efecto")

    print("Giros (opciones del mutador)")
    notas = [[t, 40 + (t // 6) % 5, 90, 5] for t in range(0, 96, 6)]
    ton = estudio._ton("F", "frigio")
    GIROS = {"otra": {"que": ["notas", "ritmo", "octava"], "intensidad": 0.55},
             "aire": {"que": ["ritmo", "largos"], "intensidad": 0.45, "densidad": "menos", "largo": "largas"},
             "empuje": {"que": ["ritmo", "octava", "acentos"], "intensidad": 0.5, "densidad": "mas", "largo": "cortas"},
             "contra": {"que": ["ritmo"], "intensidad": 0.6, "ritmo": "contra"}}
    for k, o in GIROS.items():
        c = mutar.candidatas(notas, 96, "g1", o, ton, 1)
        todo &= ok(len(c) == 1 and c[0]["notas"] != notas, f"giro «{k}»: sale una versión distinta ({len(c[0]['notas'])} notas)")
    aire = mutar.candidatas(notas, 96, "g1", GIROS["aire"], ton, 1)[0]["notas"]
    todo &= ok(len(aire) < len(notas), f"«más aire» deja menos notas ({len(aire)} de {len(notas)})")
    sys.exit(0 if todo else 1)
