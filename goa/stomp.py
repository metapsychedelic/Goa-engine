"""Stomp: el pedal Zoom MultiStomp (MS-50G con el firmware MIDISTOMP) por USB.

El pedal se presenta como MS-70CDR (ID de modelo 0x61). Lo que se sabe de su SysEx, medido en
el pedal del usuario (ver pruebas/stomp.py):

  F0 52 00 61 50 F7                 modo editor (hace falta para todo lo demás)
  F0 52 00 61 51 F7                 sale del modo editor: DESCARTA lo no guardado (nunca se manda)
  F0 52 00 61 29 F7                 pide el patch en edición → responde F0 52 00 61 28 <datos> F7
  F0 52 00 61 28 <datos> F7         escribe el patch en edición (no lo recarga: no cambia efectos)
  F0 52 00 61 32 01 00 00 nn 00 00 00 00 00 F7   guarda el patch en edición en la memoria nn (desde 0)
  F0 52 00 61 31 pp kk ll mm F7     posición pp (0-5), parámetro kk (0 on/off, 2-10 perillas 1-9),
                                    valor ll + 128·mm: exacto, en vivo
  Program Change n                  carga el patch n (1-50; el 0 no hace nada)

Los datos van de a 8 bytes: uno con los bits altos (el bit 6 es el del primer byte) y 7 de datos.
Cada posición ocupa 144 bits: on/off (bit 0), ID del efecto (bits 1-28: gid << 24 | fxid) y las
perillas en los bits 29, 42, 55, 68, 76, 84, 92, 100 y 128. El byte d[-13] guarda en sus bits 2-4
cuántos efectos tiene la cadena; los últimos 11 bytes, el nombre.

Cambiar el tipo de efecto en vivo no se puede (el pedal no recarga el patch en edición): para
armar una cadena el Stomp la escribe y la guarda en un patch borrador (49 de fábrica) y la carga
con Program Change. Las perillas y el on/off van en vivo con el mensaje 31.
"""

import json
import logging
import threading
import time

from . import stomp_efectos

log = logging.getLogger(__name__)

ZID = 0x61
POSICIONES = 6
BITS_POS = 144
CAMPOS = ((29, 13), (42, 13), (55, 13), (68, 8), (76, 8), (84, 8), (92, 8), (100, 8), (128, 8))
BYTE_CANTIDAD = -13
MASCARA_POS = 1 | (((1 << 28) - 1) << 1)
for _o, _a in CAMPOS:
    MASCARA_POS |= ((1 << _a) - 1) << _o
ESPERA_GUARDAR = 1.5   # lo que tarda el pedal en escribir su memoria


# --- Formato del patch ---

def unpack7(datos):
    out = []
    for i in range(0, len(datos), 8):
        g = datos[i:i + 8]
        for j, x in enumerate(g[1:]):
            out.append(x | (((g[0] >> (6 - j)) & 1) << 7))
    return out


def pack7(datos, largo):
    out = []
    for i in range(0, len(datos), 7):
        g = datos[i:i + 7]
        alto = 0
        for j, x in enumerate(g):
            alto |= ((x >> 7) & 1) << (6 - j)
        out.append(alto)
        out.extend(x & 0x7F for x in g)
    return out[:largo]


def _entero(datos):
    return int.from_bytes(bytes(datos), "little")


def leer_patch(datos):
    """Lo que hay en un patch (datos ya desempaquetados): posiciones, cantidad y nombre."""
    v = _entero(datos)
    pos = []
    for p in range(POSICIONES):
        b = v >> (p * BITS_POS)
        fx = (b >> 1) & 0x1FF
        pos.append({"fx": fx, "on": bool(b & 1),
                    "v": [(b >> o) & ((1 << a) - 1) for o, a in CAMPOS]} if fx else {"fx": 0, "on": False, "v": []})
    nombre = "".join(chr(c) for c in datos[-11:] if 32 <= c < 127).strip()
    return {"posiciones": pos, "cantidad": (datos[BYTE_CANTIDAD] >> 2) & 7, "nombre": nombre}


def armar_patch(base, cadena):
    """`base` (datos desempaquetados de un patch cualquiera) con las posiciones de `cadena`
    (lista de {fx, on, v}). Las posiciones que faltan quedan vacías."""
    v = _entero(base)
    usadas = 0
    for p in range(POSICIONES):
        # Solo los campos conocidos de cada posición: hay bits del patch que caen dentro de la
        # zona de las posiciones (el 862, al final de la sexta) y tienen que quedar.
        v &= ~(MASCARA_POS << (p * BITS_POS))
    for p, s in enumerate(cadena[:POSICIONES]):
        fx = int(s.get("fx") or 0)
        if not fx:
            continue
        info = stomp_efectos.efecto(fx)
        gid = info[1] if info else stomp_efectos.GID
        b = (1 if s.get("on") else 0) | (((gid << 24) | fx) << 1)
        valores = list(s.get("v") or [])
        if info and len(valores) < len(info[2]):
            valores += [q[2] for q in info[2][len(valores):]]
        for (o, a), x in zip(CAMPOS, valores):
            b |= (max(0, int(x)) & ((1 << a) - 1)) << o
        v |= b << (p * BITS_POS)
        usadas = p + 1
    datos = list(v.to_bytes(len(base), "little"))
    datos[BYTE_CANTIDAD] = (datos[BYTE_CANTIDAD] & ~0x1C) | (max(usadas, 1) << 2)
    return datos


def cadena_de(texto):
    """La cadena guardada en la configuración (JSON) como lista de 6 {fx, on, v} limpias."""
    try:
        lista = json.loads(texto or "[]")
    except ValueError:
        lista = []
    out = []
    for s in (lista if isinstance(lista, list) else [])[:POSICIONES]:
        s = s if isinstance(s, dict) else {}
        fx = int(s.get("fx") or 0)
        info = stomp_efectos.efecto(fx)
        if not info:
            out.append({"fx": 0, "on": False, "v": []})
            continue
        v = [int(x) for x in (s.get("v") or [])][:len(info[2])]
        v += [q[2] for q in info[2][len(v):]]
        v = [max(0, min(q[1], x)) for q, x in zip(info[2], v)]
        out.append({"fx": fx, "on": bool(s.get("on")), "v": v})
    out += [{"fx": 0, "on": False, "v": []} for _ in range(POSICIONES - len(out))]
    return out


def validar_cadena(texto):
    """Normaliza el texto de una cadena (para config.py)."""
    return json.dumps(cadena_de(texto), separators=(",", ":"))


# --- Mensajes ---

def sysex(*cuerpo):
    return [0x52, 0x00, ZID] + list(cuerpo)


EDITOR = sysex(0x50)
PEDIR = sysex(0x29)


def parametro(pos, k, valor):
    """pos 0-5; k 0 = on/off, 1-9 = perillas."""
    valor = max(0, int(valor))
    return sysex(0x31, pos, 0 if k == 0 else k + 1, valor & 0x7F, (valor >> 7) & 0x7F)


def guardar_en(patch):
    return sysex(0x32, 0x01, 0x00, 0x00, (patch - 1) & 0x7F, 0x00, 0x00, 0x00, 0x00, 0x00)


# --- El pedal ---

class Stomp:
    """Conexión con el pedal y lo que tiene cargado. Un hilo propio sigue la configuración que
    suena (`objetivo()`: la sección «stomp» de la configuración del motor, que cambia con la
    app, las escenas y las partes) y le manda al pedal solo lo que cambió."""

    def __init__(self, objetivo):
        self.objetivo = objetivo
        self.salida = None
        self.entrada = None
        self.conectado = None
        self._envio = threading.Lock()
        self._trabajo = threading.Lock()   # una operación con el pedal a la vez
        self._respuesta = None
        self._llego = threading.Event()
        self.en_pedal = None     # ("patch", n) o la cadena que tiene el borrador
        self.base = None         # datos de un patch del pedal (cabecera para armar cadenas)
        self._largo = 0          # largo empaquetado de esos datos
        self.error = None
        self._visto = None
        self._parar = threading.Event()
        threading.Thread(target=self._seguir, name="stomp", daemon=True).start()

    # Puertos

    def revisar(self, puerto, entradas, salidas):
        """Abre o cierra el pedal (con el bucle de puertos del motor, cada 2 s)."""
        import mido
        from .main import buscar_puerto
        if self.salida is not None and self.salida.name not in salidas:
            log.info("Stomp desconectado: %s", self.salida.name)
            self.cerrar()
        if self.salida is None and puerto:
            nombre = buscar_puerto(salidas, puerto)
            nombre_in = buscar_puerto(entradas, puerto)
            if nombre and nombre_in:
                try:
                    self.salida = mido.open_output(nombre)
                    self.entrada = mido.open_input(nombre_in, callback=self._recibir)
                    try:
                        self.entrada._rt.ignore_types(False, True, True)   # sysex sí; reloj y sensing no
                    except AttributeError:
                        pass
                except OSError as e:
                    log.warning("No pude abrir el Stomp %s: %s", nombre, e)
                    self.cerrar()
                    return
                self.conectado = nombre
                self.en_pedal = None
                self._visto = None
                log.info("Stomp conectado: %s", nombre)

    def cerrar(self):
        for p in (self.salida, self.entrada):
            if p is not None:
                try:
                    p.close()
                except OSError:
                    pass
        self.salida = self.entrada = self.conectado = None

    def _recibir(self, msg):
        if msg.type == "sysex" and list(msg.data[:4]) == [0x52, 0x00, ZID, 0x28]:
            self._respuesta = list(msg.data[4:])
            self._llego.set()

    def _mandar(self, msg):
        salida = self.salida
        if salida is None:
            return False
        try:
            with self._envio:
                salida.send(msg)
            return True
        except (OSError, ValueError) as e:
            log.warning("Error enviando al Stomp: %s", e)
            return False

    def _sysex(self, datos):
        import mido
        return self._mandar(mido.Message("sysex", data=datos))

    def reloj(self, msg):
        """Reloj, Start, Stop y Continue tal cual (sin el candado del motor)."""
        if self.salida is not None:
            self._mandar(msg)

    def _pc(self, n):
        import mido
        self._mandar(mido.Message("program_change", channel=0, program=max(1, min(50, n))))
        time.sleep(0.4)
        self._sysex(EDITOR)

    # Lectura

    def leer(self, espera=1.5):
        """Los datos (desempaquetados) del patch en edición, o None."""
        if self.salida is None:
            return None
        self._llego.clear()
        self._respuesta = None
        self._sysex(EDITOR)
        time.sleep(0.05)
        self._sysex(PEDIR)
        if not self._llego.wait(espera) or self._respuesta is None:
            return None
        self._largo = len(self._respuesta)
        return unpack7(self._respuesta)

    def leer_patch(self):
        with self._trabajo:
            datos = self.leer()
        if datos is None:
            return None
        self.base = datos
        return leer_patch(datos)

    # Escritura

    def _escribir_cadena(self, cadena, borrador):
        if self.base is None:
            self._pc(borrador)
            self.base = self.leer()
            if self.base is None:
                raise OSError("el pedal no devolvió el patch")
        datos = armar_patch(self.base, cadena)
        largo = self._largo or (len(datos) // 7) * 8 + (len(datos) % 7 + 1 if len(datos) % 7 else 0)
        self._sysex(EDITOR)
        self._sysex(sysex(0x28, *pack7(datos, largo)))
        time.sleep(0.3)
        self._sysex(guardar_en(borrador))
        time.sleep(ESPERA_GUARDAR)
        self._pc(borrador)
        self.en_pedal = [dict(s, v=list(s["v"])) for s in cadena]

    def _perillas(self, cadena):
        """Solo lo que cambió, en vivo."""
        self._sysex(EDITOR)
        for p, (antes, ahora) in enumerate(zip(self.en_pedal, cadena)):
            if not ahora["fx"]:
                continue
            if antes["on"] != ahora["on"]:
                self._sysex(parametro(p, 0, 1 if ahora["on"] else 0))
            for k, (a, b) in enumerate(zip(antes["v"], ahora["v"]), 1):
                if a != b:
                    self._sysex(parametro(p, k, b))
        self.en_pedal = [dict(s, v=list(s["v"])) for s in cadena]

    def aplicar(self, st):
        """Lleva el pedal a lo que pide la sección stomp `st`."""
        if not st or not st.get("activo") or self.salida is None:
            return
        with self._trabajo:
            if st.get("modo") == "patch":
                quiero = ("patch", int(st.get("patch", 1)))
                if self.en_pedal != quiero:
                    self._pc(quiero[1])
                    self.en_pedal = quiero
                return
            cadena = cadena_de(st.get("cadena"))
            misma = isinstance(self.en_pedal, list) and [s["fx"] for s in self.en_pedal] == [s["fx"] for s in cadena]
            if misma:
                self._perillas(cadena)
            else:
                self._escribir_cadena(cadena, int(st.get("borrador", 49)))

    def _seguir(self):
        while not self._parar.wait(0.05):
            try:
                st = self.objetivo()
            except Exception:  # noqa: BLE001 — el motor aún no tiene configuración
                continue
            if self.salida is None:
                self._visto = None
                continue
            clave = None if st is None else (st.get("activo"), st.get("modo"), st.get("patch"), st.get("cadena"))
            if clave == self._visto:
                continue
            try:
                self.aplicar(st)
                self.error = None
                self._visto = clave
            except Exception as e:  # noqa: BLE001
                self.error = str(e)
                log.warning("Stomp: %s", e)
                self._visto = clave   # no reintentar en bucle; el próximo cambio vuelve a probar

    def estado(self):
        en = self.en_pedal
        return {"conectado": self.conectado, "error": self.error,
                "en_pedal": ({"modo": "patch", "patch": en[1]} if isinstance(en, tuple)
                             else {"modo": "cadena"} if en else None)}
