"""Herramientas de composición del Estudio: variaciones de un motivo y armonizador.

  python3 -m pruebas.composicion         desde la carpeta goa-engine
"""
import sys

from goa import composicion, estudio
from goa.escalas import Tonalidad

from .dialogo import ok

TPC = 96
TON = Tonalidad("F", "frigio")
MOTIVO = [[0, 53, 110, 6], [12, 56, 90, 6], [24, 58, 100, 6], [36, 60, 90, 6], [48, 61, 105, 6], [60, 60, 90, 6], [72, 58, 100, 6], [84, 56, 90, 6]]


def en_escala(notas):
    return all((n[1] - TON.tonica) % 12 in TON.intervalos for n in notas)


if __name__ == "__main__":
    todo = True
    v = {x["nombre"]: x["notas"] for x in composicion.variaciones(MOTIVO, TPC, TON, [("frigio dominante", Tonalidad("F", "frigio_dominante"))])}
    todo &= ok(len(v) >= 9, f"salen {len(v)} variaciones distintas")
    todo &= ok(all(en_escala(x) for k, x in v.items() if k.startswith(("Inversión", "Al revés e inv"))), "la inversión se queda en la escala")
    inv = v["Inversión (espejo)"]
    todo &= ok(inv[0][1] == 53 and inv[1][1] < 53 and inv[2][1] < inv[1][1], "inversión: lo que subía ahora baja desde la primera nota")
    retro = v["Al revés (retrógrado)"]
    todo &= ok(sorted(x[1] for x in retro) == sorted(x[1] for x in MOTIVO) and retro[0][1] == 56, "retrógrado: las mismas notas en orden contrario")
    todo &= ok(all(0 <= x[0] < TPC for x in retro), "retrógrado: nada se sale del compás")
    r3 = v["Rotado 3 pasos (3/16)"]
    todo &= ok(min(x[0] for x in r3) == 6 and len(r3) == len(MOTIVO), "rotado 3 pasos: todo corrido 3/16, sin perder notas")
    todo &= ok(len(v["Doble velocidad (dos veces)"]) == 2 * len(MOTIVO), "doble velocidad: el motivo suena dos veces")
    todo &= ok(max(x[0] for x in v["Mitad de velocidad"]) < TPC, "mitad de velocidad: queda dentro del tramo")
    todo &= ok(any(x[1] == MOTIVO[1][1] + 12 for x in v["Octavas alternas"]), "octavas alternas: sube una de cada dos")
    fd = v.get("En frigio dominante")
    todo &= ok(fd is not None and fd[1][1] == 57, "otro modo: el 3.er grado (Ab) pasa a A en frigio dominante")
    todo &= ok(composicion.variaciones([], TPC, TON) == [], "sin notas no hay variaciones")
    todo &= ok(all(x["notas"] != [] for x in composicion.variaciones(MOTIVO, TPC, TON)), "ninguna variación sale vacía")

    a = {x["nombre"]: x["notas"] for x in composicion.armonizar(MOTIVO, TPC, TON, "s1")}
    todo &= ok(len(a) >= 8, f"el armonizador da {len(a)} voces")
    todo &= ok(all(x[1] == m[1] - 12 for x, m in zip(a["Octava abajo"], MOTIVO)), "octava abajo")
    t3 = a["Terceras arriba"]
    todo &= ok(en_escala(t3) and all(2 <= x[1] - m[1] <= 4 for x, m in zip(t3, MOTIVO)), "terceras arriba: dentro de la escala y a una tercera")
    q = a["Quintas (poder)"]
    todo &= ok(all(5 <= x[1] - m[1] <= 8 for x, m in zip(q, MOTIVO)), "quintas: a unos 7 semitonos (dentro de la escala)")
    c = a["Contrapunto A"]
    todo &= ok(len(c) == len(MOTIVO) and all(m[1] - x[1] in range(3, 20) for x, m in zip(c, MOTIVO)), "contrapunto: siempre por debajo de la melodía")
    todo &= ok(all((m[1] - x[1]) % 12 in composicion.CONSONANCIAS for x, m in zip(c, MOTIVO)), "contrapunto: intervalos consonantes")
    contrario = sum(1 for i in range(1, len(c)) if (c[i][1] - c[i - 1][1]) * (MOTIVO[i][1] - MOTIVO[i - 1][1]) < 0)
    todo &= ok(contrario >= 2, f"contrapunto: {contrario} movimientos contrarios")
    paralelos = sum(1 for i in range(1, len(c)) if (MOTIVO[i][1] - c[i][1]) % 12 in (0, 7) and (MOTIVO[i - 1][1] - c[i - 1][1]) % 12 == (MOTIVO[i][1] - c[i][1]) % 12
                    and (c[i][1] - c[i - 1][1]) * (MOTIVO[i][1] - MOTIVO[i - 1][1]) > 0)
    todo &= ok(paralelos == 0, "contrapunto: sin quintas ni octavas paralelas")
    a2 = {x["nombre"]: x["notas"] for x in composicion.armonizar(MOTIVO, TPC, TON, "s1")}
    todo &= ok(a2["Contrapunto A"] == c, "misma seed, mismo contrapunto")
    todo &= ok(a["Bajo galopante"] and all(x[0] % 24 != 0 for x in a["Bajo galopante"]), "bajo galopante: nada en el golpe del bombo")
    todo &= ok(len(a["Bajo galopante"]) == 12 and all(36 <= x[1] <= 60 for x in a["Bajo galopante"]), "bajo galopante: 3 notas por tiempo en el registro grave")
    todo &= ok(all(x[0] % 24 == 12 for x in a["Bajo a contratiempo"]) and len(a["Bajo a contratiempo"]) == 4, "bajo a contratiempo: una nota a la mitad de cada tiempo")
    todo &= ok(len(a["Pedal de la raíz"]) == 1 and a["Pedal de la raíz"][0][3] >= 90, "pedal: una nota larga por compás")
    todo &= ok(composicion.armonizar([], TPC, TON) == [], "sin melodía no hay voces")
    largo2 = composicion.armonizar([[t + TPC, n, vv, d] for t, n, vv, d in MOTIVO] + MOTIVO, 2 * TPC, TON)
    todo &= ok(any(x["nombre"] == "Bajo galopante" and len(x["notas"]) == 24 for x in largo2), "dos compases: el bajo cubre los dos")
    print("TODO OK" if todo else "HAY FALLAS")
    sys.exit(0 if todo else 1)
