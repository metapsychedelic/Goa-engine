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
            psicodelia=80, hipnosis=85, complejidad=60, climax=2,
            acompanamiento=0,transiciones=0,ambientacion=0,armonia_variada=False)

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


    def test_fraseo_ab(self):
        a,p,d=c.generar(self.cfg,dict(OPTS,evolucion=0,dialogo=0))
        # Con ambas capas a cero, mismo material de la versión 0.210.
        self.assertEqual(sum(d["notas"].values()),10105)
        self.assertEqual(d["clips"],118)
        self.assertEqual([s["compases"] for s in p["secciones"]],
                         [s["compases"] for s in self.plan["secciones"]])
        for s,t in zip(p["secciones"],self.plan["secciones"]):
            self.assertEqual((s["seed"],s["seeds"],s["armonia"]),(t["seed"],t["seeds"],t["armonia"]))
        def eventos(arreglo,pid):
            return sorted((r["desde"]*6+t,n,v,d) for r in arreglo["regiones"] if r["pista"]==pid
                          for t,n,v,d in arreglo["clips"][r["clip"]]["notas"])
        for pid in ("sec0","bajo","pads","bateria"):
            self.assertEqual(eventos(a,pid),eventos(self.a,pid),pid)
        antes=d["fraseo"]; despues=self.diag["fraseo"]
        self.assertEqual(despues["lead_compases"],8)
        self.assertLess(despues["lead_notas"],antes["lead_notas"])
        self.assertLess(despues["ataques_compartidos"]/despues["celdas_acompanamiento"],
                        antes["ataques_compartidos"]/antes["celdas_acompanamiento"])
        self.assertGreater(despues["voces_por_compas"],antes["voces_por_compas"])

    def test_reabrir_version_1(self):
        p=c.planificar(dict(OPTS,evolucion=0,dialogo=0))
        p["version"]=1
        del p["opciones"]["evolucion"]; del p["opciones"]["dialogo"]
        for k in ("acompanamiento","transiciones","ambientacion","armonia_variada","usar_transiciones"): p["opciones"].pop(k,None)
        recuperado=c.validar_meta(p)
        self.assertEqual(recuperado["version"],c.VERSION)
        self.assertEqual(recuperado["opciones"]["evolucion"],0)
        self.assertEqual(recuperado["opciones"]["dialogo"],0)
        self.assertEqual(recuperado["secciones"],c.planificar(dict(OPTS,evolucion=0,dialogo=0))["secciones"])

    def test_orquestacion_solo_edita_midi_existente(self):
        # Fixture de notas artificiales para aislar la capa de fraseo, sin tocar Motor.
        p=self.plan
        notas={pid:[[t,60+i,90,5] for t in range(0,240*96,6)] for i,pid in enumerate(c.IDS)}
        notas["bajo"]=[[0,27,95,6]]
        antes=copy.deepcopy(notas)
        nuevas=c._orquestar(p,notas)
        self.assertEqual(notas,antes)
        self.assertEqual(nuevas["sec0"],notas["sec0"])
        self.assertEqual(nuevas["bajo"],notas["bajo"])
        for pid in c.IDS[1:]:
            originales={(t,n):d for t,n,v,d in notas[pid]}
            self.assertTrue(all((t,n) in originales and 1<=v<=127 and 1<=d<=originales[t,n]
                                for t,n,v,d in nuevas[pid]))
        # Un usuario puede desactivar ambas capas.
        p0=c.planificar(dict(OPTS,evolucion=0,dialogo=0))
        self.assertEqual(c._orquestar(p0,notas),notas)

    def test_estilos_extremos(self):
        for estilo in c.ESTILOS:
            for largo,picos in ((64,1),(64,2),(384,2)):
                a,p,d=c.generar(self.cfg,dict(OPTS,estilo=estilo,compases=largo,climax=picos,
                                              evolucion=100,dialogo=100))
                self.assertEqual(sum(q["compases"] for q in a["partes"]),largo)
                self.assertEqual(len(d["traza"]),largo)
                self.assertTrue(all(t+dur<=clip["compases"]*96
                                    for clip in a["clips"].values() for t,n,v,dur in clip["notas"]))
                self.assertTrue(all(len(f["ventanas"])==len(f["frases"]) for f in p["secciones"]))
                for f in p["secciones"]:
                    for voces,frase in zip(f["ventanas"],f["frases"]):
                        self.assertIn(frase["foco"],voces)
                        if frase["respuesta"]:
                            self.assertIn(frase["respuesta"],voces)
                            self.assertNotEqual(frase["foco"],frase["respuesta"])


    def test_transiciones_nativas(self):
        opts=dict(OPTS,transiciones=75,ambientacion=35,acompanamiento=65,armonia_variada=True,
                  secciones={"mantra":{"transicion":"drop","bombo":False,"pasos":8},
                             "memoria":{"transicion":"rise_largo","fill":"caja","bombo":True}})
        a,p,d=c.generar(self.cfg,opts)
        self.assertTrue(a["transiciones"])
        self.assertTrue(d["notas"]["fx"]>0 and d["notas"]["texturas"]>0)
        tr=next(t for t in a["transiciones"] if t["hasta"]==next(s["desde"] for s in p["secciones"] if s["id"]=="pico1")*16)
        B=tr["hasta"]*6; A=tr["desde"]*6
        self.assertEqual(tr["receta"],"drop")
        self.assertFalse(tr["bateria"]["bombo"])
        e=estudio.Estudio(a)
        self.assertFalse(any(e.eventos.get(t) for t in range(A,B)))
        self.assertFalse(any(x[0]=="bateria" and x[2]==60 for x in e.eventos.get(B,[])))
        self.assertFalse(any(e.mensajes.values()))
        # Mismo tema con check activado: exactamente un bombo en el uno.
        t=dict(tr);t["bateria"]=dict(tr["bateria"],bombo=True)
        b=copy.deepcopy(a);b["transiciones"]=[t if x["id"]==tr["id"] else x for x in b["transiciones"]]
        f=estudio.Estudio(b)
        self.assertEqual(sum(x[0]=="bateria" and x[2]==60 for x in f.eventos.get(B,[])),1)
        self.assertEqual(c.planificar(dict(opts,usar_transiciones=False))["transiciones"],[])
        self.assertEqual(estudio.validar(a),a)

    def test_tom_kit_nativo(self):
        # En un kit real con nota tom, el motor incluye esa fila en el fill.
        a={"tema":{"tonica":"D#"},"transiciones":[{"id":"tom","desde":0,"hasta":16,
           "receta":"redoble_crash","seed":8,"hueco":["bateria"],
           "bateria":{"on":True,"pista":"bateria","fill":"mezcla","voces":["tom"],"crash":-1,"bombo":False,"respiro":2}}]}
        a["transiciones"]=estudio.validar_transiciones(a["transiciones"],{"bateria"})
        p={"bateria":{"salida":"kit","canal":10,"tipo":"kit","filas":[{"papel":"bombo","nota":36},{"papel":"caja","nota":38},{"papel":"tom","nota":45}]}}
        e={96:[("kit",9,36,95,3)]}
        estudio.aplicar_transiciones(a,e,{},p,False)
        self.assertTrue(any(x[2]==45 for t,es in e.items() if t<96 for x in es))
        self.assertFalse(any(x[2]==36 for x in e[96]))
        self.assertFalse(any(e.get(t) for t in range(84,96)))

    def test_regenerar_conserva_ediciones(self):
        opts=dict(OPTS,transiciones=75,ambientacion=35,acompanamiento=65,armonia_variada=True)
        a,p,d=c.generar(self.cfg,opts)
        a["pistas"][0]["afinacion"]=-12
        a["clips"]["pico1_sec0"]["notas"][0][2]=22
        a["pistas"][0]["nivel"]=82
        a["transiciones"][0]["seed"]=1
        antes=copy.deepcopy(a)
        b,_,_=c.regenerar(self.cfg,a,{"seccion":"pico2","pista":"sec3","seed":"nueva","familia":"melodia"})
        self.assertEqual(a,antes)
        for k in ("pistas","armonia","transiciones","partes"):
            self.assertEqual(b[k],a[k])
        self.assertEqual({k:v for k,v in a["clips"].items() if k!="pico2_sec3"},
                         {k:v for k,v in b["clips"].items() if k!="pico2_sec3"})
        self.assertNotEqual(a["clips"]["pico2_sec3"]["notas"],b["clips"]["pico2_sec3"]["notas"])
        # Cambio manual de forma: rechazo explícito, no borrar nada.
        a["partes"][0]["compases"]+=4
        with self.assertRaises(ValueError):
            c.regenerar(self.cfg,a,{"seccion":"pico2","pista":"sec3"})


    def test_vivo_nuevo_tema_y_salto(self):
        a,p,d=c.generar(self.cfg,dict(OPTS,transiciones=75,ambientacion=35,acompanamiento=65,armonia_variada=True))
        e=estudio.Estudio(a)
        with tempfile.TemporaryDirectory() as tmp, patch.object(exportar,"_carpeta",lambda:Path(tmp)):
            nombre,_=exportar.exportar_vivo(a)
            v=vivo.Vivo();v.setlist=[{"archivo":nombre}];v.cargar(0)
            self.assertEqual(e.eventos,v.eventos)
            self.assertEqual(e.mensajes,v.mensajes)
            tr=[]
            v.start()
            for _ in range(120): v.tick(lambda *ev:tr.append(ev))
            v.ir_a_parte(10,"compas")
            for _ in range(96): v.tick(lambda *ev:tr.append(ev))
            self.assertEqual(v.parte_actual()[0],10)
            v.stop(lambda *ev:tr.append(ev))
            self.assertFalse(v.sonando)
            self.assertEqual(collections.Counter(x[:1]+x[2:4] for x in tr if x[1]=="note_on"),
                             collections.Counter(x[:1]+x[2:4] for x in tr if x[1]=="note_off"))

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
