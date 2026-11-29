#!/usr/bin/env python3
"""Validación de los audios de Línea Alterna en un solo comando.

Mide, por archivo y por pieza: duración, palabras por minuto, volumen integrado (LUFS),
pico real y tono medio; marca los archivos que se desvían de la mediana del capítulo
y revisa las duraciones mínimas. No modifica ningún audio.

Uso: python3 validar_audio.py guion.json carpeta_audios
Requisitos: ffmpeg, ffprobe y numpy.
"""
import json, re, subprocess, sys, statistics as st
from pathlib import Path
import numpy as np

MIN_YT = 8 * 60 + 30
CORTO_MIN, CORTO_MAX = 60, 90
PPM_MIN, PPM_MAX = 170, 190
LIM_LU, LIM_F0 = 2.0, 0.10
ETIQ = re.compile(r"<(short pause|long pause)>")


def duracion(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", str(f)], capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def loudness(f):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    resumen = r.stderr[r.stderr.rfind("Summary:"):]
    i = float(re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", resumen).group(1))
    tp = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", resumen)
    return i, float(tp.group(1)) if tp else float("nan")


def tono_medio(f, sr=16000):
    """Mediana de f0 (Hz) en tramos con voz, por autocorrelación; determinista y sin dependencias extra."""
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(pcm, dtype=np.float32)
    n, hop = int(0.04 * sr), int(0.02 * sr)
    lo, hi = int(sr / 300), int(sr / 70)
    if len(x) < n:
        return float("nan")
    umbral = 0.1 * np.sqrt(np.mean(x ** 2) + 1e-12)
    f0 = []
    for i in range(0, len(x) - n, hop):
        fr = x[i:i + n] - x[i:i + n].mean()
        if np.sqrt(np.mean(fr ** 2)) < umbral:
            continue
        ac = np.correlate(fr, fr, "full")[n - 1:]
        if ac[0] <= 0:
            continue
        seg = ac[lo:hi]
        k = int(np.argmax(seg))
        if seg[k] / ac[0] > 0.3:
            f0.append(sr / (lo + k))
    return float(np.median(f0)) if f0 else float("nan")


def mmss(s):
    s = int(round(s))
    return f"{s // 60}:{s % 60:02d}"


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    g = json.load(open(sys.argv[1], encoding="utf-8"))
    carpeta = Path(sys.argv[2])
    filas, faltan = [], []
    for p in g["piezas"]:
        f = carpeta / f"{p['archivo']}.wav"
        if not f.exists():
            if p["tipo"] != "reserva":
                faltan.append(f.name)
            continue
        pal = sum(len(ETIQ.sub(" ", b["texto"]).split()) for b in p["bloques"])
        d = duracion(f)
        i, tp = loudness(f)
        filas.append(dict(archivo=f.name, tipo=p["tipo"], pal=pal, dur=d, lufs=i, tp=tp, f0=tono_medio(f)))
    if not filas:
        sys.exit("No se encontró ningún audio.")

    med_l = st.median(r["lufs"] for r in filas)
    f0s = [r["f0"] for r in filas if r["f0"] == r["f0"]]
    med_f = st.median(f0s) if f0s else float("nan")
    print(f"Referencia del capítulo: volumen {med_l:.1f} LUFS · tono medio {med_f:.0f} Hz\n")
    print(f"{'archivo':34} {'dur':>5} {'ppm':>4} {'LUFS':>6} {'pico':>6} {'tono':>5}  estado")
    regenerar = []
    for r in filas:
        ppm = r["pal"] / (r["dur"] / 60)
        notas = []
        if abs(r["lufs"] - med_l) > LIM_LU:
            notas.append(f"volumen {r['lufs'] - med_l:+.1f} LU")
        if r["f0"] == r["f0"] and med_f == med_f and abs(r["f0"] / med_f - 1) > LIM_F0:
            notas.append(f"tono {100 * (r['f0'] / med_f - 1):+.0f} %")
        if notas:
            regenerar.append(r["archivo"])
        print(f"{r['archivo']:34} {mmss(r['dur']):>5} {ppm:4.0f} {r['lufs']:6.1f} {r['tp']:6.1f} {r['f0']:5.0f}  "
              + ("REGENERAR (" + ", ".join(notas) + ")" if notas else "ok"))

    print()
    yt = [r for r in filas if r["tipo"] == "yt"]
    res = [r for r in filas if r["tipo"] == "reserva"]
    if yt:
        d = sum(r["dur"] for r in yt) + sum(r["dur"] for r in res)
        ppm = sum(r["pal"] for r in yt + res) / (d / 60)
        estado = "cumple" if d >= MIN_YT else "NO CUMPLE: pedir el bloque de reserva"
        print(f"Episodio de YouTube: {mmss(d)}{' con reserva' if res else ''} · {ppm:.0f} ppm · mínimo 8:30: {estado}")
        if not PPM_MIN <= ppm <= PPM_MAX:
            print(f"  Ritmo fuera de {PPM_MIN} a {PPM_MAX} ppm" + (" (bajo 165: probar variante B en el próximo capítulo)" if ppm < 165 else ""))
    for r in filas:
        if r["tipo"] == "fb":
            estado = "ok" if CORTO_MIN <= r["dur"] <= CORTO_MAX else "AJUSTAR TEXTO (60 a 90 s)"
            print(f"Corto {r['archivo']}: {mmss(r['dur'])} · {estado}")
    if faltan:
        print("Faltan: " + ", ".join(faltan))
    if regenerar:
        print("Regenerar con el mismo estilo: " + ", ".join(regenerar))
    ppm_cap = sum(r["pal"] for r in filas) / (sum(r["dur"] for r in filas) / 60)
    print(f"\nVelocidad medida del capítulo (para Estado actual): {ppm_cap:.0f} palabras por minuto")


if __name__ == "__main__":
    main()
