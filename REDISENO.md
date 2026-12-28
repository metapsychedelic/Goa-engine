# Yantra beta · rediseño del flujo y la UI

Punto de partida para seguir el trabajo en un chat nuevo. Conversado con el usuario el 28 de diciembre de 2026.

## Acordado
- Se rehacen el flujo y la UI en torno al Taller y la línea de tiempo. **Los motores no se rehacen** (secuencias, bajos, baterista, mezclas, transiciones, salida MIDI).
- Se trabaja en la rama de la beta, `develop/yantra-2` (canal «Beta · Yantra 2» del actualizador). `main` es la estable.
- La beta tiene **proyectos independientes**: todo vive en `~/.config/goa/beta/` (`goa/datos_beta.py`). Lo de la estable no se toca.
- La beta vieja (0.252.0, generador de temas de ChatGPT) quedó en `backup/beta-0.252.0`.
- La beta parte igual a `main` 0.280.0. Los arreglos de `main` se pasan con `git merge main`.
- Los proyectos que tiene son de prueba: no hace falta convertir formatos viejos.

## Propuesto (el usuario todavía no lo aprueba: primero va el mockup)
Una pantalla, tres zonas:
1. **Arriba, el tema:** todas las escenas en fila; ordenar, duplicar, alargar; la transición va entre escena y escena.
2. **Al centro, la escena abierta:** sus pistas con las notas a la vista (Taller y línea en el mismo lugar).
3. **Abajo, la pista elegida:** seed, estilo, densidad, octava, patch, efectos y pasos, siempre en el mismo orden.

Flujo: armar la escena fuerte probando seeds mientras suena → criar las demás con más o menos energía → ordenarlas y poner transiciones → afinar a mano sin salir de la pantalla.

Reglas: un solo lugar para cada control; se ve siempre máquina, canal y escena; nada editado se pierde ni se pisa; lo más usado a mano y lo demás plegado, sin quitar funciones ni rangos.

## La causa de los problemas de hoy
La misma secuencia vive dos veces: el Taller guarda su receta (`arreglo.taller[escena]`: seed, octava, densidad) y la línea una copia de las notas (`arreglo.clips`, `arreglo.regiones`). `guardarEscena` en `goa/web/taller.js` las compara con `firmas`, `editadas` y `quitadas` para adivinar cuál manda. Cambiar solo la cara no lo arregla.

Dirección propuesta: una sola secuencia, con lo editado a mano como capa encima de la receta (cambiar octava o densidad conserva los retoques), y al copiar elegir si es independiente o enlazada, visible en pantalla.

## Siguiente paso
1. Preguntar qué dos o tres cosas entre Taller y línea le han molestado más.
2. Mockup que se pueda tocar, sin programar en Yantra.
3. Con el mockup aprobado, construir por etapas en esta rama.

## Forma de trabajo
- Componer es solo en el Estudio (PC): toda función nueva tiene que estar ahí.
- Referencia de interfaz que ha pedido: el workflow de Ableton Live. Regla: ninguna función pierde rango ni libertad al rediseñar.
- Antes de subir a `main`, preguntar. Pruebas: `python3 -m pruebas.<nombre>`; la app sin MIDI: `python3 -m pruebas.app`.
- Pendiente aparte: el 28-12 creyó ver que la octava de la FM-1 movía también el Synth 1 de la Circuit; no se reprodujo y dijo que quizás fue un error suyo.
