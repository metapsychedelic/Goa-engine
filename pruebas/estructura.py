"""Estructuras del editor de templates: llegan por /api/estructura y quedan como plantillas.

  python3 -m pruebas.estructura            desde la carpeta goa-engine
"""
import os
import tempfile

ruta = os.path.join(tempfile.mkdtemp(), "estructuras.json")
os.environ["GOA_ESTRUCTURAS"] = ruta

from goa import plantillas  # noqa: E402

from .dialogo import ok  # noqa: E402

ESCENAS = [("Intro", "intro", 16), ("Intro bombo", "intro_bombo", 16), ("Groove A", "groove", 16), ("Build", "build", 16),
           ("Break", "break", 16), ("Rise", "rise", 8), ("Climax A", "climax", 16), ("Outro", "outro", 16)]


def estructura(nombre="Mi template", escenas=ESCENAS, **extra):
    return dict({"nombre": nombre, "bpm": 145, "circuit_proyecto": 36,
                 "escenas": [{"nombre": n, "tipo": t, "compases": c} for n, t, c in escenas]}, **extra)


if __name__ == "__main__":
    todo = True
    print("Estructuras del editor")
    clave, nueva, version = plantillas.guardar_estructura(estructura())
    todo &= ok(clave == "editor_mi_template" and nueva and version == 1, f"se guarda como {clave}, versión {version}")
    lista = {p["clave"]: p for p in plantillas.lista()}
    p = lista.get(clave, {})
    todo &= ok(p.get("origen") == "editor" and p.get("partes") == 8 and p.get("compases") == 120 and p.get("bpm") == 145,
               f"aparece en la lista de plantillas: «{p.get('nombre')}», {p.get('partes')} partes, {p.get('compases')} compases")
    todo &= ok(sum(1 for x in lista.values() if x["origen"] == "yantra") == len(plantillas.PLANTILLAS), "las plantillas de Yantra siguen todas")
    partes = plantillas.partes_de(clave)
    rise = next(x for x in partes if x["nombre"] == "Rise")
    brk = next(x for x in partes if x["nombre"] == "Break")
    todo &= ok(rise["energia"] < rise["energia_fin"] and rise["compases"] == 8 and brk["entrada"] == "golpe",
               "el rise sube de energía, el break entra de golpe")
    todo &= ok(plantillas.clave_de(p["nombre"]) == clave, "el tema armado con ella se reconoce por su nombre")
    # Versión nueva desde el editor: una escena más, el rise de 16
    nuevas = ESCENAS[:5] + [("Rise", "rise", 16), ("Climax A", "climax", 16), ("Climax B", "climax", 16), ("Outro", "outro", 16)]
    mias = [dict(x, escena=3 if x["nombre"] == "Groove A" else x["escena"]) for x in partes]
    clave2, nueva2, v2 = plantillas.guardar_estructura(estructura(escenas=nuevas))
    todo &= ok(clave2 == clave and not nueva2 and v2 == 2, "el mismo nombre reemplaza y sube a la versión 2")
    puesta, cambios = plantillas.actualizar(mias, clave)
    ga = next(x for x in puesta if x["nombre"] == "Groove A")
    todo &= ok(ga["escena"] == 3 and any("Rise: 8 → 16" in c for c in cambios) and any("Climax B: nueva" in c for c in cambios),
               f"actualizar conserva tus escenas y trae los cambios: {cambios}")
    for malo, texto in (({"nombre": "", "escenas": []}, "sin nombre"), (estructura(escenas=[]), "sin escenas"),
                        (estructura(escenas=[("X", "groove", 999)]), "compases fuera de rango")):
        try:
            plantillas.guardar_estructura(malo)
            todo &= ok(False, f"rechaza {texto}")
        except ValueError:
            todo &= ok(True, f"rechaza {texto}")
    print("\nTODO BIEN" if todo else "\nHAY FALLAS")
