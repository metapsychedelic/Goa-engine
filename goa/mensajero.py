"""El mensajero: un proceso aparte que solo habla MIDI, para que nada de lo demás descalce las máquinas.

Antes el reloj, la web y el guardado compartían un proceso de Python: mientras se guardaba un tema, las notas de ese
pulso esperaban (medido: hasta 16 ms en un PC, más en la Raspberry). Ahora:

- Este proceso abre los puertos, recibe el reloj de la Circuit y es el único que manda. No hace nada más.
- El motor prepara cada pulso con ADELANTO pulsos de ventaja y lo deja aquí con su número. Un atraso del motor más
  corto que esa ventaja no se oye.
- El reloj que llega por USB trae un temblor de ~1 ms: se sigue con un filtro (`Fase`) y cada pulso sale en su
  momento calculado, no cuando alcanza a llegar. El reloj que se reenvía a la cadena sale igual de parejo.
- En cada pulso, por el cable va primero el reloj, después las notas (las voces de una nota primero, los acordes al
  final) y los CC de último: por DIN cada mensaje ocupa ~1 ms, y una ráfaga de CC antes atrasaba al bajo.
- Cada salida puede tener un ajuste en ms (`tiempos.json`), para compensar lo que tarda cada máquina en sonar.

Se habla con el motor por un socket local (`marshal`). Lo que llega sin número de pulso (probar una nota, el teclado,
apagar algo) sale al tiro; apagar una nota también borra la que estuviera por salir."""

import ctypes
import gc
import importlib
import logging
import marshal
import os
import queue
import subprocess
import sys
import threading
import time
from multiprocessing.connection import Connection

log = logging.getLogger("goa")
ADELANTO = 12            # pulsos de ventaja (media negra: ~210 ms a 142 BPM)
AJUSTE_MAX = 40          # ms por salida, hacia los dos lados
RELOJ, INICIO, SIGUE, PARA = 0xF8, 0xFA, 0xFB, 0xFC
ahora = time.perf_counter


class Fase:
    """Sigue el reloj que llega: cuánto dura un pulso y cuándo cae el próximo, sin el temblor del USB.

    Con el tempo quieto se va cerrando hasta casi no moverse: si no, el temblor se colaba y la MC-101 mostraba el BPM
    bailando. Cuando el reloj se corre de verdad para un lado (`sesgo`), se abre de nuevo y lo sigue rápido."""
    ABIERTO, FINO = (0.2, 0.022), (0.03, 0.0005)      # cuánto corrige con cada pulso: (el momento, la duración)

    def __init__(self):
        self.sesgo, self.abre = 0.0, 1.0
        self.t = self.T = None       # cuándo cayó el último (suavizado) y cuánto dura uno
        self.firmes, self.previos = 0, []
        self.error = 0.0

    def llega(self, t):
        if self.t is None or t - self.t > 0.25:      # el primero, o tras un silencio
            self._de_nuevo(t)
            return
        if self.firmes < 8:
            self.previos.append(t)
            self.T = (t - self.previos[0]) / (len(self.previos) - 1)
            self.t, self.firmes = t, self.firmes + 1
            return
        pred = self.t + self.T
        e = t - pred
        if abs(e) > max(0.007, self.T * 0.45):       # cambió el tempo de golpe (o se perdió un pulso): empezar de nuevo
            self._de_nuevo(t)
            return
        self.error += (abs(e) - self.error) * 0.05
        self.sesgo += (e - self.sesgo) * 0.06
        self.abre = 1.0 if abs(self.sesgo) > max(0.0003, self.error * 0.8) else self.abre * 0.985
        (kt, kT), (ft, fT), a = self.ABIERTO, self.FINO, self.abre
        self.t = pred + (ft + (kt - ft) * a) * e
        self.T += (fT + (kT - fT) * a * a) * e
        self.firmes += 1

    def _de_nuevo(self, t):
        self.t, self.firmes, self.previos, self.sesgo, self.abre = t, 0, [t], 0.0, 1.0

    @property
    def lista(self):
        return self.firmes >= 8


def orden(msgs):
    """El orden de un pulso en el cable: [(clave, bytes)]. Dentro de un canal no cambia; entre canales, primero las
    voces de una nota (de grave a aguda), después los acordes, después lo que solo se apaga y al final CC y patches."""
    grupos, apagan, resto = {}, [], []
    con = {(c, b[0] & 15) for c, b in msgs if b[0] >> 4 == 9 and b[2]}
    for c, b in msgs:
        tipo, k = b[0] >> 4, (c, b[0] & 15)
        if tipo in (8, 9, 14):
            grupos.setdefault(k, []).append(b) if k in con else apagan.append((c, b))
        else:
            resto.append((c, b))
    def peso(k):
        ns = [b[1] for b in grupos[k] if b[0] >> 4 == 9 and b[2]]
        return len(ns) > 2, min(ns)
    return [(k[0], b) for k in sorted(grupos, key=peso) for b in grupos[k]] + apagan + resto


class Mensajero:
    """Lo que corre en el proceso aparte. `puertos` abre entradas y salidas (mido, o uno falso en las pruebas)."""

    def __init__(self, con, puertos):
        self.con, self.puertos = con, puertos
        self.cond = threading.Condition()
        self.salidas, self.entrada = {}, None
        self.thru = {"activo": False}
        self.ajuste = {}
        self.fase = Fase()
        self.epoca, self.n, self.corre = 0, -1, False
        self.cola = {}                # pulso -> {clave: [bytes]} por salir
        self.suenan = {}              # (clave, canal) -> {nota}
        self.reloj_n, self.reloj_ok = 0, 0      # relojes recibidos y reenviados
        self.stats = {"tarde": 0, "peor": 0.0, "pulsos": 0}
        self.vivo, self.retoma = True, None

    # --- mandar ---

    def _manda(self, clave, b):
        p = self.salidas.get(clave)
        if p is None:
            return
        tipo = b[0] >> 4
        if tipo in (8, 9) and len(b) == 3:
            s = self.suenan.setdefault((clave, b[0] & 15), set())
            s.add(b[1]) if tipo == 9 and b[2] else s.discard(b[1])
        try:
            p.send(b)
        except (OSError, ValueError, RuntimeError) as e:
            self._avisa(f"Error enviando a {clave!r}: {e}")

    def _avisa(self, texto):
        try:
            self.con.send_bytes(marshal.dumps(("log", texto)))
        except OSError:
            self.vivo = False

    def _clave_reloj(self):
        th = self.thru
        return th.get("sin_canal") if th.get("activo") and th.get("reloj") else None

    def al_tiro(self, clave, b):
        """Sin número de pulso: sale ya. Si apaga o fija algo que estaba por salir, lo pendiente se borra."""
        tipo, c = b[0] >> 4, b[0] & 15
        apaga = tipo == 8 or (tipo == 9 and not b[2])
        todo = tipo == 11 and b[1] in (120, 123)
        if apaga or tipo == 11:
            for q in self.cola.values():
                l = q.get(clave)
                if l:
                    q[clave] = [x for x in l if x[0] & 15 != c or not ((todo or apaga and x[1] == b[1]) and x[0] >> 4 == 9 and x[2] or tipo == 11 and x[0] >> 4 == 11 and x[1] == b[1])]
        self._manda(clave, b)

    # --- lo que llega del reloj ---

    def recibe(self, msg):
        """Un mensaje de la Circuit (hilo del puerto)."""
        t = ahora()
        b = tuple(msg.bytes())
        s = b[0]
        with self.cond:
            if s == RELOJ:
                self.fase.llega(t)
                self.reloj_n += 1
                if self.retoma:                      # los pulsos que pasaron mientras no había quien los oyera
                    n0, t0, T = self.retoma
                    self.n, self.retoma = n0 + max(1, round((t - t0) / T)) - 1, None
                if self.corre:
                    self.n += 1
                if self.reloj_ok < self.reloj_n and not self.fase.lista:   # todavía sin medir: sale con el que llegó
                    self._reloj()
                self.cond.notify()
            elif s in (INICIO, SIGUE, PARA):
                k = self._clave_reloj()
                if k is not None:
                    self._manda(k, b)
                self.epoca += 1
                self.cola.clear()
                self.corre = s != PARA
                if s == INICIO:
                    self.n = -1
                if s == PARA:
                    self._calla()
                self.cond.notify()
            elif self.thru.get("activo") and s != 0xF0:
                k = self.thru["sin_canal"] if s >= 0xF0 else None if (s & 15) in self.thru["disparo"] else self.thru["canales"][s & 15]
                if k is not None and s != 0xF2:
                    self._manda(k, b)
            dato = marshal.dumps(("m", b, self.epoca, self.n, self.fase.T or 0.0))
        try:
            self.con.send_bytes(dato)
        except OSError:
            self.vivo = False

    def _reloj(self):
        k = self._clave_reloj()
        if k is not None:
            self._manda(k, (RELOJ,))
        self.reloj_ok = self.reloj_n if self.reloj_ok < self.reloj_n else self.reloj_ok + 1

    def _calla(self):
        for (clave, canal), notas in self.suenan.items():
            for x in list(notas):
                self._manda(clave, (0x80 | canal, x, 0))

    # --- el hilo que manda a tiempo ---

    def _tanda(self, claves, pulsos):
        """Todo lo de esos pulsos para esas salidas, en orden."""
        msgs = []
        for p in sorted(pulsos):
            q = self.cola.get(p)
            if not q:
                continue
            # Una nota que ya perdió su lugar (el motor se quedó pegado más que su ventaja) no suena: tarde es peor que nunca.
            vieja = self.n - p > 2
            tanda = [(c, b) for c in list(q) if c in claves for b in q.pop(c) if not (vieja and b[0] >> 4 == 9 and b[2])]
            msgs += orden(tanda) if len(tanda) > 1 else tanda
            if not q:
                del self.cola[p]
        for c, b in msgs:
            self._manda(c, b)
        return len(msgs)

    def bucle(self):
        while self.vivo:
            with self.cond:
                f, espera = self.fase, 0.05
                t = ahora()
                # El reloj de la cadena: si el pulso llegó antes de su momento calculado, igual espera a ese momento.
                while self.reloj_ok < self.reloj_n and f.t is not None:
                    due = f.t - (self.reloj_n - self.reloj_ok - 1) * (f.T or 0)
                    if f.lista and t < due - 0.00005:
                        espera = min(espera, due - t)
                        break
                    self._reloj()
                # Lo que ya debió salir (el motor llegó tarde, o el primer pulso): sale ya.
                for p in [p for p in self.cola if p <= self.n]:
                    for c in list(self.cola.get(p, ())):
                        due = f.t + (p - self.n) * (f.T or 0) + self.ajuste.get(c, 0) if f.t is not None else t
                        if t >= due - 0.00005:
                            if self._tanda({c}, [p]) and t - due > 0.003:
                                self.stats["tarde"] += 1
                                self.stats["peor"] = max(self.stats["peor"], t - due)
                        else:
                            espera = min(espera, due - t)
                # El pulso que viene, en su momento calculado.
                if f.lista and t - f.t < 3 * f.T:
                    due = f.t + f.T
                    if self.reloj_ok == self.reloj_n:            # el reloj de la cadena, parejo
                        if t >= due - 0.00005:
                            self._reloj()
                        else:
                            espera = min(espera, due - t)
                    if self.corre:
                        for c in list(self.cola.get(self.n + 1, ())):
                            d = due + self.ajuste.get(c, 0)
                            if t >= d - 0.00005:
                                self._tanda({c}, [self.n + 1])
                            else:
                                espera = min(espera, d - t)
                        for k in (2, 3):                         # salidas que van muy adelantadas
                            for c in list(self.cola.get(self.n + k, ())):
                                d = f.t + k * f.T + self.ajuste.get(c, 0)
                                if t >= d - 0.00005:
                                    self._tanda({c}, [self.n + k])
                                elif self.ajuste.get(c, 0) < 0:
                                    espera = min(espera, d - t)
                self.cond.wait(max(0.0, espera))

    # --- órdenes del motor ---

    def ordenes(self):
        while self.vivo:
            try:
                o = marshal.loads(self.con.recv_bytes())
            except (EOFError, OSError):
                break
            que = o[0]
            if que == "b":
                _, epoca, pulso, msgs = o
                with self.cond:
                    if epoca == self.epoca:
                        q = self.cola.setdefault(max(0, pulso), {})
                        for c, b in msgs:
                            q.setdefault(c, []).append(b)
                        self.stats["pulsos"] += 1
                        self.cond.notify()
            elif que == "i":
                with self.cond:
                    self.al_tiro(o[1], o[2])
            elif que == "salidas":
                self._salidas(o[1])
            elif que == "entrada":
                self._entrada(o[1])
            elif que == "thru":
                with self.cond:
                    self.thru = o[1]
            elif que == "corre":                      # lo levantaron con el tema andando
                with self.cond:
                    self.corre, self.n, self.retoma = True, o[1], o[1:]
            elif que == "ajuste":
                with self.cond:
                    self.ajuste = {c: max(-AJUSTE_MAX, min(AJUSTE_MAX, float(ms))) / 1000 for c, ms in o[1].items()}
            elif que == "stats":
                with self.cond:
                    r = dict(self.stats, temblor=round(self.fase.error * 1000, 3), cola=len(self.cola), T=self.fase.T or 0.0)
                    self.stats = {"tarde": 0, "peor": 0.0, "pulsos": 0}
                self.con.send_bytes(marshal.dumps(("stats", r)))
            elif que == "fin":
                break
        self.vivo = False
        with self.cond:
            self._calla()
            self.cond.notify_all()
        self._entrada(None)
        for p in self.salidas.values():
            p.close()

    def _salidas(self, quiero):
        """{clave: nombre del puerto o None}: abre las que faltan y cierra las que sobran."""
        for c, p in list(self.salidas.items()):
            if quiero.get(c) != p.name:
                with self.cond:
                    del self.salidas[c]
                p.close()
        for c, nombre in quiero.items():
            if nombre and c not in self.salidas:
                try:
                    p = self.puertos.salida(nombre)
                except (OSError, ValueError, RuntimeError) as e:
                    self._avisa(f"No pude abrir {nombre}: {e}")
                    continue
                with self.cond:
                    self.salidas[c] = p
        self.con.send_bytes(marshal.dumps(("abiertos", {c: p.name for c, p in self.salidas.items()})))

    def _entrada(self, nombre):
        if self.entrada is not None:
            self.entrada.close()
            self.entrada = None
        if nombre:
            try:
                self.entrada = self.puertos.entrada(nombre, self.recibe)
            except (OSError, ValueError, RuntimeError) as e:
                self._avisa(f"No pude abrir {nombre}: {e}")
        try:
            self.con.send_bytes(marshal.dumps(("entrada", nombre if self.entrada is not None else None)))
        except OSError:
            pass


class PuertosMido:
    """Los puertos de verdad. Manda bytes directo a rtmidi (sin armar un mensaje de mido por nota)."""

    class Salida:
        def __init__(self, nombre):
            import mido
            self.p, self.name = mido.open_output(nombre), nombre
            self.rt = getattr(self.p, "_rt", None)

        def send(self, b):
            if self.rt is not None:
                self.rt.send_message(b)
            else:
                import mido
                self.p.send(mido.Message.from_bytes(b))

        def close(self):
            self.p.close()

    def salida(self, nombre):
        return self.Salida(nombre)

    def entrada(self, nombre, recibe):
        import mido
        return mido.open_input(nombre, callback=recibe)


def prioridad():
    """Lo más arriba que se pueda, sin memoria en disco ni recolector de basura."""
    gc.disable()
    try:
        ctypes.CDLL(None, use_errno=True).mlockall(3)
    except (OSError, AttributeError):
        pass
    for politica, p in ((os.SCHED_FIFO, 70), (os.SCHED_RR, 50)):
        try:
            os.sched_setscheduler(0, politica, os.sched_param(p))
            return
        except (AttributeError, OSError):
            continue


def proceso():
    con = Connection(int(sys.argv[1]))
    puertos = PuertosMido() if len(sys.argv) < 3 else importlib.import_module(sys.argv[2]).Puertos(*sys.argv[3:])
    import signal
    signal.signal(signal.SIGINT, signal.SIG_IGN)      # lo cierra el motor, ordenado
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    prioridad()
    m = Mensajero(con, puertos)
    threading.Thread(target=m.ordenes, daemon=True).start()
    m.bucle()
    time.sleep(0.05)
    os._exit(0)


# ---------------------------------------------------------------- del lado del motor

class Enlace:
    """El motor habla con el mensajero por aquí. Si el proceso se cae, se levanta otro con lo mismo abierto."""

    def __init__(self, recibe, falso=()):
        self.recibe, self.falso = recibe, tuple(falso)
        self.epoca, self.T, self.stats = 0, 0.0, {}
        self.abiertos = {}            # clave -> nombre del puerto
        self.entrada = None
        self.pedido = {}              # lo último que se pidió, para repetirlo si hay que levantarlo
        self.pulso, self.hilo = None, None      # el pulso que se está preparando, y en qué hilo
        self.tanda = {}
        self.candado = threading.Lock()
        self.cerrando = False
        self.con = self.proc = None
        self.llegan = queue.SimpleQueue()     # en su propio hilo: si el motor está ocupado, las respuestas no esperan
        self.donde = lambda: None             # el pulso en que va el motor, si está tocando
        threading.Thread(target=self._reparte, daemon=True, name="pulsos").start()
        self._levantar()

    def _reparte(self):
        while True:
            self.recibe(*self.llegan.get())

    def _levantar(self):
        import socket
        a, b = socket.socketpair()
        self.proc = subprocess.Popen([sys.executable, "-m", "goa.mensajero", str(b.fileno()), *self.falso], pass_fds=(b.fileno(),),
                                     cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        b.close()
        self.con = Connection(a.detach())
        self.listo_entrada, self.listo_salidas = threading.Event(), threading.Event()
        for o in self.pedido.values():
            self._pide(o)
        n = self.donde()
        if n is not None:
            self._pide(("corre", *n))
        threading.Thread(target=self._escucha, args=(self.con,), daemon=True, name="mensajero").start()

    def _pide(self, o):
        try:
            with self.candado:
                self.con.send_bytes(marshal.dumps(o))
        except OSError:
            pass

    def _escucha(self, con):
        while True:
            try:
                o = marshal.loads(con.recv_bytes())
            except (EOFError, OSError, ValueError):
                break
            if o[0] == "m":
                self.epoca, self.T = o[2], o[4]
                self.llegan.put((o[1], o[3]))
            elif o[0] == "abiertos":
                self.abiertos = o[1]
                self.listo_salidas.set()
            elif o[0] == "entrada":
                self.entrada = o[1]
                self.listo_entrada.set()
            elif o[0] == "stats":
                self.stats = o[1]
            elif o[0] == "log":
                log.warning("%s", o[1])
        if not self.cerrando:
            log.error("El mensajero MIDI se cayó: lo levanto de nuevo")
            time.sleep(0.3)
            self._levantar()

    # --- preparar pulsos ---

    def empezar(self, pulso):
        self.pulso, self.hilo, self.tanda = pulso, threading.get_ident(), {}

    def terminar(self):
        tanda, self.pulso, self.hilo = self.tanda, None, None
        for p, msgs in sorted(tanda.items()):
            self._pide(("b", self.epoca, p, msgs))

    def manda(self, clave, b):
        if self.pulso is not None and threading.get_ident() == self.hilo:
            tipo = b[0] >> 4
            # Los CC y los patches van un pulso antes: la nota encuentra el sonido listo y el cable libre. El volumen
            # (CC 7: abre y cierra el Looper) va en su pulso.
            antes = tipo == 12 or tipo == 11 and b[1] not in (7, 120, 123)
            self.tanda.setdefault(max(0, self.pulso - 1) if antes else self.pulso, []).append((clave, b))
        else:
            self._pide(("i", clave, b))

    # --- puertos ---

    def _pide_y_espera(self, que, dato, evento, espera=4.0):
        self.pedido[que] = (que, dato)
        evento.clear()
        self._pide((que, dato))
        evento.wait(espera)

    def salidas(self, quiero, esperar=True):
        if esperar:
            self._pide_y_espera("salidas", quiero, self.listo_salidas)
        else:
            self.pedido["salidas"] = ("salidas", quiero)
            self._pide(("salidas", quiero))

    def abrir_entrada(self, nombre):
        self._pide_y_espera("entrada", nombre, self.listo_entrada)
        return self.entrada == nombre and nombre is not None

    def pon(self, que, dato):
        if self.pedido.get(que) != (que, dato):
            self.pedido[que] = (que, dato)
            self._pide((que, dato))

    def pide_stats(self):
        self._pide(("stats",))

    def cerrar(self):
        self.cerrando = True
        self._pide(("fin",))
        try:
            self.proc.wait(3)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def avanzar(motor, n, enlace):
    """Llegó el pulso `n` (o el Start, con -1). Tocando un tema, el motor queda ADELANTO pulsos más allá; generando en
    vivo responde al pulso que llega, como siempre."""
    if not motor.corriendo:
        return
    e = motor.estudio if motor.en_estudio() else None
    meta = n + (ADELANTO if e is not None else 0)
    while motor.corriendo and motor.tick < meta:
        if e is None:
            motor.reloj()
            continue
        e.t_externo, e.adelanto = enlace.T or None, motor.tick + 1 - n
        enlace.empezar(motor.tick + 1)
        try:
            motor.reloj()
        finally:
            enlace.terminar()
    if e is not None:
        e.adelanto = max(0, motor.tick - n)
        motor.tocado_est.pulso(e, e.pos_viva(-1))


def a_bytes(tipo, canal, a, b):
    """Un mensaje del motor como bytes MIDI."""
    if tipo == "note_on":
        return (0x90 | canal, a & 127, b & 127)
    if tipo == "note_off":
        return (0x80 | canal, a & 127, b & 127)
    if tipo == "control_change":
        return (0xB0 | canal, a & 127, b & 127)
    if tipo == "program_change":
        return (0xC0 | canal, a & 127)
    if tipo == "pitchwheel":
        v = max(0, min(16383, a + 8192))
        return (0xE0 | canal, v & 127, v >> 7)
    raise ValueError(tipo)


if __name__ == "__main__":
    proceso()
