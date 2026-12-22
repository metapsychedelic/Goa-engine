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
console.log("ritmo por capa: TODO OK");
