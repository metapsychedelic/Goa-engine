// --- Ideas: el tema como lienzo ---
// Una grilla: las partes del tema en columnas y las secuencias en filas. Tocas una celda, Yantra
// salta a esa parte (y la repite mientras trabajas) y abajo aparece su hoja: suena o calla,
// velocidad, «Otra» (busca una seed que le quede a esa parte), ↶, ★ y «Llevar a todo el tema».
// «Toda la parte» busca para todas las secuencias que suenan ahí a la vez (la Formación).
// Quién suena en cada parte lo decides tú: Yantra nunca prende ni apaga nada por su cuenta.

const CLAVES_IDEA = ["seed", "ancla", "pulso", "densidad", "gate", "largas"];
const COLOR_PERFIL = {
  intro: ["#1C2D35", "#B6F1FF"], groove: ["#2A2350", "#D8CCFF"], drop: ["#3A1F2E", "#F5C2D6"],
  break: ["#22252E", "#C9C5DD"], climax: ["#3A2A12", "#F8D9A4"],
};
const VEL_CORTA = {1: "", 2: "½", 4: "¼", 8: "⅛"};

// Estado en este teléfono.
const ideas = {
  sel: (() => { try { return JSON.parse(leerLocal("ideas_sel", "null")); } catch (e) { return null; } })(),   // {j, i, modo: "sec"|"parte"}
  misIdeas: false,
  ocupado: false,
  ultimaParte: undefined,
};
const leerJSON = (k, d) => { try { return JSON.parse(leerLocal(k, "")) ?? d; } catch (e) { return d; } };
const escribirJSON = (k, v) => escribirLocal(k, JSON.stringify(v));
const celdaClave = (j, i) => `${j}:${(cfg.secuencia[i] || {}).nombre || i}`;
const fijas = () => new Set(leerJSON("ideas_fijas", []));
const velFijas = () => new Set(leerJSON("ideas_vel", []));
const repetir = () => leerLocal("ideas_repetir", "1") === "1";
function alternar(clave, valor) {
  const s = new Set(leerJSON(clave, []));
  s.has(valor) ? s.delete(valor) : s.add(valor);
  escribirJSON(clave, [...s]);
}
const tomar = (o) => Object.fromEntries(CLAVES_IDEA.filter((k) => k in o).map((k) => [k, o[k]]));

function abrirIdeas(i) {
  const c = ultimoEstado && ultimoEstado.cancion;
  ideas.sel = {j: c && c.parte != null ? c.parte : 0, i, modo: "sec"};
  escribirJSON("ideas_sel", ideas.sel);
  mostrar("ideas"); renderIdeas();
}

function datosEscena(j) {
  const p = (cfg.parte || [])[j];
  if (!p || p.escena < 0 || !cfg.escena[p.escena]) return null;
  try { return JSON.parse(cfg.escena[p.escena].datos || "{}"); } catch (e) { return null; }
}
function suena(j) {
  // ¿Lo que se edita ahora es esa parte? Canción: la parte que suena. Libre: la escena que editas.
  const d = ultimoEstado || {};
  if (d.cancion) return d.cancion.parte === j;
  const p = (cfg.parte || [])[j];
  return !!(p && p.escena >= 0 && d.editando && d.editando.escena === p.escena);
}
function secDe(j, i) {
  if (suena(j)) return cfg.secuencia[i];
  const d = datosEscena(j);
  if (!d) return null;   // la parte no tiene escena: sigue lo que suena
  return (d.secuencia || [])[i] || {activa: false};
}

// Ir a una parte para trabajarla: le asegura escena propia y salta (en canción, la repite).
async function irAParte(j) {
  if (ideas.ocupado) return;
  ideas.ocupado = true; renderIdeas();
  try {
    await enviarPendiente();
    await api("/api/parte/escena", {indice: j});
    if (cfg.cancion && cfg.cancion.activa) {
      if (repetir()) {
        if (leerLocal("ideas_loop_prev", "") === "") {
          const c = cfg.cancion;
          escribirJSON("ideas_loop_prev", c.loop_desde >= 0 ? [c.loop_desde, c.loop_hasta] : null);
        }
        await api("/api/cancion", {loop: [j, j], saltar: j});
      } else {
        await api("/api/cancion", {saltar: j});
      }
    } else {
      await api("/api/parte/escuchar", {indice: j});
    }
    await recargar(true); await estado();
  } catch (e) { aviso(e.message || "No pude ir a esa parte", true); }
  ideas.ocupado = false; renderIdeas();
}
async function cambiarRepetir() {
  const nuevo = !repetir();
  escribirLocal("ideas_repetir", nuevo ? "1" : "0");
  if (!(cfg.cancion && cfg.cancion.activa)) { renderIdeas(); return; }
  try {
    if (nuevo && ideas.sel) await irAParte(ideas.sel.j);
    else {
      const prev = leerJSON("ideas_loop_prev", null);
      escribirLocal("ideas_loop_prev", "");
      await enviarPendiente();
      await api("/api/cancion", {loop: prev});
      await recargar(true);
      aviso("Sigue el tema");
    }
  } catch (e) { aviso(e.message, true); }
  renderIdeas();
}

function elegirCelda(j, i, modo) {
  ideas.sel = {j, i: i ?? (ideas.sel ? ideas.sel.i : 0), modo: modo || (ideas.sel ? ideas.sel.modo : "sec")};
  ideas.misIdeas = false;
  escribirJSON("ideas_sel", ideas.sel);
  if (!suena(j)) irAParte(j); else renderIdeas();
}

function renderIdeas() { sinSaltos(renderIdeasAhora); }
function renderIdeasAhora() {
  const caja = $("ideas_caja");
  if (!caja || !cfg) return;
  const partes = cfg.parte || [];
  const secs = cfg.secuencia || [];
  if (!partes.length || !secs.length) {
    caja.replaceChildren(el("div", {className: "card"}, [
      el("h2", {textContent: "Ideas"}),
      el("p", {className: "mut", textContent: !partes.length
        ? "Este tema todavía no tiene partes. Carga una plantilla o arma las partes en Tema, y aquí aparece la grilla del tema."
        : "Todavía no hay secuencias: agrega una en Motores."}),
      el("button", {type: "button", textContent: !partes.length ? "Ir a Tema" : "Ir a Motores",
        onclick: () => { mostrar(!partes.length ? "cancion" : "motores"); render(); }})]));
    return;
  }
  if (ideas.sel && (ideas.sel.j >= partes.length || ideas.sel.i >= secs.length)) ideas.sel = null;
  caja.replaceChildren(grillaIdeas(partes, secs), hojaIdeas(partes, secs));
  const s = caja.querySelector(".ideas-celda.sel, .ideas-col.sel");
  if (s) s.scrollIntoView({block: "nearest", inline: "center"});
}

function cabeceraIdeas() {
  const c = ultimoEstado && ultimoEstado.cancion;
  const parte = c && c.parte != null ? cfg.parte[c.parte] : null;
  const conCancion = !!(cfg.cancion && cfg.cancion.activa);
  return el("div", {style: "display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap"}, [
    el("span", {className: "mut", style: "font-size:13px", textContent: "Toca una celda para trabajarla, o el nombre de una parte para todas juntas"}),
    conCancion ? el("button", {type: "button", "aria-pressed": repetir() ? "true" : "false", onclick: cambiarRepetir,
      className: repetir() ? "prim" : "",
      textContent: repetir() ? `↻ Repitiendo ${parte ? parte.nombre : "la parte"}` : "→ Sigue el tema"}) : null,
  ].filter(Boolean));
}

function grillaIdeas(partes, secs) {
  const sel = ideas.sel, fj = fijas();
  const c = ultimoEstado && ultimoEstado.cancion;
  const cols = `44px repeat(${partes.length}, 72px)`;
  const filas = [];
  const fijo = "position:sticky;left:0;z-index:2;background:var(--card);box-shadow:6px 0 6px -4px rgba(0,0,0,.6);padding-left:4px";
  filas.push(el("div", {style: fijo}, []));   // esquina
  partes.forEach((p, j) => {
    const marca = sel && sel.modo === "parte" && sel.j === j;
    filas.push(el("button", {type: "button", className: "ideas-col" + (marca ? " sel" : ""),
      "aria-label": `Toda la parte ${p.nombre}`, onclick: () => elegirCelda(j, null, "parte"),
      style: `font-size:11px;line-height:1.2;padding:4px 2px;border-radius:8px;border:${marca ? "2px solid #F2B866" : "1px solid transparent"};background:${marca ? "#F2B866" : "none"};color:${marca ? "#0B0A14" : (c && c.parte === j ? "#F2B866" : "var(--txt2)")};font-weight:${c && c.parte === j ? 700 : 500};min-height:40px`,
      textContent: (c && c.parte === j ? "♪ " : "") + p.nombre}));
  });
  secs.forEach((s, i) => {
    filas.push(el("div", {style: `font-size:13px;font-weight:600;display:flex;align-items:center;${fijo}`}, [s.nombre]));
    partes.forEach((p, j) => {
      const x = secDe(j, i);
      const perfil = adivinarPerfil(p);
      const [fondo, tinta] = COLOR_PERFIL[perfil] || COLOR_PERFIL.groove;
      const calla = x && !x.activa;
      const marcada = sel && sel.modo === "sec" && sel.j === j && sel.i === i;
      const nombre = (PERFILES_APP || []).find((q) => q.id === perfil);
      const texto = !x ? "sigue" : calla ? "calla" : (nombre ? nombre.nombre : perfil) + (VEL_CORTA[x.pulso] ? " " + VEL_CORTA[x.pulso] : "");
      filas.push(el("button", {type: "button", className: "ideas-celda" + (marcada ? " sel" : ""),
        "aria-label": `${s.nombre} en ${p.nombre}: ${texto}`, onclick: () => elegirCelda(j, i, "sec"),
        style: `height:56px;border-radius:10px;font-size:12px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;`
          + (calla || !x ? `background:none;border:1px dashed var(--line2);color:var(--txt3)` : `background:${fondo};border:none;color:${tinta}`)
          + (marcada ? ";outline:3px solid #F2B866;outline-offset:1px" : "")},
        [el("span", {textContent: texto}), fj.has(celdaClave(j, i)) ? el("span", {style: "font-size:10px;opacity:.8", textContent: "fija"}) : null]));
    });
  });
  const grilla = el("div", {className: "ideas-grilla", style: `display:grid;grid-template-columns:${cols};gap:6px;align-items:stretch;min-width:max-content`}, filas);
  return el("div", {className: "card", "data-ancla": "ideas-grilla", style: "display:flex;flex-direction:column;gap:10px"}, [
    cabeceraIdeas(),
    el("div", {style: "overflow-x:auto;padding:4px 0 8px;-webkit-overflow-scrolling:touch"}, [grilla]),
    el("div", {style: "display:flex;gap:8px;flex-wrap:wrap;align-items:center"}, [
      el("button", {type: "button", textContent: "+ Sumar instrumento", onclick: sumarInstrumento}),
      typeof hojaMapas === "function" ? el("button", {type: "button", textContent: "Mapa (armonía)…", onclick: () => hojaMapas()}) : null,
      el("span", {className: "mut", style: "font-size:12px", textContent: partes.length > 4 ? "desliza → " + partes.length + " partes" : ""})].filter(Boolean)),
  ]);
}

function hojaIdeas(partes, secs) {
  const sel = ideas.sel;
  const hoja = el("div", {className: "card", "data-ancla": "ideas-hoja", style: "display:flex;flex-direction:column;gap:12px"});
  if (!sel) {
    hoja.append(el("p", {className: "mut", textContent: "Toca una celda (una secuencia en una parte) para buscarle ideas, o el nombre de una parte para trabajar todas las secuencias de esa parte juntas."}));
    return hoja;
  }
  const p = partes[sel.j];
  const modoParte = sel.modo === "parte";
  const s = secs[sel.i];
  const fija = fijas().has(celdaClave(sel.j, sel.i));
  hoja.append(el("div", {style: "display:flex;justify-content:space-between;align-items:center;gap:8px"}, [
    el("div", {style: "display:flex;flex-direction:column;gap:2px"}, [
      el("b", {style: "font-size:17px", textContent: modoParte ? `${p.nombre} · toda la parte` : `${s.nombre} · ${p.nombre}`}),
      el("span", {className: "mut", style: "font-size:12px", textContent: armoniaDeParte(p)})]),
    modoParte ? null : el("button", {type: "button", "aria-pressed": fija ? "true" : "false", className: fija ? "prim" : "",
      textContent: fija ? "Fijada" : "Fijar", title: "Una celda fijada no la cambia «Llevar a todo el tema»",
      onclick: () => { alternar("ideas_fijas", celdaClave(sel.j, sel.i)); renderIdeas(); }}),
  ].filter(Boolean)));
  if (!suena(sel.j)) {
    hoja.append(
      el("p", {className: "mut", textContent: ideas.ocupado ? `Yendo a ${p.nombre}… (entra en el próximo compás)` : `Para trabajarla, Yantra va a ${p.nombre}${repetir() && cfg.cancion && cfg.cancion.activa ? " y la repite" : ""}.`}),
      el("button", {type: "button", className: "prim", disabled: ideas.ocupado, textContent: `▶ Ir a ${p.nombre}`, onclick: () => irAParte(sel.j)}));
    return hoja;
  }
  hoja.append(segmentado([["sec", "Esta secuencia"], ["parte", "Toda la parte"]], sel.modo,
    (v) => { ideas.sel = Object.assign({}, sel, {modo: v}); escribirJSON("ideas_sel", ideas.sel); renderIdeas(); }, 2));
  if (modoParte) return hojaParte(hoja, p, secs);
  return hojaSecuencia(hoja, p, s);
}

function hojaSecuencia(hoja, p, s) {
  const sel = ideas.sel, ck = celdaClave(sel.j, sel.i);
  hoja.append(segmentado([["si", "● Suena"], ["no", "Calla"]], s.activa ? "si" : "no",
    (v) => { s.activa = v === "si"; guardar(); renderIdeas(); }, 2));
  if (s.estilo === "roll") {
    hoja.append(el("p", {className: "mut", textContent: "Es el step sequencer: sus notas las escribes en el editor, no salen de la seed."}),
      el("button", {type: "button", textContent: "Abrir el editor", onclick: () => { motorSel = `sec${sel.i}`; mostrar("motores"); renderMotores(); }}));
    return hoja;
  }
  if (!s.activa) {
    hoja.append(el("p", {className: "mut", textContent: `La ${s.nombre} calla en ${p.nombre}. Préndela para buscarle ideas aquí.`}));
    return hoja;
  }
  if (ideas.misIdeas) return hojaMisIdeas(hoja, p, s);
  const vf = velFijas().has(ck);
  hoja.append(campo(vf ? "Velocidad (la elegiste tú: «Otra» la respeta)" : "Velocidad (la propone «Otra»; si la eliges tú, queda)",
    segmentado([["1", "Normal"], ["2", "½"], ["4", "¼"], ["8", "⅛"]], String(s.pulso || 1), (v) => {
      s.pulso = parseInt(v, 10);
      if (!velFijas().has(ck)) alternar("ideas_vel", ck);
      guardar(); renderIdeas();
    }, 4)));
  const hist = leerJSON("ideas_hist:" + ck, []);
  const resumen = leerJSON("ideas_res", {})[ck + "@" + s.seed] || "";
  hoja.append(el("div", {style: "display:flex;align-items:center;justify-content:space-between;gap:8px;background:var(--bg2,#0F0D1D);border-radius:12px;padding:8px 12px"}, [
    el("div", {style: "display:flex;flex-direction:column;gap:2px;min-width:0"}, [
      el("span", {style: "font-family:ui-monospace,Menlo,monospace;font-size:18px", textContent: s.seed}),
      el("span", {className: "mut", style: "font-size:12px", textContent: resumen})]),
    el("div", {style: "display:flex;gap:6px"}, [
      el("button", {type: "button", "aria-label": "Volver a la anterior", textContent: "↶", disabled: !hist.length, style: "min-width:44px;min-height:44px",
        onclick: () => { const h = leerJSON("ideas_hist:" + ck, []); const prev = h.pop(); if (!prev) return; escribirJSON("ideas_hist:" + ck, h); Object.assign(s, prev); guardar(); renderIdeas(); }}),
      el("button", {type: "button", "aria-label": "Guardar en mis ideas", textContent: "★", style: "min-width:44px;min-height:44px;color:#F2B866",
        onclick: () => { const f = leerJSON("ideas_favs", []); if (!f.some((x) => x.seed === s.seed)) { f.unshift({seed: s.seed, cambios: tomar(s), texto: `${s.nombre} · ${p.nombre}${resumen ? " · " + resumen : ""}`}); escribirJSON("ideas_favs", f.slice(0, 40)); aviso("Guardada en Mis ideas"); } }}),
    ])]));
  const perfil = adivinarPerfil(p);
  const nombrePerfil = ((PERFILES_APP || []).find((q) => q.id === perfil) || {}).nombre || perfil;
  hoja.append(el("div", {style: "display:flex;gap:8px"}, [
    el("button", {type: "button", textContent: "Mis ideas", style: "min-height:56px;flex:0 0 112px", onclick: () => { ideas.misIdeas = true; renderIdeas(); }}),
    el("button", {type: "button", className: "prim", disabled: ideas.ocupado, style: "min-height:56px;flex:1;font-size:17px;font-weight:700",
      textContent: ideas.ocupado ? "Buscando…" : `Otra · ${nombrePerfil}`, onclick: () => otraSeed(p, s, perfil)}),
  ]));
  hoja.append(el("button", {type: "button", style: "min-height:44px;color:#F2B866;background:none;border:none;font-weight:600",
    textContent: "Llevar a todo el tema →", onclick: () => llevarATodo([sel.i])}));
  return hoja;
}

async function otraSeed(p, s, perfil, libre) {
  const sel = ideas.sel, ck = celdaClave(sel.j, sel.i);
  const hist = leerJSON("ideas_hist:" + ck, []);
  hist.push(tomar(s)); escribirJSON("ideas_hist:" + ck, hist.slice(-12));
  if (libre) { s.seed = seedNueva(); guardar(); ideas.misIdeas = false; renderIdeas(); return; }
  ideas.ocupado = true; renderIdeas();
  try {
    const r = await api("/api/buscar_seed", {sec: s, perfil, evitar: hist.map((h) => h.seed).filter(Boolean).slice(-12),
      pulso: velFijas().has(ck) ? (s.pulso || 1) : undefined});
    Object.assign(s, r.cambios);
    const res = leerJSON("ideas_res", {}); res[ck + "@" + r.seed] = r.resumen + (r.cumple ? "" : " · la más cercana");
    const claves = Object.keys(res); if (claves.length > 200) delete res[claves[0]];
    escribirJSON("ideas_res", res);
    guardar();
  } catch (e) { aviso(e.message || "No se pudo buscar", true); }
  ideas.ocupado = false; renderIdeas();
}

function hojaMisIdeas(hoja, p, s) {
  const sel = ideas.sel;
  const fila = (texto, detalle, alTocar) => el("button", {type: "button", onclick: alTocar,
    style: "display:flex;justify-content:space-between;align-items:center;gap:8px;min-height:48px;padding:0 12px;text-align:left"},
    [el("span", {textContent: texto}), el("span", {className: "mut", style: "font-size:12px", textContent: detalle})]);
  const usar = (cambios) => {
    const ck = celdaClave(sel.j, sel.i);
    const h = leerJSON("ideas_hist:" + ck, []); h.push(tomar(s)); escribirJSON("ideas_hist:" + ck, h.slice(-12));
    const c = Object.assign({}, cambios);
    if (velFijas().has(ck)) delete c.pulso;
    Object.assign(s, c); ideas.misIdeas = false; guardar(); renderIdeas();
  };
  hoja.append(el("div", {style: "display:flex;justify-content:space-between;align-items:center"}, [
    el("b", {textContent: `Mis ideas · ${s.nombre} · ${p.nombre}`}),
    el("button", {type: "button", "aria-label": "Cerrar", textContent: "✕", onclick: () => { ideas.misIdeas = false; renderIdeas(); }})]));
  const favs = leerJSON("ideas_favs", []);
  hoja.append(el("span", {className: "mut", style: "font-size:11px;text-transform:uppercase;letter-spacing:.6px", textContent: "Guardadas con ★"}));
  if (!favs.length) hoja.append(el("span", {className: "mut", style: "font-size:12px", textContent: "Todavía no guardas ninguna: toca ★ cuando algo te guste."}));
  favs.slice(0, 12).forEach((f) => hoja.append(fila(`★ ${f.seed}`, f.texto, () => usar(f.cambios))));
  const otras = (cfg.parte || []).map((q, k) => [q, k]).filter(([, k]) => k !== sel.j)
    .map(([q, k]) => [q, secDe(k, sel.i)]).filter(([, x]) => x && x.activa && x.seed);
  hoja.append(el("span", {className: "mut", style: "font-size:11px;text-transform:uppercase;letter-spacing:.6px", textContent: "De otras partes"}));
  if (!otras.length) hoja.append(el("span", {className: "mut", style: "font-size:12px", textContent: `La ${s.nombre} todavía no suena en otras partes.`}));
  otras.slice(0, 10).forEach(([q, x]) => hoja.append(fila(`${s.nombre} · ${q.nombre}`, x.seed, () => usar(tomar(x)))));
  hoja.append(el("span", {className: "mut", style: "font-size:11px;text-transform:uppercase;letter-spacing:.6px", textContent: "Sin filtro"}));
  hoja.append(el("button", {type: "button", style: "min-height:48px;border-style:dashed", textContent: "Otra libre (cualquier seed)",
    onclick: () => otraSeed(p, s, null, true)}));
  return hoja;
}

function hojaParte(hoja, p, secs) {
  hoja.append(el("span", {className: "mut", style: "font-size:12px", textContent: "Quién suena aquí (tú decides)"}));
  hoja.append(el("div", {style: `display:grid;grid-template-columns:repeat(${Math.min(secs.length, 4)},minmax(0,1fr));gap:6px`},
    secs.map((s) => el("button", {type: "button", "aria-pressed": s.activa ? "true" : "false", className: s.activa ? "prim" : "",
      style: "min-height:44px", textContent: (s.activa ? "● " : "○ ") + s.nombre,
      onclick: () => { s.activa = !s.activa; guardar(); renderIdeas(); }}))));
  const suenan = secs.map((s, i) => [s, i]).filter(([s]) => s.activa && s.estilo !== "roll");
  const f = cfg.formacion || {};
  hoja.append(el("div", {style: "display:flex;align-items:center;justify-content:space-between;gap:8px;background:var(--bg2,#0F0D1D);border-radius:12px;padding:8px 12px"}, [
    el("div", {style: "display:flex;flex-direction:column;gap:2px"}, [
      el("span", {style: "font-family:ui-monospace,Menlo,monospace;font-size:18px", textContent: f.seed || "—"}),
      el("span", {className: "mut", style: "font-size:12px", textContent: f.nombre ? `${f.nombre}: una seed para las que suenan, sin pisarse` : "Una seed para las que suenan, sin pisarse"})]),
    el("button", {type: "button", "aria-label": "Deshacer", textContent: "↶", style: "min-width:44px;min-height:44px",
      onclick: () => { const b = $("deshacer"); if (b && !b.disabled) b.click(); }}),
  ]));
  hoja.append(el("button", {type: "button", className: "prim", disabled: ideas.ocupado || suenan.length < 1, style: "min-height:56px;font-size:17px;font-weight:700",
    textContent: ideas.ocupado ? "Buscando…" : suenan.length ? "Otra" : "Prende al menos una secuencia",
    onclick: async () => {
      ideas.ocupado = true; renderIdeas();
      try {
        await enviarPendiente();
        await api("/api/formacion", {seed: seedNueva(), motores: suenan.map(([, i]) => `sec${i}`)});
        await recargar(true);
      } catch (e) { aviso(e.message || "No se pudo", true); }
      ideas.ocupado = false; renderIdeas();
    }}));
  hoja.append(el("button", {type: "button", style: "min-height:44px;color:#F2B866;background:none;border:none;font-weight:600",
    textContent: "Llevar a todo el tema →", onclick: () => llevarATodo(suenan.map(([, i]) => i))}));
  return hoja;
}

// «Llevar a todo el tema»: en cada otra parte, la misma idea adaptada a su sección. No prende ni
// apaga nada (quién suena lo decides tú), no toca las celdas fijadas y respeta la velocidad que
// elegiste a mano en cada celda.
async function llevarATodo(filas) {
  const sel = ideas.sel;
  if (!sel || ideas.ocupado || !filas.length) return;
  ideas.ocupado = true; renderIdeas();
  try {
    await enviarPendiente();
    const fj = fijas(), vf = velFijas();
    let partesTocadas = 0;
    for (const i of filas) {
      const s = cfg.secuencia[i];
      const r = await api("/api/desarrollo", {sec: s});
      const por = Object.fromEntries(r.versiones.map((v) => [v.perfil, v]));
      const lista = (cfg.parte || []).map((p, k) => [p, k]).filter(([, k]) => k !== sel.j && !fj.has(celdaClave(k, i)))
        .map(([p, k]) => ({parte: k, cambios: (por[adivinarPerfil(p)] || por.groove).cambios, mantener_activa: true,
          conservar: vf.has(celdaClave(k, i)) ? ["pulso"] : []}));
      if (!lista.length) continue;
      await api("/api/desarrollo/partes", {fila: i, sec: s, partes: lista});
      partesTocadas = Math.max(partesTocadas, lista.length);
    }
    await recargar(true);
    aviso(partesTocadas ? `Listo: la idea quedó adaptada en ${partesTocadas} partes (las calladas siguen calladas)` : "No había partes para cambiar (todas fijadas)");
  } catch (e) { aviso(e.message || "No se pudo", true); }
  ideas.ocupado = false; renderIdeas();
}

// «+ Sumar instrumento»: una secuencia nueva que parte callada en todas las partes, menos en la
// que estás. La prendes donde la quieras.
async function sumarInstrumento() {
  if (cfg.secuencia.length >= 8) { aviso("Máximo 8 secuencias", true); return; }
  const j = ideas.sel ? ideas.sel.j : ((ultimoEstado && ultimoEstado.cancion && ultimoEstado.cancion.parte) ?? 0);
  try {
    await agregarSecuencia();
    await enviarPendiente();
    const i = cfg.secuencia.length - 1;
    const lista = (cfg.parte || []).map((p, k) => k).filter((k) => k !== j).map((k) => ({parte: k, cambios: null}));
    if (lista.length) await api("/api/desarrollo/partes", {fila: i, sec: cfg.secuencia[i], partes: lista});
    await recargar(true);
    ideas.sel = {j, i, modo: "sec"}; escribirJSON("ideas_sel", ideas.sel);
    mostrar("ideas"); renderIdeas();
    aviso(`Secuencia ${cfg.secuencia[i].nombre}: suena solo en ${cfg.parte[j] ? cfg.parte[j].nombre : "esta parte"}`);
  } catch (e) { aviso(e.message || "No se pudo", true); }
}

// Lo llama estado() cada segundo: si cambió la parte que suena, la grilla y la hoja se actualizan.
function ideasEstado(d) {
  if (vista !== "ideas" || !cfg) return;
  const c = d && d.cancion;
  const firma = c ? `${c.parte}` : `e${d && d.editando ? d.editando.escena : ""}`;
  if (firma !== ideas.ultimaParte) { ideas.ultimaParte = firma; renderIdeas(); }
}
