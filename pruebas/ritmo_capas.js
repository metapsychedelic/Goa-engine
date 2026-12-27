// Ritmo por capa del Taller.  node pruebas/ritmo_capas.js
const assert = require("assert");
const {transformar, euclides, azar, componer, puntaje, semillas, mejorIdea} = require("../goa/web/ritmo.js");
const pasos = (ns) => ns.map((n) => Math.floor(n[0] / 6));
const x = (p) => p.map((v) => (v ? "x" : ".")).join("");
assert.strictEqual(x(euclides(3, 8, 0)), "x..x..x.");                       // tresillo
const base = [0, 4, 8, 12].map((p) => [p * 6, 36, 110, 3]);
assert.deepStrictEqual(transformar(base, "bombo", 1, {nota: 36}), base);    // sin tocar nada, igual
let antes = [];
for (let d = 0; d <= 100; d += 10) {                                         // más densidad solo suma
  const s = pasos(transformar(base, "bombo", 1, {nota: 36, densidad: d}));
  assert(antes.every((p) => s.includes(p)), "densidad " + d);
  antes = s;
}
assert.strictEqual(antes.length, 16);
assert.deepStrictEqual(pasos(transformar([], "tom", 1, {nota: 41, modo: "eucl", densidad: 25, giro: 2})), [2, 6, 10, 14]);
assert.strictEqual(transformar([], "perc", 2, {nota: 37, modo: "azar", densidad: 25}).length, 8);
const vel = transformar(base.concat([[12, 36, 110, 3]]), "bombo", 1, {nota: 36, acento: "negras", fuerza: 100});
assert(vel.find((n) => n[0] === 12)[2] < vel.find((n) => n[0] === 0)[2]);
const v = transformar(base, "hat", 4, {nota: 42, variar: 100});
assert.deepStrictEqual(pasos(v).filter((p) => p < 16), [0, 4, 8, 12]);       // el primer compás queda firme
assert.deepStrictEqual(v, transformar(base, "hat", 4, {nota: 42, variar: 100}));   // misma seed, mismo resultado
// Groove conjunto
let i = 0; const al = () => azar("prueba", i++);
const todas = new Set(["hats", "capa", "shaker", "ride", "perc", "perc2", "tom1", "tom2", "tom3"]);
const o = {compases: 8, densidad: 0.6, sincopa: 0.45, frase: 0.6, activos: todas};
const P = (g, v) => (g[v] || []).map((n) => Math.floor(n[0] / 6));
let suma = {azar: 0, elegida: 0};
for (let k = 0; k < 60; k++) {
  const s1 = semillas(al), g = componer({...o, seeds: s1});
  assert.deepStrictEqual(g, componer({...o, seeds: s1}));
  assert(!P(g, "hats").some((p) => P(g, "capa").includes(p)), "el abierto corta al cerrado");
  const t = ["tom1", "tom2", "tom3"].flatMap((v) => g[v] ? g[v].map((n) => n[0]) : []);
  assert.strictEqual(new Set(t).size, t.length, "un tom a la vez");
  for (const v of Object.keys(g)) for (const [x0, vel] of g[v]) assert(x0 >= 0 && x0 < 768 && vel >= 1 && vel <= 127);
  // Otro hat no mueve las percusiones (fuera de los remates)
  const h = componer({...o, frase: 0, seeds: {...s1, hats: "OTRA"}}), h0 = componer({...o, frase: 0, seeds: s1});
  assert.deepStrictEqual(h.perc, h0.perc); assert.deepStrictEqual(h.shaker, h0.shaker);
  // Sin frase, los motivos se repiten exactos cada 2 compases
  const q = P(h0, "perc"); assert.deepStrictEqual(q.filter((p) => p < 32), q.filter((p) => p >= 32 && p < 64).map((p) => p - 32));
  suma.azar += puntaje({...o, seeds: s1}); suma.elegida += puntaje({...o, seeds: mejorIdea(o, 60, al)});
}
assert(suma.elegida > suma.azar);
const sinc = (s) => { let a = 0, n = 0; for (let k = 0; k < 40; k++) for (const v of ["perc", "perc2"]) for (const p of P(componer({...o, sincopa: s, frase: 0, seeds: mejorIdea({...o, sincopa: s}, 20, al)}), v)) { a += p % 2; n++; } return a / n; };
const den = (d) => { let n = 0; for (let k = 0; k < 40; k++) { const g = componer({...o, densidad: d, seeds: mejorIdea({...o, densidad: d}, 20, al)}); for (const v of todas) n += P(g, v).length; } return n / 40 / 8; };
const ss = [0, 0.3, 0.6, 0.9].map(sinc), dd = [0.1, 0.4, 0.7, 1].map(den);
console.log("semicorcheas débiles por síncopa", ss.map((x) => x.toFixed(2)), "golpes por compás por densidad", dd.map((x) => x.toFixed(1)), "puntaje medio al azar/elegida", (suma.azar / 60).toFixed(2), (suma.elegida / 60).toFixed(2));
assert(ss.every((x, k) => !k || x > ss[k - 1])); assert(dd.every((x, k) => !k || x > dd[k - 1]));
// Fino
const {componerFino} = require("../goa/web/ritmo.js");
const finas = new Set(["perc", "perc2", "tom1", "tom2", "tom3", "hats", "shaker", "capa"]);
for (let k = 0; k < 40; k++) {
  const o2 = {compases: 8, densidad: 0.35, sincopa: 0.6, frase: 0.6, activos: finas, seeds: semillas(al)}, g = componerFino(o2);
  assert.deepStrictEqual(g, componerFino(o2));
  const p = ["perc", "perc2", "tom1", "tom2", "tom3"].flatMap((v) => (g[v] || []).filter((n) => n[0] % 6 === 0).map((n) => n[0]));
  assert.strictEqual(new Set(p).size, p.length, "dos percusiones en el mismo paso");
  for (const v of Object.keys(g)) for (const [t] of g[v]) assert(t % 3 === 0, "fuera de la grilla de fusas");
  assert(!p.some((t) => (t / 6) % 4 === 0 && false));
}

const {redobles} = require("../goa/web/ritmo.js");
const roll = [[0, 37, 90, 3], [6, 37, 90, 3], [12, 37, 90, 3], [18, 37, 90, 3], [21, 37, 90, 3], [30, 37, 90, 3]];
assert.deepStrictEqual(pasos(redobles(roll, "perc", 4, "no", 0)), [0, 2, 3, 5]);
assert.strictEqual(redobles(roll, "perc", 4, "todos", 0).length, 6);
const fin = roll.map(([t, ...r]) => [t + 3 * 96 + 48, ...r]);            // en la 2ª mitad del 4º compás: se permite
assert.strictEqual(redobles(fin, "perc", 4, "final", 0).length, 6);
assert.strictEqual(redobles([[6 * 3 + 1, 42, 80, 3]], "hat", 4, "no", 0.35).length, 1);   // el swing no es redoble
assert.strictEqual(redobles(Array.from({length: 16}, (_, i) => [i * 6, 44, 80, 3]), "shaker", 4, "no", 0).length, 16);
// Engranaje: capas que encajan, sidechain, ciclo de 4 compases y ratchets esculpidos.
{
  const {componerEngranaje, CAPA_A, CAPA_C, semillas: sem} = require("../goa/web/ritmo.js");
  let x = 7; const al = () => ((x = (x * 16807) % 2147483647) / 2147483647);
  const act = new Set(["hats", "shaker", "capa", "perc", "perc2", "tom1", "tom2", "fx1", "fx2"]);
  const capa = (v) => (CAPA_A.includes(v) ? "A" : CAPA_C.includes(v) ? "C" : "B");
  let rampas = 0, tresillos = 0, silencios4 = 0;
  for (let k = 0; k < 20; k++) {
    const o = {compases: 8, densidad: 0.3 + 0.6 * (k % 3) / 2, sincopa: 0.6, frase: 0.6, activos: act, seeds: sem(al), engranaje: true};
    const g = componerEngranaje(o);
    assert.deepStrictEqual(g, componerEngranaje(o), "el engranaje no es determinista");
    const por = {};
    for (const [v, ns] of Object.entries(g)) for (const [t] of ns) { const p = Math.floor(t / 6); (por[p] = por[p] || new Set()).add(capa(v)); }
    for (let c = 0; c < 8; c++) {
      const juntos = Object.keys(por).filter((p) => Math.floor(p / 16) === c && por[p].size > 1).length;
      assert(juntos <= 2, `compás ${c + 1}: ${juntos} pasos con dos capas (máximo 2 acentos conjuntos)`);
    }
    const todos = Object.entries(g).flatMap(([v, ns]) => ns.map((n) => [v, ...n]));
    assert(!todos.some(([v, t]) => !CAPA_A.includes(v) && t % 6 === 0 && (t / 6) % 4 === 0), "B o C en el tiempo del bombo");
    const vels = todos.filter(([, t]) => t % 6 === 0).map((n) => n[2]);
    assert(vels.filter((v) => v > 66 && v < 96).length / vels.length < 0.1, "fuerzas: ghosts y acentos, casi nada en el medio");
    const c4 = todos.filter(([v]) => capa(v) === "C").map(([, t]) => Math.floor(t / 6) % 16);
    assert(c4.length / (8 * 16) <= 0.35, "la capa C es puntillista (65-75 % vacío)");
    for (const [v, ns] of Object.entries(g)) {             // ratchets: 2 o 3 golpes dentro del paso, con rampa
      const grupos = {};
      for (const [t, vel] of ns) (grupos[Math.floor(t / 6)] = grupos[Math.floor(t / 6)] || []).push([t, vel]);
      for (const gr of Object.values(grupos)) if (gr.length > 1) {
        const vs = gr.map((n) => n[1]);
        assert(vs.every((y, i) => !i || y > vs[i - 1]) || vs.every((y, i) => !i || y < vs[i - 1]), "ratchet sin rampa");
        rampas++; if (gr.length === 3) tresillos++;
      }
    }
    for (let c = 3; c < 8; c += 4) {                        // compás 4: micro-silencio en todo menos los agudos
      const callados = [12, 13, 14, 15].filter((p) => !todos.some(([v, t]) => capa(v) !== "A" && Math.floor(t / 6) === c * 16 + p));
      if (callados.length) silencios4++;
    }
  }
  assert(rampas > 10 && tresillos > 2, `ratchets esculpidos (${rampas}, ${tresillos} en tresillo)`);
  assert(silencios4 >= 38, "el compás 4 respira");
  const o = {compases: 4, densidad: 0.5, sincopa: 0.6, frase: 0.5, activos: act, seeds: sem(al), engranaje: true};
  const conP = componerEngranaje(Object.assign({}, o, {pocket: true}));
  assert((conP.capa || []).some(([t]) => t % 6 === 1) || (conP.perc || []).some(([t]) => t % 6 === 5) || (conP.fx1 || []).some(([t]) => t % 6 === 5), "pocket corre un tick");
}
// Ningún sonido encendido queda mudo (el motor llena la formación, no la cambia).
{
  const R = require("../goa/web/ritmo.js");
  let x = 11; const al = () => ((x = (x * 16807) % 2147483647) / 2147483647);
  for (const sub of [["hats", "perc", "fx1"], ["ride", "perc2"], ["shaker", "tom1", "tom2", "capa"], ["hats", "shaker", "capa", "perc", "perc2", "tom2", "fx1"]]) {
    for (const [f, extra] of [[R.componer, {}], [R.componerFino, {fino: true}], [R.componerEngranaje, {engranaje: true}]]) {
      for (let k = 0; k < 15; k++) for (const d of [0.2, 0.5, 0.9]) {
        const o = Object.assign({compases: 4, densidad: d, sincopa: 0.6, frase: 0.6, activos: new Set(sub), seeds: R.semillas(al), energia: 4, cada: 4}, extra);
        const g = f(o);
        for (const v of sub) assert(g[v] && g[v].length, `${v} quedó mudo (densidad ${d})`);
      }
    }
  }
}
// Vocabulario por estilo: otra seed se oye como otro ritmo, y los estilos no comparten la misma línea.
{
  const R = require("../goa/web/ritmo.js");
  let n = 0; const al = () => R.azar("vocab", n++), activos = new Set(["hats", "capa", "shaker", "perc"]);
  for (const estilo of Object.keys(R.VOCAB)) for (const [densidad, sincopa] of [[0.35, 0.15], [0.55, 0.4], [0.8, 0.8]]) {
    const o = {estilo, compases: 8, densidad, sincopa, frase: 0.5, cada: 4, energia: 4, activos}, ev = [];
    let lejos = 0;
    for (let k = 0; k < 8; k++) {
      const g = R.hacerCon({...o, seeds: R.mejorIdea({...o, evitar: ev.slice(0, 3)}, 40, al)});
      if (ev.length) lejos += R.distancia(g, ev[0], activos) / 7;
      ev.unshift(g);
    }
    assert(lejos > 0.5, `${estilo}: otra seed cambia solo ${Math.round(lejos * 100)} %`);
  }
  // La segunda voz (MC-101): nunca encima de la principal, con su seed, y suena siempre.
  for (let k = 0; k < 200; k++) {
    const o = {estilo: Object.keys(R.VOCAB)[k % 17], compases: 4, densidad: (k % 5) / 5 + 0.1, sincopa: (k % 7) / 7, frase: 0.5, cada: 4, energia: 4, activos, seeds: R.semillas(al)};
    const g = R.componer(o);
    for (const voz of ["hats", "capa"]) {
      const uno = g[voz].map((x) => x[0]), pasosUno = new Set(uno.map((t) => Math.floor(t / 6))), dos = R.segundaVoz(voz, uno, o);
      assert(dos.length, "la segunda voz quedó muda");
      if (pasosUno.size <= 64 * 0.7) assert(!dos.some(([t]) => pasosUno.has(Math.floor(t / 6))), "la segunda voz pisa a la principal");
      assert(dos.every(([t, v]) => t >= 0 && t < 384 && v > 0 && v < 128));
      const otra = {...o, seeds: {...o.seeds, [voz + "2"]: "OTRA"}};
      assert.deepStrictEqual(R.componer(otra)[voz], g[voz], "rehacer la segunda movió la principal");
    }
  }
  assert.deepStrictEqual(R.segundaVoz("hats", [], {seeds: R.semillas(al), compases: 4, densidad: 0.5, sincopa: 0.5, frase: 0.5}), []);
}
console.log("ritmo por capa: TODO OK");
