// Operaciones sobre las partes del tema (goa/web/partes.js).  node pruebas/partes.js
const assert = require("assert");
const P = require("../goa/web/partes.js");
const tema = () => ({tema: {tonica: "F", escala: "frigio"}, partes: [{nombre: "A", compases: 8}, {nombre: "B", compases: 16}, {nombre: "C", compases: 8}],
  pistas: [{id: "sec0", tipo: "notas", patches: [[8 * 16, 5, ""]], auto: {74: [[8 * 96, 30], [24 * 96 - 1, 30]]}}, {id: "bateria", tipo: "bateria"}, {id: "kit", tipo: "kit", filas: [{nombre: "Crash", nota: 49}]}],
  clips: {a: {compases: 8}, b: {compases: 4}},
  regiones: [{id: "r1", pista: "sec0", clip: "a", desde: 0, pasos: 128}, {id: "r2", pista: "sec0", clip: "b", desde: 128, pasos: 256}, {id: "r3", pista: "bateria", clip: "a", desde: 0, pasos: 512}],
  armonia: [{desde: 0, compases: 8, progresion: "x"}, {desde: 8, compases: 16, progresion: "y"}, {desde: 24, compases: 8, progresion: "z"}],
  transiciones: [{id: "t", desde: 8 * 16 - 16, hasta: 8 * 16}], loop: {desde: 8, hasta: 24}});
// Una parte nueva después de B (copia su armonía; lo de después se corre)
let a = tema(); P.insertarDespues(a, 1, {nombre: "B2", compases: 16});
assert.deepStrictEqual(a.partes.map((p) => p.nombre), ["A", "B", "B2", "C"]);
assert.deepStrictEqual(a.armonia.map((b) => [b.desde, b.compases, b.progresion]), [[0, 8, "x"], [8, 16, "y"], [24, 16, "y"], [40, 8, "z"]]);
assert.deepStrictEqual(a.regiones.filter((r) => r.pista === "bateria").map((r) => [r.desde, r.pasos]), [[0, 384], [640, 128]], "la región larga se parte y lo de después se corre");
assert.deepStrictEqual(a.loop, {desde: 8, hasta: 24});
assert.deepStrictEqual(a.pistas[0].auto[74], [[8 * 96, 30], [24 * 96 - 1, 30]]);
assert.strictEqual(P.total(a), 48);
// Mover B antes de A: todo lo de B queda al comienzo
a = tema(); P.moverParte(a, 1, -1);
assert.deepStrictEqual(a.partes.map((p) => p.nombre), ["B", "A", "C"]);
assert.deepStrictEqual(a.regiones.filter((r) => r.pista === "sec0").map((r) => [r.clip, r.desde, r.pasos]).sort(), [["a", 256, 128], ["b", 0, 256]]);
assert.deepStrictEqual(a.armonia.map((b) => b.progresion), ["y", "x", "z"]);
assert.deepStrictEqual(a.pistas[0].patches, [[0, 5, ""]]);
assert.deepStrictEqual(a.pistas[0].auto[74], [[0, 30], [16 * 96 - 1, 30]]);
assert.strictEqual(a.armonia.reduce((s, b) => s + b.compases, 0), 32);
// Entradas
a = tema();
assert.strictEqual(P.entradaDe(a, 1).id, "t");
const t = P.ponerEntrada(a, 2, "rise_largo");
assert.deepStrictEqual([t.desde, t.hasta, t.receta, t.filtro.on], [24 * 16 - 64, 24 * 16, "rise_largo", true]);
P.ponerEntrada(a, 1, ""); assert.strictEqual(P.entradaDe(a, 1), null);
assert.strictEqual(P.recetaAuto(0.3, 0.9), "drop"); assert.strictEqual(P.recetaAuto(0.5, 0.7), "rise_largo");
assert.strictEqual(P.recetaAuto(0.8, 0.4), "respiro"); assert.strictEqual(P.recetaAuto(0.5, 0.5), "redoble_crash");
console.log("partes: TODO OK");
// Insertar al comienzo corre todo: patches, golpes, automatización y transiciones; mover los lleva con su parte.
a = tema(); a.pistas[1].golpes = [[8 * 16, 1, 0, 100, 0]];
P.insertarCompases(a, 0, 8);
assert.deepStrictEqual([a.pistas[0].patches[0][0], a.pistas[1].golpes[0][0], a.pistas[0].auto[74][0][0], a.transiciones[0].hasta], [16 * 16, 16 * 16, 16 * 96, 16 * 16]);
P.insertarCompases(a, 16, 4);
assert.strictEqual(a.transiciones[0].hasta, 20 * 16, "la entrada de la parte corrida se va con ella");
a = tema(); a.pistas[1].golpes = [[8 * 16, 1, 0, 100, 0]];
a.transiciones = [{id: "t", desde: 24 * 16 - 16, hasta: 24 * 16}];       // entrada de C
P.moverParte(a, 2, -1);                                                   // A C B
assert.strictEqual(a.transiciones[0].hasta, 8 * 16);
assert.strictEqual(a.pistas[1].golpes[0][0], 16 * 16);
console.log("partes (marcas): TODO OK");

// Recorrido de tónica.
{
  const P2 = require("../goa/web/partes.js"), assert = require("assert");
  const esc = {frigio_dominante: [0, 1, 4, 5, 7, 8, 10]};
  const base = () => ({tema: {tonica: "E", escala: "frigio_dominante"}, partes: [{compases: 16}, {compases: 16}, {compases: 16}, {compases: 16}],
    armonia: [{desde: 0, compases: 64, tonica: "E", escala: "frigio_dominante", tono: 0}]});
  const E = 4, semis = [E, 2, 9, 2, E].map((pc) => P2.semisDe(pc, E));
  assert.deepStrictEqual(semis, [0, -2, -7, -2, 0]);
  assert.strictEqual(P2.semisDe(5, E), 1);              // F queda arriba, no 11 abajo
  let a = base();
  assert.strictEqual(P2.recorrido(a, semis, 0, "notas", esc), null);
  assert.deepStrictEqual(a.armonia.map((b) => b.centro), [0, -1, -4, -1, 0]);
  assert.ok(a.armonia.every((b) => b.tono === 0));
  assert.strictEqual(a.armonia.reduce((s, b) => s + b.compases, 0), 64);
  assert.strictEqual(P2.recorrido(a, semis, -1, "transportar", esc), null);
  assert.deepStrictEqual(a.armonia.map((b) => b.tono), [0, -2, -7, 0]);   // la última parte llega a casa
  assert.ok(a.armonia.every((b) => b.centro === 0));
  const antes = JSON.stringify(a.armonia);
  assert.ok(P2.recorrido(a, [0, -1], 0, "notas", esc));   // D# no está en la escala
  assert.strictEqual(JSON.stringify(a.armonia), antes);
  console.log("partes (recorrido): TODO OK");
}
