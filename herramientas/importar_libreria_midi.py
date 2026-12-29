"""Convierte la biblioteca.json de las familias de beats (la que viene en el ZIP de MIDIs) en goa/libreria_yantra.json,
los beats que trae Yantra.

    python3 herramientas/importar_libreria_midi.py ruta/biblioteca.json

Para sumar una tanda solo en tu Raspberry no hace falta esto: súbela en Batería → Librería → «Sumar archivos».
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from goa import libreria_beats as lb  # noqa: E402


def main():
    lista = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    beats = lb.de_biblioteca(lista)
    if len(beats) != len(lista):
        sys.exit(f"Solo pude leer {len(beats)} de {len(lista)}: no escribo nada")
    lb.INCLUIDA.write_text("[\n" + ",\n".join(json.dumps(b, ensure_ascii=False, separators=(",", ":")) for b in beats) + "\n]\n", encoding="utf-8")
    print(f"{len(beats)} beats en {lb.INCLUIDA}")


if __name__ == "__main__":
    main()
