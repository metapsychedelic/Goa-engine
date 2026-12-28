// Yantra · Actualización, temas, estado y arranque (va última: usa todo lo anterior).
// Scripts clásicos en orden: comparten el ámbito global con los demás archivos de js/.
// --- Actualización ---
let versionActual = null;
let canalConsultado = null, actualizacionOcupada = false;
const nombresCanales = {estable: "Estable", beta: "Beta", respaldo: "Respaldo original", historica: "Versión anterior"};
const controlesActualizacion = ["act_canal", "act_buscar", "act_instalar", "act_anterior"];
function avisoCanal() {
  const canal = $("act_canal").value;
  $("act_canal_aviso").textContent = canal === "beta"
    ? "Funciones en desarrollo. No usar en directo sin probarlas antes."
    : canal === "respaldo"
      ? "Recupera la versión 0.207.0. El selector desaparecerá; para regresar, usa Buscar actualización en la app antigua."
      : "Canal recomendado para componer y tocar en vivo.";
}
function bloquearActualizacion(bloqueado) {
  actualizacionOcupada = bloqueado;
  for (const b of controlesActualizacion) $(b).disabled = bloqueado;
}
async function buscarActualizacion(buscar) {
  if (actualizacionOcupada) return;
  const est = $("act_estado"), lista = $("act_cambios"), selector = $("act_canal");
  const destino = selector.value;
  canalConsultado = null;
  lista.hidden = true; $("act_instalar").hidden = true;
  bloquearActualizacion(true);
  if (buscar) est.textContent = `Consultando ${nombresCanales[destino]} en GitHub…`;
  let d;
  try {
    const respuesta = await fetch("/api/actualizacion" + (buscar ? "?buscar=1&canal=" + encodeURIComponent(destino) : ""), {cache: "no-store"});
    if (!respuesta.ok) throw Error("No pude preguntarle al motor.");
    d = await respuesta.json();
  } catch (e) {
    est.textContent = "No pude preguntarle al motor.";
    bloquearActualizacion(false);
    return;
  }
  bloquearActualizacion(false);
  if (!d.git) {
    est.textContent = "Esta instalación no viene de GitHub: se actualiza a mano.";
    $("act_canal_actual").textContent = "";
    selector.disabled = true;
    $("act_buscar").disabled = true;
    $("act_anterior").hidden = true;
    return;
  }
  versionActual = d.version;
  const instalado = d.canal_instalado || (d.en_anterior ? "historica" : d.canal || "estable");
  $("act_canal_actual").textContent = `Instalado: ${nombresCanales[instalado]} · ${d.version}${d.commit ? " (" + d.commit + ")" : ""}`;
  if (!buscar) selector.value = instalado === "beta" ? "beta" : "estable";
  avisoCanal();
  $("act_anterior").hidden = !d.hay_anterior;
  if (d.error) { est.textContent = d.error; return; }
  if (!buscar) { est.textContent = "Elige el canal y busca la versión disponible."; return; }
  if (d.hay_nueva) {
    canalConsultado = destino;
    est.textContent = `${nombresCanales[destino]}: ${d.version_nueva}${d.cambio_canal ? " · cambio de canal" : ""}.`;
    const cambios = d.cambios || [];
    lista.replaceChildren(...cambios.map((c) => el("li", {textContent: c.split("\n")[0]})));
    lista.hidden = !cambios.length;
    $("act_instalar").hidden = false;
    const accion = destino === "respaldo" ? "Restaurar respaldo" : d.cambio_canal ? "Cambiar a " + nombresCanales[destino] : "Actualizar";
    $("act_instalar").textContent = accion + (d.servicio && d.reinstala ? " y reiniciar" : "");
  } else {
    est.textContent = `Ya tienes la última versión del canal ${nombresCanales[destino]} (${d.version}).`;
  }
}
async function cambiarVersion(ruta, pregunta, datos = {}) {
  if (actualizacionOcupada || !confirm(pregunta)) return;
  const est = $("act_estado");
  bloquearActualizacion(true);
  est.textContent = ruta.endsWith("anterior") ? "Volviendo a la versión anterior…" : "Bajando la versión y probándola con tu configuración…";
  let antes = null;
  try { antes = (await (await fetch("/api/estado", {cache: "no-store"})).json()).inicio; } catch (e) { /* se verificará tras reiniciar */ }
  try {
    const d = await api(ruta, datos);
    if (!d.reinicia) {
      bloquearActualizacion(false);
      await buscarActualizacion(false);
      est.textContent = d.cambio === false ? `Canal configurado. Versión ${d.version}.`
        : `Quedó la versión ${d.version}. Reinicia el motor para usarla (goa-restart).`;
    } else {
      est.textContent = `Instalada la ${d.version}. Reiniciando el motor…`;
      if (d.instalar) aviso("Esta versión cambia la instalación: revisa las notas si usas la terminal.", true);
      await esperarReinicio(d.version, antes);
    }
  } catch (e) { est.textContent = e.message; }
  bloquearActualizacion(false);
}
async function esperarReinicio(version, antes) {
  await new Promise((r) => setTimeout(r, 2500));
  for (let k = 0; k < 60; k++) {
    try {
      const d = await (await fetch("/api/estado", {cache: "no-store"})).json();
      if (d.inicio !== antes) { location.reload(); return; }
    } catch (e) { /* todavía arrancando */ }
    await new Promise((r) => setTimeout(r, 1000));
  }
  $("act_estado").textContent = "El motor tarda en volver. Recarga la página en un rato; si no vuelve, abre /rescate.";
}
$("act_canal").onchange = () => {
  avisoCanal();
  buscarActualizacion(true);
};
$("act_buscar").onclick = () => buscarActualizacion(true);
$("act_instalar").onclick = () => {
  const canal = $("act_canal").value;
  if (canalConsultado !== canal) return;
  const advertencia = canal === "respaldo" ? " El selector desaparecerá en la versión antigua."
    : canal === "beta" ? " Es un canal experimental." : "";
  cambiarVersion("/api/actualizar",
    `¿Instalar el canal ${nombresCanales[canal]}? Si cambia el código, el motor se reinicia y se corta el sonido.${advertencia}`, {canal});
};
$("act_anterior").onclick = () => cambiarVersion("/api/actualizar/anterior",
  "¿Volver a la versión anterior? El motor se reinicia y el sonido se corta unos segundos.");
buscarActualizacion(false);

let externaVista = null;   // version_externa que se vio en la última lectura (para esperar que el nano quede quieto)
async function recargar(quieta) {
  cfg = await (await fetch("/api/config")).json();
  // Un cambio desde el nano no mueve la pantalla: queda en el mismo lugar después de redibujar.
  if (quieta) render();   // render() ya deja la pantalla donde estaba (sinSaltos)
  else { sinSaltosNivel++; try { render(); } finally { sinSaltosNivel--; } }
}

async function guardarProyecto(nombre, nuevo) {
  try {
    let r;
    try { r = await api("/api/proyecto/guardar", {nombre, nuevo}); }
    catch (e) {
      if (!/Ya hay un proyecto/.test(e.message)) throw e;
      if (!confirm(`Ya hay un proyecto «${nombre}». ¿Reemplazarlo con lo que suena ahora?`)) return;
      r = await api("/api/proyecto/guardar", {nombre, nuevo, sobrescribir: true});
    }
    await recargar(); pintarProyecto(true); aviso(r.aviso || "Proyecto guardado", !!r.aviso);
  } catch (e) { aviso("No se guardó: " + e.message, true); }
}
function pintarProyecto(alDia) {
  const p = $("proyecto_estado");
  if (!cfg || !cfg.app.proyecto) { p.textContent = "sin guardar"; p.className = "pill mal"; return; }
  p.textContent = alDia ? "guardado" : (cfg.app.autoguardar ? "guardando…" : "cambios sin guardar");
  p.className = alDia ? "pill ok" : "pill mal";
}
$("proyecto_guardar").onclick = async () => {
  let nombre = cfg.app.proyecto, nuevo = false;
  if (!nombre) { nombre = prompt("Nombre del proyecto"); if (!nombre) return; nuevo = true; }
  await guardarProyecto(nombre, nuevo);
};
$("proyecto_guardar_como").onclick = async () => {
  const nombre = prompt("Nombre del proyecto nuevo", cfg.app.proyecto || ""); if (!nombre) return;
  await guardarProyecto(nombre, nombre.trim() !== (cfg.app.proyecto || ""));
};
$("proyecto_auto").onchange = (e) => { cfg.app.autoguardar = e.target.checked; guardar(); };
$("proyecto_abrir").onclick = async () => {
  const lista = $("proyecto_lista");
  if (lista.style.display === "flex") { lista.style.display = "none"; return; }
  const d = await (await fetch("/api/proyectos")).json();
  lista.innerHTML = "";
  if (!d.proyectos.length) lista.append(el("p", {className: "mut", style: "margin:0", textContent: "Todavía no hay proyectos guardados."}));
  for (const p of d.proyectos) {
    lista.append(el("div", {className: "fila"}, [
      el("button", {textContent: p.nombre, style: "flex:1;text-align:left", onclick: async () => {
        if (!cfg.app.proyecto && !confirm(`Lo que suena ahora no está guardado en ningún tema. ¿Abrir ${p.nombre} igual?`)) return;
        await enviarPendiente();
        try { await api("/api/proyecto/abrir", {nombre: p.archivo}); lista.style.display = "none"; await recargar(); aviso("Proyecto abierto"); }
        catch (e) { aviso(e.message, true); } }}),
      el("button", {textContent: "Borrar", "aria-label": `Borrar ${p.nombre}`, style: "color:var(--bad)", onclick: async () => {
        if (!confirm(`¿Borrar el proyecto ${p.nombre}? No se puede deshacer.`)) return;
        try { await api("/api/proyecto/borrar", {nombre: p.archivo}); $("proyecto_abrir").click(); $("proyecto_abrir").click(); }
        catch (e) { aviso(e.message, true); } }}),
    ]));
  }
  lista.style.display = "flex";
};

// --- Temas: la lista al tocar el nombre en la cabecera, y la bienvenida ---
function nombreTema() { return (cfg && (cfg.app.proyecto || "")) || ""; }
function pintarTemaCab() {
  const n = $("tema_cab_nombre");
  if (n && cfg) n.textContent = nombreTema() || "Sin guardar · toca para elegir";
}
async function abrirTema(p) {
  if (!cfg.app.proyecto && !confirm(`Lo que suena ahora no está guardado en ningún tema. ¿Abrir ${p.nombre} igual?`)) return false;
  await enviarPendiente();
  try { await api("/api/proyecto/abrir", {nombre: p.archivo}); await recargar(); aviso(`${p.nombre} abierto`); return true; }
  catch (e) { aviso(e.message, true); return false; }
}
async function hojaTemas() {
  let lista = [];
  try { lista = (await (await fetch("/api/proyectos")).json()).proyectos; } catch (e) {}
  const actual = nombreTema();
  const bpm = bpmCancion();
  let d;
  d = hoja("Tus temas", actual ? `Abierto: ${actual}` : "Lo que suena ahora no está guardado", [
    lista.length ? el("div", {className: "motores-lista", style: "max-height:50vh;overflow:auto;margin-bottom:12px"}, lista.map((p) => {
      const abierto = p.nombre === actual;
      return el("button", {type: "button", style: abierto ? "background:var(--accbg)" : "", onclick: async () => { if (abierto) { d.close(); return; } if (await abrirTema(p)) d.close(); }}, [
        el("span", {style: "flex:1;min-width:0"}, [p.nombre, el("br"), el("span", {className: "mut", style: "font-size:12px",
          textContent: p.partes ? `${p.partes} parte${p.partes === 1 ? "" : "s"} · ${duracionTexto(p.compases, bpm)}` : "sin partes"})]),
        abierto ? el("span", {className: "pill ok", textContent: "abierto"}) : el("span", {className: "mut", textContent: "›"})]);
    })) : el("p", {className: "mut", textContent: "Todavía no hay temas guardados."}),
    el("p", {className: "ayuda", style: "margin:0 0 12px", textContent: "Cada tema se guarda solo mientras lo editas. Al abrir otro, lo último que cambiaste queda en el que cierras."}),
    el("div", {className: "acciones"}, [
      el("button", {type: "button", className: "prim", textContent: "+ Nuevo tema", onclick: () => { d.close(); bienvenida(false); }}),
      el("button", {type: "button", textContent: "Duplicar este", disabled: !actual, onclick: async () => {
        const nombre = prompt("Nombre de la copia", `Copia de ${actual}`); if (!nombre) return;
        d.close(); await guardarProyecto(nombre.trim(), true); }}),
    ]),
  ]);
}
async function nuevoTema(clave, nombreSugerido, mapa, sintes, limpio) {
  const nombre = prompt("Nombre del tema nuevo", nombreSugerido);
  if (!nombre || !nombre.trim()) return false;
  await enviarPendiente();
  // Primero el tema nuevo con su nombre (el de antes queda con su último cambio), después las partes.
  try {
    let r;
    try { r = await api("/api/proyecto/guardar", {nombre: nombre.trim(), nuevo: true}); }
    catch (e) {
      if (!/Ya hay un proyecto/.test(e.message)) throw e;
      if (!confirm(`Ya hay un tema «${nombre.trim()}». ¿Reemplazarlo?`)) return false;
      r = await api("/api/proyecto/guardar", {nombre: nombre.trim(), nuevo: true, sobrescribir: true});
    }
    await api("/api/cancion/plantilla", {clave, nuevo: true, limpio: !!limpio});
    // En blanco con un mapa: la estructura del mapa (solo armonía); después, como con una
    // plantilla, la tabla del mapa para elegir qué parte hereda, viene pre-armada o copia.
    if (mapa && clave === "blanco") await api("/api/mapa", {clave: mapa, usar_partes: false, sintes: sintes || "guia"});
    await recargar(); escribirLocal("bienvenida", 1);
    mostrar("cancion"); aviso(`${nombre.trim()}: listo para armar`);
    if (mapa && !sintes) {
      await cargarMapas();
      const m = MAPAS.find((x) => x.clave === mapa);
      if (m) hojaMapa(m, {nuevo: true});
    }
    return true;
  } catch (e) { aviso(e.message, true); return false; }
}
async function bienvenida(primeraVez) {
  let plantillas = [];
  try { plantillas = (await (await fetch("/api/plantillas")).json()).plantillas; } catch (e) {}
  const mini = miniPlantilla;
  const opcion = (nombre, info, extra, fn) => el("button", {type: "button", onclick: fn}, [extra || el("span", {className: "plantilla-mini", style: "background:none;border:1px dashed var(--line2)"}),
    el("span", {style: "flex:1;min-width:0"}, [nombre, el("br"), el("span", {className: "mut", style: "font-size:12px", textContent: info})])]);
  const partirLimpio = casillaLimpio("nuevo:limpio", true);
  let d;
  const limpio = nombrePlantilla;
  // Mapa (opcional): armonía, qué suena y estilos de cada parte, listo para buscar tus seeds.
  let mapaElegido = "";
  const selMapa = el("select", {"aria-label": "Mapa del tema", onchange: () => { mapaElegido = selMapa.value; infoMapa.textContent = textoMapa(); }});
  selMapa.append(el("option", {value: "", textContent: "Sin mapa (lo que suena ahora)"}));
  const infoMapa = el("div", {className: "mut", style: "font-size:12px"});
  const textoMapa = () => { const m = (MAPAS || []).find((x) => x.clave === mapaElegido); return m ? m.descripcion : "Con un mapa, cada parte recibe su armonía; los sintes los vas armando tú (o, en Tema → «Poner un mapa…», pre-armados donde quieras)."; };
  cargarMapas().then(() => {
    for (const mood of [...new Set(MAPAS.map((m) => m.mood))]) {
      const g = el("optgroup", {label: mood});
      MAPAS.filter((m) => m.mood === mood).forEach((m) => g.append(el("option", {value: m.clave, textContent: m.nombre})));
      selMapa.append(g);
    }
    infoMapa.textContent = textoMapa();
  });
  d = hoja(primeraVez ? "Bienvenido a Yantra" : "Nuevo tema", null, [
    el("div", {className: "bienvenida"}, [el("p", {className: "lema", textContent: "Arma un tema por partes. Yantra lo toca con tus máquinas, siguiendo a la Circuit."})]),
    h3("Mapa"),
    selMapa, infoMapa,
    h3("Empezar desde"),
    partirLimpio.nodo,
    el("div", {className: "motores-lista", style: "max-height:52vh;overflow:auto;margin-bottom:12px"}, [
      ...plantillas.map((p) => tarjetaPlantilla(p, async () => { if (await nuevoTema(p.clave, limpio(p.nombre), mapaElegido, false, partirLimpio.limpio)) d.close(); })),
      opcion("En blanco", "Una parte de 16 compases y lo que suena ahora (o en limpio); con un mapa, la estructura del mapa (12 partes, unos 5:30)", null,
        async () => { if (await nuevoTema("blanco", mapaElegido ? (MAPAS.find((m) => m.clave === mapaElegido) || {}).nombre || "Tema nuevo" : "Tema nuevo", mapaElegido, false, partirLimpio.limpio)) d.close(); }),
    ]),
    el("div", {className: "acciones"}, [
      el("button", {type: "button", textContent: "Abrir un tema guardado", onclick: () => { d.close(); escribirLocal("bienvenida", 1); hojaTemas(); }}),
      el("button", {type: "button", textContent: primeraVez ? "Ahora no" : "Cancelar", onclick: () => { escribirLocal("bienvenida", 1); d.close(); }}),
    ]),
  ]);
}
$("tema_cab").onclick = () => hojaTemas();

async function estado() {
  try {
    const d = await (await fetch("/api/estado")).json();
    ultimoEstado = d;
    const p = $("pill");
    if (!d.entrada) { p.textContent = "Sin Circuit"; p.className = "pill mal"; }
    else if (d.corriendo) { p.textContent = "Sonando"; p.className = "pill ok"; }
    else { p.textContent = "Detenido"; p.className = "pill"; }
    const ton = cfg ? `${cfg.musica.tonica} ${(ESCALAS.find((e) => e[0] === cfg.musica.escala) || ["", ""])[1].toLowerCase()}` : "";
    const partes = [d.bpm ? Math.round(d.bpm) + " BPM" : null, d.compas ? `compás ${d.compas}` : null, d.raiz ? `nota ${d.raiz}` : null, ton,
      d.cambios_en_cola ? "cambios al próximo compás" : null].filter(Boolean);
    $("sub").textContent = partes.join(" · ") || "Esperando la Circuit";
    $("ver").textContent = "Yantra v" + d.version;
    $("deshacer").disabled = !d.deshacer;
    pintarProyecto(d.proyecto_al_dia);
    pintarTemaCab();
    pintarEdicion(d.editando);
    marcarCambios();
    refrescarLinea();
    $("acorde").textContent = d.acorde ? "Acorde: " + d.acorde : "Sin acorde";
    const azar = document.getElementById("prog_azar");
    if (azar) azar.textContent = d.progresion || "";
    $("dialogo_linea").textContent = d.dialogo ? "Diálogo: " + (FASES[d.dialogo] || "en silencio") : "";
    const fase = $("dialogo_fase");
    if (fase) { fase.textContent = FASES[d.dialogo] || "En silencio"; fase.className = "pill" + (d.dialogo && d.dialogo !== "espacio" ? " ok" : ""); }
    pintarClips(); pintarMutes();
    if (typeof pintarTocar === "function") pintarTocar(d);
    pintarSubida(d);
    const fg = document.getElementById("fx_gesto");
    if (fg) { fg.textContent = d.fx_gesto ? "Último: " + (GESTO_TEXTO[d.fx_gesto] || d.fx_gesto) : "En silencio"; fg.className = "pill" + (d.fx_gesto ? " ok" : ""); }
    pintarCancion(d);
    if (typeof ideasEstado === "function") ideasEstado(d);
    // Modo canción: si el motor pasó a otra parte, la app muestra lo que suena ahora
    // (si estás escribiendo en un campo, espera a que termines).
    const escribiendo = document.activeElement && ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName) && document.activeElement.type !== "range";
    if (cfg && d.version_base !== undefined && d.version_base !== cfg.version_base && !escribiendo) { await recargar(); }
    // Algo cambió desde el nanoKONTROL2: la app muestra cómo quedó (salvo un cambio tuyo esperando).
    // Espera a que el nano quede quieto (el mismo número en dos lecturas seguidas): mientras
    // mueves un fader la app no se redibuja a cada rato, solo una vez al soltarlo.
    else if (cfg && d.version_externa !== undefined && d.version_externa !== cfg.version_externa && !escribiendo && !temporizador) {
      if (d.version_externa === externaVista) { externaVista = null; await recargar(true); }
      else externaVista = d.version_externa;
    }
    pintarControl(d);
    pintarTeclado(d);
    pintarTocado(d);
    document.querySelectorAll("button.escena[data-escena]").forEach((b) => b.classList.toggle("elegida", !!d.control && d.control.escena === Number(b.dataset.escena)));
    const faltan = Object.entries(d.salidas).filter(([, ok]) => !ok).map(([k]) => k);
    $("puertos").textContent = faltan.length ? "Sin conexión: " + faltan.join(", ") : "Todas las salidas conectadas";
    document.querySelectorAll("[data-salida]").forEach((e) => {
      const usada = e.dataset.salida && e.dataset.salida in d.salidas;
      e.style.display = usada ? "" : "none";
      if (!usada) return;
      const ok = d.salidas[e.dataset.salida];
      e.textContent = ok ? "Conectada" : "Sin cable"; e.className = "pill" + (ok ? " ok" : " mal");
    });
    pintarPuertos();
  } catch (e) {
    $("pill").textContent = "Sin conexión"; $("pill").className = "pill mal";
  }
}

$("deshacer").onclick = deshacer;
$("panico").onclick = async () => {
  try { await fetch("/api/panico", {method: "POST"}); aviso("Notas apagadas"); } catch (e) { aviso("Sin conexión con la Pi", true); }
};

mostrar(["tocar", "cancion", "armonia", "ajustes"].includes(vista) ? vista : "cancion");
(async () => {
  try { cfg = await (await fetch("/api/config")).json(); render(); pintarTemaCab();
    // De vuelta del piano roll («← Yantra»): abre otra vez la secuencia que editabas.
    const vuelta = leerLocal("volver_roll", "");
    if (vuelta) {
      escribirLocal("volver_roll", "");
      if (motores().some((m) => m[0] === vuelta)) { motorSel = vuelta; escribirLocal("motor", vuelta); mostrar("motores"); renderMotores(); }
    } else if (!cfg.app.proyecto && leerLocal("bienvenida", null) === null && location.hash !== "#ajustes") bienvenida(true); }
  catch (e) { aviso("No pude cargar la configuración", true); }
  estado(); setInterval(estado, 1000);
})();

// relleno de los deslizadores: --p = porcentaje recorrido
function pintarRango(r) {
  const min = +r.min || 0, max = r.max === "" ? 100 : +r.max;
  r.style.setProperty("--p", ((+r.value - min) / ((max - min) || 1) * 100) + "%");
}
document.addEventListener("input", (e) => { if (e.target.type === "range") pintarRango(e.target); });
new MutationObserver(() => document.querySelectorAll('input[type=range]').forEach(pintarRango))
  .observe(document.body, {childList: true, subtree: true});
