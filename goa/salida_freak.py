"""Manda los parches a la MicroFreak por USB, sin frenar el reloj.

El Estudio deja aquí listas [[número, valor], …] y sigue. Un hilo las manda de a una, con una pausa corta: en ráfaga
la máquina pierde mensajes. Si un parámetro cambia de nuevo antes de salir, sale solo el último valor. Lo que ya está
puesto no se repite, y un parche completo se repasa una vez, por si algo se perdió.

Dos vías (librería › ajustes): «sysex» (todo, con la matriz; hace falta el USB) y «cc» (de respaldo: los parámetros
que tienen CC, por la salida y canal de la pista; la matriz no se mueve).
"""
import logging
import threading
import time
from collections import OrderedDict

import mido

from . import microfreak

log = logging.getLogger("goa")
PAUSA = 0.004
MUCHOS = 20               # desde cuántos parámetros juntos se considera un parche completo


class SalidaFreak:
    def __init__(self, puertos, pausa=PAUSA):
        self.puertos, self.pausa = puertos, pausa
        self.via = "sysex"
        self.cola, self.puesto = OrderedDict(), {}
        self.cond = threading.Condition()
        self.seq, self.puerto, self.nombre = 0, None, None
        self.donde = None               # (salida, canal) de la pista, para la vía CC
        self.error, self.avisado, self.vivo = "", False, True
        self.hilo = None
        self.luego = []                 # [(cuándo, lista, salida, canal, forzar)]: lo que el motor preparó con ventaja

    def _partir(self):
        if self.hilo is None:
            self.hilo = threading.Thread(target=self._andar, name="microfreak", daemon=True)
            self.hilo.start()

    def poner(self, lista, salida="", canal=0, forzar=False, falta=0.0):
        """No espera nada: se puede llamar desde el pulso del reloj. `falta`: en cuántos segundos tiene que salir."""
        with self.cond:
            t = time.monotonic() + falta
            if len(lista) >= MUCHOS and falta <= 0:        # un parche entero ahora (Play, un salto): lo preparado ya no vale
                self.luego.clear()
            if falta > 0.002:
                self.luego.append((t, lista, salida, canal, forzar))
                self.luego.sort(key=lambda x: x[0])
                self._partir()
                self.cond.notify()
                return
            self._encolar(lista, salida, canal, forzar)

    def _encolar(self, lista, salida, canal, forzar):
        if (salida, canal) != self.donde and salida:
            self.donde = (salida, canal)
            if self.via == "cc":
                self.puesto.clear()
        if forzar:
            self.puesto.clear()
        repaso = len(lista) >= MUCHOS
        for n, v in lista:
            n, v = int(n), int(v)
            self.cola.pop(n, None)
            if forzar or self.puesto.get(n) != v:
                self.cola[n] = (v, 1 if repaso else 0)
        if self.cola:
            self._partir()
            self.cond.notify()

    def olvidar(self):
        """La próxima carga va entera (moviste perillas en la máquina, cambiaste de preset o de vía)."""
        with self.cond:
            self.puesto.clear()

    def cambiar_via(self, via):
        with self.cond:
            self.via = via if via in microfreak.VIAS else "sysex"
            self.puesto.clear()

    def estado(self):
        with self.cond:
            return {"via": self.via, "conectada": bool(self.nombre) or self.via == "cc", "puerto": self.nombre or "", "pendientes": len(self.cola), "error": self.error}

    def _abrir(self):
        """El puerto USB de la MicroFreak: el que ya tenga abierto Yantra o uno propio."""
        clave = self.puertos.ruteo.microfreak
        ya = self.puertos.abiertos.get(clave)
        if ya is not None:
            if self.puerto is not None and self.puerto is not ya:
                self._cerrar()
            self.nombre = ya.name
            return ya, self.puertos.envio(clave)
        if self.puerto is not None and self.nombre in self.puertos.disponibles:
            return self.puerto, self.cond_nula
        self._cerrar()
        nombre = next((n for n in self.puertos.disponibles if clave.lower() in n.lower()), None)
        if not nombre:
            raise OSError(f"No encuentro la MicroFreak por USB («{clave}»)")
        self.puerto, self.nombre = mido.open_output(nombre), nombre
        self.puesto.clear()
        return self.puerto, self.cond_nula

    cond_nula = threading.Lock()

    def _cerrar(self):
        if self.puerto is not None:
            try:
                self.puerto.close()
            except Exception:  # noqa: BLE001 — ya estaba desconectada
                pass
        self.puerto, self.nombre = None, None

    def _andar(self):
        while self.vivo:
            with self.cond:
                while self.vivo:
                    ya = time.monotonic()
                    while self.luego and self.luego[0][0] <= ya:
                        self._encolar(*self.luego.pop(0)[1:])
                    if self.cola:
                        break
                    self.cond.wait(max(0.0005, self.luego[0][0] - ya) if self.luego else None)
                if not self.vivo:
                    return
                n, (v, repasos) = self.cola.popitem(last=False)
                via, donde = self.via, self.donde
            try:
                self._mandar(n, v, via, donde)
                self.error, self.avisado = "", False
            except Exception as e:  # noqa: BLE001 — la máquina desconectada no puede tumbar el hilo
                self.error = str(e)
                if not self.avisado:
                    self.avisado = True
                    log.warning("MicroFreak: %s", e)
                self._cerrar()
                with self.cond:
                    self.cola.clear()
                    self.puesto.clear()
                continue
            with self.cond:
                self.puesto[n] = v
                if repasos and n not in self.cola:
                    self.cola[n] = (v, repasos - 1)      # al final de la cola: la segunda pasada
            time.sleep(self.pausa)

    def _mandar(self, n, v, via, donde):
        if via == "cc":
            cc = microfreak.como_cc(n, v)
            if cc and donde:
                self.puertos.enviar(donde[0], "control_change", donde[1], cc[0], cc[1])
            return
        self.seq = (self.seq + 1) & 0x7F
        if hasattr(self.puertos, "pedir_freak"):          # los puertos los tiene el mensajero (goa/mensajero.py)
            clave = self.puertos.ruteo.microfreak
            if clave not in self.puertos.abiertos:
                self.nombre = None
                self.puertos.pedir_freak()
            if not self.puertos.sysex(clave, [0xF0, *microfreak.sysex(n, v, self.seq), 0xF7]):
                raise OSError(f"No encuentro la MicroFreak por USB («{clave}»)")
            self.nombre = self.puertos.abiertos.get(clave) or ""
            return
        puerto, candado = self._abrir()
        with candado:
            puerto.send(mido.Message("sysex", data=microfreak.sysex(n, v, self.seq)))

    def cerrar(self):
        with self.cond:
            self.vivo = False
            self.cond.notify()
        self._cerrar()
