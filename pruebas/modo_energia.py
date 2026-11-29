"""Modo según la energía (0.114.0): la melodía cambia de escala con la energía; el bajo no.

  python3 -m pruebas.modo_energia
"""

import copy

from goa import forma
from goa.config import normalizar


def umbrales():
    f = {"modo_calma": "dorico", "modo_medio": "", "modo_pico": "frigio_dominante"}
    assert forma.escala_por_energia(f, "frigio", 0.2) == "dorico"
    assert forma.escala_por_energia(f, "frigio", 0.5) == "frigio"
    assert forma.escala_por_energia(f, "frigio", 0.9) == "frigio_dominante"
    assert forma.escala_por_energia({}, "menor", 0.9) == "menor"
    print("OK    calma, medio y pico; vacío = la escala de Música")


def conductor():
    from pruebas.huella_sonora import ejemplo
    base = ejemplo()
    base["forma"].update(modo_energia=True, modo_pico="frigio_dominante", energia=0.9)
    base = normalizar(base)
    c = forma.Conductor()
    c.energia = 0.9
    assert c.efectiva(base, 0)["musica"].get("escala_melodia") == "frigio_dominante"
    c.energia = 0.5   # baja la energía a mitad de frase: el modo espera el borde de la frase
    assert c.efectiva(base, 2)["musica"].get("escala_melodia") == "frigio_dominante"
    assert "escala_melodia" not in c.efectiva(base, 4)["musica"]
    apagado = copy.deepcopy(base)
    apagado["forma"]["modo_energia"] = False
    assert "escala_melodia" not in forma.Conductor().efectiva(apagado, 0)["musica"]
    print("OK    el conductor elige la escala y la cambia solo al empezar cada frase de 4")


def motor():
    from pruebas.huella_sonora import correr, ejemplo
    c = ejemplo(True)
    c["forma"]["energia"] = 0.9
    c["musica"].update(tonica="F", escala="frigio")
    con = copy.deepcopy(c)
    con["forma"].update(modo_energia=True, modo_pico="frigio_dominante")
    a, b = correr(normalizar(c), 16), correr(normalizar(con), 16)
    bajo = c["bajo"]
    del_bajo = lambda ev: [e for e in ev if (e[1], e[3]) == (bajo["salida"], bajo["canal"] - 1)]  # noqa: E731
    assert del_bajo(a) and del_bajo(a) == del_bajo(b)
    print(f"OK    el bajo es idéntico ({len(del_bajo(a))} mensajes)")
    canal_bajo = (bajo["salida"], bajo["canal"] - 1)
    resto = lambda ev: [e for e in ev if (e[1], e[3]) != canal_bajo and e[2] == "note_on" and e[5] > 0]  # noqa: E731
    clases_a = {e[4] % 12 for e in resto(a)}
    clases_b = {e[4] % 12 for e in resto(b)}
    la, lab = 9, 8   # en F: A (3.ª mayor, frigio dominante) y A♭ (3.ª menor, frigio)
    assert la not in clases_a and la in clases_b, (sorted(clases_a), sorted(clases_b))
    print("OK    la melodía toma la 3.ª mayor del frigio dominante en el pico")


def cancion():
    """Una canción de plantilla (la energía sube y baja por partes): el bajo no cambia nunca."""
    from goa import plantillas
    from pruebas.huella_sonora import correr, ejemplo
    c = ejemplo(True)
    c["parte"] = plantillas.partes_de("template1")
    c["cancion"]["activa"] = True
    con = copy.deepcopy(c)
    con["forma"].update(modo_energia=True, modo_calma="dorico", modo_pico="doble_armonica")
    a, b = correr(normalizar(c), 96), correr(normalizar(con), 96)
    canal_bajo = (c["bajo"]["salida"], c["bajo"]["canal"] - 1)
    del_bajo = lambda ev: [e for e in ev if (e[1], e[3]) == canal_bajo]  # noqa: E731
    assert del_bajo(a) == del_bajo(b) and a != b
    print(f"OK    canción de 96 compases: el bajo idéntico, la melodía cambia de modo ({len(b)} mensajes)")


def main():
    umbrales()
    conductor()
    motor()
    cancion()
    print("\nTodo bien")


if __name__ == "__main__":
    main()
