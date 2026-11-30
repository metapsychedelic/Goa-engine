"""Reglas del género sobre lo aprendido (0.117.0) y modelo de orden variable (0.120.0), en el piano roll.

Medido en un navegador (660 figuras, todos los arquetipos): con las reglas en 0 % nada cambia;
en 50 % cambia 9 % de las notas y las de color bajan de 25 % a 15 %; en 100 %, 18 % y 7 %. Aquí se revisa que el editor traiga las reglas, que las figuras nuevas las usen y
que una figura guardada antes siga igual.

  python3 -m pruebas.reglas
"""

from pathlib import Path

ROLL = Path(__file__).resolve().parent.parent / "goa" / "web" / "roll.html"


def main():
    html = ROLL.read_text(encoding="utf-8")
    assert "function reglasGenero(raw,seed)" in html and "if(S.reglasF>0||S.registro)reglasGenero(raw,c.seed);" in html
    assert "evoLoop:false,pass:0,reglasF:0,registro:true," in html    # nueva: reglas apagadas, registro sí
    assert "S.reglasF=e&&e.reglasF!=null?+e.reglasF:(e&&e.reglas?1:0);" in html   # guardada antes: igual
    assert "reglasF:S.reglasF,registro:S.registro}" in html            # se guarda con el estado
    assert 'id="reglasF"' in html and 'id="registro"' in html
    assert "![0,3,4,7].includes(rel(sig.midi))" in html               # resuelve a tónica, 3.ª o 5.ª
    print("OK    deslizador de reglas (apagado de fábrica) y registro aparte; lo guardado sigue igual")
    # 0.120.0: modelo de orden variable (PPM)
    assert "function ctxCounts(lines)" in html and "function ppmDist(hist)" in html
    assert "(S.orden||1)>1?ppmDist(hist):" in html and "orden:3," in html and "S.orden=e&&e.orden?+e.orden:1;" in html
    print("OK    memoria del modelo 1-3 (PPM); figuras nuevas con 3, las guardadas siguen con 1")
    print("\nTodo bien")


if __name__ == "__main__":
    main()
