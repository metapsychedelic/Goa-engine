"""El piano roll y el step sequencer de la app dentro del Estudio.

- Un roll pasado por el motor (`capturar` con estilo «roll», lo que hace /api/estudio/generar) da las notas
  esperadas: grado 0 = la tónica, los largos, la velocidad.
- `rollDeNotas` (estudio.js) devuelve esas notas a grados y pasos: ida y vuelta sin perder nada en la escala.
- Las dos páginas traen el modo Estudio y hablan con el Estudio con los mismos mensajes.

  python3 -m pruebas.estudio_roll
"""

import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from goa import estudio
from goa.config import normalizar

RAIZ = Path(__file__).resolve().parent.parent
ROLL = {"largo": 16, "notas": [{"p": 0, "g": 0, "l": 2}, {"p": 4, "g": 2, "l": 1, "v": 120}, {"p": 6, "g": 4, "l": 2},
                                {"p": 8, "g": 7, "l": 1}, {"p": 12, "g": 3, "l": 3}], "rot": 0, "vel": "x1"}


def ok(cond, texto):
    print(("  ok   " if cond else "  FALLA ") + texto)
    return cond


def clip_de_roll(roll, seed="AAAA-0001"):
    with open(RAIZ / "config.ejemplo.toml", "rb") as f:
        cfg = normalizar(tomllib.load(f))
    return estudio.capturar(cfg, "sec0", 4, None, {"estilo": "roll", "roll": json.dumps(roll), "recorrido": "adelante", "seed": seed},
                            {"tonica": "F", "escala": "frigio"}, 0, pura=True)


def correr_rolldenotas(clip):
    """Corre la función JS real de estudio.js con un E mínimo."""
    js = (RAIZ / "goa" / "web" / "estudio.js").read_text(encoding="utf-8")
    m = re.search(r"function rollDeNotas\(clip, bq\) \{.*?\n\}\n", js, re.S)
    guion = ("const E = {escalas: {frigio: [0,1,3,5,7,8,10]}, notasNombres: ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']};\n"
             + m.group(0) + f"\nconsole.log(rollDeNotas({json.dumps(clip)}, {{tonica: 'F', escala: 'frigio'}}));\n")
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def main():
    bien = True
    clip = clip_de_roll(ROLL)
    notas = clip["notas"]
    primera = [n for n in notas if n[0] < 96]
    bien &= ok(len(notas) == 20 and len(primera) == 5, f"el roll de 5 notas toca 5 por compás en el motor ({len(notas)} en 4 compases)")
    bien &= ok(primera[0][1] == 53 and primera[3][1] == 65, "grado 0 = la tónica (F) y grado 7 = su octava")
    bien &= ok(primera[1][2] == 115 or primera[1][2] > primera[0][2], "la velocidad del paso 4 sale más fuerte")
    otra = clip_de_roll(ROLL, "BBBB-0002")
    bien &= ok(otra["notas"][:5] == clip_de_roll(ROLL, "BBBB-0002")["notas"][:5], "la misma seed da lo mismo")
    if shutil.which("node"):
        d = correr_rolldenotas(clip)
        vuelta = clip_de_roll(d)
        # Ida y vuelta: el clip pasado a roll y otra vez por el motor suena igual (mismos ataques y alturas; el largo es el del paso, sin el gate).
        a = [(t, n) for t, n, v, dur in clip["notas"]]
        b = [(t, n) for t, n, v, dur in vuelta["notas"]]
        bien &= ok(a == b and d["largo"] == 64, f"rollDeNotas: el clip pasado a roll y vuelto por el motor tiene los mismos ataques y alturas ({len(a)} notas)")
        v1 = [v for t, n, v, dur in clip["notas"]]
        v2 = [v for t, n, v, dur in vuelta["notas"]]
        bien &= ok(all(abs(x - y) <= 2 for x, y in zip(v1, v2)), "y con la misma velocidad (±2)")
    else:
        print("  (sin Node: no se prueba rollDeNotas)")
    for pagina in ("roll", "pasos"):
        h = (RAIZ / "goa" / "web" / f"{pagina}.html").read_text(encoding="utf-8")
        bien &= ok("yantra-roll-listo" in h and "yantra-roll-cambio" in h and "yantra-roll-datos" in h and "yantra-roll-guardar-ya" in h,
                   f"{pagina}.html: modo Estudio con los cuatro mensajes")
    js = (RAIZ / "goa" / "web" / "estudio.js").read_text(encoding="utf-8")
    bien &= ok('abrirRollEstudio(fraseActual(), "roll")' in js and 'abrirRollEstudio(fraseActual(), "pasos")' in js, "los dos botones están en el editor del clip")
    # Un patrón de 2, 3 o 4 compases (o impar) parte en su paso 1: antes salía corrido un compás.
    for largo in (12, 32, 48, 64):
        notas = clip_de_roll({"largo": largo, "notas": [{"p": 0, "g": 0, "l": 1}, {"p": largo - 3, "g": 4, "l": 1}], "rot": 0, "vel": "x1"})["notas"]
        esperado = sorted([p * 6 for k in range(0, 64, largo) for p in (k, k + largo - 3) if p < 64])
        bien &= ok([n[0] for n in notas] == esperado and notas[0][1] % 12 == 5, f"un patrón de {largo} pasos parte en su paso 1")
    taller = (RAIZ / "goa" / "web" / "taller.js").read_text(encoding="utf-8")
    bien &= ok(all(x in taller for x in ("yantra-roll-datos", "yantra-roll-cambio", "yantra-roll-paso")) and "yantra-roll-paso" in (RAIZ / "goa" / "web" / "pasos.html").read_text(encoding="utf-8"),
               "el Taller abre el step sequencer con los mismos mensajes")
    return 0 if bien else 1


if __name__ == "__main__":
    sys.exit(main())
