"""Librería de beats del Estudio: los grooves sacados de tus loops de batería y los fills, rises y
breaks generados con tus reglas (los mismos del editor de templates de la Circuit).

El archivo `beats_libreria.json` vive junto al config (no va al repositorio: sale de tus packs) y se
sube desde el Estudio con los `libreria_loops.json` y `libreria_generada.json` del editor
(D:\\produccion_musica\\circuit_tracks\\editor_templates\\datos). Cada beat es:

    {id, nombre, fuente, estilo, bpm, tipo (beat, fill, top, rise, break, intro), energia (baja, media,
     alta), etiquetas [], carriles {K, S, H, P: 32 fuerzas (0 = sin golpe)}, desde? (paso donde
     empieza un fill), origen (loop, regla, mio)}

Un beat puede traer además `golpes`, sus golpes exactos (fusas, tresillos y la capa de la MC-101, que en
la grilla de 32 pasos no caben): {"c": [[pulso, carril, fuerza]], "m": [[pulso, nota, fuerza]]}, con
`familia`, `parte` (principal, sin_caja, climax, entrada, descanso, intro, fill), `nivel` (1 a 10) y
`suenan` (qué sonido espera en H y P). Así vienen los 320 beats de las familias A a J, que están en el
repositorio (`libreria_yantra.json`, hecho con herramientas/importar_libreria_midi.py) y se leen siempre;
los tuyos quedan aparte, en `beats_libreria.json`.

K, S, H y P son bombo, caja, hats y perc: en una pista van a la Drum (o al slot) que tenga ese papel.
Los beats que guardas desde el Estudio quedan con origen «mio».
"""

import json
import os
import random
from pathlib import Path

CARRILES = {"K": "bombo", "S": "caja", "H": "hat", "P": "capa"}
TIPOS = ("beat", "fill", "top", "rise", "break", "intro")
ENERGIAS = ("baja", "media", "alta")
PASOS = 32
MAX_BEATS = 5000

_RUTA = Path(os.environ.get("GOA_BEATS") or "beats_libreria.json")
_cache = {"clave": None, "beats": []}
PARTES = ("intro", "principal", "sin_caja", "climax", "descanso", "entrada", "fill")
INCLUIDA = Path(__file__).with_name("libreria_yantra.json")
_incluida = None
PULSOS = PASOS * 6


def ubicar(carpeta):
    global _RUTA
    if not os.environ.get("GOA_BEATS"):
        _RUTA = Path(carpeta) / "beats_libreria.json"


def ruta():
    return _RUTA


def _golpes(x):
    """Los golpes exactos, limpios: {"c": [[pulso, carril, fuerza]], "m": [[pulso, nota, fuerza]]}. None si no hay."""
    if not isinstance(x, dict):
        return None
    res = {}
    for d in ("c", "m"):
        fila = {}
        for g in (x.get(d) or [])[:400]:
            try:
                t, que, v = int(g[0]), g[1], max(1, min(127, int(g[2])))
                que = str(que) if d == "c" else int(que)
            except (TypeError, ValueError, IndexError):
                continue
            if 0 <= t < PULSOS and (que in CARRILES if d == "c" else 0 <= que <= 127):
                fila[(t, que)] = v
        res[d] = [[t, q, v] for (t, q), v in sorted(fila.items())]
    return res if res["c"] or res["m"] else None


def _a_carriles(golpes):
    """La grilla de 32 pasos que resume los golpes (para la miniatura y los filtros)."""
    carriles = {k: [0] * PASOS for k in CARRILES}
    for t, k, v in golpes["c"]:
        carriles[k][t // 6] = max(carriles[k][t // 6], v)
    return carriles


def limpiar(x, origen=None):
    """Un beat que llega (de un archivo o del Estudio), limpio. None si no sirve."""
    if not isinstance(x, dict):
        return None
    golpes = _golpes(x.get("golpes"))
    if golpes:
        x = {**x, "carriles": _a_carriles(golpes)}
    if not isinstance(x.get("carriles"), dict):
        return None
    carriles = {}
    for k in CARRILES:
        v = x["carriles"].get(k) or []
        fila = []
        for p in list(v)[:PASOS]:
            try:
                fila.append(max(0, min(127, int(p))))
            except (TypeError, ValueError):
                fila.append(0)
        carriles[k] = fila + [0] * (PASOS - len(fila))
    if not any(any(f) for f in carriles.values()) and not isinstance(x.get("desde"), int):
        return None          # (un fill vacío con «desde» es un hueco: vale)
    b = {"id": str(x.get("id") or "")[:24] or f"m{random.randrange(16 ** 8):08x}",
         "nombre": str(x.get("nombre") or "Beat")[:80], "fuente": str(x.get("fuente") or "")[:80],
         "estilo": str(x.get("estilo") or "")[:30], "bpm": x.get("bpm") if isinstance(x.get("bpm"), (int, float)) else None,
         "tipo": x.get("tipo") if x.get("tipo") in TIPOS else "beat",
         "energia": x.get("energia") if x.get("energia") in ENERGIAS else "media",
         "etiquetas": [str(e)[:30] for e in (x.get("etiquetas") or [])[:12]],
         "carriles": carriles, "origen": origen or str(x.get("origen") or "loop")[:10]}
    if isinstance(x.get("desde"), int) and 0 <= x["desde"] < PASOS:
        b["desde"] = x["desde"]
    if golpes:
        b["golpes"] = golpes
        b["familia"] = str(x.get("familia") or "")[:40]
        if x.get("parte") in PARTES:
            b["parte"] = x["parte"]
        if isinstance(x.get("nivel"), int):
            b["nivel"] = max(1, min(10, x["nivel"]))
        s = x.get("suenan") if isinstance(x.get("suenan"), dict) else {}
        b["suenan"] = {k: str(s[k])[:20] for k in CARRILES if s.get(k)}
    return b


# ---- La biblioteca.json de las familias (la hecha con GPT: 96 pulsos por negra y notas de batería estándar) ----
SONIDO = {36: ("K", "bombo"), 38: ("S", "caja"), 42: ("H", "hat"), 70: ("H", "shaker"), 46: ("P", "abierto"),
          51: ("P", "ride"), 54: ("P", "pandereta"), 81: ("P", "triángulo")}
# El 909 de la MC-101 trae pandereta (54) pero no shaker: va al pad del cencerro (56), que se cambia por un shaker.
A_LA_MC = {49: 49, 51: 51, 70: 56, 54: 54, 81: 54}
_PARTE_TIPO = {"intro": "intro", "descanso": "break", "fill": "fill"}
_DESDE = {"corto": 28, "corte": 24, "largo": 24}
_NOMBRE_PARTE = {"principal": "Principal", "sin_caja": "Sin caja", "climax": "Clímax", "entrada": "Entrada",
                 "descanso": "Descanso", "intro": "Intro", "fill": "Fill"}


def es_biblioteca(lista):
    return isinstance(lista, list) and bool(lista) and isinstance(lista[0], dict) and "circuit" in lista[0] and isinstance(lista[0].get("golpes"), list)


def de_biblioteca(lista):
    """De la biblioteca.json de las familias al formato de esta librería."""
    res = []
    for x in lista:
        try:
            parte, letra, nivel = x["tipo"], str(x["familia"]), int(x["energia"])
            nombre, _, caracter = str(x.get("descripcion") or letra).partition(" · ")
            caracter = caracter.rpartition(" · ")[0]
            num = int(str(x["archivo"]).rsplit("_", 2)[1])
            golpes = {"c": [], "m": []}
            suenan = {}
            for paso, tick, nota, v in x["golpes"]:
                t = (int(paso) - 1) * 6 + round(int(tick) / 4)
                if nota in x["circuit"]:
                    carril, sonido = SONIDO[nota]
                    suenan[carril] = sonido
                    golpes["c"].append([t, carril, v])
                else:
                    golpes["m"].append([t, A_LA_MC[nota], v])
        except (KeyError, TypeError, ValueError, IndexError):
            continue
        b = {"id": f"y-{parte}-{letra}{num:02}", "nombre": f"{letra} · {_NOMBRE_PARTE.get(parte, parte)} {num}", "fuente": "Familias A–J",
             "familia": f"{letra} · {nombre}", "estilo": caracter, "bpm": 142, "tipo": _PARTE_TIPO.get(parte, "beat"), "parte": parte, "nivel": nivel,
             "energia": "baja" if nivel <= 3 else "media" if nivel <= 7 else "alta", "etiquetas": [e for e in (x.get("subtipo"),) if e],
             "suenan": suenan, "golpes": golpes, "origen": "yantra"}
        if parte == "fill":
            b["desde"] = _DESDE.get(x.get("subtipo"), 24)
        res.append(b)
    return res


def puro(golpes):
    """El beat sin remate: el compás 2 toca los mismos golpes que el 1 (con su propia fuerza donde ya los tenía) y sin
    crash. Los remates y fills los pone Yantra, no la librería."""
    medio, res = PULSOS // 2, {}
    for d, fila in golpes.items():
        fila = [g for g in fila if not (d == "m" and g[1] == 49)]
        fuerza = {(t, q): v for t, q, v in fila}
        uno = [g for g in fila if g[0] < medio]
        res[d] = sorted(uno + [[t + medio, q, fuerza.get((t + medio, q), v)] for t, q, v in uno])
    return res


def _sin_remates(beats):
    """Cada beat de las familias, puro; el original queda en `remate`. Los fills, las entradas (un beat con crash) y los que
    sin remate quedan iguales a otro de su familia llevan `adorno`: la pantalla los esconde salvo con «Con remates»."""
    vistos = set()
    for b in beats:
        if b["tipo"] == "fill":
            b["adorno"] = True
            continue
        p = puro(b["golpes"])
        if p != b["golpes"]:
            b["remate"], b["golpes"], b["carriles"] = b["golpes"], p, _a_carriles(p)
        clave = (b["familia"], tuple(sorted((t, str(q)) for d in p for t, q, _ in p[d])))
        if b.get("parte") == "entrada" or clave in vistos:
            b["adorno"] = True
        vistos.add(clave)
    return beats


def incluida():
    """Los beats que vienen con Yantra (familias A a J), sin sus remates (ver _sin_remates)."""
    global _incluida
    if _incluida is None:
        try:
            _incluida = _sin_remates([b for b in (limpiar(x) for x in json.loads(INCLUIDA.read_text(encoding="utf-8"))) if b])
        except (OSError, ValueError):
            _incluida = []
    return _incluida


def todos():
    """Los tuyos y después los que vienen con Yantra (si uno tuyo tiene el mismo id, manda el tuyo)."""
    mios = cargar()
    ids = {b["id"] for b in mios}
    return mios + [b for b in incluida() if b["id"] not in ids]


def cargar():
    try:
        st = _RUTA.stat()
        clave = (str(_RUTA), st.st_mtime_ns, st.st_size)
    except OSError:
        return []
    if clave != _cache["clave"]:
        try:
            datos = json.loads(_RUTA.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            datos = []
        _cache["beats"] = [b for b in (limpiar(x) for x in (datos if isinstance(datos, list) else [])) if b]
        _cache["clave"] = clave
    return _cache["beats"]


def _escribir(beats):
    tmp = _RUTA.with_suffix(".tmp")
    tmp.write_text(json.dumps(beats, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(_RUTA)


def sumar(lista, origen=None):
    """Suma beats (de un archivo del editor o del Estudio) a la librería; los de igual id se reemplazan.
    Devuelve cuántos entraron."""
    if not isinstance(lista, list):
        raise ValueError("La librería tiene que ser una lista de beats (libreria_loops.json o libreria_generada.json)")
    if es_biblioteca(lista):
        lista = de_biblioteca(lista)
    nuevos = [b for b in (limpiar(x, origen) for x in lista) if b]
    if not nuevos:
        raise ValueError("No encontré beats en ese archivo")
    por_id = {b["id"]: b for b in cargar()}
    for b in nuevos:
        por_id[b["id"]] = b
    todos = list(por_id.values())[:MAX_BEATS]
    _escribir(todos)
    return len(nuevos)


def borrar(bid):
    todos = [b for b in cargar() if b["id"] != bid]
    _escribir(todos)


def a_notas(beat, notas_papel, a, b):
    """Las notas del beat para un tramo [a, b) en pasos (pulsos desde a). `notas_papel`: papel → nota.
    Un fill con `desde` va pegado al final del tramo (solo sus pasos); lo demás empieza en el tramo y
    se repite cada 2 compases."""
    largo = b - a
    res = []
    if beat.get("golpes"):
        total, ini = largo * 6, beat.get("desde", 0) * 6
        for t, k, v in beat["golpes"]["c"]:
            nota = notas_papel.get(CARRILES[k])
            if nota is None:
                continue
            if "desde" in beat:
                if t >= ini and total - PULSOS + t >= 0:
                    res.append([total - PULSOS + t, nota, v, 2])
            else:
                res.extend([p, nota, v, 2] for p in range(t, total, PULSOS))
        return sorted(res)
    for k, papel in CARRILES.items():
        nota = notas_papel.get(papel)
        if nota is None:
            continue
        fila = beat["carriles"][k]
        if "desde" in beat:
            for s in range(beat["desde"], PASOS):
                pos = largo - (PASOS - s)
                if 0 <= pos < largo and fila[s]:
                    res.append([pos * 6, nota, fila[s], 3])
        else:
            for pos in range(largo):
                v = fila[pos % PASOS]
                if v:
                    res.append([pos * 6, nota, v, 3])
    return sorted(res)


def de_notas(notas, notas_papel, nombre, tipo="beat", energia="media"):
    """Lo que suena en un tramo (los primeros 2 compases) como beat de la librería."""
    papel_de = {n: p for p, n in notas_papel.items()}
    inv = {v: k for k, v in CARRILES.items()}
    carriles = {k: [0] * PASOS for k in CARRILES}
    for t, nota, vel, _d in notas:
        s = round(t / 6)
        papel = papel_de.get(nota)
        if papel in inv and 0 <= s < PASOS:
            carriles[inv[papel]][s] = max(carriles[inv[papel]][s], vel)
    return limpiar({"nombre": nombre, "tipo": tipo, "energia": energia, "fuente": "Estudio", "carriles": carriles}, "mio")
