// El baterista (goa/web/baterista.js): el beat entero compuesto de una vez.  node pruebas/baterista.js
const assert = require("assert");
const B = require("../goa/web/baterista.js"), {azar} = require("../goa/web/ritmo.js");
let q = 0; const al = () => azar("baterista", q++);
const S = (txt) => txt.split(" ").map((x) => { const [id, papel] = x.split(":"); return {id, papel}; });
const CIRCUIT = "c1:bombo c2:caja c3:hat c4:capa";
const KITS = {circuit: S(CIRCUIT), defecto: S(CIRCUIT + " m37:perc m44:shaker"), dosHats: S(CIRCUIT + " m37:perc m39:perc2 m42:hat m44:shaker m46:capa"),
  entero: S(CIRCUIT + " m36:bombo m38:caja m37:perc m39:perc2 m42:hat m44:shaker m46:capa m41:tom m45:tom m48:tom m51:ride m49:crash m60:fx m62:fx"),
  raro: S("a:perc b:tom c:fx"), soloRide: S("c1:bombo m51:ride")};
const P = (g, id) => (g.notas[id] || []).map(([t]) => Math.floor(t / 6));
const opc = (estilo, kit, k = 0) => ({sonidos: KITS[kit], estilo, compases: 8, densidad: [0.3, 0.55, 0.85][k % 3], sincopa: [0.15, 0.5, 0.8][k % 3], frase: [0.2, 0.6, 0.9][k % 3], ghost: 0.5, variacion: 0.4});
const estilos = Object.keys(B.ESTILOS);
let choques = 0, medios = 0, juntos = 0, hats = 0, pares = 0, calcos = 0, flojos = 0, total2 = 0;
for (const estilo of estilos) for (const kit of Object.keys(KITS)) for (let k = 0; k < 9; k++) {
  const ritmo = ["4x4", "4x4", "4x4", "4x4", "breaks", "break", "medio_tiempo", "4x4", "4x4"][k], o = {...opc(estilo, kit, k), ritmo, compases: [8, 4, 8, 16, 8, 8, 8, 1, 2][k], seeds: B.semillas(al)};
  const g = B.componer(o), donde = `${estilo}/${kit}/${k}`, E = B.ESTILOS[estilo], engr = E.engranaje && ritmo === "4x4";
  assert.deepStrictEqual(g, B.componer(o), "no es determinista " + donde);
  for (const {id, papel} of o.sonidos) {
    const mudo = ritmo === "4x4" && ((papel === "bombo" && E.sinBombo) || (papel === "caja" && (E.sinBombo || E.entra)));
    assert(mudo || (g.notas[id] || []).length || (papel === "tom" && o.compases < 4), `${donde}: ${id} quedó mudo`);
    assert(g.papeles[id] || mudo, `${donde}: ${id} sin papel`);
    for (const [t, v, d] of g.notas[id] || []) assert(Number.isInteger(t) && t >= 0 && t < o.compases * 96 && v >= 1 && v <= 127 && d > 0, `${donde}: nota rara ${[id, t, v, d]}`);
  }
  if (ritmo === "4x4" && KITS[kit][0].papel === "bombo" && !E.sinBombo) for (let c = 0; c < o.compases; c++) assert(P(g, "c1").filter((p) => Math.floor(p / 16) === c).length >= 4, donde + ": el bombo deja de acompañar");
  if (engr || o.compases < 4) continue;
  // Se escuchan entre sí: percusiones que no se pisan y hats que se reparten la línea.
  const med = o.sonidos.filter((x) => B.REGISTRO[x.papel] === "medio").flatMap((x) => P(g, x.id)); medios += med.length; choques += med.length - new Set(med).size;
  // Ninguna voz calca a otra (los mismos pasos): sumar un sonido tiene que aportar. Un relleno corrido no cuenta.
  const vs = o.sonidos.filter((x) => B.REGISTRO[x.papel]).map((x) => new Set(P(g, x.id))).filter((x) => x.size >= o.compases && x.size < o.compases * 12);
  vs.forEach((x, i) => vs.slice(i + 1).forEach((y) => { const u = new Set([...x, ...y]).size, n = [...x].filter((q) => y.has(q)).length; pares++; if (n / u > 0.6) calcos++; }));
  if (kit === "dosHats" && o.compases === 8 && !E.entra) for (const id of ["c3", "m42"]) { total2++; if (P(g, id).filter((p) => p < 64).length < 2) flojos++; }
  if (kit === "dosHats") { const a = new Set(P(g, "c3")), b = P(g, "m42"); hats += b.length; juntos += b.filter((p) => a.has(p)).length; }
}
console.log(`percusiones en el mismo paso: ${(100 * choques / medios).toFixed(1)} % · hats doblados: ${(100 * juntos / hats).toFixed(1)} %`);
console.log(`voces que calcan a otra: ${(100 * calcos / pares).toFixed(1)} % de ${pares} pares`); assert(calcos / pares < 0.02);
console.log(`hats casi callados en 4 compases: ${flojos} de ${total2}`); assert(flojos / total2 < 0.02);
assert(choques / medios < 0.08); assert(juntos / hats < 0.05);

// Las reglas del bombo y la caja: el bombo acompaña siempre y solo se corre al final de la frase; los papeles se respetan.
for (let k = 0; k < 60; k++) {
  const o = {...opc(estilos[k % 14], "circuit", 1), compases: 16, variacion: 1, cada: 4, frase: 0, seeds: B.semillas(al)}, g = B.componer(o);
  for (let c = 0; c < 16; c++) {
    const ps = P(g, "c1").filter((p) => Math.floor(p / 16) === c).map((p) => p % 16);
    if (c % 4 !== 3) assert([0, 4, 8, 12].every((p) => ps.includes(p)), "el bombo se corrió fuera del final de la frase");
  }
  assert(B.componer({...o, swing: 1}).notas.c1.every(([t]) => t % 6 === 0), "el swing corrió el bombo");
}
{ const o = {...opc("goa", "circuit", 1), ghost: 0, frase: 0, seeds: B.semillas(al)}, ps = (x) => [...new Set(P(B.componer({...o, ...x}), "c2").map((p) => p % 16))].sort((a, b) => a - b);
  assert.deepStrictEqual(ps({}), [4, 12]); assert.deepStrictEqual(ps({ritmo: "medio_tiempo"}), [8]);
  const gh = ps({cajaGhosts: true, ghost: 1}); assert(gh.length && !gh.includes(4) && !gh.includes(12));
  assert.deepStrictEqual(P(B.componer({...o, ritmo: "break", quiebre: "amen", variacion: 0}), "c1").filter((p) => p < 16), [0, 2, 10, 11]);
  assert.strictEqual(P(B.componer({...o, energia: 1}), "c3").length, 0); }

// Rehacer una voz no mueve a las demás, y la voz cambia de verdad.
let cambio = 0, n = 0;
for (const estilo of estilos) for (const id of ["c3", "m42", "m37", "m44", "c4", "m39"]) {
  const o = {...opc(estilo, "dosHats", n), seeds: B.semillas(al)}, a = B.componer(o), b = B.componer({...o, propias: [[id, "OTRA" + n]]});
  // El abierto corta al cerrado: solo ahí puede moverse un hat al rehacer un abierto.
  for (const x of o.sonidos) if (x.id !== id && !(id === "c4" && x.papel === "hat") && b.notas[x.id].length > 2) {
    const antes = P(a, x.id).filter((p) => p < 48), ahora = P(b, x.id).filter((p) => p < 48);
    assert.deepStrictEqual(ahora, antes, `${estilo}: rehacer ${id} movió ${x.id}`);
  }
  cambio += B.distancia(a, b, o, [id]); n++;
}
console.log(`⟳ cambia la voz en ${(100 * cambio / n).toFixed(0)} %`); assert(cambio / n > 0.6);

// Lo mismo con el bombo y la caja (van dobladas: cambian juntas y nadie más se mueve).
for (const estilo of estilos) for (const papel of ["caja", "bombo"]) {
  const kit = KITS.entero, ids = kit.filter((x) => x.papel === papel).map((x) => x.id), o = {...opc(estilo, "entero", 1), variacion: 1, ghost: 1, seeds: B.semillas(al)}, a = B.componer(o);
  let alguna = 0;
  for (const {g} of B.opciones(o, 3, ids, al)) { for (const x of kit) if (x.papel !== papel) assert.deepStrictEqual(g.notas[x.id], a.notas[x.id], `${estilo}: rehacer ${papel} movió ${x.id}`); alguna += ids.some((id) => JSON.stringify(g.notas[id]) !== JSON.stringify(a.notas[id])); }
  assert(alguna || (papel === "caja" && B.ESTILOS[estilo].entra) || B.ESTILOS[estilo].sinBombo, `${estilo}: rehacer ${papel} no cambió nada`);
}

// Con candado, la voz queda igual y las demás la escuchan.
{ const o = {...opc("goa", "dosHats", 1), seeds: B.semillas(al)}, a = B.componer(o), b = B.componer({...o, seeds: B.semillas(al), fijas: {m37: a.notas.m37, c3: a.notas.c3}});
  assert.deepStrictEqual(b.notas.m37, a.notas.m37); assert.deepStrictEqual(b.notas.c3, a.notas.c3); assert.notDeepStrictEqual(b.notas.m44, a.notas.m44); }

// Prender un sonido reparte de nuevo: los que estaban tocan menos o igual en promedio.
{ let pocos = 0, muchos = 0; for (let k = 0; k < 60; k++) { const seeds = B.semillas(al), base = {...opc(estilos[k % 16], "defecto", 1), seeds};
  pocos += P(B.componer(base), "m37").length; muchos += P(B.componer({...base, sonidos: KITS.entero}), "m37").length; }
  assert(muchos < pocos, `con más sonidos cada uno toca menos (${pocos} → ${muchos})`); }

// Densidad y síncopa se oyen.
const media = (campo, f) => [0.1, 0.4, 0.7, 1].map((x) => { let s = 0; for (let k = 0; k < 60; k++) { const o = {...opc(estilos[k % 16], "dosHats", 1), [campo]: x, seeds: B.semillas(al)}; s += f(B.componer(o)); } return s / 60; });
const den = media("densidad", (g) => ["c3", "m42", "m37", "m39", "m44"].reduce((s, id) => s + g.notas[id].length, 0) / 8), sin = media("sincopa", (g) => { const p = [...P(g, "m37"), ...P(g, "m39")]; return p.filter((x) => x % 2).length / p.length; });
console.log("golpes por compás según densidad", den.map((x) => x.toFixed(1)), "síncopa", sin.map((x) => x.toFixed(2)));
assert(den.every((x, i) => !i || x > den[i - 1])); assert(sin[3] > sin[0] + 0.15);

// «Otra idea» se oye como otro ritmo en todos los estilos, y los estilos no se parecen entre sí.
const guardados = {}; let peor = [1, ""];
for (const estilo of estilos) {
  const o = opc(estilo, "defecto", 1), ev = []; let d = 0;
  for (let k = 0; k < 8; k++) { const g = B.componer({...o, seeds: B.idea(o, ev.slice(0, 3), 30, al)}); if (ev.length) d += B.distancia(g, ev[0], o) / 7; ev.unshift(g); }
  guardados[estilo] = ev; if (d < peor[0]) peor = [d, estilo];
  assert(d > 0.6, `${estilo}: otra idea cambia solo ${(100 * d).toFixed(0)} %`);
}
console.log(`otra idea: el estilo que menos cambia es ${peor[1]} con ${(100 * peor[0]).toFixed(0)} %`);
// Las 8 opciones del Estudio son distintas entre sí, también al variar una sola voz.
{ const o = {...opc("goa", "dosHats", 1), seeds: B.semillas(al)}; for (const solo of [null, ["m42"], ["c2"], ["c1"]]) { const r = B.opciones(o, 8, solo, al); assert.strictEqual(r.length, 8);
  if (solo && !["c1", "c2"].includes(solo[0])) assert(new Set(r.map((x) => JSON.stringify(P(x.g, solo[0])))).size === 8); } }
console.log("baterista: TODO OK");
