"""Pareja: una secuencia que se acomoda a otra (goa/pareja.py), sola y dentro del tema.   python3 -m pruebas.pareja"""

import copy
import random
import shutil
import sys
import tempfile
from pathlib import Path

from goa import estudio, obra, pareja
from goa.config import cargar
from goa.escalas import Tonalidad

RAIZ = Path(__file__).resolve().parent.parent
fallas = []


def revisa(nombre, ok, detalle=""):
    print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:400]}"))
    if not ok:
        fallas.append(nombre)


def main():
    ton = Tonalidad("F", "frigio")
    esc, az, C = ton.notas, random.Random(4), 8
    alturas = [n for n in esc if 53 <= n <= 77]
    linea = lambda dens: [[p * 6, az.choice(alturas), az.randint(60, 120), az.choice((3, 5, 10))] for p in range(C * 16) if az.random() < dens]   # noqa: E731
    mal = {k: 0 for k in ("madre", "azar", "rango", "escala", "responde", "engrana", "choca")}
    for k in range(200):
        madre, otra = linea(az.choice((0.2, 0.4, 0.7))), linea(1.0)
        copia = copy.deepcopy((madre, otra))
        ataca, suena = pareja._pasos(madre, C * 16)
        for m in pareja.MANERAS:
            r = pareja.ajustar(madre, otra, C, esc, str(k), manera=m, casa=5)
            mal["madre"] += (madre, otra) != copia
            mal["azar"] += r != pareja.ajustar(madre, otra, C, esc, str(k), manera=m, casa=5)
            mal["rango"] += any(not (0 <= t < C * 96 and 0 < d and 0 <= n < 128 and 0 < v < 128) for t, n, v, d in r)
            mal["escala"] += any(n not in esc for _, n, _, _ in r)
            if m == "responde":
                mal["responde"] += any(p in suena for t, _, _, d in r for p in range(t // 6, -(-(t + d) // 6)))
            if m == "engrana":
                mal["engrana"] += any(t // 6 in ataca for t, *_ in r)
            if m == "encaja":
                mal["choca"] += pareja.medir(madre, r, C, m)[1].get("choca", 0) > 0.08
    revisa("la madre no se toca; siempre lo mismo, dentro del compás y de la escala", not any(mal[k] for k in ("madre", "azar", "rango", "escala")), mal)
    revisa("«Responde» nunca suena encima de la madre", not mal["responde"], mal)
    revisa("«Engrana» nunca ataca con ella", not mal["engrana"], mal)
    revisa("«Encaja» casi no choca", mal["choca"] < 10, mal)
    revisa("sin silencios, «Responde» calla", pareja.ajustar(linea(1.0), linea(1.0), C, esc, manera="responde") == [])

    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    cfg = cargar(ruta)
    base = obra.con_kit(estudio.validar(estudio.nuevo(cfg)), cfg)
    R = obra.receta_nueva
    otra = next(p for p in base["pistas"] if p["id"] == "sec1")      # una tercera secuencia
    base["pistas"].append({**copy.deepcopy(otra), "id": "respuesta", "nombre": "C", "canal": 9})

    def hacer(secs, on=None, foco=None):
        o = {"casa": {"tonica": "F", "escala": "frigio"}, "arm": {"progresion": "i_bII", "cada": 4, "junto": True},
             "escenas": [{"id": "a", "nombre": "A", "compases": 16, "q": {k: k for k in secs}, "on": on or {}, "bl": []}], "secs": secs}
        a, x = obra.compilar(obra.validar(o, base["pistas"]), base, cfg, foco)
        estudio.validar(a)
        return x
    psy = {"r": R("sec", "psytrance", seed="M8", control={"figura": "melodia", "lead_tipo": "psy"})}
    par = lambda m="responde", con="sec0", est="clasico", seed="A", **x: {"r": R("sec", est, seed=seed), "pareja": {"con": con, "manera": m}, **x}   # noqa: E731
    sola = hacer({"sec0": psy})["hechas"][("a", "sec0")]
    ataca, suena = pareja._pasos(sola, 256)
    for est in ("clasico", "arpegio3", "acido", "rolling", "galope", "marbles", "psygoa", "goapsy", "largas"):
        h = hacer({"sec0": psy, "sec1": par(est=est)})["hechas"]
        ns = h[("a", "sec1")]
        revisa(f"dentro del tema, {est} responde sin pisarla", h[("a", "sec0")] == sola and len(ns) > 6 and not any(t // 6 in suena for t, *_ in ns), len(ns))
    dos = [hacer({"sec0": psy, "sec1": par(seed=x)})["hechas"][("a", "sec1")] for x in "ABCD"]
    revisa("cada seed da otra pareja", len({str(x) for x in dos}) == 4)
    h = hacer({"sec1": psy, "sec0": par("engrana", "sec1")})["hechas"]
    revisa("la pareja puede ir antes que su madre en la lista", h[("a", "sec0")] and not {t // 6 for t, *_ in h[("a", "sec0")]} & {t // 6 for t, *_ in h[("a", "sec1")]})
    h = hacer({"sec0": psy, "sec1": par(), "respuesta": par("sostiene", "sec1", "largas")})["hechas"]
    revisa("una pareja de una pareja", bool(h[("a", "sec1")] and h[("a", "respuesta")]))
    h = hacer({"sec0": par(con="sec1"), "sec1": par(con="sec0", est="acido")})["hechas"]
    revisa("en círculo: suenan las dos, sin acomodarse", len(h[("a", "sec0")]) > 60 and len(h[("a", "sec1")]) > 60)
    x = hacer({"sec0": psy, "sec1": par()}, {"sec0": False})
    revisa("si apagas la madre, la pareja sigue igual y ella no suena", x["hechas"][("a", "sec1")] == hacer({"sec0": psy, "sec1": par()})["hechas"][("a", "sec1")] and ("a", "sec0") not in x["hechas"])
    largas = {**psy, "mods": [{"tipo": "largo", "on": True, "factor": 1.8, "ligado": False}]}
    x = hacer({"sec0": largas, "sec1": par()})
    oida = obra.como_se_oye(x["obra"], x["obra"]["escenas"][0], "sec0", x["hechas"][("a", "sec0")], x["obra"]["casa"])
    revisa("con modificadores en la madre, calza con lo que se oye", oida != x["hechas"][("a", "sec0")] and not any(t // 6 in pareja._pasos(oida, 256)[1] for t, *_ in x["hechas"][("a", "sec1")]))
    mano = {"r": R("sec", "clasico", seed="A"), "pareja": {"con": "sec0", "manera": "responde"}, "ed": {"0": {"t": 0, "n": 72, "v": 99, "d": 5}}}
    x = hacer({"sec0": psy, "sec1": mano}, foco=("a", "sec1"))
    revisa("lo que pones a mano queda, aunque caiga sobre la madre", [0, 72, 99, 5] in x["hechas"][("a", "sec1")] and any(c[1] == "0" and c[6] for c in x["crudas"]), x["hechas"][("a", "sec1")][:3])
    q = par()
    q["r"]["oct"] = 1
    b = hacer({"sec0": psy, "sec1": par()})["hechas"][("a", "sec1")]
    revisa("la octava sube la pareja entera", [[t, n + 12, v, d] for t, n, v, d in b] == hacer({"sec0": psy, "sec1": q})["hechas"][("a", "sec1")])
    q = par()
    q["tm"] = [{"id": "t", "a": 64, "b": 128, "r": {"estilo": "acido", "seed": "Z"}, "ed": {}}]
    t = hacer({"sec0": psy, "sec1": q})["hechas"][("a", "sec1")]
    fuera = lambda ns: [n for n in ns if not 384 <= n[0] < 768]   # noqa: E731
    revisa("un tramo con otro estilo también se acomoda, y lo demás queda", t != b and len(fuera(t)) >= len(fuera(b)) - 2 and not any(n[0] // 6 in suena for n in t), (len(t), len(b)))
    print(f"\n{len(fallas)} fallas" if fallas else "\nTodo bien")
    return len(fallas)


if __name__ == "__main__":
    sys.exit(main())
