"""Las tablas propias del usuario en la FM-1 (Shrub): leer de su banco (.shrubbank) cómo se llaman, cuánto suenan y para qué sirven.

Importa aunque no se usen: Shrub las mete en su lista antes de la última de fábrica, así que con 35 propias la lista pasa de
66 a 101 y el número de CADA tabla cambia (comprobado en el motor del editor, 1-1-2027). Aquí no se guarda el audio de
ninguna tabla ni ningún parche: solo nombre, nivel y usos. El banco no va al repositorio; a la Raspberry se pasa el archivo o
un código corto (`goa-ports --fm1 --tablas …`), que queda en `~/fm1_tablas.json`.
"""
import base64
import json
import math
import struct
import zlib
from pathlib import Path

from . import shrub

RUTA = Path.home() / "fm1_tablas.json"
CATEGORIAS = ("BASS", "LEAD", "MISC", "PAD", "PLUCK", "SEQ", "SYNTH")
USOS = {"BASS": ("acido",), "LEAD": ("lead", "psico"), "PAD": ("morph",), "PLUCK": ("perc",), "SEQ": ("acido", "perc"), "SYNTH": ("lead",), "MISC": ("psico", "fx")}
CUADRO, CABEZA = 544, 512


def _cuadro(x):
    """(nivel en dB con los agudos atenuados, brillo) de un ciclo de 256 muestras."""
    s = suma = peso = 0.0
    for h in range(1, 64):
        a = sum(y * math.cos(math.tau * h * i / 256) for i, y in enumerate(x))
        b = sum(y * math.sin(math.tau * h * i / 256) for i, y in enumerate(x))
        q = math.hypot(a, b) / 128 / 127
        s += q * q / (1 + (h * 185 / 1200) ** 4) / 2
        suma, peso = suma + q, peso + q * h
    return 10 * math.log10(s + 1e-9), peso / suma if suma else 0


def _parche(datos):
    """{parámetro: bytes} de un parche guardado."""
    r, i = {}, 0
    while i + 2 <= len(datos):
        k, n = datos[i], datos[i + 1]
        x = datos[i + 2:i + 2 + n]
        if k == 255 and x:
            k, x = 255 + x[0], x[1:]
        r[k] = x
        i += 2 + n
    return r


def leer(ruta):
    """[{n: nombre, c: cuadros, db: nivel, u: tipos en que sirve, p: tipos en que el usuario ya la usa}], en el orden de la lista de Shrub."""
    return _leer(json.loads(Path(ruta).read_text()))


def de_banco(j, ruta=None):
    """Lo mismo, con el banco ya leído (subido desde la pantalla). Queda guardado."""
    try:
        lista = _leer(j)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, struct.error) as e:
        raise ValueError(f"No pude leer las tablas: {e}") from e
    (ruta or RUTA).write_text(json.dumps(lista, ensure_ascii=False))
    return lista


def _leer(j):
    if not isinstance(j, dict) or j.get("format") != "shrub-bank":
        raise ValueError("no es un banco de Shrub (.shrubbank)")
    usa = {}
    for s in j.get("slots") or []:
        if not s:
            continue
        b = base64.b64decode(s)
        nombre, cat = b[2:18].split(b"\0")[0].decode("latin1"), CATEGORIAS[b[1]] if b[1] < len(CATEGORIAS) else "MISC"
        p = _parche(b[20:20 + int.from_bytes(b[18:20], "little")])
        for k in (316, 317):                         # el nombre de la tabla propia de A y de B
            t = p.get(k, b"").split(b"\0")[0].decode("latin1").strip()
            if t:
                usa.setdefault(t, set()).update(("rise",) if "RISE" in nombre else USOS[cat])
    res = []
    for b in j.get("banks") or []:
        if not b:
            continue
        b = base64.b64decode(b)
        if b[:4] != b"SHWT":
            raise ValueError("no entiendo las tablas de este banco")
        for i in range(min(16, b[6])):
            nombre, cuadros, desde = struct.unpack_from("<6sHI", b, 32 + 12 * i)
            nombre, ini = nombre.split(b"\0")[0].decode("latin1").strip(), CABEZA + desde
            if not cuadros or ini + cuadros * CUADRO > len(b):
                raise ValueError(f"la tabla {nombre} está cortada")
            xs = [_cuadro(struct.unpack_from("256b", b, ini + CUADRO * f)) for f in range(0, cuadros, max(1, cuadros // 8))]
            nivel, brillo = sum(x[0] for x in xs) / len(xs), sum(x[1] for x in xs) / len(xs)
            sirve = [t for t, si in (("lead", brillo < 25), ("psico", cuadros > 2), ("morph", cuadros > 4 and brillo < 35), ("acido", brillo < 30),
                                     ("perc", brillo < 30), ("rise", cuadros > 5), ("fx", True)) if si]
            # de lo medido en la onda a lo medido en el motor con filtro (20 tablas de fábrica, en los dos lados)
            res.append({"n": nombre, "c": cuadros, "db": round(1.3 * nivel - 11), "u": sirve, "p": sorted(usa.get(nombre, ()))})
    return limpiar(res)


def limpiar(lista):
    """Revisa lo que llega de afuera y separa los nombres repetidos."""
    res, vistos = [], set(shrub.TABLAS)
    for t in lista[:48]:
        n, k = str(t["n"])[:16], 2
        while n in vistos:
            n, k = f"{str(t['n'])[:16]} ({k})", k + 1
        vistos.add(n)
        res.append({"n": n, "c": int(t["c"]), "db": max(-90, min(0, int(t["db"]))), "u": [x for x in t["u"] if x in shrub.TIPOS], "p": [x for x in t["p"] if x in shrub.TIPOS]})
    return res


def codigo(lista):
    """La lista en un texto corto, para pegarlo en la consola de la Raspberry."""
    f = [[t["n"], t["c"], t["db"], "".join(str(shrub.TIPOS.index(x)) for x in t["u"]), "".join(str(shrub.TIPOS.index(x)) for x in t["p"])] for t in lista]
    return base64.urlsafe_b64encode(zlib.compress(json.dumps(f, separators=(",", ":")).encode(), 9)).decode().rstrip("=")


def de_codigo(texto):
    d = zlib.decompressobj()
    f = json.loads(d.decompress(base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4)), 20000))
    return limpiar([{"n": n, "c": c, "db": db, "u": [shrub.TIPOS[int(x)] for x in u], "p": [shrub.TIPOS[int(x)] for x in p]} for n, c, db, u, p in f])


def elegir(que, ruta=None):
    """Las tablas propias con que se trabaja: las de un archivo o código nuevo (quedan guardadas), ninguna («no») o las de la última vez."""
    ruta = ruta or RUTA
    if not que:
        try:
            return limpiar(json.loads(ruta.read_text()))
        except (OSError, ValueError, KeyError, TypeError):
            return []
    if que == "no":
        ruta.unlink(missing_ok=True)
        return []
    try:
        lista = leer(que) if que.endswith(".shrubbank") else de_codigo(que)
    except (OSError, ValueError, KeyError, TypeError, IndexError, struct.error, zlib.error) as e:
        raise ValueError(f"No pude leer las tablas: {e}") from e
    ruta.write_text(json.dumps(lista, ensure_ascii=False))
    return lista
