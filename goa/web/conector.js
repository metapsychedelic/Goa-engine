// Conectores de escena: una escena puente entre dos escenas que ya te gustan (A y B), armada con lo que suena en
// ellas (sus clips en la línea: beat, bajo, pads y secuencias, con sus notas y su armonía). No toca A ni B: es una
// parte más del tema, que se rehace o se borra. Tres formas de conectar:
//  · Break + drop: A se vacía (se va el bombo, queda la atmósfera y B se anuncia), el build se acelera (redoble que
//    se densifica, el filtro abre, el lead de B insiste), silencio y B revienta.
//  · Puente suave: las voces de A van saliendo de a una mientras las de B entran (filtradas, abriendo).
//  · Corte con fill: A sigue, remata con un fill y un silencio corto, y B entra de golpe.
// Funciones puras: las usa el Taller y las prueba pruebas/conector.js con node. Tiempos en ticks (96 por compás).
"use strict";
(function (raiz) {
  const TC = 96, TP = 6;
  const TIPOS = [["drop", "Break + drop"], ["suave", "Puente suave"], ["corte", "Corte con fill"]];
  const CORTES = [[0, "Sin silencio"], [4, "1 tiempo"], [8, "2 tiempos"], [16, "1 compás"]];
  // Notas del beat por papel (Circuit: 60 bombo, 62 caja, 64 hat, 65 capa; MC-101: kit 909).
  const BOMBO = {c: [60], m: [36]}, CAJA = {c: [62], m: [38, 39]}, AGUDOS = {c: [64, 65], m: [42, 44, 46, 51]};

  function azar(seed) {   // determinista por seed (mulberry32 sobre un hash del texto)
    let h = 1779033703 ^ String(seed).length;
    for (const ch of String(seed)) { h = Math.imul(h ^ ch.charCodeAt(0), 3432918353); h = (h << 13) | (h >>> 19); }
    let a = h >>> 0;
    const r = () => { a += 0x6d2b79f5; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    r.de = (xs) => xs[Math.floor(r() * xs.length)];
    return r;
  }
  const rol = (pista) => (pista === "bajo" ? "bajo" : pista === "pads" ? "pad" : "melodia");
  // Las notas de una fuente (que dura `L` compases y se repite) puestas en [desde, desde + n) compases del puente,
  // tomando su compás `origen` como primero (así lo de A sigue donde A quedó y lo de B llega justo a su compás 1).
  function trozo(notas, L, desde, n, origen) {
    const res = [], T = L * TC;
    if (!notas.length || L <= 0) return res;
    for (let k = 0; k < n; k++) {
      const src = (((origen + k) % L) + L) % L;
      for (const [t, nota, v, d] of notas) if (t >= src * TC && t < (src + 1) * TC) res.push([(desde + k) * TC + (t - src * TC), nota, v, Math.min(d, T)]);
    }
    return res;
  }
  const corta = (ns, fin) => ns.filter((x) => x[0] < fin).map(([t, n, v, d]) => [t, n, v, Math.max(1, Math.min(d, fin - t))]);
  const sin = (ns, set) => ns.filter((x) => !set.includes(x[1]));
  const solo = (ns, set) => ns.filter((x) => set.includes(x[1]));
  // Menos notas sin perder el dibujo: quedan las fuertes y las de los tiempos; `cuanto` 0..1 (1 = todas).
  function aire(ns, cuanto, r) {
    if (cuanto >= 1) return ns.slice();
    const vs = ns.map((x) => x[2]).sort((a, b) => a - b), med = vs[Math.floor(vs.length / 2)] || 0;
    return ns.filter((x) => x[2] >= med && (x[0] / TP) % 2 === 0 ? r() < 0.4 + 0.6 * cuanto : r() < cuanto * 0.7);
  }
  // La nota que más suena (el centro del lead): la que insiste en el build.
  function centro(ns) {
    const c = {};
    for (const x of ns) c[x[1]] = (c[x[1]] || 0) + 1;
    return +Object.entries(c).sort((a, b) => b[1] - a[1])[0][0];
  }
  // Redoble que se acelera: negras → corcheas → semicorcheas → fusas en el último compás, en crescendo.
  function redoble(nota, desde, n, fin) {
    const res = [];
    for (let k = 0; k < n; k++) {
      const f = n === 1 ? 1 : k / (n - 1), paso = k === n - 1 ? 3 : f < 0.34 ? 24 : f < 0.67 ? 12 : 6;
      for (let t = 0; t < TC; t += paso) {
        const abs = (desde + k) * TC + t;
        if (abs >= fin) break;
        res.push([abs, nota, Math.round(60 + 67 * ((k * TC + t) / (n * TC))), paso === 3 ? 2 : 3]);
      }
    }
    return res;
  }

  // A, B: {largo, c, m, inst: [{pista, uid, notas, ctx}]}. op: {tipo, largo, break, corte, bomboBuild, seed}.
  // Devuelve {c, m, inst: {pista: notas}, filtro: {pista: [[tick, valor]]}, tramos: {break, build, corte}}.
  function construir(A, B, op) {
    const r = azar(`${op.seed || 1}:${op.tipo}`), L = Math.max(1, Math.round(op.largo || 8)), fin = L * TC;
    const corte = Math.max(0, Math.min(16, op.corte ?? (op.tipo === "suave" ? 0 : 4))) * TP;
    const res = {c: [], m: [], inst: {}, filtro: {}, tramos: {}};
    const pistas = [...new Set([...A.inst.map((x) => x.pista), ...B.inst.map((x) => x.pista)])];
    const de = (F, pista) => F.inst.find((x) => x.pista === pista);
    const sigueA = (ns, desde, n) => trozo(ns, A.largo, desde, n, A.largo + desde);   // A continúa donde quedó
    const llegaB = (ns, desde, n) => trozo(ns, B.largo, desde, n, desde - L);          // B llega a su compás 1
    if (op.tipo === "drop") {
      const nb = Math.max(1, Math.min(L - 1, Math.round(op.break ?? L / 2))), nbu = L - nb;
      res.tramos = {break: [0, nb], build: [nb, L], corte: corte / TP};
      // Break: sin bombo ni percusión; el pad sigue, el bajo calla, las secuencias de A se van y B se anuncia.
      for (const d of ["c", "m"]) {
        const agudosA = solo(sigueA(A[d], nb, 0), AGUDOS[d]);
        res[d].push(...agudosA);
      }
      for (const pista of pistas) {
        const a = de(A, pista), b = de(B, pista), papel = rol(pista), ns = [];
        if (papel === "pad") ns.push(...(a ? sigueA(a.notas, 0, L) : llegaB(b.notas, 0, L)));
        if (papel === "melodia") {
          if (a) ns.push(...aire(sigueA(a.notas, 0, Math.min(2, nb)), 0.5, r));            // A se despide en 2 compases
          if (b) {
            const anuncio = aire(llegaB(b.notas, Math.min(2, nb), nb - Math.min(2, nb)), 0.55, r);
            ns.push(...anuncio);                                                           // el lead de B casi solo
            // Build: insiste en su centro, cada vez más denso (corcheas → semicorcheas), y su dibujo encima.
            const c = centro(b.notas);
            for (let k = 0; k < nbu; k++) {
              const paso = k < nbu / 2 ? 12 : 6;
              for (let t = 0; t < TC; t += paso) ns.push([(nb + k) * TC + t, c, Math.round(70 + 50 * (k / Math.max(1, nbu))), 3]);
            }
            res.filtro[pista] = [[0, 50], [nb * TC, 50], [fin - corte - 1, 127]];
          }
        }
        // El bajo calla todo el break y el build: vuelve en el drop (el compás 1 de B).
        if (ns.length) res.inst[pista] = ns;
      }
      // Build: redoble de caja que se acelera; bombo en negras si se pide.
      const caja = [...solo(A.c, CAJA.c), ...solo(B.c, CAJA.c)].length ? ["c", 62] : ["m", 38];
      res[caja[0]].push(...redoble(caja[1], nb, nbu, fin - corte));
      if (op.bomboBuild) for (let k = nb; k < L; k++) for (let t = 0; t < TC; t += 24) res.c.push([k * TC + t, 60, 112, 3]);
    } else if (op.tipo === "suave") {
      // Las voces de A salen de a una y las de B entran de a una; el bombo y el bajo cambian en la mitad.
      const voces = [];
      for (const d of ["c", "m"]) {
        const notasA = new Set(A[d].map((x) => x[1])), notasB = new Set(B[d].map((x) => x[1]));
        for (const n of new Set([...notasA, ...notasB])) voces.push({d, n, ancla: BOMBO[d].includes(n), a: notasA.has(n), b: notasB.has(n)});
      }
      for (const pista of pistas) voces.push({pista, ancla: rol(pista) === "bajo", a: !!de(A, pista), b: !!de(B, pista)});
      // Las que están en las dos cambian de A a B en un solo punto (sin duplicarse ni dejar hueco).
      const sale = voces.filter((v) => v.a && !v.b && !v.ancla).sort(() => r() - 0.5), entra = voces.filter((v) => v.b && !v.a && !v.ancla).sort(() => r() - 0.5);
      const cambian = voces.filter((v) => v.a && v.b && !v.ancla).sort(() => r() - 0.5);
      sale.forEach((v, k) => { v.hasta = Math.max(1, Math.round(((k + 1) / (sale.length + 1)) * L)); });
      entra.forEach((v, k) => { v.desde = Math.min(L - 1, Math.round(((k + 1) / (entra.length + 1)) * L)); });
      cambian.forEach((v, k) => { v.hasta = v.desde = Math.max(1, Math.min(L - 1, Math.round(((k + 1) / (cambian.length + 1)) * L))); });
      const mitad = Math.round(L / 2);
      for (const v of voces) {
        const hastaA = v.ancla ? mitad : v.hasta ?? (v.a ? L : 0), desdeB = v.ancla ? mitad : v.desde ?? (v.b ? 0 : L);
        if (v.pista) {
          const a = de(A, v.pista), b = de(B, v.pista), ns = [];
          if (a && hastaA > 0) ns.push(...sigueA(a.notas, 0, hastaA));
          if (b && desdeB < L) ns.push(...llegaB(b.notas, desdeB, L - desdeB));
          if (b && desdeB < L && rol(v.pista) !== "bajo") res.filtro[v.pista] = [[desdeB * TC, 40], [fin - 1, 120]];   // entra filtrado y abre
          if (ns.length) res.inst[v.pista] = (res.inst[v.pista] || []).concat(ns);
        } else {
          if (v.a && hastaA > 0) res[v.d].push(...solo(sigueA(A[v.d], 0, hastaA), [v.n]));
          if (v.b && desdeB < L) res[v.d].push(...solo(llegaB(B[v.d], desdeB, L - desdeB), [v.n]));
        }
      }
      res.tramos = {mitad};
    } else {
      // Corte con fill: A sigue; en el último compás remata (fill de caja, la melodía calla el último tiempo) y silencio.
      for (const d of ["c", "m"]) res[d].push(...sigueA(A[d], 0, L));
      for (const pista of pistas) { const a = de(A, pista); if (a) res.inst[pista] = sigueA(a.notas, 0, L); }
      // El fill termina justo donde empieza el silencio (si hay): ahí remata y calla todo.
      const ult = (L - 1) * TC, cajaN = solo(A.c, CAJA.c).length ? ["c", 62] : ["m", 38], corre = corte / TP;
      const fill = r.de([[8, 10, 12, 13, 14, 15], [8, 11, 12, 14, 15], [6, 8, 10, 12, 13, 14, 15]]).map((p) => p - corre).filter((p) => p >= 0);
      res[cajaN[0]] = res[cajaN[0]].filter((x) => !(x[0] >= ult + fill[0] * TP && CAJA[cajaN[0]].includes(x[1])));
      fill.forEach((p, k) => res[cajaN[0]].push([ult + p * TP, cajaN[1], 62 + Math.round(60 * k / Math.max(1, fill.length - 1)), 3]));
      for (const pista of Object.keys(res.inst)) if (rol(pista) !== "pad") res.inst[pista] = res.inst[pista].filter((x) => x[0] < ult + (12 - corre) * TP);
      res.tramos = {fill: L - 1};
    }
    // El silencio del final (todo calla) y nada se pasa del puente.
    const tope = fin - corte;
    res.c = corta(res.c, tope).sort((x, y) => x[0] - y[0]); res.m = corta(res.m, tope).sort((x, y) => x[0] - y[0]);
    for (const k of Object.keys(res.inst)) { res.inst[k] = corta(res.inst[k], tope).sort((x, y) => x[0] - y[0] || x[1] - y[1]); if (!res.inst[k].length) delete res.inst[k]; }
    return res;
  }

  const api = {construir, TIPOS, CORTES, rol, trozo, azar, redoble};
  if (typeof module !== "undefined") module.exports = api; else raiz.Conector = api;
})(typeof window !== "undefined" ? window : globalThis);
