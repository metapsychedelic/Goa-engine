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
  const ACENTO_COMUN = [[2, 6, 10, 14], [2, 6, 11, 14], [3, 6, 10, 14], [0, 3, 6, 10, 13], [2, 7, 10, 15]];
  const sorteo = (...claves) => { let i = 0; const r = () => azar(...claves, i++); r.de = (xs) => xs[Math.floor(r() * xs.length)]; return r; };

  // ---- Vocabulario por estilo ----------------------------------------------------------------------
  // Cada estilo tiene sus propios hats, abiertos, shakers, rides y células de percusión: lo que lo hace sonar a ese
  // estilo. 16 pasos con la fuerza de 0 a 9; un texto de otro largo es un ciclo que se desfasa contra el compás.
  // La seed elige una línea cercana a la densidad y la síncopa pedidas, la muta y le escribe una respuesta.
  const L = {
    contra: ["0090009000900090", "0090009000900094", "0092009000920090", "0390009003900096", "0090029000900290", "0090009300900390"],
    ocho: ["4090409040904090", "7090409070904090", "5090509050905096", "4090409340904093", "3080308030903090"],
    corre: ["3264326432643264", "5294529452945294", "7345634573456345", "4394439443944396", "9354635493546354", "5384539453845396"],
    huecos: ["0494049404940494", "0093009300930093", "0490049004900490", "0394009403940094", "0094039400940394"],
    galope: ["9053905390539053", "4093409340934093", "9035003590350035", "0953095309530953", "5093509050935093"],
    tres: ["9009009009009090", "0900900900900909", "9039039039039030", "900", "090030", "930630930360"],
    impar: ["90300", "0903060", "9030600", "0090300603", "03090060", "09003060900"],
    roto: ["9003904009030940", "0930090309300903", "9030090030900906", "0903004009039040", "0090390000930309", "9300930030093009"],
    clave: ["9003009000903000", "0090030090030090", "0309003090030900", "3009003009003090"],
    poco: ["0000009000000090", "0090000000900000", "0000009000000093", "0030009000000090", "0000900000009000", "0090000300900000"],
    swing: ["9003900390039003", "0093009000930090", "6093600360936003", "0093900300939003", "3093009330930093"]};
  const AB = {firme: ["0080008000800080", "0080008000800086", "0060008000600080"], fin: ["0000000000000080", "0000000000800000", "0000008000000000", "0000000000000806"],
    dos: ["0080000000800000", "0000008000000080", "0080000000000080"], cruza: ["0080080000800800", "0008000000080000", "0080008008000080", "0800008000080000", "0000080000000800"],
    ciclo: ["000000008000", "0000080000", "00000080000000"]};
  const SH = {corre: ["5284528452845284", "6374637463746374", "7343734373437343", "5375537553755375"], alza: ["2468246824682468", "3579357935793579"],
    contra: ["0080008000800080", "2080208020802080", "0484048404840484"], huecos: ["0707070707070707", "0370037003700370", "6006600660066006", "0670067006700670"],
    tres: ["833", "803", "8335833583358334", "800500"], roto: ["7050070570500705", "0705007050700507", "7007050070070507"], impar: ["80503", "7030500", "805"], poco: ["0000700000007000", "0050005000500050", "0007000000070000"]};
  const RI = {negras: ["8000800080008000", "8040804080408040"], contra: ["0070007000700070", "0070007000700075"], tres: ["8008008008008080", "800", "800400"],
    campana: ["8060806080608060", "8066806680668066", "8060086008608060"], roto: ["8006008080060080", "0080080080080080", "8003008000800300"], poco: ["8000000080000000", "0000000080000000"]};
  const junta = (g, ...ks) => ks.flatMap((k) => g[k]);
  const CEL = {
    tribal: [["x..x..x.", "..x..x..", "x..x...."], ["x..x..xx", ".x.x..x.", "..xx..x.", "x.xx..x."], [".xx.xx.x", "x.xx.xx.", ".x.xx.xx"]],
    tres: [["...x..x.", "..x..x..", "x..x..x."], [".x..x..x", "..x..x.x", "...x..xx"], [".x.xx..x", "x.x..x.x", ".xx..x.x"]],
    seco: [["......x.", "......x.", "..x....."], ["...x....", ".......x", "...x..x."], [".x.....x", "...x...x", ".....x.x"]],
    denso: [["..x...x.", "..xx..x."], ["...x..xx", "..xx.x.x", ".x.x.xx."], [".xxx.x.x", "xx.x.xx.", ".x.xxx.x", ".xx.x.xx"]],
    swing: [["..x...x.", "...x..x."], ["...x...x", "...x..xx", "..xx...x"], [".x.x...x", "...x.x.x"]]};
  const LIBRE = {hats: junta(L, "contra", "ocho", "corre", "huecos", "galope", "tres", "poco"), capa: junta(AB, "firme", "dos", "fin", "cruza"),
    shaker: junta(SH, "corre", "alza", "contra", "huecos", "tres", "poco"), ride: junta(RI, "negras", "contra", "tres", "campana", "poco")};
  const VOCAB = {
    psy: {hats: junta(L, "contra", "ocho"), capa: junta(AB, "firme", "fin", "dos"), shaker: junta(SH, "corre", "contra", "poco"), ride: junta(RI, "contra", "poco"), celdas: "seco"},
    goa: {hats: junta(L, "corre", "galope", "huecos"), capa: junta(AB, "firme", "dos"), shaker: junta(SH, "corre", "alza", "huecos"), ride: junta(RI, "negras", "campana")},
    progre: {hats: junta(L, "contra", "poco", "swing"), capa: junta(AB, "fin", "dos"), shaker: junta(SH, "contra", "alza", "poco"), ride: junta(RI, "poco", "contra"), celdas: "seco"},
    full: {hats: junta(L, "corre", "ocho", "galope"), capa: junta(AB, "firme"), shaker: junta(SH, "corre", "alza", "tres"), ride: junta(RI, "campana", "negras", "contra"), celdas: "denso"},
    minimal: {hats: junta(L, "poco", "contra"), capa: junta(AB, "fin", "dos"), shaker: junta(SH, "poco", "contra", "huecos"), ride: RI.poco, celdas: "seco"},
    hipno: {hats: junta(L, "tres", "impar"), capa: junta(AB, "ciclo", "cruza"), shaker: junta(SH, "tres", "impar"), ride: junta(RI, "tres", "poco"), celdas: "tres"},
    swing: {hats: junta(L, "swing", "clave"), capa: junta(AB, "dos", "cruza"), shaker: junta(SH, "huecos", "roto"), ride: junta(RI, "campana", "roto"), celdas: "swing"},
    cruzado: {hats: junta(L, "clave", "tres"), capa: junta(AB, "cruza", "ciclo"), shaker: junta(SH, "tres", "huecos"), ride: junta(RI, "tres", "roto"), celdas: "tres"},
    tribal: {hats: junta(L, "clave", "galope", "poco"), capa: junta(AB, "cruza", "fin"), shaker: junta(SH, "roto", "tres", "alza"), ride: junta(RI, "roto", "poco"), celdas: "tribal"},
    forest: {hats: junta(L, "roto", "impar", "huecos"), capa: junta(AB, "ciclo", "cruza"), shaker: junta(SH, "impar", "roto", "huecos"), ride: junta(RI, "roto", "tres"), celdas: "denso"},
    oscuro: {hats: junta(L, "roto", "galope"), capa: junta(AB, "cruza", "fin", "ciclo"), shaker: junta(SH, "roto", "impar", "corre"), ride: junta(RI, "roto", "tres"), celdas: "denso"},
    roto: {hats: junta(L, "roto", "swing", "clave"), capa: junta(AB, "cruza", "fin"), shaker: junta(SH, "roto", "huecos"), ride: junta(RI, "roto"), celdas: "swing"},
    intel: {hats: junta(L, "contra", "poco", "clave"), capa: junta(AB, "fin", "dos"), shaker: junta(SH, "poco", "contra", "tres")},
    poli: {hats: junta(L, "impar", "tres"), capa: AB.ciclo, shaker: junta(SH, "impar", "tres")},
    quir: {hats: junta(L, "poco", "clave"), capa: junta(AB, "fin", "ciclo"), shaker: junta(SH, "poco", "impar")},
    micro: {hats: junta(L, "swing", "huecos", "galope"), capa: junta(AB, "fin", "cruza"), shaker: junta(SH, "huecos", "roto", "corre")},
    idm: {hats: junta(L, "impar", "roto", "clave"), capa: junta(AB, "ciclo", "cruza"), shaker: junta(SH, "impar", "roto")}};
  const vocabDe = (o) => Object.assign({}, LIBRE, VOCAB[o.estilo]);
  const golpesDe = (t) => [...t].filter((x) => +x).length / t.length * 16;
  const sincDe = (t) => { const n = t.length % 2 ? t + t : t, g = [...n].map((x, i) => (+x ? i : -1)).filter((i) => i >= 0); return g.length ? g.filter((i) => i % 2).length / g.length : 0; };
  // Un gesto chico: saca un golpe suave, suma un ghost, corre uno o cambia el acento. `firme` (estilos rectos): los
  // golpes fuertes no se mueven.
  function mutar(texto, r, firme) {
    const x = [...texto].map(Number), todos = x.map((v, i) => (v ? i : -1)).filter((i) => i >= 0), hay = firme ? todos.filter((i) => x[i] < 7) : todos, libre = x.map((v, i) => (v ? -1 : i)).filter((i) => i >= 0);
    const debil = hay.slice().sort((a, b) => x[a] - x[b])[0], que = r.de(["saca", "suma", "corre", "corre", "acento"]);
    if (que === "saca" && hay.length && todos.length > 2) x[debil] = 0;
    else if (que === "suma" && libre.length) x[r.de(libre)] = 3 + Math.floor(r() * 3);
    else if (que === "corre" && hay.length) { const a = r.de(hay), b = (a + (r() < 0.5 ? 1 : x.length - 1)) % x.length; if (!x[b]) { x[b] = x[a]; x[a] = 0; } }
    else if (hay.length > 1) { const a = r.de(hay), b = r.de(hay); [x[a], x[b]] = [x[b], x[a]]; }
    return x.join("");
  }
  // La línea entera de una voz: 2 compases (la línea y su respuesta); con frase, el 4º compás cierra distinto.
  const META = {hats: [2, 12], shaker: [3, 13], capa: [1, 3.5], ride: [1.5, 7]};
  function lineaDe(voz, lista, r, o) {
    const [a, b] = META[voz], meta = a + (b - a) * o.densidad;
    // El azar pesa: con los mismos controles, otra seed llega a otra línea y no siempre a la más cercana.
    const base = lista.map((t) => [Math.abs(golpesDe(t) - meta) * 0.6 + Math.abs(sincDe(t) - o.sincopa * 0.8) * 2 + r() * 5, t]).sort((x, y) => x[0] - y[0])[0][1];
    const firme = o.sincopa < 0.35, otra = (t) => mutar(t, r, firme);
    const uno = r() < 0.6 ? otra(base) : base, dos = r() < 0.7 ? otra(uno) : uno, cierre = otra(otra(dos)), cierra = r() < o.frase;
    const res = [], ciclo = base.length !== 16;
    for (let p = 0; p < o.compases * 16; p++) {
      const c = Math.floor(p / 16), t = c % 4 === 3 && cierra ? cierre : c % 2 ? dos : uno;
      const v = +(ciclo ? uno[p % uno.length] : t[p % 16]);       // un ciclo no se corta: se desfasa solo
      if (v) res.push([p, v]);
    }
    return res;
  }

  // {seeds, compases, densidad, sincopa, frase (0-1), cada, energia, activos: Set de voces, estilo} → {voz: [[t, fuerza, dur]]}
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
    const V = vocabDe(o), CELDAS_ = CEL[V.celdas] || CELDAS;
    const nivel = (r) => { const x = sin * 2.4 + (r() - 0.5) * 1.1; return x < 0.75 ? 0 : x < 1.6 ? 1 : 2; };

    // Percusiones: motivo de 2 compases = a b a' c, solo en sus turnos.
    const TOMS = ["tom1", "tom2", "tom3"].filter((x) => activos.has(x));
    const motivo = (voz, mascara, empuje = 0) => {   // empuje: más golpes (los tres toms juntos ruedan)
      const r = sorteo(seeds[voz], voz), a = r.de(CELDAS_[nivel(r)]), b = r.de(CELDAS_[nivel(r)]), golpes = [];
      [a, b, a, r.de(CELDAS_[Math.min(2, nivel(r) + (r() < 0.4 ? 1 : 0))])].forEach((celda, h) => {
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
    for (const [voz, min, base] of [["hats", 2, 26], ["shaker", 2, 14], ["capa", 4, 24], ["ride", 4, 18]]) {
      if (energia < min) continue;
      const linea = lineaDe(voz, V[voz], sorteo(seeds[voz], voz, "linea"), {densidad: den, sincopa: sin, frase: fra, compases});
      const corrido = linea.length > compases * 12;
      for (const [p, v] of linea) poner(voz, p, base + v * 9.5, corrido ? 0 : undefined);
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
    return asegurar(Object.fromEntries(Object.entries(res).map(([voz, m]) => [voz, [...m.entries()].filter(([t]) => t < compases * 96).sort((a, b) => a[0] - b[0]).map(([t, v]) => [t, v, 3])])), o, o.energia ?? 4);
  }

  // ---- Fino: minimal inteligente y ritmos quirúrgicos ----------------------------------------------
  // Pocos golpes, cada uno con su lugar: cada percusión tiene su ciclo (5, 7, 9, 11… pasos: polimetría) que puede
  // correrse un paso por frase (fase), condiciones por golpe (cada 2, la 2ª de 4…), nunca dos percusiones en el mismo
  // paso, un compás de silencio por frase para una voz, un solo ratchet exacto (fusa en la grilla) como firma, y
  // fuerzas diseñadas (acento y ghost), casi sin azar humano.
  const PUNTUALES = ["perc", "perc2", "tom1", "tom2", "tom3", "fx1", "fx2"];
  const CONDS = ["siempre", "siempre", "siempre", "1:2", "2:2", "1:4", "3:4"];
  const vale = (cond, c) => ({siempre: true, "1:2": c % 2 === 0, "2:2": c % 2 === 1, "1:4": c % 4 === 0, "3:4": c % 4 === 2})[cond];
  function componerFino(o) {
    const {seeds, compases, cada = 4, energia = 4, humano = 0.1} = o, den = o.densidad, sin = o.sincopa, fra = o.frase, activos = o.activos;
    const res = {}, ocupado = new Map(), largo = compases * 16;
    const poner = (voz, t, v) => { if (t >= 0 && t < largo * 6) (res[voz] = res[voz] || new Map()).set(t, Math.max(12, Math.min(127, Math.round(v + (azar(seeds.reparto, voz, t) * 2 - 1) * 8 * humano)))); };
    const R = sorteo(seeds.reparto, "fino"), voces = PUNTUALES.filter((v) => activos.has(v));
    const calla = voces.length > 1 ? Object.fromEntries([...Array(Math.ceil(compases / cada)).keys()].map((f) => [f * cada + cada - 2, R.de(voces)])) : {};
    // Primero las de ciclo más largo: las que más se notan eligen lugar.
    const planes = voces.map((v) => {
      const r = sorteo(v.startsWith("tom") ? seeds.tom + v : v.startsWith("fx") ? seeds.reparto + v : seeds[v], v, "fino");
      const ciclo = v.startsWith("fx") ? r.de([16, 32]) : sin > 0.45 ? r.de([5, 7, 9, 11, 13, 6, 10]) : r.de([16, 16, 8, 12, 6]);
      const k = Math.max(1, Math.round(ciclo * (0.1 + den * 0.32) * (v.startsWith("fx") ? 0.35 : 1)));
      const giro = Math.floor(r() * ciclo), patron = euclides(k, ciclo, giro);
      const golpes = patron.map((x, i) => (x ? i : -1)).filter((i) => i >= 0);
      const conds = golpes.map(() => (r() < fra * 0.8 ? r.de(CONDS) : "siempre"));
      const fuerzas = golpes.map((_, i) => (i === 0 ? 112 : r.de([44, 58, 72, 88, 100])));
      return {v, r, ciclo, golpes, conds, fuerzas, fase: r() < sin * 0.7 ? 1 : 0, firma: r() < fra ? r.de(golpes) : -1};
    }).sort((a, b) => b.ciclo - a.ciclo);
    for (const p of planes) for (let paso = 0; paso < largo; paso++) {
      const c = Math.floor(paso / 16), j = (((paso - p.fase * Math.floor(c / cada)) % p.ciclo) + p.ciclo) % p.ciclo, i = p.golpes.indexOf(j);
      if (i < 0 || !vale(p.conds[i], c) || calla[c] === p.v || ocupado.has(paso)) continue;
      if (sin > 0.3 && paso % 4 === 0 && !p.v.startsWith("tom")) continue;   // el bombo es del bombo
      ocupado.set(paso, p.v); poner(p.v, paso * 6, p.fuerzas[i]);
      if (j === p.firma && c % cada === cada - 1 && !ocupado.has(paso + 1)) poner(p.v, paso * 6 + 3, p.fuerzas[i] * 0.62);   // ratchet exacto
    }
    // Hats, shaker, abierto y ride: del vocabulario del estilo. El abierto corta al cerrado.
    const V = vocabDe(o);
    for (const [voz, min, base, k] of [["hats", 2, 22, 8], ["shaker", 2, 14, 5.5], ["capa", 4, 22, 7], ["ride", 4, 14, 6]]) {
      if (energia < min || (voz === "ride" && den <= 0.7)) continue;
      for (const [p, v] of lineaDe(voz, V[voz], sorteo(seeds[voz], voz, "linea"), {densidad: den, sincopa: sin, frase: fra, compases})) {
        poner(voz, p * 6, base + v * k);
        if (voz === "capa" && res.hats) res.hats.delete(p * 6);
      }
    }
    return asegurar(Object.fromEntries(Object.entries(res).map(([voz, m]) => [voz, [...m.entries()].sort((a, b) => a[0] - b[0]).map(([t, v]) => [t, v, 2])])), o, energia);
  }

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

  // Qué tan bueno es un reparto: síncopa cerca de la pedida, percusión con aire, agudos sin amontonar y un motivo que cambia.
  function puntaje(o) {
    const g = o.hecho || hacerCon(o), pasos = (v) => (o.activos.has(v) ? (g[v] || []).map((n) => Math.floor(n[0] / 6)) : []);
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
  // hats2 y capa2: el hat y el abierto de la MC-101 cuando la Circuit ya lleva los suyos (segundaVoz).
  const VOCES = ["bombo", "caja", "hats", "capa", "shaker", "ride", "perc", "perc2", "tom", "reparto", "hats2", "capa2"];
  const semillas = (al = Math.random) => Object.fromEntries(VOCES.map((v) => [v, Math.floor(al() * 0xffffff).toString(16).toUpperCase().padStart(6, "0")]));
  const hacerCon = (o) => (o.engranaje ? componerEngranaje : o.fino ? componerFino : componer)(o);
  // Cuánto cambia el ritmo de una idea a otra, de 0 (los mismos pasos) a 1: por voz, sobre 4 compases.
  const PERCS = ["perc", "perc2", "tom1", "tom2", "tom3"];
  function distancia(g, h, activos) {
    const grupos = [["hats"], ["capa"], ["shaker"], ["ride"], PERCS].map((vs) => vs.filter((v) => activos.has(v))).filter((vs) => vs.length);
    const de = (x, vs) => new Set(vs.flatMap((v) => (x[v] || []).map((n) => Math.floor(n[0] / 6))).filter((p) => p < 64));
    const ds = grupos.map((vs) => { const a = de(g, vs), b = de(h, vs), u = new Set([...a, ...b]).size; return u ? 1 - [...a].filter((p) => b.has(p)).length / u : 0; });
    return ds.length ? ds.reduce((s, x) => s + x, 0) / ds.length : 0;
  }
  // La segunda voz: el hat o el abierto de la otra máquina. Tiene su seed y su línea propia, más suave, y cede el
  // paso donde ya toca la principal: las dos suenan como un solo ritmo entrelazado y no como la misma nota doblada.
  function segundaVoz(voz, principal, o) {
    const seed = o.seeds[voz + "2"] || o.seeds[voz] + "2", r = sorteo(seed, voz, "segunda"), total = o.compases * 16;
    const suena = new Set(principal.map((t) => Math.floor(t / 6)));
    if (!suena.size) return [];
    const V = vocabDe(o), swing = o.swing || 0, humano = o.humano ?? 0.3, res = new Map();
    const lleno = suena.size > total * 0.7;     // la principal va corrida: la segunda acentúa unos pocos pasos
    const lista = voz === "capa" ? junta(AB, "fin", "dos", "cruza", "ciclo") : lleno ? junta(L, "clave", "tres", "poco") : [...V.hats, ...junta(L, "huecos", "impar", "roto", "clave", "galope")];
    let golpes = lineaDe(voz, lista, r, {densidad: voz === "capa" ? 0.3 : Math.max(0.35, o.densidad), sincopa: Math.max(0.6, o.sincopa), frase: o.frase, compases: o.compases});
    const vive = (p) => { const m = Math.floor(p / 8); for (let i = m * 8; i < m * 8 + 8; i++) if (suena.has(i)) return true; return false; };   // si la principal calla (remate), ella también
    if (!lleno) golpes = golpes.filter(([p]) => !suena.has(p));
    if (voz === "hats") golpes = golpes.filter(([p]) => vive(p));
    if (golpes.length < o.compases) {           // quedó casi vacía: contesta en los huecos
      const libres = [3, 7, 11, 15, 1, 5, 9, 13, 6, 14, 2, 10].sort(() => r() - 0.5);
      const hay = new Set(golpes.map((g) => g[0]));
      for (let c = 0; c < o.compases; c++) for (const p of libres.filter((p) => !suena.has(c * 16 + p) && !hay.has(c * 16 + p)).slice(0, voz === "capa" ? 1 : 3)) golpes.push([c * 16 + p, 5]);
    }
    for (const [p, v] of golpes) if (p < total)
      res.set(p * 6 + (p % 2 && !lleno ? Math.round(swing * 3) : 0), Math.max(18, Math.min(voz === "capa" ? 90 : 84, Math.round(22 + v * 6.5 + (azar(seed, "h", p) * 2 - 1) * 12 * humano))));
    return [...res.entries()].sort((a, b) => a[0] - b[0]).map(([t, v]) => [t, v, 3]);
  }
  // «Otra idea»: prueba muchas y se queda con una de las mejores. Con `evitar` (los beats anteriores, ya compuestos)
  // también cuenta alejarse de ellos: que otra seed se oiga como otro ritmo.
  function mejorIdea(o, cuantas = 60, al = Math.random) {
    const ideas = Array.from({length: cuantas}, () => { const seeds = semillas(al), hecho = hacerCon(Object.assign({}, o, {seeds}));
      const lejos = (o.evitar || []).length ? Math.min(...o.evitar.map((g, i) => distancia(hecho, g, o.activos) * (1 + i * 0.25))) : 0;
      return {seeds, p: puntaje(Object.assign({}, o, {seeds, hecho})) + lejos * 4}; }).sort((a, b) => b.p - a.p);
    return ideas[Math.floor(al() * Math.max(1, Math.min(5, cuantas)))].seeds;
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
  const api = {tramos, extender, conFills, MASCARAS, componerFino, componerEngranaje, CAPA_A, CAPA_B, CAPA_C, redobles, transformar, euclides, azar, DEFECTO, componer, puntaje, semillas, mejorIdea, hacerCon, distancia, segundaVoz, VOCAB};
  if (typeof module !== "undefined") module.exports = api; else raiz.Ritmo = api;
})(typeof window !== "undefined" ? window : globalThis);
