"""Goa to Psytrance (goa/goapsy.py): moldes, variaciones por tipo, filtro y lo que toca el motor.

  python3 -m pruebas.goapsy                 (moldes de respaldo)
  python3 -m pruebas.goapsy biblioteca.json (además, los moldes de esa biblioteca)
"""

import copy
import json
import os
import sys
import tempfile
import tomllib
from pathlib import Path

os.environ.setdefault("GOA_BIBLIOTECA", os.path.join(tempfile.mkdtemp(), "biblioteca.json"))
from goa import biblioteca, estudio, goapsy, modulacion  # noqa: E402
from goa.config import normalizar  # noqa: E402
from goa.motor import Motor  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
FIN = goapsy.COMPASES * goapsy.TICKS_COMPAS


def ok(cond, texto):
    print(("  ok   " if cond else "  FALLA ") + texto)
    return bool(cond)


def config(**extra):
    with open(RAIZ / "config.ejemplo.toml", "rb") as f:
        cfg = tomllib.load(f)
    cfg["musica"]["tonica"] = "F#"
    for s in cfg["secuencia"][1:]:
        s["activa"] = False
    cfg["secuencia"][0].update(estilo="goapsy", seed="A", activa=True, densidad=1.0, armonia="libre", mutacion=0.0, swing=0.0,
                               gate_random=0.0, vel_random=0.0, octava=0, **extra)
    cfg["bajo"]["activo"] = cfg["pads"]["activo"] = False
    cfg["entrada"]["nota_maxima"] = 0   # la nota larga no vence
    return normalizar(cfg)


def correr(cfg, compases, luego=None):
    ev = []
    m = Motor(cfg, lambda *a: ev.append((m.tick, *a)))
    m.start()
    for t in range(compases * 96):
        m.reloj()
        if t == 1:
            for ch in m.disparos:
                m.nota_on(ch, 42)
        if luego and t == compases * 48:
            luego(m)
    m.stop()
    return ev, m


def moldes():
    todo, choca, pocas = True, [], []
    for m in goapsy.moldes():
        op = goapsy.opciones({"goapsy_molde": m["id"], "goapsy_techo": 36})
        base = goapsy.linea("x", dict(op, cambio="nada"))[1]
        clases = {n[1] % 12 for n in base}
        distintas = set()
        for k in range(40):
            _, v = goapsy.linea(f"S{k}", op)
            distintas.add(v)
            ataques = sorted({n[0] for n in v})
            sigue = dict(zip(ataques, ataques[1:] + [FIN]))
            bien = (all(0 <= t < FIN and d >= 1 and t + d <= sigue[t] + goapsy.LIGADO and 1 <= f <= 127 and o <= 36 for t, o, d, f in v)
                    and v == goapsy.linea(f"S{k}", op)[1] and abs(len(v) - len(base)) <= max(2, len(base) * 0.1))
            if m["tipo"] != "dosvoces":
                bien = bien and {n[1] % 12 for n in v} <= clases
            if not bien:
                choca.append((m["id"], k))
        if len(distintas) < 8:
            pocas.append((m["n"], len(distintas)))
        todo &= json.dumps(m, sort_keys=True) == json.dumps(next(x for x in goapsy.moldes() if x["id"] == m["id"]), sort_keys=True)
    todo &= ok(not choca, f"{len(goapsy.moldes())} moldes × 40 seeds: dentro de 8 compases, sin pisarse (salvo los ligados), en sus alturas y repetibles {choca[:4]}")
    todo &= ok(not [p for p in pocas if p[1] < 3], f"cada molde da variaciones distintas (menos de 8: {pocas})")
    return todo


def main():
    todo = True
    print("Moldes de respaldo")
    todo &= moldes()
    todo &= ok({goapsy.elegir(f"S{k}", goapsy.opciones({}))["tipo"] for k in range(200)} == set(goapsy.AL_AZAR), "la seed recorre los cinco tipos (dos voces solo si se elige)")
    op = goapsy.opciones({"goapsy_tipo": "oriental"})
    _, nada = goapsy.linea("S1", dict(op, cambio="nada"))
    _, final = goapsy.linea("S1", dict(op, cambio="final"))
    _, medio = goapsy.linea("S1", dict(op, cambio="medio"))
    todo &= ok({n for n in set(nada) ^ set(final) if n[0] % 384 < 336} == set(), "«finales»: solo cambia la salida de cada 4 compases")
    todo &= ok(all(n[0] % 384 >= 96 for n in set(nada) ^ set(medio)), "«medio»: el primer compás de cada 4 queda igual")
    bajo = goapsy.linea("S1", goapsy.opciones({"goapsy_tipo": "octavas", "goapsy_techo": 7}))[1]
    todo &= ok(max(n[1] for n in bajo) <= 7, "la nota más alta respeta el techo")
    f = goapsy.filtro("S1", goapsy.opciones({"goapsy_filtro": "rampa", "goapsy_filtro_min": 30, "goapsy_filtro_max": 90}))
    todo &= ok(f[0] == 30 and f[-1] == 90 and f == sorted(f) and f[-1] - f[111] > f[111] - f[95], "la rampa abre lento y se mueve más al final")
    todo &= ok(goapsy.filtro("S1", goapsy.opciones({"goapsy_filtro": "no"})) is None, "sin filtro: ninguna curva")

    print("\nEn el motor")
    cfg = config(goapsy_guia="original", goapsy_tipo="grupos3")
    ev, _ = correr(cfg, 9)
    s = cfg["secuencia"][0]
    _, linea = goapsy.linea("A", goapsy.opciones(s))
    ons = [(t, n, v) for t, _sal, tipo, _ch, n, v in ev if tipo == "note_on" and v > 0]
    esperado = sorted((t, goapsy.RAIZ + o, f) for t, o, _d, f in linea if t >= 96)
    todo &= ok(sorted(x for x in ons if 96 <= x[0] < FIN) == esperado, f"toca la línea nota por nota ({len(esperado)} notas)")
    offs = sum(1 for e in ev if e[2] == "note_off" or e[2] == "note_on" and e[5] == 0)
    todo &= ok(offs >= len(ons), "ninguna nota queda colgada")
    reposo = s["filtro_reposo"]
    ccs = [e[5] for e in ev if e[2] == "control_change" and e[4] == s["cc_filtro"]]
    todo &= ok(len(set(ccs)) > 10 and ccs[-1] == reposo, "mueve el filtro y al parar vuelve a su reposo")

    def otro(m):
        c = copy.deepcopy(cfg)
        c["secuencia"][0]["estilo"] = "rolling"
        m.aplicar_config(normalizar(c))
    ev, _ = correr(cfg, 8, otro)
    ccs = [e for e in ev if e[2] == "control_change" and e[4] == s["cc_filtro"]]
    todo &= ok(ccs[-1][5] == reposo and ccs[-1][0] < 6 * 96, "al cambiar de estilo el filtro vuelve a su reposo")
    ev, _ = correr(config(goapsy_filtro="no"), 4)
    todo &= ok(not [e for e in ev if e[2] == "control_change" and e[4] == s["cc_filtro"]], "«sin filtro» no toca el filtro")
    esc = {x % 12 for x in (0, 1, 3, 5, 7, 8, 10)}
    c = config(goapsy_tipo="oriental")
    c["musica"]["escala"] = "frigio"
    ev, _ = correr(normalizar(c), 9)
    todo &= ok(all((e[4] - 6) % 12 in esc for e in ev if e[2] == "note_on"), "con la escala del tema, todo queda en su escala")

    print("\nEstudio")
    c = config()
    clip = estudio.capturar(c, "sec0", 8, ajustes={"estilo": "goapsy", "seed": "A", "goapsy_guia": "original"})
    _, linea = goapsy.linea("A", goapsy.opciones({"goapsy_guia": "original"}))
    todo &= ok([n[0] for n in clip["notas"]] == [n[0] for n in linea], "el clip empieza en el primer compás de la línea")
    m = goapsy.modula("A", {}, "MC-101")
    v = modulacion.validar(m)
    todo &= ok(v["maquina"] == "mc101" and v["filas"][0]["pasos"] == m["filas"][0]["pasos"] and v["filas"][0]["cc"] == 74, "el filtro va como «Dibujo» en la modulación del clip")
    curva = modulacion.en_clip(v["filas"], [], FIN)[74]
    todo &= ok(abs(curva[0][1] - goapsy.filtro("A", goapsy.opciones({}))[0]) <= 3 and len(curva) > 8, "y suena con los mismos valores")
    todo &= ok(goapsy.modula("A", {}, "Otra") is None and goapsy.modula("A", {"goapsy_filtro": "no"}, "MC-101") is None, "sin máquina conocida o sin filtro, no agrega modulación")

    print("\nLigados")
    notas = [(0, 0, 14, 100), (12, 1, 4, 100), (24, 0, 14, 100), (36, 3, 4, 100), (36, 7, 4, 100), (48, 0, 20, 100), (60, 0, 4, 100)]
    d = {(t, o): x for t, o, x, _f in goapsy._sin_pisar(notas)}
    todo &= ok(d[(0, 0)] == 14 and d[(12, 1)] == 4, "una nota que pisaba a la siguiente la pisa: el sinte desliza")
    todo &= ok(d[(24, 0)] == 12 and d[(48, 0)] == 12, "ni hacia un acorde ni hacia la misma nota")

    print("\nMoldes en biblioteca.json")
    clip = {"id": "c1", "n": "x", "pk": "p", "tipo": "riff", "escala": "frigio", "compases": 1, "voces": {"alta": [[0, 1, 0, 0, 0, 100]]}}
    bueno = dict(goapsy.RESPALDO[0], id="mio")
    malo = dict(bueno, id="malo", notas=[[9999, 0, 4, 100]])
    r = biblioteca.guardar(json.dumps({"clips": [clip], "moldes": [bueno, malo]}))
    ids = [m["id"] for m in goapsy.moldes("hipnotico")]
    todo &= ok(r["moldes"] == 1 and ids == ["mio"] and goapsy.moldes("pedal"), "se validan y reemplazan a los de respaldo; los tipos que falten siguen")
    if len(sys.argv) > 1:
        r = biblioteca.guardar(Path(sys.argv[1]).read_text(encoding="utf-8"))
        print(f"\nCon {sys.argv[1]}: {r['total']} clips y {r['moldes']} moldes")
        todo &= moldes()
    print("\nTODO OK" if todo else "\nHAY FALLAS")
    return 0 if todo else 1


if __name__ == "__main__":
    sys.exit(main())
