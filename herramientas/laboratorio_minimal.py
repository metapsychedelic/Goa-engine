"""Laboratorio controlado: seis grooves, ocho compases A + ocho B.
Mismo tempo, tónica, batería y paleta; B repite A y suma diálogo melódico.
No modifica el compositor ni la Beta.
"""
from pathlib import Path
from struct import pack
import json
import sys
from goa import grooves_minimal as gm
from herramientas.demos_darkprog import pista, meta
from herramientas.render_demos_darkprog import render

BPM=136
ROOT=32 # G#1
PPQ=24
NOMBRES=dict(zip(("01_Offbeat","02_Trote","03_Rolling","04_Sincopa","05_Quebrado","06_Hibrido"),gm.FAMILIAS))
GROOVES={n:gm.FAMILIAS[f] for n,f in NOMBRES.items()}
def pasos(nombre,b,seed=None):
    return gm.pagina(NOMBRES[nombre],seed,b//4)[b%4]
def base(nombre,seed=None,seed_apoyo=None):
    notes=[]
    def add(track,ch,bar,step,n,v,d):
        t=bar*96+step*6
        notes.append((track,ch,t,t+d,n,v))
    for b in range(8):
        mask=pasos(nombre,b,seed)
        for s in (0,4,8,12): add("Bateria",9,b,s,36,110,4)
        caja,hats,capa=gm.apoyo(NOMBRES[nombre],mask,seed_apoyo if seed_apoyo is not None else seed,b)
        for s in caja: add("Bateria",9,b,s,38,65,3)
        for s in hats: add("Bateria",9,b,s,42,57 if s%8==2 else 48,2)
        for s in capa: add("Bateria",9,b,s,46,47,2)
        for i,s in enumerate(mask):
            gap=min((mask[i+1] if i+1<len(mask) else 16)-s,4-s%4)
            dur=min(11,gap*6-1)
            v=98 if s%4==2 else 72 if s%4==3 else 82
            n=ROOT+(3 if b in (3,7) and s==14 else 0)
            add("Bajo",0,b,s,n,v,dur)
    return notes
def compone(nombre,seed=None,seed_apoyo=None):
    a=base(nombre,seed,seed_apoyo)
    notes=a+[(tr,ch,t+768,e+768,n,v) for tr,ch,t,e,n,v in a]
    def add(tr,ch,b,s,n,v,d):
        t=b*96+s*6; notes.append((tr,ch,t,t+d,n,v))
    for b in range(8,16):
        mask=pasos(nombre,b-8,seed)
        # Dos compases de llamada y dos de respuesta. Una sola voz de ataque.
        # Elegir apoyos de pulso a partir del groove, sin trasladar toda la frase.
        if b%4 in (0,1):
            # Ráfaga corta, registro medio-agudo, resolución sobre negra.
            start=6 if 7 not in mask else 2
            for s,n,v in zip((start,start+1,start+2),(56,59,63 if b%2==0 else 61),(67,53,78)):
                add("Arpegio",1,b,s,n,v,4 if s!=start+2 else 6)
        elif b%4==2:
            for s,n,v in ((4,51,73),(10,54,58)):
                add("Lead",2,b,s,n,v,7)
        else:
            add("Lead",2,b,4,51,68,9)
        if b%4==0:
            add("Pad",3,b,0,44,46,180)
            add("Pad",3,b,0,51,40,180)
    return notes
def export(nombre, dest,seed=None,seed_apoyo=None):
    notes=compone(nombre,seed,seed_apoyo)
    conductor=[(0,0,meta(3,b"Minimal Groove Lab A/B")),(0,1,meta(81,round(60_000_000/BPM).to_bytes(3,"big"))),(0,2,meta(88,bytes((4,2,24,8)))),(768,3,meta(6,b"B - dialogo"))]
    tracks=[pista(conductor,1536)]
    for tr in dict.fromkeys(n[0] for n in notes):
        ev=[(0,-1,meta(3,tr.encode()))]
        for name,ch,t,e,n,v in notes:
            if name==tr: ev.extend([(t,2,bytes((0x90|ch,n,v))),(e,0,bytes((0x80|ch,n,0)))])
        tracks.append(pista(ev,1536))
    path=dest/(nombre+".mid")
    path.write_bytes(b"MThd"+pack(">IHHH",6,1,len(tracks),PPQ)+b"".join(tracks))
    path.with_suffix(".json").write_text(json.dumps({"datos":{"compases":16,"estilo":"dark_minimal"},"bpm":BPM,"groove":[pasos(nombre,b,seed) for b in range(8)],"seed":seed,"seed_apoyo":seed_apoyo},indent=2))
    return path
if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest",type=Path)
    parser.add_argument("--seed")
    parser.add_argument("--seed-apoyo")
    args=parser.parse_args()
    args.dest.mkdir(parents=True,exist_ok=True)
    for n in GROOVES: render(export(n,args.dest,args.seed,args.seed_apoyo))
