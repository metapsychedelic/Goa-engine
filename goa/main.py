"""Punto de entrada: abre los puertos MIDI, conecta la Circuit con el motor y sirve la app."""

import argparse
import faulthandler
import gc
import os
import re
import logging
import signal
import sys
import threading
import time

import mido

from .config import ConfigError, cargar, entrada_puerto, salidas
from .salida_freak import SalidaFreak
from .salida_shrub import SalidaShrub
from .ruteo import Ruteo, salidas_ruteadas
from .control import Control
from .teclado import Teclado
from .stomp import Stomp
from .motor import Motor
from .web import Contexto, crear_servidor
from . import calculo, datos_beta, mensajero, microfreak, shrub_modulo, td3, tiempos
from . import patches_circuit

CIERRE_MAXIMO = 8   # segundos para cerrarse ordenado después de SIGTERM (ver al_terminar)

log = logging.getLogger("goa")


def es_propio(nombre):
    """Puertos que crea el propio motor (cada salida abierta con rtmidi aparece como
    «RtMidiOut Client») o el sistema (Midi Through). Escuchar uno de esos es escucharse
    a sí mismo: lo que el motor manda vuelve a entrar y se realimenta sin fin (así se
    colgó la Pi en la 0.65 con el teclado apuntando a «RtMidiOut Client #1»)."""
    n = nombre.lower()
    return "rtmidi" in n or "midi through" in n


def sin_propios(nombres):
    return [n for n in nombres if not es_propio(n)]


def buscar_puerto(nombres, parte):
    """El puerto cuyo nombre contiene `parte`. Con dos aparatos iguales (dos dongles
    CH345, por ejemplo) «CH345 #2» elige el segundo, en el orden en que los ve el sistema."""
    m = re.fullmatch(r"(.*?)\s*#(\d+)", parte.strip())
    cual = int(m.group(2)) if m else 1
    parte = (m.group(1) if m else parte).lower()
    if es_propio(parte):
        return None
    hallados = [n for n in sin_propios(nombres) if parte in n.lower()]
    return hallados[cual - 1] if 0 < cual <= len(hallados) else None


def _sin_reloj(entrada):
    """El teclado y el controlador no necesitan reloj: que el driver lo descarte antes de
    llegar a Python. La MicroFreak, sincronizada, manda su reloj por USB todo el rato
    (24 por negra): cada uno despertaba un hilo de Python que competía con el del reloj."""
    try:
        entrada._rt.ignore_types(True, True, True)   # sysex, reloj, active sensing
    except AttributeError:
        pass


TRANSPORTE = ("clock", "start", "stop", "continue", "songpos")


class Puertos:
    """Salidas MIDI buscadas por parte del nombre, con reconexión."""

    def __init__(self, salidas, ruteo=None):
        self.salidas = sorted(set(salidas))
        self.ruteo = ruteo or Ruteo()
        self.abiertos = {}
        # Mandar a un puerto puede pasar desde varios hilos (el reloj reenviado y el eco de
        # las perillas van sin el candado del motor): un candado chico por puerto, así lo
        # que se manda a la MicroFreak por USB nunca hace esperar al reloj de la cadena.
        self.envios = {}
        self.circuit = patches_circuit.Adaptador()   # filtro, fuerza y octava según el patch de la Circuit
        self.td3 = td3.Adaptador()                   # acento, rango y notas repetidas de la TD-3 (goa/td3.py)
        self.envios_candado = threading.Lock()
        self.avisados = set()
        self.disponibles = []
        self.freak = SalidaFreak(self)               # los parches de la MicroFreak (goa/microfreak.py)
        self.fm1 = SalidaShrub(self)                 # los de la FM-1 (goa/shrub_modulo.py)

    def envio(self, clave):
        candado = self.envios.get(clave)
        if candado is None:
            with self.envios_candado:
                candado = self.envios.setdefault(clave, threading.Lock())
        return candado

    def cambiar_salidas(self, salidas):
        """Con cada cambio de la app. Si las salidas son las mismas no hace nada; si no,
        usa la última lista de puertos (pedirle la lista al sistema tarda y esto va con el
        candado del motor: el reloj esperaba). Una salida nueva que no estaba se abre en
        la próxima revisión, a los 2 segundos."""
        nuevas = sorted(set(salidas))
        if nuevas == self.salidas:
            return
        for clave in list(self.abiertos):
            if clave not in nuevas:
                with self.envio(clave):
                    self.abiertos.pop(clave).close()
        self.salidas = nuevas
        self.revisar(self.disponibles)

    def revisar(self, disponibles=None):
        """Abre las salidas que faltan y cierra las desconectadas. `disponibles`: la lista
        de puertos ya pedida al sistema (fuera del candado); sin ella la pide."""
        self.disponibles = sin_propios(mido.get_output_names()) if disponibles is None else disponibles
        for clave in self.salidas:
            puerto = self.abiertos.get(clave)
            if puerto is not None and puerto.name not in self.disponibles:
                log.warning("Se desconectó la salida %r", clave)
                with self.envio(clave):
                    puerto.close()
                    del self.abiertos[clave]
            if clave not in self.abiertos:
                nombre = buscar_puerto(self.disponibles, clave)
                if nombre:
                    try:
                        self.abiertos[clave] = mido.open_output(nombre)
                    except OSError as e:
                        log.warning("No pude abrir %s: %s", nombre, e)
                        continue
                    self.avisados.discard(clave)
                    log.info("Salida %r conectada: %s", clave, nombre)
                elif clave not in self.avisados:
                    self.avisados.add(clave)
                    log.warning("No encuentro la salida %r. Revisa el cable o corre goa-ports.", clave)

    def enviar(self, clave, tipo, canal, nota, velocidad):
        if tipo == "freak":                 # una lista de parámetros: los manda su propio hilo
            self.freak.poner(nota, clave, canal, bool(velocidad), self.falta())
            return
        if tipo == "shrub":
            self.fm1.poner(nota, clave, canal, bool(velocidad), self.falta())
            return
        if tipo == "control_change":
            if nota == 7 and self.fm1.nivela(clave, canal, velocidad, self.falta()):
                return
            self.fm1.movio(clave, canal, nota)
        elif tipo == "program_change":
            self.fm1.programa(clave, canal, self.falta())
        for t, n, v in self.circuit.traducir(clave, tipo, canal, nota, velocidad):
            for tipo, nota, velocidad in self.td3.traducir(clave, t, canal, n, v):
                self._mandar(clave, tipo, canal, nota, velocidad)

    def falta(self):
        """Cuánto falta (s) para que suene lo que se está preparando. Aquí nada: sale ya."""
        return 0.0

    def sysex(self, clave, mensaje):
        """Un mensaje de sistema completo (F0 … F7). Dice si esa salida está conectada."""
        puerto = self.abiertos.get(clave)
        if puerto is None:
            return False
        with self.envio(clave):
            puerto.send(mido.Message("sysex", data=mensaje[1:-1]))
        return True

    def _mandar(self, clave, tipo, canal, nota, velocidad):
        clave = self.ruteo.destino(clave, canal)
        puerto = self.abiertos.get(clave)
        if puerto is None:
            return
        try:
            if tipo == "program_change":
                msg = mido.Message("program_change", channel=canal, program=nota)
            elif tipo == "control_change":
                msg = mido.Message("control_change", channel=canal, control=nota, value=velocidad)
            elif tipo == "pitchwheel":
                msg = mido.Message("pitchwheel", channel=canal, pitch=nota)
            else:
                msg = mido.Message(tipo, channel=canal, note=nota, velocity=velocidad)
            with self.envio(clave):
                puerto.send(msg)
        except (OSError, ValueError) as e:
            log.warning("Error enviando a %r: %s", clave, e)

    def reenviar(self, clave, msg):
        canal = getattr(msg, "channel", None)
        clave = self.ruteo.destino_sin_canal(clave) if canal is None else self.ruteo.destino(clave, canal)
        puerto = self.abiertos.get(clave)
        if puerto is None:
            return
        try:
            with self.envio(clave):
                puerto.send(msg)
        except (OSError, ValueError) as e:
            log.warning("Error reenviando a %r: %s", clave, e)

    def panico(self):
        """All Notes Off en los 16 canales de cada salida abierta."""
        self.td3.olvidar()
        for clave, puerto in list(self.abiertos.items()):
            for canal in range(16):
                try:
                    with self.envio(clave):
                        puerto.send(mido.Message("control_change", channel=canal, control=123, value=0))
                except (OSError, ValueError):
                    pass

    def cerrar(self):
        self.freak.cerrar()
        self.fm1.cerrar()
        for p in self.abiertos.values():
            p.close()


class _Entrada:
    """La Circuit, abierta por el mensajero."""

    def __init__(self, enlace, nombre):
        self.enlace, self.name = enlace, nombre
        if not enlace.abrir_entrada(nombre):
            raise OSError("no abrió")

    def close(self):
        self.enlace.abrir_entrada(None)


class PuertosAparte(Puertos):
    """Las salidas las abre y las usa el mensajero (goa/mensajero.py), en su propio proceso."""

    def __init__(self, salidas, ruteo, enlace):
        self.enlace, self.thru = enlace, None
        self.usa_freak = False
        self.del_tema = lambda: []        # las salidas de las pistas del tema abierto (aunque en vivo no se usen)
        super().__init__(salidas, ruteo)

    @property
    def abiertos(self):
        return self.enlace.abiertos if self.enlace is not None else {}

    @abiertos.setter
    def abiertos(self, _):
        pass

    def cambiar_salidas(self, salidas):
        nuevas = sorted(set(salidas))
        if nuevas != self.salidas:
            self.salidas = nuevas
            self.enlace.salidas(self._quiero(), esperar=False)
        self.poner_thru()

    def _quiero(self):
        suya = [self.ruteo.microfreak] if self.usa_freak else []
        return {clave: buscar_puerto(self.disponibles, clave) for clave in sorted({*self.salidas, *self.del_tema(), *suya})}

    def falta(self):
        """El motor va adelantado: un parche espera en su hilo a que llegue el pulso para el que se preparó."""
        e = self.enlace
        if e.pulso is None or threading.get_ident() != e.hilo:
            return 0.0
        d = e.donde()
        return max(0.0, d[1] + (e.pulso - d[0]) * d[2] - time.monotonic()) if d else 0.0

    def pedir_freak(self):
        """El USB de la MicroFreak, aunque ninguna pista salga por ahí (sus notas pueden ir por el dongle)."""
        self.usa_freak = True
        self.revisar(self.disponibles or None)

    def revisar(self, disponibles=None):
        self.disponibles = sin_propios(mido.get_output_names()) if disponibles is None else disponibles
        quiero, antes = self._quiero(), dict(self.abiertos)
        if {c: n for c, n in quiero.items() if n} != antes:
            self.enlace.salidas(quiero)
            for c, n in self.abiertos.items():
                if antes.get(c) != n:
                    self.avisados.discard(c)
                    log.info("Salida %r conectada: %s", c, n)
        for c in quiero:
            if c not in self.abiertos and c not in self.avisados:
                self.avisados.add(c)
                log.warning("No encuentro la salida %r. Revisa el cable o corre goa-ports.", c)
        self.poner_thru()
        self.enlace.pon("ajuste", tiempos.leer())

    def poner_thru(self):
        """Lo de la Circuit que sigue a la cadena (reloj, notas, CC): lo reenvía el mensajero, sin pasar por aquí."""
        if self.thru is None:
            return
        th, disparo = self.thru()
        r = self.ruteo
        self.enlace.pon("thru", {"activo": bool(th["activo"]), "reloj": bool(th["reloj"]), "sin_canal": r.destino_sin_canal(th["salida"]),
                                 "canales": [r.destino(th["salida"], c) for c in range(16)], "disparo": sorted(disparo)})

    def _mandar(self, clave, tipo, canal, nota, velocidad):
        clave = self.ruteo.destino(clave, canal)
        if clave in self.abiertos:
            self.enlace.manda(clave, mensajero.a_bytes(tipo, canal, int(nota), int(velocidad or 0)))

    def reenviar(self, clave, msg):
        canal = getattr(msg, "channel", None)
        clave = self.ruteo.destino_sin_canal(clave) if canal is None else self.ruteo.destino(clave, canal)
        self.enlace.manda(clave, tuple(msg.bytes()))

    def sysex(self, clave, mensaje):
        if clave not in self.abiertos:
            return False
        self.enlace.manda(clave, tuple(mensaje))
        return True

    def panico(self):
        self.td3.olvidar()
        for clave in list(self.abiertos):
            for canal in range(16):
                self.enlace.manda(clave, (0xB0 | canal, 123, 0))

    def cerrar(self):
        self.freak.cerrar()
        self.fm1.cerrar()
        self.enlace.cerrar()


def cargar_seguro(ruta):
    """La configuración del usuario; si está dañada (un corte de luz, una tarjeta con
    problemas), la última buena (`.respaldo`), y si tampoco, la de ejemplo. Así el
    motor arranca igual y no queda reiniciándose cada 2 segundos."""
    try:
        if os.path.getsize(ruta) == 0:
            raise ValueError("el archivo quedó vacío")
        return cargar(ruta)
    except (ConfigError, OSError, ValueError) as e:
        log.error("No pude leer %s: %s", ruta, e)
    for otra in (ruta + ".respaldo", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.ejemplo.toml")):
        try:
            if os.path.exists(otra) and os.path.getsize(otra) == 0:
                raise ValueError("el archivo está vacío")
            config = cargar(otra)
        except (ConfigError, OSError, ValueError) as e:
            log.error("Tampoco pude leer %s: %s", otra, e)
            continue
        log.warning("Arranco con %s. Tu configuración dañada queda como %s.dañada", otra, ruta)
        try:
            if os.path.exists(ruta):
                os.replace(ruta, ruta + ".dañada")
        except OSError:
            pass
        return config
    raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description="Motor generativo Goa")
    parser.add_argument("--config", required=True, help="ruta al archivo config.toml")
    parser.add_argument("--debug", action="store_true", help="registra cada nota")
    args = parser.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")

    args.config = datos_beta.separar(args.config)     # la beta tiene sus propios proyectos
    config = cargar_seguro(args.config)
    # Python reparte su intérprete entre hilos cada 5 ms: mientras la app arma o guarda
    # una configuración, el pulso del reloj podía esperar eso. Con 0,5 ms el hilo del
    # MIDI entra casi de inmediato (la MC-101 seguía el tempo con ese tironeo).
    sys.setswitchinterval(0.0005)

    tiempos.ubicar(os.path.dirname(os.path.abspath(args.config)))
    aparte = os.environ.get("GOA_MENSAJERO") != "0"      # 0: todo en un proceso, como antes de 0.283
    falso = tuple(x for x in os.environ.get("GOA_MENSAJERO_FALSO", "").split("|") if x)
    enlace = mensajero.Enlace(lambda b, n: al_recibir(mido.Message.from_bytes(b), n), falso) if aparte else None
    puertos = PuertosAparte(salidas(config), Ruteo(config), enlace) if aparte else Puertos(salidas(config), Ruteo(config))
    candado = threading.RLock()
    td3.configurar(config)

    def enviar(salida, tipo, canal, nota, velocidad):
        if args.debug and tipo == "note_on":
            log.debug("%s canal %d nota %d vel %d", salida, canal + 1, nota, velocidad)
        puertos.enviar(salida, tipo, canal, nota, velocidad)

    motor = Motor(config, enviar)
    log.info("Secuencias: %s", ", ".join(f"{s.nombre} -> {s.salida} canal {s.canal + 1}" for s in motor.secuencias))

    ctx = Contexto(motor, puertos, candado, args.config, config)
    ctx.enlace = enlace
    if falso:
        import importlib
        listar = importlib.import_module(falso[0]).NOMBRES
        mido.get_output_names, mido.get_input_names = (lambda: list(listar[1])), (lambda: list(listar[0]))
    if aparte:
        motor.reloj_aparte = True
        motor.t_pulso_de = lambda: enlace.T
        puertos.thru = lambda: (ctx.config["thru"], motor.canales_disparo)
        puertos.del_tema = lambda: salidas_ruteadas(ctx.config, sorted({p["salida"] for e in (ctx.estudio, ctx.vivo) if e is not None
                                                                        for p in (e.arreglo or {}).get("pistas", []) if p.get("salida") not in (None, "", "DAC")}))

        def donde():
            """El último pulso que se oyó de la Circuit: (cuál, cuándo, cuánto dura uno)."""
            if motor.corriendo and motor.relojes and enlace.T:
                return motor.relojes_n, motor.relojes[-1], enlace.T
            return None
        enlace.donde = donde
    try:
        puertos.freak.cambiar_via(microfreak.libreria()["ajustes"]["via"])
    except Exception:  # noqa: BLE001 — sin la librería de parches el motor arranca igual
        log.exception("No pude leer la librería de parches de la MicroFreak")
    try:
        puertos.fm1.base = shrub_modulo.libreria()["ajustes"]["base"]
    except Exception:  # noqa: BLE001
        log.exception("No pude leer la librería de parches de la FM-1")
    servidor = None
    try:
        servidor = crear_servidor(ctx, config["app"]["puerto"])
    except OSError as e:
        log.error("No pude abrir la app web: %s", e)
    calculo.calentar()     # generar y mutar van en procesos aparte: no frenan el reloj

    errores = set()
    control = Control(ctx, config["app"]["puerto"])
    ctx.control = control
    teclado = Teclado(ctx)
    ctx.teclado = teclado
    # El pedal Zoom (Stomp): sigue la sección «stomp» de lo que suena (app, escenas, partes).
    def pedal():
        base = (motor.base or {}).get("stomp")
        suyo = ctx.estudio.pedal() or ctx.vivo.pedal()       # el tema que suena manda sobre el modo de siempre
        return dict(base or {}, activo=True, **suyo) if suyo else base

    stomp = Stomp(pedal)
    ctx.stomp = stomp
    RELOJ_STOMP = ("clock", "start", "stop", "continue")

    def cc_al_estudio(puerto, msg):
        """Las perillas de cualquier máquina, para el Estudio: monitor, MIDI learn y grabar
        automatización. Solo con el Modo Estudio prendido."""
        if msg.type in ("program_change", "control_change") and patches_circuit.es_circuit(puerto):
            valor = msg.program if msg.type == "program_change" else msg.control
            with candado:     # cambiaste el patch o la macro del filtro en la propia Circuit
                puertos.circuit.ver(msg.type, msg.channel, valor, getattr(msg, "value", 0))
        if msg.type != "control_change":
            return
        try:
            with candado:
                if ctx.estudio.activo:
                    ctx.estudio.recibir(puerto or "", msg.channel + 1, msg.control, msg.value, motor._enviar_crudo)
        except Exception:  # noqa: BLE001
            log.exception("Error con un CC para el Estudio")

    extras = {}   # entradas abiertas solo para el Estudio (MC-101, FM-1, nanoKONTROL2…)

    def revisar_extras(disponibles, ya):
        with candado:
            quiero = ctx.estudio.activo
        for nombre in list(extras):
            if not quiero or nombre not in disponibles or nombre == ya:
                extras.pop(nombre).close()
        if not quiero:
            return
        for nombre in disponibles:
            if nombre == ya or nombre in extras:
                continue
            try:
                abierta = mido.open_input(nombre, callback=lambda m, n=nombre: cc_al_estudio(n, m))
            except OSError as e:
                log.warning("No pude abrir %s para el Estudio: %s", nombre, e)
                continue
            _sin_reloj(abierta)
            extras[nombre] = abierta
            log.info("Estudio escucha las perillas de %s", nombre)

    def al_recibir(msg, n=None):
        try:
            procesar(msg, n)
        except Exception as e:  # noqa: BLE001
            # Un error en un paso no debe dejar el motor sordo: se anota (una vez por
            # tipo de error) y el siguiente pulso sigue normal.
            clave = f"{type(e).__name__}: {e}"
            if clave not in errores:
                errores.add(clave)
                log.exception("Error procesando %s (el motor sigue)", msg.type)

    def procesar(msg, n=None):
        t = msg.type
        thru = ctx.config["thru"]
        if n is None and thru["activo"] and t != "sysex" and getattr(msg, "channel", None) not in motor.canales_disparo \
                and (thru["reloj"] or t not in TRANSPORTE):
            # Pasa todo lo de la Circuit (reloj, notas, CC) a la cadena MIDI, menos los
            # canales de las notas largas: esas notas son solo para la Pi. Va antes y sin
            # el candado del motor: si la app está aplicando un cambio, el reloj de las
            # máquinas de la cadena (la MC-101 y su looper) no espera.
            puertos.reenviar(thru["salida"], msg)
        if t in ("control_change", "program_change"):
            cc_al_estudio(ctx.entrada, msg)
        if t in RELOJ_STOMP and stomp.salida is not None and ctx.config["stomp"]["reloj"]:
            stomp.reloj(msg)   # los delays y LFOs del pedal a tempo (sin el candado, como el thru)
        with candado:
            if t == "clock" and n is not None:
                motor.relojes.append(time.monotonic())
                motor.relojes_n = n
                mensajero.avanzar(motor, n, enlace)
            elif t == "clock":
                motor.reloj()
            elif t == "note_on" and msg.velocity > 0:
                motor.nota_on(msg.channel, msg.note, msg.velocity)
            elif t == "note_off" or t == "note_on":
                motor.nota_off(msg.channel, msg.note)
            elif t == "start":
                motor.start()
                if n is not None:
                    mensajero.avanzar(motor, -1, enlace)     # los primeros pulsos quedan listos antes del uno
            elif t == "stop":
                motor.stop()
            elif t == "continue":
                motor.continuar()

    def revisar_entrada(abierta, disponibles, nombre_entrada, seccion, receptor, que):
        """Una entrada aparte de la de la Circuit (el nanoKONTROL2, el teclado de la
        MicroFreak), abierta mientras su sección esté activa, con reconexión."""
        with candado:
            c = ctx.config[seccion]
            quiero = c["puerto"] if c["activo"] else None
        if quiero and nombre_entrada.lower() in quiero.lower():
            quiero = None  # el mismo puerto que la Circuit: no se abre dos veces
        if abierta is not None and (quiero is None or abierta.name not in disponibles
                                    or quiero.lower() not in abierta.name.lower()):
            log.info("%s desconectado: %s", que, abierta.name)
            abierta.close()
            abierta = None
            receptor.conectado = None
        if abierta is None and quiero:
            nombre = buscar_puerto(disponibles, quiero)
            if nombre:
                try:
                    abierta = mido.open_input(nombre, callback=receptor.recibir)
                except OSError as e:
                    log.warning("No pude abrir %s: %s", nombre, e)
                else:
                    _sin_reloj(abierta)
                    receptor.conectado = nombre
                    log.info("%s conectado: %s", que, nombre)
        return abierta

    entrada = None
    entrada_control = None
    entrada_teclado = None
    terminar = threading.Event()

    def al_terminar(*_):
        """Pide cerrar ordenado (notas apagadas, puertos cerrados, config guardada). Red de
        seguridad: si en CIERRE_MAXIMO segundos el proceso sigue vivo (un candado trabado o
        un puerto USB que no cierra), deja en el log dónde quedó cada hilo y sale a la fuerza;
        systemd lo vuelve a levantar. Antes, una actualización podía dejar el motor viejo
        corriendo para siempre y el nuevo nunca arrancaba."""
        if terminar.is_set():
            return
        terminar.set()

        def forzar():
            log.error("El motor no terminó de cerrarse en %d s: dónde quedó cada hilo:", CIERRE_MAXIMO)
            try:
                faulthandler.dump_traceback(file=sys.stderr, all_threads=True)
                sys.stderr.flush()
            finally:
                os._exit(1)
        reloj = threading.Timer(CIERRE_MAXIMO, forzar)
        reloj.daemon = True
        reloj.start()

    signal.signal(signal.SIGTERM, al_terminar)
    signal.signal(signal.SIGINT, al_terminar)

    gc.collect()
    gc.freeze()        # lo que ya está cargado no se vuelve a recorrer: el recolector frenaba los pulsos
    try:
        while not terminar.is_set():
            salidas_vistas = sin_propios(mido.get_output_names())   # tarda: fuera del candado
            if aparte:
                puertos.revisar(salidas_vistas)       # sin el candado: abrir un puerto no frena los pulsos
            with candado:
                if not aparte:
                    puertos.revisar(salidas_vistas)
                nombre_entrada = entrada_puerto(ctx.config)
                ctx.sincronizar_tocado()   # lo grabado en el Tocado queda guardado aunque la app esté cerrada
            disponibles = sin_propios(mido.get_input_names())
            with candado:
                ctx.entradas_disponibles = disponibles
            if entrada is not None and (entrada.name not in disponibles
                                        or nombre_entrada.lower() not in entrada.name.lower()):
                log.warning("Se desconectó la entrada %s", entrada.name)
                entrada.close()
                entrada = None
                with candado:
                    ctx.entrada = None
                    motor.stop()
                    puertos.panico()  # por si quedó una nota reenviada sin su note_off
            if entrada is None:
                nombre = buscar_puerto(disponibles, nombre_entrada)
                if nombre:
                    try:
                        entrada = _Entrada(enlace, nombre) if aparte else mido.open_input(nombre, callback=al_recibir)
                    except OSError as e:
                        log.warning("No pude abrir %s: %s", nombre, e)
                    else:
                        with candado:
                            ctx.entrada = nombre
                        log.info("Entrada conectada: %s", nombre)
            entrada_control = revisar_entrada(entrada_control, disponibles, nombre_entrada, "control", control, "Controlador")
            entrada_teclado = revisar_entrada(entrada_teclado, disponibles, nombre_entrada, "teclado", teclado, "Teclado")
            if aparte:
                enlace.pide_stats()
                if enlace.stats.get("tarde"):
                    log.warning("%d pulsos salieron tarde (el peor, %.1f ms)", enlace.stats["tarde"], enlace.stats["peor"] * 1000)
                    ctx.tarde = getattr(ctx, "tarde", 0) + enlace.stats["tarde"]
                    enlace.stats["tarde"] = 0
            stomp.revisar(ctx.config["stomp"]["puerto"], disponibles, salidas_vistas)
            revisar_extras(disponibles, entrada.name if entrada is not None else None)
            terminar.wait(2.0)
    finally:
        with candado:
            motor.apagar_todo()
        ctx.guardar_ya()  # lo último que cambiaste queda en la tarjeta
        if servidor is not None:
            servidor.shutdown()
        if entrada is not None:
            entrada.close()
        for abierta in [entrada_control, entrada_teclado] + list(extras.values()):
            if abierta is not None:
                abierta.close()
        puertos.cerrar()
        stomp.cerrar()
        log.info("Motor detenido")


if __name__ == "__main__":
    main()
