// Yantra · Vivo, armonía, ajustes, controladores y escenas.
// Scripts clásicos en orden: comparten el ámbito global con los demás archivos de js/.
// --- Tocar ---

function renderMutes() {
  const cont = $("mutes"); cont.innerHTML = "";
  for (const [clave, nombre, obj, k] of motores()) {
    cont.append(el("button", {type: "button", className: "mute", "data-motor": clave, "aria-pressed": obj[k] ? "true" : "false",
      onclick: () => { obj[k] = !obj[k]; if (tocarVisible()) renderTocar(); else renderMutes(); if (vista === "motores" || (dosColumnas() && vista === "tocar")) renderMotores(); guardar(); }},
      [el("b", {textContent: nombre}), el("span", {textContent: obj[k] ? "suena" : "apagado"})]));
  }
  pintarMutes();
}

function pintarMutes() {
  const d = ultimoEstado;
  if (!d || !d.motores) return;
  document.querySelectorAll("#mutes .mute").forEach((b) => {
    const real = d.motores[b.dataset.motor];
    if (real === undefined) return;
    const pedido = b.getAttribute("aria-pressed") === "true";
    const cola = d.corriendo && real !== pedido;
    b.classList.toggle("cola", cola);
    b.querySelector("span").textContent = cola ? (pedido ? "entra" : "sale") : pedido ? "suena" : "apagado";
  });
}

// --- Armonía ---

function escalaCircuitTexto(m = cfg.musica) {
  const nombres = TONICAS.map((t) => t[0]);
  const i = nombres.indexOf(String(m.tonica).toUpperCase());
  const [escala, salto] = ESCALA_CIRCUIT[m.escala] || ["Chromatic", 0];
  const tonica = i < 0 ? m.tonica : nombres[(i + salto) % 12];
  return `En la Circuit (botón Scales): tónica ${tonica}, escala ${escala}. Así todo lo que toques queda dentro de la escala del motor`
    + (salto ? " (son las mismas notas, con otra tónica)." : ".");
}

// Armonía. Desde la pestaña: la armonía del tema (la base que siguen las partes sin armonía
// propia). Desde una parte: «Sigue la del tema» (lo que cambies cambia la base) o «Propia».
function escenaDeArmonia() {
  if (!armoniaDesdeParte || parteVista < 0 || !cfg.parte[parteVista]) return -1;
  return cfg.parte[parteVista].escena;
}
function sigueTema(i) { return i >= 0 && cfg.escena[i] && !cfg.escena[i].armonia_propia; }
// La armonía guardada en una escena (la que editas ahora: la que suena, que es la más nueva).
function musicaDeEscena(i) {
  if (edicion && edicion.escena === i) return cfg.musica;
  try { return JSON.parse(cfg.escena[i].datos).musica || {}; } catch (x) { return {}; }
}
function tonoTexto(m) {
  const esc = (ESCALAS.find((e) => e[0] === m.escala) || ["", m.escala || ""])[1];
  return `${m.tonica || ""} ${(esc || "").toLowerCase()}`.trim();
}
function renderArmonia() {
  const caja = $("armonia_caja");
  if (!cfg.armonia_tema) cfg.armonia_tema = Object.assign({}, cfg.musica);
  const ie = escenaDeArmonia();
  const desdeParte = armoniaDesdeParte && parteVista >= 0;
  const propia = desdeParte && ie >= 0 && cfg.escena[ie] && cfg.escena[ie].armonia_propia;
  const base = !propia;   // se edita la armonía del tema
  const m = base ? cfg.armonia_tema : cfg.musica;
  // ¿Lo que suena ahora sigue la armonía del tema? Entonces cambiar la base también lo cambia ya.
  const sonando = cfg.forma ? cfg.forma.escena : -1;
  const reflejar = () => { if (base && (sonando < 0 || sigueTema(sonando) || (desdeParte && ie === sonando))) Object.assign(cfg.musica, cfg.armonia_tema); };
  const ES = {DO: "C", RE: "D", MI: "E", FA: "F", SOL: "G", LA: "A", SI: "B"};
  m.tonica = m.tonica.toUpperCase().replace(/^(DO|RE|MI|FA|SOL|LA|SI)/, (x) => ES[x]);
  const select = (opciones, k) => {
    const s = el("select", {onchange: () => { m[k] = s.value; reflejar(); renderArmonia(); guardar(); }});
    for (const [v, t] of opciones) s.append(el("option", {value: v, textContent: t, selected: v === m[k]}));
    return s;
  };
  const conPropia = cfg.parte.map((p, i) => [p, i]).filter(([p]) => p.escena >= 0 && cfg.escena[p.escena] && cfg.escena[p.escena].armonia_propia);
  const guiada = m.armonia === "guiada";
  const porMotor = (m.conjunto || "motores") === "motores";
  caja.innerHTML = "";
  caja.append(...[
    el("h2", {textContent: desdeParte ? "Armonía de la parte" : "Armonía del tema"}),
    desdeParte && ie >= 0 ? campo("Esta parte", segmentado([["tema", "Sigue la del tema"], ["propia", "Propia"]], propia ? "propia" : "tema", async (v) => {
      try { clearTimeout(temporizador); await api("/api/config", cfg); await api("/api/escena/armonia", {escena: ie, propia: v === "propia"}); await recargar(); renderArmonia(); }
      catch (e) { aviso(e.message, true); } }, 2)) : null,
    ayuda(desdeParte && ie < 0 ? "Esta parte no tiene escena: suena lo que esté sonando."
      : propia ? `Esta parte tiene su propia armonía (${tonoTexto(cfg.musica)}). Si cambias la del tema, esta no se mueve.`
      : desdeParte ? `Usa la armonía del tema (${tonoTexto(cfg.armonia_tema)}): lo que cambies aquí cambia todas las partes que la siguen.`
      : cfg.parte.length ? `La siguen todas las partes sin armonía propia.${conPropia.length ? " Con la suya: " + conPropia.map(([p, i]) => `${i + 1} · ${p.nombre} (${tonoTexto(musicaDeEscena(p.escena))})`).join(", ") + "." : ""}`
      : "La armonía del tema. Las partes que armes la siguen, salvo las que tengan armonía propia."),
    el("div", {className: "campo"}, ["Combinaciones seguras", (() => {
      const pr = cfg.pads || {}, c0 = porMotor && guiada ? Combinaciones.LISTA.find((c) => c.escala === m.escala && c.progresion === pr.progresion && !pr.azar) : null;
      return Combinaciones.menu(c0 ? c0.clave : "", (c) => {
        Object.assign(m, {escala: c.escala, conjunto: "motores", armonia: "guiada"});
        Object.assign(cfg.pads, {progresion: c.progresion, cambia_cada: c.cada, acorde: "quintas", azar: false});
        cfg.bajo.en_armonia = true; cfg.bajo.armonia = "general";
        reflejar(); renderArmonia(); guardar(); aviso(`${c.nombre}: ${c.texto}`); }, "Combinaciones seguras"); })()]),
    ayuda("Escala y acordes que calzan, por carácter: cambia la escala, la progresión de los pads y prende «Bajo en armonía con los sintes». La tónica no cambia. Los pads tienen que estar activos."),
    bloqueConjunto(m, () => { reflejar(); renderArmonia(); guardar(); }),
    campo("Género para todo", segmentado(GENEROS, m.genero, (v) => cambiarGenero(v, base ? {base: true} : {}), 3)),
    ayuda(GENERO_TEXTO[m.genero] + " Pone la escala y los ajustes de este género en todos los motores (lo mismo que sus clips de fábrica)."),
    el("div", {className: "dos"}, [el("label", {className: "campo"}, ["Tónica", select(TONICAS, "tonica")]),
      el("label", {className: "campo"}, ["Escala", select(ESCALAS, "escala")])]),
    ayuda(escalaCircuitTexto(m)),
    bloqueRaiz(m),
    porMotor ? campo("Armonía de cada motor", segmentado([["guiada","Guiada"],["libre","Libre"]], m.armonia, (v) => { m.armonia = v; reflejar(); renderArmonia(); guardar(); }, 2)) : null,
    !porMotor ? null : ayuda(guiada
      ? "Los pads guían: las secuencias, el bajo y el diálogo saben qué acorde suena y cuál viene. Sin pads activos, siguen el acorde de tu nota larga."
      : "Cada motor cuenta sus notas desde su raíz, sin mirar el acorde."),
    porMotor && guiada ? deslizador(m, "tension", "Tensión", 0, 1, 0.05,
      (x) => x === 0 ? "solo notas del acorde" : x < 0.4 ? `pocas notas de paso (${porcentaje(x)})` : x < 0.7 ? `algunas (${porcentaje(x)})` : `muchas (${porcentaje(x)})`) : null,
    porMotor && guiada ? ayuda("En las secuencias, cuántas notas fuera del acorde quedan en los tiempos débiles. En los fuertes siempre cae una nota del acorde.") : null,
    porMotor && guiada ? casilla(m, "anticipar", "Anticipar los cambios de acorde", "La última nota antes del cambio lleva al acorde que viene") : null,
    !porMotor || guiada ? null : casilla(m, "seguir_pads", "Las secuencias siguen al acorde de los pads", "Su nota base sale del acorde que suena"),
    deslizador(m, "desplazamiento", "Pegado ↔ Desplazado", 0, 1, 0.05, desplTexto),
    ayuda("Corre las notas de la llamada, la respuesta y el pulso de los pads. Las secuencias y el bajo no se mueven."),
  ].filter(Boolean));
  // Los deslizadores y casillas cambian `m` y guardan: aquí se refleja en lo que suena antes de enviar.
  caja.oninput = reflejar; caja.onchange = reflejar;
}


// La Circuit solo dispara: su nota larga dice CUÁNDO suena todo; la nota es siempre la tónica
// del tema (sin octava). La octava de cada máquina va en Ajustes → Conexión MIDI.
function bloqueRaiz(m) {
  return ayuda(`La Circuit solo dispara: su nota larga dice cuándo suena todo, pero la nota la pone Yantra: la tónica del tema (${m.tonica}), afinada al estándar de los sintes (Do central = nota 60): el bajo de C2 a B2, las secuencias y el diálogo una octava arriba, alrededor del Do central. Con «Octava 0» cada máquina debería sonar en su registro. Si un patch igual suena muy grave o muy agudo, suena muy grave o muy aguda, ajústala en Ajustes → Conexión MIDI → «Octava por máquina».`);
}

// --- Conjunto armónico: cómo se mueven juntos el bajo, los pads y las secuencias (goa/conjunto.py) ---
let CONJUNTOS = null;   // presets y opciones, de /api/conjuntos
const MAYOR = [0, 2, 4, 5, 7, 9, 11];
const ROMANOS = ["I", "II", "III", "IV", "V", "VI", "VII"];
function nombreGrado(g, escala) {
  const iv = INTERVALOS[escala] || INTERVALOS.frigio;
  const i = ((g % 7) + 7) % 7;
  const semis = iv[i], tercera = (iv[(i + 2) % 7] - iv[i] + 12) % 12;
  const alter = semis < MAYOR[i] ? "♭" : semis > MAYOR[i] ? "♯" : "";
  const r = ROMANOS[i];
  return alter + (tercera === 3 ? r.toLowerCase() : r) + (g < 0 ? "↓" : g > 6 ? "↑" : "");
}
const PAPEL_TXT = {raiz: "Raíz", b2: "♭2", tercera: "Tercera", cuarta: "Cuarta", quinta: "Quinta", sexta: "Sexta", b7: "Séptima",
  octava: "Octava", novena: "Novena", decima: "Décima (tercera alta)", oncena: "Oncena"};
const SIGUE_TXT = {bajo: "Con el bajo", mitad: "La mitad de veces", fijo: "Fija en la tónica", reves: "El camino al revés",
  contra: "Contracanto", propio: "Camino propio"};
const DESFASE_TXT = [[-16, "Un compás antes"], [-4, "Un tiempo antes"], [0, "A tiempo"], [4, "Un tiempo tarde"], [16, "Un compás tarde"]];
const PADS_TXT = {quintas: "Quintas (sin tercera)", sus2: "Sus2 (con ♭2 en frigio)", sus4: "Sus4", triada: "Tríada",
  septima: "Séptima", menor_add9: "Con novena", drone: "Drone en la tónica", mudos: "Mudos (no suenan)"};
function leerVoces(texto) {
  return String(texto || "").split(";").map((t) => { const [papel, sigue, desfase, contrario, extra] = t.split(":");
    return {papel: papel || "raiz", sigue: sigue || "bajo", desfase: parseInt(desfase) || 0, contrario: contrario === "1", extra: extra || ""}; });
}
function textoVoces(vs) { return vs.map((v) => `${v.papel}:${v.sigue}:${v.desfase}:${v.contrario ? 1 : 0}` + (v.extra ? `:${v.extra}` : "")).join(";"); }
function textoConjunto(m) {
  if (!m || !m.conjunto || m.conjunto === "motores") return "";
  if (m.conjunto === "solo_pad") return "solo cambia el pad";
  const camino = String(m.viaje || "0").split(" ").map((g) => nombreGrado(parseInt(g), m.escala)).join(" ");
  return `viaje ${m.viaje_preset ? m.viaje_preset + " · " : ""}${camino}`;
}
function bloqueConjunto(m, cambio) {
  if (!CONJUNTOS) {
    fetch("/api/conjuntos").then((r) => r.json()).then((j) => { CONJUNTOS = j; if (vista === "armonia") renderArmonia(); }).catch(() => {});
  }
  const modo = m.conjunto || "motores";
  const hijos = [
    el("h2", {textContent: "Conjunto", style: "margin-top:4px"}),
    segmentado([["motores", "Cada motor"], ["solo_pad", "Solo cambia el pad"], ["viaje", "Viaje"]], modo,
      (v) => { m.conjunto = v; cambio(); }, 3),
    ayuda(modo === "motores" ? "Cada motor sigue su propio ajuste de armonía (guiada o libre), como siempre."
      : modo === "solo_pad" ? "Los pads siguen su progresión y todo lo demás queda en la raíz de su nota larga: bajo, secuencias, diálogo, texturas y FX."
      : "El bajo conduce: recorre el camino y los pads lo acompañan. Cada secuencia toca su motivo entero desde una nota del acorde, sin que le cambien notas; en contracanto lleva su propio camino, calculado contra el del bajo (notas comunes, movimiento contrario, pasos cortos). Todo queda en la escala, y en las corcheas se corre lo que choca a medio tono."),
  ];
  if (modo === "viaje") {
    const presets = CONJUNTOS ? CONJUNTOS.presets : [];
    for (const seccion of [...new Set(presets.map((p) => p.seccion))]) {
      hijos.push(el("div", {className: "mut", style: "font-size:12px;margin-top:6px", textContent: seccion.toUpperCase()}));
      hijos.push(el("div", {className: "chips", style: "display:flex;flex-wrap:wrap;gap:6px"}, presets.filter((p) => p.seccion === seccion).map((p) =>
        el("button", {type: "button", className: "chip" + (m.viaje_preset === p.nombre ? " activo" : ""), "aria-pressed": m.viaje_preset === p.nombre,
          title: `${p.camino} · sugerido: ${p.estilos}`, textContent: /^\d+$/.test(p.nombre.slice(seccion.length + 1)) ? `${seccion.slice(0, 1)} ${p.nombre.slice(seccion.length + 1)}` : p.nombre,
          onclick: () => { Object.assign(m, {escala: p.escala, viaje: p.viaje, viaje_cada: p.cada, viaje_pads: p.pads, voces: p.voces,
            viaje_cromatico: !!p.cromatico, viaje_preset: p.nombre}); cambio(); }}))));
    }
    const elegido = presets.find((p) => p.nombre === m.viaje_preset);
    hijos.push(ayuda(elegido ? `${elegido.nombre}: ${elegido.camino}. Estilos sugeridos: ${elegido.estilos}.`
      : "Personalizado. Toca un preset para partir de él, o arma el camino abajo."));
    if (elegido && elegido.sugeridos) {
      hijos.push(el("button", {type: "button", textContent: "Usar los estilos sugeridos en las secuencias", onclick: () => {
        elegido.sugeridos.forEach((sg, k) => { if (cfg.secuencia[k]) Object.assign(cfg.secuencia[k], sg); });
        if (elegido.pads_sugeridos) Object.assign(cfg.pads, elegido.pads_sugeridos);
        aviso(`Estilos de ${elegido.nombre} en ${elegido.sugeridos.slice(0, cfg.secuencia.length).map((_, k) => cfg.secuencia[k].nombre).join(" y ")}`);
        cambio(); }}));
    }
    // Camino del bajo
    const grados = String(m.viaje || "0").split(" ").map((g) => parseInt(g) || 0);
    const guardarCamino = () => { m.viaje = grados.join(" "); m.viaje_preset = ""; cambio(); };
    const opciones = [];
    for (let g = -3; g <= 7; g++) opciones.push([g, nombreGrado(g, m.escala)]);
    hijos.push(campo("Camino del bajo", el("div", {className: "camino", style: "display:flex;flex-wrap:wrap;gap:6px;align-items:center"}, [
      ...grados.map((g, k) => { const s = el("select", {"aria-label": `Acorde ${k + 1}`, onchange: () => { grados[k] = parseInt(s.value); guardarCamino(); }});
        for (const [v, t] of opciones) s.append(el("option", {value: v, textContent: t, selected: v === g})); return s; }),
      grados.length < 8 ? el("button", {type: "button", textContent: "+", "aria-label": "Agregar un acorde", onclick: () => { grados.push(0); guardarCamino(); }}) : null,
      grados.length > 1 ? el("button", {type: "button", textContent: "−", "aria-label": "Quitar el último acorde", onclick: () => { grados.pop(); guardarCamino(); }}) : null,
    ].filter(Boolean))));
    const sel = (valor, opcs, fn, etiqueta) => { const s = el("select", {"aria-label": etiqueta, onchange: () => fn(s.value)});
      for (const [v, t] of opcs) s.append(el("option", {value: v, textContent: t, selected: String(v) === String(valor)})); return s; };
    hijos.push(el("div", {className: "dos"}, [
      el("label", {className: "campo"}, ["Cada", sel(m.viaje_cada, [[1, "1 compás"], [2, "2 compases"], [4, "4 compases"], [8, "8 compases"]],
        (v) => { m.viaje_cada = parseInt(v); m.viaje_preset = ""; cambio(); }, "Compases por acorde")]),
      el("label", {className: "campo"}, ["Pads", sel(m.viaje_pads, Object.entries(PADS_TXT), (v) => { m.viaje_pads = v; m.viaje_preset = ""; cambio(); }, "Acorde de los pads")]),
    ]));
    // Cada secuencia
    hijos.push(casilla(m, "viaje_cromatico", "El bajo llega a cada acorde por semitono", "Acercamiento cromático en la última nota antes del cambio"));
    const voces = leerVoces(m.voces);
    cfg.secuencia.forEach((sq, k) => {
      const v = voces[k] || (voces[k] = {papel: "raiz", sigue: "bajo", desfase: 0, contrario: false, extra: ""});
      const poner = (clave, valor) => { v[clave] = valor;
        if (clave === "sigue") v.extra = valor === "contra" ? "0" : valor === "propio" ? "0 1@2" : "";
        for (let j = 0; j < voces.length; j++) voces[j] = voces[j] || {papel: "raiz", sigue: "bajo", desfase: 0, contrario: false, extra: ""};
        m.voces = textoVoces(voces); m.viaje_preset = ""; cambio(); };
      let extraFila = null;
      if (v.sigue === "contra") {
        const r = el("input", {type: "range", min: 0, max: 1, step: 0.1, value: parseFloat(v.extra) || 0, "aria-label": `Secuencia ${sq.nombre}: quieto o melódico`,
          onchange: (e) => poner("extra", String(parseFloat(e.target.value)))});
        extraFila = el("label", {className: "campo"}, [`Quieto ↔ Melódico (${Math.round((parseFloat(v.extra) || 0) * 100)} %)`, r]);
      } else if (v.sigue === "propio") {
        const [gs, cadaTxt] = (v.extra || "0@2").split("@");
        const gp = gs.split(" ").map((g) => parseInt(g) || 0);
        const guardarPropio = (cada) => poner("extra", `${gp.join(" ")}@${cada || cadaTxt || 2}`);
        extraFila = campo("Su camino", el("div", {className: "camino", style: "display:flex;flex-wrap:wrap;gap:6px;align-items:center"}, [
          ...gp.map((g, j) => { const s2 = el("select", {"aria-label": `Secuencia ${sq.nombre}: acorde ${j + 1}`, onchange: () => { gp[j] = parseInt(s2.value); guardarPropio(); }});
            for (const [val, t] of opciones) s2.append(el("option", {value: val, textContent: t, selected: val === g})); return s2; }),
          gp.length < 8 ? el("button", {type: "button", textContent: "+", "aria-label": "Agregar un acorde", onclick: () => { gp.push(0); guardarPropio(); }}) : null,
          gp.length > 1 ? el("button", {type: "button", textContent: "−", "aria-label": "Quitar el último acorde", onclick: () => { gp.pop(); guardarPropio(); }}) : null,
          sel(cadaTxt || 2, [[1, "cada 1"], [2, "cada 2"], [3, "cada 3"], [4, "cada 4"]], (x) => guardarPropio(x), `Secuencia ${sq.nombre}: compases por acorde`),
        ].filter(Boolean)));
      }
      hijos.push(el("div", {className: "voz-conjunto", style: "padding-top:8px;margin-top:6px"}, [
        el("b", {textContent: `Secuencia ${sq.nombre}${sq.activa ? "" : " (no suena)"}`}),
        el("div", {className: "dos"}, [
          el("label", {className: "campo"}, [v.sigue === "contra" ? "Empieza en" : "Desde", sel(v.papel, Object.entries(PAPEL_TXT), (x) => poner("papel", x), `Secuencia ${sq.nombre}: desde qué nota del acorde`)]),
          el("label", {className: "campo"}, ["Sigue", sel(v.sigue, Object.entries(SIGUE_TXT), (x) => poner("sigue", x), `Secuencia ${sq.nombre}: cuándo sigue al bajo`)]),
        ]),
        el("div", {className: "dos"}, [
          el("label", {className: "campo"}, ["Llega", sel(v.desfase, DESFASE_TXT, (x) => poner("desfase", parseInt(x)), `Secuencia ${sq.nombre}: cuándo llega al acorde`)]),
          el("label", {className: "campo", style: "flex-direction:row;align-items:center;gap:8px"}, [
            el("input", {type: "checkbox", checked: v.contrario, onchange: (e) => poner("contrario", e.target.checked)}), "Movimiento contrario"]),
        ]),
        extraFila,
      ].filter(Boolean)));
    });
  }
  return el("div", {className: "conjunto"}, hijos);
}

const ESCALAS_COLOR = [["","La de Música"],["doble_armonica","Doble armónica"],["persa","Persa"],["enigmatica","Enigmática"]];
const COLOR_TEXTO = {
  "": "Toca en la escala de Música, como los demás motores.",
  doble_armonica: "1 ♭2 3 4 5 ♭6 7: oriental y «misteriosa». Sobre frigio dominante cambia solo la séptima.",
  persa: "1 ♭2 3 4 ♭5 ♭6 7: el tritono en vez de la quinta, muy tenso. Pads y bajo siguen en la escala de Música.",
  enigmatica: "1 ♭2 3 ♯4 ♯5 ♭7 7: ambigua y rara, sin quinta. Úsala en una secuencia sola, sobre una base firme.",
};
const INTERVALOS = {frigio: [0,1,3,5,7,8,10], menor_armonica: [0,2,3,5,7,8,11], frigio_dominante: [0,1,4,5,7,8,10],
  menor: [0,2,3,5,7,8,10], hungara_menor: [0,2,3,6,7,8,11], dorico: [0,2,3,5,7,9,10], lidio: [0,2,4,6,7,9,11],
  doble_armonica: [0,1,4,5,7,8,11]};
function notasDe(tonica, escala) {
  const i = TONICAS.findIndex((x) => x[0] === String(tonica).toUpperCase());
  return new Set((INTERVALOS[escala] || []).map((n) => (n + Math.max(i, 0)) % 12));
}

function renderPuente() {
  const caja = $("puente_caja"); caja.innerHTML = "";
  const actual = notasDe(cfg.musica.tonica, cfg.musica.escala);
  caja.append(el("h2", {textContent: "Entre escenas"}),
    ayuda("Al lanzar una escena con otra tonalidad, en los dos compases antes del cambio suena un acorde puente que es de las dos escalas (si no hay ninguno, la dominante de la nueva). Después, la progresión nueva parte en su i. Lo demás se mueve de a poco durante la transición."));
  if (!cfg.escena.length) { caja.append(el("p", {className: "mut", style: "margin:0", textContent: "Todavía no hay escenas (se guardan en Tocar)."})); return; }
  cfg.escena.forEach((e, i) => {
    let m = {};
    try { m = JSON.parse(e.datos).musica || {}; } catch (x) {}
    const comunes = [...notasDe(m.tonica, m.escala)].filter((n) => actual.has(n)).length;
    const misma = m.tonica === cfg.musica.tonica && m.escala === cfg.musica.escala;
    const texto = misma ? "misma tonalidad" : comunes >= 6 ? `muy emparentada (${comunes} de 7 notas)` : comunes >= 5 ? `emparentada (${comunes} de 7)` : `lejana (${comunes} de 7): el puente ayuda, mejor con transición larga`;
    caja.append(el("div", {className: "fila", style: "min-height:36px"}, [
      el("span", {textContent: `${i + 1} · ${e.nombre}`, style: "font-weight:600"}),
      el("span", {className: "mut", style: "text-align:right", textContent: `${m.tonica || "?"} ${((ESCALAS.find((x) => x[0] === m.escala) || ["", ""])[1]).toLowerCase()} · ${texto}`}),
    ]));
  });
}

// --- Ajustes ---

function renderAjustes() {
  const sc = cfg.scatter;
  if (sc) $("scatter_resto").replaceChildren(
    el("div", {className: "dos"}, [el("label", {className: "campo"}, ["Salida", puertoSelect("salida", sc.salida, (v) => { sc.salida = v; guardar(); })]),
      numeroDe(sc, "canal", "Canal de control", 1, 16)]),
    deslizador(sc, "fuerza", "Fuerza de los pads", 1, 127, 1, (v) => String(v)),
    ayuda("Cada parte elige si lo usa y qué pads, en «Apoyo a la subida». En la MC-101: canal de control igual a este y RX Scatter en ON."));
  const cd = $("canal_disparo"); cd.value = cfg.entrada.canal_disparo;
  cd.onchange = () => { cfg.entrada.canal_disparo = Math.max(1, Math.min(16, parseInt(cd.value) || 4)); cd.value = cfg.entrada.canal_disparo; guardar(); };
  const nm = $("nota_maxima"); nm.value = cfg.entrada.nota_maxima;
  nm.onchange = () => { const v = parseInt(nm.value); cfg.entrada.nota_maxima = isNaN(v) ? 4 : Math.max(0, Math.min(64, v)); nm.value = cfg.entrada.nota_maxima; guardar(); };
  $("cambio").replaceChildren(segmentado([["paso","Al tiro"],["compas","En el próximo compás"]], cfg.musica.cambio_de_nota, (v) => { cfg.musica.cambio_de_nota = v; guardar(); }, 2));
  $("adaptacion").replaceChildren(segmentado([["escala","Se quedan en la escala"],["transponer","Se transponen iguales"]], cfg.musica.adaptacion, (v) => { cfg.musica.adaptacion = v; guardar(); }, 2));
  $("entrada_puerto").replaceChildren(puertoSelect("entrada", cfg.entrada.puerto, (v) => { cfg.entrada.puerto = v; guardar(); }));
  renderRuteo();
  const ta = $("thru_activo"); ta.checked = cfg.thru.activo;
  ta.onchange = () => { cfg.thru.activo = ta.checked; guardar(); };
  const tr = $("thru_reloj"); tr.checked = cfg.thru.reloj !== false;
  tr.onchange = () => { cfg.thru.reloj = tr.checked; guardar(); };
  $("thru_salida").replaceChildren(puertoSelect("salida", cfg.thru.salida, (v) => { cfg.thru.salida = v; guardar(); }));
  $("proyecto_nombre").textContent = cfg.app.proyecto || "Sin proyecto";
  $("proyecto_auto").checked = cfg.app.autoguardar !== false;
  renderControl();
  renderTeclado();
  renderBibliotecaAjustes();
}

// --- Teclado de la MicroFreak (goa/teclado.py) ---
function renderTeclado() {
  const t = cfg.teclado;
  const ta = $("teclado_activo"); ta.checked = t.activo;
  ta.onchange = () => { t.activo = ta.checked; guardar(); renderTeclado(); };
  const resto = $("teclado_resto");
  if (!t.activo) { resto.replaceChildren(ayuda("Para tocar en vivo a través del motor con Local Off: el pad que le manda la Circuit no cambia, y el motor le devuelve sus perillas.")); return; }
  resto.replaceChildren(...[
    el("div", {className: "campo"}, ["Puerto", puertoSelect("entrada", t.puerto, (v) => { t.puerto = v; guardar(); })]),
    el("div", {className: "dos"}, [numeroDe(t, "canal", "Canal en que manda (Output chan)", 1, 16), numeroDe(t, "canal_sinte", "Canal en que suena (el del pad)", 1, 16)]),
    el("label", {className: "fila", style: "min-height:44px"}, [el("span", {}, ["Devolverle sus perillas", el("br"), el("span", {className: "mut", textContent: "Con Local Off sus perillas no le cambian el sonido: el motor se las devuelve por USB"})]),
      el("input", {type: "checkbox", checked: t.perillas, onchange: (e) => { t.perillas = e.target.checked; guardar(); }})]),
    el("div", {id: "teclado_diag"}),
    cfg.tocado && cfg.tocado.activo ? null : el("p", {className: "ayuda", style: "color:var(--bad)", textContent: "Las teclas suenan con el Tocado: actívalo en Motores › Tocado."}),
    t.canal === t.canal_sinte ? el("p", {className: "ayuda", style: "color:var(--bad)", textContent: "Los dos canales tienen que ser distintos: si no, lo que el motor le devuelve vuelve a entrar como perillas."}) : null,
    ayuda(`En la MicroFreak (Utility › MIDI): Local Off · Output: USB · Output chan: ${t.canal} · Knob send CCs: On. El eco de MIDI (para la FM-1) queda como está.`),

  ].filter(Boolean));
}
function pintarTeclado(d) {
  const e = $("teclado_estado"); if (!e) return;
  const t = d.teclado;
  const diag = $("teclado_diag");
  if (!cfg || !cfg.teclado.activo) { e.textContent = "Apagado"; e.style.color = ""; return; }
  if (!t || !t.conectado) {
    e.textContent = "No la encuentro: revisa el cable USB"; e.style.color = "var(--bad)";
    if (diag) diag.replaceChildren(ayuda(`Busco un puerto que diga «${cfg.teclado.puerto}». Entradas que ve la Pi: ${(d.entradas || []).join(", ") || "ninguna"}.`));
    return;
  }
  e.style.color = "";
  e.textContent = `Conectada (${t.conectado})` + (t.ultimo ? " · último: " + t.ultimo : "");
  if (!diag) return;
  if (t.otro_canal) {
    diag.replaceChildren(el("p", {className: "ayuda", style: "color:var(--bad)"}, [
      `La MicroFreak manda por el canal ${t.otro_canal}, no por el ${cfg.teclado.canal}. `,
      el("button", {type: "button", className: "prim", textContent: `Usar el canal ${t.otro_canal}`, onclick: () => {
        cfg.teclado.canal = t.otro_canal; guardar(); renderTeclado(); }})]));
  } else if (!t.recibidos) {
    diag.replaceChildren(ayuda("Todavía no llega nada de la MicroFreak: toca una tecla. Si sigue igual, revisa en su Utility › MIDI que Output sea USB (o Both)."));
  } else {
    diag.replaceChildren();
  }
}

// --- nanoKONTROL2 (goa/control.py) ---
// = control.OPCIONES y control.DEFECTO: qué puede mover el fader y la perilla de cada motor.
const OPCIONES_NANO = {
  secuencia: [["densidad", "densidad"], ["mutacion", "mutación"], ["gate", "largo de nota (gate)"], ["swing", "swing"], ["huecos", "huecos (psytrance)"], ["slide", "slide"], ["acentos", "acentos"], ["largas", "notas largas"], ["repeticion", "repetición"], ["filtro_reposo", "filtro en reposo"], ["piano_melancolia", "melancolía (piano)"], ["piano_psy", "psy (piano)"], ["dejavu_valor", "déjà vu (repetir o nuevo)"]],
  pads: [["voces", "voces del acorde"], ["variacion", "variación"], ["rasgueo", "rasgueo"], ["pulso", "pulso"], ["suspensiones", "suspensiones"], ["velocidad", "fuerza"], ["dejavu_valor", "déjà vu (repetir o nuevo)"]],
  bajo: [["densidad", "densidad"], ["filtro_max", "filtro (apertura)"], ["filtro_min", "filtro (cierre)"], ["swing", "swing"], ["slide", "slide"], ["acentos", "acentos"], ["gate", "largo de nota (gate)"], ["evolucion", "evolución"], ["dejavu_valor", "déjà vu (repetir o nuevo)"]],
  dialogo: [["densidad", "densidad"], ["oscuridad", "oscuridad"], ["espacio", "espacio"], ["evolucion", "evolución"]],
  fx: [["filtro_reposo", "filtro en reposo"], ["locura", "locura"], ["caos", "caos"], ["repetir", "repetir"], ["movimiento", "movimiento"]],
  texturas: [["densidad", "densidad"], ["profundidad", "profundidad"], ["largas", "notas largas"], ["registro", "registro"]],
  looper: [["cc74", "filtro (CC 74)"], ["cc71", "resonancia (CC 71)"], ["nivel", "nivel"]],
  obertura: [["densidad_cuerdas", "intensidad (densidad de cuerdas)"], ["viva", "desarrollo (orquestación viva)"], ["humanizar", "humanizar"], ["swing", "swing"], ["nivel_cuerdas", "nivel de cuerdas"], ["nivel_cuernos", "nivel de cuernos"], ["nivel_coro", "nivel del coro"]],
  tocado: [["densidad", "densidad"], ["mutacion", "mutación"], ["gate", "largo de nota (gate)"], ["huecos", "huecos"], ["dejavu_valor", "déjà vu (repetir o nuevo)"]],
  circuit: [["cc74", "filtro maestro (CC 74)"], ["reverb_s1", "reverb Synth 1"], ["reverb_s2", "reverb Synth 2"], ["delay_s1", "delay Synth 1"], ["delay_s2", "delay Synth 2"]],
  circuit_s1: [["cc74", "cutoff Synth 1 (CC 74)"], ["cc71", "resonancia Synth 1 (CC 71)"]],
  circuit_s2: [["cc74", "cutoff Synth 2 (CC 74)"], ["cc71", "resonancia Synth 2 (CC 71)"]]};
const DEFECTO_NANO = {"secuencia": ["densidad", "mutacion"], "pads": ["voces", "variacion"], "bajo": ["densidad", "filtro_max"], "dialogo": ["densidad", "oscuridad"], "fx": ["filtro_reposo", "locura"], "texturas": ["densidad", "profundidad"], "looper": ["cc74", "cc71"], "obertura": ["densidad_cuerdas", "viva"], "tocado": ["densidad", "mutacion"], "circuit": ["cc74", "reverb_s1"], "circuit_s1": ["cc71", "cc74"], "circuit_s2": ["cc71", "cc74"]};
const FABRICA_NANO = ["pads", "bajo", "sec:A", "sec:B", "dialogo", "fx", "texturas", "looper"];
const MOTORES_NANO = [["pads", "Pads"], ["bajo", "Bajo"], ["dialogo", "Diálogo"], ["fx", "FX"], ["texturas", "Texturas"],
  ["looper", "Looper"], ["obertura", "Obertura"], ["tocado", "Tocado"], ["circuit", "Circuit"],
  ["circuit_s1", "Circuit Synth 1 (filtro)"], ["circuit_s2", "Circuit Synth 2 (filtro)"]];
const nanoAbiertos = new Set();   // canales con «Personalizar» abierto

function tipoNano(ref) { return ref && ref.startsWith("sec:") ? "secuencia" : ref; }

function filaCanalNano(c, n) {
  const ref = c["canal" + n] ?? FABRICA_NANO[n - 1];
  const tipo = tipoNano(ref);
  const opciones = OPCIONES_NANO[tipo];
  const existe = !ref.startsWith("sec:") || cfg.secuencia.some((s) => s.nombre === ref.slice(4));
  const motores = [["", "— nada —"], ...cfg.secuencia.map((s) => ["sec:" + s.nombre, "Secuencia " + s.nombre]), ...MOTORES_NANO];
  if (ref.startsWith("sec:") && !existe) motores.push([ref, `Secuencia ${ref.slice(4)} (no existe)`]);
  const sel = el("select", {"aria-label": `Motor del canal ${n}`, onchange: () => {
    c["canal" + n] = sel.value; c["fader" + n] = ""; c["perilla" + n] = ""; guardar(); renderControl(); }},
    motores.map(([v, t]) => el("option", {value: v, textContent: t, selected: v === ref})));
  const elegido = (k, i) => { const v = c[k + n]; return opciones && opciones.some((o) => o[0] === v) ? v : (opciones ? DEFECTO_NANO[tipo][i] : ""); };
  const texto = (k, i) => { const o = opciones && opciones.find((x) => x[0] === elegido(k, i)); return o ? o[1] : ""; };
  const personal = opciones && (c["fader" + n] || c["perilla" + n]);
  const abierto = nanoAbiertos.has(n);
  const elegir = (k, i, etiqueta) => {
    const s = el("select", {"aria-label": `${etiqueta} del canal ${n}`, onchange: () => {
      c[k + n] = s.value === DEFECTO_NANO[tipo][i] ? "" : s.value; guardar(); renderControl(); }},
      opciones.map(([v, t]) => el("option", {value: v, textContent: t + (v === DEFECTO_NANO[tipo][i] ? " (de fábrica)" : ""), selected: v === elegido(k, i)})));
    return el("div", {className: "campo"}, [etiqueta, s]);
  };
  return el("div", {className: "card", style: "padding:10px 12px;margin:0 0 8px"}, [
    el("div", {style: "display:flex;align-items:center;gap:10px"}, [
      el("b", {textContent: String(n), style: "min-width:18px"}), sel]),
    opciones && existe ? el("div", {style: "display:flex;align-items:center;gap:8px;margin-top:6px"}, [
      el("span", {className: "mut", style: "flex:1", textContent: `Fader: ${texto("fader", 0)} · perilla: ${texto("perilla", 1)}${personal ? " · personalizado" : ""}`}),
      el("button", {type: "button", textContent: abierto ? "Listo" : "Personalizar", onclick: () => {
        if (abierto) nanoAbiertos.delete(n); else nanoAbiertos.add(n); renderControl(); }})]) : null,
    opciones && existe && abierto ? el("div", {className: "dos", style: "margin-top:6px"}, [elegir("fader", 0, "Fader"), elegir("perilla", 1, "Perilla")]) : null,
  ]);
}

function renderControl() {
  const c = cfg.control;
  const ca = $("control_activo"); ca.checked = c.activo;
  ca.onchange = () => { c.activo = ca.checked; guardar(); renderControl(); };
  const resto = $("control_resto");
  if (!c.activo) { resto.replaceChildren(ayuda("Ocho canales para ocho motores (fader, perilla, S, M y R) y el transporte para las escenas. Conéctalo por USB a la Pi.")); return; }
  const tabla = el("div", {}, [
    el("h3", {textContent: "Canales", style: "margin:14px 0 6px"}),
    ayuda("Qué motor maneja cada canal del nano, de izquierda a derecha. Cada motor trae su fader y su perilla; con «Personalizar» los cambias en ese canal."),
    ...[1, 2, 3, 4, 5, 6, 7, 8].map((n) => filaCanalNano(c, n)),
    el("button", {type: "button", textContent: "Volver a la asignación de fábrica", onclick: () => {
      for (let n = 1; n <= 8; n++) { c["canal" + n] = FABRICA_NANO[n - 1]; c["fader" + n] = ""; c["perilla" + n] = ""; }
      nanoAbiertos.clear(); guardar(); renderControl(); aviso("Canales del nano como de fábrica"); }}),
  ]);
  resto.replaceChildren(
    el("div", {className: "campo"}, ["Puerto", puertoSelect("entrada", c.puerto, (v) => { c.puerto = v; guardar(); })]),
    el("div", {className: "dos"}, [numeroDe(c, "canal", "Canal MIDI global", 1, 16), numeroDe(c, "subida", "Compases de la subida (REC)", 1, 32)]),
    el("label", {className: "fila", style: "min-height:44px"}, [el("span", {}, ["Prender sus botones", el("br"), el("span", {className: "mut", textContent: "Pide LED Mode = External (botón de abajo)"})]),
      el("input", {type: "checkbox", checked: c.luces, onchange: (e) => { c.luces = e.target.checked; guardar(); }})]),
    c.luces ? el("button", {type: "button", textContent: "Poner LED Mode = External en el nano", onclick: async (ev) => {
      const b = ev.target; b.disabled = true; b.textContent = "Escribiendo en el nano…";
      try { await enviarPendiente(); await api("/api/control/led", {}); aviso("Listo: el nano quedó con LED Mode = External"); }
      catch (e) { aviso(e.message, true); }
      b.disabled = false; b.textContent = "Poner LED Mode = External en el nano"; }}) : null,
    c.luces ? ayuda("Sin el Kontrol Editor de Korg: le escribe al nano su escena de fábrica con LED Mode = External y la deja guardada (sobrevive al apagarlo). Si le habías cambiado números de CC, vuelven a los de fábrica, que son los que usa Yantra. Solo hace falta una vez.") : null,
    tabla,
    ayuda("S: solo (otra vez y vuelven los demás) · M: prende o apaga el motor · R: seed nueva (en el looper, el loop siguiente)."),
    ayuda("◀ TRACK ▶ elige escena · PLAY la lanza · STOP vuelve a la de antes · SET guarda lo que suena como escena nueva · ◀ MARKER ▶ energía −/+ · CYCLE piloto · REW deshacer · REC subida."),
    ayuda("Faders y perillas recogen el valor: no cambian nada hasta que pasan por donde está el motor (así nada salta, tampoco después de cambiar de escena). Modo CC: al prenderlo, mantén SET + CYCLE."),
  );
}
function pintarControl(d) {
  const e = $("control_estado"); if (!e) return;
  const c = d.control;
  if (!cfg || !cfg.control.activo) { e.textContent = "Apagado"; return; }
  if (!c || !c.conectado) { e.textContent = "No lo encuentro: revisa el cable USB"; e.style.color = "var(--bad)"; return; }
  e.style.color = "";
  const partes = ["Conectado"];
  if (c.solo) partes.push("solo: " + c.solo);
  if (c.ultimo) partes.push("último: " + c.ultimo);
  e.textContent = partes.join(" · ");
}

function render() { sinSaltos(renderAhora); }
function renderAhora() {
  renderTocar();
  renderMotores();
  renderArmonia();
  renderPuente();
  renderCancion();
  renderAjustes();
  if (typeof renderIdeas === "function") renderIdeas();
}

const modoCancion = () => !!(cfg.cancion && cfg.cancion.activa && cfg.parte && cfg.parte.length);
function renderTocar() {
  const conCancion = modoCancion();
  ahoraFirma = "";
  $("tocar_escenas").replaceChildren(...(conCancion ? [bloqueAhora(),
    recordar(el("details", {className: "grupo"}, [el("summary", {}, [el("span", {className: "cab"}, [el("b", {textContent: "Escenas sueltas"}),
      el("span", {textContent: "lanzar una escena a mano (sale del orden del tema)"})])]), el("div", {className: "cuerpo"}, [bloqueEscenas()])]), "g-vivo-escenas", false)]
    : [bloqueEscenas()]));
  const caja = $("tocar_extra"); caja.innerHTML = "";
  caja.append(...[bloqueEnergia(), conCancion ? null : bloqueSubida(), bloqueFrases(), conCancion ? null : bloquePiloto()].filter(Boolean));
  $("tocar_forma").replaceChildren(bloqueForma());
  tarjetaDelayVivo();
  tarjetaFxSinteVivo();
  renderMutes();
  if (ultimoEstado) pintarTocar(ultimoEstado);
}

// --- Vivo con el tema: qué suena, qué viene y qué hacer después ---
let ahoraFirma = "";
function bloqueAhora() {
  const caja = el("div", {id: "ahora", style: "display:flex;flex-direction:column;gap:14px"});
  pintarAhoraCaja(caja, ultimoEstado && ultimoEstado.cancion);
  return caja;
}
function pedirCancion(datos, mensaje) {
  return (async () => { try { await api("/api/cancion", datos); aviso(mensaje); estado(); } catch (e) { aviso(e.message, true); } })();
}
function pedirSubidaFinal(n) {
  return (async () => { try { await api("/api/subida", {compases: n, final: true}); aviso(`Subida en los últimos ${n} compases de la parte`); estado(); } catch (e) { aviso(e.message, true); } })();
}
function irAOtraParte() {
  let d;
  d = hoja("Ir a otra parte", "Entra en el próximo compás y el tema sigue desde ahí.", [
    el("div", {className: "motores-lista", style: "max-height:60vh;overflow:auto;margin-bottom:12px"}, cfg.parte.flatMap((p, j) =>
      loopMarcado() && (j < loopMarcado()[0] || j > loopMarcado()[1]) ? [] : el("button", {type: "button", onclick: () => { d.close(); pedirCancion({saltar: j}, `${p.nombre} en el próximo compás`); }}, [
        el("span", {className: "punto" + (ultimoEstado && ultimoEstado.cancion && ultimoEstado.cancion.parte === j ? " si" : "")}),
        el("span", {style: "flex:1;min-width:0"}, [p.nombre, el("br"), el("span", {className: "mut", style: "font-size:12px", textContent: `${p.compases} compases · ${p.entrada === "golpe" ? "de golpe" : "suave"}`})]),
        el("span", {className: "mut", textContent: "›"})]))),
    el("div", {className: "acciones"}, [el("button", {type: "button", className: "ancho", textContent: "Cancelar", onclick: () => d.close()})]),
  ]);
}
function pintarAhoraCaja(caja, c) {
  const sonando = c && c.parte !== null && c.parte !== undefined;
  const firma = sonando ? `${c.parte}|${c.siguiente}|${c.largo}|${c.pedida}` : `quieto|${c && c.pedida}`;
  if (firma === ahoraFirma && caja.childElementCount) {
    if (sonando) {
      $("ahora_compas").textContent = `${c.compas} / ${c.largo}`;
      const faltan = c.largo - c.compas + 1;
      const sig = cfg.parte[c.siguiente];
      $("ahora_sigue").textContent = c.pedida !== null && c.pedida !== undefined ? `Pediste ${cfg.parte[c.pedida].nombre}: entra en el próximo compás`
        : sig ? `Sigue: ${sig.nombre} en ${faltan} compás${faltan === 1 ? "" : "es"} · ${sig.entrada === "golpe" ? "de golpe" : "suave"}` : "Es la última parte";
      const inicio = cfg.parte.slice(0, c.parte).reduce((n, p) => n + p.compases, 0);
      document.querySelectorAll("#ahora_mapa i").forEach((x, k) => {
        x.classList.toggle("hecho", k < c.parte); x.classList.toggle("actual", k === c.parte); });
      $("ahora_tiempo").textContent = `${duracionTexto(inicio + c.compas - 1, bpmCancion())} / ${duracionTexto(c.total, bpmCancion())}`;
    }
    return;
  }
  ahoraFirma = firma;
  const mapa = el("div", {className: "cbarra", id: "ahora_mapa", style: "height:12px"}, cfg.parte.map((p) => el("i", {style: `flex:${p.compases} 1 0`, title: p.nombre})));
  if (!sonando) {
    const primera = c && c.pedida !== null && c.pedida !== undefined ? cfg.parte[c.pedida] : cfg.parte[0];
    caja.replaceChildren(el("div", {className: "energia"}, [
      el("span", {className: "mut", style: "font-size:12px;letter-spacing:.06em", textContent: "TEMA · " + (cfg.cancion.nombre || "")}),
      mapa,
      el("b", {style: "font-size:20px", textContent: "Dale Play en la Circuit"}),
      el("span", {className: "mut", textContent: `Parte en ${primera ? primera.nombre : "la primera parte"}, en el uno.`}),
    ]));
    return;
  }
  const p = cfg.parte[c.parte] || {nombre: "?"};
  const sig = cfg.parte[c.siguiente];
  const accion = (titulo, sub, fn, prim) => el("button", {type: "button", className: "vivo-accion" + (prim ? " prim" : ""), onclick: fn}, [
    el("b", {textContent: titulo}), el("span", {textContent: sub})]);
  caja.replaceChildren(
    el("div", {className: "energia ahora"}, [
      el("div", {className: "fila"}, [el("span", {className: "mut", style: "font-size:12px;letter-spacing:.06em", textContent: "AHORA"}),
        el("span", {className: "mut", id: "ahora_tiempo", style: "font-size:12px"})]),
      mapa,
      el("div", {className: "fila", style: "align-items:baseline"}, [
        el("b", {style: "font-size:24px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap", textContent: p.nombre}),
        el("span", {className: "n", id: "ahora_compas", style: "font-size:22px"})]),
      el("span", {className: "mut", id: "ahora_sigue"}),
    ]),
    el("div", {style: "display:flex;flex-direction:column;gap:8px"}, [
      h3(`Después de ${p.nombre}`),
      el("div", {className: "vivo-acciones"}, [
        accion("Quedarse 16 más", sig ? `${sig.nombre} espera` : "la parte sigue", () => pedirCancion({quedarse: 16}, `${p.nombre} sigue 16 compases más`)),
        sig ? accion(`${sig.nombre} ya`, "en el próximo compás", () => pedirCancion({saltar: c.siguiente}, `${sig.nombre} en el próximo compás`), true) : null,
      ].filter(Boolean)),
      el("button", {type: "button", textContent: "Ir a otra parte…", onclick: irAOtraParte}),
    ]),
    el("div", {className: "energia"}, [
      el("div", {className: "fila"}, [
        el("div", {style: "display:flex;flex-direction:column;gap:2px;min-width:0"}, [
          el("span", {style: "font-size:13px;font-weight:650;color:var(--txt2)", textContent: sig ? `Subida hacia ${sig.nombre}` : "Subida"}),
          el("span", {className: "mut", id: "subida_linea", style: "font-size:12px", textContent: "Riser, filtros y redobles hasta el drop"})]),
      ]),
      el("div", {className: "chips", role: "group", "aria-label": "Subida al final de la parte"}, [
        ...[4, 8, 16].map((n) => el("button", {type: "button", textContent: `últimos ${n}`, style: "flex:1", onclick: () => pedirSubidaFinal(n)})),
        el("button", {type: "button", textContent: "✕", "aria-label": "Cancelar la subida", id: "subida_cancelar", style: "display:none",
          onclick: async () => { try { await api("/api/subida", {compases: 0}); aviso("La subida para en el próximo compás"); estado(); } catch (e) { aviso(e.message, true); } }}),
      ]),
      el("div", {className: "cbarra", id: "subida_barra", style: "display:none"}, [el("i", {style: "flex:0;background:var(--acc)"}), el("i", {style: "flex:1"})]),
    ]),
  );
  pintarAhoraCaja(caja, c);   // completa compás, mapa y «sigue»
}

// --- Escenas ---

let editarEscenas = false;

function resumenEscena(e) {
  let d = {};
  try { d = JSON.parse(e.datos); } catch (x) {}
  const suenan = [];
  if ((d.pads || {}).activo) suenan.push("pads");
  if ((d.bajo || {}).activo) suenan.push("bajo");
  for (const s of d.secuencia || []) if (s.activa) suenan.push(s.nombre);
  if ((d.dialogo || {}).activo) suenan.push("diálogo");
  if ((d.fx || {}).activo) suenan.push("FX");
  const m = d.musica || {};
  return `${nombreGenero(m.genero || "")} · ${m.tonica || ""} ${((ESCALAS.find((x) => x[0] === m.escala) || ["", ""])[1]).toLowerCase()} · ${suenan.join(", ") || "silencio"}`;
}

function bloqueEscenas() {
  const f = cfg.forma;
  const grilla = el("div", {className: "escenas", id: "escenas"});
  cfg.escena.forEach((e, i) => {
    const barra = el("i", {style: `width:${Math.round(e.energia * 100)}%`});
    const boton = el("button", {type: "button", className: "escena", "data-escena": i, onclick: () => editarEscenas ? null : lanzarEscena(i)}, [
      el("span", {className: "t"}, [el("span", {textContent: `${i + 1} · ${e.nombre}`}), el("span", {className: "e"})]),
      el("span", {className: "d", textContent: resumenEscena(e)}),
      el("span", {className: "barra"}, [barra]),
    ]);
    if (editarEscenas) {
      grilla.append(el("div", {style: "display:flex;flex-direction:column;gap:4px;min-width:0"}, [boton,
        el("button", {type: "button", textContent: "Editar", style: "font-size:12px;padding:0 6px", onclick: async () => { editarEscenas = false; await entrarEdicion({escena: i}); abrirParte(-1); }}),
        el("div", {className: "dos", style: "gap:4px"}, [
          el("button", {type: "button", textContent: "Guardar aquí", style: "font-size:12px;padding:0 6px", onclick: () => guardarEscena(i)}),
          el("button", {type: "button", textContent: "Borrar", style: "font-size:12px;padding:0 6px;color:var(--bad)", onclick: () => borrarEscena(i)}),
        ])]));
    } else grilla.append(boton);
  });
  if (cfg.escena.length < 16) {
    grilla.append(el("button", {type: "button", className: "escena nueva", onclick: () => guardarEscena(null)}, ["+ Guardar lo que suena"]));
  }
  const chips = el("div", {className: "chips", role: "group", "aria-label": "Compases de transición"});
  for (const n of [1, 4, 8, 16]) chips.append(el("button", {type: "button", textContent: n === 1 ? "al compás" : String(n), "aria-pressed": f.transicion === n ? "true" : "false",
    onclick: () => { f.transicion = n; renderTocar(); guardar(); }}));
  return el("div", {style: "display:flex;flex-direction:column;gap:8px"}, [
    el("div", {className: "fila"}, [h3("Escenas"), cfg.escena.length ? el("button", {type: "button", textContent: editarEscenas ? "Listo" : "Editar",
      style: "min-height:32px;padding:0 12px;font-size:12px", onclick: () => { editarEscenas = !editarEscenas; renderTocar(); }}) : null]),
    grilla,
    el("div", {className: "fila"}, [el("span", {className: "mut", textContent: "Transición (compases)"}), chips]),
    cfg.escena.length ? null : ayuda("Una escena guarda cómo suena todo ahora (géneros, estilos, variantes, qué motores suenan y la energía). Al lanzarla, el motor llega a ella de a poco, sin cortar."),
  ]);
}

async function lanzarEscena(i) {
  try {
    await cuidarSueltos();
    clearTimeout(temporizador); await api("/api/config", cfg);
    await api("/api/escena/lanzar", {indice: i}); await recargar(); estado();
    aviso(cfg.forma.transicion > 1 ? `Hacia ${cfg.escena[i].nombre} en ${cfg.forma.transicion} compases` : `${cfg.escena[i].nombre} en el próximo compás`);
  } catch (e) { aviso(e.message, true); }
}

async function guardarEscena(i) {
  const actual = i === null ? `Escena ${cfg.escena.length + 1}` : cfg.escena[i].nombre;
  const nombre = prompt(i === null ? "Nombre de la escena" : "Guardar lo que suena ahora en esta escena. Nombre:", actual);
  if (nombre === null) return;
  try {
    clearTimeout(temporizador); await api("/api/config", cfg);
    await api("/api/escena/guardar", i === null ? {nombre} : {nombre, indice: i}); await recargar(); aviso("Escena guardada");
    if (i === null) cambiosSueltos = false;
  } catch (e) { aviso(e.message, true); }
}

async function borrarEscena(i) {
  const f = fotoPartes(), nombre = cfg.escena[i].nombre;
  try { await api("/api/escena/borrar", {indice: i}); await recargar(); avisoDeshacer(`Escena ${nombre} borrada`, () => volverPartes(f)); } catch (e) { aviso(e.message, true); }
}


// Octava por máquina (ruteo.octavas «FM-1@4:1;CH345@3:-1»): una fila por salida y canal que
// usan los motores melódicos, con el nombre de la máquina real según el ruteo.
function leerOctavas(t) {
  const m = {};
  String(t || "").split(";").forEach((x) => { const r = x.match(/^(.+)@(\d+):(-?\d+)$/); if (r && +r[3]) m[`${r[1]}@${r[2]}`] = +r[3]; });
  return m;
}
function renderOctavas() {
  const r = cfg.ruteo, cont = $("ruteo_octavas");
  if (!cont) return;
  const usos = {};
  const anotar = (sec, quien) => { if (!sec || !sec.salida || !sec.canal) return; const k = `${sec.salida}@${sec.canal}`; (usos[k] = usos[k] || []).push(quien); };
  (cfg.secuencia || []).forEach((sq) => anotar(sq, `Secuencia ${sq.nombre}`));
  [["bajo", "Bajo"], ["pads", "Pads"], ["llamada", "Llamada"], ["respuesta", "Respuesta"], ["tocado", "Tocado"], ["fx", "FX"], ["texturas", "Texturas"]]
    .forEach(([k, n]) => anotar(cfg[k], n));
  const mf = (r.microfreak_canales || "").split(",").map((x) => parseInt(x)).filter((x) => x);
  const maquina = (salida, canal) => (r.modo === "usb" && salida === r.dongle ? (mf.includes(canal) ? "MicroFreak" : "MC-101") : salida);
  const oct = leerOctavas(r.octavas);
  const filas = Object.keys(usos).sort().map((k) => {
    const [salida, canal] = [k.slice(0, k.lastIndexOf("@")), +k.slice(k.lastIndexOf("@") + 1)];
    return el("div", {}, [
      el("span", {}, [`${maquina(salida, canal)} · canal ${canal}`, el("br"), el("span", {className: "mut", style: "font-size:12px", textContent: usos[k].join(", ")})]),
      segmentado([["-2", "−2"], ["-1", "−1"], ["0", "0"], ["1", "+1"], ["2", "+2"]], String(oct[k] || 0), (v) => {
        const m = leerOctavas(r.octavas); if (+v) m[k] = +v; else delete m[k];
        r.octavas = Object.entries(m).map(([kk, n]) => `${kk}:${n}`).join(";"); guardar(); renderOctavas();
      }, 5),
    ]);
  });
  cont.replaceChildren(...(filas.length ? filas : [el("span", {className: "mut", textContent: "Ningún motor melódico con salida"})]));
}

// La TD-3 (goa/td3.py): por qué puerto y canal va, y dejarla lista desde aquí.
function renderTd3() {
  const c = $("td3_panel"); if (!c) return;
  const t = cfg.td3 || (cfg.td3 = {activo: false, salida: "TD-3", canal: 1, acento_desde: 110}), cambia = (k, v) => { t[k] = v; guardar(); renderRuteo(); };
  const manda = async (que, listo) => { try { await api("/api/td3", {[que]: true}); aviso(listo); } catch (e) { aviso(e.message, true); } };
  const on = el("input", {type: "checkbox", className: "switch", id: "td3_activo", checked: t.activo, "aria-label": "Usar la TD-3", onchange: () => cambia("activo", on.checked)});
  const canal = el("input", {type: "number", id: "td3_canal", min: 1, max: 16, value: t.canal, onchange: () => cambia("canal", Math.max(1, Math.min(16, parseInt(canal.value) || 1)))});
  const desde = el("input", {type: "number", id: "td3_acento", min: 1, max: 127, value: t.acento_desde, onchange: () => cambia("acento_desde", Math.max(1, Math.min(127, parseInt(desde.value) || 110)))});
  const corta = el("input", {type: "checkbox", className: "switch", id: "td3_corta", checked: t.corta !== false, "aria-label": "Notas cortas", onchange: () => cambia("corta", corta.checked)});
  const cable = t.salida === (cfg.ruteo || {}).dongle;
  c.replaceChildren(el("label", {className: "fila", style: "min-height:44px"}, [el("span", {textContent: "Usar la TD-3"}), on]), ...(t.activo ? [
    el("div", {className: "campo"}, ["Puerto (USB, o el dongle si va por cable)", puertoSelect("salida", t.salida, (v) => cambia("salida", v))]),
    el("label", {className: "campo"}, ["Canal", canal]),
    el("label", {className: "campo"}, ["Acentúa desde esta fuerza", desde]),
    el("label", {className: "fila", style: "min-height:44px"}, [el("span", {textContent: "Notas cortas, como su secuenciador (más ataque)"}), corta]),
    el("div", {className: "dos"}, [el("button", {type: "button", id: "td3_probar", textContent: "Probar", onclick: () => manda("probar", "¿Se oyó un slide de octava y dos acentos?")}),
      el("button", {type: "button", id: "td3_preparar", textContent: "Dejarla lista", disabled: cable, onclick: () => manda("preparar", "Ajustes enviados a la TD-3")})]),
    el("span", {className: "mut", textContent: cable ? "Por el dongle los ajustes se ponen en SynthTribe: Key Priority Last, Multi-Trigger Off, Accent 96, Clock Internal."
      : "«Dejarla lista» guarda en la TD-3: este canal, prioridad Last, Multi-Trigger apagado, acento 96, sin transponer y reloj interno."})] : []));
}

// Ruteo de la cadena (goa/ruteo.py): por el dongle, como siempre, o por USB, repartiendo lo
// que va al dongle por canal (MicroFreak sus canales, el resto la MC-101).
function renderRuteo() {
  const r = cfg.ruteo || (cfg.ruteo = {modo: "dongle", dongle: "CH345", entrada_usb: "Circuit Tracks", mc101: "MC-101", microfreak: "MicroFreak", microfreak_canales: "3", octavas: ""});
  const usb = r.modo === "usb";
  $("ruteo_modo").replaceChildren(segmentado([["dongle", "Dongle (cable)"], ["usb", "USB"]], r.modo, (v) => { r.modo = v; guardar(); renderRuteo(); }, 2));
  $("ruteo_texto").textContent = usb
    ? `Lo que apunta a «${r.dongle}» se reparte por canal: canales ${r.microfreak_canales || "—"} a la MicroFreak, el resto a la MC-101, cada una por su USB. Yantra escucha a la Circuit por USB. El reenvío (si está prendido) va igual por USB; su reloj y Start/Stop, a la MC-101.`
    : `Como siempre: lo que apunta a «${r.dongle}» sale por el dongle (Circuit → dongle → MicroFreak → thru → MC-101).`;
  $("ruteo_usb").style.display = usb ? "flex" : "none";
  $("entrada_campo").style.display = usb ? "none" : "";
  $("ruteo_dongle").replaceChildren(puertoSelect("salida", r.dongle, (v) => { r.dongle = v; guardar(); renderRuteo(); }));
  renderOctavas();
  renderTd3();
  if (usb) {
    $("ruteo_entrada").replaceChildren(puertoSelect("entrada", r.entrada_usb, (v) => { r.entrada_usb = v; guardar(); }));
    $("ruteo_mc101").replaceChildren(puertoSelect("salida", r.mc101, (v) => { r.mc101 = v; guardar(); }));
    $("ruteo_microfreak").replaceChildren(puertoSelect("salida", r.microfreak, (v) => { r.microfreak = v; guardar(); }));
    const mf = $("ruteo_mf_canales"); mf.value = r.microfreak_canales;
    mf.onchange = () => { r.microfreak_canales = mf.value.replace(/[^0-9,\s]/g, "").trim(); mf.value = r.microfreak_canales; guardar(); renderRuteo(); };
  }
}
