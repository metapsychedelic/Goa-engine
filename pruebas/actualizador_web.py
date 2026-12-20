"""Prueba HTTP del selector de actualizaciones contra ramas Git locales.
No requiere hardware ni reinicia systemd. Usa dependencias habituales de Yantra.
"""
import json
import threading
import unittest
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from goa import actualizar as a, web
from pruebas import actualizador_canales as git_tests


class SelectorWeb(unittest.TestCase):
    def setUp(self):
        # Reutiliza la preparación de un origin Git de pruebas.
        fixture = git_tests.Canales()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        ctx = SimpleNamespace(candado=threading.RLock(), sincronizar=lambda: None,
                              guardar_ya=lambda: None, ruta_config=fixture.config)
        for obj, nombre, valor in [(a, "CARPETA", fixture.pi),
                                   (a, "COMMIT_RESPALDO", fixture.base),
                                   (a, "con_servicio", lambda: False),
                                   (web.fuentes, "asegurar_en_segundo_plano", lambda: None)]:
            p = patch.object(obj, nombre, valor)
            p.start()
            self.addCleanup(p.stop)
        self.server = web.crear_servidor(ctx, 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = "http://127.0.0.1:" + str(self.server.server_port)

    def consultar(self, ruta, datos=None):
        request = Request(self.url + ruta,
                          data=json.dumps(datos).encode() if datos is not None else None,
                          headers={"Content-Type": "application/json"})
        try:
            r = urlopen(request, timeout=10)
        except HTTPError as e:
            r = e
        with r:
            return r.status, json.load(r)

    def test_switch_y_respaldo(self):
        f = self.fixture
        status, d = self.consultar("/api/actualizacion?buscar=1&canal=beta")
        self.assertEqual(status, 200)
        self.assertEqual(d["version_nueva"], "0.209.0")
        self.assertEqual(f.head(), f.base)
        status, d = self.consultar("/api/actualizar", {"canal": "beta"})
        self.assertEqual(status, 200)
        self.assertTrue(d["ok"])
        self.assertEqual(f.head(), f.beta)
        self.assertFalse(d["reinicia"])
        status, d = self.consultar("/api/actualizacion")
        self.assertEqual(d["canal_instalado"], "beta")
        status, d = self.consultar("/api/actualizar", {"canal": "estable"})
        self.assertEqual(status, 200)
        self.assertEqual(f.head(), f.stable)
        status, d = self.consultar("/api/actualizar", {"canal": "respaldo"})
        self.assertEqual(status, 200)
        self.assertEqual(f.head(), f.base)
        # La app antigua enviaba un objeto vacío, que debe regresar a main.
        status, d = self.consultar("/api/actualizar", {})
        self.assertEqual(status, 200)
        self.assertEqual(f.head(), f.stable)

    def test_canal_invalido(self):
        f = self.fixture
        status, d = self.consultar("/api/actualizacion?buscar=1&canal=origin/main")
        self.assertTrue(d["error"])
        status, d = self.consultar("/api/actualizar", {"canal": "origin/main"})
        self.assertEqual(status, 400)
        self.assertEqual(f.head(), f.base)


if __name__ == "__main__":
    unittest.main()
