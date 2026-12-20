# Canales de actualización de Yantra (0.209.0)

- `main`: versión estable, predeterminada en la terminal.
- `develop/yantra-2`: desarrollo experimental, solo por elección explícita.
- `backup/pre-yantra-2`: respaldo fijo de la versión 0.207.0 (commit
  `3f3739781bc12b65873675e8ace9f9683f0ec1e6`). No mover ni borrar.

## Actualizar desde la aplicación (recomendado)

Desde cualquier versión anterior con el actualizador web, abre **Ajustes →
Actualización**, pulsa **Buscar actualización** e instala la nueva estable.
Después de reiniciar aparece el selector **Canal de actualización**. Elige
Estable, Beta o Respaldo original; revisa la versión disponible y confirma.
El cambio de rama sin cambio de código no requiere reiniciar. Si recuperas
la 0.207.0, el selector desaparece; puedes volver a main buscando una
actualización desde la app antigua.

No se necesita SSH ni instalar un comando nuevo para este flujo. El instalador
ligero descrito a continuación es opcional y solo para quienes quieren usar los
nuevos argumentos de `goa-update` en la terminal.

## Instalaciones existentes (terminal)

Primero, con el motor detenido o fuera de una sesión en vivo, ejecuta el
`goa-update` antiguo para recibir la actualización estable. Después, desde la
carpeta del repositorio instalado, ejecuta **sin sudo**:

    bash install-updater.sh
    goa-update --estado

Este segundo paso es necesario una sola vez para migrar el comando instalado
en /usr/local/bin. No instala dependencias ni modifica la configuración, las
bibliotecas o las canciones. El actualizador queda fuera del checkout para
poder salir del respaldo aun cuando ese código antiguo no tenga los nuevos
comandos. Si una futura versión modifica el propio actualizador, vuelve a
ejecutar el instalador ligero.

## Uso

    goa-update              # main (estable)
    goa-update --estable    # volver a main desde cualquier canal
    goa-update --beta       # entrar o actualizar la rama experimental
    goa-update --anterior   # último despliegue; HEAD^ si no hay historial nuevo
    goa-update --respaldo   # regresar al punto de partida 0.207.0
    goa-update --estado     # versión y canal sin descargar ni reiniciar

La app existente actualiza la rama activa (beta si se seleccionó desde la
terminal); en una versión histórica desconectada de una rama ofrece main.
El CLI sin opción vuelve a main, incluso si estabas en beta.
El código candidato se prueba en un worktree aislado con el config
actual; si falla, no se activa. No se sobrescriben cambios locales
en archivos rastreados ni se aceptan ramas locales divergentes.
El historial del último despliegue se guarda en Git. Si todo pasa, el
servicio se reinicia y se usa la marca de rescate existente de Yantra.
No actualizar durante una actuación ni ejecutar otras operaciones Git a la vez.

El respaldo en GitHub protege el **código**, no el contenido de
~/.config/goa (configuración, canciones, biblioteca, muestras, etc.).
Antes de experimentar, conserva una copia de esa carpeta y, si es posible,
una imagen de la tarjeta SD. La restauración del código no restaura esos datos.
Si la nueva versión modifica el formato de datos hará falta probar la
compatibilidad y diseñar una migración reversible antes de publicar.

## Pruebas

    python3 -m unittest -v pruebas.actualizador_canales

Git local y clones de una sola rama. Sin reiniciar un servicio real.

El selector web se comprueba además con:

    python3 -m unittest -v pruebas.actualizador_web
    node pruebas/actualizador_web.js

Pruebas HTTP con el servidor de Yantra y Git local, y prueba JavaScript del
selector con DOM/API simulados.
