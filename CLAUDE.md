# Rutina de trabajo en Yantra

El usuario trabaja de oído y ya aprobó cómo suenan muchas cosas. El riesgo principal es cambiar algo que no pidió.
Responder en español, corto y sin tecnicismos.

## Antes de tocar código
1. Leer `REGLAS.md` (lo decidido) y el comienzo de `ESTADO.md` (lo último).
2. Decir en una frase qué debe cambiar y qué no.

## Al cambiar
3. Un pedido, un cambio. Si aparece otra falla, anotarla y avisar; no arreglarla de paso si cambia el sonido.
4. **No cambiar un valor de fábrica ni el sonido de un estilo para mejorar una medición.** «Más variado» o «más completo» no es mejor hasta que él lo escuche: mandar un antes y después y esperar.
5. Lo que se reemplaza queda como opción, si alguien pudo haberlo usado.
6. Si una prueba falla, primero preguntarse si el cambio está mal. Cambiar la prueba solo si contradice `REGLAS.md`, y decirlo.

## Antes de subir
7. `python3 herramientas/antes_de_subir.py --espera "lo que debía cambiar"`: toca todos los estilos contra la última beta y corre las pruebas. **Si cambió algo que no se pidió, no se sube.**
8. `herramientas/comparar.py --audio carpeta` hace los MP3 de lo que cambió. Mandarlos cuando el sonido cambie.
9. Subir la versión en `goa/__init__.py`, anotar en `ESTADO.md` (arriba) y en `BETA.md` lo que conviene escuchar. Solo a `develop/yantra-2`.

## Después
10. Si el usuario decide algo de oído, escribirlo en `REGLAS.md` con la prueba que lo cuida.
11. Contar qué cambia en los temas ya hechos y qué no se probó. Nada está probado en sus máquinas hasta que él lo diga.
