"""Polimetría por parámetro (0.123.0): ritmo y melodía con largos propios (idea de Kria).

  python3 -m pruebas.poli
"""

from goa import generador as g
from goa.config import normalizar


def unidad():
    pat = [{"suena": k % 4 != 3, "grado": k % 7, "octava": 0} for k in range(16)]   # 12 notas por compás
    pares = [g.paso_poli(pat, k, 16, 5) for k in range(400)]
    suenan = [k for k in range(16) if pat[k]["suena"]]
    # La melodía recorre las 5 primeras notas que suenan, una por golpe.
    notas = [im for k, (ir, im) in enumerate(pares) if pat[ir]["suena"]]
    assert notas[:7] == [suenan[j % 5] for j in range(7)]
    # Vuelve a coincidir recién cuando 12 · compases es múltiplo de 5: a los 5 compases.
    assert pares[:80] == pares[80:160] and pares[:16] != pares[16:32]
    pasos = [g.paso_poli(pat, k, 12, 7, "paso") for k in range(84)]
    assert all(ir == k % 12 and im == k % 7 for k, (ir, im) in enumerate(pasos))
    print("OK    con cada nota: 5 notas sobre 16 pasos vuelven a coincidir a los 5 compases; con cada paso, largos 12 y 7")


def motor():
    from pruebas.huella_sonora import correr, ejemplo
    c = ejemplo()
    for i, s in enumerate(c["secuencia"]):
        s["activa"] = i == 0
    c["secuencia"][0].update(estilo="rolling", seed="poli2", posicion="todos", mutacion=0, pedal=0.2, densidad=1.0,
                             poli=True, poli_ritmo=16, poli_notas=5, poli_avance="nota")
    cfg = normalizar(c)
    s = cfg["secuencia"][0]
    ev = correr(cfg, 12)
    notas = [(t, n) for t, sal, tipo, ch, n, v in ev if (sal, ch) == (s["salida"], s["canal"] - 1) and tipo == "note_on" and v > 0]
    por_compas = {}
    for t, n in notas:
        por_compas.setdefault(t // 96, []).append(n)
    assert por_compas[1] != por_compas[2] and por_compas[1] == por_compas[6], (por_compas[1], por_compas[6])
    print("OK    en el motor, cada compás suena distinto y la figura vuelve a los 5 compases")
    c["secuencia"][0]["poli"] = False
    assert correr(normalizar(c), 4) != correr(cfg, 4)
    print("OK    apagada, la secuencia de siempre")


def main():
    unidad()
    motor()
    print("\nTodo bien")


if __name__ == "__main__":
    main()
