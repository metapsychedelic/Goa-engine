"""El módulo de la MicroFreak y las transformaciones que cruzan el cambio de escena.

  python3 -m pruebas.microfreak
"""
import itertools
import os
import tempfile
import time

os.environ["GOA_ESTUDIO"] = os.path.join(tempfile.mkdtemp(), "estudio.json")

from goa import estudio, mezcla, microfreak as F  # noqa: E402
from goa.config import cargar  # noqa: E402
from goa.salida_freak import SalidaFreak  # noqa: E402

from .dialogo import ok  # noqa: E402

CFG = cargar(os.path.join(os.path.dirname(__file__), "..", "config.ejemplo.toml"))
C = 96


def tema(**mas):
    a = estudio.nuevo(CFG)
    a["partes"] = [{"nombre": "A", "compases": 8}, {"nombre": "B", "compases": 8}]
    a["clips"] = {"a": {"nombre": "a", "compases": 1, "notas": [[t, 50, 100, 6] for t in range(0, 96, 12)]},
                  "b": {"nombre": "b", "compases": 1, "notas": [[t, 80, 100, 6] for t in range(6, 96, 12)]}}
    a["regiones"] = [{"id": "ra", "pista": "sec0", "clip": "a", "desde": 0, "pasos": 128, "sigue": False},
                     {"id": "rb", "pista": "sec0", "clip": "b", "desde": 128, "pasos": 128, "sigue": False}]
    a.update(mas)
    return a


def compilar(a):
    e = estudio.Estudio(None)
    e.cfg = CFG
    e.poner(estudio.validar(a))
    return e


def notas(e, a=0, b=10 ** 9):
    return sorted((t, x[2]) for t, xs in e.eventos.items() if a <= t < b for x in xs)


class Puerto:
    name = "Arturia MicroFreak:MIDI 1 24:0"

    def __init__(self):
        self.salio = []

    def send(self, m):
        self.salio.append(bytes(m.data))

    def close(self):
        pass


class Puertos:
    class ruteo:
        microfreak = "MicroFreak"

    def __init__(self, puerto):
        import threading
        self.abiertos, self.disponibles, self.cc, self._c = {"MicroFreak": puerto} if puerto else {}, [], [], threading.Lock()

    def envio(self, _clave):
        return self._c

    def enviar(self, *x):
        self.cc.append(x)


def esperar(s, tope=3.0):
    fin = time.time() + tope
    while time.time() < fin and (s.cola or not s.puesto and not s.error):
        time.sleep(0.01)
    time.sleep(0.03)


if __name__ == "__main__":
    todo = True
    print("Parches")
    todo &= ok(all(F.generar(t, "X1", av) == F.generar(t, "X1", av) for t in F.TIPOS for av in (10, 50, 100)), "la misma seed da siempre el mismo parche")
    for t in F.TIPOS:
        ps = [F.generar(t, f"S{i}", 50) for i in range(40)]
        d = [F.distancia(a, b) for a, b in itertools.combinations(ps, 2)]
        cerca = [F.distancia(F.DE_FABRICA[t], F.generar(t, f"S{i}", 10)) for i in range(20)]
        minimo = 0.2 if t == "perc" else 0.4
        todo &= ok(sum(d) / len(d) > minimo and max(cerca) < sum(d) / len(d), f"{F.NOMBRES[t]}: seeds distintas ({sum(d) / len(d):.2f}, {len({p['osc'] for p in ps})} osciladores); con poca aventura, cerca del de partida ({sum(cerca) / 20:.2f})")
    malos = [p for t in F.TIPOS for i in range(150) for p in [F.generar(t, f"L{i}", 100)]
             if t in ("lead", "psico", "morph", "acido") and abs(p["m"].get("lfo>pitch", 0)) > 1.5 or p["v"]["reso"] > 82 or p["v"]["filtro"] == 0 and max([p["v"]["cut"]] + [z for x in p["mueve"] if x["p"] == "cut" for z in (x["de"], x["a"])]) + max(0, p["m"].get("env>cut", 0)) * 0.6 < 47]
    todo &= ok(not malos, f"locura total: siempre abre el filtro y los leads no se desafinan ({len(malos)} malos de {150 * len(F.TIPOS)})")
    base = F.generar("lead", "BASE", 60)
    q = F.generar("lead", "OTRA", 100, base, ["filtro", "osc", "matriz"])
    todo &= ok(q["osc"] == base["osc"] and q["m"] == base["m"] and all(q["v"][c] == base["v"][c] for c in ("cut", "reso", "filtro")) and q["v"]["dec"] != base["v"]["dec"], "los candados se respetan y lo demás cambia")
    m = F.mutar(base, "M1", 20)
    todo &= ok(0 < F.distancia(base, m) < 0.25 and m["osc"] == base["osc"], f"mutar se queda cerca ({F.distancia(base, m):.2f})")
    raros = [{}, {"v": 3, "m": [], "mueve": "x"}, {"tipo": "nada", "osc": 4, "v": {"cut": "a", "reso": float("nan"), "dec": 1e400}, "mueve": [{"p": "x"}, 3]}, {"tipo": "perc", "golpes": 3, "ritmo": []}, {"tipo": "fx", "fx": 1, "candados": ["osc", "z"]}]
    todo &= ok(all(F.validar(F.validar(x)) == F.validar(x) and F.pares(x) for x in raros) and F.validar(None) is None, "un parche con datos raros se limpia y no rompe nada")
    todo &= ok(len({n for n, _v in F.pares(base)}) == len(F.pares(base)) and all(0 <= n < 0x1100 and n >> 8 != 8 for n, _v in F.pares(base)), "nunca toca los parámetros de sistema (grabar, preset)")
    s = F.sysex(0x0D02, -16384, 5)
    todo &= ok(bytes([0xF0, *s, 0xF7]).hex() == "f000206b0701051653" + "synth param 3330 49152".encode().hex() + "f7" and all(x < 128 for x in s), "el mensaje es el que se probó en el firmware 5.0 (los negativos, en complemento a dos)")

    print("Samples de la máquina")
    ps = [(t, F.generar(t, f"S{i}", av, samples=True)) for t in F.TIPOS for i in range(60) for av in (10, 50, 100)]
    todo &= ok(all(p["osc"] in F.DE_SAMPLES and 1 <= p["smp"] <= len(F.SAMPLES) and p == F.validar(p) for _t, p in ps), "con «Mis samples» siempre suena un sample de la lista")
    todo &= ok(not any(F.generar(t, f"S{i}", av)["osc"] in F.DE_SAMPLES for t in F.TIPOS for i in range(60) for av in (10, 50, 100)), "sin pedirlos, ninguna seed los usa")
    todo &= ok(all(p["osc"] == "scan" or p["v"]["wave"] <= 88 and all(x["p"] != "wave" or max(x["de"], x["a"]) <= 88 for x in p["mueve"]) for _t, p in ps), "nunca parte en el final del sample, donde no queda nada")
    g = F.validar({"osc": "cloud", "smp": 12})
    orden = [n for n, _v in F.pares(g)]
    todo &= ok(dict(map(tuple, F.pares(g)))[9] == 11 * 258 and orden.index(9) == orden.index(0) + 1 and 9 not in dict(map(tuple, F.pares(base))), "el sample se elige justo después del oscilador (lugar 12 = 2838, como en el firmware 5.0 emulado); la síntesis no manda nada nuevo")
    c = F.generar("lead", "OTRA", 80, g, ["osc"], samples=True)
    todo &= ok((c["osc"], c["smp"]) == ("cloud", 12) and F.mutar(g, "M", 60)["smp"] == 12, "el candado del oscilador y «Mutar» conservan el sample")

    print("Movimiento, percusión y FX")
    x = {"p": "cut", "de": 20, "a": 80, "forma": "rampa", "compases": 1}
    todo &= ok(F.valor_mov(x, 0, 999) == 20 == F.valor_mov(x, C, 999) and F.valor_mov(x, C - 1, 999) > 75, "la rampa sube en el compás y vuelve justo en el uno")
    y = dict(x, forma="cae", compases=0.5)
    todo &= ok(F.valor_mov(y, 48, 999) == 80 and F.valor_mov(y, 40, 999) < 30, "«cae» abre justo en el tiempo")
    z = dict(x, forma="sube", compases=0)
    todo &= ok(F.valor_mov(z, 0, 8 * C) == 20 and F.valor_mov(z, 8 * C, 8 * C) == 80, "un rise recorre su zona entera, dure lo que dure")
    r = F.ritmo({"seed": "ACIDO-3", "densidad": 60}, 8)
    todo &= ok({n[0] // 6 % 32 for n in r if n[0] < 192} == {1, 4, 5, 6, 8, 9, 10, 12, 13, 14, 15, 18, 20, 23, 24, 25, 27, 28, 29, 30}, "ACIDO-3 es el ritmo del ácido 3")
    rs = [F.ritmo({"seed": f"P{i}", "densidad": 60}, 4, ocupados={4, 12}) for i in range(40)]
    todo &= ok(all(n[0] % C for q in rs for n in q), "la percusión deja el uno al bombo")
    todo &= ok(len({tuple(map(tuple, q)) for q in rs}) == 40 and all(len(F.ritmo({"seed": f"P{i}", "densidad": 90}, 4)) >= len(F.ritmo({"seed": f"P{i}", "densidad": 30}, 4)) for i in range(40)), "cada seed es otro ritmo y la densidad suma golpes")
    for modo in F.MODOS_FX:
        p = F.validar({"tipo": "rise", "fx": {"modo": modo, "corte": 2}})
        for comp in (1, 4, 16):
            ns = F.notas_fx(p, comp * C)
            todo &= ns[0][0] == 0 and max(t + d for t, _n, _v, d in ns) <= comp * C - 10 and all(d > 0 and 0 <= n < 128 for _t, n, _v, d in ns)
    todo &= ok(todo, "los FX empiezan en su inicio y terminan antes del cambio, en 1, 4 y 16 compases")

    print("En el Estudio")
    solo = compilar(tema())
    lead, psico = F.FABRICA[0], F.FABRICA[1]
    a = tema()
    for p in a["pistas"]:
        if p["id"] == "sec0":
            p["freak"] = True
    sin = compilar(a)
    todo &= ok(notas(sin) == notas(solo) and not any(m[1] == "freak" for ms in sin.mensajes.values() for m in ms), "sin parches no cambia nada")
    a["clips"]["a"]["freak"], a["clips"]["b"]["freak"] = lead, psico
    e = compilar(a)
    cargas = [t for t, ms in sorted(e.mensajes.items()) for m in ms if m[1] == "freak" and len(m[3]) > 20]
    todo &= ok(cargas == [0, 8 * C - F.ANTES] and notas(e) == notas(solo), f"cada escena carga su parche justo antes de empezar ({cargas}) y las notas no cambian")
    a["freak_fx"] = [{"id": "r", "desde": 96, "hasta": 128, "p": F.FABRICA[12]}, {"id": "x", "desde": 100, "hasta": 110, "p": F.FABRICA[13]}]
    e2 = compilar(a)
    todo &= ok(len(e2.arreglo["freak_fx"]) == 1, "dos FX no se enciman: la máquina hace un sonido a la vez")
    todo &= ok(notas(e2, 0, 6 * C) == notas(solo, 0, 6 * C) and notas(e2, 8 * C) == notas(solo, 8 * C) and notas(e2, 6 * C, 8 * C) != notas(solo, 6 * C, 8 * C), "el rise calla la secuencia solo mientras suena")
    a["freak_fx"][:] = [{"id": "r", "desde": 32, "hasta": 48, "p": F.FABRICA[13]}]
    e3 = compilar(a)
    cargas = [t for t, ms in sorted(e3.mensajes.items()) for m in ms if m[1] == "freak" and len(m[3]) > 20]
    todo &= ok(cargas == [0, 2 * C - F.ANTES, 3 * C, 8 * C - F.ANTES] or cargas == [0, 2 * C - F.ANTES, 3 * C - F.ANTES, 8 * C - F.ANTES], f"después del FX vuelve el parche de la secuencia ({cargas})")
    est = F.estado_en(e3.mensajes, 9 * C)[("LEAD" if False else next(p["salida"] for p in e3.arreglo["pistas"] if p["id"] == "sec0"), next(p["canal"] for p in e3.arreglo["pistas"] if p["id"] == "sec0") - 1)]
    todo &= ok(dict(map(tuple, est))[0x602] == F.crudo(24), "al partir a la mitad, la máquina queda como corresponde a ese punto")
    mandado = []
    e3.pos, e3.corriendo, e3.preparar = 0, True, True
    for _ in range(17 * C):
        e3.tick(lambda *x: mandado.append(x))
    todo &= ok(any(x[1] == "freak" for x in mandado) and all(isinstance(x[3], list) for x in mandado if x[1] == "freak"), "el reproductor los manda con el reloj, también al dar la vuelta")

    print("Envío")
    pt = Puerto()
    s = SalidaFreak(Puertos(pt), pausa=0)
    s.poner(F.pares(lead))
    esperar(s)
    n = len(F.pares(lead))
    todo &= ok(len(pt.salio) == 2 * n and len(set(x[8:] for x in pt.salio)) == n, f"un parche entero sale dos veces, por si algo se pierde ({len(pt.salio)} mensajes)")
    s.poner(F.pares(lead))
    esperar(s)
    todo &= ok(len(pt.salio) == 2 * n, "lo que ya está puesto no se repite")
    s.poner([[0x101, 5]])
    esperar(s)
    todo &= ok(len(pt.salio) == 2 * n + 1, "un movimiento manda solo su parámetro")
    s.cambiar_via("cc")
    s.poner(F.pares(lead), "CH345", 4)
    esperar(s)
    ccs = {x[3] for x in s.puertos.cc}
    todo &= ok({9, 10, 12, 13, 23, 83, 106, 26} <= ccs and all(x[0] == "CH345" and x[2] == 4 and 0 <= x[4] < 128 for x in s.puertos.cc), "la vía de respaldo usa los CC de siempre, por la salida de la pista")
    s2 = SalidaFreak(Puertos(None), pausa=0)
    s2.poner([[1, 1]])
    esperar(s2, 1)
    todo &= ok("No encuentro" in s2.estado()["error"] and s2.hilo.is_alive(), "sin la MicroFreak conectada avisa y sigue")

    print("Librería")
    pid = F.guardar(base, "Uno", True)
    F.guardar(dict(base, tipo="morph"), "Dos")
    F.guardar(base, "Uno bis", None, pid)
    lib = F.libreria()["parches"]
    todo &= ok([(x["nombre"], x["fav"]) for x in lib] == [("Uno bis", True), ("Dos", False)] and {k: v for k, v in lib[0].items() if k not in ("id", "fav", "nombre")} == {k: v for k, v in base.items() if k != "nombre"}, "guarda, reemplaza y vuelve igual")
    F.borrar(pid)
    todo &= ok([x["nombre"] for x in F.libreria()["parches"]] == ["Dos"], "borra")
    with open(F._ruta(), "w") as f:
        f.write("{roto")
    todo &= ok(F.libreria()["parches"] == [] and os.path.exists(F._ruta() + ".dañada"), "un archivo dañado se aparta, no se pisa")

    print("Transformaciones y el cambio de escena")
    for tipo in ("evolucion", "suave", "meta", "llamada"):
        bl = lambda d, h: [{"id": "m", "desde": d, "hasta": h, "tipo": tipo, "seed": 7}]   # noqa: E731
        cruz = compilar(tema(mezcla=bl(64, 192)))
        todo &= ok(notas(cruz, 0, 4 * C) == notas(solo, 0, 4 * C) and notas(cruz, 12 * C) == notas(solo, 12 * C), f"{tipo}: fuera del bloque nada cambia")
        parte_b = lambda e, a, b: (lambda ns: sum(1 for _t, n in ns if n == 80) / max(1, len(ns)))(notas(e, a, b))   # noqa: E731
        ini, fin = parte_b(cruz, 4 * C, 6 * C), parte_b(cruz, 10 * C, 12 * C)
        todo &= ok(ini < 0.5 < fin and notas(cruz, 4 * C, 12 * C) != notas(solo, 4 * C, 12 * C), f"{tipo}: cruza el cambio, de A ({ini:.0%} de B) a B ({fin:.0%})")
        desp = compilar(tema(mezcla=bl(128, 192)))
        todo &= ok(notas(desp, 0, 8 * C) == notas(solo, 0, 8 * C) and notas(desp, 8 * C, 12 * C) != notas(solo, 8 * C, 12 * C), f"{tipo}: puesto después del cambio, solo toca la escena nueva")
        mia = next((p["salida"], p["canal"] - 1) for p in cruz.arreglo["pistas"] if p["id"] == "sec0")
        solapan = []
        for e in (cruz, desp):
            suyas = sorted((t, q[4]) for t, xs in e.eventos.items() for q in xs if q[:2] == mia)
            solapan += [1 for (t, d), (u, _d) in zip(suyas, suyas[1:]) if t < u < t + d]
        todo &= ok(not solapan, f"{tipo}: las notas no se pisan")
    todo &= ok(mezcla.corte_dentro(64 * 6, 128 * 6, [0, 768]) is None and mezcla.corte_dentro(64 * 6, 192 * 6, [0, 768]) == 768 and mezcla.corte_dentro(0, 96, [0, 768]) is None and mezcla.corte_dentro(768, 1536, [0, 768], 1536) is None, "un bloque que termina en el cambio usa el cálculo de siempre")
    print("TODO OK" if todo else "HAY FALLAS")
    raise SystemExit(0 if todo else 1)
