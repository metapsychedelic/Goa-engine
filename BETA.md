# Beta de Yantra Estudio y Yantra Vivo: qué probar

Versión 0.186. Todo está probado con el reloj simulado; esta lista es para probarlo con las máquinas.
Anota lo que falle (qué hiciste, qué esperabas, qué pasó) y seguimos ajustando.

## Conversación en una pista Drum (0.319)

- [ ] Cargar el set en los 16 pads de una pista Drum de la MC-101, en la tonalidad del tema. «Conversación» → «Dónde suena» → «Todo en una pista Drum», con el canal de esa pista.
- [ ] ¿Cada personaje sale en sus pads (Habla 1-4, Líquido 5-8, Cristal 9-12, Gesto 13-16)? Si no, mover «Nota del pad 1».
- [ ] ¿Suenan enteros los largos (derrite, garganta)? ¿Las repeticiones bajan de volumen?
- [ ] ¿Qué sonidos se quedan y cuáles se cambian?

## Conversación de sintes (0.318)

- [ ] Elegir una escena → «Conversación» → «Apagada» para prenderla. Abajo, revisar en qué suena cada uno: MicroFreak, FM-1 y los dos canales de la MC-101.
- [ ] Tocar con bombo y bajo: ¿se siente conversada? ¿Alguna repetición se pega a un golpe?
- [ ] Dejarla 2 minutos mutando cada 1 vuelta: ¿cambia sin perder la frase? ¿Se corta o se atrasa algo del tema?
- [ ] «Muta ya», «Congelar», «Volver» y «Quedarme con esta».
- [ ] MicroFreak con 3 o 4 FX en su bolsa: ¿se oye algún clic o cola cortada al cambiar? Lo mismo en la FM-1.
- [ ] Repeticiones: ¿bajan parejo en las cuatro? En la MC-101 depende de cuánto responda el sonido a la fuerza.
- [ ] Al salir de la escena, ¿vuelve el sonido de cada pista?

## Bajo: alturas y entrada (0.317)

- [ ] Bajo → Idea → Alturas → «Hasta dónde sube»: pasar de «Como el estilo» a 4.ª, ♭3 y ♭2 con «Movimiento» alto. ¿Cuál se queda?
- [ ] Un Goa 90 → Ritmo → «Entra»: «Después del bombo». ¿Se oyen las tres notas, corridas un espacio? ¿Respira mejor con el bombo? ¿Debería venir así de fábrica?

## La FM-1 en «Una pantalla» (0.316)

- [ ] Elegir la secuencia que suena en la FM-1 → página «FM-1». La primera vez, abajo: «Elegir mi banco» (`jaraluca5`).
- [ ] Con el tema sonando, recorrer los presets con ‹ ›. ¿Cambian al tiro? ¿Se corta o salta algo?
- [ ] «Abrir filtro»: ¿abre parejo?
- [ ] Dos escenas con parches distintos: ¿el cambio llega justo en el uno?
- [ ] Una curva de corte o de Macro 1 encima de un preset: ¿manda la curva?

## Presets de la FM-1 y macro del filtro (0.315)

- [ ] `goa-ports --fm1`, pasar los cuatro sonidos, y `p`: librería. Enter pasa al siguiente, 1 a 7 cambia de tipo, `g` guarda. ¿Cuáles se quedan? ¿Cuáles sobran?
- [ ] `f` en varios: ¿la Macro 1 abre el filtro lo justo? ¿Muy cerrado sin ella?
- [ ] ¿Alguno suena mucho más fuerte o más bajo que los demás?

## FM-1 con Shrub, desde cero (0.314.1)

- [ ] Si la FM-1 tiene tablas tuyas, la primera vez con `--tablas` (tu banco o su código). ¿El sonido 3 es una voz de coro? Si no, el banco cargado es otro.
- [ ] `goa-ports --fm1` (en la consola de la Raspberry, con Yantra detenido o sin tocar). ¿Los cuatro sonidos de prueba calzan con lo que dice?
- [ ] Al azar: 1 lead, 2 psicodélico, 3 morph, 4 ácido, 5 percusión, 6 rise, 7 FX. Con `g` se guardan los buenos.
- [ ] Con un preset base que tenga los efectos puestos (`--base 128`): ¿suenan delay y reverb?

## Parches de sintes clásicos en la MicroFreak (0.313)

- [ ] Página MicroFreak → Lead melódico → Librería: «303 diente», «SH-101 lead goa», «Virus lead full-on», «JP-8000 supersaw». ¿Se parecen? ¿Cuál se queda?
- [ ] Lo mismo en psicodélico, morph, ácido y percusión; los FX y el rise, en el botón MF.
- [ ] Ahora todos los parches van con su volumen al máximo. ¿Suena más fuerte? ¿Distorsiona alguno?
- [ ] Anota los que suenen muy fuertes, muy apagados o desafinados.
- [ ] Guarda uno en la MicroFreak (Save) y tócalo sin Yantra: ¿suena igual?

## Bloques y dos secuencias por máquina (0.312)

- [ ] Una secuencia → fila «Bloques»: ✂ y toca a la mitad; borra el primer trozo con Supr. ¿Entra a mitad de escena?
- [ ] Arrastra un trozo, tira de sus bordes, cópialo con Ctrl. Con Shift va de a un paso.
- [ ] Lo mismo en la línea de tiempo de arriba (tecla F: en grande).
- [ ] «+2.ª» en la secuencia del FM-1: ponle otro patch. ¿Cambia el sonido a tiempo en cada turno, también al volver?
- [ ] ¿Se corta bien la cola de la primera cuando entra la segunda?

## Samples de la MicroFreak y flautas (0.311)

- [ ] Página MicroFreak → «Mis samples» → elige «1 · Canto agudo», después «12 · Bansuri» y «22 · Tambor de agua». ¿Suena el que dice? (Si está corrido, anotar cuál sonó.)
- [ ] «Otro sonido» en lead, morph, ácido, percusión y en el botón MF: ¿cuáles sirven?
- [ ] Librería → de fábrica: Flauta de nubes, Canto en la nube, Canto picado, Coro que se junta.
- [ ] Secuencia → estilo Flauta, las cinco maneras. ¿Cuál se queda? ¿Muchos o pocos adornos?
- [ ] Deslices: necesitan glide en el sinte.

## MicroFreak y cambios de escena (0.310)

- [ ] MicroFreak por USB a la Raspberry. Secuencia → Sonido → «Suena en la MicroFreak» → página MicroFreak → Lead psicodélico → «Cargar en el sinte». ¿Cambia el sonido?
- [ ] «Otro sonido» varias veces: ¿se oye distinto y la secuencia queda igual?
- [ ] Percusión: ¿calza con el beat?
- [ ] Botón MF: un rise de 4 y uno de 8 compases. ¿Termina justo en el cambio y vuelve el lead?
- [ ] Mezcla → Evolución: «Solo antes», «Cruza» y «Después».
- [ ] Con todo sonando, ¿bombo y bajo siguen firmes?

## TD-3 y Ácido TD-3 (0.308 y 0.309)

- [ ] **0.309.0:** Una pantalla → la secuencia → Sonido → Máquina: TD-3. ¿Aparece la tarjeta? «Dejarla lista» y «Probar».
- [ ] Ácido TD-3 → Parte de «Una línea al estilo MarOS», con «Saltos de octava» en 0, 30 y 100 %.
- [ ] Rolling o Arp en la TD-3, con «Notas cortas» prendido y apagado: ¿cuál golpea mejor?
- [ ] **0.308.1:** Ácido TD-3 en «Recto» contra «Con aire»: ¿ahora empuja? ¿Se oyen los slides y los acentos? ¿Falta o sobra alguno?
- [ ] En la TD-3: perilla ACCENT sobre la mitad, ENV MOD sobre la mitad y DECAY corto. Con ACCENT abajo los acentos no se oyen.
- [ ] Conecta la TD-3 por USB. Ajustes → Conexión MIDI → Behringer TD-3: préndela, «Dejarla lista» y «Probar». ¿Se oye el slide de octava y dos acentos?
- [ ] ¿Mete ruido por USB? Si mete, se puede pasar al cable del dongle.
- [ ] Una secuencia con salida TD-3 y estilo Ácido TD-3: ¿los slides enganchan? ¿Va pegada al bombo?
- [ ] Madres: «Pocos acentos», «Martillo» y «Atada» en 0 %, y después subiendo «Cuánto cambia».
- [ ] Locura en 10, 50 y 90 %: ¿la baja hipnotiza o aburre?
- [ ] Un tema en menor o Hijaz: ¿calza mejor «La del tema» o «Tal como se escribió»?
- [ ] Rolling o arpegio a la TD-3: ¿atacan parejo?

## Pareja (0.306.0)

- [ ] Secuencia B → Pareja → «Va con» Secuencia A → Buscar, y ▶ con la escena sonando: ¿alguna calza perfecto?
- [ ] Responde: ¿habla mucho o poco? Prueba «Contesta desde» y «Imita su ritmo».
- [ ] Encaja con un arp: ¿queda muy cortado? Prueba «Se pisan».
- [ ] ¿Cuánto tarda «Buscar» en la Raspberry?
- [ ] Armonía → Gira en la 6.ª, la 4.ª y la 3.ª: ¿suena afinado con el bajo y los pads? ¿Cuál gusta más?
- [ ] «La elige la seed» y Buscar: ¿alguna escala suena mal? (anotar cuál)

## El reloj de la cadena (0.305.1)

- [ ] El BPM de Yantra, mientras editas y suena: ¿queda igual al de la MC-101? (0.305.2)
- [ ] Con todo tocando, mira el BPM en la MC-101 un par de minutos: ¿se queda quieto?
- [ ] Cambia el tempo en la máquina maestra mientras suena: ¿las demás lo siguen bien?

## El molde de la batería (0.305.0)

- [ ] Batería → Molde → Partir de «Clásico»: ¿suena tal cual lo que se ve?
- [ ] Prende las capas de a una: ¿los acentos y los ghosts se sienten naturales en la Circuit? ¿Muy fuertes o muy suaves?
- [ ] Ghosts al 40 % de fuerza: ¿se oyen suaves y por debajo de la caja? ¿Mejor en la caja o el rim de la MC-101?
- [ ] Batería → Máquinas → Tu MC-101: ▶ y ‹ › en Shaker hasta oír el shaker. ¿Los demás pads son los que dicen?
- [ ] «MC-101 encima» con rim, shaker y ride: ¿acompaña o ensucia?
- [ ] 16 y 32 compases: ¿cambia lo suficiente sin perder el molde?

## Densidad que solo saca notas (0.304.0)

- [ ] Bajo y secuencia al 80, 70 y 50 %: ¿se sienten más livianos sin que aparezca un ritmo de cortes?
- [ ] Bajar la densidad a lo largo de una escena: ¿se vacía de a poco?
## Beats de las familias sin remates (0.303.0)

- [ ] Batería → Librería: ¿queda algún beat con adornos propios?
- [ ] Un beat puro con los remates y fills de Yantra encima: ¿se sigue pisando algo?

## Sin silencios de medio compás (0.302.0)

- [ ] Todos los bajos, de fábrica: ¿alguno sigue cortándose entre medio?
- [ ] Una secuencia con densidad en 70 %: ¿respira o todavía se siente cortada?
- [ ] Mantra y pulsos completos: ¿así van bien?

## El arpegio de tres (0.301.0)

- [ ] Secuencia → Arp: pasa varias seeds. ¿Todas suenan a arpegio? ¿Alguna nota de color sobra?
- [ ] «El arpegio» en Variado: ¿lo sigues usando o se puede sacar?
- [ ] Con «Muta las notas»: ¿gusta que cambie una nota en todo el ciclo?

## Lo que cambia con el tiempo y los filtros (0.300.0)

- [ ] Secuencia → Frase → Muta las notas al 30 %, con patrón de 4 u 8: ¿se siente que avanza sin perder la idea?
- [ ] Un patrón de 2 o 4 con «Vida de la frase» al 50 %: ¿gusta que ya no se repita igual, o prefieres 0 % de fábrica?
- [ ] Lead 90s y Lead Psy: ¿se oye abrir el filtro en tu sinte? ¿El rango (46 a 127) le queda bien a tu patch?
- [ ] Bajo → Idea → Filtro automático: Se abre / Ola, 16 y 32 compases. ¿Ayuda «Golpe en cada nota» o ensucia?
- [ ] Al salir de una escena con filtro, ¿el sinte queda bien en la siguiente?

## Recorridos de tónica probados (0.297.0)

- [ ] Bloque de Tónica → Recorridos que calzan: pásalos con ‹ › mientras suena. ¿Cuáles sirven y cuáles sobran?
- [ ] Los de «otra escala» (Velo, Mismo cielo, Travesía): ¿se nota el cambio de color sin que salte?
- [ ] Los «Oscuro y misterioso» que descienden: ¿se siente la bajada hasta casa? ¿El patch del bajo aguanta la octava grave?
- [ ] Los «Oscuro por color»: ¿los que pasan por locrio (Niebla, Catacumba, Penumbra) suenan oscuros o desafinados?
- [ ] «Tónica por tónica»: arma uno tuyo con nota y escala.
- [ ] ¿El acorde puente de los de 8 compases ayuda o estorba?
- [ ] Los «Con filo»: ¿sirven para tensión o chocan demasiado?

## Armonía: tónica, viaje y progresiones (0.296.0)

- [ ] Pon un bloque de Tónica nuevo (F# E B E, cada 4 u 8). ¿Se siente como cambiar la nota del tema? ¿Y el compás puente antes de cada cambio?
- [ ] El mismo recorrido con «Bajo y pads; las secuencias quedan»: ¿cuál prefieres para un break?
- [ ] Armonía → Viaje → Misterioso contracanto, con dos secuencias. ¿Se oye que cada una hace su camino?
- [ ] «🎲 Otras voces» varias veces: ¿alguna combinación choca?
- [ ] Una progresión con «Apoyadas» prendido y apagado: ¿conduce mejor al acorde que viene?

## Remate y resolución de las secuencias, adornos (0.295.0)

- [ ] Secuencia → Idea → Remate y resolución: «Va cambiando» con «Pregunta y respuesta». ¿Se oye que una frase queda abierta y la siguiente resuelve?
- [ ] Prueba cada figura con tu patch: ¿cuáles sirven y cuáles sobran?
- [ ] Notas → Adornos de raga en Hijaz, moviendo «Cuánto adorna»: ¿sigue en el mismo tono?
- [ ] Notas → Su propia escala en Hijaz, con el bajo y el pad sonando: ¿calza o choca?
- [ ] Frase → Fin de frase → Adornos y Trino: ¿la gracia se oye como adorno y no como nota atrasada?

## Módulo del bajo y remates (0.294.0)

- [ ] Bajo → Idea: ¿se oye el remate al final de cada frase y justo antes del cambio de escena?
- [ ] Sube «Variación» en Remates del bajo: ¿los cierres del dibujo cambian y suenan distintos entre sí?
- [ ] Mueve «Notas que suben» y «Ciclo de alturas»: ¿lo que ves coincide con lo que suena?
- [ ] Zenonesque con Nota larga y «Cuánto cae» en 12: ¿cae una octava? Si no, ajusta «Pitch bend del sinte».
- [ ] Portamento con «Ligadas» arriba: ¿desliza en la MC-101 (en mono/legato)?

## Motor de beats nuevo (0.293.0)

- [ ] Batería → Principal: con el hat llano de la Circuit sonando, prende el hat de la MC-101. ¿Se suma sin quitarle nada?
- [ ] Sube y baja la densidad de cada sonido. ¿En qué punto deja de aportar?
- [ ] El volumen de cada sonido de la MC-101: ¿el 909 responde parejo a la fuerza?
- [ ] La misma seed con bajo rolling, offbeat y zenon: ¿el beat calza con cada uno?
- [ ] Cambia el bajo y pulsa «Ajustar al bajo»: ¿se oye mejor el encaje?
- [ ] El mismo bajo con Rolling, Tribal, Hipnótico, Minimal y Forest: ¿se oyen como grooves distintos?
- [ ] Diez seeds seguidas en tus estilos: ¿cuáles suenan parecidas?

## Librería por familias (0.291.0)

- [ ] Batería → Librería: recorre una familia con ◀ ▶ y la escena sonando. ¿Cuáles descartarías?
- [ ] Mira «Pide en la Circuit»: pon shaker en Drum 3 para B y G; ride en Drum 4 para F y pandereta para H.
- [ ] MC-101: en el kit 909 cambia el cencerro por «Shaker 1» y prueba un clímax de E o H.
- [ ] Un clímax con «Prender ride»: ¿la MC-101 suma o molesta?
- [ ] Con un beat puesto, prueba fills cortos, de corte y largos. ¿El redoble suena claro en la Circuit?
- [ ] Una entrada después de un fill: ¿el crash cae en el uno? (Prende el crash; vuelve cada vez que se repite el patrón.)

## Todo lo demás (0.290.0)

- [ ] MicroFreak y MC-101 por el dongle: en Sonido → «Qué es» elige la máquina y mueve el filtro.
- [ ] Una transición de cada tipo: ¿suena el crash de la MC-101 en el uno? Si es otro sonido, corrige la nota en Batería → Máquinas.
- [ ] Rise largo y Respiro: ¿qué suena en «FX 1»? Elige otro o apágalo.
- [ ] Mueve Nivel y Sidechain varias veces seguidas.
- [ ] Escena → Relación: préndela y mueve «Busca los huecos».

## Armonía entera (0.289.0)

- [ ] Abre un tema tuyo con pads: ¿el pad suena bien con el acorde que dice su bloque? Antes no lo tomaba.
- [ ] Pon acordes a mano («Acorde por acorde»): el pad, el bajo y las secuencias tienen que ir juntos.
- [ ] Un bloque de Armonía largo que cruce dos escenas: la progresión sigue de corrido.
- [ ] Un viaje de la lista, y Tema → Armonía.

## Acordes hacia arriba (0.288.0)

- [ ] «Batalla» con una Tónica encima: aprieta «Que suenen los dos» y compara.
- [ ] Un bloque de Armonía con «Batalla»: compara Secuencias «Al más cercano» y «Saltan hacia arriba». ¿Cuál es la que recordabas?

## Tramos y tónica (0.287.0)

- [ ] Repartir → «Otra seed y estilo», y en Toque → «Largo · N tramos» para igualarlos. Después mueve Largo.
- [ ] Abre tus bloques de Tónica: si sale «Ojo», aprieta Corregir y compara de oído.

## Secuencias ordenadas (0.286.0)

- [ ] Secuencia → Ritmo y Toque: mueve Densidad y Largo en varios estilos, en Gemini y en un tema traído. ¿Se oye el cambio sin perder las notas?
- [ ] Gemini → Idea: mueve sus perillas (Aire y Respiro, etc.). «Las decide: La seed» las devuelve. «Locura psy» está en Lead 90s y Lead Psy → Idea → Ritmo.
- [ ] Bajo → Ritmo: «Conversa con el lead» con una secuencia sonando.
- [ ] Recorre las páginas de tus estilos: ¿algún ajuste está donde no lo buscarías?

## Reloj, celular y lo nuevo de la pantalla (0.283.0)

- [ ] Actualiza desde la app (Ajustes → canal Beta) o con `goa-update --beta`, y después corre `install.sh` una vez en la Raspberry (le da prioridad al reloj).
- [ ] Pantalla → Ajustes → Tiempos: con la Circuit en Play, anota el temblor y si hay pulsos tarde. Guarda y cambia seeds un rato: ¿sube?
- [ ] Un compás en loop con dos máquinas golpeando juntas: mueve el ajuste hasta oír un solo golpe. Repite con cada máquina.
- [ ] Celular: goa.local:8080 abre el player. Toca un proyecto, arma el setlist, pasa al siguiente.
- [ ] Arriba, bajo los números: arrastra para poner un loop entre dos escenas; tira de sus bordes; córrelo.
- [ ] Dibuja una armonía arriba, llévala a otra escena, y arrastra una transición de un cambio a otro. F para verlo en grande.
- [ ] Secuencia → Escribir: prende las teclas de la MicroFreak y graba 4 compases. Cambia el estilo después.
- [ ] Modulación → Grabar perillas: mueve el filtro de cada máquina. ¿Quedó la curva? Aprende una del nanoKONTROL2.
- [ ] Batería → Librería: ▶ para recorrer beats con la escena sonando; un fill al final.
- [ ] Pedal Zoom: un patch distinto en dos escenas. ¿Cambia a tiempo?

## Una pantalla (0.282.0): lo primero que probar

- [ ] goa.local:8080/pantalla → Empezar un tema. Elige una pista, «Crear con una seed», ▶ Tocar y Play en la Circuit.
- [ ] Con la escena sonando: «Otra seed» (G), densidad y largo. ¿Entra sin cortes? ¿Cuánto se demora en la Raspberry?
- [ ] Dibuja una nota (queda ámbar) y cambia la seed: tiene que seguir ahí.
- [ ] Tramos: arrastra en la fila verde, o Repartir → «Otra seed y estilo cada 1 compás».
- [ ] Escena → Dividir y seedear; Versiones A/B; Crear hija.
- [ ] Un patch y un filtro distintos en un tramo: ¿cambia justo en el uno de la máquina?
- [ ] Entre dos escenas: Rise largo, silencio de 1 tiempo con eco, «Escuchar la vuelta» y «Recorrer los cambios».
- [ ] Trae un tema tuyo (Abrir y guardar → Volver a traer): ¿suena igual que antes?

## 0. Antes

- [ ] En la Pi: `goa-update` y después `install.sh` otra vez (instala numpy, aplay y, si se puede, circuit-tracks-tools).
- [ ] En el PC: `python subir_libreria_beats.py` (sube la librería de beats y los nombres de tu pack).
- [ ] En la Circuit, para el Estudio: un proyecto con los **patrones de batería vacíos** y el envío de CC por MIDI prendido.
- [ ] Abre goa.local:8080/estudio en el PC y prende **Modo Estudio**; dale Play en la maestra.

## 1. Tema desde cero, estructura y armonía

- [ ] Temas → Tema nuevo (con una plantilla). Cambia el largo de una parte y fíjate que todo se corre.
- [ ] Armonía: un bloque «viaje» y un cambio de tono (+1) en otra parte; Proponer progresiones (G) y Enter.
- [ ] Genera (G) en un tramo de una secuencia y del bajo: ← → para escuchar, Enter para dejarla.

## 2. Baterías

- [ ] Pista de batería → Generar → kit: elige el pack, prueba cada Drum con ▶ y corrige los papeles.
- [ ] Cambia el sample de una Drum con la Circuit sonando: tiene que cambiar al tiro.
- [ ] Librería: filtra beats, marca 4 compases, G, recorre con ← →, Enter. Un fill al final de una parte.
- [ ] Notas: edita pasos y guarda un beat tuyo en la librería.

## 3. Patches, automatización y MIDI learn

- [ ] Pon un cambio de patch en una parte (pestaña A) y escucha que cambie ahí.
- [ ] Rampa de filtro en un tramo y pincel de curva.
- [ ] ● Grabar (Touch), Play, mueve el filtro de la MC-101, la FM-1 y la Circuit: ¿quedó la curva? (el monitor MIDI dice qué manda cada una).
- [ ] Aprender perilla con el nanoKONTROL2 para una máquina que no mande CC.

## 4. Samples por el DAC

- [ ] Pista de samples: sube 2-3 .wav, ▶ en la Raspberry, «En el punto» un FX, Rise de redoble al final de una parte.
- [ ] Ajusta el **Adelanto** hasta que caigan justo con la Circuit. Prueba izquierda → Input 1 y derecha → Input 2.

## 5. Explorador de mutaciones

- [ ] Una seed madre de 1 compás → Explorador (E) → Largo 8 → muta compases desde la madre y desde el anterior.
- [ ] Transpone una célula arrastrando; reordena dos; pincel contorno y densidad; Otra seed.
- [ ] Último compás = remate antes del cambio de escena; mira el fill y el bombo de referencia.

## 6. Enviar y tocar en vivo

- [ ] Temas → proyecto de la Circuit del tema (Cargar ya) y escena de la MC-101; chequeo; Exportar a Yantra Vivo.
- [ ] Descargar .ncs y cargarlo con Components en ese número de proyecto.
- [ ] Exporta 2 temas, abre goa.local:8080/vivo en el celular, arma el setlist con un puente (pads + FM-1).
- [ ] Prende el vivo, salta de parte, mute, Siguiente: ¿el puente se sostiene y la Circuit cambia de proyecto sin corte?
- [ ] Pánico.

## Fuera de esta beta (pendiente)

- Piano roll y step sequencer avanzados como tipos de clip, herramienta de arpegios.
- En el vivo: filtro, octava y «Otra» por pista; wifi propio (se configura en el sistema).
- Nombres de patches de sintes de la Circuit leídos del pack.
