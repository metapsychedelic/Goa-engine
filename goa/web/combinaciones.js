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
  // Recorridos de tónica con su armonía: [clave, nombre, carácter, escala, progresión («» = quieta en la i), semitonos desde la
  // tónica, compases en cada una, cómo suena]. En cada escala solo van los saltos cercanos: 5 o 6 notas comunes de 7 con la
  // tónica que viene en frigio, menor y dórico (un tono, una cuarta o una quinta), y 4 o 5 en las orientales (terceras). También
  // al dar la vuelta. Los de «Con filo» se salen de esa regla a propósito. Los mide pruebas/tonicas.py.
  const TONICAS = [
    ["latido", "Latido", "Hipnótico", "frigio", "", [0, -2], 8, "baja un tono y vuelve; el riff no se mueve de su i"],
    ["ancla", "Ancla", "Hipnótico", "frigio", "", [0, 0, 0, -2], 4, "casi siempre en casa, con un tono abajo al cerrar"],
    ["columpio", "Columpio", "Hipnótico", "frigio", "", [0, 2, 0, -2], 4, "un tono arriba y uno abajo, siempre pasando por casa"],
    ["faros", "Dos faros", "Hipnótico", "frigio", "i_bII", [0, 5], 8, "va y viene entre dos tónicas a una cuarta: el salto más suave"],
    ["cueva", "Cueva", "Oscuro", "frigio", "i_bII", [0, -5], 8, "cae a la cuarta de abajo y vuelve"],
    ["bajada", "Bajada", "Oscuro", "frigio", "pedal_VII", [0, -2, -4, -2], 8, "baja dos tonos por pasos y sube de vuelta"],
    ["noria", "Noria", "Oscuro", "frigio", "", [0, 5, 3, -2], 4, "da la vuelta entera sin un salto lejano"],
    ["sotano", "Sótano", "Oscuro", "frigio", "", [0, -2, 0, -5], 4, "dos caídas, la segunda más honda"],
    ["orbita_t", "Órbita lenta", "Oscuro", "frigio", "drone_modal", [0, -5, -3, 2], 8, "la vuelta larga, con acordes a cada lado de la i"],
    ["minarete", "Minarete", "Misterioso", "frigio_dominante", "", [0, 3], 8, "Hijaz que sube una tercera menor"],
    ["duna", "Duna", "Misterioso", "frigio_dominante", "pedal_VII", [0, -3], 8, "Hijaz que baja una tercera menor"],
    ["danza", "Danza", "Misterioso", "frigio_dominante", "", [0, 3, 0, -3], 4, "una tercera arriba y una abajo, por casa"],
    ["espiral", "Espiral", "Misterioso", "frigio_dominante", "", [0, 3, 6, -3], 4, "sube siempre la misma tercera hasta volver a casa"],
    ["ofrenda", "Ofrenda", "Misterioso", "menor_armonica", "i_v", [0, -3], 8, "menor armónica, con su V que tira a la raíz"],
    ["cumbre", "Cumbre", "Épico", "menor", "i_bVI_bVII", [0, 2], 8, "sube un tono, para clímax"],
    ["ascenso", "Ascenso", "Épico", "menor", "i_v_bVI_bVII", [0, 2, 4, 2], 8, "sube dos tonos por pasos y baja"],
    ["cruzada", "Cruzada", "Épico", "menor", "andaluza", [0, 5, 3, -2], 8, "la vuelta entera, con la bajada andaluza en cada tónica"],
    ["nube", "Nube", "Psy chill", "dorico", "i_IV", [0, -2], 8, "abierta, baja un tono y vuelve"],
    ["litoral", "Litoral", "Psy chill", "dorico", "i_IV_i_bVII", [0, 5, 0, -2], 8, "una cuarta arriba, un tono abajo, siempre por casa"],
    ["filo", "Filo", "Con filo (más tensión)", "frigio", "", [0, 1], 8, "medio tono arriba: el choque clásico, comparten 2 notas"],
    ["pozo", "Pozo", "Con filo (más tensión)", "frigio", "", [0, -1], 8, "medio tono abajo: se hunde"],
    ["navaja", "Navaja", "Con filo (más tensión)", "frigio", "", [0, 1, 0, -2], 4, "medio tono arriba y un tono abajo"],
    ["prisma", "Prisma", "Con filo (más tensión)", "doble_armonica", "", [0, -4, 4], 8, "doble armónica por terceras mayores"],
    // Oscuro y misterioso, como lo pide el usuario: cada tónica más grave que la anterior hasta llegar a la original, una octava
    // abajo (−12). El cambio es directo: un acorde puente subiría justo antes de bajar.
    ["fosa", "Fosa", "Oscuro y misterioso", "frigio", "", [0, -2, -7, -12], 8, "frigio que se hunde por pasos hasta su propia raíz, una octava abajo"],
    ["grieta", "Grieta", "Oscuro y misterioso", "frigio", "", [0, -5, -7, -12], 8, "cae a un locrio sin suelo, sigue bajando en frigio y llega a casa", ["frigio", "locrio", "frigio", "frigio"], "octava"],
    ["remolino", "Remolino", "Oscuro y misterioso", "frigio_dominante", "", [0, -3, -6, -9, -12, -12, -12, -12], 4, "Hijaz que gira hacia abajo por terceras menores y se queda en el fondo"],
    ["hundido", "Templo hundido", "Oscuro y misterioso", "frigio_dominante", "", [0, -7, -7, -12], 8, "Hijaz, húngara menor, menor armónica y de vuelta a Hijaz en lo grave", ["frigio_dominante", "hungara_menor", "menor_armonica", "frigio_dominante"]],
    ["tres_pisos", "Tres pisos", "Oscuro y misterioso", "doble_armonica", "", [0, -4, -8, -12], 8, "doble armónica que baja por terceras mayores: la más extraña"],
    ["sumergida", "Sumergida", "Oscuro y misterioso", "frigio", "", [0, -2, -7, -12], 8, "baja sin salir de las mismas 7 notas: la más suave", ["frigio", "dorico", "menor", "frigio"]],
    ["marea_baja", "Marea baja", "Oscuro y misterioso", "frigio", "", [0, -5, -7, -2], 8, "toca fondo a la mitad y sube de vuelta a la altura original"],
    // Oscuros por color: cambian de a una nota entre las escalas más cerradas. Donde hay locrio (sin quinta justa) el pad va en octavas.
    ["niebla", "Niebla", "Oscuro por color", "frigio", "", [0, 0], 8, "de frigio a locrio en la misma casa: solo se hunde la quinta", ["frigio", "locrio"], "octava"],
    ["catacumba", "Catacumba", "Oscuro por color", "locrio", "", [0, 5], 8, "parte sin quinta, en locrio, y se afirma en el frigio de una cuarta arriba: las mismas 7 notas", ["locrio", "frigio"], "octava"],
    ["penumbra", "Penumbra", "Oscuro por color", "frigio", "", [0, 0, 5], 8, "frigio, se le hunde la quinta y sale por el frigio de una cuarta arriba", ["frigio", "locrio", "frigio"], "octava"],
    ["umbral", "Umbral", "Oscuro por color", "frigio", "", [0, 0, 0, 0], 8, "la misma casa se tuerce de a una nota: frigio, Hijaz, doble armónica, y vuelve", ["frigio", "frigio_dominante", "doble_armonica", "frigio_dominante"]],
    ["cripta", "Cripta", "Oscuro por color", "doble_armonica", "", [0, 5, 0], 8, "doble armónica, húngara menor a la cuarta y regreso por Hijaz", ["doble_armonica", "hungara_menor", "frigio_dominante"]],
    ["zigurat", "Zigurat", "Oscuro por color", "frigio_dominante", "", [0, 5, 5], 8, "Hijaz, y una cuarta arriba húngara menor que se ablanda en menor armónica", ["frigio_dominante", "hungara_menor", "menor_armonica"]],
    ["aquelarre", "Aquelarre", "Oscuro por color", "hungara_menor", "i_v", [0, 0], 8, "i – v en húngara menor y en menor armónica", ["hungara_menor", "menor_armonica"]],
    // Cada tónica con su escala (al final, las de cada una). Misma casa: comparten 6 notas y cambia el color. Otra casa: las que
    // tienen las mismas 7 notas (frigio con menor a la cuarta, dórico un tono abajo o lidio medio tono arriba; Hijaz con menor armónica a la cuarta).
    ["velo", "Velo", "Misma casa, otra escala", "frigio", "i_bII", [0, 0], 8, "de frigio a Hijaz: solo sube la tercera", ["frigio", "frigio_dominante"]],
    ["eclipse", "Eclipse", "Misma casa, otra escala", "menor", "pedal_VII", [0, 0], 8, "de menor a frigio: baja la segunda y se oscurece", ["menor", "frigio"]],
    ["amanecer", "Amanecer", "Misma casa, otra escala", "menor", "i_IV", [0, 0], 8, "de menor a dórico: se abre", ["menor", "dorico"]],
    ["altar", "Altar", "Misma casa, otra escala", "menor", "i_IV", [0, 0], 8, "de menor a menor armónica: entra la séptima mayor", ["menor", "menor_armonica"]],
    ["joya", "Joya", "Misma casa, otra escala", "frigio_dominante", "i_bII", [0, 0], 8, "de Hijaz a doble armónica", ["frigio_dominante", "doble_armonica"]],
    ["velos", "Tres velos", "Misma casa, otra escala", "frigio", "", [0, 0, 0, 0], 4, "el mismo riff en frigio, Hijaz, frigio y menor", ["frigio", "frigio_dominante", "frigio", "menor"]],
    ["cielo", "Mismo cielo", "Otra casa, otra escala", "frigio", "pedal_VII", [0, 5], 8, "frigio y el menor de una cuarta arriba: las mismas 7 notas", ["frigio", "menor"]],
    ["reflejo", "Reflejo", "Otra casa, otra escala", "frigio", "", [0, -2], 8, "frigio y el dórico de un tono abajo: las mismas 7 notas", ["frigio", "dorico"]],
    ["ventana", "Ventana", "Otra casa, otra escala", "frigio", "", [0, 1], 8, "medio tono arriba sin choque: lidio, las mismas 7 notas", ["frigio", "lidio"]],
    ["santuario", "Santuario", "Otra casa, otra escala", "frigio_dominante", "i_IV", [0, 5], 8, "Hijaz y la menor armónica de una cuarta arriba: las mismas 7 notas", ["frigio_dominante", "menor_armonica"]],
    ["palacio", "Palacio", "Otra casa, otra escala", "doble_armonica", "", [0, 5], 8, "doble armónica y húngara menor: las mismas 7 notas, bien oriental", ["doble_armonica", "hungara_menor"]],
    ["travesia", "Travesía", "Otra casa, otra escala", "frigio", "", [0, 5, -2, 0], 8, "sale por casas de las mismas 7 notas y vuelve a casa en Hijaz", ["frigio", "menor", "dorico", "frigio_dominante"]]]
    .map(([clave, nombre, caracter, escala, progresion, notas, cada, texto, escalas, acorde]) => ({clave, nombre, caracter, escala, progresion, notas, cada, texto, ...(escalas ? {escalas} : {}), ...(acorde ? {acorde} : {})}));
  const escalasDe = (c) => (c.escalas ? c.escalas.map((e) => (e === c.escala ? "" : e)) : c.notas.map(() => ""));
  // Lo que cambia en los dos bloques: el de tónica y el de armonía que va debajo. Con tónicas de 8 compases, el último va al acorde puente.
  const tonica = (c) => ({notas: c.notas.slice(), cada: c.cada, fase: 0, modo: "cambia", acordes: true, anuncia: false, puente: c.cada >= 8 && c.caracter !== "Oscuro y misterioso", escalas: escalasDe(c)});
  const armoniaDe = (c) => ({...bloque({escala: c.escala, progresion: c.progresion || "i_bII", cada: 2}), acordes: c.progresion ? "" : "0", acorde: c.acorde || "quintas"});
  const tonicaPuesta = (d, arm) => { const b = arm || {}; return (TONICAS.find((c) => d.modo === "cambia" && c.cada === d.cada && c.notas.join() === (d.notas || []).join() && escalasDe(c).join() === c.notas.map((_, i) => (d.escalas || [])[i] || "").join() && c.escala === b.escala && (c.progresion ? !b.acordes && c.progresion === b.progresion : b.acordes === "0")) || {}).clave || ""; };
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
  function mover(clave, dir, l = LISTA) {
    const i = l.findIndex((c) => c.clave === clave);
    return l[i < 0 ? (dir > 0 ? 0 : l.length - 1) : (i + dir + l.length) % l.length];
  }
  // El menú por carácter con ‹ ›, igual en las tres pantallas. `elegir` recibe la combinación.
  function menu(valor, elegir, rotulo, l = LISTA) {
    const nodo = (tag, props, hijos) => { const e = Object.assign(document.createElement(tag), props); e.append(...(hijos || [])); return e; };
    const s = nodo("select", {ariaLabel: rotulo, onchange: () => { const c = l.find((x) => x.clave === s.value); if (c) elegir(c); }},
      [nodo("option", {value: "", textContent: "Elegir por carácter…"}), ...[...new Set(l.map((c) => c.caracter))].map((t) => nodo("optgroup", {label: t},
        l.filter((c) => c.caracter === t).map((c) => nodo("option", {value: c.clave, textContent: c.nombre, title: c.texto}))))]);
    s.value = valor || "";
    s.style.cssText = "flex:1;min-width:0;width:auto";
    const flecha = (txt, dir, dicho) => nodo("button", {type: "button", textContent: txt, title: dicho, ariaLabel: `${dicho}: ${rotulo}`, onclick: () => elegir(mover(s.value, dir, l))});
    const caja = nodo("div", {}, [flecha("‹", -1, "Combinación anterior"), s, flecha("›", 1, "Combinación siguiente")]);
    caja.style.cssText = "display:flex;gap:6px;align-items:center;min-width:0;flex:1";
    return caja;
  }
  const api = {mover, menu, GRADOS, ESCALAS, LISTA, CARACTERES, firme, firmes, separar, de, bloque, puesta, TONICAS, tonica, armoniaDe, tonicaPuesta};
  if (typeof module !== "undefined") module.exports = api; else raiz.Combinaciones = api;
})(typeof window !== "undefined" ? window : globalThis);
