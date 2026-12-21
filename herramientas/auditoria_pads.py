"""Auditoría MIDI del acompañamiento sin texturas.

Ejecutar desde la raíz: python -m herramientas.auditoria_pads
Repite 3 seeds de 96c para los seis estilos. El mismo script puede
ejecutarse contra otra versión de goa con PYTHONPATH.
No estima calidad auditiva: cuenta solapes de clases vecinas persistentes.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from goa import compositor as c, estudio


def medir(a):
    e = estudio.Estudio(a)
    rutas = {(p["salida"],p["canal"]-1):p["id"] for p in a["pistas"] if not p["mute"]}
    eventos = defaultdict(list)
    for t,es in e.eventos.items():
        for sal,ch,n,v,d in es:
            if (sal,ch) in rutas:
                eventos[rutas[sal,ch]].append((t,n,v,d))
    pads = eventos["pads"]
    bajo = eventos["bajo"]
    melodia = [x for k,ns in eventos.items() if k in (*c.IDS,"llamada","respuesta") for x in ns]
    res = Counter()
    ejemplos = []
    for t,n,v,d in pads:
        if d<96:
            continue
        for k,referencia in (("bajo",bajo),("melodia",melodia)):
            hist = Counter()
            for u,m,vel,h in referencia:
                o = min(t+d,u+h)-max(t,u)
                if o>0:
                    hist[m%12]+=o
            total = sum(hist.values())
            roce = hist[(n+1)%12]+hist[(n-1)%12]
            res[k+"_solape"]+=total
            res[k+"_semitono"]+=roce
            if total and roce>=24 and roce/total>=.30:
                res[k+"_persistentes"]+=1
                ejemplos.append(dict(compas=t//96+1,nota_pad=n,capa=k,
                                     proporcion=round(roce/total,3),pulsos=roce))
    return dict(res),ejemplos


def auditar():
    out = []
    for estilo in c.ESTILOS:
        for i in range(3):
            opts = dict(estilo=estilo,compases=96,seed=f"pad-audit-{i}",
                        ambientacion=0,tonica="E",armonia_variada=True,
                        inspiracion_biblioteca=False)
            cfg = c.config_simulada(c.planificar(opts))
            cfg["bateria"].update(salida="bateria",canal=10)
            a,p,_ = c.generar(cfg,opts)
            for pista in a["pistas"]:
                if pista["id"]=="texturas":
                    pista["mute"]=True
            datos,ejemplos = medir(a)
            out.append(dict(estilo=estilo,seed=opts["seed"],**datos,ejemplos=ejemplos))
    return out


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json",type=Path)
    args=parser.parse_args()
    registros=auditar()
    if args.json:
        args.json.write_text(json.dumps(registros,ensure_ascii=False,indent=2)+"\n")
    resumen=Counter()
    for registro in registros:
        resumen.update({k:v for k,v in registro.items() if isinstance(v,int)})
    print(json.dumps(dict(resumen),indent=2))
