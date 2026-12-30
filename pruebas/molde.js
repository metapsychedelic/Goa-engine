// El molde de la batería (goa/web/molde.js).  node pruebas/molde.js
const assert = require("assert");
const M = require("../goa/web/molde.js"), {azar} = require("../goa/web/ritmo.js");
let q = 0; const al = () => azar("molde", q++), cl = (x) => JSON.parse(JSON.stringify(x));
const KIT = "c:60:bombo c:62:caja c:64:hat c:65:capa m:36:bombo m:37:perc m:38:caja m:39:perc2 m:42:hat m:44:shaker m:46:capa m:41:tom m:49:crash m:51:ride m:54:pandereta m:56:shaker m:60:fx".split(" ").map((x) => { const i = x.lastIndexOf(":"); return {id: x.slice(0, i), papel: x.slice(i + 1)}; });
const op = (x = {}) => ({compases: 16, sonidos: KIT, densidad: 0.5, sincopa: 0.35, frase: 0.5, humano: 0.3, ...x}), paso = (n) => n[0] / 6;
const azaroso = () => { const m = M.nuevo("vacio", al); for (const v of M.VOCES) m.pasos[v] = [...Array(16)].map(() => (al() < 0.4 ? 1 + Math.floor(al() * 3) : 0)).join(""); m.cada = [2, 4, 8, 16][Math.floor(al() * 4)]; return m; };
const tal = (m, o) => Object.fromEntries(M.VOCES.map((v) => [v, [...Array(o.compases * 16).keys()].filter((p) => +m.pasos[v][p % 16]).map((p) => [p * 6, M.FUERZA[m.pasos[v][p % 16]]])]));

// 1. Sin capas, suena tal cual, con cualquier largo.
for (let k = 0; k < 60; k++) { const m = k ? azaroso() : M.nuevo("clasico", al), o = op({compases: 1 + (k * 7) % 64}), g = M.componer(m, o); for (const v of M.VOCES) assert.deepStrictEqual(g.notas[v].map((n) => n.slice(0, 2)), tal(m, o)[v]); assert(!KIT.some((x) => x.id[0] === "m" && g.notas[x.id])); }
// 2. Con todas las capas: ningún golpe tuyo se borra ni se mueve, y solo el hat cambia de fuerza.
for (let k = 0; k < 200; k++) {
  const m = azaroso(); for (const c of M.CAPAS) Object.assign(m.capas[c], {on: true, n: Math.floor(al() * 101)}); m.capas.acentos.donde = M.DONDE[k % 5][0];
  const o = op({compases: [1, 3, 8, 16, 32][k % 5]}), g = M.componer(m, o), base = tal(m, o); assert.deepStrictEqual(g, M.componer(cl(m), o));
  for (const v of M.VOCES) { const hay = new Map(g.notas[v]); for (const [t, f] of base[v]) { assert(hay.has(t), `${v} perdió ${t}`); if (v !== "c:64") assert.strictEqual(hay.get(t), f); } }
  assert.strictEqual(g.notas["c:64"].length, base["c:64"].length); assert.strictEqual(g.notas["c:65"].length, base["c:65"].length);
  for (const id in g.notas) for (const [t, f, d] of g.notas[id]) assert(Number.isInteger(t) && t >= 0 && t < o.compases * 96 && Number.isInteger(f) && f > 0 && f < 128 && d > 0, id + [t, f, d]);
  for (const [t, f] of g.notas["c:62"]) if (!base["c:62"].some((x) => x[0] === t)) assert(f < Math.max(...[...m.pasos["c:62"]].map((x) => M.FUERZA[x])), "ghost fuerte " + f);
}
// 3. Cada capa toca lo suyo: prenderla o cambiarle la seed no mueve lo demás.
const DE = {acentos: ["c:64"], ghosts: ["c:62"], bombo: ["c:60"], mc: KIT.filter((x) => x.id[0] === "m").map((x) => x.id)};
for (const c of M.CAPAS) { let otras = 0; for (let k = 0; k < 20; k++) {
  const m = M.nuevo("clasico", al); for (const x of M.CAPAS) m.capas[x].on = true; const a = M.componer(m, op()), z = cl(m); z.capas[c].seed = M.nuevaSeed(al); const d = M.componer(z, op());
  for (const {id} of KIT) if (!DE[c].includes(id)) assert.deepStrictEqual(d.notas[id], a.notas[id], `${c} movió ${id}`); if (JSON.stringify(a) !== JSON.stringify(d)) otras++; }
  assert(otras >= 14, `${c}: la seed casi no cambia nada (${otras} de 20)`); }
// 4. Subir la cantidad de ghosts solo suma.
{ const m = M.nuevo("clasico", al); m.capas.ghosts.on = true; let antes = []; for (let n = 0; n <= 100; n += 5) { m.capas.ghosts.n = n; const t = M.componer(m, op()).notas["c:62"].map(String); for (const x of antes) assert(t.includes(x)); antes = t; } assert(antes.length > 50); }
// 4b. Van de a ratos: compases limpios, golpes solos y gestos, sin repetirse de frase en frase; la expresión se nota.
{ let limpios = 0, solos = 0, gestos = 0, iguales = 0, N = 60; const por = [0, 0];
  for (let k = 0; k < N; k++) { const m = M.nuevo("clasico", al); m.capas.ghosts.on = true; const de = (ex) => { m.capas.ghosts.ex = ex; const t = M.componer(m, op({compases: 32})).notas["c:62"].filter((n) => n[1] < 80).map((n) => n[0]); return [...Array(32).keys()].map((c) => t.filter((x) => x >= c * 96 && x < c * 96 + 96).map((x) => x - c * 96)); };
    const x = de(50); limpios += x.filter((y) => !y.length).length; solos += x.filter((y) => y.length === 1).length; gestos += x.filter((y) => y.length > 1).length;
    for (let b = 1; b < 4; b++) if (JSON.stringify(x.slice(0, 8)) === JSON.stringify(x.slice(b * 8, b * 8 + 8))) iguales++; por[0] += de(0).flat().length; por[1] += de(100).flat().length; }
  const T = N * 32; console.log(`ghosts al 40 %: ${Math.round(limpios / T * 100)} % de compases limpios, ${Math.round(solos / T * 100)} % con uno, ${Math.round(gestos / T * 100)} % con un gesto`);
  assert(limpios / T > 0.5 && solos / T > 0.12 && gestos / T > 0.08); assert.strictEqual(iguales, 0); assert(por[1] > por[0] * 1.8); }
// 4c. La fuerza: el ghost más fuerte nunca llega a la caja, y mover la fuerza no mueve los golpes. «Solo ghosts» y la voz.
for (let k = 0; k < 40; k++) { const m = M.nuevo("clasico", al), t = (x) => x.map((n) => n[0]), gh = (id, x = {}) => { Object.assign(m.capas.ghosts, {on: true, n: 70, ex: 60}, x); return M.componer(m, op({compases: 32})).notas[id] || []; };
  const solo = gh("c:62", {solo: true, fuerza: 40}), todo = gh("c:62", {solo: false}), top = Math.max(...solo.map((n) => n[1])); assert(solo.length && top <= 47, "" + top); assert.strictEqual(todo.length, solo.length + 64);
  const tope = gh("c:62", {solo: true, fuerza: 500}); assert(Math.max(...tope.map((n) => n[1])) < 95); assert.deepStrictEqual(t(tope), t(solo));
  for (const id of ["m:38", "m:37"]) { assert.deepStrictEqual(t(gh(id, {solo: false, voz: id, fuerza: 40})), t(solo)); assert.strictEqual(gh("c:62").length, 64); } }
// 5. En la MC-101, sumar un sonido no le quita nada a otro.
{ const m = M.nuevo("clasico", al); m.capas.mc.on = true; const g = M.componer(m, op()); for (const {id} of KIT.filter((x) => x.id[0] === "m")) { const x = M.componer(m, op({sonidos: KIT.filter((y) => y.id !== id)})); for (const y in x.notas) assert.deepStrictEqual(x.notas[y], g.notas[y]); assert(g.notas[id].length, id + " mudo"); } }
// 6. Las capas cambian a lo largo del patrón; lo escrito no.
{ const m = M.nuevo("clasico", al); for (const x of M.CAPAS) m.capas[x].on = true; const g = M.componer(m, op({compases: 32})), dist = (id) => new Set([...Array(8).keys()].map((b) => JSON.stringify(g.notas[id].filter((n) => n[0] >= b * 384 && n[0] < b * 384 + 384).map((n) => [n[0] - b * 384, n[1]])))).size; for (const id of ["c:64", "c:62", "m:37"]) assert(dist(id) >= 3, `${id}: ${dist(id)} vueltas distintas de 8`); assert.strictEqual(dist("c:65"), 1); }
// 7. El candado aguanta «Otra seed».
{ const m = M.nuevo("clasico", al); m.capas.ghosts.lock = true; const a = cl(m); M.otra(m, al); assert.strictEqual(m.capas.ghosts.seed, a.capas.ghosts.seed); assert.notStrictEqual(m.capas.acentos.seed, a.capas.acentos.seed); }
console.log("molde: todo bien");
