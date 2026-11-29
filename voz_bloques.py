#!/usr/bin/env python3
"""Genera los bloques de voz de Línea Alterna para Google AI Studio a partir de guion.json.

El guion se escribe una sola vez (guion.json) y este script produce la entrega de voz
con el formato del canal: archivo, bloques numerados, estilo y texto en bloque de código.

Uso: python3 voz_bloques.py guion.json [--ppm 180] > bloques_voz.md

guion.json:
{
  "capitulo": "cap02",                       # o "lab01" en días de laboratorio
  "ppm": 180,                                 # opcional: velocidad medida del capítulo anterior
  "piezas": [
    {"archivo": "cap02_fb_A", "tipo": "fb", "bloques": [{"texto": "..."}]},
    {"archivo": "cap02_yt_01_gancho", "tipo": "yt", "bloques": [{"texto": "..."}]},
    {"archivo": "cap02_yt_06_veredicto", "tipo": "yt",
     "bloques": [{"texto": "...", "excepcion": "reflexion"}]},   # o "climax"
    {"archivo": "cap02_yt_reserva", "tipo": "reserva", "bloques": [{"texto": "..."}]}
  ]
}
Sale con código 1 si hay errores que impiden la entrega (se listan al final).
"""
import json, re, sys, argparse

ESTILO_BASE = "Friendly, medium energy"
EXCEPCIONES = {
    "climax": ("Friendly, medium energy, slightly faster", "clímax"),
    "reflexion": ("Friendly, medium energy, slightly slower", "reflexión final"),
}
PPM_DEFECTO = 180
MIN_YT_ESTIMADO = 8 * 60 + 45      # 8:45 estimados para asegurar 8:30 reales
CORTO_MIN, CORTO_MAX = 60, 90
ETIQUETAS = re.compile(r"<(short pause|long pause)>")
PROHIBIDOS = re.compile(r"[()\[\]{}*#_~]|[\U0001F000-\U0001FAFF☀-➿]")
HABLANTE = re.compile(r"^\s*[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ ]{0,20}:\s")


def palabras(texto):
    return len(ETIQUETAS.sub(" ", texto).split())


def frases(texto):
    limpio = ETIQUETAS.sub(" ", texto).strip()
    return len([f for f in re.split(r"(?<=[.!?…])\s+", limpio) if f.strip()])


def mmss(seg):
    seg = int(round(seg))
    return f"{seg // 60}:{seg % 60:02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("guion")
    ap.add_argument("--ppm", type=float)
    a = ap.parse_args()
    g = json.load(open(a.guion, encoding="utf-8"))
    ppm = a.ppm or g.get("ppm") or PPM_DEFECTO
    errores, avisos, salida = [], [], []
    total_yt, n_exc, num_yt = 0.0, 0, 0

    for p in g["piezas"]:
        tipo, nombre = p["tipo"], p["archivo"]
        if tipo not in ("fb", "yt", "reserva"):
            errores.append(f"{nombre}: tipo desconocido '{tipo}'")
        n_pal = sum(palabras(b["texto"]) for b in p["bloques"])
        dur = n_pal / ppm * 60
        cab = f"**Archivo {nombre}.wav** (duración estimada: {mmss(dur)})"
        if tipo == "reserva":
            cab += " · RESERVA: grabar solo si Claude lo pide tras medir la duración"
        salida += [cab, ""]
        num = 0 if tipo == "fb" else num_yt
        for b in p["bloques"]:
            t = b["texto"].strip()
            num += 1
            exc = b.get("excepcion")
            if exc:
                if tipo != "yt":
                    errores.append(f"{nombre} bloque {num}: las excepciones de estilo solo van en el episodio de YouTube")
                if exc not in EXCEPCIONES:
                    errores.append(f"{nombre} bloque {num}: excepción '{exc}' no válida (climax o reflexion)")
                    exc = None
                else:
                    n_exc += 1
            if PROHIBIDOS.search(t):
                errores.append(f"{nombre} bloque {num}: tiene paréntesis, corchetes, símbolos o emojis")
            if HABLANTE.search(t):
                errores.append(f"{nombre} bloque {num}: parece llevar nombre de hablante")
            if re.search(r"\d", t):
                errores.append(f"{nombre} bloque {num}: hay cifras; escríbelas como se pronuncian")
            if re.search(r"<(?!short pause>|long pause>)[^>]*>", t):
                errores.append(f"{nombre} bloque {num}: etiqueta no permitida (solo <short pause> y <long pause>)")
            if t.count("<short pause>") > 2:
                errores.append(f"{nombre} bloque {num}: más de 2 <short pause>")
            nf = frases(t)
            if not 2 <= nf <= 4:
                avisos.append(f"{nombre} bloque {num}: {nf} frases (lo normal son 2 a 4)")
            if exc:
                estilo, motivo = EXCEPCIONES[exc]
                salida.append(f"Bloque {num} · Estilo: {estilo} · EXCEPCIÓN ({motivo})")
            else:
                salida.append(f"Bloque {num} · Estilo: {ESTILO_BASE}")
            salida += ["```", t, "```", ""]
        if tipo == "yt":
            num_yt = num
            total_yt += dur
        salida += [f"Guárdalo como **{nombre}.wav** · duración estimada: {mmss(dur)}", "", "---", ""]
        if tipo == "fb" and not CORTO_MIN <= dur <= CORTO_MAX:
            avisos.append(f"{nombre}: {mmss(dur)} estimados, fuera de 1:00 a 1:30 (objetivo 1:00 a 1:15)")

    if n_exc > 2:
        errores.append(f"El episodio tiene {n_exc} excepciones de estilo; el máximo es 2")
    if total_yt:
        ok = "cumple" if total_yt >= MIN_YT_ESTIMADO else "NO CUMPLE: alargar el guion"
        salida.append(f"**Suma estimada del episodio de YouTube:** {mmss(total_yt)} a {ppm:.0f} palabras por minuto "
                      f"(mínimo 8:45 estimados para asegurar 8:30 reales: {ok})")
        if total_yt < MIN_YT_ESTIMADO:
            errores.append(f"Episodio estimado en {mmss(total_yt)}, bajo 8:45")
    print("\n".join(salida).rstrip())
    for x in avisos:
        print(f"AVISO: {x}", file=sys.stderr)
    for x in errores:
        print(f"ERROR: {x}", file=sys.stderr)
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
