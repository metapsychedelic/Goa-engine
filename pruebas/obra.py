"""«Una pantalla»: la idea del tema y su compilador (goa/obra.py).

  python3 -m pruebas.obra
"""

import copy
import shutil
import sys
import tempfile
import time
from pathlib import Path

from goa import estudio, obra
from goa.config import cargar

RAIZ = Path(__file__).resolve().parent.parent
fallas = []


def revisa(nombre, ok, detalle=""):
    print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {detalle}"))
    if not ok:
        fallas.append(nombre)


def main():
    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    cfg = cargar(ruta)
    base = obra.con_kit(estudio.validar(estudio.nuevo(cfg)), cfg)
    R = obra.receta_nueva

    def hacer(o, foco=None, sobre=None):
        a, x = obra.compilar(obra.validar(o, (sobre or base)["pistas"]), sobre or base, cfg, foco)
        a = estudio.validar(a)
        e = estudio.Estudio(None)
        e.cfg, e.arreglo = cfg, a
        e.compilar()
        return a, e, obra.lo_que_suena(e, a["obra"], obra.filas_de(a["pistas"]), a["pistas"]), x

    def tema(**secs):
        """Dos escenas de 16 y 8 compases; las secuencias van en la primera (y la segunda usa las mismas)."""
        return {"casa": {"tonica": "F", "escala": "frigio"}, "arm": {"progresion": "i_bII", "cada": 4, "junto": True},
                "escenas": [{"id": "a", "nombre": "A", "compases": 16, "q": {k: k for k in secs}, "bl": []},
                            {"id": "b", "nombre": "B", "compases": 8, "q": {k: k for k in secs}, "bl": []}], "secs": secs}

    en = lambda ns, a, b: [x for x in ns if a * 96 <= x[0] < b * 96]   # noqa: E731
    sec = lambda **x: {"r": R("sec", "arpegio3", seed="A1", **x)}   # noqa: E731

    # Lo básico: cada secuencia suena, y una enlazada suena en las dos escenas
    o = tema(sec0=sec(), bajo={"r": R("bajo", "rolling", seed="B1")}, pads={"r": R("pads", seed="P1")})
    t0 = time.time()
    a, e, s, _ = hacer(o)
    revisa("secuencia, bajo y pads suenan en las dos escenas", all(s[x].get(f) for x in "ab" for f in ("sec0", "bajo", "pads")), {x: list(s[x]) for x in s})
    revisa("lo compilado pasa la validación sin perder nada", len(a["clips"]) == len(a["regiones"]) == 6 and [p["escena"] for p in a["partes"]] == ["a", "b"], len(a["clips"]))
    t1 = time.time()
    hacer(o)
    print(f"      primera vez {t1 - t0:.2f} s · con memoria {time.time() - t1:.3f} s")

    # Una seed por tramo
    c = copy.deepcopy(o)
    c["secs"]["sec0"]["tm"] = [{"id": "t", "a": 128, "b": 256, "r": {"seed": "ZZ"}}]
    _, _, s2, _ = hacer(c)
    revisa("tramo: los primeros 8 compases no cambian", en(s2["a"]["sec0"], 0, 8) == en(s["a"]["sec0"], 0, 8))
    revisa("tramo: los otros 8 tienen su seed", en(s2["a"]["sec0"], 8, 16) != en(s["a"]["sec0"], 8, 16) and en(s2["a"]["sec0"], 8, 16))
    c["secs"]["sec0"]["tm"] = [{"id": f"t{i}", "a": i * 16, "b": i * 16 + 16, "r": {"seed": f"S{i}", "dens": 40 + i * 10, "estilo": ("acido", "largas", "galope", "arpegio3")[i], "control": {"gate": 0.2 + i * 0.2}}} for i in range(4)]
    _, _, s3, _ = hacer(c)
    comp = [[(t % 96, n) for t, n, *_ in en(s3["a"]["sec0"], i, i + 1)] for i in range(4)]
    revisa("tramos de 1 compás, cada uno con su estilo y su densidad", all(comp[i] != comp[j] for i in range(4) for j in range(i)), comp)
    revisa("tramos: lo que sigue después queda igual", en(s3["a"]["sec0"], 4, 16) == en(s["a"]["sec0"], 4, 16))

    # Lo hecho a mano
    c = copy.deepcopy(o)
    c["secs"]["sec0"]["ed"] = {"0": None, "6": {"t": 36, "n": 77, "v": 120, "d": 12}}
    _, _, s4, x4 = hacer(c, ("a", "sec0"))
    c["secs"]["sec0"]["r"]["seed"] = "OTRA"
    _, _, s5, x5 = hacer(c, ("a", "sec0"))
    mano = lambda s: ([n for n in s["a"]["sec0"] if n[0] == 0], [n[1:] for n in s["a"]["sec0"] if n[0] == 36])   # noqa: E731
    revisa("a mano: el paso borrado calla y la nota puesta suena", mano(s4) == ([], [[77, 120, 12]]), mano(s4))
    revisa("a mano: sigue igual con otra seed", mano(s5) == mano(s4) and s5 != s4, mano(s5))
    revisa("a mano: se repite con el patrón de 8 compases", any(n[0] == 36 + 768 and n[2] == 120 for n in s4["a"]["sec0"]))
    revisa("el editor recibe sus notas con nombre", any(n[1] == "6" and n[6] == 1 for n in x4["crudas"]) and len(x4["crudas"]) > 50)
    c = copy.deepcopy(o)
    c["secs"]["sec0"]["tm"] = [{"id": "t", "a": 64, "b": 128, "r": {"seed": "ZZ"}, "ed": {"2": {"t": 12, "n": 80, "v": 99, "d": 6}}}]
    antes = hacer(c)[2]["a"]["sec0"]
    c["secs"]["sec0"]["tm"][0].update(a=128, b=192)
    despues = hacer(c)[2]["a"]["sec0"]
    revisa("a mano: viaja con su tramo", [n[2] for n in antes if n[0] == 4 * 96 + 12] == [99] and [n[2] for n in despues if n[0] == 8 * 96 + 12] == [99])
    c["secs"]["sec0"] = {"r": R("sec", "arpegio3", seed="A1"), "ed": {"3": {"t": 18, "n": 70, "v": 101, "d": 6, "rp": 3, "co": 1}}}
    ns = [n for n in hacer(c)[2]["a"]["sec0"] if n[1] % 12 == 70 % 12 and n[2] in (101, 89, 77)]
    revisa("a mano: repeticiones y condición (1 de cada 2 vueltas)", len([n for n in ns if n[0] < 96]) == 3 and not [n for n in ns if 768 <= n[0] < 864], ns)

    # Armonía: la secuencia no cambia, lo que suena sí; y el mapa dice exactamente a dónde va cada nota
    c = copy.deepcopy(o)
    c["escenas"][0]["bl"] = [{"id": "h", "k": "arm", "a": 128, "b": 256, "d": {"progresion": "i_bVI_bVII", "cada": 2}}]
    a6, _, s6, x6 = hacer(c, ("a", "sec0"))
    x0 = hacer(o, ("a", "sec0"))[3]
    revisa("armonía: no toca las notas escritas", x6["crudas"] == x0["crudas"])
    revisa("armonía: solo cambia lo que suena en su bloque", en(s6["a"]["sec0"], 0, 8) == en(s["a"]["sec0"], 0, 8) and en(s6["a"]["sec0"], 8, 16) != en(s["a"]["sec0"], 8, 16))
    m = obra.mapa(c, a6, "a", "sec0", cfg)
    una = {(t, n): y for t, n, y in m.get("x", [])}
    lleva = sorted((t, una[(t, n)] if (t, n) in una else m["m"][m["i"][t // 96]][n - 24]) for _, _, t, n, *_ in x6["crudas"])
    revisa("mapa: lleva cada nota escrita a la que suena", lleva == sorted((t, n) for t, n, *_ in s6["a"]["sec0"]), [x for x in zip(lleva, sorted((t, n) for t, n, *_ in s6["a"]["sec0"])) if x[0] != x[1]][:4])
    c["escenas"][0]["bl"] = [{"id": "t", "k": "ton", "a": 0, "b": 256, "d": {"notas": [0, -2], "cada": 4, "modo": "transportar", "acordes": True}}]
    revisa("tónica: transporta su tramo", hacer(c)[2]["a"]["sec0"] != s["a"]["sec0"])

    # Pads a mano, con la armonía partida en bloques: el nombre de cada nota vale desde el 1 de la escena
    c = copy.deepcopy(o)
    c["escenas"][0]["bl"] = [{"id": "h", "k": "arm", "a": 128, "b": 256, "d": {"progresion": "i_bVI_bVII", "cada": 2}}]
    c["secs"]["pads"]["tm"] = [{"id": "t", "a": 64, "b": 192, "r": {"seed": "ZP"}}]
    _, _, sp, xp = hacer(c, ("a", "pads"))
    quien = next(n for n in xp["crudas"] if n[0] == "t" and n[2] >= 8 * 96)
    c["secs"]["pads"]["tm"][0]["ed"] = {quien[1]: None}
    _, _, sq, xq = hacer(c, ("a", "pads"))
    revisa("pads: borrar una nota del tramo borra esa y solo esa", len(xq["crudas"]) == len(xp["crudas"]) - 1 and quien[2:4] not in [n[2:4] for n in xq["crudas"]], quien)

    # Franja: transición, mezcla, voces, silencio
    bat = {"r": {**R("bat"), "golpes": {"c": [[t, 60, 110, 3] for t in range(0, 768, 24)] + [[t, 62, 100, 3] for t in range(24, 768, 48)], "m": [[t, 42, 80, 3] for t in range(12, 768, 24)]}}}
    d = tema(sec0=sec(), bajo={"r": R("bajo", "rolling", seed="B1")}, bat=bat)
    _, _, sd, _ = hacer(d)
    revisa("batería: la Circuit y la MC-101 en una sola fila", {n[1] for n in sd["a"]["bat"]} == {60, 62, 42 + 128})
    f = copy.deepcopy(d)
    f["escenas"][0]["bl"] = [{"id": "x", "k": "tr", "a": 240, "b": 256, "d": {"receta": "corte_seco", "hueco": ["bajo", "bateria", "sec0"], "bateria": {"on": True, "pista": "bateria", "bombo": True}}}]
    _, _, sf, _ = hacer(f)
    revisa("transición: corta lo suyo y nada más", not en(sf["a"]["sec0"], 15, 16) and en(sf["a"]["sec0"], 0, 15) == en(sd["a"]["sec0"], 0, 15), len(en(sf["a"]["sec0"], 15, 16)))
    f["escenas"][0]["bl"] = [{"id": "x", "k": "tr", "a": 224, "b": 256, "d": {"receta": "redoble_crash", "hueco": [], "bateria": {"on": False}, "sil": 4, "cola": {"t": "eco", "voz": "sec0", "eco": 2}}}]
    _, _, sf, _ = hacer(f)
    z = lambda s, f: [n for n in s["a"].get(f, []) if n[0] >= 252 * 6]   # noqa: E731
    revisa("silencio antes del uno, con el eco de un sinte", not z(sf, "bat") and not z(sf, "bajo") and len(z(sf, "sec0")) == 2, z(sf, "sec0"))
    for receta in ("redoble_crash", "rise_largo"):
        f["escenas"][0]["bl"] = [{"id": "x", "k": "tr", "a": 224, "b": 256, "d": {"receta": receta, "hueco": ["bateria"], "bateria": {"on": True, "pista": "bateria", "fill": "redoble", "crash": -1, "bombo": True},
                                  "sinte": {"on": True, "pista": "sec0", "modo": "nota_larga"}, "sil": 4}}]
        _, _, sf, _ = hacer(f)
        calla = [q for q in ("bat", "sec0", "bajo") if z(sf, q)]
        larga = [q for q in ("sec0", "bajo") if any(n[0] < 252 * 6 < n[0] + n[3] for n in sf["a"][q])]
        fill = [n for n in sf["a"]["bat"] if 236 * 6 <= n[0] < 252 * 6 and n[1] == 62]
        revisa(f"silencio con fill ({receta}): el fill termina antes y el bombo cae en el uno", not calla and not larga and len(fill) > 3 and any(n[0] == 0 and n[1] == 60 for n in sf["b"]["bat"]), (calla, larga, len(fill)))
    for modo in obra.VOCES[1:]:
        f["escenas"][0]["bl"] = [{"id": "v", "k": "vo", "a": 192, "b": 256, "d": {"m": {"sec0": modo, "bat": modo}}}]
        _, _, sf, _ = hacer(f)
        distinta = [q for q in ("sec0", "bat") if en(sf["a"].get(q, []), 12, 16) != en(sd["a"][q], 12, 16)]
        fuera = all(en(sf["a"][q], 0, 12) == en(sd["a"][q], 0, 12) for q in ("sec0", "bat"))
        revisa(f"voz «{modo}» cambia solo su bloque", bool(distinta) and fuera, (distinta, fuera))
    f["escenas"][0]["bl"] = [{"id": "m", "k": "mz", "a": 224, "b": 256, "d": {"tipo": "sinbombo"}}]
    revisa("mezcla: sin bombo", not [n for n in en(hacer(f)[2]["a"]["bat"], 14, 16) if n[1] == 60])
    f = copy.deepcopy(d)
    f["secs"]["bat"]["fills"] = {"cada": 4, "tipo": "caja", "largo": 8, "seed": "F"}
    revisa("fills cada 4 compases", en(hacer(f)[2]["a"]["bat"], 3, 4) != en(sd["a"]["bat"], 3, 4) and en(hacer(f)[2]["a"]["bat"], 1, 2) == en(sd["a"]["bat"], 1, 2))

    # Escenas hijas y versiones
    h = copy.deepcopy(d)
    h["escenas"][1].update(madre="a", propias=["bajo"], q={"bajo": "b2"})
    h["secs"]["b2"] = {"r": R("bajo", "galope", seed="B9")}
    _, _, sh, _ = hacer(h)
    revisa("hija: usa lo de su madre", en(sh["b"]["sec0"], 0, 8) == [n for n in en(sd["b"]["sec0"], 0, 8)] and sh["b"]["bajo"] != sd["b"]["bajo"])
    h["secs"]["sec0"]["r"]["seed"] = "NUEVA"
    revisa("hija: cambia con la madre", hacer(h)[2]["b"]["sec0"] != sh["b"]["sec0"])
    v = obra.validar({**h, "escenas": [{**h["escenas"][0], "ver": {"act": "B", "l": {"A": {"compases": 32, "q": {"sec0": "b2"}, "on": {}, "bl": []}}}}, h["escenas"][1]]}, base["pistas"])
    revisa("versiones: se guardan las que no suenan", v["escenas"][0]["ver"]["l"]["A"]["q"] == {"sec0": "b2"} and "b2" in v["secs"])
    ciclo = obra.validar({**h, "escenas": [{**h["escenas"][0], "madre": "b"}, h["escenas"][1]]}, base["pistas"])
    revisa("hijas en círculo: se corta", sum("madre" in x for x in ciclo["escenas"]) <= 1)

    # Bajo que conversa, Relación, sonido
    k = copy.deepcopy(o)
    k["secs"]["bajo"]["r"]["control"] = {"conversa": 0.9}
    revisa("el bajo conversa con el lead", hacer(k)[2]["a"]["bajo"] != s["a"]["bajo"])
    k = tema(sec0=sec(), sec1={"r": R("sec", "acido", seed="C1")})
    libre = hacer(k)[2]
    k["escenas"][0]["rel"] = {"activa": True, "seed": "v", "roles": {"sec0": "protagonista"}, "densidad": 0.5}
    k["escenas"][1]["q"] = {}
    revisa("Relación: las secuencias se escuchan", hacer(k)[2]["a"] != libre["a"])
    k = copy.deepcopy(o)
    k["secs"]["sec0"]["r"].update(patch=5, filtro=90)
    k["secs"]["sec0"]["tm"] = [{"id": "t", "a": 64, "b": 128, "r": {"patch": 9, "filtro": 20}}]
    p = next(p for p in hacer(k)[0]["pistas"] if p["id"] == "sec0")
    revisa("sonido: patch y filtro por tramo", [x[:2] for x in p["patches"]][:3] == [[0, 5], [64, 9], [128, 5]] and list(p["auto"].values())[0][2] == [4 * 96, 20], (p["patches"], p["auto"]))

    # Traer un tema de antes: suena igual
    for nombre in ("goa_clasico", None):
        try:
            viejo = obra.con_kit(estudio.validar(estudio.tema_nuevo(cfg, "x", "F", "frigio", 142, seed=3, plantilla=next(iter(__import__("goa.plantillas_estudio", fromlist=["x"]).PLANTILLAS)) if nombre else None)), cfg)
        except Exception as ex:  # noqa: BLE001
            revisa("tema de antes", False, ex)
            continue
        if nombre is None:                           # con clips de verdad encima
            k1 = estudio.capturar(estudio.de_fabrica(cfg, "sec0"), "sec0", 8, None, {"estilo": "acido", "seed": "Q"}, viejo["armonia"][0], 0, True)
            k2 = estudio.capturar(estudio.de_fabrica(cfg, "bajo"), "bajo", 4, None, {"estilo": "rolling", "seed": "Q"}, viejo["armonia"][0], 0, True)
            viejo["clips"] = {"u": k1, "w": k2}
            viejo["regiones"] = [{"id": "1", "pista": "sec0", "clip": "u", "desde": 0, "pasos": 512, "recorte": 16, "transponer": 12}, {"id": "2", "pista": "bajo", "clip": "w", "desde": 128, "pasos": 700}]
            viejo = estudio.validar(viejo)
        e0 = estudio.Estudio(None)
        e0.cfg, e0.arreglo = cfg, viejo
        e0.compilar()
        o9 = obra.desde_arreglo(viejo)
        _, e9, _, _ = hacer(o9, None, viejo)
        plano = lambda e, sin: sorted((t, x[0], x[1], x[2], x[3]) for t, xs in e.eventos.items() for x in xs if (x[0], x[1]) not in sin)   # noqa: E731
        sin = {(p["salida"], p["canal"] - 1) for p in viejo["pistas"] if p["id"] == "pads"}   # el pad en vivo se vuelve a generar por escena
        v1, v2 = plano(e0, sin), plano(e9, sin)
        revisa(f"traer un tema de antes suena igual ({'plantilla' if nombre else 'clips sueltos'}: {len(v1)} notas)", v1 == v2 and (nombre or v1), (len(v1), len(v2), [x for x in v1 if x not in set(v2)][:3], [x for x in v2 if x not in set(v1)][:3]))

    # Un tema grande: cuánto demora
    g = tema(sec0=sec(), sec1={"r": R("sec", "acido", seed="C1")}, bajo={"r": R("bajo", "rolling", seed="B1")}, bat=bat, pads={"r": R("pads", seed="P1")})
    g["escenas"] = [{**g["escenas"][0], "id": f"g{i}", "compases": 32} for i in range(12)]
    t0 = time.time()
    hacer(g)
    t1 = time.time()
    g["secs"]["sec0"]["r"]["seed"] = "XX"
    hacer(g)
    print(f"      12 escenas de 32 compases: {t1 - t0:.2f} s la primera vez, {time.time() - t1:.2f} s al cambiar una seed")
    print(f"\n{len(fallas)} fallas" if fallas else "\nTodo bien")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
