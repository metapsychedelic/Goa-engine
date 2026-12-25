// node pruebas/criar.js
const assert = require("assert");
const C = require("../goa/web/criar.js");
const linea = (nota) => Array.from({length: 16}, (_, k) => [k * 6, nota + (k % 3), 100, 5]);
const tema = () => ({partes: [{nombre: "Intro", compases: 8, energia: 0.2}, {nombre: "Sube", compases: 8, energia: 0.6}, {nombre: "Clímax", compases: 8, energia: 1}, {nombre: "Clímax 2", compases: 8, energia: 1}],
  pistas: [{id: "bajo", nombre: "Bajo", tipo: "notas"}, {id: "lead", nombre: "Lead", tipo: "notas"}, {id: "dos", nombre: "Dos", tipo: "notas"}, {id: "pads", tipo: "notas"},
    {id: "kit", nombre: "Kit", tipo: "kit", filas: [{papel: "bombo", nota: 36}, {papel: "hat", nota: 42}]}],
  clips: {b: {compases: 1, notas: linea(33)}, l: {compases: 1, notas: linea(69)}, d: {compases: 1, notas: linea(76)}, k: {compases: 1, notas: [[0, 36, 110, 3], [24, 36, 110, 3], [12, 42, 80, 3]]},
    pc0_lead: {compases: 4, notas: []}},
  regiones: ["bajo:b", "lead:l", "dos:d", "kit:k"].map((x, i) => ({id: "m" + i, pista: x.split(":")[0], clip: x.split(":")[1], desde: 256, pasos: 128}))
    .concat({id: "v", pista: "lead", clip: "pc0_lead", desde: 0, pasos: 128}), mezcla: []});
const de = (a, i, pid) => { const r = a.regiones.find((r) => r.pista === pid && r.desde === i * 128); return r ? a.clips[r.clip].notas : null; };
const op = {seed: 7, reservar: ["dos"], octava: false, sin_final: false, vaciar: true, intruso: false};
let a = tema(), res = C.criar(a, 2, op);
assert.ok(res.hechas >= 6 && !res.respetadas, JSON.stringify(res));
const intro = de(a, 0, "lead"), sube = de(a, 1, "lead");
assert.ok(intro.length < sube.length && sube.length < 16, `${intro.length} ${sube.length}`);
assert.ok(intro.every((n) => sube.some((m) => m[0] === n[0])), "lo de la intro sigue en la subida");
assert.ok(intro[0][3] > 5, "en la calma las notas se alargan");
assert.strictEqual(de(a, 0, "bajo"), null); assert.strictEqual(de(a, 0, "dos"), null);
assert.strictEqual(de(a, 1, "dos"), null, "reservada");
assert.ok(de(a, 3, "dos"), "en el segundo clímax sí suena");
assert.strictEqual(de(a, 3, "lead").length, 16);
assert.strictEqual(a.mezcla[0].tipo, "sinbombo");
assert.ok(!a.clips.pc0_lead, "el clip vacío de la plantilla se reemplaza");
// Lo editado a mano se respeta; lo demás se rehace igual con la misma seed
const r1 = a.regiones.find((r) => r.pista === "lead" && r.desde === 128);
a.clips[r1.clip].notas = [[0, 50, 90, 6]];
res = C.criar(a, 2, op);
assert.strictEqual(res.respetadas, 1); assert.deepStrictEqual(de(a, 1, "lead"), [[0, 50, 90, 6]]);
assert.deepStrictEqual(de(a, 0, "lead"), intro); assert.strictEqual(a.mezcla.length, 1);
// Candado y seed por parte
a = tema(); C.criar(a, 2, op);
const antes = JSON.stringify(de(a, 1, "lead")); let cambio = false;
for (let s = 1; s < 12; s++) { a.partes[1].cria.seed = s; C.criar(a, 2, op, 1); cambio = cambio || JSON.stringify(de(a, 1, "lead")) !== antes; }
assert.ok(cambio, "otra seed cambia la parte");
a.partes[1].cria.candado = true; const fijo = JSON.stringify(de(a, 1, "lead")); C.criar(a, 2, Object.assign({}, op, {seed: 99}));
assert.strictEqual(JSON.stringify(de(a, 1, "lead")), fijo);
// Intruso
a = tema(); C.criar(a, 2, Object.assign({}, op, {intruso: true}));
assert.ok(a.regiones.some((r) => r.pista === "dos" && r.desde === 240 && r.pasos === 16));
// Por arcos: cada parte sale de la ★ de su arco; el valle cierra el arco anterior; lo vacío, de la ★ anterior
a = tema(); a.partes = [["Intro", 0.4], ["Cima 1", 0.8], ["Valle", 0.2], ["Sube", 0.6], ["Cima 2", 1]].map(([nombre, energia]) => ({nombre, compases: 8, energia}));
a.partes[1].punto = 1; a.partes[4].punto = 2; a.regiones = a.regiones.filter((r) => r.id !== "v"); a.regiones.forEach((r) => { r.desde = 128; }); delete a.clips.pc0_lead;
a.clips.v2 = {compases: 1, notas: linea(50)}; a.regiones.push({id: "v2", pista: "lead", clip: "v2", desde: 512, pasos: 128});
for (let vez = 0; vez < 2; vez++) {
  C.criar(a, 4, op);
  assert.ok(a.partes[1].cria.madre, "desde cualquier ★ manda la ★1");
  assert.ok(de(a, 0, "lead").every((n) => n[1] >= 69) && de(a, 2, "lead").every((n) => n[1] >= 69), "primer arco");
  assert.ok(de(a, 3, "lead").every((n) => n[1] < 69), "la subida del segundo arco sale de su cima");
  assert.ok(de(a, 3, "bajo").every((n) => n[1] < 40), "el bajo que no se escribió viene de la ★1");
  assert.deepStrictEqual(de(a, 4, "lead"), linea(50));
}
// Rellenar tramo: todas las voces de la base llegan a cada parte, con menos notas; dos bajos/sintes por su papel
a = tema(); C.criar(a, 2, {seed: 1, tramo: true, reservar: [], recetas: (globalThis.rec = {})}, [0, 1]);
for (const i of [0, 1]) assert.ok(de(a, i, "lead") && de(a, i, "dos") && de(a, i, "dos").length < 16, "todas las voces");
assert.strictEqual(de(a, 0, "bajo"), null, "la intro sigue sin bajo");
assert.deepStrictEqual(C.version({id: "x", tipo: "notas"}, linea(76), 1, rec[1].dos), de(a, 1, "dos"), "la receta rehace lo mismo");
const calmas = new Set();
for (let s = 0; s < 8; s++) { a = tema(); a.partes[0].cria = {seed: s}; C.criar(a, 2, {seed: 1, tramo: true, reservar: []}, [0]); calmas.add(JSON.stringify([de(a, 0, "lead"), de(a, 0, "dos")])); }
assert.ok(calmas.size >= 4, "«Otra versión» cambia también las partes tranquilas");
console.log("criar: TODO OK");
