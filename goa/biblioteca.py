"""Biblioteca de MIDIs: los loops de tus packs como secuencias de Yantra.

El archivo `biblioteca.json` lo arma `herramientas/biblioteca_midi.py` en el PC (separa las
pistas de los MIDIs multipista, detecta la tonalidad de cada uno, los clasifica por tipo y pasa
las notas a grados de la escala). Vive junto al config.toml (no va al repositorio: son las notas
de tus packs) y se sube desde la app (Ajustes → Biblioteca) o se copia a mano.

En el motor un clip es un patrón más, en grados sobre la nota larga: por eso sigue la armonía
igual que cualquier secuencia (armonía guiada, seguir pads, viaje, contracanto, modo según la
energía, escala de color) y se puede mutar, filtrar con el molde, pasar por el Déjà vu, etc.
«Como viene» lo deja sin variaciones; «notas exactas» toca los intervalos del MIDI (su modo y
sus cromatismos) sobre la raíz que manda la armonía en vez de la escala del tema.
"""

import json
import os
from pathlib import Path

from .azar import azar as azar_fijo

TIPOS = ("bajo", "riff", "arpegio", "melodia", "acordes", "largas")
NOMBRES_TIPO = {"bajo": "Bajos", "riff": "Riffs", "arpegio": "Arpegios", "melodia": "Melodías",
                "acordes": "Acordes", "largas": "Largas y pads"}
VOCES = ("alta", "baja")
NOTAS = ("escala", "exactas")
PASOS_COMPAS = 16
LARGO_MAX = 128

# Escalas con que el analizador lee los MIDIs (las del motor más la mayor).
ESCALAS_CLIP = {
    "menor": [0, 2, 3, 5, 7, 8, 10], "frigio": [0, 1, 3, 5, 7, 8, 10],
    "menor_armonica": [0, 2, 3, 5, 7, 8, 11], "frigio_dominante": [0, 1, 4, 5, 7, 8, 10],
    "dorico": [0, 2, 3, 5, 7, 9, 10], "hungara_menor": [0, 2, 3, 6, 7, 8, 11],
    "doble_armonica": [0, 1, 4, 5, 7, 8, 11], "mayor": [0, 2, 4, 5, 7, 9, 11],
}

_RUTA = Path(os.environ.get("GOA_BIBLIOTECA", Path(__file__).resolve().parent.parent / "biblioteca.json"))
TIPOS_MOLDE = ("hipnotico", "grupos3", "pedal", "octavas", "oriental", "dosvoces")   # goa/goapsy.py
_cache = {"clave": None, "datos": {"clips": []}, "por_id": {}}


def ubicar(carpeta):
    """La biblioteca vive junto al config.toml que usa el motor."""
    global _RUTA
    if not os.environ.get("GOA_BIBLIOTECA"):
        _RUTA = Path(carpeta) / "biblioteca.json"


def ruta():
    return _RUTA


def cargar():
    """Los datos de la biblioteca (en caché mientras el archivo no cambie). Sin archivo: vacía."""
    try:
        st = _RUTA.stat()
        clave = (str(_RUTA), st.st_mtime_ns, st.st_size)
    except OSError:
        clave = (str(_RUTA), None, None)
    if clave != _cache["clave"]:
        datos = {"clips": []}
        if clave[1] is not None:
            try:
                datos = validar(json.loads(_RUTA.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                datos = {"clips": []}
        _cache.update(clave=clave, datos=datos, por_id={c["id"]: c for c in datos["clips"]})
    return _cache["datos"]


def version():
    """Cambia cuando cambia el archivo (para la firma de las secuencias)."""
    cargar()
    return _cache["clave"][1]


def validar(datos):
    """Revisa un JSON de biblioteca y deja solo clips bien formados. ValueError si no sirve."""
    if not isinstance(datos, dict) or not isinstance(datos.get("clips"), list):
        raise ValueError("No es una biblioteca de Yantra (falta la lista de clips)")
    clips = []
    for c in datos["clips"]:
        try:
            voces = {v: [[int(x) for x in n[:6]] for n in c["voces"][v]]
                     for v in VOCES if isinstance(c.get("voces", {}).get(v), list)}
            if not voces.get("alta") or c.get("tipo") not in TIPOS:
                continue
            clips.append({
                "id": str(c["id"])[:24], "n": str(c.get("n", "?"))[:120], "pk": str(c.get("pk", ""))[:40],
                "tipo": c["tipo"], "tags": [str(t)[:20] for t in c.get("tags", [])][:6],
                "tonica": str(c.get("tonica", "")), "escala": c.get("escala") if c.get("escala") in ESCALAS_CLIP else "menor",
                "compases": max(1, min(8, int(c.get("compases", 1)))), "bpm": c.get("bpm"), "voces": voces,
            })
        except (KeyError, TypeError, ValueError, IndexError):
            continue
    if not clips:
        raise ValueError("La biblioteca no trae clips que Yantra pueda usar")
    res = {"version": datos.get("version", 1), "clips": clips}
    moldes = [m for m in (_molde(x) for x in datos.get("moldes") or []) if m]
    if moldes:
        res["moldes"] = moldes
    return res


def _molde(m):
    """Un molde de «Goa to Psytrance» bien formado, o None. Notas: [tick, semitonos desde la tónica, ticks, fuerza]."""
    try:
        compases = int(m["compases"])
        notas = [[int(x) for x in n[:4]] for n in m["notas"]]
        if m["tipo"] not in TIPOS_MOLDE or compases not in (1, 2, 4, 8) or not notas or m.get("escala") not in ESCALAS_CLIP:
            return None
        if any(len(n) < 4 or not 0 <= n[0] < compases * 96 or abs(n[1]) > 60 or n[2] < 1 or not 1 <= n[3] <= 127 for n in notas):
            return None
        res = {"id": str(m["id"])[:24], "n": str(m.get("n", "?"))[:60], "tipo": m["tipo"], "escala": m["escala"], "compases": compases, "notas": notas}
        if m.get("filtro"):
            res["filtro"] = [max(0, min(127, int(v))) for v in m["filtro"]][:128]
        return res
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def guardar(texto):
    """Guarda una biblioteca subida desde la app (valida antes de escribir). Devuelve el resumen."""
    datos = validar(json.loads(texto))
    _RUTA.parent.mkdir(parents=True, exist_ok=True)
    tmp = _RUTA.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, _RUTA)
    return resumen()


def resumen():
    clips = cargar()["clips"]
    tipos = {t: sum(1 for c in clips if c["tipo"] == t) for t in TIPOS}
    packs = sorted({c["pk"] for c in clips})
    return {"moldes": len(cargar().get("moldes") or []), "total": len(clips), "tipos": tipos, "packs": packs, "nombres_tipo": NOMBRES_TIPO}


def filtrar(tipo="", pack=""):
    return [c for c in cargar()["clips"] if (not tipo or c["tipo"] == tipo) and (not pack or c["pk"] == pack)]


def lista(tipo="", pack=""):
    """Para la app: los clips de ese tipo y pack, sin las notas."""
    return [{"id": c["id"], "n": c["n"], "pk": c["pk"], "tipo": c["tipo"], "tags": c["tags"],
             "tonica": c["tonica"], "escala": c["escala"], "compases": c["compases"],
             "voces": list(c["voces"])} for c in filtrar(tipo, pack)]


def opciones(cfg):
    """Las claves bib_* de una secuencia (o de cualquier dict de config)."""
    return {"clip": str(cfg.get("bib_clip", "") or ""), "tipo": cfg.get("bib_tipo", "") or "",
            "pack": cfg.get("bib_pack", "") or "", "voz": cfg.get("bib_voz", "alta"),
            "notas": cfg.get("bib_notas", "escala"), "tal_cual": bool(cfg.get("bib_tal_cual", False)),
            "desde": int(cfg.get("bib_desde", 0) or 0), "compases": int(cfg.get("bib_compases", 0) or 0)}


def elegir(seed, op):
    """El clip que toca: el fijado (`clip`) o, si no hay, uno del tipo y pack elegido según la seed."""
    cargar()
    if op["clip"] and op["clip"] in _cache["por_id"]:
        return _cache["por_id"][op["clip"]]
    candidatos = filtrar(op["tipo"], op["pack"])
    if not candidatos:
        return None
    return candidatos[int(azar_fijo(f"biblioteca:{seed}") * len(candidatos)) % len(candidatos)]


def tramo(clip, op):
    """(desde, compases) del tramo del clip que suena: todo el clip o unos compases desde uno."""
    total = clip["compases"]
    compases = op["compases"] if op["compases"] in (1, 2, 4, 8) else total
    compases = min(compases, total)
    desde = max(0, min(op["desde"], total - compases))
    return desde, compases


def patron(seed, op):
    """El patrón del motor para esta secuencia: un paso por semicorchea, en grados sobre la nota
    larga. Cada nota trae `sostener` (si dura más de un paso), su acento (las más fuertes del clip)
    y, para «notas exactas», `exacta` = (grado del clip, semitonos sobre su tónica) y `escala_clip`.
    Sin biblioteca o sin clips de ese tipo: un compás en silencio."""
    clip = elegir(seed, op)
    if clip is None:
        return [_silencio() for _ in range(PASOS_COMPAS)], None
    notas = clip["voces"].get(op["voz"]) or clip["voces"]["alta"]
    desde, compases = tramo(clip, op)
    largo = min(LARGO_MAX, compases * PASOS_COMPAS)
    inicio = desde * PASOS_COMPAS
    pasos = [_silencio() for _ in range(largo)]
    fuerzas = [n[5] for n in notas]
    acento = max(fuerzas) - 4 if fuerzas and max(fuerzas) - min(fuerzas) >= 8 else 999
    for paso, dura, grado, octava, st, vel in notas:
        k = paso - inicio
        if not 0 <= k < largo:
            continue
        p = {"suena": True, "grado": grado, "octava": octava, "acento": vel >= acento, "slide": False,
             "exacta": [grado, octava, st]}
        dura = min(dura, largo - k)
        if dura > 1:
            p["sostener"] = dura
        pasos[k] = p
    return pasos, clip


def semitonos_exactos(p, escala_clip):
    """Para «notas exactas»: cuántos semitonos se corre la nota del clip respecto de su grado en
    la escala del clip (los cromatismos). Si la mutación cambió la nota, 0 (ya es otra nota)."""
    ex = p.get("exacta")
    if not ex or ex[0] != p.get("grado") or ex[1] != p.get("octava", 0):
        return 0
    g = ex[0] + 7 * ex[1]
    o, i = divmod(g, 7)
    return ex[2] - (escala_clip[i] + 12 * o)


def nota_exacta(raiz, p, escala_clip, relacion=0):
    """Nota de «notas exactas»: el grado con los intervalos del modo del MIDI (no los de la
    escala del tema) desde la raíz que manda la armonía, más su cromatismo."""
    g = p["grado"] + relacion
    o, i = divmod(g, 7)
    return raiz + escala_clip[i] + 12 * o + semitonos_exactos(p, escala_clip)


def _silencio():
    return {"suena": False, "grado": 0, "acento": False, "slide": False, "octava": 0}
