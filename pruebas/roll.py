"""Secuencia «Piano roll» (estilo roll): el motor toca las notas que escribiste en el editor,
con su largo, probabilidad, condición, repeticiones, ornamentos, nota aleatoria, curva de
filtro, variantes y los órdenes de reproducción nuevos.

  python3 -m pruebas.roll
"""

import json
import tomllib
from pathlib import Path

from goa import generador
from goa.config import normalizar
from goa.motor import Motor

from .simular import correr

RAIZ = Path(__file__).resolve().parent.parent


def ok(cond, texto):
    print(("  ok   " if cond else "  FALLA ") + texto)
    return cond


def config(roll, **extra):
    with open(RAIZ / "config.ejemplo.toml", "rb") as f:
        cfg = tomllib.load(f)
    s = cfg["secuencia"][0]
    s.update({"estilo": "roll", "roll": json.dumps(roll), "posicion": "todos", "densidad": 1.0, "armonia": "libre",
              "activa": True, "mutacion": 0, "mutacion_ritmo": 0, "swing": 0, "acentos": 0, "slide": 0, "saltos": 0,
              "repeticion": 0, "largas": 0, "gate_random": 0, "vel_random": 0, "filtro": False, "deslices": 0,
              "semitono": 0, "corrimiento": 0, "raga": "", "doble": "", "octava": 0, "relacion": "unisono"})
    s.update(extra)
    for o in cfg["secuencia"][1:]:
        o["activa"] = False
    for m in ("pads", "bajo", "dialogo", "fx", "texturas", "tocado", "obertura", "looper"):
        if isinstance(cfg.get(m), dict):
            cfg[m]["activo"] = False
    return normalizar(cfg)


def tocar(roll, compases=4, **extra):
    cfg = config(roll, **extra)
    # La nota larga de la Circuit dura a lo más unos compases: se vuelve a tocar cada 4.
    eventos = {}
    for c in range(0, compases, 4):
        if c:
            eventos[c * 16 - 1] = ("off", 41)
        eventos[c * 16] = ("on", 41)
    salida = correr(cfg, eventos, compases=compases)
    sal = cfg["secuencia"][0]["salida"]
    return [x for x in salida if x[1] == sal], cfg


def ons(salida):
    return [(t, n, v) for t, _, tipo, _, n, v in salida if tipo == "note_on"]


def main():
    todo = True
    print("Patrón")
    p, var, cada = generador.roll_patron(json.dumps({"largo": 32, "notas": [{"p": 0, "g": 0, "l": 4}, {"p": 2, "g": 2, "l": 1}]}))
    todo &= ok(len(p) == 32, "dura lo que dice su largo (32 pasos)")
    todo &= ok(p[0]["roll"] == 2, "una nota larga no pisa la siguiente (4 → 2 pasos)")
    p, _, _ = generador.roll_patron("")
    todo &= ok(len(p) == 16 and not any(q["suena"] for q in p), "sin notas: un compás en silencio")
    p, _, _ = generador.roll_patron("{malo")
    todo &= ok(len(p) == 16, "un JSON roto no rompe nada")
    p, _, _ = generador.roll_patron(json.dumps({"largo": 16, "vel": "½", "notas": [{"p": 1, "g": 3, "l": 1}]}))
    todo &= ok(len(p) == 32 and p[2]["suena"] and p[2]["roll"] == 2, "a media velocidad dura el doble")
    p, _, _ = generador.roll_patron(json.dumps({"largo": 16, "vel": "x2", "notas": [{"p": 4, "g": 3}, {"p": 5, "g": 1}]}))
    todo &= ok(len(p) == 8 and p[2]["suena"] and sum(q["suena"] for q in p) == 1, "al doble cabe en medio largo")
    p, _, _ = generador.roll_patron(json.dumps({"largo": 16, "rot": 3, "notas": [{"p": 0, "g": 3}]}))
    todo &= ok(p[13]["suena"], "la rotación: el loop parte en el paso 3 (la nota del paso 0 suena al final)")

    print("Orden de los pasos")
    todo &= ok([generador.recorrer("pendulo_ext", k, 4, "s") for k in range(8)] == [0, 1, 2, 3, 3, 2, 1, 0], "péndulo extendido repite los extremos")
    cam = [generador.recorrer("caminata", k, 8, "s") for k in range(64)]
    todo &= ok(all(min(abs(a - b), 8 - abs(a - b)) <= 1 for a, b in zip(cam, cam[1:])), "la caminata avanza de a un paso")
    az = [generador.recorrer("azar_paso", k, 8, "s") for k in range(64)]
    todo &= ok(all(0 <= x < 8 for x in az) and len(set(az)) > 4, "al azar por paso queda dentro del largo")

    print("Motor")
    roll = {"largo": 16, "notas": [{"p": 0, "g": 0, "l": 4, "gt": 1.0}, {"p": 8, "g": 2, "l": 1}]}
    sal, cfg = tocar(roll)
    a = ons(sal)
    pasos = sorted({t // 6 % 16 for t, _, _ in a})
    todo &= ok(pasos == [0, 8], f"toca en los pasos escritos {pasos}")
    notas = sorted({n for _, n, _ in a})
    todo &= ok(len(notas) == 2 and notas[1] - notas[0] in (3, 4), f"el grado 2 es la tercera de la escala {notas}")
    ticks = {}
    for t, _, tipo, _, n, v in sal:
        if tipo == "note_on":
            ticks[n] = t
        elif tipo == "note_off" and n in ticks and ticks[n] is not None:
            ticks[n] = (ticks[n], t)
            break
    on_off = [x for x in sal if x[4] == notas[0]][:2]
    dur = on_off[1][0] - on_off[0][0] if len(on_off) == 2 else -1
    todo &= ok(20 <= dur <= 24, f"la nota de 4 pasos dura 4 pasos ({dur} pulsos)")
    todo &= ok(sum(1 for x in sal if x[2] == "note_on") == sum(1 for x in sal if x[2] == "note_off"), "sin notas colgadas")

    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "cd": "1:2"}]}, compases=4)
    todo &= ok(len(ons(sal)) == 2, f"condición 1:2: suena una vuelta sí y otra no ({len(ons(sal))} de 4)")
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "cd": "Primera"}]}, compases=4)
    todo &= ok(len(ons(sal)) == 1, "condición «Primera»: solo la primera vuelta")
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "cd": "Fill"}]}, compases=4)
    todo &= ok(len(ons(sal)) == 0, "condición «Fill»: fuera de la subida no suena")
    # Condiciones del step sequencer (0.144.0).
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "cd": "2:2"}]}, compases=4)
    t22 = [t // 96 for t, _, _ in ons(sal)]
    todo &= ok(len(t22) == 2 and all(c % 2 == 1 for c in t22), f"condición 2:2: la otra vuelta (compases {t22})")
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "cd": "4:4"}]}, compases=8)
    t44 = [t // 96 for t, _, _ in ons(sal)]
    todo &= ok(t44 == [3, 7], f"condición 4:4: la cuarta de cada cuatro vueltas (compases {t44})")
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "cd": "Sin fill"}]}, compases=2)
    todo &= ok(len(ons(sal)) == 2, "condición «Sin fill»: fuera de la subida suena siempre")
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "cd": "1:2"}, {"p": 8, "g": 4, "cd": "No anterior"}]}, compases=4)
    pares = sorted((t // 96, (t % 96) // 6) for t, _, _ in ons(sal))
    todo &= ok(pares == [(0, 0), (1, 8), (2, 0), (3, 8)], f"«Si la anterior no»: suena cuando la 1:2 calla ({pares})")
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "pr": 50}]}, compases=32)
    todo &= ok(6 <= len(ons(sal)) <= 26, f"probabilidad 50 %: {len(ons(sal))} de 32")
    sal2, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "pr": 50}]}, compases=32)
    todo &= ok(ons(sal) == ons(sal2), "la probabilidad es repetible (misma seed, mismo resultado)")
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "ra": 3}]}, compases=1)
    todo &= ok(len(ons(sal)) == 3 and all(t < 6 for t, _, _ in ons(sal)), "repetición x3 dentro del paso")
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "l": 2, "orn": "Mordente", "gt": 1.0}]}, compases=1)
    a = ons(sal)
    todo &= ok(len(a) == 3 and a[0][1] == a[2][1] and a[1][1] > a[0][1], f"mordente: nota, vecina de arriba, nota {[n for _, n, _ in a]}")
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "l": 2, "orn": "Desliz abajo", "gt": 1.0}]}, compases=1)
    a = ons(sal)
    todo &= ok(len(a) == 2 and a[0][1] < a[1][1], "desliz abajo: entra desde la vecina de abajo")
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "al": [0, 2, 4], "dw": "vez"}]}, compases=16)
    todo &= ok(len({n for _, n, _ in ons(sal)}) >= 2, "nota aleatoria: cambia entre sus grados posibles")
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "l": 2, "art": "S"}, {"p": 2, "g": 1, "l": 2}]}, compases=1)
    a = [x for x in sal if x[2] in ("note_on", "note_off")]
    primero_off = next(x[0] for x in a if x[2] == "note_off")
    segundo_on = [x[0] for x in a if x[2] == "note_on"][1]
    todo &= ok(primero_off > segundo_on, "slide: la nota sigue sonando cuando entra la siguiente (legato)")
    sal, _ = tocar({"largo": 16, "notas": [{"p": 0, "g": 0, "v": 50}, {"p": 4, "g": 0, "art": "A"}]}, compases=1)
    a = ons(sal)
    todo &= ok(a[0][2] < a[1][2], f"fuerza y acento ({a[0][2]} < {a[1][2]})")
    lane = [i / 15 if i < 16 else None for i in range(64)]
    sal, cfg = tocar({"largo": 16, "lane": lane, "notas": [{"p": 0, "g": 0}]}, compases=1)
    cc = [(t // 6, v) for t, _, tipo, _, n, v in sal if tipo == "control_change" and n == cfg["secuencia"][0]["cc_filtro"]]
    todo &= ok(len(cc) >= 14 and cc[-1][1] == 127, f"la curva de filtro sale por el CC del filtro ({len(cc)} cambios)")

    roll = {"largo": 16, "cada": 1, "notas": [{"p": 0, "g": 0}], "variantes": [[{"p": 0, "g": 4}]]}
    sal, _ = tocar(roll, compases=4)
    n = [x[1] for x in ons(sal)]
    todo &= ok(len(n) == 4 and n[0] == n[2] and n[1] == n[3] and n[0] != n[1], f"evolución: cada vuelta toca la variante siguiente {n}")

    sal, _ = tocar({"largo": 16, "notas": [{"p": k, "g": k % 5} for k in range(0, 16, 2)]}, compases=4, recorrido="caminata")
    todo &= ok(sum(1 for x in sal if x[2] == "note_on") == sum(1 for x in sal if x[2] == "note_off"), "caminata en el motor, sin notas colgadas")

    print("Config")
    cfg = config({"largo": 16, "notas": [{"p": 0, "g": 0}] * 1})
    big = json.dumps({"largo": 64, "notas": [{"p": i, "g": i % 9 - 2, "l": 1, "pr": 80, "orn": "Trino"} for i in range(64)],
                      "variantes": [[{"p": i, "g": 1} for i in range(64)]] * 3})
    cfg["secuencia"][0]["roll"] = big
    todo &= ok(normalizar(cfg)["secuencia"][0]["roll"] == big, f"un piano roll grande se guarda entero ({len(big)} caracteres)")
    cfg["secuencia"][0]["recorrido"] = "caminata"
    todo &= ok(normalizar(cfg)["secuencia"][0]["recorrido"] == "caminata", "los órdenes nuevos se aceptan en la config")
    import tempfile
    from goa.config import cargar, guardar
    cfg["secuencia"][0]["roll_estado"] = json.dumps({"cur": {"arch": "Goa (tus MIDIs)", "txt": 'comillas " y \\ y ñ\nlínea'}})
    ruta = Path(tempfile.mkdtemp()) / "c.toml"
    guardar(ruta, normalizar(cfg))
    leida = cargar(ruta)["secuencia"][0]
    todo &= ok(leida["roll"] == big and leida["roll_estado"] == cfg["secuencia"][0]["roll_estado"],
               "se guarda y se vuelve a leer igual del archivo (comillas, barras, eñes)")
    motor = Motor(normalizar(cfg), lambda *a: None)
    todo &= ok(motor.secuencias[0].largo == 64, "el motor arma la secuencia con su largo")

    print("App")
    todo &= servidor()

    print("\nTodo bien" if todo else "\nHAY FALLAS")
    return todo


def servidor():
    """POST /api/roll guarda en una sola secuencia (sin pisar lo demás) y /roll sirve el editor."""
    import shutil
    import tempfile
    import threading
    import urllib.request

    from goa.config import cargar
    from goa.web import Contexto, crear_servidor

    from . import proyectos
    from .app import PuertosFalsos
    from .proyectos import get, post
    proyectos.PUERTO = 18447
    todo = True
    ruta = Path(tempfile.mkdtemp()) / "config.toml"
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    cfg = normalizar(cargar(ruta))
    ctx = Contexto(Motor(cfg, lambda *a: None), PuertosFalsos([]), threading.RLock(), str(ruta), cfg)
    crear_servidor(ctx, proyectos.PUERTO)
    roll = json.dumps({"largo": 32, "notas": [{"p": 0, "g": 0, "l": 2}, {"p": 6, "g": 3}]})
    otra = get("/api/config")["secuencia"][1]["octava"]
    codigo, r = post("/api/roll", {"sec": 0, "roll": roll, "roll_estado": "{\"v\":1}", "recorrido": "pendulo_ext"})
    s0 = get("/api/config")["secuencia"][0]
    todo &= ok(codigo == 200 and s0["estilo"] == "roll" and s0["roll"] == roll and s0["recorrido"] == "pendulo_ext",
               "guarda las notas, el estado y el orden en la secuencia (y la pasa a Piano roll)")
    todo &= ok(ctx.motor.secuencias[0].largo == 32 and ctx.motor.secuencias[0].patron[6]["suena"], "el motor ya la toca")
    todo &= ok(get("/api/config")["secuencia"][1]["octava"] == otra, "no toca las otras secuencias")
    codigo, r = post("/api/roll", {"sec": 9, "roll": roll})
    todo &= ok(codigo >= 400, "una secuencia que no existe da error")
    codigo, r = post("/api/roll", {"sec": 0, "recorrido": "de_lado"})
    todo &= ok(codigo >= 400 and get("/api/config")["secuencia"][0]["recorrido"] == "pendulo_ext", "un orden que no existe no se guarda")
    html = urllib.request.urlopen(f"http://127.0.0.1:{proyectos.PUERTO}/roll?sec=0").read().decode()
    todo &= ok("Piano roll" in html and "/api/roll" in html and "googleapis" not in html,
               "/roll sirve el editor (con letras locales, sin salir a internet)")
    html = urllib.request.urlopen(f"http://127.0.0.1:{proyectos.PUERTO}/pasos?sec=0").read().decode()
    todo &= ok("Step sequencer" in html and "/api/roll" in html and "googleapis" not in html,
               "/pasos sirve el step sequencer (sin salir a internet)")
    return todo


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
