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
  // [clave, nombre, carácter, escala, progresión, compases por acorde, cómo suena]
  const LISTA = [
    ["goa", "Goa clásico", "Oscuro", "frigio", "i_bII", 4, "i – ♭II: el gesto del Goa"],
    ["subida", "Subida oscura", "Oscuro", "frigio", "i_bII_bIII_bII", 4, "sube al ♭III y vuelve por el ♭II"],
    ["caida", "Caída a casa", "Oscuro", "frigio", "i_bIII_bII_i", 4, "baja del ♭III y cierra en la raíz"],
    ["abismo", "Abismo", "Oscuro", "frigio", "i_bVI_bII", 4, "amplia: del ♭VI cae al ♭II"],
    ["hipnotica", "Hipnótica", "Oscuro", "frigio", "pedal_VII", 4, "casi todo en la raíz, con un respiro"],
    ["oriental", "Oriental", "Misterioso y energético", "frigio_dominante", "i_bII_bVII_i", 4, "sube al ♭II y baja por el ♭vii"],
    ["desierto", "Desierto", "Misterioso y energético", "frigio_dominante", "pedal_iv", 4, "casi pedal, con la iv de vez en cuando"],
    ["bizantina", "Bizantina", "Misterioso y energético", "doble_armonica", "i_bII", 4, "la más exótica: raíz y ♭II"],
    ["drop", "Drop psy", "Misterioso y energético", "menor", "i_iv_bVI_bIII", 4, "i – iv – ♭VI – ♭III, de los packs de psytrance"],
    ["batalla", "Batalla", "Épico", "menor", "i_bVI_bVII", 4, "i – ♭VI – ♭VII, para clímax"],
    ["marcha", "Marcha", "Épico", "menor", "andaluza", 4, "baja por pasos: i – ♭VII – ♭VI – v"]]
    .map(([clave, nombre, caracter, escala, progresion, cada, texto]) => ({clave, nombre, caracter, escala, progresion, cada, texto}));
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
  const api = {GRADOS, ESCALAS, LISTA, CARACTERES, firme, firmes, separar, de, bloque, puesta};
  if (typeof module !== "undefined") module.exports = api; else raiz.Combinaciones = api;
})(typeof window !== "undefined" ? window : globalThis);
