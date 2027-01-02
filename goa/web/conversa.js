// Una pantalla · la conversación de sintes: una frase corta repartida entre la MicroFreak, la FM-1 y dos sonidos de la MC-101.
// Aquí se escribe y se maneja; las vueltas, las mutaciones y el sorteo de FX los decide goa/conversacion.py mientras suena.
"use strict";
const Conversa = (() => {
const VOZ = {freak: ["MicroFreak", "MF", "#f2b866"], fm1: ["FM-1", "FM", "#e79bff"], mc1: ["MC-101 A", "A", "#b9a6ff"], mc2: ["MC-101 B", "B", "#8fb4ff"]}, MAQ = {freak: () => Freak, fm1: () => Fm1};
// En una sola pista Drum de la MC-101: los mismos cuatro, cada uno con cuatro pads seguidos (los del set de samples «Yantra»).
const PAD = {mc1: ["Habla", "H", 0, ["gua", "iau", "oe", "uai"]], fm1: ["Líquido", "L", 4, ["gota", "gota honda", "doble", "burbujas"]], mc2: ["Cristal", "C", 8, ["corto", "gira", "cae", "largo"]], freak: ["Gesto", "G", 12, ["aspira", "derrite", "garganta", "láser"]]};
const enPads = (c) => !!(c.pads || {}).canal, nom = (c, v, i = 0) => (enPads(c) ? PAD : VOZ)[v][i], orden = (c) => Object.keys(enPads(c) ? PAD : VOZ);
const FRASES = [["Conversada", "1mc1 4mc2 7fm1 10mc2* 12freak", "0mc2* 6freak*", 4], ["Casi silencio", "10mc1*", "0mc2* 6freak*", 4], ["Apretada", "4mc1 7mc2 10fm1*", "0mc2* 6mc1* 10freak", 2]];
const lee = (t) => { const r = Array(16).fill(null); for (const x of t.split(" ")) { const m = /^(\d+?)(freak|fm1|mc1|mc2)(\*?)$/.exec(x); r[+m[1]] = {v: m[2], e: !!m[3]}; } return r; };
const esMc = (p) => ["looper", "kit"].includes(p.tipo) || /mc-?101/i.test(p.salida || "") || (p.mod || {}).maquina === "mc101", notas = () => D.pistas.filter((p) => (p.tipo || "notas") === "notas");
let brocha = "mc1", fx = null, pal = null, vivo = null;
// La primera vez: cada sonido en su máquina. Si la MC-101 no tiene pistas de sobra, dos canales suyos que nadie usa.
function nueva_() {
  const mc = notas().filter((p) => esMc(p) && p.id !== "bajo").map((p) => p.id), usa = D.pistas.filter(esMc).map((p) => +p.canal);
  for (let c = 1; c < 8 && mc.length < 2; c++) if (!usa.includes(c)) mc.push("canal:" + c);
  const de = (f) => (notas().find(f) || {id: ""}).id, v = (pista, larga = false) => ({pista, oct: 0, nivel: 100, larga});
  return {on: false, q: lee(FRASES[0][1]), r: lee(FRASES[0][2]), cada: 4, espera: 0, aire: 0, fb: 80, brillo: 50, mcada: 2, cuanto: 40, scada: 1, seed: Math.random() * 1e6 | 0, suelto: true, lq: false, lr: false,
    voces: {freak: v(de(Paneles.esFreak), true), fm1: v(de(Paneles.esFm1)), mc1: v(mc[0] || ""), mc2: v(mc[1] || "")}, bolsas: {freak: [], fm1: []}};
}
const C = () => S().conv || nueva_(), suenaAqui = () => vivo && vivo.esc === U.esc ? vivo : null;
const pon = (fn, k) => cambia(() => { const s = S(); s.conv = s.conv || nueva_(); fn(s.conv); }, k ? "conv" + k : "");
// Lo que se ve es lo que suena: al tocar un paso con la frase ya mutada, se escribe esa.
function escribe(fn) { const v = suenaAqui(); pon((c) => { if (v && !v.original) { c.q = cl(v.q); c.r = cl(v.r); } fn(c); }); vivo = null; }
async function hacer(accion) { const e = await api("/api/conversacion", {accion}); if (!e.ok) return di("Primero ponla a sonar: eso se hace en vivo.", true); est = Object.assign(e, {en: performance.now()}); mira(e.conv); }
const va = (a) => hacer(a).catch((e) => di(e.message, true));
async function otra(k) { const c = C(), r = await api("/api/conversacion", {accion: "otra", parte: k, antes: (suenaAqui() || c)[k], suelto: c.suelto}); escribe((x) => { x[k] = r.frase; x.seed = Math.random() * 1e6 | 0; }); }
function toca(k, i) {
  escribe((c) => {
    const x = c[k][i], P = enPads(c), conFx = !P && (c.bolsas[brocha] || []).length > 1, igual = x && x.v === brocha && (!conFx || (x.fx ?? null) === fx) && (!P || (x.n ?? null) === pal);
    c[k][i] = igual ? (x.e ? null : Object.assign({}, x, {e: true})) : Object.assign({v: brocha, e: !!(x && x.v === brocha && x.e)}, conFx && fx != null ? {fx} : {}, P && pal != null ? {n: pal} : {});
  });
}
function celda(k, i, x, v, c) {
  const b = bt(x ? nom(c, x.v, 1) : "", () => toca(k, i), {className: "cv-p" + (i % 4 ? "" : " n") + (x ? " on" : "") + (x && x.e ? " eco" : ""), id: `cv-${k}${i}`}), P = enPads(c), n = x && !P && (c.bolsas[x.v] || []).length > 1 ? ((v && (v.fx || {})[k + i]) ?? x.fx ?? null) : null;
  if (x) b.style.setProperty("--k", VOZ[x.v][2]); if (n != null) b.append(el("small", {textContent: (x.fx != null ? "" : "~") + (n + 1)}));
  if (x && P && x.n != null) b.append(el("small", {textContent: PAD[x.v][2] + x.n + 1}));
  b.ariaLabel = `${k === "q" ? "Pregunta" : "Respuesta"}, paso ${i + 1}: ${x ? nom(c, x.v) + (P && x.n != null ? " «" + PAD[x.v][3][x.n] + "»" : "") + (x.e ? " con delay" : "") : "vacío"}`; return b;
}
function lineas(c) {
  const v = suenaAqui(), f = v || c, cam_ = new Set((v || {}).cambios || []);
  return ["q", "r"].map((k) => el("div", {className: "cv-l"}, [el("span", {textContent: k === "q" ? "Pregunta" : "Respuesta"}), el("div", {className: "cv-g"}, f[k].map((x, i) => { const b = celda(k, i, x, v, c); if (cam_.has(k + i)) b.classList.add("nuevo"); return b; })),
    bt("Otra", () => otra(k).catch((e) => di(e.message, true)), {id: "cv-o" + k, disabled: c["l" + k], title: "Otra frase para este compás"}), bt("Fijar", () => pon((y) => { y["l" + k] = !y["l" + k]; }), {id: "cv-l" + k, sel: c["l" + k], title: "No cambia con «Otra» ni con las mutaciones"})]));
}
function estado() { const v = suenaAqui(); return !S().conv || !C().on ? "Apagada: la escena suena como siempre." : U.sal !== "maq" ? "Solo suena en las máquinas: elígelo arriba, al lado de Loop." : !v ? "Dale Tocar en esta escena para oírla." : `Vuelta ${v.ronda + 1}${v.helado ? " · congelada" : v.original ? " · como la escribiste" : (v.cambios || []).length ? " · mutó" : " · mutada"}`; }
function botones(c) {
  const v = suenaAqui(), h = !!(vivo && vivo.helado);
  return [bt("Muta ya", () => va("muta"), {id: "cv-muta", disabled: !v || c.lq && c.lr}), bt("Congelar", () => va("congelar"), {id: "cv-hielo", sel: h, title: "Ni muta ni sortea FX hasta que la sueltes"}), bt("Volver", () => va("volver"), {id: "cv-volver", disabled: !v || v.original, title: "A la frase que escribiste"}),
    bt("Quedarme con esta", () => { escribe(() => {}); di("Guardada: ahora la frase de la escena es la que estaba sonando."); }, {id: "cv-queda", disabled: !v || v.original})];
}
// La bolsa de FX de una máquina: uno solo queda fijo; con varios, cada golpe se sortea o queda con el suyo.
function bolsa(c, v) {
  const M = MAQ[v](), listo = M.datos(() => U.que === "conversa" && todo()), b = c.bolsas[v] || [], L = listo ? M.lista() : [], p = c.voces[v].pista;
  const ps = D.pistas.find((x) => x.id === p), es = ps && (v === "freak" ? Paneles.esFreak : Paneles.esFm1)(ps), grupo = (t, xs) => (xs.length ? el("optgroup", {label: t}, xs.map(([i, x]) => el("option", {value: String(i), textContent: x.nombre || "Sin nombre"}))) : "");
  const num_ = L.map((x, i) => [i, x]), fx_ = num_.filter(([, x]) => x.tipo === "fx"), ri = num_.filter(([, x]) => x.tipo === "rise"), ot = num_.filter(([, x]) => !["fx", "rise"].includes(x.tipo));
  return [el("div", {className: "f"}, b.map((x, i) => el("span", {className: "f cv-b"}, [bt(`${i + 1} · ${x.nombre || "FX"}`, () => M.probar(x, {pista: p, aviso: di}), {title: "Cargarlo en la máquina para oírlo"}), bt("✕", () => pon((y) => { y.bolsas[v].splice(i, 1); for (const k of "qr") for (const z of y[k]) if (z && z.v === v && z.fx != null) { if (z.fx === i) delete z.fx; else if (z.fx > i) z.fx--; } }), {className: "mini", ariaLabel: `Sacar ${x.nombre || "FX"}`})]))),
    !p ? mut("Elige primero su pista.") : !es ? mut("Di primero que esa pista suena en la máquina: su página Sonido.") : b.length < 8 ? el("select", {id: "cv-mas" + v, ariaLabel: "Agregar FX de la " + VOZ[v][0], onchange: (ev) => { const x = cl(L[+ev.target.value]); delete x.id; delete x.fav; delete x.fabrica; pon((y) => { (y.bolsas[v] = y.bolsas[v] || []).push(x); }); }}, [el("option", {value: "", textContent: listo ? "+ Agregar un sonido" : "Cargando…", selected: true, disabled: true}), grupo("FX", fx_), grupo("Rises", ri), grupo("Los demás", ot)]) : "",
    mut(b.length > 1 ? "Se cambia solo en un silencio. Si no alcanza, sigue con el que tiene." : b.length ? "Un solo sonido: siempre este." : "Vacía: suena con el sonido que ya tiene su pista.")];
}
function maquina_(c, v) {
  const x = c.voces[v], t = D.pistas.find((p) => p.id === x.pista), ops = [["", "Callado"], ...notas().map((p) => [p.id, `${p.nombre} · ${p.salida} ${p.canal}`]), ...(MAQ[v] ? [] : [1, 2, 3, 4, 5, 6, 7].map((n) => ["canal:" + n, `MC-101, canal ${n}`]))];
  const s = tarj(VOZ[v][0], MAQ[v] ? 310 : 270, [el("label", {className: "fi"}, [el("span", {textContent: "Suena en"}), el("select", {id: "cv-p" + v, onchange: (ev) => pon((y) => { y.voces[v].pista = ev.target.value; })}, opc(ops, x.pista))]),
    el("label", {className: "fi"}, [el("span", {textContent: "Octava"}), el("select", {id: "cv-oct" + v, onchange: (ev) => pon((y) => { y.voces[v].oct = +ev.target.value; })}, opc([-3, -2, -1, 0, 1, 2, 3].map((n) => [n, n > 0 ? "+" + n : String(n)]), x.oct))]),
    desliza("Fuerza", "n" + v, x.nivel, 10, 127, (y, n) => { y.voces[v].nivel = n; }, ""),
    el("label", {className: "fi", title: "El golpe sin delay dura hasta el próximo golpe de la frase"}, [el("span", {textContent: "Golpes largos"}), el("b", {}, [el("input", {type: "checkbox", id: "cv-lar" + v, checked: x.larga, onchange: (ev) => pon((y) => { y.voces[v].larga = ev.target.checked; })})])]),
    ...(MAQ[v] ? bolsa(c, v) : []), t && t.mute ? mut("Su pista está callada (M).") : ""], 1, 60, {libre: true});
  s.style.setProperty("--k", VOZ[v][2]); s.classList.add("cv-m"); return s;
}
// Dónde suena: cada uno en su máquina, o todo junto en una pista Drum de la MC-101.
const usa = (n) => D.pistas.filter((p) => esMc(p) && +p.canal === n);
function donde(c) {
  const P = enPads(c), y0 = c.pads || {canal: 0, desde: 36}, ocupado = P && usa(y0.canal).find((p) => (p.tipo || "notas") !== "notas");
  const libre = () => { for (let n = 1; n < 16; n++) if (!usa(n).length) return n; return 1; }, poner = (k, v) => pon((y) => { y.pads = Object.assign({canal: 0, desde: 36}, y.pads, {[k]: v}); });
  return tarj("Dónde suena", 390, [el("div", {className: "f ancho"}, [bt("Cada uno en su máquina", () => poner("canal", 0), {sel: !P, id: "cv-maqs"}), bt("Todo en una pista Drum", () => { if (!P) poner("canal", libre()); }, {sel: P, id: "cv-drum", title: "Una sola pista de la MC-101, con un sonido por pad"})]),
    ...(P ? [el("label", {className: "fi"}, [el("span", {textContent: "Canal en la MC-101"}), el("select", {id: "cv-pcanal", onchange: (ev) => poner("canal", +ev.target.value)}, opc(Array.from({length: 15}, (_, i) => [i + 1, `${i + 1}${usa(i + 1).length ? " · lo usa " + usa(i + 1)[0].nombre : ""}`]), y0.canal))]),
      el("label", {className: "fi", title: "36 es lo de fábrica en la MC-101"}, [el("span", {textContent: "Nota del pad 1"}), el("input", {type: "number", id: "cv-pdesde", min: 0, max: 112, value: y0.desde, style: {width: "70px"}, onchange: (ev) => poner("desde", Math.max(0, Math.min(112, Math.round(+ev.target.value) || 0)))})]),
      ...orden(c).map((v) => desliza(`${PAD[v][0]} (${PAD[v][2] + 1}-${PAD[v][2] + 4})`, "n" + v, c.voces[v].nivel, 10, 127, (y, n) => { y.voces[v].nivel = n; }, "")),
      ocupado ? el("p", {className: "mano", textContent: `No suena: en ese canal ya toca ${ocupado.nombre}. Elige otro.`}) : mut("Carga el set de samples en la tonalidad del tema: un pad no sigue los acordes.")] : [])], 1, 110, {libre: true});
}
const desliza = (r, id, v, a, b, fn, u = " %") => { const o = el("output", {textContent: v + u}); return el("label", {className: "fi"}, [el("span", {textContent: r}), el("input", {type: "range", id: "cv-" + id, min: a, max: b, value: v, oninput: (ev) => { o.textContent = ev.target.value + u; }, onchange: (ev) => pon((c) => fn(c, +ev.target.value), id)}), o]); };
const ops = (r, k, l, c, no = []) => el("div", {className: "fi"}, [el("span", {textContent: r}), el("div", {className: "f ancho"}, l.map(([v, t]) => bt(t, () => pon((y) => { y[k] = v; }), {sel: c[k] === v, id: `cv-${k}-${v}`, disabled: no.includes(v)})))]);
const mut = (t) => el("span", {className: "mut", textContent: t}), tarj = (...x) => Paneles.piezas.tarj(...x);
function panel() {
  estilo(); const s = S(), c = C(), P = enPads(c), conFx = !P && (c.bolsas[brocha] || []).length > 1; if (fx != null && fx >= (c.bolsas[brocha] || []).length) fx = null;
  const sordas = P ? [] : Object.keys(VOZ).filter((v) => !c.voces[v].pista && [...c.q, ...c.r].some((x) => x && x.v === v)).map((v) => VOZ[v][0]);
  return [el("div", {className: "cab"}, [el("h3", {textContent: `Conversación en ${s.nombre}`}), bt(c.on ? "● Prendida" : "○ Apagada", () => pon((y) => { y.on = !y.on; }), {id: "cv-on", sel: c.on, title: "Mientras conversan, las secuencias de esas pistas callan en esta escena"}), el("span", {className: "mut", id: "cv-est", textContent: estado()}), el("span", {className: "f fin", id: "cv-vivo"}, botones(c))]),
    el("div", {className: "f cv-pinta"}, [mut("Pintar con"), ...orden(c).map((v) => { const k = VOZ[v][2], b = bt(nom(c, v), () => { brocha = v; fx = pal = null; todo(); }, {sel: brocha === v, id: "cv-b" + v}); b.style.setProperty("--k", k); return b; }),
      conFx ? el("select", {id: "cv-fx", ariaLabel: "Cuál de sus sonidos", style: {width: "auto"}, onchange: (ev) => { fx = ev.target.value === "" ? null : +ev.target.value; }}, opc([["", "Se sortea"], ...c.bolsas[brocha].map((x, i) => [i, `Siempre ${i + 1} · ${x.nombre || "FX"}`])], fx ?? "")) : P ? el("select", {id: "cv-pal", ariaLabel: "Cuál de sus pads", style: {width: "auto"}, onchange: (ev) => { pal = ev.target.value === "" ? null : +ev.target.value; }}, opc([["", "Va cambiando"], ...PAD[brocha][3].map((t, i) => [i, `Pad ${PAD[brocha][2] + i + 1} · ${t}`])], pal ?? "")) : "", mut("Un toque pone, otro le da delay, otro borra."), el("span", {className: "f fin"}, FRASES.map(([n, q, r, k]) => bt(n, () => escribe((y) => { y.q = lee(q); y.r = lee(r); y.cada = k; }))))]),
    el("div", {id: "cv-frase"}, lineas(c)), sordas.length ? el("p", {className: "mano", textContent: `Sin pista, no suena: ${sordas.join(", ")}. Elígela abajo.`}) : "",
    el("div", {className: "cadena"}, [
      tarj("Cómo conversan", 390, [ops("Se hablan cada", "cada", [[2, "2"], [4, "4"], [8, "8 compases"]], c), ops("La respuesta", "espera", [[0, "Al tiro"], [1, "1 compás después"]], c, c.cada === 2 ? [1] : []), desliza("Aire", "aire", c.aire, 0, 100, (y, n) => { y.aire = n; }), desliza("Feedback", "fb", c.fb, 0, 95, (y, n) => { y.fb = n; }), P ? "" : desliza("Brillo", "brillo", c.brillo, 0, 100, (y, n) => { y.brillo = n; }), ops("Frases nuevas", "suelto", [[false, "Firmes"], [true, "Sueltas"]], c)], 1, 110, {libre: true}),
      tarj("Mutación en vivo", 390, [ops("Muta cada", "mcada", [[0, "No"], [1, "1"], [2, "2"], [4, "4"], [8, "8 vueltas"]], c), desliza("Cuánto muta", "cuanto", c.cuanto, 0, 100, (y, n) => { y.cuanto = n; }), P ? "" : ops("Sortea FX cada", "scada", [[1, "1"], [2, "2"], [4, "4"], [8, "8 vueltas"]], c)], 1, 110, {libre: true}),
      donde(c), ...(P ? [] : Object.keys(VOZ).map((v) => maquina_(c, v)))])];
}
// Cada vez que llega el estado del reproductor: la frase que suena de verdad, sin rehacer el panel.
let visto = "";
function mira(x) {
  const k = JSON.stringify(x || 0); vivo = x || null; if (k === visto && $("cv-frase")) return; visto = k;
  if (U.que !== "conversa" || !$("cv-frase")) return;
  const c = C(), a = (document.activeElement || {}).id; $("cv-frase").replaceChildren(...lineas(c)); $("cv-vivo").replaceChildren(...botones(c)); $("cv-est").textContent = estado(); const z = a && /^cv-/.test(a) && $(a); if (z) z.focus({preventScroll: true});
}
let ult = null;
function cursor(p) {
  if (U.que !== "conversa" || !$("cv-frase")) return; const c = C(), L = c.cada * 16, t = p && p.id === U.esc && c.on ? Math.floor(p.t / 6) % L : -1, r = c.espera && c.cada > 2 ? 32 : 16;
  const id = t < 0 ? "" : t < 16 ? "cv-q" + t : t >= r && t < r + 16 ? "cv-r" + (t - r) : ""; if (ult && ult.id !== id) ult.classList.remove("ya"); ult = id ? $(id) : null; if (ult) ult.classList.add("ya");
}
function estilo() {
  if ($("cv-css")) return;
  document.head.append(el("style", {id: "cv-css", textContent: `
.cv-l{display:flex;gap:6px;align-items:center;margin-bottom:6px}.cv-l>span{width:74px;flex:none;font-size:13px;color:var(--mut)}
.cv-g{display:grid;grid-template-columns:repeat(16,minmax(0,1fr));gap:4px;flex:1;max-width:900px}
.cv-p{padding:0;min-height:42px;position:relative;font-size:13px;font-weight:600;overflow:hidden}.cv-p.n{border-color:#7d74a6}
.cv-p.on{background:color-mix(in srgb,var(--k) 30%,#0b0a14);border-color:var(--k)}.cv-p.eco::after{content:"";position:absolute;left:4px;right:4px;bottom:3px;height:3px;border-radius:2px;background:repeating-linear-gradient(90deg,var(--k) 0 4px,transparent 4px 7px)}
.cv-p small{position:absolute;right:3px;top:0;font-size:11px;font-weight:400}.cv-p.ya{outline:2px solid #fff;outline-offset:-2px}.cv-p.nuevo{box-shadow:0 0 0 1px var(--ink)}
.cv-pinta{margin-bottom:8px}.cv-pinta button[id^=cv-b]{border-left:5px solid var(--k)}.cv-pinta .fin{margin-left:auto}.cv-m{border-top:3px solid var(--k)!important}.cv-b{gap:2px}
@media(max-width:860px){.cv-l{flex-wrap:wrap}.cv-l>span{width:auto;flex:1}.cv-g{order:3;flex:1 0 100%;grid-template-columns:repeat(8,minmax(0,1fr))}}`}));
}
return {panel, mira, cursor};
})();
