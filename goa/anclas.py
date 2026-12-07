"""«La seed también decide»: por motor, módulos de ajustes que salen de la seed.

Cada motor con seed (secuencias, bajo, pads, diálogo, FX, texturas) tiene una clave `ancla`
con los módulos marcados («estilo,notas»). Al normalizar, lo marcado se saca de la seed
(cada módulo con su propio azar: `ancla:{módulo}:{seed}`), así cada «Otra» cambia todo eso
junto. Mover a mano un ajuste anclado (app o nanoKONTROL2) suelta su módulo: nada queda
bloqueado (ver `soltar` y `soltar_movidos`).

Regla del beat: todo cae en la rejilla de semicorcheas y en sincronía con el compás. Sí:
posición (a tiempo, contratiempo, todas, corrida una semicorchea), corrimiento por
semicorcheas, largos de 8, 16 o 32 pasos, eco en 3/16 o 1/8. Nunca: swing, tresillos
(estilo, figura, bajo o división), polimetría, canon, largos que se desfasan (13, 7…),
ruteo, canales, CC ni sonido del sinte. Rangos moderados: que nunca arme algo roto.

Una clave con punto («llamada.golpes») es de otra sección (las voces del diálogo).
"""

import random

from . import bajo as _bajo, dialogo as _dialogo, fx as _fx, generador as g, pads as _pads


# --- Formas de elegir un valor ---

def F(a, b, cero=0.0, uno=None):
    """Un número entre a y b (de a 0,05); 0 con probabilidad `cero`; `uno`: probabilidad de 1,0."""
    def f(r, _o):
        if uno and r.random() < uno:
            return 1.0
        if cero and r.random() < cero:
            return 0.0
        return round(r.uniform(a, b) * 20) / 20
    return f


def I(a, b):
    return lambda r, _o: r.randint(a, b)


def C(*opciones):
    """Una de las opciones (repetir una la hace más probable)."""
    return lambda r, _o: r.choice(opciones)


def B(p):
    return lambda r, _o: r.random() < p


# --- Secuencias ---

ESTILOS_PLANOS = ("rolling", "galope", "arpegio3", "acido", "psy_chill", "euclidiano", "largas", "ambient", "marbles")
FIGURAS_PSY_SEED = tuple(f for f in g.FIGURAS_PSY if f != "tresillo")


def _hay_biblioteca():
    try:
        from . import biblioteca
        return bool(biblioteca.cargar().get("clips"))
    except Exception:  # noqa: BLE001
        return False


def _posicion_necesaria():
    from .generos import POSICION_NECESARIA   # aquí: generos importa generador
    return POSICION_NECESARIA


def _sec_estilo(r, s):
    """Recorre todos los estilos y tipos: estilo, su figura (o el tipo de clip de la biblioteca)."""
    opciones = ESTILOS_PLANOS + ("clasico", "psytrance") + (("biblioteca",) if _hay_biblioteca() else ())
    estilo = r.choice(opciones)
    res = {"estilo": estilo}
    if estilo == "clasico":
        res["figura"] = r.choice(g.FIGURAS)
    elif estilo == "psytrance":
        res["figura"] = r.choice(FIGURAS_PSY_SEED)
    elif estilo == "biblioteca":
        from . import biblioteca
        res.update(bib_tipo=r.choice(("",) + tuple(biblioteca.TIPOS)), bib_clip="", bib_tal_cual=False)
    if estilo in _posicion_necesaria():
        res["posicion"] = _posicion_necesaria()[estilo]   # sin esto, sus notas en el tiempo no sonarían
    return res


def _sec_del_estilo(r, s):
    """Los ajustes propios del estilo que tiene (sin cambiar de estilo)."""
    e, res = s["estilo"], {}
    if e in g.FRASEADOS:
        if e == "clasico":
            res["figura"] = r.choice(g.FIGURAS)
            res.update(ciclo=r.choice((0, 0, 3, 5, 6, 7)), registro=r.choice((1, 2, 2, 3)))
        else:
            res["figura"] = r.choice(FIGURAS_PSY_SEED)
            res["huecos"] = F(0.2, 0.8)(r, s)
        res.update(frase=r.choice((2, 4)), remate=F(0.2, 0.8)(r, s), variar=F(0.2, 0.6, 0.4)(r, s))
        if res["figura"] == "piano":
            res.update(piano_forma=r.choice(("seed",) + g.FORMAS_PIANO), piano_ritmo=r.choice(("seed",) + g.RITMOS_PIANO),
                       piano_notas=r.randint(3, 5), piano_golpes=r.choice((1, 1, 2)), piano_separacion=r.choice((1, 1, 2)),
                       piano_desplazar=r.randint(-4, 4), piano_ajuste=r.choice(("tiempo", "corchea")),
                       piano_suena=r.choice(tuple(g.SUENA_PIANO)), piano_inicio=r.randint(0, 3),
                       piano_melancolia=F(0.2, 0.9)(r, s), piano_psy=F(0.2, 0.9)(r, s), piano_rango=r.choice(g.RANGOS_PIANO))
    elif e == "acido":
        res["acido_estricto"] = r.random() < 0.4
    elif e == "marbles":
        res.update(marbles_dispersion=F(0.2, 0.8)(r, s), marbles_sesgo=F(0.3, 0.7)(r, s),
                   marbles_pasos=F(0.4, 0.8)(r, s), marbles_notas=F(0.5, 0.9)(r, s))
    elif e == "biblioteca":
        from . import biblioteca
        res.update(bib_voz=r.choice(tuple(biblioteca.VOCES)), bib_desde=r.choice((0, 0, 1, 2)), bib_compases=r.choice((0, 0, 1, 2, 4)))
    return res


def _sec_groove(r, s):
    """Dónde cae respecto del bombo: a tiempo, contratiempo, todas o corrida; corrimiento por
    semicorcheas; largo de 8, 16 o 32; a veces eco en 3/16 o 1/8 (todo en la rejilla)."""
    res = {}
    necesaria = _posicion_necesaria().get(s["estilo"])
    res["posicion"] = necesaria or r.choice(("onbeat", "offbeat", "offbeat", "todos", "todos", "desplazado"))
    res["corrimiento"] = r.choice((0, 0, 0, 0, 1, 2, 3))
    if s["estilo"] in ESTILOS_PLANOS:
        res["largo"] = r.choice((16, 16, 16, 32, 8))
    eco = r.choice(("no", "no", "no", "no", "3/16", "1/8"))
    res["eco"] = eco
    if eco != "no":
        res.update(eco_huecos=True, eco_repeticiones=r.choice((1, 2)), eco_caida=F(0.3, 0.6)(r, s))
    return res


SECUENCIA = {
    "estilo": ("Estilo", "recorre estilos y tipos (Goa clásico, psytrance y sus figuras, rolling, ácido…)", _sec_estilo,
               ("estilo", "figura", "posicion", "bib_tipo", "bib_clip", "bib_tal_cual")),
    "figura": ("Del estilo", "figura, frase, respuesta y lo propio de cada estilo (piano, marbles, ácido…)", _sec_del_estilo,
               ("figura", "ciclo", "registro", "huecos", "frase", "remate", "variar", "acido_estricto", "bib_voz", "bib_desde", "bib_compases",
                "marbles_dispersion", "marbles_sesgo", "marbles_pasos", "marbles_notas") + tuple(k for k in (
                    "piano_forma", "piano_ritmo", "piano_notas", "piano_golpes", "piano_separacion", "piano_desplazar",
                    "piano_ajuste", "piano_suena", "piano_inicio", "piano_melancolia", "piano_psy", "piano_rango"))),
    "groove": ("Groove", "a tiempo o contratiempo, corrimiento, largo, eco", _sec_groove,
               ("posicion", "corrimiento", "largo", "eco", "eco_huecos", "eco_repeticiones", "eco_caida")),
    # Velocidad: cada paso dura 1, 2, 4 u 8 semicorcheas (normal, ½, ¼, ⅛). Al azar, más a menudo
    # normal y ½ (las que más se usan en psy); siempre en la rejilla.
    "velocidad": ("Velocidad", "normal, ½, ¼ u ⅛ al azar", {"pulso": C(1, 1, 1, 2, 2, 4, 8)}),
    "ritmo": ("Ritmo", "densidad, remate en fusas", {"densidad": F(0.7, 0.95, uno=0.4),
              "fusas": F(0.1, 0.5, 0.6), "fusas_frase": C(2, 4, 4, 8)}),
    "notas": ("Notas", "pedal, carácter, inercia, saltos, ♭2, octava", {
        "pedal": F(0.2, 0.8), "caracter": C(*g.CARACTERES), "inercia": F(0.2, 0.6, 0.5), "saltos": F(0.1, 0.35, 0.5),
        "semitono": F(0.1, 0.35, 0.6), "octava": C(0, 0, 0, -1, 1), "relacion": C("unisono", "unisono", "unisono", "quinta", "octava", "tercera")}),
    "articulacion": ("Articulación", "largo de nota, acentos (al azar o en ciclo), slides, deslices", {
        "gate": F(0.3, 0.85), "gate_random": F(0.05, 0.3, 0.5), "acentos": F(0.1, 0.6, 0.3), "slide": F(0.05, 0.3, 0.5),
        "largas": F(0.05, 0.3, 0.6), "deslices": F(0.1, 0.3, 0.6), "vel_random": F(0.05, 0.3, 0.4),
        # Acentos en ciclo (solo acentos, siempre en la rejilla): de 3 sobre el 4/4 la mayoría de las veces.
        "acentos_ciclo": C(0, 0, 0, 3, 3, 3, 5, 6), "acentos_desfase": I(0, 2), "acentos_octava": F(0.2, 0.6, 0.6)}),
    "movimiento": ("Movimiento", "mutación y variación", {
        "mutacion": F(0.05, 0.35, 0.3), "mutacion_ritmo": F(0.05, 0.25, 0.5), "mutar_cada": C(4, 8, 8, 16),
        "operadores": F(0.2, 0.5, 0.5), "respuesta_par": F(0.2, 0.5, 0.6)}),
}

# --- Bajo, pads, diálogo, FX y texturas ---

BAJO = {
    "estilo": ("Estilo", "rolling, full-on, galope, zenon…", {"estilo": C(*(e for e in _bajo.ESTILOS if e != "tresillo"))}),
    "ritmo": ("Ritmo", "densidad, fantasmas, redobles", {"densidad": F(0.75, 0.95, uno=0.4), "fantasmas": F(0.05, 0.3, 0.5), "fusas": F(0.1, 0.4, 0.6)}),
    "notas": ("Notas", "movimiento, notas que suben, ciclo, frase", {
        "movimiento": F(0.1, 0.6), "sube": F(0.1, 0.4, 0.5), "ciclo": C(0, 0, 0, 5, 7), "frase": C(2, 4, 4, 8),
        "octava": C(0, 0, 0, -1), "zenon": F(0.1, 0.5, 0.6), "arco": F(0.1, 0.5, 0.6)}),
    "articulacion": ("Articulación", "largo de nota, slides, acentos", {
        "gate": F(0.35, 0.85), "slide": F(0.05, 0.3, 0.5), "acentos": F(0.1, 0.5), "vel_random": F(0.05, 0.25), "sigue_lead": F(0.2, 0.7, 0.5)}),
    "remates": ("Remates", "cómo cierra cada frase", {
        "remates": B(0.8), "remate_var": F(0.1, 0.6), "remate_rango": C("quinta", "octava"), "remate_largas": F(0.1, 0.4, 0.5),
        "remate_largo": F(0.4, 1.0), "remate_marca": F(0.3, 1.0), "remates_pack": F(0.1, 0.6, 0.5)}),
    "movimiento": ("Movimiento", "evolución y cada cuánto", {"evolucion": F(0.1, 0.5, 0.4), "mutar_cada": C(4, 8, 8, 16)}),
}

PADS = {
    "progresion": ("Progresión", "qué acordes y cada cuánto cambian", {
        "progresion": C(*(p for p in _pads.PROGRESIONES if p != "aleatoria")), "cambia_cada": C(4, 8, 8, 16, 16),
        "azar": B(0.3), "azar_modo": C(*_pads.MODOS_AZAR), "atraccion": F(0.2, 0.8)}),
    "acorde": ("Acorde", "tipo de acorde, voces, apertura", {
        "acorde": C(*_pads.ACORDES), "voces": I(3, 5), "apertura": C(*_pads.APERTURAS), "suspensiones": F(0.1, 0.6), "octava": C(0, 0, 0, -1, 1)}),
    "ritmo": ("Ritmo", "sostenidos o en pulso, stabs, rasgueo", {
        "textura": C(*_pads.TEXTURAS), "pulso": C(0, 0, 0, 2, 3, 4), "ritmo": C("euclides", "stabs"), "golpe": F(0.2, 0.8),
        "rasgueo": C(0, 0, 1, 2, 3), "ataque": C(*_pads.ATAQUES)}),
    "movimiento": ("Movimiento", "cuánto varían", {"variacion": F(0.05, 0.4)}),
}

DIALOGO = {
    "forma": ("Forma", "entrelazado o turnos, rejilla, cómo responde", {
        "forma": C(*_dialogo.FORMAS), "rejilla": C(*_dialogo.REJILLAS), "responde": C(*_dialogo.RESPONDE),
        "espacio": I(0, 2), "compases_turno": C(1, 2, 2, 4)}),
    "voces": ("Voces", "golpes, oscuridad y largo de cada voz", {
        "llamada.golpes": I(2, 5), "respuesta.golpes": I(1, 4), "llamada.oscuridad": F(0.4, 0.9), "respuesta.oscuridad": F(0.4, 0.9),
        "llamada.gate": F(0.3, 0.8), "respuesta.gate": F(0.3, 0.8)}),
    "movimiento": ("Movimiento", "evolución, cada cuánto, densidad", {
        "evolucion": F(0.2, 0.7), "mutar_cada": C(2, 4, 4, 8), "densidad": F(0.7, 0.95, uno=0.4)}),
}


def _fx_gestos(r, _o):
    gestos = list(_fx.GESTOS)
    prendidos = set(r.sample(gestos, r.randint(2, max(2, len(gestos) - 2))))
    return {k: k in prendidos for k in gestos}


FX = {
    "gestos": ("Gestos", "qué gestos, cuántos, dónde caen", _fx_gestos, tuple(_fx.GESTOS)),
    "lugar": ("Dónde y cuánto", "cantidad, lugar, repetición", {
        "locura": F(0.2, 0.7), "donde": C(*_fx.DONDE), "repetir": C(4, 8, 8, 16), "caos": F(0.1, 0.5)}),
    "fondo": ("Fondo", "notas largas de fondo", {
        "fondo": B(0.5), "fondo_notas": C(*_fx.FONDO_NOTAS), "fondo_largo": C(1, 2, 2, 4), "fondo_octava": C(0, 0, -1, 1)}),
    "filtro": ("Filtro en ritmo", "modo, división, golpes", {
        "filtro_modo": C(*_fx.FILTRO_MODOS), "filtro_division": C(*(d for d in _fx.DIVISIONES if not d.endswith("t"))),
        "filtro_golpes": I(3, 9), "filtro_rotar": I(0, 15), "filtro_caida": I(4, 18), "movimiento": F(0.5, 1.0)}),
}

TEXTURAS = {
    "notas": ("Notas", "cantidad, largas o cortas, registro", {
        "densidad": F(0.3, 0.7), "largas": F(0.3, 0.9), "largo": C(1, 2, 2, 4), "registro": I(1, 3), "octava": C(0, 0, 1, -1)}),
    "respira": ("Respira", "cuánto se abre cada nota larga", {"profundidad": F(0.3, 0.9)}),
}

NOMBRES = {"secuencia": "Secuencia", "bajo": "Bajo", "pads": "Pads", "dialogo": "Diálogo", "fx": "FX", "texturas": "Texturas"}
MOTORES = {"secuencia": SECUENCIA, "bajo": BAJO, "pads": PADS, "dialogo": DIALOGO, "fx": FX, "texturas": TEXTURAS}
SIN_ANCLA = ("roll",)   # escrito a mano: la seed no lo toca (el piano roll guarda sus notas)


def _partes(definicion):
    """(texto, detalle, función o dict, claves) de un módulo."""
    texto, detalle, como, *resto = definicion
    claves = resto[0] if resto else tuple(como)
    return texto, detalle, como, claves


def claves(motor, modulo):
    return _partes(MOTORES[motor][modulo])[3]


def modulos(motor, texto):
    """Los módulos válidos del motor, siempre en su orden (el estilo primero: los demás dependen de él)."""
    pedidos = set(str(texto or "").replace(" ", "").split(","))
    return [m for m in MOTORES[motor] if m in pedidos]


def _poner(obj, extra, clave, valor):
    if "." in clave:
        seccion, k = clave.split(".", 1)
        if extra is not None and seccion in extra:
            extra[seccion][k] = valor
    else:
        obj[clave] = valor


def anclar(motor, obj, extra=None):
    """`obj` (una secuencia o la sección del motor) con lo anclado sacado de la seed (in situ).
    `extra`: la configuración entera, para las claves de otra sección («llamada.golpes»)."""
    if motor == "secuencia" and obj.get("estilo") in SIN_ANCLA:
        return obj
    elegidos = modulos(motor, obj.get("ancla"))
    obj["ancla"] = ",".join(elegidos)
    for m in elegidos:
        _, _, como, _ = _partes(MOTORES[motor][m])
        r = random.Random(f"ancla:{m}:{obj.get('seed', '')}")
        valores = como(r, obj) if callable(como) else {k: f(r, obj) for k, f in como.items()}
        for k, v in valores.items():
            _poner(obj, extra, k, v)
    return obj


def anclar_config(cfg):
    """Todos los motores de una configuración ya normalizada (in situ)."""
    for s in cfg.get("secuencia", []):
        anclar("secuencia", s)
    for motor in ("bajo", "pads", "dialogo", "fx", "texturas"):
        if isinstance(cfg.get(motor), dict) and "ancla" in cfg[motor]:
            anclar(motor, cfg[motor], cfg)
    return cfg


def soltar(motor, obj, clave):
    """Mueves a mano un ajuste anclado: sueltas su módulo (todos los que lo tengan). Lo demás
    del módulo queda como lo dejó la seed. Devuelve los módulos soltados."""
    elegidos = modulos(motor, obj.get("ancla"))
    sueltos = [m for m in elegidos if clave in claves(motor, m)]
    if sueltos:
        obj["ancla"] = ",".join(m for m in elegidos if m not in sueltos)
    return sueltos


def _motores_de(cfg):
    """(motor, obj, prefijo de sección) de cada cosa anclable de una configuración."""
    for i, s in enumerate(cfg.get("secuencia") or []):
        if isinstance(s, dict):
            yield "secuencia", ("secuencia", i), s
    for motor in ("bajo", "pads", "dialogo", "fx", "texturas"):
        if isinstance(cfg.get(motor), dict):
            yield motor, (motor, None), cfg[motor]


def _valor(cfg, obj, clave):
    if "." in clave:
        seccion, k = clave.split(".", 1)
        return (cfg.get(seccion) or {}).get(k)
    return obj.get(clave)


def soltar_movidos(enviada, actual):
    """La app mandó la configuración entera: si en un motor con la misma seed y las mismas
    casillas cambió un valor anclado, lo moviste tú (en cualquier control): se suelta su
    módulo en `enviada` (in situ). Devuelve [(motor, módulo)] soltados."""
    sueltos = []
    previos = {lugar: obj for _, lugar, obj in _motores_de(actual)}
    for motor, lugar, obj in _motores_de(enviada):
        antes = previos.get(lugar)
        if not antes or obj.get("seed") != antes.get("seed") or modulos(motor, obj.get("ancla")) != modulos(motor, antes.get("ancla")):
            continue
        if motor == "secuencia" and obj.get("estilo") in SIN_ANCLA:
            continue
        for m in modulos(motor, obj.get("ancla")):
            if any(_valor(enviada, obj, k) != _valor(actual, antes, k) for k in claves(motor, m)
                   if _valor(actual, antes, k) is not None):
                obj["ancla"] = ",".join(x for x in modulos(motor, obj["ancla"]) if x != m)
                sueltos.append((motor, m))
    return sueltos


def distinto(enviada, nueva):
    """¿La seed puso algo distinto de lo que mandó la app? (entonces la app se recarga)."""
    mandados = {lugar: obj for _, lugar, obj in _motores_de(enviada)}
    for motor, lugar, n in _motores_de(nueva):
        e = mandados.get(lugar)
        if e is None:
            continue
        for m in modulos(motor, n.get("ancla")):
            if any(_valor(enviada, e, k) != _valor(nueva, n, k) for k in claves(motor, m) if _valor(nueva, n, k) is not None):
                return True
    return False


def para_app():
    """Lo que necesita la app: por motor, [módulo, texto, detalle, claves]."""
    return {motor: [[m, *_partes(d)[:2], list(_partes(d)[3])] for m, d in mods.items()] for motor, mods in MOTORES.items()}


# --- Todo nuevo: una seed rehace la secuencia completa (Ideas) ---
# Sortea el tipo (todos los estilos y figuras, o el step sequencer / piano roll escrito por la
# seed) y recorre todos sus módulos. Nada que saque del beat: sin swing ni tresillos (lo de los
# módulos ya queda en la rejilla: a tiempo, contratiempo o corrido por semicorcheas).
TODOS_LOS_MODULOS = tuple(SECUENCIA)
FUERA_DEL_BEAT = {"swing": 0.0, "tresillo": 0.0, "tresillo_subida": False}
PROB_ESCRITA = 1 / 12   # cuántas veces sale un step sequencer escrito por la seed


def todo_nuevo(sec, seed, fijos=None):
    """La secuencia `sec` rehecha entera por `seed`: devuelve los cambios (dict). `fijos`: lo que
    elegiste a mano y se respeta (p. ej. {"pulso": 2})."""
    from . import roll_seed
    r = random.Random(f"todo:{seed}")
    base = dict(sec, seed=seed, **FUERA_DEL_BEAT)
    if (sec.get("roll_molde") or "").strip():
        # Con molde (un clip tuyo): el azar respeta su ritmo y solo cambia las notas.
        cambios = dict(seed=seed, estilo="roll", posicion="todos", roll_seed=True, roll_gen="")
        cambios.update(fijos or {})
        return cambios
    if r.random() < PROB_ESCRITA:
        cambios = dict(FUERA_DEL_BEAT, seed=seed, estilo="roll", posicion="todos", roll_seed=True, roll_gen="",
                       roll_decide=roll_seed.DECIDE_FABRICA + ",velocidad", ancla="")
        if "pulso" not in (fijos or {}):
            cambios["pulso"] = 1    # en el step sequencer la velocidad la decide su propia seed
    else:
        base.update(estilo="rolling", ancla=",".join(TODOS_LOS_MODULOS), roll_seed=False)
        anclar("secuencia", base)
        claves = {"estilo", "seed", "ancla", "roll_seed"} | set(FUERA_DEL_BEAT)
        for m in TODOS_LOS_MODULOS:
            claves |= set(_partes(SECUENCIA[m])[3])
        cambios = {k: base[k] for k in claves if k in base}
    cambios.update(fijos or {})
    if fijos and "pulso" in fijos and "velocidad" in str(cambios.get("ancla", "")):
        cambios["ancla"] = ",".join(m for m in cambios["ancla"].split(",") if m != "velocidad")
    return cambios
