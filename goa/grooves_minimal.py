"""Seis familias aprobadas en el laboratorio Minimal. Rejilla de 16 pasos.
La exposición se conserva; las respuestas y el beat tienen semillas separadas.
"""
import random

FAMILIAS={
    "offbeat": ((2,6,10,14),(2,6,10,14),(2,6,10,14),(2,6,10,13,14)),
    "trote": ((2,3,6,7,10,11,14,15),(2,6,7,10,11,14),(2,3,6,7,10,11,14,15),(2,3,6,10,11,14)),
    "rolling": ((1,2,3,5,6,7,9,10,11,13,14,15),(1,2,3,5,6,9,10,11,13,14,15),(1,2,3,5,6,7,9,10,11,13,14,15),(1,2,3,5,6,7,9,10,13,14)),
    "sincopado": ((2,5,6,10,13,14),(2,6,7,9,10,14),(2,5,6,10,13,14),(2,6,10,11,14)),
    "quebrado": ((2,6,7,10,14),(2,6,10,14,15),(2,6,7,10,14),(2,5,6,10,14)),
    "hibrido": ((2,6,10,14),(2,3,6,10,11,14),(2,6,10,14),(1,2,3,6,9,10,11,14)),
}
# Sólo adornos; los cuatro contratiempos son la referencia de las seis familias.
# Rolling permite retirada de pickups, no añadir ataques al bombo.
ADORNOS={
    "offbeat":(3,7,11,15), "trote":(3,7,11,15),
    "rolling":(1,3,5,7,9,11,13,15), "sincopado":(1,5,9,13,3,7,11,15),
    "quebrado":(3,5,7,11,13,15), "hibrido":(1,3,5,7,9,11,13,15),
}
def pagina(familia,seed=None,indice=0):
    """A–B–A–B': identidad del laboratorio + respuesta controlada."""
    original=FAMILIAS[familia]
    if seed is None: return original
    rng=random.Random(f"{seed}/bajo/{familia}/{indice}")
    a=original[0]
    def respuesta(base):
        pasos=set(base)
        adornos=ADORNOS[familia]
        if familia=="rolling":
            candidatos=[p for p in adornos if p in pasos]
            if candidatos: pasos.remove(rng.choice(candidatos))
        elif familia=="offbeat":
            if rng.randrange(2): pasos.add(rng.choice(adornos))
        else:
            # Intercambiar un pickup sin alterar densidad ni contratiempos.
            presentes=[p for p in adornos if p in pasos]
            libres=[p for p in adornos if p not in pasos]
            if presentes and libres:
                pasos.remove(rng.choice(presentes)); pasos.add(rng.choice(libres))
        return tuple(sorted(pasos))
    return (a,respuesta(original[1]),a,respuesta(original[3]))

def mascara(pasos):
    """Duración en semicorcheas, sin invadir el siguiente kick/nota."""
    return [(p,min(2,4-p%4,(pasos[i+1] if i+1<len(pasos) else 16)-p))
            for i,p in enumerate(pasos)]

def apoyo(familia, pasos, seed=None, compas=0):
    """Beat de referencia o variación reproducible; no mueve el kick."""
    if seed is None:
        return ((4,12),(2,6,10,14),(7,15) if compas%2==0 else (3,11))
    rng=random.Random(f"{seed}/apoyo/{familia}/{compas//4}")
    fase=compas%4
    hats=(2,6,10,14) if fase!=3 else rng.choice(((2,6,10,14),(2,6,10),(2,10,14)))
    caja=(4,12)
    if fase==3 and rng.randrange(3)==0: caja=(12,)
    # En huecos del bajo preferentemente, evitando caja y hats.
    libres=[p for p in (3,5,7,9,11,13,15) if p not in pasos]
    if not libres: libres=[3,7,11,15]
    capa=tuple(sorted(rng.sample(libres,min(len(libres),1+(fase%2)))))
    return caja,hats,capa
