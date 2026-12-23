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
        a["taller"]["_favs"] = [{"nombre": "riff", "seed": "X"}]
        self.assertEqual(estudio.validar(a)["taller"]["_favs"], [{"nombre": "riff", "seed": "X"}])

    def test_clip_de_escena_larga(self):
        a = arreglo()
        a["clips"]["largo"] = {"compases": 128, "notas": [[127 * 96, 36, 100, 6]]}
        a["regiones"].append({"id": "r2", "pista": "kit", "clip": "largo", "desde": 0, "pasos": 128 * 16, "sigue": False})
        v = estudio.validar(a)
        self.assertEqual(v["clips"]["largo"]["notas"], [[127 * 96, 36, 100, 6]])
        e = estudio.Estudio(v)
        self.assertIn(36, [n for es in e.eventos.values() for _s, _c, n, _v, _d in es])


class ArmoniaDeLaParte(unittest.TestCase):
    """Lo que el Taller manda a la línea sigue la armonía de su parte (viaje, tono), y al escuchar suena igual."""
    def _arreglo(self, sigue=True, contexto=True):
        ctx = {"tonica": "F", "escala": "frigio", "tono": 0, "raices": [0, 0, 0, 0], "pura": True}
        clip = {"compases": 4, "notas": [[c * 96, 65, 100, 6] for c in range(4)], **({"contexto": ctx} if contexto else {})}
        return estudio.validar({
            "tema": {"tonica": "F", "escala": "frigio"},
            "partes": [{"nombre": "Viaje", "compases": 4, "escena": "e1"}],
            "pistas": [{"id": "lead", "nombre": "lead", "salida": "X", "canal": 2, "tipo": "notas"}],
            "armonia": [{"desde": 0, "compases": 4, "tonica": "F", "escala": "frigio", "modo": "viaje", "viaje": "0 3 4 0", "cada": 1}],
            "clips": {"tl-e1-a": clip},
            "regiones": [{"id": "r", "pista": "lead", "clip": "tl-e1-a", "desde": 0, "pasos": 64, "sigue": sigue}]})

    def _por_compas(self, e):
        return [n for t in sorted(e.eventos) for _s, _c, n, _v, _d in e.eventos[t]]

    def test_en_la_linea_sigue_el_viaje(self):
        sin = self._por_compas(estudio.Estudio(self._arreglo(sigue=False, contexto=False)))
        con = self._por_compas(estudio.Estudio(self._arreglo()))
        self.assertEqual(sin, [65, 65, 65, 65])              # como antes: tal cual se grabó
        self.assertEqual(len(set(con)), 3)                   # con el viaje: 0 · 3 · 4 · 0
        self.assertEqual(con[0], 65)
        self.assertEqual(con[3], 65)
        self.assertNotEqual(con[1], 65)

    def test_al_escuchar_en_el_taller_suena_igual(self):
        a = self._arreglo()
        linea = self._por_compas(estudio.Estudio(a))
        e = estudio.Estudio(a)
        e.escucha = {"pista": "lead", "notas": [], "compases": 4, "desde": 0, "pasos": 64, "loop": True, "solo": True,
                     "junto": [{"pista": "lead", "notas": [[c * 96, 65, 100, 6] for c in range(4)],
                                "contexto": a["clips"]["tl-e1-a"]["contexto"]}]}
        e.compilar()
        self.assertEqual(self._por_compas(e), linea)


class Juntas(unittest.TestCase):
    def test_relacion_entre_secuencias(self):
        import tomllib
        from goa.config import normalizar
        cfg = normalizar(tomllib.load(open("config.ejemplo.toml", "rb")))
        ped = [{"motor": "sec0", "ajustes": {"estilo": "psytrance", "figura": "riff", "seed": "AAAA-1111"}},
               {"motor": "sec1", "ajustes": {"estilo": "arpegio3", "seed": "BBBB-2222"}}]
        vin = {"roles": {"sec0": "protagonista", "sec1": "pulso"}, "estilo": "goa", "seed": "V1", "registro": 1.0}
        sin = estudio.capturar_juntas(cfg, ped, 4, None)
        con = estudio.capturar_juntas(cfg, ped, 4, vin)
        media = lambda ns: sum(n[1] for n in ns) / len(ns)
        self.assertGreater(media(con["sec0"]["notas"]), media(sin["sec0"]["notas"]))   # el Lead sube a su carril
        self.assertLess(media(con["sec1"]["notas"]), media(sin["sec1"]["notas"]))      # el Pulso baja
        self.assertEqual(con, estudio.capturar_juntas(cfg, ped, 4, vin))               # la misma seed, lo mismo


if __name__ == "__main__":
    unittest.main()
