#!/usr/bin/env python3
"""Junta los cuadros clave de un bloque en una sola imagen para revisión.

Solo sirve para revisar: no toca los cuadros ni el render final.
Cada miniatura lleva el nombre del archivo (por ejemplo, plano_047.png -> "plano 047").
Uso: python3 hoja_contactos.py salida.png cuadro1.png cuadro2.png ... [--cols 2] [--ancho 640]
"""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("salida")
    ap.add_argument("cuadros", nargs="+")
    ap.add_argument("--cols", type=int, default=2)
    ap.add_argument("--ancho", type=int, default=640)
    a = ap.parse_args()
    imgs = [Image.open(c).convert("RGB") for c in a.cuadros]
    w = a.ancho
    h = max(round(i.height * w / i.width) for i in imgs)
    barra, m = 34, 8
    filas = -(-len(imgs) // a.cols)
    hoja = Image.new("RGB", (a.cols * (w + m) + m, filas * (h + barra + m) + m), (24, 24, 24))
    d = ImageDraw.Draw(hoja)
    try:
        fuente = ImageFont.truetype("DejaVuSans-Bold.ttf", 22)
    except OSError:
        fuente = ImageFont.load_default()
    for k, (img, ruta) in enumerate(zip(imgs, a.cuadros)):
        x = m + (k % a.cols) * (w + m)
        y = m + (k // a.cols) * (h + barra + m)
        hoja.paste(img.resize((w, round(img.height * w / img.width)), Image.LANCZOS), (x, y + barra))
        d.text((x + 6, y + 5), Path(ruta).stem.replace("_", " "), fill=(255, 255, 255), font=fuente)
    hoja.save(a.salida)
    print(f"{a.salida}: {len(imgs)} cuadros, {hoja.width}x{hoja.height}")


if __name__ == "__main__":
    main()
