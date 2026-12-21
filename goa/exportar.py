"""Etapa 5 de la beta: el tema del Estudio sale a Yantra Vivo (en la Raspberry) y a la Circuit.

- `exportar_vivo`: copia congelada del tema (las notas ya están en los clips) en `vivo_temas/` junto al
  config; Yantra Vivo la toca con el mismo reproductor del Estudio. Va con un chequeo de lo que podría
  fallar en vivo (`chequeo`).
- `ncs`: un proyecto .ncs de la Circuit para el tema: nombre, BPM, escala, el kit de la batería (sample
  de cada Drum) y los patrones vacíos (las notas las manda Yantra). Usa circuit-tracks-tools (la misma
  librería del editor de templates); si no está instalada, avisa cómo instalarla.
"""

import json
import re
import time
from pathlib import Path

from . import estudio

ESCALAS_CIRCUIT = {"frigio": "phrygian", "menor": "minor", "dorico": "dorian", "menor_armonica": "harmonic minor",
                   "hungara_menor": "hungarian minor", "mayor": "major", "mixolidio": "mixolydian"}


def _carpeta():
    c = estudio.ruta().parent / "vivo_temas"
    c.mkdir(exist_ok=True)
    return c


def _archivo(nombre):
    limpio = re.sub(r"[^\w\- ]", "", str(nombre)).strip()[:48] or "Tema"
    return _carpeta() / f"{limpio}.json"


def chequeo(a, salidas=None, muestras=None):
    """Lo que conviene revisar antes de tocarlo en vivo: [(nivel, texto)] con nivel «error» o «aviso»."""
    res = []
    pistas = {p["id"]: p for p in a.get("pistas", [])}
    usadas = {r["pista"] for r in a.get("regiones", [])}
    for tr in a.get("transiciones",[]):
        if tr.get("on",True):
            for capa in ("bateria","fx","sinte","filtro","pivote"):
                m=tr.get(capa) or {}
                if m.get("on"): usadas.add(m.get("pista"))
    if not a.get("regiones"):
        res.append(("error", "El tema no tiene ninguna región"))
    rutas = {}
    for p in pistas.values():
        if p["id"] in usadas and p.get("tipo") != "samples":
            if not p.get("salida"):
                res.append(("aviso",f"«{p['nombre']}»: sin ruta MIDI, no sonará"))
            elif not p.get("mute"):
                ruta=(p["salida"],p["canal"])
                if ruta in rutas:
                    otra=rutas[ruta]
                    compartible=all(x.get("tipo")=="notas" and x["id"].startswith("sec") and x["id"][3:].isdigit() for x in (p,otra))
                    res.append(("aviso" if compartible else "error",f"«{p['nombre']}» comparte salida/canal MIDI con «{otra['nombre']}»"))
                rutas[ruta]=p
        if p["id"] not in usadas and not p.get("auto") and not p.get("patches"):
            res.append(("aviso", f"La pista «{p['nombre']}» no tiene nada"))
        if salidas is not None and p.get("tipo") != "samples" and p.get("salida") and p["salida"] not in salidas:
            res.append(("error", f"La pista «{p['nombre']}» va a {p['salida']}, que no está en la configuración de Yantra"))
        if p.get("tipo") == "bateria" and p["id"] in usadas and all(x < 0 for x in p.get("samples") or [-1]):
            res.append(("aviso", f"«{p['nombre']}»: ninguna Drum tiene sample elegido; suena lo que tenga el proyecto de la Circuit"))
        if p.get("tipo") == "samples" and muestras is not None:
            for s in p.get("slots") or []:
                if s.get("muestra") and s["muestra"] not in muestras:
                    res.append(("error", f"«{p['nombre']}»: falta el sample {s['muestra']} en la Raspberry"))
    t = a.get("tema") or {}
    if any(p.get("salida", "").lower().startswith("circuit") for p in pistas.values()) and not t.get("circuit_proyecto"):
        res.append(("aviso", "No elegiste el proyecto de la Circuit de este tema: en el vivo no la va a cambiar"))
    return res


def exportar_vivo(a, salidas=None, muestras=None):
    a = estudio.validar(a)
    a["activo"] = False
    avisos = chequeo(a, salidas, muestras)
    f = _archivo(a["tema"]["nombre"])
    datos = {"version": 1, "exportado": int(time.time()), "nombre": a["tema"]["nombre"], "arreglo": a,
             "avisos": [list(x) for x in avisos]}
    f.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return f.stem, avisos


def temas_vivo():
    res = []
    for f in sorted(_carpeta().glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            a = d["arreglo"]
            t = a.get("tema") or {}
            res.append({"archivo": f.stem, "nombre": d.get("nombre", f.stem), "exportado": d.get("exportado"),
                        "bpm": t.get("bpm"), "tonica": t.get("tonica"), "escala": t.get("escala"),
                        "compases": sum(p.get("compases", 0) for p in a.get("partes", [])),
                        "partes": [p.get("nombre", "") for p in a.get("partes", [])],
                        "circuit_proyecto": t.get("circuit_proyecto", 0), "avisos": d.get("avisos", []),
                        "pistas": [{"id": p["id"], "nombre": p["nombre"], "tipo": p.get("tipo", "notas")} for p in a.get("pistas", [])]})
        except (OSError, ValueError, KeyError):
            continue
    return res


def abrir_vivo(archivo):
    f = _archivo(archivo)
    if not f.exists():
        raise ValueError("Ese tema no está exportado")
    return estudio.validar(json.loads(f.read_text(encoding="utf-8"))["arreglo"])


def borrar_vivo(archivo):
    f = _archivo(archivo)
    if f.exists():
        f.unlink()


def cancion_circuit(a):
    """El tema como canción de circuit-tracks-tools (lo que necesita la Circuit; las notas las pone Yantra)."""
    t = a.get("tema") or {}
    sonidos = {}
    bat = next((p for p in a.get("pistas", []) if p.get("tipo") == "bateria"), None)
    for k in range(4):
        smp = (bat.get("samples") if bat else None) or [-1] * 4
        if smp[k] >= 0:
            sonidos[f"drum{k + 1}"] = {"sample": smp[k], "level": 100}
    return {"name": re.sub(r"[^\w\- ]", "", t.get("nombre", "Tema"))[:16] or "Tema", "bpm": int(t.get("bpm", 140)), "swing": 50,
            "scale": {"root": t.get("tonica", "F"), "type": ESCALAS_CIRCUIT.get(t.get("escala"), "minor")},
            "sounds": sonidos, "fx": {"reverb_preset": "hall", "delay_preset": "8th dotted ping pong", "reverb_sends": {}, "delay_sends": {}},
            "patterns": {"p1": {"length": 32, "tracks": {}}}}


def ncs(a):
    try:
        from circuit_tracks.song import parse_song, song_to_ncs
    except ImportError:
        raise ValueError("Para el .ncs falta circuit-tracks-tools en la Raspberry: pip3 install --user --break-system-packages "
                         "circuit-tracks-tools (o expórtalo desde el editor de templates en el PC)") from None
    cancion = cancion_circuit(a)
    try:
        return song_to_ncs(parse_song(cancion))
    except Exception:  # noqa: BLE001 - una escala que la librería no conozca: va en menor natural
        cancion["scale"]["type"] = "minor"
        return song_to_ncs(parse_song(cancion))
