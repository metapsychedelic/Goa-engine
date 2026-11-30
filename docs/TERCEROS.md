# Código e ideas de terceros

## Código portado

### Marbles — Mutable Instruments (Émilie Gillet), licencia MIT

El estilo de secuencia **Marbles** (`goa/generador.py`, funciones `marbles_*`, `_marbles` y
`mutar_marbles`) es un port a Python de la sección X del módulo Marbles: el mapa de dispersión y
sesgo a una distribución beta (`marbles/resources/lookup_tables.py`), los extremos degenerado y
de Bernoulli (`marbles/random/output_channel.cc`) y el cuantizador por niveles de peso
(`marbles/random/quantizer.cc`). El Déjà vu (`goa/dejavu.py`) sigue la idea de
`marbles/random/random_sequence.h`, reescrita.

Fuente: https://github.com/pichenettes/eurorack

```
Copyright 2015 Emilie Gillet.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```

## Ideas (reescritas, sin copiar código)

- **PsyMelody** (EDEN, AGPLv3) — pesos de intervalos por subgénero → «Carácter de la melodía».
- **Phosphene** (René Weller, AGPLv3) — la ♭2 como nota vecina, modo según la energía,
  ácido estricto, operadores de variación del motivo, reglas del género sobre lo aprendido.
- **Subsequence** (AGPLv3) — inercia melódica de Narmour; grafo de acordes con atracción.
- **Modelos de orden variable** (IDyOM, Pearce) — memoria del modelo del piano roll (PPM).
- **Teoría neo-riemanniana** (Cohn 1998) — P, L, R en la Obertura y «una nota por vez» en los pads.
- **Fugue Machine** (Alexandernaut, comercial) — varios cabezales sobre una melodía → «Canon».
- **Kria** (monome) — polimetría por parámetro.
