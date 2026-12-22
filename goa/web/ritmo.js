// Ritmo por capa (un sonido de la batería): densidad, euclídeo, azar con peso, variación y acentos.
// Funciones puras: las usa el Taller y las prueba pruebas/ritmo_capas.js con node.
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
  const DEFECTO = {modo: "estilo", densidad: 50, giro: 0, largo: 16, acento: "natural", fuerza: 60, variar: 0, semilla: 1};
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
      for (let p = 0; p < compases * 16; p++) if (patron[p % n]) nuevo(p, 100);   // un ciclo de n pasos se desfasa y vuelve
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

  // ---- Groove: las capas se componen juntas -------------------------------------------------------
  // El bombo y la caja vienen del motor (sus reglas ya están acordadas). Aquí se arma lo que va encima:
  //  · turnos: un reparto común decide qué percusión habla en cada medio compás y cuál contesta;
  //  · motivo de 2 compases que se repite, y un remate al final de la frase que toca UNA voz mientras los hats dejan aire;
  //  · un acento común para que todas las capas se inclinen hacia los mismos pasos;
  //  · el hat abierto corta al cerrado. Cada voz tiene su seed: cambiar una no mueve el motivo de las otras.
  const CELDAS = [   // medio compás (8 pasos; el 0 y el 4 son negras), de menos a más síncopa
    ["..x...x.", "......x.", "..x.....", "..x...xx", "..xx..x."],
    ["...x..x.", "..x..x..", "...x..xx", "......xx", "..xx...x", "...x...."],
    ["...x.x.x", ".x.x..x.", ".x...x.x", "...x.xx.", ".xx..x.x", ".x..x..x"]];
  const REMATES = ["....xxxx", "..x.xxxx", "...x.xxx", "x..x..xx", "..xx.xxx", "x.x.xxxx"];
  const TURNOS = [   // 4 medios compases: [perc, perc2, toms]
    ["1010", "0101", "0001"], ["1100", "0011", "0101"], ["1011", "0100", "0010"], ["1110", "0001", "0011"], ["0110", "1001", "1010"], ["1010", "0001", "0101"]];
  const HATS = [["0030003000300030", "0040004000400046"], ["6040604060406040", "0046004600460046", "6004600460046004", "6040604060406044"],
    ["6354635463546354", "7345634573456345", "6035603560356035", "6340634063406345"]];
  const HATS_SINC = ["6006006006006040", "6036036036036030", "0604060406040606"];
  const ABIERTOS = ["0080008000800080", "0080008000800080", "0080008000800086", "0080000000800000"];
  const ABIERTOS_SINC = ["0080080000800800", "0080008000080080", "0080008008000080", "0008008000080080"];
  const SHAKERS = ["5284", "6374", "4286", "5375"];
  const RIDES = ["8000800080008000", "0070007000700070", "8060806080608060", "8006008080060080"];
  const ACENTO_COMUN = [[2, 6, 10, 14], [2, 6, 11, 14], [3, 6, 10, 14], [0, 3, 6, 10, 13], [2, 7, 10, 15]];
  const sorteo = (...claves) => { let i = 0; const r = () => azar(...claves, i++); r.de = (xs) => xs[Math.floor(r() * xs.length)]; return r; };

  // {seeds, compases, densidad, sincopa, frase (0-1), cada, energia, activos: Set de voces} → {voz: [[t, fuerza, dur]]}
  function componer(o) {
    const {seeds, compases, cada = 4, energia = 4, swing = 0, humano = 0.3} = o;
    const den = o.densidad, sin = o.sincopa, fra = o.frase, activos = o.activos;
    const R = sorteo(seeds.reparto, "reparto"), turno = R.de(TURNOS), acentos = R.de(sin < 0.5 ? ACENTO_COMUN.slice(0, 3) : ACENTO_COMUN);
    const res = {}, desf = (paso) => (paso % 2 ? Math.round(swing * 3) : 0);
    const poner = (voz, paso, fuerza, sub) => {
      if (paso < 0 || paso >= compases * 16) return;
      const v = fuerza * (acentos.includes(paso % 16) ? 1.12 : 0.95) + (azar(seeds[voz], "h", paso) * 2 - 1) * 12 * humano;
      (res[voz] = res[voz] || new Map()).set(paso * 6 + (sub === undefined ? desf(paso) : sub), Math.max(18, Math.min(127, Math.round(v))));
    };
    const quitar = (voz, paso) => { if (res[voz]) for (const t of [...res[voz].keys()]) if (Math.floor(t / 6) === paso) res[voz].delete(t); };
    const nivel = (r) => { const x = sin * 2.4 + (r() - 0.5) * 1.1; return x < 0.75 ? 0 : x < 1.6 ? 1 : 2; };

    // Percusiones: motivo de 2 compases = a b a' c, solo en sus turnos.
    const TOMS = ["tom1", "tom2", "tom3"].filter((x) => activos.has(x));
    const motivo = (voz, mascara, empuje = 0) => {   // empuje: más golpes (los tres toms juntos ruedan)
      const r = sorteo(seeds[voz], voz), a = r.de(CELDAS[nivel(r)]), b = r.de(CELDAS[nivel(r)]), golpes = [];
      [a, b, a, r.de(CELDAS[Math.min(2, nivel(r) + (r() < 0.4 ? 1 : 0))])].forEach((celda, h) => {
        const habla = mascara[h] === "1" || r() < (den - 0.55) * 1.2, callo = r() < (0.35 - den) * 1.5;
        [...celda].forEach((x, i) => {
          const suerte = r();
          if (x === "x" && habla && !callo && suerte < 0.55 + den * 0.75 + empuje) golpes.push(h * 8 + i);
        });
      });
      if (!golpes.length) golpes.push(16 + 6 + r.de([0, 5, 8]));
      const fuerte = r.de(golpes);
      // El golpe que prepara a otro va suave: así se siente como un gesto y no como una metralleta.
      return golpes.map((p) => [p, p === fuerte ? 108 : golpes.includes(p + 1) ? 58 : golpes.includes(p - 1) ? 98 : 84]);
    };
    if (energia >= 3) for (const [voz, k] of [["perc", 0], ["perc2", 1], ["tom", 2]]) {
      const rueda = k === 2 && TOMS.length === 3;
      const m = motivo(voz, rueda ? "1111" : k === 2 && TOMS.length > 1 && den > 0.45 ? "1101" : turno[k], rueda ? 0.3 : 0);
      if (rueda) {   // entre gesto y gesto, golpes suaves que mantienen la rueda andando
        const r = sorteo(seeds.tom, "rueda"), hay = new Set(m.map((x) => x[0]));
        for (let p = 1; p < 32; p++) if (p % 4 && !hay.has(p) && r() < den * 0.5) m.push([p, 46]);
      }
      for (let c = 0; c < compases; c += 2) for (const [p, v] of m) poner(voz, c * 16 + p, v);
      // Evoluciona: en la segunda mitad de cada 8 compases el motivo gana un golpe de respuesta.
      if (fra > 0.35) { const r = sorteo(seeds[voz], voz, "evo"), extra = r.de([3, 7, 11, 14, 15]) + 16; for (let c = 4; c < compases; c += 8) for (let q = 0; q < 4; q += 2) if (r() < fra) poner(voz, (c + q) * 16 + extra, 62); }
    }
    // Hats, shaker y ride.
    const patron = (voz, texto, base) => { for (let c = 0; c < compases; c++) [...texto].forEach((x, i) => { if (+x) poner(voz, c * 16 + i, base + x * 9.5); }); };
    if (energia >= 2) {
      let r = sorteo(seeds.hats, "hats");
      patron("hats", sin > 0.55 && r() < sin ? r.de(HATS_SINC) : r.de(HATS[den < 0.3 ? 0 : den < 0.62 ? 1 : 2]), 26);
      r = sorteo(seeds.shaker, "shaker");
      const s = r.de(SHAKERS), saca = den < 0.35;
      patron("shaker", [...Array(16).keys()].map((i) => (saca && i % 2 ? 0 : sin > 0.65 ? [8, 3, 4][i % 3] : s[i % 4])).join(""), 14);
    }
    if (energia >= 4) {
      let r = sorteo(seeds.capa, "capa");
      patron("capa", r() < sin * 0.9 - 0.1 ? r.de(ABIERTOS_SINC) : r.de(ABIERTOS), 24);
      r = sorteo(seeds.ride, "ride");
      patron("ride", r.de(RIDES), 18);
    }
    // Remate: al final de cada frase habla una sola voz; hats, shaker y ride le dejan aire.
    const voces = ["perc", "perc2", "tom", "hats"].filter((v) => res[v] && (v === "tom" ? TOMS.length : activos.has(v)));
    for (let c = cada - 1; c < compases; c += cada) {
      const r = sorteo(seeds.reparto, "remate", c), grande = (c + 1) % 8 === 0 || c === compases - 1;
      if (!voces.length || r() >= fra * (grande ? 1.7 : 0.9)) continue;
      const v = r.de(voces.length > 1 ? voces.filter((x) => x !== "hats" || r() < 0.4) : voces) || voces[0], ini = c * 16 + 8, celda = r.de(REMATES);
      for (let i = 0; i < 8; i++) {
        for (const otra of ["perc", "perc2", "tom", "hats", "shaker", "ride"]) if (otra !== v && i >= (grande ? 2 : 4)) quitar(otra, ini + i);
        quitar(v, ini + i);
        if (celda[i] === "x") poner(v, ini + i, 62 + i * 6.5);
      }
      if (grande && r() < fra) poner(v, ini + 7, 92, 3);   // fusa final
    }
    // El abierto corta al cerrado.
    if (res.capa && res.hats && activos.has("capa")) for (const t of res.capa.keys()) quitar("hats", Math.floor(t / 6));
    // Los toms son un solo instrumento: cada golpe va a un tom, y la línea baja hacia el final del motivo.
    if (res.tom) {
      const r = sorteo(seeds.tom, "alturas"), dibujo = r.de([[2, 1, 0], [1, 2, 0], [2, 0, 1], [0, 2, 1]]), linea = [...res.tom.entries()].sort((a, b) => a[0] - b[0]);
      delete res.tom;
      let n = 0, bloque = -1;
      for (const [t, v] of linea) {
        const q = Math.floor(t / 192); if (q !== bloque) { bloque = q; n = 0; }
        if (TOMS.length) { const voz = TOMS[dibujo[n++ % 3] % TOMS.length]; (res[voz] = res[voz] || new Map()).set(t, v); }
      }
    }
    // Marcas de forma.
    res.crash = new Map(); res.fx1 = new Map(); res.fx2 = new Map();
    for (let c = 0; c < compases; c += 8) { res.crash.set(c * 96, 100); res.fx1.set((Math.min(compases, c + 8) - 1) * 96 + 72, 88); res.fx2.set((Math.min(compases, c + 4) - 1) * 96 + 84, 80); }
    return Object.fromEntries(Object.entries(res).map(([voz, m]) => [voz, [...m.entries()].filter(([t]) => t < compases * 96).sort((a, b) => a[0] - b[0]).map(([t, v]) => [t, v, 3])]));
  }

  // Qué tan bueno es un reparto: síncopa cerca de la pedida, percusión con aire, agudos sin amontonar y un motivo que cambia.
  function puntaje(o) {
    const g = componer(o), pasos = (v) => (o.activos.has(v) ? (g[v] || []).map((n) => Math.floor(n[0] / 6)) : []);
    const percs = ["perc", "perc2", "tom1", "tom2", "tom3"].flatMap(pasos), largo = o.compases * 16;
    const cuenta = Array(largo).fill(0), agudos = Array(largo).fill(0);
    percs.forEach((p) => cuenta[p]++); ["hats", "capa", "shaker", "ride"].flatMap(pasos).forEach((p) => agudos[p]++);
    const peso = (p) => (p % 4 === 0 ? 0 : p % 4 === 2 ? 0.3 : 1);
    const sinc = percs.length ? percs.reduce((s, p) => s + peso(p), 0) / percs.length : o.sincopa;
    const porCompas = percs.length / o.compases, meta = 1.5 + o.densidad * 5;
    const choques = cuenta.filter((x) => x > 1).length / Math.max(1, percs.length), barro = agudos.filter((x) => x > 2).length / largo;
    let hueco = 0, x = 0; for (const c of cuenta) { x = c ? 0 : x + 1; hueco = Math.max(hueco, x); }
    const mitad = (k) => JSON.stringify(cuenta.slice(k * 16, k * 16 + 16));
    return -Math.abs(sinc - (0.25 + o.sincopa * 0.6)) * 3 - Math.abs(porCompas - meta) / meta * 1.5 - choques * 2 - barro * 2
      - (hueco > 20 ? 0.6 : 0) - (percs.length && mitad(0) === mitad(1) ? 0.4 : 0);
  }
  const VOCES = ["bombo", "caja", "hats", "capa", "shaker", "ride", "perc", "perc2", "tom", "reparto"];
  const semillas = (al = Math.random) => Object.fromEntries(VOCES.map((v) => [v, Math.floor(al() * 0xffffff).toString(16).toUpperCase().padStart(6, "0")]));
  // «Otra idea»: prueba muchas y se queda con una de las mejores.
  function mejorIdea(o, cuantas = 60, al = Math.random) {
    const ideas = Array.from({length: cuantas}, () => { const seeds = semillas(al); return {seeds, p: puntaje(Object.assign({}, o, {seeds}))}; }).sort((a, b) => b.p - a.p);
    return ideas[Math.floor(al() * Math.max(1, Math.min(5, cuantas)))].seeds;
  }
  const api = {transformar, euclides, azar, DEFECTO, componer, puntaje, semillas, mejorIdea};
  if (typeof module !== "undefined") module.exports = api; else raiz.Ritmo = api;
})(typeof window !== "undefined" ? window : globalThis);
