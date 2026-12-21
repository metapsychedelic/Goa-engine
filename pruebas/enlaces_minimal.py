import unittest
from goa import compositor, enlaces_minimal as em, estudio
from pruebas.compositor import virtual

class EnlacesMinimal(unittest.TestCase):
    def test_plan_cubre_cambios(self):
        for estilo in ("zenon","dark_minimal"):
            o=dict(estilo=estilo,seed="enlace-prueba",compases=144,transiciones=80,rejilla_recta=True)
            a,p,_=compositor.generar(virtual(),o)
            cambios={e["compas"]:e for e in p["enlaces_minimal"]}
            for x,y in zip(list(em.paginas(p)),list(em.paginas(p))[1:]):
                if (x["familia"],x["beat"])!=(y["familia"],y["beat"]):
                    self.assertIn(y["compas"],cambios)
            self.assertEqual(p["enlaces_minimal"],em.planificar(p))
            self.assertEqual(len(cambios),len(p["enlaces_minimal"]))
            e=estudio.Estudio(a)
            for bar,q in cambios.items():
                if q["clase"]!="retirada":
                    self.assertTrue(any(s=="fx" for s,ch,n,v,d in e.eventos.get(bar*96,[])),q)
            self.assertFalse(compositor.planificar(dict(o,usar_transiciones=False))["enlaces_minimal"])
            self.assertFalse(any(x["origen"]=="mantra" for x in compositor.planificar(dict(o,secciones={"mantra":{"transicion":"none"}}))["enlaces_minimal"]))
    def test_anticipa_intervalo_real_y_preserva_kick(self):
        p={"opciones":{"ambientacion":80,"transiciones":80},"roles":{"sec2":"arp"},
           "enlaces_minimal":[dict(compas=4,cambios=["familia","beat"],clase="mutacion",roles=["arp"],bajo=["offbeat","trote"])],
           "transiciones":[]}
        notas={"bajo":[[396,32,100,5],[402,32,75,4]],"sec2":[[384,67,80,6],[396,70,72,4]],
               "bateria":[[360,60,110,4],[384,60,110,4]],"fx":[]}
        em.aplicar(p,notas)
        self.assertEqual([x[0] for x in notas["bateria"] if x[1]==60],[360,384])
        anticipos=[x for x in notas["fx"] if x[0]<384]
        self.assertEqual([x[1]%12 for x in anticipos],[67%12,70%12])
        self.assertIn([384,67,round(56*(.65+.35*.8)),6],notas["fx"])
        perc=[x for x in notas["bateria"] if x[1]==65]
        self.assertEqual(perc[1][0]-perc[0][0],6)
