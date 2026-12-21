"""Demo V16 nativo: situaciones sostenidas y afinación del portal."""
from pathlib import Path
import json
from goa import compositor as c, estudio
from herramientas.demos_darkprog import exportar

def generar(carpeta):
    opts=dict(estilo="dark_minimal",seed="DARK-FALLA-61843",tonica="E",color_tonal="menor",compases=144,bpm=138,
              complejidad=30,hipnosis=90,psicodelia=70,desarrollo=60,dialogo=30,acompanamiento=15,
              ambientacion=78,rejilla_recta=True,transiciones=80,variacion_bombo=0,nivel_redoble=80,nivel_caja=75,
              inspiracion_biblioteca=False,remates=True,impactos=False,kit_fills=True,
              kit_salida="kit_virtual",kit_canal=10,kit_caja=38,kit_tom=45,junto=dict(filas=[
                dict(nombre=nombre,nota=nota,papel=papel) for nombre,nota,papel in
                (("Caja",38,"caja"),("Tom",45,"tom"),("Shaker",82,"shaker"),("Madera",76,"perc"),("Click",75,"perc2"))]))
    p=c.planificar(opts);cfg=c.config_simulada(p);cfg["bateria"].update(salida="bateria",canal=10)
    a,p,diag=c.generar(cfg,opts)
    assert estudio.validar(a)==a
    for g,role in (("tejido","espiral"),("impulso","acido"),("espacio","arp"),("traccion","stabs")):
        ss=[s for s in p["secciones"] if s.get("situacion_minimal")==g]
        assert all(role in vs for s in ss for vs in s["ventanas"])
        assert len({f for s in ss for f in s["bajo_paginas"]})==1
        print(g,sum(s["compases"] for s in ss),role,ss[0]["bajo_paginas"][0])
    carpeta=Path(carpeta);carpeta.mkdir(parents=True,exist_ok=True); dest=carpeta/"Falla_Abisal_v16"
    a["tema"]["nombre"]="Falla Abisal"
    print("MIDI",exportar(a,p,dest.with_suffix(".mid")),"transiciones",len(p["transiciones"]))
    dest.with_suffix(".json").write_text(json.dumps(dict(version=1,tipo="proyecto",nombre="Falla Abisal",datos=opts),ensure_ascii=False,indent=2))
    (carpeta/"Falla_Abisal_Estudio.json").write_text(json.dumps(a,ensure_ascii=False,indent=2))
if __name__=="__main__":
    import sys
    generar(sys.argv[1])
