"""Genera temas originales MIDI tipo 1 + proyectos nativos desde Yantra 2.

Ejecutar desde el repositorio: python -m herramientas.demos_darkprog carpeta
Rutas virtuales independientes del hardware; batería mapeada a General MIDI.
"""
from collections import defaultdict
from pathlib import Path
from struct import pack
import argparse
import json
from goa import compositor, estudio

DEMOS=(
    ("Raices_del_Aire", "zenon", "ZEN-RAICES-173", "F", 272, 136),
    ("Umbral_Subterraneo", "dark_minimal", "DARK-GEO-419", "E", 256, 138),
)

def vlq(n):
    a=[n&127]
    while n>127:
        n>>=7; a.append(128|(n&127))
    return bytes(reversed(a))

def meta(tipo,d):
    return bytes((255,tipo))+vlq(len(d))+d

def pista(eventos,largo):
    prev=0; buf=bytearray()
    for t,orden,d in sorted(eventos):
        buf.extend(vlq(t-prev)+d); prev=t
    buf.extend(vlq(max(0,largo-prev))+meta(47,b""))
    return b"MTrk"+pack(">I",len(buf))+buf

def exportar(a,p,path):
    e=estudio.Estudio(a); o=p["opciones"]; largo=o["compases"]*96
    conductor=[(0,0,meta(3,b"Yantra 2 - arrangement")),
               (0,1,meta(81,round(60_000_000/o["bpm"]).to_bytes(3,"big"))),
               (0,2,meta(88,bytes((4,2,24,8))))]
    for s in p["secciones"]:
        conductor.append((s["desde"]*96,3,meta(6,s["nombre"].encode("latin-1","replace"))))
    rutas={(t["salida"],t["canal"]-1):t for t in a["pistas"] if t["salida"] and not t["mute"]}
    grupos=defaultdict(list)
    # Un puerto virtual por parte, convertido a canales individuales para un DAW.
    disponibles=iter([i for i in range(16) if i!=9])
    canales={r:(9 if t["id"]=="bateria" else next(disponibles)) for r,t in rutas.items()}
    drums={60:36,62:38,64:42,65:46}
    for t,es in e.eventos.items():
        for sal,ch,n,v,d in es:
            r=(sal,ch)
            if r not in rutas: continue
            canal=canales[r]
            if canal==9: n=drums.get(n,n)
            grupos[r].extend(((t,2,bytes((0x90|canal,n,v))),
                              (t+d,0,bytes((0x80|canal,n,0)))))
    for t,ms in e.mensajes.items():
        for sal,tipo,ch,v,_ in ms:
            r=sal,ch
            if tipo=="pitchwheel" and r in grupos:
                bend=v+8192
                grupos[r].append((t,1,bytes((0xe0|canales[r],bend&127,bend>>7))))
    pistas=[pista(conductor,largo)]
    for r,events in grupos.items():
        nombre=rutas[r]["nombre"].encode("latin-1","replace")
        pistas.append(pista(events+[(0,-1,meta(3,nombre))],largo))
    path.write_bytes(b"MThd"+pack(">IHHH",6,1,len(pistas),24)+b"".join(pistas))
    return sum(len(g)//2 for g in grupos.values())

def generar(carpeta):
    carpeta=Path(carpeta); carpeta.mkdir(parents=True,exist_ok=True)
    for nombre,estilo,seed,tonica,compases,bpm in DEMOS:
        opts=dict(estilo=estilo,seed=seed,tonica=tonica,compases=compases,bpm=bpm,
                  complejidad=65 if estilo=="zenon" else 30,hipnosis=90,
                  psicodelia=70,desarrollo=40,dialogo=30,acompanamiento=15,
                  ambientacion=72,transiciones=80,variacion_bombo=0,nivel_redoble=80,nivel_caja=75,
                  inspiracion_biblioteca=False,remates=True,impactos=False)
        cfg=compositor.config_simulada(compositor.planificar(opts))
        cfg["bateria"].update(salida="bateria",canal=10)
        a,p,d=compositor.generar(cfg,opts)
        a["tema"]=nombre.replace("_"," ")
        base=carpeta/(nombre+"_v7")
        n=exportar(a,p,base.with_suffix(".mid"))
        base.with_suffix(".json").write_text(json.dumps(dict(version=1,tipo="proyecto",nombre=nombre.replace("_"," "),datos=opts),ensure_ascii=False,indent=2)+"\n")
        print(nombre,p["opciones"]["bpm"],p["opciones"]["escala"],n,d["fraseo"]["voces_por_compas"])

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carpeta")
    generar(parser.parse_args().carpeta)
