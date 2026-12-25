// --- Repartir en dos voces: una línea, dos pistas (cualquier máquina) ---
// Funciones puras (se prueban con node en pruebas/reparto.py). Notas: [t, nota, fuerza, largo] en
// pulsos (6 por paso, 96 por compás).

// Lo que suena de una región como una sola tira (con sus vueltas y su recorte).
function extenderNotas(notas, compases, recorte, pasos) {
  const L = compases * 96, desde = recorte * 6, total = pasos * 6, res = [];
  for (let base = -(desde % L); base < total; base += L) {
    for (const n of notas) {
      const t = base + n[0];
      if (t >= 0 && t < total) res.push([t, n[1], n[2], Math.min(n[3], total - t)]);
    }
  }
  return res.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
}

// Las notas pisadas o que empiezan juntas van en el mismo grupo: un deslice no se parte en dos.
function gruposLigados(notas) {
  const res = [];
  let fin = -1, ini = -1;
  for (const n of [...notas].sort((a, b) => a[0] - b[0] || a[1] - b[1])) {
    if (res.length && (n[0] < fin || n[0] === ini)) res[res.length - 1].push(n);
    else { res.push([n]); ini = n[0]; }
    fin = Math.max(fin, n[0] + n[3]);
  }
  return res;
}

// modo "gesto": lo ligado (slides) a la voz A, lo suelto a la B. Modo número: se turnan cada tantos
// pulsos (según dónde empieza cada grupo).
function repartirVoces(notas, modo, invertir) {
  const a = [], b = [];
  for (const g of gruposLigados(notas)) {
    const enA = modo === "gesto" ? g.length > 1 : Math.floor(g[0][0] / +modo) % 2 === 0;
    (enA !== !!invertir ? a : b).push(...g);
  }
  return [a, b];
}
