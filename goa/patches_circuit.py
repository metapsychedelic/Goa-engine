"""Los sintes de la Circuit Tracks según el patch que suena.

Un patch trae su propio punto de filtro (casi siempre con el corte en 0 y la macro 5 abriéndolo), su modo
(mono, mono con autoglide, poli) y su glide. Con el pack cargado (.circuittrackspack), Yantra lee los 128 y
adapta en la salida lo que manda a los canales 1 y 2:

- El filtro (CC 74) sale por la macro que abre el corte de ese patch. 67 es el punto en que viene el patch: menos
  cierra, más abre, 127 es todo abierto. El reposo (al terminar una subida, al parar) es el punto del patch.
- La fuerza: 96 (la base de Yantra) sale como la elegida y el resto en proporción. En automático (-1) depende
  del patch: 120 si no responde a la fuerza y 104 si la fuerza le mueve el filtro o el volumen (medido en los
  proyectos de los dos packs: uno va parejo a 120, el otro entre 77 y 127 con la media en 104).
- La octava y la fuerza propias de cada número de patch, si se las pones.

Qué patch suena se sabe por los Program Change que pasan (los que manda Yantra y los que avisa la Circuit). Si no se
sabe, la nota y el filtro salen como siempre. Los datos del pack quedan en patches_circuit.json junto al config
(son del pack: nunca al repositorio).
"""

import io
import json
import os
import zipfile
from pathlib import Path

CC_FILTRO = 74
CENTRO = 67            # el valor de filtro de Yantra que equivale al punto del patch
BASE = 96              # la fuerza de las secuencias de Yantra
MODOS = ("mono", "mono con autoglide", "poli")
DESTINO_FILTRO = 21    # número del corte en la tabla de destinos de las macros
LARGO_PATCH = 340
AUTO = -1
FUERTE, SENSIBLE = 120, 104
OPCIONES = {"adaptar": True, "fuerza": AUTO}
MAX_PACKS = 12

_RUTA = Path(os.environ.get("GOA_PATCHES") or "patches_circuit.json")
_cache = {"ruta": None, "datos": None}


class Reposo(int):
    """Un valor de filtro que significa «vuelve a como estaba»: en la Circuit, el punto del patch."""


class Fijo(int):
    """Un valor que elegiste para el patch: suena y queda como su punto de reposo."""


# --- El pack ------------------------------------------------------------------------------------

def leer_patch(datos):
    """Un patch (sysex de 350 o 352 bytes): lo que hace falta para tocarlo bien."""
    if len(datos) < LARGO_PATCH + 2 or datos[0] != 0xF0 or datos[-1] != 0xF7:
        raise ValueError("no es un patch de la Circuit")
    p = datos[-LARGO_PATCH - 1:-1]
    macros = [p[204 + 17 * k:221 + 17 * k] for k in range(8)]
    cc, punto = CC_FILTRO, p[64]
    for k, m in enumerate(macros):
        destinos = [m[1 + 4 * j:5 + 4 * j] for j in range(4)]       # destino, desde, hasta, cuánto (64 = nada)
        if any(d[0] == DESTINO_FILTRO and d[2] > d[1] and d[3] > 64 for d in destinos):
            cc, punto = 80 + k, m[0]
            break
    return {"n": p[:16].decode("latin1").strip(" \0"), "modo": min(2, p[32]), "glide": p[33], "cc": cc, "punto": punto,
            "sensible": max(abs(p[69] - 64), abs(p[74] - 64))}


def leer_pack(datos):
    """(nombre, [128 patches]) de un .circuittrackspack (un zip con index.json y patches/)."""
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            indice = json.loads(z.read("index.json"))
            lista = indice.get("patches") or []
            if not lista or len(lista) > 128:
                raise ValueError("El pack no trae patches de sinte")
            patches = []
            for x in lista:
                if z.getinfo(x["url"]).file_size > 4096:
                    raise ValueError("Un patch del pack es demasiado grande")
                patches.append(leer_patch(z.read(x["url"])))
    except (zipfile.BadZipFile, KeyError, TypeError, AttributeError, UnicodeDecodeError) as e:
        raise ValueError(f"No parece un pack de la Circuit Tracks (.circuittrackspack): {e}") from None
    return str(indice.get("name") or "Pack")[:60], patches


# --- Lo guardado --------------------------------------------------------------------------------

def ubicar(carpeta):
    global _RUTA
    if not os.environ.get("GOA_PATCHES"):
        _RUTA = Path(carpeta) / "patches_circuit.json"


def _num(v, defecto, lo, hi):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return defecto


def cargar():
    if _cache["ruta"] != _RUTA or _cache["datos"] is None:
        try:
            d = json.loads(_RUTA.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        d = d if isinstance(d, dict) else {}
        op = d.get("opciones") if isinstance(d.get("opciones"), dict) else {}
        packs = {k: v for k, v in (d.get("packs") or {}).items() if isinstance(v, list) and v}
        _cache.update(ruta=_RUTA, datos={
            "usar": d.get("usar") if d.get("usar") in packs else next(iter(packs), ""), "packs": packs,
            "opciones": {"adaptar": bool(op.get("adaptar", True)), "fuerza": _num(op.get("fuerza"), AUTO, AUTO, 127)},
            "ajustes": d.get("ajustes") if isinstance(d.get("ajustes"), dict) else {}})
    return _cache["datos"]


def _guardar(d):
    tmp = _RUTA.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, _RUTA)
    _cache.update(ruta=_RUTA, datos=d)


def sumar(nombre, patches, heredar=False):
    """Guarda los patches de un pack (leer_pack) y lo deja en uso. `heredar`: la octava y la fuerza que tenía cada
    número en el pack de antes siguen, si es el mismo patch."""
    d = json.loads(json.dumps(cargar()))
    if heredar and d["usar"] and d["usar"] != nombre:
        viejos = d["packs"][d["usar"]]
        d["ajustes"][nombre] = {k: v for k, v in (d["ajustes"].get(d["usar"]) or {}).items()
                                if int(k) <= min(len(viejos), len(patches)) and viejos[int(k) - 1]["n"] == patches[int(k) - 1]["n"]}
    d["packs"].pop(nombre, None)
    d["packs"][nombre] = patches
    while len(d["packs"]) > MAX_PACKS:
        d["packs"].pop(next(iter(d["packs"])))
    d["usar"] = nombre
    _guardar(d)
    return nombre, len(patches)


def cambiar(pedido):
    """{usar, adaptar, fuerza} y, con «patch» (1-128), su {octava, fuerza_patch} (0 y -1 = nada propio)."""
    d = json.loads(json.dumps(cargar()))
    if pedido.get("usar") in d["packs"]:
        d["usar"] = pedido["usar"]
    if "adaptar" in pedido:
        d["opciones"]["adaptar"] = bool(pedido["adaptar"])
    if "fuerza" in pedido:
        d["opciones"]["fuerza"] = _num(pedido["fuerza"], AUTO, AUTO, 127)
    if pedido.get("patch") and d["usar"]:
        n = str(_num(pedido["patch"], 1, 1, 128))
        propios = d["ajustes"].setdefault(d["usar"], {})
        antes = propios.get(n) or {}
        x = {"octava": _num(pedido.get("octava", antes.get("octava")), 0, -3, 3),
             "fuerza": _num(pedido.get("fuerza_patch", antes.get("fuerza")), -1, -1, 127)}
        if x == {"octava": 0, "fuerza": -1}:
            propios.pop(n, None)
        else:
            propios[n] = x
    _guardar(d)
    return d


def perfil(programa):
    """El patch `programa` (0-127) del pack en uso, o None."""
    d = cargar()
    lista = d["packs"].get(d["usar"]) or []
    return lista[programa] if programa is not None and 0 <= programa < len(lista) else None


def ajuste(programa):
    d = cargar()
    return (d["ajustes"].get(d["usar"]) or {}).get(str(programa + 1)) or {} if programa is not None else {}


# --- La salida ----------------------------------------------------------------------------------

def filtro(valor, punto):
    """De la escala de Yantra (67 = como viene el patch) a la del patch: 0 y 127 son los mismos."""
    centro = max(35, min(95, punto))      # un patch muy cerrado o muy abierto igual tiene recorrido para ambos lados
    if valor <= CENTRO:
        return round(valor * centro / CENTRO)
    return round(centro + (valor - CENTRO) * (127 - centro) / (127 - CENTRO))


def meta_general(perfil_patch, elegida):
    """La fuerza para un patch sin una propia: la elegida, o la automática según si el patch responde a ella."""
    if elegida >= 0:
        return elegida
    return SENSIBLE if perfil_patch and perfil_patch["sensible"] else FUERTE if perfil_patch else 0


def fuerza(valor, meta):
    """96 sale como `meta`; más suave, en proporción; más fuerte, hasta 127."""
    if meta <= 0:
        return valor
    v = valor * meta / BASE if valor <= BASE else meta + (valor - BASE) * (127 - meta) / (127 - BASE)
    return max(1, min(127, round(v)))


def es_circuit(salida):
    return "circuit" in str(salida or "").lower()


class Adaptador:
    """Traduce los mensajes hacia los sintes de la Circuit. Uno por programa: lo usa Puertos.enviar."""

    def __init__(self):
        self.patch = {0: None, 1: None}      # canal -> programa (0-127) que suena
        self.punto = {}                      # canal -> el punto que elegiste a mano para este patch
        self.notas = {}                      # (canal, nota pedida) -> nota que se mandó

    def _cambio(self, canal, programa):
        self.patch[canal] = programa
        self.punto.pop(canal, None)

    def suena(self, canal, programa):
        """Lo que contestó la Circuit al preguntarle: si es el que ya creía, el punto que elegiste sigue."""
        if self.patch[canal] != programa:
            self._cambio(canal, programa)

    def ver(self, tipo, canal, a, b=0):
        """Algo que avisó la propia Circuit: cambiaste de patch o moviste la macro del filtro en la máquina."""
        if tipo == "program_change":
            if canal in self.patch:
                self._cambio(canal, a)
        elif tipo == "control_change" and canal in self.patch:
            p = perfil(self.patch[canal])
            if p and a == p["cc"]:
                self.punto[canal] = b

    def traducir(self, salida, tipo, canal, a, b):
        """[(tipo, a, b)] que hay que mandar."""
        if not es_circuit(salida):
            return ((tipo, a, b),)
        if tipo == "program_change":
            if canal in self.patch:
                self._cambio(canal, a)
            elif canal == 15:                # otro proyecto: trae sus propios patches y ya no se sabe cuáles son
                self._cambio(0, None)
                self._cambio(1, None)
            return ((tipo, a, b),)
        if canal not in self.patch:
            return ((tipo, a, b),)
        op = cargar()["opciones"]
        if tipo == "note_off" or tipo == "note_on" and b == 0:
            return ((tipo, self.notas.pop((canal, a), a), b),)
        if not op["adaptar"]:
            if tipo == "note_on":
                self.notas.pop((canal, a), None)
            return ((tipo, a, b),)
        n = self.patch[canal]
        p, x = perfil(n), ajuste(n)
        if tipo == "note_on":
            sale = a + 12 * x.get("octava", 0)
            sale = sale if 0 <= sale <= 127 else a
            propia = x.get("fuerza", -1)
            antes = self.notas.pop((canal, a), a)
            self.notas[(canal, a)] = sale
            v = fuerza(b, propia if propia >= 0 else meta_general(p, op["fuerza"]))
            return ((tipo, sale, v),) if antes in (a, sale) else (("note_off", antes, 0), (tipo, sale, v))
        if tipo == "control_change" and p:
            if a == CC_FILTRO:
                if isinstance(b, Reposo):
                    v = self.punto.get(canal, p["punto"])
                else:
                    v = filtro(int(b), p["punto"])
                    if isinstance(b, Fijo):
                        self.punto[canal] = v
                return ((tipo, p["cc"], v),)
            if a == p["cc"] and isinstance(b, Fijo):
                self.punto[canal] = int(b)
        return ((tipo, a, b),)


def estado(adaptador):
    """Para la app."""
    d = cargar()

    def de(canal):
        n = adaptador.patch[canal]
        p = perfil(n)
        return {"patch": None if n is None else n + 1, "perfil": dict(p, modo_nombre=MODOS[p["modo"]]) if p else None,
                "punto": adaptador.punto.get(canal, p["punto"] if p else None), "ajuste": dict({"octava": 0, "fuerza": -1}, **ajuste(n)),
                "fuerza": meta_general(p, d["opciones"]["fuerza"])}
    return {"usar": d["usar"], "packs": list(d["packs"]), "opciones": d["opciones"], "sintes": [de(0), de(1)],
            "nombres": [p["n"] for p in d["packs"].get(d["usar"]) or []]}
