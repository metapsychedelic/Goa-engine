import unittest
import json
from goa import compositor as c, estudio, enlaces_minimal as em, percusion_minimal as pm
from pruebas.compositor import virtual

class SituacionesMinimal(unittest.TestCase):
    def test_situaciones_sostenidas_y_seed(self):
        for estilo in ("dark_minimal","zenon"):
            opts=dict(estilo=estilo,compases=144,seed="DARK-FALLA-61843",tonica="E",ambientacion=78)
            a,p,_=c.generar(virtual(),opts)
            self.assertTrue(p["opciones"]["minimal_situaciones"])
            self.assertEqual(c.validar_meta(json.loads(json.dumps(p))),p)
            self.assertEqual(c.generar(virtual(),opts)[0],a)
            self.assertNotEqual(c.generar(virtual(),dict(opts,seed="otra"))[0]["clips"],a["clips"])
            for g,rol in (("tejido","espiral"),("impulso","acido"),("espacio","arp"),("traccion","stabs")):
                ss=[s for s in p["secciones"] if s.get("situacion_minimal")==g]
                self.assertGreaterEqual(sum(s["compases"] for s in ss),16)
                self.assertTrue(all(rol in v for s in ss for v in s["ventanas"]))
                self.assertEqual(len({f for s in ss for f in s["bajo_paginas"]}),1)
            self.assertTrue(all(x["beat"] in pm.STRAIGHT for x in em.paginas(p) if x["familia"]=="rolling"))
            portal=p["secciones"][0]
            self.assertTrue(any(t==0 and d==portal["compases"]*96 for t,n,v,d in a["clips"]["portal_pads"]["notas"]))
            self.assertEqual(estudio.validar(a),a)
    def test_compatibilidad_y_rutas(self):
        opts=dict(estilo="dark_minimal",seed="compat",compases=96,climax=1)
        p=c.planificar(dict(opts,minimal_situaciones=False));p["version"]=11;p["opciones"].pop("minimal_situaciones")
        r=c.validar_meta(p)
        self.assertFalse(r["opciones"]["minimal_situaciones"])
        self.assertFalse(any("situacion_minimal" in s for s in r["secciones"]))
        rutas={"sec0":{"salida":"A","canal":1},"sec4":{"salida":"B","canal":2},"sec5":{"salida":"B","canal":2}}
        a,p,_=c.generar(virtual(),dict(opts,reparto=rutas,adaptar=True,secciones={"mantra":{"bajo":"offbeat"}}))
        self.assertEqual(set(next(s for s in p["secciones"] if s["id"]=="mantra")["bajo_paginas"]),{"offbeat"})
        for s in p["secciones"]:
            for v in s["ventanas"]:
                rr=[rutas["sec"+str(c.ROLES.index(r))] for r in v]
                self.assertEqual(len({(r["salida"],r["canal"]) for r in rr}),len(rr))
