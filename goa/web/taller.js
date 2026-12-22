// Taller de escena: una escena es una parte de la línea de tiempo y dura lo mismo. Cada pista genera un patrón
// corto (1-32 compases) que se repite a lo largo de la escena, con su carril de entradas. Todo cambio queda
// guardado en esa parte (clips «tl-<escena>-…» y el estado en arreglo.taller) y se escucha en vivo.
// Cada parte guarda su seed; «Otra idea» pide una nueva y ↶ vuelve. Los pasos tocados a mano van encima. «Pasar a la línea» la suma como una parte.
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
const nuevoEstado = () => ({compases: 8, abierto: true, vista: -1, entradas: {}, tipos: {}, soloEscena: true,
  beat: {estilo: "groove", densidad: 55, sincopa: 40, frase: 60, seeds: null, c: [], m: [], toques: {}, vacio: false, off: {c: [], m: [36, 38, 39, 42, 46, 41, 45, 48, 49, 51, 60, 62]}, hist: []},
  bajo: {pista: "bajo", estilo: "rolling", densidad: 100, octava: 0, compases: 8, seed: null, notas: [], hist: []},
  sinte: {pista: "sec0", estilo: "clasico", densidad: 100, octava: 0, compases: 8, seed: null, notas: [], hist: []}});
let S = nuevoEstado();
let escena = null;   // {id, parte (índice), desde (compás donde empieza), largo (compases)}
let tramoSel = null; // [a, b) en compases de la escena: lo que se escucha en loop (null = toda)
// El estado de la escena va dentro del tema (arreglo.taller), sin las notas (se rehacen con las seeds).
function estadoGuardable() {
  const x = JSON.parse(JSON.stringify(S));
  x.beat.c = []; x.beat.m = []; x.bajo.notas = []; x.sinte.notas = [];
  for (const t of [x.beat, x.bajo, x.sinte]) t.hist = (t.hist || []).slice(-8);
  return x;
}
let reloj = null;
const guardarLocal = () => { clearTimeout(reloj); reloj = setTimeout(() => guardarEscena().catch((e) => nota(e.message)), 500); };

// Las pistas del arreglo que usa el taller (se crean si faltan).
async function preparar(refrescar) {
  if (refrescar || !arreglo) { E = await api("/api/estudio"); arreglo = E.arreglo; }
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
  for (const id of ["bajo", S.sinte.pista]) {
    if (arreglo.pistas.some((p) => p.id === id)) continue;
    const m = E.motores.find((x) => x.id === id);
    if (!m) continue;
    arreglo.pistas.push({id: m.id, nombre: m.nombre, salida: m.salida, canal: m.canal, tipo: "notas", color: "#8fb8ff", nivel: 100}); cambia = true;
  }
  if (cambia) await guardarArreglo();
}
const guardarArreglo = async () => {
  const r = await api("/api/estudio", {arreglo});
  if (r.recargar) throw new Error("El tema cambió en otra pantalla: recarga esta página.");
};
const kit = () => arreglo.pistas.find((p) => p.tipo === "kit");
const circuit = () => arreglo.pistas.find((p) => p.tipo === "bateria");
const APARATOS = {c: ["Circuit", CIRCUIT, circuit], m: ["MC-101", SONIDOS, kit]};

// La voz (con su seed) que mueve cada papel. En el Groove, rim, clap y toms son voces separadas.
const VOZ = {bombo: "bombo", caja: "caja", hat: "hats", capa: "capa", shaker: "shaker", ride: "ride", perc: "perc", perc2: "perc", tom: ""};
const enGroove = () => S.beat.estilo === "groove" || (ritmoDe() !== "4x4" && S.beat.grupo !== false);
const vozDe = (papel) => (enGroove() && (papel === "perc2" || papel === "tom") ? papel : VOZ[papel] || "");
const SUELTAS = {41: "tom1", 45: "tom2", 48: "tom3", 49: "crash", 60: "fx1", 62: "fx2"};
const claveGroove = (d, n, papel) => (d === "m" && SUELTAS[n]) || {hat: "hats"}[papel] || papel;
function opcionesGroove() {
  const b = S.beat, ctl = b.control || {}, activos = new Set();
  for (const d of ["c", "m"]) for (const [, n, papel] of APARATOS[d][1]) if (!b.off[d].includes(n)) activos.add(claveGroove(d, n, papel));
  return {seeds: b.seeds, compases: S.compases, densidad: b.densidad / 100, sincopa: b.sincopa / 100, frase: b.frase / 100,
    fino: !!b.fino, cada: Math.min(S.compases, ctl.cada || 4), energia: ctl.energia || 4, swing: ctl.swing || 0, humano: ctl.humano ?? 0.3, activos};
}
// Bombo y caja (y el hat de los breaks) salen del motor; en el Groove, lo demás se compone en conjunto encima.
async function generarBeat(nueva) {
  const b = S.beat;
  if (nueva || !b.seeds) {
    if (b.seeds) b.hist.push(foto());
    b.toques = {}; b.vacio = false; b.seeds = Ritmo.mejorIdea(opcionesGroove());
  }
  const filas = SONIDOS.map(([nombre, n, papel]) => ({nombre, nota: n, papel: b.off.m.includes(n) ? "" : papel}));
  const r = await api("/api/estudio/bateria", {modo: "beat", estilo: b.estilo === "groove" ? "goa" : b.estilo, compases: S.compases, cuantas: 1,
    densidad: b.densidad / 100, ...ajustesCaracter(), ...b.control, quiebre: b.quiebre || "", mismas: [b.seeds], junto: {filas, solo_capas: false}});
  const clip = r.candidatas[0].clip;
  b.c = clip.notas;
  b.m = filas.some((f) => ["bombo", "caja", "hat", "capa", "shaker", "ride", "perc", "perc2"].includes(f.papel)) ? clip.junto.notas : [];
  if (!enGroove()) return;
  const g = (S.beat.fino ? Ritmo.componerFino : Ritmo.componer)(opcionesGroove()), delMotor = ["bombo", "caja", ...(ritmoDe() === "4x4" ? [] : ["hat"])];
  for (const d of ["c", "m"]) b[d] = APARATOS[d][1].filter(([, n]) => !b.off[d].includes(n)).flatMap(([, n, papel]) =>
    (delMotor.includes(papel) ? b[d].filter((x) => x[1] === n) : (g[claveGroove(d, n, papel)] || []).map(([t, v, dur]) => [t, n, v, dur])));
}
const foto = () => { const b = S.beat; return JSON.parse(JSON.stringify({seeds: b.seeds, toques: b.toques, vacio: b.vacio, capas: b.capas || {}, estilo: b.estilo,
  densidad: b.densidad, sincopa: b.sincopa, frase: b.frase, caracter: b.caracter || {}, control: b.control || {}, quiebre: b.quiebre || "", off: b.off, fino: !!b.fino, redobles: b.redobles || "final"})); };
// Lo que suena de un aparato: lo generado, pasado por los ajustes de cada capa, más los pasos tocados a mano.
// Rolls en un paso: [desfase en pulsos, fuerza]. El reloj tiene 6 pulsos por semicorchea: ×2 son fusas exactas,
// ×3 un tresillo de fusas; el largo y la subida siguen en fusas por 2 y 4 pasos (crescendo).
const ROLLS = {r2: ["Roll ×2", [[0, 82], [3, 100]]], r3: ["Roll ×3", [[0, 70], [2, 86], [4, 102]]],
  r4: ["Roll largo · 2 pasos", [0, 3, 6, 9].map((t, i) => [t, 62 + i * 14])], r8: ["Subida · 4 pasos", [...Array(8).keys()].map((i) => [i * 3, 38 + i * 11])]};
function notasBeat(d) {
  const b = S.beat, res = [], recta = ritmoDe() === "4x4" && caracterDe("caja") === "recta";
  for (const [, n, papel] of APARATOS[d][1]) {
    if (b.off[d].includes(n)) continue;
    const capa = (b.capas || {})[`${d}:${n}`];
    let fila = b.vacio ? [] : b[d].filter((x) => x[1] === n && !(recta && papel === "caja" && Math.floor(x[0] / 6) % 8 !== 4));
    if (capa) fila = Ritmo.transformar(fila, papel || "perc", S.compases, Object.assign({}, capa, {nota: n, cada: Math.min(S.compases, (b.control || {}).cada || 4)}), (b.control || {}).swing || 0, (b.control || {}).humano ?? 0.3);
    fila = Ritmo.redobles(fila, papel, Math.min(S.compases, (b.control || {}).cada || 4), b.redobles || "final", (b.control || {}).swing || 0);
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
// Otra idea para una sola voz (otro hat, otra caja): los motivos de las demás no se mueven.
async function otraVoz(voz) {
  const b = S.beat, antes = foto();
  const suyas = ["c", "m"].flatMap((d) => APARATOS[d][1].filter((x) => vozDe(x[2]) === voz).map((x) => [d, x[1]]));
  const firma = () => JSON.stringify(suyas.map(([d, n]) => b[d].filter((x) => x[1] === n).map((x) => x[0])));
  if (b.vacio) for (const d of ["c", "m"]) for (const [, n] of APARATOS[d][1])   // con la grilla vacía, entra solo esa voz
    if (!suyas.some(([x, y]) => x === d && y === n)) for (let p = 0; p < S.compases * 16; p++) b.toques[`${d}:${n}:${p}`] ??= 0;
  b.vacio = false;
  b.toques = Object.fromEntries(Object.entries(b.toques).filter(([k]) => !suyas.some(([d, n]) => k.startsWith(`${d}:${n}:`))));
  const vieja = firma();
  for (let k = 0; k < 8 && firma() === vieja; k++) { b.seeds = Object.assign({}, b.seeds, {[voz]: Ritmo.semillas()[voz]}); await generarBeat(false); }
  b.hist.push(antes);
  if (firma() === vieja) nota("Esa voz casi no tiene variantes con estos ajustes.");
}
const FIGURAS = {clasico: "figura_clasico", psytrance: "figura_psy"};
async function generarPista(t, nueva) {
  const ajustes = {...t.control, estilo: t.estilo, densidad: t.densidad / 100};
  if (!FIGURAS[t.estilo]) delete ajustes.figura;
  const r = await api("/api/estudio/generar", {motor: t.pista, compases: t.compases || 8, ajustes, cuantas: 1,
    seeds: !nueva && t.seed ? [t.seed] : undefined});
  const c = r.candidatas[0];
  if (nueva && t.seed) t.hist.push(t.seed);
  t.seed = c.seed; t.notas = c.clip.notas;
}
const transponer = (t) => t.notas.map(([p, n, v, d]) => [p, Math.max(0, Math.min(127, n + 12 * t.octava)), v, d]);

// Las notas de toda la escena por pista: cada sonido del beat, el bajo y el sinte con su carril de entradas.
const largo = () => (escena ? escena.largo : S.compases);
const ENTRADAS = [["directo", "Directo"], ["crece2", "Crece en 2"], ["crece4", "Crece en 4"], ["subida", "Con subida"], ["fill", "Con fill de caja"]];
function notasEscena() {
  const L = largo(), res = {c: [], m: [], bajo: [], sinte: []}, fills = new Set();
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
  for (const k of ["bajo", "sinte"]) {
    const t = S[k];
    res[k] = Ritmo.extender(transponer(t), t.compases || 8, L, S.entradas[k], entra(k) === "subida" ? "directo" : entra(k));
    if (entra(k) === "fill") Ritmo.tramos(S.entradas[k], L).forEach(([a]) => a > 0 && fills.add(a));
  }
  if (fills.size) res.c = Ritmo.conFills(res.c, [...fills], 62);
  res.c.sort((x, y) => x[0] - y[0]); res.m.sort((x, y) => x[0] - y[0]);
  return res;
}
async function escuchar() {
  if (!E.estado || !E.estado.activo) E.estado = await api("/api/estudio/modo", {activo: true});
  const [a, b] = tramoSel || [0, largo()], ns = notasEscena();
  const corte = (xs) => xs.filter((x) => x[0] >= a * 96 && x[0] < b * 96).map(([t, ...r]) => [t - a * 96, ...r]);
  const junto = [{pista: kit().id, notas: corte(ns.m)}, ...[["bajo", S.bajo], ["sinte", S.sinte]].filter(([, t]) => arreglo.pistas.some((p) => p.id === t.pista)).map(([k, t]) => ({pista: t.pista, notas: corte(ns[k])}))];
  const desde = ((escena ? escena.desde : 0) + a) * 16;
  await api("/api/estudio/escuchar", {pista: circuit().id, notas: corte(ns.c), junto, compases: b - a, desde, pasos: (b - a) * 16, loop: true, solo: S.soloEscena !== false});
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
    try { const e = await api("/api/estudio/estado"); marcarCursor(Math.floor(e.compas) - (escena ? escena.desde : 0)); } catch (e) { /* sin servidor un momento */ }
  }, 300);
}
function marcarCursor(bar) {
  document.querySelectorAll(".regla .c.ahora").forEach((x) => x.classList.remove("ahora"));
  const x = document.querySelector(`.regla .c[data-b="${bar}"]`);
  if (x) x.classList.add("ahora");
}
async function parar() { sonando = false; marcarCursor(-1); await api("/api/estudio/escuchar", {}); nota("Prueba detenida."); }

// Todo cambio pasa por aquí: hace el trabajo, repinta y, si estaba sonando, reemplaza el loop.
async function hacer(fn) {
  const mio = ++turno;
  document.body.style.cursor = "progress";
  try { await fn(); guardarLocal(); pintar(); if (sonando && mio === turno) await escuchar(); }
  catch (e) { nota(e.message); }
  finally { document.body.style.cursor = ""; }
}

function selector(valor, opciones, alCambiar, rotulo) {
  const s = el("select", {onchange: (ev) => alCambiar(ev.target.value)}, opciones.map(([v, t]) => el("option", {value: v, textContent: t})));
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
    await guardarArreglo(); if (sonando) await escuchar();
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
const GROOVES = {
  psy: ["Psy recto", {estilo: "groove", densidad: 50, sincopa: 8, frase: 30, m: [44], caracter: {bombo: "recto", caja: "recta"}}, "recto"],
  goa: ["Goa clásico", {estilo: "groove", densidad: 55, sincopa: 30, frase: 55, m: [37, 44], caracter: {bombo: "recto", caja: "ghosts"}}, "recto"],
  progre: ["Progresivo", {estilo: "groove", densidad: 42, sincopa: 18, frase: 35, m: [37, 44], caracter: {bombo: "recto", caja: "ghosts"}, control: {cada: 8, humano: 0.45}}, "recto"],
  full: ["Full-on", {estilo: "groove", densidad: 78, sincopa: 20, frase: 75, m: [39, 44, 51, 49], caracter: {bombo: "varia", caja: "recta"}}, "recto"],
  minimal: ["Minimal oscuro", {estilo: "groove", densidad: 32, sincopa: 12, frase: 20, m: [44, 41], caracter: {bombo: "recto", caja: "recta"}, control: {cada: 8}}, "recto"],
  hipno: ["Hipnótico", {estilo: "groove", densidad: 38, sincopa: 55, frase: 20, m: [37, 44, 45], caracter: {bombo: "recto", caja: "solo"}, control: {cada: 8}}, "sinc"],
  swing: ["Psy con swing", {estilo: "groove", densidad: 55, sincopa: 50, frase: 45, m: [37, 44], caracter: {bombo: "recto", caja: "ghosts"}, control: {swing: 0.25, humano: 0.4}}, "sinc"],
  cruzado: ["Rim cruzado", {estilo: "groove", densidad: 60, sincopa: 72, frase: 50, m: [37, 39, 44], caracter: {bombo: "recto", caja: "solo"},
    capas: {"m:39": {modo: "eucl", densidad: 38, largo: 8, giro: 2, acento: "tres", fuerza: 50}, "m:37": {modo: "eucl", densidad: 31, largo: 16, giro: 3, variar: 25}}}, "sinc"],
  tribal: ["Tribal", {estilo: "groove", densidad: 65, sincopa: 60, frase: 65, m: [37, 41, 45, 48], caracter: {bombo: "recto", caja: "solo"}}, "sinc"],
  forest: ["Forest", {estilo: "groove", densidad: 88, sincopa: 88, frase: 80, m: [37, 39, 44, 41, 45, 48], caracter: {bombo: "varia", caja: "muchas"}}, "sinc"],
  oscuro: ["Oscuro", {estilo: "groove", densidad: 75, sincopa: 82, frase: 70, m: [37, 39, 44, 41], caracter: {bombo: "varia", caja: "muchas"}}, "sinc"],
  intel: ["Minimal inteligente", {estilo: "groove", fino: true, densidad: 35, sincopa: 55, frase: 55, c: [60, 64, 65], m: [37, 39, 44, 45], caracter: {bombo: "recto", caja: "recta"}, control: {humano: 0.1}}, "fino"],
  poli: ["Polimetría", {estilo: "groove", fino: true, densidad: 42, sincopa: 80, frase: 35, c: [60, 62, 64], m: [37, 41, 45, 48], caracter: {bombo: "recto", caja: "recta"}, control: {humano: 0.1}}, "fino"],
  quir: ["Quirúrgico", {estilo: "groove", fino: true, densidad: 24, sincopa: 70, frase: 85, c: [60, 64], m: [37, 39, 48, 44], caracter: {bombo: "recto", caja: "recta"}, control: {humano: 0.03}}, "fino"],
  micro: ["Microgroove", {estilo: "groove", fino: true, densidad: 55, sincopa: 45, frase: 40, c: [60, 62, 64, 65], m: [37, 39, 44], caracter: {bombo: "recto", caja: "solo"}, control: {swing: 0.15, humano: 0.2}}, "fino"],
  idm: ["IDM roto", {estilo: "break", fino: true, densidad: 40, sincopa: 85, frase: 70, c: [60, 62, 64, 65], m: [37, 39, 45], caracter: {bombo: "recto", caja: "ghosts"}, control: {humano: 0.08}}, "fino"],
  roto: ["Roto", {estilo: "break", densidad: 50, sincopa: 55, frase: 60, m: [37, 44, 45], caracter: {bombo: "recto", caja: "ghosts"}}, "sinc"]};
function partirDe(id) {
  return hacer(async () => {
    const b = S.beat, g = GROOVES[id][1], antes = foto();
    if (g.caracter.caja === "recta" && g.estilo === "groove") g.ritmo = "4x4";
    Object.assign(b, {estilo: g.estilo, densidad: g.densidad, sincopa: g.sincopa, frase: g.frase, caracter: g.caracter, control: Object.assign({}, g.control), quiebre: "",
      capas: JSON.parse(JSON.stringify(g.capas || {})), partida: id, fino: !!g.fino, redobles: g.fino ? "final" : b.redobles || "final", off: {c: CIRCUIT.map((x) => x[1]).filter((n) => g.c && !g.c.includes(n)), m: TODOS.filter((n) => !g.m.includes(n))}});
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
    const clave = `${d}:${n}`, capa = (S.beat.capas || {})[clave], propia = capa && capa.modo && capa.modo !== "estilo";
    const otra = vozDe(papel) || propia ? boton("⟳", () => (propia
      ? cambiarCapa(d, n, {semilla: (capa.semilla || 1) + 1, giro: ((capa.giro || 0) + 1 + Math.floor(Math.random() * 5)) % (capa.largo || 16)})
      : hacer(() => otraVoz(vozDe(papel)))), {disabled: !on, title: `Otra idea solo para ${nombre.replace(/^Drum \d · /, "").toLowerCase()}`, ariaLabel: `Otra idea ${titulo} ${nombre}`}) : el("span");
    return el("div", {className: "son" + (on ? "" : " apagado")}, [boton(on ? "●" : "○", () => hacer(async () => {
      S.beat.off[d] = on ? [...S.beat.off[d], n] : S.beat.off[d].filter((x) => x !== n); await generarBeat(false);
    }), {title: on ? "Actúa" : "No actúa"}), boton(nombre + (capa ? " •" : ""), () => hacer(async () => { S.sel = S.sel === clave ? "" : clave; }), {className: "nom" + (S.sel === clave ? " sel" : ""), title: "Densidad, patrón y acentos"}), otra, vol, ...pasos]);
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
function controlSinte(t) {
  const o = E.opciones.secuencia, nombres = (l) => l.map((v) => [v, String(v).replace(/_/g, " ")]);
  return [FIGURAS[t.estilo] && ["figura", "Figura", "auto", [["auto", "La elige la seed"], ...nombres(o[FIGURAS[t.estilo]])]],
    ["posicion", "Posición", o.posicion[0], nombres(o.posicion)], ["pulso", "Velocidad", 1, [[1, "Normal"], [2, "½"], [4, "¼"]]],
    ["raga", "Raga", "", [["", "Sin raga"], ...nombres(o.raga.filter(Boolean))]], LARGO_NOTA].filter(Boolean);
}

// Cómo se tocan el bombo y la caja, a la vista. «Recta» deja la caja solo en 2 y 4.
const CARACTER = {
  bombo: ["Bombo", [["recto", "Recto", {variacion: 0}], ["varia", "Con variaciones", {variacion: 0.6}], ["mucho", "Muchas", {variacion: 1}]]],
  caja: ["Caja", [["recta", "Recta", {ghost: 0, caja: "firme"}], ["ghosts", "Con ghosts", {ghost: 0.5, caja: "firme"}],
    ["muchas", "Muchas ghosts", {ghost: 1, caja: "firme"}], ["solo", "Solo ghosts", {ghost: 1, caja: "ghosts"}]]]};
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
const BREAKS = [["", "El que salga"], ["amen", "Amen"], ["funky", "Funky"], ["think", "Think"], ["apache", "Apache"], ["two_step", "Two step"]];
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
  return el("section", {className: "pista"}, [
    el("div", {className: "fila"}, [el("b", {textContent: "Beat"}),
      ritmoDe() === "4x4" ? selector(b.estilo, [["groove", "Groove (capas juntas)"], ...Object.keys(E.beats).filter((k) => !RITMOS.some(([id]) => id === k)).map((k) => [k, k.replace(/_/g, " ")])], (v) => hacer(async () => { b.estilo = v; await generarBeat(false); }), "Estilo del beat") : null,
      boton("↶", () => hacer(async () => { Object.assign(b, b.hist.pop()); await generarBeat(false); }), {disabled: !b.hist.length, title: "Volver a la anterior"}),
      boton("Otra idea", () => hacer(() => generarBeat(true)), {className: "p"}),
      el("label", {className: "ctl"}, [el("span", {textContent: "Patrón"}), selector(String(S.compases), PATRONES, (v) => hacer(async () => { S.compases = +v; S.vista = -1; await generarBeat(false); }), "Patrón del beat")]),
      boton("Vaciar", () => hacer(async () => { b.hist.push(foto()); b.toques = {}; b.capas = {}; b.vacio = true; }), {title: "Grilla en blanco para armar el groove a mano"}),
      selector(String(S.vista), [["-1", "Editar todos los compases"], ...[...Array(S.compases).keys()].map((i) => [String(i), `Solo el compás ${i + 1}`])], (v) => hacer(async () => { S.vista = +v; }), "Compás que se edita")]),
    ...[["recto", "Rectos"], ["sinc", "Sincopados"], ["fino", "Minimal y quirúrgicos"]].map(([f, t]) => el("div", {className: "fila"}, [el("span", {className: "rot", textContent: t}),
      ...Object.entries(GROOVES).filter(([, g]) => g[2] === f).map(([k, g]) => boton(g[0], () => partirDe(k), {className: S.beat.partida === k ? "sel" : ""}))])),
    el("div", {className: "macros"}, [macro("Densidad", "densidad", "Cuántos golpes suenan"),
      ...(enGroove() ? [macro("Síncopa", "sincopa", "De caer en el pulso a jugar en contra"), macro("Frase", "frase", "De repetirse igual a evolucionar y rematar")] : [])]),
    filaRitmo(), ...(ritmoDe() === "4x4" ? [filaCaracter("bombo"), filaCaracter("caja")] : []), filaRedobles(),
    control(b, CONTROL_BEAT, () => generarBeat(false)),
    det]);
}
const PATRONES = [1, 2, 4, 8, 16, 32].map((x) => [String(x), x === 1 ? "1 compás" : `${x} compases`]);
function tarjetaPista(t, titulo, estilos, filas, motores) {
  const [dens, dv] = deslizador(t.densidad, 100, (v) => hacer(async () => { t.densidad = v; await generarPista(t, false); }), "Densidad " + titulo, (v) => v + "%");
  return el("section", {className: "pista"}, [
    el("div", {className: "fila"}, [el("b", {textContent: titulo}),
      motores ? selector(t.pista, motores, (v) => hacer(async () => { t.pista = v; t.seed = null; t.hist = []; await preparar(); await generarPista(t, true); }), "Pista del sinte") : null,
      selector(t.estilo, estilos, (v) => hacer(async () => { t.estilo = v; await generarPista(t, false); }), "Estilo " + titulo),
      boton("−", () => hacer(async () => { t.octava = Math.max(-2, t.octava - 1); }), {title: "Bajar octava"}),
      el("span", {textContent: "Oct " + (t.octava > 0 ? "+" : "") + t.octava}),
      boton("+", () => hacer(async () => { t.octava = Math.min(2, t.octava + 1); }), {title: "Subir octava"}),
      boton("↶", () => hacer(async () => { t.seed = t.hist.pop(); await generarPista(t, false); }), {disabled: !t.hist.length, title: "Volver a la anterior"}),
      boton("Otra idea", () => hacer(() => generarPista(t, true)), {className: "p"}),
      el("label", {className: "ctl"}, [el("span", {textContent: "Patrón"}), selector(String(t.compases || 8), PATRONES, (v) => hacer(async () => { t.compases = +v; await generarPista(t, false); }), "Patrón " + titulo)])]),
    el("div", {className: "fila"}, [el("span", {textContent: "Densidad"}), el("div", {style: "flex:1"}, [dens]), dv, el("span", {className: "mut", textContent: t.seed || ""})]),
    control(t, filas, () => generarPista(t, false))]);
}
function pintar() {
  $("pistas").replaceChildren(tarjetaBeat(),
    tarjetaPista(S.bajo, "Bajo", [["rolling", "Rolling"], ["offbeat", "Offbeat"], ["galope", "Galope"]], [LARGO_NOTA]),
    tarjetaPista(S.sinte, "Sinte", [["clasico", "Goa clásico"], ["psytrance", "Psytrance"], ["acido", "Ácido"], ["rolling", "Rolling"], ["arpegio3", "Arpegio"]], controlSinte(S.sinte),
      E.motores.filter((m) => m.id.startsWith("sec")).map((m) => [m.id, `${m.nombre} · ${m.salida} ch ${m.canal}`])),
    tarjetaEntradas());
  pintarEscenas();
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
  filas.push(filaEntrada("bajo", "Bajo", false), filaEntrada("sinte", "Sinte", false));
  return el("section", {className: "pista"}, [el("details", {open: S.abreEntradas !== false, ontoggle: (ev) => { S.abreEntradas = ev.target.open; }}, [
    el("summary", {textContent: `Entradas en la escena · ${L} compases`}),
    el("p", {className: "mut", textContent: "Arrastra en la franja de cada sonido para marcar dónde suena. En la regla: toca un compás para escuchar desde ahí, o arrastra para hacer loop de un tramo."}),
    el("div", {className: "carriles"}, filas)])]);
}

// ---- Escenas: cada una es una parte de la línea de tiempo ----
const inicioDe = (i) => arreglo.partes.slice(0, i).reduce((s, p) => s + p.compases, 0);
const nuevoId = () => "e" + Date.now().toString(36).slice(-6);
const prefijo = (id) => `tl-${id}-`;
const pistasTaller = () => [circuit().id, kit().id, S.bajo.pista, S.sinte.pista];
// Clips de otras cosas en las pistas del taller dentro de la parte: el taller los reemplazaría.
function ajenas(i, id) {
  const a = inicioDe(i) * 16, b = a + arreglo.partes[i].compases * 16, mias = pistasTaller();
  return arreglo.regiones.filter((r) => mias.includes(r.pista) && !r.clip.startsWith(prefijo(id || "-")) && r.desde < b && r.desde + r.pasos > a);
}
async function guardarEscena() {
  if (!escena) return;
  const i = (arreglo.partes[escena.parte] || {}).escena === escena.id ? escena.parte : arreglo.partes.findIndex((p) => p.escena === escena.id);
  if (i < 0) throw new Error("La parte de esta escena ya no está en la línea de tiempo.");
  Object.assign(escena, {parte: i, desde: inicioDe(i), largo: arreglo.partes[i].compases});
  const pre = prefijo(escena.id), ns = notasEscena(), nombre = arreglo.partes[i].nombre || `Escena ${i + 1}`;
  // Solo las regiones de esta parte: una copia de la parte en otro lugar sigue sonando con los mismos clips.
  const a0 = escena.desde * 16, a1 = a0 + escena.largo * 16;
  arreglo.regiones = arreglo.regiones.filter((r) => !(r.clip.startsWith(pre) && r.desde >= a0 && r.desde < a1));
  const usados = new Set(arreglo.regiones.map((r) => r.clip));
  for (const k of Object.keys(arreglo.clips)) if (k.startsWith(pre) && !usados.has(k)) delete arreglo.clips[k];
  const poner = (pista, notas, titulo, motor, k) => {
    if (!notas.length || !arreglo.pistas.some((p) => p.id === pista)) return;
    arreglo.clips[pre + k] = {nombre: `${titulo} · ${nombre}`, motor, compases: escena.largo, notas};
    arreglo.regiones.push({id: "r" + pre + k, pista, clip: pre + k, desde: escena.desde * 16, pasos: escena.largo * 16, sigue: false});
  };
  poner(circuit().id, ns.c, "Beat Circuit", "bateria", "c");
  poner(kit().id, ns.m, "Beat MC-101", "kit", "m");
  poner(S.bajo.pista, ns.bajo, "Bajo", "bajo", "b");
  poner(S.sinte.pista, ns.sinte, "Sinte", S.sinte.pista, "s");
  arreglo.taller = Object.assign({}, arreglo.taller, {[escena.id]: estadoGuardable()});
  await guardarArreglo();
  try { localStorage.setItem("taller:escena", escena.id); } catch (e) { /* sin memoria del navegador */ }
}
async function abrirEscena(i, reemplazar) {
  await preparar();
  const parte = arreglo.partes[i];
  if (!parte) return;
  // Una parte duplicada en la línea trae la misma escena: al abrirla aquí pasa a ser una escena propia (copia).
  const copia = parte.escena && arreglo.partes.some((p, k) => k < i && p.escena === parte.escena) ? parte.escena : null;
  const id = copia ? nuevoId() : parte.escena || nuevoId();
  if (copia) {
    arreglo.taller = Object.assign({}, arreglo.taller, {[id]: JSON.parse(JSON.stringify((arreglo.taller || {})[copia] || {}))});
    const a0 = inicioDe(i) * 16, a1 = a0 + parte.compases * 16;
    arreglo.regiones = arreglo.regiones.filter((r) => !(r.clip.startsWith(prefijo(copia)) && r.desde >= a0 && r.desde < a1));
  }
  const choca = ajenas(i, copia ? id : parte.escena);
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
  escena = {id, parte: i, desde: inicioDe(i), largo: parte.compases};
  tramoSel = null; S.vista = -1;
  await preparar();   // las pistas del bajo y el sinte que use esta escena
  arreglo.partes[i].escena = id;
  await generarBeat(!S.beat.seeds); await generarPista(S.bajo, !S.bajo.seed); await generarPista(S.sinte, !S.sinte.seed);
  pintar(); await guardarEscena();
  if (sonando) await escuchar();
  nota(guardado ? `Escena «${parte.nombre}» · ${parte.compases} compases.` : `«${parte.nombre}» es ahora una escena del taller · ${parte.compases} compases.`);
}
async function nuevaEscena(compases) {
  await preparar();
  const vacio = !arreglo.regiones.length;
  if (vacio) arreglo.partes = [];   // tema vacío: la escena es la primera parte
  const num = arreglo.partes.filter((p) => p.escena).length + 1;
  arreglo.partes.push({nombre: `Escena ${num}`, compases, tipo: "", energia: 0.5, escena: nuevoId()});
  await abrirEscena(arreglo.partes.length - 1);
}
function pintarEscenas() {
  const sel = $("escena"), partes = (arreglo && arreglo.partes) || [];
  sel.replaceChildren(el("option", {value: "", textContent: "Elige una parte…"}), ...partes.map((p, i) =>
    el("option", {value: String(i), textContent: `${i + 1} · ${p.nombre || "Parte"} · ${p.compases} c${p.escena ? " ●" : ""}`})));
  sel.value = escena ? String(escena.parte) : "";
}
$("escena").onchange = (ev) => ev.target.value !== "" && abrirEscena(+ev.target.value).catch((e) => nota(e.message));
$("nueva").onclick = () => nuevaEscena(+$("largo").value).catch((e) => nota(e.message));
$("solo").onchange = (ev) => hacer(async () => { S.soloEscena = ev.target.checked; });

$("tocar").onclick = () => hacer(async () => { sonando = false; await escuchar(); });
$("parar").onclick = () => parar().catch((e) => nota(e.message));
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
