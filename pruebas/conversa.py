"""Bajo que conversa con el lead y bajo en dos capas, sin hardware.

  python3 -m pruebas.conversa            desde la carpeta goa-engine
"""

from goa import bajo as gb
from goa import estudio
from goa.config import a_toml, normalizar
from goa.escalas import Tonalidad

from .bajo import armar, colgadas, correr, notas_de, ok, solapes_largos

T = Tonalidad("D", "frigio")
RAIZ = 38


def tocar(estilo, lead, conversa=1.0, compases=16, **extra):
    """[(paso, nota)] del bajo solo, con un lead {paso: nota} que se repite cada compás."""
    b = gb.Bajo(dict({"activo": True, "estilo": estilo, "conversa": conversa, "remates": False, "movimiento": 0}, **extra), T)
    b.lead_en = lambda p: lead.get(p % 16)
    ons = []
    for paso in range(compases * 16):
        for k in range(6):
            env = lambda s, tipo, c, n, v, p=paso: ons.append((p, n)) if tipo == "note_on" else None  # noqa: E731
            b.tick(paso * 6 + k, env)
            if k == 0:
                b.paso(paso, paso * 6, RAIZ, None, False, env)
    return ons


if __name__ == "__main__":
    todo = True
    print("Conversación: qué toca")
    vacio = tocar("goa90", {}, 0.0)
    lead = {0: 74, 6: 75, 7: 77, 9: 74, 12: 81}     # ocupa el contratiempo del 2 y deja libre el del 3
    con = tocar("goa90", lead)
    todo &= ok(vacio == tocar("goa90", lead, 0.0), "en 0 toca lo mismo de siempre, haya o no lead")
    dif = {p % 16 for p, n in con if n != RAIZ}
    todo &= ok(10 in dif and 6 not in dif and 7 not in dif, f"contesta en el tiempo libre y no donde ataca el lead (pasos {sorted(dif)})")
    todo &= ok(all(any(p == c * 16 + 15 and n % 12 == 74 % 12 for p, n in con) for c in range(15)),
               "la última semicorchea adelanta la nota con que parte el lead")
    otra = tocar("goa90", {2: 81})
    ad = {n for p, n in otra if p % 16 == 15}
    todo &= ok(ad == {45}, f"si el lead entra un poco después del uno, igual la adelanta, en el registro del bajo ({ad})")
    sin = tocar("goa90", {8: 81})
    todo &= ok(not any(p % 16 == 15 for p, _ in sin), "si el lead no parte en el primer tiempo, no adelanta nada")
    media = [sum(1 for _, n in tocar("goa90", lead, x) if n != RAIZ) for x in (0.0, 0.5, 1.0)]
    todo &= ok(media[0] < media[1] < media[2], f"el deslizador manda cuánto conversa ({media})")
    todo &= ok(tocar("goa90", lead, 0.5) == tocar("goa90", lead, 0.5), "misma seed, misma conversación")
    rem = tocar("rolling", lead, 1.0, remates=True, frase=4)
    solo = tocar("rolling", lead, 0.0, remates=True, frase=4)
    fin = lambda x: [(p, n) for p, n in x if (p // 16) % 4 == 3 and p % 16 >= 12]  # noqa: E731
    todo &= ok(fin(rem) == fin(solo) and rem != solo, "los remates no se tocan")
    for e in gb.SIN_CONVERSA:
        todo &= ok(tocar(e, lead, 1.0) == tocar(e, lead, 0.0), f"{e}: no conversa")

    print("\nCon el motor andando")
    for estilo in [e for e in gb.ESTILOS if e not in gb.SIN_CONVERSA]:
        malas = []
        for modo in ("guiada", "libre"):
            res = []
            for x in (0.0, 1.0):
                cfg = armar("goa", modo=modo, estilo=estilo, conversa=x)
                cfg["secuencia"][0].update(activa=True, salida="LEAD", disparo=2, estilo="arpegio3", posicion="offbeat", densidad=0.6)
                salida, _ = correr(cfg, compases=16)
                esc = Tonalidad(cfg["musica"]["tonica"], cfg["musica"]["escala"])
                ns = notas_de(salida)
                if colgadas(salida) or solapes_largos(salida) or any((n - esc.tonica) % 12 not in esc.intervalos for _, n in ns):
                    malas.append((modo, x))
                res.append(ns)
            if res[0] == res[1]:
                malas.append((modo, "no cambia"))
        todo &= ok(not malas, f"{estilo:<14} en la escala, sin colgadas ni encimadas, y cambia con el lead {malas or ''}")
    cfg = armar("goa", estilo="goa90", conversa=1.0)
    igual = notas_de(correr(cfg, compases=8)[0]) == notas_de(correr(armar("goa", estilo="goa90", conversa=0.0), compases=8)[0])
    todo &= ok(igual, "sin ninguna secuencia prendida, suena como siempre")

    print("\nDos capas")
    dos = armar("goa", estilo="goa90_capas", capa_canal=9)
    salida, motor = correr(dos, compases=16)
    canal = lambda c: [(t, n) for t, s, ti, ch, n, _ in salida if s == "BAJO" and ti == "note_on" and ch == c]  # noqa: E731
    grave, alta = canal(3), canal(8)
    todo &= ok(len(grave) == 48 and len(alta) == 256 and all(dict(alta)[t] > n for t, n in grave if t in dict(alta)),
               f"en dos canales: grave en 3+3+2 ({len(grave)}) y alta en semicorcheas ({len(alta)})")
    todo &= ok(colgadas([x for x in salida if x[3] == 3]) == 0 and colgadas([x for x in salida if x[3] == 8]) == 0, "ninguna queda colgada")
    una = notas_de(correr(armar("goa", estilo="goa90_capas"), compases=16)[0])
    todo &= ok(len(una) == 256, "con el canal en 0, las dos salen juntas por el canal del bajo")
    motor.aplicar_config(normalizar(armar("goa", estilo="goa90")))
    for _ in range(200):
        motor.reloj()
    todo &= ok(motor.bajo.alta is None, "al cambiar de estilo se va la capa alta")

    print("\nEstudio")
    cfg = armar("goa")
    arm = {"tonica": "D", "escala": "frigio", "tono": 2}
    clip_lead = {"notas": [[0, 76, 100, 5], [36, 77, 100, 5]], "compases": 1}   # con el tono del bloque ya sumado (76 = D + 2)
    args = dict(compases=4, armonia=arm, pura=True)
    base = estudio.capturar(cfg, "bajo", ajustes={"estilo": "goa90", "conversa": 0.0, "remates": False}, **args)["notas"]
    con = estudio.capturar(cfg, "bajo", ajustes={"estilo": "goa90", "conversa": 1.0, "remates": False}, lead=clip_lead, **args)["notas"]
    fines = [n for t, n, _, _ in con if t % 96 == 90]
    todo &= ok(base != con and len(fines) == 4 and all((n - 76) % 12 == 0 for n in fines), f"el clip del bajo conversa con el del lead, con su tono ({fines})")
    for e, cuantas in (("goa90_capas", 64), ("goa90_grave", 12), ("goa90_alta", 64)):
        ns = estudio.capturar(dict(cfg, bajo=dict(cfg["bajo"], capa_canal=9)), "bajo", ajustes={"estilo": e, "remates": False}, **args)["notas"]
        todo &= ok(len(ns) == cuantas, f"{e}: un clip con sus {cuantas} notas")
    import tomllib
    c = normalizar(armar("goa", conversa=0.4, capa_canal=9))
    todo &= ok(normalizar(tomllib.loads(a_toml(c))) == c, "se guarda y se lee igual")

    print("\nTodo bien" if todo else "\nHay errores")
    raise SystemExit(0 if todo else 1)
