// --- Ideas: buscar, comparar, desarrollar y guardar ideas de las secuencias, en un solo lugar ---
// Usa los mismos bloques que la tarjeta Variante de cada secuencia (A/B, perfiles, desarrollo) y la
// misma memoria del teléfono: lo que encuentras aquí aparece allá y al revés.

let ideasSel = parseInt(leerLocal("ideas_sec", "0"), 10) || 0;

function abrirIdeas(i) {
  ideasSel = i; escribirLocal("ideas_sec", String(i));
  mostrar("ideas"); renderIdeas();
}

function tarjetaIdeas(titulo, sub, hijos) {
  return el("div", {className: "card", "data-ancla": "ideas-" + titulo}, [
    el("h2", {textContent: titulo}), sub ? el("p", {className: "mut", style: "margin:-4px 0 10px", textContent: sub}) : null,
    el("div", {style: "display:flex;flex-direction:column;gap:12px"}, hijos.filter(Boolean)),
  ].filter(Boolean));
}

function renderIdeas() { sinSaltos(renderIdeasAhora); }
function renderIdeasAhora() {
  const caja = $("ideas_caja");
  if (!caja || !cfg) return;
  const secs = cfg.secuencia || [];
  if (!secs.length) {
    caja.replaceChildren(tarjetaIdeas("Ideas", "Todavía no hay secuencias: agrega una en Tema → una parte → Motores.", []));
    return;
  }
  if (ideasSel >= secs.length) ideasSel = 0;
  const s = secs[ideasSel];
  const clave = `sec-${s.nombre}`;   // la misma que la tarjeta Variante de la secuencia
  const editar = el("button", {type: "button", textContent: "Editar la secuencia ›",
    onclick: () => { motorSel = `sec${ideasSel}`; mostrar("motores"); renderMotores(); }});
  const que = tarjetaIdeas("Qué", "La secuencia que exploras (suena mientras buscas).", [
    segmentado(secs.map((x, i) => [String(i), `${x.nombre}`, `${nombreEstilo(x.estilo)}${x.activa ? "" : " · muda"}`]), String(ideasSel),
      (v) => { ideasSel = parseInt(v, 10); escribirLocal("ideas_sec", v); renderIdeas(); }, Math.min(secs.length, 4)),
    editar,
  ]);
  if (s.estilo === "roll" || !PERFILES_APP || !PERFILES_APP.length) {
    caja.replaceChildren(que, tarjetaIdeas("Step sequencer", "Esta secuencia no depende de la seed: sus notas las escribes en el editor.", [
      el("button", {type: "button", textContent: "Abrir el editor", onclick: () => { motorSel = `sec${ideasSel}`; mostrar("motores"); renderMotores(); }})]));
    return;
  }
  const {buscador, fila} = perfilBuscador(clave);
  const buscar = tarjetaIdeas("Buscar", `Suena la seed ${s.seed}. «Otra» trae otra; con un perfil, una que le quede a esa parte del tema.`, [
    fila,
    varianteAB(s, clave, buscador),
    typeof s.ancla === "string" ? casillasAncla(s) : null,
  ]);
  const desarrollo = tarjetaIdeas("Desarrollar", "La misma idea (esta seed) en las cinco secciones del tema.", [bloqueDesarrollo(s, clave, ideasSel)]);
  const m = clipsDeSecuencia(ideasSel, s);
  const guardado = tarjetaIdeas("Guardado", "Los clips de las secuencias: tócalo para lanzarlo en esta secuencia.", [cajaClips(m)]);
  caja.replaceChildren(que, buscar, desarrollo, guardado);
}
