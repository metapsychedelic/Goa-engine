"""La TD-3 (Behringer) como máquina: lo que hay que cuidar para que toque bien lo que le manda Yantra.

Medido con su firmware oficial 1.3.7 corriendo en un emulador (30-12-2026), no en la máquina del usuario:
- El acento es la fuerza: sobre 96 acentúa, sin término medio. Sale 80 o 127.
- Desliza si la nota nueva llega con la anterior sonando (Multi-Trigger apagado, prioridad «Last»).
- Si no se pisan, pide 22 ms de silencio: con menos, la nota nueva ataca tarde. Aquí termina 2 pulsos antes.
- En su propio secuenciador cada nota suena media semicorchea (3 de 6 pulsos), y una larga corta a la mitad de su
  última semicorchea. Con «corta», lo que llega de Yantra termina igual: es de donde sale su ataque.
- Solo toca de la nota 24 a la 72; las demás las ignora: se llevan por octavas.
- La misma nota encima de sí misma no vuelve a atacar, y hay que soltarla tantas veces como se apretó.
- Sin filtro ni patches por MIDI (la TD-3 normal).

Con `[td3] activo = false` (de fábrica) nada de esto actúa.
"""

NORMAL, ACENTO = 80, 127
GRAVE, AGUDA = 24, 72
PULSOS_PASO, SILENCIO, MEDIA = 6, 2, 3
CABEZA = (0xF0, 0x00, 0x20, 0x32, 0x00, 0x01, 0x0A)

_clave = None            # (salida, canal 0-15) o None
_desde = 110             # fuerza de Yantra desde la que es acento
_corta = True            # las notas terminan a media semicorchea, como en su secuenciador


def configurar(cfg):
    global _clave, _desde, _corta
    t = cfg.get("td3") or {}
    _clave = (t["salida"], int(t.get("canal", 1)) - 1) if t.get("activo") and t.get("salida") else None
    _desde = int(t.get("acento_desde", 110))
    _corta = bool(t.get("corta", True))


def es(salida, canal):
    return _clave is not None and _clave == (salida, canal)


def fin(salida, canal, inicio, termina):
    """Cuándo se suelta una nota. La que llega justo hasta la semicorchea siguiente termina un poco antes, para que la
    próxima ataque a tiempo; la que se pasa (un slide) queda igual."""
    if not es(salida, canal):
        return termina
    if _corta:
        pasa = (termina - inicio) % PULSOS_PASO or PULSOS_PASO
        if pasa > MEDIA:
            termina -= pasa - MEDIA
    sobra = {0: SILENCIO, PULSOS_PASO - 1: SILENCIO - 1}.get(termina % PULSOS_PASO, 0)
    return max(inicio + 1, termina - sobra)


def en_rango(nota):
    while nota < GRAVE:
        nota += 12
    while nota > AGUDA:
        nota -= 12
    return nota


class Adaptador:
    """El último paso antes del cable: fuerza, rango y notas repetidas de lo que va a la TD-3."""

    def __init__(self):
        self.suenan = {}     # nota pedida -> nota que salió
        self.cuantas = {}    # nota que salió -> cuántas la sostienen
        self.clave = None

    def traducir(self, salida, tipo, canal, a, b):
        if not es(salida, canal):
            if self.clave == (salida, canal) and tipo in ("note_on", "note_off") and a in self.suenan:
                return self._off(a)         # se apagó el modo con una nota sonando
            return [(tipo, a, b)]
        self.clave = (salida, canal)
        if tipo == "note_on" and b > 0:
            sale = self._off(a) if a in self.suenan else []
            n = en_rango(a)
            self.suenan[a] = n
            self.cuantas[n] = self.cuantas.get(n, 0) + 1
            if self.cuantas[n] == 1:        # si ya suena, sigue ligada
                sale.append(("note_on", n, ACENTO if b >= _desde else NORMAL))
            return sale
        if tipo in ("note_on", "note_off"):
            return self._off(a)
        return [(tipo, a, b)] if tipo == "pitchwheel" or tipo == "control_change" and a in (120, 123) else []

    def _off(self, a):
        n = self.suenan.pop(a, None)
        if n is None:
            return []
        self.cuantas[n] -= 1
        if self.cuantas[n]:
            return []
        del self.cuantas[n]
        return [("note_off", n, 0)]

    def olvidar(self):
        self.suenan, self.cuantas = {}, {}


def ajustes(canal):
    """Los mensajes que dejan la TD-3 lista (quedan guardados en ella): canal, prioridad Last, sin Multi-Trigger,
    acento sobre 96, sin transponer y con su propio reloj, para que no arranque sus patrones con el Play."""
    c = max(0, min(15, int(canal) - 1))
    return [CABEZA + tuple(x) + (0xF7,) for x in ((0x0E, 0x00, c, c), (0x0F, 0x0C), (0x12, 0x02), (0x14, 0x00), (0x1C, 0x60), (0x1B, 0x00))]
