"""Auditoría regresiva del pad con ambientación desactivada."""
import copy
import unittest

from goa import cohesion_pads as h, compositor as c, estudio
from goa.pads import Pads, ACORDES, APERTURAS, PROGRESIONES
from goa.escalas import Tonalidad, ESCALAS
from pruebas.compositor import virtual


def plan(modo="solo_pad", manual=False, contextual=True):
    return dict(opciones=dict(tonica="E",escala="frigio",pads_contextuales=contextual,secciones={"a":{"progresion":"i_bII"}} if manual else {}),
                roles={"sec0":"lead"},secciones=[dict(id="a",desde=0,compases=4,armonia=modo)])


class CohesionPads(unittest.TestCase):
    def test_guia_real_1050(self):
        for escala in ESCALAS:
            ton=Tonalidad("E",escala)
            for grado in range(7):
                for acorde in ACORDES:
                    with self.subTest(escala=escala,grado=grado,acorde=acorde):
                        p=Pads(dict(activo=True,acorde=acorde,voces=4,rasgueo=0,variacion=0),ton)
                        p.progresion=[grado]
                        raiz,guia=p.acorde_en(0,52)
                        m=p.momento(0,52)
                        ev=[]
                        p.actualizar(0,52,0,lambda *x:ev.append(x))
                        reales={x[3]%12 for x in ev if x[1]=="note_on"}
                        self.assertEqual(guia,reales)
                        self.assertEqual(m.clases,reales)
                        self.assertTrue(all((n-ton.tonica)%12 in ton.intervalos for n in reales))
                        if acorde in ("quinta","quintas"):
                            self.assertTrue(all((n-raiz)%12 in (0,7) for n in reales))

    def test_catalogo_progresiones_e_inversiones(self):
        # Recorre la biblioteca real de progresiones, incluyendo aleatoria,
        # y comprueba la guía MIDI en cada cambio y al cerrar el ciclo.
        for escala in ESCALAS:
            ton=Tonalidad("E",escala)
            for acorde in ACORDES:
                for prog in PROGRESIONES:
                    p=Pads(dict(activo=True,acorde=acorde,progresion=prog,
                                voces=4,rasgueo=0,variacion=0,cambia_cada=1),ton)
                    for paso in range(0,16*(len(p.progresion)+1),16):
                        raiz,guia=p.acorde_en(paso,52)
                        p.actualizar(paso,52,paso*6,lambda *x:None)
                        contexto=(escala,acorde,prog,paso)
                        self.assertEqual(guia,{n%12 for n in p.sonando},contexto)
                        self.assertEqual(p.momento(paso,52).clases,guia,contexto)

    def test_aperturas_y_cantidad_de_voces(self):
        for escala in ESCALAS:
            ton=Tonalidad("E",escala)
            for acorde in ACORDES:
                for apertura in APERTURAS:
                    for voces in range(2,7):
                        p=Pads(dict(activo=True,acorde=acorde,apertura=apertura,
                                    voces=voces,rasgueo=0,variacion=0,cambia_cada=1),ton)
                        p.progresion=list(range(len(ton.intervalos)))
                        for paso in range(0,16*len(p.progresion),16):
                            _,guia=p.acorde_en(paso,52)
                            p.actualizar(paso,52,paso*6,lambda *x:None)
                            self.assertEqual(guia,{n%12 for n in p.sonando},
                                             (escala,acorde,apertura,voces,paso))

    def test_modo_melodico_cambia_en_vivo(self):
        ton=Tonalidad("E","menor")
        cfg=dict(activo=True,acorde="triada",voces=3,rasgueo=0,variacion=0)
        anterior=Pads(cfg,ton)
        ev=[]
        anterior.actualizar(0,52,0,lambda *x:ev.append(x))
        nuevo=Pads(cfg,ton,tonalidad_voces=Tonalidad("E","frigio_dominante"))
        nuevo.continuar_de(anterior,lambda *x:ev.append(x))
        self.assertIsNone(nuevo.clave)
        nuevo.actualizar(16,52,96,lambda *x:ev.append(x))
        self.assertNotEqual(nuevo._clases_objetivo,anterior._clases_objetivo)
        self.assertEqual(nuevo.momento(16,52).clases,{n%12 for n in nuevo.sonando})

    def test_ligadura_conservada(self):
        notas={"pads":[[2,64,70,300]],"bajo":[[2,40,90,300]]}
        h.dividir(notas,[dict(desde=0),dict(desde=1),dict(desde=3)])
        self.assertEqual(notas["pads"],[[2,64,70,94],[96,64,70,192],[288,64,70,14]])
        self.assertEqual(notas["bajo"],[[2,40,90,300]])
        c=copy.deepcopy(notas)
        h.dividir(notas,[dict(desde=0),dict(desde=1),dict(desde=3)])
        self.assertEqual(c,notas)

    def test_pedal_mi_fa_sostenido(self):
        notas={"pads":[[0,65,72,384],[1,77,65,383],[2,72,60,382]],
               "bajo":[[t,40,95,5] for t in range(0,384,8)],
               "sec0":[[t,64,80,12] for t in range(0,384,24)],
               "texturas":[[0,65,60,384]]}
        original=copy.deepcopy(notas)
        r=h.aplicar(plan(),notas)
        self.assertEqual(r["alturas"],2)
        self.assertTrue(all(n%12!=5 for _,n,_,_ in notas["pads"]))
        self.assertEqual([x[0:1]+x[2:] for x in notas["pads"]],[x[0:1]+x[2:] for x in original["pads"]])
        self.assertEqual({k:v for k,v in notas.items() if k!="pads"},{k:v for k,v in original.items() if k!="pads"})
        b=copy.deepcopy(original)
        self.assertEqual(h.aplicar(plan(contextual=False),b)["alturas"],0)
        self.assertEqual([n%12 for _,n,_,_ in b["pads"]],[n%12 for _,n,_,_ in original["pads"]])
        for modo in ("pad_guia","viaje"):
            b=copy.deepcopy(original)
            h.aplicar(plan(modo),b)
            self.assertEqual([n%12 for _,n,_,_ in b["pads"]],[n%12 for _,n,_,_ in original["pads"]])
        b=copy.deepcopy(original)
        h.aplicar(plan(manual=True),b)
        self.assertEqual(b,original)

    def test_compat_y_secuencias_iguales(self):
        opts=dict(estilo="classic",seed="pad-audit-0",compases=96,ambientacion=0,tonica="E",armonia_variada=True)
        a,p,d=c.generar(virtual(),dict(opts,pads_cohesivos=True))
        b,pb,db=c.generar(virtual(),dict(opts,pads_cohesivos=False))
        self.assertEqual({k:v for k,v in a["clips"].items() if v["motor"]!="pads"},
                         {k:v for k,v in b["clips"].items() if v["motor"]!="pads"})
        self.assertNotEqual([v["notas"] for v in a["clips"].values() if v["motor"]=="pads"],
                            [v["notas"] for v in b["clips"].values() if v["motor"]=="pads"])
        self.assertEqual(estudio.validar(a),a)
        self.assertEqual(c.validar_meta(p),p)
        self.assertFalse(p["opciones"]["pads_contextuales"])
        self.assertTrue(c.planificar(dict(opts,pads_contextuales=True))["opciones"]["pads_contextuales"])
        self.assertFalse(c.planificar(dict(opts,pads_cohesivos=False,pads_contextuales=True))["opciones"]["pads_contextuales"])
        p["version"]=12
        p["opciones"].pop("pads_cohesivos")
        p["opciones"].pop("pads_contextuales")
        self.assertFalse(c.validar_meta(p)["opciones"]["pads_cohesivos"])

if __name__=="__main__":
    unittest.main()
