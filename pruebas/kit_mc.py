"""El kit de la MC-101 (goa/kit_mc.py): cada sonido sale al pad elegido, y lo demás no cambia.  python3 -m pruebas.kit_mc"""

import os
import tempfile
from pathlib import Path

from goa import estudio, kit_mc


def main():
    os.environ.pop("GOA_KIT_MC", None)
    kit_mc.ubicar(tempfile.mkdtemp())
    e = estudio.Estudio.__new__(estudio.Estudio)
    e.arreglo = {"pistas": [{"tipo": "kit", "salida": "MC", "canal": 8}, {"tipo": "bateria", "salida": "Circuit", "canal": 10}]}
    sale = []
    crudo = lambda *a: sale.append(a)   # noqa: E731
    assert e._al_pad(crudo) is crudo, "sin cambios no se toca nada"
    kit_mc.guardar({"pads": {"56": 70, "44": 200, "37": 37}, "nombres": {"56": "  Shaker mío "}, "papeles": {"36": "tom", "54": "perc", "45": "nada"}})
    assert kit_mc.leer() == {"pads": {"56": 70}, "nombres": {"56": "Shaker mío"}, "papeles": {"54": "perc"}}, kit_mc.leer()
    x = e._al_pad(crudo)
    assert e._al_pad(x) is x, "dos veces no cambia dos veces"
    x("MC", "note_on", 7, 56, 90)
    x("MC", "note_on", 7, 42, 90)
    x("Circuit", "note_on", 9, 56, 90)
    x("MC", "note_on", 5, 56, 90)
    x("MC", "control_change", 7, 56, 1)
    assert sale == [("MC", "note_on", 7, 70, 90), ("MC", "note_on", 7, 42, 90), ("Circuit", "note_on", 9, 56, 90), ("MC", "note_on", 5, 56, 90), ("MC", "control_change", 7, 56, 1)], sale
    kit_mc.guardar({"pads": {}})
    sale.clear()
    e._al_pad(crudo)("MC", "note_off", 7, 56, 0)
    e._al_pad(crudo)("MC", "note_off", 7, 42, 0)
    assert sale == [("MC", "note_off", 7, 70, 0), ("MC", "note_off", 7, 42, 0)], sale
    kit_mc.guardar({"pads": {"56": 70}})
    kit_mc.ubicar(kit_mc._RUTA.parent)
    assert kit_mc.pad(56) == 70 and Path(kit_mc._RUTA).exists(), "sigue después de reiniciar"
    print("kit de la MC-101: todo bien")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
