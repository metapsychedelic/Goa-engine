"""El paso obligatorio antes de subir a la beta (ver CLAUDE.md): qué cambió de sonido y si las pruebas pasan.

  python3 herramientas/antes_de_subir.py --espera "bajo,sec arpegio3"    lo que sí debía cambiar (comienzos de nombre)
  python3 herramientas/antes_de_subir.py --espera ""                     nada debía cambiar de sonido
  ... --completo      además las pruebas largas de la pantalla (unos 15 minutos más)
"""
import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MOTOR = ("silencios", "arpegio", "ancla", "bajo", "bajo_alturas", "clasico", "lead", "goapsy", "acidotd3", "flautas", "shrub", "shrub_presets", "psygoa", "zenon", "mutaciones", "dejavu", "evolucion_app",
         "cierres_sec", "armonia_app", "tonicas", "combinaciones", "conversa", "vinculo", "director", "pureza", "kit_mc", "simular", "huella_sonora")
ESTUDIO = ("obra", "bloques", "pareja", "estudio", "taller", "transiciones", "mezcla", "modulacion", "modula_escena", "clips", "energia_estudio", "conversacion")
PANTALLA = ("modulo_bajo", "armonia_pantalla", "pantalla", "microfreak", "freak_pantalla", "shrub_modulo", "bloques_pantalla")
LARGAS = ("secuencias", "pantalla_mas", "controles_pantalla", "obra_web")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--espera", required=True)
    p.add_argument("--con", default="origin/develop/yantra-2")
    p.add_argument("--completo", action="store_true")
    o = p.parse_args()
    print("1. Qué cambió de sonido", flush=True)
    mal = ["el sonido"] if subprocess.run([sys.executable, "herramientas/comparar.py", "--con", o.con, "--espera", o.espera], cwd=RAIZ, check=False).returncode else []
    print("\n2. Pruebas", flush=True)
    for t in MOTOR + ESTUDIO + PANTALLA + (LARGAS if o.completo else ()):
        t0 = time.time()
        # A un archivo y no por una tubería: los procesos de cálculo que deja una prueba la mantendrían abierta para siempre.
        with tempfile.TemporaryFile("w+") as f:
            try:
                bien = subprocess.run([sys.executable, "-m", f"pruebas.{t}"], cwd=RAIZ, stdout=f, stderr=subprocess.STDOUT, timeout=1500, check=False).returncode == 0
            except subprocess.TimeoutExpired:
                bien = False
                f.write("\nError: no terminó")
            f.seek(0)
            texto = f.read()
        print(f"  {'ok   ' if bien else 'FALLA'} {t} ({time.time() - t0:.0f} s)", flush=True)
        if not bien:
            mal.append(t)
            print("\n".join("        " + r[:200] for r in texto.splitlines() if "FALLA" in r or "ERROR" in r or "Error" in r)[:1500])
    if not o.completo:
        print(f"  Sin correr (son largas; con --completo): {', '.join(LARGAS)}")
    print("\n" + (f"NO SUBIR. Falló: {', '.join(mal)}" if mal else "Se puede subir"))
    return len(mal)


if __name__ == "__main__":
    raise SystemExit(main())
