"""Perfiles compositivos Goa: material original en grados de la escala.
Clásico: ostinatos asimétricos, conversación y bajo sincopado.
New Goa: desarrollo melódico en varios registros, bajo rolling/galope,
contraste y mayor densidad de clímax. Son decisiones editoriales, no reglas
universales del género. El modo guiado sigue perteneciendo al Motor nativo.
"""
from .desarrollo import _rng

NOMBRES=("","clasico","new")
ROLES=("pulso","arp","contra","lead","eco","espiral")
# Duraciones relativas en bloques de cuatro; la seed conserva la distribución.
PESOS={
 "clasico":(20,20,24,28,24,16,20,12,16,20,24,16,16,8),
 "new":(12,16,16,20,32,12,16,16,20,24,36,20,12,8),
}
# Rutas musicales diferenciadas; no se fuerza una raga.
BASES={
 "clasico": {
  "entrada":("offbeat","solo_pad"),"trenza":("trote","solo_pad"),"mantra":("galope","solo_pad"),
  "pico1":("rolling","solo_pad"),"descenso":("galope","solo_pad"),"retorno":("offbeat","solo_pad"),
  "contraluz":("sincopado","solo_pad"),"memoria":("rolling","pad_guia"),"pico2":("rolling","solo_pad"),
  "fragmentos":("galope","solo_pad"),"disolucion":("offbeat","solo_pad"),
 },
 "new": {
  "entrada":("rolling","solo_pad"),"trenza":("rolling","solo_pad"),"mantra":("rolling","solo_pad"),
  "pico1":("fullon","solo_pad"),"descenso":("galope","solo_pad"),"retorno":("galope","solo_pad"),
  "contraluz":("rolling","solo_pad"),"memoria":("rolling","solo_pad"),"pico2":("fullon","viaje"),
  "fragmentos":("rolling","solo_pad"),"disolucion":("offbeat","solo_pad"),
 }
}
# 4-bar pages; A and B have different contours. Introductions and breaks are
# deliberately more spacious. Lead is never a continuous sixteenth-note loop.
CLASICO={
 "portal":("a","e","a","c"),"entrada":("pa","pc","pa","pe"),"trenza":("pac","pae","pcx","pac"),
 "mantra":("pal","pae","pca","pcx"),"pico1":("pal","pax","pcl","pao","pce","pax"),
 "descenso":("pa","pc","pe","p"),"vacio":("e","a","l","e"),"retorno":("pc","pa","pce","pa"),
 "contraluz":("pcx","pao","pac","pae"),"memoria":("pal","pce","pa","pcx"),"pico2":("pcl","pao","pal","pcx","pae","pco"),
 "fragmentos":("pae","pca","pco","pa"),"disolucion":("pc","pe","pa","p"),"salida":("pa","p"),
}
NEW={
 "portal":("e","ao","a"),"entrada":("pa","px","pac","pax"),"trenza":("pax","pco","pao","pce"),
 "mantra":("pal","paxo","pce","palo"),"pico1":("palx","paxo","pale","pcxo","palo","pax"),
 "descenso":("px","pae","pc","p"),"vacio":("e","l","ao","e"),"retorno":("px","pa","pax","pce"),
 "contraluz":("paxo","pcal","pcxo","pae"),"memoria":("palo","paxo","pcl","pae"),"pico2":("palx","paco","palo","pcxe","pale","paxo"),
 "fragmentos":("pao","pxe","pac","pa"),"disolucion":("pa","pe","pc","p"),"salida":("pa","p"),
}
COD=dict(zip("pcalxeso",("pulso","contra","arp","lead","acido","eco","stabs","espiral")))
PROGRESIONES={
 "clasico":{"portal":"pedal_sa","trenza":"pedal_sa","mantra":"pedal_iv","pico1":"i_v","vacio":"andaluza","retorno":"pedal_sa","memoria":"i_bII_bIII_bII","pico2":"i_iv_bII_i","salida":"pedal_sa"},
 "new":{"portal":"drone_modal","trenza":"pedal_iv","mantra":"i_bVI_bVII","pico1":"i_iv_bVI_bIII","vacio":"i_bVI_bII","retorno":"pedal_sa","memoria":"i_bIII_bII_i","pico2":"i_v_bVI_iv","salida":"pedal_sa"}
}


def ventanas(perfil,sid,largo,complejidad,semilla):
    paginas=(CLASICO if perfil=="clasico" else NEW)[sid]
    rng=_rng(semilla,"ventanas",perfil)
    # Primera proposición estable; intercambia dos respuestas en ciclos largos.
    paginas=list(paginas)
    if len(paginas)>=4 and rng.randrange(2): paginas[1],paginas[2]=paginas[2],paginas[1]
    maximo=2+int(complejidad/34)+(1 if perfil=="new" and sid.startswith("pico") else 0)
    return [[COD[c] for c in paginas[i%len(paginas)]][:maximo] for i in range(largo//4)]


def motivos(seed,perfil,variado=False):
    r=_rng(seed,"goa",perfil)
    # A: paso conjunto alrededor de tercera/quinta. B: arco ascendente y
    # respuesta más alta. Contornos originales, sin transcribir referencias.
    a=[0,r.choice((1,2)),2,4,r.choice((3,5)),4,2,3,4]
    b=[4,r.choice((5,6)),7,6,4,r.choice((2,3)),2,3,4]
    if variado:
        # Células de pedal, llamada sincopada o saltos de tercera/quinta;
        # no convertir toda melodía en una subida y bajada de escala.
        familias=(
            ([0,0,2,0,4,2,0,4,2],[4,4,2,4,0,2,4,2,0]),
            ([0,4,2,4,0,0,2,4,0],[2,0,2,4,2,0,4,2,0]),
            ([0,2,4,2,0,2,0,4,4],[4,6,4,2,4,2,0,2,0]),
        )
        a,b=map(list,r.choice(familias))
    if perfil=="clasico":
        ritmos=((0,3,6,10,13,16,21,24,28),(0,4,7,10,14,16,19,24,28))
    else:
        ritmos=((0,2,5,8,11,16,18,22,27),(0,3,6,8,12,16,20,23,26))
    indice=r.randrange(2)
    return dict(A=a,B=b,A2=a[:5]+([2,4,2,0] if variado else [5,3,1,0]),B2=b[:5]+([4,2,2,0] if variado else [3,4,1,0]),
                ritmo_A=list(ritmos[indice]),ritmo_B=list(ritmos[1-indice]),perfil=perfil)


def _protegida(plan,sec,rol):
    v=plan["opciones"]["secciones"].get(sec["id"],{}).get("voces",{}).get(rol,{})
    return v.get("familia") not in (None,"","auto") or rol==plan.get("voz_biblioteca")


def riff_melodico(pos, grados, semilla, frase, cima=False):
    """Motivo intacto en sus ataques principales; reataques de su nota pedal.
    32 semicorcheas, duraciones en ticks. Tres variantes de articulación
    repetibles por frase, con al menos dos anclas melódicas sostenidas.
    """
    rng=_rng(semilla,"riff_melodico")
    variante=rng.randrange(3)
    largos=({2,6,8},{1,4,7},{2,5,8})[variante]
    eventos=[]
    for j,(p,g) in enumerate(zip(pos,grados)):
        siguiente=pos[j+1] if j+1<len(pos) else 32
        espacio=siguiente-p
        largo=j in largos and espacio>=2
        dur=min(espacio*6-1,15 if cima else 13) if largo else (3 if (j+frase)%3==0 else 4)
        eventos.append((p,g,max(1,dur),10 if largo or j in (0,4) else 0))
        if not largo and espacio>=2:
            # Parejas y ráfagas de 16avos ancladas a la misma nota/motivo.
            eventos.append((p+1,g,3 if cima else 4,-7))
            if espacio>=4 and (j+frase+variante)%3==0:
                eventos.append((p+2,grados[0],3,-12))
    return eventos


def componer(plan, notas, escala, tonica):
    o=plan["opciones"]; perfil=o["perfil_goa"]
    if not perfil or o["raga"]: return notas # mantener el sistema de ragas existente
    esc=escala; raiz=60+tonica; ids={r:k for k,r in plan["roles"].items()}
    result={k:[list(n) for n in v] for k,v in notas.items()}
    for sec in plan["secciones"]:
        if sec["armonia"]!="solo_pad": continue
        sid=sec["id"]; intro=sec["tipo"] in ("intro","break"); cima=sec["tipo"]=="climax"
        mitad2=sid in ("vacio","retorno","contraluz","memoria","pico2")
        ini=sec["desde"]*96; fin=ini+sec["compases"]*96
        ajuste=o["secciones"].get(sid,{})
        tema="B" if mitad2 else "A"
        for rol in ROLES:
            # Conserva el carácter de los generadores de pulso/arp/contra/espiral.
            if o.get("preservar_frases") and rol not in ("lead","eco"): continue
            if _protegida(plan,sec,rol): continue
            pid=ids[rol]
            result[pid]=[n for n in result.get(pid,[]) if not ini<=n[0]<fin]
            seed=ajuste.get("voces",{}).get(rol,{}).get("seed") or ajuste.get("seed") or o["seed"]
            m=motivos(seed,perfil,o.get("color_tonal","anterior")!="anterior")
            for w,vs in enumerate(sec["ventanas"]):
                if rol not in vs: continue
                for h in (0,1):
                    base=ini+w*384+h*192
                    variante=tema+("2" if h else "")
                    gg=list(m[variante]); met=m["ritmo_"+tema]
                    # Tercera vuelta: una variación interna sin perder la cadencia.
                    if w%3==2: gg[3],gg[4]=gg[4],gg[3]
                    def nota(p,g,d,v,octava=0):
                        t=base+p*6
                        if not 0<=p<32 or t>=fin:return
                        octv,grado=divmod(g,len(esc)); n=raiz+12*(octava+octv)+esc[grado]
                        while n>88:n-=12
                        while n<43:n+=12
                        result[pid].append([t,n,max(1,min(v,127)),min(d,fin-t,base+192-t)])
                    if rol=="pulso":
                        metro=(2,5,8,11,14,18,21,24,27,30) if perfil=="clasico" else (1,3,5,7,10,13,15,17,19,21,23,26,29,31)
                        for j,t in enumerate(metro):
                            grado=(0,0,4,0,2,0,4,0)[(j+h)%8]
                            if o["hipnosis"]>=75 and j%4<2: grado=0
                            nota(t,grado,4 if perfil=="clasico" else 3,72+8*(j%3==0),-2)
                    elif rol=="arp":
                        metro=(1,4,7,10,13,16,19,22,25,28,31) if perfil=="clasico" else (0,2,4,6,8,10,12,15,16,18,20,22,24,26,28,30)
                        celda=[0,4,2,4,gg[2],4] if not cima else [0,2,4,gg[3],4,2]
                        if h: celda=celda[2:]+celda[:2]
                        for j,t in enumerate(metro):
                            nota(t,celda[j%len(celda)],4,77+8*(j%3==0),0 if cima else -1)
                    elif rol=="lead":
                        # Frases tienen pregunta, respuesta y desenlace; si no
                        # estamos en el clímax, la segunda frase deja un hueco.
                        pos=met if not intro else (0,6,12,18,24,28)
                        grados=gg if not intro else [gg[j] for j in (0,1,3,5,7,8)]
                        if o.get("lead_hibrido") and not intro:
                            for p,g,d,a in riff_melodico(pos,grados,f"{seed}:{h}",w+h,cima):
                                nota(p,g,d,83+int(sec["energia"]*10)+a,0)
                            continue
                        for j,(p,g) in enumerate(zip(pos,grados)):
                            nxt=pos[j+1] if j+1<len(pos) else 32
                            dur=max(4,(nxt-p)*6-(2 if intro else 5))
                            if h and not cima and j==len(pos)-1:dur=min(dur,8)
                            nota(p,g,dur,90+int(sec["energia"]*11)+4*(j%4==0),0 if cima or not intro else -1)
                    elif rol=="contra":
                        # Respuesta baja en huecos de frase, con dirección contraria.
                        for j,p in enumerate((2,8,14,18,25,30) if perfil=="clasico" else (3,7,11,15,19,23,27,31)):
                            g=(4,2,1,0,2,4,1,0)[j]
                            if h:g=gg[(j+3)%len(gg)]
                            nota(p,g,5,75+4*(j%3==0),-1)
                    elif rol=="eco":
                        for j,p in enumerate((3,9,15,22,27)):
                            nota(p,gg[(j*2+1)%len(gg)],min(16,(32-p)*6),77,-1)
                    else:
                        # Espiral superior: métrica de 5 ataques que se desplaza
                        # sobre el compás, con dirección armónica común.
                        posiciones=(1,4,7,11,14,17,20,23,27,30) if perfil=="clasico" else (1,3,6,9,12,14,17,19,22,25,28,30)
                        for j,p in enumerate(posiciones):
                            nota(p,gg[(j+h+2)%len(gg)],3,68+7*(j%5==0),0)
            result[pid].sort()
    return result


def articular_nativo(plan, notas):
    """Líneas automáticas guiadas/otros perfiles: articular notas sostenidas
    sin alterar sus alturas ni las de otras voces. No toca el material manual,
    Obertura ni el lead Goa ya escrito por riff_melodico.
    """
    o=plan["opciones"]
    pid=next(k for k,r in plan["roles"].items() if r=="lead")
    resultado={k:[list(n) for n in v] for k,v in notas.items()}
    ns=resultado.get(pid,[])
    for sec in plan["secciones"]:
        if sec["tipo"] in ("intro","break") or _protegida(plan,sec,"lead"): continue
        if o["perfil_goa"] and sec["armonia"]=="solo_pad": continue
        manual=o["secciones"].get(sec["id"],{}).get("voces",{}).get("lead",{})
        if manual.get("seed"): continue
        a,b=sec["desde"]*96,(sec["desde"]+sec["compases"])*96
        s=sorted(n for n in ns if a<=n[0]<b)
        # Sólo monofonía real: no remodelar acordes ni unísonos superpuestos.
        if not s or any(x[0]+x[3]>y[0] for x,y in zip(s,s[1:])): continue
        nuevo=[]
        for j,(t,n,v,d) in enumerate(s):
            if t%6==0 and d>=12 and j%3!=1:
                nuevo.append([t,n,v,4])
                nuevo.append([t+6,n,max(1,v-9),d-6])
            else:nuevo.append([t,n,v,d])
        ns=sorted([n for n in ns if not a<=n[0]<b]+nuevo)
    resultado[pid]=ns
    return resultado
