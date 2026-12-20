"""Pruebas del compositor sin puertos MIDI: python -m unittest pruebas.compositor."""
import collections
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from goa import compositor as c, config, estudio, exportar, vivo

OPTS = dict(estilo="goa", seed="YGOA-145-240-27", bpm=145, compases=240,
            psicodelia=80, hipnosis=85, complejidad=60, climax=2)

def virtual():
    cfg = c.config_simulada(c.planificar(OPTS))
    cfg["bateria"].update(salida="bateria", canal=10)
    return cfg

class Compositor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = virtual()
        cls.a, cls.plan, cls.diag = c.generar(cls.cfg, OPTS)

    def test_forma(self):
        for estilo in c.ESTILOS:
            for largo in (64, 240, 384):
                for picos in (1, 2):
                    p = c.planificar(dict(OPTS, estilo=estilo, compases=largo, climax=picos))
                    self.assertEqual(sum(s["compases"] for s in p["secciones"]), largo)
                    self.assertEqual(sum(s["tipo"]=="climax" for s in p["secciones"]), picos)
                    self.assertTrue(all(4 <= s["compases"] <= 64 for s in p["secciones"]))
        self.assertEqual(sum(s["compases"] for s in self.plan["secciones"] if s["armonia"]=="viaje"),24)
        self.assertTrue(c.planificar({"seed":" "})["opciones"]["seed"])

    def test_repetible(self):
        antes=copy.deepcopy(self.cfg)
        a,p,d=c.generar(self.cfg,OPTS)
        self.assertEqual((a,p,d),(self.a,self.plan,self.diag))
        self.assertEqual(antes,self.cfg)
        self.assertEqual(len(a["pistas"]),15)
        self.assertTrue(all(d["notas"][pid]>0 for pid in c.IDS))
        self.assertEqual(estudio.validar(json.loads(json.dumps(a))),a)

    def test_semillas(self):
        p=c.planificar(dict(OPTS,secciones={"trenza":{"seed":"nueva","bajo":"offbeat","armonia":"viaje"}}))
        old={s["id"]:s for s in self.plan["secciones"]}
        for s in p["secciones"]:
            if s["id"]!="trenza": self.assertEqual(s,old[s["id"]])
            else:
                self.assertEqual(s["seeds"]["pulso"],old[s["id"]]["seeds"]["pulso"])
                self.assertNotEqual(s["seeds"]["arp"],old[s["id"]]["seeds"]["arp"])
                self.assertEqual(s["armonia"],"viaje")
        cfg=config.normalizar(self.cfg)
        viaje = next(s for s in cfg["escena"] if s["nombre"] == "Clímax II")
        self.assertEqual(len(json.loads(viaje["datos"])["musica"]["voces"].split(";")),8)
        traza = [t for t in self.diag["traza"] if t["modo"] == "viaje"]
        self.assertEqual(len(traza),24)
        self.assertTrue(all(t["roles_viaje"]==8 for t in traza))

    def test_estudio_vivo_afinacion(self):
        a=copy.deepcopy(self.a)
        base=estudio.Estudio(a)
        p=next(p for p in a["pistas"] if p["id"]=="sec0")
        self.assertFalse(p["mute"])
        p["afinacion"]=-12
        b=estudio.Estudio(estudio.validar(a))
        flat=lambda e:sorted((t,rt,ch,n,v,d) for t,es in e.eventos.items() for rt,ch,n,v,d in es)
        expected=sorted((t,rt,ch,max(0,n-12) if rt==p["salida"] and ch==p["canal"]-1 else n,v,d) for t,rt,ch,n,v,d in flat(base))
        self.assertEqual(flat(b),expected)
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(exportar,"_carpeta",lambda:Path(tmp)):
                file,_=exportar.exportar_vivo(b.arreglo)
                v=vivo.Vivo();v.setlist=[{"archivo":file}];v.cargar(0)
                self.assertEqual(flat(v),flat(b))

    def test_rutas(self):
        cfg=copy.deepcopy(self.cfg)
        cfg["secuencia"][0].update(salida=cfg["bajo"]["salida"],canal=cfg["bajo"]["canal"])
        cfg["secuencia"]=cfg["secuencia"][:2]
        pistas=c._pistas(cfg,self.plan)
        for pid in ("sec0","sec7"):
            p=next(p for p in pistas if p["id"]==pid)
            self.assertTrue(p["mute"])
            self.assertEqual(p["salida"],"")

if __name__=="__main__": unittest.main()
