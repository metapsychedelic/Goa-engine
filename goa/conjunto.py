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
           "novena": 8, "decima": 9, "oncena": 10}
# Cuándo cambia de acorde cada secuencia: con el bajo, la mitad de veces, fija en la tónica, con el
# camino al revés, en contracanto (su propio camino calculado contra el del bajo) o con un camino
# propio que escribes tú.
SIGUE = ("bajo", "mitad", "fijo", "reves", "contra", "propio")
# Acorde de los pads en el viaje: nombre en pads.ACORDES, «drone» (los pads quedan en la tónica)
# o «mudos» (no suenan, pero el viaje sigue igual).
PADS = ("quintas", "sus2", "sus4", "triada", "septima", "menor_add9", "drone", "mudos")
FORMAS = {"quintas": (0, 4, 7), "sus2": (0, 1, 4), "sus4": (0, 3, 4), "triada": (0, 2, 4), "septima": (0, 2, 4, 6),
          "menor_add9": (0, 2, 4, 8), "drone": (0, 4, 7), "mudos": (0, 4)}
MAX_VOCES = 8

PRESETS = [
    {'nombre': 'Oscuro 1', 'seccion': 'Oscuro', 'escala': 'frigio_dominante', 'viaje': '0 4 5 1', 'cada': 1, 'pads': 'quintas', 'voces': 'quinta:bajo:4:0;octava:mitad:16:1', 'estilos': 'psytrance / rolling fullon', 'camino': 'i–v–♭VI–♭II', 'sugeridos': [{'estilo': 'psytrance'}, {'estilo': 'rolling', 'caracter': 'fullon'}]},
    {'nombre': 'Oscuro 2', 'seccion': 'Oscuro', 'escala': 'doble_armonica', 'viaje': '0 1 2 1', 'cada': 1, 'pads': 'drone', 'voces': 'quinta:fijo:-4:0;oncena:reves:0:0', 'estilos': 'arpegio3 / acido', 'camino': 'subida y caída', 'sugeridos': [{'estilo': 'arpegio3'}, {'estilo': 'acido', 'eco': '3/16'}]},
    {'nombre': 'Oscuro 3', 'seccion': 'Oscuro', 'escala': 'frigio_dominante', 'viaje': '0 4 5 1', 'cada': 1, 'pads': 'mudos', 'voces': 'raiz:bajo:4:0;quinta:bajo:16:0', 'estilos': 'psytrance / galope goa', 'camino': 'i–v–♭VI–♭II', 'sugeridos': [{'estilo': 'psytrance'}, {'estilo': 'galope', 'caracter': 'goa'}]},
    {'nombre': 'Oscuro 4', 'seccion': 'Oscuro', 'escala': 'frigio', 'viaje': '0 -1 -2 -3', 'cada': 1, 'pads': 'mudos', 'voces': 'b7:bajo:0:0;oncena:mitad:16:0', 'estilos': 'acido / rolling dark', 'camino': 'descenso frigio', 'sugeridos': [{'estilo': 'acido'}, {'estilo': 'rolling', 'caracter': 'dark'}]},
    {'nombre': 'Oscuro 5', 'seccion': 'Oscuro', 'escala': 'doble_armonica', 'viaje': '0 0 0 1', 'cada': 1, 'pads': 'sus2', 'voces': 'b7:bajo:0:0;sexta:reves:16:0', 'estilos': 'psytrance / rolling fullon', 'camino': 'pedal con caída a ♭II', 'sugeridos': [{'estilo': 'psytrance'}, {'estilo': 'rolling', 'caracter': 'fullon'}]},
    {'nombre': 'Oscuro 6', 'seccion': 'Oscuro', 'escala': 'frigio_dominante', 'viaje': '0 -1 -2 -3', 'cada': 1, 'pads': 'mudos', 'voces': 'b2:mitad:4:0;oncena:reves:16:1', 'estilos': 'euclidiano dark / rolling fullon', 'camino': 'descenso frigio', 'sugeridos': [{'estilo': 'euclidiano', 'caracter': 'dark'}, {'estilo': 'rolling', 'caracter': 'fullon'}]},
    {'nombre': 'Misterioso 1', 'seccion': 'Misterioso', 'escala': 'menor', 'viaje': '0 4 3 1', 'cada': 1, 'pads': 'sus2', 'voces': 'oncena:bajo:-4:0;oncena:bajo:-16:0', 'estilos': 'galope goa / rolling fullon', 'camino': 'i–v–iv–ii', 'sugeridos': [{'estilo': 'galope', 'caracter': 'goa'}, {'estilo': 'rolling', 'caracter': 'fullon'}]},
    {'nombre': 'Misterioso 2', 'seccion': 'Misterioso', 'escala': 'dorico', 'viaje': '0 4 5 3', 'cada': 1, 'pads': 'drone', 'voces': 'raiz:bajo:4:0;sexta:bajo:16:0', 'estilos': 'psytrance / galope goa', 'camino': 'i–v–♭VI–iv', 'sugeridos': [{'estilo': 'psytrance'}, {'estilo': 'galope', 'caracter': 'goa'}]},
    {'nombre': 'Misterioso 3', 'seccion': 'Misterioso', 'escala': 'frigio', 'viaje': '0 1 2 3', 'cada': 1, 'pads': 'mudos', 'voces': 'oncena:fijo:0:0;sexta:reves:0:0', 'estilos': 'rolling goa / acido', 'camino': 'escalera', 'sugeridos': [{'estilo': 'rolling', 'caracter': 'goa'}, {'estilo': 'acido'}]},
    {'nombre': 'Misterioso 4', 'seccion': 'Misterioso', 'escala': 'frigio', 'viaje': '0 2 3 4', 'cada': 1, 'pads': 'quintas', 'voces': 'raiz:mitad:0:0;oncena:mitad:-16:0', 'estilos': 'rolling / acido', 'camino': 'subida i–♭III–iv–v', 'sugeridos': [{'estilo': 'rolling'}, {'estilo': 'acido'}]},
    {'nombre': 'Misterioso 5', 'seccion': 'Misterioso', 'escala': 'menor_armonica', 'viaje': '0 1 2 3', 'cada': 1, 'pads': 'sus4', 'voces': 'tercera:bajo:-4:0;novena:reves:-16:0', 'estilos': 'acido / arpegio3', 'camino': 'escalera', 'sugeridos': [{'estilo': 'acido'}, {'estilo': 'arpegio3'}]},
    {'nombre': 'Misterioso 6', 'seccion': 'Misterioso', 'escala': 'frigio', 'viaje': '0 2 3 4', 'cada': 1, 'pads': 'quintas', 'voces': 'novena:bajo:4:0;quinta:reves:16:0', 'estilos': 'arpegio3 / euclidiano', 'camino': 'subida i–♭III–iv–v', 'sugeridos': [{'estilo': 'arpegio3'}, {'estilo': 'euclidiano'}]},
    {'nombre': 'Misterioso 7', 'seccion': 'Misterioso', 'escala': 'frigio', 'viaje': '0 2 3 4', 'cada': 1, 'pads': 'quintas', 'voces': 'novena:bajo:4:0;oncena:fijo:16:0', 'estilos': 'arpegio3 / arpegio3', 'camino': 'subida i–♭III–iv–v', 'sugeridos': [{'estilo': 'arpegio3'}, {'estilo': 'arpegio3'}]},
    {'nombre': 'Misterioso 8', 'seccion': 'Misterioso', 'escala': 'frigio', 'viaje': '0 2 3 4', 'cada': 1, 'pads': 'quintas', 'voces': 'oncena:bajo:4:0;sexta:reves:16:0', 'estilos': 'arpegio3 / psytrance', 'camino': 'subida i–♭III–iv–v', 'sugeridos': [{'estilo': 'arpegio3', 'eco': '3/16'}, {'estilo': 'psytrance'}]},
    {'nombre': 'Misterioso 9', 'seccion': 'Misterioso', 'escala': 'frigio', 'viaje': '0 2 3 4', 'cada': 1, 'pads': 'quintas', 'voces': 'quinta:fijo:-4:0;oncena:reves:-16:1', 'estilos': 'psytrance / arpegio3', 'camino': 'subida i–♭III–iv–v', 'sugeridos': [{'estilo': 'psytrance'}, {'estilo': 'arpegio3'}]},
    {'nombre': 'Misterioso contracanto', 'seccion': 'Misterioso', 'escala': 'frigio', 'viaje': '0 2 3 4', 'cada': 1, 'pads': 'quintas', 'voces': 'quinta:contra:0:0:0;decima:contra:0:0:0', 'estilos': 'arpegio3 / euclidiano', 'camino': 'subida i–♭III–iv–v, sintes en contracanto quieto', 'sugeridos': [{'estilo': 'arpegio3', 'seed': 'MIS-A', 'octava': 1}, {'estilo': 'euclidiano', 'seed': 'MIS-B', 'octava': 1}]},
    {'nombre': 'Misterioso contracanto melódico', 'seccion': 'Misterioso', 'escala': 'frigio', 'viaje': '0 2 3 4', 'cada': 1, 'pads': 'quintas', 'voces': 'quinta:contra:0:0:1;decima:contra:0:0:1', 'estilos': 'arpegio3 / acido', 'camino': 'subida i–♭III–iv–v, sintes en contracanto melódico', 'sugeridos': [{'estilo': 'arpegio3', 'seed': 'MIS-A4', 'octava': 1}, {'estilo': 'acido', 'seed': 'MIS-B4', 'octava': 1}]},
    {'nombre': 'Hijaz', 'seccion': 'Clásicos', 'escala': 'frigio_dominante', 'viaje': '0 3', 'cada': 2, 'pads': 'quintas', 'voces': 'raiz:bajo:0:0;quinta:contra:0:0:0.3', 'estilos': 'arpegio3 / acido', 'camino': 'i–iv en frigio dominante: en Hijaz la cuarta suena más fuerte que la quinta', 'sugeridos': [{'estilo': 'arpegio3'}, {'estilo': 'acido'}]},
    {'nombre': 'Descenso cromático', 'seccion': 'Clásicos', 'escala': 'frigio', 'viaje': '0 -2', 'cada': 2, 'pads': 'septima', 'cromatico': True, 'voces': 'raiz:bajo:0:0;quinta:contra:0:0:1', 'estilos': 'arpegio3 / psytrance', 'camino': 'i m7 – ♭VI maj7, el bajo llega por semitono (idea de «LSD» de Hallucinogen)', 'sugeridos': [{'estilo': 'arpegio3'}, {'estilo': 'psytrance'}]},
    {'nombre': 'Pedal ♭VII–♭II (dos ácidos)', 'seccion': 'Clásicos', 'escala': 'frigio', 'viaje': '0 0 0 -1 0 0 0 1', 'cada': 1, 'pads': 'drone', 'voces': 'raiz:fijo:0:0;quinta:fijo:0:0', 'estilos': 'acido / acido', 'camino': 'el bajo anclado en la i con giros a la ♭VII y la ♭II; dos ácidos de largos distintos (16 y 12) y frase AAAB', 'sugeridos': [{'estilo': 'acido', 'largo': 16, 'operadores': 1.0, 'operador_frase': 4}, {'estilo': 'acido', 'largo': 12}]},
    {'nombre': 'Pad gateado', 'seccion': 'Clásicos', 'escala': 'frigio', 'viaje': '0 1 0 -1', 'cada': 2, 'pads': 'menor_add9', 'voces': 'raiz:fijo:0:0;quinta:contra:0:0:0', 'estilos': 'rolling goa / arpegio3', 'camino': 'i–♭II–i–♭vii con el pad cortado en ritmo (el «trance gate» clásico)', 'sugeridos': [{'estilo': 'rolling', 'caracter': 'goa'}, {'estilo': 'arpegio3'}], 'pads_sugeridos': {'pulso': 7, 'ritmo': 'euclides', 'golpe': 0.55}},
]


@dataclass
class Voz:
    papel: str = "raiz"
    sigue: str = "bajo"
    desfase: int = 0          # pasos: + llega tarde al cambio, − se adelanta
    contrario: bool = False
    extra: str = ""           # contracanto: «quieto ↔ melódico» (0..1); camino propio: «0 1 2@3» (grados@compases)

    @property
    def melodico(self):
        try:
            return max(0.0, min(1.0, float(self.extra)))
        except ValueError:
            return 0.0

    @property
    def camino(self):
        """Camino propio: (grados, compases por acorde)."""
        grados, _, cada = self.extra.partition("@")
        try:
            cada = max(1, min(16, int(cada or 1)))
        except ValueError:
            cada = 1
        return leer_viaje(grados), cada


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
    """«quinta:bajo:4:0;oncena:contra:0:0:0.5» → [Voz, Voz]. Lo inválido toma el valor de fábrica."""
    voces = []
    for trozo in str(texto or "").split(";")[:MAX_VOCES]:
        if not trozo.strip():
            voces.append(Voz())
            continue
        partes = (trozo.split(":") + ["", "", "", "", ""])[:5]
        papel = partes[0] if partes[0] in PAPELES else "raiz"
        sigue = partes[1] if partes[1] in SIGUE else "bajo"
        try:
            desfase = max(-32, min(32, int(partes[2] or 0)))
        except ValueError:
            desfase = 0
        extra = partes[4].strip()[:40]
        if sigue == "contra":
            extra = f"{Voz(extra=extra).melodico:g}"
        elif sigue == "propio":
            grados, cada = Voz(extra=extra).camino
            extra = f"{texto_viaje(grados)}@{cada}"
        else:
            extra = ""
        voces.append(Voz(papel, sigue, desfase, partes[3] in ("1", "true", "si"), extra))
    return voces


def texto_voces(voces):
    return ";".join(f"{v.papel}:{v.sigue}:{v.desfase}:{1 if v.contrario else 0}" + (f":{v.extra}" if v.extra else "") for v in voces)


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
        self.acercamiento = bool(musica.get("viaje_cromatico", False))
        self._anclas = {}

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

    def grado_voz(self, paso, origen, indice, tonalidad):
        """(grado, desde_la_tonica) de la voz `indice` en `paso`. Si `desde_la_tonica`, el grado es
        el ancla absoluta del contracanto (ya incluye su papel); si no, la raíz del acorde que le
        toca, y la voz le suma su papel."""
        v = self.voz(indice)
        relativo = paso - origen * 16 - v.desfase
        if v.sigue == "propio":
            grados, cada = v.camino
            return grados[(relativo // (cada * 16)) % len(grados)], False
        if v.sigue == "contra":
            return self._ancla(indice, relativo // self.largo, tonalidad), True
        return self.grado(paso, origen, v.sigue, v.desfase), False

    # --- Contracanto ---
    # Una ancla por acorde del bajo: una nota estable de ese acorde (raíz, tercera o quinta justa),
    # lo más cerca de la anterior. Quieto: premia quedarse en la nota común. Melódico: premia
    # moverse por paso. Siempre: movimiento contrario al bajo, no doblarlo, no alejarse de su
    # registro (vuelve hacia la nota de su papel) y, si hay otra voz en contracanto antes, no ir
    # en paralelo con ella ni doblarla.

    def _estables(self, raiz, tonalidad):
        ref = 48 + tonalidad.tonica
        base = tonalidad.nota(ref, raiz, "escala")
        return [raiz + f for f in (0, 2, 4) if f != 4 or (tonalidad.nota(ref, raiz + 4, "escala") - base) % 12 == 7]

    def _ancla(self, indice, k, tonalidad):
        if k < 0:
            k %= len(self.grados) * 64
        lista = self._anclas.setdefault(indice, [])
        if len(lista) > k:
            return lista[k]
        v = self.voz(indice)
        inicio = PAPELES[v.papel]
        otra = next((j for j in range(indice) if self.voz(j).sigue == "contra"), None)
        m = v.melodico
        while len(lista) <= k:
            n = len(lista)
            prev = lista[-1] if lista else inicio
            r = self.grados[n % len(self.grados)]
            r_ant = self.grados[(n - 1) % len(self.grados)] if n else r
            o, o_ant = (self._ancla(otra, n, tonalidad), self._ancla(otra, n - 1, tonalidad) if n else None) if otra is not None else (None, None)

            def costo(d):
                c = abs(d - prev) + 0.05 * (d - inicio) ** 2
                if d == prev:
                    c -= 1.5 * (1 - m)
                c += (2.5 if d == prev else -0.9 * (abs(d - prev) <= 2)) * m
                mov_b, mov = r - r_ant, d - prev
                if mov_b and mov and (mov_b > 0) == (mov > 0):
                    c += 1.2
                if (d - r) % 7 == 0:
                    c += 0.4
                if o is not None:
                    if o_ant is not None and (o - o_ant) and mov and ((o - o_ant) > 0) == (mov > 0):
                        c += 0.6
                    if (d - o) % 7 == 0:
                        c += 1.0
                return c

            candidatos = [d + 7 * octava for d in self._estables(r, tonalidad) for octava in (-2, -1, 0, 1, 2)]
            lista.append(min(candidatos, key=lambda d: (costo(d), abs(d - inicio))))
        return lista[k]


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
