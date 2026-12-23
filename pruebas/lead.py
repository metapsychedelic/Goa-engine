"""El lead (figura «melodía» del psytrance, goa/lead.py): la voz cantante en 16 compases,
dos vueltas (pregunta que queda abierta y respuesta que resuelve), con tensión, resolución,
remate de frase y adornos. Y que el motor lo toque entero (sin filtro de posición, sin
llevar sus tensiones al acorde) y que el Estudio lo capture alineado con su frase.

  python3 -m pruebas.lead
"""

import sys
from pathlib import Path

from goa import estudio, generador, lead
from goa.config import cargar, normalizar

RAIZ = Path(__file__).resolve().parent.parent


def ok(cond, texto):
    print(("  ok   " if cond else "  FALLA ") + texto)
    return cond


def sonando(p):
    return [(i, x["grado"] + 7 * x["octava"]) for i, x in enumerate(p) if x["suena"]]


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
    print("\nTODO BIEN" if todo else "\nHAY FALLAS")
    return 0 if todo else 1


if __name__ == "__main__":
    sys.exit(main())
