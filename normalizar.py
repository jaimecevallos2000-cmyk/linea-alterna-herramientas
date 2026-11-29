#!/usr/bin/env python3
"""Normaliza la pista de narración completa a -14 LUFS con pico real máximo de -1 dBTP.

Aplica una sola ganancia lineal a toda la pista: no comprime, no limita y no mueve
ninguna muestra en el tiempo, así que la duración y los tiempos por palabra no cambian.
Si llegar a -14 LUFS haría pasar el pico de -1 dBTP, se usa la ganancia máxima que
respeta el pico (la pista queda algo más baja que -14, sin distorsión).

Se aplica una vez, después de unir los bloques y antes de transcribir.
Uso: python3 normalizar.py narracion.wav narracion_norm.wav
"""
import re, subprocess, sys

OBJ_LUFS, MAX_TP = -14.0, -1.0


def medir(f):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary:"):]
    return (float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)),
            float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", s).group(1)))


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    ent, sal = sys.argv[1:]
    i, tp = medir(ent)
    g = min(OBJ_LUFS - i, MAX_TP - tp)
    info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                           "stream=sample_rate,channels,codec_name", "-of", "default=nw=1", ent],
                          capture_output=True, text=True).stdout
    sr = re.search(r"sample_rate=(\d+)", info).group(1)
    ch = re.search(r"channels=(\d+)", info).group(1)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", ent, "-af", f"volume={g:.4f}dB",
                    "-ar", sr, "-ac", ch, "-c:a", "pcm_s24le", sal], check=True)
    i2, tp2 = medir(sal)
    print(f"Antes: {i:.1f} LUFS, pico {tp:.1f} dBTP · ganancia {g:+.2f} dB · después: {i2:.1f} LUFS, pico {tp2:.1f} dBTP")
    if g == MAX_TP - tp and g < OBJ_LUFS - i:
        print("Limitado por el pico: la pista queda bajo -14 LUFS para no distorsionar.")


if __name__ == "__main__":
    main()
