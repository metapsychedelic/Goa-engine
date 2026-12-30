// El molde: un compás escrito a mano para los 4 sonidos de la Circuit, y capas que lo visten a lo largo del patrón.
// Funciones puras; las prueba pruebas/molde.js.
//
// La regla: LO ESCRITO NO SE BORRA NI SE MUEVE. Una capa solo suma golpes o cambia la fuerza del hat. Con todas
// apagadas suena el molde tal cual. Cada capa tiene su seed: cambiar una no toca a las otras.
"use strict";
(function (raiz) {
  const B = typeof module !== "undefined" ? require("./baterista.js") : raiz.Baterista, R = typeof module !== "undefined" ? require("./ritmo.js") : raiz.Ritmo;
  const h = (...k) => R.azar(...k), entre = (x, a, b) => Math.max(a, Math.min(b, x));
  // Cada paso: 0 nada, 1 suave, 2 normal, 3 fuerte.
  const FUERZA = {0: 0, 1: 46, 2: 92, 3: 116}, VOCES = ["c:60", "c:62", "c:64", "c:65"], BOMBO = VOCES[0], CAJA = VOCES[1], HAT = VOCES[2], ABIERTO = VOCES[3];
  const VACIO = "0".repeat(16);
  const MOLDES = {
    clasico: ["Clásico", {[BOMBO]: "3000300030003000", [CAJA]: "0000300000003000", [HAT]: "2222222222222222", [ABIERTO]: "0020002000200020"}],
    vacio: ["Vacío", Object.fromEntries(VOCES.map((v) => [v, VACIO]))]};
  const CAPAS = ["acentos", "ghosts", "mc", "bombo"];
  const DONDE = [["contra", "A contratiempo"], ["negras", "En las negras"], ["abierto", "Con el abierto"], ["tres", "Cada 3 pasos"], ["seed", "Los elige la seed"]];
  // Dónde suenan los ghosts. La fuerza es un % de tu golpe de caja: siempre quedan por debajo.
  const VOZ_GHOST = [["c:62", "Caja de la Circuit"], ["m:38", "Caja de la MC-101"], ["m:37", "Rim de la MC-101"]], TOPE_GHOST = 80;
  const vozGhost = (m) => (m.capas.ghosts.on && VOZ_GHOST.some((x) => x[0] === m.capas.ghosts.voz) ? m.capas.ghosts.voz : "c:62");
  const nuevaSeed = (al = Math.random) => Math.floor(al() * 0xffffff).toString(16).toUpperCase().padStart(6, "0");
  const nuevo = (cual = "clasico", al) => ({on: true, pasos: Object.assign({}, MOLDES[cual][1]), cada: 4, capas: {
    acentos: {on: false, n: 60, donde: "contra", seed: nuevaSeed(al)}, ghosts: {on: false, n: 40, ex: 50, fuerza: 40, voz: "c:62", solo: false, seed: nuevaSeed(al)},
    mc: {on: false, seed: nuevaSeed(al)}, bombo: {on: false, n: 30, seed: nuevaSeed(al)}}});
  const fila = (m, voz) => { const t = String((m.pasos || {})[voz] || ""); return [...Array(16).keys()].map((i) => (/[0-3]/.test(t[i] || "") ? +t[i] : 0)); };
  // Otra seed para las capas sin candado.
  const otra = (m, al) => { for (const k of CAPAS) if (!m.capas[k].lock) m.capas[k].seed = nuevaSeed(al); };

  // Lo que las capas de la MC-101 toman como guía: el abierto marca; caja, bombo y hats fuertes fuera del tiempo acompañan.
  function guiaDe(m) {
    const f = Object.fromEntries(VOCES.map((v) => [v, fila(m, v)])), g = Array(16).fill(0);
    for (let p = 0; p < 16; p++) {
      if (f[ABIERTO][p]) g[p] = 9; else if (p % 4 && (f[CAJA][p] || f[BOMBO][p] || f[HAT][p] === 3)) g[p] = 6;
    }
    return g.some(Boolean) ? g : [...Array(16).keys()].map((p) => (p % 4 === 2 ? 6 : 0));
  }
  const ROL_MC = {hat: "acompana", shaker: "llano", capa: "acento", ride: "acento", perc: "acompana", perc2: "contesta", tom: "contesta", pandereta: "contesta", fx: "adorno"};

  // Ghosts, en pasos desde un golpe tuyo de caja (,5 = fusa): dónde cae uno solo, y los gestos [[paso, fuerza]…].
  const SOLOS = [-1, 3, -3, 6, 5, 2];
  const GESTOS = [[[-2, 24], [-1, 46]], [[-1, 30], [-0.5, 50]], [[3, 44], [5, 26]], [[-3, 22], [-2, 34], [-1, 52]], [[2, 26], [3, 48]], [[3, 40], [3.5, 24], [6, 46]],
    [[-3, 46], [-1, 28]], [[1, 22], [3, 46], [6, 30], [7, 52]], [[5, 24], [5.5, 34], [6, 50]], [[-6, 40], [-3, 26], [-2.5, 36], [-1, 54]]];

  // Fuerza de los acentos en el paso p del compás c: 1 acento, 0 no.
  function acento(k, m, c, p, abre) {
    const vuelta = Math.floor(c / m.cada), ultimo = c % m.cada === m.cada - 1;
    const base = {contra: p % 4 === 2, negras: p % 4 === 0, abierto: !!abre[p], tres: (c * 16 + p) % 3 === 0, seed: h(k.seed, "a", p) < 0.34}[k.donde];
    // La seed suma acentos sueltos: unos de siempre y otros que cambian en cada vuelta.
    return base || h(k.seed, "x", p) < 0.08 || h(k.seed, "v", vuelta, p) < (ultimo ? 0.16 : 0.05);
  }

  // m: el molde; o: {compases, sonidos: [{id, papel}] encendidos, swing, y lo que use el baterista para la MC-101
  // (densidad, bajo, bajoAcento, ajustes, propias, humano, redobles)}
  // → {notas: {id: [[t, fuerza, largo]]}, papeles, cuantos}, como Baterista.componer.
  function componer(m, o) {
    const total = o.compases * 16, notas = {}, papeles = {}, cada = entre(m.cada || 4, 1, 16), M = Object.assign({}, m, {cada}), K = m.capas, sw = Math.round((o.swing || 0) * 3);
    const suena = new Set(o.sonidos.map((x) => x.id)), F = Object.fromEntries(VOCES.map((v) => [v, fila(m, v)])), t = (p, recto) => p * 6 + (Math.floor(p) % 2 && !recto ? sw : 0);
    for (const v of VOCES) {
      const ns = new Map();                                         // paso → fuerza
      for (let p = 0; p < total; p++) if (F[v][p % 16]) ns.set(p, FUERZA[F[v][p % 16]]);
      if (v === HAT && K.acentos.on) for (const [p, f] of ns) {
        const k = K.acentos, a = acento(k, M, p >> 4, p % 16, F[ABIERTO]), n = k.n / 100, vive = (h(k.seed, "h", p % 32) * 2 - 1) * 5 * n;
        ns.set(p, Math.round(entre(a ? f + (122 - f) * n : f * (1 - 0.5 * n) + vive, 12, 127)));
      }
      if (v === CAJA && K.ghosts.on) { if (K.ghosts.solo) ns.clear(); if (vozGhost(m) === CAJA) for (const [p, f] of ghosts()) ns.set(p, f); }
      if (v === BOMBO && K.bombo.on) empujes(ns);
      if (suena.has(v)) { notas[v] = [...ns].sort((a, b) => a[0] - b[0]).map(([p, f]) => [t(p, v === BOMBO), f, v === ABIERTO ? 4 : p % 1 ? 2 : 3]); papeles[v] = "molde"; }
    }
    const mc = o.sonidos.filter((x) => /^m:/.test(x.id)), g = mc.length && K.mc.on ? B.componer(Object.assign({}, o, {sonidos: mc.filter((x) => !["bombo", "caja"].includes(x.papel)), estilo: "psy", ritmo: "4x4", energia: 4, cada: Math.min(o.compases, cada),
      seeds: {base: K.mc.seed, bombo: K.mc.seed, caja: K.mc.seed}, guia: guiaDe(m), roles: ROL_MC, doblar: false})) : {notas: {}, papeles: {}, cuantos: {}};
    // El bombo y la caja de la MC-101, si los prendes, doblan lo de la Circuit.
    if (K.mc.on) for (const x of mc) { const de = {bombo: BOMBO, caja: CAJA}[x.papel]; if (!de) continue; papeles[x.id] = "molde"; notas[x.id] = []; for (let p = 0; p < total; p++) if (F[de][p % 16]) notas[x.id].push([t(p, x.papel === "bombo"), FUERZA[F[de][p % 16]], 3]); }
    Object.assign(notas, g.notas);
    const vg = vozGhost(m);
    if (K.ghosts.on && vg !== CAJA) {                               // en la MC-101; si ese sonido ya toca ahí, queda el golpe más fuerte
      const ns = new Map((notas[vg] || []).map((n) => [n[0], n]));
      for (const [p, f] of ghosts()) { const q = t(p), y = ns.get(q); if (!y || y[1] < f) ns.set(q, [q, f, p % 1 ? 2 : 3]); }
      notas[vg] = [...ns.values()].sort((a, b) => a[0] - b[0]);
    }
    return {notas, papeles: Object.assign(papeles, g.papeles), cuantos: g.cuantos};

    // Ghosts, por sorteo en frases de 8 compases: la cantidad es cuántos compases traen algo (los demás van limpios) y
    // la expresión, cuántos de esos son un gesto en vez de un golpe solo. Todo sale de la seed, así que se repite igual
    // al volver a tocar. Subir la cantidad suma compases sin mover los que ya estaban.
    function ghosts() {
      const k = K.ghosts, cajas = F[CAJA].map((x, i) => (x ? i : -1)).filter((i) => i >= 0), res = new Map(); if (!cajas.length || !k.n) return res;
      const ex = (k.ex ?? 50) / 100, tuyo = (q) => q % 1 === 0 && F[CAJA][((q % 16) + 16) % 16], favorito = Math.floor(h(k.seed, "fav") * SOLOS.length);
      let previo = -1;
      for (let c = 0; c < o.compases; c++) {
        const B = c >> 3, puesto = [0, 1, 2, 3, 4, 5, 6, 7].map((i) => [h(k.seed, "u", B, i) - (i % cada === cada - 1 ? 0.25 : 0), i]).sort((x, y) => x[0] - y[0]).findIndex((x) => x[1] === c % 8);
        const fin = c % cada === cada - 1, complejo = h(k.seed, "e", c) < ex * (fin ? 1.5 : 0.7);
        // Dos compases seguidos no repiten gesto. (se elige aunque el compás calle, para que la cantidad no mueva nada)
        let g = Math.floor(h(k.seed, "g", c) * GESTOS.length); if (g === previo) g = (g + 1) % GESTOS.length; previo = g;
        if (puesto >= Math.max(1, Math.round(k.n / 100 * 8))) continue;
        const solo = SOLOS[h(k.seed, "s", c) < 0.45 ? favorito : Math.floor(h(k.seed, "s2", c) * SOLOS.length)], caja = cajas[Math.floor(h(k.seed, "c", c) * cajas.length)], alma = 0.8 + h(k.seed, "f", c) * 0.45;
        for (const [d, f] of complejo ? GESTOS[g] : [[solo, 34]]) {
          const q = c * 16 + caja + d; if (q < 0 || q >= total || tuyo(q)) continue;
          const rel = entre((f * alma + (h(k.seed, "ff", q) - 0.5) * 6) / 60, 0.25, 1);
          res.set(q, Math.max(6, Math.round(rel * entre(k.fuerza ?? 40, 5, TOPE_GHOST) / 100 * FUERZA[F[CAJA][caja]])));
        }
      }
      return res;
    }
    // Empujes de bombo: suaves, en pasos libres y solo al final de cada vuelta (y a la mitad, si pides más).
    function empujes(ns) {
      const k = K.bombo, libres = [15, 14, 10, 7, 11, 3].filter((p) => !F[BOMBO][p]).map((p, i) => [i * 0.18 + h(k.seed, "b", p), p]).sort((a, b) => a[0] - b[0]).map((x) => x[1]);
      const n = Math.max(1, Math.round(k.n / 100 * 4)); if (!libres.length) return;
      for (let c = 0; c < o.compases; c++) {
        const fin = c % cada === cada - 1, medio = k.n > 50 && cada > 2 && c % cada === (cada >> 1) - 1; if (!fin && !medio) continue;
        const vuelta = Math.floor(c / cada), gira = h(k.seed, "v", vuelta) < 0.4 ? 1 : 0;
        for (let i = 0; i < (medio ? 1 : Math.min(n, libres.length)); i++) { const p = libres[(i + gira) % libres.length]; ns.set(c * 16 + p, Math.round(62 + h(k.seed, "f", p) * 22)); }
      }
    }
  }
  const api = {VOZ_GHOST, TOPE_GHOST, vozGhost, nuevo, componer, otra, nuevaSeed, fila, guiaDe, MOLDES, CAPAS, DONDE, VOCES, FUERZA};
  if (typeof module !== "undefined") module.exports = api; else raiz.Molde = api;
})(typeof window !== "undefined" ? window : globalThis);
