"""Capa «Fin de frase» del Estudio: remates, resolución y adornos al sonar (no cambian el clip).

Cada pista de notas puede tener una capa (`pista["fin"]`) que se aplica en cada fin de frase
(cada N compases dentro de la parte, o solo al final de la parte) sobre lo que toca el clip:

- **Remate del bajo**: las figuras de remate de Yantra por estilo (`bajo.REMATES`), los de los
  packs, variación de alturas, nota larga y marca, como el motor (desde la raíz del acorde).
- **Fusas**: las notas del último tiempo se parten en dos fusas (la 2.ª repite o salta la octava).
- **Resolución**: la frase cierra en la tónica, la raíz del acorde o la quinta, o queda en tensión
  (♭2); cómo llega (directo, por grado desde arriba o abajo, cayendo una octava) y cuánto toca.
- **Cierre con la raga**: el pakad de la raga (en Hijaz, la caída ♭6 5 4 3 ♭2 1) en las últimas notas.
- **Adornos** (`goa/raga.py`): kan (nota de gracia), trino en las notas que la raga hace temblar y,
  con pitch bend, meend (deslizarse desde otra nota) y andolan (oscilación lenta). El pitch bend
  siempre vuelve a 0 (centro) al terminar cada gesto, y el reproductor lo deja en 0 al parar.
- **Trino de semitono**: ráfaga de fusas entre una nota del final de la frase y su vecina a un
  semitono en la escala del momento (arriba si la hay, si no abajo). No depende de la raga.

Cada fin de frase tiene su seed (la de la capa + dónde cae), y en `arreglo["fines"]` se puede
cambiar por zona: auto (la capa), propio (sus ajustes y su seed), sin (nada) o a mano (nada: suena
el clip tal cual, que se edita en el piano roll).
"""
import math
import random

from . import raga as R
from .bajo import CON_REMATES_PACK, GRADOS_REMATE, REMATES, REMATES_PACK

TICKS_PASO = 6
TICKS_COMPAS = 96

RESOLVER = ("", "tonica", "raiz", "quinta", "tension")
LLEGADA = ("directo", "arriba", "abajo", "octava")
ZONAS = (1, 4, 8)            # 1 = solo la última nota; 4 / 8 = pasos antes del fin
DONDE = ("frase", "parte")
MODOS = ("auto", "propio", "sin", "mano")
RAGAS = tuple(R.RAGAS)
# Rango de pitch bend de cada máquina por defecto (semitonos): el FM-1 con Shrub guarda BEND RANGE
# por preset (2 de fábrica); la MC-101, el de cada tono (2 es lo común); la Circuit Tracks, el
# «pitchbend» de cada oscilador (CC 28 y 40, 12 de fábrica). Se cambia por pista.
RANGO_DEFECTO = 2

DEFECTO = {"activo": False, "seed": "F1", "frase": 4, "donde": "frase",
           "remate": False, "estilo": "", "var": 0.3, "pack": 0.0, "larga": 0.0, "marca": 1.0,
           "fusas": 0.0, "resolver": "tonica", "llegada": "directo", "zona": 8,
           "cierre": False, "raga": "hijaz", "adornos": 0.0, "trino": 0.0, "ligado": True, "bend": False, "bend_rango": RANGO_DEFECTO,
           "usada": False}   # usada: la app ya le puso lo de su máquina (remate en el bajo, rango de bend)
CAMPOS = tuple(k for k in DEFECTO if k != "activo")


def _f(x, d, a=0.0, b=1.0):
    try:
        return max(a, min(b, float(x)))
    except (TypeError, ValueError):
        return d


def _i(x, d, a, b):
    try:
        return max(a, min(b, int(x)))
    except (TypeError, ValueError):
        return d


def _campos(d, base):
    """Los campos de una capa (o de una zona «propia») validados sobre `base`."""
    c = dict(base)
    if "seed" in d:
        c["seed"] = str(d["seed"])[:24] or base["seed"]
    if "frase" in d:
        c["frase"] = _i(d["frase"], base["frase"], 1, 16)
    if d.get("donde") in DONDE:
        c["donde"] = d["donde"]
    for k in ("remate", "cierre", "bend", "usada", "ligado"):
        if k in d:
            c[k] = bool(d[k])
    if "estilo" in d:
        c["estilo"] = d["estilo"] if d["estilo"] in REMATES else ""
    for k in ("var", "pack", "larga", "marca", "fusas", "adornos", "trino"):
        if k in d:
            c[k] = _f(d[k], base[k])
    if d.get("resolver") in RESOLVER:
        c["resolver"] = d["resolver"]
    if d.get("llegada") in LLEGADA:
        c["llegada"] = d["llegada"]
    if "zona" in d:
        z = _i(d["zona"], base["zona"], 1, 8)
        c["zona"] = min(ZONAS, key=lambda x: abs(x - z))
    if d.get("raga") in RAGAS:
        c["raga"] = d["raga"]
    if "bend_rango" in d:
        c["bend_rango"] = _i(d["bend_rango"], base["bend_rango"], 1, 48)
    return c


def validar_capa(d, viejo=""):
    """La capa de una pista. `viejo`: el «Resuelve» de 0.199.0 (parte/frase) pasa a una capa activa."""
    if not isinstance(d, dict):
        d = {}
        if viejo in ("parte", "frase"):
            d = {"activo": True, "donde": viejo}
    c = _campos(d, DEFECTO)
    c["activo"] = bool(d.get("activo"))
    return c


def validar_zonas(d, ids):
    """{"pista@pulso": {"modo": …, "seed": …, otros campos si es propia}}."""
    res = {}
    if not isinstance(d, dict):
        return res
    for k, v in list(d.items())[:2000]:
        if not isinstance(k, str) or "@" not in k or not isinstance(v, dict):
            continue
        pid, _, t = k.rpartition("@")
        if pid not in ids or not t.isdigit() or v.get("modo") not in MODOS or v["modo"] == "auto":
            continue
        z = {"modo": v["modo"]}
        if v["modo"] == "propio":
            z.update({c: x for c, x in _campos(v, dict(DEFECTO, **{c: v[c] for c in ("seed",) if c in v})).items() if c in v})
        res[f"{pid}@{int(t)}"] = z
    return res


def fines(partes, capa):
    """Pulsos donde termina cada frase (y cada parte) según la capa."""
    res, x = set(), 0
    for p in partes:
        largo = p["compases"] * TICKS_COMPAS
        if capa["donde"] == "frase":
            res.update(x + k * TICKS_COMPAS for k in range(capa["frase"], p["compases"], capa["frase"]))
        x += largo
        res.add(x)
    return sorted(res)


def _cerca(clase, nota):
    abajo = nota - (nota - clase) % 12
    return abajo if nota - abajo <= 6 or abajo + 12 > 127 else abajo + 12


def _med(xs, d):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else d


def aplicar(emitidas, desde, hasta, pid, capa, zonas, armonia, estilo_clip, salida, canal, propio=False):
    """Aplica la capa a las notas de una región: `emitidas` [[t, salida, canal, nota, vel, dur]] en
    pulsos del tema (se cambia en su lugar). `armonia(compas)` → (tónica, raíz del acorde, Tonalidad)
    o None. `propio`: es un bajo que ya remata con sus figuras. Devuelve los mensajes de pitch bend [(t, valor)] (siempre terminan en 0)."""
    bends = []
    if not capa.get("activo"):
        return bends
    for fin in capa["_fines"]:
        if not desde < fin <= hasta:
            continue
        z = zonas.get(f"{pid}@{fin}") or {}
        modo = z.get("modo", "auto")
        if modo in ("sin", "mano"):
            continue
        c = dict(capa, **{k: v for k, v in z.items() if k in CAMPOS}) if modo == "propio" else capa
        seed = f"{c['seed']}:{fin}" if not (modo == "propio" and "seed" in z) else f"{z['seed']}:{fin}"
        arm = armonia((fin - 1) // TICKS_COMPAS)
        if arm is None:
            continue
        _una(emitidas, fin, c, seed, arm, estilo_clip, salida, canal, bends, propio and modo != "propio")
    return bends


def _en(emitidas, a, b):
    return sorted((n for n in emitidas if a <= n[0] < b), key=lambda n: (n[0], n[3]))


def _una(emitidas, fin, c, seed, arm, estilo_clip, salida, canal, bends, propio=False):
    tonica, raiz_pc, ton = arm
    ini_compas = fin - TICKS_COMPAS
    rng = random.Random(seed)
    # 1) Remate del bajo (como Bajo._remate del motor), para notas traídas o escritas a mano. Un bajo que ya remata con
    # sus figuras (`propio`) no se toca: el remate y la resolución de la capa lo aplastaban a la tónica.
    if c["remate"] and not propio:
        _remate_bajo(emitidas, ini_compas, fin, c, rng, raiz_pc, ton, c["estilo"] or estilo_clip, salida, canal)
    # 2) Cierre con la raga o resolución.
    zona = _en(emitidas, fin - max(c["zona"], 1) * TICKS_PASO, fin) if c["zona"] > 1 else []
    ultima = max((n for n in emitidas if fin - 8 * TICKS_PASO <= n[0] < fin), key=lambda n: (n[0], n[3]), default=None)
    if propio:
        pass
    elif c["cierre"] and c["raga"] in R.RAGAS:
        pak = R.RAGAS[c["raga"]]["pakad"]
        notas = _en(emitidas, ini_compas + TICKS_COMPAS // 2, fin)
        if notas:
            cola = notas[-len(pak):]
            final = _cerca(tonica, cola[-1][3])
            for n, s in zip(cola, pak[-len(cola):]):
                n[3] = max(0, min(127, final + s))
    elif c["resolver"] and ultima is not None:
        if c["resolver"] == "tension":
            destino = (tonica + 1) % 12
        else:
            destino = {"tonica": tonica, "raiz": raiz_pc, "quinta": (tonica + 7) % 12}[c["resolver"]]
        objetivo = _cerca(destino, ultima[3])
        for n in zona:
            n[3] = _cerca(destino, n[3])
        ultima[3] = objetivo
        if c["llegada"] != "directo":
            antes = [n for n in emitidas if ini_compas <= n[0] < ultima[0]]
            if antes:
                prev = max(antes, key=lambda n: (n[0], n[3]))
                if c["llegada"] == "octava":
                    prev[3] = min(127, objetivo + 12)
                else:
                    paso = 1 if c["llegada"] == "arriba" else -1
                    prev[3] = ton.nota(objetivo, paso, "escala")
    # 3) Fusas: el último tiempo se parte en dos.
    if c["fusas"] and rng.random() < c["fusas"]:
        for n in _en(emitidas, fin - 4 * TICKS_PASO, fin):
            mitad = max(1, TICKS_PASO // 2)
            if n[5] < 2 or n[0] + mitad >= fin:
                continue
            n[5] = mitad
            segunda = n[3] + (12 if rng.random() < 0.35 and n[3] + 12 <= 127 else 0)
            emitidas.append([n[0] + mitad, n[1], n[2], segunda, min(127, n[4] + 6), mitad])
    # 4) Adornos de la raga en el último compás de la frase.
    if c["adornos"] and c["raga"] in R.RAGAS:
        _adornos(emitidas, ini_compas, fin, c, rng, tonica, bends)
    # 5) Trino de semitono. Azar propio: subirlo no cambia lo demás de la frase.
    if c["trino"] and random.Random(f"{seed}:trino").random() < c["trino"]:
        _trino(emitidas, fin, c["ligado"], ton)


def _remate_bajo(emitidas, ini, fin, c, rng, raiz_pc, ton, estilo, salida, canal):
    estilo = estilo if estilo in REMATES else "rolling"
    if c["pack"] and estilo in CON_REMATES_PACK and rng.random() < c["pack"]:
        remate = dict(rng.choice(REMATES_PACK))
    else:
        remate = dict(REMATES[estilo][(fin // TICKS_COMPAS) % 2])
    if not remate:
        return
    grados = GRADOS_REMATE["octava"]
    for lugar in sorted(remate):
        if rng.random() < c["var"]:
            remate[lugar] = rng.choice([g for g in grados if g != remate[lugar]])
    if estilo == "offbeat":
        remate = {l: g + 7 if l % 4 in (1, 3) and g < 3 else g for l, g in remate.items()}
    compas = _en(emitidas, ini, fin)
    if not compas:
        return
    vel = _med([n[4] for n in compas], 100)
    dur = min(TICKS_PASO, _med([n[5] for n in compas], TICKS_PASO - 1))
    raiz = _cerca(raiz_pc, min(n[3] for n in compas))
    desde = ini + (min(remate) // 4 * 4) * TICKS_PASO
    for n in [n for n in emitidas if desde <= n[0] < fin]:
        emitidas.remove(n)
    fuerte = round(vel + (min(127, vel + 25) - vel) * c["marca"])
    larga = None
    if len(remate) > 2 and rng.random() < c["larga"]:
        larga = rng.choice(sorted(remate)[:-1])
    lugares = sorted(remate)
    for k, lugar in enumerate(lugares):
        nota = ton.nota(raiz, remate[lugar], "escala")
        d = dur
        if lugar == larga:
            d = max(dur, (lugares[k + 1] - lugar) * TICKS_PASO - 1)
        emitidas.append([ini + lugar * TICKS_PASO, salida, canal, nota, fuerte, d])


def _adornos(emitidas, ini, fin, c, rng, tonica, bends):
    r, rango = c["raga"], c["bend_rango"]
    for n in sorted(_en(emitidas, ini, fin), key=lambda n: n[0]):
        if rng.random() >= c["adornos"]:
            continue
        t, nota, dur = n[0], n[3], n[5]
        if c["bend"] and R.oscila(r, nota, tonica) and dur >= 2 * TICKS_PASO:
            # Andolan: oscilación lenta y poco profunda; vuelve a 0.
            for k in range(0, dur - 3, 3):
                bends.append((t + k, R.bend(0.3 * math.sin(2 * math.pi * k / 24), rango)))
            bends.append((t + dur, 0))
        elif R.oscila(r, nota, tonica) and dur >= 2 * TICKS_PASO:
            # Trino (gamak): la nota y su vecina de arriba en la raga, en fusas; termina en la nota.
            arriba = R.vecina_arriba(r, nota, tonica)
            n[5] = 3
            for k in range(3, dur - 2, 3):
                emitidas.append([t + k, n[1], n[2], arriba if (k // 3) % 2 else nota, max(1, n[4] - 15), 3])
        elif c["bend"] and R.meend(r, nota, tonica) is not None and dur >= 2 * TICKS_PASO:
            # Meend: parte desde otra nota y se desliza a la suya; vuelve a 0.
            semi = R.meend(r, nota, tonica)
            largo = min(dur // 2, 2 * TICKS_PASO)
            for k in range(0, largo, 2):
                bends.append((t + k, R.bend(semi * (1 - k / largo), rango)))
            bends.append((t + largo, 0))
        else:
            g = R.kan(r, nota, tonica)
            if g is not None and dur > 3:
                # Kan: nota de gracia breve y suave antes de la principal.
                emitidas.append([t, n[1], n[2], g, max(1, n[4] - 30), 2])
                n[0], n[5] = t + 2, dur - 2


def _trino(emitidas, fin, ligado, ton):
    """La última nota de la frase (últimos 8 pasos) que tenga vecina a un semitono alterna con
    ella en fusas durante hasta un tiempo, y termina en la nota. La ráfaga reemplaza lo que
    empezaba dentro de ella. `ligado`: cada fusa pisa la siguiente un pulso, para que un sinte
    mono con legato y glide deslice."""
    escala = set(ton.notas)
    fusa = TICKS_PASO // 2
    for n in reversed(_en(emitidas, fin - 8 * TICKS_PASO, fin)):
        t, nota = n[0], n[3]
        vecina = next((v for v in (nota + 1, nota - 1) if v in escala), None)
        veces = min(4 * TICKS_PASO, fin - t) // fusa
        veces -= 1 - veces % 2          # impar: empieza y termina en la nota
        if vecina is None or veces < 3:
            continue
        hasta = t + veces * fusa
        for x in [x for x in emitidas if t < x[0] < hasta]:
            emitidas.remove(x)
        dur = fusa + 1 if ligado else fusa
        cola = max(fusa, t + n[5] - (hasta - fusa))   # si la nota seguía sonando, la última la completa
        n[5] = dur
        for k in range(1, veces):
            emitidas.append([t + k * fusa, n[1], n[2], vecina if k % 2 else nota,
                             max(1, n[4] - 12), dur if k < veces - 1 else cola])
        return
