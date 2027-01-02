"""Manda los parches a la FM-1 (Shrub) por NRPN, sin frenar el reloj.

El Estudio deja el parche y sigue; un hilo lo manda de a un parámetro con una pausa corta, y solo lo que cambió. El volumen baja
primero o sube al final, para que el cambio no salte. Lo que Yantra mueve por CC (curvas, LFO) manda sobre el parche; el nivel
(CC 7) es relativo: 100 es el volumen del parche, así que volver de un fundido no lo deja más fuerte.
"""
import logging
import re
import threading
import time

log = logging.getLogger("goa")
PAUSA, PAUSA_DIN = .0012, .0042
VOL, MACRO1 = 89, 272
# Las perillas de la máquina: pueden haberse movido a mano, así que van en todo cambio de parche.
PERILLAS = {VOL, 32, 33, 34, 38, 272, 273, 274, 275}
# Qué número mueve cada CC en Shrub (su mapa de fábrica).
CC = {5: 92, 16: 272, 17: 273, 18: 274, 19: 275, 20: 1, 21: 14, 22: 3, 23: 16, 24: 4, 25: 17, 26: 28, 27: 30, 28: 6, 29: 19, 30: 7, 31: 36, 70: 34, 71: 33, 72: 43, 73: 39, 74: 32, 75: 41,
      76: 55, 77: 60, 78: 42, 79: 35, 80: 38, 81: 47, 82: 49, 83: 50, 85: 51, 86: 202, 87: 207, 91: 133, 92: 99, 93: 109, 94: 117, 95: 173, 104: 98, 105: 116, 106: 130, 107: 131}


class SalidaShrub:
    def __init__(self, puertos, pausa=None):
        self.puertos, self.pausa, self.base = puertos, pausa, 0
        self.cond = threading.Condition()
        self.luego = []                 # [(cuándo, destino, lista, forzar)]
        self.puesto, self.ultimo = {}, {}     # por destino: lo que la máquina tiene, y el último parche pedido
        self.cola, self.vivo, self.hilo = {}, True, None
        self.volumen, self.nivel = {}, {}     # por destino: el volumen del parche, y el nivel de la pista (100 = ese mismo)

    def poner(self, lista, salida, canal, forzar=False, falta=0.0):
        """No espera nada: se puede llamar desde el pulso del reloj. Una lista vacía suelta la máquina."""
        if not salida:
            return
        with self.cond:
            dest, t = (salida, canal), time.monotonic() + falta
            if falta <= 0.002:                          # ahora (Play, un salto, el panel): lo preparado para después ya no vale
                self.luego = [x for x in self.luego if x[1] != dest or isinstance(x[2], int)]
            self.luego.append((t, dest, lista, forzar))
            self.luego.sort(key=lambda x: x[0])
            if self.hilo is None:
                self.hilo = threading.Thread(target=self._andar, name="fm1", daemon=True)
                self.hilo.start()
            self.cond.notify()

    def nivela(self, salida, canal, valor, falta=0.0):
        """El CC 7 de Yantra. Dice si se hizo cargo (hay un parche suyo puesto)."""
        dest = (salida, canal)
        if not self.ultimo.get(dest):
            return False
        with self.cond:
            self.luego.append((time.monotonic() + falta, dest, int(valor), False))
            self.luego.sort(key=lambda x: x[0])
            self.cond.notify()
        return True

    def _vol(self, dest):
        return max(0, min(16383, round(self.volumen.get(dest, 8192) * self.nivel.get(dest, 100) / 100)))

    def movio(self, salida, canal, cc):
        """Yantra movió ese CC: su valor gana al del parche que esté saliendo, y el próximo parche lo vuelve a mandar."""
        dest, n = (salida, canal), CC.get(cc)
        if n is not None and dest in self.ultimo:
            with self.cond:
                self.cola.get(dest, {}).pop(n, None)
                self.puesto.get(dest, {}).pop(n, None)

    def programa(self, salida, canal, falta=0.0):
        """Un cambio de preset borra lo puesto: si hay un parche de Yantra, vuelve entero."""
        dest = (salida, canal)
        if self.ultimo.get(dest):
            with self.cond:
                lista = self.ultimo[dest]
                pend = [x for x in self.luego if x[1] == dest and isinstance(x[2], list)]
                if pend:
                    lista = pend[-1][2]
            if lista:
                self.poner(lista, salida, canal, None, falta + .25)

    def olvidar(self):
        with self.cond:
            self.puesto.clear()
            self.ultimo.clear()

    def estado(self):
        with self.cond:
            return {"pendientes": sum(map(len, self.cola.values()))}

    def _entra(self, dest, lista, forzar):
        """Lo pendiente de ese destino pasa a ser lo que falta para llegar a `lista`. Dice si primero va el preset de base."""
        if isinstance(lista, int):                      # solo el nivel
            self.nivel[dest] = lista
            if self.ultimo.get(dest):
                self.cola.setdefault(dest, {})[VOL] = self._vol(dest)
            return False
        if not lista:
            self.ultimo[dest] = lista
            self.cola.pop(dest, None)
            return False
        if self.ultimo.get(dest) == lista and forzar is False:
            return False                                # el mismo (la vuelta del loop): no pisa lo que movió en vivo
        nuevo = dest not in self.puesto
        if forzar or forzar is None:
            self.puesto[dest] = {}
        puesto = self.puesto.setdefault(dest, {})
        quiero = dict((int(n), int(v)) for n, v in lista)
        self.nivel[dest] = quiero.pop(-1, self.nivel.get(dest, 100))
        vol = quiero.pop(VOL, None)
        falta = {n: v for n, v in quiero.items() if puesto.get(n) != v or n in PERILLAS}
        if vol is not None:
            self.volumen[dest] = vol
            vol = self._vol(dest)
            if vol < puesto.get(VOL, 16383):
                falta = {VOL: vol, **falta}
            else:
                falta[VOL] = vol
        self.ultimo[dest] = lista
        self.cola[dest] = falta
        return bool(self.base and (nuevo or forzar))

    def _andar(self):
        while True:
            with self.cond:
                base = None
                while self.vivo:
                    ya = time.monotonic()
                    while self.luego and self.luego[0][0] <= ya:
                        _, dest, lista, forzar = self.luego.pop(0)
                        if self._entra(dest, lista, forzar):
                            base = dest
                    self.cola = {d: c for d, c in self.cola.items() if c}
                    if self.cola or base:
                        break
                    self.cond.wait(max(.0005, self.luego[0][0] - ya) if self.luego else None)
                if not self.vivo:
                    return
                if base is None:
                    dest = next(iter(self.cola))
                    n = next(iter(self.cola[dest]))
                    v = self.cola[dest].pop(n)
                    self.puesto.setdefault(dest, {})[n] = v
            try:
                if base is not None:
                    self.puertos._mandar(base[0], "program_change", base[1], self.base - 1, 0)
                    time.sleep(.25)
                    continue
                for cc, x in ((99, n >> 7), (98, n & 127), (6, v >> 7), (38, v & 127)):
                    self.puertos._mandar(dest[0], "control_change", dest[1], cc, x)
            except Exception as e:  # noqa: BLE001 — la máquina desconectada no puede tumbar el hilo
                log.warning("FM-1: %s", e)
                self.olvidar()
                self.cola = {}
            time.sleep(self.pausa if self.pausa is not None else PAUSA_DIN if re.search(r"ch345|dongle", dest[0], re.I) else PAUSA)

    def cerrar(self):
        with self.cond:
            self.vivo = False
            self.cond.notify()
