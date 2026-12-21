import unittest
from goa import grooves_minimal as gm

class GroovesMinimal(unittest.TestCase):
    def test_identidad_y_semillas(self):
        for familia,original in gm.FAMILIAS.items():
            self.assertEqual(gm.pagina(familia),original)
            paginas=set()
            apoyos=set()
            for i in range(32):
                seed=str(i)
                p=gm.pagina(familia,seed)
                self.assertEqual(p,gm.pagina(familia,seed))
                self.assertEqual(p[0],original[0])
                self.assertEqual(p[0],p[2])
                paginas.add(p)
                ap=[]
                for b,pasos in enumerate(p):
                    self.assertTrue({2,6,10,14}<=set(pasos))
                    self.assertTrue(all(x%4 for x in pasos))
                    self.assertTrue(all(0<d<=4-x%4 for x,d in gm.mascara(pasos)))
                    a=gm.apoyo(familia,pasos,seed,b)
                    self.assertEqual(a,gm.apoyo(familia,pasos,seed,b))
                    self.assertTrue({2,10}<=set(a[1]))
                    self.assertTrue(all(x in (4,12) for x in a[0]))
                    ap.append(a)
                apoyos.add(tuple(ap))
            self.assertGreaterEqual(len(paginas),4,familia)
            self.assertGreaterEqual(len(apoyos),4,familia)
    def test_semilla_apoyo_independiente(self):
        for familia in gm.FAMILIAS:
            base=gm.pagina(familia,"bajo-A")
            a=[tuple(gm.apoyo(familia,p,str(i),b) for b,p in enumerate(base)) for i in range(10)]
            self.assertGreater(len(set(a)),1)
            self.assertEqual(base,gm.pagina(familia,"bajo-A"))
