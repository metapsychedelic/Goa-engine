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

function datosDeParte(j) {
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
  const d = datosDeParte(j);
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
    const d = datosDeParte(t.j) || {};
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
  // La Relación justo encima de la hoja: el 🎲 y las «Otra» de la tarjeta quedan juntos.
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
  hoja.append(campoOctava(x, "octava"));
  if (f.id === "bajo") {   // el bajo deja espacio antes del cambio de escena (en esta parte)
    const fmt = (x) => !x ? "no" : `los últimos ${x} paso${x === 1 ? "" : "s"}${x === 4 ? " (un tiempo)" : x === 16 ? " (un compás)" : ""}`;
    const valor = el("span", {textContent: fmt(x.calla_antes || 0), style: "color:var(--mut)"});
    const r = el("input", {type: "range", min: 0, max: 16, step: 1, value: x.calla_antes || 0, "aria-label": "Calla antes del cambio de escena",
      oninput: () => { valor.textContent = fmt(parseInt(r.value, 10)); },
      onchange: () => { x.calla_antes = parseInt(r.value, 10); guardarCelda(); }});
    hoja.append(el("label", {className: "campo"}, [el("span", {className: "fila", style: "gap:8px"}, [el("b", {textContent: "Calla antes del cambio de escena", style: "font-weight:600"}), valor]), r]));
  }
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
    el("button", {type: "button", className: "prim", style: "min-height:56px;flex:1;font-size:17px;font-weight:700", textContent: "Otra",
      onclick: () => { const h = leerJSON("ideas_hist:" + ck, []); h.push(tomar(x)); escribirJSON("ideas_hist:" + ck, h.slice(-12)); x.seed = seedNueva(); guardarCelda(); renderIdeas(); }}),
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
  if (s.estilo === "roll") return hojaEscrita(hoja, p, f, s, ck);
  if (!s.activa) {
    hoja.append(el("p", {className: "mut", textContent: `La ${s.nombre} calla en ${p.nombre}. Préndela para buscarle ideas aquí.`}));
    return hoja;
  }
  if (ideas.misIdeas) return hojaMisIdeas(hoja, p, s);
  const vf = velFijas().has(ck);
  hoja.append(campo(vf ? "Velocidad (la elegiste tú: «Otra» la respeta)" : "Velocidad (la propone «Otra»; si la eliges tú, queda)",
    segmentado([["1", "Normal"], ["2", "½"], ["4", "¼"], ["8", "⅛"]], String(s.pulso || 1), (v) => {
      // La elegiste tú: ya no la decide la seed (también en la copia de una escena que no suena).
      if (String(s.ancla || "").split(",").includes("velocidad")) s.ancla = String(s.ancla).split(",").filter((m) => m !== "velocidad").join(",");
      s.pulso = parseInt(v, 10);
      if (!velFijas().has(ck)) alternar("ideas_vel", ck);
      guardarCelda(); renderIdeas();
    }, 4)));
  hoja.append(campoOctava(s, "octava_mano"));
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
  const nombrePerfil = ((PERFILES_APP || []).find((q) => q.id === perfil) || {}).nombre || perfil;
  if (cfg.vinculo) hoja.append(tickLink());
  const link = linkeados();
  hoja.append(el("div", {style: "display:flex;gap:8px"}, [
    el("button", {type: "button", textContent: "Mis ideas", style: "min-height:56px;flex:0 0 112px", onclick: () => { ideas.misIdeas = true; renderIdeas(); }}),
    el("button", {type: "button", className: "prim", disabled: ideas.ocupado, style: "min-height:56px;flex:1;font-size:17px;font-weight:700",
      textContent: ideas.ocupado ? "Buscando…" : `Otra idea · ${nombrePerfil}${link ? " · 🔗🎲" : ""}`,
      onclick: async () => { if (link) await seedRelacion(""); otraSeed(p, objActual(s), perfil); }}),
  ]));
  // Misma idea (mismas notas), otro ritmo: el groove de la sección (eco, fusas, tresillos, acentos),
  // otra velocidad dentro de su rango u otras notas que se caen. Cada toque, la variante siguiente.
  hoja.append(el("button", {type: "button", disabled: ideas.ocupado, style: "min-height:48px",
    textContent: `Otro ritmo · misma idea`, onclick: () => otroRitmo(p, s, perfil)}));
  // Azar completo: otro estilo y todos sus parámetros, velocidad incluida (o un step sequencer
  // escrito por la seed), sin salir del beat y sin mirar la sección.
  hoja.append(el("button", {type: "button", disabled: ideas.ocupado, style: "min-height:48px",
    textContent: `🎲 Todo nuevo (azar completo)${link ? " · 🔗🎲" : ""}`,
    onclick: async () => { if (link) await seedRelacion(""); todoNuevo(objActual(s), ck); }}));
  hoja.append(bloqueBiblioteca(s, rolDe(f.nombre)));
  hoja.append(el("button", {type: "button", style: "min-height:44px;color:#F2B866;background:none;border:none;font-weight:600",
    textContent: "Llevar a todo el tema →", onclick: () => llevarATodo([f.id])}));
  return hoja;
}

// Lead desde un clip de tu biblioteca de MIDIs (goa/biblioteca.py + goa/roll_seed.py): el clip
// queda escrito (step sequencer / piano roll) y de molde. Desde ahí «Otra» y el azar tocan su
// ritmo, sus largos y sus acentos con otras notas (siempre en la escala y la armonía del tema).
// Según el papel en la Relación, qué tipo de clip propone primero.
const BIB_POR_ROL = {protagonista: "melodia", melodico: "riff", contrapunto: "melodia", textura: "largas", pulso: "riff"};
// Estado que sobrevive a cada render: el tipo, el clip elegido (por tipo) y el compás de inicio;
// la lista de clips de cada tipo se pide una vez (no vuelve a la primera opción al redibujar).
const BIB_IDEAS = {tipo: "melodia", ultimoRol: null, elegido: {}, desde: {}, cache: {}, resumen: null, pidiendo: null};
async function bibPedir(tipo) {
  if (BIB_IDEAS.cache[tipo]) return BIB_IDEAS.cache[tipo];
  const d = await (await fetch("/api/biblioteca?tipo=" + encodeURIComponent(tipo))).json();
  BIB_IDEAS.resumen = d.resumen || {total: 0, tipos: {}, nombres_tipo: {}};
  BIB_IDEAS.cache[tipo] = d.clips || [];
  return BIB_IDEAS.cache[tipo];
}
// Al vuelo: elegir un clip (lista o flechas) lo escribe y lo deja de molde en la secuencia, y suena.
async function bibAplicar(s, c, desde) {
  const d = await (await fetch(`/api/biblioteca/molde?id=${encodeURIComponent(c.id)}&desde=${desde || 0}`)).json();
  if (d.error) throw new Error(d.error);
  const x = objActual(s), t = ideas.trabajo, texto = JSON.stringify(d.molde);
  Object.assign(x, {estilo: "roll", posicion: "todos", roll: texto, roll_molde: texto, roll_seed: true, roll_gen: x.seed, roll_estado: "", bib_molde: c.id});
  guardarCelda(t); renderIdeas();
}
function bloqueBiblioteca(s, rol) {
  rol = rol || "libre";
  if (rol !== BIB_IDEAS.ultimoRol) { BIB_IDEAS.ultimoRol = rol; if (BIB_POR_ROL[rol]) BIB_IDEAS.tipo = BIB_POR_ROL[rol]; }
  const papel = rol !== "libre" ? (ROLES_APP.find((r) => r[0] === rol) || [, ""])[1] : "";
  const titulo = papel ? `📂 Cargar un ${papel} de tu biblioteca de MIDIs` : "📂 Desde un clip de tu biblioteca de MIDIs";
  const caja = recordar(el("details", {}, [el("summary", {textContent: titulo, style: "min-height:40px;cursor:pointer;color:var(--txt2)"})]), "ideas-bib", !!papel);
  const cuerpo = el("div", {style: "display:flex;flex-direction:column;gap:8px;margin-top:6px"});
  caja.append(cuerpo);
  const pintar = () => {
    const tipo = BIB_IDEAS.tipo, clips = BIB_IDEAS.cache[tipo], r = BIB_IDEAS.resumen;
    if (!clips || !r) { cuerpo.replaceChildren(el("p", {className: "ayuda", textContent: "Cargando tu biblioteca…"})); return; }
    if (!r.total) { cuerpo.replaceChildren(el("p", {className: "ayuda", textContent: "Tu biblioteca está vacía: súbela en Ajustes → Biblioteca (la arma herramientas/biblioteca_midi.py en el PC)."})); return; }
    const x = objActual(s);
    const puesto = clips.findIndex((c) => c.id === x.bib_molde && String(x.roll_molde || "").trim());
    let i = clips.findIndex((c) => c.id === BIB_IDEAS.elegido[tipo]);
    if (i < 0) i = puesto >= 0 ? puesto : 0;
    const c = clips[i];
    const ocupado = () => BIB_IDEAS.pidiendo;
    const ir = async (k, desde) => {
      if (!clips.length || ocupado()) return;
      const n = (k + clips.length) % clips.length, cc = clips[n];
      BIB_IDEAS.elegido[tipo] = cc.id;
      if (desde == null) desde = Math.min(BIB_IDEAS.desde[cc.id] || 0, Math.max(0, cc.compases - Math.min(4, cc.compases)));
      BIB_IDEAS.desde[cc.id] = desde;
      BIB_IDEAS.pidiendo = cc.id;
      try { await bibAplicar(s, cc, desde); aviso(`Suena: ${cc.n}`); }
      catch (e) { aviso(e.message || "No se pudo", true); }
      finally { BIB_IDEAS.pidiendo = null; renderIdeas(); }
    };
    const selTipo = el("select", {"aria-label": "Tipo de clip", style: "min-height:44px",
      onchange: async (e) => { BIB_IDEAS.tipo = e.target.value; pintar(); await bibPedir(BIB_IDEAS.tipo).catch(() => null); pintar(); }},
      Object.entries(r.nombres_tipo).map(([k, t]) => el("option", {value: k, textContent: `${t} (${r.tipos[k] || 0})`, selected: k === tipo})));
    if (!clips.length) { cuerpo.replaceChildren(selTipo, el("p", {className: "ayuda", textContent: "No hay clips de ese tipo."})); return; }
    const lista = el("select", {"aria-label": "Clip", style: "min-height:48px;flex:1;min-width:0",
      onchange: (e) => ir(+e.target.value)},
      clips.map((cc, k) => el("option", {value: String(k), selected: k === i, textContent: `${k + 1}/${clips.length} · ${cc.n} · ${cc.compases} comp.${cc.pk ? " · " + cc.pk : ""}`})));
    const flecha = (txt, d, aria) => el("button", {type: "button", textContent: txt, "aria-label": aria, disabled: !!ocupado(),
      style: "min-width:52px;min-height:48px;font-size:20px", onclick: () => ir(i + d)});
    const nDesde = Math.max(1, c.compases - Math.min(4, c.compases) + 1);
    const desdeSel = el("select", {"aria-label": "Desde qué compás", style: "min-height:44px", onchange: (e) => ir(i, +e.target.value)},
      Array.from({length: nDesde}, (_, k) => el("option", {value: String(k), selected: k === (BIB_IDEAS.desde[c.id] || 0), textContent: `desde el compás ${k + 1}`})));
    const estado = ocupado() ? "Cargando…" : puesto === i ? `▶ Suena: ${c.n}` : "Elige con la lista o las flechas: suena al tiro";
    cuerpo.replaceChildren(selTipo,
      el("div", {style: "display:flex;gap:6px;align-items:center"}, [flecha("◀", -1, "Clip anterior"), lista, flecha("▶", 1, "Clip siguiente")]),
      desdeSel,
      el("p", {className: "ayuda", style: "margin:0", textContent: estado + " · Hasta 4 compases quedan escritos y de molde: «Otra» y el azar mantienen su ritmo y cambian las notas."}));
  };
  pintar();
  const pedir = async () => { try { await bibPedir(BIB_IDEAS.tipo); } catch (e) { BIB_IDEAS.resumen = BIB_IDEAS.resumen || {total: 0, tipos: {}, nombres_tipo: {}}; } pintar(); };
  if (!BIB_IDEAS.cache[BIB_IDEAS.tipo] || !BIB_IDEAS.resumen) {
    if (caja.open) pedir();
    caja.addEventListener("toggle", () => { if (caja.open && !BIB_IDEAS.cache[BIB_IDEAS.tipo]) pedir(); });
  }
  return caja;
}

// Step sequencer / piano roll: escrita a mano o, con «La seed escribe el patrón», cada seed escribe
// otro patrón (goa/roll_seed.py). Lo retocas en el editor; solo se reescribe al pedir otra.
function hojaEscrita(hoja, p, f, s, ck) {
  const abrir = el("button", {type: "button", textContent: "Abrir el editor ›", style: "min-height:48px",
    onclick: () => { motorSel = f.id; escribirLocal("motor", f.id); mostrar("motores"); renderMotores(); }});
  hoja.append(campoOctava(s, "octava_mano"));
  if (!s.roll_seed) {
    hoja.append(el("p", {className: "mut", style: "margin:0", textContent: "Step sequencer escrito a mano: sus notas no salen de la seed."}),
      el("button", {type: "button", className: "prim", style: "min-height:52px;font-weight:700", textContent: "Que la seed lo escriba",
        onclick: () => { s.roll_seed = true; s.roll_gen = ""; guardarCelda(); renderIdeas(); aviso("La seed escribe el patrón: tus notas de antes se van (Deshacer las trae)"); }}),
      el("button", {type: "button", disabled: ideas.ocupado, style: "min-height:48px",
    textContent: "🎲 Todo nuevo (azar completo)", onclick: () => todoNuevo(s, ck)}),
      bloqueBiblioteca(s, rolDe(f.nombre)), abrir);
    return hoja;
  }
  const hist = leerJSON("ideas_hist:" + ck, []);
  hoja.append(el("div", {style: "display:flex;align-items:center;justify-content:space-between;gap:8px;background:var(--bg2,#0F0D1D);border-radius:12px;padding:8px 12px"}, [
    el("div", {style: "display:flex;flex-direction:column;gap:2px;min-width:0"}, [
      el("span", {style: "font-family:ui-monospace,Menlo,monospace;font-size:18px", textContent: s.seed}),
      el("span", {className: "mut", style: "font-size:12px", textContent: "la seed escribe el step sequencer"})]),
    el("button", {type: "button", "aria-label": "Volver a la anterior", textContent: "↶", disabled: !hist.length, style: "min-width:44px;min-height:44px",
      onclick: () => { const h = leerJSON("ideas_hist:" + ck, []); const prev = h.pop(); if (!prev) return; escribirJSON("ideas_hist:" + ck, h); Object.assign(s, prev); guardarCelda(); renderIdeas(); }}),
  ]));
  const molde = !!String(s.roll_molde || "").trim();
  if (molde) hoja.append(el("div", {style: "display:flex;align-items:center;gap:8px"}, [
    el("span", {className: "mut", style: "flex:1;font-size:13px", textContent: "📌 Con molde (tu clip): «Otra» y el azar mantienen su ritmo, largos y acentos y cambian las notas."}),
    el("button", {type: "button", style: "min-height:44px", textContent: "Quitar molde",
      onclick: () => { const x = objActual(s), t = ideas.trabajo; x.roll_molde = ""; guardarCelda(t); renderIdeas(); aviso("Sin molde: la seed escribe todo"); }})]));
  if (cfg.vinculo) hoja.append(tickLink());
  hoja.append(el("button", {type: "button", className: "prim", style: "min-height:56px;font-size:17px;font-weight:700", textContent: (molde ? "Otra · mismo ritmo, otras notas" : "Otra") + (linkeados() ? " · 🔗🎲" : ""),
    onclick: async () => {
      if (linkeados()) await seedRelacion("");
      const x = objActual(s), t = ideas.trabajo;
      const h = leerJSON("ideas_hist:" + ck, []); h.push({seed: x.seed}); escribirJSON("ideas_hist:" + ck, h.slice(-12)); x.seed = seedNueva(); guardarCelda(t); renderIdeas(); }}),
    el("button", {type: "button", disabled: ideas.ocupado, style: "min-height:48px",
    textContent: molde ? "🎲 Todo nuevo (respeta el molde)" : "🎲 Todo nuevo (azar completo)", onclick: () => todoNuevo(s, ck)}),
    bloqueBiblioteca(s, rolDe(f.nombre)), abrir);
  return hoja;
}

// --- Relación entre secuencias (goa/vinculo.py) ---
// Arriba de la grilla: prender o apagar, la seed (🎲, ↶), densidad y registro a la vista y, en «más»,
// los demás ajustes, cada uno con su casilla «seed». Los papeles se eligen en la hoja de cada secuencia.
// Papeles con nombres de producción psy (las claves internas no cambian: protagonista = Lead…).
const ROLES_APP = [["libre", "Libre"], ["protagonista", "Lead"], ["melodico", "Riff"],
  ["contrapunto", "Respuesta"], ["textura", "Atmósfera"], ["pulso", "Pulso"]];
const ROL_CORTO = {protagonista: "lead", melodico: "riff", contrapunto: "resp", textura: "atm", pulso: "pulso"};
const ESTILOS_REL = [["", "Sin estilo"], ["goa", "Goa"], ["psy", "Psy"], ["hipnotico", "Hipnótico"]];
const AYUDA_ESTILO = {"": "Sin carriles: el registro solo separa las voces.",
  goa: "Carriles Goa: el Lead canta arriba (~D5), la Respuesta al medio, el Riff en C4.",
  psy: "Carriles psy moderno: Lead y Riff al medio (~A4 y ~A3), nada chillón.",
  hipnotico: "Carriles hipnóticos: todo más abajo y junto (Lead ~G4, Riff ~G3)."};
const AJUSTES_REL = [
  ["encuentro", "Encuentro", "Van separadas y atacan juntas cada 2, 4 u 8 compases (respiran justo antes)"],
  ["hocket", "Hocket", "El Lead y su pareja se reparten los pasos: una figura que viaja entre dos máquinas"],
  ["desfase", "Desfase", "Ciclos de distinto largo (12 o 14 contra 16): se desfasan y vuelven a calzar"],
  ["contrario", "Contrario", "Cuando el Lead sube, la Respuesta baja (y al revés)"],
  ["turnos", "Turnos", "Cada 4 u 8 compases el foco pasa a otra voz; las demás se alivianan"],
  ["parentesco", "Parentesco", "Acentos compartidos y, más arriba, frases que varían el motivo del Lead"],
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
  return campo("Papel en la relación (Libre = la Relación no la toca; vale en todas las partes)", segmentado(ROLES_APP, rolDe(nombre), (v) => ponerRol(nombre, v), 3));
}
function barraRelacion() {
  const v = cfg.vinculo;
  if (!v) return null;
  const decide = new Set(String(v.decide || "").split(",").filter(Boolean));
  const histR = leerJSON("rel_hist", []);
  const pedirSeed = (seed) => seed ? seedRelacion(seed) : dadoRelacion();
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
      onclick: () => { const h = leerJSON("rel_hist", []); const s = h.pop(); escribirJSON("rel_hist", h); if (s) pedirSeed(s); }}) : null,
    v.activo ? el("button", {type: "button", "aria-label": "Otra seed de relación", textContent: "🎲", style: "min-width:44px;min-height:44px", onclick: () => pedirSeed("")}) : null,
    el("button", {type: "button", className: v.activo ? "prim" : "", "aria-pressed": v.activo ? "true" : "false", style: "min-height:44px",
      textContent: v.activo ? "Prendida" : "Apagada", onclick: () => { v.activo = !v.activo; guardar(); renderIdeas(); }}),
  ].filter(Boolean)));
  if (!v.activo) {
    tarjeta.append(el("p", {className: "mut", style: "margin:0;font-size:13px", textContent: "Apagada: cada secuencia suena como siempre. Prendida, solo cambian las secuencias a las que les des un papel (en su hoja): se acomodan a las demás, que siguen igual."}));
    return tarjeta;
  }
  tarjeta.append(
    barra("densidad", "Densidad", -1, (x) => x === 0 ? "como viene" : (x > 0 ? "+" : "−") + Math.round(Math.abs(x) * 100) + " %", false),
    barra("registro", "Registro", 0, (x) => x === 0 ? "donde caigan" : x < 0.5 ? `${pct(x)} · un poco separadas` : `${pct(x)} · cada una en su franja`, false),
    campo("Estilo · carriles de registro por papel", segmentado(ESTILOS_REL, v.estilo || "", (x) => { v.estilo = x; guardar(); renderIdeas(); }, 4)),
    ayuda(AYUDA_ESTILO[v.estilo || ""]));
  const mas = recordar(el("details", {}, [el("summary", {textContent: "Más ajustes de la relación", style: "min-height:36px;cursor:pointer;color:var(--txt2)"})]), "relacion-mas", false);
  mas.append(...AJUSTES_REL.map(([k, texto, detalle]) => el("div", {}, [barra(k, texto, 0, pct, true), el("p", {className: "ayuda", style: "margin:0 0 6px", textContent: detalle})])),
    ayuda("Con la casilla «seed» marcada, ese ajuste lo elige la seed (🎲). Si lo mueves a mano, pasa a ser tuyo. Cada seed prende de 2 a 4 maneras de relacionarse."));
  tarjeta.append(mas);
  if (!Object.keys(rolesDe()).length) tarjeta.append(el("p", {className: "mut", style: "margin:0;font-size:12px", textContent: "Todas libres: la Relación no cambia nada. Toca una celda y dale un papel solo a las que quieras que se relacionen (las demás quedan como están)."}));
  return tarjeta;
}

// Todo lo de una secuencia (para ↶ y Mis ideas), menos el estado del editor del piano roll.
const fotoSec = (s) => JSON.parse(JSON.stringify(Object.fromEntries(Object.entries(s).filter(([k]) => k !== "roll_estado"))));
// Azar completo (POST /api/todo_nuevo): la secuencia entera nueva. Respeta la velocidad elegida a mano.
async function pedirTodoNuevo(s, ck) {
  const r = await api("/api/todo_nuevo", {sec: s, pulso: ck && velFijas().has(ck) ? (s.pulso || 1) : undefined});
  Object.assign(s, r.cambios);
  if (ck) { const res = leerJSON("ideas_res", {}); res[ck + "@" + r.seed] = r.resumen; escribirJSON("ideas_res", res); }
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

// Octava de un solo elemento: sube o baja esa secuencia (o el bajo, o los pads) sin tocar su seed
// ni las demás. En las secuencias es `octava_mano`, que se suma a la de la seed y ninguna seed cambia.
function campoOctava(x, clave) {
  const op = [["-2", "−2"], ["-1", "−1"], ["0", "0"], ["1", "+1"], ["2", "+2"]];
  return campo("Octava (solo esta; la seed no la cambia)", segmentado(op, String(x[clave] || 0), (v) => {
    x[clave] = parseInt(v, 10); guardarCelda(); renderIdeas();
  }, 5));
}

// --- Link (solo en la tarjeta de la secuencia en Ideas) ---
// Un tick, apagado de entrada (`vinculo.anclada`). Linkeados, apretar uno aprieta el otro: las
// «Otra» de la tarjeta (Otra idea, Todo nuevo) hacen también el 🎲 de la Relación, y el 🎲 hace
// también «Otra idea» en la secuencia abierta. Cada botón hace exactamente lo de siempre.
const linkeados = () => !!(cfg.vinculo && cfg.vinculo.anclada);
function tickLink() {
  const on = linkeados();
  return el("label", {style: "display:flex;align-items:center;gap:10px;min-height:44px;font-size:14px"}, [
    el("input", {type: "checkbox", checked: on, "aria-label": "Linkear las seeds de la tarjeta con el dado de la relación",
      onchange: (e) => { cfg.vinculo.anclada = e.target.checked; if (e.target.checked) cfg.vinculo.activo = true; guardar(); renderIdeas(); }}),
    el("span", {textContent: on ? `🔗 Linkeada con la Relación (${cfg.vinculo.seed || "—"}): sus seeds cambian juntas` : "🔗 Linkear con el 🎲 de la Relación"})]);
}
// La secuencia de la tarjeta tal como está ahora (después de redibujar, la de una parte que no
// suena es una copia nueva).
const objActual = (s) => (ideas.trabajo && ideas.trabajo.obj) || s;
// 🎲 de la Relación: una seed nueva ("") o una anterior (↶). Se guarda al tiro: si después se
// guarda una celda, su recarga ya trae la seed nueva.
async function seedRelacion(seed) {
  const v = cfg.vinculo;
  const decide = String(v.decide || "").split(",").filter(Boolean);
  try {
    const r = await api("/api/vinculo/seed", {seed: seed || "", decide});
    if (!seed) { const h = leerJSON("rel_hist", []); h.push(v.seed); escribirJSON("rel_hist", h.slice(-20)); }
    v.seed = r.seed; Object.assign(v, r.ajustes);
    guardar(); await enviarPendiente();
    renderIdeas();
  } catch (e) { aviso(e.message || "No se pudo", true); }
}
// El 🎲 de la barra: linkeado, hace también «Otra idea» en la secuencia abierta.
async function dadoRelacion() {
  await seedRelacion("");
  const t = ideas.trabajo;
  if (linkeados() && ideas.sel && ideas.sel.modo === "parte" && suena(ideas.sel.j)) return otraParte(ideas.sel.j, false);
  if (!linkeados() || !t || !ideas.sel || ideas.sel.modo !== "sec" || !t.f || !esSec(t.f) || !prendida(t.f, t.obj)) return;
  if (t.obj.estilo === "roll") {   // la «Otra» de su tarjeta: otra seed (solo si la seed escribe)
    if (!t.obj.roll_seed) return;
    const ck = celdaClave(t.j, t.f), h = leerJSON("ideas_hist:" + ck, []);
    h.push({seed: t.obj.seed}); escribirJSON("ideas_hist:" + ck, h.slice(-12));
    t.obj.seed = seedNueva(); guardarCelda(t); return renderIdeas();
  }
  const p = cfg.parte[t.j];
  otraSeed(p, t.obj, adivinarPerfil(p));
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
  const suenan = secs.filter((f) => de(f)[f.on]);   // también el step sequencer / piano roll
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
  if (cfg.vinculo) hoja.append(tickLink());
  const link = linkeados(), nombres = mutan.map((f) => f.nombre).join(", ");
  hoja.append(el("button", {type: "button", className: "prim", disabled: ideas.ocupado || mutan.length < 1, style: "min-height:56px;font-size:17px;font-weight:700",
    textContent: ideas.ocupado ? "Buscando…" : mutan.length ? `Otra · ${nombres}${link ? " · 🔗🎲" : ""}` : suenan.length ? "Marca algo que mute" : "Prende al menos un instrumento",
    onclick: async () => { if (link) await seedRelacion(""); otraParte(j, false); }}));
  // Azar completo para toda la parte: cada una por su lado, con todos los estilos (piano roll y
  // step incluidos) y parámetros, sin salir del beat. El bajo y los pads, otra seed.
  if (mutan.length) hoja.append(el("button", {type: "button", disabled: ideas.ocupado, style: "min-height:48px",
    textContent: `🎲 Todo nuevo · ${nombres}${link ? " · 🔗🎲" : ""}`,
    onclick: async () => { if (link) await seedRelacion(""); otraParte(j, true); }}));
  hoja.append(el("button", {type: "button", style: "min-height:44px;color:#F2B866;background:none;border:none;font-weight:600",
    textContent: "Llevar a todo el tema →", onclick: () => llevarATodo(mutan.map((f) => f.id))}));
  return hoja;
}

// «Otra» de toda la parte (la que suena): la Formación para lo que muta (las escritas, azar
// completo). Con `todo`, azar completo para cada secuencia que muta y otra seed para bajo y pads.
async function otraParte(j, todo) {
  const secs = filasIdeas(true), quedan = new Set(leerJSON("ideas_quedan", []));
  const mutan = secs.filter((f) => f.obj && f.obj[f.on] && !quedan.has(f.clave));
  if (!mutan.length || ideas.ocupado) return;
  ideas.ocupado = true; renderIdeas();
  try {
    await enviarPendiente();
    const azar = mutan.filter((f) => esSec(f) && (todo || f.obj.estilo === "roll"));
    const resto = mutan.filter((f) => !azar.includes(f));
    for (const f of azar) await pedirTodoNuevo(f.obj, celdaClave(j, f));
    if (todo) for (const f of resto) f.obj.seed = seedNueva();
    if (azar.length || todo) { guardar(); await enviarPendiente(); }
    if (!todo && resto.length) await api("/api/formacion", {seed: seedNueva(), motores: resto.map((f) => f.id)});
    await recargar(true);
  } catch (e) { aviso(e.message || "No se pudo", true); }
  ideas.ocupado = false; renderIdeas();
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
