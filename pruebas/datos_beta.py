"""La beta guarda sus proyectos aparte y nunca toca los de la estable.

  python3 -m pruebas.datos_beta
"""

import hashlib
import shutil
import sys
import tempfile
from pathlib import Path

from goa import biblioteca, datos_beta, estudio
from goa.config import cargar, guardar

RAIZ = Path(__file__).resolve().parent.parent


def ok(cond, texto):
    print(("  ok   " if cond else "  FALLA ") + texto)
    return bool(cond)


def huella(carpeta):
    return {str(f.relative_to(carpeta)): hashlib.md5(f.read_bytes()).hexdigest()
            for f in sorted(carpeta.rglob("*")) if f.is_file() and "beta" not in f.relative_to(carpeta).parts}


def main():
    todo = True
    with tempfile.TemporaryDirectory() as tmp:
        casa = Path(tmp).resolve()
        estable = casa / "config.toml"
        shutil.copy(RAIZ / "config.ejemplo.toml", estable)
        (casa / "estudio.json").write_text('{"de": "la estable"}', "utf-8")
        (casa / "estudio_temas").mkdir()
        (casa / "estudio_temas" / "mio.json").write_text("{}", "utf-8")
        (casa / "biblioteca.json").write_text('{"clips": []}', "utf-8")
        antes = huella(casa)
        ruta = Path(datos_beta.separar(str(estable)))
        todo &= ok(ruta == casa / "beta" / "config.toml" and ruta.is_file(), "la primera vez crea beta/config.toml con tus conexiones")
        todo &= ok((ruta.parent / "biblioteca.json").is_file(), "copia tus bibliotecas")
        todo &= ok(not (ruta.parent / "estudio.json").exists() and not (ruta.parent / "estudio_temas").exists(), "los temas parten vacíos")
        cfg = cargar(str(ruta))
        cfg["musica"]["tonica"] = "A"
        guardar(str(ruta), cfg)
        estudio.ubicar(ruta.parent)
        biblioteca.ubicar(ruta.parent)
        estudio.escribir({"de": "la beta"})
        todo &= ok((ruta.parent / "estudio.json").is_file(), "el Estudio guarda en la carpeta de la beta")
        todo &= ok(huella(casa) == antes, "nada de la estable cambió")
        todo &= ok(datos_beta.separar(str(estable)) == str(ruta) and cargar(str(ruta))["musica"]["tonica"] == "A", "la segunda vez no pisa lo de la beta")
        todo &= ok(datos_beta.separar(str(ruta)) == str(ruta), "no anida carpetas")
        todo &= ok(datos_beta.de_la_estable(str(ruta)) == str(estable), "al cambiar de canal se prueba con el config de la estable")
    print("Todo bien" if todo else "HAY FALLAS")
    return todo


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
