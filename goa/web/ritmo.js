// Ritmo por capa (un sonido de la batería): densidad, euclídeo, azar con peso, variación y acentos.
// El beat entero lo compone goa/web/baterista.js. Funciones puras: las usa el Taller y las prueba pruebas/ritmo_capas.js con node.
"use strict";
(function (raiz) {
  // Qué pasos (de 16) pide primero cada tipo de sonido: subir la densidad suma en este orden y bajarla quita al revés.
  const ORDEN = {
    bombo: [0, 8, 4, 12, 15, 14, 10, 6, 7, 2, 11, 3, 1, 9, 13, 5],
    caja: [4, 12, 15, 7, 9, 10, 14, 3, 11, 6, 2, 13, 1, 5, 8, 0],
    hat: [2, 6, 10, 14, 0, 4, 8, 12, 3, 7, 11, 15, 1, 5, 9, 13],
    capa: [6, 14, 2, 10, 11, 3, 15, 7, 13, 5, 1, 9, 0, 8, 4, 12],
    perc: [3, 6, 11, 14, 9, 1, 13, 7, 10, 2, 15, 5, 12, 4, 8, 0],
    tom: [14, 15, 11, 13, 10, 7, 6, 3, 9, 2, 12, 5, 1, 4, 8, 0]};
  const orden = (papel) => ORDEN[papel] || ORDEN[{shaker: "hat", ride: "capa", perc2: "perc"}[papel]] || ORDEN.perc;
  const azar = (...claves) => {   // número 0-1 estable para esas claves
    let h = 2166136261;
    for (const c of claves.join("|")) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
    h ^= h >>> 15; h = Math.imul(h, 2246822519); h ^= h >>> 13;
    return (h >>> 0) / 4294967296;
  };
  const euclides = (k, n, giro) => Array.from({length: n}, (_, i) => {
    const j = (((i - giro) % n) + n) % n;
    return k > 0 && (j * k) % n < k;
  });
  const DEFECTO = {modo: "estilo", densidad: 50, giro: 0, largo: 16, acento: "natural", fuerza: 60, variar: 0, semilla: 1,
    mascara: "plana", sorteo: "nunca", fase: 0, faseCada: 4, cada: 4};
  // Máscaras de probabilidad por paso del compás (0-100): solo quitan golpes, nunca suman.
  const MASCARAS = {
    plana: Array(16).fill(100),
    pulso: [...Array(16).keys()].map((p) => (p % 4 === 0 ? 100 : p % 4 === 2 ? 80 : 45)),
    contra: [...Array(16).keys()].map((p) => (p % 4 === 2 ? 100 : p % 4 === 0 ? 40 : 60)),
    debiles: [...Array(16).keys()].map((p) => (p % 2 ? 95 : 40)),
    cola: [...Array(16).keys()].map((p) => (p < 8 ? 35 : 60 + (p - 8) * 5))};
  const mascaraDe = (m) => (Array.isArray(m) && m.length === 16 ? m : MASCARAS[m] || MASCARAS.plana);
  const ACENTOS = {negras: (p) => p % 4 === 0, contra: (p) => p % 4 === 2, tres: (p) => p % 3 === 0, cinco: (p) => p % 5 === 0};

  function transformar(notas, papel, compases, capa, swing = 0, humano = 0.3) {
    const c = Object.assign({}, DEFECTO, capa), pri = orden(papel), rango = (i) => pri.indexOf(i);
    const nota = c.nota, golpes = new Map();   // paso absoluto → [desfase, fuerza, duración]
    if (c.modo === "estilo") for (const [t, , v, d] of notas) golpes.set(Math.floor(t / 6), [t % 6, v, d]);
    const nuevo = (paso, fuerza) => golpes.set(paso, [paso % 2 ? Math.round(swing * 3) : 0,
      Math.max(1, Math.min(127, Math.round(fuerza + (azar(c.semilla, "h", paso) * 2 - 1) * 12 * humano))), 3]);
    const enCompas = (b) => [...Array(16).keys()].filter((i) => golpes.has(b * 16 + i));
    if (c.modo === "eucl") {
      const n = Math.max(2, Math.min(16, c.largo)), patron = euclides(Math.round(c.densidad / 100 * n), n, c.giro);
      // Rotación de fase: el ciclo se corre un paso (adelante o atrás) cada `faseCada` compases.
      for (let p = 0; p < compases * 16; p++) {
        const corre = (c.fase || 0) * Math.floor(Math.floor(p / 16) / Math.max(1, c.faseCada));
        if (patron[(((p - corre) % n) + n) % n]) nuevo(p, 100);
      }   // un ciclo de n pasos se desfasa y vuelve
    } else if (c.modo === "azar") {
      const k = Math.round(c.densidad / 100 * 16);
      const elegidos = [...Array(16).keys()].sort((a, b) => (rango(a) + azar(c.semilla, a) * 9) - (rango(b) + azar(c.semilla, b) * 9)).slice(0, k);
      for (let b = 0; b < compases; b++) for (const i of elegidos) nuevo(b * 16 + i, rango(i) < 4 ? 108 : 86);
    } else if (c.densidad !== 50) {
      for (let b = 0; b < compases; b++) {
        const hay = enCompas(b);
        if (c.densidad > 50) {
          const libres = [...Array(16).keys()].filter((i) => !hay.includes(i)).sort((x, y) => rango(x) - rango(y));
          for (const i of libres.slice(0, Math.round((c.densidad - 50) / 50 * libres.length))) nuevo(b * 16 + i, 78);
        } else {
          hay.sort((x, y) => rango(x) - rango(y));
          for (const i of hay.slice(Math.round(hay.length * c.densidad / 50))) golpes.delete(b * 16 + i);
        }
      }
    }
    // Máscara: cada golpe sobrevive con la probabilidad de su paso. El sorteo queda fijo por la seed
    // («nunca»: el loop se repite igual), o cambia en cada frase o en cada compás.
    const mascara = mascaraDe(c.mascara);
    if (mascara.some((x) => x < 100)) for (const paso of [...golpes.keys()]) {
      const b = Math.floor(paso / 16), i = paso % 16, cuando = {nunca: "", frase: Math.floor(b / Math.max(1, c.cada)), compas: b}[c.sorteo] ?? "";
      if (azar(c.semilla, "m", i, cuando) * 100 >= mascara[i]) golpes.delete(paso);
    }
    // Variación: desde el 2º compás, en los lugares débiles quita golpes o suma ghosts.
    if (c.variar > 0) for (let b = 1; b < compases; b++) for (let i = 0; i < 16; i++) {
      if (rango(i) < 4 || azar(c.semilla, "v", b, i) >= c.variar / 100 * 0.25) continue;
      if (golpes.has(b * 16 + i)) golpes.delete(b * 16 + i); else nuevo(b * 16 + i, 52);
    }
    const acento = ACENTOS[c.acento], f = c.fuerza / 100;
    return [...golpes.entries()].sort((a, b) => a[0] - b[0]).map(([p, [sub, v, d]]) => {
      const vel = acento ? Math.round(acento(p) ? v + 30 * f : v * (1 - 0.45 * f)) : v;
      return [p * 6 + sub, nota, Math.max(1, Math.min(127, vel)), d];
    });
  }

  // ---- La escena: un patrón corto repetido a lo largo de la parte, con sus entradas ---------------
  // `suena`: texto de «1» y «0», un carácter por compás de la escena (vacío = suena todo).
  const tramos = (suena, largo) => {
    const t = (suena || "").padEnd(largo, "1").slice(0, largo), res = [];
    for (let b = 0; b < largo; b++) if (t[b] === "1" && (b === 0 || t[b - 1] !== "1")) res.push([b, b]);
    for (const r of res) while (r[1] < largo && t[r[1]] === "1") r[1]++;
    return res;
  };
  // Cómo entra cada tramo: directo, creciendo en fuerza 2 o 4 compases, o con una subida (fusas) antes.
  function extender(notas, largoPatron, largo, suena, entrada, nota) {
    const L = Math.max(1, largoPatron), res = [];
    for (const [a, b] of tramos(suena, largo)) {
      for (let bar = a; bar < b; bar++) for (const [t, n, v, d] of notas) {
        if (Math.floor(t / 96) !== bar % L) continue;
        const abs = bar * 96 + (t % 96);
        const crece = {crece2: 2, crece4: 4}[entrada];
        const f = crece && abs < (a + crece) * 96 ? 0.35 + 0.65 * (abs - a * 96) / (crece * 96) : 1;
        res.push([abs, n, Math.max(1, Math.round(v * f)), Math.min(d, b * 96 - abs)]);
      }
      if (entrada === "subida" && a > 0 && nota !== undefined) {
        for (let i = res.length - 1; i >= 0; i--) if (res[i][0] >= a * 96 - 24 && res[i][0] < a * 96) res.splice(i, 1);
        for (let i = 0; i < 8; i++) res.push([a * 96 - 24 + i * 3, nota, 38 + i * 11, 1]);
      }
    }
    return res.sort((x, y) => x[0] - y[0]);
  }
  // Un fill de caja en la segunda mitad del compás anterior a cada entrada (reemplaza la caja de ese tramo).
  function conFills(notas, entradas, caja) {
    const res = notas.filter(([t, n]) => n !== caja || !entradas.some((a) => t >= a * 96 - 48 && t < a * 96));
    for (const a of entradas) [8, 10, 12, 13, 14, 15].forEach((p, i) => res.push([a * 96 - 96 + p * 6, caja, 62 + i * 10, 3]));
    return res.sort((x, y) => x[0] - y[0]);
  }
  const api = {tramos, extender, conFills, MASCARAS, transformar, euclides, azar, DEFECTO};
  if (typeof module !== "undefined") module.exports = api; else raiz.Ritmo = api;
})(typeof window !== "undefined" ? window : globalThis);
