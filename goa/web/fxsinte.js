// Efectos de cada sinte de la Circuit (goa/fx_circuit.py): [clave, nombre, máximo].
const FX_SINTE = [["dist_tipo", "Distorsión: tipo", 6], ["dist", "Distorsión: nivel", 127], ["chorus_tipo", "Chorus o phaser", 1], ["chorus", "Chorus: nivel", 127],
  ["chorus_vel", "Chorus: velocidad", 127], ["chorus_fb", "Chorus: feedback", 127], ["chorus_prof", "Chorus: profundidad", 127],
  ["eq_graves", "EQ: graves", 127], ["eq_medios", "EQ: medios", 127], ["eq_agudos", "EQ: agudos", 127],
  ...[1, 2, 3, 4, 5, 6, 7, 8].map((k) => [`macro${k}`, `Macro ${k}`, 127])];
const FX_TIPOS = {dist_tipo: ["Diodo", "Válvula", "Clipper", "Cross-over", "Rectify", "Bit reducer", "Rate reducer"], chorus_tipo: ["Phaser", "Chorus"]};
// En estos el cero es el 64: bajo eso resta y sobre eso suma.
const FX_CERO = {chorus_fb: "sin feedback", eq_graves: "plano", eq_medios: "plano", eq_agudos: "plano"};
function textoFx(clave, v) {
  v = Number(v);
  if (v < 0) return "no lo toca";
  if (FX_TIPOS[clave]) return FX_TIPOS[clave][v];
  if (!(clave in FX_CERO)) return String(v);
  return v === 64 ? `0 (${FX_CERO[clave]})` : v > 64 ? `+${v - 64}` : `−${64 - v}`;
}
