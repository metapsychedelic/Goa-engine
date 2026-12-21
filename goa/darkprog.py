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
# Relevos de protagonista cada 4–8 compases, no capas acumulativas.
# El primer pico anticipa el motivo; el segundo lo completa.
RELEVOS={
 "dark_minimal": {
    1:("eco","eco","contra"),2:("stabs","stabs","contra","contra"),
    3:("contra","arp","arp","acido"),4:("acido","lead","lead","contra"),
    7:("eco","contra"),8:("espiral","espiral","arp","contra"),
    9:("contra","acido","acido","lead"),10:("lead","lead","acido","lead","lead","stabs"),
    11:("stabs","eco","eco"),},
 "zenon": {
    1:("eco","contra"),2:("stabs","contra","arp"),3:("arp","contra","acido"),
    4:("contra","acido","lead"),8:("espiral","arp","contra"),
    9:("espiral","acido","lead"),10:("acido","lead","lead","contra","lead"),
    11:("contra","eco"),},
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
BEATS=("break","aire","base","tension","pico","aire","break","base",
       "tension","aire","pico","base","aire","break")
ESTILOS_BEAT=tuple(e+s for e in ESTILOS for s in ("","_break","_aire","_tension","_pico"))
FILLS=("sombra","sombra_larga")
FAMILIAS=("zenon","offbeat","trote","sincopado")
CELDAS_FAMILIA={
 "offbeat": ((2,2),(6,2),(10,2),(14,2)),
 "trote": ((1,1),(3,1),(6,1),(9,1),(11,1),(14,1)),
 "sincopado": ((2,1),(3,1),(6,2),(10,1),(11,1),(14,2)),
}

def bajo_paginas(estilo,sid,largo,bajo,manual=False):
    """Cambios claros de groove en páginas completas, sin tocar un override."""
    paginas=[bajo]*(largo//4)
    if manual or len(paginas)<3: return paginas
    if sid=="memoria":
        # Un espacio anticipa el clímax, con la percusión aún en movimiento.
        paginas[-1]="none"
    elif sid=="pico2" and len(paginas)>=5:
        respuesta="zenon" if estilo=="zenon" else "trote"
        centro=len(paginas)//2
        paginas[centro-1:centro+1]=[respuesta,respuesta]
    elif sid=="mantra" and len(paginas)>=4:
        paginas[-1]="offbeat"
    return paginas

def celda_familia(familia,estilo,m,sid,b,largo):
    if familia=="zenon": return celda(estilo,m,sid,b,largo)
    if familia=="none": return []
    mask=CELDAS_FAMILIA[familia]
    if b%8==7 and sid not in ("entrada","disolucion"):
        # La última respuesta deja medio tiempo de aire, sin galopes.
        mask=tuple((p,d) for p,d in mask if p<14)
    return mask


def frontera(estilo,a,b,remates,fuerza):
    """Sólo unas fronteras reciben percusión de enlace. El resto respira."""
    sid=b["id"]; cambia=a["bajo"]!=b["bajo"]
    if b["tipo"]=="break": return "corte_seco",4,"sombra"
    if sid=="retorno": return "drop",4,"sombra"
    if b["tipo"]=="climax":
        if sid=="pico2": return "rise_largo",32,"sombra_larga"
        return "redoble_crash",16,"sombra"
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
    for pagina in range(n):
        objetivo=list(destinos[:limite])
        if relevo:
            # Comprimir la frase en formatos cortos; reservar el pico final al lead.
            protagonismo=relevo[min(len(relevo)-1,pagina*len(relevo)//n)]
            if i==10 and pagina==n-1: protagonismo="lead"
            objetivo=["pulso",protagonismo]
            if limite==3 and i in (3,4,8,9,10):
                objetivo.append("espiral" if protagonismo in ("acido","lead") else "acido")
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
    for paso in range(16):
        absoluto=compas*16+paso+fase
        if absoluto%ciclo: continue
        k=absoluto//ciclo
        grado=grados[k%len(grados)]
        if variacion and k%len(grados)==3: grado=0 if estilo=="dark_minimal" else 2
        n=ton.nota(72+ton.tonica,raiz+grado,"escala")
        vel=43+round(energia*12)+(5 if k%4==0 else 0)
        ns.append([compas*96+paso*6,n,vel,min(5 if k%4==0 else 4,96-paso*6)])
    return ns



def frase_motivo(m,estilo,rol,sid,b,largo):
    """Motivo de cuatro grados: llamada, respuesta, expansión y resolución.
    Devuelve (paso, grado de escala, duración ticks, acento) dentro del compás.
    La base hipnótica sigue intacta; el protagonista respira cada cuatro barras.
    """
    h=m["hook"]; organic=estilo=="zenon"; fase=b%4
    cima=sid=="pico2"; pico=sid in ("pico1","pico2")
    # Anticipación fragmentaria; la frase completa aparece al final.
    ritmos=((2,7,12),(3,9,14),(1,6,11))
    pasos=ritmos[m["ritmo"]]
    if organic: pasos=tuple(min(15,p+1) for p in pasos)
    if fase==0:
        pares=[(pasos[0],h[0]),(pasos[1],h[1])]
        if pico: pares.append((pasos[2],h[2]))
    elif fase==1:
        pares=[(pasos[0]+1,h[2]),(pasos[2],h[3])]
        if cima: pares.insert(1,(pasos[1],h[1]))
    elif fase==2:
        pares=[(pasos[0],h[0]),(pasos[1],h[1])]
        if pico: pares.append((pasos[2],h[2]+(7 if cima and (b//4)%2 else 0)))
    else:
        pares=[(pasos[0],h[3]),(pasos[1],0)] if pico else [(pasos[1],0)]
        if cima and b!=largo-1: pares.append((15,h[1]))
    if rol=="eco":
        if fase in (0,2): return []
        pares=pares[-1:]
    if rol=="contra" and not pico and fase in (0,2): pares=pares[:1]
    if rol=="arp" and fase==2:
        pares=[(pasos[0],h[0]),(pasos[1],h[2]),(pasos[2],h[1])]
    if rol=="acido":
        pares=[(p,min(4,g)) for p,g in pares]
    # Lead final más incisivo, sin convertirlo en supersaw ni llenar todos los huecos.
    d=(11 if organic else 7) if rol=="lead" else 16 if rol=="eco" else 4
    if cima and rol=="lead" and fase==1: d+=4
    return [(p,g,min(d,96-p*6,(pares[j+1][0]-p)*6-1 if j+1<len(pares) else 96),
             (6 if j==0 else 0)+(4 if cima and g==h[2] else 0)) for j,(p,g) in enumerate(pares)]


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
            efecto(b,rng.choice((7,11,13)),grado,v,5+rng.randrange(4))
            if b+1<largo: efecto(b+1,rng.choice((3,9,15)),grado-2,max(22,v-10),8)
            if b+3<largo and sid not in ("vacio","disolucion","descenso"):
                efecto(b+3,rng.choice((5,11)),0,max(25,v-6),12)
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
    for s in plan["secciones"]:
        ini,largo=s["desde"],s["compases"]; fin=ini+largo
        raices=[0]*largo if s["armonia"]=="solo_pad" else raices_de(dict(s,modo=s["armonia"]),largo)
        if s["bajo"] in FAMILIAS:
            notas["bajo"]=[x for x in notas.get("bajo",[]) if not ini*96<=x[0]<fin*96]
            for b in range(largo):
                # Célula de bajo por sección, respuesta y remate de frase.
                familia=s.get("bajo_paginas",[s["bajo"]]*(largo//4))[b//4]
                mask=celda_familia(familia,estilo,m,s["id"],b,largo)
                for j,(paso,dur) in enumerate(mask):
                    g=0
                    if (organic or s["id"]=="pico2") and b%8==7 and j==len(mask)-1: g=m["grados"][1] if s["energia"]>.45 else 0
                    n=ton.nota(root,raices[b]+g,"escala")
                    vel=(100 if j==0 else 90) if familia=="zenon" else (96 if familia=="offbeat" else 101 if j%3==0 else 86)
                    limite=96-paso*6
                    if o["bajo_definido"]: limite=min(limite,(4-paso%4)*6-1)
                    notas["bajo"].append([(ini+b)*96+paso*6,n,vel,max(1,min(dur*6-1,limite))])
        if s["id"]=="portal" and plan.get("obertura"): continue
        atmosfera(plan,s,notas,ton,raices)
        # Drones deliberados: cruzar los límites de clip con ataques nuevos,
        # no dejar que el pad nativo de pedal único desaparezca tras la intro.
        notas["pads"]=[x for x in notas.get("pads",[]) if not ini*96<=x[0]<fin*96]
        if s["tipo"] in ("intro","break","outro","bajada") or (organic and s["tipo"]=="climax"):
            for b in range(0,largo,8):
                for g in ((0,1) if b==0 else (0,4)) if s["id"]=="vacio" else (0,4) if organic else (0,):
                    n=ton.nota(48+ton.tonica,raices[b]+g,"escala")
                    notas["pads"].append([(ini+b)*96,n,54 if organic else 48,min(4,largo-b)*96-8])
        if s["id"]=="memoria" and s.get("bajo_paginas",[])[-1:]==["none"]:
            b=largo-4
            for g in (0,4):
                notas["pads"].append([(ini+b)*96,ton.nota(60+ton.tonica,raices[b]+g,"escala"),45,4*96-24])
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
                if r=="espiral" and b//4 in s.get("espiral_fondo",()):
                    ns.extend(espiral(mm,estilo,ton,raices[b],ini+b,b,s["energia"]))
                    continue
                # Desarrollo temático sólo en protagonistas; las células
                # pulso, stabs y espiral (incluido el fondo) no se sustituyen.
                if r in ("eco","contra","arp","lead","acido") and s["id"] in (
                    "entrada","trenza","mantra","pico1","retorno","contraluz","memoria","pico2","fragmentos"):
                    centro=48 if r=="acido" else 60 if r in ("eco","contra") else 72 if r=="lead" and s["id"]=="pico2" else 60
                    basevel=72 if organic else 67
                    if r=="lead": basevel+=10 if s["id"]=="pico2" else 4
                    if r=="eco": basevel-=8
                    for paso,g,d,acento in frase_motivo(mm,estilo,r,s["id"],b,largo):
                        n=ton.nota(centro+ton.tonica,raices[b]+g,"escala")
                        ns.append([(ini+b)*96+paso*6,n,basevel+acento,d])
                    continue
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
    """Groove de precisión: células y respuestas, microacentos, huecos.
    Funciona en cuatro sonidos Circuit y se abre a un kit multitimbral.
    """
    rng=random.Random(str(seed)+"/perc/"+estilo)
    org=estilo.startswith("zenon")
    descanso=estilo.endswith("_break")
    aire=estilo.endswith("_aire"); tension=estilo.endswith("_tension"); pico=estilo.endswith("_pico")
    fase=rng.randrange(7); giro=rng.randrange(3)
    bancos=((2,6,10,14),(2,3,6,10,13,14),(2,5,7,10,14),(1,2,6,9,10,14))
    capas=((3,7,12,15),(1,6,9,14),(3,10,13),(5,8,11,15))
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
        if not aire or (org and pagina%2 and frase==3):
            if org and not tension:
                for p in (4,12):hit(b,p,"caja",68 if pico else 62)
            elif pico or tension or frase%2: hit(b,12,"caja",64 if pico else 60)
            if (pico or tension) and frase==3:
                hit(b,11,"caja",32,2)
        idx=(giro+pagina+(1 if frase==3 else 0))%len(bancos)
        hats=bancos[idx]
        for p in hats:
            if aire and p not in (2,10,14) and not (frase==3 and p%2): continue
            hit(b,p,"hat",(68 if p%4==2 else 43)+(3 if pico else 0),2)
        # Respuesta sincopada en el cuarto compás; no imitar la caja.
        patron=capas[(giro+pagina+(1 if frase>=2 else 0))%len(capas)]
        for j,p in enumerate(patron):
            if aire and (j!=0 or frase not in (1,3)): continue
            if not pico and not tension and j>1 and frase!=3: continue
            if frase==3 and p>=13: continue  # microcorte de anticipación
            hit(b,p,"capa",52+(6 if j==0 else 0)+(4 if pico else 0),3)
            if org or pico or frase==3: hit(b,p,"perc",50+(5 if j==0 else 0),2)
        for p in range(1,16,2):
            if (b*16+p+fase)%5==0 and (org or tension or pico):
                hit(b,p,"shaker",41+(5 if p%4==1 else 0),2)
        if pico:
            for p in (6,14):hit(b,p,"ride",52 if org else 45,3)
        if frase==3 and not aire:
            hit(b,13,"perc2",45,2)
            hit(b,15,"tom" if "tom" in D else "capa",55,2)
        if tension and frase==2: hit(b,15,"hat",47,2)
    return sorted(ns.values())
