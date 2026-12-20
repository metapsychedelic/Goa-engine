// Node: ejecuta la lógica real del selector con DOM y API simulados.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const ids = ["act_canal","act_canal_actual","act_canal_aviso","act_estado","act_cambios",
             "act_buscar","act_instalar","act_anterior"];
const nodes = Object.fromEntries(ids.map(id => [id, {disabled: false, hidden: false,
  textContent: "", value: id === "act_canal" ? "estable" : "", replaceChildren(...items) { this.items = items; }}]));
let activo = "estable", error = false, solicitudes = [];
const contexto = {
  $: id => nodes[id], el: (tag, args) => args, confirm: () => true, aviso: () => {},
  fetch: async ruta => {
    if (ruta === "/api/estado") return {ok: true, json: async () => ({inicio: 2})};
    const q = new URL(ruta, "http://local").searchParams;
    const destino = q.get("canal") || activo;
    return {ok: true, json: async () => ({git: true, version: "0.209.0", commit: "abcdef0",
      canal_instalado: activo, canal_destino: destino, servicio: true, hay_anterior: true,
      hay_nueva: activo !== destino, cambio_canal: activo !== destino, reinstala: destino === "respaldo",
      version_nueva: destino === "respaldo" ? "0.207.0" : "0.209.0", cambios: [],
      ...(error ? {error:"No hay conexión"} : {})})};
  },
  api: async (ruta, datos) => {
    solicitudes.push([ruta, datos.canal]); activo = datos.canal;
    return {ok: true, cambio: false, reinicia: false, version: "0.209.0"};
  },
  setTimeout, location: {reload: () => { throw Error("No debía reiniciar"); }}
};
const archivo = fs.readFileSync("goa/web/js/5-app.js","utf8").split("let externaVista = null;")[0];
vm.createContext(contexto);
vm.runInContext(archivo, contexto);
const esperar = () => new Promise(r => setImmediate(r));
(async () => {
  await esperar();
  assert.match(nodes.act_canal_actual.textContent, /Estable/);
  nodes.act_canal.value = "beta";
  nodes.act_canal.onchange();
  await esperar();
  assert.equal(nodes.act_instalar.hidden, false);
  assert.match(nodes.act_instalar.textContent, /Cambiar a Beta/);
  assert.doesNotMatch(nodes.act_instalar.textContent, /reiniciar/);
  nodes.act_instalar.onclick();
  await esperar();
  assert.deepEqual(solicitudes[0], ["/api/actualizar","beta"]);
  assert.match(nodes.act_canal_actual.textContent, /Beta/);
  nodes.act_canal.value = "respaldo";
  nodes.act_canal.onchange();
  await esperar();
  assert.match(nodes.act_instalar.textContent, /Restaurar respaldo/);
  assert.match(nodes.act_canal_aviso.textContent, /desaparecerá/);
  error = true;
  nodes.act_buscar.onclick();
  await esperar();
  assert.equal(nodes.act_instalar.hidden, true);
  assert.match(nodes.act_estado.textContent, /No hay conexión/);
  nodes.act_instalar.onclick(); await esperar();
  assert.equal(solicitudes.length, 1);
  console.log("Selector: cambio de canal, respaldo, error y rechazo de selección no consultada OK");
})().catch(e => { console.error(e); process.exitCode = 1; });
