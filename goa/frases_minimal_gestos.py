"""Lenguaje minimal de gestos: gestos por función, no melodía continua.

Conserva la composición de escenas, ventanas, bajos, percusión y enlaces V14.
La célula por capítulo determina intervalos y cadencia, no una escala recorrida.
"""
import random
from . import frases_minimal as base
CAPITULOS=base.CAPITULOS

def motivos(seed, estilo):
    m=base.motivos(seed, estilo)
    r=random.Random(f"{seed}/{estilo}/gestos-v15")
    # Cada capítulo tiene una pareja de grados y una nota de color.
    m["gestos"]={cap:(0,r.choice((1,2,3,4)),r.choice((1,2,4)))
                  for cap in ("umbral","ragas","goa","chill","espiral","fusion","coda")}
    return m

def frase(cap,m,rol,b,largo,seed):
    if cap in ("umbral","coda"): return None
    f=b%4; pagina=b//4
    a,h,c=m["gestos"][cap]
    # El motivo es un gesto que puede aparecer en distintas máquinas.
    # Articulación y silencios distintos: no duplicar la función del otro.
    if rol=="arp":
        patrones={
            "ragas":((2,3,4,6),(),(8,9,10,11,12), (4,6)),
            "goa":((6,7,8,9), (14,), (2,3,4,6), ()),
            "chill":((2,3,4), (), (10,11,12), ()),
            "espiral":((2,5,8,11), (2,5,8,11), (2,5,8,11), (2,8)),
            "fusion":((8,9,10,12), (2,3,4,5,6), (10,11,12), (6,7,8)),
        }[cap]
        ps=patrones[f]
        gs=(a,h,a,c,a) if pagina%2==0 else (a,c,a,h,a)
        pares=[(p,gs[j%len(gs)],3 if j<len(ps)-1 else 5,-8 if j else 1) for j,p in enumerate(ps)]
    elif rol=="acido":
        patrones={
            "ragas":((2,6,7,10),(2,6,10,14),(2,6,7,10),(2,10)),
            "goa":((3,6,11,14),(3,6,7,11),(3,6,11,14),(6,10)),
            "chill":((6,10),(),(6,10,14),()),
            "espiral":((2,5,10,13),(2,8,10),(2,5,10,13),(2,10)),
            "fusion":((2,3,6,10,14),(2,6,7,10,15),(2,3,6,10,14),(2,6,10)),
        }[cap]
        ps=patrones[f]
        # Ácido: pedal insistente, un grado de tensión, acentos de filtro.
        pares=[(p,h if j==1 and f%2 else a,3 if j%2 else 5,6 if j in (0,2) else -8) for j,p in enumerate(ps)]
    elif rol=="lead":
        # El antiguo lead pasa a ser llamada tímbrica: dos ataques como máximo.
        # En fusión alterna con arp/acido, nunca una línea larga de Goa.
        if cap=="fusion":
            pares=([(2,a,9,3),(4,h,4,-8)] if f==0 else
                   [(10,a,7,0)] if f==1 else [(2,c,13,2)] if f==2 else [(12,a,6,3)])
        elif cap=="chill":
            pares=([(4,a,26,-7)] if f==0 else [(10,h,18,-9)] if f==2 else [])
        else:
            pares=([(2,a,10,2),(4,h,4,-8)] if f==0 else
                   [(10,c,12,-4)] if f==2 else [(6,a,6,-3)] if f==3 else [])
    elif rol=="espiral":
        # Sintaxis de fase 3+3+2, ámbito estrecho, sin melodía ascendente.
        ps=(2,5,8,10,14) if f%2==0 else (2,5,8,10)
        pares=[(p,h if (j+f)%4==2 else a,3,-12 if (j+f)%3 else -4) for j,p in enumerate(ps)]
    elif rol=="eco":
        pares=[(10,h,12,-5)] if f==1 else [(6,a,18,-7)] if f==3 else []
    elif rol=="stabs":
        ps=(6,14) if f in (0,2) else (10,) if f==1 else (4,10)
        pares=[(p,a if j==0 else c,3,2 if j==0 else -10) for j,p in enumerate(ps)]
    elif rol=="contra":
        ps=(4,12) if f%2 else (6,14)
        pares=[(p,a if j==0 else h,4,-8) for j,p in enumerate(ps)]
    else:return None
    if b==largo-1: pares=[x for x in pares if x[0]<11]
    return [(p,g,min(d,(pares[j+1][0]-p)*6-1 if j+1<len(pares) else (16-p)*6-1),v)
            for j,(p,g,d,v) in enumerate(pares)]
