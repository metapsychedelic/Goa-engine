"""El lead (figura «melodía» del psytrance, goa/lead.py): la voz cantante en 16 compases,
dos vueltas (pregunta que queda abierta y respuesta que resuelve), con tensión, resolución,
remate de frase y adornos. Y que el motor lo toque entero (sin filtro de posición, sin
llevar sus tensiones al acorde) y que el Estudio lo capture alineado con su frase.

  python3 -m pruebas.lead
"""

import sys
from pathlib import Path

from goa import estudio, generador, lead, lead90, leadpsy
from goa.config import cargar, normalizar

RAIZ = Path(__file__).resolve().parent.parent


def ok(cond, texto):
    print(("  ok   " if cond else "  FALLA ") + texto)
    return cond


def sonando(p):
    return [(i, x["grado"] + 7 * x["octava"]) for i, x in enumerate(p) if x["suena"]]


def lead90_pruebas(cfg):
    """Lead 90s: las siete reglas medidas sobre varias seeds."""
    todo = True
    print("\nLead 90s")
    for s in ("A1", "B2", "C3", "D4", "E5"):
        pasos, cc = lead90.notas(s)
        aper = pasos[8 * 16:16 * 16]
        ns = [n for n in aper if n]
        sil, ped = 1 - len(ns) / len(aper), sum(n["pedal"] for n in ns) / len(ns)
        todo &= ok(0.18 <= sil <= 0.34 and 0.33 <= ped <= 0.5, f"{s} apertura: {sil:.0%} silencio, {ped:.0%} pedal")
        bombo = [i for i, n in enumerate(pasos) if n and i % 4 == 0]
        todo &= ok(all(i % 64 == 0 for i in bombo), f"{s}: en el bombo solo la entrada de cada frase ({len(bombo)})")
        fuertes = [n["v"] for i, n in enumerate(pasos) if n and n["v"] >= 116 and not n["pico"]]
        sinc = [i % 4 for i, n in enumerate(pasos) if n and n["v"] >= 116 and not n["pico"]]
        todo &= ok(sinc.count(2) / len(sinc) > 0.7 and max(n["v"] for n in pasos if n and n["pedal"]) <= 100,
                   f"{s}: los acentos en 3-7-11-15 ({sinc.count(2)}/{len(fuertes)}), la raíz suave")
        picos = [i for i, n in enumerate(pasos) if n and n["pico"] and i % 16 < 13]
        todo &= ok(all(pasos[i + 1] is None for i in picos), f"{s}: silencio después de cada pico ({len(picos)} picos)")
        hip = [n["g"] for n in pasos[:8 * 16] if n]
        cli = [n["g"] for n in pasos[16 * 16:] if n and not n["pedal"]]
        todo &= ok(max(hip) <= 13 and sum(cli) / len(cli) > 13, f"{s}: hipnosis en una octava, clímax una arriba")
        todo &= ok(cc[0] < cc[16 * 16] < cc[-1] == 127, f"{s}: el filtro abre ({cc[0]} → {cc[-1]})")
        sl = [sum(1 for n in pasos[a * 16:(a + 8) * 16] if n and n["slide"]) / sum(1 for n in pasos[a * 16:(a + 8) * 16] if n) for a in (0, 8)]
        todo &= ok(sl[0] < sl[1] and 0.18 <= sl[1] <= 0.34, f"{s}: slides {sl[0]:.0%} en hipnosis, {sl[1]:.0%} en apertura")
    for s in ("A1", "B2", "C3"):
        st = lead90.notas(s, ritmo="straight")[0]
        tiempos = sum(1 for i, n in enumerate(st) if n and i % 4 == 0) / (len(st) // 4)
        fuertes = [i % 4 for i, n in enumerate(st) if n and n["v"] >= 112]
        todo &= ok(tiempos > 0.9 and fuertes.count(0) / len(fuertes) > 0.75, f"{s} straight: nota en {tiempos:.0%} de los tiempos, acentos en el tiempo")
    from collections import Counter
    for s in ("K7", "M3", "Q9", "A1"):
        pl = lead90.notas(s, ritmo="loco")[0]
        plan = lead90._loco.ultimo_plan
        largas = [n for n in pl if n and n.get("d", 1) > 2]
        tres = any(plan[k] == plan[k + 1] == plan[k + 2] for k in range(len(plan) - 2))
        tapa = any(n and n.get("d", 1) > 1 and any(pl[i + k] for k in range(1, n["d"]) if i + k < len(pl)) for i, n in enumerate(pl))
        todo &= ok(set(plan) == set(lead90.SENSACIONES) and plan[0] == "sincopado" and not tres and largas and not tapa,
                   f"{s} locura: {dict(Counter(plan))}, {len(largas)} notas largas, ninguna tapada")
    for s in ("K7", "A1"):
        sin = lead90.notas(s, ritmo="loco", respiros="sin")[0]
        mu = lead90.notas(s, ritmo="loco", respiros="muchos")[0]
        vacios = lambda p: sum(1 for h in range(len(p) // 4) if not any(p[h * 4:h * 4 + 4]))
        todo &= ok(vacios(mu) > vacios(sin) and max(n.get("d", 1) for n in mu if n) <= lead90.LARGO_MAX,
                   f"{s} respiros: {vacios(sin)} → {vacios(mu)} tiempos callados, largas de a lo más {lead90.LARGO_MAX}")
    todo &= ok(lead90.notas("A1")[0] == lead90.notas("A1", respiros="sin")[0], "sincopado y straight sin respiros por defecto (los ejemplos quedan iguales)")
    for s in ("K7", "A1", "M3"):
        sin = lead90.notas(s, ritmo="loco", respiros="sin")[0]
        con = lead90.notas(s, ritmo="loco", respiros="muchos")[0]
        nuevas = [i for i in range(len(con) - 4) if con[i] and not any(con[i + 1 + k] for k in range(3))
                  and (not sin[i] or any(sin[i + 1 + k] for k in range(3)))]
        bien = [i for i in nuevas if i % 4 == 0 and con[i]["g"] % 7 in (0, 4)]
        todo &= ok(nuevas and len(bien) / len(nuevas) > 0.8, f"{s}: antes de cada respiro, nota en el tiempo que resuelve ({len(bien)}/{len(nuevas)})")
    for t, piso in ((1.0, 0.99), (0.75, 0.7)):
        f = [n for s in ("K7", "A1") for rit in ("sincopado", "straight", "loco") for n in lead90.notas(s, ritmo=rit, tonica=t)[0]
             if n and not n["pedal"] and not n.get("cad") and (n.get("d", 1) > 1 or n["v"] >= 118 or n["pico"])]
        todo &= ok(sum(n["g"] % 7 == 0 for n in f) / len(f) >= piso, f"largas y fuertes a la tónica {t:.0%}: {sum(n['g'] % 7 == 0 for n in f) / len(f):.0%}")
    a = lead90.notas("Z1", celula="3", largo=16)[0]
    todo &= ok(len(a) == 256 and lead90.notas("Z1", celula="3", largo=16)[0] == a, "16 compases, determinista")
    f = lead90.notas("Z1", largo=16, fase="hipnosis")[0]
    todo &= ok(sum(1 for n in f if n) < sum(1 for n in lead90.notas("Z1", largo=16, fase="climax")[0] if n), "fase fija: hipnosis tiene menos notas que clímax")
    base = dict(estilo="psytrance", figura="melodia", seed="A1", lead_tipo="noventa", densidad=1.0)
    clip = estudio.capturar(cfg, "sec0", compases=32, ajustes=base, pura=True)["notas"]
    esperadas = sum(1 + (1 if n["fusa"] else 0) for n in lead90.notas("A1")[0] if n)
    todo &= ok(len(clip) == esperadas, f"en el motor suena entero, con las fusas ({len(clip)} de {esperadas})")
    for k, v in (("lead90_celula", "7"), ("lead90_fase", "climax"), ("lead90_pedal", 0.55), ("lead90_ciclo", 2), ("lead90_slides", 0.0), ("lead90_ritmo", "straight"), ("lead90_ritmo", "loco"), ("lead90_respiros", "muchos"), ("lead90_tonica", 0.0)):
        otro = estudio.capturar(cfg, "sec0", compases=32, ajustes=dict(base, **{k: v}), pura=True)["notas"]
        todo &= ok(otro != clip, f"{k} cambia lo que suena")
    return todo


def leadpsy_pruebas(cfg):
    """Lead Psy: las siete reglas del psytrance moderno."""
    todo = True
    print("\nLead Psy")
    for s in ("P1", "P2", "P3", "P4"):
        for rit in ("sincopado", "recto", "loco"):
            p, cc = leadpsy.notas(s, ritmo=rit, largo=32)
            ns = [n for n in p if n]
            sil = 1 - len(ns) / len(p)
            raiz = sum((n["g"] - leadpsy.R) % 7 == 0 for n in ns) / len(ns)
            bombo = [i for i, n in enumerate(p) if n and i % 4 == 0 and not n["rafaga"]]
            anclas = {i // 16 for i, n in enumerate(p) if n and n["ancla"] and i % 16 == 14}
            pares = {c for c in range(32) if c % 2 == 1 and c % 16 != 15}
            octavas = [i for i, n in enumerate(p) if n and n["g"] >= leadpsy.R + 7 and not n["rafaga"]]
            aisladas = all(p[i - 1] is None and (i + 1 >= len(p) or p[i + 1] is None) for i in octavas)
            corte = all(p[c * 16 + q] is None or (q == 14 and p[c * 16 + q]["v"] == 127) for c in (15, 31) for q in range(8, 16))
            fuertes = [i % 16 for i, n in enumerate(p) if n and n["v"] >= 118 and not n["ancla"] and not n["rafaga"]]
            todo &= ok(0.44 <= sil <= 0.66 and raiz >= 0.55 and not bombo and anclas >= pares and aisladas and corte
                       and sum(f in leadpsy.CONTRA for f in fuertes) / len(fuertes) > 0.85,
                       f"{s} {rit}: {sil:.0%} silencio, {raiz:.0%} raíz, nada en el bombo, ancla en el 15 de los pares, octavas aisladas, corte del 16")
        p = leadpsy.notas(s)[0]
        raf = [n["rafaga"] for i, n in enumerate(p) if n and n["rafaga"]]
        todo &= ok(raf and all(3 <= x[0] <= 6 and x[2] == 3 for x in raf), f"{s}: ráfagas de 3 a 6 golpes una fusa después del bombo ({len(raf)})")
        for lg in (0.0, 0.5, 1.0):
            pl = leadpsy.notas(s, ritmo="loco", largo=32, largas=lg)[0]
            ls = [(i, n.get("d", 1)) for i, n in enumerate(pl) if n and (n.get("d", 1) > 1 or n["gate"] >= 1.8)]
            sonando = [i for i, n in enumerate(pl) if n]
            pegadas = sum(1 for i, d in ls if any(j in dict(ls) for j in sonando if i < j <= i + d + 1 and j == min((k for k in sonando if k > i), default=-1)))
            peor = max(sum(1 for n in pl[c * 16:c * 16 + 16] if n and (n.get("d", 1) > 1 or n["gate"] >= 1.8))
                       / max(1, sum(1 for n in pl[c * 16:c * 16 + 16] if n)) for c in range(32))
            todo &= ok(pegadas == 0 and peor <= 0.5 and (lg > 0 or not ls), f"{s} largas {lg:.0%}: {len(ls)} ligadas, ninguna pegada a otra, peor compás {peor:.0%}")
        varia = lambda v: len({tuple((i, n["g"]) for i, n in enumerate(p_[c * 16 + 8:c * 16 + 12]) if n)
                               for p_ in [leadpsy.notas(s, largo=32, variacion=v, fase="tension")[0]] for c in range(1, 32, 2)})
        todo &= ok(varia(1.0) > varia(0.0), f"{s}: más variación, más respuestas distintas ({varia(0.0)} → {varia(1.0)} de 16)")
        st = leadpsy.notas(s, ritmo="straight", largo=32)[0]
        nst = [n for n in st if n]
        tiempos = sum(1 for i, n in enumerate(st) if n and i % 4 == 0) / (len(st) // 4)
        acc = [i % 4 for i, n in enumerate(st) if n and n["v"] >= 118 and not n["ancla"] and not n["rafaga"]]
        todo &= ok(tiempos > 0.3 and acc.count(0) / len(acc) > 0.7 and 0.44 <= 1 - len(nst) / len(st) <= 0.62
                   and sum((n["g"] - leadpsy.R) % 7 == 0 for n in nst) / len(nst) >= 0.55,
                   f"{s} straight: en el tiempo con el bombo ({tiempos:.0%} de los tiempos), acentos en el tiempo, silencio y raíz como siempre")
        a = [n for n in leadpsy.notas(s, rol="pregunta")[0] if n]
        b = [n for n in leadpsy.notas(s, rol="respuesta")[0] if n]
        todo &= ok(all(n["rol"] == "A" for n in a) and all(n["rol"] in ("B", "ancla") for n in b),
                   f"{s}: el rol separa la pregunta ({len(a)}) y la respuesta ({len(b)}) para dos máquinas")
        vels = [n["v"] for n in p if n and not n["rafaga"]]
        medias = sum(66 <= v <= 109 for v in vels) / len(vels)
        todo &= ok(min(vels) <= 65 and max(vels) >= 120 and medias < 0.1, f"{s}: velocity en saltos bruscos ({medias:.0%} en el medio)")
    base = dict(estilo="psytrance", figura="melodia", seed="P1", lead_tipo="psy", densidad=1.0)
    clip = estudio.capturar(cfg, "sec0", compases=16, ajustes=base, pura=True)["notas"]
    esperadas = sum(n["rafaga"][0] if n["rafaga"] else 1 for n in leadpsy.notas("P1")[0] if n)
    todo &= ok(len(clip) == esperadas and not any(n[0] % 24 == 0 for n in clip), f"en el motor suena entero, con las ráfagas y nada en el bombo ({len(clip)})")
    for k, v in (("leadpsy_ritmo", "loco"), ("leadpsy_rol", "pregunta"), ("leadpsy_ancla", "16"), ("leadpsy_rafagas", 0.0), ("leadpsy_raiz", 0.85), ("leadpsy_cortas", 0.3), ("leadpsy_largas", 0.0), ("leadpsy_variacion", 1.0), ("leadpsy_ritmo", "straight")):
        otro = estudio.capturar(cfg, "sec0", compases=16, ajustes=dict(base, **{k: v}), pura=True)["notas"]
        todo &= ok(otro != clip, f"{k} cambia lo que suena")
    return todo


def main():
    todo = True
    seeds = [f"L{i}" for i in range(24)]
    print("Generador")
    for tipo in lead.TIPOS:
        pats = [lead.patron(s, tipo) for s in seeds[:8]]
        notas = [len(sonando(p)) for p in pats]
        todo &= ok(all(len(p) == 256 for p in pats) and min(notas) >= 30,
                   f"{tipo}: 256 pasos, {min(notas)}-{max(notas)} notas")
        saltos = [abs(b[1] - a[1]) for p in pats for a, b in zip(sonando(p), sonando(p)[1:])]
        todo &= ok(sum(d <= 2 for d in saltos) / len(saltos) > 0.6 and max(saltos) <= 12,
                   f"{tipo}: canta por grados con algún salto (máximo {max(saltos)})")
    todo &= ok(lead.patron("X1") == lead.patron("X1"), "la misma seed da el mismo lead")
    prop = {}
    for t in (0.0, 1.0):
        f = [n for sd in seeds[:8] for tp in lead.TIPOS for n in lead.notas(sd, tp, tonica=t)[0] if n[1] >= 4 or n[3] >= 108]
        prop[t] = sum(n[2] % 7 == 0 for n in f) / len(f)
    todo &= ok(prop[1.0] > prop[0.0] + 0.25, f"largas y fuertes a la tónica: {prop[0.0]:.0%} desactivado → {prop[1.0]:.0%} al 100 % (solo las cercanas, sin romper el canto)")
    for r_ in ("quinta", "colgada"):
        fin = [sonando(lead.patron(sd, "goa_clasico", resolucion=r_, tonica=1.0))[-1][1] % 7 for sd in seeds]
        todo &= ok(0 not in fin or r_ == "colgada" and fin.count(0) == 0, f"con la tónica al 100 % el cierre «{r_}» se respeta")
    todo &= ok(min(g for p in (lead.patron(s) for s in seeds) for _, g in sonando(p)) >= 0, "no baja de la raíz (sube la frase entera)")

    print("\nForma: resolución, tensión y remate")
    for r, grados in (("tonica", {0}), ("quinta", {4}), ("colgada", {1, 4, 6})):
        fin = [sonando(lead.patron(s, "goa_clasico", resolucion=r))[-1][1] % 7 for s in seeds]
        todo &= ok(all(g in grados for g in fin), f"resolución {r}: la segunda vuelta cierra en {sorted(set(fin))}")
    primeras = [max((t, g) for t, g in sonando(lead.patron(s, "goa_clasico", tension=0.8)) if t < 128)[1] % 7 for s in seeds]
    todo &= ok(sum(g != 0 for g in primeras) >= len(seeds) * 0.6, "con tensión la primera vuelta queda abierta (no en la tónica)")
    poca = sum(len(sonando(lead.patron(s, "goa_clasico", tension=0.0))) for s in seeds)
    mucha = sum(len(sonando(lead.patron(s, "goa_clasico", tension=1.0))) for s in seeds)
    todo &= ok(mucha > poca, f"más tensión, más apoyaturas ({poca} → {mucha} notas)")
    for r in lead.REMATES:
        todo &= ok(lead.patron("R3", "goa_clasico", remate=r) != lead.patron("R3", "goa_clasico", remate=""), f"remate {r}: cambia el final")
    todo &= ok(lead.patron("R3", "hipnotico", remate="corrida") == lead.patron("R3", "hipnotico", remate=""), "el hipnótico no remata")
    sin = sum(len(sonando(lead.patron(s, adornos=0.0))) for s in seeds)
    con = sum(len(sonando(lead.patron(s, adornos=1.0))) for s in seeds)
    todo &= ok(con > sin, f"adornos: mordentes y trinos suman notas ({sin} → {con})")

    print("\nEn el motor y en el Estudio")
    pat = generador.generar("L7", "psytrance", clasico_opciones={"figura": "melodia", "frase": 4})
    todo &= ok(pat == lead.patron("L7", remate="auto", fuerza=0.5) or len(sonando(pat)) == len(sonando(lead.patron("L7", fuerza=0.5))),
               "la seed no le calla notas al lead (su fraseo queda como lo escribió)")
    cfg = normalizar(cargar(RAIZ / "config.ejemplo.toml"))
    base = dict(estilo="psytrance", figura="melodia", seed="L7", lead_tipo="lamento", densidad=1.0)
    clip = estudio.capturar(cfg, "sec0", compases=16, ajustes=base, pura=True)["notas"]
    pasos = [i for i, _ in sonando(lead.patron("L7", "lamento", fuerza=0.5))]
    todo &= ok(abs(len(clip) - len(pasos)) <= 1, f"suena entero con la posición en contratiempo ({len(clip)} de {len(pasos)} notas)")
    todo &= ok(clip and clip[0][0] == pasos[0] * 6, "el clip empieza donde empieza la frase del lead")
    fines = {r: estudio.capturar(cfg, "sec0", compases=16, ajustes=dict(base, lead_resolucion=r), pura=True)["notas"][-1][1]
             for r in lead.RESOLUCIONES}
    todo &= ok(len(set(fines.values())) == 3, f"la resolución llega al motor sin que la armonía la corrija {fines}")
    for k, v in (("lead_tension", 0.9), ("lead_remate", "caida"), ("lead_tipo", "hipnotico"), ("lead_adornos", 0.0)):
        otro = estudio.capturar(cfg, "sec0", compases=16, ajustes=dict(base, **{k: v}), pura=True)["notas"]
        todo &= ok(otro != clip, f"{k} cambia lo que suena")
    todo &= lead90_pruebas(cfg)
    todo &= leadpsy_pruebas(cfg)
    print("\nTODO BIEN" if todo else "\nHAY FALLAS")
    return 0 if todo else 1


if __name__ == "__main__":
    sys.exit(main())
