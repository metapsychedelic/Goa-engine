// Una pantalla · las secuencias, el bajo y los pads, ordenados por función: Idea, Ritmo, Notas, Toque, Frase, Variar, Escribir,
// Sonido y Modulación. Cada ajuste vive en un solo lugar y se ve solo en los estilos donde de verdad cambia algo.
// NO_ACTUA salió de medir cada ajuste en cada estilo; pruebas/secuencias.py lo vuelve a comprobar en la pantalla.
"use strict";
const NO_ACTUA = {sec: {
  techo: "acido euclidiano goapsy marbles psygoa",
  doble: "goapsy psygoa",
  raga: "acido ambient euclidiano goapsy largas psy_chill psygoa psytrance/piano rolling psytrance/mantra psytrance/pulsos psytrance/espacio",
  ornamentos: "acido ambient euclidiano goapsy largas psy_chill psygoa psytrance/piano rolling psytrance/mantra psytrance/pulsos psytrance/espacio",
  pedal: "ambient arpegio3 goapsy largas marbles psygoa psytrance/auto psytrance/mantra psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/octavas psytrance/piano psytrance/rafaga psytrance/riff clasico/ciclo clasico/acordes",
  frase: "acido ambient arpegio3 euclidiano galope goapsy largas marbles psy_chill psygoa psytrance/piano rolling psytrance/lead psytrance/lead90 psytrance/leadpsy",
  remate: "acido ambient arpegio3 euclidiano galope goapsy largas marbles psy_chill psygoa psytrance/mantra psytrance/lead90 psytrance/leadpsy psytrance/octavas psytrance/piano psytrance/rafaga rolling psytrance/descenso psytrance/arpegio psytrance/pulsos psytrance/espacio psytrance/tresillo",
  ciclo: "acido ambient arpegio3 euclidiano galope goapsy largas marbles psy_chill psygoa psytrance/auto psytrance/mantra psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/octavas psytrance/piano psytrance/rafaga psytrance/riff rolling clasico/pedal clasico/acordes",
  registro: "acido ambient arpegio3 euclidiano galope goapsy largas marbles psy_chill psygoa psytrance/auto psytrance/mantra psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/octavas psytrance/piano psytrance/rafaga psytrance/riff rolling clasico/pedal clasico/acordes",
  variar: "acido ambient arpegio3 euclidiano galope goapsy largas marbles psy_chill psygoa psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/piano rolling",
  huecos: "acido ambient arpegio3 clasico euclidiano galope goapsy largas marbles psy_chill psygoa psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/piano rolling",
  mutacion: "goapsy psygoa",
  mutar_cada: "goapsy psygoa",
  respuesta_par: "goapsy largas psygoa psytrance/piano",
  operadores: "goapsy psygoa psytrance/piano",
  operador_frase: "goapsy psygoa",
  eco: "acido arpegio3 clasico goapsy marbles psygoa psytrance/octavas rolling",
  eco_repeticiones: "acido arpegio3 clasico goapsy marbles psygoa psytrance/octavas rolling",
  eco_caida: "acido arpegio3 clasico goapsy marbles psygoa psytrance/octavas rolling",
  eco_huecos: "goapsy largas psygoa psytrance/mantra psytrance/pulsos",
  tresillo: "psytrance/mantra psytrance/pulsos",
  mutacion_ritmo: "goapsy psygoa",
  dejavu: "goapsy psygoa",
  dejavu_valor: "goapsy psygoa psytrance/lead psytrance/lead90 psytrance/leadpsy",
  dejavu_largo: "goapsy psygoa psytrance/lead psytrance/lead90 psytrance/leadpsy",
  dejavu_cambio: "goapsy psygoa",
  dejavu_que: "goapsy psygoa",
  caracter: "acido ambient arpegio3 clasico goapsy largas marbles psygoa psytrance/auto psytrance/mantra psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/octavas psytrance/piano psytrance/rafaga psytrance/riff",
  inercia: "acido ambient arpegio3 clasico goapsy largas marbles psygoa psytrance/auto psytrance/mantra psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/octavas psytrance/piano psytrance/rafaga psytrance/riff",
  arpegio: "acido ambient clasico euclidiano galope goapsy largas marbles psy_chill psygoa psytrance/auto psytrance/mantra psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/octavas psytrance/piano psytrance/rafaga psytrance/riff rolling",
  acido_estricto: "ambient arpegio3 clasico euclidiano galope goapsy largas marbles psy_chill psygoa psytrance/auto psytrance/mantra psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/octavas psytrance/piano psytrance/rafaga psytrance/riff rolling",
  marbles_dispersion: "acido ambient arpegio3 clasico euclidiano galope goapsy largas psy_chill psygoa psytrance/auto psytrance/mantra psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/octavas psytrance/piano psytrance/rafaga psytrance/riff rolling",
  marbles_sesgo: "acido ambient arpegio3 clasico euclidiano galope goapsy largas psy_chill psygoa psytrance/auto psytrance/mantra psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/octavas psytrance/piano psytrance/rafaga psytrance/riff rolling",
  marbles_notas: "acido ambient arpegio3 clasico euclidiano galope goapsy largas psy_chill psygoa psytrance/auto psytrance/mantra psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/octavas psytrance/piano psytrance/rafaga psytrance/riff rolling",
  poli_ritmo: "marbles",
  poli_notas: "goapsy psygoa psytrance/riff",
  poli_avance: "acido arpegio3 clasico goapsy marbles psygoa psytrance/octavas rolling",
  semitono: "goapsy psygoa psytrance/mantra psytrance/pulsos",
  semitono_vecina: "goapsy psygoa psytrance/mantra psytrance/pulsos",
  velocidad: "goapsy psygoa",
  acento: "acido goapsy marbles psygoa",
  gate_random: "goapsy psygoa psytrance/mantra psytrance/pulsos",
  vel_random: "goapsy psygoa",
  swing: "goapsy psygoa psytrance/mantra psytrance/pulsos",
  slide: "goapsy psygoa",
  acentos: "goapsy psygoa",
  acentos_ciclo: "goapsy psygoa",
  acentos_octava: "goapsy psygoa",
  saltos: "goapsy psygoa",
  repeticion: "goapsy psygoa",
  fusas: "goapsy psygoa psytrance/piano",
  fusas_frase: "goapsy psygoa psytrance/piano",
  largas: "acido ambient arpegio3 clasico goapsy largas marbles psygoa psytrance/mantra psytrance/lead psytrance/octavas rolling psytrance/pulsos",
  posicion: "goapsy psygoa psytrance/mantra psytrance/lead psytrance/lead90 psytrance/leadpsy",
  gestos: "acido ambient euclidiano goapsy largas marbles psy_chill psygoa psytrance/lead psytrance/lead90 psytrance/leadpsy psytrance/espacio psytrance/mantra psytrance/pulsos psytrance/tresillo",
  gate: "goapsy psygoa psytrance/mantra",
  armonia: "psytrance/lead psytrance/lead90 psytrance/leadpsy"}, bajo: {
  filtro_nota: "sub",
  movimiento: "sub",
  sube: "dub sub goa90_alta",
  swing: "sub goa90_grave",
  slide: "dub sub",
  acentos: "goa90 goa90_303 goa90_lsd goa90_mezcla goa90_var goa90_capas goa90_grave goa90_alta",
  fantasmas: "dub sub",
  remates: "sub",
  remate_final: "sub goa90_303 goa90_lsd goa90_mezcla goa90_var goa90_capas goa90_grave goa90_alta",
  remate_var: "goa90_303 goa90_lsd goa90_mezcla goa90_var sub goa90_capas goa90_grave goa90_alta",
  remate_rango: "dub goa90_303 goa90_lsd goa90_mezcla goa90_var sub goa90_capas goa90_grave goa90_alta",
  remate_largas: "dub galope goa90_303 goa90_lsd goa90_mezcla goa90_var sub zenon goa90_capas goa90_grave goa90_alta",
  remate_largo: "dub galope goa90_303 goa90_lsd goa90_mezcla goa90_var sub zenon goa90_capas goa90_grave goa90_alta",
  remate_marca: "dub goa90_303 goa90_lsd goa90_mezcla goa90_var sub goa90_capas goa90_grave goa90_alta",
  fusas: "dub sub goa90_grave",
  remates_pack: "dub galope goa90 goa90_303 goa90_lsd goa90_mezcla goa90_var offbeat saltado sincopado sub trote zenon goa90_capas goa90_grave goa90_alta",
  ciclo: "dub sub goa90_alta",
  arco: "chillgressive dub fullon galope goa90 goa90_303 goa90_lsd goa90_mezcla goa90_var goa90_capas goa90_alta tresillo offbeat rolling saltado sincopado sub trote",
  arco_alto: "chillgressive dub fullon galope goa90 goa90_303 goa90_lsd goa90_mezcla goa90_var goa90_capas goa90_alta tresillo offbeat rolling saltado sincopado sub trote",
  bend_rango: "chillgressive dub fullon galope goa90 goa90_303 goa90_lsd goa90_mezcla goa90_var goa90_capas goa90_alta tresillo offbeat rolling saltado sincopado sub trote",
  caida: "chillgressive dub fullon galope goa90 goa90_303 goa90_lsd goa90_mezcla goa90_var goa90_capas goa90_grave goa90_alta tresillo offbeat rolling saltado sincopado sub trote",
  zenon: "goa90_capas goa90_grave goa90_alta tresillo chillgressive dub fullon galope goa90 goa90_303 goa90_lsd goa90_mezcla goa90_var offbeat rolling saltado sincopado sub trote",
  frase: "sub",
  en_armonia: "dub offbeat sub",
  nota_uno: "chillgressive dub fullon galope offbeat rolling saltado sincopado sub trote zenon",
  aires: "sub",
  gate: "sub"}};

const Ajustes = (() => {
const {tarj, sel, des, si, txt, num, fila, rot, chip, cadena, mut, cam} = Paneles.piezas, {val, P} = Paneles;
const OCT = [2, 3, 4, 5, 6, 8, 12, 16];
// clave: [rótulo, valor de fábrica, tipo, ayuda, de quién depende]. Tipo: "%" (0 a 100), ["%", máx], [mín, máx], "si" o una lista.
const COM = {
  dejavu: ["Déjà vu", false, "si", "Recuerda lo que sonó: repite o trae material nuevo"], dejavu_valor: ["Repetir ↔ nuevo", .5, "%", "", "dejavu"], dejavu_largo: ["Largo del recuerdo", 4, [1, 16], "En compases", "dejavu"],
  dejavu_cambio: ["Cuánto cambia lo nuevo", .4, "%", "", "dejavu"], dejavu_que: ["Recuerda", "ambos", [["ambos", "Notas y ritmo"], ["notas", "Solo notas"], ["ritmo", "Solo ritmo"]], "", "dejavu"],
  swing: ["Swing", 0, ["%", 50]], slide: ["Ligadas (slide)", 0, "%", "Notas que se pisan con la siguiente: deslizan si el patch tiene glide"], vel_random: ["Fuerza al azar", 0, "%"], acentos: ["Acentos", 0, "%", "Cuántas notas van acentuadas"]};
const SEC = Object.assign({}, COM, {
  pulso: ["Velocidad", 1, [[1, "Normal"], [2, "½"], [4, "¼"], [8, "⅛"]]], posicion: ["Dónde cae", "todos", [["onbeat", "En el tiempo"], ["offbeat", "Fuera del tiempo"], ["todos", "En todos los pasos"], ["desplazado", "Desplazado"]]],
  corrimiento: ["Corrida", 0, [0, 15], "Entra esos pasos más tarde"], tresillo: ["Tresillo", 0, "%", "De semicorcheas a tres notas por tiempo"], huecos: ["Huecos", 0, "%"], repeticion: ["Redobles", 0, "%", "Notas que se repiten rápido"],
  turno: ["Toca en", "", [["", "Todos los compases"], ["impares", "Los impares"], ["pares", "Los pares"], ["frase", "Uno sí, uno no por frase"], ["remate", "Solo el remate"], ["dos", "Dos sí, dos no"], ["dos_b", "Dos no, dos sí"]]],
  poli: ["Polirritmia", false, "si", "El ritmo y la melodía dan la vuelta cada uno con su largo"], poli_ritmo: ["Largo del ritmo", 16, [1, 64], "En semicorcheas", "poli"], poli_notas: ["Largo de la melodía", 5, [1, 32], "En notas", "poli"], poli_avance: ["Avanza por", "nota", [["nota", "Nota tocada"], ["paso", "Paso"]], "", "poli"],
  eco: ["Eco", "no", [["no", "Sin eco"], ["1/8", "1/8"], ["3/16", "3/16"], ["1/4", "1/4"], ["3/8", "3/8"]], "Notas que se repiten más suaves, como un delay"], eco_repeticiones: ["Repeticiones", 2, [1, 4], "", "eco"], eco_caida: ["Cuánto baja", .4, ["%", 90], "", "eco"], eco_huecos: ["Solo en los huecos", true, "si", "", "eco"],
  techo: ["Nota más alta", 127, [36, 127], "Lo que pase de ahí baja una octava. 127: sin techo"], saltos: ["Saltos de octava", 0, "%"], relacion: ["Parte desde", "unisono", [["unisono", "La tónica"], ["tercera", "La tercera"], ["quinta", "La quinta"], ["octava", "La octava"]]], registro: ["Registro", 2, [1, 3], "Octavas que recorre"],
  doble: ["Segunda voz", "", [["", "Sin"], ["tercera", "A la tercera"], ["cuarta", "A la cuarta"], ["quinta", "A la quinta"], ["sexta", "A la sexta"], ["octava", "A la octava"]]], recorrido: ["Orden de las notas", "adelante", [["adelante", "Como están"], ["atras", "Al revés"], ["pendulo", "Ida y vuelta"], ["pendulo_ext", "Ida y vuelta, repite puntas"], ["caminata", "Caminata"], ["azar", "Al azar"], ["azar_paso", "Azar por paso"]]],
  pedal: ["Vuelve a la raíz", .5, "%"], deslices: ["Deslices de notas", 0, "%", "Cambia notas por su vecina"], raga: ["Adornos de raga", "", [["", "Sin adornos"], ["bhairav", "Bhairav"], ["bhairavi", "Bhairavi"], ["todi", "Todi"], ["marwa", "Marwa"], ["hijaz", "Hijaz"]]], ornamentos: ["Cuánto adorna", .5, "%", "Cambia algunas raíces por la vecina que esa raga hace cantar. Siempre en la escala que suena", "raga"],
  escala_color: ["Su propia escala", "", [["", "La del tema"], ["raga:hijaz", "Hijaz"], ["raga:bhairav", "Bhairav"], ["raga:bhairavi", "Bhairavi"], ["raga:todi", "Todi"], ["raga:marwa", "Marwa"], ["doble_armonica", "Doble armónica"], ["persa", "Persa"], ["enigmatica", "Enigmática"], ["locrio", "Locrio"], ["octatonica", "Octatónica"]]], semitono: ["♭2 sobre la raíz", 0, "%", "El medio tono Goa"], semitono_vecina: ["♭2 solo de paso", false, "si", "", "semitono"],
  gate_random: ["Largo al azar", 0, "%"], largas: ["Notas largas", 0, "%"], velocidad: ["Fuerza", 96, [1, 127]], acento: ["Fuerza del acento", 124, [1, 127]], acentos_ciclo: ["Acento cada", 0, [[0, "Como viene"], ...OCT.map((n) => [n, `${n} pasos`])]], acentos_octava: ["Octava en el acento", 0, "%", "Los acentos saltan a la octava", "acentos|acentos_ciclo"],
  gestos: ["Vida de la frase", .5, "%", "Cuánto cambia cada compás"], respuesta_par: ["Responde en el compás par", 0, "%"], mutacion: ["Muta las notas", 0, "%", "La secuencia va cambiando sola"], mutacion_ritmo: ["Muta el ritmo", 0, "%"], mutar_cada: ["Muta cada", 8, [[1, "1 compás"], [2, "2 compases"], [4, "4 compases"], [8, "8 compases"], [16, "16 compases"]], "", "mutacion|mutacion_ritmo"],
  cierre: ["Cómo remata", "", [["", "Como lo deja el estilo"], ["auto", "Va cambiando (la seed)"], ["acerca", "Sus notas se acercan"], ["corrida", "Corrida"], ["intercalada", "Intercalada con la raíz"], ["redoble", "Redoble"], ["larga", "Nota larga"], ["caida", "Cae desde la octava"], ["raga", "Frase de la raga (Hijaz si no hay otra)"]], "La figura con que cierra cada frase de la escena, hecha con su registro, su largo y su fuerza"],
  cierre_a: ["Dónde resuelve", "pregunta", [["pregunta", "Pregunta y respuesta"], ["tonica", "En la raíz del acorde"], ["quinta", "En la quinta"], ["tension", "En tensión (♭2)"]], "Pregunta y respuesta: una frase queda abierta y la siguiente resuelve", "cierre"], cierre_frase: ["Frase de", 4, [[1, "1 compás"], [2, "2 compases"], [4, "4 compases"], [8, "8 compases"]], "", "cierre"], cierre_largo: ["Cuánto dura", 8, [[4, "1 tiempo"], [8, "2 tiempos"], [12, "3 tiempos"], [16, "Todo el compás"]], "", "cierre"], cierre_cuanto: ["En cuántas frases", 1, "%", "", "cierre"], cierre_final: ["Antes del cambio", true, "si", "Cierra también el último compás, aunque la escena no dure frases completas", "cierre|operadores|fusas"],
  operadores: ["Varía al final", 0, "%", "En cuántas frases cambia el motivo al cerrar"], fusas: ["Remata en fusas", 0, "%", "En cuántas frases"], fusas_frase: ["Varía o va en fusas cada", 4, [[2, "2 compases"], [4, "4 compases"], [8, "8 compases"], [16, "16 compases"]], "Cada cuánto varía o remata", "operadores|fusas"], frase: ["La figura dura", 2, [[2, "2 compases"], [4, "4 compases"]]], remate: ["Cambia la respuesta", .5, "%", "Cuánto cambia la segunda mitad de la figura"],
  caracter: ["Carácter", "", [["", "Neutro"], ["goa", "Goa"], ["fullon", "Full-on"], ["dark", "Dark"], ["progresivo", "Progresivo"]]], inercia: ["Inercia", 0, "%", "Tiende a seguir en la misma dirección"], ciclo: ["Ciclo de", 0, [[0, "Lo elige la seed"], [3, "3"], [5, "5"], [6, "6"], [7, "7"]]], variar: ["Variedad de la figura", 0, "%"], acido_estricto: ["Ácido estricto", false, "si", "Solo raíz, octava y ♭2"],
  marbles_dispersion: ["Dispersión", .5, "%"], marbles_sesgo: ["Grave ↔ agudo", .5, "%"], marbles_notas: ["Cuántas suenan", 1, "%"], arpegio: ["El arpegio", "tres", [["tres", "De tres notas"], ["variado", "Variado: de 3, 4 y 6"]], "De tres: un ciclo de tres notas que corre contra el 4/4"]});
const BAJO = Object.assign({}, COM, {
  aires: ["Silencios", 0, "%", "Tiempos completos que calla, distintos en cada seed"], fantasmas: ["Notas fantasma", 0, "%"], movimiento: ["Movimiento", .3, "%", "Cuánto se aleja de la raíz"], transponer: ["Transponer, grados", 0, [-7, 7]], sube: ["Notas que suben", 0, "%", "De la raíz a un paso, a la quinta y hasta la octava"], alto_max: ["Hasta dónde sube", 24, Controles.ALTOS, "La nota más alta que toca el bajo sobre la raíz. Lo que el estilo, Movimiento, Notas que suben o los remates lleven más arriba queda en esa nota, o en la más cercana de la escala por debajo"], ciclo: ["Ciclo de alturas", 0, [[0, "Sin ciclo"], [5, "De 5 notas"], [7, "De 7 notas"]], "El ritmo queda igual y las notas de la raíz rotan por 5 o 7 alturas: caen distinto en cada compás"],
  zenon: ["Nota larga", 0, "%", "En cuántas frases la mitad del penúltimo compás es una sola nota larga"], caida: ["Cuánto cae", 0, [0, 24], "Semitonos que cae esa nota, con pitch bend", "zenon"], arco: ["Arco de altura", 0, "%", "Cuántas notas de más de 2 pasos suben y vuelven, con pitch bend"], arco_alto: ["Cuánto sube", 12, [1, 24], "En semitonos", "arco"], bend_rango: ["Pitch bend del sinte", 12, [1, 24], "El rango que tiene puesto el sinte del bajo, en semitonos", "arco|caida"],
  porta: ["Portamento", false, "si", "Prende el glide del sinte (CC 65): se oye entre notas ligadas"], porta_tiempo: ["Tiempo del glide", 30, [0, 127], "CC 5", "porta"],
  filtro: ["El filtro se abre solo", false, "si", "Mueve el corte del sinte del bajo a lo largo de la escena. Si pones un filtro en Sonido, una curva o una modulación en ese control, mandan ellos"], filtro_forma: ["Cómo se mueve", "sube", [["sube", "Se abre y vuelve a partir"], ["ola", "Se abre y se cierra"]], "", "filtro"], filtro_ciclo: ["En cuánto", 32, [[4, "4 compases"], [8, "8 compases"], [16, "16 compases"], [32, "32 compases"], [64, "64 compases"]], "", "filtro"], filtro_min: ["Desde", 25, [0, 127], "", "filtro"], filtro_max: ["Hasta", 100, [0, 127], "", "filtro"], filtro_nota: ["Golpe en cada nota", .5, "%", "Cuánto salta el filtro en el ataque de cada nota", "filtro"],
  velocidad: ["Fuerza", 100, [1, 127]], evolucion: ["Evoluciona", 0, "%"], mutar_cada: ["Cambia cada", 4, [[1, "1 compás"], [2, "2 compases"], [4, "4 compases"], [8, "8 compases"], [16, "16 compases"]], "", "evolucion"], sigue_lead: ["Acentos del lead", 0, "%"], en_armonia: ["Evita choques", false, "si", "Lo que choca con los sintes va a la raíz o la quinta"],
  remates: ["Remata", true, "si", "Cierra cada frase de la escena con las figuras propias de este estilo de bajo"], remate_final: ["Antes del cambio", true, "si", "Remata también en el último compás, aunque la escena no dure frases completas", "remates"], frase: ["Frase de", 4, [[1, "1 compás"], [2, "2 compases"], [4, "4 compases"], [8, "8 compases"]]], remate_var: ["Variación", .3, "%", "", "remates"], remate_rango: ["Hasta", "octava", [["quinta", "La quinta"], ["octava", "La octava"]], "", "remates"], remates_pack: ["De los packs", 0, "%", "", "remates"], remate_largas: ["Nota larga", 0, "%", "", "remates"], remate_largo: ["Largo de esa nota", .75, "%", "", "remate_largas"], remate_marca: ["Marcado", 1, "%", "", "remates"], fusas: ["En fusas", 0, "%"]});
BAJO.vel_random = ["Fuerza al azar", .1, "%"]; BAJO.acentos = ["Acentos", .2, "%"];
const PADS = {textura: ["Textura", "acordes", [["acordes", "Acordes"], ["nota", "Una nota"], ["raiz_acorde", "Raíz y acorde"]]], voces: ["Voces", 4, [2, 6]], apertura: ["Apertura", "abierta", [["cerrada", "Cerrada"], ["abierta", "Abierta"], ["amplia", "Amplia"]]], profundo: ["Pad grave", false, "si", "Voces juntas, una octava abajo"], drone: ["Nota pedal", false, "si", "Una nota que no se mueve debajo"],
  variacion: ["Acordes sorpresa", .15, "%", "Cuántas veces el pad cambia un acorde de la progresión por uno emparentado. En 0 toca siempre el que pusiste"], suspensiones: ["Suspensiones", .3, "%", "En cuántos cambios de acorde"], pulso: ["Pulso", 0, [[0, "Sostenido"], [1, "Cada paso"], [2, "Corcheas"], [4, "Negras"], [8, "Blancas"]]], ritmo: ["Forma del pulso", "euclides", [["euclides", "Repartido"], ["stabs", "Stabs"]], "", "pulso"], golpe: ["Largo del golpe", .35, "%", "", "pulso"],
  ataque: ["Al cambiar de acorde", "ligado", [["ligado", "Liga lo común"], ["reatacar", "Ataca todo"]]], rasgueo: ["Entrada escalonada", 1, [0, 24], "Pulsos entre voz y voz"], velocidad: ["Fuerza", 80, [1, 127]]};
const cual = (r) => { const c = r.control || {}, e = r.estilo; return e === "clasico" ? "clasico/" + (c.figura || "auto") : e !== "psytrance" ? (["biblioteca", "acidotd3", "flauta"].includes(e) ? "goapsy" : e) : c.figura === "melodia" ? "psytrance/lead" + ({noventa: "90", psy: "psy"}[c.lead_tipo] || "") : "psytrance/" + (c.figura || "auto"); };
const MEDIDAS = ["auto", "riff", "rafaga", "octavas", "mantra", "piano", "lead", "lead90", "leadpsy", "descenso"];
// Estos bajos no dejan lugar para una nota fantasma mientras suenen completos: aparece al bajar la densidad o con «Silencios».
const LLENOS = "rolling fullon chillgressive goa90_303 goa90_capas goa90_alta".split(" ");
const actua = (t, k, r) => { if (t === "bajo" && k === "fantasmas" && LLENOS.includes(r.estilo) && (r.dens ?? 100) >= 100 && !(r.control || {}).aires) return false; const l = ((NO_ACTUA[t] || {})[k] || "").split(" "), c = cual(r), [e, g] = c.split("/"); return !(l.includes(c) || l.includes(e) || (e === "psytrance" && !MEDIDAS.includes(g) && l.includes("psytrance/auto"))); };
const escrita = (r) => r.estilo === "roll" && !!(r.extra || {}).pasos;

// Un control a partir de su ficha. Lo que depende de otro apagado se ve, pero en gris.
function control(t, k, r) {
  // El Sub toca solo la raíz: lo único que lo hace subir es «Evoluciona».
  const [n, def, tipo, ti, de0] = {sec: SEC, bajo: BAJO, pads: PADS}[t][k], de = k === "alto_max" && r.estilo === "sub" ? "evolucion" : de0, c = r.control || {}, v = c[k] ?? def, pone = (x) => P("control." + k, x);
  const h = tipo === "si" ? si(n, v, pone, ti) : tipo === "%" || tipo[0] === "%" ? des(n, Math.round(v * 100), tipo === "%" ? 100 : tipo[1], (x) => pone(x / 100), "%", 0, ti) : Array.isArray(tipo[0]) ? sel(n, v, tipo.some((x) => x[0] === v) ? tipo : [...tipo, [v, String(v)]], pone, ti) : num(n, v, tipo[0], tipo[1], pone, ti);
  h.dataset.k = k; const F = {sec: SEC, bajo: BAJO, pads: PADS}[t];
  if (de && !de.split("|").some((d) => { const x = c[d] ?? F[d][1]; return x && x !== "no"; })) { h.classList.add("espera"); h.title = `Actúa cuando «${F[de.split("|")[0]][0]}» está puesto`; h.querySelectorAll("input,select").forEach((x) => { x.disabled = true; }); }
  return h;
}
function grupo(t, r, titulo, claves, w = 285, antes = [], o = {}) {
  const hs = [...antes, ...claves.split(" ").filter((k) => k && actua(t, k, r)).map((k) => control(t, k, r))].filter(Boolean); if (!hs.length) return "";
  const c = o.c || Math.ceil(hs.length / 4); return tarj(titulo, w * c, hs, c, o.r || 118, {filas: o.filas});
}
const tipoDe = (f) => (["bajo", "pads", "otro"].includes(f.tipo) ? f.tipo : "sec");
// Con notas fijas, lo que generaría otra cosa se guarda: solo queda lo que actúa sobre ellas.
// Al fijar sus notas, su escala propia y cómo se apoya en los acordes van con ellas (lo mismo que `obra.como_sigue`): suena igual.
const colorDe = (q) => {
  if (q.fijo) { const {color, guiada, anticipa, manos} = q.fijo.contexto || {}; return {...(color ? {color} : {}), ...(guiada ? {guiada} : {}), ...(anticipa ? {anticipa} : {}), ...(manos ? {manos} : {})}; }
  const c = q.r.control || {}, sigue = !escrita(q.r) && !["roll", "biblioteca", "goapsy", "psygoa", "acidotd3", "flauta"].includes(q.r.estilo) && c.figura !== "melodia";
  return {...(c.escala_color ? {color: c.escala_color} : {}), ...(sigue ? {guiada: true, ...(c.cierre ? {} : {anticipa: true})} : {})};
};
const fijo = (q) => !!q.fijo && !U.sel;
const aviso = (q, r) => (fijo(q) ? el("div", {className: "avi"}, [mut("Estas notas vienen fijas (traídas, tocadas o elegidas en Variar). Densidad, Largo, Octava, Motivo y Ámbito las ajustan; para lo demás hay que volver a generar."), bt("Generar de nuevo", () => cam(() => soltarFijo(q)), {id: "suelta", title: "Las de ahora quedan en Variar → Lo que ya sonó"})]) : escrita(r) ? el("div", {className: "avi"}, [mut("Esta secuencia está escrita paso a paso. Lo que genera notas no actúa sobre ella."), bt("Abrir los pasos", () => { U.pag[FI().tipo] = "escribir"; todo(); })]) : "");
const libre = (q, r) => !fijo(q) && !escrita(r) && FI().tipo !== "otro";

// ---- Idea: qué toca ----
function lugar() { const s = S(); return (Controles.PERFILES.find((x) => x[0] === s.tipo) || [s.energia < .3 ? "intro" : s.energia < .6 ? "groove" : s.energia < .85 ? "drop" : "climax"])[0]; }
function idea(f, q, s, p) {
  const r = efe(), t = tipoDe(f), sec = t === "sec", m = manos(q), figs = {clasico: "figura_clasico", psytrance: "figura_psy"}[r.estilo], per = U.perfil || lugar(), pone = (e, fig, lt) => cam(() => {
    pon("estilo", e); pon("extra", {}); const c = Object.assign({}, U.sel ? {} : q.r.control, {figura: fig || "auto"}); if (fig === "melodia") c.lead_tipo = lt || "auto"; if (fig === "piano") c.posicion = "todos"; pon("control", c); if (!U.sel && fig === "melodia") { const n = Math.max(lt === "noventa" ? 32 : 16, q.r.comp || 0); q.r.comp = n > s.compases ? 0 : n; }
  }), es = (e, fig, lt) => r.estilo === e && (!fig || (r.control || {}).figura === fig) && (fig !== "melodia" || (lt || "") === (["noventa", "psy"].includes((r.control || {}).lead_tipo) ? r.control.lead_tipo : ""));
  return cadena(tarj(U.sel ? "Seed del tramo" : "Seed", 270, [fila(bt("Otra seed", otraSeed, {className: "p", title: "G", disabled: q.lock, id: "otra"}), bt(q.lock ? "Abrir candado" : "Candado", () => cam(() => { q.lock = !q.lock; }), {sel: q.lock, title: "Con candado, ninguna idea nueva la cambia"})), fila((q.hist || []).length ? bt("↶ La anterior", () => Paneles.vuelveIdea(q, q.hist.length - 1), {title: "La idea de antes, con lo tuyo", id: "ant"}) : mut("Cada seed que cambies queda en Variar.")),
      txt("Seed", val("seed"), (v) => v && P("seed", v), {maxLength: 20}), rot("A mano", m ? [el("span", {className: "mano", textContent: `${m} ${m > 1 ? "notas" : "nota"}`}), bt("Soltar", () => cam(() => { recordar(q); q.ed = {}; for (const x of q.tm) x.ed = {}; }), {title: "Quita tus retoques y deja solo lo generado"})] : [mut("nada todavía")])], 1, 50),
    sec ? tarj("Estilo", 450, [el("div", {className: "f"}, Controles.INTENCIONES.map(([n, e, fig, lt]) => chip(n, es(e, fig, lt), () => pone(e, fig, lt), {id: "in-" + n.replace(/\W/g, "")}))), el("div", {className: "fs", style: {"--c": 2, "--r": "50px", marginTop: "4px"}}, [sel("Todos", val("estilo"), val("estilo") === "roll" ? [["roll", "Step sequencer"], ...Controles.estilos(f.id)] : Controles.estilos(f.id), (v) => cam(() => { pon("estilo", v); if (!U.sel) q.r.extra = {}; })), figs ? sel("Figura", (r.control || {}).figura || "auto", [["auto", "La elige la seed"], ...((E.opciones.secuencia || {})[figs] || []).map((x) => [x, x === "melodia" ? "lead" : x])], (v) => P("control.figura", v)) : ""].filter(Boolean))], 1, 60, {libre: true})
      : t === "bajo" ? tarj("Estilo", 330, [el("div", {className: "f"}, Controles.estilos(f.id).map(([e, n]) => chip(n, r.estilo === e, () => P("estilo", e), {id: "in-" + e})))], 1, 60, {libre: true}) : t === "pads" ? tarj("Acorde", 330, [el("div", {className: "f"}, Controles.estilos(f.id).map(([e, n]) => chip(n, (r.estilo || "") === e, () => P("estilo", e), {id: "in-" + (e || "auto")})))], 1, 60, {libre: true}) : "",
    ...(t === "bajo" ? moduloBajo(q, s, r, libre(q, r)) : []),
    libre(q, r) ? propios(f, q, r, t) : "",
    ...(sec ? moduloSint(q, s, r, libre(q, r)) : []),
    sec && !fijo(q) ? tarj("Pedir una idea", 250, [sel("Para", per, Controles.PERFILES, (v) => { U.perfil = v; todo(); }), fila(bt("Otra idea", () => Paneles.idea("seccion", per), {disabled: r.estilo === "roll", title: "Una seed que suene a esa sección"})), fila(bt("Otro ritmo", () => Paneles.idea("ritmo", per), {disabled: r.estilo === "roll", title: "Las mismas notas con otro ritmo"}), bt("🎲 Todo", () => Paneles.idea("todo", per), {title: "Estilo, figura y ritmo al azar"}))], 1, 50) : "",
    sec ? Paneles.molde(f, q) : "", Paneles.favs(f, q));
}
// Lo que solo tiene ese estilo: los especialistas de Gemini, los leads, el piano, los moldes…
// ---- El módulo del bajo: sus alturas a la vista, los cierres de cada frase y lo suyo, junto ----
const GRADO = ["raíz", "♭2", "2", "♭3", "3", "4", "♭5", "5", "♭6", "6", "♭7", "7"];
const cierraBajo = (q, r, s) => { const c = r.control || {}, n = c.frase || 4, si = q && !fijo(q) && !escrita(r) && r.estilo !== "roll" && r.estilo !== "sub" && c.remates !== false; return {largo: Math.max(4, n), en: (b) => si && ((n > 1 && (b + 1) % n === 0) || (c.remate_final !== false && b === s.compases - 1))}; };
function moduloBajo(q, s, r, l) {
  return [lienzo("El bajo, frase por frase", "Alturas del bajo, frase por frase"),
    ...(l ? [grupo("bajo", r, "Alturas", "alto_max movimiento sube ciclo transponer", 270), grupo("bajo", r, "Remates del bajo", "remates frase remate_final fusas remate_var remate_rango remates_pack remate_marca remate_largas remate_largo", 290, [], {c: 2, filas: 5, r: 150}),
      grupo("bajo", r, "Variación", "evolucion mutar_cada", 260), grupo("bajo", r, "Filtro automático", "filtro filtro_forma filtro_ciclo filtro_min filtro_max filtro_nota", 290, [], {c: 2, filas: 3, r: 150}), grupo("bajo", r, "Notas largas y glide", "zenon caida arco arco_alto bend_rango porta porta_tiempo", 270)] : [])];
}
function lienzo(titulo, rotulo) {
  const cv = el("canvas", {id: "cv-modbajo", style: {width: "100%", height: "188px", display: "block", cursor: "pointer"}, title: "Arriba, la frase con sus alturas. Abajo, el cierre de cada frase: toca uno para verlo"});
  cv.setAttribute("role", "img"); cv.setAttribute("aria-label", rotulo);
  cv.onclick = (e) => { const z = cv.zonas || [], b = cv.getBoundingClientRect(), x = e.clientX - b.left, k = z.find(([a, c]) => x >= a && x < c); if (k && e.clientY - b.top > 118) { U.frBajo = k[2]; pintaBajo(); } };
  return tarj(titulo, 620, [cv], 1, 188, {filas: 1});
}
// El de las secuencias: la frase con sus alturas y cómo remata y resuelve, con cualquier estilo.
const cierraSec = (q, r, s) => { const c = r.control || {}, si = q && !fijo(q) && !escrita(r) && !!(c.cierre || c.operadores || c.fusas), n = c.cierre ? c.cierre_frase || 4 : c.fusas_frase || 4; return {largo: Math.max(4, n), en: (b) => si && ((b + 1) % n === 0 || (c.cierre_final !== false && b === s.compases - 1))}; };
function moduloSint(q, s, r, l) {
  return [lienzo("La secuencia, frase por frase", "Alturas de la secuencia, frase por frase"), ...(l ? [grupo("sec", r, "Remate y resolución", "cierre cierre_a cierre_frase cierre_largo cierre_cuanto cierre_final operadores fusas fusas_frase", 310, [], {c: 2, filas: 5, r: 150})] : [])];
}
function pintaBajo() {
  const c = $("cv-modbajo"); if (!c || !c.clientWidth) return; const s = S(), f = FI(), q = Q(), [g, w] = CV(c), ns = (V[`${s.id}|${f.id}`] || {}).n || [], r = efe(), {largo, en} = (f.tipo === "bajo" ? cierraBajo : cierraSec)(q, r, s);
  const F1 = '12px "IBM Plex Sans",sans-serif', IZ = 62, col = "#b9a6ff", rem = "#f2b866", ton = NOTA.indexOf(T.casa.tonica), gr = (n) => GRADO[(((n - ton) % 12) + 12) % 12], tot = Math.ceil(s.compases / largo);
  g.font = F1; g.fillStyle = "#aea8c8"; if (!ns.length) { g.fillText("Sin notas todavía.", 6, 20); return; }
  const k = Math.min(U.frBajo || 0, tot - 1), b0 = k * largo, nb = Math.min(largo, s.compases - b0), W = (w - IZ) / nb, H = 108, X = (t) => IZ + (t / 96 - b0) * W, dela = ns.filter(([t]) => t >= b0 * 96 && t < (b0 + nb) * 96), alt = [...new Set(dela.map((n) => n[1]))].sort((a, b) => a - b), fh = Math.min(17, H / Math.max(1, alt.length)), Y = (n) => H - (alt.indexOf(n) + 1) * fh;
  for (let b = b0; b < b0 + nb; b++) { if (en(b)) { g.fillStyle = "#f2b86618"; g.fillRect(X(b * 96), 0, W, H + 6); g.fillStyle = rem; g.fillText("remate", X(b * 96) + 4, 11); } g.fillStyle = "#443e63"; g.fillRect(X(b * 96), 0, 1, H + 6); }
  let uy = 999; for (const n of alt) { g.fillStyle = "#2a2640"; g.fillRect(IZ, Y(n) + fh - 1, w - IZ, 1); if (uy - Y(n) >= 12) { g.fillStyle = "#aea8c8"; g.fillText(`${NOTA[n % 12]}${Math.floor(n / 12) - 1} ${gr(n)}`, 2, Y(n) + fh / 2 + 4); uy = Y(n); } }
  const pone = (lista, x0, esc, y, alto, cr) => { for (const [t, n, v, d] of lista) { g.fillStyle = cr ? rem : col; g.globalAlpha = .45 + .55 * v / 127; g.fillRect(x0(t), y(n), Math.max(2, d * esc - 1), alto); } g.globalAlpha = 1; };
  for (let b = b0; b < b0 + nb; b++) pone(dela.filter(([t]) => Math.floor(t / 96) === b), X, W / 96, (n) => Y(n) + 1, Math.max(2, fh - 3), en(b));
  // Abajo: el último compás de cada frase, uno al lado del otro, para ver cómo varía el cierre.
  const mw = Math.min(110, w / tot), todas = ns.map((n) => n[1]), lo = Math.min(...todas), hi = Math.max(...todas), yy = (n) => 180 - (n - lo + 1) / (hi - lo + 1) * 38; c.zonas = [];
  for (let i = 0; i < tot; i++) { const u = Math.min((i + 1) * largo, s.compases) - 1, x = i * mw; c.zonas.push([x, x + mw, i]); g.fillStyle = i === k ? "#2f2752" : "#1a1730"; g.fillRect(x + 1, 122, mw - 3, 62); g.fillStyle = i === k ? "#ece8f8" : "#aea8c8"; if (mw > 22) g.fillText(mw > 60 ? `Compás ${u + 1}` : u + 1, x + 5, 135); pone(ns.filter(([t]) => Math.floor(t / 96) === u), (t) => x + 4 + (t - u * 96) / 96 * (mw - 9), (mw - 9) / 96, yy, 3, en(u)); }
}
function propios(f, q, r, t) {
  const nom = Controles.NOMBRES_ESTILO[r.estilo] || r.estilo;
  if (t === "pads") return tarj("El pad", 300, [control("pads", "textura", r), sel("Acordes al azar", (r.control || {}).azar ? (r.control || {}).azar_modo || "caminar" : "", [["", "No: los de la armonía"], ["caminar", "Caminan"], ["una_nota", "Cambia una nota"]], (v) => cam(() => { pon("control.azar", !!v); if (v) { pon("control.azar_modo", v); pon("control.azar_cada", 1); } }, "azar"), "Otros acordes en cada vuelta de la progresión"), control("pads", "profundo", r), control("pads", "drone", r)], 1, 128);
  if (t === "sec" && r.estilo === "psygoa") return gemini(r);
  const fl = Paneles.finos(f, r, (k, v) => P("control." + k, v), ["gate", "gestos", "figura", "posicion", "pulso", "raga", "aires", "conversa", "conversa_con", "remate", ...(t === "bajo" ? ["alto_max"] : [])]), g = t === "sec" ? {arpegio3: "arpegio", acido: "acido_estricto pedal", marbles: "marbles_notas marbles_dispersion marbles_sesgo", clasico: "ciclo registro variar pedal", rolling: "caracter inercia pedal", galope: "caracter inercia pedal", psy_chill: "caracter inercia pedal", euclidiano: "caracter inercia pedal", psytrance: "variar"}[r.estilo] || "" : "", ex = g.split(" ").filter((k) => k && actua("sec", k, r)).map((k) => control("sec", k, r)), hs = [...fl, ...ex];
  return hs.length ? tarj(`Propio de ${{lead: "Lead", lead90: "Lead 90s", leadpsy: "Lead Psy", piano: "Piano"}[cual(r).split("/")[1]] || nom}`, Math.ceil(hs.length / 6) * 275, hs, Math.ceil(hs.length / 6), 116, {filas: 6}) : "";
}
// Gemini: sus perillas siempre a la vista, con lo que eligió la seed. Mover una te deja el mando desde ahí mismo.
const GEM = {};
function gemini(r) {
  const fl = Controles.filas(FI().id, r).filter(([k]) => /^psygoa_/.test(k)), info = Controles.psygoa(), c = r.control || {}; if (!info || !info.modos) return tarj("Gemini", 300, [mut((info || {}).error || "Leyendo los especialistas…")]);
  const m = info.modos.find((x) => x.id === c.psygoa_modo) || info.modos[0], mio = c.psygoa_vincular === false, k = new URLSearchParams({seed: r.seed, modo: m.id, compases: c.psygoa_compases || 4, variacion: c.psygoa_variacion || "A"}).toString();
  if (!mio && !GEM[k]) { GEM[k] = {}; api("/api/psygoa/seed?" + k).then((d) => { GEM[k] = d; todo(); }).catch(() => {}); }
  const g = GEM[k] || {}, de = (d) => (mio ? c["pgm_" + d.key] ?? d.def : (g.macros || {})[d.key] ?? d.def), esc = mio ? c.psygoa_escala || m.escalas[0] : g.escala || m.escalas[0];
  const toma = (o) => cam(() => { const n = {psygoa_vincular: false, psygoa_escala: esc}; for (const d of m.macros) n["pgm_" + d.key] = de(d); for (const [x, v] of Object.entries(Object.assign(n, o))) pon("control." + x, v); }, "gem" + Object.keys(o)[0]);
  const ge = (x) => fl.find((y) => y[0] === x), s = (x, w = {}) => { const y = ge(x); return y ? sel(w.n || y[1], c[x] ?? y[2], y[3], (v) => P("control." + x, v)) : ""; };
  return el("div", {className: "par"}, [tarj("Gemini", 300, [s("psygoa_modo"), s("psygoa_variacion"), s("psygoa_compases", {n: "Loop de"}), s("psygoa_guia", {n: "Sigue la escala"}), sel("Su escala", esc, m.escalas.map((x) => [x, x.replace(/_/g, " ")]), (v) => toma({psygoa_escala: v}))], 1, 100), tarj(`Perillas de ${m.nombre}`, 470, [
    ...m.macros.map((d) => { const h = des(d.label.trim(), Math.round(de(d) * 100), Math.round((d.max || 1) * 100), (v) => toma({["pgm_" + d.key]: v / 100})); h.dataset.k = "pgm_" + d.key; return h; }), rot("Las decide", [chip("La seed", !mio, () => P("control.psygoa_vincular", true), {id: "gem-s", title: "Cada seed trae sus perillas"}), chip("Yo", mio, () => toma({}), {id: "gem-y"})])], 1, 226)]);
}

// ---- Ritmo: cuánto y cuándo ----
const dens = () => efe().estilo === "sub" ? mut("Una nota larga por compás: no hay densidad que mover.") : des("Densidad", val("dens"), 100, (v) => P("dens", v), "%", 0, "Cuántas de sus notas suenan");
function ritmo(f, q, s) {
  const r = efe(), t = tipoDe(f), l = libre(q, r);
  return cadena(tarj("Cuánto toca", 280, [dens(), ...(l && t === "sec" ? ["huecos", "repeticion", "turno"] : l && t === "bajo" ? ["aires", "fantasmas"] : []).filter((k) => actua(t, k, r)).map((k) => control(t, k, r))], 1, 118),
    ...(l && t === "sec" ? [grupo(t, r, "Cuándo cae", "pulso posicion corrimiento swing tresillo"), grupo(t, r, "Polirritmia", "poli poli_ritmo poli_notas poli_avance"), grupo(t, r, "Eco de notas", "eco eco_repeticiones eco_caida eco_huecos")] : []),
    ...(l && t === "bajo" ? [grupo(t, r, "Cuándo cae", "swing", 260, Paneles.finos(f, r, (k, v) => P("control." + k, v), null, ["tras_bombo", "nota_uno", "nota_uno_vel"])), grupo(t, r, "Con el lead", "sigue_lead en_armonia", 260, Paneles.finos(f, r, (k, v) => P("control." + k, v), null, ["conversa", "conversa_con"]))] : []),
    ...(l && t === "pads" ? [grupo(t, r, "Cómo entra", "pulso ritmo golpe ataque rasgueo", 280)] : []), Paneles.enEscena(q, "densidad", "Densidad a lo largo de la escena"));
}
// ---- Notas: altura y escala ----
function notas(f, q, s) {
  const r = efe(), t = tipoDe(f), l = libre(q, r), oct = val("oct") || 0, x = (k) => actua(t, k, r);
  const o = rot("Octava", [bt("−", () => P("oct", Math.max(-4, oct - 1)), {ariaLabel: "Bajar una octava", id: "o-"}), el("b", {textContent: (oct > 0 ? "+" : "") + oct}), bt("+", () => P("oct", Math.min(4, oct + 1)), {ariaLabel: "Subir una octava", id: "o+"})]);
  return cadena(tarj("Altura", 270, [o, t === "pads" ? "" : sel("Ámbito", val("ambito"), [[0, "Libre"], [24, "Dos octavas"], [12, "Una octava"]], (v) => P("ambito", v), "Pliega por octavas lo que se salga"), ...(l && t === "sec" ? ["techo", "saltos", "relacion"] : l && t === "pads" ? ["apertura", "voces"] : []).filter(x).map((k) => control(t, k, r))], 1, 118),
    ...(l && t === "sec" ? [grupo(t, r, "Escala", "raga ornamentos escala_color semitono semitono_vecina"), grupo(t, r, "Dibujo", "recorrido doble deslices")] : []), l && t === "pads" ? grupo(t, r, "Color", "variacion suspensiones") : "", Paneles.transponer(q));
}
// ---- Toque: largo, fuerza y acentos ----
function toque(f, q, s, p) {
  const r = efe(), t = tipoDe(f), l = libre(q, r);
  return cadena(t === "pads" ? "" : tarj("Largo de nota", 280, [des("Largo", Math.round((val("control.gate") ?? .55) * 100), 100, (v) => P("control.gate", v / 100), "%", 5, "55: como el estilo. Desde 95: ligadas"), ...(l ? ["gate_random", "largas", "slide"] : []).filter((k) => (t === "sec" ? SEC : BAJO)[k] && actua(t, k, r)).map((k) => control(t, k, r))], 1, 104), Paneles.largoEscena(q),
    l ? grupo(t, r, "Fuerza", t === "sec" ? "velocidad vel_random" : t === "bajo" ? "velocidad vel_random" : "velocidad") : "", l && t !== "pads" ? grupo(t, r, "Acentos", t === "sec" ? "acentos acento acentos_ciclo acentos_octava" : "acentos") : "", Paneles.enEscena(q, "velocidad", "Fuerza a lo largo de la escena"), Paneles.mezcla(f, p));
}
// ---- Frase: cómo cambia con los compases y cómo termina ----
function frase(f, q, s, p) {
  const r = efe(), t = tipoDe(f), l = libre(q, r), pat = Paneles.patron(s);
  return cadena(t === "pads" ? tarj("Patrón", 250, [sel("Se repite", U.sel ? val("comp") : q.r.comp, pat, (v) => P("comp", v))]) : tarj("Patrón", 270, [fijo(q) ? "" : sel("Se repite", U.sel ? val("comp") : q.r.comp, pat, (v) => P("comp", v)), sel("Motivo", val("motivo"), [[0, "Todo el patrón"], [1, "Repite el 1er compás"], [2, "Repite 2 compases"], [4, "Repite 4 compases"]], (v) => P("motivo", v)), ...(l && t === "sec" ? ["gestos", "respuesta_par"] : []).filter((k) => actua(t, k, r)).map((k) => control(t, k, r))], 1, 118),
    ...(l && t !== "pads" ? [t === "sec" ? grupo(t, r, "Cambia sola", "mutacion mutacion_ritmo mutar_cada") : "", grupo(t, r, "Memoria", "dejavu dejavu_valor dejavu_cambio dejavu_largo dejavu_que"), t === "sec" ? grupo(t, r, "La figura", "frase remate") : ""] : []), ...(t === "pads" ? [] : Paneles.fin(f, q, s, p)));
}
// ---- Variar, Escribir y Sonido juntan lo que ya había ----
const variar = (f, q, s) => cadena(...Paneles.seeds(f, q, s), ...(f.tipo === "pads" ? [] : Paneles.mutar(f, q, s)));
const escribir = (f, q, s) => cadena(...Paneles.pasos(f, q), ...Mas.tocar(f, q, s));
const sonido = (f, q, s, p) => cadena(...Paneles.sonidoDe(f, q, p), ...Mas.perillas(f, q), Paneles.dibujar(), ...Paneles.efectos(f, q, s));
const PAG = [["idea", "Idea", "Qué toca"], ["ritmo", "Ritmo", "Cuánto y cuándo"], ["notas", "Notas", "Altura, escala y dibujo"], ["toque", "Toque", "Largo, fuerza y acentos"], ["frase", "Frase", "Cómo se repite, cambia y termina"], ["pareja", "Pareja", "Que se acomode a otra secuencia"], ["variar", "Variar", "Otras seeds, mutaciones, pinceles y voces"], ["escribir", "Escribir", "Paso a paso o tocando"], ["sonido", "Sonido", "Patch, filtro, perillas y efectos"], ["mod", "Modulación", "LFO y matriz"], ["freak", "MicroFreak", "Su sonido: tipo, seed, aventura, movimiento y librería"], ["fm1", "FM-1", "Su sonido: presets, azar, macro del filtro y librería"]];
// Lo que algún tramo tiene puesto por su cuenta no sigue a lo que muevas para toda la pista: se dice, y se puede igualar.
const RAIZ = {estilo: "Estilo", dens: "Densidad", oct: "Octava", comp: "Se repite", motivo: "Motivo", ambito: "Ámbito", patch: "Patch", filtro: "Filtro", reso: "Resonancia"};
function deTramos(f, q) {
  if (U.sel || !q.tm.length || f.tipo === "bat") return ""; const C = {sec: SEC, bajo: BAJO, pads: PADS}[tipoDe(f)] || {}, m = new Map();
  for (const x of q.tm) for (const k of [...Object.keys(RAIZ).filter((k) => k in x.r), ...Object.keys(x.r.control || {}).map((c) => "control." + c)]) m.set(k, (m.get(k) || 0) + 1);
  if (!m.size) return ""; const nom = (k) => RAIZ[k] || (k === "control.gate" ? "Largo" : (C[k.slice(8)] || [])[0] || k.slice(8).replace(/_/g, " ")), quita = (ks) => cam(() => q.tm.forEach((x) => ks.forEach((k) => { const [g, c] = k.split("."); if (c) { if (x.r[g]) delete x.r[g][c]; } else delete x.r[k]; })), "", true);
  return el("div", {className: "avi", id: "propios"}, [mut("Hay tramos con ajustes propios, que no siguen a los de aquí. Igualar:"), ...[...m].map(([k, n]) => bt(`${nom(k)} · ${n} tramo${n > 1 ? "s" : ""}`, () => { quita([k]); di(`${nom(k)}: todos los tramos siguen a la pista. Cada uno conserva su seed.`); }, {className: "mini", data: {k}, title: "Todos los tramos toman el valor de la pista; cada uno conserva su seed"})), m.size > 1 ? bt("Todo", () => { quita([...m.keys()]); di("Todos los tramos siguen a la pista. Cada uno conserva su seed."); }, {className: "mini", id: "igualar"}) : ""]);
}
return {deTramos, pintaBajo, colorDe, PAG, pg: {idea, ritmo, notas, toque, frase, pareja: (f, q, s) => Paneles.pareja(f, q, s), variar, escribir, sonido}, aviso, SEC, BAJO, PADS, actua, cual, tipoDe, escrita, fijo};
})();
