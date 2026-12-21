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
    ("Luz_Oblicua", "zenon", "ZEN-LUZ-48271", "D", 144, 132),
    ("Geometria_Subterranea", "dark_minimal", "DARK-GEOMETRIA-73109", "F#", 128, 140),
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

def exportar(a,p,path,inicio=0,compases=None):
    e=estudio.Estudio(a); o=p["opciones"]
    compases=o["compases"]-inicio if compases is None else compases
    offset=inicio*96; largo=compases*96; fin=offset+largo
    if not 0<=offset<fin<=o["compases"]*96: raise ValueError("Fragmento fuera del tema")
    conductor=[(0,0,meta(3,b"Yantra 2 - arrangement")),
               (0,1,meta(81,round(60_000_000/o["bpm"]).to_bytes(3,"big"))),
               (0,2,meta(88,bytes((4,2,24,8))))]
    for s in p["secciones"]:
        if inicio<=s["desde"]<inicio+compases:
            conductor.append(((s["desde"]-inicio)*96,3,meta(6,s["nombre"].encode("latin-1","replace"))))
    rutas={(t["salida"],t["canal"]-1):t for t in a["pistas"] if t["salida"] and not t["mute"]}
    grupos=defaultdict(list)
    # Un puerto virtual por parte, convertido a canales individuales para un DAW.
    disponibles=iter([i for i in range(16) if i!=9])
    canales={r:(9 if t["id"] in ("bateria","impacto") else next(disponibles)) for r,t in rutas.items()}
    drums={60:36,62:38,64:42,65:46}
    for t,es in e.eventos.items():
        for sal,ch,n,v,d in es:
            r=(sal,ch)
            if r not in rutas or t>=fin or t+d<=offset: continue
            canal=canales[r]
            if rutas[r]["id"]=="bateria": n=drums.get(n,n)
            grupos[r].extend(((max(t,offset)-offset,2,bytes((0x90|canal,n,v))),
                              (min(t+d,fin)-offset,0,bytes((0x80|canal,n,0)))))
    for t,ms in e.mensajes.items():
        for sal,tipo,ch,v,_ in ms:
            r=sal,ch
            if tipo=="pitchwheel" and r in grupos and offset<=t<fin:
                bend=v+8192
                grupos[r].append((t-offset,1,bytes((0xe0|canales[r],bend&127,bend>>7))))
    pistas=[pista(conductor,largo)]
    for r,events in grupos.items():
        nombre=rutas[r]["nombre"].encode("latin-1","replace")
        pistas.append(pista(events+[(0,-1,meta(3,nombre))],largo))
    path.write_bytes(b"MThd"+pack(">IHHH",6,1,len(pistas),24)+b"".join(pistas))
    return sum(len(g)//2 for g in grupos.values())

def generar(carpeta,fragmento=False):
    carpeta=Path(carpeta); carpeta.mkdir(parents=True,exist_ok=True)
    for nombre,estilo,seed,tonica,compases,bpm in DEMOS:
        opts=dict(estilo=estilo,seed=seed,tonica=tonica,compases=compases,bpm=bpm,
                  complejidad=65 if estilo=="zenon" else 30,hipnosis=90,
                  psicodelia=70,desarrollo=40,dialogo=30,acompanamiento=15,
                  ambientacion=72,rejilla_recta=True,transiciones=80,variacion_bombo=0,nivel_redoble=80,nivel_caja=75,
                  inspiracion_biblioteca=False,remates=True,impactos=False,
                  escala="dorico" if estilo=="zenon" else "frigio",
                  kit_fills=True,kit_salida="kit_virtual",kit_canal=10,
                  kit_caja=38,kit_tom=45,junto=dict(filas=[
                    dict(nombre=nombre,nota=nota,papel=papel)
                    for nombre,nota,papel in (("Caja",38,"caja"),("Tom",45,"tom"),
                      ("Shaker",82,"shaker"),("Madera",76,"perc"),("Click",75,"perc2"))]))
        cfg=compositor.config_simulada(compositor.planificar(opts))
        cfg["bateria"].update(salida="bateria",canal=10)
        a,p,d=compositor.generar(cfg,opts)
        a["tema"]["nombre"]=nombre.replace("_"," ")
        base=carpeta/(nombre+("_v14_32c" if fragmento else "_v14"))
        if fragmento:
            inicio=next(s["desde"] for s in p["secciones"] if s["id"]=="entrada")
            n=exportar(a,p,base.with_suffix(".mid"),inicio,32)
            # El compañero sólo documenta la ventana de render, no es un preset.
            base.with_suffix(".json").write_text(json.dumps(dict(datos=dict(estilo=estilo,compases=32),inicio=inicio,seed=seed),indent=2)+"\n")
            print(nombre,"fragmento",inicio,32,n)
            continue
        n=exportar(a,p,base.with_suffix(".mid"))
        base.with_suffix(".json").write_text(json.dumps(dict(version=1,tipo="proyecto",nombre=nombre.replace("_"," "),datos=opts),ensure_ascii=False,indent=2)+"\n")
        print(nombre,p["opciones"]["bpm"],p["opciones"]["escala"],n,d["fraseo"]["voces_por_compas"])

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carpeta")
    parser.add_argument("--fragmento",action="store_true",help="32 compases desde la entrada del groove")
    args=parser.parse_args(); generar(args.carpeta,args.fragmento)
