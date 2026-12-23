// Conectores de escena: una escena puente entre dos escenas que ya te gustan (A y B), armada con lo que suena en
// ellas (sus clips en la línea: beat, bajo, pads y secuencias, con sus notas y su armonía). No toca A ni B: es una
// parte más del tema, que se rehace o se borra.
//
// Se arma por voces (carriles): cada secuencia, el bajo y el pad eligen qué hacen en cada tramo (igual, a medio
// tiempo, insiste y acelera, sube de altura, arpegia el acorde de B, stutter, calla…) y su filtro se puede dibujar.
// El beat tiene su propio carril. Al final, la vuelta: silencio elegible, algo que suena en el silencio (eco o
// cola de un sinte, un sample en reversa) y un crash en el 1 de B.
//
// Formas:
//  · Break + drop: break (A se despide, B se anuncia) y rise (el redoble se acelera, el lead insiste, el filtro abre).
//  · Half-time: el beat y las voces bajan a medio tiempo y el rise vuelve a tiempo completo hacia B.
//  · Barrido de filtro: A sigue y se va cerrando mientras el beat de B ya entra.
//  · Puente suave: las voces de A salen y las de B entran (cuándo, lo eliges por voz).
//  · Corte con fill: A sigue y remata con un fill (caja, toms, stutter), cada voz elige qué hace en el fill.
// Funciones puras: las usa el Taller y las prueba pruebas/conector.js con node. Tiempos en ticks (96 por compás).
"use strict";
(function (raiz) {
  const TC = 96, TP = 6;
  const TIPOS = [["drop", "Break + drop"], ["halftime", "Half-time"], ["barrido", "Barrido de filtro"], ["suave", "Puente suave"], ["corte", "Corte con fill"]];
  // Silencio antes de B, en pasos (semicorcheas).
  const CORTES = [[0, "Sin silencio"], [2, "Medio tiempo"], [4, "1 tiempo"], [6, "1 tiempo y medio"], [8, "2 tiempos"], [12, "3 tiempos"], [16, "1 compás"]];
  const MODOS = [["auto", "Auto"], ["igual", "Igual (sus notas)"], ["medio", "A medio tiempo"], ["insiste", "Insiste y acelera"],
    ["sube", "Sube de altura"], ["arpegio", "Arpegia el acorde de B"], ["stutter", "Stutter / ráfagas"], ["calla", "Calla"]];
  const MODOS_FILL = [["auto", "Calla en el fill"], ["igual", "Sigue hasta el silencio"], ["stutter", "Ráfaga en el fill"], ["gate", "Gate que se corta"], ["calla", "Calla el último compás"]];
  const BEAT_BREAK = [["auto", "Auto"], ["sigue", "Sigue (el de A)"], ["agudos", "Solo hats"], ["medio", "A medio tiempo"], ["nada", "Sin beat"]];
  const BEAT_RISE = [["auto", "Auto"], ["redoble", "Redoble que se acelera"], ["redoble_bombo", "Redoble + bombo"], ["bombo", "Bombo que se acelera"],
    ["entra_b", "Entra el beat de B"], ["sigue", "Sigue (el de A)"], ["nada", "Nada"]];
  const FILLS = [["caja", "Caja"], ["toms", "Toms (MC-101)"], ["caja_toms", "Caja y toms"], ["stutter", "Stutter del beat"], ["nada", "Sin fill"]];
  const LARGOS_FILL = [[4, "1 tiempo"], [8, "2 tiempos"], [16, "1 compás"], [32, "2 compases"]];
  // Los fills del compositor de beats del Estudio (goa/beats.py): el Taller los pide y los pasa en `op.fillNotas`.
  const FILLS_ESTUDIO = [["baterista", "Baterista (bombo, caja y toms)"], ["mezcla", "Mezcla (redoblan varios)"], ["redoble", "Rise: caja y bombo que se aceleran"],
    ["caja", "Redoble de caja con bombo de remate"], ["bombo", "Redoble de bombo"], ["bombo_corrido", "Bombo corrido"], ["bombo_caja", "Bombo y caja alternados"], ["corte", "Corte (quedan los hats)"]];
  for (const f of FILLS_ESTUDIO) f[0] = "e:" + f[0];   // «e:caja» no se confunde con el fill de caja propio del conector
  const esDelEstudio = (t) => FILLS_ESTUDIO.some(([k]) => k === t);
  const CRASH = [["", "Sin crash"], ["m", "Crash de la MC-101"], ["c", "Drum 4 de la Circuit"]];
  const COLAS = [["", "Nada"], ["remate", "Remate del lead"], ["eco", "Eco de un sinte"], ["sostiene", "Cola de un sinte (sostiene)"], ["reversa", "Sample en reversa"]];
  const ECOS = [[12, "Corchea"], [18, "Corchea con punto"], [24, "Negra"], [8, "Tresillo"]];
  // Notas del beat por papel (Circuit: 60 bombo, 62 caja, 64 hat, 65 capa; MC-101: kit 909).
  const BOMBO = {c: [60], m: [36]}, CAJA = {c: [62], m: [38, 39]}, AGUDOS = {c: [64, 65], m: [42, 44, 46, 51]};
  const HAT = {c: 64, m: 42}, TOMS = [48, 45, 41], CRASH_NOTA = {m: 49, c: 65};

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
  // Ninguna nota se pasa del final de su tramo. `de` marca el origen ("A"/"B") en un quinto campo.
  function trozo(notas, L, desde, n, origen, de) {
    const res = [], fin = (desde + n) * TC;
    if (!notas || !notas.length || L <= 0) return res;
    for (let k = 0; k < n; k++) {
      const src = (((origen + k) % L) + L) % L;
      for (const [t, nota, v, d] of notas) if (t >= src * TC && t < (src + 1) * TC) {
        const abs = (desde + k) * TC + (t - src * TC);
        const x = [abs, nota, v, Math.max(1, Math.min(d, fin - abs))];
        if (de) x.push(de);
        res.push(x);
      }
    }
    return res;
  }
  const corta = (ns, fin) => ns.filter((x) => x[0] < fin).map(([t, n, v, d, ...o]) => [t, n, v, Math.max(1, Math.min(d, fin - t)), ...o]);
  const sin = (ns, set) => ns.filter((x) => !set.includes(x[1]));
  const solo = (ns, set) => ns.filter((x) => set.includes(x[1]));
  const lim = (v, a, b) => Math.max(a, Math.min(b, v));
  // La nota que más suena (el centro del lead): la que insiste.
  function centro(ns) {
    const c = {};
    for (const x of ns) c[x[1]] = (c[x[1]] || 0) + 1;
    const e = Object.entries(c).sort((a, b) => b[1] - a[1] || a[0] - b[0])[0];
    return e ? +e[0] : 60;
  }
  // Paso que se acelera a lo largo de un tramo de n compases: corcheas → semicorcheas → fusas.
  const acelera = (k, n) => { const f = n <= 1 ? 1 : k / (n - 1); return f < 0.34 ? 12 : f < 0.67 ? 6 : 3; };

  // A se despide: su figura entera (sin sacar notas, así no pierde el groove), bajando de fuerza, y el último
  // compás solo hasta la mitad (remata en el tiempo 3).
  function despedida(ns, desde, n) {
    const a = desde * TC, b = (desde + n) * TC, hasta = b - TC / 2;
    return ns.filter((x) => x[0] < hasta).map((x) => {
      const y = x.slice();
      y[2] = Math.max(30, Math.round(x[2] * (1 - 0.45 * (x[0] - a) / Math.max(1, b - a))));
      y[3] = Math.max(1, Math.min(x[3], hasta - x[0]));
      return y;
    });
  }
  // B se anuncia en frases enteras con respiros (la forma la elige la seed); el último compás siempre suena.
  const RESPIROS = [
    (k, n) => (n - 1 - k) % 2 === 0,
    (k, n, t) => k === n - 1 || t < TC / 2,
    (k, n) => Math.floor((n - 1 - k) / 2) % 2 === 0,
  ];
  function anuncio(ns, desde, n, r) {
    const f = r.de(RESPIROS);
    return ns.filter((x) => f(Math.floor(x[0] / TC) - desde, n, x[0] % TC));
  }
  // Subir por los grados que usa la voz (así no se sale de la escala): `g` pasos hacia arriba.
  function subir(nota, g, pcs) {
    if (!pcs.length || !g) return nota;
    let i = pcs.findIndex((p) => p === ((nota % 12) + 12) % 12);
    if (i < 0) return nota + Math.round(12 * g / pcs.length);
    const base = nota - pcs[i], k = i + g;
    return base + 12 * Math.floor(k / pcs.length) + pcs[((k % pcs.length) + pcs.length) % pcs.length];
  }
  const clases = (ns) => [...new Set(ns.map((x) => ((x[1] % 12) + 12) % 12))].sort((a, b) => a - b);
  const registro = (ns) => { const xs = ns.map((x) => x[1]).sort((a, b) => a - b); return xs.length ? xs[Math.floor(xs.length / 2)] : 60; };

  // Lo que toca una voz en un tramo [desde, desde + n) según su modo. `quien`: de dónde saca su material (A o B).
  function tocar(modo, v, quien, desde, n, cx) {
    const src = quien === "A" ? v.a : v.b;
    if (n <= 0 || modo === "calla" || !src || !src.length) return [];
    const mat = (d, m) => (quien === "A" ? trozo(src, cx.LA, d, m, cx.LA + d, "A") : trozo(src, cx.LB, d, m, d - cx.L, "B"));
    const a0 = desde * TC, a1 = (desde + n) * TC;
    if (modo === "igual") return mat(desde, n);
    if (modo === "medio") {   // la figura a la mitad de velocidad: cada compás de la fuente dura dos
      const res = [];
      for (const x of mat(desde, Math.ceil(n / 2))) {
        const t = a0 + (x[0] - a0) * 2;
        if (t < a1) res.push([t, x[1], x[2], Math.max(1, Math.min(x[3] * 2, a1 - t)), x[4]]);
      }
      return res;
    }
    if (modo === "insiste") {   // su nota central, cada vez más seguida y más fuerte
      const c = centro(src), res = [];
      for (let k = 0; k < n; k++) {
        const paso = acelera(k, n);
        for (let t = 0; t < TC; t += paso) res.push([a0 + k * TC + t, c, Math.round(70 + 50 * ((k * TC + t) / (n * TC))), Math.max(2, paso - 1), quien]);
      }
      return res;
    }
    if (modo === "sube") {   // la misma figura subiendo por sus grados: llega una octava arriba en el último compás
      const pcs = clases(src);
      return mat(desde, n).map((x) => {
        const k = Math.floor((x[0] - a0) / TC), g = Math.round(((k + 1) / n) * pcs.length);
        let y = subir(x[1], g, pcs);
        while (y > 120) y -= 12;
        return [x[0], y, Math.min(127, x[2] + Math.round(15 * (k + 1) / n)), x[3], quien];
      });
    }
    if (modo === "arpegio") {   // el acorde con que llega B, arpegiado en semicorcheas en el registro de la voz
      const ac = cx.acordeB.length ? cx.acordeB : clases(src), reg = registro(src), res = [];
      const notas = [];
      for (let o = -1; o <= 1; o++) for (const pc of ac) { const nn = (Math.floor(reg / 12) + o) * 12 + pc; if (nn >= reg - 5 && nn <= reg + 12) notas.push(nn); }
      notas.sort((x, y) => x - y);
      if (!notas.length) return [];
      const fig = notas.length > 2 ? [...notas, ...notas.slice(1, -1).reverse()] : notas;
      let i = 0;
      for (let t = a0; t < a1; t += TP, i++) res.push([t, fig[i % fig.length], Math.round(78 + 40 * ((t - a0) / (a1 - a0))), TP - 1, "B"]);
      return res;
    }
    if (modo === "stutter") {   // repite el comienzo de cada compás en trozos cada vez más cortos
      const base = mat(desde, n), res = [];
      for (let k = 0; k < n; k++) {
        const ini = a0 + k * TC, trozoT = acelera(k, n) * 2;
        const pedazo = base.filter((x) => x[0] >= ini && x[0] < ini + trozoT);
        const usa = pedazo.length ? pedazo : base.filter((x) => x[0] >= ini && x[0] < ini + TC).slice(0, 1).map((x) => [ini, ...x.slice(1)]);
        for (let t = 0; t < TC; t += trozoT) for (const x of usa) {
          const at = x[0] - ini + t;
          if (at < TC) res.push([ini + at, x[1], Math.min(127, Math.round(x[2] * (0.75 + 0.3 * t / TC))), Math.max(1, Math.min(x[3], trozoT - (x[0] - ini))), x[4]]);
        }
      }
      return res;
    }
    return mat(desde, n);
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
  // Bombo que se acelera: negras, corcheas y semicorcheas en el último tramo.
  function bomboAcelera(nota, desde, n, fin) {
    const res = [];
    for (let k = 0; k < n; k++) {
      const f = n === 1 ? 1 : k / (n - 1), paso = f < 0.5 ? 24 : f < 0.85 ? 12 : 6;
      for (let t = 0; t < TC; t += paso) { const abs = (desde + k) * TC + t; if (abs < fin) res.push([abs, nota, Math.round(90 + 37 * f), 3]); }
    }
    return res;
  }
  // Un beat a medio tiempo: bombo en el 1, caja en el 3, hats en corcheas (los tiempos más suaves).
  function beatMedio(d, desde, n) {
    const res = [];
    for (let k = 0; k < n; k++) {
      const b = (desde + k) * TC;
      res.push([b, BOMBO[d][0], 110, 3], [b + 48, CAJA[d][0], 100, 3]);
      for (let t = 0; t < TC; t += 12) res.push([b + t, HAT[d], t % 24 ? 80 : 55, 2]);
    }
    return res;
  }

  // A, B: {largo, c, m, inst: [{pista, notas}]}. op: {tipo, largo, break, corte, seed, destinos, bomboBuild,
  //   voces: {pista: {break, rise, fill, sale, entra, curva}}, beat: {break, rise}, fill, largoFill,
  //   vuelta: {crash, cola, voz, eco, nota, de}}.
  // Devuelve {c, m, inst: {pista: notas}, filtro: {pista: [[tick, valor o nivel]]}, vuelta: {c, m}, tramos}.
  function construir(A, B, op) {
    const tipo = TIPOS.some(([t]) => t === op.tipo) ? op.tipo : "drop";
    const r = azar(`${op.seed || 1}:${tipo}`), L = Math.max(1, Math.round(op.largo || 8)), fin = L * TC;
    const corte = lim(op.corte ?? (tipo === "suave" ? 0 : 4), 0, 16) * TP, tope = fin - corte;
    const res = {c: [], m: [], inst: {}, filtro: {}, vuelta: {c: [], m: []}, tramos: {}};
    const voces = op.voces || {}, cfg = (p) => voces[p] || {};
    const destinos = op.destinos || {}, sinte = (p) => destinos[p] || p;
    const sintesA = new Set(A.inst.map((x) => sinte(x.pista)));
    const pistas = [...new Set([...A.inst.map((x) => x.pista), ...B.inst.map((x) => x.pista)])];
    const de = (F, pista) => F.inst.find((x) => x.pista === pista);
    const V = pistas.map((p) => ({pista: p, papel: rol(p), a: (de(A, p) || {}).notas || null, b: (de(B, p) || {}).notas || null}));
    // El acorde con que llega B: lo que suena en el primer compás de su pad (o de sus voces).
    const padB = (de(B, "pads") || {}).notas || [];
    const acordeB = clases((padB.length ? padB : B.inst.flatMap((x) => x.notas)).filter((x) => x[0] < TC));
    const cx = {L, LA: A.largo, LB: B.largo, acordeB, r};
    const sigueA = (ns, desde, n) => trozo(ns, A.largo, desde, n, A.largo + desde, "A");
    const llegaB = (ns, desde, n) => trozo(ns, B.largo, desde, n, desde - L, "B");
    const maquinas = (F) => ["c", "m"].filter((d) => (F[d] || []).length);
    const maqs = [...new Set([...maquinas(A), ...maquinas(B)])];
    if (!maqs.length) maqs.push("c");
    const filtroAuto = {};

    if (tipo === "drop" || tipo === "halftime" || tipo === "barrido") {
      const nb = lim(Math.round(op.break ?? (tipo === "barrido" ? Math.ceil(L / 2) : L / 2)), 1, Math.max(1, L - 1)), nr = L - nb;
      const adios = Math.min(2, nb);
      res.tramos = {break: [0, nb], build: [nb, L], corte: corte / TP};
      // Las voces: cada una con su modo en el break y en el rise.
      const AUTO = {
        drop: {break: {melodia: "relevo", bajo: "calla", pad: "igual"}, rise: {melodia: "insiste", bajo: "calla", pad: "igual"}},
        halftime: {break: {melodia: "medio", bajo: "medio", pad: "igual"}, rise: {melodia: "igual", bajo: "calla", pad: "igual"}},
        barrido: {break: {melodia: "igual", bajo: "igual", pad: "igual"}, rise: {melodia: "igual", bajo: "igual", pad: "igual"}},
      }[tipo];
      for (const v of V) {
        const c = cfg(v.pista), ns = [];
        const mb = c.break && c.break !== "auto" ? c.break : AUTO.break[v.papel];
        const mr = c.rise && c.rise !== "auto" ? c.rise : AUTO.rise[v.papel];
        // De dónde sale el material: en el break, de A (si estaba); en el rise, de B (si está). En el barrido A sigue
        // hasta el final; el pad, lo mismo (cambia de acorde recién en B).
        const qb = v.a ? "A" : "B";
        const qr = (tipo === "barrido" || v.papel === "pad") ? (v.a ? "A" : "B") : (v.b ? "B" : "A");
        if (mb === "relevo") {   // A se despide en 2 compases y B se anuncia (con respiros)
          if (v.a) ns.push(...despedida(sigueA(v.a, 0, adios), 0, adios));
          if (v.b) ns.push(...anuncio(llegaB(v.b, adios, nb - adios), adios, nb - adios, r));
        } else if (!(tipo === "barrido" && !v.a && (!c.break || c.break === "auto"))) {
          ns.push(...tocar(mb, v, qb, 0, nb, cx));
        }
        // En el rise del drop, una voz que solo estaba en A calla (a menos que le pidas otra cosa).
        const callaRise = (!c.rise || c.rise === "auto") && tipo === "drop" && v.papel === "melodia" && !v.b;
        if (!callaRise) ns.push(...tocar(mr, v, qr, nb, nr, cx));
        if (ns.length) res.inst[v.pista] = ns;
        // El filtro automático de cada forma (si no lo dibujaste).
        if (v.papel === "melodia" || (tipo === "barrido" && v.papel === "pad")) {
          if (tipo === "drop" && v.b) filtroAuto[v.pista] = sintesA.has(sinte(v.pista))
            ? [[0, "antes"], [adios * TC - 1, "antes"], [adios * TC, "cerrado"], [nb * TC, "cerrado"], [tope - 1, "abierto"]]
            : [[0, "cerrado"], [nb * TC, "cerrado"], [tope - 1, "abierto"]];
          if (tipo === "halftime" && v.b) filtroAuto[v.pista] = [[0, "antes"], [nb * TC, "antes"], [nb * TC + 1, "cerrado"], [tope - 1, "abierto"]];
          if (tipo === "barrido") filtroAuto[v.pista] = v.a ? [[0, "antes"], [tope - 1, "hondo"]] : [[nb * TC, "cerrado"], [tope - 1, "despues"]];
        }
      }
      // El beat: su carril del break y del rise.
      const bb = (op.beat || {}).break && op.beat.break !== "auto" ? op.beat.break : {drop: "agudos", halftime: "medio", barrido: "sigue"}[tipo];
      const br = (op.beat || {}).rise && op.beat.rise !== "auto" ? op.beat.rise : {drop: op.bomboBuild ? "redoble_bombo" : "redoble", halftime: "redoble", barrido: "entra_b"}[tipo];
      for (const d of ["c", "m"]) {
        if (bb === "sigue") res[d].push(...sigueA(A[d] || [], 0, nb));
        if (bb === "agudos") res[d].push(...solo(sigueA(A[d] || [], 0, nb), AGUDOS[d]));
      }
      if (bb === "medio") for (const d of maquinas(A).length ? maquinas(A) : maqs) res[d].push(...beatMedio(d, 0, nb));
      const cajaM = maqs.includes("c") ? "c" : "m", bomboM = cajaM;
      if (br === "redoble" || br === "redoble_bombo") res[cajaM].push(...redoble(CAJA[cajaM][0], nb, nr, tope));
      if (br === "redoble_bombo") for (let k = nb; k < L; k++) for (let t = 0; t < TC; t += 24) if (k * TC + t < tope) res[bomboM].push([k * TC + t, BOMBO[bomboM][0], 112, 3]);
      if (br === "bombo") res[bomboM].push(...bomboAcelera(BOMBO[bomboM][0], nb, nr, tope));
      if (br === "sigue") for (const d of ["c", "m"]) res[d].push(...sigueA(A[d] || [], nb, nr));
      if (br === "entra_b") {   // A sigue con su bombo; de B entran los hats, después la caja, con crescendo
        const mitad = nb + Math.floor(nr / 2);
        for (const d of ["c", "m"]) {
          res[d].push(...solo(sigueA(A[d] || [], nb, nr), BOMBO[d]));
          const crece = (xs, a) => xs.map((x) => [x[0], x[1], Math.round(x[2] * (0.55 + 0.45 * (x[0] - a * TC) / Math.max(1, fin - a * TC))), x[3]]);
          res[d].push(...crece(solo(llegaB(B[d] || [], nb, nr), AGUDOS[d]), nb), ...crece(solo(llegaB(B[d] || [], mitad, L - mitad), CAJA[d]), mitad));
        }
      }
    } else if (tipo === "suave") {
      // Las voces de A salen y las de B entran; el bombo y el bajo cambian en la mitad. Por voz eliges en qué
      // compás sale A y en qué compás entra B (si no, la seed los reparte).
      const voc = [];
      for (const d of ["c", "m"]) {
        const notasA = new Set((A[d] || []).map((x) => x[1])), notasB = new Set((B[d] || []).map((x) => x[1]));
        for (const n of new Set([...notasA, ...notasB])) voc.push({d, n, ancla: BOMBO[d].includes(n), a: notasA.has(n), b: notasB.has(n)});
      }
      for (const v of V) voc.push({pista: v.pista, ancla: v.papel === "bajo", a: !!v.a, b: !!v.b});
      const sale = voc.filter((v) => v.a && !v.b && !v.ancla).sort(() => r() - 0.5), entra = voc.filter((v) => v.b && !v.a && !v.ancla).sort(() => r() - 0.5);
      const cambian = voc.filter((v) => v.a && v.b && !v.ancla).sort(() => r() - 0.5);
      sale.forEach((v, k) => { v.hasta = Math.max(1, Math.round(((k + 1) / (sale.length + 1)) * L)); });
      entra.forEach((v, k) => { v.desde = Math.min(L - 1, Math.round(((k + 1) / (entra.length + 1)) * L)); });
      cambian.forEach((v, k) => { v.hasta = v.desde = Math.max(1, Math.min(L - 1, Math.round(((k + 1) / (cambian.length + 1)) * L))); });
      const mitad = Math.round(L / 2);
      for (const v of voc) {
        const c = v.pista ? cfg(v.pista) : {};
        let hastaA = v.ancla ? mitad : v.hasta ?? (v.a ? L : 0), desdeB = v.ancla ? mitad : v.desde ?? (v.b ? 0 : L);
        if (c.sale != null && c.sale !== "") hastaA = lim(+c.sale, 0, L);
        if (c.entra != null && c.entra !== "") desdeB = lim(+c.entra, 0, L);
        if (v.pista) {
          const w = V.find((x) => x.pista === v.pista), ns = [];
          if (w.a && hastaA > 0) ns.push(...sigueA(w.a, 0, hastaA));
          if (w.b && desdeB < L) ns.push(...llegaB(w.b, desdeB, L - desdeB));
          if (w.b && !w.a && desdeB > 0 && desdeB < L && w.papel !== "bajo" && !sintesA.has(sinte(v.pista)))
            filtroAuto[v.pista] = [[desdeB * TC, "cerrado"], [fin - 1, "despues"]];
          if (ns.length) res.inst[v.pista] = (res.inst[v.pista] || []).concat(ns);
        } else {
          if (v.a && hastaA > 0) res[v.d].push(...solo(sigueA(A[v.d], 0, hastaA), [v.n]));
          if (v.b && desdeB < L) res[v.d].push(...solo(llegaB(B[v.d], desdeB, L - desdeB), [v.n]));
        }
      }
      res.tramos = {mitad};
    } else {
      // Corte con fill: A sigue; el fill ocupa el final (antes del silencio) y cada voz elige qué hace en él.
      const largoFill = lim(op.largoFill || 8, 2, 32) * TP, ff = Math.max(0, tope - largoFill), ult = Math.max(0, tope - TC);
      for (const d of ["c", "m"]) res[d].push(...sigueA(A[d] || [], 0, L));
      for (const v of V) {
        if (!v.a) continue;
        const modo = cfg(v.pista).fill || "auto", base = sigueA(v.a, 0, L);
        let ns;
        if (modo === "igual" || v.papel === "pad") ns = base;
        else if (modo === "calla") ns = base.filter((x) => x[0] < ult);
        else if (modo === "gate") ns = base.map((x) => (x[0] >= ult ? [x[0], x[1], x[2], Math.max(1, Math.round(x[3] * (1 - 0.85 * (x[0] - ult) / Math.max(1, tope - ult)))), x[4]] : x));
        else if (modo === "stutter") {
          const antes = base.filter((x) => x[0] < ff), ultima = antes[antes.length - 1] || base[0];
          ns = antes.map((x) => [x[0], x[1], x[2], Math.min(x[3], ff - x[0]), x[4]]);
          if (ultima) for (let t = ff, k = 0; t < tope; k++) { const paso = (t - ff) < largoFill / 2 ? 6 : 3; ns.push([t, ultima[1], Math.min(127, 80 + Math.round(40 * (t - ff) / largoFill)), paso - 1, "A"]); t += paso; }
        } else ns = base.filter((x) => x[0] < ff).map((x) => [x[0], x[1], x[2], Math.max(1, Math.min(x[3], ff - x[0])), x[4]]);
        if (ns.length) res.inst[v.pista] = ns;
      }
      const fill = esDelEstudio(op.fill) ? "nada" : op.fill || "caja", dCaja = maquinas(A).includes("c") ? "c" : maquinas(A)[0] || "c";
      const pasos = Math.round((tope - ff) / TP);
      // Fill de caja: corcheas en la primera mitad y semicorcheas en la segunda, en crescendo (la seed quita alguna).
      const golpes = [];
      for (let p = 0; p < pasos; p++) if (p >= pasos / 2 || p % 2 === 0) golpes.push(p);
      if (golpes.length > 5) golpes.splice(1 + Math.floor(r() * (golpes.length / 2 - 1)), 1);
      const vel = (k, n) => 62 + Math.round(60 * k / Math.max(1, n - 1));
      if (fill === "caja" || fill === "caja_toms" || fill === "toms" || fill === "stutter") {
        // Lo que tocaba A en la caja (y en el stutter, todo el beat) deja lugar al fill.
        for (const d of ["c", "m"]) res[d] = res[d].filter((x) => !(x[0] >= ff && x[0] < tope && (fill === "stutter" ? true : CAJA[d].includes(x[1]) || (fill !== "caja" && AGUDOS[d].includes(x[1])))));
      }
      const hayMC = maqs.includes("m");
      if (fill === "caja" || ((fill === "toms" || fill === "caja_toms") && !hayMC)) golpes.forEach((p, k) => res[dCaja].push([ff + p * TP, CAJA[dCaja][0], vel(k, golpes.length), 3]));
      if (fill === "toms" && hayMC) golpes.forEach((p, k) => res.m.push([ff + p * TP, TOMS[Math.min(TOMS.length - 1, Math.floor(3 * k / golpes.length))], vel(k, golpes.length), 4]));
      if (fill === "caja_toms" && hayMC) golpes.forEach((p, k) => {
        const segunda = p >= pasos / 2;
        if (segunda) res.m.push([ff + p * TP, TOMS[Math.min(2, Math.floor(3 * (p - pasos / 2) / Math.max(1, pasos / 2)))], vel(k, golpes.length), 4]);
        else res[dCaja].push([ff + p * TP, CAJA[dCaja][0], vel(k, golpes.length), 3]);
      });
      if (fill === "stutter") {   // el primer golpe de beat del fill, repetido cada vez más rápido
        for (const d of maquinas(A)) {
          const pedazo = (A[d] || []).length ? sigueA(A[d], Math.floor(ff / TC), 1).filter((x) => x[0] >= ff && x[0] < ff + 12) : [];
          const usa = pedazo.length ? pedazo : [[ff, CAJA[d][0], 100, 3]];
          for (let t = ff; t < tope;) { const paso = (t - ff) < (tope - ff) / 2 ? 6 : 3; for (const x of usa) res[d].push([t, x[1], Math.min(127, 70 + Math.round(55 * (t - ff) / Math.max(1, tope - ff))), 2]); t += paso; }
        }
      }
      res.tramos = {fill: [ff / TC, tope / TC]};
    }

    // Un fill del Estudio (remate del rise o el fill del corte): termina justo donde empieza el silencio y
    // reemplaza lo que el beat tocaba ahí (en su máquina todo; en la otra, la caja).
    const fe = op.fillNotas, usaFill = fe && fe.notas && fe.notas.length && (tipo === "corte" ? esDelEstudio(op.fill) : esDelEstudio(op.remate));
    if (usaFill) {
      const d = fe.d === "m" ? "m" : "c", otra = d === "m" ? "c" : "m", ini = Math.max(0, tope - fe.pasos * TP);
      res[d] = res[d].filter((x) => x[0] < ini || x[0] >= tope);
      res[otra] = res[otra].filter((x) => x[0] < ini || x[0] >= tope || !CAJA[otra].includes(x[1]));
      for (const [t, n, v, du] of fe.notas) if (ini + t < tope) res[d].push([ini + t, n, v, du]);
      res.tramos.remate = [ini / TC, tope / TC];
    }
    unaVozPorSinte(res.inst, destinos);
    // El silencio del final (todo calla) y nada se pasa del puente.
    // (las marcas de origen solo sirven para armar: nada sale con ellas)
    res.c = corta(res.c, tope).map((x) => x.slice(0, 4)).sort((x, y) => x[0] - y[0]); res.m = corta(res.m, tope).map((x) => x.slice(0, 4)).sort((x, y) => x[0] - y[0]);
    for (const k of Object.keys(res.inst)) { res.inst[k] = corta(res.inst[k], tope).sort((x, y) => x[0] - y[0] || x[1] - y[1]); if (!res.inst[k].length) delete res.inst[k]; }

    // Lo que suena en el silencio y el 1 de B.
    const vu = op.vuelta || {};
    if (vu.cola === "eco" || vu.cola === "sostiene") {
      const p = vu.voz && res.inst[vu.voz] ? vu.voz : Object.keys(res.inst).find((x) => rol(x) === "melodia");
      const ns = p ? res.inst[p] : null, ultima = ns && ns[ns.length - 1];
      if (ultima) {
        if (vu.cola === "sostiene") ultima[3] = fin - ultima[0] - 1;
        else {
          const eco = lim(+vu.eco || 18, 3, 48);
          for (let t = ultima[0] + eco, k = 1; t < fin; t += eco, k++) {
            const vv = Math.round(ultima[2] * Math.pow(0.68, k));
            if (vv < 18) break;
            if (t >= tope) ns.push([t, ultima[1], vv, Math.max(1, Math.min(ultima[3], eco - 1, fin - t))]);
          }
        }
        res.tramos.cola = p;
      }
    }
    if (vu.cola === "remate" && corte >= 4) {
      // Con todo callado, el lead remata: una frase corta hecha con las notas con que arranca B, en
      // semicorcheas, que crece y cae justo antes del 1 (termina en su nota central). La seed elige la forma.
      const v = V.find((x) => x.pista === vu.voz && (x.b || x.a)) || V.find((x) => x.papel === "melodia" && x.b) || V.find((x) => x.papel === "melodia" && x.a);
      if (v) {
        const src = v.b || v.a, c = centro(src), inicio = src.filter((x) => x[0] < TC).map((x) => x[1]);
        const alturas = inicio.length ? inicio : [c];
        const huecos = Math.round(corte / TP), forma = r.de(["corrida", "pregunta", "eco"]);
        const ns = res.inst[v.pista] = res.inst[v.pista] || [];
        let pasos;
        if (forma === "corrida") pasos = Array.from({length: huecos}, (_, i) => i).filter((i) => i >= huecos - 6);   // corrida hacia el 1
        else if (forma === "pregunta") pasos = [huecos - 4, huecos - 3, huecos - 1].filter((i) => i >= 0);           // corta-corta-larga
        else pasos = [0, 2, huecos - 2, huecos - 1].filter((i, k, xs) => i >= 0 && xs.indexOf(i) === k);          // llama y responde
        pasos.forEach((p, k) => {
          const ultima = k === pasos.length - 1, n = ultima ? c : alturas[k % alturas.length];
          const sig = pasos[k + 1] ?? huecos, t = tope + p * TP;
          ns.push([t, n, Math.min(127, 85 + Math.round(35 * (k + 1) / pasos.length)), Math.max(2, Math.min((sig - p) * TP - 1, fin - t - 1))]);
        });
        ns.sort((x, y) => x[0] - y[0]);
        res.tramos.cola = v.pista;
      }
    }
    if (vu.cola === "reversa") {   // un sample en reversa (crash al revés) que culmina en el 1 de B
      const d = vu.de === "c" ? "c" : "m", empieza = corte >= 4 ? tope : Math.max(0, fin - 24);
      res[d].push([empieza, lim(+vu.nota || (d === "m" ? 60 : 65), 0, 127), 112, fin - empieza]);
    }
    if (vu.crash === "m" || vu.crash === "c") res.vuelta[vu.crash].push([0, CRASH_NOTA[vu.crash], 127, 24]);

    // El filtro: el que dibujaste en cada voz, o el automático de la forma.
    for (const v of V) {
      const curva = cfg(v.pista).curva;
      if (cfg(v.pista).sinFiltro) continue;   // «Sin filtro»: el conector no toca el filtro de esta voz
      if (Array.isArray(curva) && curva.some((x) => x != null)) res.filtro[v.pista] = deCurva(curva, L);
      else if (filtroAuto[v.pista] && res.inst[v.pista]) res.filtro[v.pista] = filtroAuto[v.pista];
    }
    return res;
  }

  // Una curva dibujada (un valor 0-127 por semicorchea, null = sin dibujar) como puntos, sin repetir los iguales.
  function deCurva(curva, L) {
    const pts = [], n = Math.min(curva.length, L * 16);
    for (let i = 0; i < n; i++) {
      const v = curva[i];
      if (v == null) continue;
      const prev = pts[pts.length - 1], sig = curva[i + 1];
      if (prev && prev[1] === v && sig === v) continue;
      pts.push([i * TP, lim(Math.round(v), 0, 127)]);
    }
    return pts;
  }
  // Formas listas para el pincel: de `a` a `b` (valores), en L compases.
  function forma(nombre, L, a, b, c) {
    const n = L * 16, res = new Array(n);
    for (let i = 0; i < n; i++) {
      const f = i / Math.max(1, n - 1);
      res[i] = Math.round(nombre === "abre" ? c + (b - c) * f : nombre === "cierra" ? a + (c - a) * f : nombre === "u" ? (f < 0.5 ? a + (c - a) * f * 2 : c + (b - c) * (f - 0.5) * 2) : a);
    }
    return res;
  }

  // Un sinte (máquina + canal) no puede tocar dos líneas a la vez: si a un mismo sinte le llegan notas de A y
  // de B (de la misma pista o de dos pistas que van a él), A le cede a B en un solo punto (la primera nota de
  // B), sin superponerse. Las secuencias y el bajo quedan a una voz: cada nota termina donde empieza la
  // siguiente y no se repite la misma nota encima de sí misma. Los pads guardan sus acordes.
  function unaVozPorSinte(inst, destinos) {
    const grupos = {};
    for (const p of Object.keys(inst)) (grupos[destinos[p] || p] = grupos[destinos[p] || p] || []).push(p);
    for (const ps of Object.values(grupos)) {
      const todas = ps.flatMap((p) => inst[p]);
      const b0 = Math.min(...todas.filter((x) => x[4] === "B").map((x) => x[0]));
      if (Number.isFinite(b0)) for (const p of ps) {
        if (rol(p) === "pad" && ps.length === 1) continue;   // el pad de A y el de B en su propia pista: ya cambian solos
        inst[p] = inst[p].filter((x) => x[4] !== "A" || x[0] < b0).map((x) => x[4] === "A" ? [x[0], x[1], x[2], Math.max(1, Math.min(x[3], b0 - x[0])), x[4]] : x);
      }
      for (const p of ps) inst[p] = rol(p) === "pad" ? sinRepetidas(inst[p]) : aUnaVoz(inst[p]);
      if (ps.length > 1 && ps.some((p) => rol(p) !== "pad")) {   // dos pistas al mismo sinte: tampoco se pisan entre ellas
        const ok = new Set(aUnaVoz(ps.flatMap((p) => inst[p])));
        for (const p of ps) inst[p] = inst[p].filter((x) => ok.has(x));
      }
    }
    for (const p of Object.keys(inst)) inst[p] = inst[p].map((x) => x.slice(0, 4));
  }
  function aUnaVoz(ns) {
    const o = ns.slice().sort((x, y) => x[0] - y[0] || y[2] - x[2]), res = [];
    for (const x of o) {
      const prev = res[res.length - 1];
      if (prev && prev[0] === x[0]) continue;                       // dos notas a la vez: queda la más fuerte
      if (prev && prev[0] + prev[3] > x[0]) prev[3] = Math.max(1, x[0] - prev[0]);
      res.push(x);
    }
    return res;
  }
  function sinRepetidas(ns) {
    const o = ns.slice().sort((x, y) => x[0] - y[0]), ult = {}, res = [];
    for (const x of o) {
      const p = ult[x[1]];
      if (p && p[0] === x[0]) continue;
      if (p && p[0] + p[3] > x[0]) p[3] = Math.max(1, x[0] - p[0]);
      ult[x[1]] = x; res.push(x);
    }
    return res;
  }

  const api = {construir, unaVozPorSinte, aUnaVoz, deCurva, forma, TIPOS, CORTES, MODOS, MODOS_FILL, BEAT_BREAK, BEAT_RISE, FILLS, LARGOS_FILL,
    CRASH, COLAS, ECOS, FILLS_ESTUDIO, esDelEstudio, rol, trozo, azar, redoble};
  if (typeof module !== "undefined") module.exports = api; else raiz.Conector = api;
})(typeof window !== "undefined" ? window : globalThis);
