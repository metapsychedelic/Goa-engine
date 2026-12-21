import unittest
from goa import percusion_minimal as pm, darkprog

class PercusionMinimal(unittest.TestCase):
    def test_biblioteca(self):
        self.assertEqual(set(pm.STRAIGHT),{"clasico","deep","rolling","mixto"})
        self.assertNotIn("abierto",pm.STRAIGHT)
        self.assertNotIn("organico",pm.STRAIGHT)
        for n in (*pm.STRAIGHT,*pm.SINCOPADOS):
            for b in range(16):
                g=pm.golpes(n,"demo",b)
                self.assertEqual(g,pm.golpes(n,"demo",b))
                self.assertTrue({2,10} <= {p for p,rol,v,d in g if rol=="hat"})
                self.assertTrue(all(0<=p<16 and 0<v<=70 and d<=3 for p,r,v,d in g))
                self.assertNotIn("bombo",{r for p,r,v,d in g})
                if n in ("clasico","deep","rolling"):
                    self.assertTrue(all(p%2==0 for p,r,v,d in g if r!="hat"))
    def test_metrica_semillas_y_kit(self):
        vistos=set()
        for seed in map(str,range(32)):
            for estilo in ("zenon","dark_minimal"):
                for suf in ("","_tension","_pico"):
                    for p in range(4):
                        vistos.add(pm.perfil(estilo+suf,seed,"offbeat",p))
                        if p%2==0:
                            self.assertEqual(pm.perfil(estilo+suf,seed,"offbeat",p),
                                             pm.perfil(estilo+suf,seed,"trote",p+1))
        self.assertEqual(vistos,set(pm.STRAIGHT+pm.SINCOPADOS))
        D={"bombo":36,"caja":38,"hat":42,"capa":46,"perc":76,"perc2":75,"tom":45,"shaker":82}
        masks=[[(2,1),(6,1),(10,1),(14,1)]]*16
        a=darkprog.percusion("zenon_pico",16,"A",D,4,0,["offbeat"]*4,masks)
        b=darkprog.percusion("zenon_pico",16,"B",D,4,0,["offbeat"]*4,masks)
        self.assertNotEqual(a,b)
        self.assertEqual([t for t,n,v,d in a if n==36],list(range(0,16*96,24)))
        self.assertTrue(all(t%6==0 for t,n,v,d in a))
        base={k:v for k,v in D.items() if k in ("bombo","caja","hat","capa")}
        kit={k:v for k,v in D.items() if k not in base}
        self.assertEqual(a,sorted(darkprog.percusion("zenon_pico",16,"A",base,4,0,["offbeat"]*4,masks)+darkprog.percusion("zenon_pico",16,"A",kit,4,0,["offbeat"]*4,masks)))
