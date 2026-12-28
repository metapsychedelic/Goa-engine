// node pruebas/criar.js
const assert = require("assert");
const C = require("../goa/web/criar.js");
const linea = (nota) => Array.from({length: 16}, (_, k) => [k * 6, nota + (k % 3), 100, 5]);
const tema = () => ({partes: [{nombre: "Intro", compases: 8, energia: 0.2}, {nombre: "Sube", compases: 8, energia: 0.6}, {nombre: "Clímax", compases: 8, energia: 1}, {nombre: "Clímax 2", compases: 8, energia: 1}],
  pistas: [{id: "bajo", nombre: "Bajo", tipo: "notas"}, {id: "lead", nombre: "Lead", tipo: "notas"}, {id: "dos", nombre: "Dos", tipo: "notas"}, {id: "pads", tipo: "notas"},
    {id: "kit", nombre: "Kit", tipo: "kit", filas: [{papel: "bombo", nota: 36}, {papel: "hat", nota: 42}]}],
  clips: {b: {compases: 1, notas: linea(33)}, l: {compases: 1, notas: linea(69)}, d: {compases: 1, notas: linea(76)}, k: {compases: 1, notas: [[0, 36, 110, 3], [24, 36, 110, 3], [12, 42, 80, 3]]},},
  regiones: ["bajo:b", "lead:l", "dos:d", "kit:k"].map((x, i) => ({id: "m" + i, pista: x.split(":")[0], clip: x.split(":")[1], desde: 256, pasos: 128}))
, mezcla: []});
const de = (a, i, pid) => { const r = a.regiones.find((r) => r.pista === pid && r.desde === i * 128); return r ? a.clips[r.clip].notas : null; };
const op = {seed: 1, reservar: [], octava: false, sin_final: false};
let a = tema(), rec = {}, res = C.criar(a, 2, Object.assign({}, op, {recetas: rec}), [0, 1, 3]);
assert.ok(res.hechas >= 8, JSON.stringify(res));
const intro = de(a, 0, "lead"), sube = de(a, 1, "lead");
assert.ok(intro.length < sube.length && sube.length < 16, `${intro.length} ${sube.length}`);
assert.ok(intro.every((n) => sube.some((m) => m[0] === n[0])), "lo de la intro sigue en la subida");
assert.ok(intro[0][3] > 5, "en la calma las notas se alargan");
assert.strictEqual(de(a, 0, "bajo"), null, "la intro va sin bajo");
for (const i of [0, 1]) assert.ok(de(a, i, "dos") && de(a, i, "dos").length < 16, "todas las secuencias llegan, con menos notas");
assert.strictEqual(de(a, 3, "lead").length, 16);
assert.deepStrictEqual(C.version({id: "x", tipo: "notas"}, linea(76), 1, rec[1].dos), de(a, 1, "dos"), "la receta rehace lo mismo");
// Guardada para la ★: en las demás no suena, salvo en otra cima; la primera secuencia nunca se guarda
a = tema(); C.criar(a, 2, Object.assign({}, op, {reservar: ["dos", "lead"]}), [0, 1, 3]);
assert.strictEqual(de(a, 1, "dos"), null); assert.ok(de(a, 3, "dos") && de(a, 1, "lead"));
// Lo que ya hay en la parte no se toca, y solo se rellena lo pedido
a = tema(); a.clips.mio = {compases: 1, notas: [[0, 50, 90, 6]]}; a.regiones.push({id: "z", pista: "lead", clip: "mio", desde: 128, pasos: 128});
C.criar(a, 2, op, [1]);
assert.deepStrictEqual(de(a, 1, "lead"), [[0, 50, 90, 6]]); assert.strictEqual(de(a, 0, "dos"), null);
assert.ok(C.aMano(a, 1) && !C.aMano(a, 0));
// «Otra versión» cambia también las partes tranquilas
const calmas = new Set();
for (let s = 0; s < 8; s++) { a = tema(); a.partes[0].cria = {seed: s}; C.criar(a, 2, op, [0]); calmas.add(JSON.stringify([de(a, 0, "lead"), de(a, 0, "dos")])); }
assert.ok(calmas.size >= 4);
a = tema(); C.criar(a, 2, op, [0]); const t1 = JSON.stringify(de(a, 0, "lead")); let otra = 0;
for (let s = 2; s < 8; s++) { a = tema(); C.criar(a, 2, Object.assign({}, op, {seed: s}), [0]); otra += JSON.stringify(de(a, 0, "lead")) !== t1; }
assert.ok(otra >= 2, "otra tirada cambia también el lead de la intro");
// Motivo sin final, intrusas y tramos por ★
a = tema(); C.criar(a, 2, Object.assign({}, op, {sin_final: true}), [1]); assert.ok(de(a, 1, "lead").every((n) => n[0] < 72));
assert.deepStrictEqual(C.intrusas([0, 1, 2, 3], 2, 7), [1]);
a.partes = [["Intro", 0.4], ["Cima 1", 0.8], ["Valle", 0.2], ["Sube", 0.6], ["Cima 2", 1]].map(([nombre, energia]) => ({nombre, compases: 8, energia}));
a.partes[1].punto = 1; a.partes[4].punto = 2;
assert.deepStrictEqual(C.tramos(a).map((t) => [t.base, t.partes]), [[1, [0, 1, 2]], [4, [3, 4]]]);
assert.ok(C.criar(tema(), 0, op, [1]).error);
console.log("criar: TODO OK");
