# Yantra beta · rediseño del flujo y la UI

Punto de partida para seguir el trabajo en un chat nuevo. Conversado con el usuario el 28 de diciembre de 2026.

## Acordado
- Se rehacen el flujo y la UI en torno al Taller y la línea de tiempo. **Los motores no se rehacen** (secuencias, bajos, baterista, mezclas, transiciones, salida MIDI).
- Se trabaja en la rama de la beta, `develop/yantra-2` (canal «Beta · Yantra 2» del actualizador). `main` es la estable.
- La beta tiene **proyectos independientes**: todo vive en `~/.config/goa/beta/` (`goa/datos_beta.py`). Lo de la estable no se toca.
- La beta vieja (0.252.0, generador de temas de ChatGPT) quedó en `backup/beta-0.252.0`.
- La beta parte igual a `main` 0.280.0. Los arreglos de `main` se pasan con `git merge main`.
- Los proyectos que tiene son de prueba: no hace falta convertir formatos viejos.

## Aprobado: una pantalla
El mockup (`docs/mockup/una_pantalla.html`, se abre en el navegador) quedó aprobado el 28-12-2026 y se implementó en 0.282.0 en `/pantalla`.
1. **Arriba, el tema:** todas las escenas en fila; ordenar, duplicar, alargar; el cambio va entre escena y escena.
2. **Al centro, la escena abierta:** franja (armonía, tónica, cambios), pistas con sus notas; la elegida se abre con sus tramos y su editor.
3. **Abajo, lo elegido:** pista, tramo, notas, bloque, cambio, escena o tema.

Reglas: un solo lugar para cada control; nada editado se pierde ni se pisa; todo lo que ocurre en el tiempo es un bloque (se arrastra, se estira y tiene su tarjeta «Largo»); ninguna función pierde rango.

## Cómo está hecho
- `goa/obra.py`: el modelo (`arreglo.obra`), su validación y `compilar(obra, arreglo, cfg)` → clips, regiones, partes, armonía, transiciones y mezcla. Las notas las hace `estudio.capturar`, en `calculo.mapear`, con memoria por receta (cambiar algo solo genera eso).
- Todo se genera en la tónica y escala de `obra.casa`; la armonía se aplica al sonar (contexto del clip). Por eso lo hecho a mano sobrevive a otra seed, octava o progresión. Lo hecho a mano se cuelga del paso (`ed["12"]`; `ed["12.c60"]` en la batería) y vive dentro de su tramo.
- La batería la compone la página (`controles.js` con `baterista.js`) y viaja en la receta (`r.golpes`).
- Voces por pista, silencio y cola (antes solo en los conectores del Taller) se calculan al compilar.
- `/api/obra` guarda y devuelve solo lo que cambió de lo que suena (sale de los eventos ya compilados: lo que ves es lo que toca). `obra.huella` detecta si el tema se cambió en el Estudio de siempre.

## Falta traer a la pantalla (sigue en el Estudio y el Taller de siempre)
- Tocar un instrumento desde la MicroFreak y grabar perillas (y aprender perillas del nanoKONTROL2).
- Librería de beats y navegador de clips; subir samples y elegir papeles de un kit; golpes de FX sueltos.
- Un fin de frase distinto en un punto elegido; variaciones del motivo, armonizar y pinceles.
- Tarjetas por tramo dentro de un clip, afinar delay por NRPN completo, pedal Stomp, sample en reversa antes del uno.
- Si usas un tema de la pantalla en el Taller, sus partes aparecen como clips de la línea, sin el estado del Taller.

## Siguiente paso
Probarla con las máquinas (nada de 0.282.0 se ha escuchado en ellas) y traer lo que falta en el orden que diga el usuario. Después, decidir si reemplaza al Estudio.

## La causa de los problemas de antes
La misma secuencia vive dos veces: el Taller guarda su receta (`arreglo.taller[escena]`: seed, octava, densidad) y la línea una copia de las notas (`arreglo.clips`, `arreglo.regiones`). `guardarEscena` en `goa/web/taller.js` las compara con `firmas`, `editadas` y `quitadas` para adivinar cuál manda. Cambiar solo la cara no lo arregla.

En la pantalla nueva: una sola secuencia, con lo editado a mano como capa encima de la receta (cambiar octava o densidad conserva los retoques), y al copiar elegir si es independiente o enlazada, visible en pantalla.

## Forma de trabajo
- Componer es solo en el Estudio (PC): toda función nueva tiene que estar ahí.
- Referencia de interfaz que ha pedido: el workflow de Ableton Live. Regla: ninguna función pierde rango ni libertad al rediseñar.
- Antes de subir a `main`, preguntar. Pruebas: `python3 -m pruebas.<nombre>`; la app sin MIDI: `python3 -m pruebas.app`.
- Pendiente aparte: el 28-12 creyó ver que la octava de la FM-1 movía también el Synth 1 de la Circuit; no se reprodujo y dijo que quizás fue un error suyo.
