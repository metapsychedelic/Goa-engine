"""Escuchar pistas armadas con la Biblioteca de MIDIs, sin hardware: corre el motor de verdad
con varias secuencias de estilo «biblioteca» (bajo, riff, arpegio, largas) y la armonía de
Yantra (pads con progresión, guiada), y lo renderiza con sintes simples y batería psy,
con un arreglo de intro, groove, tema, break y clímax.

  python3 -m pruebas.escuchar_biblioteca carpeta/ [ruta de biblioteca.json]

Deja un .mp3 por ejemplo (o .wav si no hay ffmpeg). Necesita la biblioteca de tus MIDIs
(por defecto la que usa Yantra: biblioteca.json junto al config).
"""

import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from goa import biblioteca
from goa.config import cargar
from goa.motor import Motor
from pruebas import escuchar_bajo, escuchar_clasico as ec
from pruebas.simular import RAIZ

SR = 44100
NOMBRES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Arreglo (en compases): qué voces suenan en cada tramo. Total 48 compases.
ARREGLO = [
    (0, 8, {"pad", "arp", "hats"}),                                   # intro
    (8, 16, {"pad", "arp", "hats", "bombo", "bajo"}),                 # entra el groove
    (16, 32, {"pad", "arp", "hats", "bombo", "bajo", "lead"}),        # tema
    (32, 36, {"pad", "lead", "hats"}),                                # break
    (36, 48, {"pad", "arp", "hats", "bombo", "bajo", "lead"}),        # clímax
]
COMPASES = 48

# Cada ejemplo: nombre, BPM, nota larga, escala, pads (progresión y si suenan), y las voces:
# voz -> (clip por nombre, ajustes de la secuencia). El clip se busca por el comienzo de su nombre
# (y el pack, si hay dos iguales).
EJEMPLOS = [
    # Un kit entero de Apex (bajo + tres arpegios de 7 notas), con los pads de Yantra marcando i–♭VI–♭VII.
    dict(nombre="01_kit_apex_044_arpegios_en_fa_frigio", bpm=145, nota=41, escala="frigio",
         pads=dict(progresion="i_bVI_bVII", cambia_cada=4, suenan=True, acorde="menor_add9"),
         voces={"bajo": ("044 (a) Bass", {}),
                "arp": ("044 (b) Synth 1", dict(octava=2)),
                "lead": ("044 (d) Synth 3", dict(octava=2))}),
    # Otro kit de Apex (riffs de 5 notas) llevado a fa# frigio, con pads i–♭II cada 8 compases.
    dict(nombre="02_kit_apex_043_riffs_en_fa_sostenido", bpm=145, nota=42, escala="frigio",
         pads=dict(progresion="i_bII", cambia_cada=8, suenan=True, acorde="quintas"),
         voces={"bajo": ("043 (a) Bass", {}),
                "arp": ("043 (c) Synth 2", dict(octava=2)),
                "lead": ("043 (b) Synth 1", dict(octava=2))}),
    # Packs mezclados: bajo rolling de Chakra, arpegio de Ghosthack con Déjà vu y melodía de Analog
    # que muta de a poco; los tres siguen la misma progresión.
    dict(nombre="03_packs_mezclados_con_mutacion", bpm=145, nota=44, escala="frigio",
         pads=dict(progresion="i_bII_bIII_bII", cambia_cada=4, suenan=True, acorde="menor_add9"),
         voces={"bajo": ("Big_EDM_Bass_Loop16_F_minor", dict(bib_compases=2)),
                "arp": ("Arp 2", dict(octava=2, dejavu=True, dejavu_valor=0.3, dejavu_cambio=0.3)),
                "lead": ("019 Midi 140bpm G", dict(octava=2, mutacion=0.12, mutar_cada=4))}),
    # Oriental en la frigio dominante: arpegio de Prog y pad de Euphoria «como viene» con sus notas
    # exactas, melodía de Chakra en la escala del tema y bajo de Apex.
    dict(nombre="04_oriental_frigio_dominante_exactas", bpm=140, nota=45, escala="frigio_dominante",
         pads=dict(progresion="i_bII", cambia_cada=8, suenan=False),
         voces={"bajo": ("027 (a) Bass", {}),
                "arp": ("017 Midi D - PROG", dict(octava=1, bib_tal_cual=True, bib_notas="exactas")),
                "lead": ("Big_EDM_Synth_Loop14", dict(octava=1)),
                "pad": ("LD Mystic", dict(octava=1, bib_tal_cual=True, bib_notas="exactas"))}),
]

# voz -> salida del motor
SALIDAS = {"bajo": "BAJO", "arp": "ARP", "lead": "LEAD", "pad": "PADSEC"}


def buscar_clip(prefijo):
    for c in biblioteca.cargar()["clips"]:
        if c["n"].startswith(prefijo):
            return c
    raise SystemExit(f"No encuentro en la biblioteca un clip que empiece con {prefijo!r}")


def eventos(ej):
    cfg = cargar(RAIZ / "config.ejemplo.toml")
    cfg["entrada"].update(canal_disparo=2, nota_maxima=0)
    cfg["forma"]["variacion"] = 0.0
    cfg["musica"].update(tonica=NOMBRES[ej["nota"] % 12], escala=ej["escala"], armonia="guiada", seguir_pads=True)
    cfg["pads"].update(activo=True, salida="PADS", disparo=0, azar=False, variacion=0.0, voces=4)
    cfg["pads"].update(ej["pads"])
    cfg["bajo"]["activo"] = False
    base = dict(cfg["secuencia"][0])
    sec = []
    for k, (voz, (prefijo, ajustes)) in enumerate(ej["voces"].items()):
        clip = buscar_clip(prefijo)
        s = dict(base)
        s.update(nombre="ABCDEFGH"[k], activa=True, disparo=0, estilo="biblioteca", posicion="todos", salida=SALIDAS[voz],
                 canal=1 + k, bib_clip=clip["id"], armonia="general", octava=0, gate=0.6, velocidad=100, acento=118,
                 densidad=1.0, filtro=False, mutacion=0.0, slide=0.0, acentos=0.0, saltos=0.0, largas=0.0, semitono=0.0,
                 swing=0.0, repeticion=0.0, deslices=0.0, raga="", doble="", escala_color="", fx=False, lfo=False,
                 dejavu=False)
        s.update(ajustes)
        sec.append(s)
        print(f"  {voz:5} {clip['n']} · {clip['pk']} · original en {clip['tonica']} {clip['escala']}")
    cfg["secuencia"] = sec
    out = []
    m = Motor(cfg, lambda sal, tipo, canal, nota, vel: out.append((sal, m.tick, tipo, nota, vel)))
    m.start()
    m.nota_on(1, ej["nota"])
    for _ in range(COMPASES * 96):
        m.reloj()
    m.stop()
    return out


def bateria(n, bpm):
    """Bombo (y su ducking) por un lado; hi-hats y palmas por otro, para arreglarlos por tramo."""
    bombos, resto, duck = np.zeros(n), np.zeros(n), np.ones(n)
    negra = 60 / bpm
    t = np.arange(int(0.25 * SR)) / SR
    cuerpo = np.sin(2 * np.pi * np.cumsum(48 + 230 * np.exp(-t * 30)) / SR) * np.exp(-t * 9)
    clic = np.random.default_rng(2).uniform(-1, 1, len(t)) * np.exp(-t * 500) * 0.5
    bombo = np.tanh((cuerpo + clic) * 2.2)
    th = np.arange(int(0.09 * SR)) / SR
    ruido = np.random.default_rng(1).uniform(-1, 1, len(th))
    hp = butter(2, 7000, btype="high", fs=SR, output="sos")
    abierto = sosfilt(hp, ruido) * np.exp(-th * 30)
    cerrado = sosfilt(hp, ruido)[: int(0.03 * SR)] * np.exp(-th[: int(0.03 * SR)] * 120)
    caida = np.concatenate([np.linspace(0.25, 1, int(0.12 * SR)), np.ones(1)])
    tp = np.arange(int(0.18 * SR)) / SR
    bp = butter(2, (900, 3500), btype="band", fs=SR, output="sos")
    palma = sosfilt(bp, np.random.default_rng(3).uniform(-1, 1, len(tp))) * np.exp(-tp * 22)
    k = 0
    while k * negra * SR < n:
        a = int(k * negra * SR)
        bombos[a:a + len(bombo)] += bombo[: n - a]
        duck[a:a + len(caida)] = np.minimum(duck[a:a + len(caida)], caida[: n - a])
        if k % 2 == 1:
            resto[a:a + len(palma)] += palma[: n - a] * 0.3
        for j, golpe, g in ((2, abierto, 0.32), (1, cerrado, 0.12), (3, cerrado, 0.15)):
            h = int((k + j / 4) * negra * SR)
            if h < n:
                resto[h:h + len(golpe)] += golpe[: n - h] * g
        k += 1
    return bombos, resto, duck


def ganancia(voz, n, bpm):
    """Curva de 0 a 1 según el arreglo, con rampas cortas para que no haya clics."""
    g = np.zeros(n)
    compas = 4 * 60 / bpm * SR
    for desde, hasta, voces in ARREGLO:
        if voz in voces:
            g[int(desde * compas):int(hasta * compas)] = 1.0
    rampa = int(0.02 * SR)
    return np.convolve(g, np.ones(rampa) / rampa, mode="same")


# Nivel de cada voz en la mezcla (RMS en dBFS mientras suena): el bombo y el bajo adelante,
# el lead y el arpegio en el medio y el pad atrás, de colchón (en el psy el pad nunca tapa al bajo).
NIVELES = {"bombo": -15.0, "bajo": -16.5, "lead": -21.0, "arp": -23.0, "pad": -30.0, "hats": -27.0}


def _rms_db(x, activo):
    sel = x[activo > 0.5]
    return 20 * np.log10(max(1e-9, float(np.sqrt(np.mean(sel ** 2))))) if len(sel) else -120.0


def _a_nivel(estereo, voz, activo):
    """Lleva una voz (izq, der) a su nivel de NIVELES, medido donde suena."""
    actual = _rms_db((estereo[0] + estereo[1]) / 2, activo)
    g = 10 ** ((NIVELES[voz] - actual) / 20) if actual > -100 else 0.0
    return estereo[0] * g, estereo[1] * g


def render(ej, carpeta):
    print(ej["nombre"])
    bpm = ej["bpm"]
    ec.BPM = bpm   # los sintes de escuchar_clasico usan su BPM (delay, tiempos)
    evs = eventos(ej)
    n = int((COMPASES * 4 * 60 / bpm + 1.5) * SR)
    bombos, resto, duck = bateria(n, bpm)
    con_bombo = ganancia("bombo", n, bpm)
    duck = 1 - (1 - duck) * con_bombo   # sin bombo no hay ducking
    voces = {}
    if "bajo" in ej["voces"]:
        b = escuchar_bajo.sinte_bajo([x for x in evs if x[0] == "BAJO"], n, bpm, "psy")
        # Algo de armónicos (saturación + la parte alta) para que el bajo se oiga también en un parlante chico.
        b = np.tanh(b * 2.2) + 0.35 * sosfilt(butter(2, 700, btype="high", fs=SR, output="sos"), np.tanh(b * 4))
        b = sosfilt(butter(2, 30, btype="high", fs=SR, output="sos"), b)
        voces["bajo"] = (b * duck, b * duck)
    if "lead" in ej["voces"]:
        li, ld = ec.lead(ec.notas(evs, "LEAD"), n)
        voces["lead"] = (li * 0.9 * (0.6 + 0.4 * duck), ld * 1.1 * (0.6 + 0.4 * duck))
    if "arp" in ej["voces"]:
        a = ec.pluck(ec.notas(evs, "ARP"), n) * (0.6 + 0.4 * duck)
        voces["arp"] = (a * 0.75, a * 0.45)
    pad_i, pad_d = np.zeros(n), np.zeros(n)
    for salida in ("PADS", "PADSEC"):
        pi, pd = ec.pad(ec.notas(evs, salida), n)
        pad_i += pi
        pad_d += pd
    # El pad sin graves (le deja el lugar al bajo y al bombo) y respirando fuerte con el bombo.
    banda = butter(2, (320, 4000), btype="band", fs=SR, output="sos")
    respira = 0.3 + 0.7 * duck
    voces["pad"] = (sosfilt(banda, pad_i) * respira, sosfilt(banda, pad_d) * respira)
    voces["bombo"] = (bombos, bombos)
    voces["hats"] = (resto, resto)
    izq, der = np.zeros(n), np.zeros(n)
    for voz, est in voces.items():
        g = ganancia(voz, n, bpm)
        l, r = _a_nivel(est, voz, g)
        izq += l * g
        der += r * g
    mezcla = np.stack([izq, der], axis=1)
    # Master: lleva el pico a −1 dB con un limitador suave (sin aplastar la mezcla).
    mezcla = mezcla / max(1e-9, np.percentile(np.abs(mezcla), 99.95)) * 0.85
    mezcla = np.tanh(mezcla * 1.05) * 0.95
    wav = Path(carpeta) / f"{ej['nombre']}.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mezcla * 32767).astype("<i2").tobytes())
    if shutil.which("ffmpeg"):
        mp3 = wav.with_suffix(".mp3")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-b:a", "192k", str(mp3)], check=True)
        wav.unlink()
        return mp3
    return wav


def main():
    carpeta = Path(sys.argv[1] if len(sys.argv) > 1 else "ejemplos_biblioteca")
    if len(sys.argv) > 2:
        biblioteca._RUTA = Path(sys.argv[2])
    if not biblioteca.resumen()["total"]:
        raise SystemExit(f"No hay biblioteca en {biblioteca.ruta()}: pásala como segundo argumento")
    carpeta.mkdir(parents=True, exist_ok=True)
    for ej in EJEMPLOS:
        print("  →", render(ej, carpeta))


if __name__ == "__main__":
    main()
