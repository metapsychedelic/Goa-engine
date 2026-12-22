import copy
import unittest
from goa import compositor as c, direccion_musical as dm, perfiles_goa
from herramientas.demos_direccion import DEMOS, opciones

class DireccionMusical(unittest.TestCase):
    def test_registro_preserva_frase(self):
        p=dict(opciones=dict(direccion_estable=True,secciones={}),roles={'sec0':'acido'},
               secciones=[dict(id='a',desde=0,compases=8)])
        notas={'sec0':[[0,24,90,12],[12,27,80,6],[384,100,70,6]]}
        old=copy.deepcopy(notas)
        self.assertTrue(dm.normalizar(p,notas))
        for x,y in zip(old['sec0'],notas['sec0']):
            self.assertEqual((x[0],x[1]%12,x[2:]),(y[0],y[1]%12,y[2:]))
            self.assertTrue(48<=y[1]<=72)
        p['opciones']['secciones']={'a':{'voces':{'acido':{}}}}
        old=copy.deepcopy(notas)
        self.assertFalse(dm.normalizar(p,notas))
        self.assertEqual(old,notas)

    def test_goa_perfil(self):
        o=opciones(DEMOS[0])
        p=c.planificar(o)
        for s in p['secciones']:
            if s['id'] in perfiles_goa.BASES['clasico']:
                self.assertEqual(s['bajo'],perfiles_goa.BASES['clasico'][s['id']][0])
        p=c.planificar(dict(o,secciones={'trenza':{'bajo':'rolling'}}))
        self.assertEqual(next(s['bajo'] for s in p['secciones'] if s['id']=='trenza'),'rolling')

    def test_migracion(self):
        p=c.planificar(dict(seed='legacy'))
        p['version']=14
        p['opciones'].pop('direccion_estable')
        p['opciones'].pop('calibracion_midi')
        q=c.validar_meta(p)
        self.assertFalse(q['opciones']['direccion_estable'])
        self.assertFalse(q['opciones']['calibracion_midi'])

if __name__=='__main__':unittest.main()
