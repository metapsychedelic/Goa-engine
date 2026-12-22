# Yantra 2 · Compositor (beta 0.217.0)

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


## Fase 9 · correcciones musicales (0.213.0)

- **Fraseo musical y transiciones contextuales** reemplaza el descarte aleatorio de ataques por alternancia de bloques de dos compases; los enunciados de lead en clímax pueden durar cuatro. Conserva los generadores, la estructura, las seeds y los modos armónicos. Arp, lead y espiral se llevan a semicorcheas y se hacen monofónicos, con puertas sin solapamiento y registro moderado. No se altera el bajo ni el pad con esta capa.
- Las transiciones automáticas ahora se reservan para cambios relevantes: respiros sin fill, silencios con puente de pad, dos tipos de rise hacia los clímax y remates al retorno. Se retiraron los microfills repetitivos. Las capas nativas de swell, intercambio de voces y nota pivote en texturas aportan apoyo musical sin imponer CC. El check de bombo en el uno se conserva.
- **Impacto · crash** es una pista MIDI auxiliar opcional, sin salida y muteada inicialmente. Asignarla y desmutearla desde Afinación/MIDI, con un sample de crash en el instrumento y la nota MIDI configurada en Compositor (49 por defecto). Se conserva su ruta si se genera otro tema y no colisiona con otra pista. Nunca se supone que Circuit tenga un crash. La capa FX de la transición es editable.
- **Inspiración de mi biblioteca** lee el JSON local, obtiene estadísticas agregadas de ritmo, intervalos, registro, repetición y duración, y las guarda con el plan para reproducibilidad. No copia clips, no altera las alturas de la armonía ni reemplaza los generadores. Influencia regulable (25% inicial; 0% equivale a no usar la biblioteca). Se usa como referencia para una sola voz elegida por seed o manualmente (lead, arp, contrapunto, ácido, eco, stabs, espiral); el bajo y el pad mantienen sus motores. Se puede refrescar el perfil explícitamente. No se distribuye la biblioteca privada.
- Los planes antiguos mantienen las opciones desactivadas al cargar para no reinterpretar sus clips. Activa fraseo musical, impactos e inspiración en Compositor al generar un tema nuevo a partir de un plan antiguo. Los controles manuales siguen disponibles.

Pruebas sin hardware: migración, repetibilidad, integridad monofónica, cuatro impactos en la seed de referencia, check de bombo, toms de kit, perfiles locales congelados, equivalencia sin biblioteca a peso cero y compilación Estudio/Vivo. La evaluación de timbres y latencia en hardware sigue pendiente.

### 0.213.1 · Kit existente

Si Ajustes → Kit está activo y **Usar kit configurado** está marcado, el compositor reutiliza su salida, canal y nota de crash guardados (no un mapa GM). La pista de apoyos usa el tipo kit y muestra sus cinco notas. El canal de kit se reserva antes que las voces melódicas; si coincide con bajo/pad/batería, queda sin ruta para evitar disparos accidentales. El modo manual permanece disponible si el kit está inactivo o se desmarca la opción. No modifica config.toml ni los temas ya generados.


## Fase 10 · color modal, adornos y bombo (0.214.0)

- **Raga / color modal** es opcional e independiente del estilo Goa/psy. Bhairav, Bhairavi, Todi, Marwa e Hijaz usan sus escalas nativas. El perfil modal mantiene Sa como centro, drones y progresiones de pad con armonía solo-pad por defecto; se pueden cambiar manualmente las progresiones o activar Viaje en una sección. Todi y Marwa se habilitan como escalas globales y se añade pedal fijo Sa.
- **Adornos de raga** alimenta el generador nativo (pakad, kan y gamak en rejilla) en lead, contrapunto y respuesta. Lead y respuesta aprovechan también la capa nativa Fin de frase, editable, para kan/trinos cortos. Pitch bend continuo queda apagado en la reproducción automática; puede habilitarse en Fin de frase y ajustar el rango real del sinte. El simulador congela notas, no captura pitch bend del Motor.
- **Variación de bombo** es el control nativo de beats (anticipación, dobles, ghost, galope, desplazamientos). Se puede ajustar globalmente o por sección. Si se cambia el ajuste histórico de 12%, se evitan ataques y cruces de bajo con bombos fuera de negras. No se cambia el reloj.
- **Fuerza MIDI de redobles y crash** escala la velocidad de las capas nativas antes del envío MIDI; no controla el volumen real del patch. Compatibilidad: los planes anteriores conservan el comportamiento de 12% y 100% cuando no tienen esos campos. La capa de transición guarda los niveles, sin tocar clips ni kit del usuario.
- Demo de referencia: SA-BHAIRAV-136-224 en D a 136 BPM, 224 compases, dos clímax, Raga Bhairav; biblioteca opcional solo en contrapunto. Síntesis virtual y mezcla de la demo separadas del motor.


## Fase 11 · narrativa modal (0.215.0)

Con una raga elegida, **Narrativa melódica de raga** activa un vocabulario común
de dos motivos y respuestas (A/A2, B/B2), derivados de la seed y de las notas
acentuadas por el perfil modal. No es una recreación de una interpretación
tradicional ni una transcripción de una pieza. Las agrupaciones aditivas se
desplazan sobre el 4/4; introducción, entramado, clímax y descanso distribuyen
el protagonismo entre pulso, arp, contra, lead, eco y espiral con huecos
intencionales. El segundo clímax usa el desarrollo B.
El bajo conserva los ataques de su patrón y puede visitar la quinta durante
dos compases de cada ocho en el clímax de centro fijo. Las transiciones, kit
de impacto, mapa MIDI, pad, afinación y modulación nativas se conservan.
Viaje y Pad guía conservan su motor melódico original. Las voces con familia
manual y la voz elegida de biblioteca no se sustituyen; las seeds de sección
y voz siguen funcionando. Los temas anteriores migran con narrativa desactivada.
Se puede desactivar para comparar el generador anterior sin cambiar la seed.

Prueba A/B: SA-BHAIRAV-136-224, D, 136 BPM, 224 compases, dos clímax y
biblioteca desactivada. Pulso 2997 → 919 notas; compases con lead 16 → 70;
espiral 590 → 140. En el resultado nuevo, las voces melódicas no salen de
la escala; bajo, lead, arp y espiral sin solapamientos internos; 805 golpes
de bombo, 65 desplazados, ninguno con ataque simultáneo de bajo desplazado.
Son mediciones de una seed, no una certificación de calidad musical.
Los adornos de nota son compatibles con el MIDI; no impone pitch bend.
La previsualización muestra los motivos en grados de escala (base cero).
La muestra virtual no es una prueba del hardware ni de entonación indostaní.

## Fases 12–16 · desarrollo multiescala y automatización (0.216.0)

Capa opcional común a Goa, psy clásico y moderno. Estudio inicia temas nuevos
con Desarrollo de motivos 75% y Retorno de motivos 70%; los planes v1–6 se
migran con Desarrollo 0 y el API sin parámetro conserva el comportamiento
anterior. Puede ajustarse Desarrollo por sección. La seed del tema conserva
estructura y las seeds locales determinan el orden de las operaciones.

- Cada 4 compases se decide una exposición/respuesta, fragmentación, pequeño
  desplazamiento, ampliación, inversión diatónica, cambio de registro o cadencia.
  Los arcos de 8/16c alternan exposición, turnos, trenza y respiro, con diferente
  reparto en clímax y bajadas. No altera el pulso principal, batería ni bajo.
- La memoria captura frases reales de 2c de la primera mitad del tema con
  centro modal fijo y las recupera en voces distintas en memoria, segundo
  clímax y disolución. Respeta las clases de nota y ajusta únicamente octavas.
  No copia material de la voz de biblioteca ni de voces manuales. Requiere
  material melódico suficiente y un retorno seleccionado por seed.
- En Pad guía y Viaje no se trasladan ataques ni se invierten alturas; sólo
  articulación, octavas, reducción de densidad y relevos en su armonía original.
  Viaje automático elige Clímax I o II; la elección manual por sección
  prevalece. La raga mantiene centro fijo en el resto.
- Curvas de energía MIDI opcionales por voz o pad/FX/texturas: CC explícito,
  valores inicial/final (admiten dirección invertida), envolventes de 4c
  sobre el arco de energía del tema. Son curvas nativas de Estudio, editables
  y exportables a Vivo; la matriz de modulación las puede usar como centro.
  No hay CC predeterminado, no se envían cambios de banco ni RPN/NRPN.
  Comprueba primero el mapa de tu sintetizador. No se imponen LFO/patches.
- La regeneración selectiva preserva rutas, afinación, curvas y transiciones;
  una voz con seed o familia manual no se modifica por esta capa editorial.
  El banco de memoria se reconstruye de la simulación, no de clips editados
  a mano, y regenerar una sección no reescribe otras.

Prueba A/B controlada con SA-BHAIRAV-136-224, D, 136 BPM, 224c, dos clímax,
Desarrollo 0 vs 85, Retorno 100, sin Viaje añadido ni biblioteca: 55 de 56
páginas de 4c con cambios; 4 recuerdos reales entre roles; bajo, pad, batería,
pulso e impacto intactos; lead de 70 a 67 compases activos. La demostración
añade Viaje en Clímax I (compases 73–92) y conserva narrativa B en Clímax II;
56 compases con lead y cinco clases de nota en el bajo de Viaje. Sin notas
melódicas fuera de escala, sin solapamientos internos de lead/arp/espiral/bajo
ni coincidencias de bajo con ataques de bombo desplazados en esa demo.
La renderización virtual usa los eventos compilados; no envía CC a hardware.
Las cifras no prueban musicalidad. 25 pruebas pasan, incluyendo estilos,
protección de voces/armonía, curvas exportadas a Vivo y regeneración selectiva.

## Fase A1 · dos perfiles Goa (0.217.0)

Estilo Goa → Perfil Goa: **Goa clásico**, **New Goa**, **Anterior (0.216)**.
Los planes previos migran con el último (sin cambiar el material guardado).
Los nuevos perfiles comparten el generador de desarrollo y los motores
nativos. Se diferencian en forma, patrones de bajo, vocabulario melódico,
métrica de las secuencias, progresiones y tejido de voces:

- Clásico: primera mitad más larga, bajo offbeat/trote/galope/sincopado,
  pulso aditivo y arpegio desplazado, leads de pregunta/respuesta; Pad guía
  en Memoria, pasajes modales en los clímax.
- New Goa: rolling/fullon, galope de recuperación, clímax más largos,
  ostinato/arpegio más densos, más ácido y espiral, Viaje en el clímax II.
  Son propuestas compositivas iniciales, no definiciones de los géneros.
- En centro fijo se generan motivos originales A/B en grados de la escala
  (pregunta abierta, resolución en A2/B2). Se respeta familia manual,
  seed de sección/voz y voz de biblioteca. En secciones guiadas se mantiene
  el Motor; raga seleccionada mantiene su propia narrativa y armonía,
  con la forma y los patrones de bajo del perfil.
- La lista de bajo por sección expone los patrones nativos fullon, galope,
  saltado, tresillo, sincopado y trote además de los anteriores. Las
  decisiones manuales de bajo/armonía tienen prioridad.
- No se impone CC, patch ni raga. El usuario puede activar Viaje en cualquier
  sección y ajustar las curvas, transiciones y afinaciones como antes.

Referencia conceptual: Toni Aittoniemi (2012), cap. 4.3 de *Cultural and
Musical Dimensions of Goa Trance and Early Psychedelic Trance in Finland*;
Suntrip Records, [Our Story](https://www.suntriprecords.com/our-story/).
Corpus previo de Andres (Cosmosis, Jaraluca, Artifact303, etc.) con métricas
de periodicidad y variación espectral; la separación HPSS fue aproximada,
no stems aislados. No se transcriben melodías de esos temas.

Comparación controlada con seed GOA-DOS-HORIZONTES-217, Re, 145 BPM, 240c,
dos clímax, psicodelia 80, hipnosis 85, complejidad 72, evolución 78,
diálogo 68, desarrollo 82, memoria 95, acompañamiento 55, FX/texturas 48,
variación de bombo 35, redobles 65 y crash 60; armonía variada/fraseo activos,
sin raga ni biblioteca. Las demos comparten sintetizador virtual y mezcla.

| MIDI compilado | Clásico | New |
| --- | ---: | ---: |
| Ataques del bajo | 1485 | 2128 |
| Ataques arp | 703 | 1169 |
| Ataques ácido | 147 | 432 |
| Compases con lead | 31 | 59 |
| Voces melódicas medias por compás | 2.62 | 2.97 |
| Duración conjunta de clímax (compases) | 40 | 60 |

Ambas: cero notas melódicas fuera de escala, cero solapamientos de
lead/arp/espiral/bajo, cero coincidencias de ataques bajo/bombo desplazado
en esa seed. La calidad estética sigue pendiente de evaluación auditiva
y de hardware; las estadísticas no son un criterio de aprobación musical.

## Fase A2 · frase completa, oberturas y espacio (0.218.0)

En temas nuevos de Estudio, **Preservar secuencias completas** evita la
eliminación automática de ataques entre capas por hocket, turnos y
entrelazado. El diálogo ajusta la dinámica, no elimina notas; desarrollo
mantiene el fragmento y la cadencia mediante acentos, y el recuerdo se
incorpora como frase completa en una voz disponible sin vaciar otras.
Los cambios intencionados de registro, motivo, desarrollo, transiciones
explícitas y límites de clip siguen siendo parte de la composición.
Se conservan el patrón y gate nativos, y no se obliga a cada voz a turnarse
con las demás. Se mantienen las protecciones de seed/familia manual.

La obertura de Estudio usa el generador Obertura nativo sin abrir puertos,
con paletas atmosférica, ritual, espacial y cinemática, forma y seed
independientes, y percusión opcional. Genera clips de pad, arp y lead
sobre las rutas existentes; no fuerza Program Change, escenas ni CC.
La percusión ritual utiliza caja y capa, no hats marcando el pulso.
Obertura en vivo permanece independiente. Los proyectos antiguos
mantienen el modo anterior hasta que el músico lo active.

El aire se consigue también mediante panorámica y timbre, delay de audio
sincronizado 3/16 o 3/8 con feedback, y envolventes de ataque/release:
no mediante notas MIDI duplicadas ni cortes de cada coincidencia.
El hardware genera el efecto: usar la matriz de modulación, LFO y las
curvas de energía CC (si el destino existe en el sintetizador). No se
envía un CC de delay, release o reverb sin asignación manual; los tiempos
de delay y feedback deben ajustarse en la máquina o su procesador FX.
La demo de referencia usa colas sintetizadas y delay estéreo de audio, no
simula fielmente los patches reales de hardware.

Comparación controlada con seed GOA-DOS-HORIZONTES-217, 145 BPM, 240c:
en el paso de orquestación, clásico conserva 5511/5511 ataques nativos,
new 6530/6530. En el MIDI compilado, antes/ahora hay 501/1707 y
1159/2089 subdivisiones de semicorchea con dos o más voces melódicas.
Oberturas espacial/ritual: 64→0 y 48→0 ataques de hat. No es una evaluación
estética ni una promesa de que la mezcla física soporte toda esa densidad.

## Fase A3 · fundamento rítmico y variedad tonal (0.219.0)

Feedback de escucha en móvil: bajo poco reconocible, sensación de ataques
fuera del pulso y exceso de carácter oriental. El diagnóstico de las dos
demos 0.218 (Re, 145 BPM) comprobó que offbeat ataca a tick 12 de cada
negra (24 ticks), rolling/fullon a 6,12,18; la mayoría de ataques de bajo
eran MIDI 26 = 36.7 Hz. Espiral incluye tresillos nativos (tick 2/4
módulo 6), no errores de reloj. Delay virtual y colas pueden enmascarar
la percepción del pulso; no se afirma haber evaluado auditivamente el hardware.

- Color tonal explícito: menor natural, dórico, frigio, menor armónica,
  frigio dominante, húngara menor y doble armónica. Auto depende de seed y
  estilo, utilizando sólo menor/dórico/frigio. Raga explícita tiene prioridad.
  Planes viejos conservan anterior; metas nuevas guardan el color y escala.
- Motivos Goa alternativos por seed: células pedal, llamada y salto de
  tercera/quinta, sin subida/bajada de escala obligatoria; el pulso de Goa
  no-raga usa el pedal nativo en lugar del ciclo 5 en los nuevos colores.
- Bajo definido (opcional): gate 75% offbeat, 65% otros patrones; no cambia
  ataques ni alturas respecto al mismo plan. Kick extra no se inyecta
  dentro de notas del bajo en el modo frase completa. Afinación manual intacta.
- Render virtual: se coloca el bajo en 48–96 Hz por octavas, sin cambiar
  notas del proyecto; bombo con cola más corta, armónicos audibles en
  bajo, síntesis analógica/FM en vez de lengüeta, medios bajos menos
  cargados, delay selectivo filtrado con ducking del retorno. No asigna CC
  ni modifica patches de los sintetizadores físicos.
- Comparación sintética con mismo MIDI y 8c offbeat + 8c rolling, solo
  kick/bajo: 150–800 Hz respecto a 30–110 Hz: -10.14 dB (render anterior)
  frente a -5.01 dB (nuevo render), y -4.76 dB con gate nuevo. Es una
  medida de mezcla, no una medición de respuesta de un teléfono.

## Fase A4 · lead híbrido y entradas preparadas (0.220.0)

Inspiración de producción: E-Clip, [Psytrance Leads Layers](https://www.eclipmusic.com/post/psytrance-leads-layers-by-e-clip)
(2020), propone notas melódicas apoyadas por ataques rítmicos y movimiento
tímbrico. Toni Aittoniemi (2012), *Cultural and Musical Dimensions of Goa
Trance and Early Psychedelic Trance in Finland*, cap. 4.3.7, analiza la
acentuación continua de la semicorchea por diferentes capas y riffs filtrados.
No se copian secuencias de referencia.

- Lead riff/melódico: conserva alturas y ataques principales del motivo A/B
  Goa, añade reataques cortos en huecos y anclas sostenidas selectivas,
  con variaciones por frase y seed. En armonía guiada y otros estilos,
  articula notas largas de la línea nativa sólo si es monofónica y automática;
  no transpone notas, no fuerza una melodía sobre Viaje ni remodela ragas.
- Rejilla recta automática: excluye la familia tresillo de la selección
  automática y evita figuras auto de psytrance que puedan elegirla.
  En un tema 1/16 no se admite bajo ni familia tresillo, ni siquiera
  manualmente; para un tema ternario se desactiva el modo. Fills y batería
  nativos excluyen remates ternarios y conservan fusas binarias. No
  cuantiza pads orquestales ni adornos de raga.
- Intro de duración configurable: 0 conserva reparto anterior, nuevos temas
  24c; mantiene duración global y mínimo 4c por sección, limitado por largo.
- Entradas preparadas: Obertura conecta con swell/pivote, fill nativo y crash
  en el uno si está habilitado; cambios importantes de bajo/energía/lead
  activan apoyo; lead/ácido dentro de una sección tienen pequeños swells,
  pivotes o un fill de caja de 2 pasos, separados al menos 8c entre microfills.
  Respeta transiciones explícitas, check de bombo, niveles, y no obliga CC.
  Funciona con las transiciones contextuales habilitadas.
- Compilación nativa de fills: un solo disparo de la misma nota de batería
  en un tick, conservando mayor velocidad y duración. No elimina flams
  ni fusas en ticks diferentes.
- Demo: delay exclusivamente 1/4 sincronizado y lead FM/saw con ataque
  incisivo; no cambia patches ni CC de hardware. A/B virtual seco y con delay.

Mismas seeds y ajustes previos, 145 BPM, 240c, dos clímax:
clásico/new, antes→ahora: ataques lead en secciones con bajo 138→204 /
260→393; notas <=5 ticks 2→154 / 0→253; notas >=12 ticks 102→36 / 142→56;
ataques fuera de rejilla en sec0–sec7 después de intro 81→0 / 48→0;
intro 16→24 / 12→24; transiciones 7→18 / 7→24. No implica aprobación
estética; no se valida reloj físico. Planes antiguos conservan opciones
anteriores al cargar.

### Astra · Moderar agudos por frase (experimental, apagado por defecto)

Actúa al generar. Conserva el ritmo y el dibujo interválico dentro de cada bloque de cuatro compases. Une bloques si hay notas sostenidas sobre el límite interior. No interpreta fronteras motívicas reales. Excluye intro, raga, material protegido y voces afinadas manualmente con desplazamiento distinto de cero. Prueba bajadas de octava sin bajar de MIDI 48. Prioriza reducir picos sobre 88 y pondera duración, velocidad, continuidad y unísonos. Umbral suave 83, o 86 para lead y espiral en clímax. Son hipótesis ajustables en código, sin equivalencia directa con brillo o fatiga auditiva.

Prueba A/B con Contexto activado, biblioteca desactivada, Re, 145 BPM, 240 compases, dos clímax y rejilla recta. Seeds GOA-DOS-HORIZONTES-217, GOA-NEBULA-219, PSY-CLASSIC y PSY-MODERN, cada una sin sufijo y con -1 y -2. Desde el compás 25, 59.740 ataques secuenciados. Picos sobre 88 por perfil 433→1, 545→0, 154→0 y 167→2. Duración acumulada 3329→5 ticks a 24 PPQ. Coincidencias extra de ataque y nota 2208→2754. Este compromiso exige probar la separación tímbrica antes de activar por defecto. No se midió el hardware.

Lecturas sobre superposición de frases, automatización independiente y preparación de cambios
- https://fileserver-az.core.ac.uk/download/pdf/14924953.pdf
- https://www.eclipmusic.com/post/psytrance-leads-layers-by-e-clip
- https://idmmag.com/tech/tutorials/create-compelling-psytrance-build-ups-breaks-drops-tutorial/

### Actualización · Reparto de octavas y biblioteca

En Estudio, los arreglos sin metadatos de compositor empiezan con Contexto y Moderar agudos activados. Se mantienen las opciones guardadas. El segundo recorrido considera ±12 semitonos por bloque si reduce las coincidencias de ataque y altura en al menos el 6 % del bloque y todas sus notas quedan entre 48 y el techo suave. Se conserva la afinación manual distinta de cero y la selección manual de familia o seed. La voz inspirada en biblioteca admite ahora transporte de octava y conserva la protección de fraseo.

En las mismas 12 pruebas, 1914 coincidencias (643, 559, 458 y 254 respectivamente) y 3 ataques sobre 88. Goa clásico aún supera las 574 coincidencias originales. Para comparar con biblioteca, usar GOA-DOS-HORIZONTES-217 con lead al 55 %. Se usa un perfil estadístico del conjunto de melodías. Seleccionar esa voz también la protege de otras transformaciones, por lo que la diferencia no se puede atribuir exclusivamente al perfil.

### Acentos fractales

En el compositor de Estudio, el control de 0 a 100 modifica solo la velocidad MIDI después del reparto de octavas. Valor inicial 70 en arreglos sin compositor y 0 en proyectos anteriores. Se requiere rejilla recta y se omiten intro, raga, lead, voces con seed o familia manual y voz de biblioteca. La seed del tema ordena cuatro acentos que se repiten cada pulso, compás, cuatro y dieciséis compases. Pulso y arp comparten fase, espiral y contra responden, ácido y eco se intercalan. Las escalas largas coinciden. Ajusta la sensibilidad a velocidad del sintetizador para oír el contorno. Para comparar Meridiano_B y Meridiano_Fractal usar el perfil de melodías al 55 % en lead y acentos 0 frente a 85. No se envían CC adicionales.

### 0.221.0 · Tejido y directo

Motivo común y Ciclos entrelazados se activan por separado en Estudio. Ambos arrancan en 0, requieren rejilla recta y omiten intro y raga. Para audicionar, probar 75 y 80 respectivamente, con Contexto y Moderar agudos activados. La dirección de cuatro ataques del arp se invierte o dilata sobre notas del propio compás, conservando los tiempos fuertes. Los ciclos de intensidad de 8, 10, 12 y 16 semicorcheas reinician en cada sección. La espiral gana presencia en el segundo clímax. Las voces con familia o seed manual, biblioteca o afinación distinta de cero quedan fuera del tejido.

En las curvas de cada voz, elegir un CC válido, su rango, LFO % y periodo de 1 a 64 compases. Sin CC o con profundidad cero no se genera LFO. El seno usa la matriz de Estudio y reserva margen dentro del rango indicado. Revisar el mapa del equipo antes de emitir. No se ha probado un dispositivo físico.

### Beta 0.222.0 · Instrumentos y transiciones

En Estudio, elige salida y canal por rol antes de previsualizar. Se cuentan pares de salida y canal. Al compartir, las secuencias se turnan por ventanas de cuatro compases. El bajo, los pads y la batería conservan sus rutas reservadas. Las pistas de secuencia pueden guardar afinaciones distintas en un mismo canal. Sus CC, programas y pitch bend siguen afectando al instrumento completo.

El panel propone el canal 8 si detecta una sola salida CH345. El beat conjunto usa el motor de Estudio con las mismas semillas y Solo capas. La Circuit lleva el beat base y la MC-101 añade capas según las filas con papel del kit abierto. Si falta mapa se propone FILAS_KIT del editor, que debe comprobarse con el hardware. Los fills, redobles y crashes del nuevo compositor se dirigen al kit. Sin kit quedan apagados. El crash se edita en la capa Batería de la transición. El refuerzo de bombo en el uno viene apagado. El botón Aplicar kit a las transiciones actuales permite reasignar transiciones de un arreglo sin regenerar clips, desmarcando ese refuerzo. Guardar y exportar de nuevo para actualizar En vivo.

Los fills Mezcla y Baterista usan las filas con papel Tom del kit. Con varias filas Tom se alternan desde una posición derivada de la seed de batería. El candado de batería conserva tanto el patrón como el orden de los toms al variar la seed general de la transición. No se asignan notas de tom por defecto.

### Beta 0.223.0 · Adaptación y patches opcionales

La cantidad de instrumentos se obtiene de los pares salida/canal de las secuencias seleccionadas. La adaptación se puede desactivar. El solista alterna motivo y respuesta con las alturas disponibles en cada compás. En dúo se prioriza un ancla y una voz de respuesta. Con tres o más instrumentos varían las capas según la energía y rota el primer plano. Se mantienen las protecciones de biblioteca, raga y voces manuales en la transformación melódica.

En rutas compartidas se pueden indicar programas 1–128 por rol. Dejar todos los campos de la ruta vacíos conserva el sonido actual. Si se elige automatizar una ruta, completar todos sus roles para recuperar el sonido al regresar. Se generan cambios editables en los carriles de patch existentes, sin selección de banco. En los saltos se recupera el programa más reciente por ruta. El margen habitual es de dos ticks, reducido si la última nota llega hasta el relevo. El tiempo de carga depende del sinte. Al regenerar una sección se recalculan los carriles automáticos si no se han editado manualmente.

## Presets de composición (0.231.0 Beta)

En **Estudio → Compositor → Instrumentos → Presets** puedes guardar, cargar,
duplicar, borrar e importar/exportar un JSON individual. Escribe un nombre
nuevo para guardar como; si ya existe, se pide confirmación para reemplazar.

- **Instrumento / rol:** salida MIDI, canal, semitonos, programa del rol
  compartido y curva de CC/LFO cuando corresponda. Selecciona el rol antes de
  guardar o cargar. No captura el sonido interno del sintetizador.
- **Formación:** todos los roles melódicos, rutas de la base y auxiliares,
  afinación, patches de roles compartidos, adaptación, curvas, kit y niveles
  del compositor, complejidad y comportamiento instrumental. No incluye la
  seed (ni las de escena), BPM, tónica ni estructura narrativa.
- **Proyecto de composición:** el borrador completo del compositor, incluidas
  las seeds, BPM, tonalidad, estructura y ajustes por escena. Si la seed está
  vacía al guardar, se fija una automáticamente para poder reproducir el plan.
  Los clips editados y la automatización dibujada en la línea de tiempo se
  conservan por separado con **Temas → Guardar**.

Cargar solo modifica el borrador; para escuchar un tema nuevo, planifica
y genera como antes. En el panel **Base, batería y auxiliares** una salida
vacía desactiva la pista. Los roles de secuencia pueden compartir un canal,
pero las rutas de la base y el kit deben ser exclusivas. Revisa las salidas
y el mapa MIDI si importas un preset de otro equipo. No se modifican
config.toml, los temas guardados ni los presets de la máquina.

Los presets quedan en `estudio_presets.json`, al lado de `estudio.json`
en la Raspberry, con formato versionado y escritura atómica. No se incluyen
en Git ni dependen del navegador. Haz copia de este archivo junto con los
temas para migrar a otra instalación. No se crean formaciones de fábrica con
rutas MIDI imaginadas: guarda las que uses en tu equipo.

Pruebas sin hardware: `python -m unittest pruebas.presets_estudio pruebas.compositor`
y `node pruebas/presets_estudio_web.js`.

## Chillgressive (0.232.0 Beta)

En Estudio → Compositor, elige **Chillgressive** en Estilo. Se aplican valores
musicales recomendados (120 BPM editable, menor/dórico por seed, menor
densidad, 24 compases de introducción, menos redobles y más ambiente).
Se conservan seed, duración y rutas MIDI; puedes conservar los overrides de
escenas anteriores o comenzar con los propios del estilo. El arreglo abierto
no cambia hasta generar.

No es un cambio de tempo de Goa. Usa el motor de bajo chillgressive (rolling
de acento desplazado) con offbeat en entradas/descensos y descansos sin
bombo. El beat nuevo mantiene negras estables, caja más suave en 2 y 4 y tres
máscaras sincopadas de hats. En el kit de capas se conserva el mapa real de
Estudio. Los pads usan menor add9 y progresiones más lentas de 4–8 compases.
El lead y el eco desarrollan dos células originales A/B, con respuestas
espaciadas y una pequeña expansión en el clímax. El reparto programa hasta
tres voces melódicas simultáneas, además de la base. La forma propia mantiene
los IDs de los 14 tramos de Estudio y permite un pico o dos; la seed cambia sus
duraciones, motivos y variantes. La regeneración individual conserva el resto
del arreglo y las familias manuales siguen teniendo prioridad.

Las transiciones automáticas son respiros suaves, no grandes redobles.
Puedes elegir fills más contundentes manualmente. El selector de narrativa
genérico se oculta en Chillgressive porque utiliza su propia forma, mientras
que la duración, las progresiones, los bajos y las seeds por escena siguen
siendo editables. Guarda una formación y prueba tres seeds de 240 compases
(8 minutos a 120 BPM) para comparar motivos y groove.
Los patches/samples y sus colas de delay/reverb siguen dependiendo del equipo.

Pruebas: `python -m unittest pruebas.chillgressive pruebas.compositor pruebas.presets_estudio`
y `node pruebas/presets_estudio_web.js`. Sin hardware MIDI.

## Dark progressive · beta 0.233.0

En **Estudio → Compositor → Estilo**: Zenonesque Organic (138 BPM, frigio)
y Dark Minimal (140 BPM, menor). Son perfiles originales, no transcripciones
de temas. La seed elige una célula de bajo sincopada y un ciclo rítmico impar;
las capas cambian de a una cada cuatro compases (o relevan al solista).
Zenonesque permite tres voces, más percusión y pequeñas mutaciones; Minimal
mantiene hasta dos voces, un pedal y más huecos. Los cambios de sección
automáticos son respiraciones, sin redobles ni impactos por defecto.
Los BPM, tonalidad, formación y seed son editables; el perfil conserva las
rutas seleccionadas. Se guardan como proyectos/presets habituales.

En la pista Bajo → Auto: arco opcional de pitch (desactivado inicialmente).
Ajustar el rango de bend al patch real; no envía RPN ni cambia patches.
Se omite en rutas compartidas y vuelve al centro al terminar la nota.
Los presets de planificación no almacenan la edición posterior de clips ni
del arco: guardar el tema para conservarlos.

Demos originales reproducibles desde el repositorio:
`python -m herramientas.demos_darkprog carpeta`. Exporta dos MIDI tipo 1
con tempo, marcadores de secciones y pistas por instrumento, además de sus
presets JSON. La batería MIDI se traduce de Circuit a General MIDI; asignar
instrumentos propios en el DAW. La prueba es de eventos, no de audio ni hardware.

Regresión: `python -m unittest pruebas.compositor pruebas.presets_estudio pruebas.chillgressive pruebas.darkprog`.

## Dark progressive · beta 0.234.0

Variación por escena de la célula de bajo (A, B, C y descenso), respuestas
cada ocho compases, final de frase con hueco y alternancia A/B en el segundo
clímax. Conserva los motivos, roles y relevos de 0.233.0.
Transiciones de corte y retorno, redobles breves en Minimal y subidas
más largas en Organic. El uno de reentrada conserva el bombo.
La opción Remates añade apoyos a otras fronteras de escena.

En Organic, la reentrada admite una espiral discreta de fondo; en Minimal,
el breakdown. Organic con un solo clímax usa también el breakdown.
La célula de dos o tres alturas se repite cada 5, 7 o 9 semicorcheas,
manteniendo la fase entre compases, acentos suaves y cambios lentos.
Sólo ocupa páginas interiores con hueco melódico y una ruta disponible;
no reemplaza otras voces ni modifica los relevos. Si no hay espacio
(especialmente en arreglos cortos o rutas compartidas) se omite.
El plan indica la escena que la contiene. No se presupone ningún CC/patch.

## Dark progressive · beta 0.235.0

Evolución macro con familias de bajo distintas por escena, en lugar de sólo
variar una máscara zenonesque: offbeat de corchea, trote 3+3+2,
sincopado y notas largas. No se usa galope en el recorrido automático.
El mapa del compositor indica los cambios internos de bajo por cuatro
compases; el bajo de escena elegido manualmente se conserva en todo el tramo.
El último bloque de Memoria retira el bajo mientras sigue la percusión;
el clímax final alterna dos grooves contrastantes y vuelve al principal.
Las escenas de aire, tensión, pico y descanso tienen percusiones propias.
El breakdown usa otra tensión del pad y Memoria incluye un puente discreto.
Las melodías y la espiral de 0.234.0 permanecen intactas.

Transiciones por función: respiro/anticipación del bajo, corte breve antes
del breakdown, retorno y sólo unos pocos fills de sombra (golpes fantasma
sin incremento extremo de velocidad). Se preserva el bombo de base en
los fills, no se cortan las secuencias al cambiar de sección y no se hacen
swells ni crashes automáticos. Los niveles dependen de Controles de
redoble y caja; nuevos perfiles cargan 80% y 75%. El kit opcional conserva
los fills suaves y no duplica el bombo de retorno por defecto. La
edición manual de transiciones sigue disponible, incluso los fills anteriores.
Los perfiles de otros géneros no cambian. Ver pruebas de eventos en
`pruebas.darkprog`; los niveles acústicos reales dependen de los patches.

## Dark progressive · beta 0.236.0

Desarrollo temático por relevos de cuatro a ocho compases en los dos
perfiles. Eco y contra anticipan el motivo; stabs, arpegio y ácido lo
presentan y desarrollan. El lead aparece en el primer pico y vuelve
en un registro más alto en Singularidad (clímax final), con llamada,
respuesta, expansión y cierre. Minimal sigue limitado a dos voces
secuenciales simultáneas y Organic a tres (dos con complejidad baja).
Un relevo directo sustituye sólo un protagonista, sin una página
de silencio intermedia y sin compartir ruta MIDI simultáneamente.
El motivo de cuatro grados y su ritmo dependen de una semilla separada
de la célula de bajo. Se conservan el pulso, stabs, espirales, las
familias de bajo, los grooves de batería y los fills suaves anteriores.
La forma incluye todavía huecos intencionados para el breakdown y la salida.
Los demos v4 usan semillas y tonalidades independientes.

## Minimal · beta 0.237.0

Un solo estilo visible en Estudio, con carácter Dark (menor, mecánico)
o Zen (dórico/menor, orgánico y luminoso). Los identificadores históricos
`dark_minimal` y `zenon` siguen siendo los perfiles internos y se conservan
en presets y proyectos. Cambiar el carácter conserva la formación, seed y
ajustes explícitos; el color automático de Zen favorece el modo dórico.
No se modifican clips ya guardados, pero regenerar aplica la nueva versión.

La batería alterna células de cuatro compases, acentos, contrapuntos,
ghosts suaves y respuestas de cierre. La capa de la Circuit se usa desde
la entrada y responde al hat; un kit adicional puede repartir percusión,
shaker, ride y toms por sus papeles. El bombo se mantiene a negras salvo
cortes explícitos. La caja no se usa para llenar todos los huecos.

FX y Texturas reciben llamadas sincopadas y nubes tonales en el recorrido,
controladas por Ambientación; se reservan los enlaces de sección para
notas sostenidas en el carril FX. La subida al clímax final ocupa hasta dos
compases, con retiro de bajo y percusión de sombra, sin crash obligatorio.
Desactivar transiciones elimina sus enlaces y Ambientación a cero desactiva
las capas espaciales nuevas. No se envían CC ni cambios de patch forzados.
Las rutas MIDI independientes y los overrides se mantienen.

Para escuchar los demos v5: `python -m herramientas.demos_darkprog carpeta`
y `python -m herramientas.render_demos_darkprog carpeta/*_v5.mid`.
El segundo comando requiere NumPy, SciPy y FFmpeg; es la paleta de síntesis
de referencia, no los patches de hardware. Mantiene kick, bajo y síntesis
melódica de v4, añade percusión resonante, FX de subida, textura modulada,
delay ping-pong filtrado y reflexiones estéreo para todas las iteraciones
futuras. Los delays en sintetizadores reales dependen del patch o de los
CC que el usuario asigne explícitamente en Estudio.

## Minimal · beta 0.238.0

Las transiciones automáticas distinguen enlaces sobre el groove (sin cortar
bombo ni bajo), respiros breves, retirada de grave y reentrada. Los relevos
internos de protagonista pueden recibir un enlace de FX de dos tiempos,
espaciado y editable como transición de Estudio. No se añade un redoble
ni se desactiva el groove en esos enlaces. La caja fantasma sólo se conserva
en los picos principales; el corte antes del breakdown y del retorno es
más corto. Se respetan las transiciones manuales, y el control Ambientación
puede desactivar los enlaces espaciales. Los efectos se omiten si no tienen
una ruta libre; no envían CC automáticos. Las llamadas de FX se reservan
fuera de los enlaces para no duplicar notas; alternan llamadas y respuestas
en registro medio y las nubes duran más. Sin usar notas de referencia.

Dos demos v6 originales, con semillas, tempi, tonalidades y duraciones
independientes. La paleta de referencia del render cambia a osciladores
aditivos de armónicos enteros con filtro móvil resonante, subgrave mono
plegado al registro 34–60 Hz (sin transponer el MIDI), percusión de membrana
sintética, nubes de ruido filtrado y delay lateral difuso. Se conserva el
renderizador reproducible en el repositorio, con longitud tomada del
proyecto compañero. No es un emulador de los patches de los artistas ni de
los instrumentos reales; los efectos de hardware dependen de dichos patches.

## Minimal · beta 0.239.0

El contraste ya no depende sólo de cambiar de sección. Cada pasaje de
groove conserva su célula principal, propone una respuesta de otra familia
(offbeat, trote, síncopa o célula irregular) y regresa a la primera; el clímax
admite un tercer contraste. Cada cuatro compases hay respuestas rítmicas y
cada ocho, pequeñas cadencias tonales si Armonía variada está activa.
No se cambian las familias elegidas explícitamente en overrides.

El motivo tiene una respuesta B además de A. Lead, contra, arp, ácido y eco
usan ritmos, duraciones y funciones diferentes. En el interior del clímax
el pulso cede espacio al diálogo entre protagonistas, según las rutas y
el límite de voces. Los stabs y la espiral de fondo siguen presentes.

Los cambios de familia pueden llevar un respiro de un tiempo de bajo,
sin retirar el bombo ni sumar FX; se conservan los enlaces de protagonista.
Los picos tienen retirada de grave y reentrada, y el gran enlace final
mantiene sus dos compases. No se alteran clips guardados ni otros estilos.

Demos v7 mantienen las dos semillas diferentes de v6 para comparar el
cambio compositivo sin cambiar la identidad de los temas. El render conserva
la síntesis de referencia y la variante limpia: pads y FX tonales, sin
camas de ruido blanco (el ruido de percusión permanece).

## Minimal · beta 0.240.0

Forma en cuatro arcos locales. Trenza, Inmersión, Materia y Singularidad
son puntos de llegada con reducción de energía a continuación. El segundo
y tercer capítulos presentan motivos propios, y el cuarto recupera A.
Las entradas y los relevos melódicos se resuelven en grupos de 4–16
compases en vez de estirarse a medida que crece el tema. El primer groove
empieza pronto; se conserva la duración total indicada y el ajuste manual
de introducción. Con la opción de un solo clímax se conservan los capítulos
disponibles del recorrido corto.

Regresan los arpegios modales en ráfagas de pocas notas, respuestas de
octava y silencios para el delay. El render de referencia ya no pliega
arpegios, lead, espiral y eco al registro medio. Pulso y bajo mantienen
su registro y la atmósfera permanece tonal, sin camas de ruido blanco.
La configuración de hardware y las rutas MIDI no se sustituyen.

Los demos v8 de 144c permiten evaluar los cuatro arcos con las mismas dos
semillas independientes: `python -m herramientas.demos_darkprog carpeta`.
La opción `--fragmento` exporta sólo 32c desde la entrada del groove
para evaluar el fraseo. No se modifican clips guardados.

## Minimal · beta 0.241.0

Dark y Zen conservan cuatro arcos pero tienen pesos, relevos, células de
bajo y gramáticas de percusión propias. Dark privilegia stabs, ácido y
silencios; Zen alterna arpegios, eco, espiral y lead. El contrapunto
deja de estar siempre de fondo. No se amplía el máximo de voces simultáneas.

El bajo expone una célula e introduce tres respuestas de ritmo, duración
y articulación cada cuatro compases. Con armonía variada activa, el pedal
recibe notas de paso y respuestas tonales; se respetan overrides de bajo.
Cada página de bajo comunica la familia a la batería, que alterna
backbeat, acentos a medio tiempo y síncopas, sin mover el bombo de negras.
Los arpegios breves varían de 2–6 ataques, incluyen semicorcheas y,
fuera de rejilla recta, fusas; dejan espacio real al delay. Registro
melódico moderado y énfasis final contenido. No se añaden camas de ruido.

El render conserva la relación entre alturas del bajo con una única
transposición por pista; las paletas de Dark y Zen tienen distinta
envolvente y filtro, con arpegio corto de tipo cuerda pulsada. Los
demos v9 tienen semillas, BPM, tonalidades y duraciones diferentes.

## Minimal · beta 0.242.0

Cohesión antes que acumulación. La gramática del bajo usa A–B–A–B'
por página, con A reconocible y pequeñas cadencias reservadas al final
de frase. Las máscaras reales de bajo se comparten con la percusión
y con la orquestación melódica, no sólo su nombre de familia.
La batería mantiene apoyos de hats constantes y caja estable por
familia; deja los golpes secundarios para respuestas a los acentos
del bajo. Pulso y stabs se apoyan en esas mismas anclas. Las ráfagas
y las frases se pueden desplazar juntas hasta dos pasos para enganchar
un acento cercano, conservando intervalos, subdivisiones y duraciones.
El objetivo no es que todas las pistas toquen al unísono.

Sin alterar las cuatro secciones narrativas ni el límite de voces.
No se añaden capas. El render de referencia atenúa brevemente el bajo
al comienzo de cada negra, recorta los ecos de ácido y lead, y usa eco
a corchea o corchea con puntillo según el carácter. No se fuerzan CC
ni sidechain en sintetizadores físicos. Los demos v10 usan exactamente
los mismos proyectos y semillas que v9 para facilitar la comparación.

## Minimal · beta 0.243.0

Auditoría de beat: el MIDI v10 ya usaba PPQ 24, ataques en semicorcheas
o fusas y BPM sin deriva. Se corrige la **jerarquía métrica** en vez de
desplazar globalmente frases hacia cualquier primer ataque del bajo.
Un bajo automático conserva un contratiempo de corchea por mitad
activa; los pickups de semicorchea tienen menor velocidad. El final
de nota de bajo queda antes del siguiente kick, salvo overrides de
bajo manual. Las cajas mantienen un apoyo estable por pasaje, el pulso
refuerza las anclas y las ráfagas melódicas vuelven a negras/corcheas
con anticipaciones débiles. La espiral mantiene el ciclo de alturas
sin cruzar la métrica con un segundo reloj, y los FX cortos se apoyan
en subdivisiones de corchea.

En el render, los ecos rítmicos son múltiplos exactos de negra
(1/2 o 3/4 negra), sin desplazamiento de panorama en milisegundos;
no hay delay en la percusión, ni reflexiones libres sobre arps y lead.
Quedan reflexiones difusas sólo para pads/texturas. La opción
`--dry` permite comparar exactamente el mismo MIDI con y sin delay.
La prueba v11 usa rejilla recta, 32c desde el groove, mismas semillas
y BPM de v9–v10. No modifica clips guardados ni programa efectos de hardware.

## Minimal · beta 0.244.0

Laboratorio de seis grooves aprobados: offbeat, trote, rolling,
sincopado, quebrado e híbrido. El módulo puro `goa.grooves_minimal`
conserva los patrones originales sin semilla; con semilla genera
páginas A–B–A–B' (exposición estable, respuestas con pickups).
Las cuatro anclas de corchea permanecen salvo los cortes de fin de
frase del compositor. El bajo no ocupa el ataque del bombo.

Dark y Zen comparten esta biblioteca en sus páginas y contrastes
automáticos, conservando también las células largas Zenon. La semilla
de sección deriva del proyecto y la de batería es independiente;
el acompañamiento varía caja, hats y golpes de respuesta, buscando
huecos del bajo. Se conservan la forma, motivos y límites de voces.
Sin selector de semilla de apoyo independiente en la interfaz aún.
El laboratorio puede probarlo directamente con
`python -m herramientas.laboratorio_minimal carpeta --seed A --seed-apoyo B`.

## Minimal · beta 0.245.0

Biblioteca de acompañamiento: cuatro familias straight aprobadas
(clásico, deep, rolling, mixto; no abierto ni orgánico) y ocho
familias sincopadas. Se elige perfil por seed de batería, página y
función (exposición, tensión, pico). El kick y las anclas de hats
permanecen, la caja puede pasar a medio tiempo y las respuestas
débiles buscan el hueco del bajo. Los perfiles no arman un segundo reloj.
Las cuatro Drums conservan su mapa; las voces extra se distribuyen a
roles del kit cuando están asignados, sin duplicar la capa.
El laboratorio de sonidos usa un kit GM virtual sólo para escuchar,
no modifica los patches de las máquinas. Las demos v12 usan semillas
distintas, 128/144 compases y conservan los cuatro arcos anteriores;
el render reduce resonancias de la capa/ácido/espiral.

## Minimal · beta 0.246.0

Director de enlaces: compara familia de bajo, métrica de batería y
protagonista entre páginas y registra el origen, destino y función
(ascenso, descenso, retirada, retorno o mutación). El beat conserva
su perfil durante dos páginas (8c) de la misma escena, aun si cambia
el bajo. Se prepara cada cambio automático de bajo con respiración,
incluidas las vueltas pares. La percusión anticipa dos ataques reales
del bajo o beat siguiente, respetando su distancia y los huecos.
Los FX anticipan alturas del motivo que entra (o cierran el saliente
en retiradas), con respuesta en el uno; si hay swell nativo, el
anticipo ocurre antes para no superponer mensajes. El motivo, bajo,
bombo y caja originales no se sustituyen; sólo cambia la capa/hat
local del enlace y el FX. Se omite si las transiciones están apagadas
o la escena tiene un ajuste manual. Con ambientación cero no hay
motivo tonal añadido. Requiere pista FX asignada para oír el puente
tonal. Demos v13: mismas seeds y paleta que v12, para comparación.

## Minimal · beta 0.247.0

- Siete capítulos musicales: umbral, ráfagas raga, riff Goa, reposo Chillgressive, espiral, fusión final y coda. Motivos y articulaciones independientes por semilla y estilo; los pads introducen contraste armónico sin recargar el sub.
- Fondo espiral con acentos fractales en varios niveles; en descansos cortos, el eco puede asumirlo sobre los pads largos.
- Bajo y perfil de percusión pueden cambiar cada página de cuatro compases. Cada cambio automático recibe una transición nativa: anticipo de la métrica y motivo entrantes, respirar antes del uno, golpe de sombra y swell tonal, manteniendo las transiciones mayores y los ajustes manuales.
- Se conservan las familias de bajo y percusión aprobadas y las rutas de Estudio.

## Minimal · beta 0.248.0

- Forma «Situaciones sostenidas»: cuatro ideas diferenciadas, con una voz modulable que permanece a lo largo de sus escenas (espiral, acid, arpegio y riff). Rolling con beat straight, contrastes sincopados, offbeat e híbrido/trote. Variación de apoyo cada 4–8c sin sustituir el motivo principal.
- Enlaces reales cuando cambia el groove o la voz secundaria, sin cortar el bajo por una frontera interna que mantiene la misma situación.
- Portal Minimal con pad sostenido en tónica y quinta, y textura consonante; la revisión general de pads se versionará aparte.
- Estudio permite elegir «Anterior · relevos cortos». Metadatos de versión 11 se conservan en forma anterior. El modo nuevo respeta rutas, semillas y overrides de bajo/voz.

## Pads · 0.249.0

Auditoría MIDI con texturas y ambientación desactivadas. El acorde de guía
del motor se calcula con las voces realmente elegidas, incluida la cantidad
de voces, la corrección de quintas nominales alteradas y la apertura.
Las tensiones explícitas (segunda b y cluster) se conservan. El viaje
consulta el pad audible y la raíz del bajo; un pad mudo conserva la guía
teórica. Al cambiar de modo melódico se recalcula el voicing en ligado.

Estudio: «Acompañamiento del pad» (plan v13). Original desactiva el
procesamiento editorial; Cohesivo (por defecto en temas nuevos) conserva
las clases del acorde y permite ajustes de registro. Contextual es optativo
y experimental (pads_contextuales); nunca selecciona otro acorde completo.
Las reparaciones de guía MIDI del motor se aplican en los tres modos.
En un plan nuevo se reconstruyen las ligaduras que atraviesan fronteras
de clips. El acompañamiento automático analiza las notas reales del bajo
y las secuencias por duración de solape. Sólo en modo Contextual y Solo Pad puede sustituir una
voz por un grado cercano si choca persistentemente con el pedal o motivo;
en armonía guiada/viaje conserva las clases del acorde y puede reubicar
una voz a otra octava. No modifica el material de otras pistas, las
progresiones editadas explícitamente ni las ragas. No elimina tensiones
breves deliberadas. Los planes v12 y anteriores mantienen la opción
editorial desactivada al reabrir; los clips congelados no se regeneran.
En las fronteras un clip puede volver a atacar una nota ligada.

En Minimal anterior, los drones de 8c ya no terminan a mitad del tramo
cuando se activa la opción. El render virtual utiliza afinación MIDI
exacta por defecto, con registro real y RNG por pista. Para una comparación
A/B usar --nivel-fijo; --pad-detune recupera el parche de diagnóstico
anterior. No se cambian patches ni afinación física de los sintetizadores.

## Compositor · 0.250.0

El selector contiene estilos efectivos: Goa clásico, New Goa, Goa anterior,
Psytrance clásico/moderno, Chillgressive y Minimal Dark/Zen. Cambiar de
estilo inicia sus valores musicales, conservando seed, formación, afinación,
patches y duración; las curvas de instrumentos se conservan. Los overrides
de escenas se limpian sólo tras confirmar. Los proyectos guardados se
muestran primero; Penumbra conserva su configuración conocida. El preset
Goa épico de Circuit no es equivalente a un preset del compositor.

Una formación sólo carga ajustes de instrumentos, rutas, curvas y mezcla
del kit; los antiguos ajustes musicales del JSON no se borran. Un proyecto
completo sigue recuperando sus opciones. Los compositores especializados
revalidan el reparto al terminar, respetando los arcos y las ventanas
del plan. Con formación reducida y adaptación activada, una página
automática que deba contener voces pero quede completamente vacía puede
recuperar una frase nativa de esa misma página. No se rellenan descansos,
intros, outros, arcos intencionales ni escenas ajustadas a mano. El
diagnóstico de generación indica secciones activas sin roles audibles.

## Compositor · 0.251.0

Con adaptación a instrumentos y «Dar espacio a roles seleccionados»,
los arcos genéricos reservan terreno para el lead (al menos una cima
cuando el reparto lo permite) y contrapunto (una respuesta). El resto
de roles omitidos puede ocupar escenarios donde otra voz ya se repite.
No aumenta el número de capas de la escena ni comparte un canal ocupado.
Las formas autorales Penumbra, Umbral y Paralaje mantienen su reparto.
En las formas nativas (incluido Minimal/Chillgressive), si lead o
contrapunto seleccionados no figuraban en ninguna página, se permite
un relevo de una página de cuatro compases dentro de una sección activa,
sin aumentar densidad ni cambiar bajo/beat. Se respetan las escenas
manuales, ragas, introducciones y descansos. El diagnóstico informa de
roles seleccionados sin notas. Plan v14: planes anteriores conservan
el comportamiento anterior al regenerar, salvo activación explícita;
los clips congelados no se cambian.

### Beta 0.252.0 — Dirección musical estable
- En nuevas composiciones de Estudio, el perfil Goa conserva su bajo y groove frente a las formas narrativas genéricas. Los arcos genéricos seleccionan material del género, no una melodía genérica sustitutiva.
- Registro musical por rol, con desplazamientos de octavas por frase; conserva clases de altura, tiempos, duraciones y velocidades. No sustituye la afinación física del sintetizador. La calibración de Conexiones se importa optativamente al generar, si el desplazamiento de pista es cero.
- Los proyectos previos conservan el modo anterior. Seleccionar Dirección musical → Coherente para generar una nueva versión. Los caracteres son macros nuevas, no reconstrucciones de presets históricos. Ajustes finos siguen disponibles.
- Demos: `python -m herramientas.demos_direccion carpeta` y `python -m herramientas.render_demos_darkprog carpeta/*.mid --midi-exacto --nivel-fijo`. Son síntesis virtual y no emulación de patches hardware.
