// El baterista: compone el beat. Un solo motor para la pantalla, el Taller y las baterías del Estudio.
// Funciones puras; las prueba pruebas/baterista.js.
//
// La regla: SUMAR NUNCA QUITA. Cada sonido se escribe solo, entero, sin mirar a los otros: prender uno no le mueve ni
// un golpe a nadie, y al apagarlo vuelve lo de antes. Que igual conversen sale de que todos leen lo mismo:
//  1. el bajo (dónde entra, cuánto dura y con qué fuerza: perfilBajo), que llega como dato;
//  2. la guía: los acentos de 2 compases, propios del estilo y de la seed, elegidos según el bajo.
// Los golpes pueden caer juntos: el ritmo rico es la suma, y la relación va en las fuerzas.
//
// Cada sonido tiene un rol: el del estilo (su dibujo propio: DIBUJOS), llano (corrido, el dibujo lo ponen los acentos), acompaña (otro ritmo encima, el de la
// guía), contesta (después del bajo y de la guía), acento (marca) o adorno (de vez en cuando).
//
// La densidad es un corte: los 32 pasos de cada bloque de 2 compases van en fila por importancia y suenan los primeros
// n. Subirla nunca borra; bajarla saca lo más suave. Ni ella ni el volumen cambian la fuerza de los que quedan.
"use strict";
(function (raiz) {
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

  // El sonido llano: la fuerza de cada semicorchea del tiempo, o de 2 compases en los que cruzan.
  const CELDAS = {recto: ["5284", "4293", "3184", "5394", "5283528352855284", "4193419341934295"], goa: ["6274", "5284", "6394", "5274628452746285", "6285627362856275"], rueda: ["4385", "3596", "4486", "4385448543854596", "3586358645863596"], empuja: ["3258", "2468", "4358", "3258325832583468", "2467245824672459"], suave: ["3152", "2041", "4163", "3152316231523163", "1041204110412052"],
    cruza: ["9329329293293292", "8328329382329328", "9239329392392932", "8283283282832832", "9323932393239329"], tres: ["93293293293293293293293293293293", "83283283283283283283283283283283", "93262932629326293262932629326293", "28328328328328328328328328328328", "93252329325232932523293252329325"]};

  // ---- Las firmas: el dibujo con que se reconoce cada estilo ----
  // Fuerza de 1 a 9 por paso, en 1 o 2 compases. La seed elige una versión y le cambia algún golpe; la densidad suma o quita alrededor.
  const DIBUJOS = {
    hat: {
      corre: ["5284528452845284", "4293429342934293", "4385438543854385"], contra: ["..9...9...9...9.", "..9...9...9..59.", "..9...9..49...9."],
      ocho: ["6.9.6.9.6.9.6.9.", "8.5.9.5.8.5.9.5.", "5.9.5.9.5.9.5.96"], galope: ["9.479.479.479.47", "8.698.698.698.69", "..98..98..98..98"],
      tres: ["9..6..9..6..9..6..9..6..9..6..9.", "9..9..9..9..9.9.9..9..9..9..9.9.", "..9..9..9..9..9...9..9..9..9..9."], cinco: ["9..6.9..6.9..6.9..6.9..6.9..6.9.", "9.7..9.7..9.7..9.7..9.7..9.7..9."],
      roto: ["9..59.4..9.59.4.9.4..95..94...95", "..94.59...9459.4..94.5.9..9..594", "9.5..9.45..9..5.9.5..9.4..9.5.94"], poco: ["......9.......9.", "..9.......9.....", "..............9........9......9."],
      swing: ["9..69..69..69..6", "9..69..69..6.7.6", "..96..95..96..95"], rafaga: ["9.......9...5679", "..9.......9.4568", "9...........4567..9.....9...5679"]},
    capa: {
      contra: ["..8...8...8...8."], dos: ["......8.......8.", "..8.......8....."], uno: ["..............8.", "......................8........."], tarde: ["..........8.....", "..........8...............8...7."],
      cruza: [".....8.....8....", "...8.......8....", "...8..8....8..8."], ciclo: ["..8....8....8....8....8....8....", "......8......8......8......8...."]},
    shaker: {
      corre: ["3142314231423142", "4152415241524152"], alza: ["1357135713571357", "2468246824682468"], contra: ["..6...6...6...6.", "..6..36...6..36."], swing: ["6..46..46..46..4", ".4.6.4.6.4.6.4.6"],
      tres: ["6..6..6..6..6.6.", "6..4..6..4..6..4..6..4..6..4..6."], poco: ["....5.......5...", "............5.5.", ".......5.......5"]},
    ride: {
      negras: ["8...8...8...8..."], ocho: ["8.5.8.5.8.5.8.5.", "8.6.8.668.6.8.66"], contra: ["..8...8...8...8."], tres: ["8..8..8..8..8.8.", "8..5..8..5..8..5..8..5..8..5..8."], poco: ["8...............", "........8.......", "8.......................8......."]},
    perc: {
      p332: ["9..7..8.9..7..8.", "9..7..8...7.8...", "9..7..8.9..7.68."], clave: ["9..9..9...9.9...", "..9.9...9..9..9.", "9..9...9..9.9..."], tribal: ["9.67..8.6.8.67..9.67..8.689.6.7.", "..89.67...89.6.8..89.67.8.6.8967", "9..68.6.9..68.689..68.6..89.67.8"],
      pregunta: ["9..8.7..................9..8.7..", "..9.8..9..................8.9..7", ".........8.7.9...........8.7..9."], repite: [".9..9..9..9..9.9", "9..9..9..9..9..9..9..9..9..9..9.", "...9..9..9..9......9..9..9..9..."],
      contra: ["...9...9...9...9", ".9.....9.9.....9", "...9...9...9.7.9"], cola: ["............9878............9.79", "..............89...........68.89", ".............9.8..........9.8.98"], roto: [".9.7..8..9...7.8..8.97...8.9..7.", "9.8...7.9.8..7...9..87..9...8.79", "..9.8.7...98...9.7..9..8..9.7..8"],
      aire: ["......9.........", "...9.......................9....", "...........9.............9......"]},
    // 7 a 9: el golpe firme; 1 a 6: ghosts
    caja: {
      dos: ["....9.......9...", "....9.......9.......9.......9..3"], empuje: ["....9.......9.......9.......9.89", "....9.......9..7....9.......9.79"], medio: ["........9.......", "........9...............9.....3."],
      cuatro: ["............9...", "............9......3........9..."], cruza: ["...8..8.....9......8..8.....9.8.", "......8..8..9.........8..8..9..7"], quebrada: ["....9.....8..9......9..8.....9..", "....9..8..9.........9..8..8...9.", "....9......8..8.....9..8......8."],
      clave: ["...8..8...8.8...", "..8.8......8..8...8.8......8..8."], corrida: ["....9.........8.....9.......9...", "....9.......9.....8...8.....9..."]}};

  // Lo propio de cada estilo. guia: familias de acentos; celdas: cómo acentúa el llano; ciclo: cuántos sonidos llevan un
  // ciclo impar que se desfasa; aire: cuánto deja sin tocar; firma: qué dibujo llevan hat, abierto, shaker, ride, percusión y caja; mas:
  // cuánto tocan los que acompañan y contestan; fino: golpes dobles sueltos.
  const ESTILOS = {
    psy: {n: "Psy recto", g: "recto", firma: "contra|ocho uno|dos poco|corre negras|contra aire|contra|cola dos", mas: 0.45, guia: "contra aire", celdas: "recto", ciclo: 0.05, aire: 0.3},
    goa: {n: "Goa clásico", g: "recto", firma: "galope contra alza contra|negras p332|clave|repite|pregunta dos", mas: 0.6, guia: "contra empuje clave", celdas: "goa recto", ciclo: 0.15, aire: 0.15},
    rolling: {n: "Rolling", g: "recto", firma: "corre dos|contra contra|poco contra|poco contra|aire|repite dos", mas: 0.5, guia: "empuje contra", celdas: "rueda recto", ciclo: 0.1, aire: 0.1},
    progre: {n: "Progresivo", g: "recto", firma: "contra|swing tarde|uno swing|poco poco|contra pregunta|aire|clave cuatro", mas: 0.45, guia: "aire contra clave", celdas: "recto suave", ciclo: 0.2, aire: 0.4},
    full: {n: "Full-on", g: "recto", firma: "ocho dos|contra corre|contra negras|poco cola|contra|clave|pregunta empuje", mas: 0.6, guia: "contra empuje tribal", celdas: "recto rueda", ciclo: 0.05, aire: 0},
    climax: {n: "Clímax", g: "recto", firma: "corre contra alza|corre ocho tribal|roto|p332|clave corrida", mas: 0.85, guia: "empuje tresillo contra", celdas: "rueda empuja", ciclo: 0.1, aire: 0},
    minimal: {n: "Minimal oscuro", g: "recto", firma: "poco uno|tarde poco|contra poco pregunta|aire|cola medio", mas: 0.35, guia: "aire contra", celdas: "suave", ciclo: 0.3, aire: 0.6},
    intro: {n: "Intro", g: "recto", firma: "contra|poco uno|dos poco|contra poco aire|pregunta dos", mas: 0.4, guia: "contra aire", celdas: "suave recto", ciclo: 0.1, aire: 0.5, entra: true},
    hipno: {n: "Hipnótico", g: "sinc", firma: "tres uno|ciclo poco|tres tres|poco repite|pregunta|aire cuatro", mas: 0.4, guia: "tresillo", celdas: "tres suave", ciclo: 0.8, aire: 0.25},
    swing: {n: "Psy con swing", g: "sinc", firma: "swing dos|uno swing contra|poco clave|p332|pregunta cruza", mas: 0.5, guia: "empuje clave", celdas: "empuja goa", ciclo: 0.1, aire: 0.2},
    cruzado: {n: "Rim cruzado", g: "sinc", firma: "ocho|contra cruza poco|contra poco|negras clave|repite cruza", mas: 0.5, guia: "clave tresillo", celdas: "cruza recto", ciclo: 0.45, aire: 0.2},
    tribal: {n: "Tribal", g: "sinc", firma: "poco uno|tarde swing|alza poco tribal cruza", mas: 0.8, guia: "tribal clave", celdas: "cruza rueda", ciclo: 0.15, aire: 0.1},
    forest: {n: "Forest", g: "sinc", firma: "roto cruza|ciclo tres|poco tres|poco roto|tribal quebrada", mas: 0.65, guia: "roto tribal", celdas: "cruza tres rueda", ciclo: 0.5, aire: 0},
    oscuro: {n: "Oscuro", g: "sinc", firma: "rafaga|poco tarde corre poco roto|cola|repite quebrada", mas: 0.6, guia: "roto empuje", celdas: "empuja cruza", ciclo: 0.35, aire: 0.1},
    roto: {n: "Roto", g: "sinc", firma: "ocho|roto dos|tarde swing|contra poco|ocho clave|roto|pregunta corrida", mas: 0.6, guia: "roto clave", celdas: "cruza goa", ciclo: 0.2, aire: 0.2},
    sinbombo: {n: "Sin bombo", g: "sinc", firma: "swing|tres cruza|ciclo alza|swing tres|ocho tribal|clave|p332 dos", mas: 0.8, guia: "clave tresillo tribal", celdas: "goa cruza", ciclo: 0.35, aire: 0.2, sinBombo: true},
    intel: {n: "Minimal inteligente", g: "fino", firma: "rafaga|poco tarde|ciclo tres|poco poco|tres aire|pregunta|repite medio", mas: 0.5, guia: "aire clave", celdas: "suave cruza", ciclo: 0.7, aire: 0.5, fino: true},
    poli: {n: "Polimetría", g: "fino", firma: "cinco ciclo tres|poco tres repite|clave|roto cuatro", mas: 0.6, guia: "tresillo clave", celdas: "tres", ciclo: 1, aire: 0.2, fino: true},
    quir: {n: "Quirúrgico", g: "fino", firma: "poco|rafaga uno poco poco cola|aire|contra medio", mas: 0.4, guia: "aire roto", celdas: "suave", ciclo: 0.5, aire: 0.6, fino: true},
    micro: {n: "Microgroove", g: "fino", firma: "galope|swing tarde|cruza corre|poco poco|contra contra|roto|aire corrida", mas: 0.5, guia: "empuje clave", celdas: "rueda goa", ciclo: 0.35, aire: 0.2, fino: true},
    engr: {n: "Engranaje", g: "fino", firma: "cinco|tres cruza|ciclo poco|tres tres|poco roto|repite|contra medio", mas: 0.8, guia: "roto", celdas: "tres cruza", ciclo: 1, aire: 0.2, fino: true},
    noche: {n: "Night psy", g: "fino", firma: "corre|rafaga cruza|uno tres|poco contra|poco repite|contra clave", mas: 0.7, guia: "roto", celdas: "tres empuja", ciclo: 1, aire: 0, fino: true},
    pocket: {n: "Engranaje con pocket", g: "fino", firma: "swing|galope ciclo|cruza poco|swing contra|poco contra|clave|pregunta clave", mas: 0.6, guia: "roto", celdas: "goa tres", ciclo: 1, aire: 0.2, fino: true},
    idm: {n: "IDM roto", g: "fino", firma: "roto|cinco|rafaga ciclo|tarde poco|tres poco|tres cola|roto|pregunta clave", mas: 0.7, guia: "roto", celdas: "cruza tres", ciclo: 0.7, aire: 0.35, fino: true}};
  const ROLES = {estilo: "Del estilo", llano: "Llano", acompana: "Acompaña", contesta: "Contesta", acento: "Acento", adorno: "Adorno"};
  const NOMBRE_PAPEL = Object.assign({bombo: "Bombo", caja: "Caja", forma: "Marca la forma", molde: "Tu molde"}, ROLES);
  const ROL_DE = {hat: "estilo", shaker: "estilo", capa: "estilo", ride: "estilo", perc: "estilo", perc2: "contesta", tom: "contesta", pandereta: "contesta", fx: "adorno", crash: "forma"};
  // El hat de la MC-101 va encima del de la Circuit: por defecto acompaña.
  const rolDe = (x, aj) => (x.papel === "bombo" || x.papel === "caja" || x.papel === "crash" ? {crash: "forma"}[x.papel] || x.papel : ROLES[(aj || {}).rol] ? aj.rol : x.papel === "hat" && /^m/.test(x.id) ? "acompana" : ROL_DE[x.papel] || "contesta");

  // ---- Azar con seed ----
  const semillaDe = (...k) => { let h = 2166136261; for (const c of k.join("|")) h = Math.imul(h ^ c.charCodeAt(0), 16777619); h ^= h >>> 15; h = Math.imul(h, 2246822519); return (h ^ (h >>> 13)) >>> 0; };
  function dado(...k) {
    let a = semillaDe(...k);
    const r = () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    r.de = (xs) => xs[Math.floor(r() * xs.length)];
    return r;
  }
  const familias = (tabla, texto) => texto.split(" ").flatMap((f) => tabla[f] || []);  const h01 = (...k) => semillaDe(...k) / 4294967296;
  const debil = (p) => p % 2 === 1;
  const entre = (x, a, b) => Math.max(a, Math.min(b, x));
  const cuenta = (t) => [...t].filter((c) => c !== "0" && c !== ".").length;
  const sinc = (pasos) => (pasos.length ? pasos.reduce((s, p) => s + (debil(p) ? 1 : p % 4 === 2 ? 0.35 : 0), 0) / pasos.length : 0);
  // Un gesto chico sobre un texto de fuerzas. `firme`: no mueve los golpes fuertes (los estilos rectos lo siguen siendo).
  function mutar(t, r, firme) {
    const x = [...t].map(Number), hay = x.map((v, i) => (v ? i : -1)).filter((i) => i >= 0 && !(firme && x[i] >= 7)), libre = x.map((v, i) => (v ? -1 : i)).filter((i) => i >= 0);
    const que = r.de(["saca", "suma", "corre", "corre", "acento"]);
    if (que === "saca" && hay.length && cuenta(t) > 2) x[hay.slice().sort((a, b) => x[a] - x[b])[0]] = 0;
    else if (que === "suma" && libre.length) x[r.de(libre)] = 3 + Math.floor(r() * 3);
    else if (que === "corre" && hay.length) { const a = r.de(hay), b = (a + (r() < 0.5 ? 1 : x.length - 1)) % x.length; if (!x[b]) { x[b] = x[a]; x[a] = 0; } }
    else if (hay.length > 1) { const a = r.de(hay), b = r.de(hay); [x[a], x[b]] = [x[b], x[a]]; }
    return x.join("");
  }  // Un motivo de 2 compases (dos textos de 16) a lo largo del patrón: vuelve cada bloque y cambia el final (A A' A B).
  function desarrollar(a, b, r, o, firme) {
    const res = new Map(), cambia = (t) => mutar(t, r, firme);
    const b1 = r() < o.frase ? cambia(b) : b, a2 = r() < o.frase * 0.5 ? cambia(a) : a, b3 = r() < 0.3 + o.frase * 0.7 ? cambia(cambia(b)) : b;
    for (let c = 0; c < o.compases; c++) {
      const bloque = Math.floor(c / 2) % 4, t = c % 2 === 0 ? (bloque === 2 ? a2 : a) : [b, b1, b, b3][bloque];
      [...t].forEach((x, i) => { if (+x) res.set(c * 16 + i, +x); });
    }
    return res;
  }
  // ---- El bajo, en 32 pasos: `f` la fuerza con que entra (0-9) y `c` si está sonando ----
  // notas: [[pulso, nota, fuerza, largo]…]. Junta todas las vueltas de 2 compases y deja lo que se repite.
  function perfilBajo(notas, desde = 0, hasta = Infinity) {
    const f = Array(32).fill(0), c = Array(32).fill(0), vueltas = new Set();
    for (const [t, , v, d] of notas || []) {
      if (t < desde || t >= hasta) continue;
      const p = Math.round((t - desde) / 6), n = Math.max(1, Math.round((d || 6) / 6)); vueltas.add(p >> 5);
      f[p % 32] += v; for (let i = 0; i < Math.min(32, n); i++) c[(p + i) % 32]++;
    }
    const n = Math.max(1, vueltas.size), tope = Math.max(1, ...f);
    return vueltas.size ? {f: f.map((x) => (x >= tope * 0.3 ? Math.max(1, Math.round(x / tope * 9)) : 0)), c: c.map((x) => (x / n >= 0.4 ? 1 : 0))} : null;
  }
  const SIN_BAJO = {f: Array(32).fill(0), c: Array(32).fill(0)};
  const bajoDe = (b) => (b && Array.isArray(b.f) && b.f.length === 32 && Array.isArray(b.c) && b.c.length === 32 ? b : SIN_BAJO);
  const lleno = (b) => b.c.reduce((s, x) => s + x, 0) / 24;      // cuánto llena el bajo los tres huecos del bombo

  // ---- 1. La guía: entre las de su estilo, la que mejor calza con el bajo ----
  function hacerGuia(o, E, r) {
    const lista = familias(GUIAS, E.guia), b = bajoDe(o.bajo), quiere = o.sincopa * (1 - 0.4 * Math.min(1, lleno(b))), num = (t) => [...t].map((c) => (c === "x" ? "6" : "0")).join("");
    const elegir = (de) => lista.map((t) => {
      const ps = [...t].map((c, i) => (c === "x" ? i : -1)).filter((i) => i >= 0);
      return [Math.abs(sinc(ps) - quiere) - ps.reduce((s, p) => s + (b.f[de + p] >= 6 ? 0.5 : b.c[de + p] ? 0 : 0.35), 0) / ps.length + r() * 1.2, t];
    }).sort((x, y) => x[0] - y[0])[0][1];
    const a = num(elegir(0)), c = r() < 0.4 ? mutar(a, r) : num(elegir(16)), g = desarrollar(a, c, r, o), sueltos = [...new Set([...g.keys()].map((p) => p % 32))].sort((x, y) => x - y), fuertes = new Set();
    for (let k = 0; k < 3 && sueltos.length; k++) fuertes.add(sueltos.splice(Math.floor(r() * sueltos.length), 1)[0]);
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
  // → {firme, ghosts}
  function hacerCaja(o, E, brk, guia) {
    const r = dado(o.seeds.caja, "caja"), dibujo = o.cajaPlana ? "....9.......9..." : r.de(DIBUJOS.caja[E.firma.split(" ")[5]]), firme = new Map(), ghosts = new Map(), medio = o.ritmo === "medio_tiempo";
    if ((E.entra || E.sinBombo) && o.ritmo === "4x4") return {firme, ghosts};
    const seca = o.seca && o.ritmo === "4x4" ? r.de(CAJAS_SECAS) : null;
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
        else for (let p = 0; p < 16; p++) { const d = +dibujo[(c * 16 + p) % dibujo.length] || 0; if (d >= 7) firme.set(B + p, 88 + (d - 7) * 10); else if (d) ghosts.set(B + p, 14 + d * 8); }
        for (const [p, cond, v] of mios) if (cond(c, o) && !firme.has(B + p)) ghosts.set(B + p, v);
        if (c % o.cada === o.cada - 1 && o.ghost > 0 && !seca) { if (cierre === "doble") { ghosts.set(B + 14, 78); ghosts.set(B + 15, 90); } else if (cierre === "ghost") ghosts.set(B + 13, 50); }
      }
    }
    if (o.cajaGhosts) { firme.clear(); if (!ghosts.size) for (let c = 0; c < o.compases; c++) [7, 15].forEach((p) => ghosts.set(c * 16 + p, 40)); }
    return {firme, ghosts};
  }
  // ---- 3. Un sonido: todos los pasos de cada bloque de 2 compases, en fila por importancia ----
  const DE = {llano: [2, 6, 10, 14, 0, 4, 8, 12, 3, 7, 11, 15, 1, 5, 9, 13], bombo: [15, 11, 14, 7], caja: [15, 7, 9, 14, 11, 3, 6, 13, 1, 10, 5, 2]};
  // Cuántos golpes toca en 2 compases si no eliges tú la densidad.
  // El dibujo de un sonido con esta seed: una familia de las del estilo, armada por medios compases sacados de sus versiones.
  function dibujoDe(x, E, seed) {
    const h = (...k) => h01(seed, x.id, "dibujo", ...k), de = (l, ...k) => l[Math.floor(h(...k) * l.length)];
    const versiones = DIBUJOS[x.papel][de(E.firma.split(" ")[["hat", "capa", "shaker", "ride", "perc"].indexOf(x.papel)].split("|"), "familia")], largos = versiones.map((v) => (v.length === 32 ? v : v + v)), a = [0, 1, 2, 3].map((k) => de(largos, k).slice(k * 8, k * 8 + 8));
    if (x.papel === "perc" && h("vuelve") < 0.4) a[2] = a[0];        // a b a c
    return a.join("").replace(/\./g, "").length ? a.join("") : largos[0];
  }
  // Con cada seed otro sonido va adelante: unos tocan más y más fuerte, otros quedan atrás. Se sortea por sonido.
  const PESO = {hat: 0.25, shaker: 0.6, capa: 0.5, ride: 0.8};
  const plano = (x, seed) => 1 + (h01(seed, x.id, "plano") * 2 - 1) * (PESO[x.papel] ?? 0.7);
  function cuantos(rol, x, o, E, seed) {
    const d = o.densidad, a = (1 - E.aire * 0.35) * E.mas * plano(x, seed), grave = x.papel === "tom" ? 0.6 : 1;
    if (rol === "estilo") { const t = dibujoDe(x, E, seed), n = [...t].filter((c) => c !== ".").length * 32 / t.length; return Math.round(entre(d <= 0.55 ? n * (0.35 + 0.65 * d / 0.55) : n + (32 - n) * 0.3 * (d - 0.55) / 0.45, 1, 32) * (x.papel === "hat" ? 1 : entre(0.6 + 0.4 * plano(x, seed), 0.6, 1.2))) || 1; }
    return Math.round(entre(rol === "llano" ? 32 * entre(d * 2, 0.2, 1) : rol === "acompana" ? (5 + 14 * d) * a : rol === "contesta" ? (3 + 11 * d) * a * grave : rol === "acento" ? 3 + 7 * d : 1 + 2.5 * d, 1, 32));
  }
  // Cada rol puntúa los pasos (`orden`) y les pone fuerza (`v`). Escucha al bajo y a la guía, no a los otros sonidos.
  function filaDe(rol, x, o, E, guia, B, seed) {
    const h = (...k) => h01(seed, x.id, rol, ...k), b = bajoDe(o.bajo), ac = bajoDe(o.bajoAcento || o.bajo), m = o.frase, fila = [];
    // Cada sonido cambia en su propio momento: siempre hay algo que vuelve y algo nuevo. Pasados 16 compases, variaciones nuevas.
    const turno = VUELTAS[Math.floor(h("turno") * VUELTAS.length)][B % 8], vuelta = turno && turno + 10 * (B >> 3), lente = Math.floor(h("lente") * 3), tipo = Math.floor(h("tipo") * 4);
    const apoya = h("apoya") < 0.5, cicla = (rol === "acompana" || rol === "contesta") && h("ciclo") < E.ciclo, n = E.fino ? [5, 7, 9][Math.floor(h("n") * 3)] : [3, 5, 6][Math.floor(h("n") * 3)], fase = Math.floor(h("fase") * n);
    const familia = E.celdas.split(" "), celdas = CELDAS[familia[Math.floor(h("fam") * familia.length)]], celda = celdas[Math.floor(h("celda") * celdas.length)];
    const dibujo = rol === "estilo" ? dibujoDe(x, E, seed) : "", suelto = x.papel === "perc" ? 1 : 0.5;
    // El bajo que empuja en la 4.ª semicorchea (galope) se lleva el acento del llano.
    // (con el bajo de los acentos cambia la fuerza; con el de siempre, el lugar)
    const empujon = (z) => { const m = [2, 3].map((q) => z.f.reduce((s, f, i) => s + (i % 4 === q ? f : 0), 0)); return m[1] > m[0] * 1.25 && m[1] > 30; }, empuja = empujon(b), empujaAc = empujon(ac);
    for (let s = 0; s < 32; s++) {
      const p = s % 16, q = p % 4, g = guia.get(B * 32 + s) || 0, ant = (guia.get(B * 32 + s - 1) || 0) + (guia.get(B * 32 + s - 2) || 0) * 0.6;
      // Lo que se repite pesa más; el segundo compás de cada bloque cambia de vuelta en vuelta (A A' A B).
      const cambia = vuelta && s >= 16 ? (h("v", vuelta, s) - 0.5) * 3.6 * m : vuelta ? (h("v", vuelta, s) - 0.5) * 1.8 * m : 0;
      const ruido = h("p", p) * 1.1 + h("s", s) * 0.5 + cambia, entraBajo = b.f[s] / 9, aire = b.c[s] ? 0 : 1, despues = b.f[(s + 31) % 32] && !b.f[s] ? 1 : 0, acento = ac.f[s] / 9;
      let orden, v;
      if (rol === "llano") {
        const de = (e) => (celda.length === 4 ? +celda[e ? [0, 1, 3, 2][q] : q] : +celda[s % celda.length] + (e ? [0, 0, -2, 2][q] : 0)), t = de(empujaAc);
        v = entre(t + (g === 9 ? 2.6 : g && debil(s) ? 1.2 : g ? 0.4 : -0.6) + (acento > 0.85 && q ? 0.5 : 0) + cambia * 0.9, 1, 9);
        orden = de(empuja) * 2 - DE.llano.indexOf(p) * 0.05 + h("s", p) * 0.6;
      } else if (rol === "estilo") {
        // El dibujo manda. La seed le cambia algún golpe suave, y el segundo compás cambia algo de vuelta en vuelta.
        let d = +dibujo[s % dibujo.length] || 0;
        if (x.papel === "perc") {                                     // la síncopa corre golpes del motivo a los pasos débiles, o los devuelve a la corchea
          const en = (z) => +dibujo[(z + 32) % 32] || 0, k = o.sincopa - 0.45, corre = (z) => h("sinc", (z + 32) % 32) < Math.abs(k) * 1.5;
          if (k > 0) d = s % 2 ? d || (en(s - 1) && corre(s - 1) ? en(s - 1) : 0) : d && corre(s) && !en(s + 1) ? 0 : d;
          else if (q === 2) d = d || Math.max(en(s - 1) && corre(s - 1) ? en(s - 1) : 0, en(s + 1) && corre(s + 1) ? en(s + 1) : 0);
          else if (s % 2 && d && corre(s)) d = 0;
        }
        const a = h("m", s), c = vuelta && s >= 12 ? h("mv", vuelta, s) : 1;
        if (d && d < 9 && (a < 0.14 * suelto || c < 0.3 * m * suelto)) d = 0; else if (!d && q && (a < 0.05 * suelto || c < 0.13 * m * suelto)) d = 5;
        orden = d ? 5 + d : (g ? 0.8 : 0) + ruido + (q === 0 ? -0.6 : 0) + aire * 0.3;
        v = entre((d || 2.5 + h("f", p) * 2) + (d && g === 9 ? 0.7 : 0) + (d && acento > 0.85 && q ? 0.3 : 0) + cambia * 0.3, 1, 9);
      } else if (rol === "acompana") {
        const toma = (h("toma", p) < 0.7 ? 1 : 0.15) * (lente && (p < 8) !== (lente === 1) ? 0.45 : 1);   // cada uno toma lo suyo de la guía: no son copias
        orden = (g ? (g === 9 ? 2.4 : 1.7) * toma : 0) + ruido * 1.35 + (debil(s) ? o.sincopa : 0.45 - o.sincopa * 0.3) + (apoya ? entraBajo * 0.7 : aire * 0.6) - (q === 0 ? 0.55 : 0) + (cicla && (B * 32 + s) % n === fase ? 2.6 : 0);
        v = entre((g && toma > 0.4 ? (g === 9 ? 9 : 7) : 3 + h("f", p) * 3.5) + (acento > 0.85 ? 0.6 : 0) + cambia * 0.5, 2, 9);
      } else if (rol === "contesta") {
        orden = despues * 1.2 + aire * 0.6 + ant * 0.12 - (g ? 0.8 : 0) + ruido * 1.5 - (q === 0 ? 0.9 : 0) + (debil(s) ? o.sincopa * 0.8 : 0.2) + (cicla && (B * 32 + s) % n === fase ? 2.2 : 0);
        v = entre((despues || ant >= 9 ? 7.5 : 4.5) + h("f", p) * 1.5, 2, 9);
      } else if (rol === "acento") {
        const negras = x.papel === "ride" && h("negras") < 0.4, clap = x.papel === "perc2";
        const base = clap ? (p === 4 || p === 12 ? 4 : 0) : negras ? (q === 0 ? 3 : 0) : q === 2 ? [2.4, h("a", p >> 3, p % 8 < 4 ? 1 : 0) < 0.5 ? 3 : 0.9, 1.6, 1][tipo] : 0;
        orden = base + (g ? [0.5, 0.7, 1.6, 2.2][tipo] : 0) + ruido * 1.1 + (q === 2 && entraBajo > 0.7 ? 0.5 : 0) + (!clap && q === 3 && empuja ? 1 : 0) - (q === 0 && !negras ? 1.2 : 0);
        v = entre((base ? 7.5 : 5) + (g === 9 ? 1 : 0) + h("f", p), 2, 9);
      } else {                                                       // adorno: uno o dos, casi siempre hacia el final del bloque
        orden = h("s", s) + (s >= 20 ? 0.5 : 0) + (debil(s) ? 0.2 : 0) + cambia - (q === 0 ? 0.6 : 0);
        v = 6 + h("f", s) * 2.5;
      }
      // Los graves no caen sobre el bajo: ahí se embarra. Los demás pueden.
      if (x.papel === "tom") orden -= (b.f[s] ? 1.6 : 0) + (b.c[s] ? 0.7 : 0);
      fila.push([orden, s, v]);
    }
    return fila.sort((a, c) => c[0] - a[0] || a[1] - c[1]).map(([, s, v]) => [s, v]);
  }
  const VUELTAS = [[0, 1, 0, 2, 0, 1, 3, 2], [0, 0, 1, 2, 1, 0, 3, 2], [0, 1, 2, 1, 3, 1, 2, 4], [0, 2, 1, 0, 3, 2, 0, 1]];
  const FUERZA = {hat: [16, 10], shaker: [14, 7.4], ride: [20, 8.2], capa: [26, 8.4], perc: [24, 10], perc2: [24, 9.6], tom: [30, 9.2], fx: [30, 8], pandereta: [18, 8.6]};

  // ---- El beat entero ----
  const DEFECTO = {estilo: "goa", ritmo: "4x4", quiebre: "", compases: 8, densidad: 0.55, sincopa: 0.35, frase: 0.5, cada: 4, energia: 4, swing: 0, humano: 0.3, variacion: 0.4, ghost: 0.5, cajaGhosts: false, cajaPlana: false, doblar: false, redobles: "final", pocket: false};
  const NIVEL = {bombo: 1, hat: 2, shaker: 2, caja: 3, perc: 3, perc2: 3, tom: 3, pandereta: 3, capa: 4, ride: 4, fx: 4, crash: 4};
  const semillas = (al = Math.random) => Object.fromEntries(["base", "bombo", "caja"].map((k) => [k, Math.floor(al() * 0xffffff).toString(16).toUpperCase().padStart(6, "0")]));
  // o: {sonidos: [{id, papel}], seeds, propias: [[id, seed]…] (la seed de un solo sonido), fijas: {id: notas} (con candado),
  //     ajustes: {id: {dens: golpes en 2 compases, rol}}, bajo, bajoAcento: perfilBajo(…) (el segundo solo mueve fuerzas), …DEFECTO}
  // → {notas: {id: [[t, fuerza, largo]]}, papeles: {id: rol}, cuantos: {id: [golpes, máximo, mínimo]}}
  function componer(opciones) {
    const o = Object.assign({}, DEFECTO, opciones), E = ESTILOS[o.estilo] || ESTILOS.goa, total = o.compases * 16, ajustes = o.ajustes || {}, fijas = o.fijas || {}, propias = new Map(o.propias || []);
    o.seeds = Object.assign({base: "0", bombo: "0", caja: "0"}, o.seeds);
    o.cada = Math.max(1, Math.min(o.compases, o.cada));
    // Con molde (goa/web/molde.js) la guía y los roles de partida vienen dados.
    const guia = Array.isArray(o.guia) ? new Map([...Array(total).keys()].filter((p) => o.guia[p % 16]).map((p) => [p, o.guia[p % 16]])) : hacerGuia(o, E, dado(o.seeds.base, o.estilo, "base")), notas = {}, papeles = {}, cuenta_ = {};
    for (const x of o.sonidos) {
      if (!NIVEL[x.papel] || NIVEL[x.papel] > o.energia) continue;
      const aj = ajustes[x.id] || {}, rol = papeles[x.id] = o.roles && o.roles[x.papel] && !ROLES[aj.rol] ? o.roles[x.papel] : rolDe(x, aj), suya = propias.get(x.id);
      if (fijas[x.id]) { notas[x.id] = fijas[x.id].filter(([t]) => t < total * 6).map((n) => n.slice()); continue; }
      if (rol === "forma") { notas[x.id] = Array.from({length: Math.ceil(o.compases / 8)}, (_, i) => [i * 768, 104, 4]); continue; }
      const golpes = rol === "bombo" || rol === "caja" ? tambor(x, rol, aj, suya) : linea(x, rol, aj, suya);
      const atras = (p) => (debil(p) && rol !== "bombo" && !(rol === "caja" && golpes.get(p) > 90) ? Math.round(o.swing * 3) : 0) + (o.pocket ? (x.papel === "capa" ? 1 : (["acompana", "contesta"].includes(rol) || x.papel === "perc") && p ? -1 : 0) : 0);
      const [b, k] = FUERZA[x.papel] || [0, 0], propio = rol === "bombo" || rol === "caja", ns = [];
      for (const [p, v] of golpes) if (p < total) ns.push([p * 6 + atras(p), Math.round(entre((propio ? v : (b + v * k) * entre(0.72 + 0.28 * plano(x, suya || o.seeds.base), 0.72, 1.12)) + (propio && v >= 105 ? 0 : (h01(o.seeds.base, "h", x.id, p) * 2 - 1) * 12 * o.humano), 10, 127)), x.papel === "capa" ? 4 : 3]);
      if (!propio && o.redobles !== "no") ns.push(...dobles(x, rol, golpes, suya, b, k));
      notas[x.id] = ns.sort((a, c) => a[0] - c[0]);
    }
    if (o.doblar) for (const papel of ["hat", "capa"]) {             // «Doblados»: las dos máquinas tocan lo mismo
      const [a, ...otros] = o.sonidos.filter((x) => x.papel === papel && notas[x.id]);
      for (const x of otros) if (!fijas[x.id]) { notas[x.id] = notas[a.id].map((n) => n.slice()); papeles[x.id] = papeles[a.id]; }
    }
    return {notas, papeles, cuantos: cuenta_, guia: [...guia.keys()].filter((p) => p < 32)};

    // Bombo y caja: los del ritmo elegido (4x4, breaks, medio tiempo); la densidad suma empujes o ghosts y nunca saca el pulso.
    function tambor(x, rol, aj, suya) {
      const seeds = Object.assign({}, o.seeds, suya ? {[rol]: suya} : {}), oo = Object.assign({}, o, {seeds}), brk = BREAKS[o.quiebre] || dado(seeds.caja, "break").de(Object.values(BREAKS));
      const base = rol === "bombo" ? hacerBombo(oo, E, brk) : (() => { const {firme, ghosts} = hacerCaja(oo, E, brk, guia); return new Map([...ghosts, ...firme]); })();
      const pulso = rol === "bombo" ? 95 : 85, veces = Math.ceil(o.compases / 2), orden = DE[rol], enBloque = (B) => [...base].filter(([p]) => p >> 5 === B), n0 = Math.round(base.size / Math.max(1, o.compases / 2)), firmes = Math.round([...base.values()].filter((v) => v >= pulso).length / Math.max(1, o.compases / 2));
      cuenta_[x.id] = [aj.dens ?? n0, Math.max(n0, firmes) + orden.length * 2, firmes];
      if (aj.dens == null || !base.size) return base;
      const res = new Map();
      for (let B = 0; B < veces; B++) {
        const hay = enBloque(B).sort((a, c) => c[1] - a[1] || a[0] - c[0]), esta = new Set(hay.map((g) => g[0])), corto = Math.min(32, total - B * 32) / 32;
        const mas = [...Array(32).keys()].map((s) => B * 32 + s).filter((p) => !esta.has(p) && orden.includes(p % 16)).sort((a, c) => orden.indexOf(a % 16) - orden.indexOf(c % 16) || c - a).map((p) => [p, rol === "bombo" ? 66 + Math.round(h01(seeds.bombo, "mas", p % 32) * 16) : 32 + Math.round(h01(seeds.caja, "mas", p % 32) * 18)]);
        const fijo = hay.filter((g) => g[1] >= pulso).length;
        for (const [p, v] of [...hay, ...mas].slice(0, Math.max(fijo, Math.round(aj.dens * corto)))) res.set(p, v);
      }
      return res;
    }
    function linea(x, rol, aj, suya) {
      const seed = suya || o.seeds.base, n = entre(Math.round(aj.dens ?? cuantos(rol, x, o, E, seed)), 1, 32), res = new Map();
      cuenta_[x.id] = [n, 32, 1];
      // Intro: cada sonido entra en su momento (lo decide su seed), estén o no los otros; a los 16 compases ya están todos.
      const desde = E.entra && o.compases >= 4 ? Math.floor(({estilo: {hat: 0, perc: 0.45, capa: 0.3, ride: 0.4}[x.papel] ?? 0.25, llano: x.papel === "shaker" ? 0.25 : 0, acento: 0.3, acompana: 0.4, contesta: 0.55, adorno: 0.3}[rol] || 0) * (0.6 + h01(seed, x.id, "entra") * 0.9) * Math.min(16, o.compases) / 2) * 32 : 0;
      for (let B = 0; B * 32 < total; B++) {
        const largo = Math.min(32, total - B * 32);
        for (const [s, v] of filaDe(rol, x, o, E, guia, B, seed).filter(([s]) => s < largo).slice(0, Math.max(1, Math.round(n * largo / 32)))) if (B * 32 + s >= desde) res.set(B * 32 + s, v);
      }
      return res;
    }
    // Golpes dobles (fusas) encima de los que ya están: al final de la frase y, en los estilos finos o con «Todos», sueltos.
    function dobles(x, rol, golpes, suya, b, k) {
      if (!["acompana", "contesta"].includes(rol) && !(rol === "estilo" && x.papel === "perc")) return [];
      const res = [], s = suya || o.seeds.base;
      for (const [p, v] of golpes) {
        if (p >= total) continue;
        const c = p >> 4, fin = c % o.cada === o.cada - 1 && p % 16 >= 12;
        if (h01(s, x.id, "doble", p) < (fin ? o.frase * 0.5 : E.fino || o.redobles === "todos" ? 0.12 : 0)) res.push([p * 6 + 3, Math.round(entre((b + v * k) * 0.8, 10, 127)), 1]);
      }
      return res;
    }
  }

  // ---- Elegir: cuánto se aleja un beat de otro, en golpes y en acentos ----
  const papelesDe = (o) => Object.fromEntries(o.sonidos.map((x) => [x.id, x.papel]));
  // De 0 (igual) a 1. Media por sonido, sin bombo ni caja; `solo`: solo esos ids.
  function distancia(a, b, o, solo) {
    const P = papelesDe(o), ids = o.sonidos.map((x) => x.id).filter((id) => (solo ? solo.includes(id) : FUERZA[P[id]]) && ((a.notas[id] || []).length || (b.notas[id] || []).length));
    const de = (g, id) => { const m = new Map(); for (const [t, v] of g.notas[id] || []) m.set(Math.round(t / 6), v); return m; };
    return ids.length ? ids.reduce((s, id) => {
      const x = de(a, id), y = de(b, id); let dif = 0, tot = 0;
      for (const p of new Set([...x.keys(), ...y.keys()])) { const u = x.get(p) || 0, w = y.get(p) || 0; dif += Math.abs(u - w); tot += Math.max(u, w); }
      return s + (tot ? dif / tot : 0);
    }, 0) / ids.length : 0;
  }
  // La idea nueva: de varias, la que más se aleja de `anteriores` (beats ya compuestos, el más nuevo primero).
  function idea(o, anteriores = [], cuantas = 12, al = Math.random) {
    let mejor = null;
    for (let k = 0; k < (anteriores.length ? cuantas : 1); k++) {
      const seeds = semillas(al), g = anteriores.length ? componer(Object.assign({}, o, {seeds, propias: []})) : null, n = g ? Math.min(...anteriores.map((x, i) => distancia(g, x, o) * (1 + i * 0.25))) : 0;
      if (!mejor || n > mejor.n) mejor = {n, seeds};
    }
    return mejor.seeds;
  }
  // Varias opciones distintas entre sí. `solo`: otra seed solo para esos sonidos de `o` (los demás no se mueven).
  function opciones(o, cuantas = 8, solo = null, al = Math.random) {
    const nueva = () => { const s = semillas(al), x = solo ? Object.assign({}, o, {propias: [...(o.propias || []).filter(([id]) => !solo.includes(id)), ...solo.map((id) => [id, s.base])]}) : Object.assign({}, o, {seeds: s, propias: []}); return {o: x, g: componer(x)}; };
    const todas = Array.from({length: cuantas * 3}, nueva), res = [todas.shift()];
    while (res.length < cuantas && todas.length) {
      const k = todas.map((x, i) => [Math.min(...res.map((y) => distancia(x.g, y.g, o, solo))), i]).sort((a, b) => b[0] - a[0])[0][1];
      res.push(todas.splice(k, 1)[0]);
    }
    return res;
  }
  const api = {ESTILOS, GUIAS, BREAKS, DIBUJOS, ROLES, NOMBRE_PAPEL, rolDe, perfilBajo, componer, distancia, idea, opciones, semillas};
  if (typeof module !== "undefined") module.exports = api; else raiz.Baterista = api;
})(typeof window !== "undefined" ? window : globalThis);
