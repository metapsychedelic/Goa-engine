"use strict";
// Yantra Estudio (etapa 1): la línea de tiempo del tema para el PC. El arreglo vive en la
// Raspberry (estudio.json); esta página lo edita entero y lo manda en cada cambio.

const COLOR_TIPO = {intro: "#3f5a66", intro_bombo: "#3f5a66", build: "#4a4878", groove: "#4a4878", rise: "#7a5a40",
  climax: "#7f3f5c", drop: "#7f3f5c", break: "#3f6656", bajada: "#3f6656", outro: "#3f4a5c"};
const COLORES = ["#b9a6ff", "#8fb8ff", "#f0a46b", "#7fd1c0", "#d9c27a", "#e58fb8", "#a7adc2", "#c7e07f"];
const TPC = 96;   // pulsos por compás

const E = {arreglo: null, motores: [], partesTema: [], salidas: [], estado: null,
  zoom: 28, sel: null, historia: [], guardando: null, arrastre: null,
  buscar: "", filtro: "todos", ajuste: parseInt(localStorage.getItem("estudio:ajuste") || "4"),
  rango: null, punto: null, portapapeles: null, cerrados: new Set(JSON.parse(localStorage.getItem("estudio:cerrados") || "[]"))};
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

// --- Medidas (todo en pasos: 16 por compás) ---

const totalCompases = () => {
  const a = E.arreglo;
  const partes = a.partes.reduce((s, p) => s + p.compases, 0);
  const fin = a.regiones.reduce((m, r) => Math.max(m, Math.ceil((r.desde + r.pasos) / 16)), 0);
  return Math.max(partes, fin) + 16;
};
const px = (compases) => compases * E.zoom;
const xp = (pasos) => pasos * E.zoom / 16;
const anchoCab = () => parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--cab")) || 240;
const ajustar = (pasos) => Math.round(pasos / E.ajuste) * E.ajuste;
const largoClip = (r) => E.arreglo.clips[r.clip].compases * 16;
const pasoTexto = (p) => `${Math.floor(p / 16) + 1}.${(p % 16) + 1}`;
const largoTexto = (p) => (p % 16 ? `${Math.floor(p / 16) ? Math.floor(p / 16) + " c + " : ""}${p % 16} pasos` : `${p / 16} c`);

// Tramos callados de una región, en pasos desde su inicio (como estudio.silencios_de):
// [a, b, tipo] con tipo "mano" (pintado), "fin" (calla al final) o "pista" (antes del cambio de parte).
function silenciosRegion(r, p) {
  const res = (r.silencios || []).map(([a, b]) => [a, b, "mano"]);
  if (r.calla_fin) res.push([Math.max(0, r.pasos - r.calla_fin), r.pasos, "fin"]);
  if (p.calla_antes) {
    let x = 0;
    for (const parte of E.arreglo.partes) {
      x += parte.compases * 16;
      if (x > r.desde && x <= r.desde + r.pasos) res.push([Math.max(0, x - r.desde - p.calla_antes), x - r.desde, "pista"]);
    }
  }
  return res;
}

// --- Operaciones sobre regiones (todas sin tocar el clip) ---

function copiaRegion(r, extra) {
  return Object.assign({}, r, {id: id("r"), silencios: (r.silencios || []).map((z) => z.slice())}, extra || {});
}

// El trozo de `r` entre los pasos absolutos [a, b) (recortado por los dos lados), o null.
function trozo(r, a, b) {
  const ini = Math.max(a, r.desde), fin = Math.min(b, r.desde + r.pasos);
  if (fin <= ini) return null;
  const corrido = ini - r.desde, L = largoClip(r);
  return copiaRegion(r, {desde: ini, pasos: fin - ini, recorte: ((r.recorte || 0) + corrido) % L,
    calla_fin: r.desde + r.pasos === fin ? r.calla_fin : 0,
    silencios: (r.silencios || []).map(([x, y]) => [Math.max(x, corrido) - corrido, Math.min(y, corrido + fin - ini) - corrido]).filter(([x, y]) => y > x)});
}

// Quita [a, b) de las regiones de esas pistas (las parte si hace falta).
function vaciar(a, b, pistas) {
  const res = [];
  for (const r of E.arreglo.regiones) {
    if (!pistas.includes(r.pista) || r.desde >= b || r.desde + r.pasos <= a) { res.push(r); continue; }
    const izq = trozo(r, r.desde, a), der = trozo(r, b, r.desde + r.pasos);
    if (izq) res.push(Object.assign(izq, {id: r.id}));
    if (der) res.push(der);
  }
  E.arreglo.regiones = res;
}

function pistasDe(rango) { return E.arreglo.pistas.slice(rango.p0, rango.p1 + 1).map((p) => p.id); }

function copiar() {
  const rg = E.rango;
  if (rg) {
    const ids = pistasDe(rg);
    const items = [];
    for (const r of E.arreglo.regiones) {
      const k = ids.indexOf(r.pista), t = k >= 0 ? trozo(r, rg.a, rg.b) : null;
      if (t) items.push({fila: k, region: Object.assign(t, {desde: t.desde - rg.a})});
    }
    E.portapapeles = {largo: rg.b - rg.a, items};
    aviso(`Copiado: ${largoTexto(rg.b - rg.a)} de ${ids.length} pista${ids.length > 1 ? "s" : ""}`);
    return true;
  }
  const r = E.arreglo.regiones.find((x) => x.id === E.sel);
  if (!r) return false;
  E.portapapeles = {largo: r.pasos, items: [{fila: 0, region: copiaRegion(r, {desde: 0})}]};
  aviso("Región copiada");
  return true;
}

function cortar() {
  if (!copiar()) return;
  borrar();
}

function borrar() {
  if (E.rango) { const rg = E.rango; cambio(() => vaciar(rg.a, rg.b, pistasDe(rg))); return; }
  if (!E.sel) return;
  const s = E.sel; E.sel = null;
  cambio((a) => { a.regiones = a.regiones.filter((r) => r.id !== s); });
}

// Pega en el punto marcado (paso y pista): reemplaza lo que había ahí.
function pegar(en) {
  const pp = E.portapapeles, punto = en || E.punto;
  if (!pp || !punto) return aviso(pp ? "Haz clic en una pista para marcar dónde pegar" : "No hay nada copiado", !pp);
  const fila0 = E.arreglo.pistas.findIndex((p) => p.id === punto.pista);
  cambio((a) => {
    const filas = [...new Set(pp.items.map((x) => x.fila))];
    const destinos = filas.map((f) => a.pistas[fila0 + f]).filter(Boolean).map((p) => p.id);
    vaciar(punto.paso, punto.paso + pp.largo, destinos.length ? destinos : [punto.pista]);
    for (const it of pp.items) {
      const p = a.pistas[fila0 + it.fila];
      if (p) a.regiones.push(copiaRegion(it.region, {pista: p.id, desde: punto.paso + it.region.desde}));
    }
  });
  E.punto = {paso: punto.paso + pp.largo, pista: punto.pista};
  pintar();
}

// Duplica después: la región elegida o el tramo marcado, justo a continuación.
function duplicar() {
  if (E.rango) {
    const rg = E.rango;
    copiar();
    pegar({paso: rg.b, pista: E.arreglo.pistas[rg.p0].id});
    E.rango = {a: rg.b, b: rg.b + (rg.b - rg.a), p0: rg.p0, p1: rg.p1};
    pintar();
    return;
  }
  const r = E.arreglo.regiones.find((x) => x.id === E.sel);
  if (!r) return;
  const nueva = copiaRegion(r, {desde: r.desde + r.pasos});
  cambio((a) => { vaciar(nueva.desde, nueva.desde + nueva.pasos, [r.pista]); a.regiones.push(nueva); });
  E.sel = nueva.id; pintar();
}

// Parte la región elegida en el punto marcado (o en el inicio del tramo).
function dividir() {
  const r = E.arreglo.regiones.find((x) => x.id === E.sel);
  const en = E.punto ? E.punto.paso : null;
  if (!r || en == null || en <= r.desde || en >= r.desde + r.pasos) return aviso("Haz clic dentro de la región, donde quieras partirla, y después S", true);
  cambio((a) => {
    const izq = trozo(r, r.desde, en), der = trozo(r, en, r.desde + r.pasos);
    a.regiones = a.regiones.filter((x) => x !== r).concat([Object.assign(izq, {id: r.id}), der]);
  });
}

// Quita el tramo en TODAS las pistas y corre lo que sigue hacia atrás (la línea de tiempo se acorta).
function quitarTiempo() {
  const rg = E.rango;
  if (!rg) return;
  const n = rg.b - rg.a;
  cambio((a) => {
    vaciar(rg.a, rg.b, a.pistas.map((p) => p.id));
    for (const r of a.regiones) if (r.desde >= rg.b) r.desde -= n;
  });
  E.rango = null; pintar();
  aviso(`Quitado ${largoTexto(n)} en todas las pistas`);
}

// Abre un hueco del largo del tramo en TODAS las pistas (lo que sigue se corre hacia adelante).
function insertarTiempo() {
  const rg = E.rango;
  if (!rg) return;
  const n = rg.b - rg.a;
  cambio((a) => {
    const res = [];
    for (const r of a.regiones) {
      if (r.desde + r.pasos <= rg.a) { res.push(r); continue; }
      if (r.desde >= rg.a) { r.desde += n; res.push(r); continue; }
      const izq = trozo(r, r.desde, rg.a), der = trozo(r, rg.a, r.desde + r.pasos);
      res.push(Object.assign(izq, {id: r.id}));
      der.desde += n; res.push(der);
    }
    a.regiones = res;
  });
  aviso(`Hueco de ${largoTexto(n)} en todas las pistas`);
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
  E.arreglo.pistas.forEach((p, fila) => {
    const carril = el("div", {className: "es-carril", style: {width: ancho + "px"}});
    carril.dataset.fila = fila;
    for (let c = 0; c < totalCompases(); c += 4) {
      carril.append(el("div", {className: "es-grilla" + (cortes.includes(c) ? " parte" : ""), style: {left: px(c) + "px"}}));
    }
    for (const c of cortes) if (c % 4) carril.append(el("div", {className: "es-grilla parte", style: {left: px(c) + "px"}}));
    const rg = E.rango;
    if (rg && fila >= rg.p0 && fila <= rg.p1) carril.append(el("div", {className: "es-rango", style: {left: xp(rg.a) + "px", width: xp(rg.b - rg.a) + "px"}}));
    for (const r of E.arreglo.regiones.filter((r) => r.pista === p.id)) carril.append(nodoRegion(r, p));
    if (E.punto && E.punto.pista === p.id) carril.append(el("div", {className: "es-punto", style: {left: xp(E.punto.paso) + "px"}}));
    carril.addEventListener("dragover", (ev) => { ev.preventDefault(); carril.classList.add("drop"); });
    carril.addEventListener("dragleave", () => carril.classList.remove("drop"));
    carril.addEventListener("drop", (ev) => {
      ev.preventDefault(); carril.classList.remove("drop");
      const cid = ev.dataTransfer.getData("text/clip");
      const clip = E.arreglo.clips[cid];
      if (!clip) return;
      const desde = Math.max(0, ajustar((ev.clientX - carril.getBoundingClientRect().left) / (E.zoom / 16)));
      const rid = id("r");
      cambio((a) => a.regiones.push({id: rid, pista: p.id, clip: cid, desde, pasos: clip.compases * 16, recorte: 0, transponer: 0, calla_fin: 0, silencios: []}));
      E.sel = rid; E.rango = null; pintar();
    });
    carril.addEventListener("pointerdown", (ev) => { if (!ev.target.closest(".es-region")) marcarTramo(ev, carril, fila); });
    cont.append(el("div", {className: "es-fila"}, [cabPista(p), carril]));
  });
}

// En lo vacío de una pista: clic = marca el punto (dónde pegar o partir); arrastrar = marca un tramo,
// también hacia arriba o abajo para tomar varias pistas.
function marcarTramo(ev, carril, fila) {
  if (ev.button !== 0) return;
  ev.preventDefault();
  const b = carril.getBoundingClientRect();
  const paso = (x) => Math.max(0, ajustar((x - b.left) / (E.zoom / 16)));
  const filaEn = (y) => { const i = Array.from($("es-pistas").children).findIndex((f) => { const r = f.getBoundingClientRect(); return y >= r.top && y < r.bottom; }); return i < 0 ? fila : i; };
  const a0 = paso(ev.clientX), x0 = ev.clientX;
  let arrastro = false;
  const mover = (e) => {
    if (!arrastro && Math.abs(e.clientX - x0) < 4) return;
    arrastro = true;
    const a1 = paso(e.clientX), f1 = filaEn(e.clientY);
    E.rango = {a: Math.min(a0, a1), b: Math.max(a0, a1), p0: Math.min(fila, f1), p1: Math.max(fila, f1)};
    E.sel = null;
    pintarPistas(px(totalCompases()));
  };
  const soltar = () => {
    window.removeEventListener("pointermove", mover);
    window.removeEventListener("pointerup", soltar);
    if (!arrastro || !E.rango || E.rango.b <= E.rango.a) {
      E.rango = null;
      E.punto = {paso: a0, pista: E.arreglo.pistas[fila].id};
      if (!E.sel || !E.arreglo.regiones.some((r) => r.id === E.sel && r.pista === E.punto.pista && r.desde < a0 && a0 < r.desde + r.pasos)) E.sel = null;
    } else E.punto = {paso: E.rango.a, pista: E.arreglo.pistas[E.rango.p0].id};
    pintar();
  };
  window.addEventListener("pointermove", mover);
  window.addEventListener("pointerup", soltar);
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
    style: {left: xp(r.desde) + "px", width: Math.max(3, xp(r.pasos) - 2) + "px", borderColor: p.color, background: p.color + "30",
      backgroundImage: svgClip(clip, 40), backgroundSize: `${px(clip.compases)}px 40px`, backgroundPositionX: `${-xp(r.recorte || 0)}px`},
    title: `${clip.nombre} · empieza ${pasoTexto(r.desde)} · ${largoTexto(r.pasos)}`}, [
    el("div", {className: "rt", textContent: clip.nombre}),
    r.transponer ? el("div", {className: "tr", textContent: (r.transponer > 0 ? "+" : "") + r.transponer}) : null,
    ...silenciosRegion(r, p).map(([a, b, tipo]) => el("div", {className: "es-silencio" + (tipo === "pista" ? " pista" : ""),
      style: {left: xp(a) + "px", width: xp(b - a) + "px"}})),
    el("div", {className: "bordei", title: "Recortar el inicio"}),
    el("div", {className: "borde", title: "Recortar o alargar el final"})]);
  n.addEventListener("pointerdown", (ev) => empezarArrastre(ev, r, n));
  return n;
}

// Arrastrar una región: mover (cuerpo, también a otra pista), recortar el inicio (borde izquierdo)
// o el final (borde derecho), Alt = duplicar, Shift = callar un tramo. Ajusta a la rejilla elegida.
function empezarArrastre(ev, r, nodo) {
  if (ev.button !== 0) return;
  ev.preventDefault();
  E.sel = r.id; E.rango = null;
  if (ev.shiftKey) return pintarSilencio(ev, r, nodo);
  const modo = ev.target.classList.contains("borde") ? "fin" : ev.target.classList.contains("bordei") ? "inicio" : "mover";
  const antes = JSON.stringify(E.arreglo);
  let region = r;
  if (ev.altKey && modo === "mover") {
    region = copiaRegion(r);
    E.arreglo.regiones.push(region);
    E.sel = region.id;
  }
  const x0 = ev.clientX, d0 = region.desde, p0 = region.pasos, rc0 = region.recorte || 0, L = largoClip(region);
  const pistas = E.arreglo.pistas;
  let movio = region !== r;
  const mover = (e) => {
    const d = Math.round((e.clientX - x0) / (E.zoom / 16));
    if (modo === "fin") region.pasos = Math.max(1, ajustar(d0 + p0 + d) - d0);
    else if (modo === "inicio") {
      const nuevo = Math.min(d0 + p0 - 1, Math.max(0, ajustar(d0 + d)));
      const corr = nuevo - d0;
      region.desde = nuevo; region.pasos = p0 - corr; region.recorte = (((rc0 + corr) % L) + L) % L;
      region.silencios = (r.silencios || []).map(([a, b]) => [a - corr, b - corr]).filter(([a, b]) => b > 0).map(([a, b]) => [Math.max(0, a), b]);
    } else {
      region.desde = Math.max(0, ajustar(d0 + d));
      const fila = Array.from($("es-pistas").children).findIndex((f) => { const b = f.getBoundingClientRect(); return e.clientY >= b.top && e.clientY < b.bottom; });
      if (fila >= 0) region.pista = pistas[fila].id;
    }
    movio = true;
    pintarPistas(px(totalCompases()));
  };
  const clicEn = ajustar((ev.clientX - nodo.getBoundingClientRect().left) / (E.zoom / 16)) + r.desde;
  const soltar = () => {
    window.removeEventListener("pointermove", mover);
    window.removeEventListener("pointerup", soltar);
    if (movio) { E.historia.push(antes); guardar(); }
    else if (modo === "mover") E.punto = {paso: clicEn, pista: r.pista};   // un clic: ahí se parte (S)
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
  const paso = (x) => Math.max(0, Math.min(r.pasos, Math.round((x - b.left) / (E.zoom / 16))));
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
  const boton = (txt, fn, titulo) => el("button", {type: "button", textContent: txt, title: titulo || "", onclick: fn});
  if (E.rango) {
    const rg = E.rango, n = rg.p1 - rg.p0 + 1;
    ins.replaceChildren(el("div", {className: "datos"}, [
      el("b", {textContent: `Tramo ${pasoTexto(rg.a)} → ${pasoTexto(rg.b)} · ${largoTexto(rg.b - rg.a)} · ${n} pista${n > 1 ? "s" : ""}`}),
      el("div", {className: "botones"}, [boton("Copiar", copiar, "Ctrl+C"), boton("Cortar", cortar, "Ctrl+X"), boton("Borrar", borrar, "Supr"),
        boton("Duplicar después", duplicar, "Ctrl+D")]),
      el("b", {textContent: "En todas las pistas"}),
      el("div", {className: "botones"}, [boton("Quitar este tramo", quitarTiempo, "Borra el tramo en todas las pistas y corre lo que sigue hacia atrás"),
        boton("Insertar un hueco así", insertarTiempo, "Corre todo lo que sigue hacia adelante")]),
      el("p", {className: "es-ayuda", textContent: "Para pegar: clic en una pista (marca el punto) y Ctrl+V."})]));
    return;
  }
  const r = E.arreglo.regiones.find((x) => x.id === E.sel);
  if (!r) {
    ins.replaceChildren(el("div", {className: "datos"}, [
      el("p", {className: "es-ayuda", textContent: "Arrastra una región para moverla (también a otra pista). Sus bordes la recortan. Alt + arrastrar la duplica, Shift + arrastrar calla un tramo."}),
      el("p", {className: "es-ayuda", textContent: "En lo vacío: clic marca un punto, arrastrar marca un tramo (también varias pistas). Ctrl+C, Ctrl+X, Ctrl+V, Supr, Ctrl+D, Ctrl+Z."}),
      E.portapapeles && E.punto ? boton(`Pegar en ${pasoTexto(E.punto.paso)}`, () => pegar(), "Ctrl+V") : null]));
    return;
  }
  const clip = E.arreglo.clips[r.clip];
  const fila = (txt, valor, menos, mas) => el("div", {className: "fila"}, [el("span", {textContent: txt}),
    el("button", {type: "button", textContent: "−", onclick: menos}), el("b", {textContent: valor}), el("button", {type: "button", textContent: "+", onclick: mas})]);
  const q = E.ajuste;
  const datos = el("div", {className: "datos"}, [
    el("b", {textContent: clip.nombre}),
    fila("Empieza", pasoTexto(r.desde), () => cambio(() => { r.desde = Math.max(0, r.desde - q); }), () => cambio(() => { r.desde += q; })),
    fila("Largo", largoTexto(r.pasos), () => cambio(() => { r.pasos = Math.max(1, r.pasos - q); }), () => cambio(() => { r.pasos += q; })),
    fila("Transponer", `${r.transponer > 0 ? "+" : ""}${r.transponer}`, () => cambio(() => { r.transponer = Math.max(-24, r.transponer - 1); }), () => cambio(() => { r.transponer = Math.min(24, r.transponer + 1); })),
    el("div", {className: "fila"}, [el("span", {textContent: "Calla al final"}),
      el("div", {className: "chips"}, [0, 2, 4, 8, 16].map((n) => el("button", {type: "button", textContent: n ? `${n}` : "no",
        title: n ? `Calla los últimos ${n} pasos de la región` : "Suena hasta el final", "aria-pressed": (r.calla_fin || 0) === n ? "true" : "false",
        onclick: () => cambio(() => { r.calla_fin = n; })})))]),
    (r.silencios || []).length ? el("div", {className: "zonas"}, [el("span", {textContent: "Callado:"}), ...r.silencios.map(([a, b], i) => el("button", {type: "button", title: "Quitar este silencio",
      textContent: `${pasoTexto(a)}–${pasoTexto(b - 1)} ×`, onclick: () => cambio(() => { r.silencios.splice(i, 1); })}))]) : null,
    el("div", {className: "botones"}, [boton("Duplicar después", duplicar, "Ctrl+D"), boton("Copiar", copiar, "Ctrl+C"),
      boton("Partir", dividir, "S · en el punto marcado"), boton("Borrar", borrar, "Supr"),
      (r.recorte || 0) || r.pasos !== clip.compases * 16 ? boton("Clip entero", () => cambio(() => { r.recorte = 0; r.pasos = clip.compases * 16; }), "Quita los recortes") : null])]);
  const roll = el("div", {className: "roll"});
  roll.style.backgroundImage = svgClip(clip, 180);
  roll.style.backgroundRepeat = "no-repeat";
  roll.style.backgroundSize = "100% 100%";
  for (let c = 1; c < clip.compases; c++) roll.append(el("div", {className: "es-grilla parte", style: {left: (100 * c / clip.compases) + "%"}}));
  // Lo que suena de este clip en la región (lo recortado queda en sombra).
  const L = clip.compases * 16, rc = r.recorte || 0;
  if (r.pasos < L) {
    const fin = rc + r.pasos;
    const sombra = (a, b) => el("div", {className: "es-fuera", style: {left: (100 * a / L) + "%", width: (100 * (b - a) / L) + "%"}});
    if (fin <= L) { if (rc > 0) roll.append(sombra(0, rc)); if (fin < L) roll.append(sombra(fin, L)); }
    else roll.append(sombra(fin - L, rc));
  }
  ins.replaceChildren(datos, roll);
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
    const ctrl = ev.ctrlKey || ev.metaKey, k = ev.key.toLowerCase();
    if (ctrl && k === "z") { ev.preventDefault(); deshacer(); }
    else if (ctrl && k === "c") { if (copiar()) ev.preventDefault(); }
    else if (ctrl && k === "x") { ev.preventDefault(); cortar(); }
    else if (ctrl && k === "v") { ev.preventDefault(); pegar(); }
    else if (ctrl && k === "d") { ev.preventDefault(); duplicar(); }
    else if (ev.key === "Delete" || ev.key === "Backspace") { if (E.sel || E.rango) { ev.preventDefault(); borrar(); } }
    else if (k === "s" && !ctrl && E.sel) { ev.preventDefault(); dividir(); }
    else if (ev.key === "Escape") { E.rango = null; E.sel = null; pintar(); }
  });
  $("es-ajuste").onchange = (ev) => { E.ajuste = parseInt(ev.target.value); localStorage.setItem("estudio:ajuste", ev.target.value); };
  $("es-ajuste").value = String(E.ajuste);
  sondear();
}

iniciar().catch((e) => aviso("No pude cargar el Estudio: " + e.message, true));
