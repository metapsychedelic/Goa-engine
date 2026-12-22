"""Demos de dirección estable, originales y reproducibles, desde el motor real.

python -m herramientas.demos_direccion CARPETA
python -m herramientas.render_demos_darkprog CARPETA/*.mid --midi-exacto
"""
import argparse
import json
from pathlib import Path
from statistics import median

from goa import compositor
from herramientas.demos_darkprog import exportar

DEMOS = (
    ("Goa_Clasico", "goa", "clasico", "GOA-NADI-628", "E", 136, 144),
    ("New_Goa", "goa", "new", "NOVA-7138", "D#", 140, 144),
    ("Psy_Clasico", "classic", "", "PSY-C-914", "F", 142, 128),
    ("Psy_Moderno", "modern", "", "PSY-M-4709", "F#", 145, 128),
    ("Chillgressive", "chillgressive", "", "CHILL-MAREA-309", "E", 120, 128),
    ("Minimal_Dark", "dark_minimal", "", "DARK-ORBITA-691", "F#", 140, 144),
    ("Minimal_Zen", "zenon", "", "ZEN-DIFRACCION-847", "D", 132, 144),
)

def opciones(demo):
    nombre, estilo, perfil, seed, tonica, bpm, compases = demo
    minimal=estilo in ("dark_minimal","zenon")
    chill=estilo=="chillgressive"
    return dict(nombre=nombre,estilo=estilo,perfil_goa=perfil,seed=seed,tonica=tonica,
                bpm=bpm,compases=compases,climax=2,direccion_estable=True,calibracion_midi=False,
                adaptar=True,roles_equilibrados=True,narrativa="auto",color_tonal="auto",
                registro_cuidado=True,contexto=False,preservar_frases=True,
                lead_hibrido=not minimal and not chill,rejilla_recta=True,
                entradas_preparadas=not minimal and not chill,
                intro_compases=0 if minimal else 12,obertura_tipo="anterior" if minimal else "motivo",
                minimal_situaciones=True,pads_cohesivos=True,pads_contextuales=False,
                psicodelia=70 if minimal else 80,hipnosis=90 if minimal else 85,
                complejidad=35 if minimal else 55,desarrollo=40 if minimal else 55,
                dialogo=30 if minimal else 40,acompanamiento=15 if minimal else 45,
                ambientacion=35 if minimal else 25,fractal=0,transiciones=80,
                usar_transiciones=True,armonia_variada=True,fraseo_musical=True,
                inspiracion_biblioteca=False,bajo_definido=True,
                remates=True,impactos=not minimal and not chill,nivel_redoble=75,nivel_caja=75,
                nivel_crash=85,nivel_ride=35,variacion_bombo=0 if minimal else 5,
                kit_fills=True,kit_salida="kit_virtual",kit_canal=10,
                kit_caja=38,kit_tom=45,impacto_nota=49,
                junto=dict(filas=[dict(nombre=n,nota=k,papel=p) for n,k,p in
                 (("Caja",38,"caja"),("Tom",45,"tom"),("Crash",49,"capa"),
                  ("Ride",51,"ride"),("Shaker",82,"shaker"),("Madera",76,"perc"),("Click",75,"perc2"))]),
                reparto={pid:dict(salida=pid,canal=i+1) for i,pid in enumerate(compositor.IDS)})

def generar(carpeta):
    carpeta=Path(carpeta);carpeta.mkdir(parents=True,exist_ok=True)
    informe=[]
    for demo in DEMOS:
        opts=opciones(demo)
        cfg=compositor.config_simulada(compositor.planificar(opts))
        cfg["bateria"].update(salida="bateria",canal=10)
        a,p,d=compositor.generar(cfg,opts)
        path=carpeta/demo[0]
        exportar(a,p,path.with_suffix(".mid"))
        path.with_suffix(".json").write_text(json.dumps(dict(version=1,tipo="proyecto",nombre=demo[0],datos=p["opciones"]),ensure_ascii=False,indent=2)+"\n")
        registros={}
        for pid in compositor.IDS+("bajo","pads"):
            ns=[n for cl in a["clips"].values() if cl["motor"]==pid for t,n,v,d in cl["notas"]]
            if ns:registros[pid]=dict(min=min(ns),mediana=median(ns),max=max(ns),notas=len(ns))
        row=dict(nombre=demo[0],seed=p["opciones"]["seed"],bpm=p["opciones"]["bpm"],
                 escala=p["opciones"]["escala"],compases=p["opciones"]["compases"],
                 escenas=[dict(nombre=s["nombre"],bajo=s["bajo"],beat=s["beat"],compases=s["compases"]) for s in p["secciones"]],
                 registros=registros,roles_sin_notas=d["roles_sin_notas"],huecos_roles=d["huecos_roles"])
        informe.append(row)
        print(demo[0], "roles sin notas",d["roles_sin_notas"],"huecos",d["huecos_roles"],registros,flush=True)
    (carpeta/"Auditoria_MIDI.json").write_text(json.dumps(informe,ensure_ascii=False,indent=2)+"\n")

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("carpeta");generar(ap.parse_args().carpeta)
