// Una pantalla · la línea de tiempo del tema: a escala, con regla, loop libre (también entre dos escenas), escenas, cambios y pistas.
"use strict";
const Linea = (() => {
const ALTO = 17, REGLA = 38, SEP = "#443e63";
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
      const l = alFinal(e), p = l.find((y) => y.k === "tr") || l[0], sig = T.escenas[k + 1], a = p ? Math.max(0, x - (e.compases * 16 - p.a) / 16 * w) : x;
      if (p) cam_.push(el("i", {className: "tb", style: {left: a + "px", width: Math.max(3, x - a) + "px", background: COL[p.k]}}));
      const cabe = Math.min(W, sig.compases * w) - 6, corto = cabe < 74;
      cam_.push(el("button", {type: "button", className: `tr${p ? "" : " dir"}`, id: "t-" + e.id, style: {left: x + "px", maxWidth: corto ? "26px" : Math.min(150, cabe) + "px"}, ariaPressed: String(U.que === "cambio" && e === s), title: `Cambio de ${e.nombre} a ${sig.nombre}: ${p ? nomB(p) : "directo"}`, ariaLabel: `Cambio de ${e.nombre} a ${sig.nombre}`, onclick: () => abre(e.id, "cambio"), textContent: `${p ? (l.length > 1 ? "⤳" + l.length : "⤳") : "→"}${corto || !p ? "" : " " + nomB(p)}`}));
    }
  });
  const pistas = U.plega ? 0 : D.filas.length * ALTO, c1 = $("lt-regla") || el("canvas", {id: "lt-regla", height: REGLA, ariaLabel: "Regla del tema: clic en los números para ir ahí; arrastra en la barra para poner el loop"}), c2 = $("lt-pistas") || el("canvas", {id: "lt-pistas", ariaLabel: "Las pistas en todo el tema: clic para abrir esa pista en esa escena"});
  c2.style.height = pistas + "px"; c2.style.display = pistas ? "" : "none";
  const lar = el("div", {id: "lt-largo", style: {width: L + "px"}}, [c1, el("div", {className: "le"}, esc), el("div", {className: "lc"}, cam_), c2]);
  cont().replaceChildren(lar); viejo = null;
  $("lt-cab").replaceChildren(
    el("div", {className: "z"}, [bt("−", () => zoom(.6), {ariaLabel: "Alejar el tema", id: "lt-", disabled: !U.pb}), bt("+", () => zoom(1.7), {ariaLabel: "Acercar el tema", id: "lt+"}), bt("Todo", () => { U.pb = 0; arma(); pinta(); }, {id: "lt-todo", disabled: !U.pb, title: "Ver el tema entero"}), el("span", {id: "lt-l", className: "mut"})]),
    el("div", {className: "e"}, [el("b", {textContent: "Escenas"}), bt("+ Escena", () => escenaNueva(), {id: "mas"})]),
    el("div", {className: "k"}, [el("span", {textContent: "Cambios"}), bt(U.plega ? "▸ Pistas" : "▾ Pistas", () => { U.plega = !U.plega; localStorage.setItem("yantra-plega", U.plega ? "1" : ""); todo(); }, {id: "lt-plega", ariaExpanded: String(!U.plega)})]),
    ...(U.plega ? [] : D.filas.map((f) => el("button", {type: "button", className: "t", ariaPressed: String(f.id === U.fila), style: {borderLeftColor: colorDe(f), height: ALTO + "px"}, textContent: f.nombre, onclick: () => { U.fila = f.id; U.que = "pista"; todo(); }}))));
}
function hasta(e) { const a = inicio(), b = inicio(e), i = Math.min(a, b), f = Math.max(a + S().compases, b + e.compases); pon(i, f); ponLoop(true); di(dice([i, f])); todo(); }
function zoom(k, en) {
  const c = cont(), r = c.getBoundingClientRect(), x = en == null ? r.width / 2 : en - r.left, b = (c.scrollLeft + x) / pb(); U.pb = lim(pb() * k, ajuste(), 90); if (U.pb <= ajuste() * 1.01) U.pb = 0;
  arma(); c.scrollLeft = b * pb() - x; pinta();
}

// ---- Dibujo: lo que se ve; las notas quedan en una copia que solo se rehace si cambian ----
let viejo = null; const copia = document.createElement("canvas");
function pinta_() {
  const c1 = $("lt-regla"), c2 = $("lt-pistas"); if (!c1) return; const vw = ancho(), sc = cont().scrollLeft, w = pb(), X = (b) => b * w - sc, tot = total();
  c1.style.width = c2.style.width = Math.min(vw, Math.max(vw, 1)) + "px";
  const [g, W, H] = CV(c1); g.font = '12px "IBM Plex Sans",sans-serif'; const cada = [1, 2, 4, 8, 16, 32, 64].find((n) => n * w >= 38) || 64, l = rangoLoop(), l2 = l || rango();
  const seg = 240 / D.tema.bpm;
  for (let b = Math.floor(sc / w / cada) * cada; b <= tot && X(b) < W; b += cada) { g.fillStyle = SEP; g.fillRect(X(b), 4, 1, 17); if (b < tot && X(b) + 24 < X(tot)) { g.fillStyle = "#aea8c8"; g.fillText(b + 1, X(b) + 4, 15); if (cada * w > 92) { const t = Math.round(b * seg); g.fillStyle = "#6f6894"; g.fillText(`${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`, X(b) + 32, 15); } } }
  g.fillStyle = "#1a1730"; g.fillRect(X(0), 22, tot * w, 14);
  if (l2) { const x = X(l2[0]), n = (l2[1] - l2[0]) * w; g.fillStyle = l ? "#b9a6ff" : "#544d78"; g.beginPath(); g.roundRect(x, 23, Math.max(5, n - 1), 12, 4); g.fill(); if (n > 22) { g.fillStyle = "#14111f"; g.fillRect(x + 4, 26, 2, 6); g.fillRect(x + n - 7, 26, 2, 6); } if (n > 90) { g.fillStyle = "#14111f"; g.fillText(`${l2[1] - l2[0]} compases`, x + 11, 33); } }
  else { g.fillStyle = "#8a84a8"; g.fillText("Arrastra aquí para repetir cualquier parte", Math.max(8, X(0) + 8), 33); }
  const o = $("lt-l"), tx = dice(l); if (o.textContent !== tx) o.textContent = o.title = tx;
  if (U.desde != null && !pos) { g.fillStyle = "#f2b866"; g.beginPath(); g.moveTo(X(U.desde) - 5, 2); g.lineTo(X(U.desde) + 6, 2); g.lineTo(X(U.desde) + .5, 11); g.fill(); }
  const p = pos && T.escenas.find((e) => e.id === pos.id), cur = p ? inicio(p) + pos.t / 96 : null; if (cur != null) { g.fillStyle = "#fff"; g.fillRect(X(cur), 0, 2, H); }
  if (U.plega) return;
  const [q, W2, H2] = CV(c2), clave = [sc, w, W2, H2, U.esc, U.fila, devicePixelRatio, ...T.escenas.map((e) => e.id + e.compases + D.filas.map((f) => suena(e, f.id) ? 1 : 0).join(""))].join(), refs = T.escenas.flatMap((e) => D.filas.map((f) => V[`${e.id}|${f.id}`]));
  if (!viejo || viejo.clave !== clave || refs.some((v, i) => v !== viejo.refs[i])) { dibujaNotas(X, w, W2, H2); viejo = {clave, refs}; }
  q.drawImage(copia, 0, 0, W2, H2); if (l) { q.fillStyle = "#b9a6ff14"; q.fillRect(X(l[0]), 0, (l[1] - l[0]) * w, H2); q.fillStyle = "#b9a6ff88"; q.fillRect(X(l[0]), 0, 1, H2); q.fillRect(X(l[1]) - 1, 0, 1, H2); }
  if (cur != null) { q.fillStyle = "#ffffffcc"; q.fillRect(X(cur), 0, 1.5, H2); }
}
function dibujaNotas(X, w, W, H) {
  const r = devicePixelRatio || 1; copia.width = W * r; copia.height = H * r; const g = copia.getContext("2d"); g.scale(r, r); let a = 0;
  for (const e of T.escenas) {
    const x = X(a), n = e.compases * w; a += e.compases; if (x + n < 0 || x > W) continue;
    D.filas.forEach((f, i) => {
      const y = i * ALTO, q = Q(e, f.id), on = q && suena(e, f.id), aq = e.id === U.esc && f.id === U.fila; g.globalAlpha = 1; g.fillStyle = "#12101f"; g.fillRect(x, y, n - 1, ALTO - 1);
      if (q) { g.fillStyle = colorDe(f); g.globalAlpha = on ? .2 : .07; g.beginPath(); g.roundRect(x, y + .5, Math.max(1, n - 1), ALTO - 2, 3); g.fill(); g.globalAlpha = 1; if (f.tipo === "looper") { if (n > 40) { g.fillStyle = "#ece8f8"; g.font = "11px sans-serif"; g.fillText(`Slot ${q.r.slot}`, x + 5, y + 12); } } else { g.save(); g.beginPath(); g.rect(x, y, n - 1, ALTO); g.clip(); g.translate(x, 0); if (on) mini(g, n, ALTO - 3, e, f, y + 1); g.restore(); } }
      if (aq) { g.globalAlpha = 1; g.strokeStyle = "#fff"; g.lineWidth = 1; g.strokeRect(x + .5, y + .5, n - 2, ALTO - 2); }
    });
  }
  g.globalAlpha = 1;
}
// Tocando con el tema acercado, la vista pasa de página con el cabezal.
let mio = 0;
function sigue() { if (!pos || !U.pb || G || performance.now() - mio < 4000) return; const p = T.escenas.find((e) => e.id === pos.id); if (!p) return; const x = (inicio(p) + pos.t / 96) * pb(), c = cont(); if (x < c.scrollLeft || x > c.scrollLeft + ancho() - 4) c.scrollLeft = x - 30; }

// ---- Gestos ----
cont().addEventListener("scroll", () => { if (T) pinta_(); });
cont().addEventListener("wheel", (ev) => { if (!T) return; if (ev.ctrlKey || ev.metaKey) { ev.preventDefault(); zoom(ev.deltaY > 0 ? 1 / 1.35 : 1.35, ev.clientX); } else { mio = performance.now(); if (U.pb && !ev.deltaX) { ev.preventDefault(); cont().scrollLeft += ev.deltaY; } } }, {passive: false});
cont().addEventListener("pointerdown", (ev) => {
  if (ev.button || !T) return; const id = ev.target.id;
  if (id === "lt-pistas") { const c = compasEn(ev), p = donde(c), f = D.filas[Math.floor((ev.clientY - ev.target.getBoundingClientRect().top) / ALTO)]; if (p && f) { U.fila = f.id; abre(p.id, "pista"); } return; }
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
  const c = ev.target.closest(".es"); if (!c) return; const i = +c.dataset.i, e = T.escenas[i], x0 = ev.clientX;
  if (ev.target.classList.contains("asa")) {
    ev.preventDefault(); let n = e.compases; const w = pb(), sig = [...document.querySelectorAll(".es")].slice(i + 1).map((y) => [y, parseFloat(y.style.left)]);
    G = {q: "alarga", mueve: (e2) => { const p = e2.shiftKey ? 1 : 4; n = lim(Math.round((e.compases + (e2.clientX - x0) / w) / p) * p || 1, 1, 256); c.style.width = n * w - 1 + "px"; for (const [y, l] of sig) y.style.left = l + (n - e.compases) * w + "px"; c.querySelector("span").textContent = `${n} compases`; }, fin: () => { if (n !== e.compases) cambia(() => largoEscena(e, n)); else todo(); }}; return;
  }
  if (ev.pointerType === "touch") return; G = {q: "escena", c, i, x0, mueve: (e2) => { if (Math.abs(e2.clientX - x0) > 8) { G.va = true; c.classList.add("lleva"); c.style.transform = `translateX(${e2.clientX - x0}px)`; G.x = e2.clientX; } }};
});
cont().addEventListener("pointermove", (ev) => { if (ev.target.id !== "lt-regla" || G) return; const y = ev.clientY - ev.target.getBoundingClientRect().top, l = rangoLoop() || rango(), k = compasEn(ev), z = 8 / pb(); ev.target.style.cursor = y < 21 ? "pointer" : l && (Math.abs(k - l[0]) < z || Math.abs(k - l[1]) < z) ? "ew-resize" : l && k > l[0] && k < l[1] ? "grab" : "crosshair"; });
return {arma, pinta: () => { sigue(); pinta_(); }, rango, pon, ir, zoom, pb};
})();
