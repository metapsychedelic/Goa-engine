"""Formación: una seed para los motores marcados, con roles que se complementan.

  python3 -m pruebas.formacion
"""

import copy
import shutil
import sys
import tempfile
import threading
from pathlib import Path

from goa import formacion
from goa.config import cargar, normalizar
from goa.motor import Motor
from goa.web import Contexto, crear_servidor

from . import proyectos
from .app import PuertosFalsos
from .huella_sonora import ejemplo
from .proyectos import get, post

RAIZ = Path(__file__).resolve().parent.parent


def ok(cond, texto):
    print(("OK    " if cond else "FALLA ") + texto)
    return cond


def main():
    bien = True
    base = normalizar(ejemplo(True))
    motores = ["sec0", "sec1", "bajo", "pads"]
    print("Armar")
    nombres, mejores, promedios = set(), [], []
    for k in range(10):
        seed = f"F-{k:03d}"
        cfg, roles, nombre, p, d = formacion.armar(base, seed, motores)
        nombres.add(nombre)
        todas = [formacion.puntaje(*formacion.candidata(base, seed, motores, j)[:2])[0] for j in range(formacion.CANDIDATAS)]
        mejores.append(p); promedios.append(sum(todas) / len(todas))
        if k < 3:
            print("   ", seed, nombre, [(r["nombre"], r["rol"], r["que"]) for r in formacion.describir(roles, cfg)], p)
        bien &= ok(roles == {"sec0": "lead", "sec1": "contra", "bajo": "bajo", "pads": "pads"} and d["mudos"] == 0,
                   f"{seed}: roles en orden y todos suenan") if k < 3 else True
        bien &= (d["mudos"] == 0) or ok(False, f"{seed}: alguien quedó mudo {d}")
        s0, s1 = cfg["secuencia"][0], cfg["secuencia"][1]
        bien &= (s1["complementa"] == s0["nombre"] and s1["complementar"] >= 0.6 and s0["ancla"] == "" and not s0["tresillo"]
                 and s0["swing"] == 0 and s1["eco"] == "no") or ok(False, f"{seed}: el contrapunto no sigue al lead o hay algo fuera de la rejilla")
    bien &= ok(len(nombres) >= 3, f"distintas formaciones según la seed ({sorted(nombres)})")
    bien &= ok(all(m >= p for m, p in zip(mejores, promedios)) and sum(mejores) > sum(promedios),
               f"se queda con la que menos se pisa ({sum(mejores)/10:.2f} contra {sum(promedios)/10:.2f} de promedio)")
    a = formacion.armar(base, "MISMA", motores)
    b = formacion.armar(base, "MISMA", motores)
    bien &= ok(a[0]["secuencia"] == b[0]["secuencia"] and a[0]["bajo"] == b[0]["bajo"], "misma seed, misma formación (Volver funciona)")
    solo = formacion.armar(base, "X", ["sec1", "bajo"])[0]
    bien &= ok(solo["secuencia"][0] == base["secuencia"][0] and solo["pads"] == base["pads"], "lo no marcado no se toca")
    bien &= ok(formacion.armar(base, "Y", ["sec1"])[1] == {"sec1": "lead"}, "con una sola secuencia, esa es el lead")

    print("\nEvolución por partes con eventos")
    dibujos = set()
    for k in range(6):
        seed = f"E-{k}"
        cfg, roles, nombre, p_, d_ = formacion.armar(base, seed, ["sec0", "sec1", "bajo", "pads"])
        plan = formacion.evolucion_con_eventos(cfg, roles, 6, seed, 16)
        bien &= ok(len(plan) == 6 and all(c[0][0][0] == 0 and all(0 <= k_ < 16 for k_, _ in c[0]) for c in plan), f"{seed} · {nombre}: 6 partes, cambios dentro de cada parte") if k < 2 else True
        dibujos.add(tuple(tuple(k_ for k_, _ in c[0]) for c in plan))
        lead_suena = all(any(cf["secuencia"][0]["activa"] for _, cf in c[0]) for c in plan)
        bien &= lead_suena or ok(False, f"{seed}: el lead quedó mudo una parte entera")
        bien &= all(cf["secuencia"][0]["swing"] == 0 and not cf["secuencia"][0]["tresillo"] for c in plan for _, cf in c[0]) or ok(False, f"{seed}: algo fuera de la rejilla")
    bien &= ok(len(dibujos) >= 5, f"cada seed con su propio dibujo de cambios ({len(dibujos)} de 6 distintos)")

    print("\nEn la app: queda en la escena que suena y se deshace")
    proyectos.PUERTO = 18461
    carpeta = Path(tempfile.mkdtemp())
    ruta = carpeta / "config.toml"
    shutil.copy(RAIZ / "config.ejemplo.toml", ruta)
    c0 = normalizar(cargar(ruta))
    ctx = Contexto(Motor(c0, lambda *x: None), PuertosFalsos([]), threading.RLock(), str(ruta), c0)
    crear_servidor(ctx, proyectos.PUERTO)
    post("/api/escena/guardar", {"nombre": "Groove"})
    post("/api/escena/lanzar", {"indice": 0, "compases": 1})
    antes = get("/api/config")
    codigo, r = post("/api/formacion", {"seed": "AB12-CD34", "motores": ["sec0", "sec1", "bajo"]})
    despues = get("/api/config")
    bien &= ok(codigo == 200 and r.get("nombre") and len(r.get("roles", [])) == 3, f"responde la formación y sus roles ({r.get('nombre')})")
    bien &= ok(despues["formacion"]["seed"] == "AB12-CD34" and despues["formacion"]["motores"] == "sec0,sec1,bajo", "guarda la seed y quiénes participan")
    import json as _j
    datos = _j.loads(despues["escena"][0]["datos"])
    bien &= ok(datos["formacion"]["seed"] == "AB12-CD34" and datos["secuencia"][0]["estilo"] == despues["secuencia"][0]["estilo"],
               "queda en la escena que suena (con su seed de formación)")
    post("/api/deshacer", {})
    bien &= ok(get("/api/config")["secuencia"] == antes["secuencia"], "Deshacer vuelve a como estaba")
    codigo, _ = post("/api/formacion", {"seed": "Z", "motores": []})
    bien &= ok(codigo != 200, "sin motores marcados avisa")
    shutil.rmtree(carpeta, ignore_errors=True)

    print("\n" + ("Todo bien" if bien else "HAY FALLAS"))
    sys.exit(0 if bien else 1)


if __name__ == "__main__":
    main()
