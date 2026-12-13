"""Librería de beats del Estudio: los grooves sacados de tus loops de batería y los fills, rises y
breaks generados con tus reglas (los mismos del editor de templates de la Circuit).

El archivo `beats_libreria.json` vive junto al config (no va al repositorio: sale de tus packs) y se
sube desde el Estudio con los `libreria_loops.json` y `libreria_generada.json` del editor
(D:\\produccion_musica\\circuit_tracks\\editor_templates\\datos). Cada beat es:

    {id, nombre, fuente, estilo, bpm, tipo (beat, fill, top, rise, break, intro), energia (baja, media,
     alta), etiquetas [], carriles {K, S, H, P: 32 fuerzas (0 = sin golpe)}, desde? (paso donde
     empieza un fill), origen (loop, regla, mio)}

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


def ubicar(carpeta):
    global _RUTA
    if not os.environ.get("GOA_BEATS"):
        _RUTA = Path(carpeta) / "beats_libreria.json"


def ruta():
    return _RUTA


def limpiar(x, origen=None):
    """Un beat que llega (de un archivo o del Estudio), limpio. None si no sirve."""
    if not isinstance(x, dict) or not isinstance(x.get("carriles"), dict):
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
    return b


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
