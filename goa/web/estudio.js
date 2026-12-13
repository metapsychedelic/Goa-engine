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
  rango: null, punto: null, portapapeles: null, sels: new Set(), iman: localStorage.getItem("estudio:iman") !== "0", cerrados: new Set(JSON.parse(localStorage.getItem("estudio:cerrados") || "[]"))};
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
  const ids = new Set(E.arreglo.regiones.map((r) => r.id));
  E.sels = new Set([...E.sels].filter((x) => ids.has(x)));
  if (E.sel && !ids.has(E.sel)) E.sel = null;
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
const ajustar = (pasos) => { const q = E.iman ? E.ajuste : 1; return Math.round(pasos / q) * q; };
const esLoop = (r) => !r.clip;   // región del Looper (un slot), sin clip de notas
const largoClip = (r) => esLoop(r) ? 1e9 : E.arreglo.clips[r.clip].compases * 16;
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

// Las regiones elegidas (clic = una, Ctrl+clic suma o quita). E.sel es la principal (el inspector).
const elegidas = () => E.arreglo.regiones.filter((r) => E.sels.has(r.id));
function elegir(ids, principal) {
  E.sels = new Set(ids);
  E.sel = principal !== undefined ? principal : ids.length ? ids[ids.length - 1] : null;
}
const filaDe = (pid) => E.arreglo.pistas.findIndex((p) => p.id === pid);

function copiaRegion(r, extra) {
  return Object.assign({}, r, {id: id("r"), silencios: (r.silencios || []).map((z) => z.slice())}, extra || {});
}

// El trozo de `r` entre los pasos absolutos [a, b) (recortado por los dos lados), o null.
function trozo(r, a, b) {
  const ini = Math.max(a, r.desde), fin = Math.min(b, r.desde + r.pasos);
  if (fin <= ini) return null;
  const corrido = ini - r.desde, L = largoClip(r);
  return copiaRegion(r, {desde: ini, pasos: fin - ini, recorte: esLoop(r) ? 0 : ((r.recorte || 0) + corrido) % L,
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
  const rs = elegidas();
  if (!rs.length) return false;
  const a0 = Math.min(...rs.map((r) => r.desde)), b0 = Math.max(...rs.map((r) => r.desde + r.pasos));
  const f0 = Math.min(...rs.map((r) => filaDe(r.pista)));
  E.portapapeles = {largo: b0 - a0, items: rs.map((r) => ({fila: filaDe(r.pista) - f0, region: copiaRegion(r, {desde: r.desde - a0})}))};
  aviso(rs.length > 1 ? `${rs.length} regiones copiadas` : "Región copiada");
  return true;
}

function cortar() {
  if (!copiar()) return;
  borrar();
}

function borrar() {
  if (E.rango) { const rg = E.rango; cambio(() => vaciar(rg.a, rg.b, pistasDe(rg))); return; }
  if (!E.sels.size) return;
  const fuera = new Set(E.sels);
  elegir([]);
  cambio((a) => { a.regiones = a.regiones.filter((r) => !fuera.has(r.id)); });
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
  const rs = elegidas();
  if (!rs.length) return;
  const a0 = Math.min(...rs.map((r) => r.desde)), n = Math.max(...rs.map((r) => r.desde + r.pasos)) - a0;
  const nuevas = rs.map((r) => copiaRegion(r, {desde: r.desde + n}));
  cambio((a) => {
    for (const pid of new Set(rs.map((r) => r.pista))) vaciar(a0 + n, a0 + 2 * n, [pid]);
    a.regiones.push(...nuevas);
  });
  elegir(nuevas.map((r) => r.id)); pintar();
}

// Parte la región elegida en el punto marcado (o en el inicio del tramo).
// Parte en el punto marcado todas las regiones elegidas que lo cruzan (en cualquier pista).
function dividir() {
  const en = E.punto ? E.punto.paso : null;
  const rs = en == null ? [] : elegidas().filter((r) => en > r.desde && en < r.desde + r.pasos);
  if (!rs.length) return aviso("Haz clic dentro de la región, donde quieras partirla, y después S", true);
  const nuevas = [];
  cambio((a) => {
    for (const r of rs) {
      const izq = trozo(r, r.desde, en), der = trozo(r, en, r.desde + r.pasos);
      a.regiones = a.regiones.filter((x) => x !== r).concat([Object.assign(izq, {id: r.id}), der]);
      nuevas.push(r.id, der.id);
    }
  });
  elegir(nuevas); pintar();
}

// Elige las regiones que tocan el tramo marcado (para moverlas o recortarlas juntas).
function elegirDelTramo() {
  const rg = E.rango, ids = pistasDe(rg);
  const rs = E.arreglo.regiones.filter((r) => ids.includes(r.pista) && r.desde < rg.b && r.desde + r.pasos > rg.a);
  E.rango = null; elegir(rs.map((r) => r.id)); pintar();
  aviso(`${rs.length} regiones elegidas`);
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
  const clave = clip.compases + "|" + alto + "|" + JSON.stringify(clip.notas);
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
  const paso = E.zoom >= 60 ? 1 : E.zoom >= 30 ? 2 : E.zoom >= 15 ? 4 : E.zoom >= 8 ? 8 : 16;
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

// Las líneas de la rejilla como fondo (barato): cada 4 compases, cada compás, cada negra y cada
// semicorchea, según cuánto zoom haya.
function fondoRejilla() {
  const capas = [], tam = [];
  const linea = (color, cada) => { capas.push(`linear-gradient(to right, ${color} 1px, transparent 1px)`); tam.push(`${cada}px 100%`); };
  if (E.zoom >= 220) linea("#1a1830", E.zoom / 16);
  if (E.zoom >= 56) linea("#24213a", E.zoom / 4);
  if (E.zoom >= 9) linea("#2c2944", E.zoom);
  linea("#3a3552", E.zoom * 4);
  return {backgroundImage: capas.join(","), backgroundSize: tam.join(",")};
}

function pintarPistas(ancho) {
  const cont = $("es-pistas");
  cont.replaceChildren();
  const cortes = inicioPartes();
  E.arreglo.pistas.forEach((p, fila) => {
    const carril = el("div", {className: "es-carril", style: Object.assign({width: ancho + "px"}, fondoRejilla())});
    carril.dataset.fila = fila;
    for (const c of cortes) carril.append(el("div", {className: "es-grilla parte", style: {left: px(c) + "px"}}));
    const rg = E.rango;
    if (rg && fila >= rg.p0 && fila <= rg.p1) carril.append(el("div", {className: "es-rango", style: {left: xp(rg.a) + "px", width: xp(rg.b - rg.a) + "px"}}));
    for (const r of E.arreglo.regiones.filter((r) => r.pista === p.id)) carril.append(nodoRegion(r, p));
    if (E.punto && E.punto.pista === p.id) carril.append(el("div", {className: "es-punto", style: {left: xp(E.punto.paso) + "px"}}));
    carril.addEventListener("dragover", (ev) => { ev.preventDefault(); carril.classList.add("drop"); });
    carril.addEventListener("dragleave", () => carril.classList.remove("drop"));
    carril.addEventListener("drop", (ev) => {
      ev.preventDefault(); carril.classList.remove("drop");
      const cid = ev.dataTransfer.getData("text/clip"), slot = parseInt(ev.dataTransfer.getData("text/slot"));
      const clip = E.arreglo.clips[cid];
      const desde = Math.max(0, ajustar((ev.clientX - carril.getBoundingClientRect().left) / (E.zoom / 16)));
      const rid = id("r");
      if (slot) {
        if (p.tipo !== "looper") return aviso("Los loops van en la pista del Looper", true);
        cambio((a) => a.regiones.push({id: rid, pista: p.id, clip: "", slot, desde: Math.round(desde / 16) * 16, pasos: 64, recorte: 0, transponer: 0, calla_fin: 0, silencios: []}));
      } else {
        if (!clip) return;
        if (p.tipo === "looper") return aviso("En la pista del Looper van loops (abajo en el banco)", true);
        cambio((a) => a.regiones.push({id: rid, pista: p.id, clip: cid, desde, pasos: clip.compases * 16, recorte: 0, transponer: 0, calla_fin: 0, silencios: []}));
      }
      elegir([rid]); E.rango = null; pintar();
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
    elegir([]);
    pintarPistas(px(totalCompases()));
  };
  const soltar = () => {
    window.removeEventListener("pointermove", mover);
    window.removeEventListener("pointerup", soltar);
    if (!arrastro || !E.rango || E.rango.b <= E.rango.a) {
      E.rango = null;
      E.punto = {paso: a0, pista: E.arreglo.pistas[fila].id};
      if (!ev.ctrlKey && !ev.metaKey) elegir([]);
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
    p.tipo === "looper"
      ? el("label", {className: "antes", title: "Volumen de la pista del Looper cuando suena (CC 7); al terminar una región queda en 0"}, ["Looper · volumen",
          el("input", {type: "number", min: 0, max: 127, value: p.nivel ?? 100, style: {width: "64px"},
            onchange: (ev) => cambio(() => { p.nivel = Math.max(0, Math.min(127, parseInt(ev.target.value) || 0)); })})])
      : el("label", {className: "antes", title: "Calla los últimos pasos antes de cada cambio de parte (deja sonar el fill)"}, ["Calla antes del cambio",
          el("select", {onchange: (ev) => cambio(() => { p.calla_antes = parseInt(ev.target.value); })},
            [0, 2, 4, 8, 16].map((n) => el("option", {value: n, textContent: n ? `${n} pasos` : "no", selected: (p.calla_antes || 0) === n})))])]);
}

function nodoRegion(r, p) {
  if (esLoop(r)) {
    const n = el("div", {className: "es-region loop" + (E.sels.has(r.id) ? " sel" : ""),
      style: {left: xp(r.desde) + "px", width: Math.max(3, xp(r.pasos) - 2) + "px", borderColor: p.color, background: p.color + "40"},
      title: `Loop ${r.slot} · empieza ${pasoTexto(r.desde)} · ${largoTexto(r.pasos)}`}, [
      el("div", {className: "rt", textContent: `Loop ${r.slot}`}),
      el("div", {className: "bordei", title: "Mover el inicio"}), el("div", {className: "borde", title: "Alargar o acortar"})]);
    n.addEventListener("pointerdown", (ev) => empezarArrastre(ev, r, n));
    return n;
  }
  const clip = E.arreglo.clips[r.clip];
  const n = el("div", {className: "es-region" + (E.sels.has(r.id) ? " sel" : ""),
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
// o el final (borde derecho), Alt = duplicar, Shift = callar un tramo, Ctrl+clic = sumar/quitar de
// la selección. Con varias elegidas, todo se aplica a todas juntas. Ajusta a la rejilla.
function empezarArrastre(ev, r, nodo) {
  if (ev.button !== 0) return;
  ev.preventDefault();
  E.rango = null;
  if (ev.ctrlKey || ev.metaKey) {
    const ids = new Set(E.sels);
    if (ids.has(r.id)) ids.delete(r.id); else ids.add(r.id);
    elegir([...ids], ids.has(r.id) ? r.id : [...ids].pop() || null);
    pintar();
    return;
  }
  if (!E.sels.has(r.id)) elegir([r.id]); else E.sel = r.id;
  if (ev.shiftKey) { elegir([r.id]); return pintarSilencio(ev, r, nodo); }
  const modo = ev.target.classList.contains("borde") ? "fin" : ev.target.classList.contains("bordei") ? "inicio" : "mover";
  const antes = JSON.stringify(E.arreglo);
  let grupo = elegidas();
  if (ev.altKey && modo === "mover") {
    grupo = grupo.map((x) => copiaRegion(x));
    E.arreglo.regiones.push(...grupo);
    elegir(grupo.map((x) => x.id));
  }
  const orig = grupo.map((x) => ({r: x, desde: x.desde, pasos: x.pasos, recorte: x.recorte || 0, fila: filaDe(x.pista),
    silencios: (x.silencios || []).map((z) => z.slice()), L: largoClip(x)}));
  const ref = orig.find((o) => o.r.id === E.sel) || orig[0];
  const x0 = ev.clientX, pistas = E.arreglo.pistas;
  const filaMin = Math.min(...orig.map((o) => o.fila)), filaMax = Math.max(...orig.map((o) => o.fila));
  let movio = ev.altKey && modo === "mover";
  const mover = (e) => {
    const d = Math.round((e.clientX - x0) / (E.zoom / 16));
    if (modo === "fin") {
      const delta = ajustar(ref.desde + ref.pasos + d) - (ref.desde + ref.pasos);
      for (const o of orig) o.r.pasos = esLoop(o.r) ? Math.max(16, Math.round((o.pasos + delta) / 16) * 16) : Math.max(1, o.pasos + delta);
    } else if (modo === "inicio") {
      const delta = ajustar(ref.desde + d) - ref.desde;
      for (const o of orig) {
        const corr = Math.max(-o.desde, Math.min(o.pasos - 1, delta));
        o.r.desde = o.desde + corr; o.r.pasos = o.pasos - corr; o.r.recorte = esLoop(o.r) ? 0 : (((o.recorte + corr) % o.L) + o.L) % o.L;
        o.r.silencios = o.silencios.map(([a, b]) => [a - corr, b - corr]).filter(([, b]) => b > 0).map(([a, b]) => [Math.max(0, a), b]);
      }
    } else {
      const delta = Math.max(-Math.min(...orig.map((o) => o.desde)), ajustar(ref.desde + d) - ref.desde);
      const fila = Array.from($("es-pistas").children).findIndex((f) => { const b = f.getBoundingClientRect(); return e.clientY >= b.top && e.clientY < b.bottom; });
      const df = fila < 0 ? null : Math.max(-filaMin, Math.min(pistas.length - 1 - filaMax, fila - ref.fila));
      for (const o of orig) {
        o.r.desde = o.desde + delta;
        if (esLoop(o.r)) o.r.desde = Math.round(o.r.desde / 16) * 16;   // los loops entran en el uno
        if (df !== null) o.r.pista = pistas[o.fila + df].id;
      }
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
  if (E.arreglo.pistas.some((p) => p.tipo === "looper") && !q && E.filtro === "todos") cont.append(grupoLooper());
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
    if (!cerrado) {
      // Cada madre con sus variantes (del explorador) justo debajo.
      const cl = E.arreglo.clips, orden = [];
      for (const cid of g.ids) if (!cl[cid].familia || !g.ids.includes(cl[cid].familia)) {
        orden.push(cid);
        for (const v of g.ids) if (cl[v].familia === cid) orden.push(v);
      }
      for (const cid of orden) caja.append(nodoClip(cid, usos[cid] || 0, cid === selClip));
    }
    cont.append(caja);
  }
}

// Los 16 slots del Looper de la MC-101: se arrastran a la pista del Looper.
function grupoLooper() {
  const cerrado = E.cerrados.has("looper");
  const caja = el("div", {className: "es-grupo"}, [
    el("button", {type: "button", "aria-expanded": cerrado ? "false" : "true", onclick: () => {
      if (cerrado) E.cerrados.delete("looper"); else E.cerrados.add("looper");
      localStorage.setItem("estudio:cerrados", JSON.stringify([...E.cerrados])); pintarClips();
    }}, [el("span", {className: "fl", textContent: cerrado ? "▸" : "▾"}), el("i", {style: {background: colorGrupo("looper")}}),
      el("span", {textContent: "Looper (MC-101)"}), el("span", {className: "n", textContent: "16"})])]);
  if (!cerrado) {
    const usados = new Set(E.arreglo.regiones.filter(esLoop).map((r) => r.slot));
    caja.append(el("div", {className: "es-slots"}, Array.from({length: 16}, (_, i) => {
      const b = el("div", {className: "es-slot" + (usados.has(i + 1) ? " usado" : ""), draggable: true, textContent: String(i + 1), title: `Loop ${i + 1}: arrástralo a la pista del Looper`});
      b.addEventListener("dragstart", (ev) => { ev.dataTransfer.setData("text/slot", String(i + 1)); ev.dataTransfer.effectAllowed = "copy"; });
      return b;
    })));
  }
  return caja;
}

function nodoClip(cid, usos, marcado) {
  const c = E.arreglo.clips[cid];
  const meta = [`${c.compases} c`, `${c.notas.length} notas`, c.seed ? `seed ${c.seed}` : "", usos ? `en ${usos}` : ""].filter(Boolean).join(" · ");
  const nodo = el("div", {className: "es-clip" + (usos ? " usado" : "") + (marcado ? " marcado" : "") + (c.familia ? " variante" : ""), draggable: true,
    title: [c.nombre, c.parte && `Parte: ${c.parte}`, c.seed && `Seed: ${c.seed}`].filter(Boolean).join("\n")}, [
    el("div", {className: "fila"}, [
      el("button", {type: "button", className: "estrella", textContent: c.fav ? "★" : "☆", "aria-pressed": c.fav ? "true" : "false",
        "aria-label": c.fav ? "Quitar de guardados" : "Guardar (no se limpia)", onclick: () => cambio(() => { c.fav = !c.fav; })}),
      el("span", {className: "nombre", textContent: c.nombre}),
      el("button", {type: "button", textContent: "Explorar", title: "Explorar mutaciones de este clip", onclick: () => abrirExplorador(cid)}),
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
        boton("Duplicar después", duplicar, "Ctrl+D"), boton("Elegir sus regiones", elegirDelTramo, "Para moverlas o recortarlas juntas")]),
      el("b", {textContent: "En todas las pistas"}),
      el("div", {className: "botones"}, [boton("Quitar este tramo", quitarTiempo, "Borra el tramo en todas las pistas y corre lo que sigue hacia atrás"),
        boton("Insertar un hueco así", insertarTiempo, "Corre todo lo que sigue hacia adelante")]),
      el("p", {className: "es-ayuda", textContent: "Para pegar: clic en una pista (marca el punto) y Ctrl+V."})]));
    return;
  }
  const rs = elegidas();
  if (rs.length > 1) {
    const todas = (fn) => () => cambio(() => rs.forEach(fn));
    const tr = rs.every((x) => x.transponer === rs[0].transponer) ? rs[0].transponer : null;
    ins.replaceChildren(el("div", {className: "datos"}, [
      el("b", {textContent: `${rs.length} regiones elegidas · ${new Set(rs.map((x) => x.pista)).size} pistas`}),
      el("p", {className: "es-ayuda", textContent: "Arrastra una para moverlas todas; arrastra un borde para recortarlas juntas. Ctrl+clic suma o quita una."}),
      el("div", {className: "fila"}, [el("span", {textContent: "Transponer"}),
        el("button", {type: "button", textContent: "−", onclick: todas((x) => { x.transponer = Math.max(-24, x.transponer - 1); })}),
        el("b", {textContent: tr === null ? "varios" : `${tr > 0 ? "+" : ""}${tr}`}),
        el("button", {type: "button", textContent: "+", onclick: todas((x) => { x.transponer = Math.min(24, x.transponer + 1); })})]),
      el("div", {className: "fila"}, [el("span", {textContent: "Calla al final"}),
        el("div", {className: "chips"}, [0, 2, 4, 8, 16].map((n) => el("button", {type: "button", textContent: n ? `${n}` : "no",
          "aria-pressed": rs.every((x) => (x.calla_fin || 0) === n) ? "true" : "false", onclick: todas((x) => { x.calla_fin = n; })})))]),
      el("div", {className: "botones"}, [boton("Duplicar después", duplicar, "Ctrl+D"), boton("Copiar", copiar, "Ctrl+C"),
        boton("Cortar", cortar, "Ctrl+X"), boton("Partir en el punto", dividir, "S"), boton("Borrar", borrar, "Supr")])]));
    return;
  }
  const r = rs[0];
  if (!r) {
    ins.replaceChildren(el("div", {className: "datos"}, [
      el("p", {className: "es-ayuda", textContent: "Arrastra una región para moverla (también a otra pista). Sus bordes la recortan. Alt + arrastrar la duplica, Shift + arrastrar calla un tramo."}),
      el("p", {className: "es-ayuda", textContent: "En lo vacío: clic marca un punto, arrastrar marca un tramo (también varias pistas). Ctrl+C, Ctrl+X, Ctrl+V, Supr, Ctrl+D, Ctrl+Z."}),
      E.portapapeles && E.punto ? boton(`Pegar en ${pasoTexto(E.punto.paso)}`, () => pegar(), "Ctrl+V") : null]));
    return;
  }
  const fila = (txt, valor, menos, mas) => el("div", {className: "fila"}, [el("span", {textContent: txt}),
    el("button", {type: "button", textContent: "−", onclick: menos}), el("b", {textContent: valor}), el("button", {type: "button", textContent: "+", onclick: mas})]);
  const q = E.iman ? E.ajuste : 1;
  if (esLoop(r)) {
    ins.replaceChildren(el("div", {className: "datos"}, [
      el("b", {textContent: `Looper · loop ${r.slot}`}),
      el("div", {className: "fila"}, [el("span", {textContent: "Slot"}),
        el("select", {onchange: (ev) => cambio(() => { r.slot = parseInt(ev.target.value); })},
          Array.from({length: 16}, (_, i) => el("option", {value: i + 1, textContent: `Loop ${i + 1}`, selected: r.slot === i + 1})))]),
      fila("Empieza", pasoTexto(r.desde), () => cambio(() => { r.desde = Math.max(0, r.desde - q); }), () => cambio(() => { r.desde += q; })),
      fila("Largo", largoTexto(r.pasos), () => cambio(() => { r.pasos = Math.max(16, r.pasos - Math.max(q, 16)); }), () => cambio(() => { r.pasos += Math.max(q, 16); })),
      el("p", {className: "es-ayuda", textContent: "Yantra pide el slot medio compás antes y la MC-101 lo cambia en el uno. Al terminar la región (sin otra pegada) baja el volumen de la pista a 0."}),
      el("div", {className: "botones"}, [boton("Duplicar después", duplicar, "Ctrl+D"), boton("Copiar", copiar, "Ctrl+C"), boton("Borrar", borrar, "Supr")])]));
    return;
  }
  const clip = E.arreglo.clips[r.clip];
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
    el("div", {className: "botones"}, [boton("Explorar mutaciones", () => abrirExplorador(r.clip, r), "Variantes de este clip para armar la frase"),
      boton("Duplicar después", duplicar, "Ctrl+D"), boton("Copiar", copiar, "Ctrl+C"),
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

// «+ Pista»: los motores de Yantra que todavía no tienen pista (también el Looper) o una libre.
function pintarPistaNueva() {
  const hay = new Set(E.arreglo.pistas.map((p) => p.id));
  $("es-pista-nueva").replaceChildren(el("option", {value: "", textContent: "+ Pista…"}),
    ...E.motores.filter((m) => !hay.has(m.id)).map((m) => el("option", {value: m.id, textContent: `${m.nombre} · ${m.salida} ch ${m.canal}`})),
    el("option", {value: "_libre", textContent: "Pista libre (eliges máquina y canal)"}));
}

// Zoom manteniendo fijo el compás que está bajo el mouse (o el centro de la vista).
function zoomEn(factor, clientX) {
  const sc = $("es-scroll"), b = sc.getBoundingClientRect();
  const x = (clientX !== undefined ? clientX : b.left + b.width / 2) - b.left;
  const compas = (sc.scrollLeft + x - anchoCab()) / E.zoom;
  E.zoom = Math.max(4, Math.min(800, E.zoom * factor));
  pintar();
  sc.scrollLeft = Math.max(0, compas * E.zoom + anchoCab() - x);
}

// --- Captura ---

function pintarCaptura() {
  $("es-cap-motor").replaceChildren(...E.motores.filter((m) => m.tipo !== "looper").map((m) => el("option", {value: m.id, textContent: `${m.nombre} · ${m.salida} ch ${m.canal}`})));
  $("es-cap-parte").replaceChildren(el("option", {value: "", textContent: "Como suena ahora (sin parte)"}),
    ...E.partesTema.map((p) => el("option", {value: p.i, textContent: `${p.i + 1}. ${p.nombre}`})));
}

// --- Generar: elegir el tipo de secuencia y pedir 8 opciones con seeds nuevas ---

const NOMBRES_ESTILO = {rolling: "Rolling", galope: "Galope", arpegio3: "Arpegio", acido: "Ácido", psy_chill: "Psy chill",
  euclidiano: "Euclidiano", largas: "Notas largas", ambient: "Ambient", clasico: "Goa clásico (figuras)", psytrance: "Psytrance (figuras)",
  marbles: "Marbles", fullon: "Full-on", offbeat: "Offbeat", saltado: "Saltado", chillgressive: "Chillgressive", sincopado: "Sincopado",
  trote: "Trote", zenon: "Zenonesque", dub: "Dub", sub: "Sub"};
const NOMBRES_POS = {onbeat: "En el tiempo", offbeat: "Contratiempo", todos: "Todos los pasos", desplazado: "Desplazado"};
const GEN_FABRICA = {
  secuencia: {estilo: "clasico", figura: "auto", posicion: "offbeat", pulso: 1, octava: 0, densidad: 1, gate: 0.55, raga: ""},
  bajo: {estilo: "rolling", octava: 0, densidad: 1},
  pads: {progresion: "i_bII"},
};
const G = Object.assign({modo: "elegir", todo: false, aj: JSON.parse(JSON.stringify(GEN_FABRICA)), cand: [], sonando: -1},
  JSON.parse(localStorage.getItem("estudio:generar") || "{}"));
for (const t in GEN_FABRICA) G.aj[t] = Object.assign({}, GEN_FABRICA[t], G.aj[t] || {});
const guardarG = () => localStorage.setItem("estudio:generar", JSON.stringify({modo: G.modo, todo: G.todo, aj: G.aj}));
const tipoMotor = (mid) => mid.startsWith("sec") ? "secuencia" : mid === "bajo" ? "bajo" : mid === "pads" ? "pads" : "otro";

function pintarGenerar() {
  const mid = $("es-cap-motor").value, tipo = tipoMotor(mid), op = E.opciones || {};
  $("es-gen-yantra").setAttribute("aria-pressed", G.modo === "yantra" ? "true" : "false");
  $("es-gen-elegir").setAttribute("aria-pressed", G.modo === "elegir" ? "true" : "false");
  $("es-capturar").textContent = G.modo === "yantra" ? "Capturar (como está)" : "Generar 8 opciones";
  const cont = $("es-gen-campos");
  cont.replaceChildren();
  if (G.modo === "yantra") { cont.append(el("p", {className: "es-ayuda", textContent: "Toma lo que ese motor tiene ahora en Yantra, con su seed."})); return; }
  const aj = G.aj[tipo] || {};
  const set = (k, v) => { aj[k] = v; guardarG(); pintarGenerar(); };
  const sel = (txt, k, lista, nombres) => el("label", {}, [txt, el("select", {onchange: (ev) => set(k, isNaN(+ev.target.value) || ev.target.value === "" ? ev.target.value : +ev.target.value)},
    lista.map((v) => el("option", {value: v, textContent: (nombres && nombres[v]) || (v === "" ? "—" : String(v)), selected: String(aj[k]) === String(v)})))]);
  const rango = (txt, k, min, max, paso, fmt) => el("label", {}, [`${txt} · ${fmt(aj[k])}`,
    el("input", {type: "range", min, max, step: paso, value: aj[k], onchange: (ev) => set(k, parseFloat(ev.target.value))})]);
  const todo = el("label", {className: "es-check", title: "Activa «La seed también decide» en todos sus módulos: cada opción puede traer otro estilo, figura, ritmo y articulación"}, [
    el("input", {type: "checkbox", checked: G.todo, onchange: (ev) => { G.todo = ev.target.checked; guardarG(); pintarGenerar(); }}),
    "La seed decide todo (estilo incluido)"]);
  if (tipo === "secuencia") {
    const s = op.secuencia || {};
    const figuras = aj.estilo === "clasico" ? ["auto", ...(s.figura_clasico || [])] : aj.estilo === "psytrance" ? ["auto", ...(s.figura_psy || [])] : null;
    if (figuras && !figuras.includes(aj.figura)) aj.figura = "auto";
    cont.append(todo);
    if (!G.todo) {
      cont.append(sel("Estilo", "estilo", s.estilo || [], NOMBRES_ESTILO));
      if (figuras) cont.append(sel("Figura", "figura", figuras, {auto: "La elige la seed"}));
    }
    cont.append(el("div", {className: "dos"}, [sel("Posición", "posicion", s.posicion || [], NOMBRES_POS),
      sel("Velocidad", "pulso", [1, 2, 4, 8], {1: "Normal", 2: "½", 4: "¼", 8: "⅛"})]),
    el("div", {className: "dos"}, [sel("Octava", "octava", [-2, -1, 0, 1, 2], {"-2": "−2", "-1": "−1", 0: "0", 1: "+1", 2: "+2"}),
      sel("Raga", "raga", s.raga || [""], {"": "Sin raga"})]),
    rango("Densidad", "densidad", 0, 1, 0.05, (v) => `${Math.round(v * 100)} %`),
    rango("Largo de nota", "gate", 0.05, 1, 0.05, (v) => `${Math.round(v * 100)} %`));
  } else if (tipo === "bajo") {
    cont.append(todo);
    if (!G.todo) cont.append(sel("Estilo", "estilo", (op.bajo || {}).estilo || [], NOMBRES_ESTILO));
    cont.append(el("div", {className: "dos"}, [sel("Octava", "octava", [-2, -1, 0, 1, 2], {"-2": "−2", "-1": "−1", 0: "0", 1: "+1", 2: "+2"})]),
      rango("Densidad", "densidad", 0, 1, 0.05, (v) => `${Math.round(v * 100)} %`));
  } else if (tipo === "pads") {
    cont.append(sel("Progresión", "progresion", (op.pads || {}).progresion || [], {}));
  } else {
    cont.append(el("p", {className: "es-ayuda", textContent: "Para este motor cambia solo la seed (sus ajustes los tomas de Yantra)."}));
  }
}

function ajustesGenerar(mid) {
  const tipo = tipoMotor(mid), aj = Object.assign({}, G.aj[tipo] || {});
  if (G.todo && E.opciones && E.opciones[tipo]) { aj.ancla = E.opciones[tipo].ancla.join(","); delete aj.estilo; delete aj.figura; }
  return tipo === "otro" ? {} : aj;
}

function alBanco(clip, motor) {
  const igual = Object.entries(E.arreglo.clips).find(([, c]) => c.motor === clip.motor && c.compases === clip.compases
    && JSON.stringify(c.notas) === JSON.stringify(clip.notas));
  if (igual) { aviso(`Ya está en el banco: «${igual[1].nombre}»`); return; }
  const cid = id("c");
  cambio((a) => { a.clips[cid] = clip; });
  if (!E.arreglo.pistas.some((p) => p.id === motor)) {
    const m = E.motores.find((x) => x.id === motor);
    if (m) cambio((a) => a.pistas.push({id: m.id, nombre: m.nombre, salida: m.salida, canal: m.canal, tipo: "notas", color: COLORES[a.pistas.length % COLORES.length], mute: false, solo: false, calla_antes: 0}));
    pintarPistaNueva();
  }
  aviso(`«${clip.nombre}» en el banco`);
}

async function capturar() {
  const boton = $("es-capturar");
  const motor = $("es-cap-motor").value, parte = $("es-cap-parte").value, compases = parseInt($("es-cap-compases").value);
  const datos = {motor, parte: parte === "" ? null : parseInt(parte), compases};
  boton.disabled = true;
  try {
    if (G.modo === "yantra") {
      const {clip} = await api("/api/estudio/capturar", datos);
      if (!clip.notas.length) aviso("Ese motor no tocó nada ahí (¿está apagado en esa parte?)", true);
      else alBanco(clip, motor);
    } else {
      const r = await api("/api/estudio/generar", Object.assign(datos, {ajustes: ajustesGenerar(motor), cuantas: 8}));
      if (G.sonando >= 0) await api("/api/estudio/escuchar", {}).catch(() => {});
      G.cand = r.candidatas.map((x) => Object.assign(x, {motor})); G.sonando = -1;
      pintarCandidatas();
    }
  } catch (e) { aviso(e.message, true); }
  boton.disabled = false;
}

function pintarCandidatas() {
  const cont = $("es-candidatas");
  cont.replaceChildren();
  if (!G.cand.length) return;
  cont.append(el("div", {className: "fila", style: {display: "flex", justifyContent: "space-between", alignItems: "center"}}, [
    el("b", {textContent: "Opciones", style: {fontSize: "12px"}}),
    el("button", {type: "button", textContent: "Limpiar", style: {minHeight: "24px", fontSize: "11px", padding: "0 8px"}, onclick: async () => {
      if (G.sonando >= 0) await api("/api/estudio/escuchar", {}).catch(() => {});
      G.cand = []; G.sonando = -1; pintarCandidatas();
    }})]));
  G.cand.forEach((k, i) => {
    const c = k.clip;
    const pista = (E.arreglo.pistas.find((p) => p.id === k.motor) || E.arreglo.pistas.find((p) => p.tipo !== "looper") || {}).id;
    cont.append(el("div", {className: "es-cand" + (G.sonando === i ? " sonando" : ""), title: `Seed ${k.seed}`}, [
      el("div", {className: "fila"}, [el("span", {textContent: `${i + 1}. ${c.nombre}`}),
        el("button", {type: "button", textContent: G.sonando === i ? "■" : "▶", title: "Escuchar en su pista (con Modo Estudio)", onclick: async () => {
          try {
            if (G.sonando === i) { await api("/api/estudio/escuchar", {}); G.sonando = -1; }
            else {
              const r = await api("/api/estudio/escuchar", {pista, notas: c.notas, compases: c.compases}); G.sonando = i;
              if (!r.activo) aviso("Prende «Modo Estudio» para oírlo en la máquina", true);
            }
          } catch (e) { aviso(e.message, true); }
          pintarCandidatas();
        }}),
        el("button", {type: "button", textContent: "+ Banco", onclick: () => alBanco(c, k.motor)})]),
      el("div", {className: "mini", style: {backgroundImage: svgClip(c, 18), height: "18px", borderRadius: "4px", backgroundColor: "#0d0b17", backgroundSize: "100% 100%"}}),
      el("span", {className: "meta", style: {fontSize: "11px", color: "var(--mut)"}, textContent: `${c.notas.length} notas · seed ${k.seed}`})]));
  });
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


// --- Explorador de mutaciones (etapa 2) ---
// Parte de un clip (la «madre»), pide variantes con una dirección (densidad, largos, velocidad,
// ritmo), y arma una frase pieza a pieza. Arriba se transponen y ordenan las piezas sin mutarlas.

const X = {abierto: false};
const DIRS = {
  densidad: [["menos", "Menos"], ["igual", "Igual"], ["mas", "Más"]],
  largo: [["cortas", "Cortas"], ["igual", "Igual"], ["largas", "Largas"]],
  velocidad: [[2, "×2"], [1, "×1"], [0.5, "½"], [0.25, "¼"]],
  ritmo: [["igual", "Igual"], ["tiempo", "A tiempo"], ["contra", "Contratiempo"], ["corrido", "Corrido"], ["sincopa", "Síncopa"]],
};
const QUE = [["notas", "Notas"], ["ritmo", "Ritmo"], ["octava", "Octava"], ["largos", "Largos"], ["acentos", "Acentos"]];

// Transponer por grados de la escala del tema (sin salirse de ella).
function porGrados(n, k) {
  const esc = E.escala;
  if (!k || !esc || !esc.length) return n;
  let i = 0, mejor = 1e9;
  esc.forEach((m, j) => { if (Math.abs(m - n) < mejor) { mejor = Math.abs(m - n); i = j; } });
  return esc[Math.max(0, Math.min(esc.length - 1, i + k))];
}

function abrirExplorador(cid, region) {
  const c = E.arreglo.clips[cid];
  if (!c) return;
  const bloque = 1, T = bloque * TPC;
  const piezas = [];
  for (let k = 0; k < c.compases; k += bloque) {
    piezas.push({notas: c.notas.filter((n) => n[0] >= k * TPC && n[0] < k * TPC + T).map((n) => [n[0] - k * TPC, n[1], n[2], Math.min(n[3], k * TPC + T - n[0])]),
      grados: 0, etiqueta: `Madre ${k + 1}`, madre: true});
  }
  const pista = (region && region.pista) || (E.arreglo.pistas.find((p) => p.id === c.motor) || E.arreglo.pistas.find((p) => p.tipo !== "looper") || {}).id;
  Object.assign(X, {abierto: true, cid, region: region ? region.id : null, madre: piezas.map((p) => p.notas), bloque, piezas,
    slot: piezas.length, desde: "anterior", candidatas: [], elegida: -1, pista, escuchando: false,
    o: {densidad: "igual", largo: "igual", velocidad: 1, ritmo: "igual", que: ["notas", "ritmo"], intensidad: 0.35, primero: true, raiz: true, remate: false}});
  $("es-explorador").hidden = false;
  pedirCandidatas();
  pintarExplorador();
}

function cerrarExplorador() {
  if (X.escuchando) api("/api/estudio/escuchar", {}).catch(() => {});
  X.abierto = false;
  $("es-explorador").hidden = true;
}

const notasPieza = (p) => p.notas.map(([t, n, v, d]) => [t, porGrados(n, p.grados), v, d]);
function notasFrase() {
  const T = X.bloque * TPC, res = [];
  X.piezas.forEach((p, i) => { for (const [t, n, v, d] of notasPieza(p)) res.push([i * T + t, n, v, d]); });
  return res;
}

// De qué se mutan las candidatas: la madre (la pieza de la madre que corresponde) o la pieza anterior.
function baseMutacion() {
  const i = X.slot;
  if (X.desde === "madre" || i === 0) return X.madre[i % X.madre.length];
  const ant = X.piezas[Math.min(i, X.piezas.length) - 1];
  return ant ? notasPieza(ant) : X.madre[0];
}

async function pedirCandidatas(nuevaSeed) {
  try {
    const r = await api("/api/estudio/mutar", {notas: baseMutacion(), compases: X.bloque, opciones: X.o, cuantas: 8,
      seed: nuevaSeed ? undefined : X.seed});
    X.seed = r.seed; X.candidatas = r.candidatas; X.elegida = -1;
    pintarExplorador();
  } catch (e) { aviso(e.message, true); }
}

async function escucharFrase(notas, compases) {
  if (!X.pista) return aviso("Elige en qué pista escuchar", true);
  try {
    const r = await api("/api/estudio/escuchar", {pista: X.pista, notas, compases});
    X.escuchando = true;
    if (!r.activo) aviso("Prende «Modo Estudio» para oírlo en la máquina", true);
  } catch (e) { aviso(e.message, true); }
  pintarExplorador();
}

function ponerEnSlot(notas, etiqueta) {
  const p = {notas: notas.map((x) => x.slice()), grados: 0, etiqueta, madre: false};
  if (X.slot >= X.piezas.length) X.piezas.push(p); else X.piezas[X.slot] = p;
}

function svgNotas(notas, compases, alto, marca) {
  return svgClip({compases, notas}, alto);
}

function pintarExplorador() {
  if (!X.abierto) return;
  const c = E.arreglo.clips[X.cid];
  const cont = $("es-explorador");
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const chips = (clave, lista) => el("div", {className: "x-chips"}, lista.map(([v, t]) => boton(t, () => { X.o[clave] = v; pedirCandidatas(); },
    {"aria-pressed": X.o[clave] === v ? "true" : "false"})));
  const T = X.bloque * TPC, total = Math.max(1, X.piezas.length) * X.bloque;
  // Piezas (arriba): transponer por grados y ordenar sin mutar.
  const piezas = el("div", {className: "x-piezas"}, [
    ...X.piezas.map((p, i) => el("div", {className: "x-pieza" + (i === X.slot ? " sel" : "") + (p.madre ? " madre" : ""), onclick: () => { X.slot = i; pedirCandidatas(); }}, [
      el("b", {textContent: `c${i * X.bloque + 1}`}), el("span", {textContent: p.etiqueta}),
      el("span", {className: "gr", textContent: p.grados ? `${p.grados > 0 ? "+" : ""}${p.grados} gr` : ""}),
      el("div", {className: "x-mini", style: {backgroundImage: svgNotas(notasPieza(p), X.bloque, 30)}}),
      el("div", {className: "x-pbotones"}, [
        boton("▲", (ev) => { ev.stopPropagation(); p.grados += 1; pintarExplorador(); }, {title: "Subir un grado (sin mutar)"}),
        boton("▼", (ev) => { ev.stopPropagation(); p.grados -= 1; pintarExplorador(); }, {title: "Bajar un grado"}),
        boton("◀", (ev) => { ev.stopPropagation(); if (i) { X.piezas.splice(i - 1, 0, X.piezas.splice(i, 1)[0]); X.slot = i - 1; pintarExplorador(); } }, {title: "Mover antes"}),
        boton("▶", (ev) => { ev.stopPropagation(); if (i < X.piezas.length - 1) { X.piezas.splice(i + 1, 0, X.piezas.splice(i, 1)[0]); X.slot = i + 1; pintarExplorador(); } }, {title: "Mover después"}),
        boton("⧉", (ev) => { ev.stopPropagation(); X.piezas.splice(i + 1, 0, Object.assign({}, p, {notas: p.notas.map((x) => x.slice())})); pintarExplorador(); }, {title: "Repetir"}),
        boton("×", (ev) => { ev.stopPropagation(); X.piezas.splice(i, 1); X.slot = Math.min(X.slot, X.piezas.length); pintarExplorador(); }, {title: "Quitar"})])])),
    el("div", {className: "x-pieza nueva" + (X.slot >= X.piezas.length ? " sel" : ""), onclick: () => { X.slot = X.piezas.length; pedirCandidatas(); }},
      [el("b", {textContent: "+"}), el("span", {textContent: "Compás siguiente: elige abajo"})])]);
  const roll = el("div", {className: "x-roll", style: {backgroundImage: svgNotas(notasFrase(), total, 150)}},
    X.piezas.map((_, i) => el("div", {className: "es-grilla parte", style: {left: (100 * i / X.piezas.length) + "%"}})));
  if (X.slot < X.piezas.length) roll.append(el("div", {className: "x-slot", style: {left: (100 * X.slot / X.piezas.length) + "%", width: (100 / X.piezas.length) + "%"}}));
  const cands = el("div", {className: "x-cands"}, X.candidatas.map((k, i) => el("div", {className: "x-cand" + (i === X.elegida ? " sel" : ""),
    onclick: () => { X.elegida = i; ponerEnSlot(k.notas, `Mut ${i + 1}`); pintarExplorador(); if (X.escuchando) escucharFrase(notasFrase(), Math.max(1, X.piezas.length) * X.bloque); }}, [
    el("div", {className: "fila"}, [el("b", {textContent: `Mutación ${i + 1}`}), el("span", {className: "mut", textContent: k.seed})]),
    el("div", {className: "x-mini grande", style: {backgroundImage: svgNotas(k.notas, X.bloque, 60)}}),
    el("span", {className: "mut", textContent: `${k.notas.length} notas · ${k.distancia < 0.25 ? "muy cerca" : k.distancia < 0.5 ? "cerca" : k.distancia < 0.8 ? "media" : "lejana"}`})])));
  const lado = el("aside", {className: "x-lado"}, [
    el("h3", {textContent: "Mutar desde"}),
    el("div", {className: "x-chips"}, [["anterior", "Compás anterior"], ["madre", "La madre"]].map(([v, t]) =>
      boton(t, () => { X.desde = v; pedirCandidatas(); }, {"aria-pressed": X.desde === v ? "true" : "false"}))),
    el("h3", {textContent: "Dirección"}),
    el("label", {textContent: "Densidad"}), chips("densidad", DIRS.densidad),
    el("label", {textContent: "Largo de notas"}), chips("largo", DIRS.largo),
    el("label", {textContent: "Velocidad"}), chips("velocidad", DIRS.velocidad),
    el("label", {textContent: "Ritmo"}), chips("ritmo", DIRS.ritmo),
    el("h3", {textContent: "Qué muta"}),
    el("div", {className: "x-chips"}, QUE.map(([v, t]) => boton(t, () => {
      X.o.que = X.o.que.includes(v) ? X.o.que.filter((x) => x !== v) : X.o.que.concat(v); pedirCandidatas();
    }, {"aria-pressed": X.o.que.includes(v) ? "true" : "false"}))),
    el("label", {textContent: `Intensidad · ${Math.round(X.o.intensidad * 100)} %`}),
    el("input", {type: "range", min: 0, max: 100, value: Math.round(X.o.intensidad * 100), onchange: (ev) => { X.o.intensidad = ev.target.value / 100; pedirCandidatas(); }}),
    el("h3", {textContent: "Candados"}),
    el("div", {className: "x-chips"}, [["primero", "Primera nota"], ["raiz", "Nota raíz"], ["remate", "Remata (resuelve)"]].map(([v, t]) =>
      boton(t, () => { X.o[v] = !X.o[v]; pedirCandidatas(); }, {"aria-pressed": X.o[v] ? "true" : "false"})))]);
  const pistas = E.arreglo.pistas.filter((p) => p.tipo !== "looper");
  cont.replaceChildren(el("div", {className: "x-caja"}, [
    el("header", {className: "x-top"}, [
      el("b", {textContent: `Explorador de mutaciones · ${c ? c.nombre : ""}`}),
      el("label", {}, ["Escuchar en ", el("select", {onchange: (ev) => { X.pista = ev.target.value; if (X.escuchando) escucharFrase(notasFrase(), Math.max(1, X.piezas.length) * X.bloque); }},
        pistas.map((p) => el("option", {value: p.id, textContent: p.nombre, selected: p.id === X.pista})))]),
      boton(X.escuchando ? "Escuchando la frase ■" : "Escuchar la frase", () => X.escuchando
        ? api("/api/estudio/escuchar", {}).then(() => { X.escuchando = false; pintarExplorador(); })
        : escucharFrase(notasFrase(), Math.max(1, X.piezas.length) * X.bloque), {"aria-pressed": X.escuchando ? "true" : "false"}),
      boton("Guardar en el banco", () => guardarFrase(false), {className: "es-primario"}),
      X.region ? boton("Guardar y poner en la región", () => guardarFrase(true)) : null,
      boton("Cerrar", cerrarExplorador)]),
    el("section", {className: "x-frase"}, [
      el("div", {className: "fila"}, [el("b", {textContent: `Frase · ${X.piezas.length * X.bloque} compases`}),
        el("span", {className: "mut", textContent: "▲▼ transpone por grados sin mutar · ◀ ▶ ordena · ⧉ repite"})]),
      piezas, roll]),
    el("div", {className: "x-medio"}, [
      el("section", {className: "x-candidatas"}, [
        el("div", {className: "fila"}, [el("b", {textContent: X.slot < X.piezas.length ? `Mutaciones para el compás ${X.slot * X.bloque + 1}` : "Mutaciones para el compás siguiente"}),
          boton("Otras 8", () => pedirCandidatas(true))]),
        cands]),
      lado])]));
}

function guardarFrase(enRegion) {
  if (!X.piezas.length) return aviso("La frase está vacía", true);
  const madre = E.arreglo.clips[X.cid];
  const compases = X.piezas.length * X.bloque;
  const familia = madre.familia || X.cid;
  const n = Object.values(E.arreglo.clips).filter((c) => c.familia === familia).length + 1;
  const cid = id("c");
  const clip = {nombre: `${madre.nombre.split(" · var")[0]} · var ${n}`.slice(0, 48), origen: madre.origen, motor: madre.motor, parte: madre.parte,
    estilo: madre.estilo, seed: madre.seed, fav: false, familia, compases, notas: notasFrase()};
  cambio((a) => {
    a.clips[cid] = clip;
    if (enRegion) {
      const r = a.regiones.find((x) => x.id === X.region);
      if (r) { r.clip = cid; r.recorte = 0; if (r.pasos < compases * 16) r.pasos = compases * 16; }
    }
  });
  aviso(`«${clip.nombre}» en el banco${enRegion ? " y en la región" : ""}`);
}

// --- Arranque ---

async function iniciar() {
  const d = await api("/api/estudio");
  E.arreglo = d.arreglo; E.escala = d.escala || []; E.opciones = d.opciones || {}; E.motores = d.motores; E.partesTema = d.partesTema || d.partes_tema; E.salidas = d.salidas; E.estado = d.estado;
  pintarCaptura();
  prepararRegla();
  pintar();
  $("es-capturar").onclick = capturar;
  $("es-cap-motor").onchange = pintarGenerar;
  $("es-gen-yantra").onclick = () => { G.modo = "yantra"; guardarG(); pintarGenerar(); };
  $("es-gen-elegir").onclick = () => { G.modo = "elegir"; guardarG(); pintarGenerar(); };
  pintarGenerar();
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
  $("es-zmas").onclick = () => zoomEn(1.4);
  $("es-zmenos").onclick = () => zoomEn(1 / 1.4);
  $("es-scroll").addEventListener("wheel", (ev) => {
    if (!ev.ctrlKey && !ev.metaKey) return;      // Ctrl + rueda: zoom donde está el mouse
    ev.preventDefault();
    zoomEn(ev.deltaY < 0 ? 1.2 : 1 / 1.2, ev.clientX);
  }, {passive: false});
  $("es-iman").onclick = () => { E.iman = !E.iman; localStorage.setItem("estudio:iman", E.iman ? "1" : "0"); $("es-iman").setAttribute("aria-pressed", E.iman ? "true" : "false"); };
  $("es-iman").setAttribute("aria-pressed", E.iman ? "true" : "false");
  $("es-partes").onclick = async () => {
    try { const r = await api("/api/estudio/partes", {}); E.historia.push(JSON.stringify(E.arreglo)); E.arreglo.partes = r.partes; pintar(); aviso("Regla al día con las partes del tema"); }
    catch (e) { aviso(e.message, true); }
  };
  pintarPistaNueva();
  $("es-pista-nueva").onchange = (ev) => {
    const v = ev.target.value;
    ev.target.value = "";
    if (!v) return;
    const m = v === "_libre" ? {id: id("p"), nombre: `Pista ${E.arreglo.pistas.length + 1}`, salida: E.salidas[0] || "", canal: 1, tipo: "notas"}
      : E.motores.find((x) => x.id === v);
    if (!m) return;
    cambio((a) => a.pistas.push({id: m.id, nombre: m.nombre, salida: m.salida, canal: m.canal, tipo: m.tipo || "notas", nivel: 100,
      color: COLORES[a.pistas.length % COLORES.length], mute: false, solo: false, calla_antes: 0}));
    pintarPistaNueva();
  };
  $("es-modo").onchange = async (ev) => {
    try {
      E.estado = await api("/api/estudio/modo", {activo: ev.target.checked});
      aviso(ev.target.checked ? "Modo Estudio: la Raspberry toca el arreglo" : "Modo Estudio apagado: vuelve el motor generativo");
    } catch (e) { aviso(e.message, true); ev.target.checked = !ev.target.checked; }
  };
  document.addEventListener("keydown", (ev) => {
    if (ev.target.matches("input, select, textarea")) return;
    if (X.abierto) { if (ev.key === "Escape") cerrarExplorador(); return; }
    const ctrl = ev.ctrlKey || ev.metaKey, k = ev.key.toLowerCase();
    if (ctrl && k === "z") { ev.preventDefault(); deshacer(); }
    else if (ctrl && k === "c") { if (copiar()) ev.preventDefault(); }
    else if (ctrl && k === "x") { ev.preventDefault(); cortar(); }
    else if (ctrl && k === "v") { ev.preventDefault(); pegar(); }
    else if (ctrl && k === "d") { ev.preventDefault(); duplicar(); }
    else if (ev.key === "Delete" || ev.key === "Backspace") { if (E.sels.size || E.rango) { ev.preventDefault(); borrar(); } }
    else if (k === "s" && !ctrl && E.sels.size) { ev.preventDefault(); dividir(); }
    else if (ctrl && k === "a") { ev.preventDefault(); elegir(E.arreglo.regiones.map((r) => r.id)); E.rango = null; pintar(); }
    else if (ev.key === "Escape") { E.rango = null; elegir([]); pintar(); }
  });
  $("es-ajuste").onchange = (ev) => { E.ajuste = parseInt(ev.target.value); localStorage.setItem("estudio:ajuste", ev.target.value); };
  $("es-ajuste").value = String(E.ajuste);
  sondear();
}

iniciar().catch((e) => aviso("No pude cargar el Estudio: " + e.message, true));
