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

// Franja «Tónica»: poner, insertar, quitar y mover partes.
{
  const P2 = require("../goa/web/partes.js"), assert = require("assert");
  const a = {partes: [{compases: 16}, {compases: 16}], pistas: [], regiones: [], armonia: [{desde: 0, compases: 32}], tonica: []};
  const clip = {id: "a", desde: 0, compases: 32, notas: [0, -2], cada: 4, fase: 0};
  P2.ponerTonica(a, clip);
  P2.ponerTonica(a, Object.assign({}, clip, {id: "b", desde: 8, compases: 8}));
  assert.deepStrictEqual(a.tonica.map((x) => [x.desde, x.compases, x.fase]), [[0, 8, 0], [8, 8, 0], [16, 16, 16]]);
  P2.insertarCompases(a, 8, 4);
  assert.deepStrictEqual(a.tonica.map((x) => [x.desde, x.compases]), [[0, 8], [12, 8], [20, 16]]);
  P2.quitarCompases(a, 8, 4);
  assert.deepStrictEqual(a.tonica.map((x) => [x.desde, x.compases]), [[0, 8], [8, 8], [16, 16]]);
  assert.strictEqual(a.armonia.reduce((s, b) => s + b.compases, 0), 32);
  console.log("partes (tónica): TODO OK");
}

// Alargar y acortar una parte: clips, remates, transiciones, Mezcla, tónica, golpes, automatización y armonía.
const largo = () => ({partes: [{compases: 8}, {compases: 8}], clips: {a: {compases: 4}, f: {compases: 1}},
  pistas: [{id: "s", golpes: [[127, 1]], auto: {74: [[0, 0], [767, 127]]}}],
  regiones: [{id: "r1", pista: "s", clip: "a", desde: 0, pasos: 112}, {id: "fill", pista: "s", clip: "f", desde: 112, pasos: 16}, {id: "r2", pista: "s", clip: "a", desde: 128, pasos: 128}],
  transiciones: [{id: "rise", desde: 64, hasta: 128}, {id: "todo", desde: 0, hasta: 128}, {id: "sig", desde: 240, hasta: 256}],
  mezcla: [{id: "m", desde: 112, hasta: 128}], tonica: [{desde: 0, compases: 8}], armonia: [{desde: 0, compases: 8}, {desde: 8, compases: 8}], loop: {desde: 0, hasta: 8}});
for (const n of [4, -4]) {
  const a = largo(), e = 128 + n * 16; P.cambiarLargo(a, 0, n);
  const rg = (id) => { const r = a.regiones.find((x) => x.id === id); return [r.desde, r.pasos]; };
  const tr = (id) => { const t = a.transiciones.find((x) => x.id === id); return [t.desde, t.hasta]; };
  assert.deepStrictEqual([rg("r1"), rg("fill"), rg("r2")], [[0, e - 16], [e - 16, 16], [e, 128]], "clips " + n);
  assert.deepStrictEqual([tr("rise"), tr("todo"), tr("sig")], [[e - 64, e], [0, e], [240 + n * 16, 256 + n * 16]], "transiciones " + n);
  assert.deepStrictEqual([a.mezcla[0].desde, a.mezcla[0].hasta, a.tonica[0].compases, a.loop.hasta], [e - 16, e, 8 + n, 8 + n]);
  assert.strictEqual(a.pistas[0].golpes[0][0], 127 + n * 16);
  assert.ok(Math.abs(a.pistas[0].auto[74][1][0] - e * 6) <= 2, "la curva llega al final");
  assert.deepStrictEqual(a.armonia.map((b) => [b.desde, b.compases]), [[0, 8 + n], [8 + n, 8]]);
  assert.strictEqual(a.partes[0].compases, 8 + n);
}
{ // Duplicar en la línea una parte con escena del Taller: la copia tiene sus propios clips y estado
  const a = {partes: [{nombre: "A", compases: 4, escena: "x"}, {nombre: "B", compases: 4}], armonia: [], pistas: [],
    clips: {"tl-x-bajo": {compases: 4, notas: [[0, 40, 100, 6]]}}, taller: {x: {firmas: {bajo: "f"}}},
    regiones: [{id: "1", pista: "bajo", clip: "tl-x-bajo", desde: 0, pasos: 64}, {id: "2", pista: "bajo", clip: "tl-x-bajo", desde: 64, pasos: 32, transponer: 12}]};
  P.separarEscena(a, 1, "x", "y");
  a.clips["tl-y-bajo"].notas[0][1] = 50;
  const as = require("assert");
  as.strictEqual(a.clips["tl-x-bajo"].notas[0][1], 40); as.strictEqual(a.regiones[1].clip, "tl-y-bajo"); as.strictEqual(a.regiones[1].transponer, 12);
  as.strictEqual(a.partes[1].escena, "y"); as.deepStrictEqual(a.taller.y, a.taller.x); as.strictEqual(a.regiones[0].clip, "tl-x-bajo");
}
{ // Los rises y FX de la MicroFreak se corren con las partes
  const as = require("assert"), a = {partes: [{compases: 8}, {compases: 8}], armonia: [], pistas: [], clips: {}, regiones: [], freak_fx: [{id: "f", desde: 64, hasta: 128, p: {tipo: "rise"}}, {id: "g", desde: 192, hasta: 200, p: {tipo: "fx"}}]};
  P.cambiarLargo(a, 0, 4);
  as.deepStrictEqual(a.freak_fx.map((x) => [x.desde, x.hasta]), [[128, 192], [256, 264]]);
}
console.log("partes (largo): TODO OK");
