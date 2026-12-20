# Yantra 2 · Compositor (beta 0.212.0)

## Fase 1 (0.210.0)

En Estudio, **Compositor** previsualiza una forma de 64–384 compases (múltiplo de 4), Goa / psytrance clásico / moderno, 1 o 2 clímax, tónica, BPM, seed maestra y controles de psicodelia, hipnosis y complejidad. Son parámetros editoriales de densidad, entrelazado, perfiles y variación, no mediciones perceptuales. Cada sección permite cambiar seed, modo armónico y bajo.
 
Generar utiliza los motores originales de Yantra, sin puertos MIDI y sin modificar config.toml. Congela las notas resultantes en clips de Estudio editables. El plan conserva seeds jerárquicas: motivos compartidos de pulso, contrapunto y lead; las ornamentaciones y batería dependen de la sección. Bajo y pad conservan seeds globales. La regeneración recompone el tema entero; guarda primero cualquier edición manual que quieras preservar. Los finales de notas que cruzan una frontera se recortan al final de la sección.

15 pistas: 8 voces musicales, bajo, pad, batería, llamada, respuesta, FX y texturas. Estas dos últimas son pistas reservadas sin notas automáticas todavía. Las rutas MIDI exclusivas existentes se respetan; pistas sin salida propia quedan en silencio. **Afinación / MIDI** permite ajustar −48 a +48 semitonos por pista, canal y salida. La afinación se aplica a la reproducción y a Vivo sin alterar las notas del piano roll. La batería queda sin transposición. No se impone automatización CC ni cambios de programa. Las herramientas de modulación existentes siguen disponibles.

Para trabajar: previsualiza → ajusta secciones → genera → configura rutas/afinación → escucha con tus sintetizadores → guarda en Temas → exporta a Vivo con el flujo existente. Detén el reloj y sal de Vivo al generar. Para volver a la versión previa usa el selector de canal Estable; no garantiza que ediciones guardadas en una versión posterior sean reversibles.

Pruebas: `python -m unittest pruebas.compositor -v`. Requiere dependencias de Yantra, no hardware. La fase no implica validación en sintetizadores reales.

## Fase 2 · fraseo y diálogo (0.211.0)

Dos controles adicionales independientes:
- **Evolución de frases** (75% inicial): microdinámica de acentos, puertas más cortas en las voces de fondo y respiraciones al cierre de bloques de 4/8 compases. No modifica el MIDI del pulso ni la base rítmica.
- **Diálogo entre voces** (70% inicial): asigna foco y respuesta en parejas de dos compases, activa una voz complementaria cuando hay presupuesto de voces, y selecciona ataques reales para que no todas las capas se superpongan en la misma semicorchea. En Goa permite más solape que en los perfiles clásico y moderno; los ataques conjuntos puntuales al inicio de frase se permiten. El lead, si tiene pareja, cede el segundo turno cuando el control llega a 50%.

La nueva capa solo elimina ataques existentes y acorta duraciones o modifica velocidades de esas voces. No inventa alturas ni mueve notas a otro momento armónico. El plan muestra foco/respuesta por bloque; es una intención de orquestación, no una garantía de que haya ataques en todos los compases. Las notas siguen proviniendo del Motor nativo.

Al abrir un tema de la beta anterior se preservan sus clips y el plan se migra con ambos controles en 0%. Sube los controles y regenera si quieres aplicar la nueva capa. Para reproducir la versión 0.210, pon ambos en 0: se comprobó igualdad de los 10.105 eventos MIDI compilados para la seed de referencia. La seed y duración de cada sección no cambian al activar el fraseo. Los proyectos creados en la versión anterior no requieren borrar datos.

Mediciones A/B con seed YGOA-145-240-27, 145 BPM, 240 compases, hipnosis 85, psicodelia 80, complejidad 60, dos clímax. Comparación entre 0/0 y 75/70 de los controles nuevos:
| Perfil | Notas del lead (A → B) | Compases con lead | Celdas compartidas de acompañamiento (A → B) |
| --- | --- | --- | --- |
| Goa | 153 → 72 | 16 → 8 | 8,64% → 4,16% |
| Psy clásico | 24 → 8 | 16 → 8 | 7,26% → 2,02% |
| Psy moderno | 130 → 64 | 16 → 8 | 7,60% → 1,66% |

La tasa es la fracción de semicorcheas con algún ataque de las siete voces secundarias que tienen ataques de más de una voz secundaria; excluye pulso, bajo, pad y batería. No mide consonancia ni la percepción de hipnosis. En el Goa de referencia el pulso, bajo, pad y batería son exactamente iguales en MIDI; la media de voces melódicas con ataque en cada compás sube de 2,117 a 2,596. Estas cifras corresponden a una seed concreta, no generalizaciones sobre todas las canciones.

Pruebas adicionales: comparativa A/B, migración de metadatos, capa editorial sin alturas nuevas, extremos de longitud y estilos. Se mantiene la prueba de afinación y compilación Estudio/Vivo. La regeneración selectiva de una voz/sección y la creación de FX/texturas todavía se abordarán en fases posteriores.

## Fases 3–8 · integración para primeras pruebas de Vivo (0.212.0)

- Nuevos controles de acompañamiento, ambientación y armonía variada. Se reutilizan los motores nativos para riffs, pedal, arpegios, ácido, stabs y motivos; FX y texturas generan MIDI de nota, no CC ni pitch bend obligatorios. Cada sección puede especificar progresión, grados de Viaje y duración del acorde.
- **Generar transiciones** activa las recetas nativas de Estudio, almacenadas en `transiciones` como regiones editoriales no destructivas. Las salidas de sección eligen rise, caja, corte seco, drop o respiro; microfills de 4/8 pasos antes de algunas nuevas entradas. No se automapearán filtros ni patches. Los bloques pueden editarse en el editor de transiciones habitual.
- **Bombo en el uno** controla el golpe real de salida: si está desactivado, se quita incluso el bombo que venía en el clip entrante; si está activado no se duplica el golpe existente. No se cambia la batería original del clip.
- **Silencio del redoble antes del uno**: 0–4 semicorcheas sin ataques del fill (también corta su duración). Las capas de batería admiten `voces` (bombo, caja, tom); la receta usa toms únicamente cuando el kit tiene fila tom; Circuit estándar puede usar caja, no inventa una muestra de tom. El selector del compositor ofrece fills de caja, bombo/caja, baterista y mezcla. El editor habitual conserva sus demás capas.
- **Regenerar sección / voz** usa el plan guardado y reemplaza únicamente la región canónica de la selección. Conserva rutas, afinación, automatización, armonía, transiciones y material no seleccionado. Una seed de sección cambia adornos, no necesariamente los motivos globales; una seed de voz permite variar ese motivo localmente. Si se movió la estructura/armonía o hay regiones manuales superpuestas, se rechaza la operación en vez de destruirlas. La regeneración selectiva de una pista se limita a las ocho voces sec0–7; las auxiliares requieren sección completa.
- Exportación a Vivo: chequeo de rutas ausentes y duplicadas; el mute en vivo libera notas de la pista de inmediato; el puente no reactiva pistas originalmente muteadas. El setlist, salto cuantizado y puentes existentes siguen disponibles. No se ha probado aún con puertos/sintes reales.

El tema de demostración usa YGOA-145-240-27, 145 BPM, 240 compases, 2 clímax, acompañamiento 65, transiciones 75, ambientación 35, armonía variada activa. Mantra termina en drop de 8 pasos sin bombo en el uno; el drop posterior sí tiene bombo. En la muestra se renderizaron los eventos compilados por Estudio con las transiciones aplicadas. Los sonidos son sintetizadores virtuales, no una grabación de hardware.

Prueba en hardware: actualiza canal Beta, genera un tema corto (64–96 compases), revisa Afinación/MIDI y asigna rutas exclusivas, comprueba las muestras de Circuit y escucha Estudio. Guarda/exporta el tema a Vivo, detén el reloj, agrega al setlist, carga y activa Vivo; comprueba los saltos y mutes. Empieza con volumen moderado. La modulación permanece manual con la matriz/LFO existentes; el compositor no automatiza CC por defecto.
