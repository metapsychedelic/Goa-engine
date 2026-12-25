// Criar el tema desde las escenas madre (las ★, la cima de cada arco): cada otra parte recibe una versión según su energía.
// La coherencia es acumulativa: cada nota tiene una prioridad fija (según su lugar en el compás); con menos
// energía quedan las primeras, y al subir se suman las demás. La seed de cada parte cambia cómo se deriva
// (capas, parte de los rellenos, alguna octava), no el material. Lo que se editó a mano no se pisa.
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
    if (pos && (n[1] % 12 === raizNota || n[2] >= 110)) p -= 0.1;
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

  const giroDe = (k, sp, cr) => (k > 0 || cr.seed ? `${sp}:${k}` : "");
  // Notas nuevas de un instrumento, con la misma receta con que se rellenó su parte (así no vuelve a sonar completo).
  const version = (p, notas, compases, r) => (notas.length ? derivar(p, {notas, compases}, r.nivel, {seed: r.seed, sp: r.sp, giro: r.giro, op: {}}) : []);

  // `op` = {seed, reservar: [pistas], octava, sin_final, vaciar, intruso, recetas: {} donde queda con qué se hizo
  // cada pista de cada parte (para rehacerla con `version`)}. `solo` = índice de una sola parte.
  function criar(a, im, op, solo) {
    const i1 = a.partes.findIndex((p) => p.punto === 1);
    if (!op.tramo && i1 >= 0 && a.partes[im].punto) im = i1;                 // desde cualquier ★, la principal es la ★1
    const inicio = (i) => Partes.inicio(a, i) * 16;
    const S0 = inicio(im), E0 = S0 + a.partes[im].compases * 16;
    const pistas = a.pistas.filter((p) => p.id !== "pads" && ["notas", "kit", "bateria"].includes(p.tipo));
    const mats = new Map(pistas.map((p) => [p.id, material(a, p, S0, E0)]));
    const conMaterial = pistas.filter((p) => mats.get(p.id));
    if (!conMaterial.length) return {error: "La parte madre no tiene notas: llénala primero"};
    const voces = conMaterial.filter((p) => p.tipo === "notas" && !esBajo(p)).map((p) => p.id);
    const reservadas = (op.reservar || []).filter((x) => x !== voces[0]);
    // Las otras ★ escritas a mano también son madres; lo que les falte sale de la principal.
    const energia = (i) => a.partes[i].energia ?? 0.5;
    const otras = op.tramo ? [] : a.partes.map((p, i) => i).filter((i) => i !== im && a.partes[i].punto && aMano(a, i));
    const suyos = new Map(otras.map((j) => [j, new Map(pistas.map((p) => [p.id, material(a, p, inicio(j), inicio(j) + a.partes[j].compases * 16, true)]))]));
    // Por arcos: cada ★ es la cima de uno, y el arco termina en la parte de menos energía antes de la ★ siguiente.
    const cimas = op.tramo ? [im] : a.partes.map((p, i) => i).filter((i) => i === im || a.partes[i].punto);   // `tramo`: solo desde `im`
    const valles = cimas.slice(0, -1).map((j, n) => {
      let v = j;
      for (let i = j + 1; i < cimas[n + 1]; i++) if (v === j || energia(i) <= energia(v)) v = i;
      return v;
    });
    const arcoDe = (i) => cimas.includes(i) ? cimas.indexOf(i) : valles.filter((v) => i > v).length;
    // Las notas de una pista salen de la ★ de su arco; si ahí no hay nada escrito, de la anterior.
    const fuente = (i, pid) => {
      for (let n = arcoDe(i); n >= 0; n--) if (cimas[n] !== im && suyos.has(cimas[n]) && suyos.get(cimas[n]).get(pid)) return cimas[n];
      return im;
    };
    const ultima = cimas[cimas.length - 1];
    a.partes.forEach((p) => { if (p.cria) delete p.cria.madre; });
    a.partes[im].cria = Object.assign(a.partes[im].cria || {}, {madre: true});
    let hechas = 0, respetadas = 0;
    const poner = (cid, p, nombre, m, notas, desde, pasos, compases) => {
      a.clips[cid] = {nombre: nombre.slice(0, 48), origen: "cria", motor: m.clip.motor, familia: m.clip.familia || "",
        contexto: m.clip.contexto, mods: m.clip.mods, parte: "", compases, notas, seed: firma(notas)};
      a.regiones.push({id: ("cr_" + cid).slice(0, 24), pista: p.id, clip: cid, desde, pasos, recorte: 0, transponer: m.transponer, sigue: true, silencios: [], calla_fin: 0});
    };
    a.partes.forEach((parte, i) => {
      if (i === im || (solo != null && !(Array.isArray(solo) ? solo.includes(i) : i === solo))) return;
      const cr = parte.cria = parte.cria || {};
      if (cr.candado) return;
      const sp = `${op.seed}:${i}:${cr.seed || 0}`, S = inicio(i), E = S + parte.compases * 16;
      for (const p of conMaterial) {
        const src = fuente(i, p.id), propio = src !== im && suyos.get(src).get(p.id);
        const tope = propio && energia(i) < 0.8 ? 0.85 : 1;   // desde una ★2 o ★3, el tramo no es una copia
        const nivel = Math.max(0.1, Math.min(tope, energia(i) / Math.max(0.1, energia(src))));
        const suyas = a.regiones.filter((r) => r.pista === p.id && r.desde < E && r.desde + r.pasos > S);
        if (suyas.some((r) => !vacio(a, r) && !criado(a, r))) { respetadas++; continue; }
        const k = voces.indexOf(p.id);
        const pide = p.tipo !== "notas" ? 0.32 : esBajo(p) ? 0.42 : 0;      // todas las secuencias llegan a cada parte; «Guardar para el clímax» deja fuera las que se elijan
        const m = propio || mats.get(p.id);
        const notas = nivel < pide || (reservadas.includes(p.id) && nivel < 0.97) ? []
          : derivar(p, m, k > 0 && nivel < 0.97 ? nivel * 0.85 : nivel, {seed: op.seed, sp, op, variante: i > src && nivel >= 0.97 && energia(i) >= 0.8, sinFinal: op.sin_final && i < src, lead: k === 0, giro: giroDe(k, sp, cr)});
        if (op.recetas) (op.recetas[i] = op.recetas[i] || {})[p.id] = {nivel: k > 0 && nivel < 0.97 ? nivel * 0.85 : nivel, seed: op.seed, sp, giro: giroDe(k, sp, cr)};
        if (!notas.length && parte.punto && suyas.every((r) => vacio(a, r))) continue;   // una ★ conserva sus clips por llenar
        const res = [];
        for (const r of a.regiones) {
          if (!suyas.includes(r)) { res.push(r); continue; }
          const izq = Partes.trozo(a, r, r.desde, S), der = Partes.trozo(a, r, E, r.desde + r.pasos);
          if (izq) res.push(izq);
          if (der) res.push(der);
        }
        a.regiones = res;
        if (!notas.length) continue;
        poner(`cr${i}_${p.id}`.slice(0, 20), p, `${parte.nombre} · ${p.nombre}`, m, notas, S, E - S, m.compases);
        hechas++;
      }
    });
    // Sorpresas. Los bloques propios llevan «cr_» y se rehacen cada vez.
    if (solo == null) {
      a.mezcla = (a.mezcla || []).filter((x) => !String(x.id).startsWith("cr_"));
      for (const [cid, c] of Object.entries(a.clips)) if (c.origen === "cria" && cid.startsWith("cri") && criado(a, {clip: cid})) {
        a.regiones = a.regiones.filter((r) => r.clip !== cid); delete a.clips[cid];
      }
      if (op.vaciar && ultima > 0 && a.partes[ultima - 1].compases >= 4)
        a.mezcla.push({id: "cr_vaciar", desde: inicio(ultima) - 32, hasta: inicio(ultima), tipo: "sinbombo", seed: op.seed});
      const intrusa = conMaterial.find((p) => reservadas.includes(p.id) && p.tipo === "notas");
      if (op.intruso && intrusa) {
        const m = mats.get(intrusa.id), tres = m.notas.filter((n) => n[0] < 96).slice(0, 3);
        const antes = [...Array(ultima).keys()].filter((i) => i > 0 && i !== im && !a.partes[i].punto && !(a.partes[i].cria || {}).candado)
          .sort((x, y) => dado("intruso", op.seed, x) - dado("intruso", op.seed, y)).slice(0, 2);
        for (const i of antes) {
          const fin = inicio(i) + a.partes[i].compases * 16;
          if (tres.length && !a.regiones.some((r) => r.pista === intrusa.id && r.desde < fin && r.desde + r.pasos > fin - 16))
            poner(`cri${i}_${intrusa.id}`.slice(0, 20), intrusa, `${a.partes[i].nombre} · intruso`, m, tres, fin - 16, 16, 1);
        }
      }
    }
    const usados = new Set(a.regiones.map((r) => r.clip));
    for (const [cid, c] of Object.entries(a.clips)) if (!usados.has(cid) && (c.origen === "cria" || !c.notas.length) && cid.match(/^(cr|pc)/)) delete a.clips[cid];
    return {hechas, respetadas};
  }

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

  const api = {criar, version, material, aMano, firma, tramos};
  if (typeof module !== "undefined") module.exports = api; else raiz.Criar = api;
})(typeof window !== "undefined" ? window : globalThis);
