"""La armonía de «Una pantalla» contra la app original: el viaje con sus voces nota por nota, la Tónica contra cambiar la nota
del tema, y las secuencias que se apoyan en los acordes sin tocar lo hecho a mano.

  python3 -m pruebas.armonia_app
"""
import copy
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

from goa import conjunto, estudio, obra
from goa.config import cargar

from .app import RAIZ

N, COMPAS = estudio.NOTAS, 96
R = obra.receta_nueva


def main():
    fallas = []

    def revisa(nombre, ok, detalle=""):
        print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:500]}"), flush=True)
        if not ok:
            fallas.append(nombre)

    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    cfg = cargar(ruta)
    base = obra.con_kit(estudio.validar(estudio.nuevo(cfg)), cfg)

    def pantalla(recs, arm, bl=(), C=8, ton="F", esc="frigio", ed=None):
        b = copy.deepcopy(base)
        b["tema"].update(tonica=ton, escala=esc)
        b = estudio.validar(b)
        secs = {k: {"r": r, "tm": [], **({"ed": ed} if ed and k == "sec0" else {})} for k, r in recs.items()}
        o = {"casa": {"tonica": ton, "escala": obra.escala_base(esc)}, "arm": arm, "secs": secs,
             "escenas": [{"id": "a", "nombre": "A", "compases": C, "q": {k: k for k in secs}, "bl": list(bl)}]}
        a, _ = obra.compilar(obra.validar(o, b["pistas"]), b, cfg, None)
        e = estudio.Estudio(None)
        e.cfg, e.arreglo = cfg, estudio.validar(a)
        e.compilar()
        s = obra.lo_que_suena(e, e.arreglo["obra"], obra.filas_de(e.arreglo["pistas"]), e.arreglo["pistas"])["a"]
        return {k: sorted(tuple(n[:4]) for n in v) for k, v in s.items()}

    def app(P, recs, C):
        """El conjunto «viaje» de la app, con cada motor tocando en vivo (`Motor`)."""
        c = copy.deepcopy(cfg)
        c["musica"].update(tonica="F", escala=P["escala"], conjunto="viaje", viaje=P["viaje"], viaje_cada=P["cada"], viaje_pads=P["pads"],
                           voces=P["voces"], viaje_cromatico=bool(P.get("cromatico")))
        res = {}
        for k, r in recs.items():
            aj = obra.ajustes_de("bajo" if k == "bajo" else "sec", r, k)
            aj.pop("gate", None)
            res[k] = estudio.capturar(estudio.de_fabrica(c, k), k, C, None, dict(aj, seed=r["seed"]))["notas"]
        return res

    # --- El viaje: cada preset con sus voces. La captura de la app descarta el primer compás.
    mal, total, iguales = [], 0, 0
    for P in conjunto.PRESETS:
        recs = {k: R("sec", e, seed=s, control={"gestos": 0}) for k, e, s in (("sec0", "arpegio3", "V1"), ("sec1", "rolling", "V2"))}
        x = app(P, recs, 8)
        y = pantalla(recs, {"modo": "viaje", "viaje": P["viaje"], "cada": P["cada"], "forma": P["pads"], "voces": P["voces"], "cromatico": bool(P.get("cromatico")), "junto": True}, C=9, esc=P["escala"])
        for k in recs:
            alreves = conjunto.leer_voces(P["voces"])[int(k[3:])].contrario      # al revés, sus saltos de octava quedan en su registro
            f = (lambda n: n % 12) if alreves else (lambda n: n)
            a, b = {(t + COMPAS, f(n)) for t, n, *_ in x[k]}, {(t, f(n)) for t, n, *_ in y[k] if t >= COMPAS}
            total += len(a)
            iguales += len(a & b)
            if len(a & b) < .97 * len(a):
                mal.append((P["nombre"], k, P["voces"], f"{len(a & b)}/{len(a)}"))
    revisa(f"los {len(conjunto.PRESETS)} viajes, con sus voces, tocan lo mismo que la app ({iguales / total:.1%} de las notas)", not mal, mal)

    # --- La Tónica
    recs = {"sec0": R("sec", "clasico", seed="S1", control={"figura": "pedal"}), "bajo": R("bajo", "rolling", seed="B1", control={"remates": False}),
            "pads": R("pads", "", seed="P1", control={"variacion": 0, "suspensiones": 0})}

    def ton(notas, cada, C, **k):
        return {"id": "t", "k": "ton", "on": True, "a": 0, "b": C * 16, "d": {"notas": notas, "cada": cada, "fase": 0, "modo": "cambia", "acordes": True, "anuncia": False, **k}}
    corta = lambda ns, a, b: [(t - a * COMPAS, n % 12) for t, n, *_ in ns if a * COMPAS <= t < b * COMPAS]   # noqa: E731
    suena = lambda ns, c: {n % 12 for t, n, v, d in ns if t < (c + 1) * COMPAS - 6 and t + d > c * COMPAS + 6}   # noqa: E731
    mal = []
    for prog, cada in (("i_bII", 4), ("i_iv_bVI_bIII", 2)):
        arm = {"modo": "progresion", "progresion": prog, "cada": cada, "junto": True}
        x = pantalla(recs, arm, [ton([0, -2], 8, 16, puente=False)], C=16)
        y = pantalla(recs, arm, C=16, ton="D#")
        for k in ("sec0", "bajo"):
            if corta(x[k], 8, 15) != corta(y[k], 0, 7) and corta(x[k], 8, 15) != corta(y[k], 8, 15):
                mal.append((prog, k, corta(x[k], 8, 9), corta(y[k], 0, 1)))
    revisa("la Tónica cambia de verdad: suena lo mismo que con la nota del tema cambiada, desde la i", not mal, mal)
    mal, F = [], N.index("F")
    camino = [0, -2, -5, 3]
    for prog, cada in (("i_bII", 4), ("i_bII", 2), ("i_iv_bVI_bIII", 4), ("i_bVI_bVII", 8)):
        for tc in (2, 4, 8):
            x = pantalla(recs, {"modo": "progresion", "progresion": prog, "cada": cada, "junto": True}, [ton(camino, tc, 16)], C=16)
            for c in range(0, 16, tc):
                t = (F + camino[c // tc % 4]) % 12
                bajo = Counter(n % 12 for z, n, *_ in x["bajo"] if z // COMPAS == c).most_common(1)[0][0]
                if bajo != t or t not in suena(x["pads"], c) or not suena(x["pads"], c) <= {(t + i) % 12 for i in (0, 1, 3, 5, 7, 8, 10)}:
                    mal.append((prog, cada, tc, c, N[t], N[bajo], [N[i] for i in suena(x["pads"], c)]))
    revisa("al llegar a cada tónica el bajo toca la tónica nueva y el pad está en su tonalidad, con cualquier progresión", not mal, mal[:4])
    x = pantalla(recs, {"modo": "progresion", "progresion": "i_bII", "cada": 4, "junto": True}, [ton([0, -2], 4, 8)], C=8)
    frigio = lambda t: {(t + i) % 12 for i in (0, 1, 3, 5, 7, 8, 10)}   # noqa: E731
    b = Counter(n % 12 for z, n, *_ in x["bajo"] if z // COMPAS == 3).most_common(1)[0][0]
    revisa("el acorde puente: el compás antes suena un acorde de la tonalidad nueva que no es su i", b in frigio(F - 2) and b != (F - 2) % 12, N[b])

    # --- Las progresiones
    arm = {"modo": "progresion", "progresion": "i_bVI_bVII", "cada": 2, "junto": True}
    x, y = pantalla(recs, arm), pantalla(recs, {**arm, "suelta": True})
    quieta = lambda s: [n for n in s["sec0"] if n[0] < COMPAS]   # noqa: E731
    revisa("sobre la i el riff queda tal cual", quieta(x) == quieta(y))
    revisa("fuera de la i se apoya en el acorde, con el mismo ritmo", x["sec0"] != y["sec0"] and [n[0] for n in x["sec0"]] == [n[0] for n in y["sec0"]])
    esc = estudio._ton("F", "frigio")
    en = lambda s: sum(n % 12 in {esc.nota(48 + 5, [0, 5, 6][t // 192 % 3] + k, "escala") % 12 for k in (0, 2, 4)} for t, n, *_ in s["sec0"] if t % 24 == 0 and t % COMPAS < 72)   # noqa: E731
    revisa("sus tiempos fuertes son notas del acorde", en(x) >= en(y) and en(x) >= .95 * sum(t % 24 == 0 and t % COMPAS < 72 for t, *_ in x["sec0"]), (en(x), en(y)))
    revisa("todo queda en la escala", {n % 12 for n in (z[1] for k in ("sec0", "bajo") for z in x[k])} <= frigio(F))
    ed = {"mia": {"t": 2 * COMPAS, "n": 54, "v": 101, "d": 6}, "mia2": {"t": 2 * COMPAS + 24, "n": 60, "v": 102, "d": 6}}
    x, y = pantalla(recs, arm, ed=ed), pantalla(recs, {**arm, "suelta": True}, ed=ed)
    mias = lambda s: [n[:2] for n in s["sec0"] if n[2] in (101, 102)]   # noqa: E731
    revisa("lo escrito a mano no se corrige", mias(x) == mias(y) and len(mias(x)) >= 2, (mias(x), mias(y)))
    print("Todo bien" if not fallas else f"{len(fallas)} fallas")
    return len(fallas)


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
