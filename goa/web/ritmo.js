// Ritmo por capa (un sonido de la batería): densidad, euclídeo, azar con peso, variación y acentos; y el Engranaje.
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

  const sorteo = (...claves) => { let i = 0; const r = () => azar(...claves, i++); r.de = (xs) => xs[Math.floor(r() * xs.length)]; return r; };

  // ---- Engranaje: micro-ritmos relacionales (percusión que encaja como relojería) --------------------
  // Tres capas que ocupan los huecos de las otras: A agudos (hats, shaker, ride, abierto) conduce en 16 pasos con
  // acento en contratiempo; B percusión media (rim, clap, toms) en células de 3 o 5 que rotan sobre la rejilla;
  // C micro-clics (FX; sin FX, el rim) en un ciclo de 7 con 65-75 % de silencio. Exclusión mutua (salvo 1-2
  // acentos conjuntos por compás), sidechain relacional (si B pega fuerte, A calla o baja), ratchets de 2 o 3
  // golpes (fusas o tresillos) con rampa de fuerza, ghosts 40-65 contra acentos 110-127, largos que alternan
  // aguja y sostenido, y un ciclo de 4 compases sin fills: base · B invertida (responde C) · base con los
  // ratchets adelante · micro-silencio de 1-2 semicorcheas en todo menos el agudo. «pocket» (control) corre
  // un tick los clics hacia adelante y el abierto hacia atrás (a 24 pulsos por negra no se puede más fino).
  const CAPA_A = ["hats", "shaker", "ride", "capa"], CAPA_B = ["perc", "perc2", "tom1", "tom2", "tom3"], CAPA_C = ["fx1", "fx2"];
  function componerEngranaje(o) {
    const {seeds, compases, energia = 4} = o, den = o.densidad, sin = o.sincopa, fra = o.frase, activos = o.activos;
    const pocket = !!(o.pocket), largo = compases * 16;
    const R = sorteo(seeds.reparto, "engranaje");
    const res = {};
    const capaDe = new Map();                     // paso → [capa, fuerza] (quién lo ocupa)
    const poner = (voz, t, v, dur) => { if (t >= 0 && t < largo * 6) (res[voz] = res[voz] || new Map()).set(t, [Math.max(12, Math.min(127, Math.round(v))), dur]); };
    const vocesB = CAPA_B.filter((v) => activos.has(v)), vocesA = CAPA_A.filter((v) => activos.has(v));
    let vocesC = CAPA_C.filter((v) => activos.has(v));
    if (!vocesC.length && vocesB.includes("perc") && vocesB.length > 1) { vocesC = ["perc"]; vocesB.splice(vocesB.indexOf("perc"), 1); }   // sin FX: el rim hace de clic
    const debil = (p) => p % 4 !== 0;                      // el tiempo es del bombo (módulo aparte)
    const aguja = (r) => (r() < 0.5 ? 1 : 4);              // largo: aguja contra sostenido (lo que la máquina respete)
    // Ratchet esculpido: 2 golpes en fusas o 3 en tresillo dentro del paso, con rampa que sube o baja.
    const ratchet = (voz, paso, r, sube) => {
      const tres = r() < 0.45, rampa = tres ? (sube ? [45, 75, 115] : [115, 70, 40]) : (sube ? [60, 112] : [112, 58]);
      (tres ? [0, 2, 4] : [0, 3]).forEach((d, k) => poner(voz, paso * 6 + d, rampa[k], 1));
    };
    // B: células impares que rotan de corrido (no se reinician en cada compás).
    const planesB = vocesB.map((v) => {
      const r = sorteo(v.startsWith("tom") ? seeds.tom + v : seeds[v] || seeds.perc + v, v, "engranaje");
      const cel = r.de([3, 5, 5, 3, 5]), k = Math.max(1, Math.min(cel - 1, Math.round(cel * (0.25 + den * 0.3))));
      return {v, r, cel, patron: euclides(k, cel, Math.floor(r() * cel)), acento: Math.floor(r() * cel)};
    });
    // C: ciclo de 7 con mucho silencio (2 de 7 = 71 % vacío; con más densidad, 3 de 7 = 57 % no: máximo 2).
    const planesC = vocesC.map((v) => {
      const r = sorteo(seeds.reparto + v, v, "engranaje-c");
      return {v, r, patron: euclides(den > 0.75 && r() < 0.3 ? 3 : 2, 7, Math.floor(r() * 7))};
    });
    const probR = 0.15 + 0.1 * fra;                        // 15-25 % de los pasos débiles con ratchet
    for (let c = 0; c < compases; c++) {
      const fase4 = c % 4, base = c * 16;
      const silencio4 = fase4 === 3 ? (() => { const a = R.de([12, 13, 14]); return new Set([a, Math.min(15, a + (R() < 0.5 ? 1 : 0))]); })() : new Set();
      const pasoLibre = (p) => !capaDe.has(base + p);
      // B (pesa más: elige primero)
      if (energia >= 3) for (const pl of planesB) for (let p = 0; p < 16; p++) {
        const j = (base + p) % pl.cel;
        if (!pl.patron[j] || !debil(p) || !pasoLibre(p) || silencio4.has(p)) continue;
        if (sin > 0.3 && p % 4 === 2 && pl.r() < 0.5) continue;      // deja contratiempos a la conductora
        const acento = j === pl.acento;
        if (fase4 === 1 && acento) continue;                       // compás 2: B calla donde acentuaba (responde C)
        const v = acento ? 110 + pl.r() * 17 : 40 + pl.r() * 25;
        capaDe.set(base + p, ["B", v]);
        const enMitad = fase4 === 2 ? p < 8 : p >= 8;               // compás 3: los ratchets adelante
        if (enMitad && pl.r() < probR && !acento) ratchet(pl.v, base + p, pl.r, pl.r() < 0.6);
        else poner(pl.v, (base + p) * 6 - (pocket ? 1 : 0), v, aguja(pl.r));
      }
      // C: micro-clics en lo que queda (y en el compás 2, donde B calló sus acentos)
      if (energia >= 4) for (const pl of planesC) for (let p = 0; p < 16; p++) {
        const j = (base + p) % 7;
        const responde = fase4 === 1 && planesB.some((b) => (base + p) % b.cel === b.acento && b.patron[(base + p) % b.cel]) && debil(p);
        if ((!pl.patron[j] && !responde) || !debil(p) || !pasoLibre(p) || silencio4.has(p)) continue;
        const v = responde ? 96 + pl.r() * 20 : 40 + pl.r() * 30;
        capaDe.set(base + p, ["C", v]);
        if (!responde && pl.r() < probR * 0.7 && (fase4 === 2 ? p < 8 : true)) ratchet(pl.v, base + p, pl.r, pl.r() < 0.5);
        else poner(pl.v, (base + p) * 6 - (pocket ? 1 : 0), v, 1);
      }
      // A: la conductora, con sidechain relacional; 1-2 acentos conjuntos por compás quedan a todo.
      if (energia >= 2) {
        const rA = sorteo(seeds.hats, "engranaje-a"), juntos = new Set();
        const guia = sorteo(seeds.hats, "engranaje-guia").de([[2, 6, 10, 14], [2, 6, 10, 14], [2, 6, 11, 14], [2, 7, 10, 14], [3, 6, 10, 13], [2, 6, 10, 15]]);
        const choques = guia.filter((p) => capaDe.has(base + p) && capaDe.get(base + p)[1] >= 105);
        choques.slice(0, rA() < 0.5 ? 1 : 2).forEach((p) => juntos.add(p));
        const conducir = (voz, p, v, dur, retraso = 0) => {
          const otro0 = capaDe.get(base + p), antes = capaDe.get(base + p - 1);
          const otro = otro0 && otro0[0] !== "A" ? otro0 : null;   // dentro de la capa A no hay exclusión
          if (otro && !juntos.has(p)) return;                    // exclusión: el agudo deja el paso (salvo acento conjunto)
          if (voz === "capa" && res.hats) res.hats.delete((base + p) * 6);   // el abierto reemplaza al cerrado en ese paso
          if (antes && antes[1] >= 100 && !juntos.has(p)) v = Math.min(v, 52);   // sidechain: tras un golpe fuerte, baja
          poner(voz, (base + p) * 6 + retraso, v, dur);
          if (!otro) capaDe.set(base + p, ["A", v]);
        };
        if (vocesA.includes("hats") || vocesA.includes("ride")) {
          const voz = vocesA.includes("hats") ? "hats" : "ride", forma = rA.de([[118, 112, 122, 110], [124, 108, 116, 120]]);
          guia.forEach((p, i) => conducir(voz, p, forma[i], i % 2 ? 4 : 1));
          const ghosts = euclides(Math.round(2 + den * 5), 16, Math.floor(rA() * 16));
          const vozG = voz === "hats" && vocesA.includes("ride") ? "ride" : voz;   // con los dos: el ride hace los ghosts
          ghosts.forEach((x, p) => { if (x && p % 2 && !silencio4.has(p) && !capaDe.has(base + p)) conducir(vozG, p, 40 + rA() * 25, 1); });
        }
        if (vocesA.includes("shaker")) for (let p = 1; p < 16; p += 2) {
          if (capaDe.has(base + p) || silencio4.has(p)) continue;
          if (rA() < 0.2 + den * 0.5) conducir("shaker", p, 40 + rA() * 22, 1);
        }
        if (vocesA.includes("capa") && (c % 2 === 1 || den > 0.6))   // el abierto: resonante, un tick atrás con pocket
          conducir("capa", rA.de([6, 14]), 104, 4, pocket ? 1 : 0);
      }
    }
    const out = Object.fromEntries(Object.entries(res).map(([voz, m]) => [voz, [...m.entries()].sort((a, b) => a[0] - b[0]).map(([t, [v, d]]) => [t, v, d])]));
    return aflojar(asegurar(out, o, energia), activos);
  }
  // Como mucho 2 pasos por compás con dos capas a la vez: en los demás cede el agudo (sin dejar muda a una voz).
  function aflojar(g, activos) {
    const capa = (v) => (CAPA_A.includes(v) ? "A" : CAPA_C.includes(v) ? "C" : "B"), por = new Map();
    for (const [v, ns] of Object.entries(g)) if (activos.has(v)) for (const [t] of ns) { const p = Math.floor(t / 6); por.set(p, (por.get(p) || new Set()).add(v)); }
    const cuenta = {};
    for (const p of [...por.keys()].sort((a, b) => a - b)) {
      const vs = [...por.get(p)], c = Math.floor(p / 16);
      if (new Set(vs.map(capa)).size < 2 || (cuenta[c] = (cuenta[c] || 0) + 1) <= 2) continue;
      const capas = ["A", "C", "B"].filter((k) => vs.some((v) => capa(v) === k));
      for (const k of capas.slice(0, -1)) for (const v of vs.filter((x) => capa(x) === k)) {
        const quedan = g[v].filter(([t]) => Math.floor(t / 6) !== p);
        if (quedan.length) g[v] = quedan;
      }
    }
    return g;
  }

  // Ningún sonido encendido queda mudo: el que no salió toma unos golpes en pasos libres, según su papel
  // (el motor se adapta a la formación, no la cambia). El crash, al comienzo del patrón.
  const AGUDOS = ["hats", "shaker", "ride", "capa"];
  function asegurar(g, o, energia = 4) {
    const largo = o.compases * 16, usados = new Set(), agudosEn = new Set();
    const act = o.activos || new Set();
    for (const [v, ns] of Object.entries(g)) if (act.has(v)) for (const [t] of ns) (AGUDOS.includes(v) ? agudosEn : usados).add(Math.floor(t / 6));
    const r = sorteo((o.seeds || {}).reparto || "x", "asegurar");
    for (const v of o.activos || []) {
      if (g[v] && g[v].length) continue;
      if (v === "crash") { g.crash = [[0, 100, 4]]; continue; }
      const agudo = AGUDOS.includes(v);
      if ((agudo && energia < 2) || (!agudo && energia < 3)) continue;   // las capas apagadas a propósito no se llenan
      const lugares = agudo ? (v === "capa" ? [6, 14, 2, 10, 3, 7, 11, 15] : [3, 7, 11, 15, 1, 5, 9, 13, 2, 6, 10, 14]) : [3, 7, 11, 14, 6, 10, 15, 2];
      const res = [];
      for (let c = 0; c < o.compases; c++) {
        const cuantos = agudo ? 2 + Math.round(o.densidad * 2) : 1 + (c % 2 === 1 && o.densidad > 0.5 ? 1 : 0);
        let puestos = 0;
        const orden = lugares.slice().sort(() => r() - 0.5);
        // Primero pasos libres; si la grilla está llena, un agudo puede sumarse a otro agudo y, como último
        // recurso, un golpe por compás par aunque comparta paso (que suene antes que quedar mudo).
        const pruebas = [(paso) => !usados.has(paso) && !agudosEn.has(paso), (paso) => !usados.has(paso)];
        for (const vale of pruebas) for (const p of orden) {
          if (puestos >= cuantos) break;
          const paso = c * 16 + p;
          if (paso >= largo || !vale(paso) || res.some((x) => x[0] === paso * 6)) continue;
          (agudo ? agudosEn : usados).add(paso); puestos++;
          res.push([paso * 6, agudo ? 40 + Math.round(r() * 24) : (puestos === 1 ? 110 + Math.round(r() * 14) : 44 + Math.round(r() * 20)), 2]);
        }
      }
      if (!res.length) {
        // Grilla llena: un golpe cada 4 compases, compartiendo paso en el compás que menos choques tenga
        // (así el Engranaje no pasa de 2 encuentros por compás), antes que quedar mudo.
        const ocup = {};
        for (const [w, ns] of Object.entries(g)) if (act.has(w)) for (const [t] of ns) { const q = Math.floor(t / 6); ocup[q] = (ocup[q] || 0) + 1; }
        const choques = (c) => Object.keys(ocup).filter((q) => Math.floor(q / 16) === c && ocup[q] > 1).length;
        for (let c0 = 0; c0 < o.compases; c0 += 4) {
          const cands = [];
          for (let c = c0; c < Math.min(o.compases, c0 + 4); c++) for (const p of lugares) {
            const q = c * 16 + p;
            if (ocup[q] === 1) cands.push([choques(c), r(), q]);
          }
          cands.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
          if (cands.length && cands[0][0] < 2) { const q = cands[0][2]; res.push([q * 6, agudo ? 52 : 100, 2]); ocup[q] = 2; }
        }
      }
      if (res.length) g[v] = res.sort((a, b) => a[0] - b[0]);
    }
    return g;
  }

  // Redobles y fusas: «no» deja todo en la grilla y abre las corridas; «final» los permite solo en la
  // segunda mitad del último compás de cada frase; «todos» no toca nada. El swing (pasos impares) se respeta.
  const CORRIDOS = ["hat", "shaker", "ride"];   // estos van corridos a propósito
  function redobles(notas, papel, cada, modo, swing) {
    if (modo === "todos") return notas;
    const sw = Math.round((swing || 0) * 3), paso = (t) => Math.floor(t / 6);
    const libre = (t) => modo === "final" && Math.floor(paso(t) / 16) % cada === cada - 1 && paso(t) % 16 >= 8;
    let res = notas.filter(([t]) => t % 6 === 0 || (paso(t) % 2 === 1 && t % 6 === sw) || libre(t));
    if (CORRIDOS.includes(papel)) return res;
    res.sort((a, b) => a[0] - b[0]);
    const fuera = new Set();
    for (let i = 0; i < res.length;) {   // 3 o más pasos seguidos: queda uno sí y uno no
      let j = i;
      while (j + 1 < res.length && paso(res[j + 1][0]) - paso(res[j][0]) === 1) j++;
      if (j - i >= 2) for (let k = i + 1; k <= j; k += 2) if (!libre(res[k][0]) && k !== j) fuera.add(k);
      i = j + 1;
    }
    return res.filter((_, k) => !fuera.has(k));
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
  const api = {tramos, extender, conFills, MASCARAS, componerEngranaje, CAPA_A, CAPA_B, CAPA_C, redobles, transformar, euclides, azar, DEFECTO};
  if (typeof module !== "undefined") module.exports = api; else raiz.Ritmo = api;
})(typeof window !== "undefined" ? window : globalThis);
