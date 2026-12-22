"""Arcos largos para Estudio. El resultado se congela en clips MIDI normales."""
import random
from collections import Counter, defaultdict

from . import desarrollo, fin_frase, penumbra
from .escalas import Tonalidad

MODOS = ("anterior", "auto", "trenza", "dialogo", "riff", "hipnosis", "paralaje", "umbral", "penumbra")
ORDEN = ("acido", "arp", "pulso", "espiral", "contra", "lead", "eco", "stabs")


def planificar(plan):
    o = plan["opciones"]
    if o["narrativa"] == "anterior" or o["raga"]:
        return
    rutas = o["reparto"]
    libres = {}
    for pid, rol in plan["roles"].items():
        if rutas is None:
            libres[rol] = pid
        elif pid in rutas:
            libres[rol] = (rutas[pid]["salida"], rutas[pid]["canal"])
    rng = random.Random(o["seed"] + "/arcos")
    formas = rng.sample(["trenza", "dialogo", "riff", "hipnosis"], o["climax"])
    if o["narrativa"] != "auto":
        formas[-1] = o["narrativa"]
        if len(formas)>1:
            formas[0] = rng.choice([x for x in ("trenza","dialogo","hipnosis") if x != formas[-1]])
    # La base cambia de manos después del descanso, nunca en mitad de la subida.
    bases = [r for r in ORDEN[:4] if r in libres]
    rng.shuffle(bases)
    indice = 0
    for s in plan["secciones"]:
        tipo = s["tipo"]
        segunda = s["id"] in ("vacio","retorno","contraluz","memoria","pico2","fragmentos","disolucion","salida")
        prioridad = tuple(bases[1:]+bases[:1] if segunda and len(formas)>1 else bases)+ORDEN
        forma = formas[min(indice,len(formas)-1)]
        if tipo == "climax":
            indice += 1
        if tipo == "intro" and plan.get("obertura"):
            continue
        if tipo in ("intro","intro_bombo","break","bajada","outro"):
            forma = "reposo"
        # Un rol explícito o de biblioteca reserva su canal. Conservar sus notas.
        fijas = [r for r in libres if desarrollo._protegida(plan,s,r)]
        ocupadas = {libres[r] for r in fijas}
        voces = []
        def tomar(preferencia):
            for r in preferencia:
                if r in libres and libres[r] not in ocupadas:
                    ocupadas.add(libres[r])
                    voces.append(r)
                    return r
            return ""
        solista = ""
        if o["narrativa"]=="penumbra":
            penumbra.repartir(o,s,tomar,voces,fijas)
            continue
        if forma == "riff" and len(set(libres.values())-ocupadas)==1:
            solista = tomar(("lead","eco","contra")+ORDEN)
        else:
            tomar(prioridad)
            if forma in ("riff","dialogo"):
                solista = tomar(("lead","eco","contra","espiral")+ORDEN)
            elif forma == "trenza" or (forma == "hipnosis" and tipo=="climax"):
                tomar(("arp","contra","espiral")+ORDEN)
            if tipo in ("build","rise","climax") and forma != "hipnosis" and o["complejidad"]>=50:
                tomar(("contra","arp","eco")+ORDEN)
        if not solista and forma in ("riff","dialogo"):
            forma = "hipnosis"
        if o["narrativa"]=="umbral":
            voces.clear()
            ocupadas = {libres[r] for r in fijas}
            cantan = s["id"] in ("pico1","descenso","retorno","pico2")
            if s["id"] in ("portal","mantra") and len(set(libres.values())-ocupadas)>1:
                cantan = True
            if not cantan or len(set(libres.values())-ocupadas)>1:
                tomar(("arp","acido","pulso","espiral","contra","eco","stabs","lead"))
            solista = tomar(("lead","eco","contra")+ORDEN) if cantan else ""
            if tipo in ("groove","build","rise","climax") and o["complejidad"]>=40:
                tomar(("acido","contra","espiral","arp","pulso"))
            s["arco"]=dict(forma="umbral",voces=voces,solista=solista,fijas=fijas,
                           recurso=("motivo" if tipo=="climax" else "respuesta lenta") if solista else "")
            continue
        if o["narrativa"]=="paralaje":
            voces.clear()
            ocupadas = {libres[r] for r in fijas}
            tomar((("acido","pulso") if segunda else ("espiral","arp"))+prioridad)
            forma = "paralaje"
            solista = ""
            recurso = {
                "entrada":"stabs", "trenza":"dialogo", "mantra":"espiral",
                "pico1":"espiral" if o["climax"]==2 else "riff",
                "vacio":"sostenido", "retorno":"stabs", "contraluz":"dialogo",
                "memoria":"espiral", "pico2":"riff", "fragmentos":"sostenido"
            }.get(s["id"],"")
            if recurso:
                if recurso=="riff" and voces and not set(libres.values())-ocupadas:
                    ocupadas.remove(libres[voces.pop()])
                solista = tomar((recurso,"lead","eco","contra")+ORDEN)
                if solista and recurso in ("dialogo","espiral") and o["complejidad"]>=45:
                    tomar(("contra","eco","arp")+ORDEN)
            s["arco"] = dict(forma=forma,voces=voces,solista=solista,fijas=fijas,
                             recurso=recurso if solista else "")
            continue
        s["arco"] = dict(forma=forma, voces=voces, solista=solista, fijas=fijas)

    if o["adaptar"] and rutas is not None and o.get("roles_equilibrados",True):
        _equilibrar(plan,libres)


def _equilibrar(plan, libres):
    """Reparto temático: menos voces simultáneas no significa excluir el solista.

    Sólo las formas genéricas: las formas autorales y sus silencios se preservan.
    Reasigna una voz existente de una escena completa, nunca añade polifonía.
    """
    o=plan["opciones"]
    if o["narrativa"] in ("penumbra","umbral","paralaje"):return
    escenas=[s for s in plan["secciones"] if s.get("arco") and
             s["tipo"] in ("groove","build","rise","climax") and
             not o["secciones"].get(s["id"])]
    if not escenas:return
    veces=Counter(r for s in plan["secciones"] for r in
                 s.get("arco",{}).get("voces",[])+s.get("arco",{}).get("fijas",[]))

    def asignar(rol, candidatas, protagonista=False):
        if rol not in libres:return False
        for s in candidatas:
            a=s["arco"]; vs=a["voces"]; fijas=a["fijas"]
            if rol in fijas:return True
            if rol in vs:
                if protagonista:a["solista"]=rol
                return True
            if any(libres[x]==libres[rol] for x in fijas):continue
            misma=[x for x in vs if libres[x]==libres[rol]]
            # Si el canal ya se usa, tiene que ceder exactamente esa voz;
            # en otro caso sustituir una capa repetida sin perder el ancla global.
            elegibles=misma or list(reversed(vs))
            elegibles=[x for x in elegibles if veces[x]>1 and
                       x!="lead" and (x!="contra" or protagonista) and (x!=a["solista"] or protagonista)]
            if not elegibles:continue
            quitar=max(elegibles,key=lambda x:veces[x])
            i=vs.index(quitar)
            vs[i]=rol;veces[quitar]-=1;veces[rol]+=1
            if protagonista:a["solista"]=rol
            elif a["solista"]==quitar:a["solista"]=""
            return True
        return False

    # Reservar una cima melódica incluso en Hipnosis y Trenza.
    cimas=[s for s in escenas if s["tipo"]=="climax"]
    if "lead" in libres and not any("lead" in s["arco"]["voces"]+s["arco"]["fijas"] for s in cimas):
        asignar("lead",list(reversed(cimas)),True)
    # El contrapunto tiene su pasaje de respuesta, no una capa perpetua.
    respuestas=sorted(escenas,key=lambda s:(s["tipo"]=="climax",s["id"] not in ("trenza","contraluz","retorno"),-s["compases"]))
    if not veces["contra"]:asignar("contra",respuestas)
    # Dar espacio a roles disponibles que la forma hubiera omitido, manteniendo
    # sólo una voz por canal y la densidad existente de cada escena.
    for rol in ("lead","contra","arp","acido","pulso","espiral","eco","stabs"):
        if rol in libres and not veces[rol]:
            asignar(rol,respuestas,rol=="lead")


# Posiciones en semicorcheas. La duración deriva de la distancia al ataque siguiente.
CELULAS = (
    ((0,6,10),(2,8,12),(0,10)),
    ((0,4,6,12),(2,6,8,14),(0,6,10,12)),
    ((0,5,6,9,10,14),(0,3,6,8,9,12,15),(2,4,5,6,10,14)),
    ((0,4,5,6,7,10,12,14),(0,2,3,6,8,9,10,11,14)),
    ((0,1,2,3,6,8,9,10,14,15),(0,4,5,6,7,8,10,11,12,13,14)),
    ((0,1,2,3,4,8,9,10,11,12,14,15),(0,3,4,5,6,7,8,9,10,12,13,14),
     (0,1,2,3,6,7,8,9,10,11,12,13,14))
)


def _frase(o,s,b,motivo,respuesta):
    local = b-s["desde"]
    parte = local/max(1,s["compases"]-1)
    etapa = {"groove":0,"build":2,"rise":2,"climax":4}[s["tipo"]]
    nivel = min(5,etapa+int(parte*1.85))
    rng = random.Random(f'{o["seed_riff"] or o["seed"]}/{s["seed"]}/{local//4}')
    if s["tipo"]=="climax" and parte>=.45:
        nivel = 5
    if respuesta:
        nivel = min(3,nivel)
    patron = rng.choice(CELULAS[nivel])
    variacion = rng.choice((-2,-1,1,2))
    if b%4==3:
        patron = CELULAS[max(0,nivel-1)][0]
    for i,j in enumerate(patron):
        espacio = (patron+(16,))[i+1]-j
        g = motivo[j//4]
        if b%2:
            g = motivo[3-j//4] - 2
        if respuesta:
            g = 5-g
        if j%4 and espacio==1:
            g += (1,-1,2,-2)[(i+b)%4]
        elif b%4>=2 and j>=8:
            g += variacion
        if i==len(patron)-1 and b%4==3:
            g = 0
        dur = (3+i%3 if espacio==1 else espacio*6-(1 if espacio>=3 else 4))
        yield j,g,110 if espacio>1 or not j%4 else 82+i%4*5,dur


def _paralaje(o,s,b,motivo,solista):
    """Capa rápida. La base mantiene su fase aunque cambie el recurso."""
    arco = s["arco"]
    recurso = arco["recurso"]
    local = b-s["desde"]
    quedan = s["compases"]-local
    if recurso=="riff":
        if local < 16:
            yield from _frase(o,s,b,motivo,False)
        return
    if recurso=="dialogo":
        pregunta = local%4<2
        if len(arco["voces"])>2 and pregunta!=solista:
            return
        patron = (((0,4,5),(6,7,1),(10,6,3)), ((2,4,6),(10,2,2),(14,3,1)),
                  ((0,7,3),(4,6,1),(6,4,5)), ((2,3,2),(6,2,1),(8,0,6)))[local%4]
    elif recurso=="stabs":
        patron = ((2,4,2),(10,7,1),(14,6,1)) if local%2==0 else ((6,2,3),(12,0,1))
    elif recurso=="sostenido":
        if local>=12:
            return
        patron = ((0,7,10),(12,6,2)) if local%2==0 else ((0,4,6),(8,2,7))
    elif recurso=="espiral":
        if not solista:
            patron = ((0,4,2),(3,7,1),(6,2,1),(8,4,2),(11,6,1),(14,3,1))
        elif s["tipo"]=="climax":
            patron = [(j,(0,4,7,2,6,9,4,7)[(j+local//2)%8]-3,1)
                      for j in range(16) if j%4]
        elif quedan<=8:
            patron = [(j,(0,4,7,2,6,9,4,7)[j//2]-3,1) for j in range(0,16,2)]
        else:
            return
    else:
        return
    giro = random.Random(s["seed"]+"/paralaje").choice((-2,-1,1,2))
    for j,g,d in patron:
        if local%8>=4 and j>=6:
            g += giro
        yield j,g,99 if d>1 else 87,d*6-1


def _celula(eventos,ton):
    """Retener el contorno, los acentos y la articulación de dos compases nativos."""
    pares = defaultdict(dict)
    for t,n,v,d in eventos:
        paso = round(t/6)
        pares[paso//32][paso%32] = n,v,d
    candidatos = [x for x in pares.values() if len(x)>=8 and min(x)<16<=max(x)]
    if not candidatos:
        return []
    par = min(candidatos,key=lambda x:abs(len(x)-19))
    pasos = sorted(par)
    res = []
    for i,j in enumerate(pasos):
        n,v,d = par[j]
        grado = min(range(len(ton.intervalos)),key=lambda k:abs((ton.tonica+ton.intervalos[k]-n+6)%12-6))
        limite = min(16-j%16,(pasos+[32])[i+1]-j)
        res.append((j,grado,v,min(d,limite*6-1)))
    return res


def _umbral(s, b, grados, ton, pid, semilla):
    """Semicorchea, grado, duración en ticks. Apoyos largos en negras."""
    local = b-s["desde"]
    lento = s["tipo"] != "climax"
    if lento:
        # La apoyatura del paso 7 se resuelve en la caja del 8.
        frases = (
            ((0,11,27),(7,12,4),(8,11,28)),
            (),
            ((0,9,21),(6,8,8),(8,7,32)),
            (),
        )
    else:
        frases = (
            ((0,11,21),(5,12,4),(6,11,15),(10,8,9),(13,7,12)),
            ((0,9,12),(5,8,4),(6,7,24),(12,6,14)),
            ((0,4,24),(6,7,9),(9,8,4),(10,9,9),(13,8,11)),
            ((0,7,10),(3,6,4),(4,7,23),(12,11,14)),
            ((0,12,11),(3,11,9),(6,9,10),(9,8,9),(12,7,21)),
            ((0,4,24),(8,6,9),(11,7,21)),
            ((0,11,10),(3,12,4),(4,11,4),(5,9,4),(6,8,22),(12,7,9)),
            ((0,9,20),(8,8,38)),
        )
        if s["id"]=="pico2" and local>=s["compases"]//2:
            frases = (
                ((0,11,17),(4,12,4),(5,11,4),(6,9,4),(7,8,4),(8,7,17),(12,4,10)),
                ((0,7,12),(5,8,4),(6,9,9),(9,11,24)),
                ((0,12,10),(2,11,21),(7,9,4),(8,8,4),(9,7,4),(10,6,21)),
                ((0,4,28),(8,6,8),(10,7,23)),
            )
    var = random.Random(f"{semilla}/{s['seed']}/{local//4}").choice((-1,0,1))
    raiz = 48+ton.tonica
    if raiz>55:
        raiz-=12
    for j,g,d in frases[local%len(frases)]:
        if lento and s["id"]=="retorno" and local%4==2 and j==8:
            g=4
        if local%4==2 and j==6:
            g+=var
        n=ton.nota(raiz,g+grados[local],"escala")
        if not lento and local%8==3 and j==3 and grados[local]==0:
            n=raiz+11  # sensible de paso hacia la tónica
        while n>76: n-=12
        while n<54: n+=12
        v=74 if d<6 else (108 if j%4==0 else 89)
        yield [b*96+j*6,pid,0,n,v,d]


def componer(plan,notas):
    from .estudio import raices_de
    o = plan["opciones"]
    if not any("arco" in s for s in plan["secciones"]):
        return
    ton = Tonalidad(o["tonica"],o["escala"])
    ids = {rol:pid for pid,rol in plan["roles"].items()}
    fuentes = {r:_celula(notas.get(pid,[]),ton) for r,pid in ids.items()}
    rng = random.Random(o["seed_riff"] or o["seed"])
    motivo = (4,rng.choice((6,7,9)),rng.choice((3,5,6)),rng.choice((2,4,7)))
    for s in plan["secciones"]:
        arco = s.get("arco")
        if not arco:
            continue
        inicio = s["desde"]
        fin = inicio+s["compases"]
        forma = arco["forma"]
        if forma in ("umbral","penumbra"):
            ton = Tonalidad(o["tonica"],s.get("escala",o["escala"]))
        grados = ([0]*s["compases"] if s["armonia"]=="solo_pad" else
                  raices_de(dict(s,modo=s["armonia"]),s["compases"]))
        def armonia(b):
            return ton.tonica,ton.nota(48+ton.tonica,grados[b-inicio],"escala")%12,ton
        if forma in ("umbral","penumbra") and s["armonia"]=="solo_pad" and s["progresion"]=="pedal_sa":
            notas["pads"]=[x for x in notas.get("pads",[]) if not inicio*96<=x[0]<fin*96]
            for b in range(inicio,fin,4):
                color=(8,3,5,7)[(b//4)%4]
                for g in (0,4,color):
                    notas["pads"].append([b*96,ton.nota(48+ton.tonica,g,"escala"),69,min(4,fin-b)*96-6])
        # Los diálogos rápidos del plan anterior no deben competir con el nuevo foco.
        for pid in ("llamada","respuesta"):
            notas[pid] = [x for x in notas.get(pid,[]) if not inicio*96<=x[0]<fin*96]
        if forma=="paralaje" and s["id"]=="memoria" and o["usar_transiciones"]:
            # El fill de transición del kit sigue disponible al compilar.
            for pid in ("bajo","bateria","impacto"):
                notas[pid] = [x for x in notas.get(pid,[]) if not (fin-2)*96<=x[0]<fin*96]
        nativas=set()
        if arco.get("material_nativo"):
            nativas={rol for rol in arco["voces"] if any(inicio*96<=x[0]<fin*96 for x in notas.get(ids[rol],[]))}
            if forma=="dialogo":
                for index,rol in enumerate(arco["voces"]):
                    if not index or rol not in nativas:continue
                    pid=ids[rol];turno=1 if rol==arco["solista"] else 0
                    conservadas=[x for x in notas[pid] if inicio*96<=x[0]<fin*96 and (x[0]//96-inicio)//2%2==turno]
                    if conservadas:
                        notas[pid]=[x for x in notas[pid] if not inicio*96<=x[0]<fin*96]+conservadas
                        for x in conservadas:
                            limite=min(fin*96,(inicio+((x[0]//96-inicio)//2+1)*2)*96)
                            x[3]=min(x[3],limite-x[0])
        for rol,pid in ids.items():
            if rol not in arco["fijas"] and rol not in nativas:
                notas[pid] = [x for x in notas.get(pid,[]) if not inicio*96<=x[0]<fin*96]
        if forma=="penumbra":
            penumbra.escribir(o,s,ids,notas,ton,grados)
            continue
        for index,rol in enumerate(arco["voces"]):
            if rol in nativas:continue
            pid = ids[rol]
            solista = rol==arco["solista"]
            bajos = rol in ("acido","pulso","stabs") and not solista
            centro = 52 if bajos else (66 if solista else 61)
            base = min((36,48,60,72),key=lambda x:abs(x+ton.tonica-centro+4))+ton.tonica
            celula = fuentes[rol]
            if not celula:
                celula = [(j,motivo[(j//2)%4],94,4) for j in range(32) if j%4 in (1,2,3)]
            # Mantener la identidad de la base, transformar las respuestas de 8 en 8.
            fuerza = o["secciones"].get(s["id"],{}).get("desarrollo",o["desarrollo"])
            giro = random.Random(s["seed"]+rol).choice((-2,-1,1,2))
            emitidas = []
            for b in range(inicio,fin):
                if forma=="umbral" and solista:
                    if s["id"] in ("portal","mantra") and (fin-b)%8!=2:
                        continue
                    emitidas.extend(_umbral(s,b,grados,ton,pid,o["seed_riff"] or o["seed"]))
                    continue
                if forma=="paralaje" and s["id"]=="memoria" and fin-b<=2 and o["usar_transiciones"]:
                    continue
                if forma!="paralaje" and s["tipo"]=="break" and b-inicio<s["compases"]//2:
                    continue
                if forma=="dialogo" and index>0 and (b-inicio)//2%2!=(1 if solista else 0):
                    continue
                if forma=="paralaje" and (solista or index) and not (arco["recurso"]=="riff" and index==0 and b-inicio>=16):
                    eventos = _paralaje(o,s,b,motivo,solista)
                elif forma=="dialogo" and index==2:
                    eventos = _frase(o,s,b,motivo,False)
                elif solista:
                    eventos = _frase(o,s,b,motivo,forma=="dialogo")
                else:
                    eventos = [(j%16,g,v,d) for j,g,v,d in celula if j//16==b%2]
                for j,g,v,d in eventos:
                    if not solista and fuerza:
                        if index and (b-inicio)//8%2 and j>=8:
                            g += giro
                        if forma=="trenza" and s["tipo"]=="climax" and index and b%4>=2:
                            g = 7-g if index==1 else g+2
                        if j>=10 and b%8==7:
                            g += 1 if (b//8)%2 else -1
                        if j in (3,6,12) and (b//16)%2:
                            g += 2
                        if forma=="trenza" and index==1 and j%4==0:
                            g = motivo[j//4]
                    n = ton.nota(base,g+grados[b-inicio],"escala")
                    while n>(66 if bajos else 79):
                        n -= 12
                    while n<(42 if bajos else 52):
                        n += 12
                    emitidas.append([b*96+j*6,pid,0,n,v,d])
            if o["remates_frase"] and emitidas and not (forma=="umbral" and solista) and (solista or s["tipo"] in ("build","rise","climax")):
                capa = dict(fin_frase.DEFECTO,activo=True,seed=s["seed"],zona=1,
                            resolver="raiz",llegada="abajo",_fines=[fin*96])
                fin_frase.aplicar(emitidas,inicio*96,fin*96,pid,capa,{},armonia,"",pid,0)
            notas[pid].extend([t,n,v,d] for t,_,_,n,v,d in emitidas)
        if o["remates_frase"] and s["tipo"] in ("build","rise","climax") and s["bajo"] in ("rolling","offbeat"):
            ini = (fin-1)*96
            cola = [[t,"bajo",0,n,v,d] for t,n,v,d in notas.get("bajo",[]) if ini<=t<fin*96]
            if cola:
                capa = dict(fin_frase.DEFECTO,activo=True,seed=s["seed"],remate=True,
                            resolver="",pack=.6,_fines=[fin*96])
                fin_frase.aplicar(cola,ini,fin*96,"bajo",capa,{},armonia,s["bajo"],"bajo",0)
                notas["bajo"] = [x for x in notas["bajo"] if not ini<=x[0]<fin*96]
                notas["bajo"].extend([t,n,v,d] for t,_,_,n,v,d in cola)
