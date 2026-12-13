"""Sube la librería de beats del editor de templates a Yantra (la Raspberry).

Sube libreria_loops.json, libreria_generada.json y nombres_banco.json de
D:\\produccion_musica\\circuit_tracks\\editor_templates\\datos al Estudio de Yantra.
Solo usa Python (sin instalar nada). En Yantra tiene que estar la versión 0.183.0 o más nueva (goa-update).

Uso (en el PC):
    python subir_libreria_beats.py
    python subir_libreria_beats.py --yantra http://192.168.1.50:8080 --datos "otra\\carpeta\\datos"
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

DATOS = r"D:\produccion_musica\circuit_tracks\editor_templates\datos"
ARCHIVOS = ("libreria_loops.json", "libreria_generada.json", "nombres_banco.json")


def subir(yantra, ruta):
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    cuerpo = json.dumps({"archivo": datos}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(yantra.rstrip("/") + "/api/estudio/beats/subir", data=cuerpo,
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    ap = argparse.ArgumentParser(description="Sube la librería de beats a Yantra")
    ap.add_argument("--yantra", default="http://goa.local:8080", help="dirección de Yantra (por defecto http://goa.local:8080)")
    ap.add_argument("--datos", default=DATOS, help="carpeta datos del editor de templates")
    a = ap.parse_args()
    bien = True
    for nombre in ARCHIVOS:
        ruta = os.path.join(a.datos, nombre)
        if not os.path.exists(ruta):
            print(f"  -  {nombre}: no está en {a.datos} (lo salto)")
            continue
        try:
            r = subir(a.yantra, ruta)
            print(f"  OK {nombre}: {r.get('texto', 'subido')}")
        except urllib.error.HTTPError as e:
            bien = False
            try:
                msg = json.loads(e.read().decode("utf-8")).get("error", e.reason)
            except ValueError:
                msg = e.reason
            print(f"  X  {nombre}: {msg}" + ("  (¿Yantra está actualizada? goa-update)" if e.code == 404 else ""))
        except (urllib.error.URLError, OSError) as e:
            bien = False
            print(f"  X  {nombre}: no pude conectar con {a.yantra} ({e}). ¿La Raspberry está prendida y en la misma red?")
    print("Listo: abre el Estudio, haz clic en la pista de batería → pestaña Secuencia → Librería." if bien else "Hubo errores (arriba).")
    if os.name == "nt":
        input("Enter para cerrar…")
    sys.exit(0 if bien else 1)


if __name__ == "__main__":
    main()
