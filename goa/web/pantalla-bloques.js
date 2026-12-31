// Una pantalla · los bloques de una secuencia: cortarla, correrla, borrar partes, copiar un trozo, y dos secuencias por
// turnos en la misma máquina. Son de la escena (`escena.blo[fila]` = [{id, a, b, o}], en pasos): suena de `a` a `b` y ahí se
// oye desde el paso `o` de la secuencia. Sin bloques suena entera. Lo que suena lo calcula goa/obra.py.
"use strict";
const Trozos = (() => {
const tot = (e = S()) => e.compases * 16, GRIS = "#0b0a14b8";
let copiado = null, donde = null, guia = null;      // el trozo copiado; el paso donde se pega; el bloque que se arrastra en la línea del tema

// ---- Leer ----
function propios(e = S(), f = U.fila) {              // los de la escena, o los de su madre mientras no tenga los suyos
  const v = new Set(); while (!((e.blo || {})[f]) && e.madre && !(e.propias || []).includes(f) && !v.has(e.id)) { v.add(e.id); const m = T.escenas.find((x) => x.id === e.madre); if (!m) break; e = m; }
  return (e.blo || {})[f] || null;
}
const hay = (e = S(), f = U.fila) => !!propios(e, f);
const vista = (e = S(), f = U.fila) => { const t = tot(e), xs = propios(e, f); return xs ? xs.filter((x) => x.a < t).map((x) => Object.assign({}, x, {b: Math.min(x.b, t)})) : [{id: "todo", a: 0, b: t, o: 0}]; };
const elegido = () => vista().find((x) => x.id === U.blq) || null;
// Cuánto hay que sumarle a un pulso de la escena para llegar al de la secuencia. Los pads no se corren: tocan los acordes de cada lugar.
function corre(t, e = S(), f = U.fila) {
  if (!hay(e, f) || (FI(f) || {}).tipo === "pads") return 0; const x = vista(e, f).find((y) => t >= y.a * 6 && t < y.b * 6); if (!x) return 0;
  return mod(t + (x.o - x.a) * 6, tot(e) * 6) - t;
}
// Compases de la escena ↔ de la secuencia (los tramos viven en la secuencia).
const aSec = ([a, b]) => { const d = Math.floor(corre(a * 96) / 96), n = S().compases; return [lim(a + d, 0, n - 1), lim(b + d, 0, n - 1)]; };
function aVista(a, b) {                              // un tramo (en pasos) donde primero se oye
  if (!hay() || FI().tipo === "pads") return [a, b];
  for (const x of vista()) { const p = Math.max(a, x.o), q = Math.min(b, x.o + x.b - x.a); if (q > p) return [x.a + p - x.o, x.a + q - x.o]; }
  return null;
}

// ---- Cambiar ----
const L = (e) => tot(e), pega = (x, e) => Object.assign(x, {o: mod(x.o, L(e))});
function recortado(y, a, b, e) { return pega(Object.assign({}, y, {a, b, o: y.o + a - y.a}), e); }
// La lista sin lo que tapa [a, b).
function sin(xs, a, b, e) {
  const r = [];
  for (const y of xs) { if (y.b <= a || y.a >= b) { r.push(y); continue; } if (y.a < a) r.push(recortado(y, y.a, a, e)); if (y.b > b) r.push(Object.assign(recortado(y, b, y.b, e), {id: y.a < a ? uid() : y.id})); }
  return r;
}
function pon(e, f, xs) {
  xs = xs.filter((x) => x.b > x.a).sort((x, y) => x.a - y.a).map((x) => Object.assign({}, x, {id: x.id === "todo" ? uid() : x.id}));
  e.blo = e.blo || {};
  const entera = xs.length === 1 && !xs[0].a && xs[0].b >= tot(e) && !xs[0].o;
  if (!xs.length || (entera && !e.madre)) delete e.blo[f]; else e.blo[f] = xs;
  if (!Object.keys(e.blo).length) delete e.blo;
}
// Las otras secuencias de la misma máquina (por turnos).
const jefe = (f) => { const p = pistaDe(FI(f)); return p && (p.comparte || (D.pistas.some((x) => x.comparte === p.id) ? p.id : "")); };
const grupo = (f) => { const g = jefe(f); return g ? D.filas.filter((x) => x.id !== f && x.tipo !== "bat" && ((pistaDe(x) || {}).comparte === g || pistaDe(x).id === g)).map((x) => x.id) : []; };
const toca = (e, f) => !!sid(e, f) && suena(e, f);
function despeja(e, f, x) {                          // donde entra una, las otras de esa máquina callan
  for (const g of grupo(f)) if (toca(e, g)) { const xs = vista(e, g), ys = sin(xs, x.a, x.b, e); if (JSON.stringify(ys) === JSON.stringify(xs)) continue; if (ys.length) pon(e, g, ys); else { e.on[g] = false; di(`${FI(g).nombre} quedó sin lugar en ${e.nombre}: la apagué ahí.`); } }
}
// Un bloque nuevo o movido: recorta al que pisa. `viejo`: el id que reemplaza.
function coloca(e, f, x, viejo) { const xs = sin(vista(e, f).filter((y) => y.id !== viejo), x.a, x.b, e); pon(e, f, [...xs, pega(x, e)]); despeja(e, f, x); }
// Dos secuencias de una máquina que quieren toda la escena: la que llega toma lo libre, o se la reparten.
function reparte(e) {
  const vistos = new Set();
  for (const f of D.filas) {
    const g = f.tipo !== "bat" && jefe(f.id); if (!g || vistos.has(g)) continue; vistos.add(g);
    const todas = [f.id, ...grupo(f.id)].filter((x) => toca(e, x)).sort((x, y) => D.filas.findIndex((z) => z.id === x) - D.filas.findIndex((z) => z.id === y)), faltan = todas.filter((x) => !hay(e, x));
    if (todas.length < 2 || !faltan.length) continue;
    let libre = [{id: "z", a: 0, b: tot(e), o: 0}]; for (const x of todas) if (hay(e, x)) for (const y of vista(e, x)) libre = sin(libre, y.a, y.b, e);
    if (!libre.length) { const x = faltan[0], m = (e.compases >> 1) * 16; if (m) { pon(e, x, [{id: uid(), a: m, b: tot(e), o: 0}]); despeja(e, x, {a: m, b: tot(e)}); } continue; }
    const n = faltan.length, paso = Math.max(1, Math.floor(e.compases / n)) * 16;
    faltan.forEach((x, i) => { const a = i * paso, b = i === n - 1 ? tot(e) : a + paso, ys = libre.map((y) => ({id: uid(), a: Math.max(y.a, a), b: Math.min(y.b, b), o: 0})).filter((y) => y.b > y.a); let o = 0; for (const y of ys) { y.o = o; o += y.b - y.a; } if (ys.length) pon(e, x, ys); });
  }
}
function limpia() { for (const e of T.escenas) { for (const f of Object.keys(e.blo || {})) if (!sid(e, f)) delete e.blo[f]; if (e.blo && !Object.keys(e.blo).length) delete e.blo; reparte(e); } }

const puede = () => { const q = Q(); if (!q || FI().tipo === "looper") { di("Aquí no hay una secuencia para cortar."); return false; } return true; };
function cortar(p, e = S(), f = U.fila) {
  const x = vista(e, f).find((y) => p > y.a && p < y.b); if (!x) return di("Corta sobre un bloque, no en su borde.");
  const n = uid(); cambia(() => { const xs = vista(e, f).filter((y) => y.id !== x.id); pon(e, f, [...xs, recortado(x, x.a, p, e), Object.assign(recortado(x, p, x.b, e), {id: n})]); }, "", true); U.blq = n; todo(); di(`Cortada en ${lugar(p)}. Arrastra el trozo, tira de sus bordes o bórralo con Supr.`);
}
const lugar = (p) => `el compás ${(p >> 4) + 1}${p % 16 ? `, paso ${p % 16 + 1}` : ""}`;
function borrar(x = elegido()) {
  if (!x) return; const e = S(), f = U.fila, xs = vista().filter((y) => y.id !== x.id);
  if (!xs.length) { cambia(() => { if (e.madre) e.propias = [...new Set([...(e.propias || []), f])]; delete e.q[f]; }); U.blq = null; return di("Era el último bloque: la secuencia salió de esta escena. Deshacer la trae de vuelta."); }
  cambia(() => pon(e, f, xs), "", true); U.blq = null; todo();
}
function duplicar() {
  const x = elegido(); if (!x) return; const e = S(), n = Math.min(x.b - x.a, tot(e) - x.b); if (n < 1) return di("No cabe después: llega al final de la escena. Arrástralo con Ctrl para copiarlo en otra parte.");
  const y = {id: uid(), a: x.b, b: x.b + n, o: x.o}; cambia(() => coloca(e, U.fila, y), "", true); U.blq = y.id; todo();
}
function copiar() { const x = elegido(); if (x) { copiado = {n: x.b - x.a, o: x.o, f: U.fila}; di("Trozo copiado. Toca en la fila Bloques dónde va y pégalo con Ctrl+V."); } }
function pegar() {
  if (!copiado) return di("Primero copia un trozo (Ctrl+C)."); if (copiado.f !== U.fila) return di("Ese trozo es de otra pista."); if (!puede()) return;
  const e = S(), x = elegido(), a = donde != null ? donde : x ? x.b : 0; if (a >= tot(e)) return di("Ahí termina la escena.");
  const y = {id: uid(), a, b: Math.min(tot(e), a + copiado.n), o: copiado.o}; cambia(() => coloca(e, U.fila, y), "", true); U.blq = y.id; donde = null; todo();
}
function entera() { cambia(() => { pon(S(), U.fila, [{id: uid(), a: 0, b: tot(), o: 0}]); despeja(S(), U.fila, {a: 0, b: tot()}); }); U.blq = null; todo(); di("Suena entera otra vez."); }
const mudar = (p) => { if (p.comparte) p.comparte = ""; else for (const x of D.pistas) if (x.comparte === p.id) { x.salida = p.salida; x.canal = p.canal; } };
// Otra secuencia en la misma máquina: una pista nueva, con lo suyo, que nunca se pisa con la primera.
async function otra() {
  const p = pistaDe(), g = p.comparte || p.id, n = D.pistas.filter((x) => x.comparte === g).length + 2, base = (D.pistas.find((x) => x.id === g) || p).nombre.replace(/^Secuencia /, "");
  try { await Paneles.listo(); const r = await api("/api/estudio/instrumento", {nombre: `${base} ${n}`.slice(0, 16), salida: p.salida, canal: p.canal}); E = await api("/api/estudio"); sumar.push({id: r.id, junto: g}); cambia(() => {}); await Paneles.listo(); U.fila = r.id; U.que = "pista"; todo(); di(`Otra secuencia para ${p.salida}. Créala: toma lo que la primera deje libre, y nunca suenan a la vez.`); } catch (e) { di(e.message, true); }
}
// Al congelar, las notas ya quedan donde suenan: los bloques dejan de correrlas y las curvas se escriben corridas.
function hornea(q) {
  if (!hay()) return; const dt = (t) => corre(t), xs = vista();
  if (xs.every((x) => x.o === x.a) || FI().tipo === "pads") return;
  for (const c of [q.cu, q.cub]) for (const k in c || {}) { const v = c[k], r = []; if (!v.length) continue; for (const x of xs) for (let t = x.a * 6; t < x.b * 6; t += 12) r.push([t, Math.round(valorCurva(v, t + dt(t)))]); c[k] = r.filter((y, i) => !i || i === r.length - 1 || y[1] !== r[i - 1][1] || y[1] !== r[i + 1][1]); }
  pon(S(), U.fila, xs.map((x) => Object.assign(x, {o: x.a})));
}

// ---- Arrastrar ----
const rej = (pasoPx, ev) => (ev.shiftKey ? 1 : pasoPx > 9 ? 1 : pasoPx > 2.2 ? 4 : 16);
// Lo que queda al soltar: `que` = "a" o "b" (un borde) o "m" (entero). El borde izquierdo no mueve lo que suena: descubre o tapa.
function movido(e, x, que, d) {
  const t = tot(e); if (que === "a") { const a = lim(x.a + d, 0, x.b - 1); return {a, b: x.b, o: mod(x.o + a - x.a, t)}; }
  if (que === "b") return {a: x.a, b: lim(x.b + d, x.a + 1, t), o: x.o}; const n = lim(d, -x.a, t - x.b); return {a: x.a + n, b: x.b + n, o: x.o};
}
function gesto(ev, e, f, x, que, pasoEn, muestra, alClic) {
  const x0 = ev.clientX, p0 = pasoEn(ev); let r = null;
  G = {q: "bloque", mueve: (e2) => {
    if (!r && Math.abs(e2.clientX - x0) < 4) return; const g = rej(pasoEn.px, e2); let y = movido(e, x, que, Math.round((pasoEn(e2) - p0) / g) * g);
    // los bordes caen en la grilla aunque el bloque venga corrido unos pasos
    if (!e2.shiftKey && g > 1) { if (que === "a") y = movido(e, x, que, Math.round((x.a + pasoEn(e2) - p0) / g) * g - x.a); else if (que === "b") y = movido(e, x, que, Math.round((x.b + pasoEn(e2) - p0) / g) * g - x.b); else y = movido(e, x, que, Math.round((x.a + pasoEn(e2) - p0) / g) * g - x.a); }
    r = y; r.copia = que === "m" && (e2.ctrlKey || e2.metaKey || e2.altKey); muestra(r);
  }, fin: () => {
    guia = null; if (!r) return alClic(); if (!r.copia && r.a === x.a && r.b === x.b) return todo();
    const n = r.copia || x.id === "todo" ? uid() : x.id, y = {id: n, a: r.a, b: r.b, o: r.o}; if (U.esc !== e.id) { U.sel = null; U.b0 = 0; } U.esc = e.id; U.fila = f; U.que = "pista";
    cambia(() => coloca(e, f, y, r.copia ? null : x.id), "", true); U.blq = n; todo();
  }};
}
// En la fila Bloques de la pista abierta.
function abajo(ev, l, b) {
  if (ev.button) return; ev.preventDefault(); const w = l.getBoundingClientRect().width, pasoEn = (e2) => U.b0 * 16 + px(e2, l)[0] / w * U.vb * 16; pasoEn.px = w / (U.vb * 16);
  const g = rej(pasoEn.px, ev), p = pasoEn(ev);
  if (U.tool === "cortar") return cortar(lim(Math.round(p / g) * g, 0, tot()));
  if (b) { const x = vista().find((y) => y.id === b.dataset.z); if (!x) return; const que = ev.target.className === "i" ? "a" : ev.target.className === "d" ? "b" : "m";
    return gesto(ev, S(), U.fila, x, que, pasoEn, (r) => { sitio(b, r.a, r.b); b.classList.add("lleva"); }, () => { U.blq = U.blq === x.id ? null : x.id; donde = null; todo(); }); }
  // en vacío: arrastrar vuelve a poner lo que ahí tocaba; un toque deja puesto dónde pegar
  const a0 = lim(Math.floor(p / g) * g, 0, tot() - 1), t = el("div", {className: "bq", style: {"--k": colorDe(FI()), top: "2px"}}); let r = null;
  G = {q: "bloque", mueve: (e2) => { const q = lim(Math.round(pasoEn(e2) / g) * g, 0, tot()); if (q === a0) return; r = q > a0 ? [a0, q] : [q, Math.min(tot(), a0 + g)]; if (!t.parentNode) l.append(t); sitio(t, ...r); },
    fin: () => { if (!r) { donde = a0; U.blq = null; todo(); return di(copiado ? `Pegar en ${lugar(a0)}: Ctrl+V.` : `${lugar(a0).replace("el", "El")}: arrastra para que ahí vuelva a sonar.`); } const y = {id: uid(), a: r[0], b: r[1], o: r[0]}; cambia(() => coloca(S(), U.fila, y), "", true); U.blq = y.id; todo(); }};
}
// En la línea del tema, sobre las notas: arrastrar un bloque lo mueve; por un borde lo acorta. Un clic abre, como siempre.
function enLinea(ev, e, f, paso, w, alClic) {
  if (!sid(e, f.id) || f.tipo === "looper" || !suena(e, f.id)) return false; const i0 = inicio(e) * 16, pasoEn = (e2) => (Linea.compas(e2) * 16) - i0; pasoEn.px = w / 16;
  if (U.tool === "cortar") { const g = rej(pasoEn.px, ev); U.esc = e.id; U.fila = f.id; U.que = "pista"; cortar(lim(Math.round(paso / g) * g, 0, tot(e)), e, f.id); return true; }
  if (ev.pointerType === "touch") return false; const x = vista(e, f.id).find((y) => paso >= y.a && paso < y.b); if (!x) return false;
  const z = Math.min(7, (x.b - x.a) * pasoEn.px / 4) / pasoEn.px, que = paso - x.a < z ? "a" : x.b - paso < z ? "b" : "m";
  gesto(ev, e, f.id, x, que, pasoEn, (r) => { guia = {e: e.id, f: f.id, a: i0 + r.a, b: i0 + r.b}; pinta(); }, alClic); return true;
}

// ---- Dibujar ----
function sitio(n, a, b) { const a0 = U.b0 * 16, m = U.vb * 16, l = (a - a0) / m * 100, w = (b - a) / m * 100; n.style.left = l + "%"; n.style.width = `calc(${w}% - 2px)`; const s = n.querySelector("span"); if (s) s.style.marginLeft = l < 0 ? `${-l / w * 100}%` : ""; }
function ubica() { for (const n of document.querySelectorAll("[data-z]")) { const x = vista().find((y) => y.id === n.dataset.z); if (x) sitio(n, x.a, x.b); } const m = $("blo-aqui"); if (m) { m.hidden = donde == null; if (donde != null) m.style.left = (donde - U.b0 * 16) / (U.vb * 16) * 100 + "%"; } }
function fila() {
  const f = FI(), xs = vista(), sel = elegido(), uno = xs.length === 1 && !hay(), otras = grupo(f.id), k = colorDe(f);
  const nom = (x, i) => `${uno ? "Entera: arrastra sus bordes, o córtala con ✂" : `${i + 1}`}${!uno && f.tipo !== "pads" && x.o !== x.a ? (x.o ? ` · desde el ${x.o % 16 ? `${(x.o >> 4) + 1}.${x.o % 16 + 1}` : (x.o >> 4) + 1}` : " · desde el comienzo") : ""}`;
  const ajenos = otras.flatMap((g) => (toca(S(), g) ? vista(S(), g).map((x) => el("i", {className: "aj", data: {a: x.a, b: x.b}, title: `Aquí toca ${FI(g).nombre}`, style: {left: (x.a - U.b0 * 16) / (U.vb * 16) * 100 + "%", width: (x.b - x.a) / (U.vb * 16) * 100 + "%"}})) : []));
  return el("div", {className: "pi fr"}, [el("div", {className: "c blo"}, [movil() ? "" : el("b", {textContent: "Bloques"}),
    bt("✂", () => { U.tool = U.tool === "cortar" ? "nota" : "cortar"; todo(); }, {className: "mini", sel: U.tool === "cortar", id: "blo-corta", title: "Cortar: toca donde quieras partir la secuencia (Ctrl+E corta en la mitad del bloque elegido)", ariaLabel: "Cortar"}),
    bt("⧉", duplicar, {className: "mini", disabled: !sel, id: "blo-dup", title: "Repite el bloque elegido justo después (Ctrl+D)", ariaLabel: "Duplicar bloque"}),
    bt("⌫", () => borrar(), {className: "mini", disabled: !sel, id: "blo-bor", title: "Borra el bloque elegido (Supr)", ariaLabel: "Borrar bloque"}),
    bt("⟷", entera, {className: "mini", disabled: uno, id: "blo-ent", title: "Suena entera en toda la escena, sin cortes", ariaLabel: "Que suene entera"}),
    f.tipo === "sec" && !movil() ? bt("+2.ª", otra, {className: "mini", id: "blo-otra", title: `Otra secuencia en la misma máquina (${pistaDe(f).salida}), con su propio sonido. Tocan por turnos: nunca se pisan`, ariaLabel: "Otra secuencia en esta máquina"}) : ""]),
    el("div", {className: "ln", data: {l: "blo"}, style: {height: "26px"}}, [...ajenos, ...xs.map((x, i) => el("button", {type: "button", className: `bq${x.id === U.blq ? " sel" : ""}`, data: {z: x.id}, id: "z-" + x.id, style: {"--k": k, top: "2px"}, title: `${lugar(x.a).replace("el", "Del")} · ${nl(x.b - x.a)}. Arrastra para moverlo (Ctrl: copia), o de un borde para acortarlo. Shift: de a un paso`}, [el("i", {className: "i"}), el("span", {textContent: nom(x, i)}), el("i", {className: "d"})])), el("i", {id: "blo-aqui", hidden: true})])]);
}
// En las notas: lo que no suena queda en sombra.
function sombra(g, X, h, e, f) {
  const xs = hay(e, f) ? vista(e, f) : null; if (!xs) return; let a = 0; g.fillStyle = GRIS;
  for (const x of [...xs, {a: tot(e), b: tot(e)}]) { if (x.a > a) g.fillRect(X(a * 6), 0, X(x.a * 6) - X(a * 6), h); a = x.b; }
  g.fillStyle = colorDe(FI(f)); for (const x of xs) { g.fillRect(X(x.a * 6), 0, x.id === U.blq && f === U.fila && e === S() ? 2.5 : 1, h); g.fillRect(X(x.b * 6) - 1, 0, 1, h); }
}
const huella = () => T.escenas.map((e) => D.filas.map((f) => JSON.stringify(propios(e, f.id) || 0)).join()).join("|") + U.blq;
function tecla(ev, k) {                              // Ctrl+E, D, C y V, con la pista abierta
  if (U.que !== "pista" || !Q()) return false;
  if (k === "e") { const x = elegido() || (vista().length === 1 && vista()[0]); if (x) cortar(x.a + Math.max(1, (x.b - x.a) >= 32 ? Math.round((x.b - x.a) / 32) * 16 : (x.b - x.a) >> 1)); else di("Elige un bloque, o usa ✂ y toca dónde cortar."); }
  else if (k === "d" && elegido()) duplicar(); else if (k === "c" && elegido()) copiar(); else if (k === "v" && copiado) pegar(); else return false;
  ev.preventDefault(); return true;
}
return {propios, hay, vista, corre, aSec, aVista, pon, limpia, cortar, borrar, duplicar, copiar, pegar, entera, otra, mudar, hornea, abajo, enLinea, ubica, fila, sombra, huella, tecla, elegido, grupo, jefe, guia: () => guia};
})();
