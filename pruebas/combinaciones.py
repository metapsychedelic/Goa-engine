"""Combinaciones seguras y «Bajo y sintes en armonía», sin hardware.

  python3 -m pruebas.combinaciones            desde la carpeta goa-engine
"""

import json
import shutil
import subprocess
import threading
import tempfile

from goa import escalas, estudio, pads
from goa.config import cargar, salidas
from goa.motor import Motor
from goa.web import Contexto

from .app import RAIZ, PuertosFalsos
from .bajo import armar, colgadas, correr, notas_de, ok, solapes_largos

NODE = """const C=require('./goa/web/combinaciones.js');console.log(JSON.stringify({g:C.GRADOS,e:C.ESCALAS,l:C.LISTA,
f:C.LISTA.map((c)=>C.firme(c.escala,c.progresion)),b:C.LISTA.map((c)=>C.bloque(c)),p:C.LISTA.map((c)=>C.puesta(C.bloque(c))===c.clave),
t:C.firme('frigio','i_v')}))"""


def choques(eventos, bajo, sinte, desde, hasta):
    """Parte del tiempo en que bajo y sinte suenan a medio tono o en tritono, y las notas del bajo."""
    g, ns = {bajo: {}, sinte: {}}, []
    for t, xs in sorted(eventos.items()):
        for sal, ch, n, _v, d in xs:
            if (sal, ch) in g and desde <= t < hasta:
                if (sal, ch) == bajo:
                    ns.append((t, n))
                for k in range(t, t + d):
                    g[sal, ch][k] = n
    a, b = g[bajo], g[sinte]
    juntos = [k for k in a if k in b]
    return sum((b[k] - a[k]) % 12 in (1, 6, 11) for k in juntos) / max(1, len(juntos)), ns


if __name__ == "__main__":
    todo = True
    print("La lista")
    d = json.loads(subprocess.run(["node", "-e", NODE], cwd=RAIZ, capture_output=True, text=True, check=True).stdout)
    todo &= ok(d["g"] == {k: list(v) for k, v in pads.PROGRESIONES.items() if k != "aleatoria"} and d["e"] == {k: list(v) for k, v in escalas.ESCALAS.items()},
               "los grados y las escalas son los mismos del motor")
    todo &= ok(all(d["f"]) and all(d["p"]) and not d["t"], f"las {len(d['l'])} combinaciones son firmes; i–v en frigio sale tensa")

    ruta = tempfile.mkdtemp() + "/config.toml"
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    cfg = cargar(ruta)
    e = Contexto(Motor(cfg, lambda *a: None), PuertosFalsos(salidas(cfg)), threading.RLock(), ruta, cfg).estudio
    a = estudio.tema_nuevo(cfg, "x", "D", "frigio", 142, partes=1, compases=16)
    todo &= ok(all(b["junto"] for b in a["armonia"]), "un tema nuevo parte con el bajo y los sintes juntos")
    viejo = estudio.validar(dict(a, armonia=[{k: v for k, v in b.items() if k != "junto"} for b in a["armonia"]]))
    todo &= ok(not any(b["junto"] for b in viejo["armonia"]), "un tema de antes queda apagado")
    pistas = {p["id"]: p for p in a["pistas"]}
    canal = {k: (pistas[k]["salida"], pistas[k]["canal"] - 1) for k in ("bajo", "sec0")}
    todo &= ok(canal["bajo"] != canal["sec0"], "bajo y sinte por canales distintos")

    def sonar(bloque, bajo, sinte, junto, ctx_sinte=None, escucha=False):
        b = {"desde": 0, "compases": 16, "tonica": "D", **bloque, "junto": junto}
        pura = {"tonica": "D", "escala": b["escala"], "tono": 0, "raices": [0] * 8, "pura": True}
        sigue = {"tonica": "D", "escala": b["escala"], "tono": 0, "raices": [0], "cerca": True}
        ctx_s = pura if ctx_sinte == "pura" else sigue
        t = dict(a, armonia=[b], clips={}, regiones=[])
        if not escucha:
            t["clips"] = {"b": {"compases": 8, "notas": bajo, "contexto": pura, "motor": "bajo"}, "s": {"compases": 8, "notas": sinte, "contexto": ctx_s, "motor": "sec0"}}
            t["regiones"] = [{"id": "rb", "pista": "bajo", "clip": "b", "desde": 0, "pasos": 256, "sigue": True}, {"id": "rs", "pista": "sec0", "clip": "s", "desde": 0, "pasos": 256, "sigue": True}]
            e.poner(estudio.validar(t))
            return e.eventos
        esc = {"pista": "bajo", "notas": bajo, "contexto": pura, "compases": 8, "desde": 0, "pasos": 256, "loop": True, "solo": True, "limpio": True,
               "junto": [{"pista": "sec0", "notas": sinte, "contexto": ctx_s}]}
        return e.compilar_aparte(estudio.validar(t), esc).eventos

    print("\nCada combinación, con bajos y sintes generados")
    fin, peor, memo = 16 * 96, {}, {}
    for c, blo in zip(d["l"], d["b"]):
        antes, con, octava = [], [], 0
        for k, (bj, est, fig) in enumerate((("goa90", "clasico", {"figura": "pedal"}), ("goa90_var", "arpegio3", {}),
                                            ("rolling", "psytrance", {"figura": "melodia", "lead_tipo": "noventa", "lead90_largo": 16}))):
            arm = {"tonica": "D", "escala": c["escala"]}
            memo.setdefault((c["escala"], k), (None, None))
            nb = memo[c["escala"], k][0] or estudio.capturar(cfg, "bajo", 8, ajustes={"estilo": bj, "seed": f"B{k}"}, armonia=arm, pura=True)["notas"]
            ns = memo[c["escala"], k][1] or estudio.capturar(cfg, "sec0", 8, ajustes=dict(fig, estilo=est, seed=f"S{k}", posicion="todos", densidad=1.0), armonia=arm, pura=True)["notas"]
            memo[c["escala"], k] = (nb, ns)
            x0, n0 = choques(sonar(blo, nb, ns, False), canal["bajo"], canal["sec0"], 0, fin)
            x1, n1 = choques(sonar(blo, nb, ns, True), canal["bajo"], canal["sec0"], 0, fin)
            esc, _ = choques(sonar(blo, nb, ns, True, escucha=True), canal["bajo"], canal["sec0"], 0, fin)
            todo &= abs(esc - x1) < 1e-9 and [t for t, _ in n0] == [t for t, _ in n1]
            antes.append(x0)
            con.append(x1)
            octava = max(octava, max(n for _, n in n1) - max(n for _, n in n0), min(n for _, n in n0) - min(n for _, n in n1))
        m0, m1 = sum(antes) / 3, sum(con) / 3
        g = c["caracter"]
        peor[g] = max(peor.get(g, 0), m1)
        todo &= ok(m1 <= max(m0, 0.05) and octava <= 6 and m1 <= (0.2 if g.startswith("Exótico") else 0.1), f"{c['nombre']:<14} choques {100 * m0:4.0f} % → {100 * m1:3.0f} %, mismo ritmo, sin saltos de octava ({octava} semitonos)")
    print("      lo que más choca por carácter:", {g: f"{100 * x:.0f} %" for g, x in peor.items()})

    print("\nJuntos o ninguno")
    goa = d["b"][0]
    largo = lambda n: [[k * 96, n, 100, 90] for k in range(8)]  # noqa: E731
    alturas = lambda ev: [n % 12 for _, n in choques(ev, canal["bajo"], canal["sec0"], 0, fin)[1]]  # noqa: E731
    todo &= ok(alturas(sonar(goa, largo(38), largo(62), True)) == ([2] * 4 + [3] * 4) * 2, "si el sinte sigue los acordes, el bajo también (Re, Mi♭)")
    todo &= ok(set(alturas(sonar(goa, largo(38), largo(62), True, "pura"))) == {2}, "si el sinte se queda en la tónica, el bajo se queda con él")
    todo &= ok(set(alturas(sonar(dict(goa, guia="solo"), largo(38), largo(62), True))) == {2}, "con «Solo el pad», ninguno se mueve")
    todo &= ok(set(alturas(sonar(goa, largo(38), largo(62), False))) == {2}, "apagado: como antes")
    t = estudio.validar(dict(a, armonia=[dict(goa, desde=0, compases=16, tonica="D")], clips={"b": {"compases": 1, "notas": [[0, 39, 100, 90]], "motor": "bajo"},
        "s": {"compases": 1, "notas": [[0, 62, 100, 90]], "contexto": {"tonica": "D", "escala": "frigio", "tono": 0, "raices": [0], "cerca": True}, "motor": "sec0"}},
        regiones=[{"id": "rb", "pista": "bajo", "clip": "b", "desde": 0, "pasos": 256, "sigue": True}, {"id": "rs", "pista": "sec0", "clip": "s", "desde": 0, "pasos": 256, "sigue": True}]))
    e.poner(t)
    todo &= ok(set(alturas(e.eventos)) == {3}, "un bajo escrito a mano no se toca, aunque choque")

    print("\nLa app en vivo")
    for estilo in ("goa90_var", "rolling", "goa90_capas"):
        res = []
        for x in (False, True):
            c = armar("goa", estilo=estilo, en_armonia=x, movimiento=0.6)
            c["secuencia"][0].update(activa=True, salida="LEAD", disparo=2, estilo="arpegio3", arpegio="variado", posicion="todos", seed="AD11")
            s, _ = correr(c, compases=16)
            res.append((s, notas_de(s)))
        todo &= ok(not colgadas(res[1][0]) and not solapes_largos(res[1][0]) and [t for t, _ in res[0][1]] == [t for t, _ in res[1][1]] and res[0][1] != res[1][1],
                   f"{estilo}: mismo ritmo, solo cambian las notas que chocan")
    print("\nTodo bien" if todo else "\nHay errores")
    raise SystemExit(0 if todo else 1)
