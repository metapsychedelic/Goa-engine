"""El Tocado en el Taller (goa/tocado_estudio.py): tocar la MicroFreak mientras suena la escena,
con el estilo del instrumento y la armonía de la parte, grabar la toma y hacerla clip."""
import unittest
from types import SimpleNamespace

from goa import estudio as E
from goa.escalas import nombre_a_clase
from goa.tocado_estudio import TocadoEstudio, clip
from goa.tocado import CUANTIZAR

FRIGIO = (0, 1, 3, 5, 7, 8, 10)
GOLPES = [[0, 6, 100, 60], [12, 6, 90, 60], [31, 3, 110, 62], [48, 12, 80, 60], [69, 6, 100, 64]]


def en_escala(n, tonica="F", escala=FRIGIO):
    return (n - nombre_a_clase(tonica)) % 12 in escala


def estudio_falso(compases=4, viaje=None):
    bloque = {"desde": 0, "compases": compases, "tonica": "F", "escala": "frigio", "tono": 0}
    if viaje:
        bloque.update(modo="viaje", viaje=viaje, cada=2)
    arr = E.validar({"tema": {"tonica": "F", "escala": "frigio"}, "armonia": [bloque],
                     "partes": [{"nombre": "X", "compases": compases}], "pistas": [], "clips": {}, "regiones": []})
    return SimpleNamespace(arreglo=arr, pos=0, corriendo=True, _loop=lambda: (0, compases * 96))


class Clip(unittest.TestCase):
    def test_todo_en_la_escala(self):
        for estilo in ("rolling", "acido", "goa"):
            for modo in ("una", "contorno"):
                ns = clip({"estilo": estilo, "seed": "S", "modo": modo}, GOLPES, 96, 2, "F", "frigio")
                self.assertTrue(ns)
                self.assertTrue(all(en_escala(n[1]) for n in ns), (estilo, modo))

    def test_la_toma_corta_se_repite_en_la_escena(self):
        ns = clip({"estilo": "rolling", "seed": "S"}, GOLPES, 96, 4, "F", "frigio")
        self.assertEqual(len(ns), 4 * len(GOLPES))
        self.assertEqual([n[0] % 96 for n in ns[:5]], [n[0] for n in ns[5:10]][:5] and [n[0] % 96 for n in ns[5:10]])

    def test_cuantizacion(self):
        por = {m: [n[0] for n in clip({"estilo": "rolling", "seed": "S"}, GOLPES, 96, 1, "F", "frigio", cuantizar=m)] for m in CUANTIZAR}
        self.assertTrue(all(t % 6 == 0 for t in por["estricta"]))
        self.assertIn(31, por["libre"])           # libre: como lo tocaste
        self.assertNotEqual(por["estricta"], por["libre"])

    def test_otra_variante_mantiene_el_ritmo(self):
        a = clip({"estilo": "rolling", "seed": "S1"}, GOLPES, 96, 2, "F", "frigio")
        b = clip({"estilo": "rolling", "seed": "S2"}, GOLPES, 96, 2, "F", "frigio")
        self.assertEqual([(n[0], n[3]) for n in a], [(n[0], n[3]) for n in b])
        self.assertNotEqual([n[1] for n in a], [n[1] for n in b])


class EnVivo(unittest.TestCase):
    def setUp(self):
        self.est = estudio_falso(viaje="0 3")
        self.env = []
        self.enviar = lambda salida, tipo, canal, nota, vel: self.env.append((self.est.pos, tipo, canal, nota))
        self.te = TocadoEstudio()
        self.te.configurar({"activo": True, "estilo": "rolling", "seed": "T", "modo": "una", "salida": "MF", "canal": 3}, self.enviar)

    def ons(self):
        return [e for e in self.env if e[1] == "note_on"]

    def test_suena_al_instante_en_su_canal(self):
        self.assertTrue(self.te.tecla_on(self.est, 60, 100, self.enviar))
        self.assertEqual(len(self.ons()), 1)
        self.assertEqual(self.ons()[0][2], 2)   # canal 3 de la pista (MIDI cuenta desde 0)
        self.te.tecla_off(self.est, 60, self.enviar)
        self.assertTrue(any(e[1] == "note_off" for e in self.env))

    def test_sigue_el_viaje_de_la_escena(self):
        self.te.tecla_on(self.est, 60, 100, self.enviar); self.te.tecla_off(self.est, 60, self.enviar)
        self.est.pos = 2 * 96 + 4
        self.te.tecla_on(self.est, 60, 100, self.enviar); self.te.tecla_off(self.est, 60, self.enviar)
        a, b = (e[3] for e in self.ons())
        self.assertTrue(en_escala(a) and en_escala(b))
        self.assertNotEqual(a % 12, b % 12)

    def test_apagado_no_toma_las_teclas(self):
        self.te.configurar(None, self.enviar)
        self.assertFalse(self.te.tecla_on(self.est, 60, 100, self.enviar))

    def test_grabar_empieza_en_el_inicio_del_loop(self):
        self.est.pos = 300
        self.te.grabar(32)
        self.assertEqual(self.te.estado()["estado"], "armado")
        for _ in range(1000):
            self.te.pulso(self.est)
            e = self.te.estado()
            if e["estado"] == "grabando":
                tr = e["transcurrido"]
                if tr == 0: self.te.tecla_on(self.est, 61, 110, self.enviar)
                if tr == 5: self.te.tecla_off(self.est, 61, self.enviar)
                if tr == 100: self.te.tecla_on(self.est, 62, 90, self.enviar)
            if e["estado"] == "lista":
                break
            self.est.pos = (self.est.pos + 1) % 384
        e = self.te.estado()
        self.assertEqual(e["estado"], "lista")
        self.assertEqual(e["largo"], 192)
        self.assertEqual([g[0] for g in e["golpes"]][:2], [0, 100])
        self.assertEqual(e["golpes"][-1][1], 92)      # la tecla que quedó apretada dura hasta el final


class Motor(unittest.TestCase):
    def test_las_teclas_van_al_taller_en_modo_estudio(self):
        from goa.motor import Motor
        m = Motor.__new__(Motor)
        llamadas = []
        m.en_estudio = lambda: True
        m.estudio = estudio_falso()
        m._enviar_crudo = lambda *a: llamadas.append(a)
        m.tocado_est = TocadoEstudio()
        m.tocado_est.configurar({"activo": True, "estilo": "rolling", "seed": "T", "salida": "MF", "canal": 3}, m._enviar_crudo)
        m.tocado_on(60, 100)
        self.assertTrue(any(a[1] == "note_on" for a in llamadas))


if __name__ == "__main__":
    unittest.main()
