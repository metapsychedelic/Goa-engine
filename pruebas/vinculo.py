"""Relación entre secuencias (goa/vinculo.py) y la seed que escribe el step sequencer (goa/roll_seed.py).

  python3 -m pruebas.vinculo
"""

import copy
import json
import sys

from goa import roll_seed, vinculo
from goa.config import normalizar
from goa.formacion import tocar
from goa.motor import Motor

from .huella_sonora import ejemplo

COMPASES = 24


def ok(cond, texto):
    print(("OK    " if cond else "FALLA ") + texto)
    return cond


def base():
    c = normalizar(ejemplo(True))
    a, b = c["secuencia"]
    a["seed"], b["seed"] = "R0-0", "R0-1"
    tercera = dict(copy.deepcopy(a), nombre="C", estilo="psytrance", figura="riff", posicion="todos",
                   salida="MC-101", canal=5, seed="C-77")
    c["secuencia"].append(tercera)
    return normalizar(c)


def por_voz(cfg, notas):
    voces = {(s["salida"], s["canal"] - 1): s["nombre"] for s in cfg["secuencia"]}
    res = {n: [] for n in voces.values()}
    for t, sal, canal, n in notas:
        if (sal, canal) in voces and t >= 96:
            res[voces[(sal, canal)]].append((t // 6, n))
    return res


def con(cfg, **v):
    c = copy.deepcopy(cfg)
    c["vinculo"].update(v)
    return normalizar(c)


def mediana(lista):
    alturas = sorted(n for _, n in lista)
    return alturas[len(alturas) // 2] if alturas else None


def main():
    bien = True
    cfg = base()
    roles = "A:protagonista,B:contrapunto,C:melodico"
    sin = tocar(cfg, COMPASES)
    apagado = tocar(con(cfg, activo=False, roles=roles, entrelazado=1, registro=1, encuentro=1), COMPASES)
    print("Apagada")
    bien &= ok(sin == apagado, "con «activo» apagado suena exactamente igual")
    neutra = tocar(con(cfg, activo=True, roles=""), COMPASES)
    bien &= ok(sin == neutra, "activa, todas libres y todo en 0: igual que siempre")
    libres = tocar(con(cfg, activo=True, roles="", **{a: 0.9 for a in vinculo.AJUSTES}), COMPASES)
    bien &= ok(sin == libres, "todas libres: la relación no las toca aunque sus ajustes estén altos")

    print("Papel en una sola secuencia")
    solo = con(cfg, activo=True, roles="C:contrapunto", densidad=-0.6, registro=1.0, **{a: 0.9 for a in vinculo.AJUSTES})
    v_solo, v_sin = por_voz(solo, tocar(solo, COMPASES)), por_voz(cfg, sin)
    bien &= ok(v_solo["A"] == v_sin["A"] and v_solo["B"] == v_sin["B"], "A y B (Libres) suenan idénticas: la Relación no las toca")
    bien &= ok(v_solo["C"] != v_sin["C"], "C (con papel) sí cambia: se relaciona con las demás")
    mas_libres = con(cfg, activo=True, roles="", densidad=-0.9, registro=1.0)
    bien &= ok(tocar(mas_libres, COMPASES) == sin, "densidad y registro tampoco tocan a las Libres")

    print("Entrelazado")
    v0 = por_voz(cfg, sin)
    ent = con(cfg, activo=True, roles=roles, entrelazado=1.0)
    v1 = por_voz(ent, tocar(ent, COMPASES))
    pisa = lambda v: sum(1 for p, _ in v["B"] if p in {q for q, _ in v["A"]})  # noqa: E731
    bien &= ok(pisa(v1) < pisa(v0) * 0.5, f"el contrapunto deja de pisar al protagonista ({pisa(v0)} → {pisa(v1)})")
    bien &= ok(len(v1["A"]) == len(v0["A"]), "el protagonista no cede")

    print("Registro")
    reg = con(cfg, activo=True, roles=roles, registro=1.0)
    v2 = por_voz(reg, tocar(reg, COMPASES))
    m = {k: mediana(v2[k]) for k in v2}
    bien &= ok(m["B"] + 3 <= m["C"] and m["C"] + 3 <= m["A"] + 1,
               f"franjas por papel: contrapunto {m['B']} < melódico {m['C']} < protagonista {m['A']}")

    print("Encuentro")
    enc = con(cfg, activo=True, roles=roles, encuentro=1.0)
    vin = vinculo.Vinculo(enc["vinculo"])
    v3 = por_voz(enc, tocar(enc, COMPASES))
    puntos = [p for p in range(16, COMPASES * 16) if p % (16 * vin.encuentro_cada) == 0]
    todos = all(any(q == p for q, _ in v3[k]) for p in puntos for k in v3)
    bien &= ok(bool(puntos) and todos, f"todas atacan juntas en los encuentros (cada {vin.encuentro_cada} compases)")
    antes = sum(1 for p in puntos for k in ("B", "C") for q, _ in v3[k] if q == p - 1)
    bien &= ok(antes == 0, "el contrapunto y el melódico respiran justo antes")

    print("Melódico")
    mel = con(cfg, activo=True, roles="C:melodico")
    v4 = por_voz(mel, tocar(mel, COMPASES))["C"]
    saltos = [abs(b[1] - a[1]) for a, b in zip(v4, v4[1:])]
    bien &= ok(saltos and max(saltos) <= 7, f"la voz que canta no salta más de una quinta (máx {max(saltos) if saltos else '-'})")

    print("Cada ajuste se oye y todo junto no se rompe")
    for a in vinculo.AJUSTES + ("densidad",):
        valor = -0.8 if a == "densidad" else 0.9
        c = con(cfg, activo=True, roles=roles, **{a: valor})
        bien &= ok(tocar(c, COMPASES) != sin, f"{a} cambia lo que suena")
    todo = con(cfg, activo=True, roles="A:protagonista,B:pulso,C:textura", seed="R-1",
               **vinculo.de_la_seed("R-1"), densidad=0.5, registro=0.7)
    t1, t2 = tocar(todo, COMPASES), tocar(todo, COMPASES)
    bien &= ok(t1 == t2 and len(t1) > 50, "determinista y suena")
    mas = con(cfg, activo=True, roles=roles, densidad=1.0)
    bien &= ok(len(tocar(mas, COMPASES)) >= len(sin), "densidad positiva: al menos las mismas notas")

    print("Seed de la Relación")
    s1, s2 = vinculo.de_la_seed("X"), vinculo.de_la_seed("Y")
    bien &= ok(s1 == vinculo.de_la_seed("X") and s1 != s2, "misma seed, mismos ajustes; otra seed, otros")
    prendidos = [sum(1 for a in vinculo.AJUSTES if vinculo.de_la_seed(f"S{k}")[a] > 0) for k in range(40)]
    bien &= ok(min(prendidos) >= 2 and max(prendidos) <= 4, "cada seed prende de 2 a 4 ajustes")
    solo = vinculo.de_la_seed("X", decide=["hocket"])
    bien &= ok(list(solo) == ["hocket"], "solo decide los ajustes con casilla")

    print("La seed escribe el step sequencer")
    c = copy.deepcopy(cfg)
    s = c["secuencia"][1]
    s.update(estilo="roll", posicion="todos", roll_seed=True, seed="P-1", roll="")
    c = normalizar(c)
    s = c["secuencia"][1]
    d = json.loads(s["roll"])
    bien &= ok(s["roll_gen"] == "P-1" and bool(d["notas"]), f"escribió {len(d['notas'])} notas en {d['largo']} pasos")
    Motor(c, lambda *a: None)
    bien &= ok(True, "el motor lo acepta")
    toca = por_voz(c, tocar(c, 8))["B"]
    bien &= ok(len(toca) > 4, f"suena ({len(toca)} notas en 8 compases)")
    retocado = dict(d, notas=d["notas"][:2])
    s["roll"] = json.dumps(retocado)
    c2 = normalizar(c)
    bien &= ok(json.loads(c2["secuencia"][1]["roll"]) == retocado, "tus retoques no se pisan mientras la seed no cambie")
    c2["secuencia"][1]["seed"] = "P-2"
    c3 = normalizar(c2)
    d3 = json.loads(c3["secuencia"][1]["roll"])
    bien &= ok(d3 != retocado and c3["secuencia"][1]["roll_gen"] == "P-2", "otra seed: otro patrón")
    variedad = {json.dumps(roll_seed.generar(dict(s, roll=""), f"V{k}")[0]["notas"][:6]) for k in range(20)}
    bien &= ok(len(variedad) >= 15, f"seeds distintas dan patrones distintos ({len(variedad)} de 20)")
    largos = [n["l"] for k in range(20) for n in roll_seed.generar(dict(s, roll=""), f"V{k}")[0]["notas"]]
    bien &= ok(any(l > 1 for l in largos) and any(l == 1 for l in largos), "mezcla notas largas y cortas")
    en_rejilla = all(0 <= n["p"] < r["largo"] and n["p"] + n["l"] <= r["largo"]
                     for k in range(20) for r in [roll_seed.generar(dict(s, roll=""), f"V{k}")[0]] for n in r["notas"])
    bien &= ok(en_rejilla, "todas las notas dentro del loop")
    viejo = {"largo": 16, "notas": [{"p": 2, "g": 0, "l": 1}, {"p": 6, "g": 0, "l": 1}, {"p": 10, "g": 0, "l": 1}]}
    sin_ritmo, _ = roll_seed.generar(dict(s, roll=json.dumps(viejo)), "Q", decide={"alturas"})
    bien &= ok([n["p"] for n in sin_ritmo["notas"]] == [2, 6, 10], "sin «ritmo»: las notas caen donde las tenías")
    sin_alturas, _ = roll_seed.generar(dict(s, roll=json.dumps(viejo)), "Q", decide={"ritmo"})
    bien &= ok(all(n["g"] == 0 for n in sin_alturas["notas"]), "sin «alturas»: tus notas, otro ritmo")
    apagada = copy.deepcopy(c3)
    apagada["secuencia"][1].update(roll_seed=False, seed="P-9")
    bien &= ok(normalizar(apagada)["secuencia"][1]["roll"] == c3["secuencia"][1]["roll"],
               "con «La seed escribe» apagado, la seed no toca lo escrito")
    print("Todo nuevo (Otra en Ideas)")
    from goa import anclas
    s0 = dict(cfg["secuencia"][0], swing=0.3, tresillo=0.5)
    resultados = [normalizar({"secuencia": [dict(s0, **anclas.todo_nuevo(s0, f"N{k}"))]})["secuencia"][0] for k in range(60)]
    estilos = {r["estilo"] for r in resultados}
    bien &= ok(len(estilos) >= 8, f"recorre los estilos ({len(estilos)} distintos en 60 seeds)")
    bien &= ok(all(r["swing"] == 0 and r["tresillo"] == 0 for r in resultados), "nunca sale del beat (sin swing ni tresillos)")
    escritas = [r for r in resultados if r["estilo"] == "roll"]
    bien &= ok(bool(escritas) and all(r["roll_seed"] and json.loads(r["roll"])["notas"] for r in escritas),
               f"a veces sale un step sequencer escrito por la seed ({len(escritas)} de 60)")
    bien &= ok(len({r["pulso"] for r in resultados}) >= 3, "también cambia la velocidad")
    bien &= ok(all(anclas.todo_nuevo(s0, f"N{k}", {"pulso": 2})["pulso"] == 2 for k in range(20)), "la velocidad elegida a mano se respeta")
    bien &= ok(anclas.todo_nuevo(s0, "N1") == anclas.todo_nuevo(s0, "N1"), "misma seed, misma secuencia")
    return bien




def prueba_extras():
    """Octava de un elemento y «el bajo calla los últimos N pasos»."""
    from goa.motor import Motor
    from .transiciones import base as base_partes
    bien = True
    print("Octava de un solo elemento")
    cfg = base()
    sin = por_voz(cfg, tocar(cfg, 8))
    c = copy.deepcopy(cfg)
    c["secuencia"][2]["octava_mano"] = 1
    c = normalizar(c)
    con_oct = por_voz(c, tocar(c, 8))
    sube = [b - a for (_, a), (_, b) in zip(sin["C"], con_oct["C"])]
    bien &= ok(con_oct["A"] == sin["A"] and con_oct["B"] == sin["B"], "las demás no cambian")
    bien &= ok(sube and all(d in (12, 0) for d in sube) and 12 in sube, "C sube una octava (salvo lo que su techo dobla)")
    c["secuencia"][2]["seed"] = "otra-seed"
    bien &= ok(normalizar(c)["secuencia"][2]["octava_mano"] == 1, "otra seed no toca tu octava")

    print("El bajo calla los últimos N pasos")
    def bajo_en(partes, compases=16, calla=0):
        cfg = base_partes(partes)
        cfg["bajo"].update(activo=True, disparo=cfg["secuencia"][0]["disparo"], calla_antes=calla)
        cfg["cancion"]["activa"] = True
        cfg = normalizar(cfg)
        ev = []
        m = Motor(cfg, lambda *a: ev.append((m.tick,) + a))
        m.start()
        m.nota_on(1, 41)
        for _ in range(compases * 96):
            m.reloj()
        sal, canal = cfg["bajo"]["salida"], cfg["bajo"]["canal"] - 1
        return [t // 6 for t, s, tipo, ch, *_r in ev if tipo == "note_on" and s == sal and ch == canal]
    # Partes de 2 compases: A termina en el paso 32 (el bajo del ejemplo toca los primeros 4 compases).
    normal = bajo_en([dict(nombre="A", compases=2), dict(nombre="B", compases=2)])
    corta = bajo_en([dict(nombre="A", compases=2), dict(nombre="B", compases=2)], calla=4)
    bien &= ok(any(28 <= p < 32 for p in normal), "sin el ajuste, el bajo toca al final de la parte")
    bien &= ok(not any(28 <= p < 32 for p in corta), "con 4: calla los últimos 4 pasos")
    bien &= ok([p for p in corta if p < 28] == [p for p in normal if p < 28], "antes de eso, todo igual")
    bien &= ok([p for p in corta if 32 <= p < 60] == [p for p in normal if 32 <= p < 60], "en la parte siguiente vuelve igual que siempre")

    print("Densidad global con estructura")
    cfg = base()
    roles = "A:protagonista,B:contrapunto,C:melodico"
    def ataques(d):
        c = con(cfg, activo=True, roles=roles, densidad=d)
        for m in ("pads", "bajo", "dialogo", "fx", "texturas"):   # solo las secuencias (comparten canales)
            c[m]["activo"] = False
        c = normalizar(c)
        v = por_voz(c, tocar(c, 16))
        por_paso = {}
        for k, lista in v.items():
            for p, _ in lista:
                por_paso.setdefault(p, set()).add(k)
        return v, max((len(x) for x in por_paso.values()), default=0)
    v0, m0 = ataques(0.0)
    v5, m5 = ataques(-0.5)
    v10, m10 = ataques(-1.0)
    bien &= ok(m5 <= 2 and m10 <= 1, f"a la vez: como viene {m0}, con −50 % {m5}, con −100 % {m10}")
    pegadas = lambda l: sum(1 for (a, _), (b, _) in zip(l, l[1:]) if b - a == 1)  # noqa: E731
    bien &= ok(pegadas(v5["B"]) == 0 and pegadas(v5["C"]) == 0, f"−50 %: sin semicorcheas pegadas (B {pegadas(v0['B'])}→0, C {pegadas(v0['C'])}→0)")
    bien &= ok(v5["A"] == v0["A"], "el protagonista no cede")
    total = lambda v: sum(len(x) for x in v.values())  # noqa: E731
    bien &= ok(total(v0) > total(v5) > total(v10) > 0, f"menos lleno de a poco: {total(v0)} → {total(v5)} → {total(v10)} notas")
    return bien




def prueba_escena_a_mano():
    """El bajo calla antes de una escena lanzada a mano (entra en el próximo compás)."""
    from goa.motor import Motor
    from .transiciones import base as base_partes
    bien = True
    print("El bajo calla antes de una escena lanzada a mano")
    def bajo(calla):
        cfg = base_partes([])
        cfg["bajo"].update(activo=True, disparo=cfg["secuencia"][0]["disparo"], calla_antes=calla)
        cfg = normalizar(cfg)
        ev = []
        m = Motor(cfg, lambda *a: ev.append((m.tick,) + a))
        m.start()
        m.nota_on(1, 41)
        for i in range(3 * 96):
            m.reloj()
            if m.tick == 16 * 6 + 2 * 6:      # paso 18 (compás 2): lanzo una escena
                m.lanzar_escena(copy.deepcopy(cfg), 1)
        sal, canal = cfg["bajo"]["salida"], cfg["bajo"]["canal"] - 1
        return [t // 6 for t, s, tipo, ch, *_r in ev if tipo == "note_on" and s == sal and ch == canal]
    sin, con4 = bajo(0), bajo(4)
    bien &= ok(any(28 <= p < 32 for p in sin), "sin el ajuste, el bajo toca hasta el cambio")
    bien &= ok(not any(28 <= p < 32 for p in con4), "con 4: calla los 4 pasos antes de la escena")
    bien &= ok([p for p in con4 if p < 28] == [p for p in sin if p < 28], "antes, igual")
    bien &= ok(any(p >= 32 for p in con4), "vuelve con la escena nueva")
    return bien


if __name__ == "__main__":
    sys.exit(0 if (main() & prueba_extras() & prueba_escena_a_mano()) else 1)
