// El baterista: compone el beat entero de una vez, con todos los sonidos encendidos (de cualquier máquina) como un solo
// kit. Un solo motor para el Taller y las baterías del Estudio. Funciones puras; las prueba pruebas/baterista.js.
//
// Orden en que piensa (cada voz escucha lo que ya está puesto):
//  1. la guía: un ritmo de 2 compases, propio del estilo, que dice dónde van los acentos de todo el kit;
//  2. bombo y caja (con sus ghosts donde nadie más toca);
//  3. papeles: según qué sonidos hay, quién lleva el pulso, quién marca la guía, quién contesta, quién adorna. Con más
//     sonidos cada uno toca menos; si prendes o apagas uno, se reparten de nuevo;
//  4. cada papel prueba varias líneas y se queda con la que mejor encaja con lo puesto (choques por registro, huecos,
//     cuántos golpes quedan por repartir, síncopa);
//  5. dos hats son UN tejido repartido entre dos timbres (acento y ghost, trenza, pregunta y respuesta…), no dos copias;
//  6. la forma: bloques de 2 compases que vuelven con cambios, capas que entran a la mitad y remates de una sola voz.
"use strict";
(function (raiz) {
  const Ritmo = typeof module !== "undefined" ? require("./ritmo.js") : raiz.Ritmo;
  // ---- Vocabulario: 16 pasos con la fuerza de 0 a 9; un texto de otro largo es un ciclo que se desfasa ----
  const HATS = {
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
  const ABIERTOS = {
    firme: ["0080008000800080", "0080008000800086", "0060008000600080"],
    fin: ["0000000000000080", "0000000000800000", "0000008000000000", "0000000000000806"],
    dos: ["0080000000800000", "0000008000000080", "0080000000000080"],
    cruza: ["0080080000800800", "0008000000080000", "0080008008000080", "0800008000080000", "0000080000000800"],
    ciclo: ["000000008000", "0000080000", "00000080000000"]};
  const SHAKERS = {
    corre: ["5284528452845284", "6374637463746374", "7343734373437343", "5375537553755375"],
    alza: ["2468246824682468", "3579357935793579"],
    contra: ["0080008000800080", "2080208020802080", "0484048404840484"],
    huecos: ["0707070707070707", "0370037003700370", "6006600660066006", "0670067006700670"],
    tres: ["833", "803", "8335833583358334", "800500"],
    roto: ["7050070570500705", "0705007050700507", "7007050070070507"],
    impar: ["80503", "7030500", "805"],
    poco: ["0000700000007000", "0050005000500050", "0007000000070000"]};
  const RIDES = {
    negras: ["8000800080008000", "8040804080408040"],
    contra: ["0070007000700070", "0070007000700075"],
    tres: ["8008008008008080", "800", "800400"],
    campana: ["8060806080608060", "8066806680668066", "8060086008608060"],
    roto: ["8006008080060080", "0080080080080080", "8003008000800300"],
    poco: ["8000000080000000", "0000000080000000"]};
  const CELDAS = {
    tribal: [["x..x..x.", "..x..x..", "x..x...."], ["x..x..xx", ".x.x..x.", "..xx..x.", "x.xx..x."], [".xx.xx.x", "x.xx.xx.", ".x.xx.xx"]],
    tres: [["...x..x.", "..x..x..", "x..x..x."], [".x..x..x", "..x..x.x", "...x..xx"], [".x.xx..x", "x.x..x.x", ".xx..x.x"]],
    seco: [["......x.", "......x.", "..x....."], ["...x....", ".......x", "...x..x."], [".x.....x", "...x...x", ".....x.x"]],
    denso: [["..x...x.", "..xx..x."], ["...x..xx", "..xx.x.x", ".x.x.xx."], [".xxx.x.x", "xx.x.xx.", ".x.xxx.x", ".xx.x.xx"]],
    swing: [["..x...x.", "...x..x."], ["...x...x", "...x..xx", "..xx...x"], [".x.x...x", "...x.x.x"]]};
  // La guía: dónde se acentúa (x) en cada compás.
  const GUIAS = {
    contra: ["..x...x...x...x.", "..x...x...x..x..", "..x...x..x....x.", "..x..x....x...x.", "..x...x...x....x"],
    empuje: ["...x..x....x..x.", "..x...xx..x...xx", "...x..x...x....x", "..x..x.x..x..x.x", "...x...x..x..x.."],
    tresillo: ["...x..x..x..x..x", "..x..x..x..x..x.", ".x..x..x..x..x..", "x..x..x...x..x..", "..x..x...x..x..."],
    clave: ["x..x...x..x.x...", "..x.x...x..x..x.", "...x..x.x..x....", "x..x..x...x..x..", "..x..x.x...x..x."],
    tribal: ["x..xx.x.x..x..x.", "..x..xx...x..xx.", "x.x..x.x..x..x.x", ".xx..x..x.xx..x.", "...xx.x....xx.x."],
    roto: [".x..x..x.x...x.x", "...x.x..x..x.x..", ".xx...x..x.x...x", "..x..x.x.x..x...", ".x.x....x..x..xx"],
    aire: ["......x.......x.", "..........x..x..", "...x..........x.", "......x..x......", "..x............x"]};
  const BREAKS = {     // bombo, caja (s = ghost) y hats
    amen: ["K.K.......KK....", "....S..s.S..S..S", "H.H.H.H.H.H.H.H."], funky: ["K.....K...K.....", "....S..s.s.sS..s", "HHHHHHHHHHHHHHHH"],
    think: ["K..K......K.....", "....S..s....S.s.", "H.H.H.H.H.H.H.H."], apache: ["K.....K.K.K.....", "....S.......S...", "H.HHH.HHH.HHH.HH"],
    two_step: ["K.........K.....", "....S.......S..s", "H.H.HHH.H.H.HHH."], arrastrado: ["K......KK.K.....", "....S.s....sS...", "H.HH..H.H.HH..H."],
    saltado: ["K..K..K...K..K..", "....S......sS.s.", "H..H..H.H..H..H."], rodado: ["K.....KK..K.....", "....S.sss.s.S.sS", "H.H.H.H.HHH.H.HH"],
    seco: ["K......K..K.....", "....S.......S...", "..H...H...H...H."], doble: ["KK......K.K.....", "....S..S.s..S..S", "HH.HHH.HHH.HHH.H"]};
  const MEDIOS = [[0, 10], [0, 6, 10], [0, 7, 10], [0, 3, 10], [0, 10, 11], [0, 6], [0, 3, 6], [0, 11, 14], [0, 2, 10], [0, 7, 14]];
  // La caja de los estilos secos, por compás: [[paso, fuerza]…].
  const CAJAS_SECAS = [[[], [[12, 96]]], [[[4, 90]], [[12, 96]]], [[[12, 92]]], [[], [[4, 88], [12, 96]]], [[[4, 92]], []], [[[4, 96], [12, 96]], [[12, 92]]]];

  // Cómo se reparte el tejido de agudos entre dos hats.
  const TEJIDOS = ["acentos", "trenza", "pregunta", "capas", "solista"];
  // Lo propio de cada estilo. guia/hats/capa/shaker/ride: familias; celdas: el gesto de las percusiones; tejido: cómo
  // conversan los hats; ciclo: cuánto usan loops impares que se desfasan; aire: cuánto deja en silencio; sobre: las
  // percusiones pueden caer con el bombo; seca: caja mínima.
  const ESTILOS = {
    psy: {n: "Psy recto", g: "recto", guia: "contra aire", hats: "contra ocho huecos galope", capa: "firme fin dos", shaker: "corre contra poco", ride: "contra poco", celdas: "seco", tejido: "acentos solista pregunta", ciclo: 0.05, aire: 0.3},
    goa: {n: "Goa clásico", g: "recto", guia: "contra empuje clave", hats: "corre galope huecos tres", capa: "firme dos cruza", shaker: "corre alza huecos", ride: "negras campana", celdas: "goa", tejido: "acentos trenza pregunta", ciclo: 0.15, aire: 0.15},
    rolling: {n: "Rolling", g: "recto", guia: "empuje contra", hats: "corre huecos galope", capa: "firme fin dos", shaker: "corre huecos alza", ride: "campana contra", celdas: "denso", tejido: "acentos trenza", ciclo: 0.1, aire: 0.1},
    progre: {n: "Progresivo", g: "recto", guia: "aire contra clave", hats: "contra poco swing", capa: "fin dos", shaker: "contra alza poco", ride: "poco contra", celdas: "seco", tejido: "solista pregunta capas", ciclo: 0.2, aire: 0.4},
    full: {n: "Full-on", g: "recto", guia: "contra empuje tribal", hats: "corre ocho galope", capa: "firme dos", shaker: "corre alza tres", ride: "campana negras contra", celdas: "denso", tejido: "acentos trenza capas", ciclo: 0.05, aire: 0},
    climax: {n: "Clímax", g: "recto", guia: "empuje tresillo contra", hats: "corre galope tres", capa: "firme cruza", shaker: "corre alza tres", ride: "campana negras tres", celdas: "tribal", tejido: "trenza acentos capas", ciclo: 0.1, aire: 0},
    minimal: {n: "Minimal oscuro", g: "recto", guia: "aire contra", hats: "poco contra", capa: "fin dos", shaker: "poco contra huecos", ride: "poco", celdas: "seco", tejido: "solista pregunta", ciclo: 0.3, aire: 0.6, seca: true},
    intro: {n: "Intro", g: "recto", guia: "contra aire", hats: "contra poco ocho", capa: "fin dos", shaker: "contra poco alza", ride: "poco", celdas: "seco", tejido: "solista pregunta", ciclo: 0.1, aire: 0.5, entra: true},
    hipno: {n: "Hipnótico", g: "sinc", guia: "tresillo", hats: "tres impar", capa: "ciclo cruza", shaker: "tres impar", ride: "tres poco", celdas: "tres", tejido: "capas trenza", ciclo: 0.8, aire: 0.25},
    swing: {n: "Psy con swing", g: "sinc", guia: "empuje clave", hats: "swing clave", capa: "dos cruza", shaker: "huecos roto", ride: "campana roto", celdas: "swing", tejido: "pregunta acentos", ciclo: 0.1, aire: 0.2},
    cruzado: {n: "Rim cruzado", g: "sinc", guia: "clave tresillo", hats: "clave tres contra", capa: "cruza ciclo", shaker: "tres huecos", ride: "tres roto", celdas: "tres", tejido: "capas pregunta", ciclo: 0.45, aire: 0.2, sobre: true},
    tribal: {n: "Tribal", g: "sinc", guia: "tribal clave", hats: "clave galope poco", capa: "cruza fin", shaker: "roto tres alza", ride: "roto poco", celdas: "tribal", tejido: "pregunta solista", ciclo: 0.15, aire: 0.1, sobre: true},
    forest: {n: "Forest", g: "sinc", guia: "roto tribal", hats: "roto impar huecos", capa: "ciclo cruza", shaker: "impar roto huecos", ride: "roto tres", celdas: "denso", tejido: "trenza capas pregunta", ciclo: 0.5, aire: 0},
    oscuro: {n: "Oscuro", g: "sinc", guia: "roto empuje", hats: "roto galope", capa: "cruza fin ciclo", shaker: "roto impar corre", ride: "roto tres", celdas: "denso", tejido: "acentos trenza capas", ciclo: 0.35, aire: 0.1},
    roto: {n: "Roto", g: "sinc", guia: "roto clave", hats: "roto swing clave", capa: "cruza fin", shaker: "roto huecos", ride: "roto", celdas: "swing", tejido: "pregunta trenza", ciclo: 0.2, aire: 0.2, sobre: true},
    sinbombo: {n: "Sin bombo", g: "sinc", guia: "clave tresillo tribal", hats: "clave tres huecos swing", capa: "cruza dos ciclo", shaker: "roto tres alza", ride: "tres campana", celdas: "tribal", tejido: "pregunta capas trenza", ciclo: 0.35, aire: 0.2, sobre: true, sinBombo: true},
    intel: {n: "Minimal inteligente", g: "fino", guia: "aire clave", hats: "contra poco clave", capa: "fin dos", shaker: "poco contra tres", ride: "poco", celdas: "seco", tejido: "solista capas", ciclo: 0.7, aire: 0.5, fino: true, seca: true},
    poli: {n: "Polimetría", g: "fino", guia: "tresillo clave", hats: "impar tres", capa: "ciclo", shaker: "impar tres", ride: "tres", celdas: "tres", tejido: "capas", ciclo: 1, aire: 0.2, fino: true},
    quir: {n: "Quirúrgico", g: "fino", guia: "aire roto", hats: "poco clave", capa: "fin ciclo", shaker: "poco impar", ride: "poco", celdas: "seco", tejido: "solista pregunta", ciclo: 0.5, aire: 0.6, fino: true, seca: true},
    micro: {n: "Microgroove", g: "fino", guia: "empuje clave", hats: "swing huecos galope", capa: "fin cruza", shaker: "huecos roto corre", ride: "roto poco", celdas: "swing", tejido: "acentos trenza", ciclo: 0.35, aire: 0.2, fino: true},
    engr: {n: "Engranaje", g: "fino", engranaje: true, guia: "roto", hats: "impar roto", capa: "ciclo cruza", shaker: "impar", ride: "roto", celdas: "tres", tejido: "acentos", ciclo: 1, aire: 0.2, fino: true},
    noche: {n: "Night psy", g: "fino", engranaje: true, guia: "roto", hats: "impar roto", capa: "ciclo cruza", shaker: "impar", ride: "roto", celdas: "denso", tejido: "acentos", ciclo: 1, aire: 0, fino: true},
    pocket: {n: "Engranaje con pocket", g: "fino", engranaje: true, guia: "roto", hats: "impar roto", capa: "ciclo cruza", shaker: "impar", ride: "roto", celdas: "swing", tejido: "acentos", ciclo: 1, aire: 0.2, fino: true},
    idm: {n: "IDM roto", g: "fino", guia: "roto", hats: "impar roto clave", capa: "ciclo cruza", shaker: "impar roto", ride: "roto", celdas: "swing", tejido: "capas trenza pregunta", ciclo: 0.7, aire: 0.35, fino: true, sobre: true}};
  CELDAS.goa = [["..x...x.", "..x..x.."], ["...x..x.", "..x..x..", "..xx..x."], [".x.x..x.", "...x.xx.", ".xx..x.x"]];
  const NOMBRE_PAPEL = {bombo: "Bombo", caja: "Caja", pulso: "Lleva el pulso", acento: "Acentos del pulso", ghost: "Ghosts del pulso", trenza: "Trenza", pregunta: "Pregunta", respuesta: "Contesta",
    capa: "Ritmo cruzado", solista: "Entra al final", textura: "Relleno suave", marca: "Marca la guía", guia: "Marca la guía", motor: "Motivo propio", ciclo: "Ciclo que se desfasa", adorno: "Adorno", abierto: "Contratiempo", forma: "Marca la forma"};

  // ---- Azar con seed ----
  const semillaDe = (...k) => { let h = 2166136261; for (const c of k.join("|")) h = Math.imul(h ^ c.charCodeAt(0), 16777619); h ^= h >>> 15; h = Math.imul(h, 2246822519); return (h ^ (h >>> 13)) >>> 0; };
  function dado(...k) {
    let a = semillaDe(...k);
    const r = () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    r.de = (xs) => xs[Math.floor(r() * xs.length)];
    return r;
  }
  const familias = (tabla, texto) => texto.split(" ").flatMap((f) => tabla[f] || []);
  const debil = (p) => p % 2 === 1;
  const entre = (x, a, b) => Math.max(a, Math.min(b, x));

  // ---- Líneas: un Map paso → fuerza (1 a 9) ----
  const cuenta = (t) => [...t].filter((c) => c !== "0" && c !== ".").length;
  const sinc = (pasos) => { const n = pasos.length; return n ? pasos.reduce((s, p) => s + (debil(p) ? 1 : p % 4 === 2 ? 0.35 : 0), 0) / n : 0; };
  const pasosDe = (t) => { const x = t.length % 2 ? t + t : t; return [...x].map((c, i) => (c !== "0" && c !== "." ? i : -1)).filter((i) => i >= 0); };
  // Un gesto chico sobre un texto de fuerzas. `firme`: no mueve los golpes fuertes (los estilos rectos lo siguen siendo).
  function mutar(t, r, firme) {
    const x = [...t].map(Number), hay = x.map((v, i) => (v ? i : -1)).filter((i) => i >= 0 && !(firme && x[i] >= 7)), libre = x.map((v, i) => (v ? -1 : i)).filter((i) => i >= 0);
    const que = r.de(["saca", "suma", "corre", "corre", "acento"]);
    if (que === "saca" && hay.length && cuenta(t) > 2) x[hay.slice().sort((a, b) => x[a] - x[b])[0]] = 0;
    else if (que === "suma" && libre.length) x[r.de(libre)] = 3 + Math.floor(r() * 3);
    else if (que === "corre" && hay.length) { const a = r.de(hay), b = (a + (r() < 0.5 ? 1 : x.length - 1)) % x.length; if (!x[b]) { x[b] = x[a]; x[a] = 0; } }
    else if (hay.length > 1) { const a = r.de(hay), b = r.de(hay); [x[a], x[b]] = [x[b], x[a]]; }
    return x.join("");
  }
  // Un motivo de 2 compases (dos textos de 16) a lo largo del patrón: vuelve cada bloque y cambia el final (A A' A B).
  function desarrollar(a, b, r, o, firme) {
    const res = new Map(), cambia = (t) => mutar(t, r, firme);
    const b1 = r() < o.frase ? cambia(b) : b, a2 = r() < o.frase * 0.5 ? cambia(a) : a, b3 = r() < 0.3 + o.frase * 0.7 ? cambia(cambia(b)) : b;
    for (let c = 0; c < o.compases; c++) {
      const bloque = Math.floor(c / 2) % 4, t = c % 2 === 0 ? (bloque === 2 ? a2 : a) : [b, b1, b, b3][bloque];
      [...t].forEach((x, i) => { if (+x) res.set(c * 16 + i, +x); });
    }
    return res;
  }
  const corrido = (t, o, giro = 0) => { const res = new Map(); for (let p = 0; p < o.compases * 16; p++) { const v = +t[(((p - giro) % t.length) + t.length) % t.length]; if (v) res.set(p, v); } return res; };

  // ---- 1. La guía ----
  function hacerGuia(o, E, r) {
    const lista = familias(GUIAS, E.guia);
    const elegir = () => lista.map((t) => [Math.abs(sinc(pasosDe(t)) - o.sincopa * 0.9) * 1.3 + r() * 1.1, t]).sort((x, y) => x[0] - y[0])[0][1];
    const num = (t) => [...t].map((c) => (c === "x" ? "6" : "0")).join("");
    const a = num(elegir()), b = r() < 0.5 ? mutar(a, r) : num(elegir());
    const g = desarrollar(a, b, r, o), fuertes = new Set();
    // Uno o dos acentos fuertes por compás: hacia donde se inclina todo el kit.
    const ks = [...g.keys()].map((p) => p % 32), sueltos = [...new Set(ks)].sort((x, y) => x - y);
    for (let k = 0; k < 1 + Math.round(o.densidad * 2) && sueltos.length; k++) fuertes.add(sueltos.splice(Math.floor(r() * sueltos.length), 1)[0]);
    for (const p of g.keys()) if (fuertes.has(p % 32)) g.set(p, 9);
    return g;
  }

  // ---- 2. Bombo y caja ----
  function hacerBombo(o, E, brk) {
    const r = dado(o.seeds.bombo, "bombo"), res = new Map(), v = o.variacion;
    if (E.sinBombo && o.ritmo === "4x4") return res;
    const medio = [r.de(MEDIOS), r.de(MEDIOS)], suma = r.de(["pickup", "doble", "ghost", "galope", "pickup"]), [k, d] = r.de([[12, 1], [12, 2], [8, 1], [12, -1], [4, 1]]);
    const donde = r.de([3, 7, 11]);
    for (let c = 0; c < o.compases; c++) {
      const B = c * 16, fin = c % o.cada === o.cada - 1, pon = (p, x) => res.set(B + p, Math.max(x, res.get(B + p) || 0));
      if (o.ritmo === "medio_tiempo") { medio[c % 2].forEach((p) => pon(p, p ? 98 : 114)); continue; }
      if (o.ritmo === "break") { [...brk[0]].forEach((x, p) => { if (x === "K") pon(p, p ? 100 : 112); }); if (v > 0 && fin && r() < v) pon(r.de([13, 14, 15]), 82); continue; }
      const corre = c > 0 && fin && r() < v;
      for (const p of [0, 4, 8, 12]) pon(corre && p === k ? p + d : p, E.entra ? 86 + Math.min(28, c * 4) : p ? 106 : 114);
      if (c > 0 && c % 2 === 1 && r() < v * (fin ? 1 : 0.3)) {
        if (suma === "pickup") pon(15, 74); else if (suma === "doble") { pon(14, 70); pon(15, 84); } else if (suma === "ghost") pon(donde, 52); else if (fin) { pon(13, 72); pon(14, 82); }
      }
    }
    return res;
  }
  const CONDS = [() => true, () => true, (c) => c % 2 === 0, (c) => c % 2 === 1, (c) => c % 4 === 0, (c, o) => c % o.cada === o.cada - 1];
  // → {firme, ghosts}: con dos cajas, las dos dan el golpe y los ghosts los toca una sola.
  function hacerCaja(o, E, brk, guia) {
    const r = dado(o.seeds.caja, "caja"), firme = new Map(), ghosts = new Map(), medio = o.ritmo === "medio_tiempo";
    if ((E.entra || E.sinBombo) && o.ritmo === "4x4") return {firme, ghosts};
    const seca = (o.seca ?? E.seca) && o.ritmo === "4x4" ? r.de(CAJAS_SECAS) : null;
    if (o.ritmo === "break" || o.ritmo === "breaks") {
      const cortes = [0, 1, 2, 3].map(() => [1, 2, 3].sort(() => r() - 0.5));
      for (let c = 0; c < o.compases; c++) {
        const orden = [0, ...(c % o.cada === o.cada - 1 || r() < 0.25 ? cortes[c % 4] : [1, 2, 3])];
        orden.forEach((viejo, nuevo) => { for (let i = 0; i < 4; i++) { const x = brk[1][viejo * 4 + i]; if (x === "S") firme.set(c * 16 + nuevo * 4 + i, 106); else if (x === "s" && r() < 0.35 + o.ghost * 0.6) ghosts.set(c * 16 + nuevo * 4 + i, 44); } });
      }
    } else {
      // Los ghosts buscan los lugares donde la guía no acentúa.
      const pesos = [[7, 5], [9, 4], [10, 3], [14, 4], [15, 5], [3, 2], [6, 2], [11, 3], [13, 2], [1, 1]].map(([p, w]) => [p, w - (guia.has(p) ? 2.5 : 0) + r() * 4]).sort((x, y) => y[1] - x[1]);
      const n = Math.round(o.ghost * 4 * (0.5 + r() / 2)), mios = pesos.slice(0, n).map(([p]) => [p, r.de(CONDS), 30 + r() * 22]);
      const cierre = r.de(["doble", "ghost", "drag", "nada"]);
      for (let c = 0; c < o.compases; c++) {
        const B = c * 16;
        if (seca) for (const [p, v] of seca[c % seca.length]) firme.set(B + p, v);
        else if (medio) firme.set(B + 8, 110);
        else { firme.set(B + 4, 108); firme.set(B + 12, 108); }
        for (const [p, cond, v] of mios) if (cond(c, o) && !firme.has(B + p)) ghosts.set(B + p, v);
        if (c % o.cada === o.cada - 1 && o.ghost > 0 && !seca) { if (cierre === "doble") { ghosts.set(B + 14, 78); ghosts.set(B + 15, 90); } else if (cierre === "ghost") ghosts.set(B + 13, 50); }
      }
    }
    if (o.cajaGhosts) { firme.clear(); if (!ghosts.size) for (let c = 0; c < o.compases; c++) [7, 15].forEach((p) => ghosts.set(c * 16 + p, 40)); }
    return {firme, ghosts};
  }

  // ---- 4. Cada papel propone líneas y se queda con la que mejor encaja ----
  const REGISTRO = {hat: "cerrado", shaker: "suave", ride: "marca", capa: "abierto", perc: "medio", perc2: "medio", tom: "medio", fx: "medio"};
  const euclid = (k, n, giro) => Array.from({length: n}, (_, i) => ((((i - giro) % n) + n) % n * k) % n < k);
  function proponer(rol, papel, o, E, r, guia, meta) {
    const firme = o.sincopa < 0.35, nivel = () => { const x = o.sincopa * 2.2 + (r() - 0.5) * 1.3; return x < 0.7 ? 0 : x < 1.5 ? 1 : 2; };
    const linea = (tabla, fams) => {
      const lista = familias(tabla, fams), t = r.de(lista);
      if (t.length !== 16) return corrido(r() < 0.4 ? mutar(t, r) : t, o, Math.floor(r() * 3));
      const a = r() < 0.6 ? mutar(t, r, firme) : t;
      return desarrollar(a, r() < 0.55 ? mutar(a, r, firme) : r() < 0.4 ? r.de(lista.filter((x) => x.length === 16)) : a, r, o, firme);
    };
    if (rol === "abierto") return linea(ABIERTOS, E.capa);
    if (rol === "textura") return linea(SHAKERS, E.shaker);
    if (rol === "marca" && r() < 0.6) return linea(RIDES, E.ride);
    if (rol === "pulso" || rol === "capa") return linea(HATS, rol === "capa" ? E.hats + " clave tres impar" : E.hats);
    if (rol === "guia" || rol === "marca") {      // los acentos de la guía, con más o menos golpes
      const res = new Map(), queda = new Set([...Array(32).keys()].filter(() => r() < 0.5 + o.densidad * 0.45));
      for (const [p, v] of guia) if (v === 9 || queda.has(p % 32)) res.set(p, v === 9 ? 9 : 6);
      return res;
    }
    if (rol === "ciclo") {
      const n = r.de(E.fino ? [5, 7, 9, 10, 11, 13, 6] : [3, 5, 6, 7, 12, 10]), k = Math.max(1, Math.round(n * entre(meta / 16, 0.08, 0.6))), p = euclid(k, n, Math.floor(r() * n)), fuerte = Math.floor(r() * n);
      let primero = true;
      return corrido(p.map((x, i) => { if (!x) return 0; const v = i === fuerte || primero ? 8 : r.de([4, 5, 6]); primero = false; return v; }).join(""), o, 0);
    }
    if (rol === "adorno") {
      const cada = r.de([32, 32, 64]), donde = r.de([7, 11, 14, 15, 23, 26, 27, 29, 30, 31, 22, 19]), dos = r() < 0.4 ? donde + r.de([3, 2, -3]) : -1, res = new Map();
      for (let B = 0; B < o.compases * 16; B += cada) for (const d of [donde + (cada === 64 ? 32 : 0), dos < 0 ? -1 : dos + (cada === 64 ? 32 : 0)]) if (d >= 0 && B + d < o.compases * 16) res.set(B + d, d % 32 === donde ? 8 : 4);
      return res;
    }
    // Motivos: celdas de medio compás en su ventana. «respuesta» además se corre de la guía.
    const cel = CELDAS[E.celdas] || CELDAS.goa, ventana = rol === "respuesta" || rol === "solista" ? r.de(["0101", "0001", "0011", "0110", "0100", "0111"]) : r.de(["1111", "1011", "1101", "1010", "1110"]);
    const fuente = [0, 1, 2, 3].map(() => r.de(cel[nivel()])), x = Array(32).fill(0);
    if (r() < 0.6) fuente[2] = fuente[0];        // a b a c
    fuente.forEach((t, h) => { if (ventana[h] === "1") [...t].forEach((c, i) => { if (c === "x" && r() < 0.6 + o.densidad * 0.5) x[h * 8 + i] = 6; }); });
    if (rol === "respuesta") for (let p = 0; p < 32; p++) if (x[p] && guia.has(p) && r() < 0.8) { x[p] = 0; const q = p + 1; if (q < 32 && !guia.has(q)) x[q] = 6; }
    const son = x.map((v, i) => (v ? i : -1)).filter((i) => i >= 0);
    if (!son.length) { x[r.de([22, 27, 30, 14])] = 7; } else { x[r.de(son)] = 9; son.forEach((p) => { if (x[p] !== 9 && x[p + 1]) x[p] = 3; }); }   // el golpe que prepara a otro va suave
    return desarrollar(x.slice(0, 16).join(""), x.slice(16).join(""), r, o, firme);
  }
  // Cuánto encaja una línea con lo que ya suena.
  function encaja(linea, rol, papel, o, E, S, meta) {
    if (!linea.size) return -99;
    const reg = REGISTRO[papel], ps = [...linea.keys()];
    let s = 0;
    for (const [p, v] of linea) {
      const g = S.guia.get(p) || 0;
      if (reg === "medio") {
        if (S.medio.has(p)) s -= 3;
        if (S.bombo.has(p) && !(E.sobre && v >= 6)) s -= 1.4;
        if (S.caja.has(p)) s -= 1.2;
        if (S.abierto.has(p)) s -= 0.4;
        s += rol === "guia" ? (g ? 1 : -0.5) : rol === "respuesta" || rol === "solista" ? (g ? -0.8 : 0.4) : g && v >= 7 ? 0.5 : 0;
        // Contestar es sonar justo después de alguien, no al mismo tiempo.
        if (rol === "respuesta" && (S.medio.has(p - 1) || S.medio.has(p - 2) || S.medio.has(p - 3))) s += 0.35;
      } else {
        if (reg === "cerrado" && S.cerrado.has(p)) s -= 2.2;
        if (reg !== "abierto" && S.abierto.has(p)) s -= reg === "cerrado" ? 0.8 : 0.2;
        if (reg === "abierto" && S.abierto.has(p)) s -= 3;
        if (reg === "abierto" && S.bombo.has(p)) s -= 0.7;
        if ((reg === "suave" || reg === "marca") && S.cerrado.has(p)) s -= v >= 6 ? 0.6 : 0.4;
        if (g && v >= 6) s += 0.35; else if (!g && v >= 8 && !S.bombo.has(p)) s -= 0.12;
        if (reg === "marca" && S.suave.has(p) && v < 6) s -= 0.2;
      }
    }
    const porCompas = linea.size / o.compases, quiere = entre(o.sincopa * (reg === "medio" ? 0.95 : 0.8), 0.05, 0.9);
    let seguidos = 0, racha = 0; for (let p = 0; p < 64; p++) { racha = linea.has(p) ? racha + 1 : 0; if (racha >= 3 && reg !== "suave" && reg !== "marca") seguidos++; }
    return s / ps.length * 1.6 - Math.abs(porCompas - meta) / Math.max(1, meta) * 1.5 - Math.abs(sinc(ps) - quiere) * 1.4 - (reg === "medio" ? seguidos * 0.08 : 0);
  }
  function buscar(rol, papel, o, E, S, meta, r, lejos) {
    let mejor = null, nota = -1e9;
    for (let k = 0; k < 22; k++) {
      const x = proponer(rol, papel, o, E, r, S.guia, meta);
      let n = encaja(x, rol, papel, o, E, S, meta) + r() * 0.7;
      if (lejos) n += difLinea(x, lejos) * 3;
      for (const y of S.lineas) n -= Math.max(0, 0.65 - difLinea(x, y)) * 6;      // que nadie toque lo mismo que otro
      if (n > nota) { nota = n; mejor = x; }
    }
    return mejor;
  }
  const difLinea = (a, b) => { let i = 0, u = b.size; for (const p of a.keys()) if (b.has(p)) i++; else u++; return u ? 1 - i / u : 0; };

  // ---- 5. El tejido de los hats: una sola línea repartida entre dos timbres ----
  function tejer(flujo, modo, r) {
    const a = new Map(), b = new Map(), ps = [...flujo.entries()].sort((x, y) => x[0] - y[0]);
    if (modo === "acentos") {
      const fuerzas = ps.map(([, v]) => v).sort((x, y) => x - y), corte = fuerzas[Math.floor(fuerzas.length * 0.5)];
      ps.forEach(([p, v]) => (v >= corte && !(v === corte && corte < 6) ? a : b).set(p, v));
    } else if (modo === "trenza") {
      const m = r.de(["01", "001", "011", "0110", "00101"]); let i = 0, B = -1;
      ps.forEach(([p, v]) => { if (Math.floor(p / 32) !== B) { B = Math.floor(p / 32); i = 0; } (m[i++ % m.length] === "0" ? a : b).set(p, v); });
    } else {                                        // pregunta y respuesta: medio compás, uno o dos cada uno
      const n = r.de([8, 16, 16, 32]);
      ps.forEach(([p, v]) => (Math.floor(p / n) % 2 === 0 ? a : b).set(p, v));
    }
    // Repartido de verdad: las dos hablan, también en los primeros 4 compases.
    const pocas = Math.max(2, ps.length * 0.22), alPartir = (m) => [...m.keys()].some((p) => p < 32) || ps[ps.length - 1][0] < 32;
    return a.size >= pocas && b.size >= pocas && alPartir(a) && alPartir(b) ? [a, b] : null;
  }

  // ---- El beat entero ----
  const DEFECTO = {estilo: "goa", ritmo: "4x4", quiebre: "", compases: 8, densidad: 0.55, sincopa: 0.35, frase: 0.5, cada: 4, energia: 4, swing: 0, humano: 0.3, variacion: 0.4, ghost: 0.5, cajaGhosts: false, doblar: false};
  const semillas = (al = Math.random) => Object.fromEntries(["base", "bombo", "caja", "agudos", "medios", "forma"].map((k) => [k, Math.floor(al() * 0xffffff).toString(16).toUpperCase().padStart(6, "0")]));
  // o: {sonidos: [{id, papel}], seeds, propias: [[id, seed]…] (voces rehechas solas), fijas: {id: notas} (con candado), …DEFECTO}
  // → {notas: {id: [[t, fuerza, largo]]}, papeles: {id: rol}}
  function componer(opciones) {
    const o = Object.assign({}, DEFECTO, opciones), E = ESTILOS[o.estilo] || ESTILOS.goa, total = o.compases * 16;
    o.seeds = Object.assign({base: "0", bombo: "0", caja: "0", agudos: "0", medios: "0", forma: "0"}, o.seeds);
    o.cada = Math.max(1, Math.min(o.compases, o.cada));
    const nivel = {bombo: 1, hat: 2, shaker: 2, caja: 3, perc: 3, perc2: 3, tom: 3, capa: 4, ride: 4, fx: 4, crash: 4};
    const hay = o.sonidos.filter((x) => nivel[x.papel] && nivel[x.papel] <= o.energia), de = (...ps) => hay.filter((x) => ps.includes(x.papel));
    const rB = dado(o.seeds.base, o.estilo, "base"), guia = hacerGuia(o, E, rB);
    const brk = BREAKS[o.quiebre] || dado(o.seeds.caja, "break").de(Object.values(BREAKS));
    const exactas = new Map();                                      // Engranaje: sus notas tal cual, con su micro-timing
    const L = new Map(), rol = {}, fijas = o.fijas || {};           // id → línea; id → papel que le tocó
    const bombo = hacerBombo(o, E, brk), caja = hacerCaja(o, E, brk, guia);
    const de0 = new Set();                                          // líneas que ya vienen en fuerza MIDI
    const ponerBombo = (b) => de("bombo").forEach((x, i) => { if (!fijas[x.id]) L.set(x.id, i ? new Map([...b].filter(([, v]) => v >= 80)) : b); rol[x.id] = "bombo"; de0.add(x.id); });
    const cajas = de("caja"), deGhosts = cajas.length > 1 ? Math.floor(dado(o.seeds.caja, "quien")() * cajas.length) : 0;
    const ponerCaja = (k, sin = new Set()) => cajas.forEach((x, i) => { if (!fijas[x.id]) L.set(x.id, new Map([...k.firme, ...(i === deGhosts ? [...k.ghosts].filter(([p]) => !k.firme.has(p) && !sin.has(p)) : [])])); rol[x.id] = "caja"; de0.add(x.id); });
    ponerBombo(bombo); ponerCaja(caja);

    // Lo que suena, por registro (sin contar `menos`): es lo que escucha la voz que se está escribiendo.
    const suena = (menos) => {
      const S = {guia, bombo: new Set([...bombo].filter(([, v]) => v >= 80).map((x) => x[0])), caja: new Set(caja.firme.keys()), cerrado: new Set(), suave: new Set(), marca: new Set(), abierto: new Set(), medio: new Set(), lineas: []};
      for (const x of hay) if (L.has(x.id) && x.id !== menos && REGISTRO[x.papel]) { S.lineas.push(L.get(x.id)); for (const p of L.get(x.id).keys()) S[REGISTRO[x.papel]].add(p); }
      if (caja.ghosts.size) for (const p of caja.ghosts.keys()) S.medio.add(p);
      return S;
    };
    const metas = {};
    const poner = (x, r, meta, papel) => { rol[x.id] = r; metas[x.id] = meta; if (fijas[x.id]) return; L.set(x.id, buscar(r, papel || x.papel, o, E, suena(), meta, dado(o.seeds[["cerrado", "suave", "marca", "abierto"].includes(REGISTRO[x.papel]) ? "agudos" : "medios"], x.id, r))); };
    for (const x of hay) if (fijas[x.id]) { L.set(x.id, new Map(fijas[x.id].map(([t, v]) => [Math.floor(t / 6), v]))); de0.add(x.id); rol[x.id] = x.papel === "bombo" || x.papel === "caja" ? x.papel : "motor"; }

    let primera = "";                                                 // la percusión que manda: suena siempre
    if (E.engranaje && o.ritmo === "4x4") engranar();
    else {
      // --- Medios: quién marca la guía, quién contesta, quién lleva un motivo y quién adorna ---
      const rM = dado(o.seeds.medios, "papeles"), toms = de("tom"), fx = de("fx");
      const voces = [...de("perc").slice(0, 1), ...de("perc2").slice(0, 1), ...(toms.length ? [{id: toms[0].id, papel: "tom", toms}] : []), ...de("perc").slice(1), ...de("perc2").slice(1), ...fx];
      const orden = voces.filter((x) => x.papel !== "fx").map((x) => [rM() + (x.papel === "tom" && E.celdas === "tribal" ? 0.5 : 0) + (x.papel === "perc" ? 0.25 : 0), x]).sort((a, b) => b[0] - a[0]).map((x) => x[1]).concat(voces.filter((x) => x.papel === "fx"));
      const golpes = (1 + o.densidad * 6.5) * (1 - E.aire * 0.4), pesos = {guia: 1, respuesta: 0.7, motor: 1, ciclo: 0.8, adorno: 0.12};
      const roles = orden.map((x, i) => x.papel === "fx" ? (rM() < E.ciclo * 0.5 ? "ciclo" : "adorno") : i === 0 ? (rM() < E.ciclo * 0.35 ? "ciclo" : rM() < 0.25 ? "motor" : "guia") : i === 1 ? (rM() < E.ciclo * 0.6 ? "ciclo" : "respuesta") : rM() < E.ciclo ? "ciclo" : rM() < E.aire * 0.5 + (i > 2 ? 0.35 : 0.04) ? "adorno" : i === 2 ? "motor" : "respuesta");
      primera = orden.length ? orden[0].id : "";
      const suma = roles.reduce((s, x) => s + pesos[x], 0) || 1;
      orden.forEach((x, i) => poner(x, roles[i], Math.max(0.4, golpes * pesos[roles[i]] / Math.max(1.2, suma)), x.papel));
      // --- Agudos ---
      const rA = dado(o.seeds.agudos, "tejido"), hats = de("hat"), shaker = de("shaker"), ride = de("ride"), abiertos = de("capa");
      abiertos.forEach((x, i) => { if (i === 0) poner(x, "abierto", 1 + o.densidad * 2.2); });
      if (abiertos.length > 1 && !fijas[abiertos[1].id]) {           // dos abiertos: se turnan o uno contesta con un solo golpe
        const [a, b] = abiertos, base = L.get(a.id), partes = !fijas[a.id] && base.size / o.compases >= 1.5 && rA() < 0.6 ? tejer(base, "pregunta", rA) : null;
        if (partes) { L.set(a.id, partes[0]); L.set(b.id, partes[1]); rol[a.id] = "pregunta"; rol[b.id] = "respuesta"; metas[b.id] = 1; } else poner(b, "abierto", 0.8);
        abiertos.slice(2).forEach((x) => poner(x, "adorno", 0.3));
      }
      const meta = (2.5 + o.densidad * 10.5) * (1 - E.aire * 0.3), lleva = hats.length ? hats : shaker.length ? shaker.slice(0, 1) : ride.slice(0, 1);
      if (lleva.length) {
        const [a0, b0] = lleva.length > 1 && !o.doblar ? (rA() < 0.3 ? [lleva[1], lleva[0]] : lleva) : [lleva[0], null];
        const modos = E.tejido.split(" "); let modo = b0 ? rA.de([...modos, ...modos, rA.de(TEJIDOS)]) : "";
        if (o.ritmo === "break" || o.ritmo === "breaks") {           // la mitad de los breaks llevan sus propios hats
          const t = [...brk[2]].map((c, i) => (c === "H" ? (i % 4 ? "5" : "8") : "0")).join("");
          if (!fijas[a0.id] && rA() < 0.5) { L.set(a0.id, desarrollar(mutar(t, rA), mutar(t, rA), rA, o)); rol[a0.id] = "pulso"; metas[a0.id] = meta; }
        }
        if (!L.has(a0.id)) poner(a0, "pulso", b0 && ["acentos", "trenza", "pregunta"].includes(modo) ? Math.min(14, meta * 1.25) : b0 ? meta * 0.75 : meta, "hat");
        // Si la línea va casi corrida no queda aire para otro ritmo encima: se reparte por acentos.
        if (b0 && ["capas", "solista"].includes(modo) && L.get(a0.id).size > total * 0.6) modo = "acentos";
        if (b0 && !fijas[b0.id]) {
          // El abierto ya cortó lo suyo antes de repartir (si no, una de las dos puede quedar sin nada).
          const abre = suena().abierto, flujo = new Map([...L.get(a0.id)].filter(([p]) => !abre.has(p)));
          const partes = !fijas[a0.id] && ["acentos", "trenza", "pregunta"].includes(modo) ? tejer(flujo, modo, rA) || tejer(flujo, "acentos", rA) : null;
          if (partes) { L.set(a0.id, partes[0]); L.set(b0.id, partes[1]); const n = {acentos: ["acento", "ghost"], trenza: ["trenza", "trenza"], pregunta: ["pregunta", "respuesta"]}[modo]; rol[a0.id] = n[0]; rol[b0.id] = n[1]; metas[b0.id] = meta * 0.5; }
          else poner(b0, modo === "solista" ? "solista" : "capa", modo === "solista" ? 1.2 + o.densidad * 2 : meta * 0.45);
          if (!partes) despejar(b0);
        }
        lleva.slice(2).forEach((x) => poner(x, "solista", 1.5));
        if (o.doblar) lleva.slice(1).forEach((x) => { if (!fijas[x.id]) { L.set(x.id, new Map(L.get(lleva[0].id))); rol[x.id] = "pulso"; } });
        shaker.filter((x) => !lleva.includes(x)).forEach((x) => poner(x, "textura", entre(meta * (0.9 - E.aire * 0.5), 2, 14)));
        ride.filter((x) => !lleva.includes(x)).forEach((x) => poner(x, "marca", 1.5 + o.densidad * 4));
      }
      if (o.doblar && abiertos.length > 1) abiertos.slice(1).forEach((x) => { if (!fijas[x.id]) { L.set(x.id, new Map(L.get(abiertos[0].id))); rol[x.id] = "abierto"; } });
      // La forma: las capas de color pueden guardarse para la segunda mitad de cada 8 compases.
      const rF = dado(o.seeds.forma, "capas"), color = [...ride.filter((x) => rol[x.id] === "marca"), ...hay.filter((x) => REGISTRO[x.papel] === "medio" && ["respuesta", "motor"].includes(rol[x.id]) && x.id !== primera)];
      let guardadas = 0;                                              // a lo más un tercio: el beat parte armado
      if (o.compases >= 8 && !E.entra) for (const x of color) if (!fijas[x.id] && L.has(x.id) && rF() < o.frase * 0.6 && guardadas < Math.ceil(color.length / 3)) {
        guardadas++;
        const m = r8(rF), l = new Map([...L.get(x.id)].filter(([p]) => m[Math.floor(p / 32) % 4]));
        if (l.size) L.set(x.id, l);
      }
    }
    for (const x of de("crash")) { rol[x.id] = "forma"; de0.add(x.id); L.set(x.id, new Map(Array.from({length: Math.ceil(o.compases / 8)}, (_, i) => [i * 128, 104]))); }
    nadieMudo();
    // Voces rehechas solas (⟳): cada una se escribe de nuevo escuchando a las demás, que no se mueven.
    for (const [id, seed] of o.propias || []) {
      const x = hay.find((s) => s.id === id);
      if (!x || !L.has(id) || fijas[id] || x.papel === "bombo" || x.papel === "caja") continue;
      const r = dado(seed, id, "propia"), reg = REGISTRO[x.papel], posibles = {cerrado: ["pulso", "capa", "capa"], suave: ["textura"], marca: ["marca"], abierto: ["abierto"], medio: [rol[id] === "adorno" ? "adorno" : "motor", "respuesta", "guia", "ciclo"]}[reg];
      const otro = hay.some((s) => s.id !== id && s.papel === "hat"), n = r.de(posibles), papelNuevo = reg === "cerrado" && !otro ? "pulso" : reg === "medio" && n === "guia" && hay.some((s) => s.id !== id && rol[s.id] === "guia") ? "respuesta" : n;
      L.set(id, buscar(papelNuevo, x.papel, o, E, suena(id), metas[id] || Math.max(1, L.get(id).size / o.compases), r, L.get(id)));
      rol[id] = papelNuevo;
      if (reg === "cerrado" && !o.doblar) despejar(x);
    }

    // Bombo o caja rehechos solos: los demás siguen como estaban, y los ghosts nuevos les hacen lugar.
    if (o.seeds.bombo2) ponerBombo(hacerBombo(Object.assign({}, o, {seeds: Object.assign({}, o.seeds, {bombo: o.seeds.bombo2})}), E, brk));
    if (o.seeds.caja2) {
      const medios = new Set(hay.filter((x) => REGISTRO[x.papel] === "medio" && L.has(x.id)).flatMap((x) => [...L.get(x.id).keys()]));
      const otroBrk = BREAKS[o.quiebre] || dado(o.seeds.caja2, "break").de(Object.values(BREAKS));
      ponerCaja(hacerCaja(Object.assign({}, o, {seeds: Object.assign({}, o.seeds, {caja: o.seeds.caja2})}), E, otroBrk, guia), medios);
    }

    // El abierto corta al cerrado (salvo que lo deje mudo).
    const cortes = new Set(de("capa").flatMap((x) => [...(L.get(x.id) || new Map()).keys()]));
    for (const x of de("hat")) { const l = L.get(x.id); if (!l || fijas[x.id]) continue; const q = [...l].filter(([p]) => !cortes.has(p)); if (q.length) L.set(x.id, new Map(q)); }
    if (E.entra) {                                                    // intro: las capas entran de a una
      const fila = hay.filter((x) => !de0.has(x.id) && L.has(x.id)), rE = dado(o.seeds.forma, "entra"), orden = fila.map((x) => [REGISTRO[x.papel] === "cerrado" ? -1 : rE(), x]).sort((a, b) => a[0] - b[0]).map((x) => x[1]);
      orden.forEach((x, i) => { const desde = Math.floor(i / Math.max(1, orden.length) * o.compases * 0.8) * 16, l = new Map([...L.get(x.id)].filter(([p]) => p >= desde)); if (l.size) L.set(x.id, l); });
    }
    const extra = new Map();                                          // id → golpes fuera de la grilla [t, fuerza]
    if (!E.engranaje) remates();
    nadieMudo();
    return {notas: tocar(), papeles: rol, guia: [...guia.keys()].filter((p) => p < 32)};

    // Nadie encendido queda mudo.
    function nadieMudo() {
      for (const x of hay) if (!(L.get(x.id) || new Map()).size && !((x.papel === "bombo" || x.papel === "caja") && (E.sinBombo || E.entra || o.cajaGhosts))) {
        const rZ = dado(o.seeds.base, "nadie", x.id), S = suena(x.id), libres = [...Array(total).keys()].filter((p) => p % 4 && !S.medio.has(p) && !S.cerrado.has(p)), l = new Map(), lista = libres.length ? libres : [6, 14];
        for (let B = 0; B < o.compases; B += 2) { const c = lista.filter((p) => Math.floor(p / 32) === B / 2); l.set(c.length ? rZ.de(c) : Math.min(total - 1, B * 16 + 14), 6); }
        L.set(x.id, l); rol[x.id] = rol[x.id] || "adorno";
      }
    }
    // Un hat no toca donde ya toca otro, mientras le quede línea.
    function despejar(x) {
      const otros = suena(x.id).cerrado, l = new Map([...L.get(x.id)].filter(([p]) => !otros.has(p)));
      if (l.size >= o.compases * 0.75) L.set(x.id, l);
    }
    function r8(r) { return r.de([[0, 0, 1, 1], [0, 1, 0, 1], [0, 1, 1, 1], [1, 1, 0, 1], [1, 0, 1, 1]]); }

    // Engranaje (goa/web/ritmo.js): su relojería, con cada sonido en su capa. Dos hats: uno acentúa y el otro hace los ghosts.
    function engranar() {
      const clave = {hat: "hats", capa: "capa", shaker: "shaker", ride: "ride", perc: "perc", perc2: "perc2"}, mapa = [], nt = de("tom"), nf = de("fx");
      for (const x of hay) { const v = clave[x.papel] || (x.papel === "tom" ? `tom${Math.min(3, nt.indexOf(x) + 1)}` : x.papel === "fx" ? `fx${Math.min(2, nf.indexOf(x) + 1)}` : ""); if (v) mapa.push([x, v]); }
      const s = o.seeds, g = Ritmo.componerEngranaje({compases: o.compases, densidad: o.densidad, sincopa: o.sincopa, frase: o.frase, energia: o.energia, pocket: !!o.pocket || o.estilo === "pocket", activos: new Set(mapa.map((x) => x[1])),
        seeds: {hats: s.agudos, shaker: s.agudos + "s", ride: s.agudos + "r", capa: s.agudos + "c", perc: s.medios, perc2: s.medios + "2", tom: s.medios + "t", reparto: s.base}});
      const usado = {};
      for (const [x, v] of mapa) {
        const ns = g[v] || [], mismos = mapa.filter((y) => y[1] === v), i = usado[v] = (usado[v] ?? -1) + 1;
        let mias = ns;
        if (mismos.length > 1 && !o.doblar) mias = v === "hats" ? ns.filter(([, f]) => (i === 0 ? f >= 90 : f < 90)) : ns.filter(([t]) => Math.floor(t / 192) % mismos.length === i);
        if (!mias.length) mias = ns.filter((_, k) => k % mismos.length === i);
        if (fijas[x.id]) continue;
        exactas.set(x.id, mias.map(([t, f, d]) => [t, f, d])); L.set(x.id, new Map(mias.map(([t, f]) => [Math.max(0, Math.floor(t / 6)), Math.max(1, Math.round(f / 14))])));
        rol[x.id] = v === "hats" ? (mismos.length > 1 ? (i ? "ghost" : "acento") : "pulso") : v.startsWith("fx") ? "adorno" : v === "shaker" ? "textura" : v === "ride" ? "marca" : v === "capa" ? "abierto" : "ciclo"; metas[x.id] = Math.max(0.5, mias.length / o.compases);
      }
    }
    // Remates al final de la frase: habla una voz y las demás le hacen lugar, o calla todo un momento.
    function remates() {
      const voces = hay.filter((x) => ["perc", "perc2", "tom", "hat"].includes(x.papel) && L.has(x.id) && !fijas[x.id]);
      for (let c = o.cada - 1; c < o.compases; c += o.cada) {
        const r = dado(o.seeds.forma, "remate", c), grande = (c + 1) % 8 === 0 || c === o.compases - 1, ini = c * 16 + 8;
        if (!voces.length || r() >= o.frase * (grande ? 1.6 : 0.8)) continue;
        const tipo = r.de(E.fino || E.aire > 0.35 ? ["silencio", "eco", "voz"] : ["voz", "voz", "cruce", "eco", "silencio"]), x = r.de(voces.filter((v) => v.papel !== "hat" || voces.length < 2 || r() < 0.35).concat(voces[0])), l = L.get(x.id), desde = tipo === "voz" && grande ? 2 : 4;
        const callan = hay.filter((y) => !de0.has(y.id) && L.has(y.id) && !fijas[y.id] && (y.id !== x.id || tipo === "silencio"));
        for (let i = desde; i < 8; i++) for (const y of callan) if (L.get(y.id).size > 1 && !(tipo === "silencio" && i < 5)) L.get(y.id).delete(ini + i);
        if (tipo === "silencio") continue;
        for (let i = desde; i < 8; i++) l.delete(ini + i);
        const texto = tipo === "voz" ? r.de(["....4568", "..5.4678", "...6.568", "6..5..79", "..46.579", "5.6.7.89", "..6..6.8"]) : tipo === "cruce" ? r.de(["9..7..9.", ".8..7..9", "8..8..8."]) : r.de(["9..5..3.", "8.5.3.2.", "9...5..3"]);
        [...texto].forEach((d, i) => { if (+d) l.set(ini + i, +d); });
        if (tipo === "voz" && r() < o.frase * 0.6) extra.set(x.id, [...(extra.get(x.id) || []), [(ini + 7) * 6 + 3, 88]]);   // la fusa del final
        if (E.fino && r() < 0.6) extra.set(x.id, [...(extra.get(x.id) || []), [ini * 6 + 39, 60]]);
      }
    }
    // De líneas a notas: fuerza por registro, inclinada hacia la guía; swing solo en las semicorcheas débiles.
    function tocar() {
      const base = {hat: [24, 9.4], shaker: [18, 6.8], ride: [22, 7.8], capa: [26, 8.2], perc: [30, 9.2], perc2: [30, 9.2], tom: [32, 9], fx: [30, 8]}, res = {};
      const toms = de("tom"), dibujo = dado(o.seeds.medios, "toms").de([[2, 1, 0], [1, 2, 0], [2, 0, 1], [0, 2, 1], [2, 2, 1, 0], [0, 1, 0, 2]]);
      const rol0 = toms.length ? toms[0].id : "", solos = toms.filter((x) => x.id === rol0 || !fijas[x.id]).map((x) => x.id);
      for (const x of hay) {
        const l = L.get(x.id); if (!l) continue;
        const [b, k] = base[x.papel] || [0, 0], exacta = exactas.get(x.id), intacta = exacta && exacta.length && !(o.propias || []).some(([id]) => id === x.id);
        if (fijas[x.id]) { res[x.id] = fijas[x.id].filter(([t]) => t < total * 6).map((n) => n.slice()); continue; }
        if (intacta) { res[x.id] = exacta.filter(([t]) => t >= 0 && t < total * 6).map((n) => n.slice()); continue; }
        const rH = dado(o.seeds.base, "h", x.id), lleno = l.size > total * 0.75, ns = [];
        for (const [p, v] of [...l].sort((a, c) => a[0] - c[0])) {
          if (p < 0 || p >= total) continue;
          const g = guia.get(p) || 0, propio = de0.has(x.id);
          let f = propio ? v : (b + v * k) * (g === 9 ? 1.12 : g ? 1.04 : 0.94);
          if (!propio || v < 105) f += (rH() * 2 - 1) * 12 * o.humano;
          const atras = p % 2 && x.papel !== "bombo" && !(x.papel === "caja" && v > 90) && !(lleno && x.papel === "shaker" && o.swing < 0.1) ? Math.round(o.swing * 3) : 0;
          ns.push([p * 6 + atras, Math.round(entre(f, 14, 127)), x.papel === "capa" ? 4 : 3]);
        }
        for (const [t, f] of extra.get(x.id) || []) if (t < total * 6) ns.push([t, f, 1]);
        res[x.id] = ns.sort((a, c) => a[0] - c[0]);
      }
      // Los toms son un instrumento: la línea del primero se reparte y dibuja una melodía que vuelve cada 2 compases.
      if (toms.length > 1 && !(E.engranaje && o.ritmo === "4x4") && !fijas[rol0] && res[rol0]) {
        const linea = res[rol0]; solos.forEach((id) => { res[id] = []; });
        let n = 0, B = -1;
        for (const nota of linea) { const q = Math.floor(nota[0] / 192); if (q !== B) { B = q; n = 0; } res[solos[dibujo[n++ % dibujo.length] % solos.length]].push(nota); }
        solos.forEach((id, i) => { if (!res[id].length) { const rico = solos.find((y) => res[y].length > 1); 
          if (rico) res[id].push(res[rico].splice(Math.floor(res[rico].length / 2), 1)[0]);
          else { const x = linea[linea.length - 1]; res[id].push([(x[0] + 18 * (i + 1)) % (total * 6), Math.round(x[1] * 0.8), 3]); } } rol[id] = rol[rol0]; });
      }
      return res;
    }
  }

  // ---- Elegir: qué tan bien suena el conjunto y cuánto se aleja de lo anterior ----
  const papelesDe = (o) => Object.fromEntries(o.sonidos.map((x) => [x.id, x.papel]));
  function calidad(g, o) {
    const E = ESTILOS[o.estilo] || ESTILOS.goa, P = papelesDe(o), largo = o.compases * 16, todo = Array(largo).fill(0), medio = Array(largo).fill(0), cerrado = Array(largo).fill(0);
    for (const [id, ns] of Object.entries(g.notas)) for (const [t] of ns) { const p = Math.floor(t / 6); if (p >= largo || p < 0) continue; const reg = REGISTRO[P[id]]; if (reg) todo[p]++; if (reg === "medio") medio[p]++; if (reg === "cerrado") cerrado[p]++; }
    const ps = medio.map((x, i) => (x ? i : -1)).filter((i) => i >= 0), hayMedio = o.sonidos.some((x) => REGISTRO[x.papel] === "medio"), barro = todo.filter((x) => x > 3).length / largo, aire = todo.filter((x) => !x).length / largo;
    const choque = medio.filter((x) => x > 1).length / Math.max(1, ps.length), igual = (a, b) => { let n = 0; for (let i = 0; i < 16; i++) if (!!todo[a * 16 + i] === !!todo[b * 16 + i]) n++; return n / 16; };
    let hueco = 0, x = 0; for (const c of medio) { x = c ? 0 : x + 1; hueco = Math.max(hueco, x); }
    let s = -barro * 3 - choque * 2.5 - Math.abs(aire - entre(0.45 - (o.densidad ?? 0.5) * 0.5 + E.aire * 0.25, 0, 0.6)) * 1.2;
    if (hayMedio) s -= Math.abs(sinc(ps) - (0.2 + (o.sincopa ?? 0.4) * 0.6)) * 1.6 + (hueco > 40 ? 0.5 : 0);
    if (o.compases >= 4) { const vuelve = igual(0, 2); s -= vuelve < 0.6 ? 0.6 : vuelve === 1 && igual(1, 3) === 1 && (o.frase ?? 0.5) > 0.3 ? 0.3 : 0; if (igual(0, 1) === 1) s -= 0.3; }
    return s;
  }
  // De 0 (los mismos pasos) a 1. Media por sonido, sin bombo ni caja; `solo`: solo esos ids.
  function distancia(a, b, o, solo) {
    const P = papelesDe(o), ids = o.sonidos.map((x) => x.id).filter((id) => (solo ? solo.includes(id) : REGISTRO[P[id]]) && ((a.notas[id] || []).length || (b.notas[id] || []).length));
    const pasos = (g, id) => new Set((g.notas[id] || []).map(([t]) => Math.floor(t / 6)));
    return ids.length ? ids.reduce((s, id) => { const x = pasos(a, id), y = pasos(b, id), u = new Set([...x, ...y]).size; return s + (u ? 1 - [...x].filter((p) => y.has(p)).length / u : 0); }, 0) / ids.length : 0;
  }
  // La idea nueva: la mejor de muchas, contando cuánto se aleja de `anteriores` (beats ya compuestos, el más nuevo primero).
  function idea(o, anteriores = [], cuantas = 40, al = Math.random) {
    let mejor = null;
    for (let k = 0; k < cuantas; k++) {
      const seeds = semillas(al), g = componer(Object.assign({}, o, {seeds, propias: []}));
      const lejos = anteriores.length ? Math.min(...anteriores.map((x, i) => distancia(g, x, o) * (1 + i * 0.25))) : 0;
      const n = calidad(g, o) + lejos * 3 + al() * 0.25;
      if (!mejor || n > mejor.n) mejor = {n, seeds, g};
    }
    return mejor.seeds;
  }
  // Varias opciones distintas entre sí. `solo`: rehace solo esas voces de `o` (las demás quedan como están).
  function opciones(o, cuantas = 8, solo = null, al = Math.random) {
    const nueva = () => { const s = semillas(al), x = solo ? Object.assign({}, o, {propias: [...(o.propias || []).filter(([id]) => !solo.includes(id)), ...solo.map((id, i) => [id, s.base + i])],
      seeds: Object.assign({}, o.seeds, solo.some((id) => papelesDe(o)[id] === "bombo") ? {bombo2: s.bombo} : {}, solo.some((id) => papelesDe(o)[id] === "caja") ? {caja2: s.caja} : {})}) : Object.assign({}, o, {seeds: s, propias: []}); return {o: x, g: componer(x)}; };
    const todas = Array.from({length: cuantas * 5}, nueva).map((x) => Object.assign(x, {n: calidad(x.g, o)})).sort((a, b) => b.n - a.n).slice(0, cuantas * 3), res = [todas.shift()];
    while (res.length < cuantas && todas.length) {
      const k = todas.map((x, i) => [Math.min(...res.map((y) => distancia(x.g, y.g, o, solo))) * 3 + x.n, i]).sort((a, b) => b[0] - a[0])[0][1];
      res.push(todas.splice(k, 1)[0]);
    }
    return res;
  }
  const api = {ESTILOS, GUIAS, BREAKS, NOMBRE_PAPEL, REGISTRO, componer, calidad, distancia, idea, opciones, semillas};
  if (typeof module !== "undefined") module.exports = api; else raiz.Baterista = api;
})(typeof window !== "undefined" ? window : globalThis);
