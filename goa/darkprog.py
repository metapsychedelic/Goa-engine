"""Dark progressive original: dos perfiles, un cambio de capa por página.
No se usan máscaras extraídas de temas ni notas de biblioteca como motivo.
"""
import random

ESTILOS=("zenon","dark_minimal")
PESOS=(24,16,24,24,24,16,16,16,24,24,32,16,16,8)
NOMBRES=("Niebla","Umbral","Micropulso","Mutación","Inmersión","Resonancia",
         "Cámara vacía","Reentrada","Materia","Presión","Singularidad",
         "Dispersión","Sedimento","Extinción")
# Bass cells original, (step, length), no ataque en negras.
# Zenon alterna ataques largas y sincopadas; minimal deja mayores huecos.
MASCARAS={
 "zenon": (((1,2),(5,5),(11,1),(14,2)),((2,3),(7,1),(9,5),(15,1)),
           ((1,5),(7,1),(10,3),(15,1)),((3,2),(6,3),(11,4))),
 "dark_minimal": (((1,5),(10,2),(13,2)),((2,4),(7,2),(14,2)),
                  ((1,3),(6,5),(15,1)),((3,4),(10,4))),
}
PERFILES=(
 ("clasico","pedal",0,.36,.48,0,1),("euclidiano","auto",0,.28,.40,0,1),
 ("clasico","ciclo",5,.34,.43,1,1),("psytrance","espacio",0,.25,.65,1,1),
 ("acido","auto",0,.33,.38,0,1),("psytrance","espacio",0,.23,.65,1,1),
 ("psytrance","puntillo",0,.25,.32,0,1),("clasico","ciclo",7,.27,.43,1,1))
ENERGIAS=(.13,.30,.48,.58,.73,.51,.22,.37,.52,.65,.86,.56,.35,.17)
TARGETS=(
 ("eco",),("pulso",),("pulso","stabs"),("pulso","contra"),
 ("pulso","contra","acido"),("pulso","eco"),("eco",),("pulso",),
 ("pulso","espiral"),("pulso","espiral","acido"),("pulso","acido","stabs"),
 ("pulso","eco"),("pulso",),("eco",))
ORDEN=("pulso","contra","acido","stabs","espiral","arp","eco","lead")


def escena(estilo,i,sid,tipo):
    bajo="none" if sid in ("portal","vacio","salida") else "zenon"
    energia=ENERGIAS[i] if estilo=="zenon" else min(.77,ENERGIAS[i]*.9)
    beat=estilo+"_break" if bajo=="none" else estilo
    # Pedal estable, muy ocasional cambio del pad solo (no mueve el bajo).
    prog="pedal_sa" if estilo=="dark_minimal" or sid not in ("vacio","pico2","fragmentos") else "pedal_iv"
    return NOMBRES[i],energia,bajo,"solo_pad",beat,prog,16


def ventanas(estilo,i,largo,seed,reparto,anterior,complejidad,roles):
    """Una operación de orquestación por página: entra, sale o permanece una voz."""
    rng=random.Random(seed+"/capas")
    destinos=list(TARGETS[i])
    if estilo=="dark_minimal": destinos=destinos[:2]
    elif complejidad<55: destinos=destinos[:2]
    if "contra" in destinos and rng.random()<.45:
        destinos[destinos.index("contra")]="arp"
    rutas={r:(reparto[pid]["salida"],reparto[pid]["canal"]) if reparto is not None else pid
           for pid,r in zip(("sec"+str(i) for i in range(len(roles))),roles)
           if reparto is None or pid in reparto}
    elegidas=[]
    for r in destinos:
        candidatos=(r,)+ORDEN
        nuevo=next((x for x in candidatos if x in rutas and rutas[x] not in {rutas[y] for y in elegidas}),None)
        if nuevo: elegidas.append(nuevo)
    if not elegidas: return [],anterior
    actual=[x for x in anterior if x in rutas]
    res=[]
    for _ in range(largo//4):
        sobra=next((r for r in actual if r not in elegidas),None)
        falta=next((r for r in elegidas if r not in actual),None)
        if not actual:
            actual=[elegidas[0]]
        elif sobra:
            if len(actual)==1 and falta: actual=[falta] # un relevo de solista
            else: actual.remove(sobra)
        elif falta and rutas[falta] not in {rutas[x] for x in actual}:
            actual.append(falta)
        res.append(list(actual))
    return res,actual


def motivo(seed,estilo):
    rng=random.Random(seed+"/"+estilo)
    return dict(mascara=[list(x) for x in MASCARAS[estilo][rng.randrange(len(MASCARAS[estilo]))]],
                ciclo=rng.choice((5,7)) if estilo=="zenon" else rng.choice((7,9)),
                grados=[0,rng.choice((1,2,4)),0,rng.choice((-1,1,3))],
                fase=rng.randrange(5))


def componer(plan,notas,protegida):
    from .escalas import Tonalidad
    from .estudio import raices_de
    o=plan["opciones"]
    estilo=o["estilo"]; m=plan["motivo_dark"]; organic=estilo=="zenon"
    ton=Tonalidad(o["tonica"],o["escala"])
    if o["raga"]: return
    root=36+ton.tonica
    if root>43: root-=12
    for s in plan["secciones"]:
        ini,largo=s["desde"],s["compases"]; fin=ini+largo
        raices=[0]*largo if s["armonia"]=="solo_pad" else raices_de(dict(s,modo=s["armonia"]),largo)
        if s["bajo"]=="zenon":
            notas["bajo"]=[x for x in notas.get("bajo",[]) if not ini*96<=x[0]<fin*96]
            for b in range(largo):
                # El ritmo madre queda estable. Un único desplazamiento final cada 8c.
                for j,(paso,dur) in enumerate(m["mascara"]):
                    g=0
                    if organic and b%8==7 and j==len(m["mascara"])-1: g=m["grados"][1] if s["energia"]>.45 else 0
                    n=ton.nota(root,raices[b]+g,"escala")
                    notas["bajo"].append([(ini+b)*96+paso*6,n,101 if j==0 else 93,max(1,min(dur*6-1,96-paso*6))])
        if s["id"]=="portal" and plan.get("obertura"): continue
        # Drones deliberados: cruzar los límites de clip con ataques nuevos,
        # no dejar que el pad nativo de pedal único desaparezca tras la intro.
        notas["pads"]=[x for x in notas.get("pads",[]) if not ini*96<=x[0]<fin*96]
        if s["tipo"] in ("intro","break","outro","bajada") or (organic and s["tipo"]=="climax"):
            for b in range(0,largo,8):
                for g in (0,4) if organic else (0,):
                    n=ton.nota(48+ton.tonica,raices[b]+g,"escala")
                    notas["pads"].append([(ini+b)*96,n,54 if organic else 48,min(4,largo-b)*96-8])
        for pid,r in plan["roles"].items():
            manual=o["secciones"].get(s["id"],{}).get("voces",{}).get(r,{})
            if protegida(plan,s,r) and (not manual.get("seed") or manual.get("familia") not in (None,"","auto") or r==plan.get("voz_biblioteca")): continue
            if o["reparto"] is not None and pid not in o["reparto"]: continue
            ns=[x for x in notas.get(pid,[]) if not ini*96<=x[0]<fin*96]
            mm=motivo(manual["seed"],estilo) if manual.get("seed") else m
            # Una célula rítmica repetida; el ciclo sigue su fase a través de las barras.
            fase=random.Random((manual.get("seed") or o["seed"])+r).randrange(mm["ciclo"])
            for b in range(largo):
                if r not in s["ventanas"][b//4]: continue
                if r=="eco" and b%2==0: continue
                if r=="lead" and b%4 not in (1,3): continue
                if r=="pulso": pasos=(2,10) if organic else (6,14)
                elif r in ("contra","espiral","arp"):
                    pasos=tuple(j for j in range(16) if ((ini+b)*16+j+fase)%mm["ciclo"]==0 and j%4!=0)
                elif r=="acido": pasos=(3,9,15) if organic else (3,11)
                elif r=="stabs": pasos=(5,13) if organic else (11,)
                else: pasos=(2,10) if organic else (6,)
                for j,paso in enumerate(pasos):
                    g=mm["grados"][(j+((ini+b)//8 if organic else 0))%4]
                    if r=="pulso": g=0
                    centro=48 if r in ("pulso","acido","stabs") else 60
                    n=ton.nota(centro+ton.tonica,raices[b]+g,"escala")
                    d=18 if r in ("eco","lead") else 3 if r in ("stabs","acido") else 5
                    vel=78 if organic else 66
                    ns.append([(ini+b)*96+paso*6,n,vel+(9 if j==0 else 0),min(d,96-paso*6)])
            notas[pid]=ns


def percusion(estilo,compases,seed,D,energia,variacion):
    """MIDI de un beat original, no audio ni patrones de referencia."""
    rng=random.Random(str(seed)+"/perc/"+estilo)
    org=estilo.startswith("zenon")
    descanso=estilo.endswith("_break")
    fase=rng.randrange(7); ciclo=rng.choice((5,7))
    hats=rng.choice(((2,6,10,14),(2,7,10,15),(2,6,11,14)))
    ns=[]
    def hit(b,p,rol,v,d=3):
        if rol in D and 0<=p<16: ns.append([b*96+p*6,D[rol],v,d])
    for b in range(compases):
        if not descanso:
            for p in (0,4,8,12):hit(b,p,"bombo",110 if p==0 else 105)
        if not descanso and (org or b%2==1):
            for p in ((4,12) if org else (12,)): hit(b,p,"caja",79 if org else 69)
        for p in hats:
            if descanso and (b%2 or p!=hats[0]): continue
            if org or p in (hats[0],hats[2]) or b%2: hit(b,p,"hat",76 if p%4==2 else 53,2)
        for p in range(16):
            if not descanso and p%4 and (b*16+p+fase)%ciclo==0:
                if org or b%2: hit(b,p,"capa",61,2);hit(b,p,"perc",64,2)
                if org and energia>=3: hit(b,p,"shaker",47,2)
            if not descanso and org and energia>=4 and p in (6,14): hit(b,p,"ride",58,4)
        if not descanso and b%8==7: hit(b,15,"perc2",68,2)
    return sorted(ns)
