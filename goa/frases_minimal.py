"""Capítulos de distinta gramática musical, sobre las seis familias Minimal.
Reutiliza los motivos Chillgressive y el riff híbrido Goa; no toca esos estilos.
"""
import random
from . import chillgressive, perfiles_goa

CAPITULOS={
    "portal":"umbral","entrada":"umbral",
    "trenza":"ragas","mantra":"ragas",
    "pico1":"goa","descenso":"goa",
    "vacio":"chill","retorno":"chill",
    "contraluz":"espiral","memoria":"espiral",
    "pico2":"fusion","fragmentos":"fusion",
    "disolucion":"coda","salida":"coda",
}
def motivos(seed,estilo):
    r=random.Random(f"{seed}/{estilo}/capitulos")
    return {
      "ragas":[0,r.choice((1,2)),r.choice((3,4,5)),r.choice((5,6)),r.choice((2,3))],
      "goa":perfiles_goa.motivos(f"{seed}/{estilo}/goa","clasico",True),
      "chill":chillgressive.motivos(f"{seed}/{estilo}/chill"),
      "espiral":[0,4,r.choice((1,2)),r.choice((3,5)),0],
      "fusion":perfiles_goa.motivos(f"{seed}/{estilo}/fusion","clasico",False),
    }

def frase(cap,m,rol,b,largo,seed):
    """Eventos (paso,grado,ticks,acento) de una voz protagonista.
    None conserva el generador nativo; [] significa un silencio intencional.
    """
    if cap in ("umbral","coda") or rol not in ("arp","lead","eco","acido","contra","espiral","stabs"):return None
    f=b%4; segunda=b%8>=4
    if rol=="eco":
        if f in (0,2):return []
        g=(m[cap]["B"][b%len(m[cap]["B"])] if cap in ("chill","goa","fusion") else m[cap][2])
        pares=[(6,g,14),(12,0,9)] if f==1 else [(10,0,18)]
    elif cap=="ragas":
        g=m["ragas"]
        # Ráfagas breves con reposo y pequeñas apoyaturas, no una escala sin fin.
        if rol in ("arp","lead"):
            patrones=((2,3,4,6,8),(10,11,12),(4,5,6,7,8,10),(4,10))
            grados=((0,1,2,3,2),(3,2,0),(2,1,0,1,2,4),(4,0))
            pares=[(p,g[k],3 if p%2 else (8 if j==len(patrones[f])-1 else 4)) for j,(p,k) in enumerate(zip(patrones[f],grados[f]))]
        elif rol=="acido":
            pares=[(p,g[j%3] if f%2 else 0,4) for j,p in enumerate((2,6,7,10,14) if f!=3 else (2,6,10))]
        else:pares=[(p,g[j%len(g)],5) for j,p in enumerate((4,10) if f%2 else (2,8,14))]
    elif cap in ("goa","fusion") and rol in ("lead","arp","acido"):
        # Reutilizar el riff híbrido del motor Goa: articulaciones y frase A/B
        # de 2 compases, pero en fragmentos con espacio entre respuestas.
        mm=m[cap]; tema="B" if segunda else "A"
        gg=mm[tema+("2" if f>=2 else "")]
        pos=mm["ritmo_"+tema]
        eventos=perfiles_goa.riff_melodico(pos,gg,f"{seed}/{cap}/{b//4}",f//2,cap=="fusion")
        mitad=(f%2)*16
        pares=[(p-mitad,g,d) for p,g,d,a in eventos if mitad<=p<mitad+16]
        if cap=="goa" and rol=="arp" and f in (1,3):pares=pares[:3]
        if cap=="fusion" and rol=="arp":pares=pares[1:6] if f%2 else pares[:6]
        if rol=="acido":pares=[(p,g%4,min(d,5)) for p,g,d in pares[:5]]
        if f==3:pares=pares[:4]+([(12,0,12)] if not pares[:4] or pares[:4][-1][0]<12 else [])
    elif cap=="chill":
        mm=m["chill"]; g=mm["B"] if segunda or f>=2 else mm["A"]
        if rol=="arp":
            pasos=(2,3,4,6) if f%2==0 else (10,12)
            pares=[(p,g[j%len(g)],4 if j<len(pasos)-1 else 12) for j,p in enumerate(pasos)]
        elif rol=="lead":
            pasos=mm["pregunta"] if f in (0,2) else mm["respuesta"]
            pares=[(p,g[j%len(g)],15) for j,p in enumerate(pasos)] if f!=3 else [(4,0,24)]
        else:pares=[(6,g[1],9),(12,g[2],9)] if f%2==0 else [(10,0,12)]
    elif cap=="espiral":
        g=m["espiral"]
        # Tres+tres+dos como articulación, con arranque sobre corchea.
        if rol in ("espiral","arp","lead"):
            pasos=(2,5,8,10,14) if f in (0,2) else (4,7,10,12)
            if f==3: pasos=(2,6,10)
            pares=[(p,g[(j+f//2)%len(g)],4 if rol!="lead" else 8) for j,p in enumerate(pasos)]
        else:
            pares=[(p,g[(j+f)%len(g)],4) for j,p in enumerate((2,6,10,14) if f%2==0 else (3,6,11,14))]
    else: return None
    pares=sorted({p:(g,d) for p,g,d in pares}.items())
    if b==largo-1: pares=[x for x in pares if x[0]<11]
    out=[]
    for j,(p,(g,d)) in enumerate(pares):
        siguiente=pares[j+1][0] if j+1<len(pares) else 16
        out.append((p,g,max(1,min(d,(siguiente-p)*6-1)),5 if p%2==0 else -12))
    return out
