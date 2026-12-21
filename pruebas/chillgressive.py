"""Regresión del estilo Chillgressive de Estudio, sin hardware."""
import copy
import json
import unittest
from collections import defaultdict

from goa import beats, compositor as c, estudio, presets_estudio
from pruebas.compositor import virtual

OPTS=dict(estilo="chillgressive",seed="CG-27",compases=160,tonica="E",
          color_tonal="auto",preservar_frases=True,fraseo_musical=True,
          rejilla_recta=True,desarrollo=45,dialogo=55,complejidad=50,
          acompanamiento=35,bajo_definido=True,inspiracion_biblioteca=False,
          variacion_bombo=0,ambientacion=60,obertura_tipo="motivo",
          transiciones=45,remates=False,impactos=False)


class Chillgressive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg=virtual()
        cls.a,cls.p,cls.d=c.generar(cls.cfg,OPTS)

    def test_estilo_y_forma(self):
        p=self.p
        self.assertEqual(p["opciones"]["bpm"],120)
        self.assertIn(p["opciones"]["escala"],("menor","dorico"))
        self.assertEqual(sum(s["compases"] for s in p["secciones"]),160)
        self.assertEqual(len([s for s in p["secciones"] if s["tipo"]=="climax"]),2)
        self.assertEqual({s["bajo"] for s in p["secciones"]},{"offbeat","none","chillgressive"})
        self.assertTrue(all(len(v)<=3 for s in p["secciones"] for v in s["ventanas"]))
        self.assertTrue(all(t["receta"]=="respiro" for t in p["transiciones"]))
        self.assertTrue(all(s["acorde"]=="menor_add9" for s in p["secciones"]))
        self.assertTrue(all(s["cada"] in (4,8) for s in p["secciones"]))

    def test_beats(self):
        for seed in ("x","y","z"):
            ns=beats.beat("chillgressive",8,seed,variacion=0,energia=4,recta=True)
            self.assertEqual([t for t,n,_,_ in ns if n==60],list(range(0,768,24)))
            self.assertEqual([t for t,n,_,_ in ns if n==62 and t%96 in (24,72)],[b*96+t for b in range(8) for t in (24,72)])
            self.assertTrue(all(t%6==0 for t,*_ in ns))

    def test_midi_distinto_y_repetible(self):
        a,p,d=c.generar(self.cfg,OPTS)
        self.assertEqual((a,p,d),(self.a,self.p,self.d))
        self.assertEqual(estudio.validar(json.loads(json.dumps(a))),a)
        self.assertEqual(c.validar_meta(p),p)
        otra=c.planificar(dict(OPTS,seed="CG-99"))
        self.assertNotEqual(otra["motivos_chillgressive"],p["motivos_chillgressive"])
        self.assertEqual(c.planificar(dict(OPTS,bpm=126))["opciones"]["bpm"],126)
        self.assertGreater(d["notas"]["sec3"],0)
        self.assertGreater(d["notas"]["bajo"],0)
        self.assertGreater(d["notas"]["pads"],0)
        self.assertTrue(all(n[3]>0 and n[0]+n[3]<=cl["compases"]*96 for cl in a["clips"].values() for n in cl["notas"]))
        _,_,goa=c.generar(self.cfg,dict(OPTS,estilo="goa",bpm=120))
        self.assertLess(d["notas"]["sec3"],goa["notas"]["sec3"])
        self.assertLess(d["fraseo"]["voces_por_compas"],goa["fraseo"]["voces_por_compas"])

    def test_rutas_compartidas_y_selectiva(self):
        rutas={"sec0":{"salida":"A","canal":1},"sec3":{"salida":"B","canal":2},"sec5":{"salida":"B","canal":2}}
        # Pistas de base reales tienen prioridad y no colisionan con estas rutas.
        a,p,d=c.generar(self.cfg,dict(OPTS,compases=96,reparto=rutas,adaptar=True))
        ns=defaultdict(list)
        for r in a["regiones"]:
            if r["pista"] in ("sec3","sec5"):
                ns[r["pista"]].extend((r["desde"]*6+t,r["desde"]*6+t+dur) for t,n,v,dur in a["clips"][r["clip"]]["notas"])
        self.assertTrue(ns["sec3"] or ns["sec5"])
        self.assertFalse(any(x<q and z<y for x,y in ns["sec3"] for z,q in ns["sec5"]))
        sec=next(s for s in self.p["secciones"] if any("lead" in v for v in s["ventanas"]))
        sid=sec["id"]
        nuevo,_,_=c.regenerar(self.cfg,self.a,dict(seccion=sid,pista="sec3",seed="CG-variacion"))
        self.assertNotEqual(nuevo["clips"][sid+"_sec3"]["notas"],self.a["clips"][sid+"_sec3"]["notas"])
        for cid,clip in self.a["clips"].items():
            if cid!=sid+"_sec3": self.assertEqual(nuevo["clips"][cid],clip)

    def test_preset_proyecto(self):
        p=presets_estudio.validar(dict(version=1,tipo="proyecto",nombre="Chill",datos=OPTS))
        self.assertEqual(c.planificar(p["datos"]),self.p)


if __name__=="__main__":
    unittest.main()
