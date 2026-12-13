"""Samples en la Raspberry (beta, etapa 4): one-shots, fills y rises por la salida de audio (un DAC).

Los .wav viven en la carpeta `muestras/` junto al config (se suben desde el Estudio en el PC). Un hilo
mezcla las voces que suenan en bloques cortos y los escribe a `aplay` (alsa-utils, viene en Raspberry
Pi OS), así no hace falta PortAudio. La mezcla usa numpy si está (python3-numpy); sin numpy los
samples no suenan pero todo lo demás sigue igual.

Cada disparo puede ir a los dos lados o solo a la izquierda o a la derecha: con un cable en Y,
izquierda → Input 1 y derecha → Input 2 de la Circuit (por ejemplo los FX con delay por un input y
los redobles secos por el otro).
"""

import json
import logging
import shutil
import subprocess
import threading
import time
import wave
from pathlib import Path

log = logging.getLogger(__name__)

try:
    import numpy as np
except ImportError:          # pragma: no cover - en la Pi se instala python3-numpy
    np = None

TASA = 44100
BLOQUE = 256                 # ~5.8 ms por bloque
MAX_BYTES = 25 * 1024 * 1024
MAX_SEGUNDOS = 30
MAX_VOCES = 24
EXTENSIONES = (".wav",)
# mono: todo sale igual por los dos lados (un solo cable a una entrada de la Circuit); sin mono, cada
# sample va al lado que diga su slot (cable en Y a las dos entradas).
AJUSTES_DEFECTO = {"dispositivo": "default", "latencia_ms": 30, "compensa_ms": 45, "volumen": 0.9, "mono": True}
FALTA_NUMPY = "Falta numpy en la Raspberry: corre «sudo apt install python3-numpy alsa-utils» y después «sudo systemctl restart goa»"


def nombre_limpio(nombre):
    """Un nombre de archivo seguro (sin carpetas ni caracteres raros), siempre .wav."""
    base = Path(str(nombre)).name
    base = "".join(c for c in base if c.isalnum() or c in " ._-()").strip(" .")[:60]
    if not base:
        raise ValueError("Nombre de sample vacío")
    if not base.lower().endswith(".wav"):
        base += ".wav"
    return base


def revisar_wav(datos):
    """Que sea un WAV PCM que se pueda tocar (sin numpy: solo mira la cabecera)."""
    import io
    try:
        with wave.open(io.BytesIO(datos), "rb") as w:
            if w.getnchannels() < 1 or w.getsampwidth() not in (1, 2, 3, 4):
                raise ValueError("Formato de WAV no soportado")
            if w.getnframes() > w.getframerate() * MAX_SEGUNDOS:
                raise ValueError(f"El sample dura más de {MAX_SEGUNDOS} s")
    except (wave.Error, EOFError) as e:
        raise ValueError(f"No es un WAV PCM que pueda leer: {e}") from None


def leer_wav(datos_o_ruta):
    """Un .wav PCM (8, 16, 24 o 32 bits, mono o estéreo, cualquier tasa) → array float32 (n, 2) a 44.1 kHz."""
    if np is None:
        raise ValueError(FALTA_NUMPY)
    import io
    fuente = io.BytesIO(datos_o_ruta) if isinstance(datos_o_ruta, (bytes, bytearray)) else str(datos_o_ruta)
    try:
        with wave.open(fuente, "rb") as w:
            canales, ancho, tasa, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            if n > tasa * MAX_SEGUNDOS:
                raise ValueError(f"El sample dura más de {MAX_SEGUNDOS} s")
            crudo = w.readframes(n)
    except (wave.Error, EOFError) as e:
        raise ValueError(f"No es un WAV PCM que pueda leer: {e}") from None
    if ancho == 1:
        x = (np.frombuffer(crudo, dtype=np.uint8).astype(np.float32) - 128) / 128
    elif ancho == 2:
        x = np.frombuffer(crudo, dtype="<i2").astype(np.float32) / 32768
    elif ancho == 3:
        b = np.frombuffer(crudo, dtype=np.uint8).reshape(-1, 3)
        v = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16))
        v = np.where(v >= 1 << 23, v - (1 << 24), v)
        x = v.astype(np.float32) / (1 << 23)
    elif ancho == 4:
        x = np.frombuffer(crudo, dtype="<i4").astype(np.float32) / 2147483648
    else:
        raise ValueError("Formato de WAV no soportado")
    if canales < 1:
        raise ValueError("WAV sin canales")
    x = x[: len(x) // canales * canales].reshape(-1, canales)
    x = np.repeat(x, 2, axis=1) if canales == 1 else x[:, :2]
    if tasa != TASA and len(x) > 1:
        largo = int(len(x) * TASA / tasa)
        pos = np.linspace(0, len(x) - 1, largo)
        x = np.stack([np.interp(pos, np.arange(len(x)), x[:, c]) for c in (0, 1)], axis=1).astype(np.float32)
    return np.ascontiguousarray(x, dtype=np.float32)


class Sampler:
    """Mezcla y toca samples. Todo lo público es seguro desde cualquier hilo."""

    def __init__(self, carpeta):
        self.carpeta = Path(carpeta)
        self.muestras = {}       # nombre -> array (n, 2)
        self.voces = []          # [array, posición, ganancia_izq, ganancia_der, empieza_en_frame]
        self.frame = 0           # frames ya mezclados
        self._lock = threading.Lock()
        self._hilo = None
        self._proc = None
        self.error = None
        self.ajustes = dict(AJUSTES_DEFECTO)
        self._leer_ajustes()

    # --- Archivos ---

    def _ruta_ajustes(self):
        return self.carpeta / "ajustes.json"

    def _leer_ajustes(self):
        try:
            datos = json.loads(self._ruta_ajustes().read_text(encoding="utf-8"))
            self.ajustes.update(self._limpiar_ajustes(datos))
        except (OSError, ValueError):
            pass

    @staticmethod
    def _limpiar_ajustes(d):
        res = {}
        if "dispositivo" in d:
            res["dispositivo"] = "".join(c for c in str(d["dispositivo"]) if c.isalnum() or c in ":,=_-.")[:60] or "default"
        if "latencia_ms" in d:
            res["latencia_ms"] = max(0, min(200, int(d["latencia_ms"])))
        if "compensa_ms" in d:
            res["compensa_ms"] = max(0, min(300, int(d["compensa_ms"])))
        if "mono" in d:
            res["mono"] = bool(d["mono"])
        if "volumen" in d:
            res["volumen"] = max(0.0, min(1.0, float(d["volumen"])))
        return res

    def poner_ajustes(self, d):
        nuevos = self._limpiar_ajustes(d)
        cambia_disp = nuevos.get("dispositivo", self.ajustes["dispositivo"]) != self.ajustes["dispositivo"]
        self.ajustes.update(nuevos)
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self._ruta_ajustes().write_text(json.dumps(self.ajustes), encoding="utf-8")
        if cambia_disp:
            self.parar()
        return self.ajustes

    def lista(self):
        res = []
        if not self.carpeta.is_dir():
            return res
        for f in sorted(self.carpeta.iterdir()):
            if f.suffix.lower() in EXTENSIONES and f.is_file():
                m = self.muestras.get(f.name)
                seg = round(len(m) / TASA, 2) if m is not None else None
                if seg is None:
                    try:
                        with wave.open(str(f), "rb") as w:
                            seg = round(w.getnframes() / w.getframerate(), 2)
                    except (wave.Error, EOFError, OSError):
                        pass
                res.append({"nombre": f.name, "bytes": f.stat().st_size, "segundos": seg})
        return res

    def guardar(self, nombre, datos):
        if len(datos) > MAX_BYTES:
            raise ValueError("El sample es muy grande (máx. 25 MB)")
        nombre = nombre_limpio(nombre)
        revisar_wav(datos)               # se valida antes de escribir (subir no necesita numpy)
        arr = leer_wav(datos) if np is not None else None
        self.carpeta.mkdir(parents=True, exist_ok=True)
        tmp = self.carpeta / (nombre + ".tmp")
        tmp.write_bytes(datos)
        tmp.replace(self.carpeta / nombre)
        if arr is not None:
            with self._lock:
                self.muestras[nombre] = arr
        return nombre

    def borrar(self, nombre):
        nombre = nombre_limpio(nombre)
        ruta = self.carpeta / nombre
        if ruta.is_file():
            ruta.unlink()
        with self._lock:
            self.muestras.pop(nombre, None)

    def ruta(self, nombre):
        ruta = self.carpeta / nombre_limpio(nombre)
        return ruta if ruta.is_file() else None

    def cargar(self, nombre):
        with self._lock:
            if nombre in self.muestras:
                return self.muestras[nombre]
        ruta = self.ruta(nombre)
        if ruta is None or np is None:
            return None
        try:
            arr = leer_wav(ruta)
        except ValueError as e:
            log.warning("No pude leer el sample %s: %s", nombre, e)
            return None
        with self._lock:
            self.muestras[nombre] = arr
        return arr

    # --- Sonar ---

    def disponible(self):
        if np is None:
            return FALTA_NUMPY
        if shutil.which("aplay") is None:
            return "Falta aplay (sudo apt install alsa-utils)"
        return None

    @staticmethod
    def dispositivos():
        """Las salidas de audio que ve ALSA (aplay -l): [{id: "plughw:CARD=X,DEV=n", nombre}], primero las USB."""
        if shutil.which("aplay") is None:
            return []
        try:
            r = subprocess.run(["aplay", "-l"], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            return []
        res = []
        import re
        for linea in r.stdout.splitlines():
            m = re.match(r"card (\d+): (\S+) \[(.*?)\], device (\d+): .*?\[(.*?)\]", linea)
            if m:
                _n, corto, largo, dev, desc = m.groups()
                res.append({"id": f"plughw:CARD={corto},DEV={dev}", "nombre": f"{largo} · {desc}",
                            "usb": "usb" in (largo + desc + corto).lower()})
        res.sort(key=lambda x: not x["usb"])
        return res

    def tono(self, dispositivo=None):
        """Un pitido corto por la salida (sin numpy), para saber si el DAC suena. Devuelve None o el error."""
        if shutil.which("aplay") is None:
            return "Falta aplay: sudo apt install alsa-utils"
        import array
        import math
        muestras = array.array("h", (int(9000 * math.sin(2 * math.pi * 440 * i / TASA) * min(1, (4410 - abs(i - 4410)) / 800))
                                     for i in range(8820) for _c in (0, 1)))
        disp = dispositivo or self.ajustes["dispositivo"]
        self.parar()          # suelta la salida si el sampler la tenía
        try:
            r = subprocess.run(["aplay", "-q", "-D", disp, "-f", "S16_LE", "-c", "2", "-r", str(TASA), "-t", "raw"],
                               input=muestras.tobytes(), capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError) as e:
            return str(e)
        return r.stderr.decode(errors="replace").strip()[-300:] if r.returncode else None

    def disparar(self, nombre, vel=100, lado="ambos", retraso_s=0.0):
        """Toca un sample. `retraso_s`: cuánto después del bloque que viene (para caer a tiempo)."""
        arr = self.cargar(nombre)
        if arr is None:
            return False
        if not self._arrancar():
            return False
        g = (max(0, min(127, vel)) / 127) ** 1.5
        gi, gd = (g, g) if self.ajustes.get("mono", True) else {"izq": (g, 0.0), "der": (0.0, g)}.get(lado, (g, g))
        with self._lock:
            empieza = self.frame + BLOQUE + int(max(0.0, retraso_s) * TASA)
            self.voces.append([arr, 0, gi, gd, empieza])
            if len(self.voces) > MAX_VOCES:
                self.voces.pop(0)
        return True

    def callar(self):
        with self._lock:
            self.voces = []

    def _arrancar(self):
        if self._hilo is not None and self._hilo.is_alive():
            return True
        motivo = self.disponible()
        if motivo:
            self.error = motivo
            return False
        lat = max(10, self.ajustes["latencia_ms"])
        cmd = ["aplay", "-q", "-D", self.ajustes["dispositivo"], "-f", "S16_LE", "-c", "2", "-r", str(TASA), "-t", "raw",
               f"--buffer-time={lat * 1000}", f"--period-time={max(2, lat // 4) * 1000}"]
        try:
            self._proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError as e:
            self.error = f"No pude abrir la salida de audio: {e}"
            return False
        self.error = None
        self._hilo = threading.Thread(target=self._mezclar, name="sampler", daemon=True)
        self._hilo.start()
        log.info("Sampler sonando por %s (latencia %d ms)", self.ajustes["dispositivo"], lat)
        return True

    def parar(self):
        proc, self._proc = self._proc, None
        if proc is not None:
            try:
                proc.stdin.close()
            except OSError:
                pass
            proc.terminate()
        self._hilo = None

    def mezclar_bloque(self):
        """El próximo bloque de audio (int16 intercalado). Aparte para poder probarlo."""
        salida = np.zeros((BLOQUE, 2), dtype=np.float32)
        with self._lock:
            ini = self.frame
            quedan = []
            for v in self.voces:
                arr, pos, gi, gd, empieza = v
                desfase = max(0, empieza - ini)
                if desfase >= BLOQUE:
                    quedan.append(v)
                    continue
                cuantos = min(BLOQUE - desfase, len(arr) - pos)
                if cuantos > 0:
                    trozo = arr[pos:pos + cuantos]
                    salida[desfase:desfase + cuantos, 0] += trozo[:, 0] * gi
                    salida[desfase:desfase + cuantos, 1] += trozo[:, 1] * gd
                    v[1] = pos + cuantos
                if v[1] < len(arr):
                    quedan.append(v)
            self.voces = quedan
            self.frame += BLOQUE
        salida *= self.ajustes["volumen"]
        np.clip(salida, -1, 1, out=salida)
        return (salida * 32767).astype("<i2").tobytes()

    def _mezclar(self):
        proc = self._proc
        try:
            import fcntl
            fcntl.fcntl(proc.stdin.fileno(), 1031, 4096)   # F_SETPIPE_SZ: que el tubo no junte audio de más
        except (ImportError, OSError):
            pass
        silencio = 0
        inicio, base = time.monotonic(), self.frame
        adelante = int(TASA * max(10, self.ajustes["latencia_ms"]) / 1000)
        while proc is not None and proc is self._proc and proc.poll() is None:
            # Al ritmo del reloj: nunca más de `latencia` de audio mezclado por adelantado.
            sobra = (self.frame - base) - ((time.monotonic() - inicio) * TASA + adelante)
            if sobra > 0:
                time.sleep(sobra / TASA)
            try:
                proc.stdin.write(self.mezclar_bloque())
                proc.stdin.flush()
            except (BrokenPipeError, OSError, ValueError) as e:
                self.error = f"La salida de audio se cortó: {e}"
                break
            with self._lock:
                silencio = 0 if self.voces else silencio + 1
            if silencio > TASA * 30 // BLOQUE:
                break             # 30 s sin nada: suelta el audio (vuelve a abrirse al próximo disparo)
        if proc is not None and proc.poll() is None:
            proc.terminate()
        if proc is self._proc:
            self._proc = None
        if proc is not None and proc.stderr is not None:
            try:
                err = proc.stderr.read().decode(errors="replace").strip()
                if err:
                    self.error = err[-200:]
                    log.warning("aplay: %s", err[-200:])
            except OSError:
                pass

    def estado(self):
        vivo = self._hilo is not None and self._hilo.is_alive()
        return {"disponible": self.disponible(), "sonando": vivo, "error": self.error, "ajustes": self.ajustes,
                "voces": len(self.voces)}


def esperar_bloques(n):  # pragma: no cover - ayuda para pruebas manuales
    time.sleep(n * BLOQUE / TASA)
