"use strict";
// Yantra Estudio (etapa 1): la línea de tiempo del tema para el PC. El arreglo vive en la
// Raspberry (estudio.json); esta página lo edita entero y lo manda en cada cambio.

const COLOR_TIPO = {intro: "#3f5a66", intro_bombo: "#3f5a66", build: "#4a4878", groove: "#4a4878", rise: "#7a5a40",
  climax: "#7f3f5c", drop: "#7f3f5c", break: "#3f6656", bajada: "#3f6656", outro: "#3f4a5c"};
const COLORES = ["#b9a6ff", "#8fb8ff", "#f0a46b", "#7fd1c0", "#d9c27a", "#e58fb8", "#a7adc2", "#c7e07f"];
const TPC = 96;   // pulsos por compás

const E = {arreglo: null, motores: [], partesTema: [], salidas: [], estado: null,
  zoom: 28, sel: null, historia: [], guardando: null, arrastre: null,
  buscar: "", filtro: "todos", cerrados: new Set(JSON.parse(localStorage.getItem("estudio:cerrados") || "[]"))};
const FILTROS = [["todos", "Todos"], ["usados", "En el tema"], ["sin_usar", "Sin usar"], ["fav", "★"]];

const $ = (id) => document.getElementById(id);
function el(tag, props = {}, hijos = []) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "style" && typeof v === "object") Object.assign(n.style, v);
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (k in n && k !== "list") n[k] = v;
    else n.setAttribute(k, v);
  }
  for (const h of [].concat(hijos)) if (h != null) n.append(h);
  return n;
}
const id = (p) => p + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);

let avisoT = null;
function aviso(txt, error) {
  const a = $("es-aviso");
  a.textContent = txt; a.className = "es-aviso ver" + (error ? " error" : "");
  clearTimeout(avisoT); avisoT = setTimeout(() => { a.className = "es-aviso"; }, error ? 4000 : 2200);
}

async function api(ruta, datos) {
  const r = await fetch(ruta, datos === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(datos)});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || `Error ${r.status}`);
  return j;
}

// --- Guardar y deshacer ---

function cambio(fn) {
  E.historia.push(JSON.stringify(E.arreglo));
  if (E.historia.length > 80) E.historia.shift();
  fn(E.arreglo);
  pintar();
  guardar();
}
function guardar() {
  clearTimeout(E.guardando);
  E.guardando = setTimeout(async () => {
    try { await api("/api/estudio", {arreglo: E.arreglo}); }
    catch (e) { aviso("No se guardó: " + e.message, true); }
  }, 350);
}
function deshacer() {
  const prev = E.historia.pop();
  if (!prev) return aviso("Nada que deshacer");
  E.arreglo = JSON.parse(prev);
  if (E.sel && !E.arreglo.regiones.some((r) => r.id === E.sel)) E.sel = null;
  pintar(); guardar();
}

// --- Medidas ---

const totalCompases = () => {
  const a = E.arreglo;
  const partes = a.partes.reduce((s, p) => s + p.compases, 0);
  const fin = a.regiones.reduce((m, r) => Math.max(m, r.inicio + r.largo), 0);
  return Math.max(partes, fin) + 16;
};
const px = (compases) => compases * E.zoom;
const anchoCab = () => parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--cab")) || 240;

// Tramos callados de una región, en pasos desde su inicio (como estudio.silencios_de):
// [a, b, tipo] con tipo "mano" (pintado), "fin" (calla al final) o "pista" (antes del cambio de parte).
function silenciosRegion(r, p) {
  const largo = r.largo * 16, res = (r.silencios || []).map(([a, b]) => [a, b, "mano"]);
  if (r.calla_fin) res.push([Math.max(0, largo - r.calla_fin), largo, "fin"]);
  if (p.calla_antes) {
    let x = 0;
    for (const parte of E.arreglo.partes) {
      x += parte.compases;
      if (x > r.inicio && x <= r.inicio + r.largo) res.push([Math.max(0, (x - r.inicio) * 16 - p.calla_antes), (x - r.inicio) * 16, "pista"]);
    }
  }
  return res;
}

// --- Dibujo de notas (SVG en data URL, para el fondo de las regiones y el banco) ---

const cacheSvg = {};
function svgClip(clip, alto) {
  const clave = clip.nombre + "|" + clip.compases + "|" + clip.notas.length + "|" + alto + "|" + (clip.notas[0] || []).join(",");
  if (cacheSvg[clave]) return cacheSvg[clave];
  const ancho = clip.compases * TPC;
  let lo = 127, hi = 0;
  for (const n of clip.notas) { lo = Math.min(lo, n[1]); hi = Math.max(hi, n[1]); }
  if (lo > hi) { lo = 48; hi = 72; }
  const rango = Math.max(12, hi - lo + 1), h = alto / rango;
  let rects = "";
  for (const [t, n, v, d] of clip.notas) {
    const y = (hi - n) * h;
    rects += `<rect x="${t}" y="${y.toFixed(1)}" width="${Math.max(2, d - 1)}" height="${Math.max(1.5, h - 0.5).toFixed(1)}" fill="white" fill-opacity="${(0.45 + v / 254).toFixed(2)}"/>`;
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${ancho} ${alto}" preserveAspectRatio="none">${rects}</svg>`;
  return (cacheSvg[clave] = `url("data:image/svg+xml,${encodeURIComponent(svg)}")`);
}

// --- Pintar ---

function pintar() {
  const a = E.arreglo;
  const total = totalCompases();
  const anchoCarril = px(total);
  $("es-lienzo").style.width = (anchoCab() + anchoCarril) + "px";
  pintarRegla(anchoCarril);
  pintarPistas(anchoCarril);
  pintarClips();
  pintarInspector();
  $("es-loop").setAttribute("aria-pressed", a.loop.activo ? "true" : "false");
  $("es-sub").textContent = `${a.partes.length} partes · ${a.partes.reduce((s, p) => s + p.compases, 0)} compases · ${a.regiones.length} regiones`;
  pintarCursor();
}

function pintarRegla(ancho) {
  const r = $("es-regla");
  r.style.width = ancho + "px";
  r.replaceChildren();
  let x = 0;
  for (const p of E.arreglo.partes) {
    r.append(el("div", {className: "es-parte", title: `${p.nombre} · ${p.compases} compases`,
      style: {left: px(x) + "px", width: (px(p.compases) - 2) + "px", background: COLOR_TIPO[p.tipo] || "#4a4878"},
      textContent: p.nombre}));
    x += p.compases;
  }
  const paso = E.zoom >= 20 ? 4 : E.zoom >= 10 ? 8 : 16;
  for (let c = 0; c < totalCompases(); c += paso) {
    r.append(el("div", {className: "es-compas", style: {left: px(c) + "px"}, textContent: String(c + 1)}));
  }
  const lp = E.arreglo.loop;
  r.append(el("div", {className: "es-loopzona" + (lp.activo ? "" : " apagado"), style: {left: px(lp.desde) + "px", width: px(lp.hasta - lp.desde) + "px"}}));
  r.append(el("div", {className: "es-cue", title: "Aquí parte el Play", style: {left: px(E.arreglo.desde) + "px"}}));
}

function inicioPartes() {
  const res = []; let x = 0;
  for (const p of E.arreglo.partes) { res.push(x); x += p.compases; }
  return res;
}

function pintarPistas(ancho) {
  const cont = $("es-pistas");
  cont.replaceChildren();
  const cortes = inicioPartes();
  for (const p of E.arreglo.pistas) {
    const carril = el("div", {className: "es-carril", style: {width: ancho + "px"}});
    for (let c = 0; c < totalCompases(); c += 4) {
      carril.append(el("div", {className: "es-grilla" + (cortes.includes(c) ? " parte" : ""), style: {left: px(c) + "px"}}));
    }
    for (const c of cortes) if (c % 4) carril.append(el("div", {className: "es-grilla parte", style: {left: px(c) + "px"}}));
    for (const r of E.arreglo.regiones.filter((r) => r.pista === p.id)) carril.append(nodoRegion(r, p));
    carril.addEventListener("dragover", (ev) => { ev.preventDefault(); carril.classList.add("drop"); });
    carril.addEventListener("dragleave", () => carril.classList.remove("drop"));
    carril.addEventListener("drop", (ev) => {
      ev.preventDefault(); carril.classList.remove("drop");
      const cid = ev.dataTransfer.getData("text/clip");
      const clip = E.arreglo.clips[cid];
      if (!clip) return;
      const inicio = Math.max(0, Math.floor((ev.clientX - carril.getBoundingClientRect().left) / E.zoom));
      const rid = id("r");
      cambio((a) => a.regiones.push({id: rid, pista: p.id, clip: cid, inicio, largo: clip.compases, transponer: 0, calla_fin: 0, silencios: []}));
      E.sel = rid; pintar();
    });
    cont.append(el("div", {className: "es-fila"}, [cabPista(p), carril]));
  }
}

function cabPista(p) {
  const salidas = Array.from(new Set([...E.salidas, p.salida]));
  const sel = el("select", {title: "Máquina (salida)", onchange: (ev) => cambio(() => { p.salida = ev.target.value; })},
    salidas.map((s) => el("option", {value: s, textContent: s, selected: s === p.salida})));
  const canal = el("select", {className: "canal", title: "Canal MIDI", onchange: (ev) => cambio(() => { p.canal = parseInt(ev.target.value); })},
    Array.from({length: 16}, (_, i) => el("option", {value: i + 1, textContent: `ch ${i + 1}`, selected: i + 1 === p.canal})));
  return el("div", {className: "es-cab"}, [
    el("div", {className: "nombre"}, [el("i", {style: {background: p.color}}),
      el("input", {value: p.nombre, "aria-label": "Nombre de la pista", onchange: (ev) => cambio(() => { p.nombre = ev.target.value.slice(0, 40); })}),
      el("button", {type: "button", title: "Borrar la pista", style: {minHeight: "22px", width: "24px", padding: 0}, textContent: "×",
        onclick: () => {
          const n = E.arreglo.regiones.filter((r) => r.pista === p.id).length;
          if (n && !confirm(`La pista «${p.nombre}» tiene ${n} regiones. ¿Borrarla con todo?`)) return;
          cambio((a) => { a.pistas = a.pistas.filter((x) => x !== p); a.regiones = a.regiones.filter((r) => r.pista !== p.id); });
        }})]),
    el("div", {className: "ms"}, [
      el("button", {type: "button", textContent: "M", title: "Mute", "aria-pressed": p.mute ? "true" : "false", onclick: () => cambio(() => { p.mute = !p.mute; })}),
      el("button", {type: "button", textContent: "S", title: "Solo", "aria-pressed": p.solo ? "true" : "false", onclick: () => cambio(() => { p.solo = !p.solo; })}),
      sel, canal]),
    el("label", {className: "antes", title: "Calla los últimos pasos antes de cada cambio de parte (deja sonar el fill)"}, ["Calla antes del cambio",
      el("select", {onchange: (ev) => cambio(() => { p.calla_antes = parseInt(ev.target.value); })},
        [0, 2, 4, 8, 16].map((n) => el("option", {value: n, textContent: n ? `${n} pasos` : "no", selected: (p.calla_antes || 0) === n})))])]);
}

function nodoRegion(r, p) {
  const clip = E.arreglo.clips[r.clip];
  const n = el("div", {className: "es-region" + (E.sel === r.id ? " sel" : ""),
    style: {left: px(r.inicio) + "px", width: (px(r.largo) - 2) + "px", borderColor: p.color, background: p.color + "30",
      backgroundImage: svgClip(clip, 40), backgroundSize: `${px(clip.compases)}px 40px`},
    title: `${clip.nombre} · compás ${r.inicio + 1} · ${r.largo} compases`}, [
    el("div", {className: "rt", textContent: clip.nombre}),
    r.transponer ? el("div", {className: "tr", textContent: (r.transponer > 0 ? "+" : "") + r.transponer}) : null,
    ...silenciosRegion(r, p).map(([a, b, tipo]) => el("div", {className: "es-silencio" + (tipo === "pista" ? " pista" : ""),
      style: {left: (a * E.zoom / 16) + "px", width: ((b - a) * E.zoom / 16) + "px"}})),
    el("div", {className: "borde"})]);
  n.addEventListener("pointerdown", (ev) => empezarArrastre(ev, r, n));
  return n;
}

// Arrastrar: mover (cuerpo), alargar (borde), Alt = duplicar. Ajusta a compases enteros.
function empezarArrastre(ev, r, nodo) {
  if (ev.button !== 0) return;
  ev.preventDefault();
  E.sel = r.id;
  if (ev.shiftKey) return pintarSilencio(ev, r, nodo);
  const modo = ev.target.classList.contains("borde") ? "largo" : "mover";
  const antes = JSON.stringify(E.arreglo);
  let region = r;
  if (ev.altKey && modo === "mover") {
    region = Object.assign({}, r, {id: id("r"), silencios: (r.silencios || []).map((z) => z.slice())});
    E.arreglo.regiones.push(region);
    E.sel = region.id;
  }
  const x0 = ev.clientX, inicio0 = region.inicio, largo0 = region.largo;
  const pistas = E.arreglo.pistas;
  const filas = Array.from($("es-pistas").children);
  let movio = region !== r;
  const mover = (e) => {
    const d = Math.round((e.clientX - x0) / E.zoom);
    if (modo === "largo") region.largo = Math.max(1, largo0 + d);
    else {
      region.inicio = Math.max(0, inicio0 + d);
      const fila = filas.findIndex((f) => { const b = f.getBoundingClientRect(); return e.clientY >= b.top && e.clientY < b.bottom; });
      if (fila >= 0) region.pista = pistas[fila].id;
    }
    movio = true;
    pintar();
  };
  const soltar = () => {
    window.removeEventListener("pointermove", mover);
    window.removeEventListener("pointerup", soltar);
    if (movio) { E.historia.push(antes); guardar(); }
    pintar();
  };
  window.addEventListener("pointermove", mover);
  window.addEventListener("pointerup", soltar);
  pintar();
}

function grupoDe(c) {
  const mid = c.motor || (c.origen || "").split("@")[0];
  const m = E.motores.find((x) => x.id === mid);
  return {id: mid || "otros", nombre: m ? m.nombre : mid ? mid : "Otros"};
}
function colorGrupo(gid) {
  const p = E.arreglo.pistas.find((x) => x.id === gid);
  return p ? p.color : "#a7adc2";
}

// Shift + arrastrar sobre una región: calla ese tramo (por pasos). Shift + clic en un tramo pintado lo quita.
function pintarSilencio(ev, r, nodo) {
  const b = nodo.getBoundingClientRect();
  const paso = (x) => Math.max(0, Math.min(r.largo * 16, Math.round((x - b.left) / (E.zoom / 16))));
  const p0 = paso(ev.clientX);
  const antes = JSON.stringify(E.arreglo);
  let p1 = p0;
  const marca = el("div", {className: "es-silencio", style: {left: (p0 * E.zoom / 16) + "px", width: "0px"}});
  nodo.append(marca);
  const mover = (e) => {
    p1 = paso(e.clientX);
    marca.style.left = (Math.min(p0, p1) * E.zoom / 16) + "px";
    marca.style.width = (Math.abs(p1 - p0) * E.zoom / 16) + "px";
  };
  const soltar = () => {
    window.removeEventListener("pointermove", mover);
    window.removeEventListener("pointerup", soltar);
    const a = Math.min(p0, p1), z = Math.max(p0, p1);
    r.silencios = r.silencios || [];
    if (z > a) r.silencios.push([a, z]);
    else {   // un clic: quita el tramo pintado que esté ahí
      const i = r.silencios.findIndex(([x, y]) => x <= a && a < y);
      if (i < 0) { pintar(); return; }
      r.silencios.splice(i, 1);
    }
    r.silencios = unirTramos(r.silencios);
    E.historia.push(antes); guardar(); pintar();
  };
  window.addEventListener("pointermove", mover);
  window.addEventListener("pointerup", soltar);
}

function unirTramos(lista) {
  const res = [];
  for (const [a, b] of lista.slice().sort((x, y) => x[0] - y[0])) {
    const u = res[res.length - 1];
    if (u && a <= u[1]) u[1] = Math.max(u[1], b); else res.push([a, b]);
  }
  return res;
}

function pintarClips() {
  const cont = $("es-clips");
  cont.replaceChildren();
  $("es-filtros").replaceChildren(...FILTROS.map(([k, t]) => el("button", {type: "button", textContent: t, "aria-pressed": E.filtro === k ? "true" : "false",
    onclick: () => { E.filtro = k; pintarClips(); }})));
  const usos = {};
  for (const r of E.arreglo.regiones) usos[r.clip] = (usos[r.clip] || 0) + 1;
  const selClip = (E.arreglo.regiones.find((r) => r.id === E.sel) || {}).clip;
  const q = E.buscar.trim().toLowerCase();
  const ids = Object.keys(E.arreglo.clips).reverse().filter((cid) => {
    const c = E.arreglo.clips[cid];
    if (E.filtro === "usados" && !usos[cid]) return false;
    if (E.filtro === "sin_usar" && usos[cid]) return false;
    if (E.filtro === "fav" && !c.fav) return false;
    return !q || [c.nombre, c.estilo, c.parte, c.seed, grupoDe(c).nombre].join(" ").toLowerCase().includes(q);
  });
  const total = Object.keys(E.arreglo.clips).length;
  $("es-limpiar").hidden = !Object.keys(E.arreglo.clips).some((cid) => !usos[cid] && !E.arreglo.clips[cid].fav);
  if (!ids.length) {
    cont.append(el("p", {className: "es-ayuda", textContent: total ? "Ningún clip con ese filtro." : "Todavía no hay clips: captura uno arriba."}));
    return;
  }
  const grupos = new Map();
  for (const cid of ids) {
    const g = grupoDe(E.arreglo.clips[cid]);
    if (!grupos.has(g.id)) grupos.set(g.id, {nombre: g.nombre, ids: []});
    grupos.get(g.id).ids.push(cid);
  }
  for (const [gid, g] of grupos) {
    const cerrado = E.cerrados.has(gid) && !q;
    const caja = el("div", {className: "es-grupo"}, [
      el("button", {type: "button", "aria-expanded": cerrado ? "false" : "true", onclick: () => {
        if (E.cerrados.has(gid)) E.cerrados.delete(gid); else E.cerrados.add(gid);
        localStorage.setItem("estudio:cerrados", JSON.stringify([...E.cerrados]));
        pintarClips();
      }}, [el("span", {className: "fl", textContent: cerrado ? "▸" : "▾"}), el("i", {style: {background: colorGrupo(gid)}}),
        el("span", {textContent: g.nombre}), el("span", {className: "n", textContent: String(g.ids.length)})])]);
    if (!cerrado) for (const cid of g.ids) caja.append(nodoClip(cid, usos[cid] || 0, cid === selClip));
    cont.append(caja);
  }
}

function nodoClip(cid, usos, marcado) {
  const c = E.arreglo.clips[cid];
  const meta = [`${c.compases} c`, `${c.notas.length} notas`, c.seed ? `seed ${c.seed}` : "", usos ? `en ${usos}` : ""].filter(Boolean).join(" · ");
  const nodo = el("div", {className: "es-clip" + (usos ? " usado" : "") + (marcado ? " marcado" : ""), draggable: true,
    title: [c.nombre, c.parte && `Parte: ${c.parte}`, c.seed && `Seed: ${c.seed}`].filter(Boolean).join("\n")}, [
    el("div", {className: "fila"}, [
      el("button", {type: "button", className: "estrella", textContent: c.fav ? "★" : "☆", "aria-pressed": c.fav ? "true" : "false",
        "aria-label": c.fav ? "Quitar de guardados" : "Guardar (no se limpia)", onclick: () => cambio(() => { c.fav = !c.fav; })}),
      el("span", {className: "nombre", textContent: c.nombre}),
      el("button", {type: "button", textContent: "×", title: "Borrar el clip", onclick: () => {
        if (usos && !confirm(`El clip se usa en ${usos} regiones. ¿Borrarlo con ellas?`)) return;
        cambio((a) => { delete a.clips[cid]; a.regiones = a.regiones.filter((r) => r.clip !== cid); });
      }})]),
    el("div", {className: "mini", style: {backgroundImage: svgClip(c, 18)}}),
    el("div", {className: "meta", textContent: meta})]);
  nodo.addEventListener("dragstart", (ev) => { ev.dataTransfer.setData("text/clip", cid); ev.dataTransfer.effectAllowed = "copy"; });
  nodo.addEventListener("dblclick", () => {
    const n = prompt("Nombre del clip", c.nombre);
    if (n) cambio(() => { c.nombre = n.slice(0, 48); });
  });
  return nodo;
}

function pintarInspector() {
  const ins = $("es-inspector");
  const r = E.arreglo.regiones.find((x) => x.id === E.sel);
  if (!r) {
    ins.replaceChildren(el("p", {className: "es-ayuda", textContent: "Elige una región para ver sus notas. Arrastra para moverla, el borde derecho para alargarla, Alt + arrastrar para duplicarla, Shift + arrastrar para callar un tramo, Supr para borrarla."}));
    return;
  }
  const clip = E.arreglo.clips[r.clip];
  const fila = (txt, valor, menos, mas) => el("div", {className: "fila"}, [el("span", {textContent: txt}),
    el("button", {type: "button", textContent: "−", onclick: menos}), el("b", {textContent: valor}), el("button", {type: "button", textContent: "+", onclick: mas})]);
  const datos = el("div", {className: "datos"}, [
    el("b", {textContent: clip.nombre}),
    fila("Empieza", `c. ${r.inicio + 1}`, () => cambio(() => { r.inicio = Math.max(0, r.inicio - 1); }), () => cambio(() => { r.inicio += 1; })),
    fila("Largo", `${r.largo}`, () => cambio(() => { r.largo = Math.max(1, r.largo - 1); }), () => cambio(() => { r.largo += 1; })),
    fila("Transponer", `${r.transponer > 0 ? "+" : ""}${r.transponer}`, () => cambio(() => { r.transponer = Math.max(-24, r.transponer - 1); }), () => cambio(() => { r.transponer = Math.min(24, r.transponer + 1); })),
    el("div", {className: "fila"}, [el("span", {textContent: "Calla al final"}),
      el("div", {className: "chips"}, [0, 2, 4, 8, 16].map((n) => el("button", {type: "button", textContent: n ? `${n}` : "no",
        title: n ? `Calla los últimos ${n} pasos de la región` : "Suena hasta el final", "aria-pressed": (r.calla_fin || 0) === n ? "true" : "false",
        onclick: () => cambio(() => { r.calla_fin = n; })})))]),
    el("div", {className: "zonas"}, (r.silencios || []).length
      ? [el("span", {textContent: "Callado:"}), ...r.silencios.map(([a, b], i) => el("button", {type: "button", title: "Quitar este silencio",
          textContent: `${pasoTexto(a)}–${pasoTexto(b - 1)} ×`, onclick: () => cambio(() => { r.silencios.splice(i, 1); })}))]
      : [el("span", {textContent: "Shift + arrastrar sobre la región calla un tramo"})]),
    el("div", {className: "fila"}, [
      el("button", {type: "button", textContent: "Duplicar después", onclick: () => {
        const nueva = Object.assign({}, r, {id: id("r"), inicio: r.inicio + r.largo, silencios: (r.silencios || []).map((z) => z.slice())});
        cambio((a) => a.regiones.push(nueva)); E.sel = nueva.id; pintar();
      }}),
      el("button", {type: "button", textContent: "Borrar", onclick: borrarSel})])]);
  const roll = el("div", {className: "roll"});
  roll.style.backgroundImage = svgClip(clip, 180);
  roll.style.backgroundRepeat = "no-repeat";
  roll.style.backgroundSize = "100% 100%";
  for (let c = 1; c < clip.compases; c++) roll.append(el("div", {className: "es-grilla parte", style: {left: (100 * c / clip.compases) + "%"}}));
  ins.replaceChildren(datos, roll);
}

// Paso dentro de la región → «compás.paso» (1.1 = primer paso).
const pasoTexto = (p) => `${Math.floor(p / 16) + 1}.${(p % 16) + 1}`;

function borrarSel() {
  if (!E.sel) return;
  const s = E.sel;
  E.sel = null;
  cambio((a) => { a.regiones = a.regiones.filter((r) => r.id !== s); });
}

// --- Regla: un clic marca dónde parte el Play; arrastrar marca el loop ---

function prepararRegla() {
  const r = $("es-regla");
  r.addEventListener("pointerdown", (ev) => {
    const b = r.getBoundingClientRect();
    const c0 = Math.max(0, Math.floor((ev.clientX - b.left) / E.zoom));
    let c1 = c0, arrastro = false;
    const mover = (e) => {
      c1 = Math.max(0, Math.floor((e.clientX - b.left) / E.zoom));
      if (c1 !== c0) {
        arrastro = true;
        E.arreglo.loop.desde = Math.min(c0, c1);
        E.arreglo.loop.hasta = Math.max(c0, c1) + 1;
        pintarRegla(px(totalCompases()));
      }
    };
    const soltar = () => {
      window.removeEventListener("pointermove", mover);
      window.removeEventListener("pointerup", soltar);
      if (arrastro) cambio((a) => { a.loop.activo = true; });
      else cambio((a) => { a.desde = c0; });
    };
    window.addEventListener("pointermove", mover);
    window.addEventListener("pointerup", soltar);
  });
}

// --- Captura ---

function pintarCaptura() {
  $("es-cap-motor").replaceChildren(...E.motores.map((m) => el("option", {value: m.id, textContent: `${m.nombre} · ${m.salida} ch ${m.canal}`})));
  $("es-cap-parte").replaceChildren(el("option", {value: "", textContent: "Como suena ahora (sin parte)"}),
    ...E.partesTema.map((p) => el("option", {value: p.i, textContent: `${p.i + 1}. ${p.nombre}`})));
}

async function capturar() {
  const boton = $("es-capturar");
  const motor = $("es-cap-motor").value, parte = $("es-cap-parte").value, compases = parseInt($("es-cap-compases").value);
  boton.disabled = true;
  try {
    const {clip} = await api("/api/estudio/capturar", {motor, parte: parte === "" ? null : parseInt(parte), compases});
    if (!clip.notas.length) aviso("Ese motor no tocó nada ahí (¿está apagado en esa parte?)", true);
    const igual = Object.entries(E.arreglo.clips).find(([, c]) => c.motor === clip.motor && c.compases === clip.compases
      && JSON.stringify(c.notas) === JSON.stringify(clip.notas));
    if (igual) {   // la misma captura otra vez: no se repite en el banco
      E.buscar = ""; $("es-buscar").value = ""; E.cerrados.delete(clip.motor); pintarClips();
      aviso(`Ya está en el banco: «${igual[1].nombre}»`);
      boton.disabled = false;
      return;
    }
    const cid = id("c");
    cambio((a) => { a.clips[cid] = clip; });
    if (!E.arreglo.pistas.some((p) => p.id === motor)) {
      const m = E.motores.find((x) => x.id === motor);
      if (m) cambio((a) => a.pistas.push({id: m.id, nombre: m.nombre, salida: m.salida, canal: m.canal, color: COLORES[a.pistas.length % COLORES.length], mute: false, solo: false}));
    }
    aviso(`Clip «${clip.nombre}» en el banco`);
  } catch (e) { aviso(e.message, true); }
  boton.disabled = false;
}

// --- Cursor y estado del reloj ---

function pintarCursor() {
  const c = $("es-cursor"), e = E.estado;
  if (!e || !e.activo || !e.corriendo) { c.hidden = true; return; }
  c.hidden = false;
  c.style.left = (anchoCab() + px(e.compas)) + "px";
}

async function sondear() {
  try {
    E.estado = await api("/api/estudio/estado");
    const e = E.estado;
    $("es-modo").checked = e.activo;
    $("es-reloj").textContent = !e.reloj ? "Reloj parado · dale Play en la máquina maestra"
      : `${e.bpm ? e.bpm + " BPM · " : ""}${e.activo ? `compás ${Math.floor(e.compas) + 1}` : "el motor genera (modo Estudio apagado)"}`;
    pintarCursor();
  } catch (_) { $("es-reloj").textContent = "Sin conexión con Yantra"; }
  setTimeout(sondear, E.estado && E.estado.activo && E.estado.corriendo ? 120 : 700);
}

// --- Arranque ---

async function iniciar() {
  const d = await api("/api/estudio");
  E.arreglo = d.arreglo; E.motores = d.motores; E.partesTema = d.partesTema || d.partes_tema; E.salidas = d.salidas; E.estado = d.estado;
  pintarCaptura();
  prepararRegla();
  pintar();
  $("es-capturar").onclick = capturar;
  $("es-buscar").oninput = (ev) => { E.buscar = ev.target.value; pintarClips(); };
  $("es-limpiar").onclick = () => {
    const usados = new Set(E.arreglo.regiones.map((r) => r.clip));
    const fuera = Object.keys(E.arreglo.clips).filter((cid) => !usados.has(cid) && !E.arreglo.clips[cid].fav);
    if (!fuera.length || !confirm(`Borrar ${fuera.length} clips que no están en el tema (los ★ se quedan)?`)) return;
    cambio((a) => { for (const cid of fuera) delete a.clips[cid]; });
    aviso(`${fuera.length} clips fuera · Deshacer los devuelve`);
  };
  $("es-deshacer").onclick = deshacer;
  $("es-loop").onclick = () => cambio((a) => { a.loop.activo = !a.loop.activo; });
  $("es-zmas").onclick = () => { E.zoom = Math.min(80, E.zoom * 1.4); pintar(); };
  $("es-zmenos").onclick = () => { E.zoom = Math.max(4, E.zoom / 1.4); pintar(); };
  $("es-partes").onclick = async () => {
    try { const r = await api("/api/estudio/partes", {}); E.historia.push(JSON.stringify(E.arreglo)); E.arreglo.partes = r.partes; pintar(); aviso("Regla al día con las partes del tema"); }
    catch (e) { aviso(e.message, true); }
  };
  $("es-pista-nueva").onclick = () => {
    const m = E.motores[0] || {salida: E.salidas[0] || "", canal: 1};
    cambio((a) => a.pistas.push({id: id("p"), nombre: `Pista ${a.pistas.length + 1}`, salida: m.salida, canal: m.canal,
      color: COLORES[a.pistas.length % COLORES.length], mute: false, solo: false, calla_antes: 0}));
  };
  $("es-modo").onchange = async (ev) => {
    try {
      E.estado = await api("/api/estudio/modo", {activo: ev.target.checked});
      aviso(ev.target.checked ? "Modo Estudio: la Raspberry toca el arreglo" : "Modo Estudio apagado: vuelve el motor generativo");
    } catch (e) { aviso(e.message, true); ev.target.checked = !ev.target.checked; }
  };
  document.addEventListener("keydown", (ev) => {
    if (ev.target.matches("input, select, textarea")) return;
    if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "z") { ev.preventDefault(); deshacer(); }
    else if (ev.key === "Delete" || ev.key === "Backspace") { if (E.sel) { ev.preventDefault(); borrarSel(); } }
    else if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "d" && E.sel) {
      ev.preventDefault();
      const r = E.arreglo.regiones.find((x) => x.id === E.sel);
      if (r) { const nueva = Object.assign({}, r, {id: id("r"), inicio: r.inicio + r.largo, silencios: (r.silencios || []).map((z) => z.slice())}); cambio((a) => a.regiones.push(nueva)); E.sel = nueva.id; pintar(); }
    }
  });
  $("es-pistas").addEventListener("pointerdown", (ev) => {
    if (!ev.target.closest(".es-region") && ev.target.closest(".es-carril")) { E.sel = null; pintar(); }
  });
  sondear();
}

iniciar().catch((e) => aviso("No pude cargar el Estudio: " + e.message, true));
