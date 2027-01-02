# Shrub (FM-1): NRPN de la matriz de modulación

Leídos desde el editor web (https://shrub.audio/editor/), clic derecho en cada control
(muestra "NRPN n (MSB, LSB)"). El editor no entrega estos números de otra forma.
Fecha: 2026-12-19. NRPN = MSB*128 + LSB.

## Verificado (leído en el editor)

| Control                         | NRPN | MSB | LSB |
|---------------------------------|------|-----|-----|
| Slot 1, fuente (SOURCE)         | 65   | 0   | 65  |
| Slot 1, destino (DESTINATION)   | 66   | 0   | 66  |
| Slot 1, cantidad (AMOUNT)       | 67   | 0   | 67  |
| Slot 2, cantidad                | 70   | 0   | 70  |
| Slot 1, tipo (±, bipolar)       | 194  | 1   | 66  |
| Slot 2, tipo                    | 195  | 1   | 67  |
| Slot 9, cantidad                | 234  | 1   | 106 |
| Slot 16, cantidad               | 255  | 1   | 127 |
| Slot 1, aux source              | 298  | 2   | 42  |

## Reglas que salen de esos datos

- Slots 1 a 8 (s = 1..8): fuente = 65 + 3(s-1), destino = 66 + 3(s-1), cantidad = 67 + 3(s-1).
  Cantidad de los slots 1..8: 67, 70, 73, 76, 79, 82, 85, 88.
- Slots 9 a 16 (s = 9..16): cantidad = 234 + 3(s-9). Slot 16 = 255 coincide con la regla.
  Fuente = 232 + 3(s-9) y destino = 233 + 3(s-9) (deducido, no leído).
- Tipo (bipolar), slots 1..8: 194 + (s-1). Slots 9..16: probablemente 202 + (s-9) (NO verificado).
- Aux (4 campos por slot: aux source, modo, curva del slot, curva del aux):
  NRPN = 298 + 4(s-1) + campo, campo 0..3 (deducido del código del editor, solo slot 1 leído).

## Actualización del 1-1-2027

- Los demás números están en `goa/shrub.py`. Fuente y destino de los slots 9 a 16, y su tipo en 256 + (s-9) (no 202), ya leídos en el editor.
- Un valor de lista es su posición repartida entre 0 y 16383: el ítem i de N va en i/(N-1). El orden de las fuentes no es el del menú del editor: está en `FUENTES`.
- No tienen NRPN: qué efecto va en cada lugar del rack, los nombres de las macros y los dibujos a mano de los LFO.
