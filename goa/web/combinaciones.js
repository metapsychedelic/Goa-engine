// Combinaciones de escala y progresión: cuáles son firmes (todos sus acordes con quinta justa) y las que ya vienen
// resueltas por carácter. Las usan la app, el Estudio y el Taller; las prueba pruebas/combinaciones.py (con node).
"use strict";
(function (raiz) {
  // Los grados de cada progresión y los semitonos de cada escala: los mismos de goa/pads.py y goa/escalas.py.
  const GRADOS = {i_bII: [0, 1], pedal_iv: [0, 0, 0, 3], pedal_VII: [0, 0, 0, 6], i_bVI_bVII: [0, 5, 6], i_v: [0, 4], drone_modal: [0, 1, 0, 6], i_iv_bII_i:
    [0, 3, 1, 0], andaluza: [0, 6, 5, 4], i_IV: [0, 3], i_IV_i_bVII: [0, 3, 0, 6], i_bVI_bVII_v: [0, 5, 6, 4], i_bVI_iv_v: [0, 5, 3, 4],
    pedal_I_II: [0, 1], i_bVII_bVI_bVII: [0, 6, 5, 6], i_bII_bVII_i: [0, 1, 6, 0], i_bII_bIII_bII: [0, 1, 2, 1], i_bIII_bII_i: [0, 2, 1, 0],
    i_bVI_bII: [0, 5, 1], i_iv_bVI_bIII: [0, 3, 5, 2], i_v_bVI_iv: [0, 4, 5, 3], i_v_bVI_bVII: [0, 4, 5, 6], iv_bIII_iv_i: [3, 2, 3, 0],
    iv_bVII_i_bVII: [3, 6, 0, 6], i_bIII_bVII_iv: [0, 2, 6, 3], i_bIII_iv_bVII: [0, 2, 3, 6], i_ii_bIII_iv: [0, 1, 2, 3]};
  const ESCALAS = {frigio: [0, 1, 3, 5, 7, 8, 10], menor_armonica: [0, 2, 3, 5, 7, 8, 11], frigio_dominante: [0, 1, 4, 5, 7, 8, 10], menor: [0, 2, 3, 5, 7, 8,
    10], hungara_menor: [0, 2, 3, 6, 7, 8, 11], dorico: [0, 2, 3, 5, 7, 9, 10], lidio: [0, 2, 4, 6, 7, 9, 11], doble_armonica: [0, 1, 4, 5, 7,
    8, 11]};
  // [clave, nombre, carácter, escala, progresión, cómo suena]. Elegidas midiendo las 99 firmes con seis pares de bajo y
  // sinte y «Bajo y sintes en armonía» prendido: hasta 8 % de roce en promedio; las exóticas, hasta 13 %.
  const LISTA = [
    ["goa", "Goa clásico", "Oscuro", "frigio", "i_bII", "i – ♭II: el gesto del Goa"],
    ["subida", "Subida oscura", "Oscuro", "frigio", "i_bII_bIII_bII", "sube al ♭III y vuelve por el ♭II"],
    ["caida", "Caída a casa", "Oscuro", "frigio", "i_bIII_bII_i", "baja del ♭III y cierra en la raíz"],
    ["abismo", "Abismo", "Oscuro", "frigio", "i_bVI_bII", "amplia: del ♭VI cae al ♭II"],
    ["hipnotica", "Hipnótica", "Oscuro", "frigio", "pedal_VII", "casi todo en la raíz, con un respiro en ♭vii"],
    ["quieta", "Casi quieta", "Oscuro", "frigio", "pedal_iv", "casi todo en la raíz, con un respiro en iv"],
    ["vaiven", "Vaivén", "Oscuro", "frigio", "drone_modal", "i – ♭II – i – ♭vii: un paso a cada lado de la raíz"],
    ["tension", "Tensión y caída", "Oscuro", "frigio", "i_bII_bVII_i", "sube al ♭II, cae al ♭vii y vuelve"],
    ["pendulo", "Péndulo", "Oscuro", "frigio", "i_bVII_bVI_bVII", "baja por ♭vii y ♭VI y vuelve sin cerrar"],
    ["ciclo", "Ciclo largo", "Oscuro", "frigio", "i_iv_bII_i", "i – iv – ♭II – i, para breaks"],
    ["escalera", "Escalera", "Oscuro", "frigio", "i_ii_bIII_iv", "sube por grados: i – ♭II – ♭III – iv"],
    ["sombra", "Sombra", "Oscuro", "frigio", "i_bVI_bVII", "i – ♭VI – ♭vii"],
    ["tunel", "Túnel", "Oscuro", "frigio", "i_bIII_iv_bVII", "i – ♭III – iv – ♭vii: sube y cae"],
    ["regreso", "Regreso", "Oscuro", "frigio", "iv_bIII_iv_i", "parte lejos, en iv, y llega a la raíz"],
    ["caverna", "Caverna", "Oscuro", "frigio", "i_iv_bVI_bIII", "i – iv – ♭VI – ♭III"],
    ["oriental", "Oriental", "Misterioso y energético", "frigio_dominante", "i_bII_bVII_i", "sube al ♭II y baja por el ♭vii"],
    ["desierto", "Desierto", "Misterioso y energético", "frigio_dominante", "pedal_iv", "casi pedal, con la iv de vez en cuando"],
    ["caravana", "Caravana", "Misterioso y energético", "frigio_dominante", "pedal_VII", "casi pedal, con el ♭vii de vez en cuando"],
    ["hijaz", "Hijaz", "Misterioso y energético", "frigio_dominante", "i_IV", "I – iv, la oriental más simple"],
    ["bazar", "Bazar", "Misterioso y energético", "frigio_dominante", "i_IV_i_bVII", "I – iv – I – ♭vii"],
    ["encantador", "Encantador", "Misterioso y energético", "frigio_dominante", "drone_modal", "I – ♭II – I – ♭vii"],
    ["templo", "Templo", "Misterioso y energético", "frigio_dominante", "i_iv_bII_i", "I – iv – ♭II – I"],
    ["espejismo", "Espejismo", "Misterioso y energético", "frigio_dominante", "iv_bVII_i_bVII", "parte en iv y la raíz queda al medio"],
    ["drop", "Drop psy", "Misterioso y energético", "menor", "i_iv_bVI_bIII", "i – iv – ♭VI – ♭III, de los packs de psytrance"],
    ["bosque", "Bosque", "Misterioso y energético", "menor", "i_bIII_bVII_iv", "i – ♭III – ♭VII – iv"],
    ["mantra", "Mantra", "Misterioso y energético", "menor", "pedal_VII", "casi pedal, con el ♭VII de vez en cuando"],
    ["orbita", "Órbita", "Misterioso y energético", "menor", "iv_bVII_i_bVII", "iv – ♭VII – i – ♭VII: gira sin aterrizar"],
    ["ritual", "Ritual", "Misterioso y energético", "menor_armonica", "i_v", "i – V con la séptima mayor: tira hacia la raíz"],
    ["luna", "Luna", "Misterioso y energético", "menor_armonica", "i_IV", "i – iv en menor armónica"],
    ["batalla", "Batalla", "Épico", "menor", "i_bVI_bVII", "i – ♭VI – ♭VII, para clímax"],
    ["marcha", "Marcha", "Épico", "menor", "andaluza", "baja por pasos: i – ♭VII – ♭VI – v"],
    ["asalto", "Asalto", "Épico", "menor", "i_v_bVI_bVII", "i – v – ♭VI – ♭VII"],
    ["destino", "Destino", "Épico", "menor", "i_v_bVI_iv", "i – v – ♭VI – iv"],
    ["horizonte", "Horizonte", "Épico", "menor", "i_bVII_bVI_bVII", "baja y vuelve sin cerrar"],
    ["tragedia", "Tragedia", "Épico", "menor_armonica", "i_v_bVI_iv", "i – V – ♭VI – iv, la más dramática"],
    ["juramento", "Juramento", "Épico", "menor_armonica", "i_bVI_iv_v", "i – ♭VI – iv – V: empuja a volver"],
    ["flotar", "Flotar", "Psy chill", "dorico", "i_IV", "i – IV, abierta"],
    ["respiro", "Respiro", "Psy chill", "dorico", "i_IV_i_bVII", "i – IV – i – ♭VII"],
    ["rio", "Río", "Psy chill", "dorico", "i_v", "i – v, suave"],
    ["bruma", "Bruma", "Psy chill", "dorico", "i_bII", "i – ii, se mueve apenas"],
    ["deriva", "Deriva", "Psy chill", "dorico", "drone_modal", "i – ii – i – ♭VII"],
    ["bizantina", "Bizantina", "Exótico (más roce)", "doble_armonica", "i_bII", "raíz y ♭II en doble armónica"],
    ["serpiente", "Serpiente", "Exótico (más roce)", "doble_armonica", "i_bII_bIII_bII", "I – ♭II – iii – ♭II en doble armónica"],
    ["laberinto", "Laberinto", "Exótico (más roce)", "doble_armonica", "iv_bIII_iv_i", "parte en iv y llega a la raíz, en doble armónica"],
    ["hechizo", "Hechizo", "Exótico (más roce)", "hungara_menor", "i_bVII_bVI_bVII", "i – vii – ♭VI – vii en húngara menor"],
    ["vampiro", "Vampiro", "Exótico (más roce)", "hungara_menor", "i_bVI_bVII", "i – ♭VI – vii en húngara menor"],
    ["conjuro", "Conjuro", "Exótico (más roce)", "hungara_menor", "pedal_VII", "casi pedal, con la vii, en húngara menor"]]
    .map(([clave, nombre, caracter, escala, progresion, texto]) => ({clave, nombre, caracter, escala, progresion, cada: 4, texto}));
  const CARACTERES = [...new Set(LISTA.map((c) => c.caracter))];
  // Firme: todos los acordes tienen su quinta justa sobre la raíz. Las demás son tensas (no están mal: piden cuidado).
  function firmes(iv, grados) {
    if (!iv || !grados) return true;
    const n = iv.length, alto = (g) => iv[((g % n) + n) % n] + 12 * Math.floor(g / n);
    return grados.every((g) => alto(g + 4) - alto(g) === 7);
  }
  const firme = (escala, progresion) => firmes(ESCALAS[escala], GRADOS[progresion]);
  // Las progresiones de una lista, separadas para esa escala (en su orden).
  const separar = (escala, claves) => ({firmes: claves.filter((k) => firme(escala, k)), tensas: claves.filter((k) => !firme(escala, k))});
  const de = (clave) => LISTA.find((c) => c.clave === clave) || null;
  // Lo que cambia en un bloque de armonía: deja la tónica, la tonalidad de cada parte y sus compases.
  const bloque = (c) => ({modo: "progresion", guia: "pad", escala: c.escala, progresion: c.progresion, acordes: "", cada: c.cada, acorde: "quintas",
    azar: false, giro: "", junto: true});
  const puesta = (b) => (b && b.modo === "progresion" && !b.acordes ? (LISTA.find((c) => c.escala === b.escala && c.progresion === b.progresion && c.cada === b.cada) || {}).clave || "" : "");
  // La que sigue o la anterior (da la vuelta): para ir probando mientras suena.
  function mover(clave, dir) {
    const i = LISTA.findIndex((c) => c.clave === clave);
    return LISTA[i < 0 ? (dir > 0 ? 0 : LISTA.length - 1) : (i + dir + LISTA.length) % LISTA.length];
  }
  // El menú por carácter con ‹ ›, igual en las tres pantallas. `elegir` recibe la combinación.
  function menu(valor, elegir, rotulo) {
    const nodo = (tag, props, hijos) => { const e = Object.assign(document.createElement(tag), props); e.append(...(hijos || [])); return e; };
    const s = nodo("select", {ariaLabel: rotulo, onchange: () => { const c = de(s.value); if (c) elegir(c); }},
      [nodo("option", {value: "", textContent: "Elegir por carácter…"}), ...CARACTERES.map((t) => nodo("optgroup", {label: t},
        LISTA.filter((c) => c.caracter === t).map((c) => nodo("option", {value: c.clave, textContent: c.nombre, title: c.texto}))))]);
    s.value = valor || "";
    s.style.cssText = "flex:1;min-width:0;width:auto";
    const flecha = (txt, dir, dicho) => nodo("button", {type: "button", textContent: txt, title: dicho, ariaLabel: `${dicho}: ${rotulo}`, onclick: () => elegir(mover(s.value, dir))});
    const caja = nodo("div", {}, [flecha("‹", -1, "Combinación anterior"), s, flecha("›", 1, "Combinación siguiente")]);
    caja.style.cssText = "display:flex;gap:6px;align-items:center;min-width:0;flex:1";
    return caja;
  }
  const api = {mover, menu, GRADOS, ESCALAS, LISTA, CARACTERES, firme, firmes, separar, de, bloque, puesta};
  if (typeof module !== "undefined") module.exports = api; else raiz.Combinaciones = api;
})(typeof window !== "undefined" ? window : globalThis);
