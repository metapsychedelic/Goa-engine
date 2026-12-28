"""Prueba la armonía guiada (mapa armónico de los pads), el modo libre y las opciones, sin hardware.

  python3 -m pruebas.armonia            desde la carpeta goa-engine
"""

import tomllib

from goa import generador
from goa.config import a_toml, normalizar
from goa.escalas import Tonalidad

from .dialogo import base, colgadas, correr, ok

NOTA_LARGA = 41  # F2, la que manda correr() en cada compás


def armar(modo="guiada", tension=0.3, secuencia=True, dialogo=False, **pads):
    cfg = base()
    cfg["musica"].update(armonia=modo, tension=tension)
    cfg["dialogo"]["activo"] = dialogo
    cfg["pads"].update(dict(activo=True, disparo=2, progresion="andaluza", acorde="triada",
                            cambia_cada=2, variacion=0.0, suspensiones=0.0), **pads)
    s = cfg["secuencia"][0]
    s.update(activa=secuencia, disparo=2, estilo="rolling", swing=0.0, saltos=0.0, mutacion=0.0)
    return cfg


def eventos(salida, sal, canal, tipo="note_on"):
    return [(t, n) for t, s, ti, c, n, _ in salida if ti == tipo and s == sal and c == canal]


def de_secuencia(salida, cfg):
    s = cfg["secuencia"][0]
    return eventos(salida, s["salida"], s["canal"] - 1)


def en_escala(salida, cfg):
    escala = Tonalidad(cfg["musica"]["tonica"], cfg["musica"]["escala"])
    return all((n - escala.tonica) % 12 in escala.intervalos for _, _, ti, _, n, _ in salida if ti == "note_on")


def es_aproximacion(n, clases, tonalidad):
    """Nota común con el acorde que viene, o un paso de escala junto a una de sus notas."""
    return n % 12 in clases or any(tonalidad.nota(n, d, "escala") % 12 in clases for d in (1, -1))


if __name__ == "__main__":
    todo = True

    print("Secuencias guiadas")
    cfg = armar()
    salida, motor = correr(cfg, compases=16)
    notas = de_secuencia(salida, cfg)
    ton = motor.tonalidad
    momentos = {t: motor.pads.momento(t // 6, NOTA_LARGA) for t, _ in notas}
    fuertes = [(t, n) for t, n in notas if generador.es_fuerte(cfg["secuencia"][0]["posicion"], t // 6)]
    todo &= ok(bool(fuertes) and all(n % 12 in momentos[t].clases for t, n in fuertes),
               f"en los tiempos fuertes, notas del acorde ({len(fuertes)} de {len(notas)} notas)")
    largo = 2 * 96
    cambios = list(range(largo, 16 * 96, largo))
    ultimas = [max((tn for tn in notas if tn[0] < c), default=None) for c in cambios]
    bien = [es_aproximacion(n, momentos[t].clases_siguiente, ton) for t, n in ultimas]
    todo &= ok(all(bien), f"la última nota antes de cada cambio lleva al acorde que viene ({len(ultimas)} cambios)")
    raices = {motor.pads.momento(c // 6, NOTA_LARGA).raiz % 12 for c in [0] + cambios}
    todo &= ok(len(raices) == 4, "sigue los 4 acordes de la progresión (andaluza)")
    todo &= ok(en_escala(salida, cfg) and colgadas(salida) == 0, "todo en la escala y sin notas colgadas")
    todo &= ok(correr(cfg, compases=16)[0] == salida, "misma variante, misma salida")

    cfg = armar(cambia_cada=8)
    respiro, generador.RESPIRO = generador.RESPIRO, 0   # sin el respiro del final de la frase
    notas = de_secuencia(correr(cfg, compases=8)[0], cfg)
    generador.RESPIRO = respiro
    compases = [[(t % 96, n) for t, n in notas if t // 96 == c] for c in range(1, 7)]
    todo &= ok(all(c == compases[0] for c in compases), "con el mismo acorde, el motivo se repite igual (no varía al azar)")

    cfg = armar(tension=0.0)
    salida, motor = correr(cfg, compases=16)
    notas = de_secuencia(salida, cfg)
    fuera = [(t, n) for t, n in notas if n % 12 not in motor.pads.momento(t // 6, NOTA_LARGA).clases
             and not motor.pads.momento(t // 6, NOTA_LARGA).cambia_pronto]
    todo &= ok(not fuera, "tensión 0: todas son notas del acorde (salvo las que anticipan)")

    sin_anticipar = armar(tension=0.0)
    sin_anticipar["musica"]["anticipar"] = False
    salida, motor = correr(sin_anticipar, compases=16)
    todo &= ok(all(n % 12 in motor.pads.momento(t // 6, NOTA_LARGA).clases for t, n in de_secuencia(salida, sin_anticipar)),
               "sin anticipar: la última nota se queda en el acorde que suena")

    print("\nModo libre")
    libre = de_secuencia(correr(armar("libre"))[0], armar())
    todo &= ok(libre != de_secuencia(correr(armar())[0], armar()), "libre suena distinto de guiada")
    todo &= ok(libre == de_secuencia(correr(armar("libre", tension=1.0))[0], armar()),
               "en libre la tensión no cambia nada (suena como antes)")
    propio = armar()
    propio["secuencia"][0]["armonia"] = "libre"
    todo &= ok(de_secuencia(correr(propio)[0], propio) == libre, "una secuencia en libre aunque el general sea guiada")
    propio = armar("libre")
    propio["secuencia"][0]["armonia"] = "guiada"
    todo &= ok(de_secuencia(correr(propio)[0], propio) == de_secuencia(correr(armar())[0], armar()),
               "y en guiada aunque el general sea libre")

    print("\nSin pads")
    cfg = armar(activo=False)
    salida, motor = correr(cfg, compases=8)
    clases = {motor.tonalidad.nota(NOTA_LARGA, g, "escala") % 12 for g in (0, 2, 4)}
    todo &= ok(all(n % 12 in clases for t, n in de_secuencia(salida, cfg) if generador.es_fuerte("offbeat", t // 6)),
               "la armonía es el acorde de la escala sobre la nota larga")

    print("\nPads que solo guían")
    cfg = armar(suenan=False)
    salida, motor = correr(cfg, compases=16)
    todo &= ok(not eventos(salida, cfg["pads"]["salida"], cfg["pads"]["canal"] - 1), "los pads no mandan notas")
    notas = de_secuencia(salida, cfg)
    todo &= ok(len({n % 12 for t, n in notas if t % largo == 6}) >= 3 and colgadas(salida) == 0,
               "pero las secuencias igual siguen la progresión")

    print("\nSuspensiones")
    cfg = armar(secuencia=False, suspensiones=1.0, rasgueo=0)
    salida, motor = correr(cfg, compases=16)
    pads = eventos(salida, cfg["pads"]["salida"], cfg["pads"]["canal"] - 1)
    resoluciones = [t for t, _ in pads if t % largo == 26]
    todo &= ok(len(resoluciones) >= 3, f"una voz resuelve un tiempo después del cambio ({len(resoluciones)} cambios)")
    sonando, maximo = set(), 0
    for t, s, ti, c, n, _ in salida:
        if s == cfg["pads"]["salida"] and c == cfg["pads"]["canal"] - 1:
            (sonando.add if ti == "note_on" else sonando.discard)(n)
            maximo = max(maximo, len(sonando))
    todo &= ok(maximo <= cfg["pads"]["voces"] and colgadas(salida) == 0, "nunca más voces que las del acorde, sin colgadas")
    sin = armar(secuencia=False, suspensiones=0.0, rasgueo=0)
    todo &= ok(not [t for t, _ in eventos(correr(sin)[0], cfg["pads"]["salida"], cfg["pads"]["canal"] - 1) if t % largo == 26],
               "sin suspensiones, el acorde cambia de una vez")

    print("\nLlamada y respuesta guiada")
    cfg = armar(secuencia=False, dialogo=True)
    cfg["llamada"]["oscuridad"] = cfg["respuesta"]["oscuridad"] = 0.6
    salida, motor = correr(cfg, compases=16)
    malas = 0
    for voz in ("llamada", "respuesta"):
        notas = eventos(salida, cfg[voz]["salida"], cfg[voz]["canal"] - 1)
        for c in range(16):
            del_compas = [tn for tn in notas if tn[0] // 96 == c]
            if not del_compas:
                continue
            t, n = max(del_compas)
            m = motor.pads.momento(t // 6, NOTA_LARGA)
            if not (n % 12 in m.clases or (m.cambia_pronto and es_aproximacion(n, m.clases_siguiente, ton))):
                malas += 1
    todo &= ok(malas == 0, "cada voz cierra su motivo en el acorde (o llevando al que viene)")
    todo &= ok(en_escala(salida, cfg) and colgadas(salida) == 0, "todo en la escala y sin notas colgadas")
    ultra = armar(secuencia=False, dialogo=True)
    ultra["llamada"]["oscuridad"] = 1.0
    salida, motor = correr(ultra, compases=16)
    llamada = eventos(salida, ultra["llamada"]["salida"], ultra["llamada"]["canal"] - 1)
    todo &= ok(any((n - motor.pads.momento(t // 6, NOTA_LARGA).raiz) % 12 == 1 for t, n in llamada),
               "ultra oscuro conserva su ♭2 contra la raíz del acorde")
    libre = armar("libre", secuencia=False, dialogo=True)
    propio = armar(secuencia=False, dialogo=True)
    propio["dialogo"]["armonia"] = "libre"
    todo &= ok(correr(libre)[0] == correr(propio)[0], "el diálogo en libre aunque el general sea guiada")

    print("\nVoicing de los pads (MicroFreak: 4 voces, filtro compartido)")
    from goa import generos
    for genero in generos.ORDEN:
        cfg = normalizar(generos.aplicar(base(), genero))
        cfg["dialogo"]["activo"] = False
        cfg["pads"].update(activo=True, disparo=2)
        salida, motor = correr(cfg, compases=64)
        sonando, maximo, choques = set(), 0, 0
        largo = cfg["pads"]["cambia_cada"] * 96
        for t, sal, ti, c, n, _ in salida:
            if sal != cfg["pads"]["salida"] or c != cfg["pads"]["canal"] - 1:
                continue
            (sonando.add if ti == "note_on" else sonando.discard)(n)
            maximo = max(maximo, len(sonando))
            if t % largo >= 96:  # pasado el primer compás del acorde (las suspensiones ya resolvieron)
                choques += any((b - a) % 12 == 1 for a in sonando for b in sonando if b > a)
        todo &= ok(maximo <= cfg["pads"]["voces"] and not choques,
                   f"{generos.GENEROS[genero]['nombre']:<14} máx. {maximo} notas (drone incluido), sin medio tono ni ♭9 entre voces")

    print("\nTexturas de los pads")
    def sonando_en(salida, cfg, marcas):
        cur, i, ev, out = set(), 0, [e for e in salida if e[1] == cfg["pads"]["salida"]], []
        for mk in marcas:
            while i < len(ev) and ev[i][0] <= mk:
                t, s, ti, c, n, _ = ev[i]
                (cur.add if ti == "note_on" else cur.discard)(n)
                i += 1
            out.append((mk, sorted(cur)))
        return out
    marcas = range(96, 16 * 96, 192)
    cfg = armar(secuencia=False, textura="nota", rasgueo=0)
    salida, motor = correr(cfg, compases=16)
    snaps = sonando_en(salida, cfg, marcas)
    todo &= ok(all(len(n) == 1 and n[0] % 12 == motor.pads.momento(t // 6, NOTA_LARGA).raiz % 12 for t, n in snaps)
               and colgadas(salida) == 0, "nota sola: una nota, la raíz de cada acorde")
    todo &= ok(all(n[0] < 48 for t, n in snaps), "y grave (bajo C3)")
    for drone in (False, True):
        cfg = armar(secuencia=False, textura="raiz_acorde", rasgueo=0, drone=drone)
        salida, motor = correr(cfg, compases=16)
        snaps = sonando_en(salida, cfg, marcas)
        bien = all(len(n) <= cfg["pads"]["voces"] for t, n in snaps)
        raiz = all(n[1 if drone else 0] % 12 == motor.pads.momento(t // 6, NOTA_LARGA).raiz % 12 for t, n in snaps if len(n) > 1)
        registro = max(n[1 if drone else 0] for t, n in snaps) - min(n[1 if drone else 0] for t, n in snaps) <= 12
        if drone:
            raiz &= all(n[0] < n[1] for t, n in snaps)  # el drone queda abajo de todo
        todo &= ok(bien and raiz and registro and colgadas(salida) == 0,
                   "raíz grave + acorde" + (" + drone" if drone else "") + ": la raíz abajo, sin pasar de 4 voces ni irse de registro")

    print("\nEscalas misteriosas, escala de color y ♭2")
    from goa import pads as modpads
    from goa.escalas import ESCALAS, ESCALAS_COLOR
    todo &= ok(ESCALAS["doble_armonica"] == [0, 1, 4, 5, 7, 8, 11] and "persa" not in ESCALAS
               and ESCALAS_COLOR["persa"] == [0, 1, 4, 5, 6, 8, 11] and ESCALAS_COLOR["enigmatica"] == [0, 1, 4, 6, 8, 10, 11],
               "doble armónica en Música; persa y enigmática solo como color")
    cfg = armar(progresion="aleatoria")
    cfg["musica"]["escala"] = "doble_armonica"
    salida, motor = correr(cfg, compases=16)
    todo &= ok(en_escala(salida, cfg) and colgadas(salida) == 0, "en doble armónica todo queda en la escala (pads al azar, bajo y secuencias)")
    todo &= ok(modpads.raiz_tension(ESCALAS["doble_armonica"]) == 1, "su acorde de tensión es el ♭II")
    todo &= ok(modpads.PROGRESIONES["i_bVII_bVI_bVII"] == [0, 6, 5, 6] and modpads.PROGRESIONES["i_bII_bVII_i"] == [0, 1, 6, 0],
               "progresiones nuevas: i–♭VII–♭VI–♭VII e i–♭II–♭VII–i")
    for prog in ("i_bVII_bVI_bVII", "i_bII_bVII_i"):
        cfg = armar(progresion=prog)
        salida, _ = correr(cfg, compases=8)
        todo &= ok(en_escala(salida, cfg) and colgadas(salida) == 0, f"{prog} suena en la escala, sin notas colgadas")
    # Escala de color: la secuencia toca en persa, los pads siguen en frigio dominante.
    for modo in ("libre", "guiada"):
        cfg = armar(modo=modo, tension=1.0, secuencia=True, progresion="i_bII")
        cfg["musica"]["escala"] = "frigio_dominante"
        cfg["secuencia"][0].update(escala_color="persa", densidad=1.0, posicion="todos", estilo="psy_chill", seed="P0x")
        cfg = normalizar(cfg)
        salida, _ = correr(cfg, compases=8)
        sec = {n % 12 for _, n in de_secuencia(salida, cfg)}
        persa = {(5 + i) % 12 for i in ESCALAS_COLOR["persa"]}
        otras = [n for t, s_, ti, c, n, _ in salida if ti == "note_on" and c != cfg["secuencia"][0]["canal"] - 1]
        todo &= ok(sec <= persa | {(5 + i) % 12 for i in ESCALAS["frigio_dominante"]} and 11 in sec
                   and all((n - 5) % 12 in ESCALAS["frigio_dominante"] for n in otras),
                   f"{modo}: la secuencia toca en persa (aparece el Si, el ♭5) y lo demás sigue en frigio dominante")
    # ♭2
    def de_sec(semitono):
        cfg = armar(modo="libre", progresion="i_bII")
        cfg["secuencia"][0].update(semitono=semitono, densidad=1.0, posicion="todos", estilo="rolling")
        salida, _ = correr(normalizar(cfg), compases=4)
        return de_secuencia(salida, cfg)
    sin, con = de_sec(0.0), de_sec(1.0)
    fuertes = lambda ev: [n for t, n in ev if (t // 6) % 4 == 0]  # noqa: E731
    gb = lambda ev: sum(1 for t, n in ev if n % 12 == 6 and (t // 6) % 4)  # noqa: E731
    todo &= ok(gb(con) > gb(sin) and gb(con) >= len([1 for t, n in con if (t // 6) % 4]) * 0.9 and fuertes(con) == fuertes(sin),
               f"♭2 al máximo: los pasos débiles van a Solb ({gb(sin)} → {gb(con)}) y los fuertes no cambian")

    print("\nConfiguración")
    cfg = normalizar(armar(suenan=False, suspensiones=0.7))
    cfg["dialogo"]["armonia"] = "libre"
    todo &= ok(normalizar(tomllib.loads(a_toml(cfg))) == cfg, "se guarda y se lee igual")
    todo &= ok(normalizar(base())["musica"]["armonia"] == "guiada", "por defecto la armonía es guiada")

    print("\nTodo bien" if todo else "\nHay errores")
    raise SystemExit(0 if todo else 1)
