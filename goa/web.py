"""App web: la Pi sirve una página para controlar el motor desde el celular."""

import copy
import gzip
import hashlib
import json
import logging
import os
import random
import re
import secrets
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import obra, tiempos, __version__, actualizar, datos_beta, anclas, calculo, arcos, banco_circuit, exportar, vivo, bateria, beats, libreria_beats, kit_mc, pareja, estudio, mutar, composicion, pads, sampler, perfiles, arranque, biblioteca, formacion, conjunto, copia, mapas, forma, fuentes, generador, generos, goapsy, historia, plantillas, plantillas_estudio, stomp_efectos, roll_seed, vinculo, delay_circuit, fx_circuit
from . import acidotd3, conversacion, lector_circuit, microfreak, patches_circuit, shrub, shrub_banco, shrub_modulo, td3
from .config import (MAX_SECUENCIAS, MAX_CLIPS, MAX_PARTES, MOTORES_FABRICA, ConfigError, a_toml, cargar, LISTA_CLIPS, clip_aplicado, clip_de, clip_de_dialogo, clip_de_motor, dialogo_con_clip, con_clip_de_motor, fabrica_motor, fabrica_secuencia, secuencia_nueva, guardar, normalizar, salidas)
from .motor import Motor

log = logging.getLogger("goa")
PAGINA = Path(__file__).parent / "web" / "index.html"


def _marca(ruta):
    """Cambia cada vez que cambia el archivo (para que el navegador pida el nuevo)."""
    try:
        return format(ruta.stat().st_mtime_ns // 1000, "x")
    except OSError:
        return "0"


_GZIP = {}


def _comprimido(cuerpo):
    clave = hashlib.sha1(cuerpo).digest()
    if clave not in _GZIP:
        if len(_GZIP) > 32:
            _GZIP.clear()
        _GZIP[clave] = gzip.compress(cuerpo, 6)
    return _GZIP[clave]
MAX_CUERPO = 1024 * 1024  # la configuración trae las escenas
MAX_PACK = 40 * 1024 * 1024        # un .circuittrackspack con sus samples
MAX_BIBLIOTECA = 16 * 1024 * 1024  # biblioteca.json (los loops de tus MIDIs) subida desde la app


INICIO = time.time()   # cuándo arrancó este proceso: la app nota así que el motor se reinició
_CAMBIANDO = threading.Lock()   # una sola actualización a la vez


# --- Rescate: lo que muestra /rescate aunque la app no funcione ---
class _Ultimos(logging.Handler):
    """Los últimos avisos y errores del motor (con su traceback), para la página de rescate."""

    def __init__(self, cuantos=60):
        super().__init__(logging.WARNING)
        self.lista = []
        self.cuantos = cuantos

    def emit(self, registro):
        try:
            texto = registro.getMessage()
            if registro.exc_info:
                texto += "\n" + logging.Formatter().formatException(registro.exc_info)
            self.lista.append({"hora": time.strftime("%H:%M:%S", time.localtime(registro.created)),
                               "nivel": registro.levelname, "texto": texto[-2000:]})
            del self.lista[:-self.cuantos]
        except Exception:  # noqa: BLE001
            pass


ULTIMOS = _Ultimos()
log.addHandler(ULTIMOS)
ERRORES_APP = []   # errores de JavaScript que mandó el teléfono (/api/app_error)
PAGINA_RESCATE = Path(__file__).parent / "web" / "rescate.html"


GUARDAR_JUNTA = 0.3  # segundos que espera el guardado para juntar cambios seguidos


def hilo_secundario():
    """El hilo que llama esto (la app, el guardado) deja la prioridad de tiempo real del
    servicio y baja un poco: así nunca le quita la CPU al hilo del reloj MIDI."""
    try:
        os.sched_setscheduler(0, os.SCHED_OTHER, os.sched_param(0))   # 0 = este hilo (Linux)
        os.setpriority(os.PRIO_PROCESS, 0, 5)
    except (AttributeError, OSError, PermissionError):
        pass


class Contexto:
    """Lo que la app necesita del proceso principal."""

    def __init__(self, motor, puertos, candado, ruta_config, config):
        self.motor = motor
        self.puertos = puertos
        self.candado = candado
        self.ruta_config = ruta_config
        self.config = config
        self.lector_circuit = lector_circuit.Lector()   # leer los patches de la Circuit por USB
        self.preparando = threading.Lock()   # ordena los cambios del Estudio que compilan fuera del candado
        biblioteca.ubicar(Path(ruta_config).resolve().parent)   # biblioteca.json vive junto al config
        plantillas.ubicar(Path(ruta_config).resolve().parent)   # estructuras.json (del editor), también
        estudio.ubicar(Path(ruta_config).resolve().parent)      # estudio.json (Yantra Estudio), también
        libreria_beats.ubicar(Path(ruta_config).resolve().parent)   # beats_libreria.json (los grooves de tus loops)
        kit_mc.ubicar(Path(ruta_config).resolve().parent)           # kit_mc.json (a qué pad va cada sonido de la MC-101)
        banco_circuit.ubicar(Path(ruta_config).resolve().parent)    # bancos_circuit.json (nombres de samples por pack)
        patches_circuit.ubicar(Path(ruta_config).resolve().parent)  # patches_circuit.json (los patches de tu pack)
        calculo.ubicar(Path(ruta_config).resolve().parent)          # los procesos de cálculo leen los mismos archivos
        self.estudio = estudio.Estudio(estudio.leer(config) or estudio.nuevo(config))
        self.estudio.cfg = config          # el pad en vivo se arma con los pads de la configuración
        self.estudio.compilar()
        motor.estudio = self.estudio
        # Lo que cambia desde el Estudio mismo (una toma de perillas, un MIDI learn) queda guardado.
        self.estudio.al_cambiar = lambda a: estudio.escribir(copy.deepcopy(a))
        # Los samples de la Raspberry (por el DAC): carpeta muestras/ junto al config.
        self.sampler = sampler.Sampler(os.environ.get("GOA_MUESTRAS") or Path(ruta_config).resolve().parent / "muestras")
        self.estudio.sampler = self.sampler
        # Yantra Vivo: el mismo reproductor con setlist y puentes (con su modo prendido toca él).
        self.vivo = vivo.Vivo(config)
        self.vivo.sampler = self.sampler
        self.entrada = None  # nombre de la entrada conectada, o None
        self.entradas_disponibles = []  # puertos de entrada que ve la Pi
        self.version_base = 0  # la última parte de la canción que la app ya conoce
        self.historia = []     # pasos que se pueden deshacer (ver goa/historia.py)
        self.control = None    # el nanoKONTROL2 (goa/control.py), si está prendido
        self.teclado = None    # el teclado de la MicroFreak (goa/teclado.py)
        self.stomp = None      # el pedal Zoom con MIDISTOMP (goa/stomp.py)
        self.version_externa = 0  # sube cuando el control cambia algo: la app se recarga
        # Guardar en la tarjeta va en un hilo aparte, fuera del candado: escribir el
        # archivo tardaba más que aplicar el cambio y el reloj tenía que esperarlo.
        self.error_guardado = None
        self._pedido = threading.Event()
        self._guardado = threading.Condition()
        self._escritos = 0     # cuántas veces terminó de escribir (para esperar_guardado)
        self._pedidos = 0
        # ¿El archivo del proyecto abierto tiene lo mismo que suena? (la app avisa si no)
        self.proyecto_al_dia = _proyecto_igual(self, config)
        # Escena en edición: {"escena": índice, "original": la escena como estaba al entrar}.
        # Mientras dura, cada cambio queda en esa escena (ver sincronizar_edicion).
        self.editando = None
        threading.Thread(target=self._guardador, name="guardar-config", daemon=True).start()

    def sincronizar_tocado(self):
        """Lo que grabaste en el Tocado pasa a la configuración (tocado.loop): así queda en
        la tarjeta, en el proyecto y en las escenas que guardes. Llamar con el candado."""
        t = self.motor.tocado
        if not t.cambio_loop:
            return False
        t.cambio_loop = False
        texto = t.serializar()
        t.texto = texto
        if self.config["tocado"].get("loop", "") == texto:
            return False
        self.config = dict(self.config, tocado=dict(self.config["tocado"], loop=texto))
        self.motor.base["tocado"] = dict(self.motor.base["tocado"], loop=texto)
        self.version_externa += 1
        self.pedir_guardado()
        return True

    def pedir_guardado(self):
        """Pide guardar la configuración activa. No espera: devuelve el último error (o None)."""
        with self._guardado:
            self._pedidos += 1
        self.proyecto_al_dia = False   # (lo vuelve a poner el autoguardado o «Guardar»)
        self._pedido.set()
        return self.error_guardado

    def _guardador(self):
        hilo_secundario()
        while True:
            self._pedido.wait()
            time.sleep(GUARDAR_JUNTA)  # cambios seguidos (un deslizador) se guardan una vez
            self._pedido.clear()
            with self._guardado:
                hasta = self._pedidos
            self._escribir()
            with self._guardado:
                self._escritos = max(self._escritos, hasta)
                self._guardado.notify_all()

    def _escribir(self):
        for _ in range(3):
            try:
                # Sin el candado: ctx.config se reemplaza en cada cambio (no se modifica
                # adentro), y lo poco que se toca en el lugar (energía, piloto, listas de la
                # biblioteca) pide otro guardado después, así que el archivo queda al día.
                cfg = self.config
                texto = a_toml(cfg)   # una vez: va a la configuración y al proyecto
                guardar(self.ruta_config, cfg, texto)
                self._autoguardar(cfg, texto)
                if self.error_guardado:
                    log.info("Configuración guardada otra vez")
                self.error_guardado = None
                return
            except RuntimeError:
                continue  # cambió justo mientras la leía: otra vuelta
            except OSError as e:
                log.warning("No pude guardar la configuración: %s", e)
                self.error_guardado = "Aplicado, pero no se pudo guardar en la tarjeta"
                return

    def seguir(self, indice):
        """La escena que suena pasa a ser la que editas, sin entrar a «Editar»: lo que
        muevas queda en ella (modo libre, «Escuchar» y modo canción). Llamar con el candado.
        `huella` es lo que sonaba al llegar: si vuelves a eso, la escena queda como estaba
        (así una parte de solo armonía no se fija si no tocas nada)."""
        escenas = self.config["escena"]
        if indice is None or not 0 <= indice < len(escenas):
            self.editando = None
            return
        ed = self.editando
        if ed is not None and ed["escena"] == indice:
            return
        h = forma.escena_de(self.config, escenas[indice]["nombre"], escenas[indice])
        self.editando = {"escena": indice, "original": copy.deepcopy(escenas[indice]), "auto": True,
                         "huella": (h["datos"], h["energia"])}

    def sincronizar_edicion(self):
        """Lo que suena se copia en la escena que estás editando (con el candado, en cada
        cambio). Así no hay que acordarse de «Guardar lo que suena»."""
        ed = self.editando
        if ed is None:
            return
        escenas = self.config["escena"]
        i = ed["escena"]
        if i >= len(escenas) or self.config["forma"].get("escena") != i:
            self.editando = None
            return
        if self.config["cancion"]["activa"] and not ed.get("auto"):
            ed["auto"], ed["huella"] = True, None   # prendiste la canción editando: sigue guardando
        nueva = forma.escena_de(self.config, escenas[i]["nombre"], escenas[i])
        if ed.get("auto") and ed.get("huella") == (nueva["datos"], nueva["energia"]):
            nueva = ed["original"]   # está como al llegar: la escena, como estaba
        if nueva["datos"] == escenas[i]["datos"] and nueva["energia"] == escenas[i]["energia"] and nueva["armonia_propia"] == escenas[i]["armonia_propia"]:
            return
        lista = list(escenas)
        lista[i] = nueva
        self.config = dict(self.config, escena=lista)
        self.motor.base["escena"] = copy.deepcopy(lista)

    def estado_edicion(self):
        ed = self.editando
        if ed is None or ed["escena"] >= len(self.config["escena"]):
            return None
        e = self.config["escena"][ed["escena"]]
        return {"escena": ed["escena"], "nombre": e["nombre"], "auto": bool(ed.get("auto")),
                "cambios": e["datos"] != ed["original"]["datos"] or e["energia"] != ed["original"]["energia"]}

    def _autoguardar(self, cfg, texto=None):
        """Con un proyecto abierto y el autoguardado prendido, el cambio queda también en
        el archivo del proyecto (escritura atómica, la versión anterior como .respaldo)."""
        app = cfg.get("app", {})
        if not (app.get("proyecto") and app.get("autoguardar", True)):
            return
        try:
            ruta = ruta_proyecto(self, app["proyecto"])
        except ValueError:
            return
        guardar(ruta, cfg, texto)
        if cfg is self.config:   # (si cambió mientras escribía, ya hay otro guardado pedido)
            self.proyecto_al_dia = True

    def esperar_guardado(self, espera=5.0):
        """Espera a que lo pedido hasta ahora quede en la tarjeta. True si alcanzó."""
        with self._guardado:
            meta = self._pedidos
            return self._guardado.wait_for(lambda: self._escritos >= meta, espera)

    def guardar_ya(self):
        """Guarda ahora mismo, esperando (antes de actualizar o de apagar el motor)."""
        self._escribir()
        return self.error_guardado

    def sincronizar(self):
        """Modo canción: si el motor pasó a otra parte, lo que muestra la app (y se guarda)
        pasa a ser la escena de esa parte. Llamar con el candado tomado. True si cambió."""
        if self.motor.version_base == self.version_base:
            return False
        self.version_base = self.motor.version_base
        nueva = copy.deepcopy(self.motor.base)
        # Las escenas y la canción las edita la app: se quedan como están acá.
        nueva["escena"], nueva["parte"], nueva["cancion"] = self.config["escena"], self.config["parte"], self.config["cancion"]
        for clase in ("rise", "fill", "break"):   # las transiciones van con la canción
            nueva[clase] = self.config.get(clase, [])
        self.config = nueva
        self.seguir(nueva["forma"].get("escena"))   # lo que muevas ahora queda en esta parte
        return True


def _carpeta_proyectos(ctx):
    carpeta = Path(ctx.ruta_config).resolve().parent / "proyectos"
    carpeta.mkdir(exist_ok=True)
    return carpeta


def ruta_proyecto(ctx, nombre):
    """Archivo de un proyecto: el nombre se reduce a letras, números y guiones,
    así nunca puede apuntar fuera de la carpeta de proyectos."""
    limpio = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode().lower()
    limpio = re.sub(r"[^a-z0-9_-]+", "-", limpio).strip("-")[:40]
    if not limpio:
        raise ValueError("Escribe un nombre para el proyecto")
    return _carpeta_proyectos(ctx) / f"{limpio}.toml"


def _proyecto_igual(ctx, config):
    """Al arrancar: ¿lo que quedó en la tarjeta es igual al archivo del proyecto?"""
    nombre = config.get("app", {}).get("proyecto")
    if not nombre:
        return True
    try:
        return a_toml(cargar(ruta_proyecto(ctx, nombre))) == a_toml(config)
    except (ConfigError, OSError, ValueError):
        return False


def listar_proyectos(ctx):
    proyectos = []
    archivos = [r for r in _carpeta_proyectos(ctx).glob("*.toml") if not r.name.startswith(".")]   # sin temporales
    for ruta in sorted(archivos, key=lambda r: r.stat().st_mtime, reverse=True):
        try:
            cfg = cargar(ruta)
            nombre = cfg["app"]["proyecto"] or ruta.stem
        except (ConfigError, OSError, ValueError):
            continue
        proyectos.append({"nombre": nombre, "archivo": ruta.stem, "partes": len(cfg.get("parte", [])),
                          "compases": sum(p.get("compases", 0) for p in cfg.get("parte", []))})
    return proyectos


def _nombre_corto(nombre):
    # "FM-1:FM-1 MIDI 1 24:0" -> "FM-1" (sin los números que cambian al reconectar)
    return nombre.split(":")[0].strip()


def _nombres_cortos(nombres):
    """Nombres cortos para la app. Con dos aparatos iguales (dos dongles CH345) quedan
    «CH345 #1» y «CH345 #2», que es como el motor elige cada uno."""
    cortos = [_nombre_corto(n) for n in nombres if "through" not in n.lower() and "rtmidi" not in n.lower()]
    vistos, salida = {}, []
    for c in cortos:
        vistos[c] = vistos.get(c, 0) + 1
        salida.append(f"{c} #{vistos[c]}" if cortos.count(c) > 1 else c)
    return sorted(set(salida))


def crear_servidor(ctx, puerto):
    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, formato, *args):
            pass

        def _json(self, datos, codigo=200):
            cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            if len(cuerpo) > 20000 and "gzip" in (self.headers.get("Accept-Encoding") or ""):
                cuerpo = gzip.compress(cuerpo, 1)        # el tema entero por wifi: unas 8 veces menos
                self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(cuerpo)))
            try:
                self.end_headers()
                self.wfile.write(cuerpo)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True             # la página ya se había cerrado: lo pedido quedó hecho

        def _estatico(self, cuerpo, tipo, guardable):
            """Manda un archivo de la app comprimido (si el navegador acepta gzip). guardable: con
            ?v= en la dirección el navegador lo guarda; la marca cambia cuando cambia el archivo."""
            if "gzip" in (self.headers.get("Accept-Encoding") or ""):
                cuerpo = _comprimido(cuerpo)
                comprimido = True
            else:
                comprimido = False
            self.send_response(200)
            self.send_header("Content-Type", tipo)
            self.send_header("Cache-Control", "public, max-age=31536000, immutable" if guardable else "no-store")
            if comprimido:
                self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def do_GET(self):
            hilo_secundario()
            if self.path == "/" and "Mobi" in (self.headers.get("User-Agent") or ""):
                # El celular es para tocar: abre en el player. La app de siempre queda en /?app
                self.send_response(302)
                self.send_header("Location", "/vivo")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", "0")
                self.end_headers()
            elif self.path in ("/", "/index.html", "/?app"):
                # Cada archivo de la app va con ?v=<su fecha>: el teléfono lo guarda hasta que cambie.
                html = PAGINA.read_text(encoding="utf-8")
                html = re.sub(r'(href|src)="/app/([^"?]+)"', lambda m: f'{m[1]}="/app/{m[2]}?v={_marca(PAGINA.parent / m[2])}"', html)
                self._estatico(html.encode(), "text/html; charset=utf-8", False)
            elif self.path.split("?")[0] in ("/rescate", "/rescate.html"):
                # Página de rescate: HTML simple, sin el JavaScript de la app ni el candado del motor.
                self._estatico(PAGINA_RESCATE.read_bytes(), "text/html; charset=utf-8", False)
            elif self.path.split("?")[0] == "/api/mapas":
                with ctx.candado:
                    partes = [dict(p) for p in ctx.config.get("parte", [])]
                self._json({"mapas": mapas.lista(), "moods": list(mapas.MOODS), "tipos": list(mapas.TIPOS),
                            "tipos_mios": mapas.tipos_de(partes),
                            "en_mis_partes": {k: mapas.vista(k, partes) for k in mapas.MAPAS} if partes else {}})
            elif self.path.split("?")[0] == "/api/conjuntos":
                self._json({"presets": conjunto.PRESETS, "papeles": list(conjunto.PAPELES), "sigue": list(conjunto.SIGUE),
                            "pads": list(conjunto.PADS)})
            elif self.path.split("?")[0] == "/api/psygoa/seed":
                # La escala y las perillas que eligió la seed en un especialista: {escala, macros}.
                try:
                    from . import psygoa
                    d = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
                    c = psygoa.clip(d.get("seed", ""), psygoa.opciones({f"psygoa_{k}": d[k] for k in ("modo", "compases", "variacion") if d.get(k)}))
                    self._json({"escala": c.get("escala"), "macros": c.get("macros") or {}})
                except Exception as e:   # sin Node, o un valor raro
                    self._json({"error": f"PsyGoaEngine no está disponible: {e}"})
            elif self.path.split("?")[0] == "/api/psygoa":
                # PsyGoaEngine (goa/psygoa/): los especialistas del original con sus macros y escalas.
                try:
                    from . import psygoa
                    self._json(psygoa.info())
                except Exception as e:   # sin Node: la app avisa en vez de romper
                    self._json({"error": f"PsyGoaEngine no está disponible: {e}"})
            elif self.path.split("?")[0] == "/api/goapsy":
                # Goa to Psytrance (goa/goapsy.py): tipos y moldes, y qué molde eligió la seed en cada secuencia.
                with ctx.candado:
                    sonando = {str(i): s.goapsy_molde for i, s in enumerate(ctx.motor.secuencias) if s.goapsy_molde}
                self._json(dict(goapsy.lista(), sonando=sonando))
            elif self.path.split("?")[0] == "/api/acidotd3":
                self._json(acidotd3.lista())     # las madres del Ácido TD-3
            elif self.path.split("?")[0] == "/api/biblioteca":
                # Biblioteca de MIDIs: resumen y clips (filtrados por tipo y pack) y, con ?sec=i, cuál suena en esa secuencia.
                q = parse_qs(urlparse(self.path).query)
                tipo, pack = q.get("tipo", [""])[0], q.get("pack", [""])[0]
                sonando = None
                with ctx.candado:
                    try:
                        fila = int(q.get("sec", ["-1"])[0])
                        s = ctx.motor.secuencias[fila] if fila >= 0 else None
                        if s is not None and s.estilo == "biblioteca" and s.bib_clip:
                            sonando = {k: s.bib_clip[k] for k in ("id", "n", "pk", "tipo", "tags", "tonica", "escala", "compases")}
                            sonando["voces"] = list(s.bib_clip["voces"])
                    except (ValueError, IndexError):
                        pass
                self._json({"resumen": biblioteca.resumen(), "clips": biblioteca.lista(tipo, pack), "sonando": sonando})
            elif self.path.split("?")[0] == "/api/biblioteca/molde":
                # Un clip de la biblioteca como molde del step sequencer / piano roll (para Ideas).
                q = parse_qs(urlparse(self.path).query)
                biblioteca.cargar()
                clip = biblioteca._cache["por_id"].get(q.get("id", [""])[0])
                if clip is None:
                    self._json({"error": "Ese clip no está en tu biblioteca"}, 404)
                else:
                    self._json({"molde": roll_seed.molde_de_clip(clip, q.get("voz", ["alta"])[0], int(q.get("desde", ["0"])[0] or 0)),
                                "nombre": clip["n"]})
            elif self.path.split("?")[0] == "/api/secuencia/nueva":
                # Los ajustes de una secuencia nueva (pura), para el botón «+» de la app.
                with ctx.candado:
                    ultima = (ctx.config.get("secuencia") or [{}])[-1]
                self._json(secuencia_nueva(ultima))
            elif self.path.split("?")[0] == "/api/rescate":
                self._json(self._estado_rescate())
            elif self.path.split("?")[0] in ("/pasos", "/pasos.html"):
                # El step sequencer: otra forma de escribir una secuencia de estilo «roll».
                self._estatico((PAGINA.parent / "pasos.html").read_bytes(), "text/html; charset=utf-8", False)
            elif self.path.split("?")[0] in ("/estudio", "/estudio.html"):
                # Yantra Estudio: la línea de tiempo para el PC (goa/web/estudio.html).
                html = (PAGINA.parent / "estudio.html").read_text(encoding="utf-8")
                html = re.sub(r'(href|src)="/app/([^"?]+)"', lambda m: f'{m[1]}="/app/{m[2]}?v={_marca(PAGINA.parent / m[2])}"', html)
                self._estatico(html.encode(), "text/html; charset=utf-8", False)
            elif self.path.split("?")[0] in ("/taller", "/taller.html"):
                html = (PAGINA.parent / "taller.html").read_text(encoding="utf-8")
                html = re.sub(r'(href|src)="/app/([^"?]+)"', lambda m: f'{m[1]}="/app/{m[2]}?v={_marca(PAGINA.parent / m[2])}"', html)
                self._estatico(html.encode(), "text/html; charset=utf-8", False)
            elif self.path.split("?")[0] in ("/pantalla", "/pantalla.html"):
                # Una pantalla (beta 2.0): el tema entero en un solo lugar (goa/web/pantalla.html, goa/obra.py).
                html = (PAGINA.parent / "pantalla.html").read_text(encoding="utf-8")
                html = re.sub(r'(href|src)="/app/([^"?]+)"', lambda m: f'{m[1]}="/app/{m[2]}?v={_marca(PAGINA.parent / m[2])}"', html)
                self._estatico(html.encode(), "text/html; charset=utf-8", False)
            elif self.path.split("?")[0] == "/api/tiempos":
                self._json(self._tiempos_estado())
            elif self.path.split("?")[0] == "/api/obra/otro":
                try:
                    self._obra_otro(parse_qs(urlparse(self.path).query).get("archivo", [""])[0])
                except ValueError as e:
                    self._json({"error": str(e)}, 404)
            elif self.path.split("?")[0] == "/api/obra":
                self._obra_leer()
            elif self.path.split("?")[0] == "/api/estudio":
                with ctx.candado:
                    cfg = ctx.config
                    self._json({"arreglo": ctx.estudio.arreglo, "estado": self._estado_estudio(),
                                "motores": [{"id": m[0], "nombre": m[1], "salida": m[2], "canal": m[3], "tipo": m[4]}
                                            for m in estudio.motores_de(cfg, con_looper=True)]
                                + [{"id": "samples", "nombre": "Samples (Raspberry)", "salida": "DAC", "canal": 1, "tipo": "samples"}],
                                "partes_tema": [{"i": i, "nombre": p.get("nombre", f"Parte {i + 1}"), "compases": p.get("compases", 16)}
                                                for i, p in enumerate(cfg.get("parte", []))],
                                "salidas": sorted({m[2] for m in estudio.motores_de(cfg)} | set(salidas(cfg)) | {(cfg.get("td3") or {}).get("salida") or "TD-3"}), "td3": cfg.get("td3") or {},
                                "escala": mutar.tonalidad_de(cfg).notas, "opciones": estudio.opciones(),
                                "escalas": {k: list(v) for k, v in estudio._escalas().items()}, "notas": list(estudio.NOTAS),
                                "progresiones": {k: v for k, v in pads.PROGRESIONES.items() if k != "aleatoria"},
                                "viajes": [{k: x.get(k) for k in ("nombre", "seccion", "viaje", "cada", "pads", "camino", "escala", "voces", "cromatico")} for x in conjunto.PRESETS],
                                "formas_pad": list(conjunto.PADS),
                                "fills": beats.FILLS, "kit_mc": kit_mc.leer(),
                                "muestras": [[n, nombre] for n, nombre in enumerate(banco_circuit.nombres((ctx.estudio.arreglo or {}).get("banco")))],
                                "bancos": banco_circuit.todos(), "banco_defecto": banco_circuit.POR_DEFECTO,
                                "kit_yantra": [int((cfg.get("bateria") or {}).get(f"sample_d{k}", -1)) for k in (1, 2, 3, 4)],
                                "plantillas": [{"clave": x["clave"], "nombre": x["nombre"], "partes": x["partes"], "compases": x["compases"],
                                                "bpm": x["bpm"]} for x in plantillas_estudio.lista() + [y for y in plantillas.lista() if y["origen"] != "yantra"]],
                                "vestidas": list(plantillas_estudio.PLANTILLAS)})
            elif self.path.split("?")[0] == "/api/estudio/muestras":
                self._json({"muestras": ctx.sampler.lista(), "estado": ctx.sampler.estado(), "dispositivos": ctx.sampler.dispositivos()})
            elif self.path.split("?")[0] == "/api/estudio/muestra":
                # El .wav tal cual, para escucharlo en el navegador del PC.
                nombre = parse_qs(urlparse(self.path).query).get("nombre", [""])[0]
                try:
                    ruta_wav = ctx.sampler.ruta(nombre)
                except ValueError:
                    ruta_wav = None
                if ruta_wav is None:
                    self._json({"error": "No existe ese sample"}, 404)
                else:
                    self._estatico(ruta_wav.read_bytes(), "audio/wav", False)
            elif self.path.split("?")[0] in ("/vivo", "/vivo.html"):
                html = (PAGINA.parent / "vivo.html").read_text(encoding="utf-8")
                html = re.sub(r'(href|src)="/app/([^"?]+)"', lambda m: f'{m[1]}="/app/{m[2]}?v={_marca(PAGINA.parent / m[2])}"', html)
                self._estatico(html.encode(), "text/html; charset=utf-8", False)
            elif self.path.split("?")[0] == "/api/vivo":
                exportar.al_dia()             # lo guardado en el Estudio ya está aquí (sin el candado: lee la tarjeta)
                disponibles = exportar.temas_vivo()
                with ctx.candado:
                    ctx.vivo.cfg = ctx.config
                    r = {"setlist": ctx.vivo.setlist, "disponibles": disponibles, "tema": ctx.vivo.lo_basico(), "estado": self._estado_estudio(ctx.vivo)}
                self._json(r)
            elif self.path.split("?")[0] == "/api/vivo/linea":
                try:
                    self._json(exportar.linea(parse_qs(urlparse(self.path).query).get("archivo", [""])[0]))
                except ValueError as e:
                    self._json({"error": str(e)}, 404)
            elif self.path.split("?")[0] == "/api/vivo/estado":
                with ctx.candado:
                    self._json(dict(self._estado_estudio(ctx.vivo), tema=ctx.vivo.lo_basico()))
            elif self.path.split("?")[0] == "/api/estudio/chequeo":
                with ctx.candado:
                    a = copy.deepcopy(ctx.estudio.arreglo)
                    salidas_ok = {m[2] for m in estudio.motores_de(ctx.config, True)} | set(salidas(ctx.config))
                self._json({"avisos": exportar.chequeo(a, salidas_ok, {m["nombre"] for m in ctx.sampler.lista()}),
                            "vivo": exportar.temas_vivo()})
            elif self.path.split("?")[0] == "/api/estudio/ncs":
                with ctx.candado:
                    a = copy.deepcopy(ctx.estudio.arreglo)
                try:
                    datos = exportar.ncs(a)
                except ValueError as e:
                    self._json({"error": str(e)}, 400)
                else:
                    nombre = re.sub(r"[^\w\- ]", "", a["tema"]["nombre"]) or "Tema"
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Disposition", f'attachment; filename="{nombre}.ncs"')
                    self.send_header("Content-Length", str(len(datos)))
                    self.end_headers()
                    self.wfile.write(datos)
            elif self.path.split("?")[0] == "/api/fm1":
                lib = shrub_modulo.libreria()
                self._json({"opciones": shrub_modulo.opciones(), "parches": lib["parches"], "ajustes": lib["ajustes"]})
            elif self.path.split("?")[0] == "/api/microfreak":
                lib = microfreak.libreria()
                freak = getattr(ctx.puertos, "freak", None)
                self._json({"opciones": microfreak.opciones(), "parches": lib["parches"], "ajustes": lib["ajustes"],
                            "estado": freak.estado() if freak else {}})
            elif self.path.split("?")[0] == "/api/estudio/beats":
                self._json({"beats": libreria_beats.todos()})
            elif self.path.split("?")[0] == "/api/estudio/temas":
                self._json({"temas": estudio.temas()})
            elif self.path.split("?")[0] == "/api/estudio/estado":
                with ctx.candado:
                    self._json(self._estado_estudio())
            elif self.path.split("?")[0] in ("/roll", "/roll.html"):
                # El editor del piano roll (una secuencia de estilo «roll»): página aparte.
                self._estatico((PAGINA.parent / "roll.html").read_bytes(), "text/html; charset=utf-8", False)
            elif self.path.startswith("/app/"):
                # Los archivos de la app (estilo.css y js/*.js), solo de goa/web y sin salir de ahí.
                ruta = (PAGINA.parent / self.path[len("/app/"):].split("?")[0]).resolve()
                tipos = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}
                if PAGINA.parent.resolve() not in ruta.parents or ruta.suffix not in tipos or not ruta.is_file():
                    self.send_error(404)
                    return
                self._estatico(ruta.read_bytes(), tipos[ruta.suffix], "?v=" in self.path)
            elif self.path.startswith("/fuentes/"):
                datos = fuentes.leer(self.path[len("/fuentes/"):])
                if datos is None:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "font/woff2")
                self.send_header("Cache-Control", "public, max-age=31536000, immutable")
                self.send_header("Content-Length", str(len(datos)))
                self.end_headers()
                self.wfile.write(datos)
            elif self.path == "/api/estado":
                with ctx.candado:
                    if ctx.sincronizar():
                        self._guardar_activa()
                    ctx.sincronizar_tocado()
                    estado = ctx.motor.estado()
                    estado["version"] = __version__
                    estado["inicio"] = INICIO
                    estado["rescate_aviso"] = arranque.aviso()
                    estado["deshacer"] = len(ctx.historia)
                    estado["proyecto_al_dia"] = ctx.proyecto_al_dia
                    estado["editando"] = ctx.estado_edicion()
                    estado["version_externa"] = ctx.version_externa
                    if ctx.control is not None:
                        estado["control"] = ctx.control.estado()
                    if ctx.teclado is not None:
                        estado["teclado"] = ctx.teclado.estado()
                    estado["tocado"] = ctx.motor.tocado.estado_app(max(ctx.motor.tick, 0))
                    estado["entrada"] = ctx.entrada
                    estado["salidas"] = {clave: clave in ctx.puertos.abiertos for clave in ctx.puertos.salidas}
                    estado["disponibles"] = _nombres_cortos(ctx.puertos.disponibles)
                    estado["entradas"] = _nombres_cortos(ctx.entradas_disponibles)
                self._json(estado)
            elif self.path == "/api/anclas":
                self._json(anclas.para_app())
            elif self.path == "/api/perfiles":
                self._json({"perfiles": perfiles.para_app()})
            elif self.path == "/api/config":
                with ctx.candado:
                    ctx.sincronizar()
                    self._json(dict(ctx.config, version_base=ctx.version_base, version_externa=ctx.version_externa))
            elif self.path.startswith("/api/patron"):
                # Lo que toca una secuencia ahora (la franja de arriba del editor).
                try:
                    fila = int(self.path.rpartition("sec=")[2])
                except ValueError:
                    fila = -1
                with ctx.candado:
                    m = ctx.motor
                    s = m.secuencias[fila] if 0 <= fila < len(m.secuencias) else None
                    huella = list(getattr(s, "huella", None) or []) if s is not None else []
                    datos = {"corriendo": bool(m.corriendo), "activa": bool(s is not None and s.activa),
                             "largo": s.largo if s is not None else 16, "pasos": huella,
                             "raiz": bool(s is not None and s.disparo in m.disparos and m.disparos[s.disparo].raiz is not None),
                             "ahora": getattr(s, "huella_paso", None) if s is not None and m.corriendo else None}
                self._json(datos)
            elif self.path.startswith("/api/clips/fabrica"):
                # Clips de fábrica (uno por género) de secuencia, bajo o pads.
                motor = self.path.rpartition("motor=")[2] or "secuencia"
                try:
                    self._json({"clips": generos.clips_fabrica(motor)})
                except ValueError:
                    self.send_error(404)
            elif self.path.startswith("/api/molde/azar"):
                # Un molde al azar (🎲): lo arma el motor, la app no repite los pesos.
                estilo = self.path.rpartition("estilo=")[2] or "goa"
                if estilo not in generador.ESTILOS_MOLDE:
                    estilo = "goa"
                self._json({"molde": generador.molde_al_azar(random.Random(), estilo), "estilo": estilo})
            elif self.path.split("?")[0] == "/api/patches_circuit":
                with ctx.candado:
                    self._json(self._estado_patches())
            elif self.path == "/api/muestras_circuit":
                from .muestras_circuit import MUESTRAS
                self._json({"muestras": [[n, MUESTRAS[n]] for n in sorted(MUESTRAS)]})
            elif self.path == "/api/stomp":
                # El pedal: si está conectado, qué tiene cargado y el catálogo de efectos del pack.
                st = ctx.stomp
                self._json({"estado": st.estado() if st else {"conectado": None},
                            "efectos": stomp_efectos.catalogo(), "sets": stomp_efectos.sets()})
            elif self.path == "/api/tema/estilos":
                self._json({"estilos": [{"clave": k, "nombre": f["nombre"], "escalas": list(f["escalas"])}
                                        for k, f in formacion.FORMACIONES.items()]})
            elif self.path == "/api/tema/parecidas":
                with ctx.candado:
                    cfg = copy.deepcopy(ctx.config)
                self._json({"parecidas": [{"a": i, "b": j, "parecido": x} for i, j, x in arcos.parecidas(cfg)],
                            "tipos": arcos.tipos(cfg.get("parte", [])),
                            "arcos": arcos.arcos(arcos.tipos(cfg.get("parte", [])))})
            elif self.path == "/api/plantillas":
                self._json({"plantillas": plantillas.lista()})
            elif urlparse(self.path).path == "/api/actualizacion":
                query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
                canal = query.get("canal", [None])[0]
                try:
                    datos = actualizar.estado(buscar=query.get("buscar") == ["1"], canal=canal)
                except actualizar.ErrorActualizacion as e:
                    datos = dict(actualizar.estado(buscar=False), error=str(e))
                self._json(dict(datos, servicio=actualizar.con_servicio()))
            elif self.path == "/api/proyectos":
                self._json({"proyectos": listar_proyectos(ctx)})
            else:
                self._json({"error": "no existe"}, 404)

        def do_POST(self):
            hilo_secundario()
            largo = int(self.headers.get("Content-Length") or 0)
            if self.path.split("?")[0] == "/api/estudio/muestra/subir":
                # Un .wav crudo (no JSON) desde el PC: ?nombre=…
                if largo > sampler.MAX_BYTES:
                    self._json({"error": "El sample es muy grande (máx. 25 MB)"}, 413)
                    return
                nombre = parse_qs(urlparse(self.path).query).get("nombre", [""])[0]
                try:
                    guardado = ctx.sampler.guardar(nombre, self.rfile.read(largo))
                except ValueError as e:
                    self._json({"error": str(e)}, 400)
                    return
                self._json({"ok": True, "nombre": guardado, "muestras": ctx.sampler.lista()})
                return
            if self.path.split("?")[0] == "/api/patches_circuit/subir":
                # Un .circuittrackspack crudo (no JSON): de ahí salen los 128 patches.
                if largo > MAX_PACK:
                    self._json({"error": "El pack es muy grande (máx. 40 MB)"}, 413)
                    return
                try:
                    leidos = patches_circuit.leer_pack(self.rfile.read(largo))
                    with ctx.candado:
                        patches_circuit.sumar(*leidos)
                        datos = self._estado_patches()
                except (ValueError, OSError) as e:
                    self._json({"error": str(e)}, 400)
                    return
                self._json(dict(datos, ok=True, texto=f"{leidos[0]}: {len(leidos[1])} patches"))
                return
            if largo > (MAX_BIBLIOTECA if self.path in ("/api/biblioteca/subir", "/api/estudio", "/api/obra", "/api/estudio/beats/subir", "/api/fm1/tablas") else MAX_CUERPO):
                self._json({"error": "demasiado grande"}, 413)
                return
            try:
                datos = json.loads(self.rfile.read(largo) or b"{}") if largo else {}
            except ValueError:
                self._json({"error": "JSON inválido"}, 400)
                return
            rescate = {
                "/api/app_ok": self._app_ok,
                "/api/app_error": self._app_error,
                "/api/rescate/version": self._rescate_version,
                "/api/rescate/reiniciar": self._rescate_reiniciar,
                "/api/rescate/panico": self._rescate_panico,
                "/api/rescate/olvidar": self._rescate_olvidar,
            }
            if self.path in rescate:
                # Sin el candado del motor: tienen que funcionar aunque el motor esté trabado.
                try:
                    rescate[self.path](datos)
                except (ValueError, OSError) as e:
                    self._json({"error": str(e)}, 400)
                return
            rutas = {
                "/api/panico": self._panico,
                "/api/config": self._config,
                "/api/roll": self._roll,
                "/api/roll/seed": self._roll_seed,
                "/api/vinculo/seed": self._vinculo_seed,
                "/api/todo_nuevo": self._todo_nuevo,
                "/api/buscar_seed": self._buscar_seed,
                "/api/desarrollar": self._desarrollar,
                "/api/desarrollo": self._desarrollo,
                "/api/desarrollo/partes": self._desarrollo_partes,
                "/api/parte/escena": self._parte_escena,
                "/api/ideas/celda": self._ideas_celda,
                "/api/biblioteca/subir": self._biblioteca_subir,
                "/api/genero": self._genero,
                "/api/fabrica": self._fabrica,
                "/api/limpiar": self._limpiar,
                "/api/escena/restaurar": self._escena_restaurar,
                "/api/secuencia/fabrica": lambda d: self._fabrica(dict(d, motor="secuencia")),
                "/api/deshacer": self._deshacer,
                "/api/ajuste": self._ajuste,
                "/api/tocado": self._tocado,
                "/api/cc": self._cc,
                "/api/control/led": self._control_led,
                "/api/stomp/leer": self._stomp_leer,
                "/api/clip/guardar": self._clip_guardar,
                "/api/clip/borrar": self._clip_borrar,
                "/api/escena/armonia": self._escena_armonia,
                "/api/clip/renombrar": self._clip_renombrar,
                "/api/clip/restaurar": self._clip_restaurar,
                "/api/motor/clip/guardar": self._mclip_guardar,
                "/api/motor/clip/lanzar": self._mclip_lanzar,
                "/api/motor/clip/parar": self._mclip_parar,
                "/api/motor/clip/borrar": self._mclip_borrar,
                "/api/motor/clip/renombrar": self._mclip_renombrar,
                "/api/motor/clip/restaurar": self._mclip_restaurar,
                "/api/lanzar": self._lanzar,
                "/api/clip/soltar": self._clip_soltar,
                "/api/formacion": self._formacion,
                "/api/detener": self._detener,
                "/api/dialogo/clip/guardar": self._dialogo_clip_guardar,
                "/api/dialogo/clip/borrar": self._dialogo_clip_borrar,
                "/api/dialogo/lanzar": self._dialogo_lanzar,
                "/api/dialogo/detener": self._dialogo_detener,
                "/api/escena/guardar": self._escena_guardar,
                "/api/escena/lanzar": self._escena_lanzar,
                "/api/escena/borrar": self._escena_borrar,
                "/api/editar": self._editar,
                "/api/editar/listo": self._editar_listo,
                "/api/editar/descartar": self._editar_descartar,
                "/api/editar/original": self._editar_original,
                "/api/energia": self._energia,
                "/api/piloto": self._piloto,
                "/api/subida": self._subida,
                "/api/bateria/probar": self._probar_bateria,
                "/api/cancion": self._cancion,
                "/api/cancion/plantilla": self._cancion_plantilla,
                "/api/estructura": self._estructura,
                "/api/estudio": self._estudio_guardar,
                "/api/tiempos": self._tiempos,
                "/api/obra": self._obra_guardar,
                "/api/obra/crear": self._obra_crear,
                "/api/obra/ver": self._obra_ver,
                "/api/obra/ir": self._obra_ir,
                "/api/conversacion": self._conversacion,
                "/api/obra/probar": self._obra_probar,
                "/api/obra/pareja": self._obra_pareja,
                "/api/obra/idea": self._obra_idea,
                "/api/estudio/capturar": self._estudio_capturar,
                "/api/estudio/puente": self._estudio_puente,
                "/api/estudio/modo": self._estudio_modo,
                "/api/estudio/partes": self._estudio_partes,
                "/api/estudio/mutar": self._estudio_mutar,
                "/api/estudio/pincel": self._estudio_pincel,
                "/api/estudio/variaciones": self._estudio_variaciones,
                "/api/estudio/armonizar": self._estudio_armonizar,
                "/api/estudio/generar": self._estudio_generar,
                "/api/estudio/nuevo": self._estudio_nuevo,
                "/api/estudio/bateria": self._estudio_bateria,
                "/api/estudio/grabar": self._estudio_grabar,
                "/api/estudio/probar_drum": self._probar_drum,
                "/api/estudio/probar_filtro": self._probar_filtro,
                "/api/estudio/nota": self._estudio_nota,
                "/api/estudio/midi": self._estudio_midi,
                "/api/estudio/kit_mc": self._kit_mc,
                "/api/estudio/instrumento": self._estudio_instrumento,
                "/api/estudio/tocado": self._estudio_tocado,
                "/api/estudio/tocado/clip": self._estudio_tocado_clip,
                "/api/estudio/idea": self._estudio_idea,
                "/api/estudio/formacion": self._estudio_formacion,
                "/api/estudio/juntas": self._estudio_juntas,
                "/api/fm1/generar": self._fm1_generar,
                "/api/fm1/probar": self._fm1_probar,
                "/api/fm1/guardar": self._fm1_guardar,
                "/api/fm1/borrar": self._fm1_borrar,
                "/api/fm1/base": self._fm1_base,
                "/api/fm1/tablas": self._fm1_tablas,
                "/api/microfreak/generar": self._freak_generar,
                "/api/microfreak/probar": self._freak_probar,
                "/api/microfreak/guardar": self._freak_guardar,
                "/api/microfreak/borrar": self._freak_borrar,
                "/api/microfreak/ajustes": self._freak_ajustes,
                "/api/microfreak/ritmo": self._freak_ritmo,
                "/api/estudio/beats/subir": self._beats_subir,
                "/api/estudio/exportar": self._estudio_exportar,
                "/api/vivo/modo": self._vivo_modo,
                "/api/vivo/setlist": self._vivo_setlist,
                "/api/vivo/accion": self._vivo_accion,
                "/api/estudio/vivo/borrar": lambda d: (exportar.borrar_vivo(str(d.get("archivo", ""))), self._json({"ok": True, "vivo": exportar.temas_vivo()})),
                "/api/estudio/circuit_proyecto": self._circuit_proyecto,
                "/api/estudio/delay": self._estudio_delay,
                "/api/circuit/fx": self._circuit_fx,
                "/api/patches_circuit": self._patches_circuit,
                "/api/td3": self._td3,
                "/api/circuit/fx/restaurar": self._circuit_fx_restaurar,
                "/api/estudio/beats/guardar": self._beats_guardar,
                "/api/estudio/beats/borrar": self._beats_borrar,
                "/api/estudio/muestra/borrar": self._muestra_borrar,
                "/api/estudio/muestra/probar": self._muestra_probar,
                "/api/estudio/dac": self._estudio_dac,
                "/api/estudio/dac/tono": lambda d: self._json({"error_audio": ctx.sampler.tono(str(d.get("dispositivo") or "") or None)}),
                "/api/estudio/aprender": self._estudio_aprender,
                "/api/estudio/tema/guardar": self._estudio_tema_guardar,
                "/api/estudio/tema/abrir": self._estudio_tema_abrir,
                "/api/estudio/escuchar": self._estudio_escuchar,
                "/api/tema/evolucionar": self._tema_evolucionar,
                "/api/tema/variar": self._tema_variar,
                "/api/tema/octava": self._tema_octava,
                "/api/tema/tono": self._tema_tono,
                "/api/mapa": self._mapa,
                "/api/mapa/vista": self._mapa_vista,
                "/api/cancion/actualizar": self._cancion_actualizar,
                "/api/parte/nueva": self._parte_nueva,
                "/api/parte/guardar": self._parte_guardar,
                "/api/parte/escuchar": self._parte_escuchar,
                "/api/parte/copiar": self._parte_copiar,
                "/api/parte/apagar": self._parte_apagar,
                "/api/proyecto/guardar": self._proyecto_guardar,
                "/api/proyecto/abrir": self._proyecto_abrir,
                "/api/proyecto/borrar": self._proyecto_borrar,
                "/api/actualizar": self._actualizar,
                "/api/actualizar/anterior": self._actualizar_anterior,
            }
            accion = rutas.get(self.path)
            if accion is None:
                self._json({"error": "no existe"}, 404)
                return
            with ctx.candado:
                ctx.sincronizar()
            try:
                accion(datos)
                if self.headers.get("X-Goa-Control") and self.path != "/api/cc":
                    with ctx.candado:
                        ctx.version_externa += 1   # lo cambió el nanoKONTROL2: la app se recarga
            except FileNotFoundError:
                self._json({"error": "No existe ese proyecto"}, 404)
            except (ConfigError, ValueError, KeyError, IndexError, TypeError, OSError) as e:
                self._json({"error": str(e)}, 400)

        # --- Acciones ---

        # --- Rescate ---

        def _estado_rescate(self):
            try:
                info = actualizar.estado(buscar=False)
            except actualizar.ErrorActualizacion as e:
                info = {"error": str(e)}
            try:
                lista = actualizar.versiones()
            except actualizar.ErrorActualizacion:
                lista = []
            marca = arranque._leer(arranque.MARCA)
            return {"version": __version__, "instalada": info, "versiones": lista, "aviso": arranque.aviso(),
                    "pendiente": marca, "errores_motor": ULTIMOS.lista[-25:], "errores_app": ERRORES_APP[-15:],
                    "servicio": actualizar.con_servicio(), "inicio": INICIO, "ahora": time.time()}

        def _app_ok(self, datos):
            arranque.confirmar()   # la app cargó bien con esta versión: no hace falta volver atrás
            self._json({"ok": True})

        def _app_error(self, datos):
            ERRORES_APP.append({"hora": time.strftime("%H:%M:%S"), "version": __version__,
                                "texto": str(datos.get("mensaje", ""))[:500],
                                "donde": f"{str(datos.get('fuente', ''))[-60:]}:{datos.get('linea', '')}"})
            del ERRORES_APP[:-30]
            log.warning("Error en la app del teléfono: %s (%s:%s)", str(datos.get("mensaje", ""))[:200],
                        str(datos.get("fuente", ""))[-40:], datos.get("linea", ""))
            self._json({"ok": True})

        def _rescate_version(self, datos):
            commit = str(datos.get("commit", ""))
            self._cambiar_version(lambda: actualizar.ir_a(datos_beta.de_la_estable(ctx.ruta_config), commit))

        def _rescate_reiniciar(self, datos):
            if not actualizar.con_servicio():
                raise ValueError("El motor no corre como servicio: reinícialo a mano")
            self._json({"ok": True, "reinicia": True})
            actualizar.reiniciar()

        def _rescate_panico(self, datos):
            # Sin el candado del motor (puede estar trabado): directo a los puertos.
            ctx.puertos.panico()
            self._json({"ok": True})

        def _rescate_olvidar(self, datos):
            arranque.olvidar_aviso()
            self._json({"ok": True})

        def _actualizar(self, datos):
            if not isinstance(datos, dict):
                raise ValueError("Solicitud de actualización inválida")
            canal = datos.get("canal")
            try:
                rama = actualizar.rama_canal(canal) if canal is not None else None
            except actualizar.ErrorActualizacion as e:
                raise ValueError(str(e)) from None
            if rama == actualizar.RESPALDO:
                self._cambiar_version(lambda: actualizar.restaurar_respaldo(datos_beta.de_la_estable(ctx.ruta_config)))
            else:
                self._cambiar_version(lambda: actualizar.actualizar(datos_beta.de_la_estable(ctx.ruta_config), rama=rama))

        def _actualizar_anterior(self, datos):
            self._cambiar_version(lambda: actualizar.anterior(datos_beta.de_la_estable(ctx.ruta_config)))

        def _cambiar_version(self, cambio):
            """Actualiza (o vuelve atrás) y reinicia el motor. Sin systemd que lo vuelva a
            levantar (corriendo a mano), no lo apaga: avisa que hay que reiniciarlo."""
            if not _CAMBIANDO.acquire(blocking=False):
                raise ValueError("Ya se está actualizando")
            try:
                aviso = ctx.guardar_ya()   # que la config quede en la tarjeta antes
                if aviso:
                    raise ValueError("No se pudo guardar la configuración: no actualizo")
                res = cambio()
            except actualizar.ErrorActualizacion as e:
                _CAMBIANDO.release()
                raise ValueError(str(e)) from None
            except Exception:
                _CAMBIANDO.release()
                raise
            reinicia = res.get("cambio", True) and actualizar.con_servicio()
            self._json(dict(res, ok=True, reinicia=reinicia))
            if reinicia:
                log.info("Versión %s instalada desde la app: reinicio el motor", res["version"])
                if res.get("commit_antes"):
                    # Si la versión nueva no logra arrancar la app, vuelve sola (goa/arranque.py).
                    arranque.marcar(res["commit_antes"], res.get("antes", "?"), res["version"])
                actualizar.reiniciar()
            else:
                _CAMBIANDO.release()

        def _stomp_leer(self, datos):
            """Lo que tiene el pedal en el patch cargado (sin el candado del motor: el pedal
            tarda en contestar). Los efectos que no son del pack vienen con fx y sin nombre."""
            st = ctx.stomp
            if st is None or st.salida is None:
                raise ValueError("El pedal no está conectado")
            patch = st.leer_patch()
            if patch is None:
                raise ValueError("El pedal no contestó")
            for p in patch["posiciones"]:
                info = stomp_efectos.efecto(p["fx"]) if p["fx"] else None
                p["nombre"] = info[0] if info else ""
                if info:
                    p["v"] = p["v"][:len(info[2])]
            self._json({"ok": True, "patch": patch})

        def _panico(self, datos):
            with ctx.candado:
                ctx.motor.apagar_todo()
                ctx.puertos.panico()
            self._json({"ok": True})

        def _aplicar(self, nueva, origen=None, estado=None):
            """Aplica y guarda una configuración ya normalizada. Llamar con el candado tomado.
            Con `origen`, el cambio queda en la historia y se puede deshacer."""
            previa = ctx.config
            ctx.motor.aplicar_config(nueva)
            ctx.config = nueva
            if origen:
                historia.anotar(ctx.historia, previa, nueva, origen, estado)
            if hasattr(ctx.puertos, "ruteo"):
                ctx.puertos.ruteo.cambiar(nueva)
                td3.configurar(nueva)
            ctx.puertos.cambiar_salidas(salidas(nueva))
            return self._guardar_activa()

        def _guardar_activa(self):
            ctx.sincronizar_edicion()
            return ctx.pedir_guardado()   # se escribe en otro hilo, sin el candado

        def _responder(self, aviso=None, **extra):
            self._json(dict({"ok": True, "aviso": aviso} if aviso else {"ok": True}, **extra))

        def _config(self, datos):
            if isinstance(datos, dict):
                with ctx.candado:
                    vista = datos.get("version_base")
                    if vista is not None and int(vista) != ctx.version_base:
                        # La canción pasó a otra parte mientras tocabas: lo que mandó la app es
                        # de la parte anterior y la desharía. La app se recarga y lo vuelves a hacer.
                        raise ValueError("La canción pasó a otra parte: vuelve a hacer el cambio")
                    vista = datos.get("version_externa")
                    if vista is not None and int(vista) != ctx.version_externa:
                        # Lo que mandó la app es de antes de que movieras el nanoKONTROL2: lo desharía.
                        raise ValueError("Cambió desde el nanoKONTROL2: vuelve a hacer el cambio")
                    # Las escenas solo cambian con sus botones: una configuración vieja no las borra.
                    datos = dict(datos, escena=ctx.config["escena"])
                    # Lo que moviste a mano de algo que decidía la seed: se suelta (nunca queda bloqueado).
                    datos = copy.deepcopy(datos)
                    sueltos = anclas.soltar_movidos(datos, ctx.config)
            else:
                sueltos = []
            nueva = normalizar(datos)
            Motor(nueva, lambda *a: None)  # valida antes de tocar nada
            with ctx.candado:
                aviso = self._aplicar(nueva, "config")
            # Lo que decide la seed: si cambió algo que la app no tiene (o se soltó un módulo), que se recargue.
            recargar = bool(sueltos) or (isinstance(datos, dict) and anclas.distinto(datos, nueva))
            # La seed escribió un step sequencer: la app trae las notas nuevas (si no, las pisaría al guardar).
            recargar = recargar or any(isinstance(a, dict) and a.get("roll_gen") != b["roll_gen"]
                                       for a, b in zip((datos or {}).get("secuencia") or [], nueva["secuencia"]))
            extra = {"recargar": True} if recargar else {}
            if sueltos:
                extra["sueltos"] = [f"{anclas.NOMBRES[motor]} · {anclas.MOTORES[motor][m][0]}" for motor, m in sueltos]
            self._responder(aviso, **extra)

        def _biblioteca_subir(self, datos):
            """Guarda la biblioteca.json que armó herramientas/biblioteca_midi.py (el cuerpo es el
            archivo tal cual) y rehace las secuencias de estilo biblioteca con los clips nuevos."""
            resumen = biblioteca.guardar(json.dumps(datos))
            with ctx.candado:
                ctx.motor.aplicar_config(ctx.config)
            self._json({"ok": True, "resumen": resumen})

        def _buscar_seed(self, datos):
            """«Otra, buscando…»: una seed para la secuencia que manda la app, dentro del perfil
            (Intro, Groove, Drop, Break, Clímax). No guarda nada: la app pone los cambios y guarda."""
            evitar = [str(x) for x in (datos.get("evitar") or [])][:16]
            fijos = {"pulso": int(datos["pulso"])} if datos.get("pulso") in (1, 2, 4, 8) else None
            self._json(perfiles.buscar(datos.get("sec") or {}, str(datos.get("perfil", "")), evitar, fijos=fijos))

        def _desarrollo(self, datos):
            """{sec, perfil?, variante?}: la idea de la secuencia en una sección (o en las cinco).
            No guarda nada: la app la hace sonar en la secuencia para oírla."""
            sec = datos.get("sec") or {}
            if datos.get("perfil"):
                self._json({"version": perfiles.version(sec, str(datos["perfil"]), int(datos.get("variante", 0) or 0))})
            else:
                self._json({"versiones": perfiles.desarrollar(sec)})

        def _ideas_celda(self, datos):
            """Ideas: cambia un instrumento en la escena de una parte SIN que esa parte suene
            (Circuit parada, u otra parte sonando). {parte, motor: "bajo"|"pads"|"sec<i>", valores}."""
            j, motor = int(datos["parte"]), str(datos["motor"])
            valores = dict(datos.get("valores") or {})
            with ctx.candado:
                if not 0 <= j < len(ctx.config["parte"]):
                    raise ValueError("Esa parte no existe")
                ctx.config = dict(ctx.config, escena=list(ctx.config["escena"]))
                idx = self._escena_de_parte(j)
                d = json.loads(ctx.config["escena"][idx]["datos"])
                for sec, n in self._seccion(d, motor):
                    if n is None:
                        d[sec] = dict(d.get(sec) or {}, **valores)
                    else:
                        lista = d.setdefault("secuencia", [])
                        while len(lista) <= n:
                            lista.append(dict(ctx.config["secuencia"][min(len(lista), len(ctx.config["secuencia"]) - 1)], activa=False))
                        lista[n] = dict(lista[n], **valores)
                        try:   # «La seed también decide»: lo que eligió la seed queda en la escena (se ve en la grilla)
                            anclas.anclar("secuencia", lista[n])
                        except (KeyError, TypeError, ValueError):
                            pass
                        roll_seed.al_dia(lista[n])   # la seed escribe el step sequencer: queda escrito en la escena
                ctx.config["escena"][idx] = dict(ctx.config["escena"][idx], datos=json.dumps(d, ensure_ascii=False, separators=(",", ":")))
                relanzar = self._cambiar_escenas({idx})
                aviso = self._guardar_activa() if relanzar is None else None
            if relanzar is not None:
                self._escena_lanzar({"indice": relanzar, "compases": 1})
                return
            self._json({"ok": True, "aviso": aviso})

        def _parte_escena(self, datos):
            """Ideas: la parte tiene que tener escena propia para guardar lo que cambies en ella
            (si no tiene, se le crea con lo que suena)."""
            j = int(datos["indice"])
            with ctx.candado:
                if not 0 <= j < len(ctx.config["parte"]):
                    raise ValueError("Esa parte no existe")
                ctx.config = dict(ctx.config, escena=list(ctx.config["escena"]))
                antes = ctx.config["parte"][j]["escena"]
                idx = self._escena_de_parte(j)
                if antes < 0:
                    self._cambiar_escenas({idx})
                    aviso = self._guardar_activa()
                else:
                    aviso = None
            self._json({"ok": True, "escena": idx, "aviso": aviso})

        def _desarrollo_partes(self, datos):
            """{fila, sec, partes: [{parte, cambios | null}]}: pone la idea en las escenas de esas partes
            (solo esa secuencia; lo demás de cada escena queda). cambios null = la secuencia calla ahí."""
            fila = int(datos["fila"])
            base = perfiles._limpia(dict(datos.get("sec") or {}))
            with ctx.candado:
                ctx.config = dict(ctx.config, escena=list(ctx.config["escena"]))
                partes = ctx.config["parte"]
                por_escena, cambiadas, choques = {}, set(), set()
                for item in datos.get("partes") or []:
                    j = int(item["parte"])
                    if not 0 <= j < len(partes):
                        continue
                    idx = self._escena_de_parte(j)
                    cambios = item.get("cambios")
                    if idx in por_escena and por_escena[idx][1] != cambios:
                        choques.add(f"{partes[por_escena[idx][0]]['nombre']} y {partes[j]['nombre']}")
                    por_escena[idx] = (j, cambios)
                items = {int(i["parte"]): i for i in datos.get("partes") or []}
                for idx, (j, cambios) in por_escena.items():
                    destino = json.loads(ctx.config["escena"][idx]["datos"])
                    lista = destino.setdefault("secuencia", [])
                    while len(lista) <= fila:
                        lista.append(dict(base, activa=False))
                    item = items.get(j, {})
                    if cambios is None:
                        lista[fila] = dict(lista[fila], activa=False)
                    else:
                        antes = lista[fila]
                        nuevo = dict(base, **cambios, activa=True)
                        if item.get("mantener_activa"):   # Ideas: quién suena en cada parte lo decides tú
                            nuevo["activa"] = bool(antes.get("activa", True))
                        for k in item.get("conservar") or []:   # p. ej. la velocidad que elegiste a mano
                            if k in antes:
                                nuevo[k] = antes[k]
                        lista[fila] = nuevo
                    ctx.config["escena"][idx] = dict(ctx.config["escena"][idx], datos=json.dumps(destino, ensure_ascii=False, separators=(",", ":")))
                    cambiadas.add(idx)
                relanzar = self._cambiar_escenas(cambiadas)
                aviso = self._guardar_activa() if relanzar is None else None
            if relanzar is not None:
                self._escena_lanzar({"indice": relanzar, "compases": 1})
                return
            self._json({"ok": True, "aviso": aviso, "escenas": len(cambiadas),
                        "choques": sorted(choques)})

        def _desarrollar(self, datos):
            """{fila, sec, versiones?}: guarda el desarrollo como clips «Intro · seed», «Groove · seed»…
            (los de igual nombre se reemplazan). versiones: las que elegiste ([{nombre, cambios}])."""
            fila = int(datos["fila"])
            with ctx.candado:
                sec = dict(datos.get("sec") or ctx.config["secuencia"][fila])
            versiones = datos.get("versiones") or perfiles.desarrollar(sec)
            with ctx.candado:
                clips = ctx.config["clip"]
                for v in versiones:
                    nombre = f"{v['nombre']} · {sec.get('seed', '')}"[:40]
                    clip = clip_de(dict(sec, **(v.get("cambios") or {})), nombre, True)
                    v["clip"] = nombre
                    i = next((k for k, c in enumerate(clips) if c.get("nombre") == nombre), None)
                    if i is not None:
                        clips[i] = clip
                    elif len(clips) < MAX_CLIPS:
                        clips.append(clip)
                    else:
                        raise ValueError(f"Máximo {MAX_CLIPS} clips: borra algunos para guardar este desarrollo")
                aviso = self._guardar_activa()
            self._json({"ok": True, "aviso": aviso, "versiones": versiones})

        def _roll(self, datos):
            """El editor del piano roll guarda sus notas (y su estado) en una secuencia, sin
            mandar toda la configuración: así no pisa lo que cambió en otro lado."""
            try:
                fila = int(datos.get("sec", -1))
            except (TypeError, ValueError):
                fila = -1
            with ctx.candado:
                ctx.sincronizar()
                actual = ctx.config
                if not 0 <= fila < len(actual.get("secuencia", [])):
                    raise ValueError("Esa secuencia ya no existe")
                nueva = dict(actual, secuencia=[dict(s) for s in actual["secuencia"]])
            s = nueva["secuencia"][fila]
            s["estilo"] = "roll"
            for k in ("roll", "roll_estado", "recorrido"):
                if k in datos:
                    s[k] = datos[k] if isinstance(datos[k], str) else json.dumps(datos[k], separators=(",", ":"))
            nueva = normalizar(nueva)
            Motor(nueva, lambda *a: None)  # valida antes de tocar nada
            with ctx.candado:
                if fila >= len(ctx.config.get("secuencia", [])):
                    raise ValueError("Esa secuencia ya no existe")
                # Lo demás como está ahora (pudo cambiar mientras validaba): solo cambia esta secuencia.
                final = dict(ctx.config, secuencia=list(ctx.config["secuencia"]))
                final["secuencia"][fila] = dict(final["secuencia"][fila], **{k: nueva["secuencia"][fila][k]
                                                                             for k in ("estilo", "roll", "roll_estado", "recorrido")})
                aviso = self._aplicar(final, "roll")
            self._responder(aviso)

        def _roll_seed(self, datos):
            """La seed escribe el step sequencer / piano roll. {sec, activo?, decide?, otra?}:
            prende o apaga «La seed escribe el patrón», elige qué decide y, con `otra`, pide una
            seed nueva. Devuelve la secuencia (sus notas nuevas) para que el editor las abra."""
            fila = int(datos.get("sec", -1))
            with ctx.candado:
                ctx.sincronizar()
                actual = ctx.config
                if not 0 <= fila < len(actual.get("secuencia", [])):
                    raise ValueError("Esa secuencia ya no existe")
                nueva = dict(actual, secuencia=[dict(s) for s in actual["secuencia"]])
                s = nueva["secuencia"][fila]
                s["estilo"], s["posicion"] = "roll", "todos"
                antes = (s.get("roll_seed"), s.get("roll_decide"))
                if "activo" in datos:
                    s["roll_seed"] = bool(datos["activo"])
                if "decide" in datos:
                    s["roll_decide"] = ",".join(a for a in (datos.get("decide") or []) if a in roll_seed.ASPECTOS)
                if datos.get("otra"):
                    s["seed"] = "%04X-%04X" % (random.randrange(65536), random.randrange(65536))
                if datos.get("seed"):
                    s["seed"] = str(datos["seed"])[:40]
                if datos.get("molde") == "fijar":
                    # Lo que está escrito queda como molde: no cambia nada ahora, la próxima seed
                    # toca su ritmo con otras alturas.
                    if not (s.get("roll") or "").strip():
                        raise ValueError("No hay notas escritas para usar de molde")
                    s["roll_molde"], s["roll_seed"], s["roll_gen"] = s["roll"], True, s.get("seed", "")
                    antes = (s["roll_seed"], s.get("roll_decide"))
                elif datos.get("molde") == "biblioteca":
                    # Un clip de tu biblioteca de MIDIs pasa a ser el molde (y lo escrito ahora).
                    biblioteca.cargar()
                    clip = biblioteca._cache["por_id"].get(str(datos.get("clip", "")))
                    if clip is None:
                        raise ValueError("Ese clip no está en tu biblioteca")
                    molde = roll_seed.molde_de_clip(clip, datos.get("voz", "alta"), int(datos.get("desde", 0) or 0),
                                                    int(datos.get("compases", 4) or 4))
                    if not molde["notas"]:
                        raise ValueError("Ese tramo del clip no tiene notas")
                    texto = json.dumps(molde, separators=(",", ":"))
                    s["roll"], s["roll_molde"], s["roll_seed"], s["roll_gen"] = texto, texto, True, s.get("seed", "")
                    antes = (s["roll_seed"], s.get("roll_decide"))
                    try:   # el editor abre lo nuevo (pierde su figura, no sus favoritas)
                        estado = json.loads(s.get("roll_estado") or "{}")
                        if isinstance(estado, dict) and estado.pop("cur", None) is not None:
                            s["roll_estado"] = json.dumps(estado, separators=(",", ":")) if estado else ""
                    except ValueError:
                        s["roll_estado"] = ""
                elif datos.get("molde") == "quitar":
                    s["roll_molde"] = ""
                if s.get("roll_seed") and (datos.get("otra") or datos.get("seed") or (s["roll_seed"], s["roll_decide"]) != antes):
                    s["roll_gen"] = ""   # que la seed vuelva a escribir
                nueva = normalizar(nueva)
                Motor(nueva, lambda *a: None)  # valida antes de tocar nada
                aviso = self._aplicar(nueva, "roll_seed")
                s = nueva["secuencia"][fila]
            self._responder(aviso, sec={k: s[k] for k in ("seed", "roll", "roll_estado", "recorrido", "roll_seed", "roll_decide", "roll_gen", "roll_molde")})

        def _todo_nuevo(self, datos):
            """Ideas: «Otra» rehace la secuencia entera con una seed (estilo, figura y todos sus
            parámetros, o un step sequencer escrito por la seed), sin salir del beat. {sec, seed?,
            pulso?} (pulso: la velocidad que elegiste a mano). No guarda: la app pone los cambios."""
            sec = datos.get("sec") or {}
            seed = str(datos.get("seed") or "")[:40] or "%04X-%04X" % (random.randrange(65536), random.randrange(65536))
            fijos = {"pulso": int(datos["pulso"])} if datos.get("pulso") in (1, 2, 4, 8) else None
            base = normalizar({"secuencia": [sec]})["secuencia"][0] if sec else {}
            cambios = anclas.todo_nuevo(base, seed, fijos)
            final = normalizar({"secuencia": [dict(base, **cambios)]})["secuencia"][0]   # el step sequencer queda escrito
            for k in ("roll", "roll_gen", "recorrido", "roll_estado", "posicion"):
                cambios[k] = final[k]
            nombre = final["estilo"] if final["estilo"] not in ("clasico", "psytrance") else f"{final['estilo']} · {final.get('figura', '')}"
            vel = {1: "", 2: " · ½", 4: " · ¼", 8: " · ⅛"}.get(final["pulso"], "")
            self._json({"ok": True, "seed": seed, "cambios": cambios,
                        "resumen": ("step sequencer escrito por la seed" if final["estilo"] == "roll" else nombre) + vel})

        def _vinculo_seed(self, datos):
            """Relación: los ajustes que elige una seed (solo los que tienen su casilla). No
            guarda: la app los pone y guarda."""
            seed = str(datos.get("seed") or "")[:40] or "%04X-%04X" % (random.randrange(65536), random.randrange(65536))
            decide = [d for d in (datos.get("decide") or []) if d in vinculo.AJUSTES]
            self._json({"ok": True, "seed": seed, "ajustes": vinculo.de_la_seed(seed, decide=decide)})

        def _genero(self, datos):
            """Aplica un perfil de género: a todo, o a un motor (parte = pads, dialogo o secuencia + indice)."""
            genero = str(datos.get("genero", ""))
            with ctx.candado:
                nueva = generos.aplicar(ctx.config, genero, datos.get("parte"), datos.get("indice"))
                if datos.get("base"):   # desde la pestaña Armonía: también es la armonía del tema
                    nueva["armonia_tema"] = dict(nueva["musica"])
                nueva = normalizar(nueva)
                Motor(nueva, lambda *a: None)  # valida antes de tocar nada
                aviso = self._aplicar(nueva, "genero")
            self._responder(aviso, genero=genero)

        def _fabrica(self, datos):
            """Restaurar ajustes de fábrica de un motor (pads, bajo, una secuencia, diálogo, FX
            o texturas). Lo pesado (copiar, normalizar, validar) va fuera del candado."""
            motor = str(datos.get("motor", ""))
            fila = int(datos.get("fila", 0))
            for _ in range(3):
                with ctx.candado:
                    actual = ctx.config
                nueva = normalizar(fabrica_motor(actual, motor, fila))
                if not historia.cambios(actual, nueva):
                    # Ya estaba de fábrica: solo vuelve el patrón a su base, sin sumar un paso.
                    with ctx.candado:
                        ctx.motor.reiniciar_motor(motor, fila)
                    self._responder(None, igual=True)
                    return
                Motor(nueva, lambda *a: None)  # valida antes de tocar nada
                with ctx.candado:
                    if ctx.config is not actual:
                        continue  # algo cambió mientras tanto: vuelvo a armarla
                    # Una foto de lo que ya mutó, para que Deshacer lo devuelva tal cual sonaba.
                    if motor == "secuencia":
                        estado = {"secuencia": (fila, ctx.motor.estado_secuencia(fila))}
                    elif motor == "bajo":
                        estado = {"bajo": ctx.motor.estado_bajo()}
                    else:
                        estado = None
                    aviso = self._aplicar(nueva, "fabrica", estado)
                    ctx.motor.reiniciar_motor(motor, fila)   # también deshace lo que ya había mutado
                self._responder(aviso)
                return
            raise ValueError("La configuración cambió mientras restauraba: vuelve a intentarlo")

        def _ajuste(self, datos):
            """Cambia unos pocos valores sueltos ({cambios: [[sección, fila o null, clave, valor]]}),
            sin mandar toda la configuración: es lo que usa el nanoKONTROL2. Armar y normalizar
            va fuera del candado; adentro solo se aplica. Faders y perillas (`juntar`) se
            juntan en un solo paso de deshacer, como un deslizador de la app."""
            cambios = datos["cambios"]
            for _ in range(3):
                with ctx.candado:
                    actual = ctx.config
                nueva = copia.config(actual)
                for seccion, fila, clave, valor in cambios:
                    if seccion not in historia.SECCIONES and seccion != "secuencia":
                        raise ValueError(f"No se puede cambiar {seccion!r} así")
                    destino = nueva[seccion][int(fila)] if seccion == "secuencia" else nueva[seccion]
                    if clave not in destino:
                        raise ValueError(f"{seccion} no tiene {clave!r}")
                    destino[clave] = valor
                    # Lo que mueves nunca queda bloqueado por la seed: se suelta su módulo.
                    if seccion == "secuencia" or seccion in anclas.MOTORES:
                        anclas.soltar(seccion, destino, clave)
                    elif seccion in ("llamada", "respuesta"):
                        anclas.soltar("dialogo", nueva["dialogo"], f"{seccion}.{clave}")
                nueva = normalizar(nueva)
                with ctx.candado:
                    if ctx.config is not actual:
                        continue
                    aviso = self._aplicar(nueva, "config" if datos.get("juntar") else "ajuste")
                self._responder(aviso)
                return
            raise ValueError("La configuración cambió mientras ajustaba: vuelve a intentarlo")

        def _tocado(self, datos):
            """Grabar, parar, seguir o borrar el loop de lo que tocas en la MicroFreak."""
            with ctx.candado:
                ctx.motor.tocado.accion(str(datos.get("accion")), max(ctx.motor.tick, 0), datos.get("pasos"))
                ctx.sincronizar_tocado()
                estado = ctx.motor.tocado.estado_app(max(ctx.motor.tick, 0))
            self._responder(tocado=estado)

        def _cc(self, datos):
            """Un CC directo al sinte de un motor (volumen, filtro), sin tocar la configuración."""
            pedida = str(datos["salida"])
            abiertas = list(getattr(ctx.puertos, "abiertos", {}) or {})
            clave = pedida if pedida in abiertas else next(
                (k for k in abiertas if pedida.lower() in k.lower() or k.lower() in pedida.lower()), None)
            if abiertas and clave is None:
                # Antes se perdía en silencio: ahora dice qué salidas tiene abiertas Yantra.
                raise ValueError(f"La salida «{pedida}» no está abierta. Abiertas: {', '.join(abiertas)}")
            with ctx.candado:
                ctx.puertos.enviar(clave or pedida, "control_change", int(datos["canal"]) - 1,
                                   max(0, min(127, int(datos["cc"]))), max(0, min(127, int(datos["valor"]))))
            self._responder(salida=clave or pedida)

        def _control_led(self, datos):
            """Pone el nanoKONTROL2 en LED Mode = External (sin el Kontrol Editor de Korg):
            le escribe la escena de fábrica con ese modo. Fuera del candado del motor: tarda
            casi un segundo y el reloj no puede esperar."""
            import mido
            from . import nano
            from .main import buscar_puerto
            with ctx.candado:
                c = dict(ctx.config["control"])
            clave = c["puerto"]
            abierto = ctx.puertos.abiertos.get(clave)
            if abierto is not None and not isinstance(abierto, str):
                with ctx.puertos.envio(clave):
                    nano.led_externo(abierto, c["canal"])
                nombre = abierto.name
            else:
                nombre = buscar_puerto(mido.get_output_names(), clave)
                if not nombre:
                    raise ValueError(f"No encuentro el nanoKONTROL2 ({clave}): revisa el cable USB")
                try:
                    with mido.open_output(nombre) as puerto:
                        nano.led_externo(puerto, c["canal"])
                except OSError as e:
                    raise ValueError(f"No pude abrir el nanoKONTROL2: {e}") from None
            log.info("nanoKONTROL2 en LED Mode External (%s)", nombre)
            self._responder()

        def _deshacer(self, datos):
            """Deshace el último paso (un cambio de controles, un género o un «fábrica»).
            Lo pesado va fuera del candado: adentro solo se toma el paso y se aplica."""
            while True:
                with ctx.candado:
                    if ctx.sincronizar():
                        self._guardar_activa()
                    if not ctx.historia:
                        raise ValueError("No hay nada que deshacer")
                    paso = ctx.historia.pop()
                    actual = ctx.config
                if historia.cambios(paso["antes"], paso["despues"]):
                    break  # un paso que no cambiaba nada (la app mandó lo mismo) se salta
            try:
                nueva, que = historia.deshacer(paso, actual)
                nueva = normalizar(nueva)
                Motor(nueva, lambda *a: None)  # valida antes de tocar nada
            except historia.Conflicto as e:
                raise ValueError(str(e)) from None
            with ctx.candado:
                if ctx.config is not actual:
                    ctx.historia.append(paso)  # cambió algo justo ahora: el paso sigue ahí
                    raise ValueError("Cambió algo mientras deshacía: vuelve a tocar Deshacer")
                aviso = self._aplicar(nueva)
                estado = paso.get("estado") or {}
                if "secuencia" in estado:
                    ctx.motor.volver_estado_secuencia(*estado["secuencia"])
                if "bajo" in estado:
                    ctx.motor.volver_estado_bajo(estado["bajo"])
                quedan = len(ctx.historia)
            self._responder(aviso, deshecho=que, quedan=quedan)

        def _cambiar_fila(self, fila, nueva):
            """Cambia una secuencia sin tocar la configuración de antes (la historia la recuerda
            tal como estaba: así sabe si un clip cambió la fila después de un paso)."""
            filas = list(ctx.config["secuencia"])
            filas[fila] = nueva
            ctx.config = dict(ctx.config, secuencia=filas)

        def _clip_guardar(self, datos):
            """{fila, nombre, variante=true, indice?}: con indice guarda lo que suena encima de ese clip."""
            with ctx.candado:
                fila = int(datos["fila"])
                secuencia = ctx.config["secuencia"][fila]
                clips = ctx.config["clip"]
                if datos.get("indice") is not None:
                    i = int(datos["indice"])
                    nombre = str(datos.get("nombre") or clips[i]["nombre"])
                    clips[i] = clip_de(secuencia, nombre, datos.get("variante", clips[i].get("con_variante", True)))
                else:
                    if len(clips) >= MAX_CLIPS:
                        raise ValueError(f"Máximo {MAX_CLIPS} clips")
                    clips.append(clip_de(secuencia, str(datos.get("nombre", "")), datos.get("variante", True)))
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _escena_armonia(self, datos):
            """{escena, propia}: la escena (parte) sigue la armonía del tema o tiene la suya. Si es la
            que suena y pasa a seguir el tema, suena la del tema desde el próximo compás."""
            with ctx.candado:
                i = int(datos["escena"])
                lista = [dict(e) for e in ctx.config["escena"]]
                lista[i]["armonia_propia"] = bool(datos.get("propia"))
                ctx.config["escena"] = lista
                ctx.motor.base["escena"] = copy.deepcopy(lista)
                if ctx.editando is not None and ctx.editando["escena"] == i:
                    ctx.editando["original"] = dict(ctx.editando["original"], armonia_propia=lista[i]["armonia_propia"])
                if not lista[i]["armonia_propia"] and ctx.config["forma"]["escena"] == i and ctx.config["musica"] != ctx.config["armonia_tema"]:
                    nueva = copia.config(ctx.config)
                    nueva["musica"] = dict(ctx.config["armonia_tema"])
                    aviso = self._aplicar(normalizar(nueva))
                else:
                    aviso = self._guardar_activa()
            self._responder(aviso)

        def _clip_borrar(self, datos):
            with ctx.candado:
                del ctx.config["clip"][int(datos["indice"])]
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _clip_renombrar(self, datos):
            with ctx.candado:
                clip = ctx.config["clip"][int(datos["indice"])]
                clip["nombre"] = str(datos.get("nombre", "")).strip()[:40] or clip["nombre"]
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _clip_restaurar(self, datos):
            """Deshacer un borrado: vuelve a poner el clip en su lugar."""
            with ctx.candado:
                clips = ctx.config["clip"]
                if len(clips) >= MAX_CLIPS:
                    raise ValueError(f"Máximo {MAX_CLIPS} clips")
                clip = normalizar(dict(ctx.config, clip=[datos["clip"]]))["clip"][0]
                clips.insert(max(0, min(len(clips), int(datos.get("indice", len(clips))))), clip)
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _lanzar(self, datos):
            with ctx.candado:
                fila = int(datos["fila"])
                if datos.get("fabrica"):
                    clip = generos.clip_fabrica("secuencia", str(datos["fabrica"]))
                else:
                    clip = ctx.config["clip"][int(datos["clip"])]
                fila_cfg = ctx.config["secuencia"][fila]
                nueva = clip_aplicado(fila_cfg, clip)
                ctx.motor.lanzar(fila, nueva, clip["nombre"])
                self._cambiar_fila(fila, nueva)
                aviso = self._guardar_activa()
            self._responder(aviso)

        # --- Clips del bajo, los pads y el diálogo: igual que los de una secuencia ---
        # Tocar uno entra en el próximo compás, prende el motor, el motor recuerda su nombre y no
        # queda en la historia (como /api/lanzar). Salida, canal y nota larga se quedan.
        LISTAS = dict(LISTA_CLIPS, dialogo="clip_dialogo")

        def _mlista(self, datos):
            motor = str(datos.get("motor", ""))
            if motor not in self.LISTAS:
                raise ValueError(f"Motor sin clips: {motor!r}")
            return motor, ctx.config[self.LISTAS[motor]]

        def _mclip_nuevo(self, motor, nombre, variante):
            if motor == "dialogo":
                return clip_de_dialogo(ctx.config, nombre, variante)
            return clip_de_motor(ctx.config, motor, nombre, variante)

        def _mclip_guardar(self, datos):
            """{motor, nombre, variante=true, indice?}: con indice guarda lo que suena encima."""
            with ctx.candado:
                motor, clips = self._mlista(datos)
                if datos.get("indice") is not None:
                    i = int(datos["indice"])
                    clips[i] = self._mclip_nuevo(motor, str(datos.get("nombre") or clips[i]["nombre"]),
                                                 datos.get("variante", clips[i].get("con_variante", True)))
                else:
                    if len(clips) >= MAX_CLIPS:
                        raise ValueError(f"Máximo {MAX_CLIPS} clips")
                    clips.append(self._mclip_nuevo(motor, str(datos.get("nombre", "")), datos.get("variante", True)))
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _mclip_lanzar(self, datos):
            """{motor, clip: i} o {motor, fabrica: género}."""
            with ctx.candado:
                motor, clips = self._mlista(datos)
                clip = generos.clip_fabrica(motor, str(datos["fabrica"])) if datos.get("fabrica") else clips[int(datos["clip"])]
                if motor == "dialogo":
                    dialogo, llamada, respuesta = dialogo_con_clip(ctx.config, clip)
                    ctx.motor.lanzar_dialogo(dialogo, llamada, respuesta, clip["nombre"])
                    ctx.config = dict(ctx.config, dialogo=dialogo, llamada=llamada, respuesta=respuesta)
                    if hasattr(ctx.puertos, "ruteo"):
                        ctx.puertos.ruteo.cambiar(ctx.config)
                        td3.configurar(ctx.config)
                    ctx.puertos.cambiar_salidas(salidas(ctx.config))
                    aviso = self._guardar_activa()
                else:
                    nueva = copia.config(ctx.config)
                    nueva[motor] = dict(con_clip_de_motor(nueva[motor], clip), activo=True)
                    nueva = normalizar(nueva)
                    Motor(nueva, lambda *a: None)  # valida antes de tocar nada
                    aviso = self._aplicar(nueva)
                    ctx.motor.clip_motor[motor] = clip["nombre"]
            self._responder(aviso)

        def _mclip_parar(self, datos):
            """Calla el motor en el próximo compás (como «Parar» en una fila de secuencias)."""
            with ctx.candado:
                motor, _ = self._mlista(datos)
                if motor == "dialogo":
                    ctx.motor.detener_dialogo()
                    ctx.config = dict(ctx.config, dialogo=dict(ctx.config["dialogo"], activo=False))
                    aviso = self._guardar_activa()
                else:
                    nueva = copia.config(ctx.config)
                    nueva[motor] = dict(nueva[motor], activo=False)
                    aviso = self._aplicar(normalizar(nueva))
                    ctx.motor.clip_motor[motor] = None
            self._responder(aviso)

        def _mclip_borrar(self, datos):
            with ctx.candado:
                _, clips = self._mlista(datos)
                del clips[int(datos["indice"])]
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _mclip_renombrar(self, datos):
            with ctx.candado:
                _, clips = self._mlista(datos)
                clip = clips[int(datos["indice"])]
                clip["nombre"] = str(datos.get("nombre", "")).strip()[:40] or clip["nombre"]
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _mclip_restaurar(self, datos):
            with ctx.candado:
                motor, clips = self._mlista(datos)
                if len(clips) >= MAX_CLIPS:
                    raise ValueError(f"Máximo {MAX_CLIPS} clips")
                lista = self.LISTAS[motor]
                clip = normalizar(dict(ctx.config, **{lista: [datos["clip"]]}))[lista][0]
                clips.insert(max(0, min(len(clips), int(datos.get("indice", len(clips))))), clip)
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _formacion(self, datos):
            """Formación: una seed para los motores marcados, con roles que se complementan
            (goa/formacion.py). Se calcula fuera del candado (simula varias combinaciones: el
            reloj no se traba) y se aplica de una vez a lo que suena: queda en la escena que suena
            y se puede deshacer."""
            seed = str(datos.get("seed") or "").strip()[:24]
            motores = [str(m) for m in (datos.get("motores") or [])]
            if not seed:
                raise ValueError("Falta la seed de la formación")
            with ctx.candado:
                base = copy.deepcopy(ctx.config)
            cfg, roles, nombre, puntos, detalle = formacion.armar(base, seed, motores)
            with ctx.candado:
                # Lo que cambió mientras calculaba (otra app, el nano) se conserva fuera de la formación.
                actual = copy.deepcopy(ctx.config)
                for mid in roles:
                    if mid.startswith("sec"):
                        i = int(mid[3:])
                        if i < len(actual["secuencia"]):
                            actual["secuencia"][i] = cfg["secuencia"][i]
                    else:
                        actual[mid] = cfg[mid]
                        if mid == "dialogo":
                            actual["llamada"], actual["respuesta"] = cfg["llamada"], cfg["respuesta"]
                actual["formacion"] = cfg["formacion"]
                aviso = self._aplicar(normalizar(actual), "formacion")
            self._responder(aviso, nombre=nombre, roles=formacion.describir(roles, cfg), puntaje=puntos, detalle=detalle)

        def _clip_soltar(self, datos):
            """«Sin clip»: la fila (o el bajo, los pads, el diálogo) deja de estar atada al clip
            que cargaste. No cambia nada de lo que suena: desde ahí sigues libre (seeds, estilos)."""
            with ctx.candado:
                if datos.get("motor"):
                    motor = str(datos["motor"])
                    if motor == "dialogo":
                        ctx.motor.dialogo.clip = None
                    elif motor in ctx.motor.clip_motor:
                        ctx.motor.clip_motor[motor] = None
                    else:
                        raise ValueError(f"Motor sin clips: {motor!r}")
                else:
                    fila = int(datos["fila"])
                    if not 0 <= fila < len(ctx.motor.secuencias):
                        raise ValueError("Fila inexistente")
                    ctx.motor.secuencias[fila].clip = None
            self._responder()

        def _detener(self, datos):
            with ctx.candado:
                fila = int(datos["fila"])
                ctx.motor.detener(fila)
                self._cambiar_fila(fila, dict(ctx.config["secuencia"][fila], activa=False))
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _dialogo_clip_guardar(self, datos):
            with ctx.candado:
                if len(ctx.config["clip_dialogo"]) >= MAX_CLIPS:
                    raise ValueError(f"Máximo {MAX_CLIPS} clips de diálogo")
                ctx.config["clip_dialogo"].append(clip_de_dialogo(ctx.config, str(datos.get("nombre", ""))))
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _dialogo_clip_borrar(self, datos):
            with ctx.candado:
                del ctx.config["clip_dialogo"][int(datos["indice"])]
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _dialogo_lanzar(self, datos):
            self._mclip_lanzar(dict(datos, motor="dialogo"))

        def _dialogo_detener(self, datos):
            with ctx.candado:
                ctx.motor.detener_dialogo()
                ctx.config = dict(ctx.config, dialogo=dict(ctx.config["dialogo"], activo=False))
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _escena_guardar(self, datos):
            """Guarda cómo suena todo ahora como escena (nueva, o encima de `indice`)."""
            with ctx.candado:
                escenas = ctx.config["escena"]
                escena = forma.escena_de(ctx.config, str(datos.get("nombre", "")))
                indice = datos.get("indice")
                if indice is None:
                    if len(escenas) >= forma.MAX_ESCENAS:
                        raise ValueError(f"Máximo {forma.MAX_ESCENAS} escenas")
                    escenas.append(escena)
                    indice = len(escenas) - 1
                else:
                    indice = int(indice)
                    escena = forma.escena_de(ctx.config, str(datos.get("nombre") or escenas[indice]["nombre"]), escenas[indice])
                    escenas[indice] = escena
                ctx.config["forma"]["escena"] = indice
                ctx.motor.base["forma"]["escena"] = indice
                ctx.motor.base["escena"] = copy.deepcopy(escenas)  # la canción usa la escena recién guardada
                aviso = self._guardar_activa()
            self._responder(aviso, indice=indice)

        def _escena_lanzar(self, datos):
            """Pasa a una escena en los compases de transición (desde el próximo compás)."""
            # Armar y validar va fuera del candado (el reloj no espera); adentro solo se lanza.
            indice = int(datos["indice"])
            for _ in range(3):
                with ctx.candado:
                    actual = ctx.config
                nueva = normalizar(forma.mezclar(actual, actual["escena"][indice]))
                if datos.get("editar") and forma.solo_armonia(actual["escena"][indice]):
                    # Entrar a una parte de solo armonía (mapa): arranca con lo que venía sonando,
                    # con su armonía, y desde ahí la vas evolucionando.
                    lista = list(nueva["escena"])
                    lista[indice] = forma.escena_de(nueva, lista[indice]["nombre"], lista[indice])
                    nueva["escena"] = lista
                nueva["forma"]["escena"] = indice
                compases = int(datos.get("compases") or nueva["forma"]["transicion"])
                Motor(nueva, lambda *a: None)  # valida antes de tocar nada
                if datos.get("editar"):
                    nueva["forma"]["piloto"] = False   # editando, el piloto no mueve nada por su cuenta
                with ctx.candado:
                    if ctx.config is not actual:
                        continue
                    if ctx.editando is not None and (datos.get("editar") or ctx.editando["escena"] != indice):
                        ctx.editando = None   # otra escena: lo de la anterior ya quedó guardado en ella
                    ctx.motor.lanzar_escena(nueva, compases, indice)
                    ctx.config = nueva
                    if hasattr(ctx.puertos, "ruteo"):
                        ctx.puertos.ruteo.cambiar(nueva)
                        td3.configurar(nueva)
                    ctx.puertos.cambiar_salidas(salidas(nueva))
                    if datos.get("editar"):
                        ctx.editando = {"escena": indice, "original": copy.deepcopy(nueva["escena"][indice])}
                        ctx.historia.clear()   # deshacer no vuelve a antes de entrar (para eso, «Descartar»)
                    else:
                        ctx.seguir(indice)     # lo que muevas mientras suena queda en ella
                    aviso = self._guardar_activa()
                self._responder(aviso, **({"original": ctx.editando["original"]["datos"]} if datos.get("editar") else {}))
                return
            raise ValueError("La configuración cambió mientras lanzaba la escena: vuelve a intentarlo")

        def _editar(self, datos):
            """Entra a editar una escena (o la de una parte): suena, y lo que muevas queda en ella."""
            with ctx.candado:
                if ctx.config["cancion"]["activa"]:
                    raise ValueError("Apaga el modo canción para editar: en él, lo que suena lo decide la canción")
                if datos.get("parte") is not None:
                    p = ctx.config["parte"][int(datos["parte"])]
                    if p["escena"] < 0:   # parte sin escena: se la crea con lo que suena ahora
                        if len(ctx.config["escena"]) >= forma.MAX_ESCENAS:
                            raise ValueError(f"Ya hay {forma.MAX_ESCENAS} escenas: elige una que ya exista para esta parte")
                        ctx.config["escena"].append(forma.escena_de(ctx.config, p["nombre"]))
                        p["escena"] = len(ctx.config["escena"]) - 1
                        ctx.motor.base["escena"] = copy.deepcopy(ctx.config["escena"])
                        ctx.motor.base["parte"] = copy.deepcopy(ctx.config["parte"])
                    indice = p["escena"]
                else:
                    indice = int(datos["escena"])
                if not 0 <= indice < len(ctx.config["escena"]):
                    raise ValueError("Esa escena no existe")
            self._escena_lanzar({"indice": indice, "compases": 1, "editar": True})

        def _editar_listo(self, datos):
            """Sale de «Editar», pero lo que muevas sigue quedando en la escena que suena."""
            with ctx.candado:
                ctx.editando = None
                ctx.seguir(ctx.config["forma"].get("escena"))
            self._responder()

        def _editar_original(self, datos):
            with ctx.candado:
                ed = ctx.editando
                self._json({"ok": True, "original": ed["original"]["datos"] if ed else None})

        def _editar_descartar(self, datos):
            """Vuelve la escena a como estaba al entrar a editar, y la hace sonar así."""
            with ctx.candado:
                ed = ctx.editando
                if ed is None:
                    raise ValueError("No estás editando ninguna escena")
                i = ed["escena"]
                lista = list(ctx.config["escena"])
                lista[i] = ed["original"]
                ctx.editando = None
                ctx.config = dict(ctx.config, escena=lista)
                ctx.motor.base["escena"] = copy.deepcopy(lista)
            self._escena_lanzar({"indice": i, "compases": 1})

        def _escena_restaurar(self, datos):
            """Deshacer de «Borrar escena»: vuelven la lista de escenas y las partes como estaban."""
            with ctx.candado:
                prueba = normalizar(dict(ctx.config, escena=list(datos["escena"]), parte=list(datos["parte"])))
                ctx.editando = None
                ctx.config["escena"], ctx.config["parte"] = prueba["escena"], prueba["parte"]
                ctx.motor.base["parte"] = copy.deepcopy(ctx.config["parte"])
                ctx.motor.base["escena"] = copy.deepcopy(ctx.config["escena"])
                aviso = self._guardar_activa()
            self._responder(aviso)

        @staticmethod
        def _config_limpia(actual):
            """Todos los motores y las secuencias a fábrica y callados (quedan salidas y canales)."""
            nueva = dict(actual)
            for motor in MOTORES_FABRICA:
                nueva = fabrica_motor(nueva, motor)
            for seccion in ("pads", "bajo", "dialogo", "fx", "texturas", "looper", "tocado", "obertura", "circuit"):
                nueva[seccion] = dict(nueva[seccion], activo=False)
            nueva["secuencia"] = [dict(fabrica_secuencia(s), activa=False) for s in actual["secuencia"]]
            return normalizar(nueva)

        def _limpiar(self, datos):
            """Limpiar lo que suena (o la parte que editas): todos los motores y las secuencias
            vuelven a sus valores de fábrica y quedan callados. Quedan sus salidas y canales.
            Se puede deshacer."""
            with ctx.candado:
                actual = ctx.config
            nueva = self._config_limpia(actual)
            Motor(nueva, lambda *a: None)  # valida antes de tocar nada
            with ctx.candado:
                aviso = self._aplicar(nueva, "limpiar")
                for fila in range(len(nueva["secuencia"])):
                    ctx.motor.reiniciar_secuencia(fila)
                ctx.motor.reiniciar_bajo()
                ctx.motor.reiniciar_dialogo()
            self._responder(aviso)

        def _escena_borrar(self, datos):
            with ctx.candado:
                indice = int(datos["indice"])
                ed = ctx.editando
                if ed is not None:
                    if ed["escena"] == indice:
                        ctx.editando = None
                    elif ed["escena"] > indice:
                        ed["escena"] -= 1
                del ctx.config["escena"][indice]
                for p in ctx.config["parte"]:  # las partes de la canción siguen apuntando bien
                    p["escena"] = -1 if p["escena"] == indice else p["escena"] - (1 if p["escena"] > indice else 0)
                ctx.motor.base["parte"] = copy.deepcopy(ctx.config["parte"])
                ctx.motor.base["escena"] = copy.deepcopy(ctx.config["escena"])
                actual = ctx.config["forma"]["escena"]
                ctx.config["forma"]["escena"] = -1 if actual == indice else actual - (1 if actual > indice else 0)
                ctx.motor.base["forma"]["escena"] = ctx.config["forma"]["escena"]
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _energia(self, datos):
            """Solo la energía (el control grande de Tocar): llega de a poco, sin mandar toda la configuración."""
            with ctx.candado:
                ctx.config["forma"]["energia"] = max(0.0, min(1.0, float(datos["energia"])))
                ctx.config["forma"]["piloto"] = False  # tomas el control: el piloto se apaga
                ctx.motor.aplicar_config(ctx.config)
                aviso = self._guardar_activa()
            self._responder(aviso)

        # --- Modo canción ---

        def _cancion(self, datos):
            """Prende o apaga el modo canción, cambia qué pasa al final o salta a una parte."""
            with ctx.candado:
                c = ctx.config["cancion"]
                if "activa" in datos:
                    c["activa"] = bool(datos["activa"])
                    if c["activa"]:
                        ctx.config["forma"]["piloto"] = False  # la canción manda sobre el piloto
                if "al_final" in datos:
                    if datos["al_final"] not in ("repetir", "quedarse"):
                        raise ValueError("Opción desconocida")
                    c["al_final"] = datos["al_final"]
                if "nombre" in datos:
                    c["nombre"] = str(datos["nombre"]).strip()[:40] or c["nombre"]
                if "loop" in datos:
                    # [desde, hasta] (partes, desde 0) o null para quitarlo. Vale desde el próximo Play.
                    if datos["loop"] is None:
                        c["loop_desde"] = c["loop_hasta"] = -1
                    else:
                        d, h = (int(x) for x in datos["loop"])
                        if not 0 <= d <= h < len(ctx.config["parte"]):
                            raise ValueError("Ese loop no calza con las partes")
                        c["loop_desde"], c["loop_hasta"] = d, h
                ctx.motor.aplicar_config(ctx.config)
                if datos.get("saltar") is not None:
                    ctx.motor.saltar_parte(int(datos["saltar"]))
                if datos.get("quedarse"):
                    ctx.motor.quedarse_parte(int(datos["quedarse"]))
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _cancion_plantilla(self, datos):
            """Reemplaza las partes de la canción por las de una plantilla (sin escenas: las eliges tú)."""
            clave = str(datos.get("clave", ""))
            if clave != "blanco" and clave not in plantillas.todas():
                raise ValueError("Esa plantilla no existe")
            with ctx.candado:
                if clave == "blanco":
                    ctx.config["parte"] = [{"nombre": "Parte 1", "compases": 16, "escena": -1, "energia": 0.5, "energia_fin": 0.5, "entrada": "suave"}]
                    ctx.config["cancion"]["nombre"] = "Tema nuevo"
                else:
                    ctx.config["parte"] = plantillas.partes_de(clave)
                    ctx.config["cancion"]["nombre"] = plantillas.todas()[clave]["nombre"]
                if datos.get("nuevo"):
                    # Tema nuevo: sin las escenas del tema anterior y con el modo canción prendido.
                    ctx.editando = None
                    ctx.config["escena"] = []
                    ctx.config["forma"]["escena"] = -1
                    ctx.config["cancion"]["activa"] = True
                    ctx.config["forma"]["piloto"] = False
                ctx.config = normalizar(ctx.config)
                if datos.get("limpio"):
                    # Partir en limpio: lo que suena, a fábrica y en silencio (como «Limpiar»).
                    ctx.editando = None
                    ctx.config = self._config_limpia(ctx.config)
                ctx.motor.aplicar_config(ctx.config)
                if datos.get("limpio"):
                    for fila in range(len(ctx.config["secuencia"])):
                        ctx.motor.reiniciar_secuencia(fila)
                    ctx.motor.reiniciar_bajo()
                    ctx.motor.reiniciar_dialogo()
                aviso = self._guardar_activa()
            self._responder(aviso)

        # --- Yantra Estudio (goa/estudio.py) ---

        def _estado_estudio(self, fuente=None):
            m = ctx.motor
            e = (fuente or ctx.estudio).estado()
            e.update(reloj=bool(m.corriendo), bpm=m.bpm(), version=__version__)
            return e

        def _estudio_guardar(self, datos):
            """El arreglo completo (la app del PC lo manda entero al cambiar algo)."""
            nuevo = estudio.validar(datos.get("arreglo") if "arreglo" in datos else datos)
            with ctx.preparando:        # un cambio a la vez; el reloj sigue mientras se compila
                self._guardar_preparado(nuevo)

        # --- Tiempos: qué tan parejo sale todo, y el ajuste por máquina (goa/mensajero.py) ---

        def _tiempos_estado(self):
            en = getattr(ctx, "enlace", None)
            st = dict(en.stats) if en is not None else {}
            return {"aparte": en is not None, "ajuste": tiempos.leer(), "salidas": sorted(getattr(ctx.puertos, "salidas", [])),
                    "temblor_ms": st.get("temblor"), "tarde": getattr(ctx, "tarde", 0), "bpm": round(60 / (st["T"] * 24), 2) if st.get("T") else None}

        def _tiempos(self, datos):
            """{ajuste: {salida: ms}}: se oye al tiro."""
            d = tiempos.guardar(datos.get("ajuste"))
            if getattr(ctx, "enlace", None) is not None:
                ctx.enlace.pon("ajuste", d)
            self._json({"ok": True, **self._tiempos_estado()})

        # --- Una pantalla (goa/obra.py) ---

        def _obra_leer(self):
            """El tema abierto, con su idea si ya la tiene. `ajena`: se cambió en el Estudio de siempre después."""
            with ctx.candado:
                a, estado = ctx.estudio.arreglo, self._estado_estudio()
            o = (a or {}).get("obra")
            self._json({"obra": o, "ajena": bool(o) and o.get("huella") != obra.huella(a), "tema": a["tema"], "pistas": a["pistas"], "filas": obra.filas_de(a["pistas"]),
                        "rev": a.get("rev", 0), "loop": a.get("loop"), "fines": a.get("fines") or {}, "energia_suena": bool(a.get("energia_suena")), "fb": {"en": a.get("filtro_bajo"), "cc": a.get("filtro_bajo_cc", 80), "reposo": a.get("filtro_bajo_reposo", 64)}, "aprender": a.get("aprender") or [], "estado": estado,
                        "vacio": not a.get("regiones"), "escenas": [{"nombre": p["nombre"], "compases": p["compases"]} for p in a["partes"]]})

        def _obra_armar(self, o, datos, base):
            """(arreglo listo para guardar, lo que hizo el compilador)"""
            a = dict(base)
            if isinstance(datos.get("tema"), dict):
                a["tema"] = estudio.validar_tema({**base["tema"], **datos["tema"]})
            cambios = datos.get("pistas") if isinstance(datos.get("pistas"), dict) else {}
            a["pistas"] = [{**p, **{k: v for k, v in (cambios.get(p["id"]) or {}).items() if k not in ("id", "tipo", "patches", "auto")}} for p in base["pistas"]]
            for x in (datos.get("sumar") or [])[:8]:         # una pista nueva: un motor, o los samples de la Raspberry
                junto = None
                if isinstance(x, dict):                      # {id, junto}: otra secuencia de la misma máquina, por turnos
                    junto = next((p for p in a["pistas"] if p["id"] == x.get("junto")), None)
                    x = str(x.get("id") or "")
                if len(a["pistas"]) < 32 and not any(p["id"] == x for p in a["pistas"]):
                    m = next((m for m in estudio.motores_de(ctx.config, con_looper=True) if m[0] == x), ("samples", "Samples", "DAC", 1, "samples") if x == "samples" else None)
                    if m:
                        a["pistas"].append({"id": m[0], "nombre": m[1], "salida": m[2], "canal": m[3], "tipo": m[4], "color": estudio.COLORES[len(a["pistas"]) % len(estudio.COLORES)], "nivel": 100})
                        if junto:                            # va justo debajo de la primera, y suena donde ella
                            nueva = a["pistas"].pop()
                            nueva.update(comparte=junto["id"], salida=junto["salida"], canal=junto["canal"], **{k: junto[k] for k in ("freak", "fm1") if junto.get(k)})
                            suyas = [i for i, p in enumerate(a["pistas"]) if p["id"] == junto["id"] or p.get("comparte") == junto["id"]]
                            a["pistas"].insert(suyas[-1] + 1, nueva)
            a["pistas"] = [p for p in a["pistas"] if p["id"] not in (datos.get("quitar") or [])]
            for k in ("energia_suena", "loop", "aprender", "filtro_bajo", "filtro_bajo_cc", "filtro_bajo_reposo"):
                if k in datos:
                    a[k] = datos[k]
            with ctx.candado:
                cfg = copy.deepcopy(ctx.config)
            limpia = obra.validar(o, a["pistas"])
            casa = (a["tema"]["tonica"], obra.escala_base(a["tema"]["escala"]))
            if (limpia["casa"]["tonica"], limpia["casa"]["escala"]) != casa:
                limpia = obra.remapear(limpia, *casa)
            foco = datos.get("foco")
            foco = tuple(str(x) for x in foco) if isinstance(foco, list) and len(foco) == 2 else None
            listo, hecho = obra.compilar(limpia, a, cfg, foco)
            listo = estudio.validar(listo)
            listo["obra"]["huella"] = obra.huella(listo)
            return listo, hecho, foco

        def _obra_mirar(self, listo, hecho, foco, vistos):
            res = {"suena": obra.para_la_pantalla(ctx.estudio, listo, hecho, vistos), "casa": listo["obra"]["casa"], "pistas": listo["pistas"], "filas": obra.filas_de(listo["pistas"])}
            if foco:
                with ctx.candado:
                    cfg = ctx.config
                res["foco"] = {"escena": foco[0], "fila": foco[1], "notas": hecho["crudas"], "pareja": hecho["colores"].get(foco), "mapa": obra.mapa(listo["obra"], listo, foco[0], foco[1], cfg)}
            return res

        def _obra_guardar(self, datos):
            """{obra, rev, tema?, pistas? ({id: cambios}), foco? [escena, fila], vistos?}: genera lo que falte, lo pone a sonar
            sin cortar el reloj, lo guarda y devuelve lo que cambió en pantalla."""
            with ctx.preparando:
                with ctx.candado:
                    base = ctx.estudio.arreglo
                if int(datos.get("rev", -1)) != base.get("rev", 0) and not datos.get("forzar"):
                    return self._json({"ok": False, "recargar": True, "error": "El tema cambió en otra pantalla"})
                listo, hecho, foco = self._obra_armar(datos.get("obra"), datos, base)
                listo["rev"] = base.get("rev", 0)
                self._guardar_preparado(listo, lambda: self._obra_mirar(listo, hecho, foco, datos.get("vistos") if isinstance(datos.get("vistos"), dict) else {}))

        def _obra_ver(self, datos):
            """Lo que hay en pantalla sin cambiar nada (al abrir la página, o al elegir otra pista)."""
            with ctx.candado:
                base = ctx.estudio.arreglo
            if not base.get("obra"):
                raise ValueError("Este tema todavía no está en la pantalla nueva")
            listo, hecho, foco = self._obra_armar(base["obra"], {"foco": datos.get("foco")}, base)
            self._json({"ok": True, "rev": base.get("rev", 0), **self._obra_mirar(listo, hecho, foco, datos.get("vistos") if isinstance(datos.get("vistos"), dict) else {})})

        def _obra_crear(self, datos):
            """{de: «este» | «nuevo», tema?, forma?}: pasa el tema abierto a escenas, o empieza uno. El de antes queda en Temas."""
            with ctx.preparando:
                with ctx.candado:
                    a, cfg = copy.deepcopy(ctx.estudio.arreglo), copy.deepcopy(ctx.config)
                copia = ""
                if a.get("regiones") or a.get("clips") or a.get("taller"):
                    copia = f"{a['tema']['nombre'][:30]} (antes)"
                    estudio.guardar_tema(copy.deepcopy(a), copia)
                if datos.get("de") == "este":
                    a = obra.con_kit(a, cfg)
                    idea, base = obra.desde_arreglo(a), a
                else:
                    base = obra.con_kit(estudio.validar(estudio.nuevo(cfg)), cfg)
                    base["tema"] = estudio.validar_tema({**base["tema"], "nombre": "Tema nuevo", **(datos.get("tema") if isinstance(datos.get("tema"), dict) else {})})
                    forma = [(str(x.get("nombre", ""))[:32], x.get("compases", 16), str(x.get("tipo", ""))[:16], x.get("energia", 0.5)) for x in datos.get("forma") or [] if isinstance(x, dict)]
                    idea = obra.nueva(base["tema"], base["pistas"], forma or obra.FORMA)
                listo, _, _ = self._obra_armar(idea, {}, base)
                with ctx.candado:
                    listo["rev"] = (ctx.estudio.arreglo or {}).get("rev", 0)
                self._guardar_preparado(listo, lambda: {"copia": copia})

        def _obra_otro(self, archivo):
            """Otro tema guardado, para traer sus secuencias: {filas, escenas, secs}, ya en la escala del tema abierto."""
            with ctx.candado:
                cfg, tema = copy.deepcopy(ctx.config), dict(ctx.estudio.arreglo["tema"])
            self._json(obra.para_traer(estudio.abrir_tema(archivo), cfg, tema["tonica"], tema["escala"]))

        def _obra_ir(self, datos):
            """El loop y dónde sigue: {loop: [desde, hasta] en compases o null, saltar?: compás, sonar?: bool}."""
            with ctx.candado:
                e = ctx.estudio
                lp = datos.get("loop")
                if isinstance(lp, list) and len(lp) == 2:
                    d = max(0, int(lp[0]))
                    e.arreglo["loop"] = {"activo": True, "desde": d, "hasta": max(d + 1, int(lp[1]))}
                elif "loop" in datos:
                    e.arreglo["loop"] = dict(e.arreglo.get("loop") or {"desde": 0, "hasta": 8}, activo=False)
                if datos.get("saltar") is not None:
                    c = max(0, int(datos["saltar"]))
                    e.arreglo["desde"] = c
                    if e.activo and e.corriendo:
                        e.soltar(ctx.motor._enviar_crudo)
                        e.pos = c * estudio.TICKS_POR_COMPAS + e.pos % estudio.TICKS_POR_COMPAS      # sigue en el mismo punto del compás
                        e.dac_ult = e.pos - 1
                        e.preparar = True
                if e.escucha:
                    e.escucha = None
                    e.compilar()
            if datos.get("sonar") is not None:
                return self._estudio_modo({"activo": bool(datos["sonar"])})
            with ctx.candado:
                self._json(dict(self._estado_estudio(), ok=True))

        def _conversacion(self, datos):
            """Los botones en vivo {accion: muta | volver | congelar}, o {accion: otra, parte: q | r, antes, suelto}: una frase nueva."""
            accion = str(datos.get("accion") or "")
            if accion == "otra":
                return self._json({"ok": True, "frase": conversacion.frase_nueva("r" if datos.get("parte") == "r" else "q", datos.get("suelto") is not False, datos.get("antes"))})
            with ctx.candado:
                e = ctx.estudio
                ok = e.charla.hacer(accion, e.pos)
                self._json(dict(self._estado_estudio(), ok=ok))

        def _obra_probar(self, datos):
            """Varias seeds de una receta para elegir mirando y escuchando: {fila, r, compases, seeds, arm?}."""
            fila, c = str(datos.get("fila", "")), max(1, min(32, int(datos.get("compases", 4))))
            r = obra._receta(datos.get("r"))
            seeds = [str(x)[:24] for x in (datos.get("seeds") or [])][:16]
            with ctx.candado:
                cfg, a = copy.deepcopy(ctx.config), ctx.estudio.arreglo
            casa = (a.get("obra") or {}).get("casa") or {"tonica": a["tema"]["tonica"], "escala": obra.escala_base(a["tema"]["escala"])}
            t = obra.Taller(cfg, casa)
            arm = {**datos["arm"], **obra._pad_de(r)} if isinstance(datos.get("arm"), dict) and fila == "pads" else None
            for _ in range(2):
                salen = [t.notas(fila, {**r, "seed": s}, c, arm) for s in seeds]
                if not t.resolver():
                    break
            tipo = obra.tipo_de(fila)
            self._json({"ok": True, "seeds": [{"seed": s, "notas": [[x, n + 12 * r["oct"], v, d] for _, x, n, v, d, _h in obra.trozo(ns or [], {}, r, c, tipo)],
                                               **({"filtro": ns.filtro} if getattr(ns, "filtro", ()) else {})} for s, ns in zip(seeds, salen)]})

        def _obra_pareja(self, datos):
            """Prueba muchas seeds de una receta y deja las que mejor calzan con otra secuencia de la escena:
            {escena, fila, r, pareja, desde, compases}."""
            c, desde = max(1, min(16, int(datos.get("compases", 8)))), max(0, int(datos.get("desde", 0)))
            r, pj, fila = obra._receta(datos.get("r")), pareja.validar(datos.get("pareja")), str(datos.get("fila", ""))
            with ctx.candado:
                cfg, base = copy.deepcopy(ctx.config), ctx.estudio.arreglo
            if not pj or not base.get("obra"):
                raise ValueError("Elige primero con quién va")
            _, hecho, _ = self._obra_armar(base["obra"], {}, base)
            donde = (str(datos.get("escena", "")), pj.pop("con"))
            madre = hecho["hechas"].get(donde) or hecho["calladas"].get(donde) or []
            hecha = hecho["obra"]
            esc = next((e for e in hecha["escenas"] if e["id"] == donde[0]), None)
            madre = obra.como_se_oye(hecha, esc, donde[1], madre, hecha["casa"], (hecho["colores"].get(donde) or {}).get("escala")) if esc and madre and isinstance(madre, list) else []
            madre = [[t - desde * 96, n, v, d] for t, n, v, d in madre if desde * 96 <= t < (desde + c) * 96]
            if not madre:
                raise ValueError("Esa secuencia no tiene notas en esta escena")
            if pj["manera"] == "responde" and not pareja.huecos(madre, c, pj.get("hueco", 4)):
                return self._json({"ok": True, "seeds": [], "sin_huecos": True})
            casa = base["obra"]["casa"]
            t, ton = obra.Taller(cfg, casa), estudio._ton(casa["tonica"], casa["escala"])
            P = r["comp"] if 0 < r["comp"] < c else c        # con un patrón más corto, calza como va a sonar: repetido
            seeds = ["%04X-%04X" % (random.randrange(65536), random.randrange(65536)) for _ in range(24)]
            for _ in range(2):
                salen = [t.notas(fila, {**r, "seed": s}, P) for s in seeds]
                if not t.resolver():
                    break
            cands = []
            for s, ns in zip(seeds, salen):
                una = [[x, n, v, d] for _, x, n, v, d, _h in obra.trozo(ns or [], {}, r, P, "sec")]
                cands.append((s, [[x + k * 96, *y] for k in range(0, c, P) for x, *y in una if x + k * 96 < c * 96]))
            tablas = obra.tablas_de_color(casa)
            hay = pareja.buscar(madre, cands, c, ton.notas, ton.tonica, 8, tablas, (hecho["colores"].get((donde[0], fila)) or {}).get("calzan"), suya=obra.su_color({"r": r}, "sec").get("color"), **pj)
            self._json({"ok": True, "seeds": [{"seed": x["seed"], "gira": x["gira"], "escala": x["escala"],
                                               "notas": [[a, (tablas.get(x["escala"]) or {}).get(b, b) + 12 * r["oct"], *y] for a, b, *y in x["notas"]],
                                               **{k: round(v, 3) for k, v in x["datos"].items()}} for x in hay]})

        def _obra_idea(self, datos):
            """Las ideas de siempre (sección, otro ritmo, todo nuevo) sobre una receta."""
            fila, r = str(datos.get("fila", "")), obra._receta(datos.get("r"))
            self._estudio_idea({"motor": fila, "ajustes": obra.ajustes_de(obra.tipo_de(fila), r, fila), "modo": datos.get("modo"), "perfil": datos.get("perfil") or "groove",
                                "variante": datos.get("variante") or 1, "evitar": datos.get("evitar") or []})

        def _guardar_preparado(self, nuevo, mas=None):
            def viejo():
                return nuevo["rev"] < (ctx.estudio.arreglo or {}).get("rev", 0)

            recargar = {"ok": False, "recargar": True, "error": "El tema cambió en otra pantalla: se recarga con lo último"}
            with ctx.candado:
                if viejo():
                    # Mientras editabas se grabó una toma (o se aprendió una perilla): la app recarga.
                    self._json(recargar)
                    return
                nuevo["activo"] = ctx.estudio.activo     # el modo se cambia con /api/estudio/modo
                ctx.estudio.cfg = ctx.config
                escucha = ctx.estudio.escucha
            try:
                listo = ctx.estudio.compilar_aparte(nuevo, escucha)
            except Exception:  # noqa: BLE001 — `poner` (abajo) explica el error y deja lo anterior
                log.exception("No se pudo compilar aparte")
                listo = None
            with ctx.candado:
                if viejo():
                    self._json(recargar)
                    return
                nuevo["activo"] = ctx.estudio.activo
                nuevo["rev"] = (ctx.estudio.arreglo or {}).get("rev", 0) + 1     # quien guarde desde una copia anterior, recarga
                kits_antes = {p["id"]: p.get("samples") for p in (ctx.estudio.arreglo or {}).get("pistas", []) if p.get("tipo") == "bateria"}
                bend_antes = set(getattr(ctx.estudio, "bend_canales", ()))
                if listo is None or ctx.estudio.escucha is not escucha:
                    ctx.estudio.poner(nuevo)
                else:
                    ctx.estudio.adoptar(listo)
                ctx.estudio.bend_canales = bend_antes | set(getattr(ctx.estudio, "bend_canales", ()))
                ctx.estudio.soltar_lo_quitado(ctx.motor._enviar_crudo)   # lo que sigue en el tema no se corta
                # Cambiaste el sample de una Drum: la Circuit lo carga al tiro (no hay que esperar al Play).
                for p in nuevo["pistas"]:
                    if p.get("tipo") == "bateria" and p["id"] in kits_antes and kits_antes[p["id"]] != p.get("samples"):
                        for k, (a, b) in enumerate(zip(kits_antes[p["id"]] or [-1] * 4, p.get("samples") or [])):
                            if b >= 0 and a != b:
                                ctx.motor._enviar_crudo(p["salida"], "control_change", p["canal"] - 1, bateria.CC_SAMPLE[k + 1], b)
            estudio.escribir(nuevo)
            abiertas = getattr(ctx.puertos, "abiertos", {})
            if getattr(ctx, "enlace", None) is not None and any(p.get("salida") not in abiertas for p in nuevo["pistas"]):
                ctx.enlace.salidas(ctx.puertos._quiero(), esperar=False)
            self._json({"ok": True, "rev": nuevo["rev"], **(mas() if mas else {})})

        def _estudio_capturar(self, datos):
            """Lo que toca un motor (sec0…, bajo, pads) en una parte del tema, como clip."""
            parte = datos.get("parte")
            parte = None if parte in (None, "", -1) else int(parte)
            with ctx.candado:
                cfg = copy.deepcopy(ctx.config)
            ajustes = datos.get("ajustes") if isinstance(datos.get("ajustes"), dict) else None
            clip = estudio.capturar(cfg, str(datos.get("motor", "")), int(datos.get("compases", 4)), parte, ajustes,
                                    datos.get("armonia") if isinstance(datos.get("armonia"), dict) else None)
            self._json({"clip": clip})

        def _estudio_puente(self, datos):
            """Medidor de salto entre dos escenas: la zona [desde, hasta) en pasos; el uno cae en `hasta`."""
            from . import puente
            desde, hasta = int(datos.get("desde", 0)), int(datos.get("hasta", 16))
            if not 0 <= desde < hasta:
                return self._json({"error": "La zona del puente no es válida"})
            with ctx.candado:
                arreglo = copy.deepcopy(ctx.estudio.arreglo)
            if not arreglo:
                return self._json({"error": "No hay un tema abierto en el Estudio"})
            try:
                self._json({"puente": puente.medir(arreglo, desde, hasta)})
            except Exception as e:  # noqa: BLE001
                self._json({"error": f"No se pudo medir el salto ({type(e).__name__}: {e})"})

        def _estudio_modo(self, datos):
            activo = bool(datos.get("activo"))
            with ctx.candado:
                e = ctx.estudio
                if activo and ctx.vivo.activo:
                    ctx.vivo.stop(ctx.motor._enviar_crudo)
                    ctx.vivo.activo = False
                    ctx.motor.estudio = e
                if activo and not e.activo:
                    ctx.motor.apagar_todo()          # lo generado se calla: entra el arreglo
                    e.corriendo = False              # en el próximo compás (Motor.reloj)
                elif not activo and e.activo:
                    e.stop(ctx.motor._enviar_crudo)   # vuelve el motor generativo
                e.activo = activo
                e.arreglo["activo"] = activo
                arreglo = copy.deepcopy(e.arreglo)
            estudio.escribir(arreglo)
            with ctx.candado:
                self._json(dict(self._estado_estudio(), ok=True))

        def _estudio_generar(self, datos):
            """Genera clips con lo elegido en el Estudio (estilo, figura…) y una seed nueva cada uno:
            {motor, parte, compases, ajustes, cuantas}. Devuelve [{seed, clip}]."""
            parte = datos.get("parte")
            parte = None if parte in (None, "", -1) else int(parte)
            ajustes = datos.get("ajustes") if isinstance(datos.get("ajustes"), dict) else {}
            ajustes_pedidos = dict(ajustes)
            cuantas = max(1, min(12, int(datos.get("cuantas", 8))))
            # Pura o siguiendo los acordes: lo decide el bloque de armonía (como el conjunto de Yantra).
            # «El pad guía» → generada con los pads guiando; «solo el pad» o viaje → pura. El pad, siempre con acordes.
            arm = datos.get("armonia") if isinstance(datos.get("armonia"), dict) else None
            motor_id = str(datos.get("motor", ""))
            if motor_id == "pads":
                pura = False
            elif arm is not None and "guia" in arm:
                pura = not (arm.get("modo", "progresion") == "progresion" and arm.get("guia") == "pad")
            else:
                pura = datos.get("armonia_modo", "pura") != "acordes"
            with ctx.candado:
                cfg = copy.deepcopy(ctx.config)
            # Parte de fábrica (como suena una secuencia nueva en la app): lo que quedó movido en Yantra
            # (velocidad ½, densidad baja, mutaciones, la seed decide…) no se cuela en lo que se genera.
            # El bajo con pasos escritos (step sequencer, piano roll): el motor del bajo no los toca, así que los toca
            # el de una secuencia, una octava abajo (su tónica cae justo en la del bajo).
            genera = motor_id
            if motor_id == "bajo" and ajustes.get("estilo") == "roll":
                genera = "sec0"
                for k in ("conversa", "nota_uno", "nota_uno_vel", "tras_bombo", "alto_max"):
                    ajustes.pop(k, None)
            cfg = estudio.de_fabrica(cfg, genera)
            base = "%04X" % random.randrange(65536)
            res = []
            # Densidad y largo de nota exactos: el motor genera con todas sus notas y después quedan
            # justo las pedidas (en el motor son al azar por frase y no se notaban).
            dens = ajustes.pop("densidad", None)
            largo_nota = ajustes.pop("gate", None)
            if dens is not None and (genera == "bajo" or genera.startswith("sec")) and ajustes.get("estilo") != "roll":
                ajustes["densidad"], dens = float(dens), None      # en secuencias y bajos la densidad es fraseo: la aplica el motor
            elif dens is not None:
                ajustes["densidad"] = 1.0
            if genera == "bajo" and not (isinstance(datos.get("lead"), dict) and datos["lead"].get("notas")):
                ajustes["conversa"] = 0.0     # sin lead en ese tramo no hay con quién conversar
            compases = int(datos.get("compases", 4))
            fijas = [str(x)[:20] for x in (datos.get("seeds") or [])][:12]   # las mismas opciones con otros ajustes
            if fijas:
                cuantas = len(fijas)
            seeds = [fijas[k] if fijas else f"{base}-{random.randrange(65536):04X}" for k in range(cuantas)]
            armonia = datos.get("armonia") if isinstance(datos.get("armonia"), dict) else None
            en_parte = None if datos.get("en_parte") in (None, "") else int(datos.get("en_parte"))
            clips = calculo.mapear(estudio.capturar, [
                (cfg, genera, compases, parte, dict(ajustes, seed=s), armonia,
                 int(datos.get("desde_bloque") or 0), pura, en_parte,
                 datos.get("lead") if genera == "bajo" else None) for s in seeds])
            for seed, clip in zip(seeds, clips):
                if genera != motor_id:
                    clip["notas"] = [[t, max(0, n - 12), *r] for t, n, *r in clip["notas"]]
                    if "motor" in clip:
                        clip["motor"] = motor_id
                clip["notas"] = estudio.exacto(clip["notas"], clip.get("compases", compases),
                                               None if dens is None else float(dens), None if largo_nota is None else float(largo_nota), seed,
                                               clip.get("frase", 0), ajustes.get("estilo") in ("acidotd3", "flauta"))
                clip["gen"] = {"motor": motor_id, "ajustes": dict(ajustes_pedidos, seed=seed)}
                if ajustes.get("estilo") == "goapsy" and motor_id.startswith("sec"):
                    salida = cfg["secuencia"][int(motor_id[3:])]["salida"]
                    clip["modula"] = goapsy.modula(seed, ajustes, salida)   # la curva de filtro va con el clip
                res.append({"seed": seed, "clip": clip})
            self._json({"candidatas": res})

        def _vivo_modo(self, datos):
            """Prende o apaga Yantra Vivo (con él prendido, la Raspberry toca el setlist)."""
            activo = bool(datos.get("activo"))
            with ctx.candado:
                v, e, m = ctx.vivo, ctx.estudio, ctx.motor
                v.cfg = ctx.config
                if activo and not v.activo:
                    if e.activo:
                        e.stop(m._enviar_crudo)
                        e.activo = False
                        e.arreglo["activo"] = False
                    m.apagar_todo()
                    if v.tema is None and v.setlist:
                        v.cargar(0)
                    v.corriendo = False          # parte en el próximo compás
                    m.estudio = v
                    v.activo = True
                elif not activo and v.activo:
                    v.stop(m._enviar_crudo)
                    v.activo = False
                    m.estudio = e
                self._json(dict(self._estado_estudio(v), ok=True, tema=v.lo_basico()))

        def _vivo_setlist(self, datos):
            with ctx.candado:
                ctx.vivo.setlist = vivo.guardar_setlist(datos.get("setlist"))
                if ctx.vivo.idx >= len(ctx.vivo.setlist):
                    ctx.vivo.idx = len(ctx.vivo.setlist) - 1
                self._json({"ok": True, "setlist": ctx.vivo.setlist})

        def _vivo_accion(self, datos):
            """{que: cargar|siguiente|parte|mute|sample|panico|al_fin, …}."""
            que = datos.get("que")
            if que == "tocar":               # un proyecto: lo carga y deja el player prendido
                with ctx.candado:
                    v = ctx.vivo
                    if v.activo:
                        v.soltar(ctx.motor._enviar_crudo)
                    v.cargar_suelto(str(datos.get("archivo", "")))
                return self._vivo_modo({"activo": True})
            if que == "cargar" and not ctx.vivo.activo:
                with ctx.candado:
                    ctx.vivo.cargar(int(datos.get("idx", 0)))
                return self._vivo_modo({"activo": True})
            with ctx.candado:
                v, m = ctx.vivo, ctx.motor
                v.cfg = ctx.config
                if que == "cargar":
                    v.soltar(m._enviar_crudo)
                    v.cargar(int(datos.get("idx", 0)))
                elif que == "siguiente":
                    v.pedir_siguiente(bool(datos.get("si", True)))
                elif que == "parte":
                    v.ir_a_parte(int(datos.get("parte", 0)), datos.get("cuando", "parte"))
                elif que == "cancelar_salto":
                    v.salto = None
                elif que == "mute":
                    v.mute(str(datos.get("pista", "")))
                elif que == "sample":
                    v.disparar(str(datos.get("pista", "")), int(datos.get("slot", 0)))
                elif que == "panico":
                    v.soltar(m._enviar_crudo)
                    m.apagar_todo()
                    ctx.puertos.panico()
                    if v.sampler:
                        v.sampler.callar()
                elif que == "al_fin":
                    v.al_fin = "repetir" if datos.get("modo") == "repetir" else "siguiente"
                else:
                    raise ValueError("Acción desconocida")
                self._json(dict(self._estado_estudio(v), ok=True, tema=v.lo_basico()))

        def _estudio_exportar(self, datos):
            """El tema abierto a Yantra Vivo (copia congelada en vivo_temas/), con su chequeo."""
            with ctx.candado:
                a = copy.deepcopy(ctx.estudio.arreglo)
                salidas_ok = {m[2] for m in estudio.motores_de(ctx.config, True)} | set(salidas(ctx.config))
            archivo, avisos = exportar.exportar_vivo(a, salidas_ok, {m["nombre"] for m in ctx.sampler.lista()})
            self._json({"ok": True, "archivo": archivo, "avisos": avisos, "vivo": exportar.temas_vivo()})

        def _circuit_proyecto(self, datos):
            """Carga ya un proyecto de la Circuit (Program Change por el canal 16; 1-64)."""
            n = max(1, min(64, int(datos.get("proyecto", 1))))
            with ctx.candado:
                sal = (ctx.config.get("bateria") or {}).get("salida") or "Circuit"
                ctx.motor._enviar_crudo(sal, "program_change", 15, n - 1, 0)
            self._json({"ok": True})

        def _estudio_delay(self, datos):
            """Manda ya a la Circuit el delay del tema, para oírlo mientras se ajusta."""
            tema = {k: int(datos.get(k, -1)) for k in (*delay_circuit.FINOS, *dict(delay_circuit.ENVIOS))}
            tema["delay_figura"] = str(datos.get("delay_figura", ""))
            valores = delay_circuit.valores_tema(dict(tema, delay=str(datos.get("delay", ""))))
            with ctx.candado:
                c = ctx.config.get("circuit") or {}
                salida, canal = c.get("salida", "Circuit"), int(c.get("canal_control", 16)) - 1
                for numero, valor in delay_circuit.parametros(valores, ctx.config.get("delay_sync")):
                    for cc, v in delay_circuit.nrpn(numero, valor):
                        ctx.motor._enviar_crudo(salida, "control_change", canal, cc, v)
                for cc, v in delay_circuit.envios(tema):
                    ctx.motor._enviar_crudo(salida, "control_change", canal, cc, v)
            self._json({"ok": True})

        def _circuit_fx(self, datos):
            """Manda ya a la Circuit un efecto de sinte, para oírlo mientras se ajusta."""
            n, clave, v = int(datos.get("synth", 1)), str(datos.get("clave", "")), int(datos.get("valor", -1))
            with ctx.candado:
                salida = (ctx.config.get("circuit") or {}).get("salida", "Circuit")
                for cc, x in fx_circuit.ccs({f"s{n}_{clave}": v}, n):
                    ctx.motor._enviar_crudo(salida, "control_change", n - 1, cc, x)
            self._json({"ok": True})

        def _td3(self, datos):
            """{preparar: true}: deja los ajustes en la TD-3 (goa/td3.py). {probar: true}: un compás con slides y acentos.
            {usar: {activo, salida, canal, corta}}: qué pista es la TD-3, desde «Una pantalla»."""
            if isinstance(datos.get("usar"), dict):
                with ctx.candado:
                    nueva = copy.deepcopy(ctx.config)
                    nueva["td3"].update({k: v for k, v in datos["usar"].items() if k in ("activo", "salida", "canal", "corta")})
                    self._aplicar(normalizar(nueva), "config")
                    self._json({"ok": True, "td3": ctx.config["td3"]})
                return
            with ctx.candado:
                t = ctx.config["td3"]
                salida, canal = t["salida"], t["canal"] - 1
                if not t["activo"]:
                    raise ValueError("Primero prende la TD-3 aquí arriba")
                if salida not in ctx.puertos.abiertos:
                    raise ValueError(f"No encuentro «{salida}»: revisa el cable y el nombre del puerto")
            if datos.get("preparar"):
                for m in td3.ajustes(canal + 1):
                    with ctx.candado:
                        ctx.puertos.sysex(salida, m)
                    time.sleep(0.05)             # guarda cada uno en su memoria
            elif datos.get("probar"):
                with ctx.candado:
                    if ctx.motor.corriendo:
                        raise ValueError("Detén la música para probarla")
                paso, abierta = 60 / 140 / 4, None
                for g, vel, largo in ((42, 96, .6), (42, 96, 1), (54, 124, .6), (42, 96, .6), (43, 124, .6), (42, 96, 1), (54, 96, 1), (42, 96, .6)):
                    with ctx.candado:
                        ctx.puertos.enviar(salida, "note_on", canal, g, vel)
                        if abierta is not None:
                            ctx.puertos.enviar(salida, "note_off", canal, abierta, 0)
                            abierta = None
                    time.sleep(paso * largo)
                    if largo < 1:
                        with ctx.candado:
                            ctx.puertos.enviar(salida, "note_off", canal, g, 0)
                        time.sleep(paso * (1 - largo))
                    else:
                        abierta = g              # sigue sonando hasta que llega la otra: slide
            else:
                raise ValueError("¿preparar o probar?")
            self._json({"ok": True})

        def _adaptador(self):
            return getattr(ctx.puertos, "circuit", None) or patches_circuit.Adaptador()

        def _estado_patches(self):
            return dict(patches_circuit.estado(self._adaptador()), lectura=dict(ctx.lector_circuit.estado))

        def _patches_circuit(self, datos):
            """Opciones del adaptador, ajuste propio de un patch o {probar: 1-128, synth}: ponerlo en la Circuit."""
            if ctx.lector_circuit.estado["leyendo"] and (datos.get("probar") or datos.get("usar")):
                raise ValueError("Espera a que termine de leer la Circuit.")
            if datos.get("leer"):
                que = "todos" if datos["leer"] == "todos" else "actual"
                ctx.lector_circuit.empezar(que, ctx.candado, self._adaptador(), lambda: ctx.motor.corriendo)
                self._json(dict(self._estado_patches(), ok=True))
                return
            with ctx.candado:
                if datos.get("probar"):
                    n = 2 if int(datos.get("synth", 1)) == 2 else 1
                    salida = (ctx.config.get("circuit") or {}).get("salida", "Circuit")
                    ctx.motor._enviar_crudo(salida, "program_change", n - 1, max(1, min(128, int(datos["probar"]))) - 1, 0)
                    ctx.motor.circuit_fx = {k: v for k, v in ctx.motor.circuit_fx.items() if k[:2] != (salida, n - 1)}
                else:
                    patches_circuit.cambiar(datos)
                self._json(dict(self._estado_patches(), ok=True))

        def _circuit_fx_restaurar(self, datos):
            """Recarga en la Circuit el último patch que Yantra le puso a ese sinte."""
            n = 2 if int(datos.get("synth", 1)) == 2 else 1
            with ctx.candado:
                m = ctx.motor
                salida = (ctx.config.get("circuit") or {}).get("salida", "Circuit")
                clave = (salida, n - 1)
                del_estudio = getattr(m.estudio, "patch_enviado", {}).get(clave)     # 0-127
                del_vivo = m.programas[clave] - 1 if clave in m.programas else None  # programas va 1-128
                orden = (del_estudio, del_vivo) if m.en_estudio() else (del_vivo, del_estudio)
                pedido = int(datos.get("patch", 0) or 0)      # el Taller dice cuál es el de su instrumento
                patch = pedido - 1 if 1 <= pedido <= 128 else next((p for p in orden if p is not None), None)
                if patch is not None:
                    m._enviar_crudo(salida, "program_change", n - 1, patch, 0)
                    m.circuit_fx = {k: v for k, v in m.circuit_fx.items() if k[:2] != clave}
            self._json({"ok": True, "patch": None if patch is None else patch + 1})

        def _beats_subir(self, datos):
            """Un archivo del editor de templates: libreria_loops.json / libreria_generada.json (lista de
            beats) o nombres_banco.json ({pack: [nombres]})."""
            datos = datos.get("archivo", datos) if isinstance(datos, dict) and "archivo" in datos else datos
            if isinstance(datos, dict):
                packs = banco_circuit.sumar(datos)
                self._json({"ok": True, "bancos": banco_circuit.todos(), "texto": f"Nombres de samples: {', '.join(packs)}"})
                return
            n = libreria_beats.sumar(datos)
            self._json({"ok": True, "beats": libreria_beats.todos(), "texto": f"{n} beats en la librería"})

        def _beats_guardar(self, datos):
            """Un beat hecho en el Estudio: {beat: {nombre, tipo, energia, carriles}}."""
            libreria_beats.sumar([datos.get("beat")], "mio")
            self._json({"ok": True, "beats": libreria_beats.todos()})

        def _beats_borrar(self, datos):
            libreria_beats.borrar(str(datos.get("id", "")))
            self._json({"ok": True, "beats": libreria_beats.todos()})

        def _probar_drum(self, datos):
            """Toca una Drum de la Circuit ya (con su sample, si lo eligió): para saber qué suena en cada una."""
            with ctx.candado:
                p = next((x for x in (ctx.estudio.arreglo or {}).get("pistas", []) if x["id"] == datos.get("pista") and x.get("tipo") == "bateria"), None)
                if p is None:
                    raise ValueError("Esa pista de batería no existe")
                d = max(1, min(4, int(datos.get("drum", 1))))
                smp = (p.get("samples") or [-1] * 4)[d - 1]
                if datos.get("sample") is not None:
                    smp = max(0, min(63, int(datos["sample"])))   # un golpe del carril FX
                enviar = ctx.motor._enviar_crudo
                if smp >= 0:
                    enviar(p["salida"], "control_change", p["canal"] - 1, bateria.CC_SAMPLE[d], smp)
                enviar(p["salida"], "note_on", p["canal"] - 1, bateria.NOTAS[d], 110)
                enviar(p["salida"], "note_off", p["canal"] - 1, bateria.NOTAS[d], 0)
            self._json({"ok": True})

        def _probar_filtro(self, datos):
            """Cierra el filtro del bajo 2 segundos y lo vuelve a abrir: para revisar la máquina sin darle Play."""
            salida = str(datos.get("salida") or "")
            canal, cc = max(1, min(16, int(datos.get("canal", 1)))) - 1, max(1, min(95, int(datos.get("cc", 80))))
            reposo = datos.get("reposo") if datos.get("reposo") in (0, 64, 127) else 64
            if not salida:
                raise ValueError("Elige a qué máquina va el filtro del bajo")
            with ctx.candado:
                ctx.motor._enviar_crudo(salida, "control_change", canal, cc, 127 if reposo == 0 else 0)

            def abrir():
                with ctx.candado:
                    ctx.motor._enviar_crudo(salida, "control_change", canal, cc, reposo)
            threading.Timer(2.0, abrir).start()
            self._json({"ok": True})

        def _estudio_midi(self, datos):
            """El Taller: manda al tiro un cambio de patch o un CC a la máquina de una pista
            ({pista, pc: 1-128} o {pista, cc: 0-127, valor: 0-127})."""
            with ctx.candado:
                p = next((x for x in (ctx.estudio.arreglo or {}).get("pistas", []) if x["id"] == datos.get("pista") and x.get("salida")), None)
                if p is None:
                    raise ValueError("Esa pista no tiene máquina")
                salida, canal = p["salida"], int(p["canal"]) - 1
                if datos.get("pc") is not None:
                    ctx.motor._enviar_crudo(salida, "program_change", canal, max(1, min(128, int(datos["pc"]))) - 1, 0)
                if datos.get("cc") is not None:
                    ctx.motor._enviar_crudo(salida, "control_change", canal, max(0, min(127, int(datos["cc"]))), max(0, min(127, int(datos.get("valor", 64)))))
            self._json({"ok": True})

        def _estudio_instrumento(self, datos):
            """El Taller: crea un instrumento (una secuencia de Yantra) con su nombre, destino y canal:
            {nombre, salida, canal}. Nace apagado, para que no suene solo en el modo en vivo."""
            salida = str(datos.get("salida", "")).strip()[:60]
            canal = int(datos.get("canal", 0))
            if not salida or not 1 <= canal <= 16:
                raise ValueError("Elige a qué máquina va y un canal de 1 a 16")
            with ctx.candado:
                filas = list(ctx.config["secuencia"])
                if len(filas) >= MAX_SECUENCIAS:
                    raise ValueError(f"Ya hay {MAX_SECUENCIAS} secuencias, que es el máximo: borra una en Motores")
                usados = {s["nombre"] for s in filas}
                letra = next(c for c in "ABCDEFGHIJ" if c not in usados)
                fila = secuencia_nueva(filas[-1] if filas else None)
                fila.update(nombre=str(datos.get("nombre", "")).strip()[:16] or letra, salida=salida, canal=canal,
                            programa=0, activa=False)
                nueva = normalizar(dict(ctx.config, secuencia=filas + [fila]))
                Motor(nueva, lambda *a: None)  # valida antes de tocar nada
                aviso = self._aplicar(nueva, "config")
                ctx.version_externa += 1       # la app del teléfono se recarga y no lo pisa
                pid = f"sec{len(filas)}"
                # Si quedaba una pista vieja con ese mismo número, toma el destino nuevo.
                for p in (ctx.estudio.arreglo or {}).get("pistas", []):
                    if p["id"] == pid:
                        p.update(nombre=f"Secuencia {fila['nombre']}", salida=salida, canal=canal)
                        ctx.estudio.arreglo["rev"] = ctx.estudio.arreglo.get("rev", 0) + 1
                        ctx.estudio.compilar()
                        estudio.escribir(ctx.estudio.arreglo)
            self._responder(aviso, id=pid)

        def _estudio_tocado(self, datos):
            """El Tocado del Taller. {accion: «config», cfg: {activo, pista, estilo, seed, modo, octava, …}}
            prende o apaga las teclas de la MicroFreak con el estilo del instrumento; «grabar» {pasos} arma la
            toma (empieza en el próximo inicio del loop); «cancelar»; «estado». Devuelve el estado de la toma."""
            from .config import TOCADO_PATRON
            accion = str(datos.get("accion", "estado"))
            with ctx.candado:
                te = ctx.motor.tocado_est
                if accion == "config":
                    c = dict(datos.get("cfg") or {})
                    if c.get("activo"):
                        p = next((x for x in (ctx.estudio.arreglo or {}).get("pistas", []) if x["id"] == c.get("pista") and x.get("salida")), None)
                        if p is None:
                            raise ValueError("Esa pista no tiene máquina")
                        cfg = {k: c[k] for k in ("estilo", "seed", "modo", "octava", "techo", "recorrido", "doble", "vel_random") + TOCADO_PATRON if k in c}
                        cfg.update(activo=True, salida=p["salida"], canal=int(p["canal"]))
                        te.configurar(cfg, ctx.motor._enviar_crudo)
                    else:
                        te.configurar(None, ctx.motor._enviar_crudo)
                elif accion == "grabar":
                    te.grabar(max(1, min(512, int(datos.get("pasos", 64)))))
                elif accion == "cancelar":
                    te.cancelar()
                self._json(te.estado())

        def _estudio_tocado_clip(self, datos):
            """Los golpes grabados hechos notas: {cfg, golpes, largo (pulsos), compases, cuantizar, armonia?}.
            Con la armonía de la parte (pura: su tónica y escala). Devuelve {notas, contexto}."""
            from .tocado_estudio import clip
            arm = datos.get("armonia") if isinstance(datos.get("armonia"), dict) else {}
            with ctx.candado:
                tema = dict((ctx.estudio.arreglo or {}).get("tema") or {})
            tonica, escala, tono = arm.get("tonica") or tema.get("tonica", "F"), arm.get("escala") or tema.get("escala", "frigio"), int(arm.get("tono") or 0)
            compases = max(1, min(256, int(datos.get("compases", 8))))
            golpes = [g for g in (datos.get("golpes") or [])[:2000] if isinstance(g, list) and len(g) >= 4]
            notas = clip(dict(datos.get("cfg") or {}), golpes, int(datos.get("largo", 96)), compases, tonica, escala, 0, None, datos.get("cuantizar"))
            if tono:
                notas = [[t, max(0, min(127, n + tono)), v, d] for t, n, v, d in notas]
            self._json({"notas": notas, "contexto": {"tonica": tonica, "escala": escala, "tono": tono, "raices": [0] * compases, "pura": True}})

        def _seccion_taller(self, motor, ajustes):
            """La sección del motor como la dejan los ajustes del Taller (de fábrica + lo elegido)."""
            with ctx.candado:
                cfg = copy.deepcopy(ctx.config)
            cfg = estudio._con_ajustes(estudio.de_fabrica(cfg, motor), motor, dict(ajustes or {}))
            if motor.startswith("sec"):
                return cfg["secuencia"][int(motor[3:])]
            return cfg["dialogo"] if motor in ("llamada", "respuesta") else cfg.get(motor, {})

        def _estudio_idea(self, datos):
            """El panel de Ideas dentro del Taller: {motor, ajustes, modo, perfil?, variante?, evitar?}.
            modo «seccion» (otra seed dentro del perfil de la escena), «ritmo» (otro ritmo, misma idea)
            o «todo» (azar completo, puede escribir un step sequencer). Devuelve {seed, cambios, resumen}."""
            motor, modo = str(datos.get("motor", "")), str(datos.get("modo", ""))
            ajustes = dict(datos.get("ajustes") or {})
            ajustes.pop("densidad", None); ajustes.pop("gate", None)
            sec = self._seccion_taller(motor, ajustes)
            if not motor.startswith("sec") and motor not in ("llamada", "respuesta"):
                raise ValueError("Esto es para secuencias: en este motor usa «Otra idea»")
            if modo == "seccion":
                r = calculo.ejecutar(perfiles.buscar, sec, str(datos.get("perfil", "groove")), [str(x) for x in (datos.get("evitar") or [])][:16])
                self._json({"seed": r["seed"], "cambios": r["cambios"], "resumen": r.get("resumen", "")})
            elif modo == "ritmo":
                r = perfiles.version(sec, str(datos.get("perfil", "groove")), int(datos.get("variante", 1) or 1))
                self._json({"seed": sec.get("seed", ""), "cambios": r.get("cambios", r), "resumen": r.get("resumen", "")})
            elif modo == "todo":
                seed = "%04X-%04X" % (random.randrange(65536), random.randrange(65536))
                base = normalizar({"secuencia": [sec]})["secuencia"][0]
                cambios = anclas.todo_nuevo(base, seed, None)
                final = normalizar({"secuencia": [dict(base, **cambios)]})["secuencia"][0]
                for k in ("roll", "roll_gen", "recorrido", "roll_estado", "posicion"):
                    cambios[k] = final[k]
                nombre = final["estilo"] if final["estilo"] not in ("clasico", "psytrance") else f"{final['estilo']} · {final.get('figura', '')}"
                self._json({"seed": seed, "cambios": cambios, "resumen": "step sequencer escrito por la seed" if final["estilo"] == "roll" else nombre})
            else:
                raise ValueError("Modo desconocido")

        def _estudio_formacion(self, datos):
            """Formación para los instrumentos del Taller: {seed, motores}. Devuelve, por motor, la sección
            que eligió (estilo, figura, seed…) y su papel. No guarda nada: el Taller genera con eso."""
            seed = str(datos.get("seed") or "").strip()[:24] or "%04X" % random.randrange(65536)
            motores = [str(m) for m in (datos.get("motores") or [])]
            with ctx.candado:
                base = copy.deepcopy(ctx.config)
            for m in motores:
                base = estudio.de_fabrica(base, m)
            cfg, roles, nombre, puntos, _detalle = calculo.ejecutar(formacion.armar, base, seed, motores)
            fuera = {"salida", "canal", "nombre", "activo", "activa"}
            secciones = {}
            for m in roles:
                s = cfg["secuencia"][int(m[3:])] if m.startswith("sec") else cfg["dialogo"] if m in ("llamada", "respuesta") else cfg.get(m, {})
                secciones[m] = {k: v for k, v in s.items() if k not in fuera}
            self._json({"seed": seed, "nombre": nombre, "secciones": secciones, "roles": formacion.describir(roles, cfg), "papeles": roles})

        def _estudio_juntas(self, datos):
            """Varias pistas del Taller generadas juntas (con la Relación): {pedidos: [{motor, ajustes, seed}],
            compases, vinculo}. Densidad y largo de nota exactos por pista, como /api/estudio/generar."""
            pedidos, extra = [], {}
            for p in (datos.get("pedidos") or [])[:12]:
                aj = dict(p.get("ajustes") or {})
                dens, gate = aj.pop("densidad", None), aj.pop("gate", None)
                if dens is not None and str(p["motor"]).startswith("sec") and aj.get("estilo") != "roll":
                    aj["densidad"], dens = float(dens), None       # fraseo, en el motor
                elif dens is not None:
                    aj["densidad"] = 1.0
                seed = str(p.get("seed") or "%04X-%04X" % (random.randrange(65536), random.randrange(65536)))[:20]
                aj["seed"] = seed
                pedidos.append({"motor": str(p["motor"]), "ajustes": aj})
                extra[str(p["motor"])] = (dens, gate, seed)
            compases = int(datos.get("compases", 8))
            with ctx.candado:
                cfg = copy.deepcopy(ctx.config)
            vin = datos.get("vinculo") if isinstance(datos.get("vinculo"), dict) else None
            res = calculo.ejecutar(estudio.capturar_juntas, cfg, pedidos, compases, vin,
                                   datos.get("armonia") if isinstance(datos.get("armonia"), dict) else None)
            out = {}
            for m, r in res.items():
                dens, gate, seed = extra[m]
                aj = next(p["ajustes"] for p in pedidos if p["motor"] == m)
                notas = estudio.exacto(r["notas"], compases, None if dens is None else float(dens), None if gate is None else float(gate), seed, r.get("frase", 0),
                                       aj.get("estilo") in ("acidotd3", "flauta"))
                out[m] = {"seed": seed, "notas": notas, "compartido": r["compartido"], "contexto": r.get("contexto")}
                if aj.get("estilo") == "goapsy" and m.startswith("sec"):
                    out[m]["modula"] = goapsy.modula(seed, aj, cfg["secuencia"][int(m[3:])]["salida"])
            self._json({"pistas": out})

        def _kit_mc(self, datos):
            """A qué pad de la MC-101 va cada sonido, su nombre y su papel: {pads, nombres, papeles}."""
            with ctx.candado:
                self._json({"ok": True, "kit_mc": kit_mc.guardar(datos)})

        def _estudio_nota(self, datos):
            """El editor de clips: suena una nota corta en la máquina de la pista (al ponerla o moverla)."""
            with ctx.candado:
                p = next((x for x in (ctx.estudio.arreglo or {}).get("pistas", []) if x["id"] == datos.get("pista") and x.get("salida")), None)
                if p is None:
                    raise ValueError("Esa pista no tiene máquina")
                nota, vel = max(0, min(127, int(datos.get("nota", 60)))), max(1, min(127, int(datos.get("vel", 100))))
                salida, canal = p["salida"], int(p["canal"]) - 1
                if p.get("tipo") == "kit" and not datos.get("directo"):
                    nota = kit_mc.pad(nota)
                ctx.motor._enviar_crudo(salida, "note_on", canal, nota, vel)
            ms = max(40, min(1000, int(datos.get("ms", 180))))

            def soltar():
                with ctx.candado:
                    ctx.motor._enviar_crudo(salida, "note_off", canal, nota, 0)
            threading.Timer(ms / 1000, soltar).start()
            self._json({"ok": True})

        def _muestra_borrar(self, datos):
            ctx.sampler.borrar(str(datos.get("nombre", "")))
            self._json({"ok": True, "muestras": ctx.sampler.lista()})

        def _muestra_probar(self, datos):
            """Suena ya en la Raspberry (por el DAC)."""
            ok = ctx.sampler.disparar(str(datos.get("nombre", "")), int(datos.get("vel", 110)), str(datos.get("lado", "ambos")))
            if not ok:
                raise ValueError(ctx.sampler.error or ctx.sampler.disponible() or "No pude tocar ese sample")
            self._json({"ok": True, "estado": ctx.sampler.estado()})

        def _estudio_dac(self, datos):
            """La salida de audio de la Raspberry: {dispositivo, latencia_ms, compensa_ms, volumen}."""
            ctx.sampler.poner_ajustes(datos)
            self._json({"ok": True, "estado": ctx.sampler.estado()})

        def _estudio_grabar(self, datos):
            """Grabar perillas: {grabando, modo: escribir|latch|touch}."""
            with ctx.candado:
                ctx.estudio.grabar(bool(datos.get("grabando")), datos.get("modo"))
                self._json(dict(self._estado_estudio(), ok=True, arreglo=ctx.estudio.arreglo))

        def _estudio_aprender(self, datos):
            """MIDI learn: {pista, cc_destino} espera la próxima perilla; {cancelar: true} deja de esperar."""
            with ctx.candado:
                e = ctx.estudio
                if datos.get("cancelar"):
                    e.aprendiendo = None
                else:
                    pid = str(datos.get("pista", ""))
                    if not any(p["id"] == pid for p in (e.arreglo or {}).get("pistas", [])):
                        raise ValueError("Esa pista no existe")
                    e.aprendiendo = {"pista": pid, "cc_destino": max(0, min(127, int(datos.get("cc_destino", 74))))}
                self._json(dict(self._estado_estudio(), ok=True))

        def _estudio_bateria(self, datos):
            """Fills para una pista de batería: {estilo, pasos, papeles | kit y filas | samples, voces, cuantas, crash}.
            Los beats se componen en la página (goa/web/baterista.js), no aquí."""
            papeles = [x for x in (datos.get("papeles") or []) if x in beats.PAPELES][:4] or list(beats.PAPELES)
            notas_slot, motor = None, "bateria"
            if datos.get("kit"):
                # Kit (MC-101 u otra): cada papel va a la nota de su fila.
                con = [f for f in estudio.validar_filas_kit(datos.get("filas")) if f["papel"] in beats.ROLES]
                if not any(f["papel"] in ("bombo", "caja") for f in con):
                    raise ValueError("Para un fill, dale a alguna fila del kit el papel bombo o caja")
                papeles, notas_slot, motor = [f["papel"] for f in con], [f["nota"] for f in con], "kit"
            elif datos.get("samples"):
                # Pista de samples: cada slot con su papel; la nota es 36 + slot.
                papeles = [str(x) for x in (datos.get("papeles") or [])][:estudio.MAX_SLOTS]
                notas_slot, motor = [estudio.NOTA_SLOT + k for k in range(len(papeles))], "samples"
                if not any(x in beats.PAPELES for x in papeles):
                    raise ValueError("Para un fill, dale a algún slot el papel bombo o caja")
            base, res = "%04X" % random.randrange(65536), []
            for k in range(max(1, min(12, int(datos.get("cuantas", 8))))):
                seed = f"{base}-{k}"
                tipo = datos.get("estilo") if datos.get("estilo") in beats.FILLS else random.choice(list(beats.FILLS))
                pasos = max(2, min(32, int(datos.get("pasos", 8))))
                notas = beats.fill(tipo, pasos, seed, papeles, notas=notas_slot,
                                   voces=[v for v in (datos.get("voces") or ["bombo", "caja"]) if v in ("bombo", "caja", "tom")])
                comp = max(1, -(-pasos // 16))
                res.append({"seed": seed, "clip": {"nombre": f"Fill {tipo} · {comp}c", "motor": motor, "estilo": f"Fill {tipo}", "seed": seed, "compases": comp,
                                                   "notas": notas, "contexto": None, "crash": bool(datos.get("crash", True)) and tipo in ("baterista", "mezcla")}})
            self._json({"candidatas": res})

        def _estudio_poner(self, arreglo):
            with ctx.candado:
                e = ctx.estudio
                arreglo["activo"] = e.activo
                arreglo["rev"] = (e.arreglo or {}).get("rev", 0) + 1
                e.soltar(ctx.motor._enviar_crudo)
                e.escucha = None
                e.poner(arreglo)
            estudio.escribir(arreglo)

        def _estudio_nuevo(self, datos):
            """Un tema desde cero: {nombre, tonica, escala, bpm, plantilla? | partes y compases}."""
            with ctx.candado:
                cfg = copy.deepcopy(ctx.config)
                antes = copy.deepcopy(ctx.estudio.arreglo) or {}
            plantilla = datos.get("plantilla") or None
            if plantilla and plantilla not in {p["clave"] for p in plantillas.lista() + plantillas_estudio.lista()}:
                raise ValueError("Esa plantilla no existe")
            a = estudio.tema_nuevo(cfg, str(datos.get("nombre") or "Tema nuevo"), datos.get("tonica", "F"), datos.get("escala", "frigio"),
                                   datos.get("bpm", 140), plantilla, max(1, min(32, int(datos.get("partes", 8)))),
                                   max(1, min(64, int(datos.get("compases", 16)))))
            for k in ("filtro_bajo", "filtro_bajo_cc", "filtro_bajo_reposo"):   # a dónde va el filtro del bajo se conserva
                if antes.get(k) is not None:
                    a[k] = antes[k]
            self._estudio_poner(a)
            self._json({"ok": True, "arreglo": a})

        def _estudio_tema_guardar(self, datos):
            with ctx.candado:
                a = copy.deepcopy(ctx.estudio.arreglo)
            nombre = estudio.guardar_tema(a, datos.get("nombre"))
            if datos.get("nombre"):
                a["tema"]["nombre"] = str(datos["nombre"])[:48]
                self._estudio_poner(a)
            self._json({"ok": True, "archivo": nombre, "temas": estudio.temas()})

        def _estudio_tema_abrir(self, datos):
            a = estudio.abrir_tema(str(datos.get("archivo", "")))
            self._estudio_poner(a)
            self._json({"ok": True, "arreglo": a})

        def _estudio_pincel(self, datos):
            """Un pincel del explorador sobre una frase: {notas, compases, tipo, zona [a, b] en pulsos, seed, params, opciones}."""
            compases = max(1, min(estudio.MAX_COMPASES_CLIP, int(datos.get("compases", 1))))
            largo = compases * estudio.TICKS_POR_COMPAS
            notas = estudio.validar({"clips": {"x": {"compases": compases, "notas": datos.get("notas") or []}}})["clips"]["x"]["notas"]
            with ctx.candado:
                ton = mutar.tonalidad_de(ctx.config)
            if datos.get("tonica") in estudio.NOTAS and datos.get("escala") in estudio._escalas():
                ton = mutar.tonalidad_de({"musica": {"tonica": datos["tonica"], "escala": datos["escala"]}})
            zona = datos.get("zona") or [0, largo]
            res = mutar.pincel(notas, largo, str(datos.get("tipo", "")), (int(zona[0]), int(zona[1])), str(datos.get("seed", "1")), ton,
                               datos.get("params") if isinstance(datos.get("params"), dict) else {},
                               datos.get("opciones") if isinstance(datos.get("opciones"), dict) else None)
            self._json({"notas": res})

        def _tramo_composicion(self, datos):
            """Lo común de variaciones y armonizador: (notas, largo, tonalidad, tónica, escala)."""
            compases = max(1, min(16, int(datos.get("compases", 1))))
            largo = compases * estudio.TICKS_POR_COMPAS
            notas = estudio.validar({"clips": {"x": {"compases": compases, "notas": datos.get("notas") or []}}})["clips"]["x"]["notas"]
            with ctx.candado:
                ton = mutar.tonalidad_de(ctx.config)
                cfg = ctx.config.get("musica", {})
            tonica, escala = cfg.get("tonica", "F"), cfg.get("escala", "frigio")
            if datos.get("tonica") in estudio.NOTAS and datos.get("escala") in estudio._escalas():
                tonica, escala = datos["tonica"], datos["escala"]
                ton = estudio._ton(tonica, escala)
            return notas, largo, ton, tonica, escala

        def _estudio_variaciones(self, datos):
            """Variaciones de un motivo (inversión, retrógrado, rotar, otro modo…): {notas, compases, tonica, escala}."""
            notas, largo, ton, tonica, escala = self._tramo_composicion(datos)
            otras = []
            for nombre, clave in (("frigio dominante", "frigio_dominante"), ("doble armónica", "doble_armonica"), ("menor armónica", "menor_armonica")):
                if clave != escala and clave in estudio._escalas():
                    otras.append((nombre, estudio._ton(tonica, clave)))
            self._json({"candidatas": composicion.variaciones(notas, largo, ton, otras[:2])})

        def _estudio_armonizar(self, datos):
            """Voces que acompañan una melodía (octavas, terceras, contrapunto, bajos): {notas, compases, tonica, escala, seed}."""
            notas, largo, ton, _t, _e = self._tramo_composicion(datos)
            seed = str(datos.get("seed") or "%04X" % random.randrange(65536))[:24]
            self._json({"seed": seed, "candidatas": composicion.armonizar(notas, largo, ton, seed)})

        def _estudio_mutar(self, datos):
            """Explorador: `cuantas` variantes de un trozo (notas de `compases` compases)."""
            compases = max(1, min(16, int(datos.get("compases", 1))))
            largo = compases * estudio.TICKS_POR_COMPAS
            notas = estudio.validar({"clips": {"x": {"compases": compases, "notas": datos.get("notas") or []}}})["clips"]["x"]["notas"]
            with ctx.candado:
                ton = mutar.tonalidad_de(ctx.config)
            if datos.get("tonica") in estudio.NOTAS and datos.get("escala") in estudio._escalas():
                ton = estudio._ton(datos["tonica"], datos["escala"])   # la armonía del tramo
            seed = str(datos.get("seed") or "%04X" % random.randrange(65536))[:24]
            cuantas = max(1, min(16, int(datos.get("cuantas", 8))))
            self._json({"seed": seed, "candidatas": calculo.ejecutar(mutar.candidatas, notas, largo, seed, datos.get("opciones"), ton, cuantas)})

        def _estudio_escuchar(self, datos):
            """Explorador: prueba unas notas en una pista (en loop), o deja de probar ({} o pista vacía)."""
            pista = str(datos.get("pista") or "")
            with ctx.preparando:
                escucha = None
                if pista:
                    compases = max(1, min(64, int(datos.get("compases", 1))))
                    notas = estudio.validar({"clips": {"x": {"compases": int(datos.get("largo") or compases), "notas": datos.get("notas") or []}}})["clips"]["x"]["notas"]
                    junto, en_linea = [], lambda x: {"clip": str(x.get("clip") or "")[:64], "corte": max(0, int(x.get("corte") or 0))}
                    for j in (datos.get("junto") or [])[:12]:   # el Taller escucha la escena entera
                        if isinstance(j, dict) and j.get("pista"):
                            jn = estudio.validar({"clips": {"x": {"compases": int(j.get("largo") or compases), "notas": j.get("notas") or []}}})["clips"]["x"]["notas"]
                            junto.append({"pista": str(j["pista"]), "notas": jn, "contexto": estudio.validar_contexto(j.get("contexto")), **en_linea(j)})
                    escucha = {"pista": pista, "notas": notas, "compases": compases, "contexto": estudio.validar_contexto(datos.get("contexto")),
                                 "desde": max(0, int(datos.get("desde") or 0)), "pasos": max(0, int(datos.get("pasos") or 0)),
                                 "loop": bool(datos.get("loop")), "junto": junto, "solo": bool(datos.get("solo")),
                                 "limpio": bool(datos.get("limpio")), **en_linea(datos)}
                e = ctx.estudio
                with ctx.candado:
                    arreglo, rev = e.arreglo, (e.arreglo or {}).get("rev", 0)
                listo = e.compilar_aparte(arreglo, escucha)# sin el candado: el reloj no espera
                with ctx.candado:
                    e.soltar(ctx.motor._enviar_crudo)
                    if e.arreglo is arreglo and (arreglo or {}).get("rev", 0) == rev:
                        e.adoptar(listo)
                    else:                                 # justo cambió el tema: se rehace con el nuevo
                        e.escucha = escucha
                        e.compilar()
                    activo = e.activo
                self._json({"ok": True, "activo": activo})

        # --- El módulo de la FM-1 (goa/shrub_modulo.py) ---

        def _fm1_generar(self, datos):
            """Un parche por seed ({tipo, seed, aventura, patch, candados}) o uno cercano ({mutar: 1-100, patch})."""
            seed = str(datos.get("seed") or "")[:20] or secrets.token_hex(3).upper()
            if datos.get("mutar"):
                p = shrub_modulo.mutar(datos.get("patch"), seed, datos["mutar"])
            else:
                candados = [c for c in datos.get("candados") or [] if c in shrub_modulo.GRUPOS] if isinstance(datos.get("candados"), list) else []
                p = shrub_modulo.generar(str(datos.get("tipo") or "lead"), seed, datos.get("aventura", 50), datos.get("patch"), candados, shrub_banco.elegir(""))
            self._json({"patch": p})

        def _fm1_probar(self, datos):
            """Carga el parche al tiro. `forzar`: entero, con el preset de base. `toca`: además una frase corta, si no está sonando el tema."""
            p = shrub_modulo.validar(datos.get("patch"))
            if p is None:
                raise ValueError("Falta el parche")
            propias = shrub_banco.elegir("")
            with ctx.candado:
                a = ctx.estudio.arreglo or {}
                pista = next((x for x in a.get("pistas", []) if x["id"] == str(datos.get("pista") or "") and x.get("salida")), None)
                if pista is None:
                    raise ValueError("Esa pista no tiene máquina")
                salida, canal, bpm = pista["salida"], int(pista["canal"]) - 1, (a.get("tema") or {}).get("bpm") or 140
                suena = bool(ctx.estudio.activo and ctx.estudio.corriendo)
                ctx.motor._enviar_crudo(salida, "shrub", canal, shrub_modulo.lista(p, propias, bpm, pista.get("nivel", 100)), 1 if datos.get("forzar") else 0)
            if datos.get("toca"):
                if suena:
                    raise ValueError("El tema está sonando: escúchalo ahí, o páralo para tocar la prueba")
                shrub_modulo.tocar(ctx, salida, canal, p["tipo"], bpm)
            self._json({"ok": True})

        def _fm1_guardar(self, datos):
            pid = shrub_modulo.guardar(datos.get("patch"), str(datos.get("nombre") or ""), datos.get("fav"), str(datos.get("id") or "") or None)
            self._json({"ok": True, "id": pid, "parches": shrub_modulo.libreria()["parches"]})

        def _fm1_borrar(self, datos):
            shrub_modulo.borrar(str(datos.get("id") or ""))
            self._json({"ok": True, "parches": shrub_modulo.libreria()["parches"]})

        def _fm1_base(self, datos):
            shrub_modulo.ajustar(datos.get("base"))
            aj = shrub_modulo.libreria()["ajustes"]
            fm1 = getattr(ctx.puertos, "fm1", None)
            if fm1:
                fm1.base = aj["base"]
                fm1.olvidar()
            self._json({"ok": True, "ajustes": aj})

        def _fm1_tablas(self, datos):
            """Las tablas propias: {banco: lo que dice el .shrubbank} o {quitar: true}. Solo se guardan nombre, nivel y usos."""
            shrub_banco.elegir("no") if datos.get("quitar") else shrub_banco.de_banco(datos.get("banco"))
            self._json({"ok": True, "opciones": shrub_modulo.opciones()})

        # --- El módulo de la MicroFreak (goa/microfreak.py) ---

        def _freak_generar(self, datos):
            """Un parche por seed ({tipo, seed, aventura, patch, candados}) o uno cercano ({mutar: 1-100, patch})."""
            seed = str(datos.get("seed") or "")[:20] or f"{secrets.token_hex(4).upper()}"
            base = datos.get("patch") if isinstance(datos.get("patch"), dict) else None
            if datos.get("mutar") and base:
                p = microfreak.mutar(base, seed, datos.get("mutar"))
            else:
                candados = [c for c in datos.get("candados") or [] if c in microfreak.GRUPOS] if isinstance(datos.get("candados"), list) else []
                p = microfreak.generar(str(datos.get("tipo") or "lead"), seed, datos.get("aventura", 50), base, candados, datos.get("samples") is True)
            self._json({"patch": p})

        def _freak_probar(self, datos):
            """Carga el parche en la máquina al tiro. `forzar`: entero, aunque Yantra crea que ya está puesto."""
            p = microfreak.validar(datos.get("patch"))
            if p is None:
                raise ValueError("Falta el parche")
            salida, canal = "", 0
            with ctx.candado:
                pista = next((x for x in (ctx.estudio.arreglo or {}).get("pistas", []) if x["id"] == str(datos.get("pista") or "")), None)
                if pista:
                    salida, canal = pista["salida"], pista["canal"] - 1
                ctx.motor._enviar_crudo(salida, "freak", canal, microfreak.pares(p), 1 if datos.get("forzar") else 0)
            self._json({"ok": True})

        def _freak_guardar(self, datos):
            pid = microfreak.guardar(datos.get("patch"), str(datos.get("nombre") or ""), datos.get("fav"), str(datos.get("id") or "") or None)
            self._json({"ok": True, "id": pid, "parches": microfreak.libreria()["parches"]})

        def _freak_borrar(self, datos):
            microfreak.borrar(str(datos.get("id") or ""))
            self._json({"ok": True, "parches": microfreak.libreria()["parches"]})

        def _freak_ajustes(self, datos):
            microfreak.ajustar(str(datos.get("via") or ""))
            freak = getattr(ctx.puertos, "freak", None)
            if freak:
                freak.cambiar_via(str(datos["via"]))
            self._json({"ok": True, "ajustes": microfreak.libreria()["ajustes"], "estado": freak.estado() if freak else {}})

        def _freak_ritmo(self, datos):
            """Las notas de la percusión: {ritmo, compases, raiz, escala, ocupados (pasos 0-15 del beat)}."""
            esc = datos.get("escala") if isinstance(datos.get("escala"), list) else [0, 1, 3, 5, 7, 8, 10]
            ocup = {int(x) for x in datos.get("ocupados") or [] if isinstance(x, (int, float)) and 0 <= x < 16}
            r = datos.get("ritmo") if isinstance(datos.get("ritmo"), dict) else {}
            compases = max(1, min(64, int(datos.get("compases") or 8)))
            self._json({"notas": microfreak.ritmo(r, compases, max(24, min(96, int(datos.get("raiz") or 50))),
                                                  [int(x) for x in esc if isinstance(x, (int, float))], ocup)})

        def _estudio_partes(self, datos):
            """Pone al día las partes de la regla con las del tema (no mueve las regiones)."""
            with ctx.candado:
                a = copy.deepcopy(ctx.estudio.arreglo)
                a["partes"] = estudio.partes_de(ctx.config)
                a["rev"] = a.get("rev", 0) + 1
                ctx.estudio.poner(a)
            estudio.escribir(a)
            self._json({"ok": True, "partes": a["partes"]})

        def _estructura(self, datos):
            """La manda el editor de templates del PC: queda como una plantilla más («Editor · …»).
            No toca el tema abierto; si es una versión nueva de la plantilla del tema, se avisa."""
            clave, nueva, version = plantillas.guardar_estructura(datos)
            with ctx.candado:
                del_tema = plantillas.clave_de(ctx.config["cancion"].get("nombre")) == clave
            self._json({"ok": True, "clave": clave, "nueva": nueva, "version": version,
                        "aviso": (None if nueva or not del_tema else
                                  "Es la plantilla de tu tema: usa «Actualizar con la plantilla» para poner al día sus partes")})

        def _tema_evolucionar(self, datos):
            """Yantra 2 · el dado del tema: una seed arma la Formación (roles que se complementan)
            y la reparte por todas las partes en arcos según su tipo (goa/arcos.py). Cada parte
            queda con su propia escena. {seed?, motores?, semitono?}. La app lo deshace con la foto
            de las partes."""
            seed = str(datos.get("seed") or "").strip()[:24] or "%04X" % random.randrange(65536)
            with ctx.candado:
                base = copy.deepcopy(ctx.config)
            partes = base.get("parte", [])
            if not partes:
                raise ValueError("El tema no tiene partes: carga una plantilla o una estructura del editor")
            if len(partes) > forma.MAX_ESCENAS:
                raise ValueError(f"El tema tiene {len(partes)} partes y caben {forma.MAX_ESCENAS} escenas")
            arcos.recordar_lo_tuyo(base)   # lo que prendiste o apagaste a mano desde el último dado
            opciones = dict(datos.get("opciones")) if isinstance(datos.get("opciones"), dict) else {}
            roles_pedidos = datos.get("roles") if isinstance(datos.get("roles"), dict) else {}
            fuera = [m for m, r in roles_pedidos.items() if r == "fuera"]
            fijos = {m: r for m, r in roles_pedidos.items() if r in ("lead", "contra", "pulso", "climax", "adorno", "canto")}
            opciones["roles"] = fijos
            motores = [str(m) for m in (datos.get("motores") or [])] or arcos.motores_activos(base, fuera)
            if not any(m.startswith("sec") for m in motores):
                raise ValueError("Deja al menos una secuencia en el tema: la formación necesita un lead")
            estilo = str(datos.get("estilo") or "")
            if estilo and estilo not in formacion.FORMACIONES:
                raise ValueError("Ese estilo de tema no existe")
            cfg, roles, nombre, puntos, _ = formacion.armar(base, seed, motores, estilo, fijos)
            plan, ts, lista = arcos.evolucion_arcos(cfg, roles, partes, seed, bool(datos.get("semitono")), estilo, opciones)
            with ctx.candado:
                actual = copy.deepcopy(ctx.config)
                if len(actual.get("parte", [])) != len(partes):
                    raise ValueError("Las partes cambiaron mientras se armaba: vuelve a tirar el dado")
                usadas = {p["escena"] for p in actual["parte"] if p["escena"] >= 0}
                sueltas = [e for i, e in enumerate(actual["escena"]) if i not in usadas]
                escenas = []
                for j, (p, (c, _)) in enumerate(zip(actual["parte"], plan)):
                    escenas.append(arcos.escena_para(c, p["nombre"], p.get("energia", 0.5)))
                    p["escena"] = j
                    if not p.get("tipo") or p.get("tipo") != ts[j] and partes[j].get("tipo") == ts[j]:
                        p["tipo"] = ts[j]
                    p["a_mano"] = partes[j].get("a_mano", "")
                    p["dado_voces"] = json.dumps(arcos.voces_de(c), sort_keys=True)
                    for campo, valor in (c.get("_parte") or {}).items():   # que suene escrito: tensión, anticipa
                        p[campo] = valor
                actual["escena"] = escenas + sueltas[:max(0, forma.MAX_ESCENAS - len(escenas))]
                actual["formacion"] = cfg["formacion"]
                # lo de arriba (lo que suena al editar) con las voces del tema prendidas: cada parte
                # ya trae las suyas, y el bajo y los pads no quedan apagados al tocar una parte
                for m in roles:
                    if m.startswith("sec"):
                        actual["secuencia"][int(m[3:])]["activa"] = True
                    elif m in actual and isinstance(actual[m], dict):
                        actual[m]["activo"] = True
                actual["cancion"]["activa"] = True
                ctx.editando = None
                ctx.config = normalizar(actual)
                ctx.motor.aplicar_config(ctx.config)
                aviso = self._guardar_activa()
            perdidas = max(0, len(sueltas) - max(0, forma.MAX_ESCENAS - len(plan)))
            self._responder(aviso, seed=seed, nombre=nombre, roles=formacion.describir(roles, cfg),
                            partes=[t for _, t in plan], arcos=len(lista),
                            perdidas=perdidas)

        def _en_todo_el_tema(self, fn):
            """Aplica fn(dict) a lo que suena y a los datos de cada escena (al vuelo, en todo el tema)."""
            ctx.config = copy.deepcopy(ctx.config)
            fn(ctx.config)
            for e in ctx.config["escena"]:
                d = json.loads(e["datos"]) if isinstance(e["datos"], str) else e["datos"]
                fn(d)
                e["datos"] = json.dumps(d, ensure_ascii=False)
            ctx.config = normalizar(ctx.config)
            ctx.motor.aplicar_config(ctx.config)
            return self._guardar_activa()

        def _tema_octava(self, datos):
            """Sube o baja una octava una voz en todo el tema (la tuya, encima de la de la seed):
            {voz: "sec0"… | "bajo", delta: ±1}"""
            voz, delta = str(datos.get("voz", "")), max(-1, min(1, int(datos.get("delta", 0))))
            with ctx.candado:
                if voz.startswith("sec"):
                    i = int(voz[3:])
                    if not 0 <= i < len(ctx.config["secuencia"]):
                        raise ValueError("Esa voz no existe")
                    actual = ctx.config["secuencia"][i].get("octava_mano", 0)
                    nuevo = max(-3, min(3, actual + delta))

                    def fn(d):
                        if i < len(d.get("secuencia") or []):
                            d["secuencia"][i]["octava_mano"] = nuevo
                elif voz == "bajo":
                    nuevo = max(-2, min(2, int(ctx.config["bajo"].get("octava", 0)) + delta))

                    def fn(d):
                        if isinstance(d.get("bajo"), dict):
                            d["bajo"]["octava"] = nuevo
                else:
                    raise ValueError("Esa voz no existe")
                aviso = self._en_todo_el_tema(fn)
            self._json({"ok": True, "aviso": aviso, "octava": nuevo})

        def _tema_tono(self, datos):
            """Sube o baja el tono de todo el tema en semitonos (todas las partes juntas): {delta: ±1}"""
            from .escalas import nombre_a_clase
            delta = max(-6, min(6, int(datos.get("delta", 0))))
            notas = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
            mover = lambda t: notas[(nombre_a_clase(t) + delta) % 12]
            with ctx.candado:
                def fn(d):
                    for clave in ("musica", "armonia_tema"):
                        if isinstance(d.get(clave), dict) and d[clave].get("tonica"):
                            d[clave]["tonica"] = mover(d[clave]["tonica"])
                aviso = self._en_todo_el_tema(fn)
                tonica = ctx.config["musica"]["tonica"]
            self._json({"ok": True, "aviso": aviso, "tonica": tonica})

        def _tema_variar(self, datos):
            """Una parte que se parece a otra recibe una novedad clara (otra idea en una voz que no
            es la protagonista, fantasmas en el bajo). {parte, seed?}"""
            j = int(datos["parte"])
            seed = str(datos.get("seed") or "%04X" % random.randrange(65536))[:24]
            with ctx.candado:
                if not 0 <= j < len(ctx.config["parte"]):
                    raise ValueError("Esa parte no existe")
                ctx.config = dict(ctx.config, escena=list(ctx.config["escena"]))
                p = ctx.config["parte"][j]
                compartida = p["escena"] >= 0 and sum(1 for q in ctx.config["parte"] if q["escena"] == p["escena"]) > 1
                if compartida:   # la escena es de varias partes: esta pasa a tener la suya
                    if len(ctx.config["escena"]) >= forma.MAX_ESCENAS:
                        raise ValueError(f"Ya hay {forma.MAX_ESCENAS} escenas: no cabe una propia para {p['nombre']}")
                    ctx.config["escena"].append(dict(ctx.config["escena"][p["escena"]], nombre=p["nombre"][:24]))
                    p["escena"] = len(ctx.config["escena"]) - 1
                idx = self._escena_de_parte(j)
                cfg_p = forma.mezclar(ctx.config, ctx.config["escena"][idx])
                nueva, texto = arcos.variar(cfg_p, seed)
                ctx.config["escena"][idx] = arcos.escena_para(nueva, p["nombre"], ctx.config["escena"][idx].get("energia", 0.5))
                relanzar = self._cambiar_escenas({idx})
                aviso = self._guardar_activa() if relanzar is None else None
            if relanzar is not None:
                self._escena_lanzar({"indice": relanzar, "compases": 1})
                return
            self._json({"ok": True, "aviso": aviso, "texto": texto})

        def _mapa_vista(self, datos):
            clave = str(datos.get("clave", ""))
            if clave not in mapas.MAPAS:
                raise ValueError("Ese mapa no existe")
            with ctx.candado:
                partes = [dict(p) for p in ctx.config.get("parte", [])]
            tipos = datos.get("tipos") if isinstance(datos.get("tipos"), list) else None
            self._json({"ok": True, "partes": mapas.vista(clave, partes, tipos)})

        def _mapa(self, datos):
            """Pone un mapa: cada parte recibe su escena (armonía, qué suena, estilos). Con
            `usar_partes`, sobre las partes que ya hay; si no, con la estructura del mapa (tema nuevo)."""
            clave = str(datos.get("clave", ""))
            if clave not in mapas.MAPAS:
                raise ValueError("Ese mapa no existe")
            usar = bool(datos.get("usar_partes", True)) and bool(ctx.config.get("parte"))
            with ctx.candado:
                tipos = datos.get("tipos") if isinstance(datos.get("tipos"), list) else None
                partes, escenas, tema = mapas.aplicar(ctx.config, clave, usar_partes=usar, tipos=tipos, sintes=datos.get("sintes") if isinstance(datos.get("sintes"), list) else bool(datos.get("sintes")))
                ctx.editando = None
                ctx.config["parte"] = partes
                ctx.config["escena"] = escenas
                ctx.config["armonia_tema"] = tema
                ctx.config["forma"]["escena"] = -1
                ctx.config["forma"]["piloto"] = False
                ctx.config["cancion"]["activa"] = True
                if not usar:
                    ctx.config["cancion"]["nombre"] = f"Mapa {mapas.MAPAS[clave]['nombre']}"
                ctx.config = normalizar(ctx.config)
                ctx.motor.aplicar_config(ctx.config)
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _cancion_actualizar(self, datos):
            """Pone al día los largos de la canción armada con su plantilla, sin perder escenas ni ajustes."""
            clave = str(datos.get("clave") or plantillas.clave_de(ctx.config["cancion"].get("nombre")) or "")
            if clave not in plantillas.todas():
                raise ValueError("No sé de qué plantilla es esta canción")
            with ctx.candado:
                partes, cambios = plantillas.actualizar(ctx.config["parte"], clave)
                if len(partes) > MAX_PARTES:
                    raise ValueError(f"Quedarían más de {MAX_PARTES} partes")
                ctx.config["parte"] = partes
                ctx.config["cancion"]["nombre"] = plantillas.todas()[clave]["nombre"]
                ctx.config = normalizar(ctx.config)
                ctx.motor.aplicar_config(ctx.config)
                aviso = self._guardar_activa()
            self._responder(aviso, cambios=cambios)

        def _parte_nueva(self, datos):
            """Agrega una parte a la canción con lo que suena ahora como su escena."""
            with ctx.candado:
                if len(ctx.config["parte"]) >= MAX_PARTES:
                    raise ValueError(f"Máximo {MAX_PARTES} partes")
                escenas = ctx.config["escena"]
                if len(escenas) >= forma.MAX_ESCENAS:
                    raise ValueError(f"Ya hay {forma.MAX_ESCENAS} escenas: borra una o usa una que ya exista")
                nombre = str(datos.get("nombre") or f"Parte {len(ctx.config['parte']) + 1}").strip()[:24]
                escenas.append(forma.escena_de(ctx.config, nombre))
                energia = ctx.config["forma"]["energia"]
                ctx.config["parte"].append({"nombre": nombre, "compases": max(1, min(256, int(datos.get("compases") or 16))),
                                            "escena": len(escenas) - 1, "energia": energia, "energia_fin": energia,
                                            "entrada": "suave"})
                ctx.config = normalizar(ctx.config)
                ctx.motor.aplicar_config(ctx.config)
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _parte_guardar(self, datos):
            """Guarda lo que suena ahora en la escena de la parte (si no tiene, le crea una)."""
            with ctx.candado:
                p = ctx.config["parte"][int(datos["indice"])]
                escena = forma.escena_de(ctx.config, p["nombre"])
                if p["escena"] < 0:
                    if len(ctx.config["escena"]) >= forma.MAX_ESCENAS:
                        raise ValueError(f"Ya hay {forma.MAX_ESCENAS} escenas: elige una que ya exista para esta parte")
                    ctx.config["escena"].append(escena)
                    p["escena"] = len(ctx.config["escena"]) - 1
                else:
                    ctx.config["escena"][p["escena"]] = forma.escena_de(ctx.config, p["nombre"], ctx.config["escena"][p["escena"]])
                ctx.motor.aplicar_config(ctx.config)
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _escena_de_parte(self, j):
            """La escena de la parte j (si no tiene, se le crea con lo que suena)."""
            p = ctx.config["parte"][j]
            if p["escena"] < 0:
                if len(ctx.config["escena"]) >= forma.MAX_ESCENAS:
                    raise ValueError(f"Ya hay {forma.MAX_ESCENAS} escenas: elige una que ya exista para {p['nombre']}")
                ctx.config["escena"].append(forma.escena_de(ctx.config, p["nombre"]))
                p["escena"] = len(ctx.config["escena"]) - 1
            return p["escena"]

        def _cambiar_escenas(self, cambiadas):
            """Escenas cambiadas desde la línea de tiempo: quedan en la config, y si una es la
            que suena (o la que editas) se vuelve a lanzar, para oír el cambio."""
            ctx.config = dict(ctx.config, escena=list(ctx.config["escena"]))
            ctx.motor.base["escena"] = copy.deepcopy(ctx.config["escena"])
            ctx.motor.base["parte"] = copy.deepcopy(ctx.config["parte"])
            suena = ctx.editando["escena"] if ctx.editando else ctx.config["forma"]["escena"]
            return suena if suena in cambiadas and not ctx.config["cancion"]["activa"] else None

        @staticmethod
        def _seccion(datos, motor):
            """Las secciones de una escena que son de un motor («sec2» = la 3.ª secuencia)."""
            if motor.startswith("sec"):
                return [("secuencia", int(motor[3:]))]
            if motor == "dialogo":
                return [("dialogo", None), ("llamada", None), ("respuesta", None)]
            if motor not in forma.SECCIONES:
                raise ValueError(f"Motor desconocido: {motor}")
            return [(motor, None)]

        def _parte_copiar(self, datos):
            """Copia motores de una parte a otras (solo esos: lo demás de la parte de destino
            queda). Si la parte de destino comparte su escena con otras, cambian todas."""
            desde = int(datos["desde"])
            hacia = [int(j) for j in (datos["hacia"] if isinstance(datos["hacia"], list) else [datos["hacia"]])]
            motores = list(datos["motores"])
            with ctx.candado:
                ctx.config = dict(ctx.config, escena=list(ctx.config["escena"]))   # (la historia guarda la lista de antes)
                partes = ctx.config["parte"]
                if desde < 0:
                    origen = None   # «lo que suena ahora»: lo que está tocando, sin parte
                    fuente = forma.foto(ctx.config)
                else:
                    origen = partes[desde]["escena"]
                    if origen < 0:
                        raise ValueError(f"{partes[desde]['nombre']} todavía no tiene escena: edítala primero")
                    fuente = json.loads(ctx.config["escena"][origen]["datos"])
                cambiadas, compartidas = set(), set()
                for j in hacia:
                    if j == desde:
                        continue
                    idx = self._escena_de_parte(j)
                    if idx == origen:
                        continue   # la misma escena: ya tiene lo mismo
                    destino = json.loads(ctx.config["escena"][idx]["datos"])
                    mantener = bool(datos.get("mantener_activo"))   # Ideas: quién suena en cada parte lo decides tú
                    for motor in motores:
                        for sec, n in self._seccion(fuente, motor):
                            if n is None:
                                if sec in fuente:
                                    antes = destino.get(sec)
                                    destino[sec] = copy.deepcopy(fuente[sec])
                                    if mantener and isinstance(antes, dict) and isinstance(destino[sec], dict) and "activo" in antes:
                                        destino[sec]["activo"] = antes["activo"]
                            else:
                                lista = destino.setdefault("secuencia", [])
                                if n < len(fuente.get("secuencia", [])):
                                    while len(lista) <= n:
                                        lista.append(dict(fuente["secuencia"][len(lista)], activa=False))
                                    antes = lista[n]
                                    lista[n] = copy.deepcopy(fuente["secuencia"][n])
                                    if mantener and "activa" in antes:
                                        lista[n]["activa"] = antes["activa"]
                    ctx.config["escena"][idx] = dict(ctx.config["escena"][idx], datos=json.dumps(destino, ensure_ascii=False, separators=(",", ":")))
                    cambiadas.add(idx)
                    compartidas |= {p["nombre"] for k, p in enumerate(partes) if p["escena"] == idx and k not in hacia}
                relanzar = self._cambiar_escenas(cambiadas)
                if relanzar is None:
                    aviso = self._guardar_activa()
            if relanzar is not None:
                self._escena_lanzar({"indice": relanzar, "compases": 1})
                return
            self._responder(aviso, compartidas=sorted(compartidas))

        def _parte_apagar(self, datos):
            """«Que no suene aquí»: el motor queda apagado en la escena de esa parte."""
            j, motor = int(datos["parte"]), str(datos["motor"])
            with ctx.candado:
                ctx.config = dict(ctx.config, escena=list(ctx.config["escena"]))
                idx = ctx.config["parte"][j]["escena"]
                if idx < 0:
                    raise ValueError("Esa parte todavía no tiene escena")
                d = json.loads(ctx.config["escena"][idx]["datos"])
                for sec, n in self._seccion(d, motor):
                    if n is None and sec in d and sec in ("pads", "bajo", "dialogo", "fx", "texturas", "looper", "tocado", "obertura", "circuit", "stomp"):
                        d[sec]["activo"] = False
                    elif n is not None and n < len(d.get("secuencia", [])):
                        d["secuencia"][n]["activa"] = False
                ctx.config["escena"][idx] = dict(ctx.config["escena"][idx], datos=json.dumps(d, ensure_ascii=False, separators=(",", ":")))
                relanzar = self._cambiar_escenas({idx})
                if relanzar is None:
                    aviso = self._guardar_activa()
            if relanzar is not None:
                self._escena_lanzar({"indice": relanzar, "compases": 1})
                return
            self._responder(aviso)

        def _parte_escuchar(self, datos):
            """Modo libre: suena la escena de la parte (para armarla). Modo canción: salta a ella."""
            indice = int(datos["indice"])
            with ctx.candado:
                p = ctx.config["parte"][indice]
                if ctx.config["cancion"]["activa"]:
                    ctx.motor.saltar_parte(indice)
                    self._responder()
                    return
                if p["escena"] < 0:
                    raise ValueError("Esta parte no tiene escena todavía")
            self._escena_lanzar({"indice": p["escena"], "compases": 1})

        def _subida(self, datos):
            """Subida de FX: riser, filtros y stutter durante `compases`, desde el próximo compás (0 = cancelar)."""
            with ctx.candado:
                if datos.get("final"):
                    ctx.motor.pedir_subida_final(int(datos.get("compases", 0)))
                else:
                    ctx.motor.pedir_subida(int(datos.get("compases", 0)))
            self._responder()

        def _probar_bateria(self, datos):
            """«Probar» un rise o fill: su batería suena desde el próximo compás (con la
            transición que manda la app, aunque no esté guardada todavía)."""
            from .config import TRANSICIONES, ConfigError, _valor
            clase = datos.get("clase")
            if clase not in ("rise", "fill") or not isinstance(datos.get("t"), dict):
                raise ValueError("Falta el rise o fill a probar")
            esquema = TRANSICIONES[clase]
            try:
                t = {k: _valor(k, datos["t"].get(k), e) for k, e in esquema.items()}
            except ConfigError as e:
                raise ValueError(str(e))
            with ctx.candado:
                ctx.motor.probar_bateria(clase, t)
            self._responder()

        def _piloto(self, datos):
            """Prende o apaga el piloto, cambia su duración o salta a una sección (en el próximo compás)."""
            with ctx.candado:
                f = ctx.config["forma"]
                if "activo" in datos:
                    f["piloto"] = bool(datos["activo"])
                if "duracion" in datos:
                    if datos["duracion"] not in forma.DURACIONES:
                        raise ValueError("Duración desconocida")
                    f["duracion"] = datos["duracion"]
                if datos.get("seccion"):
                    f["piloto"] = True
                    ctx.motor.saltar_seccion(str(datos["seccion"]))
                ctx.motor.aplicar_config(ctx.config)
                aviso = self._guardar_activa()
            self._responder(aviso)

        def _proyecto_guardar(self, datos):
            nombre = str(datos.get("nombre", "")).strip()[:40]
            ruta = ruta_proyecto(ctx, nombre)   # valida el nombre antes de tocar nada
            if datos.get("nuevo") and ruta.exists() and not datos.get("sobrescribir"):
                self._json({"error": "Ya hay un proyecto con ese nombre", "existe": True}, 409)
                return
            if nombre != ctx.config["app"].get("proyecto"):
                ctx.guardar_ya()   # «Guardar como»: el proyecto de antes se queda con su último cambio
            with ctx.candado:
                ctx.sincronizar_tocado()   # lo último grabado en el Tocado también
                ctx.config = dict(ctx.config, app=dict(ctx.config["app"], proyecto=nombre))
                activa = ctx.config
                aviso = self._guardar_activa()
            guardar(ruta, activa)   # escribir el archivo, sin el candado
            with ctx.candado:
                if ctx.config is activa:
                    ctx.proyecto_al_dia = True
            # Comprobar que quedó bien: si no se puede leer, que la app lo diga.
            if cargar(ruta)["app"]["proyecto"] != nombre:
                raise OSError("El proyecto no quedó bien guardado, prueba otra vez")
            self._responder(aviso, proyecto=nombre)

        def _proyecto_abrir(self, datos):
            nombre = str(datos.get("nombre", "")).strip()
            nueva = cargar(ruta_proyecto(ctx, nombre))
            with ctx.candado:
                ctx.sincronizar_tocado()
            ctx.guardar_ya()   # el último cambio (y lo grabado) queda en el proyecto que cierras
            nueva["app"]["puerto"] = ctx.config["app"]["puerto"]  # el puerto de la app no cambia
            Motor(nueva, lambda *a: None)
            with ctx.candado:
                aviso = self._aplicar(nueva)
                ctx.historia.clear()  # otro proyecto: lo de antes no se deshace sobre este
                ctx.proyecto_al_dia = True
            self._responder(aviso, proyecto=nueva["app"]["proyecto"])

        def _proyecto_borrar(self, datos):
            ruta = ruta_proyecto(ctx, str(datos.get("nombre", "")))
            ruta.unlink()
            self._responder()

    fuentes.asegurar_en_segundo_plano()
    servidor = ThreadingHTTPServer(("0.0.0.0", puerto), Manejador)
    servidor.daemon_threads = True
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    log.info("App disponible en http://goa.local:%d", puerto)
    return servidor
