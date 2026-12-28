# PsyGoaEngine v3.9 en Yantra

Los 14 especialistas de Gemini como un estilo más de secuencia: **PsyGoaEngine (Gemini)**.

- `PsyGoaEngine-v3.9.js` es el original, sin una línea cambiada. Si Gemini saca otra versión, se reemplaza el archivo.
- `runner.js` lo corre en Node (una vez por seed y opciones; el resultado se guarda en memoria).
- `__init__.py` pasa las notas al patrón de Yantra: altura, ataque (incluidas las fusas), largo, velocidad,
  slides, acentos y las curvas de filtro (CC74) y resonancia (CC71).
- El motor las toca (`Motor._tocar_psygoa`) con la guía `psygoa_guia`: `yantra` (por defecto) pasa cada nota a grado
  de su escala y la toca en la escala y la armonía del tema, como las demás secuencias; `original` deja las alturas
  tal cual, transpuestas a la tónica. Ritmo, largos, velocidades y slides son siempre los del original. Con `pulso`
  (½, ¼) los ataques y los largos se estiran.

Opciones de la secuencia: `psygoa_modo`, `psygoa_compases`, `psygoa_variacion` (A–D), `psygoa_vincular`
(la seed decide escala y macros, como el original), `psygoa_escala`, `psygoa_macros` (JSON `{"m1": 0.5}`).

Hace falta Node: `sudo apt install -y nodejs` (el instalador ya lo trae). Sin Node la secuencia calla y la app avisa.

Prueba: `python3 -m pruebas.psygoa` toca cada modo en el motor y lo compara nota por nota con el original.
