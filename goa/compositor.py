"""Compositor Yantra 2 v1: plan determinista -> Motor y beats nativos -> arreglo Estudio.

No abre puertos MIDI, no cambia config.toml, no escribe proyectos. El llamador decide
cuándo cargar el arreglo y el músico asigna las pistas que no tienen ruta exclusiva.
"""
import copy
import hashlib
import json
import random
import secrets
from statistics import median
from collections import Counter, defaultdict

from . import beats, config, conjunto, forma, pads, raga, raga_narrativa, desarrollo, perfiles_goa, obertura, narrativa, chillgressive, darkprog, situaciones_minimal
from .escalas import nombre_a_clase

VERSION = 15
# No cambiar la derivación v1: una seed conserva forma, identidad y armonía.
VERSION_SEED = 1
ROLES = ("pulso", "contra", "arp", "lead", "acido", "eco", "stabs", "espiral")
IDS = tuple(f"sec{i}" for i in range(len(ROLES)))
NOMBRES = ("Pulso", "Contrapunto", "Arpegio", "Lead principal", "Ácido", "Respuesta melódica", "Stabs", "Espiral")
AUX = ("bajo", "pads", "bateria", "llamada", "respuesta", "fx", "texturas")
AUX_NOMBRES = ("Bajo", "Pad", "Batería · Circuit", "Diálogo · llamada", "Diálogo · respuesta", "FX", "Texturas")
ESTILOS = {"goa": ("goa", "menor_armonica", 145), "classic": ("psytrance", "frigio_dominante", 142),
           "modern": ("fullon", "frigio", 148), "chillgressive": ("chillgressive", "menor", 120),
           "zenon": ("zenon","dorico",138), "dark_minimal": ("zenon","menor",140)}
COLORES_TONALES = ("anterior","auto","menor","dorico","frigio","menor_armonica","frigio_dominante","hungara_menor","doble_armonica")
ESCALAS_RAGA = {"bhairav":"doble_armonica","bhairavi":"frigio","todi":"raga:todi","marwa":"raga:marwa","hijaz":"frigio_dominante"}
ARMONIAS = ("solo_pad", "pad_guia", "viaje")
BAJOS = ("none", "rolling", "offbeat", "fullon", "galope", "saltado", "tresillo", "sincopado", "trote", "chillgressive", "zenon")
TRANSICIONES = ("auto","none","redoble_crash","corte_seco","rise_largo","drop","respiro")
FAMILIAS = ("auto","pedal","ciclo","acordes","riff","rafaga","octavas","arpegio","espacio","mantra","tresillo","puntillo","descenso","melodia","acido")
TIPO_BIB_ROL = {"contra":"riff","arp":"arpegio","lead":"melodia","acido":"riff","eco":"melodia","stabs":"acordes","espiral":"arpegio"}
FIGURAS_ROL = {
    "contra": ("pedal","riff","espacio","puntillo"),
    "arp": ("arpegio","acordes","octavas","ciclo"),
    "acido": ("acido","riff","rafaga","octavas"),
    "eco": ("puntillo","descenso","espacio","melodia"),
    "stabs": ("espacio","acordes","tresillo","puntillo"),
    "espiral": ("ciclo","arpegio","tresillo","rafaga"),
}

TONICAS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
# id, nombre, tipo, peso (compases de referencia), energía, bajo, armonía, beat, ventanas de 4c.
BASE = (
    ("portal", "Portal", "intro", 16, .16, "none", "solo_pad", "sin_bombo", ("a", "e", "pa", "o")),
    ("entrada", "Pulso sideral", "intro_bombo", 16, .34, "offbeat", "solo_pad", "intro_bombo", ("p", "pa", "pc", "po")),
    ("trenza", "Trenza", "groove", 16, .52, "rolling", "pad_guia", "goa", ("pc", "pa", "pcs", "pe")),
    ("mantra", "Mantra", "build", 24, .67, "rolling", "pad_guia", "goa", ("pl", "pc", "po", "pa", "pxs", "pce")),
    ("pico1", "Clímax I", "climax", 24, .88, "rolling", "pad_guia", "climax", ("pcx", "pax", "pls", "pco", "pxe", "pas")),
    ("descenso", "Refracción", "bajada", 16, .48, "rolling", "solo_pad", "psy", ("pc", "pe", "pa", "p")),
    ("vacio", "Vacío", "break", 16, .18, "none", "solo_pad", "sin_bombo", ("ao", "e", "a", "s")),
    ("retorno", "Retorno", "groove", 16, .38, "offbeat", "solo_pad", "minimal", ("p", "ps", "pa", "pe")),
    ("contraluz", "Contraluz", "groove", 16, .57, "rolling", "pad_guia", "goa", ("pc", "po", "pax", "pes")),
    ("memoria", "Memoria", "rise", 16, .74, "rolling", "pad_guia", "rolling", ("pl", "pc", "po", "pxe")),
    ("pico2", "Clímax II", "climax", 24, 1., "rolling", "viaje", "climax", ("pcx", "pao", "plx", "pcs", "pae", "pxo")),
    ("fragmentos", "Fragmentos", "bajada", 16, .68, "rolling", "pad_guia", "goa", ("pax", "po", "pc", "pe")),
    ("disolucion", "Disolución", "bajada", 16, .39, "offbeat", "solo_pad", "minimal", ("pc", "pa", "p", "o")),
    ("salida", "Horizonte", "outro", 8, .20, "offbeat", "solo_pad", "intro_bombo", ("pa", "p")),
)
CODIGOS = dict(zip("pcalxeso", ROLES))
# role profiles: motor/style, figure, melodic cycle, density, gate, octave, register.
PROFILES = {
    "goa": (("clasico","ciclo",5,.82,.49,0,1), ("clasico","pedal",0,.62,.62,1,2),
            ("arpegio3","auto",0,.63,.42,2,2), ("clasico","acordes",0,.73,.62,2,2),
            ("acido","auto",0,.76,.46,0,2), ("psytrance","riff",0,.53,.43,1,2),
            ("psytrance","espacio",0,.43,.33,1,1), ("clasico","ciclo",7,.58,.48,1,2)),
    "classic": (("rolling","auto",0,.81,.35,0,1), ("psytrance","riff",0,.68,.45,1,2),
                ("psytrance","octavas",0,.53,.45,2,2), ("psytrance","mantra",0,.75,.60,2,2),
                ("acido","auto",0,.83,.52,0,2), ("psytrance","espacio",0,.59,.39,1,2),
                ("psytrance","puntillo",0,.55,.36,1,1), ("arpegio3","auto",0,.56,.40,1,2)),
    "chillgressive": chillgressive.PERFILES,
    "zenon": darkprog.PERFILES, "dark_minimal": darkprog.PERFILES,
    "modern": (("psytrance","puntillo",0,.77,.40,0,1), ("psytrance","espacio",0,.73,.37,1,2),
               ("psytrance","rafaga",0,.60,.34,2,2), ("psytrance","riff",0,.65,.51,2,2),
               ("acido","auto",0,.84,.39,0,2), ("psytrance","octavas",0,.60,.31,1,2),
               ("psytrance","espacio",0,.53,.28,1,1), ("rolling","auto",0,.70,.32,1,2)),
}
VIAJE_VOCES = ("raiz:fijo:0:0", "quinta:contra:0:0:0.6", "tercera:bajo:0:0",
               "raiz:bajo:0:0", "quinta:mitad:0:0", "b7:contra:4:0:0.45",
               "cuarta:mitad:0:0", "novena:reves:0:0")


def semilla(maestra, *ruta):
    """Identidad jerárquica estable, no depende del orden de llamadas ni hash de Python."""
    return hashlib.sha256(json.dumps([VERSION_SEED, str(maestra), *ruta], ensure_ascii=False,
                                    separators=(",", ":")).encode()).hexdigest()[:20]


def _entero(v, defecto, minimo, maximo):
    try:
        return max(minimo, min(maximo, int(v)))
    except (ValueError, TypeError, OverflowError):
        return defecto


def perfil_biblioteca():
    """Descriptores agregados de ritmo e intervalo, no nombres ni notas de clips.
    Medianas por clip para no privilegiar loops largos ni unos pocos valores extremos.
    """
    from . import biblioteca
    grupos = defaultdict(list)
    for c in biblioteca.cargar()["clips"]:
        ns = [n for n in c["voces"]["alta"] if len(n)>=6 and 0<=n[0]<c["compases"]*16]
        ataques=sorted(set(n[0] for n in ns))
        if not ataques: continue
        ns.sort(key=lambda n:n[0])
        saltos=[abs(b[4]-a[4]) for a,b in zip(ns,ns[1:]) if b[0]>a[0]]
        paginas=[frozenset(t%16 for t in ataques if t//16==j) for j in range(c["compases"])]
        repeticion=sum(a==b for a,b in zip(paginas,paginas[1:]))/max(1,len(paginas)-1)
        grupos[c["tipo"]].append((len(ataques)/(c["compases"]*16),
                                  sum(t%4!=0 for t in ataques)/len(ataques),
                                  sum(x>5 for x in saltos)/max(1,len(saltos)),
                                  repeticion,
                                  len({n[4]%12 for n in ns})/12,
                                  min(1,median(n[1] for n in ns)/4)))
    return {k:[len(v),*(round(100*median(x[j] for x in v)) for j in range(6))]
            for k,v in sorted(grupos.items())}


def _perfil_guardado(datos):
    from . import biblioteca
    if not datos.get("inspiracion_biblioteca",True): return {}
    bruto=datos.get("perfil_biblioteca")
    if not isinstance(bruto,dict): return perfil_biblioteca()
    return {k:[_entero(x[0],0,0,1000000),*[_entero(z,0,0,100) for z in x[1:]]]
            for k,x in bruto.items() if k in biblioteca.TIPOS and isinstance(x,list) and len(x)==7}


def opciones(datos):
    if not isinstance(datos, dict):
        raise ValueError("Los parámetros del compositor deben ser un objeto")
    estilo = datos.get("estilo", "goa")
    if not isinstance(estilo, str) or estilo not in ESTILOS:
        raise ValueError("Estilo desconocido")
    _g, escala, bpm = ESTILOS[estilo]
    seed=(str(datos.get("seed") or "").strip() or secrets.token_hex(8))[:64]
    color=datos.get("color_tonal") if datos.get("color_tonal") in COLORES_TONALES else "anterior"
    if color=="auto":
        # El color oriental es una posibilidad, no un supuesto de Goa/Psy.
        pool={"goa":("menor","dorico","frigio"),"classic":("menor","frigio","dorico"),
              "modern":("menor","frigio","menor"),"chillgressive":("menor","dorico","menor"),
              "zenon":("dorico","menor","dorico"),"dark_minimal":("menor","frigio","menor")}[estilo]
        escala=random.Random(semilla(seed,"color_tonal")).choice(pool)
    elif color!="anterior": escala=color
    modo_raga=datos.get("raga") if isinstance(datos.get("raga"),str) and datos.get("raga") in ESCALAS_RAGA else ""
    if datos.get("narrativa")=="umbral" and color in ("auto","anterior"):
        escala="menor"
    if modo_raga: escala=ESCALAS_RAGA[modo_raga]
    tono = str(datos.get("tonica", "D#"))
    tono = TONICAS[nombre_a_clase(tono)]
    climaxes = _entero(datos.get("climax"), 2, 1, 2)
    compases = _entero(datos.get("compases"), 240, 64, 384)
    if compases % 4:
        raise ValueError("El largo del tema debe ser múltiplo de 4 compases")
    ajustes = datos.get("secciones") or {}
    if not isinstance(ajustes, dict):
        raise ValueError("Las secciones deben ser un objeto indexado por identificador")
    limpios = {}
    for item in BASE:
        sid = item[0]
        x = ajustes.get(sid)
        if not isinstance(x, dict):
            continue
        y = {}
        if str(x.get("seed") or "").strip():
            y["seed"] = str(x["seed"]).strip()[:64]
        if x.get("armonia") in ARMONIAS:
            y["armonia"] = x["armonia"]
        if datos.get("rejilla_recta") and x.get("bajo")=="tresillo":
            raise ValueError("La rejilla 1/16 no admite bajo en tresillos. Desactiva rejilla recta para ese tema.")
        if x.get("bajo") in BAJOS:
            y["bajo"] = x["bajo"]
        if x.get("transicion") in TRANSICIONES:
            y["transicion"] = x["transicion"]
        if x.get("fill") in beats.FILLS:
            y["fill"] = x["fill"]
        if isinstance(x.get("bombo"),bool): y["bombo"]=x["bombo"]
        if "respiro_fill" in x: y["respiro_fill"]=_entero(x["respiro_fill"],0,0,4)
        if "desarrollo" in x: y["desarrollo"]=_entero(x["desarrollo"],75,0,100)
        if "variacion_bombo" in x: y["variacion_bombo"]=_entero(x["variacion_bombo"],12,0,100)
        if "pasos" in x:
            y["pasos"] = _entero(x["pasos"],16,2,64)
        if x.get("progresion") in pads.PROGRESIONES and x["progresion"] != "aleatoria":
            y["progresion"] = x["progresion"]
        if "cada" in x:
            y["cada"] = _entero(x["cada"],4,1,16)
        if isinstance(x.get("viaje"),str) and x["viaje"].strip():
            try:
                grados = [int(v) for v in x["viaje"].split()[:16]]
                if grados and all(-14<=v<=14 for v in grados):
                    y["viaje"] = " ".join(map(str,grados))
            except ValueError:
                pass
        voces = x.get("voces")
        if isinstance(voces,dict):
            y["voces"] = {}
            for r,v in voces.items():
                if r not in ROLES or not isinstance(v,dict): continue
                w = {}
                if isinstance(v.get("seed"),str) and v["seed"].strip(): w["seed"]=v["seed"].strip()[:64]
                if datos.get("rejilla_recta") and v.get("familia")=="tresillo":
                    raise ValueError("La rejilla 1/16 no admite familia tresillo. Desactiva rejilla recta para ese tema.")
                if v.get("familia") in FAMILIAS: w["familia"]=v["familia"]
                if w: y["voces"][r]=w
            if not y["voces"]: del y["voces"]
        if y:
            limpios[sid] = y
    pitch = datos.get("afinacion") or {}
    if not isinstance(pitch, dict):
        raise ValueError("Afinación debe ser un objeto por pista")
    curvas={}
    for rol,m in (datos.get("curvas_desarrollo") or {}).items() if isinstance(datos.get("curvas_desarrollo"),dict) else ():
        if rol not in ROLES+("pads","fx","texturas") or not isinstance(m,dict): continue
        cc=_entero(m.get("cc"),-1,-1,127)
        if cc not in desarrollo.CC_PERMITIDOS: continue
        curvas[rol]=dict(cc=cc,min=_entero(m.get("min"),25,0,127),max=_entero(m.get("max"),95,0,127))
        if m.get("lfo"):
            curvas[rol].update(lfo=_entero(m.get("lfo"),0,0,100),periodo=_entero(m.get("periodo"),8,1,64))
    from . import estudio
    junto=datos.get("junto")
    filas=estudio.validar_filas_kit(junto["filas"]) if isinstance(junto,dict) and junto.get("filas") else []
    reparto=_reparto(datos)
    patches={}
    raw=datos.get("patches_roles")
    if isinstance(raw,dict):
        for grupo in _grupos(reparto).values():
            ids=[IDS[ROLES.index(r)] for r in grupo]
            if len(ids)<2 or not any(raw.get(k) for k in ids): continue
            for k in ids:
                valor=_entero(raw.get(k),0,0,129)
                if not 1<=valor<=128:
                    raise ValueError("Asigna programas 1–128 a todos los roles del instrumento compartido o déjalos todos vacíos")
                patches[k]=valor
    return dict(adaptar=bool(datos.get("adaptar",False)),roles_equilibrados=bool(datos.get("roles_equilibrados",True)),
                direccion_estable=bool(datos.get("direccion_estable",False)),
                calibracion_midi=bool(datos.get("calibracion_midi",False)),patches_roles=patches,
                junto=dict(filas=filas,solo_capas=True),reparto=reparto,
                **({"rutas_base": _rutas_base(datos)} if datos.get("rutas_base") is not None else {}),
                kit_fills=bool(datos.get("kit_fills")),
                kit_salida=str(datos.get("kit_salida") or "")[:40],kit_canal=_entero(datos.get("kit_canal"),8,1,16),
                kit_caja=_entero(datos.get("kit_caja"),36,0,127),kit_tom=_entero(datos.get("kit_tom"),-1,-1,127),
                nombre=str(datos.get("nombre") or "Yantra generativo")[:48],
                estilo=estilo, perfil_goa=datos.get("perfil_goa") if estilo=="goa" and datos.get("perfil_goa") in perfiles_goa.NOMBRES else "",
                seed=seed,color_tonal=color,bajo_definido=bool(datos.get("bajo_definido",False)),
                registro_cuidado=bool(datos.get("registro_cuidado",False)),
                narrativa="auto" if estilo=="chillgressive" or estilo in darkprog.ESTILOS else datos.get("narrativa") if datos.get("narrativa") in narrativa.MODOS else "anterior",
                remates_frase=bool(datos.get("remates_frase",True)),
                seed_riff=str(datos.get("seed_riff") or "").strip()[:64],
                contexto=bool(datos.get("contexto",False)),
                lead_hibrido=bool(datos.get("lead_hibrido",False)),
                rejilla_recta=bool(datos.get("rejilla_recta",False)),
                entradas_preparadas=bool(datos.get("entradas_preparadas",False)),
                intro_compases=4*(_entero(datos.get("intro_compases"),0,0,64)//4),
                tonica=tono, escala=escala, bpm=_entero(datos.get("bpm"), bpm, 100, 180),
                compases=compases, climax=climaxes,
                psicodelia=_entero(datos.get("psicodelia"), 80, 0, 100),
                motivo_comun=_entero(datos.get("motivo_comun"),0,0,100),
                ciclos=_entero(datos.get("ciclos"),0,0,100),
                fractal=_entero(datos.get("fractal"),0,0,100),
                hipnosis=_entero(datos.get("hipnosis"), 85, 0, 100),
                complejidad=_entero(datos.get("complejidad"), 60, 0, 100),
                evolucion=_entero(datos.get("evolucion"), 75, 0, 100),
                dialogo=_entero(datos.get("dialogo"), 70, 0, 100),
                preservar_frases=bool(datos.get("preservar_frases",False)),
                minimal_situaciones=bool(datos.get("minimal_situaciones",True)),
                pads_cohesivos=bool(datos.get("pads_cohesivos",True)),
                pads_contextuales=bool(datos.get("pads_cohesivos",True) and datos.get("pads_contextuales",False)),
                obertura_tipo=datos.get("obertura_tipo") if datos.get("obertura_tipo") in (*obertura.TIPOS_ESTUDIO,"motivo") else "anterior",
                obertura_forma=datos.get("obertura_forma") if datos.get("obertura_forma") in ("auto",*obertura.FORMAS) else "auto",
                obertura_seed=str(datos.get("obertura_seed") or "")[:64],
                obertura_percusion=datos.get("obertura_percusion") if datos.get("obertura_percusion") in ("auto","ninguna","ritual") else "auto",
                desarrollo=_entero(datos.get("desarrollo"), 0, 0, 100),
                memoria_motivos=_entero(datos.get("memoria_motivos"),70,0,100),
                viaje_climax=datos.get("viaje_climax") if datos.get("viaje_climax") in ("pico1","pico2") else "",
                curvas_desarrollo=curvas,
                acompanamiento=_entero(datos.get("acompanamiento"),65,0,100),
                transiciones=_entero(datos.get("transiciones"),75,0,100),
                usar_transiciones=bool(datos.get("usar_transiciones",True)),
                ambientacion=_entero(datos.get("ambientacion"),35,0,100),
                armonia_variada=bool(datos.get("armonia_variada",True)),
                fraseo_musical=bool(datos.get("fraseo_musical",True)),
                inspiracion_biblioteca=bool(datos.get("inspiracion_biblioteca",True)),
                peso_biblioteca=_entero(datos.get("peso_biblioteca"),25,0,100),
                voz_biblioteca=datos.get("voz_biblioteca") if datos.get("voz_biblioteca") in ("auto",*TIPO_BIB_ROL) else "auto",
                perfil_biblioteca=_perfil_guardado(datos),
                impactos=bool(datos.get("impactos",True)),
                usar_kit_impacto=bool(datos.get("usar_kit_impacto",True)),
                impacto_nota=_entero(datos.get("impacto_nota"),49,-1 if datos.get("kit_fills") else 0,127),
                raga=modo_raga, raga_narrativa=bool(datos.get("raga_narrativa",True)), ornamentos=_entero(datos.get("ornamentos"),65,0,100),
                variacion_bombo=_entero(datos.get("variacion_bombo"),12,0,100),
                remates=bool(datos.get("remates",False)),
                nivel_ride=_entero(datos.get("nivel_ride"),100,0,100),
                nivel_caja=_entero(datos.get("nivel_caja"),100,0,150),
                nivel_bombo=_entero(datos.get("nivel_bombo"),100,0,150),
                nivel_redoble=_entero(datos.get("nivel_redoble"),100,0,100),
                nivel_crash=_entero(datos.get("nivel_crash"),100,0,100),
                secciones=limpios,
                afinacion={pid: _entero(pitch.get(pid), 0, -48, 48) for pid in IDS + AUX if pid != "bateria"})


def _duraciones(base, total, seed):
    # Reparto entero de bloques de cuatro, mínimo uno por sección. Exactitud del total.
    bloques = total // 4
    if bloques < len(base):
        raise ValueError("Tema demasiado corto para las secciones elegidas")
    extra = bloques - len(base)
    pesos = [q[3] - 4 for q in base]
    cuotas = [extra * p / sum(pesos) for p in pesos]
    d = [1 + int(q) for q in cuotas]
    for i in sorted(range(len(d)), key=lambda i: (cuotas[i] % 1, semilla(seed, "largo", base[i][0])), reverse=True)[:bloques-sum(d)]:
        d[i] += 1
    rng = random.Random(semilla(seed, "forma"))
    for a, b in (("trenza", "descenso"), ("retorno", "contraluz"), ("fragmentos", "disolucion")):
        ids = [q[0] for q in base]
        if a in ids and b in ids:
            i, j = ids.index(a), ids.index(b)
            delta = rng.choice((-1, 0, 1))
            if d[i]+delta >= 1 and d[j]-delta >= 1:
                d[i] += delta; d[j] -= delta
    return [q * 4 for q in d]


def _reparto(datos):
    raw=datos.get("reparto")
    if raw is None: return None
    if not isinstance(raw,dict): raise ValueError("Revisa las rutas de secuencias")
    rutas={}
    for pid in IDS:
        m=raw.get(pid)
        if isinstance(m,dict) and m.get("salida"):
            rutas[pid]=dict(salida=str(m["salida"])[:40],canal=_entero(m.get("canal"),1,1,16))
    if not rutas: raise ValueError("Elige al menos una voz con salida MIDI")
    return rutas


def _rutas_base(datos):
    raw = datos["rutas_base"]
    if not isinstance(raw, dict):
        raise ValueError("Revisa las rutas de la base")
    rutas = {}
    for pid in AUX:
        if pid not in raw:
            continue
        m = raw[pid]
        if not isinstance(m, dict) or not isinstance(m.get("salida"), str):
            raise ValueError("Ruta inválida: " + pid)
        canal = m.get("canal")
        if type(canal) is not int or not 1 <= canal <= 16:
            raise ValueError("Canal fuera de rango: " + pid)
        rutas[pid] = dict(salida=m["salida"][:40], canal=canal)
    return rutas


def _grupos(rutas):
    grupos=defaultdict(list)
    for pid,rol in zip(IDS,ROLES):
        if rutas and pid in rutas:
            m=rutas[pid]
            grupos[m["salida"],m["canal"]].append(rol)
    return grupos


def _repartir(o,ventanas,inicio,tipo,energia):
    if o["reparto"] is None: return
    grupos=_grupos(o["reparto"])
    if not grupos:
        ventanas[:]=[[] for _ in ventanas]
        return
    base=("arp","pulso","acido","espiral")
    ancla=next((r for r in base if any(r in g for g in grupos.values())),None)
    ultimo={}
    for i,original in enumerate(ventanas):
        if not original: continue
        if o["estilo"] not in ("chillgressive",*darkprog.ESTILOS) and o["adaptar"] and not o["raga"] and tipo not in ("intro","outro","break"):
            # Una voz sostiene el ostinato. Los relevos ocurren en frases completas.
            cima=tipo=="climax"
            disponibles=[]
            for ruta,roles in grupos.items():
                turno=(inicio//8+i//2)%len(roles)
                orden=roles[turno:]+roles[:turno]
                candidatos=[r for r in orden if r in original] or orden
                elegido=candidatos[0]
                if ancla in roles and len(grupos)>1 and i%3!=2:
                    elegido=ancla
                elif "lead" in roles and cima and i%4 in (1,2):
                    elegido="lead"
                elif i%2 and ruta in ultimo and not cima:
                    elegido=ultimo[ruta]
                elif len(roles)>1 and i%2==0 and elegido==ultimo.get(ruta):
                    elegido=next(r for r in orden if r!=elegido)
                ultimo[ruta]=elegido
                disponibles.append(elegido)
            n=len(grupos)
            limite=min(n,max(1,round(n*(.42+.5*energia)),min(2,n)))
            if cima: limite=min(n,max(limite,len(original)))
            if i==0 and not cima and n>=3: limite=max(2,limite-1)
            rot=i%len(disponibles)
            orden=disponibles[rot:]+disponibles[:rot]
            ventanas[i]=sorted(orden,key=lambda r:(r!=ancla,not(cima and r=="lead"),r not in original))[:limite]
            continue
        elegidas=[]
        for roles in grupos.values():
            turno=(inicio//4+i)%len(roles)
            orden=roles[turno:]+roles[:turno]
            elegidas.append(next((r for r in orden if r in original),orden[0]))
        # Mantener la densidad prevista y cubrir los huecos de instrumentos ausentes.
        offset=(inicio//4+i)%len(elegidas)
        orden=elegidas[offset:]+elegidas[:offset]
        ventanas[i]=sorted(orden,key=lambda r:r not in original)[:len(original)]


def _equilibrar_ventanas(plan):
    """Permitir una respuesta de roles melódicos omitidos por las formas nativas.
    No añadir capas; sólo ceder una página que tiene material repetido.
    """
    o=plan["opciones"]
    if not o["adaptar"] or not o["roles_equilibrados"] or not o["reparto"] or o["raga"]:return
    rutas={plan["roles"][pid]:(ruta["salida"],ruta["canal"]) for pid,ruta in o["reparto"].items()}
    veces=Counter(r for sec in plan["secciones"] for vs in sec["ventanas"] for r in vs)
    for rol in ("lead","contra"):
        if rol not in rutas or veces[rol]:continue
        candidatas=sorted((sec for sec in plan["secciones"] if
                            sec["tipo"] in ("groove","build","rise","climax") and
                            not o["secciones"].get(sec["id"])),
                           key=lambda sec:(sec["tipo"]!="climax" if rol=="lead" else sec["tipo"]=="climax",
                                           -sec["compases"]))
        for sec in candidatas:
            hecho=False
            for i,vs in reversed(list(enumerate(sec["ventanas"]))):
                if not vs or i in sec.get("espiral_fondo",[]) or desarrollo._protegida(plan,sec,rol):continue
                misma=[x for x in vs if rutas.get(x)==rutas[rol]]
                opciones=[x for x in (misma or list(reversed(vs))) if
                          (x not in ("lead","contra") or (x=="contra" and rol=="lead") or (x=="lead" and rol=="contra" and sec["tipo"]!="climax"))
                          and veces[x]>1 and not desarrollo._protegida(plan,sec,x)]
                if not opciones:continue
                quitar=opciones[0]
                vs[vs.index(quitar)]=rol;veces[quitar]-=1;veces[rol]+=1
                if i<len(sec["frases"]):
                    f=sec["frases"][i]
                    for k in ("foco","respuesta"):
                        if f[k]==quitar:f[k]=rol
                hecho=True
                break
            if hecho:break


def _frases(o, sid, tipo, energia, ss, ventanas, limite):
    """Cada 4 compases hay una proposición y una respuesta de 2c.
    El pulso no compite por el primer plano. Las demás voces son materiales
    candidatos para orquestar, no capas que necesariamente suenan juntas.
    """
    frases = []
    anterior = None
    # No prometer parejas que el presupuesto de voces no permite.
    for i, original in enumerate(ventanas):
        voces = list(original)
        r = random.Random(semilla(ss, "frase", i))
        otras = [v for v in voces if v != "pulso"]
        if not otras:
            frases.append(dict(tipo="ancla", foco="pulso", respuesta="", aliento=False))
            continue
        # Lead solo como declaración, nunca figura de relleno.
        foco = "lead" if "lead" in otras else next((v for v in otras if v != anterior), otras[0])
        candidatas = [v for v in otras if v != foco and v != "lead"]
        # Si originalmente había un solista, abrir una segunda voz candidata.
        if not candidatas and len(voces) < limite and o["dialogo"] >= 35:
            if foco == "lead":
                pool = ["eco", "contra", "espiral"]
            elif o["estilo"] == "goa":
                pool = ["contra", "arp", "eco", "espiral"]
            elif o["estilo"] == "chillgressive":
                pool = ["eco", "arp", "contra"]
            elif o["estilo"] == "classic":
                pool = ["contra", "acido", "eco"]
            else:
                pool = ["stabs", "acido", "eco"]
            pool = [v for v in pool if v not in voces]
            if pool:
                respuesta = r.choice(pool)
                voces.append(respuesta)
                candidatas.append(respuesta)
        respuesta = r.choice(candidatas) if candidatas else ""
        modo = "llamada" if foco == "lead" else (
            "trenza" if o["estilo"] == "goa" else "llamada" if o["estilo"] == "classic" else "fragmentos")
        # Reposo periódico, antes de sección siguiente, y nunca en mitad de una nota forzada.
        aliento = o["evolucion"] >= 25 and (i % 2 == 1 or i == len(ventanas)-1)
        frases.append(dict(tipo=modo, foco=foco, respuesta=respuesta, aliento=aliento))
        ventanas[i] = voces
        anterior = foco
    return frases


def _prob(seed, *ruta):
    return int(semilla(seed, *ruta)[:12], 16) / float(16**12)


def _orquestar(plan, notas):
    """Capa editorial después del Motor: selecciona ataques existentes y modela articulación.
    Conserva alturas, posiciones y notas de bajo/pad/batería. No crea CC ni mueve
    eventos entre acordes. El foco nunca depende de una fuente MIDI externa.
    """
    o = plan["opciones"]
    ev, dialogo = o["evolucion"]/100, o["dialogo"]/100
    if o["preservar_frases"]:
        return _frases_integras(plan,notas)
    if o["fraseo_musical"]:
        return _frases_musicales(plan, notas)
    if not (ev or dialogo):
        return notas
    result = {pid: list(ns) for pid, ns in notas.items()}
    secciones_por_compas = {b:s for s in plan["secciones"] for b in range(s["desde"],s["desde"]+s["compases"])}
    for pid, rol in zip(IDS, ROLES):
        salida = []
        for t,n,v,d in notas.get(pid, []):
            sec = secciones_por_compas.get(t//96)
            if sec is None:
                salida.append([t,n,v,d]); continue
            local = t-sec["desde"]*96
            ventana, paso = divmod(local,384)
            f = sec["frases"][ventana]
            if rol == "pulso":
                # Mantener el ostinato literal: sin cambiar alturas ni ataques.
                salida.append([t,n,v,d]); continue
            primera = paso < 192
            foco = f["foco"] if primera else f["respuesta"]
            pareja = f["respuesta"] if primera else f["foco"]
            # Variantes por página de frase, no azar de ejecución. El lead se retira
            # después de su proposición; las otras voces pueden entrelazarse.
            u = _prob(sec["seed"], "seleccion", ventana, rol, paso, n)
            if dialogo and f["respuesta"]:
                if rol == foco:
                    conservar = 1.0
                elif rol == pareja:
                    solape = {"goa":.40,"classic":.16,"modern":.12,"chillgressive":.20,"zenon":.12,"dark_minimal":.08}[o["estilo"]]
                    if rol == "lead":
                        if dialogo >= .5:
                            continue
                        solape = 0.
                    conservar = 1-dialogo*(1-solape)
                else:
                    conservar = 1-dialogo*(.65-.3*sec["energia"])
                if u >= conservar:
                    continue
            # Aliento de 1/2 o 1 pulso, más eficaz al cerrar cada 8c.
            if ev and f["aliento"]:
                pausa = 24 if ev >= .65 and rol != "lead" else 12
                if paso >= 384-pausa and u < ev:
                    continue
            if ev:
                # Microdinámica musical en MIDI: 2c crece, 2c responde.
                arco = (paso%192)/192
                acento = (4 if paso%48 == 0 else 1 if paso%24 == 0 else -3)
                v = max(1,min(127,round(v+ev*(acento+6*arco+(5 if rol==foco else -5)))))
                # Acorta solo notas de las voces secundarias, nunca alarga ni cambia su onset.
                factor = 1-ev*(.20 if rol!=foco else .06)
                d = max(1,round(d*factor))
            salida.append([t,n,v,d])
        result[pid] = salida
    if dialogo:
        # Hocket a nivel de semicorchea sobre ataques reales, no sobre la densidad
        # supuesta del generador. Protege el pulso y los acordes de una misma voz.
        slots = defaultdict(set)
        for pid in IDS[1:]:
            for t,*_ in result.get(pid, []):
                slots[t//6].add(pid)
        quitar = defaultdict(set)
        for slot, pids in slots.items():
            if len(pids) < 2:
                continue
            t = slot*6
            sec = secciones_por_compas[t//96]
            ventana,paso = divmod(t-sec["desde"]*96,384)
            f = sec["frases"][ventana]
            foco = f["foco"] if paso < 192 else f["respuesta"]
            respuesta = f["respuesta"] if paso < 192 else f["foco"]
            def prioridad(pid):
                rol = ROLES[IDS.index(pid)]
                return (0 if rol==foco else 1 if rol==respuesta else 2,
                        _prob(sec["seed"],"turno",slot,pid))
            ganador = min(pids,key=prioridad)
            # Permitir un encuentro rítmico ocasional en el primer pulso de cada frase.
            encuentro = paso == 0 and sec["energia"] >= .5
            fuerza = dialogo * (1.0 if o["estilo"]=="goa" else 1.15)
            for pid in sorted(pids-{ganador}):
                if not encuentro and _prob(sec["seed"],"hocket",slot,pid) < fuerza:
                    quitar[pid].add(slot)
        for pid in IDS[1:]:
            result[pid] = [n for n in result.get(pid, []) if n[0]//6 not in quitar[pid]]
    return result


def _frases_integras(plan, notas):
    """El foco cambia de dinámica, no de número de ataques ni de gate."""
    o=plan["opciones"]; result={k:[list(n) for n in v] for k,v in notas.items()}
    por_barra={b:s for s in plan["secciones"] for b in range(s["desde"],s["desde"]+s["compases"])}
    for pid,rol in zip(IDS[1:],ROLES[1:]):
        for n in result.get(pid,[]):
            t=n[0];sec=por_barra.get(t//96)
            if sec is None: continue
            manual=o["secciones"].get(sec["id"],{}).get("voces",{}).get(rol,{})
            if manual.get("familia") not in (None,"","auto") or manual.get("seed") or rol==plan.get("voz_biblioteca"): continue
            ventana,paso=divmod(t-sec["desde"]*96,384)
            f=sec["frases"][ventana] if sec["frases"] else None
            if f and o["dialogo"]:
                foco=f["foco"] if paso<192 else f["respuesta"] or f["foco"]
                factor=1+.0005*o["dialogo"] if rol==foco else 1-.0013*o["dialogo"]
                n[2]=max(1,min(127,round(n[2]*factor)))
    return result


def _frases_musicales(plan, notas):
    """Alternancia por frases/páginas, preserva el patrón rítmico del solista."""
    o=plan["opciones"]; result={k:list(v) for k,v in notas.items()}
    por_barra={b:s for s in plan["secciones"] for b in range(s["desde"],s["desde"]+s["compases"])}
    for pid,rol in zip(IDS[1:],ROLES[1:]):
        salida=[]
        for t,n,v,d in sorted(notas.get(pid,[])):
            sec=por_barra[t//96]; ventana,paso=divmod(t-sec["desde"]*96,384)
            f=sec["frases"][ventana] if sec["frases"] else None
            if f and o["dialogo"]:
                foco=f["foco"] if paso<192 else f["respuesta"] or f["foco"]
                # El lead enuncia una frase completa de dos compases; las trenzas
                # de Goa se sostienen por bloques, sin agujeros aleatorios.
                if rol=="lead" and rol!=foco and not (sec["tipo"]=="climax" and f["foco"]=="lead"): continue
                if rol!=foco and rol!="lead":
                    if rol not in (f["foco"],f["respuesta"]):
                        conservar=1-o["dialogo"]/100*(.45 if o["estilo"]=="goa" else .65)
                        if _prob(sec["seed"],"bloque",ventana,rol,paso//192)>=conservar: continue
                    v=max(1,round(v*.82))
            if o["evolucion"]:
                v=max(1,min(127,v+round(o["evolucion"]/100*(5*(paso%192)/192+2*(paso%24==0)))))
            if rol in ("arp","lead","espiral"):
                # Cuadrícula de semicorchea; sin desplazamiento entre compases.
                t=min((t//96+1)*96-6,((t+3)//6)*6)
                teto=88 if rol=="lead" else 84
                while n>teto: n-=12
            salida.append([t,n,v,d])
        if rol in ("arp","lead","espiral"):
            # Monofonía explícita para hardware; una única nota por ataque.
            unicas={}
            for t,n,v,d in salida:
                if t not in unicas or v>unicas[t][2]: unicas[t]=[t,n,v,d]
            salida=sorted(unicas.values())
            for a,b in zip(salida,salida[1:]): a[3]=max(1,min(a[3],b[0]-a[0]-1))
        result[pid]=salida
    return result


def _transiciones_musicales(plan):
    o=plan["opciones"]; res=[]
    for i,(a,b) in enumerate(zip(plan["secciones"],plan["secciones"][1:])):
        cfg=o["secciones"].get(a["id"],{}); tipo=cfg.get("transicion","auto")
        auto_dark=tipo=="auto" and not cfg.get("fill") and o["estilo"] in darkprog.ESTILOS
        if tipo=="auto" and cfg.get("fill"): tipo="redoble_crash"
        if tipo=="none": continue
        fuerza=o["transiciones"]/100
        if tipo=="auto":
            if a["id"]=="portal" and plan.get("obertura") and not o["entradas_preparadas"]: continue
            if not fuerza: continue
            if o["estilo"] in darkprog.ESTILOS:
                receta=darkprog.frontera(o["estilo"],a,b,o["remates"],fuerza)
                if situaciones_minimal.activo(o):
                    ga,gb=(situaciones_minimal.GROUPS[x["id"]] for x in (a,b))
                    if ga==gb and gb in situaciones_minimal.BASS: receta=None
                    elif b["id"] in ("mantra","memoria"): receta=("redoble_crash",8,"sombra")
                if receta is None: continue
                tipo,pasos_dark,fill_dark=receta
            elif o["estilo"]=="chillgressive":
                if b["tipo"]=="climax": tipo="respiro"
                elif b["tipo"]=="break": tipo="respiro"
                elif b["id"]=="retorno": tipo="respiro"
                elif _prob(a["seed"],"frontera")<fuerza*.35: tipo="respiro"
                else: continue
            elif a["id"]=="portal" and o["entradas_preparadas"]: tipo="redoble_crash"
            elif a.get("arco",{}).get("forma")=="penumbra" and b["id"] in ("descenso","vacio"): tipo="redoble_crash"
            elif a.get("arco",{}).get("forma")=="penumbra" and b["id"]=="memoria": tipo="rise_largo"
            elif a.get("arco",{}).get("forma")=="penumbra" and a["bajo"]==b["bajo"]=="trote": continue
            elif b["tipo"]=="climax": tipo="rise_largo"
            elif o["narrativa"]=="umbral" and not o["raga"] and a["tipo"]=="climax" and b["bajo"]=="offbeat": tipo="redoble_crash"
            elif a.get("arco",{}).get("forma")=="umbral" and a["bajo"]==b["bajo"]=="offbeat": continue
            elif b["tipo"]=="break": tipo="corte_seco"
            elif b["id"] in ("retorno","entrada"): tipo="drop" if b["id"]=="retorno" else "respiro"
            elif a["tipo"]=="climax": tipo="respiro"
            elif o["entradas_preparadas"] and (b["bajo"]!=a["bajo"] or b["energia"]-a["energia"]>=.12
                    or ("lead" in b["ventanas"][0] and "lead" not in a["ventanas"][-1])): tipo="respiro"
            elif _prob(a["seed"],"frontera")<fuerza*.45: tipo="respiro"
            else: continue
        B=b["desde"]*16
        pasos=min(a["compases"]*16,cfg.get("pasos",32 if tipo=="rise_largo" else 4 if tipo in ("drop","corte_seco") else 8 if o["estilo"] in ("chillgressive",*darkprog.ESTILOS) else 16))
        sube=b["energia"]>a["energia"]
        bombo=cfg.get("bombo",auto_dark and b["bajo"]!="none")
        golpe=bool(o["impactos"] and (o["estilo"] not in ("chillgressive",*darkprog.ESTILOS) or cfg.get("transicion","auto")!="auto") and (b["tipo"]=="climax" or b["id"] in ("retorno","entrada") or tipo=="redoble_crash"))
        salen=[IDS[ROLES.index(r)] for r in a["ventanas"][-1] if r not in b["ventanas"][0] and r!="pulso"]
        entran=[IDS[ROLES.index(r)] for r in b["ventanas"][0] if r not in a["ventanas"][-1] and r!="pulso"]
        if o["preservar_frases"]: salen,entran=[],[]
        activos=[IDS[ROLES.index(r)] for r in a["ventanas"][-1] if r not in ("pulso","lead")]
        if o["entradas_preparadas"] and a["id"]=="portal": activos=["pads"]
        fill=cfg.get("fill",("bombo_caja" if b["id"]=="pico1" else "baterista") if tipo=="rise_largo" else "caja")
        if o["entradas_preparadas"] and a["id"]=="portal" and "fill" not in cfg: fill="baterista"
        if auto_dark:
            fill=fill_dark
            pasos=min(a["compases"]*16,cfg.get("pasos",pasos_dark))

        hueco=(["bateria"] if tipo in ("rise_largo","redoble_crash") else ["bajo","bateria",*IDS] if tipo in ("drop","corte_seco") else [])
        if tipo=="rise_largo": hueco.append("bajo")
        nivel_fill=o["nivel_redoble"]
        nivel_caja=o["nivel_caja"]
        if auto_dark:
            # Anticipación: mantener el ritmo de batería y las voces originales.
            # Los ghost hits se superponen sin interrumpir el bombo.
            hueco=["bajo","bateria"] if tipo in ("corte_seco","drop") else ["bajo"] if tipo in ("rise_largo","redoble_crash") or (tipo=="respiro" and (a["bajo"]!=b["bajo"] or a["id"] in ("trenza","contraluz")) and pasos<=8) else []
            nivel_fill=round(nivel_fill*(.85 if o["estilo"]=="zenon" else .75))
            nivel_caja=min(nivel_caja,100)
        enlace=auto_dark and o["ambientacion"]>0 and (tipo in ("drop","corte_seco","rise_largo","redoble_crash") or (tipo=="respiro" and pasos>=8))
        res.append(dict(id=f"yn{B:x}",desde=B-pasos,hasta=B,receta=tipo,
            seed=int(semilla(a["seed"],"transicion",B)[:4],16),on=True,hueco=hueco,
            bateria=dict(on=not (o["estilo"] in ("chillgressive",*darkprog.ESTILOS) and tipo=="respiro" and "fill" not in cfg),pista="bateria",fill=fill,crash=-1,bombo=bombo,
                respiro=cfg.get("respiro_fill",2 if tipo=="rise_largo" else 0),nivel=nivel_fill,**({"nivel_caja":nivel_caja,"nivel_bombo":o["nivel_bombo"]} if auto_dark else {}),voces=["caja","tom"] if fill in ("baterista","mezcla",*darkprog.FILLS) else ["bombo","caja"]),
            fx=dict(on=bool(golpe or enlace),pista="fx" if enlace else "impacto",
                    nota=60+nombre_a_clase(o["tonica"]) if enlace else o["impacto_nota"],
                    cuando="empieza" if enlace else "uno",
                    nivel=round(22+o["ambientacion"]*.36) if enlace else o["nivel_crash"]),
            sinte=dict(on=bool(not auto_dark and sube and activos and tipo not in ("drop","corte_seco")),pista=activos[0] if activos else "",modo="swell"),
            filtro=dict(on=False),
            voces=dict(on=True,sale=[] if auto_dark else salen,entra=[] if auto_dark or golpe else entran,entra_compases=1,puente="pads"),
            densidad=dict(on=False),pivote=dict(on=not auto_dark and (tipo=="rise_largo" or (o["entradas_preparadas"] and a["id"]=="portal")),pista="texturas",de="b")))
    if o["estilo"] in darkprog.ESTILOS and o["transiciones"]>=35:
        for sec in plan["secciones"]:
            cfg=o["secciones"].get(sec["id"],{})
            if cfg.get("transicion","auto")!="auto" or cfg.get("fill") or "bajo" in cfg: continue
            paginas=sec.get("bajo_paginas",[])
            for j,(previo,siguiente) in enumerate(zip(paginas,paginas[1:]),1):
                if previo==siguiente: continue
                B=(sec["desde"]+4*j)*16
                if any(t["desde"]<B and t["hasta"]>B-4 for t in res): continue
                res.append(dict(id=f"bg{B:x}",desde=B-4,hasta=B,receta="respiro",
                    seed=int(semilla(sec["seed"],"relevo_bajo",B)[:4],16),on=True,hueco=["bajo"],
                    bateria=dict(on=False,pista="bateria",fill="sombra",crash=-1,bombo=False,nivel=0,voces=["caja"]),
                    fx=dict(on=False),sinte=dict(on=False),filtro=dict(on=False),voces=dict(on=False),
                    densidad=dict(on=False),pivote=dict(on=False)))
    if o["estilo"] in darkprog.ESTILOS and o["ambientacion"] and o["transiciones"]>=35:
        for sec in plan["secciones"]:
            cfg=o["secciones"].get(sec["id"],{})
            if cfg.get("transicion","auto")!="auto" or cfg.get("fill") or sec["bajo"]=="none": continue
            for B in darkprog.relevos_internos(sec):
                if any(t["desde"]<B and t["hasta"]>B-8 for t in res): continue
                res.append(dict(id=f"mi{B:x}",desde=B-8,hasta=B,receta="respiro",
                    seed=int(semilla(sec["seed"],"microenlace",B)[:4],16),on=True,hueco=[],
                    bateria=dict(on=False,pista="bateria",fill="sombra",crash=-1,bombo=False,nivel=0,voces=["caja"]),
                    fx=dict(on=True,pista="fx",nota=48+nombre_a_clase(o["tonica"]),cuando="empieza",nivel=round(15+o["ambientacion"]*.31)),
                    sinte=dict(on=False),filtro=dict(on=False),voces=dict(on=False),
                    densidad=dict(on=False),pivote=dict(on=False)))
    if o["estilo"] not in ("chillgressive",*darkprog.ESTILOS) and o["entradas_preparadas"] and o["transiciones"]:
        # Anticipar reapariciones principales dentro de secciones. No cortar
        # las secuencias: un swell o pivote durante el compás anterior.
        ultimo=-128
        for sec in plan["secciones"]:
            if sec["id"]=="portal" or sec["bajo"]=="none" or o["secciones"].get(sec["id"],{}).get("transicion")=="none": continue
            for j in range(1,len(sec["ventanas"])):
                anterior,actual=sec["ventanas"][j-1:j+1]
                entran=set(actual)-set(anterior)
                B=(sec["desde"]+4*j)*16
                if not entran.intersection(("lead","acido")) or B-ultimo<128: continue
                if any(t["desde"]<B and t["hasta"]>B-16 for t in res): continue
                p=next((IDS[ROLES.index(r)] for r in anterior if r not in ("pulso","lead")),"pads")
                perc=(_prob(sec["seed"],"entrada",j)<.45)
                res.append(dict(id=f"en{B:x}",desde=B-(2 if perc else 16),hasta=B,receta="redoble_crash" if perc else "respiro",
                    seed=int(semilla(sec["seed"],"entrada",B)[:4],16),on=True,hueco=["bateria"] if perc else [],
                    bateria=dict(on=perc,pista="bateria",fill="caja",crash=-1,bombo=False,respiro=0,nivel=round(o["nivel_redoble"]*.65),voces=["caja"]),
                    fx=dict(on=False),sinte=dict(on=not perc,pista=p,modo="swell"),filtro=dict(on=False),
                    voces=dict(on=False),densidad=dict(on=False),pivote=dict(on=not perc,pista="texturas",de="a")))
                ultimo=B
    return sorted(res,key=lambda t:t["desde"])


def _plan_transiciones(plan):
    """Recetas nativas de Estudio, editables y no destructivas; sin CC por defecto."""
    o=plan["opciones"]
    secciones=plan["secciones"]
    if not o["usar_transiciones"]: return []
    if o["fraseo_musical"] or o["estilo"] in ("chillgressive",*darkprog.ESTILOS): return _transiciones_musicales(plan)
    res=[]
    def crear(sec, final, receta, pasos, fill, siguiente, micro=False):
        inicio=final-min(pasos,sec["compases"]*16)
        if receta in ("drop","corte_seco"): hueco=list(IDS+AUX)
        elif receta=="respiro": hueco=["bajo","bateria"]
        else: hueco=["bateria"] if micro else ["bajo","bateria"]
        entra=[]
        if siguiente:
            antes=set(sec["ventanas"][-1])
            entra=[IDS[ROLES.index(r)] for r in siguiente["ventanas"][0] if r not in antes]
        # Un respiro hacia un break sin bombo nunca inyecta bombo en el uno.
        bombo=not micro and o["secciones"].get(sec["id"],{}).get("bombo",False)
        return dict(id=f"yn{final:x}",desde=inicio,hasta=final,receta=receta,
                    seed=int(semilla(sec["seed"],"transicion",final)[:4],16),on=True,hueco=hueco,
                    bateria=dict(on=True,pista="bateria",fill=fill,crash=-1,
                                 bombo=bombo,respiro=0 if micro else o["secciones"].get(sec["id"],{}).get("respiro_fill",0),nivel=o["nivel_redoble"],voces=["caja","tom"] if fill in ("baterista","mezcla") else ["bombo","caja"]),
                    fx=dict(on=False),sinte=dict(on=False),filtro=dict(on=False),
                    voces=dict(on=receta not in ("drop","corte_seco") and bool(entra),entra=entra,entra_compases=1,
                               puente="pads" if receta=="respiro" else ""),
                    densidad=dict(on=False),pivote=dict(on=False))
    for i,sec in enumerate(secciones[:-1]):
        sig=secciones[i+1]
        cfg=o["secciones"].get(sec["id"],{})
        tipo=cfg.get("transicion","auto")
        if tipo=="auto" and cfg.get("fill"): tipo="redoble_crash"
        strength=o["transiciones"]/100
        final=(sec["desde"]+sec["compases"])*16
        if tipo=="auto":
            if sec["id"]=="portal" and plan.get("obertura"): continue
            if strength==0: tipo="none"
            elif sig["tipo"]=="climax": tipo="rise_largo"
            elif sig["tipo"]=="break": tipo="corte_seco"
            elif sig["id"]=="retorno": tipo="drop"
            elif sig["tipo"]=="bajada": tipo="respiro" if _prob(sec["seed"],"transicion")<strength else "none"
            elif _prob(sec["seed"],"transicion")<strength*.8: tipo="redoble_crash"
            else: tipo="none"
        pasos=cfg.get("pasos", 32 if tipo=="rise_largo" else 8 if tipo in ("drop","corte_seco") else 16)
        fill=cfg.get("fill","redoble" if tipo=="rise_largo" else "caja" if o["estilo"]=="goa" else "baterista")
        if tipo!="none":
            res.append(crear(sec,final,tipo,pasos,fill,sig))
        # Microfills de medio compás antes de una nueva voz. No en breaks y
        # nunca en el área de la transición larga de salida.
        if strength>=.35 and sec["bajo"]!="none":
            for j in range(1,len(sec["ventanas"])):
                if j%2==0 or not set(sec["ventanas"][j])-set(sec["ventanas"][j-1]): continue
                punto=(sec["desde"]+4*j)*16
                if punto>=final-pasos: continue
                if _prob(sec["seed"],"microfill",j)<strength*.55:
                    res.append(crear(sec,punto,"redoble_crash",4 if o["estilo"]=="modern" else 8,
                                     "caja" if o["estilo"]=="goa" else "baterista",None,True))
    return sorted(res,key=lambda t:t["desde"])

def planificar(datos):
    o = opciones(datos)
    base = list(BASE)
    pg=o["perfil_goa"]
    if pg: base=[(*q[:3],peso,*q[4:]) for q,peso in zip(base,perfiles_goa.PESOS[pg])]
    chill=o["estilo"]=="chillgressive"
    dark=o["estilo"] in darkprog.ESTILOS
    dark_anteriores=[]
    indices={q[0]:i for i,q in enumerate(BASE)}
    if dark: base=[(*q[:3],peso,*q[4:]) for q,peso in zip(base,darkprog.PESOS_ZEN if o["estilo"]=="zenon" else darkprog.PESOS)]
    if chill: base=[(*q[:3],peso,*q[4:]) for q,peso in zip(base,chillgressive.PESOS)]
    if o["climax"] == 1:
        base = [q for q in base if q[0] not in ("retorno","contraluz","memoria","pico2")]
    longitudes = _duraciones(base, o["compases"], o["seed"])
    # Minimal: el primer groove llega pronto. No ampliar la introducción
    # proporcionalmente a la duración; distribuir las páginas recuperadas
    # entre capítulos posteriores (cada uno contiene frases de 4–16c).
    if dark and not o["raga"] and not o["intro_compases"] and o["narrativa"] not in ("umbral","penumbra"):
        limites={"portal":8,"entrada":12,"trenza":16}
        paginas=0
        for i,q in enumerate(base):
            if q[0] in limites and longitudes[i]>limites[q[0]]:
                paginas+=(longitudes[i]-limites[q[0]])//4
                longitudes[i]=limites[q[0]]
        destino=[i for i,q in enumerate(base) if q[0] not in (*limites,"vacio","salida")]
        for j in range(paginas):
            longitudes[destino[j%len(destino)]]+=4
    # Duración explícita de portal, manteniendo total y al menos 4c por sección.
    if o["intro_compases"]:
        objetivo=min(o["intro_compases"],o["compases"]-4*(len(base)-1))
        resto=o["compases"]-objetivo
        longitudes=[objetivo]+_duraciones(base[1:],resto,o["seed"])
    umbral=o["narrativa"]=="umbral" and not o["raga"]
    penumbra=o["narrativa"]=="penumbra" and not o["raga"]
    if penumbra and o["compases"]==240 and o["climax"]==2 and o["intro_compases"] in (0,16):
        longitudes=[16,16,16,16,24,8,16,16,32,24,32,8,8,8]
    if umbral and o["compases"]==176 and o["climax"]==2 and o["intro_compases"] in (0,16):
        longitudes=[16,16,16,16,16,12,8,8,4,8,32,8,8,8]
    if dark:
        # El reparto de capítulos en temas largos sigue respetando el
        # límite de 64c por clip/sección, incluida la opción de un clímax.
        sobrantes=sum(max(0,l-64)//4 for l in longitudes)
        longitudes=[min(64,l) for l in longitudes]
        for _ in range(sobrantes):
            i=min((i for i in range(1,len(base)) if longitudes[i]<64),
                  key=lambda i:(longitudes[i],-base[i][3],i))
            longitudes[i]+=4
    partes = []
    inicio = 0
    for q, largo in zip(base, longitudes):
        sid, nombre, tipo, _, energia, bajo, armonia, beat, ventanas = q
        ajuste = o["secciones"].get(sid, {})
        ss = ajuste.get("seed") or semilla(o["seed"], "seccion", sid)
        espiral_fondo=[]
        if chill:
            nombre,energia,bajo,armonia,beat,_,_=chillgressive.ESCENAS[sid]
        if dark:
            nombre,energia,bajo,armonia,beat,_,_=darkprog.escena(o["estilo"],indices[sid],sid,tipo)
            if situaciones_minimal.activo(o): bajo,beat=situaciones_minimal.escena(o["estilo"],sid,bajo,beat)
        if o["estilo"] == "classic":
            if beat == "goa": beat = "psy"
            if sid == "pico2": armonia = "pad_guia"
            if sid == "contraluz": bajo = "offbeat"
        elif o["estilo"] == "modern":
            if beat == "goa": beat = "rolling"
            if sid in ("portal","vacio"): beat = "medio_tiempo"
            if sid == "pico1": armonia = "solo_pad"
            if sid == "pico2": armonia = "pad_guia"
            if sid == "entrada": bajo = "rolling"
        if o["climax"] == 1 and sid == "pico1" and o["estilo"] == "goa":
            armonia = "viaje"
        if pg:
            bajo,armonia=perfiles_goa.BASES[pg].get(sid,(bajo,armonia))
            if pg=="new" and tipo in ("groove","build","rise"): beat="rolling"
        # Sa estable: el color modal no se transpone con cada acorde del pad.
        if o["raga"]:
            armonia="solo_pad"
            if sid in ("portal","vacio"): ventanas=("a","e","pl","o")
            elif sid in ("mantra","memoria"): ventanas=("pl","pc","po","pa","pxs","pce")
            elif sid in ("entrada","retorno"): ventanas=("p","pa","pc","po")
        if umbral:
            ultimo="pico2" if o["climax"]==2 else "pico1"
            armonia="viaje" if sid==(o["viaje_climax"] or ultimo) else "solo_pad"
            bajo=("none" if sid in ("portal","memoria","salida") else
                  "offbeat" if sid in ("descenso","vacio","retorno","contraluz") else "rolling")
            if sid=="vacio": beat="minimal"
            if sid=="memoria": beat="sin_bombo"
        if penumbra:
            final="pico2" if o["climax"]==2 else "pico1"
            armonia="viaje" if sid==(o["viaje_climax"] or final) else "solo_pad"
            bajo=("none" if sid in ("portal","descenso","salida") else
                  "trote" if sid in ("vacio","retorno","contraluz") else "rolling")
            beat={"descenso":"sin_bombo","vacio":"minimal","retorno":"psy","salida":"sin_bombo"}.get(sid,beat)
        if o["viaje_climax"]==sid: armonia="viaje"
        # Las formas autorales pueden seguir en modo anterior. En dirección
        # estable el perfil Goa conserva su propio groove salvo decisión manual.
        if o["direccion_estable"] and pg and not o["raga"]:
            bajo=perfiles_goa.BASES[pg].get(sid,(bajo,armonia))[0]
            if pg=="clasico" and tipo in ("groove","build","rise","climax"):beat="goa"
        armonia = ajuste.get("armonia", armonia)
        bajo = ajuste.get("bajo", bajo)
        ventanas_res = []
        # Primer statement en cada build; clímax usa frases cortas y responde con otra voz.
        max_voces = 2 + int(o["complejidad"] / 35) + (1 if tipo == "climax" else 0)
        for i in range(largo // 4):
            ventana = ventanas[i % len(ventanas)]
            if "l" in ventana and i >= len(ventanas) and not (o["fraseo_musical"] and tipo=="climax" and i%len(ventanas)==2 and i<2*len(ventanas)):
                ventana = ventana.replace("l", "e")
            voces = [CODIGOS[k] for k in ventana]
            if o["hipnosis"] >= 65 and bajo != "none" and "pulso" not in voces:
                voces.insert(0, "pulso")
            if o["complejidad"] >= 75 and tipo in ("build","climax") and i % 2:
                voces.append("espiral" if i % 4 == 1 else "stabs")
            voces = list(dict.fromkeys(voces))[:max_voces]
            ventanas_res.append(voces)
        if chill and not o["raga"]:
            ventanas_res=chillgressive.ventanas(sid,largo,o["complejidad"],ss)
            max_voces=max(1,max(map(len,ventanas_res)))
        if pg and not o["raga"]:
            ventanas_res=perfiles_goa.ventanas(pg,sid,largo,o["complejidad"],ss)
        if dark and not o["raga"]:
            ventanas_res,dark_anteriores=(situaciones_minimal.ventanas(o["estilo"],sid,largo,ss,o["reparto"],dark_anteriores,o["complejidad"],ROLES) if situaciones_minimal.activo(o) else darkprog.ventanas(o["estilo"],indices[sid],largo,ss,o["reparto"],dark_anteriores,o["complejidad"],ROLES))
            frases=[]
            for vs in ventanas_res:
                foco="lead" if "lead" in vs else next((v for v in vs if v!="pulso"),vs[0])
                frases.append(dict(tipo="microscopia",foco=foco,respuesta=next((v for v in vs if v!=foco),""),aliento=True))
            # Mantener el reparto original y sus frases. La espiral de fondo
            # ocupa sólo huecos de un pasaje, sin modificar los relevos posteriores.
            if not situaciones_minimal.activo(o) and sid==("retorno" if o["estilo"]=="zenon" and o["climax"]==2 else "vacio"):
                espiral_fondo=darkprog.fondo(ventanas_res,o["estilo"],o["reparto"],ROLES)
        elif o["raga"] and o["raga_narrativa"] and armonia=="solo_pad":
            ventanas_res=raga_narrativa.ventanas(sid,largo,o["complejidad"])
            frases=[]
            for vs in ventanas_res:
                otras=[v for v in vs if v!="pulso"]
                foco="lead" if "lead" in otras else otras[0] if otras else "pulso"
                respuesta=next((v for v in otras if v!=foco),"")
                frases.append(dict(tipo="narrativa",foco=foco,respuesta=respuesta,aliento=True))
        else:
            frases = _frases(o,sid,tipo,energia,ss,ventanas_res,max_voces) if o["evolucion"] or o["dialogo"] else []
        if o["reparto"] is not None and not (dark and not o["raga"]):
            _repartir(o,ventanas_res,inicio,tipo,energia)
            for f,vs in zip(frases,ventanas_res):
                if f["foco"] not in vs: f["foco"]=next(iter(vs),"")
                if f["respuesta"] not in vs or f["respuesta"]==f["foco"]:
                    f["respuesta"]=next((v for v in vs if v!=f["foco"]),"")
        # Pulso y lead identifican al tema. Respuestas y adornos derivan de la sección.
        seeds = {r: semilla(o["seed"], "motivo", r) if r in ("pulso","lead","contra")
                 else semilla(ss, "voz", r) for r in ROLES}
        if o["hipnosis"] < 40 and sid not in ("mantra","memoria"):
            seeds["contra"] = semilla(ss, "voz", "contra")
        camino = "0 2 4 3 1 0" if o["estilo"] == "goa" else "0 0 -2 1"
        if o["psicodelia"] >= 90:
            camino = "0 2 3 5 4 0" if o["estilo"] == "goa" else "0 -1 0 2"
        if umbral: camino="0 1 0 -1 0 -2 1 0"
        if penumbra: camino="0 -1 -2 0 3 -2 -1 0"
        if ajuste.get("viaje"): camino=ajuste["viaje"]
        progresion="i_bII"
        if o["armonia_variada"]:
            if o["estilo"]=="goa":
                progresion={"portal":"drone_modal","mantra":"i_bII_bIII_bII","pico1":"i_v_bVI_iv","vacio":"andaluza","memoria":"i_bVII_bVI_bVII","fragmentos":"i_bIII_bII_i"}.get(sid,"pedal_iv")
            else:
                progresion={"vacio":"i_v_bVI_bVII","pico1":"i_iv_bVI_bIII","pico2":"i_bVI_bVII","memoria":"i_bII_bVII_i"}.get(sid,"i_bII")
        if pg and o["armonia_variada"]:
            progresion=perfiles_goa.PROGRESIONES[pg].get(sid,progresion)
        if o["raga"]:
            progresion={"portal":"pedal_sa","entrada":"pedal_sa","vacio":"pedal_sa","mantra":"pedal_iv","memoria":"i_bII","pico1":"i_v","pico2":"i_iv_bII_i","salida":"pedal_sa"}.get(sid,"pedal_iv")
        if umbral or penumbra: progresion="pedal_sa"
        if dark and not o["raga"]:
            progresion=darkprog.escena(o["estilo"],indices[sid],sid,tipo)[5] if o["armonia_variada"] else "pedal_sa"
        if chill and not o["raga"]:
            progresion=chillgressive.ESCENAS[sid][5] if o["armonia_variada"] else "pedal_iv"
        perfiles={}
        for rol,pool in (chillgressive.FAMILIAS if chill else FIGURAS_ROL).items():
            if o["acompanamiento"] and _prob(ss,"familia",rol) < o["acompanamiento"]/100:
                candidatas=tuple(x for x in pool if x!="tresillo") if o["rejilla_recta"] else pool
                perfiles[rol]=random.Random(semilla(ss,"familia",rol)).choice(candidatas)
        for rol,v in ajuste.get("voces",{}).items():
            if "seed" in v: seeds[rol]=v["seed"]
            if v.get("familia") and v["familia"]!="auto": perfiles[rol]=v["familia"]
        partes.append(dict(id=sid, nombre=nombre, tipo=tipo, desde=inicio, compases=largo,
                           energia=energia, bajo=bajo, armonia=armonia, viaje=camino, progresion=ajuste.get("progresion",progresion), cada=ajuste.get("cada",16 if dark else chillgressive.ESCENAS[sid][6] if chill else 4), perfiles=perfiles,
                           beat=beat, seed=ss, seeds=seeds, seed_bateria=semilla(ss,"bateria"),
                           seed_bajo=semilla(o["seed"],"bajo"), seed_pad=semilla(o["seed"],"pad"),
                           seed_dialogo=semilla(ss,"dialogo"), ventanas=ventanas_res, frases=frases))
        if chill: partes[-1]["acorde"]="menor_add9"
        if dark:
            partes[-1]["acorde"]="quintas"
            partes[-1]["arco_minimal"]=darkprog.ARCOS[indices[sid]]
            partes[-1]["capitulo_minimal"]=darkprog.fm.CAPITULOS[sid]
            if not o["raga"]:
                partes[-1]["bajo_paginas"]=darkprog.bajo_paginas(o["estilo"],sid,largo,bajo,"bajo" in ajuste,ss)
                if situaciones_minimal.activo(o):
                    partes[-1]["situacion_minimal"]=situaciones_minimal.GROUPS[sid]
                    partes[-1]["bajo_paginas"]=[bajo if "bajo" in ajuste else situaciones_minimal.familia(o["estilo"],sid,bajo)]*(largo//4)
            if espiral_fondo: partes[-1]["espiral_fondo"]=espiral_fondo
        if penumbra and o["color_tonal"]=="auto":
            partes[-1]["escala"]=("menor_armonica" if sid in ("portal","entrada","trenza","mantra","pico1","disolucion","salida")
                                   else "frigio" if sid in ("descenso","vacio","retorno","contraluz") else "menor")
        if umbral and armonia=="viaje" and o["escala"]=="menor":
            partes[-1]["escala"]="frigio"
        inicio += largo
    plan = {"version": VERSION, "opciones": o, "secciones": partes,
            "roles": dict(zip(IDS, ROLES))}
    candidatas=[r for r,tp in TIPO_BIB_ROL.items() if o["perfil_biblioteca"].get(tp,[0])[0]]
    if o["reparto"] is not None:
        candidatas=[r for r in candidatas if IDS[ROLES.index(r)] in o["reparto"]]
    seleccion=o["voz_biblioteca"]
    plan["voz_biblioteca"]=(random.Random(semilla(o["seed"],"voz_biblioteca")).choice(candidatas)
                           if seleccion=="auto" and candidatas else seleccion if seleccion in candidatas else "")
    if not o["peso_biblioteca"]: plan["voz_biblioteca"]=""
    if dark: plan["motivo_dark"]=darkprog.motivo(o["seed_riff"] or o["seed"],o["estilo"])
    if chill: plan["motivos_chillgressive"]=chillgressive.motivos(o["seed_riff"] or o["seed"])
    if pg and not o["raga"]: plan["motivos_goa"]=perfiles_goa.motivos(o["seed"],pg,o["color_tonal"]!="anterior")
    if o["raga"] and o["raga_narrativa"]:
        plan["motivos_raga"]=raga_narrativa.motivos(o["raga"],o["seed"])
    intro=None if o["obertura_tipo"]=="motivo" else obertura.plan_estudio(o,partes[0])
    if intro:
        plan["obertura"]=intro
    if chill or dark or o["narrativa"]=="anterior":_equilibrar_ventanas(plan)
    for sec in partes:
        sec["desarrollo"]=desarrollo.paginas(plan,sec)
        if dark and not o["raga"]:
            sec["desarrollo"]=[dict(desde=sec["desde"]+4*i,foco=vs[0],respuesta=vs[1] if len(vs)>1 else "",
                                    operacion="relevo" if i==0 or vs!=sec["ventanas"][i-1] else "sostener",
                                    arco="micro",fuerza=0,recuerdo=False) for i,vs in enumerate(sec["ventanas"])]
    if not chill and not dark: narrativa.planificar(plan)
    from . import direccion_musical
    direccion_musical.preparar_arcos(plan)
    for sec in partes:
        if sec.get("arco",{}).get("material_nativo"):
            sec["desarrollo"]=desarrollo.paginas(plan,sec)
    plan["transiciones"] = _plan_transiciones(plan)
    if o["estilo"] in darkprog.ESTILOS:
        from . import enlaces_minimal
        plan["enlaces_minimal"]=enlaces_minimal.planificar(plan)
        enlaces_minimal.integrar(plan)
    if o["kit_fills"]:
        for tr in plan["transiciones"]:
            cb=tr["bateria"]
            cb.update(pista="impacto",nivel_caja=o["nivel_caja"],nivel_bombo=o["nivel_bombo"])
            if dark and cb["fill"] in darkprog.FILLS:
                tramo=next(s for s in partes if s["desde"]*16<tr["hasta"]<=(s["desde"]+s["compases"])*16)
                ajuste=o["secciones"].get(tramo["id"],{})
                cb.update(bombo=ajuste.get("bombo",False),nivel_caja=min(cb["nivel_caja"],100))
            if not (dark and cb["fill"] in darkprog.FILLS) and o["remates"] and cb["on"] and tr["receta"] in ("redoble_crash","rise_largo"):
                tramo=next(s for s in partes if s["desde"]*16<tr["hasta"]<=(s["desde"]+s["compases"])*16)
                ajuste=o["secciones"].get(tramo["id"],{})
                interno=tr["hasta"]!=(tramo["desde"]+tramo["compases"])*16
                if interno or "pasos" not in ajuste:
                    largo=16 if interno else (32 if tr["receta"]=="rise_largo" else 24)
                    tr["desde"]=max(tramo["desde"]*16,tr["hasta"]-largo)
                if interno or "fill" not in ajuste:
                    cb["fill"]="mezcla" if interno else "baterista"
                    cb["voces"]=["caja","tom"]
                cb.update(nivel=o["nivel_redoble"],respiro=ajuste.get("respiro_fill",0))
                if o["impactos"]:
                    cb.update(crash=o["impacto_nota"],nivel_crash=o["nivel_crash"])
            # También permitir pasar a Mezcla o Baterista desde el editor nativo.
            if any(f["papel"]=="tom" for f in o["junto"]["filas"]):
                tr["bateria"]["voces"]=["caja","tom"]
            if tr["fx"].get("on") and tr["fx"].get("pista")=="impacto" and tr["fx"].get("cuando")=="uno":
                tr["bateria"].update(crash=o["impacto_nota"],nivel_crash=o["nivel_crash"])
                tr["fx"]["on"]=False
            if "bateria" in tr["hueco"] and "impacto" not in tr["hueco"]:
                tr["hueco"].append("impacto")
    elif o["reparto"] is not None:
        for tr in plan["transiciones"]:
            if not dark:
                tr["bateria"]["on"]=False
                tr["fx"]["on"]=False
    if o["rejilla_recta"]:
        for tr in plan["transiciones"]:tr["bateria"]["recta"]=True
    return plan


def validar_meta(datos):
    # Metadatos del plan original, no intentan representar las ediciones posteriores de clips.
    if not isinstance(datos, dict) or datos.get("version") not in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, VERSION):
        return None
    try:
        if not datos.get("opciones", {}).get("seed"):
            return None
        opciones_guardadas = dict(datos["opciones"])
        if datos["version"] == 1:
            opciones_guardadas.setdefault("evolucion",0)
            opciones_guardadas.setdefault("dialogo",0)
        if datos["version"] < 3:
            for k in ("acompanamiento","transiciones","ambientacion"):
                opciones_guardadas.setdefault(k,0)
            opciones_guardadas.setdefault("armonia_variada",False)
        if datos["version"] < 4:
            for k in ("fraseo_musical","inspiracion_biblioteca","impactos"):
                opciones_guardadas.setdefault(k,False)
            opciones_guardadas.setdefault("perfil_biblioteca",{})
        if datos["version"]<6: opciones_guardadas.setdefault("raga_narrativa",False)
        if datos["version"]<7: opciones_guardadas.setdefault("desarrollo",0)
        if datos["version"]<8: opciones_guardadas.setdefault("perfil_goa","")
        if datos["version"]<9:
            opciones_guardadas.setdefault("preservar_frases",False)
            opciones_guardadas.setdefault("obertura_tipo","anterior")
        if datos["version"]<10:
            opciones_guardadas.setdefault("color_tonal","anterior")
            opciones_guardadas.setdefault("bajo_definido",False)
        if datos["version"]<11:
            for k in ("lead_hibrido","rejilla_recta","entradas_preparadas"):
                opciones_guardadas.setdefault(k,False)
            opciones_guardadas.setdefault("intro_compases",0)
        if datos["version"]<12: opciones_guardadas.setdefault("minimal_situaciones",False)
        if datos["version"]<13: opciones_guardadas.setdefault("pads_cohesivos",False)
        if datos["version"]<14: opciones_guardadas.setdefault("roles_equilibrados",False)
        if datos["version"]<15:
            opciones_guardadas.setdefault("direccion_estable",False)
            opciones_guardadas.setdefault("calibracion_midi",False)
        return planificar(opciones_guardadas)
    except (ValueError, TypeError, KeyError, AttributeError):
        return None


def _perfil(s, plan, sec, i):
    o = plan["opciones"]
    estilo, figura, ciclo, dens, gate, octava, registro = PROFILES[o["estilo"]][i]
    rol = ROLES[i]
    nuevo = sec["perfiles"].get(rol)
    if nuevo:
        if nuevo == "acido": estilo,figura,ciclo="acido","auto",0
        elif nuevo in ("pedal","ciclo","acordes"): estilo,figura,ciclo="clasico",nuevo,5 if nuevo=="ciclo" else 0
        else: estilo,figura,ciclo="psytrance",nuevo,0
    hip, psic, comp = (o[k]/100 for k in ("hipnosis","psicodelia","complejidad"))
    s.update(nombre=rol, activa=rol in sec["ventanas"][0], estilo=estilo, figura=figura,
             ciclo=ciclo, densidad=max(.25,min(1.,dens*(.8+.35*comp))), gate=gate, octava=octava,
             octava_mano=0, registro=registro, seed=sec["seeds"][rol], ancla="", genero=ESTILOS[o["estilo"]][0],
             armonia="general", largo=16, frase=4, posicion="offbeat" if estilo=="rolling" else "todos",
             pedal=.55+.35*hip if rol=="pulso" else .50, huecos=.63 if rol in ("contra","arp","eco","stabs") else .38,
             variar=(1-hip)*.45 if rol=="pulso" else .15+.40*psic,
             mutacion=(1-hip)*.16 if rol=="pulso" else .02+.10*psic, mutar_cada=8,
             operadores=.25*psic if sec["tipo"] in ("climax","rise") and rol!="pulso" else 0,
             operador_frase=4, deslices=0, slide=0, eco="no", poli=False, canon=False,
             velocidad=96 if rol=="lead" else 85, acento=104, complementar=0, complementa="",
             separar=False, filtro=False, director=False, sigue_energia=False, lfo=False, lfo2=False,
             programa=0, disparo=0)
    if rol=="pulso" and o["estilo"]=="goa":
        if o["color_tonal"]!="anterior" and not o["raga"]:
            s.update(estilo="clasico",figura="pedal",ciclo=0,pedal=.86)
        s.update(poli=True, poli_ritmo=16, poli_notas=5, poli_avance="nota")
    if rol in ("eco","espiral") and o["psicodelia"]>=50:
        s.update(corrimiento=2 if rol=="eco" else 1)
    if o["fraseo_musical"] and not o["preservar_frases"] and rol in ("lead","arp","espiral"):
        s.update(octava=1, variar=.07 if rol=="lead" else .12, mutacion=0, operadores=0,
                 gate=.55 if rol=="lead" else .43, deslices=0, slide=0)
    if o["estilo"] not in ("chillgressive",*darkprog.ESTILOS) and o["fraseo_musical"] and rol=="lead" and not nuevo:
        s.update(estilo="psytrance",figura="melodia",ciclo=0,densidad=.76,huecos=.30)
    if o["rejilla_recta"] and not o["raga"] and s["estilo"]=="psytrance" and s["figura"]=="auto":
        s["figura"]="riff" if rol!="stabs" else "puntillo"
    tipo_bib=TIPO_BIB_ROL.get(rol) if rol==plan.get("voz_biblioteca") else None
    ref=o["perfil_biblioteca"].get(tipo_bib)
    if ref and ref[0] and o["peso_biblioteca"]:
        peso=o["peso_biblioteca"]/100
        # Influencia parcial: el generador nativo conserva alturas, armonía y seed.
        s["densidad"]=max(.25,min(1,(1-.40*peso)*s["densidad"]+.40*peso*ref[1]/100))
        s["huecos"]=max(.15,min(.85,(1-.3*peso)*s["huecos"]+.3*peso*(1-ref[1]/100)))
        if rol not in ("lead","arp","espiral"):
            s["registro"]=1 if ref[3]<15 and _prob(sec["seed"],"registro_bib",rol)<peso*.5 else s["registro"]
        if rol in ("arp","espiral") and ref[4]>=70:
            s.update(variar=(1-peso)*s["variar"]+peso*min(s["variar"],.06),mutacion=(1-peso)*s["mutacion"],operadores=(1-peso)*s["operadores"])
        # Riffs de una clase de nota: ostinatos rítmicos; no convertirlos en leads.
        # Solo familias automáticas (el override del músico tiene prioridad).
        manual=o["secciones"].get(sec["id"],{}).get("voces",{}).get(rol,{}).get("familia")
        if rol=="contra" and ref[5]<=17 and not manual and _prob(sec["seed"],"riff_pedal")<.65*peso:
            s.update(estilo="clasico",figura="pedal",ciclo=0,registro=1,variar=.08,mutacion=0,pedal=.88)
        if rol in ("contra","eco") and not nuevo and not manual and ref[2]>70 and ref[5]>17 and _prob(sec["seed"],"puntillo_bib",rol)<peso*.5:
            s.update(estilo="psytrance",figura="puntillo")
        if rol in ("contra","arp","lead","eco","stabs","espiral"):
            s["gate"]=max(.25,min(.85,(1-.2*peso)*s["gate"]+.2*peso*ref[6]/100))
    if o["raga"] and rol in ("lead","eco","contra"):
        s.update(raga=o["raga"],ornamentos=o["ornamentos"]/100)
        manual=o["secciones"].get(sec["id"],{}).get("voces",{}).get(rol,{}).get("familia")
        if rol in ("lead","eco") and not manual:
            s.update(estilo="clasico",figura="ciclo" if rol=="lead" else "pedal",ciclo=5 if rol=="lead" else 0,
                     registro=1,octava=1,gate=.82 if rol=="lead" else .67,variar=.04,mutacion=0,
                     operadores=0,remate=.7,frase=4 if sec["tipo"]=="climax" else 2,velocidad=91 if rol=="lead" else 79)
    cantidad=len(_grupos(o["reparto"]))
    if o["estilo"] not in ("chillgressive",*darkprog.ESTILOS) and o["adaptar"] and cantidad and not o["raga"] and not desarrollo._protegida(plan,sec,rol):
        if cantidad<=2:
            s.update(densidad=min(1,s["densidad"]*(1.22 if cantidad==1 else 1.10)),
                     huecos=min(s["huecos"],.22 if cantidad==1 else .36),frase=4)
        elif cantidad>=5 and rol in ("eco","stabs","contra"):
            s.update(velocidad=74,acento=90)
    if o["estilo"]=="chillgressive" and not o["raga"]:
        s.update(velocidad=83 if rol=="lead" else 73, acento=91, frase=8, mutar_cada=8,
                 operadores=0, mutacion=min(.05,s["mutacion"]), gate=gate)
    if rol=="lead" and sec["id"] in ("mantra","memoria"):
        s.update(variar=0, mutacion=0, operadores=0)


def config_simulada(plan):
    """Config de simulación propia, independiente del hardware y del proyecto abierto."""
    o = plan["opciones"]
    c = config.normalizar({})
    c["entrada"].update(canal_disparo=2,nota_maxima=0,raiz_fija=False)
    c["ruteo"]["octavas"] = ""
    c["forma"].update(variacion=0,rotacion=False,piloto=False,modo_energia=False)
    for k in ("fx","texturas","looper","tocado","obertura","kit","dialogo"):
        if "activo" in c[k]: c[k]["activo"] = False
    c["secuencia"] = []
    for i,pid in enumerate(IDS):
        s = config.fabrica_secuencia({})
        s.update(salida=pid,canal=i+1,nombre=ROLES[i],disparo=0)
        c["secuencia"].append(s)
    for i,pid in enumerate(("bajo","pads","llamada","respuesta","fx","texturas"), 9):
        c[pid].update(salida=pid,canal=i,disparo=0,programa=0)
    c["musica"].update(tonica=o["tonica"],escala=o["escala"],genero=ESTILOS[o["estilo"]][0],
                       conjunto="solo_pad",seguir_pads=False,armonia="libre",anticipar=False)
    c["armonia_tema"] = dict(c["musica"])
    c["vinculo"].update(activo=True,roles="contra:contrapunto,arp:textura,lead:protagonista,acido:melodico,eco:contrapunto,stabs:textura,espiral:melodico",
                        seed=semilla(o["seed"],"vinculo"),estilo="",registro=0,desfase=0,contrario=0,parentesco=0,
                        densidad=0,entrelazado=0 if o["preservar_frases"] else .18+.30*o["psicodelia"]/100,encuentro=0 if o["preservar_frases"] else .1,hocket=0 if o["preservar_frases"] else .03,turnos=0 if o["preservar_frases"] else .12)
    c["parte"], c["escena"] = [], []
    base = copy.deepcopy(c)
    for j,sec in enumerate(plan["secciones"]):
        d = copy.deepcopy(base)
        d["forma"]["energia"] = sec["energia"]
        modo = sec["armonia"]
        d["musica"].update(escala=sec.get("escala",o["escala"]),conjunto="motores" if modo=="pad_guia" else modo,seguir_pads=modo=="pad_guia",
                           armonia="libre" if modo=="solo_pad" else "guiada",
                           viaje=sec["viaje"],viaje_cada=sec["cada"],viaje_pads="quintas",
                           voces=";".join(VIAJE_VOCES),viaje_cromatico=False)
        d["pads"].update(activo=True,suenan=True,base="nota",acorde=sec.get("acorde","quintas"),progresion=sec["progresion"],
                         cambia_cada=sec["cada"],azar=False,variacion=0,suspensiones=0,octava=1,
                         velocidad=72,seed=sec["seed_pad"],ancla="",drone=bool(o["raga"]))
        atm=o["ambientacion"]/100
        d["fx"].update(activo=bool(atm and sec["tipo"] in ("build","rise","break","climax")),
                       genero=ESTILOS[o["estilo"]][0],seed=semilla(sec["seed"],"fx"),
                       locura=atm*.55,caos=.16,donde="frase",riser=False,caida=False,
                       fondo=False,velocidad=66,kit_circuit=False)
        d["texturas"].update(activo=bool(atm and sec["tipo"] in ("intro","break","bajada","outro")),
                             seed=semilla(sec["seed"],"texturas"),densidad=atm*.65,largas=.8,
                             largo=2,octava=0,velocidad=55)
        bs=sec["bajo"]
        d["bajo"].update(activo=bs!="none",estilo="fullon" if o["estilo"]=="modern" and bs=="rolling" else ("rolling" if bs=="none" else bs),
                         octava=-1,armonia="general",gate=(.75 if bs=="offbeat" else .65) if o["bajo_definido"] else (.88 if bs=="offbeat" else .80),
                         movimiento=0,remates=False,calla_antes=0,ancla="",seed=sec["seed_bajo"])
        if o["estilo"]=="chillgressive":
            d["bajo"].update(gate=(.54 if o["bajo_definido"] else .68) if bs=="chillgressive" else .72,movimiento=0,frase=8,
                             evolucion=.12,densidad=1.,remates=False,swing=0)
        if sec.get("arco",{}).get("forma") in ("umbral","penumbra"):
            d["bajo"].update(octava=0 if nombre_a_clase(o["tonica"])<8 else -1,
                             densidad=1.0,evolucion=0,slide=0,swing=0)
        d["dialogo"].update(activo=sec["id"] in ("trenza","contraluz") and not (((o["raga"] and o["raga_narrativa"]) or (o["perfil_goa"] and not o["raga"])) and modo=="solo_pad"),modo="motor",forma="entrelazado",
                             responde="eco" if sec["id"]=="trenza" else "espejo",armonia="general",seguir_pads=modo!="solo_pad",
                             seed=sec["seed_dialogo"],ancla="",densidad=.72,evolucion=.28,espacio=1,compases_turno=2)
        if o["estilo"] in ("chillgressive",*darkprog.ESTILOS): d["dialogo"]["activo"]=False
        d["llamada"].update(octava=1,velocidad=80,gate=.38)
        d["respuesta"].update(octava=2,velocidad=77,gate=.40)
        for i,s in enumerate(d["secuencia"]):
            _perfil(s,plan,sec,i)
        cambios=[]
        for i,ventana in enumerate(sec["ventanas"]):
            cambio={"secuencia":[{"activa":r in ventana} for r in ROLES]}
            if sec["tipo"]=="outro" and i==len(sec["ventanas"])-1:
                cambio["bajo"]={"activo":False}
            cambios.append(dict(desde=i*4,hasta=min((i+1)*4,sec["compases"]),datos=cambio))
        escena=forma.escena_de(d,sec["nombre"]); escena["armonia_propia"]=True
        c["escena"].append(escena)
        # En Umbral la curva del arreglo se conserva. Al extraer los motivos
        # mantener la densidad del patrón de bajo aunque baje la energía.
        energia_sim=sec["energia"]
        if sec.get("arco",{}).get("forma") in ("umbral","penumbra") and bs in ("rolling","offbeat","trote"):
            energia_sim=max(.5,energia_sim)
        c["parte"].append(dict(nombre=sec["nombre"],tipo=sec["tipo"],compases=sec["compases"],escena=j,
                               entrada="golpe",energia=energia_sim,energia_fin=energia_sim,final="nada",
                               anticipa=False,resolver=False,cambios=json.dumps(cambios,separators=(",",":"))))
    c["cancion"].update(activa=True,al_final="quedarse")
    return config.normalizar(c)


def _frase_adaptada(plan,notas):
    """Escribir pregunta/respuesta con alturas locales y conservar todos los ataques."""
    o=plan["opciones"]
    n=len(_grupos(o["reparto"]))
    if not o["adaptar"] or not n or o["raga"]: return
    for sec in plan["secciones"]:
        if sec["tipo"] in ("intro","outro","break"): continue
        a=sec["desde"]*96
        b=a+96*sec["compases"]
        for pid in o["reparto"]:
            rol=plan["roles"][pid]
            if desarrollo._protegida(plan,sec,rol): continue
            barras=defaultdict(list)
            for x in notas.get(pid,[]):
                if a<=x[0]<b: barras[(x[0]-a)//96].append(x)
            for bar,xs in barras.items():
                vs=sec["ventanas"][bar//4]
                if rol not in vs: continue
                indice=vs.index(rol)
                # El segundo plano se adelanta en la respuesta de cada cuatro compases.
                responde=bar%4>=2
                foco=(indice==(int(responde) if n<=2 else (bar//2)%len(vs)))
                paleta=sorted({x[1] for x in xs})
                for x in xs:
                    fuerte=x[0]%24==0
                    v=1.08 if foco else .94 if n<=3 else .89
                    if n==1: v=1.1 if fuerte!=responde else .93
                    x[2]=min(127,max(1,round(x[2]*v)))
                    if n>2 or not responde or fuerte or len(paleta)<2: continue
                    # Respuesta solista o segunda voz. No cambiar el acorde ni el ancla del dúo.
                    if n==2 and indice==0: continue
                    if (x[0]//6)%8 not in (2,5,7): continue
                    destino=paleta[-1-paleta.index(x[1])]
                    if abs(destino-x[1])<=5 and not any(y[1]==destino and y[0]<x[0]+x[3] and x[0]<y[0]+y[3] for y in xs):
                        x[1]=destino


def _programar_roles(arreglo):
    """Usar el carril de patches nativo. Un cambio por relevo audible."""
    o=arreglo["compositor"]["opciones"]
    programas=o.get("patches_roles",{})
    if not programas: return
    pistas={p["id"]:p for p in arreglo["pistas"]}
    entradas=[]
    for r in arreglo["regiones"]:
        k=r["pista"]
        if k not in programas: continue
        for t,*_ in arreglo["clips"][r["clip"]]["notas"]:
            entradas.append((r["desde"]+t//6,k))
    ultimos={}
    for paso,k in sorted(entradas):
        p=pistas[k]
        ruta=p["salida"],p["canal"]
        if ultimos.get(ruta)==programas[k]: continue
        p.setdefault("patches",[]).append([paso,programas[k],p["nombre"]])
        ultimos[ruta]=programas[k]


def simular(plan):
    """Obtiene notas nativas con rutas virtuales; no hay CC ni Program Change obligatorios."""
    from .motor import Motor
    c=config_simulada(plan); eventos=[]; ref={}
    def enviar(sal,tipo,ch,n,v):
        if "m" in ref and sal in IDS+AUX and tipo in ("note_on","note_off"):
            eventos.append((ref["m"].tick,sal,tipo,n,v))
    m=Motor(c,enviar);ref["m"]=m
    total=plan["opciones"]["compases"]*96
    m.start();m.nota_on(1,48+nombre_a_clase(plan["opciones"]["tonica"]))
    traza=[]
    for t in range(total):
        m.reloj()
        if t%96==91:
            traza.append({"compas":t//96,"modo":m.conjunto,"roles_viaje":len(m.viaje.voces) if m.viaje else 0})
    m.stop()
    notas=defaultdict(list); abiertas={}
    for t,route,tipo,n,v in eventos:
        key=(route,n); t=max(0,t)
        if tipo=="note_on" and v:
            if key in abiertas:
                a,vel=abiertas.pop(key)
                if a<total: notas[route].append([a,n,vel,max(1,min(t,total)-a)])
            if t<total: abiertas[key]=(t,v)
        elif key in abiertas:
            a,vel=abiertas.pop(key)
            if a<total: notas[route].append([a,n,vel,max(1,min(t,total)-a)])
    for (route,n),(a,vel) in abiertas.items():
        notas[route].append([a,n,vel,max(1,total-a)])
    from . import cohesion_pads
    if plan["opciones"]["pads_cohesivos"]:
        cohesion_pads.dividir(notas,plan["secciones"])
    for i,sec in enumerate(plan["secciones"]):
        largo=sec["compases"]*96
        opts=plan["opciones"]
        args=dict(
                        densidad=.22+.54*sec["energia"],ghost=.2,variacion=plan["opciones"]["secciones"].get(sec["id"],{}).get("variacion_bombo",plan["opciones"]["variacion_bombo"])/100,cada=4,humano=0,recta=plan["opciones"]["rejilla_recta"],
                        energia=4 if sec["energia"]>=.8 or (opts["estilo"] in darkprog.ESTILOS and sec["beat"].endswith("_pico")) else 3 if sec["energia"]>=.4 else 2)
        if opts["estilo"] in darkprog.ESTILOS:
            args["grooves"]=sec.get("bajo_paginas")
            args["mascaras"]=darkprog.mascaras_seccion(plan,sec)
            args["situaciones"]=situaciones_minimal.activo(opts)
        beat=beats.beat(sec["beat"],sec["compases"],sec["seed_bateria"],**args)
        filas=opts["junto"]["filas"]
        if opts["kit_fills"] and filas and not (sec["id"]=="portal" and plan.get("obertura")):
            con=[f for f in filas if f["papel"] in beats.ROLES]
            if con:
                otras=beats.beat(sec["beat"],sec["compases"],sec["seed_bateria"],
                    [f["papel"] for f in con],notas=[f["nota"] for f in con],solo_capas=True,**args)
                limite=largo-48 if sec["tipo"]=="outro" else largo
                rides={f["nota"] for f in con if f["papel"]=="ride"}
                otras=[[t,n,max(1,round(v*opts["nivel_ride"]/100)) if n in rides else v,d]
                       for t,n,v,d in otras if n not in rides or opts["nivel_ride"]]
                notas.setdefault("impacto",[]).extend([t+sec["desde"]*96,n,v,d] for t,n,v,d in otras if 0<=t<limite)
        if opts["estilo"] not in ("chillgressive",*darkprog.ESTILOS) and opts["reparto"] is None and not opts["kit_fills"] and not (sec["id"]=="portal" and plan.get("obertura")) and not plan["opciones"]["transiciones"] and not any(t["hasta"]==(sec["desde"]+sec["compases"])*16 for t in plan["transiciones"]) and i+1<len(plan["secciones"]) and plan["secciones"][i+1]["tipo"]=="climax":
            beat=[n for n in beat if n[0]<largo-48]
            beat += [[t+largo-48,n,v,d] for t,n,v,d in beats.fill("redoble",8,semilla(sec["seed"],"fill"),recta=plan["opciones"]["rejilla_recta"]) if t<42]
        if sec["tipo"]=="outro":
            beat=[n for n in beat if n[0]<largo-48]
        notas["bateria"].extend([t+sec["desde"]*96,n,v,d] for t,n,v,d in beat if 0<=t<largo)
    o=plan["opciones"]
    # Los kicks desplazados/extra no deben caer sobre un ataque del rolling/offbeat.
    if o["preservar_frases"]:
        bass_attacks={t for t,n,v,d in notas.get("bajo",[])}
        if o["bajo_definido"]:
            ocupados={u for t,n,v,d in notas.get("bajo",[]) for u in range(t,t+d)}
        else: ocupados=bass_attacks
        notas["bateria"]=[n for n in notas["bateria"] if not (n[1]==60 and n[0]%24 and n[0] in ocupados)]
    elif o["variacion_bombo"]!=12 or any("variacion_bombo" in x for x in o["secciones"].values()):
        extras=sorted({t for t,n,v,d in notas["bateria"] if n==60 and t%24})
        import bisect
        bajo=[]
        for t,n,v,d in notas.get("bajo",[]):
            i=bisect.bisect_left(extras,t)
            if i<len(extras) and extras[i]==t: continue
            if i<len(extras) and t<extras[i]<t+d: d=extras[i]-t
            bajo.append([t,n,v,d])
        notas["bajo"]=bajo
    # Medición de integridad de esta capa, antes de sustituciones temáticas.
    base_counts={pid:len(notas.get(pid,[])) for pid in IDS}
    notas = _orquestar(plan, notas)
    respaldo_roles = {pid:copy.deepcopy(notas.get(pid,[])) for pid in IDS} if o["adaptar"] and o["reparto"] is not None and 0<len(_grupos(o["reparto"]))<8 else {}
    traza[0]["integridad_frases"]={pid:[base_counts[pid],len(notas.get(pid,[]))] for pid in IDS}
    if o["raga"] and o["raga_narrativa"]:
        notas=raga_narrativa.componer(plan,notas,nombre_a_clase(o["tonica"]))
    from .escalas import Tonalidad
    evolucion=[]
    intervalos=Tonalidad(o["tonica"],o["escala"]).intervalos
    notas=perfiles_goa.componer(plan,notas,intervalos,nombre_a_clase(o["tonica"]))
    notas=obertura.aplicar_estudio(plan,notas,Tonalidad(o["tonica"],o["escala"]))
    if o["estilo"] in darkprog.ESTILOS and not o["raga"]:
        for s in plan["secciones"]:
            for pag in s["desarrollo"]:
                evolucion.append(dict(compas=pag["desde"],cambios=[pag["operacion"]]))
    else:
        notas=desarrollo.componer(plan,notas,intervalos,nombre_a_clase(o["tonica"]),evolucion)
    if o["estilo"] not in ("chillgressive",*darkprog.ESTILOS) and o["lead_hibrido"] and not o["raga"]:
        notas=perfiles_goa.articular_nativo(plan,notas)
    _frase_adaptada(plan,notas)
    desarrollo.tejido(plan,notas)
    if o["contexto"] and not o["raga"]:
        desarrollo.registros(plan,notas)
    if o["registro_cuidado"] and not o["raga"]:
        desarrollo.control_agudos(plan,notas)
    desarrollo.acentos_fractales(plan,notas)
    for cambio in evolucion:
        traza[cambio["compas"]]["desarrollo"]=cambio
    if o["reparto"] is not None:
        for pid,rol in zip(IDS,ROLES):
            if pid not in o["reparto"]:
                notas[pid]=[]
                continue
            # Los generadores especializados pueden añadir material tras el plan.
            compartida=list(o["reparto"].values()).count(o["reparto"][pid])>1
            if compartida:
                permitidas={s["desde"]+4*i+j for s in plan["secciones"]
                            for i,vs in enumerate(s["ventanas"]) if rol in vs for j in range(4)}
                notas[pid]=[x for x in notas.get(pid,[]) if x[0]//96 in permitidas]
                for x in notas[pid]:
                    fin=(x[0]//96+1)*96
                    while fin<x[0]+x[3] and fin//96 in permitidas: fin+=96
                    x[3]=min(x[3],fin-x[0])
    if o["obertura_tipo"]=="motivo" and not o["raga"]:
        _intro_motivo(plan,notas)
    narrativa.componer(plan,notas)
    if o["estilo"]=="chillgressive":
        chillgressive.componer(plan,notas,desarrollo._protegida)
    if o["estilo"] in darkprog.ESTILOS:
        darkprog.componer(plan,notas,desarrollo._protegida)
        if situaciones_minimal.activo(o): situaciones_minimal.componer(plan,notas,desarrollo._protegida)
        from . import enlaces_minimal
        enlaces_minimal.aplicar(plan,notas)
    if o["registro_cuidado"] and o["narrativa"]!="anterior" and not o["raga"]:
        # El motivo de Umbral ya tiene registro propio. Evitar saltos de octava
        # entre estrofas al resolver unísonos con el acompañamiento.
        fijas=[]
        for sec in plan["secciones"]:
            arco=sec.get("arco",{})
            if arco.get("forma") in ("umbral","penumbra") and arco["solista"]:
                pid=IDS[ROLES.index(arco["solista"])]
                ini=sec["desde"]*96
                fin=ini+sec["compases"]*96
                fijas.extend((x,x[1]) for x in notas[pid] if ini<=x[0]<fin)
        desarrollo.control_agudos(plan,notas)
        for x,n in fijas: x[1]=n
    if o["reparto"] is not None:
        _cerrar_reparto(plan,notas,respaldo_roles)
    if o["direccion_estable"]:
        from . import direccion_musical
        traza[0]["registro_midi"]=direccion_musical.normalizar(plan,notas)
    return {k:sorted(v) for k,v in notas.items()},traza


def _cerrar_reparto(plan, notas, respaldo):
    """Revalidar el reparto después de los compositores especializados."""
    o=plan["opciones"]
    rutas=o["reparto"]
    for pid,rol in zip(IDS,ROLES):
        if pid not in rutas:
            if notas.get(pid): notas[pid]=[]
            continue
        if list(rutas.values()).count(rutas[pid])>1:
            permitidas=set()
            for s in plan["secciones"]:
                arco=s.get("arco")
                if arco:
                    if rol in arco["voces"]+arco["fijas"]:
                        permitidas.update(range(s["desde"],s["desde"]+s["compases"]))
                else:
                    permitidas.update(s["desde"]+4*i+j for i,vs in enumerate(s["ventanas"]) if rol in vs for j in range(4))
            notas[pid]=[x for x in notas.get(pid,[]) if x[0]//96 in permitidas]
            for x in notas[pid]:
                fin=(x[0]//96+1)*96
                while fin<x[0]+x[3] and fin//96 in permitidas: fin+=96
                x[3]=min(x[3],fin-x[0])
    # Sólo recuperar una frase nativa de la misma página si TODAS las voces
    # previstas quedaron mudas. No rellenar silencios de intro/break/outro,
    # páginas sin voces ni edición manual. No inventar notas ni nuevas capas.
    if not respaldo:return
    for s in plan["secciones"]:
        if s["tipo"] in ("intro","break","outro") or o["secciones"].get(s["id"]) or s.get("arco"):continue
        for i,vs in enumerate(s["ventanas"]):
            a=(s["desde"]+4*i)*96;b=min(a+384,(s["desde"]+s["compases"])*96)
            if not vs or any(t<b and t+d>a for pid in rutas for t,n,v,d in notas.get(pid,[])):continue
            for rol in vs:
                pid=IDS[ROLES.index(rol)]
                if pid not in rutas:continue
                frase=[[t,n,v,min(d,b-t)] for t,n,v,d in respaldo.get(pid,[]) if a<=t<b]
                if frase:
                    notas.setdefault(pid,[]).extend(frase)
                    break


def _intro_motivo(plan,notas):
    """Anticipar una frase real de la entrada con la misma voz y pulso."""
    portal,entrada=plan["secciones"][:2]
    o=plan["opciones"]
    if portal["bajo"]!="none" or portal["armonia"]!="solo_pad": return
    fin=entrada["desde"]*96
    rutas=o["reparto"]
    for pid in ("sec2","sec0","sec4","sec7","sec1","sec3","sec5","sec6"):
        if rutas is not None and pid not in rutas: continue
        if desarrollo._protegida(plan,portal,plan["roles"][pid],False): continue
        frase=sorted(x for x in notas.get(pid,[]) if fin<=x[0]<fin+384)
        if len(frase)<3: continue
        # Respetar canales compartidos y no alterar las entradas manuales.
        grupo=[k for k in IDS if k==pid or (rutas and rutas.get(k)==rutas[pid])]
        if any(desarrollo._protegida(plan,portal,plan["roles"][k],False) for k in grupo): continue
        ciclos=min(3,fin//384)
        for k in grupo:
            notas[k]=[x for x in notas.get(k,[]) if x[0]>=fin or x[0]<fin-ciclos*384]
        for vuelta in range(ciclos,0,-1):
            for t,n,v,d in frase:
                # El primer ciclo expone el contorno. El último conserva el dibujo completo.
                factor=(1-.16*vuelta)*(.78 if vuelta>1 and t%24 else 1)
                notas[pid].append([t-vuelta*384,n,max(1,round(v*factor)),min(d,fin+384-t)])
        break


def datos_kit(cfg, datos):
    """El mapa MIDI real del kit tiene prioridad si está activo y se solicita."""
    datos=dict(datos)
    kit=cfg.get("kit") or {}
    if datos.get("kit_fills"):
        datos["kit_salida"]=datos.get("kit_salida") or (kit.get("salida") if kit.get("activo") else "")
        if not datos["kit_salida"]: raise ValueError("Selecciona una salida para el kit de redobles")
        datos.setdefault("kit_canal",kit.get("canal",8))
        datos.setdefault("kit_caja",kit.get("nota_redoble",36))
        datos.setdefault("impacto_nota",kit.get("nota_crash",42))
    elif datos.get("usar_kit_impacto",True) and kit.get("activo") and kit.get("salida"):
        datos["impacto_nota"]=_entero(kit.get("nota_crash"),42,0,127)
    if datos.get("calibracion_midi"):
        from . import ruteo, estudio
        ajustes=ruteo.octavas((cfg.get("ruteo") or {}).get("octavas",""))
        if ajustes:
            afin=dict(datos.get("afinacion") or {})
            actuales={m[0]:{"salida":m[2],"canal":m[3]} for m in estudio.motores_de(cfg,True)}
            actuales.update(datos.get("reparto") or {})
            actuales.update(datos.get("rutas_base") or {})
            for pid,m in actuales.items():
                if pid not in IDS+AUX or pid in ("bateria","fx","texturas") or afin.get(pid):continue
                n=ajustes.get((m["salida"],int(m["canal"])-1),0)
                if n:afin[pid]=12*n
            datos["afinacion"]=afin
    return datos


def _pistas(cfg,plan):
    """Reservar la base y permitir turnos entre secuencias en una ruta explícita."""
    from . import estudio
    existentes={m[0]:(m[2],m[3]) for m in estudio.motores_de(cfg,True)}
    pistas=[]; usados=set()
    # Prioridad para la base rítmica si la configuración original reutiliza salidas.
    kit=cfg.get("kit") or {}
    kit_activo=bool(plan["opciones"]["fraseo_musical"] and plan["opciones"]["impactos"] and
                    plan["opciones"]["usar_kit_impacto"] and kit.get("activo") and kit.get("salida"))
    o=plan["opciones"]
    if o["kit_fills"]:
        kit_activo=True
        kit=dict(kit,salida=o["kit_salida"],canal=o["kit_canal"],nota_redoble=o["kit_caja"],nota_crash=o["impacto_nota"])
    orden=("bajo","pads","bateria")+IDS+("llamada","respuesta","fx","texturas")
    if kit_activo:
        # El canal de batería no puede recibir notas de una voz melódica.
        existentes["impacto"]=(kit["salida"],_entero(kit.get("canal"),3,1,16))
        orden=("bajo","pads","bateria","impacto")+IDS+("llamada","respuesta","fx","texturas")
    nombres=dict(zip(IDS+AUX,NOMBRES+AUX_NOMBRES));nombres["impacto"]="Kit MC-101 · apoyos"
    for pid in orden:
        if pid=="llamada" and o["reparto"]:
            usados.update((v["salida"],v["canal"]) for v in o["reparto"].values())
        route,ch=existentes.get(pid,("",1))
        if pid in o.get("rutas_base", {}):
            m=o["rutas_base"][pid]; route,ch=m["salida"],m["canal"]
            if route and (route,ch) in usados:
                raise ValueError(f"{pid} comparte una ruta reservada. Elige otro canal.")
        if pid in IDS and o["reparto"] is not None:
            m=o["reparto"].get(pid,{})
            route,ch=m.get("salida",""),m.get("canal",1)
            if route and (route,ch) in usados: raise ValueError(f"{pid} comparte ruta con bajo, pad o batería. Elige otro canal.")
            asignada=bool(route)
        else:
            asignada=bool(route) and (route,ch) not in usados
        if pid=="impacto" and o["kit_fills"] and not asignada:
            raise ValueError("El kit comparte canal con la base. Revisa salida y canal del kit.")
        if asignada and not (pid in IDS and o["reparto"] is not None): usados.add((route,ch))
        pista=dict(id=pid,nombre=nombres[pid],salida=route if asignada else "",canal=ch,
                   tipo="bateria" if pid=="bateria" else "notas",mute=not asignada,
                   afinacion=plan["opciones"]["afinacion"].get(pid,0),vivo=False,
                   color=estudio.COLORES[len(pistas)%len(estudio.COLORES)])
        if pid=="bajo" and o["estilo"] in darkprog.ESTILOS:
            pista["arco_bajo"]=dict(activo=False,amplitud=.35 if o["estilo"]=="zenon" else .18,rango=2,cada=4)
        if pid=="bateria":
            pista.update(samples=[cfg.get("bateria",{}).get(f"sample_d{k}",-1) for k in range(1,5)],
                         papeles=list(beats.PAPELES))
        if pid=="impacto":
            pista.update(tipo="kit",afinacion=0,filas=[
                dict(nombre=nombre,nota=_entero(kit.get(clave),defecto,0,127),papel="")
                for nombre,clave,defecto in (("Redoble","nota_redoble",36),("Bombo fill","nota_bombo",38),
                    ("Crash","nota_crash",42),("Impacto","nota_impacto",43),("Crash inverso","nota_reverso",46))])
        if pid=="impacto" and o["kit_fills"]:
            pista["filas"][0]["papel"]="caja"
            pista["filas"][1]["papel"]="bombo"
            if o["kit_tom"]>=0: pista["filas"].append(dict(nombre="Tom",nota=o["kit_tom"],papel="tom"))
            if o["junto"]["filas"]:
                pista["filas"]=copy.deepcopy(o["junto"]["filas"])
                pista["nombre"]="MC-101 · beat y transiciones"
        if plan["opciones"]["raga"] and pid in ("sec3","sec5") and plan["opciones"]["ornamentos"]:
            pista["fin"]=dict(activo=True,seed=semilla(plan["opciones"]["seed"],"adornos",pid),frase=4,
                              resolver="",cierre=False,raga=plan["opciones"]["raga"],
                              adornos=plan["opciones"]["ornamentos"]/100,bend=False,zona=4)
        pista["auto"]=desarrollo.automatizacion(plan,plan["roles"].get(pid,pid))
        rol=plan["roles"].get(pid,pid)
        m=plan["opciones"]["curvas_desarrollo"].get(rol,{})
        if m.get("lfo"):
            # Reservar margen simétrico para que el LFO no exceda el rango del usuario.
            amplitud=int(abs(m["max"]-m["min"])*m["lfo"]/200)
            cantidad=int(amplitud*100/63.5)
            if cantidad:
                lo,hi=sorted((m["min"],m["max"]))
                for punto in pista["auto"][str(m["cc"])]:
                    punto[1]=min(hi-amplitud,max(lo+amplitud,punto[1]))
                pista["mod"]=dict(maquina="libre",filas=[dict(on=True,fuente="lfo",forma="seno",
                                  cc=m["cc"],cantidad=cantidad,compases=m["periodo"])])
        pistas.append(pista)
    if plan["opciones"]["fraseo_musical"] and not kit_activo:
        pistas.append(dict(id="impacto",nombre="Impacto · crash (asignar MIDI)",salida="",canal=16,
                           tipo="notas",mute=True,afinacion=0,vivo=False,color=estudio.COLORES[len(pistas)%len(estudio.COLORES)]))
    return pistas


def medir_fraseo(arreglo):
    """Diagnóstico MIDI, no un índice perceptual de hipnosis o calidad."""
    clips = arreglo["clips"]
    slots = defaultdict(set)
    barras = defaultdict(set)
    lead = 0
    for r in arreglo["regiones"]:
        pid = r["pista"]
        if pid not in IDS:
            continue
        for t,n,v,d in clips[r["clip"]]["notas"]:
            abs_t = r["desde"]*6+t
            barras[abs_t//96].add(pid)
            if pid != "sec0":
                slots[abs_t//6].add(pid)
            if pid == "sec3":
                lead += 1
    total = sum(p["compases"] for p in arreglo["partes"])
    return dict(lead_notas=lead,
                lead_compases=sum("sec3" in x for x in barras.values()),
                ataques_compartidos=sum(len(x)>1 for x in slots.values()),
                celdas_acompanamiento=len(slots),
                voces_por_compas=round(sum(map(len,barras.values()))/max(1,total),3))


def generar(cfg, datos, anterior=None):
    """Devuelve arreglo nativo editable, plan y diagnóstico; no modifica el tema abierto."""
    from . import estudio
    plan=planificar(datos_kit(cfg,datos));o=plan["opciones"]
    pistas=_pistas(cfg,plan)
    notas,traza=simular(plan)
    from . import cohesion_pads
    if o["pads_cohesivos"]:
        cohesion_pads.dividir(notas,plan["secciones"])
        traza[0]["cohesion_pads"]=cohesion_pads.aplicar(plan,notas,{p["id"] for p in pistas if not p["mute"]})
    arreglo=dict(activo=False,tema={k:o[k] for k in ("nombre","bpm","tonica","escala")},
                 partes=[],armonia=[],pistas=pistas,clips={},regiones=[],compositor=plan,
                 transiciones=copy.deepcopy(plan["transiciones"]))
    # Conservar la ruta elegida explícitamente por el músico para el nuevo impacto.
    previa=next((p for p in (anterior or {}).get("pistas",[]) if p["id"]=="impacto"),None)
    impacto=next((p for p in arreglo["pistas"] if p["id"]=="impacto"),None)
    if previa and impacto and impacto["tipo"]=="notas" and previa.get("salida") and not any(
            (p["salida"],p["canal"])==(previa["salida"],previa["canal"]) for p in arreglo["pistas"] if p is not impacto):
        impacto.update({k:previa[k] for k in ("salida","canal","mute")})
    cortes=0
    for sec in plan["secciones"]:
        ini=sec["desde"]*96;fin=ini+sec["compases"]*96
        arreglo["partes"].append({k:sec[k] for k in ("nombre","tipo","compases","energia")})
        arreglo["armonia"].append(dict(desde=sec["desde"],compases=sec["compases"],tonica=o["tonica"],escala=sec.get("escala",o["escala"]),
                                       modo="viaje" if sec["armonia"]=="viaje" else "progresion",
                                       guia="solo" if sec["armonia"]=="solo_pad" else "pad",cada=sec["cada"],
                                       progresion=sec["progresion"],viaje=sec["viaje"],forma="quintas",acorde=sec.get("acorde","quintas")))
        for pid in IDS+AUX+(("impacto",) if o["kit_fills"] else ()):
            clip=[]
            for t,n,v,d in notas.get(pid,[]):
                if ini<=t<fin:
                    if t+d>fin: cortes+=1
                    clip.append([t-ini,n,v,min(d,fin-t)])
            if not clip: continue
            # Nombres cortos e IDs estables; el clip queda congelado y se edita en el piano roll.
            cid=f"{sec['id']}_{pid}"
            rol=plan["roles"].get(pid,pid)
            seed=sec["seeds"].get(rol, {"bateria":sec["seed_bateria"], "bajo":sec["seed_bajo"], "pads":sec["seed_pad"], "llamada":sec["seed_dialogo"], "respuesta":sec["seed_dialogo"]}.get(pid,semilla(sec["seed"],pid)))
            if pid=="impacto": seed=sec["seed_bateria"]
            arreglo["clips"][cid]=dict(nombre=f"{sec['nombre']} · {rol}",motor="kit" if pid=="impacto" else pid,origen=pid,
                                       familia=rol,parte=sec["nombre"],seed=seed,estilo=o["estilo"],compases=sec["compases"],notas=clip)
            arreglo["regiones"].append(dict(id=cid,pista=pid,clip=cid,desde=sec["desde"]*16,
                                            pasos=sec["compases"]*16,sigue=False))
    _programar_roles(arreglo)
    a=estudio.validar(arreglo)
    audibles={p["id"] for p in a["pistas"] if p["salida"] and not p["mute"] and p["id"] in IDS}
    huecos_roles=[]
    for s in plan["secciones"]:
        if s["tipo"] in ("intro","break","outro") or not any(s["ventanas"]):continue
        if not any(s["id"]+"_"+pid in a["clips"] for pid in audibles):
            huecos_roles.append(s["nombre"])
    roles_sin_notas=[plan["roles"][pid] for pid in sorted(audibles) if not any(cl["motor"]==pid and cl["notas"] for cl in a["clips"].values())]
    diag=dict(roles_sin_notas=roles_sin_notas,huecos_roles=huecos_roles,notas={pid:sum(len(c["notas"]) for c in a["clips"].values() if c["motor"]==pid) for pid in IDS+AUX},
              sin_ruta=[p["nombre"] for p in a["pistas"] if not p["salida"] and (not o["reparto"] or p["id"] not in IDS)],
              clips=len(a["clips"]),regiones=len(a["regiones"]),cortes_limite=cortes,traza=traza,fraseo=medir_fraseo(a),transiciones=len(a["transiciones"]),
              desarrollo=[t["desarrollo"] for t in traza if "desarrollo" in t],
              integridad_frases=traza[0].get("integridad_frases",{}))
    return a,plan,diag


def regenerar(cfg, anterior, datos):
    """Regenera una sección o una voz de esa sección, conservando el resto.
    El motor simula el tema completo para conservar el contexto; solo se sustituye
    la región canónica elegida. Una estructura editada requiere nueva composición.
    """
    from . import estudio
    meta = validar_meta(anterior.get("compositor"))
    if meta is None:
        raise ValueError("El tema abierto no tiene plan del compositor")
    sid, pid = datos.get("seccion"), datos.get("pista","todas")
    sec = next((s for s in meta["secciones"] if s["id"]==sid),None)
    if not sec or pid not in IDS+AUX+("todas",):
        raise ValueError("Sección o voz desconocida")
    forma_real=[(s["nombre"],s["compases"]) for s in anterior["partes"]]
    forma_plan=[(s["nombre"],s["compases"]) for s in meta["secciones"]]
    if forma_real!=forma_plan:
        raise ValueError("La estructura fue editada; la regeneración selectiva requiere la forma original")
    o=copy.deepcopy(meta["opciones"])
    # La armonía congelada debe corresponder al plan de composición; si fue
    # editada a mano, no sobreescribirla ni introducir notas de otra armonía.
    if any(anterior["tema"].get(k)!=o[k] for k in ("tonica","escala")):
        raise ValueError("Cambió la tonalidad del tema; regenera el tema o restaura la tonalidad original")
    base_armonia=[]
    for s in meta["secciones"]:
        base_armonia.append(estudio.validar_bloque(dict(desde=s["desde"],compases=s["compases"],
            tonica=o["tonica"],escala=s.get("escala",o["escala"]),modo="viaje" if s["armonia"]=="viaje" else "progresion",
            guia="solo" if s["armonia"]=="solo_pad" else "pad",cada=s["cada"],progresion=s["progresion"],
            viaje=s["viaje"],forma="quintas",acorde=s.get("acorde","quintas")),anterior["tema"]))
    if anterior["armonia"]!=estudio.validar_armonia(base_armonia,anterior["tema"],o["compases"]):
        raise ValueError("La armonía fue editada manualmente; no se regenerará material incompatible")
    ajuste=o["secciones"].setdefault(sid,{})
    nueva=str(datos.get("seed") or "").strip()[:64] or secrets.token_hex(8)
    if pid=="todas":
        ajuste["seed"]=nueva
    elif pid in IDS:
        rol=ROLES[IDS.index(pid)]
        v=ajuste.setdefault("voces",{}).setdefault(rol,{})
        v["seed"]=nueva
        if datos.get("familia") in FAMILIAS: v["familia"]=datos["familia"]
    else:
        raise ValueError("Para batería, bajo, pad, FX o texturas regenera la sección completa")
    nuevo,plan,diag=generar(cfg,o)
    a=copy.deepcopy(anterior)
    pistas={p["id"] for p in a["pistas"]}
    targets=set(IDS+AUX+(("impacto",) if o["kit_fills"] and o["junto"]["filas"] else ()) if pid=="todas" else (pid,)) & pistas
    ini,fin=sec["desde"]*16,(sec["desde"]+sec["compases"])*16
    quitar=set()
    for r in a["regiones"]:
        if r["pista"] not in targets: continue
        canon=f"{sid}_{r['pista']}"
        if r["id"]==canon:
            if r["desde"]!=ini or r["pasos"]!=fin-ini:
                raise ValueError("Hay una región seleccionada desplazada o recortada; vuelve a su posición original")
            quitar.add(r["id"])
        elif r["desde"]<fin and r["desde"]+r["pasos"]>ini:
            raise ValueError("Hay regiones manuales en la selección; muévelas antes de regenerar")
    viejos={r["clip"] for r in a["regiones"] if r["id"] in quitar}
    a["regiones"]=[r for r in a["regiones"] if r["id"] not in quitar]
    usados={r["clip"] for r in a["regiones"]}
    for cid in viejos-usados:
        a["clips"].pop(cid,None)
    for r in nuevo["regiones"]:
        if r["pista"] not in targets or r["desde"]!=ini: continue
        r=copy.deepcopy(r);cid=r["clip"]
        # Si el clip fue copiado fuera de la sección, conserva aquella copia.
        if cid in a["clips"]:
            cid="r"+semilla(nueva,sid,r["pista"],len(a["clips"]))
            while cid in a["clips"]: cid="r"+semilla(cid,"otra")
        a["clips"][cid]=copy.deepcopy(nuevo["clips"][r["clip"]])
        r["clip"]=cid
        a["regiones"].append(r)
    if len(a["clips"])>estudio.MAX_CLIPS or len(a["regiones"])>estudio.MAX_REGIONES:
        raise ValueError("Se alcanzó el límite de clips o regiones")
    # Mantener controles, rutas, automatización y transiciones manuales intactos.
    a["compositor"]=plan
    if o.get("patches_roles"):
        # Regenerar únicamente si el usuario no retocó los carriles automáticos.
        referencia=copy.deepcopy(anterior)
        def carriles(x):
            return {p["id"]:p.get("patches",[]) for p in x["pistas"] if p["id"] in o["patches_roles"]}
        def reconstruir(x):
            for p in x["pistas"]:
                if p["id"] in o["patches_roles"]: p["patches"]=[]
            _programar_roles(x)
        reconstruir(referencia)
        if carriles(referencia)==carriles(anterior): reconstruir(a)
    return estudio.validar(a),plan,diag
