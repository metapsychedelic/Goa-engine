"""Cálculo en procesos aparte: mismas notas que calculando aquí, y guardar no corta lo que sigue sonando.
python3 -m pruebas.calculo"""
import copy
import os
import tempfile

from goa import calculo, estudio, mutar
from goa.config import normalizar


def motor_de(cfg):
    return [m[0] for m in estudio.motores_de(cfg) if m[0].startswith("sec")][0]


def main():
    cfg = normalizar({"secuencia": [{"nombre": "A"}]})
    calculo.ubicar(tempfile.mkdtemp())
    mid = motor_de(cfg)
    llamadas = [(cfg, mid, 4, None, {"seed": s}) for s in ("AAAA-0001", "BBBB-0002", "CCCC-0003", "DDDD-0004")]
    aqui = [estudio.capturar(copy.deepcopy(a[0]), *a[1:]) for a in llamadas]
    fuera = calculo.mapear(estudio.capturar, llamadas)
    assert [c["notas"] for c in aqui] == [c["notas"] for c in fuera], "los procesos no dan las mismas notas"
    assert any(c["notas"] for c in fuera)
    assert calculo.ejecutar(os.getpid) != os.getpid(), "no se calculó en un proceso aparte"
    try:
        calculo.ejecutar(estudio.capturar, cfg, "no-existe")
    except ValueError:
        pass
    else:
        raise AssertionError("el error del motor no llegó")
    ton = mutar.tonalidad_de(cfg)
    a = (aqui[0]["notas"], 4 * 96, "1234", None, ton, 4)
    assert mutar.candidatas(*a) == calculo.ejecutar(mutar.candidatas, *a)

    # Guardar el tema: la nota que sigue en el arreglo no se corta; la borrada sí.
    e = estudio.Estudio()
    e.activo, e.pos = True, 20
    e.eventos = {0: [("x", 0, 40, 100, 96)]}
    e.sonando = [(96, "x", 0, 40), (96, "x", 0, 41)]
    mandado = []
    e.soltar_lo_quitado(lambda *a: mandado.append(a))
    assert mandado == [("x", "note_off", 0, 41, 0)], mandado
    assert e.sonando == [(96, "x", 0, 40)]
    print("Cálculo aparte: OK")


if __name__ == "__main__":
    main()
