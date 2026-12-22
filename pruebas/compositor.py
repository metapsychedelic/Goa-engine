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
            acompanamiento=0,transiciones=0,ambientacion=0,armonia_variada=False,
            fraseo_musical=False,inspiracion_biblioteca=False,impactos=False)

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
        # Fixture actualizado tras la auditoría del pad: la guía usa las
        # clases efectivas y las ligaduras se conservan al dividir clips.
        # Los checks A/B de las capas editoriales de abajo siguen intactos.
        self.assertEqual(sum(d["notas"].values()),10066)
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

    def test_biblioteca_perfil_congelado(self):
        clip={"tipo":"riff","compases":2,"voces":{"alta":[[i,1,0,0,0,90] for i in (0,3,6,8,16,19,22,24)]}}
        opts=dict(OPTS,fraseo_musical=True,inspiracion_biblioteca=True,acompanamiento=65)
        with patch("goa.biblioteca.cargar",return_value={"clips":[clip]}):
            plan=c.planificar(opts)
        self.assertEqual(plan["opciones"]["perfil_biblioteca"]["riff"],[1,25,50,0,100,8,25])
        with patch("goa.biblioteca.cargar",return_value={"clips":[]}):
            self.assertEqual(c.validar_meta(plan),plan)
            self.assertEqual(c.planificar(opts)["opciones"]["perfil_biblioteca"],{})
        self.assertEqual(c.planificar(dict(opts,inspiracion_biblioteca=False))["opciones"]["perfil_biblioteca"],{})
        sin=c.planificar(dict(opts,inspiracion_biblioteca=False,peso_biblioteca=0))
        cero=c.planificar(dict(opts,perfil_biblioteca=plan["opciones"]["perfil_biblioteca"],peso_biblioteca=0))
        self.assertEqual(c.config_simulada(sin),c.config_simulada(cero))
        self.assertIn(plan["voz_biblioteca"],("contra","acido"))
        manual=c.planificar(dict(opts,perfil_biblioteca=plan["opciones"]["perfil_biblioteca"],voz_biblioteca="contra"))
        self.assertEqual(manual["voz_biblioteca"],"contra")
        sec=manual["secciones"][2]
        for i,rol in enumerate(c.ROLES):
            m,b={},{}
            c._perfil(m,manual,sec,i);c._perfil(b,sin,sec,i)
            if rol!="contra": self.assertEqual(m,b,rol)
        self.assertNotEqual(c.planificar(dict(opts,perfil_biblioteca=plan["opciones"]["perfil_biblioteca"],voz_biblioteca="lead"))["voz_biblioteca"],"lead")


    def test_fraseo_y_transiciones_contextuales_v4(self):
        opts=dict(OPTS,fraseo_musical=True,impactos=True,transiciones=75,
                  acompanamiento=65,ambientacion=35,armonia_variada=True)
        a,p,d=c.generar(self.cfg,opts)
        imp=next(x for x in a["pistas"] if x["id"]=="impacto")
        self.assertTrue(imp["mute"]);self.assertFalse(imp["salida"])
        imp.update(salida="impacto",canal=16,mute=False)
        e=estudio.Estudio(a)
        golpes=[t for t,es in e.eventos.items() for x in es if x[0]=="impacto" and x[2]==49]
        esperados=[tr["hasta"]*6 for tr in a["transiciones"] if tr["fx"]["on"]]
        self.assertEqual(sorted(golpes),sorted(esperados))
        self.assertTrue(golpes);self.assertFalse(any(x[2]==49 for es in e.eventos.values() for x in es if x[0]=="bateria"))
        rises=[tr for tr in a["transiciones"] if tr["receta"]=="rise_largo"]
        self.assertEqual(len(rises),2)
        self.assertNotEqual(rises[0]["bateria"]["fill"],rises[1]["bateria"]["fill"])
        self.assertTrue(all(t["pivote"]["on"] for t in rises))
        for pid in ("sec2","sec3","sec7"):
            ns=sorted((t,x[2],x[4]) for t,es in e.eventos.items() for x in es if x[0]==pid)
            self.assertTrue(ns)
            self.assertTrue(all(t%6==0 and n<=88 for t,n,d in ns))
            self.assertTrue(all(t+d<=u for (t,n,d),(u,m,f) in zip(ns,ns[1:])))
        self.assertEqual(estudio.validar(a),a)
        b,_,_=c.generar(self.cfg,opts,a)
        self.assertEqual(next(x for x in b["pistas"] if x["id"]=="impacto")["salida"],"impacto")
        with tempfile.TemporaryDirectory() as tmp, patch.object(exportar,"_carpeta",lambda:Path(tmp)):
            nombre,_=exportar.exportar_vivo(a)
            v=vivo.Vivo();v.setlist=[{"archivo":nombre}];v.cargar(0)
            self.assertEqual(e.eventos,v.eventos)

    def test_transicion_v4_bombo_manual(self):
        opts=dict(OPTS,fraseo_musical=True,impactos=True,transiciones=75,
                  secciones={"mantra":{"transicion":"drop","bombo":False,"pasos":8}})
        a,p,d=c.generar(self.cfg,opts)
        tr=next(t for t in a["transiciones"] if t["hasta"]==next(s["desde"] for s in p["secciones"] if s["id"]=="pico1")*16)
        e=estudio.Estudio(a);B=tr["hasta"]*6
        self.assertFalse(tr["bateria"]["bombo"])
        self.assertFalse(any(x[0]=="bateria" and x[2]==60 for x in e.eventos.get(B,[])))
        self.assertNotIn("pads",tr["hueco"])

    def test_kit_ya_configurado(self):
        cfg=copy.deepcopy(self.cfg)
        cfg["kit"].update(activo=True,salida="mc101-test",canal=6,nota_crash=57,nota_reverso=61)
        cfg["secuencia"][0].update(salida="mc101-test",canal=6)
        opts=dict(OPTS,fraseo_musical=True,impactos=True,transiciones=75,impacto_nota=49)
        a,p,d=c.generar(cfg,opts)
        imp=next(x for x in a["pistas"] if x["id"]=="impacto")
        self.assertEqual((imp["salida"],imp["canal"],imp["tipo"],imp["mute"]),("mc101-test",6,"kit",False))
        self.assertEqual(p["opciones"]["impacto_nota"],57)
        self.assertEqual(next(x for x in imp["filas"] if x["nombre"]=="Crash")["nota"],57)
        self.assertTrue(next(x for x in a["pistas"] if x["id"]=="sec0")["mute"])
        e=estudio.Estudio(a)
        golpes=[(t,x[2]) for t,es in e.eventos.items() for x in es if x[0]=="mc101-test"]
        self.assertEqual(sorted(golpes),sorted((tr["hasta"]*6,57) for tr in a["transiciones"] if tr["fx"]["on"]))
        self.assertTrue(golpes)
        self.assertEqual(c.validar_meta(p),p)
        b,_,_=c.generar(cfg,dict(opts,usar_kit_impacto=False))
        self.assertTrue(next(x for x in b["pistas"] if x["id"]=="impacto")["mute"])
        cfg["bajo"].update(salida="mc101-test",canal=6)
        b,_,_=c.generar(cfg,opts)
        self.assertTrue(next(x for x in b["pistas"] if x["id"]=="impacto")["mute"])

    def test_ragas_nativas_y_adornos(self):
        from goa import raga
        from goa.escalas import Tonalidad, nombre_a_clase
        for modo,esc in c.ESCALAS_RAGA.items():
            p=c.planificar(dict(OPTS,raga=modo,ornamentos=75))
            self.assertEqual(p["opciones"]["escala"],esc)
            self.assertEqual(Tonalidad("D",esc).intervalos,raga.RAGAS[modo]["escala"])
            self.assertEqual(c.config_simulada(p)["musica"]["escala"],esc)
            self.assertEqual(c.validar_meta(p),p)
        opts=dict(OPTS,compases=96,raga="bhairav",tonica="D",ornamentos=78,fraseo_musical=True,
                  variacion_bombo=85,transiciones=0,armonia_variada=True)
        a,p,d=c.generar(self.cfg,opts)
        e=estudio.Estudio(a)
        self.assertTrue(next(x for x in a["pistas"] if x["id"]=="sec3")["fin"]["activo"])
        self.assertTrue(next(x for x in a["pistas"] if x["id"]=="sec5")["fin"]["activo"])
        for t,es in e.eventos.items():
            for rt,ch,n,v,d in es:
                if rt in c.IDS+("bajo","pads","llamada","respuesta"):
                    self.assertIn((n-nombre_a_clase("D"))%12,raga.RAGAS["bhairav"]["escala"],(rt,t,n))
        for pid in ("sec2","sec3","sec7"):
            ns=sorted((t,x[4]) for t,es in e.eventos.items() for x in es if x[0]==pid)
            self.assertTrue(all(t+d<=u for (t,d),(u,_) in zip(ns,ns[1:])),pid)
        extra={t for t,es in e.eventos.items() if t%24 and any(x[0]=="bateria" and x[2]==60 for x in es)}
        bajo={t for t,es in e.eventos.items() if any(x[0]=="bajo" for x in es)}
        self.assertTrue(extra)
        self.assertFalse(extra & bajo)
        self.assertFalse(any(x[1]=="pitchwheel" for ms in e.mensajes.values() for x in ms))

    def test_niveles_transicion(self):
        opts=dict(OPTS,fraseo_musical=True,impactos=True,transiciones=75,nivel_redoble=60,nivel_crash=50)
        a,p,d=c.generar(self.cfg,opts)
        imp=next(x for x in a["pistas"] if x["id"]=="impacto")
        imp.update(salida="impacto",canal=16,mute=False)
        e=estudio.Estudio(a)
        self.assertTrue(any(x[0]=="impacto" for es in e.eventos.values() for x in es))
        self.assertTrue(all(x[3]==55 for es in e.eventos.values() for x in es if x[0]=="impacto"))
        for tr in a["transiciones"]:
            if tr["receta"]=="rise_largo":
                self.assertTrue(all(x[3]<=76 for t,es in e.eventos.items() if tr["desde"]*6<=t<tr["hasta"]*6 for x in es if x[0]=="bateria"))
        self.assertEqual(estudio.validar(a),a)

    def test_narrativa_raga_identidad_y_migracion(self):
        from goa import raga_narrativa as rn
        o=dict(OPTS,raga="bhairav",raga_narrativa=True,compases=96)
        p=c.planificar(o)
        m=p["motivos_raga"]
        self.assertEqual(m,rn.motivos("bhairav",p["opciones"]["seed"]))
        self.assertNotEqual(m["A"],m["B"])
        self.assertNotEqual(m["metro"],m["metro_B"])
        self.assertEqual(m["A"][:5],m["A2"][:5])
        self.assertEqual(m["B"][:5],m["B2"][:5])
        self.assertEqual(m["centros"],[1,5])
        self.assertEqual(c.validar_meta(p),p)
        anterior=c.planificar(dict(o,raga_narrativa=False))
        anterior["version"]=5
        anterior["opciones"].pop("raga_narrativa")
        self.assertFalse(c.validar_meta(anterior)["opciones"]["raga_narrativa"])
        self.assertFalse(c.planificar(dict(o,raga_narrativa=False)).get("motivos_raga"))

    def test_narrativa_preserva_voces_y_modos(self):
        from goa import raga_narrativa as rn
        p=c.planificar(dict(OPTS,raga="bhairav",raga_narrativa=True,compases=96))
        s=p["secciones"][0]
        s["armonia"]="solo_pad"
        p["opciones"]["secciones"][s["id"]]={"voces":{"lead":{"familia":"riff"}}}
        p["voz_biblioteca"]="contra"
        for t in p["secciones"][1:]: t["armonia"]="pad_guia"
        ids={v:k for k,v in p["roles"].items()}
        t=p["secciones"][1]["desde"]*96
        notas={k:[[0,60,90,6],[t,65,90,18],[t,69,90,18]] for k in ids.values()}
        resultado=rn.componer(p,notas,2)
        for rol in ("lead","contra"):
            self.assertEqual(resultado[ids[rol]],notas[ids[rol]])
        for k in ids.values():
            self.assertEqual([n for n in resultado[k] if n[0]>=t],notas[k][1:])

    def test_desarrollo_integracion(self):
        from goa.escalas import Tonalidad, nombre_a_clase
        opts=dict(OPTS,compases=224,raga="bhairav",tonica="D",seed="SA-BHAIRAV-136-224",
                  fraseo_musical=True,desarrollo=85,memoria_motivos=100,armonia_variada=True)
        a,p,d=c.generar(self.cfg,opts)
        self.assertEqual(c.validar_meta(p),p)
        self.assertEqual(len(d["desarrollo"]),56)
        self.assertGreater(sum(bool(x["cambios"]) for x in d["desarrollo"]),30)
        self.assertTrue(any(x["retornos"] for x in d["desarrollo"]))
        b,_,_=c.generar(self.cfg,dict(opts,desarrollo=0))
        e,eb=estudio.Estudio(a),estudio.Estudio(b)
        for rt in ("bajo","pads","bateria","sec0"):
            ev=lambda x:sorted((t,n,v,d) for t,es in x.eventos.items() for r,ch,n,v,d in es if r==rt)
            self.assertEqual(ev(e),ev(eb),rt)
        self.assertNotEqual(e.eventos,eb.eventos)
        esc=Tonalidad("D","doble_armonica").intervalos
        for t,es in e.eventos.items():
            for rt,ch,n,v,dur in es:
                if rt in c.IDS: self.assertIn((n-nombre_a_clase("D"))%12,esc)
        for rt in ("sec2","sec3","sec7","bajo"):
            ns=sorted((t,d) for t,es in e.eventos.items() for r,ch,n,v,d in es if r==rt)
            self.assertTrue(all(t+d<=u for (t,d),(u,_) in zip(ns,ns[1:])),rt)
        p6=copy.deepcopy(p);p6["version"]=6;p6["opciones"].pop("desarrollo")
        self.assertEqual(c.validar_meta(p6)["opciones"]["desarrollo"],0)

    def test_desarrollo_guia_y_proteccion(self):
        from goa import desarrollo
        o=dict(OPTS,compases=96,desarrollo=90,memoria_motivos=100,viaje_climax="pico1",
               secciones={"pico2":{"armonia":"pad_guia"},"entrada":{"voces":{"arp":{"familia":"arpegio"}}}})
        p=c.planificar(o)
        self.assertEqual(next(s for s in p["secciones"] if s["id"]=="pico1")["armonia"],"viaje")
        self.assertEqual(next(s for s in p["secciones"] if s["id"]=="pico2")["armonia"],"pad_guia")
        # Directamente sobre los eventos de la misma simulación, sin cambiar
        # ventanas ni semillas del generador por apagar la capa.
        q=copy.deepcopy(p)
        for sec in q["secciones"]: sec["desarrollo"]=[]
        notas,_=c.simular(q)
        esc=__import__("goa.escalas",fromlist=["Tonalidad"]).Tonalidad(p["opciones"]["tonica"],p["opciones"]["escala"]).intervalos
        resultado=desarrollo.componer(p,notas,esc,3)
        for sec in p["secciones"]:
            ini=sec["desde"]*96;fin=ini+sec["compases"]*96
            if sec["armonia"]=="solo_pad": continue
            for k in c.IDS:
                aa={(t,n%12) for t,n,v,d in notas.get(k,[]) if ini<=t<fin}
                bb={(t,n%12) for t,n,v,d in resultado.get(k,[]) if ini<=t<fin}
                self.assertTrue(bb<=aa,(sec["id"],k))
        s=next(s for s in p["secciones"] if s["id"]=="entrada")
        ini=s["desde"]*96;fin=ini+s["compases"]*96
        self.assertEqual([n for n in notas["sec2"] if ini<=n[0]<fin],[n for n in resultado["sec2"] if ini<=n[0]<fin])
        self.assertEqual(resultado,desarrollo.componer(p,notas,esc,3))

    def test_desarrollo_curvas_vivo(self):
        o=dict(OPTS,compases=64,desarrollo=80,curvas_desarrollo={"arp":{"cc":74,"min":30,"max":90},"lead":{"cc":0},"pads":{"cc":123}})
        a,p,d=c.generar(self.cfg,o)
        self.assertEqual(set(p["opciones"]["curvas_desarrollo"]),{"arp"})
        arp=next(x for x in a["pistas"] if x["id"]=="sec2")
        self.assertEqual(set(arp["auto"]),{"74"})
        self.assertTrue(all(30<=v<=90 for _,v in arp["auto"]["74"]))
        self.assertTrue(all(not x["auto"] for x in a["pistas"] if x["id"]!="sec2"))
        e=estudio.Estudio(a)
        self.assertTrue(e.autos)
        with tempfile.TemporaryDirectory() as tmp, patch.object(exportar,"_carpeta",lambda:Path(tmp)):
            nombre,_=exportar.exportar_vivo(a)
            v=vivo.Vivo();v.setlist=[{"archivo":nombre}];v.cargar(0)
            self.assertEqual(v.autos,e.autos)
            self.assertEqual(v.eventos,e.eventos)
        b,_,_=c.regenerar(self.cfg,a,{"seccion":"pico1","pista":"sec2","seed":"nueva"})
        self.assertEqual(b["pistas"],a["pistas"])

    def test_desarrollo_estilos(self):
        for estilo in c.ESTILOS:
            a,p,d=c.generar(self.cfg,dict(OPTS,estilo=estilo,compases=64,
                   desarrollo=85,memoria_motivos=100,fraseo_musical=True,climax=1))
            self.assertEqual(len(d["desarrollo"]),16)
            self.assertTrue(any(x["cambios"] for x in d["desarrollo"]))
            self.assertEqual(estudio.validar(a),a)

    def test_perfiles_goa_diferencias(self):
        opts=dict(OPTS,compases=240,bpm=145,tonica="D",seed="GOA-DOS-HORIZONTES-217",
                  complejidad=72,desarrollo=82,memoria_motivos=95,fraseo_musical=True,
                  ambientacion=48,armonia_variada=True,variacion_bombo=35)
        resultados={}
        for perfil in ("clasico","new"):
            a,p,d=c.generar(self.cfg,dict(opts,perfil_goa=perfil))
            self.assertEqual(c.validar_meta(p),p)
            self.assertEqual(p["opciones"]["compases"],240)
            self.assertEqual(p["motivos_goa"]["perfil"],perfil)
            self.assertNotEqual(p["motivos_goa"]["ritmo_A"],p["motivos_goa"]["ritmo_B"])
            self.assertNotEqual(p["motivos_goa"]["A"][-1],p["motivos_goa"]["A2"][-1])
            e=estudio.Estudio(a)
            for rt in ("sec2","sec3","sec7","bajo"):
                ns=sorted((t,d) for t,es in e.eventos.items() for r,ch,n,v,d in es if r==rt)
                self.assertTrue(all(t+d<=u for (t,d),(u,_) in zip(ns,ns[1:])),(perfil,rt))
            extra={t for t,es in e.eventos.items() if t%24 and any(x[0]=="bateria" and x[2]==60 for x in es)}
            bajo={t for t,es in e.eventos.items() if any(x[0]=="bajo" for x in es)}
            self.assertFalse(extra&bajo)
            from goa.escalas import Tonalidad
            esc=Tonalidad("D",p["opciones"]["escala"]).intervalos
            self.assertTrue(all((n-2)%12 in esc for es in e.eventos.values() for r,ch,n,v,d in es if r in c.IDS))
            resultados[perfil]=(a,p,d,e)
        a,p,d,e=resultados["clasico"]; b,q,z,f=resultados["new"]
        self.assertNotEqual(e.eventos,f.eventos)
        self.assertIn("trote",{s["bajo"] for s in p["secciones"]})
        self.assertIn("fullon",{s["bajo"] for s in q["secciones"]})
        self.assertGreater(z["notas"]["bajo"],d["notas"]["bajo"])
        self.assertGreater(z["notas"]["sec4"],d["notas"]["sec4"])
        self.assertGreater(sum(s["compases"] for s in q["secciones"] if s["tipo"]=="climax"),sum(s["compases"] for s in p["secciones"] if s["tipo"]=="climax"))
        self.assertNotEqual([s["compases"] for s in p["secciones"]],[s["compases"] for s in q["secciones"]])
        self.assertEqual(c.generar(self.cfg,dict(opts,perfil_goa="clasico"))[0],a)
        an=c.planificar(opts);an["version"]=7;an["opciones"].pop("perfil_goa")
        self.assertEqual(c.validar_meta(an)["opciones"]["perfil_goa"],"")

    def test_perfiles_goa_raga_y_manual(self):
        from goa import perfiles_goa
        from goa.escalas import Tonalidad
        opts=dict(OPTS,compases=96,perfil_goa="new",tonica="D",desarrollo=0,
                  secciones={"pico2":{"armonia":"solo_pad","bajo":"offbeat"},"entrada":{"voces":{"arp":{"familia":"riff"}}}})
        p=c.planificar(opts)
        pico=next(s for s in p["secciones"] if s["id"]=="pico2")
        self.assertEqual((pico["armonia"],pico["bajo"]),("solo_pad","offbeat"))
        q=copy.deepcopy(p)
        # Simulate from the same native plan, without the melodic editorial pass.
        with patch.object(perfiles_goa,"componer",side_effect=lambda plan,ns,*args:ns):
            notas,_=c.simular(q)
        resultado=perfiles_goa.componer(p,notas,Tonalidad("D",p["opciones"]["escala"]).intervalos,2)
        s=next(s for s in p["secciones"] if s["id"]=="entrada")
        ini=s["desde"]*96;fin=ini+s["compases"]*96
        self.assertEqual([n for n in notas.get("sec2",[]) if ini<=n[0]<fin],[n for n in resultado.get("sec2",[]) if ini<=n[0]<fin])
        for k in ("bajo","bateria","pads"):
            self.assertEqual(notas[k],resultado[k])
        a,r,d=c.generar(self.cfg,dict(opts,raga="bhairav",raga_narrativa=True))
        self.assertTrue(r["motivos_raga"])
        self.assertFalse(r.get("motivos_goa"))
        self.assertEqual(estudio.validar(a),a)

    def test_integridad_capas(self):
        from goa import desarrollo
        o=dict(OPTS,preservar_frases=True,fraseo_musical=True,desarrollo=82,dialogo=90,compases=64)
        p=c.planificar(o)
        t=p["secciones"][1]["desde"]*96
        notas={pid:[[t,60,90,9],[t,67,91,13],[t+6,62,80,8]] for pid in c.IDS}
        res=c._orquestar(p,notas)
        for pid in notas:
            self.assertEqual([(n[0],n[1],n[3]) for n in notas[pid]],[(n[0],n[1],n[3]) for n in res[pid]])
        ns=[[192+i*6,60+i%3,90,9] for i in range(12)]
        for op in ("fragmento","cadencia"):
            v=desarrollo._transformar(ns,op,0,384,85,True,[0,2,3,5,7,8,10],0,True,True)
            self.assertEqual([(n[0],n[1],n[3]) for n in v],[(n[0],n[1],n[3]) for n in ns])
        _,_,diag=c.generar(self.cfg,o)
        self.assertTrue(all(a==b for a,b in diag["integridad_frases"].values()))

    def test_obertura_estudio(self):
        from goa import obertura
        from goa.escalas import Tonalidad
        tonal=Tonalidad("D","frigio")
        firmas=set()
        for tipo in obertura.PALETAS_ESTUDIO:
            for largo in (4,16,32):
                op=dict(OPTS,obertura_tipo=tipo,obertura_seed="intro-test",obertura_forma="crece")
                spec=obertura.plan_estudio(c.opciones(op),dict(armonia="solo_pad",bajo="none",seed="z",compases=largo,desde=0))
                clips=obertura.clips_estudio(spec,tonal)
                self.assertEqual(clips,obertura.clips_estudio(spec,tonal))
                self.assertTrue(clips["cuerdas"])
                self.assertTrue(all(0<=t<t+d<=largo*96 for ns in clips.values() for t,n,v,d in ns))
                self.assertTrue(all((n-tonal.tonica)%12 in tonal.intervalos for k,ns in clips.items() if k!="percusion" for t,n,v,d in ns))
                self.assertTrue(all(n in (62,65) for t,n,v,d in clips["percusion"]))
                if largo==16: firmas.add(repr(clips))
        self.assertGreater(len(firmas),2)
        o=dict(OPTS,obertura_tipo="espacial",preservar_frases=True,compases=64,fraseo_musical=True)
        a,p,d=c.generar(self.cfg,o)
        self.assertIn("obertura",p)
        self.assertFalse(p["secciones"][0]["desarrollo"])
        self.assertFalse(any(t["hasta"]==p["secciones"][0]["compases"]*16 for t in p["transiciones"]))
        self.assertFalse(any(n[1] in (60,64) for n in a["clips"].get("portal_bateria",{}).get("notas",[])))
        old=c.validar_meta(dict(version=8,opciones=OPTS))
        self.assertFalse(old["opciones"]["preservar_frases"])
        self.assertNotIn("obertura",old)

    def test_color_tonal_independiente(self):
        op=dict(OPTS,perfil_goa="clasico",color_tonal="auto",raga="")
        escalas={c.planificar(dict(op,seed=str(i)))["opciones"]["escala"] for i in range(16)}
        self.assertEqual(escalas,{"menor","frigio","dorico"})
        p=c.planificar(dict(op,color_tonal="dorico"))
        self.assertEqual(p["opciones"]["escala"],"dorico")
        self.assertEqual(c.validar_meta(p),p)
        self.assertEqual(c.planificar(dict(op,color_tonal="dorico",raga="bhairav"))["opciones"]["escala"],"doble_armonica")
        old=c.validar_meta(dict(version=9,opciones=OPTS))
        self.assertEqual(old["opciones"]["escala"],"menor_armonica")
        self.assertFalse(old["opciones"]["bajo_definido"])

    def test_articulacion_bajo_definido(self):
        op=dict(OPTS,compases=64,perfil_goa="clasico",preservar_frases=True,fraseo_musical=True,
                color_tonal="menor",variacion_bombo=0,usar_transiciones=False)
        a,p,d=c.generar(self.cfg,dict(op,bajo_definido=False))
        b,q,e=c.generar(self.cfg,dict(op,bajo_definido=True))
        for sec in q["secciones"]:
            cid=sec["id"]+"_bajo"
            if cid not in b["clips"]:continue
            viejo=a["clips"][cid]["notas"]; nuevo=b["clips"][cid]["notas"]
            self.assertEqual([n[:3] for n in viejo],[n[:3] for n in nuevo])
            self.assertTrue(all(n[3]<=m[3] for n,m in zip(nuevo,viejo)))
            if sec["bajo"]=="offbeat": self.assertEqual({n[0]%24 for n in nuevo},{12})
            if sec["bajo"]=="rolling": self.assertEqual({n[0]%24 for n in nuevo},{6,12,18})

    def test_lead_riff_melodico(self):
        from goa import perfiles_goa
        m=perfiles_goa.motivos("lead", "clasico",True)
        pos,grados=m["ritmo_A"],m["A"]
        r=perfiles_goa.riff_melodico(pos,grados,"lead",0,True)
        self.assertTrue(set(zip(pos,grados)).issubset({(t,n) for t,n,d,v in r}))
        self.assertTrue(any(d<=5 for t,n,d,v in r))
        self.assertTrue(any(d>=12 for t,n,d,v in r))
        self.assertTrue(all(a[0]*6+a[2]<=b[0]*6 for a,b in zip(r,r[1:])))
        self.assertEqual(r,perfiles_goa.riff_melodico(pos,grados,"lead",0,True))

    def test_entradas_intro_y_rejilla(self):
        o=dict(OPTS,perfil_goa="new",compases=240,intro_compases=24,obertura_tipo="espacial",
               entradas_preparadas=True,lead_hibrido=True,rejilla_recta=True,preservar_frases=True,
               fraseo_musical=True,transiciones=75,acompanamiento=100)
        a,p,d=c.generar(self.cfg,o)
        self.assertEqual(p["secciones"][0]["compases"],24)
        self.assertEqual(sum(s["compases"] for s in p["secciones"]),240)
        tr=next(t for t in p["transiciones"] if t["hasta"]==24*16)
        self.assertTrue(tr["sinte"]["on"] and tr["bateria"]["on"])
        self.assertTrue(any(t["id"].startswith("en") for t in p["transiciones"]))
        self.assertTrue(all("tresillo" not in s["perfiles"].values() for s in p["secciones"]))
        self.assertEqual(c.planificar(dict(o,secciones={"portal":{"transicion":"none"}}))["secciones"][0]["compases"],24)
        self.assertFalse(any(t["hasta"]==24*16 for t in c.planificar(dict(o,secciones={"portal":{"transicion":"none"}}))["transiciones"]))
        self.assertEqual(c.planificar(dict(o,compases=64))["opciones"]["compases"],64)
        manual={"trenza":{"voces":{"espiral":{"familia":"tresillo"}}}}
        with self.assertRaises(ValueError): c.planificar(dict(o,secciones=manual))
        with self.assertRaises(ValueError): c.planificar(dict(o,secciones={"entrada":{"bajo":"tresillo"}}))
        otro=c.planificar(dict(o,rejilla_recta=False,secciones=manual))
        self.assertEqual(otro["secciones"][2]["perfiles"]["espiral"],"tresillo")
        self.assertTrue(all(t["bateria"]["recta"] for t in a["transiciones"]))
        e=estudio.Estudio(a)
        self.assertTrue(all(t%3==0 for t,ev in e.eventos.items() for r,ch,n,v,d in ev if r=="bateria"))
        from goa import beats
        for seed in range(32):
            for tipo in beats.FILLS:
                self.assertTrue(all(t%3==0 for t,n,v,d in beats.fill(tipo,16,str(seed),recta=True)))
            self.assertTrue(all(t%3==0 for t,n,v,d in beats.beat("goa",16,str(seed),recta=True)))
        self.assertFalse(c.validar_meta(dict(version=10,opciones=OPTS))["opciones"]["lead_hibrido"])

    def test_fill_ataque_unico(self):
        # Coincidencias en el remate no deben disparar dos veces el mismo drum.
        from unittest.mock import patch
        a={"tema":{"tonica":"D#"},"transiciones":[{"id":"test","desde":0,"hasta":16,
           "receta":"redoble_crash","bateria":{"on":True,"pista":"bateria","fill":"caja","crash":-1,"bombo":False}}]}
        a["transiciones"]=estudio.validar_transiciones(a["transiciones"],{"bateria"})
        pista={"id":"bateria","tipo":"bateria","salida":"bateria","canal":10,"papeles":["bombo","caja","hat","capa"]}
        eventos={}
        with patch("goa.beats.fill",return_value=[[90,62,70,2],[90,62,100,3],[90,62,90,2]]):
            estudio.aplicar_transiciones(a,eventos,{},{"bateria":pista},False)
        self.assertEqual(eventos[90],[("bateria",9,62,100,3)])

    def test_contexto_experimental(self):
        op=dict(OPTS,compases=96,perfil_goa="clasico",preservar_frases=True,
                desarrollo=75,rejilla_recta=True,afinacion={"sec2":-12})
        a,p,_=c.generar(self.cfg,op)
        b,q,_=c.generar(self.cfg,dict(op,contexto=True))
        self.assertFalse(p["opciones"]["contexto"])
        self.assertEqual(q,c.validar_meta(q))
        for cid,clip in a["clips"].items():
            if clip["motor"] in ("bajo","bateria","pads"):
                self.assertEqual(clip,b["clips"][cid])
        ns={"sec2":[[1600,95,80,4],[1606,98,85,4]]}
        original=copy.deepcopy(ns)
        c.desarrollo.registros(q,ns)
        self.assertEqual(ns,original)
        q["opciones"]["afinacion"]["sec2"]=0
        c.desarrollo.registros(q,ns)
        self.assertLess(ns["sec2"][0][1],95)
        self.assertEqual(ns["sec2"][1][1]-ns["sec2"][0][1],3)

    def test_registro_cuidado(self):
        p=c.planificar(dict(OPTS,compases=96,registro_cuidado=True))
        t=p["secciones"][1]["desde"]*96
        ns={"sec2":[[t,95,80,4],[t+6,98,85,4]]}
        p["voz_biblioteca"]="arp"
        original=copy.deepcopy(ns)
        p["opciones"]["afinacion"]["sec2"]=-12
        c.desarrollo.control_agudos(p,ns)
        self.assertEqual(ns,original)
        p["opciones"]["afinacion"]["sec2"]=0
        c.desarrollo.control_agudos(p,ns)
        delta=ns["sec2"][0][1]-95
        self.assertIn(delta,(-12,-24,-36))
        self.assertEqual(ns["sec2"],[[t,95+delta,80,4],[t+6,98+delta,85,4]])

    def test_reparto_octavas(self):
        p=c.planificar(dict(OPTS,compases=96,registro_cuidado=True))
        t=p["secciones"][1]["desde"]*96
        p["opciones"]["afinacion"]["sec2"]=1
        ns={"sec2":[[t,72,80,4]],"sec3":[[t,72,90,5]]}
        c.desarrollo.control_agudos(p,ns)
        self.assertEqual(ns["sec2"],[[t,72,80,4]])
        self.assertEqual(ns["sec3"],[[t,60,90,5]])

    def test_fractal(self):
        p=c.planificar(dict(OPTS,compases=96,fractal=85,rejilla_recta=True))
        t=p["secciones"][1]["desde"]*96
        ns={"sec2":[[t+6*i,72,80,4] for i in range(16)]}
        original=copy.deepcopy(ns)
        for k in ("rejilla_recta","fractal"):
            q=copy.deepcopy(p)
            q["opciones"][k]=0
            c.desarrollo.acentos_fractales(q,ns)
            self.assertEqual(ns,original)
        p["voz_biblioteca"]="arp"
        c.desarrollo.acentos_fractales(p,ns)
        self.assertEqual(ns,original)
        p["voz_biblioteca"]=""
        c.desarrollo.acentos_fractales(p,ns)
        self.assertNotEqual(ns,original)
        self.assertEqual([x[:2]+x[3:] for x in ns["sec2"]],[x[:2]+x[3:] for x in original["sec2"]])
        otra=copy.deepcopy(original)
        c.desarrollo.acentos_fractales(p,otra)
        self.assertEqual(ns,otra)

    def test_tejido_vivo(self):
        o=dict(OPTS,compases=96,rejilla_recta=True,registro_cuidado=True,
               motivo_comun=75,ciclos=80,fractal=80,
               curvas_desarrollo={"arp":dict(cc=74,min=35,max=86,lfo=50,periodo=8)})
        a,p,_=c.generar(self.cfg,o)
        self.assertEqual(p,c.validar_meta(p))
        e=estudio.Estudio(a)
        pts=e.curvas_mod["sec2",74]
        self.assertTrue(pts and all(35<=v<=86 for t,v in pts))
        with tempfile.TemporaryDirectory() as tmp, patch.object(exportar,"_carpeta",lambda:Path(tmp)):
            nombre,_=exportar.exportar_vivo(a)
            v=vivo.Vivo()
            v.setlist=[{"archivo":nombre}]
            v.cargar(0)
            self.assertEqual(e.eventos,v.eventos)
            self.assertEqual(e.autos,v.autos)

    def test_tejido_protecciones(self):
        p=c.planificar(dict(OPTS,compases=96,rejilla_recta=True,motivo_comun=100,ciclos=90))
        t=p["secciones"][1]["desde"]*96
        ns={"sec2":[[t+i*6,60+i%4,90,4] for i in range(32)]}
        original=copy.deepcopy(ns)
        p["voz_biblioteca"]="arp"
        c.desarrollo.tejido(p,ns)
        self.assertEqual(ns,original)
        p["voz_biblioteca"]=""
        c.desarrollo.tejido(p,ns)
        self.assertNotEqual(ns,original)
        self.assertEqual([(t,d) for t,n,v,d in ns["sec2"]],[(t,d) for t,n,v,d in original["sec2"]])
        self.assertTrue(all(60<=n<=63 for t,n,v,d in ns["sec2"]))

    def test_reparto_y_kit_ch345(self):
        cfg=copy.deepcopy(self.cfg)
        cfg["bateria"].update(salida="drums",canal=10)
        r=dict(salida="sintetizador",canal=2)
        o=dict(OPTS,compases=96,fraseo_musical=True,transiciones=90,
               reparto={"sec2":r,"sec3":r},afinacion={"sec2":-12,"sec3":2},
               kit_fills=True,kit_salida="CH345",kit_canal=8,kit_caja=44,impacto_nota=55,
               impactos=True,rejilla_recta=True,perfil_goa="clasico",
               secciones={"portal":{"transicion":"redoble_crash","fill":"caja","bombo":False}})
        a,p,d=c.generar(cfg,o)
        self.assertEqual(c.validar_meta(p),p)
        for sec in p["secciones"]:
            for vs in sec["ventanas"]:
                self.assertLessEqual(len(vs),1)
                self.assertTrue(set(vs)<={"arp","lead"})
        for pid in c.IDS:
            self.assertEqual(bool(d["notas"][pid]),pid in o["reparto"])
        a=estudio.validar(json.loads(json.dumps(a)))
        self.assertEqual([x["afinacion"] for x in a["pistas"] if x["id"] in o["reparto"]],[-12,2])
        e=estudio.Estudio(a)
        self.assertIn("aviso",[nivel for nivel,msg in exportar.chequeo(a) if "comparte salida" in msg])
        tr=next(t for t in a["transiciones"] if t["hasta"]==p["secciones"][1]["desde"]*16)
        b=tr["hasta"]*6
        self.assertTrue(any(x[:3]==("CH345",7,44) for t,es in e.eventos.items() if tr["desde"]*6<=t<b for x in es))
        self.assertFalse(any(x[:3]==("CH345",7,38) for x in e.eventos.get(b,[])))
        self.assertFalse(any(t["bateria"]["bombo"] for t in a["transiciones"]))
        self.assertTrue(any(x[:3]==("CH345",7,55) for es in e.eventos.values() for x in es))
        with self.assertRaises(ValueError):
            c.planificar(dict(o,reparto={}))
        with tempfile.TemporaryDirectory() as tmp, patch.object(exportar,"_carpeta",lambda:Path(tmp)):
            nombre,_=exportar.exportar_vivo(a)
            v=vivo.Vivo()
            v.setlist=[{"archivo":nombre}]
            v.cargar(0)
            self.assertEqual(v.eventos,e.eventos)

    def test_beat_conjunto_mc101(self):
        cfg=copy.deepcopy(self.cfg)
        cfg["bateria"].update(salida="Circuit",canal=10)
        filas=[dict(nombre=r,papel=r,nota=n) for r,n in
               (("caja",36),("bombo",38),("shaker",50),("ride",51),("perc",52),("perc2",53))]
        o=dict(OPTS,compases=96,reparto={"sec2":dict(salida="A",canal=1)},
               kit_salida="CH345",kit_canal=8,kit_fills=True,junto=dict(filas=filas),
               transiciones=90,impactos=True,impacto_nota=42,fraseo_musical=True,rejilla_recta=True,
               secciones={"mantra":dict(transicion="redoble_crash",fill="caja")})
        a,p,_=c.generar(cfg,o)
        e=estudio.Estudio(a)
        self.assertTrue(any({x[0] for x in es}>={"Circuit","CH345"} for es in e.eventos.values()))
        self.assertTrue({50,51,52,53}<={x[2] for es in e.eventos.values() for x in es if x[:2]==("CH345",7)})
        for t in a["transiciones"]:
            self.assertEqual(t["bateria"]["pista"],"impacto")
            self.assertFalse(t["bateria"]["bombo"])
            b=t["hasta"]*6
            self.assertFalse(any(x[:3]==("CH345",7,38) for x in e.eventos.get(b,[])))
            if t["bateria"]["crash"]==42:
                self.assertFalse(t["fx"]["on"])
                self.assertEqual(sum(x[:3]==("CH345",7,42) for x in e.eventos.get(b,[])),1)
            if "bateria" in t["hueco"]:
                self.assertFalse(any(x[0]=="Circuit" for i in range(t["desde"]*6,b) for x in e.eventos.get(i,[])))
        self.assertEqual(c.validar_meta(p),p)
        with tempfile.TemporaryDirectory() as tmp, patch.object(exportar,"_carpeta",lambda:Path(tmp)):
            nombre,_=exportar.exportar_vivo(a)
            v=vivo.Vivo()
            v.setlist=[{"archivo":nombre}]
            v.cargar(0)
            self.assertEqual(v.eventos,e.eventos)
        sin=c.planificar(dict(o,kit_fills=False))
        self.assertTrue(all(not t["bateria"]["on"] and not t["fx"]["on"] for t in sin["transiciones"]))

    def test_toms_seed_y_candado(self):
        filas=[dict(nombre=r,papel=r,nota=n) for r,n in
               (("caja",38),("bombo",36),("tom",45),("tom",47))]
        o=dict(OPTS,compases=96,fraseo_musical=True,rejilla_recta=True,
               kit_salida="CH345",kit_canal=8,kit_fills=True,junto=dict(filas=filas),
               secciones={"mantra":dict(transicion="redoble_crash",fill="mezcla",pasos=32)})
        a,p,_=c.generar(self.cfg,o)
        t=next(x for x in a["transiciones"] if x["bateria"]["fill"]=="mezcla")
        self.assertIn("tom",t["bateria"]["voces"])
        def muestra(seed):
            t["seed"]=seed
            e=estudio.Estudio(a)
            return tuple((i,k,w) for i,es in sorted(e.eventos.items()) if t["desde"]*6<=i<t["hasta"]*6
                         for r,ch,k,w,d in es if (r,ch)==("CH345",7))
        antes=muestra(1)
        self.assertNotEqual(antes,muestra(2))
        self.assertTrue({45,47}<={k for _,k,_ in antes})
        self.assertTrue(all(i%6==0 for i,k,w in antes))
        t["candados"]=["bateria"]
        t["semillas"]={"bateria":1}
        self.assertEqual(antes,muestra(3))

    def test_patches_compartidos(self):
        ruta=dict(salida="sin",canal=4)
        o=dict(OPTS,compases=96,reparto={"sec2":ruta,"sec3":ruta},adaptar=True,
               perfil_goa="clasico",rejilla_recta=True,preservar_frases=True)
        with self.assertRaises(ValueError):
            c.planificar(dict(o,patches_roles={"sec2":1}))
        a,p,d=c.generar(self.cfg,dict(o,patches_roles={"sec2":1,"sec3":128}))
        self.assertEqual(c.validar_meta(p),p)
        e=estudio.Estudio(a)
        pcs=sorted((t,n) for t,es in e.mensajes.items() for r,tipo,ch,n,_ in es if r=="sin" and tipo=="program_change")
        self.assertEqual({n for _,n in pcs},{0,127})
        self.assertTrue(all(x[1]!=y[1] for x,y in zip(pcs,pcs[1:])))
        for t,n in pcs:
            e.pos=t+3
            e.patch_enviado={}
            log=[]
            e._preparar(lambda *msg:log.append(msg))
            self.assertEqual([m[3] for m in log if m[:3]==("sin","program_change",3)],[n])
            self.assertFalse(any(q<t<q+dur for q,es in e.eventos.items() for r,ch,k,v,dur in es if r=="sin"))
        b,_,_=c.generar(self.cfg,o)
        self.assertFalse(any(x["patches"] for x in b["pistas"]))
        self.assertEqual(e.eventos,estudio.Estudio(b).eventos)
        with tempfile.TemporaryDirectory() as tmp, patch.object(exportar,"_carpeta",lambda:Path(tmp)):
            nombre,_=exportar.exportar_vivo(a)
            v=vivo.Vivo()
            v.setlist=[{"archivo":nombre}]
            v.cargar(0)
            self.assertEqual(v.mensajes,e.mensajes)

    def test_cierre_reparto_recupera_solo_hueco_accidental(self):
        rutas={"sec0":{"salida":"A","canal":1},"sec1":{"salida":"A","canal":1}}
        o=dict(adaptar=True,reparto=rutas,secciones={})
        s=dict(id="entrada",tipo="groove",desde=0,compases=12,
               ventanas=[["pulso"],["contra"],[]])
        p=dict(opciones=o,secciones=[s])
        notas={"sec0":[[2,60,90,400]],"sec2":[[100,70,90,4]]}
        respaldo={"sec1":[[400,64,80,12],[800,65,80,12]]}
        c._cerrar_reparto(p,notas,respaldo)
        self.assertEqual(notas["sec0"],[[2,60,90,382]])
        self.assertEqual(notas["sec1"],[[400,64,80,12]])
        self.assertEqual(notas["sec2"],[])
        self.assertFalse(any(t>=768 for ns in notas.values() for t,*_ in ns))
        self.assertEqual(respaldo["sec1"][0],[400,64,80,12])

    def test_adaptacion_instrumentos(self):
        for n in (1,2,3,5,8):
            o=dict(OPTS,compases=96,adaptar=True,reparto={k:dict(salida="A",canal=i+1) for i,k in enumerate(c.IDS[:n])})
            p=c.planificar(o)
            vs=[vs for sec in p["secciones"] for vs in sec["ventanas"]]
            self.assertTrue(all(len(v)<=n for v in vs))
            self.assertTrue(all(r in c.ROLES[:n] for v in vs for r in v))
            self.assertEqual(c.validar_meta(p),p)

    def test_motivo_y_remates(self):
        cfg=virtual()
        o=dict(OPTS,seed="TRANCE-1",perfil_goa="clasico",compases=160,intro_compases=24,
               obertura_tipo="motivo",reparto={k:dict(salida=k,canal=j+1) for j,k in enumerate(c.IDS[:4])},
               kit_fills=True,kit_salida="CH345",kit_canal=8,junto=dict(filas=estudio.FILAS_KIT),
               impacto_nota=49,kit_caja=38,fraseo_musical=True,entradas_preparadas=True,transiciones=75,
               impactos=True,adaptar=True,rejilla_recta=True,preservar_frases=True,registro_cuidado=True,
               nivel_crash=95,nivel_redoble=95,remates=True,nivel_ride=40,nivel_caja=100,nivel_bombo=105)
        a,p,_=c.generar(cfg,o)
        self.assertEqual(c.validar_meta(p),p)
        ev=estudio.Estudio(a).eventos
        b=p["secciones"][1]["desde"]*96
        def arp(inicio):
            return sorted((t-inicio,n) for t,es in ev.items() if inicio<=t<inicio+384 for r,ch,n,v,d in es if r=="sec2")
        self.assertTrue(arp(b))
        self.assertEqual(arp(b-384),arp(b))
        rides=[v for es in ev.values() for r,ch,n,v,d in es if r=="CH345" and n==51]
        self.assertTrue(rides and max(rides)<=35)
        for tr in a["transiciones"]:
            if tr["receta"] not in ("redoble_crash","rise_largo") or not tr["bateria"]["on"]: continue
            self.assertGreaterEqual(tr["hasta"]-tr["desde"],16)
            self.assertEqual(sum(x[:3]==("CH345",7,49) for x in ev[tr["hasta"]*6]),1)
            self.assertFalse(tr["bateria"]["bombo"])
        q=c.planificar(dict(o,secciones={"portal":{"pasos":8,"fill":"caja"}},impactos=False))
        salida=next(t for t in q["transiciones"] if t["hasta"]==b//6)
        self.assertEqual(salida["hasta"]-salida["desde"],8)
        self.assertEqual(salida["bateria"]["crash"],-1)

    def test_mixer_drum(self):
        a,_,_=c.generar(self.cfg,dict(OPTS,compases=96,kit_fills=True,kit_salida="CH345",kit_canal=8,
            junto=dict(filas=estudio.FILAS_KIT),impacto_nota=49,kit_caja=38,transiciones=90,
            impactos=True,fraseo_musical=True,rejilla_recta=True,remates=True))
        base=estudio.Estudio(a)
        self.assertFalse(base.niveles_drum)
        for p in a["pistas"]:
            if p["tipo"]=="kit": p["mezcla_drum"]={"51":50,"49":0,"38":150}
            if p["tipo"]=="bateria": p["mezcla_drum"]={"60":110,"62":100,"64":70,"65":0}
        a=estudio.validar(json.loads(json.dumps(a)))
        e=estudio.Estudio(a)
        vistos=set()
        for t,es in base.eventos.items():
            esperado=[]
            for sal,ch,n,v,d in es:
                if (sal,ch)==("CH345",7):
                    vistos.add(n)
                    if n==49: continue
                    if n==51: v=max(1,round(v/2))
                    if n==38: v=min(127,round(v*1.5))
                esperado.append((sal,ch,n,v,d))
            self.assertEqual(e.eventos[t],esperado)
        self.assertTrue({38,49,51}<=vistos,vistos)
        e.start()
        log=[]
        for _ in range(2): e.tick(lambda *msg:log.append(msg))
        self.assertCountEqual([m for m in log if m[1]=="control_change" and m[0]=="bateria"],
            [("bateria","control_change",9,k,v) for k,v in [(12,110),(23,100),(45,70),(53,0)]])
        with tempfile.TemporaryDirectory() as tmp, patch.object(exportar,"_carpeta",lambda:Path(tmp)):
            nombre,_=exportar.exportar_vivo(a)
            v=vivo.Vivo()
            v.setlist=[{"archivo":nombre}]
            v.cargar(0)
            self.assertEqual(v.eventos,e.eventos)
            self.assertEqual(v.niveles_drum,e.niveles_drum)

    def test_arcos_por_seed(self):
        formas=set()
        for i in range(24):
            p=c.planificar(dict(OPTS,seed=str(i),narrativa="auto"))
            par=[s["arco"]["forma"] for s in p["secciones"] if s["tipo"]=="climax"]
            self.assertEqual(2,len(set(par)))
            formas.update(par)
            self.assertEqual(c.validar_meta(p),p)
        self.assertEqual(formas,{"trenza","riff","dialogo","hipnosis"})
        self.assertTrue(all("arco" not in s for s in self.plan["secciones"]))

    def test_arcos_riff_vivo(self):
        o=dict(OPTS,seed="MAREA-15",compases=224,narrativa="riff",viaje_climax="pico2",
               rejilla_recta=True,armonia_variada=True,remates_frase=True,registro_cuidado=True)
        a,p,d=c.generar(self.cfg,o)
        self.assertEqual(c.generar(self.cfg,o)[0]["clips"],a["clips"])
        self.assertEqual(a["compositor"],p)
        def densidad(sid):
            clip=a["clips"][sid+"_sec3"]
            eventos=clip["notas"]
            self.assertTrue(all(t%6==0 and n<=86 and dur>0 for t,n,v,dur in eventos))
            self.assertTrue(all(x[0]+x[3]<=y[0] for x,y in zip(eventos,eventos[1:])))
            return len(eventos)/clip["compases"]
        self.assertLess(densidad("retorno"),densidad("memoria"))
        self.assertGreater(densidad("pico2"),9)
        self.assertNotIn("pico1_sec3",a["clips"])
        otra=c.generar(self.cfg,dict(o,seed_riff="B"))[0]
        self.assertNotEqual(otra["clips"]["pico2_sec3"]["notas"],a["clips"]["pico2_sec3"]["notas"])
        with tempfile.TemporaryDirectory() as tmp, patch.object(exportar,"_carpeta",lambda:Path(tmp)):
            nombre,_=exportar.exportar_vivo(a)
            v=vivo.Vivo()
            v.setlist=[{"archivo":nombre}]
            v.cargar(0)
            self.assertEqual(v.eventos,estudio.Estudio(a).eventos)

    def test_reparto_nativo_roles_melodicos(self):
        rutas={pid:dict(salida="S",canal=j+1) for j,pid in enumerate(c.IDS)}
        for estilo in ("chillgressive","zenon","dark_minimal"):
            o=dict(OPTS,estilo=estilo,seed="AUDIT-HIP",compases=96,climax=1,
                   adaptar=True,reparto=rutas,narrativa="anterior")
            antes=c.planificar(dict(o,roles_equilibrados=False))
            p=c.planificar(o);notas,_=c.simular(p)
            self.assertTrue(notas.get("sec1"),estilo)
            self.assertTrue(notas.get("sec3"),estilo)
            self.assertEqual([len(v) for s in p["secciones"] for v in s["ventanas"]],
                             [len(v) for s in antes["secciones"] for v in s["ventanas"]])
            self.assertEqual([(s["bajo"],s["beat"]) for s in p["secciones"]],
                             [(s["bajo"],s["beat"]) for s in antes["secciones"]])
            reducido=dict(o,reparto={pid:dict(salida="S",canal=1) for pid in ("sec1","sec3")})
            p=c.planificar(reducido);notas,_=c.simular(p)
            self.assertTrue(notas.get("sec1"),estilo)
            self.assertTrue(notas.get("sec3"),estilo)
            self.assertTrue(all(len(v)<=1 for s in p["secciones"] for v in s["ventanas"]))

    def test_hipnosis_roles_melodicos_adaptados(self):
        for estilo in ("goa","classic","modern"):
            for compartido in (False,True):
                rutas={pid:dict(salida="S",canal=1 if compartido else j+1)
                       for j,pid in enumerate(c.IDS)}
                o=dict(OPTS,estilo=estilo,perfil_goa="new",seed="AUDIT-HIP",compases=96,
                       climax=1,narrativa="hipnosis",adaptar=True,reparto=rutas)
                p=c.planificar(o)
                notas,_=c.simular(p)
                for pid in ("sec1","sec3"):
                    self.assertTrue(notas[pid],(estilo,compartido,pid))
                cima=next(s for s in p["secciones"] if s["tipo"]=="climax")
                self.assertTrue(any(cima["desde"]*96<=t<(cima["desde"]+cima["compases"])*96
                                    for t,*_ in notas["sec3"]))
                for sec in p["secciones"]:
                    roles=sec["arco"]["voces"]+sec["arco"]["fijas"]
                    canales=[rutas[pid]["canal"] for pid,r in p["roles"].items() if r in roles]
                    self.assertEqual(len(canales),len(set(canales)))
                viejo=c.planificar(dict(o,roles_equilibrados=False))
                viejo["version"]=13
                viejo["opciones"].pop("roles_equilibrados")
                self.assertFalse(c.validar_meta(viejo)["opciones"]["roles_equilibrados"])

    def test_arcos_rutas(self):
        for estilo,modo in zip(c.ESTILOS,("hipnosis","riff","dialogo")):
            reparto={k:dict(salida="X",canal=1 if k!="sec3" or modo=="riff" else 2)
                     for k in ("sec2","sec3","sec4")}
            o=dict(OPTS,estilo=estilo,compases=96,narrativa=modo,reparto=reparto,adaptar=True)
            a,p,_=c.generar(self.cfg,o)
            for s in p["secciones"]:
                activos=[rol for pid,rol in p["roles"].items() if s["id"]+"_"+pid in a["clips"]]
                self.assertTrue(activos)
                canales=[reparto[k]["canal"] for k,v in p["roles"].items() if v in activos]
                self.assertEqual(len(canales),len(set(canales)))
            if modo=="riff":
                self.assertIn("pico2_sec3",a["clips"])

    def test_paralaje(self):
        opciones=dict(OPTS,narrativa="paralaje",seed="ORBITAL-91",compases=176,
                      rejilla_recta=True,viaje_climax="pico2",usar_transiciones=True)
        a,p,_=c.generar(self.cfg,opciones)
        self.assertEqual(p,c.validar_meta(p))
        secciones={s["id"]:s for s in p["secciones"]}
        self.assertEqual([s["id"] for s in p["secciones"] if s["arco"]["recurso"]=="riff"],["pico2"])
        self.assertEqual(secciones["pico1"]["arco"]["recurso"],"espiral")
        ev=estudio.Estudio(a).eventos
        inicio=secciones["pico2"]["desde"]*96
        self.assertFalse(any(r in ("bajo","bateria") for t,l in ev.items() if inicio-192<=t<inicio for r,*_ in l))
        riff=a["clips"]["pico2_sec3"]["notas"]
        self.assertGreater(sum(t<96 for t,*_ in riff),8)
        self.assertTrue(all(t%6==0 and t<16*96 for t,*_ in riff))
        self.assertTrue(all(x[0]+x[3]<=y[0] for x,y in zip(riff,riff[1:])))
        for key in ("portal","entrada","trenza","mantra","pico1","descenso"):
            self.assertEqual(secciones[key]["arco"]["voces"][0],"espiral")
        with tempfile.TemporaryDirectory() as tmp, patch.object(exportar,"_carpeta",lambda:Path(tmp)):
            nombre,_=exportar.exportar_vivo(a)
            v=vivo.Vivo()
            v.setlist=[{"archivo":nombre}]
            v.cargar(0)
            self.assertEqual(v.eventos,ev)

    def test_paralaje_canal_compartido(self):
        rutas={k:dict(salida="Sintetizador",canal=4) for k in ("sec2","sec3","sec4")}
        a,p,_=c.generar(self.cfg,dict(OPTS,narrativa="paralaje",reparto=rutas,adaptar=True))
        for s in p["secciones"]:
            self.assertEqual(len(s["arco"]["voces"]),1)
        self.assertGreater(max(n[0] for n in a["clips"]["pico2_sec3"]["notas"]),16*96)

    def test_umbral(self):
        o=dict(OPTS,seed="UMBRAL-28",tonica="D",bpm=140,compases=176,narrativa="umbral",
               color_tonal="auto",perfil_goa="clasico",registro_cuidado=True,rejilla_recta=True,
               fraseo_musical=True,preservar_frases=True,transiciones=75,obertura_tipo="motivo",
               adaptar=True,reparto={k:dict(salida=k,canal=i+1) for i,k in enumerate(["sec2","sec3","sec4"])})
        a,p,_=c.generar(self.cfg,o)
        self.assertEqual(p,c.validar_meta(p))
        ev=estudio.Estudio(a).eventos
        self.assertEqual(a["armonia"][10]["escala"],"frigio")
        for b in range(80,112):
            self.assertEqual(sorted(t%96 for t,l in ev.items() if t//96==b
                                    for r,*_ in l if r=="bajo"),[12,36,60,84])
        self.assertEqual([next(n for t,l in sorted(ev.items()) if t//96==b for r,ch,n,v,d in l if r=="bajo")
                          for b in range(120,152,4)],[38,39,38,36,38,34,39,38])
        voz=sorted((t,n,v,d) for t,l in ev.items() for r,ch,n,v,d in l if r=="sec3")
        self.assertTrue(all(t%6==0 and 54<=n<=76 for t,n,v,d in voz))
        self.assertTrue(all(x[0]+x[3]<=y[0] for x,y in zip(voz,voz[1:])))
        lentas=[x for x in voz if 80<=x[0]//96<112 and x[3]>=18]
        self.assertGreater(len(lentas),10)
        self.assertTrue(all(t%24==0 for t,n,v,d in lentas))
        self.assertTrue(all(v<90 for t,n,v,d in voz if 80<=t//96<112 and d<6))
        with tempfile.TemporaryDirectory() as tmp, patch.object(exportar,"_carpeta",lambda:Path(tmp)):
            nombre,_=exportar.exportar_vivo(a)
            v=vivo.Vivo()
            v.setlist=[{"archivo":nombre}]
            v.cargar(0)
            self.assertEqual(v.eventos,ev)

    def test_umbral_manual(self):
        for estilo in c.ESTILOS:
            o=dict(OPTS,narrativa="umbral",estilo=estilo,climax=1,compases=96,
                   reparto={"sec4":dict(salida="Mono",canal=1)},secciones={
                   "pico1":dict(armonia="solo_pad",bajo="trote")})
            a,p,_=c.generar(self.cfg,o)
            sec=next(s for s in p["secciones"] if s["id"]=="pico1")
            self.assertEqual((sec["armonia"],sec["bajo"]),("solo_pad","trote"))
            self.assertTrue(a["clips"]["pico1_sec4"]["notas"])

    def test_penumbra(self):
        from goa import penumbra, narrativa
        o=dict(OPTS,narrativa="penumbra",color_tonal="auto",obertura_tipo="motivo")
        p=c.planificar(o)
        pico=p["secciones"][10]
        self.assertEqual((pico["desde"],pico["compases"],pico["armonia"]),(184,32,"viaje"))
        self.assertEqual(p["secciones"][7]["bajo"],"trote")
        def generar(seed):
            notas=collections.defaultdict(list)
            opciones=dict(p["opciones"],seed=seed)
            ids={v:k for k,v in p["roles"].items()}
            penumbra.escribir(opciones,pico,ids,notas,narrativa.Tonalidad("E","menor"),[0]*32)
            return notas[ids[pico["arco"]["solista"]]]
        x=generar("PEN-23")
        self.assertEqual(x,generar("PEN-23"))
        self.assertNotEqual(x,generar("PEN-61"))
        self.assertTrue(all(t%6==0 and n<=79 and v<=127 and t+d<=y[0] for (t,n,v,d),y in zip(x,x[1:])))
        self.assertGreater(sum(t>=200*96 for t,*_ in x),len(x)//2)

if __name__=="__main__": unittest.main()
