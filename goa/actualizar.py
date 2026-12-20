"""Actualizar el motor desde la app: lo mismo que goa-update, con red de seguridad.

- `estado()` busca en GitHub si hay una versión nueva y qué trae (sin cambiar nada).
- `actualizar()` baja la última versión del canal activo y prueba el candidato en un
  worktree temporal antes de activar el nuevo código.
- `anterior()` vuelve a la versión previa (como goa-update --anterior).
- `reiniciar()` termina el proceso con calma (apaga las notas y guarda); el servicio
  (Restart=always) lo vuelve a levantar con la versión nueva.

Git corre con prioridad baja: el servicio del motor tiene prioridad de tiempo real y los
procesos hijos la heredarían; así una descarga lenta no le quita tiempo al reloj MIDI.
"""

import argparse
import contextlib
import fcntl
import json
import logging
import os
import re
import signal
import subprocess
import sys
import threading
import tempfile
import time
from pathlib import Path

log = logging.getLogger("goa")
CARPETA = Path(__file__).resolve().parent.parent
RAMA = "main"
BETA = "develop/yantra-2"
RESPALDO = "backup/pre-yantra-2"
COMMIT_RESPALDO = "3f3739781bc12b65873675e8ace9f9683f0ec1e6"
PREVIO = "refs/goa/previous"
CANALES = {"estable": RAMA, "beta": BETA, "respaldo": RESPALDO}


class ErrorActualizacion(Exception):
    pass


def _baja_prioridad():
    try:
        os.sched_setscheduler(0, os.SCHED_OTHER, os.sched_param(0))
    except (AttributeError, OSError):
        pass
    try:
        os.nice(10)
    except OSError:
        pass


def _git(carpeta, *args, timeout=30):
    carpeta = carpeta or CARPETA
    try:
        r = subprocess.run(["git", *args], cwd=carpeta, capture_output=True, text=True, timeout=timeout,
                           preexec_fn=_baja_prioridad, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    except FileNotFoundError:
        raise ErrorActualizacion("Git no está instalado en la Pi") from None
    except subprocess.TimeoutExpired:
        raise ErrorActualizacion("GitHub no respondió: revisa que la Pi tenga internet") from None
    if r.returncode != 0:
        raise ErrorActualizacion(_explicar(r.stderr or r.stdout))
    return r.stdout.strip()


def _explicar(salida):
    texto = salida.strip()
    if re.search(r"could not resolve|unable to access|network|timed out|connection", texto, re.I):
        return "No hay conexión con GitHub: revisa que la Pi tenga internet"
    if re.search(r"local changes|would be overwritten|not possible to fast-forward|diverg", texto, re.I):
        return "Hay archivos del motor cambiados a mano en la Pi: no actualizo para no pisarlos"
    return texto.splitlines()[-1] if texto else "Git falló"


def _existe(carpeta, ref):
    try:
        return bool(_git(carpeta, "rev-parse", "-q", "--verify", ref))
    except ErrorActualizacion:
        return False


def _version_en(carpeta, commit):
    texto = _git(carpeta, "show", f"{commit}:goa/__init__.py")
    m = re.search(r'__version__\s*=\s*"([^"]+)"', texto)
    return m.group(1) if m else "?"


def es_git(carpeta=None):
    return (Path(carpeta or CARPETA) / ".git").exists()


def _rama(carpeta):
    return _git(carpeta, "rev-parse", "--abbrev-ref", "HEAD")


def _canal(carpeta):
    return BETA if _rama(carpeta) == BETA else RAMA


def _remoto(carpeta, rama):
    # Ref explícita: también funciona en clones de una sola rama.
    _git(carpeta, "fetch", "-q", "origin",
         f"refs/heads/{rama}:refs/remotes/origin/{rama}", timeout=90)
    return _git(carpeta, "rev-parse", f"refs/remotes/origin/{rama}")


def _previo(carpeta):
    if _existe(carpeta, PREVIO):
        return PREVIO
    return "HEAD^" if _existe(carpeta, "HEAD^") else None


def rama_canal(canal):
    """Solo acepta los tres nombres públicos, nunca una ref Git arbitraria."""
    if not isinstance(canal, str) or canal not in CANALES:
        raise ErrorActualizacion("Canal de actualización desconocido")
    return CANALES[canal]


def estado(carpeta=None, buscar=True, canal=None):
    """Versión instalada y, con `buscar`, si en GitHub hay una más nueva y qué cambios trae."""
    if not es_git(carpeta):
        return {"git": False}
    actual = _git(carpeta, "rev-parse", "HEAD")
    rama = _rama(carpeta)
    rama_destino = rama_canal(canal) if canal is not None else _canal(carpeta)
    canal_destino = next(k for k, v in CANALES.items() if v == rama_destino)
    instalado = ("beta" if rama == BETA else "estable" if rama == RAMA
                 else "respaldo" if actual == COMMIT_RESPALDO else "historica")
    res = {"git": True, "version": _version_en(carpeta, actual), "commit": actual[:7],
           "en_anterior": rama not in (RAMA, BETA),
           "rama": rama, "canal": "beta" if rama == BETA else "estable",
           "canal_instalado": instalado, "canal_destino": canal_destino,
           "hay_anterior": bool(_previo(carpeta))}
    if buscar:
        remoto = _remoto(carpeta, rama_destino)
        if rama_destino == RESPALDO and remoto != COMMIT_RESPALDO:
            raise ErrorActualizacion("El respaldo remoto no corresponde al commit original")
        cambio_canal = instalado != canal_destino
        cambios = _git(carpeta, "log", "--format=%s", f"{actual}..{remoto}") if remoto != actual else ""
        res.update(hay_nueva=remoto != actual or cambio_canal, cambio_canal=cambio_canal,
                   reinstala=remoto != actual,
                   version_nueva=_version_en(carpeta, remoto),
                   cambios=[c for c in cambios.splitlines() if c][:10])
    return res


def _probar(carpeta, ruta_config):
    """El código que quedó en la carpeta arranca y entiende la configuración: lo comprueba
    un proceso aparte, con el Python de siempre (el motor que corre tiene el código viejo)."""
    codigo = ("import pathlib, py_compile\n"
              "for f in pathlib.Path('goa').glob('*.py'): py_compile.compile(str(f), doraise=True)\n"
              "import goa.web, goa.motor\n"
              "from goa.config import cargar, normalizar\n"
              "from goa.motor import Motor\n"
              "c = normalizar(cargar(%r))\n"
              "m = Motor(c, lambda *a: None); m.start(); m.nota_on(1, 45)\n"
              "for _ in range(4 * 96): m.reloj()\n") % str(ruta_config)
    try:
        r = subprocess.run([sys.executable, "-c", codigo], cwd=carpeta or CARPETA, capture_output=True, text=True,
                           timeout=120, preexec_fn=_baja_prioridad)
    except subprocess.TimeoutExpired:
        return "la versión nueva no terminó de arrancar"
    if r.returncode != 0:
        return (r.stderr.strip().splitlines() or ["error desconocido"])[-1][:200]
    return None


def _cambia_instalacion(carpeta, antes, despues):
    return "install.sh" in _git(carpeta, "diff", "--name-only", antes, despues).split()


@contextlib.contextmanager
def _bloqueo(carpeta):
    if not es_git(carpeta):
        raise ErrorActualizacion("Esta instalación no viene de GitHub")
    ruta = Path(_git(carpeta, "rev-parse", "--absolute-git-dir")) / "goa-update.lock"
    with ruta.open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ErrorActualizacion("Ya hay una actualización en curso") from None
        yield


def _limpio(carpeta):
    if _git(carpeta, "status", "--porcelain", "--untracked-files=no"):
        raise ErrorActualizacion("Hay cambios locales en el motor; no se sobrescribirán")


def _probar_commit(carpeta, commit, ruta_config):
    # Probar el candidato en otra carpeta sin cambiar el motor instalado.
    with tempfile.TemporaryDirectory(prefix="goa-update-") as tmp:
        destino = Path(tmp) / "candidato"
        _git(carpeta, "worktree", "add", "--detach", "--quiet", str(destino), commit, timeout=90)
        try:
            return _probar(destino, Path(ruta_config).resolve())
        finally:
            # Solo se elimina el worktree temporal creado arriba (puede contener __pycache__).
            _git(carpeta, "worktree", "remove", "--force", str(destino), timeout=90)


def _pasar(carpeta, ruta_config, destino, rama=None):
    _limpio(carpeta)
    antes = _git(carpeta, "rev-parse", "HEAD")
    version_antes = _version_en(carpeta, antes)
    version = _version_en(carpeta, destino)
    if rama and _existe(carpeta, f"refs/heads/{rama}"):
        # No mover una rama local con commits propios ni aceptar un retroceso remoto.
        local = _git(carpeta, "rev-parse", f"refs/heads/{rama}")
        try:
            _git(carpeta, "merge-base", "--is-ancestor", local, destino)
        except ErrorActualizacion:
            raise ErrorActualizacion(f"La rama local {rama} diverge: no se modificará") from None
    cambio = destino != antes
    instalar = cambio and _cambia_instalacion(carpeta, antes, destino)
    previo_guardado = None
    if cambio:
        error = _probar_commit(carpeta, destino, ruta_config)
        if error:
            raise ErrorActualizacion(f"La versión candidata no arrancó ({error}). Sigues en la {version_antes}.")
        _limpio(carpeta)
        if _git(carpeta, "rev-parse", "HEAD") != antes:
            raise ErrorActualizacion("La versión instalada cambió durante la prueba")
        # Guardar de dónde venimos antes del checkout; no depende de HEAD^.
        if _existe(carpeta, PREVIO):
            previo_guardado = _git(carpeta, "rev-parse", PREVIO)
        _git(carpeta, "update-ref", PREVIO, antes)
    try:
        if cambio or (rama and _rama(carpeta) != rama):
            if rama:
                # -B es transaccional si checkout falla; la ascendencia ya fue comprobada.
                _git(carpeta, "checkout", "-q", "-B", rama, destino)
            else:
                _git(carpeta, "checkout", "-q", "--detach", destino)
    except ErrorActualizacion:
        if cambio:
            if previo_guardado:
                _git(carpeta, "update-ref", PREVIO, previo_guardado, antes)
            else:
                _git(carpeta, "update-ref", "-d", PREVIO, antes)
        raise
    return {"antes": version_antes, "commit_antes": antes, "version": version,
            "cambio": cambio, "instalar": instalar}


def actualizar(ruta_config, carpeta=None, rama=None):
    """Actualiza el canal actual desde la app; por defecto main (beta solo opt-in)."""
    with _bloqueo(carpeta):
        rama = rama or _canal(carpeta)
        if rama not in (RAMA, BETA):
            raise ErrorActualizacion("Canal de actualización desconocido")
        _limpio(carpeta)
        return _pasar(carpeta, ruta_config, _remoto(carpeta, rama), rama)


def restaurar_respaldo(ruta_config, carpeta=None):
    """Restaura exclusivamente el commit guardado antes de Yantra 2."""
    with _bloqueo(carpeta):
        _limpio(carpeta)
        destino = _remoto(carpeta, RESPALDO)
        if destino != COMMIT_RESPALDO:
            raise ErrorActualizacion("El respaldo remoto no corresponde al commit original")
        return _pasar(carpeta, ruta_config, destino)


def anterior(ruta_config, carpeta=None):
    """Vuelve al despliegue anterior; en instalaciones antiguas usa HEAD^."""
    with _bloqueo(carpeta):
        previo = _previo(carpeta)
        if not previo:
            raise ErrorActualizacion("No hay una versión anterior")
        destino = _git(carpeta, "rev-parse", previo)
        if destino == _git(carpeta, "rev-parse", "HEAD"):
            raise ErrorActualizacion("Ya estás en la versión anterior; usa el canal deseado")
        return _pasar(carpeta, ruta_config, destino)


def versiones(carpeta=None, cuantas=25):
    """Las últimas versiones del canal activo (las que tiene la Pi), de la más nueva a la más vieja:
    [{"commit", "version", "titulo", "fecha"}], para elegir a cuál volver."""
    if not es_git(carpeta):
        return []
    salida = _git(carpeta, "log", f"-{cuantas * 2}", "--format=%H\t%ad\t%s", "--date=format:%d-%m %H:%M", _canal(carpeta))
    vistas, lista = set(), []
    for linea in salida.splitlines():
        commit, fecha, titulo = (linea.split("\t") + ["", ""])[:3]
        m = re.match(r"(\d+\.\d+\.\d+)", titulo)
        version = m.group(1) if m else _version_en(carpeta, commit)
        if version in vistas:
            continue
        vistas.add(version)
        lista.append({"commit": commit, "version": version, "titulo": titulo, "fecha": fecha})
        if len(lista) >= cuantas:
            break
    return lista


def ir_a(ruta_config, commit, carpeta=None):
    """Pasa a una versión disponible localmente, probándola primero."""
    with _bloqueo(carpeta):
        if not re.fullmatch(r"[0-9a-f]{7,40}", commit or "") or not _existe(carpeta, commit + "^{commit}"):
            raise ErrorActualizacion("No encuentro esa versión en la Pi")
        destino = _git(carpeta, "rev-parse", commit + "^{commit}")
        canal = _canal(carpeta)
        punta = _git(carpeta, "rev-parse", canal)
        return _pasar(carpeta, ruta_config, destino, canal if destino == punta else None)


def con_servicio():
    """True si el motor corre como servicio de systemd (que lo vuelve a levantar solo)."""
    return bool(os.environ.get("INVOCATION_ID"))


def reiniciar(espera=1.5):
    """Termina el motor como con Ctrl+C (apaga las notas y cierra los puertos) tras
    `espera` segundos, para que la app alcance a recibir la respuesta."""
    threading.Timer(espera, lambda: os.kill(os.getpid(), signal.SIGTERM)).start()


def _marca_cli(carpeta, res):
    """Mismo formato que goa.arranque; no importa código del checkout."""
    ruta = Path(carpeta) / ".actualizacion.json"
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=ruta.parent,
                                     prefix=".actualizacion-", delete=False) as tmp:
        json.dump({"antes": res["commit_antes"], "version_antes": res["antes"],
                   "version_nueva": res["version"], "hora": time.time(), "intentos": 0}, tmp)
    os.replace(tmp.name, ruta)


def cli():
    parser = argparse.ArgumentParser(description="Actualizador Yantra (main estable por defecto)")
    parser.add_argument("--carpeta", required=True)
    parser.add_argument("--config", required=True)
    opciones = parser.add_mutually_exclusive_group()
    opciones.add_argument("--estable", action="store_true", help="Actualizar main")
    opciones.add_argument("--beta", action="store_true", help="Actualizar develop/yantra-2")
    opciones.add_argument("--anterior", action="store_true", help="Volver al despliegue anterior")
    opciones.add_argument("--respaldo", action="store_true", help="Volver al respaldo 0.207.0")
    opciones.add_argument("--estado", action="store_true", help="Mostrar versión instalada, sin cambios")
    args = parser.parse_args()
    carpeta, config = Path(args.carpeta).resolve(), Path(args.config).resolve()
    try:
        if args.estado:
            print(json.dumps(estado(carpeta, buscar=False), ensure_ascii=False, indent=2))
            return 0
        if args.anterior:
            res = anterior(config, carpeta)
        elif args.respaldo:
            res = restaurar_respaldo(config, carpeta)
        else:
            res = actualizar(config, carpeta, BETA if args.beta else RAMA)
        print(f"Versión instalada: {res['version']}")
        if res["cambio"]:
            _marca_cli(carpeta, res)
            subprocess.run(["sudo", "systemctl", "restart", "goa"], check=True)
            print("Motor reiniciado. Abre la app para confirmar el arranque.")
        if res.get("instalar"):
            print("Cambió install.sh: revisa las notas de instalación.")
        return 0
    except (ErrorActualizacion, OSError, subprocess.CalledProcessError) as e:
        print(f"Actualización: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(cli())
