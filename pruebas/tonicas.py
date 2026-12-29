"""Los recorridos de tónica probados («Recorridos que calzan»): parentesco, llegada y roce, con bajos y sintes generados.

  python3 -m pruebas.tonicas
"""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from goa import armonia, estudio, obra
from goa.config import cargar

from .app import RAIZ

N, COMPAS = estudio.NOTAS, 96
NODE = "const C=require('./goa/web/combinaciones.js');console.log(JSON.stringify(C.TONICAS.map((c)=>({c,t:C.tonica(c),a:C.armoniaDe(c),p:C.tonicaPuesta(C.tonica(c),C.armoniaDe(c)),f:!c.progresion||(c.escalas||[c.escala]).every((e)=>C.firme(e,c.progresion))}))))"
PARES = (("rolling", "clasico", {"figura": "pedal"}), ("rolling", "arpegio3", {}), ("offbeat", "psytrance", {"figura": "riff"}),
         ("goa90", "arpegio3", {}), ("galope", "psytrance", {"figura": "octavas"}), ("goa90_var", "clasico", {"figura": "ciclo"}))


def main():
    fallas = []

    def revisa(nombre, ok, detalle=""):
        print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:400]}"), flush=True)
        if not ok:
            fallas.append(nombre)

    lista = json.loads(subprocess.run(["node", "-e", NODE], cwd=RAIZ, capture_output=True, text=True, check=True).stdout)
    revisa(f"los {len(lista)} son firmes, sin nombres repetidos y el menú los reconoce al ponerlos",
           all(x["f"] and x["p"] == x["c"]["clave"] for x in lista) and len({x["c"]["nombre"] for x in lista}) == len(lista), [x["c"]["clave"] for x in lista if not x["f"] or x["p"] != x["c"]["clave"]])
    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    cfg = cargar(ruta)
    base = obra.con_kit(estudio.validar(estudio.nuevo(cfg)), cfg)

    def suena(x, par, k, ton, quieta=""):
        """`quieta`: la misma música y la misma armonía, sin el recorrido. El ♭2 de un riff ya roza en casa: se mide lo que agrega."""
        c = x["c"]
        C = len(c["notas"]) * c["cada"]
        b = copy.deepcopy(base)
        b["tema"].update(tonica=ton, escala="frigio")
        b = estudio.validar(b)
        secs = {"bajo": {"r": obra.receta_nueva("bajo", par[0], seed=f"B{k}"), "tm": []}, "sec0": {"r": obra.receta_nueva("sec", par[1], seed=f"S{k}", control=par[2]), "tm": []},
                "pads": {"r": obra.receta_nueva("pads", "", seed="P", control={"variacion": 0, "suspensiones": 0}), "tm": []}}
        bl = [{"id": "a", "k": "arm", "on": True, "a": 0, "b": C * 16, "d": {**x["a"], "escala": quieta or x["a"]["escala"]}}, {"id": "t", "k": "ton", "on": True, "a": 0, "b": C * 16, "d": x["t"]}][:1 if quieta else 2]
        o = {"casa": {"tonica": ton, "escala": "frigio"}, "arm": {"modo": "progresion", "progresion": "i_bII", "cada": 4, "junto": True}, "secs": secs,
             "escenas": [{"id": "e", "nombre": "E", "compases": C, "q": {s: s for s in secs}, "bl": bl}]}
        a, _ = obra.compilar(obra.validar(o, b["pistas"]), b, cfg, None)
        e = estudio.Estudio(None)
        e.cfg, e.arreglo = cfg, estudio.validar(a)
        e.compilar()
        return C, obra.lo_que_suena(e, e.arreglo["obra"], obra.filas_de(e.arreglo["pistas"]), e.arreglo["pistas"])["e"]

    def roce(a, b):
        """Parte del tiempo que suenan juntos a medio tono o en tritono (como pruebas/combinaciones.py)."""
        g = [{}, {}]
        for m, ns in zip(g, (a, b)):
            for t, n, _v, d in ns:
                for k in range(t, t + d):
                    m[k] = n
        j = [k for k in g[0] if k in g[1]]
        return sum((g[1][k] - g[0][k]) % 12 in (1, 6, 11) for k in j) / max(1, len(j))

    for x in lista:
        c, filo = x["c"], x["c"]["caracter"].startswith("Con filo")
        escs = c.get("escalas") or [c["escala"]] * len(c["notas"])
        casas = list(zip(c["notas"], escs))
        vuelta = list(zip(casas, casas[1:] + casas[:1]))
        tono = lambda s: estudio._ton(N[(5 + s[0]) % 12], s[1])   # noqa: E731
        comunes = min(armonia.parentesco(tono(a), tono(b)) for a, b in vuelta if a != b)
        rs, casa, mal, grave = [], [], [], 127
        for k, par in enumerate(PARES):
            ton = ("F", "C", "A#", "E", "G", "F#")[k]
            C, s = suena(x, par, k, ton)
            rs.append(roce(s["bajo"], s["sec0"]))
            qs = {z: suena(x, par, k, ton, z)[1] for z in set(escs)}      # cada tónica contra su propia escala, quieta en casa
            casa.append(sum(roce(qs[z]["bajo"], qs[z]["sec0"]) for z in escs) / len(escs))
            if c["caracter"] == "Oscuro y misterioso":      # cada tónica más grave suena más grave, en la secuencia y en el pad
                med = lambda f, b: (lambda y: y[len(y) // 2])(sorted(n[1] for n in s[f] if n[0] < (b + 1) * COMPAS - 12 and n[0] + n[3] > b * COMPAS + 6))   # noqa: E731
                for f in ("sec0", "pads"):
                    m_ = [med(f, b) for b in range(0, C, c["cada"])]
                    mal += [(f, i + 1, "no baja", m_) for i in range(1, len(m_)) if (m_[i] < m_[i - 1]) != (c["notas"][i] < c["notas"][i - 1])]
            grave = min(grave, min(n[1] for n in s["bajo"]))
            for b in range(0, C, c["cada"]):
                t = (N.index(ton) + c["notas"][b // c["cada"]]) % 12
                escala = {(t + i) % 12 for i in estudio._escalas()[escs[b // c["cada"]]]}
                en = lambda f: [n for n in s[f] if b * COMPAS <= n[0] < (b + 1) * COMPAS]   # noqa: E731
                if Counter(n[1] % 12 for n in en("bajo")).most_common(1)[0][0] != t:
                    mal.append((par[0], b + 1, "el bajo no llega a la tónica"))
                for f in ("bajo", "sec0", "pads"):
                    suyas = {n[1] % 12 for n in s[f] if (n[0] < b * COMPAS + 84 and n[0] + n[3] > b * COMPAS + 6)}
                    if not suyas <= escala:
                        mal.append((f, b + 1, "no cambia en el uno", [N[i] for i in suyas - escala]))
        m, m0 = sum(rs) / len(rs), sum(casa) / len(casa)
        mas = max(a - b for a, b in zip(rs, casa))
        revisa(f"{c['nombre']:<13} {' '.join(dict.fromkeys(escs))[:34]:<34} {' '.join(f'{n:+d}' if n else '0' for n in c['notas']):<11} cada {c['cada']}: comparten {comunes} de 7, roce {m:3.0%} (quieta en casa {m0:3.0%}; el par que más sube {mas:+.0%}), bajo desde {grave}",
               not mal and grave >= 28 and m <= m0 + .02 and mas <= .06 and (filo or comunes >= (6 if c.get("escalas") else 5 if c["escala"] in ("frigio", "menor", "dorico") else 4)), (mal[:3], comunes, m, m0, mas))
    print("Todo bien" if not fallas else f"{len(fallas)} fallas")
    return len(fallas)


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
