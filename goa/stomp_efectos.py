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
  "tono"                     semitonos de DualShft: -24..-1, décimas -0.9..+0.9 y +1..+24
"""

EFECTOS = {
    480: ('DualShft', 8, [
        ('Ptch1', 66, 49, 'tono'),
        ('Ptch2', 66, 19, 'tono'),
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
    if tipo == "tono":
        if valor < 24:
            return f"{valor - 24} st"
        if valor < 43:
            return f"{(valor - 33) / 10:+.1f} st" if valor != 33 else "0 st"
        return f"+{valor - 42} st"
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
            if tipo in ("notas", "notas_antes", "lista_y", "tono"):
                d["etiquetas"] = [etiqueta(p, v) for v in range(p[1] + 1)]
            ps.append(d)
        out.append({"id": fx, "nombre": nom, "perillas": ps})
    return out


# --- Sets de fábrica para psy ---
# Cada set es una cadena (en orden de la señal) con las perillas que cambian respecto de las de
# fábrica de cada efecto (valores del pedal: los de nota según las tablas de arriba). Máximo 3
# efectos: el pedal suma lo que pide cada uno y con más se puede quedar sin procesador.
SETS = [
    # Leads
    ("lead_eco", "Lead", "Lead Goa · eco 1/16.", "Phaser lento que respira cada 4 compases y eco de cinta en semicorchea con puntillo: el lead clásico del Goa.",
     [("Sweep", True, {"Type": 1, "Rate": 105, "Depth": 45, "Cntr": 55, "Reso": 45, "Shape": 1, "Mix": 70}),
      ("GRDELAY", True, {"Type": 1, "Time": 105, "Fdbk": 45, "Tone": 55, "Char": 25, "Duck": 30, "Mix": 45})]),
    ("lead_ping", "Lead", "Lead psy · ping 1/8", "Delay que rebota de lado a lado en corcheas, apartándose mientras tocas, con un aire de fondo.",
     [("GRDELAY", True, {"Type": 0, "Time": 106, "Fdbk": 40, "Tone": 65, "Duck": 45, "Mix": 45, "Stereo": 2}),
      ("Washout", True, {"Wash": 25, "Tone": 55, "Size": 60, "Tail": 50})]),
    ("lead_tresillo", "Lead", "Lead · tresillo dub", "Eco dub en tresillo de corchea, oscuro y saturado, para frases sueltas con mucho espacio.",
     [("GRDELAY", True, {"Type": 2, "Time": 104, "Fdbk": 60, "Tone": 40, "Char": 40, "Duck": 20, "Mix": 50})]),
    # Ácido
    ("acido_filtro", "Ácido", "Ácido · filtro + dub", "Pasabajos resonante que abre y cierra cada compás y eco dub en 1/8.: la 303 empapada.",
     [("Sweep", True, {"Type": 4, "Rate": 109, "Depth": 60, "Cntr": 35, "Reso": 75, "Shape": 0, "Tone": 60, "Mix": 100}),
      ("GRDELAY", True, {"Type": 2, "Time": 108, "Fdbk": 60, "Tone": 45, "Char": 40, "Mix": 40})]),
    ("acido_sucio", "Ácido", "Ácido · sucio", "Distorsión RAT al medio, filtro pasabanda al azar en corcheas y eco corto: más agresivo.",
     [("DirtBox", True, {"Model": 3, "Drive": 45, "Tone": 70, "Mix": 60, "Level": 45}),
      ("Sweep", True, {"Type": 5, "Rate": 113, "Depth": 50, "Cntr": 50, "Reso": 60, "Shape": 5, "Mix": 100}),
      ("GRDELAY", True, {"Type": 0, "Time": 103, "Fdbk": 30, "Mix": 30})]),
    # Pads
    ("pad_espacial", "Pad", "Pad espacial", "Octava y quinta arriba con ecos largos y una nube que se queda sonando.",
     [("DualShft", True, {"Ptch1": 54, "Ptch2": 49, "Dly1": 109, "Dly2": 110, "Div": 4, "Depth": 10, "Mix": 30}),
      ("Washout", True, {"Wash": 55, "Tone": 45, "Size": 80, "Tail": 70})]),
    ("pad_gate", "Pad", "Pad gateado", "Gate euclidiano de 8 en 16 sobre el pad, con eco: el pad entrecortado del trance psicodélico.",
     [("EuGate", True, {"Notes": 7, "Steps": 15, "Gap": 20, "Soft": 25, "Mix": 100}),
      ("GRDELAY", True, {"Type": 0, "Time": 108, "Fdbk": 30, "Mix": 30})]),
    ("pad_flanger", "Pad", "Pad · flanger lento", "Flanger que recorre 8 compases y aire largo: un pad que se mueve solo.",
     [("Sweep", True, {"Type": 2, "Rate": 101, "Depth": 60, "Cntr": 40, "Reso": 55, "Shape": 1, "Mix": 100}),
      ("Washout", True, {"Wash": 40, "Tone": 50, "Size": 70, "Tail": 60})]),
    # Rítmicos
    ("pump", "Rítmico", "Pump (sidechain)", "Bombea con cada negra, como si el bombo empujara el sonido, con un poco de sala.",
     [("Breather", True, {"Targt": 2, "Shape": 0, "Depth": 70, "Div": 2, "Curve": 60, "Verb": 25, "Size": 50})]),
    ("poli_gate", "Rítmico", "Gate polirrítmico", "5 golpes en 12 pasos contra el compás: el patrón se corre y vuelve.",
     [("EuGate", True, {"Notes": 4, "Steps": 11, "Gap": 15, "Soft": 20, "Mix": 100}),
      ("GRDELAY", True, {"Type": 0, "Time": 106, "Fdbk": 35, "Mix": 35, "Stereo": 2})]),
    ("glitch", "Rítmico", "Glitch", "Paquetes perdidos que tartamudean y eco al revés: para intervenir una secuencia que ya suena.",
     [("SGNL", True, {"Loss": 35, "Size": 30, "Fill": 1, "Burst": 50, "Jump": 30, "Mix": 60}),
      ("GRDELAY", True, {"Type": 3, "Time": 106, "Fdbk": 35, "Mix": 40})]),
    # Transiciones
    ("rise_8", "Transición", "Rise · 8 compases", "Ruido que sube 8 compases (se dispara al prenderlo) y un pasaaltos que abre: para las subidas.",
     [("Sweep", True, {"Type": 6, "Rate": 101, "Depth": 60, "Cntr": 30, "Reso": 40, "Shape": 2, "Mix": 100}),
      ("Takeoff", False, {"Dir": 0, "Length": 3, "Color": 30, "Wind": 40, "Grain": 10, "Range": 70, "Var": 35, "Vol": 55})]),
    ("break_freeze", "Transición", "Break · congelar", "Congela lo último que sonó en un loop de corchea que va y vuelve, con nube: prende la primera posición en el break.",
     [("Scrub", False, {"Pos": 600, "Grain": 107, "Rec": 1, "Glide": 30, "Dir": 2, "Spray": 20, "Mix": 100}),
      ("Washout", True, {"Wash": 45, "Tone": 45, "Size": 70, "Tail": 80})]),
    ("dub_siren", "Transición", "Sirena dub", "Sirena de dos tonos a tempo con eco largo: prende la posición para dispararla.",
     [("DubSiren", False, {"Trig": 2, "Mode": 1, "Rate": 107, "Vol": 45, "Fdbk": 75}),
      ("Washout", True, {"Wash": 30, "Size": 60, "Tail": 60})]),
    # Chill
    ("chill_coro", "Chill", "Psy chill · coro de monjes", "Coro grave que acompaña lo que toques, abriendo y cerrando la vocal cada compás.",
     [("Choral", True, {"Choir": 15, "Size": 2, "Chord": 23, "Sing": 6, "Pace": 4, "Feel": 30, "Glide": 30, "Mix": 40, "Width": 70}),
      ("Washout", True, {"Wash": 40, "Tone": 45, "Size": 75, "Tail": 70})]),
    ("chill_cinta", "Chill", "Chill · cinta lejana", "Eco de cinta en negra con mucho vaivén y aire: lo-fi tranquilo.",
     [("GRDELAY", True, {"Type": 1, "Time": 109, "Fdbk": 55, "Tone": 40, "Char": 60, "Mix": 45}),
      ("Washout", True, {"Wash": 35, "Tone": 40, "Size": 65, "Tail": 60})]),
]

_POR_NOMBRE = {e[0]: fx for fx, e in EFECTOS.items()}


def cadena_de_set(cadena):
    """La cadena de un set como la guarda la configuración: [{fx, on, v}]."""
    out = []
    for nombre_fx, on, perillas in cadena:
        fx = _POR_NOMBRE[nombre_fx]
        ps = EFECTOS[fx][2]
        nombres = [p[0] for p in ps]
        desconocidas = set(perillas) - set(nombres)
        if desconocidas:
            raise ValueError(f"{nombre_fx}: perillas desconocidas {desconocidas}")
        out.append({"fx": fx, "on": on, "v": [max(0, min(p[1], perillas.get(p[0], p[2]))) for p in ps]})
    return out


def sets():
    """Para la app: los sets de fábrica (clave, tipo, nombre, texto, cadena)."""
    return [{"clave": c, "tipo": t, "nombre": n, "texto": x, "cadena": cadena_de_set(cad)} for c, t, n, x, cad in SETS]
