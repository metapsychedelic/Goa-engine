// El módulo de la FM-1 (Shrub): el sonido de una secuencia. Presets, azar con seed, candados, controles y librería. Solo
// dibuja y cambia el parche; lo que suena lo arma goa/shrub_modulo.py.
const Fm1 = (() => {
let D = null, pidiendo = null, reloj = null;
const HIST = {}, ABIERTO = {}, AVENTURA = {}, MACRO = {};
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
function datos(listo) {
  if (D) return D;
  if (!pidiendo) pidiendo = api("/api/fm1").then((d) => { D = d; }).catch(() => { pidiendo = null; });
  pidiendo.then(() => D && listo && listo());
  return null;
}
const seedNueva = () => Array.from({length: 6}, () => "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"[Math.floor(Math.random() * 32)]).join("");
const nombreTipo = (k) => (D.opciones.tipos.find((x) => x[0] === k) || ["", k])[1];
const nivel = (a) => (a > 85 ? "Muy lejos" : a > 65 ? "Lejos" : a > 35 ? "Normal" : "Cerca");
const limpio = (x) => { const n = copia(x); delete n.id; delete n.fav; return n; };

function estilo() {
  if (document.getElementById("fm1-css")) return;
  document.head.append(el("style", {id: "fm1-css", textContent: `
.fm{display:flex;flex-direction:column;gap:10px;font-size:13px}
.fm .fm-f{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.fm .fm-f label{display:flex;gap:6px;align-items:center}
.fm .fm-g{border:1px solid #2b2744;border-radius:10px;padding:8px 10px}
.fm .fm-g>summary{cursor:pointer;display:flex;gap:8px;align-items:center}
.fm .fm-cs{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:6px 14px;margin-top:8px}
.fm .fm-c{display:grid;grid-template-columns:112px 1fr 34px;gap:8px;align-items:center}
.fm .fm-c span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.fm input[type=range]{min-width:0}.fm .fm-c input{width:100%}
.fm .fm-c select{grid-column:2/4;min-width:0}.fm output{text-align:right;font-variant-numeric:tabular-nums;opacity:.8}
.fm [aria-pressed=true]{border-color:#b9a6ff;background:#2a2445}.fm .mut{opacity:.7}
.fm .fm-f select,.fm .fm-f input[type=text]{width:auto;max-width:270px}.fm button{min-height:30px}.fm .fm-cand{min-height:24px;padding:0 6px}`}));
}

// ctx = {clave, pista, cambio(parche), aviso(texto, error), pintar()}
function probar(p, ctx, mas = {}) {
  clearTimeout(reloj);
  reloj = setTimeout(() => api("/api/fm1/probar", Object.assign({patch: p, pista: ctx.pista}, mas)).catch((e) => ctx.aviso(e.message, true)), mas.forzar || mas.toca ? 0 : 60);
}
function poner(p, ctx, antes) {
  const h = HIST[ctx.clave] = HIST[ctx.clave] || [];
  if (antes) { h.push(copia(antes)); if (h.length > 40) h.shift(); }
  MACRO[ctx.clave] = 0;
  ctx.cambio(p); probar(p, ctx);
}
async function generar(p, ctx, c) {
  const tipo = (p && p.tipo) || "lead", aventura = AVENTURA[ctx.clave] ?? (p && p.seed ? p.aventura : 50);
  try {
    const r = await api("/api/fm1/generar", c.mutar ? {patch: p, mutar: c.mutar, seed: seedNueva()} : {tipo, seed: c.seed || seedNueva(), aventura, patch: p || undefined, candados: p ? p.candados : []});
    poner(r.patch, ctx, p);
  } catch (e) { ctx.aviso(e.message, true); }
}

function panel(p, ctx) {
  estilo();
  if (!datos(ctx.pintar)) return el("div", {className: "fm mut", textContent: "Cargando el módulo de la FM-1…"});
  const O = D.opciones, boton = (txt, fn, mas = {}) => el("button", Object.assign({type: "button", textContent: txt, onclick: fn}, mas));
  const sel = (valor, ops, fn, rot) => el("select", {"aria-label": rot, title: rot, onchange: (ev) => fn(ev.target.value)}, ops.map(([v, t]) => el("option", {value: v, textContent: t, selected: String(v) === String(valor)})));
  const mios = (t) => D.parches.filter((x) => x.tipo === t).sort((a, b) => b.fav - a.fav || a.nombre.localeCompare(b.nombre)), deFabrica = (t) => O.fabrica.filter((x) => x.tipo === t);
  const filaTipos = el("div", {className: "fm-f"}, O.tipos.map(([k, n]) => boton(n, () => { if (!p || p.tipo !== k) poner(limpio(deFabrica(k)[0]), ctx, p); }, {"aria-pressed": p && p.tipo === k ? "true" : "false", title: `Presets de ${n}`})));
  if (!p) return el("div", {className: "fm"}, [el("span", {className: "mut", textContent: "Esta secuencia suena en la FM-1. Elige un tipo para que Yantra ponga su sonido (las notas no cambian):"}), filaTipos, tablas()]);

  const cambiar = (fn) => { const q = copia(p); fn(q); poner(q, ctx, p); };
  const h = HIST[ctx.clave] || [], av = AVENTURA[ctx.clave] ?? (p.seed ? p.aventura : 50);
  // ---- Librería: se recorre con ‹ › ----
  const todos = [...mios(p.tipo), ...deFabrica(p.tipo)], va = todos.findIndex((x) => x.nombre && x.nombre === p.nombre), pasa = (d) => poner(limpio(todos[va < 0 ? (d > 0 ? 0 : todos.length - 1) : (va + d + todos.length) % todos.length]), ctx, p);
  const mio = D.parches.find((x) => x.nombre === p.nombre && x.tipo === p.tipo), fallo = (e) => ctx.aviso(e.message, true);
  const nombre = el("input", {type: "text", value: p.nombre || "", maxLength: 40, size: 18, placeholder: "Nombre para guardarlo", "aria-label": "Nombre del parche"});
  const libreria = el("div", {className: "fm-f"}, [
    boton("‹", () => pasa(-1), {title: "Preset anterior", "aria-label": "Preset anterior"}),
    sel(va < 0 ? "" : todos[va].id, [["", va < 0 ? "Elige un preset…" : "—"], ...todos.map((x) => [x.id, `${x.fav ? "★ " : ""}${x.nombre}${/^f\d+$/.test(x.id) ? "" : " · mío"}`])], (v) => { const x = todos.find((y) => y.id === v); if (x) poner(limpio(x), ctx, p); }, "Preset"),
    boton("›", () => pasa(1), {title: "Preset siguiente", "aria-label": "Preset siguiente"}),
    boton("▶ Tocar", () => probar(p, ctx, {toca: true}), {title: "Una frase corta con el tema detenido"}),
    nombre,
    boton("Guardar", () => { const n = nombre.value.trim(); if (!n) return ctx.aviso("Ponle un nombre al parche", true);
      if (deFabrica(p.tipo).some((x) => x.nombre === n)) return ctx.aviso("Ese nombre es de un preset de Yantra: ponle otro", true);
      const encima = D.parches.find((x) => x.nombre === n && x.tipo === p.tipo); if (encima && !confirm(`Ya hay un parche «${n}». ¿Lo reemplazo?`)) return;
      api("/api/fm1/guardar", {patch: p, nombre: n, id: encima ? encima.id : undefined}).then((r) => { D.parches = r.parches; ctx.cambio(Object.assign(copia(p), {nombre: n})); ctx.aviso(`«${n}» guardado en la librería`); }).catch(fallo); }),
    mio ? boton(mio.fav ? "★" : "☆", () => api("/api/fm1/guardar", {patch: mio, nombre: mio.nombre, id: mio.id, fav: !mio.fav}).then((r) => { D.parches = r.parches; ctx.pintar(); }).catch(fallo), {title: "Favorito", "aria-label": "Favorito"}) : null,
    mio ? boton("Borrar", () => { if (confirm(`¿Borro «${mio.nombre}» de la librería?`)) api("/api/fm1/borrar", {id: mio.id}).then((r) => { D.parches = r.parches; ctx.aviso("Borrado de la librería"); ctx.pintar(); }).catch(fallo); }) : null]);
  // ---- Azar ----
  const rotAv = el("output", {textContent: nivel(av), style: {minWidth: "72px"}});
  const azar = el("div", {className: "fm-f"}, [
    boton("Otro sonido", () => generar(p, ctx, {}), {className: "p", title: "Uno nuevo al azar, desde cero. La secuencia no cambia"}),
    boton("↶", () => { const v = h.pop(); if (v) { ctx.cambio(v); probar(v, ctx); } }, {disabled: !h.length, title: "Volver al anterior", "aria-label": "Volver al anterior"}),
    el("label", {}, ["Seed ", el("input", {type: "text", value: p.seed || "", maxLength: 20, size: 9, "aria-label": "Seed del parche", placeholder: "a mano", onchange: (ev) => { const v = ev.target.value.trim(); if (v && v !== p.seed) generar(p, ctx, {seed: v}); }})]),
    el("label", {title: "Cuánto se mueve el próximo, y arriba del todo, tablas y warps raros"}, ["Aventura ", el("input", {type: "range", min: 0, max: 100, step: 5, value: av, "aria-label": "Aventura", oninput: (ev) => { AVENTURA[ctx.clave] = +ev.target.value; rotAv.textContent = nivel(+ev.target.value); }}), rotAv]),
    boton("Mutar un poco", () => generar(p, ctx, {mutar: 25}), {title: "El mismo sonido, apenas corrido"}), boton("Mutar más", () => generar(p, ctx, {mutar: 70}))]);
  // ---- La macro, en vivo ----
  const mac = el("output", {textContent: MACRO[ctx.clave] || 0});
  const vivo = el("div", {className: "fm-f"}, [el("label", {title: "Mueve la Macro 1 de la FM-1 (CC 16), sin guardarla. Para dejarla en el tema: página Curvas o Modulación, «Macro 1»"}, [el("b", {textContent: "Abrir filtro "}),
    el("input", {type: "range", min: 0, max: 127, value: MACRO[ctx.clave] || 0, "aria-label": "Abrir filtro (Macro 1)", style: {width: "220px"}, oninput: (ev) => { MACRO[ctx.clave] = +ev.target.value; mac.textContent = ev.target.value; api("/api/estudio/midi", {pista: ctx.pista, cc: 16, valor: +ev.target.value}).catch(() => {}); }}), mac]), el("span", {className: "mut", textContent: "Macro 1, para probar en vivo"})]);
  // ---- Controles ----
  const val = (k) => p.v[k] ?? O.parte[k], i100 = (x) => Math.round(x * 100);
  const barra = (rot, v, min, max, fn) => { const o = el("output", {textContent: v}); return el("label", {className: "fm-c"}, [el("span", {textContent: rot, title: rot}), el("input", {type: "range", min, max, value: v, "aria-label": rot, oninput: (ev) => { o.textContent = ev.target.value; }, onchange: (ev) => fn(+ev.target.value)}), o]); };
  const control = ([k, rot]) => {
    if (O.listas[k]) { const v = val(k), suelto = typeof v === "number", ops = O.listas[k].map((x) => [x, O.propias.includes(x) ? `${x} (tuya)` : x]);
      if (suelto) ops.unshift(["", "Suelto"]); else if (!O.listas[k].includes(v)) ops.unshift([v, `${v} (no está cargada)`]);
      return el("label", {className: "fm-c"}, [el("span", {textContent: rot}), sel(suelto ? "" : v, ops, (x) => x && cambiar((q) => { q.v[k] = x; if (/^l\d$/.test(k)) q.v[k + "_bpm"] = 1; }), rot)]); }
    if (O.enteros[k]) return barra(rot, val(k), O.enteros[k][0], O.enteros[k][1], (x) => cambiar((q) => { q.v[k] = x; }));
    if (k === "env2") return barra(rot, Math.round((val(k) - .5) * 200), -100, 100, (x) => cambiar((q) => { q.v[k] = .5 + x / 200; }));
    return barra(rot, i100(val(k)), 0, 100, (x) => cambiar((q) => { q.v[k] = x / 100; }));
  };
  const macro = p.mods.find((m) => m[0] === "MACRO 1" && m[1] === "CUTOFF");
  const grupo = (g) => { const k = `${ctx.clave}:${g}`, on = p.candados.includes(g);
    return el("details", {className: "fm-g", open: ABIERTO[k] ?? g === "filtro", ontoggle: (ev) => { ABIERTO[k] = ev.target.open; }}, [
      el("summary", {}, [el("b", {textContent: O.grupos[g]}), boton(on ? "🔒" : "🔓", (ev) => { ev.preventDefault(); const q = copia(p); q.candados = on ? q.candados.filter((x) => x !== g) : [...q.candados, g]; ctx.cambio(q); }, {className: "fm-cand", "aria-pressed": String(on), title: "Con candado, «Otro sonido» y «Mutar» no lo tocan", "aria-label": `Candado ${O.grupos[g]}`})]),
      g === "fx" ? el("div", {className: "mut", textContent: "Suenan solo si el preset de base de la FM-1 trae puestos esos efectos."}) : null,
      el("div", {className: "fm-cs"}, [...O.controles[g].map(control), g === "filtro" && macro ? barra("Macro 1 abre", i100(macro[2]), 0, 100, (x) => cambiar((q) => { q.mods.find((m) => m[0] === "MACRO 1" && m[1] === "CUTOFF")[2] = x / 100; })) : null])]); };

  function tablas() {
    const arch = el("input", {type: "file", accept: ".shrubbank", hidden: true, onchange: async (ev) => { const f = ev.target.files[0]; if (!f) return;
      try { const r = await api("/api/fm1/tablas", {banco: JSON.parse(await f.text())}); D.opciones = r.opciones; ctx.aviso(`${r.opciones.propias.length} tablas tuyas: «${f.name}»`); ctx.pintar(); } catch (e) { ctx.aviso(e instanceof SyntaxError ? "Ese archivo no es un banco de Shrub" : e.message, true); } }});
    return el("div", {className: "fm-f mut"}, [el("span", {textContent: O.propias.length ? `Con ${O.propias.length} tablas tuyas.` : "Si la FM-1 tiene tablas cargadas por ti, elige ese banco: si no, suenan otras."}),
      boton(O.propias.length ? "Cambiar de banco" : "Elegir mi banco", () => arch.click()), arch,
      O.propias.length ? boton("Sin tablas mías", () => api("/api/fm1/tablas", {quitar: true}).then((r) => { D.opciones = r.opciones; ctx.pintar(); }).catch((e) => ctx.aviso(e.message, true))) : null,
      el("label", {title: "Un preset de la FM-1 con distorsión, phaser, chorus, delay y reverb puestos. Yantra lo elige antes de mandar el parche entero"}, ["Preset de base ", sel(D.ajustes.base, [[0, "El que esté puesto"], ...Array.from({length: 128}, (_, i) => [i + 1, i + 1])], (v) => api("/api/fm1/base", {base: +v}).then((r) => { D.ajustes = r.ajustes; if (p) probar(p, ctx, {forzar: true}); }).catch((e) => ctx.aviso(e.message, true)), "Preset de base")]),
      p ? boton("Mandar entero", () => { probar(p, ctx, {forzar: true}); ctx.aviso("Parche enviado entero a la FM-1"); }, {title: "Si moviste perillas en la máquina o cambiaste de preset"}) : null]);
  }
  return el("div", {className: "fm"}, [filaTipos, libreria, azar, vivo, grupo("filtro"), ...["osc", "env", "mueve", "fx"].map(grupo), tablas()]);
}
return {panel, datos, probar, lista: () => (D ? [...D.opciones.fabrica, ...D.parches] : [])};
})();
