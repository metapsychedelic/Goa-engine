// Yantra · Editores de cada motor: pads, bajo, secuencias, diálogo, FX, tocado y clips.
// Scripts clásicos en orden: comparten el ámbito global con los demás archivos de js/.
// --- Motores: uno a la vez, todos con la misma forma ---

// La lista de motores en el orden que elegiste («Ordenar»). Solo es cómo se ve: el orden
// interno de las secuencias (escenas, nano, «calla donde ataca la primera») no cambia.
// Lo que no está en el orden (una secuencia nueva) va donde iría de fábrica; si renombraste
// una secuencia, toma el lugar del nombre que ya no existe.
const claveOrden = (m) => m[0].startsWith("sec") ? "sec:" + m[1] : m[0];
// Hasta dónde sube el bajo: semitonos sobre la raíz (lo mismo que en controles.js)
const ALTOS_BAJO = [[24, "Como el estilo"], [0, "Nada: solo la raíz"], [1, "♭2 (1 semitono)"], [2, "2.ª (2)"], [3, "♭3 (3)"], [4, "3.ª (4)"], [5, "4.ª (5)"], [6, "♭5 (6)"], [7, "5.ª (7)"], [8, "♭6 (8)"], [9, "6.ª (9)"], [10, "♭7 (10)"], [11, "7.ª (11)"], [12, "Octava (12)"]];
function ordenar(lista) {
  const orden = String((cfg.app && cfg.app.orden) || "").split(",").filter(Boolean);
  if (!orden.length) return lista;
  const claves = lista.map(claveOrden);
  const huerfanas = orden.filter((k) => k.startsWith("sec:") && !claves.includes(k));
  const nuevas = lista.filter((m) => !orden.includes(claveOrden(m)) && m[0].startsWith("sec"));
  const vale = orden.map((k) => (huerfanas.length === 1 && nuevas.length === 1 && k === huerfanas[0]) ? claveOrden(nuevas[0]) : k);
  const res = vale.map((k) => lista.find((m) => claveOrden(m) === k)).filter(Boolean);
  lista.forEach((m, i) => {
    if (res.includes(m)) return;
    const antes = lista.slice(0, i).reverse().find((x) => res.includes(x));
    res.splice(antes ? res.indexOf(antes) + 1 : 0, 0, m);
  });
  return res;
}
function guardarOrden(lista) {
  cfg.app = cfg.app || {};
  cfg.app.orden = lista.map(claveOrden).join(",");
  guardar();
}
let ordenando = false;

function motores() { return ordenar(motoresDeFabrica()); }
function motoresDeFabrica() {
  // [clave, nombre corto, objeto de config, clave del activo]
  const lista = [["pads", "Pads", cfg.pads, "activo"], ["bajo", "Bajo", cfg.bajo, "activo"]];
  cfg.secuencia.forEach((s, i) => lista.push(["sec" + i, s.nombre, s, "activa"]));
  lista.push(["dialogo", "Diálogo", cfg.dialogo, "activo"]);
  lista.push(["fx", "FX", cfg.fx, "activo"]);
  if (cfg.texturas) lista.push(["texturas", "Texturas", cfg.texturas, "activo"]);
  if (cfg.obertura) lista.push(["obertura", "Obertura", cfg.obertura, "activo"]);
  if (cfg.looper) lista.push(["looper", "Looper", cfg.looper, "activo"]);
  if (cfg.circuit) lista.push(["circuit", "Circuit", cfg.circuit, "activo"]);
  if (cfg.tocado) lista.push(["tocado", "Tocado", cfg.tocado, "activo"]);
  if (cfg.stomp) lista.push(["stomp", "Stomp", cfg.stomp, "activo"]);
  return lista;
}

let motorSel = leerLocal("motor", "pads");

// --- Edición de escenas ---
// «Editar» en una escena o parte: suena, y todo lo que muevas queda guardado en ella al
// momento (el motor lo copia en cada cambio). Arriba, una franja dice qué escena editas,
// con «Descartar» (vuelve a como estaba al entrar) y «Listo». Los puntos en las pestañas
// marcan qué motores cambiaron: editando, contra cómo estaba la escena al entrar; si no,
// contra la última escena que lanzaste.
let edicion = null;   // {escena, nombre, original (datos de la escena al entrar)}
const RUTEO = new Set(["salida", "canal", "capa_canal", "disparo", "escucha", "nombre", "cc_corte", "cc_resonancia", "cc_filtro", "filtro_reposo", "parar", "nivel", "canal_cuerdas", "canal_cuernos", "canal_coro", "canal_percusion", "canal_control", "nota_taiko", "nota_tambor", "nota_golpe", "puerto", "borrador", "reloj", "presets"]);
function referenciaEscena() {
  if (edicion) return edicion.original;
  const i = cfg && cfg.forma.escena;
  if (i === undefined || i < 0 || !cfg.escena[i]) return null;
  try { return JSON.parse(cfg.escena[i].datos); } catch (e) { return null; }
}
function difiere(vivo, guardado) {
  if (!vivo || !guardado) return false;
  for (const k in guardado) {
    if (RUTEO.has(k) || !(k in vivo)) continue;
    if (JSON.stringify(vivo[k]) !== JSON.stringify(guardado[k])) return true;
  }
  return false;
}
function motorCambiado(clave, ref) {
  ref = ref === undefined ? referenciaEscena() : ref;
  if (!ref || !cfg) return false;
  if (clave.startsWith("sec")) { const i = parseInt(clave.slice(3)); return difiere(cfg.secuencia[i], (ref.secuencia || [])[i]); }
  const secciones = clave === "dialogo" ? ["dialogo", "llamada", "respuesta"] : [clave];
  return secciones.some((s) => difiere(cfg[s], ref[s]));
}
function marcarCambios() {
  const ref = referenciaEscena();
  document.querySelectorAll(".selector button[data-motor]").forEach((b) => b.classList.toggle("cambiado", motorCambiado(b.dataset.motor, ref)));
  const arm = document.querySelector("nav.tabs button[data-vista=armonia]");
  if (arm) arm.classList.toggle("cambiado", !!ref && difiere(cfg.musica, ref.musica));
  const mot = document.querySelector("nav.tabs button[data-vista=motores]");
  if (mot) mot.classList.toggle("cambiado", !!ref && motores().some(([c]) => motorCambiado(c, ref)));
}
async function entrarEdicion(datos) {
  try {
    await cuidarSueltos();
    await api("/api/editar", datos); await recargar(); await estado();
    aviso("Editando: lo que muevas queda guardado en la escena");
  } catch (e) { aviso(e.message, true); }
}
// La franja de arriba está en el flujo de la página: si aparece, se va o cambia de alto,
// todo lo de abajo se corre y un toque cae en otro lado (en el teléfono el navegador no
// compensa solo). Se corrige el scroll en la misma cantidad: lo que tocas queda quieto.
function pintarEdicion(e) {
  const caja = $("edicion_caja");
  const antes = caja.hidden ? 0 : caja.offsetHeight;
  pintarEdicionAdentro(e);
  const despues = caja.hidden ? 0 : caja.offsetHeight;
  if (despues !== antes && window.scrollY > 0) window.scrollBy(0, despues - antes);
}
function pintarEdicionAdentro(e) {
  const cab = document.querySelector("header.top");
  if (cab) document.documentElement.style.setProperty("--alto-cab", cab.offsetHeight + "px");
  const b = $("edicion");
  if (!b.firstChild) {
    b.append(el("span", {className: "t"}),
      el("button", {type: "button", className: "b-guardar", textContent: "Guardar como escena", onclick: async () => { await guardarEscena(null); }}),
      el("button", {type: "button", className: "b-descartar", textContent: "Descartar", onclick: async () => {
        const f = fotoPartes(), nombre = edicion.nombre;
        try { await enviarPendiente(); await api("/api/editar/descartar"); await recargar(); await estado();
          avisoDeshacer(`«${nombre}» como estaba`, () => volverPartes(f)); } catch (x) { aviso(x.message, true); } }}),
      el("button", {type: "button", className: "prim b-listo", textContent: "Listo", onclick: async () => {
        try { await api("/api/editar/listo"); await recargar(); await estado(); aviso(`«${edicion ? edicion.nombre : "Escena"}» guardada`); } catch (x) { aviso(x.message, true); } }}));
  }
  const ver = (clase, si) => { b.querySelector(clase).hidden = !si; };
  if (!e) {
    if (edicion) { edicion = null; marcarCambios(); }
    document.querySelectorAll("button.escena.editando").forEach((x) => x.classList.remove("editando"));
    // Sin escena que suene: lo que muevas no queda en ninguna. Si ya moviste algo, lo dice.
    if (!cambiosSueltos) { $("edicion_caja").hidden = true; return; }
    b.querySelector(".t").replaceChildren(el("b", {textContent: "Cambios sueltos"}), el("br"),
      el("span", {className: "mut", textContent: "No están en ninguna escena: guárdalos para no perderlos"}));
    ver(".b-guardar", true); ver(".b-descartar", false); ver(".b-listo", false);
    $("edicion_caja").hidden = false;
    return;
  }
  cambiosSueltos = false;
  if (!edicion || edicion.escena !== e.escena) {
    edicion = {escena: e.escena, original: null};
    api("/api/editar/original").then((r) => { if (edicion && r.original) { edicion.original = JSON.parse(r.original); marcarCambios(); } }).catch(() => {});
  }
  edicion.nombre = e.nombre; edicion.auto = !!e.auto;
  b.querySelector(".t").replaceChildren(el("b", {textContent: `${e.auto ? "Cambiando" : "Editando"} «${e.nombre}»`}), el("br"),
    el("span", {className: "mut", textContent: e.cambios ? "Con cambios · se guardan solos" : "Lo que muevas se guarda solo"}));
  ver(".b-guardar", false);
  ver(".b-descartar", !(cfg && cfg.cancion.activa));   // siempre en su lugar (sin cambios, apagado); en canción: Deshacer
  b.querySelector(".b-descartar").disabled = !e.cambios;
  ver(".b-listo", !e.auto);
  $("edicion_caja").hidden = false;
  document.querySelectorAll("button.escena[data-escena]").forEach((x) => x.classList.toggle("editando", Number(x.dataset.escena) === e.escena));
}
// Sonando sin escena (modo libre): ¿moviste algo? Antes de lanzar una escena o una parte,
// que encima pisaría eso, se ofrece guardarlo. Devuelve false si prefieres no lanzar.
let cambiosSueltos = false;
async function cuidarSueltos() {
  if (!cambiosSueltos || edicion) return true;
  if (confirm("Lo que armaste suelto no está en ninguna escena y se perdería.\n\nAceptar: guardarlo como escena nueva · Cancelar: seguir sin guardarlo")) {
    await guardarEscena(null);
  }
  cambiosSueltos = false;
  return true;
}

function renderSelector() {
  const sel = $("selector"); sel.innerHTML = "";
  const lista = motores();
  if (!lista.some((m) => m[0] === motorSel)) motorSel = "pads";
  if (ordenando) {
    // Ordenar: cada motor con ‹ › para correrlo un lugar. Tocar «Listo» vuelve a la lista normal.
    lista.forEach((m, i) => {
      const mover = (d) => { const l = lista.slice(); const [x] = l.splice(i, 1); l.splice(i + d, 0, x); guardarOrden(l); renderSelector(); };
      sel.append(el("div", {className: "orden-item"}, [
        el("button", {type: "button", textContent: "‹", disabled: i === 0, "aria-label": `Mover ${m[1]} antes`, onclick: () => mover(-1)}),
        el("span", {textContent: m[1]}),
        el("button", {type: "button", textContent: "›", disabled: i === lista.length - 1, "aria-label": `Mover ${m[1]} después`, onclick: () => mover(1)})]));
    });
    sel.append(el("button", {type: "button", className: "mas", textContent: "Listo", onclick: () => { ordenando = false; renderSelector(); }}),
      el("button", {type: "button", className: "mas", textContent: "De fábrica", title: "Volver al orden de fábrica",
        onclick: () => { cfg.app.orden = ""; guardar(); renderSelector(); }}));
    return;
  }
  for (const [clave, nombre, obj, k] of lista) {
    sel.append(el("button", {type: "button", role: "tab", textContent: nombre, "aria-selected": clave === motorSel ? "true" : "false",
      className: (obj[k] ? "" : "apagado") + (motorCambiado(clave) ? " cambiado" : ""), "data-motor": clave, onclick: () => { motorSel = clave; escribirLocal("motor", clave); renderMotores(); }}));
  }
  if (cfg.secuencia.length < 8) {
    sel.append(el("button", {type: "button", className: "mas", textContent: "+", "aria-label": "Añadir secuencia", title: "Añadir secuencia", onclick: () => agregarSecuencia()}));
  }
  sel.append(el("button", {type: "button", className: "mas", textContent: "⇅", "aria-label": "Ordenar la lista", title: "Ordenar la lista", onclick: () => { ordenando = true; renderSelector(); }}));
}

function renderFormacion() {
  // La Formación vive ahora en Ideas → «Toda la parte» (una seed para las que suenan, sin pisarse).
  const caja = $("formacion_caja"); if (caja) { caja.innerHTML = ""; caja.hidden = true; }
}

function renderMotores() { sinSaltos(renderMotoresAhora); }
let vistaSimple = leerLocal("motores:simple", "1") === "1";   // Yantra 2: parte en Simple
function renderMotoresAhora() {
  renderFormacion();
  renderSelector();
  const panel = $("motor_panel"); panel.innerHTML = "";
  panel.append(el("div", {className: "chips", role: "group", "aria-label": "Vista", style: "margin-bottom:8px"}, [["0", "Completo"], ["1", "Simple"]].map(([v, t]) =>
    el("button", {type: "button", textContent: t, "aria-pressed": (vistaSimple ? "1" : "0") === v ? "true" : "false",
      onclick: () => { vistaSimple = v === "1"; escribirLocal("motores:simple", v); renderMotores(); }}))));
  const nodos = motorSel === "pads" ? panelPads().filter(Boolean) : motorSel === "bajo" ? panelBajo() : motorSel === "dialogo" ? panelDialogo()
    : motorSel === "fx" ? panelFx() : motorSel === "texturas" ? panelTexturas() : motorSel === "obertura" ? panelObertura()
    : motorSel === "looper" ? panelLooper() : motorSel === "circuit" ? panelCircuit() : motorSel === "tocado" ? panelTocado()
    : motorSel === "stomp" ? panelStomp() : panelSecuencia(parseInt(motorSel.slice(3)));
  panel.append(...(vistaSimple ? vozSimple(nodos) : nodos));   // Yantra 2: la vista simple deja lo esencial; «Avanzado» abre todo
  // «Copiar a otras partes…» igual en todos los motores, al final.
  if (cfg.parte && cfg.parte.length) {
    const m = motores().find((x) => x[0] === motorSel);
    const nombre = motorSel.startsWith("sec") ? `la secuencia ${m[1]}` : `el motor ${m[1]}`;
    panel.append(el("div", {style: "display:flex;flex-direction:column"}, [
      el("button", {type: "button", textContent: "Copiar a otras partes…", onclick: () => copiarMotorA(motorSel, nombre)})]));
  }
  if (vista === "ideas" && typeof renderIdeas === "function") renderIdeas();   // la misma secuencia, en Ideas
}

function cabMotor(titulo, sub, obj, k, extra, accion) {
  const estado = el("span", {className: "pill", "data-salida": obj.salida || "", style: "display:none"});
  const chk = el("input", {type: "checkbox", className: "switch", checked: !!obj[k], "aria-label": `Activar ${titulo}`,
    onchange: () => { obj[k] = chk.checked; renderSelector(); renderMutes(); guardar(); }});
  return el("div", {className: "cabmotor"}, [
    el("div", {className: "tit"}, [el("b", {textContent: titulo}), el("span", {textContent: sub})]),
    el("div", {style: "display:flex;align-items:center;gap:8px;flex:none"}, [accion || null, extra || (obj.salida ? estado : null), el("label", {}, ["Activo", chk])]),
  ]);
}

// Botón pequeño (espiral que vuelve al centro) en la cabecera de cada secuencia.
const ICONO_FABRICA = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 12m-1.5 0a1.5 1.5 0 1 1 3 0a3.5 3.5 0 1 1 -7 0a5.5 5.5 0 1 1 11 0a7.5 7.5 0 1 1 -15 0"/><polyline points="1.6 9.5 1.5 12.2 4 11"/></svg>';
function botonFabrica(i, s) {
  return botonRestaurar(`la secuencia ${s.nombre}`, `Secuencia ${s.nombre}`, {motor: "secuencia", fila: i},
    "Queda pura: el patrón de su seed tal cual, en las 16 semicorcheas y sin armonía guiada. Se mantienen su salida MIDI, canal, nombre y seed, y las otras secuencias no cambian.");
}
const FABRICA = {
  pads: ["los pads", "Pads", "Se mantienen su salida MIDI, canal, programa, nota larga, género, seed y si suenan."],
  bajo: ["el bajo", "Bajo", "Se mantienen su salida MIDI, canal, programa, nota larga, género, seed y el CC del filtro de su sinte."],
  dialogo: ["la llamada y respuesta", "Llamada y respuesta", "Vuelven las dos voces. Se mantienen sus salidas MIDI, canales, programas, la nota larga, la entrada que escucha, el género y la seed."],
  fx: ["el FX", "FX", "Se mantienen su salida MIDI, canal, programa, nota larga, género, seed y el CC del corte."],
  texturas: ["las texturas", "Texturas", "Se mantienen su salida MIDI, canal, programa, nota larga, seed y el CC que respira."],
  obertura: ["la obertura", "Obertura", "Se mantienen su salida MIDI y la seed; vuelven los canales, notas y escenas de fábrica."],
  tocado: ["el tocado", "Tocado", "No borra lo grabado. Se mantienen su salida MIDI, canal, programa y seed."],
  looper: ["el looper", "Looper", "Queda sin loop elegido. Se mantienen su salida MIDI, canal y el slot vacío para callar."],
  circuit: ["la mezcla de la Circuit", "Circuit", "Los envíos vuelven a «no tocar» y el filtro maestro se apaga. Se mantienen la salida MIDI y el canal de proyecto."],
};
function botonFabricaMotor(motor) {
  const [quien, titulo, conserva] = FABRICA[motor];
  return botonRestaurar(quien, titulo, {motor}, conserva);
}
function botonRestaurar(quien, titulo, datos, conserva) {
  const b = el("button", {type: "button", className: "icono-mini", title: "Restaurar ajustes de fábrica",
    "aria-label": `Restaurar ajustes de fábrica de ${quien}`,
    onclick: async () => {
      try { await enviarPendiente(); const d = await api("/api/fabrica", datos); await recargar(); estado();
        if (d.igual) aviso(`${titulo} ya estaba en ajustes de fábrica`); else avisoDeshacer(`${titulo} en ajustes de fábrica`, deshacerUltimo); }
      catch (e) { aviso(e.message, true); }
    }});
  b.innerHTML = ICONO_FABRICA;
  return b;
}

// Deshacer (cabecera): un paso atrás por toque. Antes manda lo que quedó esperando (el
// último deslizador movido) para que eso también se pueda deshacer.
async function deshacer() {
  const b = $("deshacer");
  b.disabled = true;
  try {
    await enviarPendiente();
    const d = await api("/api/deshacer", {});
    await recargar();
    aviso("Deshecho: " + d.deshecho);
    b.disabled = !d.quedan;
  } catch (e) { aviso(e.message, true); estado(); }
}

function salidaTexto(obj) {
  const canal = obj.disparo ? ` · nota larga canal ${obj.disparo}` : "";
  return `${obj.salida} · canal ${obj.canal}${canal}`;
}

function armoniaTexto(obj) {
  return guiadaDe(obj) ? "sigue la armonía" : "armonía libre";
}

// --- Pads ---

function panelPads() {
  const p = cfg.pads;
  const select = (opciones, k) => {
    const s = el("select", {onchange: () => { p[k] = s.value; guardar(); }});
    for (const [v, t] of opciones) s.append(el("option", {value: v, textContent: t, selected: v === p[k]}));
    return s;
  };
  const pulso = deslizador(p, "pulso", "Pulso", 0, 8, 1, (v) => v === 0 ? "sostenidos"
    : p.ritmo === "stabs" ? `stabs · ritmo ${((v - 1) % 4) + 1}` : `${v} golpe${v > 1 ? "s" : ""} por compás`);
  pulso.querySelector("input").addEventListener("change", () => renderMotores());
  return [
    cabMotor("Pads y drones", `${p.salida} · canal ${p.canal} · ${p.suenan ? "guían la armonía" : "callados, solo guían"}`, p, "activo", null, botonFabricaMotor("pads")),
    // ¿Por qué no suenan? Activos pero mudos: «Suenan» apagado, o la energía los calla en las partes fuertes.
    p.activo && (!p.suenan || (cfg.forma && cfg.forma.pads_por_energia)) ? el("div", {className: "nota-aviso", style: "display:flex;gap:8px;align-items:center;justify-content:space-between;border:1px solid #F2B866;border-radius:12px;padding:8px 10px"}, [
      el("span", {style: "font-size:13px", textContent: !p.suenan ? "Están activos pero en silencio: solo guían la armonía («Suenan» apagado)."
        : "«Armonía según la energía» está prendida: en las partes fuertes (energía alta) se callan solos."}),
      el("button", {type: "button", className: "prim", textContent: "Que suenen", onclick: () => {
        p.suenan = true; if (cfg.forma) cfg.forma.pads_por_energia = false; guardar(); renderMotores(); aviso("Pads sonando"); }})]) : null,
    campo("Textura", segmentado([["acordes","Acordes"],["nota","Nota sola"],["raiz_acorde","Raíz + acorde"]], p.textura || "acordes",
      (v) => { p.textura = v; renderMotores(); guardar(); }, 3)),
    ayuda(p.textura === "nota" ? "Solo la raíz de cada acorde, grave: una guía clara de la progresión para programar encima."
      : p.textura === "raiz_acorde" ? "El acorde con su raíz una octava abajo. Ocupa una voz del sinte." : "Acordes completos."),
    campo("Pads profundos", segmentado([["i_bII|frigio", "Hipnótico"], ["drone_modal|frigio", "Con bajada"], ["i_bII_bVII_i|frigio_dominante", "Oriental"]],
      p.octava === -1 && p.apertura === "cerrada" ? `${p.progresion}|${cfg.musica.escala}` : "", (v) => {
        const [progresion, escala] = v.split("|");
        Object.assign(p, {progresion, acorde: "quintas", textura: "raiz_acorde", apertura: "cerrada", octava: -1, cambia_cada: 8,
          variacion: 0, suspensiones: 0, pulso: 0, ritmo: "euclides", azar: false, drone: false});
        cfg.musica.escala = escala;
        if (cfg.armonia_tema) cfg.armonia_tema.escala = escala;
        renderMotores(); guardar(); }, 3)),
    ayuda("Graves y sin sorpresas, un acorde cada 8 compases. También cambian la escala de todo el tema."),
    bloqueVariante(p, "pads", "pads"),
    el("div", {className: "card principales"}, [
      el("label", {className: "campo"}, ["Progresión", (() => {
        const sep = Combinaciones.separar(cfg.musica.escala, PROGRESIONES.map((x) => x[0])), s = el("select", {onchange: () => { p.progresion = s.value; guardar(); }},
          [["Firmes en esta escala", sep.firmes], ["Tensas en esta escala (algún acorde inestable)", sep.tensas]].filter(([, ks]) => ks.length).map(([t, ks]) => el("optgroup", {label: t},
            PROGRESIONES.filter((x) => ks.includes(x[0])).map(([v, n]) => el("option", {value: v, textContent: n, selected: v === p.progresion})))));
        s.addEventListener("change", () => renderMotores()); return s; })()]),
      casilla(p, "azar", "Al azar", "Parte de la progresión elegida y la va variando: la primera vuelta suena tal cual y después cambia uno o dos acordes por otros de la escala.", () => renderMotores()),
      p.azar ? campo("Nueva variación cada (vueltas de la progresión)", segmentado([["1","1"],["2","2"],["4","4"]], String(p.azar_cada || 2), (v) => { p.azar_cada = parseInt(v); guardar(); }, 3)) : null,
      p.azar ? campo("Cómo varía", segmentado([["cambiar", "Cambia 1 o 2 acordes"], ["caminar", "Camina por el grafo"], ["una_nota", "Una nota por vez"]], p.azar_modo || "cambiar", (v) => { p.azar_modo = v; renderMotores(); guardar(); }, 3)) : null,
      p.azar && p.azar_modo === "una_nota" ? ayuda("Neo-riemanniano dentro de la escala: cada acorde comparte dos notas con el anterior y mueve una sola voz (las relaciones R y L). Muy ligado, ideal para psy chill y ambient. Usa el grafo y la atracción para elegir entre ellos.") : null,
      p.azar && ["caminar", "una_nota"].includes(p.azar_modo) ? deslizador(p, "atraccion", "Atracción a la i", 0, 1, 0.05, (v) => v === 0 ? "libre" : porcentaje(v)) : null,
      p.azar && p.azar_modo === "caminar" ? ayuda("Arma cada variación caminando de acorde en acorde por las transiciones de tus progresiones (varias sacadas de tus packs). Las i de la progresión elegida quedan en su lugar; con más atracción, el acorde antes de la i es uno que vuelve bien a casa.") : null,
      p.azar ? el("p", {className: "ayuda"}, [
        el("span", {textContent: "Suena: "}),
        el("strong", {id: "prog_azar", textContent: (ultimoEstado && ultimoEstado.progresion) || ""}),
        el("span", {textContent: " · " + (AZAR_ESCALA[cfg.musica.escala] || "") + " «Otra variante» (arriba) trae otras variaciones y se oye desde el próximo compás."})]) : null,
      ...(p.azar ? bloqueDejaVu(p, "variación", "variaciones", false) : []),
      el("label", {className: "campo"}, ["Tipo de acorde", select(ACORDES, "acorde")]),
      pulso,
      campo("Ritmo del pulso", segmentado([["euclides","Parejo (euclidiano)"],["stabs","Stabs psy"]], p.ritmo || "euclides",
        (v) => { p.ritmo = v; if (v === "stabs" && !p.pulso) p.pulso = 1; renderMotores(); guardar(); }, 2)),
      ayuda(p.ritmo === "stabs" ? "Acordes cortos a contratiempo, con ritmos sacados de packs de psytrance. El pulso (1 a 4) elige el ritmo: 1 · ....xx.xx.x.x.x. · 2 · x...x.xx.xx.x.x. · 3 · .x.x.xx.x.xx.xxx · 4 · x...x...x.....x."
        : "Parejo: los golpes del pulso se reparten en corcheas, el primero en el uno."),
      deslizador(p, "golpe", "Largo del golpe", 0.1, 1, 0.05,
        (x) => x < 0.3 ? `corto (${porcentaje(x)})` : x < 0.6 ? `medio (${porcentaje(x)})` : x < 0.95 ? `largo (${porcentaje(x)})` : "hasta el siguiente"),
      ayuda(p.pulso ? "Cuánto dura cada golpe del pulso. Corto se oye como pulso; largo, casi como un pad continuo. Si igual suena pegado, baja el release del sinte."
        : "Pulso en 0: los acordes suenan sostenidos y atacan solo al cambiar de acorde. El largo del golpe se usa cuando subes el pulso."),
    ]),
    el("div", {className: "grupos"}, [
      grupo("g-pads-ritmo", "Ritmo", `cambia cada ${p.cambia_cada} · ${p.ataque === "ligado" ? "ligado" : "reataca"} · rasgueo ${p.rasgueo}`, [
        campo("Cambia de acorde cada (compases)", segmentado([["4","4"],["8","8"],["16","16"],["32","32"]], String(p.cambia_cada), (v) => { p.cambia_cada = parseInt(v); guardar(); }, 4)),
        ayuda("Con pulso, los acordes suenan en un ritmo euclidiano suave en corcheas, el primero en el uno."),
        campo("Al cambiar de acorde", segmentado([["ligado","Ligado"],["reatacar","Vuelve a atacar"]], p.ataque, (v) => { p.ataque = v; renderMotores(); guardar(); }, 2)),
        p.ataque === "ligado" && !p.pulso ? deslizador(p, "suspensiones", "Suspensiones", 0, 1, 0.05, (x) => x === 0 ? "nunca" : `${porcentaje(x)} de los cambios`) : null,
        p.ataque === "ligado" && !p.pulso ? ayuda("Al cambiar de acorde, una voz se queda colgada y resuelve un tiempo después.") : null,
        deslizador(p, "rasgueo", "Entrada escalonada", 0, 24, 1, (v) => v === 0 ? "todas juntas" : v === 24 ? "una voz por tiempo" : v === 1 ? "1 pulso" : v + " pulsos"),
        ayuda("Al máximo, las voces entran de a una, una por tiempo (ambient). Con pulso se usa un rasgueo corto."),
      ]),
      grupo("g-pads-notas", "Notas", `${p.voces} voces · ${{cerrada: "juntas", abierta: "abiertas", amplia: "muy abiertas"}[p.apertura]}${p.drone ? " · drone" : ""}`, [
        casilla(p, "suenan", "Suenan", "Apagado: callados, solo guían la armonía de los demás", () => renderMotores()),
        casilla(p, "director", "El director los varía", "Con la variación de Ajustes prendida, a veces los calla un período entero (16 compases) y solo guían la armonía. Apagado: siempre suenan", () => renderMotores()),
        casilla(p, "drone", "Drone en la raíz", "Una nota grave sostenida bajo los acordes"),
        campo("Separación de las voces", segmentado([["cerrada","Juntas"],["abierta","Abiertas"],["amplia","Muy abiertas"]], p.apertura, (v) => { p.apertura = v; guardar(); }, 3)),
        el("div", {className: "dos"}, [numeroDe(p, "voces", "Notas por acorde (MicroFreak: 4)", 2, 6), deslizador(p, "octava", "Octava", -2, 2, 1, octavaTexto)]),
        numeroDe(p, "velocidad", "Fuerza (1-127)", 1, 127),
      ]),
      grupo("g-pads-var", "Variación", `sorpresas ${porcentaje(p.variacion)} · parte desde ${p.base === "nota" ? "la nota larga" : "la tónica"}`, [
        deslizador(p, "variacion", "Sorpresas en la progresión", 0, 1, 0.05, porcentaje),
        ayuda("A veces cambia un acorde por uno emparentado que comparte dos notas."),
        campo("La progresión parte desde", segmentado([["nota","La nota larga"],["tonica","La tónica fija"]], p.base, (v) => { p.base = v; guardar(); }, 2)),
        ayuda("Con la nota larga, si cambias de nota en la Circuit la progresión se mueve con ella."),
      ]),
      grupo("g-pads-lfo", "Filtro y sonido del sinte", lfoResumen(p) === "apagado" ? "sin modular" : lfoResumen(p), [
        ayuda("Opcional: dos LFO que mueven por CC el filtro u otro control del sinte de los pads, sincronizados al compás. Sirve con la MicroFreak, la MC-101 o la FM-1."),
        ...editorLfo(p, "lfo", "LFO 1"),
        ...editorLfo(p, "lfo2", "LFO 2"),
      ]),
      grupo("g-pads-midi", "Salida MIDI", salidaTexto(p), [
        el("div", {className: "dos"}, [destinoDe(p, renderMotores), numeroDe(p, "canal", "Canal MIDI", 1, 16, renderMotores)]),
        numeroDe(p, "disparo", "Canal de su nota larga en la Circuit (0 = el general)", 0, 16, renderMotores),
        programaDe(p),
      ]),
    ]),
  ];
}

// --- Bajo ---

function panelBajo() {
  const b = cfg.bajo;
  return [
    cabMotor("Bajo", `${b.salida} · canal ${b.canal} · ${armoniaTexto(b)}`, b, "activo", null, botonFabricaMotor("bajo")),
    bloqueEstilo(b, {familias: FAMILIAS_BAJO, nombre: nombreBajo, clave: "bajo-estilo", dibujo: (v) => (ESTILOS_BAJO.find((x) => x[0] === v) || [])[2],
      ayuda: TEXTO_BAJO[b.estilo] + " Solo cambia el ritmo; tus ajustes se quedan.", elegir: (v) => {
        b.estilo = v; renderMotores(); guardar();
        if (ultimoEstado && ultimoEstado.corriendo && b.activo) aviso("El bajo cambia en el próximo compás"); }}),
    bloqueVariante(b, "bajo", "bajo"),
    el("div", {className: "card principales"}, [
      deslizador(b, "movimiento", "Movimiento", 0, 1, 0.05,
        (x) => x === 0 ? "solo la raíz" : x < 0.4 ? `camina poco (${porcentaje(x)})` : x < 0.7 ? `camina (${porcentaje(x)})` : `camina mucho (${porcentaje(x)})`),
      ["dub", "sub"].includes(b.estilo) ? null : deslizador(b, "sube", "Notas que suben", 0, 1, 0.05,
        (x) => x === 0 ? "siempre en la raíz" : x < 0.35 ? `un paso (${porcentaje(x)})` : x < 0.7 ? `hasta la quinta (${porcentaje(x)})` : `hasta la octava (${porcentaje(x)})`),
      ["dub", "sub"].includes(b.estilo) ? null : campo("Ciclo de alturas", segmentado([["0","Sin ciclo"],["5","De 5"],["7","De 7"]], String(b.ciclo || 0),
        (v) => { b.ciclo = parseInt(v); guardar(); renderMotores(); }, 3)),
      (b.ciclo && !["dub", "sub"].includes(b.estilo)) ? ayuda(`Zenonesque: el ritmo queda igual y las notas de la raíz rotan por un ciclo de ${b.ciclo} grados (raíz, octava, ♭2…). Como no calza con el compás, cae distinto cada vez y se repite recién cada ${b.ciclo} compases.`) : null,
      campo("Hasta dónde sube", el("select", {onchange: (ev) => { b.alto_max = +ev.target.value; guardar(); }}, ALTOS_BAJO.map(([v, n]) => el("option", {value: v, textContent: n, selected: v === (b.alto_max ?? 24)})))),
      !(b.estilo.startsWith("goa90") || ["dub", "sub"].includes(b.estilo)) ? null : casilla(b, "tras_bombo", "Después del bombo", "Las notas que parten en el bombo se corren un espacio", () => renderMotores()),
      !b.estilo.startsWith("goa90") || b.tras_bombo ? null : casilla(b, "nota_uno", "Nota en el 1", "Una nota junto a cada bombo, con su propia velocidad", () => renderMotores()),
      b.estilo.startsWith("goa90") && b.nota_uno && !b.tras_bombo ? deslizador(b, "nota_uno_vel", "Velocidad de la nota en el 1", 1, 127, 1, (x) => String(x)) : null,
      b.estilo === "sub" ? null : deslizador(b, "aires", "Silencios de la seed", 0, 1, 0.05, (x) => x === 0 ? "ninguno: el estilo tal cual" : `${porcentaje(x)} · tiempos completos`),
      casilla(b, "en_armonia", "En armonía con los sintes", "Si una nota del bajo choca con lo que tocan, va a la raíz o a la quinta del acorde"),
      ["dub", "sub", "zenon", "goa90_grave"].includes(b.estilo) ? null : deslizador(b, "conversa", "Conversa con el lead", 0, 1, 0.05, (x) => x === 0 ? "apagado" : porcentaje(x)),
      ["dub", "sub", "zenon", "goa90_grave"].includes(b.estilo) ? null : ayuda("El bajo contesta donde calla el lead (la primera secuencia activa) y, al final del compás, adelanta la nota con que parte el siguiente. En 0 suena como siempre."),
      b.estilo === "goa90_capas" ? numeroDe(b, "capa_canal", "Canal de la capa alta (0 = junto con el bajo)", 0, 16, renderMotores) : null,
      deslizador(b, "evolucion", "Evolución", 0, 1, 0.05,
        (x) => x === 0 ? "fijo" : x < 0.4 ? `cambia de a poco (${porcentaje(x)})` : x < 0.7 ? `va cambiando (${porcentaje(x)})` : `cambia mucho (${porcentaje(x)})`),
      deslizador(b, "transponer", "Transponer", -7, 7, 1, (x) => x === 0 ? "desde la raíz" : `${x > 0 ? "+" : ""}${x} grado${Math.abs(x) > 1 ? "s" : ""}${x === 4 ? " (la quinta)" : x === 2 ? " (la tercera)" : ""}`),
    ]),
    el("div", {className: "grupos"}, [
      grupo("g-bajo-filtro", "Filtro automático", b.filtro ? `CC ${b.filtro_cc} · se abre en ${b.filtro_ciclo} compases` : "apagado", [
        el("label", {className: "fila", style: "min-height:44px"}, [
          el("span", {}, ["Filtro automático", el("br"), el("span", {className: "mut", textContent: "El motor abre el filtro del sinte del bajo de a poco, por MIDI CC"})]),
          el("input", {type: "checkbox", className: "switch", checked: !!b.filtro, "aria-label": "Filtro automático",
            onchange: (e) => { b.filtro = e.target.checked; guardar(); renderMotores(); }})]),
        ...(b.filtro ? [
          campo("Qué controla", segmentado([["74","Corte (CC 74)"],["71","Resonancia (CC 71)"]], String(b.filtro_cc), (v) => { b.filtro_cc = parseInt(v); guardar(); renderMotores(); }, 2)),
          ayuda("CC de la MC-101. Otro sinte puede usar otros números."),
          campo("Se abre en (compases)", segmentado([["8","8"],["16","16"],["32","32"],["64","64"]], String(b.filtro_ciclo), (v) => { b.filtro_ciclo = parseInt(v); guardar(); renderMotores(); }, 4)),
          campo("Forma", segmentado([["sube","Sube y vuelve a cerrar"],["ola","Sube y baja"]], b.filtro_forma || "sube", (v) => { b.filtro_forma = v; guardar(); }, 2)),
          deslizador(b, "filtro_nota", "Golpe de filtro en cada nota", 0, 1, 0.05,
            (x) => x === 0 ? "no: solo el barrido lento" : x < 0.4 ? `suave (${porcentaje(x)})` : x < 0.7 ? `marcado (${porcentaje(x)})` : `muy marcado (${porcentaje(x)})`),
          ayuda("En el ataque de cada nota el filtro se abre y vuelve enseguida, como una envolvente; las notas ligadas de un slide no lo vuelven a abrir. Encima va el barrido lento."),
          deslizador(b, "filtro_min", "Cerrado", 0, 127, 1, (x) => String(x)),
          deslizador(b, "filtro_max", "Abierto", 0, 127, 1, (x) => String(x)),
          ayuda("En el modo canción vuelve a cerrarse en cada quiebre (cuando la energía baja) y empieza a abrirse de nuevo."),
        ] : []),
      ]),
      grupo("g-bajo-porta", "Portamento", b.porta ? `prendido · tiempo ${b.porta_tiempo}` : "apagado", [
        el("label", {className: "fila", style: "min-height:44px"}, [
          el("span", {}, ["Portamento del sinte", el("br"), el("span", {className: "mut", textContent: "El motor prende el glide del sinte del bajo (CC 65) para que los slides se deslicen"})]),
          el("input", {type: "checkbox", className: "switch", checked: !!b.porta, "aria-label": "Portamento del sinte",
            onchange: (e) => { b.porta = e.target.checked; guardar(); renderMotores(); }})]),
        b.porta ? deslizador(b, "porta_tiempo", "Tiempo del glide (CC 5)", 0, 127, 1, (x) => x < 20 ? `corto (${x})` : x < 60 ? `medio (${x})` : `largo (${x})`) : null,
        ayuda("El glide solo se oye entre notas ligadas: sube el «Slide» del bajo (grupo Ritmo). En la MC-101 el track del bajo debe estar en mono/legato."),
      ]),
      grupo("g-bajo-ritmo", "Ritmo", `${b.remates ? `remate cada ${b.frase}${b.remate_var > 0 ? " variado" : ""}` : "sin remates"} · swing ${porcentaje(b.swing * 2)} · densidad ${porcentaje(b.densidad)}`, [
        casilla(b, "remates", "Remates", "El último compás de la frase cierra con un remate (se alternan dos)", () => renderMotores()),
        ...(b.remates ? [
          campo("Frase de (compases)", segmentado([["2","2"],["4","4"],["8","8"]], String(b.frase), (v) => { b.frase = parseInt(v); guardar(); }, 3)),
          deslizador(b, "remate_var", "Variación del remate", 0, 1, 0.05,
            (x) => x === 0 ? "siempre los dos clásicos" : x < 0.4 ? `cambia poco (${porcentaje(x)})` : x < 0.7 ? `cambia bastante (${porcentaje(x)})` : `muy libre (${porcentaje(x)})`),
          b.remate_var > 0 ? campo("Rango de las notas que cambian", segmentado([["quinta","Hasta la quinta"],["octava","Hasta la octava"]], b.remate_rango || "octava",
            (v) => { b.remate_rango = v; guardar(); }, 2)) : null,
          deslizador(b, "remate_largas", "Nota larga en el remate", 0, 1, 0.05,
            (x) => x === 0 ? "nunca" : `en ${porcentaje(x)} de las frases`),
          b.remate_largas > 0 ? deslizador(b, "remate_largo", "Largo de la nota larga", 0.3, 1, 0.05,
            (x) => `${porcentaje(x)} del espacio hasta la siguiente`) : null,
          ayuda("Una nota del remate (nunca la última) se alarga hacia la siguiente y siempre termina antes de que empiece: nunca se pisan. A lo más una por remate."),
          ["rolling", "fullon", "chillgressive"].includes(b.estilo) ? deslizador(b, "remates_pack", "Remates de los packs", 0, 1, 0.05,
            (x) => x === 0 ? "nunca" : `en ${porcentaje(x)} de las frases`) : null,
          ["rolling", "fullon", "chillgressive"].includes(b.estilo) && b.remates_pack > 0 ? ayuda("Remates sacados de los bajos de tu carpeta de MIDIs (Apex): ♭7 y octava, ♭2 y ♭3, media frase en el ♭2 o el ♭3, el último tiempo un grado abajo. Siempre en la segunda mitad del compás, sin tocar el bombo.") : null,
          deslizador(b, "fusas", "Remate en fusas", 0, 1, 0.05, (x) => x === 0 ? "nunca" : x > 0.6 ? `en ${porcentaje(x)} de las frases · también el tiempo 3` : `en ${porcentaje(x)} de las frases`),
          ayuda("Un redoble corto antes del uno: las últimas notas del compás que cierra la frase se parten en dos fusas (la segunda repite, salta a la octava o cae en la ♭7)."),
          deslizador(b, "remate_marca", "Remate marcado", 0, 1, 0.05,
            (x) => x < 0.3 ? "como el resto (puede llevar slide)" : x < 0.7 ? `algo acentuado, sin slide (${porcentaje(x)})` : `acentuado, sin slide (${porcentaje(x)})`),
          ayuda("En cada frase cambian al azar las alturas de algunas notas del remate, nunca su ritmo (repetible con la variante). En 0 suenan siempre los dos remates clásicos del estilo."),
        ] : []),
        deslizador(b, "densidad", "Densidad", 0, 1, 0.05, (x) => x === 1 ? "todos los golpes" : `${porcentaje(x)} de los golpes`),
        deslizador(b, "swing", "Swing", 0, 0.5, 0.05, (x) => x === 0 ? "recto" : porcentaje(x * 2)),
        deslizador(b, "fantasmas", "Notas fantasma", 0, 1, 0.05, (x) => x === 0 ? "ninguna" : porcentaje(x)),
        ayuda("Golpes suaves en los huecos (nunca en el bombo)."),
      ]),
      grupo("g-bajo-notas", "Notas", `octava ${b.octava} · largo ${porcentaje(b.gate)} · slide ${porcentaje(b.slide)}`, [
        deslizador(b, "octava", "Octava", -2, 2, 1, octavaTexto),
        numeroDe(b, "velocidad", "Fuerza (1-127)", 1, 127),
        deslizador(b, "gate", "Largo de las notas", 0.05, 1, 0.05, porcentaje),
        deslizador(b, "slide", "Slide", 0, 1, 0.05, (x) => x === 0 ? "nunca" : `${porcentaje(x)} de las notas`),
        ayuda("Las notas con slide se pisan un instante con la siguiente: en un sinte en legato con glide, se deslizan."),
        deslizador(b, "acentos", "Acentos", 0, 1, 0.05, porcentaje),
        deslizador(b, "vel_random", "Variación de fuerza", 0, 1, 0.05, porcentaje),
        deslizador(b, "sigue_lead", "Acentos que siguen al lead", 0, 1, 0.05, (x) => x === 0 ? "apagado" : porcentaje(x)),
        ayuda("Como en X-Dream: el bajo en semicorcheas suena más fuerte donde ataca el lead (la primera secuencia activa) y más suave donde calla. Con compresión en el bajo se vuelve groove."),
        deslizador(b, "calla_antes", "Calla antes del cambio de escena", 0, 16, 1, (x) => !x ? "no" : `los últimos ${x} paso${x === 1 ? "" : "s"}${x === 4 ? " (un tiempo)" : x === 16 ? " (un compás)" : ""}`),
        ayuda("El bajo se calla en los últimos pasos antes de cada cambio: el de parte con el tema sonando y el de una escena que lanzas (entra en el próximo compás). Para que tus fills de la Circuit respiren. 0 = no calla."),
      ]),
      ["dub", "sub"].includes(b.estilo) ? null : grupo("g-bajo-zenon", "Zenon: nota larga, caída y arco",
        [b.zenon > 0 && b.estilo === "zenon" ? `nota larga ${porcentaje(b.zenon)}${b.caida ? ` · cae ${b.caida} st` : ""}` : "", b.arco > 0 ? `arco ${porcentaje(b.arco)} · ${b.arco_alto} st` : ""].filter(Boolean).join(" · ") || "apagado", [
        ...(b.estilo === "zenon" ? [
          deslizador(b, "zenon", "Frases con nota larga", 0, 1, 0.05, (x) => x === 0 ? "nunca" : `en ${porcentaje(x)} de las frases`, () => renderMotores()),
          ayuda("En el compás antes del que cierra la frase, la segunda mitad pasa a ser una sola nota larga que entra justo después del bombo (no en el contratiempo como un bajo con glide)."),
        ] : [ayuda("La nota larga zenonesque (con su caída) va solo con el estilo Zenon: sobre un rolling o un offbeat de nota corta suena a error.")]),
        b.zenon > 0 && b.estilo === "zenon" ? deslizador(b, "caida", "Cuánto cae la nota larga", 0, 24, 1, (x) => x === 0 ? "no cae" : `${x} semitono${x > 1 ? "s" : ""}${x === 12 ? " (una octava)" : ""}`, () => renderMotores()) : null,
        deslizador(b, "arco", "Arco de altura", 0, 1, 0.05, (x) => x === 0 ? "nunca" : `en ${porcentaje(x)} de las notas largas`, () => renderMotores()),
        b.arco > 0 ? deslizador(b, "arco_alto", "Cuánto sube el arco", 1, 24, 1, (x) => `${x} semitono${x > 1 ? "s" : ""}${x === 12 ? " (una octava)" : x === 7 ? " (la quinta)" : ""}`) : null,
        ayuda("Medido en «Sons of Earth» (Dekel & Ilan Or): las notas largas suben con el pitch bend y vuelven mientras suenan. Se aplica a las notas de más de 2 pasos (allá las de 3 arquean y las de 2 quedan rectas); brilla con el estilo Zenon."),
        (b.caida > 0 && b.zenon > 0 && b.estilo === "zenon") || b.arco > 0 ? numeroDe(b, "bend_rango", "Rango de pitch bend del sinte (semitonos)", 1, 24) : null,
        (b.caida > 0 && b.zenon > 0 && b.estilo === "zenon") || b.arco > 0 ? ayuda("La caída y el arco van por pitch bend: pon aquí el rango que tiene el sinte del bajo (si no coincide, se mueve más o menos de lo pedido). Siempre vuelve al centro al terminar la nota.") : null,
      ]),
      grupo("g-bajo-var", "Variación", `mutar cada ${b.mutar_cada} · ${armoniaTexto(b)}`, [
        numeroDe(b, "mutar_cada", "Cada (compases, de 1 a 64)", 1, 64, () => renderMotores()),
        ayuda("Cada vez puede cambiar un golpe (otra nota, un silencio, uno nuevo o corrido) y los cambios se acumulan. A veces uno vuelve a como era."),
        ...bloqueDejaVu(b, "compás", "compases", true),
        armoniaPropia(b, () => renderMotores()),
        ayuda(guiadaDe(b)
          ? "Guiada: sigue cada acorde de los pads" + (cfg.musica.anticipar ? " y antes de cada cambio va una nota que lleva a la raíz que viene." : ".")
          : "Libre: toca sobre la raíz de su nota larga, sin mirar el acorde."),
      ]),
      grupo("g-bajo-midi", "Salida MIDI", salidaTexto(b), [
        el("div", {className: "dos"}, [destinoDe(b, renderMotores), numeroDe(b, "canal", "Canal MIDI", 1, 16, renderMotores)]),
        numeroDe(b, "disparo", "Canal de su nota larga en la Circuit (0 = el general)", 0, 16, renderMotores),
        programaDe(b),
      ]),
    ]),
  ];
}

// --- Secuencias ---

// --- Editor de secuencia, por intención: cada tarjeta junta lo que sirve para lo mismo y lo que
// depende de un control aparece justo debajo de él, solo cuando ese control hace algo. Mismos
// controles y rangos completos del motor (docs/rediseno-secuencia.md).
const FAMILIAS = [["Rodantes", ["rolling","galope","arpegio3","acido"]], ["Con frase", ["clasico","psytrance","goapsy","acidotd3","flauta"]],
  ["Con aire", ["psy_chill","euclidiano","marbles"]], ["Lentos", ["largas","ambient"]], ["Escrita (step sequencer y piano roll)", ["roll"]], ["De tus MIDIs", ["biblioteca"]], ["PsyGoaEngine v3.9 (14 especialistas)", ["psygoa"]]];
const FAMILIAS_TOCADO = FAMILIAS.filter((f) => !f[1].includes("roll") && !f[1].includes("biblioteca") && !f[1].includes("psygoa")).map(([n, l]) => [n, l.filter((x) => x !== "goapsy" && x !== "acidotd3" && x !== "flauta")]);   // el Tocado arma su melodía con tu ritmo
const ORDEN_ESTILOS = FAMILIAS.flatMap((f) => f[1]);
const POSICION_NECESARIA = {largas: "todos", ambient: "todos", clasico: "todos", psytrance: "todos", roll: "todos", biblioteca: "todos", psygoa: "todos", goapsy: "todos", acidotd3: "todos", flauta: "todos"};  // = generos.POSICION_NECESARIA
const nombreEstilo = (v) => (ESTILOS.find((x) => x[0] === v) || [, v])[1];
const gateTexto = (v) => v < 0.3 ? "corto" : v < 0.7 ? "medio" : "largo";
const octavaTexto = (v) => v === 0 ? "en su lugar" : (v > 0 ? "+" : "") + v + (Math.abs(v) === 1 ? " octava" : " octavas");

function elegirEstilo(s, v) {
  soltarAncla(s, "estilo");   // elegirlo a mano lo suelta de la seed
  s.estilo = v;
  if (POSICION_NECESARIA[v]) s.posicion = POSICION_NECESARIA[v];  // sin esto, sus notas en el tiempo no sonarían
  renderMotores(); guardar();
}

function figuraTexto(s) {
  const lista = s.estilo === "clasico" ? FIGURAS : s.estilo === "psytrance" ? FIGURAS_PSY : null;
  if (!lista) return "";
  const f = lista.find((x) => x[0] === s.figura) || lista[0];
  return f[1].replace(" ✦", "");
}

// La sección Estilo, igual en la secuencia, el tocado y el bajo: abierta y plegable, los estilos
// por familia, ‹ › para pasar de uno a otro y, debajo, las opciones del estilo elegido.
function bloqueEstilo(obj, o) {
  const orden = o.familias.flatMap((f) => f[1]);
  const k = Math.max(0, orden.indexOf(obj.estilo));
  const mover = (d) => o.elegir(orden[(k + d + orden.length) % orden.length]);
  const nav = (txt, d, etiqueta) => el("button", {type: "button", className: "nav-estilo", textContent: txt, "aria-label": etiqueta,
    onclick: (e) => { e.preventDefault(); e.stopPropagation(); mover(d); }});
  const opciones = o.opciones || [];
  return recordar(el("details", {className: "grupo estilo-sec"}, [
    el("summary", {}, [
      el("span", {className: "cab"}, [el("b", {textContent: "Estilo"}), el("span", {textContent: o.nombre(obj.estilo) + (o.detalle ? ` · ${o.detalle}` : "")})]),
      nav("‹", -1, "Estilo anterior"), nav("›", 1, "Estilo siguiente")]),
    el("div", {className: "cuerpo"}, [
      ...o.familias.map(([familia, lista]) => el("div", {className: "familia"}, [
        el("span", {className: "familia-nombre", textContent: familia}),
        segmentado(lista.map((v) => [v, o.nombre(v), o.dibujo ? o.dibujo(v) : undefined]), obj.estilo, (v) => o.elegir(v), lista.length > 2 ? 4 : 2)])),
      ayuda(o.ayuda || "Cambia el patrón; tus ajustes se quedan."),
      opciones.length ? el("span", {className: "familia-nombre", textContent: `Opciones de ${o.nombre(obj.estilo)}`}) : null,
      ...opciones,
    ].filter(Boolean)),
  ]), o.clave, true);
}
// Estilos de secuencia (también los del tocado).
function estiloDeSecuencia(s, clave) {
  const fig = figuraTexto(s);
  return bloqueEstilo(s, {familias: FAMILIAS, nombre: nombreEstilo, clave, detalle: anclada(s, "estilo") ? (fig ? fig + " · la seed" : "la seed") : fig, elegir: (v) => elegirEstilo(s, v),
    opciones: s.estilo === "clasico" ? panelClasico(s) : s.estilo === "psytrance" ? panelPsy(s) : s.estilo === "roll" ? panelRoll(s)
      : s.estilo === "acido" ? panelAcido(s) : s.estilo === "marbles" ? panelMarbles(s) : s.estilo === "biblioteca" ? panelBiblioteca(s) : s.estilo === "psygoa" ? panelPsygoa(s) : s.estilo === "goapsy" ? panelGoapsy(s) : s.estilo === "acidotd3" ? panelAcidoTd3(s) : s.estilo === "flauta" ? panelFlauta(s) : []});
}
// Canon (idea de Fugue Machine): la secuencia lee a otra con retraso, velocidad, dirección,
// transporte e inversión.
const INTERVALOS_CANON = {0: "unísono", 1: "2.ª", 2: "3.ª", 3: "4.ª", 4: "5.ª", 5: "6.ª", 6: "7.ª", 7: "octava"};
function textoTransporte(v) {
  if (v === 0) return "unísono";
  const a = Math.abs(v), nombre = a >= 7 ? (a === 7 ? "octava" : a === 14 ? "dos octavas" : `${INTERVALOS_CANON[a - 7]} + octava`) : INTERVALOS_CANON[a];
  return `${v > 0 ? "+" : "−"}${a} grados (${nombre} ${v > 0 ? "arriba" : "abajo"})`;
}
function bloqueCanon(s, i) {
  const otras = cfg.secuencia.map((q, k) => [String(k), `Secuencia ${q.nombre || String.fromCharCode(65 + k)}`]).filter(([k]) => +k !== i);
  if (!otras.length) return null;
  if (s.canon && +s.canon_de === i) s.canon_de = +otras[0][0];
  const resumen = s.canon ? [`lee la ${(cfg.secuencia[s.canon_de] || {}).nombre || "A"}`, `${s.canon_retraso} pasos`,
    {media: "mitad de velocidad", doble: "doble velocidad"}[s.canon_velocidad] || "", s.canon_direccion === "atras" ? "al revés" : "",
    s.canon_transporte ? textoTransporte(s.canon_transporte).split(" (")[0] : "", s.canon_inversion ? "invertida" : ""].filter(Boolean).join(" · ") : "apagado";
  return grupo("sec-canon", "Canon", resumen, [
    casilla(s, "canon", "Canon", "En vez de su propio patrón, esta secuencia lee la melodía de otra (como un eco o un canon a dos voces). La otra puede estar muda: sirve de partitura.", () => renderMotores()),
    ...(s.canon ? [
      campo("Lee a", segmentado(otras, String(s.canon_de), (v) => { s.canon_de = +v; renderMotores(); guardar(); }, Math.min(3, otras.length))),
      deslizador(s, "canon_retraso", "Retraso", 0, 64, 1, (v) => v === 0 ? "al mismo tiempo" : v % 16 === 0 ? `${v / 16} compás${v > 16 ? "es" : ""}` : `${v} semicorcheas`),
      campo("Velocidad", segmentado([["media", "Mitad"], ["igual", "Igual"], ["doble", "Doble"]], s.canon_velocidad || "igual", (v) => { s.canon_velocidad = v; guardar(); }, 3)),
      campo("Dirección", segmentado([["adelante", "Adelante"], ["atras", "Al revés"]], s.canon_direccion || "adelante", (v) => { s.canon_direccion = v; guardar(); }, 2)),
      deslizador(s, "canon_transporte", "Transporte", -14, 14, 1, textoTransporte),
      casilla(s, "canon_inversion", "Invertida", "La melodía en espejo desde la raíz: lo que sube baja"),
      ayuda("Las notas siguen la armonía y la escala de esta secuencia (sonido, octava, largo y groove también son los suyos). Una 5.ª (+4 grados) o una 3.ª (+2) a media velocidad suena a segunda voz; la misma melodía 3 pasos atrás, a eco psy."),
    ] : []),
  ]);
}
// Polimetría por parámetro (idea de Kria): ritmo y melodía con largos propios.
function bloquePoli(s) {
  const resumen = s.poli ? `ritmo ${s.poli_ritmo} · melodía ${s.poli_notas} ${s.poli_avance === "paso" ? "pasos" : "notas"}` : "apagada";
  return grupo("sec-poli", "Polimetría", resumen, [
    casilla(s, "poli", "Polimetría", "El ritmo y la melodía del patrón dan la vuelta cada uno con su largo y se van corriendo uno contra otro: la misma figura se reacomoda sola durante muchos compases.", () => renderMotores()),
    ...(s.poli ? [
      deslizador(s, "poli_ritmo", "Largo del ritmo", 1, 64, 1, (v) => `${v} semicorcheas`),
      deslizador(s, "poli_notas", "Largo de la melodía", 1, 32, 1, (v) => `${v} ${s.poli_avance === "paso" ? "pasos" : "notas"}`),
      campo("La melodía avanza", segmentado([["nota", "Con cada nota"], ["paso", "Con cada paso"]], s.poli_avance || "nota", (v) => { s.poli_avance = v; renderMotores(); guardar(); }, 2)),
      ayuda("Con cada nota: una melodía de 5 notas sobre un ritmo de 16 cae distinta en cada vuelta y se repite recién a los 5 compases (muy Goa). Largos que no se dividen entre sí (5, 7, 13 contra 16) tardan más en volver a coincidir."),
    ] : []),
  ]);
}
// Marbles (sección X de Marbles, Mutable Instruments): igual en la secuencia y en el Tocado.
function panelMarbles(o) {
  const pasosTexto = (v) => v < 0.5 ? `${porcentaje(v)} · todas las notas, con deslices` : v >= 0.99 ? "solo la tónica" : `${porcentaje(v)} · las notas más importantes`;
  return [
    deslizador(o, "marbles_dispersion", "Dispersión", 0, 1, 0.01, (v) => v < 0.05 ? "una nota fija" : v > 0.95 ? "dos notas que se turnan" : porcentaje(v)),
    deslizador(o, "marbles_sesgo", "Sesgo", 0, 1, 0.01, (v) => v < 0.45 ? `${porcentaje(v)} · hacia el grave` : v > 0.55 ? `${porcentaje(v)} · hacia el agudo` : "centrado en la raíz"),
    deslizador(o, "marbles_pasos", "Pasos", 0, 1, 0.01, pasosTexto),
    deslizador(o, "marbles_notas", "Notas", 0, 1, 0.01, (v) => `${porcentaje(v)} de las semicorcheas`),
    ayuda("Como el módulo Marbles: cada nota sale de una nube con forma (Dispersión, Sesgo) y el cuantizador decide cuántas notas de la escala valen (Pasos: al subirlo quedan la tónica, la 5.ª, la 3.ª y la ♭7). Con Déjà vu en «Que cambie solo» repite o renueva, como en el módulo."),
  ];
}
// Ácido 303: la opción «estricto» (igual en la secuencia y en el Tocado).
function panelAcido(o) {
  return [casilla(o, "acido_estricto", "Ácido estricto",
    "Reglas del género: 13-14 notas de 16 (los silencios en los bombos), 3 a 5 notas alrededor de 1, 5, ♭3 y ♭7, nunca la misma nota tres veces seguidas (salta de octava), acentos en la «e» y la «a» y más slides",
    () => renderMotores())];
}
// Piano roll: las notas las escribes o generas en su editor (página /roll), que las guarda en la secuencia.
function resumenRoll(s) {
  let d = {};
  try { d = JSON.parse(s.roll || "{}") || {}; } catch (e) { d = {}; }
  const n = (d.notas || []).length;
  if (!n) return "todavía sin notas";
  const vel = {"½": " · a media velocidad", x2: " · al doble"}[d.vel] || "";
  return `${n} nota${n === 1 ? "" : "s"} · loop de ${d.largo} pasos${vel}${d.variantes ? ` · cambia cada ${d.cada} vuelta${d.cada === 1 ? "" : "s"}` : ""}`;
}
function abrirRoll(s) {
  const i = cfg.secuencia.indexOf(s);
  // Al volver con «← Yantra», la app abre otra vez esta secuencia.
  motorSel = "sec" + i; escribirLocal("motor", motorSel); escribirLocal("volver_roll", motorSel);
  intentar(async () => { await aplicarAntes(); location.href = `/roll?sec=${i}`; });
}
function abrirPasos(s) {
  const i = cfg.secuencia.indexOf(s);
  motorSel = "sec" + i; escribirLocal("motor", motorSel); escribirLocal("volver_roll", motorSel);
  intentar(async () => { await aplicarAntes(); location.href = `/pasos?sec=${i}`; });
}
function panelRoll(s) {
  return [
    ayuda(s.roll_seed ? `La seed ${s.seed} la escribe: ${resumenRoll(s)}. Cada «Otra» escribe otro patrón; lo que retoques en el editor queda hasta la próxima.` : `Escrita a mano: ${resumenRoll(s)}.`),
    casilla(s, "roll_seed", "La seed escribe el patrón", "Ritmo, alturas, largos, acentos, probabilidad, adornos, filtro y variantes salen de la seed (en el editor eliges qué decide)",
      () => { s.roll_gen = ""; renderMotores(); }),
    el("div", {className: "fila", style: "display:flex;gap:8px;flex-wrap:wrap"}, [
      el("button", {type: "button", className: "prim", textContent: "Step sequencer", onclick: () => abrirPasos(s)}),
      el("button", {type: "button", className: "prim", textContent: "Piano roll", onclick: () => abrirRoll(s)}),
    ]),
    ayuda("Dos editores para las mismas notas: el step sequencer (pasos de 1/16 con velocity, gate, filtro, probabilidad, condiciones, ratchet, nota al azar, dirección y velocidad) y el piano roll (notas largas, arquetipos y generación). Lo que escribes en uno se abre en el otro."),
    ayuda("Escribe notas a mano o genéralas con el motor aprendido de tus MIDIs: arquetipos, pinceles con seed, macros, dibujo de contorno y desarrollo. Cada nota tiene largo, gate, fuerza, probabilidad, condición, repeticiones y adorno; también hay notas aleatorias dentro de la escala, curva de filtro por paso y orden de reproducción. Las notas son grados sobre la nota larga: siguen la armonía, la progresión y la tónica de Yantra. Densidad, octava, techo, swing, mutación y lo demás de abajo se aplican encima, como en cualquier secuencia."),
  ];
}

// Flautas (goa/flautas.py): frases de 8 compases que respiran.
function panelFlauta(s) {
  const pc = (v) => `${Math.round(v * 100)} %`, lista = [["encantador", "Encantador de serpientes"], ["bansuri", "Bansuri lenta, con deslices"], ["danza", "Flauta que baila"], ["llamado", "Llamado y respuesta"], ["semis", "En semicorcheas"]];
  const tipo = el("select", {"aria-label": "Cómo canta", onchange: () => { s.flauta_tipo = tipo.value; renderMotores(); guardar(); }}, lista.map(([v, t]) => el("option", {value: v, textContent: t, selected: v === (s.flauta_tipo || "encantador")})));
  return [campo("Cómo canta", tipo), campo("Escala", segmentado([["hijaz", "Hijaz"], ["tema", "La del tema"]], s.flauta_escala || "hijaz", (v) => { s.flauta_escala = v; renderMotores(); guardar(); }, 2)),
    deslizador(s, "flauta_adornos", "Adornos", 0, 1, 0.05, pc), deslizador(s, "flauta_deslices", "Deslices", 0, 1, 0.05, pc)];
}
// Ácido TD-3 (goa/acidotd3.py): línea nueva por seed, o una madre (las que votaste «Me gusta») que la seed varía.
let MADRES_TD3 = null;
function panelAcidoTd3(s) {
  if (!MADRES_TD3) { MADRES_TD3 = []; fetch("/api/acidotd3").then((r) => r.json()).then((d) => { MADRES_TD3 = d.madres; renderMotores(); }).catch(() => { MADRES_TD3 = null; }); }
  const pc = (v) => `${Math.round(v * 100)} %`;
  const madre = el("select", {"aria-label": "Parte de", onchange: () => { s.atd3_madre = madre.value; renderMotores(); guardar(); }}, [
    el("option", {value: "", textContent: "Una línea nueva", selected: !s.atd3_madre}),
    el("option", {value: "maros", textContent: "Una línea al estilo MarOS", selected: s.atd3_madre === "maros"}),
    ...MADRES_TD3.map(([id, n]) => el("option", {value: id, textContent: n, selected: id === s.atd3_madre}))]);
  return [campo("Parte de", madre),
    s.atd3_madre === "maros" ? deslizador(s, "atd3_octavas", "Saltos de octava", 0, 1, 0.05, pc) : s.atd3_madre ? deslizador(s, "atd3_cambia", "Cuánto cambia la madre", 0, 1, 0.05, pc) : deslizador(s, "atd3_locura", "Locura", 0, 1, 0.05, pc),
    deslizador(s, "atd3_slides", "Slides", 0, 1, 0.05, pc), deslizador(s, "atd3_acentos", "Acentos", 0, 1, 0.05, pc),
    campo("Pulso", segmentado([["recto", "Recto, sin silencios"], ["aire", "Con aire"]], s.atd3_pulso || "recto", (v) => { s.atd3_pulso = v; renderMotores(); guardar(); }, 2)),
    campo("Escala", segmentado([["yantra", "La del tema"], ["original", "Como se escribió"]], s.atd3_guia || "yantra", (v) => { s.atd3_guia = v; renderMotores(); guardar(); }, 2))];
}
// Goa to Psytrance (goa/goapsy.py): una línea de tus packs como molde y su variación según el tipo.
let GOAPSY = null;
const goapsyClave = {};
const cargarGoapsy = () => fetch("/api/goapsy").then((r) => r.json()).then((d) => { GOAPSY = d; renderMotores(); }).catch(() => { GOAPSY = GOAPSY || {error: "No se pudieron leer los moldes"}; });
const CAMBIO_GOAPSY = [["nada", "Nada"], ["final", "Finales"], ["medio", "Medio"], ["todo", "Todo"]];
function panelGoapsy(s) {
  const i = cfg.secuencia.indexOf(s), clave = JSON.stringify([s.seed, s.goapsy_tipo, s.goapsy_molde]);
  if (goapsyClave[i] !== clave) {   // qué molde eligió la seed lo sabe el motor
    goapsyClave[i] = clave;
    setTimeout(async () => { try { await enviarPendiente(); } catch (e) {} cargarGoapsy(); }, 400);
  }
  if (!GOAPSY) return [ayuda("Cargando los moldes…")];
  if (GOAPSY.error) return [ayuda(GOAPSY.error)];
  const cambiar = (k, v) => { s[k] = v; if (k === "goapsy_tipo") s.goapsy_molde = ""; renderMotores(); guardar(); };
  const lista = GOAPSY.moldes.filter((m) => !s.goapsy_tipo || m.tipo === s.goapsy_tipo);
  const nombreTipo = (t) => (GOAPSY.tipos.find((x) => x[0] === t) || [, t])[1];
  const suena = GOAPSY.moldes.find((m) => m.id === s.goapsy_molde) || (GOAPSY.sonando || {})[i];
  const molde = el("select", {"aria-label": "Molde", onchange: () => cambiar("goapsy_molde", molde.value)}, [
    el("option", {value: "", textContent: `Lo elige la seed (${lista.length})`, selected: !s.goapsy_molde}),
    ...lista.map((m) => el("option", {value: m.id, textContent: `${m.n} · ${nombreTipo(m.tipo)}${m.filtro ? " · con filtro" : ""}`, selected: m.id === s.goapsy_molde}))]);
  return [
    campo("Tipo", segmentado([["", "La seed"], ...GOAPSY.tipos], s.goapsy_tipo || "", (v) => cambiar("goapsy_tipo", v), 3)),
    campo("Molde", molde),
    suena ? ayuda(`Suena: ${suena.n} · ${nombreTipo(suena.tipo)}`) : null,
    campo("Cuánto cambia el molde", segmentado(CAMBIO_GOAPSY, s.goapsy_cambio || "todo", (v) => cambiar("goapsy_cambio", v), 4)),
    ayuda({nada: "El molde tal cual.", final: "Solo los finales de cada 4 compases.", medio: "Los finales de los pares y el tercer compás.", todo: "Toda la línea, según su tipo."}[s.goapsy_cambio || "todo"]),
    campo("Filtro", segmentado([["molde", "El del molde"], ["rampa", "Rampa lenta"], ["no", "Sin filtro"]], s.goapsy_filtro || "molde", (v) => cambiar("goapsy_filtro", v), 3)),
    s.goapsy_filtro === "no" ? null : deslizador(s, "goapsy_filtro_min", "Filtro cerrado", 0, 127, 1, (v) => String(v)),
    s.goapsy_filtro === "no" ? null : deslizador(s, "goapsy_filtro_max", "Filtro abierto", 0, 127, 1, (v) => String(v)),
    deslizador(s, "goapsy_techo", "Nota más alta", 7, 48, 1, (v) => `+${v} semitonos`),
    campo("Escala", segmentado([["yantra", "La del tema"], ["original", "La del molde"]], s.goapsy_guia || "yantra", (v) => cambiar("goapsy_guia", v), 2)),
    GOAPSY.propios ? null : ayuda("Suenan los moldes de respaldo: sube tu biblioteca.json (Ajustes → Biblioteca de MIDIs) para usar los de tus packs."),
  ].filter(Boolean);
}
// PsyGoaEngine v3.9 de Gemini (goa/psygoa/): sus 14 especialistas, con las notas del original.
let PSYGOA = null, psygoaPedida = false;
function cargarPsygoa() {
  if (PSYGOA || psygoaPedida) return;
  psygoaPedida = true;
  fetch("/api/psygoa").then((r) => r.json()).then((d) => { PSYGOA = d; psygoaPedida = false; renderMotores(); }).catch(() => { psygoaPedida = false; });
}
function panelPsygoa(s) {
  cargarPsygoa();
  if (!PSYGOA) return [ayuda("Cargando los especialistas…")];
  if (PSYGOA.error) return [ayuda(PSYGOA.error)];
  const cambiar = (k, v) => { s[k] = v; renderMotores(); guardar(); };
  const m = PSYGOA.modos.find((x) => x.id === s.psygoa_modo) || PSYGOA.modos[0];
  const modo = el("select", {"aria-label": "Especialista", onchange: () => { s.psygoa_macros = ""; cambiar("psygoa_modo", modo.value); }},
    PSYGOA.modos.map((x) => el("option", {value: x.id, textContent: x.nombre + (x.polifonico ? " (acordes)" : ""), selected: x.id === m.id})));
  const out = [campo("Especialista", modo), ayuda(m.descripcion),
    campo("Compases del loop", segmentado([[2, "2"], [4, "4"], [8, "8"], [16, "16"]], s.psygoa_compases, (v) => cambiar("psygoa_compases", v), 4)),
    campo("Variación (A·B·C·D del original)", segmentado([["A", "A"], ["B", "B"], ["C", "C"], ["D", "D"]], s.psygoa_variacion, (v) => cambiar("psygoa_variacion", v), 4)),
    casilla(s, "psygoa_vincular", "La seed decide la escala y los macros", "Como en el original: cada seed trae su escala y sus macros. Apágalo para elegirlos tú.", () => renderMotores())];
  if (!s.psygoa_vincular) {
    out.push(campo("Escala", el("select", {"aria-label": "Escala", onchange: (e) => cambiar("psygoa_escala", e.target.value)},
      m.escalas.map((k) => el("option", {value: k, textContent: k.replace(/_/g, " "), selected: k === (s.psygoa_escala || m.escala)})))));
    let mac = {}; try { mac = JSON.parse(s.psygoa_macros || "{}"); } catch (e) {}
    for (const d of m.macros) {
      const v = mac[d.key] != null ? mac[d.key] : d.def;
      const t = el("span", {textContent: Math.round(v * 100) + " %", style: "color:var(--mut)"});
      const r = el("input", {type: "range", min: d.min, max: d.max, step: 0.01, value: v, "aria-label": d.label,
        oninput: () => { mac[d.key] = parseFloat(r.value); t.textContent = Math.round(mac[d.key] * 100) + " %"; s.psygoa_macros = JSON.stringify(mac); guardar(); }});
      out.push(el("label", {className: "campo"}, [el("span", {className: "fila", style: "gap:8px"}, [el("b", {textContent: d.label, style: "font-weight:600"}), t]), r]));
    }
  }
  return out;
}

// Biblioteca de MIDIs (goa/biblioteca.py): un loop de tus packs como secuencia. Sus notas son
// grados sobre la nota larga: sigue la armonía como cualquier secuencia y se puede mutar.
const TIPOS_BIB = [["bajo", "Bajos"], ["riff", "Riffs"], ["arpegio", "Arpegios"], ["melodia", "Melodías"], ["acordes", "Acordes"], ["largas", "Largas"]];
const ESCALA_BIB = {menor: "menor", frigio: "frigio", menor_armonica: "menor armónica", frigio_dominante: "frigio dominante",
  dorico: "dórico", hungara_menor: "húngara menor", doble_armonica: "doble armónica", mayor: "mayor"};
let BIB = null, bibPedida = false;
const bibSonando = {}, bibClave = {}, bibTimer = {};
function cargarBiblioteca(forzar) {
  if ((BIB || bibPedida) && !forzar) return;
  bibPedida = true;
  fetch("/api/biblioteca").then((r) => r.json()).then((d) => {
    BIB = d; bibPedida = false; renderMotores(); if (vista === "ajustes") renderBibliotecaAjustes();
  }).catch(() => { bibPedida = false; });
}
function textoClipBib(c, fijo) {
  if (!c) return "Ningún clip de ese tipo y pack.";
  const tipo = (TIPOS_BIB.find((t) => t[0] === c.tipo) || [, c.tipo])[1].toLowerCase();
  return `${fijo ? "Fijado" : "Suena"}: ${c.n} · ${c.pk} · ${tipo} · original en ${c.tonica} ${ESCALA_BIB[c.escala] || c.escala} · ${c.compases} ${c.compases > 1 ? "compases" : "compás"}${(c.tags || []).length ? " · " + c.tags.join(", ") : ""}`;
}
// Qué clip eligió la seed (lo sabe el motor): se pregunta cuando cambia algo que lo decide.
function pedirSonando(s, i) {
  const clave = JSON.stringify([s.seed, s.bib_clip, s.bib_tipo, s.bib_pack, BIB && BIB.resumen.total]);
  if (bibClave[i] === clave) return;
  clearTimeout(bibTimer[i]);
  bibTimer[i] = setTimeout(async () => {
    try {
      await enviarPendiente();
      const d = await (await fetch(`/api/biblioteca?sec=${i}&tipo=-`)).json();
      bibClave[i] = clave; bibSonando[i] = d.sonando;
      const p = document.querySelector(`[data-bib-sonando="${i}"]`);
      if (p && !s.bib_clip) renderMotores();
    } catch (e) {}
  }, 500);
}
function panelBiblioteca(s) {
  const i = cfg.secuencia.indexOf(s);
  cargarBiblioteca();
  if (!BIB) return [ayuda("Cargando la biblioteca…")];
  const res = BIB.resumen;
  if (!res.total) return [ayuda("Todavía no hay biblioteca: arma biblioteca.json en el PC con herramientas/biblioteca_midi.py y súbela aquí o en Ajustes → Biblioteca de MIDIs."), botonSubirBiblioteca()];
  const cambiar = (k, v) => { s[k] = v; renderMotores(); guardar(); };
  const lista = BIB.clips.filter((c) => (!s.bib_tipo || c.tipo === s.bib_tipo) && (!s.bib_pack || c.pk === s.bib_pack));
  const fijo = s.bib_clip ? BIB.clips.find((c) => c.id === s.bib_clip) || null : null;
  const sonando = fijo || (bibSonando[i] && bibSonando[i].id ? bibSonando[i] : null);
  if (!fijo) pedirSonando(s, i);
  const opciones = (fijo && !lista.includes(fijo) ? [fijo] : []).concat(lista);
  const sel = el("select", {"aria-label": "Clip", onchange: () => cambiar("bib_clip", sel.value)}, [
    el("option", {value: "", textContent: `Al azar con la seed (${lista.length} clip${lista.length === 1 ? "" : "s"})`, selected: !s.bib_clip}),
    ...opciones.map((c) => el("option", {value: c.id, textContent: `${c.n} · ${c.pk} · ${(c.tags || []).filter((t) => /nota/.test(t)).join("")}`, selected: c.id === s.bib_clip}))]);
  const pasar = (d) => {
    if (!lista.length) return;
    const k = lista.findIndex((c) => sonando && c.id === sonando.id);
    cambiar("bib_clip", lista[((k < 0 ? (d > 0 ? -1 : 0) : k) + d + lista.length) % lista.length].id);
  };
  const compases = sonando ? sonando.compases : 8;
  const tramos = [[0, "Entero"], ...[1, 2, 4, 8].filter((n) => n < compases).map((n) => [n, `${n} ${n > 1 ? "compases" : "compás"}`])];
  const tramo = s.bib_compases > 0 && s.bib_compases < compases;
  return [
    campo("Tipo", segmentado([["", `Todos · ${res.total}`], ...TIPOS_BIB.map(([k, n]) => [k, `${n} · ${res.tipos[k] || 0}`])], s.bib_tipo || "",
      (v) => { s.bib_tipo = v; s.bib_clip = ""; renderMotores(); guardar(); }, 3)),
    res.packs.length > 1 ? campo("Pack", segmentado([["", "Todos"], ...res.packs.map((p) => [p, p])], s.bib_pack || "",
      (v) => { s.bib_pack = v; s.bib_clip = ""; renderMotores(); guardar(); }, 4)) : null,
    el("label", {className: "campo"}, ["Clip", sel]),
    el("div", {className: "dos"}, [
      el("button", {type: "button", textContent: "‹ Anterior", onclick: () => pasar(-1)}),
      el("button", {type: "button", textContent: "Siguiente ›", onclick: () => pasar(1)})]),
    el("p", {className: "ayuda", "data-bib-sonando": String(i), textContent: sonando || fijo || s.bib_clip ? textoClipBib(sonando, !!fijo) : "Buscando qué clip eligió la seed…"}),
    fijo ? el("button", {type: "button", textContent: "Volver a elegir con la seed", onclick: () => cambiar("bib_clip", "")})
      : sonando ? el("button", {type: "button", textContent: "Fijar este clip", onclick: () => cambiar("bib_clip", sonando.id)}) : null,
    sonando && (sonando.voces || []).includes("baja") ? campo("Voz del acorde", segmentado([["alta", "La de arriba"], ["baja", "La de abajo"]], s.bib_voz || "alta",
      (v) => cambiar("bib_voz", v), 2)) : null,
    tramos.length > 1 ? campo("Tramo", segmentado(tramos, tramo ? s.bib_compases : 0, (v) => cambiar("bib_compases", v), Math.min(5, tramos.length))) : null,
    tramo ? deslizador(s, "bib_desde", "Desde el compás", 0, 7, 1, (v) => `${v + 1}${v + s.bib_compases > compases ? ` (el clip tiene ${compases}: empieza en el ${Math.max(1, compases - s.bib_compases + 1)})` : ""}`) : null,
    campo("Notas", segmentado([["escala", "Escala del tema"], ["exactas", "Exactas del MIDI"]], s.bib_notas || "escala", (v) => cambiar("bib_notas", v), 2)),
    ayuda(s.bib_notas === "exactas"
      ? "Exactas: los intervalos del MIDI (su modo y sus cromatismos) desde la raíz que manda la armonía. Puede chocar con la escala del tema; la armonía guiada lo corrige en los tiempos."
      : "Escala del tema: cada nota del MIDI pasa a su grado y se toca en la escala de Yantra (un riff en menor suena frigio en un tema frigio)."),
    casilla(s, "bib_tal_cual", "Como viene", "Sin mutación, Déjà vu, respuesta ni variaciones: el loop tal cual. La armonía lo sigue moviendo.", () => renderMotores()),
    ayuda("El loop va en grados sobre la nota larga: cambia con la nota larga, los pads (seguir pads, guiada), el viaje y el modo según la energía. Mutación, molde, Déjà vu, polimetría, canon, octava, techo, swing y lo demás de abajo se aplican encima, como en cualquier secuencia. Con «Al azar con la seed», «Otra» (en Variante) elige otro clip del tipo y pack."),
  ];
}
// Ajustes → Patches de la Circuit: el pack, y cómo adapta Yantra lo que manda al patch que suena.
async function pedirPatchesCi(cuerpo, ruta) {
  try {
    const r = await fetch(ruta || "/api/patches_circuit", {method: "POST", headers: {"Content-Type": ruta ? "application/octet-stream" : "application/json"}, body: ruta ? cuerpo : JSON.stringify(cuerpo)});
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || "No se pudo guardar");
    PATCHES_CI = d; renderPatchesCi(); renderMotores();
    if (cuerpo.leer) seguirLecturaCi();
    if (d.texto) aviso(d.texto);
  } catch (e) { aviso(e.message, true); }
}
// Leer los patches de la propia Circuit: va en la Pi; aquí solo se sigue el avance.
let siguiendoCi = false;
async function seguirLecturaCi() {
  if (siguiendoCi) return;
  siguiendoCi = true;
  try {
    while (PATCHES_CI && PATCHES_CI.lectura && PATCHES_CI.lectura.leyendo) {
      await new Promise((r) => setTimeout(r, 500));
      PATCHES_CI = await (await fetch("/api/patches_circuit")).json();
      renderPatchesCi();
    }
    renderMotores();
    const l = PATCHES_CI.lectura || {};
    if (l.error || l.texto) aviso(l.error || l.texto, !!l.error);
  } catch (e) { aviso("Se perdió la conexión con Yantra mientras leía la Circuit", true); } finally { siguiendoCi = false; }
}
function sinteCi(x, n) {
  const p = x.perfil, a = x.ajuste, op = PATCHES_CI.opciones;
  const elegir = el("select", {"aria-label": `Patch del Synth ${n}`, onchange: () => { if (+elegir.value) pedirPatchesCi({probar: +elegir.value, synth: n}); }}, [
    el("option", {value: 0, textContent: x.patch ? "—" : "No sé cuál suena: elígelo", selected: !x.patch}),
    ...PATCHES_CI.nombres.map((t, k) => el("option", {value: k + 1, textContent: `${k + 1} · ${t}`, selected: x.patch === k + 1}))]);
  const paso = (txt, k, v) => el("button", {type: "button", textContent: txt, onclick: () => pedirPatchesCi({patch: x.patch, [k]: v})});
  return el("div", {style: "display:flex;flex-direction:column;gap:6px;margin:8px 0"}, [
    campo(`Synth ${n}`, elegir),
    p ? ayuda([p.modo_nombre + (p.modo < 2 ? " (de un acorde suena una nota)" : ""), p.glide ? "con glide: los slides se deslizan" : "sin glide", p.sensible ? "la fuerza le mueve el sonido" : "casi no responde a la fuerza",
      p.cc === 74 ? "filtro directo" : `el filtro lo abre la macro ${p.cc - 79}`, `punto ${x.punto} de 127`].join(" · ")) : null,
    p ? el("div", {className: "fila", style: "display:flex;gap:8px;align-items:center;flex-wrap:wrap"}, [
      el("span", {textContent: `Octava de este patch: ${a.octava > 0 ? "+" : ""}${a.octava}`}), paso("−", "octava", a.octava - 1), paso("+", "octava", a.octava + 1),
      el("span", {textContent: `Fuerza: ${a.fuerza < 0 ? `${op.fuerza < 0 ? "automática" : "la general"} (${x.fuerza || "sin tocar"})` : a.fuerza || "sin tocar"}`}),
      paso("−", "fuerza_patch", Math.max(0, (a.fuerza < 0 ? x.fuerza || 96 : a.fuerza) - 5)), paso("+", "fuerza_patch", Math.min(127, (a.fuerza < 0 ? x.fuerza || 96 : a.fuerza) + 5)),
      a.fuerza < 0 ? null : paso("Usar la general", "fuerza_patch", -1)].filter(Boolean)) : null].filter(Boolean));
}
function renderPatchesCi() {
  const caja = $("patches_ci_resto");
  if (!caja) return;
  cargarPatchesCi();
  const d = PATCHES_CI;
  const input = el("input", {type: "file", accept: ".circuittrackspack,.zip", style: "display:none", onchange: () => { if (input.files[0]) pedirPatchesCi(input.files[0], "/api/patches_circuit/subir"); input.value = ""; }});
  const subir = el("button", {type: "button", textContent: "Subir un archivo de pack", onclick: () => input.click()});
  if (!d) { caja.replaceChildren(el("span", {className: "mut", textContent: "Cargando…"})); return; }
  const lec = d.lectura || {};
  if (lec.leyendo) seguirLecturaCi();
  const leer = el("button", {type: "button", className: "prim", disabled: !!lec.leyendo, onclick: () => pedirPatchesCi({leer: "todos"}),
    textContent: lec.leyendo && lec.que === "todos" ? `Leyendo la Circuit… ${lec.hechos} de 128` : "Leer patches de la Circuit"});
  const pack = el("select", {"aria-label": "Pack cargado en la Circuit", onchange: () => pedirPatchesCi({usar: pack.value})}, d.packs.map((k) => el("option", {value: k, textContent: k, selected: k === d.usar})));
  const auto = d.opciones.fuerza < 0;
  const fuerza = el("input", {type: "number", min: 0, max: 127, value: auto ? 120 : d.opciones.fuerza, "aria-label": "Fuerza en la Circuit", onchange: () => pedirPatchesCi({fuerza: Math.max(0, +fuerza.value || 0)})});
  const modoFuerza = segmentado([["auto", "Automática"], ["fija", "Elegida"]], auto ? "auto" : "fija", (v) => pedirPatchesCi({fuerza: v === "auto" ? -1 : 120}), 2);
  const si = el("input", {type: "checkbox", checked: d.opciones.adaptar, onchange: () => pedirPatchesCi({adaptar: si.checked})});
  caja.replaceChildren(...[input,
    d.packs.length ? campo("Pack cargado en la Circuit", pack) : ayuda("Yantra necesita conocer los patches de la Circuit para adaptarse al que suene."),
    leer,
    ayuda("Con la Circuit parada y conectada por USB a la Pi. Va pasando los 128 patches por el Synth 1 y al final te deja el sonido que tenías."),
    subir,
    el("label", {style: "display:flex;gap:8px;align-items:center"}, [si, "Adaptar lo que Yantra manda a los sintes de la Circuit"]),
    campo("Fuerza de las notas", modoFuerza),
    auto ? ayuda("Según el patch: 104 si la fuerza le mueve el sonido (todo el pack 2 de Goa to Psytrance) y 120 si no. Los acentos se mantienen.") : campo("Fuerza (0 = sin tocar)", fuerza),
    ...(d.packs.length ? d.sintes.map((x, k) => sinteCi(x, k + 1)) : []),
    d.packs.length ? el("button", {type: "button", textContent: "Ver el patch que suena ahora", disabled: !!lec.leyendo, onclick: () => pedirPatchesCi({leer: "actual"})}) : null,
    ayuda("El filtro sale por la macro que lo abre en cada patch: 67 es como viene, menos cierra y más abre; al terminar una subida vuelve a su punto."),
    ayuda("Importante: deja el proyecto de la Circuit en escala cromática (vista Scales) y guárdalo. Con otra escala, la Circuit corre las notas de Yantra que no estén en ella, y eso no se puede cambiar por MIDI."),
  ].filter(Boolean));
}
function botonSubirBiblioteca() {
  const input = el("input", {type: "file", accept: ".json,application/json", style: "display:none", onchange: async () => {
    const f = input.files[0];
    if (!f) return;
    try {
      const r = await fetch("/api/biblioteca/subir", {method: "POST", headers: {"Content-Type": "application/json"}, body: await f.text()});
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || "No se pudo subir la biblioteca");
      aviso(`Biblioteca: ${d.resumen.total} clips`);
      for (const k of Object.keys(bibClave)) delete bibClave[k];
      if (typeof BIB_IDEAS !== "undefined") { BIB_IDEAS.cache = {}; BIB_IDEAS.resumen = null; }   // Ideas vuelve a pedir la lista
      GOAPSY = null; cargarGoapsy();
      cargarBiblioteca(true);
    } catch (e) { aviso(e.message, true); }
    input.value = "";
  }});
  return el("div", {style: "display:flex;flex-direction:column"}, [input,
    el("button", {type: "button", className: "prim", textContent: BIB && BIB.resumen.total ? "Reemplazar biblioteca.json" : "Subir biblioteca.json", onclick: () => input.click()})]);
}
function renderBibliotecaAjustes() {
  renderPatchesCi();
  const caja = $("biblioteca_resto");
  if (!caja) return;
  cargarBiblioteca();
  const res = BIB && BIB.resumen;
  caja.replaceChildren(
    el("span", {className: "mut", textContent: !res ? "Cargando…" : res.total
      ? `${res.total} clips de ${res.packs.length} pack${res.packs.length === 1 ? "" : "s"}: ` + TIPOS_BIB.map(([k, n]) => `${n.toLowerCase()} ${res.tipos[k] || 0}`).join(", ") + (res.moldes ? ` · ${res.moldes} moldes de Goa to Psytrance` : "")
      : "Todavía sin biblioteca"}),
    botonSubirBiblioteca(),
    ayuda("En el PC, «Actualizar biblioteca Yantra.bat» hace todo solo. A mano: python3 herramientas/biblioteca_midi.py \"D:/produccion_musica/midi\" arma biblioteca.json en _Yantra_aprendizaje (cada pista de un MIDI multipista queda como un clip propio, con su tipo y su tonalidad). Súbelo aquí: reemplaza el anterior. En una secuencia, estilo «Biblioteca»."));
}
const FAMILIAS_BAJO = [["Rodantes", ["rolling","fullon","galope","tresillo"]], ["Con aire", ["offbeat","saltado","sincopado","trote","chillgressive"]], ["Largas", ["zenon"]],
  ["Goa 90", ["goa90","goa90_var","goa90_mezcla","goa90_lsd","goa90_303","goa90_capas","goa90_grave","goa90_alta"]], ["Lentos", ["dub","sub"]]];

// --- Variante y clips: un solo componente para todos los motores ---
// Variante plegable: cerrada, la seed que suena, el clip y «Otra»; abierta, A/B, favoritas, la
// seed a mano y (si el motor tiene) la pestaña de clips. Los clips funcionan igual en todos:
// tocar uno entra en el próximo compás y prende el motor, el motor recuerda su nombre
// («· modificado» si después cambiaste algo), Parar lo calla, y salida/canal se quedan.
let clipsAbiertos = new Set();
const fabricas = {};   // clips de fábrica por motor (los manda la Pi una vez)
async function cargarFabrica(motor) {
  if (fabricas[motor]) return;
  fabricas[motor] = [];
  try { fabricas[motor] = (await (await fetch(`/api/clips/fabrica?motor=${motor}`)).json()).clips; renderMotores(); } catch (e) { delete fabricas[motor]; }
}
async function intentar(f) { try { await f(); } catch (e) { aviso(e.message, true); } }
async function aplicarAntes() { clearTimeout(temporizador); await api("/api/config", cfg); }

const IGNORAR_CLIP = new Set(["nombre", "con_variante", "fabrica", "activa", "activo", "disparo", "salida", "canal", "capa_canal", "filtro_cc",
  "llamada_salida", "llamada_canal", "respuesta_salida", "respuesta_canal"]);
// Qué motor es cada id: «sec0», «bajo», «pads», «dialogo».
const motorDeId = (id) => id.startsWith("sec") ? "secuencia" : id;
function valoresDe(id) {
  if (id.startsWith("sec")) return cfg.secuencia[parseInt(id.slice(3))] || {};
  if (id === "dialogo") {
    const v = Object.assign({}, cfg.dialogo);
    for (const voz of ["llamada", "respuesta"]) for (const [k, x] of Object.entries(cfg[voz])) v[`${voz}_${k}`] = x;
    return v;
  }
  return cfg[id] || {};
}
const listaClipsDe = (id) => id.startsWith("sec") ? cfg.clip : id === "dialogo" ? (cfg.clip_dialogo || []) : (cfg["clip_" + id] || []);
function estadoClipDe(id) {
  // {clip, activa, cola} como una fila del lanzador.
  const e = ultimoEstado || {};
  if (id.startsWith("sec")) return (e.filas || [])[parseInt(id.slice(3))] || {};
  if (id === "dialogo") return e.fila_dialogo || {};
  const n = (e.clips_motor || {})[id];
  return {clip: n, activa: !!(n && cfg[id] && cfg[id].activo), cola: null};
}
function nombreClipDe(id) {
  const f = estadoClipDe(id);
  if (!f.activa || !f.clip) return "";
  const c = listaClipsDe(id).find((x) => x.nombre === f.clip) || (fabricas[motorDeId(id)] || []).find((x) => x.nombre === f.clip);
  if (!c) return f.clip;
  const v = valoresDe(id);
  const cambio = Object.keys(c).some((k) => !IGNORAR_CLIP.has(k) && !(k === "seed" && c.con_variante === false) && k in v && v[k] !== c[k]);
  return f.clip + (cambio ? " · modificado" : "");
}

function pestanaClip(id) {
  const n = nombreClipDe(id);
  return el("button", {type: "button", className: "pestana-clip" + (clipsAbiertos.has(id) ? " abierta" : ""), "data-pestana-clip": id,
    "aria-expanded": clipsAbiertos.has(id) ? "true" : "false", textContent: (n ? `Clip: ${n}` : "Sin clip") + " ▾",
    onclick: () => { clipsAbiertos.has(id) ? clipsAbiertos.delete(id) : clipsAbiertos.add(id); renderMotores(); }});
}

function cajaClips(m) {
  cargarFabrica(m.motor);
  const agrupar = leerLocal("clips_por_estilo", "0") === "1" && m.estiloDe;
  const clave = m.claveEstilo || "estilo";
  const lista = el("div", {className: "clips-lista"});
  const filaClip = (c, ci) => el("div", {className: "clip-fila"}, [
    el("button", {type: "button", className: "clip", "data-clip": c.nombre, onclick: () => intentar(() => m.lanzar({clip: ci}))}, [
      el("span", {className: "clip-nombre", textContent: c.nombre}),
      el("span", {className: "mut", textContent: [agrupar || !m.estiloDe ? "" : m.estiloDe(c), c.con_variante === false ? "sin variante" : c.seed].filter(Boolean).join(" · ")})]),
    el("button", {type: "button", className: "clip-menu", textContent: "⋯", "aria-label": `Opciones de ${c.nombre}`, onclick: () => menuClip(m, c, ci)}),
  ]);
  const clips = m.clips.map((c, ci) => [c, ci]);
  if (!clips.length) lista.append(el("p", {className: "mut", style: "margin:4px 0", textContent: "Todavía no guardas clips."}));
  else if (agrupar) {
    for (const v of m.ordenEstilos) {
      const de = clips.filter(([c]) => c[clave] === v);
      if (de.length) lista.append(el("span", {className: "familia-nombre", textContent: m.nombreEstilo(v)}), ...de.map(([c, ci]) => filaClip(c, ci)));
    }
  } else lista.append(...clips.map(([c, ci]) => filaClip(c, ci)));
  if (nombreClipDe(m.id)) lista.append(el("button", {type: "button", className: "clip", textContent: "○ Sin clip · sigue sonando igual, sin preset",
    onclick: () => intentar(m.soltar)}));
  lista.append(el("button", {type: "button", className: "clip parar", textContent: "■ Parar en el próximo compás", "data-parar": "1", onclick: () => intentar(m.parar)}));
  const fab = fabricas[m.motor] || [];
  const caja = el("div", {className: "clips-caja", "data-clips-de": m.id}, [
    clips.length > 1 && m.estiloDe ? el("label", {className: "fila mut", style: "min-height:36px;font-size:13px"}, [
      el("span", {textContent: clave === "progresion" ? "Agrupar por progresión" : "Agrupar por estilo"}),
      el("input", {type: "checkbox", checked: !!agrupar, onchange: (e) => { escribirLocal("clips_por_estilo", e.target.checked ? "1" : "0"); renderMotores(); }})]) : null,
    lista,
    el("button", {type: "button", textContent: "+ Guardar lo que suena", onclick: () => hojaGuardarClip(m)}),
    fab.length ? recordar(el("details", {className: "voz"}, [el("summary", {}, [el("span", {textContent: "De fábrica"}), el("span", {className: "der mut", textContent: "uno por género"})]),
      el("div", {className: "cuerpo clips-fabrica", style: "padding-top:2px"}, fab.map((c) => el("button", {type: "button", className: "clip", "data-clip": c.nombre,
        onclick: () => intentar(() => m.lanzar({fabrica: c.fabrica}))}, [
        el("span", {className: "clip-nombre", textContent: c.nombre}),
        el("span", {className: "mut", textContent: m.estiloDe ? m.estiloDe(c) : "sin variante"})])))]), `fabrica-${m.motor}`, false) : null,
  ].filter(Boolean));
  setTimeout(pintarClips);
  return caja;
}

function hojaGuardarClip(m) {
  const nombre = el("input", {type: "text", value: m.nombrePorDefecto, maxLength: 40, "aria-label": "Nombre del clip"});
  const conSeed = el("input", {type: "checkbox", checked: true});
  let d;
  d = hoja("Guardar lo que suena", m.titulo, [
    el("label", {className: "campo"}, ["Nombre", nombre]),
    el("label", {className: "fila", style: "min-height:44px"}, [el("span", {}, ["Incluir la variante", el("br"),
      el("span", {className: "mut", textContent: `Con la seed ${m.seed}. Sin ella, al tocarlo se queda la variante que esté sonando`})]), conSeed]),
    el("div", {className: "acciones"}, [
      el("button", {type: "button", textContent: "Cancelar", onclick: () => d.close()}),
      el("button", {type: "button", className: "prim", textContent: "Guardar", onclick: () => intentar(async () => {
        await aplicarAntes(); await m.guardar({nombre: nombre.value, variante: conSeed.checked});
        d.close(); clipsAbiertos.add(m.id); await recargar(); aviso("Clip guardado"); })})]),
  ]);
  nombre.focus(); nombre.select();
}

function menuClip(m, c, ci) {
  const nombre = el("input", {type: "text", value: c.nombre, maxLength: 40, "aria-label": "Nombre del clip"});
  let d;
  d = hoja(c.nombre, [m.estiloDe ? m.estiloDe(c) : "", c.con_variante === false ? "sin variante" : c.seed].filter(Boolean).join(" · "), [
    el("label", {className: "campo"}, ["Renombrar", el("div", {style: "display:flex;gap:8px"}, [nombre,
      el("button", {type: "button", textContent: "Listo", onclick: () => intentar(async () => {
        await m.api("renombrar", {indice: ci, nombre: nombre.value}); d.close(); await recargar(); })})])]),
    el("div", {className: "acciones", style: "margin-top:12px"}, [
      el("button", {type: "button", className: "ancho", textContent: `Guardar lo que suena aquí (${m.quien})`, onclick: () => intentar(async () => {
        const antes = JSON.parse(JSON.stringify(c));
        await aplicarAntes(); await m.guardar({indice: ci}); d.close(); await recargar();
        avisoDeshacer(`«${c.nombre}» ahora guarda lo que suena`, async () => {
          await m.api("borrar", {indice: ci}); await m.api("restaurar", {indice: ci, clip: antes}); await recargar(); });
      })}),
      el("button", {type: "button", className: "ancho", style: "color:var(--bad);border-color:var(--badline)", textContent: "Borrar", onclick: () => intentar(async () => {
        const antes = JSON.parse(JSON.stringify(c));
        await m.api("borrar", {indice: ci}); d.close(); await recargar();
        avisoDeshacer(`Clip «${c.nombre}» borrado`, async () => { await m.api("restaurar", {indice: ci, clip: antes}); await recargar(); });
      })}),
    ]),
  ]);
}

// Lo que cambia de un motor a otro.
function clipsDeSecuencia(i, s) {
  return {id: `sec${i}`, motor: "secuencia", clips: cfg.clip, seed: s.seed, quien: `secuencia ${s.nombre}`,
    titulo: `Secuencia ${s.nombre} · ${nombreEstilo(s.estilo)}`, nombrePorDefecto: `${nombreEstilo(s.estilo)} ${s.seed}`,
    estiloDe: (c) => nombreEstilo(c.estilo), nombreEstilo, ordenEstilos: ORDEN_ESTILOS,
    lanzar: async (q) => { await api("/api/lanzar", Object.assign({fila: i}, q)); await recargar(); estado(); },
    parar: async () => { await api("/api/detener", {fila: i}); await recargar(); estado(); },
    soltar: async () => { await enviarPendiente(); await api("/api/clip/soltar", {fila: i}); await recargar(); estado(); },
    guardar: (q) => api("/api/clip/guardar", Object.assign({fila: i}, q)),
    api: (accion, q) => api(`/api/clip/${accion}`, q)};
}
const nombreBajo = (v) => (ESTILOS_BAJO.find((x) => x[0] === v) || [, v])[1];
const nombreProgresion = (v) => ((PROGRESIONES.find((x) => x[0] === v) || [, v || ""])[1] || "").split(" · ")[0];
const CLIPS_MOTOR = {
  bajo: {titulo: "Bajo", estiloDe: (c) => nombreBajo(c.estilo), nombreEstilo: nombreBajo, ordenEstilos: () => ESTILOS_BAJO.map((x) => x[0])},
  pads: {titulo: "Pads", estiloDe: (c) => nombreProgresion(c.progresion), nombreEstilo: nombreProgresion, ordenEstilos: () => PROGRESIONES.map((x) => x[0]), claveEstilo: "progresion"},
  dialogo: {titulo: "Diálogo", estiloDe: null},
};
function clipsDeMotor(motor) {
  const o = CLIPS_MOTOR[motor];
  const sec = cfg[motor];
  return {id: motor, motor, clips: listaClipsDe(motor), seed: sec.seed, quien: o.titulo.toLowerCase(), titulo: o.titulo,
    nombrePorDefecto: `${o.estiloDe ? o.estiloDe(sec) + " " : ""}${sec.seed}`, estiloDe: o.estiloDe, nombreEstilo: o.nombreEstilo,
    ordenEstilos: o.ordenEstilos ? o.ordenEstilos() : [], claveEstilo: o.claveEstilo,
    lanzar: async (q) => { await aplicarAntes(); await api("/api/motor/clip/lanzar", Object.assign({motor}, q)); await recargar(); estado(); },
    parar: async () => { await aplicarAntes(); await api("/api/motor/clip/parar", {motor}); await recargar(); estado(); },
    soltar: async () => { await aplicarAntes(); await api("/api/clip/soltar", {motor}); await recargar(); estado(); },
    guardar: (q) => api("/api/motor/clip/guardar", Object.assign({motor}, q)),
    api: (accion, q) => api(`/api/motor/clip/${accion}`, Object.assign({motor}, q))};
}

// La tarjeta Variante. obj: la sección con su seed · clave: dónde guarda A/B en este teléfono ·
// id: el motor para los clips (o null si ese motor no tiene clips).
function bloqueVariante(obj, clave, id, titulo = "Variante") {
  const m = id ? (id.startsWith("sec") ? clipsDeSecuencia(parseInt(id.slice(3)), obj) : clipsDeMotor(id)) : null;
  if (m) cargarFabrica(m.motor);
  const seed = el("input", {type: "text", value: obj.seed, style: "font-family:ui-monospace,Menlo,monospace", "aria-label": `${titulo} escrita a mano`,
    onchange: (e) => { const v = e.target.value.trim(); if (v && v !== obj.seed) { obj.seed = v; guardar(); renderMotores(); } }});
  const conPerfil = id && id.startsWith("sec") && obj.estilo !== "roll" && PERFILES_APP && PERFILES_APP.length;
  const {buscador, fila: filaPerfil} = conPerfil ? perfilBuscador(clave) : {buscador: null, fila: null};
  const ab = varianteAB(obj, clave, buscador);
  const seedCab = el("span", {className: "seed-cab", textContent: obj.seed});
  const clip = id ? nombreClipDe(id) : "";
  // El «Otra» de arriba es el mismo de A/B: la que probabas pasa al historial y la nueva queda en B.
  ab.addEventListener("click", () => setTimeout(() => { seedCab.textContent = obj.seed; }));
  const otra = el("button", {type: "button", className: "prim otra-cab", textContent: "Otra", "aria-label": `Otra ${titulo.toLowerCase()}`,
    onclick: (e) => { e.preventDefault(); e.stopPropagation(); ab.querySelector(".ab-fila .prim").click(); seedCab.textContent = obj.seed; }});
  return recordar(el("details", {className: "card variante-card"}, [
    el("summary", {}, [
      el("span", {className: "cab"}, [el("b", {textContent: titulo}),
        id ? el("span", {"data-sub-clip": id, textContent: clip ? `Clip: ${clip}` : "Sin clip"}) : el("span", {textContent: "la seed arma las notas"})]),
      seedCab, otra]),
    el("div", {className: "cuerpo"}, [
      m ? el("div", {className: "fila", style: "gap:8px;justify-content:flex-end"}, [pestanaClip(id)]) : null,
      m && clipsAbiertos.has(id) ? cajaClips(m) : null,
      filaPerfil,
      ab,
      conPerfil ? el("button", {type: "button", textContent: "Llevar al tema en Ideas →", onclick: () => abrirIdeas(parseInt(id.slice(3)))}) : null,
      typeof obj.ancla === "string" && obj.estilo !== "roll" ? casillasAncla(obj) : null,
      el("details", {className: "voz"}, [el("summary", {}, [el("span", {textContent: "Escrita a mano"}), el("span", {className: "der", textContent: obj.seed})]),
        el("div", {className: "cuerpo"}, [el("label", {className: "campo"}, ["Seed (cualquier texto)", seed])])]),
    ].filter(Boolean)),
  ]), `variante-${clave}`, false);
}

// «La seed también decide»: por módulo, esos ajustes salen de la seed y cambian con ella.
// Solo cosas que caen en la rejilla (posición, swing, tresillo, eco, largo y octava quedan tuyos).
// Al desmarcar, los ajustes se quedan con lo que había elegido la seed.
function casillasAncla(o) {
  const i = motorDe(o);
  const mods = i ? modulosDeMotor(i.motor) : [];
  if (!mods.length) return null;
  const marcados = new Set(modulosAncla(o));
  const fila = el("div", {style: "display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:2px 8px;font-size:13px"}, mods.map(([m, texto, detalle]) => el("label", {style: "display:flex;align-items:center;gap:6px;min-height:36px", title: detalle}, [
    el("input", {type: "checkbox", checked: marcados.has(m), "aria-label": `La seed decide ${texto.toLowerCase()} (${detalle})`,
      onchange: (e) => { e.target.checked ? marcados.add(m) : marcados.delete(m);
        i.dueno.ancla = mods.map((x) => x[0]).filter((x) => marcados.has(x)).join(","); guardar(); renderMotores(); }}),
    el("span", {textContent: texto})])));
  return el("div", {className: "campo"}, [el("b", {textContent: "La seed también decide", style: "font-weight:600"}), fila,
    ayuda("Lo marcado sale de la seed y cambia con cada «Otra» (más tenue abajo). Si mueves uno de esos controles, en la app o en el nanoKONTROL2, ese módulo pasa a ser tuyo. Todo queda en sincronía con el beat: a tiempo, a contratiempo o corrido por semicorcheas, nunca swing ni tresillos.")]);
}

function pintarFila(caja, f) {
  caja.querySelectorAll("[data-clip]").forEach((b) => {
    const n = b.dataset.clip;
    b.classList.toggle("cola", f.cola === n);
    b.classList.toggle("sonando", !!f.activa && f.clip === n && f.cola !== n);
  });
  const parar = caja.querySelector("[data-parar]");
  if (parar) parar.classList.toggle("cola", f.cola === "detener");
}

// Largo del patrón (secuencia y tocado): atajos y cualquier número de 2 a 64.
function campoLargo(s) {
  if (s.estilo === "roll") return [ayuda("Con Piano roll el largo es el «Largo del loop» del editor.")];
  if (s.estilo === "biblioteca") return [ayuda("Con Biblioteca el largo lo da el clip (o el tramo que elijas en Estilo).")];
  if (s.estilo === "flauta") return [ayuda("La flauta dura 8 compases, con sus propios largos, adornos y respiraciones.")];
  if (s.estilo === "acidotd3") return [ayuda("El Ácido TD-3 dura 8 compases, con sus propios largos, slides y acentos.")];
  if (s.estilo === "goapsy") return [ayuda("Goa to Psytrance dura 8 compases, con sus propios largos de nota.")];
  if (s.estilo === "psygoa") return [ayuda("Con PsyGoaEngine el largo son los compases que elijas en Estilo.")];
  if (FRASEADOS.includes(s.estilo)) return [ayuda(`Con ${nombreEstilo(s.estilo)} el largo lo da la frase (en Estilo).`)];
  return [
    campo("Largo del patrón · de 2 a 64 pasos", segmentado([["16","16"],["13","13"],["11","11"],["7","7"]], String(s.largo), (v) => { s.largo = parseInt(v); renderMotores(); guardar(); }, 4)),
    numeroDe(s, "largo", "Pasos", 2, 64, renderMotores),
    ayuda("16 da un compás; 32 o 64, dos o cuatro. 13, 11 o 7 se desfasan contra el compás y el patrón va girando (polirritmia)."),
  ];
}

function panelSecuencia(i) {
  const s = cfg.secuencia[i];
  const texto = (k, etiqueta, extra = {}) => {
    const inp = el("input", Object.assign({type: "text", value: s[k],
      onchange: () => { s[k] = inp.value.trim() || s[k]; inp.value = s[k]; renderMotores(); renderMutes(); guardar(); }}, extra));
    return el("label", {className: "campo"}, [etiqueta, inp]);
  };
  const conFrase = FRASEADOS.includes(s.estilo);
  const usaCada = s.mutacion > 0 || s.mutacion_ritmo > 0 || s.molde_muta > 0;
  const pos = POSICIONES.find((x) => x[0] === s.posicion)[1].toLowerCase();
  const rel = RELACIONES.find((x) => x[0] === s.relacion)[1].toLowerCase();
  return [
    cabMotor(`Secuencia ${s.nombre}`, `${s.salida} · canal ${s.canal} · ${armoniaTexto(s)}`, s, "activa", null,
      el("span", {style: "display:flex;gap:4px"}, [botonDuplicar(s), botonFabrica(i, s)].filter(Boolean))),
    franjaPatron(i),
    estiloDeSecuencia(s, "sec-estilo"),
    bloqueVariante(s, `sec-${s.nombre}`, `sec${i}`),
    el("div", {className: "grupos"}, [
      grupo("sec-mas", "Más o menos notas", [porcentaje(s.densidad), pos, conFrase ? `frase de ${s.frase || 2}` : s.estilo === "biblioteca" ? "largo del clip" : `${s.largo} pasos`, `largo ${gateTexto(s.gate)}`, s.filtro ? "con filtro" : ""].filter(Boolean).join(" · "), [
        deslizador(s, "densidad", "Densidad", 0, 1, 0.05, (v) => v === 1 ? "todas las notas" : porcentaje(v)),
        s.estilo === "roll" || s.estilo === "biblioteca" || s.estilo === "psygoa" || s.estilo === "goapsy" || s.estilo === "acidotd3" || s.estilo === "flauta" ? null : campo("Dónde caen las notas", segmentado(POSICIONES, s.posicion, (v) => { s.posicion = v; renderMotores(); guardar(); }, 2)),
        s.estilo === "roll" || s.estilo === "biblioteca" || s.estilo === "psygoa" || s.estilo === "goapsy" || s.estilo === "acidotd3" || s.estilo === "flauta" ? null : ayuda(POS_TEXTO[s.posicion]),
        ...campoLargo(s),
        deslizador(s, "gate", "Largo de las notas", 0.05, 1, 0.05, (v) => `${gateTexto(v)} (${porcentaje(v)})`),
        deslizador(s, "gate_random", "Variación del largo", 0, 1, 0.05, porcentaje),
        deslizador(s, "largas", "Notas sostenidas sobre los silencios", 0, 1, 0.05, porcentaje),
        el("span", {className: "familia-nombre", textContent: "Filtro"}),
        moldeEditor(s, "La seed arma las notas y el filtro decide cuáles pasan: ● = pasa, ? = a veces, vacío = bloqueado. Cambiar la seed cambia las notas que pasan.",
          null, null, () => s.mutar_cada, () => renderMotores()),
      ]),
      grupo("sec-corre", "Cómo corre", [VELOCIDADES_SEC.find((v) => v[0] === String(s.pulso || 1))?.[1] || "Normal",
          SENTIDOS_SEC.find((r) => r[0] === (s.recorrido || "adelante"))?.[1] || "Adelante"].join(" · "), [
        campo("Velocidad", segmentado(VELOCIDADES_SEC, String(s.pulso || 1), (v) => { soltarAncla(s, "pulso"); s.pulso = parseInt(v); guardar(); renderMotores(); }, 4)),
        ayuda("Más lenta: cada paso dura 2, 4 u 8 semicorcheas y las notas se alargan igual. El patrón no cambia, solo se estira."),
        campo("Sentido", segmentado(SENTIDOS_SEC, s.recorrido || "adelante", (v) => { s.recorrido = v; guardar(); renderMotores(); }, 4)),
        ayuda(SENTIDOS_AYUDA[s.recorrido || "adelante"]),
      ]),
      bloqueCanon(s, i),
      s.estilo === "roll" ? null : bloquePoli(s),
      grupo("sec-mutar", "Que cambie solo", s.estilo === "biblioteca" && s.bib_tal_cual ? "como viene" : s.bloqueada ? "congelada" : !usaCada && !s.dejavu ? "fija" :
        [s.mutacion ? `notas ${porcentaje(s.mutacion)}` : "", s.mutacion_ritmo ? `ritmo ${porcentaje(s.mutacion_ritmo)}` : "", s.molde_muta ? "filtro" : "", s.dejavu ? "déjà vu" : "", `cada ${s.mutar_cada}`].filter(Boolean).join(" · "), [
        s.estilo === "biblioteca" && s.bib_tal_cual ? ayuda("«Como viene» está prendido (en Estilo): el loop suena tal cual y estos controles no actúan hasta que lo apagues.") : null,
        deslizador(s, "mutacion", "Mutación de notas", 0, 1, 0.05, (v) => s.bloqueada ? "congelada" : v === 0 ? "fija" : porcentaje(v), () => renderMotores()),
        deslizador(s, "mutacion_ritmo", "Mutación de ritmo", 0, 1, 0.05, (v) => s.bloqueada ? "congelada" : v === 0 ? "apagada" : porcentaje(v), () => renderMotores()),
        deslizador(s, "respuesta_par", "Respuesta en el compás par", 0, 1, 0.05, (v) => v === 0 ? "apagada" : `${porcentaje(v)} de las notas del tiempo 4`),
        s.respuesta_par > 0 ? ayuda("Como en los packs: en el 2.º compás de cada par, el último tiempo toma otras notas (♭7, 5.ª, ♭3, octava, ♭2) y el siguiente vuelve. Distinto en cada par, mismo ritmo.") : null,
        s.estilo !== "roll" ? deslizador(s, "gestos", "Vida de la frase (8 compases)", 0, 1, 0.05, (v) => v === 0 ? "el compás se repite igual" : `${Math.round(v * 200)} % · mueve también los aires de la densidad`) : null,
        s.estilo === "roll" ? null : deslizador(s, "operadores", "Variación del motivo al final de la frase", 0, 1, 0.05, (v) => v === 0 ? "apagada" : `${porcentaje(v)} de las frases`, () => renderMotores()),
        s.estilo !== "roll" && s.operadores > 0 ? deslizador(s, "operador_frase", "Largo de la frase", 1, 16, 1, (v) => v === 1 ? "cada compás" : `${v} compases (el último varía)`) : null,
        s.estilo !== "roll" && s.operadores > 0 ? ayuda("Como un compositor varía un motivo sin perderlo: el último compás de la frase entra una semicorchea tarde (síncopa), abre sus intervalos con el mismo contorno, o salta de octava en semicorcheas débiles. Cada frase elige uno, siempre igual con la misma seed.") : null,
        ayuda("Además de las notas, el ritmo cambia de a poco: mueve una nota a un lugar vecino, agrega o quita una, o vuelve al ritmo original. Respeta dónde caen las notas y la cantidad se mantiene cerca de la original."),
        usaCada ? numeroDe(s, "mutar_cada", "Cada (compases, de 1 a 64)", 1, 64, () => renderMotores()) : null,
        usaCada && s.molde_muta > 0 ? ayuda("También marca cada cuánto muta el filtro de notas.") : null,
        casilla(s, "bloqueada", "Congelar el patrón", "La mutación no lo cambia (un clip guardado congelado entra congelado)", () => renderMotores()),
        casilla(s, "sigue_energia", "La energía la mueve", "Con poca energía (intro, break) toca menos notas y más suave; con mucha, más acentos y fuerza. Las secuencias nuevas vienen sin esto: suenan tal cual su seed en cualquier parte", () => renderMotores()),
        casilla(s, "director", "El director la varía", "Con la variación de Ajustes prendida, cada período le cambia notas, la sube de octava o la deja más callada. Las secuencias nuevas vienen sin esto: suenan tal cual su seed", () => renderMotores()),
        ...(s.estilo === "roll" ? [] : bloqueDejaVu(s, "vuelta del patrón", "vueltas del patrón", true)),
      ]),
      grupo("sec-groove", "Groove", [`swing ${Math.round(s.swing * 200)} %`, s.acentos_ciclo >= 2 ? `acentos cada ${s.acentos_ciclo}` : `acentos ${porcentaje(s.acentos)}`,
        s.repeticion ? `redobles ${porcentaje(s.repeticion)}` : "sin redobles", s.fusas ? `fusas ${porcentaje(s.fusas)}` : "",
        i > 0 && (s.corrimiento || s.complementar || s.separar) ? "con la otra voz" : ""].filter(Boolean).join(" · "), [
        deslizador(s, "swing", "Swing", 0, 0.5, 0.05, (v) => Math.round(v * 200) + " %"),
        campo("Dónde caen los acentos", segmentado([["azar", "Al azar"], ["ciclo", "En ciclo"]], s.acentos_ciclo >= 2 ? "ciclo" : "azar",
          (v) => { soltarAncla(s, "acentos_ciclo"); s.acentos_ciclo = v === "ciclo" ? 3 : 0; s.acentos_desfase = 0; renderMotores(); guardar(); }, 2)),
        ...(s.acentos_ciclo >= 2 ? [
          deslizador(s, "acentos_ciclo", "Ciclo", 2, 16, 1, (v) => `cada ${v} semicorcheas${16 % v ? " · cruza la barra" : ""}`,
            () => { if (s.acentos_desfase >= s.acentos_ciclo) s.acentos_desfase = 0; renderMotores(); }),
          deslizador(s, "acentos_desfase", "Desfase", 0, s.acentos_ciclo - 1, 1, (v) => v === 0 ? "desde el uno" : `corrido ${v} semicorchea${v > 1 ? "s" : ""}`),
          deslizador(s, "acentos_octava", "Octava en los acentos", 0, 1, 0.05, (v) => v === 0 ? "misma nota" : `${porcentaje(v)} saltan a la octava`),
          ayuda("El acento cae cada N semicorcheas contadas desde el inicio del tema, no desde el patrón: con 3 suena «3 contra 4» y se realinea cada 3 compases (los redobles y pedales del Goa clásico). Las notas no cambian; con «Octava en los acentos», las acentuadas suben una octava (12 0 0 | 12 0 0). Reemplaza a los acentos al azar y a los del patrón."),
        ] : [
          deslizador(s, "acentos", "Acentos", 0, 1, 0.05, porcentaje),
          ayuda("En Ácido 303, acentos y slides son la cantidad total; en los otros estilos se suman."),
        ]),
        el("div", {className: "dos"}, [numeroDe(s, "velocidad", "Fuerza normal (1-127)", 1, 127), numeroDe(s, "acento", "Fuerza del acento (1-127)", 1, 127)]),
        deslizador(s, "vel_random", "Variación de fuerza", 0, 1, 0.05, porcentaje),
        deslizador(s, "repeticion", "Redobles", 0, 1, 0.05, porcentaje),
        deslizador(s, "fusas", "Remate en fusas", 0, 1, 0.05, (x) => x === 0 ? "nunca" : x > 0.6 ? `en ${porcentaje(x)} de las frases · desde el tiempo 3` : `en ${porcentaje(x)} de las frases`,
          () => renderMotores()),
        s.fusas > 0 ? numeroDe(s, "fusas_frase", "Frase (compases, de 1 a 16)", 1, 16) : null,
        ayuda("Como el remate del bajo: en el compás que cierra la frase, las notas del último tiempo se parten en dos fusas y la fuerza sube pareja hasta el uno. Un mini rise sin redoble."),
        el("span", {className: "familia-nombre", textContent: "Tresillo (el truco de Posford)"}),
        deslizador(s, "tresillo", "Tresillo", 0, 1, 0.05, (v) => v === 0 ? "apagado" : v === 1 ? "tresillos (3 por tiempo)" : `${porcentaje(v)} hacia el tresillo`),
        casilla(s, "tresillo_subida", "En la subida, de tresillos a semicorcheas", "Arranca la subida en tresillos y llega al drop en semicorcheas (3 por tiempo, el 4.º paso calla mientras dura)"),
        ayuda("Tres notas por tiempo, corridas hacia el tresillo. En la subida el morph se hace solo; el reloj MIDI (24 pulsos por negra) lo hace en 2 o 3 pasos."),
        el("span", {className: "familia-nombre", textContent: "Eco MIDI"}),
        campo("Eco", segmentado([["no", "No"], ["3/16", "3/16"], ["1/8", "1/8"], ["1/4", "1/4"], ["3/8", "3/8"]], s.eco || "no", (v) => { s.eco = v; renderMotores(); guardar(); }, 5)),
        s.eco && s.eco !== "no" ? numeroDe(s, "eco_repeticiones", "Repeticiones (1-4)", 1, 4) : null,
        s.eco && s.eco !== "no" ? deslizador(s, "eco_caida", "Cuánto baja cada repetición", 0.1, 0.9, 0.05, porcentaje) : null,
        s.eco && s.eco !== "no" ? casilla(s, "eco_huecos", "Solo en los huecos", "Donde el patrón toca, no hay eco (como un delay en el mix)") : null,
        ayuda("El delay de 3/16 es el efecto más usado del Goa: aquí lo hace Yantra repitiendo la nota más suave, para los sintes que no tienen delay (la MicroFreak, por ejemplo)."),
        ...(i > 0 ? [
          el("span", {className: "familia-nombre", textContent: "Con la otra voz"}),
          ayuda(`Para que dos secuencias no se pisen. Esta mira a la primera secuencia activa de la lista (la ${cfg.secuencia[0].nombre || "1"}, normalmente el lead). Todo es opcional: en cero toca libre.`),
          deslizador(s, "corrimiento", "Corrimiento", 0, 15, 1, (v) => v === 0 ? "en su lugar" : `entra ${v} semicorchea${v > 1 ? "s" : ""} tarde`),
          ayuda("Corre el patrón dentro de la rejilla. 1 o 3 suelen caer en los huecos del lead; 2 lo pone a contratiempo. Moverlo en vivo es un efecto en sí."),
          deslizador(s, "complementar", "Complementar", 0, 1, 0.05, (v) => v === 0 ? "apagado" : v <= 0.5 ? `${porcentaje(v)} · cede en los tiempos y acentos del lead` : v < 1 ? `${porcentaje(v)} · cede también en el resto` : "100 % · hocket: solo en los huecos del lead"),
          ayuda("Calla donde el lead ataca: hasta 50 % cede en sus tiempos fuertes y acentos, más arriba también en las demás notas. Al 100 % las dos voces arman una sola línea (hocket). Necesita un lead con huecos: con un pedal que toca todas las semicorcheas, esta voz se queda casi muda."),
          casilla(s, "separar", "Separar las notas", "Arregla los choques con el lead. En las notas: si choca de cerca (segunda, séptima o tritono a menos de una octava, o la misma nota), va a la nota consonante más cercana, primero del acorde; la ♭9 del frigio (raíz abajo, ♭2 arriba) se respeta, y si el lead ataca encima de una nota larga que choca, esa nota se corta. En el ritmo: las notas corridas (tresillos, swing) que caerían pegadas a un golpe del lead se alinean con él, para que no suenen como flam", () => renderMotores()),
        ] : []),
      ]),
      grupo("sec-altura", "Altura", [octavaTexto(s.octava), `desde ${rel}`, `slides ${porcentaje(s.slide)}`, s.raga ? `raga ${s.raga}` : "", s.escala_color ? "color" : "",
        s.caracter && ESTILOS_CARACTER.includes(s.estilo) ? CARACTERES.find((x) => x[0] === s.caracter)[1].toLowerCase() : "",
        s.inercia && ESTILOS_CARACTER.includes(s.estilo) ? "inercia" : ""].filter(Boolean).join(" · "), [
        deslizador(s, "octava", "Octava (brillo)", -3, 3, 1, octavaTexto),
        campo("Parte desde", segmentado(RELACIONES, s.relacion, (v) => { s.relacion = v; renderMotores(); guardar(); }, 2)),
        deslizador(s, "saltos", "Saltos de octava", 0, 1, 0.05, porcentaje),
        deslizador(s, "slide", "Slides", 0, 1, 0.05, porcentaje),
        ayuda("Para que los slides deslicen, pon el sinte en mono o legato con glide."),
        deslizador(s, "pedal", "Vuelve a la nota larga", 0, 1, 0.05, porcentaje),
        ayuda("Cuánto regresa a la nota base entre las demás: más alto, más hipnótico."),
        ...controlesCaracter(s),
        deslizador(s, "deslices", "Deslices de notas", 0, 1, 0.05, (v) => v === 0 ? "apagado" : porcentaje(v)),
        ayuda("Opcional. Notas que respiran (se sostienen sobre la raíz que sigue), notas llenas y aproximaciones por grado al adorno que viene, todo en la rejilla y sin pisarse. No cambia la escala."),
        campo("Voz doble", segmentado([["","No"],["tercera","3.ª"],["cuarta","4.ª"],["quinta","5.ª"],["sexta","6.ª"],["octava","8.ª"]], s.doble || "", (v) => { s.doble = v; guardar(); }, 6)),
        ayuda("Una segunda voz paralela por grados de la escala, un poco más suave (como los stabs de dos notas de los packs). Necesita un sinte polifónico."),
        deslizador(s, "techo", "Techo (nota más alta)", 36, 127, 1, (v) => v >= 127 ? "sin techo" : `${nombreMidi(v)} · lo de arriba baja una octava`),
        ayuda("Si una seed o el director la llevan muy aguda, lo que pasa del techo vuelve a sonar una octava abajo: misma nota, mismo ritmo."),
        deslizador(s, "semitono", "♭2 (medio tono sobre la raíz)", 0, 1, 0.05, (v) => v === 0 ? "como sale" : porcentaje(v), () => renderMotores()),
        ayuda("Cambia notas de los pasos débiles por el medio tono sobre la raíz: la tensión hipnótica del psytrance. Los tiempos fuertes quedan firmes."),
        casillaVecina(s),
        campo("Escala de color", segmentado(ESCALAS_COLOR, s.escala_color || "", (v) => { s.escala_color = v; renderMotores(); guardar(); }, 2)),
        ayuda(COLOR_TEXTO[s.escala_color || ""]),
        campo("Raga", segmentado(RAGAS, s.raga || "", (v) => { s.raga = v; renderMotores(); guardar(); }, 3)),
        ayuda(RAGA_TEXTO[s.raga || ""]),
        ...(s.raga ? [
          deslizador(s, "ornamentos", "Ornamentos de la raga", 0, 1, 0.05, (v) => v === 0 ? "solo la escala" : v < 0.3 ? `${porcentaje(v)} · sin frase típica` : `${porcentaje(v)} · con frase típica`),
          numeroDe(s, "bend_rango", "Rango de pitch bend del sinte (semitonos, 0 = sin bend)", 0, 24),
          ayuda("Todo cae en la rejilla de semicorcheas, sin fusas ni notas pisadas: los ornamentos toman los pasos de nota fija (Sa o Pa) que rodean a la nota adornada. Kan: el paso antes lleva la gracia que manda la raga. Gamak: los pasos después de una nota que tiembla hacen el trino (vecina, nota). Meend: la nota llega deslizándose con el pitch bend (pon el rango de tu sinte; 0 = sin bend). Andolan: vaivén de un cuarto de tono en las notas que tiemblan cuando se sostienen. Desde 30 %, en Goa clásico la respuesta cierra con la frase típica de la raga."),
        ] : []),
        armoniaPropia(s, () => renderMotores()),
      ]),
      grupo("sec-sonido", "Parche y filtro", [s.programa ? `parche ${s.programa}` : "", s.parche_corte >= 0 ? `corte ${s.parche_corte}` : "", s.parche_resonancia >= 0 ? `reso ${s.parche_resonancia}` : "", `filtro CC ${s.cc_filtro}`, s.subida_filtro ? "se abre en las subidas" : "", lfoResumen(s) === "apagado" ? "" : lfoResumen(s), s.fx ? "la interviene el FX" : ""].filter(Boolean).join(" · "), [
        programaDe(s),
        ...parcheFiltro(s),
        h3("Movimiento del filtro"),
        el("div", {className: "dos"}, [numeroDe(s, "cc_filtro", "CC del filtro (0-127)", 0, 127), numeroDe(s, "filtro_reposo", "Reposo (0-127)", 0, 127)]),
        ayuda("El reposo es dónde vuelve el filtro después de una subida: ponlo donde tienes la perilla del sinte. CC 74 = corte en la MC-101 y en la FM-1 con Shrub; en la MicroFreak es el 23."),
        el("label", {className: "fila", style: "min-height:44px"}, [
          el("span", {}, ["Se abre en las subidas", el("br"), el("span", {className: "mut", textContent: "Durante el rise el filtro se va abriendo hasta el drop"})]),
          el("input", {type: "checkbox", className: "switch", checked: !!s.subida_filtro, "aria-label": "Se abre en las subidas",
            onchange: (e) => { s.subida_filtro = e.target.checked; guardar(); renderMotores(); }})]),
        ...(s.subida_filtro ? [
          deslizador(s, "subida_desde", "Parte en", 0, 127, 1, (x) => `${x} (${Math.round(x / 1.27)} %)`),
          deslizador(s, "subida_hasta", "Al final de la subida", 0, 127, 1, (x) => x >= 127 ? "abierto del todo (127)" : `${x} (${Math.round(x / 1.27)} %)`),
          campo("Después del drop", segmentado([["vuelve","Vuelve al reposo"],["queda","Se queda ahí"]], s.subida_despues || "vuelve", (v) => { s.subida_despues = v; guardar(); renderMotores(); }, 2)),
          ayuda("Se abre cada vez más rápido y llega a «Al final de la subida» justo en el drop. Mientras dura la subida, un LFO sobre el mismo CC espera."),
        ] : []),
        ...editorLfo(s, "lfo", "LFO 1"),
        ...editorLfo(s, "lfo2", "LFO 2"),
        ayuda("Van sincronizados al compás y pueden mover cosas distintas a la vez (por ejemplo, corte y resonancia). Si el motor de FX interviene el mismo filtro en una subida, ese LFO espera y sigue después."),
        casilla(s, "fx", "La interviene el motor de FX",
          "En las subidas su filtro baja y se va abriendo hasta el drop, y suma redobles cada vez más seguidos. Fuera de las subidas, a veces el último tiempo de la frase se traba (stutter). Cuánto, lo decide la Locura del FX.", () => renderMotores()),
        s.fx && !s.subida_filtro ? deslizador(s, "subida_hasta", "Filtro al final de la subida", 0, 127, 1, (x) => x >= 127 ? "abierto del todo (127)" : `${x} (${Math.round(x / 1.27)} %)`) : null,
      ]),
      grupo("sec-midi", "Salida MIDI", salidaTexto(s), [
        el("div", {className: "dos"}, [texto("nombre", "Nombre", {maxLength: 12}), destinoDe(s, renderMotores)]),
        el("div", {className: "dos"}, [numeroDe(s, "canal", "Canal MIDI", 1, 16, renderMotores), numeroDe(s, "disparo", "Canal de su nota larga (0 = general)", 0, 16, renderMotores)]),
        el("button", {type: "button", textContent: "Eliminar secuencia", style: "color:var(--bad);border-color:var(--badline)",
          onclick: async () => { cfg.secuencia.splice(i, 1); motorSel = "pads"; render(); await enviarConfig(); avisoDeshacer(`Secuencia ${s.nombre} eliminada`, deshacerUltimo); }}),
      ]),
    ]),
  ].filter(Boolean);
}

// --- Lo que toca ahora: la franja de arriba del editor de secuencia ---
let patronTimer = null;
function franjaPatron(i) {
  const barras = el("div", {className: "pt-barras"});
  const info = el("span", {className: "mut", textContent: ""});
  const rango = el("span", {className: "mut", textContent: ""});
  const caja = el("div", {className: "card pt", "aria-label": "Lo que toca ahora"}, [
    el("div", {className: "fila", style: "gap:8px"}, [el("b", {textContent: "Lo que toca ahora"}), info]),
    barras, rango]);
  let firma = "";
  const pintar = (d) => {
    if (!d.corriendo || !d.activa) {
      if (firma !== "quieto" + d.activa) {
        firma = "quieto" + d.activa;
        barras.replaceChildren(el("p", {className: "mut pt-vacio", textContent: !d.activa ? "No suena: actívala arriba para oírla." : "Dale Play para ver lo que toca."}));
        info.textContent = ""; rango.textContent = "";
      }
      return;
    }
    const pasos = d.pasos.length ? d.pasos : Array(d.largo).fill(null);
    const notas = pasos.filter(Boolean).map((p) => p[0]);
    const bajo = notas.length ? Math.min(...notas) : 60, alto = notas.length ? Math.max(...notas) : 60;
    const nueva = JSON.stringify(pasos);
    if (nueva !== firma) {
      firma = nueva;
      const filas = [];
      for (let f = 0; f < pasos.length; f += 16) {
        filas.push(el("div", {className: "pt-fila"}, pasos.slice(f, f + 16).map((p, k) => {
          const n = f + k;
          const alto100 = p ? 22 + Math.round(78 * (alto > bajo ? (p[0] - bajo) / (alto - bajo) : 0.5)) : 0;
          return el("div", {className: "pt-paso" + (p ? (p[1] ? " fuerte" : "") : " calla") + (n % 4 === 0 ? " tiempo" : ""), "data-n": n,
            title: p ? nombreMidi(p[0]) : "silencio"}, [el("i", {style: p ? `height:${alto100}%` : ""})]);
        })));
      }
      barras.replaceChildren(...filas);
      rango.textContent = notas.length ? (bajo === alto ? nombreMidi(bajo) : `de ${nombreMidi(bajo)} a ${nombreMidi(alto)}`) + ` · ${notas.length} notas de ${pasos.length} pasos`
        : d.raiz === false ? `espera su nota larga (canal ${cfg.secuencia[i].disparo || "general"} de la Circuit)` : "calla en esta vuelta";
    }
    barras.querySelectorAll(".pt-paso.ahora").forEach((x) => x.classList.remove("ahora"));
    if (d.ahora !== null) {
      const c = barras.querySelector(`.pt-paso[data-n="${d.ahora}"]`);
      if (c) c.classList.add("ahora");
      info.textContent = `paso ${d.ahora + 1} / ${pasos.length}`;
    }
  };
  clearInterval(patronTimer);
  const pedir = async () => {
    if (!document.body.contains(caja) || vista !== "motores" || document.hidden) {
      if (!document.body.contains(caja)) clearInterval(patronTimer);
      return;
    }
    try { const r = await fetch(`/api/patron?sec=${i}`); if (r.ok) pintar(await r.json()); } catch (e) {}
  };
  patronTimer = setInterval(pedir, 250);
  setTimeout(pedir, 0);
  return caja;
}

// --- Variante A/B: comparar la guardada con la que estás probando ---
function varianteAB(obj, clave, buscador = null) {
  const leer = () => { try { return JSON.parse(leerLocal("ab:" + clave, "null")); } catch (e) { return null; } };
  let v = leer();
  // Si la seed cambió por fuera (otra parte, un clip, deshacer), la que suena pasa a ser la A.
  if (!v || (obj.seed !== v.a && obj.seed !== v.b)) v = {a: obj.seed, b: null, hist: (v && v.hist) || [], fav: (v && v.fav) || [], aj: (v && v.aj) || {}};
  v.aj = v.aj || {};   // «Otra, buscando…»: los ajustes que trajo cada seed (velocidad, densidad…)
  v.res = v.res || {};  // …y lo que midió Yantra («Intro · 2.5 notas por compás · ¼»)
  const escribir = () => {
    v.hist = v.hist.filter((x, k, h) => x && x !== v.a && x !== v.b && h.indexOf(x) === k).slice(-8);
    const vivas = new Set([v.a, v.b, ...v.hist, ...v.fav]);
    for (const s of Object.keys(v.aj)) if (!vivas.has(s)) delete v.aj[s];
    for (const s of Object.keys(v.res)) if (!vivas.has(s)) delete v.res[s];
    escribirLocal("ab:" + clave, JSON.stringify(v)); };
  const oir = (seed) => {
    const aj = v.aj[seed];
    if (aj) Object.assign(obj, aj);
    obj.seed = seed; escribir(); guardar(); repintar();
    if (aj && typeof renderMotores === "function") setTimeout(renderMotores);
  };
  let buscando = false;
  const otraSeed = async () => {
    const perfil = buscador && buscador.perfil();
    if (!perfil) { if (v.b) v.hist.push(v.b); v.b = seedNueva(); oir(v.b); return; }
    if (buscando) return;
    buscando = true; repintar();
    try {
      const r = await api("/api/buscar_seed", {sec: obj, perfil, evitar: [v.a, v.b, ...v.hist].filter(Boolean)});
      // La A guarda cómo estaba, para volver a ella con sus ajustes.
      if (!v.aj[v.a]) v.aj[v.a] = Object.fromEntries(Object.keys(r.cambios).filter((k) => k !== "seed").map((k) => [k, obj[k]]));
      v.aj[r.seed] = r.cambios;
      v.res[r.seed] = `${r.perfil} · ${r.resumen}${r.cumple ? "" : " · la más cercana"}`;
      if (v.b) v.hist.push(v.b);
      v.b = r.seed;
      aviso(`${r.perfil}: ${r.resumen}${r.cumple ? "" : " (la más cercana que encontré)"}`);
      buscando = false; oir(v.b);
    } catch (e) { buscando = false; aviso(e.message || "No se pudo buscar", true); repintar(); }
  };
  const caja = el("div", {className: "ab"});
  caja.dataset.ancla = "ab:" + clave;   // al tocar Otra / A / B, esta fila queda en su lugar
  const repintar = () => {
    const oye = obj.seed === v.a ? "a" : "b";
    const boton = (letra, texto, seed) => el("button", {type: "button", className: "ab-op" + (oye === letra ? " oye" : ""), "aria-pressed": oye === letra ? "true" : "false",
      disabled: !seed, onclick: () => seed && oir(seed)}, [
      el("b", {textContent: `${letra.toUpperCase()} · ${texto}`}), el("span", {className: "ab-seed", textContent: seed ? (v.fav.includes(seed) ? "★ " : "") + seed : "—"})]);
    const perfil = buscador && buscador.perfil();
    const otra = el("button", {type: "button", className: "prim", disabled: buscando,
      textContent: buscando ? "Buscando…" : perfil ? `Otra · ${buscador.nombre()}` : "Otra", onclick: otraSeed});
    const acciones = [];
    if (v.b) {
      acciones.push(el("button", {type: "button", textContent: oye === "b" ? "Quedarme con B" : "Quedarme con A", onclick: () => {
        if (oye === "b") { v.hist.push(v.a); v.a = v.b; } else v.hist.push(v.b);
        v.b = null; oir(v.a); aviso(`Variante ${v.a} guardada`); }}));
    }
    const actual = obj.seed;
    acciones.push(el("button", {type: "button", textContent: v.fav.includes(actual) ? "★ Favorita" : "☆ Marcar favorita", className: v.fav.includes(actual) ? "activo" : "",
      onclick: () => { v.fav = v.fav.includes(actual) ? v.fav.filter((x) => x !== actual) : v.fav.concat([actual]).slice(-12); escribir(); repintar(); }}));
    const sonaron = [...v.fav.filter((x) => x !== v.a && x !== v.b), ...v.hist.slice().reverse().filter((x) => !v.fav.includes(x))].slice(0, 8);
    caja.replaceChildren(
      el("div", {className: "ab-fila"}, [boton("a", "la guardada", v.a), boton("b", "probando", v.b), otra]),
      v.res[obj.seed] ? el("span", {className: "mut", textContent: `Suena: ${v.res[obj.seed]}`}) : el("span", {hidden: true}),
      el("div", {className: "molde-presets"}, acciones),
      sonaron.length ? el("div", {className: "chips ab-hist"}, [el("span", {className: "mut", textContent: "Sonaron:"}),
        ...sonaron.map((x) => el("button", {type: "button", textContent: (v.fav.includes(x) ? "★ " : "") + x, "aria-label": `Probar ${x}`,
          onclick: () => { if (v.b && v.b !== x) v.hist.push(v.b); v.b = x; oir(x); }}))]) : el("span", {hidden: true}),
    );
  };
  escribir(); repintar();
  return caja;
}

// --- Copiar un motor a otras partes (desde el editor) ---
function copiarMotorA(clave, nombre) {
  const desde = editandoVista() ? parteVista : -1;
  const partes = cfg.parte.map((p, j) => [p, j]).filter(([, j]) => j !== desde);
  const marcas = partes.map(([p, j]) => el("input", {type: "checkbox", "aria-label": p.nombre, "data-j": j}));
  let d;
  d = hoja(`Copiar ${nombre}`, desde >= 0 ? `Desde ${cfg.parte[desde].nombre}. En las partes que elijas, solo cambia este motor.` : "Lo que suena ahora. En las partes que elijas, solo cambia este motor.", [
    el("div", {style: "display:flex;flex-direction:column;gap:2px;max-height:50vh;overflow:auto;margin-bottom:12px"}, partes.map(([p, j], n) =>
      el("label", {className: "fila", style: "min-height:44px;justify-content:flex-start;gap:12px"}, [marcas[n],
        el("span", {}, [p.nombre, el("br"), el("span", {className: "mut", style: "font-size:12px", textContent: `${p.compases} compases`})])]))),
    el("div", {className: "acciones"}, [
      el("button", {type: "button", textContent: "Cancelar", onclick: () => d.close()}),
      el("button", {type: "button", className: "prim", textContent: "Copiar", onclick: async () => {
        const hacia = marcas.filter((x) => x.checked).map((x) => parseInt(x.dataset.j));
        if (!hacia.length) { d.close(); return; }
        let r = null;
        try { r = await api("/api/parte/copiar", {desde, hacia, motores: [clave]}); } catch (e) { aviso(e.message, true); }
        d.close();
        if (r) { aviso(`Copiado a ${hacia.length} parte${hacia.length > 1 ? "s" : ""}: ${nombre}`); await recargar(); }
      }}),
    ]),
  ]);
}

const FRASEADOS = ["clasico", "psytrance"];  // estilos cuyo patrón dura una frase de 2 o 4 compases
const FIGURAS_PSY = [["auto","Auto (seed)"],["riff","Riff"],["rafaga","Ráfaga"],["octavas","Octavas"],["arpegio","Arpegio"],["pulsos","Pulsos"],
  ["espacio","Espacio ✦"],["mantra","Mantra ✦"],["tresillo","Tresillo ✦"],["descenso","Descenso ✦"],["puntillo","Puntillo"],["melodia","Melodía"],["piano","Piano"]];
const FIGURA_PSY_TEXTO = {
  auto: "La seed elige la figura: cambia la seed para pasar por las cinco.",
  riff: "El riff del psytrance: deja huecos donde cae el bombo, raíz en dos octavas y el color (♭7, ♭3, ♭2) al cierre de cada medio compás. Notas cortas, alguna larga de acento.",
  rafaga: "Un bloque de notas iguales a mitad de compás que cambia de altura en cada compás (4.ª, raíz, ♭7…): una progresión hecha con el riff.",
  octavas: "Rolling de octavas (semicorcheas, o corcheas con más huecos); el paso 15 cambia de color en cada compás.",
  arpegio: "Célula de 8 pasos con silencios, raíz alta y color de acorde (♭3, 5.ª, ♭7) en sus notas interiores.",
  pulsos: "Negras de raíz en octavas que se sostienen; el último tiempo cambia de nota en cada compás. Para bajo, stabs o un lead que respira.",
  espacio: "✦ Místico. Solo raíz, octava (notas de un tiempo y medio) y una nota corta en el contratiempo: lo místico es el aire. Más huecos, más silencio.",
  mantra: "✦ Místico. Drone de raíz de tres tiempos y, al final de la frase, un canto lento en negras con anacrusa de ♭7. Con la raga Hijaz canta 1 ♭2 3 ♭2.",
  tresillo: "✦ Místico. Tresillos de corchea (raíz, ♭2, 4.ª) y tresillos de negra sobre el 4/4: el galope oriental.",
  puntillo: "Notas cada 3 semicorcheas (3-3-2, 3-3-3-3-2-2): el acento cruza el compás sin salir de la rejilla. Raíz con alguna octava y color al final del compás. Huecos elige de la máscara más llena a la más vacía.",
  melodia: "Una línea por grados que sube en el compás A, baja desde el ♭6 en el B y resuelve en la raíz al cerrar la frase. Con armonía guiada y pads cae en el acorde; con menor armónica suena a drop de psytrance.",
  descenso: "✦ Místico. La raíz en cada tiempo y entre medio una línea que baja por la escala (♭7 ♭6 5 4), acento en el tres.",
  piano: "Golpes de 2 a 5 notas del acorde que suena, una tras otra, con espacio entre medio y compases que descansan. Para un piano o un pluck: melancolía y psy le dan el carácter."};
// Figura «piano» (generador.piano_psy): los mismos controles del prototipo.
const FORMAS_PIANO = [["seed","Seed"],["arp_sube","Arpegio ↑"],["arp_baja","Arpegio ↓"],["abierto","Abierto"],["grados_baja","Grados ↓"],
  ["grados_sube","Grados ↑"],["bordado","Bordado"],["repetida","Repetida"],["salto","Salto y bajada"]];
const RITMOS_PIANO = [["seed","Seed"],["parejo","Parejo"],["ultima","Última larga"],["primera","Primera larga"],["corta_larga","Corta-larga"],
  ["medio","Larga al medio"],["anacrusa","Anacrusa"]];

function recursosMelancolia(m) {
  const r = [];
  if (m >= 0.15) r.push("última larga y suave");
  if (m >= 0.35) r.push("séptima");
  if (m >= 0.55) r.push("final en la tercera");
  if (m >= 0.75) r.push("suspiro");
  return r.length ? r.join(" · ") : "neutro";
}

function recursosPsy(p, ajuste) {
  const r = [];
  if (p >= 0.15) r.push("staccato");
  if (p >= 0.35) r.push(ajuste === "tiempo" ? "eco cada tiempo" : ajuste === "corchea" ? "eco cada corchea" : "eco con puntillo (3/16)");
  if (p >= 0.55) r.push("♭2 frigia");
  if (p >= 0.75) r.push(ajuste === "tiempo" ? "síncopa: corre un tiempo" : ajuste === "corchea" ? "síncopa: al contratiempo" : "síncopa: 3/16");
  return r.length ? r.join(" · ") : "sin rasgos psy";
}

function panelPiano(s) {
  const seg = (clave, opciones, cols, num) => segmentado(opciones, String(s[clave]), (v) => { s[clave] = num ? parseInt(v) : v; guardar(); renderMotores(); }, cols);
  const desp = (v) => v === 0 ? "centrado" : `${v > 0 ? "+" : ""}${v} semicorch.`;
  return [
    campo("Suena en", seg("piano_suena", [["todos","Todos"],["medio","Uno por medio"],["uno4","1 de cada 4"],["dos2","2 y descansa 2"],["tres1","3 y descansa 1"]], 3)),
    campo("Empieza en", seg("piano_inicio", [["0","Compás 1"],["1","Compás 2"],["2","Compás 3"],["3","Compás 4"]], 4, true)),
    deslizador(s, "piano_melancolia", "Melancolía", 0, 1, 0.05, (v) => porcentaje(v), () => renderMotores()),
    ayuda(recursosMelancolia(s.piano_melancolia)),
    deslizador(s, "piano_psy", "Psy", 0, 1, 0.05, (v) => porcentaje(v), () => renderMotores()),
    ayuda(recursosPsy(s.piano_psy, s.piano_ajuste)),
    campo("Ajuste a la grilla", seg("piano_ajuste", [["tiempo","Tiempo"],["corchea","Corchea"],["libre","Libre"]], 3)),
    ayuda("Tiempo: el golpe parte sobre el bombo. Corchea: también en el contratiempo. Libre: centrado exacto. La síncopa y el eco del psy siguen este ajuste."),
    campo("Forma", seg("piano_forma", FORMAS_PIANO, 3)),
    campo("Ritmo", seg("piano_ritmo", RITMOS_PIANO, 3)),
    ayuda("«Seed» deja que la seed elija; la seed también decide desde qué nota del acorde parte."),
    campo("Notas por golpe", seg("piano_notas", [["2","2"],["3","3"],["4","4"],["5","5"]], 4, true)),
    campo("Golpes por compás", seg("piano_golpes", [["1","1"],["2","2"],["3","3"],["4","4"]], 4, true)),
    campo("Separación", seg("piano_separacion", [["1","Pegadas"],["2","1 de aire"],["3","2 de aire"],["4","3 de aire"]], 4, true)),
    deslizador(s, "piano_desplazar", "Dónde cae", -8, 7, 1, desp),
    campo("Rango", seg("piano_rango", [["compacto","Compacto"],["normal","Normal"],["abierto","Abierto"]], 3)),
    ayuda("Compacto: cada golpe cabe en una octava. El registro lo da la Octava de la secuencia y la mutación (en Notas) cambia una nota en todos los golpes."),
  ];
}

function panelPsy(s) {
  const fig = s.figura && FIGURAS_PSY.some((f) => f[0] === s.figura) ? s.figura : "auto";
  if (fig === "piano") return [el("div", {className: "card principales"}, [
    campo("Figura", segmentado(FIGURAS_PSY, fig, (v) => { s.figura = v; renderMotores(); guardar(); }, 3)),
    ayuda(FIGURA_PSY_TEXTO[fig]),
    ...panelPiano(s),
  ])];
  return [el("div", {className: "card principales"}, [
    deSeed(s, "figura", campo("Figura", segmentado(FIGURAS_PSY, fig, (v) => { s.figura = v; renderMotores(); guardar(); }, 3))),
    ayuda(FIGURA_PSY_TEXTO[fig]),
    deslizador(s, "huecos", "Huecos", 0, 1, 0.05, (v) => v < 0.3 ? `${porcentaje(v)} · riff lleno` : v < 0.7 ? `${porcentaje(v)} · clásico` : `${porcentaje(v)} · mucho aire`),
    ayuda("De la máscara de riff más llena a la más vacía (sacadas de un pack de psytrance). En octavas pasa a corcheas y en pulsos acorta las notas."),
    deSeed(s, "frase", campo("Frase", segmentado([["2","2 compases (A B)"],["4","4 compases (A B A C)"]], String(s.frase || 2), (v) => { s.frase = parseInt(v); guardar(); }, 2))),
    deslizador(s, "remate", "Respuesta (cuánto cambia el compás B)", 0, 1, 0.05, (v) => v === 0 ? "loop exacto" : porcentaje(v)),
    deslizador(s, "variar", "Respuestas distintas", 0, 1, 0.05, (v) => { const n = 1 + Math.round(v * 3); return n === 1 ? "siempre la misma" : `${n} respuestas que se turnan`; }),
  ])];
}

// Goa clásico: figura, frase y respuesta (solo con ese estilo).
// Carácter de la melodía (generador.CARACTERES): solo en los estilos que caminan por grados.
const ESTILOS_CARACTER = ["rolling", "galope", "psy_chill", "euclidiano"];
const CARACTERES = [["", "De siempre"], ["goa", "Goa"], ["fullon", "Full-On"], ["dark", "Dark"], ["progresivo", "Progresivo"]];
const CARACTER_TEXTO = {
  "": "La melodía como siempre la armó la seed.",
  goa: "Frigio: más ♭2 que vuelve a la raíz y apoyo en el acorde.",
  fullon: "Ganchos: repite notas y salta a la 5.ª y la octava.",
  dark: "Oscuro: mucho ♭2 y séptima abajo, poco apoyo en el acorde.",
  progresivo: "Minimal: casi por grado y muy repetitivo, sin saltos grandes.",
};
// Déjà vu (goa/dejavu.py): el mismo bloque en secuencias, bajo, pads y Tocado.
// o = la sección; ciclo = qué es un ciclo en ese motor; completo = muestra cuánto cambia y qué se traba.
function dejavuTexto(v) {
  if (v === 0) return "siempre nuevo";
  if (v < 0.5) return `${porcentaje(v)} · repite cada vez más`;
  if (v === 0.5) return "50 % · loop fijo";
  return `${porcentaje(v)} · loop con saltos`;
}
function bloqueDejaVu(o, ciclo, plural, completo) {
  return [
    el("span", {className: "familia-nombre", textContent: "Déjà vu"}),
    casilla(o, "dejavu", "Déjà vu", `Recuerda cada ${ciclo} que sonó: repite lo que ya sonó o trae material nuevo, con una sola perilla`, () => renderMotores()),
    ...(o.dejavu ? [
      deslizador(o, "dejavu_valor", "Repetir o nuevo", 0, 1, 0.05, dejavuTexto),
      ayuda("0 %: cada vez nuevo. Hasta 50 %: repite cada vez más lo que sonó. 50 %: loop fijo. Sobre 50 %: el mismo loop, saltando en otro orden."),
      deslizador(o, "dejavu_largo", "Largo del loop", 1, 16, 1, (v) => `${v} ${v > 1 ? plural : ciclo}`),
      ...(completo ? [
        deslizador(o, "dejavu_cambio", "Cuánto cambia lo nuevo", 0, 1, 0.05, (v) => v === 0 ? "nada (siempre el de siempre)" : porcentaje(v)),
        campo("Qué cambia en lo nuevo", segmentado([["ambos", "Notas y ritmo"], ["notas", "Solo notas"], ["ritmo", "Solo ritmo"]], o.dejavu_que || "ambos", (v) => { o.dejavu_que = v; guardar(); }, 3)),
        ayuda("Lo que no cambia queda trabado: con «Solo notas» el ritmo es siempre el mismo y la melodía va y vuelve."),
      ] : []),
    ] : []),
  ];
}
// Carácter e inercia de la melodía: los mismos controles en la secuencia y en el Tocado.
function controlesCaracter(o) {
  if (!ESTILOS_CARACTER.includes(o.estilo)) return [];
  return [
    deSeed(o, "caracter", campo("Carácter de la melodía", segmentado(CARACTERES, o.caracter || "", (v) => { o.caracter = v; renderMotores(); guardar(); }, 3))),
    ayuda(CARACTER_TEXTO[o.caracter || ""]),
    deslizador(o, "inercia", "Inercia melódica", 0, 1, 0.05, (v) => v === 0 ? "apagada" : porcentaje(v)),
    ayuda("Como canta la gente: después de un salto grande la melodía vuelve para el otro lado y por paso; después de un paso chico sigue para el mismo lado."),
  ];
}
function casillaVecina(o) {
  return o.semitono > 0 ? casilla(o, "semitono_vecina", "Solo como nota vecina",
    "La ♭2 entra solo si la nota siguiente es la raíz, dura una semicorchea y no liga: la línea no se queda pegada en la ♭2") : null;
}
const FIGURAS = [["auto","Auto (seed)"],["pedal","Pedal"],["ciclo","Ciclo"],["acordes","Acordes"]];
const FIGURA_TEXTO = {
  auto: "La seed elige la figura: cambia la seed para pasar por las tres.",
  pedal: "Rodante: las 16 semicorcheas con la raíz en dos octavas y adornos que vuelven (♭2, ♭7, 4.ª, 5.ª).",
  ciclo: "Un motivo de 3, 5, 6 o 7 notas que corre sobre el compás: el acento se va corriendo y vuelve a calzar al empezar la frase.",
  acordes: "Arpegio por tiempo (raíz, octava, tercera o segunda arriba) que sigue el acorde que suena. Con pads o armonía guiada cambia con la progresión."};
const RAGAS = [["","Sin raga"],["bhairav","Bhairav"],["bhairavi","Bhairavi"],["todi","Todi"],["marwa","Marwa"],["hijaz","Hijaz (israelí)"]];
const RAGA_TEXTO = {
  "": "Sin raga: la secuencia usa la escala de Música (o su escala de color).",
  bhairav: "1 ♭2 3 4 5 ♭6 7 · la doble armónica de Bhairav: re y dha tiemblan, el re llega con gracia del ga y cierra con G m r S. La más «Goa».",
  bhairavi: "1 ♭2 ♭3 4 5 ♭6 ♭7 · todo komal (frigio): devocional, oscura. Cierra con m g r S.",
  todi: "1 ♭2 ♭3 ♯4 5 ♭6 7 · seria, mucho pathos: el re toma su gracia del ga y tiembla. Cierra con g r g r S.",
  marwa: "1 ♭2 3 ♯4 5 6 7 · crepuscular e inquieta: el re pesa más que la tónica. Cierra con G M G r S.",
  hijaz: "1 ♭2 3 4 5 ♭6 ♭7 · freygish / Ahava Rabbah del Goa israelí: segunda aumentada, trino en el ♭2 y la caída ♭6 5 4 3 ♭2 1."};

function panelClasico(s) {
  const fig = s.figura && FIGURAS.some((f) => f[0] === s.figura) ? s.figura : "auto";
  const conCiclo = fig === "ciclo" || fig === "auto";
  return [el("div", {className: "card principales"}, [
    deSeed(s, "figura", campo("Figura", segmentado(FIGURAS, fig, (v) => { s.figura = v; renderMotores(); guardar(); }, 2))),
    ayuda(FIGURA_TEXTO[fig]),
    deSeed(s, "frase", campo("Frase", segmentado([["2","2 compases (A B)"],["4","4 compases (A B A C)"]], String(s.frase || 2), (v) => { s.frase = parseInt(v); guardar(); }, 2))),
    deslizador(s, "remate", "Respuesta (cuánto cambia la segunda mitad)", 0, 1, 0.05, (v) => v === 0 ? "loop exacto" : v < 0.4 ? "sutil" : v < 0.75 ? porcentaje(v) : `${porcentaje(v)} · con corrida`),
    deslizador(s, "variar", "Respuestas distintas", 0, 1, 0.05, (v) => { const n = 1 + Math.round(v * 3); return n === 1 ? "siempre la misma" : `${n} respuestas que se turnan`; }),
    ayuda("Cada vez que vuelve la frase toca otra respuesta (el compás A queda igual) y después de unas vueltas regresa a la primera."),
    ...(conCiclo ? [
      campo("Largo del ciclo", segmentado([["0","Seed"],["3","3"],["5","5"],["6","6"],["7","7"]], String(s.ciclo || 0), (v) => { s.ciclo = parseInt(v); guardar(); }, 5)),
      deSeed(s, "registro", campo("Octavas del ciclo", segmentado([["1","1"],["2","2"],["3","3"]], String(s.registro || 2), (v) => { s.registro = parseInt(v); guardar(); }, 3))),
    ] : []),
    ayuda("«Vuelve a la nota larga» (en Notas) regula cuánta raíz lleva el pedal. La mutación cambia una nota y todas sus repeticiones, sin tocar la raíz."),
  ])];
}

function nombreMidi(n) {
  return ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"][n % 12] + (Math.floor(n / 12) - 1);
}

function h3(texto) { return el("h3", {textContent: texto}); }

// «+»: una secuencia nueva y pura (de fábrica, sin armonía guiada, en las 16 semicorcheas),
// en la misma salida y canal que la última. «Duplicar» (en la cabecera) copia una tal cual.
async function agregarSecuencia(copiar) {
  const usadas = new Set(cfg.secuencia.map((s) => s.nombre));
  let letra = "A";
  for (let k = 0; k < 26; k++) { letra = String.fromCharCode(65 + k); if (!usadas.has(letra)) break; }
  let base;
  if (copiar) {
    base = JSON.parse(JSON.stringify(copiar));
  } else {
    try {
      base = await (await fetch("/api/secuencia/nueva")).json();
    } catch (e) { aviso("No pude pedir una secuencia nueva al motor", true); return; }
  }
  cfg.secuencia.push(Object.assign(base, {nombre: letra, seed: copiar ? copiar.seed : seedNueva(), activa: true}));
  motorSel = "sec" + (cfg.secuencia.length - 1); escribirLocal("motor", motorSel);
  render(); guardar();
  if (copiar) aviso(`Secuencia ${letra}: copia de la ${copiar.nombre}`);
}

const ICONO_DUPLICAR = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/></svg>';
function botonDuplicar(s) {
  if (cfg.secuencia.length >= 8) return null;
  const b = el("button", {type: "button", className: "icono-mini", title: "Duplicar esta secuencia",
    "aria-label": `Duplicar la secuencia ${s.nombre}`, onclick: () => agregarSecuencia(s)});
  b.innerHTML = ICONO_DUPLICAR;
  return b;
}

// --- Diálogo ---

function golpesTexto(d, v, papel) {
  // Cuántos golpes caben de verdad: en el entrelazado, la respuesta vive en los huecos.
  const lugares = d.rejilla === "corcheas" ? 8 : 16;
  const pedido = Math.min(v.golpes, lugares);
  if (papel !== "respuesta" || d.forma !== "entrelazado" || d.modo === "en_vivo") return `${pedido} de ${lugares}`;
  const l = cfg.llamada.golpes;
  const ocup = new Set([...Array(lugares).keys()].filter((i) => (i * Math.min(l, lugares)) % lugares < Math.min(l, lugares)));
  const libres = [...Array(lugares).keys()].filter((i) => !ocup.has(i) &&
    ![...ocup].some((j) => { const dd = ((i - j) % lugares + lugares) % lugares; return dd >= 1 && dd <= d.espacio; })).length;
  return libres >= pedido ? `${pedido} de ${lugares}` : `${pedido} pedidos · caben ${libres}`;
}

// --- Molde: filtro de notas. La seed arma las notas y el filtro decide cuáles pasan ---

const CERRADO = "----------------";
const MOLDES = [["xxxxxxxxxxxxxxxx", "Abrir todo"], ["x---x---x---x---", "Tiempos"], ["--x---x---x---x-", "Contras"],
  ["-xxx-xxx-xxx-xxx", "Sin bombo"], ["xxxxxxxx--------", "Inicio"], ["--------xxxxxxxx", "Final"], [CERRADO, "Cerrar todo"]];

const RECORRIDOS = [["adelante","Adelante"],["atras","Atrás"],["pendulo","Péndulo"],["azar","Al azar"],
  ["pendulo_ext","Péndulo con extremos"],["caminata","Caminata"],["azar_paso","Cada paso al azar"]];
// Cómo corre cada secuencia: velocidad (semicorcheas por paso) y sentido (como el step sequencer).
const VELOCIDADES_SEC = [["1","Normal"],["2","½"],["4","¼"],["8","⅛"]];
const SENTIDOS_SEC = [["adelante","▶ Adelante"],["atras","◀ Atrás"],["pendulo","⇄ Ping-pong"],["pendulo_ext","⇄ Ping-pong con extremos"],
  ["azar_paso","Random"],["caminata","Borracho"],["azar","Barajado"]];
const SENTIDOS_AYUDA = {
  adelante: "Del primer paso al último, como siempre.",
  atras: "Del último paso al primero.",
  pendulo: "Va y vuelve sin repetir los extremos.",
  pendulo_ext: "Va y vuelve repitiendo el primer y el último paso.",
  azar_paso: "Cada paso salta a otro paso cualquiera (nunca repite el de recién).",
  caminata: "Casi siempre avanza uno, a veces retrocede o se queda: un borracho caminando por el patrón.",
  azar: "Cada vuelta toca todos los pasos una vez, en otro orden.",
};
// La armonía de una parte: la del tema o la propia de su escena (texto corto).
function armoniaDeParte(p) {
  try {
    if (p.escena < 0 || !cfg.escena[p.escena]) return "sigue lo que suena";
    const esc = cfg.escena[p.escena];
    const m = esc.armonia_propia === false ? cfg.armonia_tema : (JSON.parse(esc.datos || "{}").musica || cfg.armonia_tema);
    return textoArmonia(m) || "—";
  } catch (e) { return "—"; }
}

// La sección del desarrollo que le queda a una parte del tema: por su nombre y, si no dice, por su energía.
function adivinarPerfil(p) {
  const n = (p.nombre || "").toLowerCase();
  if (/intro|inicio|amanecer|outro|cierre|salida/.test(n)) return "intro";
  if (/break|descanso|respiro|calma|rise|subida/.test(n)) return "break";
  if (/cl[ií]max|pico|cima/.test(n)) return "climax";
  if (/drop/.test(n)) return "drop";
  if (/groove|drive|build|tensi/.test(n)) return "groove";
  const e = ((p.energia ?? 0.5) + (p.energia_fin ?? p.energia ?? 0.5)) / 2;
  return e < 0.3 ? "intro" : e < 0.6 ? "groove" : e < 0.85 ? "drop" : "climax";
}

// Cómo viene el parche: corte y resonancia del filtro que se mandan al cargarlo (y al cambiarlos).
function parcheFiltro(s) {
  // Por defecto, «Como viene el parche»: Yantra no manda nada y queda lo que trae el parche.
  // «Ajustar»: al cargarlo (y al moverlo) manda ese valor.
  const fila = (clave, nombre) => {
    const on = (s[clave] ?? -1) >= 0;
    return el("div", {style: "display:flex;flex-direction:column;gap:6px"}, [
      campo(nombre, segmentado([["no", "Como viene el parche"], ["si", "Ajustar"]], on ? "si" : "no",
        (v) => { s[clave] = v === "si" ? (clave === "parche_corte" ? 100 : 20) : -1; guardar(); renderMotores(); }, 2)),
      on ? deslizador(s, clave, nombre, 0, 127, 1, (v) => `${v} (${Math.round(v / 1.27)} %)`) : null,
    ].filter(Boolean));
  };
  return [
    fila("parche_corte", "Corte del filtro (cutoff)"),
    fila("parche_resonancia", "Resonancia"),
    (s.parche_resonancia ?? -1) >= 0 ? numeroDe(s, "cc_resonancia", "CC de la resonancia", 0, 127) : null,
    ayuda("«Como viene el parche» (lo normal): Yantra no toca el filtro y suena como lo guardaste en el sinte. «Ajustar»: al cargar el parche, y cada vez que lo mueves, le manda ese valor (el corte por el «CC del filtro» de abajo). CC 74 (corte) y 71 (resonancia) en la Circuit Tracks; en la MicroFreak, 23 y 83."),
  ].filter(Boolean);
}

// «Otra, buscando…»: el perfil (Intro…Clímax) con que «Otra» busca seeds. Lo comparten la tarjeta
// Variante de la secuencia y la pestaña Ideas (misma clave: lo que eliges en una se ve en la otra).
function perfilBuscador(clave) {
  const perfilDe = () => leerLocal("perfil:" + clave, "");
  const nombre = () => (PERFILES_APP.find((p) => p.id === perfilDe()) || {}).nombre || "";
  const buscador = {perfil: perfilDe, nombre};
  const fila = el("div", {className: "campo"}, [
    campo("Otra, buscando…", segmentado([["", "Libre"], ...PERFILES_APP.map((p) => [p.id, p.nombre])], perfilDe(),
      (v) => { escribirLocal("perfil:" + clave, v); renderMotores(); }, 3)),
    ayuda(perfilDe() ? `${nombre()}: ${PERFILES_APP.find((p) => p.id === perfilDe()).ayuda}. Cada «Otra» prueba cientos de seeds y te trae una que cumple, distinta de las que ya sonaron; también ajusta velocidad y densidad (y en Intro y Break, el largo de las notas).`
      : "Libre: cada «Otra» es una seed cualquiera. Elige una parte del tema para que Yantra busque seeds que le queden."),
  ]);
  return {buscador, fila};
}

// Perfiles de «Otra, buscando…» (goa/perfiles.py, GET /api/perfiles).
let PERFILES_APP = null;
fetch("/api/perfiles").then((r) => r.json()).then((d) => { PERFILES_APP = d.perfiles || []; if (cfg && typeof renderMotores === "function") renderMotores(); }).catch(() => {});
const PINCELES = [["x","● Pasa"],["?","? A veces"]];

function moldeLimpio(m) {
  // Como en el motor (goa/secuencia.py): 16 pasos, x pasa, ? a veces, - bloquea; vacío = cerrado.
  return [...(m || "")].map((c) => "x?-".includes(c) ? c : "x").join("").slice(0, 16).padEnd(16, "-");
}

function moldeTexto(m, obj) {
  const partes = [];
  if (obj && obj.filtro) {
    m = moldeLimpio(m);
    const igual = MOLDES.find(([valor]) => valor === m);
    if (igual) partes.push(igual[1].toLowerCase());
    else {
      const n = (m.match(/x/g) || []).length, q = (m.match(/\?/g) || []).length;
      partes.push(n || q ? [n ? `${n} pasan` : "", q ? `${q} a veces` : ""].filter(Boolean).join(", ") : "cerrado");
    }
    if (obj.molde_muta > 0) partes.push("muta");
  } else partes.push("sin filtro");
  if (obj && obj.recorrido && obj.recorrido !== "adelante") partes.push(RECORRIDOS.find((r) => r[0] === obj.recorrido)[1].toLowerCase());
  return partes.join(" · ");
}

function moldeEditor(obj, ayudaTexto, resumen, textoOrden, cada, alMutar) {
  // Filtro de notas: prendido y vacío no suena nada; tocas los pasos que quieres oír.
  // Tocar un paso abierto lo vuelve a cerrar. Los tiempos del bombo siempre se marcan.
  let pincel = "x";
  const caja = el("div", {style: "display:flex;flex-direction:column;gap:8px"});
  const actualizar = () => { if (resumen) resumen.textContent = moldeTexto(obj.molde, obj); };
  const pintar = () => {
    caja.innerHTML = "";
    const sw = el("input", {type: "checkbox", className: "switch", checked: !!obj.filtro, "aria-label": "Filtro de notas",
      onchange: () => {
        obj.filtro = sw.checked;
        if (obj.filtro && !/[x?]/.test(obj.molde || "")) obj.molde = CERRADO;  // parte cerrado: vas abriendo pasos
        pintar(); guardar(); actualizar();
      }});
    caja.appendChild(el("label", {className: "fila", style: "min-height:44px"}, [
      el("span", {}, ["Filtro de notas", el("br"), el("span", {className: "mut",
        textContent: obj.filtro ? "Solo pasan las notas de los pasos abiertos" : "Apagado: suena todo lo que arma la seed"})]), sw]));
    if (obj.filtro) {
      const m = moldeLimpio(obj.molde);
      caja.appendChild(segmentado(PINCELES, pincel, (v) => { pincel = v; pintar(); }, 2));
      const fila = el("div", {className: "molde"});
      [...m].forEach((c, i) => {
        const estado = {x: "pasa", "?": "a veces", "-": "bloqueado"}[c];
        const b = el("button", {type: "button",
          className: (i % 4 === 0 ? "bombo " : "") + ({x: "x", "?": "talvez"}[c] || ""),
          "aria-label": `Paso ${i + 1}${i % 4 === 0 ? " (bombo)" : ""}: ${estado}`,
          textContent: c === "x" ? "●" : c === "?" ? "?" : (i % 4 === 0 ? String(i / 4 + 1) : ""),
          onclick: () => {
            obj.molde = m.slice(0, i) + (c === pincel ? "-" : pincel) + m.slice(i + 1);
            pintar(); guardar(); actualizar();
          }});
        fila.appendChild(b);
      });
      caja.appendChild(fila);
      caja.appendChild(el("div", {className: "molde-ley"}, [el("span", {className: "kick"}), "bombo"]));
      caja.appendChild(el("div", {className: "molde-presets"}, MOLDES.map(([valor, nombre]) =>
        el("button", {type: "button", textContent: nombre, onclick: () => { obj.molde = valor; pintar(); guardar(); actualizar(); }}))));
      caja.appendChild(el("div", {className: "molde-presets"}, [["goa", "🎲 Goa"], ["psy", "🎲 Psy"]].map(([estilo, nombre]) =>
        el("button", {type: "button", textContent: nombre, onclick: async () => {
          // Lo arma el motor (goa/generador.py): los pesos viven en un solo lugar.
          try { obj.molde = (await (await fetch(`/api/molde/azar?estilo=${estilo}`)).json()).molde; }
          catch (e) { aviso("Sin conexión con la Pi", true); return; }
          obj.molde_estilo = estilo; pintar(); guardar(); actualizar(); }}))));
      caja.appendChild(ayuda(ayudaTexto));
      if (m.includes("?")) {
        caja.appendChild(deslizador(obj, "molde_prob", "Probabilidad de los ?", 0, 1, 0.05, porcentaje));
        caja.appendChild(ayuda("En cada compás, cada ? deja pasar la nota con esta probabilidad."));
      }
      caja.appendChild(deslizador(obj, "molde_muta", "El filtro muta solo", 0, 1, 0.05,
        (v) => v === 0 ? "no" : `${porcentaje(v)} cada ${cada()} compases`, () => { actualizar(); if (alMutar) alMutar(); }));
      caja.appendChild(ayuda(`Cada cierto número de compases abre o cierra uno o dos pasos, al estilo ${(obj.molde_estilo || "goa") === "psy" ? "psy" : "goa"} (el del último 🎲). La fila de arriba muestra el filtro de partida.`));
    }
    if (textoOrden) caja.appendChild(campo(textoOrden, segmentado(RECORRIDOS, obj.recorrido || "adelante", (v) => { obj.recorrido = v; pintar(); guardar(); actualizar(); }, 4)));
  };
  pintar();
  return caja;
}

// --- LFO de filtro de las secuencias (dos por secuencia) ---
// Qué puede mover un LFO, por sinte (de sus tablas MIDI). «Otro CC» deja poner cualquier número.
const LFO_SINTES = [
  ["MC-101 / FM-1", [["74","Corte"],["71","Resonancia"],["73","Ataque"],["72","Release"],["20","Wavetable A (FM-1)"],["21","Wavetable B (FM-1)"]]],
  ["MicroFreak", [["23","Corte"],["83","Resonancia"],["10","Wave"],["12","Timbre"],["13","Shape"]]],
  ["Circuit Tracks", [["80","Macro 1"],["81","Macro 2"],["82","Macro 3"],["83","Macro 4"],["84","Macro 5"],["85","Macro 6"],["86","Macro 7"],["87","Macro 8"],["74","Corte"],["71","Resonancia"]]],
];
const LFO_DESTINOS = LFO_SINTES.flatMap(([, l]) => l);
const LFO_NOMBRE_CC = {74: "corte", 71: "resonancia", 73: "ataque", 72: "release", 20: "wavetable A", 21: "wavetable B",
  23: "corte (MicroFreak)", 83: "resonancia (MicroFreak) / macro 4 (Circuit)", 10: "wave (MicroFreak)", 12: "timbre (MicroFreak)", 13: "shape (MicroFreak)",
  80: "macro 1 (Circuit)", 81: "macro 2 (Circuit)", 82: "macro 3 (Circuit)", 84: "macro 5 (Circuit)", 85: "macro 6 (Circuit)", 86: "macro 7 (Circuit)", 87: "macro 8 (Circuit)"};

function lfoResumen(s) {
  const activos = [["lfo", s.lfo], ["lfo2", s.lfo2]].filter(([, a]) => a).map(([p]) => {
    const cc = s[`${p}_cc`];
    return `${LFO_NOMBRE_CC[cc] || "CC " + cc} ${(LFO_FORMAS.find((x) => x[0] === (s[`${p}_forma`] || "seno")) || LFO_FORMAS[0])[1].toLowerCase()}`;
  });
  return activos.length ? activos.join(" + ") : "apagado";
}

function editorLfo(s, p, titulo) {
  const k = (x) => `${p}${x}`;
  const cc = s[k("_cc")];
  const otro = p === "lfo" ? "lfo2" : "lfo";
  const choca = s[p] && s[otro] && s[`${otro}_cc`] === cc;
  return [
    el("label", {className: "fila", style: "min-height:44px"}, [
      el("span", {}, [titulo, el("br"), el("span", {className: "mut", textContent: s[p] ? `Mueve ${LFO_NOMBRE_CC[cc] || "el CC " + cc}` : "Apagado"})]),
      el("input", {type: "checkbox", className: "switch", checked: !!s[p], "aria-label": titulo,
        onchange: (e) => { s[p] = e.target.checked; guardar(); renderMotores(); }})]),
    ...(s[p] ? [
      ...LFO_SINTES.map(([sinte, lista]) => campo(`Qué mueve · ${sinte}`, segmentado(lista, String(cc), (v) => { s[k("_cc")] = parseInt(v); guardar(); renderMotores(); }, sinte === "MicroFreak" ? 3 : sinte === "Circuit Tracks" ? 4 : 2))),
      numeroDe(s, k("_cc"), "Otro CC (número)", 0, 127, renderMotores),
      [20, 21].includes(cc) ? ayuda("Posición de wavetable de la FM-1 con Shrub: el timbre va cambiando. La MC-101 no tiene este control.") : null,
      cc >= 80 && cc <= 87 ? ayuda("Perilla macro de la Circuit (CC 80-87): mueve lo que tenga asignado el patch del Synth 1 o 2. Pon la salida en la Circuit y el canal 1 (Synth 1) o 2 (Synth 2).") : null,
      choca ? ayuda("Los dos LFO mueven lo mismo y se van a pisar: elige otra cosa para uno de ellos.") : null,
      campo("Forma", segmentado(LFO_FORMAS, s[k("_forma")] || "seno", (v) => { s[k("_forma")] = v; guardar(); renderMotores(); }, 3)),
      campo("Una vuelta dura", segmentado(LFO_CICLOS, String(s[k("_compases")]), (v) => { s[k("_compases")] = parseFloat(v); guardar(); renderMotores(); }, 4)),
      numeroDecimal(s, k("_compases"), "Otra duración (compases, de 0,25 a 32)", 0.25, 32, 0.25, renderMotores),
      deslizador(s, k("_min"), "Abajo", 0, 127, 1, (x) => String(x)),
      deslizador(s, k("_max"), "Arriba", 0, 127, 1, (x) => String(x)),
    ] : []),
  ];
}

function moldePlegable(obj, texto, textoOrden, cada) {
  const resumen = el("span", {className: "der", textContent: moldeTexto(obj.molde, obj)});
  return el("details", {className: "voz"}, [
    el("summary", {}, [el("span", {textContent: "Filtro y orden (opcional)"}), resumen]),
    el("div", {className: "cuerpo"}, [moldeEditor(obj, texto, resumen, textoOrden, cada)]),
  ]);
}

function filaFrase(v, titulo, alCambiar) {
  // Otra · Volver · Fijar: elegir la frase de una voz sin tocar la seed.
  const cambiar = (f) => { f(); alCambiar(); guardar(); };
  return el("div", {style: "display:flex;flex-direction:column;gap:4px"}, [
    el("span", {className: "mut", textContent: `${titulo} · frase ${(v.variante || 0) + 1}${v.fija ? " · fijada" : ""}`}),
    el("div", {className: "molde-presets"}, [
      el("button", {type: "button", textContent: "Otra frase", onclick: () => cambiar(() => { v.variante = (v.variante || 0) + 1; v.fija = false; })}),
      el("button", {type: "button", textContent: "Volver", disabled: !v.variante, onclick: () => cambiar(() => { v.variante = Math.max(0, (v.variante || 0) - 1); })}),
      el("button", {type: "button", textContent: v.fija ? "Fijada ✓" : "Fijar", className: v.fija ? "activo" : "", onclick: () => cambiar(() => { v.fija = !v.fija; })}),
    ]),
  ]);
}

function frasesDialogo(alCambiar) {
  const vivo = cfg.dialogo.modo === "en_vivo";
  return el("div", {style: "display:flex;flex-direction:column;gap:10px"}, [
    vivo ? null : filaFrase(cfg.llamada, "Llamada", alCambiar),
    filaFrase(cfg.respuesta, "Respuesta", alCambiar),
  ].filter(Boolean));
}

function bloqueFrases() {
  // En Tocar, solo si el diálogo suena: cambiar o fijar frases sin ir a Motores.
  if (!cfg.dialogo.activo) return null;
  return el("div", {className: "card", style: "display:flex;flex-direction:column;gap:10px"}, [
    h3("Frases del diálogo"),
    frasesDialogo(() => renderTocar()),
    ayuda("«Otra frase» cambia las notas y el ritmo de esa voz en el próximo compás; «Volver» trae la anterior; «Fijar» la congela."),
  ]);
}

function bloqueVoz(v, titulo, papel, extra = []) {
  const d = cfg.dialogo;
  const estado = el("span", {className: "pill", "data-salida": v.salida});
  const lugares = d.rejilla === "corcheas" ? 8 : 16;
  const golpes = deslizador(v, "golpes", "Golpes", 1, lugares, 1, () => golpesTexto(d, v, papel));
  golpes.querySelector("input").addEventListener("change", () => renderMotores());
  return recordar(el("details", {className: "voz"}, [
    el("summary", {}, [el("span", {textContent: `${titulo} · ${v.salida} canal ${v.canal}`}), el("span", {className: "der"}, [estado])]),
    el("div", {className: "cuerpo"}, [
      golpes,
      deslizador(v, "oscuridad", "Luminoso ↔ Oscuro", 0, 1, 0.05, colorTexto),
      moldePlegable(v, `La seed arma la frase y el filtro decide dónde cae: ● = pasa, ? = a veces, vacío = bloqueado. Una nota que cae en un paso bloqueado se corre al abierto más cercano. ${d.rejilla === "corcheas" ? "En corcheas cada lugar ocupa 2 pasos." : ""}`, "Orden de sus notas", () => cfg.dialogo.mutar_cada),
      ...extra.filter(Boolean),
      el("div", {className: "dos"}, [destinoDe(v, renderMotores), numeroDe(v, "canal", "Canal MIDI", 1, 16, renderMotores)]),
      numeroDe(v, "programa", "Parche (Program Change, 0 = no cambia)", 0, 128),
      deslizador(v, "octava", "Octava", -3, 3, 1, octavaTexto),
      numeroDe(v, "velocidad", "Fuerza (1-127)", 1, 127),
      deslizador(v, "gate", "Largo de las notas", 0.05, 1, 0.05, porcentaje),
      ayuda("Nunca pisa a la nota siguiente, de ninguna de las dos voces."),
      deslizador(v, "vel_random", "Variación de fuerza", 0, 1, 0.05, porcentaje),
      desplazamientoPropio(v),
    ]),
  ]), `voz-${papel}`, false);
}

function desplazamientoPropio(v) {
  // Cada voz usa el Pegado ↔ Desplazado general (en Armonía) o uno propio.
  const caja = el("div", {style: "display:flex;flex-direction:column;gap:12px"});
  const pintar = () => {
    caja.innerHTML = "";
    const propio = v.desplazamiento >= 0;
    const chk = el("input", {type: "checkbox", checked: propio, onchange: () => {
      v.desplazamiento = chk.checked ? cfg.musica.desplazamiento : -1; pintar(); guardar(); }});
    caja.append(el("label", {className: "fila", style: "min-height:44px"}, [el("span", {}, ["Pegado ↔ Desplazado propio", el("br"),
      el("span", {className: "mut", textContent: propio ? "Esta voz tiene su propio ajuste" : `Usa el general (${desplTexto(cfg.musica.desplazamiento)})`})]), chk]));
    if (propio) caja.append(deslizador(v, "desplazamiento", "Pegado ↔ Desplazado de esta voz", 0, 1, 0.05, desplTexto));
  };
  pintar();
  return caja;
}

function colorGeneral() {
  // Mueve la oscuridad de las dos voces juntas; cada voz tiene además su propio control.
  const vivo = cfg.dialogo.modo === "en_vivo";
  const voces = vivo ? [cfg.respuesta] : [cfg.llamada, cfg.respuesta];
  const general = {v: voces.reduce((a, x) => a + x.oscuridad, 0) / voces.length};
  const control = deslizador(general, "v", vivo ? "Luminoso ↔ Oscuro" : "Luminoso ↔ Oscuro (las dos voces)", 0, 1, 0.05, colorTexto);
  const r = control.querySelector("input");
  r.addEventListener("input", () => { for (const x of voces) x.oscuridad = general.v; });
  r.addEventListener("change", () => renderMotores());
  return control;
}

function panelDialogo() {
  const d = cfg.dialogo;
  const vivo = d.modo === "en_vivo";
  const fase = el("span", {className: "pill", id: "dialogo_fase", textContent: "En silencio"});
  const mismo = el("button", {type: "button", textContent: vivo ? "Responder en el sinte donde toco" : "Responder en el mismo sinte que llama",
    onclick: () => {
      if (vivo) { cfg.respuesta.canal = d.escucha; }
      else { cfg.respuesta.salida = cfg.llamada.salida; cfg.respuesta.canal = cfg.llamada.canal; }
      renderMotores(); guardar(); aviso("La respuesta va al mismo sinte");
    }});
  const rehacer = () => { renderMotores(); guardar(); };
  const espacio = d.forma === "entrelazado" || vivo ? deslizador(d, "espacio", "Espacio", 0, 3, 1,
    (x) => x === 0 ? "pueden ir pegadas" : `la respuesta espera ${x} ${d.rejilla === "corcheas" ? "corchea" : "semicorchea"}${x > 1 ? "s" : ""}`) : null;
  if (espacio) espacio.querySelector("input").addEventListener("change", () => renderMotores());
  const sub = vivo ? "Llamas tú · responde en tus huecos" : `${d.forma === "entrelazado" ? "Entrelazado" : "Por turnos"} · ${d.rejilla} · ${armoniaTexto(d)}`;
  return [
    cabMotor("Llamada y respuesta", sub, d, "activo", fase, botonFabricaMotor("dialogo")),
    campo("Quién llama", segmentado([["motor","El motor"],["en_vivo","Yo, en vivo"]], d.modo, (x) => { d.modo = x; rehacer(); }, 2)),
    vivo ? ayuda("El motor escucha dónde tocas en cada compás y en el siguiente responde en tus huecos.")
      : campo("Cómo conversan", segmentado([["entrelazado","Entrelazado"],["turnos","Por turnos"]], d.forma, (x) => { d.forma = x; rehacer(); }, 2)),
    vivo ? null : ayuda(FORMAS_TEXTO[d.forma]),
    bloqueVariante(d, "dialogo", "dialogo"),
    el("div", {className: "card principales"}, [
      colorGeneral(),
      deslizador(d, "densidad", "Densidad", 0, 1, 0.05, (x) => x >= 1 ? "todas las notas" : `${porcentaje(x)} de las notas (la primera de cada voz siempre)`),
      deslizador(d, "evolucion", "Mutación", 0, 1, 0.05, (x) => x === 0 ? "fija" : `${porcentaje(x)} cada ${d.mutar_cada} compases`),
      espacio,
      frasesDialogo(() => renderMotores()),
    ]),
    el("div", {className: "grupos"}, [
      grupo("g-dlg-ritmo", "Ritmo", `${d.rejilla}${d.forma === "turnos" && !vivo ? ` · turnos de ${d.compases_turno}` : ""} · espacio ${d.espacio}`, [
        campo("Rejilla", segmentado([["corcheas","Corcheas"],["semicorcheas","Semicorcheas"]], d.rejilla, (x) => {
          d.rejilla = x; const n = x === "corcheas" ? 8 : 16;
          for (const v of [cfg.llamada, cfg.respuesta]) v.golpes = Math.min(v.golpes, n);
          rehacer(); }, 2)),
        ayuda(d.rejilla === "corcheas" ? "Todo cae en el tiempo o en su contratiempo: siempre con el bombo." : "Más rápido y sincopado."),
        d.forma === "turnos" && !vivo ? campo("Compases por turno", segmentado([["1","1"],["2","2"],["4","4"]], String(d.compases_turno), (x) => { d.compases_turno = parseInt(x); guardar(); }, 3)) : null,
      ]),
      grupo("g-dlg-voces", "Voces", vivo ? `respuesta: ${cfg.respuesta.salida}` : `llamada: ${cfg.llamada.salida} · respuesta: ${cfg.respuesta.salida}`, [
        campo("La respuesta contesta", segmentado([["contraste","Con lo suyo"],["eco","Eco"],["espejo","Espejo"],["cierra","Cerrando"]], d.responde || "contraste", (x) => { d.responde = x; renderMotores(); guardar(); }, 4)),
        ayuda({contraste: "Con sus propias notas, como siempre.", eco: "Repite las notas de la llamada.", espejo: "Las notas de la llamada dadas vuelta: si la llamada sube, la respuesta baja.", cierra: "Con sus notas, pero termina en la raíz: la llamada pregunta y la respuesta cierra."}[d.responde || "contraste"]),
        vivo ? null : bloqueVoz(cfg.llamada, "Llamada", "llamada"),
        bloqueVoz(cfg.respuesta, "Respuesta", "respuesta", [mismo]),
      ]),
      grupo("g-dlg-var", "Variación", `mutar cada ${d.mutar_cada} · ${armoniaTexto(d)}`, [
        numeroDe(d, "mutar_cada", "Cada (compases, de 1 a 64)", 1, 64, () => renderMotores()),
        armoniaPropia(d, () => renderMotores()),
        guiadaDe(d) ? ayuda("Guiada: se mueve con cada acorde de los pads y cada voz cierra su motivo en el acorde (ultra oscuro queda colgado a propósito).") : null,
        guiadaDe(d) ? null : casilla(d, "seguir_pads", "Sigue a los pads", cfg.pads.activo ? "Usa su escala y se mueve con cada acorde" : "Los pads están apagados", () => renderMotores()),
      ]),
      grupo("g-dlg-midi", "Salida MIDI", vivo ? `escucha canal ${d.escucha}` : `nota larga ${d.disparo ? "canal " + d.disparo : "general"}`, [
        vivo ? numeroDe(d, "escucha", "Canal donde toco la llamada", 1, 16) : numeroDe(d, "disparo", "Canal de su nota larga en la Circuit (0 = el general)", 0, 16),
        ayuda("Los destinos de cada voz están en Voces."),
      ]),
    ]),
  ];
}

// --- FX ---

const GESTOS_FX = [["zap", "Zaps", "2 tiempos · láser que cae en picada y su eco"], ["burbujas", "Burbujas", "1 tiempo · fusas que caminan por la escala"],
  ["acido", "Ácido", "2 tiempos · un pedazo de 303 con el filtro chillando"], ["glitch", "Glitch", "2 tiempos · redobles que saltan de octava y quinta"],
  ["barrido", "Barrido", "1 compás · nota larga con el filtro abriéndose (o cerrándose)"], ["gate", "Gate", "2 tiempos · el filtro corta la nota en ritmo euclidiano"],
  ["eco", "Eco", "1 compás · ecos en corchea con puntillo, cada vez más oscuros"], ["escalera", "Escalera", "1 tiempo · fusas que suben por el acorde, el filtro abriéndose"]];
const GESTO_TEXTO = {zap: "zap", burbujas: "burbujas", acido: "ácido", glitch: "glitch", barrido: "barrido", gate: "gate", eco: "eco", escalera: "escalera", riser: "riser", caida: "caída"};
const FILTRO_MODOS = [["pluck", "Pluck", "golpes"], ["pasos", "Pasos", "16 valores"], ["sh", "S&H", "al azar"], ["wobble", "Wobble", "va y viene"], ["rampa", "Rampa", "sube y cae"], ["quieto", "Quieto", "no lo toca"]];
const DIVISIONES_FX = [["32", "1/32"], ["16", "1/16"], ["8t", "1/8 T"], ["8", "1/8"], ["4", "1/4"], ["2", "1/2"], ["1c", "1 comp."], ["2c", "2 comp."]];
function euclidesTexto(golpes, rotar) {
  let s = "";
  for (let i = 0; i < 16; i++) { s += ((i + rotar) * golpes) % 16 < golpes ? "●" : "·"; if (i % 4 === 3 && i < 15) s += " "; }
  return s;
}

function panelFx() {
  const x = cfg.fx;
  const gestos = GESTOS_FX.filter(([k]) => x[k]).map(([, n]) => n.toLowerCase());
  return [
    cabMotor("FX", `${x.salida} · canal ${x.canal} · ${gestos.join(", ") || "sin gestos"}`, x, "activo",
      el("span", {className: "pill", id: "fx_gesto", textContent: "En silencio"}), botonFabricaMotor("fx")),
    campo("Carácter de los gestos · qué gestos aparecen y cuántos", segmentado(GENEROS, x.genero, (v) => cambiarGenero(v, {parte: "fx"}), 3)),
    ayuda({goa: "Goa: zaps, ácido y glitches, todos a la mano.", psytrance: "Psytrance: zaps y glitches, algo de ácido.", psy_chill: "Psy chill: sobre todo burbujas, pocos zaps.",
      chillgressive: "Chillgressive: de todo, un poco menos seguido.", chillout: "Chillout: burbujas y algún zap, espaciados.",
      zenon: "Zenon: glitches, barridos y ecos, pocos y sin escaleras.", ambient: "Ambient: solo burbujas, muy de vez en cuando.", fullon: "Full-on: zaps, ácido y gates, con energía.",
      uk_psy: "UK psy: zaps, glitches y gates, secos."}[x.genero]),
    bloqueVariante(x, "fx", null),
    el("div", {className: "card principales"}, [
      deslizador(x, "locura", "Locura", 0, 1, 0.05, (v) => v === 0 ? "solo subidas y fondo" : v < 0.3 ? `poca (${porcentaje(v)})` : v < 0.7 ? `media (${porcentaje(v)})` : `mucha (${porcentaje(v)})`),
      ayuda("Cuántos lugares tienen gesto. La energía la sube y la baja. También decide cuánto se traban las secuencias con FX."),
      deslizador(x, "caos", "Caos", 0, 1, 0.05, (v) => v === 0 ? "se repite igual" : v < 0.4 ? `poco (${porcentaje(v)})` : `mucho (${porcentaje(v)})`),
      ayuda("Cuánto cambia en cada vuelta: algunos gestos cambian y el filtro del fondo hace locuras (el doble de rápido, saltos, se congela)."),
    ]),
    el("div", {className: "grupos"}, [
      grupo("g-fx-gestos", "Gestos", `${gestos.join(", ") || "ninguno"} · ${{frase: "al final de la frase", compas: "al final del compás", tiempo: "en cualquier tiempo"}[x.donde]} · se repiten cada ${x.repetir}`, [
        campo("Dónde caen", segmentado([["frase", "Fin de frase", "cada 4 compases"], ["compas", "Fin de compás", "cada compás"], ["tiempo", "Cualquier tiempo", "más suelto"]], x.donde, (v) => { x.donde = v; guardar(); renderMotores(); }, 3)),
        campo("Se repiten cada", segmentado([["2","2 comp."],["4","4 comp."],["8","8 comp."],["16","16 comp."]], String(x.repetir), (v) => { x.repetir = parseInt(v); guardar(); renderMotores(); }, 4)),
        ayuda("Cada gesto empieza en un tiempo, dura tiempos enteros y termina justo en el uno siguiente. El mismo gesto vuelve en el mismo lugar cada vuelta (con caos, algunos cambian)."),
        ...GESTOS_FX.map(([k, n, d]) => casilla(x, k, n, d, () => renderMotores())),
        ayuda("Las notas salen del acorde que suena (o de la escala). Solo el zap usa pitch bend; los demás saltan entre notas, así que nunca desafinan."),
      ]),
      grupo("g-fx-fondo", "Fondo: notas largas", x.fondo ? `${{raiz: "la raíz", acorde: "notas del acorde", quinta: "raíz y quinta", octavas: "octavas"}[x.fondo_notas]} · cada ${x.fondo_largo} compás${x.fondo_largo > 1 ? "es" : ""}` : "apagado", [
        el("label", {className: "fila", style: "min-height:44px"}, [
          el("span", {}, ["Notas largas de fondo", el("br"), el("span", {className: "mut", textContent: "Suenan siempre, y el filtro les da el ritmo"})]),
          el("input", {type: "checkbox", className: "switch", checked: !!x.fondo, "aria-label": "Notas largas de fondo",
            onchange: (e) => { x.fondo = e.target.checked; guardar(); renderMotores(); }})]),
        ...(x.fondo ? [
          campo("Qué notas", segmentado([["raiz", "Raíz"], ["acorde", "Del acorde", "va cambiando"], ["quinta", "Raíz + quinta"], ["octavas", "Octavas", "alterna"]], x.fondo_notas, (v) => { x.fondo_notas = v; guardar(); renderMotores(); }, 2)),
          campo("Se vuelven a atacar cada", segmentado([["1","1 comp."],["2","2 comp."],["4","4 comp."],["8","8 comp."]], String(x.fondo_largo), (v) => { x.fondo_largo = parseInt(v); guardar(); renderMotores(); }, 4)),
          deslizador(x, "fondo_octava", "Octava", -2, 2, 1, octavaTexto),
          numeroDe(x, "fondo_fuerza", "Fuerza (1-127)", 1, 127),
          ayuda("Si cambia el acorde, la nota cambia en el tiempo siguiente. En la MC-101 usa un sonido polifónico con sustain (pad, drone, bajo largo): los gestos suenan encima."),
        ] : []),
      ]),
      x.fondo ? grupo("g-fx-filtro", "Filtro en ritmo", `${FILTRO_MODOS.find((m) => m[0] === x.filtro_modo)[1]}${x.filtro_modo === "pluck" ? ` ${x.filtro_golpes}/16` : x.filtro_modo === "quieto" ? "" : " " + DIVISIONES_FX.find((d) => d[0] === x.filtro_division)[1]} · ${x.filtro_min}–${x.filtro_max}${x.resonancia ? " · resonancia" : ""}`, [
        campo("Cómo se mueve", segmentado(FILTRO_MODOS, x.filtro_modo, (v) => { x.filtro_modo = v; guardar(); renderMotores(); }, 3)),
        ...(x.filtro_modo === "pluck" ? [
          deslizador(x, "filtro_golpes", "Golpes en el compás", 1, 16, 1, (v) => `${v} de 16`, () => renderMotores()),
          deslizador(x, "filtro_rotar", "Correr el ritmo", 0, 15, 1, (v) => v === 0 ? "sin correr" : `${v} semicorchea${v > 1 ? "s" : ""}`, () => renderMotores()),
          el("div", {className: "mut", style: "font-family:monospace;font-size:16px;letter-spacing:1px", textContent: euclidesTexto(x.filtro_golpes, x.filtro_rotar)}),
          deslizador(x, "filtro_caida", "Cierre", 1, 48, 1, (v) => v <= 4 ? "seco" : v <= 12 ? `${v} pulsos` : `largo (${v} pulsos)`),
          ayuda("En cada golpe el filtro se abre de una y se va cerrando: ritmo euclidiano (los golpes repartidos lo más parejo posible)."),
        ] : x.filtro_modo === "quieto" ? [] : [
          campo("División", segmentado(DIVISIONES_FX, x.filtro_division, (v) => { x.filtro_division = v; guardar(); renderMotores(); }, 4)),
          ayuda({pasos: "Una fila de 16 valores que se repite (cambia la variante para otra; con caos va mutando).", sh: "Un valor al azar en cada división (sample & hold).",
            wobble: "Sube y baja suave en cada división.", rampa: "Sube en cada división y cae de golpe."}[x.filtro_modo]),
        ]),
        ...(x.filtro_modo === "quieto" ? [] : [
          el("div", {className: "dos"}, [numeroDe(x, "filtro_min", "Más cerrado", 0, 127), numeroDe(x, "filtro_max", "Más abierto", 0, 127)]),
          deslizador(x, "movimiento", "Movimiento", 0, 1, 0.05, (v) => v === 0 ? "quieto al medio" : porcentaje(v)),
        ]),
        casilla(x, "resonancia", "Mover la resonancia", "Va y viene en un ciclo propio, desfasado del compás", () => renderMotores()),
        ...(x.resonancia ? [
          deslizador(x, "reso_ciclo", "Ciclo de la resonancia", 1, 64, 1, (v) => `${v} semicorchea${v > 1 ? "s" : ""}${16 % v ? " (desfasada)" : ""}`),
          el("div", {className: "dos"}, [numeroDe(x, "reso_min", "Resonancia mín.", 0, 127), numeroDe(x, "reso_max", "Resonancia máx.", 0, 127)]),
          numeroDe(x, "cc_resonancia", "CC de la resonancia", 0, 127),
        ] : []),
        ayuda("Mientras un gesto mueve el filtro (ácido, barrido, gate, eco, escalera) o en el riser, el fondo lo suelta. En la MC-101, corte = CC 74 y resonancia = CC 71."),
      ]) : null,
      grupo("g-fx-subida", "Subida y drop", `${x.riser ? "riser" : "sin riser"} · ${x.caida ? "caída en el drop" : "sin caída"}`, [
        casilla(x, "riser", "Riser en las subidas", "Golpes que se van densificando (negras, corcheas, semicorcheas, fusas), el pitch subiendo hasta el drop y el filtro que baja y se va abriendo."),
        casilla(x, "caida", "Caída en el drop", "Una nota que se desploma con el pitch y el filtro en los dos compases después del drop."),
        ayuda("Las subidas se lanzan en Tocar (8, 16 o 32 compases), con «Riser» en una parte de la canción, y solas en el build y el break del piloto. Para que el riser suba una octava entera, pon el rango de pitch bend del sinte en 12."),
      ]),
      grupo("g-fx-notas", "Notas", `octava ${x.octava} · fuerza ${x.velocidad}`, [
        deslizador(x, "octava", "Octava", -2, 3, 1, octavaTexto),
        numeroDe(x, "velocidad", "Fuerza (1-127)", 1, 127),
      ]),
      grupo("g-fx-midi", "Salida MIDI", `${salidaTexto(x)} · ${x.kit_circuit ? "baterías de la Circuit" : "filtro CC " + x.cc_corte}`, [
        el("div", {className: "dos"}, [destinoDe(x, renderMotores), numeroDe(x, "canal", "Canal MIDI", 1, 16, renderMotores)]),
        x.kit_circuit ? null : ayuda("Un canal libre de la MC-101 (una pista con un sonido para efectos)."),
        casilla(x, "kit_circuit", "Baterías de la Circuit", "Cada nota va a uno de sus 4 golpes (60, 62, 64, 65) según su altura. Sin filtro ni pitch.", () => {
          if (x.kit_circuit && !/circuit/i.test(x.salida || "")) { x.salida = "Circuit"; x.canal = 10; }
          renderMotores(); }),
        x.kit_circuit ? ayuda("Va a la Circuit, canal 10 (el de sus baterías). Los golpes se suman a los del patrón: usa sonidos de glitch o de efecto en el Drum que quieras.") : null,
        x.kit_circuit ? null : el("div", {className: "dos"}, [numeroDe(x, "cc_corte", "CC del filtro", 0, 127), numeroDe(x, "filtro_reposo", "Filtro en reposo (0-127)", 0, 127)]),
        x.kit_circuit ? null : ayuda("Los gestos con filtro, el fondo, el riser y la caída lo mueven por ese CC. Sin fondo, después lo dejan en el reposo."),
        numeroDe(x, "disparo", "Canal de su nota larga en la Circuit (0 = el general)", 0, 16, renderMotores),
        x.kit_circuit ? null : programaDe(x),
      ]),
    ].filter(Boolean)),
  ];
}

function panelTexturas() {
  const x = cfg.texturas;
  const cc = {74: "corte", 71: "resonancia"}[x.cc] || `CC ${x.cc}`;
  return [
    cabMotor("Texturas", `${x.salida} · canal ${x.canal} · respira el ${cc}`, x, "activo", null, botonFabricaMotor("texturas")),
    ayuda("Notas largas que respiran (el filtro sube despacio y vuelve en cada una) mezcladas con notas cortas, en un canal propio de la MC-101. Salen del acorde que suena. Usa un sonido polifónico con release, tipo pad o pluck largo."),
    bloqueVariante(x, "texturas", null),
    el("div", {className: "card principales"}, [
      deslizador(x, "densidad", "Cantidad", 0, 1, 0.05, (v) => v === 0 ? "nada" : v < 0.3 ? `poca (${porcentaje(v)})` : v < 0.7 ? `media (${porcentaje(v)})` : `mucha (${porcentaje(v)})`),
      deslizador(x, "largas", "Largas o cortas", 0, 1, 0.05, (v) => v === 0 ? "solo cortas" : v === 1 ? "solo largas" : v < 0.4 ? `más cortas (${porcentaje(v)} largas)` : v > 0.6 ? `más largas (${porcentaje(v)})` : `mitad y mitad`),
      ayuda("La energía sube y baja la cantidad. En las subidas aparecen más largas y respiran más hondo."),
    ]),
    el("div", {className: "grupos"}, [
      grupo("g-tx-largas", "Notas largas", `${x.largo} compás${x.largo > 1 ? "es" : ""} · respira el ${cc}`, [
        campo("Duran sobre todo", segmentado([["1","1 compás"],["2","2 compases"],["4","4 compases"]], String(x.largo), (v) => { x.largo = parseInt(v); guardar(); renderMotores(); }, 3)),
        campo("Qué respira", segmentado([["74","Corte (CC 74)"],["71","Resonancia (CC 71)"]], String(x.cc), (v) => { x.cc = parseInt(v); guardar(); renderMotores(); }, 2)),
        deslizador(x, "profundidad", "Cuánto se abre", 0, 1, 0.05, (v) => v === 0 ? "nada (sin modulación)" : `${porcentaje(v)}`),
        numeroDe(x, "reposo", "Reposo entre notas (0-127)", 0, 127),
        ayuda("En cada nota larga el CC sube despacio hasta la mitad de la nota y vuelve al reposo. Si el acorde cambia y la nota ya no le pertenece, termina sola."),
      ]),
      grupo("g-tx-notas", "Notas", `${x.registro || 2} octava${(x.registro || 2) > 1 ? "s" : ""} desde la ${x.octava} · fuerza ${x.velocidad}`, [
        campo("Se reparten en", segmentado([["1","1 octava"],["2","2 octavas"],["3","3 octavas"]], String(x.registro || 2), (v) => { x.registro = parseInt(v); guardar(); renderMotores(); }, 3)),
        deslizador(x, "octava", "Octava más baja", -2, 3, 1, octavaTexto),
        numeroDe(x, "velocidad", "Fuerza (1-127)", 1, 127),
        ayuda("Graves y agudas mezcladas al azar dentro de esas octavas (las largas prefieren abajo). Octava 0 parte en C3. Las cortas siguen una figura rítmica que cambia cada 4 compases, con un motivo de 2 compases que se repite, nunca en el tiempo del bombo."),
      ]),
      grupo("g-tx-midi", "Salida MIDI", salidaTexto(x), [
        el("div", {className: "dos"}, [destinoDe(x, renderMotores), numeroDe(x, "canal", "Canal MIDI", 1, 16, renderMotores)]),
        ayuda("Un canal de la MC-101 distinto al de los FX y al del bajo."),
        numeroDe(x, "disparo", "Canal de su nota larga en la Circuit (0 = el general)", 0, 16, renderMotores),
        programaDe(x),
      ]),
    ]),
  ];
}

// --- Obertura: preludio orquestal de batalla que desemboca en el drop (goa/obertura.py) ---
const MODOS_OBERTURA = [["epico","Épico","batalla vikinga"],["chill","Chill","colchón y melodía"],["cine","Cine","sintes a lo Vangelis"],
  ["espacial","Espacial","sintes cósmicos"],["fantasia","Fantasía","dungeon synth y gótico"]];
const FORMAS_OBERTURA = [["crece","Crece","de a poco"],["golpe","Golpe","entra con todo"],["ola","Ola","falso final"],["respiro","Respiro","se vacía y remata"]];
const CAPAS_OBERTURA = {epico: ["Cuerdas graves", "Cuernos / metales", "Coro", "Percusión"],
  chill: ["Colchón de cuerdas", "Melodía", "Coro", "Percusión suave"],
  cine: ["Brass de sinte", "Lead (con bends)", "Arpegio / pulso", "Timbal, caja y gong"],
  espacial: ["Pad (string machine)", "Lead", "Secuencia / ostinato", "Ritmo y barridos"],
  fantasia: ["Órgano o cuerdas oscuras", "Melodía", "Clavecín, arpa o coro", "Timbal, campana y tambor"]};
const CARACTERES_OBERTURA = {epico: [["batalla","Batalla"],["frigia","Frigia"],["tragica","Trágica"]],
  chill: [["etereo","Etéreo"],["lamento","Lamento"],["ritual","Ritual"]],
  cine: [["neon","Neón"],["titulos","Títulos"],["cosmos","Cosmos"]],
  espacial: [["galaxia","Galaxia"],["interestelar","Interestelar"],["nebulosa","Nebulosa"]],
  fantasia: [["mazmorra","Mazmorra"],["castillo","Castillo"],["bosque","Bosque"]]};
const TEXTO_OBERTURA = {batalla: "Eólica, i – ♭VI – ♭VII – i: cuernos en quintas, la más guerrera.",
  frigia: "i – ♭II: más oscura y amenazante; el tema cae al ♭2.",
  tragica: "i – iv – ♭VI – ♭VII con tercera menor en los cuernos: lamento antes de la batalla.",
  etereo: "Dórico, i – ♭VII – IV con novena: cuerdas que flotan, coro abierto y una melodía alta.",
  lamento: "Eólico, i – iv – ♭VI – v: la melodía grave (chelo) entra sola y el coro llega al final.",
  ritual: "Frigio casi en drone, quintas abiertas, taikos suaves y tambor fantasma: tribal y lento.",
  neon: "Ciudad de noche con lluvia: brass que se abre lento con séptimas y novenas, arpegio en corcheas, un lead que entra deslizándose y cae al final de la frase, caja con mucha reverb.",
  titulos: "Pulso de octavas en semicorcheas que empuja todo, timbales y una fanfarria en octavas: para un despegue grande.",
  cosmos: "Dórico y abierto: campanas en arpegio, lead en octavas, redobles de timbal hacia cada etapa y gong.",
  galaxia: "Secuencias de sinte en semicorcheas con saltos de octava, string machine con novena, un lead que vuela (con bends) y una caja de ritmos suave: sintes cósmicos de los 70 y 80.",
  interestelar: "Órgano con novena, un ostinato de dos o tres notas que late en corcheas, tic-tac de reloj desde el primer compás y golpes graves cada 4: espacio profundo y tiempo que pasa.",
  nebulosa: "Ambient sin pulso: acordes con séptima que cambian cada 4 compases, campanas sueltas y largas, un lead lejano y solo barridos. Para flotar.",
  mazmorra: "Dungeon synth: quintas paralelas sin tercera, un drone de coro, una melodía medieval simple y una campana que dobla cada 4 compases.",
  castillo: "Fantasía oscura gótica: menor armónica con el V mayor, clavecín en semicorcheas, melodía en octavas al final, marcha de timbales y gong.",
  bosque: "Fantasía folk: dórico, arpa que sube por el acorde, una flauta con ritmos de danza y tambor de marco con pandereta."};
// Qué sonido cargar en cada pista de la escena, según el modo.
const SONIDOS_OBERTURA = {
  epico: ["chelos y contrabajos marcato", "cuernos o metales graves", "coro «aah»", "kit con taiko, tambor y golpe"],
  chill: ["cuerdas lentas o string pad", "flauta, chelo o piano", "coro «aah/ooh» o pad de voces", "taiko suave, shaker y platillo"],
  cine: ["brass polifónico de ataque lento (CS-80)", "lead de sierra con vibrato", "arpegio, pulso o campanas", "timbal, caja con reverb y gong"],
  espacial: ["string machine o pad analógico", "lead con portamento o silbido", "sinte de secuencia, órgano o campanas", "caja de ritmos suave, tic y barrido"],
  fantasia: ["órgano, cuerdas graves o pad oscuro", "flauta, cuerno o lead suave", "clavecín, arpa o coro", "timbal, campana y tambor de marco"]};
function canalCapa(x, k, i) {
  const sel = el("select", {"aria-label": `Canal de la pista ${i + 1}`,
    onchange: () => { x[k] = parseInt(sel.value); guardar(); renderMotores(); }},
    [el("option", {value: "0", textContent: "No suena"}),
     ...Array.from({length: 16}, (_, n) => el("option", {value: String(n + 1), textContent: `Canal ${n + 1}`}))]);
  sel.value = String(x[k] || 0);
  return el("label", {className: "campo", style: "display:flex;flex-direction:column;justify-content:space-between"}, [
    el("span", {}, [el("b", {textContent: `${CAPAS_OBERTURA[x.modo][i]}`}), el("br"),
      el("span", {className: "mut", textContent: SONIDOS_OBERTURA[x.modo][i]})]), sel]);
}
const CAPAS_OB = ["cuerdas", "cuernos", "coro", "percusion"];
const pct = (v) => `${Math.round(v * 100)} %`;
const textoDensidad = (v) => v < 0.34 ? `poca (${pct(v)})` : v > 0.66 ? `mucha (${pct(v)})` : `normal (${pct(v)})`;
function seedCapa(x, capa) {
  const k = `seed_${capa}`;
  const inp = el("input", {type: "text", value: x[k] || "", placeholder: `la general (${x.seed})`, "aria-label": "Seed propia",
    style: "font-family:ui-monospace,Menlo,monospace;flex:1;min-width:0",
    onchange: () => { x[k] = inp.value.trim(); guardar(); renderMotores(); }});
  const otra = el("button", {type: "button", textContent: "Otra", onclick: () => {
    x[k] = "OB-" + Math.random().toString(36).slice(2, 6).toUpperCase(); guardar(); renderMotores(); }});
  const general = el("button", {type: "button", textContent: "General", title: "Vuelve a usar la seed general", disabled: !x[k],
    onclick: () => { x[k] = ""; guardar(); renderMotores(); }});
  return campo("Seed propia (vacía = la general)", el("div", {style: "display:flex;gap:6px"}, [inp, otra, general]));
}
function grupoCapa(x, capa, i) {
  const nombre = CAPAS_OBERTURA[x.modo][i];
  const oct = x[`octava_${capa}`];
  const resumen = x[`canal_${capa}`] ? [`nivel ${pct(x[`nivel_${capa}`])}`, oct ? `octava ${oct > 0 ? "+" : ""}${oct}` : "",
    `densidad ${textoDensidad(x[`densidad_${capa}`]).split(" ")[0]}`, x[`seed_${capa}`] ? `seed ${x[`seed_${capa}`]}` : ""].filter(Boolean).join(" · ") : "no suena";
  return grupo(`g-ob-${capa}`, nombre, resumen, [
    deslizador(x, `nivel_${capa}`, "Nivel", 0, 1.5, 0.05, pct, renderMotores),
    capa === "percusion" ? null : campo("Octava", segmentado([[-2, "−2"], [-1, "−1"], [0, "0"], [1, "+1"], [2, "+2"]], oct,
      (v) => { x[`octava_${capa}`] = v; guardar(); renderMotores(); }, 5)),
    deslizador(x, `densidad_${capa}`, "Densidad", 0, 1, 0.05, textoDensidad, renderMotores),
    ayuda({cuerdas: "Poca: solo raíz y quinta (en el épico, el galope en los tiempos fuertes). Mucha: el acorde ataca en cada compás (en el épico, galope lleno).",
      cuernos: "Poca: a veces una sola nota larga por compás. Mucha: las notas largas se parten en dos, la segunda a un paso de escala.",
      coro: x.modo === "cine" ? "Poca: el arpegio en negras (el pulso en corcheas). Mucha: el arpegio al doble."
        : x.modo === "espacial" || x.modo === "fantasia" ? "Poca: la secuencia, el ostinato, el arpa o el clavecín con la mitad de notas (menos campanas). Mucha: al doble (más campanas; el drone suma la octava)."
        : "Poca: solo la raíz. Mucha: suma la octava de arriba.",
      percusion: "Poca: quita golpes fuera de los tiempos. Mucha: suma golpes suaves de tambor a contratiempo."}[capa]),
    deslizador(x, `legato_${capa}`, "Largo de las notas", 0.2, 1.5, 0.05, (v) => v < 0.7 ? `staccato (${pct(v)})` : v > 1.05 ? `ligado (${pct(v)})` : pct(v)),
    seedCapa(x, capa),
  ]);
}
function panelObertura() {
  const x = cfg.obertura;
  const compases = 8 * x.frases;
  const total = compases + (x.escena && x.preparar ? 1 : 0);
  return [
    cabMotor("Obertura", `${x.salida} · ${x.modo === "chill" ? "chill" : "épica"} · ${x.repetir ? "en loop" : `${compases} compases`}${x.escena ? ` · escena ${x.escena}` : ""}`, x, "activo", null, botonFabricaMotor("obertura")),
    ayuda(x.modo === "chill"
      ? "Una capa orquestal tranquila: colchón de cuerdas, coro que respira, una melodía larga y percusión suave. Crece por etapas y al final se apaga sola (o sigue en loop). Arma una escena chill en la MC-101 con el molde (docs/molde-obertura.md)."
      : "Un preludio orquestal de batalla que crece por capas (coro en drone, cuerdas graves al galope, cuernos, tambores de guerra) y termina con un golpe y un silencio: la parte siguiente entra en el uno. Suena una vez desde el compás en que la prendes. Arma la escena «orquesta» de la MC-101 con el molde (docs/molde-obertura.md)."),
    bloqueVariante(x, "obertura", null),
    el("div", {className: "card principales"}, [
      campo("Modo", segmentado(MODOS_OBERTURA, x.modo, (v) => { x.modo = v; x.caracter = CARACTERES_OBERTURA[v][0][0]; guardar(); renderMotores(); }, 3)),
      campo("Carácter", segmentado(CARACTERES_OBERTURA[x.modo], x.caracter, (v) => { x.caracter = v; guardar(); renderMotores(); }, 3)),
      ayuda((TEXTO_OBERTURA[x.caracter] || "") + (x.modo === "chill"
        ? " En la pista de los cuernos va la melodía: pon ahí una flauta, un chelo o un piano en tu escena chill. La seed elige la progresión, la melodía y la percusión."
        : x.modo === "espacial" || x.modo === "fantasia" ? " Arma una escena con los sonidos de la tarjeta Instrumentos (más abajo). Melodías propias, no copia ningún tema. La seed elige la progresión, el motor de la pista 3, la melodía y la percusión."
        : x.modo === "cine" ? " Arma una escena con un brass polifónico de ataque lento (estilo CS-80), un lead con vibrato y su rango de bend igual al de abajo, un arpegiador o pluck y un kit con timbal, caja con reverb y gong. Melodías propias, no copia ningún tema."
        : " La seed elige la variante de la progresión, el galope, la llamada de cuerno, el tema y los taikos.")),
      campo("Forma", segmentado(FORMAS_OBERTURA, x.forma, (v) => { x.forma = v; guardar(); renderMotores(); }, 4)),
      casilla(x, "tema_track", "Tema del track", "La llamada, el tema y la melodía usan las notas de la 1.ª secuencia: la intro anuncia lo que viene en el drop (si la secuencia es un pedal, usa su propia melodía)"),
      x.modo === "cine" ? numeroDe(x, "bend_rango", "Rango del bend del lead (semitonos, 0 = sin bends)", 0, 24) : null,
      casilla(x, "repetir", "En loop", "No termina: después de la intro vuelve a la etapa 2 y sigue, cada vuelta con otra melodía. Para acompañar un tema chill", () => renderMotores()),
      casilla(x, "largo_parte", "Largo: el de la parte", "En el modo canción el arco (y las secciones) duran lo que dura su parte; sin canción usa el largo de abajo", () => renderMotores()),
      x.largo_parte ? casilla(x, "enlazar", "Enlazar partes", "Si la parte anterior también tenía la obertura, la nueva no vuelve a la intro: sigue creciendo. Y si la siguiente también la tiene, esta no hace final. Usa la misma escena de la MC-101 en las partes enlazadas (cambiarla deja un compás de preparación)", () => renderMotores()) : null,
      deslizador(x, "frases", x.largo_parte ? "Largo sin canción" : "Largo", 1, 8, 1, (v) => `${v} frase${v > 1 ? "s" : ""} · ${8 * v} compases`, () => renderMotores()),
      x.largo_parte ? ayuda(x.repetir ? "Con «En loop» no se calla al final de la parte: sigue en la próxima." : x.enlazar ? "Las partes seguidas con la obertura forman un solo arco: solo la última antes de una parte sin obertura (o el final de la canción) se apaga." : "Cada parte es un arco completo que se apaga con ella; si la escena de la MC-101 no cambia entre partes, no usa compás de preparación.") : ayuda(x.repetir ? "En loop no termina: suena mientras dure su parte (al apagarla vuelve a la escena de vuelta, si hay)."
        : `En el modo canción, haz que su parte dure ${total} compases${total > compases ? " (uno de preparación para que la MC cambie de escena)" : ""}; la parte siguiente es el drop.`),
      numeroDe(x, "velocidad", "Fuerza del final (1-127)", 1, 127),
      casilla(x, "expresion", "Crescendo por CC 11", "Además de la fuerza de las notas, la expresión de cada pista va subiendo"),
    ]),
    el("div", {className: "card"}, [
      el("b", {textContent: "Instrumentos"}),
      ayuda("En qué canal MIDI va cada instrumento. En la MC-101, pon cada pista de la escena en ese canal (o elige aquí el canal que ya tiene)."),
      el("div", {className: "dos"}, [canalCapa(x, "canal_cuerdas", 0), canalCapa(x, "canal_cuernos", 1)]),
      el("div", {className: "dos"}, [canalCapa(x, "canal_coro", 2), canalCapa(x, "canal_percusion", 3)]),
      destinoDe(x, renderMotores),
    ]),
    el("div", {className: "grupos"}, [
      ...CAPAS_OB.map((capa, i) => grupoCapa(x, capa, i)),
    ]),
    el("div", {className: "grupos"}, [
      grupo("g-ob-larga", "Forma larga", `${x.secciones ? "secciones A/B/C" : "una sola progresión"}${x.secciones && x.neo_riemann ? " · neo-riemann" : ""}${x.viva ? ` · viva ${pct(x.viva)}` : ""}`, [
        casilla(x, "secciones", "Secciones", "Pasados los 32 compases (o en cada vuelta del loop) la armonía cambia: A, B (la otra progresión) y C (un tono arriba, el clímax); termina en A", () => renderMotores()),
        x.secciones ? deslizador(x, "neo_riemann", "Desarrollo neo-riemanniano", 0, 1, 0.05, (v) => v === 0 ? "apagado" : v < 0.35 ? `${pct(v)} · suave` : v < 0.7 ? `${pct(v)} · cinematográfico` : `${pct(v)} · audaz`, renderMotores) : null,
        x.secciones && x.neo_riemann > 0 ? ayuda("La sección B deja la escala: desde la i, cada acorde cambia una sola nota (P, L, R), como las bandas sonoras de Vangelis. Suave: casi en la escala. Más alto: saltos a acordes de terceras lejanas. El último acorde vuelve a la i con un paso; el lead se ajusta a cada acorde.") : null,
        deslizador(x, "viva", "Orquestación viva", 0, 1, 0.05, (v) => v ? pct(v) : "apagada", renderMotores),
        ayuda("Cada 16 compases algunas capas salen y otras vuelven (el colchón casi nunca). Nunca quedan menos de dos, y el comienzo y el cierre suenan completos."),
      ]),
      x.modo === "epico" ? null : grupo("g-ob-acordes", "Acordes", `${x.voces ? `${x.voces} voces` : "voces del carácter"}${x.inversion ? ` · inversión ${x.inversion}` : ""}${x.abierto ? " · abierto" : ""}${x.pedal ? " · pedal" : ""}`, [
        campo("Voces", segmentado([[0, "Auto"], [2, "2"], [3, "3"], [4, "4"], [5, "5"]], x.voces, (v) => { x.voces = v; guardar(); renderMotores(); }, 5)),
        campo("Inversión", segmentado([[0, "Fundamental"], [1, "1.ª"], [2, "2.ª"]], x.inversion, (v) => { x.inversion = v; guardar(); renderMotores(); }, 3)),
        casilla(x, "abierto", "Abierto", "Una nota de cada dos sube una octava: el acorde se separa y suena más grande", renderMotores),
        casilla(x, "pedal", "Pedal de tónica", "La tónica grave queda abajo todo el rato, aunque cambie el acorde", renderMotores),
      ]),
      grupo("g-ob-respira", "Respiración por CC", x.respira_cc ? `CC ${x.respira_cc} · cada ${x.respira_compases} compases · ${pct(x.respira_rango)}` : "apagada", [
        campo("Qué respira", segmentado([[0, "Nada"], [74, "Filtro", "CC 74"], [71, "Resonancia", "CC 71"], [73, "Ataque", "CC 73"]], [0, 74, 71, 73].includes(x.respira_cc) ? x.respira_cc : null,
          (v) => { x.respira_cc = v; guardar(); renderMotores(); }, 4)),
        numeroDe(x, "respira_cc", "Otro CC (0 = nada)", 0, 119, renderMotores),
        deslizador(x, "respira_compases", "Ciclo", 2, 64, 1, (v) => `${v} compases`),
        deslizador(x, "respira_rango", "Cuánto", 0, 1, 0.05, pct),
        ayuda("Un barrido lento y continuo en el colchón, la melodía y el coro, desfasado entre ellos. En la MC-101 estos CC son relativos: 64 es el sonido tal como lo guardaste, y al terminar vuelve a 64."),
      ]),
      grupo("g-ob-feel", "Feel", `${x.swing ? `swing ${pct(x.swing * 2)}` : "recto"}${x.humanizar ? ` · humano ${pct(x.humanizar)}` : ""}`, [
        deslizador(x, "swing", "Swing", 0, 0.5, 0.05, (v) => v ? pct(v * 2) : "recto", renderMotores),
        deslizador(x, "humanizar", "Humanizar", 0, 1, 0.05, (v) => v ? pct(v) : "exacto", renderMotores),
        ayuda("Swing atrasa las corcheas y semicorcheas a contratiempo. Humanizar mueve un poco el tiempo (siempre hacia atrás) y la fuerza de cada nota."),
      ]),
      grupo("g-ob-escenas", "Escenas de la MC-101", x.escena ? `orquesta ${x.escena} · vuelve a ${x.escena_vuelta || "—"}` : "no cambia de escena", [
        numeroDe(x, "escena", "Escena «orquesta» (1-128, 0 = no cambia)", 0, 128, () => renderMotores()),
        numeroDe(x, "escena_vuelta", "Escena a la que vuelve para el drop (0 = no cambia)", 0, 128, () => renderMotores()),
        numeroDe(x, "canal_control", "Canal de control de la MC-101", 1, 16),
        casilla(x, "preparar", "Compás de preparación", "La MC-101 cambia de escena en el uno siguiente: la obertura manda el cambio y empieza un compás después", () => renderMotores()),
        ayuda("La MC-101 no cambia de sonido por Program Change: cambia de escena con un Program Change en su canal de control. La vuelta va en el silencio del final, así la escena psy entra justo con el drop."),
      ]),
      grupo("g-ob-capas", "Notas del kit de percusión", `${x.nota_taiko} · ${x.nota_tambor} · ${x.nota_golpe}`, [
        el("div", {className: "dos"}, [numeroDe(x, "nota_taiko", {cine: "Nota del timbal", espacial: "Nota del bombo / golpe grave", fantasia: "Nota del timbal"}[x.modo] || "Nota del taiko", 0, 127),
          numeroDe(x, "nota_tambor", {cine: "Nota de la caja", espacial: "Nota de la caja / tic", fantasia: "Nota de la caja o pandereta"}[x.modo] || "Nota del tambor", 0, 127)]),
        numeroDe(x, "nota_golpe", {cine: "Nota del gong", espacial: "Nota del barrido (crash o reverse)", fantasia: "Nota de la campana o gong"}[x.modo] || "Nota del golpe (gong, crash, orchestra hit)", 0, 127, () => renderMotores()),
        ayuda("Qué nota toca cada golpe en el kit de la pista de percusión (36 = C1). Cámbialas si tu kit tiene esos sonidos en otros pads."),
      ]),
    ]),
  ];
}

// --- Tocado: lo que tocas en la MicroFreak, con estilo (goa/tocado.py) ---
const ESTADOS_TOCADO = {libre: "En vivo", armado: "Armado", grabando: "Grabando", loop: "Loop", pausa: "Pausa"};
function pasosTexto(n) {
  return n % 16 === 0 ? `${n} pasos (${n / 16} compás${n > 16 ? "es" : ""})` : n % 4 === 0 ? `${n} pasos (${n / 4} tiempos)` : `${n} pasos`;
}

function panelTocado() {
  const x = cfg.tocado;
  const accion = (a) => async () => { try { const d = await api("/api/tocado", {accion: a}); pintarTocado({tocado: d.tocado}); } catch (e) { aviso(e.message, true); } };
  const largoLoop = () => {
    // Acortar o alargar el loop ya grabado (no borra nada: volver al largo original lo deja igual).
    const valor = el("span", {id: "tocado_largo_txt", textContent: "sin loop", style: "color:var(--mut)"});
    const r = el("input", {type: "range", id: "tocado_largo", min: 1, max: 128, step: 1, value: 16, disabled: true, "aria-label": "Largo del loop",
      oninput: () => { valor.textContent = pasosTexto(parseInt(r.value)); },
      onchange: async () => { try { const d = await api("/api/tocado", {accion: "largo", pasos: parseInt(r.value)}); pintarTocado({tocado: d.tocado}); } catch (e) { aviso(e.message, true); } }});
    const original = el("button", {type: "button", id: "tocado_original", textContent: "Largo original", disabled: true,
      onclick: async () => { try { const d = await api("/api/tocado", {accion: "largo", pasos: parseInt(original.dataset.pasos)}); pintarTocado({tocado: d.tocado}); } catch (e) { aviso(e.message, true); } }});
    return el("div", {}, [
      el("label", {className: "campo"}, [el("span", {className: "fila", style: "gap:8px"}, [el("b", {textContent: "Largo del loop", style: "font-weight:600"}), valor]), r]),
      original,
      ayuda("Después de grabar: acórtalo (por ejemplo a 4 pasos) o alárgalo hasta 128 (repite lo grabado). No borra nada: «Largo original» lo deja como lo grabaste."),
    ]);
  };
  return [
    cabMotor("Tocado", `${x.salida} · canal ${x.canal} · ${x.modo === "contorno" ? "contorno" : "una tecla"} · ${nombreEstilo(x.estilo)}`, x, "activo",
      null, botonFabricaMotor("tocado")),
    ayuda("Tocas en el teclado de la MicroFreak: tú pones el ritmo (cortas, largas, fuertes, suaves) y el motor pone las notas, siempre en la escala y el acorde que suena. Nunca desafina."),
    cfg.teclado && cfg.teclado.activo ? null : el("p", {className: "ayuda", style: "color:var(--bad)", textContent: "Activa el teclado de la MicroFreak en Ajustes para tocar."}),
    campo("Cómo tocas", segmentado([["una_tecla", "Una tecla"], ["contorno", "Contorno"]], x.modo, (v) => { x.modo = v; guardar(); renderMotores(); }, 2)),
    ayuda(x.modo === "contorno" ? "La tecla cuenta: más agudo, la nota sube. Cae siempre en la escala, y en los tiempos fuertes en una nota del acorde."
      : "Da lo mismo qué tecla aprietes: cada nota que tocas toma la nota siguiente de una secuencia del estilo (la de la variante). Tú pones el ritmo; el estilo, la melodía."),
    ...(x.modo === "contorno" ? [] : [
      bloqueEstilo(x, {familias: FAMILIAS_TOCADO, nombre: nombreEstilo, clave: "tocado-estilo", detalle: figuraTexto(x),
        ayuda: "El mismo de las secuencias, con sus ajustes.", elegir: (v) => { x.estilo = v; guardar(); renderMotores(); },
        opciones: x.estilo === "clasico" ? panelClasico(x) : x.estilo === "psytrance" ? panelPsy(x) : x.estilo === "acido" ? panelAcido(x) : x.estilo === "marbles" ? panelMarbles(x) : []}),
    ]),
    el("div", {className: "card principales"}, [
      deslizador(x, "octava", "Octava", -2, 2, 1, octavaTexto, () => renderMotores()),
      x.modo === "contorno" ? null : bloqueVariante(x, "tocado", null, "Variante de notas"),
      x.modo === "contorno" ? null : ayuda("La variante cambia qué notas elige el estilo, sin tocar tu ritmo (también el del loop)."),
    ].filter(Boolean)),
    el("div", {className: "card principales"}, [
      deslizador(x, "pasos", "Largo de la grabación", 1, 128, 1, pasosTexto),
      campo("Cuantización", segmentado([["estricta", "Estricta"], ["suave", "Suave"], ["swing", "Swing"], ["libre", "Libre"]], x.cuantizar, (v) => { x.cuantizar = v; guardar(); renderMotores(); }, 4)),
      x.cuantizar === "libre" ? null : campo("Rejilla", segmentado([["16", "Semicorcheas"], ["8", "Corcheas"]], String(x.grilla), (v) => { x.grilla = parseInt(v); guardar(); }, 2)),
      ayuda({estricta: "Inicio y largo de cada nota a la rejilla, sin notas montadas: el loop queda justo. Descuenta un pelo de retraso (lo que tarda la tecla).",
        suave: "Cada nota se mueve a mitad de camino hacia la semicorchea: ordena sin perder tu toque.",
        swing: "A la semicorchea, con las del contratiempo un poco tarde: groove.",
        libre: "Tal cual lo tocaste."}[x.cuantizar]),
      el("div", {className: "fila", style: "gap:10px;align-items:center"}, [
        el("button", {type: "button", className: "prim", id: "tocado_grabar", textContent: "Grabar", style: "flex:1", onclick: accion("grabar")}),
        el("span", {className: "pill", id: "tocado_pill", textContent: "…", style: "white-space:nowrap"}),
      ]),
      el("div", {className: "dos"}, [
        el("button", {type: "button", id: "tocado_parar", textContent: "Parar loop", onclick: () => accion(document.getElementById("tocado_parar").dataset.seguir ? "seguir" : "parar")()}),
        el("button", {type: "button", id: "tocado_borrar", textContent: "Borrar", onclick: () => { if (confirm("¿Borrar lo grabado?")) accion("borrar")(); }}),
      ]),
      largoLoop(),
      ayuda("Grabar empieza en el próximo compás y dura los pasos elegidos (hasta 128 = 8 compases); después queda en loop con la cuantización elegida. Puedes seguir tocando encima. El loop guarda tu ritmo: las notas las vuelve a elegir en cada vuelta, con el estilo y la armonía de ese momento."),
    ].filter(Boolean)),
    el("div", {className: "grupos"}, [
      x.modo === "contorno" ? null : grupo("g-tc-notas", "Notas del estilo", `desde ${RELACIONES.find((r) => r[0] === x.relacion)[1].toLowerCase()}${x.raga ? " · raga " + x.raga : ""} · acentos ${porcentaje(x.acentos)}`, [
        ayuda("Los mismos ajustes de nota que una secuencia: cambian qué notas elige el estilo para lo que tocas (y para el loop, en la vuelta siguiente)."),
        campo("Parte desde", segmentado(RELACIONES, x.relacion, (v) => { x.relacion = v; guardar(); renderMotores(); }, 2)),
        ...campoLargo(x),
        deslizador(x, "pedal", "Vuelve a la nota larga", 0, 1, 0.05, porcentaje),
        deslizador(x, "saltos", "Saltos de octava", 0, 1, 0.05, porcentaje),
        deslizador(x, "semitono", "♭2 (medio tono sobre la raíz)", 0, 1, 0.05, (v) => v === 0 ? "como sale" : porcentaje(v), () => renderMotores()),
        casillaVecina(x),
        ...controlesCaracter(x),
        campo("Raga", segmentado(RAGAS, x.raga || "", (v) => { x.raga = v; renderMotores(); guardar(); }, 3)),
        ayuda(RAGA_TEXTO[x.raga || ""]),
        campo("Escala de color", segmentado(ESCALAS_COLOR, x.escala_color || "", (v) => { x.escala_color = v; renderMotores(); guardar(); }, 2)),
        ayuda(COLOR_TEXTO[x.escala_color || ""]),
        deslizador(x, "acentos", "Acentos", 0, 1, 0.05, porcentaje),
        numeroDe(x, "acento", "Fuerza del acento", 1, 127),
        ayuda("Donde el estilo pone un acento, la nota sale al menos con esa fuerza aunque la toques suave."),
        campo("Orden de las notas", segmentado([["adelante","Adelante"],["atras","Atrás"],["pendulo","Péndulo"],["azar","Al azar"]], x.recorrido || "adelante", (v) => { x.recorrido = v; guardar(); }, 4)),
        ayuda("En qué orden recorre la melodía del estilo: tu primera nota toma la primera, la segunda la siguiente…"),
        campo("Voz doble", segmentado([["","No"],["tercera","3.ª"],["cuarta","4.ª"],["quinta","5.ª"],["sexta","6.ª"],["octava","8.ª"]], x.doble || "", (v) => { x.doble = v; guardar(); }, 6)),
        ayuda("Una segunda voz paralela por grados de la escala, un poco más suave. Necesita un sinte polifónico."),
        deslizador(x, "techo", "Techo (nota más alta)", 36, 127, 1, (v) => v >= 127 ? "sin techo" : `${nombreMidi(v)} · lo de arriba baja una octava`),
        deslizador(x, "vel_random", "Variación de fuerza", 0, 1, 0.05, porcentaje),
      ]),
      x.modo === "contorno" ? null : grupo("g-tc-var", "Variación", `${x.bloqueada ? "congelada" : x.mutacion === 0 ? "sin mutación" : `${porcentaje(x.mutacion)} cada ${x.mutar_cada}`} · ${armoniaTexto(x)}`, [
        deslizador(x, "mutacion", "Mutación de notas", 0, 1, 0.05, (v) => x.bloqueada ? "congelada" : v === 0 ? "fija" : `${porcentaje(v)} cada ${x.mutar_cada}`, () => renderMotores()),
        numeroDe(x, "mutar_cada", "Mutar cada (compases)", 1, 64, () => renderMotores()),
        casilla(x, "bloqueada", "Congelar", "La mutación no cambia las notas", () => renderMotores()),
        ayuda("Cambia de a poco las notas que el estilo elige. Tu ritmo no se toca."),
        ...bloqueDejaVu(x, "vuelta del loop", "vueltas del loop", false),
        armoniaPropia(x, () => renderMotores()),
        ayuda("Guiada: en los tiempos fuertes, nota del acorde que suena. Libre: solo la escala (nunca desafina, pero puede chocar con el acorde)."),
      ]),
      grupo("g-tc-loop", "Sonido del loop", [x.largo_nota === "estilo" ? `largo del estilo ${porcentaje(x.gate)}` : "tu largo", x.densidad < 1 ? `densidad ${porcentaje(x.densidad)}` : "", x.repeticion ? `redobles ${porcentaje(x.repeticion)}` : "", x.slide ? `slides ${porcentaje(x.slide)}` : ""].filter(Boolean).join(" · "), [
        ayuda("Cómo suena lo grabado, sin mover tu ritmo: cada nota sigue en su lugar."),
        campo("Largo de cada nota", segmentado([["tuyo","Como lo tocaste"],["estilo","El del estilo"]], x.largo_nota || "tuyo", (v) => { x.largo_nota = v; guardar(); renderMotores(); }, 2)),
        ...(x.largo_nota === "estilo" ? [
          deslizador(x, "gate", "Largo de las notas", 0.05, 1, 0.05, porcentaje),
          deslizador(x, "gate_random", "Variación del largo", 0, 1, 0.05, porcentaje),
        ] : []),
        deslizador(x, "densidad", "Densidad", 0, 1, 0.05, (v) => v === 1 ? "todas tus notas" : `${porcentaje(v)} de tus notas`),
        deslizador(x, "repeticion", "Redobles", 0, 1, 0.05, porcentaje),
        deslizador(x, "slide", "Slides", 0, 1, 0.05, (v) => v === 0 ? "nunca" : `${porcentaje(v)} de las notas`),
        ayuda("Densidad calla algunas de tus notas (siempre las mismas). Redobles: un segundo golpe en media semicorchea. Slide: la nota se pisa con la siguiente; pon el sinte en mono o legato con glide."),
      ]),
      grupo("g-tc-filtro", "Filtro del sinte", [x.subida_filtro ? `se abre en las subidas hasta ${Math.round(x.subida_hasta / 1.27)} %` : "", x.fx ? "FX" : "", lfoResumen(x) === "apagado" ? "" : lfoResumen(x)].filter(Boolean).join(" · ") || "apagado", [
        el("label", {className: "fila", style: "min-height:44px"}, [
          el("span", {}, ["Se abre en las subidas", el("br"), el("span", {className: "mut", textContent: "Durante el rise el filtro se va abriendo hasta el drop"})]),
          el("input", {type: "checkbox", className: "switch", checked: !!x.subida_filtro, "aria-label": "Se abre en las subidas",
            onchange: (e) => { x.subida_filtro = e.target.checked; guardar(); renderMotores(); }})]),
        ...(x.subida_filtro ? [
          deslizador(x, "subida_desde", "Parte en", 0, 127, 1, (v) => `${v} (${Math.round(v / 1.27)} %)`),
          deslizador(x, "subida_hasta", "Al final de la subida", 0, 127, 1, (v) => v >= 127 ? "abierto del todo (127)" : `${v} (${Math.round(v / 1.27)} %)`),
          campo("Después del drop", segmentado([["vuelve","Vuelve al reposo"],["queda","Se queda ahí"]], x.subida_despues || "vuelve", (v) => { x.subida_despues = v; guardar(); renderMotores(); }, 2)),
        ] : []),
        casilla(x, "fx", "Lo interviene el motor de FX", "En las subidas su filtro baja y se va abriendo hasta el drop (sin redobles ni stutter: el ritmo es el tuyo).", () => renderMotores()),
        x.subida_filtro || x.fx ? el("div", {className: "dos"}, [numeroDe(x, "cc_filtro", "CC del filtro", 0, 127), numeroDe(x, "filtro_reposo", "Reposo (0-127)", 0, 127)]) : null,
        x.subida_filtro || x.fx ? ayuda("En la MicroFreak el corte es el CC 23; en la FM-1 con Shrub y la MC-101, el 74. El reposo es dónde vuelve después del drop: ponlo donde tienes la perilla.") : null,
        ...editorLfo(x, "lfo", "LFO 1"),
        ...editorLfo(x, "lfo2", "LFO 2"),
      ]),
      grupo("g-tc-midi", "Salida MIDI", salidaTexto(x), [
        el("div", {className: "dos"}, [destinoDe(x, renderMotores), numeroDe(x, "canal", "Canal MIDI", 1, 16, renderMotores)]),
        programaDe(x),
      ]),
    ].filter(Boolean)),
  ].filter(Boolean);
}
function pintarTocado(d) {
  const t = d.tocado; if (!t) return;
  const pill = $("tocado_pill");
  if (pill) {
    let texto = ESTADOS_TOCADO[t.estado] || t.estado;
    if (t.estado === "grabando" || t.estado === "loop") texto += ` · ${t.paso || 1}/${t.pasos}`;
    pill.textContent = texto;
    pill.className = "pill" + (t.estado === "grabando" ? " bad" : t.estado === "loop" ? " ok" : "");
  }
  const parar = $("tocado_parar");
  if (parar) {
    const seguir = t.estado === "pausa";
    parar.textContent = seguir ? "Seguir el loop" : "Parar loop";
    parar.disabled = !(t.notas || t.estado === "grabando" || t.estado === "armado");
    if (seguir) parar.dataset.seguir = "1"; else delete parar.dataset.seguir;
  }
  const borrar = $("tocado_borrar"); if (borrar) borrar.disabled = !t.notas;
  const largo = $("tocado_largo"), largoTxt = $("tocado_largo_txt"), original = $("tocado_original");
  const hay = !!t.notas && (t.estado === "loop" || t.estado === "pausa");
  if (largo && document.activeElement !== largo) {
    largo.disabled = !hay;
    if (hay) largo.value = t.pasos;
    largoTxt.textContent = hay ? pasosTexto(t.pasos) + (t.grabado !== t.pasos ? ` · grabado ${t.grabado}` : "") : "sin loop";
  }
  if (original) { original.disabled = !hay || t.grabado === t.pasos; original.dataset.pasos = t.grabado; }
  const grabar = $("tocado_grabar"); if (grabar) grabar.textContent = t.estado === "grabando" || t.estado === "armado" ? "Grabar de nuevo" : "Grabar";
}

function panelLooper() {
  const x = cfg.looper;
  const slots = [["0", "Callado"]];
  for (let i = 1; i <= 16; i++) slots.push([String(i), String(i)]);
  // Otro motor que manda al mismo sinte y canal: sus Program Change chocarían.
  const choca = motores().filter(([k, , o]) => k !== "looper" && o.salida === x.salida && Number(o.canal) === Number(x.canal)).map((m) => m[1]);
  if (cfg.dialogo && cfg.llamada && cfg.llamada.salida === x.salida && Number(cfg.llamada.canal) === Number(x.canal)) choca.push("Llamada");
  if (cfg.dialogo && cfg.respuesta && cfg.respuesta.salida === x.salida && Number(cfg.respuesta.canal) === Number(x.canal)) choca.push("Respuesta");
  return [
    cabMotor("Looper", `${x.salida} · canal ${x.canal} · ${x.clip ? "loop " + x.clip : "callado"}`, x, "activo", null, botonFabricaMotor("looper")),
    ayuda("Loops de samples de la pista Looper de la MC-101. Elige el loop que suena y guarda la escena: cada escena (y cada parte de la canción) lanza el suyo. El motor lo pide en la mitad del compás antes de donde debe entrar, y la MC-101 lo cambia justo en el uno."),
    choca.length ? el("p", {className: "ayuda", style: "color:var(--bad)", textContent: `Ojo: ${choca.join(", ")} también va a ${x.salida} canal ${x.canal}. Sus Program Change cambiarían el loop: usa otro canal para el looper o para ese motor.`}) : null,
    el("div", {className: "card principales"}, [
      campo("Loop que suena (slot de la MC-101)", segmentado(slots, String(x.clip), (v) => { x.clip = parseInt(v); guardar(); renderMotores(); }, 6)),
      ayuda(x.clip ? `Suena el slot ${x.clip}. Guarda la escena para que lo recuerde.` :
        x.parar ? `Callado: lanza el slot ${x.parar} (vacío) para callar la pista.` : "Callado: baja el volumen de la pista a 0 en el uno (y lo devuelve cuando vuelve a sonar)."),
      ayuda("Apagar el interruptor de arriba también lo calla, en el uno siguiente (o cuando entra la escena)."),
    ]),
    el("div", {className: "grupos"}, [
      grupo("g-lp-sync", "En sincronía", `entra cada ${x.cada} compás${x.cada > 1 ? "es" : ""}`, [
        campo("El loop entra cada", segmentado([["1","1 compás"],["2","2"],["4","4"],["8","8"]], String(x.cada), (v) => { x.cada = parseInt(v); guardar(); renderMotores(); }, 4)),
        ayuda("Pon el largo de tus loops: un loop de 4 compases elegido en cualquier momento espera el inicio de la frase (contado desde el Start de la Circuit) y entra siempre en el uno de la frase. Con una escena o parte, entra con ella; si la escena llega a mitad de frase, el loop espera el uno de la frase. Ojo: la MC-101 con MSTRSTEPLEN 16 cambia en cualquier compás, así que con loops de 64 pasos pon 4 acá."),
      ]),
      grupo("g-lp-midi", "Salida MIDI", `${salidaTexto(x)}${x.parar ? ` · calla con el slot ${x.parar}` : ""}`, [
        el("div", {className: "dos"}, [destinoDe(x, renderMotores), numeroDe(x, "canal", "Canal MIDI (el de la pista Looper)", 1, 16, renderMotores)]),
        numeroDe(x, "parar", "Slot vacío para callar (0 = calla con el volumen)", 0, 16, renderMotores),
        numeroDe(x, "nivel", "Volumen de la pista al volver a sonar", 1, 127),
        ayuda("Sin slot vacío, para callar el motor baja el volumen de la pista (CC 7) a 0 y al volver lo sube a este valor: ponlo donde tienes el nivel de la pista en la MC-101. Solo calla lo que el motor hizo sonar."),
        ayuda("En la MC-101: el canal de la pista Looper tiene que ser este (4 por defecto); el cambio de clip es Program Change 0-15 en el canal de la pista (tabla MIDI de Roland). El cambio de loop espera el Master Step Length ([TEMPO]): con 16 pasos cae justo en el uno en que entra la escena; más largo, entra después. Para callar no hace falta un slot vacío: basta apagarlo o elegir «Callado»."),
      ]),
    ]),
 ].filter(Boolean);
}

// --- Circuit Tracks: mezcla de sus sintes y filtro maestro (goa/motor_forma.py) ---

const ENVIOS_CIRCUIT = [["reverb_s1", "Reverb · Synth 1"], ["reverb_s2", "Reverb · Synth 2"], ["delay_s1", "Delay · Synth 1"], ["delay_s2", "Delay · Synth 2"]];
const envioTexto = (v) => v < 0 ? "no lo toca" : String(v);

function grupoBateriaCircuit() {
  const b = cfg.bateria || (cfg.bateria = {salida: "Circuit", canal: 10, sample_d1: -1, sample_d2: -1, sample_d3: -1, sample_d4: -1, rise_libre: ""});
  const conocidos = [1, 2, 3, 4].filter((n) => b["sample_d" + n] >= 0).length;
  const rises = (cfg.rise || []).filter((t) => t.bateria);
  const sel = el("select", {"aria-label": "Rise del modo libre", onchange: () => { b.rise_libre = sel.value; guardar(); }},
    [el("option", {value: "", textContent: "ninguno"}), ...rises.map((t) => el("option", {value: t.nombre, textContent: t.nombre}))]);
  sel.value = rises.some((t) => t.nombre === b.rise_libre) ? b.rise_libre : "";
  return grupo("g-ci-bateria", "Batería en rises y fills", `${conocidos} de 4 samples conocidos · modo libre: ${b.rise_libre || "sin rise"}`, [
    ayuda("Los redobles, toms y FX de los rises y fills (se eligen en Canción → Rises y fills). Dime qué sample tiene normalmente cada Drum en tu plantilla: así Yantra puede cambiarlo durante la transición y devolverlo al terminar. Si no lo dices, no lo toca."),
    ...[1, 2, 3, 4].map((n) => elegirSample(b, "sample_d" + n, `Drum ${n} normalmente tiene`, [[-1, "no lo sé (no cambiarlo)"]], renderMotores)),
    el("label", {className: "campo"}, ["Rise de la subida en modo libre (botón y nano)", sel]),
    numeroDe(b, "canal", "Canal de baterías", 1, 16),
  ]);
}

// Delay de la Circuit: los mismos valores de goa/delay_circuit.py [clave, nombre, figura, feedback, width, ratio].
const FIGURAS_DELAY = [["n1_16", "1/16"], ["n1_16p", "1/16 ."], ["n1_8", "1/8"], ["n1_8p", "1/8 ."], ["n1_4", "1/4"]];
const PRESETS_DELAY = [["galope", "Lead galope", "n1_16p", 55, 127, 0], ["goa", "Clásico Goa", "n1_8p", 70, 110, 0],
  ["negra", "Negra espacial", "n1_4", 60, 100, 0], ["cruzado", "Cruzado 3:4", "n1_8", 65, 127, 2],
  ["zenon", "Zenon seco", "n1_16", 30, 60, 0], ["rise", "Cola de rise", "n1_8p", 100, 127, 4]];
const RATIOS_DELAY = ["1:1", "4:3", "3:4", "3:2", "2:3", "2:1", "1:2", "3:1", "1:3", "4:1", "1:4", "1:apagado", "apagado:1"];

const SYNC_REFERENCIA = {n1_16: 4, n1_16p: 6, n1_8: 7, n1_8p: 9, n1_4: 10};   // del MiniNova, sin confirmar en la Circuit

// Los controles del delay sobre «x» (la escena o el delay de todo el tema).
function controlesDelay(x, redibujar) {
  const actual = PRESETS_DELAY.find((p) => x.delay_figura === p[2] && x.delay_feedback === p[3] && x.delay_width === p[4] && x.delay_ratio === p[5]);
  const poner = (f, fb, w, r) => { Object.assign(x, {delay_figura: f, delay_feedback: fb, delay_width: w, delay_ratio: r}); guardar(); redibujar(); };
  const sinNumero = (v) => v < 0 ? "no lo toca" : String(v);
  return [
    el("div", {className: "x-chips"}, [
      ...PRESETS_DELAY.map(([, nombre, f, fb, w, r]) => el("button", {type: "button", textContent: nombre, "aria-pressed": actual && actual[1] === nombre ? "true" : "false", onclick: () => poner(f, fb, w, r)})),
      el("button", {type: "button", textContent: "No tocarlo", onclick: () => { x.delay_slew = -1; poner("", -1, -1, -1); }})]),
    campo("Figura", segmentado([["", "—"], ...FIGURAS_DELAY], x.delay_figura, (v) => { x.delay_figura = v; guardar(); redibujar(); }, 3)),
    deslizador(x, "delay_feedback", "Feedback", -1, 127, 1, sinNumero),
    deslizador(x, "delay_width", "Width (estéreo)", -1, 127, 1, sinNumero),
    deslizador(x, "delay_ratio", "Ratio izquierda:derecha", -1, 12, 1, (v) => v < 0 ? "no lo toca" : RATIOS_DELAY[v]),
    deslizador(x, "delay_slew", "Slew", -1, 127, 1, sinNumero),
  ];
}

// El número de sync de cada figura (de la máquina): los cinco juntos.
function numerosSync(redibujar) {
  const n = cfg.delay_sync;
  return [
    ayuda("Qué número de sync es cada figura en tu Circuit. Los de referencia vienen de otro sinte de Novation: compruébalos de oído."),
    el("button", {type: "button", textContent: "Usar los de referencia (4, 6, 7, 9, 10)", onclick: () => { Object.assign(n, SYNC_REFERENCIA); guardar(); redibujar(); }}),
    ...FIGURAS_DELAY.map(([k, nombre]) => deslizador(n, k, `Sync ${nombre}`, -1, 35, 1, (v) => v < 0 ? "sin poner" : String(v))),
  ];
}

function grupoDelayCircuit(x) {
  const figura = FIGURAS_DELAY.find((f) => f[0] === x.delay_figura);
  return grupo("g-ci-delay", "Delay de esta escena", figura ? figura[1] : "no lo toca", [
    ayuda(cfg.delay_tema.activo ? "Ahora manda el delay de todo el tema (Vivo › Delay)." : "Cada escena puede tener el suyo. Para uno solo en todo el tema: Vivo › Delay."),
    ...controlesDelay(x, renderMotores),
  ]);
}

// Vivo: el delay de todo el tema, los envíos y los números de sync, todo en un solo lugar.
function tarjetaDelayVivo() {
  const caja = $("tocar_delay");
  if (!caja || !cfg.delay_tema) return;
  const t = cfg.delay_tema, figura = FIGURAS_DELAY.find((f) => f[0] === t.delay_figura);
  const redibujar = () => sinSaltos(tarjetaDelayVivo);
  caja.replaceChildren(recordar(el("details", {className: "grupo"}, [
    el("summary", {}, [el("span", {className: "cab"}, [el("b", {textContent: "Delay"}),
      el("span", {textContent: t.activo ? `todo el tema · ${figura ? figura[1] : "sin figura"}` : "por escena"})])]),
    el("div", {className: "cuerpo"}, [
      casilla(t, "activo", "Usar este delay en todo el tema", "Manda sobre el de las escenas. Se oye con el reloj corriendo.", redibujar),
      deslizador(t, "delay_s1", "Envío · Synth 1", -1, 127, 1, envioTexto),
      deslizador(t, "delay_s2", "Envío · Synth 2", -1, 127, 1, envioTexto),
      ...controlesDelay(t, redibujar),
      ...numerosSync(redibujar),
    ])]), "g-vivo-delay", false));
}

// Vivo: los efectos de Synth 1 y 2, con su «Restaurar».
function tarjetaFxSinteVivo() {
  const caja = $("tocar_fxsinte");
  if (!caja || !cfg.fx_circuit) return;
  const x = cfg.fx_circuit;
  const redibujar = () => sinSaltos(tarjetaFxSinteVivo);
  const puestos = Object.values(x).filter((v) => v >= 0).length;
  const sinte = (n) => recordar(el("details", {className: "grupo"}, [
    el("summary", {}, [el("span", {className: "cab"}, [el("b", {textContent: `Synth ${n}`})])]),
    el("div", {className: "cuerpo"}, [
      el("button", {type: "button", textContent: "Restaurar", onclick: async () => {
        for (const [k] of FX_SINTE) x[`s${n}_${k}`] = -1;
        await api("/api/config", cfg);
        const r = await api("/api/circuit/fx/restaurar", {synth: n});
        redibujar();
        alert(r.patch ? `Synth ${n}: recargué el patch ${r.patch}.` : `Synth ${n}: quedó en «no tocar». Aprieta el pad del patch en la Circuit.`);
      }}),
      ...FX_SINTE.map(([k, nombre, max]) => deslizador(x, `s${n}_${k}`, nombre, -1, max, 1,
        (v) => textoFx(k, v))),
    ])]), `g-vivo-fx${n}`, false);
  caja.replaceChildren(recordar(el("details", {className: "grupo"}, [
    el("summary", {}, [el("span", {className: "cab"}, [el("b", {textContent: "Efectos del sinte"}),
      el("span", {textContent: puestos ? `${puestos} puestos` : "no toca nada"})])]),
    el("div", {className: "cuerpo"}, [ayuda("Distorsión, chorus o phaser, EQ y macros de la Circuit. Se oyen con el reloj corriendo. Cargar un patch los pisa y Yantra los repone."), sinte(1), sinte(2)]),
  ]), "g-vivo-fx", false));
}

function panelCircuit() {
  const x = cfg.circuit;
  const envios = ENVIOS_CIRCUIT.filter(([k]) => x[k] >= 0).map(([k, n]) => `${n.toLowerCase()} ${x[k]}`);
  const sube = x.filtro_tipo === "pasa_bajos" ? `pasa bajos hasta ${64 - x.filtro_hasta}` : `pasa altos hasta ${64 + x.filtro_hasta}`;
  const sintes = motores().filter(([k, , o]) => k !== "circuit" && /circuit/i.test(o.salida || "") && o[k.startsWith("sec") ? "activa" : "activo"])
    .map(([, n, o]) => `${n} → ${Number(o.canal) === 1 ? "Synth 1" : Number(o.canal) === 2 ? "Synth 2" : Number(o.canal) === 10 ? "baterías" : "canal " + o.canal}`);
  return [
    cabMotor("Circuit", `${x.salida} · canal ${x.canal_control} · ${envios.length ? envios.length + " envíos" : "sin envíos"}${x.subida_filtro ? " · filtro en subidas" : ""}`, x, "activo", null, botonFabricaMotor("circuit")),
    ayuda("La mezcla de la Circuit Tracks por USB: los envíos a reverb y delay de sus dos sintes (se guardan en la escena y cambian de a poco) y su filtro maestro en las subidas."),
    ayuda(sintes.length ? `Tocan en la Circuit: ${sintes.join(" · ")}.` : "Para tocar sus sintes, elige «Circuit» como destino en la Salida MIDI de una secuencia, el bajo o los pads: canal 1 = Synth 1, canal 2 = Synth 2. El campo «Parche» del motor cambia el patch (1-64)."),
    el("div", {className: "card principales"}, [
      ...ENVIOS_CIRCUIT.map(([k, n]) => deslizador(x, k, n, -1, 127, 1, envioTexto)),
      ayuda("Todo a la izquierda = no lo toca (queda como lo tengas en la Circuit). Guarda la escena para que lo recuerde."),
      numeroDe(x, "envios_compases", "Al cambiar de escena, llegan en (compases; 0 = de golpe)", 0, 32),
    ]),
    el("div", {className: "grupos"}, [
      grupo("g-ci-filtro", "Filtro maestro en las subidas", x.subida_filtro ? sube : "apagado", [
        casilla(x, "subida_filtro", "Mover el filtro maestro en las subidas", "Se abre durante la subida (la de la app, el nano, una parte con riser o el piloto) y vuelve a apagado justo en el drop.", () => renderMotores()),
        x.subida_filtro ? campo("Tipo", segmentado([["pasa_altos", "Pasa altos", "se va quitando el grave"], ["pasa_bajos", "Pasa bajos", "se va oscureciendo"]], x.filtro_tipo, (v) => { x.filtro_tipo = v; guardar(); renderMotores(); }, 2)) : null,
        x.subida_filtro ? deslizador(x, "filtro_hasta", "Hasta dónde llega", 1, 63, 1, (v) => `${v} (${x.filtro_tipo === "pasa_bajos" ? "CC " + (64 - v) : "CC " + (64 + v)})`) : null,
        ayuda("CC 74 en el canal de proyecto: 64 = apagado, menos = pasa bajos, más = pasa altos. Al parar (Stop) también vuelve a 64."),
      ]),
      grupoDelayCircuit(x),
      grupoBateriaCircuit(),
      grupo("g-ci-midi", "Salida MIDI", `${salidaTexto({salida: x.salida, canal: x.canal_control})}`, [
        el("div", {className: "dos"}, [destinoDe(x, renderMotores), numeroDe(x, "canal_control", "Canal de proyecto", 1, 16, renderMotores)]),
        ayuda("La Circuit por USB (por el hub con fuente propia). Su canal de proyecto es el 16; el de la MC-101 también, pero no chocan porque cada una va por su propio puerto."),
      ]),
    ]),
  ].filter(Boolean);
}

// --- Clips (dentro de cada secuencia y del diálogo) ---

function pintarClips() {
  if (!ultimoEstado) return;
  document.querySelectorAll("[data-sub-clip]").forEach((s) => {
    const n = nombreClipDe(s.dataset.subClip);
    const t = n ? `Clip: ${n}` : "Sin clip";
    if (s.textContent !== t) s.textContent = t;
  });
  document.querySelectorAll("[data-pestana-clip]").forEach((b) => {
    const n = nombreClipDe(b.dataset.pestanaClip);
    const t = (n ? `Clip: ${n}` : "Sin clip") + " ▾";
    if (b.textContent !== t) b.textContent = t;
  });
  document.querySelectorAll("[data-clips-de]").forEach((caja) => pintarFila(caja, estadoClipDe(caja.dataset.clipsDe)));
}


// --- Stomp: el pedal Zoom MultiStomp con MIDISTOMP (goa/stomp.py) ---
// La cadena (efectos del pack en cada posición y sus perillas) se guarda en Yantra y va en las
// escenas: Yantra la escribe en el patch borrador del pedal y mueve las perillas en vivo.
let STOMP = null;   // {estado, efectos} de /api/stomp
async function cargarStomp() {
  try { STOMP = await (await fetch("/api/stomp")).json(); } catch (e) { STOMP = null; }
  if (motorSel === "stomp") renderMotores();
}
const stompCadena = (x) => { try { return JSON.parse(x.cadena || "[]"); } catch (e) { return []; } };
const stompPresets = (x) => { try { return JSON.parse(x.presets || "[]"); } catch (e) { return []; } };
const stompEfecto = (fx) => STOMP && STOMP.efectos.find((e) => e.id === fx);
function stompEtiqueta(p, v) {
  if (p.etiquetas) return p.etiquetas[v] ?? String(v);
  if (p.opciones) return p.opciones[v] ?? String(v);
  if (p.corrimiento) return String(v + p.corrimiento);
  return String(v);
}

function stompPerilla(x, cad, pos, k, p) {
  const s = cad[pos];
  const guardarCad = () => { x.cadena = JSON.stringify(cad); guardar(); };
  const v = s.v[k] ?? p.fabrica;
  if (p.opciones && p.opciones.length <= 8) {
    return campo(p.nombre, segmentado(p.opciones.map((o, i) => [String(i), o]), String(v),
      (nv) => { s.v[k] = parseInt(nv); guardarCad(); }, Math.min(p.opciones.length, 4)));
  }
  if (p.opciones) {
    const sel = el("select", {onchange: () => { s.v[k] = parseInt(sel.value); guardarCad(); }},
      p.opciones.map((o, i) => el("option", {value: i, textContent: o, selected: i === v})));
    return campo(p.nombre, sel);
  }
  const texto = el("span", {textContent: stompEtiqueta(p, v), style: "color:var(--mut)"});
  const r = el("input", {type: "range", min: 0, max: p.max, step: 1, value: v, "aria-label": p.nombre,
    oninput: () => { s.v[k] = parseInt(r.value); texto.textContent = stompEtiqueta(p, s.v[k]); guardarCad(); },
    onchange: () => renderMotores()});
  const hijos = [el("span", {className: "fila", style: "gap:8px"}, [el("b", {textContent: p.nombre, style: "font-weight:600"}), texto]), r];
  if (p.notas) {
    // Los valores de nota a tempo, a un toque (el pedal los sigue con el reloj MIDI).
    hijos.push(el("div", {className: "chips", style: "display:flex;flex-wrap:wrap;gap:4px"}, p.notas.map(([nv, t]) =>
      el("button", {type: "button", "aria-pressed": nv === v ? "true" : "false", textContent: t, style: "padding:4px 8px;font-size:12px",
        onclick: () => { s.v[k] = nv; guardarCad(); renderMotores(); }}))));
  }
  return el("label", {className: "campo"}, hijos);
}

function stompPosicion(x, cad, pos) {
  const s = cad[pos];
  const e = s.fx ? stompEfecto(s.fx) : null;
  const guardarCad = () => { x.cadena = JSON.stringify(cad); guardar(); renderMotores(); };
  const sel = el("select", {onchange: () => {
    const fx = parseInt(sel.value) || 0;
    const nuevo = fx ? stompEfecto(fx) : null;
    cad[pos] = fx ? {fx, on: true, v: nuevo.perillas.map((p) => p.fabrica)} : {fx: 0, on: false, v: []};
    guardarCad();
  }}, [el("option", {value: 0, textContent: "— vacía —", selected: !s.fx}),
       ...(STOMP ? STOMP.efectos : []).map((f) => el("option", {value: f.id, textContent: f.nombre, selected: f.id === s.fx}))]);
  const on = el("input", {type: "checkbox", className: "switch", checked: !!s.on, disabled: !s.fx, "aria-label": `Prender la posición ${pos + 1}`,
    onchange: () => { s.on = on.checked; guardarCad(); }});
  const resumen = e ? `${e.nombre}${s.on ? "" : " (apagado)"}` : "vacía";
  return grupo(`g-st-${pos}`, `Posición ${pos + 1}`, resumen, [
    el("div", {className: "fila", style: "gap:8px"}, [sel, el("label", {}, ["On", on])]),
    ...(e ? e.perillas.map((p, k) => stompPerilla(x, cad, pos, k, p)) : []),
    e ? el("button", {type: "button", textContent: "Perillas de fábrica", onclick: () => { s.v = e.perillas.map((p) => p.fabrica); guardarCad(); }}) : null,
  ]);
}

async function stompLeer(x) {
  try {
    const d = await api("/api/stomp/leer", {});
    const otros = d.patch.posiciones.filter((p) => p.fx && !p.nombre).length;
    const cad = d.patch.posiciones.map((p) => p.nombre ? {fx: p.fx, on: p.on, v: p.v} : {fx: 0, on: false, v: []});
    x.cadena = JSON.stringify(cad); x.modo = "cadena"; guardar(); renderMotores();
    aviso(otros ? `Leído «${d.patch.nombre}». ${otros} efecto${otros > 1 ? "s" : ""} de fábrica quedan fuera (solo los del pack)` : `Leído «${d.patch.nombre}»`, otros > 0);
  } catch (e) { aviso(e.message, true); }
}

function stompPresetsCard(x) {
  const lista = stompPresets(x);
  const guardarLista = () => { x.presets = JSON.stringify(lista); guardar(); renderMotores(); };
  const cargar = (p) => { x.modo = p.modo; x.patch = p.patch; x.cadena = JSON.stringify(p.cadena); guardar(); renderMotores(); aviso(`Preset «${p.nombre}»`); };
  return el("div", {className: "card"}, [
    el("b", {textContent: "Presets"}),
    ayuda("Guardados en Yantra (no ocupan memorias del pedal). Cargar uno lo pone a sonar; guarda la escena para que lo recuerde."),
    ...lista.map((p, i) => el("div", {className: "fila", style: "gap:6px"}, [
      el("button", {type: "button", textContent: p.nombre, style: "flex:1;text-align:left", onclick: () => cargar(p)}),
      el("button", {type: "button", textContent: "Pisar", title: "Guardar lo de ahora en este preset",
        onclick: () => { lista[i] = {nombre: p.nombre, modo: x.modo, patch: x.patch, cadena: stompCadena(x)}; guardarLista(); aviso(`Guardado en «${p.nombre}»`); }}),
      el("button", {type: "button", textContent: "Borrar", onclick: () => { const quitado = lista.splice(i, 1)[0]; guardarLista();
        avisoDeshacer(`Preset «${quitado.nombre}» borrado`, async () => { lista.splice(i, 0, quitado); guardarLista(); }); }}),
    ])),
    el("button", {type: "button", textContent: "Guardar como preset…", onclick: () => {
      const nombre = (prompt("Nombre del preset", `Stomp ${lista.length + 1}`) || "").trim();
      if (!nombre) return;
      lista.push({nombre: nombre.slice(0, 24), modo: x.modo, patch: x.patch, cadena: stompCadena(x)}); guardarLista();
    }}),
  ]);
}

function stompSetsCard(x) {
  // Sets de fábrica para psy, por rol: cargan la cadena (lo puedes ajustar y guardar como preset).
  const tipos = [...new Set(STOMP.sets.map((s) => s.tipo))];
  return grupo("g-st-sets", "Sets para psy", `${STOMP.sets.length} sets · leads, pads, ácido, rítmicos, transiciones`, [
    ayuda("Cadenas armadas con los efectos del pack para cada rol. Cargan las perillas tal cual; ajústalas a tu sonido y guárdalas como preset. Algunas posiciones vienen apagadas (Takeoff, Scrub, la sirena): se disparan al prenderlas, en la subida o el break."),
    ...tipos.map((t) => el("div", {style: "display:flex;flex-direction:column;gap:6px"}, [
      el("b", {textContent: t, style: "font-size:13px;color:var(--txt2)"}),
      ...STOMP.sets.filter((s) => s.tipo === t).map((s) => el("button", {type: "button", style: "text-align:left",
        onclick: () => { x.modo = "cadena"; x.cadena = JSON.stringify(s.cadena); guardar(); renderMotores(); aviso(`Set «${s.nombre}»`); }},
        [el("b", {textContent: s.nombre}), el("br"), el("span", {className: "mut", style: "font-size:12px", textContent: s.texto})])),
    ])),
  ]);
}

function panelStomp() {
  const x = cfg.stomp;
  if (!STOMP) { cargarStomp(); }
  const est = STOMP && STOMP.estado;
  const conectado = est && est.conectado;
  const cad = stompCadena(x);
  while (cad.length < 6) cad.push({fx: 0, on: false, v: []});
  const sub = `${conectado ? "conectado" : "sin conectar"} · ${x.propio ? "propio" : "del tema"} · ${x.modo === "patch" ? "patch " + x.patch + " del pedal" : "cadena en el borrador (" + x.borrador + ")"}`;
  return [
    cabMotor("Stomp", sub, x, "activo", null, null),
    ayuda("El pedal Zoom MultiStomp (MIDISTOMP) por USB. Arma la cadena con los efectos del pack: Yantra la guarda en el patch borrador del pedal y la carga; las perillas y el on/off se mueven en vivo, con su valor exacto. Va en las escenas y en las partes, como los motores."),
    est && est.error ? el("p", {className: "ayuda", style: "color:var(--bad)", textContent: `El pedal: ${est.error}`}) : null,
    el("div", {className: "card principales"}, [
      campo("Este Stomp es", segmentado([["tema", "Del tema"], ["propio", "Propio de esta escena"]], x.propio ? "propio" : "tema", (v) => {
        x.propio = v === "propio";
        // Al volver al del tema, suena el del tema (lo de esta escena se descarta).
        if (!x.propio && cfg.stomp_tema) for (const k of ["activo", "modo", "patch", "cadena"]) x[k] = cfg.stomp_tema[k];
        guardar(); renderMotores();
      }, 2)),
      ayuda(x.propio ? "Solo esta escena (o parte) usa este Stomp: guárdala o edítala para que lo recuerde. Las demás siguen con el del tema."
        : "El mismo en todas las partes que no tienen uno propio: lo que cambies acá cambia en todas. Para que una escena tenga otro, elige «Propio» mientras la editas."),
      campo("Qué carga el pedal", segmentado([["cadena", "Cadena de Yantra"], ["patch", "Un patch del pedal"]], x.modo,
        (v) => { x.modo = v; guardar(); renderMotores(); }, 2)),
      x.modo === "patch" ? numeroDe(x, "patch", "Patch del pedal (1-50)", 1, 50, renderMotores) : null,
      x.modo === "patch" ? ayuda("Lo carga con Program Change al entrar la escena o la parte.") : null,
      x.modo === "cadena" ? el("button", {type: "button", textContent: "Leer lo que tiene el pedal", disabled: !conectado, onclick: () => stompLeer(x)}) : null,
      !conectado ? ayuda(`No veo el pedal («${x.puerto}»). Enchúfalo al hub USB; se conecta solo en unos segundos.`) : null,
    ]),
    x.modo === "cadena" ? el("div", {className: "grupos"}, cad.map((_, pos) => stompPosicion(x, cad, pos))) : null,
    STOMP && STOMP.sets ? el("div", {className: "grupos"}, [stompSetsCard(x)]) : null,
    stompPresetsCard(x),
    el("div", {className: "grupos"}, [
      grupo("g-st-con", "Conexión", `${x.puerto} · borrador ${x.borrador}${x.reloj ? " · reloj" : ""}`, [
        el("label", {className: "campo"}, ["Puerto del pedal", puertoSelect("salida", x.puerto, (v) => { x.puerto = v; guardar(); })]),
        numeroDe(x, "borrador", "Patch borrador (Yantra lo sobrescribe)", 1, 50, renderMotores),
        ayuda("Usa un patch que no ocupes: cada vez que cambia la cadena, Yantra lo escribe ahí y lo carga. Si cambian solo las perillas, no escribe nada."),
        casilla(x, "reloj", "Mandarle el reloj MIDI", "Los delays y LFOs del pedal en notas (1/4, 1/8…) siguen el tempo."),
      ]),
    ]),
  ].filter(Boolean);
}
