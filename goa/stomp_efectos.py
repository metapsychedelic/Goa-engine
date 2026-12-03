"""Catálogo de los efectos del pack de MIDISTOMP (matujuice/zoom-ms-zdl-effects-pack) para el
Stomp: nombre, ID del pedal y cada perilla en su orden (nombre, máximo, de fábrica) con cómo
mostrar su valor. Sacado de los manifest_pedal.json del pack (todos con gid 8).

Formato de una perilla: (nombre, máximo, fábrica[, tipo, ...]):
  sin tipo                   el número tal cual
  "num", corrimiento         el número + corrimiento (DJFilter: -100..+100)
  "lista", [textos]          un texto por valor
  "lista_y", [textos]        textos para los primeros valores; después, segundos (Takeoff · Tail)
  "notas", desde, [notas]    desde `desde`, valores de nota a tempo; antes, tiempo libre
  "notas_antes", hasta, [n]  antes de `hasta`, valores de nota; después, segundos (Takeoff · Length)
"""

EFECTOS = {
    480: ('DualShft', 8, [
        ('Ptch1', 66, 49, 'num', -33),
        ('Ptch2', 66, 19, 'num', -33),
        ('Dly1', 112, 70, 'notas', 101, ['1/32', '1/16T', '1/16', '1/8T', '1/16.', '1/8', '1/4T', '1/8.', '1/4', '1/4.', '1/2', '1 compás']),
        ('Dly2', 112, 50, 'notas', 101, ['1/32', '1/16T', '1/16', '1/8T', '1/16.', '1/8', '1/4T', '1/8.', '1/4', '1/4.', '1/2', '1 compás']),
        ('Div', 16, 8, 'lista', ['4 compases', '3 compases', '2 compases', '1,5 compases', '1 compás', '1/2.', '1/2', '1/4.', '1/4', '1/8.', '1/8', '1/8T', '1/16', '1/16T', '1/32', '1/32T', '1/64']),
        ('Depth', 80, 29),
        ('Shape', 6, 0, 'lista', ['Tri', 'Sqr', 'Rand', 'Step', 'Sine', 'Rise', 'Fall']),
        ('Mix', 100, 50),
    ]),
    481: ('LOUDER', 8, [
        ('Gain', 180, 0),
        ('Ceil', 60, 59),
        ('Zoom', 15, 5),
        ('Rels', 60, 0),
        ('Style', 2, 0, 'lista', ['CLEAN', 'PUNCH', 'LOUD']),
        ('Mix', 100, 100),
    ]),
    485: ('DubSiren', 8, [
        ('Trig', 3, 1, 'lista', ['Hold', 'Pulse', 'SHold', 'SPuls']),
        ('Mode', 3, 1, 'lista', ['Wail', 'Fast', 'Slow', 'Laser']),
        ('Pitch', 100, 48),
        ('Rate', 112, 67, 'notas', 101, ['4 compases', '2 compases', '1 compás', '1/2.', '1/2', '1/4.', '1/4', '1/8.', '1/8', '1/8T', '1/16', '1/32']),
        ('Depth', 100, 34),
        ('Vol', 100, 50),
        ('Time', 100, 40),
        ('Fdbk', 125, 70),
        ('Pan', 100, 50, 'num', -50),
    ]),
    486: ('Choral', 8, [
        ('Choir', 16, 4, 'lista', ['MEN', 'WOMEN', 'KIDS', 'GIANT', 'M+W', 'M+KID', 'W+KID', 'G+M', 'G+W', 'G+KID', 'M+W+K', 'G+M+W', 'G+M+K', 'G+W+K', 'ALL', 'MONKS', 'GOSPL']),
        ('Size', 5, 2, 'lista', ['SOLO', 'DUO', 'TRIO', 'QUART', 'QUINT', 'SEXT']),
        ('Chord', 24, 0, 'lista', ['UNIS', '+1', '+2', '+3', '+4', '+5', '+6', '+7', '+8', '+9', '+10', '+11', 'OCT', 'MAJ', 'MIN', 'SUS2', 'SUS4', 'DIM', 'AUG', 'MAJ7', 'MIN7', 'DOM7', 'ADD9', 'OPEN', 'DRONE']),
        ('Sing', 11, 6, 'lista', ['AAH', 'EHH', 'EEE', 'OHH', 'OOH', 'MMM', 'OOAH', 'VOWL', 'LA', 'DOO', 'SWELL', 'CANON']),
        ('Pace', 16, 4, 'lista', ['4 compases', '3 compases', '2 compases', '1,5 compases', '1 compás', '1/2.', '1/2', '1/4.', '1/4', '1/8.', '1/8', '1/8T', '1/16', '1/16T', '1/32', '1/32T', '1/64']),
        ('Feel', 100, 40),
        ('Glide', 100, 20),
        ('Mix', 100, 70),
        ('Width', 100, 50),
    ]),
    487: ('WaveFold', 8, [
        ('Drive', 100, 40),
        ('Symm', 100, 50, 'num', -50),
        ('Tone', 100, 60),
        ('Level', 100, 50),
        ('Mix', 100, 100),
    ]),
    488: ('EuGate', 8, [
        ('Notes', 63, 4, 'num', 1),
        ('Steps', 63, 15, 'num', 1),
        ('Shift', 63, 0),
        ('Swing', 100, 0),
        ('Reset', 2, 0, 'lista', ['OFF', 'NOTE', 'PEDAL']),
        ('Gap', 50, 15),
        ('Soft', 100, 35),
        ('Mix', 100, 100),
    ]),
    489: ('SGNL', 8, [
        ('Loss', 100, 30),
        ('Size', 100, 40),
        ('Codec', 100, 30),
        ('Fill', 7, 1, 'lista', ['GAP', 'REPT', 'FADE', 'NOISE', 'REVRS', 'GARBL', 'LATE', 'RND']),
        ('Burst', 100, 30),
        ('Jump', 100, 20),
        ('Line', 3, 0, 'lista', ['HIFI', 'VOIP', 'PHONE', 'WALKY']),
        ('Edge', 100, 30),
        ('Mix', 100, 100),
    ]),
    490: ('Scrub', 8, [
        ('Pos', 600, 600),
        ('Grain', 112, 50, 'notas', 101, ['1/64', '1/32', '1/16T', '1/16', '1/8T', '1/16.', '1/8', '1/4T', '1/8.', '1/4', '1/4.', '1/2']),
        ('Rec', 2, 0, 'lista', ['LIVE', 'HOLD', 'STOMP']),
        ('Glide', 100, 40),
        ('Dir', 3, 0, 'lista', ['FWD', 'REV', 'PING', 'RAND']),
        ('Spray', 100, 0),
        ('Mix', 100, 50),
        ('Stereo', 1, 0, 'lista', ['MONO', 'ST']),
    ]),
    491: ('DirtBox', 8, [
        ('Model', 6, 3, 'lista', ['TS9', 'DIST+', 'DS-1', 'RAT2', 'MUFF', 'SFUZZ', 'MT-2']),
        ('Drive', 100, 50),
        ('Tone', 100, 80),
        ('Low', 24, 12, 'num', -12),
        ('Mid', 24, 12, 'num', -12),
        ('High', 24, 12, 'num', -12),
        ('ZNR', 100, 50),
        ('Level', 100, 50),
        ('Mix', 100, 100),
    ]),
    492: ('Washout', 8, [
        ('Wash', 100, 50),
        ('Tone', 100, 50),
        ('Size', 100, 50),
        ('Tail', 100, 60),
    ]),
    493: ('Breather', 8, [
        ('Targt', 3, 2, 'lista', ['DRY', 'VERB', 'BOTH', 'SEND']),
        ('Shape', 2, 0, 'lista', ['DUCK', 'GATE', 'RISE']),
        ('Depth', 100, 80),
        ('Div', 4, 2, 'lista', ['1/16', '1/8', '1/4', '1/2', '1 compás']),
        ('Shift', 100, 0),
        ('Curve', 100, 50),
        ('Verb', 100, 35),
        ('Size', 100, 50),
    ]),
    494: ('Takeoff', 8, [
        ('Dir', 1, 0, 'lista', ['UP', 'DOWN']),
        ('Length', 35, 2, 'notas_antes', 5, ['1 compás', '2 compases', '4 compases', '8 compases', '16 compases']),
        ('Color', 100, 25),
        ('Wind', 100, 40),
        ('Grain', 100, 0),
        ('Range', 100, 60),
        ('Var', 100, 35),
        ('Tail', 36, 0, 'lista_y', ['Off', '1 compás', '2 compases', '4 compases', '8 compases', '16 compases']),
        ('Vol', 100, 50),
    ]),
    495: ('GRDELAY', 8, [
        ('Type', 5, 0, 'lista', ['DIGI', 'TAPE', 'DUB', 'REVRS', 'TAPS', 'LOFI']),
        ('Time', 113, 108, 'notas', 101, ['1/32', '1/16T', '1/16', '1/8T', '1/16.', '1/8', '1/4T', '1/8.', '1/4', '1/4.', '1/2', '1 compás', '2 compases']),
        ('Fdbk', 120, 45),
        ('Tone', 100, 60),
        ('Char', 100, 30),
        ('Duck', 100, 0),
        ('Mix', 100, 50),
        ('Tail', 1, 1, 'lista', ['OFF', 'ON']),
        ('Stereo', 2, 1, 'lista', ['MONO', 'ST', 'PING']),
    ]),
    496: ('Sweep', 8, [
        ('Type', 7, 0, 'lista', ['PH 4', 'PH 8', 'FL +', 'FL -', 'LP', 'BP', 'HP', 'NTCH']),
        ('Rate', 115, 109, 'notas', 101, ['8 compases', '7 compases', '6 compases', '5 compases', '4 compases', '3 compases', '2 compases', '1,5 compases', '1 compás', '3/4', '1/2', '1/4', '1/8', '1/16', '1/32']),
        ('Depth', 100, 70),
        ('Cntr', 100, 50),
        ('Reso', 100, 40),
        ('Shape', 5, 0, 'lista', ['TRI', 'SINE', 'RISE', 'FALL', 'SQR', 'RAND']),
        ('Tone', 100, 50),
        ('Mix', 100, 100),
    ]),
    497: ('GRDLOOP', 8, [
        ('Mix', 100, 50),
        ('Roll', 5, 0, 'lista', ['OFF', '1/2', '1/4', '1/8', '1/16', '1/32']),
        ('Sync', 1, 0, 'lista', ['OWN', 'SLAVE']),
        ('Next', 3, 3, 'lista', ['NOW', 'BEAT', 'BAR', 'CYC']),
        ('Cycle', 31, 7, 'num', 1),
        ('Stop', 1, 0, 'lista', ['KEEP', 'HALT']),
    ]),
    501: ('Gooey', 8, [
        ('Thrsh', 400, 400),
        ('Ratio', 3, 2, 'lista', ['1.5:1', '2:1', '4:1', '10:1']),
        ('Zoom', 15, 1),
        ('Attck', 5, 4, 'lista', ['0.1 ms', '0.3 ms', '1 ms', '3 ms', '10 ms', '30 ms']),
        ('Rels', 4, 4, 'lista', ['0.1 s', '0.3 s', '0.6 s', '1.2 s', 'AUTO']),
        ('MkUp', 41, 1),
        ('Mix', 100, 100),
        ('SC HP', 20, 0),
    ]),
    502: ('DJFilter', 8, [
        ('DJ', 200, 100, 'num', -100),
        ('Reso', 100, 30),
        ('Level', 36, 24),
        ('Mix', 100, 100),
    ]),
    503: ('KickKill', 8, [
        ('Kill', 281, 81, 'num', 19),
        ('Mix', 100, 100),
    ]),
}

GID = 8   # categoría del pedal de todos los efectos del pack (los delays: 0x08)


def efecto(fx):
    """(nombre, gid, perillas) de un ID del pack, o None."""
    return EFECTOS.get(int(fx))


def nombre(fx):
    e = efecto(fx)
    return e[0] if e else f"Efecto {fx}"


def notas(perilla):
    """[(valor, texto)] de los valores de nota de una perilla, o []."""
    tipo = perilla[3] if len(perilla) > 3 else None
    if tipo == "notas":
        return [(perilla[4] + i, t) for i, t in enumerate(perilla[5])]
    if tipo == "notas_antes":
        return list(enumerate(perilla[5]))
    return []


def etiqueta(perilla, valor):
    """El valor de una perilla como lo muestra el pedal (más o menos)."""
    valor = int(valor)
    tipo = perilla[3] if len(perilla) > 3 else None
    if tipo == "num":
        return str(valor + perilla[4])
    if tipo == "lista":
        lista = perilla[4]
        return lista[valor] if 0 <= valor < len(lista) else str(valor)
    if tipo == "lista_y":
        lista = perilla[4]
        return lista[valor] if valor < len(lista) else f"{valor - len(lista) + 1} s"
    if tipo == "notas":
        desde, lista = perilla[4], perilla[5]
        return lista[valor - desde] if valor >= desde else f"libre {valor}"
    if tipo == "notas_antes":
        hasta, lista = perilla[4], perilla[5]
        return lista[valor] if valor < hasta else f"{valor - hasta + 1} s"
    return str(valor)


def catalogo():
    """Para la app: cada efecto con sus perillas (nombre, máximo, fábrica, opciones)."""
    out = []
    for fx, (nom, _, perillas) in sorted(EFECTOS.items(), key=lambda x: x[1][0].lower()):
        ps = []
        for p in perillas:
            tipo = p[3] if len(p) > 3 else None
            d = {"nombre": p[0], "max": p[1], "fabrica": p[2]}
            if tipo in ("lista",):
                d["opciones"] = list(p[4])
            elif tipo == "num":
                d["corrimiento"] = p[4]
            if notas(p):
                d["notas"] = notas(p)
            if tipo in ("notas", "notas_antes", "lista_y"):
                d["etiquetas"] = [etiqueta(p, v) for v in range(p[1] + 1)]
            ps.append(d)
        out.append({"id": fx, "nombre": nom, "perillas": ps})
    return out
