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
  const bloqueBase = (a) => ({tonica: a.tema.tonica, escala: a.tema.escala, modo: "progresion", progresion: "i_bII", cada: 2, viaje: "0 2 3 4", tono: 0});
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
  // Recorrido de tónica: parte la armonía en tramos y le da a cada uno su casa. `semis` son las notas del
  // recorrido en semitonos desde la tónica del tema (≤ 0 baja). `cada`: 0 = repartido, -1 = una por parte,
  // -2 = acelerando hacia el clímax, n = cada n compases; el último tramo toma la última nota (donde se llega).
  // `modo` "notas": las secuencias no cambian y bajo y pad se van a ese grado (`centro`); "transportar": todo
  // se mueve (`tono`); "mezcla": mismas notas salvo en la parte del clímax. Opciones: `anuncia`, `climax`
  // (índice de parte), `color` (escala al volver a la tónica), `padFijo` (el pad no sigue al bajo) y `semis2`
  // (otro recorrido desde la mitad del tema). Devuelve un texto con el problema, sin cambiar nada, o null.
  function climaxDe(a) {
    let i = a.partes.findIndex((p) => /cl[ií]max|drop/i.test(`${p.nombre || ""} ${p.tipo || ""}`));
    return i >= 0 ? i : Math.floor(a.partes.length * 3 / 4);
  }
  // Los comienzos de cada tramo entre los compases u y v, con la nota que le toca.
  function tramos(a, semis, cada, u, v, llegada) {
    const L = v - u, ultima = semis[semis.length - 1], res = [];
    if (cada === -2) {          // hacia atrás desde la llegada: 2, 4, 4, 8, 8… compases
      const meta = llegada > u && llegada < v ? llegada : u + Math.floor(L * 3 / 4), antes = semis.slice(0, -1);
      let x = meta;
      for (let k = 0; k < antes.length && x > u; k++) {
        const largo = [2, 4, 4, 8, 8][Math.min(k, 4)];
        x = k === antes.length - 1 ? u : Math.max(u, x - largo);
        res.unshift([x, antes[antes.length - 1 - k]]);
      }
      res.push([meta, ultima]);
      return res;
    }
    let cortes = [];
    if (cada === -1) { let x = 0; for (const p of a.partes) { if (x >= u && x < v) cortes.push(x); x += p.compases; } if (cortes[0] !== u) cortes.unshift(u); }
    else if (cada > 0) for (let c = u; c < v; c += cada) cortes.push(c);
    else {   // repartido, con los cambios en frases (de 8, o de 4 en temas cortos)
      const n = Math.min(semis.length, L), paso = L / n >= 8 ? 8 : L / n >= 4 ? 4 : 1;
      for (let k = 0; k < n; k++) cortes.push(u + Math.round(k * L / n / paso) * paso);
    }
    return cortes.map((c, k) => [c, k === cortes.length - 1 ? ultima : semis[k % semis.length]]);
  }
  function recorrido(a, semis, cada, modo, escalas, op) {
    op = op || {};
    const T = total(a);
    const d = Math.max(0, Math.min(T, op.desde ?? 0)), h = Math.max(0, Math.min(T, op.hasta ?? T));
    if (!semis.length || h <= d) return "No hay recorrido";
    // Sobre una copia sin el recorrido anterior (sus cortes se vuelven a juntar), así se puede probar uno tras otro.
    const base = JSON.parse(JSON.stringify(a));
    ajustarArmonia(base);
    base.armonia = armoniaEntre(base, d, h);    // lo de fuera de [d, h) no se toca
    for (const b of base.armonia) {
      if (b.color) b.escala = a.tema.escala;
      if (b.prog_antes) { const [modo0, prog, acordes, giro] = b.prog_antes.split("|"); Object.assign(b, {modo: modo0, progresion: prog, acordes, giro, prog_antes: ""}); }
      Object.assign(b, {centro: 0, tono: 0, anuncia: false, pad_fijo: false, color: false, propia: true});
    }
    juntarIguales(base);
    const cx = op.climax >= 0 && op.climax < a.partes.length ? op.climax : climaxDe(a);
    const cA = inicio(a, cx), cB = cA + a.partes[cx].compases;
    let lista;
    if (op.semis2 && op.semis2.length && a.partes.length > 1) {
      const medio = (d + h) / 2;
      let mitad = Math.round(medio), mejor = (h - d) / 4;
      for (let i = 1; i < a.partes.length; i++) { const x = inicio(a, i); if (x > d && x < h && Math.abs(x - medio) < mejor) { mejor = Math.abs(x - medio); mitad = x; } }
      lista = [...tramos(a, semis, cada, d, mitad, cA), ...tramos(a, op.semis2, cada, mitad, h, cA)];
    } else lista = tramos(a, semis, cada, d, h, cA);
    const res = [], previo = armoniaEntre(a, 0, d).pop();
    for (let k = 0; k < lista.length; k++) {
      const [u, s] = lista[k], v = k + 1 < lista.length ? lista[k + 1][0] : h;
      // En «mezcla» el clímax es un tramo aparte, el único que se transporta.
      const cortes = [u, ...(modo === "mezcla" ? [cA, cB].filter((x) => x > u && x < v) : []), v];
      for (let t = 0; t < cortes.length - 1; t++) {
        const transporta = modo === "transportar" || (modo === "mezcla" && cortes[t] >= cA && cortes[t] < cB);
        for (const b of armoniaEntre(base, cortes[t], cortes[t + 1])) {
          let centro = 0, color = false;
          if (op.color && s === 0 && k > 0 && b.escala !== op.color) { b.escala = op.color; color = true; }
          if (!transporta) {
            const iv = escalas[b.escala] || [], i = iv.indexOf(((s % 12) + 12) % 12);
            if (i < 0) return "Con «mismas notas» cada tónica tiene que estar en la escala; usa «transportando» para las de fuera";
            centro = i - (s < 0 ? iv.length : 0);
            if (centro < -4) centro += iv.length;      // el bajo no se hunde
          }
          // En la mezcla, si al clímax le toca la tónica, sube un semitono (si no, no se notaría).
          const tono = !transporta ? 0 : modo === "mezcla" && s === 0 ? 1 : s, x = res[res.length - 1] || previo;
          res.push(Object.assign(b, {propia: true, centro, tono, color, pad_fijo: !!op.padFijo && centro !== 0,
            anuncia: !!(op.anuncia && x && ((x.centro || 0) !== centro || x.tono !== tono))}));
          if (op.solo) Object.assign(b, {prog_antes: [b.modo, b.progresion, b.acordes || "", b.giro || ""].join("|"), modo: "progresion", progresion: "drone_modal", acordes: "", giro: ""});
        }
      }
    }
    reemplazarArmonia(a, d, h, res);
    // Los fills del anuncio: un compás antes de cada cambio, donde no hayas puesto ya una transición. Los de un
    // recorrido anterior (id «rec…») se quitan.
    a.transiciones = (a.transiciones || []).filter((t) => !(String(t.id).startsWith("rec") && t.hasta >= d * 16 && t.hasta < h * 16));
    for (const b of res.filter((x) => x.anuncia)) {
      const hasta = b.desde * 16;
      if (a.transiciones.some((t) => t.hasta === hasta)) continue;
      const t = defectosReceta(a, {id: idNuevo("rec"), desde: hasta - 16, hasta, seed: b.desde, on: true}, "redoble_crash");
      a.transiciones.push(Object.assign(t, {hueco: []}));   // el bajo sigue: es el que llega por semitono
    }
    return null;
  }
  // Semitonos desde la tónica hasta una nota: hacia abajo, salvo que quede a más de una quinta (ahí, arriba).
  const semisDe = (pc, tonica) => { let s = -((((tonica - pc) % 12) + 12) % 12); return s < -7 ? s + 12 : s + 0; };
  const api = {recorrido, climaxDe, semisDe, correrMarcas, quitarMarcas, insertarDespues, insertarConector, juntarIguales, quitarBloque, quitarCompases, quitarParte, inicio, total, trozo, insertarCompases, ajustarArmonia, armoniaEntre, reemplazarArmonia, moverParte, bloqueBase,
    entradaDe, RECETAS, recetaAuto, defectosReceta, ponerEntrada};
  if (typeof module !== "undefined") module.exports = api; else raiz.Partes = api;
})(typeof window !== "undefined" ? window : globalThis);
