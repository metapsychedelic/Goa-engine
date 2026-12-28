"use strict";
// El celular: un player de tus proyectos y el setlist. La línea de tiempo es solo para mirar (y, si quieres, para saltar
// a una parte). Componer es en el Estudio, en el PC.

const V = {setlist: [], disponibles: [], tema: null, estado: null, cuando: localStorage.getItem("vivo:cuando") || "parte", lineas: {}, en: 0, firma: ""};
const $ = (id) => document.getElementById(id);
function el(tag, props = {}, hijos = []) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "style" && typeof v === "object") Object.assign(n.style, v);
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (k in n) n[k] = v;
    else n.setAttribute(k, v);
  }
  for (const h of [].concat(hijos)) if (h != null) n.append(h);
  return n;
}
let avisoT = null;
function aviso(txt, error) {
  const a = $("v-aviso");
  a.textContent = txt; a.hidden = false; a.classList.toggle("error", !!error);
  clearTimeout(avisoT); avisoT = setTimeout(() => { a.hidden = true; }, error ? 5000 : 2500);
}
async function api(url, datos) {
  const r = await fetch(url, datos === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(datos)});
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || `Error ${r.status}`);
  return j;
}
async function accion(datos) { try { aplicar(await api("/api/vivo/accion", datos)); } catch (e) { aviso(e.message, true); } }
const boton = (texto, onclick, o = {}) => el("button", Object.assign({type: "button", textContent: texto, onclick}, o));
const deDisco = (archivo) => V.disponibles.find((d) => d.archivo === archivo);
const nombreDe = (archivo) => (deDisco(archivo) || {}).nombre || archivo;

// ---- Lo que suena ----
function aplicar(e) {
  V.estado = e; V.en = performance.now();
  if (e.tema !== undefined) V.tema = e.tema;
  if (e.archivo) pideLinea(e.archivo);
  pintarAhora();
  const f = JSON.stringify([e.idx, e.archivo, e.mutes, V.tema && V.tema.nombre]);   // las listas solo se rehacen si cambió algo
  if (f !== V.firma) { V.firma = f; pintarListas(); }
}
async function pideLinea(archivo) {
  if (V.lineas[archivo]) return;
  V.lineas[archivo] = {};
  try { V.lineas[archivo] = Object.assign(await api("/api/vivo/linea?archivo=" + encodeURIComponent(archivo)), {lista: true}); } catch (e) { delete V.lineas[archivo]; }
}
const lineaDe = () => { const l = V.lineas[(V.estado || {}).archivo]; return l && l.lista ? l : null; };
function pintarAhora() {
  const e = V.estado || {}, t = V.tema, sig = V.setlist[(e.idx ?? -1) + 1], nsig = sig ? nombreDe(sig.archivo) : "";
  $("v-reloj").textContent = !e.activo ? "" : !e.reloj ? "Dale Play en la Circuit" : `${e.bpm ? e.bpm + " BPM · " : ""}${e.compas_parte || 1} de ${e.compases_parte || "?"}`;
  $("v-tema").textContent = t ? t.nombre : "Elige un proyecto";
  $("v-sub").textContent = t ? `${e.idx >= 0 ? `${e.idx + 1} de ${V.setlist.length} · ` : ""}${e.estado === "puente" ? "Puente" : (t.partes[e.parte] || {}).nombre || ""}` : "";
  $("v-sig").textContent = e.estado === "puente" ? `Puente: faltan ${e.puente ? e.puente.faltan : "?"} compases para ${nsig}` : e.siguiente ? `Al terminar la parte: puente a ${nsig}` : e.salto ? `Salta ${e.salto.cuando === "compas" ? "en el próximo compás" : "cuando termine esta parte"}. Toca la misma parte para cancelar.` : "";
  $("v-modo").textContent = e.activo ? "■ Parar" : "▶ Tocar"; $("v-modo").disabled = !t && !V.setlist.length;
  $("v-siguiente").disabled = !sig || !e.activo; $("v-siguiente").setAttribute("aria-pressed", e.siguiente ? "true" : "false");
  $("v-siguiente").textContent = e.siguiente ? "Cancelar" : sig ? `${nsig} ▶▶` : "Siguiente ▶▶";
  $("v-fin").checked = e.al_fin !== "repetir";
}
// ---- La línea de tiempo ----
const lienzo = (c) => { const r = Math.min(2, devicePixelRatio || 1), w = c.clientWidth, h = c.clientHeight; if (c.width !== (w * r | 0) || c.height !== (h * r | 0)) { c.width = w * r | 0; c.height = h * r | 0; } const g = c.getContext("2d"); g.setTransform(r, 0, 0, r, 0, 0); return [g, w, h]; };
const total = (l) => l.partes.reduce((n, p) => n + p.compases, 0);
function dibujaNotas(g, l, a, b, w, y0, h) {          // las pistas, una bajo otra, del paso `a` al `b`
  const px = w / (b - a), ph = h / l.filas.length;
  l.filas.forEach((f, i) => {
    if (!f.r) { let lo = 999, hi = -1; const alt = new Set(); for (let k = 1; k < f.n.length; k += 3) { lo = Math.min(lo, f.n[k]); hi = Math.max(hi, f.n[k]); alt.add(f.n[k]); } f.r = [lo, hi]; f.orden = f.tipo === "bat" ? [...alt].sort((x, y) => x - y) : null; }
    g.fillStyle = f.color; const y = y0 + i * ph;
    for (let k = 0; k < f.n.length; k += 3) {
      const t = f.n[k], n = f.n[k + 1], d = f.n[k + 2]; if (t + d < a) continue; if (t >= b) break;
      const u = f.tipo === "looper" ? .5 : f.orden ? f.orden.indexOf(n) / Math.max(1, f.orden.length - 1) : 1 - (n - f.r[0]) / Math.max(1, f.r[1] - f.r[0]);
      g.fillRect((t - a) * px, y + 2 + u * (ph - 6), Math.max(px < .5 ? 1 : 1.5, d * px - .4), px < 1 ? 1.4 : 2.4);
    }
  });
}
let fondo = null;                                     // la línea entera se dibuja una vez y encima va el cursor
function pinta() {
  requestAnimationFrame(pinta);
  if (document.hidden) return;
  const l = lineaDe(), e = V.estado || {}; $("v-linea").hidden = $("v-cerca").hidden = !l; if (!l) return;
  const [g, w, h] = lienzo($("v-lienzo")), tot = total(l), clave = [e.archivo, w, h].join();
  if (!fondo || fondo.clave !== clave) {
    const c = document.createElement("canvas"), r = Math.min(2, devicePixelRatio || 1); c.width = w * r; c.height = h * r; const q = c.getContext("2d"); q.scale(r, r); q.globalAlpha = .9;
    let x = 0; l.partes.forEach((p, i) => { const W = p.compases / tot * w; q.globalAlpha = 1; q.fillStyle = i % 2 ? "#17142b" : "#1d1936"; q.fillRect(x, 0, W, h); q.fillStyle = "#b9a6ff55"; q.fillRect(x, h - 3 - p.energia * 12, W - 1, 3 + p.energia * 12); x += W; });
    q.globalAlpha = .9; dibujaNotas(q, l, 0, tot * 16, w, 20, h - 38);
    x = 0; q.globalAlpha = 1; q.font = "12px sans-serif"; for (const p of l.partes) { const W = p.compases / tot * w; q.fillStyle = "#0b0a14"; q.fillRect(x, 0, 1, h); q.save(); q.beginPath(); q.rect(x, 0, W - 2, 18); q.clip(); q.fillStyle = "#e8e4f5"; q.fillText(p.nombre, x + 4, 13); q.restore(); x += W; }
    fondo = {clave, c};
  }
  g.clearRect(0, 0, w, h); g.drawImage(fondo.c, 0, 0, w, h);
  // Entre consulta y consulta el cursor sigue al tempo.
  const anda = e.corriendo && e.reloj, comp = (e.compas || 0) + (anda ? Math.min(1, (performance.now() - V.en) / 1000) * (e.bpm || l.bpm) / 240 : 0), ini = l.partes.slice(0, e.parte || 0).reduce((n, p) => n + p.compases, 0), parte = l.partes[e.parte || 0] || l.partes[0];
  g.strokeStyle = "#b9a6ff"; g.lineWidth = 2; g.strokeRect(ini / tot * w + 1, 1, parte.compases / tot * w - 2, h - 2);
  if (e.salto) { const d = e.salto.paso / 96; let a = 0; for (const p of l.partes) { if (a === d) { g.setLineDash([5, 4]); g.strokeStyle = "#f0c27a"; g.strokeRect(a / tot * w + 1, 1, p.compases / tot * w - 2, h - 2); g.setLineDash([]); } a += p.compases; } }
  g.fillStyle = "#fff"; g.fillRect(Math.min(w - 2, comp / tot * w), 0, 2, h);
  // Abajo, de cerca: los compases que vienen.
  const [q, w2, h2] = lienzo($("v-lienzo2")), ver = 8, a = Math.max(0, Math.min(tot - ver, comp - 1.5)); q.fillStyle = "#100e1c"; q.fillRect(0, 0, w2, h2);
  for (let c = Math.ceil(a); c < a + ver; c++) { q.fillStyle = c % 4 ? "#262338" : "#544d78"; q.fillRect((c - a) / ver * w2, 0, 1, h2); }
  let s = 0; q.font = "12px sans-serif"; for (const p of l.partes) { if (s >= a && s < a + ver) { q.fillStyle = "#f0c27a"; q.fillRect((s - a) / ver * w2, 0, 2, h2); q.fillText(p.nombre, (s - a) / ver * w2 + 6, 12); } s += p.compases; }
  dibujaNotas(q, l, a * 16, (a + ver) * 16, w2, 14, h2 - 14); q.fillStyle = "#fff"; q.fillRect((comp - a) / ver * w2, 0, 2, h2);
}
$("v-lienzo").addEventListener("click", (ev) => {
  const l = lineaDe(); if (!l || V.cuando === "no") return; const r = ev.currentTarget.getBoundingClientRect(), c = (ev.clientX - r.left) / r.width * total(l); let a = 0, k = 0;
  while (k < l.partes.length - 1 && a + l.partes[k].compases <= c) a += l.partes[k++].compases;
  const e = V.estado || {}; accion(e.salto && e.salto.paso === a * 96 ? {que: "cancelar_salto"} : {que: "parte", parte: k, cuando: V.cuando});
});

// ---- Setlist y proyectos ----
async function guardarSetlist() { try { V.setlist = (await api("/api/vivo/setlist", {setlist: V.setlist})).setlist; } catch (e) { aviso(e.message, true); } pintarListas(); pintarAhora(); }
function carga(texto, datos) { const e = V.estado || {}; if (e.activo && e.reloj && !confirm(`¿Cortar lo que suena y cargar «${texto}»?`)) return; accion(datos).then(() => aviso(`${texto}: listo${(V.estado || {}).reloj ? "" : ". Dale Play en la Circuit"}`)); }
function pintarListas() {
  const e = V.estado || {}, mover = (i, d) => { V.setlist.splice(i + d, 0, V.setlist.splice(i, 1)[0]); guardarSetlist(); };
  const abiertos = new Set([...document.querySelectorAll(".v-puente details[open]")].map((x) => +x.dataset.i));
  $("v-vacio").hidden = !!V.setlist.length;
  $("v-setlist").replaceChildren(...V.setlist.map((x, i) => {
    const d = deDisco(x.archivo) || {nombre: x.archivo + " (ya no está)"}, pistas = ((i === e.idx && V.tema ? V.tema.pistas : d.pistas) || []).filter((p) => p.tipo !== "looper"), ultimo = i === V.setlist.length - 1;
    const voz = (k) => el("select", {"aria-label": `Voz ${k + 1} del puente`, onchange: (ev) => { const v = x.puente.voces.slice(); v[k] = ev.target.value; x.puente.voces = v.filter(Boolean); guardarSetlist(); }}, [el("option", {value: "", textContent: "—"}), ...pistas.map((p) => el("option", {value: p.id, textContent: p.nombre, selected: x.puente.voces[k] === p.id}))]);
    const num = (c, ops, txt) => el("select", {"aria-label": txt, onchange: (ev) => { x.puente[c] = +ev.target.value; guardarSetlist(); }}, ops.map((n) => el("option", {value: n, textContent: `${n} compases`, selected: x.puente[c] === n})));
    const nomv = x.puente.voces.map((v) => (pistas.find((p) => p.id === v) || {}).nombre).filter(Boolean).join(" + ");
    const det = el("details", {open: abiertos.has(i)}, [el("summary", {textContent: `Puente: ${x.puente.compases ? `${x.puente.compases} compases${nomv ? " con " + nomv : " sin voces"}` : "directo"}`}), el("div", {className: "f"}, ["Siguen", voz(0), voz(1), "Repiten los últimos", num("material", [1, 2, 4, 8, 16], "Compases que se repiten"), "Durante", num("compases", [0, 2, 4, 8, 16, 32], "Cuánto dura")])]); det.dataset.i = i;
    return el("li", {className: i === e.idx ? "ahora" : ""}, [el("div", {className: "v-fila"}, [el("button", {type: "button", className: "n", onclick: () => carga(d.nombre, {que: "cargar", idx: i})}, [el("b", {textContent: `${i + 1}. ${d.nombre}`}), el("span", {className: "v-ayuda", textContent: d.bpm ? `${d.bpm} BPM · ${d.tonica || ""}${d.circuit_proyecto ? ` · Circuit ${d.circuit_proyecto}` : ""}` : ""})]),
      boton("↑", () => mover(i, -1), {disabled: !i, "aria-label": "Subir"}), boton("↓", () => mover(i, 1), {disabled: ultimo, "aria-label": "Bajar"}), boton("×", () => { V.setlist.splice(i, 1); guardarSetlist(); }, {"aria-label": "Quitar del setlist"})]), ultimo ? null : el("div", {className: "v-puente"}, [det])]);
  }));
  $("v-sin").hidden = !!V.disponibles.length;
  $("v-proyectos").replaceChildren(...V.disponibles.map((d) => el("div", {className: d.archivo === e.archivo ? "ahora" : ""}, [el("button", {type: "button", className: "n", "aria-label": `Tocar ${d.nombre}`, onclick: () => carga(d.nombre, {que: "tocar", archivo: d.archivo})}, [el("b", {textContent: d.nombre}), el("span", {className: "v-ayuda", textContent: `${d.bpm} BPM · ${d.tonica || ""} · ${d.compases} compases${(d.avisos || []).some((a) => a[0] === "error") ? " · revisar en el PC" : ""}`})]),
    boton("+", () => { V.setlist.push({archivo: d.archivo, puente: {voces: [], material: 4, compases: 8}}); guardarSetlist(); aviso(`${d.nombre} al setlist`); }, {title: "Agregar al setlist", "aria-label": `Agregar ${d.nombre} al setlist`})])));
  const t = V.tema, mutes = new Set(e.mutes || []); $("v-d-pistas").hidden = !t;
  $("v-pistas").replaceChildren(...(t ? t.pistas.map((p) => el("button", {type: "button", "aria-pressed": mutes.has(p.id) ? "true" : "false", style: {borderLeftColor: p.color || "#b9a6ff"}, textContent: p.nombre, onclick: () => accion({que: "mute", pista: p.id})})) : []));
  $("v-samples").replaceChildren(...(t ? t.pistas.filter((p) => p.tipo === "samples").flatMap((p) => p.slots.map((s, k) => s ? boton(`▶ ${s.replace(/\.wav$/i, "")}`, () => accion({que: "sample", pista: p.id, slot: k})) : null)).filter(Boolean) : []));
}
async function cargar() { const d = await api("/api/vivo"); V.setlist = d.setlist; V.disponibles = d.disponibles; V.firma = ""; V.lineas = {}; fondo = null; aplicar(Object.assign(d.estado, {tema: d.tema})); }
async function sondear() {
  if (!document.hidden) try { aplicar(await api("/api/vivo/estado")); } catch (_) { $("v-reloj").textContent = "Sin conexión con Yantra"; }
  setTimeout(sondear, V.estado && V.estado.corriendo ? 400 : 1000);
}
$("v-modo").onclick = async () => { const si = !(V.estado || {}).activo; try { aplicar(await api("/api/vivo/modo", {activo: si})); if (si) aviso((V.estado || {}).reloj ? "Entra en el próximo compás" : "Listo: dale Play en la Circuit"); } catch (e) { aviso(e.message, true); } };
$("v-panico").onclick = () => accion({que: "panico"});
$("v-siguiente").onclick = () => accion({que: "siguiente", si: !(V.estado || {}).siguiente});
$("v-fin").onchange = (ev) => accion({que: "al_fin", modo: ev.target.checked ? "siguiente" : "repetir"});
const cuando = () => { for (const x of document.querySelectorAll(".v-cuando button")) x.setAttribute("aria-pressed", x.dataset.cuando === V.cuando ? "true" : "false"); };
for (const b of document.querySelectorAll(".v-cuando button")) b.onclick = () => { V.cuando = b.dataset.cuando; localStorage.setItem("vivo:cuando", V.cuando); cuando(); };
cuando();
document.addEventListener("visibilitychange", () => { if (!document.hidden) cargar().catch(() => {}); });   // al volver, lo que guardaste en el PC ya está
cargar().then(sondear).catch((e) => aviso("No pude cargar el player: " + e.message, true));
requestAnimationFrame(pinta);
