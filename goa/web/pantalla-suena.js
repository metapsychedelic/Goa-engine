// Una pantalla · tocar: en las máquinas (el reproductor de Yantra, al pulso de la Circuit) o aquí, con sintes de prueba.
"use strict";
let pos = null, est = null, tic = null, web = null;
const maq = () => U.sal === "maq";
function rangoLoop() {
  const s = S(), a = inicio(s);
  if (U.cambio) { const f = a + s.compases, n = T.escenas[idx(s) + 1]; return [Math.max(0, f - Math.min(4, s.compases)), f + Math.min(4, n ? n.compases : 0)]; }
  if (U.modo === "tema") return U.loop ? Linea.rango() : null;
  const [x, y] = brazo(s); return U.loop ? [a + x, a + y + 1] : null;
}
function ponLoop(salta) {
  $("loop").ariaPressed = String(U.loop);
  if (web) return web.cambio(salta);
  if (maq() && est && est.activo) { const l = rangoLoop(); api("/api/obra/ir", {loop: l, saltar: !l && U.modo === "escena" && salta ? inicio() : undefined}).then((e) => { est = e; }).catch((e) => di(e.message, true)); }
}
async function toca() {
  if (!T) return;
  if (!maq()) return web ? paraWeb() : tocaWeb();
  if (est && est.activo && U.tocando) { U.tocando = false; U.cambio = false; est = await api("/api/estudio/modo", {activo: false}); clearInterval(tic); tic = null; pos = null; di("En pausa: vuelve el modo de siempre de Yantra."); return boton_(); }
  const l = rangoLoop(); est = await api("/api/obra/ir", {loop: l, saltar: l ? undefined : U.modo === "tema" ? U.desde ?? inicio() : undefined, sonar: true}); U.tocando = true; boton_(); sigue();
  di(est.reloj ? "Sonando en las máquinas." : "Listo. Dale Play en la Circuit: ella lleva el pulso.");
}
const boton_ = () => { $("play").textContent = (maq() ? U.tocando : web) ? "■ Parar" : "▶ Tocar"; };
function sigue() {
  if (tic) return; let n = 0;
  tic = setInterval(async () => { if (document.hidden && n++ % 8) return; try { est = await api("/api/estudio/estado"); est.en = performance.now(); Mas.mira(est); Conversa.mira(est.conv); if (!est.activo) { U.tocando = false; clearInterval(tic); tic = null; pos = null; boton_(); pinta(); } else pasoRecorrido(); } catch (e) { /* un momento sin servidor */ } }, 280);
}
function donde(compas) { let a = 0; for (const e of T.escenas) { if (compas < a + e.compases) return {id: e.id, t: (compas - a) * 96}; a += e.compases; } return null; }
function textoReloj() { const s = pos && T.escenas.find((x) => x.id === pos.id); return s ? `${s.nombre} · ${Math.floor(pos.t / 96) + 1}.${(Math.floor(pos.t / 24) & 3) + 1} de ${s.compases}` : `${D.tema.bpm} BPM · ${D.tema.tonica}`; }
function cuadro() {
  requestAnimationFrame(cuadro); if (!T || document.hidden) return; let p = null;
  if (web) p = web.pos(); else if (est && est.activo && est.corriendo && U.tocando) p = donde(est.compas + Math.min(.6, (performance.now() - (est.en || 0)) / 1000 * (est.bpm || D.tema.bpm) / 240));
  if (!p && !pos) return; pos = p; $("reloj").textContent = textoReloj(); Conversa.cursor(pos);
  if (pos && pos.id === U.esc && !G && !U.sel && U.que !== "bloque") { const b = pos.t / 96; if (b < U.b0 || b >= U.b0 + U.vb) U.b0 = lim(Math.floor(b / U.vb) * U.vb, 0, S().compases - U.vb); }
  pinta();
}
requestAnimationFrame(cuadro);

// ---- Escuchar y recorrer los cambios ----
function escuchaVuelta() { U.cambio = !U.cambio; U.rec = null; if (!U.cambio) { ponLoop(); return todo(); } if (maq() ? U.tocando : web) ponLoop(true); else toca().catch((e) => di(e.message, true)); todo(); }
function recorrer() { U.rec = {i: 0, ult: -1, v: 0}; U.cambio = true; abre(T.escenas[0].id, "cambio"); if (maq() ? U.tocando : web) ponLoop(true); else toca().catch((e) => di(e.message, true)); di("Cada cambio suena dos veces y pasa al siguiente. «Dejar de repetir» lo detiene."); }
function pasoRecorrido(c = est && est.compas) {
  if (!U.rec || !U.cambio || c == null) return; if (c < U.rec.ult - .5) U.rec.v++; U.rec.ult = c; if (U.rec.v < 2) return;
  U.rec.v = 0; U.rec.i++; U.rec.ult = -1; if (U.rec.i >= T.escenas.length - 1) { U.rec = null; U.cambio = false; ponLoop(); todo(); return di("Recorridos todos los cambios."); }
  abre(T.escenas[U.rec.i].id, "cambio");
}

// ---- Aquí mismo: sintes de prueba, para componer sin las máquinas prendidas ----
function tocaWeb() {
  const X = new (window.AudioContext || window.webkitAudioContext)(), mas = X.createGain(), co = X.createDynamicsCompressor(); mas.gain.value = .42; mas.connect(co).connect(X.destination);
  const ru = X.createBuffer(1, X.sampleRate, X.sampleRate), rd = ru.getChannelData(0); for (let i = 0; i < rd.length; i++) rd[i] = Math.random() * 2 - 1;
  const w = {X, mas, ru, c: 0, t0: 0, cola: [], hz: (m) => 440 * 2 ** ((m - 69) / 12)}; const l0 = rangoLoop(); let tk = (l0 ? l0[0] : (U.modo === "tema" ? U.desde : null) ?? inicio()) * 96, prox = X.currentTime + .08, ult = null, idxs = new Map();
  const lista = (e, f) => { const v = V[`${e.id}|${f.id}`]; if (!v) return []; let m = idxs.get(v); if (!m) { m = new Map(); for (const n of v.n) { if (!m.has(n[0])) m.set(n[0], []); m.get(n[0]).push(n); } idxs.set(v, m); } return m; };
  const turno = () => {
    const seg = 60 / D.tema.bpm / 24; if (prox < X.currentTime - .3) prox = X.currentTime + .05;
    while (prox < X.currentTime + .14) {
      const l = rangoLoop(), fin = l ? l[1] * 96 : total() * 96; if (tk >= fin || (l && tk < l[0] * 96)) { tk = l ? l[0] * 96 : 0; if (U.rec) w.v = (w.v || 0) + 1; }
      const p = donde(tk / 96); if (p) { p.t = Math.round(p.t); const e = T.escenas.find((x) => x.id === p.id), solo = D.pistas.some((x) => x.solo); for (const f of D.filas) { const pi = pistaDe(f); if (f.tipo === "looper" || pi.mute || (solo && !pi.solo)) continue; const m = lista(e, f); if (m.get) for (const n of m.get(p.t) || []) voz(w, f, n, prox, seg); } w.cola.push([prox, p]); }
      tk++; prox += seg; if (U.rec) pasoRecorrido(tk / 96);
    }
  };
  w.cambio = (salta) => { const l = rangoLoop(); if (salta && !(l && tk >= l[0] * 96 && tk < l[1] * 96)) tk = (l ? l[0] : inicio()) * 96; };
  w.salta = (c) => { tk = c * 96; w.cola.length = 0; };
  w.pos = () => { while (w.cola.length && w.cola[0][0] <= X.currentTime) ult = w.cola.shift()[1]; return ult; }; w.t = setInterval(turno, 30); web = w; boton_(); di("Sonando aquí con sintes de prueba: así caen las notas, no así suenan tus máquinas.");
}
function paraWeb() { clearInterval(web.t); web.X.close(); web = null; pos = null; U.cambio = false; U.rec = null; boton_(); todo(); }
function voz(w, f, [, n, v, d], at, seg) {
  const {X, mas} = w, g = X.createGain(), a = v / 127, r = (t, h, dur, vol) => { const s = X.createBufferSource(), fl = X.createBiquadFilter(); s.buffer = w.ru; fl.type = t; fl.frequency.value = h; g.gain.setValueAtTime(vol * a, at); g.gain.exponentialRampToValueAtTime(.001, at + dur); s.connect(fl).connect(g).connect(mas); s.start(at, Math.random() * .5, dur + .05); };
  if (golpesDe(f)) { const m = n % 128; if (n === 60 || n === 128 + 36 || m === 36 && f.tipo === "golpes") { const o = X.createOscillator(); o.frequency.setValueAtTime(170, at); o.frequency.exponentialRampToValueAtTime(46, at + .09); g.gain.setValueAtTime(.95 * a, at); g.gain.exponentialRampToValueAtTime(.001, at + .24); o.connect(g).connect(mas); o.start(at); o.stop(at + .26); } else if (n === 62 || [128 + 37, 128 + 38, 128 + 39].includes(n)) r("bandpass", 1900, .13, .55); else if (n === 65 || n === 128 + 46) r("highpass", 7500, .2, .22); else if (n === 128 + 49 || n === 128 + 51) r("highpass", 5500, .8, .22); else if ([128 + 41, 128 + 45, 128 + 48].includes(n)) { const o = X.createOscillator(); o.frequency.setValueAtTime(90 + (m - 40) * 14, at); o.frequency.exponentialRampToValueAtTime(60, at + .18); g.gain.setValueAtTime(.5 * a, at); g.gain.exponentialRampToValueAtTime(.001, at + .2); o.connect(g).connect(mas); o.start(at); o.stop(at + .22); } else r("highpass", 8500, .045, .28); return; }
  const o = X.createOscillator(), fl = X.createBiquadFilter(), pad = f.tipo === "pads", bajo = f.tipo === "bajo", dur = Math.max(.04, d * seg); o.type = pad || bajo ? "sawtooth" : ["sawtooth", "square", "triangle"][D.filas.indexOf(f) % 3]; o.frequency.value = w.hz(n); fl.type = "lowpass"; const c = pad ? 900 : bajo ? 700 : 2400; fl.frequency.setValueAtTime(c * (1 + a), at); fl.frequency.exponentialRampToValueAtTime(c * .5, at + Math.min(.4, dur)); fl.Q.value = pad ? 1 : 5;
  const vol = (pad ? .07 : bajo ? .34 : .15) * (.3 + .7 * a); g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(vol, at + (pad ? .15 : .004)); g.gain.setValueAtTime(vol, at + dur); g.gain.linearRampToValueAtTime(0, at + dur + (pad ? .3 : .03)); o.connect(fl).connect(g).connect(mas); o.start(at); o.stop(at + dur + .35);
}
function sonarNota(n) { const p = FI().tipo === "bat" ? (n.s >= 128 ? FI().m : FI().c) : U.fila; if (web) voz(web, FI(), [0, n.s, 100, 12], web.X.currentTime + .01, .02); else if (maq()) api("/api/estudio/nota", {pista: p, nota: n.s % 128, vel: 100}).catch(() => {}); }

$("play").onclick = () => toca().catch((e) => di(e.message, true));
$("m-escena").onclick = () => { U.modo = "escena"; U.cambio = false; ponLoop(true); todo(); };
$("m-tema").onclick = () => { U.modo = "tema"; U.cambio = false; ponLoop(); todo(); };
$("loop").onclick = () => { U.loop = !U.loop; ponLoop(); todo(); if (U.loop && U.modo === "tema" && !Linea.rango()) di("Arrastra en la barra de arriba, bajo los números, para elegir qué se repite."); };
$("salida").onchange = (ev) => { if (web) paraWeb(); U.sal = ev.target.value; localStorage.setItem("yantra-sale", U.sal); boton_(); todo(); };
// Si el Modo Estudio ya estaba prendido, se sigue desde el comienzo.
addEventListener("load", async () => { try { est = await api("/api/estudio/estado"); if (est.activo && maq()) { U.tocando = true; boton_(); sigue(); } } catch (e) { /* sin servidor */ } });
