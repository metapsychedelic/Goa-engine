// Conectores de escena (goa/web/conector.js): el puente entre dos escenas se arma con lo que suena en ellas.
//   node pruebas/conector.js
"use strict";
const assert = require("assert");
const C = require("../goa/web/conector.js");
const P = require("../goa/web/partes.js");

const mk = (L, f) => { const r = []; for (let b = 0; b < L; b++) for (let p = 0; p < 16; p++) { const x = f(p, b); if (x) r.push([b * 96 + p * 6, ...x]); } return r; };
const beat = (L, conCapa) => [...mk(L, (p) => (p % 4 === 0 ? [60, 110, 3] : null)), ...mk(L, (p) => (p % 8 === 4 ? [62, 100, 3] : null)),
  ...mk(L, (p) => (p % 4 === 2 ? [conCapa ? 65 : 64, 90, 3] : null))];
const A = {largo: 8, c: beat(8, false), m: mk(8, (p) => (p % 2 ? [42, 60, 2] : null)),
  inst: [{pista: "bajo", notas: mk(8, (p) => (p % 4 ? [41, 100, 5] : null))}, {pista: "pads", notas: mk(8, (p) => (p === 0 ? [53, 80, 95] : null))},
    {pista: "sec0", notas: mk(8, (p) => (p % 3 === 0 ? [65 + (p % 5), 100, 4] : null))}]};
const B = {largo: 8, c: beat(8, true), m: mk(8, (p) => (p % 4 === 3 ? [46, 60, 2] : null)),
  inst: [{pista: "bajo", notas: A.inst[0].notas}, {pista: "sec1", notas: mk(8, (p) => (p % 2 === 0 ? [70 + (p % 4), 110, 3] : null))},
    {pista: "pads", notas: mk(8, (p) => (p === 0 ? [56, 80, 95] : null))}]};
const porCompas = (ns, L) => Array.from({length: L}, (_, b) => ns.filter((x) => Math.floor(x[0] / 96) === b).length);
const todas = (r) => [...r.c, ...r.m, ...Object.values(r.inst).flat()];
const Ac = JSON.stringify(A), Bc = JSON.stringify(B);

// Break + drop
{
  const r = C.construir(A, B, {tipo: "drop", largo: 16, break: 8, corte: 4, seed: 3});
  assert.deepStrictEqual(porCompas(r.c.filter((x) => x[1] === 60), 16), Array(16).fill(0), "en el break y el build no hay bombo");
  assert(!r.inst.bajo, "el bajo calla hasta el drop");
  const caja = porCompas(r.c.filter((x) => x[1] === 62), 16);
  assert(caja.slice(0, 8).every((n) => n === 0) && caja[8] > 0 && caja[15] > caja[8], `el redoble se acelera en el build ${caja}`);
  const vel = r.c.filter((x) => x[1] === 62).map((x) => x[2]);
  assert(vel[vel.length - 1] > vel[0], "el redoble crece");
  assert(r.inst.pads && porCompas(r.inst.pads, 16).every((n) => n > 0), "el pad sostiene todo el puente");
  const sec0 = porCompas(r.inst.sec0 || [], 16), sec1 = porCompas(r.inst.sec1, 16);
  assert(sec0.slice(2).every((n) => n === 0), "las secuencias de A se despiden en 2 compases");
  assert(sec1.slice(2, 8).some((n) => n > 0) && sec1[7] > 0 && sec1[14] > Math.max(...sec1.slice(2, 8)), "el lead de B se anuncia en el break (con respiros) e insiste más en el build");
  assert(r.filtro.sec1 && r.filtro.sec1[r.filtro.sec1.length - 1][1] === "abierto", "el filtro del lead abre hasta arriba en el build");
  assert.strictEqual(r.filtro.sec1[0][1], "cerrado", "B (en otro sinte que A) entra ya filtrado");
  const mf = C.construir(A, B, {tipo: "drop", largo: 16, break: 8, corte: 4, seed: 3, destinos: {sec0: "MF:1", sec1: "MF:1"}}).filtro.sec1;
  assert(mf[0][1] === "antes" && mf[1][1] === "antes" && mf[1][0] === 2 * 96 - 1 && mf[2][1] === "cerrado",
    "si A suena en el mismo sinte, el filtro no se toca mientras A se despide (cierra recién cuando entra B)");
  assert(todas(r).every((x) => x[0] + x[3] <= 16 * 96 - 24), "el último tiempo queda en silencio (y nada se pasa del puente)");
  assert.deepStrictEqual(C.construir(A, B, {tipo: "drop", largo: 16, break: 8, corte: 4, seed: 3}), r, "misma seed, mismo conector");
  assert.notDeepStrictEqual(C.construir(A, B, {tipo: "drop", largo: 16, break: 8, corte: 4, seed: 4}).inst, r.inst, "otra seed, otra versión");
  const b2 = C.construir(A, B, {tipo: "drop", largo: 12, break: 4, corte: 8, bomboBuild: true, seed: 3});
  assert(porCompas(b2.c.filter((x) => x[1] === 60), 12).slice(4).every((n, k, xs) => n > 0 || k === xs.length - 1) && b2.tramos.break[1] === 4, "largos libres y bombo en negras en el build");
}
// Puente suave
{
  const r = C.construir(A, B, {tipo: "suave", largo: 8, corte: 0, seed: 5});
  assert(porCompas(r.c.filter((x) => x[1] === 60), 8).every((n) => n === 4), "el bombo no se corta en el puente suave");
  const sec0 = porCompas(r.inst.sec0, 8), sec1 = porCompas(r.inst.sec1, 8);
  assert(sec0[0] > 0 && sec0[7] === 0 && sec1[0] === 0 && sec1[7] > 0, `A sale y B entra (${sec0} / ${sec1})`);
  assert(porCompas(r.inst.pads, 8).every((n) => n === 1), "una voz que está en A y en B cambia en un solo punto (no se duplica ni deja hueco)");
  assert(porCompas(r.c.filter((x) => x[1] === 64), 8)[0] > 0 && porCompas(r.c.filter((x) => x[1] === 65), 8)[7] > 0, "el hat de A da paso a la capa de B");
  assert(r.filtro.sec1 && r.filtro.sec1[0][1] === "cerrado" && r.filtro.sec1[1][1] === "despues", "lo que entra de B viene filtrado y abre hasta su valor de B");
  assert(!C.construir(A, B, {tipo: "suave", largo: 8, corte: 0, seed: 5, destinos: {sec0: "MF:1", sec1: "MF:1"}}).filtro.sec1, "si A tocaba ese sinte, no se filtra (no se le apaga a A)");
}
// Corte con fill
{
  const r = C.construir(A, B, {tipo: "corte", largo: 2, corte: 4, seed: 1});
  const ult = r.c.filter((x) => x[1] === 62 && x[0] >= 96 + 24);
  assert(ult.length >= 5 && ult[ult.length - 1][2] > ult[0][2], "fill de caja en el último compás, en crescendo");
  assert(r.inst.sec0.every((x) => x[0] < 96 + 48), "la melodía calla antes del fill y del silencio");
  assert(todas(r).every((x) => x[0] + x[3] <= 2 * 96 - 24), "y un silencio antes de B");
}
// Un sinte no toca dos líneas a la vez: notas cortadas en su tramo, A cede a B en un punto, una voz por sinte
{
  const larga = (L, n) => mk(L, (p) => (p % 4 === 0 ? [n + (p % 3), 100, 30] : null));   // notas largas que se pisan
  const A2 = Object.assign({}, A, {inst: [{pista: "sec0", notas: larga(8, 62)}, {pista: "pads", notas: A.inst[1].notas}]});
  const B2 = Object.assign({}, B, {inst: [{pista: "sec0", notas: larga(8, 70)}, {pista: "sec1", notas: B.inst[1].notas}]});
  const sinPisarse = (ns) => ns.slice().sort((x, y) => x[0] - y[0]).every((x, i, o) => i === 0 || (o[i - 1][0] < x[0] && o[i - 1][0] + o[i - 1][3] <= x[0]));
  for (const tipo of ["drop", "suave", "corte"]) for (let seed = 1; seed < 6; seed++) {
    const r = C.construir(A2, B2, {tipo, largo: 8, seed, destinos: {sec0: "MF:1", sec1: "MF:1", pads: "FM:2"}});
    const mf = [...(r.inst.sec0 || []), ...(r.inst.sec1 || [])];
    assert(sinPisarse(mf), `${tipo}/${seed}: dos pistas al mismo sinte no se pisan`);
    assert([...Object.values(r.inst).flat(), ...r.c, ...r.m].every((x) => x.length === 4), "las notas salen sin la marca de origen (también el beat)");
  }
  const s = C.construir(A2, B2, {tipo: "suave", largo: 8, seed: 2});
  assert(sinPisarse(s.inst.sec0), "en la misma pista, A cede a B sin superponerse");
}
// Carriles por voz: cada secuencia elige qué hace en el break y en el rise
{
  const base = {tipo: "drop", largo: 8, break: 4, corte: 4, seed: 2};
  const con = (voces, extra) => C.construir(A, B, Object.assign({}, base, {voces}, extra || {}));
  const enTramo = (ns, a, b) => (ns || []).filter((x) => x[0] >= a * 96 && x[0] < b * 96);
  // sec1 (de B) igual en el rise: sus mismas notas; sec0 (de A) igual en el break: las suyas.
  const ig = con({sec1: {rise: "igual"}, sec0: {break: "igual"}});
  const notasB = new Set(B.inst[1].notas.map((x) => x[1])), notasA = new Set(A.inst[2].notas.map((x) => x[1]));
  assert(enTramo(ig.inst.sec1, 4, 8).length > 8 && enTramo(ig.inst.sec1, 4, 8).every((x) => notasB.has(x[1])), "una voz «igual» en el rise no cambia sus notas");
  assert(enTramo(ig.inst.sec0, 0, 4).length > 8 && enTramo(ig.inst.sec0, 0, 4).every((x) => notasA.has(x[1])), "otra voz «igual» en el break tampoco");
  const ins = enTramo(con({sec1: {rise: "insiste"}}).inst.sec1, 4, 8);
  assert(new Set(ins.map((x) => x[1])).size === 1 && porCompas(ins, 8)[7] > porCompas(ins, 8)[4], "insiste: una sola nota, cada vez más seguida");
  const sube = enTramo(con({sec1: {rise: "sube"}}).inst.sec1, 4, 8), media = (ns) => ns.reduce((a, x) => a + x[1], 0) / ns.length;
  assert(media(enTramo(sube, 7, 8)) > media(enTramo(sube, 4, 5)) + 5, "sube: la figura va subiendo de altura");
  const arp = enTramo(con({sec1: {rise: "arpegio"}}).inst.sec1, 4, 8), acorde = new Set(B.inst[2].notas.filter((x) => x[0] < 96).map((x) => x[1] % 12));
  assert(arp.length >= 60 && arp.every((x) => acorde.has(x[1] % 12)), "arpegio: solo notas del acorde con que llega B");
  const stu = enTramo(con({sec1: {rise: "stutter"}}).inst.sec1, 4, 8);
  assert(stu.length > 0, "stutter suena");
  const med = enTramo(con({sec0: {break: "medio"}}).inst.sec0, 0, 4);
  assert(med.length && med.length < enTramo(ig.inst.sec0, 0, 4).length, "a medio tiempo: la figura a la mitad de velocidad");
  assert(!con({sec1: {break: "calla", rise: "calla"}}).inst.sec1, "calla");
  // El beat tiene su carril
  const bm = con({}, {beat: {break: "medio", rise: "bombo"}});
  assert(porCompas(bm.c.filter((x) => x[1] === 60), 8).slice(0, 4).every((n) => n === 1), "beat a medio tiempo: un bombo por compás");
  const bombos = porCompas(bm.c.filter((x) => x[1] === 60), 8);
  assert(bombos[7] > bombos[4], "el bombo se acelera en el rise");
}
// Half-time y barrido de filtro
{
  const h = C.construir(A, B, {tipo: "halftime", largo: 8, break: 6, corte: 4, seed: 1});
  assert(porCompas(h.c.filter((x) => x[1] === 62), 8).slice(0, 6).every((n) => n === 1), "half-time: caja solo en el 3");
  assert(h.c.filter((x) => x[1] === 62 && x[0] >= 6 * 96).length > 4, "y redoble en el rise");
  const b = C.construir(A, B, {tipo: "barrido", largo: 8, break: 4, corte: 0, seed: 1});
  assert(porCompas(b.inst.sec0, 8).every((n) => n > 0), "barrido: A sigue hasta el final");
  assert(b.c.some((x) => x[1] === 65 && x[0] >= 4 * 96) && !b.c.some((x) => x[1] === 65 && x[0] < 4 * 96), "y el beat de B entra en la segunda parte");
  assert.deepStrictEqual(b.filtro.sec0.map((x) => x[1]), ["antes", "hondo"], "A se va cerrando");
}
// Puente suave: tú eliges cuándo sale cada voz de A y cuándo entra cada una de B
{
  const s = C.construir(A, B, {tipo: "suave", largo: 8, corte: 0, seed: 1, voces: {sec0: {sale: 3}, sec1: {entra: 5}}});
  const a = porCompas(s.inst.sec0, 8), b = porCompas(s.inst.sec1, 8);
  assert(a[2] > 0 && a[3] === 0 && b[4] === 0 && b[5] > 0, `sale en el 3 y entra en el 5 (${a} / ${b})`);
}
// Corte con fill: toms, stutter y gate
{
  const AM = Object.assign({}, A, {m: [...A.m, [0, 36, 100, 3]]});
  const t = C.construir(AM, B, {tipo: "corte", largo: 2, corte: 4, seed: 1, fill: "toms", largoFill: 8});
  assert(t.m.filter((x) => [48, 45, 41].includes(x[1])).length >= 5, "fill de toms en la MC-101");
  const st = C.construir(A, B, {tipo: "corte", largo: 2, corte: 4, seed: 1, fill: "stutter", voces: {sec0: {fill: "stutter"}}});
  const ult = st.inst.sec0.filter((x) => x[0] >= 192 - 24 - 48);
  assert(ult.length >= 8 && new Set(ult.map((x) => x[1])).size === 1, "la secuencia remata en ráfaga");
  const g = C.construir(A, B, {tipo: "corte", largo: 2, corte: 4, seed: 1, voces: {sec0: {fill: "gate"}}}).inst.sec0.filter((x) => x[0] >= 96);
  assert(g[g.length - 1][3] < g[0][3] || g[0][3] === 1, "gate: las notas se van acortando");
}
// La vuelta: crash en el 1, y lo que suena en el silencio
{
  const v = (vuelta, corte) => C.construir(A, B, {tipo: "drop", largo: 8, break: 4, corte: corte ?? 16, seed: 3, vuelta});
  assert.deepStrictEqual(v({crash: "m"}).vuelta.m, [[0, 49, 127, 24]], "crash de la MC-101 en el 1 de B");
  const enSilencio = (r) => Object.values(r.inst).flat().filter((x) => x[0] >= 7 * 96);
  assert.strictEqual(enSilencio(v({})).length, 0, "sin cola, el silencio es silencio");
  const eco = v({cola: "eco", voz: "sec1", eco: 18});
  assert(enSilencio(eco).length >= 2 && enSilencio(eco).every((x, i, xs) => i === 0 || x[2] < xs[i - 1][2]), "el eco suena en el silencio y se apaga");
  for (let seed = 1; seed < 8; seed++) {
    const rem = C.construir(A, B, {tipo: "drop", largo: 8, break: 4, corte: 16, seed, vuelta: {cola: "remate", voz: "sec1"}});
    const fr = rem.inst.sec1.filter((x) => x[0] >= 7 * 96);
    assert(fr.length >= 2 && fr.every((x) => x[0] + x[3] < 8 * 96), `remate del lead en el silencio, antes del 1 (seed ${seed})`);
    assert.strictEqual(fr[fr.length - 1][1], 70, "y termina en la nota central del lead");
  }
  const rv = v({cola: "reversa", de: "m", nota: 62}, 8);
  assert(rv.m.some((x) => x[1] === 62 && x[0] === 8 * 96 - 48 && x[0] + x[3] === 8 * 96), "el sample en reversa culmina en el 1");
}
// El filtro dibujado con el pincel
{
  const curva = C.forma("abre", 4, 100, 127, 40);
  const r = C.construir(A, B, {tipo: "drop", largo: 4, break: 2, seed: 1, voces: {sec1: {curva}}});
  assert(r.filtro.sec1.every((x) => typeof x[1] === "number") && r.filtro.sec1[0][1] === 40 && r.filtro.sec1[r.filtro.sec1.length - 1][1] === 127, "la curva dibujada manda");
  assert.deepStrictEqual(C.deCurva([50, 50, 50, 60, null, 70], 1), [[0, 50], [12, 50], [18, 60], [30, 70]], "puntos sin repetir los iguales");
}
// Fills del Estudio: remate del rise y fill del corte (llegan hechos en op.fillNotas)
{
  const fe = {d: "c", pasos: 16, notas: [[0, 60, 100, 3], [24, 62, 110, 3], [84, 62, 127, 3]]};
  const r = C.construir(A, B, {tipo: "drop", largo: 8, break: 4, corte: 4, seed: 1, remate: "e:baterista", fillNotas: fe});
  const ini = 8 * 96 - 24 - 96;
  assert.deepStrictEqual(r.c.filter((x) => x[0] >= ini).map((x) => x[0] - ini), [0, 24, 84], "el remate reemplaza el final del rise y termina antes del silencio");
  assert(r.c.some((x) => x[1] === 62 && x[0] < ini && x[0] >= 4 * 96), "antes del remate sigue el redoble");
  const c = C.construir(A, B, {tipo: "corte", largo: 2, corte: 4, seed: 1, fill: "e:caja", fillNotas: fe});
  assert.deepStrictEqual(c.c.filter((x) => x[0] >= 192 - 24 - 96).map((x) => x[1]), [60, 62, 62], "en el corte, el fill del Estudio");
  const propio = C.construir(A, B, {tipo: "corte", largo: 2, corte: 4, seed: 1, fill: "caja"});
  assert(propio.c.filter((x) => x[1] === 62 && x[0] >= 192 - 24 - 48).length >= 5, "el fill de caja propio sigue siendo otro");
  assert(!C.construir(A, B, {tipo: "drop", largo: 8, break: 4, seed: 1, fillNotas: fe}).tramos.remate, "sin remate elegido, no se usa");
}
// Lo de A sigue donde A quedó, y lo de B llega a su compás 1
{
  const marca = {largo: 4, c: [], m: [], inst: [{pista: "sec0", notas: [0, 1, 2, 3].map((b) => [b * 96, 60 + b, 100, 3])}]};
  const r = C.construir(marca, B, {tipo: "corte", largo: 2, corte: 0, seed: 1});
  assert.deepStrictEqual(r.inst.sec0.map((x) => x[1]), [60, 61], "A continúa su ciclo (después de sus 4 compases viene su compás 1)");
  const llega = C.construir(A, marca, {tipo: "suave", largo: 4, corte: 0, seed: 1}).inst.sec0.filter((x) => x[1] >= 60 && x[1] <= 63);
  assert(llega.length && llega.every((x) => x[1] - 60 === Math.floor(x[0] / 96) % 4), "B entra en el compás que lo deja justo en su compás 1");
}
assert.strictEqual(JSON.stringify(A), Ac, "A no se toca");
assert.strictEqual(JSON.stringify(B), Bc, "B no se toca");

// Quitar una parte deja el tema como antes de insertarla (lo que suena, en los mismos pasos)
{
  const mkA = () => ({tema: {tonica: "F", escala: "frigio"}, partes: [{nombre: "A", compases: 8}, {nombre: "B", compases: 8}],
    regiones: [{id: "r1", pista: "p", clip: "k", desde: 0, pasos: 128}, {id: "r3", pista: "p", clip: "k", desde: 128, pasos: 128}, {id: "r4", pista: "q", clip: "k", desde: 100, pasos: 150}],
    clips: {k: {compases: 8, notas: []}}, armonia: [{desde: 0, compases: 16, modo: "viaje"}], transiciones: [{desde: 120, hasta: 128}],
    pistas: [{id: "p", patches: [[130, 2]], auto: {74: [[900, 50]]}}, {id: "q"}], loop: {desde: 4, hasta: 12}});
  const cubre = (a) => { const m = {}; for (const r of a.regiones) for (let x = r.desde; x < r.desde + r.pasos; x++) m[`${r.pista}:${x}`] = ((r.recorte || 0) + x - r.desde) % 128; return m; };
  const a = mkA(), b = mkA();
  P.insertarDespues(b, 0, {nombre: "X", compases: 6, tipo: "conector"});
  assert.strictEqual(P.total(b), 22);
  P.quitarParte(b, 1);
  assert.deepStrictEqual(cubre(b), cubre(a), "las regiones suenan igual que antes");
  assert.deepStrictEqual(b.partes.map((p) => p.nombre), ["A", "B"]);
  assert.deepStrictEqual([b.pistas[0].patches, b.pistas[0].auto, b.transiciones, b.loop], [a.pistas[0].patches, a.pistas[0].auto, a.transiciones, a.loop], "patches, automatización, transiciones y loop vuelven a su lugar");
  assert.strictEqual(P.total(b), 16);
}
// La armonía y los conectores: no se copia, se estira (un viaje sigue de corrido a través de la transición)
{
  const viaje = {tonica: "F", escala: "frigio", modo: "viaje", viaje: "0 2 3 4", cada: 2, progresion: "i_bII", tono: 0};
  const tema = () => ({tema: {tonica: "F", escala: "frigio"}, partes: [{nombre: "A", compases: 8}, {nombre: "B", compases: 8}], regiones: [], clips: {},
    armonia: [Object.assign({desde: 0, compases: 16}, viaje)], transiciones: [], pistas: []});
  const a = tema();
  P.insertarConector(a, 0, {nombre: "A ⇢ B", compases: 4, tipo: "conector"});
  assert.deepStrictEqual(a.armonia.map((b) => [b.desde, b.compases, b.modo]), [[0, 20, "viaje"]], "un viaje que cruzaba A y B sigue siendo uno solo, más largo");
  const b = tema(); b.armonia = [Object.assign({desde: 0, compases: 8}, viaje), Object.assign({}, viaje, {desde: 8, compases: 8, tonica: "A"})];
  P.insertarConector(b, 0, {nombre: "A ⇢ B", compases: 4, tipo: "conector"});
  assert.deepStrictEqual(b.armonia.map((x) => [x.desde, x.compases, x.tonica]), [[0, 12, "F"], [12, 8, "A"]], "con armonías distintas, la de A cubre el conector y B queda igual");
  P.quitarParte(b, 1);
  assert.deepStrictEqual(b.armonia.map((x) => [x.desde, x.compases, x.tonica]), [[0, 8, "F"], [8, 8, "A"]], "al quitar el conector, todo vuelve");
  // Lo que dejaba la versión anterior (A, la copia y el resto de B): se junta en uno
  const c = tema(); c.armonia = [Object.assign({desde: 0, compases: 8}, viaje), Object.assign({desde: 8, compases: 4}, viaje), Object.assign({desde: 12, compases: 8}, viaje)];
  assert.strictEqual(P.juntarIguales(c), 2);
  assert.deepStrictEqual(c.armonia.map((x) => [x.desde, x.compases]), [[0, 20]], "los trozos iguales seguidos pasan a ser uno");
  const d = tema(); d.armonia = [Object.assign({desde: 0, compases: 8}, viaje), Object.assign({}, viaje, {desde: 8, compases: 8, tonica: "A"})];
  assert(P.quitarBloque(d, 1) && d.armonia.length === 1 && d.armonia[0].compases === 16, "quitar un bloque: lo cubre el anterior");
  const e = tema(); e.armonia = [Object.assign({desde: 0, compases: 8}, viaje), Object.assign({}, viaje, {desde: 8, compases: 8, tonica: "A"})];
  assert(P.quitarBloque(e, 0) && e.armonia[0].desde === 0 && e.armonia[0].compases === 16 && e.armonia[0].tonica === "A", "el primero: lo cubre el siguiente");
  assert(!P.quitarBloque(e, 0), "el único bloque no se quita");
}
console.log("conectores: TODO OK");
