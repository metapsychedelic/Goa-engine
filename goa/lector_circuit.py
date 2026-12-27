"""Leer los patches directo de la Circuit Tracks, por SysEx.

La Circuit solo sabe mandar el sonido que tiene puesto cada sinte: para leer los 128 se cambia el Synth 1 al patch
N, se espera a que cargue y se pide; al final se le devuelve el sonido que tenía, con tus cambios sin guardar.
Contesta solo por USB. Los puertos son propios y duran lo que dura la lectura: el reloj no pasa por aquí.
"""

import logging
import queue
import threading
import time

from . import patches_circuit

log = logging.getLogger(__name__)

CABEZA = (0x00, 0x20, 0x29, 0x01, 0x64)      # Novation, sinte, Circuit Tracks
PONER, PEDIR = 0x00, 0x40
LARGO = 348                                  # 5 de cabecera + orden, sinte, 0 + 340 del patch (sin F0 ni F7)
PAUSA = 0.025                                # la Circuit pide 20 ms entre mensajes
CARGA = 0.05                                 # y unos 10 ms para cargar un patch
NOMBRE = "Leído de la Circuit"


class NoContesta(Exception):
    pass


class Conexion:
    """Los dos puertos USB de la Circuit, abiertos solo para esto."""

    def __init__(self):
        import mido
        from .main import buscar_puerto
        ent, sal = buscar_puerto(mido.get_input_names(), "circuit"), buscar_puerto(mido.get_output_names(), "circuit")
        if not ent or not sal:
            raise NoContesta("No veo la Circuit por USB. Para leer sus patches tiene que ir conectada por USB a la Pi (por cable MIDI no contesta).")
        self.mido = mido
        self.llegan = queue.Queue()
        self.salida = mido.open_output(sal)
        try:
            self.entrada = mido.open_input(ent, callback=self._recibir)
        except Exception:
            self.salida.close()
            raise
        try:
            self.entrada._rt.ignore_types(False, True, True)     # sysex sí; reloj y sensing no
        except AttributeError:
            pass

    def _recibir(self, msg):
        if msg.type == "sysex":
            self.llegan.put(tuple(msg.data))

    def cerrar(self):
        for p in (self.entrada, self.salida):
            try:
                p.close()
            except OSError:
                pass

    def patch(self, canal, programa):
        self.salida.send(self.mido.Message("program_change", channel=canal, program=programa))

    def pedir(self, canal, espera=0.6, veces=3):
        """El sonido que tiene puesto el sinte `canal` (0 o 1), o NoContesta."""
        for _ in range(veces):
            while not self.llegan.empty():
                self.llegan.get_nowait()
            self.salida.send(self.mido.Message("sysex", data=CABEZA + (PEDIR, canal)))
            limite = time.monotonic() + espera
            while (falta := limite - time.monotonic()) > 0:
                try:
                    d = self.llegan.get(timeout=falta)
                except queue.Empty:
                    break
                if len(d) == LARGO and d[:7] == CABEZA + (PONER, canal):
                    time.sleep(PAUSA)
                    return d
            time.sleep(PAUSA)
        raise NoContesta("La Circuit no contestó. Revisa que esté prendida y conectada por USB a la Pi.")

    def poner(self, datos):
        """Le devuelve un sonido tal como lo mandó (no toca sus patches guardados)."""
        self.salida.send(self.mido.Message("sysex", data=datos))
        time.sleep(PAUSA)


def _leer(datos):
    return patches_circuit.leer_patch(b"\xf0" + bytes(datos) + b"\xf7")


def leer_todos(con, sigue=lambda: True, avance=lambda n: None):
    """([patches], {canal: programa que suena o None}). Si `sigue` da False se corta y devuelve el sonido que había."""
    antes = {c: con.pedir(c) for c in (0, 1)}
    crudos = []
    try:
        for n in range(128):
            if not sigue():
                raise NoContesta("Se cortó: la Circuit se puso a tocar. Páusala y vuelve a leer.")
            con.patch(0, n)
            time.sleep(CARGA)
            d = con.pedir(0)
            if crudos and d == crudos[-1]:       # igual al anterior: puede que todavía no cargara
                time.sleep(4 * CARGA)
                d = con.pedir(0)
            crudos.append(d)
            avance(n + 1)
        if all(d == crudos[63] for d in crudos[64:]):
            crudos = crudos[:64]                 # esta Circuit no cambia más allá del 64
        suenan = {c: next((n for n, d in enumerate(crudos) if d[8:] == a[8:]), None) for c, a in antes.items()}
        for c, a in antes.items():               # con cambios sin guardar no es idéntico a ninguno: por el nombre
            if suenan[c] is None:
                suenan[c] = _por_nombre([_leer(d) for d in crudos], _leer(a))
        return [_leer(d) for d in crudos], suenan
    finally:
        # Primero el número (para que la máquina muestre su pad) y encima el sonido que tenía.
        try:
            n = next((n for n, d in enumerate(crudos) if d[8:24] == antes[0][8:24]), None)
            if n is not None:
                con.patch(0, n)
                time.sleep(CARGA)
            con.poner(antes[0])
        except Exception:  # noqa: BLE001 — se desenchufó: no hay a quién devolvérselo
            log.exception("No pude devolverle su sonido al Synth 1")


def _por_nombre(lista, p):
    iguales = [n for n, x in enumerate(lista) if x == p] or [n for n, x in enumerate(lista) if x["n"] == p["n"] and p["n"]]
    return iguales[0] if iguales else None


class Lector:
    """Las lecturas pedidas desde la app, de a una y en su propio hilo."""

    def __init__(self, conexion=Conexion):
        self.conexion = conexion
        self.ocupado = threading.Lock()
        self.estado = {"leyendo": False, "hechos": 0, "error": "", "texto": ""}

    def empezar(self, que, candado, adaptador, corriendo):
        """`que`: «todos» (los 128) o «actual» (qué patch suena en cada sinte)."""
        if que == "todos" and corriendo():
            raise ValueError("Para la Circuit antes de leer: la lectura va cambiando el patch del Synth 1.")
        if not self.ocupado.acquire(blocking=False):
            raise ValueError("Ya estoy leyendo la Circuit.")
        self.estado = {"leyendo": True, "que": que, "hechos": 0, "error": "", "texto": ""}
        hilo = threading.Thread(target=self._hilo, args=(que, candado, adaptador, corriendo), daemon=True)
        hilo.start()
        return hilo

    def _hilo(self, que, candado, adaptador, corriendo):
        fin = {"leyendo": False, "que": que, "hechos": 0, "error": "", "texto": ""}
        con = None
        try:
            con = self.conexion()
            if que == "todos":
                patches, suenan = leer_todos(con, lambda: not corriendo(), lambda n: self.estado.update(hechos=n))
                with candado:
                    patches_circuit.sumar(NOMBRE, patches, heredar=True)
                fin["texto"] = f"Leí {len(patches)} patches de la Circuit"
            else:
                actuales = {c: _leer(con.pedir(c)) for c in (0, 1)}
                d = patches_circuit.cargar()
                lista = d["packs"].get(d["usar"]) or []
                suenan = {c: _por_nombre(lista, p) for c, p in actuales.items()}
                nombres = [f"Synth {c + 1}: {p['n']}" + ("" if suenan[c] is not None else " (no está en este pack)") for c, p in actuales.items()]
                fin["texto"] = " · ".join(nombres)
            with candado:
                for c, n in suenan.items():
                    adaptador.suena(c, n)
        except NoContesta as e:
            fin["error"] = str(e)
        except Exception as e:  # noqa: BLE001 — que la app no quede esperando
            log.exception("Error leyendo la Circuit")
            fin["error"] = f"No pude leer la Circuit: {e}"
        finally:
            if con is not None:
                con.cerrar()
            self.estado = fin
            self.ocupado.release()
