// Operaciones sobre las partes del tema (como las de la línea de tiempo, estudio.js): insertar compases, mover
// una parte con todo lo que suena, la armonía por parte y la transición de entrada. Funciones puras sobre el
// arreglo; las usa el Taller (vista de escenas, derivar) y las prueba pruebas/partes.js con node.
"use strict";
(function (raiz) {
  let nid = 0;
  const idNuevo = (p) => p + Date.now().toString(36).slice(-4) + (nid++).toString(36);
  const inicio = (a, i) => a.partes.slice(0, i).reduce((s, p) => s + p.compases, 0);
  const total = (a) => a.partes.reduce((s, p) => s + p.compases, 0);

  // El trozo de una región entre los pasos [x, y) (recortado por los dos lados), o null.
  function trozo(a, r, x, y) {
    const ini = Math.max(x, r.desde), fin = Math.min(y, r.desde + r.pasos);
    if (fin <= ini) return null;
    const corrido = ini - r.desde, L = r.clip && a.clips[r.clip] ? a.clips[r.clip].compases * 16 : 1e9;
    return Object.assign({}, r, {id: idNuevo("r"), desde: ini, pasos: fin - ini, recorte: r.clip ? ((r.recorte || 0) + corrido) % L : 0,
      calla_fin: r.desde + r.pasos === fin ? r.calla_fin || 0 : 0,
      silencios: (r.silencios || []).map(([u, v]) => [Math.max(u, corrido) - corrido, Math.min(v, corrido + fin - ini) - corrido]).filter(([u, v]) => v > u)});
  }
  // Corre todo lo que hay desde el compás `c` en `n` compases (n > 0): regiones, armonía, transiciones,
  // patches, automatización y golpes de las pistas, loop.
  function insertarCompases(a, c, n) {
    const P = c * 16, N = n * 16, res = [];
    for (const r of a.regiones) {
      if (r.desde + r.pasos <= P) { res.push(r); continue; }
      if (r.desde >= P) { r.desde += N; res.push(r); continue; }
      const izq = trozo(a, r, r.desde, P), der = trozo(a, r, P, r.desde + r.pasos);
      res.push(Object.assign(izq, {id: r.id})); der.desde += N; res.push(der);
    }
    a.regiones = res;
    for (const b of a.armonia || []) { if (b.desde >= c) b.desde += n; else if (b.desde + b.compases > c) b.compases += n; }
    correrMarcas(a, c, n);
    if (a.loop) for (const k of ["desde", "hasta"]) if (a.loop[k] > c) a.loop[k] += n;
  }
  // Transiciones, patches, golpes y automatización desde el compás `c`, `n` compases más allá. La transición
  // que termina justo ahí es la entrada de lo que se corre: se va con ello.
  function correrMarcas(a, c, n) {
    const P = c * 16, N = n * 16;
    for (const x of a.tonica || []) { if (x.desde >= c) x.desde += n; else if (x.desde + x.compases > c) x.compases += n; }
    for (const x of [...(a.mezcla || []), ...(a.freak_fx || [])]) { if (x.desde >= P) { x.desde += N; x.hasta += N; } else if (x.hasta > P) x.hasta += N; }
    for (const t of a.transiciones || []) if (t.hasta >= P) { t.desde += N; t.hasta += N; }
    for (const p of a.pistas) {
      for (const x of p.patches || []) if (x[0] >= P) x[0] += N;
      for (const g of p.golpes || []) if (g[0] >= P) g[0] += N;
      for (const pts of Object.values(p.auto || {})) for (const x of pts) if (x[0] >= P * 6) x[0] += N * 6;
    }
  }
  // Saca las marcas de [c, c + n) y corre hacia atrás las de después.
  function quitarMarcas(a, c, n) {
    const P = c * 16, N = n * 16, Q = P + N;
    const corre = (v) => (v <= P ? v : v >= Q ? v - N : P);
    for (const k of ["mezcla", "freak_fx"]) if (a[k]) a[k] = a[k].map((x) => Object.assign({}, x, {desde: corre(x.desde), hasta: corre(x.hasta)})).filter((x) => x.hasta > x.desde);
    if (a.tonica) a.tonica = a.tonica.map((x) => {
      const ini = x.desde < c ? x.desde : Math.max(c, x.desde - n), fin = x.desde + x.compases;
      return Object.assign(x, {desde: ini, compases: (fin <= c ? fin : Math.max(c, fin - n)) - ini});
    }).filter((x) => x.compases > 0);
    // Cada transición va con la parte a la que entra (donde termina). Si la que sigue a lo quitado trae la
    // suya, reemplaza a la entrada de lo que se sacó.
    const siguiente = (a.transiciones || []).some((t) => t.hasta === Q);
    a.transiciones = (a.transiciones || []).filter((t) => t.hasta >= Q || (t.hasta <= P && !(siguiente && t.hasta === P)))
      .map((t) => (t.hasta >= Q ? Object.assign(t, {desde: Math.max(0, t.desde - N), hasta: t.hasta - N}) : t))
      .filter((t) => t.hasta > 0);
    for (const p of a.pistas) {
      if (p.patches) p.patches = p.patches.filter((x) => x[0] < P || x[0] >= Q).map((x) => (x[0] >= Q ? [x[0] - N, ...x.slice(1)] : x));
      if (p.golpes) p.golpes = p.golpes.filter((g) => g[0] < P || g[0] >= Q).map((g) => (g[0] >= Q ? [g[0] - N, ...g.slice(1)] : g));
      for (const [k, pts] of Object.entries(p.auto || {})) {
        const xs = pts.filter((x) => x[0] < P * 6 || x[0] >= Q * 6).map((x) => (x[0] >= Q * 6 ? [x[0] - N * 6, ...x.slice(1)] : x));
        if (xs.length) p.auto[k] = xs; else delete p.auto[k];
      }
    }
  }
  // Lo contrario: saca los compases [c, c + n) y corre hacia atrás lo que venía después (regiones, armonía,
  // transiciones, patches, golpes, automatización y loop). Lo que caía adentro se va; lo que lo cruza se recorta.
  function quitarCompases(a, c, n) {
    const P = c * 16, N = n * 16, Q = P + N, res = [];
    for (const r of a.regiones) {
      const fin = r.desde + r.pasos;
      if (fin <= P) { res.push(r); continue; }
      if (r.desde >= Q) { r.desde -= N; res.push(r); continue; }
      const izq = r.desde < P ? trozo(a, r, r.desde, P) : null, der = fin > Q ? trozo(a, r, Q, fin) : null;
      if (izq) res.push(Object.assign(izq, {id: r.id}));
      if (der) { der.desde -= N; res.push(der); }
    }
    a.regiones = res;
    a.armonia = [...armoniaEntre(a, 0, c), ...armoniaEntre(a, c + n, 1e9).map((b) => Object.assign({}, b, {desde: b.desde - n}))];
    quitarMarcas(a, c, n);
    if (a.loop) for (const k of ["desde", "hasta"]) if (a.loop[k] > c) a.loop[k] = Math.max(c, a.loop[k] - n);
  }
  // Saca la parte `i` del tema con todo lo que suena en ella (lo de después se corre hacia atrás).
  function quitarParte(a, i) {
    const c0 = inicio(a, i), L = a.partes[i].compases;
    quitarCompases(a, c0, L);
    a.partes.splice(i, 1);
    ajustarArmonia(a);
  }
  // Una parte nueva justo después de la `i`, del mismo largo y con su misma armonía (lo demás se corre).
  function insertarDespues(a, i, parte) {
    const c0 = inicio(a, i), L = a.partes[i].compases, fin = c0 + L, propia = armoniaEntre(a, c0, fin);
    insertarCompases(a, fin, parte.compases || L);
    a.partes.splice(i + 1, 0, Object.assign({compases: L}, parte));
    reemplazarArmonia(a, fin, fin + (parte.compases || L), propia.map((b) => Object.assign({}, b, {desde: b.desde + L})));
    ajustarArmonia(a);
  }
  // La escena de la parte `i` (id `viejo`) repetida igual justo después, como escena propia (`nuevo`): sus clips
  // se duplican (para cambiar una sin tocar la otra) y se llevan también patches, golpes, automatización y tónica.
  function copiarEscena(a, i, viejo, nuevo) {
    const base = a.partes[i], c0 = inicio(a, i), L = base.compases, x = c0 * 16, y = x + L * 16, N = L * 16;
    insertarDespues(a, i, {nombre: `${base.nombre} (copia)`, compases: L, tipo: base.tipo || "", energia: base.energia ?? 0.5, escena: nuevo});
    const de = `tl-${viejo}-`, hacia = `tl-${nuevo}-`;
    for (const r of a.regiones.filter((r) => r.desde < y && r.desde + r.pasos > x)) {
      const t = trozo(a, r, x, y);
      if (!t) continue;
      t.desde += N;
      if (t.clip && t.clip.startsWith(de)) {
        const id = hacia + t.clip.slice(de.length);
        if (a.clips[t.clip]) a.clips[id] = JSON.parse(JSON.stringify(a.clips[t.clip]));
        t.clip = id; t.id = "r" + id + (a.regiones.some((z) => z.id === "r" + id) ? t.id : "");
      }
      a.regiones.push(t);
    }
    const dentro = (u) => u >= x && u < y, porTiempo = (u, v) => u[0] - v[0];
    for (const p of a.pistas) {
      for (const k of ["patches", "golpes"]) if (p[k]) p[k] = p[k].concat(p[k].filter((z) => dentro(z[0])).map((z) => [z[0] + N, ...z.slice(1)])).sort(porTiempo);
      for (const [cc, pts] of Object.entries(p.auto || {}))
        p.auto[cc] = pts.concat(pts.filter((z) => dentro(z[0] / 6)).map((z) => [z[0] + N * 6, ...z.slice(1)])).sort(porTiempo);
    }
    const marcas = (a.tonica || []).filter((m) => m.desde >= c0 && m.desde + m.compases <= c0 + L);
    if (marcas.length) a.tonica = a.tonica.concat(marcas.map((m) => Object.assign(JSON.parse(JSON.stringify(m)), {desde: m.desde + L}))).sort((u, v) => u.desde - v.desde);
  }
  // Un conector (una transición entre dos partes) justo después de la `i`: la armonía NO se copia; el bloque que
  // suena al final de la parte `i` se estira y cubre la transición (un viaje sigue de corrido, no vuelve a empezar).
  function insertarConector(a, i, parte) {
    const c0 = inicio(a, i), fin = c0 + a.partes[i].compases, n = parte.compases || 8;
    const termina = (a.armonia || []).find((b) => b.desde < fin && b.desde + b.compases === fin);
    insertarCompases(a, fin, n);
    if (termina) termina.compases += n;   // (el que cruzaba el límite ya se estiró en insertarCompases)
    a.partes.splice(i + 1, 0, Object.assign({}, parte, {compases: n}));
    ajustarArmonia(a);
  }
  // Los bloques de armonía seguidos que son iguales (misma tónica, escala, modo, progresión o viaje…) pasan a
  // ser uno solo: el viaje o la progresión siguen de corrido en vez de volver a empezar en cada trozo.
  const firmaBloque = (b) => JSON.stringify(Object.keys(b).filter((k) => k !== "desde" && k !== "compases").sort().map((k) => [k, b[k]]));
  function juntarIguales(a) {
    const res = [];
    for (const b of (a.armonia || []).slice().sort((x, y) => x.desde - y.desde)) {
      const u = res[res.length - 1];
      if (u && u.desde + u.compases === b.desde && firmaBloque(u) === firmaBloque(b)) u.compases += b.compases;
      else res.push(Object.assign({}, b));
    }
    const antes = (a.armonia || []).length;
    a.armonia = res;
    return antes - res.length;
  }
  // Quita el bloque `i`: sus compases los cubre el anterior (o el siguiente, si es el primero).
  function quitarBloque(a, i) {
    const bs = a.armonia || [];
    if (bs.length < 2 || !bs[i]) return false;
    const b = bs[i];
    if (i > 0) bs[i - 1].compases += b.compases;
    else { bs[1].desde = b.desde; bs[1].compases += b.compases; }
    bs.splice(i, 1);
    return true;
  }
  const bloqueBase = (a) => ({tonica: a.tema.tonica, escala: a.tema.escala, modo: "progresion", progresion: "i_bII", cada: 2, viaje: "0 2 3 4", tono: 0,
    junto: (a.armonia || []).length ? a.armonia.some((b) => b.junto) : true});   // en un tema de antes sigue apagado
  // La armonía cubre justo el tema, sin huecos ni encimas.
  function ajustarArmonia(a) {
    const T = total(a);
    a.armonia = (a.armonia || []).filter((b) => b.compases > 0).sort((x, y) => x.desde - y.desde);
    let x = 0;
    for (const b of a.armonia) { b.desde = x; x += b.compases; }
    if (!a.armonia.length) a.armonia.push(Object.assign(bloqueBase(a), {desde: 0, compases: T}));
    if (x < T) a.armonia[a.armonia.length - 1].compases += T - x;
    while (a.armonia.length && x > T) {
      const u = a.armonia[a.armonia.length - 1], sobra = x - T;
      if (u.compases > sobra) { u.compases -= sobra; x = T; } else { a.armonia.pop(); x -= u.compases; }
    }
  }
  const armoniaEntre = (a, ini, fin) => (a.armonia || []).map((b) => { const x = Math.max(ini, b.desde), y = Math.min(fin, b.desde + b.compases); return y > x ? Object.assign({}, b, {desde: x, compases: y - x}) : null; }).filter(Boolean);
  function reemplazarArmonia(a, ini, fin, bloques) {
    a.armonia = [...armoniaEntre(a, 0, ini), ...bloques, ...armoniaEntre(a, fin, 1e9)].sort((x, y) => x.desde - y.desde);
  }
  // Cambia de lugar dos partes seguidas con todo lo que suena en ellas (regiones, armonía, patches, automatización).
  function moverParte(a, i, dir) {
    const j = i + dir;
    if (j < 0 || j >= a.partes.length) return false;
    const [x, y] = dir > 0 ? [i, j] : [j, i];
    const A0 = inicio(a, x), A1 = A0 + a.partes[x].compases, B1 = A1 + a.partes[y].compases;
    const lugar = (u) => (u >= A0 && u < A1 ? u + (B1 - A1) : u >= A1 && u < B1 ? u - (A1 - A0) : u);   // en compases
    const res = [];
    for (const r of a.regiones) {
      const trozos = [[0, A0], [A0, A1], [A1, B1], [B1, 1e6]].map(([u, v]) => trozo(a, r, u * 16, v * 16)).filter(Boolean);
      if (trozos.length) trozos[0].id = r.id;
      for (const t of trozos) { t.desde = Math.round(lugar(t.desde / 16) * 16 + (t.desde % 16)); res.push(t); }
    }
    a.regiones = res;
    const bs = [];
    for (const b of a.armonia || []) for (const [u, v] of [[0, A0], [A0, A1], [A1, B1], [B1, 1e6]]) {
      const ini = Math.max(u, b.desde), fin = Math.min(v, b.desde + b.compases);
      if (fin > ini) bs.push(Object.assign({}, b, {desde: lugar(ini), compases: fin - ini}));
    }
    a.armonia = bs.sort((p, q) => p.desde - q.desde);
    const ts = [];
    for (const t of a.tonica || []) for (const [u, v] of [[0, A0], [A0, A1], [A1, B1], [B1, 1e6]]) {
      const ini = Math.max(u, t.desde), fin = Math.min(v, t.desde + t.compases);
      if (fin > ini) ts.push(Object.assign({}, t, {id: idNuevo("t"), desde: lugar(ini), compases: fin - ini, fase: (t.fase || 0) + ini - t.desde}));
    }
    if (a.tonica) a.tonica = ts.sort((p, q) => p.desde - q.desde);
    const enPasos = (u) => { const c = Math.floor(u / 16); return lugar(c) * 16 + (u - c * 16); };
    // La entrada de cada parte la sigue a su lugar nuevo; si queda primera, ya no tiene desde dónde entrar.
    const largoX = A1 - A0, largoY = B1 - A1;
    a.transiciones = (a.transiciones || []).filter((t) => {
      const h = t.hasta / 16, d = t.hasta - t.desde;
      let nh = h === A1 ? A0 : h === A0 ? A0 + largoY : h === B1 ? B1 : null;
      if (nh === null) { t.desde = enPasos(t.desde); t.hasta = t.desde + d; return true; }
      t.hasta = nh * 16; t.desde = Math.max(0, t.hasta - d);
      return nh > 0 && largoX > 0;
    });
    for (const k of ["mezcla", "freak_fx"]) {
      for (const x of a[k] || []) { const d = x.hasta - x.desde; x.desde = enPasos(x.desde); x.hasta = x.desde + d; }
      (a[k] || []).sort((u, v) => u.desde - v.desde);
    }
    for (const p of a.pistas) {
      for (const g of p.golpes || []) g[0] = enPasos(g[0]);
      (p.golpes || []).sort((u, v) => u[0] - v[0]);
      for (const z of p.patches || []) z[0] = enPasos(z[0]);
      (p.patches || []).sort((u, v) => u[0] - v[0]);
      for (const k of Object.keys(p.auto || {})) { for (const z of p.auto[k]) z[0] = enPasos(z[0] / 6) * 6; p.auto[k].sort((u, v) => u[0] - v[0]); }
    }
    const tmp = a.partes[x]; a.partes[x] = a.partes[y]; a.partes[y] = tmp;
    ajustarArmonia(a);
    return true;
  }
  // La transición que entra a la parte `i` (la que termina justo donde empieza).
  const entradaDe = (a, i) => (a.transiciones || []).find((t) => t.hasta === inicio(a, i) * 16) || null;
  const RECETAS = [["redoble_crash", "Redoble y crash"], ["rise_largo", "Rise largo"], ["corte_seco", "Corte seco"], ["drop", "Drop"], ["respiro", "Respiro (break)"]];
  // «Auto»: la receta según cuánto sube o baja la energía entre las dos partes.
  function recetaAuto(antes, ahora) {
    const d = (ahora ?? 0.5) - (antes ?? 0.5);
    return d >= 0.3 && ahora >= 0.8 ? "drop" : d >= 0.15 ? "rise_largo" : d <= -0.25 ? "respiro" : d <= -0.1 ? "corte_seco" : "redoble_crash";
  }
  function defectosReceta(a, t, receta) {
    const ps = a.pistas, de = (f) => ps.find(f);
    const kit = de((p) => p.tipo === "kit"), circuit = de((p) => p.tipo === "bateria");
    const bajo = de((p) => p.id === "bajo"), sinte = de((p) => p.tipo === "notas" && p.id !== "bajo" && p.id !== "pads"), pad = de((p) => p.id === "pads");
    const filasK = kit ? kit.filas || [] : [];
    const crash = (filasK.find((f) => /crash/i.test(f.nombre)) || {nota: -1}).nota;
    const fxNota = (filasK.find((f) => /fx|riser|swell/i.test(f.nombre)) || {nota: 60}).nota;
    const principales = [bajo, circuit].filter(Boolean).map((p) => p.id);
    const todas = ps.filter((p) => p !== kit && (p.tipo === "notas" || p.tipo === "bateria" || p.tipo === "looper")).map((p) => p.id);
    return Object.assign(t, {receta,
      hueco: receta === "drop" || receta === "corte_seco" ? todas : receta === "respiro" ? [circuit && circuit.id].filter(Boolean) : principales,
      bateria: {on: receta !== "respiro", pista: (kit || circuit || {}).id || "", fill: "", crash, bombo: true},
      fx: {on: receta === "rise_largo" || receta === "respiro", pista: kit ? kit.id : "", nota: fxNota, cuando: receta === "rise_largo" ? "empieza" : "ultimo"},
      sinte: {on: receta === "rise_largo" || receta === "respiro", pista: ((receta === "respiro" ? pad : sinte) || sinte || {}).id || "", modo: "swell"},
      filtro: {on: receta === "rise_largo", pista: (sinte || {}).id || "", cc: 74, forma: "sube"}});
  }
  // Pone (o quita con "") la transición de entrada a la parte `i`. El rise dura 4 compases; las demás, 1.
  function ponerEntrada(a, i, receta) {
    const b = inicio(a, i) * 16, previa = entradaDe(a, i);
    a.transiciones = (a.transiciones || []).filter((t) => t !== previa);
    if (!receta || i === 0) return null;
    const largo = Math.min(receta === "rise_largo" ? 64 : 16, a.partes[i - 1].compases * 16);
    const t = defectosReceta(a, {id: idNuevo("x"), desde: b - largo, hasta: b, seed: Math.floor(Math.random() * 65536), on: true}, receta);
    if (previa) t.seed = previa.seed;
    a.transiciones.push(t);
    return t;
  }
  // Franja «Tónica»: clips {desde, compases, notas, cada, fase…} que no tocan la armonía. Poner uno recorta
  // los que se le enciman.
  function ponerTonica(a, clip) {
    const d = clip.desde, h = d + clip.compases, res = [];
    for (const x of a.tonica || []) {
      const f = x.desde + x.compases;
      if (x.id === clip.id) continue;
      if (f <= d || x.desde >= h) { res.push(x); continue; }
      if (x.desde < d) res.push(Object.assign({}, x, {compases: d - x.desde}));
      if (f > h) res.push(Object.assign({}, x, {id: idNuevo("t"), desde: h, compases: f - h, fase: (x.fase || 0) + h - x.desde}));
    }
    a.tonica = [...res, clip].sort((x, y) => x.desde - y.desde);
  }
  // Semitonos desde la tónica hasta una nota: hacia abajo, salvo que quede a más de una quinta (ahí, arriba).
  const semisDe = (pc, tonica) => { let s = -((((tonica - pc) % 12) + 12) % 12); return s < -7 ? s + 12 : s + 0; };
  // Alargar (n > 0) o acortar (n < 0) la parte `i`: todo lo suyo se reajusta al nuevo final.
  //  · los clips que llegaban al final siguen hasta el nuevo (se repiten); un remate corto (≤ 1 compás) se mueve;
  //  · transiciones, Mezcla y tónica: lo que cubre la parte entera se estira; lo pegado al final (rise, fill) va con él;
  //  · golpes del último compás van con el final; una curva que llega al final se estira o encoge completa.
  function cambiarLargo(a, i, n) {
    const c0 = inicio(a, i), L = a.partes[i].compases;
    n = Math.max(1, L + n) - L;
    if (!n) return;
    const C = c0 + L, S = c0 * 16, E = C * 16, N = n * 16, E2 = E + N;
    const fin = (r) => r.desde + r.pasos;
    const remates = a.regiones.filter((r) => r.desde > S && r.pasos <= 16 && fin(r) === E && r.desde + N >= S);
    const antes = remates.map((m) => a.regiones.filter((r) => !remates.includes(r) && r.pista === m.pista && fin(r) === m.desde && fin(r) > S).map((r) => r.id));
    let res = a.regiones.filter((r) => !remates.includes(r));
    const poner = (r, x, y, base) => { const t = trozo(a, r, x, y); if (t) base.push(Object.assign(t, {id: x === r.desde ? r.id : t.id, calla_fin: y === fin(r) || y === E2 ? r.calla_fin || 0 : 0})); return t; };
    const nuevas = [];
    for (const r of res) {
      if (n > 0) {
        if (fin(r) < E || r.desde >= E) { if (r.desde >= E) r.desde += N; nuevas.push(r); continue; }
        const sigue = fin(r) > E ? trozo(a, r, E, fin(r)) : null;
        if (r.desde < E) { const izq = sigue ? Object.assign(trozo(a, r, r.desde, E), {id: r.id, calla_fin: 0}) : r; izq.pasos = E2 - izq.desde; nuevas.push(izq); }
        if (sigue) nuevas.push(Object.assign(sigue, {desde: E2}));
      } else {
        if (fin(r) <= E2) { nuevas.push(r); continue; }
        if (r.desde >= E) { r.desde += N; nuevas.push(r); continue; }
        if (r.desde < E2) poner(r, r.desde, E2, nuevas);
        if (fin(r) > E) { const t = trozo(a, r, E, fin(r)); if (t) nuevas.push(Object.assign(t, {desde: E2})); }
      }
    }
    res = nuevas;
    remates.forEach((m, k) => {
      const x = m.desde + N, y = x + m.pasos;
      for (const r of res.filter((r) => r.pista === m.pista)) {
        if (antes[k].includes(r.id)) { r.pasos = x - r.desde; continue; }
        if (r.desde < y && fin(r) > x) { if (r.desde < x) r.pasos = x - r.desde; else r.pasos = 0; }
      }
      res.push(Object.assign(m, {desde: x}));
    });
    a.regiones = res.filter((r) => r.pasos > 0);
    // Bloques con desde/hasta, en la unidad de la lista (u = 16 pasos, 1 compás en la tónica).
    const mover = (x, s, e, d, u) => {
      const e2 = e + d;
      let {desde, hasta} = x;
      if (desde >= e) { desde += d; hasta += d; }
      else if (hasta > e) { if (desde >= e - 2 * u) { desde = Math.max(s, desde + d); hasta += d; } else hasta = Math.max(desde + 1, hasta + d); }
      else if (hasta === e) { if (desde > s) desde = Math.max(s, e2 - (hasta - desde)); hasta = e2; }
      else if (hasta > e2) hasta = e2;
      return hasta > desde ? Object.assign(x, {desde, hasta}) : null;
    };
    for (const k of ["transiciones", "mezcla", "freak_fx"]) if (a[k]) a[k] = a[k].map((x) => mover(x, S, E, N, 16)).filter(Boolean);
    if (a.tonica) a.tonica = a.tonica.map((x) => {
      const m = mover({desde: x.desde, hasta: x.desde + x.compases}, c0, C, n, 1);
      return m ? Object.assign(x, {desde: m.desde, compases: m.hasta - m.desde}) : null;
    }).filter(Boolean);
    for (const p of a.pistas) {
      for (const k of ["patches", "golpes"]) if (p[k]) p[k] = p[k].map((z) => {
        if (z[0] >= E || (k === "golpes" && z[0] >= E - 16 && z[0] + N >= S)) return [z[0] + N, ...z.slice(1)];
        return z[0] < E2 ? z : null;
      }).filter(Boolean).sort((u, v) => u[0] - v[0]);
      for (const [cc, pts] of Object.entries(p.auto || {})) {
        const s6 = S * 6, e6 = E * 6, llega = pts.some((z) => z[0] >= e6 - 96 && z[0] < e6) && pts.some((z) => z[0] >= s6 && z[0] < e6 - 96);
        const xs = pts.map((z) => {
          if (z[0] >= e6) return [z[0] + N * 6, ...z.slice(1)];
          if (llega && z[0] >= s6) return [s6 + Math.round((z[0] - s6) * (E2 - S) / (E - S)), ...z.slice(1)];
          return z[0] < E2 * 6 ? z : null;
        }).filter(Boolean);
        if (xs.length) p.auto[cc] = xs; else delete p.auto[cc];
      }
    }
    for (const b of a.armonia || []) {
      if (n > 0) { if (b.desde >= C) b.desde += n; else if (b.desde + b.compases >= C) b.compases += n; continue; }
      const ini = Math.max(b.desde, C + n), f = Math.min(b.desde + b.compases, C);
      if (f > ini) b.compases -= f - ini;
      if (b.desde >= C) b.desde += n; else if (b.desde > C + n) b.desde = C + n;
    }
    if (a.armonia) a.armonia = a.armonia.filter((b) => b.compases > 0);
    if (a.loop) for (const k of ["desde", "hasta"]) { if (a.loop[k] >= C) a.loop[k] += n; else if (a.loop[k] > C + n) a.loop[k] = C + n; }
    a.partes[i].compases = L + n;
  }

  // Al cambiar los acordes de [c0, c1): los viajes de tónica de ahí los tenían en pausa (y el cambio no se oía); se sueltan.
  function soltarAcordes(a, c0, c1) {
    const xs = (a.tonica || []).filter((x) => !x.acordes && x.desde < c1 && x.desde + x.compases > c0);
    for (const x of xs) x.acordes = true;
    return xs.length;
  }

  // La parte `i` trae clips de la escena `viejo` del Taller (se duplicó en la línea): pasan a ser suyos, como `nuevo`,
  // con sus notas y su estado, para que cambiar una no cambie la otra.
  function separarEscena(a, i, viejo, nuevo) {
    const x = inicio(a, i) * 16, y = x + a.partes[i].compases * 16, de = `tl-${viejo}-`, hacia = `tl-${nuevo}-`, copia = (z) => JSON.parse(JSON.stringify(z));
    let n = 0;
    for (const r of a.regiones) {
      if (!r.clip || !r.clip.startsWith(de) || r.desde < x || r.desde >= y || !a.clips[r.clip]) continue;
      const cid = hacia + r.clip.slice(de.length);
      if (!a.clips[cid]) a.clips[cid] = copia(a.clips[r.clip]);
      r.clip = cid; r.id = `r${nuevo}${n++}`;
    }
    if (a.taller && a.taller[viejo]) a.taller = Object.assign({}, a.taller, {[nuevo]: copia(a.taller[viejo])});
    a.partes[i].escena = nuevo;
  }

  const api = {separarEscena, soltarAcordes, cambiarLargo, ponerTonica, semisDe, correrMarcas, quitarMarcas, insertarDespues, copiarEscena, insertarConector, juntarIguales, quitarBloque, quitarCompases, quitarParte, inicio, total, trozo, insertarCompases, ajustarArmonia, armoniaEntre, reemplazarArmonia, moverParte, bloqueBase,
    entradaDe, RECETAS, recetaAuto, defectosReceta, ponerEntrada};
  if (typeof module !== "undefined") module.exports = api; else raiz.Partes = api;
})(typeof window !== "undefined" ? window : globalThis);
