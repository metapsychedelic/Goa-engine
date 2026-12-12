"""Ningún archivo JS de la app declara dos veces el mismo nombre global (si pasa, el navegador no
carga ese archivo entero: así se rompió el tablero del tema en la 0.166).

  python3 -m pruebas.web_nombres
"""
import re
from pathlib import Path

from .dialogo import ok

if __name__ == "__main__":
    vistos, repetidos = {}, []
    for f in sorted((Path(__file__).parent.parent / "goa" / "web" / "js").glob("*.js")):
        for n in re.findall(r"^(?:const|let|var|function|async function|class)\s+([A-Za-z_$][\w$]*)", f.read_text(encoding="utf-8"), re.M):
            if n in vistos and vistos[n] != f.name:
                repetidos.append(f"{n} ({vistos[n]} y {f.name})")
            vistos.setdefault(n, f.name)
    print("TODO BIEN" if ok(not repetidos, "sin nombres globales repetidos: " + (", ".join(repetidos) or "ninguno")) else "HAY FALLAS")
