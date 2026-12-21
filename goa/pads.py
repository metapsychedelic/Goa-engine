"""Motor de pads y drones.

Progresiones lentas de estilo Goa, psytrance, chill y ambient. Los acordes se
arman apilando grados de la escala de la tonalidad, y cada cambio elige la
inversión que mueve menos las voces, para que suene ligado y orgánico.
Opcionalmente sostiene un drone grave en la raíz.

Con `pulso` > 0 los acordes no se sostienen: suenan en un ritmo euclidiano
suave (golpes repartidos en las corcheas del compás, el primero en el uno),
que se puede correr con el control Pegado ↔ Desplazado.

Los pads son la guía armónica del motor (ver armonia.py): `momento()` dice qué
acorde suena, cuál viene y cuándo. Con `suenan` en falso callan pero siguen
guiando. Con suspensiones, al cambiar de acorde una voz que se mueve por paso
se queda colgada y resuelve un tiempo después.
"""

import random

from .armonia import Momento
from .azar import azar as azar_fijo
from .dejavu import de_config as dejavu_de
from .escalas import ESCALAS, nombre_midi
from .secuencia import PREFIJOS_LFO, Lfo

TICKS_POR_PASO = 6
PASOS_POR_COMPAS = 16

# Grados de la escala (0 = i) por acorde de cada progresión.
PROGRESIONES = {
    "pedal_sa": [0],  # centro modal fijo para ragas y drones
    "i_bII": [0, 1],                 # frigio: la tensión oscura del psytrance
    # Casi pedal (0.162, colección analizada): el bajo pasa la mitad del tiempo en la raíz y
    # cada tanto va a la 4.ª o a la 7.ª (♭VII en frigio y menor, la sensible en las armónicas).
    "pedal_iv": [0, 0, 0, 3],
    "pedal_VII": [0, 0, 0, 6],
    "i_bVI_bVII": [0, 5, 6],         # épica, para clímax
    "i_v": [0, 4],                   # con menor armónica suena i–V, sabor oriental
    "drone_modal": [0, 1, 0, 6],     # la raíz queda fija y los acordes se mueven encima
    "i_iv_bII_i": [0, 3, 1, 0],      # ciclo largo para breaks
    "andaluza": [0, 6, 5, 4],        # i–♭VII–♭VI–V, bajada muy Goa
    "i_IV": [0, 3],                  # con dórica, el IV mayor: abierto, psy chill
    "i_IV_i_bVII": [0, 3, 0, 6],     # psy chill con un respiro en ♭VII
    "i_bVI_bVII_v": [0, 5, 6, 4],    # chillgressive: oscura y en movimiento
    "i_bVI_iv_v": [0, 5, 3, 4],      # chillout: suave, para acordes de séptima y novena
    "pedal_I_II": [0, 1],            # con lidia, I y II sobre la misma raíz: galáctico
    "i_bVII_bVI_bVII": [0, 6, 5, 6],  # va y vuelve sin cerrar: hipnótica
    "i_bII_bVII_i": [0, 1, 6, 0],    # el ♭II sube y el ♭VII baja a la i
    "i_bII_bIII_bII": [0, 1, 2, 1],  # la subida clásica del Goa: ♭II, ♭III y vuelve al ♭II
    "i_bIII_bII_i": [0, 2, 1, 0],    # baja del ♭III al ♭II y cierra en la i
    "i_bVI_bII": [0, 5, 1],          # oscura y amplia: del ♭VI cae al ♭II
    "i_iv_bVI_bIII": [0, 3, 5, 2],   # de los packs de psytrance (Chakra 17, 19, 20): el clásico del drop
    "i_v_bVI_iv": [0, 4, 5, 3],      # Chakra 3: con menor armónica, i–V–♭VI–iv
    # De la carpeta de MIDIs (0.92): acordes de los breakdowns del pack Impact y bajos de Chakra.
    "i_v_bVI_bVII": [0, 4, 5, 6],    # Impact (Am, Em): la más usada en los breakdowns
    "iv_bIII_iv_i": [3, 2, 3, 0],    # Impact kit 5: parte lejos de casa y llega a la i al final
    "iv_bVII_i_bVII": [3, 6, 0, 6],  # Impact (D#m): del iv al ♭VII, la i queda en el medio
    "i_bIII_bVII_iv": [0, 2, 6, 3],  # Impact kit 1: en quintas y sus4 suena muy psy
    "i_bIII_iv_bVII": [0, 2, 3, 6],  # Chakra Bass 3: el bajo sube y cae al ♭VII
    "i_ii_bIII_iv": [0, 1, 2, 3],    # Impact (D#m): sube por grados (en frigio, i–♭II–♭III–iv)
    "aleatoria": [0],                # se arma al azar con la seed y la escala (ver progresion_aleatoria)
}

# --- Grafo de acordes (idea de Subsequence, reescrita) ---
#
# Las transiciones entre grados que usan las progresiones de arriba (varias sacadas de los
# packs de MIDIs del usuario), en ciclo: de cada acorde, a cuál suele ir. «Al azar» en modo
# «caminar» arma la variación caminando por este grafo; la atracción empuja hacia acordes que
# vuelven bien a la i a medida que se acerca el final de la vuelta.
def _grafo_acordes():
    grafo = {}
    for nombre, prog in PROGRESIONES.items():
        if nombre == "aleatoria" or len(prog) < 2:
            continue
        for a, b in zip(prog, prog[1:] + prog[:1]):
            if a != b:
                grafo.setdefault(a, {}).setdefault(b, 0)
                grafo[a][b] += 1
    return grafo


GRAFO_ACORDES = _grafo_acordes()
MODOS_AZAR = ("cambiar", "caminar", "una_nota")


# --- Progresión al azar ---
#
# Solo usa acordes con quinta justa y tercera mayor o menor: en cada escala quedan
# fuera los disminuidos y aumentados (v° del frigio, ii° de la menor, III+ de la
# armónica), que al azar suenan a error. Entre los que quedan, cada escala prefiere
# los grados que le dan su color, y cada cambio favorece los acordes que comparten
# notas con el anterior (suena ligado) y un último acorde que vuelva bien a la i.

# Peso de cada grado (0 = i) por escala: los que le dan su color pesan más.
COLOR = {
    "frigio": {1: 3.5, 6: 2.0, 5: 1.8, 3: 1.6, 2: 1.2},             # ♭II, ♭vii, ♭VI, iv, ♭III
    "frigio_dominante": {1: 4.5, 6: 2.0, 3: 1.5},                   # ♭II, ♭vii, iv
    "menor": {5: 3.0, 6: 3.0, 3: 2.0, 4: 1.5, 2: 1.0},              # ♭VI, ♭VII, iv, v, ♭III
    "menor_armonica": {4: 3.0, 5: 2.5, 3: 2.0},                     # V, ♭VI, iv
    "hungara_menor": {4: 3.0, 5: 2.5, 6: 0.4},                      # V, ♭VI (vii, poco)
    "dorico": {3: 3.0, 6: 2.5, 1: 1.5, 2: 1.0, 4: 1.0},             # IV, ♭VII, ii, ♭III, v
    "lidio": {1: 3.0, 4: 2.0, 6: 1.5, 5: 1.5, 2: 1.0},              # II, V, vii, vi, iii
    "doble_armonica": {1: 4.5, 3: 1.5, 2: 1.0},                     # ♭II, iv, iii
}
# Cuánto sale cada forma (i–X, i–X–Y, i–X–Y–Z, i–X–i–Y) por escala. Las "quietas"
# (frigio dominante, doble armónica) tienen pocos acordes limpios: piden poca vuelta.
# El frigio tiene cinco y no es quieta: i – ♭II sigue siendo lo más común, pero
# también salen ciclos de 3 y 4 acordes (antes casi la mitad eran de dos).
QUIETAS = ("frigio_dominante", "doble_armonica")
FORMAS = {"frigio": (2, 2, 3, 3)}
_NUMERALES = ("I", "♭II", "II", "♭III", "III", "IV", "♯IV", "V", "♭VI", "VI", "♭VII", "VII")


def _triada(intervalos, grado):
    """Clases de altura (desde la tónica) de la tríada sobre `grado` de la escala."""
    n = len(intervalos)
    return [intervalos[(grado + k) % n] for k in (0, 2, 4)]


def calidad(intervalos, grado):
    raiz, tercera, quinta = _triada(intervalos, grado)
    t, q = (tercera - raiz) % 12, (quinta - raiz) % 12
    return {(4, 7): "M", (3, 7): "m", (3, 6): "dim", (4, 8): "aug"}.get((t, q), "otro")


def consonante(intervalos, grado):
    return calidad(intervalos, grado % len(intervalos)) in ("M", "m")


def numeral(intervalos, grado):
    """'♭II', 'iv', 'V'... del acorde sobre `grado` (minúscula si es menor)."""
    g = grado % len(intervalos)
    texto = _NUMERALES[intervalos[g] % 12]
    return texto.replace("I", "i").replace("V", "v") if calidad(intervalos, g) == "m" else texto


def raiz_tension(intervalos):
    """Intervalo (desde la tónica) del acorde de tensión que mejor resuelve en la i:
    ♭II mayor (frigio), V mayor (menor armónica, húngara), ♭VII mayor (menor,
    dórica), v menor o iv. Para el final de una subida."""
    n = len(intervalos)
    for intervalo, calidades in ((1, ("M",)), (7, ("M",)), (10, ("M",)), (7, ("m",)), (5, ("M", "m"))):
        for g in range(1, n):
            if intervalos[g] % 12 == intervalo and calidad(intervalos, g) in calidades:
                return intervalo
    return 7


def nombre_escala(intervalos):
    return next((n for n, iv in ESCALAS.items() if list(iv) == list(intervalos)), None)


def progresion_aleatoria(intervalos, seed):
    """Progresión al azar que suena bien en la escala: parte en la i, solo acordes
    mayores o menores, con el color de la escala y un final que vuelve a la i."""
    escala = nombre_escala(intervalos)
    rng = random.Random(f"progresion:{seed}:{escala or tuple(intervalos)}")
    color = COLOR.get(escala, {})
    candidatos = [g for g in range(1, len(intervalos)) if consonante(intervalos, g)]
    if not candidatos:
        return [0]
    # Formas: i–X, i–X–Y, i–X–Y–Z o i–X–i–Y (vuelve a casa a mitad de camino).
    pesos = FORMAS.get(escala) or ((4, 2, 2, 3) if escala in QUIETAS else (1, 2, 4, 2))
    forma = rng.choices(("iX", "iXY", "iXYZ", "iXiY"), weights=pesos)[0]
    # Cuatro acordes distintos solo si la escala tiene al menos tres con su color
    # (la húngara menor tiene pocos: si no, se colaría un acorde raro).
    if forma == "iXYZ" and sum(1 for g in candidatos if color.get(g, 0.6) >= 1) < 3:
        forma = "iXiY"
    if len(candidatos) < 2:
        forma = "iX"

    def peso(g, anterior, ultimo, usados):
        w = color.get(g, 0.6)
        comunes = len(set(_triada(intervalos, g)) & set(_triada(intervalos, anterior)))
        w *= 1 + 0.3 * comunes  # comparte notas con el anterior: suena ligado
        if ultimo:
            distancia = min(intervalos[g] % 12, 12 - intervalos[g] % 12)
            if distancia <= 2:          # a un paso de la i (♭II, II, ♭VII, VII): vuelve deslizando
                w *= 1.8
            elif intervalos[g] == 7 and calidad(intervalos, g) == "M":
                w *= 2.0                # V mayor: cadencia
            elif intervalos[g] == 5:
                w *= 1.3                # iv / IV: vuelta plagal, suave
        if g in usados:
            w *= 0.15                   # mejor no repetir un acorde en la misma vuelta
        return w

    progresion = [0]
    if forma == "iXiY":
        x = rng.choices(candidatos, [peso(g, 0, False, ()) for g in candidatos])[0]
        otros = [g for g in candidatos if g != x] or [x]
        y = rng.choices(otros, [peso(g, 0, True, (x,)) for g in otros])[0]
        return [0, x, 0, y]
    cuantos = {"iX": 1, "iXY": 2, "iXYZ": 3}[forma]
    for k in range(cuantos):
        anterior = progresion[-1]
        opciones = [g for g in candidatos if g != anterior]
        ultimo = k == cuantos - 1
        progresion.append(rng.choices(opciones, [peso(g, anterior, ultimo, progresion) for g in opciones])[0])
    return progresion

# Pasos de escala apilados desde la raíz del acorde.
ACORDES = {
    # Densidad baja (dark, groove): una nota, díadas.
    "pedal": [0],                    # 1 nota: la raíz sola
    "quinta": [0, 4],                # 2 notas: raíz y quinta (power chord)
    "octava": [0, 7],                # 2 notas: raíz y octava
    "segunda_b": [0, 1],             # 2 notas: raíz y ♭2 (frigio, tensión)
    # Abiertos de 3 notas (acompañamiento limpio).
    "quintal": [0, 4, 8],            # quintas apiladas: raíz, quinta, novena
    "cuartal": [0, 3, 6],            # cuartas apiladas: raíz, cuarta, séptima
    "menor_abierta": [0, 4, 9],      # raíz, quinta y la tercera arriba
    "quintas": [0, 4, 7],            # raíz, quinta, octava: oscuro y abierto
    "sus2": [0, 1, 4],
    "sus4": [0, 3, 4],               # cuarta en vez de tercera: abierto, sin mayor ni menor
    "menor_add9": [0, 2, 4, 8],
    "triada": [0, 2, 4],
    "cluster": [0, 1, 2, 4],
    "septima": [0, 2, 4, 6],         # m7 / maj7 según el grado
    "novena": [0, 2, 4, 6, 8],       # con 4 voces suena la séptima; con 5, la novena
}

APERTURAS = ("cerrada", "abierta", "amplia")
ATAQUES = ("ligado", "reatacar")
BASES = ("nota", "tonica")
CENTRO = 48  # C3: centro del registro de los pads
TEXTURAS = ("acordes", "nota", "raiz_acorde")


def _cerca(clase, referencia):
    """Nota con esa clase de altura más cercana a `referencia`."""
    n = referencia + ((clase - referencia) % 12)
    return n - 12 if n - referencia > 6 else n


def _limitar(n):
    while n > 108:
        n -= 12
    while n < 24:
        n += 12
    return n


def _sin_semitonos(notas, piso=36, techo=96):
    """Evita medio tono o ♭9 entre dos voces cualquiera (p. ej. la séptima mayor bajo
    la raíz de un acorde maj7): la nota de arriba baja hasta quedar bajo la otra
    (queda séptima mayor, que suena abierta); si no cabe, la de abajo sube.
    Medio tono entre voces de un pad suena a batido turbio, más con filtro compartido."""
    notas = sorted(set(notas))
    for _ in range(len(notas) * 3):
        par = next(((a, b) for i, a in enumerate(notas) for b in notas[i + 1:] if (b - a) % 12 == 1), None)
        if par is None:
            break
        a, b = par
        notas.remove(b)
        if a - 11 >= piso and a - 11 not in notas:
            notas.append(a - 11)        # b una séptima mayor bajo a
        elif b + 11 <= techo:
            notas.remove(a)
            notas += [b, b + 11]        # a una séptima mayor sobre b
        notas = sorted(set(notas))
    return notas


# Stabs de acordes (Chakra Synth 17 y 19, Apex 004, acordes de Impact): acordes cortos
# a contratiempo; el pulso (1-4) elige cuál.
STABS = ("....xx.xx.x.x.x.", "x...x.xx.xx.x.x.", ".x.x.xx.x.xx.xxx", "x...x...x.....x.")


def euclides(golpes, lugares):
    """`golpes` repartidos parejo en `lugares`, con el primero en el uno."""
    golpes = max(0, min(golpes, lugares))
    return [i for i in range(lugares) if (i * golpes) % lugares < golpes]


class Pads:
    def __init__(self, cfg, tonalidad, desplazamiento=0.0, tonalidad_voces=None):
        self.cfg = dict(cfg)
        self.desplazamiento_cfg = desplazamiento
        self.transicion = False  # el próximo cambio de acorde viene de un cambio de configuración
        self.activo = bool(cfg.get("activo", False))
        self.salida = cfg.get("salida", "CH345")
        self.canal = int(cfg.get("canal", 3)) - 1
        self.base = cfg.get("base", "nota")
        self.aleatoria = cfg.get("progresion", "i_bII") == "aleatoria"
        self.seed = str(cfg.get("seed", "pads"))
        self.lfos = [Lfo(cfg, p, self.seed + ":pads") for p in PREFIJOS_LFO]   # CC del sinte de los pads (opcional)
        if self.aleatoria:
            self.progresion = progresion_aleatoria(tonalidad.intervalos, self.seed)
        else:
            self.progresion = list(PROGRESIONES[cfg.get("progresion", "i_bII")])
        # Al azar (casilla aparte): parte de la progresión elegida y la va variando.
        self.azar = bool(cfg.get("azar", False)) and not self.aleatoria
        self.azar_cada = max(1, int(cfg.get("azar_cada", 2)))
        # Cómo varía «al azar»: cambiando 1 o 2 acordes, o caminando por el grafo de acordes
        # con una atracción ajustable hacia la i al final de la vuelta.
        self.azar_modo = cfg.get("azar_modo", "cambiar")
        self.atraccion = max(0.0, min(1.0, float(cfg.get("atraccion", 0.5))))
        # Déjà vu (opcional, con «al azar»): cada bloque de `azar_cada` vueltas repite una
        # variación que ya sonó o trae una nueva (ver goa/dejavu.py).
        self.dejavu = dejavu_de(cfg, f"{self.seed}:pads") if self.azar else None
        self.doblada = False
        if self.azar and len(self.progresion) == 2:
            # i – X se toca como i – X – i – X: así la variación cambia solo el último
            # (i – X – i – Y) y la progresión elegida sigue oyéndose.
            self.progresion = self.progresion * 2
            self.doblada = True
        self._variantes = {}
        self.acorde = ACORDES[cfg.get("acorde", "menor_add9")]
        self.cambia_cada = max(1, int(cfg.get("cambia_cada", 16)))
        self.voces = max(2, min(6, int(cfg.get("voces", 4))))
        self.octava = int(cfg.get("octava", 0))
        self.apertura = cfg.get("apertura", "abierta")
        self.variacion = float(cfg.get("variacion", 0.15))
        self.ataque = cfg.get("ataque", "ligado")
        self.drone = bool(cfg.get("drone", False))
        self.rasgueo = max(0, min(24, int(cfg.get("rasgueo", 1))))
        self.pulso = max(0, min(8, int(cfg.get("pulso", 0))))
        # Ritmo del pulso: «euclides» reparte los golpes parejo; «stabs» usa ritmos de
        # stabs de acordes sacados de packs de psytrance (el pulso elige cuál, 1 a 4).
        self.ritmo = cfg.get("ritmo", "euclides")
        if self.ritmo == "stabs":
            self.pulso = max(1, self.pulso)
        # Largo de cada golpe del pulso, como parte del hueco hasta el siguiente:
        # corto = staccato (se oye el pulso), 1 = hasta el golpe siguiente (casi un pad continuo).
        self.golpe = max(0.1, min(1.0, float(cfg.get("golpe", 0.35))))
        self.desplazamiento = max(0.0, min(1.0, float(desplazamiento)))
        self.suenan = bool(cfg.get("suenan", True))
        self.director = bool(cfg.get("director", False))   # el director puede callarlos un período
        self.textura = cfg.get("textura", "acordes")  # acordes, nota (sola) o raiz_acorde
        if self.textura not in TEXTURAS:
            raise ValueError(f"Textura desconocida: {self.textura!r}. Opciones: {', '.join(TEXTURAS)}")
        self.suspensiones = max(0.0, min(1.0, float(cfg.get("suspensiones", 0.0))))
        self.velocidad = int(cfg.get("velocidad", 80))
        for nombre, valor, opciones in (("apertura", self.apertura, APERTURAS),
                                        ("ataque", self.ataque, ATAQUES), ("base", self.base, BASES)):
            if valor not in opciones:
                raise ValueError(f"{nombre} debe ser una de: {', '.join(opciones)}")
        self.tonalidad = tonalidad
        # Modo según la energía: las raíces de los acordes siguen en la escala de Música (la
        # progresión y el bajo no se mueven) y las voces toman la escala de la melodía.
        self.tonalidad_voces = tonalidad_voces or tonalidad
        self.sonando = set()        # notas del acorde que están sonando
        self.nota_drone = None
        self.pendientes = []        # (tick, nota) por el rasgueo o el pulso
        self.apagados = []          # (tick, nota): fin de cada golpe del pulso
        self.programados = set()    # pasos del pulso ya programados
        self.acorde_pulso = []      # notas del acorde que toca el pulso
        self.resoluciones = []      # (tick, colgada, destino) de las suspensiones
        self.clave = None           # (cambio, base) del acorde actual
        self.raiz_acorde = None
        self._clases_objetivo = frozenset()
        self.origen = 0             # compás donde arranca la progresión (una escena nueva parte en su i)
        self.forzado = None         # clase de altura de un acorde puente (entre escenas), o None

    # --- Armado de acordes ---

    def _grado(self, cambio, base=None):
        """Grado del acorde para el cambio número `cambio`, con variación determinista."""
        grado = self._en(cambio)
        if self.variacion > 0 and cambio > 0:
            sustituto = self._sorpresa(cambio, base, grado)
            if sustituto is not None:
                # Una sorpresa no repite el acorde de al lado (si no, ese cambio no se
                # oiría: el acorde seguiría igual 4, 8 o 16 compases más).
                n = len(self.tonalidad.intervalos)
                antes = self._en(cambio - 1)
                vecinos = {antes % n, self._en(cambio + 1) % n}
                otra = self._sorpresa(cambio - 1, base, antes) if cambio > 1 else None
                if otra is not None:
                    vecinos.add(otra % n)
                if sustituto % n not in vecinos:
                    grado = sustituto
        if self.aleatoria and not self._consonante(base, grado):
            # La progresión al azar se piensa desde la tónica: si la nota larga es otra
            # nota de la escala, un acorde puede quedar disminuido; se corre al vecino
            # que comparte notas con él.
            for d in (2, -2, 1, -1, 3, -3):
                if self._consonante(base, grado + d):
                    return grado + d
        return grado

    def _en(self, cambio):
        lista = self.lista(cambio)
        return lista[cambio % len(lista)]

    def _sorpresa(self, cambio, base, grado):
        """El sustituto por terceras (relativo, comparte dos notas) si a este cambio le toca
        sorpresa y no cae en un acorde disminuido o aumentado; si no, None."""
        rng = random.Random(f"pads:{self.seed}:{cambio}")
        if rng.random() >= self.variacion:
            return None
        sustituto = grado + rng.choice((2, -2, 5))
        return sustituto if self._consonante(base, sustituto) else None

    def _consonante(self, base, grado):
        """True si el acorde sobre `grado` (contado desde `base`) es mayor o menor."""
        iv = self.tonalidad.intervalos
        desde = 0
        if base is not None:
            clase = (base - self.tonalidad.tonica) % 12
            desde = min(range(len(iv)), key=lambda k: min((iv[k] - clase) % 12, (clase - iv[k]) % 12))
        return consonante(iv, desde + grado)

    def lista(self, cambio):
        """Grados de la vuelta en que cae el cambio número `cambio`. Sin «al azar» es la
        progresión elegida. Con «al azar», la primera variación suena tal cual y cada
        `azar_cada` vueltas llega otra variación de la elegida."""
        if not self.azar or cambio < 0:
            return self.progresion
        n = len(self.progresion)
        cual = (cambio // n) // self.azar_cada
        if self.dejavu is not None:
            cual = self.dejavu.variante(cual)
        if cual == 0:
            return self.progresion
        if cual not in self._variantes:
            self._variantes[cual] = self._variante(cual)
        return self._variantes[cual]

    def _variante(self, cual):
        """La progresión elegida con uno o dos acordes cambiados por otros de la escala.
        Nunca cambia la i del principio. Prefiere los acordes con el color de la escala
        y los que comparten notas con el que reemplazan (suena emparentado); evita
        repetir el acorde de al lado y los disminuidos o aumentados."""
        if self.azar_modo in ("caminar", "una_nota"):
            return self._caminar(cual)
        iv = self.tonalidad.intervalos
        base = list(self.progresion)
        n = len(base)
        rng = random.Random(f"pads-azar:{self.seed}:{cual}:{tuple(base)}")
        color = COLOR.get(nombre_escala(iv), {})
        if self.doblada:
            lugares = [3]  # i – X – i – Y
        else:
            lugares = rng.sample(range(1, n), min(n - 1, 1 if n <= 3 else rng.choice((1, 1, 2))))
        lista = list(base)
        limpios = [g for g in range(1, len(iv)) if consonante(iv, g)]
        for p in lugares:
            orig = base[p]
            vecinos = {lista[p - 1] % len(iv), lista[(p + 1) % n] % len(iv)}
            opciones = [g for g in limpios if g != orig % len(iv) and g not in vecinos]
            if not opciones:
                continue  # en escalas con pocos acordes limpios, mejor no repetir el de al lado
            pesos = [color.get(g, 0.6) * (1 + 0.4 * len(set(_triada(iv, g)) & set(_triada(iv, orig))))
                     for g in opciones]
            lista[p] = rng.choices(opciones, pesos)[0]
        return lista

    def _caminar(self, cual):
        """La variación como un camino por el grafo de acordes. Las i de la progresión elegida
        quedan donde están (el ancla); en los otros lugares, de cada acorde se pasa a uno al
        que suele ir (GRAFO_ACORDES), con el color de la escala y las notas en común. Cuanto
        más cerca del final de la vuelta y más atracción, más pesan los que vuelven a la i."""
        iv = self.tonalidad.intervalos
        n_grados = len(iv)
        base = list(self.progresion)
        n = len(base)
        rng = random.Random(f"pads-caminar:{self.seed}:{cual}:{tuple(base)}")
        color = COLOR.get(nombre_escala(iv), {})
        limpios = [g for g in range(1, n_grados) if consonante(iv, g)]
        if not limpios:
            return base
        a_la_i = {g: GRAFO_ACORDES.get(g, {}).get(0, 0) for g in limpios}
        maximo_i = max(a_la_i.values()) or 1
        lista = [base[0] % n_grados]
        for p in range(1, n):
            if base[p] % n_grados == 0:
                lista.append(0)
                continue
            previo = lista[-1]
            siguiente_es_i = p == n - 1 or base[(p + 1) % n] % n_grados == 0
            cerca = p / max(1, n - 1)
            opciones = [g for g in limpios if g != previo]
            if self.azar_modo == "una_nota":
                # Neo-riemanniano dentro de la escala: solo acordes que comparten dos notas con
                # el anterior (las relaciones R y L), así cada cambio mueve una sola voz.
                parsimoniosos = [g for g in opciones
                                 if len(set(_triada(iv, g)) & set(_triada(iv, previo))) == 2]
                opciones = parsimoniosos or opciones
            if not opciones:
                lista.append(base[p] % n_grados)
                continue
            pesos = []
            for g in opciones:
                w = (GRAFO_ACORDES.get(previo, {}).get(g, 0) + 0.3) * color.get(g, 0.6)
                w *= 1 + 0.4 * len(set(_triada(iv, g)) & set(_triada(iv, previo)))
                if siguiente_es_i:   # el que va antes de la i: que vuelva bien a casa
                    w *= 1 + 4 * self.atraccion * cerca * a_la_i[g] / maximo_i
                pesos.append(w)
            lista.append(rng.choices(opciones, pesos)[0])
        return lista

    def texto_progresion(self):
        """La progresión que suena en números romanos desde la tónica, p. ej. 'i – ♭II – ♭vii – iv'."""
        lista = self.progresion
        if self.azar and self.clave is not None and isinstance(self.clave[0], int):
            lista = self.lista(self.clave[0])
        return " – ".join(numeral(self.tonalidad.intervalos, g) for g in lista)

    def _base(self, raiz):
        if raiz is None:  # sin nota larga, los pads se callan
            return None
        centro = CENTRO + 12 * self.octava
        if self.base == "nota":
            return _cerca(raiz % 12, centro)
        return _cerca(self.tonalidad.tonica, centro)

    @property
    def voces_acorde(self):
        """Voces para el acorde: el drone y la raíz grave ocupan una voz cada uno
        (la MicroFreak toca 4 en total)."""
        ocupadas = (1 if self.drone else 0) + (1 if self.textura == "raiz_acorde" else 0)
        return max(1, self.voces - ocupadas)

    def _voicing(self, raiz_acorde):
        base = getattr(self, "base_actual", raiz_acorde)
        # Con drone, la raíz va sobre él (dos notas graves a un tono suenan turbias).
        piso = _limitar(base - 12) + 1 if self.drone else 28
        anterior = getattr(self, "raiz_grave", None)
        if self.textura == "nota" or (self.textura == "raiz_acorde" and self.drone and self.voces == 2):
            # Nota sola: la raíz de cada acorde, grave, moviéndose lo menos posible (como un bajo).
            n = _cerca(raiz_acorde % 12, anterior if anterior is not None else base - 12)
            while n < piso:
                n += 12
            while n > 47 and n - 12 >= piso:
                n -= 12
            self.raiz_grave = n
            return [n]
        notas = self._voicing_acorde(raiz_acorde)
        if self.textura == "raiz_acorde":
            raiz = _cerca(raiz_acorde % 12, anterior if anterior is not None else base - 12)
            while raiz >= min(notas) and raiz - 12 >= piso:
                raiz -= 12
            while raiz < piso:
                raiz += 12
            self.raiz_grave = raiz
            notas = sorted({raiz} | set(notas))
        return notas

    def _voicing_acorde(self, raiz_acorde):
        voces = self.voces_acorde
        pasos = list(self.acorde)
        while len(pasos) < voces:  # dobla raíz y quinta una octava arriba
            pasos.append(pasos[len(pasos) - len(self.acorde)] + 7)
        notas = []
        for p in pasos[:voces]:
            n = self._voces(raiz_acorde).nota(raiz_acorde, p, "escala")
            intervalo = (n - raiz_acorde) % 12
            # Una quinta nominal no debe producir un tritono o una quinta
            # aumentada por accidente. Si no existe en la escala, doblar raíz.
            quinta = p % 7 == 4
            if quinta and intervalo != 7 and (self.acorde in (ACORDES["quinta"], ACORDES["quintas"])
                                               or getattr(self, "quintas_justas", False)):
                n -= intervalo
            elif intervalo == 1 and self.acorde not in (ACORDES["segunda_b"], ACORDES["cluster"]):
                n -= intervalo
            notas.append(n)
        notas = sorted(set(notas))
        # No abrir por segunda vez un acorde que ya contiene octavas o novenas.
        if self.apertura in ("abierta", "amplia") and notas[-1] - notas[0] < 12:
            notas = [n + 12 if i % 2 == 1 else n for i, n in enumerate(notas)]
        if self.apertura == "amplia" and len(notas) > 3:
            notas[3] += 12
        notas = sorted(set(_limitar(n) for n in notas))
        notas = self._mover_minimo(notas)
        if self.acorde in (ACORDES["segunda_b"], ACORDES["cluster"]):
            return notas  # tensión elegida expresamente, no un choque accidental
        return _sin_semitonos(notas)

    def _mover_minimo(self, notas):
        """Elige la inversión que menos mueve las voces respecto al acorde que suena."""
        referencia = self.sonando or set(self.acorde_pulso)  # con pulso, entre golpes no suena nada
        referencia = set(referencia) - {getattr(self, "raiz_grave", None)}  # la raíz grave no cuenta para las voces
        if not referencia:
            return notas
        anterior = sorted(referencia)
        candidatas = []
        actual = list(notas)
        for _ in range(len(notas)):
            for desplazamiento in (-12, 0, 12):
                cand = sorted(_limitar(n + desplazamiento) for n in actual)
                candidatas.append(cand)
            actual = sorted(actual[1:] + [actual[0] + 12])  # siguiente inversión
        registro = CENTRO + 12 * self.octava
        # Solo inversiones cuya voz grave queda cerca del registro: si no, el acorde
        # se iría subiendo (o bajando) de a poco con cada cambio.
        en_registro = [c for c in candidatas if abs(c[0] - registro) <= 9] or candidatas

        def costo(cand):
            k = min(len(cand), len(anterior))
            return sum(abs(a - b) for a, b in zip(cand[:k], anterior[:k])) + abs(cand[0] - registro) * 0.5

        return min(en_registro, key=costo)

    def acorde_en(self, paso, raiz):
        """Raíz y clases de altura del acorde que suena (o sonará) en `paso`.

        Sin efectos: sirve para que otros módulos sigan la progresión justo en el
        paso del cambio, sin esperar a que los pads lo toquen."""
        base = self._base(raiz) if self.activo else None
        if base is None:
            return None, None
        if self.forzado is not None:
            raiz_acorde = _cerca(self.forzado, base)
        else:
            cambio = (paso // 16 - self.origen) // self.cambia_cada
            raiz_acorde = self.tonalidad.nota(base, self._grado(cambio, base), "escala")
        clases = set(self._clases(raiz_acorde))
        return raiz_acorde, clases

    def _clases(self, raiz_acorde):
        """Clases del voicing efectivo, no de las voces teóricas omitidas."""
        if self.clave is not None and self.raiz_acorde == raiz_acorde and self._clases_objetivo:
            return self._clases_objetivo
        if self.textura == "nota" or (self.textura == "raiz_acorde" and self.drone and self.voces == 2):
            return frozenset({raiz_acorde % 12})
        notas = self._voicing_acorde(raiz_acorde)
        clases = {n % 12 for n in notas}
        if self.textura == "raiz_acorde":
            clases.add(raiz_acorde % 12)
        return frozenset(clases)

    def _voces(self, raiz_acorde):
        """La escala de las voces del acorde: la de la melodía si la raíz está en ella."""
        t = self.tonalidad_voces
        return t if (raiz_acorde - t.tonica) % 12 in t.intervalos else self.tonalidad

    def momento(self, paso, raiz):
        """Momento armónico en `paso`: acorde actual, el que viene y cuántos pasos faltan."""
        base = self._base(raiz) if self.activo else None
        if base is None:
            return None
        largo = self.cambia_cada * PASOS_POR_COMPAS
        relativo = paso - self.origen * PASOS_POR_COMPAS
        cambio = relativo // largo
        actual = (_cerca(self.forzado, base) if self.forzado is not None else
                  self.tonalidad.nota(base, self._grado(cambio, base), "escala"))
        siguiente = self.tonalidad.nota(base, self._grado(cambio + 1, base), "escala")
        return Momento(actual, self._clases(actual), siguiente, self._clases(siguiente), (cambio + 1) * largo - relativo)

    # --- Tiempo ---

    def actualizar(self, paso, raiz, tick, enviar):
        """Llamado en cada paso de semicorchea con la raíz de la nota larga."""
        if not self.activo:
            return
        base = self._base(raiz)
        if base is None or not self.suenan:  # en silencio igual guían: momento() no depende de esto
            self.apagar(enviar)
            return
        # Con pulso, los pads miran un paso adelante: así el golpe del uno del compás
        # que viene sale a tiempo, ya con su acorde (este llamado llega 2 pulsos tarde).
        cambio = ((paso + (1 if self.pulso else 0)) // 16 - self.origen) // self.cambia_cada
        if self.forzado is not None:
            # Acorde puente entre escenas: lo pone el motor, común a las dos tonalidades.
            clave = ("puente", self.forzado, base)
            if clave != self.clave:
                self._cambiar_acorde(clave, cambio, base, tick, enviar, raiz=_cerca(self.forzado, base))
        else:
            clave = (cambio, base)
            if clave != self.clave:
                self._cambiar_acorde(clave, cambio, base, tick, enviar)
        if self.pulso:
            self._programar_pulso(paso, tick)
            self.tick(tick, enviar)

    def continuar_de(self, viejo, enviar):
        """Al cambiar la configuración en vivo: sigue sonando sin volver a atacar el acorde.

        Si nada de los pads cambió, sigue igual. Si cambió algo, al próximo paso pasa al
        acorde nuevo en ligado: las notas comunes siguen sonando y solo cambian las otras.
        Si cambió el destino, el canal o el pulso, apaga lo de antes y empieza de cero."""
        if viejo is None:
            return
        mismo_lugar = (viejo.salida, viejo.canal) == (self.salida, self.canal)
        if not mismo_lugar or not self.activo or not self.suenan or bool(viejo.pulso) != bool(self.pulso):
            viejo.apagar(enviar)
            return
        for k in ("sonando", "nota_drone", "raiz_acorde", "pendientes", "apagados", "resoluciones",
                  "programados", "acorde_pulso", "clave", "raiz_grave", "base_actual", "_clases_objetivo"):
            if not hasattr(viejo, k):
                continue
            setattr(self, k, getattr(viejo, k))
        igual = (viejo.cfg == self.cfg and viejo.desplazamiento_cfg == self.desplazamiento_cfg
                 and (viejo.tonalidad.tonica, tuple(viejo.tonalidad.intervalos))
                 == (self.tonalidad.tonica, tuple(self.tonalidad.intervalos))
                 and (viejo.tonalidad_voces.tonica, tuple(viejo.tonalidad_voces.intervalos))
                 == (self.tonalidad_voces.tonica, tuple(self.tonalidad_voces.intervalos))
                 and (viejo.acorde, viejo.progresion, viejo.cambia_cada,
                      getattr(viejo, "quintas_justas", False))
                 == (self.acorde, self.progresion, self.cambia_cada,
                     getattr(self, "quintas_justas", False)))
        if igual:
            return
        if not self.drone and self.nota_drone is not None:
            enviar(self.salida, "note_off", self.canal, self.nota_drone, 0)
            self.nota_drone = None
        self.clave = None  # recalcula el acorde en el próximo paso, en ligado
        self.transicion = True

    def _cambiar_acorde(self, clave, cambio, base, tick, enviar, raiz=None):
        self._resolver(tick, enviar, todas=True)  # una suspensión anterior resuelve antes del cambio
        self.clave = clave
        raiz_acorde = raiz if raiz is not None else self.tonalidad.nota(base, self._grado(cambio, base), "escala")
        self.raiz_acorde = raiz_acorde
        self.base_actual = base
        nuevas = sorted(set(self._voicing(raiz_acorde)))  # sin notas repetidas al doblar voces
        self._clases_objetivo = frozenset(n % 12 for n in nuevas)

        if self.drone:
            drone = _limitar(base - 12)
            # Que ninguna voz del acorde caiga justo en la nota del drone.
            nuevas = sorted(set(n + 12 if n == drone else n for n in nuevas))
            if drone != self.nota_drone:
                if self.nota_drone is not None:
                    enviar(self.salida, "note_off", self.canal, self.nota_drone, 0)
                enviar(self.salida, "note_on", self.canal, drone, self.velocidad)
                self.nota_drone = drone

        if self.pulso:
            self.acorde_pulso = nuevas  # los golpes del pulso tocan este acorde
            self.pendientes = [p for p in self.pendientes if p[1] in nuevas]
            return

        transicion, self.transicion = self.transicion, False
        if self.ataque == "reatacar" and not transicion:
            quitar, poner = set(self.sonando), list(nuevas)
            self.pendientes = []
        else:
            quitar = self.sonando - set(nuevas)
            poner = [n for n in nuevas if n not in self.sonando]
            self.pendientes = [(t, n) for t, n in self.pendientes if n in nuevas]
        colgada = None if transicion else self._suspension(cambio, quitar, poner)
        for n in quitar:
            if colgada is None or n != colgada[0]:
                enviar(self.salida, "note_off", self.canal, n, 0)
        poner = [n for n in poner if colgada is None or n != colgada[1]]
        for i, n in enumerate(sorted(poner)):
            self.pendientes.append((tick + i * self.rasgueo, n))
        self.sonando = set(nuevas)
        if colgada is not None:
            vieja, destino = colgada
            self.sonando.discard(destino)
            self.sonando.add(vieja)
            # Resuelve un tiempo después (dos si los acordes duran 8 compases o más).
            self.resoluciones.append((tick + (48 if self.cambia_cada >= 8 else 24), vieja, destino))
        self.tick(tick, enviar)

    def _suspension(self, cambio, quitar, poner):
        """(nota que se queda, nota a la que resuelve) o None.

        Solo una voz que se mueve por paso (1 o 2 semitonos), en ataque ligado."""
        if not self.suspensiones or self.ataque != "ligado" or not quitar or not poner:
            return None
        if azar_fijo(f"suspension:{self.seed}:{cambio}") >= self.suspensiones:
            return None
        pares = [(abs(q - p), q, p) for q in quitar for p in poner if 1 <= abs(q - p) <= 2 and q not in poner]
        if not pares:
            return None
        _, q, p = min(pares)
        return q, p

    def _resolver(self, tick, enviar, todas=False):
        listas = [r for r in self.resoluciones if todas or r[0] <= tick]
        if not listas:
            return
        self.resoluciones = [r for r in self.resoluciones if r not in listas]
        for _, vieja, destino in listas:
            if vieja in self.sonando:
                enviar(self.salida, "note_off", self.canal, vieja, 0)
                self.sonando.discard(vieja)
            if destino not in self.sonando:
                enviar(self.salida, "note_on", self.canal, destino, self.velocidad)
                self.sonando.add(destino)

    # --- Pulso euclidiano ---

    def golpes_del_compas(self, compas):
        """{paso del compás: retraso en pulsos} de los golpes del pulso.

        Los golpes caen en corcheas, el primero en el uno. Con desplazamiento,
        algunos (nunca el del uno) se corren una semicorchea, y las semicorcheas
        débiles se atrasan un pulso (swing) o se humanizan."""
        rng = random.Random(f"pulso:{self.seed}:{compas}")
        d = self.desplazamiento
        if self.ritmo == "stabs":
            mascara = STABS[(self.pulso - 1) % len(STABS)]
            return {i: 0 for i, c in enumerate(mascara) if c == "x"}
        pasos = [i * 2 for i in euclides(self.pulso, 8)]
        golpes = {}
        for k, p in enumerate(pasos):
            siguiente = pasos[k + 1] if k + 1 < len(pasos) else PASOS_POR_COMPAS
            if k > 0 and rng.random() < d and p + 1 < siguiente:
                p += 1
            retraso = (1 if p % 2 == 1 and d >= 0.5 else 0) + (1 if rng.random() < d * 0.3 else 0)
            golpes[p] = retraso
        return golpes

    def _programar_pulso(self, paso, tick):
        """Programa el golpe de este paso (si llegó a tiempo) y el del siguiente."""
        self.programados = {p for p in self.programados if p >= paso}
        for p in (paso, paso + 1):
            if p in self.programados or not self.acorde_pulso:
                continue
            golpes = self.golpes_del_compas(p // PASOS_POR_COMPAS)
            lugar = p % PASOS_POR_COMPAS
            if lugar not in golpes:
                continue
            self.programados.add(p)
            orden = sorted(golpes)
            sigue = next((g for g in orden if g > lugar), PASOS_POR_COMPAS)
            inicio = max(tick, p * TICKS_POR_PASO + golpes[lugar])
            # Dura hasta antes del golpe siguiente (como mucho una negra), sin pisarlo.
            hueco = (sigue - lugar) * TICKS_POR_PASO
            limite = hueco - golpes[lugar] - 1  # nunca pisa el golpe siguiente
            dur = max(2, min(round(hueco * self.golpe), limite))
            for i, n in enumerate(self.acorde_pulso):
                # Rasgueo corto (un golpe no es un arpegio), y cada voz dura lo mismo desde que entra.
                desfase = min(i * min(self.rasgueo, 2), max(0, limite - 2))
                self.pendientes.append((inicio + desfase, n))
                self.apagados.append((inicio + desfase + max(2, min(dur, limite - desfase)), n))

    # --- Tiempo ---

    def tick(self, tick, enviar):
        if self.resoluciones:
            self._resolver(tick, enviar)
        if self.apagados:
            fin = [p for p in self.apagados if p[0] <= tick]
            self.apagados = [p for p in self.apagados if p[0] > tick]
            for _, n in fin:  # primero los que terminan: un golpe nunca pisa al siguiente
                if n in self.sonando:
                    enviar(self.salida, "note_off", self.canal, n, 0)
                    self.sonando.discard(n)
        listas = [p for p in self.pendientes if p[0] <= tick]
        if not listas:
            return
        self.pendientes = [p for p in self.pendientes if p[0] > tick]
        for _, n in listas:
            if self.pulso:
                if n in self.sonando:
                    enviar(self.salida, "note_off", self.canal, n, 0)
                self.sonando.add(n)
            enviar(self.salida, "note_on", self.canal, n, self.velocidad)

    def apagar(self, enviar):
        for n in self.sonando:
            enviar(self.salida, "note_off", self.canal, n, 0)
        if self.nota_drone is not None:
            enviar(self.salida, "note_off", self.canal, self.nota_drone, 0)
        self.sonando = set()
        self.nota_drone = None
        self.pendientes = []
        self.apagados = []
        self.resoluciones = []
        self.programados = set()
        self.acorde_pulso = []
        self.clave = None
        self.raiz_acorde = None
        self._clases_objetivo = frozenset()

    def descripcion(self):
        notas = self.sonando or set(self.acorde_pulso)
        if not notas:
            return None
        return " · ".join(nombre_midi(n) for n in sorted(notas))
