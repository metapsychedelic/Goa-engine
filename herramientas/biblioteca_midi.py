"""Biblioteca de MIDIs para Yantra: analiza una carpeta de loops MIDI y arma biblioteca.json.

Uso (en el PC, solo biblioteca estándar de Python):
    python3 herramientas/biblioteca_midi.py "D:/produccion_musica/midi" biblioteca.json

Qué hace con cada archivo:
- Separa los MIDIs multipista: cada pista (y cada canal dentro de una pista) es un clip propio.
  El canal 10 (batería) se salta.
- Detecta la tonalidad: la tónica del nombre del archivo o de su carpeta («G_minor», «Gm»,
  «140bpm F#», «Kit 140 BPM E») y, si no la dice, por perfil de alturas (Krumhansl). El modo es la
  escala de Yantra que mejor cubre sus notas (frigio, menor, armónica, frigio dominante, dórico…).
  En un MIDI multipista la tonalidad se mide con todas sus pistas juntas.
- Clasifica cada clip: bajo, riff, arpegio, melodía, acordes o largas (por nombre y por cómo suena:
  registro, polifonía, largos de nota, cuántas notas distintas y si repite una célula).
- Pasa las notas a grados de la escala sobre la tónica (como piensa el motor), con su octava y el
  intervalo exacto en semitonos (para la opción «notas exactas del MIDI»). Los acordes guardan una
  voz alta y una baja.

El JSON resultante se sube a Yantra (Ajustes → Biblioteca) o se copia junto al config.toml de la
Pi. No va al repositorio: son las notas de tus packs.
"""

import hashlib
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict

PASOS_COMPAS = 16
COMPASES_MAX = 8

# Las escalas del motor (goa/escalas.py) más la mayor, solo para reconocer un MIDI en mayor.
ESCALAS = {
    "menor": [0, 2, 3, 5, 7, 8, 10],
    "frigio": [0, 1, 3, 5, 7, 8, 10],
    "menor_armonica": [0, 2, 3, 5, 7, 8, 11],
    "frigio_dominante": [0, 1, 4, 5, 7, 8, 10],
    "dorico": [0, 2, 3, 5, 7, 9, 10],
    "hungara_menor": [0, 2, 3, 6, 7, 8, 11],
    "doble_armonica": [0, 1, 4, 5, 7, 8, 11],
    "mayor": [0, 2, 4, 5, 7, 9, 11],
}
# En empate, la más común en el psy.
PREFERENCIA = ("menor", "frigio", "menor_armonica", "frigio_dominante", "dorico", "mayor",
               "hungara_menor", "doble_armonica")

PERFIL_MAYOR = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
PERFIL_MENOR = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]

NOTAS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
NOMBRES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

PACKS = {"chakra": "Chakra", "impact": "Impact", "ghosthack": "Ghosthack", "euphoria": "Euphoria",
         "apex": "Apex", "analog": "Analog", "progressive": "Prog", "goa circuit": "Goa to Psy"}

TIPOS = ("bajo", "riff", "arpegio", "melodia", "acordes", "largas")
PISTAS_TIPO = [  # (expresión sobre el nombre, tipo)
    (r"\bbass\b|\bba\b|\bbs\b|bassline|sub\b|bajo", "bajo"),
    (r"\barp", "arpegio"),
    (r"chord|chd\b|acorde|stab", "acordes"),
    (r"\bpad\b|\bpads\b|atmos|drone", "largas"),
]


# --- Lector de archivos MIDI (SMF 0 y 1) ---------------------------------------------------

def _varlen(datos, i):
    valor = 0
    while True:
        b = datos[i]
        i += 1
        valor = (valor << 7) | (b & 0x7F)
        if not b & 0x80:
            return valor, i


def leer_midi(ruta):
    """(ppq, pistas): cada pista = {"nombre", "notas": [(inicio, fin, nota, vel, canal)], "tempo"}."""
    with open(ruta, "rb") as f:
        datos = f.read()
    if datos[:4] != b"MThd":
        raise ValueError("no es un MIDI")
    largo = int.from_bytes(datos[4:8], "big")
    division = int.from_bytes(datos[12:14], "big")
    if division & 0x8000:
        raise ValueError("MIDI con tiempo SMPTE")
    ppq = division
    i = 8 + largo
    pistas = []
    while i + 8 <= len(datos):
        tipo, n = datos[i:i + 4], int.from_bytes(datos[i + 4:i + 8], "big")
        cuerpo = datos[i + 8:i + 8 + n]
        i += 8 + n
        if tipo != b"MTrk":
            continue
        pistas.append(_leer_pista(cuerpo))
    return ppq, pistas


def _leer_pista(d):
    t, i, estado = 0, 0, None
    abiertas = defaultdict(list)
    notas, nombre, tempo = [], "", None
    while i < len(d):
        delta, i = _varlen(d, i)
        t += delta
        b = d[i]
        if b == 0xFF:
            tipo = d[i + 1]
            n, j = _varlen(d, i + 2)
            dato = d[j:j + n]
            i = j + n
            if tipo == 0x03 and not nombre:
                nombre = dato.decode("latin-1", "replace").replace("\x00", "").strip()
            elif tipo == 0x51 and tempo is None and n == 3:
                tempo = 60_000_000 / int.from_bytes(dato, "big")
            elif tipo == 0x2F:
                break
            continue
        if b in (0xF0, 0xF7):
            n, j = _varlen(d, i + 1)
            i = j + n
            continue
        if b & 0x80:
            estado = b
            i += 1
        if estado is None:
            break
        orden, canal = estado & 0xF0, estado & 0x0F
        if orden in (0xC0, 0xD0):
            i += 1
            continue
        a, v = d[i], d[i + 1]
        i += 2
        if orden == 0x90 and v > 0:
            abiertas[(canal, a)].append((t, v))
        elif orden == 0x80 or (orden == 0x90 and v == 0):
            if abiertas[(canal, a)]:
                inicio, vel = abiertas[(canal, a)].pop(0)
                if t > inicio:
                    notas.append((inicio, t, a, vel, canal))
    for (canal, a), lista in abiertas.items():   # notas sin note off: hasta el final
        for inicio, vel in lista:
            if t > inicio:
                notas.append((inicio, t, a, vel, canal))
    notas.sort()
    return {"nombre": nombre, "notas": notas, "tempo": tempo}


# --- Tonalidad -------------------------------------------------------------------------------

_RE_TONO = re.compile(r"(?<![A-Za-z0-9])([A-G])(#|b|♯|♭)?[ _-]?(minor|min|major|maj|m)?(?![A-Za-z#♯])")


def tonica_del_nombre(texto):
    """La tónica que dice el nombre («G_minor», «Gm», «F#», «Kit 140 BPM E»): (clase, modo) o None.
    Toma la última que aparece (el nombre del archivo va al final de la ruta)."""
    hallada = None
    for m in _RE_TONO.finditer(texto.replace("_", " ")):
        letra, alter, modo = m.groups()
        clase = (NOTAS[letra] + {"#": 1, "♯": 1, "b": -1, "♭": -1}.get(alter or "", 0)) % 12
        hallada = (clase, "mayor" if modo in ("major", "maj") else ("menor" if modo else None))
    return hallada


def perfil(notas, ppq=None):
    """Peso de cada clase de altura: las largas pesan más (sin aplastar a las cortas) y, con
    `ppq`, las que caen en el primer tiempo del compás pesan el doble."""
    pesos = [0.0] * 12
    for ini, fin, nota, vel, _ in notas:
        w = (fin - ini) ** 0.5
        if ppq and ini % (4 * ppq) < ppq / 8:
            w *= 2
        pesos[nota % 12] += w
    return pesos


def _correlacion(a, b):
    ma, mb = sum(a) / 12, sum(b) / 12
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return num / den if den else 0.0


def tonalidad(notas, pista_nombre, pesos=None, tonica_bajo=None):
    """(tónica 0-11, escala, origen): «nombre» si la tónica salió del nombre, «bajo» si es la nota
    que más toca el bajo del kit, «perfil» si no."""
    pesos = pesos or perfil(notas)
    pista = tonica_del_nombre(pista_nombre)
    if pista is not None and pesos[pista[0]] > 0:
        tonica, origen = pista[0], "nombre"
    elif tonica_bajo is not None:
        tonica, origen = tonica_bajo, "bajo"
    else:
        mejor = None
        for t in range(12):
            for perfil_ref in (PERFIL_MENOR, PERFIL_MAYOR):
                rot = perfil_ref[-t:] + perfil_ref[:-t] if t else perfil_ref
                c = _correlacion(pesos, rot)
                if mejor is None or c > mejor[0]:
                    mejor = (c, t)
        tonica, origen = mejor[1], "perfil"
    total = sum(pesos) or 1.0
    puntaje = {}
    for nombre, esc in ESCALAS.items():
        dentro = sum(pesos[(tonica + iv) % 12] for iv in esc) / total
        puntaje[nombre] = dentro - 0.004 * PREFERENCIA.index(nombre)   # una escala rara tiene que cubrir claramente más
    if pista is not None and pista[1] == "mayor":
        puntaje["mayor"] += 0.02
    elif pista is not None and pista[1] == "menor":
        puntaje["mayor"] -= 0.02
    return tonica, max(puntaje, key=puntaje.get), origen


# --- Clips -----------------------------------------------------------------------------------

def _grupos(pistas):
    """Las partes de un archivo: cada (pista, canal) con notas, sin la batería (canal 10)."""
    grupos = []
    for k, p in enumerate(pistas):
        por_canal = defaultdict(list)
        for n in p["notas"]:
            if n[4] != 9:
                por_canal[n[4]].append(n)
        for canal, notas in sorted(por_canal.items()):
            grupos.append({"pista": k, "canal": canal, "nombre": p["nombre"], "notas": notas,
                           "varios_canales": len(por_canal) > 1})
    return grupos


def _cuantizar(notas, ppq):
    """Notas en semicorcheas: (paso, largo, nota, vel). Las que caen en el mismo paso y altura se unen."""
    q = ppq / 4
    vistas = {}
    for ini, fin, nota, vel, _ in notas:
        paso = int(round(ini / q))
        largo = max(1, int(round((fin - ini) / q)))
        clave = (paso, nota)
        if clave not in vistas or vistas[clave][1] < largo:
            vistas[clave] = (paso, largo, nota, vel)
    return sorted(vistas.values())


def _compases(pasos):
    """Compases del loop: los que ocupan las notas, redondeado a 1, 2, 4 u 8."""
    fin = max(p + 1 for p, _, _, _ in pasos)
    c = max(1, math.ceil(fin / PASOS_COMPAS))
    for n in (1, 2, 4, 8):
        if c <= n:
            return n
    return COMPASES_MAX


def _voces(pasos):
    """Una línea por voz: con polifonía, la voz alta y la baja (una nota por paso)."""
    por_paso = defaultdict(list)
    for p in pasos:
        por_paso[p[0]].append(p)
    poli = sum(1 for v in por_paso.values() if len(v) > 1) / max(1, len(por_paso))
    alta = [max(v, key=lambda x: x[2]) for _, v in sorted(por_paso.items())]
    baja = [min(v, key=lambda x: x[2]) for _, v in sorted(por_paso.items())]
    return poli, alta, baja


def _cortar_largos(linea, total):
    """En una línea de una nota por paso, ninguna pisa a la siguiente."""
    salida = []
    for k, (paso, largo, nota, vel) in enumerate(linea):
        sig = linea[k + 1][0] if k + 1 < len(linea) else total
        salida.append((paso, max(1, min(largo, sig - paso)), nota, vel))
    return salida


def _es_arpegio(linea):
    """Arpegio: casi todo semicorcheas o corcheas iguales, 3+ alturas que se repiten en ciclo."""
    if len(linea) < 8:
        return False
    alturas = [n for _, _, n, _ in linea]
    if len(set(alturas)) < 3:
        return False
    for ciclo in range(3, min(9, len(alturas) - 3)):
        iguales = sum(1 for i in range(ciclo, len(alturas)) if alturas[i] == alturas[i - ciclo])
        if iguales / (len(alturas) - ciclo) >= 0.8:
            return True
    return False


def clasificar(nombre, poli, linea, todas):
    texto = re.sub(r"[_\-.]+", " ", nombre.lower())   # «Big_EDM_Bass_Loop»: que «bass» quede como palabra
    for expr, tipo in PISTAS_TIPO:
        if re.search(expr, texto):
            if tipo == "bajo" or tipo == "arpegio" or (tipo == "acordes" and poli >= 0.2) or tipo == "largas":
                return tipo
    media = sum(n for _, _, n, _ in todas) / len(todas)
    largo_medio = sum(l for _, l, _, _ in linea) / len(linea)
    if poli >= 0.3:
        return "largas" if largo_medio >= 8 else "acordes"
    if media < 48:
        return "bajo"
    distintas = len({n for _, _, n, _ in linea})
    if largo_medio >= 6:
        return "largas"
    if distintas == 1:
        return "riff"   # una sola nota: un pulso rítmico (las capas «Synth» de los kits de Apex)
    if _es_arpegio(linea):
        return "arpegio"
    cortas = sum(1 for _, l, _, _ in linea if l <= 1) / len(linea)
    if cortas >= 0.75 and distintas <= 5:
        return "riff"
    return "melodia"


def _etiquetas(tipo, linea, compases):
    """Rasgos para buscar: densidad, si es rolling, offbeat o galope, y si es de notas largas."""
    total = compases * PASOS_COMPAS
    pasos = {p for p, _, _, _ in linea}
    et = []
    densidad = len(pasos) / total
    et.append("densa" if densidad >= 0.6 else "media" if densidad >= 0.3 else "espaciada")
    en_tiempo = Counter(p % 4 for p in pasos)
    tiempos = total // 4
    if en_tiempo[1] / tiempos > 0.6 and en_tiempo[2] / tiempos > 0.6 and en_tiempo[3] / tiempos > 0.6 \
            and en_tiempo[0] / tiempos < 0.3:
        et.append("rolling")
    elif en_tiempo[2] / tiempos > 0.6 and en_tiempo[0] / tiempos < 0.3:
        et.append("offbeat")
    elif en_tiempo[0] / tiempos > 0.6 and en_tiempo[2] / tiempos > 0.6 and en_tiempo[3] / tiempos > 0.6 \
            and en_tiempo[1] / tiempos < 0.3:
        et.append("galope")
    if sum(l for _, l, _, _ in linea) / len(linea) >= 4:
        et.append("notas largas")
    distintas = len({n for _, _, n, _ in linea})
    et.append("una nota" if distintas == 1 else f"{distintas} notas")
    return et


def a_grados(linea, tonica, escala):
    """Cada nota en grados de la escala sobre la tónica de referencia (la tónica más cercana por
    debajo del centro de la línea). Devuelve (referencia MIDI, [[paso, largo, grado, octava, st, vel]]).
    `st` = semitonos exactos sobre la referencia; las notas fuera de la escala van al grado más
    cercano (en empate, el de abajo) y `st` guarda la alteración."""
    esc = ESCALAS[escala]
    pesos = [l ** 0.5 for _, l, _, _ in linea]
    centro = sum(n * w for (_, _, n, _), w in zip(linea, pesos)) / sum(pesos)
    ref = int(centro) - ((int(centro) - tonica) % 12)
    if centro - ref > 9:   # la línea vive arriba de la quinta: la tónica de arriba queda más cerca
        ref += 12
    notas = []
    for paso, largo, nota, vel in linea:
        st = nota - ref
        octava, clase = divmod(st, 12)
        mejor = min(range(7), key=lambda k: (min(abs(esc[k] - clase), 12 - abs(esc[k] - clase)), esc[k] > clase))
        dif = clase - esc[mejor]
        if dif > 6:
            octava += 1
        elif dif < -6:
            octava -= 1
        g = mejor + 7 * octava
        grado, oct_ = (g, 0) if -1 <= g <= 7 else (g % 7, g // 7)
        notas.append([paso, largo, grado, oct_, st, vel])
    return ref, notas


def analizar_archivo(ruta, base, tono_kit=None):
    ppq, pistas = leer_midi(ruta)
    rel = os.path.relpath(ruta, base).replace("\\", "/")
    partes = rel.split("/")
    pack = next((v for k, v in PACKS.items() if k in partes[0].lower()), partes[0][:24])
    archivo = os.path.splitext(partes[-1])[0]
    grupos = _grupos(pistas)
    todas = [n for g in grupos for n in g["notas"]]
    if not todas:
        return []
    tonica, escala, origen = tono_kit or tonalidad(todas, rel, perfil(todas, ppq))
    tempo = next((p["tempo"] for p in pistas if p["tempo"]), None)
    m = re.search(r"(\d{2,3})\s*bpm", rel, re.I)
    bpm = int(m.group(1)) if m else (round(tempo) if tempo else None)
    clips = []
    for k, g in enumerate(grupos):
        pasos = _cuantizar(g["notas"], ppq)
        if not pasos:
            continue
        # Loops que no parten en el compás 1: se corren al compás donde empiezan.
        corrimiento = (pasos[0][0] // PASOS_COMPAS) * PASOS_COMPAS
        pasos = [(p - corrimiento, l, n, v) for p, l, n, v in pasos]
        compases = _compases(pasos)
        recortado = compases == COMPASES_MAX and max(p for p, _, _, _ in pasos) >= COMPASES_MAX * PASOS_COMPAS
        total = compases * PASOS_COMPAS
        pasos = [x for x in pasos if x[0] < total]
        poli, alta, baja = _voces(pasos)
        alta, baja = _cortar_largos(alta, total), _cortar_largos(baja, total)
        nombre = archivo
        if len(grupos) > 1:
            etiqueta = g["nombre"] or f"pista {g['pista'] + 1}"
            if g["varios_canales"]:
                etiqueta += f" · canal {g['canal'] + 1}"
            nombre = f"{archivo} · {etiqueta}"
        tipo = clasificar(f"{g['nombre']} {archivo}", poli, alta, pasos)
        ref, notas_alta = a_grados(alta, tonica, escala)
        clip = {
            "id": hashlib.sha1(f"{rel}#{g['pista']}#{g['canal']}".encode()).hexdigest()[:10],
            "n": nombre, "pk": pack, "archivo": rel, "tipo": tipo,
            "tags": _etiquetas(tipo, alta, compases),
            "tonica": NOMBRES[tonica], "escala": escala, "tono_de": origen,
            "compases": compases, "bpm": bpm, "ref": ref, "poli": round(poli, 2),
            "voces": {"alta": notas_alta},
        }
        if recortado:
            clip["recortado"] = True
        if poli >= 0.2:
            clip["voces"]["baja"] = a_grados(baja, tonica, escala)[1]
        clips.append(clip)
    return clips


_RE_KIT = re.compile(r"^(\d{2,3})\s*\(?[a-z]\)")   # «007 (a) Bass…», «007 (d) Synth 3…»: el kit 007


def tonos_de_kits(rutas, base):
    """Los kits (archivos «NNN (x) …» de la misma carpeta) comparten tonalidad: se mide con todas
    sus partes juntas y el bajo pesa el triple (es el que mejor dice la tónica)."""
    kits = defaultdict(list)
    for ruta in rutas:
        m = _RE_KIT.match(os.path.basename(ruta))
        if m:
            kits[(os.path.dirname(ruta), m.group(1))].append(ruta)
    tonos = {}
    for (carpeta, num), lista in kits.items():
        if len(lista) < 2:
            continue
        pesos, todas, bajo = [0.0] * 12, [], [0.0] * 12
        for ruta in lista:
            try:
                ppq, pistas = leer_midi(ruta)
            except Exception:
                continue
            notas = [n for p in pistas for n in p["notas"] if n[4] != 9]
            es_bajo = bool(re.search(r"bass", os.path.basename(ruta), re.I))
            pesos = [a + (3 if es_bajo else 1) * b for a, b in zip(pesos, perfil(notas, ppq))]
            if es_bajo:
                bajo = [a + b for a, b in zip(bajo, perfil(notas, ppq))]
            todas += notas
        if todas:
            nombre = os.path.relpath(lista[0], base)
            # En el psy el bajo vuelve a la tónica casi todo el tiempo: si una nota manda en el bajo, es ella.
            tb = max(range(12), key=lambda k: bajo[k]) if sum(bajo) and max(bajo) / sum(bajo) >= 0.4 else None
            t = tonalidad(todas, nombre, pesos, tb)
            for ruta in lista:
                tonos[ruta] = (t[0], t[1], t[2] if t[2] in ("nombre", "bajo") else "kit")
    return tonos


_RE_SYNTH = re.compile(r"^synth [12]\.mid$", re.I)   # proyectos de la Circuit exportados: «Synth 1.mid» y «Synth 2.mid»


def tonos_de_circuit(rutas, base):
    """Los dos sintes de un proyecto de la Circuit comparten tónica: la nota que manda en el bajo (el más grave),
    si las notas del otro caben en alguna escala sobre ella (≥ 92 %). Si no caben, cada uno se mide solo."""
    carpetas, tonos = defaultdict(list), {}
    for ruta in rutas:
        if _RE_SYNTH.match(os.path.basename(ruta)):
            carpetas[os.path.dirname(ruta)].append(ruta)
    for lista in carpetas.values():
        if len(lista) != 2:
            continue
        datos = []
        for ruta in lista:
            ppq, pistas = leer_midi(ruta)
            notas = [n for p in pistas for n in p["notas"] if n[4] != 9]
            if notas:
                datos.append((sorted(n[2] for n in notas)[len(notas) // 2], ruta, notas, perfil(notas, ppq)))
        if len(datos) != 2:
            continue
        datos.sort(key=lambda d: d[0])
        bajo = datos[0][3]
        t = max(range(12), key=lambda k: bajo[k])
        if bajo[t] < 0.5 * sum(bajo) or len(datos[0][2]) < 4:
            continue
        for _, ruta, _notas, pesos in datos:
            cubre = {e: sum(pesos[(t + iv) % 12] for iv in ESCALAS[e]) / sum(pesos) - 0.004 * PREFERENCIA.index(e) for e in ESCALAS}
            mejor = max(cubre, key=cubre.get)
            if cubre[mejor] >= 0.92 - 0.004 * PREFERENCIA.index(mejor):
                tonos[ruta] = (t, mejor, "bajo")
    return tonos


def analizar(carpeta, ignorar=("_Yantra_aprendizaje",)):
    clips, errores, rutas = [], [], []
    for raiz, dirs, archivos in os.walk(carpeta):
        dirs[:] = sorted(d for d in dirs if d not in ignorar)
        rutas += [os.path.join(raiz, a) for a in sorted(archivos) if a.lower().endswith((".mid", ".midi"))]
    tonos = dict(tonos_de_kits(rutas, carpeta), **tonos_de_circuit(rutas, carpeta))
    for ruta in rutas:
        try:
            clips.extend(analizar_archivo(ruta, carpeta, tonos.get(ruta)))
        except Exception as e:   # un archivo roto no frena el resto
            errores.append(f"{os.path.relpath(ruta, carpeta)}: {e}")
    # Los proyectos de la Circuit repiten líneas entre sí: queda una de cada.
    vistas, unicos = set(), []
    for c in clips:
        if _RE_SYNTH.match(os.path.basename(c["archivo"])):
            c["n"] = f"{c['archivo'].split('/')[-2]} · {c['n']}"
            clave = json.dumps([c["pk"], c["voces"]])
            if clave in vistas:
                continue
            vistas.add(clave)
        unicos.append(c)
    return {"version": 1, "clips": unicos, "errores": errores}


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    carpeta = argv[1]
    salida = argv[2] if len(argv) > 2 else os.path.join(carpeta, "_Yantra_aprendizaje", "biblioteca.json")
    datos = analizar(carpeta)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, separators=(",", ":"))
    tipos = Counter(c["tipo"] for c in datos["clips"])
    print(f"{len(datos['clips'])} clips → {salida}")
    print("  " + ", ".join(f"{t}: {tipos[t]}" for t in TIPOS if tipos[t]))
    for e in datos["errores"]:
        print("  error:", e)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
