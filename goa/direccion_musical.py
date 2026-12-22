"""Contrato musical optativo de Estudio: registro MIDI y jerarquía de géneros.

Se aplica antes de la transposición por pista. No cambia clases de altura,
ataques, duraciones ni velocidades. Las compensaciones de hardware son otra capa.
"""
from statistics import median

# Centros MIDI (C4=60); el margen es una referencia para frases completas,
# no un filtro que recorta notas de una melodía.
REGISTROS = {
    "bajo": (36, 47, 40), "pads": (48, 72, 60),
    "pulso": (48, 67, 57), "contra": (55, 76, 64),
    "arp": (60, 84, 72), "lead": (60, 84, 72),
    "acido": (48, 72, 60), "eco": (57, 79, 67),
    "stabs": (48, 72, 60), "espiral": (60, 84, 72),
    "llamada": (55, 79, 67), "respuesta": (55, 79, 67),
}


def normalizar(plan, notas):
    """Una octava por pista y por pasaje extremo, preservando contorno/intervalos.

    Respeta las voces/escenas que el músico configuró manualmente. Un movimiento
    de octava no es una corrección de afinación en centésimas.
    """
    o = plan["opciones"]
    if not o.get("direccion_estable") or o.get("raga"): return {}
    res = {}
    for pid, ns in notas.items():
        rol = plan["roles"].get(pid, pid)
        if not ns or rol not in REGISTROS: continue
        lo, hi, centro = REGISTROS[rol]
        # Si el bajo Minimal ya está en su registro, conservarlo.
        cambios = []
        centro_pista=median(x[1] for x in ns)
        global_k=min(range(-36,37,12),key=lambda k:(abs(centro_pista+k-centro),abs(k)))
        anterior=global_k
        for sec in plan["secciones"]:
            manual = o["secciones"].get(sec["id"], {})
            if (rol in manual.get("voces", {}) or
                rol == "bajo" and "bajo" in manual or
                rol == "pads" and any(k in manual for k in ("acorde","progresion","viaje"))):
                continue
            a = sec["desde"]*96; b = a+sec["compases"]*96
            xs = [x for x in ns if a<=x[0]<b]
            if not xs: continue
            # Mantener cuatro compases como unidad si hay saltos extremos;
            # una nota ligada impide cortar su frase por esa frontera.
            cortes=[a]+[u for u in range(a+384,b,384)
                         if rol not in ("bajo","pads") and not any(t<u<t+d for t,n,v,d in xs)]+[b]
            for ini,fin in zip(cortes,cortes[1:]):
                frase=[x for x in xs if ini<=x[0]<fin]
                if not frase:continue
                m=median(x[1] for x in frase)
                candidatos=[k for k in range(-36,37,12) if all(0<=x[1]+k<=127 for x in frase)]
                def costo(k):
                    fuera=sum(max(0,lo-(x[1]+k),(x[1]+k)-hi)**2 for x in frase)/len(frase)
                    extremo=max(0,max(x[1]+k for x in frase)-hi-4,lo-4-min(x[1]+k for x in frase))
                    return (fuera+extremo**2*.65+abs(m+k-centro)*.8+abs(k-global_k)*.35+abs(k-anterior)*.7,abs(k))
                k=min(candidatos,key=costo)
                anterior=k
                if k:
                    for x in frase:x[1]+=k
                    cambios.append((sec["id"],ini//96,k))
        if cambios:res[pid]=cambios
    return res


def preparar_arcos(plan):
    """El género escribe material; el arco genérico sólo selecciona voces.

    Los arcos autorales conservan sus compositores anteriores. Las páginas de
    silencio y los cambios manuales no se reemplazan.
    """
    o=plan["opciones"]
    if not o.get("direccion_estable") or o["raga"] or o["narrativa"] in ("penumbra","umbral","paralaje"):return
    for s in plan["secciones"]:
        arco=s.get("arco")
        if not arco or s["tipo"] not in ("groove","build","rise","climax") or o["secciones"].get(s["id"]):continue
        roles=list(dict.fromkeys(arco["voces"]+arco["fijas"]))
        if not roles:continue
        for i,vs in enumerate(s["ventanas"]):
            if not vs:continue
            s["ventanas"][i]=list(roles)
            if i<len(s["frases"]):
                f=s["frases"][i]
                foco=arco["solista"] or roles[0]
                f.update(foco=foco,respuesta=next((r for r in roles if r!=foco),""))
        s["arco"]["material_nativo"]=True
