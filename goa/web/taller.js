// Taller de escena (paso 1): beat en el kit de la MC-101, bajo y un sinte, en loop.
// Cada pista guarda su seed; «Otra idea» pide una nueva y ↶ vuelve. «Pasar a la línea» la suma como una parte.
"use strict";
const SONIDOS = [["Bombo", 36, "bombo"], ["Rim", 37, "perc"], ["Caja", 38, "caja"], ["Clap", 39, "perc2"],
  ["Hat cerrado", 42, "hat"], ["Hat pedal", 44, "shaker"], ["Hat abierto", 46, "capa"], ["Tom bajo", 41, "tom"],
  ["Tom medio", 45, "tom"], ["Tom alto", 48, "tom"], ["Crash", 49, ""], ["Ride", 51, "ride"],
  ["FX 1", 60, ""], ["FX 2", 62, ""]];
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
const S = {compases: 8, apagados: [37, 39, 44, 41, 45, 48, 49, 51, 60, 62], abierto: false,
  beat: {estilo: "goa", densidad: 60, seeds: null, notas: [], hist: []},
  bajo: {pista: "bajo", estilo: "rolling", densidad: 100, octava: 0, seed: null, notas: [], hist: []},
  sinte: {pista: "sec0", estilo: "clasico", densidad: 100, octava: 0, seed: null, notas: [], hist: []}};
const guardarLocal = () => { try { localStorage.setItem("taller:1", JSON.stringify(S)); } catch (e) { /* sin memoria del navegador */ } };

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

async function generarBeat(nueva) {
  const b = S.beat;
  const filas = SONIDOS.map(([nombre, n, papel]) => ({nombre, nota: n, papel: S.apagados.includes(n) ? "" : papel}));
  const r = await api("/api/estudio/bateria", {modo: "beat", kit: true, filas, estilo: b.estilo, compases: S.compases, cuantas: 1,
    densidad: b.densidad / 100, mismas: !nueva && b.seeds ? [b.seeds] : undefined});
  const clip = r.candidatas[0].clip;
  if (nueva && b.seeds) b.hist.push(b.seeds);
  b.seeds = clip.seeds; b.notas = clip.notas;
}
async function generarPista(t, nueva) {
  const ajustes = {estilo: t.estilo, densidad: t.densidad / 100};
  const r = await api("/api/estudio/generar", {motor: t.pista, compases: S.compases, ajustes, cuantas: 1,
    seeds: !nueva && t.seed ? [t.seed] : undefined});
  const c = r.candidatas[0];
  if (nueva && t.seed) t.hist.push(t.seed);
  t.seed = c.seed; t.notas = c.clip.notas;
}
const transponer = (t) => t.notas.map(([p, n, v, d]) => [p, Math.max(0, Math.min(127, n + 12 * t.octava)), v, d]);
const activos = () => S.beat.notas.filter((n) => !S.apagados.includes(n[1]));

async function escuchar() {
  if (!E.estado || !E.estado.activo) E.estado = await api("/api/estudio/modo", {activo: true});
  const junto = [S.bajo, S.sinte].filter((t) => arreglo.pistas.some((p) => p.id === t.pista)).map((t) => ({pista: t.pista, notas: transponer(t)}));
  await api("/api/estudio/escuchar", {pista: kit().id, notas: activos(), junto, compases: S.compases, desde: 0, pasos: S.compases * 16, loop: true, solo: true});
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

function tarjetaBeat() {
  const b = S.beat, mezcla = kit().mezcla_drum || {};
  const [dens, dv] = deslizador(b.densidad, 100, (v) => hacer(async () => { b.densidad = v; await generarBeat(false); }), "Densidad del beat", (v) => v + "%");
  const det = el("details", {open: S.abierto, ontoggle: (ev) => { S.abierto = ev.target.open; guardarLocal(); }},
    [el("summary", {textContent: "Sonidos y mixer del kit"}), el("p", {className: "mut", textContent: "● actúa en el beat · ○ no. El volumen cambia la fuerza de cada nota y vale para todo el tema. Toms, crash y FX todavía no entran en el beat: llegan con los fills."})]);
  for (const [nombre, n] of SONIDOS) {
    const on = !S.apagados.includes(n);
    const [vol, vv] = deslizador(mezcla[n] ?? 100, 150, async (v) => {
      try {
        const k = kit(); k.mezcla_drum = Object.assign({}, k.mezcla_drum, {[n]: v});
        await guardarArreglo(); if (sonando) await escuchar();
      } catch (e) { nota(e.message); }
    }, "Volumen " + nombre, (v) => v + "%");
    det.append(el("div", {className: "son"}, [boton(on ? "●" : "○", () => hacer(async () => {
      S.apagados = on ? [...S.apagados, n] : S.apagados.filter((x) => x !== n); await generarBeat(false);
    }), {title: on ? "Actúa" : "No actúa"}), el("span", {textContent: nombre}), vol, vv]));
  }
  return el("section", {className: "pista"}, [
    el("div", {className: "fila"}, [el("b", {textContent: "Beat · MC-101"}),
      selector(b.estilo, Object.keys(E.beats).map((k) => [k, k.replace(/_/g, " ")]), (v) => hacer(async () => { b.estilo = v; await generarBeat(false); }), "Estilo del beat"),
      boton("↶", () => hacer(async () => { b.seeds = b.hist.pop(); await generarBeat(false); }), {disabled: !b.hist.length, title: "Volver a la anterior"}),
      boton("Otra idea", () => hacer(() => generarBeat(true)), {className: "p"})]),
    el("div", {className: "fila"}, [el("span", {textContent: "Densidad"}), el("div", {style: "flex:1"}, [dens]), dv]),
    det]);
}
function tarjetaPista(t, titulo, estilos, motores) {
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
    el("div", {className: "fila"}, [el("span", {textContent: "Densidad"}), el("div", {style: "flex:1"}, [dens]), dv, el("span", {className: "mut", textContent: t.seed || ""})])]);
}
function pintar() {
  $("pistas").replaceChildren(tarjetaBeat(),
    tarjetaPista(S.bajo, "Bajo", [["rolling", "Rolling"], ["offbeat", "Offbeat"], ["galope", "Galope"]]),
    tarjetaPista(S.sinte, "Sinte", [["clasico", "Goa clásico"], ["psytrance", "Psytrance"], ["acido", "Ácido"], ["rolling", "Rolling"], ["arpegio3", "Arpegio"]],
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
  poner(kit().id, activos(), "Beat", "kit", S.beat.seeds && S.beat.seeds.bombo, 0);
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
    const g = JSON.parse(localStorage.getItem("taller:1") || "null");
    if (g) Object.assign(S, g);
  } catch (e) { /* sin memoria del navegador */ }
  try {
    await preparar();
    $("compases").value = S.compases;
    await generarBeat(!S.beat.seeds); await generarPista(S.bajo, !S.bajo.seed); await generarPista(S.sinte, !S.sinte.seed);
    guardarLocal(); pintar(); nota("Arma la escena y dale a Escuchar.");
  } catch (e) { nota(e.message); }
})();
