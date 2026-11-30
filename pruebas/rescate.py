"""Pruebas del rescate de actualizaciones: la vuelta atrás automática (goa/arranque.py),
la lista de versiones y el salto a cualquiera (goa/actualizar.py) y la página /rescate.

  python3 -m pruebas.rescate
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from goa import actualizar as A
from goa import arranque

RAIZ = Path(__file__).resolve().parent.parent


def ok(cond, texto):
    print(("OK    " if cond else "FALLA ") + texto)
    return cond


def git(carpeta, *args):
    return subprocess.run(["git", "-c", "user.name=prueba", "-c", "user.email=p@p", *args], cwd=carpeta, check=True,
                          capture_output=True, text=True).stdout.strip()


def version(carpeta, v, roto=False):
    texto = f'__version__ = "{v}"\n'
    (carpeta / "goa" / "__init__.py").write_text(texto)
    if roto:
        (carpeta / "goa" / "motor.py").write_text("esto no es python (\n")


def probar_arranque(tmp):
    bien = True
    repo = tmp / "pi"
    shutil.copytree(RAIZ, repo, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.mp3", "*.wav", "fuentes"))
    git(repo, "init", "-q", "-b", "main")
    version(repo, "9.0.0")
    git(repo, "add", "-A"); git(repo, "commit", "-q", "-m", "9.0.0: buena")
    buena = git(repo, "rev-parse", "HEAD")
    version(repo, "9.1.0")
    git(repo, "add", "-A"); git(repo, "commit", "-q", "-m", "9.1.0: rota")
    nueva = git(repo, "rev-parse", "HEAD")

    viejo = (arranque.CARPETA, arranque.MARCA, arranque.AVISO)
    arranque.CARPETA, arranque.MARCA, arranque.AVISO = repo, repo / ".actualizacion.json", repo / ".rescate_aviso.json"
    try:
        bien &= ok(arranque.revisar(lambda t: None) is False, "sin marca: no hace nada")
        arranque.marcar(buena, "9.0.0", "9.1.0")
        res = [arranque.revisar(lambda t: None) for _ in range(arranque.INTENTOS_MAXIMOS)]
        bien &= ok(res == [False] * 3 and git(repo, "rev-parse", "HEAD") == nueva,
                   "los primeros 3 arranques sin confirmar siguen en la nueva")
        bien &= ok(arranque._leer(arranque.MARCA)["intentos"] == 3, "cuenta los intentos")
        textos = []
        bien &= ok(arranque.revisar(textos.append) is True, "al 4º arranque sin confirmar vuelve atrás")
        bien &= ok(git(repo, "rev-parse", "HEAD") == buena, "el código quedó en la versión de antes")
        bien &= ok(git(repo, "rev-parse", "main") == nueva, "main sigue en la nueva (se puede reintentar)")
        bien &= ok(not arranque.MARCA.exists() and bool(arranque.aviso()) and "9.0.0" in arranque.aviso()["texto"],
                   "borra la marca y deja el aviso para la app")
        arranque.olvidar_aviso()
        bien &= ok(arranque.aviso() is None, "el aviso se puede descartar")

        git(repo, "checkout", "-q", "main")
        arranque.marcar(buena, "9.0.0", "9.1.0")
        arranque.revisar(lambda t: None)
        arranque.confirmar()
        for _ in range(5):
            arranque.revisar(lambda t: None)
        bien &= ok(git(repo, "rev-parse", "HEAD") == nueva, "confirmada por la app: no vuelve atrás nunca")

        arranque.marcar(buena, "9.0.0", "9.1.0")
        m = arranque._leer(arranque.MARCA); m["hora"] -= arranque.VIGENCIA + 5; arranque._escribir(arranque.MARCA, m)
        for _ in range(5):
            arranque.revisar(lambda t: None)
        bien &= ok(git(repo, "rev-parse", "HEAD") == nueva and not arranque.MARCA.exists(),
                   "una marca vieja (olvidada) no hace volver atrás")
        bien &= ok(git(repo, "status", "--porcelain") == "", "las marcas no ensucian git (.gitignore)")
    finally:
        arranque.CARPETA, arranque.MARCA, arranque.AVISO = viejo

    # Lista de versiones y salto a cualquiera, probándola antes.
    version(repo, "9.2.0", roto=True)
    git(repo, "add", "-A"); git(repo, "commit", "-q", "-m", "9.2.0: no compila")
    rota = git(repo, "rev-parse", "HEAD")
    lista = A.versiones(repo)
    bien &= ok([v["version"] for v in lista] == ["9.2.0", "9.1.0", "9.0.0"], "lista las versiones, la más nueva primero")
    config = repo / "config.ejemplo.toml"
    r = A.ir_a(config, buena[:10], repo)
    bien &= ok(r["version"] == "9.0.0" and r["commit_antes"] == rota and r["cambio"], "salta a una versión vieja")
    try:
        A.ir_a(config, rota, repo)
        bien &= ok(False, "una versión que no compila se rechaza")
    except A.ErrorActualizacion as e:
        bien &= ok("no arrancó" in str(e) and git(repo, "rev-parse", "HEAD") == buena,
                   "una versión que no compila se rechaza y se queda donde estaba")
    for malo in ("main; rm -rf /", "zzzz", "0" * 40):
        try:
            A.ir_a(config, malo, repo)
            bien &= ok(False, f"rechaza {malo!r}")
        except A.ErrorActualizacion:
            pass
    bien &= ok(True, "rechaza commits inválidos o inexistentes")
    return bien


def probar_web(tmp):
    bien = True
    sys.path.insert(0, str(RAIZ))
    from pruebas.app import PuertosFalsos
    from goa.config import cargar, salidas
    from goa.motor import Motor
    from goa.web import Contexto, crear_servidor
    ruta = tmp / "config.toml"
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    config = cargar(str(ruta))
    config["app"]["puerto"] = 8391
    candado = threading.RLock()
    motor = Motor(config, lambda *a: None)
    ctx = Contexto(motor, PuertosFalsos(salidas(config)), candado, str(ruta), config)
    servidor = crear_servidor(ctx, 8391)
    base = "http://127.0.0.1:8391"

    def pedir(ruta_, cuerpo=None):
        datos = None if cuerpo is None else json.dumps(cuerpo).encode()
        req = urllib.request.Request(base + ruta_, data=datos, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    try:
        time.sleep(0.3)
        st, html = pedir("/rescate")
        bien &= ok(st == 200 and b"Yantra \xc2\xb7 rescate" in html and b"/app/" not in html,
                   "/rescate se sirve sola, sin los archivos de la app")
        st, html = pedir("/")
        bien &= ok(b"/api/app_error" in html and b"/api/app_ok" in html, "la app trae la red de seguridad antes que todo")
        # Con el motor trabado (candado tomado por otro hilo) el rescate igual responde.
        candado.acquire()
        listo = []
        t = threading.Thread(target=lambda: listo.append(pedir("/api/rescate")))
        t.start(); t.join(5)
        candado.release()
        bien &= ok(bool(listo) and listo[0][0] == 200, "/api/rescate responde aunque el motor esté trabado")
        j = json.loads(listo[0][1]) if listo else {}
        bien &= ok("versiones" in j and "errores_motor" in j and bool(j.get("version")), "trae versión, lista y errores")
        st, _ = pedir("/api/app_error", {"mensaje": "x is undefined", "fuente": "/app/js/5-app.js", "linea": 12})
        j = json.loads(pedir("/api/rescate")[1])
        bien &= ok(st == 200 and bool(j["errores_app"]) and j["errores_app"][-1]["texto"] == "x is undefined",
                   "guarda los errores de la app del teléfono")
        bien &= ok(any("x is undefined" in e["texto"] for e in j["errores_motor"]), "y quedan en el registro del motor")
        st, cuerpo = pedir("/api/rescate/version", {"commit": "nada"})
        bien &= ok(st == 400 and b"error" in cuerpo, "una versión inválida da error, no rompe")
        st, cuerpo = pedir("/api/rescate/reiniciar", {})
        bien &= ok(st == 400, "sin servicio no intenta reiniciarse")
        st, _ = pedir("/api/rescate/panico", {})
        bien &= ok(st == 200, "apagar notas desde el rescate")
        st, _ = pedir("/api/app_ok", {})
        bien &= ok(st == 200, "la app confirma que cargó")
    finally:
        servidor.shutdown()
    return bien


def main():
    tmp = Path(tempfile.mkdtemp())
    try:
        bien = probar_arranque(tmp)
        bien &= probar_web(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\nTodo bien" if bien else "\nHAY FALLAS")
    sys.exit(0 if bien else 1)


if __name__ == "__main__":
    main()
