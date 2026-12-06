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
const COLOR_MOTOR = {bajo: ["#1E2B22", "#BFF2CF"], pads: ["#2A2234", "#E6C9F2"]};

// Las filas de la grilla: bajo, pads y cada secuencia (menos las que ocultaste en este teléfono).
// fila.id: "bajo" | "pads" | "sec<i>" · fila.clave: estable aunque cambie el orden (para ocultar/fijar).
function filasIdeas(conOcultas) {
  const ocultas = new Set(leerJSON("ideas_ocultas", []));
  const filas = [];
  if (cfg.bajo) filas.push({id: "bajo", clave: "bajo", nombre: "Bajo", obj: cfg.bajo, on: "activo"});
  if (cfg.pads) filas.push({id: "pads", clave: "pads", nombre: "Pads", obj: cfg.pads, on: "activo"});
  (cfg.secuencia || []).forEach((x, i) => filas.push({id: "sec" + i, clave: "sec-" + x.nombre, nombre: x.nombre, obj: x, on: "activa", i}));
  return conOcultas ? filas : filas.filter((f) => !ocultas.has(f.clave));
}
const filaPorId = (id) => filasIdeas(true).find((f) => f.id === id);
const esSec = (f) => f && f.id.startsWith("sec");

// Estado en este teléfono.
const ideas = {
  sel: (() => {   // {j, fila: "bajo"|"pads"|"sec<i>", modo: "sec"|"parte"|"fila"}
    try { const v = JSON.parse(leerLocal("ideas_sel", "null")); if (v && v.fila === undefined && v.i !== undefined) v.fila = "sec" + v.i; return v; } catch (e) { return null; }
  })(),
  misIdeas: false,
  ocupado: false,
  ultimaParte: undefined,
};
const leerJSON = (k, d) => { try { return JSON.parse(leerLocal(k, "")) ?? d; } catch (e) { return d; } };
const escribirJSON = (k, v) => escribirLocal(k, JSON.stringify(v));
const celdaClave = (j, f) => `${j}:${typeof f === "object" ? f.clave : (filaPorId(f) || {}).clave || f}`;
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
  ideas.sel = {j: c && c.parte != null ? c.parte : 0, fila: "sec" + i, modo: "sec"};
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
// Cómo está una fila en la parte j: lo que suena (si es esa parte) o lo guardado en su escena.
function celdaDe(j, f) {
  if (suena(j)) return f.obj;
  const d = datosEscena(j);
  if (!d) return null;   // la parte no tiene escena: sigue lo que suena
  if (esSec(f)) return (d.secuencia || [])[f.i] || {activa: false};
  return d[f.id] || null;
}
const prendida = (f, x) => !!(x && x[f.on]);

// Lo que se edita en la hoja: si la parte suena, lo que suena (se guarda solo en su escena);
// si no, la copia guardada en su escena, que se escribe con /api/ideas/celda. Así se puede
// trabajar cualquier celda con la Circuit parada o mientras suena otra parte.
function guardarCelda(t) {
  t = t || ideas.trabajo;
  if (!t) return;
  if (t.vivo) { guardar(); return; }
  const p = cfg.parte[t.j];
  if (p && p.escena >= 0 && cfg.escena[p.escena]) {   // al tiro en la grilla, sin esperar a la Pi
    const d = datosEscena(t.j) || {};
    if (esSec(t.f)) { d.secuencia = d.secuencia || []; d.secuencia[t.f.i] = Object.assign({}, d.secuencia[t.f.i] || {}, t.obj); }
    else d[t.f.id] = Object.assign({}, d[t.f.id] || {}, t.obj);
    cfg.escena[p.escena] = Object.assign({}, cfg.escena[p.escena], {datos: JSON.stringify(d)});
  }
  const valores = JSON.parse(JSON.stringify(t.obj));
  api("/api/ideas/celda", {parte: t.j, motor: t.f.id, valores}).then(() => recargar(true)).catch((e) => aviso(e.message || "No se guardó", true));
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

async function elegirCelda(j, fila, modo) {
  ideas.sel = {j, fila: fila ?? (ideas.sel ? ideas.sel.fila : "sec0"), modo: modo || (ideas.sel ? ideas.sel.modo : "sec")};
  ideas.misIdeas = false;
  escribirJSON("ideas_sel", ideas.sel);
  if (modo === "fila") { renderIdeas(); return; }
  const p = cfg.parte[j];
  if (p && p.escena < 0) {   // sin escena propia: se le crea con lo que suena, para poder guardar en ella
    try { await enviarPendiente(); await api("/api/parte/escena", {indice: j}); await recargar(true); } catch (e) { aviso(e.message, true); }
  }
  renderIdeas();
  if (!suena(j) && sonandoAlgo()) irAParte(j);   // si está sonando, va a esa parte para que la oigas
}
const sonandoAlgo = () => !!(ultimoEstado && (ultimoEstado.cancion ? ultimoEstado.cancion.parte != null : ultimoEstado.corriendo !== false));

function renderIdeas() { sinSaltos(renderIdeasAhora); }
function renderIdeasAhora() {
  const caja = $("ideas_caja");
  if (!caja || !cfg) return;
  const partes = cfg.parte || [];
  const secs = filasIdeas();
  if (!partes.length || !filasIdeas(true).length) {
    caja.replaceChildren(el("div", {className: "card"}, [
      el("h2", {textContent: "Ideas"}),
      el("p", {className: "mut", textContent: !partes.length
        ? "Este tema todavía no tiene partes. Carga una plantilla o arma las partes en Tema, y aquí aparece la grilla del tema."
        : "Todavía no hay instrumentos: agrega una secuencia en Motores."}),
      el("button", {type: "button", textContent: !partes.length ? "Ir a Tema" : "Ir a Motores",
        onclick: () => { mostrar(!partes.length ? "cancion" : "motores"); render(); }})]));
    return;
  }
  if (ideas.sel && (ideas.sel.j >= partes.length || !filaPorId(ideas.sel.fila))) ideas.sel = null;
  // La Relación justo encima de la hoja: su seed y la de la secuencia quedan juntas.
  caja.replaceChildren(grillaIdeas(partes, secs), barraRelacion(), hojaIdeas(partes, secs));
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
  secs.forEach((f) => {
    const marcaFila = sel && sel.modo === "fila" && sel.fila === f.id;
    filas.push(el("button", {type: "button", "aria-label": `${f.nombre}: opciones de la fila`, onclick: () => elegirCelda(sel ? sel.j : 0, f.id, "fila"),
      style: `font-size:13px;font-weight:600;display:flex;flex-direction:column;justify-content:center;align-items:flex-start;line-height:1.1;border:none;border-radius:8px;min-height:44px;color:${marcaFila ? "#F2B866" : "var(--txt)"};${fijo}`},
      [f.nombre.length > 4 ? f.nombre.slice(0, 4) : f.nombre,
       esSec(f) && rolDe(f.nombre) !== "libre" ? el("small", {textContent: ROL_CORTO[rolDe(f.nombre)], style: "font-size:10px;font-weight:500;color:#B9A8F5"}) : null]));
    partes.forEach((p, j) => {
      const x = celdaDe(j, f);
      const perfil = adivinarPerfil(p);
      const [fondo, tinta] = esSec(f) ? (COLOR_PERFIL[perfil] || COLOR_PERFIL.groove) : COLOR_MOTOR[f.id];
      const calla = x && !prendida(f, x);
      const marcada = sel && sel.modo === "sec" && sel.j === j && sel.fila === f.id;
      const nombre = (PERFILES_APP || []).find((q) => q.id === perfil);
      const quees = esSec(f) ? (nombre ? nombre.nombre : perfil) + (x && VEL_CORTA[x.pulso] ? " " + VEL_CORTA[x.pulso] : "")
        : f.id === "bajo" ? nombreBajo(x && x.estilo) : nombreProgresion(x && x.progresion);
      const texto = !x ? "sigue" : calla ? "calla" : (f.id === "pads" && x.suenan === false) ? "guía (mudo)" : quees;
      filas.push(el("button", {type: "button", className: "ideas-celda" + (marcada ? " sel" : ""),
        "aria-label": `${f.nombre} en ${p.nombre}: ${texto}`, onclick: () => elegirCelda(j, f.id, "sec"),
        style: `height:56px;border-radius:10px;font-size:12px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;`
          + (calla || !x ? `background:none;border:1px dashed var(--line2);color:var(--txt3)` : `background:${fondo};border:none;color:${tinta}`)
          + (marcada ? ";outline:3px solid #F2B866;outline-offset:1px" : "")},
        [el("span", {textContent: texto, style: "max-width:66px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"}), fj.has(celdaClave(j, f)) ? el("span", {style: "font-size:10px;opacity:.8", textContent: "fija"}) : null]));
    });
  });
  const grilla = el("div", {className: "ideas-grilla", style: `display:grid;grid-template-columns:${cols};gap:6px;align-items:stretch;min-width:max-content`}, filas);
  return el("div", {className: "card", "data-ancla": "ideas-grilla", style: "display:flex;flex-direction:column;gap:10px"}, [
    cabeceraIdeas(),
    el("div", {style: "overflow-x:auto;padding:4px 0 8px;-webkit-overflow-scrolling:touch"}, [grilla]),
    el("div", {style: "display:flex;gap:8px;flex-wrap:wrap;align-items:center"}, [
      el("button", {type: "button", textContent: "+ Sumar instrumento", onclick: sumarInstrumento}),
      leerJSON("ideas_ocultas", []).length ? el("button", {type: "button", textContent: `Mostrar ocultos (${leerJSON("ideas_ocultas", []).length})`,
        onclick: () => { escribirJSON("ideas_ocultas", []); renderIdeas(); }}) : null,
      typeof hojaMapas === "function" ? el("button", {type: "button", textContent: "Mapa (armonía)…", onclick: () => hojaMapas()}) : null,
      el("span", {className: "mut", style: "font-size:12px", textContent: partes.length > 4 ? "desliza → " + partes.length + " partes" : ""})].filter(Boolean)),
  ]);
}

function hojaIdeas(partes, secs) {
  const sel = ideas.sel;
  const hoja = el("div", {className: "card", "data-ancla": "ideas-hoja", style: "display:flex;flex-direction:column;gap:12px"});
  if (!sel) {
    hoja.append(el("p", {className: "mut", textContent: "Toca una celda (un instrumento en una parte) para trabajarla, el nombre de una parte para todas juntas, o el nombre de un instrumento para ocultarlo o eliminarlo."}));
    return hoja;
  }
  const p = partes[sel.j];
  const f = filaPorId(sel.fila);
  if (sel.modo === "fila") return hojaFila(hoja, f);
  const modoParte = sel.modo === "parte";
  const vivo = suena(sel.j);
  const s = vivo ? f.obj : (celdaDe(sel.j, f) || {});
  ideas.trabajo = {j: sel.j, f, obj: s, vivo};
  const fija = fijas().has(celdaClave(sel.j, f));
  hoja.append(el("div", {style: "display:flex;justify-content:space-between;align-items:center;gap:8px"}, [
    el("div", {style: "display:flex;flex-direction:column;gap:2px"}, [
      el("b", {style: "font-size:17px", textContent: modoParte ? `${p.nombre} · toda la parte` : `${f.nombre} · ${p.nombre}`}),
      el("span", {className: "mut", style: "font-size:12px", textContent: armoniaDeParte(p)})]),
    modoParte ? null : el("button", {type: "button", "aria-pressed": fija ? "true" : "false", className: fija ? "prim" : "",
      textContent: fija ? "Fijada" : "Fijar", title: "Una celda fijada no la cambia «Llevar a todo el tema»",
      onclick: () => { alternar("ideas_fijas", celdaClave(sel.j, f)); renderIdeas(); }}),
  ].filter(Boolean)));
  if (!vivo) {
    const parada = cfg.cancion && cfg.cancion.activa && !sonandoAlgo();
    hoja.append(el("div", {style: "display:flex;align-items:center;justify-content:space-between;gap:8px;border:1px dashed var(--line2);border-radius:12px;padding:8px 10px"}, [
      el("span", {className: "mut", style: "font-size:12px", textContent: ideas.ocupado ? `Yendo a ${p.nombre}… (entra en el próximo compás)`
        : parada ? `Está parado: lo que cambies queda guardado en ${p.nombre}. Al darle play, empieza aquí.` : `No suena ahora: lo que cambies queda guardado en ${p.nombre}.`}),
      el("button", {type: "button", disabled: ideas.ocupado, textContent: "▶ Escuchar", onclick: () => irAParte(sel.j)})]));
  }
  hoja.append(segmentado([["sec", "Este instrumento"], ["parte", "Toda la parte"]], sel.modo,
    (v) => { ideas.sel = Object.assign({}, sel, {modo: v}); escribirJSON("ideas_sel", ideas.sel); renderIdeas(); }, 2));
  const ancla = cajaAncla();
  if (ancla) hoja.append(ancla);
  if (modoParte) return hojaParte(hoja, p, secs);
  if (!esSec(f)) return hojaMotor(hoja, p, f);
  return hojaSecuencia(hoja, p, s);
}

// La fila entera (tocar el nombre): ocultarla de Ideas o, si es una secuencia, eliminarla del tema.
function hojaFila(hoja, f) {
  hoja.append(el("b", {style: "font-size:17px", textContent: f.nombre}),
    el("p", {className: "mut", style: "margin:0", textContent: esSec(f) ? "Una secuencia del tema." : `El ${f.nombre.toLowerCase()} del tema.`}),
    el("button", {type: "button", textContent: `Ocultar ${f.nombre} de Ideas`, onclick: () => {
      alternar("ideas_ocultas", f.clave); ideas.sel = null; escribirJSON("ideas_sel", null); renderIdeas();
      aviso(`${f.nombre} quedó oculto aquí (sigue sonando igual). «Mostrar ocultos» lo trae de vuelta.`); }}),
    el("button", {type: "button", textContent: "Editar en Motores ›", onclick: () => { motorSel = f.id; escribirLocal("motor", f.id); mostrar("motores"); renderMotores(); }}),
    esSec(f) ? el("button", {type: "button", textContent: `Eliminar la secuencia ${f.nombre} del tema`, style: "color:var(--bad);border-color:var(--badline)",
      onclick: async () => {
        if (!confirm(`¿Eliminar la secuencia ${f.nombre} de todo el tema? Se puede deshacer.`)) return;
        cfg.secuencia.splice(f.i, 1); ideas.sel = null; escribirJSON("ideas_sel", null);
        render(); await enviarConfig(); avisoDeshacer(`Secuencia ${f.nombre} eliminada`, deshacerUltimo);
      }}) : el("p", {className: "mut", style: "margin:0;font-size:12px", textContent: `Para que el ${f.nombre.toLowerCase()} no suene en una parte, tócalo en esa parte y elige «Calla».`}));
  return hoja;
}

// Bajo y pads: suena o calla, otra seed (↶, ★) y llevarlo a todo el tema (sin prender ni apagar nada).
function hojaMotor(hoja, p, f) {
  const sel = ideas.sel, ck = celdaClave(sel.j, f), x = ideas.trabajo.obj;
  // Pads: «Suena» es que suenen de verdad. Activos pero con «Suenan» apagado solo guían la
  // armonía en silencio, y con «Armonía según la energía» se callan solos en las partes fuertes.
  const padsMudos = f.id === "pads" && x.activo && (x.suenan === false || (cfg.forma && cfg.forma.pads_por_energia));
  hoja.append(segmentado([["si", "● Suena"], ["no", "Calla"]], x.activo && x.suenan !== false ? "si" : "no",
    (v) => {
      x.activo = v === "si";
      if (f.id === "pads" && x.activo) {
        x.suenan = true;
        if (cfg.forma && cfg.forma.pads_por_energia) {   // si no, en las partes fuertes se volverían a callar solos
          cfg.forma.pads_por_energia = false; guardar();
          aviso("Apagué «Armonía según la energía» (Tema): ahora los pads suenan donde tú digas");
        }
      }
      guardarCelda(); renderIdeas();
    }, 2));
  if (padsMudos) hoja.append(el("p", {className: "mut", style: "margin:0;font-size:12px",
    textContent: x.suenan === false ? "Están activos pero en silencio («Suenan» apagado): solo guían la armonía. Toca «● Suena» para oírlos."
      : "«Armonía según la energía» está prendida: en las partes fuertes se callan solos. Toca «● Suena» para que suenen donde tú digas."}));
  if (!x.activo) { hoja.append(el("p", {className: "mut", textContent: `El ${f.nombre.toLowerCase()} calla en ${p.nombre}.`})); return hoja; }
  const hist = leerJSON("ideas_hist:" + ck, []);
  hoja.append(el("div", {style: "display:flex;align-items:center;justify-content:space-between;gap:8px;background:var(--bg2,#0F0D1D);border-radius:12px;padding:8px 12px"}, [
    el("div", {style: "display:flex;flex-direction:column;gap:2px;min-width:0"}, [
      el("span", {style: "font-family:ui-monospace,Menlo,monospace;font-size:18px", textContent: x.seed}),
      el("span", {className: "mut", style: "font-size:12px", textContent: f.id === "bajo" ? nombreBajo(x.estilo) : nombreProgresion(x.progresion)})]),
    el("div", {style: "display:flex;gap:6px"}, [
      el("button", {type: "button", "aria-label": "Volver a la anterior", textContent: "↶", disabled: !hist.length, style: "min-width:44px;min-height:44px",
        onclick: () => { const h = leerJSON("ideas_hist:" + ck, []); const prev = h.pop(); if (!prev) return; escribirJSON("ideas_hist:" + ck, h); Object.assign(x, prev); guardarCelda(); renderIdeas(); }}),
      el("button", {type: "button", "aria-label": "Guardar en mis ideas", textContent: "★", style: "min-width:44px;min-height:44px;color:#F2B866",
        onclick: () => { const fv = leerJSON("ideas_favs", []); if (!fv.some((y) => y.seed === x.seed && y.motor === f.id)) { fv.unshift({motor: f.id, seed: x.seed, cambios: tomar(x), texto: `${f.nombre} · ${p.nombre}`}); escribirJSON("ideas_favs", fv.slice(0, 40)); aviso("Guardada en Mis ideas"); } }}),
    ])]));
  hoja.append(el("div", {style: "display:flex;gap:8px"}, [
    el("button", {type: "button", textContent: "Editar ›", style: "min-height:56px;flex:0 0 112px", onclick: () => { motorSel = f.id; escribirLocal("motor", f.id); mostrar("motores"); renderMotores(); }}),
    el("button", {type: "button", className: "prim", style: "min-height:56px;flex:1;font-size:17px;font-weight:700", textContent: relAnclada() ? "Otra · 🔗 con la relación" : "Otra",
      onclick: async () => {
        const h = leerJSON("ideas_hist:" + ck, []); h.push(tomar(x)); escribirJSON("ideas_hist:" + ck, h.slice(-12));
        const t = ideas.trabajo;
        try { const madre = await relacionNueva(); x.seed = madre ? seedHija(madre, f.nombre) : seedNueva(); }
        catch (e) { x.seed = seedNueva(); aviso(e.message || "La relación no cambió", true); }
        guardarCelda(t); renderIdeas(); }}),
  ]));
  hoja.append(el("button", {type: "button", style: "min-height:44px;color:#F2B866;background:none;border:none;font-weight:600",
    textContent: "Llevar a todo el tema →", onclick: () => llevarATodo([f.id])}));
  return hoja;
}

function hojaSecuencia(hoja, p, s) {
  const sel = ideas.sel, f = filaPorId(sel.fila), ck = celdaClave(sel.j, f);
  hoja.append(segmentado([["si", "● Suena"], ["no", "Calla"]], s.activa ? "si" : "no",
    (v) => { s.activa = v === "si"; guardarCelda(); renderIdeas(); }, 2));
  if (cfg.vinculo && cfg.vinculo.activo) hoja.append(campoRol(f.nombre));
  if (!s.activa) {
    hoja.append(el("p", {className: "mut", textContent: `La ${s.nombre} calla en ${p.nombre}. Préndela para buscarle ideas aquí.`}));
    return hoja;
  }
  if (ideas.misIdeas) return hojaMisIdeas(hoja, p, s);
  const vf = velFijas().has(ck);
  hoja.append(campo(vf ? "Velocidad (la elegiste tú: «Otra» la respeta)" : "Velocidad (la propone «Otra»; si la eliges tú, queda)",
    segmentado([["1", "Normal"], ["2", "½"], ["4", "¼"], ["8", "⅛"]], String(s.pulso || 1), (v) => {
      // La elegiste tú: ya no la decide la seed (también en la copia de una escena que no suena).
      if (String(s.ancla || "").split(",").includes("velocidad")) { s.ancla = String(s.ancla).split(",").filter((m) => m !== "velocidad").join(","); aviso("Velocidad: ahora la eliges tú"); }
      s.pulso = parseInt(v, 10);
      if (!velFijas().has(ck)) alternar("ideas_vel", ck);
      guardarCelda(); renderIdeas();
    }, 4)));
  const hist = leerJSON("ideas_hist:" + ck, []);
  const resumen = leerJSON("ideas_res", {})[ck + "@" + s.seed] || "";
  hoja.append(el("div", {style: "display:flex;align-items:center;justify-content:space-between;gap:8px;background:var(--bg2,#0F0D1D);border-radius:12px;padding:8px 12px"}, [
    el("div", {style: "display:flex;flex-direction:column;gap:2px;min-width:0"}, [
      el("span", {style: "font-family:ui-monospace,Menlo,monospace;font-size:18px", textContent: s.seed}),
      el("span", {className: "mut", style: "font-size:12px", textContent: resumen})]),
    el("div", {style: "display:flex;gap:6px"}, [
      el("button", {type: "button", "aria-label": "Volver a la anterior", textContent: "↶", disabled: !hist.length, style: "min-width:44px;min-height:44px",
        onclick: () => { const h = leerJSON("ideas_hist:" + ck, []); const prev = h.pop(); if (!prev) return; escribirJSON("ideas_hist:" + ck, h); Object.assign(s, prev); guardarCelda(); renderIdeas(); }}),
      el("button", {type: "button", "aria-label": "Guardar en mis ideas", textContent: "★", style: "min-width:44px;min-height:44px;color:#F2B866",
        onclick: () => { const f = leerJSON("ideas_favs", []); if (!f.some((x) => x.seed === s.seed)) { f.unshift({seed: s.seed, cambios: fotoSec(s), texto: `${s.nombre} · ${p.nombre}${resumen ? " · " + resumen : ""}`}); escribirJSON("ideas_favs", f.slice(0, 40)); aviso("Guardada en Mis ideas"); } }}),
    ])]));
  const perfil = adivinarPerfil(p);
  if (s.estilo === "roll" && !s.roll_seed)
    hoja.append(el("p", {className: "mut", style: "margin:0;font-size:12px", textContent: "Es un step sequencer escrito a mano: «Otra» lo reemplaza por una idea nueva (↶ trae tus notas)."}));
  // «Otra»: una seed rehace la secuencia entera (estilo, figura y todos sus parámetros, o un step
  // sequencer escrito por la seed), sin salir del beat, en cualquier parte del tema: cuántas
  // notas suenan lo decides con la Densidad de la Relación.
  hoja.append(el("div", {style: "display:flex;gap:8px"}, [
    el("button", {type: "button", textContent: "Mis ideas", style: "min-height:56px;flex:0 0 112px", onclick: () => { ideas.misIdeas = true; renderIdeas(); }}),
    el("button", {type: "button", className: "prim", disabled: ideas.ocupado, style: "min-height:56px;flex:1;font-size:17px;font-weight:700",
      textContent: ideas.ocupado ? "Buscando…" : relAnclada() ? "Otra · 🔗 con la relación" : "Otra",
      onclick: () => relAnclada() ? otraAnclada(s, ck, f) : todoNuevo(s, ck)}),
  ]));
  if (s.estilo === "roll") {
    hoja.append(el("button", {type: "button", textContent: "Abrir el editor ›", style: "min-height:48px",
      onclick: () => { motorSel = f.id; escribirLocal("motor", f.id); mostrar("motores"); renderMotores(); }}));
  } else {
    // Misma idea (mismas notas), otro ritmo: eco, fusas, acentos, otra velocidad u otras notas que se caen.
    hoja.append(el("button", {type: "button", disabled: ideas.ocupado, style: "min-height:48px",
      textContent: `Otro ritmo · misma idea`, onclick: () => otroRitmo(p, s, perfil)}));
    hoja.append(el("button", {type: "button", style: "min-height:44px;color:#F2B866;background:none;border:none;font-weight:600",
      textContent: "Llevar a todo el tema →", onclick: () => llevarATodo([f.id])}));
  }
  return hoja;
}

// El ancla con la Relación, en todas las hojas de Ideas: marcada, cualquier «Otra» de Ideas cambia
// también la seed de la Relación. Marcarla prende la Relación (sin ella no hay seed que anclar).
function cajaAncla() {
  if (!cfg.vinculo) return null;
  const an = relAnclada();
  return (el("div", {style: "display:flex;align-items:center;justify-content:space-between;gap:8px;border:1px solid var(--line2);border-radius:12px;padding:6px 10px"}, [
      el("label", {style: "display:flex;align-items:center;gap:8px;min-height:44px;font-size:13px"}, [
        el("input", {type: "checkbox", checked: an, "aria-label": "Anclar la seed de la relación a «Otra»",
          onchange: (e) => { cfg.vinculo.anclada = e.target.checked; if (e.target.checked) cfg.vinculo.activo = true; guardar(); renderIdeas(); }}),
        el("span", {textContent: an ? `🔗 Anclada · relación ${cfg.vinculo.seed || "—"}` : "🔗 Anclar la seed de la relación"})]),
      !an ? null : el("button", {type: "button", textContent: "🎲 Todas", style: "min-height:44px", "aria-label": "Otra seed para la relación y todas las secuencias activas",
        onclick: () => seedRelacion(null, new Set(String(cfg.vinculo.decide || "").split(",").filter(Boolean)))})]));
}

// Anclada: una seed nueva para la Relación (con sus ajustes), guardada primero. La usan todas las «Otra».
async function relacionNueva() {
  if (!relAnclada()) return null;
  const v = cfg.vinculo;
  const r = await api("/api/vinculo/seed", {seed: "", decide: String(v.decide || "").split(",").filter(Boolean)});
  const h = leerJSON("rel_hist", []); h.push({madre: v.seed, secs: {}}); escribirJSON("rel_hist", h.slice(-20));
  v.seed = r.seed; Object.assign(v, r.ajustes);
  guardar(); await enviarPendiente();
  return r.seed;
}
const relAnclada = () => !!(cfg.vinculo && cfg.vinculo.activo && cfg.vinculo.anclada);
// Anclada: «Otra» cambia con un toque la seed de la relación y esta secuencia entera
// (con la seed madre·nombre). Las demás secuencias quedan; «🎲 Todas» las cambia a todas.
async function otraAnclada(s, ck, f) {
  const v = cfg.vinculo, t = ideas.trabajo;
  const hist = leerJSON("ideas_hist:" + ck, []);
  hist.push(fotoSec(s)); escribirJSON("ideas_hist:" + ck, hist.slice(-12));
  ideas.ocupado = true; renderIdeas();
  try {
    // Primero la Relación (toda la config, ya): si la celda se guardara antes, su recarga traería
    // la seed vieja de la Relación y el guardado siguiente la devolvería.
    const madre = await relacionNueva();
    await pedirTodoNuevo(s, ck, seedHija(madre, f.nombre));
    guardarCelda(t);
  } catch (e) { aviso(e.message || "No se pudo", true); }
  ideas.ocupado = false; renderIdeas();
}

// Todo lo de una secuencia (para ↶ y Mis ideas), menos el estado del editor del piano roll.
const fotoSec = (s) => JSON.parse(JSON.stringify(Object.fromEntries(Object.entries(s).filter(([k]) => k !== "roll_estado"))));

// «Otra»: la secuencia entera nueva (POST /api/todo_nuevo). Con `seed`, esa (anclada a la Relación).
async function pedirTodoNuevo(s, ck, seed) {
  const r = await api("/api/todo_nuevo", {sec: s, seed, pulso: ck && velFijas().has(ck) ? (s.pulso || 1) : undefined});
  Object.assign(s, r.cambios);
  if (ck) {
    const res = leerJSON("ideas_res", {}); res[ck + "@" + r.seed] = r.resumen;
    const claves = Object.keys(res); if (claves.length > 200) delete res[claves[0]];
    escribirJSON("ideas_res", res);
  }
  return r;
}
async function todoNuevo(s, ck) {
  const t = ideas.trabajo;
  const hist = leerJSON("ideas_hist:" + ck, []);
  hist.push(fotoSec(s)); escribirJSON("ideas_hist:" + ck, hist.slice(-12));
  ideas.ocupado = true; renderIdeas();
  try { await pedirTodoNuevo(s, ck); guardarCelda(t); }
  catch (e) { aviso(e.message || "No se pudo", true); }
  ideas.ocupado = false; renderIdeas();
}

// --- Relación entre secuencias (goa/vinculo.py) ---
// Arriba de la grilla: prender o apagar, la seed (🎲, ↶), densidad y registro a la vista y, en «más»,
// los demás ajustes, cada uno con su casilla «seed». Los papeles se eligen en la hoja de cada secuencia.
const ROLES_APP = [["libre", "Libre"], ["protagonista", "Protagonista"], ["melodico", "Melódico"],
  ["contrapunto", "Contrapunto"], ["textura", "Textura"], ["pulso", "Pulso"]];
const ROL_CORTO = {protagonista: "prota", melodico: "melód", contrapunto: "contra", textura: "text", pulso: "pulso"};
const AJUSTES_REL = [
  ["encuentro", "Encuentro", "Van separadas y atacan juntas cada 2, 4 u 8 compases (respiran justo antes)"],
  ["hocket", "Hocket", "El protagonista y su pareja se reparten los pasos: una figura que viaja entre dos máquinas"],
  ["desfase", "Desfase", "Ciclos de distinto largo (12 o 14 contra 16): se desfasan y vuelven a calzar"],
  ["contrario", "Contrario", "Cuando el protagonista sube, el contrapunto baja (y al revés)"],
  ["turnos", "Turnos", "Cada 4 u 8 compases el foco pasa a otra voz; las demás se alivianan"],
  ["parentesco", "Parentesco", "Acentos compartidos y, más arriba, frases que varían el motivo del protagonista"],
  ["entrelazado", "Entrelazado", "Cada voz busca los huecos de las que van antes"],
];
function rolesDe() {
  const res = {};
  String((cfg.vinculo || {}).roles || "").split(",").forEach((x) => { const k = x.lastIndexOf(":"); if (k > 0) res[x.slice(0, k)] = x.slice(k + 1); });
  return res;
}
const rolDe = (nombre) => rolesDe()[nombre] || "libre";
function ponerRol(nombre, rol) {
  const r = rolesDe();
  if (rol === "libre") delete r[nombre]; else r[nombre] = rol;
  cfg.vinculo.roles = Object.entries(r).map(([n, x]) => `${n}:${x}`).join(",");
  guardar(); renderIdeas();
}
function campoRol(nombre) {
  return campo("Papel en la relación (vale en todas las partes)", segmentado(ROLES_APP, rolDe(nombre), (v) => ponerRol(nombre, v), 3));
}
function barraRelacion() {
  const v = cfg.vinculo;
  if (!v) return null;
  const decide = new Set(String(v.decide || "").split(",").filter(Boolean));
  const histR = leerJSON("rel_hist", []);
  const pedirSeed = (seed) => seedRelacion(seed, decide);
  const pct = (x) => x === 0 ? "apagado" : Math.round(x * 100) + " %";
  const barra = (k, texto, min, fmt, conSeed) => {
    const valor = el("span", {textContent: fmt(v[k]), style: "color:var(--mut)"});
    const r = el("input", {type: "range", min, max: 1, step: 0.05, value: v[k], "aria-label": texto,
      oninput: () => {
        v[k] = parseFloat(r.value); valor.textContent = fmt(v[k]);
        if (conSeed && decide.has(k)) { decide.delete(k); v.decide = [...decide].join(","); if (chk) chk.checked = false; }
        guardar();
      }});
    const chk = conSeed ? el("input", {type: "checkbox", checked: decide.has(k), "aria-label": `La seed decide ${texto.toLowerCase()}`,
      onchange: () => { chk.checked ? decide.add(k) : decide.delete(k); v.decide = [...decide].join(","); guardar(); }}) : null;
    return el("div", {className: "campo"}, [
      el("span", {className: "fila", style: "gap:8px"}, [el("b", {textContent: texto, style: "font-weight:600"}), valor,
        conSeed ? el("label", {style: "display:flex;align-items:center;gap:4px;font-size:12px;color:var(--mut);margin-left:auto;min-height:36px"}, [chk, "seed"]) : null]),
      r]);
  };
  const tarjeta = el("div", {className: "card", "data-ancla": "relacion", style: "display:flex;flex-direction:column;gap:10px"});
  tarjeta.append(el("div", {style: "display:flex;align-items:center;gap:8px"}, [
    el("b", {style: "font-size:17px;flex:1", textContent: "Relación"}),
    v.activo ? el("span", {style: "font-family:ui-monospace,Menlo,monospace;font-size:14px;white-space:nowrap", textContent: v.seed || "—"}) : null,
    v.activo ? el("button", {type: "button", "aria-label": "La seed anterior", textContent: "↶", disabled: !histR.length, style: "min-width:44px;min-height:44px",
      onclick: () => { const h = leerJSON("rel_hist", []); const s = h.pop(); escribirJSON("rel_hist", h); if (s) pedirSeed(typeof s === "string" ? {madre: s} : s); }}) : null,
    v.activo ? el("button", {type: "button", "aria-label": "Otra seed de relación", textContent: "🎲", style: "min-width:44px;min-height:44px", onclick: () => pedirSeed("")}) : null,
    el("button", {type: "button", className: v.activo ? "prim" : "", "aria-pressed": v.activo ? "true" : "false", style: "min-height:44px",
      textContent: v.activo ? "Prendida" : "Apagada", onclick: () => { v.activo = !v.activo; guardar(); renderIdeas(); }}),
  ].filter(Boolean)));
  if (v.activo) tarjeta.append(el("label", {className: "fila", style: "min-height:44px"}, [
    el("span", {}, ["🔗 Anclar las secuencias", el("br"), el("span", {className: "mut", style: "font-size:12px",
      textContent: v.anclada ? `El 🎲 cambia la relación y las secuencias activas de ${(cfg.parte[parteAncla()] || {}).nombre || "lo que suena"} (las fijadas no)` : "El 🎲 cambia solo la relación"})]),
    el("input", {type: "checkbox", checked: !!v.anclada, onchange: (e) => { v.anclada = e.target.checked; guardar(); renderIdeas(); }})]));
  if (!v.activo) {
    tarjeta.append(el("p", {className: "mut", style: "margin:0;font-size:13px", textContent: "Apagada: cada secuencia suena como siempre. Prendida, las ideas se relacionan según el papel que le des a cada una (en su hoja) y estos ajustes, para todo el tema."}));
    return tarjeta;
  }
  tarjeta.append(
    barra("densidad", "Densidad", -1, (x) => x === 0 ? "como viene" : (x > 0 ? "+" : "−") + Math.round(Math.abs(x) * 100) + " %", false),
    barra("registro", "Registro", 0, (x) => x === 0 ? "donde caigan" : x < 0.5 ? `${pct(x)} · un poco separadas` : `${pct(x)} · cada una en su franja`, false));
  const mas = recordar(el("details", {}, [el("summary", {textContent: "Más ajustes de la relación", style: "min-height:36px;cursor:pointer;color:var(--txt2)"})]), "relacion-mas", false);
  mas.append(...AJUSTES_REL.map(([k, texto, detalle]) => el("div", {}, [barra(k, texto, 0, pct, true), el("p", {className: "ayuda", style: "margin:0 0 6px", textContent: detalle})])),
    ayuda("Con la casilla «seed» marcada, ese ajuste lo elige la seed (🎲). Si lo mueves a mano, pasa a ser tuyo. Cada seed prende de 2 a 4 maneras de relacionarse."));
  tarjeta.append(mas);
  if (!Object.keys(rolesDe()).length) tarjeta.append(el("p", {className: "mut", style: "margin:0;font-size:12px", textContent: "Todas libres: toca una celda y elige su papel (protagonista, melódico, contrapunto…)."}));
  return tarjeta;
}

// La parte donde actúa el ancla: la que trabajas en Ideas, si no la que suena.
function parteAncla() {
  if (ideas.sel && cfg.parte && ideas.sel.j < cfg.parte.length) return ideas.sel.j;
  const c = ultimoEstado && ultimoEstado.cancion;
  return c && c.parte != null ? c.parte : -1;
}
// Seed madre derivada para cada secuencia: misma madre, mismo conjunto completo.
const seedHija = (madre, nombre) => `${madre}·${nombre}`.slice(0, 40);

// 🎲 de la Relación (seed = null: una nueva; o una anterior para ↶). Con «Anclar», también cambia
// la seed de todas las secuencias activas de la parte (menos las fijadas); ↶ vuelve todo junto.
async function seedRelacion(seed, decide) {
  const v = cfg.vinculo;
  try {
    const r = await api("/api/vinculo/seed", {seed: seed ? seed.madre : "", decide: [...decide]});
    const j = parteAncla(), fj = fijas();
    const antes = {madre: v.seed, seeds: {}}, porGuardar = [];
    if (v.anclada) {
      const vivo = j < 0 || suena(j);
      for (const f of filasIdeas(true).filter(esSec)) {
        const x = j < 0 ? f.obj : celdaDe(j, f);
        if (!x || !prendida(f, x) || (j >= 0 && fj.has(celdaClave(j, f)))) continue;
        (antes.secs = antes.secs || {})[f.nombre] = fotoSec(x);
        antes.seeds[f.nombre] = x.seed;
        if (seed && seed.secs) { if (seed.secs[f.nombre]) Object.assign(x, seed.secs[f.nombre]); }
        else if (seed && seed.seeds) x.seed = seed.seeds[f.nombre] || x.seed;
        else await pedirTodoNuevo(x, j >= 0 ? celdaClave(j, f) : null, seedHija(r.seed, f.nombre));   // todo nuevo
        if (!vivo) porGuardar.push({j, f, obj: x, vivo: false});
      }
    }
    if (!seed) { const h = leerJSON("rel_hist", []); h.push(antes); escribirJSON("rel_hist", h.slice(-20)); }
    v.seed = r.seed; Object.assign(v, r.ajustes);
    guardar(); await enviarPendiente();   // la Relación primero (ver otraAnclada)
    porGuardar.forEach((c) => guardarCelda(c));
    renderIdeas();
    if (v.anclada) aviso(`Seed ${r.seed}: relación y ${Object.keys(antes.seeds).length} secuencias`);
  } catch (e) { aviso(e.message || "No se pudo", true); }
}

async function otraSeed(p, s, perfil, libre) {
  const sel = ideas.sel, ck = celdaClave(sel.j, filaPorId(sel.fila));
  const hist = leerJSON("ideas_hist:" + ck, []);
  hist.push(Object.assign(tomar(s), ritmoDe(s))); escribirJSON("ideas_hist:" + ck, hist.slice(-12));
  const t = ideas.trabajo;
  if (libre) { s.seed = seedNueva(); guardarCelda(t); ideas.misIdeas = false; renderIdeas(); return; }
  ideas.ocupado = true; renderIdeas();
  try {
    const r = await api("/api/buscar_seed", {sec: s, perfil, evitar: hist.map((h) => h.seed).filter(Boolean).slice(-12),
      pulso: velFijas().has(ck) ? (s.pulso || 1) : undefined});
    Object.assign(s, r.cambios);
    const res = leerJSON("ideas_res", {}); res[ck + "@" + r.seed] = r.resumen + (r.cumple ? "" : " · la más cercana");
    const claves = Object.keys(res); if (claves.length > 200) delete res[claves[0]];
    escribirJSON("ideas_res", res);
    guardarCelda(t);
  } catch (e) { aviso(e.message || "No se pudo buscar", true); }
  ideas.ocupado = false; renderIdeas();
}

async function otroRitmo(p, s, perfil) {
  const t = ideas.trabajo, ck = celdaClave(t.j, t.f);
  const vars = leerJSON("ideas_var", {});
  const n = (vars[ck + "@" + s.seed] || 0) + 1;
  const hist = leerJSON("ideas_hist:" + ck, []);
  hist.push(Object.assign(tomar(s), ritmoDe(s))); escribirJSON("ideas_hist:" + ck, hist.slice(-12));
  ideas.ocupado = true; renderIdeas();
  try {
    const r = await api("/api/desarrollo", {sec: s, perfil, variante: n});
    const c = Object.assign({}, r.version.cambios);
    delete c.seed;
    if (velFijas().has(ck)) delete c.pulso;   // la velocidad que elegiste se queda
    Object.assign(s, c);
    vars[ck + "@" + s.seed] = n; escribirJSON("ideas_var", vars);
    const res = leerJSON("ideas_res", {}); res[ck + "@" + s.seed] = r.version.resumen; escribirJSON("ideas_res", res);
    guardarCelda(t);
  } catch (e) { aviso(e.message || "No se pudo", true); }
  ideas.ocupado = false; renderIdeas();
}
// Lo que «Otro ritmo» cambia, para que ↶ lo devuelva entero.
const CLAVES_RITMO = ["pulso", "densidad", "gate", "largas", "posicion", "filtro", "molde", "eco", "eco_huecos", "eco_repeticiones",
  "corrimiento", "acentos", "fusas", "tresillo", "acentos_ciclo", "acentos_octava", "ancla"];
const ritmoDe = (o) => Object.fromEntries(CLAVES_RITMO.filter((k) => k in o).map((k) => [k, o[k]]));

function hojaMisIdeas(hoja, p, s) {
  const sel = ideas.sel;
  const fila = (texto, detalle, alTocar) => el("button", {type: "button", onclick: alTocar,
    style: "display:flex;justify-content:space-between;align-items:center;gap:8px;min-height:48px;padding:0 12px;text-align:left"},
    [el("span", {textContent: texto}), el("span", {className: "mut", style: "font-size:12px", textContent: detalle})]);
  const usar = (cambios) => {
    const ck = celdaClave(sel.j, filaPorId(sel.fila));
    const h = leerJSON("ideas_hist:" + ck, []); h.push(Object.assign(tomar(s), ritmoDe(s))); escribirJSON("ideas_hist:" + ck, h.slice(-12));
    const c = Object.assign({}, cambios);
    if (velFijas().has(ck)) delete c.pulso;
    Object.assign(s, c); ideas.misIdeas = false; guardarCelda(); renderIdeas();
  };
  hoja.append(el("div", {style: "display:flex;justify-content:space-between;align-items:center"}, [
    el("b", {textContent: `Mis ideas · ${s.nombre} · ${p.nombre}`}),
    el("button", {type: "button", "aria-label": "Cerrar", textContent: "✕", onclick: () => { ideas.misIdeas = false; renderIdeas(); }})]));
  const favs = leerJSON("ideas_favs", []).filter((x) => !x.motor);
  hoja.append(el("span", {className: "mut", style: "font-size:11px;text-transform:uppercase;letter-spacing:.6px", textContent: "Guardadas con ★"}));
  if (!favs.length) hoja.append(el("span", {className: "mut", style: "font-size:12px", textContent: "Todavía no guardas ninguna: toca ★ cuando algo te guste."}));
  favs.slice(0, 12).forEach((f) => hoja.append(fila(`★ ${f.seed}`, f.texto, () => usar(f.cambios))));
  const fl = filaPorId(sel.fila);
  const otras = (cfg.parte || []).map((q, k) => [q, k]).filter(([, k]) => k !== sel.j)
    .map(([q, k]) => [q, celdaDe(k, fl)]).filter(([, x]) => x && x.activa && x.seed);
  hoja.append(el("span", {className: "mut", style: "font-size:11px;text-transform:uppercase;letter-spacing:.6px", textContent: "De otras partes"}));
  if (!otras.length) hoja.append(el("span", {className: "mut", style: "font-size:12px", textContent: `La ${s.nombre} todavía no suena en otras partes.`}));
  otras.slice(0, 10).forEach(([q, x]) => hoja.append(fila(`${s.nombre} · ${q.nombre}`, x.seed, () => usar(tomar(x)))));
  hoja.append(el("span", {className: "mut", style: "font-size:11px;text-transform:uppercase;letter-spacing:.6px", textContent: "Sin filtro"}));
  hoja.append(el("button", {type: "button", style: "min-height:48px;border-style:dashed", textContent: "Otra libre (cualquier seed)",
    onclick: () => otraSeed(p, s, null, true)}));
  return hoja;
}

function hojaParte(hoja, p, secs) {
  const j = ideas.sel.j, vivo = suena(j);
  const de = (f) => (vivo ? f.obj : celdaDe(j, f)) || {};
  hoja.append(el("span", {className: "mut", style: "font-size:12px", textContent: "Quién suena aquí (tú decides)"}));
  hoja.append(el("div", {style: `display:grid;grid-template-columns:repeat(${Math.min(secs.length, 4)},minmax(0,1fr));gap:6px`},
    secs.map((f) => { const x = de(f), on = !!x[f.on]; return el("button", {type: "button", "aria-pressed": on ? "true" : "false", className: on ? "prim" : "",
      style: "min-height:44px", textContent: (on ? "● " : "○ ") + f.nombre,
      onclick: () => { x[f.on] = !on; guardarCelda({j, f, obj: {[f.on]: !on}, vivo}); renderIdeas(); }}); })));
  const suenan = secs.filter((f) => de(f)[f.on] && de(f).estilo !== "roll");
  // Qué entra en la seed conjunta: de lo que suena, lo que marcas «Muta». Lo que marcas «Queda»
  // sigue tal cual (por ejemplo, el bajo como está mientras sigues mutando los sintes).
  const quedan = new Set(leerJSON("ideas_quedan", []));
  const mutan = suenan.filter((f) => !quedan.has(f.clave));
  if (suenan.length) {
    hoja.append(el("span", {className: "mut", style: "font-size:12px", textContent: "Qué cambia con «Otra» (toca para dejarlo como está)"}));
    hoja.append(el("div", {style: `display:grid;grid-template-columns:repeat(${Math.min(suenan.length, 4)},minmax(0,1fr));gap:6px`},
      suenan.map((f) => { const muta = !quedan.has(f.clave); return el("button", {type: "button", "aria-pressed": muta ? "true" : "false",
        style: `min-height:44px;${muta ? "border-color:#B9A8F5;color:var(--txt)" : "color:var(--txt3);border-style:dashed"}`,
        textContent: (muta ? "⟳ " : "＝ ") + f.nombre + (muta ? "" : " queda"),
        onclick: () => { alternar("ideas_quedan", f.clave); renderIdeas(); }}); })));
  }
  if (!vivo) {
    hoja.append(el("p", {className: "mut", style: "margin:0;font-size:12px", textContent: "«Otra» para toda la parte busca entre lo que está sonando: ve a esta parte para usarla."}),
      el("button", {type: "button", className: "prim", disabled: ideas.ocupado, textContent: `▶ Ir a ${p.nombre}`, onclick: () => irAParte(j)}));
    if (suenan.length) hoja.append(el("button", {type: "button", style: "min-height:44px;color:#F2B866;background:none;border:none;font-weight:600",
      textContent: "Llevar a todo el tema →", onclick: () => llevarATodo(suenan.map((f) => f.id))}));
    return hoja;
  }
  const f = cfg.formacion || {};
  hoja.append(el("div", {style: "display:flex;align-items:center;justify-content:space-between;gap:8px;background:var(--bg2,#0F0D1D);border-radius:12px;padding:8px 12px"}, [
    el("div", {style: "display:flex;flex-direction:column;gap:2px"}, [
      el("span", {style: "font-family:ui-monospace,Menlo,monospace;font-size:18px", textContent: f.seed || "—"}),
      el("span", {className: "mut", style: "font-size:12px", textContent: f.nombre ? `${f.nombre}: una seed para las que suenan, sin pisarse` : "Una seed para las que suenan, sin pisarse"})]),
    el("button", {type: "button", "aria-label": "Deshacer", textContent: "↶", style: "min-width:44px;min-height:44px",
      onclick: () => { const b = $("deshacer"); if (b && !b.disabled) b.click(); }}),
  ]));
  hoja.append(el("button", {type: "button", className: "prim", disabled: ideas.ocupado || mutan.length < 1, style: "min-height:56px;font-size:17px;font-weight:700",
    textContent: ideas.ocupado ? "Buscando…" : mutan.length ? `Otra · ${mutan.map((f) => f.nombre).join(", ")}${relAnclada() ? " · 🔗" : ""}` : suenan.length ? "Marca algo que mute" : "Prende al menos un instrumento",
    onclick: async () => {
      ideas.ocupado = true; renderIdeas();
      try {
        await enviarPendiente();
        const madre = await relacionNueva();   // anclada: también la Relación
        await api("/api/formacion", {seed: madre || seedNueva(), motores: mutan.map((f) => f.id)});
        await recargar(true);
      } catch (e) { aviso(e.message || "No se pudo", true); }
      ideas.ocupado = false; renderIdeas();
    }}));
  hoja.append(el("button", {type: "button", style: "min-height:44px;color:#F2B866;background:none;border:none;font-weight:600",
    textContent: "Llevar a todo el tema →", onclick: () => llevarATodo(mutan.map((f) => f.id))}));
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
    for (const id of filas) {
      const f = filaPorId(id);
      const destinos = (cfg.parte || []).map((p, k) => [p, k]).filter(([, k]) => k !== sel.j && !fj.has(celdaClave(k, f)));
      if (!destinos.length) continue;
      if (!esSec(f)) {   // bajo y pads: el mismo en todas las partes (cada una sigue sonando o callando como estaba)
        await api("/api/parte/copiar", {desde: sel.j, hacia: destinos.map(([, k]) => k), motores: [f.id], mantener_activo: true});
      } else {
        const fuente = suena(sel.j) ? f.obj : celdaDe(sel.j, f);
        const r = await api("/api/desarrollo", {sec: fuente});
        const por = Object.fromEntries(r.versiones.map((v) => [v.perfil, v]));
        const lista = destinos.map(([p, k]) => ({parte: k, cambios: (por[adivinarPerfil(p)] || por.groove).cambios, mantener_activa: true,
          conservar: vf.has(celdaClave(k, f)) ? ["pulso"] : []}));
        await api("/api/desarrollo/partes", {fila: f.i, sec: fuente, partes: lista});
      }
      partesTocadas = Math.max(partesTocadas, destinos.length);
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
    ideas.sel = {j, fila: "sec" + i, modo: "sec"}; escribirJSON("ideas_sel", ideas.sel);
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
