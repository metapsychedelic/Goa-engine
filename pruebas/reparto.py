"""Repartir en dos voces (goa/web/reparto.js), con node: python3 -m pruebas.reparto"""
import json
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "goa" / "web" / "reparto.js"


def correr(expr):
    guion = JS.read_text(encoding="utf-8") + f"\nconsole.log(JSON.stringify({expr}))"
    return json.loads(subprocess.run(["node", "-e", guion], capture_output=True, text=True, check=True).stdout)


def ok(cond, texto):
    print(("OK   " if cond else "FALLA"), texto)
    return bool(cond)


def main():
    # 0 y 6 ligadas (slide); 24 y 48 sueltas.
    n = [[0, 60, 100, 7], [6, 62, 100, 5], [24, 64, 100, 4], [48, 65, 100, 4]]
    a, b = correr(f"repartirVoces({n}, 'gesto', false)")
    todo = ok(a == n[:2] and b == n[2:], "por gesto: el slide va entero a la voz A y lo suelto a la B")
    a, b = correr(f"repartirVoces({n}, '24', false)")
    todo &= ok(a == [n[0], n[1], n[3]] and b == [n[2]], "por turnos de un tiempo: se alternan")
    todo &= ok(correr(f"repartirVoces({n}, '24', true)") == [b, a], "invertir cambia las voces")
    todo &= ok(correr("extenderNotas([[0,60,100,6],[48,62,100,6]], 1, 8, 24)") ==
               [[0, 62, 100, 6], [48, 60, 100, 6], [96, 62, 100, 6]], "la región se extiende con sus vueltas y su recorte")
    print("TODO OK" if todo else "HAY FALLAS")
    return 0 if todo else 1


if __name__ == "__main__":
    raise SystemExit(main())
