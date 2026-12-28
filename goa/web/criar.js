// Rellenar un tramo del tema desde su base (la ★, la cima del arco): cada otra parte recibe una versión según su energía.
// La coherencia es acumulativa: cada nota tiene una prioridad fija (según su lugar en el compás); con menos
// energía quedan las primeras, y al subir se suman las demás. La seed de cada parte cambia cómo se deriva, no el
// material. Lo usa solo el Taller; el Estudio lee de aquí qué partes tienen algo hecho a mano (`aMano`).
// Funciones puras sobre el arreglo; las prueba pruebas/criar.js con node.
"use strict";
(function (raiz) {
  const Partes = typeof module !== "undefined" ? require("./partes.js") : raiz.Partes;
  const NOTA_DRUM = [60, 62, 64, 65], PAPEL_DRUM = ["bombo", "caja", "hat", "capa"];
  const dado = (...k) => {
    let h = 2166136261;
    for (const c of k.join(":")) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
    h = Math.imul(h ^ (h >>> 16), 2246822507); h = Math.imul(h ^ (h >>> 13), 3266489909);
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
  };
  const esBajo = (p) => p.id === "bajo" || p.papel === "bajo";
  const orden = (n) => n.slice().sort((x, y) => x[0] - y[0] || x[1] - y[1] || x[2] - y[2] || x[3] - y[3]);
  const firma = (n) => "cr" + Math.floor(dado(JSON.stringify(orden(n))) * 1e12).toString(36);
  const vacio = (a, r) => r.clip && a.clips[r.clip] && !a.clips[r.clip].notas.length;
  const criado = (a, r) => { const c = r.clip && a.clips[r.clip]; return !!c && c.origen === "cria" && c.seed === firma(c.notas); };

  // Lo que toca la pista en la parte madre, como un clip: {compases, notas, clip, transponer} o null.
  function material(a, p, S, E, soloMano) {
    const rs = a.regiones.filter((r) => r.pista === p.id && r.clip && !r.inactiva && a.clips[r.clip] && a.clips[r.clip].notas.length && !(soloMano && criado(a, r)) && r.desde < E && r.desde + r.pasos > S)
      .sort((x, y) => x.desde - y.desde);
    if (!rs.length) return null;
    const largo = a.clips[rs[0].clip].compases;
    const compases = rs.length === 1 && rs[0].desde <= S && rs[0].desde + rs[0].pasos >= E ? Math.min(largo, (E - S) / 16) : (E - S) / 16;
    const notas = [];
    for (const r of rs) {
      const c = a.clips[r.clip], L = c.compases * 96;
      const x = Math.max(S, r.desde), y = Math.min(S + compases * 16, E, r.desde + r.pasos);
      for (let t = x * 6; t < y * 6; t++) {
        const u = ((t - r.desde * 6 + (r.recorte || 0) * 6) % L + L) % L;
        for (const n of c.notas) if (n[0] === u) notas.push([t - S * 6, n[1], n[2], Math.min(n[3], y * 6 - t)]);
      }
    }
    return notas.length ? {compases, notas: orden(notas), clip: a.clips[rs[0].clip], transponer: rs[0].transponer || 0} : null;
  }

  // ¿La parte tiene notas escritas a mano (no criadas)? Los pads no cuentan: tocan en vivo.
  function aMano(a, i) {
    const S = Partes.inicio(a, i) * 16, E = S + a.partes[i].compases * 16;
    return a.pistas.some((p) => p.id !== "pads" && p.tipo !== "looper" && material(a, p, S, E, true));
  }

  // Prioridad de una nota: 0 = núcleo (el uno), después los tiempos, después el resto. Se repite por compás.
  // `giro`: qué tiempo acompaña al uno (en las calmas casi no quedan más notas: así cada voz y cada versión es distinta).
  function prioridad(n, raizNota, seed, seedParte, giro) {
    const pos = n[0] % 96, segundo = giro ? 24 * (1 + Math.floor(3 * dado(giro, Math.floor(n[0] / 96) % 2))) : 48;
    let p = pos === 0 ? 0 : pos === segundo ? 0.15 : pos % 24 === 0 ? 0.3 : 0.4 + 0.6 * (0.7 * dado("n", seed, pos) + 0.3 * dado("p", seedParte, pos));
    const otroTiempo = giro && pos % 24 === 0 && pos !== segundo;      // con `giro`, manda el tiempo elegido
    if (pos && !otroTiempo && (n[1] % 12 === raizNota || n[2] >= 110)) p -= 0.1;
    return p;
  }

  function papelDe(p, nota) {
    if (p.tipo === "kit") return ((p.filas || []).find((f) => f.nota === nota) || {}).papel || "capa";
    const k = NOTA_DRUM.indexOf(nota);
    return k < 0 ? "capa" : (p.papeles || PAPEL_DRUM)[k];
  }

  function derivar(p, m, nivel, ctx) {
    const {seed, sp, op, variante, sinFinal, lead, giro} = ctx;
    if (p.tipo === "kit" || p.tipo === "bateria") {
      return m.notas.filter((n) => {
        const papel = papelDe(p, n[1]);
        if (papel === "bombo") return true;                       // el beat siempre acompaña
        if (papel === "caja") return nivel >= 0.6;
        if (papel === "hat") return prioridad(n, -1, seed, sp) <= nivel;
        return nivel >= 0.75;
      }).map((n) => [n[0], n[1], papelDe(p, n[1]) === "bombo" ? n[2] : Math.max(1, Math.round(n[2] * (0.6 + 0.4 * nivel))), n[3]]);
    }
    const veces = {};
    for (const n of m.notas) veces[n[1] % 12] = (veces[n[1] % 12] || 0) + 1;
    const raizNota = +Object.keys(veces).sort((x, y) => veces[y] - veces[x])[0];
    const tope = Math.max(...m.notas.map((n) => n[1]));
    const umbral = esBajo(p) ? Math.max(0.55, nivel) : nivel;
    let res = m.notas.filter((n) => nivel >= 0.97 || prioridad(n, raizNota, seed, sp, esBajo(p) ? "" : giro) <= umbral).map((n) => n.slice());
    if (!res.length) res = [m.notas[0].slice()];
    if (!esBajo(p)) {
      for (const n of res) {
        const compas = Math.floor(n[0] / 96);
        if (op.octava && n[1] > tope - 12) n[1] -= 12;          // la octava alta se guarda para el clímax
        else if (!op.octava && nivel >= 0.6 && nivel < 0.97 && dado("oct", sp, n[0] % 96) < 0.1 && n[1] <= 115) n[1] += 12;
        if (variante) {                                          // segundo clímax: muta hacia arriba
          if (compas % 2) n[0] = compas * 96 + (n[0] % 96 + 48) % 96;
          if (n[0] % 24 && dado("sube", sp, n[0] % 96) < 0.2 && n[1] <= 115) n[1] += 12;
        }
      }
      res = orden(res);
      if (nivel < 0.55) {                                        // en las calmas, pocas notas y más largas
        const cap = nivel < 0.35 ? 96 : 48, total = m.compases * 96;
        res.forEach((n, i) => { const sig = res.slice(i + 1).find((x) => x[0] > n[0]); n[3] = Math.max(n[3], Math.min(cap, (sig ? sig[0] : total) - n[0] - 1)); });
      }
      if (sinFinal && lead) { const corte = m.compases * 96 - 24; res = res.filter((n) => n[0] < corte || res.length < 2).map((n) => [n[0], n[1], n[2], Math.max(1, Math.min(n[3], corte - n[0]))]); }
    }
    return orden(res);
  }

  const giroDe = (k, sp, cr) => (k > 0 || cr.seed || !sp.startsWith("1:") ? `${sp}:${k}` : "");
  // Notas nuevas de un instrumento, con la misma receta con que se rellenó su parte (así no vuelve a sonar completo).
  const version = (p, notas, compases, r) => (notas.length ? derivar(p, {notas, compases}, r.nivel, {seed: r.seed, sp: r.sp, giro: r.giro, op: {}}) : []);

  // Rellena `partes` (índices) desde la parte `im`: cada pista recibe una versión según la energía de la parte.
  // `op` = {seed, reservar: [pistas que solo suenan en la ★], octava, sin_final, recetas: {} donde queda con qué se hizo
  // cada pista de cada parte (para rehacerla con `version`)}. Solo crea clips «cr<parte>_<pista>» donde no hay nada.
  function criar(a, im, op, partes) {
    const inicio = (i) => Partes.inicio(a, i) * 16, energia = (i) => a.partes[i].energia ?? 0.5;
    const S0 = inicio(im), E0 = S0 + a.partes[im].compases * 16;
    const mats = new Map(a.pistas.filter((p) => p.id !== "pads" && ["notas", "kit", "bateria"].includes(p.tipo)).map((p) => [p, material(a, p, S0, E0)]).filter(([, m]) => m));
    if (!mats.size) return {error: "La base no tiene notas: compónla primero"};
    const voces = [...mats.keys()].filter((p) => p.tipo === "notas" && !esBajo(p)).map((p) => p.id);
    const reservadas = (op.reservar || []).filter((x) => x !== voces[0]);      // la primera secuencia (el lead) siempre suena
    let hechas = 0;
    for (const i of partes) {
      if (i === im) continue;
      const parte = a.partes[i], cr = parte.cria = parte.cria || {}, sp = `${op.seed}:${i}:${cr.seed || 0}`, S = inicio(i), E = S + parte.compases * 16;
      const nivel = Math.max(0.1, Math.min(1, energia(i) / Math.max(0.1, energia(im))));
      for (const [p, m] of mats) {
        const k = voces.indexOf(p.id), suyo = k > 0 && nivel < 0.97 ? nivel * 0.85 : nivel, giro = giroDe(k, sp, cr);
        if (op.recetas) (op.recetas[i] = op.recetas[i] || {})[p.id] = {nivel: suyo, seed: op.seed, sp, giro};
        if (nivel < (p.tipo !== "notas" ? 0.32 : esBajo(p) ? 0.42 : 0) || (reservadas.includes(p.id) && nivel < 0.97)) continue;
        if (a.regiones.some((r) => r.pista === p.id && r.desde < E && r.desde + r.pasos > S && !vacio(a, r))) continue;
        const notas = derivar(p, m, suyo, {seed: op.seed, sp, op, variante: i > im && nivel >= 0.97 && energia(i) >= 0.8, sinFinal: op.sin_final && i < im, lead: k === 0, giro});
        if (!notas.length) continue;
        const cid = `cr${i}_${p.id}`;
        a.clips[cid] = {nombre: `${parte.nombre} · ${p.nombre}`.slice(0, 48), origen: "cria", motor: m.clip.motor, familia: m.clip.familia || "",
          contexto: m.clip.contexto, mods: m.clip.mods, parte: "", compases: m.compases, notas, seed: firma(notas)};
        a.regiones.push({id: ("cr_" + cid).slice(0, 24), pista: p.id, clip: cid, desde: S, pasos: E - S, recorte: 0, transponer: m.transponer, sigue: true, silencios: [], calla_fin: 0});
        hechas++;
      }
    }
    return {hechas};
  }
  // «Intruso»: en hasta dos partes anteriores a la base, una voz guardada asoma en el último compás.
  const intrusas = (partes, im, seed) => partes.filter((i) => i > 0 && i < im).sort((x, y) => dado("intruso", seed, x) - dado("intruso", seed, y)).slice(0, 2);

  // Los tramos del tema: uno por ★ (su base), que llega hasta la parte de menos energía antes de la ★ siguiente.
  function tramos(a) {
    const cimas = a.partes.map((p, i) => i).filter((i) => a.partes[i].punto);
    const energia = (i) => a.partes[i].energia ?? 0.5;
    const res = cimas.map((base, n) => ({n: n + 1, base, partes: []}));
    const valles = cimas.slice(0, -1).map((j, n) => {
      let v = j;
      for (let i = j + 1; i < cimas[n + 1]; i++) if (v === j || energia(i) <= energia(v)) v = i;
      return v;
    });
    if (res.length) a.partes.forEach((p, i) => res[cimas.includes(i) ? cimas.indexOf(i) : valles.filter((v) => i > v).length].partes.push(i));
    return res;
  }

  const api = {criar, version, intrusas, material, aMano, firma, tramos};
  if (typeof module !== "undefined") module.exports = api; else raiz.Criar = api;
})(typeof window !== "undefined" ? window : globalThis);
