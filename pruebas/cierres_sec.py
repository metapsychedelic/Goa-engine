"""Remate y resolución de las secuencias, adornos de raga y escala propia, como suenan en «Una pantalla».

  python3 -m pruebas.cierres_sec
"""
import copy
import shutil
import sys
import tempfile
from pathlib import Path

from goa import cierres, estudio, obra
from goa.config import cargar

from .app import RAIZ

FIN = dict(activo=True, seed="F1", frase=4, donde="frase", usada=True)


def main():
    fallas = []

    def revisa(nombre, ok, detalle=""):
        print(("OK    " if ok else "FALLA ") + nombre + ("" if ok else f"  {str(detalle)[:400]}"), flush=True)
        if not ok:
            fallas.append(nombre)

    ruta = str(Path(tempfile.mkdtemp()) / "config.toml")
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    cfg = cargar(ruta)
    base = obra.con_kit(estudio.validar(estudio.nuevo(cfg)), cfg)

    def suena(C=16, comp=0, motivo=0, estilo="clasico", figura="pedal", fin=None, escala="frigio", mensajes=False, **control):
        b = copy.deepcopy(base)
        b["tema"].update(tonica="F", escala=escala)
        for p in b["pistas"]:
            if p["id"] == "sec0":
                p["fin"] = fin
        b = estudio.validar(b)
        r = dict(obra.receta_nueva("sec", estilo, seed="S1", comp=comp, control={**({"figura": figura} if figura else {}), **control}), motivo=motivo)
        o = {"casa": {"tonica": "F", "escala": obra.escala_base(escala)}, "arm": {"progresion": "i_bII", "cada": 4, "junto": True},
             "escenas": [{"id": "a", "nombre": "A", "compases": C, "q": {"sec0": "x"}, "bl": []}], "secs": {"x": {"r": r}}}
        a, _ = obra.compilar(obra.validar(o, b["pistas"]), b, cfg, None)
        e = estudio.Estudio(None)
        e.cfg, e.arreglo = cfg, estudio.validar(a)
        e.compilar()
        s = obra.lo_que_suena(e, e.arreglo["obra"], obra.filas_de(e.arreglo["pistas"]), e.arreglo["pistas"])
        ns = sorted(tuple(n[:4]) for n in s["a"]["sec0"])
        return (ns, e.mensajes) if mensajes else ns

    clases = lambda ns: {(n[1] - 5) % 12 for n in ns}   # noqa: E731
    cambian = lambda x, y, C=16: [c + 1 for c in range(C) if [n for n in x if n[0] // 96 == c] != [n for n in y if n[0] // 96 == c]]   # noqa: E731
    casos = {"16": (16, 16, 0, [4, 8, 12, 16]), "2": (16, 2, 0, [4, 8, 12, 16]), "1": (16, 1, 0, [4, 8, 12, 16]), "8 con motivo 1": (16, 8, 1, [4, 8, 12, 16]), "4 en escena de 14": (14, 4, 0, [4, 8, 12, 14])}
    for nom, (C, comp, mot, espera) in casos.items():
        x = suena(C, comp, mot)
        for k, v in (("cierre", "corrida"), ("fusas", 1), ("operadores", 1)):
            y = cambian(suena(C, comp, mot, **{k: v}), x, C)
            revisa(f"patrón de {nom}: «{k}» va al final de cada frase y antes del cambio", y == espera, y)
    limpio = suena()
    frigio = {0, 1, 3, 5, 7, 8, 10}
    for t in cierres.FIGURAS + ("raga",):
        x = suena(cierre=t)
        revisa(f"remate «{t}»: en la escala y sin tocar el resto de la frase", clases(x) <= frigio and set(cambian(x, limpio)) <= {4, 8, 12, 16} and x != limpio, (clases(x), cambian(x, limpio)))
    finales = lambda ns, c: (max(n for n in ns if n[0] // 96 == c - 1)[1] - 5) % 12   # noqa: E731
    x = suena(cierre="corrida")
    revisa("pregunta y respuesta: abre en el 4 y en el 8 llega a la raíz del acorde", finales(x, 4) != 0 and finales(x, 8) == 1 and finales(x, 16) == 1, [finales(x, c) for c in (4, 8, 12, 16)])
    x = suena(cierre="corrida", cierre_a="tonica")
    revisa("en la raíz: todas resuelven", [finales(x, c) for c in (4, 8, 12, 16)] == [0, 1, 0, 1], [finales(x, c) for c in (4, 8, 12, 16)])
    orden = [cierres.tipo_de("auto", "S1", k) for k in range(24)]
    revisa("al azar salen todas las figuras y ninguna dos veces seguidas", set(orden) == set(cierres.FIGURAS) and all(a != b for a, b in zip(orden, orden[1:])), orden)
    # Adornos de raga y escala propia
    for rg in ("hijaz", "bhairav", "bhairavi", "todi", "marwa"):
        x = suena(raga=rg, ornamentos=1)
        revisa(f"adornos {rg}: en la escala del tema y con el mismo ritmo", clases(x) <= frigio and [n[0] for n in x] == [n[0] for n in limpio] and suena(raga=rg, ornamentos=0) == limpio, clases(x))
        x, esc = suena(escala_color=f"raga:{rg}"), set(estudio._escalas()[f"raga:{rg}"])
        revisa(f"su propia escala {rg}: solo notas de esa escala y el mismo ritmo", clases(x) <= esc and [n[0] for n in x] == [n[0] for n in limpio], clases(x))
    # La capa «Fin de frase»
    revisa("la capa activa y sin nada puesto no cambia una nota", suena(fin={**FIN, "resolver": ""}) == limpio)
    x = suena(fin={**FIN, "resolver": "", "adornos": 1})
    revisa("los adornos de la capa no mueven las notas: solo suman gracias, en la escala", {n[:2] for n in limpio} <= {n[:2] for n in x} and len(x) > len(limpio) and clases(x) <= frigio, len(x) - len(limpio))
    x = suena(fin={**FIN, "resolver": "", "adornos": 1}, escala="frigio_dominante")
    revisa("en un tema en Hijaz las gracias salen de Hijaz", clases(x) <= {0, 1, 4, 5, 7, 8, 10}, clases(x))
    x = suena(fin={**FIN, "resolver": "tonica", "zona": 8})
    z = [n[1] for n in x if 3 * 96 + 48 <= n[0] < 4 * 96]
    revisa("la resolución se acerca por grados: no aplana el final", len({n % 12 for n in z}) > 1 and all(a != b for a, b in zip(z, z[1:])) and finales(x, 4) == 0, z)
    x, m = suena(fin={**FIN, "resolver": "", "adornos": 1, "bend": True, "bend_rango": 2}, gate=1.0, largas=1.0, mensajes=True)
    b = sorted((t, y[3]) for t, xs in m.items() for y in xs if y[1] == "pitchwheel")
    revisa("con pitch bend vuelve siempre a 0", not b or b[-1][1] == 0, b[-4:])
    print("Todo bien" if not fallas else f"{len(fallas)} fallas")
    return len(fallas)


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
