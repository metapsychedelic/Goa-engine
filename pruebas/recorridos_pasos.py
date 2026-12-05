"""Step sequencer: los recorridos (atrás, péndulo, al azar…) respetan la rejilla de su velocidad
y «Random» nunca repite el paso de recién (no se traba).

    python3 -m pruebas.recorridos_pasos
"""
import json

from goa import generador
from goa.config import normalizar
from pruebas.huella_sonora import correr, ejemplo


def ok(cond, texto):
    print(("ok   " if cond else "FALLA ") + texto)
    return cond


def tocadas(recorrido, vel):
    roll = {"largo": 16, "vel": vel, "rot": 0, "notas": [{"p": i, "g": i % 8, "l": 1} for i in range(0, 16, 2)]}
    c = ejemplo()
    s = c["secuencia"][0]
    s.update(estilo="roll", roll=json.dumps(roll), recorrido=recorrido, activa=True, mutacion=0, densidad=1.0)
    for x in c["secuencia"][1:]:
        x["activa"] = False
    return [t // 6 for t, sal, tipo, _, n, v in correr(normalizar(c), 4) if tipo == "note_on" and v > 0 and sal == s["salida"]]


def main():
    bien = True
    for rec in ("atras", "pendulo", "azar", "azar_paso", "caminata"):
        pasos = tocadas(rec, "½")
        bien &= ok(pasos and all(p % 2 == 0 for p in pasos), f"{rec} a media velocidad: cada nota en su paso de corchea")
    seguidos = [generador.recorrer("azar_paso", k, 16, "s") for k in range(500)]
    bien &= ok(all(a != b for a, b in zip(seguidos, seguidos[1:])), "Random no repite el paso de recién")
    bien &= ok(len(set(seguidos)) == 16, "Random pasa por todos los pasos")
    print("\nTodo bien" if bien else "\nHAY FALLAS")
    return 0 if bien else 1


if __name__ == "__main__":
    raise SystemExit(main())
