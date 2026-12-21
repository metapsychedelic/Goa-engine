"""Dark progressive original: dos perfiles, un cambio de capa por página.
No se usan máscaras extraídas de temas ni notas de biblioteca como motivo.
"""
import random
from . import grooves_minimal as gm, percusion_minimal as pm, frases_minimal as fm

ESTILOS=("zenon","dark_minimal")
# Cuatro arcos, no una única rampa de energía. Los pesos de 144c
# forman tres capítulos de 32c y uno de 48c (incluida la salida).
PESOS=(8,8,16,12,16,4,8,8,16,12,16,8,8,4)
PESOS_ZEN=(8,12,12,8,20,8,12,8,12,8,20,8,4,4)
ARCOS=(0,0,0,1,1,1,2,2,2,3,3,3,3,3)
APICES=("trenza","pico1","contraluz","pico2")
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
ENERGIAS=(.13,.38,.70,.46,.83,.32,.20,.43,.76,.49,.92,.53,.31,.17)
TARGETS=(
 ("eco",),("pulso",),("pulso","stabs"),("pulso","contra"),
 ("pulso","contra","acido"),("pulso","eco"),("eco",),("pulso",),
 ("pulso","espiral"),("pulso","espiral","acido"),("pulso","acido","stabs"),
 ("pulso","eco"),("pulso",),("eco",))
# Relevos de protagonista cada 4–8 compases, no capas acumulativas.
# El primer pico anticipa el motivo; el segundo lo completa.
RELEVOS={
 "dark_minimal": {
    1:("arp","stabs","acido"),2:("arp","stabs","acido","lead"),
    3:("stabs","arp","acido","eco"),4:("acido","lead","stabs","lead"),
    7:("arp","lead","stabs"),8:("espiral","stabs","arp","lead"),
    9:("acido","eco","stabs","lead"),10:("lead","acido","arp","lead","stabs","lead"),
    11:("stabs","eco","eco"),},
 "zenon": {
    1:("arp","eco","espiral"),2:("arp","espiral","eco","lead"),
    3:("eco","arp","contra","espiral"),4:("lead","arp","espiral","lead"),
    8:("espiral","arp","eco","lead"),9:("arp","eco","lead"),
    10:("arp","lead","espiral","eco","lead"),11:("eco","arp"),},
}

ORDEN=("pulso","contra","acido","stabs","espiral","arp","eco","lead")
# Cada bloque tiene una función rítmica distinta. Las células largas siguen
# siendo la firma, pero dejan paso al contratiempo y al 3+3+2.
BAJOS={
 "zenon": ("none","offbeat","zenon","trote","sincopado","offbeat","none","zenon",
           "trote","zenon","trote","sincopado","offbeat","none"),
 "dark_minimal": ("none","zenon","offbeat","zenon","trote","offbeat","none","sincopado",
                  "zenon","zenon","offbeat","zenon","offbeat","none"),
}
BEATS=("break","aire","pico","tension","pico","aire","break","base",
       "pico","tension","pico","base","aire","break")
ESTILOS_BEAT=tuple(e+s for e in ESTILOS for s in ("","_break","_aire","_tension","_pico"))
FILLS=("sombra","sombra_larga")
FAMILIAS=("zenon",*gm.FAMILIAS)
CELDAS_FAMILIA={
 "offbeat": ((2,2),(6,2),(10,2),(14,2)),
 "trote": ((1,1),(3,1),(6,1),(9,1),(11,1),(14,1)),
 "sincopado": ((2,1),(3,1),(6,2),(10,1),(11,1),(14,2)),
}

# Cada escena desarrolla su propio contraste A–B–A, no un bucle de 16c.
CONTRASTES={
 "entrada":("offbeat","zenon","quebrado"),"trenza":("sincopado","trote","quebrado","hibrido"),
 "mantra":("trote","offbeat"),"pico1":("offbeat","sincopado","rolling"),
 "descenso":("zenon","offbeat"),"retorno":("hibrido","trote"),
 "contraluz":("sincopado","offbeat","quebrado"),"memoria":("trote","sincopado"),
 "pico2":("rolling","hibrido","quebrado","zenon","offbeat","trote","sincopado"),"fragmentos":("offbeat","zenon"),
}

def bajo_paginas(estilo,sid,largo,bajo,manual=False,seed=""):
    """Alternancia de células en unidades de 4c, con retorno reconocible."""
    n=largo//4; paginas=[bajo]*n
    if manual or n<2 or bajo not in FAMILIAS or sid not in CONTRASTES: return paginas
    rng=random.Random(seed+"/groove/"+estilo)
    pool=[f for f in CONTRASTES[sid] if f!=bajo] or [f for f in FAMILIAS if f!=bajo]
    respuesta=rng.choice(pool)
    # La página de 4c es la unidad de exposición y cambio. A–B–C–A
    # cuando hay material; A–B–A si sólo hay dos familias.
    otra=next((f for f in pool if f!=respuesta),bajo)
    for j in range(1,n):
        paginas[j]=(bajo,respuesta,otra,respuesta)[j%4]
        if paginas[j]==paginas[j-1]:paginas[j]=bajo if paginas[j-1]!=bajo else respuesta
    if sid=="memoria" and n>=3:
        paginas[-1]="trote" if bajo!="trote" else "offbeat"  # propulsión antes de la retirada real
    if sid=="pico2" and n>=5:
        otra=next((f for f in CONTRASTES[sid] if f not in (bajo,respuesta)),respuesta)
        paginas[-2]=otra
        paginas[-1]=bajo
    return paginas

# Células de respuesta de 1c, elegidas dentro de la familia de bajo.
# El primer compás expone la familia, después responde con duración y métrica distintas.
RESPUESTAS_BAJO={
 "dark_minimal":{
  "offbeat":(((2,3),(7,1),(10,1)),((1,1),(6,2),(11,3),(15,1)),((2,2),(9,3),(14,1))),
  "trote":(((1,1),(3,1),(7,2),(10,1),(14,1)),((2,1),(5,1),(7,1),(11,1),(13,1),(15,1)),((1,2),(6,1),(9,1),(14,1))),
  "sincopado":(((1,3),(7,1),(10,2),(15,1)),((2,1),(5,2),(11,4)),((3,1),(6,2),(9,1),(13,2)))},
 "zenon":{
  "offbeat":(((2,2),(5,1),(7,1),(10,2),(14,2)),((2,4),(9,1),(11,2),(14,1)),((1,2),(6,3),(10,2),(15,1))),
  "trote":(((1,1),(3,1),(6,1),(7,1),(10,2),(13,1),(15,1)),((2,1),(5,1),(7,1),(9,1),(11,1),(14,2)),((1,2),(6,1),(9,1),(11,1),(15,1))),
  "sincopado":(((2,1),(3,1),(7,2),(10,1),(13,1),(15,1)),((1,2),(5,1),(7,1),(10,3),(14,2)),((2,2),(6,1),(9,2),(11,1),(14,2)))}
}
def celda_familia(familia,estilo,m,sid,b,largo,manual=False,seed=""):
    if familia=="none": return []
    fase=b%4
    # A–B–A–B': una célula vuelve cada dos compases. La respuesta
    # pertenece a la página, no cambia arbitrariamente cada vuelta.
    if familia in gm.FAMILIAS and (not manual or familia not in CELDAS_FAMILIA):
        pasos=gm.pagina(familia,seed if not manual else None,b//4)[fase]
        mask=gm.mascara(pasos)
    elif familia=="zenon":
        mask=celda(estilo,m,sid,b,largo)
        if not manual:
            if fase%2==0:
                mask=celda(estilo,m,sid,b-fase,largo)
            else:
                banco=MASCARAS[estilo]
                idx=(m["fase"]+FASES.get(sid,0)+1+b//4)%len(banco)
                mask=banco[idx]
    else:
        mask=CELDAS_FAMILIA[familia]
        if not manual and fase%2:
            banco=RESPUESTAS_BAJO[estilo][familia]
            mask=banco[(m["fase"]+b//4)%len(banco)]
    if not manual and b%8==7 and sid not in ("entrada","disolucion"):
        mask=tuple((p,d) for p,d in mask if p<12)
    if not manual:
        # La síncopa tiene contexto: un contratiempo reconocible por mitad
        # y los ataques de semicorchea débil conservan su papel de pickup.
        mask=list(mask)
        for inicio in (0,8):
            indices=[j for j,(p,d) in enumerate(mask) if inicio<=p<inicio+8]
            if indices and not any(mask[j][0]%4==2 for j in indices):
                candidatos=[(abs(mask[j][0]-q),j,q) for j in indices for q in (inicio+2,inicio+6)]
                _,j,q=min(candidatos)
                mask[j]=(q,mask[j][1])
        mask=sorted(mask)
    return [(p,min(d,16-p,mask[j+1][0]-p if j+1<len(mask) else 16-p))
            for j,(p,d) in enumerate(mask)]

def mascaras_seccion(plan,s):
    """Fuente rítmica única para bajo, beat y frases de una sección."""
    o=plan["opciones"]
    if o.get("raga") or s["bajo"] not in (*FAMILIAS,"none"): return None
    largo=s["compases"]
    paginas=s.get("bajo_paginas",[s["bajo"]]*(largo//4))
    manual="bajo" in o["secciones"].get(s["id"],{})
    return [celda_familia(paginas[b//4],o["estilo"],plan["motivo_dark"],s["id"],b,largo,manual,s["seed"]+"/"+o["estilo"])
            for b in range(largo)]

def anclas(mask):
    """Dos acentos reales del bajo, uno por mitad; no son notas nuevas."""
    if not mask: return ()
    grupos=([p for p,d in mask if p<8],[p for p,d in mask if p>=8])
    return tuple(next((p for p in g if p%4==2),g[0]) for g in grupos if g)

def encajar_frase(frase,mask,rol):
    """Desplazar la frase como bloque a un acento o su respuesta próxima.
    Conserva intervalos, duraciones y fusas; no cuantiza cada nota por separado.
    """
    a=anclas(mask)
    if not a or not frase: return frase
    primero=frase[0][0]
    respuesta=tuple(p+2 for p in a if p+2<16)
    preferidos=respuesta if rol in ("eco","contra","acido") else a
    candidatos=tuple(sorted(set(a+respuesta)))
    objetivo=min(candidatos,key=lambda p:(abs(p-primero)+(0 if p in preferidos else .25),p))
    delta=objetivo-primero
    if abs(delta)>2 or int(delta)!=delta or primero+delta<0 or max(p*6+d for p,g,d,v in frase)+delta*6>96:
        return frase
    return [(p+delta,g,d,v) for p,g,d,v in frase]


def grado_bajo(estilo,m,b,j,n):
    """Motivo de bajo de 4c: pedal, respuesta, movimiento y resolución."""
    fase=b%4
    if fase in (0,2): return 0
    if estilo=="zenon":
        if fase==1: return (0,0,4,0,2,0)[j%6]
        return (0, m["grados"][1],-1,0)[j%4] if j<n-1 else 0
    if fase==1: return (0,0,-1,0,0)[j%5]
    return -1 if j==n-2 and n>1 else 0


def frontera(estilo,a,b,remates,fuerza):
    """Sólo unas fronteras reciben percusión de enlace. El resto respira."""
    sid=b["id"]; cambia=a["bajo"]!=b["bajo"]
    if b["tipo"]=="break": return "corte_seco",8,"sombra"
    if sid=="retorno": return "drop",4,"sombra"
    if b["tipo"]=="climax":
        if sid=="pico2": return "rise_largo",32,"sombra_larga"
        return "redoble_crash",8,"sombra"
    if a["id"] in ("trenza","contraluz"): return "respiro",8,"sombra"
    if remates and fuerza>=.35 and sid in ("trenza","mantra","contraluz","memoria"):
        return "respiro",8 if sid in ("trenza","contraluz") else 16,"sombra"
    if cambia or b["tipo"] in ("bajada","outro") or sid=="entrada":
        return "respiro",4,"sombra"
    return None

def relevos_internos(s):
    """Un enlace breve cuando cambia el protagonista, no en cada página.
    El groove sigue; no se genera un redoble nuevo."""
    ultimo=-2
    for j in range(1,len(s["ventanas"])):
        antes,despues=s["ventanas"][j-1:j+1]
        nuevos=set(despues)-set(antes)-{"pulso"}
        if not nuevos or j-ultimo<2: continue
        if not nuevos.intersection(("lead","acido","arp","contra","espiral")): continue
        yield (s["desde"]+4*j)*16
        ultimo=j


def fill(tipo,pasos,seed,D):
    """Golpes fantasma espaciados; el kick base permanece a negras."""
    rng=random.Random(f"sombra:{seed}:{tipo}")
    largo=tipo=="sombra_larga"
    posiciones=(12,8,5,3) if largo else ((4,2) if pasos>=4 else (2,))
    notas=[]
    for k,restan in enumerate(p for p in posiciones if p<=pasos):
        rol="tom" if largo and k==0 and "tom" in D else "caja"
        if rol not in D: rol="hat" if "hat" in D else "tom"
        if rol in D:
            vel=(38+6*k if largo else 40+8*k)+rng.randrange(0,5)
            notas.append([(pasos-restan)*6,D[rol],vel,2])
    return notas



def escena(estilo,i,sid,tipo):
    bajo=BAJOS[estilo][i]
    energia=ENERGIAS[i] if estilo=="zenon" else min(.77,ENERGIAS[i]*.9)
    beat=estilo if BEATS[i]=="base" else estilo+"_"+BEATS[i]
    # Pedal estable, muy ocasional cambio del pad solo (no mueve el bajo).
    prog="pedal_sa" if estilo=="dark_minimal" or sid not in ("vacio","pico2","fragmentos") else "pedal_iv"
    return NOMBRES[i],energia,bajo,"solo_pad",beat,prog,16


def ventanas(estilo,i,largo,seed,reparto,anterior,complejidad,roles):
    """Una operación de orquestación por página: entra, sale o permanece una voz."""
    destinos=list(TARGETS[i])
    limite=2 if estilo=="dark_minimal" or complejidad<55 else 3
    rutas={r:(reparto[pid]["salida"],reparto[pid]["canal"]) if reparto is not None else pid
           for pid,r in zip(("sec"+str(i) for i in range(len(roles))),roles)
           if reparto is None or pid in reparto}
    actual=[x for x in anterior if x in rutas]
    res=[]
    n=largo//4
    relevo=RELEVOS[estilo].get(i)
    rng=random.Random(seed+"/relevos")
    interlocutor=rng.choice(("arp","stabs") if estilo=="dark_minimal" else ("arp","espiral"))
    for pagina in range(n):
        objetivo=list(destinos[:limite])
        if relevo:
            # Una idea dura 4–8c; un capítulo de 16c vuelve a respirar.
            # No estirar una célula al aumentar la duración total.
            protagonismo=relevo[pagina%len(relevo)] if n>=len(relevo) else relevo[min(len(relevo)-1,pagina*len(relevo)//n)]
            if (i in (4,10) or i in (2,8) and n>=2) and pagina==n-1: protagonismo="lead"
            objetivo=["pulso",protagonismo]
            # El eco de la entrada hace de puente; el arpegio se revela
            # incluso antes de completar la entrada del ostinato.
            if i==1 and pagina==0: objetivo=[protagonismo,"pulso"]
            if i==1 and pagina==1: objetivo=["pulso","arp"]
            # Centro del clímax: retira el pulso y deja que dialoguen dos
            # frases distintas, no dos instrumentos repitiendo el mismo ostinato.
            if i==10 and n>=4 and n//3<=pagina<min(n-1,2*n//3+1):
                objetivo=["lead",interlocutor if pagina%2==0 else ("acido" if estilo=="dark_minimal" else "eco")]
            if limite==3 and i in (3,4,8,9,10) and (pagina%2==1 or i in (4,10)):
                tercero="espiral" if protagonismo in ("acido","lead") else "eco"
                if tercero not in objetivo: objetivo.append(tercero)
        elegidas=[]
        for r in objetivo:
            candidatos=(r,)+ORDEN
            nuevo=next((x for x in candidatos if x in rutas and rutas[x] not in {rutas[y] for y in elegidas}),None)
            if nuevo: elegidas.append(nuevo)
        if not elegidas: return [],anterior
        sobra=next((r for r in actual if r not in elegidas),None)
        falta=next((r for r in elegidas if r not in actual),None)
        if not actual:
            actual=[elegidas[0]]
        elif sobra:
            restantes=[r for r in actual if r!=sobra]
            if falta and rutas[falta] not in {rutas[x] for x in restantes}:
                actual=restantes+[falta] # relevo directo sin una página vacía
            else: actual=restantes
        elif falta and rutas[falta] not in {rutas[x] for x in actual}:
            actual.append(falta)
        res.append(list(actual))
    return res,actual


def fondo(ventanas,estilo,reparto,roles):
    """Añadir fondo a páginas estables sin quitar voces ni cambiar sus entradas.
    La primera y última página quedan intactas para conservar los relevos.
    """
    pid="sec"+str(roles.index("espiral"))
    if reparto is not None and pid not in reparto: return []
    max_voces=3 if estilo=="zenon" else 2
    paginas=[]
    base=[list(v) for v in ventanas]
    for i in range(1,len(base)-1):
        vs=base[i]
        if not vs or len(vs)>=max_voces or "espiral" in vs: continue
        # No superponer otro cambio de voz a la entrada/salida de la espiral.
        if vs!=base[i-1] or vs!=base[i+1]: continue
        if reparto is not None and any(reparto[pid]==reparto.get("sec"+str(roles.index(r))) for r in vs): continue
        paginas.append(i)
        ventanas[i]=[*vs,"espiral"]
    return paginas



def motivo(seed,estilo):
    rng=random.Random(seed+"/"+estilo)
    m=dict(mascara=[list(x) for x in MASCARAS[estilo][rng.randrange(len(MASCARAS[estilo]))]],
                ciclo=rng.choice((5,7)) if estilo=="zenon" else rng.choice((7,9)),
                grados=[0,rng.choice((1,2,4)),0,rng.choice((-1,1,3))],
                fase=rng.randrange(5))
    # Semilla independiente: no altera las células de bajo ya establecidas.
    frase=random.Random(seed+"/"+estilo+"/enganche")
    m["hook"]=[0,frase.choice((1,2,3)),frase.choice((4,5,6)),frase.choice((-1,1,2))]
    m["ritmo"]=frase.choice((0,1,2))
    m["respuesta"]=[m["hook"][1],frase.choice((-2,-1,1)),m["hook"][2],0]
    # Motivos II y III, independientes de la célula de bajo y de A; IV
    # recupera A para que el final se reconozca como el mismo viaje.
    m["capitulos"]=[
        {"hook":[0,frase.choice((-2,-1)),frase.choice((2,3,4)),frase.choice((1,5))],
         "respuesta":[4,2,-1,0],"ritmo":(m["ritmo"]+1)%3},
        {"hook":[0,frase.choice((3,4,5)),frase.choice((1,2)),frase.choice((5,6))],
         "respuesta":[5,3,1,0],"ritmo":(m["ritmo"]+2)%3}]
    return m


# Relación con el motivo madre por sección: conservar identidad con cambios de groove.
FASES={"entrada":0,"trenza":1,"mantra":1,"pico1":2,"descenso":3,
       "retorno":0,"contraluz":3,"memoria":1,"pico2":2,"fragmentos":3,"disolucion":0}

def celda(estilo,m,sid,b,largo):
    fase=FASES.get(sid,0)
    banco=MASCARAS[estilo]
    madre=tuple(tuple(x) for x in m["mascara"])
    idx=banco.index(madre)
    # En el segundo clímax, combinar la célula A con una respuesta B.
    if sid=="pico2" and b%4>=2: fase=1
    if sid=="entrada" and b<4: return madre[:2]
    mask=banco[(idx+fase)%len(banco)]
    if sid in ("descenso","disolucion"): mask=mask[:2]
    if b%8==7 and sid not in ("entrada","disolucion"):
        mask=tuple((p,d) for p,d in mask if p<12)+((15,1),)
    if b==largo-1 and sid in ("memoria","mantra","descenso"):
        mask=tuple((p,d) for p,d in mask if p<12)
    return [(p,min(d, (mask[j+1][0]-p) if j+1<len(mask) else 16-p))
            for j,(p,d) in enumerate(mask)]


def espiral(m,estilo,ton,raiz,compas,b,energia):
    """Ostinato de fondo de 2–3 alturas: fase continua, acento suave, sin CC."""
    ciclo=m["ciclo"]
    fase=m["fase"]%ciclo
    grados=(0,4,0,1) if estilo=="zenon" else (0,0,1,0)
    # El último grado alterna sólo cada ocho compases, sin alterar el pulso.
    variacion=(b//8)%2
    ns=[]
    for j,paso in enumerate((2,6,10,14) if estilo=="zenon" else (2,10)):
        k=(compas*(4 if estilo=="zenon" else 2)+j+fase)%ciclo
        grado=grados[k%len(grados)]
        # Patrón de acentos auto-semejantes en nota, compás y grupo de 4.
        relieve=(1,-1,0,-1)
        relieve_local=relieve[j%4]+relieve[compas%4]+relieve[(compas//4)%4]
        if variacion and k%len(grados)==3: grado=0 if estilo=="dark_minimal" else 2
        n=ton.nota(72+ton.tonica,raiz+grado,"escala")
        vel=max(40,min(61,43+round(energia*12)+(5 if k%4==0 else 0)+2*relieve_local))
        ns.append([compas*96+paso*6,n,vel,min(5 if k%4==0 else 4,96-paso*6)])
    return ns



def frase_motivo(m,estilo,rol,sid,b,largo,recta=False):
    """Dos semifrases de 4c: motivo A y respuesta B. Cada rol tiene su
    propio ritmo, función y registro. El tema A vuelve en el clímax."""
    A=m["hook"]; B=m["respuesta"]; organico=estilo=="zenon"
    fase=b%8; segunda=fase>=4; compas=fase%4
    cima=sid=="pico2"; pico=sid in APICES
    # La mutación aparece en el desarrollo; el clímax recupera A y completa B.
    h=B if segunda or sid in ("mantra","memoria") else A
    ritmos=((2,7,12),(3,9,14),(1,6,11))
    p,q,r=ritmos[m["ritmo"]]
    # Motivo madre: apoyos de negra/corchea, anticipaciones breves.
    # Las cuatro posiciones son diferentes, pero el acento se entiende
    # en relación con la negra y no con una máscara aleatoria.
    if rol=="lead":
        patrones=(((0,h[0]),(6,h[1]),(10,h[2])),((4,h[2]),(10,h[1])),
                  ((2,h[0]),(6,h[1]),(8,h[2]),(14,h[3])),((4,h[3]),(12,0)))
        if organico:
            patrones=(((2,h[0]),(4,h[1]),(10,h[2])),((4,h[2]),(8,h[1]),(14,h[3])),
                      ((0,h[0]),(6,h[1]),(10,h[2]),(12,0)),((4,h[3]),(10,0)))
        pares=list(patrones[compas])
        if cima and compas==3 and b<largo-1: pares.append((14,h[2]))
    elif rol=="contra":
        patrones=(((6,h[1]),),((10,h[2]),(14,h[3])),
                  ((4,h[3]),(10,h[0])),((10,0),))
        pares=list(patrones[compas])
    elif rol=="arp":
        # Ataques de apoyo y pickups: la última nota de una ráfaga
        # aterriza exactamente en negra o corchea, no entre ambas.
        if organico:
            bancos=(((4,5,6,8),(0,1,2,3)),((10,11,12),(2,1,0)),
                    ((2,3,4,6),(0,1,2,1)),((6,8),(1,0)))
        else:
            bancos=(((4,5,6),(0,2,1)),((10,11,12),(2,1,0)),
                    ((6,7,8,10),(1,0,2,3)),((2,4),(3,0)))
        pasos,orden=bancos[(compas+(2 if segunda else 0))%4]
        pasos=list(pasos)
        if not recta and compas in (0,2) and len(pasos)>=3:
            pasos[1]=pasos[0]+.5
        pares=[(p,h[g]) for p,g in zip(pasos,orden)]
        if compas==3 and segunda: pares=pares[:1]
    elif rol=="acido":
        patrones=(((2,h[0]),(6,h[1]),(10,h[0])),((6,h[1]),(10,h[0]),(14,h[2])),
                  ((2,h[0]),(5,h[1]),(6,h[2]),(10,h[3])),((2,h[3]),(6,0),(10,0)))
        pares=[(p,min(4,g)) for p,g in patrones[compas]]
        if not pico and compas==0: pares=pares[::2]
    elif rol=="eco":
        if compas in (0,2): return []
        pares=[(10,h[3] if compas==1 else 0)]
    else:
        pares=[(2,h[0]),(10,h[1])]
    # Último compás: signo de puntuación musical, no repetir otra vuelta.
    if b==largo-1:
        pares=[(p,g) for p,g in pares if p<11]
    largo_nota=(15 if organico else 10) if rol=="lead" else 18 if rol=="eco" else 7 if rol=="contra" else 3 if rol=="arp" else 4
    return [(p,g,int(min(largo_nota+(5 if rol=="lead" and compas==1 else 0),96-p*6,
                         (pares[j+1][0]-p)*6-1 if j+1<len(pares) else 96)),
             (5 if p%2==0 else -14)+(3 if cima and g==h[2] and p%2==0 else 0)) for j,(p,g) in enumerate(pares)]


def atmosfera(plan,s,notas,ton,raices):
    """Ambiente respirado: respuestas espaciales y nubes tonales.
    No supone CC, programa, ni sample. Las colas reales dependen del patch.
    La pista FX se reserva en las fronteras para el enlace de Estudio.
    """
    o=plan["opciones"]; atm=o["ambientacion"]/100
    if not atm: return
    sid=s["id"]; ini=s["desde"]; largo=s["compases"]
    organic=o["estilo"]=="zenon"
    rng=random.Random(s["seed"]+"/atm")
    puentes=[(t["desde"]*6,t["hasta"]*6) for t in plan["transiciones"]
             if t["fx"]["on"] and t["fx"]["pista"]=="fx"]
    for pid in ("fx","texturas"):
        notas[pid]=[x for x in notas.get(pid,[]) if not ini*96<=x[0]<(ini+largo)*96]
    def efecto(b,paso,grado,vel,dur):
        t=(ini+b)*96+paso*6
        if any(t<fin and t+dur>inicio for inicio,fin in puentes): return
        n=ton.nota(60+ton.tonica,raices[b]+grado,"escala")
        notas["fx"].append([t,n,vel,dur])
    # Contrapunto tímbrico de cuatro compases: sonido/respiración/respuesta.
    if sid not in ("portal","salida"):
        for b in range(0,largo,4):
            grado=rng.choice((1,2,4,5) if organic else (-1,0,1,4))
            v=round(35+atm*32+s["energia"]*7)
            efecto(b,10,grado,v-5,5+rng.randrange(4))
            if b+1<largo: efecto(b+1,6,grado-2,max(22,v-14),8)
            if b+3<largo and sid not in ("vacio","disolucion","descenso"):
                efecto(b+3,12,0,max(25,v-12),12)
    # Movimiento lento y huecos entre nubes; los pads existentes no cambian.
    for b in range(0,largo,4 if sid in ("vacio","memoria","pico2") else 8):
        if sid in ("entrada","retorno") and b==0: continue
        grado=(4 if organic else 1) if (b//4)%2==0 else (2 if organic else 0)
        n=ton.nota(60+ton.tonica,raices[b]+grado,"escala")
        vel=round(28+atm*28+(8 if sid in ("vacio","memoria","pico2") else 0))
        notas["texturas"].append([(ini+b)*96+12,n,vel,min(260,(largo-b)*96-12)])


def componer(plan,notas,protegida):
    from .escalas import Tonalidad
    from .estudio import raices_de
    o=plan["opciones"]
    estilo=o["estilo"]; m=plan["motivo_dark"]; organic=estilo=="zenon"
    ton=Tonalidad(o["tonica"],o["escala"])
    if o["raga"]: return
    root=36+ton.tonica
    if root>43: root-=12
    capitulos=fm.motivos(o["seed_riff"] or o["seed"],estilo)
    for s in plan["secciones"]:
        cap=fm.CAPITULOS[s["id"]]
        ini,largo=s["desde"],s["compases"]; fin=ini+largo
        raices=[0]*largo if s["armonia"]=="solo_pad" else raices_de(dict(s,modo=s["armonia"]),largo)
        mascaras=mascaras_seccion(plan,s)
        if s["bajo"] in FAMILIAS:
            notas["bajo"]=[x for x in notas.get("bajo",[]) if not ini*96<=x[0]<fin*96]
            for b in range(largo):
                # Célula de bajo por sección, respuesta y remate de frase.
                familia=s.get("bajo_paginas",[s["bajo"]]*(largo//4))[b//4]
                mask=mascaras[b]
                for j,(paso,dur) in enumerate(mask):
                    g=0
                    if "bajo" not in o["secciones"].get(s["id"],{}) and o["armonia_variada"] and s["id"] not in ("descenso","disolucion"):
                        g=grado_bajo(estilo,m,b,j,len(mask))
                        if b%8==7 and j==len(mask)-1: g=0
                    n=ton.nota(root,raices[b]+g,"escala")
                    vel=101 if paso in anclas(mask) else 88 if paso%4==2 else 74
                    if organic and j%3==1: vel+=4
                    limite=96-paso*6
                    if o["bajo_definido"] or "bajo" not in o["secciones"].get(s["id"],{}): limite=min(limite,(4-paso%4)*6-1)
                    notas["bajo"].append([(ini+b)*96+paso*6,n,vel,max(1,min(dur*6-1,limite))])
        if s["id"]=="portal" and plan.get("obertura"): continue
        atmosfera(plan,s,notas,ton,raices)
        # Drones deliberados: cruzar los límites de clip con ataques nuevos,
        # no dejar que el pad nativo de pedal único desaparezca tras la intro.
        notas["pads"]=[x for x in notas.get("pads",[]) if not ini*96<=x[0]<fin*96]
        if s["tipo"] in ("intro","break","outro","bajada") or (organic and s["tipo"]=="climax" and s["id"]!="pico2"):
            for b in range(0,largo,8):
                for g in ((0,1) if b==0 else (0,4)) if s["id"]=="vacio" else (0,4) if organic else (0,):
                    n=ton.nota(48+ton.tonica,raices[b]+g,"escala")
                    notas["pads"].append([(ini+b)*96,n,54 if organic else 48,min(8 if o.get("pads_cohesivos",True) else 4,largo-b)*96-8])
        # Arcos armónicos contrastantes sin cargar el sub: díadas sobre
        # pedal, heredadas del Chillgressive/Goa; no acordes continuos.
        if o["armonia_variada"] and s["id"] in ("mantra","retorno","contraluz","pico2"):
            colores={"mantra":((0,2),(0,4)),"retorno":((2,4),(0,4)),
                     "contraluz":((1,4),(0,2)),"pico2":((0,4),(2,5))}[s["id"]]
            for b in range(0,largo,8):
                for g in colores[(b//8)%2]:
                    n=ton.nota(48+ton.tonica,g,"escala")
                    notas["pads"].append([(ini+b)*96,n,44 if organic else 40,min(3,largo-b)*96-12])
        if s["id"]=="memoria" and largo>=4:
            b=largo-4
            for g in (0,4):
                notas["pads"].append([(ini+b)*96,ton.nota(60+ton.tonica,raices[b]+g,"escala"),45,4*96-24])
        for pid,r in plan["roles"].items():
            manual=o["secciones"].get(s["id"],{}).get("voces",{}).get(r,{})
            if protegida(plan,s,r) and (not manual.get("seed") or manual.get("familia") not in (None,"","auto") or r==plan.get("voz_biblioteca")): continue
            if o["reparto"] is not None and pid not in o["reparto"]: continue
            ns=[x for x in notas.get(pid,[]) if not ini*96<=x[0]<fin*96]
            mm=motivo(manual["seed"],estilo) if manual.get("seed") else m
            arco=s.get("arco_minimal",0)
            if arco in (1,2) and not manual.get("seed"):
                mm={**mm,**mm["capitulos"][arco-1]}
            # Una célula rítmica repetida; el ciclo sigue su fase a través de las barras.
            fase=random.Random((manual.get("seed") or o["seed"])+r).randrange(mm["ciclo"])
            for b in range(largo):
                if r not in s["ventanas"][b//4]: continue
                if r=="espiral" and b//4 in s.get("espiral_fondo",()):
                    ns.extend(espiral(mm,estilo,ton,raices[b],ini+b,b,s["energia"]))
                    continue
                # Si un break corto no admite una voz adicional, reutilizar
                # el eco como ostinato fractal tenue sobre pads de varios compases.
                if s["id"]=="vacio" and r=="eco" and not s.get("espiral_fondo"):
                    ns.extend(espiral(mm,estilo,ton,raices[b],ini+b,b,s["energia"]))
                    continue
                # Desarrollo temático sólo en protagonistas; las células
                # pulso, stabs y espiral conservan su identidad.
                if r in ("eco","contra","arp","lead","acido","stabs","espiral") and s["id"] in (
                    "entrada","trenza","mantra","pico1","descenso","vacio","retorno","contraluz","memoria","pico2","fragmentos"):
                    centro=48 if r in ("acido","stabs") else 60 if r in ("contra","espiral") else 72 if r in ("arp","eco","lead") else 60
                    if r=="lead": centro=72 if s["id"]=="pico2" else 60
                    if r=="arp" and b%8 in (1,3,5,7): centro=60
                    if r=="eco" and b%8==3: centro=60
                    basevel=72 if organic else 67
                    if r=="arp": basevel-=10
                    # Cada capítulo tiene un contorno de respuesta propio;
                    # la frase madre reaparece en los picos.
                    frase=mm
                    if r in ("arp","contra") and s["id"] not in ("entrada","pico1","pico2") and b%16>=8:
                        local=motivo(s["seed"]+"/"+(manual.get("seed") or "")+"/"+str(b//16),estilo)
                        frase={**mm,"respuesta":local["respuesta"],"hook":local["hook"],"ritmo":local["ritmo"]}
                    if r=="lead": basevel+=10 if s["id"]=="pico2" else 4
                    if r=="eco": basevel-=8
                    figura=fm.frase(cap,capitulos,r,b,largo,s["seed"]) if not manual.get("seed") else None
                    if figura is None:
                        if r in ("stabs","espiral"):
                            figura=[(p,mm["grados"][j%4],4,0) for j,p in enumerate((2,10) if r=="espiral" else (6,14))]
                        else:
                            figura=frase_motivo(frase,estilo,r,s["id"],b,largo,o["rejilla_recta"])
                    for paso,g,d,acento in figura:
                        n=ton.nota(centro+ton.tonica,raices[b]+g,"escala")
                        if r in ("arp","lead","eco"):
                            techo=80 if r!="lead" else 83 if s["id"]=="pico2" else 77
                            while n>techo: n-=12
                            while n<62: n+=12
                        ns.append([(ini+b)*96+int(paso*6),n,min(95,basevel+acento),d])
                    continue
                if r=="eco" and b%2==0: continue
                if r=="lead" and b%4 not in (1,3): continue
                if r=="pulso":
                    acentos=anclas(mascaras[b]) if mascaras else ()
                    pasos=acentos if organic else acentos[:1]
                    if not pasos: pasos=(2,10) if organic else (6,)
                    if b%8==7: pasos=pasos[:1]
                elif r in ("contra","espiral","arp"):
                    pasos=(2,6,10,14) if organic else (2,10)
                elif r=="acido": pasos=(3,9,15) if organic else (3,11)
                elif r=="stabs":
                    pasos=(6,14) if organic else (10,)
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


def percusion(estilo,compases,seed,D,energia,variacion,grooves=None,mascaras=None,situaciones=False):
    """Groove de precisión: células y respuestas, microacentos, huecos.
    Funciona en cuatro sonidos Circuit y se abre a un kit multitimbral.
    """
    rng=random.Random(str(seed)+"/perc/"+estilo)
    org=estilo.startswith("zenon")
    descanso=estilo.endswith("_break")
    aire=estilo.endswith("_aire"); tension=estilo.endswith("_tension"); pico=estilo.endswith("_pico")
    fase=rng.randrange(7); giro=rng.randrange(3)
    # Dos gramáticas de groove y pares de acentos. El nombre de familia
    # compartido con el bajo gobierna la respuesta de hats y percusión.
    bancos=((2,6,10,14),(1,3,6,9,11,14),(2,5,8,11,14),(1,6,9,14)) if org else (
            (2,6,10,14),(2,5,7,11,14),(3,6,9,14),(1,5,10,13))
    capas=((3,7,12,15),(1,6,9,14),(3,9,13),(5,8,11,15)) if org else (
           (5,11),(3,9,15),(2,8,13),(1,7,11))
    familias={"offbeat":0,"trote":1,"sincopado":2,"zenon":3,"none":0,"rolling":1,"quebrado":2,"hibrido":3}
    ns={}
    def hit(b,p,rol,v,d=3):
        if rol not in D or not 0<=p<16: return
        t=b*96+p*6; key=(t,D[rol])
        n=[t,D[rol],v,d]
        if key not in ns or ns[key][2]<v: ns[key]=n
    for b in range(compases):
        pagina=b//4; frase=b%4
        if not descanso:
            for p in (0,4,8,12):hit(b,p,"bombo",110 if p==0 else 105)
        if descanso:
            # Sin bombo/caja; pequeñas figuras que mantienen la subdivisión.
            if b%4 in (1,2):
                hit(b,6,"hat",43,2)
                hit(b,13,"capa",40,3)
            if b%4==3: hit(b,14,"hat",48,2)
            continue
        familia=grooves[pagina] if grooves and pagina<len(grooves) else ("offbeat","trote","sincopado","zenon")[(pagina+giro)%4]
        # Biblioteca aprobada: straight en exposición y pico, síncopas
        # en tensión y alternancia de páginas. Las capas de kit comparten seed.
        if mascaras is not None and b<len(mascaras) and not aire:
            nombre=pm.perfil(estilo,seed,familia,pagina,situaciones)
            for p,rol,v,d in pm.golpes(nombre,seed,b,mascaras[b],pico):
                hit(b,p,rol,v,d)
            continue
        base=familias.get(familia,0)
        apoyo=None
        if familia in gm.FAMILIAS and mascaras and b<len(mascaras):
            apoyo=gm.apoyo(familia,tuple(p for p,d in mascaras[b]),str(seed),b)
        if not aire or (org and pagina%2 and frase==3):
            # Síncopa, backbeat o sensación a medio tiempo sobre bombo 4/4.
            if org: caja=(4,12)
            elif tension and familia in ("zenon","sincopado"): caja=(8,)
            else: caja=(12,)
            if apoyo and not aire: caja=apoyo[0]
            for p in caja: hit(b,p,"caja",65 if pico else 59)
            if (pico or tension) and frase==3: hit(b,11,"caja",25,2)
        idx=(base+(1 if frase%2 else 0))%len(bancos)
        acentos=anclas(mascaras[b]) if mascaras and b<len(mascaras) else ()
        # Offbeat audible y continuo; los adornos responden al bajo.
        hats=set((2,10) if aire else (2,6,10,14))
        if not aire: hats.update(p for p in bancos[idx] if p in acentos or frase%2)
        elif frase in (1,3):
            hats.add(6 if frase==1 else 14)
        if apoyo and not aire: hats=set(apoyo[1])
        for p in sorted(hats):
            hit(b,p,"hat",(70 if p in (2,10) else 59 if p%4==2 else 37)+(3 if pico else 0),2)
        # Respuesta sincopada en el cuarto compás; no imitar la caja.
        patron=capas[(base+(1 if frase%2 else 0))%len(capas)]
        if acentos:
            # Doble al acento secundario una vez, y contesta después del
            # primero; sólo dos golpes de capa en los compases normales.
            respuesta=(acentos[0]+2)%16
            patron=tuple(sorted(set((respuesta,acentos[-1]))))
            if fase%2 and frase==3: patron=patron+(14,)
        if apoyo and not aire: patron=apoyo[2]
        for j,p in enumerate(patron):
            if aire and (j!=0 or frase not in (1,3)): continue
            if not org and frase==1 and j>0: continue
            if not pico and not tension and j>1 and frase!=3: continue
            if frase==3 and p>=13: continue  # microcorte de anticipación
            hit(b,p,"capa",43+(5 if p%2==0 else 0)+(4 if pico else 0),3)
            if org or pico or frase==3: hit(b,p,"perc",50+(5 if j==0 else 0),2)
        for p in range(1,16,2):
            if p in (3,11) and (org or tension or pico):
                hit(b,p,"shaker",41+(5 if p%4==1 else 0),2)
        if pico:
            for p in (6,14):hit(b,p,"ride",52 if org else 45,3)
        if frase==3 and not aire:
            hit(b,14,"perc2",40,2)
            hit(b,15,"tom" if "tom" in D else "capa",36,2)
        if tension and frase==2: hit(b,15,"hat",47,2)
    return sorted(ns.values())
