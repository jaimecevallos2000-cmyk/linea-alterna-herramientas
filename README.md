# Herramientas de Línea Alterna

Scripts fijos que Claude descarga y ejecuta sin reescribirlos. Requieren Python 3, numpy, Pillow, ffmpeg y ffprobe.

| Script | Para qué | ¿Cambia el video final? |
| --- | --- | --- |
| voz_bloques.py | Genera los bloques de voz para Google AI Studio a partir de guion.json y revisa las reglas de texto y duración | No: solo produce texto |
| validar_audio.py | Mide duración, palabras por minuto, volumen, pico y tono de cada audio; marca desvíos y mínimos | No: solo mide |
| normalizar.py | Lleva la pista completa a -14 LUFS (pico ≤ -1 dBTP) con una sola ganancia lineal | No mueve tiempos ni comprime; es la regla 7 de Dirección de voz |
| hoja_contactos.py | Junta los cuadros clave de un bloque en una imagen de revisión | No: no toca los cuadros |

Cambios a estos scripts solo con aprobación de Jaime.
