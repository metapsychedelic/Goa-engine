"""Regresión para los perfiles Dark Progressive originales."""
import copy
import json
import unittest
from goa import compositor as c, estudio, presets_estudio, beats, darkprog, grooves_minimal as gm
from pruebas.compositor import virtual

class DarkProg(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg=virtual()
        cls.opts=dict(seed="demo",compases=240,minimal_situaciones=False)
        cls.temas={s:c.generar(cls.cfg,dict(cls.opts,estilo=s)) for s in ("zenon","dark_minimal")}

    def test_forma_y_densidad(self):
        z,m=(self.temas[s] for s in ("zenon","dark_minimal"))
        self.assertGreater(z[2]["notas"]["bajo"],0)
        self.assertGreater(m[2]["notas"]["bajo"],0)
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
                    self.assertTrue(len(set(v)-prev)<=1 and len(prev-set(v))<=1)
                    prev=set(v)
                cl=a["clips"].get(s["id"]+"_bajo",{})
                self.assertTrue(all(t%24 for t,*_ in cl.get("notas",[])))
                if s["bajo"]=="none": self.assertFalse(cl.get("notas"))
            self.assertNotEqual(c.planificar(dict(self.opts,estilo=estilo,seed="otra"))["motivo_dark"],p["motivo_dark"])

    def test_desarrollo_tematico_y_climax(self):
        for estilo,(a,p,d) in self.temas.items():
            m=p["motivo_dark"]
            secciones={s["id"]:s for s in p["secciones"]}
            # El primer tercio contiene distintos protagonistas, no sólo el pedal.
            primeras=[v for sid in ("entrada","trenza","mantra","pico1") for v in secciones[sid]["ventanas"]]
            self.assertGreaterEqual(len(set().union(*map(set,primeras))-{"pulso"}),4)
            self.assertGreaterEqual(sum(len(v)>=2 for v in primeras),len(primeras)-1)
            # Lead anticipado y recuperado, con frase A/B y expansión de registro.
            for sid in ("pico1","pico2"):
                self.assertTrue(any("lead" in v for v in secciones[sid]["ventanas"]))
                ns=a["clips"][sid+"_sec3"]["notas"]
                self.assertGreaterEqual(len({n for t,n,v,d in ns}),3)
                self.assertTrue(all(0<d<=96-t%96 and v<=95 for t,n,v,d in ns))
            self.assertGreater(max(n for t,n,v,d in a["clips"]["pico2_sec3"]["notas"]),
                               max(n for t,n,v,d in a["clips"]["pico1_sec3"]["notas"]))
            alternativa=darkprog.motivo("semilla-alternativa",estilo)
            self.assertNotEqual((m["hook"],m["ritmo"]),(alternativa["hook"],alternativa["ritmo"]))
            for rol in ("eco","contra","arp","acido","lead"):
                frase=[darkprog.frase_motivo(m,estilo,rol,"pico2",b,16) for b in range(16)]
                self.assertGreater(len({tuple(x) for x in frase[:4]}),1)
                for notas in frase:
                    self.assertTrue(all(d>0 and p*6+d<=96 for p,g,d,v in notas))
                    self.assertTrue(all(p*6+d<q*6 for (p,g,d,v),(q,*_) in zip(notas,notas[1:])))
            # Arreglos breves conservan el máximo de voces y rutas.
            for largo in (64,96):
                plan=c.planificar(dict(self.opts,estilo=estilo,compases=largo))
                self.assertTrue(all(len(v)<= (2 if estilo=="dark_minimal" else 3) for s in plan["secciones"] for v in s["ventanas"]))

    def test_cuatro_arcos_y_registro(self):
        for estilo in ("zenon","dark_minimal"):
            for seed in ("demo","otro"):
                opts=dict(self.opts,estilo=estilo,compases=144,seed=seed)
                a,p,_=c.generar(self.cfg,opts)
                ss=p["secciones"]
                self.assertEqual({x["arco_minimal"] for x in ss},{0,1,2,3})
                for sid in darkprog.APICES:
                    i=next(i for i,x in enumerate(ss) if x["id"]==sid)
                    self.assertGreater(ss[i]["energia"],ss[i-1]["energia"])
                    self.assertGreater(ss[i]["energia"],ss[i+1]["energia"])
                    self.assertTrue(any("lead" in v for v in ss[i]["ventanas"]))
                entrada=next(s for s in ss if s["id"]=="entrada")
                self.assertLessEqual(entrada["desde"],8)
                arp=a["clips"]["entrada_sec2"]["notas"]
                self.assertTrue(any(n>=76 for t,n,v,d in arp))
                self.assertTrue(any(n<76 for t,n,v,d in arp))
                self.assertTrue(any(0<u-t<=12 for (t,*_), (u,*resto) in zip(arp,arp[1:])))
                m=p["motivo_dark"]
                self.assertEqual(len({tuple(m["hook"]),*(tuple(x["hook"]) for x in m["capitulos"])}),3)
                for sid in ("trenza","contraluz"):
                    sec=next(s for s in ss if s["id"]==sid)
                    final=(sec["desde"]+sec["compases"])*16
                    self.assertTrue(any(t["hasta"]==final and t["hueco"]==["bajo"] for t in a["transiciones"]))
                self.assertEqual(sum(s["compases"] for s in ss),144)

    def test_groove_independiente_y_rafagas_con_aire(self):
        perfiles={}
        for estilo,(a,p,d) in self.temas.items():
            sec=next(s for s in p["secciones"] if s["id"]=="trenza")
            ns=a["clips"]["trenza_bajo"]["notas"]
            bars={tuple((t%96,d) for t,n,v,d in ns if t//96==b) for b in range(sec["compases"])}
            self.assertGreaterEqual(len(bars),5)
            self.assertGreaterEqual(len({n for t,n,v,d in ns}),2)
            self.assertTrue(any(len({n for t,n,v,d in ns if t//96==b})>1 for b in range(sec["compases"])))
            ventanas=[v for q in p["secciones"] for v in q["ventanas"]]
            self.assertLessEqual(sum("contra" in v for v in ventanas),len(ventanas)//5)
            m=p["motivo_dark"]
            frases=[darkprog.frase_motivo(m,estilo,"arp","pico1",b,16) for b in range(16)]
            self.assertTrue(any(any(x[0]%1 for x in f) for f in frases))
            self.assertTrue(all(not x[0]%1 for b in range(16) for x in darkprog.frase_motivo(m,estilo,"arp","pico1",b,16,True)))
            self.assertTrue(all(not f or max(x[0]*6+x[2] for x in f)-min(x[0]*6 for x in f)<=60 for f in frases))
            self.assertTrue(all(62<=n<=80 for s in p["secciones"] for t,n,v,d in a["clips"].get(s["id"]+"_sec2",{}).get("notas",[])))
            for familia in ("offbeat","sincopado","trote","zenon"):
                self.assertTrue(all(t%24 for t,n,v,d in a["clips"]["trenza_bajo"]["notas"]))
                perfil=beats.beat(estilo+"_pico",4,"mismo",recta=True,grooves=[familia])
                self.assertEqual(len([n for t,n,v,d in perfil if n==60]),16)
            b1=beats.beat(estilo+"_pico",4,"mismo",recta=True,grooves=["offbeat"])
            b2=beats.beat(estilo+"_pico",4,"mismo",recta=True,grooves=["sincopado"])
            self.assertNotEqual([(t,n) for t,n,v,d in b1],[(t,n) for t,n,v,d in b2])
            perfiles[estilo]=(b1,frases,[s["compases"] for s in p["secciones"]])
        self.assertTrue(all(x!=y for x,y in zip(perfiles["zenon"],perfiles["dark_minimal"])))

    def test_anclas_compartidas_y_repeticion(self):
        for estilo,(a,p,d) in self.temas.items():
            for s in p["secciones"]:
                if s["bajo"] not in darkprog.FAMILIAS: continue
                masks=darkprog.mascaras_seccion(p,s)
                self.assertEqual(len(masks),s["compases"])
                # A vuelve en el tercer compás y B en el cuarto,
                # excepto los remates realmente deliberados.
                for b in range(0,len(masks),4):
                    self.assertEqual(masks[b],masks[b+2])
                    if (b+3)%8!=7 and s["bajo_paginas"][b//4]=="zenon": self.assertEqual(masks[b+1],masks[b+3])
                ns=a["clips"][s["id"]+"_bajo"]["notas"]
                for b,mask in enumerate(masks):
                    self.assertEqual([t%96//6 for t,n,v,d in ns if t//96==b],[x[0] for x in mask])
                # Patrón de caja estable y hats que conservan dos apoyos.
                beat=beats.beat(s["beat"],s["compases"],s["seed_bateria"],recta=True,
                                grooves=s["bajo_paginas"],mascaras=masks)
                for b,mask in enumerate(masks):
                    ts={t%96//6 for t,n,v,d in beat if t//96==b and n==64}
                    self.assertTrue({2,10}<=ts)
                    if "pulso" in s["ventanas"][b//4] and mask and b%8!=7:
                        pulso=a["clips"].get(s["id"]+"_sec0",{}).get("notas",[])
                        self.assertTrue(set(t%96//6 for t,n,v,d in pulso if t//96==b)<=set(darkprog.anclas(mask)))
            # Los desvíos de melodía pequeños conservan ritmo interno y duración.
            f=[(3,0,2,0),(3.5,1,2,0),(6,3,3,0)]
            g=darkprog.encajar_frase(f,[(2,1),(10,2)],"arp")
            self.assertEqual(g[0][0],2)
            self.assertEqual([q[0]-g[0][0] for q in g],[q[0]-f[0][0] for q in f])
            self.assertEqual([x[1:] for x in f],[x[1:] for x in g])

    def test_acento_metrico_y_rejilla(self):
        for estilo in ("zenon","dark_minimal"):
            opts=dict(self.opts,estilo=estilo,compases=144,rejilla_recta=True)
            a,p,_=c.generar(self.cfg,opts)
            for sec in p["secciones"]:
                if sec["bajo"] not in darkprog.FAMILIAS: continue
                masks=darkprog.mascaras_seccion(p,sec)
                for mask in masks:
                    self.assertTrue(all(paso%4==2 for paso in darkprog.anclas(mask)))
                for rol in ("sec0","sec2","sec3","sec4","sec5","sec7","bajo","bateria"):
                    self.assertTrue(all(t%6==0 for t,n,v,d in a["clips"].get(sec["id"]+"_"+rol,{}).get("notas",[])))
            m=p["motivo_dark"]
            for rol in ("arp","lead","acido","contra","eco"):
                for b in range(8):
                    f=darkprog.frase_motivo(m,estilo,rol,"trenza",b,16,True)
                    self.assertTrue(all(paso%2==0 or acento<0 for paso,g,d,acento in f))
        # Acento de la ráfaga en metrónomo; ningún flam por desfase.
        f=darkprog.frase_motivo(darkprog.motivo("demo","zenon"),"zenon","arp","trenza",0,16,True)
        self.assertTrue(f[-1][0]%2==0)
        self.assertLess(f[1][3],f[0][3])

    def test_fondo_aditivo_y_variantes(self):
        for estilo,(a,p,d) in self.temas.items():
            previo=[]
            cambios=[]
            for s in p["secciones"]:
                i=next(i for i,x in enumerate(c.BASE) if x[0]==s["id"])
                base,previo=darkprog.ventanas(estilo,i,s["compases"],s["seed"],None,previo,p["opciones"]["complejidad"],c.ROLES)
                for k,(original,actual) in enumerate(zip(base,s["ventanas"])):
                    self.assertEqual(actual,original+["espiral"] if k in s.get("espiral_fondo",[]) else original)
                if s.get("espiral_fondo"):
                    cambios.append(s["id"])
                    ns=a["clips"][s["id"]+"_sec7"]["notas"]
                    ns=[x for x in ns if x[0]//384 in s["espiral_fondo"]]
                    self.assertTrue(ns)
                    self.assertTrue(all(40<=v<=65 for _,_,v,_ in ns))
                    self.assertTrue(all(t%6==0 for t,*_ in ns))
            self.assertEqual(cambios,["retorno" if estilo=="zenon" else "vacio"])
            m=p["motivo_dark"]
            patrones={tuple(darkprog.celda(estilo,m,sid,4,16)) for sid in ("entrada","trenza","pico1","descenso")}
            self.assertGreaterEqual(len(patrones),3)
            for sid in darkprog.FASES:
                for b in range(16):
                    ns=darkprog.celda(estilo,m,sid,b,16)
                    self.assertTrue(all(p%4 and p+dur<=16 for p,dur in ns))
                    self.assertTrue(all(p+d<=q for (p,d),(q,_) in zip(ns,ns[1:])))
            tipos={t["receta"] for t in a["transiciones"]}
            self.assertTrue({"drop","corte_seco","respiro"}<=tipos)
            self.assertIn("rise_largo",tipos)
            # En el drop se conserva el ataque de bombo, en el break no.
            e=estudio.Estudio(a)
            for t in a["transiciones"]:
                if t["receta"] in ("drop","corte_seco"):
                    kick=any(s=="bateria" and n==60 for s,ch,n,v,d in e.eventos.get(t["hasta"]*6,[]))
                    self.assertEqual(kick,t["receta"]=="drop")

    def test_familias_pasajes_y_transiciones_suaves(self):
        for estilo,(a,p,d) in self.temas.items():
            # Distintos patrones audibles en los clips, no sólo etiquetas.
            familias={s["bajo"] for s in p["secciones"]}
            self.assertTrue({"offbeat","trote","zenon","sincopado","none"}<=familias)
            for s in p["secciones"]:
                ns=a["clips"].get(s["id"]+"_bajo",{}).get("notas",[])
                for j,familia in enumerate(s["bajo_paginas"]):
                    pat=[t%96//6 for t,n,v,d in ns if j*384<=t<j*384+96]
                    if familia=="none": self.assertEqual(pat,[])
                    if familia=="offbeat": self.assertEqual(pat,[2,6,10,14])
                    if familia in gm.FAMILIAS: self.assertEqual(pat,list(gm.FAMILIAS[familia][0]))
                self.assertNotIn("galope",s["bajo_paginas"])
            self.assertIn(next(s for s in p["secciones"] if s["id"]=="memoria")["bajo_paginas"][-1],("trote","offbeat"))
            self.assertGreater(len({s["beat"] for s in p["secciones"]}),3)
            trans=[t for t in a["transiciones"] if t["receta"] in ("redoble_crash","rise_largo")]
            self.assertTrue(1<=len(trans)<=3)
            self.assertTrue(all(t["bateria"]["fill"] in darkprog.FILLS and "bateria" not in t["hueco"] for t in trans))
            original=copy.deepcopy(a); original["transiciones"]=[]
            e0=estudio.Estudio(original); e1=estudio.Estudio(a)
            for t in trans:
                ini,fin=t["desde"]*6,t["hasta"]*6
                def notas(e):
                    return {(k,n,v) for k,es in e.eventos.items() if ini<=k<fin for sal,ch,n,v,d in es if sal=="bateria"}
                orig,actual=notas(e0),notas(e1)
                self.assertTrue({x for x in orig if x[1]==60}<=actual)
                nuevos=actual-orig
                self.assertTrue(nuevos)
                self.assertTrue(all(n!=60 and v<=60 for k,n,v in nuevos),nuevos)
            # Ninguna transición automática mutila las secuencias previas.
            self.assertFalse(any(any(pid.startswith("sec") for pid in t["hueco"]) for t in a["transiciones"]))
            manual=c.planificar(dict(self.opts,estilo=estilo,secciones={"memoria":{"bajo":"offbeat"}}))
            mem=next(s for s in manual["secciones"] if s["id"]=="memoria")
            self.assertEqual(set(mem["bajo_paginas"]),{"offbeat"})
            off=c.planificar(dict(self.opts,estilo=estilo,usar_transiciones=False))
            self.assertFalse(off["transiciones"])

    def test_contraste_compositivo_y_respiros_de_bajo(self):
        for estilo,(a,p,d) in self.temas.items():
            secciones={s["id"]:s for s in p["secciones"]}
            for sid in ("trenza","mantra","pico1","contraluz","pico2"):
                s=secciones[sid]
                self.assertGreaterEqual(len(set(s["bajo_paginas"])),2)
                ns=a["clips"][sid+"_bajo"]["notas"]
                ritmos={tuple((t%96,d) for t,n,v,d in ns if t//96==b) for b in range(s["compases"])}
                self.assertGreaterEqual(len(ritmos),3)
                if s["energia"]>.45: self.assertGreaterEqual(len({n for t,n,v,d in ns}),2)
            self.assertTrue(any("lead" in vs and "pulso" not in vs and len(vs)>=2
                                for vs in secciones["pico2"]["ventanas"]))
            m=p["motivo_dark"]
            frases={r:tuple(tuple(x[0] for x in darkprog.frase_motivo(m,estilo,r,"pico2",b,16))
                            for b in range(8)) for r in ("lead","contra","arp","acido","eco")}
            self.assertEqual(len(set(frases.values())),len(frases))
            self.assertNotEqual(darkprog.frase_motivo(m,estilo,"lead","pico2",0,16),
                                darkprog.frase_motivo(m,estilo,"lead","pico2",4,16))
            base=copy.deepcopy(a); base["transiciones"]=[]
            original=estudio.Estudio(base); actual=estudio.Estudio(a)
            internos=[t for t in a["transiciones"] if t["id"].startswith("bg")]
            self.assertGreaterEqual(len(internos),3)
            retiradas=0
            for t in internos:
                self.assertIn(t["hasta"]-t["desde"],(4,8))
                self.assertEqual(t["hueco"],["bajo"])
                self.assertTrue(t["fx"]["on"])
                self.assertTrue(t["bateria"]["on"])
                ini,fin=t["desde"]*6,t["hasta"]*6
                for k in range(ini,fin):
                    previo=original.eventos.get(k,[]); nuevo=actual.eventos.get(k,[])
                    retiradas+=sum(x[0]=="bajo" for x in previo)
                    self.assertFalse(any(x[0]=="bajo" for x in nuevo))
                    self.assertEqual([x for x in previo if x[0]=="bateria" and x[2]==60],[x for x in nuevo if x[0]=="bateria" and x[2]==60])
            self.assertGreater(retiradas,0)

    def test_capas_atmosfera_y_enlaces(self):
        for estilo,(a,p,d) in self.temas.items():
            # Con la Circuit de cuatro sonidos la capa debe existir desde el primer groove.
            for suf in ("_aire","","_tension","_pico"):
                ns=beats.beat(estilo+suf,16,"x",energia=2,recta=True)
                self.assertTrue(any(n==65 for t,n,v,d in ns))
                self.assertTrue(all(v<=68 for t,n,v,d in ns if n==62))
                formas={tuple(t%96 for t,n,v,d in ns if n==64 and t//96==b) for b in range(16)}
                self.assertGreaterEqual(len(formas),3)
                self.assertEqual(len(ns),len({(t,n) for t,n,v,d in ns}))
            for sid in ("entrada","trenza","mantra","pico1","pico2"):
                self.assertTrue(a["clips"][sid+"_fx"]["notas"])
                self.assertTrue(a["clips"][sid+"_texturas"]["notas"])
            ts=[t for t in a["transiciones"] if t["fx"]["on"]]
            self.assertGreaterEqual(len(ts),3)
            self.assertTrue(all(t["fx"]["pista"]=="fx" for t in ts))
            final=next(t for t in ts if t["receta"]=="rise_largo")
            self.assertEqual(final["hasta"]-final["desde"],32)
            e=estudio.Estudio(a)
            self.assertTrue(any(s=="fx" and d==192 for s,ch,n,v,d in e.eventos[final["desde"]*6]))
            apagado=c.planificar(dict(self.opts,estilo=estilo,ambientacion=0))
            self.assertFalse(any(t["fx"]["on"] for t in apagado["transiciones"]))
        self.assertEqual(c.opciones({"estilo":"zenon"})["escala"],"dorico")
        self.assertEqual(c.opciones({"estilo":"dark_minimal"})["escala"],"menor")

    def test_relevos_sonoros_no_cortan_groove(self):
        for estilo,(a,p,d) in self.temas.items():
            internos=[t for t in a["transiciones"] if t["id"].startswith("mi")]
            self.assertTrue(internos or any(t["id"].startswith("bm") for t in a["transiciones"]))
            base=copy.deepcopy(a);base["transiciones"]=[]
            original=estudio.Estudio(base);nuevo=estudio.Estudio(a)
            for t in internos:
                self.assertEqual(t["hasta"]-t["desde"],8)
                self.assertFalse(t["hueco"])
                self.assertFalse(t["bateria"]["on"])
                self.assertTrue(t["fx"]["on"])
                ini,fin=t["desde"]*6,t["hasta"]*6
                self.assertTrue(any(s=="fx" and dur==48 for s,ch,n,v,dur in nuevo.eventos[ini]))
                for k in range(ini,fin):
                    self.assertEqual([x for x in original.eventos.get(k,[]) if x[0] in ("bajo","bateria")],
                                     [x for x in nuevo.eventos.get(k,[]) if x[0] in ("bajo","bateria")])
            # La frontera manual de una escena no recibe microenlaces automáticos.
            q=c.planificar(dict(self.opts,estilo=estilo,secciones={"mantra":{"transicion":"none"}}))
            sec=next(s for s in q["secciones"] if s["id"]=="mantra")
            self.assertFalse(any(t["id"].startswith("mi") and sec["desde"]*16<t["hasta"]<(sec["desde"]+sec["compases"])*16 for t in q["transiciones"]))
            self.assertFalse(any(t["id"].startswith("mi") for t in c.planificar(dict(self.opts,estilo=estilo,ambientacion=0))["transiciones"]))

    def test_fill_sombra_niveles(self):
        for tipo in darkprog.FILLS:
            ns=beats.fill(tipo,16,"x",recta=True)
            self.assertTrue(ns)
            self.assertLessEqual(len(ns),4)
            self.assertTrue(all(n!=60 and 25<=v<=65 and t<96 for t,n,v,d in ns))
        opts=dict(self.opts,estilo="zenon",nivel_redoble=100,nivel_caja=0)
        a,p,_=c.generar(self.cfg,opts)
        e=estudio.Estudio(a)
        original=copy.deepcopy(a); original["transiciones"]=[]
        e0=estudio.Estudio(original)
        for t in a["transiciones"]:
            if t["receta"] not in ("redoble_crash","rise_largo"): continue
            for k in range(t["desde"]*6,t["hasta"]*6):
                self.assertEqual([x for x in e.eventos.get(k,[]) if x[0]=="bateria" and x[2]==62],
                                 [x for x in e0.eventos.get(k,[]) if x[0]=="bateria" and x[2]==62])

    def test_sombra_kit_no_reemplaza_groove(self):
        filas=[dict(nombre="Bombo",nota=36,papel="bombo"),dict(nombre="Caja",nota=38,papel="caja"),dict(nombre="Tom",nota=45,papel="tom")]
        a,p,_=c.generar(self.cfg,dict(self.opts,estilo="zenon",remates=True,kit_fills=True,
                          kit_salida="kit",kit_canal=10,junto=dict(filas=filas),
                          nivel_redoble=80,nivel_caja=75))
        e=estudio.Estudio(a)
        ts=[t for t in a["transiciones"] if t["receta"] in ("redoble_crash","rise_largo")]
        for t in ts:
            self.assertIn(t["bateria"]["fill"],darkprog.FILLS)
            self.assertEqual(t["bateria"]["pista"],"impacto")
            self.assertFalse(t["bateria"]["bombo"])
            inicio,fin=t["desde"]*6,t["hasta"]*6
            hits=[(n,v) for k,es in e.eventos.items() if inicio<=k<fin for sal,ch,n,v,d in es if sal=="kit" and n in (38,45)]
            self.assertTrue(hits)
            self.assertTrue(all(v<=60 for n,v in hits),hits)
            self.assertTrue(any(s=="bateria" and n==60 for k,es in e.eventos.items() if inicio<=k<fin for s,ch,n,v,d in es))

    def test_fondo_respeta_canal(self):
        base=[["pulso"] for _ in range(4)]
        ruta={"salida":"A","canal":1}
        self.assertEqual(darkprog.fondo(base,"dark_minimal",{"sec0":ruta,"sec7":ruta},c.ROLES),[])
        self.assertEqual(base,[["pulso"]]*4)
        self.assertEqual(darkprog.fondo(base,"dark_minimal",None,c.ROLES),[1,2])
        self.assertEqual(base,[["pulso"],["pulso","espiral"],["pulso","espiral"],["pulso"]])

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
