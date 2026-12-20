# Yantra 2 · fase 1 · Compositor (beta 0.210.0)

En Estudio, **Compositor** previsualiza una forma de 64–384 compases (múltiplo de 4), Goa / psytrance clásico / moderno, 1 o 2 clímax, tónica, BPM, seed maestra y controles de psicodelia, hipnosis y complejidad. Son parámetros editoriales de densidad, entrelazado, perfiles y variación, no mediciones perceptuales. Cada sección permite cambiar seed, modo armónico y bajo.
 
Generar utiliza los motores originales de Yantra, sin puertos MIDI y sin modificar config.toml. Congela las notas resultantes en clips de Estudio editables. El plan conserva seeds jerárquicas: motivos compartidos de pulso, contrapunto y lead; las ornamentaciones y batería dependen de la sección. Bajo y pad conservan seeds globales. La regeneración recompone el tema entero; guarda primero cualquier edición manual que quieras preservar. Los finales de notas que cruzan una frontera se recortan al final de la sección.

15 pistas: 8 voces musicales, bajo, pad, batería, llamada, respuesta, FX y texturas. Estas dos últimas son pistas reservadas sin notas automáticas todavía. Las rutas MIDI exclusivas existentes se respetan; pistas sin salida propia quedan en silencio. **Afinación / MIDI** permite ajustar −48 a +48 semitonos por pista, canal y salida. La afinación se aplica a la reproducción y a Vivo sin alterar las notas del piano roll. La batería queda sin transposición. No se impone automatización CC ni cambios de programa. Las herramientas de modulación existentes siguen disponibles.

Para trabajar: previsualiza → ajusta secciones → genera → configura rutas/afinación → escucha con tus sintetizadores → guarda en Temas → exporta a Vivo con el flujo existente. Detén el reloj y sal de Vivo al generar. Para volver a la versión previa usa el selector de canal Estable; no garantiza que ediciones guardadas en una versión posterior sean reversibles.

Pruebas: `python -m unittest pruebas.compositor -v`. Requiere dependencias de Yantra, no hardware. La fase no implica validación en sintetizadores reales.
