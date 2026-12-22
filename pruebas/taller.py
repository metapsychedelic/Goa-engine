"""Taller de escena: mixer del kit y escucha de una escena sola.  python3 -m unittest pruebas.taller"""
import unittest

from goa import estudio


def arreglo(mezcla=None):
    pista = lambda i, canal, tipo="notas": {"id": i, "nombre": i, "salida": "X", "canal": canal, "tipo": tipo}
    kit = dict(pista("kit", 8, "kit"), filas=estudio.FILAS_KIT, **({"mezcla_drum": mezcla} if mezcla else {}))
    return estudio.validar({"partes": [{"nombre": "P", "compases": 1}], "pistas": [kit, pista("otra", 2)],
                            "clips": {"c": {"compases": 1, "notas": [[0, 70, 100, 6]]}},
                            "regiones": [{"id": "r", "pista": "otra", "clip": "c", "desde": 0, "pasos": 16, "sigue": False}]})


def notas(e):
    return sorted((n, v) for es in e.eventos.values() for _s, _c, n, v, _d in es)


class Taller(unittest.TestCase):
    def compilar(self, a, **escucha):
        e = estudio.Estudio(a)
        if escucha:
            e.escucha = dict({"pista": "kit", "notas": [[0, 36, 100, 6], [6, 38, 100, 6]], "compases": 1, "desde": 0, "pasos": 16,
                              "loop": True, "junto": []}, **escucha)
            e.compilar()
        return notas(e)

    def test_mixer(self):
        a = arreglo({"36": 50, "38": 0})
        self.assertEqual(a["pistas"][0]["mezcla_drum"], {"36": 50, "38": 0})
        self.assertEqual(self.compilar(a, solo=True), [(36, 50)])

    def test_mixer_circuit(self):
        a = estudio.validar({"pistas": [{"id": "b", "nombre": "b", "salida": "X", "canal": 10, "tipo": "bateria", "mezcla_drum": {"60": 50}}]})
        self.assertEqual(a["pistas"][0]["mezcla_drum"], {"60": 50})
        e = estudio.Estudio(a)
        e.escucha = {"pista": "b", "notas": [[0, 60, 100, 6]], "compases": 1, "desde": 0, "pasos": 16, "loop": True, "junto": [], "solo": True}
        e.compilar()
        self.assertEqual(notas(e), [(60, 50)])

    def test_solo_la_escena(self):
        self.assertEqual(self.compilar(arreglo(), solo=True), [(36, 100), (38, 100)])
        self.assertIn((70, 100), self.compilar(arreglo(), solo=False))


class EscenaLarga(unittest.TestCase):
    def test_parte_con_escena_y_estado(self):
        a = arreglo()
        a["partes"] = [{"nombre": "Escena", "compases": 64, "escena": "e1"}, {"nombre": "Otra", "compases": 8}]
        a["taller"] = {"e1": {"beat": {"densidad": 55}}, "huerfana": {"x": 1}}
        v = estudio.validar(a)
        self.assertEqual(v["partes"][0]["escena"], "e1")
        self.assertNotIn("escena", v["partes"][1])
        self.assertEqual(v["taller"], {"e1": {"beat": {"densidad": 55}}})

    def test_clip_de_escena_larga(self):
        a = arreglo()
        a["clips"]["largo"] = {"compases": 128, "notas": [[127 * 96, 36, 100, 6]]}
        a["regiones"].append({"id": "r2", "pista": "kit", "clip": "largo", "desde": 0, "pasos": 128 * 16, "sigue": False})
        v = estudio.validar(a)
        self.assertEqual(v["clips"]["largo"]["notas"], [[127 * 96, 36, 100, 6]])
        e = estudio.Estudio(v)
        self.assertIn(36, [n for es in e.eventos.values() for _s, _c, n, _v, _d in es])


if __name__ == "__main__":
    unittest.main()
