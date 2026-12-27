"""Líneas de hats, abiertos, shakers y rides por familia, y cuáles usa cada estilo de goa/beats.py.

16 pasos con la fuerza de 0 a 9; un texto de otro largo es un ciclo que se desfasa contra el compás. Son las mismas
familias del Groove del Taller (goa/web/ritmo.js).
"""

HATS = {
    "contra": ("0090009000900090", "0090009000900094", "0092009000920090", "0390009003900096", "0090029000900290", "0090009300900390"),
    "ocho": ("4090409040904090", "7090409070904090", "5090509050905096", "4090409340904093", "3080308030903090"),
    "corre": ("3264326432643264", "5294529452945294", "7345634573456345", "4394439443944396", "9354635493546354", "5384539453845396"),
    "huecos": ("0494049404940494", "0093009300930093", "0490049004900490", "0394009403940094", "0094039400940394"),
    "galope": ("9053905390539053", "4093409340934093", "9035003590350035", "0953095309530953", "5093509050935093"),
    "tres": ("9009009009009090", "0900900900900909", "9039039039039030", "900", "090030", "930630930360"),
    "impar": ("90300", "0903060", "9030600", "0090300603", "03090060", "09003060900"),
    "roto": ("9003904009030940", "0930090309300903", "9030090030900906", "0903004009039040", "0090390000930309", "9300930030093009"),
    "clave": ("9003009000903000", "0090030090030090", "0309003090030900", "3009003009003090"),
    "poco": ("0000009000000090", "0090000000900000", "0000009000000093", "0030009000000090", "0000900000009000", "0090000300900000"),
    "swing": ("9003900390039003", "0093009000930090", "6093600360936003", "0093900300939003", "3093009330930093"),
}
ABIERTOS = {
    "firme": ("0080008000800080", "0080008000800086", "0060008000600080"),
    "fin": ("0000000000000080", "0000000000800000", "0000008000000000", "0000000000000806"),
    "dos": ("0080000000800000", "0000008000000080", "0080000000000080"),
    "cruza": ("0080080000800800", "0008000000080000", "0080008008000080", "0800008000080000", "0000080000000800"),
    "ciclo": ("000000008000", "0000080000", "00000080000000"),
}
SHAKERS = {
    "corre": ("5284528452845284", "6374637463746374", "7343734373437343", "5375537553755375"),
    "alza": ("2468246824682468", "3579357935793579"),
    "contra": ("0080008000800080", "2080208020802080", "0484048404840484"),
    "huecos": ("0707070707070707", "0370037003700370", "6006600660066006", "0670067006700670"),
    "tres": ("833", "803", "8335833583358334", "800500"),
    "roto": ("7050070570500705", "0705007050700507", "7007050070070507"),
    "impar": ("80503", "7030500", "805"),
    "poco": ("0000700000007000", "0050005000500050", "0007000000070000"),
}
RIDES = {
    "negras": ("8000800080008000", "8040804080408040"),
    "contra": ("0070007000700070", "0070007000700075"),
    "tres": ("8008008008008080", "800", "800400"),
    "campana": ("8060806080608060", "8066806680668066", "8060086008608060"),
    "roto": ("8006008080060080", "0080080080080080", "8003008000800300"),
    "poco": ("8000000080000000", "0000000080000000"),
}

# estilo -> (síncopa 0-1, hats, abiertos, shakers, rides)
ESTILOS = {
    "psy": (0.2, "contra ocho galope huecos poco", "firme fin dos cruza", "corre contra poco huecos", "contra poco campana"),
    "rolling": (0.4, "corre huecos galope swing", "firme dos fin cruza", "corre alza huecos contra", "campana contra tres"),
    "goa": (0.35, "corre galope huecos tres clave", "firme dos cruza fin", "corre alza huecos tres", "negras campana tres"),
    "intro_bombo": (0.1, "contra poco ocho", "fin dos", "contra poco alza", "poco"),
    "sin_bombo": (0.6, "clave tres huecos swing", "cruza dos ciclo", "roto tres alza", "tres campana"),
    "climax": (0.35, "corre ocho galope tres huecos", "firme cruza dos", "corre alza tres huecos", "campana negras tres contra"),
    "minimal": (0.15, "poco contra", "fin dos ciclo", "poco contra huecos", "poco"),
    "breaks": (0.65, "roto swing clave huecos", "cruza fin", "roto huecos", "roto tres"),
    "medio_tiempo": (0.45, "poco swing clave tres", "fin cruza ciclo", "huecos contra tres", "poco roto"),
    "break": (0.7, "roto swing clave", "cruza fin dos", "roto huecos tres", "roto campana"),
}
# voz -> (tabla, golpes por compás con densidad 0 y 1)
VOCES = {"hat": (HATS, 2, 12), "capa": (ABIERTOS, 1, 3.5), "shaker": (SHAKERS, 3, 13), "ride": (RIDES, 1.5, 7)}


def lista(estilo, voz):
    familias = ESTILOS[estilo][1 + tuple(VOCES).index(voz)].split()
    return [t for f in familias for t in VOCES[voz][0][f]]


def _golpes(t):
    return sum(c != "0" for c in t) / len(t) * 16


def _sincopa(t):
    t = t * 2 if len(t) % 2 else t
    g = [i for i, c in enumerate(t) if c != "0"]
    return sum(i % 2 for i in g) / len(g) if g else 0


def mutar(texto, r, firme):
    """Un gesto chico: saca un golpe suave, suma un ghost, corre uno o cambia el acento. `firme` (estilos rectos):
    los golpes fuertes no se mueven."""
    x = [int(c) for c in texto]
    todos = [i for i, v in enumerate(x) if v]
    hay = [i for i in todos if x[i] < 7] if firme else todos
    libres = [i for i, v in enumerate(x) if not v]
    que = r.choice(("saca", "suma", "corre", "corre", "acento"))
    if que == "saca" and hay and len(todos) > 2:
        x[min(hay, key=lambda i: x[i])] = 0
    elif que == "suma" and libres:
        x[r.choice(libres)] = r.randint(3, 5)
    elif que == "corre" and hay:
        a = r.choice(hay)
        b = (a + r.choice((1, -1))) % len(x)
        if not x[b]:
            x[b], x[a] = x[a], 0
    elif len(hay) > 1:
        a, b = r.choice(hay), r.choice(hay)
        x[a], x[b] = x[b], x[a]
    return "".join(map(str, x))


def linea(opciones, voz, r, densidad, sincopa, compases):
    """[(paso, fuerza 1-9)]: una línea cercana a la densidad y la síncopa pedidas, su respuesta en el compás par y un
    cierre distinto en el 4º. Un ciclo que no mide 16 pasos no se corta: se desfasa solo."""
    _tabla, a, b = VOCES[voz]
    meta = a + (b - a) * densidad
    base = min(((abs(_golpes(t) - meta) * 0.6 + abs(_sincopa(t) - sincopa * 0.8) * 2 + r.random() * 5, t) for t in opciones))[1]
    firme = sincopa < 0.35
    uno = mutar(base, r, firme) if r.random() < 0.6 else base
    dos = mutar(uno, r, firme) if r.random() < 0.7 else uno
    cierre = mutar(mutar(dos, r, firme), r, firme)
    cierra = r.random() < 0.6
    res = []
    for p in range(compases * 16):
        c = p // 16
        t = uno if len(uno) != 16 else cierre if c % 4 == 3 and cierra else dos if c % 2 else uno
        v = int(t[p % len(t)])
        if v:
            res.append((p, v))
    return res


def segunda(voz, pasos, r, densidad, sincopa, compases):
    """La misma voz en la otra máquina (hat o abierto de la MC-101): una línea propia en los huecos de la principal."""
    pasos, total = set(pasos), compases * 16
    if not pasos:
        return []
    lleno = len(pasos) > total * 0.7        # la principal va corrida: la segunda solo acentúa
    familias = ("fin", "dos", "cruza", "ciclo") if voz == "capa" else ("clave", "tres", "poco") if lleno else ("huecos", "impar", "roto", "clave", "galope")
    opciones = [t for f in familias for t in VOCES[voz][0][f]]
    res = linea(opciones, voz, r, 0.3 if voz == "capa" else max(0.35, densidad), max(0.6, sincopa), compases)
    if not lleno:
        res = [(p, v) for p, v in res if p not in pasos]
    if len(res) < compases:
        hay = {p for p, _v in res}
        orden = [3, 7, 11, 15, 1, 5, 9, 13, 6, 14, 2, 10]
        r.shuffle(orden)
        for c in range(compases):
            res += [(c * 16 + p, 5) for p in orden if c * 16 + p not in pasos | hay][:1 if voz == "capa" else 3]
    return sorted(res)
