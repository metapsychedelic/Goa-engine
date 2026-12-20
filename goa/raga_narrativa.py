"""Composición modal Goa: motivos propios derivados de una gramática de raga.

No transcribe música grabada. Las semillas crean dos motivos, sus respuestas y
acompañamientos. Los clips resultantes son notas MIDI editables. El motor nativo
continúa aportando armonía, batería, bajo, FX y las voces seleccionadas manualmente.
"""
import random
from .raga import RAGAS

# Escalones de la escala (no semitonos), agrupaciones de 2 compases / 32 pasos.
# Motivos originales; el segundo compás responde en vez de repetir el primero.
METROS = (
    (0, 3, 6, 10, 13, 16, 21, 24, 28),
    (0, 4, 7, 10, 14, 16, 19, 24, 27),
    (0, 3, 7, 11, 14, 16, 20, 23, 28),
)
# El arco va de una declaración al desarrollo y una reaparición reconocible.
ETAPAS = {
    "portal": ("alap", "A"), "entrada": ("pulso", "A"), "trenza": ("trenza", "A"),
    "mantra": ("tema", "A"), "pico1": ("climax", "A"), "descenso": ("retiro", "A"),
    "vacio": ("alap", "B"), "retorno": ("pulso", "B"), "contraluz": ("trenza", "B"),
    "memoria": ("tema", "B"), "pico2": ("climax", "B"), "fragmentos": ("tema", "A"),
    "disolucion": ("retiro", "A"), "salida": ("alap", "A"),
}
ROLES = ("pulso", "contra", "arp", "lead", "eco", "espiral")
# Tipos de sección no dependen de una seed fija ni de una grabación.
PAPELES = {
    "alap": (("lead",), ("eco",), ("lead","arp"), ("eco",)),
    "pulso": (("pulso","arp"), ("pulso","contra"), ("pulso","arp"), ("pulso","eco")),
    "trenza": (("pulso","arp","contra"), ("pulso","arp","eco"), ("pulso","contra","espiral"), ("pulso","arp","contra")),
    "tema": (("pulso","lead","arp"), ("pulso","eco","contra"), ("pulso","lead","arp"), ("pulso","contra","espiral")),
    "climax": (("pulso","arp","lead"), ("pulso","lead","contra"), ("pulso","arp","lead","espiral"), ("pulso","eco","arp")),
    "retiro": (("pulso","eco"), ("pulso","arp"), ("pulso","contra"), ("pulso",)),
}


def etapa(sid):
    return ETAPAS.get(sid, ("trenza","A"))


def ventanas(sid, compases, complejidad):
    fase,_=etapa(sid)
    salida=[]
    for i in range(compases//4):
        voces=list(PAPELES[fase][i%len(PAPELES[fase])])
        if complejidad<40 and len(voces)>2: voces=voces[:2]
        if complejidad>=78 and fase=="climax" and i%2==0: voces.append("acido")
        salida.append(voces)
    return salida


def motivos(nombre, seed):
    """Dos contornos originales con una identidad rítmica compartida, y sus variantes."""
    rng=random.Random(str(seed)+":motivos")
    esc=RAGAS[nombre]["escala"]
    # Bhairav: re y dha son centros de atención, no notas de paso equivalentes.
    acentos=sorted(esc.index(n) for n in RAGAS[nombre]["oscila"] if n in esc)
    grave=acentos[0] if acentos else 1
    agudo=acentos[-1] if len(acentos)>1 else 5
    if agudo<4: agudo=5
    # Semillas eligen el camino interno, pero la frase mantiene destino y contorno.
    a=[0,grave,rng.choice((2,3)),rng.choice((3,4)),grave,2,3,grave,0]
    b=[4,agudo,rng.choice((6,7)),agudo,4,3,2,grave,0]
    # Variantes de la segunda mitad, no una melodía nueva a cada vuelta.
    av=a[:5]+[rng.choice((3,4)),2,grave,0]
    bv=b[:5]+[agudo,4,grave,0]
    metro=rng.choice(METROS)
    return {"A":a,"A2":av,"B":b,"B2":bv,"metro":list(metro),"metro_B":list(METROS[(METROS.index(metro)+1)%len(METROS)]),"centros":[grave,agudo]}


def _nota(raiz,esc,grado):
    octava,g=divmod(grado,len(esc))
    return raiz+12*octava+esc[g]


def _mono(ns):
    res=[]
    for n in sorted(ns):
        if res and n[0]==res[-1][0]: continue
        if res and res[-1][0]+res[-1][3]>n[0]:res[-1][3]=max(1,n[0]-res[-1][0])
        res.append(n)
    return res


def componer(plan, notas, tonica):
    """Sustituye sólo las voces automáticas de una sección con centro Sa estable.
    La familia/seed manual, la voz de biblioteca y cualquier armonía guiada o viaje
    quedan en el motor original. Todas las líneas usan el mismo vocabulario musical.
    """
    o=plan["opciones"]
    esc=RAGAS[o["raga"]]["escala"]
    motivos_tema=motivos(o["raga"],o["seed"])
    result={k:[list(n) for n in v] for k,v in notas.items()}
    ids={v:k for k,v in plan["roles"].items()}
    raiz=60+tonica
    for sec in plan["secciones"]:
        if sec["armonia"]!="solo_pad":continue
        fase,tema=etapa(sec["id"])
        ini=sec["desde"]*96;fin=ini+sec["compases"]*96
        manual=o["secciones"].get(sec["id"],{}).get("voces",{})
        local=motivos(o["raga"],sec["seed"]) if o["secciones"].get(sec["id"],{}).get("seed") else motivos_tema
        for rol in ROLES:
            if (manual.get(rol,{}).get("familia") not in (None,"auto","")
                    or rol==plan.get("voz_biblioteca")):continue
            pid=ids[rol]
            result[pid]=[n for n in result.get(pid,[]) if not ini<=n[0]<fin]
            motivo_rol=motivos(o["raga"],manual[rol]["seed"]) if manual.get(rol,{}).get("seed") else local
            for w,voces in enumerate(sec["ventanas"]):
                if rol not in voces:continue
                base=ini+w*384
                for mitad in (0,1):
                    clave=tema+("2" if mitad else "")
                    grados=motivo_rol[clave]
                    m=motivo_rol["metro_B"] if tema=="B" else motivo_rol["metro"]
                    acentos=motivo_rol["centros"]
                    t0=base+mitad*192
                    def nota(p,g,l,v,octava=0):
                        t=t0+p*6
                        if 0<=p<32 and t<fin:
                            n=_nota(raiz+12*octava,esc,g)
                            while n>88:n-=12
                            while n<43:n+=12
                            result[pid].append([t,n,max(1,min(127,v)),min(l,fin-t)])
                    if rol=="lead":
                        if fase=="alap":
                            # Declaración lenta, respiración y resolución; no 16avos constantes.
                            if mitad==1 and w%2==0:continue
                            pos=(0,6,12,18,24,28)
                            gg=[grados[j] for j in (0,1,2,4,7,8)]
                            for j,(p,g) in enumerate(zip(pos,gg)):
                                nxt=pos[j+1] if j+1<len(pos) else 32
                                nota(p,g,max(5,(nxt-p)*6-5),83+5*(g in acentos),-1 if tema=="A" else 0)
                        else:
                            for j,(p,g) in enumerate(zip(m,grados)):
                                gap=(m[j+1] if j+1<len(m) else 32)-p
                                dur=max(4,gap*6-(3 if g in acentos else 6))
                                nota(p,g,dur,96+int(sec["energia"]*7)+5*(g in acentos),0)
                                # Taans: pequeños desarrollos justo en los puntos de respuesta.
                                if fase=="climax" and mitad and j in (2,5) and gap>=4 and o["ornamentos"]>=40:
                                    result[pid][-1][3]=min(result[pid][-1][3],12)
                                    vecino=g+1 if g<7 else g-1
                                    nota(p+2,vecino,5,75,0)
                    elif rol=="pulso":
                        # Ostinato grave, síncopas de agrupación ternaria y poco movimiento tonal.
                        for j,p in enumerate((2,5,8,11,14,18,21,24,27,30)):
                            g=(0,0,4,0,1,0,0,4,0,0)[j]
                            nota(p,g,5,70+8*(j%3==0),-2)
                    elif rol=="arp":
                        # Contorno compartido, desplazado y fragmentado, nunca un segundo solista.
                        for j,p in enumerate((1,4,7,10,13,17,20,23,26,29)):
                            g=grados[(j//2+mitad)%len(grados)] if fase in ("climax","tema") else (0,4,2,4,1)[j%5]
                            nota(p,g,4,72+9*(j%3==0),0 if fase=="climax" else -1)
                    elif rol=="contra":
                        # Respuestas situadas en los huecos rítmicos entre ataques de la melodía.
                        for j,p in enumerate((2,8,14,18,25,30)):
                            g=grados[(j+3)%len(grados)] if mitad else (4,1,0,4,2,1)[j]
                            nota(p,g,6,77+5*(j%2==0),-1)
                    elif rol=="eco":
                        for j,p in enumerate((3,9,14,20,26,29)):
                            g=grados[[1,3,4,5,7,8][j]]
                            nota(p,g, min(16, (3 if j==5 else 4)*6-8),76+5*(g in acentos),-1)
                    elif rol=="espiral":
                        for j,p in enumerate((1,4,7,10,13,17,20,23,26,29)):
                            g=grados[(j+2+mitad)%len(grados)]
                            nota(p,g,3,65+(9 if j%3==0 else 0),0)
            result[pid]=sorted([n for n in result[pid] if not ini<=n[0]<fin]+
                               _mono([n for n in result[pid] if ini<=n[0]<fin]))
        # El bajo conserva ataques/gates del motor y Sa como base. Cambios puntuales
        # a Pa en la segunda parte del clímax dan recorrido sin desarmar la raga.
        if fase=="climax" and "bajo" in result:
            for n in result["bajo"]:
                if ini<=n[0]<fin and ((n[0]-ini)//96)%8 in (5,6):
                    n[1]=n[1]+7 if n[1]<40 else n[1]-5
    return result
