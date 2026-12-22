// Ritmo por capa del Taller.  node pruebas/ritmo_capas.js
const assert = require("assert");
const {transformar, euclides} = require("../goa/web/ritmo.js");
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
console.log("ritmo por capa: TODO OK");
