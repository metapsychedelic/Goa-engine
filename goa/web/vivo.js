"use strict";
// Yantra Vivo (etapa 6 de la beta): el celular toca los temas exportados del Estudio, con setlist y puentes.

const V = {setlist: [], disponibles: [], tema: null, estado: null, cuando: localStorage.getItem("vivo:cuando") || "parte", pistasDe: {}};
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
async function accion(datos) {
  try { aplicar(await api("/api/vivo/accion", datos)); } catch (e) { aviso(e.message, true); }
}

function aplicar(e) {
  V.estado = e;
  if (e.tema !== undefined) V.tema = e.tema;
  pintarAhora();
}

function pintarAhora() {
  const e = V.estado || {}, t = V.tema;
  $("v-modo").checked = !!e.activo;
  $("v-reloj").textContent = !e.reloj ? "Parado · dale Play en la maestra" : `${e.bpm ? e.bpm + " BPM · " : ""}compás ${e.compas_parte || 1} de ${e.compases_parte || "?"}`;
  $("v-tema").textContent = t ? t.nombre : "Sin tema";
  $("v-sub").textContent = t ? `${e.idx + 1} de ${V.setlist.length} · ${e.estado === "puente" ? "Puente" : (t.partes[e.parte] || {}).nombre || ""}` : "Arma el setlist abajo y prende el vivo";
  const sig = V.setlist[(e.idx ?? -1) + 1];
  const nombreSig = sig ? ((V.disponibles.find((d) => d.archivo === sig.archivo) || {}).nombre || sig.archivo) : null;
  $("v-sig").textContent = e.estado === "puente" ? `Puente: faltan ${e.puente ? e.puente.faltan : "?"} compases → ${nombreSig || ""}`
    : e.siguiente ? `Al terminar la parte: puente a ${nombreSig}` : e.salto ? `Salta a la parte en ${e.salto.cuando === "compas" ? "el próximo compás" : "el final de la parte"}` : "";
  $("v-siguiente").disabled = !sig;
  $("v-siguiente").setAttribute("aria-pressed", e.siguiente ? "true" : "false");
  $("v-siguiente").textContent = e.siguiente ? "Cancelar el paso al siguiente" : sig ? `Siguiente: ${nombreSig} ▶` : "Último tema del setlist";
  $("v-fin").checked = e.al_fin !== "repetir";
  // Partes
  const fins = [];
  let acum = 0;
  for (const p of (t ? t.partes : [])) { fins.push([acum, p.compases]); acum += p.compases; }
  $("v-partes").replaceChildren(...(t ? t.partes.map((p, k) => {
    const ahora = k === e.parte && e.estado !== "puente";
    const cola = e.salto && e.salto.paso === fins[k][0] * 96;
    return el("button", {type: "button", className: (ahora ? "ahora" : "") + (cola ? " cola" : ""), onclick: () => accion({que: "parte", parte: k, cuando: V.cuando})}, [
      el("span", {textContent: `${k + 1}. ${p.nombre}`}), el("small", {textContent: `${p.compases} c`}),
      ahora ? el("i", {style: {width: `${Math.min(100, ((e.compas_parte || 1) - 1) / p.compases * 100)}%`}}) : null]);
  }) : []));
  // Pistas y samples
  const mutes = new Set(e.mutes || []);
  $("v-pistas").replaceChildren(...(t ? t.pistas.map((p) => el("button", {type: "button", "aria-pressed": mutes.has(p.id) ? "true" : "false",
    style: {borderLeftColor: p.color || "#b9a6ff"}, textContent: p.nombre, onclick: () => accion({que: "mute", pista: p.id})})) : []));
  $("v-samples").replaceChildren(...(t ? t.pistas.filter((p) => p.tipo === "samples").flatMap((p) => p.slots.map((s, k) => s ? el("button", {type: "button",
    textContent: `▶ ${s.replace(/\.wav$/i, "")}`, onclick: () => accion({que: "sample", pista: p.id, slot: k})}) : null)) : []));
  pintarSetlist();
}

async function guardarSetlist() {
  try { V.setlist = (await api("/api/vivo/setlist", {setlist: V.setlist})).setlist; } catch (e) { aviso(e.message, true); }
  pintarAhora();
}

async function pistasDe(archivo) {
  // Las pistas de un tema del setlist (para elegir las voces del puente): las da el tema cuando suena;
  // para los otros, se piden una vez al cargarlo.
  if (!V.pistasDe[archivo]) {
    const d = V.disponibles.find((x) => x.archivo === archivo);
    V.pistasDe[archivo] = d && d.pistas ? d.pistas : null;
  }
  return V.pistasDe[archivo];
}

function pintarSetlist() {
  const e = V.estado || {};
  $("v-setlist").replaceChildren(...V.setlist.map((x, i) => {
    const d = V.disponibles.find((y) => y.archivo === x.archivo) || {nombre: x.archivo + " (no está exportado)"};
    const pistas = (i === e.idx && V.tema ? V.tema.pistas : d.pistas) || [];
    const ultimo = i === V.setlist.length - 1;
    const voz = (k) => el("select", {"aria-label": `Voz ${k + 1} del puente`, onchange: (ev) => {
      const v = x.puente.voces.slice(); v[k] = ev.target.value; x.puente.voces = v.filter(Boolean); guardarSetlist(); }},
    [el("option", {value: "", textContent: "—"}), ...pistas.filter((p) => p.tipo !== "looper").map((p) => el("option", {value: p.id, textContent: p.nombre, selected: x.puente.voces[k] === p.id}))]);
    const num = (clave, opciones, txt) => el("select", {"aria-label": txt, onchange: (ev) => { x.puente[clave] = parseInt(ev.target.value); guardarSetlist(); }},
      opciones.map((n) => el("option", {value: n, textContent: `${n} c`, selected: x.puente[clave] === n})));
    return el("li", {className: i === e.idx ? "ahora" : ""}, [
      el("div", {className: "v-fila"}, [el("b", {textContent: `${i + 1}. ${d.nombre}`}),
        el("span", {className: "v-ayuda", textContent: d.bpm ? `${d.bpm} BPM${d.circuit_proyecto ? ` · Circuit ${d.circuit_proyecto}` : ""}` : ""}),
        el("button", {type: "button", textContent: "Tocar", title: "Cargarlo ya (sin puente)", onclick: () => {
          if (e.reloj && !confirm(`¿Cortar y cargar «${d.nombre}» ya?`)) return;
          accion({que: "cargar", idx: i});
        }}),
        el("button", {type: "button", textContent: "↑", disabled: i === 0, onclick: () => { V.setlist.splice(i - 1, 0, V.setlist.splice(i, 1)[0]); guardarSetlist(); }}),
        el("button", {type: "button", textContent: "↓", disabled: ultimo, onclick: () => { V.setlist.splice(i + 1, 0, V.setlist.splice(i, 1)[0]); guardarSetlist(); }}),
        el("button", {type: "button", textContent: "×", onclick: () => { V.setlist.splice(i, 1); guardarSetlist(); }})]),
      ultimo ? null : el("div", {className: "v-puente"}, ["Puente:", voz(0), "+", voz(1), "repite", num("material", [1, 2, 4, 8, 16], "Compases del final que se repiten"),
        "durante", num("compases", [0, 2, 4, 8, 16, 32], "Cuánto dura el puente")])]);
  }));
  const sel = $("v-disponibles");
  sel.replaceChildren(...V.disponibles.map((d) => el("option", {value: d.archivo, textContent: `${d.nombre} · ${d.compases} c`})));
}

async function cargar() {
  const d = await api("/api/vivo");
  V.setlist = d.setlist; V.disponibles = d.disponibles; V.tema = d.tema;
  aplicar(Object.assign(d.estado, {tema: d.tema}));
}

async function sondear() {
  try { aplicar(await api("/api/vivo/estado")); } catch (_) { $("v-reloj").textContent = "Sin conexión con Yantra"; }
  setTimeout(sondear, V.estado && V.estado.corriendo ? 250 : 900);
}

function iniciar() {
  $("v-modo").onchange = async (ev) => {
    try { aplicar(await api("/api/vivo/modo", {activo: ev.target.checked})); aviso(ev.target.checked ? "Vivo prendido: toca el setlist" : "Vivo apagado"); }
    catch (e) { aviso(e.message, true); ev.target.checked = !ev.target.checked; }
  };
  $("v-panico").onclick = () => accion({que: "panico"});
  $("v-siguiente").onclick = () => accion({que: "siguiente", si: !(V.estado || {}).siguiente});
  $("v-fin").onchange = (ev) => accion({que: "al_fin", modo: ev.target.checked ? "siguiente" : "repetir"});
  for (const b of document.querySelectorAll(".v-cuando button")) {
    b.setAttribute("aria-pressed", b.dataset.cuando === V.cuando ? "true" : "false");
    b.onclick = () => {
      V.cuando = b.dataset.cuando; localStorage.setItem("vivo:cuando", V.cuando);
      for (const x of document.querySelectorAll(".v-cuando button")) x.setAttribute("aria-pressed", x === b ? "true" : "false");
    };
  }
  $("v-agregar").onclick = () => {
    const a = $("v-disponibles").value;
    if (!a) return aviso("Primero exporta temas desde el Estudio", true);
    V.setlist.push({archivo: a, puente: {voces: [], material: 4, compases: 8}});
    guardarSetlist();
  };
  cargar().then(sondear).catch((e) => aviso("No pude cargar el vivo: " + e.message, true));
}
iniciar();
