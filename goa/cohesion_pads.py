"""Acompañamiento armónico de pads del compositor.

Se escucha el bajo real y los motivos ya escritos antes de fijar el pad.
Las decisiones se toman sobre notas largas, nunca sobre cada semicorchea.
No modifica bajo, secuencias, percusión, FX ni texturas. En armonía libre
para el pad, sólo con la opción contextual explícita se permite cambiar una
nota; por defecto se conservan las clases y sólo se ajusta el registro.
"""
from collections import Counter
from .escalas import Tonalidad

COMPAS = 96
NEGRA = 24


def dividir(notas, secciones):
    """Una voz que el motor ligó entre escenas debe existir en ambos clips."""
    if not notas.get("pads"):
        return
    limites = sorted(s["desde"] * COMPAS for s in secciones)
    salida = []
    for t, n, v, d in notas["pads"]:
        a = t
        for b in limites:
            if a < b < t + d:
                salida.append([a, n, v, b - a])
                a = b
        salida.append([a, n, v, t + d - a])
    notas["pads"] = salida


def _solapes(ns, t, d):
    return [(n, min(t+d,u+h)-max(t,u)) for u,n,v,h in ns if u<t+d and u+h>t]


def _clases(solapes):
    res = Counter()
    for n,d in solapes:
        res[n%12] += d
    return res


def _roce(pc, hist):
    return hist[(pc-1)%12] + hist[(pc+1)%12]


def _estrecho(n, solapes):
    return sum(d for m,d in solapes if abs(n-m) in (1,13))


def aplicar(plan, notas, audibles=None):
    """Afina sólo el acompañamiento automático (notas MIDI, no centésimas)."""
    o = plan["opciones"]
    res = dict(alturas=0, registro=0)
    if o.get("raga") or not notas.get("pads"):
        return res
    # Una transposición de parche no equivale necesariamente a una intención
    # armónica. Respetar una afinación manual no octavante del pad.
    afin = o.get("afinacion", {})
    if afin.get("pads",0)%12:
        return res
    if audibles is not None and "pads" not in audibles:
        return res

    def real(pid):
        if audibles is not None and pid not in audibles:
            return []
        transp = afin.get(pid,0)
        return [(t,max(0,min(127,n+transp)),v,d) for t,n,v,d in notas.get(pid,[])]

    bajo = real("bajo")
    melodia = [x for pid in (*plan["roles"],"llamada","respuesta") for x in real(pid)]
    desplaz = afin.get("pads",0)
    for sec in plan["secciones"]:
        ajuste = o.get("secciones",{}).get(sec["id"],{})
        if (sec.get("acorde") in ("segunda_b","cluster") or
                "progresion" in ajuste or "viaje" in ajuste or
                (sec["id"]=="portal" and plan.get("obertura"))):
            continue
        ini = sec["desde"]*COMPAS
        fin = ini+sec["compases"]*COMPAS
        secpads = sorted((x for x in notas["pads"] if ini<=x[0]<fin),key=lambda x:(x[0],x[1]))
        if not secpads:
            continue
        bs = [x for x in bajo if x[0]<fin and x[0]+x[3]>ini]
        ms = [x for x in melodia if x[0]<fin and x[0]+x[3]>ini]
        ton = Tonalidad(o["tonica"],sec.get("escala",o["escala"]))
        # Evaluar los tonos sostenidos en orden de ataque y registro.
        for x in secpads:
            t,n,v,d = x
            if d<COMPAS or n not in ton.notas or not 0<=n+desplaz<=127:
                continue
            b,m = _solapes(bs,t,d),_solapes(ms,t,d)
            bh,mh = _clases(b),_clases(m)
            bt,mt = sum(bh.values()),sum(mh.values())
            bc,mc = _roce(n%12,bh),_roce(n%12,mh)
            # Las notas de paso aisladas son parte de la frase. Sólo tensiones
            # recurrentes durante el pad requieren una decisión.
            grave = bc>=NEGRA and bc>=.60*bt and bt>=.12*d
            motivo = mc>=NEGRA and mc>=.45*mt and mt>=.08*d
            vecinos = [y[1] for y in secpads if y is not x and
                        min(t+d,y[0]+y[3])-max(t,y[0])>=NEGRA]

            def disponible(q):
                return q not in vecinos and not any(
                    (q-z)%12 in (1,11) and (n-z)%12 not in (1,11) for z in vecinos)

            def costo(q):
                bcost = _roce(q%12,bh)/max(1,bt)
                mcost = _roce(q%12,mh)/max(1,mt)
                return 3*bcost+mcost

            # Solo Pad: bajo/motivos en un pedal, pad con armonía independiente.
            # Cambiar una voz por un grado cercano consonante conserva el
            # gesto armónico, en vez de trasladar todo el bajo a ese acorde.
            if o.get("pads_contextuales",False) and sec["armonia"]=="solo_pad" and (grave or motivo):
                cs = [q for q in range(max(0,n-3),min(127,n+3)+1)
                      if q in ton.notas and disponible(q) and 0<=q+desplaz<=127
                      and _roce(q%12,bh)<=bc and _roce(q%12,mh)<=mc]
                if cs:
                    q = min(cs,key=lambda q:(costo(q)+.09*abs(q-n),abs(q-n),q))
                    if q!=n and costo(n)-costo(q)>=.40:
                        x[1]=q
                        res["alturas"]+=1
                        n=q
            # Conserva clases del acorde (también si bajo y secuencias lo
            # siguen). Evita semitono/novena menor en registros cercanos.
            cerca = _estrecho(n+desplaz,m)
            if cerca>=NEGRA and cerca>=.30*mt:
                cs=[q for q in (n-12,n+12) if 48<=q<=84 and 0<=q+desplaz<=127
                    and disponible(q) and all(abs(q-z)>=3 for z in vecinos)]
                if cs:
                    q=min(cs,key=lambda q:(_estrecho(q+desplaz,m),abs(q-64),q))
                    if _estrecho(q+desplaz,m)<=cerca-max(NEGRA,cerca*.5):
                        x[1]=q
                        res["registro"]+=1
    return res
