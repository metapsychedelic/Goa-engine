# Reglas de composición del dado del tema (Yantra 2)

Lo acordado para que un tema armado por Yantra suene como los ejemplos de audio que le gustaron
(`tema16`, «todas las voces», Goa, ácido, hipnótico, chillgressive). Estas reglas se aplican en
`goa/arcos.py`, que reparte la Formación por las partes del tema. Si una regla cambia, se cambia
aquí primero. Ningún cambio quita funciones manuales: todo se puede retocar después a mano.

## La base

- **La Circuit es la base fija** (batería y escenas de la plantilla). Yantra se acomoda a la
  **Estructura** que exporta el editor de templates: mismas partes, mismos largos y el tipo de cada
  parte (intro, intro con bombo, groove, build, break, rise, clímax, bajada, outro).
- **Forma psy**: break sin bombo → **rise** → clímax. Después del clímax viene una **bajada** y
  luego **otro arco distinto** para la parte final. Un tema de 16 partes tiene dos arcos.
- La batería marca los cambios: fill al final de cada parte (en la Circuit) y apoyos del kit de la
  MC-101 al entrar (crash, impacto, crash al revés, redoble), apagados por defecto.

## Las voces y su trabajo

En la app («Voces del tema») los roles se llaman: Melodía = lead, Respuesta = contrapunto,
Motor = pulso, Gancho = gancho del clímax, Adorno = adorno, Canto = melodía de notas largas.

| Voz (rol)      | Qué hace                                                                          | Registro          |
|----------------|-----------------------------------------------------------------------------------|-------------------|
| Lead           | motor punzante metido en el beat: notas cortas, algunas largas, ráfagas cortas     | arriba (octava 1) |
| Pulso / motor 2| pocas notas, **solo donde el lead calla** y fuera de los tiempos fuertes (hocket)  | medio (octava 0)  |
| Contrapunto    | responde a la frase del lead **en sus huecos** (pregunta y respuesta)             | medio (octava 0)  |
| Adorno         | pocas notas arriba, en los huecos                                                 | alto (octava 2)   |
| Canto          | melodía de notas largas, cantada, sobre el riff (solo si se elige a mano): ¼ de tiempo, notas de una negra o más, frase de 4 compases; entra en el build, canta sola en el break, sigue en rise y clímax | arriba |
| Gancho del clímax | otra secuencia protagonista: asoma en el rise y suena en el clímax            | arriba (lead + 1) |
| Diálogo        | la frase de pregunta y respuesta (AAAB) sola: break y bajada                      | —                 |
| Bajo           | conduce el viaje; entra con el bombo                                               | abajo             |
| Pads           | colchón; no cambian con la evolución                                              | —                 |

- **Un sinte por voz**: dos motores nunca tocan a la vez por el mismo sinte y canal (se cortan y se
  pisan). El Diálogo toca por los sintes de las secuencias A y B, así que suena donde ellas callan.
- **Registros separados**: dos voces melódicas no comparten octava; el bajo va solo abajo.
- **Pocas líneas melódicas a la vez** (sin contar bajo, pads ni el pulso):
  intro 1 · intro con bombo 1 · groove 2 · build 3 · break 1 · rise 3 · clímax 4 · bajada 2 · outro 1.
- **Espacio**: fuera del clímax el lead deja huecos (densidad por tipo de parte) para que el resto
  responda; cada voz calla donde ya atacó otra (`complementa` con varias voces separadas por comas; el gancho del clímax cede solo en parte para reforzar al lead).

## La armonía se mueve

Antes todo el tema quedaba en una sola progresión (i–♭II cada 16 compases): cada parte sobre un
solo acorde, y por eso todo sonaba parecido. Como en los ejemplos, cada parte tiene su recorrido
y el acorde cambia cada 4 compases (cada 8 en intro, break y outro):

- groove y build: progresiones que se mueven (i–♭II–♭VII–i, i–♭III–♭II–i, i–iv–♭II–i…);
- clímax: las fuertes (andaluza, i–♭VI–♭VII, i–♭VII–♭VI–♭VII…);
- rise: las que suben (i–♭II–♭III–♭II, iv–♭VII–i–♭VII…);
- intro, intro con bombo, break, bajada y outro: sobre la raíz (pedales);
- sin repetir las de las 3 partes anteriores. El bajo y los sintes siguen la armonía.

## Las voces entran de a poco y salen

- **Intro**: solo el lead, con muy pocas notas, y los pads.
- **Intro con bombo → groove → build**: entra **una voz por parte**, en el orden del carácter
  (según el carácter: lead primero, después contrapunto, pulso y adorno). El bajo entra con el bombo.
- **Break**: queda el lead escaso, o la frase sola en otra voz (Diálogo). Sin bajo, pulso ni fx.
- **Rise**: vuelve la tensión sin bajo; el gancho del clímax asoma.
- **Clímax**: lead, gancho y contrapunto a fondo, con bajo y pulso.
- **Bajada**: se va el lead; queda el groove con la frase corta.
- **Segundo arco (relevo)**: parte con el contrapunto llevando la idea; el lead vuelve en el rise.
- **Outro**: quedan bajo, pulso y pads.

## Pregunta y respuesta que cambia, y sintes aprovechados (0.170.0)

- El reparto de compases entre la pregunta (protagonista) y la respuesta **cambia de parte en
  parte**: compás a compás, A A A B (la respuesta remata el 4.º) o de a 2 compases. Si la respuesta
  recién entra en la parte, la pregunta toma 2 de cada 4 (para que se presente).
- La respuesta **no se apaga** en los compases de la pregunta: ahí toca en sus huecos.
- En clímax y rise la respuesta y el pulso **ceden solo en los acentos** del protagonista (si no,
  quedan mudos contra un lead lleno).
- **Todas las partes que suben traen novedad** (también la intro con bombo).
- Los arcos después del primero **parten casi llenos**: todas las voces menos una.
- Regla general: ningún sinte queda de adorno; se mide cuántos compases del tema suena cada uno.

## Que suene escrito (ejemplo «B - con frases y entradas»)

- **Frases de 4 compases** (A A A' B en el ejemplo; el generador de Yantra arma A-B-A-C con el
  remate fuerte en el compás 4): lead, contrapunto y gancho con `frase` = 4 y remate alto.
- **Rematar y resolver antes del cambio**: en la segunda mitad del último compás de cada parte, la
  última nota de cada secuencia cae en la tónica (campo de parte `resolver`); los últimos 4 pasos
  también.
- **Tensión antes del clímax**: el rise no resuelve (remate bajo) y su último compás va a un acorde
  de tensión que resuelve en el uno del clímax (campo de parte `tension`).
- **Anticipación a mitad de compás**: la primera voz que entra en una parte toca una nota suave en
  el paso 11 del último compás de la parte anterior (campo de parte `anticipa`). No después de un
  break ni de la bajada.
- **Hueco antes del cambio**: el bajo calla los últimos 4 pasos (8 antes del clímax) y deja hablar
  al fill de la Circuit; las secuencias siguen y rematan su frase.
- El motor (pulso) es la voz que empuja el groove: figura que llena el compás, callando solo donde
  atacan la frase y su respuesta.

## Dentro de cada parte (cambios a mitad de escena)

Como en el ejemplo B, la parte no suena igual sus 16 compases: crece en los bordes de las frases de
4 compases, justo después del remate (campo de parte `cambios`; la escena muestra todo lo que suena
en la parte y los cambios solo lo retienen hasta su compás).

- **Groove, build e intro con bombo**: la voz nueva entra en el compás 9 (si son dos, en el 5 y el
  9), anticipada por una nota suave en el paso 11 del compás anterior.
- **Novedad** en el compás 13 (a mitad en el clímax), sobre una voz que ya sonaba, de las del
  carácter del tema, sin repetir la de la parte anterior y sin juntar dos voces en una octava.
- **Rise**: el gancho del clímax entra a mitad.
- **Outro**: las voces se van de a una (compás 9, 13).
- La frase resuelve en la tónica al final de **cada** frase de 4 compases, no solo de la parte.
- Más voces a la vez: groove 2 · build 3 · rise 3 · clímax 4 líneas melódicas.

## El motivo se desarrolla

- **Una novedad por parte** (eco, acentos, mutación, octava, contratiempo, deslices…), nunca dos.
- El desarrollo es **acumulativo** dentro del arco; el segundo arco usa otro orden y otras novedades.
- Si una parte repite el tipo y las voces de la anterior, cambia de octava una voz (no se repite).
- **Anti-repetición**: el dado pasa el filtro de partes parecidas por su cuenta: si dos partes se
  parecen ≥ 88 %, la posterior cambia de idea en una voz que no es la protagonista (otra seed y
  figura) y el protagonista cambia la respuesta de su frase. La app igual avisa y «Dado a la N»
  separa las que queden después de editar a mano.
- Opcional: **+1 semitono** en el último clímax.

## Variedad y giros (en «Variedad, giros y kit»)

Los giros son la esencia del psy: van por todo el tema, no solo en el segundo arco.

- **Segundo arco**: **otro tema** (por defecto: prácticamente otro tema; la formación se arma de
  nuevo con otra seed, con otros roles, estilos, figuras, orden de entrada y novedades, pero con el
  mismo carácter elegido, el mismo bajo y el mismo tono) · otro motivo (otras seeds en los sintes) ·
  otro motivo y otro tono (se elige cuántos semitonos) · igual.
- **Bajo**: fijo · **cambia por arco** (por defecto) · cambia por parte. Se marcan los estilos que
  pueden entrar (rolling, full-on, galope, offbeat, saltado, tresillo 3-3-2, sincopado, trote,
  zenon, dub…); sin marcar: los del carácter más offbeat, galope y saltado. En el clímax va el más
  fuerte. **El tresillo es restrictivo**: solo si se marca, y en una sola parte tranquila por arco
  (groove, bajada u outro), nunca en build, rise ni clímax.
- **Giros**: **ninguno** (por defecto: como regla general sonaron peor) · pocos · muchos. La seed decide dónde caen, al menos uno en
  cada arco y nunca el mismo seguido:
  - **polímetro** (no viene marcado; al probarlo no quedó bien): una voz que no es la protagonista toca una figura de 3, 5, 6, 7 o 12 pasos contra
    el compás de 16 (siempre en la rejilla);
  - **medio tiempo** de una voz acompañante; **corrimiento** de 1 a 3 semicorcheas;
  - **voz doblada** del protagonista a la quinta o la octava (build y clímax);
  - **eco** del protagonista (solo donde hay espacio: intro con bombo, groove, bajada).

## Estilo y seed

- El estilo del tema se elige (Goa melódico, Oriental, Full-on, Ácido, Oscuro minimal, Psy
  progresivo) o lo sortea la seed. La seed varía roles, figuras, orden de entrada y novedades.
- Seeds jerárquicas con candados por aspecto: cerrado = se queda; abierto = lo decide la seed.
