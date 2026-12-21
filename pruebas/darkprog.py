"""Regresión para los perfiles Dark Progressive originales."""
import copy
import json
import unittest
from goa import compositor as c, estudio, presets_estudio, beats
from pruebas.compositor import virtual

class DarkProg(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg=virtual()
        cls.opts=dict(seed="demo",compases=240)
        cls.temas={s:c.generar(cls.cfg,dict(cls.opts,estilo=s)) for s in ("zenon","dark_minimal")}

    def test_forma_y_densidad(self):
        z,m=(self.temas[s] for s in ("zenon","dark_minimal"))
        self.assertGreater(z[2]["notas"]["bajo"],m[2]["notas"]["bajo"])
        self.assertGreater(z[2]["fraseo"]["voces_por_compas"],m[2]["fraseo"]["voces_por_compas"])
        for estilo,(a,p,d) in self.temas.items():
            self.assertEqual(sum(s["compases"] for s in p["secciones"]),240)
            self.assertEqual(c.validar_meta(json.loads(json.dumps(p))),p)
            self.assertEqual(estudio.validar(json.loads(json.dumps(a))),a)
            self.assertEqual(c.generar(self.cfg,dict(self.opts,estilo=estilo)),(a,p,d))
            self.assertEqual(c.planificar(presets_estudio.validar(dict(version=1,tipo="proyecto",nombre=estilo,datos=dict(self.opts,estilo=estilo)))["datos"]),p)
            prev=set()
            for s in p["secciones"]:
                for v in s["ventanas"]:
                    self.assertLessEqual(len(v),3 if estilo=="zenon" else 2)
                    self.assertTrue(len(set(v)^prev)<=1 or len(set(v))==len(prev)==1)
                    prev=set(v)
                cl=a["clips"].get(s["id"]+"_bajo",{})
                self.assertTrue(all(t%24 for t,*_ in cl.get("notas",[])))
                if s["bajo"]=="none": self.assertFalse(cl.get("notas"))
            self.assertNotEqual(c.planificar(dict(self.opts,estilo=estilo,seed="otra"))["motivo_dark"],p["motivo_dark"])

    def test_pitchwheel_exclusivo(self):
        a=copy.deepcopy(self.temas["zenon"][0])
        p=next(p for p in a["pistas"] if p["id"]=="bajo")
        ruta=p["salida"],p["canal"]-1
        def curvas():
            e=estudio.Estudio(estudio.validar(a))
            return [(t,v) for t,ms in sorted(e.mensajes.items()) for s,tipo,ch,v,_ in ms if tipo=="pitchwheel" and (s,ch)==ruta]
        self.assertFalse(curvas())
        p["arco_bajo"]["activo"]=True
        curvas_on=curvas()
        self.assertTrue(any(v>0 for _,v in curvas_on))
        self.assertEqual(curvas_on[-1][1],0)
        q=next(q for q in a["pistas"] if q["id"]=="sec0")
        q.update(salida=p["salida"],canal=p["canal"])
        self.assertFalse(curvas())

    def test_percusion_y_rutas(self):
        for estilo in self.temas:
            for s in (estilo,estilo+"_break"):
                ns=beats.beat(s,8,"x",variacion=0,energia=4,recta=True)
                self.assertEqual([t for t,n,_,_ in ns if n==60],[] if s.endswith("_break") else list(range(0,768,24)))
            rutas={"sec0":{"salida":"A","canal":1},"sec4":{"salida":"B","canal":2},"sec5":{"salida":"B","canal":2}}
            a,p,_=c.generar(self.cfg,dict(self.opts,estilo=estilo,compases=96,reparto=rutas,adaptar=True))
            ns={k:[] for k in ("sec4","sec5")}
            for r in a["regiones"]:
                if r["pista"] in ns:
                    ns[r["pista"]].extend((r["desde"]*6+t,r["desde"]*6+t+d) for t,n,v,d in a["clips"][r["clip"]]["notas"])
            self.assertTrue(any(ns.values()))
            self.assertFalse(any(x<q and z<y for x,y in ns["sec4"] for z,q in ns["sec5"]))

if __name__=="__main__": unittest.main()
