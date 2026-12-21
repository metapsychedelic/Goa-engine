"""Tres arcos, con una célula estable y respuestas de duración variable."""
import random

ORDEN = ("arp","acido","pulso","contra","espiral","eco","stabs","lead")
CENTRO = ("descenso","vacio","retorno","contraluz")


def repartir(o,s,tomar,voces,fijas):
    sid = s["id"]
    final = sid == ("pico2" if o["climax"]==2 else "pico1")
    medio = sid in CENTRO
    canta = final or sid in ("memoria","retorno","contraluz","pico1")
    solista = tomar(("lead","eco","contra")+ORDEN) if canta else ""
    tomar((("acido","pulso") if medio else ("arp",))+ORDEN)
    if sid in ("trenza","mantra","pico1","memoria","pico2","fragmentos","contraluz"):
        tomar(("contra","stabs") if medio else ("acido","espiral","contra"))
    if o["complejidad"]>=50 and sid in ("pico1","mantra","pico2"):
        tomar(("contra","espiral","stabs"))
    recurso = "Ráfagas" if final else "Ciclo de siete" if medio else "Riff" if canta else "Espiral"
    s["arco"]=dict(forma="penumbra",voces=voces,fijas=fijas,solista=solista,recurso=recurso,final=final)


def frase(rng,b,largo,final,medio):
    """Pares de posición y grado. Una misma cabeza admite varios remates."""
    gancho = [7,rng.choice((4,6,9)),rng.choice((8,10,11)),7]
    giro = rng.randrange(4)
    if medio:
        pasos = rng.choice(((0,3,8,10,14),(0,6,8,11),(0,2,5,8,12)))
        if b%2:
            pasos = (0,4,7,8,13,15)
        return pasos,[4,5,2,gancho[1],1,0] if b%4<2 else [7,5,4,3,1,4]
    if final and b>=largo//2:
        bloque = (b-largo//2)//4
        opciones = ((0,1,2,4,6,7,8,9,10,12,14,15),
                    (0,2,3,4,5,6,8,11,12,13,14,15),
                    (0,1,2,3,4,8,9,10,11,12,14),
                    (0,3,4,5,6,7,8,10,12,13,15))
        pasos = opciones[(giro+bloque+b%2)%4]
        if b%4==2:
            pasos = tuple(sorted(16-k if k else 0 for k in pasos))
        cola = ([11,10,9,7,6,4],[4,7,8,11,10,9],[9,8,7,4,6,7],[11,9,10,8,7,6])[bloque%4]
        if b%4==3:
            pasos = (0,1,2,3,5,6,7,8,9,10,11,12)
            cola = rng.choice(([10,9,8,7,6,7],[4,6,7,9,8,7],[9,7,4,6,8,7]))
        return pasos,gancho+[gancho[1],7]+cola
    pasos = rng.choice(((0,3,4,6,8,11,14),(0,2,4,7,8,10,11,12,15),(0,1,4,6,8,12,14)))
    if b%4==3:
        pasos = (0,2,4,5,6,7,8,10,12,14)
    return pasos,gancho+([4,5,7,9,8,7] if b%4<2 else [9,7,6,4,3,4])


def escribir(o,s,ids,notas,ton,grados):
    arco = s["arco"]
    sid,largo,inicio = s["id"],s["compases"],s["desde"]
    medio = sid in CENTRO
    pausa = 0
    if sid=="contraluz" and o["usar_transiciones"] and o["transiciones"] and not o["secciones"].get(sid):
        pausa = min(8,4*(largo//16))
        for pid in ("bajo","bateria","impacto"):
            notas[pid]=[x for x in notas.get(pid,[]) if not (inicio+largo-pausa)*96<=x[0]<(inicio+largo)*96]
    rng = random.Random(o["seed"]+"/ciclo/"+("II" if medio else "III" if sid in ("memoria","pico2","fragmentos") else "I"))
    ciclo = [0,4]+rng.sample([1,2,3,5,6,7,8],5 if medio else 6)
    capas = [r for r in arco["voces"] if r!=arco["solista"]]
    acentos = rng.choice(((3,11),(6,14),(2,10),(4,12)))
    for b,g in enumerate(grados):
        bar = inicio+b
        def emitir(rol,pasos,linea,vel,limite):
            for j,k in enumerate(pasos):
                grado = linea[j%len(linea)]+g
                n = ton.nota(48+ton.tonica,grado,"escala")
                while n>79: n-=12
                while n<53: n+=12
                espacio = (pasos[j+1] if j+1<len(pasos) else 16)-k
                dur = min(limite,6*espacio-1)
                acento = 10 if k in (0,8) else 6 if k in acentos else -6 if k%2 else 0
                notas[ids[rol]].append([bar*96+k*6,n,vel+acento,dur])
        for i,rol in enumerate(capas):
            if i==0:
                pasos = range(0,16,2) if sid in ("portal","salida") else range(16)
                linea = [ciclo[(bar*16+k)%len(ciclo)]+(2 if bar%8==7 and k>=12 else 0) for k in pasos]
                emitir(rol,pasos,linea,72 if arco["solista"] else 82,5)
            elif i==1:
                pasos = (0,3,6,8,11,14) if medio else (0,2,3,5,6,8,9,11,12,14,15)
                emitir(rol,pasos,[4,0,ciclo[3],7,4,ciclo[5],3+bar//4%3],81,9)
            else:
                emitir(rol,(2,6,10,13),[7,4,5,ciclo[2]],75,13)
        if not arco["solista"] or b>=largo-pausa or (sid=="memoria" and b>=16):
            continue
        semilla = (o["seed_riff"] or o["seed"])+"/"+sid
        pasos,linea = frase(random.Random(semilla),b,largo,arco["final"],medio)
        cima = arco["final"] and b>=largo//2
        if b%4 in (1,2):
            linea[2] += (1 if b%4==1 else -1)
        emitir(arco["solista"],pasos,linea,115 if cima else 97,22)
