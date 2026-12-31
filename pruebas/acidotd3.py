"""Ácido TD-3 (goa/acidotd3.py) y el modo TD-3 (goa/td3.py).

  python3 -m pruebas.acidotd3
"""
import copy
import tomllib
from pathlib import Path

from goa import acidotd3, estudio, td3
from goa.config import normalizar, salidas
from goa.motor import Motor
from goa.ruteo import Ruteo

RAIZ = Path(__file__).resolve().parent.parent


def config(salida="TD-3", canal=1, **extra):
    with open(RAIZ / "config.ejemplo.toml", "rb") as f:
        cfg = tomllib.load(f)
    cfg["musica"]["tonica"] = "F"
    for s in cfg["secuencia"][1:]:
        s["activa"] = False
    cfg["secuencia"][0].update({"estilo": "acidotd3", "seed": "A", "activa": True, "densidad": 1.0, "armonia": "libre", "octava": 0, "salida": salida, "canal": canal,
                                "mutacion": 0.0, "swing": 0.0, "gate_random": 0.0, "vel_random": 0.0, **extra})
    for k in ("bajo", "pads", "dialogo", "fx", "texturas"):
        cfg[k]["activo"] = False
    cfg["entrada"]["nota_maxima"] = 0
    return normalizar(cfg)


def tocar(cfg, compases=17, adaptador=None):
    """[(tick, tipo, nota, fuerza)] de la secuencia, en su segunda vuelta de 8 compases."""
    ev, ref = [], {}
    clave = (cfg["secuencia"][0]["salida"], cfg["secuencia"][0]["canal"] - 1)

    def enviar(s, t, c, a, b):
        if "m" not in ref or (s, c) != clave or t not in ("note_on", "note_off"):
            return
        for x in (adaptador.traducir(s, t, c, a, b) if adaptador else [(t, a, b)]):
            ev.append((ref["m"].tick, *x))
    m = Motor(cfg, enviar)
    ref["m"] = m
    m.start()
    for k in range(compases * 96):
        m.reloj()
        if k == 1:
            for ch in m.disparos:
                m.nota_on(ch, 41)
    m.stop()
    return [(t - 768, *x) for t, *x in ev if 768 <= t < 768 * 2]


def lineas():
    vistas = set()
    for k in range(60):
        for loc in (0.0, 0.5, 1.0):
            recta = acidotd3.linea(f"s{k}", acidotd3.opciones({"atd3_locura": loc}))
            for i, p in enumerate(recta):
                sigue, antes = recta[(i + 1) % 128], recta[i - 1]
                assert p and not p["t"], "recto: las 16 atacan"
                assert not p["s"] or abs(sigue["g"] - p["g"]) >= acidotd3.SE_OYE, "recto: todo slide se oye"
                assert not p["a"] or i % 16 and not antes["s"] and not antes["a"], "recto: el acento, en un ataque y sin otro pegado"
            assert all(any(p["s"] for p in recta[c * 16:c * 16 + 16]) and sum(p["a"] for p in recta[c * 16:c * 16 + 16]) >= 1 for c in range(8)), (k, loc)
            L = acidotd3.linea(f"s{k}", acidotd3.opciones({"atd3_locura": loc, "atd3_pulso": "aire"}))
            assert L == acidotd3.linea(f"s{k}", acidotd3.opciones({"atd3_locura": loc, "atd3_pulso": "aire"})) and len(L) == 128
            vistas.add(str(L))
            m = acidotd3.medir(L)
            assert m["casa"] > .6 and m["primera"] > .8 and m["dens"] > 12.5 and m["color"] < .1, (k, loc, m)
            for c in range(8):
                assert L[c * 16] and not L[c * 16]["a"] and not L[c * 16]["t"], "el 1 siempre suena, sin acento"
                assert max(len(x) for x in "".join("x" if p else "." for p in L[c * 16:c * 16 + 16]).split("x")) <= 2, "sin huecos"
    assert len(vistas) >= 178, len(vistas)
    print("ok   recto (de fábrica): 16 ataques por compás, todo slide se oye, acentos separados y nunca al llegar deslizando")
    print("ok   línea nueva: 8 compases, la casa manda, el 1 limpio, sin huecos y cada seed es otra")
    for m in acidotd3.MADRES:
        tal = acidotd3.linea("x", acidotd3.opciones({"atd3_madre": m[0], "atd3_cambia": 0, "atd3_pulso": "aire"}))
        escrita = [p for x in m[2] for p in acidotd3._leer(m[3]["ABCDEFGH".index(x)])]
        assert list(tal) == escrita, m[1]
        recta = acidotd3.linea("x", acidotd3.opciones({"atd3_madre": m[0], "atd3_cambia": 0}))
        assert all(p and not p["t"] for p in recta) and all(r["g"] == e["g"] for r, e in zip(recta, escrita) if e), ("recta: las mismas alturas", m[1])
        hijas = {str(acidotd3.linea(f"h{k}", acidotd3.opciones({"atd3_madre": m[0], "atd3_cambia": .5}))) for k in range(12)}
        assert len(hijas) >= 8, (m[1], len(hijas))
        for k in range(12):
            h = acidotd3.linea(f"h{k}", acidotd3.opciones({"atd3_madre": m[0], "atd3_cambia": 1, "atd3_pulso": "aire"}))
            assert all((h[c * 16 + i] or {}).get("g") == (tal[c * 16 + i] or {}).get("g") for c in range(8) for i in range(8)), "la primera mitad no se toca"
    print("ok   20 madres: «Con aire» en 0 % suenan tal cual y «Recto» toca sus mismas alturas; al cambiar, la primera mitad del compás no se toca")
    cuenta = lambda k, **o: sum(p[k] for p in acidotd3.linea("d", acidotd3.opciones(o)) if p)   # noqa: E731
    for clave, op in (("s", "atd3_slides"), ("a", "atd3_acentos")):
        v = [cuenta(clave, **{op: x}) for x in (0, .25, .5, .75, 1)]
        assert v[0] == 0 and v == sorted(v) and v[4] > v[2], (op, v)
    print("ok   slides y acentos: 0 los saca, 50 % como se escribió, más suma")


def maros():
    vistas = set()
    for k in range(200):
        for oct_ in (0.0, 0.3, 1.0):
            op = acidotd3.opciones({"atd3_madre": "maros", "atd3_octavas": oct_})
            L = acidotd3.linea(f"m{k}", op)
            assert L == acidotd3.linea(f"m{k}", op) and len(L) == 128 and all(p and not p["t"] and -12 <= p["g"] <= 24 for p in L), (k, oct_)
            for i, p in enumerate(L):
                assert not p["s"] or abs(L[(i + 1) % 128]["g"] - p["g"]) >= acidotd3.SE_OYE
                assert not p["a"] or i % 16 and not L[i - 1]["s"] and not L[i - 1]["a"], (k, oct_, i)
            assert [p["g"] for p in L[:12]] == [p["g"] for p in L[16:28]] == [p["g"] for p in L[48:60]], "el compás se repite; cambia el final"
            vistas.add(str(L))
    assert len(vistas) > 580, len(vistas)
    saltos = [sum(acidotd3.medir(acidotd3.linea(f"m{k}", acidotd3.opciones({"atd3_madre": "maros", "atd3_octavas": x})))["salto"] for k in range(60)) for x in (0, .3, 1)]
    assert saltos[0] < saltos[1] < saltos[2], saltos
    print("ok   al estilo MarOS: lleno, acentos en el ataque, slides que se oyen, y «Saltos de octava» hace lo que dice")


def motor():
    ev = tocar(config())
    L = acidotd3.linea("A", acidotd3.opciones({}))
    on = [(t, n, v) for t, x, n, v in ev if x == "note_on"]
    assert [t // 6 for t, _, _ in on] == [i for i, p in enumerate(L) if p and not p["t"]]
    casa = min({n for (t, n, _) in on if L[t // 6]["g"] == 0})
    assert casa % 12 == 5 and all(n - casa == L[t // 6]["g"] for t, n, _ in on), "en frigio suena lo escrito, en la tónica"
    assert all((v > 110) == bool(L[t // 6]["a"]) for t, _, v in on)
    fin = {}
    for t, x, n, v in ev:
        if x == "note_on":
            fin[t] = next((u for u, y, m, _ in ev if y == "note_off" and m == n and u > t), 9999)
    for i, p in enumerate(L[:-1]):
        if p and not p["t"] and p["s"]:
            assert fin[i * 6] == i * 6 + 8, "el slide pisa a la siguiente"
    assert sum(1 for p in L if p and p["s"]) >= 5
    menor = copy.deepcopy(config())
    menor["musica"]["escala"] = "menor"
    otra = [n for t, x, n, _ in tocar(menor) if x == "note_on"]
    assert any(a != n for a, (_, n, _) in zip(otra, on)), "sigue la escala del tema"
    menor["secuencia"][0]["atd3_guia"] = "original"
    assert [n for t, x, n, _ in tocar(menor) if x == "note_on"] == [n for _, n, _ in on]
    clip = estudio.capturar(config(), "sec0", 8, ajustes={"estilo": "acidotd3", "seed": "A"})
    assert len(clip["notas"]) == len(on), (len(clip["notas"]), len(on))
    normales = [fin[t] - t for t, _, _ in on if not L[t // 6]["s"]]
    assert set(normales) == {3}, "cada nota dura media semicorchea, como en el secuenciador de la TD-3"
    pisan = lambda ns: sum(b[0] < a[0] + a[3] for a, b in zip(ns, ns[1:]))   # noqa: E731
    for largo in (.2, .55, .8, 1.0):
        assert pisan(sorted(estudio.exacto(clip["notas"], 8, None, largo, "A", 0, True))) == pisan(sorted(clip["notas"])) > 5, "mover «Largo» no borra slides"
    print("ok   el motor y el Estudio tocan la línea: alturas, acentos, slides y la escala del tema")


def maquina():
    cfg = config()
    td3.configurar(cfg)
    a = td3.Adaptador()
    for m in (("note_on", 10, 5), ("note_off", 200, 0), ("control_change", 74, 9)):
        assert a.traducir("TD-3", m[0], 0, m[1], m[2]) == [m], "apagado no toca nada"
    assert all(td3.fin("TD-3", 0, 0, x) == x for x in range(1, 30))
    cfg["td3"]["activo"] = True
    td3.configurar(cfg)
    try:
        fin = lambda i, d: td3.fin("TD-3", 0, i, i + d) - i   # noqa: E731
        assert [fin(0, d) for d in (1, 2, 3, 4, 5, 6)] == [1, 2, 3, 3, 3, 3] and fin(6, 12) == 9 and (fin(0, 8), fin(0, 14)) == (8, 14), "media semicorchea; los slides quedan"
        assert fin(2, 4) >= 2, "con swing no se achica de más"
        cfg["td3"]["corta"] = False
        td3.configurar(cfg)
        assert [fin(0, d) for d in (3, 4, 5, 6)] == [3, 4, 4, 4]
        cfg["td3"]["corta"] = True
        td3.configurar(cfg)
        assert a.traducir("FM-1", "note_on", 0, 10, 5) == [("note_on", 10, 5)] and a.traducir("TD-3", "note_on", 1, 10, 5) == [("note_on", 10, 5)]
        assert a.traducir("TD-3", "note_on", 0, 41, 109) == [("note_on", 41, 80)] and a.traducir("TD-3", "note_on", 0, 53, 124) == [("note_on", 53, 127)]
        assert a.traducir("TD-3", "note_off", 0, 41, 0) == [("note_off", 41, 0)] and a.traducir("TD-3", "note_off", 0, 53, 0) == [("note_off", 53, 0)]
        assert a.traducir("TD-3", "note_on", 0, 20, 90) == [("note_on", 32, 80)] and a.traducir("TD-3", "note_on", 0, 32, 90) == [], "la misma nota sigue ligada"
        assert a.traducir("TD-3", "note_off", 0, 20, 0) == [] and a.traducir("TD-3", "note_off", 0, 32, 0) == [("note_off", 32, 0)]
        assert a.traducir("TD-3", "note_on", 0, 90, 90) == [("note_on", 66, 80)] and a.traducir("TD-3", "note_off", 0, 90, 0) == [("note_off", 66, 0)]
        assert a.traducir("TD-3", "control_change", 0, 74, 9) == [] and a.traducir("TD-3", "program_change", 0, 3, 0) == []
        assert not a.suenan and not a.cuantas
        # Cualquier estilo que vaya a la TD-3, con las notas largas al máximo: o se pisan (slide) o dejan aire.
        for estilo, x in (("rolling", {"gate": 1.0}), ("acido", {"gate": 1.0, "slide": .5}), ("arpegio3", {"gate": .95, "octava": 3}), ("largas", {}), ("acidotd3", {"atd3_slides": 1.0})):
            c = config(estilo=estilo, posicion="todos", **x)
            c["td3"]["activo"] = True
            ad = td3.Adaptador()
            ev = tocar(c, adaptador=ad)
            abiertas, suelta, malas = {}, -99, []
            for t, tipo, n, v in ev:
                if tipo == "note_on":
                    assert 24 <= n <= 72 and v in (80, 127) and n not in abiertas
                    if not abiertas and t - suelta < 2:
                        malas.append((t, t - suelta))
                    abiertas[n] = t
                else:
                    abiertas.pop(n, None)
                    suelta = t if not abiertas else suelta
            assert len(ev) > 20 and not malas, (estilo, malas[:5])
        ev = {0: [("K", 9, 36, 127, 3), ("TD-3", 0, 41, 124, 3), ("FM-1", 0, 41, 124, 3)]}
        sc = {"tipo": "notas", "canal": 1, "sidechain": {"on": True, "fuente": "b", "profundidad": 60, "recuperacion": 4}}
        fuente = {"tipo": "kit", "salida": "K", "canal": 10, "filas": [{"nota": 36, "papel": "bombo"}]}
        estudio.aplicar_sidechain(ev, {"b": fuente, "x": {**sc, "salida": "TD-3"}, "y": {**sc, "salida": "FM-1"}}, False)
        assert ev[0][1][3] == 124 and ev[0][2][3] < 110, ("el sidechain por fuerza no le borra acentos a la TD-3", ev)
    finally:
        td3.configurar({})
    print("ok   modo TD-3: apagado no cambia nada; prendido, acento, rango, ligadas y aire entre notas en cualquier estilo")


def cable():
    cfg = config(salida="CH345", canal=7)
    cfg["ruteo"].update(modo="usb", microfreak_canales="5")
    r = Ruteo(cfg)
    assert (r.destino("CH345", 6), r.destino("CH345", 4), r.destino("CH345", 5)) == ("MC-101", "MicroFreak", "MC-101") and "CH345" not in salidas(cfg)
    cfg["td3"].update(activo=True, salida="CH345", canal=7)
    r = Ruteo(cfg)
    assert (r.destino("CH345", 6), r.destino("CH345", 4), r.destino("CH345", 5)) == ("CH345", "MicroFreak", "MC-101") and "CH345" in salidas(cfg)
    assert r.destino_sin_canal("CH345") == "MC-101"
    assert all(m[0] == 0xF0 and m[-1] == 0xF7 and max(m[1:-1]) < 128 for m in td3.ajustes(16))
    print("ok   por el dongle: con la cadena en USB, solo lo de la TD-3 sigue por el cable")


if __name__ == "__main__":
    lineas()
    maros()
    motor()
    maquina()
    cable()
    print("\nTodo bien")
