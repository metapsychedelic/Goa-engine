// Una pantalla · tocar y grabar, librería de beats, pinceles, armonizar, tarjetas, samples, pedal, delay y ajustes de la
// Raspberry. Son páginas y tarjetas que se suman a las de pantalla-paneles.js.
"use strict";
const Mas = (() => {
const {tarj, sel, des, si, txt, num, fila, rot, chip, cadena, mut, cam, miniatura} = Paneles.piezas;
const L1 = {libre: true}, azar = () => Math.random() * 65536 | 0, haz = Paneles.hazlo;
const ctxDe = (f) => Object.assign({tonica: T.casa.tonica, escala: T.casa.escala, tono: 0, raices: [0]}, f.tipo === "sec" ? {cerca: true} : {pura: true});
// La secuencia propia de una pista en esta escena (la crea, o la separa de la madre).
function suya(s, f, r) { let i = sid(s, f.id); if (i && dueno(s, f.id) === s) return T.secs[i]; const q = i ? cl(T.secs[i]) : secNueva(r || recetaNueva(f)); i = uid(); T.secs[i] = q; if (s.madre) s.propias = [...new Set([...(s.propias || []), f.id])]; s.q[f.id] = i; s.on[f.id] = true; return q; }
const fija = (q, f, compases, notas, contexto) => { const o = 12 * (q.r.oct || 0); q.fijo = {compases, notas: notas.map(([t, n, v, d]) => [t, n - o, v, d]), contexto: contexto || ctxDe(f)}; q.ed = {}; };
const subeArchivo = (rotulo, acepta, fn, varios) => { const i = el("input", {type: "file", accept: acepta, multiple: !!varios, style: {display: "none"}, onchange: () => haz(async () => { for (const a of i.files) await fn(a); i.value = ""; })}); return el("span", {}, [bt(rotulo, () => i.click()), i]); };
const crudo = async (ruta, cuerpo, json) => { const r = await fetch(ruta, {method: "POST", body: cuerpo, headers: json ? {"Content-Type": "application/json"} : {}}), j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || `Error ${r.status}`); return j; };

// ---- Tocar: el teclado de la MicroFreak toca esta pista con su estilo; lo grabado queda como sus notas ----
let TE = null, sondeo = null;                        // {fila, estado, prog, n}
const CUANT = [["estricta", "Estricta (a la grilla)"], ["suave", "Suave (a mitad de camino)"], ["swing", "Swing"], ["libre", "Libre (como lo tocaste)"]];
const tocadoDe = (q) => Object.assign({modo: "una", estilo: Controles.estilos("sec0").some(([e]) => e === q.r.estilo) && !["roll", "biblioteca", "psygoa", "goapsy", "acidotd3", "flauta"].includes(q.r.estilo) ? q.r.estilo : "rolling", seed: q.r.seed || nueva(), cuantizar: "estricta", golpes: [], largo: 0}, q.tocado);
const cfgTe = (f, q, k = tocadoDe(q)) => ({activo: true, pista: f.id, estilo: k.estilo, seed: k.seed, modo: k.modo, octava: q.r.oct || 0});
async function teclas(f, q, on) { await listo(); await api("/api/estudio/tocado", {accion: "config", cfg: on ? cfgTe(f, q) : {activo: false}}); if (!on) { clearInterval(sondeo); sondeo = null; } TE = on ? {fila: f.id, estado: "libre"} : null; todo(); }
const listo = () => Paneles.listo();
async function rehaz(f, i, largoS) {                 // de los golpes a notas, con el estilo, la seed y la cuantización de ahora
  const q = T.secs[i], k = q.tocado; if (!k || !k.golpes.length) return; const c = Math.max(1, Math.min(largoS, Math.round(k.largo / 96)));
  const r = await api("/api/estudio/tocado/clip", {cfg: Object.assign(cfgTe(f, q, k), {octava: 0}), golpes: k.golpes, largo: k.largo, cuantizar: k.cuantizar, compases: c, armonia: T.casa});
  cam(() => { const y = T.secs[i]; if (!y) return; y.fijo = {compases: c, notas: r.notas, contexto: ctxDe(f)}; y.ed = {}; }, "tocado");
}
async function grabaTe(f) {
  const s = S(), i = sid(), n = Math.min(U.grabaN || 8, s.compases); if (!maq()) return di("Para tocar desde el teclado elige «En las máquinas» arriba.", true);
  if (!TE) await teclas(f, Q(), true); await listo();
  U.modo = "escena"; U.loop = true; U.cambio = false; if (U.br[s.id] && U.br[s.id][1] - U.br[s.id][0] + 1 < n) delete U.br[s.id]; if (U.tocando) ponLoop(true); else await toca();
  TE.estado = (await api("/api/estudio/tocado", {accion: "grabar", pasos: n * 16})).estado; clearInterval(sondeo);
  sondeo = setInterval(async () => {
    try {
      const e = await api("/api/estudio/tocado", {accion: "estado"}); if (!TE) return clearInterval(sondeo); TE.estado = e.estado; TE.prog = e.largo ? e.transcurrido / e.largo : 0; TE.n = e.tocadas || 0; const t = $("te-estado"); if (t) t.textContent = textoTe();
      if (e.estado !== "lista") return; clearInterval(sondeo); sondeo = null; await api("/api/estudio/tocado", {accion: "cancelar"}); TE.estado = "libre";
      if (!e.golpes.length) { todo(); return di("No llegó ninguna tecla: revisa que la MicroFreak esté conectada.", true); }
      cam(() => { const q = T.secs[i]; recordar(q); q.tocado = Object.assign(tocadoDe(q), {golpes: e.golpes, largo: e.largo}); }); await rehaz(f, i, s.compases); di(`Grabado: ${e.golpes.length} notas en ${nl(Math.round(e.largo / 6))}. Cambia el estilo o la seed y se rehace con tu mismo ritmo.`);
    } catch (e) { /* el próximo vuelve a intentar */ }
  }, 300); todo();
}
const textoTe = () => (!TE ? "" : TE.estado === "armado" ? "Espera el comienzo del loop…" : TE.estado === "grabando" ? `Grabando ${Math.round((TE.prog || 0) * 100)}% · ${TE.n} notas` : "Las teclas suenan con esta pista");
function pgTocar(f, q, s) {
  const k = tocadoDe(q), on = TE && TE.fila === f.id, hay = k.golpes.length, x = (o) => haz(async () => { const i = sid(); cam(() => { q.tocado = Object.assign({}, k, o); }, "tocado"); if (hay) await rehaz(f, i, s.compases); if (on) await teclas(f, Q(), true); });
  return [tarj("Tocar desde la MicroFreak", 330, [fila(bt(on ? "■ Apagar las teclas" : "Prender las teclas", () => haz(() => teclas(f, q, !on)), {sel: !!on, id: "te-on"}), el("span", {className: "mut", id: "te-estado", textContent: on ? textoTe() : ""})), sel("Graba", Math.min(U.grabaN || 8, s.compases), [1, 2, 4, 8, 16, 32].filter((n) => n <= s.compases).map((n) => [n, nl(n * 16)]), (v) => { U.grabaN = v; }), fila(TE && ["armado", "grabando"].includes(TE.estado) ? bt("Cancelar", () => haz(async () => { clearInterval(sondeo); sondeo = null; await api("/api/estudio/tocado", {accion: "cancelar"}); TE.estado = "libre"; todo(); })) : bt("● Grabar", () => haz(() => grabaTe(f)), {className: "p", id: "te-rec", title: "Parte en el próximo comienzo del loop", disabled: q.lock}))], 1, 60),
    tarj("Cómo suenan tus teclas", 420, [sel("Modo", k.modo, [["una", "Tu ritmo, notas del estilo"], ["contorno", "La tecla sube y baja"]], (v) => x({modo: v})), sel("Estilo", k.estilo, Controles.estilos("sec0").filter(([e]) => !["roll", "biblioteca", "psygoa", "goapsy", "acidotd3", "flauta"].includes(e)), (v) => x({estilo: v})), sel("Ritmo", k.cuantizar, CUANT, (v) => x({cuantizar: v})), fila(bt("Otra seed", () => x({seed: nueva()}), {title: "Otras notas, el mismo ritmo"}))], 1, 66),
    tarj("Lo grabado", 260, [mut(hay ? `${hay} notas en ${nl(Math.round(k.largo / 6))}. Todo lo de al lado se puede cambiar después sin volver a tocar.` : "Nada todavía. Lo que grabes pasa a ser las notas de esta pista y se repite en la escena."), hay ? fila(bt("Ponerlo de nuevo", () => haz(() => rehaz(f, sid(), s.compases)), {title: "Si cambiaste a otra seed, vuelve a lo tocado"})) : ""], 1, 60, L1)];
}

// ---- Grabar perillas: lo que muevas en las máquinas queda como curva de la escena ----
let RE = {on: false, modo: "latch"};
async function perilla() {
  if (!RE.on) { if (!maq()) return di("Las perillas se graban con «En las máquinas».", true); await listo(); if (!U.tocando) await toca(); }
  const antes = D.rev, r = await api("/api/estudio/grabar", {grabando: !RE.on, modo: RE.modo}); RE.on = !!r.grabando; if (!RE.on) { if (r.rev > antes) { if (r.rev > D.rev) await refresca(); di("Grabado: quedó como curvas de la escena. Se ven y se corrigen en el carril «Curva»."); } else di("No se movió ninguna perilla."); } else di("Grabando: mueve las perillas de tus máquinas."); todo();
}
const botonPerillas = (corto) => bt(RE.on ? "■ Terminar" : corto ? "● Grabar" : "● Grabar perillas", () => haz(perilla), {id: corto ? "k-rec" : "k-rec2", sel: RE.on, title: "Lo que muevas en las máquinas mientras suena queda como curva"});
function mira(e) {                                   // cada vez que llega el estado del reproductor
  if (RE.on && !e.grabando) { RE.on = false; todo(); }
  if (e.rev > D.rev && !e.grabando && !G) refresca().catch(() => {});
}
function perillas(f, q) {
  const p = pistaDe(f), dest = f.tipo === "bat" ? ccBat(f) : (maquina(p).destinos || []).map((x) => [x[1], x[0]]), ap = (D.aprender || []).filter((x) => f.pistas.includes(x.pista)), cc = U.apr != null && dest.some((x) => x[0] === U.apr) ? U.apr : (dest[0] || [74])[0], partes = (c) => (/:/.test(c) ? [f[c[0]], +c.slice(2)] : [p.id, +c]);
  return [tarj("Grabar perillas", 300, [fila(botonPerillas()), sel("Al grabar", RE.modo, [["latch", "Desde que la mueves"], ["touch", "Solo mientras la mueves"], ["escribir", "Reemplaza todo"]], (v) => { RE.modo = v; }), si("Solo estas", p.rec, (v) => cam(() => f.pistas.forEach((i) => { D.pistas.find((x) => x.id === i).rec = v; })), "Graba solo las pistas marcadas; si no marcas ninguna, todas")], 1, 70),
    tarj("Una perilla cualquiera", 320, [sel("Que mueva", cc, dest.length ? dest : [[74, "CC 74"]], (v) => { U.apr = v; }), fila(bt(U.aprende ? "Mueve una perilla… (cancelar)" : "Aprender", () => haz(() => aprende(...partes(cc))), {sel: !!U.aprende, id: "k-apr", title: "La próxima perilla que muevas, de cualquier máquina, queda moviendo ese control"})), ...ap.map((x) => fila(mut(`${x.puerto.split(":")[0].slice(0, 16)} CC ${x.cc} → ${(dest.find((d) => partes(d[0])[1] === x.cc_destino) || [0, `CC ${x.cc_destino}`])[1]}`), bt("×", () => cam(() => { D.aprender = D.aprender.filter((y) => y !== x); }), {ariaLabel: "Quitar"})))], 1, 70)];
}
async function aprende(pista, cc) {
  if (U.aprende) { U.aprende = 0; await api("/api/estudio/aprender", {cancelar: true}); return todo(); }
  await listo(); await api("/api/estudio/aprender", {pista, cc_destino: cc}); const v = U.aprende = performance.now(); todo();
  while (U.aprende === v && performance.now() - v < 30000) { await new Promise((r) => setTimeout(r, 400)); const e = await api("/api/estudio/estado"); if (!e.aprendiendo) { if (U.aprende !== v) return; U.aprende = 0; await refresca(); di("Listo: esa perilla quedó asignada."); return todo(); } }
  if (U.aprende === v) { U.aprende = 0; await api("/api/estudio/aprender", {cancelar: true}); todo(); }
}

// ---- Librería de beats ----
let LB = null; const FL = {fam: "yantra", tipo: "", energia: "", q: "", mios: false, psy: true, en: "cm", negras: false, i: -1};
const psy = (b) => Array.from({length: 32}, (_, s) => s).every((s) => (s % 4 === 0) === !!(b.carriles.K || [])[s]);
const miniB = (b) => { const c = el("canvas", {width: 256, height: 40, style: {height: "20px", width: "128px"}, ariaHidden: "true"}), g = c.getContext("2d"); ["K", "S", "H", "P"].forEach((k, f) => (b.carriles[k] || []).forEach((v, s) => { if (!v) return; g.fillStyle = k === "K" ? "#f0a46b" : "#b9a6ff"; g.globalAlpha = .4 + v / 220; g.fillRect(s * 8, f * 10, 6, 8); })); return c; };
const pideLib = () => haz(async () => { LB = []; LB = (await api("/api/estudio/beats")).beats || []; if (!LB.some(psy)) FL.psy = false; todo(); });
const PARTES = [["principal", "Principales"], ["sin_caja", "Sin caja"], ["climax", "Clímax"], ["entrada", "Entradas (con crash)"]];
const libre_ = () => LB.filter((b) => (FL.rem || !b.adorno) && (!FL.fam || (FL.fam === "yantra" ? b.origen === "yantra" : FL.fam === "otros" ? b.origen !== "yantra" : b.familia === FL.fam)) && (!FL.tipo || b.tipo === FL.tipo || b.parte === FL.tipo) && (!FL.energia || b.energia === FL.energia) && (!FL.mios || b.origen === "mio") && (!FL.psy || b.tipo !== "beat" || b.origen === "mio" || psy(b)) && (!FL.q || `${b.nombre} ${b.fuente} ${b.familia || ""} ${b.estilo} ${(b.etiquetas || []).join(" ")}`.toLowerCase().includes(FL.q)));
function ponLib(b) {
  const q = Q(), s = S(), lib = Object.assign({nombre: b.nombre, tipo: b.tipo, desde: b.desde ?? null, carriles: b.carriles, en: FL.en, negras: FL.negras}, b.golpes ? {golpes: (FL.rem && b.remate) || b.golpes, suenan: b.suenan, parte: b.parte} : {}); if (q.lock) return di("Tiene candado: ábrelo para cambiarla.");
  if (!U.sel && b.desde != null) { const n = Math.min(2, s.compases); U.sel = [s.compases - n, s.compases - 1]; }          // un fill va al final, en su tramo
  cam(() => { soltarFijo(q); q.r.bat = q.r.bat || Controles.beatNuevo(); const c = barras(); if (c) { const x = tmSel() || hazTm(q, c[0] * 16, (c[1] + 1) * 16), de = x.r.lib || q.r.lib; if (lib.desde != null && de) { const y = de.desde != null ? de.sobre : Object.assign({}, de, x.r.lib ? {} : {fase: x.a % 32}); if (y) lib.sobre = y; }   // un fill va encima del beat que ya suena
    x.r.lib = lib; beatTm(q, x); } else { if (FL.i < 0 || !q.r.lib) recordar(q); q.r.lib = lib; componBat(q); } }, "lib"); di(`${b.nombre}: ◀ ▶ para probar otro.`);
}
function pgLib(f, q) {
  if (!LB) { pideLib(); return mut("Leyendo tu librería…"); }
  const l = libre_(), pone = (i) => { if (!l.length) return; FL.i = mod(i, l.length); ponLib(l[FL.i]); }, puesto = (tmSel() || q).r.lib, x = (o) => { Object.assign(FL, o, {i: -1}); todo(); };
  const suma = subeArchivo("Sumar archivos", ".json", async (a) => { const r = await crudo("/api/estudio/beats/subir", await a.text(), true); if (r.beats) LB = r.beats; di(r.texto || "Sumado."); todo(); }, true);
  const fams = [...new Set(LB.map((b) => b.familia).filter(Boolean))], pide = puesto && puesto.suenan ? [["H", "Drum 3"], ["P", "Drum 4"]].filter(([k]) => puesto.suenan[k]).map(([k, d]) => `${d}: ${puesto.suenan[k]}`).join(" · ") : "";
  const bt_ = (tmSel() || q).r.bat, faltan = puesto && puesto.golpes && puesto.en.includes("m") && puesto.desde == null && bt_ ? [...new Set(puesto.golpes.m.map((n) => n[1]))].filter((k) => ((bt_.off || {}).m || []).includes(k)) : [], nomM = (k) => (Controles.SONIDOS.find((x) => x[1] === k) || [k])[0].toString().toLowerCase();
  const conRem = puesto && puesto.golpes && !FL.rem && LB.find((b) => b.remate && b.nombre === puesto.nombre && JSON.stringify([b.remate.c, b.remate.m]) === JSON.stringify([puesto.golpes.c, puesto.golpes.m]));
  const prende = () => cam(() => { const y = tmSel(), o = (y || q).r; o.bat.off.m = o.bat.off.m.filter((k) => !faltan.includes(k)); y ? beatTm(q, y) : componBat(q); });
  return cadena(tarj("Probar beats de tu librería", 330, [fila(bt("◀", () => pone(FL.i - 1), {id: "li-", ariaLabel: "Beat anterior", disabled: !l.length}), bt("▶ Probar", () => pone(FL.i + 1), {id: "li+", className: "p", disabled: !l.length}), bt("🎲", () => pone(azar()), {ariaLabel: "Uno al azar", disabled: !l.length}), mut(`${l.length} de ${LB.length}`)), mut(puesto ? `Puesto: ${puesto.nombre}` : U.sel ? "Se pone en los compases elegidos." : "Se pone en toda la pista; un fill va al final de la escena."), puesto ? fila(bt("Quitar", () => cam(() => { const y = tmSel() || q; delete y.r.lib; tmSel() ? beatTm(q, tmSel()) : componBat(q); }), {title: "Vuelve al beat de la seed"}), conRem ? bt("Sacarle el remate", () => cam(() => { const y = tmSel(), o = y || q; o.r.lib = Object.assign({}, o.r.lib, {golpes: conRem.golpes, carriles: conRem.carriles}); y ? beatTm(q, y) : componBat(q); }), {id: "li-p", title: "Se puso con el remate que traía: lo deja puro"}) : "", faltan.length ? bt(`Prender ${faltan.map(nomM).join(" y ")}`, prende, {id: "li-m", title: "Este beat los usa en la MC-101 y los tienes apagados"}) : "") : "", pide ? mut(`Pide en la Circuit · ${pide}`) : "", LB.length ? "" : mut("Está vacía: suma los .json del editor de templates."), fila(suma)], 1, 60, L1),
    tarj("Filtrar", 660, [sel("Familia", FL.fam, [["", "Todo"], ["yantra", "Las familias A–J"], ["otros", "Tus loops y beats"], ...fams], (v) => x(v === "otros" || !v ? {fam: v} : {fam: v, mios: false})), sel("Tipo", FL.tipo, [["", "Todos"], ["beat", "Beats"], ...PARTES.filter(([k]) => FL.rem || k !== "entrada"), ["fill", "Fills"], ["top", "Tops"], ["rise", "Rises"], ["break", "Breaks"], ["intro", "Intros"]], (v) => x({tipo: v})), sel("Energía", FL.energia, [["", "Todas"], "baja", "media", "alta"], (v) => x({energia: v})), txt("Buscar", FL.q, (v) => x({q: v.toLowerCase()})), si("Solo míos", FL.mios, (v) => x(v ? {mios: v, fam: ""} : {mios: v})), si("Bombo psy", FL.psy, (v) => x({psy: v}), "Esconde los beats cuyo bombo no cae en las cuatro negras"), si("Con remates", !!FL.rem, (v) => x(v ? {rem: v} : {rem: v, tipo: FL.tipo === "entrada" ? "" : FL.tipo}), "Las familias vienen puras: los remates y fills los pone Yantra. Marcado, suma sus fills y entradas, y cada beat trae su remate en el segundo compás"), si("A negras", FL.negras, (v) => x({negras: v}), "Cambia su bombo por uno firme en negras"), sel("Suena en", FL.en, [["cm", "Las dos"], ["c", "Solo la Circuit"], ["m", "Solo la MC-101"]], (v) => x({en: v}))], 2, 72),
    l.length ? tarj("Los que calzan", 460, [el("div", {className: "lista", style: {maxHeight: "118px"}}, l.slice(0, 60).map((b, i) => el("div", {}, [miniB(b), el("span", {textContent: b.familia ? `${b.nombre} · energía ${b.nivel}` : `${b.nombre} · ${b.tipo} · ${b.energia}`}), bt("Poner", () => pone(i), {sel: !!puesto && puesto.nombre === b.nombre}), b.origen === "mio" ? bt("×", () => haz(async () => { LB = (await api("/api/estudio/beats/borrar", {id: b.id})).beats; todo(); }), {ariaLabel: "Borrar de la librería"}) : ""])))], 1, 60, L1) : "",
    tarj("Guardar lo que suena", 280, [mut(`${U.sel ? "Los compases elegidos" : "Los primeros dos compases"} (hasta dos) quedan como beat tuyo.`), txt("Nombre", U.libN || "", (v) => { U.libN = v; }, {maxLength: 40}), sel("Tipo", U.libT || "beat", [["beat", "Beat"], ["fill", "Fill"], ["break", "Break"], ["rise", "Rise"]], (v) => { U.libT = v; }), fila(bt("Guardar", () => haz(() => guardaLib(f)), {id: "li-g"}))], 1, 60));
}
async function guardaLib(f) {
  const a = (U.sel ? U.sel[0] : 0) * 96, C = {K: Array(32).fill(0), S: Array(32).fill(0), H: Array(32).fill(0), P: Array(32).fill(0)}, de = (n) => (n >= 128 ? {36: "K", 35: "K", 38: "S", 39: "S", 40: "S", 42: "H", 44: "H", 46: "H"}[n - 128] || "P" : {60: "K", 62: "S", 64: "H"}[n] || "P");
  for (const [t, n, v] of (V[`${U.esc}|${f.id}`] || {}).n || []) { const p = Math.round((t - a) / 6); if (p >= 0 && p < 32) C[de(n)][p] = Math.max(C[de(n)][p], v); }
  const e = S().energia; LB = (await api("/api/estudio/beats/guardar", {beat: {nombre: U.libN || `${S().nombre} ${D.tema.nombre}`.slice(0, 40), tipo: U.libT || "beat", energia: e < .4 ? "baja" : e < .75 ? "media" : "alta", fuente: "Yantra", bpm: D.tema.bpm, carriles: C}})).beats; di("Guardado en tu librería."); todo();
}

// ---- Mutar: variaciones, pinceles, armonizar y tarjetas ----
let AR = null;
const PINC = [["mutar", "Mutar", {}], ["densidad", "Más notas", {dir: "mas"}], ["densidad", "Menos notas", {dir: "menos"}], ["largos", "Más largas", {dir: "largas"}], ["largos", "Más cortas", {dir: "cortas"}], ["acentos", "Acentos en ciclo", {}]];
async function pincel(tipo, params) {
  const z = trozoEn((U.sel ? U.sel[0] : 0) * 96), a = U.sel ? U.sel[0] * 96 : z.ini, b = Math.min(U.sel ? (U.sel[1] + 1) * 96 : 1e9, z.ini + z.largo), L = NE.filter((n) => n.t >= z.ini && n.t < z.ini + z.largo); if (L.some((n) => n.rep)) return di("Esos compases repiten el patrón: elige los primeros, o crea un tramo ahí.", true);
  const r = await api("/api/estudio/pincel", {notas: L.map((n) => [n.t - z.ini, n.n, n.v, n.d]), compases: Math.max(1, z.largo / 96), tipo, zona: [a - z.ini, b - z.ini], seed: nueva(), params, tonica: T.casa.tonica, escala: T.casa.escala});
  cam(() => aplicaNotas(L, r.notas.map(([t, ...y]) => [t + z.ini, ...y])));
}
// Las diferencias entre lo que había y lo nuevo quedan como hechas a mano: lo que no cambió sigue siendo de la seed.
function aplicaNotas(antes, despues) {
  const k = (t, n, v, d) => [t, n, v, d].join(), hay = new Set(despues.map((x) => k(...x))), ya = new Set(), gen = new Set(antes.filter((n) => !n.h).map((n) => n.id)), usa = new Set();
  for (const n of antes) { if (hay.has(k(n.t, n.n, n.v, n.d))) { ya.add(k(n.t, n.n, n.v, n.d)); usa.add(n.id); } else quitaEd(n); }
  for (const [t, n, v, d] of despues) { if (ya.has(k(t, n, v, d))) continue; const p = Math.floor((t - trozoEn(t).ini) / 6); let id = String(p); if (usa.has(id)) id = `${p}_m${n}`; usa.add(id); ponEd({t, n, v, d, id, h: gen.has(id) ? 0 : 1}); }
}
function mutar(f, q, s, o) {
  const cuerpo = () => ({notas: o.base(), compases: o.comp, tonica: T.casa.tonica, escala: T.casa.escala}), otras = D.filas.filter((x) => x !== f && ["sec", "bajo", "otro"].includes(x.tipo)), des_ = AR && AR.k === U.esc + U.fila, para = otras.some((x) => x.id === U.arP) ? U.arP : (otras[0] || {}).id;
  const pone = (x) => cam(() => { const g = FI(para), i = Q(s, para); if (i && i.lock) throw new Error("esa pista tiene candado"); const y = suya(s, g); if (i) recordar(y); y.tm = []; fija(y, g, AR.comp, x.notas); });
  return [tarj("El mismo motivo, de otra forma", 260, [mut("Espejo, al revés, mitad y doble de velocidad, rotado, en eco, en otra escala…"), fila(bt("Ver variaciones", () => haz(async () => o.pone((await api("/api/estudio/variaciones", cuerpo())).candidatas)), {id: "va"}))], 1, 60, L1),
    tarj(`Pinceles ${U.sel ? "en los compases elegidos" : "en todo el patrón"}`, 340, [el("div", {className: "f"}, PINC.map(([t, n, p]) => bt(n, () => haz(() => pincel(t, p)), {disabled: q.lock}))), mut("Quedan como retoques tuyos encima de la seed. Cada toque da otra versión; ↶ Deshacer vuelve.")], 1, 60, L1),
    otras.length ? tarj("Armonizar: una voz para otra pista", des_ ? 640 : 280, [fila(bt(des_ ? "Otras voces" : "Buscar voces", () => haz(async () => { const c = cuerpo(); AR = {k: U.esc + U.fila, comp: o.comp, l: (await api("/api/estudio/armonizar", Object.assign(c, {seed: nueva().slice(0, 9)}))).candidatas}; todo(); }), {id: "ar"}), mut("para"), el("select", {id: "ar-p", style: {width: "auto"}, ariaLabel: "Pista que la toca", onchange: (ev) => { U.arP = ev.target.value; }}, opc(otras.map((x) => [x.id, x.nombre]), para))), des_ ? el("div", {className: "cands una"}, AR.l.map((x, i) => el("button", {type: "button", className: "cand", id: "ar" + i, onclick: () => pone(x)}, [x.nombre, miniatura(x.notas, AR.comp, colorDe(FI(para)))]))) : mut("Octavas, terceras, quintas, contrapunto, bajos y pedal, desde lo que suena aquí.")], 1, 60, L1) : "", ...tarjetas(q, s)];
}
function tarjetas(q, s) {
  const l = q.tarjetas || [], i = Math.min(U.tj || 0, l.length - 1), t = l[i], x = (o, k) => cam(() => Object.assign(q.tarjetas[i], o), "tj" + k), pr = (k, v) => cam(() => { const p = q.tarjetas[i].params; if (v === null || v === 0 || v === false) delete p[k]; else p[k] = v; }, "tp" + k), P = (t || {}).params || {};
  const mas = bt("+ Tarjeta", () => cam(() => { q.tarjetas = [...l, {id: "t" + uid().slice(-6), nombre: `Tarjeta ${l.length + 1}`, desde: U.sel ? U.sel[0] * 96 : 0, hasta: (U.sel ? U.sel[1] + 1 : s.compases) * 96, on: true, seed: azar(), periodo: 1, tiempos: true, params: {notas: .5, ritmo: .3}}]; U.tj = l.length; }), {id: "tj+"});
  if (!t) return [tarj("Tarjetas", 290, [mut("Una tarjeta varía un trozo al sonar, sin tocar la secuencia: se prende, se apaga y se quita cuando quieras."), fila(mas)], 1, 60, L1)];
  const pc = (n, k) => des(n, Math.round((P[k] || 0) * 100), 100, (v) => pr(k, v / 100));
  return [tarj("Tarjetas: varían sin tocar la secuencia", 760, [fila(...l.map((y, j) => chip(`${y.on === false ? "○" : "●"} ${y.nombre}`, j === i, () => { U.tj = j; todo(); })), mas), rot("Zona", [mut(`${nl(Math.round((t.hasta - t.desde) / 6))} desde el ${Math.floor(t.desde / 96) + 1}`), U.sel ? bt("Aquí", () => x({desde: U.sel[0] * 96, hasta: (U.sel[1] + 1) * 96}, "z"), {title: "En los compases elegidos"}) : ""]), fila(bt(t.on === false ? "Prender" : "Apagar", () => x({on: t.on === false}, "on")), bt("Otra seed", () => x({seed: azar()}, "se")), bt("Quitar", () => cam(() => { q.tarjetas = l.filter((y) => y !== t); }))), sel("Se repite", t.periodo ?? 1, [[1, "Cada compás"], [2, "Cada 2"], [4, "Cada 4"], [0, "Nunca igual"]], (v) => x({periodo: v}, "pe")),
    pc("Notas", "notas"), pc("Ritmo", "ritmo"), pc("Octava", "octava"), pc("Largos", "largos"), num("Grados", P.transponer || 0, -14, 14, (v) => pr("transponer", v)), num("Rotar", P.rotar || 0, -32, 32, (v) => pr("rotar", v), "Pasos"), si("Al revés", P.reves, (v) => pr("reves", v)), si("Cuida los tiempos", t.tiempos !== false, (v) => x({tiempos: v}, "ti"), "Lo que cae en cada negra no se mueve")], 3, 74)];
}

// ---- Un fin de frase distinto en un punto ----
function finAqui(f, q, s, c) {
  const ps = []; if (c.donde === "frase") for (let k = c.frase; k < s.compases; k += c.frase) ps.push(k); ps.push(s.compases); const k = ps.includes(U.fin) ? U.fin : ps[ps.length - 1], z = (q.fines || {})[k] || {modo: "auto"}, pone = (o) => cam(() => { q.fines = Object.assign({}, q.fines); if (o.modo === "auto") delete q.fines[k]; else q.fines[k] = o; }, "fin" + k), y = (n, v) => pone(Object.assign({}, z, {[n]: v})), va = (n) => z[n] ?? c[n], pro = z.modo === "propio";
  return tarj(`Solo en uno (${s.nombre})`, pro ? 560 : 330, [el("div", {className: "f"}, ps.map((x) => chip(`${(q.fines || {})[x] ? "◆ " : ""}c ${x}`, x === k, () => { U.fin = x; todo(); }, {title: `El que termina en el compás ${x}`}))), sel("Ahí", z.modo, [["auto", "Como los demás"], ["sin", "Nada: suena lo escrito"], ["propio", "Distinto"]], (v) => pone(v === "propio" ? {modo: v, seed: nueva().slice(0, 9)} : {modo: v})),
    ...(pro ? [fila(bt("Otra variante", () => y("seed", nueva().slice(0, 9)))), sel("Resuelve a", va("resolver"), [["", "No resuelve"], ["tonica", "La tónica"], ["raiz", "La raíz"], ["quinta", "La quinta"], ["tension", "Tensión (♭2)"]], (v) => y("resolver", v)), sel("Cómo llega", va("llegada"), [["directo", "Directo"], ["arriba", "Desde arriba"], ["abajo", "Desde abajo"], ["octava", "Cae una octava"]], (v) => y("llegada", v)), des("Adornos", Math.round(va("adornos") * 100), 100, (v) => y("adornos", v / 100)), des("Trino", Math.round(va("trino") * 100), 100, (v) => y("trino", v / 100)), si("Remata", va("remate"), (v) => y("remate", v))] : [])], pro ? 2 : 1, 76);
}

// ---- Samples de la Raspberry y otros kits ----
let MU = null; const pideMu = () => haz(async () => { MU = MU || {muestras: []}; MU = await api("/api/estudio/muestras"); todo(); });
const PAP = [["bombo", "Bombo"], ["caja", "Caja"], ["hat", "Hat"], ["capa", "Perc"], ["fx", "FX"]];
function pgSonidos(f, q, s, p) {
  if (p.tipo !== "samples") { const l = p.filas || [], x = (i, o) => cam(() => { p.filas = l.map((y, j) => (j === i ? Object.assign({}, y, o) : y)); }, "kf" + i); return cadena(...l.map((y, i) => tarj(y.nombre, 220, [txt("Nombre", y.nombre, (v) => v && x(i, {nombre: v}), {maxLength: 24}), num("Nota", y.nota, 0, 127, (v) => x(i, {nota: v})), sel("Papel", y.papel || "", [["", "—"], ...PAP], (v) => x(i, {papel: v})), fila(bt("Quitar", () => cam(() => { p.filas = l.filter((_, j) => j !== i); }), {disabled: l.length < 2}))], 1, 58)), l.length < 16 ? fila(bt("+ Sonido", () => cam(() => { p.filas = [...l, {nombre: `Sonido ${l.length + 1}`, nota: Math.min(127, 36 + l.length), papel: ""}]; }))) : ""); }
  if (!MU) { pideMu(); return mut("Leyendo los samples…"); }
  const l = p.slots || [], x = (i, o) => cam(() => { p.slots = l.map((y, j) => (j === i ? Object.assign({}, y, o) : y)); }, "sl" + i), a = (MU.estado || {}).ajustes || {}, dac = (o) => haz(async () => { MU.estado = (await api("/api/estudio/dac", Object.assign({}, a, o))).estado; todo(); }), err = (MU.estado || {}).disponible;
  const sube = subeArchivo("Subir .wav", ".wav,audio/wav", async (w) => { const r = await crudo(`/api/estudio/muestra/subir?nombre=${encodeURIComponent(w.name)}`, w); MU.muestras = r.muestras; if (l.length < 8) cam(() => { p.slots = [...(p.slots || []), {muestra: r.nombre, papel: "fx", lado: "ambos"}]; }); else todo(); }, true);
  return cadena(...l.map((y, i) => tarj(`Sample ${i + 1}`, 250, [sel("Sample", y.muestra, [["", "Elige…"], ...MU.muestras.map((m) => [m.nombre, `${m.nombre}${m.segundos ? ` · ${m.segundos} s` : ""}`])], (v) => x(i, {muestra: v})), sel("Papel", y.papel, [...PAP, ["rise", "Rise"], ["otro", "Otro"]], (v) => x(i, {papel: v})), sel("Sale por", y.lado, [["ambos", "Los dos lados"], ["izq", "Izquierda"], ["der", "Derecha"]], (v) => x(i, {lado: v})), fila(bt("▶", () => haz(() => api("/api/estudio/muestra/probar", {nombre: y.muestra, lado: y.lado})), {disabled: !y.muestra, ariaLabel: "Oírlo"}), bt("Quitar", () => cam(() => { p.slots = l.filter((_, j) => j !== i); })))], 1, 62)),
    tarj("Tus samples", 260, [mut(l.length ? "Cada sample es un carril de la pista: dibuja ahí cuándo suena." : "Agrega un sample y aparece su carril en la pista."), fila(l.length < 8 ? bt("+ Sample", () => cam(() => { p.slots = [...l, {muestra: "", papel: "fx", lado: "ambos"}]; }), {id: "sl+"}) : "", sube)], 1, 60, L1),
    tarj("Salida de audio de la Raspberry", 320, [typeof err === "string" && err ? mut(err) : "", sel("Por", a.dispositivo || "", [["", "La de siempre"], ...(MU.dispositivos || []).map((d) => [d.id, d.nombre])], (v) => dac({dispositivo: v})), des("Volumen", Math.round((a.volumen ?? .9) * 100), 100, (v) => dac({volumen: v / 100})), num("Compensa, ms", a.compensa_ms ?? 0, -200, 200, (v) => dac({compensa_ms: v}), "Si los samples llegan tarde contra las máquinas, súbelo")], 1, 92));
}

// ---- Pedal Zoom y delay de la Circuit ----
function pedal(o, titulo, nada) {
  const c = Controles.listaDe("/api/stomp"), g = (Controles.listaDe("/api/config") || {}).stomp || {}, st = o.stomp || {}; let mios = []; try { mios = JSON.parse(g.presets || "[]").map((x) => ({nombre: x.nombre || "Mío", modo: x.modo, patch: x.patch, cadena: x.cadena})); } catch (e) { /* sin guardados */ }
  const l = [...mios, ...(c.sets || []).map((x) => ({nombre: `${x.tipo} · ${x.nombre}`, modo: "cadena", cadena: x.cadena}))], ya = st.modo === "patch" ? "#" : st.modo ? st.nombre || "La puesta" : "", con = ((c.estado || {}).conectado);
  const pone = (v) => cam(() => { if (!v) delete o.stomp; else if (v === "#") o.stomp = {modo: "patch", patch: st.patch || 1}; else { const x = l.find((y) => y.nombre === v); if (x) o.stomp = x.modo === "patch" ? {modo: "patch", patch: x.patch || 1} : {modo: "cadena", nombre: x.nombre, cadena: x.cadena}; } });
  return tarj(titulo, 300, [sel("Efectos", ya, [["", nada], ["#", "Un patch guardado en el pedal"], ...(ya && ya !== "#" && !l.some((x) => x.nombre === ya) ? [[ya, ya]] : []), ...l.map((x) => [x.nombre, x.nombre])], pone), st.modo === "patch" ? num("Patch", st.patch, 1, 50, (v) => cam(() => { o.stomp = {modo: "patch", patch: v}; }, "pedal")) : "", mut(st.modo === "cadena" ? "Armar una cadena toma un par de segundos. Para cambios al vuelo, usa patches guardados." : con ? "El pedal está conectado." : "El pedal no está conectado ahora.")], 1, 60);
}
const RAT = ["1:1", "4:3", "3:4", "3:2", "2:3", "2:1", "1:2", "3:1", "1:3", "4:1", "1:4", "1:apagado", "apagado:1"], FIGS = [["n1_16", "1/16"], ["n1_16p", "1/16 con puntillo"], ["n1_8", "1/8"], ["n1_8p", "1/8 con puntillo"], ["n1_4", "1/4"]], FD = ["delay_feedback", "delay_width", "delay_ratio", "delay_slew", "delay_s1", "delay_s2"];
function delay(t, presets) {
  const ya = () => api("/api/estudio/delay", Object.assign({delay: t.delay || "", delay_figura: t.delay_figura || ""}, Object.fromEntries(FD.map((k) => [k, t[k] ?? -1])))).catch(() => {}), x = (o, k) => { cam(() => Object.assign(t, o), "dl" + k); ya(); }, d = (k, n) => des(n, t[k] ?? -1, 127, (v) => x({[k]: v}, k), "", -1, "A la izquierda del todo: no lo toca");
  return tarj("Delay de la Circuit", 540, [sel("Preset", t.delay || "", [["", "No lo toca"], ...presets], (v) => x(Object.assign({delay: v, delay_figura: ""}, Object.fromEntries(FD.slice(0, 4).map((k) => [k, -1]))), "p")), sel("Figura", t.delay_figura || "", [["", "La del preset"], ...FIGS], (v) => x({delay_figura: v}, "f")), sel("Izq : der", t.delay_ratio ?? -1, [[-1, "Lo del preset"], ...RAT.map((r, i) => [i, r])], (v) => x({delay_ratio: v}, "r")), d("delay_feedback", "Repite"), d("delay_width", "Ancho"), d("delay_slew", "Slew"), d("delay_s1", "Envío Synth 1"), d("delay_s2", "Envío Synth 2")], 2, 90);
}

// ---- Traer una secuencia de otro tema ----
async function traerDe(f) {
  const H = Paneles.hoja, temas = (await api("/api/estudio/temas")).temas || [], lista = el("div", {className: "lista"}, temas.map((x) => el("div", {}, [el("span", {textContent: `${x.nombre || x.archivo} · ${x.bpm} BPM · ${x.tonica}`}), bt("Ver", () => haz(() => ver(x)))])));
  const ver = async (x) => {
    const o = await api("/api/obra/otro?archivo=" + encodeURIComponent(x.archivo)), fs = o.filas.filter((g) => g.tipo === f.tipo || ["sec", "bajo", "otro"].includes(g.tipo) && ["sec", "bajo", "otro"].includes(f.tipo));
    const pone = (id) => { Paneles.cierra(); cam(() => { const s = S(), ya = sid(s, f.id) && Q(s, f.id), q = cl(o.secs[id]), i = uid(); if (ya && ya.lock) throw new Error("esta pista tiene candado"); q.lock = false; if (ya) q.hist = [cl({r: ya.r, tm: ya.tm, ed: ya.ed, fijo: ya.fijo, cuando: Date.now()})]; if (q.fijo && q.fijo.contexto && !golpesDe(f)) q.fijo.contexto = Object.assign({}, q.fijo.contexto); T.secs[i] = q; if (s.madre) s.propias = [...new Set([...(s.propias || []), f.id])]; s.q[f.id] = i; s.on[f.id] = true; U.sel = null; }); di(`Traída de «${x.nombre}», ya en ${D.tema.tonica}. Lo de antes está en Seeds → Lo que ya sonó.`); };
    H(el("h2", {textContent: `De «${x.nombre}» a ${f.nombre}`}), mut("Llega con sus tramos, retoques y curvas, en la tonalidad de este tema."), el("div", {className: "lista"}, o.escenas.filter((e) => fs.some((g) => e.q[g.id])).map((e) => el("div", {}, [el("span", {textContent: `${e.nombre} · ${e.compases} c`}), ...fs.filter((g) => e.q[g.id]).map((g) => bt(g.nombre, () => pone(e.q[g.id])))]))), fila(bt("Volver", () => haz(() => traerDe(f))), bt("Cerrar", Paneles.cierra)));
  };
  H(el("h2", {textContent: `Traer a ${f.nombre} desde otro tema`}), temas.length ? lista : mut("No hay otros temas guardados."), fila(bt("Cerrar", Paneles.cierra)));
}

// ---- Ajustes de la Raspberry ----
let AJ = "tiempos", vig = null;
async function ajustes(p) {
  AJ = p || AJ; clearInterval(vig); const cu = el("div", {id: "aj", style: {minHeight: "240px"}}), tabs = [["tiempos", "Tiempos entre máquinas"], ["circuit", "Patches de la Circuit"], ["midis", "Biblioteca de MIDIs"], ["delay", "Figuras del delay"], ["todo", "Conexiones, actualizar y lo demás"]];
  Paneles.hoja(el("h2", {textContent: "Ajustes"}), el("div", {className: "pags"}, tabs.map(([k, n]) => bt(n, () => haz(() => ajustes(k)), {sel: k === AJ, id: "aj-" + k}))), cu, fila(bt("Cerrar", Paneles.cierra)));
  const d = $("hoja"); d.onclose = () => { clearInterval(vig); d.replaceChildren(); };
  if (AJ === "todo") return cu.append(el("iframe", {src: "/?app#ajustes", title: "Ajustes de Yantra", style: {width: "100%", height: "66vh", border: "0", background: "#0b0a14"}}));
  if (AJ === "tiempos") return tiempos(cu);
  if (AJ === "circuit") { const r = await api("/api/patches_circuit"), n = (r.nombres || []).filter(Boolean).length; return cu.append(el("p", {textContent: n ? `Yantra conoce los nombres de ${n} patches de tu Circuit.` : "Yantra todavía no conoce los nombres de tus patches."}), subeArchivo("Subir el pack (.circuittrackspack)", ".circuittrackspack,.zip", async (a) => { await crudo("/api/patches_circuit/subir", a); di("Pack leído."); await ajustes(); }), el("p", {className: "mut", textContent: "Sácalo de Novation Components. Para leerlos directo desde la Circuit, usa la última pestaña."})); }
  if (AJ === "midis") { const R = (await api("/api/biblioteca")).resumen || {}; return cu.append(el("p", {textContent: R.total ? `Hay ${R.total} clips en tu biblioteca.` : "La biblioteca está vacía."}), subeArchivo("Subir biblioteca.json", ".json", async (a) => { await crudo("/api/biblioteca/subir", await a.text(), true); di("Biblioteca guardada."); await ajustes(); }), el("p", {className: "mut", textContent: "La arma herramientas/biblioteca_midi.py en tu PC con tus packs."})); }
  const c = await api("/api/config"); cu.append(el("p", {className: "mut", textContent: "Novation no publica qué número es cada figura del delay. Búscalo de oído una vez (0 a 35) y queda para siempre; −1 es «no lo sé»."}), el("div", {style: {"--r": "150px", maxWidth: "360px"}}, FIGS.map(([k, n]) => num(n, (c.delay_sync || {})[k] ?? -1, -1, 35, (v) => haz(async () => { const g = await api("/api/config"); g.delay_sync = Object.assign({}, g.delay_sync, {[k]: v}); await api("/api/config", g); di("Guardado."); })))));
}
async function tiempos(cu) {
  const r = await api("/api/tiempos"), est_ = el("p", {className: "mut"}), aj = Object.assign({}, r.ajuste), tx = (v) => `${v > 0 ? "+" : ""}${v} ms`;
  const dice = (x) => { est_.textContent = !x.aparte ? "El MIDI va en el mismo proceso que lo demás: reinicia Yantra para usar el reloj nuevo." : x.temblor_ms == null ? "Sin reloj todavía: dale Play a la Circuit para medir." : `${x.bpm ? x.bpm + " BPM · " : ""}el reloj que llega tiembla ${(+x.temblor_ms).toFixed(2)} ms · ${x.tarde ? `${x.tarde} pulsos tarde desde que se prendió` : "ningún pulso tarde"}`; }; dice(r);
  const manda = (k, v, o) => haz(async () => { if (v) aj[k] = v; else delete aj[k]; o.textContent = tx(v); await api("/api/tiempos", {ajuste: aj}); });
  cu.append(el("p", {textContent: "Cada máquina tarda distinto en sonar desde que le llega la nota. Deja en loop un compás donde dos máquinas golpeen juntas y mueve la que suena antes hacia la derecha, hasta que se oiga un solo golpe."}), est_,
    el("div", {style: {"--r": "150px", maxWidth: "620px"}}, r.salidas.map((k) => { const o = el("output", {textContent: tx(aj[k] || 0)}), i = el("input", {type: "range", min: -40, max: 40, step: .5, value: aj[k] || 0, id: "ti-" + k.replace(/\W/g, ""), ariaLabel: `Ajuste de ${k}`, oninput: () => { o.textContent = tx(+i.value); }, onchange: () => manda(k, +i.value, o)}); return el("div", {className: "fi", style: {gridTemplateColumns: "150px minmax(0,1fr) 70px 60px"}}, [el("span", {textContent: k}), i, o, bt("0", () => { i.value = 0; manda(k, 0, o); }, {ariaLabel: `${k} sin ajuste`})]); })), r.salidas.length ? "" : mut("No hay máquinas configuradas."), el("p", {className: "mut", textContent: "Se escucha al momento y vale para todos tus temas y para el celular."}));
  vig = setInterval(() => api("/api/tiempos").then(dice).catch(() => {}), 1000);
}
return {tocar: pgTocar, pg: {lib: pgLib, sonidos: pgSonidos}, perillas, botonPerillas, mira, mutar, finAqui, pedal, delay, traerDe, ajustes, ponLib, pincel, perilla, estado: () => ({TE, RE, LB})};
})();
