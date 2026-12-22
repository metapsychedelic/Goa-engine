"""Generador de situaciones Minimal sostenidas (V16). Sin estado global ni monkeypatch.
La voz principal conserva su función entre escenas; las secundarias y los beats evolucionan.
"""
from . import frases_minimal_gestos as fm
from .escalas import Tonalidad

GROUPS={
 "entrada":"tejido","trenza":"tejido",
 "mantra":"impulso","pico1":"impulso",
 "descenso":"reposo","vacio":"reposo",
 "retorno":"espacio","contraluz":"espacio",
 "memoria":"traccion","pico2":"traccion",
 "fragmentos":"coda","disolucion":"coda","salida":"coda","portal":"portal"}
BASS={"tejido":"sincopado","impulso":"rolling","espacio":"offbeat","traccion":"hibrido"}
BEAT={"tejido":"_tension","impulso":"_pico","espacio":"","traccion":"_tension"}
VOCES={
 "portal":("eco",), "entrada":("espiral",), "trenza":("espiral","stabs"),
 "mantra":("acido","pulso"), "pico1":("acido","arp"),
 "descenso":("eco",), "vacio":("eco",),
 "retorno":("arp","eco"), "contraluz":("arp","espiral"),
 "memoria":("stabs","pulso"), "pico2":("stabs","acido"),
 "fragmentos":("stabs","eco"),"disolucion":("eco",),"salida":("eco",)}
CAPS={"tejido":"espiral","impulso":"goa","espacio":"chill","traccion":"fusion","reposo":"chill"}

def activo(o):
    return o["estilo"] in ("zenon","dark_minimal") and o.get("minimal_situaciones",True) and not o.get("raga")

def familia(estilo,sid,bajo):
    g=GROUPS[sid]
    if estilo=="zenon":
        return {"tejido":"zenon","traccion":"trote"}.get(g,BASS.get(g,bajo))
    return BASS.get(g,bajo)

def escena(estilo,sid,bajo,beat):
    g=GROUPS[sid]
    if g not in BASS:return bajo,beat
    f=familia(estilo,sid,bajo)
    return ("zenon" if f=="hibrido" else f),estilo+BEAT[g]

def ventanas(estilo,sid,largo,seed,reparto,anterior,complejidad,roles):
    vs=list(VOCES[sid]); n=largo//4
    rutas={r:(reparto[pid]["salida"],reparto[pid]["canal"]) if reparto is not None else pid
           for pid,r in zip(("sec"+str(i) for i in range(len(roles))),roles) if reparto is None or pid in reparto}
    if not rutas:return [[] for _ in range(n)],[]
    res=[]
    for j in range(n):
        v=list(vs)
        if sid=="trenza" and j>=2:v=["espiral","arp"]
        if sid=="pico1" and j==0:v=["acido","pulso"]
        if sid=="contraluz" and j<2:v=["arp","eco"]
        if sid=="pico2" and j<2:v=["stabs","arp"]
        if estilo=="zenon" and len(v)==2 and j>=2 and sid in ("trenza","pico1","contraluz","pico2") and complejidad>=55:
            v.append("eco" if "eco" not in v else "contra")
        elegidas=[]
        for r in v:
            candidatos=(r,*anterior,*roles)
            x=next((x for x in candidatos if x in rutas and rutas[x] not in {rutas[y] for y in elegidas}),None)
            if x:elegidas.append(x)
        res.append(elegidas)
        anterior=elegidas
    return res,res[-1]

def perfil(estilo,seed,familia,pagina):
    # El rolling siempre emplea straight. Dos páginas conservan el perfil;
    # dentro de ellas golpes() conserva las respuestas de cuatro compases.
    if familia=="rolling":return "clasico" if pagina<2 else "rolling"
    if familia=="sincopado":return "hipnotico" if pagina<2 else "quebrado"
    if familia=="offbeat":return "deep" if pagina<2 else "clasico"
    if familia=="hibrido":return "mecanico" if pagina<2 else "mixto"
    if familia=="zenon":return "micro" if pagina<2 else "fluido"
    if familia=="trote":return "clasico" if pagina<2 else "mixto"
    return None

def componer(plan,notas,protegida):
    o=plan["opciones"];ton=Tonalidad(o["tonica"],o["escala"]);m=fm.motivos(o["seed_riff"] or o["seed"],o["estilo"])
    inicio={};fin={}
    for s in plan["secciones"]:
        g=GROUPS[s["id"]];inicio.setdefault(g,s["desde"]);fin[g]=s["desde"]+s["compases"]
    for s in plan["secciones"]:
        sid=s["id"];g=GROUPS[sid];a=s["desde"];z=a+s["compases"];length=s["compases"]
        if g not in CAPS:continue
        cap=CAPS[g]
        from .estudio import raices_de
        raices=[0]*length if s["armonia"]=="solo_pad" else raices_de(dict(s,modo=s["armonia"]),length)
        for pid,rol in plan["roles"].items():
            if rol=="pulso" or protegida(plan,s,rol):continue # pulso y edición manual nativos
            if o["reparto"] is not None and pid not in o["reparto"]:continue
            ns=[x for x in notas.get(pid,[]) if not a*96<=x[0]<z*96]
            for b in range(length):
                if rol not in s["ventanas"][b//4]:continue
                pos=a+b-inicio[g]; total=fin[g]-inicio[g]
                figura=fm.frase(cap,m,rol,pos,total,o["seed"]) or []
                if rol=="acido" and g=="impulso":
                    # Una célula reconocible durante 28c: cambios de
                    # acentos y pequeñas mutaciones cada 8c.
                    h=m["gestos"]["goa"][1]
                    ps=(2,3,6,10,11,14) if pos%4 in (0,2) else (2,6,10,14)
                    if pos%4==3:ps=(2,6,10,12)
                    figura=[(p,h if j==1 and pos//8%2 else 0,5 if j%2==0 else 3,
                             (6 if j in (0,3) else -9)+min(7,2*(pos//8))) for j,p in enumerate(ps)]
                elif rol=="stabs" and g=="traccion":
                    ps=(2,6,7,11) if pos%4 in (0,2) else (4,10,14)
                    if pos%8==7:ps=(2,6,10)
                    figura=[(p,(0,2,0,4)[(j+int(pos//8%2))%4],5 if j==0 else 3,5 if j==0 else -6) for j,p in enumerate(ps)]
                elif rol=="espiral" and g=="tejido":
                    ps=(2,5,8,10,14) if pos%4!=3 else (2,5,8,10)
                    figura=[(p,(0,0,4,0)[(j+pos//8)%4],3,2 if (j+pos)%4==0 else -8) for j,p in enumerate(ps)]
                # Capas secundarias tienen su ventana de respuesta:
                # ráfagas, no contrapuntos constantes.
                if rol in ("arp","eco") and g in ("tejido","impulso","traccion") and pos%4==1:figura=[]
                if g=="reposo" and rol=="eco":figura=[(2,0,7,-8),(10,4,5,-10)] if pos%2==0 else [(6,0,18,-9)]
                root=48 if rol in ("acido","stabs") else (72 if rol=="arp" else 60)
                vel={"acido":76,"stabs":70,"espiral":58,"arp":58,"eco":56,"lead":65,"contra":61}.get(rol,62)
                for j,(p,k,dur,acento) in enumerate(figura):
                    nextp=figura[j+1][0] if j+1<len(figura) else 16
                    n=ton.nota(root+ton.tonica,raices[b]+k,"escala")
                    ns.append([(a+b)*96+p*6,n,max(1,min(96,vel+acento)),max(1,min(dur,(nextp-p)*6-1))])
            notas[pid]=ns
    # Portal: raíz y quinta en un registro abierto, sostenidas.
    # Se mantiene el centro tonal en las primeras cuatro barras de entrada.
    if not plan.get("obertura") and o["obertura_tipo"]=="anterior":
        end=plan["secciones"][0]["compases"]
        entry=plan["secciones"][1]["compases"]
        lim=(end+entry)*96
        notas["pads"]=[x for x in notas.get("pads",[]) if x[0]>=lim]
        for st,en,interval,v in ((0,end,0,53),(min(2,end-1),end,7,43),(end,end+min(4,entry),0,42),(end,end+min(4,entry),7,36)):
            notas["pads"].append([st*96,48+ton.tonica+(interval if interval in ton.intervalos else 0),v,(en-st)*96])
        notas["texturas"]=[x for x in notas.get("texturas",[]) if x[0]>=lim]
        if end>4 and o["ambientacion"]: notas["texturas"].append([4*96,60+ton.tonica+(7 if 7 in ton.intervalos else 0),41,(end-4)*96])
        # El eco de portal permanece en notas de tónica/quinta.
        pid=next(p for p,r in plan["roles"].items() if r=="eco")
        for x in notas.get(pid,[]):
            if x[0]<end*96 and not protegida(plan,plan["secciones"][0],"eco"):x[1]=60+ton.tonica
    # Capa lenta bajo el tercer arco: dos notas largas sin segunda estrecha.
    for s in plan["secciones"]:
        if GROUPS[s["id"]]!="espacio" or s["armonia"]!="solo_pad":continue
        a=s["desde"];z=a+s["compases"]
        notas["pads"]=[x for x in notas.get("pads",[]) if not a*96<=x[0]<z*96]
        for b in range(0,s["compases"],8):
            for k,v in ((0,43),(7,36)):
                notas["pads"].append([(a+b)*96,48+ton.tonica+(k if k in ton.intervalos else 0),v,min(8,s["compases"]-b)*96])
