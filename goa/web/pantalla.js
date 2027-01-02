// Una pantalla (beta 2.0): el tema entero en un solo lugar. Aquí está el modelo (T = arreglo.obra, ver goa/obra.py), el
// guardado y el dibujo. Los paneles de abajo están en pantalla-paneles.js; el sonido, en pantalla-suena.js.
// La página cambia la idea y la manda; el servidor genera las notas y devuelve lo que de verdad suena.
"use strict";
const $ = (i) => document.getElementById(i), lim = (v, a, b) => Math.max(a, Math.min(b, v)), mod = (a, n) => ((a % n) + n) % n, cl = (x) => JSON.parse(JSON.stringify(x));
function el(tag, props = {}, hijos = []) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null) continue;
    if (k === "style" && typeof v === "object") for (const [a, b] of Object.entries(v)) a.startsWith("--") ? n.style.setProperty(a, b) : n.style[a] = b;
    else if (k.startsWith("on")) n[k] = v;
    else if (k === "data") Object.assign(n.dataset, v);
    else if (k in n && k !== "list" && k !== "style") n[k] = v;
    else n.setAttribute(k, v);
  }
  for (const h of [].concat(hijos)) if (h != null && h !== false) n.append(h);
  return n;
}
async function api(ruta, datos) {
  const r = await fetch(ruta, datos === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(datos)});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || `Error ${r.status}`);
  return j;
}
const di = (t, mal) => { $("aviso").textContent = t; $("aviso").className = mal ? "mal" : ""; };
let uidN = Math.random() * 1296 | 0;      // un contador, no azar: dos cosas creadas en el mismo milisegundo no pueden llamarse igual
const uid = () => "q" + (Date.now() % 1e8).toString(36).padStart(6, "0") + (uidN = (uidN + 1) % 1296).toString(36).padStart(2, "0");
const nueva = () => [0, 0].map(() => (Math.random() * 65536 | 0).toString(16).toUpperCase().padStart(4, "0")).join("-");
const seedCorta = (s) => String(s || "").replace(/^([0-9A-F]{4})-[0-9A-F]{4}$/, "$1");
const NOTA = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"], nota = (n) => NOTA[mod(n, 12)] + (Math.floor(n / 12) - 1);
const nl = (s) => (s < 16 ? `${s} paso${s > 1 ? "s" : ""}` : s === 16 ? "1 compás" : `${+(s / 16).toFixed(2)} compases`);

let D = null, T = null, E = null;       // lo del servidor (pistas, filas, tema…), la idea del tema, los catálogos
let V = {}, F = null, NE = [];          // lo que suena por «escena|fila»; la pista abierta con sus notas para editar
const U = {esc: "", fila: "", que: "pista", bl: "", b0: 0, vb: innerWidth < 860 ? 2 : 4, sel: null, modo: "escena", loop: true, br: {}, tool: "nota", carril: "fuerza", cc: null, franja: true, rej: 4, pag: {},
  notas: [], llevar: null, solo: {}, cambio: false, son: "", sc: {n: 8, m: "s", no: []}, plega: !!localStorage.getItem("yantra-plega"), pb: 0, lt: null, desde: null, sal: localStorage.getItem("yantra-sale") || "maq"};

// ---- El modelo: escenas, filas y secuencias ----
const S = (id = U.esc) => T.escenas.find((e) => e.id === id) || T.escenas[0], idx = (e = S()) => T.escenas.indexOf(e), FI = (id = U.fila) => D.filas.find((f) => f.id === id);
const pistaDe = (f = FI()) => D.pistas.find((p) => p.id === f.pistas[0]), colorDe = (f) => (f.tipo === "bat" ? "#d9d3ea" : (pistaDe(f) || {}).color || "#b9a6ff");
// Una escena hija usa lo de su madre mientras no tenga lo suyo.
function dueno(e, f) { const v = new Set(); while (e.madre && !(e.propias || []).includes(f) && !v.has(e.id)) { v.add(e.id); const m = T.escenas.find((x) => x.id === e.madre); if (!m) break; e = m; } return e; }
const sid = (e = S(), f = U.fila) => (dueno(e, f).q || {})[f], Q = (e = S(), f = U.fila) => T.secs[sid(e, f)];
const suena = (e, f) => { const v = (e.on || {})[f]; if (v != null) return v; const d = dueno(e, f); return d === e ? true : (d.on || {})[f] !== false; };
const usos = (id) => T.escenas.filter((e) => D.filas.some((f) => sid(e, f.id) === id));
const manos = (q) => Object.keys(q.ed || {}).length + (q.tm || []).reduce((n, x) => n + Object.keys(x.ed || {}).length, 0);
const inicio = (e = S()) => T.escenas.slice(0, idx(e)).reduce((n, x) => n + x.compases, 0), total = () => T.escenas.reduce((n, x) => n + x.compases, 0);
function recetaNueva(f, x = {}) {
  const r = Object.assign({seed: nueva(), estilo: Controles.inicial(f.id), dens: 100, oct: 0, comp: f.tipo === "pads" || f.tipo === "golpes" ? 0 : 8, motivo: 0, ambito: 0, patch: 0, calla: false, filtro: null, reso: null, control: {}, extra: {}, slot: 1}, x);
  if (f.tipo === "bat" && !r.bat) { r.bat = Controles.beatNuevo("goa"); oyeBajo(r.bat, 0, S().compases * 16, true); r.golpes = Controles.componer(r.bat, r.comp || 8); }
  return r;
}
const secNueva = (r) => ({r, tm: [], ed: {}, cu: {}, hist: [], lock: false});

// ---- Tramos: compases con su propia receta encima de la de la pista ----
// Los compases elegidos, contados en la secuencia: si un bloque la corrió, no son los mismos que en la escena.
const barras = () => (U.sel ? Trozos.aSec([U.sel[0], Math.min(U.sel[1], S().compases - 1)]) : null);
const eligeTm = (x) => { const v = Trozos.aVista(x.a, x.b); U.sel = v && v[1] - v[0] >= 16 ? [Math.floor(v[0] / 16), Math.ceil(v[1] / 16) - 1] : null; };
const tmSel = () => { const b = barras(), q = Q(); return b && q ? q.tm.find((x) => x.a === b[0] * 16 && x.b === (b[1] + 1) * 16) : null; };
const mezclada = (r, x) => { const m = Object.assign({}, r, x); for (const k of ["control", "extra"]) m[k] = Object.assign({}, r[k], x[k]); return m; };
const efe = () => { const q = Q(), b = barras(), t = b && q.tm.find((x) => b[0] * 16 >= x.a && b[0] * 16 < x.b); return t ? mezclada(q.r, t.r) : q.r; };
// Al recortar un tramo, lo hecho a mano que queda fuera se va con el trozo que se corta.
function recortaEd(ed, a, b) { const r = {}; for (const [k, x] of Object.entries(ed || {})) { const p = parseInt(k); if (p >= a && p < b) r[k.replace(/^\d+/, p - a)] = x ? Object.assign({}, x, {t: Math.max(0, x.t - a * 6)}) : null; } return r; }
const trozoTm = (x, a, b) => Object.assign(cl(x), {id: uid(), a, b, ed: recortaEd(x.ed, a - x.a, b - x.a)});
function pisa(q, x) {
  const o = [];
  for (const y of q.tm) {
    if (y.id === x.id) continue;
    if (y.b <= x.a || y.a >= x.b) { o.push(y); continue; }
    if (y.a < x.a) o.push(Object.assign(trozoTm(y, y.a, x.a), {id: y.id}));
    if (y.b > x.b) o.push(trozoTm(y, x.b, y.b));
  }
  o.push(x); q.tm = o.sort((a, b) => a.a - b.a);
}
function hazTm(q, a, b, r = {}) {
  const y = q.tm.find((z) => z.a <= a && z.b >= b);
  const x = {id: uid(), a, b, r: Object.assign(y ? cl(y.r) : {}, r), ed: y ? recortaEd(y.ed, a - y.a, b - y.a) : {}};
  if (!y && !(q.r.comp && q.r.comp * 16 < a)) x.ed = recortaEd(q.ed, a, b);      // tus notas de esos compases siguen ahí
  pisa(q, x); return x;
}
// ---- El bajo de la escena, que la batería escucha ----
// Lo que tocan los bajos entre los pasos a y z, resumido en 2 compases (Baterista.perfilBajo). 0 si no hay bajo.
const perfilDe = (a, z, s = S()) => Baterista.perfilBajo(D.filas.filter((f) => f.tipo === "bajo" && Q(s, f.id) && suena(s, f.id)).flatMap((f) => (V[`${s.id}|${f.id}`] || {}).n || []), a * 6, z * 6) || 0;
// Un beat queda escrito con el bajo que había: si después cambias el bajo, los golpes no se mueven solos. Con una seed
// nueva lo escucha de nuevo; con «Ajustar al bajo» solo cambian los acentos (bajoAc).
function oyeBajo(b, a, z, denuevo) { if (denuevo || !("bajo" in b)) { b.bajo = perfilDe(a, z); delete b.bajoAc; } }
// El beat de un tramo es suyo entero: se compone para sus compases.
function beatTm(q, x) { const suyo = !!x.r.bat; if (!suyo) x.r.bat = cl(q.r.bat); oyeBajo(x.r.bat, x.a, x.b, !suyo || !x.r.bat.seeds); x.r.golpes = conLib(x.r, (x.b - x.a) / 16); return x.r.bat; }
// El beat compuesto, con el de la librería encima en la máquina que elegiste. Un fill entra desde su paso, pegado al final.
const LIBRE = {c: {K: 60, S: 62, H: 64, P: 65}, m: {K: 36, S: 38, H: 42, P: 37}};
const LIBRE_M = {shaker: 56, ride: 51, abierto: 46, pandereta: 54, "triángulo": 54};   // un beat con golpes exactos, entero en la MC-101
function conLib(r, compases) {
  const b = r.lib, tot = compases * 16, g = b && b.sobre ? conLib({bat: r.bat, lib: b.sobre}, compases) : Controles.componer(r.bat, compases); if (!b) return g;
  const de = b.desde != null ? Math.max(0, tot - 32 + b.desde) : 0, firme = b.negras && ["beat", "top", "intro"].includes(b.tipo), G = b.golpes, fase = b.fase || 0;
  for (const d of ["c", "m"]) {
    if (!b.en.includes(d)) continue; const off = (r.bat.off || {})[d] || [], ns = g[d].filter((n) => n[0] < de * 6);
    const va = (t, k, v, dur) => { if (v && !off.includes(k)) ns.push([t, k, v, dur]); };
    if (firme) for (let p = 0; p < tot; p += 4) va(p * 6, LIBRE[d].K, p % 16 ? 106 : 114, 3);
    if (G) {                                         // golpes exactos (en pulsos): fusas, tresillos y la capa de la MC-101
      const L = [...(d === "c" || b.en === "m" ? G.c.map(([t, k, v]) => [t, k === "K" && firme ? -1 : (d === "m" && LIBRE_M[(b.suenan || {})[k]]) || LIBRE[d][k], v]) : []), ...(d === "m" ? G.m : [])].filter((n) => n[1] >= 0), T0 = tot * 6;
      for (const [t, k, v] of L) {
        if (b.desde != null) { const x = T0 - 192 + t; if (t >= b.desde * 6 && x >= 0) va(x, k, v, 2); } else if (b.parte === "entrada" && k === 49) { if (!fase) va(t, k, v, 2); }   // el crash de una entrada, solo al comienzo
        else for (let x = mod(t - fase * 6, 192); x < T0; x += 192) va(x, k, v, 2);
      }
    } else for (const k in LIBRE[d]) { if (k === "K" && firme) continue; for (let p = de; p < tot; p++) { const s = b.desde != null ? p - tot + 32 : mod(p + fase, 32); va(p * 6, LIBRE[d][k], (b.carriles[k] || [])[s], 3); } }
    g[d] = ns.sort((x, y) => x[0] - y[0]);
  }
  return g;
}
// Cambia algo de la receta: en los compases elegidos (crea el tramo si hace falta) o en toda la pista.
function pon(k, v, q = Q()) {
  const b = barras(), en = b ? (tmSel() || hazTm(q, b[0] * 16, (b[1] + 1) * 16)).r : q.r;
  const [g, c] = k.split(".");
  if (q.fijo && !b && (k === "dens" || k === "control.gate")) { q.fijo[k === "dens" ? "dens" : "gate"] = v; return; }      // sobre esas mismas notas
  if (c) en[g] = Object.assign({}, en[g], {[c]: v}); else en[k] = v;
  if (!b && !["patch", "filtro", "reso", "oct", "motivo", "ambito"].includes(k)) soltarFijo(q);
}
// Lo que vino tal cual del tema de antes manda hasta que cambias la receta.
const soltarFijo = (q) => { if (!q.fijo) return; recordar(q); const x = q.fijo.suelta; if (x) { q.r.oct = lim((q.r.oct || 0) + (x.oct || 0), -4, 4); q.r.motivo = q.r.motivo || x.motivo || 0; q.r.ambito = q.r.ambito || x.ambito || 0; } delete q.fijo; };
const recordar = (q) => { q.hist = [...(q.hist || []), cl({r: q.r, tm: q.tm, ed: q.ed, fijo: q.fijo, cuando: Date.now()})].filter((x) => JSON.stringify(x).length < 55000).slice(-12); };
function otraSeed() {
  const f = FI(), q = Q();
  if (!q) return crea();
  if (q.lock) return di("Tiene candado: ábrelo para cambiar la seed.");
  cambia(() => {
    const b = barras();
    if (!b) recordar(q);
    if (f.tipo === "bat") {
      soltarFijo(q);
      if (b) { const x = tmSel() || hazTm(q, b[0] * 16, (b[1] + 1) * 16); delete x.r.lib; beatTm(q, x); oyeBajo(x.r.bat, x.a, x.b, true); Controles.ideaBeat(x.r.bat, b[1] - b[0] + 1, [q.r.bat]); beatTm(q, x); x.r.seed = nueva(); }
      else { delete q.r.lib; const antes = cl(q.r.bat); oyeBajo(q.r.bat, 0, S().compases * 16, true); Controles.ideaBeat(q.r.bat, q.r.comp || S().compases, [antes]); componBat(q); q.r.seed = nueva(); }
    } else pon("seed", nueva());
  });
  const m = manos(q); di(`Otra seed${U.sel ? ` en los compases ${U.sel[0] + 1} a ${U.sel[1] + 1}` : ""}${m ? ` · tus ${m} retoques siguen` : ""}`);
}
function componBat(q) { if (!q.r.bat) q.r.bat = Controles.beatNuevo("goa"); oyeBajo(q.r.bat, 0, S().compases * 16, !q.r.bat.seeds); q.r.golpes = conLib(q.r, q.r.comp || Math.min(32, S().compases)); }
function crea(r) {
  const f = FI(), s = S();
  cambia(() => { const i = uid(); T.secs[i] = secNueva(r || recetaNueva(f)); if (s.madre) s.propias = [...new Set([...(s.propias || []), f.id])]; s.q[f.id] = i; s.on[f.id] = true; });
}
function separar(e = S(), f = U.fila) {
  cambia(() => { const i = uid(); T.secs[i] = cl(T.secs[sid(e, f)]); const z = Trozos.propios(e, f); if (e.madre) e.propias = [...new Set([...(e.propias || []), f])]; e.q[f] = i; if (z) Trozos.pon(e, f, cl(z)); });
  di("Ahora es suya: lo que cambies aquí no toca las otras escenas.");
}

// ---- Cambios, deshacer y guardado ----
const CAMPOS = ["nombre", "salida", "canal", "color", "mute", "solo", "nivel", "calla_antes", "fin", "sidechain", "mod", "mezcla_drum", "samples", "papeles", "filas", "slots", "rec", "freak", "fm1", "comparte"];
let atras = [], adelante = [], ultK = "", ultT = 0, servidor = null;
const foto = () => JSON.stringify({T, tema: D.tema, pistas: D.pistas, energia_suena: D.energia_suena, fb: D.fb});
function cambia(fn, k = "", callado) {
  const a = performance.now();
  if (!k || k !== ultK || a - ultT > 900) { atras.push(foto()); if (atras.length > 60) atras.shift(); adelante = []; }
  ultK = k; ultT = a;
  try { fn(); } catch (e) { di("No se pudo: " + e.message, true); console.error(e); }
  limpia(); if (!callado) todo(); guardar();
}
function limpia() {
  Trozos.limpia();
  const u = new Set();
  for (const e of T.escenas) for (const x of [e, ...Object.values((e.ver || {}).l || {})]) for (const i of Object.values(x.q || {})) u.add(i);
  for (const k in T.secs) if (!u.has(k)) delete T.secs[k];
}
function vuelve(de, a) {
  if (!de.length) return;
  a.push(foto());
  const x = JSON.parse(de.pop());
  T = x.T; D.tema = x.tema; D.pistas = x.pistas; D.energia_suena = x.energia_suena; D.fb = x.fb; ultK = "";
  asegura(); todo(); guardar();
}
function asegura() {
  if (!T.escenas.some((e) => e.id === U.esc)) { U.esc = T.escenas[0].id; U.sel = null; }
  if (!FI()) U.fila = D.filas[0].id;
}
let porBajo = null;               // «otra idea» en toda la escena: el beat espera las notas del bajo nuevo
let enVuelo = false, pendiente = false, relojG = null, sumar = [], quitar = [];
const vistos = () => Object.fromEntries(Object.entries(V).map(([k, v]) => [k, v.h]));
function guardar() { clearTimeout(relojG); relojG = setTimeout(enviar, 90); $("enviando").classList.add("si"); }
async function enviar() {
  clearTimeout(relojG); relojG = null;
  if (enVuelo) { pendiente = true; return; }
  enVuelo = true;
  const datos = {obra: T, rev: D.rev, foco: [U.esc, U.fila], vistos: vistos()};
  if (JSON.stringify(D.tema) !== servidor.tema) datos.tema = D.tema;
  const apr = JSON.stringify(D.aprender); if (apr !== servidor.aprender) datos.aprender = D.aprender;
  if (D.energia_suena !== servidor.energia_suena) datos.energia_suena = D.energia_suena;
  const fb = JSON.stringify(D.fb); if (D.fb && fb !== servidor.fb) { datos.filtro_bajo = D.fb.en; datos.filtro_bajo_cc = D.fb.cc; datos.filtro_bajo_reposo = D.fb.reposo; }
  const difs = {};
  for (const p of D.pistas) for (const k of CAMPOS) if (JSON.stringify(p[k]) !== (servidor.pistas[p.id] || {})[k]) (difs[p.id] = difs[p.id] || {})[k] = p[k];
  if (Object.keys(difs).length) datos.pistas = difs;
  if (sumar.length) datos.sumar = sumar;
  if (quitar.length) datos.quitar = quitar;
  const conTema = JSON.stringify(D.tema), nuevas = sumar, casa = JSON.stringify(T.casa); sumar = []; quitar = [];
  try {
    const r = await api("/api/obra", datos);
    if (r.recargar) { di("El tema cambió en otra pantalla: lo volví a cargar.", true); pendiente = false; atras = []; adelante = []; return await cargar(); }
    D.rev = r.rev; servidor.tema = conTema; servidor.aprender = apr; servidor.fb = fb; servidor.energia_suena = D.energia_suena;
    recuerdaPistas(r.pistas);
    if (!pendiente && !relojG) { ponPistas(r.pistas); D.filas = r.filas; if (nuevas.length || datos.quitar) { asegura(); todo(); } }
    if (JSON.stringify(r.casa) !== casa && !pendiente && !relojG) { T = (await api("/api/obra")).obra; asegura(); todo(); }       // cambió la escala: lo compuesto pasó a la nueva
    recibe(r);
  } catch (e) { di(e.message, true); } finally {
    enVuelo = false;
    if (pendiente) { pendiente = false; enviar(); } else if (!relojG) $("enviando").classList.remove("si");
  }
}
// Las pistas que vuelven del servidor se copian sobre las que ya están: los controles a la vista siguen apuntando a ellas.
// (Cambiarlas por otras dejaba a esos controles moviendo una copia vieja, y lo que tocabas después de guardar se perdía.)
function ponPistas(ps) { D.pistas = ps.map((n) => { const v = D.pistas.find((p) => p.id === n.id); if (!v) return n; for (const k of Object.keys(v)) if (!(k in n)) delete v[k]; return Object.assign(v, n); }); }
const recuerdaPistas = (ps) => { servidor.pistas = Object.fromEntries(ps.map((p) => [p.id, Object.fromEntries(CAMPOS.map((k) => [k, JSON.stringify(p[k])]))])); };
function recibe(r) {
  Object.assign(V, r.suena || {});
  if (porBajo && porBajo.esc === S().id) { const {q} = porBajo; porBajo = null; if (Q(S(), "bat") === q && q.r.bat && !q.r.lib) { oyeBajo(q.r.bat, 0, S().compases * 16, true); componBat(q); pendiente = true; todo(); } }
  if (r.foco && r.foco.escena === U.esc && r.foco.fila === U.fila && !G) { const pj = JSON.stringify((F || {}).pareja || 0); F = r.foco; leeNotas(); if (JSON.stringify(F.pareja || 0) !== pj && U.pag.sec === "pareja") setTimeout(() => Paneles.pintar(), 0); }
  if (!G) pintaElegidas();
  pinta();
}
let vez = 0;
async function mira() {          // otra pista u otra escena: sus notas para editar, sin guardar nada
  if (F && F.escena === U.esc && F.fila === U.fila) return;
  if (relojG || enVuelo) { pendiente = pendiente || !relojG; return; }
  const v = ++vez;
  try { const r = await api("/api/obra/ver", {foco: [U.esc, U.fila], vistos: vistos()}); if (v === vez) recibe(r); } catch (e) { di(e.message, true); }
}
// Las notas de la pista abierta: [tramo, nombre, pulso, nota escrita, fuerza, largo, a mano, repetida].
function leeNotas() {
  const bat = FI().tipo === "bat" || FI().tipo === "golpes";
  NE = F.notas.map(([tm, id, t, n, v, d, h, rep]) => ({tm, id, t, n, v, d, h, rep, s: bat ? (/\.m/.test(id) ? n + 128 : n) : lleva(t, n)}));
}
const lleva = (t, n) => { const m = F && F.mapa; if (!m) return n; if (m.x) { m.una = m.una || new Map(m.x.map(([a, b, c]) => [a + "|" + b, c])); const y = m.una.get(t + "|" + n); if (y != null) return y; } const f = m.m[m.i[lim(Math.floor(t / 96), 0, m.i.length - 1)]]; return n >= 24 && n < 120 ? f[n - 24] : n; };
function escribe(t, suenaEn) {   // la nota que hay que escribir para que ahí suene `suenaEn`
  const m = F && F.mapa; if (!m) return suenaEn;
  const f = m.m[m.i[lim(Math.floor(t / 96), 0, m.i.length - 1)]]; let mejor = 0;
  const esc = (E.escalas[T.casa.escala] || []), ton = NOTA.indexOf(T.casa.tonica), dentro = (n) => esc.includes(mod(n - ton, 12));
  f.forEach((x, i) => { const a = Math.abs(x - suenaEn) * 4 + (dentro(i + 24) ? 0 : 1), b = Math.abs(f[mejor] - suenaEn) * 4 + (dentro(mejor + 24) ? 0 : 1); if (a < b) mejor = i; });
  return mejor + 24;
}

// ---- Lo hecho a mano ----
// El trozo donde vive una nota: el patrón de la pista (se repite) o su tramo.
function trozoEn(t) { const d = Trozos.corre(t), z = trozoDe(t + d); z.ini -= d; return z; }      // el lugar donde se oye
function trozoDe(t) {
  const q = Q(), b = Math.floor(t / 96), x = q.tm.find((y) => b * 16 >= y.a && b * 16 < y.b);
  if (x) { const L = (x.b - x.a) / 16, P = x.r.comp ? Math.min(L, x.r.comp) : L, k = Math.floor((b - x.a / 16) / P); return {q, x, ed: x.ed = x.ed || {}, oct: x.r.oct ?? q.r.oct, ini: (x.a / 16 + k * P) * 96, largo: P * 96}; }
  const P = q.fijo ? q.fijo.compases : q.r.comp || S().compases;
  return {q, x: null, ed: q.ed, oct: q.r.oct, ini: Math.floor(b / P) * P * 96, largo: P * 96};
}
const golpes = () => ["bat", "golpes"].includes(FI().tipo);
function valorEd(n) { const z = trozoEn(n.t), x = z.ed[n.id] || {}; return Object.assign({}, x, {t: lim(n.t - z.ini, 0, z.largo - 1), n: n.n - (golpes() ? 0 : 12 * z.oct), v: n.v, d: n.d}, n.h ? {} : {g: 1}); }
function ponEd(n, t0 = n.t) { const z = trozoEn(t0), x = z.ed[n.id] || {}; z.ed[n.id] = Object.assign({}, x, {t: lim(n.t - z.ini, 0, z.largo - 1), n: n.n - (golpes() ? 0 : 12 * z.oct), v: n.v, d: Math.max(1, Math.round(n.d))}, x.g || !n.h ? {g: 1} : {}); }
function quitaEd(n) { const z = trozoEn(n.t), x = z.ed[n.id]; if (!n.h || (x && x.g)) z.ed[n.id] = null; else delete z.ed[n.id]; }
function nuevaNota(t, s, d) {
  const z = trozoEn(t), p = Math.floor((t - z.ini) / 6), tipo = FI().tipo;
  if (tipo === "bat") { const m = s >= 128, n = m ? s - 128 : s; return {tm: "", id: `${p}.${m ? "m" : "c"}${n}`, t, n, s, v: 108, d: 3, h: 1}; }
  const n = tipo === "golpes" ? s : escribe(t, s), solo = tipo === "sec" || tipo === "bajo";
  const ya = solo && NE.find((x) => !x.rep && x.id === String(p) && Math.abs(x.t - t) < 96 * 256 && Math.floor((x.t - z.ini) / 6) === p);
  return {tm: "", id: solo ? String(p) : `${p}_m${n}`, t, n, s, v: 100, d, h: ya && !ya.h ? 0 : 1};
}

// ---- Dibujo ----
const COL = {tm: "#a5d48a", arm: "#7fa8f5", ton: "#7fcfc6", tr: "#ee9fc6", mz: "#b9a6ff", vo: "#d8c88a", mf: "#e8a06b"};
const CV = (c) => { const r = Math.min(2, devicePixelRatio || 1), w = c.clientWidth, h = c.clientHeight; if (c.width !== (w * r | 0) || c.height !== (h * r | 0)) { c.width = w * r | 0; c.height = h * r | 0; } const g = c.getContext("2d"); g.setTransform(r, 0, 0, r, 0, 0); g.clearRect(0, 0, w, h); return [g, w, h]; };
const movil = () => innerWidth <= 860, LANE = 46;
const abierta = (f) => f.id === U.fila && U.que === "pista" && !!Q(S(), f.id) && f.tipo !== "looper";
// Los sonidos de la batería que se ven: los prendidos y los que ya tienen golpes.
function carriles(f = FI()) {
  if (f.tipo === "golpes") { const p = pistaDe(f); return (p.tipo === "samples" ? (p.slots || []).map((x, i) => [x.muestra || `Sample ${i + 1}`, 36 + i, "", ""]) : (p.filas || []).map((x) => [x.nombre, x.nota, "", ""])); }
  const q = Q(S(), f.id), b = (q && q.r.bat) || {off: {c: [], m: []}}, hay = new Set([...((V[`${U.esc}|${f.id}`] || {}).n || []).map((n) => n[1]), ...NE.map((n) => n.s)]);
  return [...(f.c ? Controles.CIRCUIT.map(([n, k]) => [n.replace(/^Drum \d · /, ""), k, "c", k]) : []), ...(f.m ? Controles.SONIDOS.map(([n, k]) => [n, k + 128, "m", k]) : [])].filter(([, s, d, k]) => !(b.off[d] || []).includes(k) || hay.has(s));
}
const ALTO = (f) => { const m = movil() ? 74 : 32; if (!abierta(f)) return m; if (golpes()) return Math.max(3, carriles(f).length) * 24 + 48; return movil() ? 290 : lim(cabe() - (D.filas.length - 1) * 37, lim(cabe(), 130, 230), 460); };
const cabe = () => $("centro").clientHeight - $("fijo").offsetHeight - 58;   // lo que le queda a la pista abierta con sus filas de Bloques y Tramos
let rang = null;
function rango() {
  if (G && rang) return rang;
  const ns = [...NE.map((n) => n.s), ...((V[`${U.esc}|${U.fila}`] || {}).n || []).map((n) => n[1])], k = U.esc + U.fila;
  let a = Math.min(...ns), b = Math.max(...ns); if (!ns.length) { a = 48; b = 60; }
  if (rang && rang.k === k && a >= rang.a && b <= rang.b && rang.b - rang.a < b - a + 18) return rang;
  const x = Math.max(0, 14 - (b - a)); return (rang = {a: Math.max(0, a - 1 - (x >> 1)), b: Math.min(127, b + 1 + ((x + 1) >> 1)), k});
}
function geo(c, f = FI()) {       // de pulsos y alturas a la pantalla, en la pista abierta
  const w = c.clientWidth, h = c.clientHeight, t0 = U.b0 * 96, nt = U.vb * 96, px = w / nt, g = golpes(), H = h - LANE;
  if (g) { const cs = carriles(f), top = 2, ph = 24, i = new Map(cs.map((x, k) => [x[1], k])); return {w, h, t0, nt, px, g, H, ph, cs, X: (t) => (t - t0) * px, Y: (s) => (i.has(s) ? top + i.get(s) * ph : -99), S: (y) => (cs[lim(Math.floor((y - top) / ph), 0, cs.length - 1)] || [0, 36])[1]}; }
  const r = rango(), ph = H / (r.b - r.a + 1); return {w, h, t0, nt, px, g, H, ph, r, X: (t) => (t - t0) * px, Y: (s) => (r.b - s) * ph, S: (y) => lim(r.b - Math.floor(y / ph), 0, 127)};
}
const enEscala = (t, s) => { const m = F && F.mapa; if (!m) return false; const f = m.m[m.i[lim(Math.floor(t / 96), 0, m.i.length - 1)]], esc = E.escalas[T.casa.escala] || [], ton = NOTA.indexOf(T.casa.tonica); return f.some((x, i) => x === s && esc.includes(mod(i + 24 - ton, 12))); };
const bqs = (k) => (S().bl || []).filter((x) => x.k === k);
function mini(g, w, h, e, f, y0, gr = 1.6) {
  const ns = (V[`${e.id}|${f.id}`] || {}).n || []; if (!ns.length) return;
  let a = 999, b = -1; for (const n of ns) { a = Math.min(a, n[1]); b = Math.max(b, n[1]); }
  const L = e.compases * 96, o = f.tipo === "bat" ? [...new Set(ns.map((n) => n[1]))].sort((x, y) => x - y) : null; g.fillStyle = colorDe(f);
  for (const [t, n, v, d] of ns) { const y = o ? o.indexOf(n) / Math.max(1, o.length - 1) : 1 - (n - a) / Math.max(1, b - a); g.globalAlpha = .35 + .5 * v / 127; g.fillRect(t / L * w, y0 + 1 + y * (h - 2 - gr), Math.max(1, d / L * w - .3), gr); }
  g.globalAlpha = 1;
}
function pinta() {
  if (!T) return; const s = S();
  Linea.pinta();
  pintaRegla(s);
  for (const f of D.filas) { const c = $("cv-" + f.id); if (c) abierta(f) ? pintaRoll(c, s, f) : pintaFila(c, s, f); }
  ubica(); pintaEnergia(); Ajustes.pintaBajo();
}
function pintaRegla(s) {
  const [g, w, h] = CV($("regla")), n = s.compases; g.fillStyle = "#1a1730"; g.fillRect(0, 3, w, 9); g.fillStyle = "#b9a6ff66"; g.fillRect(U.b0 / n * w, 3, U.vb / n * w, 9);
  g.font = '13px "IBM Plex Sans",sans-serif'; const cada = U.vb > 32 ? 8 : U.vb > 16 ? 4 : U.vb > 8 && w < 900 ? 2 : 1;
  if (U.sel) { g.fillStyle = "#b9a6ff40"; g.fillRect((U.sel[0] - U.b0) / U.vb * w, 32, (U.sel[1] - U.sel[0] + 1) / U.vb * w, h - 32); }
  for (let b = Math.floor(U.b0); b <= U.b0 + U.vb && b < n; b++) { const x = (b - U.b0) / U.vb * w; g.fillStyle = "#443e63"; g.fillRect(x, 32, 1, h - 32); if (b % cada === 0) { g.fillStyle = U.sel && b >= U.sel[0] && b <= U.sel[1] ? "#fff" : "#aea8c8"; g.fillText(b + 1, x + 5, 49); } }
  const [a, b] = brazo(s), on = U.loop && U.modo === "escena", x = (a - U.b0) / U.vb * w, W = (b - a + 1) / U.vb * w;
  g.fillStyle = "#1a1730"; g.fillRect(0, 16, w, 13); g.fillStyle = on ? "#b9a6ff" : "#544d78"; g.beginPath(); g.roundRect(x + 1, 17, Math.max(4, W - 2), 11, 4); g.fill(); g.fillStyle = "#14111f"; g.fillRect(x + 6, 20, 2, 5); g.fillRect(x + W - 8, 20, 2, 5);
  for (const y of s.bl || []) if ("trmzvomf".includes(y.k) && y.on !== false) { g.fillStyle = COL[y.k]; g.fillRect(y.a / (n * 16) * w, 9.5, Math.max(2, (y.b - y.a) / (n * 16) * w - 1), 2.5); }
  if (pos && pos.id === s.id) { g.fillStyle = "#fff"; g.fillRect(pos.t / (n * 96) * w, 1, 2, 13); }
}
const brazo = (s) => { const b = U.br[s.id]; return b && b[0] < s.compases ? [b[0], Math.min(b[1], s.compases - 1)] : [0, s.compases - 1]; };
function rejilla(g, X, h, px, t0, nt) { const p = px * 6, paso = p > 9 ? 1 : p > 2.2 ? 4 : 16; for (let k = Math.floor(t0 / 6 / paso) * paso; k <= (t0 + nt) / 6; k += paso) { g.fillStyle = k % 16 === 0 ? "#544d78" : k % 4 === 0 ? "#2f2a48" : "#1f1b34"; g.fillRect(X(k * 6), 0, 1, h); } }
function zonas(g, X, h, q, s, ab) {
  for (const x of q ? q.tm : []) { const v = ab ? Trozos.aVista(x.a, x.b) : [x.a, x.b]; if (!v) continue; const [a, b] = v; g.fillStyle = COL.tm; g.fillRect(X(a * 6) + 1, 0, X(b * 6) - X(a * 6) - 2, ab ? 2 : 3); g.globalAlpha = .5; g.fillRect(X(a * 6), 0, 1, h); g.fillRect(X(b * 6) - 1, 0, 1, h); g.globalAlpha = 1; }
  for (const x of s.bl || []) if ("trmzvomf".includes(x.k) && x.on !== false) { g.fillStyle = COL[x.k] + (x.id === U.bl && U.que === "bloque" ? "30" : x.k === "tr" ? "18" : "0c"); g.fillRect(X(x.a * 6), 0, X(x.b * 6) - X(x.a * 6), h); }
}
function pintaFila(c, s, f) {
  const [g, w, h] = CV(c), q = Q(s, f.id), t0 = U.b0 * 96, nt = U.vb * 96, px = w / nt, X = (t) => (t - t0) * px;
  g.font = '13px "IBM Plex Sans",sans-serif';
  if (!q) { g.fillStyle = "#8a84a8"; g.fillText("Sin secuencia en esta escena", 10, h / 2 + 4); return; }
  if (f.tipo === "looper") { g.fillStyle = "#1a1730"; g.fillRect(X(0) + 1, 4, s.compases * 96 * px - 2, h - 8); g.fillStyle = "#ece8f8"; g.fillText(`Slot ${q.r.slot} del Looper en toda la escena`, Math.max(10, X(0) + 10), h / 2 + 4); return; }
  rejilla(g, X, h, px, t0, nt); zonas(g, X, h, q, s);
  const ns = (V[`${s.id}|${f.id}`] || {}).n || []; let a = 999, b = -1; for (const n of ns) { a = Math.min(a, n[1]); b = Math.max(b, n[1]); }
  const o = golpesDe(f) ? [...new Set(ns.map((n) => n[1]))].sort((x, y) => x - y) : null, ph = Math.max(2, Math.min(4, (h - 10) / Math.max(1, o ? o.length : b - a + 1)));
  g.fillStyle = colorDe(f);
  for (const [t, n, v, d] of ns) { if (t + d < t0 || t > t0 + nt) continue; const y = o ? o.indexOf(n) / Math.max(1, o.length - 1) : 1 - (n - a) / Math.max(1, b - a); g.globalAlpha = .4 + .6 * v / 127; g.fillRect(X(t) + .5, 5 + y * (h - 10 - ph), Math.max(2, d * px - 1), ph); }
  g.globalAlpha = 1; Trozos.sombra(g, X, h, s, f.id); if (!suena(s, f.id)) { g.fillStyle = "#8a84a8"; g.fillText("Callada en esta escena", 10, h / 2 + 4); }
  cursor(g, X, h, s);
}
const golpesDe = (f) => f.tipo === "bat" || f.tipo === "golpes";
function cursor(g, X, h, s) { if (pos && pos.id === s.id) { g.fillStyle = "#ffffffcc"; g.fillRect(X(pos.t), 0, 1.5, h); } }
function pintaRoll(c, s, f) {
  const [g, w, h] = CV(c), q = Q(), z = geo(c, f), {X, Y, ph, H, px, t0, nt} = z, listo = F && F.escena === s.id && F.fila === f.id;
  if (z.g) z.cs.forEach((x, k) => { g.fillStyle = k % 2 ? "#ffffff05" : "#ffffff0b"; g.fillRect(0, 2 + k * ph, w, ph - 1); });
  else for (let n = z.r.a; n <= z.r.b; n++) { const t = Math.max(0, U.b0) * 96, casa = mod(n - NOTA.indexOf(T.casa.tonica), 12) === 0; if (listo && enEscala(t, n)) { g.fillStyle = casa ? "#b9a6ff22" : "#ffffff0a"; g.fillRect(0, Y(n), w, ph - .5); } if (casa) { g.fillStyle = "#6f6894"; g.font = "11px sans-serif"; g.fillText(nota(n), 3, Y(n) + ph / 2 + 4); } }
  rejilla(g, X, h, px, t0, nt); Trozos.sombra(g, X, H, s, f.id); zonas(g, X, H, q, s, true);
  if (U.sel) { g.fillStyle = "#b9a6ff14"; g.fillRect(X(U.sel[0] * 96), 0, (U.sel[1] - U.sel[0] + 1) * 96 * px, H); }
  const P = q.fijo ? q.fijo.compases : q.r.comp; if (P && P < s.compases) for (let b = P; b < s.compases; b += P) { if (q.tm.some((x) => b * 16 >= x.a && b * 16 < x.b)) continue; g.fillStyle = "#b9a6ff"; g.fillRect(X(b * 96) - 1, 0, 2, H); g.font = "13px sans-serif"; g.fillText("↻", X(b * 96) + 5, 14); }
  if (X(s.compases * 96) < w) { g.fillStyle = "#0b0a14"; g.fillRect(X(s.compases * 96) + 1, 0, w, h); }
  const su = (V[`${s.id}|${f.id}`] || {}).n || [], col = colorDe(f), alfa = suena(s, f.id) ? 1 : .3;
  const caja = (t, n, d, fill) => { const x = X(t) + .5, y = Y(n) + 1, W = Math.max(2, (z.g ? Math.max(d, 4) : d) * px - 1); g.beginPath(); g.roundRect(x, y, W, Math.max(4, ph - 1), 3); fill ? g.fill() : g.stroke(); return [x, y, W]; };
  if (listo) {
    const cla = (t, n) => t * 256 + n, ed = new Set(NE.map((n) => cla(n.t, n.s))), oye = new Set(su.map((n) => cla(n[0], n[1])));
    g.fillStyle = COL.tr; for (const [t, n, v, d] of su) if (t + d >= t0 && t <= t0 + nt && !ed.has(cla(t, n))) { g.globalAlpha = alfa * (.4 + .5 * v / 127); caja(t, n, d, true); }
    for (const n of NE) {
      if (n.t + n.d < t0 || n.t > t0 + nt) continue; const va = !su.length || oye.has(cla(n.t, n.s)) || n.mueve;
      g.fillStyle = g.strokeStyle = n.h ? "#f2b866" : col; g.lineWidth = 1; g.globalAlpha = alfa * (n.rep ? .6 : 1) * (va ? (n.h ? 1 : .5 + .5 * n.v / 127) : .55);
      const [x, y, W] = caja(n.t, n.s, n.d, va); const e = n.h ? datosEd(n) : null; g.globalAlpha = 1;
      if (e && (e.rp > 1 || e.pr < 100 || e.co)) { g.fillStyle = "#14111f"; for (let i = 1; i < (e.rp || 1); i++) g.fillRect(x + W * i / e.rp, y + 1, 2, ph - 4); if (e.pr < 100) g.fillRect(x + 2, y + 2, W - 4, 2); if (e.co) g.fillRect(x + 2, y + ph - 6, 4, 2); }
      if (U.notas.includes(cn(n)) && !n.rep) { g.strokeStyle = "#fff"; g.lineWidth = 2; g.beginPath(); g.roundRect(x - .5, y - 1, W + 1, Math.max(4, ph), 4); g.stroke(); }
    }
  } else { g.fillStyle = col; for (const [t, n, v, d] of su) if (t + d >= t0 && t <= t0 + nt) { g.globalAlpha = .6 * (.4 + .6 * v / 127); caja(t, n, d, true); } }
  g.globalAlpha = 1; g.fillStyle = "#0b0a14"; g.fillRect(0, H, w, LANE); g.fillStyle = "#443e63"; g.fillRect(0, H, w, 1);
  if (U.carril === "fuerza") for (const n of listo ? NE : []) { if (n.t < t0 || n.t > t0 + nt) continue; g.fillStyle = n.h ? "#f2b866" : col; const a = n.v / 127 * (LANE - 6); g.fillRect(X(n.t) + .5, h - a, Math.max(2, Math.min(px * 6 - 1, 8)), a); }
  else { const pts = curvaDe(); g.strokeStyle = COL.mz; g.lineWidth = 2; g.beginPath(); if (pts.length && Trozos.hay()) { let va = false; for (let x = 0; x <= w; x += 3) { const t = t0 + x / px, y = h - 4 - valorCurva(pts, t + Trozos.corre(t)) / 127 * (LANE - 8); va ? g.lineTo(x, y) : g.moveTo(x, y); va = true; } } else if (pts.length) { g.moveTo(0, h - 4 - valorCurva(pts, t0) / 127 * (LANE - 8)); for (const [t, v] of pts) g.lineTo(X(t), h - 4 - v / 127 * (LANE - 8)); g.lineTo(w, h - 4 - valorCurva(pts, t0 + nt) / 127 * (LANE - 8)); } g.stroke(); }
  g.fillStyle = "#aea8c8"; g.font = '13px "IBM Plex Sans",sans-serif'; g.fillText(U.carril === "fuerza" ? "Fuerza" : curvaDe().length ? nombreCC(ccActual()) : `${nombreCC(ccActual())}: dibuja aquí su curva`, 6, H + 15);
  cursor(g, X, h, s);
}
const cn = (n) => n.tm + "|" + n.id, datosEd = (n) => { const z = trozoEn(n.t); return Object.assign({pr: 100, rp: 1, co: 0}, z.ed[n.id] || {}); };
// La máquina de una pista dice qué controles tiene (los mismos destinos de la modulación).
function maquina(p = pistaDe()) { const s = (p.salida || "").toLowerCase(), M = ((E.opciones || {}).modulacion || {}).maquinas || {}; const k = /fm-?1|shrub/.test(s) ? "shrub" : /microfreak/.test(s) ? "microfreak" : /mc-?101/.test(s) ? "mc101" : /circuit/.test(s) ? "circuit" : (p.mod || {}).maquina || ""; return Object.assign({clave: k || "libre"}, M[k] || {destinos: []}); }
const ccDe = (re, def) => { const d = (maquina().destinos || []).find((x) => re.test(x[0])); return d ? d[1] : def; }, ccActual = () => (FI().tipo !== "bat" ? (U.cc != null && !/:/.test(U.cc) ? U.cc : ccDe(/cutoff|frecuencia/i, 74)) : /:/.test(U.cc) ? U.cc : (([x]) => (x ? x[0] : "m:74"))(ccBat()));
// En la batería cada control dice de qué máquina es: «m:74» es el 74 de la MC-101.
const ccBat = (f = FI()) => ["m", "c"].flatMap((d) => { const p = D.pistas.find((x) => x.id === f[d]); return p ? (maquina(p).destinos || []).map((x) => [`${d}:${x[1]}`, `${d === "c" ? "Circuit" : "MC-101"} · ${x[0]}`]) : []; });
const curvas = (q = Q()) => { const k = FI().tipo === "bat" ? "cub" : "cu"; return (q[k] = q[k] || {}); };
const nombreCC = (cc) => (/:/.test(cc) ? (ccBat().find((x) => x[0] === cc) || [0, `CC ${cc.slice(2)}`])[1] : (maquina().destinos || []).find((x) => x[1] === cc) || [`CC ${cc}`])[0], curvaDe = () => (Q() ? curvas()[ccActual()] : null) || [];
const valorCurva = (p, t) => { if (!p.length) return 64; if (t <= p[0][0]) return p[0][1]; for (let i = 1; i < p.length; i++) if (t <= p[i][0]) { const [a, x] = p[i - 1], [b, y] = p[i]; return x + (y - x) * (t - a) / Math.max(1, b - a); } return p[p.length - 1][1]; };
function pintaEnergia() { const c = $("energia"); if (!c) return; const [g, w, h] = CV(c), n = total(); let x = 0; for (const e of T.escenas) { const W = e.compases / n * w; g.fillStyle = e.id === U.esc ? "#b9a6ff" : "#544d78"; g.fillRect(x + 1, h - Math.max(2, e.energia * (h - 2)), W - 2, h); x += W; } }

// ---- La pantalla ----
const bt = (txt, fn, o = {}) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, o.sel != null ? {ariaPressed: String(!!o.sel)} : {}, Object.fromEntries(Object.entries(o).filter(([k]) => k !== "sel"))));
const opc = (l, v) => l.map((x) => { const [a, b] = Array.isArray(x) ? x : [x, x]; return el("option", {value: String(a), textContent: b, selected: String(a) === String(v)}); });
function todo() {
  if (!T) return;
  const fo = document.activeElement && document.activeElement.id, s = S(), sx = $("tira").scrollLeft, k = U.esc + U.fila + U.que;
  if (U.nk !== k) { U.nk = k; U.notas = []; if (!Trozos.vista().some((x) => x.id === U.blq)) U.blq = null; }
  U.vb = Math.min(U.vb, s.compases); U.b0 = lim(U.b0, 0, s.compases - U.vb); if (U.sel && U.sel[0] >= s.compases) U.sel = null; if (U.sel) U.sel[1] = Math.min(U.sel[1], s.compases - 1);
  $("undo").disabled = !atras.length; $("redo").disabled = !adelante.length; $("loop").ariaPressed = String(U.loop); for (const m of ["escena", "tema"]) $("m-" + m).ariaPressed = String(U.modo === m);
  $("b-tema").ariaPressed = String(U.que === "tema"); $("salida").value = U.sal;
  document.body.classList.toggle("grande", !!U.grande); document.body.classList.toggle("sinpanel", !!U.grande && U.que === "pista"); Linea.arma(); $("tira").scrollLeft = sx; barra(s);
  $("ambito").replaceChildren(U.sel ? el("span", {className: "et", textContent: `Compases ${U.sel[0] + 1} a ${U.sel[1] + 1}`}) : el("span", {textContent: "Compases"}), U.br[s.id] ? bt("Loop en toda", () => { delete U.br[s.id]; ponLoop(); todo(); }, {className: "mini"}) : "");
  Paneles.pintar(); filas(s); U.fs = "";
  localStorage.setItem("yantra-donde", JSON.stringify({esc: U.esc, fila: U.fila}));
  $("reloj").textContent = textoReloj(); const x = fo && $(fo); if (x) x.focus({preventScroll: true});
  pinta(); mira();
}
const alFinal = (e) => (e.bl || []).filter((x) => "trmzvomf".includes(x.k) && x.on !== false && x.b >= e.compases * 16);
function abre(id, que) { const c = U.esc !== id; U.esc = id; if (que) U.que = que; else if (["bloque", "cambio"].includes(U.que)) U.que = "pista"; if (c) { U.sel = null; U.b0 = 0; U.llevar = null; if (typeof ponLoop === "function") ponLoop(true); } todo(); }
function escenaNueva() { const s = S(), i = idx(); let id; cambia(() => { id = uid(); T.escenas.splice(i + 1, 0, {id, nombre: `Escena ${T.escenas.length + 1}`, compases: 16, tipo: "", energia: s.energia, q: {}, on: {}, bl: []}); }); abre(id, "escena"); }
function barra(s) {
  const sep = () => el("i", {className: "s"}), h = [["nota", "Nota", "Toca en vacío para poner; toca una nota para elegirla (Shift suma), doble toque la borra; arrastra para mover; tira del final para alargar"], ["contorno", "Contorno", "Dibuja una línea y las notas la siguen, siempre en la escala"], ["borrar", "Borrar", "Pasa por encima para borrar"]];
  $("barra").replaceChildren(el("h2", {textContent: s.nombre}), bt("Escena", () => { U.que = U.que === "escena" ? "pista" : "escena"; todo(); }, {sel: U.que === "escena", id: "b-esc", title: "Nombre, largo, versiones, secciones, relación, hijas"}), bt((s.conv || {}).on ? "● Conversación" : "Conversación", () => { U.que = U.que === "conversa" ? "pista" : "conversa"; todo(); }, {sel: U.que === "conversa", id: "b-conv", title: "Una frase repartida entre la MicroFreak, la FM-1 y la MC-101, que muta mientras suena"}), bt("Otra idea de la escena", ideaEscena, {title: "Seed nueva en cada pista sin candado"}), sep(),
    ...h.map(([k, n, t]) => bt(n, () => { U.tool = k; todo(); }, {sel: U.tool === k, title: t, id: "h-" + k})), sep(), el("span", {className: "mut", textContent: "Carril"}), bt("Fuerza", () => { U.carril = "fuerza"; todo(); }, {sel: U.carril === "fuerza", id: "k-f"}), bt("Curva", () => { U.carril = "curva"; todo(); }, {sel: U.carril === "curva", id: "k-c", title: "Dibuja cómo se mueve un control de la máquina"}),
    U.carril === "curva" ? el("select", {id: "k-cc", style: {width: "150px"}, ariaLabel: "Control de la curva", onchange: (ev) => { U.cc = /:/.test(ev.target.value) ? ev.target.value : +ev.target.value; todo(); }}, opc(FI().tipo === "bat" ? ccBat() : (maquina().destinos || []).length ? maquina().destinos.map((x) => [x[1], x[0]]) : [[74, "Filtro (74)"], [71, "Resonancia (71)"], [1, "Mod (1)"], [7, "Volumen (7)"]], ccActual())) : "",
    U.carril === "curva" && curvaDe().length ? bt("Quitar curva", () => cambia(() => { delete curvas()[ccActual()]; }), {id: "k-q"}) : "", U.carril === "curva" ? Mas.botonPerillas(true) : "", sep(),
    el("span", {className: "mut", textContent: "Ver"}),
    ...[2, 4, 8, 16].filter((x) => x < s.compases).map((x) => bt(x + " c", () => zoom(x), {sel: U.vb === x, id: "v-" + x})), bt("Toda", () => zoom(999), {sel: U.vb === s.compases, id: "v-t"}));
}
function zoom(x) { const c = U.b0 + U.vb / 2; U.vb = Math.min(x, S().compases); U.b0 = Math.round(c - U.vb / 2); todo(); }
function ideaEscena() {
  let n = 0;
  cambia(() => { for (const f of D.filas) { const q = Q(S(), f.id); if (!q || q.lock || !suena(S(), f.id) || f.tipo === "looper" || f.tipo === "golpes") continue; recordar(q); delete q.fijo; q.r.seed = nueva(); if (f.tipo === "bat") { delete q.r.lib; Controles.ideaBeat(q.r.bat = q.r.bat || Controles.beatNuevo(), q.r.comp || 8, [cl(q.r.bat)]); componBat(q); porBajo = {esc: S().id, q}; } n++; } });
  di(n ? `Otra idea en ${n} pistas. Lo hecho a mano y lo que tiene candado sigue.` : "No hay pistas para cambiar: ponles una secuencia o abre sus candados.");
}

// ---- La franja: armonía, tónica y cambios ----
const donB = (x) => { const f = (v) => `${(v >> 4) + 1}${v % 16 ? "." + ((v % 16 >> 2) + 1) + (v % 4 ? "." + (v % 4 + 1) : "") : ""}`; return `${f(x.a)} → ${f(x.b)} · ${nl(x.b - x.a)}`; };
const nomTm = (x, q = Q()) => (x.r.calla ? "Callado" : [seedCorta(x.r.seed || q.r.seed), x.r.lib ? "♪ " + x.r.lib.nombre : x.r.bat ? (Baterista.ESTILOS[x.r.bat.partida] || {}).n : x.r.estilo ? Controles.NOMBRES_ESTILO[x.r.estilo] || x.r.estilo : "", x.r.dens != null ? x.r.dens + "%" : "", x.r.oct ? `oct ${x.r.oct > 0 ? "+" : ""}${x.r.oct}` : "", Object.keys(x.ed || {}).length ? "✎" : ""].filter(Boolean).join(" · "));
const nomB = (x) => Paneles.nombre(x), BL = (id = U.bl) => (S().bl || []).find((x) => x.id === id);
const boton = (x, top) => el("button", {type: "button", className: `bq${(x.k ? x.id === U.bl && U.que === "bloque" : (tmSel() || {}).id === x.id) ? " sel" : ""}${x.on === false || (x.r || {}).calla ? " off" : ""}`, id: "b-" + x.id, data: {b: x.id}, style: {"--k": COL[x.k || "tm"], top: top + "px"}, title: `${x.k ? nomB(x) : nomTm(x)} · ${donB(x)}`}, [el("i", {className: "i"}), el("span", {textContent: x.k ? nomB(x) : nomTm(x)}), el("i", {className: "d"})]);
function ubica() {
  const L = (Q() || {}).tm || [], k = U.b0 + "|" + U.vb + "|" + L.map((x) => x.id + x.a + "-" + x.b) + JSON.stringify(Trozos.propios() || 0); if (k === U.fs) return; U.fs = k; const a0 = U.b0 * 16, n = U.vb * 16;
  Trozos.ubica();
  for (const x of L) { const e = $("b-" + x.id); if (!e) continue; const v = Trozos.aVista(x.a, x.b); e.hidden = !v; if (!v) continue; const l = (v[0] - a0) / n * 100, w = (v[1] - v[0]) / n * 100; e.style.left = l + "%"; e.style.width = `calc(${w}% - 2px)`; e.children[1].style.marginLeft = l < 0 ? `${-l / w * 100}%` : ""; }
  for (const l of document.querySelectorAll(".ln[data-l=tm]")) l.querySelector(".va").hidden = L.some((x) => x.b > a0 && x.a < a0 + n);
}
// Dos del mismo tipo no se enciman: el nuevo recorta al que estaba.
const sigueEn = (x, pasos) => { if ((x.k === "arm" || x.k === "ton") && pasos > 0) x.d.fase = (x.d.fase || 0) + pasos / 16; return x; };      // el trozo que sigue no parte de nuevo: sus acordes van donde iban
function poneB(s, x) {
  const ig = (y) => y.id !== x.id && y.k === x.k && (x.k === "arm" || x.k === "ton" || x.k === "mf" || (x.k === "mz" && (y.d || {}).tipo === (x.d || {}).tipo)), o = [];
  Paneles.fijaRise(s, x);
  for (const y of s.bl || []) { if (y.id === x.id) continue; if (!ig(y) || y.b <= x.a || y.a >= x.b) { o.push(y); continue; } if (y.a < x.a) o.push(Object.assign({}, y, {b: x.a})); if (y.b > x.b) o.push(sigueEn(Object.assign(cl(y), {id: y.a < x.a ? uid() : y.id, a: x.b}), x.b - y.a)); }
  o.push(x); s.bl = o;
}
function nuevoB(k, a, b) {
  if (k === "mf" && !Freak.datos(() => nuevoB(k, a, b))) return;
  if (k === "mf" && !D.pistas.some(Paneles.esFreak)) return di("Primero di qué secuencia suena en la MicroFreak: elige su pista → Sonido → «Suena en la MicroFreak».", true);
  const s = S(), tot = s.compases * 16;
  if (a == null) { const c = U.sel, y = U.que === "bloque" && BL(); if (c) { a = c[0] * 16; b = (c[1] + 1) * 16; } else if (y && "trmzvomf".includes(y.k) && "trmzvomf".includes(k)) { a = y.a; b = y.b; } else { b = tot; a = k === "arm" || k === "ton" ? 0 : tot - Math.min(tot, k === "tr" ? 16 : k === "vo" || k === "mf" ? 64 : 128); } }
  const x = Paneles.bloqueNuevo(k, a, b, s); cambia(() => { poneB(s, x); if (k === "arm") Paneles.sueltaTon(s, x); }, "", true); U.que = "bloque"; U.bl = x.id; todo();
}
function largoEscena(s, n) {
  const v = s.compases * 16, t = n * 16; s.compases = n;
  for (const xs of Object.values(s.blo || {})) for (const x of xs) if (x.b === v && t > v) x.b = t;      // lo que llegaba al final sigue llegando
  s.bl = (s.bl || []).map((x) => { if (x.a === 0 && x.b === v) x.b = t; else if (x.b === v || x.b > t) { const w = Math.min(t, x.b - x.a); x.b = t; x.a = x.k === "arm" || x.k === "ton" ? Math.min(x.a, t - 16) : t - w; } return x; }).filter((x) => x.b > x.a && x.a >= 0);
}

// ---- Las pistas ----
function filas(s) {
  const out = [];
  for (const f of D.filas) {
    const q = Q(s, f.id), ab = abierta(f), p = pistaDe(f), e = dueno(s, f.id), u = q ? usos(sid(s, f.id)).length : 0, sel = f.id === U.fila && U.que === "pista", mudas = f.pistas.map((i) => D.pistas.find((x) => x.id === i));
    if (ab) out.push(Trozos.fila());
    if (ab && f.tipo !== "golpes") out.push(filaTramos(s, q));
    const cab = el("div", {className: "nom"}, [el("button", {type: "button", className: "n", id: "p-" + f.id, onclick: () => { U.fila = f.id; U.que = "pista"; todo(); }}, [el("b", {textContent: f.nombre}), el("span", {textContent: f.tipo === "bat" ? "Circuit + MC-101" : `${p.salida} · ${p.canal}`})]),
      q ? bt(suena(s, f.id) ? "●" : "○", () => cambia(() => { s.on[f.id] = !suena(s, f.id); }), {className: "mini", sel: suena(s, f.id), title: "Suena en esta escena", ariaLabel: `${f.nombre} suena en esta escena`, id: "on-" + f.id}) : "",
      bt("M", () => cambia(() => { const v = !mudas[0].mute; mudas.forEach((x) => { x.mute = v; }); }), {className: "mini so", sel: mudas[0].mute, title: "Callar en todo el tema", ariaLabel: `Callar ${f.nombre}`, id: "mu-" + f.id}),
      bt("S", () => cambia(() => { const v = !mudas[0].solo; mudas.forEach((x) => { x.solo = v; }); }), {className: "mini so", sel: mudas[0].solo, title: "Escuchar sola", ariaLabel: `Escuchar sola ${f.nombre}`, id: "so-" + f.id})]);
    let abajo = [];
    if (ab && golpesDe(f)) {
      const b = f.tipo === "bat" ? q.r.bat : null;
      abajo = carriles(f).map(([n, , d, k]) => el("div", {className: `voz${b && b.off[d].includes(k) ? " off" : ""}`, style: {height: "24px"}}, [b ? bt(b.off[d].includes(k) ? "○" : "●", () => Paneles.sonido(d, k), {title: "Actúa o no", ariaLabel: `${n} actúa`}) : "", el("button", {type: "button", className: "n", textContent: n, onclick: () => { U.son = `${d}:${k}`; U.pag.bat = "voces"; todo(); }}), el("span", {className: "mut", textContent: d === "c" ? "Cir" : d === "m" ? "MC" : ""}), b ? bt("⟳", () => Paneles.otraVoz(d, k), {title: `Otra idea solo para ${n}`, ariaLabel: `Otra idea solo para ${n}`}) : ""]));
      if (b && b.off.c.length + b.off.m.length) abajo.push(bt(`+ Sonidos (${b.off.c.length + b.off.m.length} apagados)`, () => { U.fila = f.id; U.que = "pista"; U.pag.bat = "prin"; todo(); }, {id: "massonido", className: "mini", title: "Se prenden con un clic, abajo en Principal"}));
    } else if (ab) abajo = [e !== s ? el("span", {className: "et", textContent: `La de ${e.nombre}: cambia en las dos`}) : u > 1 ? el("span", {className: "et", textContent: `Enlazada en ${u} escenas`}) : "", manos(q) ? el("span", {className: "mano", textContent: `${manos(q)} a mano`}) : "", q.lock ? el("span", {className: "mut", textContent: "Con candado"}) : "", q.fijo ? el("span", {className: "mut", textContent: "Notas traídas tal cual"}) : ""];
    out.push(el("div", {className: `pi${sel ? " sel" : ""}${mudas[0].mute ? " muda" : ""}`}, [el("div", {className: `c${ab && golpesDe(f) ? " bat" : ""}`, style: {"--k": colorDe(f)}}, ab && golpesDe(f) ? [...abajo, cab] : [cab, ...abajo]), el("canvas", {id: "cv-" + f.id, data: {f: f.id}, style: {height: ALTO(f) + "px"}, role: "img", ariaLabel: `Notas de ${f.nombre}`})]));
  }
  out.push(el("div", {className: "f", style: {padding: "6px 14px"}}, [bt("+ Pista", () => Paneles.pistaNueva(), {id: "maspista"})]));
  $("pistas").replaceChildren(...out);
  aLaVista();
}
// La pista abierta se ve entera al elegirla o al cambiar el alto del panel, carril de fuerza o curva incluido.
function aLaVista() {
  const C = $("centro"), c = $("cv-" + U.fila), k = [U.esc, U.fila, C.clientHeight, c && c.offsetHeight].join(); if (movil() || !c || U.vk === k) return;
  U.vk = k; const R = C.getBoundingClientRect(), a = R.top + $("fijo").offsetHeight, r = c.getBoundingClientRect(), y = r.top - 56;
  if (r.bottom > R.top + C.clientHeight) C.scrollTop += Math.min(r.bottom - R.top - C.clientHeight, y - a); else if (y < a) C.scrollTop += y - a;
}
function filaTramos(s, q) {
  const cada = [1, 2, 4, 8, 16].filter((x) => x < s.compases);
  return el("div", {className: "pi fr"}, [el("div", {className: "c"}, [el("b", {textContent: "Tramos"}), bt("+", () => { const b = barras() || [Math.floor(U.b0), Math.min(s.compases, Math.floor(U.b0) + Math.min(8, U.vb)) - 1]; nuevoTm(b[0] * 16, (b[1] + 1) * 16); }, {className: "mini", title: "Tramo con otra seed: en los compases elegidos o en los que ves", ariaLabel: "Agregar tramo", id: "mastm"}),
    q.tm.length ? bt("⟳", () => { cambia(() => dado(q, FI())); di("Otra seed en todos los tramos."); }, {className: "mini", title: "Otra seed a todos los tramos de esta pista a la vez", ariaLabel: "Otra seed a todos los tramos", id: "dadotm"}) : "",
    el("select", {id: "rep", className: "mini", style: {width: movil() ? "26px" : "96px", minHeight: "21px", height: "21px", padding: "0 2px"}, ariaLabel: "Repartir en tramos", onchange: (ev) => reparte(ev.target.value)}, [el("option", {value: "", textContent: "Repartir…"}), ...[["s", "Otra seed cada"], ["e", "Otra seed y estilo cada"], ["ed", "Seed, estilo, densidad y largo cada"], ["ab", "Alternar A y B cada"]].map(([k, n]) => el("optgroup", {label: n}, cada.map((x) => el("option", {value: `${k}|${x}`, textContent: `${n} ${nl(x * 16)}`})))), q.tm.length ? el("option", {value: "no", textContent: "Quitar todos los tramos"}) : ""])]),
    el("div", {className: "ln", data: {l: "tm"}, style: {height: "26px"}}, [el("span", {className: "va", textContent: "Una sola seed en toda la escena. Arrastra aquí para dar otra a un tramo"}), ...q.tm.map((x) => boton(x, 2))])]);
}
function nuevoTm(a, b) { let x; const q = Q(); cambia(() => { x = hazTm(q, a, b, {seed: nueva()}); if (FI().tipo === "bat") { x.r.bat = cl(q.r.bat || Controles.beatNuevo()); oyeBajo(x.r.bat, a, b, true); Controles.ideaBeat(x.r.bat, (b - a) / 16, [q.r.bat]); beatTm(q, x); } }, "", true); eligeTm(x); todo(); di("Tramo con su seed. Lo que muevas abajo cambia solo este tramo."); }
// Al resortear, los tramos que comparten seed (A y B) la siguen compartiendo.
function dado(q, f) { const m = {}; for (const x of q.tm) { const k = x.r.seed || "·"; m[k] = m[k] || {seed: nueva()}; x.r.seed = m[k].seed; if (f.tipo === "bat") { delete x.r.lib; x.r.bat = x.r.bat || cl(q.r.bat); oyeBajo(x.r.bat, x.a, x.b, true); if (!m[k].seeds) { Controles.ideaBeat(x.r.bat, (x.b - x.a) / 16, [q.r.bat]); m[k].seeds = cl(x.r.bat.seeds); } x.r.bat.seeds = cl(m[k].seeds); beatTm(q, x); } } }
function parte(f, q, a, z, w, m) {
  const ES = f.tipo === "bat" ? Object.keys(Controles.GROOVES) : Controles.estilos(f.id).map((x) => x[0]).filter((x) => !["roll", "biblioteca", "goapsy", "psygoa", "marbles", "acidotd3", "flauta"].includes(x)), al = (l) => l[Math.random() * l.length | 0], AB = [{}, {}]; let k = 0;
  const una = () => { const r = {seed: nueva()}; if (m[0] === "e") { if (f.tipo === "bat") r.bat = Object.assign(Controles.ponEstilo(cl(q.r.bat), al(ES)), {seeds: null}); else r.estilo = al(ES); } if (m === "ed") { r.dens = lim(Math.round((q.r.dens || 100) * (.4 + Math.random() * .7)), 15, 100); if (f.tipo === "bat") r.bat.densidad = r.dens; else r.control = {gate: +(.25 + Math.random() * .65).toFixed(2)}; } if (f.tipo === "bat" && !r.bat) r.bat = Object.assign(cl(q.r.bat), {seeds: null}); return r; };
  if (m === "ab") { AB[0] = una(); AB[1] = una(); if (f.tipo === "bat") AB.forEach((r) => Controles.ideaBeat(r.bat, w / 16)); }
  for (let p = a; p < z; p += w, k++) { const x = {id: uid(), a: p, b: Math.min(z, p + w), r: m === "ab" ? cl(AB[k % 2]) : una(), ed: {}}; pisa(q, x); if (f.tipo === "bat") beatTm(q, x); }
  return k;
}
function reparte(v) {
  if (!v) return; const q = Q(), b = barras(), a = b ? b[0] * 16 : 0, z = b ? (b[1] + 1) * 16 : S().compases * 16; let k = 0; const [m, n] = v.split("|");
  cambia(() => { if (v === "no") q.tm = []; else { delete q.fijo; k = parte(FI(), q, a, z, +n * 16, m); } U.sel = null; });
  if (k) di(`${k} tramos${m === "ab" ? ", A y B alternados" : " con seed propia"}. Tócalos para ajustarlos uno a uno, o ⟳ para otra seed en todos.`);
}

// ---- Tocar la pantalla: roll, regla, franja y tira ----
let G = null;      // lo que se está arrastrando
const px = (ev, c) => { const r = c.getBoundingClientRect(); return [ev.clientX - r.left, ev.clientY - r.top, r.width, r.height]; };
const bar = (x, w) => lim(Math.floor(U.b0 + x / w * U.vb), 0, S().compases - 1);
function notaEn(z, x, y) { let m = null; for (const n of NE) { const a = z.X(n.t), W = Math.max(7, Math.max(n.d, z.g ? 5 : 1) * z.px), Y = z.Y(n.s); if (x >= a - 2 && x <= a + W + 2 && y >= Y - 1 && y <= Y + z.ph + 1) m = n; } return m; }
const refrescaEd = (n) => { if (!golpes()) n.s = lleva(n.t, n.n); };
function rollAbajo(ev, c) {
  const z = geo(c), [x, y] = px(ev, c), q = Q(); if (!F || F.fila !== U.fila || F.escena !== U.esc) return; const t = lim(z.t0 + x / z.px, 0, S().compases * 96 - 1), base = foto();
  if (y > z.H) { G = {q: U.carril === "fuerza" ? "fuerza" : "curva", c, base, toca: new Map(), cu: cl(curvaDe())}; return rollMueve(ev); }
  if (U.tool === "cortar") { const g = ev.shiftKey || z.px * 6 > 9 ? 1 : z.px * 6 > 2.2 ? 4 : 16; return Trozos.cortar(lim(Math.round(t / 6 / g) * g, 0, S().compases * 16)); }
  if (U.tool === "borrar") { G = {q: "borrar", c, base, idos: []}; return rollMueve(ev); }
  if (U.tool === "contorno" && !z.g) { G = {q: "contorno", c, base, toca: new Map()}; return rollMueve(ev); }
  const n = notaEn(z, x, y);
  if (n) {
    const ya = performance.now(); if (U.ult && U.ult[0] === cn(n) && ya - U.ult[1] < 350) { cambia(() => { quitaEd(n); U.notas = []; }); U.ult = null; return; } U.ult = [cn(n), ya];
    const k = cn(n); if (ev.shiftKey) U.notas = U.notas.includes(k) ? U.notas.filter((w) => w !== k) : [...U.notas, k]; else if (!U.notas.includes(k)) U.notas = [k];
    const fin = z.X(n.t + n.d) - x < Math.min(9, n.d * z.px / 3) && !z.g; G = {q: fin ? "largo" : "mueve", c, base, n, x, y, t, o: NE.filter((w) => U.notas.includes(cn(w)) && !w.rep || w === n).map((w) => [w, w.t, w.n, w.s, w.d]), s0: z.S(y)}; Paneles.pintar(); return pinta();
  }
  if (z.g && !z.cs.length) return;
  const t2 = Math.floor(t / 6) * 6, m = nuevaNota(t2, z.S(y), 6); NE = NE.filter((w) => !(w.t === t2 && w.id === m.id)); NE.push(m); refrescaEd(m); G = {q: "nueva", c, base, n: m, t: t2}; U.notas = []; pinta(); sonarNota(m);
}
function rollMueve(ev) {
  const g = G, z = geo(g.c), [x, y] = px(ev, g.c), t = lim(z.t0 + x / z.px, 0, S().compases * 96 - 1); g.movio = g.movio || Math.hypot(x - (g.x ?? x), y - (g.y ?? y)) > 3 || !("x" in g);
  if (g.q === "nueva") g.n.d = z.g ? 3 : Math.max(6, Math.round((t - g.t) / 6 + .4) * 6);
  if (g.q === "largo" && g.movio) for (const [n, , , , d] of g.o) { n.d = Math.max(2, Math.round((d + t - g.t) / 3) * 3); n.mueve = 1; }
  if (g.q === "mueve" && g.movio) { const dt = Math.round((t - g.t) / 6) * 6, ds = z.S(y) - g.s0; for (const [n, t0, n0, s0] of g.o) { const tz = trozoEn(t0); n.t = lim(t0 + dt, tz.ini, tz.ini + tz.largo - 1); n.mueve = 1; if (z.g) { if (g.o.length === 1) { n.s = z.S(y); n.n = n.s % 128; } } else { n.n = ds ? escribe(n.t, s0 + ds) : n0; refrescaEd(n); } } }
  if (g.q === "borrar") { const n = notaEn(z, x, y); if (n) { g.idos.push(n); NE = NE.filter((w) => w !== n); } }
  if (g.q === "contorno") { const x0 = g.x1 ?? x, a = z.t0 + Math.min(x0, x) / z.px, b = z.t0 + Math.max(x0, x) / z.px; for (const n of NE) if (!n.rep && n.t + 3 >= a - 3 && n.t <= b + 3) { n.n = escribe(n.t, z.S(y)); refrescaEd(n); n.mueve = 1; g.toca.set(n, n.t); } g.x1 = x; }
  if (g.q === "fuerza") { const v = lim(Math.round((z.h - y) / (LANE - 6) * 127), 1, 127); for (const n of NE) if (!n.rep && Math.abs(z.X(n.t) + 3 - x) < Math.max(4, z.px * 3)) { n.v = v; g.toca.set(n, n.t); } }
  if (g.q === "curva") { const v = lim(Math.round((z.h - 4 - y) / (LANE - 8) * 127), 0, 127), salto = Trozos.corre(t), k = Math.round((t + salto) / 12) * 12; if (g.salto !== salto) { g.k0 = null; g.salto = salto; } const k0 = g.k0 ?? k; g.cu = g.cu.filter((p) => !(p[0] >= Math.min(k, k0) && p[0] <= Math.max(k, k0))); g.cu.push([Math.min(k, S().compases * 96 - 1), v]); if (g.k0 != null && g.k0 !== k) g.cu.push([g.k0, g.v0]); g.k0 = k; g.v0 = v; g.cu.sort((a, b) => a[0] - b[0]); curvas()[ccActual()] = g.cu; }
  pinta();
}
function suelta() {
  const g = G; G = null; if (!g) return;
  if (g.q === "loop" || g.q === "elige" || g.q === "mapa") { if (g.q === "loop") ponLoop(); return todo(); }
  if (g.q === "escena") return sueltaEscena(g);
  if (g.q === "alarga" || g.q === "bloque" || g.q === "bnuevo" || g.q === "energia" || g.q === "loopT") return g.fin();
  const hecho = () => { const antes = JSON.parse(g.base); T = Object.assign(antes.T); };
  if (g.q === "nueva") { hecho(); cambia(() => ponEd(g.n)); return; }
  if (["mueve", "largo"].includes(g.q)) { if (!g.movio) return todo(); hecho(); const vs = g.o.map((o) => [o[0], o[1]]); cambia(() => vs.forEach(([n, t0]) => { n.mueve = 0; ponEd(n, t0); if (golpes() && FI().tipo === "bat" && n.id.split(".")[1].slice(1) !== String(n.n)) cambiaCarril(n, t0); })); return; }
  if (g.q === "borrar") { hecho(); if (g.idos.length) cambia(() => g.idos.forEach(quitaEd)); return; }
  if (g.q === "contorno" || g.q === "fuerza") { hecho(); if (g.toca.size) cambia(() => g.toca.forEach((t0, n) => { n.mueve = 0; ponEd(n, t0); })); return; }
  if (g.q === "curva") { hecho(); cambia(() => { curvas()[ccActual()] = g.cu; }); }
}
function cambiaCarril(n, t0) { const z = trozoEn(t0), v = z.ed[n.id], m = n.s >= 128; if (v.g) z.ed[n.id] = null; else delete z.ed[n.id]; delete v.g; z.ed[`${Math.floor(v.t / 6)}.${m ? "m" : "c"}${n.n}`] = v; }
$("pistas").addEventListener("pointerdown", (ev) => {
  const b = ev.target.closest(".bq"), l = ev.target.closest(".ln"); if (l) return franjaAbajo(ev, l, b);
  const c = ev.target.closest("canvas[data-f]"); if (!c) return; const f = FI(c.dataset.f);
  if (!abierta(f)) { U.fila = f.id; U.que = "pista"; return todo(); }
  if (ev.button) return; c.setPointerCapture(ev.pointerId); rollAbajo(ev, c); ev.preventDefault();
});
addEventListener("pointermove", (ev) => { if (!G) return; if (G.mueve) G.mueve(ev); else if (G.c) rollMueve(ev); });
addEventListener("pointerup", suelta); addEventListener("pointercancel", suelta);
$("regla").addEventListener("pointerdown", (ev) => {
  const c = $("regla"), [x, y, w] = px(ev, c), s = S(); c.setPointerCapture(ev.pointerId);
  if (y < 14) { const va = (e2) => { const q = px(e2, c)[0]; U.b0 = lim(Math.round(q / w * s.compases - U.vb / 2), 0, s.compases - U.vb); pinta(); }; G = {q: "mapa", mueve: va}; return va(ev); }
  if (y < 31) { const [a, b] = brazo(s), X = (v) => (v - U.b0) / U.vb * w, k0 = bar(x, w), que = Math.abs(x - X(a)) < 10 ? "a" : Math.abs(x - X(b + 1)) < 10 ? "b" : x > X(a) && x < X(b + 1) && b - a + 1 < s.compases ? "m" : "n"; G = {q: "loop", mueve: (e2) => { const k = bar(px(e2, c)[0], w), n = b - a; U.br[s.id] = que === "a" ? [Math.min(k, b), b] : que === "b" ? [a, Math.max(a, k)] : que === "m" ? ((p) => [p, p + n])(lim(a + k - k0, 0, s.compases - 1 - n)) : [Math.min(k0, k), Math.max(k0, k)]; U.loop = true; U.modo = "escena"; U.cambio = false; pinta(); }}; return; }
  const k0 = bar(x, w), solo = U.sel && U.sel[0] === k0 && U.sel[1] === k0; U.sel = solo ? null : [k0, k0]; G = {q: "elige", mueve: (e2) => { const k = bar(px(e2, c)[0], w); U.sel = [Math.min(k0, k), Math.max(k0, k)]; pinta(); }}; pinta();
});
function franjaAbajo(ev, l, b) {
  if (l.dataset.l === "blo") return Trozos.abajo(ev, l, b);
  if (ev.button) return; const k = l.dataset.l, w = l.getBoundingClientRect().width, s = S(), tot = s.compases * 16, fino = k === "cam" ? U.rej : 16, paso = (e2) => Math.round((U.b0 * 16 + px(e2, l)[0] / w * U.vb * 16) / fino) * fino, base = foto(); ev.preventDefault();
  if (!b) { const a0 = lim(Math.floor((U.b0 * 16 + px(ev, l)[0] / w * U.vb * 16) / fino) * fino, 0, tot - fino); let r = null; G = {q: "bnuevo", mueve: (e2) => { const p = lim(paso(e2), 0, tot); r = p > a0 ? [a0, Math.max(a0 + fino, p)] : [p, a0 + fino]; }, fin: () => { if (!r) return; if (k === "tm") { const [y, z] = Trozos.aSec([r[0] / 16, r[1] / 16 - 1]); nuevoTm(y * 16, (z + 1) * 16); } else nuevoB(k === "cam" ? "mz" : k, ...r); }}; return; }
  const deTm = k === "tm", x = deTm ? Q().tm.find((y) => y.id === b.dataset.b) : BL(b.dataset.b); if (!x) return; const o = {a: x.a, b: x.b}, p0 = paso(ev), que = ev.target.className === "i" ? "a" : ev.target.className === "d" ? "b" : "m"; let movio = false;
  G = {q: "bloque", mueve: (e2) => { const d = paso(e2) - p0; if (!d && !movio) return; movio = true; if (que === "a") x.a = lim(o.a + d, 0, x.b - fino); else if (que === "b") x.b = lim(o.b + d, x.a + fino, tot); else { const n = lim(d, -o.a, tot - o.b); x.a = o.a + n; x.b = o.b + n; } ubica(); pinta(); },
    fin: () => {
      if (!movio) { if (deTm) { const ya = tmSel() && tmSel().id === x.id; if (ya) U.sel = null; else eligeTm(x); } else { U.que = "bloque"; U.bl = x.id; } return todo(); }
      const f = {a: x.a, b: x.b}; T = JSON.parse(base).T;
      cambia(() => { if (deTm) { const q = Q(), y = q.tm.find((z) => z.id === x.id); if (que === "a") y.ed = f.a > y.a ? recortaEd(y.ed, f.a - y.a, 1e6) : Object.fromEntries(Object.entries(y.ed || {}).map(([i, v]) => [i.replace(/^\d+/, parseInt(i) + y.a - f.a), v && Object.assign({}, v, {t: v.t + (y.a - f.a) * 6})])); Object.assign(y, f); if (y.r.bat) beatTm(q, y); pisa(q, y); eligeTm(y); } else { const y = BL(x.id); Object.assign(y, f); poneB(S(), y); U.que = "bloque"; U.bl = y.id; } });
    }};
}
function sueltaEscena(g) { if (!g.va) return; g.c.classList.remove("lleva"); g.c.style.transform = ""; const cs = [...document.querySelectorAll(".es")]; let j = cs.findIndex((c) => { const r = c.getBoundingClientRect(); return g.x < r.left + r.width / 2; }); if (j < 0) j = cs.length; if (j > g.i) j--; addEventListener("click", (e) => { e.stopPropagation(); e.preventDefault(); }, {capture: true, once: true}); setTimeout(() => dispatchEvent(new Event("nada")), 0); if (j !== g.i) cambia(() => { const [e] = T.escenas.splice(g.i, 1); T.escenas.splice(j, 0, e); }); else todo(); }
$("centro").addEventListener("wheel", (ev) => { if (!T || !(ev.shiftKey || Math.abs(ev.deltaX) > Math.abs(ev.deltaY) || ev.ctrlKey)) return; ev.preventDefault(); if (ev.ctrlKey) return zoom(lim(ev.deltaY > 0 ? U.vb * 2 : U.vb / 2, 1, 256)); U.b0 = lim(U.b0 + Math.sign(ev.deltaX || ev.deltaY) * Math.max(1, U.vb >> 3), 0, S().compases - U.vb); pinta(); }, {passive: false});
{ const d = $("div"); d.onpointerdown = (ev) => { d.setPointerCapture(ev.pointerId); const y0 = ev.clientY, h0 = $("abajo").offsetHeight; G = {q: "bloque", mueve: (e2) => { const h = lim(h0 + y0 - e2.clientY, 60, innerHeight - 260); $("abajo").style.height = h + "px"; $("abajo").style.maxHeight = h + "px"; }, fin: todo}; }; d.ondblclick = () => { $("abajo").style.height = $("abajo").style.maxHeight = ""; todo(); }; }
$("undo").onclick = () => vuelve(atras, adelante); $("redo").onclick = () => vuelve(adelante, atras);
$("b-tema").onclick = () => { U.que = U.que === "tema" ? "pista" : "tema"; todo(); }; $("b-temas").onclick = () => Paneles.temas(); $("b-aj").onclick = () => Mas.ajustes();
addEventListener("resize", () => { clearTimeout(U.rz); U.rz = setTimeout(todo, 120); });
addEventListener("keydown", (ev) => {
  if (!T || /^(INPUT|SELECT|TEXTAREA)$/.test(ev.target.tagName) && !(ev.target.type === "range") || $("hoja").open) return; const k = ev.key.toLowerCase();
  if ((ev.ctrlKey || ev.metaKey) && k === "z") { ev.preventDefault(); return ev.shiftKey ? vuelve(adelante, atras) : vuelve(atras, adelante); }
  if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && Trozos.tecla(ev, k)) return;
  if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
  if (k === " ") { ev.preventDefault(); $("play").click(); } else if (k === "l") $("loop").click(); else if (k === "g") otraSeed(); else if (k === "t") nuevoB("tr"); else if (k === "f") Linea.grande(); else if (k === "+" || k === "-") Linea.zoom(k === "+" ? 1.6 : 1 / 1.6);
  else if (k === "escape") { if (U.notas.length) U.notas = []; else if (U.tool === "cortar") U.tool = "nota"; else if (U.blq) U.blq = null; else if (U.sel) U.sel = null; else if (U.que !== "pista") U.que = "pista"; else U.grande = false; todo(); }
  else if (k === "delete" || k === "backspace") { ev.preventDefault(); const n = elegidas(); if (n.length) cambia(() => { n.forEach(quitaEd); U.notas = []; }); else if (U.que === "bloque") cambia(() => { S().bl = S().bl.filter((x) => x.id !== U.bl); U.que = "pista"; }); else if (Trozos.elegido()) Trozos.borrar(); else if (tmSel()) cambia(() => { const q = Q(), t = tmSel(); q.tm = q.tm.filter((x) => x !== t); U.sel = null; }); }
});
const elegidas = () => NE.filter((n) => !n.rep && U.notas.includes(cn(n)));
function pintaElegidas() { if (U.notas.length) { const hay = new Set(NE.map(cn)); U.notas = U.notas.filter((k) => hay.has(k)); } }

// ---- Empezar ----
// Algo cambió en el servidor sin que lo pidieras aquí (una toma de perillas, una perilla aprendida): se lee, y se puede deshacer.
async function refresca() {
  if (relojG || enVuelo) return false; const d = await api("/api/obra"); if (relojG || enVuelo || !d.obra) return false;
  atras.push(foto()); adelante = []; ultK = ""; Object.assign(D, d); T = d.obra; V = {}; F = null; NE = [];
  servidor = {tema: JSON.stringify(D.tema), aprender: JSON.stringify(D.aprender), energia_suena: D.energia_suena, fb: JSON.stringify(D.fb)}; recuerdaPistas(D.pistas); asegura(); todo(); return true;
}
async function cargar() {
  D = await api("/api/obra"); if (!E) { E = await api("/api/estudio"); Controles.ponKit(E.kit_mc); } T = D.obra; V = {}; F = null; NE = [];
  servidor = {tema: JSON.stringify(D.tema), aprender: JSON.stringify(D.aprender), energia_suena: D.energia_suena, fb: JSON.stringify(D.fb)}; recuerdaPistas(D.pistas);
  if (!T) return Paneles.inicio();
  for (const e of T.escenas) { e.q = e.q || {}; e.on = e.on || {}; e.bl = e.bl || []; }
  $("inicio")?.remove(); document.body.classList.remove("sin");
  if (!T.escenas.some((e) => e.id === U.esc)) {        // donde quedaste; si no, la primera escena con algo
    const ult = JSON.parse(localStorage.getItem("yantra-donde") || "null") || {}, con = T.escenas.find((e) => D.filas.some((f) => sid(e, f.id)));
    if (T.escenas.some((e) => e.id === ult.esc)) Object.assign(U, ult); else { U.esc = (con || T.escenas[0]).id; U.fila = (D.filas.find((f) => sid(S(), f.id)) || D.filas[0]).id; }
  }
  asegura(); if (D.ajena) Paneles.ajena();
  Controles.iniciar(E, () => todo(), () => D.filas.filter((f) => f.tipo === "sec" && Q(S(), f.id)).map((f) => [f.id, f.nombre]));
  todo();
}
addEventListener("load", () => cargar().catch((e) => di("No pude leer el tema: " + e.message, true)));
addEventListener("beforeunload", (ev) => { if (relojG || enVuelo) { ev.preventDefault(); if (relojG) enviar(); } });
