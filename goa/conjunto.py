"""Conjunto armónico: cómo se mueven juntos el bajo, los pads y las secuencias.

Se elige en la pestaña Armonía (o en la fila Armonía de cada parte) y vale para todos los
motores a la vez, así no hay que entrar a cada uno:

- motores: cada motor con su propio ajuste de armonía (como siempre).
- solo_pad: los pads siguen su progresión y todo lo demás queda en la raíz de su nota larga
  (bajo, secuencias, diálogo, texturas y FX).
- viaje: el bajo conduce. Recorre un camino de grados de la escala (`viaje`), uno cada
  `viaje_cada` compases; los pads lo acompañan con el acorde elegido y cada secuencia toca su
  motivo entero desde una nota de ese acorde (su papel), sin que le cambien las notas.
  Cada secuencia elige cuándo sigue al bajo (con él, la mitad de veces, fija en la tónica o
  con el camino al revés), si se adelanta o se atrasa y si va en movimiento contrario.
  Todo queda dentro de la escala; en las corcheas, una nota que choca a medio tono con el
  acorde o el bajo pasa a la nota más cercana que no choca (salvo la ♭2 sobre el bajo: el
  color Goa). Salió de las búsquedas de combinaciones de noviembre de 2026 (ver ESTADO.md).
"""

from dataclasses import dataclass

MODOS = ("motores", "solo_pad", "viaje")
# Desde qué nota del acorde arma su motivo cada secuencia (grados de la escala sobre la raíz).
PAPELES = {"raiz": 0, "b2": 1, "tercera": 2, "cuarta": 3, "quinta": 4, "sexta": 5, "b7": 6, "octava": 7,
           "novena": 8, "oncena": 10}
SIGUE = ("bajo", "mitad", "fijo", "reves")
# Acorde de los pads en el viaje: nombre en pads.ACORDES, «drone» (los pads quedan en la tónica)
# o «mudos» (no suenan, pero el viaje sigue igual).
PADS = ("quintas", "sus2", "sus4", "triada", "menor_add9", "drone", "mudos")
FORMAS = {"quintas": (0, 4, 7), "sus2": (0, 1, 4), "sus4": (0, 3, 4), "triada": (0, 2, 4),
          "menor_add9": (0, 2, 4, 8), "drone": (0, 4, 7), "mudos": (0, 4)}
MAX_VOCES = 8

PRESETS = [
    {"nombre": "Oscuro 1", "seccion": "Oscuro", "escala": "frigio_dominante", "viaje": "0 4 5 1", "cada": 1,
     "pads": "quintas", "voces": "quinta:bajo:4:0;octava:mitad:16:1", "estilos": "psytrance / rolling fullon", "camino": "i–v–♭VI–♭II"},
    {"nombre": "Oscuro 2", "seccion": "Oscuro", "escala": "doble_armonica", "viaje": "0 1 2 1", "cada": 1,
     "pads": "drone", "voces": "quinta:fijo:-4:0;oncena:reves:0:0", "estilos": "arpegio3 / acido", "camino": "subida y caída"},
    {"nombre": "Oscuro 3", "seccion": "Oscuro", "escala": "frigio_dominante", "viaje": "0 4 5 1", "cada": 1,
     "pads": "mudos", "voces": "raiz:bajo:4:0;quinta:bajo:16:0", "estilos": "psytrance / galope goa", "camino": "i–v–♭VI–♭II"},
    {"nombre": "Oscuro 4", "seccion": "Oscuro", "escala": "frigio", "viaje": "0 -1 -2 -3", "cada": 1,
     "pads": "mudos", "voces": "b7:bajo:0:0;oncena:mitad:16:0", "estilos": "acido / rolling dark", "camino": "descenso frigio"},
    {"nombre": "Oscuro 5", "seccion": "Oscuro", "escala": "doble_armonica", "viaje": "0 0 0 1", "cada": 1,
     "pads": "sus2", "voces": "b7:bajo:0:0;sexta:reves:16:0", "estilos": "psytrance / rolling fullon", "camino": "pedal con caída a ♭II"},
    {"nombre": "Oscuro 6", "seccion": "Oscuro", "escala": "frigio_dominante", "viaje": "0 -1 -2 -3", "cada": 1,
     "pads": "mudos", "voces": "b2:mitad:4:0;oncena:reves:16:1", "estilos": "euclidiano dark / rolling fullon", "camino": "descenso frigio"},
    {"nombre": "Misterioso 1", "seccion": "Misterioso", "escala": "menor", "viaje": "0 4 3 1", "cada": 1,
     "pads": "sus2", "voces": "oncena:bajo:-4:0;oncena:bajo:-16:0", "estilos": "galope goa / rolling fullon", "camino": "i–v–iv–ii"},
    {"nombre": "Misterioso 2", "seccion": "Misterioso", "escala": "dorico", "viaje": "0 4 5 3", "cada": 1,
     "pads": "drone", "voces": "raiz:bajo:4:0;sexta:bajo:16:0", "estilos": "psytrance / galope goa", "camino": "i–v–♭VI–iv"},
    {"nombre": "Misterioso 3", "seccion": "Misterioso", "escala": "frigio", "viaje": "0 1 2 3", "cada": 1,
     "pads": "mudos", "voces": "oncena:fijo:0:0;sexta:reves:0:0", "estilos": "rolling goa / acido", "camino": "escalera"},
    {"nombre": "Misterioso 4", "seccion": "Misterioso", "escala": "frigio", "viaje": "0 2 3 4", "cada": 1,
     "pads": "quintas", "voces": "raiz:mitad:0:0;oncena:mitad:-16:0", "estilos": "rolling / acido", "camino": "subida i–♭III–iv–v"},
    {"nombre": "Misterioso 5", "seccion": "Misterioso", "escala": "menor_armonica", "viaje": "0 1 2 3", "cada": 1,
     "pads": "sus4", "voces": "tercera:bajo:-4:0;novena:reves:-16:0", "estilos": "acido / arpegio3", "camino": "escalera"},
    {"nombre": "Misterioso 6", "seccion": "Misterioso", "escala": "frigio", "viaje": "0 2 3 4", "cada": 1,
     "pads": "quintas", "voces": "novena:bajo:4:0;quinta:reves:16:0", "estilos": "arpegio3 / euclidiano", "camino": "subida i–♭III–iv–v"},
    {"nombre": "Misterioso 7", "seccion": "Misterioso", "escala": "frigio", "viaje": "0 2 3 4", "cada": 1,
     "pads": "quintas", "voces": "novena:bajo:4:0;oncena:fijo:16:0", "estilos": "arpegio3 / arpegio3", "camino": "subida i–♭III–iv–v"},
    {"nombre": "Misterioso 8", "seccion": "Misterioso", "escala": "frigio", "viaje": "0 2 3 4", "cada": 1,
     "pads": "quintas", "voces": "oncena:bajo:4:0;sexta:reves:16:0", "estilos": "arpegio3 / psytrance", "camino": "subida i–♭III–iv–v"},
    {"nombre": "Misterioso 9", "seccion": "Misterioso", "escala": "frigio", "viaje": "0 2 3 4", "cada": 1,
     "pads": "quintas", "voces": "quinta:fijo:-4:0;oncena:reves:-16:1", "estilos": "psytrance / arpegio3", "camino": "subida i–♭III–iv–v"},
]


@dataclass
class Voz:
    papel: str = "raiz"
    sigue: str = "bajo"
    desfase: int = 0          # pasos: + llega tarde al cambio, − se adelanta
    contrario: bool = False


def leer_viaje(texto):
    """«0 2 3 4» → [0, 2, 3, 4] (grados de la escala; negativos bajan). Vacío o inválido: [0]."""
    grados = []
    for parte in str(texto or "").replace(",", " ").split():
        try:
            grados.append(max(-7, min(7, int(parte))))
        except ValueError:
            continue
    return grados[:8] or [0]


def texto_viaje(grados):
    return " ".join(str(g) for g in grados)


def leer_voces(texto):
    """«quinta:bajo:4:0;oncena:reves:-16:1» → [Voz, Voz]. Lo inválido toma el valor de fábrica."""
    voces = []
    for trozo in str(texto or "").split(";")[:MAX_VOCES]:
        if not trozo.strip():
            voces.append(Voz())
            continue
        partes = (trozo.split(":") + ["", "", "", ""])[:4]
        papel = partes[0] if partes[0] in PAPELES else "raiz"
        sigue = partes[1] if partes[1] in SIGUE else "bajo"
        try:
            desfase = max(-32, min(32, int(partes[2] or 0)))
        except ValueError:
            desfase = 0
        voces.append(Voz(papel, sigue, desfase, partes[3] in ("1", "true", "si")))
    return voces


def texto_voces(voces):
    return ";".join(f"{v.papel}:{v.sigue}:{v.desfase}:{1 if v.contrario else 0}" for v in voces)


def limpiar(musica):
    """Normaliza las claves del conjunto dentro de `musica` (lo llama config.normalizar)."""
    musica["viaje"] = texto_viaje(leer_viaje(musica.get("viaje", "0")))
    musica["voces"] = texto_voces(leer_voces(musica.get("voces", "")))
    return musica


class Viaje:
    """El camino del bajo y lo que cada voz hace sobre él."""

    def __init__(self, musica):
        self.grados = leer_viaje(musica.get("viaje", "0"))
        self.cada = max(1, int(musica.get("viaje_cada", 1)))
        self.pads = musica.get("viaje_pads", "quintas")
        self.forma = FORMAS.get(self.pads, FORMAS["quintas"])
        self.voces = leer_voces(musica.get("voces", ""))

    @property
    def largo(self):
        return self.cada * 16

    def grado(self, paso, origen=0, sigue="bajo", desfase=0):
        """Grado de la raíz del acorde en `paso` para una voz que sigue al bajo de esa forma."""
        if sigue == "fijo":
            return 0
        relativo = paso - origen * 16 - desfase
        if sigue == "mitad":
            return self.grados[(relativo // (2 * self.largo)) % len(self.grados)]
        camino = self.grados[::-1] if sigue == "reves" else self.grados
        return camino[(relativo // self.largo) % len(camino)]

    def falta(self, paso, origen=0):
        """Pasos hasta el próximo cambio del bajo."""
        relativo = paso - origen * 16
        return self.largo - relativo % self.largo

    def voz(self, indice):
        return self.voces[indice] if 0 <= indice < len(self.voces) else Voz()


def estables(tonalidad, raiz, forma):
    """Clases de altura del acorde sin las «quintas» que no son justas (tritono o aumentada):
    lo que suenan los pads del viaje (ver pads._voicing_acorde)."""
    clases = set()
    for f in forma:
        n = tonalidad.nota(raiz, f, "escala")
        clases.add((raiz if (n - raiz) % 12 in (6, 8) else n) % 12)
    return clases


def sin_choque(nota, clases, tonalidad, raiz_bajo, fuerte=False):
    """En la corchea: si la nota queda a medio tono de una nota del acorde o del bajo (salvo la
    ♭2 sobre el bajo), o en el tiempo (`fuerte`) a un tritono del bajo, va a la nota de la
    escala más cercana que no choca. Si no hay, se queda."""
    def choca(n):
        if fuerte and (n - raiz_bajo) % 12 == 6:
            return True   # en el tiempo: un tritono contra el bajo suena desafinado
        return any((n - c) % 12 in (1, 11) and not ((n - raiz_bajo) % 12 == 1 and c == raiz_bajo % 12) for c in clases)
    if not choca(nota):
        return nota
    escala = {(tonalidad.tonica + i) % 12 for i in tonalidad.intervalos}
    for d in (-1, 1, -2, 2, -3, 3):
        if (nota + d) % 12 in escala and not choca(nota + d):
            return nota + d
    return nota
