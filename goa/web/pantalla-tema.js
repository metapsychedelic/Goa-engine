// Una pantalla · la línea de tiempo del tema: a escala, con regla, loop libre (también entre dos escenas), escenas, cambios y pistas.
"use strict";
const Linea = (() => {
const REGLA = 38, FILA = 20, SEP = "#443e63";
// En la vista grande las pistas se reparten todo el alto.
let capasN = 1;
const alto = () => (U.grande ? lim(Math.floor(($("tema").clientHeight - REGLA - 42 - 22 - (2 + capasN) * FILA - 16) / Math.max(1, D.filas.length)), 24, 120) : 17);
const cont = () => $("tira"), ancho = () => cont().clientWidth || 600;
const ajuste = () => Math.max(1.2, (ancho() - 24) / total()), pb = () => (U.pb ? Math.max(U.pb, ajuste()) : ajuste());
const compasEn = (ev) => (ev.clientX - cont().getBoundingClientRect().left + cont().scrollLeft) / pb();

// El loop del tema se cuelga de sus escenas: si alargas o mueves otra, sigue donde lo pusiste.
function anclar(a, b) { const p = donde(a), q = donde(b - .001); return p && q ? {ea: p.id, a: Math.round(p.t / 96), eb: q.id, b: Math.round(q.t / 96)} : null; }
function rango() {
  const l = U.lt; if (!l) return null; const p = T.escenas.find((e) => e.id === l.ea), q = T.escenas.find((e) => e.id === l.eb); if (!p || !q) return null;
  const a = inicio(p) + Math.min(l.a, p.compases - 1), b = inicio(q) + Math.min(l.b, q.compases); return b > a ? [a, b] : null;
}
function pon(a, b) { U.lt = anclar(a, b); U.modo = "tema"; U.loop = true; U.cambio = false; U.rec = null; }
// Un borde de escena atrae al loop si pasa cerca (Shift lo suelta).
function iman(c, libre) { if (!libre) { let x = 0; for (const e of [...T.escenas, null]) { if (Math.abs(x - c) * pb() < 7) return x; if (e) x += e.compases; } } return lim(Math.round(c), 0, total()); }
function dice(l) { if (!l) return "Loop"; const p = donde(l[0]), q = donde(l[1] - .001), n = (x) => T.escenas.find((e) => e.id === x.id).nombre; return `Loop ${l[0] + 1} a ${l[1]} · ${l[1] - l[0]} c${p && q && p.id !== q.id ? ` · ${n(p)} → ${n(q)}` : ""}`; }

// Ir a un punto: suena desde ahí si está tocando, y desde ahí parte ▶ si no.
function ir(c) {
  U.modo = "tema"; U.cambio = false; U.rec = null; U.desde = c; const l = rangoLoop(); let m = `Desde el compás ${c + 1}.`; if (l && (c < l[0] || c >= l[1])) { U.loop = false; m += " Apagué el loop, que estaba en otra parte."; }
  if (web) web.salta(c); else if (maq() && U.tocando) api("/api/obra/ir", {loop: rangoLoop(), saltar: c}).then((e) => { est = e; }).catch((e) => di(e.message, true)); di(m); todo();
}

function arma() {
  const s = S(), w = pb(), esc = [], cam_ = []; let x = 0; const L = total() * w;
  T.escenas.forEach((e, k) => {
    const W = e.compases * w, vac = !D.filas.some((f) => sid(e, f.id)), m = e.madre && T.escenas.find((y) => y.id === e.madre), t = `${e.nombre} · ${e.compases} compases · energía ${Math.round(e.energia * 100)}${m ? ` · sigue a ${m.nombre}` : ""}`;
    esc.push(el("div", {className: `es${e === s ? " ab" : ""}${vac ? " vacia" : ""}`, data: {i: k}, style: {left: x + "px", width: W - 1 + "px"}}, [
      el("button", {type: "button", id: "e-" + e.id, ariaLabel: "Abrir " + e.nombre, title: t + ". Arrastra para moverla; Shift y clic: loop desde la abierta hasta aquí", onclick: (ev) => { if (ev.shiftKey) return hasta(e); abre(e.id); }}, [el("b", {textContent: e.nombre}), el("span", {textContent: `${e.compases} c${m ? ` · de ${m.nombre}` : ""}${e.ver ? ` · versión ${e.ver.act}` : ""}`})]),
      el("i", {className: "en", style: {width: e.energia * 100 + "%"}}), el("i", {className: "asa", title: "Arrastra para alargar (Shift: de a un compás)", data: {i: k}})]));
    x += W;
    if (k < T.escenas.length - 1) {
      const l = alFinal(e), p = l.find((y) => y.k === "tr") || l[0], sig = T.escenas[k + 1];
            cam_.push(el("button", {type: "button", className: `tr${p ? "" : " dir"}`, id: "t-" + e.id, style: {left: x + "px"}, ariaPressed: String(U.que === "cambio" && e === s), title: `Cambio de ${e.nombre} a ${sig.nombre}: ${p ? nomB(p) : "directo"}`, ariaLabel: `Cambio de ${e.nombre} a ${sig.nombre}`, onclick: () => abre(e.id, "cambio"), textContent: p ? (l.length > 1 ? "⤳" + l.length : "⤳") : "→"}));
    }
  });
  const bl = bloques(w), franja = (k, n, hs) => el("div", {className: "lb", data: {l: k}, style: {height: n * FILA + "px"}, title: AYUDA[k]}, hs), capas = Math.max(1, ...bl.cam.map((x) => x.f + 1));
  capasN = capas; const ALTO = alto(), pistas = U.plega ? 0 : D.filas.length * ALTO, c1 = $("lt-regla") || el("canvas", {id: "lt-regla", height: REGLA, ariaLabel: "Regla del tema: clic en los números para ir ahí; arrastra en la barra para poner el loop"}), c2 = $("lt-pistas") || el("canvas", {id: "lt-pistas", ariaLabel: "Las pistas en todo el tema: clic para abrir esa pista en esa escena"});
  c2.style.height = pistas + "px"; c2.style.display = pistas ? "" : "none";
  const lar = el("div", {id: "lt-largo", style: {width: L + "px"}}, [c1, el("div", {className: "le"}, esc), el("div", {className: "lc"}, cam_), franja("arm", 1, bl.arm.map((x) => x.el)), franja("ton", 1, bl.ton.map((x) => x.el)), franja("cam", capas, bl.cam.map((x) => x.el)), c2]);
  cont().replaceChildren(lar); viejo = corrido = null;
  $("lt-cab").replaceChildren(
    el("div", {className: "z"}, [bt("−", () => zoom(.6), {ariaLabel: "Alejar el tema", id: "lt-", disabled: !U.pb}), bt("+", () => zoom(1.7), {ariaLabel: "Acercar el tema", id: "lt+"}), bt("Todo", () => { U.pb = 0; arma(); pinta(); }, {id: "lt-todo", disabled: !U.pb, title: "Ver el tema entero"}), bt(U.grande ? "✕ Cerrar" : "⛶", grande, {id: "lt-gr", sel: !!U.grande, title: "Línea de tiempo en grande (F)", ariaLabel: "Línea de tiempo en grande"}), el("span", {id: "lt-l", className: "mut"})]),
    el("div", {className: "e"}, [el("b", {textContent: "Escenas"}), bt("+ Escena", () => escenaNueva(), {id: "mas"})]),
    el("div", {className: "k"}, [el("span", {textContent: "Entre escenas"}), bt(U.plega ? "▸ Pistas" : "▾ Pistas", () => { U.plega = !U.plega; localStorage.setItem("yantra-plega", U.plega ? "1" : ""); todo(); }, {id: "lt-plega", ariaExpanded: String(!U.plega)})]),
    cab("Armonía", Paneles.textoArm(T.arm), 1, mas("+", "arm", `Bloque de armonía en ${s.nombre}`)), cab("Tónica", D.tema.tonica, 1, mas("+", "ton", `Recorrido de tónica en ${s.nombre}`)),
    cab("Cam.", "", capas, mas("Trans.", "tr", `Transición al final de ${s.nombre} (T): fill, hueco, crash, FX, filtro…`), mas("Mezcla", "mz", `Las 20 herramientas de Mezcla, en ${s.nombre}`), mas("MF", "mf", `Un rise o FX de la MicroFreak en ${s.nombre}`), mas("Voces", "vo", `Qué hace cada pista en un tramo de ${s.nombre}`)),
    ...(U.plega ? [] : D.filas.map((f) => el("button", {type: "button", className: "t", ariaPressed: String(f.id === U.fila), style: {borderLeftColor: colorDe(f), height: ALTO + "px"}, textContent: f.nombre, onclick: () => { U.fila = f.id; U.que = "pista"; todo(); }}))));
}
const AYUDA = {arm: "Arrastra para poner otra armonía aquí", ton: "Arrastra para mover la tónica aquí", cam: "Arrastra para poner un bloque: una transición si termina donde cambia la escena; si no, Mezcla"};
const mas = (t, k, ti) => bt(t, () => nuevoB(k), {title: ti, ariaLabel: ti, id: "mas-" + k});
const cab = (n, d, alto, ...b) => el("div", {className: "b", style: {height: alto * FILA + "px"}}, [el("span", {textContent: n}), d ? el("em", {textContent: d, title: `Donde no hay bloque: ${d}`}) : "", ...b]);
const capa = (k) => (k === "arm" || k === "ton" ? k : "cam");
// Los bloques de todas las escenas, en su lugar del tema; los que se enciman bajan una fila.
function bloques(w) {
  const r = {arm: [], ton: [], cam: []}, libre = []; let ini = 0;
  for (const e of T.escenas) {
    for (const x of (e.bl || []).slice().sort((a, b) => a.a - b.a)) {
      const c = capa(x.k), a = (ini + x.a / 16) * w, W = Math.max(12, (x.b - x.a + Paneles.masDe(x)) / 16 * w - 1); let f = 0; if (c === "cam") { while (libre[f] > a + 1) f++; libre[f] = a + W; }
      r[c].push({f, el: el("button", {type: "button", id: "b-" + x.id, className: `bq${U.que === "bloque" && U.bl === x.id ? " sel" : ""}${x.on === false ? " off" : ""}`, data: {b: x.id, e: e.id}, style: {"--k": COL[x.k], left: a + "px", width: W + "px", top: f * FILA + 1 + "px"}, title: `${nomB(x)} · ${nl(x.b - x.a)} en ${e.nombre}`, onclick: (ev) => { if (!ev.detail) { U.bl = x.id; abre(e.id, "bloque"); } }}, [el("i", {className: "i"}), el("span", {textContent: nomB(x)}), el("i", {className: "d"})])});
    }
    ini += e.compases;
  }
  return r;
}
// Reparte un tramo del tema (en pasos) entre las escenas que toca: [[escena, desde, hasta]].
function reparte(a, b) { const r = []; let i = 0; for (const e of T.escenas) { const n = e.compases * 16, x = Math.max(a, i), y = Math.min(b, i + n); if (y > x) r.push([e, x - i, y - i]); i += n; } return r; }
function bloqueAbajo(ev, l, b) {
  ev.preventDefault(); const k = l.dataset.l, w = pb() / 16, tot = total() * 16, fijo = k !== "cam", rej = () => (fijo ? 16 : [1, 2, 4, 8, 16, 64].find((n) => n >= U.rej && n * w >= 4) || 64), en = (e2) => { const g = e2.shiftKey && !fijo ? 1 : rej(); return lim(Math.round(compasEn(e2) * 16 / g) * g, 0, tot); };
  if (!b) {
    const g = rej(), a0 = lim(Math.floor(compasEn(ev) * 16 / g) * g, 0, tot - g), t = el("div", {className: "bq", style: {"--k": COL[fijo ? k : "tr"], top: "1px"}}); let r = null;
    G = {q: "bloque", mueve: (e2) => { const p = en(e2); if (p === a0) return; r = p > a0 ? [a0, p] : [p, a0 + g]; if (!t.parentNode) l.append(t); t.style.left = r[0] * w + "px"; t.style.width = (r[1] - r[0]) * w + "px"; }, fin: () => {
      if (!r) return todo(); const ps = reparte(...r).slice(0, fijo ? 99 : 1), [e0, x0, y0] = ps[0], tipo = fijo ? k : y0 === e0.compases * 16 ? "tr" : "mz";
      let uno = null, llevo = 0; cambia(() => ps.forEach(([e, x, y], i) => { const n = i && fijo ? sigueEn(Object.assign(cl(uno), {id: uid().slice(0, 12), a: x, b: y}), llevo) : Paneles.bloqueNuevo(tipo, x, y, e); if (!i) { uno = n; U.bl = n.id; } llevo += y - x; poneB(e, n); if (tipo === "arm") Paneles.sueltaTon(e, n); }), "", true); abre(e0.id, "bloque");
    }}; return;
  }
  const e = T.escenas.find((x) => x.id === b.dataset.e), x = e && e.bl.find((y) => y.id === b.dataset.b); if (!x) return; const i0 = inicio(e) * 16, o = [i0 + x.a, i0 + x.b + Paneles.masDe(x)], p0 = compasEn(ev) * 16, que = ev.target.className === "i" ? "a" : ev.target.className === "d" ? "b" : "m", x0 = ev.clientX; let r = null;
  G = {q: "bloque", mueve: (e2) => {
    if (!r && Math.abs(e2.clientX - x0) < 4) return; const g = e2.shiftKey && !fijo ? 1 : rej();
    if (que === "a") r = [Math.min(en(e2), o[1] - Math.min(g, o[1] - o[0])), o[1]]; else if (que === "b") r = [o[0], Math.max(en(e2), o[0] + Math.min(g, o[1] - o[0]))];
    else { const n = o[1] - o[0], d = Math.round((compasEn(e2) * 16 - p0) / g) * g; let a = lim(o[0] + d, 0, tot - n); for (const f of bordes()) if (Math.abs(a + n - f) * w < 7) a = f - n; r = [Math.max(0, a), Math.max(0, a) + n]; }
    b.style.left = r[0] * w + "px"; b.style.width = Math.max(12, (r[1] - r[0]) * w - 1) + "px"; b.classList.add("lleva");
  }, fin: () => {
    if (!r) { U.bl = x.id; return abre(e.id, "bloque"); }
    if (r[0] === o[0] && r[1] === o[1]) return todo();
    // Armonía y tónica pueden seguir en la escena de al lado; un cambio vive entero en la escena donde termina.
    let ps = reparte(...r), mas_ = 0; const C2 = ps.length > 1 && Paneles.cruza(x);
    if (C2) {      // cruza el cambio de escena: vive en la de antes y guarda cuánto sigue en la otra
      const me = (r[0] + r[1]) / 2, cor = bordes().filter((f) => f > r[0] && f < r[1]).reduce((p, f) => (Math.abs(f - me) < Math.abs(p - me) ? f : p)), f = T.escenas[bordes().indexOf(cor)], i = inicio(f) * 16;
      mas_ = Math.min(r[1] - cor, T.escenas[idx(f) + 1].compases * 16 - 16); ps = [[f, Math.max(0, r[0] - i), f.compases * 16]];
    } else if (!fijo) { const [f] = ps[que === "a" ? ps.findIndex((y) => y[0] === e) : que === "b" ? ps.findIndex((y) => y[0] === e) : ps.length - 1], i = inicio(f) * 16, n = Math.min(r[1] - r[0], f.compases * 16), fin = que === "m" ? Math.min(r[1] - i, f.compases * 16) : Math.min(r[1] - i, f.compases * 16), a = que === "m" ? Math.max(0, fin - n) : Math.max(0, r[0] - i); ps = [[f, a, fin]]; }
    const k0 = Math.max(0, ps.findIndex((y) => y[0] === e));
    cambia(() => { const y = e.bl.find((z) => z.id === x.id); e.bl = e.bl.filter((z) => z !== y); let llevo = 0; ps.forEach(([f, a, c], i) => { const n = sigueEn(Object.assign(cl(y), {a, b: c}), llevo); if (n.k === "mz") { delete n.d.mas; if (mas_ > 0) n.d.mas = mas_; if (n.a) delete n.d.viene; } llevo += c - a; if (i !== k0) n.id = uid().slice(0, 12); poneB(f, n); }); U.bl = y.id; }); abre(ps[k0][0].id, "bloque");
  }};
}
const bordes = () => { let i = 0; return T.escenas.map((e) => (i += e.compases * 16)); };
function grande() { U.grande = !U.grande; todo(); }
function hasta(e) { const a = inicio(), b = inicio(e), i = Math.min(a, b), f = Math.max(a + S().compases, b + e.compases); pon(i, f); ponLoop(true); di(dice([i, f])); todo(); }
function zoom(k, en) {
  const c = cont(), r = c.getBoundingClientRect(), x = en == null ? r.width / 2 : en - r.left, b = (c.scrollLeft + x) / pb(); U.pb = lim(pb() * k, ajuste(), 320); if (U.pb <= ajuste() * 1.01) U.pb = 0;
  arma(); c.scrollLeft = b * pb() - x; pinta();
}

// ---- Dibujo: lo que se ve; las notas quedan en una copia que solo se rehace si cambian ----
let viejo = null, corrido = null; const copia = document.createElement("canvas");
function pinta_() {
  const c1 = $("lt-regla"), c2 = $("lt-pistas"); if (!c1) return; const vw = ancho(), sc = cont().scrollLeft, w = pb(), X = (b) => b * w - sc, tot = total();
  c1.style.width = c2.style.width = Math.min(vw, Math.max(vw, 1)) + "px";
  const [g, W, H] = CV(c1); g.font = '12px "IBM Plex Sans",sans-serif'; const cada = [1, 2, 4, 8, 16, 32, 64].find((n) => n * w >= 38) || 64, l = rangoLoop(), l2 = l || rango();
  const seg = 240 / D.tema.bpm;
  if (sc !== corrido) { corrido = sc; for (const c of document.querySelectorAll(".es, .lb .bq")) { const l = sc - parseFloat(c.style.left), e = c.querySelector(".es button, span"); (c.classList.contains("es") ? c.firstChild : e).style.paddingLeft = l > 0 ? l + 7 + "px" : ""; } }   // el nombre sigue a la vista
  for (let b = Math.floor(sc / w / cada) * cada; b <= tot && X(b) < W; b += cada) { g.fillStyle = SEP; g.fillRect(X(b), 4, 1, 17); if (b < tot && X(b) + 24 < X(tot)) { g.fillStyle = "#aea8c8"; g.fillText(b + 1, X(b) + 4, 15); if (cada * w > 92) { const t = Math.round(b * seg); g.fillStyle = "#6f6894"; g.fillText(`${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`, X(b) + 32, 15); } } }
  g.fillStyle = "#1a1730"; g.fillRect(X(0), 22, tot * w, 14);
  if (l2) { const x = X(l2[0]), n = (l2[1] - l2[0]) * w; g.fillStyle = l ? "#b9a6ff" : "#544d78"; g.beginPath(); g.roundRect(x, 23, Math.max(5, n - 1), 12, 4); g.fill(); if (n > 22) { g.fillStyle = "#14111f"; g.fillRect(x + 4, 26, 2, 6); g.fillRect(x + n - 7, 26, 2, 6); } if (n > 90) { g.fillStyle = "#14111f"; g.fillText(`${l2[1] - l2[0]} compases`, x + 11, 33); } }
  else { g.fillStyle = "#8a84a8"; g.fillText("Arrastra aquí para repetir cualquier parte", Math.max(8, X(0) + 8), 33); }
  const o = $("lt-l"), tx = dice(l); if (o.textContent !== tx) o.textContent = o.title = tx;
  if (U.desde != null && !pos) { g.fillStyle = "#f2b866"; g.beginPath(); g.moveTo(X(U.desde) - 5, 2); g.lineTo(X(U.desde) + 6, 2); g.lineTo(X(U.desde) + .5, 11); g.fill(); }
  const p = pos && T.escenas.find((e) => e.id === pos.id), cur = p ? inicio(p) + pos.t / 96 : null; if (cur != null) { g.fillStyle = "#fff"; g.fillRect(X(cur), 0, 2, H); }
  if (U.plega || c2.clientHeight < 2 || W < 2) return;
  const [q, W2, H2] = CV(c2), clave = [Trozos.huella(), sc, w, W2, H2, U.esc, U.fila, devicePixelRatio, ...T.escenas.map((e) => e.id + e.compases + D.filas.map((f) => suena(e, f.id) ? 1 : 0).join(""))].join(), refs = T.escenas.flatMap((e) => D.filas.map((f) => V[`${e.id}|${f.id}`]));
  if (!viejo || viejo.clave !== clave || refs.some((v, i) => v !== viejo.refs[i])) { dibujaNotas(X, w, W2, H2); viejo = {clave, refs}; }
  q.drawImage(copia, 0, 0, W2, H2); if (l) { q.fillStyle = "#b9a6ff14"; q.fillRect(X(l[0]), 0, (l[1] - l[0]) * w, H2); q.fillStyle = "#b9a6ff88"; q.fillRect(X(l[0]), 0, 1, H2); q.fillRect(X(l[1]) - 1, 0, 1, H2); }
  const gu = Trozos.guia(); if (gu) { const i = D.filas.findIndex((f) => f.id === gu.f), a = alto(); q.fillStyle = "#b9a6ff55"; q.strokeStyle = "#fff"; q.lineWidth = 1.5; q.beginPath(); q.roundRect(X(gu.a / 16), i * a + 1, Math.max(3, (gu.b - gu.a) / 16 * w), a - 3, 3); q.fill(); q.stroke(); }
  if (cur != null) { q.fillStyle = "#ffffffcc"; q.fillRect(X(cur), 0, 1.5, H2); }
}
function dibujaNotas(X, w, W, H) {
  const ALTO = alto();
  const r = devicePixelRatio || 1; copia.width = W * r; copia.height = H * r; const g = copia.getContext("2d"); g.scale(r, r); let a = 0;
  for (const e of T.escenas) {
    const x = X(a), n = e.compases * w; a += e.compases; if (x + n < 0 || x > W) continue;
    D.filas.forEach((f, i) => {
      const y = i * ALTO, q = Q(e, f.id), on = q && suena(e, f.id), aq = e.id === U.esc && f.id === U.fila; g.globalAlpha = 1; g.fillStyle = "#12101f"; g.fillRect(x, y, n - 1, ALTO - 1);
      if (w > 26) for (let b = 1; b < e.compases; b++) { g.fillStyle = b % 4 ? "#1f1b34" : "#2f2a48"; g.fillRect(x + b * w, y, 1, ALTO - 1); }
      if (q) { g.fillStyle = colorDe(f); g.globalAlpha = on ? .2 : .07; for (const z of f.tipo === "looper" ? [{a: 0, b: e.compases * 16}] : Trozos.vista(e, f.id)) { g.beginPath(); g.roundRect(x + z.a / 16 * w, y + .5, Math.max(1, (z.b - z.a) / 16 * w - 1), ALTO - 2, 3); g.fill(); if (aq && z.id === U.blq) { g.globalAlpha = 1; g.strokeStyle = colorDe(f); g.lineWidth = 2; g.stroke(); g.globalAlpha = on ? .2 : .07; } } g.globalAlpha = 1; if (f.tipo === "looper") { if (n > 40) { g.fillStyle = "#ece8f8"; g.font = "11px sans-serif"; g.fillText(`Slot ${q.r.slot}`, x + 5, y + 12); } } else { g.save(); g.beginPath(); g.rect(x, y, n - 1, ALTO); g.clip(); g.translate(x, 0); if (on) mini(g, n, ALTO - 3, e, f, y + 1, ALTO > 40 ? 3 : ALTO > 22 ? 2.2 : 1.6); g.restore(); } }
      if (aq) { g.globalAlpha = 1; g.strokeStyle = "#fff"; g.lineWidth = 1; g.strokeRect(x + .5, y + .5, n - 2, ALTO - 2); }
    });
  }
  g.globalAlpha = 1;
}
// Tocando con el tema acercado, la vista pasa de página con el cabezal.
let mio = 0, ultC = null;
function sigue() { if (!pos || !U.pb || G || performance.now() - mio < 4000) return; const p = T.escenas.find((e) => e.id === pos.id); if (!p) return; const x = (inicio(p) + pos.t / 96) * pb(), c = cont(); if (x < c.scrollLeft || x > c.scrollLeft + ancho() - 4) c.scrollLeft = x - 30; }

// ---- Gestos ----
function cursorDe(ev) {      // sobre un borde de bloque, la flecha de acortar
  const c = compasEn(ev), p = donde(c), f = D.filas[Math.floor((ev.clientY - ev.target.getBoundingClientRect().top) / alto())], e = p && T.escenas.find((x) => x.id === p.id); if (!e || !f || !sid(e, f.id) || f.tipo === "looper") return "pointer"; if (U.tool === "cortar") return "col-resize";
  const s = p.t / 6, x = Trozos.vista(e, f.id).find((y) => s >= y.a && s < y.b), w = pb() / 16; if (!x) return "pointer"; const z = Math.min(7, (x.b - x.a) * w / 4) / w; return s - x.a < z || x.b - s < z ? "ew-resize" : "grab";
}
cont().addEventListener("scroll", () => { if (T) pinta_(); });
cont().addEventListener("wheel", (ev) => { if (!T) return; if (ev.ctrlKey || ev.metaKey) { ev.preventDefault(); zoom(ev.deltaY > 0 ? 1 / 1.35 : 1.35, ev.clientX); } else { mio = performance.now(); if (U.pb && !ev.deltaX) { ev.preventDefault(); cont().scrollLeft += ev.deltaY; } } }, {passive: false});
cont().addEventListener("pointerdown", (ev) => {
  if (ev.button || !T) return; const id = ev.target.id;
  if (id === "lt-pistas") { const c = compasEn(ev), p = donde(c), f = D.filas[Math.floor((ev.clientY - ev.target.getBoundingClientRect().top) / alto())]; if (p && f) { const abrir = () => { U.fila = f.id; const dos = ultC && ultC[0] === p.id + f.id && performance.now() - ultC[1] < 400; ultC = [p.id + f.id, performance.now()]; if (dos && U.grande) U.grande = false; abre(p.id, "pista"); }; const e = T.escenas.find((x) => x.id === p.id); if (!Trozos.enLinea(ev, e, f, p.t / 6, pb(), abrir)) abrir(); } return; }
  if (id === "lt-regla") {
    const y = ev.clientY - ev.target.getBoundingClientRect().top, k0 = compasEn(ev); if (k0 < 0 || k0 > total()) return; ev.preventDefault();
    if (y < 21) return ir(Math.floor(k0));
    const l = rangoLoop() || rango(), z = 8 / pb(), que = l && Math.abs(k0 - l[0]) < z && k0 < (l[0] + l[1]) / 2 ? "a" : l && Math.abs(k0 - l[1]) < z ? "b" : l && k0 > l[0] && k0 < l[1] && !(l[0] === 0 && l[1] === total()) ? "m" : "n", x0 = ev.clientX; let va = false;
    G = {q: "loopT", mueve: (e2) => {
      if (!va && Math.abs(e2.clientX - x0) < 4) return; va = true; const k = lim(compasEn(e2), 0, total()), lb = e2.shiftKey;
      if (que === "a") pon(Math.min(iman(k, lb), l[1] - 1), l[1]); else if (que === "b") pon(l[0], Math.max(iman(k, lb), l[0] + 1));
      else if (que === "m") { const n = l[1] - l[0], a = lim(iman(l[0] + k - k0, lb), 0, total() - n); pon(a, a + n); }
      else { const a = iman(Math.min(k, k0), lb), b = iman(Math.max(k, k0), lb); pon(Math.min(a, total() - 1), Math.max(b, a + 1)); }
      pinta();
    }, fin: () => { if (!va) { if (l) { U.loop = !rangoLoop(); if (U.loop && rango()) U.modo = "tema"; } } ponLoop(); todo(); }};
    return;
  }
  const l = ev.target.closest(".lb"); if (l) return bloqueAbajo(ev, l, ev.target.closest(".bq"));
  const c = ev.target.closest(".es"); if (!c) return; const i = +c.dataset.i, e = T.escenas[i], x0 = ev.clientX;
  if (ev.target.classList.contains("asa")) {
    ev.preventDefault(); let n = e.compases; const w = pb(), sig = [...document.querySelectorAll(".es")].slice(i + 1).map((y) => [y, parseFloat(y.style.left)]);
    G = {q: "alarga", mueve: (e2) => { const p = e2.shiftKey ? 1 : 4; n = lim(Math.round((e.compases + (e2.clientX - x0) / w) / p) * p || 1, 1, 256); c.style.width = n * w - 1 + "px"; for (const [y, l] of sig) y.style.left = l + (n - e.compases) * w + "px"; c.querySelector("span").textContent = `${n} compases`; }, fin: () => { if (n !== e.compases) cambia(() => largoEscena(e, n)); else todo(); }}; return;
  }
  if (ev.pointerType === "touch") return; G = {q: "escena", c, i, x0, mueve: (e2) => { if (Math.abs(e2.clientX - x0) > 8) { G.va = true; c.classList.add("lleva"); c.style.transform = `translateX(${e2.clientX - x0}px)`; G.x = e2.clientX; } }};
});
cont().addEventListener("pointermove", (ev) => { if (ev.target.id === "lt-pistas" && !G) ev.target.style.cursor = cursorDe(ev); if (ev.target.id !== "lt-regla" || G) return; const y = ev.clientY - ev.target.getBoundingClientRect().top, l = rangoLoop() || rango(), k = compasEn(ev), z = 8 / pb(); ev.target.style.cursor = y < 21 ? "pointer" : l && (Math.abs(k - l[0]) < z || Math.abs(k - l[1]) < z) ? "ew-resize" : l && k > l[0] && k < l[1] ? "grab" : "crosshair"; });
return {arma, pinta: () => { sigue(); pinta_(); }, rango, pon, ir, zoom, pb, grande, desde: (e) => inicio(e), compas: compasEn};
})();
