// Taller de escena: una escena es una parte de la línea de tiempo y dura lo mismo. Cada pista genera un patrón
// corto (1-32 compases) que se repite a lo largo de la escena, con su carril de entradas. Todo cambio queda
// guardado en esa parte (clips «tl-<escena>-…» y el estado en arreglo.taller) y se escucha en vivo.
// Instrumentos: beat (Circuit + MC-101) y los que sumes (secuencias, bajo, pads…), cada uno con patrón, patch, filtro y candado.
"use strict";
const SONIDOS = [["Bombo", 36, "bombo"], ["Rim", 37, "perc"], ["Caja", 38, "caja"], ["Clap", 39, "perc2"],
  ["Hat cerrado", 42, "hat"], ["Hat pedal", 44, "shaker"], ["Hat abierto", 46, "capa"], ["Tom bajo", 41, "tom"],
  ["Tom medio", 45, "tom"], ["Tom alto", 48, "tom"], ["Crash", 49, ""], ["Ride", 51, "ride"],
  ["FX 1", 60, ""], ["FX 2", 62, ""]];
// Las 4 Drums de la Circuit (canal 10): el beat principal.
const CIRCUIT = [["Drum 1 · Bombo", 60, "bombo"], ["Drum 2 · Caja", 62, "caja"], ["Drum 3 · Hat", 64, "hat"], ["Drum 4 · Capa", 65, "capa"]];
const $ = (i) => document.getElementById(i);
const el = (tag, props, hijos) => { const e = Object.assign(document.createElement(tag), props || {}); (hijos || []).forEach((h) => h && e.append(h)); return e; };
async function api(ruta, datos) {
  const r = await fetch(ruta, datos === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(datos)});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || `Error ${r.status}`);
  return j;
}
const nota = (t) => { $("nota").textContent = t; };
let E = null, arreglo = null, sonando = false, turno = 0;
// Qué tipo de motor es (decide qué estilos y controles tiene).
const tipoMotor = (pista) => (/^sec/.test(pista) || pista === "llamada" || pista === "respuesta" ? "secuencia" : pista === "bajo" ? "bajo" : pista === "pads" ? "pads" : "otro");
function estiloInicial(pista) {
  const k = tipoMotor(pista), o = (E && E.opciones) || {};
  return k === "secuencia" ? "clasico" : k === "bajo" ? "rolling" : k === "pads" ? ((o.pads || {}).progresion || ["i_bII"])[0] : "";
}
const nuevoInst = (uid, pista) => ({uid, pista, estilo: estiloInicial(pista), densidad: 100, octava: 0, compases: 8, seed: null, notas: [], hist: [],
  control: {}, patch: 0, filtro: null, reso: null, candado: false, abierto: true, edits: {}, motivo: 0, ambito: 0,
  extra: {}, papel: "libre", molde: null, perfil: "", variante: 0, resumen: ""});
const nuevoEstado = () => ({compases: 8, abierto: true, vista: -1, entradas: {}, tipos: {}, soloEscena: true, firmas: {}, editadas: {}, quitadas: {},
  beat: {estilo: "groove", densidad: 55, sincopa: 40, frase: 60, seeds: null, c: [], m: [], toques: {}, vacio: false, off: {c: [], m: [36, 38, 39, 42, 46, 41, 45, 48, 49, 51, 60, 62]}, hist: [], candado: false},
  inst: [nuevoInst("bajo", "bajo"), nuevoInst("sinte", "sec0")]});
let S = nuevoEstado();
let escena = null;   // {id, parte (índice), desde (compás donde empieza), largo (compases)}
let tramoSel = null; // [a, b) en compases de la escena: lo que se escucha en loop (null = toda)
// El estado de la escena va dentro del tema (arreglo.taller), sin las notas (se rehacen con las seeds).
function estadoGuardable() {
  const x = JSON.parse(JSON.stringify(S));
  if (!x.beat.fijo) { x.beat.c = []; x.beat.m = []; }   // «fijo»: notas rellenadas desde la base del tramo
  for (const t of x.inst) { if (!t.fijo) t.notas = []; if (t.tocado) t.tocado.toma = "libre"; }
  for (const t of [x.beat, ...x.inst]) t.hist = (t.hist || []).slice(-8);
  return x;
}
let reloj = null;
const guardarLocal = () => { clearTimeout(reloj); reloj = setTimeout(() => { reloj = null; guardarEscena().catch((e) => nota(e.message)); }, 500); };
// Lo que está a medio hacer o a medio guardar, antes de cambiar de escena, de vista o de pantalla.
let haciendo = Promise.resolve();
async function guardarPendiente(esperar) {
  if (esperar) await haciendo;        // solo desde fuera de `hacer` (si no, se esperaría a sí mismo)
  if (reloj) { clearTimeout(reloj); reloj = null; await guardarEscena(); } else await cola;
}

// Las pistas del arreglo que usa el taller (se crean si faltan).
async function preparar(refrescar) {
  if (refrescar || !arreglo) { E = await api("/api/estudio"); arreglo = E.arreglo; leido = JSON.stringify(arreglo); favs = ((arreglo.taller || {})._favs || []).slice(); }
  let cambia = false;
  let kit = arreglo.pistas.find((p) => p.tipo === "kit");
  if (!kit) {
    const salida = (arreglo.pistas.find((p) => p.tipo === "looper") || {}).salida || E.salidas.find((x) => /mc-?101|ch345/i.test(x)) || E.salidas[0];
    kit = {id: "kit-taller", nombre: "Batería MC-101", salida, canal: 8, tipo: "kit", color: "#f0a46b", nivel: 100};
    arreglo.pistas.push(kit); cambia = true;
  }
  if (!arreglo.pistas.some((p) => p.tipo === "bateria")) {
    const salida = E.salidas.find((x) => /circuit/i.test(x)) || E.salidas[0];
    arreglo.pistas.push({id: "bateria", nombre: "Batería (Circuit)", salida, canal: 10, tipo: "bateria", color: "#f2b866", nivel: 100}); cambia = true;
  }
  const filas = SONIDOS.map(([nombre, n, papel]) => ({nombre, nota: n, papel}));
  if (JSON.stringify(kit.filas) !== JSON.stringify(filas)) { kit.filas = filas; cambia = true; }
  for (const id of S.inst.map((t) => t.pista)) {
    if (arreglo.pistas.some((p) => p.id === id)) continue;
    const m = E.motores.find((x) => x.id === id);
    if (!m) continue;
    arreglo.pistas.push({id: m.id, nombre: m.nombre, salida: m.salida, canal: m.canal, tipo: "notas", color: "#8fb8ff", nivel: 100}); cambia = true;
  }
  if (cambia) { if (escena) await guardarEscena(); else await guardarArreglo(); }
}
// Guarda el tema entero tal como está aquí (solo justo después de leerlo fresco: crear o abrir escenas).
let leido = "";      // el tema tal como vino: si no cambió nada, no se vuelve a guardar (abrir una escena no cuenta como cambio)
const igual = (a, b) => a === b || (a && b && typeof a === "object" && typeof b === "object" && Array.isArray(a) === Array.isArray(b)
  && [...new Set([...Object.keys(a), ...Object.keys(b)])].every((k) => igual(a[k], b[k])));
const guardarArreglo = async () => {
  if (leido && igual(JSON.parse(leido), JSON.parse(JSON.stringify(arreglo)))) return;
  leido = "";
  const r = await api("/api/estudio", {arreglo});
  if (r.recargar) { await preparar(true); throw Object.assign(new Error("El tema cambió en otra pantalla justo ahora: vuelve a intentarlo."), {choque: true}); }
  if (r.rev) arreglo.rev = r.rev;
};
const kit = () => arreglo.pistas.find((p) => p.tipo === "kit");
const circuit = () => arreglo.pistas.find((p) => p.tipo === "bateria");
const APARATOS = {c: ["Circuit", CIRCUIT, circuit], m: ["MC-101", SONIDOS, kit]};

// El beat lo compone el baterista (goa/web/baterista.js) de una vez, con todos los sonidos encendidos de las dos
// máquinas como un solo kit.
const PAPEL_SUELTO = {49: "crash", 60: "fx", 62: "fx"};     // en la MC-101, lo que no tiene papel de ritmo
const papelDe = (d, n, papel) => (d === "m" && PAPEL_SUELTO[n]) || papel;
// Los estilos de antes que ya no están sueltos: van al del mismo nombre.
const ESTILO_VIEJO = {psy: "psy", rolling: "rolling", goa: "goa", intro_bombo: "intro", sin_bombo: "sinbombo", climax: "climax", minimal: "minimal"};
function alDia(b) {
  if (ESTILO_VIEJO[b.estilo]) { b.partida = ESTILO_VIEJO[b.estilo]; b.estilo = "groove"; }
  if (!Baterista.ESTILOS[b.partida]) b.partida = b.engranaje ? "engr" : "goa";
  if (b.seeds && !b.seeds.base) b.seeds = null;
  b.propias = b.propias || [];
}
function opcionesBeat() {
  const b = S.beat, c = b.control || {}, a = ajustesCaracter(), sonidos = [];
  for (const d of ["c", "m"]) for (const [, n, papel] of APARATOS[d][1]) if (!b.off[d].includes(n)) sonidos.push({id: `${d}:${n}`, papel: papelDe(d, n, papel)});
  return {sonidos, estilo: b.partida, ritmo: ritmoDe(), quiebre: b.quiebre || "", seeds: b.seeds, propias: b.propias, compases: S.compases, densidad: b.densidad / 100, sincopa: b.sincopa / 100, frase: b.frase / 100,
    variacion: a.variacion, ghost: a.ghost, cajaGhosts: a.caja === "ghosts", cajaPlana: a.caja === "plana", seca: a.caja === "seca", cada: Math.min(S.compases, c.cada || 4), energia: c.energia || 4, swing: c.swing || 0, humano: c.humano ?? 0.3, pocket: !!c.pocket, doblar: !!b.doblar, redobles: b.redobles || "final"};
}
const BEATS_ANTES = 3;      // de cuántas ideas anteriores se aleja la nueva
async function generarBeat(nueva, conservar) {
  if (!abriendo && !conservar) soltarReceta(S.beat);
  const b = S.beat, k = b.receta;
  soltarFijoBeat(S); alDia(b);
  if (nueva || !b.seeds) {
    if (b.seeds) b.hist.push(foto());
    const o = opcionesBeat(), antes = b.hist.slice(-BEATS_ANTES).reverse().filter((h) => h.seeds && h.seeds.base).map((h) => Baterista.componer(Object.assign({}, o, {seeds: h.seeds, propias: h.propias || [], estilo: h.partida || o.estilo})));
    b.toques = {}; b.vacio = false; b.propias = []; b.seeds = Baterista.idea(o, antes);
  }
  const g = Baterista.componer(opcionesBeat());
  b.papeles = g.papeles;
  for (const d of ["c", "m"]) b[d] = APARATOS[d][1].flatMap(([, n]) => (g.notas[`${d}:${n}`] || []).map(([t, v, dur]) => [t, n, v, dur])).sort((x, y) => x[0] - y[0]);
  if (k) for (const [d, p] of [["c", circuit()], ["m", kit()]]) if (k[d]) b[d] = Criar.version(p, b[d], S.compases, k[d]);      // en una parte rellenada, mantiene su intensidad
}
const foto = () => { const b = S.beat; return JSON.parse(JSON.stringify({seeds: b.seeds, propias: b.propias || [], toques: b.toques, vacio: b.vacio, capas: b.capas || {}, estilo: b.estilo,
  densidad: b.densidad, sincopa: b.sincopa, frase: b.frase, caracter: b.caracter || {}, control: b.control || {}, quiebre: b.quiebre || "", off: b.off, engranaje: !!b.engranaje, redobles: b.redobles || "final", partida: b.partida || "", doblar: !!b.doblar})); };
// Lo que suena de un aparato: lo generado, pasado por los ajustes de cada capa, más los pasos tocados a mano.
// Rolls en un paso: [desfase en pulsos, fuerza]. El reloj tiene 6 pulsos por semicorchea: ×2 son fusas exactas,
// ×3 un tresillo de fusas; el largo y la subida siguen en fusas por 2 y 4 pasos (crescendo).
const ROLLS = {r2: ["Roll ×2", [[0, 82], [3, 100]]], r3: ["Roll ×3", [[0, 70], [2, 86], [4, 102]]],
  r4: ["Roll largo · 2 pasos", [0, 3, 6, 9].map((t, i) => [t, 62 + i * 14])], r8: ["Subida · 4 pasos", [...Array(8).keys()].map((i) => [i * 3, 38 + i * 11])]};
function notasBeat(d) {
  const b = S.beat, res = [];
  for (const [, n, papel] of APARATOS[d][1]) {
    if (b.off[d].includes(n)) continue;
    const capa = (b.capas || {})[`${d}:${n}`];
    let fila = b.vacio ? [] : b[d].filter((x) => x[1] === n);
    if (capa) fila = Ritmo.transformar(fila, papel || "perc", S.compases, Object.assign({}, capa, {nota: n, cada: Math.min(S.compases, (b.control || {}).cada || 4)}), (b.control || {}).swing || 0, (b.control || {}).humano ?? 0.3);
    const tapa = new Set();   // los pasos que ocupa un roll
    for (const [k, v] of Object.entries(b.toques)) if (ROLLS[v] && k.startsWith(`${d}:${n}:`)) { const p0 = +k.split(":")[2]; for (const [t] of ROLLS[v][1]) tapa.add(p0 + Math.floor(t / 6)); }
    fila = fila.filter((x) => { const p = Math.floor(x[0] / 6), tq = b.toques[`${d}:${n}:${p}`]; return (tq === undefined || tq === 1) && !tapa.has(p); });
    const hay = new Set(fila.map((x) => Math.floor(x[0] / 6)));
    for (const [k, v] of Object.entries(b.toques)) {
      const [dk, nk, paso] = k.split(":");
      if (!v || dk !== d || +nk !== n || +paso >= S.compases * 16) continue;
      if (ROLLS[v]) { for (const [t, f] of ROLLS[v][1]) if (paso * 6 + t < S.compases * 96) fila.push([paso * 6 + t, n, f, 1]); }
      else if (!hay.has(+paso)) fila.push([paso * 6, n, 108, 3]);
    }
    res.push(...fila);
  }
  return res.sort((x, y) => x[0] - y[0]);
}
// Otra idea para un solo sonido: los demás no se mueven. El bombo y la caja van
// dobladas en las dos máquinas: cambian juntas.
async function otraVoz(d, n) {
  const b = S.beat, antes = foto(), id = `${d}:${n}`, papel = papelDe(d, n, APARATOS[d][1].find((x) => x[1] === n)[2]);
  alDia(b);
  if (!b.seeds) return generarBeat(true);
  const suyas = papel === "bombo" || papel === "caja" ? ["c", "m"].flatMap((q) => APARATOS[q][1].filter((x) => x[2] === papel).map((x) => `${q}:${x[1]}`)) : [id];
  if (b.vacio) for (const q of ["c", "m"]) for (const [, m] of APARATOS[q][1])   // con la grilla vacía, entra solo ese sonido
    if (!suyas.includes(`${q}:${m}`)) for (let p = 0; p < S.compases * 16; p++) b.toques[`${q}:${m}:${p}`] ??= 0;
  b.vacio = false;
  b.toques = Object.fromEntries(Object.entries(b.toques).filter(([k]) => !suyas.some((x) => k.startsWith(x + ":"))));
  const o = opcionesBeat(), suena = Baterista.componer(o);
  // De varias, una de las que más se alejan de lo que sonaba.
  const otras = Baterista.opciones(o, 6, suyas).map((x) => [Baterista.distancia(x.g, suena, o, suyas), x.o]).sort((x, y) => y[0] - x[0]);
  const [cuanto, elegida] = otras[Math.floor(Math.random() * 3)];
  b.seeds = elegida.seeds; b.propias = elegida.propias;
  await generarBeat(false);
  b.hist.push(antes);
  if (!cuanto) nota(papel === "bombo" && caracterDe("bombo") === "recto" ? "El bombo está en «Recto»: elige «Con variaciones» para que cambie." : papel === "caja" && caracterDe("caja") === "recta" ? "La caja está en «Recta»: elige «Con ghosts» para que cambie." : "Ese sonido no tiene otra versión con estos ajustes.");
}
const FIGURAS = {clasico: "figura_clasico", psytrance: "figura_psy"};
// El historial (↶) guarda la idea entera: seed y lo que eligieron las ideas (estilo, figura, molde…).
const IDEA = ["seed", "estilo", "control", "extra", "molde", "resumen"];
const recordar = (t) => { if (t.seed) t.hist.push(JSON.parse(JSON.stringify(Object.fromEntries(IDEA.map((k) => [k, t[k]]))))); };
function volver(t) { const h = t.hist.pop(); if (typeof h === "string") t.seed = h; else if (h) Object.assign(t, h); }
// Lo que se manda a generar: lo que eligieron las ideas, encima tus controles y el estilo y la densidad.
function ajustesDe(t) {
  const tipo = tipoMotor(t.pista);
  if (conPasos(t)) {   // escrito en el step sequencer: suena lo escrito, sin los controles del estilo
    const {pasos, ...x} = t.extra;
    return Object.assign({estilo: "roll", posicion: "todos"}, x, t.densidad < 100 ? {densidad: t.densidad / 100} : {});
  }
  if (tipo === "pads") return {progresion: t.estilo, densidad: t.densidad / 100};
  if (tipo === "otro") return {densidad: t.densidad / 100};
  if (tipo === "secuencia" && motorGen(t) === "bajo") return {estilo: t.estilo, densidad: t.densidad / 100, gate: (t.control || {}).gate ?? 0.55, aires: (t.control || {}).aires ?? 0, conversa: (t.control || {}).conversa || 0,
    nota_uno: !!(t.control || {}).nota_uno, nota_uno_vel: (t.control || {}).nota_uno_vel || 90,
    tras_bombo: !!(t.control || {}).tras_bombo, alto_max: (t.control || {}).alto_max ?? 24};
  const a = {...(t.extra || {}), ...t.control, estilo: t.estilo, densidad: t.densidad / 100};
  delete a.seed;
  if (tipo === "bajo") { a.aires = a.aires ?? 0; delete a.gestos; }
  else if (SIN_VIDA.includes(t.estilo)) delete a.gestos; else a.gestos = a.gestos ?? 0.5;
  if (!FIGURAS[t.estilo]) delete a.figura;
  if (t.estilo === "goapsy" || t.estilo === "biblioteca" || t.estilo === "acidotd3" || t.estilo === "flauta")   // la línea trae su ritmo y sus largos
    for (const k of ["figura", "posicion", "raga", "gate", "fusas", "fusas_frase", "operadores", "operador_frase", "frase", "remate"]) delete a[k];
  if (t.estilo === "psygoa") {
    // PsyGoaEngine (Gemini): el original trae su ritmo, sus largos y sus slides (como en el Estudio).
    for (const k of ["figura", "posicion", "raga", "gate", "fusas", "fusas_frase", "operadores", "operador_frase", "frase", "remate"]) delete a[k];
    a.psygoa_guia = a.psygoa_guia || "yantra";
    a.psygoa_compases = a.psygoa_compases || 4;
    const mac = {};
    for (const k of Object.keys(a)) if (k.startsWith("pgm_")) { mac[k.slice(4)] = a[k]; delete a[k]; }
    if (a.psygoa_vincular === false || a.psygoa_vincular === "false") { a.psygoa_vincular = false; a.psygoa_macros = JSON.stringify(mac); }
    else { a.psygoa_vincular = true; delete a.psygoa_escala; delete a.psygoa_macros; }
  }
  return a;
}
const seedAlAzar = () => [0, 0].map(() => Math.floor(Math.random() * 65536).toString(16).toUpperCase().padStart(4, "0")).join("-");
const conPasos = (t) => t.estilo === "roll" && !!(t.extra || {}).pasos;
const enRelacion = (t) => !conPasos(t) && S.relacion && S.relacion.activa && tipoMotor(t.pista) === "secuencia" && motorGen(t) !== "bajo";
// Una parte rellenada trae las notas ya hechas; al generar de nuevo vuelven los ajustes de la base que iban dentro.
function soltarFijo(t) {
  const v = t.fijo && t.previo;
  if (v) {
    const edits = Object.fromEntries(Object.entries(v.edits || {}).filter(([, x]) => x === 0));
    for (const [k, x] of Object.entries(t.edits || {})) { const [paso, alt] = k.split(":").map(Number); edits[`${paso}:${alt - 12 * (v.octava || 0)}`] = x; }
    Object.assign(t, {octava: tope((t.octava || 0) + (v.octava || 0), -4, 4), motivo: t.motivo || v.motivo || 0, ambito: t.ambito || v.ambito || 0,
      edits, compases: t.compases === v.L ? v.compases : t.compases});
    if (v.tocado) t.tocado = v.tocado;
  }
  delete t.fijo; delete t.previo;
}
function soltarFijoBeat(x) {
  const b = x.beat, v = b.fijo && b.previo;
  if (v) { b.capas = Object.assign({}, v.capas, b.capas); if (b.redobles === "todos") b.redobles = v.redobles; if (x.compases === v.L) x.compases = v.compases; }
  delete b.fijo; delete b.previo;
}
// Una parte rellenada es una versión reducida de la base según su energía (la receta). Al abrirla se rehace así; pero lo
// que tú generas aquí es una composición nueva y sale completo. «Reducir a la energía» vuelve a aplicarla.
let abriendo = false;
function soltarReceta(x) { if (x.receta) { x.recetaDe = x.receta; delete x.receta; } }
function volverReceta(x) { if (x.recetaDe) { x.receta = x.recetaDe; delete x.recetaDe; } }
const nivelReceta = (r) => Math.round(100 * ((r || {}).nivel ?? ((r || {}).c || (r || {}).m || {}).nivel ?? 1));
function avisoReceta(x, rehacer, vacio) {
  const r = x.receta || x.recetaDe;
  if (!r || nivelReceta(r) >= 97) return null;
  return el("div", {className: "fila"}, x.receta
    ? [el("span", {className: "mut", textContent: vacio ? "Quedó sin notas al rellenar, por la poca energía de esta parte. Genera lo que quieras: sale completo." : `Rellenada al ${nivelReceta(r)} % de la base, por la energía de esta parte. Lo que generes aquí sale completo.`}),
      boton("Completar", () => hacer(() => rehacer(false)), {title: "La misma idea con todas sus notas"})]
    : [el("span", {className: "mut", textContent: "Compuesto aquí: suena completo."}),
      boton(`Reducir a la energía (${nivelReceta(r)} %)`, () => hacer(async () => { volverReceta(x); await rehacer(true); }), {title: "La misma idea con menos notas, como en el relleno"})]);
}
const segunReceta = (t, notas) => (t.receta ? Criar.version({id: t.uid, papel: tipoMotor(t.pista), tipo: "notas"}, notas, t.compases || 8, t.receta) : notas);
async function generarPista(t, nueva, conservar) {
  if (!abriendo && !conservar) soltarReceta(t);
  soltarFijo(t);
  if (t.tocado) return clipTocado(t, nueva);   // lo tocado en la MicroFreak: tu ritmo con el estilo y la seed
  if (conRitmoFreak(t)) return ritmoFreak(t, nueva);
  if (enRelacion(t)) { if (nueva) { recordar(t); t.seed = seedAlAzar(); } return generarJuntas(conservar); }
  // «Otra idea» sobre pasos escritos: mantiene su ritmo y la seed cambia las alturas (como un molde).
  const dePasos = nueva && conPasos(t);
  if (dePasos) { recordar(t); t.extra = Object.assign({}, t.extra, {roll_seed: true, roll_molde: t.extra.roll_molde || t.extra.roll}); }
  const c0 = t.control || {};
  if (t.estilo === "psytrance" && c0.figura === "melodia" && c0.lead_tipo === "noventa")
    t.compases = Math.max(t.compases || 8, +(c0.lead90_largo ?? 32));   // el lead 90s dura su evolución (16 o 32)
  if (t.estilo === "psytrance" && c0.figura === "melodia" && c0.lead_tipo === "psy")
    t.compases = Math.max(t.compases || 8, +(c0.leadpsy_largo ?? 16));  // el lead psy: bloques de 16 con su corte
  const lead = conversa(t) ? leadDe(t) : null;
  const r = await api("/api/estudio/generar", {motor: motorGen(t), compases: t.compases || 8, ajustes: ajustesDe(t), cuantas: 1,
    lead: lead && lead.notas.length ? {notas: notasInst(lead), compases: lead.compases || 8} : undefined,
    seeds: !nueva && t.seed ? [t.seed] : undefined, armonia: armoniaPara(t), armonia_modo: "pura", desde_bloque: desdeBloque()});
  const c = r.candidatas[0];
  if (nueva && !dePasos) recordar(t);
  t.seed = c.seed; ponerModula(t, c.clip.modula); t.notas = segunReceta(t, c.clip.notas); t.contexto = contextoDe(t, c.clip.contexto);
  if (motorGen(t) !== "bajo" && tipoMotor(t.pista) === "secuencia") await rehacerConversa([t]);
}
// Con la Relación prendida, las secuencias se generan juntas: se escuchan entre ellas según su papel.
async function generarJuntas(conservar) {
  const seqs = S.inst.filter(enRelacion);
  if (!seqs.length) return;
  if (!abriendo && !conservar) seqs.forEach(soltarReceta);
  for (const t of seqs) if (!t.seed) t.seed = seedAlAzar();
  const R = S.relacion, roles = Object.fromEntries(seqs.filter((t) => t.papel && t.papel !== "libre").map((t) => [t.pista, t.papel]));
  const r = await api("/api/estudio/juntas", {compases: Math.max(...seqs.map((t) => t.compases || 8)),
    pedidos: seqs.map((t) => ({motor: t.pista, ajustes: ajustesDe(t), seed: t.seed})), armonia: armoniaEscena(),
    vinculo: Object.assign({roles, estilo: R.estilo || "", seed: R.seed || "vinculo", registro: R.registro ?? 0.6, densidad: R.densidad || 0}, R.ajustes || {})});
  for (const t of seqs) {
    const x = r.pistas[t.pista];
    if (!x) continue;
    t.seed = x.seed; ponerModula(t, x.modula); t.notas = segunReceta(t, x.notas.filter((n) => n[0] < (t.compases || 8) * 96)); t.contexto = contextoDe(t, x.contexto);
  }
  await rehacerConversa(seqs);
  const juntas = seqs.filter((t) => (r.pistas[t.pista] || {}).compartido).map(nombreInst);
  if (juntas.length) avisar(`${juntas.join(" y ")} salen por la misma máquina y canal: en la Relación se oyen como una sola.`);
}
// Lo que suena de un instrumento: lo generado, con motivo (repetir los primeros compases), ámbito (plegar por
// octavas alrededor del centro), octava y las notas puestas o quitadas a mano en el editor.
function notasInst(t) {
  const L = t.compases || 8;
  let ns = t.notas.map((x) => x.slice());
  if (t.motivo && t.motivo < L) {
    const base = ns.filter((x) => x[0] < t.motivo * 96);
    ns = [];
    for (let b = 0; b < L; b += t.motivo) for (const [p, ...r] of base) if (p + b * 96 < L * 96) ns.push([p + b * 96, ...r]);
  }
  if (t.ambito && ns.length) {
    const alturas = ns.map((x) => x[1]).sort((a, b) => a - b), centro = alturas[Math.floor(alturas.length / 2)], medio = t.ambito / 2;
    for (const x of ns) { while (x[1] > centro + medio) x[1] -= 12; while (x[1] < centro - medio) x[1] += 12; }
  }
  for (const x of ns) x[1] = Math.max(0, Math.min(127, x[1] + 12 * t.octava));
  const ed = t.edits || {}, clave = (x) => `${Math.floor(x[0] / 6)}:${x[1] - 12 * t.octava}`;
  ns = ns.filter((x) => ed[clave(x)] !== 0);
  const hay = new Set(ns.map(clave));
  for (const [k, v] of Object.entries(ed)) {
    if (v !== 1 || hay.has(k)) continue;
    const [paso, alt] = k.split(":").map(Number);
    if (paso < L * 16) ns.push([paso * 6, Math.max(0, Math.min(127, alt + 12 * t.octava)), 100, 5]);
  }
  return ns.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
}

// Las notas de toda la escena por pista: cada sonido del beat, el bajo y el sinte con su carril de entradas.
const largo = () => (escena ? escena.largo : S.compases);
const ENTRADAS = [["directo", "Directo"], ["crece2", "Crece en 2"], ["crece4", "Crece en 4"], ["subida", "Con subida"], ["fill", "Con fill de caja"]];
function notasEscena() {
  if (S.conector && conectado) {   // un conector: sus notas ya vienen armadas para toda la escena
    const res = {c: conectado.c.map((x) => x.slice()), m: conectado.m.map((x) => x.slice())};
    for (const t of S.inst) res[t.uid] = (conectado.inst[t.pista] || []).map((x) => x.slice());
    return res;
  }
  const L = largo(), res = {c: [], m: []}, fills = new Set();
  const entra = (clave) => S.tipos[clave] || "directo";
  for (const d of ["c", "m"]) {
    const todas = notasBeat(d);
    for (const [, n] of APARATOS[d][1]) {
      if (S.beat.off[d].includes(n)) continue;
      const clave = `${d}:${n}`;
      res[d].push(...Ritmo.extender(todas.filter((x) => x[1] === n), S.compases, L, S.entradas[clave], entra(clave), n));
      if (entra(clave) === "fill") Ritmo.tramos(S.entradas[clave], L).forEach(([a]) => a > 0 && fills.add(a));
    }
  }
  for (const t of S.inst) {
    const k = t.uid;
    res[k] = Ritmo.extender(notasInst(t), t.compases || 8, L, S.entradas[k], entra(k) === "subida" ? "directo" : entra(k));
    if (entra(k) === "fill") Ritmo.tramos(S.entradas[k], L).forEach(([a]) => a > 0 && fills.add(a));
  }
  if (fills.size) res.c = Ritmo.conFills(res.c, [...fills], 62);
  const fl = S.beat.fills || {};
  if (fl.cada && (fl.notas || []).length) {
    const choca = transicionAlFinal() && (S.choque || "transicion") === "transicion";
    for (let b = fl.cada - 1, k = 0; b < L; b += fl.cada, k++) {
      if (choca && b === L - 1) continue;   // gana la transición: el último fill no va
      const fin = (b + 1) * 96, ini = fin - fl.largo * 6, f = fl.notas[k % fl.notas.length];
      res.c = res.c.filter(([t, n]) => !(t >= ini && t < fin && (n === 60 || n === 62)));
      for (const [t, n, v, d] of f) res.c.push([ini + t, n, v, d]);
    }
  }
  res.c.sort((x, y) => x[0] - y[0]); res.m.sort((x, y) => x[0] - y[0]);
  return res;
}
let escuchaVuelta = false;   // escuchando el final del conector y el comienzo de B (para afinar el silencio)
async function escuchar() {
  escuchaVuelta = false;
  // El Modo Estudio puede haberse apagado en otra pantalla: se mira siempre antes de escuchar.
  const est0 = await api("/api/estudio/estado");
  if (!est0.activo) E.estado = await api("/api/estudio/modo", {activo: true});
  const [a, b] = tramoSel || [0, largo()], ns = notasEscena(), pre = escena ? prefijo(escena.id) : "";
  // Una pista que editaste a mano en la línea suena como quedó allá; una que borraste allá no suena. Con `clip`, Yantra
  // respeta además su recorte, silencios, transposición y modificadores.
  const de = (k) => (S.quitadas[k] ? [] : S.editadas[k] && arreglo.clips[pre + k] ? arreglo.clips[pre + k].notas : ns[k] || []);
  const voz = (k, pista) => ({pista, notas: de(k), clip: pre + k, corte: a * 96, largo: largo()});
  // Cada instrumento con su contexto armónico: suena con la armonía de la parte (viaje, tono, acordes), como en la línea.
  const junto = [voz("m", kit().id), ...S.inst.filter((t) => arreglo.pistas.some((p) => p.id === t.pista))
    .map((t) => Object.assign(voz(t.uid, t.pista), {contexto: S.editadas[t.uid] && arreglo.clips[pre + t.uid] ? arreglo.clips[pre + t.uid].contexto : (t.contexto || contextoEscena())}))];
  const desde = ((escena ? escena.desde : 0) + a) * 16;
  await api("/api/estudio/escuchar", {...voz("c", circuit().id), junto, compases: b - a, desde, pasos: (b - a) * 16, loop: true, solo: S.soloEscena !== false,
    limpio: !S.conector && !$("efectos").checked});
  sonando = true; seguirCursor();
  const est = await api("/api/estudio/estado");
  nota(est.reloj ? (tramoSel ? `Sonando en loop del compás ${a + 1} al ${b}.` : "Sonando en loop.") : "Listo, pero sin reloj: dale play a la Circuit.");
}
// El cursor: en qué compás de la escena va.
let cursor = null;
function seguirCursor() {
  if (cursor) return;
  cursor = setInterval(async () => {
    if (!sonando) { clearInterval(cursor); cursor = null; marcarCursor(-1); return; }
    try {
      const e = await api("/api/estudio/estado");
      if (sonando && (!e.escuchando || !e.activo)) {   // otra pantalla cortó la escucha o apagó el Modo Estudio
        sonando = false; marcarCursor(-1);
        nota(e.activo ? "La escucha se cortó desde otra pantalla: dale a Escuchar de nuevo." : "Se apagó el Modo Estudio: dale a Escuchar y vuelve a encenderse.");
        return;
      }
      if (PS) PS.reloj = {paso: Math.max(0, (e.compas - (escena ? escena.desde : 0)) * 16), en: performance.now(), bpm: e.bpm || 140};
      marcarCursor(Math.floor(e.compas) - (escena ? escena.desde : 0));
    } catch (e) { /* sin servidor un momento */ }
  }, 300);
}
function marcarCursor(bar) {
  document.querySelectorAll(".regla .c.ahora").forEach((x) => x.classList.remove("ahora"));
  const x = document.querySelector(`.regla .c[data-b="${bar}"]`);
  if (x) x.classList.add("ahora");
}
async function parar() {
  sonando = false; escuchaVuelta = false; marcarCursor(-1);
  try { await api("/api/estudio/escuchar", {}); nota("Detenido."); } catch (e) { nota("No pude parar: " + e.message); }
}

// Todo cambio pasa por aquí: hace el trabajo, repinta y, si estaba sonando, reemplaza el loop.
// Un aviso que dejó la acción (los roles de la formación, a dónde se llevó algo…) no lo tapa «Sonando en loop».
let aviso = "";
const avisar = (texto) => { aviso = texto; nota(texto); };
function hacer(fn) { const p = hacerYa(fn); haciendo = p.catch(() => {}); return p; }
// Deshacer: cómo estaba la escena antes de cada cambio hecho aquí (al abrir otra escena se empieza de nuevo).
let pasos = [], deshaciendo = false;
async function deshacer() {
  if (!pasos.length) return nota("Nada que deshacer en esta escena.");
  deshaciendo = true;
  try {
    await hacer(async () => {
      const antes = JSON.parse(pasos.pop()), puesto = Object.fromEntries(S.inst.map((t) => [t.uid, t.puesto]));
      // Lo que se sabe de la línea de tiempo es de ahora: si no, creería que la editaste allá.
      for (const k of ["firmas", "editadas", "quitadas"]) antes[k] = S[k];
      for (const t of antes.inst) { if (puesto[t.uid]) t.puesto = puesto[t.uid]; else delete t.puesto; }
      S = antes; avisar("Deshecho.");
    });
  } finally { deshaciendo = false; }
}
async function hacerYa(fn) {
  const mio = ++turno;
  document.body.style.cursor = "progress";
  aviso = "";
  const foto_ = escena && !S.conector ? JSON.stringify(S) : "", de = escena && escena.id;
  try {
    await fn();
    if (foto_ && escena && escena.id === de && !deshaciendo && JSON.stringify(S) !== foto_) { pasos.push(foto_); if (pasos.length > 40) pasos.shift(); }
    guardarLocal(); pintar(); if (sonando && mio === turno) await (escuchaVuelta ? escucharVuelta() : escuchar()); if (aviso) nota(aviso); }
  catch (e) { nota(e.message); }
  finally { document.body.style.cursor = ""; }
}

function selector(valor, opciones, alCambiar, rotulo, flechas) {
  const s = el("select", {onchange: (ev) => alCambiar(ev.target.value)}, opciones.map(([v, t]) => el("option", {value: v, textContent: t})));
  // Con `flechas`, ↓ → pasan al siguiente y ↑ ← al anterior sin abrir la lista (para ir probando patches).
  if (flechas) s.onkeydown = (ev) => {
    const d = {ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1}[ev.key];
    if (!d || ev.altKey || ev.ctrlKey || ev.metaKey) return;
    ev.preventDefault();
    const i = Math.max(0, Math.min(s.options.length - 1, s.selectedIndex + d));
    if (i !== s.selectedIndex) { s.selectedIndex = i; alCambiar(s.value); }
  };
  s.value = valor; s.setAttribute("aria-label", rotulo); return s;
}
function deslizador(valor, max, alCambiar, rotulo, ver) {
  const out = el("span", {textContent: ver(valor)});
  const r = el("input", {type: "range", min: 0, max, step: 5, value: valor, oninput: (ev) => { out.textContent = ver(+ev.target.value); }, onchange: (ev) => alCambiar(+ev.target.value)});
  r.setAttribute("aria-label", rotulo); return [r, out];
}
const boton = (textContent, onclick, props) => el("button", Object.assign({type: "button", textContent, onclick}, props));

async function volumen(d, n, v) {
  try {
    const t = APARATOS[d][2](); t.mezcla_drum = Object.assign({}, t.mezcla_drum, {[n]: v});
    await guardarEscena(); if (sonando) await escuchar();
  } catch (e) { nota(e.message); }
}
// Un paso de la grilla: en «todos» cambia ese paso en cada compás.
function tocarPaso(d, n, i, encendido) {
  const b = S.beat;
  if (b.off[d].includes(n)) b.off[d] = b.off[d].filter((x) => x !== n);
  const compases = S.vista < 0 ? [...Array(S.compases).keys()] : [S.vista];
  const herr = S.herr || "golpe";
  for (const c of compases) {
    const k = `${d}:${n}:${c * 16 + i}`;
    b.toques[k] = herr === "golpe" ? (encendido ? 0 : 1) : b.toques[k] === herr ? 0 : herr;
  }
}
// Ajustes de una capa (se abre tocando el nombre del sonido).
const MODOS = [["estilo", "Del estilo"], ["eucl", "Euclídeo"], ["azar", "Azar con peso"]];
const PLANTILLAS = [["plana", "Sin máscara"], ["pulso", "Fuertes en el pulso"], ["contra", "Contratiempo"], ["debiles", "Débiles (sincopada)"], ["cola", "Cola del compás"]];
function filaMascara(c, poner, nombre) {
  const valores = Array.isArray(c.mascara) ? c.mascara : Ritmo.MASCARAS[c.mascara] || Ritmo.MASCARAS.plana;
  const nombreDe = Array.isArray(c.mascara) ? "propia" : c.mascara;
  const barras = valores.map((v, i) => boton("", () => {
    const nuevos = [...valores]; nuevos[i] = v <= 0 ? 100 : v - 25;   // 100 → 75 → 50 → 25 → 0 → 100
    poner({mascara: nuevos});
  }, {className: "barra" + (i % 4 ? "" : " uno"), style: `--p:${v}%`, title: `Paso ${i + 1}: ${v}%`, ariaLabel: `Probabilidad paso ${i + 1} ${nombre}: ${v}%`}));
  return [el("label", {className: "ctl"}, [el("span", {textContent: "Máscara"}),
      selector(nombreDe, [...PLANTILLAS, ...(nombreDe === "propia" ? [["propia", "Propia"]] : [])], (v) => v !== "propia" && poner({mascara: v}), `Máscara ${nombre}`)]),
    ...(nombreDe !== "plana" ? [el("label", {className: "ctl"}, [el("span", {textContent: "Sorteo"}),
      selector(c.sorteo, [["nunca", "Fijo (el loop se repite)"], ["frase", "Nuevo en cada frase"], ["compas", "Nuevo en cada compás"]], (v) => poner({sorteo: v}), `Sorteo ${nombre}`)])] : []),
    el("div", {className: "mascara", title: "Toca una barra para bajar su probabilidad"}, barras)];
}
const ACENTOS = [["natural", "Como viene"], ["negras", "En las negras"], ["contra", "A contratiempo"], ["tres", "Cada 3 pasos"], ["cinco", "Cada 5 pasos"]];
const capaDe = (clave) => Object.assign({}, Ritmo.DEFECTO, (S.beat.capas || {})[clave]);
function cambiarCapa(d, n, cambios) {
  return hacer(async () => {
    const b = S.beat, clave = `${d}:${n}`, apagado = b.off[d].includes(n);
    b.capas = Object.assign({}, b.capas, {[clave]: Object.assign(capaDe(clave), cambios)});
    if (apagado) { b.off[d] = b.off[d].filter((x) => x !== n); await generarBeat(false); }
  });
}
function panelCapa(d, n, nombre) {
  const c = capaDe(`${d}:${n}`), poner = (cambios) => cambiarCapa(d, n, cambios);
  const barra = (rotulo, clave, max, ver, paso) => {
    const [r, out] = deslizador(c[clave], max, (v) => poner({[clave]: v}), `${rotulo} ${nombre}`, ver);
    if (paso) r.step = paso;
    return el("label", {className: "ctl"}, [el("span", {textContent: rotulo}), r, out]);
  };
  const modo = el("div", {className: "fila"}, MODOS.map(([id, t]) => boton(t, () => poner({modo: id, densidad: id === "estilo" ? 50 : c.modo === "estilo" ? 30 : c.densidad}),
    {className: c.modo === id ? "sel" : "", ariaPressed: String(c.modo === id)})));
  const controles = [
    barra(c.modo === "estilo" ? "Menos / más" : "Densidad", "densidad", 100, (v) => c.modo === "estilo" ? (v === 50 ? "igual" : (v > 50 ? "+" : "−") + Math.abs(v - 50) * 2 + "%") : `${Math.round(v / 100 * (c.modo === "eucl" ? c.largo : 16))} golpes`),
    ...(c.modo === "eucl" ? [barra("Ciclo (pasos)", "largo", 16, (v) => String(v), 1), barra("Giro", "giro", 15, (v) => String(v), 1),
      el("label", {className: "ctl"}, [el("span", {textContent: "Fase"}), selector(String(c.fase), [["0", "Quieta"], ["1", "Avanza un paso"], ["-1", "Retrocede un paso"]], (v) => poner({fase: +v}), `Fase ${nombre}`)]),
      ...(c.fase ? [el("label", {className: "ctl"}, [el("span", {textContent: "Se corre"}), selector(String(c.faseCada), [1, 2, 4, 8].map((x) => [String(x), x === 1 ? "cada compás" : `cada ${x} compases`]), (v) => poner({faseCada: +v}), `Fase cada ${nombre}`)])] : [])] : []),
    barra("Variación", "variar", 100, (v) => v + "%"),
    el("label", {className: "ctl"}, [el("span", {textContent: "Acentos"}), selector(c.acento, ACENTOS, (v) => poner({acento: v}), `Acentos ${nombre}`)]),
    ...(c.acento !== "natural" ? [barra("Fuerza del acento", "fuerza", 100, (v) => v + "%")] : [])];
  return el("div", {className: "capa"}, [modo, el("div", {className: "ctls"}, controles), ...filaMascara(c, poner, nombre),
    boton("Volver a lo normal", () => hacer(async () => { const x = Object.assign({}, S.beat.capas); delete x[`${d}:${n}`]; S.beat.capas = x; }))]);
}
// Puntos de partida: qué sonidos entran, sus controles y el carácter. La idea sale nueva cada vez.
const TODOS = SONIDOS.map((x) => x[1]);
// Familias: rectos (bombo parejo, todo cae en el pulso o a contratiempo) y sincopados (las capas juegan en contra).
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
function partirDe(id) {
  return hacer(async () => {
    const b = S.beat, g = GROOVES[id], antes = foto();
    Object.assign(b, {estilo: g.estilo || "groove", densidad: g.densidad, sincopa: g.sincopa, frase: g.frase, caracter: g.caracter, control: Object.assign({}, g.control), quiebre: "",
      capas: {}, partida: id});
    // La formación es tuya: el tipo de beat no prende ni apaga sonidos, genera con los que tienes encendidos.
    await generarBeat(true);
    b.hist.pop(); b.hist.push(antes);   // ↶ vuelve al beat que había, con sus ajustes
  });
}

function grilla(d) {
  const [titulo, sonidos, pista] = APARATOS[d], mezcla = pista().mezcla_drum || {};
  const base = Math.max(0, S.vista) * 16, hay = new Map(notasBeat(d).map((n) => [`${n[1]}:${Math.floor(n[0] / 6)}`, n[2]]));
  const apagados = d === "m" ? sonidos.filter(([, n]) => S.beat.off[d].includes(n)).length : 0;
  const visibles = apagados && !S.todos ? sonidos.filter(([, n]) => !S.beat.off[d].includes(n) || S.sel === `${d}:${n}`) : sonidos;
  const filas = visibles.map(([nombre, n, papel]) => {
    const on = !S.beat.off[d].includes(n);
    const [vol] = deslizador(mezcla[n] ?? 100, 150, (v) => volumen(d, n, v), `Volumen ${titulo} ${nombre}`, (v) => v + "%");
    vol.title = `${mezcla[n] ?? 100}%`;
    const pasos = [...Array(16).keys()].map((i) => {
      const lleno = hay.has(`${n}:${base + i}`), roll = ROLLS[S.beat.toques[`${d}:${n}:${base + i}`]];
      const aveces = !lleno && S.vista < 0 && [...Array(S.compases).keys()].some((c) => hay.has(`${n}:${c * 16 + i}`));
      return el("button", {type: "button", className: "paso" + (lleno ? " on" : "") + (aveces ? " aveces" : "") + (i % 4 ? "" : " uno"), title: aveces ? "Suena en otros compases" : "", ariaLabel: `${titulo} ${nombre} paso ${i + 1}`, textContent: roll ? (roll[1].length > 4 ? "≋" : "×" + roll[1].length) : "", ariaPressed: String(lleno), style: lleno ? `--f:${Math.round(28 + 72 * Math.min(1, Math.max(0, (hay.get(`${n}:${base + i}`) - 30) / 85)))}%` : "",
        onclick: () => hacer(async () => { const antes = S.beat.off[d].includes(n); tocarPaso(d, n, i, lleno); if (antes) await generarBeat(false); })});
    });
    const clave = `${d}:${n}`, capa = (S.beat.capas || {})[clave], rol = on && !S.beat.vacio && !["bombo", "caja"].includes(papel) ? Baterista.NOMBRE_PAPEL[(S.beat.papeles || {})[clave]] || "" : "", propia = capa && capa.modo && capa.modo !== "estilo";
    const otra = papelDe(d, n, papel) !== "crash" || propia ? boton("⟳", () => (propia
      ? cambiarCapa(d, n, {semilla: (capa.semilla || 1) + 1, giro: ((capa.giro || 0) + 1 + Math.floor(Math.random() * 5)) % (capa.largo || 16)})
      : hacer(() => otraVoz(d, n))), {disabled: !on, title: `Otra idea solo para ${nombre.replace(/^Drum \d · /, "").toLowerCase()}`, ariaLabel: `Otra idea ${titulo} ${nombre}`}) : el("span");
    return el("div", {className: "son" + (on ? "" : " apagado")}, [boton(on ? "●" : "○", () => hacer(async () => {
      S.beat.off[d] = on ? [...S.beat.off[d], n] : S.beat.off[d].filter((x) => x !== n); await generarBeat(false, on);
    }), {title: on ? "Actúa" : "No actúa"}), el("button", {type: "button", onclick: () => hacer(async () => { S.sel = S.sel === clave ? "" : clave; }), className: "nom" + (S.sel === clave ? " sel" : ""), title: `${rol ? `En este beat: ${rol.toLowerCase()}. ` : ""}Toca para densidad, patrón y acentos`, ariaLabel: `${titulo} ${nombre}: ajustes`},
      [el("span", {textContent: nombre + (capa ? " •" : "")}), rol && !propia ? el("small", {textContent: rol}) : null]), otra, vol, ...pasos]);
  });
  const i = visibles.findIndex(([, n]) => S.sel === `${d}:${n}`);
  if (i >= 0) filas.splice(i + 1, 0, panelCapa(d, visibles[i][1], visibles[i][0]));
  return [el("div", {className: "aparato", textContent: titulo}), ...filas,
    apagados ? el("div", {className: "fila"}, [boton(S.todos ? "Ocultar los apagados" : `+ Agregar sonido (${apagados})`, () => hacer(async () => { S.todos = !S.todos; }))]) : null].filter(Boolean);
}
// Los controles finos, plegados: valen sobre la misma idea (misma seed).
function control(x, filas, regenerar) {
  x.control = x.control || {};
  const fila = ([clave, rotulo, defecto, opciones, max]) => {
    const poner = (v) => hacer(async () => { x.control[clave] = v; await regenerar(); });
    const valor = x.control[clave] ?? defecto;
    if (opciones) return el("label", {className: "ctl"}, [el("span", {textContent: rotulo}), selector(String(valor), opciones.map(([v, t]) => [String(v), t]), (v) => poner(opciones.find((o) => String(o[0]) === v)[0]), rotulo)]);
    const [r, out] = deslizador(Math.round(valor * 100), max || 100, (v) => poner(v / 100), rotulo, (v) => v + "%");
    return el("label", {className: "ctl"}, [el("span", {textContent: rotulo}), r, out]);
  };
  return el("details", {open: !!x.abreControl, ontoggle: (ev) => { x.abreControl = ev.target.open; guardarLocal(); }},
    [el("summary", {textContent: "Control"}), el("div", {className: "ctls"}, filas.map(fila))]);
}
const CONTROL_BEAT = [["cada", "Frase de", 4, [[2, "2 compases"], [4, "4 compases"], [8, "8 compases"]]],
  ["swing", "Swing", 0], ["humano", "Fuerza humana", 0.3],
  ["energia", "Capas", 4, [[1, "Solo bombo"], [2, "+ hats"], [3, "+ caja y percusión"], [4, "Todas"]]]];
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
// Goa to Psytrance (goa/goapsy.py) y la biblioteca de MIDIs: sus moldes y clips se piden una vez.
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
// El filtro de «Goa to Psytrance» va en la modulación del clip: reemplaza la fila que puso él y deja las tuyas.
const MARCA_GOAPSY = 77077;
function ponerModula(t, nueva) {
  const filas = ((t.modula || {}).filas || []).filter((f) => f.semilla !== MARCA_GOAPSY);
  const antes = ((t.modula || {}).filas || []).find((f) => f.semilla === MARCA_GOAPSY);
  if (antes && nueva) nueva = {...nueva, filas: nueva.filas.map((f) => ({...f, on: antes.on}))};   // si la apagaste, sigue apagada
  if (nueva) t.modula = {maquina: filas.length ? t.modula.maquina : nueva.maquina, filas: [...nueva.filas, ...filas]};
  else if (t.modula) t.modula = {...t.modula, filas};
}
// La capa alta del bajo «dos capas» se puede poner en otro instrumento: la genera el motor del bajo.
const CAPA_ALTA = "goa90_alta";
const motorGen = (t) => (tipoMotor(t.pista) === "secuencia" && t.estilo === CAPA_ALTA ? "bajo" : t.pista);
// Conversación: el bajo contesta donde calla el lead y adelanta su próxima nota.
const SIN_CONVERSA = ["dub", "sub", "zenon", "goa90_grave"];
const conversa = (t) => motorGen(t) === "bajo" && !SIN_CONVERSA.includes(t.estilo) && ((t.control || {}).conversa || 0) > 0;
const vocesDe = (t) => S.inst.filter((x) => x !== t && tipoMotor(x.pista) === "secuencia" && motorGen(x) !== "bajo");
const leadDe = (t) => { const v = vocesDe(t); return v.find((x) => x.uid === (t.control || {}).conversa_con) || v.find((x) => x.papel === "protagonista") || v[0]; };
// Solo los Goa 90: una nota en cada bombo, con su velocidad.
const VELS = [20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 127].map((v) => [v, String(v)]);
const ALTOS = [[24, "Como el estilo"], [0, "Nada: solo la raíz"], [1, "♭2 (1 semitono)"], [2, "2.ª (2)"], [3, "♭3 (3)"], [4, "3.ª (4)"], [5, "4.ª (5)"], [6, "♭5 (6)"], [7, "5.ª (7)"], [8, "♭6 (8)"], [9, "6.ª (9)"], [10, "♭7 (10)"], [11, "7.ª (11)"], [12, "Octava (12)"]];
const EN_BOMBO = (e) => String(e).startsWith("goa90") || e === "dub" || e === "sub";
const controlAlto = ["alto_max", "Hasta dónde sube", 24, ALTOS];
const controlUno = (t) => { const c = t.control || {}, goa = String(t.estilo).startsWith("goa90"); return [
  EN_BOMBO(t.estilo) && ["tras_bombo", "Entra", false, [[false, "En el bombo, como el estilo"], [true, "Después del bombo"]]],
  goa && !c.tras_bombo && ["nota_uno", "Nota en el 1", false, [[false, "Como el estilo"], [true, "Con nota en cada bombo"]]],
  goa && !c.tras_bombo && c.nota_uno && ["nota_uno_vel", "Velocidad de la nota en el 1", 90, VELS]].filter(Boolean); };
function controlConversa(t) {
  if (SIN_CONVERSA.includes(t.estilo)) return [];
  const voces = vocesDe(t);
  return [["conversa", "Conversa con el lead", 0], conversa(t) && voces.length > 1 && ["conversa_con", "Lead", "", [["", "Automático"], ...voces.map((x) => [x.uid, nombreInst(x)])]]].filter(Boolean);
}
// Cambió un lead: los bajos que conversan con él se rehacen con su misma seed.
async function rehacerConversa(cambiados) {
  for (const b of S.inst) if (conversa(b) && b.seed && !b.fijo && !b.tocado && cambiados.includes(leadDe(b))) await generarPista(b, false, true);
}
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
    ["leadpsy_largas", "Largas (nunca pegadas)", 0.5], ["leadpsy_variacion", "Variación (hipnosis ↔ creatividad)", 0.5],
    ["leadpsy_caidas", "Caídas de tono", 0.5],
    ["leadpsy_respiros", "Respiros", "auto", [["auto", "Auto (pocos en la locura)"], ["sin", "Sin"], ["pocos", "Pocos"], ["varios", "Varios"], ["muchos", "Muchos"]]],
    ["leadpsy_filtro", "Abre el filtro (CC)", true, [[true, "Sí, en vivo"], [false, "No"]]]];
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
    ["lead90_fusas", "Doble golpe en fusas", 0.12, null, 40], ["lead90_filtro", "Abre el filtro (CC)", true, [[true, "Sí, en vivo"], [false, "No"]]]];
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

// Cómo se tocan el bombo y la caja, a la vista. «Recta» deja la caja solo en 2 y 4.
const CARACTER = {
  bombo: ["Bombo", [["recto", "Recto", {variacion: 0}], ["varia", "Con variaciones", {variacion: 0.6}], ["mucho", "Muchas", {variacion: 1}]]],
  caja: ["Caja", [["ghosts", "Del estilo", {ghost: 0.4, caja: "firme"}], ["recta", "Recta, en 2 y 4", {ghost: 0, caja: "plana"}],
    ["muchas", "Del estilo, muchas ghosts", {ghost: 1, caja: "firme"}], ["solo", "Solo ghosts", {ghost: 1, caja: "ghosts"}], ["pocas", "Pocos golpes", {ghost: 0, caja: "seca"}]]]};
const caracterDe = (voz) => (S.beat.caracter || {})[voz] || (voz === "bombo" ? "varia" : "ghosts");
const ajustesCaracter = () => Object.assign({}, ...Object.keys(CARACTER).map((v) => CARACTER[v][1].find((o) => o[0] === caracterDe(v))[2]));
function filaCaracter(voz) {
  const [rotulo, opciones] = CARACTER[voz], b = S.beat;
  return el("div", {className: "fila"}, [el("span", {className: "rot", textContent: rotulo}), ...opciones.map(([id, texto]) =>
    boton(texto, () => hacer(async () => {
      b.caracter = Object.assign({}, b.caracter, {[voz]: id});
      // Los pasos tocados a mano de esa voz se sueltan, para que el cambio se oiga.
      const suyas = ["c", "m"].flatMap((d) => APARATOS[d][1].filter((x) => x[2] === voz).map((x) => `${d}:${x[1]}:`));
      b.toques = Object.fromEntries(Object.entries(b.toques).filter(([k]) => !suyas.some((p) => k.startsWith(p))));
      await generarBeat(false);
    }), {className: caracterDe(voz) === id ? "sel" : "", ariaPressed: String(caracterDe(voz) === id), ariaLabel: `${rotulo}: ${texto}`}))]);
}

// El ritmo: bombo en las 4 negras (con su estilo) o un break. El compás sigue siendo de 16 pasos.
const RITMOS = [["4x4", "4 en el suelo"], ["breaks", "Break sobre bombo"], ["break", "Break puro"], ["medio_tiempo", "Medio tiempo"]];
const BREAKS = [["", "El que salga"], ["amen", "Amen"], ["funky", "Funky"], ["think", "Think"], ["apache", "Apache"], ["two_step", "Two step"],
  ["arrastrado", "Arrastrado"], ["saltado", "Saltado"], ["rodado", "Rodado"], ["seco", "Seco"], ["doble", "Doble"]];
const ritmoDe = () => (RITMOS.some(([id]) => id === S.beat.estilo) ? S.beat.estilo : "4x4");
function filaRitmo() {
  const b = S.beat, actual = ritmoDe();
  const poner = (fn) => hacer(async () => { fn(); b.toques = {}; b.vacio = false; await generarBeat(false); });   // otro ritmo: fuera los pasos a mano
  return el("div", {className: "fila"}, [el("span", {className: "rot", textContent: "Ritmo"}), ...RITMOS.map(([id, texto]) =>
    boton(texto, () => poner(() => { if (actual === "4x4") b.estilo4 = b.estilo; b.estilo = id === "4x4" ? b.estilo4 || "groove" : id; }),
      {className: actual === id ? "sel" : "", ariaPressed: String(actual === id)})),
    actual === "breaks" || actual === "break" ? selector(b.quiebre || "", BREAKS, (v) => poner(() => { b.quiebre = v; }), "Qué break") : null]);
}

const REDOBLES = [["no", "Sin redobles"], ["final", "Solo al final de frase"], ["todos", "Todos"]];
function filaRedobles() {
  const b = S.beat, actual = b.redobles || "final";
  return el("div", {className: "fila", title: "Fusas, drags y golpes seguidos del mismo sonido (los hats corridos no cuentan)"}, [el("span", {className: "rot", textContent: "Redobles"}),
    ...REDOBLES.map(([id, t]) => boton(t, () => hacer(async () => { b.redobles = id; }), {className: actual === id ? "sel" : "", ariaPressed: String(actual === id)}))]);
}

// Solo cuando las dos máquinas llevan hat (o abierto).
function filaDoblar() {
  const b = S.beat, dos = SONIDOS.some(([, n, papel]) => ["hat", "capa"].includes(papel) && !b.off.m.includes(n) && CIRCUIT.some(([, k, q]) => q === papel && !b.off.c.includes(k)));
  return dos ? el("div", {className: "fila", title: "Cómo se reparten el hat y el abierto entre la Circuit y la MC-101"}, [el("span", {className: "rot", textContent: "Hats en las dos"}),
    ...[[false, "Se complementan"], [true, "Iguales (doblados)"]].map(([v, t]) => boton(t, () => hacer(async () => { b.doblar = v; await generarBeat(false); }), {className: !!b.doblar === v ? "sel" : "", ariaPressed: String(!!b.doblar === v)}))]) : null;
}

function tarjetaBeat() {
  const b = S.beat;
  const macro = (rotulo, clave, ayuda) => {
    const [r, out] = deslizador(b[clave], 100, (v) => hacer(async () => { b[clave] = v; await generarBeat(false); }), `${rotulo} del beat`, (v) => v + "%");
    return el("label", {className: "ctl", title: ayuda}, [el("span", {textContent: rotulo}), r, out]);
  };
  if (S.vista >= S.compases) S.vista = -1;
  const det = el("details", {open: S.abierto, ontoggle: (ev) => { S.abierto = ev.target.open; guardarLocal(); }},
    [el("summary", {textContent: "Grilla y mixer"}),
      el("div", {className: "fila"}, [el("span", {className: "rot", textContent: "Al tocar"}), ...[["golpe", "Golpe"], ...Object.entries(ROLLS).map(([k, r]) => [k, r[0]])].map(([k, t]) =>
        boton(t, () => hacer(async () => { S.herr = k; }), {className: (S.herr || "golpe") === k ? "sel" : "", ariaPressed: String((S.herr || "golpe") === k)}))]),
      ...grilla("c"), ...grilla("m")]);
  const fl = b.fills || {};
  return el("section", {className: "pista"}, [el("details", {open: S.abreBeat !== false, ontoggle: (ev) => { S.abreBeat = ev.target.open; }}, [
    el("summary", {}, [el("b", {textContent: "Beat"}), el("span", {className: "mut", textContent: ` · Circuit + MC-101 · patrón de ${S.compases} c${fl.cada ? ` · fill cada ${fl.cada}` : ""}${b.candado ? " · 🔒" : ""}${S.editadas.c || S.editadas.m ? " · editado en la línea" : ""}`})]),
    ...["c", "m"].filter((k) => S.quitadas[k]).map((k) => avisoQuitada(k, `El beat de la ${APARATOS[k][0]}`)),
    S.editadas.c || S.editadas.m ? el("div", {className: "fila aviso"}, [el("span", {textContent: "Editaste el beat a mano en la línea de tiempo: el taller no lo pisa y suena como quedó allá."}),
      boton("Rehacer desde el taller", () => hacer(async () => { for (const k of ["c", "m"]) rehacerClip(k); }))]) : null,
    avisoReceta(b, (conservar) => generarBeat(false, conservar), !b.c.length && !b.m.length),
    el("div", {className: "fila"}, [
      boton("↶", () => hacer(async () => { Object.assign(b, b.hist.pop()); await generarBeat(false); }), {disabled: !b.hist.length, title: "Volver a la anterior"}),
      boton("Otra idea", () => hacer(() => generarBeat(true)), {className: "p"}),
      boton(b.candado ? "🔒 Fijo" : "🔓", () => hacer(async () => { b.candado = !b.candado; }), {className: b.candado ? "sel" : "", title: "Con candado, «Otra idea de la escena» y «Derivar» no cambian el beat", ariaLabel: "Candado del beat", ariaPressed: String(!!b.candado)}),
      filaFavsBeat(),
      el("label", {className: "ctl"}, [el("span", {textContent: "Patrón"}), selector(String(S.compases), PATRONES, (v) => hacer(async () => { S.compases = +v; S.vista = -1; await generarBeat(false); }), "Patrón del beat")]),
      boton("Vaciar", () => hacer(async () => { b.hist.push(foto()); b.toques = {}; b.capas = {}; b.vacio = true; }), {title: "Grilla en blanco para armar el groove a mano"}),
      selector(String(S.vista), [["-1", "Editar todos los compases"], ...[...Array(S.compases).keys()].map((i) => [String(i), `Solo el compás ${i + 1}`])], (v) => hacer(async () => { S.vista = +v; }), "Compás que se edita")]),
    ...[["recto", "Rectos"], ["sinc", "Sincopados"], ["fino", "Minimal y quirúrgicos"]].map(([f, t]) => el("div", {className: "fila"}, [el("span", {className: "rot", textContent: t}),
      ...Object.entries(Baterista.ESTILOS).filter(([, x]) => x.g === f).map(([k, x]) => boton(x.n, () => partirDe(k), {className: S.beat.partida === k ? "sel" : ""}))])),
    el("div", {className: "macros"}, [macro("Densidad", "densidad", "Cuántos golpes suenan"),
      macro("Síncopa", "sincopa", "De caer en el pulso a jugar en contra"), macro("Frase", "frase", "De repetirse igual a evolucionar y rematar")]),
    filaRitmo(), ...(ritmoDe() === "4x4" ? [filaCaracter("bombo"), filaCaracter("caja")] : []), filaRedobles(), filaDoblar(), filaFills(),
    control(b, CONTROL_BEAT, () => generarBeat(false)),
    det])]);
}
// Fills de la batería al final de cada frase de la escena (en la Circuit: bombo y caja).
const TIPOS_FILL = [["", "Variados"], ["redoble", "Redoble"], ["baterista", "Baterista"], ["mezcla", "Mezcla"], ["caja", "Caja"], ["bombo", "Bombo"],
  ["bombo_corrido", "Bombo corrido"], ["bombo_caja", "Bombo y caja"], ["corte", "Corte"]];
async function generarFills() {
  const fl = S.beat.fills = Object.assign({cada: 0, tipo: "", largo: 8, notas: []}, S.beat.fills);
  if (!fl.cada) { fl.notas = []; return; }
  const r = await api("/api/estudio/bateria", {modo: "fill", estilo: fl.tipo || undefined, pasos: fl.largo, cuantas: 4});
  fl.notas = r.candidatas.map((x) => x.clip.notas);
}
function filaFills() {
  const fl = Object.assign({cada: 0, tipo: "", largo: 8}, S.beat.fills), poner = (cambios) => hacer(async () => { S.beat.fills = Object.assign(fl, cambios); await generarFills(); });
  return el("div", {className: "fila"}, [el("span", {className: "rot", textContent: "Fills"}),
    selector(String(fl.cada), [["0", "Sin fills"], ["4", "Al final de cada 4 compases"], ["8", "Cada 8 compases"], ["16", "Cada 16 compases"]], (v) => poner({cada: +v}), "Fills cada"),
    ...(fl.cada ? [selector(fl.tipo, TIPOS_FILL, (v) => poner({tipo: v}), "Tipo de fill"),
      selector(String(fl.largo), [["8", "Medio compás"], ["16", "Un compás"], ["4", "Un tiempo"]], (v) => poner({largo: +v}), "Largo del fill"),
      boton("Otros fills", () => poner({}))] : [])]);
}
// ¿Hay una transición justo al final de esta escena? (la vista de escenas decide quién gana si chocan)
function transicionAlFinal() {
  if (!escena) return null;
  const fin = (escena.desde + escena.largo) * 16;
  return (arreglo.transiciones || []).find((t) => t.on !== false && t.hasta === fin) || null;
}
const PATRONES = [1, 2, 4, 8, 16, 32].map((x) => [String(x), x === 1 ? "1 compás" : `${x} compases`]);
const NOMBRES_ESTILO = {rolling: "Rolling", galope: "Galope", arpegio3: "Arpegio", acido: "Ácido", psy_chill: "Psy chill",
  euclidiano: "Euclidiano", largas: "Notas largas", ambient: "Ambient", clasico: "Goa clásico (figuras)", psytrance: "Psytrance (figuras)",
  marbles: "Marbles", roll: "Step sequencer (molde)", fullon: "Full-on", offbeat: "Offbeat", saltado: "Saltado", chillgressive: "Chillgressive", sincopado: "Sincopado",
  trote: "Trote", zenon: "Zenonesque", dub: "Dub", sub: "Sub", goa90: "Goa 90 · du du dum", goa90_var: "Goa 90 · variado", goa90_mezcla: "Goa 90 · mezcla", goa90_lsd: "Goa 90 · ligado (LSD)", goa90_303: "Goa 90 · línea 303", goa90_capas: "Goa 90 · dos capas", goa90_grave: "Goa 90 · capa grave", goa90_alta: "Goa 90 · capa alta", psygoa: "PsyGoaEngine (Gemini)", goapsy: "Goa to Psytrance", acidotd3: "Ácido TD-3", flauta: "Flautas", biblioteca: "Biblioteca (tus MIDIs)"};
// Por intención: estilo y figura juntos (las figuras son del motor de secuencias de Yantra).
const INTENCIONES = [["Riff", "psytrance", "riff"], ["Arp", "arpegio3"], ["Ácido", "acido"], ["Ácido TD-3", "acidotd3"], ["Flauta", "flauta"], ["Rolling", "rolling"], ["Galope", "galope"],
  ["Pedal", "clasico", "pedal"], ["Ciclo", "clasico", "ciclo"], ["Lead", "psytrance", "melodia"], ["Lead 90s", "psytrance", "melodia", "noventa"], ["Lead Psy", "psytrance", "melodia", "psy"], ["Piano", "psytrance", "piano"], ["Mantra", "psytrance", "mantra"],
  ["Ráfaga", "psytrance", "rafaga"], ["Octavas", "psytrance", "octavas"], ["Descenso", "psytrance", "descenso"], ["Largas", "largas"],
  ["Euclídeo", "euclidiano"], ["Ambient", "ambient"], ["Gemini", "psygoa"], ["Goa to Psy", "goapsy"], ["Mis MIDIs", "biblioteca"]];
const motorDe = (pista) => (E.motores.find((x) => x.id === pista) || {id: pista, nombre: pista, salida: "", canal: 1});
// El nombre de cada patch, del pack cargado en la Circuit (goa/patches_circuit.py).
const nombrePatchCi = (t, i) => { const x = sinteCircuit(t) && (listaDe("/api/patches_circuit").nombres || [])[i]; return x ? ` · ${x}` : ""; };
const nombreInst = (t) => motorDe(t.pista).nombre;
const textoEstilo = (t) => (tipoMotor(t.pista) === "pads" ? String(t.estilo).replace(/_/g, "–") : NOMBRES_ESTILO[t.estilo] || t.estilo || "");
// La máquina de la pista (por su salida) dice qué CC son el filtro y la resonancia.
function claveMaquina(pista) {
  const sal = motorDe(pista).salida || "";
  return /fm-?1|shrub/i.test(sal) ? "shrub" : /microfreak/i.test(sal) ? "microfreak" : /mc-?101/i.test(sal) ? "mc101" : /circuit/i.test(sal) ? "circuit" : "";
}
function ccFiltro(t) {
  const k = claveMaquina(t.pista);
  const m = (((E.opciones || {}).modulacion || {}).maquinas || {})[k], d = (m && m.destinos) || [];
  const busca = (re, defecto) => { const x = d.find((y) => re.test(Array.isArray(y) ? y[0] : y.nombre)); return x ? (Array.isArray(x) ? x[1] : x.cc) : defecto; };   // destinos: [nombre, cc]
  return {corte: busca(/cutoff|frecuencia/i, 74), reso: busca(/resonancia/i, 71), maquina: m ? m.nombre : "CC estándar (74 y 71)"};
}
async function midi(t, datos) { try { await api("/api/estudio/midi", Object.assign({pista: t.pista}, datos)); } catch (e) { nota(e.message); } }
function estilosDe(t) {
  const o = E.opciones || {}, tipo = tipoMotor(t.pista);
  if (tipo === "secuencia") return [...((o.secuencia || {}).estilo || []), CAPA_ALTA].map((e) => [e, NOMBRES_ESTILO[e] || e]);
  if (tipo === "bajo") return ((o.bajo || {}).estilo || []).map((e) => [e, NOMBRES_ESTILO[e] || e]);
  if (tipo === "pads") return ((o.pads || {}).progresion || []).map((e) => [e, e.replace(/_/g, "–")]);
  return [];
}
const NOMBRE_NOTA = (n) => ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"][n % 12] + (Math.floor(n / 12) - 1);
// Editor de notas: la escala del tema en filas, 16 pasos de un compás del patrón. Tocar pone o quita una nota.
function editorNotas(t) {
  const L = t.compases || 8;
  if ((t.verCompas || 0) >= L) t.verCompas = 0;
  const c = t.verCompas || 0, ns = notasInst(t), escala = (E.escala || []).filter((n) => n >= 24 && n <= 108);
  const alts = ns.map((x) => x[1]);
  const centro = alts.length ? alts.sort((a, b) => a - b)[Math.floor(alts.length / 2)] : 60 + 12 * t.octava;
  let lo = Math.min(...(alts.length ? alts : [centro])), hi = Math.max(...(alts.length ? alts : [centro]));
  let filas = escala.filter((n) => n >= lo - 4 && n <= hi + 4);
  if (filas.length > 22) { const i = filas.findIndex((n) => n >= centro); filas = filas.slice(Math.max(0, i - 11), Math.max(0, i - 11) + 22); }
  if (!filas.length) filas = escala.filter((n) => Math.abs(n - centro) <= 12);
  const en = new Set(ns.filter((x) => x[0] >= c * 96 && x[0] < (c + 1) * 96).map((x) => `${Math.floor(x[0] / 6) - c * 16}:${x[1]}`));
  const tocar = (i, alt, lleno) => hacer(async () => {
    const k = `${c * 16 + i}:${alt - 12 * t.octava}`;
    t.edits = Object.assign({}, t.edits);
    if (lleno) { if (t.edits[k] === 1) delete t.edits[k]; else t.edits[k] = 0; } else { if (t.edits[k] === 0) delete t.edits[k]; else t.edits[k] = 1; }
  });
  const rejilla = el("div", {className: "roll"});
  for (const alt of [...filas].reverse()) {
    rejilla.append(el("span", {className: "nn", textContent: NOMBRE_NOTA(alt)}));
    for (let i = 0; i < 16; i++) {
      const lleno = en.has(`${i}:${alt}`);
      rejilla.append(el("button", {type: "button", className: "rc" + (lleno ? " on" : "") + (i % 4 ? "" : " uno"), ariaLabel: `${nombreInst(t)} ${NOMBRE_NOTA(alt)} paso ${i + 1}`, ariaPressed: String(lleno), onclick: () => tocar(i, alt, lleno)}));
    }
  }
  const editadas = Object.keys(t.edits || {}).length;
  return el("details", {open: !!t.abreNotas, ontoggle: (ev) => { t.abreNotas = ev.target.open; }}, [
    el("summary", {textContent: `Notas (editar a mano)${editadas ? ` · ${editadas} cambio${editadas > 1 ? "s" : ""}` : ""}`}),
    el("div", {className: "fila"}, [selector(String(c), [...Array(L).keys()].map((i) => [String(i), `Compás ${i + 1} de ${L}`]), (v) => hacer(async () => { t.verCompas = +v; }), `Compás del editor ${nombreInst(t)}`),
      boton("Quitar mis cambios", () => hacer(async () => { t.edits = {}; }), {disabled: !editadas}),
      el("span", {className: "mut", textContent: "Toca para poner o quitar una nota. Los cambios siguen aunque cambies la octava; con «Otra idea» se mantienen en los mismos pasos."})]),
    rejilla]);
}
// «Rehacer desde el taller»: vuelve lo del Taller y se quita lo que se le hizo en la línea.
function rehacerClip(k) { delete S.editadas[k]; delete S.quitadas[k]; delete S.firmas[k]; S.rehacer = Object.assign({}, S.rehacer, {[k]: true}); }
const avisoQuitada = (k, quien) => el("div", {className: "fila aviso"}, [el("span", {textContent: `${quien} se borró de esta parte en la línea de tiempo: aquí tampoco suena.`}),
  boton("Volver a ponerlo", () => hacer(async () => rehacerClip(k)))]);
// ---- Sidechain del bombo: el mismo de la pista en la línea de tiempo (vale en todo el tema). Baja la velocidad de las
// notas que vienen con el golpe o justo después; se oye también con «Efectos y modificadores» apagado.
const scCambios = new Map();    // pista -> lo que cambiaste aquí: al guardar va solo eso, encima de lo que tenga el tema
function panelSidechain(t) {
  const p = arreglo.pistas.find((x) => x.id === t.pista);
  if (!p) return null;
  const sc = Object.assign({on: false, fuente: "", profundidad: 60, recuperacion: 4}, p.sidechain);
  const conBombo = ["c", "m"].filter((d) => APARATOS[d][1].some(([, n, papel]) => papel === "bombo" && !S.beat.off[d].includes(n)));
  const poner = (cambios) => hacer(async () => {   // se guarda de una vez: al escuchar, manda lo guardado en el tema
    scCambios.set(p.id, Object.assign({}, scCambios.get(p.id), cambios)); await guardarEscena(); });
  const [baja, bv] = deslizador(sc.profundidad, 100, (v) => poner({profundidad: v}), `Sidechain ${nombreInst(t)}`, (v) => v + "%");
  return el("details", {open: !!t.abreSide, ontoggle: (ev) => { t.abreSide = ev.target.open; }}, [
    el("summary", {textContent: `Sidechain del bombo · ${sc.on ? `baja ${sc.profundidad} %` : "apagado"}`}),
    el("div", {className: "ctls"}, [
      el("label", {className: "ctl"}, [el("span", {textContent: "Sidechain"}), selector(sc.on ? "si" : "no", [["no", "Apagado"], ["si", "Prendido"]],
        (v) => poner({on: v === "si", fuente: sc.fuente || APARATOS[conBombo[0] || "c"][2]().id}), `Prender sidechain ${nombreInst(t)}`)]),
      ...(sc.on ? [el("label", {className: "ctl"}, [el("span", {textContent: "Cuánto baja"}), baja, bv]),
        el("label", {className: "ctl"}, [el("span", {textContent: "Vuelve en"}), selector(String(sc.recuperacion), [1, 2, 3, 4, 6, 8].map((n) => [String(n), `${n} paso${n > 1 ? "s" : ""}`]), (v) => poner({recuperacion: +v}), `Recuperación ${nombreInst(t)}`)]),
        el("label", {className: "ctl"}, [el("span", {textContent: "Bombo de"}), selector(sc.fuente, [circuit(), kit()].filter(Boolean).map((q) => [q.id, q.nombre]), (v) => poner({fuente: v}), `Fuente ${nombreInst(t)}`)])] : [])]),
    el("span", {className: "mut", textContent: "Baja la velocidad de las notas en cada bombo (el sinte debe responder a la velocidad). Es el de la pista: vale en todo el tema."})]);
}
// ---- Efectos del sinte de la Circuit (distorsión, chorus o phaser, EQ, macros): parte de moldear el patch. Cada
// escena guarda los suyos (en su parte); lo de «FX sinte» del Estudio es la base de las que no tengan.
const fxCambios = new Map();    // «s1_dist» -> valor cambiado aquí (-1 = quitar): al guardar va encima de lo del tema
const sinteCircuit = (t) => {
  const p = arreglo.pistas.find((x) => x.id === t.pista) || E.motores.find((x) => x.id === t.pista);
  return p && /circuit/i.test(p.salida || "") && [1, 2].includes(+p.canal) ? +p.canal : 0;
};
const fxParte = () => (escena && arreglo.partes[escena.parte] || {}).fx;
const fxDe = (n) => Object.entries(Object.assign({}, fxParte(), Object.fromEntries(fxCambios)))
  .filter(([k, v]) => k.startsWith(`s${n}_`) && v >= 0).map(([k, v]) => [k.slice(3), v]);
// Tras cargar un patch: sus efectos vuelven encima (el tipo antes que el nivel).
async function reponerFx(n) {
  const puestos = new Map([...Object.entries(arreglo.tema.fx || {}).filter(([k]) => k.startsWith(`s${n}_`)).map(([k, v]) => [k.slice(3), v]), ...fxDe(n)]);
  for (const [clave] of FX_SINTE) if (puestos.has(clave)) await api("/api/circuit/fx", {synth: n, clave, valor: puestos.get(clave)});
}
function panelFxSinte(t) {
  const n = sinteCircuit(t);
  if (!n) return null;
  const puestos = new Map(fxDe(n));
  const control = ([clave, nombre, max]) => {
    const texto = (v) => textoFx(clave, v);
    const [r, out] = deslizador(puestos.has(clave) ? puestos.get(clave) : -1, max, (v) => hacer(async () => {
      fxCambios.set(`s${n}_${clave}`, +v);
      await api("/api/circuit/fx", {synth: n, clave, valor: +v});
      await guardarEscena();
    }), `${nombre} ${nombreInst(t)}`, texto);
    r.min = -1; r.step = 1; r.value = puestos.has(clave) ? puestos.get(clave) : -1; out.textContent = texto(r.value);
    return el("label", {className: "ctl"}, [el("span", {textContent: nombre}), r, out]);
  };
  // Las otras escenas que ya tienen efectos en este sinte, para copiarlos.
  const otras = arreglo.partes.map((p, i) => [i, p]).filter(([i, p]) => i !== (escena || {}).parte && Object.keys(p.fx || {}).some((k) => k.startsWith(`s${n}_`)));
  const heredar = otras.length ? selector("", [["", "Copiar de otra escena…"], ...otras.map(([i, p]) => [String(i), p.nombre || `Escena ${i + 1}`])], (v) => v && hacer(async () => {
    const de = arreglo.partes[+v].fx || {};
    for (const [clave] of FX_SINTE) fxCambios.set(`s${n}_${clave}`, de[`s${n}_${clave}`] ?? -1);
    await guardarEscena(); await reponerFx(n);
    avisar(`Synth ${n}: copiados los efectos de ${arreglo.partes[+v].nombre || `Escena ${+v + 1}`}.`);
  }), `Copiar efectos ${nombreInst(t)}`) : null;
  return el("details", {open: !!t.abreFx, ontoggle: (ev) => { t.abreFx = ev.target.open; }}, [
    el("summary", {textContent: `Efectos del sinte (Synth ${n})${puestos.size ? ` · ${puestos.size} puestos` : ""}`}),
    el("div", {className: "fila"}, [boton("Restaurar", () => hacer(async () => {
      for (const [clave] of FX_SINTE) fxCambios.set(`s${n}_${clave}`, -1);
      await guardarEscena();
      const r = await api("/api/circuit/fx/restaurar", {synth: n, patch: t.patch || 0});
      avisar(r.patch ? `Synth ${n}: recargué el patch ${r.patch}.` : `Synth ${n}: quedó en «no tocar». Aprieta el pad del patch en la Circuit.`);
    }), {title: "Deja todo en «no tocar» y recarga el patch", ariaLabel: `Restaurar efectos ${nombreInst(t)}`}),
      heredar,
      el("span", {className: "mut", textContent: "Solo de esta escena."})]),
    el("div", {className: "ctls"}, FX_SINTE.map(control))]);
}
// ---- Modulación de la escena: LFO y matriz de cada instrumento. Va dentro de su clip (goa/modulacion.py): suena solo
// en esta parte, encima del filtro de la escena, y se mueve, duplica y rellena con él.
const prendidas = (m) => ((m || {}).filas || []).filter((f) => f.on && f.cantidad);
function panelModula(t) {
  const maquinas = ((E.opciones || {}).modulacion || {}).maquinas || {};
  const m = t.modula || {maquina: claveMaquina(t.pista) || ((arreglo.pistas.find((p) => p.id === t.pista) || {}).mod || {}).maquina || "libre", filas: []};
  const cc = ccFiltro(t), n = prendidas(m).length;
  const cambio = (fn) => hacer(async () => { fn(); t.modula = m; });
  return el("details", {open: !!t.abreModula, ontoggle: (ev) => { t.abreModula = ev.target.open; }}, [
    el("summary", {textContent: `Modulación (LFO y matriz)${n ? ` · ${n} activa${n > 1 ? "s" : ""}` : ""}`}),
    el("span", {className: "mut", textContent: "Mueve los controles del sinte solo en esta escena. Se oye también con «Efectos y modificadores» apagado."}),
    maquinas.circuit ? Modula.panel(m, {clave: `${escena ? escena.id : ""}:${t.uid}`, opciones: E.opciones.modulacion, cambio, aviso: (x) => nota(x), escena: true,
      kicks: [circuit(), kit()].filter(Boolean),
      baseDe: (c) => (t.filtro != null && c === cc.corte ? t.filtro : t.filtro != null && c === cc.reso ? t.reso : null)}) : null]);
}
// Al cambiar de motor, cada destino pasa al control equivalente de la otra máquina; lo que allá no existe queda apagado.
function traducirModula(t, de) {
  const M = ((E.opciones || {}).modulacion || {}).maquinas || {}, k = claveMaquina(t.pista);
  if (!t.modula || !t.modula.filas.length || !k || k === t.modula.maquina) return;
  const viejos = (M[de] || M[t.modula.maquina] || {destinos: []}).destinos, nuevos = M[k].destinos;
  const tipo = (x) => (/^filtro.*(cutoff|frecuencia)/i.test(x) ? "corte" : /^filtro.*resonancia/i.test(x) ? "reso" : x.toLowerCase());
  const pasa = (c) => { const v = viejos.find((d) => d[1] === c), q = v && nuevos.find((d) => tipo(d[0]) === tipo(v[0])); return q ? q[1] : null; };
  let fuera = 0;
  for (const f of t.modula.filas) {
    const a = pasa(f.cc), b = f.espejo_cc >= 0 ? pasa(f.espejo_cc) : -1;
    if (a == null) { if (f.on) fuera++; f.on = false; f.cc = nuevos[0][1]; } else f.cc = a;
    f.espejo_cc = b == null ? -1 : b;
  }
  t.modula.maquina = k;
  if (fuera) avisar(`${fuera} modulación(es) no existen en esa máquina: quedaron apagadas.`);
}
// ---- La MicroFreak: el sonido de la secuencia (freak.js, goa/microfreak.py). Va dentro de su clip, con su propia seed.
let freakPista = null;      // la marca «suena en la MicroFreak» que falta guardar en el tema
function marcarFreak(a) { if (!freakPista) return; for (const p of a.pistas) { delete p.freak; if (p.id === freakPista.id) p.freak = true; } }
const freakDe = (t) => (t && t.freak && esFreak(t.pista) ? JSON.parse(JSON.stringify(t.freak)) : null);
const pistaDe = (id) => (arreglo ? arreglo.pistas.find((p) => p.id === id) : null) || {};
const esFreak = (pista) => tipoMotor(pista) === "secuencia" && (claveMaquina(pista) === "microfreak" || !!pistaDe(pista).freak);
const conRitmoFreak = (t) => !!t.freak && t.freak.tipo === "perc" && esFreak(t.pista);
function panelFreak(t) {
  if (tipoMotor(t.pista) !== "secuencia") return null;
  const suya = esFreak(t.pista), marca = (si) => hacer(async () => { freakPista = {id: si ? t.pista : null}; await guardarEscena(); });
  if (!suya) return el("div", {className: "fila"}, [boton("Esta suena en la MicroFreak", () => marca(true), {title: "Abre el módulo de la MicroFreak: leads, morphs, ácidos y percusión con su seed y su librería de parches"})]);
  return el("details", {open: t.abreFreak !== false, ontoggle: (ev) => { t.abreFreak = ev.target.open; }}, [
    el("summary", {textContent: `MicroFreak${t.freak ? ` · ${t.freak.nombre || Freak.nombreTipo(t.freak.tipo)}${t.freak.seed ? ` · ${t.freak.seed}` : ""}` : " · elige un sonido"}`}),
    Freak.panel(t.freak || null, {clave: `${escena ? escena.id : ""}:${t.uid}`, pista: t.pista, modo: "sinte", aviso: (x) => nota(x), pintar, cambio: (p, op) => hacer(async () => {
      const era = conRitmoFreak(t);
      t.freak = p;
      if (conRitmoFreak(t) && ((op || {}).ritmo || !era)) await ritmoFreak(t, false);
      else if (era && !conRitmoFreak(t)) await generarPista(t, false);
    })}),
    el("div", {className: "fila"}, [t.freak ? boton("Quitar el sonido", () => hacer(async () => { const era = conRitmoFreak(t); t.freak = null; if (era) await generarPista(t, false); }), {title: "La secuencia queda igual y la MicroFreak suena con lo que tenga puesto"}) : null,
      claveMaquina(t.pista) !== "microfreak" ? boton("No es la MicroFreak", () => marca(false)) : null])]);
}
// La percusión trae su propio ritmo. Escucha el beat: toca menos donde ya están la caja y los hats fuertes.
async function ritmoFreak(t, nueva) {
  if (nueva) t.freak = Object.assign({}, t.freak, {ritmo: Object.assign({}, t.freak.ritmo, {seed: Freak.seedNueva()})});
  const ctx = contextoEscena(), tema = arreglo.tema || {}, tonica = (ctx || tema).tonica || "D", escala = (ctx || tema).escala || "frigio";
  const cuenta = new Array(16).fill(0);
  if (t.freak.ritmo.escucha !== false) for (const [p, n, v] of [...notasBeat("c"), ...notasBeat("m")]) if (n === 62 || n === 38 || v >= 112 && n !== 60 && n !== 36) cuenta[Math.floor(p / 6) % 16]++;
  const L = S.compases || 8;
  const r = await api("/api/microfreak/ritmo", {ritmo: t.freak.ritmo, compases: t.compases || 8, raiz: 48 + Math.max(0, (E.notas || ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]).indexOf(tonica)),
    escala: (E.escalas || {})[escala], ocupados: cuenta.flatMap((x, i) => (x >= L * 0.75 ? [i] : []))});
  t.notas = r.notas; t.seed = t.freak.ritmo.seed; t.contexto = contextoDe(t, ctx);
}
function tarjetaInst(t) {
  const tipo = tipoMotor(t.pista), usados = new Set(S.inst.map((x) => x.pista)), estilos = estilosDe(t);
  const motores = E.motores.filter((x) => x.tipo === "notas" && (x.id === t.pista || !usados.has(x.id))).map((x) => [x.id, `${x.nombre} · ${x.salida} ch ${x.canal}`]);
  const [dens, dv] = deslizador(t.densidad, 100, (v) => hacer(async () => { t.densidad = v; await generarPista(t, false); }), "Densidad " + nombreInst(t), (v) => v + "%");
  const cc = ccFiltro(t);
  const barra = (rotulo, clave, ccn) => {
    const [r, out] = deslizador(t[clave] ?? 64, 127, (v) => hacer(async () => { t[clave] = v; await midi(t, {cc: ccn, valor: v}); }), `${rotulo} ${nombreInst(t)}`, (v) => String(v));
    r.step = 1;
    return el("label", {className: "ctl"}, [el("span", {textContent: `${rotulo} (CC ${ccn})`}), r, out]);
  };
  const filas = tipo === "secuencia" ? controlSinte(t) : tipo === "bajo" ? [LARGO_NOTA, ...(t.estilo === "sub" ? [] : [AIRES_BAJO]), ...controlUno(t), controlAlto, ...controlConversa(t)] : [];
  const editado = S.editadas[t.uid];
  return el("section", {className: "pista inst"}, [el("details", {open: t.abierto !== false, ontoggle: (ev) => { t.abierto = ev.target.open; }}, [
    el("summary", {}, [el("b", {textContent: nombreInst(t)}), el("span", {className: "mut", textContent: ` · ${textoEstilo(t)} · ${t.compases || 8} c · Oct ${t.octava > 0 ? "+" : ""}${t.octava}${t.patch ? ` · patch ${t.patch}` : ""}${prendidas(t.modula).length ? ` · ∿ ${prendidas(t.modula).length}` : ""}${t.candado ? " · 🔒" : ""}${editado ? " · editado en la línea" : ""}`})]),
    editado ? el("div", {className: "fila aviso"}, [el("span", {textContent: "Editaste este clip a mano en la línea de tiempo: el taller no lo pisa y suena como quedó allá."}),
      boton("Rehacer desde el taller", () => hacer(async () => rehacerClip(t.uid)))]) : null,
    S.quitadas[t.uid] ? avisoQuitada(t.uid, nombreInst(t)) : null,
    (t.puesto || {}).linea ? el("div", {className: "fila aviso"}, [el("span", {textContent: `Esta parte tiene ${t.puesto.linea} de la línea de tiempo: suena como quedó allá. Si lo mueves aquí, manda el Taller.`})]) : null,
    el("div", {className: "fila"}, [
      selector(t.pista, motores, (v) => hacer(async () => { const de = claveMaquina(t.pista); t.pista = v; traducirModula(t, de); t.estilo = estiloInicial(v); t.control = {}; t.seed = null; t.hist = []; t.edits = {}; t.extra = {}; t.molde = null; t.papel = "libre"; await preparar(); await generarPista(t, true); }), `Motor ${nombreInst(t)}`),
      estilos.length ? selector(t.estilo, t.estilo === "roll" ? [["roll", conPasos(t) ? "Step sequencer" : "Step sequencer (molde)"], ...estilos] : estilos, (v) => hacer(async () => { recordar(t); t.estilo = v; t.extra = {}; t.molde = null; t.resumen = ""; await generarPista(t, false); }), `Estilo ${nombreInst(t)}`) : el("span", {className: "mut", textContent: "Este motor solo cambia la seed."}),
      boton("↶", () => hacer(async () => { volver(t); await generarPista(t, false); }), {disabled: !t.hist.length, title: "Volver a la anterior"}),
      boton("Otra idea", () => hacer(() => generarPista(t, true)), {className: "p"}),
      tipo === "secuencia" || tipo === "bajo" ? boton("▦ Pasos", () => (PS && PS.uid === t.uid ? cerrarPasos() : abrirPasos(t)), {className: PS && PS.uid === t.uid ? "sel" : "", disabled: !!t.tocado,
        title: "Step sequencer: escribe este instrumento paso a paso (nota, largo, gate, slide, probabilidad, ratchet…) mientras suena la escena", ariaLabel: `Step sequencer ${nombreInst(t)}`}) : null,
      tipo === "secuencia" ? boton(t.tocado ? "🎹 Tocado" : "🎹 Tocar", () => hacer(() => alternarTocado(t)), {className: t.tocado ? "sel" : "",
        title: "Tocar este instrumento en la MicroFreak: tu ritmo con el estilo elegido, siempre en la escala"}) : null,
      boton(t.candado ? "🔒 Fijo" : "🔓", () => hacer(async () => { t.candado = !t.candado; }), {className: t.candado ? "sel" : "", title: "Con candado, «Otra idea de la escena» y «Derivar» no lo cambian", ariaLabel: `Candado ${nombreInst(t)}`, ariaPressed: String(!!t.candado)}),
      boton("× Quitar", () => hacer(async () => { S.inst = S.inst.filter((x) => x !== t); for (const k of ["entradas", "tipos", "firmas", "editadas", "quitadas"]) delete S[k][t.uid]; }), {title: "Quitar este instrumento de la escena"})]),
    avisoReceta(t, (conservar) => generarPista(t, false, conservar), !t.notas.length),
    t.tocado ? panelTocado(t) : null,
    tipo === "secuencia" && !t.tocado ? el("div", {className: "fila"}, [el("span", {className: "rot", textContent: "Intención"}), ...INTENCIONES.map(([txt, estilo, figura, tipoLead]) =>
      boton(txt, () => hacer(async () => { t.estilo = estilo; t.extra = {}; t.molde = null; t.resumen = ""; t.control = Object.assign({}, t.control, {figura: figura || "auto"});
        if (figura === "melodia") t.control.lead_tipo = tipoLead || (["noventa", "psy"].includes(t.control.lead_tipo) ? "auto" : t.control.lead_tipo || "auto");
        if (figura === "melodia") t.compases = Math.max(16, t.compases || 8);           // el lead respira en 16 compases (dos vueltas)
        if (figura === "piano") t.control.posicion = "todos";                            // el piano dice él dónde cae cada nota
        await generarPista(t, true); }),
        {className: t.estilo === estilo && (!figura || (t.control || {}).figura === figura)
          && (figura !== "melodia" || (tipoLead ? (t.control || {}).lead_tipo === tipoLead : !["noventa", "psy"].includes((t.control || {}).lead_tipo))) ? "sel" : ""}))]) : null,
    el("div", {className: "fila"}, [el("label", {className: "ctl"}, [el("span", {textContent: "Patrón"}), selector(String(t.compases || 8), PATRONES, (v) => hacer(async () => { t.compases = +v; await generarPista(t, false); }), "Patrón " + nombreInst(t))]),
      el("label", {className: "ctl"}, [el("span", {textContent: "Seed"}), el("input", {type: "text", value: t.seed || "", maxLength: 20, size: 11, ariaLabel: `Seed ${nombreInst(t)}`,
        onchange: (ev) => { const v = ev.target.value.trim(); if (v && v !== t.seed) hacer(async () => { recordar(t); t.seed = v; await generarPista(t, false); }); }})]),
      el("span", {textContent: "Densidad"}), el("div", {style: "flex:1;min-width:120px"}, [dens]), dv,
      boton("−", () => hacer(async () => { t.octava = Math.max(-4, t.octava - 1); }), {title: "Bajar octava", ariaLabel: `Bajar octava ${nombreInst(t)}`}),
      el("span", {textContent: "Oct " + (t.octava > 0 ? "+" : "") + t.octava}),
      boton("+", () => hacer(async () => { t.octava = Math.min(4, t.octava + 1); }), {title: "Subir octava", ariaLabel: `Subir octava ${nombreInst(t)}`})]),
    el("div", {className: "ctls"}, [
      el("label", {className: "ctl"}, [el("span", {textContent: "Patch"}), selector(String(t.patch || 0), [["0", "Sin cambio"], ...[...Array(128).keys()].map((i) => [String(i + 1), String(i + 1) + nombrePatchCi(t, i)])],
        (v) => hacer(async () => { t.patch = +v; if (t.patch) { await midi(t, {pc: t.patch}); const n = sinteCircuit(t); if (n) await reponerFx(n); } }), `Patch ${nombreInst(t)}`, true)]),
      el("label", {className: "ctl", title: `Máquina: ${cc.maquina}`}, [el("span", {textContent: "Filtro"}), selector(t.filtro == null ? "no" : "si", [["no", "Como esté en la máquina"], ["si", "Fijar para esta escena"]],
        (v) => hacer(async () => { t.filtro = v === "si" ? 90 : null; t.reso = v === "si" ? 40 : null; if (v === "si") { await midi(t, {cc: cc.corte, valor: 90}); await midi(t, {cc: cc.reso, valor: 40}); } }), `Filtro ${nombreInst(t)}`)]),
      ...(t.filtro != null ? [barra("Corte", "filtro", cc.corte), barra("Resonancia", "reso", cc.reso)] : []),
      ...(tipo !== "pads" ? [el("label", {className: "ctl"}, [el("span", {textContent: "Motivo"}), selector(String(t.motivo || 0), [["0", "Todo el patrón"], ["1", "Repetir el 1er compás"], ["2", "Repetir 2 compases"], ["4", "Repetir 4 compases"]],
          (v) => hacer(async () => { t.motivo = +v; }), `Motivo ${nombreInst(t)}`)]),
        el("label", {className: "ctl"}, [el("span", {textContent: "Ámbito"}), selector(String(t.ambito || 0), [["0", "Libre"], ["24", "Dos octavas"], ["12", "Una octava"]],
          (v) => hacer(async () => { t.ambito = +v; }), `Ámbito ${nombreInst(t)}`)])] : [])]),
    tipo !== "pads" ? panelSidechain(t) : null,
    panelFxSinte(t),
    panelFreak(t),
    panelModula(t),
    tipo === "secuencia" ? filaIdeas(t) : el("div", {className: "fila"}, [filaFavs(t)]),
    filas.length ? control(t, filas, () => generarPista(t, false)) : null,
    tipo === "secuencia" ? bloqueMolde(t) : null,
    tipo !== "pads" ? editorNotas(t) : null,
    filaLlevar(t)])]);
}

// ---- Ideas dentro del taller (lo del panel de Ideas de la app) ----
const PERFILES = [["intro", "Intro"], ["groove", "Groove"], ["drop", "Drop"], ["break", "Break"], ["climax", "Clímax"]];
function perfilEscena() {   // como en la app: por el nombre de la parte o, si no dice, por su energía
  const p = (escena && arreglo.partes[escena.parte]) || {}, n = (p.nombre || "").toLowerCase();
  if (/intro|inicio|amanecer|outro|cierre|salida/.test(n)) return "intro";
  if (/break|descanso|respiro|calma|rise|subida/.test(n)) return "break";
  if (/cl[ií]max|pico|cima/.test(n)) return "climax";
  if (/drop/.test(n)) return "drop";
  if (/groove|drive|build|tensi/.test(n)) return "groove";
  const e = p.energia ?? 0.5;
  return e < 0.3 ? "intro" : e < 0.6 ? "groove" : e < 0.85 ? "drop" : "climax";
}
async function idea(t, modo) {
  const perfil = t.perfil || perfilEscena();
  if (modo === "ritmo") t.variante = (t.variante || 0) + 1;
  const r = await api("/api/estudio/idea", {motor: t.pista, ajustes: ajustesDe(t), modo, perfil, variante: t.variante || 1,
    evitar: t.hist.map((h) => (typeof h === "string" ? h : h.seed)).filter(Boolean).slice(-8)});
  recordar(t);
  const cambios = Object.assign({}, r.cambios);
  delete cambios.seed;
  t.extra = modo === "ritmo" ? Object.assign({}, t.extra, cambios) : cambios;
  if (r.seed) t.seed = r.seed;
  if (cambios.estilo) t.estilo = cambios.estilo;
  if (modo !== "ritmo") { t.control = {}; t.molde = null; }
  t.resumen = r.resumen || "";
  await generarPista(t, false);
  avisar(`${nombreInst(t)}: ${t.resumen || "otra idea"}.`);
}
function filaIdeas(t) {
  const perfil = t.perfil || perfilEscena(), nombreP = (PERFILES.find((x) => x[0] === perfil) || [, perfil])[1];
  return el("div", {className: "fila"}, [el("span", {className: "rot", textContent: "Ideas"}),
    selector(t.perfil || "", [["", `Sección: la de la escena (${(PERFILES.find((x) => x[0] === perfilEscena()) || [, ""])[1]})`], ...PERFILES.map(([k, v]) => [k, `Sección: ${v}`])],
      (v) => hacer(async () => { t.perfil = v; }), `Sección ${nombreInst(t)}`),
    boton(`Otra idea · ${nombreP}`, () => hacer(() => idea(t, "seccion")), {title: "Una seed nueva que suene a esa sección (Intro y Break más lentos y con menos notas)", disabled: t.estilo === "roll"}),
    boton("Otro ritmo · misma idea", () => hacer(() => idea(t, "ritmo")), {title: "Las mismas notas con otro groove, otra velocidad o notas que se caen", disabled: t.estilo === "roll"}),
    boton("🎲 Todo nuevo", () => hacer(() => idea(t, "todo")), {title: "Azar completo: estilo, figura, groove, velocidad… o un step sequencer escrito por la seed"}),
    filaFavs(t),
    t.resumen ? el("span", {className: "mut", textContent: t.resumen}) : null]);
}
// ★ Mis ideas: se guardan en el tema y sirven en cualquier escena (para instrumentos del mismo tipo, o para el beat).
let favs = [];
const DATOS_FAV = ["estilo", "control", "extra", "seed", "densidad", "compases", "octava", "motivo", "ambito", "edits", "molde", "resumen"];
function filaFavs(t) {
  const tipo = tipoMotor(t.pista), mias = favs.map((f, i) => [f, i]).filter(([f]) => f.tipo === tipo);
  return el("span", {className: "fila"}, [
    boton("★", () => hacer(async () => {
      favs.push({tipo, nombre: `${nombreInst(t)} · ${t.resumen || textoEstilo(t)} · ${t.seed}`, datos: JSON.parse(JSON.stringify(Object.fromEntries(DATOS_FAV.map((k) => [k, t[k]]))))});
      avisar("Guardada en Mis ideas.");
    }), {title: "Guardar esta idea en Mis ideas", ariaLabel: `Guardar idea ${nombreInst(t)}`}),
    mias.length ? selector("", [["", `Mis ideas (${mias.length})…`], ...mias.map(([f, i]) => [String(i), f.nombre]), ["borrar", "— Borrar la última guardada —"]], (v) => v && hacer(async () => {
      if (v === "borrar") { const k = mias[mias.length - 1][1]; favs.splice(k, 1); return; }
      recordar(t); Object.assign(t, JSON.parse(JSON.stringify(favs[+v].datos))); await generarPista(t, false);
    }), `Mis ideas ${nombreInst(t)}`) : null]);
}
function filaFavsBeat() {
  const mias = favs.map((f, i) => [f, i]).filter(([f]) => f.tipo === "beat");
  return el("span", {className: "fila"}, [
    boton("★", () => hacer(async () => { favs.push({tipo: "beat", nombre: `Beat · ${(Baterista.ESTILOS[S.beat.partida] || {n: S.beat.estilo}).n} · ${(S.beat.seeds || {}).base || ""}`, datos: foto()}); avisar("Beat guardado en Mis ideas."); }),
      {title: "Guardar este beat en Mis ideas", ariaLabel: "Guardar beat"}),
    mias.length ? selector("", [["", `Mis beats (${mias.length})…`], ...mias.map(([f, i]) => [String(i), f.nombre])], (v) => v && hacer(async () => {
      S.beat.hist.push(foto()); Object.assign(S.beat, JSON.parse(JSON.stringify(favs[+v].datos))); await generarBeat(false);
    }), "Mis beats") : null]);
}
// Molde de la biblioteca de MIDIs: el ritmo y la articulación de un clip tuyo; cada seed solo escribe las alturas.
const BIB = {resumen: null, clips: {}};
async function bibLista(tipo) {
  if (BIB.clips[tipo]) return BIB.clips[tipo];
  const d = await fetch("/api/biblioteca?tipo=" + encodeURIComponent(tipo)).then((r) => r.json());
  BIB.resumen = d.resumen || {total: 0, tipos: {}, nombres_tipo: {}};
  return (BIB.clips[tipo] = d.clips || []);
}
function bloqueMolde(t) {
  const caja = el("div", {className: "fila"});
  const pintarMolde = async () => {
    try {
      const tipoBib = t.bibTipo || "riff", clips = await bibLista(tipoBib), R = BIB.resumen || {tipos: {}};
      if (!R.total) { caja.replaceChildren(el("span", {className: "mut", textContent: "Tu biblioteca de MIDIs está vacía: súbela desde la app (Ajustes → Biblioteca) para usar un clip como molde."})); return; }
      const tipos = Object.keys(R.tipos || {}).map((k) => [k, `${(R.nombres_tipo || {})[k] || k} (${R.tipos[k]})`]);
      const i = Math.max(0, clips.findIndex((x) => x.id === t.bibClip));
      const usar = (k) => hacer(async () => {
        const cl = clips[(k + clips.length) % clips.length];
        const d = await fetch(`/api/biblioteca/molde?id=${encodeURIComponent(cl.id)}&desde=0`).then((r) => r.json());
        if (d.error) throw new Error(d.error);
        const texto = JSON.stringify(d.molde);
        recordar(t);
        t.bibClip = cl.id; t.estilo = "roll"; t.molde = {id: cl.id, nombre: cl.n || cl.nombre || cl.id};
        t.extra = {estilo: "roll", posicion: "todos", roll: texto, roll_molde: texto, roll_seed: true, roll_gen: t.seed || "", roll_estado: ""};
        await generarPista(t, false);
      });
      caja.replaceChildren(el("span", {className: "rot", textContent: "Molde"}),
        selector(tipoBib, tipos, (v) => { t.bibTipo = v; pintarMolde(); }, `Tipo de molde ${nombreInst(t)}`),
        clips.length ? selector(t.bibClip || "", [["", "Elige un clip…"], ...clips.map((x, k) => [x.id, `${k + 1}/${clips.length} · ${x.n || x.nombre || x.id}`])], (v) => v && usar(clips.findIndex((x) => x.id === v)), `Clip de molde ${nombreInst(t)}`) : el("span", {className: "mut", textContent: "Sin clips de ese tipo"}),
        boton("◀", () => usar(i - 1), {disabled: !clips.length, ariaLabel: "Clip anterior"}), boton("▶", () => usar(t.bibClip ? i + 1 : 0), {disabled: !clips.length, ariaLabel: "Clip siguiente"}),
        t.molde ? boton("Quitar molde", () => hacer(async () => { recordar(t); t.molde = null; t.extra = {}; t.estilo = estiloInicial(t.pista); await generarPista(t, false); })) : null,
        el("span", {className: "mut", textContent: t.molde ? `📌 ${t.molde.nombre}: «Otra idea» cambia las notas y mantiene su ritmo.` : "Un clip tuyo pone el ritmo; la seed escribe las notas."}));
    } catch (e) { caja.replaceChildren(el("span", {className: "mut", textContent: "Biblioteca: " + e.message})); }
  };
  const det = el("details", {open: !!t.abreMolde, ontoggle: (ev) => { t.abreMolde = ev.target.open; if (ev.target.open) pintarMolde(); }},
    [el("summary", {textContent: `Molde de tu biblioteca${t.molde ? " · 📌 " + t.molde.nombre : ""}`}), caja]);
  if (t.abreMolde) pintarMolde();
  return det;
}
// Llevar un instrumento (su idea, patrón, sonido y ediciones) a otras escenas del taller: quedan escritas al tiro.
function filaLlevar(t) {
  const otras = (arreglo.partes || []).map((p, i) => [p, i]).filter(([p]) => p.escena && (!escena || p.escena !== escena.id));
  if (!otras.length) return null;
  return el("div", {className: "fila"}, [selector("", [["", "Llevar a otras escenas…"], ["todas", `A todas las escenas del taller (${otras.length})`], ...otras.map(([p, i]) => [p.escena, `A «${p.nombre}»`])],
    (v) => v && hacer(() => llevar(t, v === "todas" ? otras.map(([p]) => p.escena) : [v])), `Llevar ${nombreInst(t)}`)]);
}
async function llevar(t, ids) {
  await guardarEscena();
  const patron = notasInst(t), hechas = [];
  for (const id of ids) {
    const k = arreglo.partes.findIndex((p) => p.escena === id), st = (arreglo.taller || {})[id];
    if (k < 0 || !st) continue;
    st.inst = (st.inst || []).slice();
    const j = st.inst.findIndex((x) => x.pista === t.pista), uid = j >= 0 ? st.inst[j].uid : t.uid;
    const copia = Object.assign(JSON.parse(JSON.stringify(t)), {uid, hist: []});
    soltarFijo(copia); if (!copia.fijo) copia.notas = [];
    if (j >= 0) st.inst[j] = copia; else st.inst.push(copia);
    const L = arreglo.partes[k].compases, a0 = Partes.inicio(arreglo, k) * 16, a1 = a0 + L * 16, pre = prefijo(id);
    const notas = Ritmo.extender(patron, t.compases || 8, L, (st.entradas || {})[uid], ((st.tipos || {})[uid] || "directo") === "subida" ? "directo" : (st.tipos || {})[uid] || "directo").sort(orden);
    arreglo.regiones = arreglo.regiones.filter((r) => !(r.clip === pre + uid && r.desde >= a0 && r.desde < a1));
    arreglo.clips[pre + uid] = {nombre: `${nombreInst(t)} · ${arreglo.partes[k].nombre}`, motor: t.pista, compases: L, notas, ...(t.contexto ? {contexto: ajustarContexto(t.contexto, L)} : {}), ...(t.modula && t.modula.filas.length ? {modula: JSON.parse(JSON.stringify(t.modula))} : {}), ...(freakDe(t) ? {freak: freakDe(t)} : {})};
    arreglo.regiones.push({id: "r" + pre + uid, pista: t.pista, clip: pre + uid, desde: a0, pasos: L * 16, sigue: true});
    st.firmas = Object.assign({}, st.firmas, {[uid]: firma(notas)});
    for (const m of ["editadas", "quitadas"]) if (st[m]) delete st[m][uid];
    sonidoEnTramo(copia, a0, a1, id, true);
    hechas.push(arreglo.partes[k].nombre);
  }
  await guardarArreglo();
  avisar(hechas.length ? `${nombreInst(t)} quedó en ${hechas.map((x) => `«${x}»`).join(", ")}.` : "No encontré esas escenas.");
}
// Seeds: la de la escena decide en conjunto todo lo que no tiene candado (beat e instrumentos); cada instrumento
// muestra la suya y se puede escribir para volver a una idea.
function semillasDe(texto) { let i = 0; return Baterista.semillas(() => Ritmo.azar("escena", texto, i++)); }
async function aplicarSeedEscena(texto) {
  S.seedEscena = texto;
  if (!S.beat.candado) { S.beat.hist.push(foto()); S.beat.seeds = semillasDe(texto); S.beat.propias = []; S.beat.toques = {}; S.beat.vacio = false; await generarBeat(false); }
  for (const t of S.inst) if (!t.candado) { recordar(t); t.seed = `${texto}-${t.uid}`.slice(0, 20); if (!enRelacion(t)) await generarPista(t, false); }
  await generarJuntas();
}
const seedNueva = () => Math.floor(Math.random() * 0xfffff).toString(16).toUpperCase().padStart(5, "0");
let formNuevo = null;   // {nombre, salida, canal} mientras se crea un instrumento
function filaNuevo() {
  const f = formNuevo;
  if (!f) return null;
  return el("div", {className: "fila"}, [el("span", {className: "rot", textContent: "Nuevo"}),
    el("label", {className: "ctl"}, [el("span", {textContent: "Nombre"}), el("input", {type: "text", value: f.nombre, maxLength: 16, size: 10,
      ariaLabel: "Nombre del instrumento nuevo", placeholder: "opcional", oninput: (ev) => { f.nombre = ev.target.value; }})]),
    el("label", {className: "ctl"}, [el("span", {textContent: "Destino"}), selector(f.salida, E.salidas.map((x) => [x, x]), (v) => { f.salida = v; }, "Destino del instrumento nuevo")]),
    el("label", {className: "ctl"}, [el("span", {textContent: "Canal"}), selector(String(f.canal), [...Array(16).keys()].map((i) => [String(i + 1), String(i + 1)]), (v) => { f.canal = +v; }, "Canal del instrumento nuevo")]),
    boton("Crear", () => hacer(async () => {
      const r = await api("/api/estudio/instrumento", f);
      formNuevo = null;
      await preparar(true);
      agregarInst(r.id);
      await preparar(); await generarPista(S.inst[S.inst.length - 1], true);
    }), {className: "p"}),
    boton("Cancelar", () => { formNuevo = null; pintar(); })]);
}
function agregarInst(pista) {
  let uid = "i" + Math.floor(Math.random() * 46656).toString(36);
  while (S.inst.some((x) => x.uid === uid)) uid += "x";
  S.inst.push(nuevoInst(uid, pista));
}
function cabeceraInst() {
  const usados = new Set(S.inst.map((x) => x.pista));
  const libres = E.motores.filter((x) => x.tipo === "notas" && !usados.has(x.id));
  return el("section", {className: "pista"}, [el("div", {className: "fila"}, [el("b", {textContent: "Instrumentos"}),
    selector("", [["", libres.length ? "+ Agregar instrumento…" : "No quedan motores libres"], ...libres.map((x) => [x.id, `${x.nombre} · ${x.salida} ch ${x.canal}`])], (v) => v && hacer(async () => {
      agregarInst(v);
      await preparar(); await generarPista(S.inst[S.inst.length - 1], true);
    }), "Agregar instrumento"),
    boton("+ Nuevo…", () => { formNuevo = formNuevo ? null : {nombre: "", salida: E.salidas[0] || "", canal: 1}; pintar(); }, {title: "Crear un instrumento eligiendo destino y canal"}),
    boton("Otra idea de la escena", () => hacer(() => aplicarSeedEscena(seedNueva())), {className: "p", title: "Una seed nueva para el beat y cada instrumento sin candado"}),
    el("label", {className: "ctl"}, [el("span", {textContent: "Seed de la escena"}),
      el("input", {type: "text", value: S.seedEscena || "", maxLength: 12, size: 8, ariaLabel: "Seed de la escena", placeholder: "—",
        onchange: (ev) => { const v = ev.target.value.trim().toUpperCase(); if (v) hacer(() => aplicarSeedEscena(v)); }})]),
    el("span", {className: "mut", textContent: "🔒 en un instrumento (o en el beat) lo deja fijo."})]),
    filaNuevo(), filaFormacion(), bloqueRelacion()]);
}
// Formación: una seed reparte roles y estilos entre los instrumentos sin candado (lead, contrapunto, pulso…).
const PAPEL_DE_ROL = {lead: "protagonista", contra: "contrapunto", pulso: "pulso", climax: "melodico", adorno: "textura", canto: "textura"};
function filaFormacion() {
  const sin = S.inst.filter((t) => !t.candado);
  const armar = (seed) => hacer(async () => {
    const r = await api("/api/estudio/formacion", {seed, motores: sin.map((t) => t.pista)});
    for (const t of sin) {
      const sec = r.secciones[t.pista];
      if (!sec) continue;
      recordar(t);
      t.extra = Object.assign({}, sec); delete t.extra.seed;
      if (sec.seed) t.seed = sec.seed;
      t.estilo = sec.estilo || sec.progresion || t.estilo; t.control = {}; t.molde = null;
      const rol = r.papeles[t.pista];
      if (PAPEL_DE_ROL[rol]) t.papel = PAPEL_DE_ROL[rol];
      t.resumen = ((r.roles || []).find((x) => x.id === t.pista) || {}).rol || "";
      if (!enRelacion(t)) await generarPista(t, false);
    }
    await generarJuntas();
    S.formacion = r.seed;
    avisar(`Formación ${r.seed}: ${(r.roles || []).map((x) => `${x.nombre} ${x.rol}${x.que ? " (" + x.que + ")" : ""}`).join(" · ")}`);
  });
  return el("div", {className: "fila"}, [el("span", {className: "rot", textContent: "Formación"}),
    boton("🎲 Formación", () => armar(""), {title: "Una seed que reparte roles que se complementan entre los instrumentos sin candado", disabled: !sin.length}),
    el("input", {type: "text", value: S.formacion || "", maxLength: 24, size: 8, ariaLabel: "Seed de la formación", placeholder: "seed",
      onchange: (ev) => { const v = ev.target.value.trim(); if (v) armar(v); }}),
    el("span", {className: "mut", textContent: "Si la Relación está prendida, también les da su papel."})]);
}
// Relación entre secuencias: cada secuencia con su papel; se generan juntas y se reparten altura, turnos y aire.
const PAPELES = [["libre", "Libre (referencia)"], ["protagonista", "Lead"], ["melodico", "Riff"], ["contrapunto", "Respuesta"], ["textura", "Atmósfera"], ["pulso", "Pulso"]];
function bloqueRelacion() {
  const R = S.relacion = Object.assign({activa: false, estilo: "", seed: "", registro: 0.6, densidad: 0, ajustes: {}}, S.relacion);
  const seqs = S.inst.filter((t) => tipoMotor(t.pista) === "secuencia");
  const rehacer = () => hacer(async () => { await generarJuntas(); if (!R.activa) for (const t of seqs) await generarPista(t, false); });
  const [reg, regv] = deslizador(Math.round((R.registro ?? 0.6) * 100), 100, (v) => { R.registro = v / 100; rehacer(); }, "Separación en altura", (v) => v + "%");
  const [den, denv] = deslizador(Math.round(((R.densidad || 0) + 1) * 50), 100, (v) => { R.densidad = v / 50 - 1; rehacer(); }, "Densidad de la relación", (v) => (v === 50 ? "como viene" : (v > 50 ? "+" : "−") + Math.abs(v - 50) * 2 + "%"));
  const prendidos = Object.entries(R.ajustes || {}).filter(([, v]) => v > 0).map(([k, v]) => `${k} ${Math.round(v * 100)}%`).join(", ");
  return el("details", {open: !!S.abreRelacion, ontoggle: (ev) => { S.abreRelacion = ev.target.open; }}, [
    el("summary", {textContent: `Relación entre secuencias${R.activa ? " · prendida" : ""}`}),
    seqs.length < 2 ? el("p", {className: "mut", textContent: "Suma al menos dos secuencias para que se relacionen."}) : null,
    el("div", {className: "fila"}, [
      el("label", {className: "ctl"}, [el("input", {type: "checkbox", checked: !!R.activa, ariaLabel: "Relación prendida", onchange: (ev) => { R.activa = ev.target.checked; rehacer(); }}), el("span", {textContent: "Prendida"})]),
      selector(R.estilo || "", [["", "Sin carriles de estilo"], ["goa", "Carriles Goa"], ["psy", "Carriles Psy"], ["hipnotico", "Carriles Hipnótico"]], (v) => { R.estilo = v; rehacer(); }, "Estilo de la relación"),
      boton("🎲 Relación", () => hacer(async () => { const r = await api("/api/vinculo/seed", {seed: "", decide: ["encuentro", "hocket", "desfase", "contrario", "turnos", "parentesco", "entrelazado"]}); R.seed = r.seed; R.ajustes = r.ajustes; await generarJuntas(); }),
        {title: "Una seed elige cómo se relacionan (encuentros, hocket, desfase, turnos…)", disabled: !R.activa}),
      el("span", {className: "mut", textContent: R.seed ? `seed ${R.seed}${prendidos ? " · " + prendidos : ""}` : ""})]),
    el("div", {className: "ctls"}, [
      ...seqs.map((t) => el("label", {className: "ctl"}, [el("span", {textContent: nombreInst(t)}), selector(t.papel || "libre", PAPELES, (v) => { t.papel = v; rehacer(); }, `Papel ${nombreInst(t)}`)])),
      el("label", {className: "ctl"}, [el("span", {textContent: "Separación"}), reg, regv]),
      el("label", {className: "ctl"}, [el("span", {textContent: "Densidad"}), den, denv])]),
    el("p", {className: "mut", textContent: "Solo cambian las secuencias con papel; las libres suenan igual y sirven de referencia. Prendida, las secuencias se generan juntas."})]);
}
let vista = "taller";   // "taller" (la escena abierta) o "tema" (todas las escenas en fila)
// Redibuja sin perder el control que tenía el foco (si no, la flecha del teclado sirve una sola vez).
function pintar() {
  const foco = document.activeElement && document.activeElement.getAttribute("aria-label");
  pintarTodo();
  if (!foco) return;
  const x = [...document.querySelectorAll("[aria-label]")].find((e) => e.getAttribute("aria-label") === foco);
  if (x && x !== document.activeElement) x.focus({preventScroll: true});
}
// ---- Step sequencer: la página /pasos de la app en un panel abajo, sobre el instrumento elegido. La escena sigue
// sonando y a la vista. Vive fuera de «pistas», que se repinta entero con cada cambio.
let PS = null;     // {uid, escena, caja, marco, titulo, elige, pend, timer, firma, reloj}
const firmaPasos = (t) => firma(notasInst(t));
// Lo que suena de un instrumento, como pasos: grados de la escala de la escena, una nota por paso, hasta 4 compases.
function pasosDe(t) {
  const notas = notasInst(t), arm = armoniaEscena() || {}, esc = (E.escalas || {})[arm.escala];
  if (!notas.length) return "";
  const escala = esc && esc.length === 7 ? esc : [0, 1, 3, 5, 7, 8, 10];
  const tonica = Math.max(0, (E.notas || E.notasNombres || ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]).indexOf(arm.tonica || "F"));
  const grave = Math.min(...notas.map((n) => n[1])), raiz = grave - ((((grave - tonica) % 12) + 12) % 12);
  const total = (t.compases || 8) * 16, por = new Map();
  for (const [tick, nota, vel, dur] of notas.slice().sort((a, b) => a[0] - b[0] || b[1] - a[1])) {
    const p = Math.round(tick / 6);
    if (p >= total || por.has(p)) continue;
    const rel = nota - raiz, oct = Math.floor(rel / 12), r = rel - oct * 12;
    let idx = 0;
    escala.forEach((x, j) => { if (Math.abs(x - r) < Math.abs(escala[idx] - r)) idx = j; });
    const l = Math.max(1, Math.ceil(dur / 6)), n = {g: oct * 7 + idx, l, gt: Math.max(0.05, Math.min(1, Math.round(dur / l / 6 * 20) / 20))};
    const v = Math.min(127, Math.round((vel || 96) / 0.96));      // el motor toca v=100 como 96
    if (v !== 100) n.v = v;
    por.set(p, n);
  }
  // El loop más corto que repite lo mismo (1 o 2 compases); si no, los primeros 4.
  const igualCada = (L) => [...Array(total).keys()].every((p) => { const a = por.get(p), b = por.get(p % L); return (!a && !b) || (a && b && a.g === b.g); });
  const L = [16, 32].find((x) => x < total && igualCada(x)) || Math.min(64, total);
  return JSON.stringify({largo: L, notas: [...por].filter(([p]) => p < L).map(([p, n]) => Object.assign({p}, n, {l: Math.min(n.l, L - p)})), rot: 0, vel: "x1"});
}
const escritos = (t) => t.estilo === "roll" && (t.extra || {}).roll && !t.extra.roll_seed;    // las notas son las del roll, tal cual
function abrirPasos(t) {
  if (PS && PS.uid === t.uid) return;
  if (PS) cerrarPasos(true);
  const marco = el("iframe", {src: "/pasos?estudio=1", title: "Step sequencer"}), elige = el("span");
  const caja = el("section", {id: "pasos-panel", ariaLabel: "Step sequencer"}, [
    el("div", {className: "fila"}, [el("b", {textContent: "▦ Pasos"}), elige,
      boton("▶", () => $("tocar").click(), {title: "Escuchar la escena", ariaLabel: "Escuchar desde los pasos"}), boton("■", () => $("parar").click(), {title: "Parar", ariaLabel: "Parar desde los pasos"}),
      boton("↕", () => { document.body.classList.toggle("pasos-alto"); }, {title: "Más alto o más bajo", ariaLabel: "Cambiar el alto del step sequencer"}),
      boton("Listo", () => cerrarPasos(), {className: "p"})]), marco]);
  document.body.append(caja); document.body.classList.add("con-pasos");
  PS = {uid: t.uid, escena: escena.id, caja, marco, elige, pend: null, timer: null, firma: firmaPasos(t), reloj: null};
  if (S.editadas[t.uid]) avisar(`${nombreInst(t)} está editado en la línea de tiempo y suena como quedó allá: usa «Rehacer desde el taller» para oír los pasos.`);
  pintar();
}
function cerrarPasos(callado) {
  if (!PS) return;
  const x = PS;
  if (x.pend) { clearTimeout(x.timer); aplicarPasos(x); }
  x.caja.remove(); PS = null; document.body.classList.remove("con-pasos", "pasos-alto");
  if (!callado) pintar();
}
// Los pasos llegan 0,4 s después del último cambio y pasan por el motor: suena lo que haría la secuencia en la app.
function aplicarPasos(x) {
  const d = x.pend; x.pend = null;
  if (!d) return;
  return hacer(async () => {
    const t = S.inst.find((y) => y.uid === x.uid);
    if (!t || !escena || escena.id !== x.escena) return;
    const eran = escritos(t), antes = eran ? [] : notasInst(t);
    if (!conPasos(t) || !eran) {      // desde aquí manda lo escrito: ↶ vuelve a la idea de antes, con su octava y todo
      if (t.seed) t.hist.push(JSON.parse(JSON.stringify(Object.fromEntries([...IDEA, "octava", "motivo", "ambito", "edits", "densidad"].map((k) => [k, t[k]])))));
      if (!eran) Object.assign(t, {octava: 0, motivo: 0, ambito: 0, edits: {}});
      Object.assign(t, {densidad: 100, molde: null, resumen: ""});
    }
    t.estilo = "roll"; t.extra = {pasos: true, roll: d.roll, recorrido: d.recorrido || "adelante"};
    await generarPista(t, false);
    if (antes.length && t.notas.length) {      // en la misma octava en que sonaba
      const medio = (ns) => ns.map((n) => n[1]).sort((a, b) => a - b)[Math.floor(ns.length / 2)];
      t.octava = tope(Math.round((medio(antes) - medio(t.notas)) / 12), -4, 4);
    }
    x.firma = firmaPasos(t);
    if (PS === x) x.marco.contentWindow.postMessage({tipo: "yantra-roll-aviso", texto: `Suena en la escena · ${t.notas.length} notas en ${t.compases || 8} compases`}, location.origin);
  });
}
window.addEventListener("message", (ev) => {
  if (ev.origin !== location.origin || !PS || ev.source !== PS.marco.contentWindow) return;
  const d = ev.data || {}, t = S.inst.find((y) => y.uid === PS.uid);
  if (!t) return;
  if (d.tipo === "yantra-roll-listo") {
    const arm = armoniaEscena() || {}, x = t.extra || {};
    PS.marco.contentWindow.postMessage({tipo: "yantra-roll-datos", taller: true, nombre: nombreInst(t), tonica: arm.tonica || "F", escala: arm.escala || "frigio",
      roll: escritos(t) ? x.roll : pasosDe(t), recorrido: escritos(t) ? x.recorrido || "adelante" : "adelante"}, location.origin);
  } else if (d.tipo === "yantra-roll-cambio" && typeof d.roll === "string") {
    const x = PS;
    x.pend = d; clearTimeout(x.timer); x.timer = setTimeout(() => aplicarPasos(x), 400);
  }
});
// Con cada repintado: el panel sigue a su instrumento, y si este cambió por otro lado (Otra idea, ↶, estilo) se vuelve a leer.
function pasosAlDia() {
  if (!PS) return;
  const t = escena && escena.id === PS.escena && !S.conector && vista === "taller" && S.inst.find((y) => y.uid === PS.uid);
  if (!t || t.tocado) return cerrarPasos(true);
  const con = S.inst.filter((y) => ["secuencia", "bajo"].includes(tipoMotor(y.pista)) && !y.tocado);
  PS.elige.replaceChildren(selector(t.uid, con.map((y) => [y.uid, nombreInst(y)]), (v) => abrirPasos(S.inst.find((y) => y.uid === v)), "Instrumento del step sequencer"));
  if (!PS.pend && firmaPasos(t) !== PS.firma) { PS.firma = firmaPasos(t); PS.marco.src = "/pasos?estudio=1"; }
}
// El paso que suena: entre una lectura del servidor y la siguiente se calcula con el tempo.
setInterval(() => {
  if (!PS) return;
  const t = S.inst.find((y) => y.uid === PS.uid), r = PS.reloj;
  const p = sonando && r && t ? (r.paso + Math.min(0.6, (performance.now() - r.en) / 1000) * r.bpm / 15) % ((t.compases || 8) * 16) : -1;
  PS.marco.contentWindow.postMessage({tipo: "yantra-roll-paso", paso: p}, location.origin);
}, 60);

function pintarTodo() {
  pasosAlDia();
  document.body.dataset.vista = vista;
  $("ver-taller").classList.toggle("sel", vista === "taller"); $("ver-tema").classList.toggle("sel", vista === "tema");
  if (vista === "tema") { $("pistas").replaceChildren(vistaTema()); pintarEscenas(); return; }
  if (!escena) { $("pistas").replaceChildren(el("section", {className: "pista"}, [el("p", {textContent: "Elige arriba una parte de la línea de tiempo para armarla aquí, o crea una escena nueva con el largo que quieras."})])); pintarEscenas(); return; }
  if (S.conector) { $("pistas").replaceChildren(tarjetaConector()); pintarEscenas(); return; }
  $("pistas").replaceChildren(tarjetaTramo(), tarjetaArmonia(), tarjetaBeat(), cabeceraInst(), ...S.inst.map(tarjetaInst), tarjetaEntradas());
  pintarEscenas();
}

// ---- Derivar: la escena siguiente, justo después de esta, con más o menos energía o como variación ----
const tope = (x, a, b) => Math.max(a, Math.min(b, x));
function mutarEstado(x, modo) {
  const d = modo === "mas" ? 1 : modo === "menos" ? -1 : 0, b = x.beat;
  if (!b.candado) {
    b.densidad = tope(b.densidad + 15 * d, 10, 100); b.sincopa = tope(b.sincopa + 8 * d, 0, 100); b.frase = tope(b.frase + 10 * d, 0, 100);
    b.control = Object.assign({}, b.control, {energia: tope(((b.control || {}).energia || 4) + d, 1, 4)});
    // Variación: otras voces encima del mismo bombo y caja (el pulso se reconoce).
    if (modo === "igual" && b.seeds) { const nuevas = Baterista.semillas(); b.propias = []; b.seeds = Object.assign({}, nuevas, {bombo: b.seeds.bombo2 || b.seeds.bombo, caja: b.seeds.caja2 || b.seeds.caja}); }
    b.hist = []; b.toques = d < 0 ? b.toques : b.toques;
  }
  const otra = (r) => r && Object.assign({}, r, {nivel: tope(r.nivel + 0.2 * d, 0.1, 1)}, modo === "igual" ? {sp: r.sp + "v", giro: (r.giro || r.sp) + "v"} : {});
  if (!b.candado && b.receta) { b.receta = {c: otra(b.receta.c), m: otra(b.receta.m)}; soltarFijoBeat(x); }
  for (const t of x.inst) {
    if (t.candado) continue;
    if (t.receta) { t.receta = otra(t.receta); soltarFijo(t); }
    t.densidad = tope(t.densidad + 15 * d, 10, 100);
    if (t.filtro != null) t.filtro = tope(t.filtro + 20 * d, 0, 127);
    if (modo === "igual") { t.seed = null; t.edits = {}; }
    t.hist = [];
  }
  x.firmas = {}; x.editadas = {}; x.quitadas = {};
  return x;
}
async function copiarEscena() {
  if (!escena) return;
  if (S.conector) throw new Error("Un conector no se copia: abre una escena.");
  clearTimeout(reloj); await guardarEscena();       // lo último que cambiaste entra en la copia
  const i = escena.parte, viejo = escena.id, id = nuevoId(), base = arreglo.partes[i].nombre;
  Partes.copiarEscena(arreglo, i, viejo, id);
  arreglo.taller = Object.assign({}, arreglo.taller, {[id]: JSON.parse(JSON.stringify(arreglo.taller[viejo]))});
  await abrirEscena(i + 1, false, true);
  nota(`«${arreglo.partes[i + 1].nombre}» quedó justo después de «${base}», igual (lo que venía después se corrió).`);
}
async function derivar(modo) {
  if (modo === "copia") return copiarEscena();
  if (!escena) return;
  if (reloj) { clearTimeout(reloj); reloj = null; await guardarEscena(); }
  const estado = mutarEstado(estadoGuardable(), modo);
  await preparar(true);
  const i = arreglo.partes.findIndex((p) => p.escena === escena.id);
  if (i < 0) throw new Error("La parte de esta escena ya no está en la línea de tiempo.");
  const base = arreglo.partes[i], id = nuevoId();
  Partes.insertarDespues(arreglo, i, {nombre: `${base.nombre} ${{mas: "+", menos: "−", igual: "var"}[modo]}`, compases: base.compases, tipo: base.tipo || "",
    energia: tope((base.energia ?? 0.5) + 0.2 * (modo === "mas" ? 1 : modo === "menos" ? -1 : 0), 0, 1), escena: id});
  arreglo.taller = Object.assign({}, arreglo.taller, {[id]: estado});
  await abrirEscena(i + 1, false, true);
  nota(`«${arreglo.partes[i + 1].nombre}» quedó justo después de «${base.nombre}» (lo que venía después se corrió).`);
}

// ---- Tramos: cada ★ se compone aquí y desde ella se rellena su tramo, parte por parte ----
function tramosTema() {
  const t = Criar.tramos(arreglo);
  if (t.length || !escena) return t;
  return [{n: 1, base: escena.parte, partes: arreglo.partes.map((p, i) => i)}];     // tema sin ★: un solo tramo
}
const tramoDe = (i) => tramosTema().find((t) => t.partes.includes(i));
const estadoDe = (i) => (arreglo.taller || {})[(arreglo.partes[i] || {}).escena];
const enParte = (i, pistas) => { const a = inicioDe(i) * 16, b = a + arreglo.partes[i].compases * 16; return arreglo.regiones.filter((r) => pistas.includes(r.pista) && r.desde < b && r.desde + r.pasos > a); };
const intacto = (c) => !c.notas.length || (c.origen === "cria" && c.seed === Criar.firma(c.notas));
// Se puede rellenar lo vacío y lo rellenado que nadie tocó.
function rellenable(i, pistas) {
  const st = estadoDe(i);
  if (st && !st.criada) return false;
  return enParte(i, pistas).every((r) => !arreglo.clips[r.clip] || intacto(arreglo.clips[r.clip]));
}
let ultimaVersion = {};
const opcionesRelleno = (a) => Object.assign({seed: 1, reservar: [], octava: false, sin_final: false, vaciar: false, intruso: false}, a.cria);
// Lo que se elige una vez para todo el tema; vale al rellenar (lo ya rellenado cambia al volver a rellenar).
function panelRelleno(t) {
  const op = opcionesRelleno(arreglo), poner = (k, v) => cambiarTema((x) => { x.cria = Object.assign(opcionesRelleno(x), {[k]: v}); });
  const marca = (txt, si, fn, title) => el("label", {className: "ctl", title}, [el("input", {type: "checkbox", checked: si, onchange: (ev) => fn(ev.target.checked)}), el("span", {textContent: txt})]);
  const otras = S.inst.filter((q) => tipoMotor(q.pista) === "secuencia").slice(1);
  return el("details", {open: !!S.abreRelleno, ontoggle: (ev) => { S.abreRelleno = ev.target.open; }}, [
    el("summary", {textContent: "Opciones del relleno"}),
    el("div", {className: "fila"}, [el("span", {className: "rot", textContent: "Solo en la ★"}),
      ...otras.map((q) => marca(nombreInst(q), op.reservar.includes(q.pista), (si) => poner("reservar", si ? [...op.reservar, q.pista] : op.reservar.filter((y) => y !== q.pista)), "Se guarda para la base: en las demás partes no suena")),
      marca("La octava alta", op.octava, (v) => poner("octava", v), "En las demás partes lo más agudo baja una octava"),
      !otras.length ? el("span", {className: "mut", textContent: "Agrega otra secuencia para poder guardarla (la primera siempre suena)."}) : null]),
    el("div", {className: "fila"}, [el("span", {className: "rot", textContent: "Sorpresas"}),
      marca("Motivo sin final", op.sin_final, (v) => poner("sin_final", v), "Antes de la ★ la primera secuencia no toca el último tiempo de su frase"),
      marca("Vaciar antes de subir", op.vaciar, (v) => poner("vaciar", v), "Sin bombo los 2 compases antes de la ★"),
      marca("Intruso", op.intruso, (v) => poner("intruso", v), "Una voz guardada para la ★ asoma un compás en hasta dos partes anteriores")]),
    el("div", {className: "fila"}, [boton("🎲 Otra tirada del tramo", async () => { await cambiarTema((x) => { x.cria = Object.assign(opcionesRelleno(x), {seed: (opcionesRelleno(x).seed + 1) % 65536}); }); await alRellenar(t.base); },
      {disabled: t.partes.length < 2, title: "Rellena de nuevo todo el tramo con otra variación. Lo hecho a mano y lo fijo no se tocan"})])]);
}
async function rellenar(base, solo) {
  await guardarPendiente();
  await guardarEscena();
  await preparar(true);
  const x = arreglo, madre = estadoDe(base), nombreBase = x.partes[base].nombre;
  if (!madre || madre.criada && solo == null && !x.partes[base].punto) throw new Error(`Primero abre «${nombreBase}» en el taller y compónla.`);
  const tramo = tramoDe(base);
  const claves = [["c", circuit().id], ["m", kit().id], ...(madre.inst || []).map((t) => [t.uid, t.pista])], pistas = claves.map(([, p]) => p);
  const candidatas = solo != null ? [solo] : tramo.partes.filter((i) => i !== base);
  const partes = candidatas.filter((i) => rellenable(i, pistas) && !(solo == null && (x.partes[i].cria || {}).candado));
  if (!partes.length) return `Nada que rellenar: esas partes ya tienen cosas hechas a mano.`;
  for (const i of partes) {
    const a = inicioDe(i) * 16, b = a + x.partes[i].compases * 16, fuera = new Set(enParte(i, pistas)), res = [];
    for (const r of x.regiones) {
      if (!fuera.has(r)) { res.push(r); continue; }
      for (const t of [Partes.trozo(x, r, r.desde, a), Partes.trozo(x, r, b, r.desde + r.pasos)]) if (t) res.push(t);
    }
    x.regiones = res;
    if (solo != null) x.partes[i].cria = Object.assign({}, x.partes[i].cria, {seed: ((x.partes[i].cria || {}).seed || 0) + (solo in ultimaVersion ? 1 : 0), candado: false});
  }
  // Cada instrumento por separado (dos pueden compartir pista), y todos los de la base llegan a cada parte.
  const suyo = prefijo(x.partes[base].escena);
  const armar = () => ({partes: x.partes, mezcla: [], clips: Object.assign({}, x.clips),
    pistas: claves.map(([k, pid]) => Object.assign({}, x.pistas.find((p) => p.id === pid), {id: k, papel: pid === "bajo" ? "bajo" : ""})),
    regiones: x.regiones.filter((r) => r.clip && r.clip.startsWith(suyo)).map((r) => Object.assign({}, r, {pista: r.clip.slice(suyo.length)}))});
  const op = opcionesRelleno(x), secuencias = claves.filter(([, p]) => tipoMotor(p) === "secuencia");
  const guardadas = secuencias.slice(1).filter(([, p]) => op.reservar.includes(p)).map(([k]) => k);
  let voces, recetas, hecho;
  const huella = () => JSON.stringify(claves.map(([k]) => { const r = voces.regiones.find((q) => q.pista === k && q.clip.startsWith(`cr${solo}_`)); return r ? voces.clips[r.clip].notas : []; }));
  for (let vez = 0; vez < 12; vez++) {
    voces = armar(); recetas = {};
    hecho = Criar.criar(voces, base, Object.assign({}, op, {recetas, reservar: guardadas}), partes);
    if (solo == null || hecho.error) break;
    const h = huella();                    // «Otra versión»: que de verdad sea otra
    const primera = !(solo in ultimaVersion);      // la primera vuelta mira cómo está ahora
    if (!primera && h !== ultimaVersion[solo]) { ultimaVersion[solo] = h; break; }
    if (primera) ultimaVersion[solo] = h;
    x.partes[solo].cria.seed++;
  }
  if (hecho.error) throw new Error(`«${nombreBase}» todavía no tiene notas: compónla primero.`);
  // «Intruso»: la primera voz guardada asoma tres notas en el último compás de hasta dos partes anteriores.
  const asoma = op.intruso && guardadas.length ? Criar.intrusas(tramo.partes, base, op.seed) : [], deIntruso = x.clips[suyo + guardadas[0]];
  const tres = deIntruso ? deIntruso.notas.filter((q) => q[0] < 96).slice(0, 3) : [];
  if (solo == null) {      // «Vaciar antes de subir»: sin bombo los 2 compases antes de la base
    const cid = `cr_vaciar${tramo.n}`, hasta = inicioDe(base) * 16;
    x.mezcla = (x.mezcla || []).filter((m) => m.id !== cid && m.id !== "cr_vaciar");
    if (op.vaciar && base > 0 && x.partes[base - 1].compases >= 4 && !x.mezcla.some((m) => m.tipo === "sinbombo" && m.desde < hasta && m.hasta > hasta - 32))
      x.mezcla.push({id: cid, desde: hasta - 32, hasta, tipo: "sinbombo", seed: op.seed});
  }
  partes.forEach((i, n) => {
    const parte = x.partes[i], L = parte.compases, S0 = inicioDe(i) * 16, id = parte.escena || nuevoId() + n, pre = prefijo(id);
    const st = JSON.parse(JSON.stringify(madre)), notasDe = {};
    for (const [k, pid] of claves) {
      const r = voces.regiones.find((q) => q.pista === k && q.desde === S0 && q.clip.startsWith(`cr${i}_`));
      if (k === guardadas[0] && asoma.includes(i) && !r && tres.length) {
        const notas = tres.map(([t, ...v]) => [t + (L - 1) * 96, ...v]);
        notasDe[k] = notas;
        x.clips[pre + k] = Object.assign({}, deIntruso, {nombre: `${parte.nombre} · intruso`, origen: "cria", compases: L, notas, seed: Criar.firma(notas)}, deIntruso.contexto ? {contexto: ajustarContexto(deIntruso.contexto, L)} : {});
        x.regiones.push({id: "r" + pre + k, pista: pid, clip: pre + k, desde: S0, pasos: L * 16, sigue: true});
        continue;
      }
      if (!r) { notasDe[k] = []; continue; }
      const c = voces.clips[r.clip], largoClip = c.compases * 96, notas = [];
      for (let t0 = 0; t0 < L * 96; t0 += largoClip) for (const [t, ...v] of c.notas) if (t0 + t < L * 96) notas.push([t0 + t, ...v]);
      notas.sort(orden); notasDe[k] = notas;
      x.clips[pre + k] = Object.assign({}, c, {compases: L, notas, seed: Criar.firma(notas)}, c.contexto ? {contexto: ajustarContexto(c.contexto, L)} : {});
      x.regiones.push(Object.assign({}, r, {id: "r" + pre + k, pista: pid, clip: pre + k}));
    }
    const rec = recetas[i] || {}, S1 = S0 + L * 16;
    // `previo`: los ajustes de la base que ya van dentro de las notas; vuelven si el instrumento se genera de nuevo.
    st.beat.previo = {L, compases: st.compases, capas: st.beat.capas, redobles: st.beat.redobles}; st.beat.receta = {c: rec.c, m: rec.m};
    for (const t of st.inst || []) {
      t.previo = {octava: t.octava, motivo: t.motivo, ambito: t.ambito, compases: t.compases, edits: t.edits, tocado: t.tocado, L};
      t.receta = rec[t.uid];
      sonidoEnTramo(t, S0, S1, id, true);
      if (t.modula && t.modula.filas.length && x.clips[pre + t.uid]) x.clips[pre + t.uid].modula = JSON.parse(JSON.stringify(t.modula));
      if (freakDe(t) && x.clips[pre + t.uid]) x.clips[pre + t.uid].freak = freakDe(t);
    }
    Object.assign(st, {criada: {base: nombreBase}, compases: L, editadas: {}, quitadas: {}, entradas: {}, tipos: {},
      firmas: Object.fromEntries(Object.entries(notasDe).filter(([, v]) => v.length).map(([k, v]) => [k, firma(v)]))});
    delete st.conector;
    if (st.relacion) st.relacion.activa = false;
    Object.assign(st.beat, {fijo: true, c: notasDe.c, m: notasDe.m, toques: {}, capas: {}, vacio: false, redobles: "todos", fills: {cada: 0}, hist: []});
    for (const t of st.inst || []) {
      Object.assign(t, {fijo: true, notas: notasDe[t.uid], compases: L, octava: 0, motivo: 0, ambito: 0, edits: {}, hist: []});
      delete t.tocado;
    }
    x.taller = Object.assign({}, x.taller, {[id]: st});
    parte.escena = id;
  });
  const usados = new Set(x.regiones.map((r) => r.clip));
  for (const [cid, c] of Object.entries(x.clips)) if (!usados.has(cid) && (c.origen === "cria" || !c.notas.length) && /^(cr|pc)/.test(cid)) delete x.clips[cid];
  await guardarArreglo();
  const hechas = `Rellenadas desde «${nombreBase}»: ${partes.map((i) => `«${x.partes[i].nombre}»`).join(", ")}.`;
  return hechas + (partes.length < candidatas.length ? ` ${candidatas.length - partes.length} con cosas hechas a mano, sin tocar.` : "");
}
// Sin «hacer»: si se rellenó la escena abierta, se vuelve a abrir en vez de guardar lo que había en pantalla.
async function alRellenar(base, solo) {
  document.body.style.cursor = "progress";
  try {
    const id = escena && escena.id, aviso_ = await rellenar(base, solo);
    const i = arreglo.partes.findIndex((p) => p.escena === id);
    if (i >= 0) await abrirEscena(i, false, true);
    pintar(); nota(aviso_);
  } catch (e) { nota(e.message); }
  finally { document.body.style.cursor = ""; }
}
async function traerBajo(de) {
  const st = estadoDe(de), suyo = st && (st.inst || []).find((t) => tipoMotor(t.pista) === "bajo"), mio = S.inst.find((t) => tipoMotor(t.pista) === "bajo");
  if (!suyo || !mio) throw new Error("La base anterior no tiene bajo en el taller.");
  Object.assign(mio, JSON.parse(JSON.stringify(suyo)), {uid: mio.uid});
  delete mio.receta; delete mio.recetaDe; delete mio.previo;
  delete S.editadas[mio.uid]; delete S.firmas[mio.uid];
  if (!mio.fijo) await generarPista(mio, false);
}
function tarjetaTramo() {
  const t = tramoDe(escena.parte);
  if (!t) return el("section", {className: "pista"});
  const nombre = (i) => arreglo.partes[i].nombre, soyBase = t.base === escena.parte, antes = tramosTema()[t.n - 2];
  return el("section", {className: "pista"}, [
    el("p", {textContent: `Tramo ${t.n}: ${t.partes.map((i) => (i === t.base ? "★" : "") + nombre(i)).join(" → ")}`}),
    S.criada && !soyBase ? el("p", {className: "mut", textContent: `Rellenada desde «${S.criada.base}». Puedes tocarla como cualquier escena; lo que cambies queda protegido.`}) : null,
    el("div", {className: "fila"}, [
      soyBase ? boton(`Rellenar tramo ${t.n}`, () => alRellenar(t.base), {className: "p", disabled: t.partes.length < 2, title: "Crea las demás partes del tramo desde esta escena. Lo hecho a mano no se toca"})
        : boton(`Ir a la base «${nombre(t.base)}»`, () => abrirEscena(t.base).catch((e) => nota(e.message))),
      S.criada && !soyBase ? boton((arreglo.partes[escena.parte].cria || {}).candado ? "🔒 Fija" : "🔓 Libre", () => cambiarTema((x) => { const p = x.partes[escena.parte]; p.cria = Object.assign({}, p.cria, {candado: !(p.cria || {}).candado}); }),
        {title: "Con candado, «Rellenar tramo» no la cambia"}) : null,
      S.criada && !soyBase ? boton("⟳ Otra versión", () => alRellenar(t.base, escena.parte), {title: "Vuelve a derivar solo esta parte. Si la cambiaste a mano, no la toca"}) : null,
      soyBase && antes && estadoDe(antes.base) ? boton(`Traer el bajo de «${nombre(antes.base)}»`, () => hacer(() => traerBajo(antes.base))) : null]),
    soyBase ? panelRelleno(t) : null]);
}

// ---- Vista de escenas del tema: las partes en fila y lo global (entrada, energía, armonía, viaje, fills) ----
const PROGS = () => (((E.opciones || {}).pads || {}).progresion || []);
const VIAJES = [["0 2 3 4", "Viaje i → iii → iv → v"], ["0 3 4 0", "Viaje i → iv → v → i"], ["0 5 3 4", "Viaje i → vi → iv → v"], ["0 1 0 6", "Viaje i → ♭II → i → ♭VII"]];
const GIROS = [["", "Sin giro"], ["bII", "Giro ♭II"], ["bVI_bII", "Giro ♭VI→♭II"], ["bVII_bII", "Giro ♭VII→♭II"], ["tritono", "Giro tritono"]];
// Cada cambio de la vista: sobre el tema fresco, y se guarda entero (son cambios de estructura).
async function cambiarTema(fn) {
  try {
    await guardarPendiente();
    for (let vez = 0; ; vez++) {
      await preparar(true);
      if (fn(arreglo) === false) return;
      try { await guardarArreglo(); break; } catch (e) { if (!e.choque || vez > 2) throw e; }   // se aplica sobre lo último
    }
    if (escena) { const i = arreglo.partes.findIndex((p) => p.escena === escena.id); if (i >= 0) Object.assign(escena, {parte: i, desde: Partes.inicio(arreglo, i), largo: arreglo.partes[i].compases}); }
    pintar();
  } catch (e) { nota(e.message); }
}
// La armonía de la parte de la escena (su bloque, o la del tema): con ella se genera (pura: tónica y escala)
// y en la línea cada clip sigue lo que esa parte tenga (viaje, tono, progresión).
function armoniaEscena() {
  if (!arreglo) return undefined;
  const i = escena ? escena.parte : -1;
  const b = (i >= 0 && bloqueDe(arreglo, i)) || (typeof Partes.bloqueBase === "function" ? Partes.bloqueBase(arreglo) : null);
  const tema = arreglo.tema || {};
  const x = b || (tema.tonica ? {tonica: tema.tonica, escala: tema.escala || "frigio"} : null);
  return x ? Object.assign({}, x, {desde: 0}) : undefined;
}
// Lo del Taller se compone siempre en la tónica (sin esto el servidor, con «El pad guía», lo hacía sobre los acordes
// y al cambiar la armonía en la línea saltaba de octava). El bajo se queda ahí; las secuencias siguen los acordes al
// sonar, por el camino más corto (`cerca`), y así suenan igual aquí y en la línea sin volver a abrir la escena.
function armoniaPara(t) {
  const x = armoniaEscena();
  return x && ["bajo", "secuencia"].includes(tipoMotor(t.pista)) ? Object.assign(x, {guia: "solo"}) : x;
}
function contextoDe(t, ctx) {
  const c = ctx || contextoEscena();
  if (!c || tipoMotor(t.pista) !== "secuencia") return c;
  const {pura, ...resto} = c;
  return Object.assign(resto, {raices: [0], cerca: true});
}
// En qué compás de su bloque de armonía empieza la escena (así el clip trae los mismos acordes que su tramo).
function desdeBloque() {
  if (!arreglo || !escena || escena.parte < 0) return 0;
  const b = bloqueDe(arreglo, escena.parte);
  return b ? Math.max(0, Partes.inicio(arreglo, escena.parte) - b.desde) : 0;
}
function contextoEscena() {
  const b = armoniaEscena();
  return b && b.tonica ? {tonica: b.tonica, escala: b.escala || "frigio", tono: b.tono || 0, raices: [0], pura: true} : null;
}
function ajustarContexto(ctx, compases) {
  const r = (ctx.raices && ctx.raices.length) ? ctx.raices : [0];
  return Object.assign({}, ctx, {raices: Array.from({length: Math.max(1, compases)}, (_, k) => r[k % r.length])});
}
function bloqueDe(a, i) {
  const c0 = Partes.inicio(a, i);
  return (a.armonia || []).find((b) => b.desde <= c0 && b.desde + b.compases > c0) || null;
}
function ponerArmonia(a, i, cambios) {
  const c0 = Partes.inicio(a, i), L = a.partes[i].compases, previo = bloqueDe(a, i) || Partes.bloqueBase(a);
  Partes.reemplazarArmonia(a, c0, c0 + L, [Object.assign({}, previo, {desde: c0, compases: L, propia: true}, cambios)]);
  Partes.ajustarArmonia(a);
  Partes.soltarAcordes(a, c0, c0 + L);
}
// Combinaciones seguras (combinaciones.js): escala y acordes que calzan, por carácter; el bajo se mueve con los sintes.
const progresionesDe = (b) => { const s = Combinaciones.separar((b || arreglo.tema).escala, PROGS()), t = (x) => x.replace(/_/g, "–");
  return [...s.firmes.map((x) => [x, t(x)]), ...s.tensas.map((x) => [x, `${t(x)} · tensa`])]; };
async function cambiarArmonia(cambios) {
  await cambiarTema((x) => ponerArmonia(x, escena.parte, cambios));
  if (sonando) await escuchar();
}
function tarjetaArmonia() {
  const b = bloqueDe(arreglo, escena.parte) || Partes.bloqueBase(arreglo), puesta = Combinaciones.puesta(b), c = Combinaciones.de(puesta);
  const escala = b.escala.replace(/_/g, " "), viaje = b.modo === "viaje";
  return el("section", {className: "pista"}, [el("details", {open: !!S.abreArmonia, ontoggle: (ev) => { S.abreArmonia = ev.target.open; }}, [
    el("summary", {}, [el("b", {textContent: "Armonía de la escena"}), el("span", {className: "mut", textContent: ` · ${b.tonica} ${escala} · ${c ? c.nombre : viaje ? "viaje" : b.progresion.replace(/_/g, "–")}`})]),
    el("div", {className: "ctls"}, [
      el("div", {className: "ctl"}, [el("span", {textContent: "Combinación segura"}), Combinaciones.menu(puesta, (x) => cambiarArmonia(Combinaciones.bloque(x)), "Combinación segura de la escena")]),
      el("label", {className: "ctl"}, [el("span", {textContent: "Bajo y sintes en armonía"}), selector(b.junto ? "si" : "no", [["si", "Prendido"], ["no", "Apagado"]],
        (v) => cambiarArmonia({junto: v === "si"}), "Bajo y sintes en armonía")])]),
    el("span", {className: "mut", textContent: c ? `${c.nombre}: ${c.texto}. Cambia la escala y los acordes de esta parte, no la tónica.`
      : "Si los sintes siguen los acordes, el bajo también; y si una nota generada del bajo choca con ellos, va a la raíz o a la quinta."})])]);
}
function vistaTema() {
  const a = arreglo, n = a.partes.length;
  const cols = `96px ${a.partes.map((p) => `minmax(132px, ${p.compases}fr)`).join(" ")}`;
  const fila = (rotulo, celdas) => [el("div", {className: "vt-rot", textContent: rotulo}), ...celdas];
  const celdas = [];
  // Escenas
  celdas.push(...fila("Escenas", a.partes.map((p, i) => el("div", {className: "vt-escena" + (p.escena ? " taller" : "") + (escena && escena.parte === i ? " abierta" : "")}, [
    el("button", {type: "button", className: "vt-abrir", onclick: () => { vista = "taller"; abrirEscena(i).catch((e) => nota(e.message)); }, title: "Abrir en el taller"}, [
      el("b", {textContent: p.nombre || `Parte ${i + 1}`}), el("span", {textContent: `${p.compases} comp. · E${Math.round((p.energia ?? 0.5) * 100)}${p.escena ? " · taller" : ""}`})]),
    el("div", {className: "vt-mover"}, [boton("←", () => cambiarTema((x) => Partes.moverParte(x, i, -1)), {disabled: i === 0, ariaLabel: `Mover ${p.nombre} antes`}),
      boton("→", () => cambiarTema((x) => Partes.moverParte(x, i, 1)), {disabled: i === n - 1, ariaLabel: `Mover ${p.nombre} después`})])]))));
  // Tramo: cuál es, su base (★) y rellenarlo
  celdas.push(...fila("Tramo", a.partes.map((p, i) => {
    const t = tramoDe(i), st = estadoDe(i);
    const estrella = selector(String(p.punto || 0), [["0", "Sin ★"], ["1", "★1"], ["2", "★2"], ["3", "★3"]], (v) => cambiarTema((x) => {
      x.partes.forEach((q, j) => { if (j === i || (+v && q.punto === +v)) delete q.punto; });
      if (+v) x.partes[i].punto = +v;
    }), `Punto de composición de ${p.nombre}`);
    if (!t) return el("div", {className: "vt-pila"}, [estrella]);
    return el("div", {className: "vt-pila"}, [estrella,
      el("span", {className: "mut", textContent: `${i === t.base ? "★ base" : st && st.criada ? "rellenada" : st ? "a mano" : "vacía"} · tramo ${t.n}`}),
      i === t.base ? boton(`Rellenar tramo ${t.n}`, () => alRellenar(t.base), {disabled: !st || t.partes.length < 2, title: st ? "" : "Primero compón esta escena en el taller"}) : null]);
  })));
  // Conectar: un puente nuevo entre esta escena y la siguiente (no toca ninguna de las dos)
  celdas.push(...fila("Conectar", a.partes.map((p, i) => {
    const sig = a.partes[i + 1];
    if (p.tipo === "conector") return el("div", {className: "vt-celda mut", textContent: "⇢ Conector"});
    if (!sig || !p.escena || !sig.escena || sig.tipo === "conector") return el("div", {className: "vt-celda mut", textContent: !sig ? "—" : sig.tipo === "conector" ? "Ya conectada" : "Solo entre escenas del taller"});
    return selector("", [["", "Conectar con la siguiente…"], ...Conector.TIPOS.map(([k, t]) => [k, "⇢ " + t])],
      (v) => v && hacer(() => crearConector(i, v)), `Conectar ${p.nombre} con ${sig.nombre}`);
  })));
  // Entrada
  celdas.push(...fila("Entrada", a.partes.map((p, i) => {
    if (i === 0) return el("div", {className: "vt-celda mut", textContent: "Inicio"});
    const t = Partes.entradaDe(a, i);
    return selector(t ? t.receta : "", [["", "Directa (sin transición)"], ["auto", "Auto: según la energía"], ...Partes.RECETAS],
      (v) => cambiarTema((x) => { const r = v === "auto" ? Partes.recetaAuto(x.partes[i - 1].energia, x.partes[i].energia) : v; Partes.ponerEntrada(x, i, r); aplicarChoques(x); }), `Entrada a ${p.nombre}`);
  })));
  // Energía
  celdas.push(...fila("Energía", a.partes.map((p, i) => {
    const e = p.energia ?? 0.5;
    return el("div", {className: "vt-energia", title: "Toca a la altura que quieras", ariaLabel: `Energía ${p.nombre}: ${Math.round(e * 100)}%`,
      onclick: (ev) => { const r = ev.currentTarget.getBoundingClientRect(), v = Math.round(tope(1 - (ev.clientY - r.top) / r.height, 0, 1) * 20) / 20; cambiarTema((x) => { x.partes[i].energia = v; }); }},
      [el("div", {className: "vt-barra", style: `height:${Math.round(e * 100)}%`})]);
  })));
  // Armonía
  celdas.push(...fila("Armonía", a.partes.map((p, i) => {
    const b = bloqueDe(a, i), valor = !b || b.propia === false ? "tema" : b.modo === "viaje" ? "viaje" : b.progresion;
    return el("div", {className: "vt-pila"}, [
      selector(valor, [["tema", "La del tema"], ...(valor === "viaje" ? [["viaje", "Viaje (abajo)"]] : []), ["drone_modal", "Fija (drone)"], ...progresionesDe(b)],
        (v) => v !== "viaje" && cambiarTema((x) => ponerArmonia(x, i, v === "tema" ? {propia: false} : {modo: "progresion", progresion: v})), `Armonía de ${p.nombre}`),
      selector((b && b.giro) || "", GIROS, (v) => cambiarTema((x) => ponerArmonia(x, i, {giro: v})), `Giro de ${p.nombre}`)]);
  })));
  // Combinaciones seguras y el bajo con los sintes
  celdas.push(...fila("Combinación segura", a.partes.map((p, i) => {
    const b = bloqueDe(a, i);
    return el("div", {className: "vt-pila"}, [
      Combinaciones.menu(Combinaciones.puesta(b), (c) => cambiarTema((x) => ponerArmonia(x, i, Combinaciones.bloque(c))), `Combinación segura de ${p.nombre}`),
      selector(b && b.junto ? "si" : "no", [["si", "Bajo y sintes juntos"], ["no", "Bajo por su lado"]], (v) => cambiarTema((x) => ponerArmonia(x, i, {junto: v === "si"})), `Bajo y sintes de ${p.nombre}`)]);
  })));
  // Viaje
  celdas.push(...fila("Viaje", a.partes.map((p, i) => {
    const b = bloqueDe(a, i), activo = b && b.modo === "viaje" && b.propia !== false;
    return selector(activo ? b.viaje : "", [["", "—"], ...VIAJES], (v) => cambiarTema((x) => ponerArmonia(x, i, v ? {modo: "viaje", viaje: v, forma: (b && b.forma) || "quintas"} : {modo: "progresion"})), `Viaje de ${p.nombre}`);
  })));
  // Si chocan fills (el fill de la escena al final y la transición que entra a la siguiente)
  celdas.push(...fila("Si chocan fills", a.partes.map((p, i) => {
    const t = i + 1 < n ? Partes.entradaDe(a, i + 1) : null;
    if (!p.escena || !t) return el("div", {className: "vt-celda mut", textContent: !t ? "Sin transición al final" : "Solo en escenas del taller"});
    const est = (a.taller || {})[p.escena] || {};
    return selector(est.choque || "transicion", [["transicion", "Gana la transición"], ["escena", "Gana el fill de la escena"], ["ambos", "Suenan los dos"]],
      (v) => cambiarTema((x) => { x.taller[p.escena] = Object.assign({}, x.taller[p.escena], {choque: v}); if (escena && escena.id === p.escena) S.choque = v; aplicarChoques(x); }), `Si chocan fills en ${p.nombre}`);
  })));
  return el("section", {className: "pista"}, [
    el("p", {className: "mut", textContent: `Toca una escena para abrirla en el taller. Las filas de abajo son de todo el tema: no tocan las notas de las escenas. ${Partes.total(a)} compases.`}),
    el("div", {className: "vt", style: `grid-template-columns:${cols}`}, celdas)]);
}
// «Gana el fill de la escena»: la transición que viene no trae batería (y al revés).
function aplicarChoques(a) {
  a.partes.forEach((p, i) => {
    const t = i + 1 < a.partes.length ? Partes.entradaDe(a, i + 1) : null, est = p.escena && (a.taller || {})[p.escena];
    if (t && est && ((est.beat || {}).fills || {}).cada && t.receta !== "respiro") t.bateria = Object.assign({}, t.bateria, {on: (est.choque || "transicion") !== "escena"});
  });
}

// ---- Entradas en la escena: dónde suena cada sonido y cómo entra; la regla elige qué se escucha ----
const ATAJOS = [["", "Atajo…"], ["todo", "Toda la escena"], ["mitad", "Desde la mitad"], ["cuarto", "Último cuarto"], ["primera", "Primera mitad"],
  ["alterna", "Una frase sí y una no (8)"], ["final", "Los últimos 8 compases"]];
function atajo(id, L) {
  const f = {todo: () => true, mitad: (b) => b >= L / 2, cuarto: (b) => b >= L * 3 / 4, primera: (b) => b < L / 2,
    alterna: (b) => Math.floor(b / 8) % 2 === 0, final: (b) => b >= L - 8}[id];
  return f ? [...Array(L).keys()].map((b) => (f(b) ? "1" : "0")).join("") : null;
}
let pinta = null;   // {clave, valor, fila}
window.addEventListener("pointerup", () => {
  if (!pinta) return;
  const {clave, fila} = pinta; pinta = null;
  hacer(async () => { S.entradas[clave] = [...fila.querySelectorAll(".c")].map((x) => (x.classList.contains("on") ? "1" : "0")).join(""); });
});
let arrastre = null;   // en la regla: [desde, hasta]
window.addEventListener("pointerup", () => {
  if (!arrastre) return;
  const [a, b] = arrastre; arrastre = null;
  tramoSel = a === b ? [a, largo()] : [Math.min(a, b), Math.max(a, b) + 1];
  if (tramoSel[0] === 0 && tramoSel[1] === largo()) tramoSel = null;
  hacer(async () => { sonando = false; await escuchar(); });
});
function regla(L) {
  const celdas = [...Array(L).keys()].map((b) => el("div", {className: "c" + (tramoSel && b >= tramoSel[0] && b < tramoSel[1] ? " sel" : ""), textContent: b % 4 ? "" : String(b + 1),
    onpointerdown: (ev) => { ev.preventDefault(); arrastre = [b, b]; },
    onpointerenter: () => { if (arrastre) { arrastre[1] = b; celdas.forEach((x, i) => x.classList.toggle("sel", i >= Math.min(arrastre[0], b) && i <= Math.max(arrastre[0], b))); } }}));
  celdas.forEach((x, b) => { x.dataset.b = b; x.title = `Escuchar desde el compás ${b + 1} (arrastra para un tramo)`; });
  return el("div", {className: "carril"}, [el("span", {className: "nomc", textContent: "Escuchar"}),
    boton(tramoSel ? "Toda la escena" : "—", () => { tramoSel = null; hacer(async () => { if (sonando) await escuchar(); }); }, {disabled: !tramoSel}),
    el("span"), el("div", {className: "regla", style: `--n:${L}`}, celdas)]);
}
function filaEntrada(clave, nombre, conSubida) {
  const L = largo(), t = (S.entradas[clave] || "").padEnd(L, "1");
  const fila = el("div", {className: "franja", style: `--n:${L}`});
  [...Array(L).keys()].forEach((b) => fila.append(el("div", {className: "c" + (t[b] === "1" ? " on" : "") + (b % 4 ? "" : " uno"),
    onpointerdown: (ev) => { ev.preventDefault(); const x = ev.currentTarget, v = !x.classList.contains("on"); pinta = {clave, valor: v, fila}; x.classList.toggle("on", v); },
    onpointerenter: (ev) => { if (pinta && pinta.fila === fila) ev.currentTarget.classList.toggle("on", pinta.valor); }})));
  const tipos = ENTRADAS.filter(([k]) => conSubida || k !== "subida");
  return el("div", {className: "carril"}, [el("span", {className: "nomc", textContent: nombre}),
    selector(S.tipos[clave] || "directo", tipos, (v) => hacer(async () => { S.tipos[clave] = v; }), `Cómo entra ${nombre}`),
    selector("", ATAJOS, (v) => v && hacer(async () => { S.entradas[clave] = atajo(v, L); }), `Atajo ${nombre}`), fila]);
}
function tarjetaEntradas() {
  const L = largo(), filas = [regla(L)];
  for (const d of ["c", "m"]) for (const [nombre, n] of APARATOS[d][1]) if (!S.beat.off[d].includes(n)) filas.push(filaEntrada(`${d}:${n}`, `${d === "c" ? "Circuit" : "MC"} · ${nombre.replace(/^Drum \d · /, "")}`, true));
  for (const t of S.inst) filas.push(filaEntrada(t.uid, nombreInst(t), false));
  return el("section", {className: "pista"}, [el("details", {open: S.abreEntradas !== false, ontoggle: (ev) => { S.abreEntradas = ev.target.open; }}, [
    el("summary", {textContent: `Entradas en la escena · ${L} compases`}),
    el("p", {className: "mut", textContent: "Arrastra en la franja de cada sonido para marcar dónde suena. En la regla: toca un compás para escuchar desde ahí, o arrastra para hacer loop de un tramo."}),
    el("div", {className: "carriles"}, filas)])]);
}

// ---- Tocado: tocar un instrumento en la MicroFreak mientras suena la escena ----
// Las teclas suenan al instante en el Raspberry con el estilo y la seed del instrumento, en la escala y el
// acorde de la parte que suena (goa/tocado_estudio.py). «Grabar» guarda tus golpes desde el inicio del loop;
// el clip sale de esos golpes con el estilo, la seed y la cuantización elegidos: todo eso se cambia después
// sin volver a tocar (los golpes originales quedan guardados).
const CUANTIZA = [["estricta", "Estricta (a la grilla)"], ["suave", "Suave (a mitad de camino)"], ["swing", "Swing"], ["libre", "Libre (como lo tocaste)"]];
let tocadoVivo = null, sondeo = null;   // uid del instrumento que escuchan las teclas; el sondeo de la toma
const estilosTocado = () => estilosDe({pista: "sec0", estilo: "rolling"}).filter(([e]) => !["roll", "biblioteca", "psygoa", "goapsy", "acidotd3", "flauta"].includes(e));
function cfgTocado(t) {
  const k = t.tocado;
  return {activo: true, pista: t.pista, estilo: k.estilo, seed: k.seed, modo: k.modo, octava: t.octava + (k.octava || 0)};
}
async function vivoTocado(t, on) {
  const r = await api("/api/estudio/tocado", {accion: "config", cfg: on ? cfgTocado(t) : {activo: false}});
  tocadoVivo = on ? t.uid : null;
  return r;
}
async function alternarTocado(t) {
  if (t.tocado) {
    if (tocadoVivo === t.uid) await vivoTocado(t, false);
    delete t.tocado;
    return generarPista(t, false);
  }
  recordar(t);
  const estilo = estilosTocado().some(([e]) => e === t.estilo) ? t.estilo : "rolling";
  t.tocado = {modo: "una", estilo, seed: seedAlAzar(), octava: 0, cuantizar: "estricta", golpes: [], largo: 0, grabar: escena ? escena.largo : 8, toma: "libre"};
  t.notas = [];
  await vivoTocado(t, true);
  nota("Toca en la MicroFreak: suena al instante con el estilo elegido, en la escala de la escena. Con ▶ Escuchar suenas encima de la escena; «● Grabar» guarda lo que toques.");
}
async function clipTocado(t, nueva) {
  const k = t.tocado;
  if (nueva) { recordar(t); k.seed = seedAlAzar(); }
  if (tocadoVivo === t.uid) await vivoTocado(t, true);   // las teclas también con lo nuevo
  if (!k.golpes.length) { t.notas = []; t.seed = k.seed; return; }
  const r = await api("/api/estudio/tocado/clip", {cfg: cfgTocado(t), golpes: k.golpes, largo: k.largo, cuantizar: k.cuantizar,
    compases: escena ? escena.largo : 8, armonia: armoniaEscena()});
  t.notas = segunReceta(t, r.notas); t.contexto = r.contexto; t.seed = k.seed; t.compases = escena ? escena.largo : 8;
}
async function grabarTocado(t) {
  if (tocadoVivo !== t.uid) await vivoTocado(t, true);
  if (!sonando) await escuchar();
  const r = await api("/api/estudio/tocado", {accion: "grabar", pasos: (t.tocado.grabar || 8) * 16});
  t.tocado.toma = r.estado;
  clearInterval(sondeo);
  sondeo = setInterval(async () => {
    try {
      const e = await api("/api/estudio/tocado", {accion: "estado"});
      if (!t.tocado) { clearInterval(sondeo); return; }
      const antes = t.tocado.toma;
      t.tocado.toma = e.estado; t.tocado.progreso = e.largo ? e.transcurrido / e.largo : 0; t.tocado.tocadas = e.tocadas || 0;
      if (e.estado === "lista") {
        clearInterval(sondeo); sondeo = null;
        t.tocado.golpes = e.golpes; t.tocado.largo = e.largo; t.tocado.toma = "libre";
        await api("/api/estudio/tocado", {accion: "cancelar"});
        hacer(async () => { await clipTocado(t, false); nota(`Grabado: ${e.golpes.length} golpes en ${Math.round(e.largo / 96)} compases.`); });
      } else if (e.estado !== antes || e.estado === "grabando") {
        const s = document.querySelector(`[data-toma="${t.uid}"]`);
        if (s) s.textContent = textoToma(t);
      }
    } catch (_e) { /* el próximo sondeo vuelve a intentar */ }
  }, 300);
}
function textoToma(t) {
  const k = t.tocado;
  if (k.toma === "armado") return "Armado: empieza en el inicio del loop…";
  if (k.toma === "grabando") return `● Grabando ${Math.round((k.progreso || 0) * 100)} % · ${k.tocadas || 0} golpes`;
  return k.golpes.length ? `${k.golpes.length} golpes grabados (${Math.round(k.largo / 96)} compases).` : "Sin grabar todavía.";
}
function panelTocado(t) {
  const k = t.tocado, vivo = tocadoVivo === t.uid, g = (c) => hacer(async () => { c(); await generarPista(t, false); });
  return el("div", {className: "fila tocado"}, [
    el("span", {className: "rot", textContent: "🎹 Tocado"}),
    boton(vivo ? "Teclas: en vivo" : "Teclas: apagadas", () => hacer(() => vivoTocado(t, !vivo)), {className: vivo ? "sel" : "", title: "Las teclas de la MicroFreak tocan este instrumento"}),
    el("label", {className: "ctl"}, [el("span", {textContent: "Modo"}), selector(k.modo, [["una", "Una tecla (tu ritmo, notas del estilo)"], ["contorno", "Contorno (la tecla sube y baja)"]], (v) => g(() => { k.modo = v; }), "Modo del tocado")]),
    el("label", {className: "ctl"}, [el("span", {textContent: "Estilo"}), selector(k.estilo, estilosTocado(), (v) => g(() => { k.estilo = v; }), "Estilo del tocado")]),
    boton("⟳ Otra variante", () => hacer(() => generarPista(t, true)), {title: "Otra seed: otras notas, el mismo ritmo"}),
    el("label", {className: "ctl"}, [el("span", {textContent: "Cuantizar"}), selector(k.cuantizar, CUANTIZA, (v) => g(() => { k.cuantizar = v; }), "Cuantización del tocado")]),
    el("label", {className: "ctl"}, [el("span", {textContent: "Grabar"}), selector(String(k.grabar || 8), [1, 2, 4, 8, 16, 32].filter((n) => !escena || n <= escena.largo).map((n) => [String(n), `${n} compás${n > 1 ? "es" : ""}`]),
      (v) => { k.grabar = +v; }, "Compases a grabar")]),
    k.toma === "armado" || k.toma === "grabando"
      ? boton("■ Cancelar", () => hacer(async () => { clearInterval(sondeo); sondeo = null; await api("/api/estudio/tocado", {accion: "cancelar"}); k.toma = "libre"; }))
      : boton("● Grabar", () => hacer(() => grabarTocado(t)), {className: "p", title: "Empieza en el próximo inicio del loop de la escena"}),
    (() => { const x = el("span", {className: "mut", textContent: textoToma(t)}); x.dataset.toma = t.uid; return x; })()]);
}

// ---- Conectores: una escena puente entre dos escenas (A y B) armada con lo que suena en ellas ----
// No toca A ni B: es una parte más (tipo «conector») con su estado en arreglo.taller (tipo, A, B, tramos, seed).
// Sus notas se arman cada vez que se abre, leyendo los clips de A y B en la línea (si las cambiaste, el conector
// las toma con «Rehacer»). Se borra como cualquier parte y lo de después vuelve a su lugar.
let conectado = null;   // {c, m, inst: {pista: notas}, filtro, tramos} del conector abierto
const LARGO_CONECTOR = {drop: 16, halftime: 8, barrido: 8, suave: 8, corte: 2};
// Lo que suena en una escena guardada: sus clips en su parte de la línea.
function fuenteEscena(id) {
  const i = arreglo.partes.findIndex((p) => p.escena === id);
  if (i < 0) return null;
  const pre = prefijo(id), a0 = inicioDe(i) * 16, a1 = a0 + arreglo.partes[i].compases * 16;
  const f = {largo: arreglo.partes[i].compases, c: [], m: [], inst: []};
  for (const r of arreglo.regiones) {
    if (!r.clip.startsWith(pre) || r.desde < a0 || r.desde >= a1) continue;
    const cl = arreglo.clips[r.clip], k = r.clip.slice(pre.length);
    if (!cl) continue;
    if (k === "c") f.c = cl.notas; else if (k === "m") f.m = cl.notas;
    else if (!f.inst.some((x) => x.pista === r.pista)) f.inst.push({pista: r.pista, uid: k, notas: cl.notas, ctx: cl.contexto || null});
  }
  return f;
}
function armarConector() {
  // Hasta la 0.225.0 el beat del conector salía con una marca interna que cambiaba su huella: el taller creía que
  // lo habías editado a mano en la línea y no lo volvía a escribir (los cambios del break no sonaban). Una vez.
  if (S.firmasV !== 2) { S.editadas = {}; S.firmas = {}; S.firmasV = 2; }
  const k = S.conector, A = fuenteEscena(k.de), B = fuenteEscena(k.a);
  if (!A || !B) { conectado = {c: [], m: [], inst: {}, filtro: {}, tramos: {}}; S.inst = []; nota("Una de las dos escenas que conecta ya no está en el tema: puedes quitar este conector."); return; }
  // Lo de B se lleva a la tónica de A si cambian (el clip del conector queda en el contexto de A).
  const ton = (f) => (f.inst.find((x) => x.ctx) || {}).ctx;
  const ca = ton(A), cb = ton(B), PCS = {C: 0, "C#": 1, Db: 1, D: 2, "D#": 3, Eb: 3, E: 4, F: 5, "F#": 6, Gb: 6, G: 7, "G#": 8, Ab: 8, A: 9, "A#": 10, Bb: 10, B: 11};
  const dif = ca && cb && ca.tonica in PCS && cb.tonica in PCS ? ((PCS[ca.tonica] - PCS[cb.tonica] + 18) % 12) - 6 + ((ca.tono || 0) - (cb.tono || 0)) : 0;
  if (dif) for (const x of B.inst) x.notas = x.notas.map(([t, n, v, d]) => [t, Math.max(0, Math.min(127, n + dif)), v, d]);
  const destinos = {};   // pista → sinte (máquina + canal): dos pistas al mismo sinte no se pisan en el puente
  for (const p of arreglo.pistas || []) if (p.salida) destinos[p.id] = `${p.salida}:${p.canal}`;
  conectado = Conector.construir(A, B, Object.assign({}, k, {largo: escena.largo, destinos}));
  // Las voces del conector (las de A y las de B): un carril cada una en la tarjeta.
  conectado.voces = [...new Set([...A.inst.map((x) => x.pista), ...B.inst.map((x) => x.pista)])]
    .map((pista) => ({pista, a: A.inst.some((x) => x.pista === pista), b: B.inst.some((x) => x.pista === pista)}));
  S.inst = Object.keys(conectado.inst).map((pista) => {
    const de = A.inst.find((x) => x.pista === pista) || B.inst.find((x) => x.pista === pista);
    return Object.assign(nuevoInst("x-" + pista, pista), {compases: escena.largo, notas: conectado.inst[pista], contexto: (de && de.ctx) || ca || contextoEscena(), seed: "conector"});
  });
  S.beat.off = {c: [], m: []};
}
// El filtro del conector (el build que abre, lo que entra en el puente suave): curvas en el tramo de la parte.
// El valor de una curva en un pulso, como en el Estudio: lineal entre puntos; antes del primero, nada.
function valorCurva(pts, t) {
  if (!pts || !pts.length || t < pts[0][0]) return null;
  let i = 0;
  while (i + 1 < pts.length && pts[i + 1][0] <= t) i++;
  if (i + 1 >= pts.length) return pts[i][1];
  const [t0, v0] = pts[i], [t1, v1] = pts[i + 1];
  return t1 > t0 ? Math.round(v0 + (v1 - v0) * (t - t0) / (t1 - t0)) : v1;
}
// Los niveles del filtro de una voz del conector, con lo que su sinte ya tenía: «antes» (su valor justo antes del
// conector, o el Filtro elegido en A o en B; si no hay nada, 127), «despues» (con el que empieza B), «abierto»,
// «cerrado» (55 % y nunca menos de 55) y «hondo» (el fondo del barrido: 30 %, nunca menos de 30).
function nivelesFiltro(pista) {
  const p = arreglo.pistas.find((x) => x.id === pista), t = S.inst.find((x) => x.pista === pista) || nuevoInst("x", pista);
  if (!p) return null;
  const k = S.conector, a0 = escena.desde * 16, ini = a0 * 6, fin = ini + escena.largo * 96;
  const sinte = (q) => (q && q.salida ? `${q.salida}:${q.canal}` : null);
  const cc = String(ccFiltro(t).corte), mismo = arreglo.pistas.filter((x) => x.id === p.id || (sinte(x) && sinte(x) === sinte(p)));
  const ids = mismo.map((x) => x.id);
  const fuera = (q) => ((q.auto && q.auto[cc]) || []).filter((x) => x[0] < ini || x[0] >= fin);
  const filtroDe = (id) => {
    const st = (arreglo.taller || {})[id], u = st && (st.inst || []).find((x) => ids.includes(x.pista) && x.filtro != null);
    return u ? u.filtro : null;
  };
  let antes = null;
  for (const q of mismo) { const v = valorCurva(fuera(q), ini - 1); if (v != null) { antes = v; break; } }
  antes = antes ?? filtroDe(k.de) ?? filtroDe(k.a) ?? 127;
  const enB = mismo.map((q) => fuera(q).find((x) => x[0] >= fin && x[0] < fin + 6)).find(Boolean);
  const despues = enB ? enB[1] : filtroDe(k.a) ?? antes;
  return {p, cc, mismo, ini, fin, enB, antes, despues, abierto: 127,
    cerrado: Math.max(55, Math.round(Math.min(antes, despues) * 0.55)), hondo: Math.max(30, Math.round(antes * 0.3))};
}
function rampasConector() {
  // Primero se borra lo que el conector había escrito en todas sus voces (si una se quedó sin curva, o pasó a
  // «Sin filtro», no le queda nada pegado). La vuelta al valor de B (en el 1 de B) se rehace abajo si hace falta.
  const k = S.conector;
  for (const {pista} of conectado.voces || []) {
    const n = nivelesFiltro(pista);
    if (!n) continue;
    const ponia = (k.filtroPuesto || {})[pista];
    for (const q of n.mismo) if (q.auto && q.auto[n.cc]) {
      q.auto[n.cc] = q.auto[n.cc].filter((x) => (x[0] < n.ini || x[0] >= n.fin) && !(ponia && x[0] === n.fin && x[1] === ponia));
      if (!q.auto[n.cc].length) delete q.auto[n.cc];
    }
  }
  k.filtroPuesto = {};
  for (const [pista, pts] of Object.entries(conectado.filtro || {})) {
    const n = nivelesFiltro(pista), t = S.inst.find((x) => x.pista === pista);
    if (!n || !t) continue;
    const {p, cc, mismo, ini, fin, enB} = n;
    // Sin lo que el conector puso antes: lo que queda es lo de A, lo de B y lo demás del tema.
    for (const q of mismo) if (q.auto && q.auto[cc]) q.auto[cc] = q.auto[cc].filter((x) => x[0] < ini || x[0] >= fin);
    // Las otras pistas de este sinte se quedan quietas en el conector (un mismo CC en el mismo canal: si no, pelean).
    for (const q of mismo) {
      if (q === p || !(q.auto && q.auto[cc] && q.auto[cc].length)) continue;
      const v = valorCurva(q.auto[cc], ini - 1);
      if (v != null) q.auto[cc] = [...q.auto[cc], [ini, v], [fin - 1, v]].sort((x, y) => x[0] - y[0]);
    }
    p.auto = p.auto || {};
    const propios = pts.map(([tk, v]) => [ini + tk, typeof v === "number" ? v : n[v]]);
    // Y al llegar a B el filtro vuelve a como suena B (no queda abajo ni se desliza hacia lo que venga después).
    const vuelta = enB ? [] : [[fin, n.despues]];
    if (vuelta.length) k.filtroPuesto[pista] = n.despues;   // para poder sacarla si después no hace falta
    p.auto[cc] = [...(p.auto[cc] || []), ...propios, ...vuelta].sort((x, y) => x[0] - y[0]);
  }
}
// El crash en el 1 de B: un clip corto del conector al comienzo de B (se va con el conector).
function vueltaConector(a1) {
  const pre = prefijo(escena.id);
  for (const [d, pista] of [["c", circuit().id], ["m", kit().id]]) {
    const clave = pre + "vuelta-" + d, ns = ((conectado.vuelta || {})[d] || []);
    arreglo.regiones = arreglo.regiones.filter((r) => r.clip !== clave);
    if (!ns.length) { delete arreglo.clips[clave]; continue; }
    arreglo.clips[clave] = {nombre: "Crash · vuelta del conector", motor: d === "c" ? "bateria" : "kit", compases: 1, notas: ns.map((x) => x.slice())};
    arreglo.regiones.push({id: "r" + clave, pista, clip: clave, desde: a1, pasos: 16, sigue: false});
  }
}
async function crearConector(i, tipo) {
  await preparar(true);
  const A = arreglo.partes[i], B = arreglo.partes[i + 1];
  if (!A || !B) throw new Error("Para conectar hace falta una escena siguiente.");
  if (!A.escena || !B.escena) throw new Error("Conecta dos escenas del taller (las dos tienen que estar armadas aquí).");
  const L = LARGO_CONECTOR[tipo] || 8, id = nuevoId();
  // La armonía no se copia: la de A se estira y cubre el conector (un viaje sigue de corrido).
  Partes.insertarConector(arreglo, i, {nombre: `${A.nombre} ⇢ ${B.nombre}`, compases: L, tipo: "conector", energia: B.energia ?? 0.5, escena: id});
  arreglo.taller = Object.assign({}, arreglo.taller, {[id]: Object.assign(nuevoEstado(), {inst: [], compases: L,
    conector: {tipo, de: A.escena, a: B.escena, break: Math.round(L / 2), corte: tipo === "suave" ? 0 : 4, bomboBuild: false, seed: Math.floor(Math.random() * 1e6)}})});
  vista = "taller";
  await abrirEscena(i + 1, false, true);
  nota(`Conector entre «${A.nombre}» y «${B.nombre}»: ${L} compases (lo que venía después se corrió). A y B no cambiaron.`);
}
// Los fills del Estudio para el conector (remate del rise o fill del corte): se piden al compositor de beats y
// quedan guardados en el conector; se vuelven a pedir si cambia el tipo, el largo, la máquina o la seed.
async function traerFillConector() {
  const k = S.conector, tipo = k.tipo === "corte" ? k.fill : (["drop", "halftime", "barrido"].includes(k.tipo) ? k.remate : "");
  if (!tipo || !Conector.esDelEstudio(tipo)) { delete k.fillNotas; return; }
  const pasos = Math.max(2, Math.min(32, k.tipo === "corte" ? (k.largoFill || 8) : (k.largoRemate || 16)));
  const fuentes = [fuenteEscena(k.de), fuenteEscena(k.a)].filter(Boolean);
  const hay = (d) => fuentes.some((f) => (f[d] || []).length);
  const d = k.fillEn === "m" || k.fillEn === "c" ? k.fillEn : hay("c") || !hay("m") ? "c" : "m";
  const clave = `${tipo}:${pasos}:${d}:${k.seed}`;
  if (k.fillNotas && k.fillNotas.clave === clave) return;
  const filas = [{nombre: "Bombo", nota: 36, papel: "bombo"}, {nombre: "Caja", nota: 38, papel: "caja"}, {nombre: "Hat", nota: 42, papel: "hat"},
    {nombre: "Hat abierto", nota: 46, papel: "capa"}, {nombre: "Tom", nota: 45, papel: "tom"}];
  const r = await api("/api/estudio/bateria", Object.assign({modo: "fill", estilo: tipo.slice(2), pasos, cuantas: 1, crash: false, voces: ["bombo", "caja", "tom"]},
    d === "m" ? {kit: true, filas} : {}));
  const notas = ((((r.candidatas || [])[0] || {}).clip || {}).notas || []).map((x) => x.slice(0, 4));
  k.fillNotas = {clave, d, pasos, notas};
}
async function cambiarConector(cambios) {
  // Lo del break, el rise, las voces, el beat o la forma se escucha en el conector entero (en el loop de la vuelta
  // no se oirían); el silencio y lo que suena en él siguen en el loop de la vuelta si lo estabas usando.
  if (Object.keys(cambios).some((k) => !["corte", "vuelta"].includes(k))) escuchaVuelta = false;
  Object.assign(S.conector, cambios);
  await traerFillConector();
  armarConector(); pintar(); await guardarEscena();   // y vuelve a sonar (lo hace `hacer`)
}
async function largoConector(nuevo) {
  nuevo = Math.max(1, Math.min(64, Math.round(nuevo)));
  if (nuevo === escena.largo) return;
  await guardarEscena();
  const i = escena.parte, c0 = inicioDe(i), L = escena.largo;
  arreglo.regiones = arreglo.regiones.filter((r) => !r.clip.startsWith(prefijo(escena.id)));
  if (nuevo > L) Partes.insertarCompases(arreglo, c0 + L, nuevo - L); else Partes.quitarCompases(arreglo, c0 + nuevo, L - nuevo);
  arreglo.partes[i].compases = nuevo;
  Partes.ajustarArmonia(arreglo);
  escena.largo = nuevo; S.compases = nuevo; S.firmas = {}; S.editadas = {}; S.quitadas = {};
  if (S.conector.break >= nuevo) S.conector.break = Math.max(1, nuevo - 1);
  await guardarArreglo();
  armarConector(); pintar(); await guardarEscena();
}
async function quitarConector() {
  await preparar(true);
  const i = arreglo.partes.findIndex((p) => p.escena === escena.id);
  if (i < 0) return;
  const pre = prefijo(escena.id), nombre = arreglo.partes[i].nombre;
  arreglo.regiones = arreglo.regiones.filter((r) => !r.clip.startsWith(pre));
  for (const k of Object.keys(arreglo.clips)) if (k.startsWith(pre)) delete arreglo.clips[k];
  Partes.quitarParte(arreglo, i);
  const t = Object.assign({}, arreglo.taller); delete t[escena.id]; arreglo.taller = t;
  await guardarArreglo();
  if (sonando) await parar();
  escena = null; conectado = null; S = nuevoEstado(); vista = "tema";
  pintar();
  nota(`Se quitó el conector «${nombre}»: lo que venía después volvió a su lugar.`);
}
// La vuelta en loop: los últimos compases del conector y los primeros de B (con el crash), para afinar el silencio
// y lo que suena en él mientras escuchas. Cada cambio vuelve a sonar al tiro.
async function escucharVuelta() {
  const k = S.conector, B = fuenteEscena(k.a);
  if (!B) throw new Error("La escena B ya no está en el tema.");
  const est0 = await api("/api/estudio/estado");
  if (!est0.activo) E.estado = await api("/api/estudio/modo", {activo: true});
  const L = escena.largo, n = Math.min(2, L), nb = Math.min(2, B.largo), a = (L - n) * 96, ns = notasEscena();
  const delC = (xs) => xs.filter((x) => x[0] >= a).map(([t, ...r]) => [t - a, ...r]);
  const deB = (xs) => (xs || []).filter((x) => x[0] < nb * 96).map(([t, ...r]) => [t + n * 96, ...r]);
  const vu = conectado.vuelta || {c: [], m: []}, crash = (d) => (vu[d] || []).map(([t, ...r]) => [t + n * 96, ...r]);
  const junto = [{pista: kit().id, notas: [...delC(ns.m), ...deB(B.m), ...crash("m")]}];
  for (const t of S.inst) junto.push({pista: t.pista, notas: delC(ns[t.uid] || []), contexto: t.contexto || contextoEscena()});
  for (const x of B.inst) if (junto.length < 12) junto.push({pista: x.pista, notas: deB(x.notas), contexto: x.ctx || contextoEscena()});
  const desde = (escena.desde + L - n) * 16;
  await api("/api/estudio/escuchar", {pista: circuit().id, notas: [...delC(ns.c), ...deB(B.c), ...crash("c")], junto, compases: n + nb, desde, pasos: (n + nb) * 16, loop: true, solo: S.soloEscena !== false});
  sonando = true; escuchaVuelta = true; seguirCursor();
  nota(`Sonando la vuelta en loop: los últimos ${n} compases del conector y ${nb} de B. Cambia el silencio o lo que suena en él y se oye al tiro.`);
}
const nombreVoz = (pista) => (motorDe(pista) || {}).nombre || pista;
// El pincel del filtro de una voz: un lienzo con el largo del conector (compases y tramos marcados), la curva
// automática punteada y la tuya encima. Arrastra para dibujar; al soltar, el conector se rehace (y suena).
function pincelFiltro(pista) {
  const k = S.conector, L = escena.largo, N = L * 16, W = 640, H = 70;
  const voz = (k.voces = k.voces || {})[pista] = k.voces[pista] || {};
  const niv = nivelesFiltro(pista);
  let curva = Array.isArray(voz.curva) && voz.curva.length ? voz.curva.slice(0, N) : null;
  while (curva && curva.length < N) curva.push(curva[curva.length - 1] ?? null);
  const cv = el("canvas", {width: W, height: H, className: "pincel", title: "Dibuja la curva del filtro: arrastra (arriba abre, abajo cierra)"});
  cv.style.cssText = "display:block;width:100%;height:70px;border-radius:6px;touch-action:none;cursor:crosshair;background:#141226";
  const tr = (conectado || {}).tramos || {};
  const auto = () => {   // la curva automática (si no dibujaste) resuelta con los niveles de este sinte
    const pts = !Array.isArray(voz.curva) || !voz.curva.length ? ((conectado || {}).filtro || {})[pista] : null;
    if (!pts || !niv) return null;
    return pts.map(([t, v]) => [t, typeof v === "number" ? v : niv[v]]);
  };
  const dibujar = () => {
    const g = cv.getContext("2d"), x = (paso) => (paso / N) * W, y = (v) => H - 4 - (v / 127) * (H - 8);
    g.clearRect(0, 0, W, H);
    for (const [nombre, rango, col] of [["break", tr.break, "#24203d"], ["fill", tr.fill, "#3a1f2a"]]) if (rango) { g.fillStyle = col; g.fillRect(x(rango[0] * 16), 0, x((rango[1] - rango[0]) * 16), H); }
    if (k.corte) { g.fillStyle = "#0b0a14"; g.fillRect(x(N - k.corte), 0, W, H); }
    g.strokeStyle = "#2e2a4d"; g.lineWidth = 1;
    for (let b = 1; b < L; b++) { g.beginPath(); g.moveTo(x(b * 16) + 0.5, 0); g.lineTo(x(b * 16) + 0.5, H); g.stroke(); }
    const au = auto();
    if (au && au.length) {
      g.setLineDash([4, 4]); g.strokeStyle = "#8d86c9"; g.beginPath();
      au.forEach(([t, v], i) => (i ? g.lineTo(x(t / 6), y(v)) : g.moveTo(x(t / 6), y(v))));
      g.lineTo(W, y(au[au.length - 1][1])); g.stroke(); g.setLineDash([]);
    }
    if (curva) {
      g.strokeStyle = "#f3b45a"; g.lineWidth = 2; g.beginPath(); let abierto = false;
      curva.forEach((v, i) => { if (v == null) { abierto = false; return; } if (abierto) g.lineTo(x(i + 0.5), y(v)); else { g.moveTo(x(i + 0.5), y(v)); abierto = true; } });
      g.stroke();
    }
    if (!au && !curva) { g.fillStyle = "#6f6a95"; g.font = "12px system-ui"; g.fillText("Sin curva: el filtro queda como está. Dibuja aquí para moverlo.", 10, H / 2 + 4); }
  };
  let previo = null;
  const pintarEn = (ev) => {
    const r = cv.getBoundingClientRect(), paso = Math.max(0, Math.min(N - 1, Math.floor(((ev.clientX - r.left) / r.width) * N)));
    const v = Math.max(0, Math.min(127, Math.round((1 - (ev.clientY - r.top - 4) / (r.height - 8)) * 127)));
    if (!curva) { const au = auto(); curva = Array.from({length: N}, (_, i) => (au ? valorCurva(au, i * 6) ?? null : null)); }
    if (previo) {   // sin huecos aunque muevas rápido
      const [p0, v0] = previo, d = paso - p0;
      for (let i = 1; i <= Math.abs(d); i++) curva[p0 + Math.sign(d) * i] = Math.round(v0 + (v - v0) * i / Math.abs(d));
    }
    curva[paso] = v; previo = [paso, v]; dibujar();
  };
  cv.onpointerdown = (ev) => { cv.setPointerCapture(ev.pointerId); previo = null; pintarEn(ev); };
  cv.onpointermove = (ev) => { if (ev.buttons) pintarEn(ev); };
  cv.onpointerup = () => { previo = null; voz.curva = curva; delete voz.sinFiltro; hacer(() => cambiarConector({voces: k.voces})); };
  setTimeout(dibujar, 0);
  const preset = (nombre) => () => hacer(() => {
    delete voz.sinFiltro;
    if (nombre === "auto") delete voz.curva;
    else if (nombre === "sin") { delete voz.curva; voz.sinFiltro = true; }
    else voz.curva = Conector.forma(nombre, L, niv ? niv.antes : 110, niv ? niv.despues : 127, niv ? (nombre === "cierra" ? niv.hondo : niv.cerrado) : 60);
    return cambiarConector({voces: k.voces});
  });
  return el("div", {className: "pincel-fila"}, [cv, el("div", {className: "cvoz-cab"}, [
    el("span", {className: "mut", textContent: "Filtro:"}),
    boton("Auto", preset("auto"), {className: Array.isArray(voz.curva) || voz.sinFiltro ? "" : "sel", title: "La curva de la forma (punteada)"}),
    boton("Sin filtro", preset("sin"), {className: voz.sinFiltro ? "sel" : "", title: "Borra la automatización del filtro de esta voz en el conector: el filtro queda como venía de A"}),
    boton("Abre", preset("abre")), boton("Cierra", preset("cierra")), boton("Cierra y abre", preset("u")), boton("Quieto", preset("quieto"))])]);
}
function tarjetaConector() {
  const k = S.conector, L = escena.largo, tr = (conectado || {}).tramos || {};
  k.voces = k.voces || {}; k.beat = k.beat || {}; k.vuelta = k.vuelta || {};
  const nombreDe = (id) => ((arreglo.partes.find((p) => p.escena === id) || {}).nombre || "(ya no está)");
  const num = (valor, min, max, alCambiar, rotulo) => el("input", {type: "number", min, max, value: valor, ariaLabel: rotulo, style: "width:4.5em",
    onchange: (ev) => hacer(() => alCambiar(+ev.target.value))});
  const ctl = (texto, hijo) => el("label", {className: "ctl"}, [el("span", {textContent: texto}), hijo]);
  const conTramos = ["drop", "halftime", "barrido"].includes(k.tipo);
  const filas = [
    ctl("Forma", selector(k.tipo, Conector.TIPOS, (v) => hacer(() => cambiarConector({tipo: v, corte: v === "suave" ? 0 : (k.corte || 4)})), "Forma de conectar")),
    ctl("Largo (compases)", num(L, 1, 64, largoConector, "Largo del conector"))];
  if (conTramos) filas.push(
    ctl(k.tipo === "halftime" ? "Medio tiempo (compases)" : k.tipo === "barrido" ? "Antes de que entre B (compases)" : "Break (compases)",
      num(k.break ?? Math.round(L / 2), 1, Math.max(1, L - 1), (v) => cambiarConector({break: Math.max(1, Math.min(L - 1, v))}), "Compases de break")),
    ctl("Beat en el break", selector(k.beat.break || "auto", Conector.BEAT_BREAK, (v) => hacer(() => cambiarConector({beat: Object.assign({}, k.beat, {break: v})})), "Beat en el break")),
    ctl("Beat en el rise", selector(k.beat.rise || "auto", Conector.BEAT_RISE, (v) => hacer(() => cambiarConector({beat: Object.assign({}, k.beat, {rise: v})})), "Beat en el rise")),
    ctl("Remate del rise", selector(k.remate || "", [["", "Sin remate"], ...Conector.FILLS_ESTUDIO], (v) => hacer(() => cambiarConector({remate: v})), "Remate del rise")));
  if (conTramos && k.remate) filas.push(
    ctl("Largo del remate", selector(String(k.largoRemate || 16), Conector.LARGOS_FILL.map(([v, t]) => [String(v), t]), (v) => hacer(() => cambiarConector({largoRemate: +v})), "Largo del remate")));
  if (k.tipo === "corte") filas.push(
    ctl("Fill", selector(k.fill || "caja", [...Conector.FILLS, ...Conector.FILLS_ESTUDIO.map(([v, t]) => [v, "Estudio · " + t])], (v) => hacer(() => cambiarConector({fill: v})), "Tipo de fill")),
    ctl("Largo del fill", selector(String(k.largoFill || 8), Conector.LARGOS_FILL.map(([v, t]) => [String(v), t]), (v) => hacer(() => cambiarConector({largoFill: +v})), "Largo del fill")));
  const fillEstudio = (conTramos && k.remate) || (k.tipo === "corte" && Conector.esDelEstudio(k.fill));
  if (fillEstudio) filas.push(
    ctl("Fill en", selector(k.fillEn || "", [["", "Auto (donde está la caja)"], ["c", "Circuit"], ["m", "MC-101 (con toms)"]], (v) => hacer(() => cambiarConector({fillEn: v})), "Máquina del fill")));
  // Las voces: un carril cada una (qué hace en cada tramo y su filtro dibujado).
  const voz = (pista) => (k.voces[pista] = k.voces[pista] || {});
  const cambiaVoz = (pista, campo) => (v) => hacer(() => { voz(pista)[campo] = v === "" ? null : v; return cambiarConector({voces: k.voces}); });
  const carriles = ((conectado || {}).voces || []).map(({pista, a, b}) => {
    const c = voz(pista), origen = a && b ? "A y B" : a ? "solo A" : "solo B";
    const ctls = [];
    if (conTramos) ctls.push(
      ctl("En el break", selector(c.break || "auto", Conector.MODOS, cambiaVoz(pista, "break"), `${nombreVoz(pista)} en el break`)),
      ctl("En el rise", selector(c.rise || "auto", Conector.MODOS, cambiaVoz(pista, "rise"), `${nombreVoz(pista)} en el rise`)));
    if (k.tipo === "suave") {
      const comp = [["", "Auto"], ...Array.from({length: L + 1}, (_, i) => [String(i), `compás ${i + 1}`])];
      if (a) ctls.push(ctl("A sale en", selector(c.sale == null ? "" : String(c.sale), comp.map(([v, t]) => [v, v === String(L) ? "no sale" : t]), cambiaVoz(pista, "sale"), `${nombreVoz(pista)}: A sale en`)));
      if (b) ctls.push(ctl("B entra en", selector(c.entra == null ? "" : String(c.entra), comp.slice(0, L + 1), cambiaVoz(pista, "entra"), `${nombreVoz(pista)}: B entra en`)));
    }
    if (k.tipo === "corte" && a && Conector.rol(pista) !== "pad") ctls.push(ctl("En el fill", selector(c.fill || "auto", Conector.MODOS_FILL, cambiaVoz(pista, "fill"), `${nombreVoz(pista)} en el fill`)));
    return el("div", {className: "cvoz"}, [
      el("div", {className: "cvoz-cab"}, [el("b", {textContent: nombreVoz(pista)}), el("span", {className: "mut", textContent: origen}), ...ctls]),
      Conector.rol(pista) !== "bajo" ? pincelFiltro(pista) : null]);
  });
  // La vuelta: silencio (botones para ir probando mientras suena), lo que suena en él y el crash en el 1.
  const vu = k.vuelta, cambiaVuelta = (campo, num) => (v) => hacer(() => cambiarConector({vuelta: Object.assign({}, vu, {[campo]: num ? +v : v})}));
  const silencio = el("div", {className: "fila"}, [el("span", {className: "rot", textContent: "Silencio antes de B"}),
    ...Conector.CORTES.map(([v, t]) => boton(t, () => hacer(() => cambiarConector({corte: v})), {className: (k.corte || 0) === v ? "sel" : ""}))]);
  const voces = ((conectado || {}).voces || []).filter((x) => Conector.rol(x.pista) === "melodia").map((x) => [x.pista, nombreVoz(x.pista)]);
  const vuelta = [ctl("En el silencio", selector(vu.cola || "", Conector.COLAS, cambiaVuelta("cola"), "Lo que suena en el silencio"))];
  if (["remate", "eco", "sostiene"].includes(vu.cola) && voces.length) vuelta.push(ctl("Voz", selector(vu.voz || "", [["", "La primera secuencia"], ...voces], cambiaVuelta("voz"), "Voz de la cola")));
  if (vu.cola === "eco") vuelta.push(ctl("Eco cada", selector(String(vu.eco || 18), Conector.ECOS.map(([v, t]) => [String(v), t]), cambiaVuelta("eco", true), "Tiempo del eco")));
  if (vu.cola === "reversa") vuelta.push(
    ctl("Máquina", selector(vu.de || "m", [["m", "MC-101"], ["c", "Circuit"]], cambiaVuelta("de"), "Máquina del sample en reversa")),
    ctl("Nota del sample", num(vu.nota || (vu.de === "c" ? 65 : 60), 0, 127, cambiaVuelta("nota", true), "Nota del sample en reversa")));
  vuelta.push(ctl("En el 1 de B", selector(vu.crash || "", Conector.CRASH, cambiaVuelta("crash"), "Crash en el 1 de B")));
  const avisoCola = vu.cola === "remate" && (k.corte || 0) < 4 ? "El remate necesita silencio: elige 1 tiempo o más." : vu.cola === "reversa" ? "Yantra solo dispara la nota: carga en esa máquina un crash al revés (en la MC-101 en FX 1 = nota 60, o en el Drum 4 de la Circuit). Empieza al comenzar el silencio y termina en el 1." : "";
  const resumen = {
    drop: `Break de ${tr.break ? tr.break[1] : k.break} compases, rise de ${L - (tr.break ? tr.break[1] : k.break)} y drop: entra «${nombreDe(k.a)}».`,
    halftime: `El beat y las voces bajan a medio tiempo; el rise vuelve a tiempo completo hacia «${nombreDe(k.a)}».`,
    barrido: `«${nombreDe(k.de)}» sigue y se va cerrando mientras el beat de «${nombreDe(k.a)}» ya entra.`,
    suave: `Las voces de «${nombreDe(k.de)}» salen y las de «${nombreDe(k.a)}» entran: elige cuándo en cada voz.`,
    corte: `«${nombreDe(k.de)}» sigue y remata con un fill; «${nombreDe(k.a)}» entra de golpe.`}[k.tipo] || "";
  return el("section", {className: "pista"}, [
    el("h2", {textContent: `⇢ Conector: ${nombreDe(k.de)} → ${nombreDe(k.a)}`}),
    el("p", {className: "mut", textContent: resumen}),
    el("div", {className: "controles"}, filas),
    el("h3", {textContent: "Voces"}),
    carriles.length ? el("div", {className: "cvoces"}, carriles) : el("p", {className: "mut", textContent: "A y B no tienen secuencias, bajo ni pad: solo suena el beat."}),
    el("h3", {textContent: "La vuelta"}),
    escuchaVuelta && sonando ? el("p", {className: "mut", textContent: "Sonando solo la vuelta en loop (los últimos 2 compases y el drop): el break no entra en este loop."}) : null,
    silencio,
    el("div", {className: "controles"}, vuelta),
    avisoCola ? el("p", {className: "mut", textContent: avisoCola}) : null,
    el("div", {className: "fila"}, [
      escuchaVuelta && sonando
        ? boton("▶ Escuchar todo el conector", () => escuchar().then(pintar).catch((e) => nota(e.message)), {className: "sel", title: "Ahora suena solo la vuelta (el final del conector y el comienzo de B): vuelve al conector entero"})
        : boton("▶ Escuchar la vuelta", () => escucharVuelta().then(pintar).catch((e) => nota(e.message)), {className: "p", title: "En loop: el final del conector y el comienzo de B, con el crash"}),
      boton("⟳ Otra versión", () => hacer(() => cambiarConector({seed: (k.seed || 0) + 1}))),
      boton("Rehacer con lo que hay en A y B", () => hacer(() => cambiarConector({})), {title: "Si cambiaste A o B (aquí o en la línea), el conector lo toma"}),
      boton("Quitar conector", () => hacer(quitarConector), {title: "Saca esta parte; A, B y lo que venía después quedan como estaban"})]),
    el("p", {className: "mut", textContent: "En la línea es una parte más: la puedes editar ahí como cualquier escena."})]);
}

// ---- Escenas: cada una es una parte de la línea de tiempo ----
const inicioDe = (i) => arreglo.partes.slice(0, i).reduce((s, p) => s + p.compases, 0);
const nuevoId = () => "e" + Date.now().toString(36).slice(-6);
const prefijo = (id) => `tl-${id}-`;
const pistasTaller = () => [circuit().id, kit().id, ...S.inst.map((t) => t.pista)];
const orden = (a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2] || a[3] - b[3];
// Huella de un clip: si en la línea cambian sus notas, el taller lo nota y no lo pisa.
function firma(ns) {
  let h = 2166136261;
  for (const x of ns) for (let i = 0; i < 4; i++) h = Math.imul(h ^ ((x[i] | 0) & 0xffff), 16777619);   // tiempo, nota, fuerza y largo
  return (h >>> 0).toString(36) + ":" + ns.length;
}
const vacia = (r) => !!(r.clip && arreglo.clips[r.clip] && !arreglo.clips[r.clip].notas.length);
// Clips de otras cosas en las pistas del taller dentro de la parte: el taller los reemplazaría.
function ajenas(i, id) {
  const a = inicioDe(i) * 16, b = a + arreglo.partes[i].compases * 16, mias = pistasTaller();
  // El crash de vuelta de un conector cae en el 1 de la escena siguiente: es del conector, no le estorba.
  const conectores = Object.entries(arreglo.taller || {}).filter(([, st]) => st && st.conector).map(([k]) => prefijo(k));
  return arreglo.regiones.filter((r) => mias.includes(r.pista) && !r.clip.startsWith(prefijo(id || "-")) && !conectores.some((c) => r.clip.startsWith(c)) && !vacia(r) && r.desde < b && r.desde + r.pasos > a);
}
// Patch y filtro de un instrumento en un tramo [a0, a1) en pasos: al comienzo (el filtro se mantiene hasta el final).
// Lo que dibujaste en la línea (una curva, otro patch) no se pisa: solo se escribe si el ajuste se movió aquí, o si ahí
// sigue lo que el Taller puso la última vez (`t.puesto`).
function sonidoEnTramo(t, a0, a1, id, forzar) {
  const p = arreglo.pistas.find((x) => x.id === t.pista);
  if (!p) return;
  const antes = t.puesto && t.puesto.en === id ? t.puesto : {}, puesto = {en: id}, ajenos = [];
  const manda = (clave, quiero, hay, igualA) => {
    puesto[clave] = quiero;
    if (forzar || igualA(quiero)) return true;
    const movido = clave in antes && antes[clave] !== quiero;
    return movido || (clave in antes ? igualA(antes[clave]) : !hay);
  };
  const ahi = (p.patches || []).filter((x) => x[0] >= a0 && x[0] < a1);
  if (manda("patch", t.patch || 0, ahi.length, (v) => (v ? ahi.length === 1 && ahi[0][1] === v : !ahi.length))) {
    p.patches = (p.patches || []).filter((x) => x[0] < a0 || x[0] >= a1);
    if (t.patch) p.patches.push([a0, t.patch, ""]);
    p.patches.sort((x, y) => x[0] - y[0]);
  } else ajenos.push("patch");
  const cc = ccFiltro(t);
  p.auto = p.auto || {};
  for (const [n, v] of [[cc.corte, t.filtro], [cc.reso, t.reso]]) {
    const hay = (p.auto[n] || []).filter((x) => x[0] >= a0 * 6 && x[0] < a1 * 6), clave = n === cc.corte ? "filtro" : "reso";
    if (!manda(clave, v ?? null, hay.length, (w) => (w == null ? !hay.length : hay.length > 0 && hay.every((x) => x[1] === w)))) { ajenos.push(clave === "filtro" ? "filtro" : "resonancia"); continue; }
    const pts = (p.auto[n] || []).filter((x) => x[0] < a0 * 6 || x[0] >= a1 * 6);
    if (v != null) pts.push([a0 * 6, v], [a1 * 6 - 1, v]);
    if (pts.length) p.auto[n] = pts.sort((x, y) => x[0] - y[0]); else delete p.auto[n];
  }
  t.puesto = Object.assign(puesto, ajenos.length ? {linea: ajenos.join(" y ")} : {});
}
// Guarda la escena sobre el tema tal como está ahora en Yantra (lo que hiciste en la línea no se pierde):
// solo cambian los clips de esta escena, su estado, el mixer del beat y el patch y filtro de sus pistas en este tramo.
let cola = Promise.resolve();
function guardarEscena() {      // de a uno; si justo otra pantalla guardó, se repite sobre lo último
  const p = cola.then(async () => {
    for (let vez = 0; ; vez++) try { return await guardarEscenaYa(); } catch (e) { if (!e.choque || vez > 2) throw e; }
  });
  cola = p.catch(() => {});
  return p;
}
async function guardarEscenaYa() {
  if (!escena) return;
  const fresco = (await api("/api/estudio")).arreglo, texto = JSON.stringify(fresco), mias = new Set(pistasTaller());
  for (const p of arreglo.pistas) {
    if (!mias.has(p.id)) continue;
    const f = fresco.pistas.find((x) => x.id === p.id);
    if (f && scCambios.has(p.id)) f.sidechain = Object.assign({profundidad: 60, recuperacion: 4}, f.sidechain, scCambios.get(p.id));
    if (!f) fresco.pistas.push(JSON.parse(JSON.stringify(p)));
    else { if (p.mezcla_drum) f.mezcla_drum = p.mezcla_drum; if (p.tipo === "kit" && p.filas) f.filas = p.filas; }
  }
  const i = (fresco.partes[escena.parte] || {}).escena === escena.id ? escena.parte : fresco.partes.findIndex((p) => p.escena === escena.id);
  if (i >= 0 && fxCambios.size) fresco.partes[i].fx = Object.fromEntries(Object.entries(Object.assign({}, fresco.partes[i].fx, Object.fromEntries(fxCambios))).filter(([, v]) => v >= 0));
  marcarFreak(fresco);
  arreglo = fresco; leido = texto;
  if (i < 0) { escena = null; pintarEscenas(); throw new Error("La parte de esta escena ya no está en la línea de tiempo: elige otra arriba."); }
  Object.assign(escena, {parte: i, desde: inicioDe(i), largo: arreglo.partes[i].compases});
  const pre = prefijo(escena.id), ns = notasEscena(), nombre = arreglo.partes[i].nombre || `Escena ${i + 1}`;
  const a0 = escena.desde * 16, a1 = a0 + escena.largo * 16;
  const pistas = {c: [circuit().id, "Beat Circuit", "bateria"], m: [kit().id, "Beat MC-101", "kit"]};
  for (const t of S.inst) pistas[t.uid] = [t.pista, nombreInst(t), t.pista];
  // Un clip de esta escena que cambiaste a mano en la línea no se reescribe (hasta «Rehacer desde el taller»).
  let nuevas = false;
  const suyas = (k) => arreglo.regiones.filter((r) => r.clip === pre + k && r.desde < a1 && r.desde + r.pasos > a0);
  for (const k of Object.keys(S.rehacer || {})) { arreglo.regiones = arreglo.regiones.filter((r) => !suyas(k).includes(r)); if (!arreglo.regiones.some((r) => r.clip === pre + k)) delete arreglo.clips[pre + k]; }
  delete S.rehacer;
  for (const m of ["firmas", "editadas", "quitadas"]) for (const k of Object.keys(S[m])) if (!pistas[k]) delete S[m][k];   // instrumentos que ya no están
  for (const k of Object.keys(pistas)) {
    const cl = arreglo.clips[pre + k];
    if (cl && !S.editadas[k] && (S.firmas[k] ? firma(cl.notas) !== S.firmas[k] : cl.origen === "cria" && !intacto(cl))) { S.editadas[k] = true; nuevas = true; }
    // Estaba y ya no está: lo borraste en la línea. No se vuelve a poner solo.
    if (!S.conector && S.firmas[k] && !suyas(k).length && !S.quitadas[k]) { S.quitadas[k] = true; nuevas = true; }
    if (S.quitadas[k] && suyas(k).length) { delete S.quitadas[k]; nuevas = true; }      // la devolviste (deshacer)
    if (S.quitadas[k]) delete S.editadas[k];
  }
  // Los clips por llenar de la plantilla que caen dentro de la escena dejan su lugar.
  arreglo.regiones = arreglo.regiones.filter((r) => !(mias.has(r.pista) && vacia(r) && !r.clip.startsWith(pre) && r.desde >= a0 && r.desde + r.pasos <= a1));
  arreglo.regiones = arreglo.regiones.filter((r) => {
    if (!r.clip.startsWith(pre) || r.desde < a0 || r.desde >= a1) return true;   // otra parte (o una copia): no se toca
    const k = r.clip.slice(pre.length);
    // Su región se queda como la dejaste en la línea (recorte, silencios, transposición); solo cambian las notas del clip.
    return !!(pistas[k] && (S.editadas[k] || !S.conector && (ns[k] || []).length && r.pista === pistas[k][0]));
  });
  const modula = (k) => { const m = (S.inst.find((t) => t.uid === k) || {}).modula; return m && m.filas.length ? JSON.parse(JSON.stringify(m)) : null; };
  const freak = (k) => freakDe(S.inst.find((t) => t.uid === k));
  for (const [k, [pista, titulo, motor]] of Object.entries(pistas)) {
    if (S.editadas[k] && arreglo.clips[pre + k]) {      // las notas son de la línea; la modulación sigue siendo del Taller
      const c = arreglo.clips[pre + k], m = modula(k);
      if (m) c.modula = m; else delete c.modula;
      if (freak(k)) c.freak = freak(k); else delete c.freak;
    }
    if (S.editadas[k] || S.quitadas[k]) continue;
    if (!(ns[k] || []).length || !arreglo.pistas.some((p) => p.id === pista)) { delete S.firmas[k]; continue; }
    const notas = ns[k].slice().sort(orden);
    const inst = S.inst.find((t) => t.uid === k), tonal = motor !== "bateria" && motor !== "kit";
    // Con su contexto (la tónica y escala en que se generó) y «sigue»: en la línea toma la armonía de su parte
    // (viaje, tono, progresión), como cualquier clip del Estudio. El beat no tiene altura: no sigue nada.
    const ctx = tonal ? ((inst && inst.contexto) || contextoEscena()) : null;
    const antes = arreglo.clips[pre + k], intacta = antes && antes.origen === "cria" && antes.seed === Criar.firma(notas);
    const nuevo = Object.assign({nombre: `${titulo} · ${nombre}`, motor, compases: escena.largo, notas}, ctx ? {contexto: ajustarContexto(ctx, escena.largo)} : {}, intacta ? {origen: "cria", seed: antes.seed} : {},
      antes && antes.mods ? {mods: antes.mods} : {}, antes && antes.tarjetas ? {tarjetas: antes.tarjetas} : {}, modula(k) ? {modula: modula(k)} : {}, freak(k) ? {freak: freak(k)} : {});
    if (!antes || !["nombre", "motor", "compases", "notas", "contexto", "modula", "freak"].every((c) => igual(antes[c] ?? null, nuevo[c] ?? null))) arreglo.clips[pre + k] = nuevo;
    if (!suyas(k).length) {      // nueva: ocupa la parte, menos donde ya hay algo tuyo en esa pista
      let huecos = [[a0, a1]];
      for (const r of arreglo.regiones.filter((r) => r.pista === pista && !vacia(r))) huecos = huecos.flatMap(([x, y]) => (r.desde >= y || r.desde + r.pasos <= x ? [[x, y]] : [[x, r.desde], [r.desde + r.pasos, y]].filter(([p, q]) => q > p)));
      huecos.forEach(([x, y], n) => arreglo.regiones.push({id: "r" + pre + k + (n || ""), pista, clip: pre + k, desde: x, pasos: y - x, recorte: x - a0, sigue: tonal}));
    }
    S.firmas[k] = firma(notas);
  }
  const usados = new Set(arreglo.regiones.map((r) => r.clip));
  for (const k of Object.keys(arreglo.clips)) if (k.startsWith(pre) && !usados.has(k)) delete arreglo.clips[k];
  const enLinea = () => S.inst.map((t) => (t.puesto || {}).linea || "").join("|"), linea0 = enLinea();
  for (const t of S.inst) sonidoEnTramo(t, a0, a1, escena.id, !!S.conector);
  if (S.conector && conectado) { rampasConector(); vueltaConector(a1); }
  arreglo.partes[i].escena = escena.id;
  arreglo.taller = Object.assign({}, arreglo.taller, {[escena.id]: estadoGuardable(), _favs: favs});
  await guardarArreglo();
  scCambios.clear(); freakPista = null;
  fxCambios.clear();
  try { localStorage.setItem("taller:escena", escena.id); } catch (e) { /* sin memoria del navegador */ }
  if (!nuevas && enLinea() !== linea0) pintar();
  if (nuevas) { pintar(); nota("Esta escena tiene cambios hechos en la línea de tiempo: se respetan (mira el aviso en cada instrumento)."); }
}
async function abrirEscena(i, reemplazar, yaFresco) {
  if (!yaFresco) { await guardarPendiente(); await preparar(true); }   // siempre sobre el tema como está ahora (por si cambió en la línea)
  const parte = arreglo.partes[i];
  if (!parte) return;
  // Una parte duplicada en la línea trae la misma escena: al abrirla aquí pasa a ser una escena propia (copia).
  const copia = parte.escena && arreglo.partes.some((p, k) => k < i && p.escena === parte.escena) ? parte.escena : null;
  const id = copia ? nuevoId() : parte.escena || nuevoId();
  if (copia) Partes.separarEscena(arreglo, i, copia, id);
  // Solo pregunta la primera vez: en una escena que ya es del Taller, lo que agregaste en la línea convive con ella.
  const choca = (arreglo.taller || {})[parte.escena] ? [] : ajenas(i, parte.escena);
  if (choca.length && !reemplazar) {
    escena = null; pintarEscenas();
    $("pistas").replaceChildren(el("section", {className: "pista"}, [
      el("p", {textContent: `«${parte.nombre || "Parte " + (i + 1)}» ya tiene ${choca.length} clip${choca.length > 1 ? "s" : ""} en las pistas del taller (beat, bajo o sinte). Si la abres aquí, el taller los reemplaza; las demás pistas no se tocan.`}),
      el("div", {className: "fila"}, [boton("Abrir y reemplazar esos clips", () => abrirEscena(i, true).catch((e) => nota(e.message)), {className: "p"}),
        boton("Mejor otra parte", () => { $("escena").value = ""; nota("Elige otra parte o crea una escena nueva."); })])]));
    return;
  }
  if (choca.length) { const fuera = new Set(choca.map((r) => r.id)); arreglo.regiones = arreglo.regiones.filter((r) => !fuera.has(r.id)); }
  parte.escena = id;
  const guardado = (arreglo.taller || {})[id];
  S = Object.assign(nuevoEstado(), guardado ? JSON.parse(JSON.stringify(guardado)) : {});
  if (S.bajo || S.sinte) {   // escenas de la 0.211: bajo y sinte fijos pasan a ser instrumentos
    S.inst = [Object.assign(nuevoInst("bajo", "bajo"), S.bajo || {}), Object.assign(nuevoInst("sinte", "sec0"), S.sinte || {})];
    delete S.bajo; delete S.sinte;
  }
  S.inst = S.inst.map((t) => Object.assign(nuevoInst(t.uid, t.pista), t));
  for (const t of S.inst) {      // el sonido de la MicroFreak pudo cambiar en la línea: manda lo último
    const c = arreglo.clips[`tl-${id}-${t.uid}`];
    if (guardado && c && c.freak) t.freak = JSON.parse(JSON.stringify(c.freak)); else if (guardado && c && t.freak && !copia) t.freak = null;
  }
  escena = {id, parte: i, desde: inicioDe(i), largo: parte.compases};
  tramoSel = null; S.vista = -1; pasos = []; mirando = null;
  await guardarArreglo();   // la parte queda marcada como escena (y sin los clips reemplazados) antes de seguir
  await preparar();   // las pistas de los instrumentos que use esta escena
  arreglo.partes[i].escena = id;
  conectado = null;
  if (S.conector) {   // un conector no se genera con seeds: se arma con lo que suena en A y B
    armarConector();
    pintar(); await guardarEscena();
    if (sonando) await escuchar();
    nota(`Conector «${parte.nombre}» · ${parte.compases} compases.`);
    return;
  }
  abriendo = true;      // rehacer lo que ya era, no componer
  try {
    if (!S.beat.fijo) await generarBeat(!S.beat.seeds);
    if ((S.beat.fills || {}).cada && !(S.beat.fills.notas || []).length) await generarFills();
    for (const t of S.inst) if (!enRelacion(t) && !t.fijo) await generarPista(t, !t.seed);
    await generarJuntas();
  } finally { abriendo = false; }
  pintar(); await guardarEscena();
  if (sonando) await escuchar();
  nota(guardado ? `Escena «${parte.nombre}» · ${parte.compases} compases.` : `«${parte.nombre}» es ahora una escena del taller · ${parte.compases} compases.`);
}
// Recorrer las partes (◀ ▶) no compone nada: una parte sin escena ofrece qué hacer con ella.
let mirando = null;
async function mirarParte(i) {
  await guardarPendiente(true); await preparar(true);
  const p = arreglo.partes[i], t = Criar.tramos(arreglo).find((x) => x.partes.includes(i));
  if (p.escena) return abrirEscena(i);
  if (sonando) await parar();
  escena = null; mirando = i; pintarEscenas(); $("escena").value = String(i);
  const base = t && t.base !== i && estadoDe(t.base) ? t.base : -1;
  $("pistas").replaceChildren(el("section", {className: "pista"}, [
    el("p", {textContent: `«${p.nombre || "Parte " + (i + 1)}» · ${p.compases} compases · todavía no es una escena del Taller.`}),
    el("div", {className: "fila"}, [
      base >= 0 ? boton(`Rellenar desde «${arreglo.partes[base].nombre}»`, async () => {
        document.body.style.cursor = "progress";
        try { const r = await rellenar(base, i); if (estadoDe(i)) await abrirEscena(i, false, true); nota(r); } catch (e) { nota(e.message); } finally { document.body.style.cursor = ""; }
      }, {className: "p", title: "Una versión de la base según la energía de esta parte"}) : null,
      boton("Componer aquí", () => abrirEscena(i).catch((e) => nota(e.message)), {className: base >= 0 ? "" : "p"})])]));
  nota(`Parte ${i + 1} de ${arreglo.partes.length}.`);
}
async function nuevaEscena(compases) {
  await preparar(true);
  const vacio = !arreglo.regiones.length;
  if (vacio) arreglo.partes = [];   // tema vacío: la escena es la primera parte
  const num = arreglo.partes.filter((p) => p.escena).length + 1;
  arreglo.partes.push({nombre: `Escena ${num}`, compases, tipo: "", energia: 0.5, escena: nuevoId()});
  await abrirEscena(arreglo.partes.length - 1, false, true);
}
function pintarEscenas() {
  const sel = $("escena"), partes = (arreglo && arreglo.partes) || [];
  sel.replaceChildren(el("option", {value: "", textContent: "Elige una parte…"}), ...partes.map((p, i) =>
    el("option", {value: String(i), textContent: `${i + 1} · ${p.nombre || "Parte"} · ${p.compases} c${p.escena ? " ●" : ""}`})));
  sel.value = escena ? String(escena.parte) : "";
}
$("ver-taller").onclick = () => { vista = "taller"; pintar(); };
$("ver-tema").onclick = () => { vista = "tema"; guardarPendiente().then(() => preparar(true)).then(pintar).catch((e) => nota(e.message)); };
$("derivar").onchange = (ev) => { const v = ev.target.value; ev.target.value = ""; if (v) hacer(() => (v.startsWith("con:") ? crearConector(escena ? escena.parte : -1, v.slice(4)) : derivar(v))); };
$("escena").onchange = (ev) => ev.target.value !== "" && abrirEscena(+ev.target.value).catch((e) => nota(e.message));
$("nueva").onclick = () => nuevaEscena(+$("largo").value).catch((e) => nota(e.message));
$("solo").onchange = (ev) => hacer(async () => { S.soloEscena = ev.target.checked; });
$("efectos").checked = localStorage.getItem("taller:efectos") === "1";
$("efectos").onchange = (ev) => hacer(async () => { localStorage.setItem("taller:efectos", ev.target.checked ? "1" : "0"); });

$("tocar").onclick = () => hacer(async () => { sonando = false; await escuchar(); });
$("deshacer").onclick = () => deshacer();
for (const [k, d] of [["antes", -1], ["despues", 1]]) $(k).onclick = () => {
  const i = (escena ? escena.parte : mirando ?? (d > 0 ? -1 : 1)) + d;
  if (arreglo && arreglo.partes[i]) mirarParte(i).catch((e) => nota(e.message)); else nota(d > 0 ? "Es la última parte." : "Es la primera parte.");
};
// Teclado: espacio escucha o para, Ctrl+Z deshace. Los botones sueltan el foco al hacer clic, para que el espacio no los repita.
document.addEventListener("keydown", (ev) => {
  const x = ev.target, escribe = /^(TEXTAREA|SELECT)$/.test(x.tagName) || (x.tagName === "INPUT" && !["checkbox", "range"].includes(x.type));
  if (escribe) return;
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "z" && !ev.shiftKey) { ev.preventDefault(); deshacer(); }
  if (ev.code === "Space" && !ev.repeat && !["BUTTON", "SUMMARY", "A"].includes(x.tagName)) { ev.preventDefault(); $(sonando ? "parar" : "tocar").click(); }
});
document.addEventListener("click", (ev) => { const x = ev.target.closest && ev.target.closest("button,summary"); if (x && ev.detail) x.blur(); });
$("parar").onclick = () => parar().catch((e) => nota(e.message));
// Al salir por un enlace (o al esconder la pestaña) lo último queda guardado; al volver, se pone al día con la línea.
document.addEventListener("click", (ev) => {
  const x = ev.target.closest && ev.target.closest("a[href^='/']");
  if (!x || x.target || ev.ctrlKey || ev.metaKey) return;
  ev.preventDefault();
  const url = x.getAttribute("href") === "/estudio" && escena ? `/estudio?parte=${escena.parte + 1}` : x.href;
  guardarPendiente(true).catch(() => {}).then(() => { location.href = url; });
}, true);
document.addEventListener("visibilitychange", async () => {
  try {
    await guardarPendiente(true);
    if (document.hidden || !arreglo) return;
    const e = await api("/api/estudio/estado");
    if ((e.rev || 0) <= (arreglo.rev || 0)) return;
    await preparar(true);
    const i = escena ? arreglo.partes.findIndex((p) => p.escena === escena.id) : -1;
    if (i >= 0 && vista === "taller") await abrirEscena(i);
    else { if (escena && i < 0) { escena = null; nota("La parte de esta escena ya no está en la línea de tiempo: elige otra arriba."); } pintar(); }
  } catch (e) { nota(e.message); }
});
window.addEventListener("pagehide", () => { if (sonando) navigator.sendBeacon("/api/estudio/escuchar", new Blob(["{}"], {type: "application/json"})); });

(async () => {
  try {
    await preparar(true);
    let id = null;
    try { id = localStorage.getItem("taller:escena"); } catch (e) { /* sin memoria del navegador */ }
    const pedida = new URLSearchParams(location.search).get("parte");
    let i = pedida !== null ? +pedida - 1 : arreglo.partes.findIndex((p) => id && p.escena === id);
    if (i < 0) i = arreglo.partes.findIndex((p) => p.escena);
    if (i >= 0 && arreglo.partes[i]) await abrirEscena(i);
    else { pintarEscenas(); $("pistas").replaceChildren(el("section", {className: "pista"}, [el("p", {textContent: "Elige arriba una parte de la línea de tiempo para armarla aquí, o crea una escena nueva con el largo que quieras."})])); nota("Sin escena abierta."); }
  } catch (e) { nota(e.message); }
})();
