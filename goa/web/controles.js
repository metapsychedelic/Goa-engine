// Lo que la pantalla nueva (goa/web/pantalla.js) sabe de cada motor: sonidos, estilos y controles finos.
// Los controles son los del Taller (goa/web/taller.js), con una receta en vez de un instrumento.
"use strict";
const Controles = (() => {
let E = {opciones: {}}, pintar = () => {}, voces = () => [];
const tipoMotor = (f) => (/^sec/.test(f) || f === "llamada" || f === "respuesta" ? "secuencia" : f === "bajo" ? "bajo" : f === "pads" ? "pads" : "otro");
const SONIDOS = [["Bombo", 36, "bombo"], ["Rim", 37, "perc"], ["Caja", 38, "caja"], ["Clap", 39, "perc2"],
  ["Hat cerrado", 42, "hat"], ["Hat pedal", 44, "shaker"], ["Hat abierto", 46, "capa"], ["Tom bajo", 41, "tom"],
  ["Tom medio", 45, "tom"], ["Tom alto", 48, "tom"], ["Crash", 49, ""], ["Ride", 51, "ride"],
  ["FX 1", 60, ""], ["FX 2", 62, ""], ["Pandereta", 54, "pandereta"], ["Shaker", 56, "shaker"]];
// Las 4 Drums de la Circuit (canal 10): el beat principal.
const CIRCUIT = [["Drum 1 · Bombo", 60, "bombo"], ["Drum 2 · Caja", 62, "caja"], ["Drum 3 · Hat", 64, "hat"], ["Drum 4 · Capa", 65, "capa"]];
const PAPEL_SUELTO = {49: "crash", 60: "fx", 62: "fx"};     // en la MC-101, lo que no tiene papel de ritmo
const FABRICA = SONIDOS.map((x) => x.slice());
let KIT = {pads: {}, nombres: {}, papeles: {}};                  // tu MC-101 (goa/kit_mc.py): el pad, el nombre y el papel de cada sonido
function ponKit(k) { KIT = Object.assign({pads: {}, nombres: {}, papeles: {}}, k); SONIDOS.forEach((x, i) => { x[0] = KIT.nombres[x[1]] || FABRICA[i][0]; }); }
const papelDe = (d, n, papel) => (d === "m" && (KIT.papeles[n] || PAPEL_SUELTO[n])) || papel;
const ROLLS = {r2: ["Roll ×2", [[0, 82], [3, 100]]], r3: ["Roll ×3", [[0, 70], [2, 86], [4, 102]]],
  r4: ["Roll largo · 2 pasos", [0, 3, 6, 9].map((t, i) => [t, 62 + i * 14])], r8: ["Subida · 4 pasos", [...Array(8).keys()].map((i) => [i * 3, 38 + i * 11])]};
const FIGURAS = {clasico: "figura_clasico", psytrance: "figura_psy"};
const CONTROL_BEAT = [["cada", "Frase de", 4, [[2, "2 compases"], [4, "4 compases"], [8, "8 compases"]]],
  ["swing", "Swing", 0], ["humano", "Fuerza humana", 0.3],
  ["energia", "Capas", 4, [[1, "Solo bombo"], [2, "+ hats"], [3, "+ caja y percusión"], [4, "Todas"]]],
  ["pocket", "Micro-timing", 0, [[0, "En la grilla"], [1, "Pocket (±1 tick)"]]]];
const LARGO_NOTA = ["gate", "Largo de nota", 0.55];
// Bajos: cada seed calla otros tiempos completos, sin romper la célula del estilo (goa/fraseo.py).
const AIRES_BAJO = ["aires", "Silencios de la seed", 0];
// Frase de 8 compases: algo distinto en cada uno (goa/generador.py, gestos) y los silencios de la densidad
// en otro lugar. 0 = el compás se repite igual.
const VIDA_FRASE = ["gestos", "Vida de la frase", 0.5], SIN_VIDA = ["roll"];   // el step sequencer: suena lo escrito
// PsyGoaEngine (Gemini): sus 14 especialistas, con escala y macros de cada uno (GET /api/psygoa).
let PSYGOA = null;
function controlPsygoa(t) {
  if (!PSYGOA) {
    PSYGOA = {};
    fetch("/api/psygoa").then((r) => r.json()).then((d) => { PSYGOA = d; pintar(); }).catch(() => { PSYGOA = {error: "No se pudo leer el PsyGoaEngine"}; pintar(); });
  }
  if (!PSYGOA.modos) return [];
  const c = t.control || {}, m = PSYGOA.modos.find((x) => x.id === c.psygoa_modo) || PSYGOA.modos[0];
  const filas = [["psygoa_modo", "Especialista", PSYGOA.modos[0].id, PSYGOA.modos.map((x) => [x.id, x.nombre + (x.polifonico ? " (acordes)" : "")])],
    ["psygoa_compases", "Compases del loop", 4, [[2, "2"], [4, "4"], [8, "8"], [16, "16"]]],
    ["psygoa_variacion", "Variación", "A", [["A", "A"], ["B", "B"], ["C", "C"], ["D", "D"]]],
    ["psygoa_guia", "Escala", "yantra", [["yantra", "La del tema (sigue la armonía)"], ["original", "La del original (tal cual)"]]],
    ["pulso", "Velocidad", 1, [[1, "Completa"], [2, "½"], [4, "¼"]]],
    ["psygoa_vincular", "Escala y macros", true, [[true, "Los decide la seed"], [false, "Los elijo yo"]]]];
  if (c.psygoa_vincular === false) {
    filas.push(["psygoa_escala", "Escala", m.escalas[0], m.escalas.map((k) => [k, k.replace(/_/g, " ")])]);
    for (const d of m.macros) filas.push(["pgm_" + d.key, d.label.trim(), d.def, null, Math.round((d.max || 1) * 100)]);
  }
  return filas;
}
const LISTAS = {};
function listaDe(ruta) {
  if (!LISTAS[ruta]) { LISTAS[ruta] = {}; fetch(ruta).then((r) => r.json()).then((d) => { LISTAS[ruta] = d; pintar(); }).catch(() => { delete LISTAS[ruta]; }); }
  return LISTAS[ruta];
}
function controlGoapsy(t) {
  const d = listaDe("/api/goapsy"), c = t.control || {};
  if (!d.moldes) return [];
  const lista = d.moldes.filter((m) => !c.goapsy_tipo || m.tipo === c.goapsy_tipo);
  if (c.goapsy_molde && !lista.some((m) => m.id === c.goapsy_molde)) delete c.goapsy_molde;
  return [["goapsy_tipo", "Tipo", "", [["", "Lo elige la seed"], ...d.tipos]],
    ["goapsy_molde", "Molde", "", [["", "Lo elige la seed"], ...lista.map((m) => [m.id, m.n + (m.filtro ? " · con filtro" : "")])]],
    ["goapsy_cambio", "Cuánto cambia el molde", "todo", [["nada", "Nada (el molde)"], ["final", "Los finales"], ["medio", "Medio"], ["todo", "Todo"]]],
    ["goapsy_filtro", "Filtro", "molde", [["molde", "El del molde"], ["rampa", "Rampa lenta"], ["no", "Sin filtro"]]],
    ["goapsy_techo", "Nota más alta", 24, [[12, "+1 octava"], [19, "+1 octava y quinta"], [24, "+2 octavas"], [36, "+3 octavas"]]],
    ["goapsy_guia", "Escala", "yantra", [["yantra", "La del tema (sigue la armonía)"], ["original", "La del molde"]]],
    ["pulso", "Velocidad", 1, [[1, "Completa"], [2, "½"], [4, "¼"]]]];
}
// Flautas (goa/flautas.py): cómo canta, en qué escala, y cuánto se adorna.
const FLAUTAS = [["encantador", "Encantador de serpientes"], ["bansuri", "Bansuri lenta, con deslices"], ["danza", "Flauta que baila"], ["llamado", "Llamado y respuesta"], ["semis", "En semicorcheas"]];
const controlFlauta = () => [["flauta_tipo", "Cómo canta", "encantador", FLAUTAS], ["flauta_escala", "Escala", "hijaz", [["hijaz", "Hijaz (la del encantador)"], ["tema", "La del tema (sigue la armonía)"]]],
  ["flauta_adornos", "Adornos", 0.5], ["flauta_deslices", "Deslices", 0.4], ["pulso", "Velocidad", 1, [[1, "Completa"], [2, "½"], [4, "¼"]]]];
// Ácido TD-3 (goa/acidotd3.py): línea nueva por seed, o una madre que la seed varía.
function controlAcidoTd3(t) {
  const d = listaDe("/api/acidotd3"), c = t.control || {};
  return [["atd3_madre", "Parte de", "", [["", "Una línea nueva"], ["maros", "Una línea al estilo MarOS"], ...(d.madres || (c.atd3_madre && c.atd3_madre !== "maros" ? [[c.atd3_madre, "…"]] : []))]],
    c.atd3_madre === "maros" ? ["atd3_octavas", "Saltos de octava", 0.3] : c.atd3_madre ? ["atd3_cambia", "Cuánto cambia la madre", 0.3] : ["atd3_locura", "Locura", 0.5],
    ["atd3_slides", "Slides", 0.5], ["atd3_acentos", "Acentos", 0.5],
    ["atd3_pulso", "Pulso", "recto", [["recto", "Recto (16 notas, sin silencios)"], ["aire", "Con aire (como en las rondas)"]]],
    ["atd3_guia", "Escala", "yantra", [["yantra", "La del tema (sigue la armonía)"], ["original", "Tal como se escribió (♭2 siempre)"]]],
    ["pulso", "Velocidad", 1, [[1, "Completa"], [2, "½"], [4, "¼"]]]];
}
function controlBiblioteca(t) {
  const d = listaDe("/api/biblioteca"), c = t.control || {};
  if (!d.clips) return [];
  const lista = d.clips.filter((x) => (!c.bib_tipo || x.tipo === c.bib_tipo) && (!c.bib_pack || x.pk === c.bib_pack));
  if (c.bib_clip && !lista.some((x) => x.id === c.bib_clip)) delete c.bib_clip;
  return [["bib_tipo", "Tipo", "", [["", "Todos"], ...Object.entries(d.resumen.nombres_tipo)]],
    ["bib_pack", "Pack", "", [["", "Todos"], ...d.resumen.packs.map((p) => [p, p])]],
    ["bib_clip", "Clip", "", [["", `Lo elige la seed (${lista.length})`], ...lista.slice(0, 400).map((x) => [x.id, x.n])]],
    ["bib_voz", "Voz del acorde", "alta", [["alta", "La de arriba"], ["baja", "La de abajo"]]],
    ["bib_notas", "Notas", "escala", [["escala", "Escala del tema"], ["exactas", "Exactas del MIDI"]]],
    ["pulso", "Velocidad", 1, [[1, "Completa"], [2, "½"], [4, "¼"]]]];
}
const CAPA_ALTA = "goa90_alta";
const SIN_CONVERSA = ["dub", "sub", "zenon", "goa90_grave"];
const VELS = [20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 127].map((v) => [v, String(v)]);
const ALTOS = [[24, "Como el estilo"], [0, "Nada: solo la raíz"], [1, "♭2 (1 semitono)"], [2, "2.ª (2)"], [3, "♭3 (3)"], [4, "3.ª (4)"], [5, "4.ª (5)"], [6, "♭5 (6)"], [7, "5.ª (7)"], [8, "♭6 (8)"], [9, "6.ª (9)"], [10, "♭7 (10)"], [11, "7.ª (11)"], [12, "Octava (12)"]];
const EN_BOMBO = (e) => String(e).startsWith("goa90") || e === "dub" || e === "sub";
const controlAlto = ["alto_max", "Hasta dónde sube", 24, ALTOS];
const controlUno = (t) => { const c = t.control || {}, goa = String(t.estilo).startsWith("goa90"); return [
  EN_BOMBO(t.estilo) && ["tras_bombo", "Entra", false, [[false, "En el bombo, como el estilo"], [true, "Después del bombo"]]],
  goa && !c.tras_bombo && ["nota_uno", "Nota en el 1", false, [[false, "Como el estilo"], [true, "Con nota en cada bombo"]]],
  goa && !c.tras_bombo && c.nota_uno && ["nota_uno_vel", "Velocidad de la nota en el 1", 90, VELS]].filter(Boolean); };
function controlSinte(t) {
  if (motorGen(t) === "bajo") return [LARGO_NOTA, ...(t.estilo === "sub" ? [] : [AIRES_BAJO]), ...controlUno(t), controlAlto, ...controlConversa(t)];
  const o = E.opciones.secuencia, nombres = (l) => l.map((v) => [v, String(v).replace(/_/g, " ")]);
  if (t.estilo === "goapsy") return [...controlGoapsy(t), VIDA_FRASE];
  if (t.estilo === "acidotd3") return controlAcidoTd3(t);
  if (t.estilo === "flauta") return controlFlauta();
  if (t.estilo === "biblioteca") return [...controlBiblioteca(t), VIDA_FRASE];
  if (t.estilo === "psygoa") return [...controlPsygoa(t), VIDA_FRASE];   // sin figura, posición, velocidad ni largo: el original ya los trae
  return [FIGURAS[t.estilo] && ["figura", "Figura", "auto", [["auto", "La elige la seed"], ...nombres(o[FIGURAS[t.estilo]]).map(([v, x]) => [v, v === "melodia" ? "lead" : x])]],
    (t.control || {}).figura !== "melodia" && ["posicion", "Posición", o.posicion[0], nombres(o.posicion)], ["pulso", "Velocidad", 1, [[1, "Normal"], [2, "½"], [4, "¼"]]],
    ["raga", "Raga", "", [["", "Sin raga"], ...nombres(o.raga.filter(Boolean))]], LARGO_NOTA, SIN_VIDA.includes(t.estilo) ? null : VIDA_FRASE, ...extraFigura(t, o)].filter(Boolean);
}
// El lead (figura melodía) y el piano traen sus propios controles.
const REMATE_TXT = {corrida: "Corrida a la raíz", intercalada: "Intercalada con la raíz", redoble: "Redoble en semicorcheas",
  larga: "Nota larga", caida: "Caída (slide abajo)"};
const RESOL_TXT = {tonica: "En la tónica", quinta: "En la quinta", colgada: "Colgada (queda abierta)"};
const NIVELES_TONICA = [[0, "Desactivado"], [0.25, "25 %"], [0.5, "50 %"], [0.75, "75 %"], [1, "100 % (todas)"]];
function extraFigura(t, o) {
  const fig = (t.control || {}).figura;
  if (t.estilo === "psytrance" && fig === "melodia" && (t.control || {}).lead_tipo === "psy") return [
    ["lead_tipo", "Tipo de lead", "auto", [["auto", "La elige la seed"], ...o.lead_tipo]],
    ["leadpsy_ritmo", "Ritmo", "sincopado", [["sincopado", "Sincopado (células de 3 o 5)"], ["recto", "Recto (corcheas en contratiempo)"], ["loco", "Locura (mezcla, con las reglas)"], ["straight", "Straight (en el tiempo, con el bombo)"]]],
    ["leadpsy_largo", "Bloque", 16, [[16, "16 compases"], [32, "32 compases (dos bloques)"]]],
    ["leadpsy_fase", "Fase", "evoluciona", [["evoluciona", "Evoluciona (1-4 · 5-8 · 9-15 · corte)"], ["presentacion", "Presentación"], ["tension", "Tensión"], ["maxima", "Diálogo máximo"]]],
    ["leadpsy_rol", "Rol", "ambos", [["ambos", "Pregunta y respuesta"], ["pregunta", "Solo pregunta (A)"], ["respuesta", "Solo respuesta (B)"]]],
    ["leadpsy_ancla", "Golpe ancla", "15", [["15", "Paso 15 (compases 2 y 4)"], ["16", "Paso 16"], ["12", "Paso 12"], ["sin", "Sin ancla"]]],
    ["leadpsy_raiz", "Peso de la raíz", 0.6, null, 90], ["leadpsy_silencio", "Silencio", 0.52, null, 60],
    ["leadpsy_disparos", "Disparos de octava", 0.4], ["leadpsy_rafagas", "Ráfagas (tiempo 4)", 0.6],
    ["leadpsy_tipo_rafaga", "Tipo de ráfaga", "auto", [["auto", "La elige la seed"], ["fusas", "Fusas"], ["tresillos", "Tresillos"]]],
    ["leadpsy_cortas", "Largo de las cortas", 0.55, [[0.3, "30 % (clic, regla original)"], [0.4, "40 %"], [0.55, "55 % (seca con altura)"], [0.7, "70 %"], [0.8, "80 %"]]],
    ["leadpsy_largas", "Largas (nunca pegadas)", 0.5], ["leadpsy_variacion", "Hipnosis ↔ creatividad", 0.5],
    ["leadpsy_caidas", "Caídas de tono", 0.5],
    ["leadpsy_respiros", "Respiros", "auto", [["auto", "Auto (pocos en la locura)"], ["sin", "Sin"], ["pocos", "Pocos"], ["varios", "Varios"], ["muchos", "Muchos"]]],
    ["leadpsy_filtro", "Abre el filtro solo", true, [[true, "Sí"], [false, "No"]]]];
  if (t.estilo === "psytrance" && fig === "melodia" && (t.control || {}).lead_tipo === "noventa") return [
    ["lead_tipo", "Tipo de lead", "auto", [["auto", "La elige la seed"], ...o.lead_tipo]],
    ["lead90_ritmo", "Ritmo", "sincopado", [["sincopado", "Sincopado (esquiva el bombo)"], ["straight", "Straight (en el tiempo)"], ["loco", "Locura psy (mezcla todo)"]]],
    ["lead90_respiros", "Respiros", "auto", [["auto", "Auto (en la locura)"], ["sin", "Sin"], ["pocos", "Pocos"], ["varios", "Varios"], ["muchos", "Muchos"]]],
    ["lead90_largo", "Evolución en", 32, [[16, "16 compases"], [32, "32 compases"]]],
    ["lead90_fase", "Fase", "evoluciona", [["evoluciona", "Evoluciona (hipnosis → clímax)"], ["hipnosis", "Hipnosis"],
      ["apertura", "Apertura"], ["climax", "Clímax"]]],
    ["lead90_celula", "Célula", "auto", [["auto", "La elige la seed"], ["3", "3 semicorcheas"], ["5", "5 semicorcheas"], ["7", "7 semicorcheas"]]],
    ["lead90_ciclo", "La célula gira", 1, [[1, "Cada compás (A A' A B estricto)"], [2, "2 compases (espiral)"], [4, "4 compases (espiral larga)"]]],
    ["lead90_pedal", "Pedal en la raíz", 0.4, null, 60], ["lead90_saltos", "Saltos +12 / +24", 0.6], ["lead90_tonica", "Largas y fuertes a la tónica", 0.75, NIVELES_TONICA],
    ["lead90_silencio", "Silencios (delay 3/16)", 0.25, null, 45], ["lead90_slides", "Slides (glide)", 0.25, null, 50],
    ["lead90_fusas", "Doble golpe en fusas", 0.12, null, 40], ["lead90_filtro", "Abre el filtro solo", true, [[true, "Sí"], [false, "No"]]]];
  if (t.estilo === "psytrance" && fig === "melodia" && o.lead_tipo) return [
    ["lead_tipo", "Tipo de lead", "auto", [["auto", "La elige la seed"], ...o.lead_tipo]],
    ["lead_tension", "Tensión", 0.3],
    ["lead_resolucion", "Resolución", "tonica", o.lead_resolucion.map((r) => [r, RESOL_TXT[r] || r])],
    ["lead_remate", "Remate de frase", "auto", [["auto", "Lo elige la seed"], ["", "Sin remate"], ...o.lead_remate.map((r) => [r, REMATE_TXT[r] || r])]],
    ["remate", "Fuerza del remate", 0.5], ["lead_adornos", "Adornos", 0.5], ["lead_tonica", "Largas y fuertes a la tónica", 0.5, NIVELES_TONICA]];
  if (t.estilo === "psytrance" && fig === "piano" && o.piano) {
    const p = o.piano, n = (l) => [["seed", "La elige la seed"], ...l.map((v) => [v, String(v).replace(/_/g, " ")])];
    const num = (a, b) => Array.from({length: b - a + 1}, (_, i) => [a + i, String(a + i)]);
    return [["piano_forma", "Forma", "seed", n(p.forma)], ["piano_ritmo", "Ritmo", "seed", n(p.ritmo)],
      ["piano_notas", "Notas", 4, num(2, 5)], ["piano_golpes", "Golpes", 1, num(1, 4)], ["piano_separacion", "Separación", 1, num(1, 4)],
      ["piano_desplazar", "Desplazar", 0, num(-8, 7)], ["piano_ajuste", "Ajuste", "tiempo", p.ajuste.map((v) => [v, v])],
      ["piano_suena", "Compases que suenan", "medio", p.suena.map((v) => [v, v])], ["piano_inicio", "Empieza en el compás", 0, num(0, 3).map(([v]) => [v, String(v + 1)])],
      ["piano_rango", "Rango", "compacto", p.rango.map((v) => [v, v])], ["piano_melancolia", "Melancolía", 0.6], ["piano_psy", "Psy (♭2 frigia)", 0.5]];
  }
  return [];
}
const CARACTER = {
  bombo: ["Bombo", [["recto", "Recto", {variacion: 0}], ["varia", "Con variaciones", {variacion: 0.6}], ["mucho", "Muchas", {variacion: 1}]]],
  caja: ["Caja", [["ghosts", "Del estilo", {ghost: 0.4, caja: "firme"}], ["recta", "Recta, en 2 y 4", {ghost: 0, caja: "plana"}],
    ["muchas", "Del estilo, muchas ghosts", {ghost: 1, caja: "firme"}], ["solo", "Solo ghosts", {ghost: 1, caja: "ghosts"}], ["pocas", "Pocos golpes", {ghost: 0, caja: "seca"}]]]};
const RITMOS = [["4x4", "4 en el suelo"], ["breaks", "Break sobre bombo"], ["break", "Break puro"], ["medio_tiempo", "Medio tiempo"]];
const BREAKS = [["", "El que salga"], ["amen", "Amen"], ["funky", "Funky"], ["think", "Think"], ["apache", "Apache"], ["two_step", "Two step"],
  ["arrastrado", "Arrastrado"], ["saltado", "Saltado"], ["rodado", "Rodado"], ["seco", "Seco"], ["doble", "Doble"]];
const REDOBLES = [["no", "Sin redobles"], ["final", "Solo al final de frase"], ["todos", "Todos"]];
const TIPOS_FILL = [["", "Variados"], ["redoble", "Redoble"], ["baterista", "Baterista"], ["mezcla", "Mezcla"], ["caja", "Caja"], ["bombo", "Bombo"],
  ["bombo_corrido", "Bombo corrido"], ["bombo_caja", "Bombo y caja"], ["corte", "Corte"]];
const NOMBRES_ESTILO = {rolling: "Rolling", galope: "Galope", arpegio3: "Arpegio", acido: "Ácido", psy_chill: "Psy chill",
  euclidiano: "Euclidiano", largas: "Notas largas", ambient: "Ambient", clasico: "Goa clásico (figuras)", psytrance: "Psytrance (figuras)",
  marbles: "Marbles", roll: "Step sequencer (molde)", fullon: "Full-on", offbeat: "Offbeat", saltado: "Saltado", chillgressive: "Chillgressive", sincopado: "Sincopado",
  trote: "Trote", zenon: "Zenonesque", dub: "Dub", sub: "Sub", goa90: "Goa 90 · du du dum", goa90_var: "Goa 90 · variado", goa90_mezcla: "Goa 90 · mezcla", goa90_lsd: "Goa 90 · ligado (LSD)", goa90_303: "Goa 90 · línea 303", goa90_capas: "Goa 90 · dos capas", goa90_grave: "Goa 90 · capa grave", goa90_alta: "Goa 90 · capa alta", psygoa: "PsyGoaEngine (Gemini)", goapsy: "Goa to Psytrance", acidotd3: "Ácido TD-3", flauta: "Flautas", biblioteca: "Biblioteca (tus MIDIs)"};
// Por intención: estilo y figura juntos (las figuras son del motor de secuencias de Yantra).
const INTENCIONES = [["Riff", "psytrance", "riff"], ["Arp", "arpegio3"], ["Ácido", "acido"], ["Ácido TD-3", "acidotd3"], ["Flauta", "flauta"], ["Rolling", "rolling"], ["Galope", "galope"],
  ["Pedal", "clasico", "pedal"], ["Ciclo", "clasico", "ciclo"], ["Lead", "psytrance", "melodia"], ["Lead 90s", "psytrance", "melodia", "noventa"], ["Lead Psy", "psytrance", "melodia", "psy"], ["Piano", "psytrance", "piano"], ["Mantra", "psytrance", "mantra"],
  ["Ráfaga", "psytrance", "rafaga"], ["Octavas", "psytrance", "octavas"], ["Descenso", "psytrance", "descenso"], ["Largas", "largas"],
  ["Euclídeo", "euclidiano"], ["Ambient", "ambient"], ["Gemini", "psygoa"], ["Goa to Psy", "goapsy"], ["Mis MIDIs", "biblioteca"]];
const C = (bombo, caja) => ({bombo, caja});
const GROOVES = {
  psy: {densidad: 50, sincopa: 15, frase: 40, caracter: C("recto", "ghosts")},
  goa: {densidad: 55, sincopa: 35, frase: 55, caracter: C("recto", "ghosts")},
  rolling: {densidad: 65, sincopa: 40, frase: 50, caracter: C("varia", "muchas")},
  progre: {densidad: 42, sincopa: 25, frase: 45, caracter: C("recto", "ghosts"), control: {cada: 8, humano: 0.45}},
  full: {densidad: 78, sincopa: 30, frase: 75, caracter: C("varia", "ghosts")},
  climax: {densidad: 90, sincopa: 45, frase: 80, caracter: C("varia", "muchas")},
  minimal: {densidad: 32, sincopa: 20, frase: 30, caracter: C("recto", "ghosts"), control: {cada: 8}},
  intro: {densidad: 35, sincopa: 20, frase: 30, caracter: C("recto", "ghosts")},
  hipno: {densidad: 45, sincopa: 55, frase: 25, caracter: C("recto", "ghosts"), control: {cada: 8}},
  swing: {densidad: 55, sincopa: 50, frase: 50, caracter: C("recto", "ghosts"), control: {swing: 0.25, humano: 0.4}},
  cruzado: {densidad: 60, sincopa: 70, frase: 50, caracter: C("recto", "ghosts")},
  tribal: {densidad: 65, sincopa: 55, frase: 65, caracter: C("recto", "ghosts")},
  forest: {densidad: 88, sincopa: 85, frase: 80, caracter: C("varia", "muchas")},
  oscuro: {densidad: 75, sincopa: 75, frase: 70, caracter: C("varia", "muchas")},
  roto: {estilo: "break", densidad: 50, sincopa: 55, frase: 60, caracter: C("recto", "ghosts")},
  sinbombo: {densidad: 50, sincopa: 60, frase: 60, caracter: C("recto", "ghosts")},
  intel: {densidad: 35, sincopa: 50, frase: 55, caracter: C("recto", "ghosts"), control: {humano: 0.1}},
  poli: {densidad: 42, sincopa: 70, frase: 35, caracter: C("recto", "ghosts"), control: {humano: 0.1}},
  quir: {densidad: 28, sincopa: 65, frase: 80, caracter: C("recto", "ghosts"), control: {humano: 0.03}},
  micro: {densidad: 55, sincopa: 45, frase: 40, caracter: C("recto", "ghosts"), control: {swing: 0.15, humano: 0.2}},
  engr: {densidad: 50, sincopa: 65, frase: 55, caracter: C("recto", "ghosts"), control: {humano: 0.05}},
  noche: {densidad: 72, sincopa: 75, frase: 70, caracter: C("recto", "ghosts"), control: {humano: 0.03}},
  pocket: {densidad: 45, sincopa: 60, frase: 45, caracter: C("recto", "ghosts"), control: {humano: 0.05, pocket: 1}},
  idm: {estilo: "break", densidad: 40, sincopa: 80, frase: 70, caracter: C("recto", "ghosts"), control: {humano: 0.08}}};
const PERFILES = [["intro", "Intro"], ["groove", "Groove"], ["drop", "Drop"], ["break", "Break"], ["climax", "Clímax"]];
const PAPELES = [["libre", "Libre (referencia)"], ["protagonista", "Lead"], ["melodico", "Riff"], ["contrapunto", "Respuesta"], ["textura", "Atmósfera"], ["pulso", "Pulso"]];
const MODOS = [["estilo", "Del estilo"], ["eucl", "Euclídeo"], ["azar", "Azar con peso"]];
const ACENTOS = [["natural", "Como viene"], ["negras", "En las negras"], ["contra", "A contratiempo"], ["tres", "Cada 3 pasos"], ["cinco", "Cada 5 pasos"]];
const motorGen = (t) => (tipoMotor(t.pista) === "secuencia" && t.estilo === CAPA_ALTA ? "bajo" : t.pista);
function controlConversa(t) {
  if (SIN_CONVERSA.includes(t.estilo)) return [];
  const vs = voces();
  return [["conversa", "Conversa con el lead", 0], ((t.control || {}).conversa || 0) > 0 && vs.length > 1 && ["conversa_con", "Lead", "", [["", "Automático"], ...vs]]].filter(Boolean);
}
const PAD_TXT = {pedal: "1 nota (pedal)", quinta: "2 notas: quinta", octava: "2 notas: octava", segunda_b: "2 notas: ♭2", quintal: "Quintal", cuartal: "Cuartal", menor_abierta: "Menor abierta", quintas: "Quintas", sus2: "sus2", sus4: "sus4",
  menor_add9: "Menor add9", triada: "Tríada", cluster: "Cluster", septima: "Séptima", novena: "Novena"};
const CONTROL_PADS = [["textura", "Textura", "acordes", [["acordes", "Acordes"], ["nota", "Una nota"], ["raiz_acorde", "Raíz y acorde"]]],
  ["pulso", "Pulso", 0, [[0, "Sostenido"], [1, "Cada paso"], [2, "Corcheas"], [4, "Negras"], [8, "Blancas"]]], ["azar", "Acordes al azar", false, [[false, "No"], [true, "Sí"]]], ["profundo", "Pad grave", false, [[false, "No"], [true, "Voces juntas, una octava abajo"]]]];
// Los controles finos de una receta: [clave, rótulo, defecto, opciones o null (deslizador), máximo].
function filas(fila, r) {
  const t = {pista: fila, estilo: r.estilo, control: r.control || {}}, k = tipoMotor(fila);
  if (k === "secuencia") return r.estilo === "roll" && (r.extra || {}).pasos ? [] : controlSinte(t);
  if (k === "bajo") return [LARGO_NOTA, ...(r.estilo === "sub" ? [] : [AIRES_BAJO]), ...controlUno(t), controlAlto, ...controlConversa(t)];
  return k === "pads" ? CONTROL_PADS : [];
}
function estilos(fila) {
  const o = E.opciones || {}, k = tipoMotor(fila), n = (e) => [e, NOMBRES_ESTILO[e] || e];
  if (k === "secuencia") return [...((o.secuencia || {}).estilo || []), CAPA_ALTA].map(n);
  if (k === "bajo") return ((o.bajo || {}).estilo || []).map(n);
  return k === "pads" ? [["", "El de la armonía"], ...Object.entries(PAD_TXT)] : [];
}
const inicial = (fila) => ({secuencia: "clasico", bajo: "rolling"}[tipoMotor(fila)] || "");

// ---- El beat: lo compone el baterista (goa/web/baterista.js) para las dos máquinas ----
const MAQ = {c: CIRCUIT, m: SONIDOS};
const beatNuevo = (partida = "goa") => Object.assign({partida, estilo: "groove", off: {c: [], m: [36, 38, 39, 42, 46, 41, 45, 48, 49, 51, 54, 56, 60, 62]}, redobles: "final", quiebre: "", capas: {}, propias: [], doblar: false, seeds: null}, grooveDe(partida));
function grooveDe(id) {
  const g = GROOVES[id] || GROOVES.goa;
  return JSON.parse(JSON.stringify({partida: id, estilo: g.estilo || "groove", densidad: g.densidad, sincopa: g.sincopa, frase: g.frase, caracter: g.caracter, control: g.control || {}, quiebre: ""}));
}
const ritmoDe = (b) => (RITMOS.some(([id]) => id === b.estilo) ? b.estilo : "4x4");
const caracterDe = (b, voz) => (b.caracter || {})[voz] || (voz === "bombo" ? "varia" : "ghosts");
function opcionesBeat(b, compases) {
  const c = b.control || {}, a = Object.assign({}, ...["bombo", "caja"].map((v) => (CARACTER[v][1].find((o) => o[0] === caracterDe(b, v)) || CARACTER[v][1][0])[2])), sonidos = [];
  for (const d of ["c", "m"]) for (const [, n, papel] of MAQ[d]) if (!b.off[d].includes(n)) sonidos.push({id: `${d}:${n}`, papel: papelDe(d, n, papel)});
  return {sonidos, estilo: b.partida, ritmo: ritmoDe(b), quiebre: b.quiebre || "", seeds: b.seeds, propias: b.propias || [], compases, densidad: b.densidad / 100, sincopa: b.sincopa / 100, frase: b.frase / 100,
    variacion: a.variacion, ghost: a.ghost, cajaGhosts: a.caja === "ghosts", cajaPlana: a.caja === "plana", seca: a.caja === "seca", cada: Math.min(compases, c.cada || 4), energia: c.energia || 4, swing: c.swing || 0, humano: c.humano ?? 0.3, pocket: !!c.pocket, doblar: !!b.doblar, redobles: b.redobles || "final", ajustes: b.ajustes || {}, bajo: b.bajo, bajoAcento: b.bajoAc || b.bajo};
}
// Una idea nueva (se aleja de las `antes`), o la misma con otros ajustes. Devuelve {c, m}: los golpes de cada máquina.
function ideaBeat(b, compases, antes = []) {
  if (conMolde(b)) { Molde.otra(b.molde); if (!b.molde.capas.mc.lock) b.propias = []; b.seeds = b.seeds && b.seeds.base ? b.seeds : Baterista.semillas(); return; }
  const o = opcionesBeat(b, compases);
  b.propias = [];
  b.seeds = Baterista.idea(o, antes.filter((x) => x && x.seeds && x.seeds.base).slice(-3).reverse().map((x) => Baterista.componer(Object.assign({}, o, {seeds: x.seeds, propias: x.propias || [], estilo: x.partida || o.estilo}))));
}
// El molde (goa/web/molde.js): si está puesto, el beat sale de lo escrito y sus capas, y el estilo no actúa.
const conMolde = (b) => !!(b && b.molde && b.molde.on);
const armar = (b, compases) => { const o = opcionesBeat(b, compases); return conMolde(b) ? Molde.componer(b.molde, o) : Baterista.componer(o); };
function componer(b, compases) {
  if (!b.seeds || !b.seeds.base) ideaBeat(b, compases);
  const g = armar(b, compases), res = {c: [], m: []}, c = b.control || {}, cada = Math.min(compases, c.cada || 4), sw = c.swing || 0;
  for (const d of ["c", "m"]) for (const [, n, papel] of MAQ[d]) {
    if (b.off[d].includes(n) && !(conMolde(b) && Molde.vozGhost(b.molde) === `${d}:${n}` && d === "m")) continue;   // los ghosts van donde elegiste
    let xs = (g.notas[`${d}:${n}`] || []).map(([t, v, dur]) => [t, n, v, dur]);
    const capa = (b.capas || {})[`${d}:${n}`];
    if (capa) xs = Ritmo.transformar(xs, papel || "perc", compases, Object.assign({}, capa, {nota: n, cada}), sw, c.humano ?? 0.3);
    res[d].push(...xs);
  }
  for (const d of ["c", "m"]) res[d].sort((x, y) => x[0] - y[0]);
  return res;
}
// Qué rol y cuántos golpes en 2 compases lleva cada sonido encendido: {papeles, cuantos: {id: [golpes, máximo, mínimo]}}.
const detalle = (b, compases) => (b.seeds && b.seeds.base ? armar(b, compases) : {papeles: {}, cuantos: {}});
// Otro estilo, sin tocar lo que ajustaste: `b.tuyo` guarda qué moviste a mano (densidad, control.swing, caracter.caja…).
function ponEstilo(b, id) {
  const g = grooveDe(id), t = b.tuyo || {}, mio = (k) => Object.fromEntries(Object.entries(b[k] || {}).filter(([x]) => t[`${k}.${x}`]));
  for (const k of ["densidad", "sincopa", "frase", "estilo", "quiebre"]) if (t[k]) g[k] = b[k];
  for (const k of ["control", "caracter"]) g[k] = Object.assign({}, g[k], mio(k));
  if (conMolde(b)) b.molde.on = false;      // elegir un estilo guarda el molde: se vuelve a poner en su página
  return Object.assign(b, g);
}
// Otra seed para un solo sonido: los demás no se mueven.
function otraVoz(b, compases, d, n) {
  if (conMolde(b)) {                                              // en la Circuit cambia la seed de la capa que viste ese sonido
    const id = `${d}:${n}`, k = {"c:60": "bombo", "c:62": "ghosts", "c:64": "acentos"}[id], antes = JSON.stringify(componer(b, compases));
    for (let i = 0; i < 6 && JSON.stringify(componer(b, compases)) === antes; i++) { if (k) b.molde.capas[k].seed = Molde.nuevaSeed(); else if (d === "m") b.propias = [...(b.propias || []).filter((x) => x[0] !== id), [id, Molde.nuevaSeed()]]; }
    return JSON.stringify(componer(b, compases)) !== antes;
  }
  const o = opcionesBeat(b, compases), yo = o.sonidos.find((x) => x.id === `${d}:${n}`), suena = Baterista.componer(o);
  if (!yo) return false;
  const ids = ["bombo", "caja"].includes(yo.papel) ? o.sonidos.filter((x) => x.papel === yo.papel).map((x) => x.id) : [yo.id];   // bombo y caja van doblados en las dos máquinas
  const otras = Baterista.opciones(o, 6, ids).map((x) => [Baterista.distancia(x.g, suena, o, ids), x.o]).sort((x, y) => y[0] - x[0]);
  const [cuanto, elegida] = otras[Math.floor(Math.random() * Math.min(3, otras.length))];
  b.seeds = elegida.seeds; b.propias = elegida.propias;
  return cuanto > 0;
}
return {iniciar: (e, p, v) => { E = e; pintar = p; voces = v; }, tipoMotor, filas, estilos, inicial, ALTOS, INTENCIONES, PERFILES, PAPELES, NOMBRES_ESTILO, RITMOS, BREAKS, CARACTER, REDOBLES, TIPOS_FILL, CONTROL_BEAT,
  SONIDOS, FABRICA, PAPEL_SUELTO, papelDe, ponKit, kit: () => KIT, CIRCUIT, MAQ, GROOVES, beatNuevo, grooveDe, ponEstilo, detalle, ritmoDe, caracterDe, ideaBeat, componer, conMolde, otraVoz, listaDe, psygoa: () => PSYGOA, MODOS, ACENTOS, CAPA_ALTA};
})();
