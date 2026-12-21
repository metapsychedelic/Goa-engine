"""Desarrollo editorial multiescala sobre el MIDI del motor (sin puertos).
No cambia ataques del bajo, batería, acordes ni mapas MIDI. Toda decisión es
reproducible y la música sigue siendo un conjunto de clips editables.
"""
import hashlib
import random
from statistics import median

ROLES = ("lead", "arp", "contra", "eco", "espiral", "acido", "stabs", "pulso")
MELODIAS = ("lead", "arp", "contra", "eco", "espiral")
MONO = ("lead", "arp", "espiral")
TICKS = 96
PAGINA = 384
FRASE = 192
OPERACIONES = ("respuesta", "fragmento", "desplazamiento", "ampliacion", "inversion", "registro")
# CC de canal de voz: excluir selección de banco, data-entry, RPN/NRPN,
# modos de canal y controles generales de transporte. El usuario elige el CC.
CC_PERMITIDOS = tuple(x for x in range(1, 120) if x not in (6, 32, 38, 96, 97, 98, 99, 100, 101))


def _rng(*partes):
    return random.Random(hashlib.sha256(repr(partes).encode()).hexdigest())


def _protegida(plan, sec, rol, proteger_biblioteca=True):
    v = plan["opciones"]["secciones"].get(sec["id"], {}).get("voces", {}).get(rol, {})
    return bool(v.get("seed") or v.get("familia") not in (None, "", "auto") or (proteger_biblioteca and rol == plan.get("voz_biblioteca")))


def paginas(plan, sec):
    o = plan["opciones"]
    fuerza = o["secciones"].get(sec["id"], {}).get("desarrollo", o["desarrollo"])
    if not fuerza or (sec["id"]=="portal" and plan.get("obertura")): return []
    rng = _rng(sec["seed"], "desarrollo")
    ops = list(OPERACIONES); rng.shuffle(ops)
    prior = 0
    resultado = []
    for i, roles in enumerate(sec["ventanas"]):
        candidatas = [r for r in ROLES if r in roles and r != "pulso" and not _protegida(plan, sec, r)]
        if not candidatas: candidatas = ["pulso"] if "pulso" in roles else []
        foco = candidatas[prior % len(candidatas)] if candidatas else ""
        prior += 1
        respuesta = next((r for r in candidatas if r != foco), "")
        op = "exposicion" if i == 0 else ops[(i-1) % len(ops)]
        # Al cierre de cada 8c y al salir de sección se deja una respuesta clara.
        if i and (i+1 == len(sec["ventanas"]) or i%4 == 3): op = "cadencia"
        # La segunda mitad del viaje usa más recombinaciones, no sólo más volumen.
        if sec["id"] in ("memoria","pico2","fragmentos","disolucion") and i%4 == 1:
            op = "recuerdo"
        if op not in ("exposicion","cadencia") and fuerza<70 and rng.randrange(70)>=fuerza: op="respuesta"
        if sec["armonia"] != "solo_pad" and op in ("desplazamiento", "inversion", "recuerdo"):
            op = "respuesta"
        # Frases de 4c, parejas de 8c y arco de 16c. El clímax mantiene
        # entrelazado mientras las bajadas dejan huecos largos a propósito.
        arco=("exposicion","turnos","trenza","respiro")[i%4]
        if sec["tipo"]=="climax": arco=("trenza","turnos","trenza","trenza")[i%4]
        elif sec["tipo"] in ("bajada","break","outro"): arco=("turnos","respiro","exposicion","respiro")[i%4]
        if fuerza<50: arco="trenza"
        resultado.append(dict(desde=sec["desde"]+i*4,foco=foco,respuesta=respuesta,operacion=op,arco=arco,
                              fuerza=fuerza,recuerdo=op=="recuerdo"))
    return resultado


def _mono(ns):
    salida=[]
    for n in sorted(ns):
        if salida and n[0]==salida[-1][0]: continue
        if salida and salida[-1][0]+salida[-1][3]>n[0]:
            salida[-1][3]=max(1,n[0]-salida[-1][0])
        salida.append(n)
    return salida


def _normalizar(n, objetivo, original=None):
    # Sólo cambio de octava, nunca una clase cromática inventada.
    while n < objetivo-6: n+=12
    while n > objetivo+6: n-=12
    while n < 43: n+=12
    while n > 88: n-=12
    return n


def _inversion(ns, escala, tonica):
    if len(ns)<3: return ns
    grados=sorted(n for n in range(24,109) if (n-tonica)%12 in escala)
    eje=ns[0][1]
    if eje not in grados: return ns
    e=grados.index(eje)
    for n in ns[1:-1]:
        if n[1] in grados:
            i=2*e-grados.index(n[1])
            if 0<=i<len(grados):
                n[1]=_normalizar(grados[i],eje)
    return ns


def _transformar(ns, op, inicio, fin, fuerza, libre, escala, tonica, foco, integra=False):
    ns=[list(n) for n in ns]
    if not ns: return ns
    # Primera mitad mantiene identidad; la segunda responde a la primera.
    segunda=inicio+FRASE
    salida=[n for n in ns if n[0]<segunda]
    resp=[n for n in ns if n[0]>=segunda]
    if op=="fragmento" and len(resp)>3:
        # Quita bloques pequeños, no ataques al azar: reconoce el contorno inicial.
        if integra:
            # Sugerir el fragmento por acentuación, no borrando sus notas.
            for j,n in enumerate(resp):
                if j%4>=2:n[2]=max(1,round(n[2]*.82))
        else: resp=[n for j,n in enumerate(resp) if j==0 or j==len(resp)-1 or j%4< (2 if fuerza>=65 else 3)]
    elif op=="desplazamiento" and libre:
        # Retraso de una semicorchea de la respuesta, no del pulso ni del bajo.
        if not integra or all(n[0]+6+n[3]<=fin for n in resp):
            for n in resp:
                if n[0]+6<fin: n[0]+=6
    elif op=="inversion" and libre and foco:
        resp=_inversion(resp,escala,tonica)
    elif op=="registro" and foco and resp:
        # Cambia la octava de un fragmento completo, limitado al registro musical.
        delta=-12 if median(n[1] for n in resp)>66 else 12
        if all(43<=n[1]+delta<=88 for n in resp):
            for n in resp: n[1]+=delta
    elif op=="ampliacion" and foco and libre:
        # Alarga el gesto, deja hueco para la voz de respuesta.
        if not integra:
            for n in resp: n[3]=round(n[3]*(1+fuerza/150))
        else:
            for j,n in enumerate(resp):
                espacio=(resp[j+1][0]-n[0]) if j+1<len(resp) else fin-n[0]
                if espacio>=n[3]:n[3]=min(espacio,round(n[3]*(1+fuerza/150)))
    elif op=="cadencia":
        if integra:
            if resp:resp[-1][2]=min(127,resp[-1][2]+6)
        else:resp=[n for n in resp if n[0]<fin-(24 if fuerza>=60 else 12)]
    for n in salida+resp:
        if not integra:n[3]=max(1,min(n[3],fin-n[0]))
    return salida+resp


def componer(plan, notas, escala, tonica, reporte=None):
    o=plan["opciones"]; integra=o.get("preservar_frases",False)
    if not any(s.get("desarrollo") for s in plan["secciones"]): return notas
    ids={v:k for k,v in plan["roles"].items()}
    resultado={k:[list(n) for n in v] for k,v in notas.items()}
    # Banco de frases reales de la primera mitad. No se usa material de familia
    # manual, biblioteca elegida o armonía guiada. Se lee del MIDI sin transformar.
    memoria={}
    for sec in plan["secciones"]:
        if sec["id"] in ("vacio","retorno","memoria","pico2","fragmentos","disolucion","salida"): break
        if sec["armonia"]!="solo_pad": continue
        if o.get("contexto") and sec["tipo"]=="intro": continue
        for rol in MELODIAS:
            if rol in memoria or _protegida(plan,sec,rol): continue
            ini=sec["desde"]*TICKS
            for a in range(ini,ini+sec["compases"]*TICKS,FRASE):
                frase=[n for n in notas.get(ids[rol],[]) if a<=n[0]<a+FRASE]
                if len(frase)>=4 and len({n[1]%12 for n in frase})>=3 and len({n[0] for n in frase})==len(frase) and (not integra or all(t+d<=a+FRASE for t,n,v,d in frase)):
                    memoria[rol]=[[t-a,n,v,min(d,a+FRASE-t)] for t,n,v,d in frase]
                    break
    for sec in plan["secciones"]:
        libre=sec["armonia"]=="solo_pad"
        for pag in sec.get("desarrollo",[]):
            fuerza=pag["fuerza"]; ini=pag["desde"]*TICKS; fin=ini+PAGINA
            rol_foco=pag["foco"]; rol_resp=pag["respuesta"]; op=pag["operacion"]
            arco=pag["arco"]; cambios=[]; retornos=[]
            disponibles=[r for r in ROLES if not _protegida(plan,sec,r) and any(ini<=n[0]<fin for n in notas.get(ids[r],[]))]
            if rol_foco not in disponibles: rol_foco=next((r for r in disponibles if r!="pulso"),"")
            if rol_resp not in disponibles or rol_resp==rol_foco:
                rol_resp=next((r for r in disponibles if r not in (rol_foco,"pulso")),"")
            for rol in disponibles:
                if rol=="pulso": continue # identidad rítmica del ostinato.
                pid=ids[rol]; ns=[n for n in notas[pid] if ini<=n[0]<fin]
                foco=rol==rol_foco
                respuesta=rol==rol_resp
                if rol in MELODIAS:
                    accion=op if foco else "cadencia" if op=="cadencia" else "respuesta"
                    ns=_transformar(ns,accion,ini,fin,fuerza,libre,escala,tonica,foco,integra)
                    if (op=="recuerdo" and libre and foco and rol in MONO+("eco","contra")
                            and memoria and o["memoria_motivos"]>=35 and fuerza>=35):
                        rng=_rng(sec["seed"],pag["desde"],rol,"memoria")
                        if rng.randrange(100)<o["memoria_motivos"]:
                            fuentes=[r for r in memoria if r!=rol] or list(memoria)
                            fuente=rng.choice(fuentes)
                            if integra and o.get("contexto"):
                                # Afinidad con la frase real, contando alturas acentuadas.
                                anclas={n%12 for t,n,v,d in ns if t%24==0 or d>=10}
                                if not anclas: anclas={n%12 for t,n,v,d in ns}
                                def afinidad(r):
                                    frase=memoria[r]
                                    return sum(v*d for t,n,v,d in frase if n%12 in anclas)/sum(v*d for t,n,v,d in frase)
                                fuente=max(fuentes,key=afinidad)
                                if afinidad(fuente)<.35: fuente=None
                            origen=memoria.get(fuente,[])
                            if integra:
                                # Recuerdo aditivo: no sustituir ni cortar el patrón
                                # existente. Sólo una voz libre durante la frase completa.
                                for dest in ("eco","contra","arp","espiral","lead"):
                                    if not origen: break
                                    if dest in (rol,fuente) or _protegida(plan,sec,dest): continue
                                    target=ids[dest]
                                    if any(t<fin and t+d>ini for t,n,v,d in resultado.get(target,[])): continue
                                    centro=65 if dest!="lead" else 72
                                    shifts=[x for x in range(-48,49,12) if all(43<=n+x<=88 for t,n,v,d in origen)]
                                    if not shifts: continue
                                    delta=min(shifts,key=lambda x: abs(median(n+x for t,n,v,d in origen)-centro))
                                    resultado[target]=sorted(resultado.get(target,[])+[[ini+FRASE+t,n+delta,max(1,round(v*.78)),d] for t,n,v,d in origen])
                                    retornos.append(dict(origen=fuente,destino=dest))
                                    break
                            else:
                                retornos.append(dict(origen=fuente,destino=rol))
                                centro=round(median(n[1] for n in ns)) if ns else 65
                                ns=[n for n in ns if n[0]<ini+FRASE]
                                ns.extend([ini+FRASE+t,_normalizar(n,centro),v,min(d,FRASE-t)] for t,n,v,d in origen)
                else: ns=[list(n) for n in ns]
                # Los relevos actúan como decisiones de arreglo a escala de 8/16c:
                # en turnos, el foco cede parte del segundo gesto a su pareja; en
                # respiro una capa secundaria se retira sin vaciar la base.
                if not integra and fuerza>=50 and rol_resp:
                    if arco=="turnos" and foco and rol!="pulso" and op!="recuerdo":
                        ns=[n for n in ns if n[0]<ini+FRASE or n[0]>=fin-48]
                    elif arco=="turnos" and respuesta:
                        ns=[n for n in ns if n[0]>=ini+FRASE or n[0]<ini+48]
                    elif arco=="respiro" and not foco and not respuesta:
                        ns=[n for n in ns if n[0]<ini+FRASE]
                    elif arco=="exposicion" and not foco and not respuesta and sec["tipo"]!="climax":
                        ns=[n for n in ns if n[0]>=ini+FRASE]
                # Primer turno y respuesta: acentos complementarios, sin convertir
                # todos los roles en un solista. Compases 3–4 abren espacio.
                for n in ns:
                    primera=n[0]<ini+FRASE
                    protagonismo=(foco and primera) or (respuesta and not primera)
                    if not protagonismo:
                        n[2]=max(1,round(n[2]*(1-fuerza*.0025)))
                    else:
                        n[2]=min(127,n[2]+round(fuerza*.045))
                if rol in MONO and not integra: ns=_mono(ns)
                if sorted(ns)!=[n for n in notas[pid] if ini<=n[0]<fin]: cambios.append(rol)
                resultado[pid]=sorted([n for n in resultado[pid] if not ini<=n[0]<fin]+ns)
            if reporte is not None: reporte.append(dict(compas=pag["desde"],operacion=op,arco=arco,cambios=cambios,retornos=retornos))
    if integra:
        for rol in MELODIAS:
            pid=ids[rol]; ultimo={}
            # Restrict to generated sections where the layer was active, preserve
            # manual material. Same-pitch repeated attacks require note-off only.
            for n in sorted(resultado.get(pid,[])):
                prev=ultimo.get(n[1])
                if prev and prev[0]+prev[3]>n[0]:
                    sec=next((s for s in plan["secciones"] if s["desde"]*96<=prev[0]<(s["desde"]+s["compases"])*96),None)
                    if sec and sec.get("desarrollo") and not _protegida(plan,sec,rol):
                        prev[3]=max(1,n[0]-prev[0])
                ultimo[n[1]]=n
    return resultado


def automatizacion(plan, rol):
    """Curva de energía editable en Estudio. Sólo con CC elegido explícitamente."""
    m=plan["opciones"]["curvas_desarrollo"].get(rol)
    if not m: return {}
    lo,hi=m["min"],m["max"]
    puntos={}
    for sec in plan["secciones"]:
        b=sec["desde"]*TICKS; fin=b+sec["compases"]*TICKS
        energia=sec["energia"]
        for i in range(0,sec["compases"],4):
            a=b+i*TICKS
            # Arco de 4c sobre el arco mayor. El siguiente punto conecta suavemente.
            for t,e in ((a,energia*.75),(a+2*TICKS,energia),(min(fin-1,a+PAGINA-1),energia*.82)):
                puntos[t]=round(lo+(hi-lo)*min(1,max(0,e)))
    return {str(m["cc"]):[[t,v] for t,v in sorted(puntos.items())]}

def registros(plan,notas):
    """Escoger una octava por frase de 4c, conservando intervalos y ataques."""
    ids={r:k for k,r in plan["roles"].items()}
    previo={}
    for sec in plan["secciones"]:
        if sec["tipo"]=="intro": continue
        for a in range(sec["desde"]*96,(sec["desde"]+sec["compases"])*96,384):
            from collections import Counter
            ocupadas=Counter((t,n) for pid in ids.values() for t,n,v,d in notas.get(pid,[]) if a<=t<a+384)
            for rol,centro in (("pulso",55),("acido",57),("lead",69),("contra",63),
                               ("arp",75),("espiral",78),("eco",64),("stabs",67)):
                pid=ids[rol]
                frase=[x for x in notas.get(pid,[]) if a<=x[0]<a+384]
                if not frase: continue
                m=median(x[1] for x in frase)
                ocupadas.subtract((x[0],x[1]) for x in frase)
                def coste(delta):
                    choques=sum(ocupadas[t,n+delta]>0 for t,n,v,d in frase)
                    altas=sum(max(0,n+delta-88) for t,n,v,d in frase)
                    return (abs(m+delta-centro)*.42+abs(m+delta-previo.get(rol,centro))*.32
                            +abs(delta)*.27+(110*choques+2*altas)/len(frase))
                delta=0
                if rol not in ("pulso","acido") and not _protegida(plan,sec,rol) and not plan["opciones"]["afinacion"].get(pid):
                    candidatos=[k for k in (0,-12,12,-24) if not k or all(48<=n+k<=(88 if k>0 else 100) for t,n,v,d in frase)]
                    delta=min(candidatos,key=coste)
                    # Evitar un nuevo unísono con una nota sostenida desde otra página.
                    if delta and any(t<a<t+d or t<a+384<t+d for t,n,v,d in notas[pid]): delta=0
                for x in frase:
                    x[1]+=delta
                    ocupadas[x[0],x[1]]+=1
                previo[rol]=m+delta


def control_agudos(plan, notas):
    """Transporte por octavas de frases completas. Conserva ligaduras entre páginas."""
    from collections import Counter
    ids={r:k for k,r in plan["roles"].items()}
    ocupadas=Counter((t,n) for pid in ids.values() for t,n,v,d in notas.get(pid,[]))
    anterior={}
    bloques=[]
    for sec in plan["secciones"]:
        if sec["tipo"]=="intro": continue
        a=sec["desde"]*TICKS
        b=a+sec["compases"]*TICKS
        for rol in ("lead","arp","espiral","contra","eco","stabs","acido","pulso"):
            pid=ids[rol]
            if _protegida(plan,sec,rol,proteger_biblioteca=False) or plan["opciones"]["afinacion"].get(pid): continue
            ns=sorted(x for x in notas.get(pid,[]) if a<=x[0]<b)
            if not ns: continue
            # Los ataques que cruzan una frontera se mantienen con su frase.
            cortes=[a]+[u for u in range(a+PAGINA,b,PAGINA)
                        if not any(t<u<t+d for t,n,v,d in ns)]+[b]
            for inicio,fin in zip(cortes,cortes[1:]):
                xs=[x for x in ns if inicio<=x[0]<fin]
                if not xs: continue
                m=median(x[1] for x in xs)
                techo=86 if sec["tipo"]=="climax" and rol in ("lead","espiral") else 83
                total=sum(v*d for t,n,v,d in xs)
                ocupadas.subtract((t,n) for t,n,v,d in xs)
                def coste(k):
                    exposicion=sum(v*d*max(0,n+k-techo)**2 for t,n,v,d in xs)/total
                    choques=sum(ocupadas[t,n+k]>0 for t,n,v,d in xs)/len(xs)
                    return (max(0,max(n+k for t,n,v,d in xs)-88),
                            exposicion+choques*40+.3*abs(k)+.25*abs(m+k-anterior.get(rol,m)))
                candidatos=[k for k in (0,-12,-24,-36) if k==0 or min(x[1] for x in xs)+k>=48]
                delta=min(candidatos,key=coste)
                for x in xs:
                    x[1]+=delta
                    ocupadas[x[0],x[1]]+=1
                anterior[rol]=m+delta
                bloques.append((xs,techo))
    # Revisar el reparto una vez conocidas las posiciones finales de las demás voces.
    # Cada movimiento debe reducir unísonos sin aumentar la exposición aguda.
    for xs,techo in reversed(bloques):
        if not any(ocupadas[t,n]>1 for t,n,v,d in xs):
            continue
        ocupadas.subtract((t,n) for t,n,v,d in xs)
        def choques(k):
            return sum(ocupadas[t,n+k]>0 for t,n,v,d in xs)
        base=choques(0)
        opciones=[k for k in (12,-12)
                  if all(48<=n+k<=techo for t,n,v,d in xs)]
        if opciones:
            k=min(opciones,key=choques)
            if base-choques(k)>=max(1,len(xs)*.06):
                for x in xs:
                    x[1]+=k
        ocupadas.update((t,n) for t,n,v,d in xs)


def acentos_fractales(plan, notas):
    """Repite un contorno de cuatro intensidades en escalas binarias anidadas."""
    o=plan["opciones"]
    fuerza=o.get("fractal",0)/100
    if not fuerza or o.get("raga") or not o.get("rejilla_recta"):
        return
    celula=[1.,-.85,.35,-.5]
    _rng(o["seed"],"acentos_fractales").shuffle(celula)
    # Dos grupos se contestan. En el arco largo coinciden.
    fases={"pulso":0,"arp":0,"espiral":2,"contra":2,"acido":1,"eco":3}
    for sec in plan["secciones"]:
        if sec["tipo"]=="intro": continue
        a=sec["desde"]*TICKS
        b=a+sec["compases"]*TICKS
        for pid,rol in plan["roles"].items():
            if rol not in fases or _protegida(plan,sec,rol): continue
            for x in notas.get(pid,[]):
                if not a<=x[0]<b or x[0]%6: continue
                paso=x[0]//6
                fase=fases[rol]
                curva=sum(peso*celula[(paso//unidad+desfase)%4]
                          for unidad,peso,desfase in ((1,.42,fase),(4,.28,fase),
                                                       (16,.18,0),(64,.12,0)))
                x[2]=max(1,min(127,round(x[2]*(1+.36*fuerza*curva))))


def tejido(plan, notas):
    """Contorno común sobre las notas locales. Los ciclos se reinician por sección."""
    o=plan["opciones"]
    motivo=o.get("motivo_comun",0)/100
    ciclos=o.get("ciclos",0)/100
    if not (motivo or ciclos) or o["raga"] or not o["rejilla_recta"]:
        return
    ids={rol:pid for pid,rol in plan["roles"].items()}
    periodos={"pulso":8,"arp":12,"espiral":10,"contra":16,"acido":8,"eco":12,"lead":16}
    fuente=sorted(notas.get(ids["arp"],[]))
    celula=(0,1,-1,1)
    for i in range(len(fuente)-3):
        grupo=fuente[i:i+4]
        if grupo[-1][0]-grupo[0][0]>TICKS: continue
        ns=[x[1] for x in grupo]
        if len(set(ns))>=3:
            celula=tuple((n>ns[0])-(n<ns[0]) for n in ns)
            break
    pico=0
    for sec in plan["secciones"]:
        if sec["tipo"]=="intro": continue
        cima=sec["tipo"]=="climax"
        if cima: pico+=1
        inicio=sec["desde"]*TICKS
        fin=inicio+sec["compases"]*TICKS
        # En el primer pico conduce el arp. En el siguiente responde la espiral.
        foco="espiral" if pico>=2 else "arp"
        for j,(rol,periodo) in enumerate(periodos.items()):
            pid=ids[rol]
            if _protegida(plan,sec,rol) or o["afinacion"].get(pid): continue
            if rol=="lead" and not (cima and pico>=2): continue
            grupos={}
            for x in notas.get(pid,[]):
                if inicio<=x[0]<fin and x[0]%6==0:
                    grupos.setdefault(x[0]//TICKS,[]).append(x)
            for compas,xs in grupos.items():
                paleta=sorted({x[1] for x in xs if 48<=x[1]<=88})
                for x in xs:
                    paso=(x[0]-inicio)//6
                    fase=(paso+j*2)%periodo
                    if ciclos:
                        acento=(1 if fase==0 else .4 if fase==periodo//2 else -.18)
                        nivel=(.09 if rol==foco else -.04) if cima else 0
                        x[2]=min(127,max(1,round(x[2]*(1+ciclos*(nivel+.29*acento)))))
                    if not motivo or paso%4==0 or rol in ("pulso","acido"): continue
                    # Inversión y ampliación temporal. El último pico recupera el original.
                    escala=2 if rol in ("contra","eco") else 1
                    signo=-1 if rol in ("contra","espiral") and pico<2 else 1
                    indice=(fase if ciclos else paso)//escala
                    direccion=signo*celula[indice%4]
                    peso=motivo*(1 if cima else .65)*(.55 if rol=="lead" else 1)
                    if not direccion or (paso*37+j*13)%100>=100*peso: continue
                    opciones=[n for n in paleta if 0<(n-x[1])*direccion<=5]
                    opciones=[n for n in opciones if not any(y[1]==n and y[0]<x[0]+x[3] and x[0]<y[0]+y[3] for y in xs)]
                    if opciones:
                        x[1]=min(opciones,key=lambda n:abs(n-x[1]))
