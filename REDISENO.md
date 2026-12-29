# Yantra beta · rediseño del flujo y la UI

Punto de partida para seguir el trabajo en un chat nuevo. Conversado con el usuario el 28 de diciembre de 2026.

## Acordado
- Se rehacen el flujo y la UI en torno al Taller y la línea de tiempo. **Los motores no se rehacen** (secuencias, bajos, mezclas, transiciones, salida MIDI).
- Excepción (29-12-2026): el motor de beats se rehízo entero en 0.292.0. Regla que pidió el usuario: sumar un sonido enriquece, nunca les quita golpes a los demás. Ve el mismo problema en las secuencias de sinte (se recortan para dejar espacio): pendiente, después de que apruebe los beats de oído.
- Se trabaja en la rama de la beta, `develop/yantra-2` (canal «Beta · Yantra 2» del actualizador). `main` es la estable.
- La beta tiene **proyectos independientes**: todo vive en `~/.config/goa/beta/` (`goa/datos_beta.py`). Lo de la estable no se toca.
- La beta vieja (0.252.0, generador de temas de ChatGPT) quedó en `backup/beta-0.252.0`.
- La beta parte igual a `main` 0.280.0. Los arreglos de `main` se pasan con `git merge main`.
- Los proyectos que tiene son de prueba: no hace falta convertir formatos viejos.

## Aprobado: una pantalla
El mockup (`docs/mockup/una_pantalla.html`, se abre en el navegador) quedó aprobado el 28-12-2026 y se implementó en 0.282.0 en `/pantalla`.
1. **Arriba, el tema:** línea de tiempo a escala como en un DAW, con loop libre y las pistas (pedido el 28-12, 0.284.0); ordenar, duplicar, alargar; el cambio va entre escena y escena.
2. **Al centro, la escena abierta:** pistas (armonía, tónica y cambios subieron a la línea de tiempo en 0.285.0) con sus notas; la elegida se abre con sus tramos y su editor.
3. **Abajo, lo elegido:** pista, tramo, notas, bloque, cambio, escena o tema.

Reglas: un solo lugar para cada control; nada editado se pierde ni se pisa; todo lo que ocurre en el tiempo es un bloque (se arrastra, se estira y tiene su tarjeta «Largo»); ninguna función pierde rango.

## Cómo está hecho
- `goa/obra.py`: el modelo (`arreglo.obra`), su validación y `compilar(obra, arreglo, cfg)` → clips, regiones, partes, armonía, transiciones y mezcla. Las notas las hace `estudio.capturar`, en `calculo.mapear`, con memoria por receta (cambiar algo solo genera eso).
- Todo se genera en la tónica y escala de `obra.casa`; la armonía se aplica al sonar (contexto del clip). Por eso lo hecho a mano sobrevive a otra seed, octava o progresión. Lo hecho a mano se cuelga del paso (`ed["12"]`; `ed["12.c60"]` en la batería) y vive dentro de su tramo.
- La batería la compone la página (`controles.js` con `baterista.js`) y viaja en la receta (`r.golpes`).
- Voces por pista, silencio y cola (antes solo en los conectores del Taller) se calculan al compilar.
- `/api/obra` guarda y devuelve solo lo que cambió de lo que suena (sale de los eventos ya compilados: lo que ves es lo que toca). `obra.huella` detecta si el tema se cambió en el Estudio de siempre.

- `pantalla-mas.js`: lo que se sumó en 0.283.0 (tocar, perillas, librería, pinceles, armonizar, tarjetas, samples, pedal, delay, traer de otro tema, ajustes).
- El reloj: `goa/mensajero.py` (proceso aparte). Lo que toca va 12 pulsos adelante; `Estudio.pos_viva()` es lo que suena de verdad.
- El celular es solo player (`/vivo`; `/` lleva ahí). Componer es solo en el PC.

## Lo que sigue fuera de la pantalla
- Editar perilla por perilla una cadena del pedal Zoom: se elige aquí, se edita en la app de siempre (Ajustes → última pestaña).
- Conexiones, actualizar y respaldos se abren dentro de Ajustes, pero son todavía los de la app de siempre.
- Si usas un tema de la pantalla en el Taller, sus partes aparecen como clips de la línea, sin el estado del Taller.
- Ideas propuestas y no elegidas: «Mis cambios» y «Dónde se estanca».

## Auditoría de secuencias (hecha en 0.286.0)
- Densidad y Largo actúan en todos los estilos y sobre notas fijas, sin botarlas. Gemini con sus perillas a la vista.
- Los ajustes que cambian notas están en la pantalla, agrupados por función y solo en los estilos donde actúan.
- `python3 -m pruebas.secuencias` mueve cada control en cada estilo y avisa si no cambia nada. Correrla al agregar un ajuste o un estilo.
- Fuera a propósito: canon, complementar, arco, caída, separar, `octava_mano`, «abre el filtro» de los leads.

## Siguiente paso
Probar con las máquinas (nada de 0.282 ni 0.283 se ha escuchado en ellas): BETA.md. Después, decidir si `/pantalla` reemplaza al Estudio y al Taller, y si se retira la app del celular.

## La causa de los problemas de antes
La misma secuencia vive dos veces: el Taller guarda su receta (`arreglo.taller[escena]`: seed, octava, densidad) y la línea una copia de las notas (`arreglo.clips`, `arreglo.regiones`). `guardarEscena` en `goa/web/taller.js` las compara con `firmas`, `editadas` y `quitadas` para adivinar cuál manda. Cambiar solo la cara no lo arregla.

En la pantalla nueva: una sola secuencia, con lo editado a mano como capa encima de la receta (cambiar octava o densidad conserva los retoques), y al copiar elegir si es independiente o enlazada, visible en pantalla.

## Forma de trabajo
- Componer es solo en el Estudio (PC): toda función nueva tiene que estar ahí.
- Referencia de interfaz que ha pedido: el workflow de Ableton Live. Regla: ninguna función pierde rango ni libertad al rediseñar.
- Antes de subir a `main`, preguntar. Pruebas: `python3 -m pruebas.<nombre>`; la app sin MIDI: `python3 -m pruebas.app`.
- Pendiente aparte: el 28-12 creyó ver que la octava de la FM-1 movía también el Synth 1 de la Circuit; no se reprodujo y dijo que quizás fue un error suyo.
