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
  const armAntes = JSON.stringify(E.arreglo.armonia);
  fn(E.arreglo);
  if (typeof sincronizarTema === "function") sincronizarTema(E.arreglo);
  if (JSON.stringify(E.arreglo.armonia) !== armAntes && typeof programarReajuste === "function") programarReajuste();
  pintar();
  guardar();
}
// Se guarda de a uno y desde la versión que se conoce (E.rev): si el Taller u otra pantalla guardó antes, no se le pisa.
function guardar() {
  clearTimeout(E.guardando);
  E.guardando = setTimeout(() => { E.guardando = null; guardarYa(); }, 350);
}
function guardarYa() {
  E.cola = (E.cola || Promise.resolve()).then(async () => {
    E.guardandoAhora = true;
    try {
      const r = await api("/api/estudio", {arreglo: Object.assign({}, E.arreglo, {rev: E.rev || 0})});
      if (r.recargar) { await recargarArreglo(); aviso("El tema cambió en otra pantalla justo antes: quedó lo de allá. Repite tu último cambio.", true); }
      else if (r.rev) E.rev = r.rev;
    }
    catch (e) { aviso("No se guardó: " + e.message, true); }
    finally { E.guardandoAhora = false; }
  });
  return E.cola;
}
// Antes de salir a otra pantalla: lo pendiente queda guardado.
async function guardarPendiente() {
  if (E.guardando) { clearTimeout(E.guardando); E.guardando = null; await guardarYa(); } else await E.cola;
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
  if (ids.length) E.trans = E.mzSel = null;
  // Elegir otra cosa descarta la opción que se estaba probando (si no, quedaba dibujada encima).
  if (P && P.enLugar && !ids.includes(P.enLugar.rid)) { P = null; api("/api/estudio/escuchar", {}).catch(() => {}); }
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

// Lo que se movió, alargó o soltó encima manda: lo que quedaba debajo en esa pista se corta (nunca
// dos regiones sonando una arriba de la otra).
function aplanar(ganan) {
  const ids = new Set(ganan.map((r) => r.id));
  const quedan = E.arreglo.regiones.filter((r) => ids.has(r.id));
  E.arreglo.regiones = E.arreglo.regiones.filter((r) => !ids.has(r.id));
  for (const r of quedan) vaciar(r.desde, r.desde + r.pasos, [r.pista]);
  E.arreglo.regiones.push(...quedan);
}

// Un tema guardado con regiones encimadas (de antes de aplanar): la que está más adelante en la lista manda.
function sinPisadas() {
  const rs = E.arreglo.regiones;
  const hay = rs.some((r, i) => rs.some((x, j) => j !== i && x.pista === r.pista && x.desde < r.desde + r.pasos && r.desde < x.desde + x.pasos));
  if (!hay) return false;   // (antes avisaba aunque no hubiera nada encimado: solo cambiaba el orden)
  const antes = JSON.stringify(E.arreglo.regiones);
  for (const r of [...E.arreglo.regiones].reverse()) if (E.arreglo.regiones.includes(r)) aplanar([r]);
  return JSON.stringify(E.arreglo.regiones) !== antes;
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
  pintarArmonia(anchoCarril);
  pintarTonica(anchoCarril);
  pintarPistas(anchoCarril);
  pintarClips();
  pintarEditor();
  $("es-loop").setAttribute("aria-pressed", a.loop.activo ? "true" : "false");
  $("es-sub").textContent = `${a.tema.nombre} · ${a.tema.tonica} ${NOMBRE_ESCALA(a.tema.escala)} · ${a.partes.reduce((s, p) => s + p.compases, 0)} compases`;
  pintarCursor();
}

// Qué escenas se componen a mano: las ★1/★2/★3 de la parte o, sin marcas, la madre o la de más energía.
function puntosComponer(a) {
  let marcas = a.partes.map((p, i) => ({i, n: p.punto || 0})).filter((x) => x.n).sort((x, y) => x.n - y.n);
  if (!marcas.length) {
    let i = a.partes.findIndex((p) => p.cria && p.cria.madre);
    if (i < 0) {
      const es = a.partes.map((p) => p.energia ?? 0.5), max = Math.max(...es);
      i = max > Math.min(...es) ? es.indexOf(max) : -1;       // todas iguales: no hay un clímax que señalar
    }
    marcas = i < 0 ? [] : [{i, n: 0}];
  }
  const res = new Map(marcas.map((x) => [x.i, {n: x.n || "", llena: Criar.aMano(a, x.i), ahora: false}]));
  const uno = [...res.values()][0];                          // solo la principal pide componerse; ★2 y ★3 son opcionales
  if (uno && !uno.llena) uno.ahora = true;
  return res;
}
function pintarRegla(ancho) {
  const r = $("es-regla");
  r.style.width = ancho + "px";
  r.replaceChildren();
  let x = 0;
  const puntos = puntosComponer(E.arreglo);
  E.arreglo.partes.forEach((p, i) => {
    const n = el("div", {className: "es-parte" + (E.tab === "estructura" && E.parteSel === i ? " sel" : ""), title: `${p.nombre} · ${p.compases} compases · clic: editarla · borde: alargarla`,
      style: {left: px(x) + "px", width: (px(p.compases) - 2) + "px", background: COLOR_TIPO[p.tipo] || "#4a4878"}},
      [el("span", {textContent: (puntos.has(i) ? `★${puntos.get(i).n} ${puntos.get(i).ahora ? "Compón aquí · " : puntos.get(i).n > 1 && !puntos.get(i).llena ? "opcional · " : ""}` : "") + p.nombre}), el("div", {className: "pborde"})]);
    if (puntos.has(i)) {
      const q = puntos.get(i), que = q.n > 1 ? `Cima del arco ${q.n} (opcional): vacía, sale de la anterior` : "Cima del primer arco: compónla primero";
      n.classList.add("madre"); n.title = `${que}${q.llena ? "" : " · aún sin notas"} · ${n.title}`;
    }
    n.addEventListener("pointerdown", (ev) => {
      ev.stopPropagation(); ev.preventDefault();
      if (ev.target.classList.contains("pborde")) return estirarParte(ev, i);
      E.parteSel = i; E.tab = "estructura"; localStorage.setItem("estudio:tab", "estructura"); pintar();
    });
    r.append(n);
    x += p.compases;
  });
  const paso = E.zoom >= 60 ? 1 : E.zoom >= 30 ? 2 : E.zoom >= 15 ? 4 : E.zoom >= 8 ? 8 : 16;
  for (let c = 0; c < totalCompases(); c += paso) {
    r.append(el("div", {className: "es-compas", style: {left: px(c) + "px"}, textContent: String(c + 1)}));
  }
  const lp = E.arreglo.loop;
  r.append(el("div", {className: "es-loopzona" + (lp.activo ? "" : " apagado"), style: {left: px(lp.desde) + "px", width: px(lp.hasta - lp.desde) + "px"}}));
  // La barra del loop (como el «loop brace» de Ableton): arrastrar la barra la mueve, sus bordes la
  // alargan o acortan, un clic la prende o apaga; arrastrar en la franja vacía dibuja un loop nuevo.
  const franja = el("div", {className: "es-loopfranja", title: "Franja del loop: arrastra para dibujar uno nuevo"});
  const brace = el("div", {className: "es-brace" + (lp.activo ? "" : " apagado"), style: {left: px(lp.desde) + "px", width: px(lp.hasta - lp.desde) + "px"},
    title: `Loop ${lp.desde + 1} → ${lp.hasta + 1} (${lp.hasta - lp.desde} c) · ${lp.activo ? "prendido" : "apagado"} · clic: ${lp.activo ? "apagar" : "prender"} · arrastra: mover · bordes: largo`},
    [el("div", {className: "es-brace-borde izq"}), el("span", {textContent: `${lp.hasta - lp.desde} c`}), el("div", {className: "es-brace-borde der"})]);
  franja.append(brace);
  r.append(franja);
  franja.addEventListener("pointerdown", (ev) => arrastrarLoop(ev, franja, brace));
  r.append(el("div", {className: "es-cue", title: "Aquí parte el Play", style: {left: px(E.arreglo.desde) + "px"}}));
  for (const t of E.arreglo.transiciones || []) {
    const n = el("div", {className: "es-trans" + (t.id === E.trans ? " sel" : "") + (t.on === false ? " off" : ""),
      style: {left: xp(t.desde) + "px", width: Math.max(14, xp(t.hasta - t.desde)) + "px"},
      title: `${(RECETAS_T.find((r) => r[0] === t.receta) || ["", ""])[1]} · seed ${hexSeed(t.seed)} · el uno en ${pasoTexto(t.hasta)} (clic: editarla)`},
      [el("div", {className: "tr-borde izq", title: "Arrastra: dónde empieza"}), el("span", {textContent: `⤳ ${(RECETAS_T.find((r) => r[0] === t.receta) || ["", ""])[1]}`}),
        el("div", {className: "tr-borde der", title: "Arrastra: dónde cae el uno"})]);
    // Arrastrar la banda la mueve (fill, hueco y el uno juntos); sus bordes cambian dónde empieza y dónde cae el uno.
    n.addEventListener("pointerdown", (ev) => {
      ev.stopPropagation(); ev.preventDefault();
      const modo = ev.target.classList.contains("izq") ? "izq" : ev.target.classList.contains("der") ? "der" : "mover";
      const x0 = ev.clientX, a0 = t.desde, b0 = t.hasta, porPaso = E.zoom / 16;
      let movio = false, na = a0, nb = b0;
      const mv = (e) => {
        if (!movio && Math.abs(e.clientX - x0) < 4) return;
        movio = true;
        const d = ajustar((e.clientX - x0) / porPaso);
        if (modo === "izq") na = Math.max(0, Math.min(b0 - 1, a0 + d));
        else if (modo === "der") nb = Math.max(a0 + 1, b0 + d);
        else { na = Math.max(0, a0 + d); nb = na + (b0 - a0); }
        n.style.left = xp(na) + "px"; n.style.width = Math.max(14, xp(nb - na)) + "px";
      };
      const up = () => {
        window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up);
        E.trans = t.id; E.mzSel = null; P = null;
        if (!movio) return pintar();
        cambio((x) => { const y = (x.transiciones || []).find((z) => z.id === t.id); if (y) { y.desde = na; y.hasta = nb; } });
        aviso(`Transición: ${pasoTexto(na)} → el uno en ${pasoTexto(nb)}`);
      };
      window.addEventListener("pointermove", mv); window.addEventListener("pointerup", up);
    });
    r.append(n);
  }
  pintarBloquesMezcla(r);
}

// Arrastrar el borde de una parte: la alarga o acorta (lo que sigue se corre).
function estirarParte(ev, i) {
  const x0 = ev.clientX, c0 = E.arreglo.partes[i].compases;
  const marca = (n) => { const ps = document.querySelectorAll("#es-regla .es-parte"); if (ps[i]) ps[i].style.width = (px(n) - 2) + "px"; };
  let n = c0;
  const mover = (e) => { n = Math.max(1, c0 + Math.round((e.clientX - x0) / E.zoom)); marca(n); };
  const soltar = () => {
    window.removeEventListener("pointermove", mover); window.removeEventListener("pointerup", soltar);
    E.parteSel = i; E.tab = "estructura";
    if (n !== c0) cambiarLargoParte(i, n - c0); else pintar();
  };
  window.addEventListener("pointermove", mover); window.addEventListener("pointerup", soltar);
}

// La pista de armonía: un bloque por tramo con su progresión o viaje; clic para editarlo,
// el borde derecho mueve el límite con el siguiente.
function pintarArmonia(ancho) {
  const c = $("es-arm");
  c.style.width = ancho + "px";
  c.replaceChildren();
  E.arreglo.armonia.forEach((b, i) => {
    const n = el("div", {className: "es-bloque" + (E.tab === "armonia" && E.armSel === i ? " sel" : "") + (b.modo === "viaje" ? " viaje" : ""),
      style: {left: px(b.desde) + "px", width: (px(b.compases) - 2) + "px"}, title: textoBloque(b)},
      [el("span", {className: "bt", textContent: `${b.tonica} ${NOMBRE_ESCALA(b.escala)}${b.tono ? ` ${b.tono > 0 ? "+" : ""}${b.tono}` : ""} · ${b.modo === "viaje" ? "viaje" : b.progresion.replace(/_/g, "–")}`}),
        el("div", {className: "pborde"})]);
    if (E.zoom >= 12) {
      const camino = caminoBloque(b);
      for (let k = 0; k < b.compases; k += b.cada) {
        const g = camino[Math.floor(k / b.cada) % camino.length];
        n.append(el("span", {className: "es-grado", style: {left: px(k) + "px"}, textContent: ROMANOS[((g % 7) + 7) % 7] || g}));
      }
    }
    n.addEventListener("pointerdown", (ev) => {
      ev.preventDefault();
      if (ev.target.classList.contains("pborde") && i + 1 < E.arreglo.armonia.length) return moverLimite(ev, i);
      E.armSel = i; E.tab = "armonia"; localStorage.setItem("estudio:tab", "armonia");
      E.punto = {paso: Math.round((ev.clientX - c.getBoundingClientRect().left) / E.zoom) * 16, pista: (E.punto || {}).pista || (E.arreglo.pistas[0] || {}).id};
      pintar();
    });
    c.append(n);
  });
}
function moverLimite(ev, i) {
  const a = E.arreglo.armonia[i], b = E.arreglo.armonia[i + 1], x0 = ev.clientX, c0 = a.compases, tot = a.compases + b.compases;
  let n = c0;
  const mover = (e) => { n = Math.max(1, Math.min(tot - 1, c0 + Math.round((e.clientX - x0) / E.zoom))); const bs = document.querySelectorAll("#es-arm .es-bloque"); if (bs[i]) bs[i].style.width = (px(n) - 2) + "px"; };
  const soltar = () => {
    window.removeEventListener("pointermove", mover); window.removeEventListener("pointerup", soltar);
    if (n !== c0) cambio(() => { a.compases = n; b.desde = a.desde + n; b.compases = tot - n; }); else pintar();
  };
  window.addEventListener("pointermove", mover); window.addEventListener("pointerup", soltar);
}

// En qué compás de su parte cae el compás `c` del tema (para que los remates caigan al final de la frase).
function compasEnParte(c) {
  const ini = inicioPartes().filter((x) => x <= c);
  return ini.length ? c - ini[ini.length - 1] : c;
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
    // Mientras pruebas opciones, la región que se reemplaza no se dibuja: la opción ocupa su lugar
    // (antes quedaba la opción dibujada encima de la región y parecían dos).
    const bajoP = (r) => P && P.pista === p.id && P.tipo !== "armonia" && r.desde >= P.a && r.desde + r.pasos <= P.b;
    for (const r of E.arreglo.regiones.filter((r) => r.pista === p.id && !bajoP(r))) carril.append(nodoRegion(r, p));
    if (p.tipo !== "looper" && (Object.keys(p.auto || {}).length || (p.patches || []).length)) carril.append(capaAuto(p, ancho, document.body.classList.contains("finas") ? 30 : 98));
    if (E.punto && E.punto.pista === p.id) carril.append(el("div", {className: "es-punto", style: {left: xp(E.punto.paso) + "px"}}));
    if (p.id === "pads" && p.vivo) {
      const propias = E.arreglo.regiones.filter((r) => r.pista === "pads");
      E.arreglo.armonia.forEach((b, bi) => {
        const a0 = b.desde * 16, b0 = (b.desde + b.compases) * 16;
        if (propias.some((r) => r.desde < b0 && a0 < r.desde + r.pasos)) return;
        const d = el("div", {className: "es-padvivo", style: {left: xp(a0) + "px", width: Math.max(4, xp(b0 - a0) - 2) + "px", borderColor: p.color},
          title: "Pad en vivo (clic: su armonía)"}, [el("span", {textContent: b.modo === "viaje" ? `Pad en vivo · viaje ${b.viaje}` : `Pad en vivo · ${caminoBloque(b).map(romano).join("–")}${b.propia === false ? " · del tema" : ""}`})]);
        d.addEventListener("pointerdown", (ev) => { ev.stopPropagation(); E.armSel = bi; E.tab = "armonia"; E.trans = E.mzSel = null; elegir([]); E.rango = null; pintar(); });
        carril.append(d);
      });
    }
    for (const t of E.arreglo.transiciones || []) {
      if (t.on === false) continue;
      const usa = [t.bateria, t.fx, t.sinte, t.filtro].some((c) => c.on && c.pista === p.id);
      if (t.hueco.includes(p.id) || usa) carril.append(el("div", {className: "es-hueco" + (usa ? " usa" : "") + (t.id === E.trans ? " sel" : ""), style: {left: xp(t.desde) + "px", width: xp(t.hasta - t.desde) + "px"},
        title: usa ? "La transición toca aquí" : "Calla por la transición"}));
    }
    if (p.fin && p.fin.activo && (p.tipo || "notas") === "notas" && p.id !== "pads") {
      // La capa «Fin de frase»: una marca en cada fin de frase (clic: elegirla y cambiar solo esa).
      for (const f of finesDe(p)) {
        const z = zonaFin(p, f), modo = z ? z.modo : "auto";
        const sel = E.finSel && E.finSel.pista === p.id && E.finSel.paso === f;
        const m = el("div", {className: `es-fin ${modo}` + (sel ? " sel" : ""), style: {left: xp(f - 4) + "px", width: Math.max(4, xp(4) - 1) + "px"},
          title: `Fin de frase · ${pasoTexto(f)} · ${NOMBRE_MODO_FIN[modo]} (clic: cambiar solo esta)`});
        m.addEventListener("pointerdown", (ev) => { ev.stopPropagation(); E.finSel = {pista: p.id, paso: f}; E.tab = "auto"; E.punto = {pista: p.id, paso: f - 1}; pintar(); });
        carril.append(m);
      }
    }
    for (const g of ["bateria", "kit"].includes(p.tipo) ? p.golpes || [] : []) {   // el carril FX: un rombo por golpe
      carril.append(el("div", {className: "es-golpe", style: {left: xp(g[0]) + "px"}, title: `${pasoTexto(g[0])} · ${p.tipo === "kit" ? nombreFilaKit(p, g[1]) : `D${g[1]}`}${g[4] ? ` · deja sonar ${g[4] / 16} c` : ""}`}));
      if (g[4]) carril.append(el("div", {className: "es-golpe-cola", style: {left: xp(g[0]) + "px", width: xp(g[4]) + "px"}}));
    }
    if (P && P.pista === p.id) {
      const o = P.opciones[P.i], comp = P.compases || Math.ceil((P.b - P.a) / 16);
      carril.append(el("div", {className: "es-propuesta", style: {left: xp(P.a) + "px", width: Math.max(3, xp(P.b - P.a) - 2) + "px",
        borderColor: p.color, backgroundImage: svgClip({compases: comp, notas: o.notas}, 40), backgroundSize: `${px(comp)}px 40px`}},
        [el("div", {className: "rt", textContent: `${P.i + 1}/${P.opciones.length} · ${o.nombre}`})]));
    }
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
        cambio((a) => { a.regiones.push({id: rid, pista: p.id, clip: "", slot, desde: Math.round(desde / 16) * 16, pasos: 64, recorte: 0, transponer: 0, calla_fin: 0, silencios: []}); aplanar([a.regiones[a.regiones.length - 1]]); });
      } else {
        if (!clip) return;
        if (p.tipo === "looper") return aviso("En la pista del Looper van loops (abajo en el banco)", true);
        if ((p.tipo || "notas") !== tipoClip(clip)) return aviso(p.tipo === "bateria" ? "En la batería van beats y fills" : p.tipo === "samples" ? "En la pista de samples van clips de samples" : "Ese clip va en una pista de batería o de samples", true);
        cambio((a) => { a.regiones.push({id: rid, pista: p.id, clip: cid, desde, pasos: clip.compases * 16, recorte: 0, transponer: 0, calla_fin: 0, silencios: []}); aplanar([a.regiones[a.regiones.length - 1]]); });
      }
      elegir([rid]); E.rango = null; pintar();
    });
    carril.addEventListener("pointerdown", (ev) => { if (!ev.target.closest(".es-region")) marcarTramo(ev, carril, fila); });
    cont.append(el("div", {className: "es-fila"}, [cabPista(p), carril]));
  });
}

// En lo vacío de una pista: clic = marca el punto (dónde pegar o partir); arrastrar = marca un tramo,
// también hacia arriba o abajo para tomar varias pistas.
function marcarTramo(ev, carril, fila, region) {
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
      if (region) elegir([region.id]);
      else if (!ev.ctrlKey && !ev.metaKey) elegir([]);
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
      p.tipo === "looper" || p.tipo === "samples" ? null : el("button", {type: "button", className: "rec", textContent: "●", title: "Armar para grabar perillas (si ninguna está armada, graban todas)",
        "aria-pressed": p.rec ? "true" : "false", onclick: () => cambio(() => { p.rec = !p.rec; })}),
      ...(p.tipo === "samples" ? [el("span", {className: "dac", textContent: "DAC de la Raspberry"})] : [sel, canal])]),
    p.tipo === "looper"
      ? el("label", {className: "antes", title: "Volumen de la pista del Looper cuando suena (CC 7); al terminar una región queda en 0"}, ["Looper · volumen",
          el("input", {type: "number", min: 0, max: 127, value: p.nivel ?? 100, style: {width: "64px"},
            onchange: (ev) => cambio(() => { p.nivel = Math.max(0, Math.min(127, parseInt(ev.target.value) || 0)); })})])
      : el("label", {className: "antes", title: "Calla los últimos pasos antes de cada cambio de parte (deja sonar el fill)"}, ["Calla antes del cambio",
          el("select", {onchange: (ev) => cambio(() => { p.calla_antes = parseInt(ev.target.value); })},
            [0, 2, 4, 8, 16].map((n) => el("option", {value: n, textContent: n ? `${n} pasos` : "no", selected: (p.calla_antes || 0) === n})))]),
    p.tipo === "notas" && p.id !== "pads" ? sidechainPista(p) : null,
    p.tipo === "notas" && p.id !== "pads" ? modulacionPista(p) : null,
    p.tipo === "notas" && p.id !== "pads"
      ? el("label", {className: "antes", title: "Remates, resolución y adornos en cada fin de frase, al sonar (no cambian el clip). Ajustes: pestaña Pista"}, [
          el("input", {type: "checkbox", checked: !!(p.fin && p.fin.activo), onchange: (ev) => cambio(() => { capaFin(p).activo = ev.target.checked; }),
            "aria-label": "Fin de frase"}), "Fin de frase"])
      : null]);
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
  const n = el("div", {className: "es-region" + (E.sels.has(r.id) ? " sel" : "") + (r.inactiva ? " inactiva" : ""),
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
  // Doble clic: abre el clip abajo (como en Ableton).
  n.addEventListener("dblclick", () => { elegir([r.id]); E.rango = null; irASecuencia(); verDetalle(true); pintar(); });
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
  const modo = ev.target.classList.contains("borde") ? "fin" : ev.target.classList.contains("bordei") ? "inicio"
    : ev.target.classList.contains("rt") || esLoop(r) ? "mover" : null;
  if (!modo) {   // adentro de la región: marcar un tramo (para esculpirlo); un clic la elige
    const carril = nodo.parentElement;
    return marcarTramo(ev, carril, parseInt(carril.dataset.fila), r);
  }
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
    if (movio) { aplanar(orig.map((o) => o.r)); E.historia.push(antes); guardar(); }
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
  return {id: mid || "otros", nombre: m ? m.nombre : mid === "kit" ? "Kit de batería (MC-101)" : mid ? mid : "Otros"};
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

function pintarInspector(ins) {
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
  const parteTl = r.clip.startsWith("tl-") ? E.arreglo.partes.findIndex((p) => p.escena && r.clip.startsWith(`tl-${p.escena}-`)) : -1;
  const datos = el("div", {className: "datos"}, [
    el("b", {textContent: clip.nombre}),
    ...(parteTl >= 0 ? [el("p", {className: "es-ayuda", textContent: "Viene del Taller. Lo que cambies aquí (notas, recorte, silencios, transposición) se respeta allá."}),
      el("div", {className: "botones"}, [boton("Abrir en el Taller", () => irAlTaller(parteTl), "Volver a la escena donde se compuso")])] : []),
    fila("Empieza", pasoTexto(r.desde), () => cambio(() => { r.desde = Math.max(0, r.desde - q); }), () => cambio(() => { r.desde += q; })),
    fila("Largo", largoTexto(r.pasos), () => cambio(() => { r.pasos = Math.max(1, r.pasos - q); }), () => cambio(() => { r.pasos += q; })),
    el("label", {className: "fila es-check", title: "Las notas se reacomodan por grados a la armonía del tema donde suena (apagado: como se grabó)"}, [
      el("input", {type: "checkbox", checked: r.sigue !== false, onchange: (ev) => cambio(() => { r.sigue = ev.target.checked; })}), el("span", {textContent: "Sigue la armonía", style: {width: "auto"}})]),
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
  datos.append(panelReparto(r));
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

function arrastrarLoop(ev, franja, brace) {
  ev.stopPropagation(); ev.preventDefault();
  const b = franja.getBoundingClientRect(), lp = E.arreglo.loop, total = Math.max(1, totalCompases());
  const comp = (x) => (x - b.left) / E.zoom;
  const c0 = comp(ev.clientX), d0 = lp.desde, h0 = lp.hasta;
  const t = ev.target;
  // Con el loop apagado, arrastrar sobre la barra dibuja uno nuevo (con él prendido, lo mueve).
  const enBrace = !!t.closest(".es-brace");
  const modo = t.classList.contains("izq") ? "izq" : t.classList.contains("der") ? "der" : enBrace && lp.activo ? "mover" : "nuevo";
  let movio = false;
  const poner = (d, h) => {
    lp.desde = Math.max(0, Math.min(total - 1, d)); lp.hasta = Math.max(lp.desde + 1, Math.min(total, h));
    brace.style.left = px(lp.desde) + "px"; brace.style.width = px(lp.hasta - lp.desde) + "px";
    brace.querySelector("span").textContent = `${lp.hasta - lp.desde} c`;
    const z = $("es-regla").querySelector(".es-loopzona");
    if (z) { z.style.left = brace.style.left; z.style.width = brace.style.width; }
  };
  const mover = (e) => {
    const c = comp(e.clientX), dc = Math.round(c - c0);
    if (!movio && Math.abs(e.clientX - ev.clientX) < 4) return;
    movio = true;
    if (modo === "izq") poner(Math.min(h0 - 1, d0 + dc), h0);
    else if (modo === "der") poner(d0, Math.max(d0 + 1, h0 + dc));
    else if (modo === "mover") { const largo = h0 - d0, d = Math.max(0, Math.min(total - largo, d0 + dc)); poner(d, d + largo); }
    else { const a = Math.floor(Math.min(c0, c)), z = Math.ceil(Math.max(c0, c)); poner(a, Math.max(a + 1, z)); }
  };
  const soltar = () => {
    window.removeEventListener("pointermove", mover);
    window.removeEventListener("pointerup", soltar);
    if (!movio && !enBrace) return;
    const nuevo = {activo: movio ? true : !E.arreglo.loop.activo, desde: lp.desde, hasta: lp.hasta};
    E.arreglo.loop.desde = d0; E.arreglo.loop.hasta = h0;   // (cambio guarda el de antes para deshacer)
    cambio((a) => { a.loop = nuevo; });
    aviso(nuevo.activo ? `Loop ${nuevo.desde + 1} → ${nuevo.hasta + 1} (${nuevo.hasta - nuevo.desde} compases)` : "Loop apagado");
  };
  window.addEventListener("pointermove", mover);
  window.addEventListener("pointerup", soltar);
}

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
    ...E.motores.filter((m) => !hay.has(m.id) && m.tipo !== "samples").map((m) => el("option", {value: m.id, textContent: `${m.nombre} · ${m.salida} ch ${m.canal}`})),
    el("option", {value: "_kit", textContent: "Kit de batería · MC-101 (canal 8, cada nota un sonido)"}),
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

// --- Generar: elegir el tipo de secuencia y pedir 8 opciones con seeds nuevas ---

const NOMBRES_ESTILO = {rolling: "Rolling", galope: "Galope", arpegio3: "Arpegio", acido: "Ácido", psy_chill: "Psy chill",
  euclidiano: "Euclidiano", largas: "Notas largas", ambient: "Ambient", clasico: "Goa clásico (figuras)", psytrance: "Psytrance (figuras)",
  marbles: "Marbles", fullon: "Full-on", offbeat: "Offbeat", saltado: "Saltado", chillgressive: "Chillgressive", sincopado: "Sincopado",
  trote: "Trote", zenon: "Zenonesque", dub: "Dub", sub: "Sub", psygoa: "PsyGoaEngine (Gemini)"};
const NOMBRES_POS = {onbeat: "En el tiempo", offbeat: "Contratiempo", todos: "Todos los pasos", desplazado: "Desplazado"};
const GEN_FABRICA = {
  // Como una secuencia nueva de la app (pura): todas las posiciones; «offbeat» le sacaba los golpes
  // del tiempo a los riffs y figuras y sonaban a notas al azar.
  // Remates y fin de frase: los mismos de fábrica que en la app (mover uno rehace las opciones con las mismas seeds).
  secuencia: {estilo: "clasico", figura: "auto", posicion: "todos", pulso: 1, octava: 0, densidad: 1, gate: 0.55, raga: "",
    frase: 2, remate: 0.5, fusas: 0, fusas_frase: 4, operadores: 0, operador_frase: 4},
  bajo: {estilo: "rolling", octava: 0, densidad: 1, gate: 0.55,
    remates: true, frase: 4, remate_var: 0.3, remates_pack: 0, remate_largas: 0, remate_marca: 1, fusas: 0},
  pads: {progresion: "i_bII"},
};
const G = Object.assign({modo: "elegir", todo: false, motor: "", motorFijo: false, parte: "", aj: JSON.parse(JSON.stringify(GEN_FABRICA))},
  JSON.parse(localStorage.getItem("estudio:generar2") || "{}"));
for (const t in GEN_FABRICA) G.aj[t] = Object.assign({}, GEN_FABRICA[t], G.aj[t] || {});
G.modo = "elegir";
const guardarG = () => localStorage.setItem("estudio:generar2", JSON.stringify({armonia: G.armonia, modo: G.modo, todo: G.todo, motor: G.motor, motorFijo: G.motorFijo, parte: G.parte, aj: G.aj}));
const tipoMotor = (mid) => mid.startsWith("sec") ? "secuencia" : mid === "bajo" ? "bajo" : mid === "pads" ? "pads" : "otro";

function pintarGenerar(cont, obj) {
  const pidObj = obj ? obj.pista : E.punto ? E.punto.pista : null;
  const pistaObj = pidObj ? E.arreglo.pistas.find((p) => p.id === pidObj) : null;
  if (pistaObj && ["bateria", "samples", "kit"].includes(pistaObj.tipo)) {
    const col = el("div", {className: "auto-tab"});
    cont.append(col);
    return pintarGenerarBateria(col, obj, pistaObj);
  }
  const motorAuto = obj ? motorDe(obj.pista) : null;
  const mid = G.motorFijo ? G.motor : motorAuto || G.motor || (E.motores[0] || {}).id;
  const tipo = tipoMotor(mid || ""), op = E.opciones || {};
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const repintar = () => { guardarG(); pintarEditor(); };
  // Qué motor genera: el de la pista (automático) u otro elegido a mano.
  cont.append(grupo("Motor", el("select", {onchange: (ev) => { G.motorFijo = ev.target.value !== ""; G.motor = ev.target.value || G.motor; repintar(); }}, [
    el("option", {value: "", textContent: motorAuto ? `El de la pista (${(E.motores.find((m) => m.id === motorAuto) || {}).nombre || motorAuto})` : "El de la pista", selected: !G.motorFijo}),
    ...E.motores.filter((m) => m.tipo === "notas").map((m) => el("option", {value: m.id, textContent: m.nombre, selected: G.motorFijo && G.motor === m.id}))])));
  const bq = obj ? bloqueEn(obj.a) : null;
  cont.append(grupo("Armonía", el("span", {className: "ed-info", textContent: bq ? textoBloque(bq) : "la del tramo (pista Armonía)"})));
  if (tipoMotor(mid || "") !== "pads" && bq) cont.append(el("p", {className: "es-ayuda", textContent: bq.modo === "viaje" ? "Viaje: la secuencia toca su motivo y sigue el camino del bajo."
    : bq.guia === "solo" ? "Solo el pad: la secuencia queda en la tónica (como una secuencia nueva de la app)." : "El pad guía: la secuencia se genera siguiendo los acordes, como en la app (si cambian, se rehace sola)."}));
  G.modo = "elegir";   // el Estudio genera solo con lo que eliges aquí (no copia lo que suena en Yantra)
  cont.append(grupo("Ajustes", boton("Valores de fábrica", () => { G.aj = JSON.parse(JSON.stringify(GEN_FABRICA)); G.todo = false; repintar(); aviso("Generar vuelve a como suena una secuencia nueva en la app"); },
    {title: "Velocidad normal, densidad 100 %, estilo clásico… como una secuencia nueva de la app"})));
  const aj = G.aj[tipo] || {};
  // Cambiar un ajuste con opciones a la vista las rehace con las mismas seeds: se oye justo ese cambio.
  const set = (k, v) => { aj[k] = v; guardarG(); if (P && P.tipo === "generar") regenerarMismas(); else pintarEditor(); };
  const sel = (txt, k, lista, nombres) => grupo(txt, el("select", {onchange: (ev) => set(k, isNaN(+ev.target.value) || ev.target.value === "" ? ev.target.value : +ev.target.value)},
    lista.map((v) => el("option", {value: v, textContent: (nombres && nombres[v]) || (v === "" ? "—" : String(v)), selected: String(aj[k]) === String(v)}))));
  const rango = (txt, k, min, max, paso, fmt) => grupo(`${txt} ${fmt(aj[k])}`,
    el("input", {type: "range", min, max, step: paso, value: aj[k], onchange: (ev) => set(k, parseFloat(ev.target.value))}));
  const todo = grupo("Seed", el("label", {className: "es-check", title: "La seed decide también estilo, figura, ritmo y articulación"}, [
    el("input", {type: "checkbox", checked: G.todo, onchange: (ev) => { G.todo = ev.target.checked; repintar(); }}), "decide todo"]));
  const octavas = [-4, -3, -2, -1, 0, 1, 2, 3, 4], nombresOct = {"-4": "−4", "-3": "−3", "-2": "−2", "-1": "−1", 0: "0", 1: "+1", 2: "+2", 3: "+3", 4: "+4"};
  if (tipo === "secuencia" && aj.estilo === "psygoa" && !G.todo) {
    // PsyGoaEngine v3.9 (goa/psygoa/): los 14 especialistas de Gemini, con las notas del original. Densidad, largo de
    // nota, posición, velocidad y remates no actúan: el original ya trae su ritmo, sus largos y sus slides.
    cont.append(sel("Estilo", "estilo", (op.secuencia || {}).estilo || [], NOMBRES_ESTILO), ...controlesPsygoa(aj, set, sel, grupo, repintar),
      sel("Octava", "octava", octavas, nombresOct),
      el("p", {className: "es-ayuda", textContent: "Con «Escala: la del tema» las notas siguen la escala y la armonía de Yantra (como las demás secuencias); con «la del original», las alturas tal cual, transpuestas a la tónica del tramo. Ritmo, largos y slides son siempre los del original. El clip empieza donde empieza el loop; si el loop es más corto que el clip, se repite. Hace falta Node en la Raspberry. La curva de filtro (CC74/71) del original no va en los clips."}));
  } else if (tipo === "secuencia") {
    const s = op.secuencia || {};
    const figuras = aj.estilo === "clasico" ? ["auto", ...(s.figura_clasico || [])] : aj.estilo === "psytrance" ? ["auto", ...(s.figura_psy || [])] : null;
    if (figuras && !figuras.includes(aj.figura)) aj.figura = "auto";
    if (!G.todo) {
      cont.append(sel("Estilo", "estilo", s.estilo || [], NOMBRES_ESTILO));
      if (figuras) cont.append(sel("Figura", "figura", figuras, {auto: "La elige la seed"}));
    }
    cont.append(sel("Posición", "posicion", s.posicion || [], NOMBRES_POS), sel("Velocidad", "pulso", [1, 2, 4, 8], {1: "Normal", 2: "½", 4: "¼", 8: "⅛"}),
      sel("Octava", "octava", octavas, nombresOct), sel("Raga", "raga", s.raga || [""], {"": "Sin raga"}),
      rango("Densidad", "densidad", 0, 1, 0.05, (v) => `${Math.round(v * 100)} % de las notas`), rango("Largo de nota", "gate", 0.05, 1, 0.05, (v) => v >= 0.95 ? "ligadas" : Math.abs(v - 0.55) < 0.03 ? "como el estilo" : v < 0.55 ? `más cortas (${Math.round(v / 0.55 * 100)} %)` : `más largas (${Math.round(v / 0.55 * 100)} %)`), todo);
    // Fin de frase (automático, como en la app): cae en el último compás de cada frase de la parte.
    const pct = (v) => `${Math.round(v * 100)} %`;
    const fin = [sel("Frase de", "fusas_frase", [2, 4, 8, 16], {2: "2 compases", 4: "4 compases", 8: "8 compases", 16: "16 compases"}),
      rango("Remate en fusas", "fusas", 0, 1, 0.05, (v) => `${pct(v)} de las frases`),
      rango("Variación al final", "operadores", 0, 1, 0.05, (v) => `${pct(v)} de las frases`)];
    if (["clasico", "psytrance"].includes(aj.estilo) || G.todo) fin.push(sel("Figura: frase de", "frase", [2, 4], {2: "2 compases", 4: "4 compases"}),
      rango("Figura: cuánto cambia la respuesta", "remate", 0, 1, 0.05, pct));
    cont.append(el("details", {className: "ed-plegable", open: !!G.abreFin, ontoggle: (ev) => { G.abreFin = ev.target.open; }}, [
      el("summary", {textContent: "Fin de frase y remates"}), ...fin,
      el("p", {className: "es-ayuda", textContent: "Para que resuelva en la tónica antes de cada cambio: «Resuelve» en la pista."})]));
  } else if (tipo === "bajo") {
    if (!G.todo) cont.append(sel("Estilo", "estilo", (op.bajo || {}).estilo || [], NOMBRES_ESTILO));
    cont.append(sel("Octava", "octava", octavas, nombresOct), rango("Densidad", "densidad", 0, 1, 0.05, (v) => `${Math.round(v * 100)} % de las notas`),
      rango("Largo de nota", "gate", 0.05, 1, 0.05, (v) => v >= 0.95 ? "ligadas" : Math.abs(v - 0.55) < 0.03 ? "como el estilo" : v < 0.55 ? `más cortas (${Math.round(v / 0.55 * 100)} %)` : `más largas (${Math.round(v / 0.55 * 100)} %)`), todo);
    // Remates del bajo (automáticos, como en la app): en el último compás de cada frase de la parte.
    const pct = (v) => `${Math.round(v * 100)} %`;
    cont.append(el("details", {className: "ed-plegable", open: !!G.abreFin, ontoggle: (ev) => { G.abreFin = ev.target.open; }}, [
      el("summary", {textContent: "Remates"}),
      grupo("Remates", el("label", {className: "es-check"}, [el("input", {type: "checkbox", checked: aj.remates !== false, onchange: (ev) => set("remates", ev.target.checked)}), "al final de cada frase"])),
      sel("Frase de", "frase", [2, 4, 8], {2: "2 compases", 4: "4 compases", 8: "8 compases"}),
      rango("Variación del remate", "remate_var", 0, 1, 0.05, (v) => `${pct(v)} de sus notas`),
      rango("Remates de los packs", "remates_pack", 0, 1, 0.05, (v) => `${pct(v)} de las frases (rolling, full-on, chillgressive)`),
      rango("Nota larga en el remate", "remate_largas", 0, 1, 0.05, (v) => `${pct(v)} de las frases`),
      rango("Marca", "remate_marca", 0, 1, 0.05, (v) => v >= 0.95 ? "acentuado y sin slide" : v <= 0.05 ? "como el resto" : pct(v)),
      rango("Remate en fusas", "fusas", 0, 1, 0.05, (v) => `${pct(v)} de las frases`)]));
  } else if (tipo === "pads") {
    cont.append(sel("Progresión", "progresion", (op.pads || {}).progresion || [], {}));
  } else {
    cont.append(el("p", {className: "es-ayuda", textContent: "Este motor solo cambia la seed (sus ajustes vienen de Yantra)."}));
  }
  if (!obj && !P) cont.append(el("p", {className: "es-ayuda", textContent: "Haz clic en una pista: G llena toda esa escena (después la recortas). También puedes marcar un tramo o elegir una región."}));
}

// PsyGoaEngine en Generar: especialista, compases del loop, variación y, si la seed no decide, escala y macros.
let PSYGOA_E = null;
function controlesPsygoa(aj, set, sel, grupo, repintar) {
  if (!PSYGOA_E) {
    PSYGOA_E = {};
    fetch("/api/psygoa").then((r) => r.json()).then((d) => { PSYGOA_E = d; repintar(); }).catch(() => { PSYGOA_E = null; });
  }
  if (!PSYGOA_E.modos) return [el("p", {className: "es-ayuda", textContent: PSYGOA_E.error || "Cargando los especialistas…"})];
  const m = PSYGOA_E.modos.find((x) => x.id === aj.psygoa_modo) || PSYGOA_E.modos[0];
  const out = [sel("Especialista", "psygoa_modo", PSYGOA_E.modos.map((x) => x.id), Object.fromEntries(PSYGOA_E.modos.map((x) => [x.id, x.nombre + (x.polifonico ? " (acordes)" : "")]))),
    el("p", {className: "es-ayuda", textContent: m.descripcion}),
    sel("Compases del loop", "psygoa_compases", [2, 4, 8, 16], {2: "2", 4: "4", 8: "8", 16: "16"}),
    sel("Variación", "psygoa_variacion", ["A", "B", "C", "D"]),
    sel("Escala", "psygoa_guia", ["yantra", "original"], {yantra: "La del tema (sigue la armonía de Yantra)", original: "La del original (alturas tal cual)"}),
    sel("Velocidad", "pulso", [1, 2, 4], {1: "Completa", 2: "½", 4: "¼"}),
    grupo("Seed", el("label", {className: "es-check", title: "Como en el original: cada seed trae su escala y sus macros"}, [
      el("input", {type: "checkbox", checked: aj.psygoa_vincular !== false, onchange: (ev) => { aj.psygoa_vincular = ev.target.checked; repintar(); }}), "la seed decide escala y macros"]))];
  if (aj.psygoa_vincular === false) {
    out.push(sel("Escala", "psygoa_escala", m.escalas, Object.fromEntries(m.escalas.map((k) => [k, k.replace(/_/g, " ")]))));
    let mac = {}; try { mac = JSON.parse(aj.psygoa_macros || "{}"); } catch (e) {}
    for (const d of m.macros) {
      const v = mac[d.key] != null ? mac[d.key] : d.def;
      out.push(grupo(`${d.label} ${Math.round(v * 100)} %`, el("input", {type: "range", min: d.min, max: d.max, step: 0.01, value: v,
        onchange: (ev) => { mac[d.key] = parseFloat(ev.target.value); set("psygoa_macros", JSON.stringify(mac)); }})));
    }
  }
  return out;
}

function ajustesGenerar(mid) {
  const tipo = tipoMotor(mid), aj = Object.assign({}, G.aj[tipo] || {});
  if (tipo === "secuencia" && aj.estilo === "psygoa" && !G.todo) {
    // El original trae su ritmo, sus largos y sus slides: nada de densidad, largo de nota, posición, velocidad ni remates.
    for (const k of ["densidad", "gate", "posicion", "raga", "fusas", "fusas_frase", "operadores", "operador_frase", "frase", "remate"]) delete aj[k];
    aj.psygoa_guia = aj.psygoa_guia || "yantra";
    aj.psygoa_compases = aj.psygoa_compases || 4;
    if (aj.psygoa_vincular !== false) { delete aj.psygoa_escala; delete aj.psygoa_macros; }
    return aj;
  }
  if (G.todo && E.opciones && E.opciones[tipo]) { aj.ancla = E.opciones[tipo].ancla.join(","); delete aj.estilo; delete aj.figura; }
  if (tipo === "secuencia") aj.operador_frase = aj.fusas_frase;   // un solo largo de frase para el remate y la variación
  return tipo === "otro" ? {} : aj;
}

// --- Cursor y estado del reloj ---

function pintarCursor() {
  if (CE.cabezal) CE.cabezal();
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
    $("es-reloj").textContent = !e.reloj ? "Parado · Play en la maestra"
      : `${e.bpm ? e.bpm + " BPM · " : ""}${e.activo ? `compás ${Math.floor(e.compas) + 1}` : "Estudio apagado: Yantra genera"}`;
    pintarCursor();
    pintarGrabar();
    const foco = document.activeElement, escribe = foco && /^(INPUT|TEXTAREA)$/.test(foco.tagName) && !["checkbox", "range"].includes(foco.type);
    if ((e.rev || 0) > (E.rev || 0) && !E.guardandoAhora && !E.guardando && !E.apretado && !escribe) {
      await recargarArreglo(); aviso("Al día con lo que cambió en otra pantalla");
    }
    $("es-taller-suena").hidden = !(e.escuchando && e.escucha_solo && !P);
    if (E.tab === "auto") pintarMonitor();
  } catch (_) { $("es-reloj").textContent = "Sin conexión con Yantra"; }
  setTimeout(sondear, E.estado && E.estado.activo && E.estado.corriendo ? 120 : 700);
}


// --- Patches, automatización y MIDI learn (etapa 3 de la beta) ---

const CCS_CONOCIDOS = [[74, "Filtro (corte)"], [71, "Resonancia"], [1, "Modulación"], [7, "Volumen"], [10, "Paneo"], [91, "Reverb"],
  [93, "Chorus / delay"], [5, "Portamento"], ...[1, 2, 3, 4, 5, 6, 7, 8].map((k) => [79 + k, `Macro ${k} (Circuit)`])];
const nombreCC = (cc) => `CC ${cc}${(CCS_CONOCIDOS.find((x) => x[0] === +cc) || [0, ""])[1] ? " · " + CCS_CONOCIDOS.find((x) => x[0] === +cc)[1] : ""}`;
E.autoVer = JSON.parse(localStorage.getItem("estudio:autover") || "{}");   // pista -> CC que se ve (y se edita)
const ccVisto = (p) => {
  const v = E.autoVer[p.id];
  if (v != null) return String(v);
  const ks = Object.keys(p.auto || {});
  return ks.length ? ks[0] : "74";
};
const MODOS_TOMA = [["touch", "Touch: solo mientras la mueves"], ["latch", "Latch: desde que la tocas hasta parar"], ["escribir", "Escribir: todo lo que suena"]];

// La pista sobre la que trabaja la pestaña: la del tramo, la de la región elegida o la del punto.
function pistaAuto() {
  const o = objetivo();
  const pid = o ? o.pista : E.punto ? E.punto.pista : null;
  return E.arreglo.pistas.find((p) => p.id === pid && p.tipo !== "looper" && p.tipo !== "samples") || null;
}

function valorEn(pts, t) {
  if (!pts || !pts.length || t < pts[0][0]) return null;
  let i = pts.length - 1;
  while (i > 0 && pts[i][0] > t) i--;
  if (i + 1 >= pts.length) return pts[i][1];
  const [t0, v0] = pts[i], [t1, v1] = pts[i + 1];
  return t1 > t0 ? Math.round(v0 + (v1 - v0) * (t - t0) / (t1 - t0)) : v1;
}

// Encima del carril: la curva del CC que se ve y las banderitas de los cambios de patch.
function capaAuto(p, ancho, alto) {
  const pts = (p.auto || {})[ccVisto(p)];
  const capa = el("div", {className: "es-auto"});
  if (pts && pts.length) {
    const h = alto - 6, y = (v) => 3 + h - v / 127 * h;
    let d = `M ${xp(pts[0][0] / 6).toFixed(1)} ${y(pts[0][1]).toFixed(1)}`;
    for (const [t, v] of pts.slice(1)) d += ` L ${xp(t / 6).toFixed(1)} ${y(v).toFixed(1)}`;
    d += ` L ${ancho} ${y(pts[pts.length - 1][1]).toFixed(1)}`;
    capa.innerHTML = `<svg width="${ancho}" height="${alto}" aria-hidden="true"><path d="${d}" fill="none" stroke="${p.color}" stroke-width="1.5" stroke-opacity=".85"/></svg>`;
    capa.title = nombreCC(ccVisto(p));
  }
  for (const [paso, prog, nombre] of p.patches || []) {
    capa.append(el("div", {className: "es-patch", style: {left: xp(paso) + "px"}, textContent: `P${prog}${nombre ? " " + nombre : ""}`}));
  }
  return capa;
}

// Todo lo que le manda CC (o Program Change) a la máquina y el canal de esta pista, venga de donde venga:
// su automatización, la de otra pista que use el mismo canal, la capa «filtro» de una transición… Con
// «Quitar» cada fuente se borra ahí mismo.
function fuentesCC(p) {
  const mismo = (q) => q.salida === p.salida && q.canal === p.canal;
  const items = [];
  for (const q of E.arreglo.pistas.filter(mismo)) {
    for (const cc of Object.keys(q.auto || {})) items.push([`Automatización · ${nombreCC(cc)}${q.id !== p.id ? ` (en la pista ${q.nombre})` : ""}`,
      () => cambio(() => { delete q.auto[cc]; })]);
    if ((q.patches || []).length && q.id !== p.id) items.push([`Cambios de patch en la pista ${q.nombre}`, () => cambio(() => { q.patches = []; })]);
  }
  for (const t of E.arreglo.transiciones || []) {
    const q = E.arreglo.pistas.find((x) => x.id === t.filtro.pista);
    if (t.filtro.on && q && mismo(q)) items.push([`Transición «${(RECETAS_T.find((r) => r[0] === t.receta) || ["", ""])[1]}» en ${pasoTexto(t.desde)}: filtro CC ${t.filtro.cc} ${t.filtro.forma === "sube" ? "sube y queda abierto (127) en el uno" : "se cierra y se abre en el uno"}`,
      () => cambio((a) => { const y = a.transiciones.find((z) => z.id === t.id); if (y) y.filtro.on = false; }), t.id]);
  }
  const caja = el("div", {className: "ed-grupo"}, [el("span", {textContent: `Qué le manda CC a ${p.salida} · canal ${p.canal}`})]);
  if (!items.length) caja.append(el("span", {className: "es-ayuda", textContent: "Nada en el Estudio. Si el filtro igual se mueve, viene de la máquina (su patch o su secuencia) o de otra máquina que manda a ese canal."}));
  else {
    caja.append(el("div", {className: "auto-patches"}, items.map(([txt, quitar, tid]) => el("span", {className: "auto-chip"}, [txt,
      tid ? el("button", {type: "button", textContent: "Ir", onclick: () => { E.trans = tid; pintar(); }}) : null,
      el("button", {type: "button", textContent: "Quitar", title: "Quita esta fuente de CC", onclick: quitar})]))));
    if (items.filter((x) => x[2]).length > 1) caja.append(el("button", {type: "button", textContent: "Apagar el filtro en todas esas transiciones",
      onclick: () => cambio((a) => { for (const t of a.transiciones) { const q = a.pistas.find((x) => x.id === t.filtro.pista); if (q && mismo(q)) t.filtro.on = false; } })}));
  }
  return caja;
}

// --- Repartir en dos voces (reparto.js) ---

const REPARTO = {abierto: false, a: "", b: "", modo: "gesto", invertir: false, octava: 0};

function panelReparto(r) {
  const pistas = E.arreglo.pistas.filter((p) => (p.tipo || "notas") === "notas" && !p.vivo);
  if (!pistas.some((p) => p.id === r.pista) || pistas.length < 2) return "";
  if (!pistas.some((p) => p.id === REPARTO.a)) REPARTO.a = r.pista;
  if (!pistas.some((p) => p.id === REPARTO.b) || REPARTO.b === REPARTO.a) REPARTO.b = pistas.find((p) => p.id !== REPARTO.a).id;
  const sel = (txt, k, opciones) => el("label", {className: "fila"}, [el("span", {textContent: txt}),
    el("select", {onchange: (ev) => { REPARTO[k] = ev.target.value; pintar(); }},
      opciones.map(([v, t]) => el("option", {value: v, textContent: t, selected: String(REPARTO[k]) === String(v)})))]);
  const voces = pistas.map((p) => [p.id, p.nombre]);
  const caja = el("details", {className: "ed-plegable", open: REPARTO.abierto, ontoggle: (ev) => { REPARTO.abierto = ev.target.open; }}, [
    el("summary", {textContent: "Repartir en dos voces"}),
    sel("Voz A", "a", voces), sel("Voz B", "b", voces),
    sel("Cómo", "modo", [["gesto", "slides a la A, lo suelto a la B"], ["24", "turnos de 1 tiempo"], ["48", "turnos de medio compás"], ["96", "turnos de 1 compás"], ["192", "turnos de 2 compases"]]),
    sel("Octava de la B", "octava", [[-2, "−2"], [-1, "−1"], [0, "igual"], [1, "+1"], [2, "+2"]]),
    el("label", {className: "es-check"}, [el("input", {type: "checkbox", checked: REPARTO.invertir, onchange: (ev) => { REPARTO.invertir = ev.target.checked; }}), el("span", {textContent: "Invertir las voces"})]),
    el("button", {type: "button", textContent: "Repartir", onclick: () => repartirRegion(r)}),
    el("p", {className: "es-ayuda", textContent: "Reemplaza lo que haya en ese tramo en las dos pistas. El clip original queda en el banco; Ctrl+Z deshace."})]);
  return caja;
}

function repartirRegion(r) {
  const clip = E.arreglo.clips[r.clip], compases = Math.ceil(r.pasos / 16);
  if (REPARTO.a === REPARTO.b) return aviso("Elige dos pistas distintas", true);
  if (compases > 256) return aviso("La región es muy larga: pártela primero (S)", true);
  if (Object.keys(E.arreglo.clips).length + 2 > 500) return aviso("El banco de clips está lleno", true);
  // Lo que se reparte es lo que suena del clip: con sus modificadores y tarjetas ya aplicados.
  let notas = aplicarMods(clip.notas, clip.compases, clip.mods, clip.contexto || bloqueEn(r.desde));
  if (clip.tarjetas) notas = aplicarTarjetas(notas, clip.compases, clip.tarjetas, clip.contexto);
  const voces = repartirVoces(extenderNotas(notas, clip.compases, r.recorte || 0, r.pasos), REPARTO.modo, REPARTO.invertir);
  if (!voces[0].length || !voces[1].length)
    return aviso(REPARTO.modo === "gesto" ? "Ahí no hay slides y notas sueltas a la vez: usa los turnos" : "Todo caería en una sola voz: usa turnos más cortos", true);
  const destinos = [REPARTO.a, REPARTO.b], nuevas = [];
  cambio((a) => {
    a.regiones = a.regiones.filter((x) => x.id !== r.id);
    destinos.forEach((pista, k) => {
      const cid = id("c"), copia = JSON.parse(JSON.stringify(clip));
      delete copia.mods; delete copia.tarjetas; delete copia.gen;   // si no, al cambiar la armonía se rehacía entero
      a.clips[cid] = Object.assign(copia, {nombre: `${clip.nombre} · ${k ? "B" : "A"}`.slice(0, 48), compases, notas: voces[k]});
      vaciar(r.desde, r.desde + r.pasos, [pista]);
      const extra = {pista, clip: cid, recorte: 0};
      if (k) extra.transponer = Math.max(-24, Math.min(24, (r.transponer || 0) + 12 * +REPARTO.octava));
      const nueva = copiaRegion(r, extra);
      a.regiones.push(nueva);
      nuevas.push(nueva.id);
    });
  });
  elegir(nuevas); pintar();
}

// --- Capa «Fin de frase» (goa/fin_frase.py): remates, resolución y adornos al sonar ---

const FIN_DEF = {activo: false, seed: "F1", frase: 4, donde: "frase", remate: false, estilo: "", var: 0.3, pack: 0, larga: 0, marca: 1,
  fusas: 0, resolver: "tonica", llegada: "directo", zona: 8, cierre: false, raga: "hijaz", adornos: 0, trino: 0, ligado: true, bend: false, bend_rango: 2};
const NOMBRE_MODO_FIN = {auto: "automático", propio: "propio", sin: "sin capa", mano: "a mano (suena el clip)"};
const NOMBRES_RAGA = {hijaz: "Hijaz (Goa israelí)", bhairav: "Bhairav", bhairavi: "Bhairavi", todi: "Todi", marwa: "Marwa"};
function capaFin(p) {
  if (!p.fin || typeof p.fin !== "object") p.fin = {};
  for (const k in FIN_DEF) if (!(k in p.fin)) p.fin[k] = FIN_DEF[k];
  if (!p.fin.usada) {
    // Primera vez: el bajo remata; el rango de pitch bend según la máquina (Circuit 12, FM-1 y MC-101 2).
    p.fin.remate = p.id === "bajo" || /bajo/i.test(p.nombre || "");
    p.fin.bend_rango = /circuit/i.test(p.salida || "") ? 12 : 2;
    p.fin.usada = true;
  }
  return p.fin;
}
function finesDe(p) {   // en pasos (16 por compás), como fin_frase.fines
  const c = p.fin || FIN_DEF, res = new Set();
  let x = 0;
  for (const parte of E.arreglo.partes) {
    if (c.donde === "frase") for (let k = c.frase; k < parte.compases; k += c.frase) res.add((x + k) * 16);
    x += parte.compases;
    res.add(x * 16);
  }
  return [...res].sort((a, b) => a - b);
}
const claveFin = (p, paso) => `${p.id}@${paso * 6}`;
const zonaFin = (p, paso) => (E.arreglo.fines || {})[claveFin(p, paso)] || null;
const seedNueva = () => Math.random().toString(16).slice(2, 6).toUpperCase();

function seccionFin(p) {
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const c = capaFin(p);
  const pct = (v) => `${Math.round(v * 100)} %`;
  const set = (k, v) => cambio(() => { capaFin(p)[k] = v; });
  const sel = (txt, k, lista, nombres) => grupo(txt, el("select", {onchange: (ev) => set(k, isNaN(+ev.target.value) || ev.target.value === "" ? ev.target.value : +ev.target.value)},
    lista.map((v) => el("option", {value: v, textContent: (nombres && nombres[v]) || String(v), selected: String(c[k]) === String(v)}))));
  const rango = (txt, k, fmt) => grupo(`${txt} ${fmt(c[k])}`, el("input", {type: "range", min: 0, max: 1, step: 0.05, value: c[k], onchange: (ev) => set(k, parseFloat(ev.target.value))}));
  const check = (txt, k) => el("label", {className: "es-check"}, [el("input", {type: "checkbox", checked: !!c[k], onchange: (ev) => set(k, ev.target.checked)}), txt]);
  const caja = el("div", {className: "auto-fin"});
  caja.append(grupo(`Fin de frase · ${p.nombre}`, el("div", {className: "auto-fila"}, [
    check("Activa (al sonar; el clip no cambia)", "activo"),
    sel("Dónde", "donde", ["frase", "parte"], {frase: "cada frase", parte: "solo al final de la parte"}),
    c.donde === "frase" ? sel("Frase de", "frase", [2, 4, 8, 16], {2: "2 compases", 4: "4 compases", 8: "8 compases", 16: "16 compases"}) : null,
    grupo(`Seed ${c.seed}`, el("span", {className: "auto-fila"}, [
      boton("🎲 Otra", () => set("seed", seedNueva()), {title: "Otra seed para todos los fines de frase de la pista"})]))])));
  if (!c.activo) {
    caja.append(el("p", {className: "es-ayuda", textContent: "Actívala para que remate, resuelva y adorne en cada fin de frase. Se oye al tiro y al exportar queda igual en Vivo."}));
    return caja;
  }
  const esBajo = p.id === "bajo" || c.remate;
  if (esBajo) caja.append(el("details", {className: "ed-plegable", open: true}, [el("summary", {textContent: "Remate del bajo"}),
    check("Remata con la figura del estilo", "remate"),
    sel("Estilo del remate", "estilo", ["", "rolling", "fullon", "galope", "offbeat", "saltado", "chillgressive", "sincopado", "trote", "zenon", "dub"], Object.assign({"": "El del clip"}, NOMBRES_ESTILO)),
    rango("Variación", "var", (v) => `${pct(v)} de sus notas`), rango("De los packs", "pack", (v) => `${pct(v)} de las frases`),
    rango("Nota larga", "larga", (v) => `${pct(v)} de las frases`), rango("Marca", "marca", (v) => v >= 0.95 ? "acentuado" : v <= 0.05 ? "como el resto" : pct(v))]));
  caja.append(el("details", {className: "ed-plegable", open: true}, [el("summary", {textContent: "Resolución"}),
    sel("Resuelve a", "resolver", ["", "tonica", "raiz", "quinta", "tension"], {"": "no resuelve", tonica: "la tónica", raiz: "la raíz del acorde", quinta: "la quinta", tension: "tensión (♭2)"}),
    sel("Cómo llega", "llegada", ["directo", "arriba", "abajo", "octava"], {directo: "directo", arriba: "por grado desde arriba", abajo: "por grado desde abajo", octava: "cayendo una octava"}),
    sel("Cuánto toca", "zona", [1, 4, 8], {1: "solo la última nota", 4: "los últimos 4 pasos", 8: "la última de 8 pasos y los últimos 4"}),
    check("Cierra con la frase de la raga (pakad; en Hijaz la caída ♭6 5 4 3 ♭2 1)", "cierre"),
    rango("Remate en fusas", "fusas", (v) => `${pct(v)} de las frases`)]));
  caja.append(el("details", {className: "ed-plegable", open: true}, [el("summary", {textContent: "Adornos"}),
    sel("Raga", "raga", Object.keys(NOMBRES_RAGA), NOMBRES_RAGA),
    rango("Adornos", "adornos", (v) => v ? `${pct(v)} de las notas del último compás` : "sin adornos"),
    rango("Trino de semitono", "trino", (v) => v ? `${pct(v)} de las frases` : "apagado"),
    c.trino ? check("Trino ligado (con mono, legato y glide en el sinte, desliza)", "ligado") : null,
    check("Pitch bend (meend y andolan; vuelve siempre a 0)", "bend"),
    c.bend ? grupo("Rango de bend del sinte", el("span", {className: "auto-fila"}, [
      el("input", {type: "number", min: 1, max: 48, value: c.bend_rango, style: {width: "60px"}, onchange: (ev) => set("bend_rango", Math.max(1, Math.min(48, parseInt(ev.target.value) || 2)))}),
      "semitonos"])) : null,
    c.bend ? el("p", {className: "es-ayuda", textContent: "Pon el mismo rango que tiene el sinte: FM-1 con Shrub, BEND RANGE del preset (2 de fábrica); MC-101, el del tono; Circuit, «pitchbend» de cada oscilador (12 de fábrica)."}) : null,
    el("p", {className: "es-ayuda", textContent: "Sin pitch bend: kan (nota de gracia) y trino como notas, en cualquier sinte."})]));
  // Este fin de frase (elegido en la pista)
  const f = E.finSel && E.finSel.pista === p.id ? E.finSel.paso : null;
  if (f !== null) {
    const z = zonaFin(p, f), modo = z ? z.modo : "auto";
    const poner = (nuevo) => cambio((a) => { a.fines = a.fines || {}; if (!nuevo || nuevo.modo === "auto") delete a.fines[claveFin(p, f)]; else a.fines[claveFin(p, f)] = nuevo; });
    caja.append(grupo(`Este fin de frase · ${pasoTexto(f)} · ${NOMBRE_MODO_FIN[modo]}`, el("div", {className: "auto-fila"}, [
      ...["auto", "propio", "sin", "mano"].map((m) => boton({auto: "Auto", propio: "Propio", sin: "Sin capa", mano: "A mano"}[m],
        () => poner(m === "propio" ? Object.assign({}, z && z.modo === "propio" ? z : {}, {modo: "propio", seed: (z && z.seed) || seedNueva()}) : {modo: m}),
        {"aria-pressed": modo === m ? "true" : "false"})),
      boton("←", () => poner(Object.assign({}, z || {}, {modo: "propio", seed: seedNueva()})), {title: "Otra variante solo aquí"}),
      boton("→", () => poner(Object.assign({}, z || {}, {modo: "propio", seed: seedNueva()})), {title: "Otra variante solo aquí"})])));
    if (modo === "propio") {
      const zp = z;
      const setZ = (k, v) => poner(Object.assign({}, zp, {[k]: v}));
      caja.append(el("div", {className: "auto-fila"}, [
        grupo("Resuelve a", el("select", {onchange: (ev) => setZ("resolver", ev.target.value)},
          [["", "no"], ["tonica", "tónica"], ["raiz", "raíz"], ["quinta", "quinta"], ["tension", "tensión"]].map(([v, t]) => el("option", {value: v, textContent: t, selected: (zp.resolver ?? c.resolver) === v})))),
        el("label", {className: "es-check"}, [el("input", {type: "checkbox", checked: !!(zp.cierre ?? c.cierre), onchange: (ev) => setZ("cierre", ev.target.checked)}), "cierre de la raga"]),
        grupo(`Adornos ${pct(zp.adornos ?? c.adornos)}`, el("input", {type: "range", min: 0, max: 1, step: 0.05, value: zp.adornos ?? c.adornos, onchange: (ev) => setZ("adornos", parseFloat(ev.target.value))})),
        grupo(`Trino ${pct(zp.trino ?? c.trino)}`, el("input", {type: "range", min: 0, max: 1, step: 0.05, value: zp.trino ?? c.trino, onchange: (ev) => setZ("trino", parseFloat(ev.target.value))})),
        grupo(`Fusas ${pct(zp.fusas ?? c.fusas)}`, el("input", {type: "range", min: 0, max: 1, step: 0.05, value: zp.fusas ?? c.fusas, onchange: (ev) => setZ("fusas", parseFloat(ev.target.value))}))]));
    }
    if (modo === "mano") caja.append(el("p", {className: "es-ayuda", textContent: "Aquí suena el clip tal cual: edita sus notas en la pestaña Clip."}));
  } else {
    caja.append(el("p", {className: "es-ayuda", textContent: "Clic en una marca de fin de frase de la pista para cambiar solo esa (otra variante, propia, sin capa o a mano)."}));
  }
  return caja;
}

function pintarTabAuto(raiz) {
  const cuerpo = el("div", {className: "auto-tab"});
  raiz.append(cuerpo);
  const p = pistaAuto();
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  if (!p) {
    cuerpo.append(el("p", {className: "es-ayuda", textContent: "Haz clic en una pista (o marca un tramo) para ver sus patches y su automatización. Para grabar perillas: ● Grabar arriba (R) y toca el tema en Modo Estudio."}));
    cuerpo.append(monitorMidi());
    return;
  }
  if ((p.tipo || "notas") === "notas" && p.id !== "pads") cuerpo.append(seccionFin(p));
  cuerpo.append(fuentesCC(p));
  const o = objetivo();
  const a = o && o.pista === p.id ? o.a : (E.punto ? E.punto.paso : 0);
  const b = o && o.pista === p.id ? o.b : totalCompases() * 16;
  // Patches
  const lista = el("div", {className: "auto-patches"}, (p.patches || []).length ? p.patches.map((x, k) => el("span", {className: "auto-chip"}, [
    `${pasoTexto(x[0])} · ${x[1]}${x[2] ? " " + x[2] : ""}`,
    el("button", {type: "button", textContent: "×", title: "Quitar este cambio", onclick: () => cambio(() => { p.patches.splice(k, 1); })})]))
    : [el("span", {className: "es-ayuda", textContent: "Sin cambios: suena el patch que tenga la máquina."})]);
  const num = el("input", {type: "number", min: 0, max: 128, value: (p.patches || []).slice(-1)[0]?.[1] || 1, style: {width: "64px"}, "aria-label": "Número de patch",
    title: "0 = sin cambio de patch aquí (suena el que tenga la máquina)"});
  const nom = el("input", {type: "text", placeholder: "nombre (opcional)", maxLength: 32, style: {width: "140px"}, "aria-label": "Nombre del patch"});
  cuerpo.append(grupo(`Patches · ${p.nombre}`, el("div", {className: "auto-fila"}, [lista,
    el("span", {className: "auto-fila"}, [`En ${pasoTexto(a)}:`, num, nom, boton("Poner patch", () => {
      const prog = Math.max(0, Math.min(128, parseInt(num.value) || 0));
      cambio(() => {
        p.patches = (p.patches || []).filter((x) => x[0] !== a);
        if (prog === 0) return;   // 0: aquí no se manda patch
        p.patches.push([a, prog, nom.value.slice(0, 32)]);
        p.patches.sort((x, y) => x[0] - y[0]);
      });
    })])])));
  // Automatización
  const cc = ccVisto(p);
  const opciones = Array.from(new Set([...Object.keys(p.auto || {}).map(Number), ...CCS_CONOCIDOS.map((x) => x[0])]));
  const selCC = el("select", {"aria-label": "CC", onchange: (ev) => { E.autoVer[p.id] = ev.target.value; localStorage.setItem("estudio:autover", JSON.stringify(E.autoVer)); pintar(); }},
    opciones.map((c) => el("option", {value: c, textContent: nombreCC(c) + ((p.auto || {})[c] ? " ●" : ""), selected: String(c) === cc})));
  const otro = el("input", {type: "number", min: 0, max: 127, placeholder: "otro CC", style: {width: "84px"}, "aria-label": "Otro número de CC",
    onchange: (ev) => { const v = parseInt(ev.target.value); if (v >= 0 && v <= 127) { E.autoVer[p.id] = String(v); localStorage.setItem("estudio:autover", JSON.stringify(E.autoVer)); pintar(); } }});
  const desdeV = el("input", {type: "number", min: 0, max: 127, value: 20, style: {width: "60px"}, "aria-label": "Valor al empezar"});
  const hastaV = el("input", {type: "number", min: 0, max: 127, value: 110, style: {width: "60px"}, "aria-label": "Valor al terminar"});
  cuerpo.append(grupo("Automatización", el("div", {className: "auto-fila"}, [selCC, otro,
    boton("Rampa en el tramo", () => {
      const v0 = Math.max(0, Math.min(127, parseInt(desdeV.value) || 0)), v1 = Math.max(0, Math.min(127, parseInt(hastaV.value) || 0));
      ponerPuntos(p, cc, a * 6, b * 6, [[a * 6, v0], [b * 6 - 1, v1]]);
    }, {title: "Una subida (o bajada) recta del primer valor al segundo en el tramo"}), "de", desdeV, "a", hastaV,
    boton("Borrar en el tramo", () => ponerPuntos(p, cc, a * 6, b * 6, []), {disabled: !(p.auto || {})[cc]}),
    boton("Aprender perilla", async () => {
      try { await api("/api/estudio/aprender", {pista: p.id, cc_destino: +cc}); aviso(`Mueve una perilla (de cualquier máquina o del nanoKONTROL2): queda moviendo ${nombreCC(cc)} de ${p.nombre}`); }
      catch (e) { aviso(e.message, true); }
    }, {title: "MIDI learn: la próxima perilla que muevas controla este CC de esta pista (y se graba)"})])));
  cuerpo.append(dibujoAuto(p, cc, a, b));
  const asign = (E.arreglo.aprender || []).filter((x) => x.pista === p.id);
  if (asign.length) cuerpo.append(grupo("Perillas asignadas", el("div", {className: "auto-patches"}, asign.map((x) => el("span", {className: "auto-chip"}, [
    `${x.puerto.split(/[:\s]/)[0]} ch${x.canal} CC${x.cc} → ${nombreCC(x.cc_destino)}`,
    el("button", {type: "button", textContent: "×", onclick: () => cambio((ar) => { ar.aprender = ar.aprender.filter((y) => y !== x); })})])))));
  cuerpo.append(monitorMidi(p));
}

// Lo dibujado o la rampa reemplaza los puntos de ese CC en [t0, t1).
function ponerPuntos(p, cc, t0, t1, nuevos) {
  cambio(() => {
    p.auto = p.auto || {};
    const viejos = (p.auto[cc] || []).filter(([t]) => t < t0 || t >= t1);
    const todo = viejos.concat(nuevos).sort((x, y) => x[0] - y[0]);
    if (todo.length) p.auto[cc] = todo; else delete p.auto[cc];
  });
}

// El pincel: arrastra sobre el lienzo para dibujar la curva en el tramo.
function dibujoAuto(p, cc, a, b) {
  const lienzo = el("canvas", {className: "auto-lienzo", height: 110, title: "Pincel: arrastra para dibujar la curva en el tramo"});
  const T0 = a * 6, T1 = b * 6;
  const pintarLienzo = (extra) => {
    const w = lienzo.clientWidth || 800, h = lienzo.height;
    lienzo.width = w;
    const g = lienzo.getContext("2d");
    g.fillStyle = "#12101f"; g.fillRect(0, 0, w, h);
    g.strokeStyle = "#2c2944";
    for (let s = a; s <= b; s += 16) { const x = (s - a) / (b - a) * w; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.stroke(); }
    const pts = ((p.auto || {})[cc] || []);
    const xs = (t) => (t - T0) / (T1 - T0) * w, ys = (v) => 4 + (h - 8) * (1 - v / 127);
    g.strokeStyle = p.color; g.lineWidth = 2; g.beginPath();
    let empezo = false;
    for (let x = 0; x <= w; x += 2) {
      const t = T0 + x / w * (T1 - T0);
      let v = extra && extra.has(Math.round(t / 3) * 3) ? extra.get(Math.round(t / 3) * 3) : valorEn(pts, t);
      if (extra) { const k = [...extra.keys()]; if (k.length && t >= Math.min(...k) && t <= Math.max(...k)) v = valorEn([...extra.entries()].sort((x1, y1) => x1[0] - y1[0]), t); }
      if (v == null) { empezo = false; continue; }
      if (!empezo) { g.moveTo(x, ys(v)); empezo = true; } else g.lineTo(x, ys(v));
    }
    g.stroke();
  };
  lienzo.addEventListener("pointerdown", (ev) => {
    ev.preventDefault();
    lienzo.setPointerCapture(ev.pointerId);
    const dibujo = new Map();
    const marca = (e) => {
      const r = lienzo.getBoundingClientRect();
      const t = Math.round((T0 + Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (T1 - T0)) / 3) * 3;
      const v = Math.round(127 * (1 - Math.max(0, Math.min(1, (e.clientY - r.top - 4) / (r.height - 8)))));
      dibujo.set(Math.min(t, T1 - 1), v);
      pintarLienzo(dibujo);
    };
    marca(ev);
    const mover = (e) => marca(e);
    const soltar = () => {
      lienzo.removeEventListener("pointermove", mover);
      lienzo.removeEventListener("pointerup", soltar);
      const ts = [...dibujo.keys()].sort((x, y) => x - y);
      if (!ts.length) return;
      ponerPuntos(p, cc, ts[0], ts[ts.length - 1] + 1, ts.map((t) => [t, dibujo.get(t)]));
    };
    lienzo.addEventListener("pointermove", mover);
    lienzo.addEventListener("pointerup", soltar);
  });
  requestAnimationFrame(() => pintarLienzo());
  return el("div", {className: "auto-dibujo"}, [lienzo,
    el("p", {className: "es-ayuda", textContent: `${nombreCC(cc)} · ${pasoTexto(a)} → ${pasoTexto(b)} · arrastra para dibujar (pincel) · la curva también se ve en la pista`})]);
}

// Lo último que llegó por MIDI: para saber qué CC manda cada perilla.
function monitorMidi(p) {
  const caja = el("div", {className: "auto-monitor", id: "auto-monitor"});
  pintarMonitor(caja, p);
  return el("div", {className: "ed-grupo"}, [el("span", {textContent: "Monitor MIDI (mueve una perilla)"}), caja]);
}
function pintarMonitor(caja, p) {
  caja = caja || $("auto-monitor");
  if (!caja) return;
  p = p || pistaAuto();
  const m = ((E.estado || {}).monitor || []).slice().reverse();
  const ap = (E.estado || {}).aprendiendo;
  caja.replaceChildren(
    ap ? el("span", {className: "auto-esperando", textContent: `Esperando una perilla para ${nombreCC(ap.cc_destino)}…`},
      []) : null,
    ap ? el("button", {type: "button", textContent: "Cancelar", onclick: () => api("/api/estudio/aprender", {cancelar: true})}) : null,
    ...(m.length ? m.slice(0, 6).map(([puerto, canal, cc, v]) => el("span", {className: "auto-chip"}, [
      `${puerto.split(/[:]/)[0]} · ch${canal} · ${nombreCC(cc)} = ${v}`,
      p ? el("button", {type: "button", textContent: "Ver", title: "Ver y editar este CC en la pista", onclick: () => { E.autoVer[p.id] = String(cc); localStorage.setItem("estudio:autover", JSON.stringify(E.autoVer)); pintar(); }}) : null]))
      : [el("span", {className: "es-ayuda", textContent: (E.estado || {}).activo ? "Todavía no llega nada." : "Prende el Modo Estudio para escuchar las perillas de las máquinas."})]));
}

async function grabarPerillas(si, modo) {
  try {
    const r = await api("/api/estudio/grabar", {grabando: si, modo: modo || $("es-modo-toma").value});
    E.estado = Object.assign(E.estado || {}, r);
    if (!si && r.arreglo && r.arreglo.rev > (E.rev || 0)) recargarArreglo(r.arreglo);
    pintarGrabar();
    aviso(si ? "Grabando perillas: dale Play y mueve las perillas de la máquina de cada pista (● en la pista = solo esas)" : "Grabación cerrada");
  } catch (e) { aviso(e.message, true); }
}
function pintarGrabar() {
  const e = E.estado || {};
  const b = $("es-grabar");
  b.setAttribute("aria-pressed", e.grabando ? "true" : "false");
  b.classList.toggle("rec", !!e.grabando);
  b.textContent = e.grabando ? `● Grabando${e.toma ? ` (${e.toma})` : ""}` : "● Grabar";
  if (e.modo_toma && document.activeElement !== $("es-modo-toma")) $("es-modo-toma").value = e.modo_toma;
}
async function recargarArreglo(a) {
  // Una toma grabada aquí se puede deshacer; lo que llega de otra pantalla no: deshacerlo borraría ese trabajo.
  if (a) E.historia.push(JSON.stringify(E.arreglo));
  else { a = (await api("/api/estudio")).arreglo; E.historia = []; }
  P = null;
  E.arreglo = a; E.rev = a.rev || 0;
  const ids = new Set(a.regiones.map((r) => r.id));
  E.sels = new Set([...E.sels].filter((x) => ids.has(x)));
  if (E.sel && !ids.has(E.sel)) E.sel = null;
  pintar();
}


// --- Samples en la Raspberry (etapa 4 de la beta): one-shots, fills y rises por el DAC ---

const PAPELES_SAMPLE = [["fx", "FX one-shot"], ["rise", "Rise"], ["bombo", "Bombo (fills)"], ["caja", "Caja (fills)"], ["hat", "Hat"], ["capa", "Capa"], ["otro", "Otro"]];
const LADOS = [["ambos", "Los dos lados"], ["izq", "Izquierda → Input 1"], ["der", "Derecha → Input 2"]];
E.rasp = {muestras: [], estado: null};
const esPercusion = (pid) => ["bateria", "samples", "kit"].includes((E.arreglo.pistas.find((p) => p.id === pid) || {}).tipo);
const tipoClip = (c) => c.motor === "bateria" ? "bateria" : c.motor === "samples" ? "samples" : c.motor === "kit" ? "kit" : "notas";

async function cargarMuestrasRasp() {
  try { E.rasp = await api("/api/estudio/muestras"); } catch (e) { aviso(e.message, true); }
}

function slotsDe(p) {
  return (p.slots || []).map((s, k) => ({drum: k + 1, nota: 36 + k, papel: s.papel, sample: s.muestra, lado: s.lado}));
}

function pintarSlots(cont, p) {
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const nombres = E.rasp.muestras.map((m) => m.nombre);
  const filas = (p.slots || []).map((s, k) => el("div", {className: "kit-fila"}, [
    el("b", {textContent: `${k + 1}`}),
    el("select", {"aria-label": `Sample del slot ${k + 1}`, onchange: (ev) => cambio(() => { p.slots[k].muestra = ev.target.value; })},
      [el("option", {value: "", textContent: "— elige un sample —", selected: !s.muestra}),
        ...Array.from(new Set([...nombres, s.muestra].filter(Boolean))).map((n) => el("option", {value: n, textContent: n, selected: s.muestra === n}))]),
    el("select", {"aria-label": "Papel", onchange: (ev) => cambio(() => { p.slots[k].papel = ev.target.value; })},
      PAPELES_SAMPLE.map(([v, t]) => el("option", {value: v, textContent: t, selected: s.papel === v}))),
    (E.rasp.estado || {}).ajustes && E.rasp.estado.ajustes.mono !== false ? null
      : el("select", {"aria-label": "Salida", onchange: (ev) => cambio(() => { p.slots[k].lado = ev.target.value; })},
        LADOS.map(([v, t]) => el("option", {value: v, textContent: t, selected: s.lado === v}))),
    boton("▶", () => probarRasp(s.muestra, s.lado), {title: "Que suene ya en la Raspberry", disabled: !s.muestra}),
    boton("En el punto", () => ponerOneShot(p, k), {title: "Pone este sample una vez donde está el punto (clic en la pista)", disabled: !s.muestra}),
    boton("×", () => cambio(() => { p.slots.splice(k, 1); }), {title: "Quitar el slot"})]));
  cont.append(grupo("Slots de la pista (sample · papel · salida)", el("div", {className: "kit"}, [...filas,
    (p.slots || []).length < 8 ? boton("+ Slot", () => cambio(() => { p.slots = p.slots || []; p.slots.push({muestra: nombres[0] || "", papel: "fx", lado: "ambos"}); })) : null])));
  pintarBibliotecaRasp(cont);
}

function pintarBibliotecaRasp(cont) {
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const archivo = el("input", {type: "file", accept: ".wav,audio/wav", multiple: true, "aria-label": "Subir samples .wav",
    onchange: async (ev) => {
      for (const f of ev.target.files) {
        try {
          const r = await fetch(`/api/estudio/muestra/subir?nombre=${encodeURIComponent(f.name)}`, {method: "POST", body: f});
          const j = await r.json();
          if (!r.ok) throw new Error(j.error || r.status);
          aviso(`Subido: ${j.nombre}`);
        } catch (e) { aviso(`${f.name}: ${e.message}`, true); }
      }
      await cargarMuestrasRasp();
    }});
  const lista = el("div", {className: "auto-patches"}, E.rasp.muestras.length ? E.rasp.muestras.map((m) => el("span", {className: "auto-chip"}, [
    `${m.nombre}${m.segundos != null ? ` · ${m.segundos} s` : ""}`,
    boton("▶", () => probarRasp(m.nombre), {title: "En la Raspberry"}),
    boton("♪", () => new Audio(`/api/estudio/muestra?nombre=${encodeURIComponent(m.nombre)}`).play(), {title: "Escuchar aquí, en el PC"}),
    boton("×", async () => {
      if (!confirm(`¿Borrar ${m.nombre} de la Raspberry?`)) return;
      E.rasp.muestras = (await api("/api/estudio/muestra/borrar", {nombre: m.nombre})).muestras; pintarEditor();
    }, {title: "Borrar de la Raspberry"})]))
    : [el("span", {className: "es-ayuda", textContent: "Todavía no hay samples: sube .wav desde el PC (quedan en la Raspberry)."})]);
  cont.append(grupo("Samples en la Raspberry", el("div", {className: "auto-tab"}, [el("label", {className: "auto-fila"}, ["Subir .wav", archivo]), lista])));
  const st = E.rasp.estado || {}, aj = st.ajustes || {};
  const campo = (k, txt, min, max) => el("label", {className: "auto-fila"}, [txt, el("input", {type: "number", min, max, value: aj[k] ?? "", style: {width: "70px"},
    onchange: async (ev) => { try { E.rasp.estado = (await api("/api/estudio/dac", {[k]: +ev.target.value})).estado; } catch (e) { aviso(e.message, true); } }})]);
  cont.append(grupo("Salida de audio (DAC)", el("div", {className: "auto-fila"}, [
    el("label", {className: "auto-fila"}, ["Salida de audio", el("select", {"aria-label": "Salida de audio de la Raspberry",
      onchange: async (ev) => { try { E.rasp.estado = (await api("/api/estudio/dac", {dispositivo: ev.target.value})).estado; pintarEditor(); } catch (e) { aviso(e.message, true); } }},
      [...(E.rasp.dispositivos || []).map((d) => el("option", {value: d.id, textContent: `${d.usb ? "USB · " : ""}${d.nombre}`, selected: aj.dispositivo === d.id})),
        el("option", {value: "default", textContent: "default (la del sistema)", selected: aj.dispositivo === "default"}),
        ...(aj.dispositivo && aj.dispositivo !== "default" && !(E.rasp.dispositivos || []).some((d) => d.id === aj.dispositivo)
          ? [el("option", {value: aj.dispositivo, textContent: `${aj.dispositivo} (no lo veo conectado)`, selected: true})] : [])])]),
    el("button", {type: "button", textContent: "Probar tono", title: "Un pitido por la salida elegida (no necesita samples ni numpy)", onclick: async () => {
      try {
        const r = await api("/api/estudio/dac/tono", {});
        if (r.error_audio) aviso(`La salida no sonó: ${r.error_audio}`, true); else aviso("Pitido enviado: ¿sonó por la Circuit?");
      } catch (e) { aviso(e.message, true); }
    }}),
    el("button", {type: "button", textContent: "↻", title: "Buscar otra vez las salidas de audio (si recién conectaste el DAC)", onclick: async () => { await cargarMuestrasRasp(); pintarEditor(); }}),
    (aj.dispositivo === "default" && (E.rasp.dispositivos || []).some((d) => d.usb)) ? el("span", {className: "auto-esperando", textContent: "Hay un DAC USB: elígelo en la lista (default suele ser la salida de la placa)"}) : null,
    (E.rasp.dispositivos || []).length ? null : el("span", {className: "auto-esperando", textContent: "No veo salidas de audio (¿falta alsa-utils o el DAC no está conectado?)"}),
    el("label", {className: "auto-fila", title: "Un solo cable a una entrada de la Circuit: todo suena igual por los dos lados. Sin marcar: cada slot elige izquierda (Input 1) o derecha (Input 2)."}, [
      el("input", {type: "checkbox", checked: aj.mono !== false, onchange: async (ev) => {
        try { E.rasp.estado = (await api("/api/estudio/dac", {mono: ev.target.checked})).estado; pintarEditor(); } catch (e) { aviso(e.message, true); } }}),
      "Una sola entrada de la Circuit (mono)"]),
    campo("latencia_ms", "Búfer ms", 10, 200), campo("compensa_ms", "Adelanto ms", 0, 300),
    el("label", {className: "auto-fila"}, ["Volumen", el("input", {type: "range", min: 0, max: 100, value: Math.round((aj.volumen ?? 0.9) * 100),
      onchange: async (ev) => { E.rasp.estado = (await api("/api/estudio/dac", {volumen: ev.target.value / 100})).estado; }})]),
    el("span", {className: st.disponible || st.error ? "auto-esperando" : "es-ayuda",
      textContent: st.disponible || st.error || (st.sonando ? "Audio abierto" : "Listo (el audio se abre con el primer sample)")})])));
  cont.append(el("p", {className: "es-ayuda", textContent: "Adelanto: si los samples suenan tarde respecto de la Circuit, súbelo; si suenan antes, bájalo."}));
}

async function probarRasp(nombre, lado) {
  try { await api("/api/estudio/muestra/probar", {nombre, lado: lado || "ambos"}); }
  catch (e) { aviso(e.message, true); }
}

function ponerOneShot(p, k) {
  if (!E.punto || E.punto.pista !== p.id) return aviso("Haz clic en la pista de samples donde quieres el sample", true);
  const cid = id("c"), rid = id("r"), desde = E.punto.paso, s = p.slots[k];
  cambio((a) => {
    a.clips[cid] = {nombre: s.muestra.replace(/\.wav$/i, ""), origen: "", motor: "samples", parte: "", estilo: s.papel, seed: "", fav: false, familia: "",
      contexto: null, compases: 1, notas: [[0, 36 + k, 110, 3]]};
    vaciar(desde, desde + 16, [p.id]);
    a.regiones.push({id: rid, pista: p.id, clip: cid, desde, pasos: 16, recorte: 0, transponer: 0, calla_fin: 0, silencios: []});
  });
  elegir([rid]); pintar();
}


// --- Librería de beats (los grooves de tus loops y los fills/rises con tus reglas, del editor de templates) ---

const LIB = Object.assign({tipo: "beat", energia: "", buscar: "", etiqueta: "", densa: false, mios: false, psy: true, negras: true},
  JSON.parse(localStorage.getItem("estudio:libfiltro") || "{}"));
const TIPOS_LIB = [["", "Todos"], ["beat", "Beats"], ["top", "Tops (sin bombo)"], ["fill", "Fills"], ["rise", "Rises"], ["break", "Breaks"], ["intro", "Intros"]];
const CARRIL_PAPEL = {K: "bombo", S: "caja", H: "hat", P: "capa"};
E.lib = null;

async function cargarLib() {
  try { E.lib = (await api("/api/estudio/beats")).beats; } catch (e) { E.lib = []; aviso(e.message, true); }
}

// Un beat «psy»: el bombo cae en las 4 negras de cada compás y no hay bombo de más (muchos loops
// pasaron a MIDI con el bombo mal leído).
function bomboPsy(b) {
  const k = b.carriles.K;
  return [0, 4, 8, 12, 16, 20, 24, 28].every((s) => k[s]) && k.filter(Boolean).length <= 12;
}

function filtrarLib() {
  const q = LIB.buscar.trim().toLowerCase();
  return (E.lib || []).filter((b) => (!LIB.psy || b.tipo !== "beat" || b.origen === "mio" || bomboPsy(b)) && (!LIB.tipo || b.tipo === LIB.tipo) && (!LIB.energia || b.energia === LIB.energia)
    && (!LIB.etiqueta || b.etiquetas.includes(LIB.etiqueta)) && (LIB.densa || !b.etiquetas.includes("percusión densa"))
    && (!LIB.mios || b.origen === "mio") && (!q || `${b.nombre} ${b.fuente} ${b.estilo} ${b.etiquetas.join(" ")}`.toLowerCase().includes(q)));
}

function notasPapel(p) {
  const m = {};
  for (const d of kitDe(p)) if (!(d.papel in m)) m[d.papel] = d.nota;
  return m;
}

// Igual que libreria_beats.a_notas: un fill con «desde» va pegado al final del tramo; lo demás se repite.
function beatANotas(b, p, a, bb) {
  const largo = bb - a, np = notasPapel(p), res = [];
  const negras = LIB.negras && ["beat", "top", "intro"].includes(b.tipo);
  for (const [k, papel] of Object.entries(CARRIL_PAPEL)) {
    const nota = np[papel];
    if (nota == null) continue;
    // «Bombo en negras»: el bombo de la librería se cambia por uno psy firme; el groove sale de lo demás.
    const fila = k === "K" && negras ? Array.from({length: 32}, (_, s) => (s % 4 === 0 ? (s % 16 === 0 ? 114 : 106) : 0)) : b.carriles[k];
    if (b.desde != null) {
      for (let s = b.desde; s < 32; s++) { const pos = largo - (32 - s); if (pos >= 0 && pos < largo && fila[s]) res.push([pos * 6, nota, fila[s], 3]); }
    } else {
      for (let pos = 0; pos < largo; pos++) { const v = fila[pos % 32]; if (v) res.push([pos * 6, nota, v, 3]); }
    }
  }
  return res.sort((x, y) => x[0] - y[0]);
}

function miniBeat(b) {
  const c = el("canvas", {className: "lib-mini", width: 128, height: 24});
  const g = c.getContext("2d");
  const negras = LIB.negras && ["beat", "top", "intro"].includes(b.tipo);
  ["K", "S", "H", "P"].forEach((k, f) => (k === "K" && negras ? Array.from({length: 32}, (_, s) => (s % 4 === 0 ? 110 : 0)) : b.carriles[k]).forEach((v, s) => {
    if (!v) return;
    g.fillStyle = k === "K" ? `rgba(240,164,107,${0.4 + v / 210})` : `rgba(185,166,255,${0.35 + v / 200})`;
    g.fillRect(s * 4, f * 6, 3, 5);
  }));
  if (b.desde != null) { g.fillStyle = "#ff7ad955"; g.fillRect(b.desde * 4, 0, 1, 24); }
  return c;
}

async function probarLib(obj, p, desdeId) {
  const lista = filtrarLib();
  if (!lista.length) return aviso("No hay beats con esos filtros", true);
  let orden = lista.slice();
  for (let i = orden.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [orden[i], orden[j]] = [orden[j], orden[i]]; }
  if (desdeId) { const k = orden.findIndex((b) => b.id === desdeId); if (k > 0) orden.unshift(...orden.splice(k, 1)); }
  orden = orden.slice(0, 300);
  const compases = Math.max(1, Math.ceil((obj.b - obj.a) / 16));
  empezarPropuesta("generar", {pista: obj.pista, a: obj.a, b: obj.b}, orden.map((b) => ({
    nombre: b.nombre, motor: p.tipo === "samples" ? "samples" : "bateria", estilo: `${b.tipo} · ${b.energia}`, seed: b.id,
    compases, notas: beatANotas(b, p, obj.a, obj.b), contexto: null})));
}

async function subirLib(ev) {
  for (const f of ev.target.files) {
    try {
      const datos = JSON.parse(await f.text());
      const r = await api("/api/estudio/beats/subir", {archivo: datos});
      if (r.beats) E.lib = r.beats;
      if (r.bancos) E.bancos = r.bancos;
      aviso(`${f.name}: ${r.texto}`);
    } catch (e) { aviso(`${f.name}: ${e.message}`, true); }
  }
  pintarEditor();
}

function pintarLibreria(cont, obj, p) {
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  if (E.lib === null) { cargarLib().then(pintarEditor); cont.append(el("p", {className: "es-ayuda", textContent: "Cargando la librería…"})); return; }
  const rep = () => { localStorage.setItem("estudio:libfiltro", JSON.stringify(LIB)); pintarEditor(); };
  const subir = el("input", {type: "file", accept: ".json,application/json", multiple: true, "aria-label": "Cargar librería del editor", onchange: subirLib});
  if (!E.lib.length) {
    cont.append(grupo("Librería de beats", el("div", {className: "auto-tab"}, [
      el("p", {className: "es-ayuda", textContent: "Todavía no está en la Raspberry. Sube los archivos del editor de templates: libreria_loops.json y libreria_generada.json (en D:\\produccion_musica\\circuit_tracks\\editor_templates\\datos), y nombres_banco.json para los nombres de tu pack."}),
      el("label", {className: "auto-fila"}, ["Cargar archivos", subir])])));
    return;
  }
  const lista = filtrarLib();
  const etiquetas = Array.from(new Set(E.lib.flatMap((b) => b.etiquetas))).sort();
  cont.append(el("div", {className: "auto-tab"}, [
    el("div", {className: "auto-fila"}, [
      el("div", {className: "x-chips"}, TIPOS_LIB.map(([v, t]) => boton(t, () => { LIB.tipo = v; rep(); }, {"aria-pressed": LIB.tipo === v ? "true" : "false"}))),
      el("select", {"aria-label": "Energía", onchange: (ev) => { LIB.energia = ev.target.value; rep(); }},
        [["", "Toda energía"], ["baja", "Energía baja"], ["media", "Media"], ["alta", "Alta"]].map(([v, t]) => el("option", {value: v, textContent: t, selected: LIB.energia === v}))),
      el("select", {"aria-label": "Etiqueta", onchange: (ev) => { LIB.etiqueta = ev.target.value; rep(); }},
        [el("option", {value: "", textContent: "Toda etiqueta"}), ...etiquetas.map((t) => el("option", {value: t, textContent: t, selected: LIB.etiqueta === t}))]),
      el("input", {type: "search", placeholder: "Buscar: pack, nombre…", value: LIB.buscar, style: {width: "170px"}, "aria-label": "Buscar beats",
        onchange: (ev) => { LIB.buscar = ev.target.value; rep(); }}),
      el("label", {className: "auto-fila"}, [el("input", {type: "checkbox", checked: LIB.densa, onchange: (ev) => { LIB.densa = ev.target.checked; rep(); }}), "percusión densa"]),
      el("label", {className: "auto-fila"}, [el("input", {type: "checkbox", checked: LIB.mios, onchange: (ev) => { LIB.mios = ev.target.checked; rep(); }}), "solo los míos"]),
      el("label", {className: "auto-fila", title: "Esconde los beats cuyo bombo no cae en las 4 negras (los loops que se pasaron mal a MIDI)"},
        [el("input", {type: "checkbox", checked: LIB.psy, onchange: (ev) => { LIB.psy = ev.target.checked; rep(); }}), "solo con bombo psy"]),
      el("label", {className: "auto-fila", title: "Al probar o poner un beat, su bombo se cambia por uno en negras firme (los fills y rises quedan como son)"},
        [el("input", {type: "checkbox", checked: LIB.negras, onchange: (ev) => { LIB.negras = ev.target.checked; rep(); }}), "bombo en negras"])]),
    el("div", {className: "auto-fila"}, [
      el("b", {textContent: `${lista.length} de ${E.lib.length}`}),
      el("button", {type: "button", className: "es-primario", disabled: !obj, onclick: () => probarLib(obj, p), title: "Prueba en el tramo marcado: ← → recorre, Enter deja el que te guste"},
        ["Probar en el tramo", el("kbd", {textContent: "G"})]),
      obj ? el("span", {className: "es-ayuda", textContent: `${pasoTexto(obj.a)} → ${pasoTexto(obj.b)} · los fills van pegados al final del tramo`})
        : el("span", {className: "es-ayuda", textContent: "Marca un tramo en la pista para probarlos ahí"}),
      el("label", {className: "auto-fila", style: {marginLeft: "auto"}}, ["Sumar archivos", subir])]),
    el("div", {className: "lib-lista"}, lista.slice(0, 60).map((b) => el("div", {className: "lib-item"}, [
      miniBeat(b),
      el("div", {className: "lib-txt"}, [el("b", {textContent: b.nombre}),
        el("span", {textContent: `${b.tipo} · ${b.energia}${b.bpm ? ` · ${b.bpm} BPM` : ""} · ${b.fuente}`})]),
      boton("Probar", () => probarLib(obj, p, b.id), {disabled: !obj}),
      b.origen === "mio" ? boton("×", async () => { E.lib = (await api("/api/estudio/beats/borrar", {id: b.id})).beats; pintarEditor(); }, {title: "Borrar de la librería"}) : null]))),
    lista.length > 60 ? el("p", {className: "es-ayuda", textContent: `…y ${lista.length - 60} más: «Probar en el tramo» los recorre todos con ← →.`}) : null]));
}

// Lo que suena en el tramo de la batería, a la librería (como beat tuyo).
async function guardarEnLib(o, p, nombre, tipo, energia) {
  const np = notasPapel(p), papelDe = {};
  for (const [papel, nota] of Object.entries(np)) papelDe[nota] = papel;
  const carriles = {K: Array(32).fill(0), S: Array(32).fill(0), H: Array(32).fill(0), P: Array(32).fill(0)};
  const inv = {bombo: "K", caja: "S", hat: "H", capa: "P"};
  for (const [t, nota, vel] of notasEn(o.pista, o.a, Math.min(o.b, o.a + 32))) {
    const k = inv[papelDe[nota]], s = Math.round(t / 6);
    if (k && s < 32) carriles[k][s] = Math.max(carriles[k][s], vel);
  }
  try {
    E.lib = (await api("/api/estudio/beats/guardar", {beat: {nombre, tipo, energia, fuente: "Estudio", carriles}})).beats;
    aviso(`«${nombre}» quedó en la librería`);
  } catch (e) { aviso(e.message, true); }
}


// --- Editor de clip (como el de Ableton) con modificadores no destructivos ---
// Un solo flujo: eliges notas → aplicas algo → escuchas → te quedas. Las notas guardadas son la base;
// los modificadores (densidad en curva, velocidad, largo, transponer) se aplican al sonar y se
// pueden prender, apagar, cambiar o quitar cuando quieras. «Fijar» los vuelve notas.

const CE = Object.assign({grid: 6, fold: false, modo: "sel", sel: new Set(), top: null, rango: null, filas: 22},
  JSON.parse(localStorage.getItem("estudio:clipedit") || "{}"), {sel: new Set(), rango: null, top: null});
const guardarCE = () => localStorage.setItem("estudio:clipedit", JSON.stringify({grid: CE.grid, fold: CE.fold, filas: CE.filas, mono: CE.mono}));
const claveNota = (n) => `${n[0]}:${n[1]}`;

// ---- Modificadores: igual que estudio.aplicar_mods (Python) ----
function valorCurva(curva, x) {
  if (x <= curva[0][0]) return curva[0][1];
  for (let i = 0; i + 1 < curva.length; i++) {
    const [x0, y0] = curva[i], [x1, y1] = curva[i + 1];
    if (x0 <= x && x <= x1) return x1 > x0 ? y0 + (y1 - y0) * (x - x0) / (x1 - x0) : y1;
  }
  return curva[curva.length - 1][1];
}
function fuerzaNota(n) {
  const paso = Math.floor(n[0] / 6) % 16;
  return (paso % 4 === 0 ? 3 : paso % 4 === 2 ? 2 : 1) + n[2] / 254 + ((n[0] * 7919 + n[1] * 104729) % 1000) / 2500;
}
function aplicarMods(notas, compases, mods, contexto) {
  let res = notas.map((n) => n.slice());
  const total = Math.max(1, compases * TPC);
  for (const m of mods || []) {
    if (m.on === false || !res.length) continue;
    if (m.tipo === "densidad") {
      const orden = res.map((_, i) => i).sort((i, j) => (fuerzaNota(res[j]) - fuerzaNota(res[i])) || (res[i][0] - res[j][0]) || (res[i][1] - res[j][1]));
      const rango = new Map(orden.map((i, k) => [i, (k + 0.5) / res.length]));
      res = res.filter((n, i) => rango.get(i) <= valorCurva(m.curva, n[0] / total) + 1e-9);
    } else if (m.tipo === "velocidad") {
      for (const n of res) n[2] = Math.max(1, Math.min(127, Math.round(n[2] * valorCurva(m.curva, n[0] / total) / 0.8)));
    } else if (m.tipo === "largo") {
      res.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
      res.forEach((n, i) => {
        const sig = (res.slice(i + 1).find((x) => x[0] > n[0]) || [total])[0];
        n[3] = m.ligado ? sig - n[0] : Math.max(1, Math.min(Math.max(sig - n[0], n[3]), Math.round(n[3] * m.factor)));
      });
    } else if (m.tipo === "transponer") {
      const esc = m.grados && contexto ? escalaDe(contexto) : null;
      for (const n of res) {
        let v = n[1];
        if (esc && esc.length) {
          let i = 0; esc.forEach((x, j) => { if (Math.abs(x - v) < Math.abs(esc[i] - v)) i = j; });
          v = esc[Math.max(0, Math.min(esc.length - 1, i + m.grados))] + (v - esc[i]);
        }
        n[1] = Math.max(0, Math.min(127, v + (m.semitonos || 0)));
      }
    }
  }
  return res.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
}
const CURVAS = {
  plana: (v) => [[0, v], [1, v]], sube: () => [[0, 0.15], [1, 1]], baja: () => [[0, 1], [1, 0.15]],
  v: () => [[0, 1], [0.5, 0.2], [1, 1]], lambda: () => [[0, 0.2], [0.5, 1], [1, 0.2]]};

// El clip del editor, solo de esta región (si estaba compartido, se copia).
function clipPropio(f) {
  if (E.arreglo.regiones.filter((r) => r.clip === f.cid).length > 1) ponerFrase(f, f.notas);
  const g = fraseActual();
  return g && g.clip;
}
function cambiarMods(f, fn) {
  if (P) { terminarPropuesta(); f = fraseActual(); if (!f) return; }   // (no deja una opción a medio probar encima)
  const c = clipPropio(f);
  if (!c) return;
  cambio(() => { c.mods = c.mods || []; fn(c.mods); if (!c.mods.length) delete c.mods; });
  if (EX.tocando) tocarFrase(true);
  pintarEditor();
}
function efectivas(f) {
  const c = f.clip || {};
  const m = aplicarMods(f.notas, f.nb, c.mods, c.contexto || bloqueEn(f.o.a));
  return c.tarjetas ? aplicarTarjetas(m, f.nb, c.tarjetas, c.contexto) : m;
}

// ---- Edición de notas ----
// Herramientas del roll (teclas 1-8). Los pinceles se arrastran: lo que tocas cambia al soltar,
// cada pasada es distinta y Ctrl+Z la deshace.
const HERR = [["sel", "↖ Elegir", "1"], ["lapiz", "✎ Lápiz", "2"], ["dibujar", "〰 Dibujar", "3"], ["borrar", "⌫ Borrar", "4"],
  ["ralear", "⋯ Ralear", "5"], ["largos", "↔ Largos al azar", "6"], ["vel", "▮ Velocidad", "7"], ["mutar", "✺ Mutar zona", "8"]];
const AYUDA_HERR = {
  sel: "Doble clic pone o borra · arrastrar mueve (Alt copia) · desde el borde alarga · recuadro elige · regla: elige compases",
  lapiz: "Clic pone una nota (arrastra para alargarla) · clic en una nota la borra",
  dibujar: "Arrastra: dibuja el contorno y pone una nota por paso de la rejilla, en la escala (reemplaza lo que había en esos pasos)",
  borrar: "Arrastra por encima: borra las notas de esos pasos",
  ralear: "Arrastra por encima: saca las notas más débiles de esa zona (otra pasada saca las siguientes)",
  largos: "Arrastra por encima: cada nota de esa zona queda con un largo al azar (otra pasada, otros largos)",
  vel: "Arrastra: la altura del puntero es la fuerza de las notas de esos pasos (también en el carril de abajo)",
  mutar: "Frota una zona: muta solo esa parte, al tiro (otra pasada, otra mutación)"};
if (!HERR.some(([k]) => k === CE.modo)) CE.modo = "sel";
if (CE.mono === undefined) CE.mono = true;
const guardarCE2 = () => localStorage.setItem("estudio:clipedit", JSON.stringify({grid: CE.grid, fold: CE.fold, filas: CE.filas, mono: CE.mono}));
const escalaClip = (f) => escalaDe((f.clip || {}).contexto || bloqueEn(f.o.a));
function moverGrados(n, k, esc) {
  if (!esc || !esc.length) return n + k;
  let i = 0; esc.forEach((x, j) => { if (Math.abs(x - n) < Math.abs(esc[i] - n)) i = j; });
  return esc[Math.max(0, Math.min(esc.length - 1, i + k))] + (n - esc[i]);
}
function aEscala(n, esc) {
  if (!esc || !esc.length) return n;
  return esc.reduce((m, x) => (Math.abs(x - n) < Math.abs(m - n) ? x : m), esc[0]);
}

// Oír una nota al ponerla o moverla.
let ultimaOida = 0;
function oir(f, nota, vel) {
  const ahora = performance.now();
  if (ahora - ultimaOida < 60 || nota == null) return;
  ultimaOida = ahora;
  api("/api/estudio/nota", {pista: f.o.pista, nota, vel: vel || 100}).catch(() => {});
}

function guardarNotas(f, notas, seleccion, oirla) {
  const L = f.nb * TPC;
  let limpias = notas.filter((n) => n[0] >= 0 && n[0] < L).map(([t, n, v, d]) => [Math.round(t), Math.max(0, Math.min(127, Math.round(n))), Math.max(1, Math.min(127, Math.round(v))), Math.max(1, Math.min(L - Math.round(t), Math.round(d)))]);
  const nuevas = new Set((seleccion || []).map(claveNota));
  if (CE.mono && !esPadF(f)) {
    // Mono (como un riff): una nota por paso (gana la nueva) y ninguna pisa a la siguiente.
    const porT = new Map();
    for (const n of limpias) { const v = porT.get(n[0]); if (!v || nuevas.has(claveNota(n)) || (!nuevas.has(claveNota(v)) && n[1] > v[1])) porT.set(n[0], n); }
    limpias = [...porT.values()].sort((a, b) => a[0] - b[0]);
    limpias.forEach((n, i) => { if (i + 1 < limpias.length) n[3] = Math.max(1, Math.min(n[3], limpias[i + 1][0] - n[0])); });
  }
  limpias.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  ponerFrase(f, limpias);
  if (seleccion) CE.sel = new Set(seleccion.map(claveNota));
  if (oirla && seleccion && seleccion.length) oir(f, seleccion[0][1], seleccion[0][2]);
  pintarEditor();
}
const elegidasCE = (f) => f.notas.filter((n) => CE.sel.has(claveNota(n)));
const esPadF = (f) => !!f && ((f.clip || {}).motor === "pads" || ((f.clip || {}).gen || {}).motor === "pads" || f.o.pista === "pads");

// La zona de trabajo: los compases elegidos en la regla, o lo que abarcan las notas elegidas, o todo.
function zonaCE(f) {
  const sel = elegidasCE(f);
  if (CE.rango) return CE.rango;
  if (sel.length) return [Math.floor(Math.min(...sel.map((n) => n[0])) / CE.grid) * CE.grid, Math.ceil(Math.max(...sel.map((n) => n[0] + Math.min(n[3], CE.grid))) / CE.grid) * CE.grid];
  return [0, f.nb * TPC];
}
const enZona = (n, [a, b]) => n[0] >= a && n[0] < b;
// Las que se tocan: las elegidas, o las de la zona si no hay ninguna elegida.
function tocadas(f) {
  const sel = elegidasCE(f);
  return sel.length ? sel : f.notas.filter((n) => enZona(n, zonaCE(f)));
}

function rotar(f, dir) {
  const [a, b] = zonaCE(f), L = b - a, mueven = tocadas(f);
  const nuevas = mueven.map(([t, n, v, d]) => [a + (((t - a + dir * CE.grid) % L) + L) % L, n, v, d]);
  guardarNotas(f, f.notas.filter((x) => !mueven.includes(x)).concat(nuevas), elegidasCE(f).length ? nuevas : []);
  aviso(`Ritmo rotado ${dir > 0 ? "→" : "←"} un paso`);
}
function alReves(f) {
  const [a, b] = zonaCE(f), mueven = tocadas(f);
  const nuevas = mueven.map(([t, n, v, d]) => [a + b - t - Math.min(d, CE.grid), n, v, d]).map((x) => [Math.max(a, Math.round(x[0] / CE.grid) * CE.grid), x[1], x[2], x[3]]);
  guardarNotas(f, f.notas.filter((x) => !mueven.includes(x)).concat(nuevas), elegidasCE(f).length ? nuevas : []);
  aviso("Al revés");
}
function invertir(f) {
  const esc = escalaClip(f), mueven = tocadas(f);
  if (!mueven.length) return;
  const eje = aEscala(Math.round((Math.min(...mueven.map((n) => n[1])) + Math.max(...mueven.map((n) => n[1]))) / 2), esc);
  const grado = (n) => { const i = esc.indexOf(aEscala(n, esc)); return i; };
  const ie = grado(eje);
  const nuevas = mueven.map(([t, n, v, d]) => [t, esc.length ? esc[Math.max(0, Math.min(esc.length - 1, 2 * ie - grado(n)))] : 2 * eje - n, v, d]);
  guardarNotas(f, f.notas.filter((x) => !mueven.includes(x)).concat(nuevas), elegidasCE(f).length ? nuevas : []);
  aviso("Melodía invertida (en la escala)");
}
function llenarCon(f) {
  const [a, b] = zonaCE(f), L = f.nb * TPC, patron = tocadas(f);
  if (!patron.length || b >= L) return aviso("Elige notas o compases que no lleguen al final del clip", true);
  let notas = f.notas.filter((n) => n[0] < b);
  for (let k = b; k < L; k += b - a) notas = notas.concat(patron.map(([t, n, v, d]) => [t - a + k, n, v, d]).filter((x) => x[0] < L));
  guardarNotas(f, notas, []);
  aviso(`Repetido hasta el final del clip`);
}
// R: otra versión de lo elegido (o de la zona), al tiro. Ctrl+Z vuelve.
async function dado(f) {
  const [a, b] = zonaCE(f);
  const sel = elegidasCE(f);
  const base = (sel.length ? sel : f.notas.filter((n) => enZona(n, [a, b])));
  const za = Math.floor(a / TPC) * TPC, zb = Math.ceil(b / TPC) * TPC;
  if (!base.length) return aviso("Ahí no hay notas", true);
  const ctx = (f.clip || {}).contexto || bloqueEn(f.o.a) || {};
  try {
    const r = await api("/api/estudio/pincel", {notas: f.notas.filter((n) => enZona(n, [za, zb])).map(([t, n, v, d]) => [t - za, n, v, d]), compases: (zb - za) / TPC,
      tipo: "mutar", zona: [a - za, b - za], seed: Math.random().toString(36).slice(2, 7), opciones: VAR, tonica: ctx.tonica, escala: ctx.escala});
    const g = fraseActual();
    const nuevas = r.notas.map(([t, n, v, d]) => [t + za, n, v, d]);
    const dentro = nuevas.filter((n) => enZona(n, [a, b]));
    guardarNotas(g, g.notas.filter((n) => n[0] < za || n[0] >= zb).concat(nuevas), sel.length ? dentro : []);
    aviso("Otra tirada (R otra vez · Ctrl+Z vuelve)");
  } catch (e) { aviso(e.message, true); }
}

function teclaClip(ev) {
  if (E.tab !== "secuencia" || !CE.activo) return false;
  const f = fraseActual();
  if (!f || f.propuesta) return false;
  const ctrl = ev.ctrlKey || ev.metaKey, k = ev.key.toLowerCase();
  const sel = elegidasCE(f), resto = f.notas.filter((n) => !CE.sel.has(claveNota(n)));
  const esc = escalaClip(f);
  const cambiar = (fn) => {
    if (!sel.length) return true;
    const nuevas = sel.map(fn);
    guardarNotas(f, resto.concat(nuevas), nuevas, true);
    return true;
  };
  if (!ctrl) {
    const h = HERR.find((x) => x[2] === ev.key);
    if (h) { CE.modo = h[0]; pintarEditor(); aviso(h[1]); return true; }
  }
  const ts = tarjetaSel(f);
  if (ts && !sel.length) {   // con una tarjeta elegida (y ninguna nota): las teclas van a la tarjeta
    if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") { seedTarjeta(f, ev.key === "ArrowRight" ? 1 : -1); return true; }
    if (!ctrl && k === "r") { seedTarjeta(f, "dado"); return true; }
    if (ev.key === "Delete" || ev.key === "Backspace") { cambiarTarjetas(f, (xs) => xs.splice(xs.findIndex((x) => x.id === ts.id), 1)); CE.tarj = null; pintarEditor(); return true; }
    if (ctrl && k === "c") { copiarTarjeta(f); return true; }
    if (ev.key === "Escape") { CE.tarj = null; pintarEditor(); return true; }
  }
  if (ctrl && k === "v" && CE.copiaT && !CE.copia) { pegarTarjeta(f); return true; }
  if (!ctrl && k === "v") { nuevaTarjeta(f); return true; }
  if (ev.key === "Delete" || ev.key === "Backspace") { if (sel.length) guardarNotas(f, resto, []); return true; }
  if (ev.key === "ArrowUp" || ev.key === "ArrowDown") {
    const s = ev.key === "ArrowUp" ? 1 : -1;
    return cambiar(([t, n, v, d]) => [t, ev.shiftKey ? n + 12 * s : ev.altKey ? n + s : moverGrados(n, s, esc), v, d]);
  }
  if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
    const s = ev.key === "ArrowRight" ? CE.grid : -CE.grid;
    return cambiar(([t, n, v, d]) => (ev.shiftKey ? [t, n, v, Math.max(1, d + s)] : [t + s, n, v, d]));
  }
  if (ctrl && k === "a") { CE.sel = new Set(f.notas.map(claveNota)); pintarEditor(); return true; }
  if (ctrl && k === "d" && sel.length) {
    const a = Math.min(...sel.map((n) => n[0])), b = Math.max(...sel.map((n) => n[0] + n[3]));
    const largo = Math.ceil((b - a) / CE.grid) * CE.grid;
    const nuevas = sel.map(([t, n, v, d]) => [t + largo, n, v, d]);
    guardarNotas(f, f.notas.filter((x) => !nuevas.some((y) => y[0] === x[0] && y[1] === x[1])).concat(nuevas), nuevas);
    return true;
  }
  if (ctrl && k === "c" && sel.length) { CE.copia = sel.map((n) => n.slice()); aviso(`${sel.length} notas copiadas`); return true; }
  if (ctrl && k === "v" && CE.copia) {
    const a0 = Math.min(...CE.copia.map((n) => n[0])), donde = CE.cursor ?? (sel.length ? Math.max(...sel.map((n) => n[0] + n[3])) : 0);
    const nuevas = CE.copia.map(([t, n, v, d]) => [t - a0 + donde, n, v, d]);
    guardarNotas(f, f.notas.concat(nuevas), nuevas);
    return true;
  }
  if (ctrl) return false;
  if (k === "q") return cambiar(([t, n, v, d]) => [Math.round(t / CE.grid) * CE.grid, n, v, d]);
  if (k === "b") { CE.modo = CE.modo === "lapiz" ? "sel" : "lapiz"; pintarEditor(); return true; }
  if (k === "r" && ev.shiftKey) { alReves(f); return true; }
  if (k === "r") { dado(f); return true; }
  if (ev.key === ",") { rotar(f, -1); return true; }
  if (ev.key === ".") { rotar(f, 1); return true; }
  if (k === "f") { llenarCon(f); return true; }
  if (k === "i") { invertir(f); return true; }
  if (k === "m") { CE.mono = !CE.mono; guardarCE2(); pintarEditor(); aviso(CE.mono ? "Mono: una nota por paso, sin pisarse" : "Poly: acordes y notas encimadas"); return true; }
  if (ev.key === "Escape") { if (CE.sel.size || CE.rango) { CE.sel.clear(); CE.rango = null; pintarEditor(); } else if (CE.modo !== "sel") { CE.modo = "sel"; pintarEditor(); } return true; }
  return false;
}

// Pinceles: qué hacen con los pasos que tocaste (cols: Map paso -> {n, y}).
async function aplicarPincel2(f, modo, cols) {
  const g = CE.grid, L = f.nb * TPC, esc = escalaClip(f);
  const en = (n) => cols.has(Math.floor(n[0] / g));
  const pasos = [...cols.keys()].sort((a, b) => a - b);
  if (!pasos.length) return;
  if (modo === "dibujar") {
    const nuevas = pasos.map((c) => [c * g, aEscala(cols.get(c).n, esc), 100, g]).filter((x) => x[0] < L);
    return guardarNotas(f, f.notas.filter((n) => !en(n)).concat(nuevas), nuevas);
  }
  if (modo === "borrar") return guardarNotas(f, f.notas.filter((n) => !en(n)), []);
  if (modo === "vel") return guardarNotas(f, f.notas.map((n) => (en(n) ? [n[0], n[1], Math.max(1, Math.round(cols.get(Math.floor(n[0] / g)).v)), n[3]] : n)), []);
  if (modo === "ralear") {
    const nivel = (n) => { const p = Math.floor(n[0] / 6); return p % 4 === 0 ? (p % 8 === 0 ? 4 : 3) : p % 2 === 0 ? 2 : 1; };
    const zona = f.notas.filter(en);
    if (!zona.length) return;
    const min = Math.min(...zona.map(nivel));
    const fuera = zona.filter((n) => nivel(n) === min);
    guardarNotas(f, f.notas.filter((n) => !fuera.includes(n)), []);
    return aviso(`Saqué ${fuera.length} nota${fuera.length === 1 ? "" : "s"} débil${fuera.length === 1 ? "" : "es"}`);
  }
  if (modo === "largos") {
    const opciones = [Math.max(1, Math.round(g / 2)), g, g, 2 * g, 3 * g, 4 * g, 6 * g];
    const orden = f.notas.slice().sort((a, b) => a[0] - b[0]);
    const res = orden.map((n, i) => {
      if (!en(n)) return n;
      const sig = (orden.slice(i + 1).find((x) => x[0] > n[0]) || [L])[0];
      let d = opciones[Math.floor(Math.random() * opciones.length)];
      if (CE.mono) d = Math.min(d, sig - n[0]);
      return [n[0], n[1], n[2], Math.max(1, d)];
    });
    return guardarNotas(f, res, []);
  }
  if (modo === "mutar") {
    const a = pasos[0] * g, b = (pasos[pasos.length - 1] + 1) * g;
    const ctx = (f.clip || {}).contexto || bloqueEn(f.o.a) || {};
    try {
      const r = await api("/api/estudio/pincel", {notas: f.notas, compases: f.nb, tipo: "mutar", zona: [a, b], seed: Math.random().toString(36).slice(2, 7),
        opciones: VAR, tonica: ctx.tonica, escala: ctx.escala});
      guardarNotas(fraseActual(), r.notas, []);
    } catch (e) { aviso(e.message, true); }
  }
}

// ---- El piano roll ----
function rollClip(f) {
  const L = f.nb * TPC;
  const caja = el("div", {className: "ce-roll"});
  const cv = el("canvas", {className: "ce-lienzo ce-h-" + CE.modo, tabIndex: 0});
  const cabezal = el("div", {className: "ce-cabezal", hidden: true});
  const vel = el("canvas", {className: "ce-vel", height: 54, title: "Velocidad: arrastra dibujando (si hay notas elegidas, solo a esas)"});
  caja.append(franjaTarjetas(f, 46), el("div", {className: "ce-lienzo-caja"}, [cv, cabezal]), vel);
  caja.addEventListener("pointerenter", () => { CE.activo = true; });
  const esc = escalaClip(f);
  const ef = efectivas(f), quedan = new Set(ef.map(claveNota));
  const mods = (f.clip || {}).mods || [];
  const conDens = mods.some((m) => m.on !== false && m.tipo === "densidad");
  const transp = mods.some((m) => m.on !== false && m.tipo === "transponer");
  const alturas = f.notas.map((n) => n[1]);
  const medio = alturas.length ? Math.round((Math.min(...alturas) + Math.max(...alturas)) / 2) : 60;
  const todas = [];
  for (let n = 127; n >= 0; n--) if (!CE.fold || esc.includes(n)) todas.push(n);
  const filas = Math.max(12, CE.filas);
  if (CE.top == null || !todas.includes(CE.top)) {
    const i = todas.findIndex((n) => n <= medio);
    CE.top = todas[Math.max(0, Math.min(todas.length - filas, i - Math.floor(filas / 2)))];
  }
  const i0 = todas.indexOf(CE.top), visibles = todas.slice(i0, i0 + filas);
  const fila = (n) => visibles.indexOf(n);
  const TECL = 46, REG = 18, FH = 14;
  const negra = (n) => [1, 3, 6, 8, 10].includes(n % 12);
  const dibujar = (extra) => {
    const w = cv.clientWidth || 900, h = REG + filas * FH;
    cv.width = w; cv.height = h; cv.style.height = h + "px";
    const g = cv.getContext("2d"), anchoN = w - TECL;
    const X = (t) => TECL + t / L * anchoN;
    g.fillStyle = "#0d0b17"; g.fillRect(0, 0, w, h);
    visibles.forEach((n, k) => {
      const y = REG + k * FH;
      g.fillStyle = !esc.includes(n) ? "#09080f" : (n % 12 === (esc[0] || 0) % 12 ? "#1a1730" : "#121022");
      g.fillRect(TECL, y, anchoN, FH);
      g.fillStyle = negra(n) ? "#222" : "#ddd";
      g.fillRect(0, y, TECL - 2, FH - 1);
      if (n % 12 === 0 || esc[0] % 12 === n % 12) { g.fillStyle = negra(n) ? "#bbb" : "#333"; g.font = "9px sans-serif"; g.fillText(`${E.notasNombres[n % 12] || ""}${Math.floor(n / 12) - 1}`, 3, y + 10); }
    });
    for (let t = 0; t <= L; t += CE.grid) {
      g.fillStyle = t % TPC === 0 ? "#4a4468" : t % 24 === 0 ? "#2c2944" : "#1b1930";
      g.fillRect(X(t), REG, 1, h - REG);
    }
    g.fillStyle = "#16142a"; g.fillRect(TECL, 0, anchoN, REG);
    if (CE.rango) { g.fillStyle = "#b9a6ff33"; g.fillRect(X(CE.rango[0]), 0, X(CE.rango[1]) - X(CE.rango[0]), h); }
    g.fillStyle = "#a9a3c2"; g.font = "10px sans-serif";
    for (let k = 0; k < f.nb; k++) g.fillText(String(k + 1), X(k * TPC) + 3, 12);
    if (extra && extra.cols) {   // lo que va tocando el pincel
      g.fillStyle = CE.modo === "borrar" ? "#e58fb833" : "#f0a46b2a";
      for (const c of extra.cols.keys()) g.fillRect(X(c * CE.grid), REG, X(CE.grid) - TECL, h - REG);
    }
    // Lleno = lo que suena (con modificadores y tarjetas); contorno = tu nota cuando algo la cambió o sacó.
    const efK = new Set(ef.map((n) => `${n[0]}:${n[1]}:${n[3]}`));
    for (const n of f.notas) {
      const k = fila(n[1]);
      if (k < 0 || efK.has(`${n[0]}:${n[1]}:${n[3]}`)) continue;
      const x = X(n[0]), y = REG + k * FH + 1, ww = Math.max(3, X(n[0] + n[3]) - x - 1);
      g.strokeStyle = CE.sel.has(claveNota(n)) ? "#f0a46b" : "#6a6390"; g.strokeRect(x + 0.5, y + 0.5, ww - 1, FH - 3);
    }
    const tsel = tarjetaSel(f);
    for (const n of ef) {
      const k = fila(n[1]);
      if (k < 0) continue;
      const x = X(n[0]), y = REG + k * FH + 1, ww = Math.max(3, X(n[0] + n[3]) - x - 1);
      const sel = CE.sel.has(claveNota(n)), deT = tsel && tsel.on !== false && n[0] >= tsel.desde && n[0] < tsel.hasta;
      g.fillStyle = sel ? "#f0a46b" : deT ? `rgba(240,164,107,${0.45 + n[2] / 300})` : `rgba(185,166,255,${0.5 + n[2] / 260})`;
      g.fillRect(x, y, ww, FH - 2);
      g.fillStyle = "#0006"; g.fillRect(x + ww - 2, y, 2, FH - 2);
    }
    if (extra && extra.caja) { const [a, b] = extra.caja; g.strokeStyle = "#f0a46b"; g.setLineDash([4, 3]); g.strokeRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1])); g.setLineDash([]); }
    if (extra && extra.fantasmas) for (const n of extra.fantasmas) {
      const k = fila(n[1]); if (k < 0) continue;
      g.fillStyle = "#f0a46b88"; g.fillRect(X(n[0]), REG + k * FH + 1, Math.max(3, X(n[0] + n[3]) - X(n[0]) - 1), FH - 2);
    }
    const wv = vel.clientWidth || w; vel.width = wv;
    const gv = vel.getContext("2d");
    gv.fillStyle = "#0d0b17"; gv.fillRect(0, 0, wv, 54);
    gv.fillStyle = "#3a3552"; gv.fillRect(0, 0, TECL - 2, 54);
    gv.fillStyle = "#a9a3c2"; gv.font = "9px sans-serif"; gv.fillText("vel", 8, 30);
    for (const n of f.notas) {
      const x = TECL + n[0] / L * (wv - TECL), hh = n[2] / 127 * 48;
      gv.fillStyle = CE.sel.has(claveNota(n)) ? "#f0a46b" : "#b9a6ff";
      gv.fillRect(x, 52 - hh, 3, hh); gv.fillRect(x - 2, 52 - hh, 7, 2);
    }
  };
  requestAnimationFrame(() => dibujar());
  // Cabezal: por dónde va sonando el clip (cuando suena la región o estás escuchando).
  CE.cabezal = () => {
    const e = E.estado;
    if (!cabezal.isConnected) return;
    const r = f.o.region;
    if (!e || !e.activo || !e.corriendo || !r) { cabezal.hidden = true; return; }
    const desde = r.desde * 6, hasta = desde + r.pasos * 6;
    if (e.pos < desde || e.pos >= hasta) { cabezal.hidden = true; return; }
    const t = ((e.pos - desde + (r.recorte || 0) * 6) % L + L) % L;
    const w = cv.clientWidth;
    cabezal.hidden = false;
    cabezal.style.left = (TECL + t / L * (w - TECL)) + "px";
  };
  const pos = (e) => {
    const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    const anchoN = r.width - TECL;
    const t = Math.max(0, Math.min(L - 1, (x - TECL) / anchoN * L));
    const k = Math.max(0, Math.min(filas - 1, Math.floor((y - REG) / FH)));
    return {x, y, t, ts: Math.floor(t / CE.grid) * CE.grid, n: visibles[k], k, regla: y < REG, teclas: x < TECL, anchoN, vy: Math.max(1, Math.min(127, (1 - (y - REG) / (filas * FH)) * 127))};
  };
  const notaEn = (p) => f.notas.slice().reverse().find((n) => n[1] === p.n && p.t >= n[0] && p.t < n[0] + Math.max(n[3], L / p.anchoN * 4));
  cv.addEventListener("wheel", (e) => {
    e.preventDefault();
    const i = todas.indexOf(CE.top) + (e.deltaY > 0 ? 2 : -2);
    CE.top = todas[Math.max(0, Math.min(todas.length - filas, i))]; dibujar();
  }, {passive: false});
  cv.addEventListener("dblclick", (e) => {
    if (CE.modo !== "sel") return;
    const p = pos(e);
    if (p.regla || p.teclas || p.n == null) return;
    const n = notaEn(p);
    if (n) guardarNotas(f, f.notas.filter((x) => x !== n), []);
    else { const nueva = [p.ts, p.n, 100, CE.grid]; guardarNotas(f, f.notas.concat([nueva]), [nueva], true); }
  });
  const arrastre = (mv, up) => {
    const m = (ev) => mv(ev), u = (ev) => { window.removeEventListener("pointermove", m); window.removeEventListener("pointerup", u); up(ev); };
    window.addEventListener("pointermove", m); window.addEventListener("pointerup", u);
  };
  cv.addEventListener("pointerdown", (e) => {
    if (f.propuesta) return aviso("Primero deja (Enter) o cancela (Esc) la opción que estás probando", true);
    e.preventDefault(); cv.focus(); CE.activo = true;
    const p0 = pos(e);
    if (p0.teclas) { if (p0.n != null) oir(f, p0.n, 100); return; }
    if (p0.regla) {   // regla: elegir compases (y sus notas)
      const c0 = Math.floor(p0.t / TPC);
      const fijar = (pp) => { const c1 = Math.floor(pp.t / TPC); CE.rango = [Math.min(c0, c1) * TPC, (Math.max(c0, c1) + 1) * TPC]; CE.sel = new Set(f.notas.filter((n) => enZona(n, CE.rango)).map(claveNota)); dibujar(); };
      fijar(p0);
      arrastre((ev) => fijar(pos(ev)), () => { pintarEditor(); if (EX.tocando) tocarFrase(true); });
      return;
    }
    if (p0.n == null) return;
    if (!["sel", "lapiz"].includes(CE.modo)) {   // pinceles
      const cols = new Map();
      let ultimoN = null, prev = null;
      const marcar = (pp) => {
        const c = Math.floor(pp.t / CE.grid);
        const n = CE.modo === "dibujar" ? aEscala(pp.n, esc) : pp.n;
        // Rellena los pasos entre un evento del mouse y el siguiente (un trazo rápido no deja huecos).
        if (prev && Math.abs(c - prev.c) > 1) {
          const dir = Math.sign(c - prev.c);
          for (let k = prev.c + dir; k !== c; k += dir) {
            const u = (k - prev.c) / (c - prev.c);
            cols.set(k, {n: CE.modo === "dibujar" ? aEscala(Math.round(prev.n + (n - prev.n) * u), esc) : n, v: prev.v + (pp.vy - prev.v) * u});
          }
        }
        prev = {c, n, v: pp.vy};
        cols.set(c, {n, v: pp.vy});
        if (CE.modo === "dibujar" && n !== ultimoN) { ultimoN = n; oir(f, n, 100); }
        const fantasmas = CE.modo === "dibujar" ? [...cols.entries()].map(([k, x]) => [k * CE.grid, x.n, 100, CE.grid]) : null;
        dibujar({cols, fantasmas});
      };
      marcar(p0);
      arrastre((ev) => marcar(pos(ev)), () => aplicarPincel2(f, CE.modo, cols));
      return;
    }
    const nota = notaEn(p0);
    if (CE.modo === "lapiz") {
      if (nota) return guardarNotas(f, f.notas.filter((x) => x !== nota), []);
      const nueva = [p0.ts, p0.n, 100, CE.grid];
      oir(f, p0.n, 100);
      arrastre((ev) => { const pp = pos(ev); nueva[3] = Math.max(CE.grid, Math.ceil((pp.t - nueva[0]) / CE.grid) * CE.grid); dibujar({fantasmas: [nueva]}); },
        () => guardarNotas(f, f.notas.concat([nueva]), [nueva]));
      return;
    }
    if (nota) {
      if (!CE.sel.has(claveNota(nota))) { if (!e.shiftKey) CE.sel.clear(); CE.sel.add(claveNota(nota)); }
      else if (e.shiftKey) { CE.sel.delete(claveNota(nota)); dibujar(); return; }
      dibujar(); oir(f, nota[1], nota[2]);
      const borde = Math.abs(p0.x - (TECL + (nota[0] + nota[3]) / L * p0.anchoN)) < 6;
      const sel = elegidasCE(f), copia = e.altKey;
      let dt = 0, dn = 0, dd = 0, movio = false;
      arrastre((ev) => {
        const pp = pos(ev);
        if (borde) dd = Math.round((pp.t - p0.t) / CE.grid) * CE.grid;
        else {
          dt = Math.round((pp.t - p0.t) / CE.grid) * CE.grid;
          const ndn = (pp.n ?? p0.n) - p0.n;
          if (ndn !== dn) { dn = ndn; oir(f, nota[1] + dn, nota[2]); }
        }
        movio = movio || dt || dn || dd;
        dibujar({fantasmas: sel.map(([t, n, v, d]) => [t + dt, n + dn, v, Math.max(1, d + dd)])});
      }, () => {
        if (!movio) return dibujar();
        const nuevas = sel.map(([t, n, v, d]) => [t + dt, n + dn, v, Math.max(1, d + dd)]);
        const base = copia ? f.notas : f.notas.filter((x) => !CE.sel.has(claveNota(x)));
        guardarNotas(f, base.concat(nuevas), nuevas);
      });
      return;
    }
    CE.cursor = p0.ts;
    const a = [p0.x, p0.y];
    arrastre((ev) => { const pp = pos(ev); dibujar({caja: [a, [pp.x, pp.y]]}); }, (ev) => {
      const pp = pos(ev);
      if (Math.abs(pp.x - p0.x) < 4 && Math.abs(pp.y - p0.y) < 4) { if (!e.shiftKey) CE.sel.clear(); CE.rango = null; dibujar(); return; }
      const t0 = Math.min(p0.t, pp.t), t1 = Math.max(p0.t, pp.t), k0 = Math.min(p0.k, pp.k), k1 = Math.max(p0.k, pp.k);
      if (!e.shiftKey) CE.sel.clear();
      for (const n of f.notas) { const k = fila(n[1]); if (k >= k0 && k <= k1 && n[0] + n[3] > t0 && n[0] < t1) CE.sel.add(claveNota(n)); }
      CE.rango = null; pintarEditor();
    });
  });
  // Carril de velocidad: se dibuja arrastrando (a las elegidas, o a todas las de esos pasos).
  vel.addEventListener("pointerdown", (e) => {
    e.preventDefault(); CE.activo = true;
    const r = vel.getBoundingClientRect(), L2 = r.width - TECL;
    const solo = CE.sel.size ? CE.sel : null;
    const cambios = new Map();
    const marcar = (ev) => {
      const t = (ev.clientX - r.left - TECL) / L2 * L, v = Math.max(1, Math.min(127, Math.round((52 - (ev.clientY - r.top)) / 48 * 127)));
      const c = Math.floor(t / CE.grid);
      for (const n of f.notas) if (Math.floor(n[0] / CE.grid) === c && (!solo || solo.has(claveNota(n)))) { cambios.set(n, v); n[2] = v; }
      dibujar();
    };
    marcar(e);
    const viejos = new Map(f.notas.map((n) => [n, n[2]]));
    arrastre(marcar, () => {
      for (const [n, v] of viejos) n[2] = v;
      guardarNotas(f, f.notas.map((n) => (cambios.has(n) ? [n[0], n[1], cambios.get(n), n[3]] : n)), solo ? f.notas.filter((n) => solo.has(claveNota(n))).map((n) => [n[0], n[1], cambios.get(n) ?? n[2], n[3]]) : []);
    });
  });
  return caja;
}

// ---- Tarjetas: esculpir un pedazo del clip sin tocar sus notas (igual que estudio.aplicar_tarjetas) ----
const cmpNota = (x, y) => x[0] - y[0] || x[1] - y[1] || x[2] - y[2] || x[3] - y[3];
function azar(seed, que, k) {
  let h = 2166136261;
  for (const c of `${seed}|${que}|${k}`) h = Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0;
  return h / 4294967296;
}
const redondo = (x) => Math.floor(x + 0.5);
const signo = (x) => (x > 0) - (x < 0);
function aplicarTarjetas(notas, compases, tarjetas, ctx) {
  let res = notas.map((n) => n.slice());
  if (!tarjetas || !tarjetas.length) return res;
  const total = compases * TPC;
  const esc = ctx && ctx.tonica ? escalaDe(ctx) : [];
  const grado = (n, k) => {
    if (!esc.length) return n + 2 * k;
    let i = 0; esc.forEach((x, j) => { if (Math.abs(x - n) < Math.abs(esc[i] - n)) i = j; });
    return esc[Math.max(0, Math.min(esc.length - 1, i + k))] + (n - esc[i]);
  };
  for (const t of tarjetas) {
    if (t.on === false) continue;
    const a = t.desde, b = Math.min(t.hasta, total);
    if (b <= a) continue;
    const pr = t.params || {}, sd = t.seed, per = (t.periodo ?? 1) * TPC;
    const fuera = res.filter((n) => !(n[0] >= a && n[0] < b));
    let zona = res.filter((n) => n[0] >= a && n[0] < b).sort(cmpNota);
    const orig = zona.map((n) => n.slice());
    const clave = (n) => (per ? (n[0] - a) % per : n[0] - a);
    const fija = (n) => t.tiempos !== false && n[0] % 24 === 0;
    if (pr.notas) {
      zona.forEach((n, i) => {
        const k = clave(n);
        if (fija(n) || azar(sd, "n", k) >= pr.notas) return;
        const paso = (azar(sd, "nd", k) < 0.7 ? 1 : 2) * (azar(sd, "ns", k) < 0.5 ? 1 : -1);
        let nueva = grado(n[1], paso);
        if (i > 0) {
          const antes = signo(orig[i][1] - orig[i - 1][1]);
          if (antes && signo(nueva - zona[i - 1][1]) !== antes) {
            nueva = grado(n[1], -paso);
            if (signo(nueva - zona[i - 1][1]) !== antes) return;
          }
        }
        n[1] = Math.max(0, Math.min(127, nueva));
      });
    }
    if (pr.octava) {
      const lo = orig.length ? Math.min(...orig.map((x) => x[1])) : 0, hi = orig.length ? Math.max(...orig.map((x) => x[1])) : 127;
      for (const n of zona) {
        const k = clave(n);
        if (fija(n) || azar(sd, "o", k) >= pr.octava * 0.5) continue;
        n[1] = (n[1] - lo) < (hi - n[1]) || n[1] - 12 < 0 ? n[1] + 12 : n[1] - 12;
        n[1] = Math.max(0, Math.min(127, n[1]));
      }
    }
    if (pr.ritmo) {
      const ocupado = new Set(zona.map((n) => n[0]));
      for (const n of zona) {
        const k = clave(n);
        if (fija(n) || azar(sd, "r", k) >= pr.ritmo * 0.6) continue;
        const nuevo = n[0] + (azar(sd, "rd", k) < 0.5 ? 6 : -6);
        if (nuevo >= a && nuevo < b && !ocupado.has(nuevo)) { ocupado.delete(n[0]); ocupado.add(nuevo); n[0] = nuevo; }
      }
      zona.sort(cmpNota);
    }
    if (pr.largos) {
      const largos = [3, 6, 6, 12, 18, 24, 36];
      zona.forEach((n, i) => {
        const k = clave(n);
        if (azar(sd, "l", k) >= pr.largos) return;
        const sig = (zona.slice(i + 1).find((x) => x[0] > n[0]) || [b])[0];
        n[3] = Math.max(1, Math.min(largos[Math.floor(azar(sd, "lc", k) * largos.length)], sig - n[0]));
      });
    }
    if (pr.densidad && zona.length) {
      const orden = zona.map((_, i) => i).sort((i, j) => (fuerzaNota(zona[j]) - fuerzaNota(zona[i])) || (zona[i][0] - zona[j][0]) || (zona[i][1] - zona[j][1]));
      const rango = new Map(orden.map((i, j) => [i, (j + 0.5) / zona.length]));
      zona = zona.filter((n, i) => rango.get(i) <= valorCurva(pr.densidad, (n[0] - a) / (b - a)) + 1e-9);
    }
    if (pr.velocidad) for (const n of zona) n[2] = Math.max(1, Math.min(127, redondo(n[2] * valorCurva(pr.velocidad, (n[0] - a) / (b - a)) / 0.8)));
    if (pr.transponer) for (const n of zona) n[1] = Math.max(0, Math.min(127, grado(n[1], pr.transponer)));
    if (pr.rotar) { const L = b - a; for (const n of zona) n[0] = a + (((n[0] - a + pr.rotar * 6) % L) + L) % L; }
    if (pr.reves) for (const n of zona) n[0] = Math.max(a, Math.min(b - 1, a + b - n[0] - Math.min(n[3], 6)));
    res = fuera.concat(zona).sort(cmpNota);
  }
  return res.sort(cmpNota);
}

const PARAMS_T = [
  ["notas", "Notas", "vecinas en la escala, mismo contorno", 0.3], ["ritmo", "Ritmo", "corre algunas notas un paso", 0.2],
  ["octava", "Octava", "algunas saltan de octava", 0.3], ["largos", "Largos", "mezcla cortas y largas", 0.5],
  ["densidad", "Densidad", "saca las débiles según la curva", null], ["velocidad", "Velocidad", "fuerza según la curva", null],
  ["transponer", "Transponer", "grados de la escala", 1], ["rotar", "Rotar", "corre el ritmo con vuelta", 1], ["reves", "Al revés", "la zona al revés", true]];
const hexSeed = (n) => (n >>> 0).toString(16).toUpperCase().padStart(4, "0");
const tarjetaSel = (f) => ((f.clip || {}).tarjetas || []).find((t) => t.id === CE.tarj) || null;

function cambiarTarjetas(f, fn, sonar) {
  if (P) { terminarPropuesta(); f = fraseActual(); if (!f) return; }
  const c = clipPropio(f);
  if (!c) return;
  cambio(() => { c.tarjetas = c.tarjetas || []; fn(c.tarjetas); if (!c.tarjetas.length) delete c.tarjetas; });
  if (EX.tocando || sonar) tocarFrase(true);
  pintarEditor();
}
function nuevaTarjeta(f) {
  if (!f) return;
  const L = f.nb * TPC, sel = elegidasCE(f);
  let a = 0, b = L;
  if (CE.rango) [a, b] = CE.rango;
  else if (sel.length) { a = Math.floor(Math.min(...sel.map((n) => n[0])) / 24) * 24; b = Math.min(L, Math.ceil((Math.max(...sel.map((n) => n[0])) + 1) / 24) * 24); }
  const n = ((f.clip || {}).tarjetas || []).length + 1;
  const t = {id: id("t"), nombre: `Tarjeta ${n}`, desde: a, hasta: b, on: true, seed: Math.floor(Math.random() * 65536), periodo: 1, tiempos: true, params: {notas: 0.3, ritmo: 0.2}};
  CE.tarj = t.id; CE.sel.clear(); CE.rango = null;
  cambiarTarjetas(f, (ts) => ts.push(t), true);
  aviso("Tarjeta nueva · ← → cambia la seed y suena al tiro");
}
function seedTarjeta(f, k) {
  const t = tarjetaSel(f);
  if (!t) return;
  const s = k === "dado" ? Math.floor(Math.random() * 65536) : (t.seed + k + 65536) % 65536;
  cambiarTarjetas(f, (ts) => { ts.find((x) => x.id === t.id).seed = s; }, true);
}
function copiarTarjeta(f) { const t = tarjetaSel(f); if (t) { CE.copiaT = JSON.parse(JSON.stringify(t)); aviso(`«${t.nombre}» copiada`); } }
function pegarTarjeta(f, otraSeed) {
  if (!CE.copiaT) return aviso("Primero copia una tarjeta", true);
  const L = f.nb * TPC, largo = CE.copiaT.hasta - CE.copiaT.desde;
  let a = CE.rango ? CE.rango[0] : CE.copiaT.hasta;
  if (a + largo > L) a = Math.max(0, L - largo);
  const t = Object.assign(JSON.parse(JSON.stringify(CE.copiaT)), {id: id("t"), desde: a, hasta: Math.min(L, a + largo)});
  if (otraSeed) t.seed = Math.floor(Math.random() * 65536);
  CE.tarj = t.id;
  cambiarTarjetas(f, (ts) => ts.push(t), true);
}
function fijarTarjeta(f) {
  const t = tarjetaSel(f), c = clipPropio(f);
  if (!t || !c) return;
  cambio(() => { c.notas = aplicarTarjetas(c.notas, c.compases, [t], c.contexto).filter((n) => n[0] < c.compases * TPC); c.tarjetas = c.tarjetas.filter((x) => x.id !== t.id); if (!c.tarjetas.length) delete c.tarjetas; });
  CE.tarj = null; pintarEditor(); aviso(`«${t.nombre}» quedó en las notas (Ctrl+Z vuelve)`);
}

// La franja de tarjetas sobre el roll: clic elige, arrastrar la mueve, los bordes cambian su zona.
function franjaTarjetas(f, TECL) {
  const ts = (f.clip || {}).tarjetas || [], L = f.nb * TPC;
  const filas = [];
  const fila = ts.map((t) => { let k = 0; while ((filas[k] || []).some(([a, b]) => t.desde < b && a < t.hasta)) k++; (filas[k] = filas[k] || []).push([t.desde, t.hasta]); return k; });
  const alto = Math.max(1, filas.length) * 26 + 4;
  const caja = el("div", {className: "ce-tarjetas", style: {height: alto + "px", marginLeft: TECL + "px"}});
  if (!ts.length) caja.append(el("span", {className: "ce-tarjetas-vacio", textContent: "Tarjetas: elige compases o notas y aprieta V (o «+ Tarjeta»)"}));
  ts.forEach((t, i) => {
    const resumen = PARAMS_T.filter(([k]) => t.params[k] !== undefined).map(([, n]) => n).join(" · ") || "sin parámetros";
    const d = el("div", {className: "ce-tarjeta" + (t.id === CE.tarj ? " sel" : "") + (t.on === false ? " off" : ""),
      style: {left: `${t.desde / L * 100}%`, width: `calc(${(t.hasta - t.desde) / L * 100}% - 3px)`, top: `${fila[i] * 26 + 2}px`, background: COLOR_TARJ[i % COLOR_TARJ.length]},
      title: `${t.nombre} · ${resumen} · seed ${hexSeed(t.seed)}`},
      [el("div", {className: "ce-tb izq"}), el("b", {textContent: t.nombre}), el("span", {textContent: resumen}), el("i", {textContent: hexSeed(t.seed)}), el("div", {className: "ce-tb der"})]);
    d.addEventListener("pointerdown", (ev) => {
      ev.preventDefault(); ev.stopPropagation(); CE.activo = true;
      const r = caja.getBoundingClientRect(), x0 = ev.clientX, a0 = t.desde, b0 = t.hasta;
      const modo = ev.target.classList.contains("izq") ? "izq" : ev.target.classList.contains("der") ? "der" : "mover";
      let movio = false, na = a0, nb = b0;
      const mv = (e) => {
        const dt = Math.round((e.clientX - x0) / r.width * L / 24) * 24;
        if (!movio && Math.abs(e.clientX - x0) < 4) return;
        movio = true;
        if (modo === "izq") na = Math.max(0, Math.min(b0 - 24, a0 + dt));
        else if (modo === "der") nb = Math.max(a0 + 24, Math.min(L, b0 + dt));
        else { na = Math.max(0, Math.min(L - (b0 - a0), a0 + dt)); nb = na + (b0 - a0); }
        d.style.left = `${na / L * 100}%`; d.style.width = `calc(${(nb - na) / L * 100}% - 3px)`;
      };
      const up = () => {
        window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up);
        CE.tarj = t.id; CE.sel.clear();
        if (!movio) return pintarEditor();
        cambiarTarjetas(f, (xs) => { const x = xs.find((y) => y.id === t.id); x.desde = na; x.hasta = nb; });
      };
      window.addEventListener("pointermove", mv); window.addEventListener("pointerup", up);
    });
    caja.append(d);
  });
  return caja;
}
const COLOR_TARJ = ["#8fd3c8", "#f0a46b", "#e58fb8", "#b9a6ff", "#d8d26b", "#7fb2f0"];

function panelTarjeta(f, t) {
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const set = (fn, sonar) => cambiarTarjetas(f, (ts) => fn(ts.find((x) => x.id === t.id)), sonar);
  const caja = el("div", {className: "ce-tpanel"});
  caja.append(el("div", {className: "ce-mod-cab"}, [
    el("button", {type: "button", className: "ce-on", "aria-pressed": t.on !== false ? "true" : "false", title: "Prender o apagar", onclick: () => set((x) => { x.on = x.on === false; }, true)}),
    el("input", {value: t.nombre, "aria-label": "Nombre de la tarjeta", className: "ce-tnombre", onchange: (ev) => set((x) => { x.nombre = ev.target.value.slice(0, 32) || "Tarjeta"; })}),
    boton("×", () => { CE.tarj = null; pintarEditor(); }, {title: "Cerrar (Esc)"})]));
  caja.append(el("small", {className: "es-ayuda", textContent: `Compases ${Math.round(t.desde / TPC * 100) / 100 + 1} – ${Math.round(t.hasta / TPC * 100) / 100} · arrastra la tarjeta o sus bordes arriba del roll`}));
  caja.append(el("div", {className: "ce-seed"}, [
    boton("←", () => seedTarjeta(f, -1), {"aria-label": "Seed anterior"}),
    el("b", {textContent: hexSeed(t.seed)}),
    boton("→", () => seedTarjeta(f, 1), {"aria-label": "Seed siguiente"}),
    boton("Dado (R)", () => seedTarjeta(f, "dado"))]));
  caja.append(el("small", {className: "es-ayuda", textContent: "← → recorre versiones y suenan al tiro; la que dejes queda en la tarjeta."}));
  for (const [k, nombre, ayuda] of PARAMS_T) {
    if (t.params[k] === undefined) continue;
    const v = t.params[k];
    const fila = el("div", {className: "ce-param"}, [el("div", {className: "ce-mod-cab"}, [el("b", {textContent: nombre}), el("small", {className: "es-ayuda", textContent: ayuda}),
      boton("×", () => set((x) => { delete x.params[k]; }, true), {title: "Quitar"})])]);
    if (typeof v === "number" && ["notas", "ritmo", "octava", "largos"].includes(k)) {
      fila.append(el("label", {className: "ce-fila"}, [`${Math.round(v * 100)} %`, el("input", {type: "range", min: 0, max: 100, value: Math.round(v * 100),
        onchange: (ev) => set((x) => { x.params[k] = ev.target.value / 100; }, true)})]));
    } else if (k === "densidad" || k === "velocidad") {
      const m = {curva: v};
      fila.append(el("div", {className: "ce-chips"}, [["sube", "Sube ↗"], ["baja", "Baja ↘"], ["v", "V"], ["lambda", "Λ"]].map(([c, tt]) =>
        boton(tt, () => set((x) => { x.params[k] = CURVAS[c](); }, true)))), editorCurva(m, (curva) => set((x) => { x.params[k] = curva; }, true)));
    } else if (k === "transponer" || k === "rotar") {
      fila.append(el("div", {className: "ce-chips"}, [boton("−", () => set((x) => { x.params[k] -= 1; }, true)), el("span", {textContent: `${v > 0 ? "+" : ""}${v} ${k === "rotar" ? "pasos" : "grados"}`}),
        boton("+", () => set((x) => { x.params[k] += 1; }, true))]));
    }
    caja.append(fila);
  }
  const faltan = PARAMS_T.filter(([k]) => t.params[k] === undefined);
  if (faltan.length) caja.append(el("div", {className: "ce-chips"}, faltan.map(([k, nombre, , def]) => boton(`+ ${nombre}`, () => set((x) => {
    x.params[k] = k === "densidad" ? CURVAS.sube() : k === "velocidad" ? CURVAS.plana(0.8) : def;
  }, true), {className: "ce-mas"}))));
  caja.append(el("label", {className: "ce-fila"}, ["Molde: se repite cada", el("select", {onchange: (ev) => set((x) => { x.periodo = +ev.target.value; }, true)},
    [[1, "1 compás"], [2, "2 compases"], [4, "4 compases"], [0, "nunca (toda la zona distinta)"]].map(([v, tt]) => el("option", {value: v, textContent: tt, selected: (t.periodo ?? 1) === v})))]));
  caja.append(el("label", {className: "ce-fila"}, [el("input", {type: "checkbox", checked: t.tiempos !== false, onchange: (ev) => set((x) => { x.tiempos = ev.target.checked; }, true)}), "no tocar el 1 de cada tiempo"]));
  caja.append(el("div", {className: "ce-chips"}, [
    boton("Copiar (Ctrl+C)", () => copiarTarjeta(f)), boton("Pegar", () => pegarTarjeta(f), {title: "Pega la copiada en los compases elegidos, o justo después"}),
    boton("Pegar con otra seed", () => pegarTarjeta(f, true)),
    boton("Fijar en las notas", () => fijarTarjeta(f)),
    boton("Borrar (Supr)", () => { cambiarTarjetas(f, (ts) => ts.splice(ts.findIndex((x) => x.id === t.id), 1)); CE.tarj = null; pintarEditor(); }, {className: "ce-borrar"})]));
  return caja;
}

// ---- Panel: modificadores, generar y mutar ----
function editorCurva(m, alCambiar) {
  const cv = el("canvas", {className: "ce-curva", width: 240, height: 56, title: "Arrastra para dibujar la curva"});
  const pintarC = () => {
    const g = cv.getContext("2d"), w = cv.width, h = cv.height;
    g.fillStyle = "#0d0b17"; g.fillRect(0, 0, w, h);
    g.strokeStyle = "#b9a6ff"; g.lineWidth = 2; g.beginPath();
    for (let x = 0; x <= w; x += 2) { const y = h - 3 - valorCurva(m.curva, x / w) * (h - 6); x ? g.lineTo(x, y) : g.moveTo(x, y); }
    g.stroke();
  };
  requestAnimationFrame(pintarC);
  cv.addEventListener("pointerdown", (e) => {
    e.preventDefault(); cv.setPointerCapture(e.pointerId);
    const r = cv.getBoundingClientRect(), puntos = new Map();
    const marca = (ev) => {
      const x = Math.max(0, Math.min(1, (ev.clientX - r.left) / r.width)), y = Math.max(0, Math.min(1, 1 - (ev.clientY - r.top) / r.height));
      puntos.set(Math.round(x * 16) / 16, y);
      const viejos = m.curva.filter(([px]) => !puntos.has(Math.round(px * 16) / 16) && !(px > Math.min(...puntos.keys()) && px < Math.max(...puntos.keys())));
      m.curva = viejos.concat([...puntos.entries()]).sort((a, b) => a[0] - b[0]);
      pintarC();
    };
    marca(e);
    const up = () => { cv.removeEventListener("pointermove", marca); cv.removeEventListener("pointerup", up); alCambiar(m.curva); };
    cv.addEventListener("pointermove", marca); cv.addEventListener("pointerup", up);
  });
  return cv;
}

function panelMods(f) {
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const mods = (f.clip || {}).mods || [];
  const caja = el("div", {className: "ce-mods"});
  const nombres = {densidad: "Densidad", velocidad: "Velocidad", largo: "Largo de nota", transponer: "Transponer"};
  mods.forEach((m, i) => {
    const set = (fn) => cambiarMods(f, (ms) => fn(ms[i]));
    const fila = el("div", {className: "ce-mod" + (m.on === false ? " off" : "")}, [
      el("div", {className: "ce-mod-cab"}, [
        el("button", {type: "button", className: "ce-on", "aria-pressed": m.on !== false ? "true" : "false", title: "Prender o apagar (no borra nada)",
          onclick: () => set((x) => { x.on = x.on === false; })}),
        el("b", {textContent: nombres[m.tipo]}),
        boton("×", () => cambiarMods(f, (ms) => ms.splice(i, 1)), {title: "Quitar el modificador (las notas quedan como eran)"})])]);
    if (m.tipo === "densidad" || m.tipo === "velocidad") {
      const plano = m.curva.length === 2 && m.curva[0][1] === m.curva[1][1];
      fila.append(el("div", {className: "ce-chips"}, [["plana", "Plana"], ["sube", "Sube ↗"], ["baja", "Baja ↘"], ["v", "V"], ["lambda", "Λ"]].map(([k, t]) =>
        boton(t, () => set((x) => { x.curva = k === "plana" ? CURVAS.plana(valorCurva(x.curva, 0.5)) : CURVAS[k](); })))),
      plano ? el("label", {className: "ce-fila"}, [`${Math.round(m.curva[0][1] * 100)} %`, el("input", {type: "range", min: 0, max: 100, value: Math.round(m.curva[0][1] * 100),
        onchange: (ev) => set((x) => { x.curva = CURVAS.plana(ev.target.value / 100); })})])
        : editorCurva(m, (curva) => set((x) => { x.curva = curva; })),
      el("small", {className: "es-ayuda", textContent: m.tipo === "densidad" ? "Se van primero las notas débiles; el 1 de cada tiempo queda hasta el final." : "La fuerza de las notas a lo largo del clip (80 % = como están)."}));
    } else if (m.tipo === "largo") {
      fila.append(el("label", {className: "ce-fila"}, [m.ligado ? "ligadas" : `×${m.factor.toFixed(2)}`,
        el("input", {type: "range", min: 10, max: 300, value: Math.round(m.factor * 100), disabled: !!m.ligado, onchange: (ev) => set((x) => { x.factor = ev.target.value / 100; })}),
        el("label", {className: "ce-fila"}, [el("input", {type: "checkbox", checked: !!m.ligado, onchange: (ev) => set((x) => { x.ligado = ev.target.checked; })}), "ligadas"])]));
    } else {
      fila.append(el("div", {className: "ce-chips"}, [
        boton("−8va", () => set((x) => { x.semitonos -= 12; })), boton("−st", () => set((x) => { x.semitonos -= 1; })),
        el("span", {textContent: `${m.semitonos > 0 ? "+" : ""}${m.semitonos} st · ${m.grados > 0 ? "+" : ""}${m.grados} gr`}),
        boton("+st", () => set((x) => { x.semitonos += 1; })), boton("+8va", () => set((x) => { x.semitonos += 12; }))]),
      el("div", {className: "ce-chips"}, [boton("−grado", () => set((x) => { x.grados -= 1; })), boton("+grado", () => set((x) => { x.grados += 1; }))]));
    }
    caja.append(fila);
  });
  const nuevo = {densidad: () => ({tipo: "densidad", on: true, curva: CURVAS.sube()}), velocidad: () => ({tipo: "velocidad", on: true, curva: CURVAS.plana(0.8)}),
    largo: () => ({tipo: "largo", on: true, factor: 1, ligado: false}), transponer: () => ({tipo: "transponer", on: true, semitonos: 0, grados: 0})};
  caja.append(el("div", {className: "ce-chips"}, Object.keys(nuevo).filter((k) => !mods.some((m) => m.tipo === k)).map((k) =>
    boton(`+ ${nombres[k]}`, () => cambiarMods(f, (ms) => ms.push(nuevo[k]())))) ));
  if (mods.length) caja.append(boton("Fijar en las notas", () => {
    const ef = efectivas(f);
    const c = clipPropio(f);
    cambio(() => { c.notas = ef.filter((n) => n[0] < c.compases * TPC); delete c.mods; });
    CE.sel.clear(); pintarEditor(); aviso("Modificadores fijados: ahora son notas");
  }, {title: "Aplica los modificadores a las notas y los quita (Ctrl+Z lo deshace)"}));
  return caja;
}

// Mutar: lo elegido (o todo) → 8 opciones que se escuchan en su lugar; Enter deja una.
async function mutarSeleccion() {
  const f = fraseActual();
  if (!f || f.propuesta) return;
  const sel = elegidasCE(f);
  let a = 0, b = f.nb * TPC;
  if (CE.rango) [a, b] = CE.rango;
  else if (sel.length) { a = Math.floor(Math.min(...sel.map((n) => n[0])) / TPC) * TPC; b = Math.ceil(Math.max(...sel.map((n) => n[0] + 1)) / TPC) * TPC; }
  const base = f.notas.filter((n) => n[0] >= a && n[0] < b).map(([t, n, v, d]) => [t - a, n, v, Math.min(d, b - t)]);
  if (!base.length) return aviso("Ahí no hay notas para mutar", true);
  const bq = bloqueEn(f.o.a + a / 6) || {};
  try {
    const r = await api("/api/estudio/mutar", {notas: base, compases: (b - a) / TPC, opciones: VAR, cuantas: 8, tonica: bq.tonica, escala: bq.escala});
    const fuera = f.notas.filter((n) => n[0] < a || n[0] >= b);
    const mods = (f.clip || {}).mods;
    const ops = r.candidatas.map((k, i) => ({nombre: `Mutación ${i + 1}`, seed: k.seed, distancia: k.distancia,
      notas: fuera.concat(k.notas.map(([t, n, v, d]) => [t + a, n, v, d]).filter((x) => x[0] < b)).sort((x, y) => x[0] - y[0])}));
    enClip(f, "variar", ops);
  } catch (e) { aviso(e.message, true); }
}

// --- Piano roll y step sequencer de la app, dentro del Estudio ---
// Son las mismas páginas de la app (/roll y /pasos) en un iframe, en modo Estudio: en vez de guardar en una secuencia,
// mandan su roll (grados, largos, gate, probabilidad, condiciones, adornos…) y aquí se rehace el clip pasándolo por el
// motor (estilo «roll», la seed del clip): lo que suena es lo que haría la secuencia en Yantra. El roll queda en
// clip.gen.ajustes.roll y su estado (arquetipos, favoritas) en clip.roll_estado para volver a abrirlo igual.
let RE = null;

// Un clip que no viene de un roll (generado o dibujado): sus notas pasadas a grados de la escala del tramo, una por paso
// (las fusas y lo que cae entre pasos se redondea; los cromatismos se van a la nota de la escala más cercana).
function rollDeNotas(clip, bq) {
  const notas = (clip.notas || []).slice().sort((a, b) => a[0] - b[0] || b[1] - a[1]);
  if (!notas.length) return "";
  const esc = bq && E.escalas[bq.escala] && E.escalas[bq.escala].length === 7 ? E.escalas[bq.escala] : (E.escalas.frigio || [0, 1, 3, 5, 7, 8, 10]);
  const t = Math.max(0, E.notasNombres.indexOf(bq ? bq.tonica : "F"));
  const grave = Math.min(...notas.map((n) => n[1]));
  const raiz0 = grave - ((((grave - t) % 12) + 12) % 12);   // la tónica de la octava de la nota más grave
  const L = Math.max(1, Math.min(64, (clip.compases || 1) * 16));
  const ocupado = new Set(), out = [];
  for (const [tick, nota, vel, dur] of notas) {
    const p = Math.round(tick / 6);
    if (p >= L || ocupado.has(p)) continue;
    ocupado.add(p);
    const rel = nota - raiz0, oct = Math.floor(rel / 12), r = rel - oct * 12;
    let idx = 0;
    esc.forEach((x, j) => { if (Math.abs(x - r) < Math.abs(esc[idx] - r)) idx = j; });
    const n = {p, g: oct * 7 + idx, l: Math.max(1, Math.min(L - p, Math.round(dur / 6)))};
    const v = Math.round((vel || 96) / 0.96);   // el motor toca v=100 del roll como 96
    if (v !== 100) n.v = v;
    out.push(n);
  }
  return JSON.stringify({largo: L, notas: out, rot: 0, vel: "x1"});
}

function abrirRollEstudio(f, pagina) {
  if (!f || RE) return;
  tocarFrase(false);
  const marco = el("iframe", {src: `/${pagina}?estudio=1`, title: pagina === "roll" ? "Piano roll" : "Step sequencer", style: "flex:1;width:100%;border:0;background:#0B0A14"});
  const cerrar = el("button", {type: "button", className: "es-primario", textContent: "Listo · volver al Estudio", onclick: () => cerrarRollEstudio()});
  const ov = el("div", {id: "re-overlay", style: "position:fixed;inset:0;z-index:2000;display:flex;flex-direction:column;background:#0B0A14"}, [
    el("div", {style: "display:flex;gap:12px;align-items:center;padding:8px 12px;border-bottom:1px solid #25223A"}, [
      el("b", {textContent: `${pagina === "roll" ? "Piano roll" : "Step sequencer"} · ${f.clip.nombre || "clip"}`}),
      el("span", {className: "es-ayuda", textContent: "Lo que cambies se rehace en el clip con el motor de Yantra (Ctrl+Z en el Estudio lo deshace)"}), cerrar])]);
  ov.append(marco);
  document.body.append(ov);
  RE = {rid: f.rid, ov, marco, pagina, pend: null, ocupado: false, timer: null};
}

async function cerrarRollEstudio() {
  if (!RE) return;
  const r = RE;
  try { r.marco.contentWindow.postMessage({tipo: "yantra-roll-guardar-ya"}, location.origin); } catch (e) {}
  await new Promise((ok) => setTimeout(ok, 250));
  clearTimeout(r.timer);
  for (let i = 0; i < 100 && (r.ocupado || r.pend); i++) {
    if (r.pend && !r.ocupado) await aplicarRoll(); else await new Promise((ok) => setTimeout(ok, 100));
  }
  r.ov.remove();
  RE = null;
  pintar();
}

async function aplicarRoll() {
  const r0 = RE;
  if (!r0 || r0.ocupado || !r0.pend) return;
  const d = r0.pend;
  r0.pend = null; r0.ocupado = true;
  const decir = (texto, mal) => { try { r0.marco.contentWindow.postMessage({tipo: "yantra-roll-aviso", texto, mal}, location.origin); } catch (e) {} };
  try {
    const reg = E.arreglo.regiones.find((x) => x.id === r0.rid);
    const clip = reg && E.arreglo.clips[reg.clip];
    if (!clip) throw new Error("Ese clip ya no existe");
    const aj0 = (clip.gen && clip.gen.ajustes) || {};
    const hex4 = () => Math.floor(Math.random() * 65536).toString(16).toUpperCase().padStart(4, "0");
    const seed = aj0.seed || `${hex4()}-${hex4()}`;
    const bq = bloqueEn(reg.desde);
    const res = await api("/api/estudio/generar", {motor: (clip.gen && clip.gen.motor) || motorDe(reg.pista), compases: clip.compases,
      ajustes: {estilo: "roll", roll: d.roll, recorrido: d.recorrido || "adelante"}, seeds: [seed], armonia: bq,
      desde_bloque: Math.floor(reg.desde / 16) - ((bq || {}).desde || 0)});
    const k = res.candidatas[0] && res.candidatas[0].clip;
    if (!k) throw new Error("El motor no devolvió el clip");
    ponerFrase({nb: clip.compases, cid: reg.clip, rid: reg.id}, k.notas, {gen: k.gen, contexto: k.contexto, roll_estado: d.roll_estado});
    decir(`Hecho en el clip · ${k.notas.length} notas`);
  } catch (e) {
    decir(e.message, true);
  }
  r0.ocupado = false;
  if (r0.pend && RE === r0) { clearTimeout(r0.timer); r0.timer = setTimeout(aplicarRoll, 300); }
}

window.addEventListener("message", (e) => {
  if (e.origin !== location.origin || !RE || e.source !== RE.marco.contentWindow) return;
  const d = e.data || {};
  if (d.tipo === "yantra-roll-listo") {
    const reg = E.arreglo.regiones.find((x) => x.id === RE.rid);
    const clip = reg && E.arreglo.clips[reg.clip];
    if (!clip) return;
    const bq = bloqueEn(reg.desde);
    const aj = (clip.gen && clip.gen.ajustes) || {};
    const esRoll = aj.estilo === "roll" && aj.roll;
    RE.marco.contentWindow.postMessage({tipo: "yantra-roll-datos", nombre: clip.nombre || "clip", tonica: bq ? bq.tonica : "F", escala: bq ? bq.escala : "frigio",
      roll: esRoll ? aj.roll : rollDeNotas(clip, bq), roll_estado: esRoll ? (clip.roll_estado || "") : "", recorrido: esRoll ? (aj.recorrido || "adelante") : "adelante"}, location.origin);
  } else if (d.tipo === "yantra-roll-cambio" && typeof d.roll === "string") {
    RE.pend = d;
    clearTimeout(RE.timer);
    RE.timer = setTimeout(aplicarRoll, 600);
  }
});
document.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && RE) { ev.preventDefault(); cerrarRollEstudio(); } }, true);

function pintarClip(cuerpo) {
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const f = fraseActual();
  const gen = el("div", {className: "ex-gen"});
  pintarGenerar(gen, objetivo());
  const lado = el("aside", {className: "ex-lado"});
  if (!f) {
    cuerpo.append(el("div", {className: "ex"}, [
      el("div", {className: "ex-main"}, [el("p", {className: "es-ayuda", textContent: "Haz clic en una pista y aprieta G: llena la escena con una secuencia (← → para oír opciones, Enter para dejarla). O Ctrl+Shift+M para un clip vacío y dibujar. Doble clic en una región abre su clip."})]),
      el("aside", {className: "ex-lado"}, [el("div", {className: "ex-tit", textContent: "Generar (G)"}), gen])]));
    return;
  }
  const main = el("div", {className: "ex-main"});
  const sel = elegidasCE(f);
  main.append(el("div", {className: "ex-cab"}, [
    el("b", {textContent: `${f.p.nombre}`}), el("span", {className: "es-ayuda", textContent: `${f.nb} compases · ${f.notas.length} notas${sel.length ? ` · ${sel.length} elegidas` : ""}`}),
    el("span", {className: "ex-largo"}, ["Rejilla", ...[[12, "1/8"], [6, "1/16"], [3, "1/32"]].map(([v, t]) => boton(t, () => { CE.grid = v; guardarCE(); pintarEditor(); }, {"aria-pressed": CE.grid === v ? "true" : "false"}))]),
    boton("Solo la escala", () => { CE.fold = !CE.fold; CE.top = null; guardarCE(); pintarEditor(); }, {"aria-pressed": CE.fold ? "true" : "false", title: "Fold: solo las notas de la escala"}),
    esPadF(f) ? el("span", {className: "es-ayuda", textContent: "Pad: acordes (poly)"}) : boton(CE.mono ? "Mono (M)" : "Poly (M)", () => { CE.mono = !CE.mono; guardarCE2(); pintarEditor(); }, {"aria-pressed": CE.mono ? "true" : "false", title: "Mono: una nota por paso y ninguna pisa a la siguiente (como un riff)"}),
    el("span", {className: "ex-largo", title: "Cuántos compases dura el clip (la región en la pista no se mueve; si es más larga, el clip se repite)"}, ["Largo del clip", ...[1, 2, 4, 8, 16].map((n) => boton(String(n), () => largoFrase(n), {"aria-pressed": f.nb === n ? "true" : "false"}))]),
    el("button", {type: "button", className: EX.tocando ? "es-primario" : "", textContent: EX.tocando ? "■ Parar" : "▶ Escuchar", onclick: () => tocarFrase(!EX.tocando)})]));
  main.append(el("div", {className: "ce-herr"}, [
    ...HERR.map(([k, t, tecla]) => boton(t, () => { CE.modo = k; pintarEditor(); }, {"aria-pressed": CE.modo === k ? "true" : "false", title: `${AYUDA_HERR[k]} (tecla ${tecla})`})),
    el("span", {className: "ce-sep"}),
    boton("🎲 Otra (R)", () => dado(fraseActual()), {title: "Otra versión de lo elegido (o de los compases elegidos, o de todo), al tiro. Ctrl+Z vuelve"}),
    boton("⟲ (,)", () => rotar(fraseActual(), -1), {title: "Rotar el ritmo un paso a la izquierda (lo que sale entra por el otro lado)"}),
    boton("⟳ (.)", () => rotar(fraseActual(), 1), {title: "Rotar el ritmo un paso a la derecha"}),
    boton("Llenar con esto (F)", () => llenarCon(fraseActual()), {title: "Repite lo elegido hasta el final del clip"}),
    boton("Al revés (⇧R)", () => alReves(fraseActual())),
    boton("Invertir (I)", () => invertir(fraseActual()), {title: "Da vuelta la melodía (lo agudo queda grave), en la escala"}),
    ...(esPadF(f) ? [] : [el("span", {className: "ce-sep"}),
      el("select", {"aria-label": "Tipo de giro", title: GIROS[GIRO.tipo][2], onchange: (ev) => { GIRO.tipo = ev.target.value; pintarEditor(); }},
        Object.entries(GIROS).map(([k, [n]]) => el("option", {value: k, textContent: n, selected: GIRO.tipo === k}))),
      boton("↪ Giro para la parte siguiente", () => giroClip(fraseActual()), {title: "Crea una versión transformada de este clip (de su misma familia) y la pone en la parte siguiente, si esa pista está libre ahí"}),el("span", {className: "ce-sep"}),
      boton("🎹 Piano roll", () => abrirRollEstudio(fraseActual(), "roll"), {title: "El piano roll de la app para este clip: arquetipos, macros, candidatas, pinceles, probabilidad, condiciones y adornos. Rehace el clip con el motor"}),
      boton("▦ Step sequencer", () => abrirRollEstudio(fraseActual(), "pasos"), {title: "El step sequencer de la app para este clip: pasos, grados, largos, slides, probabilidad, filtro por paso"})])]));
  if (esPadF(f)) main.append(el("div", {className: "pad-cab"}, [el("b", {textContent: "Acordes"}),
    el("span", {className: "es-ayuda", textContent: "cambia un acorde y cambia el pad; si el bloque es «El pad guía», el tema entero lo sigue"})]), filaAcordesPad(f));
  main.append(rollClip(f));
  main.append(el("p", {className: "es-ayuda", textContent: `${AYUDA_HERR[CE.modo]} · ↑↓ un grado de la escala (Shift octava, Alt semitono) · ←→ un paso (Shift alarga) · Ctrl+D duplica · Q cuantiza · Supr borra · rueda: subir/bajar · sin nada elegido, las acciones van a todo el clip`}));
  // Panel derecho
  const tit = (t, sub) => el("div", {className: "ex-tit"}, [t, sub ? el("small", {textContent: ` · ${sub}`}) : null]);
  const ts = tarjetaSel(f);
  const sobre = CE.rango ? `compases ${CE.rango[0] / TPC + 1}-${CE.rango[1] / TPC}` : sel.length ? `${sel.length} notas elegidas` : "todo el clip";
  if (ts) {
    lado.append(tit("Tarjeta", "tus notas no cambian"), panelTarjeta(f, ts));
  } else {
    const lista = (f.clip || {}).tarjetas || [];
    lado.append(tit("Tarjetas", "esculpir sin tocar las notas"));
    lado.append(el("button", {type: "button", className: "es-primario", textContent: `+ Tarjeta sobre ${sobre} (V)`, onclick: () => nuevaTarjeta(f)}));
    if (lista.length) lado.append(el("div", {className: "ce-tlista"}, lista.map((t, i) => boton(`${t.on === false ? "○" : "●"} ${t.nombre} · ${hexSeed(t.seed)}`,
      () => { CE.tarj = t.id; CE.sel.clear(); pintarEditor(); }, {style: {borderLeft: `4px solid ${COLOR_TARJ[i % COLOR_TARJ.length]}`}}))));
    if (CE.copiaT) lado.append(boton(`Pegar «${CE.copiaT.nombre}» aquí`, () => pegarTarjeta(f)));
    lado.append(tit("Para todo el clip", "modificadores"), panelMods(f));
    lado.append(tit("Generar (G)", "reemplaza todo el clip"), gen);
  }
  cuerpo.append(el("div", {className: "ex"}, [main, lado]));
}


// Kit de batería de la MC-101 (u otra máquina con un sonido por nota): filas con nombre, nota y papel.
const FILAS_KIT = [["Bombo", 36, "bombo"], ["Caja", 38, "caja"], ["Hat cerrado", 42, "hat"], ["Hat abierto", 46, "capa"],
  ["Crash", 49, ""], ["Ride", 51, "ride"], ["FX 1", 60, ""], ["FX 2", 62, ""]].map(([nombre, nota, papel]) => ({nombre, nota, papel}));
function pintarFilasKit(cont, p) {
  const filas = p.filas || FILAS_KIT;
  const cambiar = (fn) => cambio(() => { p.filas = JSON.parse(JSON.stringify(p.filas || FILAS_KIT)); fn(p.filas); });
  cont.append(el("div", {className: "ed-grupo"}, [el("span", {textContent: `Sonidos del kit (${p.salida} · canal ${p.canal})`}),
    el("div", {className: "kit"}, [...filas.map((f, k) => el("div", {className: "kit-fila"}, [
      el("input", {value: f.nombre, "aria-label": "Nombre", style: {width: "120px"}, onchange: (ev) => cambiar((fs) => { fs[k].nombre = ev.target.value.slice(0, 24) || "Sonido"; })}),
      el("input", {type: "number", min: 0, max: 127, value: f.nota, "aria-label": "Nota", style: {width: "64px"}, title: "La nota MIDI de ese sonido en el kit (C1 = 36)",
        onchange: (ev) => cambiar((fs) => { fs[k].nota = Math.max(0, Math.min(127, parseInt(ev.target.value) || 0)); })}),
      el("select", {"aria-label": "Papel", title: "Para generar beats: qué hace este sonido", onchange: (ev) => cambiar((fs) => { fs[k].papel = ev.target.value; })},
        [["", "—"], ...ROLES_KIT, ["fx", "FX"]].map(([v, t]) => el("option", {value: v, textContent: t, selected: f.papel === v}))),
      el("button", {type: "button", textContent: "▶", title: "Oírlo ahora", onclick: () => api("/api/estudio/nota", {pista: p.id, nota: f.nota, vel: 110, ms: 400}).catch((e) => aviso(e.message, true))}),
      el("button", {type: "button", textContent: "×", title: "Quitar fila", onclick: () => cambiar((fs) => fs.splice(k, 1))})])),
      el("button", {type: "button", textContent: "+ Sonido", onclick: () => cambiar((fs) => fs.push({nombre: "Sonido", nota: 60, papel: ""}))})])]));
  cont.append(el("p", {className: "es-ayuda", textContent: "En la MC-101 esa pista va como Drum, con tu kit: cada nota es un sonido. Ajusta aquí la nota de cada uno (▶ para comprobar). La máquina y el canal se eligen en la cabecera de la pista."}));
}

// --- El pad y la armonía (como el conjunto de Yantra) ---
// Cada bloque de armonía dice quién manda: «El pad guía» (las secuencias y el bajo se generan siguiendo
// los acordes, como en la app), «Solo el pad» (lo demás queda en la tónica) o un viaje (el bajo conduce
// y el pad acompaña con una forma). Si la armonía cambia, los clips que se generaron siguiendo los
// acordes (y los pads) se rehacen solos con su misma seed: suenan como los haría Yantra.
const ROM = ["i", "♭II", "♭III", "iv", "v", "♭VI", "♭VII"];
const romano = (g) => ROM[((g % 7) + 7) % 7] + (g >= 7 ? "'" : g < 0 ? "," : "");
function caminoBloque(b) {
  if (b.modo === "viaje") return b.viaje.split(/\s+/).map(Number);
  if (b.acordes) return b.acordes.split(/\s+/).map(Number);
  return (E.progresiones[b.progresion] || [0]).slice();
}
// Lo que cambia los acordes: si un viaje de tónica los tenía en pausa ahí, se sueltan para que el cambio se oiga.
const CAMBIA_ACORDES = ["progresion", "acordes", "modo", "viaje", "giro", "cada", "tono", "guia"];
function oirAcordes(a, bloques, claves) {
  if (claves && !claves.some((k) => CAMBIA_ACORDES.includes(k))) return;
  const n = bloques.reduce((s, b) => s + Partes.soltarAcordes(a, b.desde, b.desde + b.compases), 0);
  if (n) aviso("El viaje de tónica de ese tramo ahora también lleva los acordes de la armonía (antes los dejaba en pausa)");
}
// Cambia un acorde del bloque (índice dentro de su camino): el bloque pasa a tener acordes propios.
function cambiarAcorde(bi, k, g) {
  cambio((a) => {
    const b = a.armonia[bi], cam = caminoBloque(b);
    cam[k] = g;
    if (b.modo === "viaje") b.viaje = cam.join(" "); else b.acordes = cam.join(" ");
    oirAcordes(a, [b]);
  });
}
function selectorAcorde(bi, k, g, extra) {
  return el("select", Object.assign({className: "acorde-sel", "aria-label": "Acorde", title: "Cambia este acorde (y todo lo que lo sigue)",
    onchange: (ev) => cambiarAcorde(bi, k, +ev.target.value)},
  extra || {}), [0, 1, 2, 3, 4, 5, 6].map((x) => el("option", {value: x, textContent: romano(x), selected: ((g % 7) + 7) % 7 === x})));
}
// Lo que hay que rehacer: clips generados con su receta que siguen los acordes (o son pads).
let reajusteT = null;
function programarReajuste() {
  clearTimeout(reajusteT);
  reajusteT = setTimeout(reajustar, 700);
}
async function reajustar() {
  const hechos = new Set(), trabajos = [];
  for (const r of E.arreglo.regiones) {
    const c = E.arreglo.clips[r.clip];
    if (!c || !c.gen || hechos.has(r.clip)) continue;
    const esPad = c.gen.motor === "pads";
    if (!esPad && (!c.contexto || c.contexto.pura)) continue;   // las puras no dependen de los acordes
    hechos.add(r.clip);
    trabajos.push([r, c]);
  }
  if (!trabajos.length) return;
  aviso(`Rehaciendo ${trabajos.length} clip${trabajos.length > 1 ? "s" : ""} con la armonía nueva…`);
  const nuevos = {};
  for (const [r, c] of trabajos) {
    const aj = Object.assign({}, c.gen.ajustes);
    if (c.gen.motor === "pads") delete aj.progresion;   // el pad toca los acordes del bloque
    const seed = aj.seed; delete aj.seed;
    const bq = bloqueEn(r.desde);
    try {
      const res = await api("/api/estudio/generar", {motor: c.gen.motor, compases: c.compases, ajustes: aj, seeds: [seed], armonia: bq,
        desde_bloque: Math.floor(r.desde / 16) - ((bq || {}).desde || 0)});
      const k = res.candidatas[0];
      if (k) nuevos[r.clip] = k.clip;
    } catch (e) { aviso(e.message, true); return; }
  }
  E.historia.push(JSON.stringify(E.arreglo));
  for (const [cid, k] of Object.entries(nuevos)) {
    const c = E.arreglo.clips[cid];
    if (!c) continue;
    c.notas = k.notas.filter((n) => n[0] < c.compases * TPC);
    c.contexto = k.contexto;
    c.gen = Object.assign({}, k.gen, {ajustes: Object.assign({}, k.gen.ajustes, c.gen.motor === "pads" && c.gen.ajustes.progresion ? {progresion: c.gen.ajustes.progresion} : {})});
  }
  pintar(); guardar();
  aviso(`Listo: ${Object.keys(nuevos).length} clip${Object.keys(nuevos).length > 1 ? "s" : ""} al día con la armonía`);
}
// El pad mueve la armonía: al dejar un pad con una progresión, los bloques de ese tramo pasan a esa
// progresión (se parten en los bordes si hace falta). Un viaje no se toca: ahí manda el bajo.
function padMueveArmonia(a0, b0, prog, cada) {
  const c0 = Math.floor(a0 / 16), c1 = Math.ceil(b0 / 16);
  if (!prog || !E.progresiones[prog]) return;
  const arm = E.arreglo.armonia;
  for (const corte of [c0, c1]) {
    const i = arm.findIndex((b) => corte > b.desde && corte < b.desde + b.compases);
    if (i >= 0) {
      const b = arm[i];
      arm.splice(i + 1, 0, Object.assign({}, b, {desde: corte, compases: b.desde + b.compases - corte}));
      b.compases = corte - b.desde;
    }
  }
  let toco = 0;
  for (const b of arm) if (b.desde >= c0 && b.desde + b.compases <= c1 && b.modo !== "viaje") {
    b.progresion = prog; b.acordes = ""; if (cada) b.cada = cada; oirAcordes(E.arreglo, [b]); toco++;
  }
  if (toco) aviso(`El pad cambió la armonía de los compases ${c0 + 1}–${c1} a ${prog.replace(/_/g, "–")}`);
}
// La fila de acordes arriba del roll del pad: un selector por acorde del tramo de la región.
function filaAcordesPad(f) {
  const caja = el("div", {className: "pad-acordes"});
  const L = f.nb;
  const c0 = Math.floor(f.o.a / 16);
  for (let k = 0; k < L; k++) {
    const comp = c0 + k, hit = armoniaEn(comp);
    if (!hit) continue;
    const b = hit.bloque, bi = E.arreglo.armonia.indexOf(b), cam = caminoBloque(b);
    const idx = Math.floor((comp - b.desde) / b.cada) % cam.length;
    const prev = k > 0 && armoniaEn(comp - 1) && armoniaEn(comp - 1).bloque === b && Math.floor((comp - 1 - b.desde) / b.cada) % cam.length === idx;
    if (prev) { caja.lastChild.style.flexGrow = String(+caja.lastChild.style.flexGrow + 1); continue; }
    caja.append(el("div", {className: "pad-acorde", style: {flexGrow: "1"}}, [selectorAcorde(bi, idx, cam[idx]),
      el("small", {textContent: b.modo === "viaje" ? "viaje" : b.guia === "solo" ? "solo pad" : "guía"})]));
  }
  return caja;
}

// --- Transiciones: marcas una zona y «Agregar transición» (T) abre el hueco, mete el fill con el crash
// en el uno y suma FX, un sinte y el filtro. Es un bloque con su receta y su seed: se elige con clic en
// la regla, ← → cambia la seed, se copia y pega en otro cambio, se borra entero.
const RECETAS_T = [["redoble_crash", "Redoble y crash"], ["corte_seco", "Corte seco"], ["rise_largo", "Rise largo"], ["drop", "Drop"], ["respiro", "Respiro"]];
const transSel = () => (E.arreglo.transiciones || []).find((t) => t.id === E.trans) || null;
const pistaDe = (pred) => E.arreglo.pistas.find(pred);
function defectosReceta(t, receta) {
  const ps = E.arreglo.pistas;
  const kit = pistaDe((p) => p.tipo === "kit"), circuit = pistaDe((p) => p.tipo === "bateria");
  const bajo = pistaDe((p) => p.id === "bajo"), sinte = pistaDe((p) => p.tipo === "notas" && p.id !== "bajo" && p.id !== "pads"), pad = pistaDe((p) => p.id === "pads");
  const filasK = kit ? (kit.filas || FILAS_KIT) : [];
  const crash = (filasK.find((f) => /crash/i.test(f.nombre)) || {nota: -1}).nota;
  const fxNota = (filasK.find((f) => /fx|riser|swell/i.test(f.nombre)) || {nota: 60}).nota;
  const principales = [bajo, circuit].filter(Boolean).map((p) => p.id);
  const todas = ps.filter((p) => p !== kit && (p.tipo === "notas" || p.tipo === "bateria" || p.tipo === "looper")).map((p) => p.id);
  Object.assign(t, {receta,
    hueco: receta === "drop" || receta === "corte_seco" ? todas : receta === "respiro" ? [circuit && circuit.id].filter(Boolean) : principales,
    bateria: {on: receta !== "respiro", pista: (kit || circuit || {}).id || "", fill: "", crash, bombo: true},
    fx: {on: receta === "rise_largo" || receta === "respiro", pista: kit ? kit.id : "", nota: fxNota, cuando: receta === "rise_largo" ? "empieza" : "ultimo"},
    sinte: {on: receta === "rise_largo" || receta === "respiro", pista: ((receta === "respiro" ? pad : sinte) || sinte || {}).id || "", modo: receta === "respiro" ? "swell" : "swell"},
    filtro: {on: receta === "rise_largo", pista: (sinte || {}).id || "", cc: 74, forma: "sube"}});
  return t;
}
function agregarTransicion() {
  const rg = E.rango;
  let a, b;
  if (rg) { a = rg.a; b = rg.b; }
  else if (E.punto) { b = Math.round(E.punto.paso / 16) * 16; a = Math.max(0, b - 16); }
  else return aviso("Marca una zona en la línea de tiempo (el tramo antes del cambio) y aprieta T", true);
  const t = defectosReceta({id: id("x"), desde: a, hasta: b, seed: Math.floor(Math.random() * 65536), on: true}, b - a >= 64 ? "rise_largo" : "redoble_crash");
  cambio((x) => { x.transiciones = (x.transiciones || []).concat([t]); });
  E.trans = t.id; E.mzSel = null; E.rango = null; pintar();
  aviso("Transición agregada · ← → cambia la seed · el crash cae en el uno, justo después de la zona");
}
function cambiarTrans(fn) {
  const t = transSel();
  if (!t) return;
  cambio(() => fn(t));
  pintar();
}
function seedTrans(k) { cambiarTrans((t) => { t.seed = k === "dado" ? Math.floor(Math.random() * 65536) : (t.seed + k + 65536) % 65536; }); }
function pegarTrans(otraSeed, en) {
  const c = E.copiaTrans;
  if (!c) return aviso("Primero copia una transición", true);
  const largo = c.hasta - c.desde;
  let b = en ?? (E.rango ? E.rango.b : E.punto ? Math.round(E.punto.paso / 16) * 16 : null);
  if (b == null) return aviso("Haz clic donde quieres que caiga el uno (o marca la zona) y pega", true);
  const t = Object.assign(JSON.parse(JSON.stringify(c)), {id: id("x"), desde: Math.max(0, b - largo), hasta: b});
  if (otraSeed) t.seed = Math.floor(Math.random() * 65536);
  cambio((x) => { x.transiciones = (x.transiciones || []).concat([t]); });
  E.trans = t.id; pintar();
}
function enTodosLosCambios() {
  const t = transSel();
  if (!t) return;
  const largo = t.hasta - t.desde, cortes = inicioPartes().slice(1).map((c) => Math.round(c * 16));
  cambio((x) => {
    const otras = (x.transiciones || []).filter((y) => y.id === t.id || !cortes.includes(y.hasta));
    for (const c of cortes) if (c !== t.hasta) otras.push(Object.assign(JSON.parse(JSON.stringify(t)), {id: id("x"), desde: Math.max(0, c - largo), hasta: c, seed: Math.floor(Math.random() * 65536)}));
    x.transiciones = otras;
  });
  pintar(); aviso(`Transiciones en los ${cortes.length} cambios de parte, cada una con otra seed`);
}
// Lo del puente que el servidor completa al validar: aquí, valores por defecto mientras el dato viene de antes.
function asegurarPuente(t) {
  t.voces = Object.assign({on: false, sale: [], entra: [], puente: "", entra_compases: 2}, t.voces || {});
  t.densidad = Object.assign({on: false, pista: "", objetivo: 40}, t.densidad || {});
  t.pivote = Object.assign({on: false, pista: "", de: "b"}, t.pivote || {});
  t.candados = t.candados || [];
  t.semillas = t.semillas || {};
}
// El medidor de salto: qué tan distintas son la escena que se va y la que viene, y qué herramientas conviene usar.
const MEDIDA = {};
async function medirPuente(t) {
  try {
    const r = await api("/api/estudio/puente", {desde: t.desde, hasta: t.hasta});
    if (r.error) return aviso(r.error, true);
    MEDIDA[t.id] = r.puente;
  } catch (e) { aviso("No se pudo medir el salto", true); }
  pintar();
}
function proponerPuente(t, m) {
  cambiarTrans((x) => {
    defectosReceta(x, m.receta);
    const tonal = E.arreglo.pistas.filter((p) => p.tipo === "notas");
    const primera = (pid) => pid || (tonal[0] || {}).id || "";
    for (const s of m.sugerencias) {
      if (s.capa === "pivote") Object.assign(x.pivote, {on: true, pista: primera((E.arreglo.pistas.find((p) => p.id === "pads") || {}).id)});
      if (s.capa === "densidad") Object.assign(x.densidad, {on: true, pista: primera(m.sale[0]), objetivo: m.objetivo_densidad});
      if (s.capa === "voces") Object.assign(x.voces, {on: true, sale: m.sale.slice(), entra: m.entra.slice(), puente: (E.arreglo.pistas.find((p) => p.id === "pads") || {}).id || ""});
      if (s.capa === "filtro") x.filtro.on = true;
    }
  });
  aviso(`Puente propuesto (${m.nivel}): afina cada capa, y 🔒 las que quieras conservar`);
}
function pintarMedidorPuente(t) {
  const m = MEDIDA[t.id];
  const boton = (txt, fn) => el("button", {type: "button", textContent: txt, onclick: fn});
  const cab = el("div", {className: "x-chips"}, [boton("Medir el salto", () => medirPuente(t)), ...(m ? [boton("Proponer puente", () => proponerPuente(t, m))] : []),
    boton("Probar el puente", () => { cambio((x) => { x.loop = {activo: true, desde: Math.max(0, Math.floor(t.desde / 16) - 2), hasta: Math.ceil(t.hasta / 16) + 2}; }); aviso("Suena en bucle: 2 compases antes y 2 después"); })]);
  if (!m) return el("div", {className: "tr-capa"}, [el("div", {className: "tr-capa-cab"}, [el("b", {textContent: "Salto entre las dos escenas"})]), cab,
    el("small", {className: "es-ayuda", textContent: "Mide tónica, densidad, registro y energía de los 4 compases antes y después, y sugiere qué usar."})]);
  const filas = [
    ["Salto", `${Math.round(m.salto * 100)} % · ${m.nivel}`],
    ["Tónica", m.tonica.semitonos ? `cambia ${m.tonica.semitonos} semitono(s)` : "la misma"],
    ["Densidad", `${m.densidad.antes} → ${m.densidad.despues} notas por compás`],
    ["Registro", `${m.registro.antes} → ${m.registro.despues}`],
    ["Energía", `${m.energia.antes} → ${m.energia.despues}`]];
  return el("div", {className: "tr-capa"}, [el("div", {className: "tr-capa-cab"}, [el("b", {textContent: "Salto entre las dos escenas"})]), cab,
    el("div", {className: "tr-medidor"}, [el("i", {style: {width: Math.round(m.salto * 100) + "%"}, className: m.nivel})]),
    ...filas.map(([k, v]) => el("small", {className: "es-ayuda", textContent: `${k}: ${v}`})),
    ...(m.sugerencias.length ? m.sugerencias.map((s) => el("small", {className: "es-ayuda", textContent: "→ " + s.motivo})) : [el("small", {className: "es-ayuda", textContent: "Las dos escenas se parecen: casi no hace falta puente."})])]);
}
function pintarTransicion(cuerpo, t) {
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const ps = E.arreglo.pistas;
  const opcionesPista = (filtro, actual) => [el("option", {value: "", textContent: "—"}), ...ps.filter(filtro).map((p) => el("option", {value: p.id, textContent: `${p.nombre} · ${p.salida} ch ${p.canal}`, selected: p.id === actual}))];
  asegurarPuente(t);
  const capa = (k, titulo, hijos) => el("div", {className: "tr-capa" + (t[k].on ? "" : " off")}, [
    el("div", {className: "tr-capa-cab"}, [el("button", {type: "button", className: "ce-on", "aria-pressed": t[k].on ? "true" : "false", onclick: () => cambiarTrans((x) => { x[k].on = !x[k].on; })}), el("b", {textContent: titulo}),
      el("button", {type: "button", className: "tr-candado", "aria-pressed": t.candados.includes(k) ? "true" : "false", title: "Candado: esta capa conserva su seed aunque cambies la de la transición",
        textContent: t.candados.includes(k) ? "🔒" : "🔓", onclick: () => cambiarTrans((x) => {
          if (x.candados.includes(k)) x.candados = x.candados.filter((y) => y !== k);
          else { x.candados = x.candados.concat(k); x.semillas[k] = x.seed; }
        })})]),
    ...hijos]);
  const nombreP = (pid) => (ps.find((p) => p.id === pid) || {nombre: pid}).nombre;
  const chipsPistas = (lista, filtro, aplicar) => el("div", {className: "x-chips"}, ps.filter(filtro).map((p) => boton(p.nombre, () => cambiarTrans((x) => aplicar(x, p.id)),
    {"aria-pressed": lista.includes(p.id) ? "true" : "false"})));
  const alternar = (arr, id0) => arr.includes(id0) ? arr.filter((y) => y !== id0) : arr.concat(id0);
  const tonales = (p) => p.tipo === "notas";
  const pista = (k, filtro) => el("select", {"aria-label": "Pista", onchange: (ev) => cambiarTrans((x) => { x[k].pista = ev.target.value; })}, opcionesPista(filtro, t[k].pista));
  const pb = ps.find((p) => p.id === t.bateria.pista), pf = ps.find((p) => p.id === t.fx.pista);
  const filas = (p) => p && p.tipo === "kit" ? (p.filas || FILAS_KIT) : null;
  cuerpo.append(el("div", {className: "ed-campos ancho tr"}, [
    grupo(`Transición · ${pasoTexto(t.desde)} → ${pasoTexto(t.hasta)} (el uno) · ${largoTexto(t.hasta - t.desde)}`, el("div", {className: "x-chips"}, [
      el("button", {type: "button", className: "ce-on", "aria-pressed": t.on !== false ? "true" : "false", title: "Prender o apagar", onclick: () => cambiarTrans((x) => { x.on = x.on === false; })}),
      boton("Cerrar (Esc)", () => { E.trans = null; pintar(); })])),
    grupo("Receta", el("div", {className: "x-chips"}, RECETAS_T.map(([k, n]) => boton(n, () => cambiarTrans((x) => defectosReceta(x, k)), {"aria-pressed": t.receta === k ? "true" : "false"})))),
    grupo("Seed", el("div", {className: "ce-seed"}, [boton("←", () => seedTrans(-1)), el("b", {textContent: hexSeed(t.seed)}), boton("→", () => seedTrans(1)), boton("Dado (R)", () => seedTrans("dado"))])),
    pintarMedidorPuente(t),
    el("div", {className: "tr-capas"}, [
      capa("voces", "Voces: quién sale, quién entra, quién sigue", [
        el("small", {className: "es-ayuda", textContent: "Sale: baja su fuerza hacia el uno."}),
        chipsPistas(t.voces.sale, tonales, (x, pid) => { x.voces.sale = alternar(x.voces.sale, pid); }),
        el("small", {className: "es-ayuda", textContent: "Entra: sube de a poco después del uno."}),
        chipsPistas(t.voces.entra, tonales, (x, pid) => { x.voces.entra = alternar(x.voces.entra, pid); }),
        el("small", {className: "es-ayuda", textContent: "Puente: sigue sonando por encima del corte (no calla en el hueco)."}),
        el("select", {"aria-label": "Voz puente", onchange: (ev) => cambiarTrans((x) => { x.voces.puente = ev.target.value; })}, opcionesPista(tonales, t.voces.puente)),
        el("label", {className: "ce-fila"}, ["entra en", el("input", {type: "number", min: 1, max: 16, value: t.voces.entra_compases, style: {width: "56px"},
          onchange: (ev) => cambiarTrans((x) => { x.voces.entra_compases = Math.max(1, Math.min(16, +ev.target.value || 2)); })}), "compases"])]),
      capa("densidad", "Densidad: acercar una escena a la otra", [pista("densidad", tonales),
        el("label", {className: "ce-fila", title: "Cuántas notas quedan hacia el uno (el primer tiempo de cada compás siempre queda)"}, [`hacia el ${t.densidad.objetivo} % de las notas`,
          el("input", {type: "range", min: 0, max: 200, step: 5, value: t.densidad.objetivo, onchange: (ev) => cambiarTrans((x) => { x.densidad.objetivo = +ev.target.value; })})])]),
      capa("pivote", "Pivote: nota larga en la tónica", [pista("pivote", tonales),
        el("select", {"aria-label": "Tónica de", onchange: (ev) => cambiarTrans((x) => { x.pivote.de = ev.target.value; })},
          [["b", "de la escena que viene"], ["a", "de la escena que se va"]].map(([v, n]) => el("option", {value: v, textContent: n, selected: t.pivote.de === v})))]),
      el("div", {className: "tr-capa"}, [el("div", {className: "tr-capa-cab"}, [el("b", {textContent: "Hueco: callan en la zona"})]),
        el("div", {className: "x-chips"}, ps.filter((p) => p.tipo !== "samples").map((p) => boton(p.nombre, () => cambiarTrans((x) => { x.hueco = x.hueco.includes(p.id) ? x.hueco.filter((y) => y !== p.id) : x.hueco.concat(p.id); }),
          {"aria-pressed": t.hueco.includes(p.id) ? "true" : "false"}))),
        el("small", {className: "es-ayuda", textContent: "Vuelven en el uno. No se borra nada de esas pistas."})]),
      capa("bateria", "Batería: fill y el uno", [pista("bateria", (p) => p.tipo === "kit" || p.tipo === "bateria"),
        el("select", {"aria-label": "Fill", onchange: (ev) => cambiarTrans((x) => { x.bateria.fill = ev.target.value; })},
          [el("option", {value: "", textContent: "Fill: lo elige la seed"}), ...Object.entries(E.fills || {}).map(([k, d]) => el("option", {value: k, textContent: d.split(":")[0], selected: t.bateria.fill === k}))]),
        filas(pb) ? el("select", {"aria-label": "Crash", onchange: (ev) => cambiarTrans((x) => { x.bateria.crash = +ev.target.value; })},
          [el("option", {value: -1, textContent: "En el uno: sin crash"}), ...filas(pb).map((f) => el("option", {value: f.nota, textContent: `En el uno: ${f.nombre}`, selected: t.bateria.crash === f.nota}))])
          : el("small", {className: "es-ayuda", textContent: "En la Circuit no hay crash por MIDI: usa el kit de la MC-101."}),
        el("label", {className: "ce-fila"}, [el("input", {type: "checkbox", checked: t.bateria.bombo, onchange: (ev) => cambiarTrans((x) => { x.bateria.bombo = ev.target.checked; })}), "bombo en el uno"])]),
      capa("fx", "FX", [pista("fx", (p) => p.tipo === "kit" || p.tipo === "notas"),
        filas(pf) ? el("select", {"aria-label": "Sonido", onchange: (ev) => cambiarTrans((x) => { x.fx.nota = +ev.target.value; })}, filas(pf).map((f) => el("option", {value: f.nota, textContent: f.nombre, selected: t.fx.nota === f.nota})))
          : el("input", {type: "number", min: 0, max: 127, value: t.fx.nota, title: "Nota", style: {width: "64px"}, onchange: (ev) => cambiarTrans((x) => { x.fx.nota = Math.max(0, Math.min(127, +ev.target.value || 60)); })}),
        el("select", {"aria-label": "Cuándo", onchange: (ev) => cambiarTrans((x) => { x.fx.cuando = ev.target.value; })},
          [["empieza", "al empezar la zona"], ["ultimo", "en el último compás"], ["uno", "en el uno"]].map(([v, n]) => el("option", {value: v, textContent: n, selected: t.fx.cuando === v})))]),
      capa("sinte", "Sinte", [pista("sinte", (p) => p.tipo === "notas"),
        el("select", {"aria-label": "Qué hace", onchange: (ev) => cambiarTrans((x) => { x.sinte.modo = ev.target.value; })},
          [["swell", "lo que toca crece hacia el uno"], ["stutter", "stutter: repite cada vez más rápido"], ["nota_larga", "nota larga en la tónica que crece"]].map(([v, n]) => el("option", {value: v, textContent: n, selected: t.sinte.modo === v})))]),
      capa("filtro", "Filtro (CC)", [pista("filtro", (p) => p.tipo === "notas"),
        el("input", {type: "number", min: 0, max: 127, value: t.filtro.cc, title: "CC del filtro (74 en muchos sintes)", style: {width: "64px"}, onchange: (ev) => cambiarTrans((x) => { x.filtro.cc = Math.max(0, Math.min(127, +ev.target.value || 74)); })}),
        el("select", {"aria-label": "Forma", onchange: (ev) => cambiarTrans((x) => { x.filtro.forma = ev.target.value; })},
          [["sube", "sube durante la zona"], ["cierra_abre", "se cierra y se abre en el uno"]].map(([v, n]) => el("option", {value: v, textContent: n, selected: t.filtro.forma === v}))),
        el("label", {className: "ce-fila", title: "Dónde queda el filtro en el uno y después (127 = abierto del todo)"}, ["queda en",
          el("input", {type: "number", min: 0, max: 127, value: t.filtro.final ?? 127, style: {width: "64px"}, onchange: (ev) => cambiarTrans((x) => { x.filtro.final = Math.max(0, Math.min(127, +ev.target.value || 0)); })})])])]),
    grupo("Esta transición", el("div", {className: "x-chips"}, [
      boton("Loop para oírla", () => { cambio((x) => { x.loop = {activo: true, desde: Math.max(0, Math.floor(t.desde / 16) - 1), hasta: Math.ceil(t.hasta / 16) + 1}; }); }),
      boton("Copiar (Ctrl+C)", () => { E.copiaTrans = JSON.parse(JSON.stringify(t)); aviso("Transición copiada: haz clic donde va el uno y Ctrl+V"); }),
      boton("Pegar con otra seed", () => pegarTrans(true)),
      boton("En todos los cambios de parte", enTodosLosCambios),
      boton("Borrar (Supr)", () => { cambio((x) => { x.transiciones = x.transiciones.filter((y) => y.id !== t.id); }); E.trans = null; pintar(); })]))]));
}


// --- La armonía del tema y el pad en vivo (como en la app) ---
// Nombres de las progresiones (los mismos de la app).
const NOMBRES_PROG = [
  ["i_bII","i – ♭II · oscura, el gesto del Goa · frigio"],
  ["i_bII_bIII_bII","i – ♭II – ♭III – ♭II · la subida clásica del Goa · frigio"],
  ["i_bIII_bII_i","i – ♭III – ♭II – i · baja al ♭II y cierra · frigio"],
  ["i_bVI_bII","i – ♭VI – ♭II · oscura y amplia · frigio"],
  ["i_iv_bVI_bIII","i – iv – ♭VI – ♭III · el del drop psy · menor"],
  ["i_v_bVI_iv","i – v – ♭VI – iv · con menor armónica, V mayor"],
  ["i_v_bVI_bVII","i – v – ♭VI – ♭VII · la de los breakdowns · menor"],
  ["i_bIII_iv_bVII","i – ♭III – iv – ♭VII · el bajo sube y cae · menor, frigio"],
  ["i_bIII_bVII_iv","i – ♭III – ♭VII – iv · en quintas suena muy psy · menor, frigio"],
  ["i_ii_bIII_iv","i – ii – ♭III – iv · sube por grados (en frigio, ♭II) · menor, frigio"],
  ["iv_bIII_iv_i","iv – ♭III – iv – i · parte lejos y llega a la i · menor"],
  ["iv_bVII_i_bVII","iv – ♭VII – i – ♭VII · la i queda al medio · menor"],
  ["i_bII_bVII_i","i – ♭II – ♭VII – i · sube al ♭II y baja por el ♭VII · frigio"],
  ["i_iv_bII_i","i – iv – ♭II – i · ciclo largo para breaks · frigio"],
  ["i_bVII_bVI_bVII","i – ♭VII – ♭VI – ♭VII · va y vuelve, hipnótica · frigio, menor"],
  ["i_bVI_bVII","i – ♭VI – ♭VII · épica, para clímax · frigio, menor"],
  ["drone_modal","Drone modal · la raíz fija, acordes encima · frigio, todas"],
  ["i_v","i – v · oriental (con menor armónica suena V) · menor armónica, húngara"],
  ["andaluza","i – ♭VII – ♭VI – V · bajada andaluza · menor armónica"],
  ["i_bVI_bVII_v","i – ♭VI – ♭VII – v · chillgressive · menor"],
  ["i_bVI_iv_v","i – ♭VI – iv – v · chillout · menor"],
  ["i_IV","i – IV · abierta, psy chill · dórica"],
  ["i_IV_i_bVII","i – IV – i – ♭VII · psy chill · dórica"],
  ["pedal_I_II","I – II sobre la raíz · galáctica, ambient · lidia"]];
const nombreProg = (k) => (NOMBRES_PROG.find((x) => x[0] === k) || [k, k.replace(/_/g, "–")])[1];
const ACORDES_PAD = [["pedal", "1 nota (pedal)"], ["quinta", "2 notas: quinta"], ["octava", "2 notas: octava"], ["segunda_b", "2 notas: ♭2"],
  ["quintal", "3 abiertas: quintal"], ["cuartal", "3 abiertas: cuartal"], ["menor_abierta", "3 abiertas: menor"], ["menor_add9", "Menor add9"], ["quintas", "Quintas"], ["sus2", "sus2"], ["sus4", "sus4"], ["triada", "Tríada"], ["cluster", "Cluster"], ["septima", "Séptima"], ["novena", "Novena"]];
const CAMPOS_TEMA = ["tonica", "escala", "modo", "progresion", "cada", "viaje", "tono", "guia", "acordes", "forma", "acorde", "textura", "pulso", "azar", "profundo", "giro", "giro_cada"];
function armoniaTema(a) {
  if (!a.armonia_tema) {
    const b = a.armonia[0] || {};
    a.armonia_tema = Object.fromEntries(CAMPOS_TEMA.map((k) => [k, b[k]]));
  }
  return a.armonia_tema;
}
// Los bloques sin armonía propia toman la del tema (lo mismo hace el servidor al guardar).
function sincronizarTema(a) {
  if (!a.armonia_tema) return;
  for (const b of a.armonia || []) if (b.propia === false) for (const k of CAMPOS_TEMA) b[k] = a.armonia_tema[k];
}
// Recorridos de tónica para partir probando, en grados de la escala del tema (0 = la tónica).
const RECORRIDOS = [["Corto · tensión", [0, 1, 0]], ["Corto · hipnótico", [0, -1, 0]], ["Corto · oscuro", [0, -4, -1, 0]],
  ["Largo · descenso oscuro", [0, -1, -4, -1, 0]], ["Largo · bajada larga", [0, -1, -4, -6, -4, -1, 0]],
  ["Largo · tensión Goa", [0, -4, -1, 1, 0]], ["Largo · casi en casa", [0, 0, -1, 0, 0, 1, 0]]];
function notaDeGrado(g) {
  const t = E.arreglo.tema, iv = E.escalas[t.escala] || E.escalas.frigio;
  return E.notasNombres[(E.notasNombres.indexOf(t.tonica) + iv[((g % iv.length) + iv.length) % iv.length]) % 12];
}
// «E D A», «mi re la», «Bb»: clases de altura, o null si algo no es una nota.
function leerNotas(texto) {
  const base = {c: 0, do: 0, d: 2, re: 2, e: 4, mi: 4, f: 5, fa: 5, g: 7, sol: 7, a: 9, la: 9, b: 11, si: 11}, res = [];
  for (const x of String(texto).toLowerCase().replace(/♯/g, "#").replace(/♭/g, "b").split(/[^a-z#]+/).filter(Boolean)) {
    const m = x.match(/^(do|re|mi|fa|sol|la|si|[a-g])(#|b)?$/);
    if (!m) return null;
    res.push((base[m[1]] + (m[2] === "#" ? 1 : m[2] === "b" ? 11 : 0)) % 12);
  }
  return res.length ? res : null;
}
// --- Mezcla: las herramientas de DJ, en un solo módulo (goa/mezcla.py). Son bloques de la regla, como las
// transiciones, en filas propias: pueden ir encima de ellas y entre sí.
const MEZCLA = [
  ["Entre escenas (lo que suena → lo que viene)", [
    ["evolucion", "Evolución", "El riff se va convirtiendo en el de la escena que viene, por etapas: primero el ritmo, después las notas."],
    ["suave", "Relevo suave", "Las secuencias nuevas entran una a una; en la batería primero hats, luego caja y el bombo en el 1."],
    ["meta", "Metamorfosis", "Paso a paso, cada vez más notas son de la escena que viene."],
    ["llamada", "Llamada y respuesta", "Las dos escenas se contestan cada 2 compases, luego cada 1, hasta que queda la nueva."],
    ["teaser", "Teaser", "Un compás del lead que viene asoma al empezar el bloque (y a la mitad si mide 8 o más). Ponlo 8 o 16 compases antes."],
    ["eco", "Eco", "Ponlo antes del cambio: el último compás del lead sigue repitiéndose sobre la escena nueva."]]],
  ["Tensión antes del cambio", [
    ["roll", "Loop roll", "El comienzo del bloque se repite cada vez más corto. Mejor en 1 o 2 compases."],
    ["echo", "Echo out", "Todo se corta y queda rebotando el último tiempo de las secuencias, apagándose sobre lo que viene."],
    ["sinbombo", "Sin bombo", "El bombo calla en el bloque."],
    ["medio", "Medio tiempo", "La batería va a la mitad de velocidad."],
    ["mutacion", "Mutación", "Las secuencias se transforman solas, cada vez más: octavas, repeticiones, silencios."]]],
  ["Por dentro", [
    ["entrada", "Entrada a mitad", "Una voz espera y entra donde termina el bloque (ponlo hasta la mitad de un compás), con un respiro del bajo y un crash suave."],
    ["hueco", "Hueco y respuesta", "El bajo calla y la caja contesta. Mejor en 4 a 8 pasos."],
    ["rafaga", "Ráfaga", "La melodía remata repitiendo su última nota en semicorcheas que crecen."],
    ["crece", "Crece", "La secuencia parte con los apoyos y suma notas en 4 etapas; al final sube algunas de octava."]]],
  ["Sutiles", [
    ["aparece", "Aparece", "Lo que suena entra de muy suave a su fuerza (el bombo no cambia). Para sintes que respondan a la fuerza."],
    ["platillo", "Platillo", "Un crash suave y largo al empezar el bloque."],
    ["anticipa", "Pad adelantado", "El pad toca antes el acorde que empieza donde termina el bloque."]]],
  ["Efectos de máquina", [
    ["filtro", "Filtro", "Beat (filtro maestro de la Circuit) y bajo (MFX de la MC-101) juntos."],
    ["scatter", "Scatter", "Aprieta un pad de Scatter de la MC-101 mientras dura el bloque."]]],
];
// Las que van cortas: al elegirlas, el bloque se acorta (pegado a su final). Después lo estiras si quieres.
const CORTAS_MZ = {roll: 32, echo: 16, sinbombo: 32, entrada: 8, hueco: 4, rafaga: 4, anticipa: 8, platillo: 16};
const INFO_MZ = Object.fromEntries(MEZCLA.flatMap(([, l]) => l.map(([k, n, d]) => [k, {n, d}])));
const FORMAS_FG = [["cierra", "Cierra ▼"], ["abre", "Abre ▲"], ["vaiven", "Vaivén ▼▲"]];
const AYUDA_FG = "Knob FILTER: el filtro de la pista de la MC-101 (CC 80). MFX: un «Super Filter» en el sonido del bajo con MFX CONTROL (Source = el CC, destino Filter Cutoff, Sens negativo)";
const mzSel = () => (E.arreglo.mezcla || []).find((x) => x.id === E.mzSel) || null;
const nombreMz = (x) => (x.tipo === "filtro" ? `Filtro ${FORMAS_FG.find(([k]) => k === x.forma)[1]}${x.paso === "altos" ? " pasa altos" : ""}`
  : x.tipo === "scatter" ? `Scatter ${x.pad}` : INFO_MZ[x.tipo].n);
// Pone (o mueve) un bloque: recorta los de la misma herramienta que queden debajo.
function ponerMezcla(a, x) {
  const res = [x];
  for (const y of a.mezcla || []) {
    if (y.id === x.id) continue;
    if (y.tipo !== x.tipo || y.hasta <= x.desde || y.desde >= x.hasta) res.push(y);
    else if (y.desde < x.desde) res.push(Object.assign({}, y, {hasta: x.desde}));
    else if (y.hasta > x.hasta) res.push(Object.assign({}, y, {desde: x.hasta}));
  }
  a.mezcla = res.sort((u, v) => u.desde - v.desde);
}
function pintarBloquesMezcla(r) {
  const finFila = [];
  for (const t of E.arreglo.mezcla || []) {
    let fila = finFila.findIndex((f) => f <= t.desde);
    if (fila < 0) fila = finFila.length;
    finFila[fila] = t.hasta;
    const n = el("div", {className: "es-trans es-mz" + (t.tipo === "filtro" || t.tipo === "scatter" ? " maq" : "") + (t.id === E.mzSel ? " sel" : ""),
      style: {left: xp(t.desde) + "px", width: Math.max(14, xp(t.hasta - t.desde)) + "px", top: (46 + 20 * fila) + "px"},
      title: `${nombreMz(t)} · ${pasoTexto(t.desde)} → ${pasoTexto(t.hasta)} (clic: editarlo · arrastra: mover · bordes: largo)`},
      [el("div", {className: "tr-borde izq"}), el("span", {textContent: nombreMz(t)}), el("div", {className: "tr-borde der"})]);
    n.addEventListener("pointerdown", (ev) => {
      ev.stopPropagation(); ev.preventDefault();
      const modo = ev.target.classList.contains("izq") ? "izq" : ev.target.classList.contains("der") ? "der" : "mover";
      const x0 = ev.clientX, a0 = t.desde, b0 = t.hasta, porPaso = E.zoom / 16, tope = totalCompases() * 16;
      let movio = false, na = a0, nb = b0;
      const mv = (e) => {
        if (!movio && Math.abs(e.clientX - x0) < 4) return;
        movio = true;
        const d = ajustar((e.clientX - x0) / porPaso);
        if (modo === "izq") na = Math.max(0, Math.min(b0 - 1, a0 + d));
        else if (modo === "der") nb = Math.max(a0 + 1, Math.min(tope, b0 + d));
        else { na = Math.max(0, Math.min(tope - (b0 - a0), a0 + d)); nb = na + (b0 - a0); }
        n.style.left = xp(na) + "px"; n.style.width = Math.max(14, xp(nb - na)) + "px";
      };
      const up = () => {
        window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up);
        E.mzSel = t.id; E.trans = null; P = null;
        if (!movio) return pintar();
        if (E.mzAntes) delete E.mzAntes[t.id];      // lo moviste a mano: ese es su largo
        cambio((a) => ponerMezcla(a, Object.assign({}, t, {desde: na, hasta: nb})));
        aviso(`${nombreMz(t)}: ${pasoTexto(na)} → ${pasoTexto(nb)}`);
      };
      window.addEventListener("pointermove", mv); window.addEventListener("pointerup", up);
    });
    r.append(n);
  }
  const alto = 64 + 20 * Math.max(1, finFila.length);
  r.style.height = alto + "px";
  document.documentElement.style.setProperty("--regla-alto", (alto + 5) + "px");
}
// Zona para un bloque nuevo: la marcada, la de la transición elegida o los últimos 8 compases de la parte.
function zonaMezcla() {
  const tr = transSel(), mz = mzSel(), tope = totalCompases() * 16;
  if (E.rango) return [E.rango.a, Math.min(tope, E.rango.b)];
  if (mz) return [mz.desde, mz.hasta];                  // encima del bloque de Mezcla elegido
  if (tr) return [tr.desde, Math.min(tope, tr.hasta)];
  const cortes = inicioPartes();
  let i = E.parteSel ?? 0;
  if (E.punto) cortes.forEach((c, k) => { if (k < E.arreglo.partes.length && c * 16 <= E.punto.paso) i = k; });
  i = Math.max(0, Math.min(E.arreglo.partes.length - 1, i));
  const fin = (cortes[i] + E.arreglo.partes[i].compases) * 16;
  return [Math.max(cortes[i] * 16, fin - 128), fin];
}
function agregarMezcla(tipo) {
  const [a, b] = zonaMezcla();
  if (b <= a) return aviso("Marca una zona en la línea de tiempo y aprieta Mezcla", true);
  // Un bloque nuevo no pisa a otro: parte con una herramienta que no esté ya en esa zona.
  const puestas = new Set((E.arreglo.mezcla || []).filter((y) => y.desde < b && y.hasta > a).map((y) => y.tipo));
  const libre = [tipo, E.mzUltimo, ...Object.keys(INFO_MZ)].find((k) => k && !puestas.has(k)) || "evolucion";
  const x = {id: id("mz"), desde: a, hasta: b, tipo: libre, seed: Math.floor(Math.random() * 65536), fuerza: 75, filtro: false,
    forma: "cierra", fondo: 75, paso: "bajos", beat: true, bajo: true, pad: 1};
  E.mzSel = x.id; E.trans = null; E.rango = null;
  cambio((y) => ponerMezcla(y, x));
  pintar();
  aviso("Bloque de Mezcla agregado: elige la herramienta abajo");
}
function pegarMezcla(en) {
  const c = E.copiaMz;
  if (!c) return;
  const largo = c.hasta - c.desde, b = en ?? (E.rango ? E.rango.b : E.punto ? Math.round(E.punto.paso / 16) * 16 : null);
  if (b == null) return aviso("Haz clic donde quieres que termine el bloque y pega", true);
  const x = Object.assign({}, c, {id: id("mz"), desde: Math.max(0, b - largo), hasta: Math.min(totalCompases() * 16, b)});
  E.mzSel = x.id; E.trans = null;
  cambio((y) => ponerMezcla(y, x));
  pintar();
}
function mezclaEnTodosLosCambios() {
  const t = mzSel();
  if (!t) return;
  const largo = t.hasta - t.desde, cortes = inicioPartes().slice(1, E.arreglo.partes.length).map((c) => Math.round(c * 16));
  cambio((a) => { for (const c of cortes) if (c !== t.hasta) ponerMezcla(a, Object.assign({}, t, {id: id("mz"), desde: Math.max(0, c - largo), hasta: c})); });
  pintar(); aviso(`${nombreMz(t)} en los ${cortes.length} cambios de parte`);
}
function copiarMezcla() { E.copiaMz = Object.assign({}, mzSel()); E.copiaTrans = null; aviso("Bloque copiado: haz clic donde termina y Ctrl+V"); }
function borrarMezcla() {
  const x = E.mzSel;
  E.mzSel = null;
  cambio((a) => { a.mezcla = (a.mezcla || []).filter((y) => y.id !== x); });
  pintar();
}
function pintarMezcla(cuerpo, t) {
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const set = (k, v) => { cambio((a) => { const y = Object.assign(t, {[k]: v}); if (k === "tipo") { E.mzUltimo = v; const largo = (E.mzAntes = E.mzAntes || {});
    if (CORTAS_MZ[v]) { if (largo[y.id] === undefined) largo[y.id] = y.desde; y.desde = Math.max(largo[y.id], y.hasta - CORTAS_MZ[v]); }
    else if (largo[y.id] !== undefined) { y.desde = largo[y.id]; delete largo[y.id]; }   // vuelve a su largo de antes
    ponerMezcla(a, y); } }); pintar(); };
  const chips = (k, lista) => el("div", {className: "x-chips"}, lista.map(([v, n]) => boton(n, () => set(k, v), {"aria-pressed": t[k] === v ? "true" : "false"})));
  const propios = [];
  if (["suave", "meta"].includes(t.tipo)) propios.push(grupo("Sinte que cambia", el("div", {className: "x-chips"}, [boton("Con filtro (CC 74)", () => set("filtro", !t.filtro), {"aria-pressed": t.filtro ? "true" : "false"})])));
  if (["evolucion", "mutacion"].includes(t.tipo)) propios.push(grupo("Variante", el("div", {className: "ce-seed"}, [boton("←", () => set("seed", (t.seed + 65535) % 65536)), el("b", {textContent: hexSeed(t.seed)}), boton("→", () => set("seed", (t.seed + 1) % 65536))])));
  if (t.tipo === "mutacion") propios.push(grupo("Cuánto muta", chips("fuerza", [25, 50, 75, 100].map((n) => [n, `${n} %`]))));
  if (t.tipo === "scatter") propios.push(grupo("Pad de Scatter", el("select", {"aria-label": "Pad de Scatter", onchange: (ev) => set("pad", +ev.target.value)},
    Array.from({length: 16}, (_, k) => el("option", {value: k + 1, textContent: `Pad ${k + 1}`, selected: t.pad === k + 1})))));
  const fb = E.arreglo.filtro_bajo || E.arreglo.pistas.find((p) => p.id === "bajo") || {salida: E.salidas[0] || "", canal: 1};
  const setBajo = (k, v) => { cambio((a) => { a.filtro_bajo = {salida: fb.salida, canal: fb.canal, [k]: v}; }); pintar(); };
  if (t.tipo === "filtro") propios.push(
    grupo("El CC del bajo va a", el("div", {className: "x-chips"}, [
      el("select", {"aria-label": "Salida del filtro del bajo", onchange: (ev) => setBajo("salida", ev.target.value)},
        Array.from(new Set([...E.salidas, fb.salida])).map((x) => el("option", {value: x, textContent: x, selected: x === fb.salida}))),
      el("select", {"aria-label": "Canal del filtro del bajo", onchange: (ev) => setBajo("canal", +ev.target.value)},
        Array.from({length: 16}, (_, k) => el("option", {value: k + 1, textContent: `ch ${k + 1}`, selected: fb.canal === k + 1}))),
      boton("Probar bajo (2 s)", () => api("/api/estudio/probar_filtro", {salida: fb.salida, canal: fb.canal, cc: E.arreglo.filtro_bajo_cc ?? 80, reposo: E.arreglo.filtro_bajo_reposo ?? 64}).then(() => aviso(`CC ${E.arreglo.filtro_bajo_cc ?? 80} → ${fb.salida} ch ${fb.canal}: cerrado 2 s`)).catch((e) => aviso(e.message, true)))])));
  if (t.tipo === "filtro") propios.push(
    grupo("Tipo", chips("paso", [["bajos", "Pasa bajos"], ["altos", "Pasa altos (solo beat)"]])),
    grupo("Forma", chips("forma", FORMAS_FG)),
    grupo("Cuánto cierra", chips("fondo", [25, 50, 75, 100].map((n) => [n, `${n} %`]))),
    grupo("Qué filtra", el("div", {className: "x-chips"}, [["beat", "Beat (Circuit)"], ["bajo", "Bajo (MC-101)"]].map(([k, n]) => boton(n, () => set(k, !t[k]), {"aria-pressed": t[k] ? "true" : "false"})))),
    grupo("El bajo se filtra con", el("div", {className: "x-chips", title: AYUDA_FG}, [["Knob FILTER (CC 80)", 80, 64], ["MFX (CC 16)", 16, 0]].map(([n, cc, rep]) =>
      boton(n, () => { cambio((a) => { a.filtro_bajo_cc = cc; a.filtro_bajo_reposo = rep; }); pintar(); }, {"aria-pressed": (E.arreglo.filtro_bajo_cc ?? 80) === cc ? "true" : "false"})))),
    (E.arreglo.filtro_bajo_cc ?? 80) === 80 ? grupo("Neutro del knob", el("div", {className: "x-chips"}, [64, 127].map((v) =>
      boton(String(v), () => { cambio((a) => { a.filtro_bajo_reposo = v; }); pintar(); }, {"aria-pressed": (E.arreglo.filtro_bajo_reposo ?? 64) === v ? "true" : "false"})))) : el("span", {hidden: true}));
  cuerpo.append(el("div", {className: "ed-campos ancho"}, [
    grupo(`Mezcla · ${pasoTexto(t.desde)} → ${pasoTexto(t.hasta)} · ${largoTexto(t.hasta - t.desde)}`, el("div", {className: "x-chips"}, [boton("Cerrar (Esc)", () => { E.mzSel = null; pintar(); })])),
    ...MEZCLA.map(([titulo, lista]) => grupo(titulo, chips("tipo", lista.map(([k, n]) => [k, n])))),
    el("small", {className: "es-ayuda", textContent: INFO_MZ[t.tipo].d}),
    ...propios,
    grupo("Este bloque", el("div", {className: "x-chips"}, [
      boton("+ Otro efecto encima", () => agregarMezcla()),
      boton("Loop para oírlo", () => cambio((a) => { a.loop = {activo: true, desde: Math.max(0, Math.floor(t.desde / 16) - 2), hasta: Math.min(totalCompases(), Math.ceil(t.hasta / 16) + 4)}; })),
      boton("Copiar (Ctrl+C)", copiarMezcla),
      boton("En todos los cambios de parte", mezclaEnTodosLosCambios),
      boton("Borrar (Supr)", borrarMezcla)]))]));
}

// La franja «Tónica»: sus clips mandan la casa sin tocar los bloques de armonía.
const clipTonica = () => (E.arreglo.tonica || []).find((x) => x.id === E.tonSel);
const nombreDeSemis = (s) => E.notasNombres[(E.notasNombres.indexOf(E.arreglo.tema.tonica) + s + 12) % 12];
function panelTonica() {
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const sel = clipTonica(), total = totalCompases();
  const nuevo = E.tonNuevo || (E.tonNuevo = {notas: [0, -2, -7, -2], cada: 8, modo: "notas", acordes: false, anuncia: true});
  const r = sel || nuevo;
  // Lo que cambias vale al tiro para el clip elegido (y queda para el próximo).
  const set = (k, v) => { nuevo[k] = v; if (sel) cambio(() => { sel[k] = v; }); else pintar(); };
  // Dónde poner un clip: lo marcado (tramo arrastrado, si no las regiones elegidas, si no el loop), la parte o todo.
  const elegidas = E.arreglo.regiones.filter((x) => E.sels.has(x.id)), lp = E.arreglo.loop || {};
  const marcado = E.rango ? [Math.floor(E.rango.a / 16), Math.ceil(E.rango.b / 16)]
    : elegidas.length ? [Math.floor(Math.min(...elegidas.map((x) => x.desde)) / 16), Math.ceil(Math.max(...elegidas.map((x) => x.desde + x.pasos)) / 16)]
      : lp.activo ? [lp.desde, Math.min(total, lp.hasta)] : null;
  const pi = Math.min(E.parteSel ?? 0, E.arreglo.partes.length - 1), c0 = inicioPartes()[pi];
  const poner = (texto, tramo) => boton(tramo ? `${texto} · compases ${tramo[0] + 1}–${tramo[1]}` : `${texto}: nada`, () => {
    const x = Object.assign(JSON.parse(JSON.stringify(sel || nuevo)), {id: id("t"), desde: tramo[0], compases: tramo[1] - tramo[0], fase: 0});
    E.tonSel = x.id;
    cambio((a) => Partes.ponerTonica(a, x));
  }, {disabled: !tramo || tramo[1] <= tramo[0]});
  const leer = (texto) => {
    const pcs = leerNotas(texto);
    if (!pcs) return aviso("Escribe notas separadas por espacio, p. ej. E D A", true);
    set("notas", pcs.map((pc) => Partes.semisDe(pc, E.notasNombres.indexOf(E.arreglo.tema.tonica))));
  };
  const numero = (nombre, valor, k) => el("input", {type: "number", min: 1, max: total, value: valor, "aria-label": nombre, size: 4,
    onchange: (ev) => cambio((a) => {
      const v = Math.max(1, Math.round(+ev.target.value) || 1), x = Object.assign({}, sel);
      if (k === "desde") x.desde = Math.min(total, v) - 1; else x.compases = v;
      x.compases = Math.max(1, Math.min(x.compases, total - x.desde));
      Partes.ponerTonica(a, x);
    })});
  return el("div", {className: "arm-col", style: {order: sel ? -1 : 0}}, [   // con un clip elegido, el panel va primero
    el("div", {className: "arm-tit"}, [el("b", {textContent: sel ? `Tónica · compases ${sel.desde + 1}–${sel.desde + sel.compases}` : "Tónica"}),
      sel ? boton("Borrar  Supr", () => borrarTonica()) : null]),
    el("div", {className: "ed-campos ancho"}, [
      grupo("Poner en", el("div", {className: "x-chips"}, [
        poner("Lo marcado", marcado),
        poner(E.arreglo.partes[pi].nombre || `Parte ${pi + 1}`, [c0, c0 + E.arreglo.partes[pi].compases]),
        poner("Todo el tema", [0, total])])),
      grupo("Notas, en orden", el("div", {className: "x-chips"}, [
        el("input", {value: r.notas.map(nombreDeSemis).join(" "), size: 20, "aria-label": "Notas de la tónica", onchange: (ev) => leer(ev.target.value)})])),
      grupo("Para partir", el("select", {"aria-label": "Recorridos", onchange: (ev) => { if (ev.target.value !== "") leer(RECORRIDOS[+ev.target.value][1].map(notaDeGrado).join(" ")); }},
        [el("option", {value: "", textContent: "Elegir un recorrido…"}), ...RECORRIDOS.map(([n, g], k) => el("option", {value: k, textContent: `${n}: ${g.map(notaDeGrado).join(" ")}`}))])),
      grupo("Cambia cada", el("select", {"aria-label": "Cambia cada", onchange: (ev) => set("cada", +ev.target.value)},
        [...new Set([1, 2, 4, 8, 16, 32, r.cada])].sort((x, y) => x - y).map((n) => el("option", {value: n, textContent: n > 1 ? `${n} compases` : "1 compás", selected: r.cada === n})))),
      sel ? grupo("Desde el compás · largo", el("div", {className: "x-chips"}, [numero("Desde el compás", sel.desde + 1, "desde"), numero("Largo en compases", sel.compases, "compases")])) : null,
      grupo("Cómo suena", el("div", {className: "x-chips"}, [["notas", "Mismas notas", "Las secuencias no cambian; el bajo, el pad y los remates pasan a la nueva tónica"],
        ["transportar", "Transportando", "Todo se mueve a la nueva tónica"]].map(([v, n, t]) => boton(n, () => set("modo", v), {title: t, "aria-pressed": r.modo === v ? "true" : "false"})))),
      el("label", {className: "ce-fila", title: "Apagado: la progresión, el viaje, el giro y el tono de la armonía quedan en pausa mientras dura el clip"}, [
        el("input", {type: "checkbox", checked: r.acordes, onchange: (ev) => set("acordes", ev.target.checked)}), "Con acordes de la armonía"]),
      el("label", {className: "ce-fila", title: "El bajo llega por semitono, el pad se adelanta un tiempo y la batería hace un fill"}, [
        el("input", {type: "checkbox", checked: r.anuncia, onchange: (ev) => set("anuncia", ev.target.checked)}), "Anunciar cada cambio"])])]);
}
function borrarTonica() {
  const x = clipTonica();
  if (!x) return;
  E.tonSel = null;
  cambio((a) => { a.tonica = a.tonica.filter((y) => y.id !== x.id); });
}
// Los clips en su franja: clic elige, arrastrar mueve, el borde derecho alarga.
function pintarTonica(ancho) {
  const c = $("es-ton");
  c.style.width = ancho + "px";
  c.replaceChildren();
  for (const x of E.arreglo.tonica || []) {
    const n = el("div", {className: "es-bloque ton" + (E.tonSel === x.id ? " sel" : ""), style: {left: px(x.desde) + "px", width: (px(x.compases) - 2) + "px"},
      title: `Tónica cada ${x.cada} compases · ${x.modo === "notas" ? "mismas notas" : "transportando"}`}, [el("div", {className: "pborde"})]);
    for (let k = -((x.fase || 0) % x.cada); k < x.compases; k += x.cada) {
      const s = x.notas[Math.floor((k + (x.fase || 0)) / x.cada) % x.notas.length];
      n.append(el("span", {className: "es-casa", style: {left: px(Math.max(0, k)) + "px"}, textContent: nombreDeSemis(s)}));
    }
    n.addEventListener("pointerdown", (ev) => {
      ev.preventDefault();
      const borde = ev.target.classList.contains("pborde"), x0 = ev.clientX, total = totalCompases();
      let d = 0;
      const nuevo = () => borde ? Object.assign({}, x, {compases: Math.max(1, Math.min(total - x.desde, x.compases + d))})
        : Object.assign({}, x, {desde: Math.max(0, Math.min(total - x.compases, x.desde + d))});
      const mover = (e) => { d = Math.round((e.clientX - x0) / E.zoom); const y = nuevo(); n.style.left = px(y.desde) + "px"; n.style.width = (px(y.compases) - 2) + "px"; };
      const soltar = () => {
        window.removeEventListener("pointermove", mover); window.removeEventListener("pointerup", soltar);
        E.tonSel = x.id; E.tab = "armonia"; localStorage.setItem("estudio:tab", "armonia"); elegir([]); E.rango = null;
        const y = nuevo();
        if (y.desde !== x.desde || y.compases !== x.compases) cambio((a) => Partes.ponerTonica(a, y)); else pintar();
      };
      window.addEventListener("pointermove", mover); window.addEventListener("pointerup", soltar);
    });
    c.append(n);
  }
}
// Pads graves para psy: [nombre, progresión, escala].
const PADS_PROFUNDOS = [["Hipnótico", "i_bII", "frigio"], ["Con bajada", "drone_modal", "frigio"], ["Oriental", "i_bII_bVII_i", "frigio_dominante"]];
// Los controles de una armonía (la del tema o la de un bloque).
function controlesArmonia(b, set, bi) {
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const sel = (k, lista, nombre) => el("select", {onchange: (ev) => set(k, isNaN(+ev.target.value) || ev.target.value === "" ? ev.target.value : +ev.target.value)},
    lista.map((v) => el("option", {value: v, textContent: nombre ? nombre(v) : String(v), selected: String(b[k]) === String(v)})));
  return [
    grupo("Tónica y escala", el("div", {className: "x-chips"}, [sel("tonica", E.notasNombres), sel("escala", Object.keys(E.escalas), NOMBRE_ESCALA)])),
    grupo("Giro al cerrar la frase", el("div", {className: "x-chips"}, [
      sel("giro", ["", "bII", "bVI_bII", "bVII_bII", "tritono"], (v) => ({"": "Sin giro", bII: "♭II → i (cae un semitono)", bVI_bII: "♭VI → ♭II → i",
        bVII_bII: "♭VII → ♭II → i", tritono: "Tritono sin resolver"}[v])),
      ...[8, 16].map((n) => boton(`cada ${n}`, () => set("giro_cada", n), {"aria-pressed": (b.giro_cada || 8) === n ? "true" : "false",
        title: "El giro cae en el último compás (o los dos últimos) de cada frase de este largo"}))])),
    grupo("Quién manda (como en Yantra)", el("div", {className: "x-chips"}, [
      boton("El pad guía", () => set({modo: "progresion", guia: "pad"}), {"aria-pressed": b.modo === "progresion" && b.guia !== "solo" ? "true" : "false",
        title: "El pad toca la progresión y el bajo y los sintes se generan siguiendo cada acorde (si cambia, se rehacen solos)"}),
      boton("Solo el pad", () => set({modo: "progresion", guia: "solo"}), {"aria-pressed": b.modo === "progresion" && b.guia === "solo" ? "true" : "false",
        title: "Solo el pad cambia de acorde; el bajo y los sintes quedan en la tónica"}),
      boton("Viaje (el bajo conduce)", () => set({modo: "viaje"}), {"aria-pressed": b.modo === "viaje" ? "true" : "false"})])),
    b.modo === "viaje"
      ? grupo("Viaje", el("div", {className: "x-chips"}, [
        el("select", {"aria-label": "Viajes de Yantra", onchange: (ev) => { const v = (E.viajes || [])[+ev.target.value]; if (!v) return;
          set({viaje: v.viaje, cada: v.cada || b.cada, ...(E.formasPad.includes(v.pads) ? {forma: v.pads} : {}), ...(E.escalas[v.escala] ? {escala: v.escala} : {})}); }},
          [el("option", {value: "", textContent: "Elegir un viaje de Yantra…"}),
            ...(E.viajes || []).map((v, k) => el("option", {value: k, textContent: `${v.nombre} · ${v.camino || v.viaje} (${NOMBRE_ESCALA(v.escala)})`, selected: v.viaje === b.viaje && v.escala === b.escala}))]),
        el("input", {value: b.viaje, size: 10, title: "Camino del bajo en grados (0 = i, 1 = ♭II…)", onchange: (ev) => set("viaje", ev.target.value.trim() || "0")})]))
      : grupo("Progresión del pad", el("div", {className: "x-chips"}, [
        el("select", {"aria-label": "Progresión", className: "prog-sel", onchange: (ev) => set({progresion: ev.target.value, acordes: ""})},
          Object.keys(E.progresiones).map((k) => el("option", {value: k, textContent: nombreProg(k), selected: b.progresion === k}))),
        b.acordes ? boton("Volver a la progresión", () => set("acordes", ""), {title: "Quita los acordes cambiados a mano"}) : null])),
    grupo("Acordes" + (bi != null ? " (clic para cambiar uno)" : ""), el("div", {className: "x-chips"}, caminoBloque(b).map((g, k) => bi != null ? selectorAcorde(bi, k, g)
      : el("select", {className: "acorde-sel", onchange: (ev) => { const cam = caminoBloque(b); cam[k] = +ev.target.value; set(b.modo === "viaje" ? {viaje: cam.join(" ")} : {acordes: cam.join(" ")}); }},
        [0, 1, 2, 3, 4, 5, 6].map((x) => el("option", {value: x, textContent: romano(x), selected: ((g % 7) + 7) % 7 === x})))))),
    grupo("Cambia cada", sel("cada", [1, 2, 4, 8, 16], (n) => `${n} compás${n > 1 ? "es" : ""}`)),
    b.modo === "viaje" ? grupo("El pad en el viaje", sel("forma", E.formasPad || ["quintas"], (n) => ({quintas: "Quintas", sus2: "sus2", sus4: "sus4", triada: "Tríada", septima: "Séptima", menor_add9: "Menor add9", drone: "Drone (queda en la tónica)", mudos: "Mudo (no suena)"}[n] || n)))
      : grupo("Pad", el("div", {className: "x-chips"}, [
        el("select", {"aria-label": "Tipo de acorde", title: "Tipo de acorde", onchange: (ev) => set("acorde", ev.target.value)}, ACORDES_PAD.map(([v, n]) => el("option", {value: v, textContent: n, selected: b.acorde === v}))),
        el("select", {"aria-label": "Textura", title: "Textura", onchange: (ev) => set("textura", ev.target.value)},
          [["acordes", "Acordes"], ["nota", "Nota sola"], ["raiz_acorde", "Raíz + acorde"]].map(([v, n]) => el("option", {value: v, textContent: n, selected: b.textura === v}))),
        el("select", {"aria-label": "Pulso", title: "Sostenido o pulsado (golpes por compás)", onchange: (ev) => set("pulso", +ev.target.value)},
          [[0, "Sostenido"], [2, "Pulso 2"], [3, "Pulso 3"], [4, "Pulso 4"], [5, "Pulso 5"], [6, "Pulso 6"], [8, "Pulso 8"]].map(([v, n]) => el("option", {value: v, textContent: n, selected: (b.pulso || 0) === v}))),
        el("label", {className: "ce-fila", title: "Parte de la progresión y la va variando (como «Al azar» en la app)"}, [el("input", {type: "checkbox", checked: !!b.azar, onchange: (ev) => set("azar", ev.target.checked)}), "al azar"])])),
    b.modo === "viaje" ? null : grupo("Pads profundos", el("div", {className: "x-chips"}, [
      ...PADS_PROFUNDOS.map(([nombre, progresion, escala]) => boton(nombre, () => set({progresion, escala, acordes: "", cada: 8, acorde: "quintas", textura: "raiz_acorde", pulso: 0, azar: false, profundo: true, modo: "progresion"}),
        {"aria-pressed": b.profundo && b.progresion === progresion && b.escala === escala ? "true" : "false"})),
      el("label", {className: "ce-fila", title: "Voces juntas, una octava abajo, sin sorpresas ni suspensiones"}, [el("input", {type: "checkbox", checked: !!b.profundo, onchange: (ev) => set("profundo", ev.target.checked)}), "grave"])])),
    grupo(`Tono ${b.tono > 0 ? "+" : ""}${b.tono || 0} semitonos`, el("div", {className: "x-chips"}, [
      boton("−1", () => set("tono", Math.max(-12, (b.tono || 0) - 1))), boton("0", () => set("tono", 0)), boton("+1", () => set("tono", Math.min(12, (b.tono || 0) + 1)))]))];
}
// «Congelar»: el pad en vivo de un bloque pasa a ser un clip en la pista del pad (para editarlo a mano).
async function congelarPad(bi) {
  const b = E.arreglo.armonia[bi], pista = E.arreglo.pistas.find((p) => p.id === "pads");
  if (!b || !pista) return;
  try {
    const comp = Math.min(64, b.compases);
    const r = await api("/api/estudio/generar", {motor: "pads", compases: comp, ajustes: {acorde: b.acorde, textura: b.textura, pulso: b.pulso, azar: b.azar},
      seeds: [`P-${String(b.desde).padStart(4, "0")}`], armonia: b, desde_bloque: 0});
    const k = r.candidatas[0];
    if (!k) return;
    const cid = id("c"), rid = id("r");
    cambio((a) => {
      a.clips[cid] = Object.assign({}, k.clip, {nombre: `Pad · ${nombreProg(b.progresion).split(" · ")[0]}`, fav: false, familia: "", motor: "pads"});
      vaciar(b.desde * 16, (b.desde + b.compases) * 16, ["pads"]);
      a.regiones.push({id: rid, pista: "pads", clip: cid, desde: b.desde * 16, pasos: b.compases * 16, recorte: 0, transponer: 0, calla_fin: 0, silencios: []});
    });
    aviso("Pad congelado en un clip (bórralo para volver al pad en vivo)");
  } catch (e) { aviso(e.message, true); }
}

// --- Baterías (etapa 2 de la beta): la Circuit por MIDI, 4 Drums con su papel y su sample ---

const PAPELES_DRUM = [["bombo", "Bombo"], ["caja", "Caja"], ["hat", "Hat / shaker"], ["capa", "Capa (abierto, ride, perc)"]];
const NOTA_DRUM = [60, 62, 64, 65];
const ROLES_KIT = [...PAPELES_DRUM, ["shaker", "Shaker"], ["ride", "Ride"], ["perc", "Percusión"], ["perc2", "Percusión 2"], ["tom", "Tom"]];
const BAT = Object.assign({modo: "libreria", estilo: "psy", fill: "bombo", pasosFill: 8, densidad: 0.6, ghost: 0.5, caja: "firme",
  variacion: 0.4, cada: 4, swing: 0, humano: 0.3, soloCapas: true, energia: 4},
  JSON.parse(localStorage.getItem("estudio:bateria") || "{}"));
const guardarBat = () => localStorage.setItem("estudio:bateria", JSON.stringify(BAT));
const esBateria = (pid) => (E.arreglo.pistas.find((p) => p.id === pid) || {}).tipo === "bateria";
const nombreMuestra = (n) => n >= 0 ? `${n} · ${((E.muestras || []).find((m) => m[0] === n) || [n, "?"])[1]}` : "La que tenga";
function kitDe(p) {
  if (p.tipo === "samples") return slotsDe(p);
  if (p.tipo === "kit") return (p.filas || FILAS_KIT).map((f, k) => ({drum: k + 1, nota: f.nota, papel: f.papel, sample: -1, nombre: f.nombre}));
  return [0, 1, 2, 3].map((k) => ({drum: k + 1, nota: NOTA_DRUM[k], papel: (p.papeles || [])[k] || PAPELES_DRUM[k][0], sample: (p.samples || [])[k] ?? -1}));
}

function pintarGenerarBateria(cont, obj, p) {
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const rep = () => {
    guardarBat(); pintarEditor();
    // Con un beat sonando, mover un ajuste rehace las mismas opciones (mismas seeds por voz).
    if (P && P.bat && BAT.modo === "beat" && P.opciones.every((o) => o.seeds)) rehacerBat({mismas: P.opciones.map((o) => o.seeds)});
  };
  if (p.tipo === "kit" && BAT.modo === "libreria") BAT.modo = "beat";   // (la librería es de la Circuit)
  cont.append(grupo("Qué", el("div", {className: "x-chips"}, [
    p.tipo === "kit" ? null : boton("Librería", () => { BAT.modo = "libreria"; rep(); }, {"aria-pressed": BAT.modo === "libreria" ? "true" : "false"}),
    boton("Beat", () => { BAT.modo = "beat"; rep(); }, {"aria-pressed": BAT.modo === "beat" ? "true" : "false"}),
    boton("Fill (al final del tramo)", () => { BAT.modo = "fill"; rep(); }, {"aria-pressed": BAT.modo === "fill" ? "true" : "false"})])));
  if (BAT.modo === "libreria") {
    pintarLibreria(cont, obj, p);
    if (p.tipo === "samples") pintarSlots(cont, p); else pintarKit(cont, p);
    return;
  }
  if (BAT.modo === "beat") {
    cont.append(grupo("Estilo", el("select", {onchange: (ev) => { BAT.estilo = ev.target.value; rep(); }},
      Object.entries(E.beats || {}).map(([k, t]) => el("option", {value: k, textContent: t.split(":")[0], title: t, selected: BAT.estilo === k})))),
    grupo(`Hats ${Math.round(BAT.densidad * 100)} %`, el("input", {type: "range", min: 0, max: 100, value: Math.round(BAT.densidad * 100), onchange: (ev) => { BAT.densidad = ev.target.value / 100; rep(); }})),
    grupo(`Ghost notes ${Math.round(BAT.ghost * 100)} %`, el("input", {type: "range", min: 0, max: 100, value: Math.round(BAT.ghost * 100), onchange: (ev) => { BAT.ghost = ev.target.value / 100; rep(); }})),
    grupo("Caja", el("div", {className: "x-chips"}, [
      boton("Firme (2 y 4)", () => { BAT.caja = "firme"; rep(); }, {"aria-pressed": BAT.caja !== "ghosts" ? "true" : "false"}),
      boton("La lleva el Looper: solo ghosts", () => { BAT.caja = "ghosts"; rep(); }, {"aria-pressed": BAT.caja === "ghosts" ? "true" : "false",
        title: "La caja firme ya suena en el loop de la MC-101: acá van solo ghost notes (los fills y el carril FX usan la misma Drum)"})])),
    grupo(`Variación del bombo ${Math.round(BAT.variacion * 100)} %`, el("input", {type: "range", min: 0, max: 100, value: Math.round(BAT.variacion * 100),
      title: "El bombo sigue en las 4 negras: suma un pickup, un doble o un ghost, o desplaza un golpe 1-2 pasos al final de la frase",
      onchange: (ev) => { BAT.variacion = ev.target.value / 100; rep(); }})),
    grupo("Energía (capas)", el("div", {className: "x-chips"}, [[1, "1 · bombo"], [2, "2 · + hats"], [3, "3 · + caja y percusiones"], [4, "4 · + abierto y ride"]].map(([n, t]) =>
      boton(t, () => { BAT.energia = n; rep(); }, {"aria-pressed": BAT.energia === n ? "true" : "false"})))),
    grupo("Frase (dónde varía)", el("div", {className: "x-chips"}, [2, 4, 8].map((n) => boton(`${n} compases`, () => { BAT.cada = n; rep(); }, {"aria-pressed": BAT.cada === n ? "true" : "false"})))),
    grupo(`Swing ${Math.round(BAT.swing * 100)} %`, el("input", {type: "range", min: 0, max: 100, value: Math.round(BAT.swing * 100),
      title: "Solo hats, shaker y percusiones (las semicorcheas débiles): el bombo y la caja quedan en su lugar",
      onchange: (ev) => { BAT.swing = ev.target.value / 100; rep(); }})),
    grupo(`Fuerza humana ${Math.round(BAT.humano * 100)} %`, el("input", {type: "range", min: 0, max: 100, value: Math.round(BAT.humano * 100),
      onchange: (ev) => { BAT.humano = ev.target.value / 100; rep(); }})),
    pistaJunto(p) ? el("label", {className: "es-check", title: "Un solo beat en las dos máquinas, con las mismas seeds: la Circuit lleva bombo, caja, hats y capa; la MC-101 suma sus capas"}, [
      el("input", {type: "checkbox", checked: BAT.juntas !== false, onchange: (ev) => { BAT.juntas = ev.target.checked; guardarBat(); pintarEditor(); }}),
      `Circuit + MC-101 juntas (también en «${pistaJunto(p).nombre}»)`]) : null,
    p.tipo === "kit" ? el("label", {className: "es-check", title: "El bombo, la caja y los hats los toca la Circuit: el kit suma shaker, ride, percusiones y la capa"}, [
      el("input", {type: "checkbox", checked: BAT.soloCapas, onchange: (ev) => { BAT.soloCapas = ev.target.checked; rep(); }}), "Solo capas sobre la Circuit (sin bombo, caja ni hats)"]) : null);
  } else {
    cont.append(grupo("Fill", el("select", {onchange: (ev) => { BAT.fill = ev.target.value; rep(); }},
      Object.entries(E.fills || {}).map(([k, t]) => el("option", {value: k, textContent: t.split(":")[0], title: t, selected: BAT.fill === k})))),
    grupo("Largo", el("div", {className: "x-chips"}, [4, 6, 8, 12, 16].map((n) => boton(`${n} pasos`, () => { BAT.pasosFill = n; rep(); }, {"aria-pressed": BAT.pasosFill === n ? "true" : "false"})))),
    ["mezcla", "baterista"].includes(BAT.fill) ? el("label", {className: "es-check", title: "Al aceptar, un golpe en el carril FX en el uno siguiente (el sonido del carril FX: crash)"}, [
      el("input", {type: "checkbox", checked: BAT.crash !== false, onchange: (ev) => { BAT.crash = ev.target.checked; rep(); }}), "Vuelve con crash en el uno"]) : null,
    ["mezcla", "baterista"].includes(BAT.fill) ? grupo("Quién toca", el("div", {className: "x-chips"}, [["bombo", "Bombo"], ["caja", "Caja"], ["tom", "Toms (fila «Tom» del kit)"]].map(([v, t]) => {
      const vs = BAT.voces || ["bombo", "caja"];
      return boton(t, () => { BAT.voces = vs.includes(v) ? vs.filter((x) => x !== v) : [...vs, v]; rep(); }, {"aria-pressed": vs.includes(v) ? "true" : "false"});
    }))) : null);
  }
  const desc = BAT.modo === "beat" ? (E.beats || {})[BAT.estilo] : (E.fills || {})[BAT.fill];
  if (desc) cont.append(el("p", {className: "es-ayuda", textContent: desc}));
  if (BAT.modo === "beat") pintarVocesBeat(cont);
  if (p.tipo === "samples") {
    pintarSlots(cont, p);
    if (!obj && !P) cont.append(el("p", {className: "es-ayuda", textContent: "Marca un tramo en la pista de samples y Generar hace el fill o el rise con los slots de bombo y caja; los FX se ponen con «En el punto»."}));
    return;
  }
  if (p.tipo === "kit") pintarFilasKit(cont, p); else pintarKit(cont, p);
  if (!obj && !P) cont.append(el("p", {className: "es-ayuda", textContent: "Marca un tramo en la pista de batería y aprieta Generar."}));
}

function pintarKit(cont, p) {
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const bancos = E.bancos || {};
  cont.append(grupo("Pack cargado en la Circuit", el("select", {"aria-label": "Pack de la Circuit",
    onchange: (ev) => { cambio((a) => { a.banco = ev.target.value; }); E.muestras = (bancos[ev.target.value] || []).map((n, i) => [i, n]); pintarEditor(); }},
    Object.keys(bancos).map((k) => el("option", {value: k, textContent: k, selected: (E.arreglo.banco || E.bancoDefecto) === k})))));
  // El kit: qué papel y qué sample tiene cada Drum de la Circuit.
  cont.append(grupo("Kit de la Circuit (Drum: papel · sample)", el("div", {className: "kit"}, kitDe(p).map((d, k) => el("div", {className: "kit-fila"}, [
    el("b", {textContent: `D${d.drum}`}),
    el("select", {onchange: (ev) => cambio(() => { p.papeles = kitDe(p).map((x) => x.papel); p.papeles[k] = ev.target.value; })},
      PAPELES_DRUM.map(([v, t]) => el("option", {value: v, textContent: t, selected: d.papel === v}))),
    el("select", {onchange: (ev) => cambio(() => { p.samples = kitDe(p).map((x) => x.sample); p.samples[k] = parseInt(ev.target.value); })},
      [el("option", {value: -1, textContent: "La que tenga la Circuit", selected: d.sample < 0}),
        ...(E.muestras || []).map(([n, t]) => el("option", {value: n, textContent: `${n} · ${t}`, selected: d.sample === n}))]),
    el("button", {type: "button", textContent: "▶", title: `Tocar la Drum ${d.drum} en la Circuit ahora`,
      onclick: () => api("/api/estudio/probar_drum", {pista: p.id, drum: d.drum}).catch((e) => aviso(e.message, true))})])))));
  cont.append(el("p", {className: "es-ayuda", textContent: "Con ▶ oyes qué suena en cada Drum. El sample de cada Drum se elige en la Circuit (o en el proyecto que cargas con Components): la Circuit Tracks no acepta el cambio de sample por MIDI, así que aquí anota cuál tiene, para que el papel y los nombres calcen. Importante: en la Circuit usa un proyecto con los patrones de batería vacíos; si su patrón suena, se mezcla con el de Yantra y sus pasos con sample flip tapan el sample elegido."}));
}

// La otra pista de batería del beat: la Circuit ↔ el kit de la MC-101 (van juntas, con las mismas seeds).
function pistaJunto(p) {
  if (p.tipo === "bateria") return E.arreglo.pistas.find((x) => x.tipo === "kit") || null;
  if (p.tipo === "kit") return E.arreglo.pistas.find((x) => x.tipo === "bateria") || null;
  return null;
}

async function generarBateria(obj, p, seeds) {
  if (BAT.modo === "libreria" && p.tipo !== "kit") { if (E.lib === null) await cargarLib(); return probarLib(obj, p); }
  const papeles = kitDe(p).map((d) => d.papel);
  let a = obj.a, b = obj.b;
  if (BAT.modo === "fill") a = Math.max(obj.a, obj.b - BAT.pasosFill);
  const compases = Math.max(1, Math.ceil((b - a) / 16));
  const otra = BAT.modo === "beat" && BAT.juntas !== false ? pistaJunto(p) : null;
  const junto = !otra ? undefined : otra.tipo === "kit" ? {filas: otra.filas || FILAS_KIT, solo_capas: BAT.soloCapas}
    : {papeles: kitDe(otra).map((d) => d.papel)};
  try {
    const r = await api("/api/estudio/bateria", Object.assign({modo: BAT.modo, estilo: BAT.modo === "fill" ? BAT.fill : BAT.estilo, compases, pasos: b - a,
      papeles, densidad: BAT.densidad, ghost: BAT.ghost, caja: BAT.caja, cuantas: 8, samples: p.tipo === "samples", voces: BAT.voces || ["bombo", "caja"], crash: BAT.crash !== false,
      variacion: BAT.variacion, cada: BAT.cada, swing: BAT.swing, humano: BAT.humano, energia: BAT.energia || 4, solo_capas: p.tipo === "kit" && BAT.soloCapas,
      kit: p.tipo === "kit", filas: p.filas || FILAS_KIT, junto}, seeds || {}));
    const largo = (b - a) * 6;
    const ops = r.candidatas.map((k) => Object.assign(k.clip, {notas: k.clip.notas.filter((n) => n[0] < largo),
      junto: k.clip.junto && otra ? {pista: otra.id, notas: k.clip.junto.notas.filter((n) => n[0] < largo)} : null}));
    const i = P && P.bat && seeds && seeds.mismas ? P.i : 0;
    empezarPropuesta("generar", {pista: obj.pista, a, b}, ops);
    if (P) { P.bat = {obj, pista: p.id}; P.i = Math.min(i, P.opciones.length - 1); pintar(); }
  } catch (e) { aviso(e.message, true); }
}

// Seeds por voz del beat que suena en la propuesta: candado, «Variar» (8 versiones de esa voz) y 🎲 el resto.
function rehacerBat(seeds) {
  const q = P && P.bat;
  if (!q) return;
  const p = E.arreglo.pistas.find((x) => x.id === q.pista);
  if (p) generarBateria({pista: q.pista, a: q.obj.a, b: q.obj.b}, p, seeds);
}
function pintarVocesBeat(cont) {
  const o = P && P.bat ? P.opciones[P.i] : null;
  if (!o || !o.seeds) return;
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  BAT.candados = BAT.candados || [];
  const conKit = !!o.junto || (E.arreglo.pistas.find((x) => x.id === P.pista) || {}).tipo === "kit";
  const voces = [["bombo", "Bombo"], ["caja", "Caja y ghosts"], ["hats", "Hats"], ["capa", "Capa"],
    ...(conKit ? [["shaker", "Shaker"], ["ride", "Ride"], ["perc", "Percusiones"]] : [])];
  const libres = voces.map(([v]) => v).filter((v) => !BAT.candados.includes(v));
  cont.append(el("div", {className: "ed-grupo"}, [el("span", {textContent: `Voces del beat ${P.i + 1}/${P.opciones.length}${o.junto ? " · Circuit + MC-101" : ""}`}),
    el("div", {className: "kit"}, voces.map(([v, t]) => el("div", {className: "kit-fila"}, [
      el("label", {className: "es-check", title: "Candado: esta voz queda al tirar 🎲"}, [
        el("input", {type: "checkbox", checked: BAT.candados.includes(v), onchange: (ev) => {
          BAT.candados = ev.target.checked ? [...BAT.candados, v] : BAT.candados.filter((x) => x !== v); guardarBat(); pintarEditor(); }}), "🔒"]),
      el("b", {textContent: t, style: {minWidth: "110px"}}),
      el("code", {textContent: String(o.seeds[v] || "").slice(-6)}),
      boton("Variar", () => rehacerBat({base: o.seeds, variar: [v]}), {title: `8 versiones de ${t.toLowerCase()} (las demás voces quedan); ← → para recorrerlas`})]))),
    boton("🎲 Otras sin tocar los candados", () => rehacerBat({base: o.seeds, variar: libres}), {disabled: !libres.length})]));
}

// Notas de una batería: grilla de pasos por Drum. Clic = golpe, Alt + clic = acento, Shift + clic = ghost.
function pintarGrillaBateria(cuerpo, o, p) {
  const notas = P ? P.opciones[P.i].notas : notasEn(o.pista, o.a, o.b);
  const pasos = o.b - o.a, kit = kitDe(p);
  const hay = new Map();
  for (const n of notas) hay.set(`${Math.round(n[0] / 6)}:${n[1]}`, n[2]);
  const grilla = el("div", {className: "dgrid", style: {gridTemplateColumns: `110px repeat(${pasos}, minmax(14px, 1fr))`}});
  if (p.tipo === "bateria" || p.tipo === "kit") {   // el carril FX: golpes sueltos con su propio sample (crash, swell, zap…)
    const golpes = new Map((p.golpes || []).filter((g) => p.tipo !== "kit" || g[1] === FX.nota).map((g) => [g[0], g]));
    grilla.append(el("div", {className: "dnombre fx", title: "Golpes sueltos en la línea de tiempo", textContent: p.tipo === "kit" ? `FX · ${nombreFilaKit(p, FX.nota)}` : `FX · D${FX.drum}`}));
    for (let s = 0; s < pasos; s++) {
      const g = golpes.get(o.a + s);
      grilla.append(el("button", {type: "button", className: "dcel fx" + ((o.a + s) % 4 === 0 ? " tiempo" : "") + ((o.a + s) % 16 === 0 ? " compas" : "") + (g ? " on" : ""),
        title: g ? `${pasoTexto(o.a + s)} · D${g[1]}${g[4] ? ` · deja sonar ${g[4] / 16} c` : ""} (clic: quitar)` : `${pasoTexto(o.a + s)} · clic: golpe en la D${FX.drum}`,
        textContent: g ? "◆" : "", disabled: !!P, onclick: () => ponerGolpe(p, o.a + s)}));
    }
  }
  for (const d of [...kit].reverse()) {
    grilla.append(p.tipo === "samples"
      ? el("div", {className: "dnombre", title: `${d.sample} · ${d.papel}`, textContent: `${d.drum} · ${(d.sample || "—").replace(/\.wav$/i, "")}`})
      : p.tipo === "kit" ? el("div", {className: "dnombre", title: `nota ${d.nota}`, textContent: `${d.nombre} · ${d.nota}`})
      : el("div", {className: "dnombre", title: nombreMuestra(d.sample), textContent: `${(PAPELES_DRUM.find((x) => x[0] === d.papel) || ["", d.papel])[1].split(" ")[0]} · D${d.drum}`}));
    for (let s = 0; s < pasos; s++) {
      const v = hay.get(`${s}:${d.nota}`);
      const c = el("button", {type: "button", className: "dcel" + ((o.a + s) % 4 === 0 ? " tiempo" : "") + ((o.a + s) % 16 === 0 ? " compas" : ""),
        style: v ? {background: `rgba(185,166,255,${0.25 + v / 170})`} : {}, title: `${pasoTexto(o.a + s)}${v ? ` · fuerza ${v}` : ""}`,
        disabled: !!P, onclick: (ev) => tocarCelda(o, s, d.nota, v, ev.altKey ? 124 : ev.shiftKey ? 45 : 100)});
      grilla.append(c);
    }
  }
  const nom = el("input", {type: "text", placeholder: "nombre", maxLength: 80, style: {width: "180px"}, "aria-label": "Nombre del beat"});
  const tipo = el("select", {"aria-label": "Tipo"}, TIPOS_LIB.slice(1).map(([v, t]) => el("option", {value: v, textContent: t})));
  const ene = el("select", {"aria-label": "Energía"}, ["baja", "media", "alta"].map((v) => el("option", {value: v, textContent: `energía ${v}`, selected: v === "media"})));
  const fxPanel = p.tipo === "bateria" || p.tipo === "kit" ? panelFX(p) : null;
  cuerpo.append(el("div", {className: "ed-notas"}, [fxPanel, grilla,
    el("p", {className: "es-ayuda", textContent: "Clic pone o saca un golpe · Alt + clic: acento · Shift + clic: ghost note."}),
    P ? null : el("div", {className: "auto-fila"}, ["Guardar estos 2 compases en la librería:", nom, tipo, ene,
      el("button", {type: "button", textContent: "Guardar", onclick: () => guardarEnLib(o, p, nom.value.trim() || "Mi beat", tipo.value, ene.value)})])]));
}

// --- Carril FX de la batería: crash, swells, zaps… cada golpe con su sample, en cualquier paso. ---
const FX = Object.assign({drum: 2, sample: 40, vel: 120, deja: 16, nota: 49}, JSON.parse(localStorage.getItem("estudio:fx") || "{}"));
const nombreFilaKit = (p, nota) => ((p.filas || FILAS_KIT).find((f) => f.nota === nota) || {nombre: `nota ${nota}`}).nombre;
const guardarFX = () => localStorage.setItem("estudio:fx", JSON.stringify(FX));
function ponerGolpe(p, paso) {
  cambio(() => {
    const mismo = (g) => g[0] === paso && (p.tipo !== "kit" || g[1] === FX.nota);
    const hay = (p.golpes || []).find(mismo);
    p.golpes = (p.golpes || []).filter((g) => !mismo(g));
    if (!hay) p.golpes.push(p.tipo === "kit" ? [paso, FX.nota, 0, FX.vel, 0] : [paso, FX.drum, FX.sample, FX.vel, FX.deja]);
    p.golpes.sort((a, b) => a[0] - b[0]);
  });
  if (!(p.golpes || []).some((g) => g[0] === paso && (p.tipo !== "kit" || g[1] === FX.nota))) return;
  if (p.tipo === "kit") return api("/api/estudio/nota", {pista: p.id, nota: FX.nota, vel: FX.vel, ms: 400}).catch(() => {});
  api("/api/estudio/probar_drum", {pista: p.id, drum: FX.drum}).catch(() => {});
}
function panelFX(p) {
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  const rep = () => { guardarFX(); pintarEditor(); };
  const kit = kitDe(p);
  if (p.tipo === "kit") {
    if (!kit.some((d) => d.nota === FX.nota)) FX.nota = (kit.find((d) => /crash/i.test(d.nombre)) || kit[0] || {nota: 49}).nota;
    return el("div", {className: "fx-panel"}, [
      el("b", {textContent: "Carril FX"}),
      el("span", {className: "es-ayuda", textContent: "golpes sueltos en la línea de tiempo (clic en la fila FX de la grilla), con el sonido del kit que elijas"}),
      grupo("Sonido", el("select", {onchange: (ev) => { FX.nota = +ev.target.value; rep(); }},
        kit.map((d) => el("option", {value: d.nota, textContent: `${d.nombre} · ${d.nota}`, selected: FX.nota === d.nota})))),
      el("button", {type: "button", textContent: "▶", title: "Oírlo", onclick: () => api("/api/estudio/nota", {pista: p.id, nota: FX.nota, vel: FX.vel, ms: 400}).catch((e) => aviso(e.message, true))}),
      grupo("Fuerza", el("select", {onchange: (ev) => { FX.vel = +ev.target.value; rep(); }},
        [[127, "a fondo"], [110, "fuerte"], [90, "media"], [60, "suave"]].map(([v, t]) => el("option", {value: v, textContent: t, selected: FX.vel === v})))),
      el("button", {type: "button", textContent: "En el 1 de cada parte", title: "Este sonido al comienzo de cada parte del tema (menos la primera)", onclick: () => {
        const ini = inicioPartes().slice(1).map((c) => Math.round(c * 16));
        cambio(() => { p.golpes = (p.golpes || []).filter((g) => !(ini.includes(g[0]) && g[1] === FX.nota)).concat(ini.map((x) => [x, FX.nota, 0, FX.vel, 0])).sort((a, b) => a[0] - b[0]); });
        aviso(`${ini.length} golpes de ${nombreFilaKit(p, FX.nota)} puestos`);
      }}),
      (p.golpes || []).length ? el("button", {type: "button", textContent: `Quitar los ${p.golpes.length}`, onclick: () => cambio(() => { p.golpes = []; })}) : null]);
  }
  const caja = el("div", {className: "fx-panel"}, [
    el("b", {textContent: "Carril FX"}),
    el("span", {className: "es-ayuda", textContent: "golpes sueltos en la línea de tiempo (clic en la fila FX de la grilla); suena el sample que esa Drum tenga en la Circuit"}),
    grupo("Drum", el("select", {onchange: (ev) => { FX.drum = +ev.target.value; rep(); }},
      kit.map((d) => el("option", {value: d.drum, textContent: `D${d.drum} · ${(PAPELES_DRUM.find((x) => x[0] === d.papel) || ["", d.papel])[1].split(" ")[0]}`, selected: FX.drum === d.drum})))),
    el("button", {type: "button", textContent: "▶", title: "Oír esa Drum", onclick: () => api("/api/estudio/probar_drum", {pista: p.id, drum: FX.drum}).catch((e) => aviso(e.message, true))}),
    grupo("Fuerza", el("select", {onchange: (ev) => { FX.vel = +ev.target.value; rep(); }},
      [[127, "a fondo"], [110, "fuerte"], [90, "media"], [60, "suave"]].map(([v, t]) => el("option", {value: v, textContent: t, selected: FX.vel === v})))),
    grupo("Deja sonar", el("select", {title: "Calla los otros golpes de esa Drum para que la cola no se corte", onchange: (ev) => { FX.deja = +ev.target.value; rep(); }},
      [[0, "no (golpe corto)"], [4, "1 tiempo"], [8, "medio compás"], [16, "1 compás"], [32, "2 compases"]].map(([v, t]) => el("option", {value: v, textContent: t, selected: FX.deja === v})))),
    el("button", {type: "button", textContent: "En el 1 de cada parte", title: "Un golpe así al comienzo de cada parte del tema (menos la primera)", onclick: () => {
      const ini = inicioPartes().slice(1).map((c) => Math.round(c * 16));
      cambio(() => {
        p.golpes = (p.golpes || []).filter((g) => !ini.includes(g[0])).concat(ini.map((x) => [x, FX.drum, FX.sample, FX.vel, FX.deja])).sort((a, b) => a[0] - b[0]);
      });
      aviso(`${ini.length} golpes puestos`);
    }}),
    (p.golpes || []).length ? el("button", {type: "button", textContent: `Quitar los ${p.golpes.length}`, onclick: () => cambio(() => { p.golpes = []; })}) : null]);
  return caja;
}

function tocarCelda(o, s, nota, habia, vel) {
  const notas = notasEn(o.pista, o.a, o.b).filter((n) => !(Math.round(n[0] / 6) === s && n[1] === nota));
  if (!habia || (vel !== 100 && habia !== vel)) notas.push([s * 6, nota, vel, 3]);
  reemplazarTramo(o, notas.sort((x, y) => x[0] - y[0]), "Batería");
}

// Deja `notas` (pulsos desde o.a) como lo que suena en el tramo: si una región ocupa justo el tramo y
// su clip es solo suyo, lo cambia ahí mismo; si no, un clip nuevo en su lugar.
function reemplazarTramo(o, notas, nombre, extra) {
  const rb = regionBajo(o), madre = (rb && E.arreglo.clips[rb.clip]) || {};
  const largo = (o.b - o.a) * 6, compases = Math.ceil((o.b - o.a) / 16);
  if (rb && rb.desde === o.a && rb.pasos === o.b - o.a && !(rb.recorte || 0) && E.arreglo.regiones.filter((r) => r.clip === rb.clip).length === 1
      && madre.compases * 16 >= rb.pasos) {
    cambio(() => { madre.notas = notas.filter((n) => n[0] < largo); Object.assign(madre, extra || {}); });
    return;
  }
  const cid = id("c"), rid = id("r");
  cambio((a) => {
    a.clips[cid] = {nombre: madre.nombre || nombre, origen: madre.origen || "", motor: madre.motor || o.pista, parte: "", estilo: madre.estilo || "",
      seed: madre.seed || "", fav: false, familia: madre.familia || (rb ? rb.clip : ""), contexto: null, compases, notas: notas.filter((n) => n[0] < largo), ...(extra || {})};
    vaciar(o.a, o.b, [o.pista]);
    a.regiones.push({id: rid, pista: o.pista, clip: cid, desde: o.a, pasos: o.b - o.a, recorte: 0, transponer: 0, calla_fin: 0, silencios: []});
  });
  if (rb && E.sels.has(rb.id)) { E.sels = new Set([rid]); pintarEditor(); }
}

// Sidechain por velocidad: la pista baja su fuerza después de cada golpe de bombo de otra pista, más cuanto más fuerte el golpe.
function sidechainPista(p) {
  const sc = p.sidechain || (p.sidechain = {on: false, fuente: "", profundidad: 60, recuperacion: 4});
  const fuentes = E.arreglo.pistas.filter((q) => q !== p && (q.tipo === "bateria" || q.tipo === "kit"));
  const fila = el("label", {className: "antes", title: "Sidechain por velocidad de nota: cada golpe de bombo baja la fuerza de esta pista un momento (solo cambia la velocidad de sus notas; el sinte debe responder a la velocidad)"}, [
    el("input", {type: "checkbox", checked: !!sc.on, "aria-label": "Sidechain", onchange: (ev) => cambio(() => {
      sc.on = ev.target.checked;
      if (sc.on && !sc.fuente) sc.fuente = (fuentes.find((q) => q.tipo === "bateria") || fuentes[0] || {}).id || "";
    })}), "Sidechain del bombo"]);
  if (!sc.on) return fila;
  return el("div", {className: "antes"}, [fila,
    el("select", {"aria-label": "Fuente del sidechain", onchange: (ev) => cambio(() => { sc.fuente = ev.target.value; })},
      [el("option", {value: "", textContent: "—"}), ...fuentes.map((q) => el("option", {value: q.id, textContent: q.nombre, selected: q.id === sc.fuente}))]),
    el("label", {title: "Cuánto baja con un golpe fuerte"}, [`baja ${sc.profundidad} %`, el("input", {type: "range", min: 0, max: 100, step: 5, value: sc.profundidad,
      onchange: (ev) => cambio(() => { sc.profundidad = +ev.target.value; })})]),
    el("select", {"aria-label": "Recuperación", title: "En cuántos pasos vuelve a su fuerza", onchange: (ev) => cambio(() => { sc.recuperacion = +ev.target.value; })},
      [1, 2, 3, 4, 6, 8].map((n) => el("option", {value: n, textContent: `vuelve en ${n} pasos`, selected: sc.recuperacion === n})))]);
}

// --- Matriz de modulación de la pista: una fuente (LFO, golpe por nota, velocidad, azar) mueve un CC de la máquina.
// Se calcula en el Estudio y sale como CC. El filtro por nota en el ataque va con la fuente «Golpe por nota». ---
// Dibujito de lo que hace la fila (aproximado: la misma cuenta que el Estudio, sobre un tramo corto).
function curvaMod(f) {
  const W = 340, H = 34, N = 170, seudo = (k) => { const x = Math.sin(k * 127.1 + (f.semilla || 1) * 311.7) * 43758.5453; return (x - Math.floor(x)) * 2 - 1; };
  const k = f.cantidad / 100, vel = [127, 90, 110, 70, 120, 85, 100, 60];
  const peri = f.ritmo === "paso" ? Math.max(1, f.division * 6) : Math.max(1, f.compases * 96), vueltas = (i) => i / N * 96 / peri;
  let v;
  if (f.fuente === "lfo") {
    const ond = (x) => { const u = ((x % 1) + 1) % 1; return f.forma === "seno" ? Math.sin(2 * Math.PI * u) : f.forma === "triangulo" ? 1 - 4 * Math.abs(((u + 0.25) % 1) - 0.5)
      : f.forma === "diente" ? 2 * u - 1 : f.forma === "cuadrada" ? (u < 0.5 ? 1 : -1) : seudo(Math.floor(x)); };
    const tramo = f.ritmo === "paso" ? 1 : 2;
    v = (i) => f.centro + k * 63.5 * ond(f.ritmo === "paso" ? vueltas(i) : i / N * tramo + (f.fase || 0));
  } else if (f.fuente === "deriva") {
    const ds = (x) => { const a = Math.floor(x), u = x - a, w = u * u * (3 - 2 * u); return seudo(a) + (seudo(a + 1) - seudo(a)) * w; };
    v = (i) => f.centro + k * 63.5 * ds(f.ritmo === "paso" ? vueltas(i) : i / N * 3 + (f.fase || 0));
  } else if (f.fuente === "pasos") {
    v = (i) => f.centro + k * 127 * ((f.pasos || [])[Math.floor(i / N * 16)] || 0) / 100;
  } else if (f.fuente === "parte") {
    v = (i) => { const u = i / N, w = f.curva === "suave" ? u * u * (3 - 2 * u) : u; return f.centro + k * 127 * w; };
  } else if (f.fuente === "bombo") {
    const tau = Math.max(1, f.caida * 6 / 2.3);
    v = (i) => { const t = i / N * 96, dt = t - Math.floor(t / 24) * 24; return f.centro - k * 127 * 0.95 * Math.exp(-dt / tau); };
  } else {
    const tau = Math.max(1, f.caida * 6 / 2.3), paso = f.fuente === "nota" ? 24 : 12;
    v = (i) => { const t = i / N * 96, n = Math.floor(t / paso), dt = t - n * paso;
      return f.centro + (f.fuente === "nota" ? k * 127 * Math.exp(-dt / tau) : f.fuente === "velocidad" ? k * vel[n % 8] : k * 63.5 * seudo(n)); };
  }
  let d = "";
  for (let i = 0; i <= N; i++) d += `${i ? "L" : "M"}${(i / N * W).toFixed(1)} ${(H - 2 - Math.max(0, Math.min(127, v(i))) / 127 * (H - 4)).toFixed(1)}`;
  return el("div", {className: "mod-curva", innerHTML: `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" role="img" aria-label="Forma de la modulación"><path d="${d}" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>`});
}

const FUENTES_MOD = {lfo: "LFO", deriva: "Deriva (azar suave)", nota: "Golpe por nota", pasos: "Fila de pasos", parte: "Barrido por parte",
  bombo: "Bombea con el bombo", velocidad: "Velocidad", azar: "Azar por nota"};
const FORMAS_MOD = {seno: "Seno", triangulo: "Triángulo", diente: "Diente", cuadrada: "Cuadrada", azar: "Azar"};
const DIV_MOD = {0.5: "1/32", 1: "1/16", 1.5: "1/16 con puntillo", 2: "1/8", 3: "3/16", 4: "1/4", 6: "3/8", 8: "1/2", 12: "3/4", 16: "1 compás"};

const VISTA_MOD = {};
function matrizMod(p, m, maq, nueva) {
  const dest = maq.destinos;
  if (!dest.length) return el("div", {className: "antes", textContent: "Esta máquina no tiene destinos fijos: usa la lista."});
  const fuentes = Object.entries(FUENTES_MOD);
  const buscar = (fu, cc) => m.filas.findIndex((f) => f.fuente === fu && f.cc === cc);
  const celda = (fu, cc) => {
    const i = buscar(fu, cc), v = i >= 0 ? m.filas[i].cantidad : 0;
    const fondo = v > 0 ? `rgba(55,138,221,${0.15 + Math.abs(v) / 140})` : v < 0 ? `rgba(226,75,74,${0.15 + Math.abs(v) / 140})` : "transparent";
    return el("td", {style: {background: fondo, padding: "0"}}, [el("input", {type: "number", min: -100, max: 100, step: 5, value: v, "aria-label": `${FUENTES_MOD[fu]} a ${cc}`,
      title: "Cantidad (−100 a 100). 0 quita la modulación. Las demás opciones están en la lista", style: {width: "46px", background: "transparent", textAlign: "center", border: "0"},
      onchange: (ev) => {
        const n = Math.max(-100, Math.min(100, parseInt(ev.target.value) || 0));
        if (i < 0 && n !== 0 && m.filas.length >= 8) { ev.target.value = 0; return aviso("No caben: máximo 8 modulaciones por pista", true); }
        cambio(() => {
          if (i >= 0 && n === 0) m.filas.splice(i, 1);
          else if (i >= 0) m.filas[i].cantidad = n;
          else if (n !== 0) m.filas.push(nueva({fuente: fu, cc, cantidad: n}));
        });
      }})]);
  };
  const fuera = m.filas.filter((f) => !dest.some((d) => d[1] === f.cc)).length;
  return el("div", {className: "es-mod"}, [
    el("div", {style: {overflowX: "auto"}}, [el("table", {className: "mod-matriz"}, [
      el("thead", {}, [el("tr", {}, [el("th"), ...dest.map(([n]) => el("th", {textContent: n, style: {fontWeight: "400", fontSize: "10px", writingMode: "vertical-rl", maxHeight: "90px"}}))])]),
      el("tbody", {}, fuentes.map(([fu, nom]) => el("tr", {}, [el("th", {textContent: nom, style: {textAlign: "left", fontWeight: "400", fontSize: "11px", whiteSpace: "nowrap"}}),
        ...dest.map(([, cc]) => celda(fu, cc))])))])]),
    fuera ? el("div", {className: "antes", textContent: `${fuera} modulación(es) con otro CC solo se ven en la lista`}) : null]);
}

function modulacionPista(p) {
  const m = p.mod || (p.mod = {maquina: "libre", filas: []});
  const op = (E.opciones && E.opciones.modulacion) || {maquinas: {libre: {nombre: "Libre", destinos: []}}, compases: [1, 2, 4, 8], divisiones: [1, 2, 3, 4]};
  const maq = op.maquinas[m.maquina] || op.maquinas.libre;
  const cc = (re) => { const d = maq.destinos.find(([n]) => re.test(n)); return d ? d[1] : null; };
  const nueva = (extra) => Object.assign({on: true, fuente: "nota", forma: "seno", compases: 4, fase: 0, caida: 4, cc: (maq.destinos[0] || [0, 74])[1], centro: 40, cantidad: 60,
    semilla: 1 + m.filas.length, ritmo: "compases", division: 3, pasos: new Array(16).fill(0), curva: "suave", partes_tipo: "", fuente_pista: "", espejo_cc: -1, espejo_centro: 64}, extra);
  const corte = cc(/cutoff|frecuencia|cutoff/i), res = cc(/resonancia/i);
  const kicks = E.arreglo.pistas.filter((q) => q !== p && (q.tipo === "bateria" || q.tipo === "kit"));
  const ATAJOS = {
    desfase: ["LFOs desfasados (3 y 5 compases)", () => corte == null ? null : [nueva({fuente: "lfo", forma: "triangulo", compases: 3, cc: corte, centro: 64, cantidad: 30}),
      nueva({fuente: "lfo", forma: "seno", compases: 5, cc: corte, centro: 64, cantidad: 30, semilla: 2})]],
    tresdieciseis: ["Remolino 3/16 en el filtro", () => corte == null ? null : [nueva({fuente: "lfo", forma: "diente", ritmo: "paso", division: 3, cc: corte, centro: 60, cantidad: 35})]],
    agua: ["Filtro y resonancia al revés", () => corte == null || res == null ? null : [nueva({fuente: "lfo", forma: "seno", compases: 4, cc: corte, centro: 64, cantidad: 40, espejo_cc: res, espejo_centro: 70})]],
    deriva: ["Deriva lenta (respira)", () => corte == null ? null : [nueva({fuente: "deriva", compases: 2, cc: res != null ? res : corte, centro: 50, cantidad: 25})]],
    build: ["Build-up: el filtro sube en la parte", () => corte == null ? null : [nueva({fuente: "parte", partes_tipo: "build,subida,rise", cc: corte, centro: 30, cantidad: 70}),
      ...(cc(/LFO 1: velocidad|LFO: velocidad$/i) != null ? [nueva({fuente: "parte", partes_tipo: "build,subida,rise", cc: cc(/LFO 1: velocidad|LFO: velocidad$/i), centro: 20, cantidad: 60})] : [])]],
    bombea: ["Filtro que bombea con el bombo", () => corte == null || !kicks.length ? null : [nueva({fuente: "bombo", fuente_pista: (kicks.find((q) => q.tipo === "bateria") || kicks[0]).id, cc: corte, centro: 90, cantidad: 55, caida: 4})]],
    pan: ["Pan que se mueve", () => cc(/^pan$/i) == null ? null : [nueva({fuente: "lfo", forma: "seno", compases: 2, cc: cc(/^pan$/i), centro: 64, cantidad: 40})]],
    rodante: ["Acento de filtro (pasos 3 y 11)", () => corte == null ? null : [nueva({fuente: "pasos", cc: corte, centro: 35, cantidad: 80, pasos: [0, 0, 100, 0, 0, 0, 0, 0, 0, 0, 70, 0, 0, 0, 0, 0]})]]};
  const cab = el("div", {className: "antes", title: "Matriz de modulación: una fuente mueve un CC de la máquina (por ejemplo, el filtro en cada nota). Se suma a la automatización de ese CC"}, [
    el("span", {textContent: "Modulación"}),
    el("select", {"aria-label": "Máquina", onchange: (ev) => cambio(() => { m.maquina = ev.target.value; })},
      Object.entries(op.maquinas).map(([k, v]) => el("option", {value: k, textContent: v.nombre, selected: k === m.maquina}))),
    el("button", {type: "button", textContent: VISTA_MOD[p.id] === "matriz" ? "Lista" : "Matriz", title: "Cambiar entre lista y cuadrícula (fuentes × destinos)",
      onclick: () => cambio(() => { VISTA_MOD[p.id] = VISTA_MOD[p.id] === "matriz" ? "lista" : "matriz"; })}),
    el("button", {type: "button", textContent: "+", title: "Agregar una modulación", disabled: m.filas.length >= 8, onclick: () => cambio(() => { m.filas.push(nueva()); })}),
    el("select", {"aria-label": "Atajos", title: "Atajos psicodélicos: agregan las filas ya armadas para esta máquina", onchange: (ev) => {
      const k = ev.target.value; ev.target.value = ""; if (!k) return;
      const filas = ATAJOS[k][1]();
      if (!filas) return aviso("Esta máquina no tiene el destino que pide ese atajo (o falta un bombo): elige otra máquina o arma la fila a mano", true);
      if (m.filas.length + filas.length > 8) return aviso("No caben: máximo 8 modulaciones por pista", true);
      cambio(() => { m.filas.push(...filas); });
    }}, [el("option", {value: "", textContent: "Atajos…"}), ...Object.entries(ATAJOS).map(([k, v]) => el("option", {value: k, textContent: v[0]}))])]);
  if (VISTA_MOD[p.id] === "matriz") return el("div", {className: "es-mod"}, [cab, matrizMod(p, m, maq, nueva)]);
  if (!m.filas.length) return cab;
  const destSel = (f, campo, etiqueta) => maq.destinos.length
    ? el("select", {"aria-label": etiqueta, onchange: (ev) => cambio(() => { f[campo] = +ev.target.value; })},
        [...maq.destinos.map(([n, c]) => el("option", {value: c, textContent: n, selected: c === f[campo]})),
         maq.destinos.some((d) => d[1] === f[campo]) ? null : el("option", {value: f[campo], textContent: `CC ${f[campo]}`, selected: true})])
    : el("input", {type: "number", min: 0, max: 127, value: f[campo], title: "Número de CC", style: {width: "48px"},
        onchange: (ev) => cambio(() => { f[campo] = Math.max(0, Math.min(127, parseInt(ev.target.value) || 0)); })});
  return el("div", {className: "es-mod"}, [cab, ...m.filas.map((f, i) => {
    const vuelta = f.fuente === "lfo" || f.fuente === "deriva";
    return el("div", {className: "antes mod-fila"}, [
      el("input", {type: "checkbox", checked: !!f.on, "aria-label": "Activa", onchange: (ev) => cambio(() => { f.on = ev.target.checked; })}),
      el("select", {"aria-label": "Fuente", onchange: (ev) => cambio(() => { f.fuente = ev.target.value; })},
        Object.entries(FUENTES_MOD).map(([k, v]) => el("option", {value: k, textContent: v, selected: k === f.fuente}))),
      f.fuente === "lfo" ? el("select", {"aria-label": "Forma", onchange: (ev) => cambio(() => { f.forma = ev.target.value; })},
        Object.entries(FORMAS_MOD).map(([k, v]) => el("option", {value: k, textContent: v, selected: k === f.forma}))) : null,
      vuelta ? el("select", {"aria-label": "Medida", title: "Medir la vuelta en compases o en pasos (3/16 corre contra el bombo)", onchange: (ev) => cambio(() => { f.ritmo = ev.target.value; })},
        [["compases", "compases"], ["paso", "a paso"]].map(([k, v]) => el("option", {value: k, textContent: v, selected: k === (f.ritmo || "compases")}))) : null,
      vuelta && f.ritmo === "paso"
        ? el("select", {"aria-label": "División", onchange: (ev) => cambio(() => { f.division = +ev.target.value; })},
            (op.divisiones || [1, 2, 3, 4]).map((n) => el("option", {value: n, textContent: DIV_MOD[n] || `${n} pasos`, selected: n === f.division})))
        : vuelta ? el("select", {"aria-label": "Compases por vuelta", title: "Cuántos compases dura una vuelta (en el azar, cuánto dura cada valor)", onchange: (ev) => cambio(() => { f.compases = +ev.target.value; })},
            op.compases.map((n) => el("option", {value: n, textContent: `${n} comp`, selected: n === f.compases}))) : null,
      f.fuente === "nota" || f.fuente === "bombo" ? el("select", {"aria-label": "Caída", title: "En cuántos pasos cierra el golpe", onchange: (ev) => cambio(() => { f.caida = +ev.target.value; })},
        [1, 2, 3, 4, 6, 8, 12, 16, 32].map((n) => el("option", {value: n, textContent: `cae en ${n}`, selected: n === f.caida}))) : null,
      f.fuente === "bombo" ? el("select", {"aria-label": "Pista del bombo", onchange: (ev) => cambio(() => { f.fuente_pista = ev.target.value; })},
        [el("option", {value: "", textContent: "—"}), ...kicks.map((q) => el("option", {value: q.id, textContent: q.nombre, selected: q.id === f.fuente_pista}))]) : null,
      f.fuente === "parte" ? el("select", {"aria-label": "Curva", onchange: (ev) => cambio(() => { f.curva = ev.target.value; })},
        [["suave", "suave"], ["lineal", "lineal"]].map(([k, v]) => el("option", {value: k, textContent: v, selected: k === f.curva}))) : null,
      f.fuente === "parte" ? el("input", {type: "text", value: f.partes_tipo || "", placeholder: "todas las partes", title: "Solo en las partes cuyo tipo diga esto (separa con comas: build,subida)", style: {width: "96px"},
        onchange: (ev) => cambio(() => { f.partes_tipo = ev.target.value.slice(0, 60); })}) : null,
      destSel(f, "cc", "Destino"),
      f.fuente === "pasos" ? el("div", {className: "mod-pasos", title: "Un valor por paso del compás (arriba abre, abajo cierra)"},
        (f.pasos || new Array(16).fill(0)).map((x, k) => el("input", {type: "range", min: -100, max: 100, step: 10, value: x, "aria-label": `Paso ${k + 1}`,
          onchange: (ev) => cambio(() => { if (!f.pasos) f.pasos = new Array(16).fill(0); f.pasos[k] = +ev.target.value; })}))) : null,
      el("label", {title: "Valor del CC en reposo (si ese CC tiene automatización, se usa su curva)"}, [`base ${f.centro}`, el("input", {type: "range", min: 0, max: 127, value: f.centro,
        onchange: (ev) => cambio(() => { f.centro = +ev.target.value; })})]),
      el("label", {title: "Cuánto mueve; negativo lo invierte"}, [`${f.cantidad} %`, el("input", {type: "range", min: -100, max: 100, step: 5, value: f.cantidad,
        onchange: (ev) => cambio(() => { f.cantidad = +ev.target.value; })})]),
      el("label", {title: "Espejo: el mismo movimiento al revés en otro CC (el filtro abre y la resonancia cierra)"}, [
        el("input", {type: "checkbox", checked: (f.espejo_cc ?? -1) >= 0, onchange: (ev) => cambio(() => { f.espejo_cc = ev.target.checked ? ((maq.destinos.find((d) => d[1] !== f.cc) || [0, 71])[1]) : -1; })}), "espejo"]),
      (f.espejo_cc ?? -1) >= 0 ? destSel(f, "espejo_cc", "Destino del espejo") : null,
      (f.espejo_cc ?? -1) >= 0 ? el("label", {title: "Valor en reposo del espejo"}, [`base ${f.espejo_centro}`, el("input", {type: "range", min: 0, max: 127, value: f.espejo_centro,
        onchange: (ev) => cambio(() => { f.espejo_centro = +ev.target.value; })})]) : null,
      el("button", {type: "button", textContent: "×", title: "Quitar", onclick: () => cambio(() => { m.filas.splice(i, 1); })}),
      curvaMod(f)]);
  })]);
}

// --- Giro del clip: el mismo motivo transformado para la parte siguiente. Es un clip nuevo, de la familia
// del clip madre (queda atado a él en el banco); la región original no se toca. ---
const GIROS = {
  otra: ["Otra cara", {que: ["notas", "ritmo", "octava"], intensidad: 0.55}, "cambia notas, ritmo y octava; se reconoce el motivo"],
  aire: ["Más aire", {que: ["ritmo", "largos"], intensidad: 0.45, densidad: "menos", largo: "largas"}, "menos notas y más largas; quedan la raíz y el primer tiempo"],
  empuje: ["Más empuje", {que: ["ritmo", "octava", "acentos"], intensidad: 0.5, densidad: "mas", largo: "cortas"}, "más notas, más cortas y con acentos; sube de octava"],
  contra: ["Contratiempo", {que: ["ritmo"], intensidad: 0.6, ritmo: "contra"}, "el mismo dibujo corrido a contratiempo"]};
const GIRO = {tipo: "otra"};
async function giroClip(f) {
  if (!f || !f.clip || !f.clip.notas.length) return aviso("Elige una región con un clip que tenga notas", true);
  const r = E.arreglo.regiones.find((x) => x.id === f.rid), parte = inicioPartes();
  const k = parte.findIndex((c, i) => r.desde < (parte[i + 1] ?? Infinity) * 16);
  const sig = k >= 0 ? parte[k + 1] : undefined;
  if (sig == null) return aviso("Esta es la última parte: no hay una siguiente para el giro", true);
  const dest = sig * 16, largoParte = E.arreglo.partes[k + 1].compases * 16;
  const bq = bloqueEn(dest) || bloqueEn(r.desde);
  const seed = nuevaSeedPincel();
  const datos = {notas: f.clip.notas, compases: f.nb, seed, cuantas: 1, opciones: GIROS[GIRO.tipo][1]};
  if (bq) Object.assign(datos, {tonica: bq.tonica, escala: bq.escala});
  const res = await api("/api/estudio/mutar", datos);
  const cand = res && res.candidatas && res.candidatas[0];
  if (!cand) return aviso("No salió un giro distinto: prueba otro tipo", true);
  const cid = id("c"), pasos = Math.min(r.pasos, largoParte);
  const libre = !E.arreglo.regiones.some((x) => x.pista === r.pista && x.desde < dest + pasos && x.desde + x.pasos > dest);
  cambio((a) => {
    const madre = a.clips[f.cid];
    a.clips[cid] = Object.assign(JSON.parse(JSON.stringify(madre)), {nombre: `${madre.nombre} · ${GIROS[GIRO.tipo][0].toLowerCase()}`, fav: false,
      familia: madre.familia || f.cid, notas: cand.notas, mods: [], tarjetas: [], gen: undefined, seed: `${madre.seed || ""}${madre.seed ? "·" : ""}${seed}`});
    if (libre) a.regiones.push({id: id("r"), pista: r.pista, clip: cid, desde: dest, pasos, recorte: 0, transponer: r.transponer || 0, calla_fin: 0, silencios: []});
  });
  aviso(libre ? `Giro «${GIROS[GIRO.tipo][0]}» en la parte siguiente (clip de la misma familia). Ctrl+Z vuelve`
    : `Giro «${GIROS[GIRO.tipo][0]}» guardado en el banco como variante: la parte siguiente ya tiene algo en esa pista`);
  pintar();
}

// --- Explorador de mutaciones (etapa 7, como el mockup): frase por compases, células con su
// transposición, pinceles con seed, contexto del tema y mutaciones del compás elegido. ---

const QUE_EX = [["notas", "Notas"], ["ritmo", "Ritmo"], ["octava", "Octava"], ["largos", "Largos"], ["acentos", "Acentos"], ["slides", "Slides"]];
const PINCELES = [["lapiz", "Lápiz"], ["contorno", "Contorno"], ["mutar", "Mutar zona"], ["densidad", "Densidad"], ["largos", "Largos"], ["acentos", "Acentos"]];
const EX = Object.assign({compas: 0, desde: "anterior", pincel: "contorno", paso: "gr", remate: true, candado: false, cands: [], tocando: false},
  JSON.parse(localStorage.getItem("estudio:explorador") || "{}"), {cands: [], tocando: false, candado: false});
EX.seedPincel = EX.seedPincel || nuevaSeedPincel();
const guardarEX = () => localStorage.setItem("estudio:explorador", JSON.stringify({compas: EX.compas, desde: EX.desde, pincel: EX.pincel, paso: EX.paso, remate: EX.remate, seedPincel: EX.seedPincel}));
function nuevaSeedPincel() { return `b-${Math.floor(Math.random() * 900 + 100)}`; }

// El clip que se edita: el de la región elegida (todo el clip, como en Ableton). El editor nunca
// toca la línea de tiempo: cambia el clip y la región lo sigue tocando donde está.
function fraseActual() {
  const rs = elegidas();
  const r = P && P.enLugar ? E.arreglo.regiones.find((x) => x.id === P.enLugar.rid) : (rs.length === 1 && !esLoop(rs[0]) ? rs[0] : null);
  if (!r) return null;
  const p = E.arreglo.pistas.find((x) => x.id === r.pista), clip = E.arreglo.clips[r.clip];
  if (!p || p.tipo !== "notas" || !clip) return null;
  const nb = Math.max(1, clip.compases);
  const f = {o: {pista: r.pista, a: r.desde, b: r.desde + r.pasos, region: r}, p, nb, notas: clip.notas, celulas: [], clip, cid: r.clip, rid: r.id};
  if (P && P.enLugar) { f.notas = P.opciones[P.i].notas; f.propuesta = true; }
  return f;
}

// Deja las notas en el clip. Si otras regiones usan el mismo clip, esta región pasa a tener su propia
// copia (editar una región duplicada no cambia las otras).
function ponerFrase(f, notas, extra) {
  const L = f.nb * TPC;
  const limpias = notas.filter((n) => n[0] >= 0 && n[0] < L).map((n) => n.slice()).sort((x, y) => x[0] - y[0] || x[1] - y[1]);
  cambio((a) => {
    let cid = f.cid;
    const reg = a.regiones.find((r) => r.id === f.rid);
    if (reg && reg.clip !== cid) cid = reg.clip;
    if (reg && a.regiones.filter((r) => r.clip === cid).length > 1) {
      const nuevo = id("c");
      a.clips[nuevo] = Object.assign(JSON.parse(JSON.stringify(a.clips[cid])), {fav: false, familia: cid});
      reg.clip = cid = nuevo;
    }
    a.clips[cid].notas = limpias;
    if (extra && !Array.isArray(extra)) Object.assign(a.clips[cid], extra);
  });
  if (EX.tocando) tocarFrase(true);
}

const enCompas = (notas, k) => notas.filter((n) => Math.floor(n[0] / TPC) === k).map(([t, n, v, d]) => [t - k * TPC, n, v, Math.min(d, (k + 1) * TPC - t)]);
const sinCompas = (notas, k) => notas.filter((n) => Math.floor(n[0] / TPC) !== k);
const conCompas = (notas, k, nuevas) => sinCompas(notas, k).concat(nuevas.map(([t, n, v, d]) => [t + k * TPC, n, v, d])).sort((x, y) => x[0] - y[0]);

async function tocarFrase(si) {
  const f = fraseActual();
  EX.tocando = !!si && !!f;
  try {
    if (EX.tocando) {
      let datos = {pista: f.o.pista, desde: f.o.a, pasos: f.o.b - f.o.a, notas: efectivas(f), compases: f.nb, loop: true};
      if (CE.rango && E.tab === "secuencia") {   // solo los compases elegidos en la regla del clip
        const [a, b] = CE.rango;
        datos = Object.assign(datos, {desde: f.o.a + a / 6, pasos: (b - a) / 6, compases: (b - a) / TPC,
          notas: datos.notas.filter((n) => n[0] >= a && n[0] < b).map(([t, n, v, d]) => [t - a, n, v, d])});
      }
      const r = await api("/api/estudio/escuchar", datos);
      if (!r.activo) aviso("Prende «Modo Estudio» para oír la frase en las máquinas", true);
    } else await api("/api/estudio/escuchar", {});
  } catch (e) { aviso(e.message, true); }
  if (E.tab === "secuencia") pintarEditor();
}

function conTema() {
  const f = fraseActual();
  if (!f) return;
  tocarFrase(false);
  cambio((a) => { a.loop = {activo: true, desde: Math.floor(f.o.a / 16), hasta: Math.floor(f.o.a / 16) + f.nb}; });
  aviso("Suena el tema con la frase (loop en sus compases)");
}

function largoFrase(n) {
  const f = fraseActual();
  if (!f || f.propuesta) return;
  // Alargar repite el último compás (después lo editas o mutas); acortar deja los primeros.
  let notas = f.notas.filter((x) => x[0] < n * TPC);
  for (let k = f.nb; k < n; k++) notas = notas.concat(enCompas(f.notas, f.nb - 1).map(([t, m, v, d]) => [t + k * TPC, m, v, d]));
  const c = clipPropio(f);
  if (!c) return;
  cambio(() => { c.compases = n; c.notas = notas; });
  if (f.o.b - f.o.a < n * 16) aviso(`El clip dura ${n} compases; la región en la pista sigue igual (alárgala desde su borde para oírlo entero)`);
  pintarEditor();
}

function moverCelula(f, k, delta) {
  if (!delta) return;
  const esc = escalaDe(bloqueEn(f.o.a + k * 16));
  const tr = (n) => EX.paso === "gr" ? porGrados(n, delta, esc) : EX.paso === "st" ? n + delta : n + 12 * delta;
  const notas = f.notas.map(([t, n, v, d]) => [t, Math.floor(t / TPC) === k ? Math.max(0, Math.min(127, tr(n))) : n, v, d]);
  const celulas = f.celulas.map((c, j) => j === k ? Object.assign({}, c, {tr: (c.u === EX.paso ? c.tr : 0) + delta, u: EX.paso}) : c);
  ponerFrase(f, notas, celulas);
}

function cambiarCelulas(f, a, b) {
  if (a === b) return;
  const ca = enCompas(f.notas, a), cb = enCompas(f.notas, b);
  const notas = conCompas(conCompas(f.notas, a, cb), b, ca);
  const celulas = f.celulas.slice();
  [celulas[a], celulas[b]] = [celulas[b], celulas[a]];
  ponerFrase(f, notas, celulas);
  EX.compas = b;
}

async function mutacionesCompas(otras) {
  const f = fraseActual();
  if (!f) return;
  const k = Math.min(EX.compas, f.nb - 1);
  const madre = f.celulas.findIndex((c) => c.etq === "Madre");
  const desde = EX.desde === "madre" || k === 0 ? Math.max(0, madre) : k - 1;
  const base = enCompas(f.notas, desde);
  if (!base.length) { EX.cands = []; pintarEditor(); return aviso(`El compás ${desde + 1} no tiene notas para mutar`, true); }
  const bq = bloqueEn(f.o.a + k * 16) || {};
  const fijos = [...(EX.fijos || [])].filter((s) => Math.floor(s / 16) === k).map((s) => s % 16);
  const opciones = Object.assign({}, VAR, {remate: EX.remate && k === f.nb - 1, pasos_fijos: fijos});
  try {
    const r = await api("/api/estudio/mutar", {notas: base, compases: 1, opciones, cuantas: 8, tonica: bq.tonica, escala: bq.escala});
    EX.cands = r.candidatas.map((c, i) => Object.assign(c, {i, desde, k, que: queCambio(base, c.notas)}));
  } catch (e) { aviso(e.message, true); }
  if (otras) aviso("Otras 8");
  pintarEditor();
}

function queCambio(a, b) {
  const res = [];
  const ta = a.map((x) => x[0]).join(), tb = b.map((x) => x[0]).join();
  const na = a.map((x) => x[1] % 12).join(), nb = b.map((x) => x[1] % 12).join();
  if (na !== nb) res.push("notas");
  if (ta !== tb) res.push("ritmo");
  if (a.some((x, i) => b[i] && b[i][0] === x[0] && Math.abs(b[i][1] - x[1]) === 12)) res.push("octava");
  if (a.map((x) => x[3]).join() !== b.map((x) => x[3]).join()) res.push("largos");
  if (a.map((x) => x[2]).join() !== b.map((x) => x[2]).join() && !res.length) res.push("acentos");
  return res.length > 2 ? "todo" : res.join(" + ") || "igual";
}
const textoDist = (d) => d < 0.25 ? "muy cerca" : d < 0.45 ? "cerca" : d < 0.65 ? "media" : "lejana";

function ponerMutacion(c) {
  const f = fraseActual();
  if (!f) return;
  const k = c.k;
  const etqDesde = f.celulas[c.desde] ? f.celulas[c.desde].etq : "Madre";
  const etq = etqDesde === "Madre" ? `M${c.i + 1}` : `${etqDesde}.${c.i + 1}`;
  const celulas = f.celulas.map((x, j) => j === k ? {etq, tr: 0, u: "gr"} : x);
  ponerFrase(f, conCompas(f.notas, k, c.notas), celulas);
  EX.puesta = c.seed;
  pintarEditor();
}

async function aplicarPincel(f, tipo, zona, params, seed) {
  const bq = bloqueEn(f.o.a) || {};
  try {
    const r = await api("/api/estudio/pincel", {notas: f.notas, compases: f.nb, tipo, zona, seed: seed || EX.seedPincel, params, opciones: VAR,
      tonica: bq.tonica, escala: bq.escala});
    EX.trazo = {tipo, zona, params};
    ponerFrase(f, r.notas, f.celulas);
    pintarEditor();
  } catch (e) { aviso(e.message, true); }
}

function otraSeedPincel() {
  EX.seedPincel = nuevaSeedPincel(); guardarEX();
  const f = fraseActual();
  if (EX.trazo && f) { deshacer(); const g = fraseActual(); aplicarPincel(g, EX.trazo.tipo, EX.trazo.zona, EX.trazo.params); }
  else pintarEditor();
}

// Dónde termina la parte (escena) dentro de la frase, y la zona del fill (8 pasos antes).
function finEscena(f) {
  const cortes = inicioPartes().map((c) => c * 16);
  const fin = f.o.a + f.nb * 16;
  const c = cortes.find((x) => x > f.o.a && x <= fin);
  if (c == null) return null;
  const k = cortes.indexOf(c);
  return {paso: c - f.o.a, parte: k, fill: Math.max(0, c - f.o.a - 8), pasa: c < fin};
}

function pintarTabExplorar(cuerpo) {
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const f = fraseActual();
  const ladoGenerar = () => {
    const gen = el("div", {className: "ex-gen"});
    pintarGenerar(gen, objetivo());
    return [el("div", {className: "ex-tit", textContent: "Generar (G)"}), gen];
  };
  if (!f) {
    cuerpo.append(el("div", {className: "ex"}, [
      el("div", {className: "ex-main"}, [el("p", {className: "es-ayuda", textContent: "Haz clic en una pista (o elige una región, o marca un tramo) y aprieta G: llena la escena con una secuencia nueva (← → para escuchar opciones, Enter para dejarla). Después la editas aquí: lápiz, pinceles, mutar un compás o toda la frase."})]),
      el("aside", {className: "ex-lado"}, ladoGenerar())]));
    return;
  }
  if (EX.compas >= f.nb) EX.compas = f.nb - 1;
  const fe = finEscena(f);
  const wrap = el("div", {className: "ex"});
  const main = el("div", {className: "ex-main"});
  if (f.propuesta) {
    main.append(el("div", {className: "ex-prop"}, [
      el("b", {textContent: `${P.tipo === "variar" ? "Mutando toda la frase" : "Generando"}: opción ${P.i + 1} de ${P.opciones.length}`}),
      el("span", {textContent: P.opciones[P.i].nombre || ""}),
      boton("←", () => moverPropuesta(-1)), boton("→", () => moverPropuesta(1)),
      el("button", {type: "button", className: "es-primario", textContent: "Dejar esta (Enter)", onclick: aceptarPropuesta}),
      boton("Cancelar (Esc)", terminarPropuesta)]));
  }
  // Cabecera
  main.append(el("div", {className: "ex-cab"}, [
    el("b", {textContent: "Frase en construcción"}),
    el("span", {className: "es-ayuda", textContent: `${f.p.nombre} · ${f.p.salida} · ${f.nb} compases`}),
    el("span", {className: "ex-largo"}, ["Largo:", ...[1, 2, 4, 8, 16, 32].map((n) => boton(String(n), () => largoFrase(n), {"aria-pressed": f.nb === n ? "true" : "false"}))]),
    el("button", {type: "button", textContent: "Generar nueva (G)", title: "8 secuencias nuevas para toda la frase: ← → y Enter", onclick: () => generarAqui()}),
    el("button", {type: "button", textContent: "Mutar toda (V)", title: "8 mutaciones de toda la frase con lo elegido a la derecha: ← → y Enter", onclick: () => variarAqui()}),
    el("button", {type: "button", className: EX.tocando ? "es-primario" : "", textContent: EX.tocando ? "■ Parar frase" : "▶ Play frase", onclick: () => tocarFrase(!EX.tocando)}),
    boton("Escuchar con el tema", conTema)]));
  // Contexto: mini mapa del tema y carriles de las otras pistas.
  main.append(contextoFrase(f, fe));
  // Células
  main.append(el("div", {className: "ex-celulas"}, f.celulas.map((c, k) => {
    const n = el("div", {className: "ex-celula" + (k === EX.compas ? " sel" : "") + (c.etq === "Madre" ? " madre" : "") + (EX.remate && k === f.nb - 1 ? " remate" : ""),
      title: "Clic: elegir · arrastrar arriba/abajo: transponer sin mutar · a los lados: reordenar"}, [
      el("b", {textContent: `c${k + 1}`}), el("span", {textContent: k === EX.compas && EX.cands.length && !EX.puesta ? "eligiendo…" : c.etq}),
      el("i", {textContent: c.tr ? `${c.tr > 0 ? "+" : ""}${c.tr} ${c.u}` : (EX.remate && k === f.nb - 1 ? "remate" : "0")})]);
    n.addEventListener("pointerdown", (ev) => arrastrarCelula(ev, f, k, n));
    return n;
  })));
  // Pinceles
  main.append(el("div", {className: "ex-pinceles"}, [
    el("span", {className: "es-ayuda", textContent: "Pinceles:"}),
    ...PINCELES.map(([v, t]) => boton(t, () => { EX.pincel = v; EX.candado = false; guardarEX(); pintarEditor(); }, {"aria-pressed": EX.pincel === v && !EX.candado ? "true" : "false"})),
    el("span", {className: "ex-seed", textContent: `seed del pincel ${EX.seedPincel}`}),
    boton("Otra seed", otraSeedPincel, {title: "Rehace el último trazo con otra seed"}),
    el("span", {className: "es-ayuda", textContent: "· zona rápida:"}),
    ...[["Últimos 4", 4], ["Últimos 8", 8]].map(([t, n]) => boton(t, () => aplicarPincel(f, EX.pincel, [(f.nb * 16 - n) * 6, f.nb * 16 * 6], {dir: "mas"}), {disabled: EX.pincel === "contorno" || EX.pincel === "lapiz"})),
    fe ? boton("El fill", () => aplicarPincel(f, EX.pincel, [fe.fill * 6, fe.paso * 6], {dir: "menos"}), {disabled: EX.pincel === "contorno" || EX.pincel === "lapiz"}) : null,
    boton("2.ª mitad", () => aplicarPincel(f, EX.pincel, [f.nb * 8 * 6, f.nb * 16 * 6], {dir: "mas"}), {disabled: EX.pincel === "contorno" || EX.pincel === "lapiz"})]));
  // El piano roll de la frase
  main.append(rollFrase(f, fe));
  main.append(el("div", {className: "ex-pie"}, [
    el("span", {className: "es-ayuda", textContent: EX.candado ? "Candados: clic en un paso para fijarlo (sus notas no mutan)."
      : EX.pincel === "lapiz" ? "Lápiz: clic en un lugar vacío pone una nota (arrastra a la derecha para alargarla); clic en una nota la borra."
      : EX.pincel === "contorno" ? "Dibuja la curva sobre el roll: las notas la siguen sin calcarla." : EX.pincel === "densidad" || EX.pincel === "largos" ? "Arrastra hacia arriba (más / largas) o hacia abajo (menos / cortas) sobre la zona." : "Arrastra sobre la zona que quieres cambiar."}),
    el("span", {className: "ex-paso"}, ["Paso:", ...[["gr", "grado"], ["st", "semitono"], ["oct", "octava"]].map(([v, t]) => boton(t, () => { EX.paso = v; guardarEX(); pintarEditor(); }, {"aria-pressed": EX.paso === v ? "true" : "false"}))])]));
  if (fe && fe.pasa) main.append(el("p", {className: "t-aviso", textContent: `La frase se pasa del cambio de escena (parte ${fe.parte} → ${fe.parte + 1}) en el paso ${pasoTexto(f.o.a + fe.paso)}.`}));
  // Mutaciones del compás
  main.append(el("div", {className: "ex-cab"}, [
    el("b", {textContent: `Mutaciones del compás ${EX.compas + 1}`}),
    el("span", {className: "es-ayuda", textContent: "mutar desde:"}),
    boton("Célula madre", () => { EX.desde = "madre"; guardarEX(); mutacionesCompas(); }, {"aria-pressed": EX.desde === "madre" ? "true" : "false"}),
    boton("Compás anterior", () => { EX.desde = "anterior"; guardarEX(); mutacionesCompas(); }, {"aria-pressed": EX.desde === "anterior" ? "true" : "false"}),
    el("button", {type: "button", className: "ex-otras", textContent: EX.cands.length ? "Otras 8" : "Mutar este compás", onclick: () => mutacionesCompas(true)})]));
  main.append(el("div", {className: "ex-cands"}, EX.cands.length ? EX.cands.map((c) => {
    const cv = el("canvas", {width: 240, height: 64});
    dibujarMini(cv, c.notas, TPC);
    return el("button", {type: "button", className: "ex-cand" + (EX.puesta === c.seed ? " sel" : ""), onclick: () => ponerMutacion(c), title: "Ponerla en el compás (Ctrl+Z la saca)"}, [
      el("div", {className: "ex-cand-cab"}, [el("b", {textContent: `Mutación ${c.i + 1}`}), el("span", {textContent: c.seed.split("-").slice(-2).join("-")})]),
      cv, el("div", {className: "ex-cand-pie"}, [el("span", {textContent: textoDist(c.distancia)}), el("span", {textContent: c.que})])]);
  }) : [el("p", {className: "es-ayuda", textContent: "Elige un compás arriba y aprieta «Mutar este compás»: 8 versiones con lo que elijas a la derecha."})]));
  // Panel derecho
  const aside = el("aside", {className: "ex-lado"});
  const tit = (t) => el("div", {className: "ex-tit", textContent: t});
  aside.append(...ladoGenerar(), el("div", {className: "ex-tit ex-sep", textContent: "Mutar (V y compases)"}));
  const interruptor = (txt, si, fn) => el("button", {type: "button", className: "ex-sw", "aria-pressed": si ? "true" : "false", onclick: fn}, [el("i"), txt]);
  const rehacer = () => { guardarVar(); if (EX.cands.length) mutacionesCompas(); else pintarEditor(); };
  aside.append(tit("Qué muta"), ...QUE_EX.map(([v, t]) => interruptor(t, VAR.que.includes(v), () => {
    VAR.que = VAR.que.includes(v) ? VAR.que.filter((x) => x !== v) : VAR.que.concat(v); rehacer(); })));
  aside.append(tit("Intensidad"), el("input", {type: "range", min: 0, max: 100, value: Math.round(VAR.intensidad * 100), "aria-label": "Intensidad",
    onchange: (ev) => { VAR.intensidad = ev.target.value / 100; rehacer(); }}),
  el("div", {className: "ex-extremos"}, [el("span", {textContent: "casi igual"}), el("span", {textContent: "lejana"})]));
  const chips = (clave, lista) => el("div", {className: "ex-chips"}, lista.map(([v, t]) => boton(t, () => { VAR[clave] = v; rehacer(); }, {"aria-pressed": VAR[clave] === v ? "true" : "false"})));
  aside.append(tit(`Dirección${fe ? "" : ""}`), el("small", {textContent: "Densidad"}), chips("densidad", DIRS.densidad), el("small", {textContent: "Largo de notas"}), chips("largo", DIRS.largo),
    el("small", {textContent: "Velocidad"}), chips("velocidad", DIRS.velocidad), el("small", {textContent: "Ritmo"}), chips("ritmo", DIRS.ritmo));
  aside.append(tit("Candados"), el("div", {className: "ex-chips"}, [
    boton("Paso 1", () => { VAR.primero = !VAR.primero; rehacer(); }, {"aria-pressed": VAR.primero ? "true" : "false"}),
    boton("Nota raíz", () => { VAR.raiz = !VAR.raiz; rehacer(); }, {"aria-pressed": VAR.raiz ? "true" : "false"}),
    boton(EX.candado ? "Listo" : "+ candado", () => { EX.candado = !EX.candado; pintarEditor(); }, {"aria-pressed": EX.candado ? "true" : "false", title: "Clic en pasos del roll para fijarlos"}),
    (EX.fijos || []).length ? boton(`Quitar ${(EX.fijos || []).length}`, () => { EX.fijos = []; pintarEditor(); }) : null]),
  interruptor("Último compás = remate (resuelve)", EX.remate, () => { EX.remate = !EX.remate; guardarEX(); rehacer(); }));
  aside.append(tit("Árbol de versiones"), el("pre", {className: "ex-arbol", textContent: arbolVersiones(f)}),
    el("p", {className: "es-ayuda", textContent: "Sirve para cualquier secuencia: seeds de estilo, piano roll, step sequencer, arpegios o un MIDI de tu biblioteca."}));
  wrap.append(main, aside);
  cuerpo.append(wrap);
}

function dibujarMini(cv, notas, largo) {
  const g = cv.getContext("2d"), w = cv.width, h = cv.height;
  g.fillStyle = "#0d0b17"; g.fillRect(0, 0, w, h);
  if (!notas.length) return;
  const lo = Math.min(...notas.map((n) => n[1])) - 1, hi = Math.max(...notas.map((n) => n[1])) + 1;
  g.fillStyle = "#b9a6ff";
  for (const [t, n, v, d] of notas) g.fillRect(t / largo * w, h - 4 - (n - lo) / Math.max(1, hi - lo) * (h - 8), Math.max(2, d / largo * w - 1), 4);
}

function contextoFrase(f, fe) {
  const cont = el("div", {className: "ex-ctx"});
  const total = totalCompases() * 16, A = f.o.a, B = f.o.a + f.nb * 16;
  // Tema: las partes con su color y la ventana de la frase
  const tema = el("div", {className: "ex-mapa"});
  let x = 0;
  for (const p of E.arreglo.partes) {
    tema.append(el("i", {style: {left: `${x / total * 100}%`, width: `${p.compases * 16 / total * 100}%`, background: COLOR_TIPO[p.tipo] || "#3a3552"}, title: p.nombre}));
    x += p.compases * 16;
  }
  tema.append(el("b", {style: {left: `${A / total * 100}%`, width: `${Math.max(0.5, (B - A) / total * 100)}%`}}));
  cont.append(el("span", {textContent: "Tema"}), tema);
  // Las otras pistas que suenan en la frase (batería primero)
  const otras = E.arreglo.pistas.filter((p) => p.id !== f.p.id && p.tipo !== "looper" && E.arreglo.regiones.some((r) => r.pista === p.id && r.desde < B && r.desde + r.pasos > A))
    .sort((p, q) => (q.tipo === "bateria") - (p.tipo === "bateria")).slice(0, 3);
  for (const p of otras) {
    const carril = el("div", {className: "ex-carril"});
    for (const r of E.arreglo.regiones.filter((r) => r.pista === p.id && r.desde < B && r.desde + r.pasos > A)) {
      const a = Math.max(A, r.desde), b = Math.min(B, r.desde + r.pasos);
      carril.append(el("i", {style: {left: `${(a - A) / (B - A) * 100}%`, width: `${(b - a) / (B - A) * 100}%`, background: p.color}}));
    }
    if (fe && p.tipo === "bateria") carril.append(el("i", {className: "fill", style: {left: `${fe.fill / (B - A) * 100}%`, width: `${(fe.paso - fe.fill) / (B - A) * 100}%`}}));
    cont.append(el("span", {textContent: p.nombre}), carril);
  }
  return cont;
}

function rollFrase(f, fe) {
  const pasos = f.nb * 16, largo = pasos * 6;
  const caja = el("div", {className: "ex-roll"});
  const cv = el("canvas", {height: 170});
  const bombo = el("canvas", {className: "ex-bombo", height: 14, title: "Bombo de la Circuit (referencia)"});
  caja.append(cv, bombo);
  if (fe) caja.append(el("div", {className: "ex-fin", textContent: fe.pasa ? `Fin de escena → parte ${fe.parte + 1}` : `Fin de escena: ahí empieza la parte ${fe.parte + 1}`}));
  const notas = f.notas;
  const lo = Math.min(48, ...notas.map((n) => n[1])) - 2, hi = Math.max(lo + 14, ...notas.map((n) => n[1])) + 2;
  const dibujar = (trazo) => {
    const w = cv.clientWidth || 900, h = cv.height;
    cv.width = w;
    const g = cv.getContext("2d");
    const X = (t) => t / largo * w, Y = (n) => h - 6 - (n - lo) / (hi - lo) * (h - 12);
    g.fillStyle = "#0d0b17"; g.fillRect(0, 0, w, h);
    for (let n = lo; n <= hi; n++) if (!E.escala.includes(n)) { g.fillStyle = "#ffffff06"; g.fillRect(0, Y(n) - (h - 12) / (hi - lo) / 2, w, (h - 12) / (hi - lo)); }
    for (let k = 0; k <= f.nb; k++) { g.fillStyle = "#3a3552"; g.fillRect(X(k * TPC), 0, 1, h); }
    if (fe) {
      g.fillStyle = "#e58fb822"; g.fillRect(X(fe.fill * 6), 0, X(fe.paso * 6) - X(fe.fill * 6), h);
      g.fillStyle = "#e58fb8"; g.fillRect(X(fe.paso * 6) - 1, 0, 2, h);
      g.font = "10px sans-serif"; g.fillText(`fill · ${fe.paso - fe.fill} pasos`, X(fe.fill * 6) + 3, 11);
    }
    // Compás elegido
    g.setLineDash([4, 3]); g.strokeStyle = "#b9a6ff"; g.strokeRect(X(EX.compas * TPC) + 1, 1, X(TPC) - 2, h - 2); g.setLineDash([]);
    // Candados
    for (const s of EX.fijos || []) if (s < pasos) { g.fillStyle = "#f0c27a"; g.fillRect(X(s * 6), 0, X(6), 4); }
    for (const [t, n, v, d] of notas) {
      const madre = f.celulas[Math.floor(t / TPC)] && f.celulas[Math.floor(t / TPC)].etq === "Madre";
      g.fillStyle = madre ? `rgba(127,209,192,${0.5 + v / 260})` : `rgba(185,166,255,${0.45 + v / 260})`;
      g.fillRect(X(t), Y(n) - 4, Math.max(3, X(d) - 1), 8);
    }
    if (trazo && trazo.length > 1) {
      g.strokeStyle = "#f0a46b"; g.lineWidth = 2; g.setLineDash(EX.pincel === "contorno" ? [5, 4] : []);
      g.beginPath(); trazo.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke(); g.setLineDash([]); g.lineWidth = 1;
    }
    // Bombo de referencia: los de la batería si hay; si no, en negras.
    const wb = bombo.clientWidth || w; bombo.width = wb;
    const gb = bombo.getContext("2d");
    gb.clearRect(0, 0, wb, 14);
    const bat = E.arreglo.pistas.find((p) => p.tipo === "bateria");
    const nb = bat ? (kitDe(bat).find((d) => d.papel === "bombo") || {}).nota : null;
    const golpes = bat && nb ? notasEn(bat.id, f.o.a, f.o.a + pasos).filter((x) => x[1] === nb).map((x) => x[0]) : [];
    const lista = golpes.length ? golpes : Array.from({length: pasos / 4}, (_, i) => i * 24);
    gb.fillStyle = golpes.length ? "#f0a46b" : "#3a3552";
    for (const t of lista) { gb.beginPath(); gb.arc(t / largo * wb + 3, 7, 3, 0, 7); gb.fill(); }
  };
  requestAnimationFrame(() => dibujar());
  cv.addEventListener("pointerdown", (ev) => {
    ev.preventDefault();
    const r = cv.getBoundingClientRect();
    const tick = (x) => Math.max(0, Math.min(largo - 1, Math.round((x - r.left) / r.width * largo / 6) * 6));
    const nota = (y) => Math.round(lo + (r.height - 6 - (y - r.top)) / (r.height - 12) * (hi - lo));
    if (f.propuesta) return aviso("Primero deja o cancela la opción que estás probando", true);
    if (EX.pincel === "lapiz" && !EX.candado) {
      // Lápiz: clic en una nota la borra; en un lugar vacío pone una (arrastrar a la derecha la alarga).
      const t = tick(ev.clientX), n = nota(ev.clientY);
      const esta = notas.find((x) => t >= x[0] && t < x[0] + Math.max(6, x[3]) && Math.abs(x[1] - n) <= 0);
      if (esta) { ponerFrase(f, notas.filter((x) => x !== esta), f.celulas); pintarEditor(); return; }
      const enEscala = E.escala.length ? E.escala.reduce((m, x) => (Math.abs(x - n) < Math.abs(m - n) ? x : m), E.escala[0]) : n;
      const nueva = [t, enEscala, 100, 6];
      const mover = (e) => { nueva[3] = Math.max(3, tick(e.clientX) - t + 6); };
      const soltarL = () => {
        window.removeEventListener("pointermove", mover); window.removeEventListener("pointerup", soltarL);
        ponerFrase(f, notas.concat([nueva]).sort((x, y) => x[0] - y[0]), f.celulas); pintarEditor();
      };
      window.addEventListener("pointermove", mover); window.addEventListener("pointerup", soltarL);
      return;
    }
    if (EX.candado) {
      const s = tick(ev.clientX) / 6, fijos = new Set(EX.fijos || []);
      fijos.has(s) ? fijos.delete(s) : fijos.add(s);
      EX.fijos = [...fijos]; dibujar(); return;
    }
    const trazo = [[ev.clientX - r.left, ev.clientY - r.top]], puntos = [[tick(ev.clientX), nota(ev.clientY)]];
    cv.setPointerCapture(ev.pointerId);
    const mover = (e) => { trazo.push([e.clientX - r.left, e.clientY - r.top]); puntos.push([tick(e.clientX), nota(e.clientY)]); dibujar(trazo); };
    const soltar = (e) => {
      cv.removeEventListener("pointermove", mover); cv.removeEventListener("pointerup", soltar);
      const ts = puntos.map((p) => p[0]), a = Math.min(...ts), b = Math.max(...ts) + 6;
      if (trazo.length < 3 || b - a < 6) {   // un clic: elige el compás
        EX.compas = Math.min(f.nb - 1, Math.floor(tick(e.clientX) / TPC)); EX.puesta = null; EX.cands = []; pintarEditor(); return;
      }
      const sube = trazo[trazo.length - 1][1] < trazo[0][1];
      const dir = EX.pincel === "largos" ? (sube ? "largas" : "cortas") : sube ? "mas" : "menos";
      aplicarPincel(f, EX.pincel, [a, b], {curva: puntos.sort((x, y) => x[0] - y[0]), dir});
    };
    cv.addEventListener("pointermove", mover); cv.addEventListener("pointerup", soltar);
  });
  return caja;
}

function arrastrarCelula(ev, f, k, nodo) {
  ev.preventDefault();
  const x0 = ev.clientX, y0 = ev.clientY;
  let dy = 0, destino = k;
  const mover = (e) => {
    dy = Math.round((y0 - e.clientY) / 14);
    nodo.style.transform = `translate(${e.clientX - x0}px, ${-dy * 4}px)`;
    const celdas = [...nodo.parentElement.children];
    destino = celdas.findIndex((c) => { const r = c.getBoundingClientRect(); return e.clientX >= r.left && e.clientX < r.right; });
    if (destino < 0) destino = k;
    nodo.querySelector("i").textContent = dy ? `${dy > 0 ? "+" : ""}${dy} ${EX.paso}` : "0";
  };
  const soltar = () => {
    window.removeEventListener("pointermove", mover); window.removeEventListener("pointerup", soltar);
    nodo.style.transform = "";
    if (destino !== k && Math.abs(dy) < 1) cambiarCelulas(f, k, destino);
    else if (dy) moverCelula(f, k, dy);
    else { EX.compas = k; EX.puesta = null; if (EX.cands.length && EX.cands[0].k !== k) EX.cands = []; }
    pintarEditor();
  };
  window.addEventListener("pointermove", mover); window.addEventListener("pointerup", soltar);
}

function arbolVersiones(f) {
  const etqs = Array.from(new Set(f.celulas.map((c) => c.etq).filter((e) => e === "Madre" || /^M\d/.test(e))));
  if (!etqs.includes("Madre")) etqs.unshift("Madre");
  const hijos = (padre) => etqs.filter((e) => padre === "Madre" ? /^M\d+$/.test(e) : e.startsWith(padre + ".") && e.slice(padre.length + 1).indexOf(".") < 0).sort();
  const actual = (f.celulas[EX.compas] || {}).etq;
  const donde = (e) => f.celulas.map((c, k) => (c.etq === e ? `c${k + 1}` : null)).filter(Boolean).join(",");
  const lineas = [`Madre ${donde("Madre")}${actual === "Madre" ? "  ◀ actual" : ""}`];
  const rec = (padre, pre) => {
    const hs = hijos(padre);
    hs.forEach((h, i) => {
      const ult = i === hs.length - 1;
      lineas.push(`${pre}${ult ? "└─" : "├─"} ${donde(h)} · ${h}${h === actual ? "  ◀ actual" : ""}`);
      rec(h, pre + (ult ? "   " : "│  "));
    });
  };
  rec("Madre", "");
  return lineas.join("\n");
}


// --- Tema, estructura y armonía (etapa 1 de la beta) ---
// El Estudio es dueño del tema: partes (la regla), armonía por bloques (progresión o viaje, con
// cambios de tono) y las regiones, que siguen la armonía (el reproductor las reacomoda por grados).

const TIPOS_PARTE = [["", "—"], ["intro", "Intro"], ["intro_bombo", "Intro bombo"], ["build", "Build"], ["groove", "Groove"],
  ["break", "Break"], ["rise", "Rise"], ["climax", "Clímax"], ["drop", "Drop"], ["bajada", "Bajada"], ["outro", "Outro"],
  ["conector", "⇢ Conector (Taller)"]];
const ROMANOS = ["i", "♭II", "♭III", "iv", "v", "♭VI", "♭VII", "i'"];
const NOMBRE_ESCALA = (e) => e.replace("raga:", "raga ").replace(/_/g, " ");

// La armonía en un compás del tema: {bloque, i (índice), grado}.
function armoniaEn(compas) {
  const bs = E.arreglo.armonia || [];
  for (let i = 0; i < bs.length; i++) {
    const b = bs[i];
    if (compas >= b.desde && compas < b.desde + b.compases) {
      const camino = caminoBloque(b);
      return {bloque: b, i, grado: camino[Math.floor((compas - b.desde) / b.cada) % camino.length]};
    }
  }
  return null;
}
// La armonía de un tramo como «contexto» de un clip (para que siga la armonía si después cambia).
function contextoDe(a, b) {
  const c0 = Math.floor(a / 16), n = Math.max(1, Math.ceil((b - a) / 16)), h0 = armoniaEn(c0);
  if (!h0) return null;
  const raices = [];
  for (let k = 0; k < n; k++) { const h = armoniaEn(c0 + k); raices.push(h && h.bloque.tonica === h0.bloque.tonica && h.bloque.escala === h0.bloque.escala ? h.grado : 0); }
  return {tonica: h0.bloque.tonica, escala: h0.bloque.escala, tono: h0.bloque.tono, raices};
}
const bloqueEn = (pasos) => (armoniaEn(Math.floor(pasos / 16)) || {}).bloque || null;
// Las notas de la escala de un bloque (para transponer por grados en el lugar correcto).
function escalaDe(b) {
  if (!b || !E.escalas[b.escala]) return E.escala;
  const t = E.notasNombres.indexOf(b.tonica), iv = E.escalas[b.escala], res = [];
  for (let n = 0; n < 128; n++) if (iv.includes(((n - t) % 12 + 12) % 12)) res.push(n);
  return res;
}
const textoBloque = (b) => `${b.tonica} ${NOMBRE_ESCALA(b.escala)} · ${b.modo === "viaje" ? `viaje ${b.viaje} · pad ${b.forma || "quintas"}` : `${b.acordes ? caminoBloque(b).map(romano).join("–") : b.progresion.replace(/_/g, "–")} · ${b.guia === "solo" ? "solo el pad" : "el pad guía"}`} · cada ${b.cada}${b.tono ? ` · ${b.tono > 0 ? "+" : ""}${b.tono} st` : ""}`;

// Correr todo (regiones, armonía, loop) desde el compás `c` en `n` compases (n < 0 quita).
function correrDesde(a, c, n) {
  const P = c * 16, N = n * 16;
  if (n < 0) {
    vaciar(P, P - N, a.pistas.map((p) => p.id));
    for (const r of a.regiones) if (r.desde >= P - N) r.desde += N;
  } else {
    const res = [];
    for (const r of a.regiones) {
      if (r.desde + r.pasos <= P) { res.push(r); continue; }
      if (r.desde >= P) { r.desde += N; res.push(r); continue; }
      const izq = trozo(r, r.desde, P), der = trozo(r, P, r.desde + r.pasos);
      res.push(Object.assign(izq, {id: r.id})); der.desde += N; res.push(der);
    }
    a.regiones = res;
  }
  // La armonía: el bloque donde cae el corte se estira o se acorta; los de después se corren.
  for (const b of a.armonia) {
    if (n > 0) { if (b.desde >= c) b.desde += n; else if (b.desde + b.compases >= c) b.compases += n; }
    else {
      const fin = c - n;
      const ini = Math.max(b.desde, c), f = Math.min(b.desde + b.compases, fin);
      if (f > ini) b.compases -= f - ini;
      if (b.desde >= fin) b.desde += n; else if (b.desde > c) b.desde = c;
    }
  }
  a.armonia = a.armonia.filter((b) => b.compases > 0);
  if (n > 0) Partes.correrMarcas(a, c, n); else Partes.quitarMarcas(a, c, -n);
  for (const k of ["desde", "hasta"]) if (a.loop[k] > c) a.loop[k] = Math.max(c, a.loop[k] + n);
  if (a.desde > c) a.desde = Math.max(c, a.desde + n);
}

// Los bloques de armonía entre los compases [ini, fin) (recortados).
function armoniaEntre(a, ini, fin) {
  return a.armonia.map((b) => { const x = Math.max(ini, b.desde), y = Math.min(fin, b.desde + b.compases); return y > x ? Object.assign({}, b, {desde: x, compases: y - x}) : null; }).filter(Boolean);
}
// Pone `segmentos` (bloques) en [ini, fin) en lugar de lo que había ahí.
function reemplazarArmonia(a, ini, fin, segmentos) {
  a.armonia = [...armoniaEntre(a, 0, ini), ...segmentos, ...armoniaEntre(a, fin, 1e9)].sort((x, y) => x.desde - y.desde);
}

// Arreglar la armonía para que cubra justo el tema (sin huecos al final).
function ajustarArmonia(a) {
  const total = a.partes.reduce((s, p) => s + p.compases, 0);
  a.armonia.sort((x, y) => x.desde - y.desde);
  let x = 0;
  for (const b of a.armonia) { b.desde = x; x += b.compases; }
  if (!a.armonia.length) a.armonia.push(Object.assign({}, bloqueBase(), {desde: 0, compases: total}));
  const ult = a.armonia[a.armonia.length - 1];
  if (x < total) ult.compases += total - x;
  while (a.armonia.length && x > total) {
    const u = a.armonia[a.armonia.length - 1], sobra = x - total;
    if (u.compases > sobra) { u.compases -= sobra; x = total; } else { a.armonia.pop(); x -= u.compases; }
  }
}
const bloqueBase = () => ({tonica: E.arreglo.tema.tonica, escala: E.arreglo.tema.escala, modo: "progresion", progresion: "i_bII", cada: 2, viaje: "0 2 3 4", tono: 0});
const inicioDe = (i) => E.arreglo.partes.slice(0, i).reduce((s, p) => s + p.compases, 0);

// --- Partes ---

function cambiarLargoParte(i, n) {
  const p = E.arreglo.partes[i];
  const nuevo = Math.max(1, p.compases + n), d = nuevo - p.compases;
  if (!d) return;
  cambio((a) => { const fin = inicioDe(i) + p.compases; Partes.cambiarLargo(a, i, d); ajustarArmonia(a);
    if (a.desde >= fin) a.desde += d; else if (a.desde > fin + d) a.desde = fin + d; });
}
const MAX_PARTES_TEMA = 64;
let cuantasPartes = 1;
// `cuantas` partes nuevas (o copias) antes o después de la `i`, del mismo largo; todo lo que sigue se corre.
function agregarParte(i, copiar, antes, cuantas = 1) {
  const base = E.arreglo.partes[i], c0 = inicioDe(i), fin = c0 + base.compases, largo = base.compases;
  const n = Math.min(cuantas, MAX_PARTES_TEMA - E.arreglo.partes.length);
  if (n < 1) return aviso(`El tema ya tiene ${MAX_PARTES_TEMA} partes, el máximo`, true);
  const donde = antes ? c0 : fin, pos = antes ? i : i + 1;
  cambio((a) => {
    const propia = armoniaEntre(a, c0, fin);
    correrDesde(a, donde, largo * n);
    const origen = antes ? c0 + largo * n : c0;      // dónde quedó la parte que sirve de modelo
    for (let k = 0; k < n; k++) {
      const ini = donde + largo * k, salto = (ini - origen) * 16;
      a.partes.splice(pos + k, 0, {nombre: copiar ? `${base.nombre} ${k + 2}` : "Parte nueva", compases: largo, tipo: copiar ? base.tipo : "", energia: base.energia ?? 0.5});
      reemplazarArmonia(a, ini, ini + largo, propia.map((b) => Object.assign({}, b, {desde: b.desde + ini - c0})));
      if (copiar) {
        copiarTramo(a, origen * 16, (origen + largo) * 16, salto);
        if (base.escena) Partes.separarEscena(a, pos + k, base.escena, "e" + Date.now().toString(36).slice(-6) + k);
        if (base.cria) a.partes[pos + k].cria = Object.assign({}, base.cria, {madre: false});
      }
    }
    ajustarArmonia(a);
  });
  E.parteSel = pos; pintar();
}
// Copia lo que hay entre los pasos [x, y) (regiones, patches, golpes, automatización) `salto` pasos más allá.
function copiarTramo(a, x, y, salto) {
  const dentro = (u) => u >= x && u < y;
  for (const r of a.regiones.filter((r) => r.desde < y && r.desde + r.pasos > x)) {
    const t = trozo(r, x, y);
    if (t) { t.desde += salto; a.regiones.push(t); }
  }
  for (const p of a.pistas) {
    for (const k of ["patches", "golpes"]) if (p[k]) p[k] = p[k].concat(p[k].filter((z) => dentro(z[0])).map((z) => [z[0] + salto, ...z.slice(1)])).sort((u, v) => u[0] - v[0]);
    for (const [cc, pts] of Object.entries(p.auto || {}))
      p.auto[cc] = pts.concat(pts.filter((z) => dentro(z[0] / 6)).map((z) => [z[0] + salto * 6, ...z.slice(1)])).sort((u, v) => u[0] - v[0]);
  }
}
function borrarParte(i) {
  if (E.arreglo.partes.length < 2) return aviso("El tema necesita al menos una parte", true);
  const c0 = inicioDe(i), p = E.arreglo.partes[i];
  if (!confirm(`¿Borrar «${p.nombre}» con todo lo que suena ahí? (Deshacer la devuelve)`)) return;
  cambio((a) => { correrDesde(a, c0, -p.compases); a.partes.splice(i, 1); ajustarArmonia(a); });
  E.parteSel = Math.min(i, E.arreglo.partes.length - 1); pintar();
}
// Cambia de lugar dos partes seguidas con todo lo que suena en ellas.
function moverParte(i, dir) {
  const j = i + dir;
  if (j < 0 || j >= E.arreglo.partes.length) return;
  cambio((a) => { Partes.moverParte(a, i, dir); });
  E.parteSel = j; pintar();
}

// --- Bloques de armonía ---

function partirBloque(i, compas) {
  const b = E.arreglo.armonia[i];
  if (!(compas > b.desde && compas < b.desde + b.compases)) return aviso("Marca un punto dentro del bloque (clic en la pista de armonía o en una pista)", true);
  cambio((a) => {
    const nb = Object.assign({}, a.armonia[i], {desde: compas, compases: b.desde + b.compases - compas});
    a.armonia[i].compases = compas - b.desde;
    a.armonia.splice(i + 1, 0, nb);
  });
  E.armSel = i + 1; pintar();
}
function quitarBloque(i) {
  if (E.arreglo.armonia.length < 2) return aviso("Es el único bloque: la armonía tiene que cubrir el tema", true);
  cambio((a) => { Partes.quitarBloque(a, i); });
  E.armSel = Math.max(0, i - 1); aviso("Bloque quitado: sus compases los cubre el de al lado"); pintar();
}
// Copiar, cortar y pegar la armonía de un bloque (como un clip). Lo copiado es la armonía (tónica, escala, modo,
// progresión o viaje…), no el lugar: al pegar toma el lugar donde la pegas.
const sinLugar = (b) => { const x = JSON.parse(JSON.stringify(b)); delete x.desde; delete x.compases; return x; };
function copiarBloque(i) {
  const b = E.arreglo.armonia[i];
  if (!b) return;
  E.copiaArm = sinLugar(b);
  aviso(`Armonía copiada (${textoBloque(b)}): elige un bloque o haz clic dentro de uno y Ctrl+V`);
}
function cortarBloque(i) {
  if (E.arreglo.armonia.length < 2) return aviso("Es el único bloque: cópialo (Ctrl+C) en vez de cortarlo", true);
  copiarBloque(i); quitarBloque(i);
  aviso("Armonía cortada: sus compases los cubre el bloque de al lado; pégala donde quieras (Ctrl+V)");
}
// Pegar: con un clic dentro del bloque (no en su comienzo), lo parte ahí y la armonía copiada va desde ese punto
// hasta el final del bloque; si no, reemplaza la armonía del bloque entero.
function pegarBloque(i) {
  const b = E.arreglo.armonia[i];
  if (!E.copiaArm) return aviso("Primero copia o corta un bloque de armonía (Ctrl+C / Ctrl+X)", true);
  if (!b) return;
  const c = E.punto ? Math.round(E.punto.paso / 16) : b.desde;
  if (c > b.desde && c < b.desde + b.compases) {
    cambio((a) => {
      const x = a.armonia[i], nb = Object.assign({}, E.copiaArm, {desde: c, compases: x.desde + x.compases - c});
      x.compases = c - x.desde;
      a.armonia.splice(i + 1, 0, nb);
    });
    E.armSel = i + 1;
  } else cambio((a) => { Object.assign(a.armonia[i], E.copiaArm); });
  aviso("Armonía pegada"); pintar();
}
// Las teclas de la franja de armonía (cuando lo último que tocaste fue ella): como con los clips.
function teclaArmonia(ev) {
  const i = Math.min(E.armSel ?? 0, E.arreglo.armonia.length - 1), ctrl = ev.ctrlKey || ev.metaKey, k = ev.key.toLowerCase();
  if (!E.focoArm || E.tab !== "armonia" || !E.arreglo.armonia[i] || ev.altKey) return false;
  if (ctrl && k === "c") copiarBloque(i);
  else if (ctrl && k === "x") cortarBloque(i);
  else if (ctrl && k === "v") pegarBloque(i);
  else if ((ctrl && k === "e") || (!ctrl && k === "s")) partirBloque(i, E.punto ? Math.round(E.punto.paso / 16) : E.arreglo.armonia[i].desde + Math.floor(E.arreglo.armonia[i].compases / 2));
  else if (ev.key === "Delete" || ev.key === "Backspace") quitarBloque(i);
  else return false;
  ev.preventDefault();
  return true;
}
function juntarIguales() {
  let n = 0;
  cambio((a) => { n = Partes.juntarIguales(a); });
  E.armSel = Math.min(E.armSel ?? 0, E.arreglo.armonia.length - 1);
  aviso(n ? `Se juntaron ${n} trozo${n > 1 ? "s" : ""} con la misma armonía: ahora siguen de corrido` : "No hay bloques iguales seguidos"); pintar();
}
function unirBloque(i) {
  if (i + 1 >= E.arreglo.armonia.length) return;
  cambio((a) => { a.armonia[i].compases += a.armonia[i + 1].compases; a.armonia.splice(i + 1, 1); });
  pintar();
}
// La armonía por partes: un bloque por parte (cada uno con lo que tenía en su inicio).
function armoniaPorPartes() {
  cambio((a) => {
    let x = 0;
    a.armonia = a.partes.map((p) => { const h = armoniaEn(x); const b = Object.assign({}, h ? h.bloque : bloqueBase(), {desde: x, compases: p.compases}); x += p.compases; return b; });
  });
  aviso("Un bloque de armonía por parte");
}

// Propuestas de progresión (G con un bloque elegido): suenan al tiro en el tema (las regiones la siguen).
function proponerArmonia(i) {
  const b = E.arreglo.armonia[i], nombres = Object.keys(E.progresiones).filter((n) => n !== b.progresion);
  for (let k = nombres.length - 1; k > 0; k--) { const j = Math.floor(Math.random() * (k + 1)); [nombres[k], nombres[j]] = [nombres[j], nombres[k]]; }
  const original = JSON.stringify(E.arreglo);
  P = {tipo: "armonia", bloque: i, original, opciones: [b.progresion, ...nombres.slice(0, 7)].map((n) => ({nombre: n.replace(/_/g, "–"), progresion: n})), i: 0,
    pista: null, a: b.desde * 16, b: (b.desde + b.compases) * 16};
  aplicarArmoniaPropuesta();
}
function aplicarArmoniaPropuesta() {
  const o = P.opciones[P.i];
  E.arreglo.armonia[P.bloque].progresion = o.progresion;
  E.arreglo.armonia[P.bloque].modo = "progresion";
  E.arreglo.armonia[P.bloque].acordes = "";      // si no, los acordes cambiados a mano tapaban la propuesta
  oirAcordes(E.arreglo, [E.arreglo.armonia[P.bloque]]);
  pintar(); guardar();
}

// --- El editor de abajo: todo pasa sobre la línea de tiempo ---
// Se marca un tramo (arrastrando en una pista, también encima de una región) o se elige una región;
// abajo: Generar (G) y Variar (V) proponen opciones que suenan EN SU LUGAR; ← → las recorre,
// Enter acepta, Esc cancela. Notas: transponer compases por grados sin mutar. Ajustes: lo de la región.

const DIRS = {
  densidad: [["menos", "Menos"], ["igual", "Igual"], ["mas", "Más"]],
  largo: [["cortas", "Cortas"], ["igual", "Igual"], ["largas", "Largas"]],
  velocidad: [[2, "×2"], [1, "×1"], [0.5, "½"], [0.25, "¼"]],
  ritmo: [["igual", "Igual"], ["tiempo", "A tiempo"], ["contra", "Contratiempo"], ["corrido", "Corrido"], ["sincopa", "Síncopa"]],
};
const QUE = [["notas", "Notas"], ["ritmo", "Ritmo"], ["octava", "Octava"], ["largos", "Largos"], ["acentos", "Acentos"]];
const VAR = Object.assign({densidad: "igual", largo: "igual", velocidad: 1, ritmo: "igual", que: ["notas", "ritmo"], intensidad: 0.35,
  primero: true, raiz: true, remate: false}, JSON.parse(localStorage.getItem("estudio:variar") || "{}"));
const guardarVar = () => localStorage.setItem("estudio:variar", JSON.stringify(VAR));
// Generar, mutar y editar notas viven juntos en «Secuencia» (las pestañas viejas llevan ahí).
const TABS = [["secuencia", "Clip", "E"], ["auto", "Pista", "A"], ["ajustes", "Región", ""], ["estructura", "Tema y partes", ""], ["armonia", "Armonía", ""]];
const TAB_VIEJA = {generar: "secuencia", variar: "secuencia", explorar: "secuencia", notas: "secuencia"};
let P = null;          // la propuesta que suena en su lugar: {tipo, pista, a, b, opciones, i}
let ayudaAbierta = false;

// Transponer por grados de la escala del tema (sin salirse de ella).
function porGrados(n, k, escala) {
  const esc = escala || E.escala;
  if (!k || !esc || !esc.length) return n;
  let i = 0, mejor = 1e9;
  esc.forEach((m, j) => { if (Math.abs(m - n) < mejor) { mejor = Math.abs(m - n); i = j; } });
  return esc[Math.max(0, Math.min(esc.length - 1, i + k))];
}

// ¿Sobre qué trabaja el editor? Un tramo en una sola pista, o la región elegida.
function objetivo() {
  if (E.rango && E.rango.p0 === E.rango.p1) {
    const p = E.arreglo.pistas[E.rango.p0];
    return p && p.tipo !== "looper" ? {pista: p.id, a: E.rango.a, b: E.rango.b} : null;
  }
  const rs = elegidas();
  if (rs.length === 1 && !esLoop(rs[0])) return {pista: rs[0].pista, a: rs[0].desde, b: rs[0].desde + rs[0].pasos, region: rs[0]};
  // Solo un clic en la pista: la escena (parte) entera donde hiciste clic; después la recortas.
  if (!rs.length && E.punto) {
    const p = E.arreglo.pistas.find((x) => x.id === E.punto.pista);
    if (p && p.tipo !== "looper") {
      const ini = inicioPartes(), c = Math.floor(E.punto.paso / 16);
      let k = ini.length - 1;
      while (k > 0 && ini[k] > c) k--;
      const parte = E.arreglo.partes[k];
      if (parte) return {pista: p.id, a: ini[k] * 16, b: (ini[k] + parte.compases) * 16, escena: k};
    }
  }
  return null;
}

// Las notas que suenan en [a, b) de una pista (pulsos desde a), como las toca el reproductor.
function notasEn(pid, a, b) {
  const res = [], A = a * 6, B = b * 6;
  const pista = E.arreglo.pistas.find((p) => p.id === pid) || {};
  for (const r of E.arreglo.regiones) {
    if (r.pista !== pid || esLoop(r) || r.desde >= b || r.desde + r.pasos <= a) continue;
    const clip = E.arreglo.clips[r.clip], vuelta = clip.compases * TPC, base = r.desde * 6, largo = r.pasos * 6, rc = (r.recorte || 0) * 6;
    const calla = silenciosRegion(r, pista).map(([x, y]) => [x * 6, y * 6]);
    for (let k = -rc; k < largo; k += vuelta) {
      for (const [t, n, v, d] of clip.notas) {
        const ini = k + t;
        if (ini < 0 || ini >= largo || calla.some(([x, y]) => x <= ini && ini < y)) continue;
        const abs = base + ini;
        if (abs < A || abs >= B) continue;
        res.push([abs - A, Math.max(0, Math.min(127, n + (r.transponer || 0))), v, Math.max(1, Math.min(d, largo - ini, B - abs))]);
      }
    }
  }
  return res.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
}

// El clip de la región que está bajo un tramo (para nombrar las variantes y su familia).
function regionBajo(obj) {
  return obj.region || E.arreglo.regiones.find((r) => r.pista === obj.pista && !esLoop(r) && r.desde < obj.b && r.desde + r.pasos > obj.a) || null;
}

// --- Propuestas: opciones que suenan en su lugar ---

async function sonarPropuesta() {
  if (!P) return;
  const o = P.opciones[P.i], compases = P.compases || Math.ceil((P.b - P.a) / 16);
  try {
    const notas = P.mods ? aplicarMods(o.notas, compases, P.mods, P.contexto || bloqueEn(P.a)) : o.notas;
    const r = await api("/api/estudio/escuchar", {pista: P.pista, desde: P.a, pasos: P.b - P.a, notas, compases, loop: true,
      junto: o.junto ? [{pista: o.junto.pista, notas: o.junto.notas}] : o.suena ? [{pista: o.suena.pista, notas: o.suena.notas}] : undefined});
    if (!r.activo && !P.avisado) { P.avisado = true; aviso("Prende «Modo Estudio» para oír las opciones en las máquinas", true); }
  } catch (e) { aviso(e.message, true); }
}

// Opciones para el clip de la región elegida: suenan en la región y, al aceptar, cambian solo el clip.
function enClip(f, tipo, opciones) {
  if (!opciones.length) return aviso("No salió ninguna opción", true);
  P = {tipo, pista: f.o.pista, a: f.o.a, b: f.o.b, opciones, i: 0, compases: f.nb,
       enLugar: {rid: f.rid, cid: f.cid}, mods: (f.clip || {}).mods, contexto: (f.clip || {}).contexto};
  pintar(); sonarPropuesta();
}

function empezarPropuesta(tipo, obj, opciones) {
  if (!opciones.length) return aviso("No salió ninguna opción", true);
  P = {tipo, pista: obj.pista, a: obj.a, b: obj.b, opciones, i: 0};
  pintar(); sonarPropuesta();
}

function moverPropuesta(d) {
  if (!P) return;
  P.i = (P.i + d + P.opciones.length) % P.opciones.length;
  if (P.tipo === "armonia") return aplicarArmoniaPropuesta();
  pintar(); sonarPropuesta();
}

function terminarPropuesta() {
  if (P && P.tipo === "armonia") {   // cancelar: vuelve la progresión de antes
    E.arreglo = JSON.parse(P.original); P = null; pintar(); guardar(); return;
  }
  P = null;
  api("/api/estudio/escuchar", {}).catch(() => {});
  pintar();
}

// Acepta: la opción queda como clip (en el banco, con su seed) y reemplaza ese tramo de la pista.
function aceptarPropuesta() {
  if (!P) return;
  if (P.enLugar) {   // mutar en el clip: queda en el mismo clip (con sus modificadores)
    const f = fraseActual(), o = P.opciones[P.i];
    P = null; api("/api/estudio/escuchar", {}).catch(() => {});
    const extra = P_EXTRA(o);
    if (f) ponerFrase(f, o.notas, extra);
    if (f && o.gen && o.gen.motor === "pads") cambio(() => padMueveArmonia(f.o.a, f.o.b, o.gen.ajustes.progresion, null));
    CE.sel.clear(); pintar(); aviso(`Listo: ${o.nombre || "cambiado"} (en el clip; la pista no se movió)`);
    return;
  }
  if (P.tipo === "armonia") {
    E.historia.push(P.original); const n = P.opciones[P.i].nombre; P = null; pintar(); guardar(); aviso(`Progresión ${n}`); return;
  }
  const o = P.opciones[P.i], cid = id("c"), q = P;
  const compases = Math.ceil((q.b - q.a) / 16);
  const rid = id("r");
  cambio((a) => {
    a.clips[cid] = {nombre: o.nombre, origen: o.origen || "", motor: o.motor || q.pista, parte: o.parte || "", estilo: o.estilo || "",
      seed: o.seed || "", fav: false, familia: o.familia || "", contexto: o.contexto || null, compases, notas: o.notas.filter((n) => n[0] < (q.b - q.a) * 6),
      ...(o.gen ? {gen: o.gen} : {})};
    vaciar(q.a, q.b, [q.pista]);
    if (o.gen && o.gen.motor === "pads") padMueveArmonia(q.a, q.b, o.gen.ajustes.progresion, null);
    a.regiones.push({id: rid, pista: q.pista, clip: cid, desde: q.a, pasos: q.b - q.a, recorte: 0, transponer: 0, calla_fin: 0, silencios: []});
    if (o.crash) {
      // Como un baterista: vuelve con un crash en el uno siguiente (un golpe en el carril FX de la pista).
      const pc = a.pistas.find((x) => x.id === q.pista);
      if (pc && ["bateria", "kit"].includes(pc.tipo)) {
        pc.golpes = (pc.golpes || []).filter((g) => g[0] !== q.b);
        pc.golpes.push(pc.tipo === "kit" ? [q.b, FX.nota, 0, FX.vel, 0] : [q.b, FX.drum, FX.sample, FX.vel, FX.deja]);
        pc.golpes.sort((x, y) => x[0] - y[0]);
      }
    }
    if (o.junto && a.pistas.some((x) => x.id === o.junto.pista)) {
      // El mismo beat en la otra máquina (Circuit ↔ MC-101): su clip y su región en el mismo tramo.
      const cj = id("c"), otra = a.pistas.find((x) => x.id === o.junto.pista);
      a.clips[cj] = {nombre: `${o.nombre} · ${otra.tipo === "kit" ? "MC-101" : "Circuit"}`, origen: "", motor: otra.tipo === "kit" ? "kit" : "bateria",
        parte: "", estilo: o.estilo || "", seed: o.seed || "", fav: false, familia: "", contexto: null, compases,
        notas: o.junto.notas.filter((n) => n[0] < (q.b - q.a) * 6)};
      vaciar(q.a, q.b, [otra.id]);
      a.regiones.push({id: id("r"), pista: otra.id, clip: cj, desde: q.a, pasos: q.b - q.a, recorte: 0, transponer: 0, calla_fin: 0, silencios: []});
    }
  });
  elegir([rid]); E.rango = null;
  terminarPropuesta();
  const pq = E.arreglo.pistas.find((x) => x.id === q.pista);
  if (pq && pq.tipo === "notas") { irASecuencia(); pintar(); }
  aviso(`Listo: «${o.nombre}»${pq && pq.tipo === "notas" ? " · recórtala en la pista y edítala o muta aquí" : ""}`);
}

// Al regenerar un clip en su lugar se lleva también su nombre y seed (para encontrarlo en el banco).
const P_EXTRA = (o) => (o.seed && o.estilo !== undefined ? {nombre: o.nombre, seed: o.seed, estilo: o.estilo || "", origen: o.origen || "", contexto: o.contexto || null, ...(o.gen ? {gen: o.gen} : {})} : {});

const motorDe = (pid) => E.motores.some((m) => m.id === pid && m.tipo === "notas") ? pid : G.motor || (E.motores[0] || {}).id;

async function regenerarMismas() {
  const q = P, i = P.i;
  await generarAqui(P.opciones.map((o) => o.seed).filter(Boolean), {pista: q.pista, a: q.a, b: q.b, clip: q.enLugar ? fraseActual() : null});
  if (P) { P.i = Math.min(i, P.opciones.length - 1); pintar(); sonarPropuesta(); }
}

async function generarAqui(mismas, donde) {
  const obj = donde || objetivo();
  if (!obj) return aviso("Haz clic en una pista (llena la escena), marca un tramo o elige una región", true);
  const pista = E.arreglo.pistas.find((p) => p.id === obj.pista);
  if (pista && ["bateria", "samples", "kit"].includes(pista.tipo)) return generarBateria(obj, pista);
  const motor = G.motorFijo ? G.motor : motorDe(obj.pista);
  const fc = !donde && !E.rango ? fraseActual() : (donde && donde.clip ? donde.clip : null);
  const compases = fc ? fc.nb : Math.max(1, Math.ceil((obj.b - obj.a) / 16)), parte = null;
  aviso("Generando…");
  try {
    let opciones;
    if (G.modo === "yantra") {
      const {clip} = await api("/api/estudio/capturar", {motor, parte, compases});   // tal cual está en Yantra (sin la armonía del tema)
      opciones = [clip];
    } else {
      const r = await api("/api/estudio/generar", {motor, parte, compases, ajustes: ajustesGenerar(motor), cuantas: 8, armonia: bloqueEn(obj.a),
        desde_bloque: Math.floor(obj.a / 16) - ((bloqueEn(obj.a) || {}).desde || 0), en_parte: compasEnParte(Math.floor(obj.a / 16)),
        seeds: mismas || undefined, armonia_modo: G.armonia || "pura"});
      opciones = r.candidatas.map((k) => Object.assign(k.clip, {seed: k.seed}));
    }
    const largo = fc ? fc.nb * TPC : (obj.b - obj.a) * 6;
    const ops = opciones.map((c) => Object.assign(c, {notas: c.notas.filter((n) => n[0] < largo)}));
    if (fc) enClip(fc, "generar", ops);
    else empezarPropuesta("generar", obj, ops);
  } catch (e) { aviso(e.message, true); }
}

async function variarAqui(nuevaSeed) {
  const obj = P ? {pista: P.pista, a: P.a, b: P.b} : objetivo();
  if (!obj) return aviso("Marca un tramo en una pista o elige una región", true);
  if (esPercusion(obj.pista)) return aviso("En la batería y los samples: Generar (beat o fill) o edita los pasos en Notas", true);
  const base = P && P.tipo === "variar" ? P.base : notasEn(obj.pista, obj.a, obj.b);
  if (!base.length) return aviso("Ahí no suena nada para variar: genera primero (G)", true);
  const compases = Math.max(1, Math.ceil((obj.b - obj.a) / 16)), largo = (obj.b - obj.a) * 6;
  const rb = regionBajo(obj), madre = (rb && E.arreglo.clips[rb.clip]) || {};
  try {
    const bq = bloqueEn(obj.a) || {};
    const r = await api("/api/estudio/mutar", {notas: base, compases, opciones: VAR, cuantas: 8, tonica: bq.tonica, escala: bq.escala});
    const nombre = (madre.nombre || "Variación").split(" · var")[0];
    const ops = r.candidatas.map((k, i) => ({nombre: `${nombre} · var ${i + 1}`, notas: k.notas.filter((n) => n[0] < largo), seed: k.seed,
      motor: madre.motor || obj.pista, estilo: madre.estilo || "", familia: madre.familia || (rb ? rb.clip : ""), distancia: k.distancia,
      contexto: contextoDe(obj.a, obj.b)}));
    empezarPropuesta("variar", obj, ops);
    P.base = base;
  } catch (e) { aviso(e.message, true); }
}

// Composición: variaciones de un motivo (inversión, al revés, rotar, otro modo…) y armonizador (voces que acompañan).
const ARM = {destino: localStorage.getItem("estudio:armDestino") || ""};
const pistasDeNotas = (menos) => E.arreglo.pistas.filter((p) => p.tipo === "notas" && p.id !== menos);

async function variacionesAqui() {
  const obj = objetivo();
  if (!obj) return aviso("Marca un tramo en una pista o elige una región", true);
  if (esPercusion(obj.pista)) return aviso("Las variaciones del motivo son para pistas de notas", true);
  const base = notasEn(obj.pista, obj.a, obj.b);
  if (!base.length) return aviso("Ahí no suena nada: genera primero (G)", true);
  const compases = Math.max(1, Math.ceil((obj.b - obj.a) / 16)), largo = (obj.b - obj.a) * 6;
  const rb = regionBajo(obj), madre = (rb && E.arreglo.clips[rb.clip]) || {};
  try {
    const bq = bloqueEn(obj.a) || {};
    const r = await api("/api/estudio/variaciones", {notas: base, compases, tonica: bq.tonica, escala: bq.escala});
    const nombre = (madre.nombre || "Motivo").split(" · ")[0];
    empezarPropuesta("motivo", obj, r.candidatas.map((k) => ({nombre: `${nombre} · ${k.nombre.toLowerCase()}`, notas: k.notas.filter((n) => n[0] < largo),
      motor: madre.motor || obj.pista, estilo: madre.estilo || "", familia: madre.familia || (rb ? rb.clip : ""), contexto: contextoDe(obj.a, obj.b)})));
  } catch (e) { aviso(e.message, true); }
}

async function armonizarAqui(nuevaSeed) {
  const src = P && P.tipo === "armonizar" ? {pista: P.origen, a: P.a, b: P.b} : objetivo();
  if (!src) return aviso("Marca un tramo en una pista o elige una región", true);
  if (esPercusion(src.pista)) return aviso("Armonizar parte de una melodía: elige una pista de notas", true);
  const destinos = pistasDeNotas(src.pista);
  if (!destinos.length) return aviso("Hace falta otra pista de notas para poner la voz nueva", true);
  const destino = (destinos.find((p) => p.id === ARM.destino) || destinos[0]).id;
  const base = notasEn(src.pista, src.a, src.b);
  if (!base.length) return aviso("Ahí no suena nada para armonizar", true);
  const compases = Math.max(1, Math.ceil((src.b - src.a) / 16)), largo = (src.b - src.a) * 6;
  try {
    const bq = bloqueEn(src.a) || {};
    if (P) { P = null; api("/api/estudio/escuchar", {}).catch(() => {}); }
    const r = await api("/api/estudio/armonizar", {notas: base, compases, tonica: bq.tonica, escala: bq.escala, seed: nuevaSeed ? undefined : (P && P.seedArm)});
    const nombre = ((E.arreglo.pistas.find((p) => p.id === src.pista) || {}).nombre || "Melodía");
    empezarPropuesta("armonizar", {pista: destino, a: src.a, b: src.b}, r.candidatas.map((k) => ({nombre: `${nombre} · ${k.nombre.toLowerCase()}`, notas: k.notas.filter((n) => n[0] < largo),
      seed: r.seed, motor: destino, estilo: "", familia: "", contexto: contextoDe(src.a, src.b), suena: {pista: src.pista, notas: base}})));
    if (P) P.origen = src.pista;
  } catch (e) { aviso(e.message, true); }
}

// Notas: sube o baja un compás del tramo por grados (sin mutar). Queda como un clip nuevo en su lugar.
function transponerCompas(obj, compas, k) {
  const largo = (obj.b - obj.a) * 6, notas = notasEn(obj.pista, obj.a, obj.b);
  if (!notas.length) return;
  const esc = escalaDe(bloqueEn(obj.a + compas * 16));
  const nuevas = notas.map(([t, n, v, d]) => [t, Math.floor(t / TPC) === compas ? porGrados(n, k, esc) : n, v, d]);
  const rb = regionBajo(obj), madre = (rb && E.arreglo.clips[rb.clip]) || {};
  // Si la región ocupa justo el tramo, empieza en el clip y nadie más usa ese clip: se cambian sus
  // notas ahí mismo (el banco no se llena de copias por cada ▲▼).
  if (rb && rb.desde === obj.a && rb.pasos === obj.b - obj.a && !(rb.recorte || 0) && !rb.transponer
      && E.arreglo.regiones.filter((r) => r.clip === rb.clip).length === 1 && madre.compases * 16 >= rb.pasos) {
    const L = madre.compases * TPC;
    cambio(() => { madre.notas = madre.notas.map(([t, n, v, d]) => [t, t < largo && Math.floor(t / TPC) === compas ? porGrados(n, k, esc) : n, v, d]).filter((x) => x[0] < L); });
    elegir([rb.id]); pintar();
    return;
  }
  const cid = id("c"), rid = id("r"), compases = Math.ceil((obj.b - obj.a) / 16);
  cambio((a) => {
    a.clips[cid] = {nombre: madre.nombre || "Notas", origen: madre.origen || "", motor: madre.motor || obj.pista, parte: madre.parte || "",
      estilo: madre.estilo || "", seed: madre.seed || "", fav: false, familia: madre.familia || (rb ? rb.clip : ""),
      contexto: contextoDe(obj.a, obj.b), compases, notas: nuevas.filter((n) => n[0] < largo)};
    vaciar(obj.a, obj.b, [obj.pista]);
    a.regiones.push({id: rid, pista: obj.pista, clip: cid, desde: obj.a, pasos: obj.b - obj.a, recorte: 0, transponer: 0, calla_fin: 0, silencios: []});
  });
  elegir([rid]); pintar();
}

// --- Pintar el editor ---

// Al redibujar el editor, cada caja con scroll (la grilla de la batería, el panel derecho…) vuelve a
// donde estaba: antes un clic al final de un beat largo devolvía el scroll al comienzo.
function pintarEditor() {
  const ed = $("es-editor");
  const scrolls = ed ? [...ed.querySelectorAll("*")].filter((x) => x.scrollLeft || x.scrollTop)
    .map((x) => [`${x.tagName}.${x.className}`, [...ed.querySelectorAll(`${x.tagName}`)].filter((y) => y.className === x.className).indexOf(x), x.scrollLeft, x.scrollTop]) : [];
  const edTop = ed ? ed.scrollTop : 0;
  pintarEditor0();
  if (!ed) return;
  ed.scrollTop = edTop;
  for (const [clave, i, l, t] of scrolls) {
    const [tag, ...cls] = clave.split(".");
    const x = [...ed.querySelectorAll(tag)].filter((y) => y.className === cls.join("."))[i];
    if (x) { x.scrollLeft = l; x.scrollTop = t; }
  }
}
function pintarEditor0() {
  const obj = objetivo(), rs = elegidas();
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const tecla = (t) => t ? el("kbd", {textContent: t}) : null;
  const herr = (txt, k, fn, ok, titulo) => el("button", {type: "button", onclick: fn, disabled: !ok, title: titulo || txt}, [txt, tecla(k)]);
  // Cabecera: qué está elegido y las herramientas (siempre con botón).
  let titulo = "Nada elegido";
  if (P) titulo = P.tipo === "armonia" ? `Progresiones para el bloque ${P.bloque + 1}` : `${P.tipo === "generar" ? "Generando" : P.tipo === "motivo" ? "Variaciones del motivo" : P.tipo === "armonizar" ? "Armonizando" : "Variando"} · ${pasoTexto(P.a)} → ${pasoTexto(P.b)} · ${(E.arreglo.pistas.find((p) => p.id === P.pista) || {}).nombre || ""}`;
  else if (transSel()) titulo = `Transición · ${(RECETAS_T.find((r) => r[0] === transSel().receta) || ["", ""])[1]}`;
  else if (E.tab === "estructura") titulo = `${E.arreglo.tema.nombre} · ${E.arreglo.tema.tonica} ${NOMBRE_ESCALA(E.arreglo.tema.escala)} · ${E.arreglo.partes.length} partes`;
  else if (E.tab === "armonia" && E.arreglo.armonia[E.armSel ?? 0]) titulo = `Armonía · ${textoBloque(E.arreglo.armonia[E.armSel ?? 0])}`;
  else if (E.rango) titulo = `Tramo ${pasoTexto(E.rango.a)} → ${pasoTexto(E.rango.b)} · ${largoTexto(E.rango.b - E.rango.a)}${E.rango.p1 > E.rango.p0 ? ` · ${E.rango.p1 - E.rango.p0 + 1} pistas` : ` · ${E.arreglo.pistas[E.rango.p0].nombre}`}`;
  else if (rs.length > 1) titulo = `${rs.length} regiones`;
  else if (rs.length === 1) titulo = esLoop(rs[0]) ? `Loop ${rs[0].slot}` : `${E.arreglo.clips[rs[0].clip].nombre} · ${pasoTexto(rs[0].desde)} · ${largoTexto(rs[0].pasos)}`;
  $("ed-titulo").textContent = titulo;
  if (!$("ed-alto")) $("ed-titulo").after(el("button", {type: "button", id: "ed-alto", className: "ed-alto", title: "Editor más alto o más bajo (Alt + ↑)",
    onclick: () => altoEditor()}));
  $("ed-alto").textContent = E.alto ? "▾" : "▴";
  if (P) {
    const o = P.opciones[P.i];
    $("ed-herr").replaceChildren(
      el("span", {className: "ed-op", textContent: `Opción ${P.i + 1} de ${P.opciones.length}${o.seed ? ` · seed ${o.seed}` : ""}`}),
      herr("◀", "←", () => moverPropuesta(-1), P.opciones.length > 1, "Opción anterior"),
      herr("▶", "→", () => moverPropuesta(1), P.opciones.length > 1, "Opción siguiente"),
      herr("Otras 8", "", () => (P.tipo === "generar" ? generarAqui() : P.enLugar ? (terminarPropuesta(), mutarSeleccion()) : P.tipo === "armonia" ? (() => { const b = P.bloque; terminarPropuesta(); proponerArmonia(b); })() : P.tipo === "armonizar" ? armonizarAqui(true) : variarAqui(true)), P.tipo !== "motivo", P.tipo === "motivo" ? "Las variaciones del motivo son siempre las mismas" : "Otras 8"),
      el("button", {type: "button", className: "es-primario", onclick: aceptarPropuesta}, ["Aceptar", tecla("Enter")]),
      herr("Cancelar", "Esc", terminarPropuesta, true));
  } else {
    $("ed-herr").replaceChildren(
      herr("Generar", "G", generarAqui, !!obj, "Opciones nuevas en el tramo o la región"),
      herr("Variar", "V", () => variarAqui(), !!obj, "Mutaciones de lo que suena ahí"),
      herr("Variaciones", "", variacionesAqui, !!obj, "Inversión, al revés, rotar, otro modo… del motivo que suena ahí"),
      herr("Armonizar", "", () => armonizarAqui(true), !!obj, "Una voz que acompaña la melodía: octavas, terceras, contrapunto, bajos"),
      el("select", {"aria-label": "Pista de la voz nueva", title: "Dónde queda la voz que arma «Armonizar»",
        onchange: (ev) => { ARM.destino = ev.target.value; localStorage.setItem("estudio:armDestino", ARM.destino); }},
        pistasDeNotas(obj && obj.pista).map((p) => el("option", {value: p.id, textContent: `→ ${p.nombre}`, selected: p.id === ARM.destino}))),
      herr("Partir", "S", dividir, rs.length > 0 && !!E.punto, "Parte la región en el punto marcado"),
      herr("Transición", "T", agregarTransicion, !!E.rango || !!E.punto, "Abre el hueco en la zona marcada y mete fill, crash en el uno, FX y sinte"),
      herr("Mezcla", "", () => agregarMezcla(), true, "Herramientas de DJ en la zona marcada, encima de la transición elegida o al final de la parte"),
      herr("Duplicar", "Ctrl+D", duplicar, !!E.rango || rs.length > 0),
      herr("Copiar", "Ctrl+C", copiar, !!E.rango || rs.length > 0),
      herr("Pegar", "Ctrl+V", () => pegar(), !!E.portapapeles && !!E.punto),
      herr("Borrar", "Supr", borrar, !!E.rango || rs.length > 0),
      herr("Deshacer", "Ctrl+Z", deshacer, E.historia.length > 0));
  }
  $("ed-tabs").replaceChildren(...TABS.map(([k, t, atajo]) => el("button", {type: "button", role: "tab", "aria-selected": E.tab === k ? "true" : "false",
    onclick: () => { E.tab = k; localStorage.setItem("estudio:tab", k); if (k === "secuencia") altoEditor(true); pintarEditor(); }}, [t, atajo ? tecla(atajo) : null])));
  const cuerpo = $("ed-cuerpo");
  cuerpo.replaceChildren();
  if (TAB_VIEJA[E.tab]) E.tab = TAB_VIEJA[E.tab];
  if (transSel() && !P) { pintarTransicion(cuerpo, transSel()); pintarAyuda(); return; }
  if (mzSel() && !P) { pintarMezcla(cuerpo, mzSel()); pintarAyuda(); return; }
  if (E.tab === "secuencia") pintarTabSecuencia(cuerpo, obj);
  else if (E.tab === "auto") pintarTabAuto(cuerpo);
  else if (E.tab === "armonia") pintarTabArmonia(cuerpo);
  else if (E.tab === "estructura") pintarTabEstructura(cuerpo);
  else pintarInspector(cuerpo);
  pintarAyuda();
}


function pintarTabArmonia(cuerpo) {
  const bs = E.arreglo.armonia, i = Math.min(E.armSel ?? 0, bs.length - 1), b = bs[i];
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  if (!b) return;
  const tema = armoniaTema(E.arreglo);
  const setTema = (k, v) => cambio((a) => { const x = typeof k === "object" ? k : {[k]: v}; Object.assign(armoniaTema(a), x); oirAcordes(a, a.armonia.filter((y) => y.propia === false), Object.keys(x)); });
  const setBloque = (k, v) => cambio((a) => { const x = typeof k === "object" ? k : {[k]: v}; Object.assign(b, x); oirAcordes(a, [b], Object.keys(x)); });
  const pad = E.arreglo.pistas.find((p) => p.id === "pads");
  cuerpo.append(el("div", {className: "arm-cols"}, [
    el("div", {className: "arm-col"}, [
      el("div", {className: "arm-tit"}, [el("b", {textContent: "Armonía del tema"}),
        el("small", {className: "es-ayuda", textContent: `la usan ${bs.filter((x) => x.propia === false).length} de ${bs.length} bloques`})]),
      el("div", {className: "ed-campos ancho"}, controlesArmonia(tema, setTema, null))]),
    el("div", {className: "arm-col"}, [
      el("div", {className: "arm-tit"}, [boton("◀", () => { E.armSel = Math.max(0, i - 1); pintar(); }, {disabled: i === 0}),
        el("b", {textContent: `Bloque ${i + 1} de ${bs.length} · compases ${b.desde + 1}–${b.desde + b.compases}`}),
        boton("▶", () => { E.armSel = Math.min(bs.length - 1, i + 1); pintar(); }, {disabled: i === bs.length - 1})]),
      el("div", {className: "x-chips"}, [
        boton("Usa la armonía del tema", () => cambio(() => { b.propia = false; }), {"aria-pressed": b.propia === false ? "true" : "false", title: "Como una parte sin armonía propia en la app: si cambias la del tema, este bloque cambia"}),
        boton("Tiene la suya", () => cambio(() => { b.propia = true; }), {"aria-pressed": b.propia !== false ? "true" : "false"})]),
      b.propia === false ? el("p", {className: "es-ayuda", textContent: `Suena la del tema: ${textoBloque(b)}.`})
        : el("div", {className: "ed-campos ancho"}, controlesArmonia(b, setBloque, i)),
      el("div", {className: "x-chips"}, [
        boton("Copiar  Ctrl+C", () => copiarBloque(i)),
        boton("Cortar  Ctrl+X", () => cortarBloque(i), {disabled: bs.length < 2}),
        boton("Pegar  Ctrl+V", () => pegarBloque(i), {disabled: !E.copiaArm, title: "Con un clic dentro del bloque: lo parte ahí y pega desde ese punto; si no, reemplaza el bloque entero"}),
        boton("Partir en el punto  S", () => partirBloque(i, E.punto ? Math.round(E.punto.paso / 16) : b.desde + Math.floor(b.compases / 2))),
        boton("Unir con el anterior", () => { E.armSel = i - 1; unirBloque(i - 1); }, {disabled: i === 0}),
        boton("Unir con el siguiente", () => unirBloque(i), {disabled: i === bs.length - 1}),
        boton("Quitar este bloque  Supr", () => quitarBloque(i), {disabled: bs.length < 2, title: "Sus compases los cubre el bloque de al lado"}),
        boton("Juntar los iguales seguidos", juntarIguales, {title: "Los trozos seguidos con la misma armonía (por ejemplo un viaje partido por una transición) pasan a ser uno solo, de corrido"}),
        boton("Uno por parte", armoniaPorPartes),
        boton("Proponer progresiones  G", () => proponerArmonia(i)),
        pad ? boton("Congelar el pad en un clip", () => congelarPad(i), {title: "El pad en vivo de este bloque pasa a ser un clip en la pista del pad (para editarlo a mano)"}) : null]),
      pad ? el("label", {className: "ce-fila"}, [el("input", {type: "checkbox", checked: !!pad.vivo, onchange: (ev) => cambio(() => { pad.vivo = ev.target.checked; })}),
        "El pad toca en vivo esta armonía (sin clips: cambia al tiro)"]) : null,
      el("p", {className: "es-ayuda", textContent: "Con el pad en vivo, cambiar la progresión se oye al tiro. Lo que se generó siguiendo los acordes se rehace solo con su misma seed; en «Solo el pad» el bajo y los sintes no cambian."})]),
    panelTonica()]));
}

function pintarTabEstructura(cuerpo) {
  const a = E.arreglo, t = a.tema;
  const i = Math.min(E.parteSel ?? 0, a.partes.length - 1), p = a.partes[i];
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  cuerpo.append(el("div", {className: "ed-campos ancho"}, [
    grupo("Tema", el("input", {value: t.nombre, onchange: (ev) => cambio(() => { t.nombre = ev.target.value.slice(0, 48) || "Tema"; })})),
    grupo("Tónica y escala del tema", el("div", {className: "x-chips"}, [
      el("select", {onchange: (ev) => cambio((x) => { const antes = t.tonica; t.tonica = ev.target.value; for (const b of x.armonia) if (b.tonica === antes) b.tonica = t.tonica; })},
        E.notasNombres.map((n) => el("option", {value: n, textContent: n, selected: n === t.tonica}))),
      el("select", {onchange: (ev) => cambio((x) => { const antes = t.escala; t.escala = ev.target.value; for (const b of x.armonia) if (b.escala === antes) b.escala = t.escala; })},
        Object.keys(E.escalas).map((n) => el("option", {value: n, textContent: NOMBRE_ESCALA(n), selected: n === t.escala})))])),
    grupo("BPM", el("input", {type: "number", min: 60, max: 200, value: t.bpm, style: {width: "70px"}, title: "El tempo real lo pone la máquina maestra; este es el del tema (para la Circuit)",
      onchange: (ev) => cambio(() => { t.bpm = Math.max(60, Math.min(200, parseInt(ev.target.value) || 140)); })})),
    p ? grupo(`Parte ${i + 1} de ${a.partes.length} · desde el compás ${inicioDe(i) + 1}`, el("div", {className: "x-chips"}, [
      boton("◀", () => { E.parteSel = Math.max(0, i - 1); pintar(); }, {disabled: i === 0}),
      boton("▶", () => { E.parteSel = Math.min(a.partes.length - 1, i + 1); pintar(); }, {disabled: i === a.partes.length - 1})])) : null,
    p ? grupo("Nombre", el("input", {value: p.nombre, onchange: (ev) => cambio(() => { p.nombre = ev.target.value.slice(0, 32); })})) : null,
    p ? grupo("Escena del Taller", el("div", {className: "x-chips"}, [
      boton(p.escena ? "Abrir en el Taller" : "Componer en el Taller", () => irAlTaller(i), {title: "Beat, bajo y sintes de esta parte"})])) : null,
    p ? grupo("Tipo", el("select", {onchange: (ev) => cambio(() => { p.tipo = ev.target.value; })},
      TIPOS_PARTE.map(([v, n]) => el("option", {value: v, textContent: n, selected: (p.tipo || "") === v})))) : null,
    p ? grupo(`Largo ${p.compases} compases`, el("div", {className: "x-chips"}, [
      boton("−4", () => cambiarLargoParte(i, -4)), boton("−1", () => cambiarLargoParte(i, -1)),
      boton("+1", () => cambiarLargoParte(i, 1)), boton("+4", () => cambiarLargoParte(i, 4))])) : null,
    p ? grupo(`Energía ${Math.round((p.energia ?? 0.5) * 100)} %`, el("input", {type: "range", min: 0, max: 100, value: Math.round((p.energia ?? 0.5) * 100),
      onchange: (ev) => cambio(() => { p.energia = ev.target.value / 100; })})) : null,
    p ? grupo("La energía se oye (todo el tema)", el("label", {className: "antes", title: "Al tocar, sin cambiar tus clips: 50 % deja todo igual; más o menos cambia la fuerza de secuencias, bajo y batería. Con 35 % o menos sale la capa del beat, con 20 % o menos también la caja, y con 80 % o más entra la capa a contratiempo."},
      [el("input", {type: "checkbox", checked: !!a.energia_suena, onchange: (ev) => cambio((x) => { x.energia_suena = ev.target.checked; })}), " activada"])) : null,
    ...(p ? gruposCria(a, i, p, boton, grupo) : []),
    p ? grupo("Parte", el("div", {className: "x-chips"}, [
      boton("◀ Mover antes", () => moverParte(i, -1), {disabled: i === 0}), boton("Mover después ▶", () => moverParte(i, 1), {disabled: i === a.partes.length - 1}),
      boton("+ Parte nueva antes", () => agregarParte(i, false, true, cuantasPartes)),
      boton("+ Parte nueva después", () => agregarParte(i, false, false, cuantasPartes)), boton("Duplicar con todo", () => agregarParte(i, true)),
      el("label", {className: "antes"}, ["Cuántas nuevas ", el("input", {type: "number", min: 1, max: 32, value: cuantasPartes, style: {width: "56px"},
        onchange: (ev) => { cuantasPartes = Math.max(1, Math.min(32, parseInt(ev.target.value) || 1)); ev.target.value = cuantasPartes; }})]),
      boton("Borrar con todo", () => borrarParte(i))])) : null,
    el("p", {className: "es-ayuda", textContent: "Cambiar el largo, mover, duplicar o borrar una parte corre todo lo que sigue (regiones y armonía)."})]));
}

async function irAlTaller(i) { await guardarPendiente(); location.href = `/taller?parte=${i + 1}`; }

// --- Criar el tema desde una escena madre (goa/web/criar.js) ---
function gruposCria(a, i, p, boton, grupo) {
  const op = Object.assign({seed: 1, reservar: [], octava: false, sin_final: false, vaciar: false, intruso: false}, a.cria);
  const madre = a.partes.findIndex((x) => x.cria && x.cria.madre);
  const uno = a.partes.findIndex((x) => x.punto === 1);
  const correr = (im, solo, preparar) => {
    let res;
    cambio((x) => { if (preparar) preparar(x); x.cria = Object.assign({}, op, x.cria); res = Criar.criar(x, im, x.cria, solo); });
    pintar();
    aviso(res.error || `${res.hechas} clips criados${res.respetadas ? ` · ${res.respetadas} con algo hecho a mano, sin tocar` : ""}`, !!res.error);
  };
  const opcion = (k, v) => { cambio((x) => { x.cria = Object.assign({}, op, {[k]: v}); }); pintar(); };
  const marca = (txt, puesta, fn, title) => el("label", {className: "antes", title: title || ""}, [el("input", {type: "checkbox", checked: puesta, onchange: (ev) => fn(ev.target.checked)}), " " + txt]);
  const res = [grupo("Criar el tema", el("div", {className: "x-chips"}, [
    uno >= 0 ? boton("Criar desde las ★", () => correr(uno), {title: "Cada arco sale de la ★ de su cima; si está vacía, de la anterior. Lo hecho a mano no se pisa"})
      : boton(`Criar desde «${p.nombre}»`, () => correr(i), {title: "Esta es la madre (el clímax): las demás partes reciben una versión según su energía. Lo hecho a mano no se pisa"}),
    ...(madre >= 0 && madre !== i ? [boton(`Volver a criar (madre: ${a.partes[madre].nombre})`, () => correr(madre))] : []),
    boton("Otro tema (seed)", () => correr(madre >= 0 ? madre : i, undefined, (x) => { x.cria = Object.assign({}, op, {seed: (op.seed + 1) % 65536}); }))]))];
  if (madre >= 0 && madre !== i) {
    const cr = p.cria || {};
    res.push(grupo("Esta parte", el("div", {className: "x-chips"}, [
      boton("Otra versión", () => correr(madre, i, (x) => { const y = x.partes[i]; y.cria = Object.assign({}, y.cria, {seed: ((y.cria || {}).seed || 0) + 1, candado: false}); })),
      boton(cr.candado ? "🔒 Fija" : "🔓 Libre", () => { cambio((x) => { x.partes[i].cria = Object.assign({}, x.partes[i].cria, {candado: !cr.candado}); }); pintar(); }, {title: "Con candado, volver a criar no la cambia"})])));
  }
  res.push(grupo("Punto de composición", el("div", {className: "x-chips"}, [0, 1, 2, 3].map((n) =>
    boton((p.punto || 0) === n ? `● ${n ? "★" + n : "no"}` : n ? "★" + n : "no", () => {
      cambio((x) => { x.partes.forEach((q, j) => { if (j === i || (n && q.punto === n)) delete q.punto; }); if (n) x.partes[i].punto = n; });
      pintar();
    }, {title: ["Se cría de las otras", "Cima del primer arco (la que se compone primero)", "Cima del segundo arco", "Cima del tercer arco"][n]})))));
  res.push(grupo("Guardar para el clímax", el("div", {className: "x-chips"}, [
    ...a.pistas.filter((x) => x.tipo === "notas" && x.id !== "pads" && x.id !== "bajo").map((x) => marca(x.nombre, op.reservar.includes(x.id),
      (si) => opcion("reservar", si ? [...op.reservar, x.id] : op.reservar.filter((y) => y !== x.id)), "La primera secuencia (el lead) siempre suena")),
    marca("la octava alta", op.octava, (v) => opcion("octava", v))])),
    grupo("Sorpresas (al volver a criar)", el("div", {className: "x-chips"}, [
      marca("motivo sin final", op.sin_final, (v) => opcion("sin_final", v), "Antes del clímax el lead no toca el último tiempo de su frase"),
      marca("vaciar antes de subir", op.vaciar, (v) => opcion("vaciar", v), "Sin bombo los 2 compases antes de la madre"),
      marca("intruso", op.intruso, (v) => opcion("intruso", v), "La primera secuencia guardada asoma 1 compás en dos partes anteriores")])));
  return res;
}

// --- Temas: nuevo, guardar, abrir ---

// Etapa 5: el tema sale a Yantra Vivo y a la Circuit.
function seccionVivo(t) {
  const sec = el("section", {className: "t-sec"});
  const campo = (txt, hijo) => el("label", {className: "ed-grupo"}, [txt, hijo]);
  const avisos = el("div", {className: "t-avisos"}, [el("span", {className: "es-ayuda", textContent: "Revisando…"})]);
  const lista = el("div", {className: "t-lista"});
  const pintarLista = (vivo) => lista.replaceChildren(...(vivo.length ? vivo.map((x) => el("div", {className: "auto-chip"}, [
    `${x.nombre} · ${x.compases} c · ${x.bpm} BPM${x.circuit_proyecto ? ` · Circuit ${x.circuit_proyecto}` : ""} · ${new Date(x.exportado * 1000).toLocaleString()}`,
    el("button", {type: "button", textContent: "×", title: "Sacar de Yantra Vivo", onclick: async () => {
      if (!confirm(`¿Sacar «${x.nombre}» de Yantra Vivo?`)) return;
      pintarLista((await api("/api/estudio/vivo/borrar", {archivo: x.archivo})).vivo);
    }})])) : [el("span", {className: "es-ayuda", textContent: "Todavía no exportaste temas al vivo."})]));
  const pintarAvisos = (av) => avisos.replaceChildren(...(av.length ? av.map(([n, txt]) => el("div", {className: n === "error" ? "t-error" : "t-aviso", textContent: (n === "error" ? "✕ " : "! ") + txt}))
    : [el("div", {className: "t-ok", textContent: "✓ Listo para el vivo"})]));
  fetch("/api/estudio/chequeo").then((r) => r.json()).then((d) => { pintarAvisos(d.avisos || []); pintarLista(d.vivo || []); }).catch(() => {});
  const num = (clave, max) => el("input", {type: "number", min: 0, max, value: t[clave] || 0, style: {width: "70px"},
    onchange: (ev) => cambio((a) => { a.tema[clave] = Math.max(0, Math.min(max, parseInt(ev.target.value) || 0)); })});
  sec.append(el("h3", {textContent: "Enviar a Yantra Vivo y a la Circuit"}),
    el("div", {className: "ed-campos"}, [
      campo("Proyecto de la Circuit (1-64, 0 = no cambia)", el("span", {className: "auto-fila"}, [num("circuit_proyecto", 64),
        el("button", {type: "button", textContent: "Cargar ya", title: "Program Change por el canal 16: la Circuit cambia de proyecto ahora",
          onclick: () => t.circuit_proyecto ? api("/api/estudio/circuit_proyecto", {proyecto: t.circuit_proyecto}).then(() => aviso(`Circuit: proyecto ${t.circuit_proyecto}`)).catch((e) => aviso(e.message, true)) : aviso("Elige el número del proyecto", true)})])),
      campo("Escena de la MC-101 (0 = no cambia)", num("mc_escena", 128))]),
    avisos,
    el("div", {className: "x-chips"}, [
      el("button", {type: "button", className: "es-primario", textContent: "Exportar a Yantra Vivo", onclick: async () => {
        try {
          const r = await api("/api/estudio/exportar", {});
          pintarAvisos(r.avisos); pintarLista(r.vivo);
          aviso(`«${t.nombre}» quedó en Yantra Vivo${r.avisos.length ? " (revisa los avisos)" : ""}`);
        } catch (e) { aviso(e.message, true); }
      }}),
      el("button", {type: "button", textContent: "Descargar .ncs para la Circuit", title: "Proyecto con BPM, escala y el kit de la batería, con los patrones vacíos (las notas las manda Yantra). Cárgalo con Components.",
        onclick: async () => {
          const r = await fetch("/api/estudio/ncs");
          if (!r.ok) { aviso((await r.json()).error, true); return; }
          const url = URL.createObjectURL(await r.blob());
          el("a", {href: url, download: `${t.nombre}.ncs`}).click();
          setTimeout(() => URL.revokeObjectURL(url), 2000);
        }})]),
    el("h3", {textContent: "En Yantra Vivo"}), lista,
    el("a", {href: "/vivo", target: "_blank", textContent: "Abrir Yantra Vivo (setlist y puentes) →", style: {color: "var(--acc)"}}));
  return sec;
}

async function abrirTemas() {
  const caja = $("es-temas");
  let lista = [];
  try { lista = (await api("/api/estudio/temas")).temas; } catch (_) { /* sin temas */ }
  const t = E.arreglo.tema, f = {nombre: "Tema nuevo", tonica: t.tonica, escala: t.escala, bpm: t.bpm, plantilla: "", partes: 8, compases: 16};
  const campo = (txt, hijo) => el("label", {className: "ed-grupo"}, [txt, hijo]);
  const cerrar = () => { caja.hidden = true; };
  caja.replaceChildren(el("div", {className: "t-caja"}, [
    el("header", {className: "x-top"}, [el("b", {textContent: "Temas"}), el("button", {type: "button", textContent: "Cerrar", onclick: cerrar})]),
    el("section", {className: "t-sec"}, [
      el("h3", {textContent: `Este tema: ${t.nombre}`}),
      el("div", {className: "x-chips"}, [
        el("button", {type: "button", className: "es-primario", textContent: "Guardar", onclick: async () => {
          try { await api("/api/estudio/tema/guardar", {}); aviso(`«${t.nombre}» guardado`); abrirTemas(); } catch (e) { aviso(e.message, true); } }}),
        el("button", {type: "button", textContent: "Guardar como…", onclick: async () => {
          const n = prompt("Nombre del tema", t.nombre); if (!n) return;
          try { const r = await api("/api/estudio/tema/guardar", {nombre: n}); E.arreglo.tema.nombre = n; pintar(); aviso(`Guardado como «${n}»`); abrirTemas(); } catch (e) { aviso(e.message, true); } }})])]),
    seccionVivo(t),
    el("section", {className: "t-sec"}, [
      el("h3", {textContent: "Tema nuevo"}),
      el("div", {className: "ed-campos"}, [
        campo("Nombre", el("input", {value: f.nombre, oninput: (ev) => { f.nombre = ev.target.value; }})),
        campo("Tónica", el("select", {onchange: (ev) => { f.tonica = ev.target.value; }}, E.notasNombres.map((n) => el("option", {value: n, textContent: n, selected: n === f.tonica})))),
        campo("Escala", el("select", {onchange: (ev) => { f.escala = ev.target.value; }}, Object.keys(E.escalas).map((n) => el("option", {value: n, textContent: NOMBRE_ESCALA(n), selected: n === f.escala})))),
        campo("BPM", el("input", {type: "number", value: f.bpm, style: {width: "70px"}, oninput: (ev) => { f.bpm = parseInt(ev.target.value) || 140; }})),
        campo("Partes", el("select", {onchange: (ev) => {
          f.plantilla = ev.target.value;
          const p = E.plantillas.find((x) => x.clave === f.plantilla);
          if (p && (E.vestidas || []).includes(p.clave)) { f.bpm = p.bpm; ev.target.closest("section").querySelector('input[type="number"]').value = p.bpm; }
        }}, [
          el("option", {value: "", textContent: "Vacío: 8 partes de 16 compases"}),
          ...E.plantillas.map((p) => el("option", {value: p.clave, textContent: `${(E.vestidas || []).includes(p.clave) ? "★ " : ""}${p.nombre} (${p.partes} partes)`}))]))]),
      el("p", {className: "es-ayuda", textContent: "★ se compone al crearla: la misma forma sale distinta cada vez (largos, capas, transiciones, armonía)."}),
      el("button", {type: "button", className: "es-primario", textContent: "Crear el tema nuevo", onclick: async () => {
        if (!confirm("El tema que tienes abierto se reemplaza. ¿Lo guardaste? (Guardar arriba)")) return;
        try {
          const r = await api("/api/estudio/nuevo", f);
          E.arreglo = r.arreglo; E.rev = r.arreglo.rev || 0; E.historia = []; elegir([]); E.rango = null; E.parteSel = 0; E.armSel = 0; E.tab = "estructura";
          cerrar(); pintar(); aviso(`Tema nuevo: «${r.arreglo.tema.nombre}»`);
        } catch (e) { aviso(e.message, true); }
      }})]),
    el("section", {className: "t-sec"}, [
      el("h3", {textContent: "Abrir un tema guardado"}),
      lista.length ? el("div", {className: "t-lista"}, lista.map((x) => el("button", {type: "button", onclick: async () => {
        if (!confirm(`¿Abrir «${x.nombre}»? El tema abierto se reemplaza (guárdalo antes).`)) return;
        try {
          const r = await api("/api/estudio/tema/abrir", {archivo: x.archivo});
          E.arreglo = r.arreglo; E.rev = r.arreglo.rev || 0; E.historia = []; elegir([]); E.rango = null; cerrar(); pintar(); aviso(`Abierto «${x.nombre}»`);
        } catch (e) { aviso(e.message, true); }
      }}, [el("b", {textContent: x.nombre}), el("span", {textContent: ` ${x.tonica || ""} ${x.escala ? NOMBRE_ESCALA(x.escala) : ""} · ${x.compases} compases`})])))
        : el("p", {className: "es-ayuda", textContent: "Todavía no hay temas guardados."})])]));
  caja.hidden = false;
}

function irASecuencia() {
  if (E.tab !== "secuencia") { E.tab = "secuencia"; localStorage.setItem("estudio:tab", "secuencia"); altoEditor(true); }
}

// Una sola pantalla para la pista elegida: batería o samples → librería/generador, kit y grilla de pasos;
// secuencias → la frase (editar con lápiz, pinceles, mutar compases o toda) con los ajustes de Generar
// y de Mutar a la derecha.
function pintarTabSecuencia(cuerpo, obj) {
  const pid = obj ? obj.pista : P ? P.pista : E.punto ? E.punto.pista : null;
  const p = pid ? E.arreglo.pistas.find((x) => x.id === pid) : null;
  if (p && ["bateria", "samples", "kit"].includes(p.tipo)) {
    const col = el("div", {className: "auto-tab"});
    cuerpo.append(col);
    const o = P && P.pista === p.id ? {pista: P.pista, a: P.a, b: P.b} : obj;
    if (o) pintarGrillaBateria(col, o, p);
    pintarGenerarBateria(col, obj, p);
    return;
  }
  if (p && p.tipo === "looper") {
    cuerpo.append(el("p", {className: "es-ayuda", textContent: "El Looper toca los loops de la MC-101: arrástralos del banco a la pista."}));
    return;
  }
  pintarClip(cuerpo);
}

function pintarTabGenerar(cuerpo, obj) {
  const campos = el("div", {className: "ed-campos"});
  pintarGenerar(campos, obj);
  cuerpo.append(campos);
}

function pintarTabVariar(cuerpo, obj) {
  const boton = (txt, fn, extra) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, extra || {}));
  const rehacer = () => { guardarVar(); if (P && P.tipo === "variar") variarAqui(); else pintarEditor(); };
  const chips = (clave, lista) => el("div", {className: "x-chips"}, lista.map(([v, t]) => boton(t, () => { VAR[clave] = v; rehacer(); },
    {"aria-pressed": VAR[clave] === v ? "true" : "false"})));
  const grupo = (txt, hijo) => el("div", {className: "ed-grupo"}, [el("span", {textContent: txt}), hijo]);
  cuerpo.append(el("div", {className: "ed-campos ancho"}, [
    grupo("Densidad", chips("densidad", DIRS.densidad)),
    grupo("Largo de notas", chips("largo", DIRS.largo)),
    grupo("Velocidad", chips("velocidad", DIRS.velocidad)),
    grupo("Ritmo", chips("ritmo", DIRS.ritmo)),
    grupo("Qué muta", el("div", {className: "x-chips"}, QUE.map(([v, t]) => boton(t, () => {
      VAR.que = VAR.que.includes(v) ? VAR.que.filter((x) => x !== v) : VAR.que.concat(v); rehacer();
    }, {"aria-pressed": VAR.que.includes(v) ? "true" : "false"})))),
    grupo(`Intensidad ${Math.round(VAR.intensidad * 100)} %`, el("input", {type: "range", min: 0, max: 100, value: Math.round(VAR.intensidad * 100),
      onchange: (ev) => { VAR.intensidad = ev.target.value / 100; rehacer(); }})),
    grupo("Candados", el("div", {className: "x-chips"}, [["primero", "Primera nota"], ["raiz", "Nota raíz"], ["remate", "Remata"]].map(([v, t]) =>
      boton(t, () => { VAR[v] = !VAR[v]; rehacer(); }, {"aria-pressed": VAR[v] ? "true" : "false"})))),
    obj || P ? null : el("p", {className: "es-ayuda", textContent: "Marca un tramo o elige una región y aprieta Variar."})]));
}

function pintarTabNotas(cuerpo, obj) {
  const o = P ? {pista: P.pista, a: P.a, b: P.b} : obj;
  if (!o) { cuerpo.append(el("p", {className: "es-ayuda", textContent: "Marca un tramo o elige una región para ver sus notas por compás."})); return; }
  const pistaO = E.arreglo.pistas.find((p) => p.id === o.pista);
  if (pistaO && ["bateria", "samples", "kit"].includes(pistaO.tipo)) return pintarGrillaBateria(cuerpo, o, pistaO);
  const notas = P ? P.opciones[P.i].notas : notasEn(o.pista, o.a, o.b);
  const compases = Math.max(1, Math.ceil((o.b - o.a) / 16));
  const roll = el("div", {className: "ed-roll", style: {backgroundImage: svgClip({compases, notas}, 160)}});
  const barras = el("div", {className: "ed-barras", style: {gridTemplateColumns: `repeat(${compases}, minmax(0, 1fr))`}},
    Array.from({length: compases}, (_, c) => el("div", {className: "ed-barra"}, [
      el("span", {textContent: `c${Math.floor(o.a / 16) + c + 1}`}),
      P ? null : el("button", {type: "button", textContent: "▲", title: "Subir un grado (sin mutar)", onclick: () => transponerCompas(o, c, 1)}),
      P ? null : el("button", {type: "button", textContent: "▼", title: "Bajar un grado", onclick: () => transponerCompas(o, c, -1)})])));
  for (let c = 1; c < compases; c++) roll.append(el("div", {className: "es-grilla parte", style: {left: (100 * c / compases) + "%"}}));
  cuerpo.append(el("div", {className: "ed-notas"}, [barras, roll]));
}

function pintarAyuda() {
  const a = $("ed-ayuda");
  const rs = elegidas();
  let txt;
  if (P) txt = "← → opciones · Enter acepta · Esc cancela · Otras 8 pide más";
  else if ((E.estado || {}).grabando) txt = "Grabando perillas: Play en Modo Estudio y mueve las perillas · R o Stop cierra la toma";
  else if (E.rango) txt = "G genera · V varía · Ctrl+C copia · Supr borra · Ctrl+D duplica";
  else if (rs.length) txt = "Barra de arriba: mover · bordes: recortar · arrastrar adentro: marcar un tramo · G · V · S parte";
  else txt = "Arrastra en una pista para marcar un tramo (también encima de una región) · clic en una región la elige";
  const lista = [["Arrastrar en una pista", "marca un tramo"], ["Barra de la región", "mover (Alt: duplicar)"], ["Bordes", "recortar"],
    ["Shift + arrastrar", "callar un tramo"], ["Ctrl + clic", "sumar a la selección"], ["G / V", "generar / variar"],
    ["← → · Enter · Esc", "opciones · aceptar · cancelar"], ["S", "partir en el punto"], ["Ctrl+C X V D Z", "copiar cortar pegar duplicar deshacer"],
    ["Supr", "borrar"], ["A", "pista: patches y automatización"], ["R", "grabar perillas"], ["Doble clic", "abrir el clip"], ["Shift+Tab", "ver/ocultar el detalle"],
    ["Ctrl+Alt+B", "navegador"], ["Alt+H", "pistas finas"], ["Ctrl+L", "loop en la selección"], ["Ctrl+E", "partir"], ["Ctrl+Shift+M", "clip vacío"], ["T", "transición en la zona marcada (← → su seed)"],
    ["0", "activar/desactivar región"], ["Z", "zoom a la selección"], ["B", "lápiz"], ["Tab", "Session (Yantra Vivo)"], ["Ctrl + rueda", "zoom"], ["Clic en la regla", "Play desde ahí"], ["Barra del loop (abajo de la regla)", "arrastrar: mover · bordes: largo · clic: prender/apagar · en la franja vacía: dibujar uno"]];
  a.replaceChildren(...[el("span", {textContent: txt}),
    el("button", {type: "button", className: "ed-q", textContent: "?", "aria-expanded": ayudaAbierta ? "true" : "false", title: "Todos los atajos",
      onclick: () => { ayudaAbierta = !ayudaAbierta; pintarAyuda(); }}),
    ayudaAbierta ? el("div", {className: "ed-lista"}, lista.map(([k, v]) => el("div", {}, [el("kbd", {textContent: k}), el("span", {textContent: v})]))) : null].filter(Boolean));
}

// La vista de detalle (abajo, como en Ableton): su alto se arrastra con el divisor y queda guardado.
function altoDetalle(px) {
  const max = Math.max(160, window.innerHeight - 170);
  E.altoPx = Math.round(Math.max(120, Math.min(max, px)));
  document.documentElement.style.setProperty("--alto-detalle", E.altoPx + "px");
  localStorage.setItem("estudio:altopx", String(E.altoPx));
  if ($("ed-alto")) $("ed-alto").textContent = E.altoPx > window.innerHeight * 0.45 ? "▾" : "▴";
}
function altoEditor(v) {
  const grande = E.altoPx > window.innerHeight * 0.45;
  const quiero = v ?? !grande;
  if (quiero && !grande) altoDetalle(window.innerHeight * 0.62);
  else if (!quiero && grande) altoDetalle(window.innerHeight * 0.34);
  verDetalle(true);
}
function verDetalle(v) {
  const ver = v ?? document.body.classList.contains("sin-detalle");
  document.body.classList.toggle("sin-detalle", !ver);
  $("es-detalle-ver").setAttribute("aria-pressed", ver ? "true" : "false");
  localStorage.setItem("estudio:detalle", ver ? "1" : "0");
}
function verFinas(v) {
  const fin = v ?? !document.body.classList.contains("finas");
  document.body.classList.toggle("finas", fin);
  $("es-finas").setAttribute("aria-pressed", fin ? "true" : "false");
  localStorage.setItem("estudio:finas", fin ? "1" : "0");
  pintar();
}
function iniciarDivisor() {
  const d = $("es-divisor");
  d.addEventListener("pointerdown", (ev) => {
    ev.preventDefault();
    d.setPointerCapture(ev.pointerId); d.classList.add("arrastrando");
    const sel = window.getSelection && window.getSelection(); if (sel) sel.removeAllRanges();
    const abajo = $("es-editor").getBoundingClientRect().bottom;
    const mover = (e) => altoDetalle(abajo - e.clientY - 4);
    const soltar = () => { d.classList.remove("arrastrando"); d.removeEventListener("pointermove", mover); d.removeEventListener("pointerup", soltar); };
    d.addEventListener("pointermove", mover); d.addEventListener("pointerup", soltar);
  });
  d.addEventListener("dblclick", () => altoEditor());
}
function zoomASeleccion() {
  const o = objetivo() || (E.rango ? {a: E.rango.a, b: E.rango.b} : null);
  if (!o) return aviso("Elige una región o marca un tramo para hacer zoom", true);
  const sc = $("es-scroll"), ancho = sc.clientWidth - anchoCab() - 30;
  E.zoom = Math.max(4, Math.min(800, ancho / Math.max(1, (o.b - o.a) / 16)));
  pintar();
  sc.scrollLeft = Math.max(0, px(o.a / 16) - 10);
}
function loopASeleccion() {
  const o = objetivo() || (E.rango ? {a: E.rango.a, b: E.rango.b} : null);
  if (!o) return aviso("Elige una región o marca un tramo para el loop", true);
  cambio((a) => { a.loop = {activo: true, desde: Math.floor(o.a / 16), hasta: Math.max(Math.floor(o.a / 16) + 1, Math.ceil(o.b / 16))}; });
  aviso("Loop en la selección");
}
function activarRegiones() {
  const rs = elegidas();
  if (!rs.length) return;
  const apagar = rs.some((r) => !r.inactiva);
  cambio(() => { for (const r of rs) r.inactiva = apagar; });
  aviso(apagar ? "Región desactivada (0 la vuelve a activar)" : "Región activada");
}
// Un clip vacío en el tramo (o la escena) para dibujar con el lápiz, como Ctrl+Shift+M en Ableton.
function clipVacio() {
  const o = objetivo();
  const p = o ? E.arreglo.pistas.find((x) => x.id === o.pista) : null;
  if (!o || !p || p.tipo === "looper") return aviso("Haz clic en una pista o marca un tramo", true);
  const cid = id("c"), rid = id("r"), compases = Math.max(1, Math.ceil((o.b - o.a) / 16));
  cambio((a) => {
    a.clips[cid] = {nombre: "Clip nuevo", origen: "", motor: p.tipo === "notas" ? p.id : p.tipo, parte: "", estilo: "", seed: "", fav: false, familia: "",
      contexto: p.tipo === "notas" ? contextoDe(o.a, o.b) : null, compases, notas: []};
    vaciar(o.a, o.b, [p.id]);
    a.regiones.push({id: rid, pista: p.id, clip: cid, desde: o.a, pasos: o.b - o.a, recorte: 0, transponer: 0, calla_fin: 0, silencios: []});
  });
  elegir([rid]); E.rango = null; EX.pincel = "lapiz"; irASecuencia(); pintar();
  aviso("Clip vacío: dibuja con el lápiz (B)");
}

// --- Arranque ---

async function iniciar() {
  const d = await api("/api/estudio");
  E.arreglo = d.arreglo; E.rev = d.arreglo.rev || 0;
  { const pad = d.arreglo.pistas.find((p) => p.id === "pads");
    if (pad && pad.vivo === undefined) pad.vivo = !d.arreglo.regiones.some((r) => r.pista === "pads"); }
  E.escala = d.escala || []; E.opciones = d.opciones || {}; E.escalas = d.escalas || {}; E.notasNombres = d.notas || []; E.progresiones = d.progresiones || {}; E.viajes = d.viajes || []; E.formasPad = d.formas_pad || ["quintas"]; E.plantillas = d.plantillas || []; E.vestidas = d.vestidas || []; E.beats = d.beats || {}; E.fills = d.fills || {}; E.muestras = d.muestras || []; E.bancos = d.bancos || {}; E.bancoDefecto = d.banco_defecto; E.kitYantra = d.kit_yantra || [-1, -1, -1, -1]; E.armSel = 0; E.parteSel = 0; E.motores = d.motores; E.partesTema = d.partesTema || d.partes_tema; E.salidas = d.salidas; E.estado = d.estado;
  E.tab = localStorage.getItem("estudio:tab") || "estructura";
  if (sinPisadas()) { guardar(); setTimeout(() => aviso("Había regiones una encima de otra en la misma pista: quedó la última"), 800); }
  await cargarMuestrasRasp();
  $("es-temas-abrir").onclick = abrirTemas;
  prepararRegla();
  pintar();
  $("es-buscar").oninput = (ev) => { E.buscar = ev.target.value; pintarClips(); };
  $("es-limpiar").onclick = () => {
    const usados = new Set(E.arreglo.regiones.map((r) => r.clip));
    const fuera = Object.keys(E.arreglo.clips).filter((cid) => !usados.has(cid) && !E.arreglo.clips[cid].fav);
    if (!fuera.length || !confirm(`Borrar ${fuera.length} clips que no están en el tema (los ★ se quedan)?`)) return;
    cambio((a) => { for (const cid of fuera) delete a.clips[cid]; });
    aviso(`${fuera.length} clips fuera · Deshacer los devuelve`);
  };
  $("es-deshacer").onclick = deshacer;
  $("es-grabar").onclick = () => grabarPerillas(!(E.estado || {}).grabando);
  $("es-modo-toma").replaceChildren(...MODOS_TOMA.map(([v, t]) => el("option", {value: v, textContent: t.split(":")[0], title: t})));
  $("es-modo-toma").onchange = (ev) => { if ((E.estado || {}).grabando) grabarPerillas(true, ev.target.value); };
  const verBanco = (v) => { $("es-banco-ver").setAttribute("aria-pressed", v ? "true" : "false"); document.querySelector(".es-cuerpo").classList.toggle("sin-banco", !v); localStorage.setItem("estudio:banco", v ? "1" : "0"); };
  verBanco(localStorage.getItem("estudio:banco") !== "0");
  $("es-banco-ver").onclick = () => verBanco($("es-banco-ver").getAttribute("aria-pressed") !== "true");
  $("es-loop").onclick = () => cambio((a) => { a.loop.activo = !a.loop.activo; });
  // Supr quita un bloque de armonía solo si lo último que tocaste fue la franja de armonía (o el pad en vivo).
  document.addEventListener("pointerdown", (ev) => { E.focoTon = !!(ev.target.closest && ev.target.closest("#es-ton")); }, true);
  document.addEventListener("pointerdown", (ev) => { E.focoArm = !!(ev.target.closest && ev.target.closest("#es-arm, .es-padvivo, .arm-col")); }, true);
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
    const salidaMC = (E.arreglo.pistas.find((p) => p.tipo === "looper") || {}).salida || E.salidas.find((x) => /mc-?101/i.test(x)) || E.salidas[0] || "";
    const m = v === "_libre" ? {id: id("p"), nombre: `Pista ${E.arreglo.pistas.length + 1}`, salida: E.salidas[0] || "", canal: 1, tipo: "notas"}
      : v === "_kit" ? {id: id("k"), nombre: "Batería MC-101", salida: salidaMC, canal: 8, tipo: "kit"}
      : E.motores.find((x) => x.id === v);
    if (!m) return;
    cambio((a) => a.pistas.push({id: m.id, nombre: m.nombre, salida: m.salida, canal: m.canal, tipo: m.tipo || "notas", nivel: 100,
      samples: m.tipo === "bateria" ? E.kitYantra.slice() : undefined,
      filas: m.tipo === "kit" ? JSON.parse(JSON.stringify(FILAS_KIT)) : undefined,
      slots: m.tipo === "samples" ? [{muestra: "", papel: "fx", lado: "ambos"}, {muestra: "", papel: "bombo", lado: "ambos"}, {muestra: "", papel: "caja", lado: "ambos"}] : undefined,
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
    if (ev.target.matches("input:not([type=checkbox]):not([type=range]), select, textarea")) return;
    const ctrl = ev.ctrlKey || ev.metaKey, k = ev.key.toLowerCase();
    if (P) {   // con una propuesta sonando: recorrer, aceptar o cancelar
      if (ev.key === "ArrowLeft") { ev.preventDefault(); moverPropuesta(-1); return; }
      if (ev.key === "ArrowRight") { ev.preventDefault(); moverPropuesta(1); return; }
      if (ev.key === "Enter") { ev.preventDefault(); aceptarPropuesta(); return; }
      if (ev.key === "Escape") { ev.preventDefault(); terminarPropuesta(); return; }
    }
    if (!P && teclaArmonia(ev)) return;
    if (!P && transSel()) {   // con una transición elegida: las teclas van a ella
      const hecho = () => { ev.preventDefault(); return true; };
      if (ev.key === "ArrowRight" && hecho()) return seedTrans(1);
      if (ev.key === "ArrowLeft" && hecho()) return seedTrans(-1);
      if (!ctrl && k === "r" && hecho()) return seedTrans("dado");
      if (ev.key === "Escape" && hecho()) { E.trans = null; pintar(); return; }
      if ((ev.key === "Delete" || ev.key === "Backspace") && hecho()) { const id0 = E.trans; cambio((x) => { x.transiciones = x.transiciones.filter((y) => y.id !== id0); }); E.trans = null; pintar(); return; }
      if (ctrl && k === "c" && hecho()) { E.copiaTrans = JSON.parse(JSON.stringify(transSel())); E.copiaMz = null; aviso("Transición copiada: haz clic donde va el uno y Ctrl+V"); return; }
    }
    if (!P && mzSel()) {      // con un bloque de Mezcla elegido: las teclas van a él
      if (ev.key === "Escape") { ev.preventDefault(); E.mzSel = null; pintar(); return; }
      if (ev.key === "Delete" || ev.key === "Backspace") { ev.preventDefault(); borrarMezcla(); return; }
      if (ctrl && k === "c") { ev.preventDefault(); copiarMezcla(); return; }
    }
    if (ctrl && k === "v" && E.copiaMz && !E.portapapeles && E.punto) { ev.preventDefault(); pegarMezcla(); return; }
    if (ctrl && k === "v" && E.copiaTrans && !E.portapapeles && E.punto) { ev.preventDefault(); pegarTrans(false); return; }
    if (!P && !ctrl && k === "t") { ev.preventDefault(); agregarTransicion(); return; }
    if (!P && teclaClip(ev)) { ev.preventDefault(); return; }
    if (ev.key === "Tab" && ev.shiftKey) { ev.preventDefault(); verDetalle(); return; }
    if (ev.key === "Tab" && !ctrl) { ev.preventDefault(); window.open("/vivo", "yantra-vivo"); return; }
    if (ctrl && ev.altKey && k === "b") { ev.preventDefault(); $("es-banco-ver").click(); return; }
    if (ev.altKey && k === "h") { ev.preventDefault(); verFinas(); return; }
    if (ctrl && k === "l") { ev.preventDefault(); loopASeleccion(); return; }
    if (ctrl && k === "e") { ev.preventDefault(); dividir(); return; }
    if (ctrl && ev.shiftKey && k === "m") { ev.preventDefault(); clipVacio(); return; }
    if (!ctrl && k === "0") { ev.preventDefault(); activarRegiones(); return; }
    if (!ctrl && k === "z") { ev.preventDefault(); zoomASeleccion(); return; }
    if (!ctrl && k === "g" && E.tab === "armonia" && !objetivo()) { ev.preventDefault(); proponerArmonia(Math.min(E.armSel ?? 0, E.arreglo.armonia.length - 1)); return; }
    if (!ctrl && k === "g") { ev.preventDefault(); irASecuencia(); generarAqui(); return; }
    if (!ctrl && k === "v") { ev.preventDefault(); irASecuencia(); if (!E.rango && fraseActual()) nuevaTarjeta(fraseActual()); else variarAqui(); return; }
    if (ev.altKey && ev.key === "ArrowUp") { ev.preventDefault(); altoEditor(); return; }
    if (!ctrl && k === "r") { ev.preventDefault(); grabarPerillas(!(E.estado || {}).grabando); return; }
    if (!ctrl && k === "e") { ev.preventDefault(); irASecuencia(); pintarEditor(); return; }
    if (!ctrl && k === "a") { ev.preventDefault(); E.tab = "auto"; localStorage.setItem("estudio:tab", "auto"); pintarEditor(); return; }
    if (k === "?") { ayudaAbierta = !ayudaAbierta; pintarAyuda(); return; }
    if (ctrl && k === "z") { ev.preventDefault(); deshacer(); }
    else if (ctrl && k === "c") { if (copiar()) ev.preventDefault(); }
    else if (ctrl && k === "x") { ev.preventDefault(); cortar(); }
    else if (ctrl && k === "v") { ev.preventDefault(); pegar(); }
    else if (ctrl && k === "d") { ev.preventDefault(); duplicar(); }
    else if (ev.key === "Delete" || ev.key === "Backspace") {
      if (E.focoTon && clipTonica()) { ev.preventDefault(); borrarTonica(); return; }
      if (E.sels.size || E.rango) { ev.preventDefault(); borrar(); }
      else if (E.focoArm && E.tab === "armonia" && E.arreglo.armonia[E.armSel ?? -1]) { ev.preventDefault(); quitarBloque(E.armSel); }
    }
    else if (k === "s" && !ctrl && E.sels.size) { ev.preventDefault(); dividir(); }
    else if (ctrl && k === "a") { ev.preventDefault(); elegir(E.arreglo.regiones.map((r) => r.id)); E.rango = null; pintar(); }
    else if (ev.key === "Escape") { E.rango = null; elegir([]); pintar(); }
  });
  // Después de elegir en una lista o mover un deslizador, los atajos vuelven a funcionar.
  document.addEventListener("change", (ev) => { if (ev.target.matches("select, input[type=range], input[type=checkbox]")) ev.target.blur(); });
  $("es-ajuste").onchange = (ev) => { E.ajuste = parseInt(ev.target.value); localStorage.setItem("estudio:ajuste", ev.target.value); };
  $("es-ajuste").value = String(E.ajuste);
  altoDetalle(parseInt(localStorage.getItem("estudio:altopx") || "0") || (localStorage.getItem("estudio:alto") === "1" ? window.innerHeight * 0.62 : window.innerHeight * 0.4));
  verDetalle(localStorage.getItem("estudio:detalle") !== "0");
  document.body.classList.toggle("finas", localStorage.getItem("estudio:finas") === "1");
  $("es-finas").setAttribute("aria-pressed", document.body.classList.contains("finas") ? "true" : "false");
  $("es-finas").onclick = () => verFinas();
  $("es-detalle-ver").onclick = () => verDetalle();
  iniciarDivisor();
  // Un clic en la línea de tiempo mientras pruebas opciones: la opción se descarta (como Esc).
  $("es-pistas").addEventListener("pointerdown", (ev) => {
    if (!P || P.tipo === "armonia" || ev.button !== 0) return;
    P = null; api("/api/estudio/escuchar", {}).catch(() => {});
    aviso("Opción descartada (Enter la deja, Esc la descarta)");
  }, true);
  // Las teclas del clip (Supr, flechas, Ctrl+D…) solo cuando trabajas en el clip.
  document.addEventListener("pointerdown", (ev) => { CE.activo = !!ev.target.closest(".ce-roll, .ex-lado, .ex-main"); }, true); pintarEditor();
  // Enlaces dentro de Yantra: primero se guarda lo pendiente. Al esconder la pestaña, también.
  document.addEventListener("click", (ev) => {
    const x = ev.target.closest && ev.target.closest("a[href^='/']");
    if (!x || x.target || ev.ctrlKey || ev.metaKey || !E.guardando) return;
    ev.preventDefault(); guardarPendiente().then(() => { location.href = x.href; });
  }, true);
  document.addEventListener("visibilitychange", () => { if (document.hidden) guardarPendiente(); });
  addEventListener("pointerdown", () => { E.apretado = true; }, true);
  for (const x of ["pointerup", "pointercancel", "blur", "dragend"]) addEventListener(x, () => { E.apretado = false; }, true);
  $("es-taller-suena").onclick = () => api("/api/estudio/escuchar", {}).catch((e) => aviso(e.message, true));
  { const n = +new URLSearchParams(location.search).get("parte");
    if (n && E.arreglo.partes[n - 1]) { E.parteSel = n - 1; pintar(); $("es-scroll").scrollLeft = Math.max(0, px(inicioDe(n - 1)) - 40); } }
  sondear();
}

iniciar().catch((e) => aviso("No pude cargar el Estudio: " + e.message, true));
