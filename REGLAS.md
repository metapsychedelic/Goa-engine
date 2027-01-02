# Reglas del sonido (decididas por el usuario)

Lo que ya se decidió de oído. Ningún cambio las rompe sin preguntarle antes. Cada una dice qué prueba la cuida:
si una prueba pide lo contrario de una regla, la que está mal es la prueba.

| Regla | La cuida |
|---|---|
| **Nada abre medio compás de silencio por su cuenta**, ni en bajos ni en secuencias. De fábrica «Silencios» va en 0. | `pruebas/silencios.py` |
| **La densidad solo saca notas**: sueltas y repartidas, sin silencios rítmicos que se repitan ni tiempos enteros vacíos. Vale para secuencias, bajos y notas congeladas. «Silencios», en los bajos, es aparte. | `pruebas/silencios.py` |
| **Estilos con silencio por diseño: no se rellenan.** Lead Psy, Lead 90s «Locura», psytrance espacio y piano, los especialistas de Gemini, zenon, dub y las flautas (respiran). | `herramientas/comparar.py` |
| **El arpegio es de tres notas**, también cuando muta. «Variado» queda como opción. | `pruebas/arpegio.py` |
| **Los remates cierran cada frase de la escena**, con cualquier largo de patrón. | `pruebas/modulo_bajo.py`, `pruebas/cierres_sec.py` |
| **Los adornos (Hijaz y demás) no cambian el tono** de la secuencia. | `pruebas/cierres_sec.py` |
| **Lo que cambia con el tiempo sigue cambiando** con patrones cortos: mutación, vida de la frase, Déjà vu, filtros propios. | `pruebas/evolucion_app.py` |
| **La armonía mueve todo junto**, no solo el pad. «Anuncia» viene apagado. | `pruebas/armonia_pantalla.py`, `pruebas/armonia_app.py` |
| **«Oscuro y misterioso» en la tónica** es que cada paso suene más grave hasta llegar a la original. | `pruebas/tonicas.py` |
| **Sumar un sonido al beat nunca quita** notas de otro. | pruebas del motor de beats |
| **En una pareja la madre no se toca nunca**: la otra se acomoda a ella, no sube más que ella y solo usa escalas que no la contradicen. | `pruebas/pareja.py` |
| **Lo escrito en el molde de la batería no se borra ni se mueve**: las capas solo suman o cambian la fuerza. | `pruebas/molde.js` |
| **Los beats de las familias vienen puros**, sin remates, fills ni crash: eso lo pone Yantra. «Con remates» queda como opción. | `pruebas/estudio.py`, `pruebas/pantalla_mas.py` |
| **Ácido TD-3: la casa manda** (dos tercios de las notas o más), muerden pocas (♭2, octava, ♭7), casi sin quintas; la primera mitad del compás no cambia y el 1 va sin acento. Con «Con aire», las madres en 0 % suenan tal cual. | `pruebas/acidotd3.py` |
| **Ácido TD-3 va recto** (31-12-2026): 16 ataques por compás, sin silencios; slides y acentos claros. «Con aire» queda como opción. | `pruebas/acidotd3.py` |
| **No se pierden funciones** al rediseñar, y cada control está en un solo lugar y muestra lo que de verdad suena. | `pruebas/secuencias.py`, `pruebas/controles_pantalla.py` |
| **Lo nuevo va solo a la beta** (`develop/yantra-2`), nunca a `main`. | la rutina de `CLAUDE.md` |
| **Cortar o mover un bloque no cambia sus notas**, ni toca las otras escenas; recortado por la izquierda no vuelve a empezar. Dos secuencias de una máquina nunca suenan a la vez. | `pruebas/bloques.py`, `pruebas/bloques_pantalla.py` |
| **Los parches de la MicroFreak van siempre con su volumen al máximo** (1-1-2027): la máquina le suena baja. | `pruebas/freak_clasicos.py` |
| **En la FM-1, la Macro 1 abre el filtro** en todo parche que arma Yantra (1-1-2027), porque el corte muchas veces ya va automatizado. Parte en cero. | `pruebas/shrub.py`, `pruebas/shrub_presets.py` |
| **Conversación de sintes** (2-1-2027): pocas notas y con aire; nunca dos golpes pegados ni la misma nota dos veces seguidas; delay siempre a 1/4 y ninguna repetición al lado de un golpe. El remate de la pregunta y el primer golpe de la respuesta no se pierden al mutar. | `pruebas/conversacion.py` |
| **Si no alcanza el tiempo para cambiar de FX, la máquina sigue con un solo sonido** (2-1-2027). Viene apagada. | `pruebas/conversacion.py` |

Oído y aceptado: el ácido de hoy le suena similar al antiguo (29-12-2026).
Por decidir de oído: Goa ciclo, psytrance octavas, marbles y la energía del bajo en las partes calmas (ver `ESTADO.md`, 0.301.1).
