"""La monotonía de las secuencias (0.279.0): sin agujeros ni notas largas fijas en los estilos llenos,
una frase de 8 compases donde pasa algo distinto cada vez, sin los mismos huecos al pasar de un estilo
a otro con la misma seed, y largas y ambient sostenidas.

  python3 -m pruebas.silencios
"""

import sys
import tomllib
from pathlib import Path

from goa import estudio, generador
from goa.config import normalizar

SEEDS = [f"{k * 2654435761 % 65536:04X}-{k * 40503 % 65536:04X}" for k in range(1, 41)]


def ok(cond, texto):
    print(("  ok   " if cond else "  FALLA ") + texto)
    return bool(cond)


def main():
    raiz = Path(__file__).resolve().parent.parent
    fabrica = estudio.de_fabrica(normalizar(tomllib.loads((raiz / "config.ejemplo.toml").read_text("utf-8"))), "sec0")

    def notas(estilo, seed, compases=8, **x):
        return estudio.capturar(fabrica, "sec0", compases, None, dict({"estilo": estilo, "seed": seed, "gestos": 0.5, "densidad": 1.0}, **x),
                                {"tonica": "F", "escala": "frigio"}, 0, pura=True)["notas"]

    def callados(ns):
        son = {k for t, _, _, d in ns for k in range(t, t + d)}
        return [p for p in range(128) if not any(p * 6 + k in son for k in range(6))]

    def fijos(mudos):
        return {r for r in range(16) if all(r + 16 * c in mudos for c in range(8))}
    todo, huecos = True, {}
    for estilo in ("rolling", "arpegio3"):
        lineas = {s: notas(estilo, s) for s in SEEDS}
        mudos = {s: callados(ns) for s, ns in lineas.items()}
        todo &= ok(not any(fijos(m) for m in mudos.values()), f"{estilo}: ninguna seed calla el mismo paso en todos los compases")
        con = sum(bool(m) for m in mudos.values())
        todo &= ok(all(p % 64 >= 60 for m in mudos.values() for p in m) and con < 40, f"{estilo}: solo respira al cerrar los compases 4 u 8 ({con} de 40 seeds)")
        todo &= ok(all(d <= 6 for ns in lineas.values() for *_, d in ns), f"{estilo}: ninguna nota larga tapa un hueco")
        compas = {s: [tuple((t % 96, n, v, d) for t, n, v, d in ns if t // 96 == c) for c in range(8)] for s, ns in lineas.items()}
        distintos = sorted(len(set(c)) for c in compas.values())
        todo &= ok(distintos[0] >= 3 and sum(distintos) / 40 >= 4.5, f"{estilo}: compases distintos en cada frase de 8: de {distintos[0]} a {distintos[-1]}, media {sum(distintos) / 40:.1f}")
        igual = sum(len(set(c[0]) & set(x)) / len(c[0]) for c in compas.values() for x in c[1:]) / (40 * 7)
        todo &= ok(0.55 <= igual <= 0.95, f"{estilo}: y el motivo se reconoce ({igual:.0%} de las notas igual que en el 1.º)")
        todo &= ok(len({tuple(map(tuple, ns)) for ns in lineas.values()}) == 40, f"{estilo}: 40 secuencias distintas")
        huecos[estilo] = lineas
    una = [len({tuple((t % 96, n, v) for t, n, v, _ in notas("rolling", s, gestos=0.0) if t // 96 == c) for c in range(8)}) for s in SEEDS]
    todo &= ok(set(una) == {1}, "con «gestos» en 0 el compás se repite tal cual")
    mas = [sum(len({tuple((t % 96, n, v, d) for t, n, v, d in notas("rolling", s, gestos=g) if t // 96 == c) for c in range(8)}) for s in SEEDS) / 40 for g in (0.2, 0.5, 1.0)]
    todo &= ok(mas[0] < mas[1] < mas[2], f"y subirlo suma cambios ({', '.join(f'{x:.1f}' for x in mas)} compases distintos de 8)")
    # Densidad = fraseo (0.280.0, goa/fraseo.py).
    fila = lambda ns: [frozenset(t % 96 // 6 for t, *_ in ns if t // 96 == c) for c in range(8)]  # noqa: E731
    straight = [("rolling", {}), ("arpegio3", {}), ("acido", {}), ("marbles", {})] + [("clasico", {"figura": f}) for f in generador.FIGURAS] + [("psytrance", {"figura": "octavas"})]
    for estilo, x in straight:
        todo &= ok(all(len(c) == 16 for s in SEEDS[:12] for c in fila(notas(estilo, s, gestos=0.0, densidad=1.0, **x))), f"{estilo} {x.get('figura', '')}: al 100 % suenan las 16")
    todo &= ok(all(c == {i for i in range(16) if i % 4 != 1} for s in SEEDS[:12] for c in fila(notas("galope", s, gestos=0.0))), "galope: al 100 % es su galope, sin huecos de más ni rellenos")
    for estilo, x in (("rolling", {}), ("acido", {}), ("galope", {}), ("psy_chill", {}), ("psytrance", {"figura": "puntillo"}), ("goapsy", {})):
        partes, sube, dibujos = [], True, 0
        for s in SEEDS[:15]:
            lleno = {n[0] // 6 for n in notas(estilo, s, **x)}
            por = {d: {n[0] // 6 for n in notas(estilo, s, densidad=d, **x)} for d in (0.3, 0.5, 0.75, 0.9)}
            partes.append([len(por[d]) / len(lleno) / d for d in por])
            sube &= por[0.3] <= por[0.5] <= por[0.75] <= por[0.9] <= lleno
            dibujos += len({frozenset(p % 16 for p in por[0.75] if p // 16 == c) for c in range(8)})
        medias = [sum(c) / len(partes) for c in zip(*partes)]
        todo &= ok(all(0.9 < m < 1.1 for m in medias) and sube, f"{estilo}: suena la parte pedida y subir la densidad solo agrega ({', '.join(f'{m:.2f}' for m in medias)})")
        todo &= ok(dibujos / 15 >= 3, f"{estilo} al 75 %: {dibujos / 15:.1f} compases distintos de 8")
    # La densidad solo saca notas: sueltas, repartidas y sin dibujar un ritmo de silencios (0.304.0, REGLAS.md).
    def raleo(que, llena, d, juntas):
        """`llena` y `quedan`: pasos que suenan al 100 % y a la densidad `d`, por seed."""
        repite = seguidas = 0
        iguales = 8
        for a, b in llena:
            faltan = a - b
            repite = max(repite, max(sum(p + 16 * c in faltan for c in range(8)) for p in range(16)))
            iguales = min(iguales, len({frozenset(p % 16 for p in faltan if p // 16 == c) for c in range(8)}))
            n = 0
            for p in sorted(a):
                n = n + 1 if p in faltan else 0
                seguidas = max(seguidas, n)
        return ok(repite <= round(8 * (1 - d)) + 2 and iguales >= 6 and seguidas <= juntas,
                  f"{que} al {d:.0%}: un mismo lugar falta en {repite} de 8 compases, {iguales} o más compases con huecos distintos, a lo más {seguidas} notas seguidas")
    pasos = lambda ns: frozenset(n[0] // 6 for n in ns)   # noqa: E731
    for estilo, x in (("rolling", {}), ("galope", {}), ("arpegio3", {}), ("clasico", {"figura": "pedal"}), ("psytrance", {"figura": "riff"})):
        for d in (0.8, 0.7, 0.5):
            todo &= raleo(estilo, [(pasos(notas(estilo, s, gestos=0.0, **x)), pasos(notas(estilo, s, gestos=0.0, densidad=d, **x))) for s in SEEDS[:12]], d, 3)
    todo &= ok(len({fila(notas("rolling", s, densidad=0.6))[1] for s in SEEDS}) >= 20, "y cada seed respira distinto")
    piso = sum(all(0 in c for c in fila(notas("rolling", s, densidad=0.5))) for s in SEEDS)
    todo &= ok(piso >= 38, f"el uno no se pierde al 50 % ({piso} de 40 seeds)")
    for tipo in ("auto", "noventa"):       # los leads duran más de 8 compases: todos los bloques respiran parejo
        partes = []
        for c in range(2):
            lleno = [{n[0] // 6 for n in notas("psytrance", s, 16, figura="melodia", lead_tipo=tipo, densidad=d) if n[0] // 768 == c} for s in SEEDS[:8] for d in (1.0, 0.75)]
            partes.append(sum(map(len, lleno[1::2])) / max(1, sum(map(len, lleno[::2]))))
        todo &= ok(all(0.65 < p < 0.85 for p in partes), f"lead {tipo} al 75 %: suena la parte pedida en cada bloque de 8 ({partes[0]:.2f} y {partes[1]:.2f})")
    # Bajos y figuras de célula fija: cada seed calla otros tiempos, y la célula del estilo no se rompe.
    fabrica_bajo = estudio.de_fabrica(normalizar(tomllib.loads((raiz / "config.ejemplo.toml").read_text("utf-8"))), "bajo")

    def bajo(estilo, seed, **x):
        ns = estudio.capturar(fabrica_bajo, "bajo", 8, None, dict({"estilo": estilo, "seed": seed, "aires": 0.5}, **x),
                              {"tonica": "F", "escala": "frigio"}, 0, pura=True)["notas"]
        return frozenset(n[0] // 6 for n in ns)
    ritmos = {}
    for estilo in ("goa90", "goa90_var", "goa90_mezcla", "goa90_lsd", "goa90_303", "goa90_capas", "goa90_grave", "goa90_alta", "rolling", "offbeat", "trote"):
        llenas = bajo(estilo, SEEDS[0], aires=0.0)
        ritmos[estilo] = [bajo(estilo, s) for s in SEEDS[:20]]
        todo &= ok(len(set(ritmos[estilo])) >= 12, f"bajo {estilo}: {len(set(ritmos[estilo]))} ritmos en 20 seeds")
        if estilo in ("goa90", "rolling"):
            for d in (0.8, 0.7, 0.5):
                todo &= raleo(f"bajo {estilo}", [(bajo(estilo, s, aires=0.0), bajo(estilo, s, aires=0.0, densidad=d)) for s in SEEDS[:12]], d, 3)
    todo &= ok(all(min(r) // 4 == 0 and all(any(p // 16 == c for p in r) for c in range(8)) for r in ritmos["goa90"]), "bajo goa90: ningún compás queda vacío")
    todo &= ok(sum({p // 4 for p in a} == {p // 4 for p in b} for a, b in zip(ritmos["goa90"], ritmos["rolling"])) <= 1, "la misma seed no calla igual en Goa 90 y en rolling")
    todo &= ok(bajo("goa90", SEEDS[1], densidad=0.5) <= bajo("goa90", SEEDS[1], densidad=0.8) <= bajo("goa90", SEEDS[1]), "bajo: subir la densidad solo agrega")
    # Medio compás vacío suena a falla: nadie lo abre sin que se lo pidan (0.302.0). Hasta la 0.301 esta prueba exigía lo contrario.
    def vacio(ns):
        """El tramo más largo sin ninguna nota sonando, en pasos."""
        peor = fin = 0
        for t, _, _, d in sorted(ns):
            peor, fin = max(peor, t - fin), max(fin, t + d)
        return max(peor, 768 - fin) / 6
    from goa import bajo as motor_bajo, obra
    vueltas = [obra.avance_de("bajo", obra.receta_nueva("bajo", "rolling", comp=2, dens=d), en) for d in (100, 70) for en in (0, 2, 4)]
    todo &= ok(vueltas == [0, 0, 0, 0, 2, 4], "bajo con patrón de 2 compases: cada vuelta ralea en otros lugares")
    for estilo in motor_bajo.ESTILOS:
        aj = {**obra.ajustes_de("bajo", obra.receta_nueva("bajo", estilo), "bajo"), "remates": False}
        fijo = estudio.capturar(fabrica_bajo, "bajo", 8, None, {**aj, "seed": SEEDS[0]}, {"tonica": "F", "escala": "frigio"}, 0, pura=True)["notas"]
        todo &= ok(vacio(fijo) <= 3.5, f"bajo {estilo} de fábrica: el silencio más largo es de {vacio(fijo):.1f} pasos")
        if estilo in ("rolling", "fullon", "galope", "goa90", "goa90_303", "saltado", "chillgressive"):
            peor = max(vacio(estudio.capturar(fabrica_bajo, "bajo", 8, None, {**aj, "seed": s, "densidad": 0.6}, {"tonica": "F", "escala": "frigio"}, 0, pura=True)["notas"]) for s in SEEDS[:12])
            todo &= ok(peor < 7, f"bajo {estilo} al 60 %: nunca calla dos tiempos seguidos ({peor:.1f} pasos)")
    figuras = [("rolling", {}), ("galope", {}), ("arpegio3", {}), ("acido", {}), ("psy_chill", {}), ("euclidiano", {}), ("marbles", {})]
    figuras += [("clasico", {"figura": f}) for f in generador.FIGURAS] + [("psytrance", {"figura": f}) for f in generador.FIGURAS_PSY if f not in ("melodia", "piano", "espacio")]     # su silencio es por diseño (REGLAS.md)
    for estilo, x in figuras:
        peor = max(vacio(notas(estilo, s, **x)) for s in SEEDS[:20])
        todo &= ok(peor <= 6, f"{estilo} {x.get('figura', '')}: al 100 % el silencio más largo es de {peor:.1f} pasos")
    for estilo, x in (("rolling", {}), ("arpegio3", {}), ("clasico", {"figura": "pedal"}), ("galope", {}), ("psytrance", {"figura": "riff"})):
        for d in (0.8, 0.6):
            peor = max(vacio(notas(estilo, s, densidad=d, **x)) for s in SEEDS[:20])
            todo &= ok(peor < 7, f"{estilo}: al {d:.0%} el silencio más largo es de {peor:.1f} pasos")
    for posicion in ("offbeat",):
        mudos = [callados(notas("rolling", s, posicion=posicion)) for s in SEEDS]
        todo &= ok(all(fijos(m) <= {0, 4, 8, 12} for m in mudos), f"rolling {posicion}: solo calla en los bombos")
    for estilo in ("largas", "ambient"):
        mudo = sum(len(callados(notas(estilo, s))) for s in SEEDS) / (40 * 128)
        todo &= ok(mudo < 0.02, f"{estilo}: las notas llegan hasta la siguiente (callado {mudo:.0%})")
        corto = sum(len(callados(notas(estilo, s, gate=0.2))) for s in SEEDS) / (40 * 128)
        todo &= ok(corto > 0.3, f"{estilo}: bajar el gate las acorta (callado {corto:.0%})")
    print("Todo bien" if todo else "HAY FALLAS")
    return todo


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
