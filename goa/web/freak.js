// El módulo de la MicroFreak: el panel de un parche (tipo, seed, aventura, candados, controles, matriz de la máquina,
// movimiento y librería). Lo usan el Taller (cada instrumento que suena en la MicroFreak) y el Estudio (el clip elegido y
// los bloques de rises y FX). Solo dibuja y cambia el parche; lo que suena lo calcula goa/microfreak.py.
const Freak = (() => {
let D = null, pidiendo = null, relojProbar = null;
const HIST = {}, ABIERTO = {}, AVENTURA = {}, FUENTE = {};
const copia = (x) => JSON.parse(JSON.stringify(x));
function el(tag, props = {}, hijos = []) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined) continue;
    if (k === "style" && typeof v === "object") Object.assign(n.style, v);
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (k in n && k !== "list") n[k] = v;
    else n.setAttribute(k, v);
  }
  for (const h of [].concat(hijos)) if (h != null && h !== false) n.append(h);
  return n;
}
async function api(ruta, datos) {
  const r = await fetch(ruta, datos === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(datos)});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || `Error ${r.status}`);
  return j;
}
// Los datos del módulo (tipos, osciladores, librería). Se piden una vez; `listo` redibuja cuando llegan.
function datos(listo) {
  if (D) return D;
  if (!pidiendo) pidiendo = api("/api/microfreak").then((d) => { D = d; }).catch(() => { pidiendo = null; });
  pidiendo.then(() => D && listo && listo());
  return null;
}
const seedNueva = () => Array.from({length: 8}, () => "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"[Math.floor(Math.random() * 32)]).join("");
const nombreTipo = (k) => ((D.opciones.tipos.find((x) => x[0] === k)) || ["", k])[1];
const oscDe = (k) => D.opciones.osc.find((x) => x[0] === k) || D.opciones.osc[0];
const TITULOS = {osc: "Oscilador", timbre: "Timbre", filtro: "Filtro", env: "Envolvente", ciclica: "Envolvente cíclica", lfo: "LFO", matriz: "Matriz de la MicroFreak", mueve: "Movimiento"};
const FORMAS = {sube: "Sube", baja: "Baja", arco: "Abre y cierra", vaiven: "Vaivén", rampa: "Sube y vuelve en el uno", cae: "Abre y cae", azar: "Azar suave"};
const MODOS = {larga: "Nota larga que sube", golpes: "Golpes que se aceleran", golpe: "Un golpe", caida: "Caída", escala: "Escalera"};
const LARGOS = [[0, "toda la zona"], [0.25, "1 tiempo"], [0.5, "½ compás"], [1, "1 compás"], [2, "2 compases"], [4, "4 compases"], [8, "8 compases"], [12, "12 compases"], [16, "16 compases"], [32, "32 compases"]];
const nivel = (a) => (a >= 95 ? "Locura total" : a >= 70 ? "Lejos" : a >= 40 ? "Normal" : a >= 20 ? "Cerca" : "Muy cerca");
const conSamples = (p) => D.opciones.de_samples.includes(p.osc);
const esFx = (p) => D.opciones.de_fx.includes(p.tipo);

function estilo() {
  if (document.getElementById("freak-css")) return;
  document.head.append(el("style", {id: "freak-css", textContent: `
.fk{display:flex;flex-direction:column;gap:10px;font-size:13px}
.fk .fk-f{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.fk .fk-g{border:1px solid #2b2744;border-radius:10px;padding:8px 10px}
.fk .fk-g>summary{cursor:pointer;display:flex;gap:8px;align-items:center;list-style-position:inside}
.fk .fk-cs{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:6px 14px;margin-top:8px}
.fk .fk-c{display:grid;grid-template-columns:88px 1fr 34px;gap:8px;align-items:center}
.fk .fk-c span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.fk .fk-c input[type=range]{width:100%;min-width:0}
.fk .fk-c select{grid-column:2/4;min-width:0}.fk output{text-align:right;font-variant-numeric:tabular-nums;opacity:.8}
.fk .sel,.fk [aria-pressed=true]{border-color:#b9a6ff;background:#2a2445}
.fk table{border-collapse:collapse}.fk td,.fk th{border:1px solid rgba(140,130,190,.25);font-weight:400;padding:2px 6px}
.fk td{padding:0}.fk td input{width:58px;background:transparent;border:0;text-align:center;color:inherit;padding:5px 0}
.fk .fk-m{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:6px 0;border-top:1px solid rgba(140,130,190,.18)}
.fk .fk-m input[type=range]{width:96px}.fk .mut{opacity:.7}.fk .mal{color:#ff9a9a}
.fk .fk-f select,.fk .fk-f input[type=text]{width:auto;max-width:260px}
.fk button{min-height:30px}.fk .fk-cand{min-height:24px;padding:0 6px}`}));
}

// ctx = {clave, pista, modo: "sinte" | "fx", cambio(patch, {ritmo}), aviso(texto, error), pintar()}
function probar(p, ctx, forzar) {
  clearTimeout(relojProbar);
  relojProbar = setTimeout(() => api("/api/microfreak/probar", {patch: p, pista: ctx.pista, forzar: !!forzar}).catch((e) => ctx.aviso(e.message, true)), forzar ? 0 : 60);
}
function poner(p, ctx, extra = {}) {
  const h = HIST[ctx.clave] = HIST[ctx.clave] || [];
  if (extra.recordar) { h.push(copia(extra.recordar)); if (h.length > 40) h.shift(); }
  ctx.cambio(p, extra);
  probar(p, ctx);
}
async function generar(p, ctx, cambios) {
  const aventura = AVENTURA[ctx.clave] ?? (p ? p.aventura : 50), tipo = cambios.tipo || (p && p.tipo) || (ctx.modo === "fx" ? "rise" : "lead");
  try {
    const mismo = p && p.tipo === tipo;
    const r = await api("/api/microfreak/generar", cambios.mutar ? {patch: p, mutar: cambios.mutar, seed: seedNueva()}
      : {tipo, seed: cambios.seed || seedNueva(), aventura, patch: mismo ? p : undefined, candados: mismo ? p.candados : [], samples: FUENTE[ctx.clave] ?? !!(p && conSamples(p))});
    poner(r.patch, ctx, {recordar: p || undefined, ritmo: r.patch.tipo === "perc" && !mismo});
  } catch (e) { ctx.aviso(e.message, true); }
}

function panel(p, ctx) {
  estilo();
  if (!datos(ctx.pintar)) return el("div", {className: "fk mut", textContent: "Cargando el módulo de la MicroFreak…"});
  const O = D.opciones, tipos = O.tipos.filter(([k]) => O.de_fx.includes(k) === (ctx.modo === "fx"));
  const boton = (txt, fn, mas = {}) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, mas));
  const sel = (valor, ops, fn, rot) => el("select", {"aria-label": rot, title: rot, onchange: (ev) => fn(ev.target.value)}, ops.map(([v, t]) => el("option", {value: v, textContent: t, selected: String(v) === String(valor)})));
  const deFabrica = (tipo) => O.fabrica.find((x) => x.tipo === tipo);
  const filaTipos = el("div", {className: "fk-f"}, tipos.map(([k, n]) => boton(n, () => {
    if (p && p.tipo === k) return;
    const x = copia(deFabrica(k)); delete x.id; delete x.fabrica;
    poner(x, ctx, {recordar: p || undefined, ritmo: k === "perc"});
  }, {"aria-pressed": p && p.tipo === k ? "true" : "false", title: `Parte del parche de fábrica de ${n}`})));
  if (!p) return el("div", {className: "fk"}, [el("span", {className: "mut", textContent: ctx.modo === "fx" ? "Elige qué quieres poner:" : "Esta secuencia suena en la MicroFreak. Elige un tipo para que Yantra maneje su sonido (las notas no cambian):"}), filaTipos, filaLibreria(null)]);

  const cambiar = (fn, extra) => { const q = copia(p); fn(q); poner(q, ctx, extra); };
  const h = HIST[ctx.clave] || [], av = AVENTURA[ctx.clave] ?? p.aventura;
  const rotAv = el("output", {textContent: nivel(av), style: {minWidth: "84px"}});
  const seedIn = el("input", {type: "text", value: p.seed || "", maxLength: 20, size: 11, "aria-label": "Seed del parche", placeholder: "a mano",
    onchange: (ev) => { const v = ev.target.value.trim(); if (v && v !== p.seed) generar(p, ctx, {seed: v}); }});
  const deSamples = FUENTE[ctx.clave] ?? conSamples(p);
  const fuente = (v) => { FUENTE[ctx.clave] = v; if (v !== conSamples(p) && p.candados.some((g) => g === "osc" || g === "timbre")) { delete FUENTE[ctx.clave]; ctx.aviso("El oscilador o el timbre tienen candado: ábrelo primero", true); return; } if (v !== conSamples(p)) generar(p, ctx, {}); else ctx.pintar(); };
  const filaSeed = el("div", {className: "fk-f"}, [
    boton("Síntesis", () => fuente(false), {"aria-pressed": deSamples ? "false" : "true", title: "El sonido sale de los osciladores de la MicroFreak"}),
    boton("Mis samples", () => fuente(true), {"aria-pressed": deSamples ? "true" : "false", title: "El sonido sale de los samples cargados en la MicroFreak, en granos (firmware 5)"}),
    boton("Otro sonido", () => generar(p, ctx, {}), {className: "p", title: "Una seed nueva para el parche. La secuencia no cambia"}),
    boton("↶", () => { const v = h.pop(); if (v) { ctx.cambio(v, {}); probar(v, ctx); } }, {disabled: !h.length, title: "Volver al parche anterior"}),
    el("label", {}, ["Seed ", seedIn]),
    el("label", {title: "Qué tan lejos sale la próxima seed. Cerca: variaciones de este parche. Locura total: cualquier cosa, sin desafinar los leads"}, ["Aventura ",
      el("input", {type: "range", min: 5, max: 100, step: 5, value: av, "aria-label": "Aventura", oninput: (ev) => { AVENTURA[ctx.clave] = +ev.target.value; rotAv.textContent = nivel(+ev.target.value); }}), rotAv]),
    boton("Mutar un poco", () => generar(p, ctx, {mutar: 20}), {title: "El mismo sonido, apenas corrido"}),
    boton("Mutar más", () => generar(p, ctx, {mutar: 55})),
    boton("Cargar en el sinte", () => { probar(p, ctx, true); ctx.aviso("Parche enviado entero a la MicroFreak"); }, {title: "Úsalo si moviste perillas en la máquina o cambiaste de preset"})]);

  function filaLibreria(q) {
    const mios = D.parches, cabe = (x) => tipos.some(([k]) => k === x.tipo);
    const ops = [["", "Librería…"], ...mios.filter(cabe).sort((a, b) => b.fav - a.fav || a.nombre.localeCompare(b.nombre)).map((x) => [x.id, `${x.fav ? "★ " : ""}${x.nombre} · ${nombreTipo(x.tipo)}`]),
      ...O.fabrica.filter(cabe).map((x) => [x.id, `${x.nombre} · de fábrica`])];
    const elegido = () => mios.find((x) => q && x.nombre === q.nombre && x.tipo === q.tipo);
    const mio = elegido();
    const refrescar = (r, txt) => { D.parches = r.parches; ctx.aviso(txt); ctx.pintar(); };
    const fallo = (e) => ctx.aviso(e.message, true);
    const nombre = el("input", {type: "text", value: (q && q.nombre) || "", maxLength: 40, size: 18, placeholder: "Nombre del parche", "aria-label": "Nombre del parche"});
    return el("div", {className: "fk-f"}, [
      sel("", ops, (v) => {
        const x = mios.find((y) => y.id === v) || O.fabrica.find((y) => y.id === v); if (!x) return;
        const n = copia(x); delete n.id; delete n.fav; delete n.fabrica;
        poner(n, ctx, {recordar: q || undefined, ritmo: n.tipo === "perc" && !(q && q.tipo === "perc")});
      }, "Cargar un parche de la librería"),
      ...(q ? [nombre,
        boton("Guardar", () => { const n = nombre.value.trim(); if (!n) return ctx.aviso("Ponle un nombre al parche", true);
          const encima = mios.find((x) => x.nombre === n && x.tipo === q.tipo);
          if (encima && !confirm(`Ya hay un parche «${n}». ¿Lo reemplazo?`)) return;
          api("/api/microfreak/guardar", {patch: q, nombre: n, id: encima ? encima.id : undefined}).then((r) => { D.parches = r.parches; ctx.cambio(Object.assign(copia(q), {nombre: n}), {}); ctx.aviso(`«${n}» guardado en la librería`); }).catch(fallo); }),
        mio ? boton(mio.fav ? "★" : "☆", () => api("/api/microfreak/guardar", {patch: mio, nombre: mio.nombre, id: mio.id, fav: !mio.fav}).then((r) => refrescar(r, mio.fav ? "Ya no es favorito" : "Marcado como favorito")).catch(fallo), {title: "Favorito"}) : null,
        mio ? boton("Borrar", () => { if (confirm(`¿Borro «${mio.nombre}» de la librería?`)) api("/api/microfreak/borrar", {id: mio.id}).then((r) => refrescar(r, "Borrado de la librería")).catch(fallo); }) : null] : [])]);
  }

  const candado = (g) => boton(p.candados.includes(g) ? "🔒" : "🔓", (ev) => { ev.preventDefault(); cambiar((q) => { q.candados = q.candados.includes(g) ? q.candados.filter((x) => x !== g) : [...q.candados, g]; }); },
    {className: "fk-cand", "aria-pressed": p.candados.includes(g) ? "true" : "false", title: `Con candado, las seeds y «Mutar» no tocan: ${TITULOS[g]}`, "aria-label": `Candado ${TITULOS[g]}`});
  const grupo = (g, hijos, abierto) => { const k = `${ctx.clave}:${g}`; return el("details", {className: "fk-g", open: ABIERTO[k] ?? !!abierto, ontoggle: (ev) => { ABIERTO[k] = ev.target.open; }},
    [el("summary", {}, [el("b", {textContent: TITULOS[g] || g}), TITULOS[g] ? candado(g) : null]), ...[].concat(hijos)]); };
  const barra = (rot, valor, fn, min = 0, max = 100) => { const o = el("output", {textContent: Math.round(valor)});
    return el("label", {className: "fk-c"}, [el("span", {textContent: rot, title: rot}), el("input", {type: "range", min, max, step: 1, value: Math.round(valor), "aria-label": rot,
      oninput: (ev) => { o.textContent = ev.target.value; }, onchange: (ev) => fn(+ev.target.value)}), o]); };
  // Mover un control también corre su movimiento, si tiene.
  const ctl = (c, rot) => barra(rot || O.params[c], p.v[c], (v) => cambiar((q) => { const d = v - q.v[c]; q.v[c] = v;
    for (const x of q.mueve) if (x.p === c) { x.de = Math.max(0, Math.min(100, x.de + d)); x.a = Math.max(0, Math.min(100, x.a + d)); } }));
  const op = (c, rot) => el("label", {className: "fk-c"}, [el("span", {textContent: rot}), sel(p.v[c], O.opciones[c].map((n, i) => [i, n]), (v) => cambiar((q) => { q.v[c] = +v; }), rot)]);
  const cs = (...x) => el("div", {className: "fk-cs"}, x);
  const osc = oscDe(p.osc), perillas = osc[2], esTabla = p.osc === "wu", esSample = conSamples(p);
  const tabla = Math.max(1, Math.min(16, Math.round(p.v.wave / 100 * 16 + 0.5)));

  const matriz = el("div", {style: {overflowX: "auto", marginTop: "8px"}}, [el("table", {}, [
    el("tr", {}, [el("th"), ...O.destinos.map(([k, n]) => el("th", {textContent: k === "wave" ? perillas[0] : k === "timbre" ? perillas[1] : n}))]),
    ...O.fuentes.map(([f, n]) => el("tr", {}, [el("th", {textContent: n, style: {textAlign: "left"}}), ...O.destinos.map(([d, dn]) => { const k = `${f}>${d}`, v = Math.round(p.m[k] || 0);
      return el("td", {style: {background: v > 0 ? `rgba(120,150,240,${0.12 + v / 180})` : v < 0 ? `rgba(226,95,94,${0.12 - v / 180})` : ""}}, [el("input", {type: "number", min: -100, max: 100, value: v, style: {opacity: v ? 1 : 0.4}, "aria-label": `${n} a ${dn}`,
        onchange: (ev) => cambiar((q) => { const x = Math.max(-100, Math.min(100, parseInt(ev.target.value) || 0)); if (x) q.m[k] = x; else delete q.m[k]; })})]); })]))])]);

  const libres = Object.keys(O.params).filter((c) => !p.mueve.some((x) => x.p === c));
  const rotulo = (c) => ({wave: perillas[0], timbre: perillas[1], shape: perillas[2]}[c] || O.params[c]);
  const movs = [...p.mueve.map((x, i) => el("div", {className: "fk-m"}, [
      el("input", {type: "checkbox", checked: x.on !== false, "aria-label": "Activo", onchange: (ev) => cambiar((q) => { q.mueve[i].on = ev.target.checked; })}),
      sel(x.p, [[x.p, rotulo(x.p)], ...libres.map((c) => [c, rotulo(c)])], (v) => cambiar((q) => { q.mueve[i].p = v; }), "Qué se mueve"),
      sel(x.forma, O.formas.map((f) => [f, FORMAS[f] || f]), (v) => cambiar((q) => { q.mueve[i].forma = v; }), "Cómo se mueve"),
      sel(x.compases, LARGOS.some(([n]) => n === x.compases) ? LARGOS : [...LARGOS, [x.compases, `${x.compases} compases`]], (v) => cambiar((q) => { q.mueve[i].compases = +v; }), "En cuánto da una vuelta"),
      ...[["de", "de"], ["a", "a"]].map(([k, n]) => { const o = el("output", {textContent: Math.round(x[k])}); return el("label", {}, [n + " ", el("input", {type: "range", min: 0, max: 100, value: Math.round(x[k]), "aria-label": `${n} (${rotulo(x.p)})`,
        oninput: (ev) => { o.textContent = ev.target.value; }, onchange: (ev) => cambiar((q) => { q.mueve[i][k] = +ev.target.value; })}), o]); }),
      boton("×", () => cambiar((q) => { q.mueve.splice(i, 1); }), {title: "Quitar"})])),
    boton("+ Movimiento", () => cambiar((q) => { const c = libres.includes("cut") ? "cut" : libres[0]; q.mueve.push({p: c, de: q.v[c], a: Math.min(100, q.v[c] + 25), forma: "arco", compases: esFx(q) ? 0 : 4, on: true}); }), {disabled: p.mueve.length >= 6})];

  const propios = [];
  if (p.tipo === "perc") {
    const R = (k, v) => cambiar((q) => { q.ritmo[k] = v; }, {ritmo: true});
    propios.push(el("div", {className: "fk-g"}, [el("b", {textContent: "Ritmo"}), el("div", {className: "fk-f", style: {marginTop: "8px"}}, [
      boton("Otro ritmo", () => R("seed", seedNueva()), {className: "p"}), boton("El del ácido 3", () => R("seed", "ACIDO-3"), {"aria-pressed": p.ritmo.seed === "ACIDO-3" ? "true" : "false"}),
      el("label", {}, ["Seed ", el("input", {type: "text", value: p.ritmo.seed, size: 10, maxLength: 20, "aria-label": "Seed del ritmo", onchange: (ev) => R("seed", ev.target.value.trim() || "ACIDO-3")})]),
      el("label", {title: "Remata los compases 4, 8…"}, [el("input", {type: "checkbox", checked: p.ritmo.cierre !== false, onchange: (ev) => R("cierre", ev.target.checked)}), " Cierre cada 4"]),
      el("label", {title: "Toca menos donde ya suenan la caja y los hats fuertes (no vale para el del ácido 3)"}, [el("input", {type: "checkbox", checked: p.ritmo.escucha !== false, onchange: (ev) => R("escucha", ev.target.checked)}), " Escucha el beat"])]),
      cs(barra("Densidad", p.ritmo.densidad, (v) => R("densidad", v), 10), barra("Melodía", p.ritmo.melodia, (v) => R("melodia", v)))]),
      grupo("Golpes", [el("div", {className: "mut", textContent: "Cuánto cambian el acento y la nota fantasma respecto del golpe normal."}),
        ...["acento", "fantasma"].map((g) => el("div", {}, [el("b", {textContent: g === "acento" ? "Acento" : "Fantasma"}), cs(...["cut", "timbre", "dec"].map((c) => barra(rotulo(c), p.golpes[g][c], (v) => cambiar((q) => { q.golpes[g][c] = v; }), -60, 60)))]))]));
  }
  if (esFx(p)) propios.push(el("div", {className: "fk-g"}, [el("b", {textContent: "Qué toca"}), el("div", {className: "fk-f", style: {marginTop: "8px"}}, [
      sel(p.fx.modo, O.modos_fx.map((m) => [m, MODOS[m] || m]), (v) => cambiar((q) => { q.fx.modo = v; }), "Qué toca"),
      el("label", {}, ["Octava ", sel(p.fx.octava, [1, 2, 3, 4, 5, 6].map((n) => [n, n]), (v) => cambiar((q) => { q.fx.octava = +v; }), "Octava")]),
      el("label", {}, ["Sube ", sel(p.fx.sube, [...new Set([0, 5, 7, 12, 19, 24, 36, p.fx.sube])].sort((a, b) => a - b).map((n) => [n, n ? `${n} semitonos` : "nada"]), (v) => cambiar((q) => { q.fx.sube = +v; }), "Cuánto sube")]),
      el("label", {title: "Silencio justo antes del cambio de escena"}, ["Calla al final ", sel(p.fx.corte, [...new Set([0, 1, 2, 4, 8, p.fx.corte])].sort((a, b) => a - b).map((n) => [n, n ? `${n} paso${n > 1 ? "s" : ""}` : "no"]), (v) => cambiar((q) => { q.fx.corte = +v; }), "Calla al final")])])]));
  const pn = Object.entries(p.por_nota || {});
  if (p.tipo === "acido") propios.push(grupo("Cambia en cada nota", [el("div", {className: "mut", textContent: "Cada nota toma un valor distinto dentro de su rango, siempre el mismo para la misma seed. Es lo que hace retorcerse a los ácidos."}),
    ...["wave", "timbre", "shape"].map((c) => { const x = (p.por_nota || {})[c]; return el("div", {className: "fk-m"}, [
      el("label", {}, [el("input", {type: "checkbox", checked: !!x, onchange: (ev) => cambiar((q) => { q.por_nota = q.por_nota || {}; if (ev.target.checked) q.por_nota[c] = [10, 60]; else delete q.por_nota[c]; })}), " " + rotulo(c)]),
      ...(x ? [0, 1].map((i) => el("label", {}, [i ? "hasta " : "desde ", el("input", {type: "range", min: 0, max: 100, value: x[i], "aria-label": `${rotulo(c)} ${i ? "hasta" : "desde"}`, onchange: (ev) => cambiar((q) => { q.por_nota[c][i] = +ev.target.value; })})])) : [])]); })], pn.length));

  const est = D.estado || {}, via = D.ajustes.via;
  const pie = el("div", {className: "fk-f mut"}, [
    el("span", {className: est.error ? "mal" : "", textContent: est.error ? `MicroFreak: ${est.error}` : "Se envía a la MicroFreak por USB."}),
    el("label", {title: "SysEx mueve todo, también la matriz (necesita el USB). CC es el respaldo: sin matriz"}, ["Envío ", sel(via, [["sysex", "SysEx (USB)"], ["cc", "Solo CC (respaldo)"]],
      (v) => api("/api/microfreak/ajustes", {via: v}).then((r) => { D.ajustes = r.ajustes; D.estado = r.estado; probar(p, ctx, true); ctx.pintar(); }).catch((e) => ctx.aviso(e.message, true)), "Cómo se envía")]),
    boton("Revisar conexión", () => api("/api/microfreak").then((d) => { D = d; ctx.aviso(d.estado.error ? d.estado.error : d.estado.conectada ? `MicroFreak conectada${d.estado.puerto ? ": " + d.estado.puerto : ""}` : "Todavía no se le ha enviado nada: aprieta «Cargar en el sinte»", !!d.estado.error); ctx.pintar(); }).catch((e) => ctx.aviso(e.message, true)))]);
  return el("div", {className: "fk"}, [filaTipos, filaSeed, filaLibreria(p), ...propios,
    grupo("osc", cs(el("label", {className: "fk-c"}, [el("span", {textContent: "Oscilador"}), sel(p.osc, O.osc.map(([k, n]) => [k, n]), (v) => { FUENTE[ctx.clave] = O.de_samples.includes(v); cambiar((q) => { q.osc = v; if (O.de_samples.includes(v)) q.smp = q.smp || 1; else delete q.smp; }); }, "Oscilador")]),
      esSample ? el("label", {className: "fk-c"}, [el("span", {textContent: "Sample"}), sel(p.smp, Array.from({length: O.lugares}, (_, i) => [i + 1, `${i + 1} · ${O.samples[i] || "lugar " + (i + 1)}`]), (v) => cambiar((q) => { q.smp = +v; }), "Sample")]) : null,
      esTabla ? el("label", {className: "fk-c"}, [el("span", {textContent: "Tabla"}), sel(tabla, Array.from({length: 16}, (_, i) => [i + 1, `Lugar ${i + 1}`]), (v) => cambiar((q) => { q.v.wave = (+v - 0.5) / 16 * 100; for (const x of q.mueve) if (x.p === "wave") x.on = false; }), "Tabla")]) : null), true),
    grupo("timbre", cs(esTabla ? null : ctl("wave", perillas[0]), ctl("timbre", perillas[1]), ctl("shape", perillas[2])), true),
    grupo("filtro", cs(op("filtro", "Tipo"), ctl("cut"), ctl("reso")), true),
    grupo("mueve", movs, true),
    grupo("env", cs(ctl("atk"), ctl("dec"), ctl("sus"), ctl("glide"))),
    grupo("ciclica", cs(op("egmode", "Modo"), ctl("rise", "Subida"), ctl("fall", "Bajada"), ctl("hold", "Hold"), ctl("amount", "Cantidad"))),
    grupo("lfo", cs(op("lfoshape", "Forma"), ctl("lforate", "Velocidad"))),
    grupo("matriz", matriz), pie]);
}
return {panel, datos, api, lista: () => (D ? [...D.opciones.fabrica, ...D.parches] : []), probar, seedNueva, fabrica: (tipo) => { const x = D && D.opciones.fabrica.find((y) => y.tipo === tipo); if (!x) return null; const n = copia(x); delete n.id; delete n.fabrica; return n; }, nombreTipo: (k) => (D ? nombreTipo(k) : k)};
})();
