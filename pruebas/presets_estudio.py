"""Presets de composición: almacenamiento, aislamiento y rutas sin hardware."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from goa import compositor, estudio, presets_estudio as p
from pruebas.compositor import virtual

DRAFT = dict(seed="tema-A", seed_riff="riff", bpm=147, tonica="E", compases=64,
             inspiracion_biblioteca=False, narrativa="penumbra", secciones={"trenza":{"seed":"otra"}},
             reparto={"sec0":{"salida":"lead","canal":2}, "sec3":{"salida":"lead","canal":2}},
             patches_roles={"sec0":1,"sec3":8}, rutas_base={"bajo":{"salida":"bass","canal":3}},
             afinacion={"sec3":-12}, curvas_desarrollo={"lead":{"cc":74,"min":20,"max":90}})


class Presets(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "estudio.json"
        pat = patch.object(estudio, "_RUTA", self.path)
        pat.start()
        self.addCleanup(pat.stop)

    def guardar(self, tipo, datos=DRAFT, **extra):
        return p.operar(dict(accion="guardar", preset=dict(version=1,tipo=tipo,nombre="Mi preset",datos=datos,**extra)))["presets"][-1]

    def test_formacion_independiente(self):
        f = self.guardar("formacion")
        for k in ("seed","seed_riff","bpm","tonica","secciones","narrativa","nombre","perfil_biblioteca"):
            self.assertNotIn(k,f["datos"])
        self.assertEqual(f["datos"]["reparto"],DRAFT["reparto"])
        self.assertEqual(f["datos"]["afinacion"]["sec3"],-12)
        self.assertEqual(f["datos"]["patches_roles"],DRAFT["patches_roles"])
        self.assertEqual(f["datos"]["rutas_base"],DRAFT["rutas_base"])
        self.assertEqual(p.operar({})["presets"],[f])
        base = dict(DRAFT, seed="tema-B", bpm=135, tonica="F")
        plan = compositor.planificar({**base,**f["datos"]})
        self.assertEqual(plan["opciones"]["seed"],"tema-B")
        self.assertEqual(plan["opciones"]["bpm"],135)
        self.assertEqual(plan["opciones"]["tonica"],"F")

    def test_proyecto_repetible(self):
        q = self.guardar("proyecto")
        opts = q["datos"]
        self.assertEqual(compositor.planificar(DRAFT),compositor.planificar(opts))
        # JSON exportado se puede importar sin perder información.
        self.assertEqual(p.validar(json.loads(json.dumps(q))), q)
        self.assertFalse(self.path.exists())

    def test_instrumento(self):
        i = self.guardar("instrumento",dict(ruta={"salida":"syn","canal":5},afinacion=12,patch=4,
                                             curva={"cc":74,"min":20,"max":100}),pista="sec3")
        self.assertEqual(i["datos"]["patch"],4)
        self.assertEqual(i["datos"]["curva"]["cc"],74)
        self.assertEqual(p.validar(i),i)
        with self.assertRaises(ValueError):
            p.validar({**i,"datos":{**i["datos"],"ruta":{"salida":"x","canal":17}}})

    def test_no_sobrescribe_sin_confirmar(self):
        f = self.guardar("formacion")
        original = p.ruta().read_bytes()
        with self.assertRaises(ValueError):
            p.operar(dict(accion="guardar",preset=f))
        self.assertEqual(p.ruta().read_bytes(),original)
        p.operar(dict(accion="guardar",preset={**f,"nombre":"Copia"}))
        p.operar(dict(accion="guardar",preset=f,reemplazar=True))
        self.assertEqual(len(p.operar({})["presets"]),2)
        p.operar(dict(accion="borrar",preset=f))
        self.assertEqual(p.operar({})["presets"][0]["nombre"],"Copia")

    def test_error_de_escritura(self):
        f = self.guardar("formacion")
        original = p.ruta().read_bytes()
        with patch("goa.presets_estudio.os.replace",side_effect=OSError("sin espacio")):
            with self.assertRaises(OSError):
                p.operar(dict(accion="guardar",preset={**f,"nombre":"Otra"}))
        self.assertEqual(p.ruta().read_bytes(),original)

    def test_rutas_base(self):
        cfg = virtual()
        plan = compositor.planificar(DRAFT)
        pistas = {x["id"]:x for x in compositor._pistas(cfg,plan)}
        self.assertEqual((pistas["bajo"]["salida"],pistas["bajo"]["canal"]),("bass",3))
        self.assertEqual(pistas["sec3"]["afinacion"],-12)
        malo = copy.deepcopy(DRAFT)
        malo["rutas_base"]["bajo"]={"salida":"lead","canal":2}
        with self.assertRaises(ValueError):
            compositor._pistas(cfg,compositor.planificar(malo))

    def test_api_http(self):
        import threading
        from types import SimpleNamespace
        from urllib.request import Request, urlopen
        from urllib.error import HTTPError
        from goa import web
        ctx = SimpleNamespace(candado=threading.RLock(), sincronizar=lambda: None)
        with patch.object(web.fuentes,"asegurar_en_segundo_plano",lambda: None):
            server = web.crear_servidor(ctx,0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d/api/estudio/presets" % server.server_port
        def post(d):
            req = Request(url,data=json.dumps(d).encode(),headers={"Content-Type":"application/json"})
            try:
                r = urlopen(req,timeout=5)
            except HTTPError as e:
                r = e
            with r:
                return r.status,json.load(r)
        f = dict(version=1,tipo="formacion",nombre="HTTP",datos=DRAFT)
        self.assertEqual(post(dict(accion="guardar",preset=f))[0],200)
        self.assertEqual(post({})[1]["presets"][0]["nombre"],"HTTP")
        self.assertEqual(post(dict(accion="guardar",preset=f))[0],400)
        self.assertEqual(post(dict(accion="borrar",preset=f))[1]["presets"],[])

    def test_corrupto_no_se_pisa(self):
        p.ruta().write_text("{mal")
        with self.assertRaises(ValueError):
            self.guardar("formacion")
        self.assertEqual(p.ruta().read_text(),"{mal")


if __name__ == "__main__":
    unittest.main()
