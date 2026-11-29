"""Ácido estricto (0.115.0): Ácido 303 con las reglas del género.

  python3 -m pruebas.acido_estricto
"""

from goa import generador
from goa.secuencia import Secuencia


def main():
    for k in range(300):
        seed = f"ac{k}"
        assert generador.generar(seed, "acido", 16, 0.5) == generador.generar(seed, "acido", 16, 0.5, estricto=False)
    print("OK    sin la opción, el ácido de siempre")
    notas_por = []
    for k in range(300):
        pat = generador.generar(f"ac{k}", "acido", 16, 0.5, estricto=True)
        suenan = [p for p in pat if p["suena"]]
        assert 13 <= len(suenan) <= 14, len(suenan)
        assert not pat[4]["suena"] and not pat[12]["suena"] and pat[0]["suena"] and pat[8]["suena"]
        clases = {p["grado"] for p in suenan}
        assert clases <= set(generador.GRADOS_ACIDO_ESTRICTO) and len(clases) <= 5
        notas_por.append(len(clases))
        for a, b, c in zip(suenan, suenan[1:], suenan[2:]):
            assert not (a["grado"] == b["grado"] == c["grado"] and a["octava"] == b["octava"] == c["octava"])
        assert all(p["pref_acento"] == 0 for i, p in enumerate(pat) if i % 2 == 0)
        assert any(p["pref_acento"] > 0 for p in pat)
    assert all(3 <= n <= 5 for n in notas_por), sorted(notas_por)[:20]
    print("OK    13-14 notas, silencios en los bombos 2 y 4, 1-5-♭3-♭7, nunca tres iguales, acentos en «e» y «a»")
    a = Secuencia({"salida": "FM-1", "estilo": "acido", "seed": "x"})
    b = Secuencia({"salida": "FM-1", "estilo": "acido", "seed": "x", "acido_estricto": True})
    assert a.firma() != b.firma() and a.patron != b.patron
    print("OK    la secuencia lo usa y el patrón se regenera al prenderlo")
    print("\nTodo bien")


if __name__ == "__main__":
    main()
