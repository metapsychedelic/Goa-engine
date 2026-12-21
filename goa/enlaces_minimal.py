"""Conectar los grooves por su destino musical, no por un FX aleatorio."""
from . import percusion_minimal as pm

def paginas(plan):
    """Estado audible de cada página (el beat de aire/break no usa pm)."""
    for s in plan["secciones"]:
        for j,fam in enumerate(s.get("bajo_paginas",[s["bajo"]]*(s["compases"]//4))):
            beat=s["beat"]
            perfil=beat.rsplit("_",1)[-1] if beat.endswith(("_aire","_break")) else pm.perfil(beat,s["seed_bateria"],fam,j,bool(s.get("situacion_minimal")))
            yield dict(compas=s["desde"]+4*j,sec=s,familia=fam,beat=perfil,roles=tuple(s["ventanas"][j]))

def planificar(plan):
    o=plan["opciones"]
    if not o["usar_transiciones"] or not o["transiciones"] or o["raga"]: return []
    estados=list(paginas(plan)); res=[]
    for a,b in zip(estados,estados[1:]):
        sa,sb=a["sec"],b["sec"]
        cfg=o["secciones"].get(sa["id"],{})
        if cfg.get("transicion","auto")!="auto" or cfg.get("fill") or "bajo" in cfg: continue
        cambios=[k for k in ("familia","beat") if a[k]!=b[k]]
        entran=[r for r in b["roles"] if r not in a["roles"] and r not in ("pulso","espiral")]
        if not cambios and not entran: continue
        clase=("retorno" if a["familia"]=="none" and b["familia"]!="none" else
               "retirada" if b["familia"]=="none" else
               "ascenso" if sb["energia"]>sa["energia"]+.15 else
               "descenso" if sb["energia"]<sa["energia"]-.15 else "mutacion")
        res.append(dict(compas=b["compas"],cambios=cambios,clase=clase,
                        origen=sa["id"],destino=sb["id"],bajo=[a["familia"],b["familia"]],
                        beat=[a["beat"],b["beat"]],roles=entran))
    return res

def aplicar(plan,notas):
    """Anticipar notas reales del destino y su apoyo, no reharmonizar el tema.

    Conserva bombos, cajas, bajos y melodías originales. Sólo edita pequeños
    fragmentos de la capa percusiva y de FX, antes de entrar en la página.
    """
    o=plan["opciones"]
    enlaces=plan.get("enlaces_minimal",[])
    if not enlaces:return
    roles=plan["roles"]
    fx=notas.setdefault("fx",[])
    bateria=notas.setdefault("bateria",[])
    for e in enlaces:
        B=e["compas"]*96
        if B<96: continue
        # Seleccionar un fragmento real de la futura frase, con preferencia
        # por el protagonista que entra. Si no lo hay, anticipar su bajo.
        prioridades=e["roles"]+["arp","lead","acido","eco","contra","stabs","pulso"]
        destino=[]
        for r in dict.fromkeys(prioridades):
            pid=next((p for p,rol in roles.items() if r==rol),None)
            if pid is None:continue
            ns=sorted(x for x in notas.get(pid,[]) if B<=x[0]<B+192)
            if ns:
                destino=ns[:3];break
        if not destino:
            destino=sorted(x for x in notas.get("bajo",[]) if B<=x[0]<B+192)[:3]
        # Una transición a silencio puede cerrar el motivo anterior, no
        # anunciar una nueva voz que no existe.
        if not destino:
            destino=sorted(x for p in roles for x in notas.get(p,[]) if B-192<=x[0]<B)[-3:]
        if e["clase"]=="retirada":
            previo=sorted(x for p in roles for x in notas.get(p,[]) if B-192<=x[0]<B)[-3:]
            if previo:destino=previo
        n=destino[0][1] if destino else None
        tr=[t for t in plan["transiciones"] if t["hasta"]*6==B]
        huecos=[(t["desde"]*6,t["hasta"]*6) for t in tr if "bateria" in t["hueco"]]
        # Anticipo rítmico: un compás antes, réplica de dos ataques del
        # próximo patrón de hats/capa, sin tocar caja ni kick. Usa el
        # segundo par de tiempos si no está silenciado por la transición.
        if "beat" in e["cambios"] or "familia" in e["cambios"]:
            # Si cambia el bajo, tocar su nueva figura con la capa percusiva
            # antes de trasladarla al sub. Si cambia sólo el beat, copiar
            # dos ataques del acompañamiento entrante, preservando distancia.
            if "familia" in e["cambios"] and e["bajo"][1]!="none":
                objetivos=[[x[0],65,x[2],3] for x in notas.get("bajo",[]) if B<=x[0]<B+192]
            else:
                objetivos=[x for x in bateria if B<=x[0]<B+192 and x[1] in (64,65)]
            opciones=[]
            for off in (0,48,96,144):
                ns=sorted(x for x in objetivos if B+off<=x[0]<B+off+48)
                if len(ns)<2:continue
                par=min(zip(ns,ns[1:]),key=lambda xy:(xy[1][0]-xy[0][0],xy[0][0]))
                if par[0][0]==par[1][0]:continue
                # Preferir el detalle que diferencia un trote o una síncopa.
                opciones.append((par[1][0]-par[0][0],off,par))
            if opciones:
                _,off,par=min(opciones,key=lambda x:(x[0],x[1]))
                for inicio_previo in (B-48,B-96):
                    elegidos=[[inicio_previo+x[0]-B-off,x[1],min(58,max(43,x[2]-4)),min(x[3],3)] for x in par]
                    if any(any(a<=t<b for a,b in huecos) for t,*_ in elegidos):continue
                    # Sustituir el motivo de capa de ese medio compás,
                    # no añadir una cuarta voz ni tocar anclas de hat.
                    if all(x[1]==65 for x in elegidos):
                        bateria[:]=[y for y in bateria if not (inicio_previo<=y[0]<inicio_previo+48 and y[1]==65)]
                    for x in elegidos:
                        bateria[:]=[y for y in bateria if (y[0],y[1])!=(x[0],x[1])]
                        bateria.append(x)
                    break
        if "beat" in e["cambios"] or "familia" in e["cambios"]:
            # La última subdivisión respira; kick/caja no se cortan.
            bateria[:]=[y for y in bateria if not (B-12<=y[0]<B and y[1] in (64,65))]
        if not o["ambientacion"] or n is None:continue
        # Si existe un swell nativo, el motivo aparece ANTES del swell,
        # para que no se superpongan dos mensajes en un sinte monofónico.
        inicio=min((t["desde"]*6 for t in tr if t["fx"]["on"] and t["fx"]["pista"]=="fx"),default=B)
        fin=inicio-6 if inicio<B else B
        grande=e["clase"] in ("ascenso","retorno","retirada")
        pasos={"ascenso":(48,24,12),"retorno":(36,18,12),"retirada":(48,24),"descenso":(36,12),"mutacion":(24,12)}[e["clase"]]
        notas_obj=[x[1] for x in destino]
        if len(notas_obj)<2:notas_obj=[n,n]
        # Célula anticipada: repetir el contorno del próximo motivo en
        # otra octava; fuerte resolución al inicio del nuevo groove.
        def registro(p):
            while p<55:p+=12
            while p>72:p-=12
            return p
        nuevos=[]
        fuerza=o["transiciones"]/100
        for j,dt in enumerate(pasos):
            t=fin-dt
            if t<B-384 or t<0:continue
            pitch=registro(notas_obj[j%len(notas_obj)])
            v=round((45+9*j+(5 if grande else 0))*(.65+.35*fuerza))
            nuevos.append([t,pitch,v,8 if j==0 and grande else 5])
        # Golpe tonal de llegada: el primer grado del motivo que se acaba
        # de presentar. En retirada, dejar el vacío (sin ataque extra).
        if e["clase"]!="retirada" and not any(x[0]==B and x[1]==registro(n) for x in fx):
            nuevos.append([B,registro(n),round(56*(.65+.35*fuerza)),11 if grande else 6])
        if nuevos:
            a=min(x[0] for x in nuevos); z=max(x[0]+x[3] for x in nuevos)
            fx[:]=[x for x in fx if x[0]+x[3]<=a or x[0]>=z]
            fx.extend(nuevos)
    bateria.sort();fx.sort()

def integrar(plan):
    """Convertir TODOS los cambios de groove en transiciones nativas audibles.
    Un enlace de voz sin cambio de groove sigue siendo ligero.
    No sustituye las transiciones de escena/drop que ya están planificadas.
    """
    import hashlib
    from .escalas import nombre_a_clase
    o=plan["opciones"]
    ts=plan["transiciones"]
    for e in plan.get("enlaces_minimal",[]):
        if not e["cambios"]:continue
        B=e["compas"]*16
        previo=next((t for t in ts if t["hasta"]==B),None)
        # Los grandes drops y rises ya articulan varios compases.
        if previo and previo["receta"]!="respiro":continue
        bajo="familia" in e["cambios"]
        grande=len(e["cambios"])>1 or e["clase"] in ("ascenso","retorno","retirada")
        pasos=8 if grande else 4
        if not previo:
            previo=dict(id=f"bm{B:x}",desde=B-pasos,hasta=B,receta="respiro",
                seed=int(hashlib.sha256(f"{o['seed']}/{B}".encode()).hexdigest()[:4],16),
                on=True,hueco=[],bateria={},fx={},sinte=dict(on=False),filtro=dict(on=False),
                voces=dict(on=False),densidad=dict(on=False),pivote=dict(on=False))
            ts.append(previo)
        # Un relevo anterior de voz pasa a ser ahora un enlace de groove.
        if previo["id"].startswith("mi"):previo["id"]=f"bm{B:x}"
        previo["desde"]=B-pasos
        if bajo and "bajo" not in previo["hueco"]: previo["hueco"].append("bajo")
        nivel=round(o["nivel_redoble"]*(.9 if grande else .7))
        previo["bateria"].update(on=True,pista="bateria",fill="sombra_larga" if grande else "sombra",
            crash=-1,bombo=e["bajo"][1]!="none",respiro=0,nivel=nivel,
            nivel_caja=min(o["nivel_caja"],100),nivel_bombo=o["nivel_bombo"],voces=["caja","tom"])
        previo["fx"].update(on=bool(o["ambientacion"]),pista="fx",
            nota=60+nombre_a_clase(o["tonica"]),cuando="empieza",
            nivel=round(32+o["ambientacion"]*(.55 if grande else .40)))
    ts.sort(key=lambda t:t["desde"])
