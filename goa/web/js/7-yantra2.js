// Yantra 2 · la interfaz renovada (etapa 3).
//
// Tablero del tema (pestaña Tema): el dado del tema con su seed, candado y deshacer; los arcos,
// la curva de energía y la rejilla voces × partes; el aviso de partes parecidas; y la tarjeta de
// la parte elegida (tipo, apoyo, dado de la parte). Todo lo de antes sigue debajo, plegado.
//
// Voz simple (pestaña Voces): por voz, lo esencial (estilo, seed con «Otra», candados por aspecto
// y 2-3 controles); «Avanzado» abre el panel completo de siempre, con todos sus ajustes y rangos.

const TIPO_NOMBRE = {intro: "Intro", intro_bombo: "Intro con bombo", groove: "Groove", build: "Build", break: "Break",
  rise: "Rise", climax: "Clímax", bajada: "Bajada", outro: "Outro"};
const TIPO_TEXTO = {
  intro: "empieza el tema: pocas voces, se presentan de a una",
  intro_bombo: "entra el bombo y la primera voz",
  groove: "el arco crece: entra una voz o una novedad",
  build: "sube la tensión antes del break",
  break: "sin bombo ni bajo: respira, queda el lead escaso",
  rise: "sube hasta el clímax; suelta en la parte siguiente",
  climax: "todo a fondo",
  bajada: "baja la intensidad: cierra el arco",
  outro: "termina el tema: se van las voces",
};
const APOYO_TEXTO = {"": "ninguno", auto: "automático", crash: "crash", impacto: "impacto", reverso: "crash al revés", redoble: "redoble", redoble_crash: "redoble y crash"};
const COLOR_VOZ = ["#9AA2E6", "#BFC6FF", "#D6DAFF", "#ff7ad9", "#d65fb6", "#e6a6ff"];
const COLOR_MOTOR_TB = {bajo: "#7d6bd6", pads: "#4a4f86", dialogo: "#ff9ad9", fx: "#6d6890", texturas: "#5a6a8a"};

const ESTILOS_TEMA = [["", "Al azar"], ["goa", "Goa melódico"], ["oriental", "Oriental"], ["fullon", "Full-on"],
  ["acido", "Ácido"], ["oscuro", "Oscuro minimal"], ["progresivo", "Psy progresivo"]];
let tab = {estilo: leerLocal("tab:estilo", ""), elegida: leerNum("tab:elegida", 0), info: null, clave: "", fija: leerLocal("tab:fija", "0") === "1", deshacer: null};
function leerNum(k, d) { const v = parseInt(leerLocal(k, String(d))); return isNaN(v) ? d : v; }

// Tipos y arcos los calcula Yantra (goa/arcos.py): se piden de nuevo cuando cambian las partes.
function claveTablero() { return JSON.stringify((cfg.parte || []).map((p) => [p.nombre, p.tipo, p.escena, p.compases])) + "|" + cfg.escena.map((e) => e.datos.length).join(","); }
async function infoTablero(forzar) {
  const clave = claveTablero();
  if (!forzar && clave === tab.clave) return;
  tab.clave = clave;
  try {
    tab.info = await (await fetch("/api/tema/parecidas")).json();
    temaY2.parecidas = tab.info.parecidas;
  } catch (e) { tab.info = null; }
  if (vista === "cancion") renderCancion();
}

function tiposTablero() {
  const t = tab.info && tab.info.tipos && tab.info.tipos.length === cfg.parte.length ? tab.info.tipos : null;
  return cfg.parte.map((p, i) => p.tipo || (t ? t[i] : "groove"));
}
function arcosTablero() {
  const a = tab.info && tab.info.arcos;
  return a && a.flat().length === cfg.parte.length ? a : [cfg.parte.map((_, i) => i)];
}

async function dadoTema(nueva) {
  if (!cfg.parte.length) { aviso("Carga primero una plantilla o una estructura del editor", true); return; }
  const f = fotoPartes();
  const seed = nueva && !tab.fija ? Math.random().toString(16).slice(2, 6).toUpperCase() : (temaY2.seed || Math.random().toString(16).slice(2, 6).toUpperCase());
  aviso("Armando el tema…");
  try {
    const d = await api("/api/tema/evolucionar", {seed, semitono: temaY2.semitono, estilo: tab.estilo});
    temaY2.seed = d.seed; escribirLocal("tema:seed", d.seed); temaY2.resultado = d;
    tab.deshacer = () => volverPartes(f);
    await recargar(); estado();
    avisoDeshacer(`Tema ${d.seed} · ${d.nombre}: ${d.arcos} ${d.arcos === 1 ? "arco" : "arcos"}`, tab.deshacer);
    infoTablero(true);
  } catch (e) { aviso(e.message, true); }
}
async function dadoParte(j) {
  const f = fotoPartes();
  try {
    const d = await api("/api/tema/variar", {parte: j});
    tab.deshacer = () => volverPartes(f);
    await recargar(); estado();
    avisoDeshacer(`${cfg.parte[j].nombre}: ${d.texto || "variada"}`, tab.deshacer);
    infoTablero(true);
  } catch (e) { aviso(e.message, true); }
}

const ICONO = {
  dado: '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="4"/><circle cx="8" cy="8" r="1.3"/><circle cx="16" cy="16" r="1.3"/><circle cx="12" cy="12" r="1.3"/></svg>',
  cerrado: '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>',
  abierto: '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 7.5-2"/></svg>',
  deshacer: '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/></svg>',
  aviso: '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3 2 21h20Z"/><path d="M12 10v5M12 18h.01"/></svg>',
};
function conIcono(tag, props, icono, texto) {
  const n = el(tag, props);
  n.innerHTML = ICONO[icono] + (texto ? `<span>${texto.replace(/[&<>]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;"}[c]))}</span>` : "");
  return n;
}

function tablero() {
  if (!cfg) return null;
  infoTablero(false);
  const partes = cfg.parte;
  const tipos = partes.length ? tiposTablero() : [];
  const mu = cfg.armonia_tema || cfg.musica;
  const esc = ((ESCALAS.find((e) => e[0] === mu.escala) || ["", mu.escala || ""])[1] || "").toLowerCase();
  const cab = el("div", {className: "tb-cab"}, [
    el("div", {className: "tb-titulo"}, [el("b", {textContent: cfg.cancion.nombre || "Tema"}),
      el("span", {textContent: temaY2.resultado ? temaY2.resultado.nombre : (cfg.formacion && cfg.formacion.nombre) || ""})]),
    el("button", {type: "button", className: "tb-tono", "aria-label": "Abrir la armonía del tema",
      onclick: () => { armoniaDesdeParte = false; mostrar("armonia"); renderArmonia(); }},
      [el("span", {textContent: `${Math.round(bpmCancion())} BPM`}), el("span", {textContent: `${mu.tonica} ${esc} ›`})]),
  ]);
  const dado = el("div", {className: "tb-dado"}, [
    conIcono("button", {type: "button", className: "prim tb-dado-b", onclick: () => dadoTema(true),
      "aria-label": tab.fija ? `Rearmar el tema con la seed ${temaY2.seed}` : "Tirar el dado del tema: otra seed"}, "dado",
      tab.fija ? `Rearmar · seed ${temaY2.seed || "—"}` : `Tema · seed ${temaY2.seed || "nueva"}`),
    conIcono("button", {type: "button", className: "tb-red" + (tab.fija ? " on" : ""), "aria-pressed": tab.fija ? "true" : "false",
      "aria-label": tab.fija ? "Candado del tema cerrado: el dado rearma la misma seed" : "Candado del tema abierto: el dado trae otra seed",
      onclick: () => { tab.fija = !tab.fija; escribirLocal("tab:fija", tab.fija ? "1" : "0"); renderCancion(); }}, tab.fija ? "cerrado" : "abierto"),
    conIcono("button", {type: "button", className: "tb-red", "aria-label": "Deshacer el último dado", disabled: !tab.deshacer,
      onclick: async () => { const f = tab.deshacer; tab.deshacer = null; if (f) { await f(); infoTablero(true); } }}, "deshacer"),
  ]);
  const estilos = el("div", {className: "tb-estilos", role: "group", "aria-label": "Estilo del tema"}, ESTILOS_TEMA.map(([v, t]) =>
    el("button", {type: "button", textContent: t, "aria-pressed": tab.estilo === v ? "true" : "false",
      onclick: () => { tab.estilo = v; escribirLocal("tab:estilo", v); renderCancion(); }})));
  if (!partes.length) return el("div", {className: "tb"}, [cab, dado, estilos,
    ayuda("El tema no tiene partes. Carga una estructura del editor de templates (o una plantilla) con «Cargar plantilla…», más abajo, y tira el dado.")]);

  if (tab.elegida >= partes.length) tab.elegida = 0;
  const sel = tab.elegida;
  // Arcos y curva de energía
  const arcos = arcosTablero();
  const cols = `repeat(${partes.length}, minmax(0, 1fr))`;
  const etiquetas = el("div", {className: "tb-arcos", style: `grid-template-columns:${arcos.map((a) => a.length + "fr").join(" ")}`},
    arcos.map((a, k) => el("div", {className: "tb-arco" + (k % 2 ? " dos" : "")}, [el("b", {textContent: `Arco ${k + 1}`}), ` · ${k === 0 ? "ascenso" : "relevo"}`])));
  const n = partes.length, W = 300, H = 50;
  const x = (i) => (i + 0.5) * W / n;
  const y = (p) => H - 4 - ((p.energia + p.energia_fin) / 2) * (H - 10);
  const puntos = partes.map((p, i) => `${x(i).toFixed(1)} ${y(p).toFixed(1)}`).join(" L");
  const clim = partes.map((p, i) => tipos[i] === "climax" ? `<circle cx="${x(i).toFixed(1)}" cy="${y(p).toFixed(1)}" r="3.5" fill="#ff7ad9"/>` : "").join("");
  const curva = el("div", {className: "tb-curva"});
  curva.innerHTML = `<svg role="img" aria-label="Curva de energía de las partes" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" width="100%" height="${H}"><path d="M${puntos}" fill="none" stroke="#BFC6FF" stroke-width="2" vector-effect="non-scaling-stroke"/>${clim}<line x1="${x(sel).toFixed(1)}" x2="${x(sel).toFixed(1)}" y1="0" y2="${H}" stroke="#fff" stroke-opacity=".35" stroke-width="1" vector-effect="non-scaling-stroke"/></svg>`;
  // Rejilla voces × partes (las que suenan en alguna parte)
  const pistas = celdasLinea().filter((m) => m.celdas.some((c) => c === "on" || c === "cambia"));
  let nsec = 0;
  const color = (m) => m.clave.startsWith("sec") ? COLOR_VOZ[(nsec++) % COLOR_VOZ.length] : COLOR_MOTOR_TB[m.clave] || "#6d6890";
  const filas = pistas.map((m) => {
    const c = color(m);
    return el("div", {className: "tb-fila"}, [
      el("button", {type: "button", className: "tb-voz", textContent: m.nombre, "aria-label": `Abrir la voz ${m.nombre} en ${partes[sel].nombre}`,
        onclick: () => abrirVoz(m.clave)}),
      el("div", {className: "tb-celdas", style: `grid-template-columns:${cols}`}, m.celdas.map((est, i) => el("button", {type: "button",
        className: "tb-c" + (i === sel ? " sel" : ""), style: est === "on" || est === "cambia" ? `background:${i === sel ? "#fff" : c}` : est === "sin" ? "" : "",
        "aria-label": `${m.nombre} en ${partes[i].nombre}: ${est === "off" ? "no suena" : est === "sin" ? "sin escena" : "suena"}`,
        onclick: () => elegirParteTb(i)}))),
    ]);
  });
  const tonos = partes.map((p) => tonoPropio(p));
  const nums = el("div", {className: "tb-fila"}, [el("span", {className: "tb-voz"}),
    el("div", {className: "tb-celdas tb-nums", style: `grid-template-columns:${cols}`}, partes.map((p, i) => el("button", {type: "button",
      className: (i === sel ? "sel" : "") + (tonos[i] ? " tono" : ""), textContent: tonos[i] && i > 0 && !tonos[i - 1] ? "+" : String(i + 1),
      "aria-label": `Parte ${i + 1}, ${p.nombre}${tonos[i] ? ", otra tonalidad" : ""}: elegir`, onclick: () => elegirParteTb(i)})))]);
  const rejilla = el("div", {className: "tb-rejilla"}, [
    el("div", {className: "tb-fila"}, [el("span", {className: "tb-voz"}), etiquetas]),
    el("div", {className: "tb-fila"}, [el("span", {className: "tb-voz"}), curva]),
    ...(filas.length ? filas : [ayuda("Ninguna parte tiene voces todavía: tira el dado del tema.")]),
    nums]);
  // Partes parecidas
  const par = (temaY2.parecidas || []).filter((p) => p.b < partes.length);
  const avisoPar = par.length ? conIcono("div", {className: "tb-aviso"}, "aviso") : null;
  if (avisoPar) {
    const p0 = par[0];
    avisoPar.append(el("span", {textContent: `Partes ${p0.a + 1} y ${p0.b + 1} suenan parecidas${par.length > 1 ? ` (y ${par.length - 1} más)` : ""}`}),
      el("button", {type: "button", textContent: `Dado a la ${p0.b + 1}`, onclick: () => dadoParte(p0.b)}));
  }
  return el("div", {className: "tb"}, [cab, dado, estilos, rejilla, avisoPar, tarjetaParte(sel, tipos), opcionesDado()].filter(Boolean));
}

function elegirParteTb(i) { tab.elegida = i; escribirLocal("tab:elegida", i); renderCancion(); }

function tarjetaParte(i, tipos) {
  const p = cfg.parte[i];
  const t = tipos[i], antes = i > 0 ? tipos[i - 1] : null;
  const sig = cfg.parte[i + 1];
  const voces = celdasLinea().filter((m) => m.celdas[i] === "on" || m.celdas[i] === "cambia").map((m) => m.nombre);
  const sel = (k, opciones, etiqueta) => {
    const s = el("select", {"aria-label": etiqueta, onchange: () => { p[k] = s.value; guardar(); tab.clave = ""; renderCancion(); }},
      opciones.map(([v, txt]) => el("option", {value: v, textContent: txt})));
    s.value = p[k] || ""; return el("label", {className: "campo"}, [etiqueta, s]);
  };
  const dato = (a, b) => el("div", {}, [el("span", {className: "mut", textContent: a}), el("br"), b]);
  return el("div", {className: "tb-parte"}, [
    el("div", {className: "tb-parte-cab"}, [
      el("b", {textContent: `Parte ${i + 1} · ${TIPO_NOMBRE[t] || p.nombre}`}),
      el("span", {className: "mut", textContent: antes === "break" && t === "rise" ? "viene de un break sin bombo" : antes ? `viene de ${(TIPO_NOMBRE[antes] || "").toLowerCase()}` : "abre el tema"})]),
    el("p", {className: "ayuda", style: "margin:0", textContent: `${p.nombre}: ${TIPO_TEXTO[t] || ""}`}),
    el("div", {className: "tb-datos"}, [
      dato("Largo", `${p.compases} compases`),
      dato("Entrada", p.entrada === "golpe" ? "de golpe" : "suave"),
      dato("Energía", `${Math.round(p.energia * 100)} → ${Math.round(p.energia_fin * 100)}`),
      dato("Apoyo al entrar", APOYO_TEXTO[p.apoyo || ""] + (p.apoyo && !(cfg.kit && cfg.kit.activo) ? " (kit apagado)" : "")),
      dato("Suenan", voces.length ? voces.join(", ") : "nada"),
      dato("Sigue", sig ? `${sig.nombre}${sig.apoyo ? " · " + APOYO_TEXTO[sig.apoyo] : ""}` : "termina el tema"),
    ]),
    el("div", {className: "dos"}, [sel("tipo", TIPOS_PARTE, "Tipo"), sel("apoyo", APOYOS_ENTRADA, "Apoyo al entrar")]),
    el("div", {className: "tb-acciones"}, [
      conIcono("button", {type: "button", onclick: () => dadoParte(i), "aria-label": `Dado a la parte ${i + 1}: otra idea en una voz`}, "dado", "Dado a esta parte"),
      el("button", {type: "button", textContent: cfg.cancion.activa ? "Saltar aquí" : "Escuchar",
        onclick: () => accionParte("/api/parte/escuchar", {indice: i}, cfg.cancion.activa ? `${p.nombre} en el próximo compás` : `Suena ${p.nombre}`)}),
      el("button", {type: "button", className: "prim", textContent: "Abrir la parte ›", onclick: () => abrirParte(i)}),
    ]),
  ]);
}

function opcionesDado() {
  const semi = el("input", {type: "checkbox", className: "switch", checked: temaY2.semitono, "aria-label": "Más un semitono en el último clímax",
    onchange: () => { temaY2.semitono = semi.checked; escribirLocal("tema:semitono", semi.checked ? "1" : "0"); renderCancion(); }});
  const seedIn = el("input", {type: "text", value: temaY2.seed, maxLength: 24, placeholder: "seed", "aria-label": "Seed del tema",
    onchange: () => { temaY2.seed = seedIn.value.trim(); escribirLocal("tema:seed", temaY2.seed); renderCancion(); }});
  const r = temaY2.resultado;
  return grupo("tb-opciones", "Ajustes del dado y del kit", [temaY2.semitono ? "+1 semitono" : "sin semitono", cfg.kit && cfg.kit.activo ? "kit prendido" : "kit apagado"].join(" · "), [
    el("label", {className: "fila", style: "min-height:44px"}, [el("span", {}, ["+1 semitono en el último clímax", el("br"),
      el("span", {className: "mut", textContent: "Si el último arco tiene dos partes de clímax seguidas, la segunda sube un semitono"})]), semi]),
    el("div", {className: "dos"}, [el("label", {className: "campo"}, ["Seed escrita a mano", seedIn]),
      el("button", {type: "button", textContent: "Usar esta seed", style: "align-self:end", onclick: () => dadoTema(false)})]),
    r ? ayuda(`${r.nombre}: ${r.roles.map((x) => `${x.nombre} ${x.rol}`).join(", ")}.${r.perdidas ? ` Quedaron fuera ${r.perdidas} escenas sueltas que no cabían.` : ""}`) : null,
    ayuda("Las voces que entran al dado son las marcadas en Formación (Voces); si no marcaste ninguna, las que suenan, o todas las secuencias y el bajo si suena una sola."),
    bloqueKit(),
  ]);
}

// --- Voces ---

function abrirVoz(clave) {
  if (typeof motorSel !== "undefined") motorSel = clave;
  try { escribirLocal("motor", clave); } catch (e) {}
  mostrar("motores"); renderMotores();
}

// Candados por aspecto: cerrado = ese aspecto queda como está; abierto = lo decide la seed y
// cambia con cada «Otra». Son las mismas casillas «La seed también decide», como candados.
function candados(o) {
  if (!o || typeof o.ancla !== "string" || o.estilo === "roll") return null;
  const i = motorDe(o);
  const mods = i ? modulosDeMotor(i.motor) : [];
  if (!mods.length) return null;
  const abiertos = new Set(modulosAncla(o));
  return el("div", {className: "card tb-candados"}, [
    el("div", {className: "fila"}, [el("b", {textContent: "Qué cambia con «Otra»"}), el("span", {className: "mut", style: "font-size:12px", textContent: "candado = se queda"})]),
    ...mods.map(([m, texto, detalle]) => {
      const abierto = abiertos.has(m);
      return el("div", {className: "tb-cand"}, [
        el("div", {className: "tb-cand-t"}, [el("b", {textContent: texto}), el("span", {className: "mut", textContent: detalle})]),
        conIcono("button", {type: "button", className: "tb-red" + (abierto ? "" : " on"), "aria-pressed": abierto ? "false" : "true",
          "aria-label": `${texto}: ${abierto ? "lo decide la seed (abierto)" : "se queda como está (cerrado)"}`,
          onclick: () => { abierto ? abiertos.delete(m) : abiertos.add(m);
            i.dueno.ancla = mods.map((x) => x[0]).filter((x) => abiertos.has(x)).join(","); guardar(); renderMotores(); }}, abierto ? "abierto" : "cerrado"),
      ]);
    })]);
}

function principalesSecuencia(s) {
  return el("div", {className: "card principales"}, [
    deslizador(s, "densidad", "Densidad", 0, 1, 0.05, (v) => v === 1 ? "todas las notas" : porcentaje(v)),
    deslizador(s, "octava", "Registro (octava)", -3, 3, 1, (v) => v === 0 ? "la de siempre" : `${v > 0 ? "+" : ""}${v}`),
    deslizador(s, "mutacion", "Que cambie solo", 0, 1, 0.05, (v) => s.bloqueada ? "congelada" : v === 0 ? "fija" : porcentaje(v)),
  ]);
}

function contarAjustes(nodos) {
  let n = 0;
  for (const x of nodos) if (x && x.querySelectorAll) n += x.querySelectorAll("input:not([type=hidden]),select").length;
  return n;
}

// La voz en vista simple: lo de arriba del panel (cabecera, patrón, estilo, seed) más candados y
// los controles principales; lo plegado («grupos») se cuenta y queda tras «Avanzado».
function vozSimple(nodos) {
  const arriba = [], abajo = [];
  for (const x of nodos) {
    if (!x) continue;
    const esEstilo = /estilo/.test((x.dataset && x.dataset.ancla) || "") || (x.querySelector && x.querySelector("[data-ancla*=estilo]"));
    const avanzado = !esEstilo && x.classList && (x.classList.contains("grupos") || (x.tagName === "DETAILS" && x.classList.contains("grupo") && !x.classList.contains("variante-card")));
    (avanzado ? abajo : arriba).push(x);
  }
  const o = motorSel.startsWith("sec") ? cfg.secuencia[parseInt(motorSel.slice(3))] : cfg[motorSel];
  const extra = [candados(o), motorSel.startsWith("sec") && o ? principalesSecuencia(o) : null].filter(Boolean);
  const n = contarAjustes(abajo);
  return [...arriba, ...extra,
    el("button", {type: "button", className: "tb-avanzado", onclick: () => { vistaSimple = false; escribirLocal("motores:simple", "0"); renderMotores(); }},
      [el("span", {textContent: `Avanzado · ${n} ajustes más, con su rango completo`}), el("span", {"aria-hidden": "true", textContent: "▾"})])];
}
