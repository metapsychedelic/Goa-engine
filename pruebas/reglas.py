"""Reglas del género sobre lo aprendido (0.117.0), en el editor del piano roll.

La comprobación completa (1 320 figuras en 4 escalas y todos los arquetipos: ninguna nota
de color fuera de la regla de nota vecina y la melodía dentro de su registro) se hizo en un
navegador. Aquí se revisa que el editor traiga las reglas, que las figuras nuevas las usen y
que una figura guardada antes siga igual.

  python3 -m pruebas.reglas
"""

from pathlib import Path

ROLL = Path(__file__).resolve().parent.parent / "goa" / "web" / "roll.html"


def main():
    html = ROLL.read_text(encoding="utf-8")
    assert "function reglasGenero(raw)" in html and "if(S.reglas)reglasGenero(raw);" in html
    assert "evoLoop:false,pass:0,reglas:true," in html            # figura nueva: con reglas
    assert "S.reglas=!!(e&&e.reglas);" in html                     # guardada antes: sin reglas
    assert "reglas:S.reglas}" in html                              # se guarda con el estado
    assert 'id="reglas"' in html and "$('reglas').onclick" in html
    print("OK    el editor trae las reglas; nuevas con reglas, las de antes quedan igual")
    print("\nTodo bien")


if __name__ == "__main__":
    main()
