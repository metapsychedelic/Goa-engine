// Taller de escena (paso 1): el beat (Circuit + kit de la MC-101) en una grilla, bajo y un sinte, en loop.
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
const S = {compases: 8, abierto: true, vista: -1,
  beat: {estilo: "goa", densidad: 60, seeds: null, c: [], m: [], toques: {}, vacio: false, off: {c: [], m: [36, 38, 39, 42, 46, 41, 45, 48, 49, 51, 60, 62]}, hist: []},
  bajo: {pista: "bajo", estilo: "rolling", densidad: 100, octava: 0, seed: null, notas: [], hist: []},
  sinte: {pista: "sec0", estilo: "clasico", densidad: 100, octava: 0, seed: null, notas: [], hist: []}};
const guardarLocal = () => { try { localStorage.setItem("taller:2", JSON.stringify(S)); } catch (e) { /* sin memoria del navegador */ } };

// Las pistas del arreglo que usa el taller (se crean si faltan).
async function preparar() {
  E = await api("/api/estudio");
  arreglo = E.arreglo;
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

// Circuit y MC-101 se generan juntas con las mismas seeds, para que se acompañen.
// Qué seed mueve cada papel (las mismas voces en la Circuit y en la MC-101).
const VOZ = {bombo: "bombo", caja: "caja", hat: "hats", capa: "capa", shaker: "shaker", ride: "ride", perc: "perc", perc2: "perc"};
async function generarBeat(nueva, voz) {
  const b = S.beat;
  const filas = SONIDOS.map(([nombre, n, papel]) => ({nombre, nota: n, papel: b.off.m.includes(n) ? "" : papel}));
  const r = await api("/api/estudio/bateria", {modo: "beat", estilo: b.estilo, compases: S.compases, cuantas: 1,
    densidad: b.densidad / 100, ...ajustesCaracter(), ...b.control, quiebre: b.quiebre || "", mismas: !nueva && !voz && b.seeds ? [b.seeds] : undefined,
    base: voz ? b.seeds : undefined, variar: voz ? [voz] : undefined, junto: {filas, solo_capas: false}});
  const clip = r.candidatas[0].clip;
  if (nueva && b.seeds) b.hist.push({seeds: b.seeds, toques: b.toques, vacio: b.vacio, capas: b.capas});
  if (nueva) { b.toques = {}; b.vacio = false; }
  b.seeds = clip.seeds; b.c = clip.notas;
  b.m = filas.some((f) => ["bombo", "caja", "hat", "capa", "shaker", "ride", "perc", "perc2"].includes(f.papel)) ? clip.junto.notas : [];
}
// Lo que suena de un aparato: lo generado, pasado por los ajustes de cada capa, más los pasos tocados a mano.
function notasBeat(d) {
  const b = S.beat, res = [], recta = ritmoDe() === "4x4" && caracterDe("caja") === "recta";
  for (const [, n, papel] of APARATOS[d][1]) {
    if (b.off[d].includes(n)) continue;
    const capa = (b.capas || {})[`${d}:${n}`];
    let fila = b.vacio ? [] : b[d].filter((x) => x[1] === n && !(recta && papel === "caja" && Math.floor(x[0] / 6) % 8 !== 4));
    if (capa) fila = Ritmo.transformar(fila, papel || "perc", S.compases, Object.assign({}, capa, {nota: n}), (b.control || {}).swing || 0, (b.control || {}).humano ?? 0.3);
    fila = fila.filter((x) => b.toques[`${d}:${n}:${Math.floor(x[0] / 6)}`] !== 0);
    const hay = new Set(fila.map((x) => Math.floor(x[0] / 6)));
    for (const [k, v] of Object.entries(b.toques)) {
      const [dk, nk, paso] = k.split(":");
      if (v && dk === d && +nk === n && +paso < S.compases * 16 && !hay.has(+paso)) fila.push([paso * 6, n, 108, 3]);
    }
    res.push(...fila);
  }
  return res.sort((x, y) => x[0] - y[0]);
}
// Otra idea para una sola voz (otro hat, otra caja): el resto del beat no se mueve.
async function otraVoz(voz) {
  const b = S.beat, antes = {seeds: b.seeds, toques: b.toques, vacio: b.vacio, capas: b.capas};
  const suyas = ["c", "m"].flatMap((d) => APARATOS[d][1].filter((x) => VOZ[x[2]] === voz).map((x) => `${d}:${x[1]}:`));
  const firma = () => JSON.stringify([...b.c, ...b.m].filter((n) => [...APARATOS.c[1], ...APARATOS.m[1]].some((x) => x[1] === n[1] && VOZ[x[2]] === voz)).map((n) => [n[0], n[1]]));
  const vieja = firma();
  for (let k = 0; k < 8 && firma() === vieja; k++) await generarBeat(false, voz);   // si sale igual, otra vez
  b.hist.push(antes);
  b.toques = Object.fromEntries(Object.entries(b.toques).filter(([k]) => !suyas.some((p) => k.startsWith(p))));
  if (b.vacio) { b.vacio = false; for (const d of ["c", "m"]) for (const x of APARATOS[d][1]) if (VOZ[x[2]] !== voz) for (const n of b[d]) if (n[1] === x[1]) b.toques[`${d}:${x[1]}:${Math.floor(n[0] / 6)}`] ??= 0; }
  if (firma() === vieja) nota("Esa voz casi no tiene variantes en este estilo.");
}

const FIGURAS = {clasico: "figura_clasico", psytrance: "figura_psy"};
async function generarPista(t, nueva) {
  const ajustes = {...t.control, estilo: t.estilo, densidad: t.densidad / 100};
  if (!FIGURAS[t.estilo]) delete ajustes.figura;
  const r = await api("/api/estudio/generar", {motor: t.pista, compases: S.compases, ajustes, cuantas: 1,
    seeds: !nueva && t.seed ? [t.seed] : undefined});
  const c = r.candidatas[0];
  if (nueva && t.seed) t.hist.push(t.seed);
  t.seed = c.seed; t.notas = c.clip.notas;
}
const transponer = (t) => t.notas.map(([p, n, v, d]) => [p, Math.max(0, Math.min(127, n + 12 * t.octava)), v, d]);

async function escuchar() {
  if (!E.estado || !E.estado.activo) E.estado = await api("/api/estudio/modo", {activo: true});
  const junto = [{pista: kit().id, notas: notasBeat("m")}, ...[S.bajo, S.sinte].filter((t) => arreglo.pistas.some((p) => p.id === t.pista)).map((t) => ({pista: t.pista, notas: transponer(t)}))];
  await api("/api/estudio/escuchar", {pista: circuit().id, notas: notasBeat("c"), junto, compases: S.compases, desde: 0, pasos: S.compases * 16, loop: true, solo: true});
  sonando = true;
  const est = await api("/api/estudio/estado");
  nota(est.reloj ? "Sonando en loop." : "Listo, pero sin reloj: dale play a la Circuit.");
}
async function parar() { sonando = false; await api("/api/estudio/escuchar", {}); nota("Prueba detenida."); }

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
  for (const c of compases) b.toques[`${d}:${n}:${c * 16 + i}`] = encendido ? 0 : 1;
}
// Ajustes de una capa (se abre tocando el nombre del sonido).
const MODOS = [["estilo", "Del estilo"], ["eucl", "Euclídeo"], ["azar", "Azar con peso"]];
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
    ...(c.modo === "eucl" ? [barra("Ciclo (pasos)", "largo", 16, (v) => String(v), 1), barra("Giro", "giro", 15, (v) => String(v), 1)] : []),
    barra("Variación", "variar", 100, (v) => v + "%"),
    el("label", {className: "ctl"}, [el("span", {textContent: "Acentos"}), selector(c.acento, ACENTOS, (v) => poner({acento: v}), `Acentos ${nombre}`)]),
    ...(c.acento !== "natural" ? [barra("Fuerza del acento", "fuerza", 100, (v) => v + "%")] : [])];
  return el("div", {className: "capa"}, [modo, el("div", {className: "ctls"}, controles),
    boton("Volver a lo normal", () => hacer(async () => { const x = Object.assign({}, S.beat.capas); delete x[`${d}:${n}`]; S.beat.capas = x; }))]);
}
// Puntos de partida: un reparto de capas sobre el beat actual.
const GROOVES = {
  goa: ["Goa rodante", {"c:64": {densidad: 75, acento: "contra", fuerza: 50}, "m:37": {modo: "eucl", densidad: 19, giro: 3, variar: 30}}],
  tribal: ["Tribal", {"m:41": {modo: "eucl", densidad: 25, largo: 12, giro: 2}, "m:45": {modo: "eucl", densidad: 44, largo: 16, giro: 3, acento: "tres"}, "m:37": {modo: "eucl", densidad: 43, largo: 7, giro: 1}}],
  hipno: ["Hipnótico", {"c:65": {modo: "eucl", densidad: 43, largo: 7}, "m:37": {modo: "eucl", densidad: 40, largo: 5, acento: "cinco"}, "m:44": {densidad: 25}}]};
function partirDe(id) {
  if (!GROOVES[id]) return;
  return hacer(async () => {
    const b = S.beat;
    b.hist.push({seeds: b.seeds, toques: b.toques, vacio: b.vacio, capas: b.capas});
    b.capas = GROOVES[id][1]; b.toques = {}; b.vacio = false; b.estilo = "goa";
    for (const clave of Object.keys(b.capas)) { const [d, n] = clave.split(":"); b.off[d] = b.off[d].filter((x) => x !== +n); }
    await generarBeat(false);
  });
}

function grilla(d) {
  const [titulo, sonidos, pista] = APARATOS[d], mezcla = pista().mezcla_drum || {};
  const base = Math.max(0, S.vista) * 16, hay = new Set(notasBeat(d).map((n) => `${n[1]}:${Math.floor(n[0] / 6)}`));
  const filas = sonidos.map(([nombre, n, papel]) => {
    const on = !S.beat.off[d].includes(n);
    const [vol] = deslizador(mezcla[n] ?? 100, 150, (v) => volumen(d, n, v), `Volumen ${titulo} ${nombre}`, (v) => v + "%");
    vol.title = `${mezcla[n] ?? 100}%`;
    const pasos = [...Array(16).keys()].map((i) => {
      const lleno = hay.has(`${n}:${base + i}`);
      const aveces = !lleno && S.vista < 0 && [...Array(S.compases).keys()].some((c) => hay.has(`${n}:${c * 16 + i}`));
      return el("button", {type: "button", className: "paso" + (lleno ? " on" : "") + (aveces ? " aveces" : "") + (i % 4 ? "" : " uno"), title: aveces ? "Suena en otros compases" : "", ariaLabel: `${titulo} ${nombre} paso ${i + 1}`, ariaPressed: String(lleno),
        onclick: () => hacer(async () => { const antes = S.beat.off[d].includes(n); tocarPaso(d, n, i, lleno); if (antes) await generarBeat(false); })});
    });
    const clave = `${d}:${n}`, capa = (S.beat.capas || {})[clave], propia = capa && capa.modo && capa.modo !== "estilo";
    const otra = VOZ[papel] || propia ? boton("⟳", () => (propia
      ? cambiarCapa(d, n, {semilla: (capa.semilla || 1) + 1, giro: ((capa.giro || 0) + 1 + Math.floor(Math.random() * 5)) % (capa.largo || 16)})
      : hacer(() => otraVoz(VOZ[papel]))), {disabled: !on, title: `Otra idea solo para ${nombre.replace(/^Drum \d · /, "").toLowerCase()}`, ariaLabel: `Otra idea ${titulo} ${nombre}`}) : el("span");
    return el("div", {className: "son" + (on ? "" : " apagado")}, [boton(on ? "●" : "○", () => hacer(async () => {
      S.beat.off[d] = on ? [...S.beat.off[d], n] : S.beat.off[d].filter((x) => x !== n); await generarBeat(false);
    }), {title: on ? "Actúa" : "No actúa"}), boton(nombre + (capa ? " •" : ""), () => hacer(async () => { S.sel = S.sel === clave ? "" : clave; }), {className: "nom" + (S.sel === clave ? " sel" : ""), title: "Densidad, patrón y acentos"}), otra, vol, ...pasos]);
  });
  const i = sonidos.findIndex(([, n]) => S.sel === `${d}:${n}`);
  if (i >= 0) filas.splice(i + 1, 0, panelCapa(d, sonidos[i][1], sonidos[i][0]));
  return [el("div", {className: "aparato", textContent: titulo}), ...filas];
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
const largo = ["gate", "Largo de nota", 0.55];
function controlSinte(t) {
  const o = E.opciones.secuencia, nombres = (l) => l.map((v) => [v, String(v).replace(/_/g, " ")]);
  return [FIGURAS[t.estilo] && ["figura", "Figura", "auto", [["auto", "La elige la seed"], ...nombres(o[FIGURAS[t.estilo]])]],
    ["posicion", "Posición", o.posicion[0], nombres(o.posicion)], ["pulso", "Velocidad", 1, [[1, "Normal"], [2, "½"], [4, "¼"]]],
    ["raga", "Raga", "", [["", "Sin raga"], ...nombres(o.raga.filter(Boolean))]], largo].filter(Boolean);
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
    boton(texto, () => poner(() => { if (actual === "4x4") b.estilo4 = b.estilo; b.estilo = id === "4x4" ? b.estilo4 || "goa" : id; }),
      {className: actual === id ? "sel" : "", ariaPressed: String(actual === id)})),
    actual === "breaks" || actual === "break" ? selector(b.quiebre || "", BREAKS, (v) => poner(() => { b.quiebre = v; }), "Qué break") : null]);
}

function tarjetaBeat() {
  const b = S.beat;
  const [dens, dv] = deslizador(b.densidad, 100, (v) => hacer(async () => { b.densidad = v; await generarBeat(false); }), "Densidad del beat", (v) => v + "%");
  if (S.vista >= S.compases) S.vista = -1;
  const det = el("details", {open: S.abierto, ontoggle: (ev) => { S.abierto = ev.target.open; guardarLocal(); }},
    [el("summary", {textContent: "Grilla y mixer"}), ...grilla("c"), ...grilla("m")]);
  return el("section", {className: "pista"}, [
    el("div", {className: "fila"}, [el("b", {textContent: "Beat"}),
      ritmoDe() === "4x4" ? selector(b.estilo, Object.keys(E.beats).filter((k) => !RITMOS.some(([id]) => id === k)).map((k) => [k, k.replace(/_/g, " ")]), (v) => hacer(async () => { b.estilo = v; await generarBeat(false); }), "Estilo del beat") : null,
      boton("↶", () => hacer(async () => { Object.assign(b, b.hist.pop()); await generarBeat(false); }), {disabled: !b.hist.length, title: "Volver a la anterior"}),
      boton("Otra idea", () => hacer(() => generarBeat(true)), {className: "p"}),
      selector("", [["", "Partir de…"], ...Object.entries(GROOVES).map(([k, g]) => [k, g[0]])], partirDe, "Partir de un groove"),
      boton("Vaciar", () => hacer(async () => { b.hist.push({seeds: b.seeds, toques: b.toques, vacio: b.vacio, capas: b.capas}); b.toques = {}; b.capas = {}; b.vacio = true; }), {title: "Grilla en blanco para armar el groove a mano"}),
      selector(String(S.vista), [["-1", "Editar todos los compases"], ...[...Array(S.compases).keys()].map((i) => [String(i), `Solo el compás ${i + 1}`])], (v) => hacer(async () => { S.vista = +v; }), "Compás que se edita")]),
    el("div", {className: "fila"}, [el("span", {textContent: "Densidad"}), el("div", {style: "flex:1"}, [dens]), dv]),
    filaRitmo(), ...(ritmoDe() === "4x4" ? [filaCaracter("bombo"), filaCaracter("caja")] : []),
    control(b, CONTROL_BEAT, () => generarBeat(false)),
    det]);
}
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
      boton("Otra idea", () => hacer(() => generarPista(t, true)), {className: "p"})]),
    el("div", {className: "fila"}, [el("span", {textContent: "Densidad"}), el("div", {style: "flex:1"}, [dens]), dv, el("span", {className: "mut", textContent: t.seed || ""})]),
    control(t, filas, () => generarPista(t, false))]);
}
function pintar() {
  $("pistas").replaceChildren(tarjetaBeat(),
    tarjetaPista(S.bajo, "Bajo", [["rolling", "Rolling"], ["offbeat", "Offbeat"], ["galope", "Galope"]], [largo]),
    tarjetaPista(S.sinte, "Sinte", [["clasico", "Goa clásico"], ["psytrance", "Psytrance"], ["acido", "Ácido"], ["rolling", "Rolling"], ["arpegio3", "Arpegio"]], controlSinte(S.sinte),
      E.motores.filter((m) => m.id.startsWith("sec")).map((m) => [m.id, `${m.nombre} · ${m.salida} ch ${m.canal}`])));
}

// La escena entra al final del tema como una parte normal, con sus clips: se edita en la línea de tiempo.
async function pasar() {
  await preparar();
  if (!arreglo.regiones.length) arreglo.partes = [];   // tema vacío: la escena es la primera parte
  const antes = arreglo.partes.reduce((s, p) => s + p.compases, 0);
  const num = arreglo.partes.filter((p) => p.nombre.startsWith("Escena")).length + 1;
  arreglo.partes.push({nombre: `Escena ${num}`, compases: S.compases, tipo: "", energia: 0.5});
  const marca = Date.now().toString(36);
  const poner = (pista, notas, nombre, motor, seed, k) => {
    if (!notas.length || !arreglo.pistas.some((p) => p.id === pista)) return;
    const cid = `t${marca}${k}`;
    arreglo.clips[cid] = {nombre: `${nombre} · Escena ${num}`, motor, seed: String(seed || ""), compases: S.compases, notas};
    arreglo.regiones.push({id: `r${marca}${k}`, pista, clip: cid, desde: antes * 16, pasos: S.compases * 16, sigue: false});   // suena igual que en el taller
  };
  poner(circuit().id, notasBeat("c"), "Beat Circuit", "bateria", S.beat.seeds && S.beat.seeds.bombo, 0);
  poner(kit().id, notasBeat("m"), "Beat MC-101", "kit", S.beat.seeds && S.beat.seeds.bombo, 3);
  poner(S.bajo.pista, transponer(S.bajo), "Bajo", "bajo", S.bajo.seed, 1);
  poner(S.sinte.pista, transponer(S.sinte), "Sinte", S.sinte.pista, S.sinte.seed, 2);
  await guardarArreglo();
  nota(`«Escena ${num}» quedó en la línea de tiempo, desde el compás ${antes + 1}.`);
}

$("tocar").onclick = () => hacer(async () => { sonando = false; await escuchar(); });
$("parar").onclick = () => parar().catch((e) => nota(e.message));
$("pasar").onclick = () => pasar().catch((e) => nota(e.message));
$("compases").onchange = (ev) => hacer(async () => {
  S.compases = +ev.target.value;
  await generarBeat(false); await generarPista(S.bajo, false); await generarPista(S.sinte, false);
});
window.addEventListener("pagehide", () => { if (sonando) navigator.sendBeacon("/api/estudio/escuchar", new Blob(["{}"], {type: "application/json"})); });

(async () => {
  try {
    const g = JSON.parse(localStorage.getItem("taller:2") || "null");
    if (g) Object.assign(S, g);
  } catch (e) { /* sin memoria del navegador */ }
  try {
    await preparar();
    $("compases").value = S.compases;
    await generarBeat(!S.beat.seeds); await generarPista(S.bajo, !S.bajo.seed); await generarPista(S.sinte, !S.sinte.seed);
    guardarLocal(); pintar(); nota("Arma la escena y dale a Escuchar.");
  } catch (e) { nota(e.message); }
})();
