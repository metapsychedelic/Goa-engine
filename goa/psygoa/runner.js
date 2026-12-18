// Puente con el PsyGoaEngine v3.9 original (sin tocar). Lee un JSON por stdin, escribe otro por stdout.
//   node runner.js            -> {modo, seed, compases, variacion, escala, raiz, macros, vincular, referencia}
//   node runner.js --modos    -> la lista de modos con sus macros y escalas
'use strict';
const path = require('path');
const E = require(path.join(__dirname, 'PsyGoaEngine-v3.9.js'));

function leer() {
  return new Promise((ok) => { let s = ''; process.stdin.on('data', (d) => s += d); process.stdin.on('end', () => ok(s)); });
}

if (process.argv.includes('--modos')) {
  const out = Object.values(E.MODES).map((m) => ({
    id: m.id, nombre: m.shortName, categoria: m.category, descripcion: m.subDesc, polifonico: !!m.polyphonic,
    escala: m.defaultScale, escalas: m.scalePool, macros: m.macroSchema,
  }));
  process.stdout.write(JSON.stringify({ modos: out, escalas: Object.fromEntries(Object.entries(E.SCALES).map(([k, v]) => [k, v.intervals])) }));
} else {
  leer().then((txt) => {
    const o = JSON.parse(txt || '{}');
    const cfg = { mode: o.modo, masterSeed: String(o.seed), bars: o.compases || 8, variation: o.variacion || 'A',
                  linkParamsToSeed: !!o.vincular, referenceNotes: o.referencia || null };
    if (o.escala) cfg.scale = o.escala;
    if (o.raiz != null) cfg.rootNote = o.raiz;
    if (o.macros) cfg.macros = o.macros;
    // Con la seed ligada, la raíz y la escala las pone el modo (como en el original); si no, las que se piden.
    const s = E.generateSequence(cfg);
    process.stdout.write(JSON.stringify({
      etiqueta: s.patternLabel, escala: s.configSnapshot.scale, raiz: s.configSnapshot.rootNote, macros: s.configSnapshot.macros,
      polifonico: s.track.polyphonic, ticks: s.totalTicks, ppq: s.configSnapshot.ppq,
      notas: s.track.notes.map((n) => ({ p: n.pitch, t: n.startTick, d: n.durationTicks, v: n.velocity,
                                         s: !!(n.meta && n.meta.isSlide), a: !!(n.meta && n.meta.isAccent) })),
      cc: s.track.ccAutomation || [],
    }));
  });
}
