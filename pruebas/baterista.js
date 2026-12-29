// El baterista (goa/web/baterista.js): el beat entero, sonido por sonido.  node pruebas/baterista.js
const assert = require("assert");
const B = require("../goa/web/baterista.js"), {azar} = require("../goa/web/ritmo.js");
let q = 0; const al = () => azar("baterista", q++), media = (a) => a.reduce((x, y) => x + y, 0) / a.length;
const S = (txt) => txt.split(" ").map((x) => { const i = x.lastIndexOf(":"); return {id: x.slice(0, i), papel: x.slice(i + 1)}; });
const KIT = S("c:60:bombo c:62:caja c:64:hat c:65:capa m:36:bombo m:37:perc m:38:caja m:39:perc2 m:42:hat m:44:shaker m:46:capa m:41:tom m:45:tom m:48:tom m:49:crash m:51:ride m:54:pandereta m:56:shaker m:60:fx m:62:fx");
const COMUN = KIT.filter((x) => ["c:60", "c:62", "c:64", "c:65", "m:37", "m:42", "m:44", "m:51", "m:54"].includes(x.id));
// Los bajos de Yantra, en semicorcheas de un tiempo (o de un compás): [paso, largo, fuerza].
const tiempo = (c) => B.perfilBajo([...Array(8).keys()].flatMap((t) => c.map(([p, l, v]) => [t * 24 + p * 6, 40, v, l * 6]))), compas = (c) => B.perfilBajo([0, 1].flatMap((t) => c.map(([p, l, v]) => [t * 96 + p * 6, 40, v, l * 6])));
const BAJOS = {nada: null, rolling: tiempo([[1, 1, 80], [2, 1, 110], [3, 1, 110]]), galope: tiempo([[2, 1, 80], [3, 1, 115]]), offbeat: tiempo([[2, 2, 110]]), saltado: tiempo([[1, 1, 100], [3, 1, 100]]), goa90: tiempo([[0, 1, 70], [1, 1, 80], [2, 2, 120]]),
  sincopado: compas([[2, 1, 100], [3, 2, 100], [6, 2, 100], [10, 1, 100], [11, 2, 100], [14, 2, 100]]), trote: compas([1, 3, 6, 9, 11, 14].map((p) => [p, 1, 100])), zenon: compas([[1, 3, 100], [6, 5, 110], [13, 3, 90]]), dub: compas([[0, 5, 110], [7, 2, 90], [10, 4, 100]]), sub: compas([[0, 16, 100]])};
const estilos = Object.keys(B.ESTILOS), nombres = Object.keys(BAJOS), RITMOS = ["4x4", "4x4", "4x4", "breaks", "break", "medio_tiempo"];
const pasos = (g, id) => (g.notas[id] || []).map(([t]) => Math.round(t / 6)), sin = (l, id) => l.filter((x) => x.id !== id);
const opc = (estilo, k = 0, x = {}) => ({sonidos: KIT, estilo, compases: 8, ritmo: RITMOS[k % 6], densidad: [0.3, 0.55, 0.85][k % 3], sincopa: [0.15, 0.4, 0.8][k % 3], frase: [0.2, 0.5, 0.9][k % 3], bajo: BAJOS[nombres[k % nombres.length]], seeds: B.semillas(al), ...x});
assert.strictEqual(estilos.length, 24);

// 1. SUMAR NUNCA QUITA: apagar o prender cualquier sonido no le mueve nada a ningún otro, en ningún estilo, ritmo ni bajo.
let casos = 0;
for (const e of estilos) for (let k = 0; k < 12; k++) {
  const o = opc(e, k, {compases: [8, 4, 16, 1, 2, 3][k % 6]}), g = B.componer(o), E = B.ESTILOS[e], donde = `${e}/${k}`;
  assert.deepStrictEqual(g, B.componer(o), "no es determinista " + donde);
  for (const {id} of KIT) { const h = B.componer({...o, sonidos: sin(KIT, id)}); for (const x of sin(KIT, id)) { assert.deepStrictEqual(h.notas[x.id], g.notas[x.id], `${donde}: sin ${id} cambió ${x.id}`); casos++; } }
  for (const {id, papel} of KIT) {
    const mudo = (papel === "bombo" && E.sinBombo || papel === "caja" && (E.sinBombo || E.entra)) && o.ritmo === "4x4";
    assert(mudo || g.notas[id].length, `${donde}: ${id} quedó mudo`);
    for (const [t, v, d] of g.notas[id]) assert(Number.isInteger(t) && t >= 0 && t < o.compases * 96 && Number.isInteger(v) && v >= 1 && v <= 127 && d > 0, `${donde}: nota rara ${[id, t, v, d]}`);
  }
}
console.log(`sumar nunca quita: ${casos} comprobaciones`);

// 2. Densidad por sonido: subir solo suma, los que quedan no cambian de fuerza y los demás no se mueven.
for (const e of estilos) for (const id of ["c:60", "c:62", "c:64", "m:42", "m:37", "m:54", "c:65", "m:41", "m:60"]) {
  const o = opc(e, estilos.indexOf(e)), g0 = B.componer({...o, redobles: "no"}), [n0, max, min] = g0.cuantos[id]; let antes = null;
  if (!g0.notas[id].length) continue;
  assert(min <= n0 && n0 <= max && min >= 0, `${e} ${id}: ${[n0, max, min]}`);
  for (let n = Math.max(1, min); n <= max; n++) {
    const g = B.componer({...o, redobles: "no", ajustes: {[id]: {dens: n}}}), hay = new Map(g.notas[id].map(([t, v]) => [t, v]));
    if (antes) for (const [t, v] of antes) assert.strictEqual(hay.get(t), v, `${e} ${id}: de ${n - 1} a ${n} cambió el golpe ${t}`);
    for (const x of sin(KIT, id)) assert.deepStrictEqual(g.notas[x.id], g0.notas[x.id], `${e}: la densidad de ${id} movió ${x.id}`);
    antes = hay;
  }
  if (B.rolDe(KIT.find((x) => x.id === id)) !== "bombo" && !["c:62"].includes(id) && !B.ESTILOS[e].entra) assert.strictEqual(antes.size, 128, `${e} ${id}: al máximo va lleno`);
}
// La densidad general también solo suma, y se oye.
for (const e of estilos) { let antes = null; const o = opc(e, 1, {redobles: "no", ritmo: "4x4"}), n = [];
  for (const d of [0.1, 0.3, 0.5, 0.7, 0.9]) { const g = B.componer({...o, densidad: d}), t = COMUN.flatMap((x) => pasos(g, x.id).map((p) => x.id + p)); if (antes) for (const p of antes) assert(t.includes(p), `${e}: subir la densidad general borró ${p}`); antes = t; n.push(t.length); }
  assert(n[4] > n[0] * 1.4, `${e}: la densidad casi no se oye ${n}`); }

// 3. Un hat llano va lleno y otro lo acompaña encima, con sus propios acentos.
for (const e of estilos.filter((x) => !B.ESTILOS[x].entra)) { const o = opc(e, 1, {ritmo: "4x4", ajustes: {"c:64": {rol: "llano"}}}), g = B.componer(o); assert.strictEqual(pasos(g, "c:64").length, 128, e); assert.strictEqual(g.papeles["m:42"], "acompana"); assert(pasos(g, "m:42").length >= 8, e);
  assert.strictEqual(B.componer({...o, ajustes: {"m:42": {rol: "llano"}}}).papeles["m:42"], "llano"); }
// Los que acompañan no se copian entre sí.
{ let copias = 0, n = 0; for (const e of estilos) for (let k = 0; k < 8; k++) { const g = B.componer(opc(e, 1, {ritmo: "4x4"})), a = new Set(pasos(g, "m:37")), b = new Set(pasos(g, "m:42")), u = new Set([...a, ...b]).size; n++; if ([...a].filter((p) => b.has(p)).length / u > 0.75) copias++; }
  console.log(`acompañantes casi iguales: ${copias} de ${n}`); assert(copias / n < 0.03); }

// 4. El bajo: el beat lo escucha, y «Ajustar al bajo» solo mueve fuerzas.
let conBajo = [];
for (const e of estilos) for (const a of nombres) for (const b of nombres) if (a !== b) {
  const o = opc(e, 1, {bajo: BAJOS[a], ritmo: "4x4"}), g = B.componer(o), h = B.componer({...o, bajoAcento: BAJOS[b] || undefined});
  for (const x of KIT) assert.deepStrictEqual(h.notas[x.id].map((n) => n[0]), g.notas[x.id].map((n) => n[0]), `${e}: ajustar de ${a} a ${b} movió golpes de ${x.id}`);
  conBajo.push(B.distancia(g, B.componer({...o, bajo: BAJOS[b]}), {...o, sonidos: COMUN}));
}
console.log(`otro bajo, misma seed: cambia ${(100 * media(conBajo)).toFixed(0)} %`); assert(media(conBajo) > 0.1);
{ let sobre = 0, n = 0; for (const e of estilos) for (const b of nombres.slice(1, -1)) { const g = B.componer(opc(e, 0, {bajo: BAJOS[b], ritmo: "4x4"})); for (const id of ["m:41", "m:45", "m:48"]) for (const p of pasos(g, id)) { n++; if (BAJOS[b].f[p % 32]) sobre++; } }
  console.log(`toms sobre una nota del bajo: ${(100 * sobre / n).toFixed(0)} %`); assert(sobre / n < 0.25); }
{ let g = 0, r = 0; for (let k = 0; k < 40; k++) { const s = B.semillas(al), f = (b) => { const x = B.componer(opc("swing", 1, {seeds: s, bajo: BAJOS[b], ritmo: "4x4", ajustes: {"c:64": {rol: "llano"}}})).notas["c:64"]; const m = (q) => media(x.filter(([t]) => Math.round(t / 6) % 4 === q).map((n) => n[1])); return m(3) - m(2); }; g += f("galope"); r += f("offbeat"); }
  assert(g > r, "con galope el hat llano empuja hacia el bombo"); }
assert.strictEqual(B.perfilBajo([]), null); assert.deepStrictEqual(BAJOS.offbeat.c.slice(0, 4), [0, 0, 1, 1]);

// 5. El pulso no se pierde: bombo en las negras (solo se corre al final de la frase) y siempre hay una caja firme por compás.
for (const e of estilos.filter((x) => !B.ESTILOS[x].sinBombo)) for (let k = 0; k < 6; k++) {
  const g = B.componer(opc(e, 1, {ritmo: "4x4", variacion: 1, cada: 4, compases: 16, swing: 1})), llana = B.componer(opc(e, 1, {ritmo: "4x4", compases: 4, cajaPlana: true}));
  for (let c = 0; c < 16; c++) { const ps = pasos(g, "c:60").filter((p) => p >> 4 === c).map((p) => p % 16); assert(ps.length >= 4 && (c % 4 === 3 || [0, 4, 8, 12].every((p) => ps.includes(p))), `${e}: el bombo dejó de acompañar en ${c}`); }
  assert(g.notas["c:60"].every(([t]) => t % 6 === 0), "el swing corrió el bombo");
  if (!B.ESTILOS[e].entra) for (let c = 0; c < 16; c++) { assert(g.notas["c:62"].some(([t, v]) => Math.floor(t / 96) === c && v >= 78), `${e}: compás ${c} sin caja firme`); if (c < 4) assert([4, 12].every((p) => pasos(llana, "c:62").includes(c * 16 + p)), `${e}: «recta» es en 2 y 4`); }
}

// 6. MONOTONÍA. Entre seeds: cada una suena a otro beat. Dentro de una: vuelve, pero nunca se congela.
const corte = (g, o, c) => ({notas: Object.fromEntries(o.sonidos.map(({id}) => [id, (g.notas[id] || []).filter(([t]) => Math.floor(t / 96) === c).map(([t, v]) => [t % 96, v])]))});
const tabla = [];
for (const e of estilos) {
  const o = opc(e, 1, {ritmo: "4x4", sonidos: COMUN, bajo: BAJOS.rolling, compases: 32}), gs = Array.from({length: 24}, () => B.componer({...o, seeds: B.semillas(al)})), corto = (g) => ({notas: Object.fromEntries(COMUN.map(({id}) => [id, (g.notas[id] || []).filter(([t]) => t < (e === "intro" ? 1536 : 768))]))}), d = [];
  gs.forEach((a, i) => gs.slice(i + 1).forEach((b) => d.push(B.distancia(corto(a), corto(b), o))));
  // Pares de bloques de 2 compases seguidos sin ningún cambio, y qué tanto se parece el compás 17 al 1.
  let quietos = 0, n = 0; const lejos = [];
  for (const g of gs) { for (let b = 0; b < 15; b++) { n++; const x = (c) => COMUN.filter((s) => !["bombo", "caja"].includes(s.papel)).map((s) => pasos(g, s.id).filter((p) => p >> 5 === c).map((p) => p % 32).join()).join("|"); if (x(b) === x(b + 1)) quietos++; } lejos.push(media([1, 2, 3].map((k) => B.distancia(corte(g, o, 1), corte(g, o, k * 8 + 3), o)))); }
  tabla.push([e, media(d), Math.min(...d), quietos / n, media(lejos)]);
}
console.log("estilo     seeds distintas (media, mínima) · bloques repetidos tal cual · cambia a lo largo de 32 compases");
for (const [e, a, b, c, d] of tabla) console.log(`${e.padEnd(10)} ${(100 * a).toFixed(0)} %  ${(100 * b).toFixed(0)} %  ·  ${(100 * c).toFixed(0)} %  ·  ${(100 * d).toFixed(0)} %`);
for (const [e, a, b, c, d] of tabla) { assert(a > 0.4 && b > 0.25, `${e}: hay seeds que suenan igual (${a.toFixed(2)}, ${b.toFixed(2)})`); assert(c < (e === "intro" ? 0.12 : 0.05), `${e}: loop, ${c}`); assert(d > 0.15, `${e}: no evoluciona ${d}`); }

// Lo que SE OYE es la suma. Medir sonido por sonido engaña: en 0.292.0 eso salía bien y todos los estilos sonaban iguales.
// Con la fuerza sumada por paso (caja, agudos, medios): los estilos se distinguen y las seeds de un mismo estilo también.
{
  const BANDA = {"c:62": 0, "c:64": 1, "c:65": 1, "m:44": 1, "m:42": 1, "m:51": 1, "m:37": 2, "m:54": 2}, CASA = Object.fromEntries(estilos.map((e) => [e, B.ESTILOS[e].g === "fino" || e === "minimal" ? 0.4 : 0.58]));
  const vec = (e) => { const g = B.componer(opc(e, 1, {ritmo: "4x4", sonidos: COMUN.filter((x) => x.id !== "m:51"), bajo: BAJOS.rolling, densidad: CASA[e], sincopa: 0.45, frase: 0.55, compases: 4})), v = Array(96).fill(0); for (const id in BANDA) for (const [t, f] of g.notas[id] || []) v[BANDA[id] * 32 + Math.round(t / 6) % 32] += (f / 127) ** 1.5; return v; };
  const dist = (a, b) => { let x = 0, y = 0; a.forEach((u, i) => { x += Math.abs(u - b[i]); y += Math.max(u, b[i]); }); return x / y; }, V = Object.fromEntries(estilos.map((e) => [e, Array.from({length: 24}, () => vec(e))])), C = Object.fromEntries(estilos.map((e) => [e, V[e][0].map((_, i) => media(V[e].slice(0, 14).map((v) => v[i])))]));
  const entre = [], dentro = {}; let ok = 0, n = 0;
  estilos.forEach((a, i) => { dentro[a] = media(V[a].flatMap((x, k) => V[a].slice(k + 1).map((y) => dist(x, y)))); estilos.slice(i + 1).forEach((b) => { for (let k = 0; k < 8; k++) entre.push(dist(V[a][k], V[b][k])); }); for (const v of V[a].slice(14)) { n++; if (estilos.map((e) => [dist(v, C[e]), e]).sort((x, y) => x[0] - y[0]).slice(0, 3).some((x) => x[1] === a)) ok++; } });
  const flojo = Object.entries(dentro).sort((a, b) => a[1] - b[1])[0];
  console.log(`la suma: estilos distintos ${(100 * media(entre)).toFixed(0)} %, seeds de un estilo ${(100 * media(Object.values(dentro))).toFixed(0)} % (la que menos, ${flojo[0]}, ${(100 * flojo[1]).toFixed(0)} %) · el estilo se reconoce ${(100 * ok / n).toFixed(0)} %`);
  assert(media(entre) > 0.65, "los estilos suenan parecidos"); assert(flojo[1] > 0.38, `${flojo[0]}: sus seeds suenan parecidas`); assert(ok / n > 0.8, "no se reconoce el estilo");
}

// 7. Otra seed para un solo sonido lo cambia y no mueve a nadie. Con candado queda igual.
for (const e of estilos) for (const id of ["c:64", "m:42", "m:37", "c:65", "m:54", "m:51"]) {
  const o = opc(e, 1, {ritmo: "4x4"}), a = B.componer(o), r = B.opciones(o, 4, [id], al);
  for (const {g} of r) for (const x of sin(KIT, id)) assert.deepStrictEqual(g.notas[x.id], a.notas[x.id], `${e}: rehacer ${id} movió ${x.id}`);
  assert(Math.max(...r.map((x) => B.distancia(x.g, a, o, [id]))) > 0.08, `${e}: ${id} casi no cambia`);
}
{ const o = opc("goa", 1), a = B.componer(o), b = B.componer({...o, seeds: B.semillas(al), fijas: {"m:37": a.notas["m:37"]}}); assert.deepStrictEqual(b.notas["m:37"], a.notas["m:37"]); assert.notDeepStrictEqual(b.notas["m:42"], a.notas["m:42"]); }
{ const g = B.componer(opc("goa", 1, {doblar: true, ritmo: "4x4"})); assert.deepStrictEqual(g.notas["m:42"], g.notas["c:64"]); }
assert.strictEqual(B.opciones(opc("goa", 1), 8, null, al).length, 8);

// 8. La síncopa se oye.
{ const m = [0, 0.5, 1].map((s) => media(Array.from({length: 60}, (_, k) => { const p = pasos(B.componer(opc(estilos[k % 16], 1, {sincopa: s, ritmo: "4x4"})), "m:37"); return p.filter((x) => x % 2).length / p.length; }))); console.log("síncopa", m.map((x) => x.toFixed(2)).join(" → ")); assert(m[2] > m[0] + 0.12); }
console.log("baterista: TODO OK");
