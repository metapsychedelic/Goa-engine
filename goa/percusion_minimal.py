"""Gramática de percusión Minimal: métrica independiente de paleta.
Los cuatro straight aprobados no incluyen abierto ni orgánico.
Cada página tiene un patrón reconocible, cada cuarta barra una respuesta.
"""
import random

STRAIGHT=("clasico","deep","rolling","mixto")
SINCOPADOS=("seco","tribal","micro","hipnotico","quebrado","mecanico","fluido","psicodelico")

def perfil(estilo,seed,familia,pagina,situaciones=False):
    if situaciones and not estilo.endswith(("_break","_aire")):
        from .situaciones_minimal import perfil as sostenido
        nombre=sostenido(estilo,seed,familia,pagina)
        if nombre:return nombre
    # Una exposición dura 4c; cada nueva página puede contrastar.
    bloque=pagina
    r=random.Random(f"{seed}/metrica/{estilo}/{bloque}")
    if estilo.endswith("_aire"): return "deep"
    if estilo.endswith("_pico"):
        return r.choice(("clasico","rolling","mixto")) if bloque%2==0 else r.choice(("clasico","mixto"))
    if estilo.endswith("_tension"):
        return r.choice(SINCOPADOS) if bloque%2==0 else r.choice(("deep","mixto"))
    if bloque%2==0: return r.choice(("clasico","deep","mixto"))
    return r.choice(SINCOPADOS)

def golpes(nombre,seed,b,mascara=(),pico=False):
    """(paso, rol, velocidad, duración). No genera bombo ni cambia de tempo."""
    r=random.Random(f"{seed}/articulacion/{nombre}/{b}")
    f=b%4
    caja=(4,12); hats=(2,6,10,14); capa=(); extra=(); rol="perc"
    if nombre=="clasico":
        capa=(14,) if f==3 else (6,14) if b//4%2 else ()
    elif nombre=="deep":
        caja=(8,); hats=(2,10) if f%2==0 else (2,6,10,14); capa=(12,); rol="tom"
        extra=(4,) if f==3 else ()
    elif nombre=="rolling":
        hats=tuple(range(16)) if f in (1,2) else tuple(range(0,16,2))
        capa=(14,) if f%2 else (6,14)
    elif nombre=="mixto":
        capa=(7,) if f%2==0 else (15,); rol="perc2"
    elif nombre=="seco":
        caja=(12,); capa=(7,15) if f%2==0 else (3,11); rol="perc2"
    elif nombre=="tribal":
        hats=(2,10); capa=((3,7,10),(2,9,13),(3,7,10),(5,11,15))[f]
        extra=((6,14),(7,15),(6,14),(3,9))[f]; rol="tom"
    elif nombre=="micro":
        caja=(12,); capa=((3,11),(5,9,15),(3,11),(1,7,13))[f]; rol="perc2"; extra=(8,) if f==3 else ()
    elif nombre=="hipnotico":
        capa=(3,9,15) if f!=3 else (3,9); extra=(6,14) if f%2==0 else (10,); rol="tom"
    elif nombre=="quebrado":
        hats=((2,7,10),(2,6,10,14),(2,7,10),(2,10,15))[f]
        caja=(4,12) if f%2==0 else (12,); capa=((3,11),(5,15),(3,11),(7,13))[f]; rol="perc2"
    elif nombre=="mecanico":
        capa=((3,11),(3,7,15),(3,11),(5,9,13))[f]; extra=(8,) if f==3 else (4,); rol="tom"
    elif nombre=="fluido":
        capa=(6,14) if f%2==0 else (2,10); extra=(1,3,5,7,9,11,13,15); rol="shaker"
    elif nombre=="psicodelico":
        capa=((3,10),(6,13),(3,10),(7,14))[f]; extra=(12,) if f!=3 else (4,12); rol="perc"
    else: raise ValueError(nombre)
    # Conserva el motivo; si hay una respuesta débil en el bajo, no
    # poner en el mismo paso otro ataque de percusión de respuesta.
    ocupados={p for p,d in mascara}
    if nombre in SINCOPADOS or nombre=="mixto":
        capa=tuple(p for p in capa if p%2==0 or p not in ocupados or f==3)
    if f==3 and nombre in SINCOPADOS:
        capa=tuple(p for p in capa if p<14)
    # Los apoyos principales sobreviven a cualquier mutación.
    hats=tuple(sorted(set(hats)|{2,10}))
    ns=[]
    for p in caja: ns.append((p,"caja",60+(4 if pico else 0)+r.randrange(-2,3),3))
    for p in hats: ns.append((p,"hat",(64 if p in (2,10) else 54 if p%4==2 else 32)+r.randrange(-3,4),2))
    for p in capa: ns.append((p,"capa",(48 if p%2==0 else 42)+r.randrange(-3,4),3))
    # La segunda paleta no duplica una capa ni la caja; en un kit de
    # cuatro pads simplemente no se añade la voz que falta.
    for p in extra:
        if p not in capa and p not in caja: ns.append((p,rol,(41 if rol=="shaker" else 49)+r.randrange(-3,4),2))
    return ns
