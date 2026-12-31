"""Qué tan parejo sale el MIDI: el programa entero (mensajero, motor y web) con una Circuit simulada, mientras la web
guarda y genera sin parar. Mide cuándo sale cada nota respecto del pulso ideal.

  python3 -m pruebas.tiempos
"""

import json
import os
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
fallas = []


def revisa(nombre, ok, detalle=""):
    print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:400]}"))
    if not ok:
        fallas.append(nombre)


def correr(carga, temblor=1.0, pulsos=960, ajuste=None, bpm=142, botar=False, cambia=None):
    """Una corrida completa; devuelve lo que anotaron los puertos."""
    d = Path(tempfile.mkdtemp())
    (d / "beta").mkdir()
    ruta = d / "beta" / "config.toml"
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    import re
    texto = (RAIZ / "config.ejemplo.toml").read_text(encoding="utf-8")
    texto = re.sub(r"(\[app\][^\[]*?puerto\s*=\s*)\d+", lambda m: m[1] + str(puerto), texto, count=1, flags=re.S)
    texto = texto.replace('activo = false\nsalida = "USB MIDI"', 'activo = true\nsalida = "CH345"')
    ruta.write_text(texto, encoding="utf-8")
    if ajuste:
        (d / "beta" / "tiempos.json").write_text(json.dumps(ajuste))
    salida = d / "log.json"
    env = dict(os.environ, GOA_MENSAJERO_FALSO=f"pruebas.mensajero_falso|{salida}|{bpm}|{temblor}|{pulsos}|7")
    p = subprocess.Popen([sys.executable, "-m", "goa.main", "--config", str(ruta)], cwd=RAIZ, env=env, stdout=subprocess.DEVNULL, stderr=open(d / "err.txt", "w"))

    def pide(r, datos=None):
        q = urllib.request.Request(f"http://127.0.0.1:{puerto}{r}", data=None if datos is None else json.dumps(datos).encode(), headers={"Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(q, timeout=30))
    try:
        for _ in range(100):
            try:
                pide("/api/obra")
                break
            except OSError:
                time.sleep(0.1)
        from goa import obra
        pide("/api/obra/crear", {"de": "nuevo", "tema": {"nombre": "T", "bpm": bpm, "tonica": "F", "escala": "frigio"}, "forma": [{"nombre": f"E{i}", "compases": 32, "tipo": "", "energia": 0.5} for i in range(8)]})
        o = pide("/api/obra")
        R = obra.receta_nueva
        bat = {"r": {**R("bat"), "golpes": {"c": [[t, 60, 110, 3] for t in range(0, 768, 24)], "m": [[t, 42, 80, 3] for t in range(0, 768, 12)]}}}
        cu = {"74": [[t, (t // 3) % 128] for t in range(0, 3072, 3)]}
        secs = {"sec0": {"r": R("sec", "rolling", seed="1"), "cu": cu}, "sec1": {"r": R("sec", "acido", seed="2")}, "bajo": {"r": R("bajo", "rolling", seed="3"), "cu": cu}, "pads": {"r": R("pads", seed="4")}, "bat": bat}
        for e in o["obra"]["escenas"]:
            e["q"] = {k: k for k in secs}
        o["obra"]["secs"] = secs
        if cambia:
            cambia(o["obra"])
        rev = pide("/api/obra", {"obra": o["obra"], "rev": o["rev"]})["rev"]
        pide("/api/obra/ir", {"loop": [0, 4], "sonar": True})
        sigue, n, bpms = [True], [0], []

        def mira():                        # el BPM que muestran la app y el Estudio
            while sigue[0]:
                try:
                    bpms.extend(x for x in (pide("/api/estado").get("bpm"), pide("/api/estudio/estado").get("bpm")) if x)
                except (OSError, ValueError):
                    pass
                time.sleep(0.2)
        threading.Thread(target=mira, daemon=True).start()

        def web():
            r = rev
            while sigue[0]:
                n[0] += 1
                secs["sec1"]["r"]["seed"] = f"S{n[0]}"
                try:
                    r = pide("/api/obra", {"obra": o["obra"], "rev": r, "vistos": {}})["rev"]
                    pide("/api/estudio")
                except (OSError, KeyError):
                    time.sleep(0.05)
        if carga:
            threading.Thread(target=web, daemon=True).start()
        if botar:                          # se cae el mensajero con el tema andando
            while not pide("/api/estudio/estado")["corriendo"]:
                time.sleep(0.1)
            time.sleep(1)
            subprocess.run(["pkill", "-9", "-P", str(p.pid), "-f", "goa.mensajero"])
        for _ in range(600):
            if salida.exists() and salida.stat().st_size:
                time.sleep(0.2)
                break
            time.sleep(0.1)
        sigue[0] = False
        est = pide("/api/tiempos")
    finally:
        p.send_signal(signal.SIGTERM)
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()
    r = json.loads(salida.read_text())
    r.update(guardados=n[0], bpms=bpms, estado=est, errores=[x for x in (d / "err.txt").read_text().splitlines() if "ERROR" in x or "Traceback" in x or "tarde" in x])
    shutil.rmtree(d, ignore_errors=True)
    return r


def desfases(r, cual, puerto=None):
    """ms de cada mensaje respecto del pulso ideal más cercano."""
    t0, T = r["ideal"]["0"], r["T"]
    res = []
    for t, nombre, b in r["log"]:
        if not cual(b) or (puerto and puerto != nombre) or not r["inicio"] <= t <= r["fin"] + 0.001:
            continue
        k = (t - t0) / T
        res.append((k - round(k)) * T * 1000)
    return res


def resumen(xs):
    m = statistics.median(xs)
    y = sorted(abs(x - m) for x in xs)
    return m, y[int(len(y) * 0.99)], y[-1]


def fase():
    """El filtro del reloj solo: temblor, un cambio de tempo de golpe y uno paulatino."""
    import random
    from goa.mensajero import Fase
    az, f, t, peor = random.Random(3), Fase(), 0.0, {}
    for k in range(2400):
        bpm = 140 if k < 600 else 150 if k < 1200 else 150 - (k - 1200) / 40 if k < 1800 else 135
        t += 60 / bpm / 24
        pred = f.t + f.T if f.lista else None
        f.llega(t + az.random() * 0.001)
        if pred is not None:
            tramo = "firme" if k < 600 and k > 60 else "salto" if 600 <= k < 700 else "paulatino" if 1200 <= k < 1800 else ""
            peor[tramo] = max(peor.get(tramo, 0), abs(pred - t - 0.0005) * 1000)
    print("      filtro del reloj, error al predecir:", {k: round(v, 2) for k, v in peor.items() if k})
    f, t, sale = Fase(), 0.0, []
    for k in range(3000):
        t += 60 / 142 / 24
        if f.lista:
            sale.append(f.t + f.T)
        f.llega(t + az.random() * 0.001)
    sd = statistics.pstdev([60 / (y - x) for x, y in zip(sale[600:], sale[624:])])
    print(f"      con el tempo quieto, el BPM calculado se mueve ±{sd:.3f}")
    revisa("con el tempo quieto el filtro casi no se mueve", sd < 0.03, sd)
    revisa("el filtro sigue el tempo", peor["firme"] < 0.5 and peor["salto"] < 6 and peor["paulatino"] < 1.5, peor)


def reenvio():
    """Lo de la Circuit que sigue a la cadena, y lo que sale sin número de pulso."""
    from goa.mensajero import Mensajero
    sale = []

    class P:
        name = "x"

        def __init__(self, n):
            self.n = n

        def send(self, b):
            sale.append((self.n, tuple(b)))

    class C:
        def send_bytes(self, _):
            pass

    class M:
        def __init__(self, *b):
            self.b = b

        def bytes(self):
            return self.b
    m = Mensajero(C(), None)
    m.salidas = {"A": P("A"), "B": P("B")}
    m.thru = {"activo": True, "reloj": True, "sin_canal": "A", "canales": ["A"] * 8 + ["B"] * 8, "disparo": [1]}
    for b in ((0xFA,), (0xF8,), (0x90, 60, 100), (0x91, 41, 100), (0x99, 36, 90), (0xB0, 7, 5)):
        m.recibe(M(*b))
    revisa("reenvío: cada canal a su salida, sin las notas largas", sale == [("A", (0xFA,)), ("A", (0xF8,)), ("A", (0x90, 60, 100)), ("B", (0x99, 36, 90)), ("A", (0xB0, 7, 5))], sale)
    m.cola = {5: {"A": [(0x90, 64, 100), (0x90, 65, 100), (0xB0, 74, 9)]}}
    m.al_tiro("A", (0x80, 64, 0))
    revisa("apagar una nota borra la que estaba por salir, y solo esa", m.cola[5]["A"] == [(0x90, 65, 100), (0xB0, 74, 9)], m.cola)
    m.al_tiro("A", (0xB0, 123, 0))
    revisa("pánico: no queda nada por sonar", m.cola[5]["A"] == [(0xB0, 74, 9)], m.cola)
    m.recibe(M(0xFC))
    revisa("Stop: vacía lo pendiente y apaga lo que suena", not m.cola and ("A", (0x80, 60, 0)) in sale and ("B", (0x89, 36, 0)) in sale, sale[-4:])


def main():
    reenvio()
    nota = lambda b: b[0] >> 4 == 9 and b[2]   # noqa: E731
    a = correr(False)
    m, p99, peor = resumen(desfases(a, nota))
    print(f"      tranquilo: mediana {m:+.2f} ms · p99 ±{p99:.2f} · peor ±{peor:.2f} · {len(desfases(a, nota))} notas")
    revisa("tranquilo: las notas salen parejas", p99 < 1.0 and peor < 3, (p99, peor))
    revisa("sin errores en el registro", not a["errores"], a["errores"][:3])
    b = correr(True)
    m2, p99b, peorb = resumen(desfases(b, nota))
    print(f"      con la web guardando ({b['guardados']} veces): mediana {m2:+.2f} ms · p99 ±{p99b:.2f} · peor ±{peorb:.2f}")
    revisa("guardando sin parar: igual de parejas", p99b < 1.5 and peorb < 5, (p99b, peorb))
    r = resumen(desfases(b, lambda x: x == [0xF8]))
    crudo = 1.0
    print(f"      el reloj reenviado a la cadena: p99 ±{r[1]:.2f} ms (llega con {crudo:.0f} ms de temblor)")
    revisa("el reloj de la cadena sale más parejo de lo que llega", r[1] < 0.6, r)
    # El BPM que ve la máquina que sigue el reloj (medido en cada negra) no baila
    ts = [t for t, _, x in a["log"] if x == [0xF8] and a["inicio"] + 2 <= t <= a["fin"]]
    bpms = [60 / (y - x) for x, y in zip(ts, ts[24:])]
    print(f"      BPM que ve la cadena, por negra: ±{statistics.pstdev(bpms):.3f}")
    revisa("el BPM de la cadena se queda quieto", statistics.pstdev(bpms) < 0.09, statistics.pstdev(bpms))
    n = len([1 for t, _, x in b["log"] if x == [0xF8] and b["inicio"] <= t <= b["fin"]])
    revisa("no se pierde ni sobra un pulso del reloj", abs(n - 960) <= 1, n)
    # En un mismo pulso y puerto: el reloj y las notas antes que los CC
    por = {}
    for t, puerto, x in b["log"]:
        if b["inicio"] <= t <= b["fin"]:
            por.setdefault((round((t - b["ideal"]["0"]) / b["T"]), puerto), []).append(x[0] >> 4)
    mal = [v for v in por.values() if 9 in v and 11 in v and v.index(11) < len(v) - 1 - v[::-1].index(9)]
    revisa("los CC nunca van delante de una nota", len(mal) <= 2, mal[:3])
    primera = min(t for t, _, x in a["log"] if nota(x) and t >= a["inicio"])
    revisa("la primera nota cae en el uno", abs(primera - a["ideal"]["0"]) * 1000 < 4, (primera - a["ideal"]["0"]) * 1000)
    # Al parar: nada queda sonando ni sale después
    viva, tarde = set(), [x for t, _, x in b["log"] if t > b["fin"] + 0.02 and nota(x)]
    for _, puerto, x in b["log"]:
        if x[0] >> 4 in (8, 9):
            (viva.add if nota(x) else viva.discard)((puerto, x[0] & 15, x[1]))
    revisa("al parar no queda ninguna nota pegada", not viva and not tarde, (list(viva)[:4], tarde[:3]))
    revisa("guardando sin parar, el BPM que se muestra no se mueve", len(b["bpms"]) > 20 and set(b["bpms"]) == {142}, {x: b["bpms"].count(x) for x in set(b["bpms"])})
    x = correr(True, pulsos=480, bpm=142.5)["bpms"]
    revisa("con la maestra en 142,5 tampoco va y viene", len(x) > 10 and len(set(x)) == 1, {y: x.count(y) for y in set(x)})
    c = correr(False, ajuste={"FM-1": 12, "CH345": -8}, pulsos=480)
    fm, ch, ci = (resumen(desfases(c, nota, x))[0] for x in ("FM-1", "CH345", "Circuit"))
    print(f"      ajuste por máquina: FM-1 {(fm - ci) % (c['T'] * 1000):+.1f} ms (pedí +12) · CH345 {(ch - ci):+.1f} ms (pedí −8)")
    dif = (ch - ci + c["T"] * 500) % (c["T"] * 1000) - c["T"] * 500
    revisa("el ajuste por máquina se cumple", abs((fm - ci) % (c["T"] * 1000) - 12) < 1 and abs(dif + 8) < 1, (fm, ch, ci))
    d = correr(False, pulsos=480, botar=True)
    vuelve = [t for t, _, x in d["log"] if nota(x)]
    revisa("si el proceso del MIDI se cae, vuelve solo y sigue tocando", len(vuelve) > 40, len(vuelve))
    bombos = {round((t - d["inicio"]) / d["T"]) % 24 for t, q, x in d["log"] if nota(x) and q == "Circuit" and x[1] == 60}
    revisa("y retoma a tiempo con la Circuit, sin otro Start", bombos == {0}, bombos)
    fase()
    print(f"\n{len(fallas)} fallas" if fallas else "\nTodo bien")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
