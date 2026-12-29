"""Lo que cambia con el tiempo, en la pantalla igual que en la app: mutación, vida de la frase, respuestas, turnos, Déjà vu,
evolución del bajo y los filtros propios de los motores. La pantalla genera un patrón corto y lo repite; la app no para.

    python3 -m pruebas.evolucion_app
"""
import copy
import shutil
import tempfile
from pathlib import Path

from goa import estudio, obra
from goa.config import cargar

COMPAS = 96
ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
shutil.copy(str(Path(__file__).resolve().parent.parent / "config.ejemplo.toml"), ruta)
cfg = cargar(ruta)
base = obra.con_kit(estudio.validar(estudio.nuevo(cfg)), cfg)
fallas = []


def ok(que, bien, extra=""):
    print(("  ok  " if bien else " FALLA") + f" {que}" + (f" · {extra}" if extra else ""))
    if not bien:
        fallas.append(que)


def compila(recs, C=32, rel=None, escenas=1, secs=None):
    b = copy.deepcopy(base)
    s = {k: {"r": r, "tm": [], **((secs or {}).get(k) or {})} for k, r in recs.items()}
    es = [{"id": f"e{i}", "nombre": "A", "compases": C, "q": {k: k for k in s} if i == 0 else {}, "bl": [], **({"rel": rel} if rel else {})} for i in range(escenas)]
    o = obra.validar({"casa": {"tonica": b["tema"]["tonica"], "escala": obra.escala_base(b["tema"]["escala"])},
                      "arm": {"modo": "progresion", "acordes": "0", "cada": 4, "junto": True}, "escenas": es, "secs": s}, b["pistas"])
    return estudio.validar(obra.compilar(o, b, cfg, None)[0])


def notas(a, k):
    return sorted(tuple(n[:4]) for c in a["clips"].values() if c["motor"] == k for n in c["notas"])


def auto(a, k, cc=None):
    p = next(p for p in a["pistas"] if p["id"] == k)
    return (p.get("auto") or {}).get(str(cc if cc is not None else obra.cc_filtro(p)[0])) or []


def app(k, r, C=32):
    tipo = "bajo" if k == "bajo" else "sec"
    aj = obra.ajustes_de(tipo, r, k)
    aj.pop("gate", None)
    aj["seed"] = r["seed"]
    if k == "bajo":
        aj["conversa"] = 0.0
    casa = {"tonica": base["tema"]["tonica"], "escala": obra.escala_base(base["tema"]["escala"]), "guia": "solo", "modo": "progresion", "desde": 0, "compases": 256}
    return estudio.capturar(estudio.de_fabrica(cfg, k), k, C, None, aj, casa, 0, True)


def valor_en(curva, t, lineal=False):
    v = curva[0][1]
    for i, (x, y) in enumerate(curva):
        if x > t:
            if lineal:
                x0, y0 = curva[i - 1]
                return y0 + (y - y0) * (t - x0) / (x - x0)
            break
        v = y
    return v


def main():
    R = obra.receta_nueva
    print("Lo que cambia con el tiempo: escena de 32 con patrón corto contra la app sin parar")
    casos = [("sec0", e, ex, ct) for e, ex in (("clasico", {"figura": "pedal"}), ("rolling", {}), ("galope", {}), ("euclidiano", {})) for ct in (
        {"mutacion": .5}, {"mutacion_ritmo": .5, "mutar_cada": 4}, {"gestos": 1}, {"respuesta_par": 1}, {"turno": "pares"}, {"turno": "remate"}, {"dejavu": True}) if (e, ct) != ("euclidiano", {"gestos": 1})]
    casos += [("bajo", e, {}, ct) for e in ("rolling", "offbeat", "galope") for ct in ({"evolucion": 1}, {"evolucion": .5, "mutar_cada": 2}, {"dejavu": True})]
    casos += [("bajo", "zenon", {}, {"zenon": .7, "remate_final": False})]
    for k, e, ex, ct in casos:
        malas, cambian = [], 0
        for seed in ("S1", "S2"):
            r = R("bajo" if k == "bajo" else "sec", e, seed=seed, control={**({"remates": False} if k == "bajo" else {}), **ex, **ct})
            viva = sorted(tuple(n) for n in app(k, r)["notas"])
            quieta = notas(compila({k: {**r, "comp": 8, "control": {**r["control"], **{c: 0 if c != "turno" else "" for c in ct if c != "mutar_cada"}}}}), k)
            tal = notas(compila({k: {**r, "comp": 8}}), k)
            cambian += tal != quieta
            # Solo el largo de una nota que cruza de una vuelta a la otra puede variar: el clip la corta ahí.
            distintas = set(tal) ^ set(viva)
            if {x[:3] for x in tal} != {x[:3] for x in viva} or any((t + d) % (8 * COMPAS) and t % (8 * COMPAS) < 8 * COMPAS - 24 for t, _, _, d in distintas):
                malas.append((seed, sorted(distintas)[:6], len(viva)))
            corto = notas(compila({k: {**r, "comp": 2}}), k)
            if not (set(ct) & {"turno", "respuesta_par", "zenon"}) and len({tuple((t % 192, n) for t, n, *_ in corto if t // 192 == v) for v in range(16)}) < 2 and cambian:
                malas.append((seed, "con 2 compases no cambia"))
        ok(f"{k} {e} {ct}", not malas and (cambian or e == "rolling" and k == "bajo"), "" if not malas else str(malas))

    print("Sin nada que cambie, el patrón se repite igual")
    r = R("sec", "rolling", seed="S1", comp=2, control={"gestos": 0})
    n = notas(compila({"sec0": r}), "sec0")
    ok("patrón de 2, sin vida de la frase", len({tuple((t % 192, x) for t, x, *_ in n if t // 192 == v) for v in range(16)}) == 1)

    print("Los filtros de los motores")
    for nom, k, r in (("Lead 90s", "sec0", R("sec", "psytrance", seed="S1", comp=0, control={"figura": "melodia", "lead_tipo": "noventa"})), ("Lead Psy", "sec0", R("sec", "psytrance", seed="S1", comp=0, control={"figura": "melodia", "lead_tipo": "psy"})),
                      ("Gemini", "sec0", R("sec", "psygoa", seed="S1", comp=0)),
                      ("bajo «sube»", "bajo", R("bajo", "rolling", seed="S1", control={"filtro": True, "filtro_ciclo": 32, "filtro_nota": 0})),
                      ("bajo «ola»", "bajo", R("bajo", "offbeat", seed="S1", comp=2, control={"filtro": True, "filtro_ciclo": 16, "filtro_forma": "ola", "filtro_nota": 0}))):
        viva, tal = app(k, r).get("filtro") or [], auto(compila({k: r}), k)
        if not viva:
            ok(nom, not tal, "la app no lo mueve")
            continue
        peor = max(abs(valor_en(viva, t) - valor_en(tal, t, True)) for t in range(0, 32 * COMPAS - 6, 6)) if tal else 127
        ok(nom, peor <= 8, f"{len(viva)} movimientos, de {min(v for _, v in viva)} a {max(v for _, v in viva)}, a lo más {peor:.0f} de diferencia")
    lead = R("sec", "psytrance", seed="S1", comp=0, control={"figura": "melodia", "lead_tipo": "noventa"})
    ok("«Abre el filtro» en No", not auto(compila({"sec0": {**lead, "control": {**lead["control"], "lead90_filtro": False}}}), "sec0"))
    ok("manda el filtro que pones en la escena", {v for _, v in auto(compila({"sec0": {**lead, "filtro": 50}}), "sec0")} == {50})
    p = next(p for p in base["pistas"] if p["id"] == "sec0")
    cc = obra.cc_filtro(p)[0]
    ok("manda la curva dibujada", {v for _, v in auto(compila({"sec0": lead}, secs={"sec0": {"cu": {str(cc): [[0, 33], [96, 33]]}}}), "sec0")} == {33})
    a = compila({"sec0": lead}, C=16, escenas=2)
    ok("al terminar su escena vuelve al reposo", valor_en(auto(a, "sec0"), 17 * COMPAS) == obra.REPOSO)

    b = estudio.validar(copy.deepcopy(base))
    tr = {"receta": "rise_largo", "seed": 3, "filtro": {"on": True, "pista": "sec0", "cc": cc, "forma": "sube", "final": 127}}
    esc = [{"id": i, "nombre": i, "compases": 16, "q": {"sec0": "sec0"}, "bl": [{"id": "x", "k": "tr", "on": True, "a": 192, "b": 256, "d": tr}] if i == "a" else []} for i in "ab"]
    o = obra.validar({"casa": {"tonica": "F", "escala": "frigio"}, "arm": {"modo": "progresion", "acordes": "0", "cada": 4}, "escenas": esc,
                      "secs": {"sec0": {"r": R("sec", "psytrance", seed="S1", comp=16, control={"figura": "melodia", "lead_tipo": "psy"}), "tm": []}}}, b["pistas"])
    a = estudio.validar(obra.compilar(o, b, cfg, None)[0])
    e = estudio.Estudio(None)
    e.cfg, e.arreglo = cfg, a
    e.compilar()
    ok("en el barrido de una transición la curva espera", not [t for t, xs in e.autos.items() if 12 * COMPAS <= t < 16 * COMPAS for x in xs if (x[0], x[1]) == ("sec0", cc)])
    en_el_uno = [m[4] for m in e.mensajes.get(16 * COMPAS, []) if (m[0], m[1], m[2], m[3]) == (p["salida"], "control_change", p["canal"] - 1, cc)]
    ok("y en el uno sigue donde va", en_el_uno == [valor_en(auto(a, "sec0"), 16 * COMPAS)], en_el_uno)

    print("Con Relación prendida")
    e = {"mutacion": .8, "mutar_cada": 4, "figura": "pedal"}
    rec = {"sec0": R("sec", "clasico", seed="S1", comp=4, control=e), "sec1": R("sec", "rolling", seed="S2", comp=4)}
    a = compila(rec, rel={"estilo": "goa", "seed": "7", "densidad": .7, "registro": "separado", "roles": {}, "ajustes": {}})
    v = [tuple((t % 384, x) for t, x, *_ in notas(a, "sec0") if t // 384 == k) for k in range(8)]
    ok("la mutación sigue", len(set(v)) > 3, f"{len(set(v))} vueltas distintas de 8")
    print("\nTodo bien" if not fallas else f"\n{len(fallas)} fallas")
    return 1 if fallas else 0


if __name__ == "__main__":
    raise SystemExit(main())
