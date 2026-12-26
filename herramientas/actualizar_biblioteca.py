"""Actualiza la biblioteca de Yantra desde el PC, de una vez (solo biblioteca estándar de Python):

1. Lee la carpeta de MIDIs y arma biblioteca.json (herramientas/biblioteca_midi.py).
2. Le suma los moldes de «Goa to Psytrance» (moldes_goa.json, junto a este archivo o en _Yantra_aprendizaje).
3. Guarda una copia de la anterior y sube la nueva a Yantra.

    python actualizar_biblioteca.py [carpeta de MIDIs] [dirección de Yantra]

Por defecto, la carpeta que contiene a _Yantra_aprendizaje y http://goa.local:8080
"""

import json
import os
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import biblioteca_midi  # noqa: E402


def subir(texto, yantra):
    pedido = urllib.request.Request(yantra.rstrip("/") + "/api/biblioteca/subir", data=texto.encode("utf-8"),
                                    headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(pedido, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))["resumen"]


def main(argv):
    carpeta = Path(argv[1]) if len(argv) > 1 else AQUI.parent
    yantra = argv[2] if len(argv) > 2 else "http://goa.local:8080"
    if not carpeta.is_dir():
        print(f"No existe la carpeta {carpeta}")
        return 1
    destino = carpeta / "_Yantra_aprendizaje"
    destino.mkdir(exist_ok=True)
    print(f"Leyendo los MIDI de {carpeta} ...")
    datos = biblioteca_midi.analizar(str(carpeta))
    if not datos["clips"]:
        print("No encontré MIDIs que sirvan: no cambio nada.")
        return 1
    moldes = next((p for p in (AQUI / "moldes_goa.json", destino / "moldes_goa.json") if p.exists()), None)
    datos["moldes"] = json.loads(moldes.read_text(encoding="utf-8"))["moldes"] if moldes else []
    packs = {}
    for c in datos["clips"]:
        packs[c["pk"]] = packs.get(c["pk"], 0) + 1
    print(f"{len(datos['clips'])} clips y {len(datos['moldes'])} moldes de Goa to Psytrance")
    for k, n in sorted(packs.items(), key=lambda x: -x[1]):
        print(f"   {n:4d}  {k}")
    if datos["errores"]:
        print(f"{len(datos['errores'])} archivos no se pudieron leer (están en «errores» del archivo)")
    texto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    salida = destino / "biblioteca.json"
    if salida.exists():
        shutil.copyfile(salida, destino / "biblioteca_anterior.json")
    tmp = salida.with_suffix(".tmp")
    tmp.write_text(texto, encoding="utf-8")
    os.replace(tmp, salida)
    print(f"Guardada en {salida}")
    try:
        r = subir(texto, yantra)
    except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
        print(f"\nNo pude subirla a {yantra}: {e}")
        print("Revisa que la Raspberry esté encendida y vuelve a intentar, o súbela a mano: Ajustes -> Biblioteca de MIDIs.")
        return 2
    print(f"\nLista en Yantra: {r['total']} clips" + (f" y {r['moldes']} moldes" if "moldes" in r else ""))
    if datos["moldes"] and not r.get("moldes"):
        print("Yantra no tomó los moldes: actualízala con goa-update y vuelve a correr esto.")
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv))
