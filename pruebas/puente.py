"""Puente entre escenas: medidor de salto y las capas voces, densidad y pivote de las transiciones.

  python3 -m pruebas.puente            desde la carpeta goa-engine
"""
import os
import sys
import tempfile

os.environ["GOA_ESTUDIO"] = os.path.join(tempfile.mkdtemp(), "estudio.json")

from goa import estudio, puente  # noqa: E402

from .dialogo import ok  # noqa: E402
from .estudio import CFG  # noqa: E402


def tema(trans=None):
    arr = estudio.nuevo(CFG)
    denso = {"nombre": "denso", "compases": 1, "notas": [[t, 48, 100, 6] for t in range(0, 96, 6)]}
    ralo = {"nombre": "ralo", "compases": 1, "notas": [[0, 40, 70, 48]]}
    pad = {"nombre": "pad", "compases": 1, "notas": [[0, 36, 80, 96]]}
    arr["clips"] = {"d": denso, "r": ralo, "p": pad}
    arr["partes"] = [{"nombre": "A", "compases": 4}, {"nombre": "B", "compases": 4}]
    arr["regiones"] = [
        {"id": "r1", "pista": "sec0", "clip": "d", "inicio": 0, "largo": 4},
        {"id": "r2", "pista": "sec0", "clip": "r", "inicio": 4, "largo": 4},
        {"id": "r3", "pista": "pads", "clip": "p", "inicio": 0, "largo": 8},
        {"id": "r4", "pista": "sec1", "clip": "d", "inicio": 0, "largo": 4}]
    arr["transiciones"] = trans or []
    return estudio.validar(arr)


def trans(**extra):
    base = {"id": "x1", "desde": 48, "hasta": 64, "receta": "respiro", "seed": 5, "hueco": [],
            "bateria": {"on": False}, "fx": {"on": False}, "sinte": {"on": False}, "filtro": {"on": False}}
    base.update(extra)
    return base


def notas(arr, pista):
    p = next(x for x in arr["pistas"] if x["id"] == pista)
    e = estudio.Estudio(arr)
    return sorted((t, n, v, d) for t, xs in e.eventos.items() for (s, c, n, v, d) in xs if (s, c) == (p["salida"], p["canal"] - 1))


if __name__ == "__main__":
    todo = True
    print("Medidor de salto")
    m = puente.medir(tema(), 48, 64)
    todo &= ok(m["densidad"]["antes"] > m["densidad"]["despues"] and m["densidad"]["razon"] < 0.55, f"de denso a ralo: densidad {m['densidad']}")
    todo &= ok(m["salto"] > 0 and m["nivel"] in ("suave", "medio", "duro"), f"salto {m['salto']} ({m['nivel']})")
    todo &= ok(any(s["capa"] == "densidad" for s in m["sugerencias"]), "sugiere acercar la densidad")
    todo &= ok("sec0" in m["sale"], f"sugiere que salga la voz que más tocaba ({m['sale']})")
    plano = tema()
    plano["regiones"] = [{"id": "r1", "pista": "sec0", "clip": "d", "inicio": 0, "largo": 8}]
    igual = puente.medir(estudio.validar(plano), 16, 32)
    todo &= ok(igual["nivel"] == "suave" and igual["densidad"]["razon"] == 1, "dos tramos iguales: salto suave")

    print("Capas del puente")
    base = notas(tema(), "sec0")
    todo &= ok(len([x for x in base if 48 * 6 <= x[0] < 64 * 6]) == 16, "sin transición la zona tiene sus 16 notas")
    d = notas(tema([trans(densidad={"on": True, "pista": "sec0", "objetivo": 20})]), "sec0")
    zona = [x for x in d if 48 * 6 <= x[0] < 64 * 6]
    todo &= ok(len(zona) < 16 and any(x[0] % 96 == 0 for x in zona), f"la densidad baja en la zona ({len(zona)} de 16) y deja el primer tiempo")
    d2 = notas(tema([trans(densidad={"on": True, "pista": "sec0", "objetivo": 20})]), "sec0")
    todo &= ok(d == d2, "misma seed, mismo resultado")
    v = notas(tema([trans(voces={"on": True, "sale": ["sec0"], "entra": ["sec0"], "entra_compases": 2})]), "sec0")
    zv = [x for x in v if 48 * 6 <= x[0] < 64 * 6]
    todo &= ok(zv[-1][2] < zv[0][2] <= 100, f"la voz que sale baja su fuerza ({zv[0][2]} → {zv[-1][2]})")
    h = notas(tema([trans(receta="corte_seco", hueco=["sec1", "pads"], voces={"on": True, "puente": "pads"})]), "pads")
    todo &= ok(any(48 * 6 <= x[0] < 64 * 6 for x in h), "la voz puente sigue sonando aunque el hueco calle a las demás")
    h2 = notas(tema([trans(receta="corte_seco", hueco=["sec1", "pads"], voces={"on": True, "puente": "pads"})]), "sec1")
    todo &= ok(not any(48 * 6 <= x[0] < 64 * 6 for x in h2), "las otras pistas del hueco callan")
    pv = notas(tema([trans(pivote={"on": True, "pista": "bajo", "de": "b"})]), "bajo")
    todo &= ok(len(pv) == 1 and pv[0][0] == 3 * 96, f"el pivote cae en el último compás de la zona ({pv})")

    print("Candados")
    a = notas(tema([trans(seed=1, densidad={"on": True, "pista": "sec0", "objetivo": 20}, candados=["densidad"], semillas={"densidad": 7})]), "sec0")
    b = notas(tema([trans(seed=999, densidad={"on": True, "pista": "sec0", "objetivo": 20}, candados=["densidad"], semillas={"densidad": 7})]), "sec0")
    todo &= ok(a == b, "con el candado, otra seed de la transición no cambia esa capa")
    c = notas(tema([trans(seed=1, densidad={"on": True, "pista": "sec0", "objetivo": 20})]), "sec0")
    e = notas(tema([trans(seed=999, densidad={"on": True, "pista": "sec0", "objetivo": 20})]), "sec0")
    todo &= ok(c != e, "sin candado, la seed sí la cambia")
    sucio = tema([trans(voces={"on": True, "sale": ["fantasma", "sec0"], "puente": "nada"}, candados=["x", "densidad"])])["transiciones"][0]
    todo &= ok(sucio["voces"]["sale"] == ["sec0"] and sucio["voces"]["puente"] == "" and sucio["candados"] == ["densidad"], "los datos raros se limpian")
    sys.exit(0 if todo else 1)
