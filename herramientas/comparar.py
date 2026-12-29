"""¿Qué cambió de sonido desde la última versión? Toca todos los estilos con seeds fijas en las dos y lista solo lo distinto.

  python3 herramientas/comparar.py                          contra lo último subido a la beta
  python3 herramientas/comparar.py --con 6e4fda7            contra otra versión (commit, rama)
  python3 herramientas/comparar.py --espera "sec arpegio3,bajo"   falla si cambia algo que no empieza así
  python3 herramientas/comparar.py --audio carpeta          además, un MP3 «antes y después» de lo que cambió (numpy y ffmpeg)
"""
import argparse
import json
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASO, TOTAL = 6, 16 * 96
SILENCIO_POR_DISENO = ("lead psy", "lead noventa loco", "sec psytrance piano", "sec psytrance espacio", "gemini")


def foto(carpeta, salida):
    x = subprocess.run([sys.executable, str(RAIZ / "pruebas" / "foto.py"), str(salida)], cwd=carpeta, capture_output=True, text=True)
    if x.returncode:
        raise SystemExit(f"No pude tocar {carpeta}:\n{x.stderr[-1500:]}")
    return json.loads(Path(salida).read_text())


def silencio(ns):
    peor = fin = 0
    for t, _, _, d in sorted(ns):
        peor, fin = max(peor, t - fin), max(fin, t + d)
    return max(peor, TOTAL - fin) / PASO


def ciclo(ns):
    b = {}
    for t, n, *_ in ns:
        b.setdefault(round(t / PASO), n)
    return max(100 * sum(b[i] == b.get(i + k) for i in b if i + k in b) / max(1, sum(i + k in b for i in b)) for k in (3, 5, 6, 7))


MEDIDAS = {   # nombre: (cómo se mide, desde cuánto avisar)
    "notas por compás": (lambda ns: len(ns) / 16, .7), "silencio más largo (pasos)": (silencio, 1.5),
    "alturas distintas": (lambda ns: len({n[1] for n in ns}), 1), "ciclo que se repite (%)": (ciclo, 8),
    "largo de nota (pasos)": (lambda ns: statistics.mean(n[3] for n in ns) / PASO, .3), "fuerza": (lambda ns: statistics.mean(n[2] for n in ns), 5),
    "compases distintos": (lambda ns: len({tuple((t % 96, n) for t, n, *_ in ns if t // 96 == c) for c in range(16)}), 1.5)}


def mide(xs):
    xs = [x for x in xs if x]
    res = {k: statistics.mean(f(x) for x in xs) if xs else 0 for k, (f, _) in MEDIDAS.items()}
    res["ritmos distintos entre seeds"] = len({tuple(t for t, *_ in x) for x in xs})
    return res


def igual(a, b):
    """% de notas (momento y altura) que están en las dos."""
    A, B = ({(i, t, n) for i, ns in enumerate(x) for t, n, *_ in ns or []} for x in (a, b))
    return 100 * len(A & B) / max(1, len(A | B))


def comparar(antes, ahora):
    """[(nombre, % igual, [avisos])] de lo que cambió."""
    res = []
    for n in ahora:
        if n not in antes or antes[n] == ahora[n]:
            continue
        a, b, av = mide(antes[n]), mide(ahora[n]), []
        for k in a:
            if abs(a[k] - b[k]) >= (MEDIDAS[k][1] if k in MEDIDAS else 2):
                av.append(f"{k}: {a[k]:.1f} → {b[k]:.1f}")
        if b["silencio más largo (pasos)"] >= 6 > a["silencio más largo (pasos)"] and not n.startswith(SILENCIO_POR_DISENO):
            av.insert(0, "¡OJO! abre silencios de más de un tiempo")
        res.append((n, igual(antes[n], ahora[n]), av))
    return res


def audio(carpeta, antes, ahora, cambios):
    import wave

    import numpy as np
    SR, tk = 32000, 60 / 142 / 24
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)

    def toca(ns, bajo):
        o = np.zeros(int(8 * 96 * tk * SR) + SR)
        for t, n, v, d in ns:
            if t >= 768:
                continue
            m = int((min(d, 768 - t) * tk + .03) * SR)
            x = np.arange(m) / SR
            f = 440 * 2 ** ((n - 69) / 12)
            w = sum(np.sin(2 * np.pi * f * k * x) / k for k in range(1, 5 if bajo else 9) if f * k < SR / 2.2)
            i = int(t * tk * SR)
            w = w * np.minimum(1, x / .003) * np.clip((m / SR - x) / .03, 0, 1) * v / 127 * .25
            o[i:i + m] += w[:len(o) - i]
        x = np.arange(int(.2 * SR)) / SR
        k = np.sin(2 * np.pi * (48 * x + 9 * (1 - np.exp(-x * 38)))) * np.exp(-x * 14) * .7
        for b in range(32):
            i = int(b * 24 * tk * SR)
            o[i:i + len(k)] += k
        return np.tanh(o)
    for i, (n, _, _) in enumerate(cambios[:24], 1):
        if not antes[n][0] or not ahora[n][0]:
            continue
        x = np.concatenate([toca(antes[n][0], n.startswith("bajo")), np.zeros(SR // 2), toca(ahora[n][0], n.startswith("bajo"))])
        base = carpeta / f"{i:02d}_{''.join(c if c.isalnum() else '_' for c in n)}"
        with wave.open(f"{base}.wav", "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((x * 30000).astype("<i2").tobytes())
        if not subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{base}.wav", "-b:a", "128k", f"{base}.mp3"], check=False).returncode:
            Path(f"{base}.wav").unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--con", default="origin/develop/yantra-2")
    p.add_argument("--espera", default=None, help="lo que sí debe cambiar (comienzos de nombre, con comas)")
    p.add_argument("--audio", default=None)
    o = p.parse_args()
    tmp = Path(tempfile.mkdtemp())
    git = lambda *a: subprocess.run(["git", "-C", str(RAIZ), *a], check=True, capture_output=True, text=True)   # noqa: E731
    git("worktree", "add", "-f", "--detach", str(tmp / "vieja"), o.con)
    try:
        antes = foto(tmp / "vieja", tmp / "antes.json")
    finally:
        git("worktree", "remove", "--force", str(tmp / "vieja"))
    ahora = foto(RAIZ, tmp / "ahora.json")
    cambios = comparar(antes, ahora)
    nuevos, faltan = [n for n in ahora if n not in antes], [n for n in antes if n not in ahora]
    print(f"{len(ahora)} sonidos contra {o.con}: {len(ahora) - len(cambios) - len(nuevos)} iguales, {len(cambios)} cambiaron"
          + (f", nuevos: {', '.join(nuevos)}" if nuevos else "") + (f", YA NO ESTÁN: {', '.join(faltan)}" if faltan else ""))
    for n, ig, av in cambios:
        print(f"  {n}: {ig:.0f} % de las notas igual" + "".join(f"\n      {x}" for x in av))
    if o.audio and cambios:
        audio(o.audio, antes, ahora, cambios)
        print(f"Audio «antes y después» en {o.audio}")
    if o.espera is None:
        return 1 if faltan else 0
    si = tuple(x.strip() for x in o.espera.split(",") if x.strip())
    ajenos = [n for n, *_ in cambios if not (si and n.startswith(si))]
    if ajenos or faltan:
        print(f"\nCAMBIÓ ALGO QUE NO SE PIDIÓ: {', '.join(ajenos + faltan)}")
        return 1
    print("\nSolo cambió lo esperado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
