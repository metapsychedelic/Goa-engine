// Modulación: el panel de LFO y matriz (fuentes × destinos) que usan la pista en el Estudio y cada instrumento de una
// escena en el Taller. Solo dibuja y cambia `m` = {maquina, filas}; lo que suena lo calcula goa/modulacion.py.
const Modula = (() => {
const FRACCION = {0.0625: "1/16 comp", 0.125: "1/8 comp", 0.25: "1/4 comp", 0.5: "1/2 comp"};
const MAX = 8, RAMPA = [...Array(16).keys()].map((i) => Math.round(i / 15 * 10) * 10);
function el(tag, props = {}, hijos = []) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "style" && typeof v === "object") Object.assign(n.style, v);
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (k in n && k !== "list") n[k] = v;
    else n.setAttribute(k, v);
  }
  for (const h of [].concat(hijos)) if (h != null) n.append(h);
  return n;
}
// Dibujito de lo que hace la fila (aproximado: la misma cuenta que el Estudio, sobre un tramo corto).
function curvaMod(f) {
  const W = 340, H = 34, N = 170, seudo = (k) => { const x = Math.sin(k * 127.1 + (f.semilla || 1) * 311.7) * 43758.5453; return (x - Math.floor(x)) * 2 - 1; };
  const k = f.cantidad / 100, vel = [127, 90, 110, 70, 120, 85, 100, 60];
  const peri = f.ritmo === "paso" ? Math.max(1, f.division * 6) : Math.max(1, f.compases * 96), vueltas = (i) => i / N * 96 / peri;
  let v;
  if (f.fuente === "lfo") {
    const ond = (x) => { const u = ((x % 1) + 1) % 1; return f.forma === "seno" ? Math.sin(2 * Math.PI * u) : f.forma === "triangulo" ? 1 - 4 * Math.abs(((u + 0.25) % 1) - 0.5)
      : f.forma === "diente" ? 2 * u - 1 : f.forma === "cuadrada" ? (u < 0.5 ? 1 : -1) : seudo(Math.floor(x)); };
    const tramo = f.ritmo === "paso" ? 1 : 2;
    v = (i) => f.centro + k * 63.5 * ond(f.ritmo === "paso" ? vueltas(i) : i / N * tramo + (f.fase || 0));
  } else if (f.fuente === "deriva") {
    const ds = (x) => { const a = Math.floor(x), u = x - a, w = u * u * (3 - 2 * u); return seudo(a) + (seudo(a + 1) - seudo(a)) * w; };
    v = (i) => f.centro + k * 63.5 * ds(f.ritmo === "paso" ? vueltas(i) : i / N * 3 + (f.fase || 0));
  } else if (f.fuente === "pasos") {
    v = (i) => f.centro + k * 127 * ((f.pasos || [])[Math.floor(i / N * 16)] || 0) / 100;
  } else if (f.fuente === "dibujo") {
    v = (i) => { const x = i / N * 15, a = Math.min(14, Math.floor(x)), u = x - a, w = f.curva === "suave" ? u * u * (3 - 2 * u) : u, ps = f.pasos || [];
      return f.centro + k * 127 * ((ps[a] || 0) + ((ps[a + 1] || 0) - (ps[a] || 0)) * w) / 100; };
  } else if (f.fuente === "parte") {
    v = (i) => { const u = i / N, w = f.curva === "suave" ? u * u * (3 - 2 * u) : u; return f.centro + k * 127 * w; };
  } else if (f.fuente === "bombo") {
    const tau = Math.max(1, f.caida * 6 / 2.3);
    v = (i) => { const t = i / N * 96, dt = t - Math.floor(t / 24) * 24; return f.centro - k * 127 * 0.95 * Math.exp(-dt / tau); };
  } else {
    const tau = Math.max(1, f.caida * 6 / 2.3), paso = f.fuente === "nota" ? 24 : 12;
    v = (i) => { const t = i / N * 96, n = Math.floor(t / paso), dt = t - n * paso;
      return f.centro + (f.fuente === "nota" ? k * 127 * Math.exp(-dt / tau) : f.fuente === "velocidad" ? k * vel[n % 8] : k * 63.5 * seudo(n)); };
  }
  let d = "";
  for (let i = 0; i <= N; i++) d += `${i ? "L" : "M"}${(i / N * W).toFixed(1)} ${(H - 2 - Math.max(0, Math.min(127, v(i))) / 127 * (H - 4)).toFixed(1)}`;
  return el("div", {className: "mod-curva", innerHTML: `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" role="img" aria-label="Forma de la modulación"><path d="${d}" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>`});
}

const FUENTES_MOD = {lfo: "LFO", deriva: "Deriva (azar suave)", nota: "Golpe por nota", pasos: "Fila de pasos (un compás)", dibujo: "Dibujo (16 puntos)", parte: "Barrido por parte",
  bombo: "Bombea con el bombo", velocidad: "Velocidad", azar: "Azar por nota"};
const FORMAS_MOD = {seno: "Seno", triangulo: "Triángulo", diente: "Diente", cuadrada: "Cuadrada", azar: "Azar"};
const DIV_MOD = {0.5: "1/32", 1: "1/16", 1.5: "1/16 con puntillo", 2: "1/8", 3: "3/16", 4: "1/4", 6: "3/8", 8: "1/2", 12: "3/4", 16: "1 compás"};

const VISTA_MOD = {};
function matrizMod(m, maq, nueva, ctx, nombres) {
  const dest = maq.destinos, {cambio, aviso} = ctx;
  if (!dest.length) return el("div", {className: "antes", textContent: "Esta máquina no tiene destinos fijos: usa la lista."});
  const fuentes = Object.entries(nombres);
  const buscar = (fu, cc) => m.filas.findIndex((f) => f.fuente === fu && f.cc === cc);
  const celda = (fu, cc) => {
    const i = buscar(fu, cc), v = i >= 0 ? m.filas[i].cantidad : 0;
    const fondo = v > 0 ? `rgba(55,138,221,${0.15 + Math.abs(v) / 140})` : v < 0 ? `rgba(226,75,74,${0.15 + Math.abs(v) / 140})` : "transparent";
    return el("td", {style: {background: fondo, padding: "0"}}, [el("input", {type: "number", min: -100, max: 100, step: 5, value: v, "aria-label": `${FUENTES_MOD[fu]} a ${cc}`,
      title: "Cantidad (−100 a 100). 0 quita la modulación. Las demás opciones están en la lista", style: {width: "46px", background: "transparent", textAlign: "center", border: "0", opacity: v ? 1 : 0.35},
      onchange: (ev) => {
        const n = Math.max(-100, Math.min(100, parseInt(ev.target.value) || 0));
        if (buscar(fu, cc) < 0 && n !== 0 && m.filas.length >= MAX) { ev.target.value = 0; return aviso(`No caben: máximo ${MAX} modulaciones por ${ctx.escena ? "instrumento" : "pista"}`, true); }
        cambio(() => {
          const i = buscar(fu, cc);      // como esté ahora: la celda puede avisar dos veces (Enter y al salir)
          if (i >= 0 && n === 0) m.filas.splice(i, 1);
          else if (i >= 0) m.filas[i].cantidad = n;
          else if (n !== 0) m.filas.push(nueva({fuente: fu, cc, cantidad: n}));
        });
      }})]);
  };
  const fuera = m.filas.filter((f) => !dest.some((d) => d[1] === f.cc)).length;
  return el("div", {className: "es-mod"}, [
    el("div", {style: {overflowX: "auto"}}, [el("table", {className: "mod-matriz"}, [
      el("thead", {}, [el("tr", {}, [el("th"), ...dest.map(([n]) => el("th", {textContent: n, style: {fontWeight: "400", fontSize: "10px", writingMode: "vertical-rl", maxHeight: "90px"}}))])]),
      el("tbody", {}, fuentes.map(([fu, nom]) => el("tr", {}, [el("th", {textContent: nom, style: {textAlign: "left", fontWeight: "400", fontSize: "11px", whiteSpace: "nowrap"}}),
        ...dest.map(([, cc]) => celda(fu, cc))])))])]),
    fuera ? el("div", {className: "antes", textContent: `${fuera} modulación(es) con otro CC solo se ven en la lista`}) : null]);
}

// ctx = {clave (para recordar la vista), opciones, cambio(fn), aviso(texto, error), kicks: [pista de batería],
//        escena: true en el Taller, baseDe(cc): el valor que ya tiene ese control en la escena, o null}
function panel(m, ctx) {
  const {cambio, aviso, kicks, escena} = ctx;
  const nombres = escena ? Object.assign({}, FUENTES_MOD, {parte: "Sube durante la escena"}) : FUENTES_MOD;
  const op = ctx.opciones || {maquinas: {libre: {nombre: "Libre", destinos: []}}, compases: [1, 2, 4, 8], divisiones: [1, 2, 3, 4]};
  const maq = op.maquinas[m.maquina] || op.maquinas.libre;
  const cc = (re) => { const d = maq.destinos.find(([n]) => re.test(n)); return d ? d[1] : null; };
  const nueva = (extra) => Object.assign({on: true, fuente: "nota", forma: "seno", compases: 4, fase: 0, caida: 4, cc: (maq.destinos[0] || [0, 74])[1], centro: 40, cantidad: 60,
    semilla: 1 + m.filas.length, ritmo: "compases", division: 3, pasos: extra && extra.fuente === "dibujo" ? RAMPA.slice() : new Array(16).fill(0), toda: true, curva: "suave", partes_tipo: "", fuente_pista: "", espejo_cc: -1, espejo_centro: 64}, extra);
  const corte = cc(/cutoff|frecuencia|cutoff/i), res = cc(/resonancia/i);
  const ATAJOS = {
    desfase: ["LFOs desfasados (3 y 5 compases)", () => corte == null ? null : [nueva({fuente: "lfo", forma: "triangulo", compases: 3, cc: corte, centro: 64, cantidad: 30}),
      nueva({fuente: "lfo", forma: "seno", compases: 5, cc: corte, centro: 64, cantidad: 30, semilla: 2})]],
    tresdieciseis: ["Remolino 3/16 en el filtro", () => corte == null ? null : [nueva({fuente: "lfo", forma: "diente", ritmo: "paso", division: 3, cc: corte, centro: 60, cantidad: 35})]],
    agua: ["Filtro y resonancia al revés", () => corte == null || res == null ? null : [nueva({fuente: "lfo", forma: "seno", compases: 4, cc: corte, centro: 64, cantidad: 40, espejo_cc: res, espejo_centro: 70})]],
    deriva: ["Deriva lenta (respira)", () => corte == null ? null : [nueva({fuente: "deriva", compases: 2, cc: res != null ? res : corte, centro: 50, cantidad: 25})]],
    build: [escena ? "Build-up: el filtro sube en la escena" : "Build-up: el filtro sube en la parte", () => corte == null ? null : [nueva({fuente: "parte", partes_tipo: escena ? "" : "build,subida,rise", cc: corte, centro: 30, cantidad: 70}),
      ...(cc(/LFO 1: velocidad|LFO: velocidad$/i) != null ? [nueva({fuente: "parte", partes_tipo: escena ? "" : "build,subida,rise", cc: cc(/LFO 1: velocidad|LFO: velocidad$/i), centro: 20, cantidad: 60})] : [])]],
    bombea: ["Filtro que bombea con el bombo", () => corte == null || !kicks.length ? null : [nueva({fuente: "bombo", fuente_pista: (kicks.find((q) => q.tipo === "bateria") || kicks[0]).id, cc: corte, centro: 90, cantidad: 55, caida: 4})]],
    pan: ["Pan que se mueve", () => cc(/^pan$/i) == null ? null : [nueva({fuente: "lfo", forma: "seno", compases: 2, cc: cc(/^pan$/i), centro: 64, cantidad: 40})]],
    rodante: ["Acento de filtro (pasos 3 y 11)", () => corte == null ? null : [nueva({fuente: "pasos", cc: corte, centro: 35, cantidad: 80, pasos: [0, 0, 100, 0, 0, 0, 0, 0, 0, 0, 70, 0, 0, 0, 0, 0]})]]};
  const cab = el("div", {className: "antes", title: "Matriz de modulación: una fuente mueve un CC de la máquina (por ejemplo, el filtro en cada nota). Se suma a la automatización de ese CC"}, [
    el("span", {textContent: "Modulación"}),
    el("select", {"aria-label": "Máquina", onchange: (ev) => cambio(() => { m.maquina = ev.target.value; })},
      Object.entries(op.maquinas).map(([k, v]) => el("option", {value: k, textContent: v.nombre, selected: k === m.maquina}))),
    el("button", {type: "button", textContent: escena ? (VISTA_MOD[ctx.clave] === "matriz" ? "Ocultar matriz" : "Matriz") : VISTA_MOD[ctx.clave] === "matriz" ? "Lista" : "Matriz", title: "Cambiar entre lista y cuadrícula (fuentes × destinos)",
      onclick: () => cambio(() => { VISTA_MOD[ctx.clave] = VISTA_MOD[ctx.clave] === "matriz" ? "lista" : "matriz"; })}),
    el("button", {type: "button", textContent: "+", title: "Agregar una modulación", disabled: m.filas.length >= MAX, onclick: () => cambio(() => { m.filas.push(nueva()); })}),
    el("select", {"aria-label": "Atajos", title: "Atajos psicodélicos: agregan las filas ya armadas para esta máquina", onchange: (ev) => {
      const k = ev.target.value; ev.target.value = ""; if (!k) return;
      const filas = ATAJOS[k][1]();
      if (!filas) return aviso("Esta máquina no tiene el destino que pide ese atajo (o falta un bombo): elige otra máquina o arma la fila a mano", true);
      if (m.filas.length + filas.length > MAX) return aviso(`No caben: máximo ${MAX} modulaciones por ${ctx.escena ? "instrumento" : "pista"}`, true);
      cambio(() => { m.filas.push(...filas); });
    }}, [el("option", {value: "", textContent: "Atajos…"}), ...Object.entries(ATAJOS).filter(([, v]) => !escena || v[1]()).map(([k, v]) => el("option", {value: k, textContent: v[0]}))])]);
  const matriz = VISTA_MOD[ctx.clave] === "matriz" ? matrizMod(m, maq, nueva, ctx, nombres) : null;
  if (matriz && !escena) return el("div", {className: "es-mod"}, [cab, matriz]);
  if (!m.filas.length) return escena ? el("div", {className: "es-mod"}, [cab, matriz]) : cab;
  const destSel = (f, campo, etiqueta) => maq.destinos.length
    ? el("select", {"aria-label": etiqueta, onchange: (ev) => cambio(() => { f[campo] = +ev.target.value; })},
        [...maq.destinos.map(([n, c]) => el("option", {value: c, textContent: n, selected: c === f[campo]})),
         maq.destinos.some((d) => d[1] === f[campo]) ? null : el("option", {value: f[campo], textContent: `CC ${f[campo]}`, selected: true})])
    : el("input", {type: "number", min: 0, max: 127, value: f[campo], title: "Número de CC", style: {width: "48px"},
        onchange: (ev) => cambio(() => { f[campo] = Math.max(0, Math.min(127, parseInt(ev.target.value) || 0)); })});
  return el("div", {className: "es-mod"}, [cab, matriz, ...m.filas.map((f, i) => {
    const vuelta = f.fuente === "lfo" || f.fuente === "deriva";
    return el("div", {className: "antes mod-fila"}, [
      el("input", {type: "checkbox", checked: !!f.on, "aria-label": "Activa", onchange: (ev) => cambio(() => { f.on = ev.target.checked; })}),
      el("select", {"aria-label": "Fuente", onchange: (ev) => cambio(() => { f.fuente = ev.target.value; if (f.fuente === "dibujo" && !(f.pasos || []).some((x) => x)) { f.pasos = RAMPA.slice(); f.toda = true; } })},
        Object.entries(nombres).map(([k, v]) => el("option", {value: k, textContent: v, selected: k === f.fuente}))),
      f.fuente === "lfo" ? el("select", {"aria-label": "Forma", onchange: (ev) => cambio(() => { f.forma = ev.target.value; })},
        Object.entries(FORMAS_MOD).map(([k, v]) => el("option", {value: k, textContent: v, selected: k === f.forma}))) : null,
      vuelta ? el("select", {"aria-label": "Medida", title: "Medir la vuelta en compases o en pasos (3/16 corre contra el bombo)", onchange: (ev) => cambio(() => { f.ritmo = ev.target.value; })},
        [["compases", "compases"], ["paso", "a paso"]].map(([k, v]) => el("option", {value: k, textContent: v, selected: k === (f.ritmo || "compases")}))) : null,
      vuelta && f.ritmo === "paso"
        ? el("select", {"aria-label": "División", onchange: (ev) => cambio(() => { f.division = +ev.target.value; })},
            (op.divisiones || [1, 2, 3, 4]).map((n) => el("option", {value: n, textContent: DIV_MOD[n] || `${n} pasos`, selected: n === f.division})))
        : vuelta ? el("select", {"aria-label": "Compases por vuelta", title: "Cuántos compases dura una vuelta (en el azar, cuánto dura cada valor)", onchange: (ev) => cambio(() => { f.compases = +ev.target.value; })},
            [...new Set([...op.compases, f.compases])].sort((a, b) => a - b).map((n) => el("option", {value: n, textContent: FRACCION[n] || `${n} comp`, selected: n === f.compases}))) : null,
      f.fuente === "nota" || f.fuente === "bombo" ? el("select", {"aria-label": "Caída", title: "En cuántos pasos cierra el golpe", onchange: (ev) => cambio(() => { f.caida = +ev.target.value; })},
        [1, 2, 3, 4, 6, 8, 12, 16, 32].map((n) => el("option", {value: n, textContent: `cae en ${n}`, selected: n === f.caida}))) : null,
      f.fuente === "bombo" ? el("select", {"aria-label": "Pista del bombo", onchange: (ev) => cambio(() => { f.fuente_pista = ev.target.value; })},
        [el("option", {value: "", textContent: "—"}), ...kicks.map((q) => el("option", {value: q.id, textContent: q.nombre, selected: q.id === f.fuente_pista}))]) : null,
      f.fuente === "dibujo" ? el("select", {"aria-label": "Largo del dibujo", title: "En cuánto se recorren los 16 puntos", onchange: (ev) => cambio(() => { const v = +ev.target.value; f.toda = !v; if (v) f.compases = v; })},
        [[0, escena ? "toda la escena" : "toda la parte"], ...[...new Set([...op.compases, f.compases])].sort((a, b) => a - b).filter((n) => n >= 1).map((n) => [n, `${n} comp`])].map(([k, v]) => el("option", {value: k, textContent: v, selected: f.toda ? !k : k === f.compases}))) : null,
      f.fuente === "parte" || f.fuente === "dibujo" ? el("select", {"aria-label": "Curva", onchange: (ev) => cambio(() => { f.curva = ev.target.value; })},
        [["suave", "suave"], ["lineal", "lineal"]].map(([k, v]) => el("option", {value: k, textContent: v, selected: k === f.curva}))) : null,
      f.fuente === "parte" && !escena ? el("input", {type: "text", value: f.partes_tipo || "", placeholder: "todas las partes", title: "Solo en las partes cuyo tipo diga esto (separa con comas: build,subida)", style: {width: "96px"},
        onchange: (ev) => cambio(() => { f.partes_tipo = ev.target.value.slice(0, 60); })}) : null,
      destSel(f, "cc", "Destino"),
      f.fuente === "pasos" || f.fuente === "dibujo" ? el("div", {className: "mod-pasos", title: f.fuente === "pasos" ? "Un valor por paso del compás (arriba abre, abajo cierra)" : "16 puntos unidos, de principio a fin (arriba abre, abajo cierra)"},
        (f.pasos || new Array(16).fill(0)).map((x, k) => el("input", {type: "range", min: -100, max: 100, step: 10, value: x, "aria-label": `Paso ${k + 1}`,
          onchange: (ev) => cambio(() => { if (!f.pasos) f.pasos = new Array(16).fill(0); f.pasos[k] = +ev.target.value; })}))) : null,
      ctx.baseDe && ctx.baseDe(f.cc) != null ? el("span", {className: "mut", title: "Ese control ya tiene un valor fijo en esta escena: la modulación se mueve alrededor de él", textContent: `base ${ctx.baseDe(f.cc)} (filtro de la escena)`}) : el("label", {title: "Valor del CC en reposo (si ese CC tiene automatización, se usa su curva)"}, [`base ${f.centro}`, el("input", {type: "range", min: 0, max: 127, value: f.centro,
        onchange: (ev) => cambio(() => { f.centro = +ev.target.value; })})]),
      el("label", {title: "Cuánto mueve; negativo lo invierte"}, [`${f.cantidad} %`, el("input", {type: "range", min: -100, max: 100, step: 5, value: f.cantidad,
        onchange: (ev) => cambio(() => { f.cantidad = +ev.target.value; })})]),
      el("label", {title: "Espejo: el mismo movimiento al revés en otro CC (el filtro abre y la resonancia cierra)"}, [
        el("input", {type: "checkbox", checked: (f.espejo_cc ?? -1) >= 0, onchange: (ev) => cambio(() => { f.espejo_cc = ev.target.checked ? ((maq.destinos.find((d) => d[1] !== f.cc) || [0, 71])[1]) : -1; })}), "espejo"]),
      (f.espejo_cc ?? -1) >= 0 ? destSel(f, "espejo_cc", "Destino del espejo") : null,
      (f.espejo_cc ?? -1) >= 0 ? el("label", {title: "Valor en reposo del espejo"}, [`base ${f.espejo_centro}`, el("input", {type: "range", min: 0, max: 127, value: f.espejo_centro,
        onchange: (ev) => cambio(() => { f.espejo_centro = +ev.target.value; })})]) : null,
      el("button", {type: "button", textContent: "×", title: "Quitar", onclick: () => cambio(() => { m.filas.splice(i, 1); })}),
      curvaMod(f)]);
  })]);
}

return {panel};
})();
