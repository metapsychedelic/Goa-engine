/**
 * PsyGoaEngine v3.9.0 — 100% Beat-Locked 1/16 & 1/32 Production Suite (Zero Beat-Breaking Triplets)
 *
 * Key Fixes in v3.3.0:
 *   1. Strict Beat / Offbeat Flow in `narrative_talking_lead`:
 *      - Removed all triplets (`1/8T`) and fractional `1.5`-step cursor drifts that pushed phrases off-beat.
 *      - Every clause anchor (Long / Medium note) now launches STRICTLY on a Beat (`step % 4 === 0`, e.g. Bar 1 Beat 1)
 *        or clean Offbeat (`step % 4 === 2`, the `&` of the beat), and uses even-aligned durations (`2, 4, 6` steps)
 *        so its 9 Response Figures also lock squarely into the 4/4 groove without ever breaking the beat flow.
 *      - Preserves explicit `m5` Macro: `Desvío de Raíz en Largas (%)` (`0%` = 100% Root-locked long notes).
 *   2. Global Binary 1/16 & 1/32 Precision (Zero Triplets across all 12 Specialists):
 *      - Removed `1/8T` (160t) and `1/24` (80t) subdivisions from Bassline, FM Grid, Riser, and Mode 10.
 *      - Mode 10 is now `psy_call_response_duet` (Dual-Register Question & Answer Riff in 1/16 & 1/32).
 *   3. `hypnotic_drone_ostinato` Rebuilt for High Seed-to-Seed Variety:
 *      - Replaced the overly dense 16-step wall with 8 distinct carved rhythmic archetypes (Morse pockets,
 *        Euclidean rhythms, Industrial Gallops, Offbeat Stutters, 32-step Call/Answer) + seed-varied base octave/fifth
 *        and distinct gate/velocity grooves so every new seed mutates unmistakably.
 */

(function(global) {
  'use strict';

  const PLUGIN_META = {
    id: 'psygoa-specialist-v3',
    name: 'PsyGoaEngine v3.9 (14-Specialist Psy/Goa & Galactic Enigma Suite)',
    version: '3.9.0',
    author: 'PsyGoaGen',
    type: 'midi-single-track-generator',
    ppq: 480,
    channelAgnostic: true,
    supportsReferenceContext: true,
    modes: [
      'narrative_talking_lead',
      'newschool_goa_spiral',
      'classic_goa_lead',
      'authentic_tb303',
      'scifi_fullon_riff',
      'rolling_groovy_bass',
      'fm_squelch_grid',
      'context_counterpoint',
      'trance_gate_pad_stabs',
      'psy_call_response_duet',
      'hypnotic_drone_ostinato',
      'riser_transition_fill',
      'hommega_piercing_lead',
      'galactic_enigma_voyage'
    ]
  };

  // ==================== 1. DETERMINISTIC PRNG ====================
  function cyrb128(str) {
    let h1 = 1779033703, h2 = 3144134277, h3 = 1013904242, h4 = 2773480762;
    for (let i = 0, k; i < str.length; i++) {
      k = str.charCodeAt(i);
      h1 = h2 ^ Math.imul(h1 ^ k, 597399067);
      h2 = h3 ^ Math.imul(h2 ^ k, 2869860233);
      h3 = h4 ^ Math.imul(h3 ^ k, 951274213);
      h4 = h1 ^ Math.imul(h4 ^ k, 2716044179);
    }
    h1 = Math.imul(h3 ^ (h1 >>> 18), 597399067);
    h2 = Math.imul(h4 ^ (h2 >>> 22), 2869860233);
    h3 = Math.imul(h1 ^ (h3 >>> 17), 951274213);
    h4 = Math.imul(h2 ^ (h4 >>> 19), 2716044179);
    return [(h1^h2^h3^h4)>>>0, (h2^h1)>>>0, (h3^h1)>>>0, (h4^h1)>>>0];
  }

  function sfc32(a, b, c, d) {
    return function() {
      a >>>= 0; b >>>= 0; c >>>= 0; d >>>= 0;
      let t = (a + b) | 0;
      a = b ^ (b >>> 9);
      b = (c + (c << 3)) | 0;
      c = (c << 21) | (c >>> 11);
      d = (d + 1) | 0;
      t = (t + d) | 0;
      c = (c + t) | 0;
      return (t >>> 0) / 4294967296;
    };
  }

  function createRng(seedStr) {
    const seed = cyrb128(String(seedStr));
    const next = sfc32(seed[0], seed[1], seed[2], seed[3]);
    return {
      next,
      range: (min, max) => min + next() * (max - min),
      int: (min, max) => Math.floor(min + next() * (max - min + 1)),
      bool: (prob = 0.5) => next() < prob,
      pick: (arr) => arr[Math.floor(next() * arr.length)],
      shuffle: (arr) => {
        const copy = arr.slice();
        for (let i = copy.length - 1; i > 0; i--) {
          const j = Math.floor(next() * (i + 1));
          const tmp = copy[i]; copy[i] = copy[j]; copy[j] = tmp;
        }
        return copy;
      },
      weightedPick: (items, weights) => {
        const total = weights.reduce((s, w) => s + w, 0);
        let r = next() * total;
        for (let i = 0; i < items.length; i++) {
          r -= weights[i];
          if (r <= 0) return items[i];
        }
        return items[items.length - 1];
      }
    };
  }

  function clamp(v, min, max) { return Math.max(min, Math.min(max, v)); }

  function foldToRegister(midi, minMidi, maxMidi) {
    let p = midi;
    while (p < minMidi) p += 12;
    while (p > maxMidi) p -= 12;
    return clamp(p, minMidi, maxMidi);
  }

  function euclideanMask(pulses, steps, rot = 0) {
    const out = new Array(steps).fill(false);
    for (let i = 0; i < steps; i++) {
      if (((i * pulses) % steps) < pulses) out[(i + rot) % steps] = true;
    }
    return out;
  }

  // ==================== 2. SCALES & 12 BEAT-LOCKED SPECIALIST SCHEMAS ====================
  const SCALES = {
    phrygian_dominant: { name: 'Frigia Dominante (Goa / Hijaz)',    intervals: [0, 1, 4, 5, 7, 8, 10] },
    double_harmonic:   { name: 'Doble Armónica (Byzantine Goa)',    intervals: [0, 1, 4, 5, 7, 8, 11] },
    phrygian_natural:  { name: 'Frigia Natural (Oscura / Psy)',     intervals: [0, 1, 3, 5, 7, 8, 10] },
    harmonic_minor:    { name: 'Menor Armónica (Euphoric New Goa)', intervals: [0, 2, 3, 5, 7, 8, 11] },
    hungarian_minor:   { name: 'Menor Húngara (Oriental Spiral)',   intervals: [0, 2, 3, 6, 7, 8, 11] },
    tritone_scifi:     { name: 'Frigia Tritono (Xerox Sci-Fi)',     intervals: [0, 1, 3, 6, 7, 8, 10] },
    dorian_groovy:     { name: 'Dórica Psicodélica (Prog / Groove)',intervals: [0, 2, 3, 5, 7, 9, 10] },
    lydian_scifi:      { name: 'Lidia Dominante (#4 Overtone Sci-Fi)',intervals: [0, 2, 4, 6, 7, 9, 10] },
    minor_maj7_enigma: { name: 'Menor-Mayor Cinética (Enigma Maj7)',  intervals: [0, 2, 3, 5, 7, 9, 11] },
    dorian_sharp4:     { name: 'Dórica #4 Alienígena (Deep Space)',   intervals: [0, 2, 3, 6, 7, 9, 10] }
  };

  function quantizeDegree(rootMidi, scaleId, degreeIndex, octaveOffset = 0) {
    const scale = SCALES[scaleId] || SCALES.phrygian_dominant;
    const len = scale.intervals.length;
    const oct = Math.floor(degreeIndex / len) + octaveOffset;
    const idx = ((degreeIndex % len) + len) % len;
    return rootMidi + oct * 12 + scale.intervals[idx];
  }

  // 9 Beat-Locked 1/16 & 1/32 Response Figures (ZERO triplets, ZERO fractional step drift!)
  const NARRATIVE_RESPONSES = {
    two_shorts_snap:   '2 Cortas Secas (1/16)',
    four_shorts_drive: '4 Semicorcheas Directas',
    phrygian_mordent:  'Mordente Frigio (4 notas)',
    cascade_arp_down:  'Mini-Arp Descendente',
    spiral_arp_up:     'Mini-Arp Ascendente',
    pedal_elastic:     'Riff Pedal Elástico',
    offbeat_double:    'Rebote Offbeat Sincopado',
    acid_snake_glide:  'Serpiente Legato Glide',
    octave_whip_32:    'Latigazo Octava + 1/32'
  };

  const MODES = {
    narrative_talking_lead: {
      id: 'narrative_talking_lead',
      category: 'lead',
      name: '01 Narrative Talking Lead (En Beat/Offbeat + 9 Respuestas + Aire)',
      shortName: 'Narrative Talking Lead',
      badge: '🗣️ 01 Lead Narrativo',
      subDesc: '100% Clavado a Beat/Offbeat • Control % Raíz + 9 Respuestas 1/16',
      synthVoice: 'narrative_lead',
      polyphonic: false,
      defaultBpm: 142, bpmRange: [138, 147],
      defaultScale: 'phrygian_dominant',
      scalePool: ['phrygian_dominant', 'double_harmonic', 'hungarian_minor', 'harmonic_minor', 'phrygian_natural'],
      macroSchema: [
        { key: 'm1', label: 'Aire y Respiro (Silencio)',       min: 0.20, max: 0.80, def: 0.45 },
        { key: 'm2', label: 'Duración Notas Largas (2/4/6)',   min: 0.20, max: 0.95, def: 0.58 },
        { key: 'm3', label: 'Variedad / Complejidad Respuesta',min: 0.10, max: 1.00, def: 0.65 },
        { key: 'm4', label: 'Expresión Slides & Filtro',       min: 0.05, max: 0.95, def: 0.54 },
        { key: 'm5', label: 'Desvío de Raíz en Largas (%)',    min: 0.00, max: 1.00, def: 0.20 }
      ]
    },
    newschool_goa_spiral: {
      id: 'newschool_goa_spiral',
      category: 'lead',
      name: '02 New School Goa Spiral (Jaraluca / Filteria / Suntrip)',
      shortName: 'New Goa Spiral (Jaraluca)',
      badge: '🌌 02 New Goa Spiral',
      subDesc: 'Jaraluca • Filteria (Espirales 1/16 continuas + Pedal Interno)',
      synthVoice: 'newschool_lead',
      polyphonic: false,
      defaultBpm: 145, bpmRange: [142, 149],
      defaultScale: 'harmonic_minor',
      scalePool: ['phrygian_dominant', 'harmonic_minor', 'phrygian_natural', 'double_harmonic', 'hungarian_minor'],
      macroSchema: [
        { key: 'm1', label: 'Flujo Espiral (Continuidad)', min: 0.50, max: 0.98, def: 0.88 },
        { key: 'm2', label: 'Polirritmia (6 / 8 / 12)',    min: 0.00, max: 1.00, def: 0.65 },
        { key: 'm3', label: 'Apertura Cósmica (Octavas)',  min: 0.10, max: 0.95, def: 0.58 },
        { key: 'm4', label: 'Evolución Armónica Interna',  min: 0.10, max: 0.95, def: 0.70 },
        { key: 'm5', label: 'Ancla Pedal Tónica Interno',  min: 0.00, max: 0.85, def: 0.30 }
      ]
    },
    classic_goa_lead: {
      id: 'classic_goa_lead',
      category: 'lead',
      name: '03 Classic Goa 90s Lead (Astral / Pleiadians / Etnica)',
      shortName: 'Classic Goa 90s Lead',
      badge: '🕉️ 03 Classic Goa 90s',
      subDesc: 'Astral • Pleiadians • Transwave (6 Moldes 90s en 1/16 + % Raíz)',
      synthVoice: 'goa_lead',
      polyphonic: false,
      defaultBpm: 142, bpmRange: [138, 146],
      defaultScale: 'phrygian_dominant',
      scalePool: ['phrygian_dominant', 'double_harmonic', 'harmonic_minor'],
      macroSchema: [
        { key: 'm1', label: 'Densidad de Notas',           min: 0.30, max: 0.94, def: 0.72 },
        { key: 'm2', label: 'Canto / Sustain (Holds)',     min: 0.05, max: 0.90, def: 0.48 },
        { key: 'm3', label: 'Tensión Oriental (b2/b6)',    min: 0.10, max: 0.95, def: 0.62 },
        { key: 'm4', label: 'Legato Slides & Giro',        min: 0.05, max: 0.90, def: 0.42 },
        { key: 'm5', label: 'Desvío de Raíz en Canto (%)', min: 0.00, max: 1.00, def: 0.25 }
      ]
    },
    authentic_tb303: {
      id: 'authentic_tb303',
      category: 'acid_riff',
      name: '04 Authentic TB-303 Acid (Memoria 32 Pasos Multi-Topología)',
      shortName: 'TB-303 Acid Line',
      badge: '🧪 04 TB-303 Acid',
      subDesc: '4 Topologías 303 • Pedal Tónica + Ties + Accents + Slides Reales',
      synthVoice: 'acid_303',
      polyphonic: false,
      defaultBpm: 143, bpmRange: [138, 148],
      defaultScale: 'phrygian_dominant',
      scalePool: ['phrygian_dominant', 'phrygian_natural', 'double_harmonic', 'tritone_scifi'],
      macroSchema: [
        { key: 'm1', label: 'Densidad / Ties (Gate)',     min: 0.30, max: 0.94, def: 0.72 },
        { key: 'm2', label: 'Ancla Pedal Tónica (%)',     min: 0.25, max: 0.95, def: 0.65 },
        { key: 'm3', label: 'Cantidad de Slides (Glide)', min: 0.05, max: 0.88, def: 0.48 },
        { key: 'm4', label: 'Mordida Accents & Octava',   min: 0.10, max: 0.95, def: 0.64 },
        { key: 'm5', label: 'Mutación Compás Par (2 y 4)',min: 0.00, max: 1.00, def: 0.45 }
      ]
    },
    scifi_fullon_riff: {
      id: 'scifi_fullon_riff',
      category: 'acid_riff',
      name: '05 Sci-Fi / Full-On Riff (Xerox & Freeman / Tristan)',
      shortName: 'Sci-Fi / Full-On Riff',
      badge: '⚡ 05 Sci-Fi Riff',
      subDesc: 'Xerox & Freeman • Tristan (6 Moldes 1/16 + Pedal & Tritono)',
      synthVoice: 'scifi_riff',
      polyphonic: false,
      defaultBpm: 145, bpmRange: [142, 149],
      defaultScale: 'tritone_scifi',
      scalePool: ['tritone_scifi', 'phrygian_natural', 'phrygian_dominant'],
      macroSchema: [
        { key: 'm1', label: 'Impulso Rítmico (Densidad)', min: 0.30, max: 0.90, def: 0.64 },
        { key: 'm2', label: 'Tensión Sci-Fi (Tritono/b2)',min: 0.15, max: 0.95, def: 0.68 },
        { key: 'm3', label: 'Cortes Sincopados (Pocket)', min: 0.10, max: 0.90, def: 0.54 },
        { key: 'm4', label: 'Latigazo Octava & Slides',   min: 0.05, max: 0.90, def: 0.52 },
        { key: 'm5', label: 'Fuerza Pedal Raíz (%)',      min: 0.20, max: 0.90, def: 0.58 }
      ]
    },
    rolling_groovy_bass: {
      id: 'rolling_groovy_bass',
      category: 'foundation',
      name: '06 Rolling & Groovy Bassline (100% Binario 1/16)',
      shortName: 'Psy Bassline (1/16)',
      badge: '🔊 06 Rolling Bass',
      subDesc: 'Offbeat • 3 Galopes 1/16 • Full Rolling K-b-b-b (Cero Tresillos)',
      synthVoice: 'psy_bass',
      polyphonic: false,
      defaultBpm: 145, bpmRange: [136, 152],
      defaultScale: 'phrygian_natural',
      scalePool: ['phrygian_natural', 'phrygian_dominant', 'harmonic_minor', 'dorian_groovy'],
      macroSchema: [
        { key: 'm1', label: 'Patrón (0=Off, 0.5=Galop, 1=Roll)',min: 0.00, max: 1.00, def: 0.82 },
        { key: 'm2', label: 'Curva Sidechain Velocity',         min: 0.10, max: 0.95, def: 0.74 },
        { key: 'm3', label: 'Rebote Octava (+12 Offbeat)',      min: 0.00, max: 0.85, def: 0.26 },
        { key: 'm4', label: 'Notas de Paso Cierre (b7/b2)',     min: 0.00, max: 0.90, def: 0.40 },
        { key: 'm5', label: 'Largo de Gate (Punch → Fat)',      min: 0.38, max: 0.82, def: 0.56 }
      ]
    },
    fm_squelch_grid: {
      id: 'fm_squelch_grid',
      category: 'dialogue',
      name: '07 FM Squelch & Grid Perc (1/16 & 1/32 Binario Puro)',
      shortName: 'FM Squelch & Grid',
      badge: '👽 07 FM Grid 16/32',
      subDesc: 'Ráfagas 1/16 & 1/32 • Matrix S&H • Ping-Pong (Cero Tresillos)',
      synthVoice: 'fm_grid',
      polyphonic: false,
      defaultBpm: 148, bpmRange: [144, 175],
      defaultScale: 'tritone_scifi',
      scalePool: ['tritone_scifi', 'phrygian_natural', 'hungarian_minor'],
      macroSchema: [
        { key: 'm1', label: 'Frecuencia de Ráfagas',       min: 0.18, max: 0.88, def: 0.50 },
        { key: 'm2', label: 'Mordida 1/32 (Ratchets)',     min: 0.00, max: 1.00, def: 0.52 },
        { key: 'm3', label: 'Dispersión Ping-Pong Octava', min: 0.10, max: 0.95, def: 0.56 },
        { key: 'm4', label: 'Respeto a Pista Referencia',  min: 0.00, max: 1.00, def: 0.88 },
        { key: 'm5', label: 'Ancla Tónica vs Tensión (%)', min: 0.10, max: 0.95, def: 0.62 }
      ]
    },
    context_counterpoint: {
      id: 'context_counterpoint',
      category: 'dialogue',
      name: '08 Context-Aware Counterpoint (5 Modos Entrelazados 1/16)',
      shortName: 'Smart Counterpoint',
      badge: '🔀 08 Contrapunto',
      subDesc: 'Hocket • Canon 3/16 • Canon 1/8 • Tejido Contrario • Espejo',
      synthVoice: 'counter_lead',
      polyphonic: false,
      defaultBpm: 143, bpmRange: [136, 148],
      defaultScale: 'phrygian_dominant',
      scalePool: ['phrygian_dominant', 'harmonic_minor', 'double_harmonic', 'phrygian_natural'],
      macroSchema: [
        { key: 'm1', label: 'Actividad de Respuesta',      min: 0.25, max: 0.90, def: 0.60 },
        { key: 'm2', label: 'Técnica (Hocket/Canon/Weave)',min: 0.00, max: 1.00, def: 0.45 },
        { key: 'm3', label: 'Consonancia vs Color Modal',  min: 0.10, max: 0.90, def: 0.38 },
        { key: 'm4', label: 'Separación Anti-Choque (Ref)',min: 0.20, max: 1.00, def: 0.90 },
        { key: 'm5', label: 'Sustain / Legato de Frase',   min: 0.10, max: 0.90, def: 0.46 }
      ]
    },
    trance_gate_pad_stabs: {
      id: 'trance_gate_pad_stabs',
      category: 'foundation',
      name: '09 Trance-Gate Pad & Psy Stabs (Chopper 1/16 + Offbeat Stabs)',
      shortName: 'Trance-Gate & Stabs',
      badge: '🎹 09 Gate Pad & Stabs',
      subDesc: 'Acordes Modales 3-4 Notas • Choppers 1/16 y Stabs Offbeat',
      synthVoice: 'poly_pad_stab',
      polyphonic: true,
      defaultBpm: 142, bpmRange: [134, 148],
      defaultScale: 'phrygian_dominant',
      scalePool: ['phrygian_dominant', 'harmonic_minor', 'phrygian_natural', 'double_harmonic'],
      macroSchema: [
        { key: 'm1', label: 'Estilo (0=Stabs → 1=Gate Pad)',min: 0.00, max: 1.00, def: 0.68 },
        { key: 'm2', label: 'Densidad Rítmica Chopper',     min: 0.20, max: 0.94, def: 0.64 },
        { key: 'm3', label: 'Color Acorde (5ta → Frigio)',  min: 0.00, max: 1.00, def: 0.56 },
        { key: 'm4', label: 'Progresión (Estático → 4Acord)',min: 0.00, max: 1.00, def: 0.55 },
        { key: 'm5', label: 'Extensión Aguda / Voicing',    min: 0.00, max: 1.00, def: 0.45 }
      ]
    },
    psy_call_response_duet: {
      id: 'psy_call_response_duet',
      category: 'dialogue',
      name: '10 Call & Response Riff Duet (Pregunta Grave ↔ Respuesta Aguda 1/16)',
      shortName: 'Call & Response Riff',
      badge: '🎭 10 Call & Resp Riff',
      subDesc: 'Infected • Logic Bomb • Full-On (Pregunta Beat 1 ↔ Respuesta Beat 3)',
      synthVoice: 'scifi_riff',
      polyphonic: false,
      defaultBpm: 145, bpmRange: [140, 149],
      defaultScale: 'phrygian_dominant',
      scalePool: ['phrygian_dominant', 'tritone_scifi', 'phrygian_natural', 'harmonic_minor'],
      macroSchema: [
        { key: 'm1', label: 'Densidad del Diálogo',        min: 0.30, max: 0.90, def: 0.64 },
        { key: 'm2', label: 'Contraste Octava (Call/Resp)',min: 0.20, max: 1.00, def: 0.72 },
        { key: 'm3', label: 'Agresividad Respuesta (1/32)',min: 0.00, max: 0.95, def: 0.48 },
        { key: 'm4', label: 'Slides & Mordida Ácida',      min: 0.05, max: 0.95, def: 0.54 },
        { key: 'm5', label: 'Desvío de Raíz en Call (%)',  min: 0.00, max: 1.00, def: 0.22 }
      ]
    },
    hypnotic_drone_ostinato: {
      id: 'hypnotic_drone_ostinato',
      category: 'acid_riff',
      name: '11 Hypnotic Ostinato Driver (8 Arquetipos Rítmicos 1/16)',
      shortName: 'Hypnotic Ostinato Driver',
      badge: '👁️ 11 Ostinato Hipnótico',
      subDesc: 'Koxbox • X-Dream • Zenon (8 Grooves Morse/Euclidianos muy distintos)',
      synthVoice: 'scifi_riff',
      polyphonic: false,
      defaultBpm: 144, bpmRange: [136, 150],
      defaultScale: 'phrygian_natural',
      scalePool: ['phrygian_natural', 'tritone_scifi', 'phrygian_dominant'],
      macroSchema: [
        { key: 'm1', label: 'Densidad Rítmica (Huecos)',   min: 0.25, max: 0.85, def: 0.56 },
        { key: 'm2', label: 'Contraste Gate (Corto/Largo)',min: 0.15, max: 0.95, def: 0.66 },
        { key: 'm3', label: 'Dobles Golpes 1/32 & Acentos',min: 0.00, max: 0.95, def: 0.50 },
        { key: 'm4', label: 'Ondulación Filtro CC74',      min: 0.15, max: 1.00, def: 0.78 },
        { key: 'm5', label: 'Saltos Octava / b2 (%)',      min: 0.00, max: 0.85, def: 0.32 }
      ]
    },
    riser_transition_fill: {
      id: 'riser_transition_fill',
      category: 'foundation',
      name: '12 Pre-Drop Riser & Binary Build-Up (1/4 → 1/8 → 1/16 → 1/32)',
      shortName: 'Pre-Drop Riser & Fill',
      badge: '🚀 12 Riser / Build-Up',
      subDesc: 'Accelerando Binario Puro (Cero Tresillos) + Corte Pre-Drop',
      synthVoice: 'newschool_lead',
      polyphonic: false,
      defaultBpm: 145, bpmRange: [136, 154],
      defaultScale: 'phrygian_dominant',
      scalePool: ['phrygian_dominant', 'tritone_scifi', 'harmonic_minor', 'double_harmonic'],
      macroSchema: [
        { key: 'm1', label: 'Intensidad Accelerando',      min: 0.20, max: 1.00, def: 0.84 },
        { key: 'm2', label: 'Escalada de Octavas (Subida)',min: 0.00, max: 1.00, def: 0.74 },
        { key: 'm3', label: 'Tensión Final (0=Raíz, 1=b2)',min: 0.00, max: 1.00, def: 0.68 },
        { key: 'm4', label: 'Hueco Silencio Pre-Drop',     min: 0.00, max: 1.00, def: 0.55 },
        { key: 'm5', label: 'Estilo (0=Nota Fija, 1=Arp)', min: 0.00, max: 1.00, def: 0.60 }
      ]
    },
    hommega_piercing_lead: {
      id: 'hommega_piercing_lead',
      category: 'lead',
      name: '13 Piercing Riff & Iconic Hook (Riff Punzante 1/16 + Canto Memorable • Xerox / Infected / Astrix)',
      shortName: 'Piercing Riff & Hook',
      badge: '🗡️ 13 Riff & Hook Melódico',
      subDesc: 'Híbrido Punzante 1/16 + Frase Reconocible (Pregunta/Respuesta 4c)',
      synthVoice: 'piercing_sync_lead',
      polyphonic: false,
      defaultBpm: 145, bpmRange: [140, 148],
      defaultScale: 'phrygian_dominant',
      scalePool: ['phrygian_dominant', 'harmonic_minor', 'double_harmonic', 'phrygian_natural', 'dorian_groovy'],
      macroSchema: [
        { key: 'm1', label: 'Mordida del Riff 1/16 (Tracción)', min: 0.25, max: 0.95, def: 0.78 },
        { key: 'm2', label: 'Protagonismo Canto vs Riff',       min: 0.15, max: 0.95, def: 0.54 },
        { key: 'm3', label: 'Desarrollo Compás 3 (0=Sim→1=Sec)',min: 0.00, max: 1.00, def: 0.56 },
        { key: 'm4', label: 'Filo Ácido, Slides & Filtro CC74', min: 0.10, max: 0.98, def: 0.68 },
        { key: 'm5', label: 'Fuerza Pedal Tónica en Riff (%)',  min: 0.20, max: 0.90, def: 0.64 }
      ]
    },
    galactic_enigma_voyage: {
      id: 'galactic_enigma_voyage',
      category: 'lead',
      name: '14 Galactic Enigma Voyage (Señal en Órbita ↔ Viaje Cósmico • X-Dream / Pleiadians / Solar Fields)',
      shortName: 'Galactic Enigma Voyage',
      badge: '🪐 14 Enigma Galáctico',
      subDesc: 'Órbita Alienígena ↔ Canto Gravedad Cero (#4 / b6↔5 / Maj7 • Cero Random)',
      synthVoice: 'galactic_enigma_lead',
      polyphonic: false,
      defaultBpm: 140, bpmRange: [132, 146],
      defaultScale: 'dorian_sharp4',
      scalePool: ['dorian_sharp4', 'lydian_scifi', 'minor_maj7_enigma', 'hungarian_minor', 'tritone_scifi'],
      macroSchema: [
        { key: 'm1', label: 'Modo (0=Señal Órbita → 1=Viaje)', min: 0.00, max: 1.00, def: 0.52 },
        { key: 'm2', label: 'Vacío Espacial (Gravedad Cero)',  min: 0.15, max: 0.92, def: 0.56 },
        { key: 'm3', label: 'Enigma Armónico (#4 / b6 / Maj7)',min: 0.10, max: 1.00, def: 0.74 },
        { key: 'm4', label: ' Cristal FM, Glides & Brillo CC74',min: 0.10, max: 0.98, def: 0.68 },
        { key: 'm5', label: 'Suspensión Final (No Cae a Raíz)',min: 0.00, max: 1.00, def: 0.78 }
      ]
    }
  };

  function getDefaultMacros(modeId) {
    const m = MODES[modeId] || MODES.narrative_talking_lead;
    const out = {};
    m.macroSchema.forEach(s => { out[s.key] = s.def; });
    return out;
  }

  function deriveParamsFromSeed(masterSeed, modeId, currentConfig) {
    const modeObj = MODES[modeId] || MODES.narrative_talking_lead;
    const locks = (currentConfig && currentConfig.paramLocks) || { rootNote: true, bpm: true };
    const curMacros = Object.assign(getDefaultMacros(modeId), (currentConfig && currentConfig.macros) || {});
    const rng = createRng(`${masterSeed}::${modeId}::params33`);

    const scale = locks.scale ? (currentConfig.scale || modeObj.defaultScale) : rng.pick(modeObj.scalePool);
    const rootNote = locks.rootNote ? (currentConfig.rootNote || 42) : rng.pick([40, 41, 42, 43, 44, 45]);
    const bpm = locks.bpm ? (currentConfig.bpm || modeObj.defaultBpm) : rng.int(modeObj.bpmRange[0], modeObj.bpmRange[1]);

    const macros = {};
    modeObj.macroSchema.forEach(s => {
      if (locks[s.key]) {
        macros[s.key] = curMacros[s.key];
      } else {
        macros[s.key] = Number(clamp(s.def + rng.range(-0.18, 0.18), s.min, s.max).toFixed(2));
      }
    });

    return { scale, rootNote, bpm, macros };
  }

  function buildReferenceGrid(referenceNotes, totalSteps16, stepTicks, rootNote) {
    const occ = new Array(totalSteps16).fill(false);
    const attackPitch = new Array(totalSteps16).fill(null);
    if (!Array.isArray(referenceNotes) || referenceNotes.length === 0) {
      return { hasRef: false, occ, attackPitch };
    }
    for (const n of referenceNotes) {
      const s0 = clamp(Math.floor(n.startTick / stepTicks), 0, totalSteps16 - 1);
      const s1 = clamp(Math.floor((n.startTick + Math.max(1, n.durationTicks - 15)) / stepTicks), s0, totalSteps16 - 1);
      attackPitch[s0] = n.pitch;
      for (let s = s0; s <= s1; s++) occ[s] = true;
    }
    return { hasRef: true, occ, attackPitch, rootNote };
  }

  // ==================== 3.1 SPECIALIST 01: NARRATIVE TALKING LEAD (Motivic Rhyme + Beat/Offbeat Locked) ====================
  /**
   * Audited with the Melodic Recognizability Rule:
   *   - Instead of 3 unrelated random response figures (`shuf[0], shuf[1], shuf[2]`) with random inner notes,
   *     Clause 1 and Clause 2 now share the SAME pre-composed signature response motif `[Primary -> Primary_Answer]`
   *     (Question -> Rhyming Answer!), while Clause 3 crowns the story with ONE contrasting climax turnaround `[Contrast_Resolve]`
   *     that resolves cleanly to Root `0`.
   *   - Zero per-bar random coin-flips when tiling across 8/16 bars, and linear pitch realization around `R+24` (no mid-phrase octave fold breaks).
   */
  function generateNarrativeTalkingLead(rng, cfg) {
    const S16 = cfg.ppq / 4; // 120 ticks
    const BAR = 16 * S16;    // 1920 ticks
    const R = cfg.rootNote;
    const baseRoot = R + 24; // F#4 center

    const airRatio    = cfg.macros.m1; // 0.20..0.80
    const holdWeight  = cfg.macros.m2; // 0.20..0.95
    const respComplex = cfg.macros.m3; // 0.10..1.00
    const exprAmt     = cfg.macros.m4; // 0.05..0.95
    const nonRootProb = clamp(cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.20, 0.0, 1.0);

    const cells = [
      [0, 1, 2, 4],   // Hijaz Classic
      [0, 1, 4, 5],   // Posford Tension
      [0, -1, 1, 3],  // Sci-Fi Story
      [0, 2, 4, 6],   // Epic Horizon
      [0, -1, 1, 4],  // Phrygian Sling
      [0, 1, 3, 4],   // Dark Xerox
      [0, 2, 3, 4]    // Mystic Minor
    ];
    const [d0, d1, d2, d3] = rng.pick(cells);

    // Pre-decide the 3 anchor degrees ONCE for the 4-bar theme (Question -> Answer -> Climax), zero per-block randomness!
    const anchorPlan = [0, 0, 0].map((_, clauseIndex) => {
      if (nonRootProb <= 0.001 || !rng.bool(nonRootProb)) return { deg: 0, oct: 0 };
      if (clauseIndex === 0) return { deg: d2, oct: 0 };       // Question opens on 3rd/mediant
      if (clauseIndex === 1) return { deg: d1, oct: 0 };       // Answer steps down to b2/2nd
      return { deg: d3, oct: 0 };                              // Climax lifts to 5th
    });
    const anchorSlides = [rng.bool(exprAmt * 0.42), rng.bool(exprAmt * 0.42), rng.bool(exprAmt * 0.55)];

    // Pre-compose deterministic sub-motifs ONCE per seed so Clause 1 and Clause 2 truly RHYME!
    const snapPairOpen   = rng.pick([[d2, d1], [d1, d2], [d3, d2]]);
    const snapPairClosed = [d1, 0];
    const quadOpen       = rng.pick([[0, d1, d2, d1], [d1, d2, d3, d2], [d2, d1, -1, d1]]);
    const quadClosed     = [d2, d1, -1, 0];
    const mordentOpen    = [0, d1, d2, d1];
    const mordentClosed  = [d1, 0, -1, 0];
    const snakeOpen      = [d1, d2, d3, d2];
    const snakeClosed    = [d2, d1, -1, 0];

    const fourBarEvents = [];
    const fourBarCC = [];

    function pushStepNote(step16, durSteps16, deg, oct, vel, isSlide, isAccent, swellFilter) {
      if (step16 >= 64) return;
      const startTick = Math.round(step16 * S16);
      const clampedSteps = Math.min(durSteps16, 64 - step16);
      const rawDur = Math.round(clampedSteps * S16);
      const durTicks = isSlide ? (rawDur + 20) : Math.max(28, rawDur - 14);
      fourBarEvents.push({ relTick: startTick, durTicks, deg, oct, vel, isSlide, isAccent });

      if (swellFilter && clampedSteps >= 3.5) {
        const peakCut = clamp(Math.round(78 + exprAmt * 46), 64, 127);
        fourBarCC.push({ relTick: startTick, cc: 74, value: 50 });
        fourBarCC.push({ relTick: startTick + Math.round(rawDur * 0.60), cc: 74, value: peakCut });
        fourBarCC.push({ relTick: startTick + rawDur - 10, cc: 74, value: 64 });
      } else {
        fourBarCC.push({ relTick: startTick, cc: 74, value: isAccent ? 98 : 68 });
      }
    }

    function snapToBeatOrOffbeat(stepIdx, preferBeat) {
      let s = Math.ceil(stepIdx);
      if (preferBeat) { while (s % 4 !== 0) s++; }
      else { while (s % 2 !== 0) s++; }
      return s;
    }

    // Deterministic Beat-Locked Response Emitter (`variantIdx`: 0 = Open Question, 1 = Rhyming Answer to Root, 2 = Climax Resolution)
    function emitBeatLockedResponse(respType, startStep, variantIdx) {
      let cur = startStep;
      const resolvesHome = (variantIdx >= 1);
      const useSlide = (exprAmt >= 0.42);

      if (respType === 'two_shorts_snap') {
        const pair = resolvesHome ? snapPairClosed : snapPairOpen;
        pushStepNote(cur,     0.72, pair[0], 0, 108, useSlide, false, false);
        pushStepNote(cur + 1, 0.92, pair[1], 0, 116, false,    true,  false);
        cur += 2;

      } else if (respType === 'four_shorts_drive') {
        const q = resolvesHome ? quadClosed : quadOpen;
        for (let k = 0; k < 4; k++) {
          const isLast = (k === 3);
          pushStepNote(cur + k, isLast ? 0.92 : 0.74, q[k], 0, (k % 2 === 0 ? 110 : 88), (k === 1 && useSlide), isLast, false);
        }
        cur += 4;

      } else if (respType === 'phrygian_mordent') {
        const mSeq = resolvesHome ? mordentClosed : mordentOpen;
        for (let k = 0; k < 4; k++) {
          const isLast = (k === 3);
          pushStepNote(cur + k, 0.85, mSeq[k], 0, (k === 0 || isLast) ? 114 : 88, (!isLast && useSlide), (k === 0 || isLast), false);
        }
        cur += 4;

      } else if (respType === 'cascade_arp_down') {
        const seq = (variantIdx === 2 && respComplex > 0.50 && cur <= 56) ? [d3 + 1, d3, d2, d1, -1, 0] : (resolvesHome ? [d3, d2, d1, 0] : [d3, d2, d1, d2]);
        for (let k = 0; k < seq.length; k++) {
          const isLast = (k === seq.length - 1);
          pushStepNote(cur + k, isLast ? 1.8 : 0.84, seq[k], 0, isLast ? 118 : (92 + (k % 2) * 14), (!isLast && k % 2 === 0 && useSlide), (k === 0 || isLast), false);
        }
        cur += seq.length + 1;

      } else if (respType === 'spiral_arp_up') {
        const seq = resolvesHome ? [d1, d2, d1, 0] : [0, d1, d2, d3];
        for (let k = 0; k < 4; k++) {
          const isLast = (k === 3);
          pushStepNote(cur + k, isLast ? 1.3 : 0.82, seq[k], 0, 90 + k * 8, (k === 2 && useSlide), isLast, false);
        }
        cur += 4;

      } else if (respType === 'pedal_elastic') {
        const seq = resolvesHome ? [0, d2, d1, 0] : [0, d1, 0, d2];
        for (let k = 0; k < 4; k++) {
          const isHigh = (k % 2 === 1);
          pushStepNote(cur + k, isHigh ? 0.86 : 0.62, seq[k], 0, isHigh ? 116 : 84, (k === 2 && useSlide), isHigh || k === 3, false);
        }
        cur += 4;

      } else if (respType === 'offbeat_double') {
        pushStepNote(cur,     1.4, resolvesHome ? d1 : d2, 0, 114, useSlide, true, false);
        pushStepNote(cur + 2, 1.4, resolvesHome ? 0  : d1, 0, 110, false,    true, false);
        cur += 4;

      } else if (respType === 'acid_snake_glide') {
        const snake = resolvesHome ? snakeClosed : snakeOpen;
        for (let k = 0; k < 4; k++) {
          const isLast = (k === 3);
          pushStepNote(cur + k, 0.95, snake[k], 0, (k === 1 ? 118 : 94), !isLast, (k === 1 || isLast), false);
        }
        cur += 4;

      } else {
        // `octave_whip_32`: Crisp 1/32 + 1/32 double-tap + High Accent + Stepwise Landing
        pushStepNote(cur,       0.42, 0,  0, 88,  false, false, false);
        pushStepNote(cur + 0.5, 0.42, d1, 0, 108, false, true,  false);
        pushStepNote(cur + 1,   0.92, resolvesHome ? d2 : d3, (respComplex > 0.65 ? 1 : 0), 120, true, true, false);
        pushStepNote(cur + 2,   1.60, resolvesHome ? 0  : d2, 0, 112, false, false, false);
        cur += 4;
      }
      return cur;
    }

    const corePool = ['two_shorts_snap', 'four_shorts_drive', 'phrygian_mordent', 'cascade_arp_down'];
    const advPool  = ['spiral_arp_up', 'pedal_elastic', 'offbeat_double', 'acid_snake_glide', 'octave_whip_32'];
    const activePool = respComplex < 0.32 ? corePool : (respComplex < 0.64 ? corePool.concat(advPool.slice(0, 3)) : corePool.concat(advPool));
    const shuf = rng.shuffle(activePool);
    // MOTIVIC RHYME: Clause 1 and Clause 2 share `shuf[0]` (Question -> Answer!), Clause 3 plays climax turnaround `shuf[1]`!
    const chosenResponses = [shuf[0], shuf[0], shuf[1 % shuf.length]];

    const layouts = [
      { name: 'Beat-1 Clásico',       starts: [0,  16, 32], holds: [4, 4, 4], preferBeat: true  },
      { name: 'Offbeat Flow (&-de-1)',starts: [2,  18, 34], holds: [4, 4, 4], preferBeat: false },
      { name: 'Espaciado 4-Compases', starts: [0,  16, 36], holds: [4, 2, 6], preferBeat: true  },
      { name: 'Diálogo Medio-Compás', starts: [0,  16, 40], holds: [6, 4, 4], preferBeat: true  },
      { name: 'Pulso Alterno 1 / &',  starts: [0,  18, 32], holds: [4, 2, 4], preferBeat: false }
    ];
    const layout = rng.pick(layouts);

    const holdScale = holdWeight < 0.35 ? -2 : (holdWeight > 0.75 ? 2 : 0);
    const minAirSteps = Math.max(2, Math.round(2 + airRatio * 6));

    let cursorStep = layout.starts[0];
    for (let cIdx = 0; cIdx < 3; cIdx++) {
      const rawTarget = Math.max(cursorStep, layout.starts[cIdx]);
      cursorStep = (cIdx === 0) ? layout.starts[0] : snapToBeatOrOffbeat(rawTarget, layout.preferBeat);
      if (cursorStep >= 56) break;

      const holdSteps = clamp(layout.holds[cIdx] + (cIdx !== 1 ? holdScale : 0), 2, 6);
      const evenHold = (holdSteps % 2 === 0) ? holdSteps : (holdSteps + 1);
      const anc = anchorPlan[cIdx];

      pushStepNote(cursorStep, evenHold, anc.deg, anc.oct, cIdx === 2 ? 122 : 116, anchorSlides[cIdx], true, true);
      cursorStep += evenHold;
      cursorStep = emitBeatLockedResponse(chosenResponses[cIdx], cursorStep, cIdx);
      cursorStep += minAirSteps;
    }

    const notes = [];
    const cc = [];
    const FOUR_BAR_TICKS = 4 * BAR;
    const blocks = Math.max(1, Math.ceil(cfg.bars / 4));

    for (let blk = 0; blk < blocks; blk++) {
      const offTick = blk * FOUR_BAR_TICKS;
      const isSecond4 = (blk % 2 === 1);
      for (const ev of fourBarEvents) {
        const absTick = offTick + ev.relTick;
        if (absTick >= cfg.bars * BAR) continue;
        if (cfg.variation === 'D' && (absTick % FOUR_BAR_TICKS) >= BAR && (absTick % FOUR_BAR_TICKS) < 2 * BAR) continue;

        let deg = ev.deg;
        let oct = ev.oct;
        // Deterministic 8-bar subtle answer on Bar 7 climax
        if (isSecond4 && ev.relTick >= 2 * BAR && ev.relTick < 3 * BAR && ev.isAccent && nonRootProb > 0.25 && deg === d3) {
          deg = d3 + 1;
        }
        if (cfg.variation === 'B' && deg !== 0) deg = (deg === d1) ? d2 : ((deg === d2) ? d3 : d1);
        if (cfg.variation === 'C' && ev.isAccent && (ev.durTicks < 2 * S16 || nonRootProb > 0.3)) oct = 1;

        const pitch = clamp(quantizeDegree(baseRoot, cfg.scale, deg, oct), R + 17, R + 39);
        notes.push({
          pitch,
          startTick: absTick,
          durationTicks: Math.min(ev.durTicks, cfg.bars * BAR - absTick),
          velocity: ev.vel,
          meta: { role: 'narrative_talking_lead', deg, oct, isSlide: ev.isSlide, isAccent: ev.isAccent }
        });
      }
      for (const c of fourBarCC) {
        const absT = offTick + c.relTick;
        if (absT < cfg.bars * BAR) cc.push({ cc: c.cc, value: c.value, tick: absT });
      }
    }

    const rootLockPct = Math.round((1 - nonRootProb) * 100);
    const respNames = [NARRATIVE_RESPONSES[chosenResponses[0]] + ' (x2 Rima)', NARRATIVE_RESPONSES[chosenResponses[2]]].join(' → ');
    return {
      patternLabel: `${layout.name} • Raíz ${rootLockPct}% • [${respNames}]`,
      notes,
      ccAutomation: cc
    };
  }

  // ==================== 3.2 SPECIALIST 02: NEW SCHOOL GOA SPIRAL (Jaraluca / Filteria — Deterministic Spiral Cell) ====================
  function generateNewSchoolGoaSpiral(rng, cfg) {
    const S16 = cfg.ppq / 4;
    const R = cfg.rootNote;
    const baseRoot = R + 24;

    const continuity = cfg.macros.m1;
    const polyAmt    = cfg.macros.m2;
    const cosmicOct  = cfg.macros.m3;
    const harmMorph  = cfg.macros.m4;
    const pedalInter = cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.30;

    let cycleLen = 8;
    if (polyAmt >= 0.75) cycleLen = rng.pick([6, 12]);
    else if (polyAmt >= 0.35) cycleLen = rng.pick([6, 8]);
    if (cfg.variation === 'B') cycleLen = (cycleLen === 6) ? 12 : 6;

    const shapesByLen = {
      6: [
        ['root', 'low',  'mid',  'peak', 'mid',  'low'],
        ['root', 'mid',  'low',  'peak', 'mid',  'root'],
        ['root', 'low',  'peak', 'mid',  'low',  'mid']
      ],
      8: [
        ['root', 'low',  'mid',  'low',  'mid',  'peak', 'mid',  'low'],
        ['root', 'mid',  'low',  'mid',  'root', 'peak', 'mid',  'low'],
        ['root', 'low',  'mid',  'peak', 'root', 'mid',  'low',  'mid']
      ],
      12: [
        ['root', 'low', 'mid', 'low', 'mid', 'peak', 'mid', 'peak', 'mid', 'low', 'mid', 'low'],
        ['root', 'mid', 'low', 'peak','mid', 'low',  'root','mid',  'peak','mid', 'low', 'mid'],
        ['root', 'low', 'root','mid', 'low', 'peak', 'root','mid',  'low', 'peak','mid', 'low']
      ]
    };
    const basePattern = rng.pick(shapesByLen[cycleLen] || shapesByLen[8]).slice();
    // Deterministic pedal anchor on even slots controlled by `pedalInter`
    const pedalStride = pedalInter >= 0.55 ? 2 : 4;
    const rolePattern = basePattern.map((r, i) => (pedalInter > 0.15 && i > 0 && i % pedalStride === 0 && r !== 'peak') ? 'root' : r);

    // Cohesive octave rule: ONLY the highest `peak` (or last peak in 12-step) lifts +1 octave when `cosmicOct` is active — no scattered random octave jumps!
    const lastPeakIdx = rolePattern.lastIndexOf('peak');
    const peakOctLift = (cosmicOct >= 0.45 && rng.bool(0.45 + cosmicOct * 0.50)) ? 1 : 0;
    const breathSlot = continuity >= 0.92 ? -1 : (cycleLen - 1);

    const accentStride = (cycleLen % 3 === 0) ? 3 : 4;
    const slotMeta = rolePattern.map((role, idx) => {
      const oct = (idx === lastPeakIdx) ? peakOctLift : 0;
      const isAcc = (idx % accentStride === 0) || (role === 'peak');
      const isSlide = (role === 'peak' || (idx === lastPeakIdx - 1)) && (cosmicOct > 0.25);
      const active = (idx !== breathSlot) && (continuity >= 0.72 || idx % 4 !== 3 || role === 'peak');
      return { role, oct, isAcc, isSlide, active };
    });

    const journeys = [
      [{ root: 0, low: 2, mid: 4, peak: 5 }, { root: 0, low: 2, mid: 5, peak: 6 }, { root: -1, low: 1, mid: 4, peak: 5 }, { root: 0, low: 1, mid: 3, peak: 4 }],
      [{ root: 0, low: 1, mid: 2, peak: 4 }, { root: 0, low: 2, mid: 4, peak: 5 }, { root: 0,  low: 3, mid: 4, peak: 6 }, { root: 0, low: 1, mid: 2, peak: 4 }],
      [{ root: 0, low: 2, mid: 3, peak: 4 }, { root: 0, low: 2, mid: 4, peak: 5 }, { root: -1, low: 2, mid: 4, peak: 5 }, { root: 0, low: 1, mid: 2, peak: 3 }]
    ];
    const stages = rng.pick(journeys);

    const notes = [];
    const cc = [];
    const totalSteps = cfg.bars * 16;

    for (let gs = 0; gs < totalSteps; gs++) {
      const barIdx = Math.floor(gs / 16);
      const stepInBar = gs % 16;
      if (cfg.variation === 'D' && (barIdx % 2 === 1) && stepInBar >= 6 && stepInBar <= 11) continue;

      const sm = slotMeta[gs % cycleLen];
      if (!sm.active) continue;

      const stageIdx = (harmMorph < 0.18) ? 0 : (Math.floor(barIdx / 2) % stages.length);
      const stg = stages[stageIdx];
      let deg = stg[sm.role];
      let oct = sm.oct;
      if (cfg.variation === 'C' && sm.role === 'peak') oct = 1;

      if (barIdx === cfg.bars - 1 && stepInBar >= 12) {
        deg = [4, 2, 1, 0][stepInBar - 12];
        oct = 0;
      }

      const pitch = clamp(quantizeDegree(baseRoot, cfg.scale, deg, oct), R + 17, R + 40);
      const durTicks = sm.isSlide ? (S16 + 20) : Math.round(S16 * (sm.isAcc ? 0.88 : 0.78));
      const vel = clamp(84 + ((gs % accentStride === 0) ? 16 : 0) + (sm.isAcc ? 14 : 0), 70, 124);

      notes.push({
        pitch, startTick: gs * S16, durationTicks: durTicks, velocity: vel,
        meta: { role: 'newschool_goa_spiral', deg, oct, isSlide: sm.isSlide, isAccent: (vel >= 106) }
      });

      if (gs % 2 === 0) {
        const globalProg = gs / totalSteps;
        const lfo = Math.sin((gs / 8) * Math.PI * 2) * 16;
        cc.push({ cc: 74, value: clamp(Math.round(58 + globalProg * 38 + lfo + (cfg.variation === 'C' ? 16 : 0)), 28, 127), tick: gs * S16 });
      }
    }

    return { patternLabel: `Espiral New Goa ${cycleLen}-Pasos (Motivo Fijo) • Pedal ${Math.round(pedalInter*100)}%`, notes, ccAutomation: cc };
  }

  // ==================== 3.3 SPECIALIST 03: CLASSIC GOA 90s LEAD (Audited: Parallel 2-Bar Hook A1 -> A2) ====================
  /**
   * Audited with the Melodic Recognizability Rule:
   *   - Previously, `for (let b = 0; b < 2; b++)` rolled a NEW `holdSteps`, a NEW `arch` contour, and random `rng.bool()` skips
   *     independently in Bar 1 and Bar 2 — making Bar 2 unrelated to Bar 1!
   *   - Now composes ONE unmistakable 1-Bar Goa 90s Hook (`bar1Hook`) with fixed carved breath pockets, and repeats the EXACT
   *     same rhythmic & melodic hook in Bar 2, changing ONLY the final 4 steps (Beat 4) from an Open Question (`d1 -> d2`) to
   *     a Resolved Tonic Cadence (`d2 -> d1 -> 0`)!
   */
  function generateClassicGoaLead(rng, cfg) {
    const S16 = cfg.ppq / 4;
    const BAR = 16 * S16;
    const R = cfg.rootNote;
    const baseRoot = R + 24;

    const density     = cfg.macros.m1;
    const holdRatio   = cfg.macros.m2;
    const tension     = cfg.macros.m3;
    const slideAmt    = cfg.macros.m4;
    const nonRootHold = clamp(cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.25, 0.0, 1.0);

    const subStyles = [
      { id: 'astral_anthem',     name: 'Astral Anthem (Beat-1 Canto + Cascada)' },
      { id: 'pleiadians_drive',  name: 'Pleiadians Drive (Arpegio Anclado a Pedal)' },
      { id: 'etnica_mystic',     name: 'Etnica Mystic (Sostén Largo + Giro 1/16)' },
      { id: 'transwave_hook',    name: 'Transwave Hook (Entrada Offbeat + Ola 1/16)' },
      { id: 'mwnn_euphoria',     name: 'MWNN Euphoria (Salto 5ta/Octava + Rebote)' },
      { id: 'oriental_chant',    name: 'Byzantine Chant (Canto Hijaz + Respuesta)' }
    ];
    const chosenStyle = rng.pick(subStyles);

    const cells = tension > 0.50
      ? [[0, 1, 2, 4], [0, 1, 4, 5], [0, -1, 1, 2], [0, 2, 4, 5], [0, 1, 3, 4]]
      : [[0, 2, 3, 4], [0, -1, 2, 4], [0, 1, 2, 4], [0, 2, 4, 5]];
    const [d0, d1, d2, d3] = rng.pick(cells);

    // Deterministic rhythmic breath mask for 16 steps based on `density` (same mask in Bar 1 and Bar 2!)
    const restSet = new Set();
    if (density < 0.84) restSet.add(7);
    if (density < 0.68) restSet.add(11);
    if (density < 0.50) { restSet.add(5); restSet.add(15); }

    const bar1Events = [];
    const bar2Events = [];

    if (chosenStyle.id === 'astral_anthem' || chosenStyle.id === 'etnica_mystic' || chosenStyle.id === 'oriental_chant' || holdRatio > 0.54) {
      const holdSteps = (chosenStyle.id === 'etnica_mystic' || holdRatio > 0.68) ? 4 : 2;
      const callDeg1  = (nonRootHold > 0.01 && rng.bool(nonRootHold)) ? d2 : 0;
      const callDeg2  = (nonRootHold > 0.01 && rng.bool(nonRootHold)) ? d3 : callDeg1;
      const callSlide = (slideAmt > 0.38);

      const arch = rng.pick([
        [d1, d2, d3, d2, d1, d2, d1, d0],
        [d2, d3, d2, d1, d0, d1, d2, d1],
        [d0, d1, d2, d3, d2, d1, -1, d1]
      ]);

      // Build shared core steps `0..11` ONCE!
      const coreAfterHold = [];
      let s = holdSteps;
      let aIdx = 0;
      while (s < 12) {
        if (restSet.has(s)) { s++; continue; }
        const span = (s === 8 && holdRatio > 0.52) ? 2 : 1;
        const deg = (span === 2) ? d3 : arch[aIdx % arch.length];
        const isAcc = (s % 4 === 0 || s === 6 || s === 10);
        const isSlide = (span === 1 && (aIdx % 3 === 1) && slideAmt > 0.30);
        coreAfterHold.push({ step: s, span, deg, oct: 0, vel: isAcc ? 114 : 90, isAcc, isSlide });
        s += span;
        aIdx++;
      }

      // Bar 1: Call 1 + Core + Open Question Tail (steps 12..15: climbs/suspends on d2 or d1)
      bar1Events.push({ step: 0, span: holdSteps, deg: callDeg1, oct: 0, vel: 118, isAcc: true, isSlide: callSlide });
      coreAfterHold.forEach(e => bar1Events.push(Object.assign({}, e)));
      const tail1 = [d1, d2, d3, d2];
      for (let t = 12; t < 16; t++) {
        if (t === 15 && restSet.has(15)) continue;
        bar1Events.push({ step: t, span: 1, deg: tail1[t - 12], oct: 0, vel: t === 12 ? 112 : 90, isAcc: t === 12, isSlide: (t === 13 && slideAmt > 0.35) });
      }

      // Bar 2: Call 2 + EXACT SAME Core + Resolved Answer Tail (`d3 -> d2 -> d1 -> 0`!)
      bar2Events.push({ step: 0, span: holdSteps, deg: callDeg2, oct: 0, vel: 120, isAcc: true, isSlide: callSlide });
      coreAfterHold.forEach(e => bar2Events.push(Object.assign({}, e)));
      const tail2 = [d3, d2, d1, 0];
      for (let t = 12; t < 16; t++) {
        bar2Events.push({ step: t, span: 1, deg: tail2[t - 12], oct: 0, vel: (t === 12 || t === 15) ? 116 : 92, isAcc: (t === 12 || t === 15), isSlide: (t < 15 && slideAmt > 0.32) });
      }

    } else {
      // Driving 1/16 Goa Arpeggio Hook (`pleiadians_drive`, `transwave_hook`, `mwnn_euphoria`):
      // Bar 1 and Bar 2 share the EXACT SAME steps 0..11!
      const contours = {
        pleiadians_drive: [d0, d1, d0, d2, d0, d3, d2, d1],
        transwave_hook:   [d0, d0, d2, d1, d3, d2, d1, d2],
        mwnn_euphoria:    [d0, d2, d3, d2, d0, d3, d1, d2]
      };
      const contour = contours[chosenStyle.id] || contours.pleiadians_drive;
      const startS = (chosenStyle.id === 'transwave_hook') ? 2 : 0;

      for (let b = 0; b < 2; b++) {
        const targetArr = (b === 0) ? bar1Events : bar2Events;
        for (let s = startS; s < 16; s++) {
          if (s < 12 && restSet.has(s)) continue;
          if (b === 0 && s === 15 && density < 0.80) continue;
          let deg = contour[s % contour.length];
          if (b === 1 && s >= 12) deg = [d3, d2, d1, d0][s - 12]; // Bar 2 resolves cleanly to Root!
          const oct = (chosenStyle.id === 'mwnn_euphoria' && s === 6) ? 1 : 0;
          const isAcc = (s === startS || s === 6 || s === 10 || s === 12);
          const isSlide = ((s === 5 || s === 13) && slideAmt > 0.30);
          targetArr.push({ step: s, span: 1, deg, oct, vel: isAcc ? 116 : 88, isAcc, isSlide });
        }
      }
    }

    const twoBarEvents = [];
    [bar1Events, bar2Events].forEach((bArr, bIdx) => {
      const bOff = bIdx * BAR;
      bArr.forEach(e => {
        twoBarEvents.push({
          relTick: bOff + e.step * S16,
          durTicks: e.span * S16 + (e.isSlide ? 18 : -14),
          deg: e.deg, oct: e.oct, vel: e.vel, isAccent: e.isAcc, isSlide: e.isSlide
        });
      });
    });

    const notes = [];
    const cc = [];
    const numBlocks = Math.ceil(cfg.bars / 2);
    for (let blk = 0; blk < numBlocks; blk++) {
      const blkTick = blk * 2 * BAR;
      const isSecondHalf = (cfg.bars >= 8 && blk >= Math.floor(numBlocks / 2));
      for (const ev of twoBarEvents) {
        const absTick = blkTick + ev.relTick;
        if (absTick >= cfg.bars * BAR) continue;
        const barIdx = Math.floor(absTick / BAR);
        const stepInBar = Math.floor((absTick % BAR) / S16);
        if (cfg.variation === 'D' && barIdx % 2 === 1 && stepInBar < 12) continue;

        let deg = ev.deg, oct = ev.oct, dur = ev.durTicks, isSlide = ev.isSlide;
        if (cfg.variation === 'B' && deg !== 0) deg = (deg === d1) ? d2 : ((deg === d2) ? d3 : d1);
        if (cfg.variation === 'C' && ev.isAccent && deg === d3) oct = 1;
        else if (isSecondHalf && ev.isAccent && deg === d3 && barIdx % 2 === 1) deg = d3 + 1;

        const pitch = clamp(quantizeDegree(baseRoot, cfg.scale, deg, oct), R + 17, R + 39);
        notes.push({
          pitch, startTick: absTick, durationTicks: dur, velocity: ev.vel,
          meta: { role: 'classic_goa_lead', deg, oct, isSlide, isAccent: ev.isAccent }
        });
      }
    }

    for (let b = 0; b < cfg.bars; b++) {
      for (let q = 0; q < 4; q++) {
        const prog = (b * 4 + q) / (cfg.bars * 4);
        cc.push({ cc: 74, value: clamp(Math.round(54 + prog * 48 + (cfg.variation === 'C' ? 16 : 0)), 24, 127), tick: b * BAR + q * cfg.ppq });
      }
    }
    return { patternLabel: `${chosenStyle.name} (Gancho A1→A2) • Raíz ${Math.round((1-nonRootHold)*100)}%`, notes, ccAutomation: cc };
  }

  // ==================== 3.4 SPECIALIST 04: AUTHENTIC TB-303 ACID (Audited: Repeating 16-Step Hook + Tail Turnaround) ====================
  /**
   * Audited with the Melodic Recognizability Rule:
   *   - Previously, `mutStartStep` could drop to step 20 (`30 - 10`), regenerating almost all of Bar 2 with random `weightedPick` degrees
   *     and random `rng.bool(0.45)` octave flips during Variation C!
   *   - Now composes ONE tight, hypnotic 16-step 303 Hook (`bar1Steps`) using a cohesive 3-note acid cell (Root + 2 signature degrees),
   *     and Bar 2 ALWAYS preserves steps `0..11` (Beats 1–3) identically so the acid riff locks into memory, mutating ONLY Beat 4 (`12..15`)
   *     proportional to `m5`! Zero random `rng.bool()` calls in the bar-tiling loop!
   */
  function generateAuthenticTB303(rng, cfg) {
    const S16 = cfg.ppq / 4;
    const BAR = 16 * S16;
    const R = cfg.rootNote;
    const minReg = R + 12;
    const maxReg = R + 31;

    const gateDensity = cfg.macros.m1;
    const pedalRatio  = cfg.macros.m2;
    const slideProb   = cfg.macros.m3;
    const accentBite  = cfg.macros.m4;
    const bar2Mutate  = cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.45;

    const acidTopos = [
      { id: 'rolling_offbeat',   name: 'Offbeat Rolling 303',   forceFirst: 2, beatProb: 0.22, offProb: 1.00 },
      { id: 'downbeat_anchor',   name: 'Beat-1 Pumping 303',    forceFirst: 0, beatProb: 0.78, offProb: 0.85 },
      { id: 'syncopated_squelch',name: 'Offbeat Squelch 303',   forceFirst: 2, beatProb: 0.18, offProb: 0.92, pockets: [4, 5, 12] },
      { id: 'dotted_acid_worm',  name: '3/16 Accented 303',     forceFirst: 0, beatProb: 0.58, offProb: 0.90, dottedAcc: true }
    ];
    const topo = rng.pick(acidTopos);

    // Cohesive 3-note Acid Cell per seed (instead of 5 scattered degrees!) so the squelch contour is instantly recognizable:
    const acidCells = [
      [1, 2, 1, -1],  // Hijaz b2 <-> 3rd snake
      [1, 4, 1, -1],  // Classic b2 & 5th acid bounce
      [-1, 1, 3, 1],  // Tritone / Phrygian bite
      [2, 4, 5, 4]    // Minor / b6th melodic 303
    ];
    const acidCell = rng.pick(acidCells);
    let cellCursor = 0;

    // 1. Compose Master 16-Step Hook (Bar 1)
    const steps32 = [];
    for (let i = 0; i < 16; i++) {
      if (topo.pockets && topo.pockets.includes(i) && gateDensity < 0.82) {
        steps32.push({ isRest: true, deg: 0, oct: 0, isSlide: false, isAccent: false, isTie: false });
        continue;
      }
      let isRest;
      if (i === topo.forceFirst) isRest = false;
      else if (topo.forceFirst === 2 && (i === 0 || i === 1)) isRest = true;
      else {
        const isBeat = (i % 4 === 0);
        const actProb = isBeat ? topo.beatProb * gateDensity : clamp(0.30 + gateDensity * 0.68 * topo.offProb, 0.24, 0.95);
        isRest = !rng.bool(actProb);
      }

      let deg = 0, oct = 0, isSlide = false, isAccent = false, isTie = false;
      if (!isRest) {
        const isBeat = (i % 4 === 0);
        if (i === topo.forceFirst || rng.bool(pedalRatio)) {
          deg = 0;
          oct = (!isBeat && i !== topo.forceFirst && (i === 6 || i === 10) && rng.bool(0.18 + accentBite * 0.35)) ? 1 : 0;
        } else {
          deg = acidCell[(cellCursor++) % acidCell.length];
          oct = 0;
        }
        isSlide = rng.bool(slideProb * (deg !== 0 || oct === 1 ? 0.82 : 0.38));
        isAccent = (i === topo.forceFirst) || (topo.dottedAcc && i % 3 === 0) || (!isBeat && deg !== 0 && rng.bool(0.30 + accentBite * 0.45));
        isTie = (!isBeat && !isSlide && gateDensity > 0.60 && i === 6);
      }
      steps32.push({ isRest, deg, oct, isSlide, isAccent, isTie });
    }

    // 2. Bar 2 copies steps 0..11 identically (75%+ hook repetition!) and mutates ONLY Beat 4 (steps 12..15) as an acid turnaround!
    const mutStart = bar2Mutate <= 0.08 ? 16 : Math.round(15 - bar2Mutate * 3); // 12..16 (strictly inside Beat 4!)
    for (let i = 16; i < 32; i++) {
      const inBar = i - 16;
      if (inBar < mutStart) {
        steps32.push(Object.assign({}, steps32[inBar]));
      } else {
        const turnSeq = [acidCell[1], acidCell[0], -1, 0];
        const dg = turnSeq[inBar - 12];
        const oct = (inBar === 13 && accentBite > 0.45) ? 1 : 0;
        steps32.push({
          isRest: false, deg: dg, oct,
          isSlide: (inBar < 15 && slideProb > 0.25),
          isAccent: (inBar === 13 || inBar === 15),
          isTie: false
        });
      }
    }

    // Ensure every slide step glides into an active contrasting pitch
    for (let i = 0; i < 32; i++) {
      if (!steps32[i].isRest && steps32[i].isSlide) {
        const nxt = steps32[(i + 1) % 32];
        nxt.isRest = false; nxt.isTie = false;
        if (nxt.deg === steps32[i].deg && nxt.oct === steps32[i].oct) {
          if (steps32[i].deg !== 0 || steps32[i].oct !== 0) { nxt.deg = 0; nxt.oct = 0; }
          else { nxt.deg = acidCell[0]; nxt.oct = 0; }
        }
      }
    }

    const notes = [];
    const cc = [];
    for (let b = 0; b < cfg.bars; b++) {
      const isTurnBar = ((b + 1) % 4 === 0) || (b === cfg.bars - 1);
      if (cfg.variation === 'D' && b % 2 === 0 && !isTurnBar) continue;
      const barOffset32 = (b % 2) * 16;

      for (let s = 0; s < 16; s++) {
        const idx32 = barOffset32 + ((cfg.variation === 'B') ? ((s + 2) % 16) : s);
        const prevIdx32 = barOffset32 + ((cfg.variation === 'B') ? ((s + 1) % 16) : ((s + 15) % 16));
        const st = Object.assign({}, steps32[idx32]);
        if (st.isRest) continue;
        if (s > 0 && !steps32[prevIdx32].isRest && steps32[prevIdx32].isTie) continue;

        if (isTurnBar && s === 14 && bar2Mutate > 0.15) { st.deg = 1; st.oct = (cfg.variation === 'C' ? 1 : 0); st.isSlide = true; st.isAccent = true; }
        else if (isTurnBar && s === 15 && bar2Mutate > 0.15) { st.deg = 0; st.oct = 0; st.isSlide = false; st.isAccent = true; }
        if (cfg.variation === 'C' && st.isAccent && st.oct === 0 && (s % 4 === 2)) st.oct = 1; // Deterministic offbeat climax lift!

        const absTick = b * BAR + s * S16;
        const pitch = foldToRegister(quantizeDegree(R + 12, cfg.scale, st.deg, st.oct), minReg, maxReg);
        const durTicks = (st.isTie && s < 15) ? (2 * S16 - 12) : (st.isSlide ? (S16 + 24) : Math.round(S16 * (st.isAccent ? 0.64 : 0.48)));

        notes.push({
          pitch, startTick: absTick, durationTicks: durTicks, velocity: st.isAccent ? 122 : 76,
          meta: { role: 'acid_303', deg: st.deg, oct: st.oct, isSlide: st.isSlide, isAccent: st.isAccent }
        });

        const sweep = 40 + Math.round(((b * 16 + s) / (cfg.bars * 16)) * 46);
        const accBump = st.isAccent ? Math.round(18 + accentBite * 24) : -6;
        cc.push({ cc: 74, value: clamp(sweep + accBump + (cfg.variation === 'C' ? 14 : 0), 18, 127), tick: absTick });
      }
      cc.push({ cc: 71, value: clamp(Math.round(54 + accentBite * 48), 24, 118), tick: b * BAR });
    }

    return { patternLabel: `${topo.name} (Hook 1c + Cola) • Pedal ${Math.round(pedalRatio*100)}%`, notes, ccAutomation: cc };
  }

  // ==================== 3.5 SPECIALIST 05: SCI-FI / FULL-ON RIFF (Audited: Cohesive Xerox Riff Hook) ====================
  function generateSciFiFullOnRiff(rng, cfg) {
    const S16 = cfg.ppq / 4;
    const S32 = cfg.ppq / 8;
    const BAR = 16 * S16;
    const R = cfg.rootNote;
    const minReg = R + 12;
    const maxReg = R + 31;

    const drive      = cfg.macros.m1;
    const scifiBite  = cfg.macros.m2;
    const pocketCut  = cfg.macros.m3;
    const whipAmt    = cfg.macros.m4;
    const pedalForce = cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.58;

    // Structured directional Sci-Fi contours (instead of random octave jumps on every upper note!)
    const riffHooks = scifiBite > 0.52
      ? [[1, 3, 4, 3], [1, 3, 1, -1], [3, 4, 1, 0], [1, 4, 3, 1]]
      : [[1, 2, 4, 2], [2, 4, 2, 1], [1, 4, 2, -1], [4, 2, 1, -1]];
    const hookDegs = rng.pick(riffHooks);

    const launchStep = rng.bool(0.68) ? 0 : 2;
    const pocketZones = [[6, 7], [10, 11], [4, 5, 11], [7, 15], [12, 13]];
    const pocketZone = rng.pick(pocketZones);
    // Pick ONE signature octave-whip step per bar (e.g. step 6, 10, or 14) so the whip is a recognizable hook landmark!
    const whipLandmarkStep = rng.pick([6, 10, 13]);

    const bar1Template = [];
    let uIdx = 0;
    for (let s = launchStep; s < 16; s++) {
      if (s > launchStep && pocketCut > 0.25 && pocketZone.includes(s)) continue;
      if (pocketCut > 0.68 && (s === 15 || s === 7)) continue;
      if (drive < 0.55 && (s % 4 === 3)) continue;

      const isPedal = (s === launchStep) ? true : ((s % 2 === 0) && rng.bool(pedalForce));
      const deg = isPedal ? 0 : hookDegs[(uIdx++) % hookDegs.length];
      const oct = (!isPedal && s === whipLandmarkStep && whipAmt > 0.25) ? 1 : 0;
      const hold2 = (!isPedal && s === 8 && !pocketZone.includes(9) && drive < 0.80);
      const isSlide = (!isPedal && (s === whipLandmarkStep || uIdx % 2 === 0) && whipAmt > 0.35);
      const isAcc = !isPedal || (s === launchStep);

      bar1Template.push({ step: s, durSteps: hold2 ? 2 : 1, deg, oct, vel: isAcc ? 120 : 82, isSlide, isAccent: isAcc });
      if (hold2) s++;
    }

    const notes = [];
    const cc = [];
    for (let b = 0; b < cfg.bars; b++) {
      const isTurn = ((b + 1) % 4 === 0) || (b === cfg.bars - 1);
      if (cfg.variation === 'D' && b % 2 === 1 && !isTurn) continue;

      for (const sl of bar1Template) {
        const step = (cfg.variation === 'B' && sl.step > 0) ? ((sl.step + 2) % 16) : sl.step;
        if (isTurn && step >= 14) continue;
        let deg = sl.deg;
        // Bar 2 answers Beat 4 stepwise toward Root 0
        if (b % 2 === 1 && step >= 12 && deg !== 0) deg = (step >= 14 ? 0 : 1);
        const oct = sl.oct + ((cfg.variation === 'C' && sl.isAccent && deg !== 0 && sl.oct === 0 && step === whipLandmarkStep) ? 1 : 0);
        const absTick = b * BAR + step * S16;
        const pitch = foldToRegister(quantizeDegree(R + 12, cfg.scale, deg, oct), minReg, maxReg);
        const durTicks = sl.isSlide ? (sl.durSteps * S16 + 20) : Math.round(sl.durSteps * S16 * (deg === 0 ? 0.62 : 0.82));

        notes.push({
          pitch, startTick: absTick, durationTicks: durTicks, velocity: sl.vel,
          meta: { role: 'scifi_fullon_riff', deg, oct, isSlide: sl.isSlide, isAccent: sl.isAccent }
        });
        cc.push({ cc: 74, value: sl.isAccent ? 112 : 62, tick: absTick });
      }

      if (isTurn) {
        const t14 = b * BAR + 14 * S16;
        const pRoot = foldToRegister(R + 12, minReg, maxReg);
        const pHigh = foldToRegister(quantizeDegree(R + 12, cfg.scale, scifiBite > 0.5 ? 3 : 1, 1), minReg, maxReg);
        notes.push({ pitch: pRoot, startTick: t14,       durationTicks: S32 - 6, velocity: 96,  meta: { role: 'scifi_ratchet', isAccent: false } });
        notes.push({ pitch: pRoot, startTick: t14 + S32, durationTicks: S32 - 6, velocity: 108, meta: { role: 'scifi_ratchet', isAccent: true } });
        notes.push({ pitch: pHigh, startTick: t14 + S16, durationTicks: S16 - 8, velocity: 124, meta: { role: 'scifi_whip', isAccent: true } });
        cc.push({ cc: 74, value: 124, tick: t14 + S16 });
      }
    }

    return { patternLabel: `Sci-Fi Riff (${launchStep === 0 ? 'Beat-1' : 'Offbeat'} • Motivo Fijo) • Pedal ${Math.round(pedalForce*100)}%`, notes, ccAutomation: cc };
  }

  // ==================== 3.6 SPECIALIST 06: ROLLING & GROOVY BASSLINE (100% Binary 1/16 — Zero Triplets!) ====================
  function generateRollingGroovyBass(rng, cfg) {
    const S16 = cfg.ppq / 4; // 120 ticks
    const BAR = 16 * S16;
    const R = cfg.rootNote;
    const minReg = 36;
    const maxReg = 57;

    const patMorph  = cfg.macros.m1; // 0..0.24=Offbeat, 0.25..0.66=Binary 1/16 Gallops, 0.67..1.0=Full Rolling K-b-b-b
    const velGroove = cfg.macros.m2;
    const octBounce = cfg.macros.m3;
    const turnPass  = cfg.macros.m4;
    const gateLen   = clamp(cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.56, 0.38, 0.85);

    let activeSubSteps = [1, 2, 3];
    let styleName = 'Full-On Rolling (K-b-b-b)';
    if (patMorph < 0.25) {
      activeSubSteps = [2];
      styleName = 'Offbeat Goa/Prog (K - · - B - ·)';
    } else if (patMorph < 0.46) {
      activeSubSteps = [2, 3];
      styleName = 'Galope Driving 1/16 (K - · - b - b)';
    } else if (patMorph < 0.67) {
      activeSubSteps = rng.bool(0.55) ? [1, 3] : [1, 2];
      styleName = activeSubSteps[1] === 3 ? 'Syncopated Bounce (K - b - · - b)' : 'Double Push (K - b - b - ·)';
    }

    const v1 = Math.round(98 - velGroove * 26);
    const v2 = Math.round(108 + velGroove * 14);
    const v3 = Math.round(100 + velGroove * 12);
    const subVels = [0, v1, v2, v3];

    const octCandidateSteps = [2, 6, 10, 14, 15];
    const octMask = new Array(16).fill(false);
    octCandidateSteps.forEach(st => { if (rng.bool(octBounce * 0.75)) octMask[st] = true; });

    const notes = [];
    const cc = [];
    for (let b = 0; b < cfg.bars; b++) {
      const isFourth = ((b + 1) % 4 === 0);
      const isFinal  = (b === cfg.bars - 1);
      for (let beat = 0; beat < 4; beat++) {
        if (cfg.variation === 'D' && beat === 3) continue;
        const subs = (cfg.variation === 'B' && beat === 3) ? [1, 2, 3] : activeSubSteps;
        for (const sub of subs) {
          const stepInBar = beat * 4 + sub;
          const absTick = b * BAR + stepInBar * S16;
          let deg = 0;
          let oct = octMask[stepInBar] ? 1 : 0;
          if (cfg.variation === 'C' && sub === 2 && beat % 2 === 1 && octBounce > 0.12) oct = 1;
          if ((isFourth || isFinal) && beat === 3 && rng.bool(turnPass)) {
            deg = isFinal ? (sub === 3 ? 1 : -1) : (sub === 2 ? 4 : -1);
            oct = 0;
          }
          const pitch = foldToRegister(quantizeDegree(R, cfg.scale, deg, oct), minReg, maxReg);
          notes.push({
            pitch, startTick: absTick, durationTicks: Math.round(S16 * gateLen),
            velocity: clamp(subVels[sub], 60, 126),
            meta: { role: 'psy_bass', deg, oct, isAccent: (sub === 2) }
          });
        }
      }
      cc.push({ cc: 74, value: cfg.variation === 'C' ? 86 : 68, tick: b * BAR });
    }
    return { patternLabel: `${styleName} • Gate ${Math.round(gateLen*100)}%`, notes, ccAutomation: cc };
  }

  // ==================== 3.7 SPECIALIST 07: FM SQUELCH & GRID PERC (100% Binary 1/16 & 1/32 — Zero Triplets!) ====================
  function generateFmSquelchGrid(rng, cfg, refGrid) {
    const S16 = cfg.ppq / 4; // 120 ticks
    const S32 = cfg.ppq / 8; // 60 ticks
    const BAR = 16 * S16;
    const R = cfg.rootNote;
    const minReg = R + 12;
    const maxReg = R + 38;

    const burstFreq   = cfg.macros.m1;
    const ratchetAmt  = cfg.macros.m2; // Binary 1/32 bursts (NO 1/24 triplets!)
    const regSpread   = cfg.macros.m3;
    const refRespect  = cfg.macros.m4;
    const tonicAnchor = cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.62;

    const gridStyles = ['ping_pong_16', 'sample_hold_matrix', 'binary_32_zaps', 'offbeat_lasers'];
    const gStyle = rng.pick(gridStyles);

    // Prioritize clean Beat / Offbeat launch slots (`0, 2, 4, 6, 8, 10, 12, 14`) so bursts lock to the 4/4 pocket!
    const evenSlots = [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30];
    const syncSlots = [3, 7, 11, 15, 19, 23, 27, 31];
    const candidateSlots = rng.shuffle(evenSlots).slice(0, Math.ceil(3 + burstFreq * 6))
      .concat(rng.shuffle(syncSlots).slice(0, Math.floor(burstFreq * 3)))
      .sort((a, b) => a - b);

    const chosenAnchors = candidateSlots.map(st => ({
      step32: st,
      type: gStyle === 'sample_hold_matrix'
        ? 'sh_stream16'
        : (rng.bool(ratchetAmt * 0.65) ? rng.pick(['ratchet32_2', 'ratchet32_4']) : rng.pick(['double16', 'triple16', 'single16'])),
      isHighResp: (st % 8 >= 4),
      deg: rng.bool(tonicAnchor) ? 0 : rng.pick([1, 3, 4, -1])
    }));

    const notes = [];
    const cc = [];
    const numTwoBarBlocks = Math.ceil(cfg.bars / 2);

    for (let blk = 0; blk < numTwoBarBlocks; blk++) {
      for (const anc of chosenAnchors) {
        let stepInBlock = (cfg.variation === 'B') ? ((anc.step32 + 4) % 32) : anc.step32;
        const gs16 = blk * 32 + stepInBlock;
        if (gs16 >= cfg.bars * 16) continue;
        if (cfg.variation === 'D' && (Math.floor(gs16 / 16) % 2 === 0)) continue;

        if (refGrid.hasRef && refGrid.occ[gs16] && rng.bool(refRespect)) {
          if (gs16 + 2 < cfg.bars * 16 && !refGrid.occ[gs16 + 2]) stepInBlock += 2; // Shift by 2 steps to stay on even/offbeat phase!
          else if (gs16 + 1 < cfg.bars * 16 && !refGrid.occ[gs16 + 1]) stepInBlock += 1;
          else continue;
        }

        const baseTick = (blk * 32 + stepInBlock) * S16;
        if (baseTick >= cfg.bars * BAR) continue;
        const oct = (anc.isHighResp && rng.bool(0.35 + regSpread * 0.65)) ? 2 : (rng.bool(regSpread * 0.5) ? 1 : 0);
        const basePitch = foldToRegister(quantizeDegree(R + 12, cfg.scale, anc.deg, oct), minReg, maxReg);

        if (anc.type === 'sh_stream16') {
          for (let k = 0; k < 4; k++) {
            if (baseTick + k * S16 >= cfg.bars * BAR) break;
            const d = (k === 0 || rng.bool(tonicAnchor)) ? 0 : rng.pick([1, 3, 4]);
            const o = rng.int(0, regSpread > 0.5 ? 2 : 1);
            const p = foldToRegister(quantizeDegree(R + 12, cfg.scale, d, o), minReg, maxReg);
            notes.push({ pitch: p, startTick: baseTick + k * S16, durationTicks: Math.round(S16 * 0.54), velocity: 84 + (k % 2) * 24, meta: { role: 'fm_sh', isAccent: k % 2 === 1 } });
            cc.push({ cc: 74, value: rng.int(48, 124), tick: baseTick + k * S16 });
          }
        } else if (anc.type === 'ratchet32_2' || anc.type === 'ratchet32_4') {
          // Pure Binary 1/32nd Ratchet (2 hits = 1 sixteenth; 4 hits = 2 sixteenths — 100% locked to 1/16 grid!)
          const count = (anc.type === 'ratchet32_4' || cfg.variation === 'C') ? 4 : 2;
          for (let k = 0; k < count; k++) {
            if (baseTick + k * S32 >= cfg.bars * BAR) break;
            const p = foldToRegister(basePitch + (k === count - 1 && regSpread > 0.6 ? 12 : 0), minReg, maxReg);
            notes.push({ pitch: p, startTick: baseTick + k * S32, durationTicks: S32 - 8, velocity: (k === count - 1) ? 122 : 86, meta: { role: 'fm_ratchet', isAccent: (k === count - 1) } });
          }
          cc.push({ cc: 74, value: 122, tick: baseTick });
        } else if (anc.type === 'triple16') {
          const degs = [anc.deg, 1, 0];
          for (let k = 0; k < 3; k++) {
            if (baseTick + k * S16 >= cfg.bars * BAR) break;
            const p = foldToRegister(quantizeDegree(R + 12, cfg.scale, degs[k], oct), minReg, maxReg);
            notes.push({ pitch: p, startTick: baseTick + k * S16, durationTicks: Math.round(S16 * 0.62), velocity: 84 + k * 16, meta: { role: 'fm_grid', isAccent: k === 2 } });
          }
          cc.push({ cc: 74, value: 112, tick: baseTick });
        } else if (anc.type === 'double16') {
          notes.push({ pitch: basePitch, startTick: baseTick, durationTicks: S16 - 24, velocity: 86, meta: { role: 'fm_grid' } });
          if (baseTick + S16 < cfg.bars * BAR) {
            const ansP = foldToRegister(quantizeDegree(R + 12, cfg.scale, 0, oct), minReg, maxReg);
            notes.push({ pitch: ansP, startTick: baseTick + S16, durationTicks: S16 - 16, velocity: 114, meta: { role: 'fm_grid', isAccent: true } });
          }
          cc.push({ cc: 74, value: 98, tick: baseTick });
        } else {
          notes.push({ pitch: basePitch, startTick: baseTick, durationTicks: Math.round(S16 * 0.65), velocity: anc.isHighResp ? 114 : 96, meta: { role: 'fm_ping', isAccent: anc.isHighResp } });
          cc.push({ cc: 74, value: anc.isHighResp ? 110 : 74, tick: baseTick });
        }
      }
    }

    return { patternLabel: `FM ${gStyle.replace(/_/g, ' ')} 1/16 & 1/32 (${refGrid.hasRef ? 'Entrelazado 📌' : 'Libre'})`, notes, ccAutomation: cc };
  }

  // ==================== 3.8 SPECIALIST 08: CONTEXT-AWARE COUNTERPOINT (Audited: Voice-Led Counter-Motif) ====================
  /**
   * Audited with the Melodic Recognizability Rule:
   *   - Replaced `degPool[(s + rng.int(0,3)) % len]` random step-by-step pitch jumps and inside-loop `rng.bool(separation)`
   *     coin flips (which produced a different random Swiss-cheese pattern every bar!) with a composed, voice-led 16-step
   *     counter-melody arch (`counterArch16`) and deterministic threshold interlocking (`separation >= 0.35`).
   */
  function generateContextCounterpoint(rng, cfg, refGrid) {
    const S16 = cfg.ppq / 4;
    const BAR = 16 * S16;
    const R = cfg.rootNote;
    const baseRoot = R + 24;
    const minReg = R + 14;
    const maxReg = R + 36;

    const activity   = cfg.macros.m1;
    const modeDial   = cfg.macros.m2;
    const modalColor = cfg.macros.m3;
    const separation = cfg.macros.m4;
    const phraseHold = cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.46;

    let style = 'hocket', styleLabel = 'Hocket en Huecos';
    if (modeDial >= 0.80)      { style = 'mirror';   styleLabel = 'Espejo Armónico (Inversión)'; }
    else if (modeDial >= 0.60) { style = 'contrary'; styleLabel = 'Tejido Contrario (Pleiadians)'; }
    else if (modeDial >= 0.40) { style = 'canon3';   styleLabel = 'Canon Puntillo (+3/16)'; }
    else if (modeDial >= 0.22) { style = 'canon2';   styleLabel = 'Canon Corchea (+2/16)'; }

    // Composed, stepwise 16-step counter-melody arches (zero random pitch jumps!)
    const arches = modalColor > 0.52
      ? [
          [4, 5, 4, 3,  2, 3, 4, 2,  1, 2, 4, 5,  4, 2, 1, 0],
          [0, 1, 2, 4,  5, 4, 2, 1,  2, 4, 3, 2,  1, 2, 1, 0],
          [2, 4, 5, 4,  2, 1, 0, -1, 0, 1, 2, 4,  3, 2, 1, 0]
        ]
      : [
          [4, 4, 3, 2,  3, 4, 2, 0,  2, 3, 4, 3,  2, 1, 0, 0],
          [0, 2, 4, 3,  2, 4, 5, 4,  3, 2, 3, 2,  1, 2, 0, 0]
        ];
    const counterArch = rng.pick(arches);

    // Deterministic rhythmic mask for the 16-step counter-motif (repeats identically every bar!)
    const rhythmicMasks = [
      [0,0,1,1, 0,0,1,0, 0,0,1,1, 0,1,1,0], // Classic Offbeat Hocket Pockets
      [1,0,1,0, 0,1,1,0, 1,0,1,0, 0,1,0,1], // Pleiadians Syncopated Weave
      [0,0,1,0, 1,0,1,1, 0,0,1,0, 1,1,0,0]  // Answering Call
    ];
    const baseMask = rng.pick(rhythmicMasks);

    const cntCell = [];
    for (let s = 0; s < 16; s++) {
      const act = baseMask[s] === 1 || (activity > 0.72 && (s % 2 === 0));
      const keep = (activity < 0.40 && (s % 4 === 3)) ? false : act;
      const deg = counterArch[s];
      const hold2 = (s < 14 && (s === 2 || s === 10) && phraseHold >= 0.48);
      const slide = (phraseHold >= 0.38 && (s === 3 || s === 6 || s === 13));
      cntCell.push({ act: keep, deg, hold2, slide });
    }

    const notes = [];
    const cc = [];
    const totalSteps = cfg.bars * 16;
    const strictSep = (separation >= 0.40);

    for (let gs = 0; gs < totalSteps; gs++) {
      const barIdx = Math.floor(gs / 16);
      const stepInBar = gs % 16;
      if (cfg.variation === 'D' && barIdx % 2 === 0) continue;

      const cSlot = cntCell[(cfg.variation === 'B') ? ((stepInBar + 2) % 16) : stepInBar];

      if (refGrid.hasRef && (style === 'canon3' || style === 'canon2')) {
        const delaySteps = (style === 'canon3') ? 3 : 2;
        const srcStep = gs - delaySteps;
        if (srcStep < 0 || refGrid.attackPitch[srcStep] === null) continue;
        if (refGrid.attackPitch[gs] !== null && strictSep) continue;

        const srcPitch = refGrid.attackPitch[srcStep];
        const ansPitch = foldToRegister(srcPitch + (srcPitch > R + 28 ? -5 : 7), minReg, maxReg);
        const relSemi = ((ansPitch - R) % 12 + 12) % 12;
        const scIv = (SCALES[cfg.scale] || SCALES.phrygian_dominant).intervals;
        let bestIv = 0, minDiff = 99;
        for (const iv of scIv) { if (Math.abs(iv - relSemi) < minDiff) { minDiff = Math.abs(iv - relSemi); bestIv = iv; } }
        const snappedPitch = foldToRegister(R + 12 * Math.floor((ansPitch - R) / 12) + bestIv, minReg, maxReg);

        notes.push({
          pitch: snappedPitch, startTick: gs * S16, durationTicks: Math.round(S16 * (0.85 + phraseHold * 0.6)),
          velocity: 94, meta: { role: 'counter_canon', isSlide: false, isAccent: false }
        });
        continue;
      }

      if (refGrid.hasRef) {
        if (style === 'hocket' && refGrid.occ[gs] && strictSep) continue;
        if (style !== 'hocket' && refGrid.attackPitch[gs] !== null && strictSep) continue;
        // When ref has a long gap, allow counter-motif to sing even on non-mask even steps if activity > 0.5
        if (!cSlot.act && !(style === 'hocket' && !refGrid.occ[gs] && activity > 0.55 && stepInBar % 2 === 0)) continue;
      } else {
        if (!cSlot.act) continue;
        if (style === 'hocket' && (stepInBar % 4 === 0)) continue;
      }

      let deg = cSlot.deg;
      if ((style === 'contrary' || style === 'mirror') && refGrid.hasRef) {
        const nearRef = refGrid.attackPitch[Math.max(0, gs - 1)] || refGrid.attackPitch[gs];
        if (nearRef !== null) {
          deg = (style === 'mirror') ? (4 - ((nearRef - R) % 5)) : ((nearRef >= R + 28) ? counterArch[(15 - stepInBar)] : deg);
        }
      }
      const oct = (cfg.variation === 'C' && stepInBar % 4 === 2) ? 1 : 0;
      const span = (cSlot.hold2 && (!refGrid.hasRef || !refGrid.occ[Math.min(totalSteps - 1, gs + 1)])) ? 2 : 1;
      const pitch = clamp(quantizeDegree(baseRoot, cfg.scale, deg, oct), minReg, maxReg);

      notes.push({
        pitch, startTick: gs * S16,
        durationTicks: cSlot.slide ? (span * S16 + 18) : Math.round(span * S16 * 0.86),
        velocity: (stepInBar % 2 === 0) ? 100 : 86,
        meta: { role: 'context_counterpoint', deg, oct, isSlide: cSlot.slide, isAccent: (stepInBar % 4 === 2) }
      });
      if (span === 2) gs++;
    }

    for (let b = 0; b < cfg.bars; b++) cc.push({ cc: 74, value: clamp(62 + Math.round((b / cfg.bars) * 38), 30, 120), tick: b * BAR });
    return { patternLabel: `${styleLabel} (Motivo Guiado) • ${refGrid.hasRef ? 'Dúo con Ref 📌' : 'Autónomo'}`, notes, ccAutomation: cc };
  }

  // ==================== 3.9 SPECIALIST 09: TRANCE-GATE PAD & PSY STABS ====================
  function generateTranceGatePadStabs(rng, cfg) {
    const S16 = cfg.ppq / 4;
    const BAR = 16 * S16;
    const R = cfg.rootNote;
    const minReg = R + 12;
    const maxReg = R + 36;

    const gateVsStab = cfg.macros.m1;
    const gateDens   = cfg.macros.m2;
    const chordColor = cfg.macros.m3;
    const chordProg  = cfg.macros.m4;
    const voiceExt   = cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.45;

    function getVoicing(stageIdx) {
      let base = [0, 4, 7];
      if (chordColor > 0.70) base = [0, 1, 4, 7];
      else if (chordColor > 0.35) base = [0, 2, 4];

      let v = base;
      if (chordProg >= 0.25 && stageIdx > 0) {
        if (stageIdx === 1) v = chordColor > 0.35 ? [0, 2, 5] : [0, 5, 7];
        else if (stageIdx === 2) v = chordColor > 0.35 ? [-1, 2, 4] : [-1, 4, 6];
        else v = [0, 1, 4];
      }
      if (voiceExt > 0.62 && v.length < 4) return v.concat([v[1] + 7]);
      return v;
    }

    const notes = [];
    const cc = [];

    if (gateVsStab < 0.43) {
      // Strictly clean Offbeat & Syncopated Beat-Aligned Stab Pockets (step 2 = Beat 1 Offbeat `&`, step 6 = Beat 2 `&`, step 10 = Beat 3 `&`, step 14 = Beat 4 `&`)
      const pockets = [[2, 14], [2, 6, 14], [2, 10], [6, 14], [2, 6, 10], [0, 6, 14]];
      const pocket = rng.pick(pockets);
      for (let b = 0; b < cfg.bars; b++) {
        const voicing = getVoicing(Math.floor(b / 2) % 4);
        const isTurn = ((b + 1) % 4 === 0) || (b === cfg.bars - 1);
        pocket.forEach((st, pIdx) => {
          if (pIdx > 0 && !isTurn && !rng.bool(0.30 + gateDens * 0.65)) return;
          const step = (cfg.variation === 'B') ? ((st + 2) % 16) : st;
          const absTick = b * BAR + step * S16;
          const durTicks = Math.round(S16 * (pIdx === 0 ? 2.2 : 1.4));
          const vel = (pIdx === 0) ? 114 : 96;
          voicing.forEach((deg, vIdx) => {
            const pitch = foldToRegister(quantizeDegree(R + 12, cfg.scale, deg, (cfg.variation === 'C' && vIdx === voicing.length - 1) ? 1 : 0), minReg, maxReg);
            notes.push({ pitch, startTick: absTick, durationTicks: durTicks, velocity: vel - vIdx * 4, meta: { role: 'psy_chord_stab', deg, isAccent: (pIdx === 0) } });
          });
          cc.push({ cc: 74, value: pIdx === 0 ? 112 : 84, tick: absTick });
        });
      }
      return { patternLabel: `Psy Chord Stabs Offbeat [${pocket.join(',')}]`, notes, ccAutomation: cc };
    }

    const gateTemplates = [
      [1,0,1,1, 0,1,1,0, 1,0,1,1, 0,1,0,1],
      [1,1,0,1, 1,0,1,1, 0,1,1,0, 1,1,0,1],
      [1,0,1,0, 1,1,0,1, 1,0,1,0, 1,1,1,0],
      [0,0,1,1, 0,0,1,1, 0,0,1,1, 0,1,1,0], // Offbeat Pumping Gate (starts cleanly on step 2!)
      [1,0,1,0, 1,0,1,1, 1,0,1,0, 1,1,0,1],
      [1,1,1,0, 1,1,0,0, 1,1,1,0, 1,0,1,0]
    ];
    const mask = rng.pick(gateTemplates);

    for (let b = 0; b < cfg.bars; b++) {
      const voicing = getVoicing(Math.floor(b / 2) % 4);
      for (let s = 0; s < 16; s++) {
        if (cfg.variation === 'D' && s >= 8 && b % 2 === 0) continue;
        const mVal = mask[(cfg.variation === 'B') ? ((s + 2) % 16) : s];
        if (!mVal && !rng.bool((gateDens - 0.65) * 0.7)) continue;
        if (mVal && gateDens < 0.45 && (s % 2 === 1) && rng.bool(0.5)) continue;

        const absTick = b * BAR + s * S16;
        const isAcc = (s % 4 === 0 || s === 2 || s === 6 || s === 10 || s === 14);
        const durTicks = Math.round(S16 * (isAcc ? 0.82 : 0.64));
        const vel = isAcc ? 104 : 78;

        voicing.forEach((deg, vIdx) => {
          const pitch = foldToRegister(quantizeDegree(R + 12, cfg.scale, deg, (cfg.variation === 'C' && vIdx === 0) ? 1 : 0), minReg, maxReg);
          notes.push({ pitch, startTick: absTick, durationTicks: durTicks, velocity: vel - vIdx * 4, meta: { role: 'trance_gate_pad', deg, isAccent: isAcc } });
        });
      }
      cc.push({ cc: 74, value: clamp(Math.round(48 + (b / Math.max(1, cfg.bars)) * 56 + (cfg.variation === 'C' ? 16 : 0)), 24, 126), tick: b * BAR });
    }
    return { patternLabel: `Trance-Gate Polifónico 1/16`, notes, ccAutomation: cc };
  }

  // ==================== 3.10 SPECIALIST 10: CALL & RESPONSE RIFF DUET (Audited: Rhyming Answer A -> A_resolve) ====================
  /**
   * Audited with the Melodic Recognizability Rule:
   *   - Previously, `buildResponseHalf` picked TWO completely different `rStyle` styles for Bar 1 and Bar 2!
   *   - Now `rStyle` is picked ONCE per seed so Bar 1's high answer and Bar 2's high answer share the EXACT same rhythmic
   *     identity (Bar 1 ends open on `d2`/`d1`, Bar 2 rhymes and resolves cleanly to Tonic `0`)!
   *   - Also builds the low-register Call from a structured 4-note cell instead of per-step random `rng.pick([d1,d2])`.
   */
  function generatePsyCallResponseDuet(rng, cfg) {
    const S16 = cfg.ppq / 4;
    const S32 = cfg.ppq / 8;
    const BAR = 16 * S16;
    const R = cfg.rootNote;
    const minReg = R + 12; // F#3
    const maxReg = R + 38; // G#5

    const density     = cfg.macros.m1;
    const octContrast = cfg.macros.m2;
    const respBite32  = cfg.macros.m3;
    const slideAmt    = cfg.macros.m4;
    const callNonRoot = clamp(cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.22, 0.0, 1.0);

    const cells = [[0, 1, 3, 4], [0, 1, 2, 4], [0, -1, 1, 4], [0, 1, 4, 5]];
    const [d0, d1, d2, d3] = rng.pick(cells);

    const callLaunch = rng.bool(0.70) ? 0 : 2;
    const respLaunch = rng.bool(0.65) ? 8 : 10;

    // Structured Low Call Motif (Beats 1–2, steps `callLaunch..6`)
    const callContours = [
      [0, d1, 0, d2, d1, 0],
      [0, 0, d1, d2, 0, d1],
      [0, d2, d1, 0, -1, 0]
    ];
    const callContour = rng.pick(callContours);
    const callEvents = [];
    const openHold = rng.bool(0.55) ? 2 : 1;
    const openDeg = (callNonRoot > 0.05 && rng.bool(callNonRoot)) ? d1 : 0;
    callEvents.push({ step: callLaunch, durSteps: openHold, deg: openDeg, oct: 0, vel: 118, isSlide: false, isAccent: true, isResp: false });

    let s = callLaunch + openHold;
    let cIdx = 1;
    while (s < 7) {
      if (density < 0.55 && s === 5) { s++; continue; }
      const rawD = callContour[(cIdx++) % callContour.length];
      const deg = (callNonRoot <= 0.12 && rawD !== 0 && s % 2 === 0) ? 0 : rawD;
      const sl = (s === 5 && slideAmt > 0.40);
      callEvents.push({ step: s, durSteps: 1, deg, oct: 0, vel: (s % 2 === 0 ? 108 : 86), isSlide: sl, isAccent: (s % 2 === 0), isResp: false });
      s++;
    }

    // Pick ONE consistent Response Style for both bars so Bar 1 (Open) and Bar 2 (Resolved) form a memorable rhyming pair!
    const rStyle = respBite32 > 0.68
      ? rng.pick(['whip_32_ans', 'cascade_ans'])
      : rng.pick(['cascade_ans', 'mordent_ans', 'offbeat_stab_ans', 'whip_32_ans']);
    const hiOct = octContrast > 0.68 ? 2 : (octContrast > 0.30 ? 1 : 0);

    function buildResponseHalf(isBar2Turn) {
      const arr = [];
      const rs = respLaunch;

      if (rStyle === 'whip_32_ans') {
        arr.push({ step: rs,       durSteps: 0.45, deg: 0,  oct: 1,     vel: 92,  isSlide: false, isAccent: false, isResp: true });
        arr.push({ step: rs + 0.5, durSteps: 0.45, deg: d1, oct: hiOct, vel: 116, isSlide: false, isAccent: true,  isResp: true });
        arr.push({ step: rs + 1,   durSteps: 1,    deg: isBar2Turn ? d2 : d3, oct: hiOct, vel: 122, isSlide: true, isAccent: true, isResp: true });
        arr.push({ step: rs + 2,   durSteps: 2,    deg: isBar2Turn ? 0  : d2, oct: 1,     vel: 112, isSlide: false, isAccent: true, isResp: true });
      } else if (rStyle === 'offbeat_stab_ans') {
        arr.push({ step: 10, durSteps: 1.5, deg: isBar2Turn ? d2 : d3, oct: hiOct, vel: 120, isSlide: (slideAmt > 0.45), isAccent: true, isResp: true });
        arr.push({ step: 12, durSteps: 1,   deg: d1,                   oct: 1,     vel: 98,  isSlide: false,             isAccent: false,isResp: true });
        arr.push({ step: 14, durSteps: 1.6, deg: isBar2Turn ? 0  : d2, oct: 1,     vel: 116, isSlide: false,             isAccent: true, isResp: true });
      } else if (rStyle === 'mordent_ans') {
        const seq = isBar2Turn ? [d2, d3, d1, 0] : [d1, d2, d3, d2];
        seq.forEach((dg, idx) => {
          if (rs + idx < 16) {
            arr.push({ step: rs + idx, durSteps: (idx === 3 ? 1.8 : 1), deg: dg, oct: (idx <= 1 ? hiOct : 1), vel: (idx % 2 === 0 ? 116 : 90), isSlide: (idx < 3 && slideAmt > 0.35), isAccent: (idx === 0 || idx === 3), isResp: true });
          }
        });
      } else {
        const seq = isBar2Turn ? [d3, d2, d1, 0] : [d1, d2, d3, d2];
        seq.forEach((dg, idx) => {
          if (rs + idx < 16) {
            arr.push({ step: rs + idx, durSteps: (idx === 3 ? 1.8 : 0.88), deg: dg, oct: (idx === 0 ? hiOct : 1), vel: 118 - idx * 5, isSlide: (idx === 1 && slideAmt > 0.35), isAccent: (idx === 0 || idx === 3), isResp: true });
          }
        });
      }
      return arr;
    }

    const respA = buildResponseHalf(false);
    const respB = buildResponseHalf(true);

    const notes = [];
    const cc = [];
    for (let b = 0; b < cfg.bars; b++) {
      if (cfg.variation === 'D' && b % 2 === 0) continue;
      const evList = callEvents.concat((b % 2 === 1) ? respB : respA);

      for (const ev of evList) {
        const st = (cfg.variation === 'B') ? ((ev.step + 8) % 16) : ev.step;
        const absTick = b * BAR + Math.round(st * S16);
        const durTicks = ev.isSlide ? (Math.round(ev.durSteps * S16) + 20) : Math.max(24, Math.round(ev.durSteps * S16 * 0.84));
        const oct = ev.oct + ((cfg.variation === 'C' && ev.isResp && ev.oct < 2) ? 1 : 0);
        const pitch = clamp(quantizeDegree(R + 12, cfg.scale, ev.deg, oct), minReg, maxReg);

        notes.push({
          pitch, startTick: absTick, durationTicks: durTicks, velocity: ev.vel,
          meta: { role: ev.isResp ? 'duet_response' : 'duet_call', deg: ev.deg, oct, isSlide: ev.isSlide, isAccent: ev.isAccent }
        });
        cc.push({ cc: 74, value: ev.isResp ? 114 : 64, tick: absTick });
      }
    }

    return {
      patternLabel: `Dúo Call (${callLaunch === 0 ? 'Beat 1' : 'Offbeat'}) ↔ Resp Rima (${rStyle.replace('_ans','')})`,
      notes,
      ccAutomation: cc
    };
  }

  // ==================== 3.11 SPECIALIST 11: HYPNOTIC OSTINATO DRIVER (Rebuilt: 8 Distinct Archetypes — High Seed Variety!) ====================
  /**
   * Fixes the v3.2 issue where 9/10 seeds sounded identical:
   *   - Instead of filling 85% of all 16 steps on F#3, each seed deterministically selects:
   *     1. One of 8 Distinct Rhythmic Pocket Archetypes (with carved rests, distinct groove signatures, and Beat-1 or Offbeat launches).
   *     2. A distinct Base Anchor Voicing (Low Root `R+12`, High Root `R+24`, Fifth Drone `5th`, or Octave-Alternating Pedal).
   *     3. A 2-bar (32-step) asymmetric Bar-2 answer tail + distinct polymetric filter/velocity wave!
   */
  function generateHypnoticDroneOstinato(rng, cfg) {
    const S16 = cfg.ppq / 4;
    const S32 = cfg.ppq / 8;
    const BAR = 16 * S16;
    const R = cfg.rootNote;
    const minReg = R + 12;
    const maxReg = R + 34;

    const density      = cfg.macros.m1; // 0.25..0.85 (Controls pocket openness, NEVER over-fills 100%!)
    const gateContrast = cfg.macros.m2; // Short staccato vs long held drones
    const ratchetBite  = cfg.macros.m3; // 1/32 double-hits & sharp accents
    const filterWave   = cfg.macros.m4; // Polymetric CC74 sweep depth
    const inflectProb  = clamp(cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.32, 0.0, 0.85);

    // 8 Unmistakably Different 16-Step Ostinato Rhythmic Archetypes (1 = hit, 2 = accented/long hit, 0 = carved rest!)
    const archetypes = [
      { name: 'Morse Koxbox',       mask: [2,0,1,1, 0,0,2,0, 1,1,0,2, 0,1,0,0] },
      { name: 'Offbeat Pumping',    mask: [0,0,2,0, 0,0,2,1, 0,0,2,0, 0,1,2,0] },
      { name: 'X-Dream Industrial', mask: [2,0,0,2, 0,0,2,0, 2,0,0,2, 0,1,1,0] },
      { name: 'Galope Zenon',       mask: [0,0,1,2, 0,0,0,1, 0,0,1,2, 0,0,2,1] },
      { name: 'Euclidiano 5/16',    mask: euclideanMask(5, 16, rng.pick([0, 2])).map(x => x ? 2 : 0) },
      { name: 'Euclidiano 7/16',    mask: euclideanMask(7, 16, rng.pick([0, 2])).map((x, i) => x ? (i % 2 === 0 ? 2 : 1) : 0) },
      { name: 'Doble-Golpe Perc',   mask: [2,1,0,0, 2,1,0,0, 0,0,2,1, 0,2,0,0] },
      { name: 'Trance Telégrafo',   mask: [2,0,1,0, 1,0,2,0, 0,0,2,0, 1,0,1,1] }
    ];
    const arch = rng.pick(archetypes);

    // Seed also picks the Drone Center Register & Secondary Inflection Interval so pitch color varies across seeds!
    const baseOctaveOffset = rng.weightedPick([0, 1], [62, 38]); // F#3 gritty mid-low vs F#4 laser mid-high!
    const frictionDeg = rng.pick([1, -1, 4, 3]); // Phrygian b2, Subtonic b7, Power 5th, or Sci-Fi Tritone!

    // Build 32-step (2-Bar) Ostinato Memory
    const steps32 = [];
    for (let i = 0; i < 32; i++) {
      const inBar = i % 16;
      const baseCode = arch.mask[inBar];
      let active = baseCode > 0;

      // Scale density without destroying the archetype's signature silhouette!
      if (!active && density > 0.62 && (inBar % 2 === 0) && rng.bool((density - 0.55) * 0.9)) active = true;
      if (active && baseCode === 1 && density < 0.42 && rng.bool(0.55)) active = false;

      // Bar 2 (steps 26..31) introduces a distinct rhythmic turnaround variation!
      if (i >= 26 && i < 31 && rng.bool(0.45)) active = !active;

      const isAcc = (baseCode === 2) || (i === 30);
      const canHold2 = active && isAcc && (inBar < 14) && (arch.mask[(inBar + 1) % 16] === 0) && rng.bool(gateContrast * 0.65);
      const doRatchet = active && !canHold2 && isAcc && i > 0 && rng.bool(ratchetBite * 0.45);

      let deg = 0;
      let oct = baseOctaveOffset;
      let slide = false;

      if (active && rng.bool(inflectProb)) {
        const modeRoll = rng.next();
        if (modeRoll < 0.50) {
          // Octave bounce (+1 or -1 octave from base!)
          oct = baseOctaveOffset === 0 ? 1 : 0;
        } else {
          // Modal friction inflection (b2, b7, 5th, or tritone) sliding back!
          deg = frictionDeg;
          slide = rng.bool(0.65);
        }
      }

      steps32.push({ active, isAcc, canHold2, doRatchet, deg, oct, slide });
    }

    const notes = [];
    const cc = [];
    const waveCycleSteps = rng.pick([5, 6, 7, 10, 12]);

    for (let b = 0; b < cfg.bars; b++) {
      for (let s = 0; s < 16; s++) {
        if (cfg.variation === 'D' && b % 2 === 1 && s >= 4 && s <= 11) continue;
        const gs = b * 16 + s;
        const absTick = gs * S16;

        const lfo = Math.sin((gs / waveCycleSteps) * Math.PI * 2);
        const cutVal = clamp(Math.round(62 + lfo * (18 + filterWave * 38) + (gs / (cfg.bars * 16)) * 18), 20, 127);
        cc.push({ cc: 74, value: cutVal, tick: absTick });

        const idx32 = (b % 2) * 16 + ((cfg.variation === 'B') ? ((s + 2) % 16) : s);
        const c = steps32[idx32];
        if (!c.active) continue;

        const oct = c.oct + ((cfg.variation === 'C' && c.isAcc && c.oct === 0) ? 1 : 0);
        const pitch = foldToRegister(quantizeDegree(R + 12, cfg.scale, c.deg, oct), minReg, maxReg);

        if (c.doRatchet) {
          notes.push({ pitch, startTick: absTick,       durationTicks: S32 - 8, velocity: 90,  meta: { role: 'ostinato_ratchet' } });
          notes.push({ pitch, startTick: absTick + S32, durationTicks: S32 - 8, velocity: 122, meta: { role: 'ostinato_ratchet', isAccent: true } });
        } else if (c.canHold2 && s < 15) {
          notes.push({ pitch, startTick: absTick, durationTicks: Math.round(S16 * 1.84), velocity: 118, meta: { role: 'ostinato_hold', isAccent: true, isSlide: c.slide } });
          s++;
        } else {
          const shortGate = clamp(0.68 - gateContrast * 0.30, 0.34, 0.72);
          notes.push({
            pitch, startTick: absTick,
            durationTicks: c.slide ? (S16 + 20) : Math.round(S16 * (c.isAcc ? 0.78 : shortGate)),
            velocity: c.isAcc ? 120 : 76,
            meta: { role: 'ostinato_pulse', deg: c.deg, oct, isSlide: c.slide, isAccent: c.isAcc }
          });
        }
      }
    }

    return {
      patternLabel: `Ostinato "${arch.name}" (Reg ${baseOctaveOffset === 0 ? 'Mid' : 'High'} • Filtro c/${waveCycleSteps}p)`,
      notes,
      ccAutomation: cc
    };
  }

  // ==================== 3.12 SPECIALIST 12: PRE-DROP RISER & BINARY BUILD-UP (Deterministic Arp/Pedal Climb) ====================
  function generateRiserTransitionFill(rng, cfg) {
    const S16 = cfg.ppq / 4; // 120
    const BAR = 16 * S16;    // 1920
    const totalTicks = cfg.bars * BAR;
    const R = cfg.rootNote;
    const minReg = R + 12;
    const maxReg = R + 43;

    const accelAmt   = cfg.macros.m1;
    const octClimb   = cfg.macros.m2;
    const endTension = cfg.macros.m3;
    const preDropGap = cfg.macros.m4;
    const arpVsNote  = cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.60;

    const gapTicks = preDropGap < 0.15 ? 0 : (preDropGap < 0.55 ? 4 * S16 : (preDropGap < 0.85 ? 8 * S16 : 16 * S16));
    const activeEndTick = Math.max(BAR, totalTicks - gapTicks);

    const arpCells = [[0, 1, 2, 4], [0, 1, 4, 5], [0, 2, 4, 7], [0, 1, 3, 4]];
    const arpCell = rng.pick(arpCells);

    const notes = [];
    const cc = [];
    let curTick = 0;
    let stepCounter = 0;

    while (curTick < activeEndTick) {
      const prog = curTick / activeEndTick;
      let stepTicks = 2 * S16;
      if (accelAmt < 0.35) {
        stepTicks = prog < 0.5 ? 2 * S16 : S16;
      } else {
        if (prog < 0.25)      stepTicks = 4 * S16;
        else if (prog < 0.50) stepTicks = 2 * S16;
        else if (prog < 0.78) stepTicks = S16;
        else                  stepTicks = S16 / 2;
      }
      if (cfg.variation === 'B' && prog < 0.25) stepTicks = 2 * S16;

      // Deterministic Arp vs Fixed-Note ratio (no random coin-flip breaking the arpeggio pattern!)
      let deg = 0;
      if (prog >= 0.82) {
        deg = endTension > 0.45 ? 1 : 0;
      } else if (arpVsNote >= 0.65) {
        deg = arpCell[stepCounter % arpCell.length];
      } else if (arpVsNote >= 0.30) {
        deg = (stepCounter % 2 === 0) ? 0 : arpCell[Math.floor(stepCounter / 2) % arpCell.length];
      } else {
        deg = (prog > 0.5 && endTension > 0.6) ? 1 : 0;
      }

      const climbOct = Math.floor(prog * (0.6 + octClimb * 2.1));
      const pitch = clamp(quantizeDegree(R + 12, cfg.scale, deg, climbOct), minReg, maxReg);
      const dur = Math.min(Math.round(stepTicks * 0.76), activeEndTick - curTick);
      const vel = clamp(Math.round(76 + prog * 50), 72, 127);

      notes.push({
        pitch, startTick: curTick, durationTicks: Math.max(20, dur), velocity: vel,
        meta: { role: 'riser_build', deg, oct: climbOct, isAccent: (prog > 0.78 || stepCounter % 4 === 0) }
      });

      cc.push({ cc: 74, value: clamp(Math.round(32 + prog * 95), 24, 127), tick: curTick });
      if (stepCounter % 4 === 0) {
        cc.push({ cc: 71, value: clamp(Math.round(44 + prog * 68), 30, 120), tick: curTick });
      }
      curTick += stepTicks;
      stepCounter++;
    }

    const gapBeats = Math.round(gapTicks / cfg.ppq);
    return {
      patternLabel: `Build-Up Binario (1/4→1/8→1/16→1/32) • +${Math.round(octClimb*2)} Oct • Silencio Pre-Drop: ${gapBeats} pulsos`,
      notes,
      ccAutomation: cc
    };
  }

  // ==================== 3.13 SPECIALIST 13: PIERCING RIFF & ICONIC MELODIC HOOK (Xerox & Illumination / Infected / Early Astrix) ====================
  /**
   * True Hybrid of Razor-Sharp Piercing 1/16 Riffing + Unforgettable Melodic Hook ("recognized years later"):
   *   Why v3.7 lost the piercing riff bite: it stripped all 1/16 riffing out of the main phrase and turned Mode 13 into a slow pad/anthem.
   *   Why v3.4-v3.5 lost melodic memorability: random per-step coin-flips drowned the melody in chaotic 1/16 pedal chatter.
   *
   *   How Israeli Full-On legends (Xerox & Illumination, Infected Mushroom, Space Cat, Early Astrix) fuse BOTH in ONE lead:
   *   1. Tightly Coupled 2-Bar Hybrid Sentence (`32` steps) repeated & developed as a 4-Bar Period (`Antecedent Bars 1-2` -> `Consequent Bars 3-4`):
   *      - **THE PIERCING RIFF ENGINE** (same register `F#4`, sharp staccato `0.58` gates, crisp accented modal stabs + optional `1/32` double-whip):
   *        Plays a locked, deterministic 1/16 oblique riff cell (e.g. `0 - 0 - b2 - 0 | 3 - 0 - 4 - 3` or offbeat laser `.. 0 - b2 | 0 - 3 - 0 - 4`)
   *        that propels the track with razor-sharp aggression and immediately LAUNCHES into the Sung Hook!
   *      - **THE ICONIC MELODIC HOOK** (`3+1` dotted-8th sigh, `4+2+2` anthem call, or `3+3+2` Goa tresillo):
   *        Takes flight directly out of the riff's last 1/16th note using a signature Gap-Fill interval + stepwise resolution
   *        (`5 -> b6 -> 5 -> 4 -> 3`, `1 -> 5 -> 4 -> 3 -> b2`, `3 -> 4 -> 3 -> b2 -> 1`).
   *   2. 100% Rhythmic & Motivic Rhyme across all 4 Bars (ZERO random coin-flips inside the loop!):
   *      - **Bars 1–2 (Question):** Piercing Riff Thrust -> Iconic Melodic Hook (Open Half-Cadence on `3rd`, `b2`, or `5th`) -> Piercing Riff Reload!
   *      - **Bars 3–4 (Answer):** EXACT SAME Piercing Riff Thrust -> Answering/Lifted Melodic Hook resolving stepwise home to `Root 0` -> Turnaround Whip!
   */
  function generateHommegaPiercingLead(rng, cfg) {
    const S16 = cfg.ppq / 4; // 120 ticks
    const BAR = 16 * S16;    // 1920 ticks
    const R = cfg.rootNote;
    const baseRoot = R + 24; // F#4 piercing & vocal center (all riff + melody live in the SAME cohesive lead voice!)

    const riffBite    = cfg.macros.m1; // 0.25..0.95 (1/16 staccato riff propulsion, density & 1/32 reload whip)
    const singRatio   = cfg.macros.m2; // 0.15..0.95 (Balance between sung hook length & 1/16 piercing riffing)
    const bar3Dev     = cfg.macros.m3; // 0.00..1.00 (Bars 3-4 development: 0=Parallel Rhyme, 0.5=Climax Peak Lift, 1.0=Harmonic Sequence)
    const acidEdge    = cfg.macros.m4; // 0.10..0.98 (Stepwise glide whips & aggressive resonant filter bite CC74)
    const pedalAnchor = clamp(cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.64, 0.20, 0.90);

    // 8 Iconic Melodic + Riff Theme Families:
    //   `rStabs`: 3 progressive modal degrees punched by the 1/16 riff to build tension into the sing!
    //   `callSing`: 4-note memorable sung melody in Bars 1-2 (ends on open suspense degree!)
    //   `ansSingPeak`: 4-note climax answer in Bars 3-4 (lifts peak + resolves stepwise to Root `0`!)
    //   `ansSingSeq` : 4-note harmonic sequence answer in Bars 3-4 (shifts contour then resolves to Root `0`!)
    //   `whip4`      : 4-note 1/16 piercing turnaround reload at the end of Bar 4!
    const hybridThemes = [
      {
        name: 'Xerox & Illumination (Riff 1-b2-3 → Canto 5-b6-5-3)',
        rStabs: [1, 2, 3],
        callSing: [4, 5, 4, 2], ansSingPeak: [5, 6, 4, 0], ansSingSeq: [3, 4, 2, 0],
        reload4: [0, 1, 2, 1],  whip4: [4, 2, 1, -1]
      },
      {
        name: 'HOMmega Hijaz Hook (Riff Pedal → Suspiro 3-4-3-b2)',
        rStabs: [1, 2, 1],
        callSing: [2, 3, 2, 1], ansSingPeak: [4, 5, 2, 0], ansSingSeq: [3, 4, 1, 0],
        reload4: [0, -1, 1, 2], whip4: [3, 2, 1, 0]
      },
      {
        name: 'Infected Classical Bite (Riff Menor → Salto 5ta-b6-4-3)',
        rStabs: [-1, 1, 2],
        callSing: [4, 5, 3, 2], ansSingPeak: [4, 7, 4, 0], ansSingSeq: [2, 3, 1, 0],
        reload4: [0, 2, 1, 0],  whip4: [4, 3, 2, 1]
      },
      {
        name: 'Astrix Sunrise Laser (Riff 1-3-4 → Himno 5-4-3-2)',
        rStabs: [2, 3, 4],
        callSing: [4, 3, 2, 4], ansSingPeak: [5, 4, 2, 0], ansSingSeq: [6, 5, 2, 0],
        reload4: [0, 2, 3, 2],  whip4: [5, 4, 2, 1]
      },
      {
        name: 'Space Cat Piercer (Riff b2-4-3 → Canto b6-5-4-3)',
        rStabs: [1, 3, 2],
        callSing: [5, 4, 3, 2], ansSingPeak: [6, 5, 2, 0], ansSingSeq: [4, 3, 1, 0],
        reload4: [0, 1, 3, 1],  whip4: [3, 2, 1, -1]
      },
      {
        name: 'Byzantine Full-On (Riff Sensible -1/b2 → Arco 3-5-4-3)',
        rStabs: [-1, 1, 2],
        callSing: [2, 4, 3, 2], ansSingPeak: [4, 5, 2, 0], ansSingSeq: [3, 2, 1, 0],
        reload4: [-1, 0, 1, 2], whip4: [4, 2, 1, -1]
      },
      {
        name: 'Octave-5th Anthem (Riff Tracción → Vuelo 5-8-b6-5)',
        rStabs: [2, 4, 3],
        callSing: [4, 7, 5, 4], ansSingPeak: [5, 7, 4, 0], ansSingSeq: [4, 5, 2, 0],
        reload4: [0, 2, 4, 2],  whip4: [5, 4, 2, 1]
      },
      {
        name: 'Phrygian Razor (Riff Mordida b2 → Gancho 4-3-b2-3)',
        rStabs: [1, 1, 2],
        callSing: [3, 2, 1, 2], ansSingPeak: [4, 3, 1, 0], ansSingSeq: [2, 1, -1, 0],
        reload4: [0, 1, 0, -1], whip4: [2, 1, 0, -1]
      }
    ];
    const th = rng.pick(hybridThemes);

    // Build ONE deterministic 8-step (2-Beat) Piercing 1/16 Riff Cell (`riff8`) per seed!
    // Uses `pedalAnchor` (`m5`) to lock downbeats/offbeats to Root `0` while punching `th.rStabs` with razor staccato accents:
    const pA = pedalAnchor >= 0.45 ? 0 : th.rStabs[0];
    const pB = pedalAnchor >= 0.62 ? 0 : th.rStabs[1];
    const pC = pedalAnchor >= 0.30 ? 0 : -1;
    const riffPatterns8 = [
      // 1. Classic Xerox Machine-Gun Gallop: Root-Root-Stab0-Root | Stab1-Root-Stab2-(breath/pickup)
      [
        { s: 0, d: 0, acc: true },  { s: 1, d: pA, acc: false }, { s: 2, d: th.rStabs[0], acc: true }, { s: 3, d: 0, acc: false },
        { s: 4, d: th.rStabs[1], acc: true }, { s: 5, d: pB, acc: false }, { s: 6, d: th.rStabs[2], acc: true, sl: true }
        // step 7 = surgical 1/16 breath cut right before the Sung Hook hits! (if riffBite >= 0.88, fills step 7 pickup)
      ],
      // 2. HOMmega Offbeat Laser Thrust: (2-step silence on Beat 1) -> `&` double-stab -> Beat 2 oblique pedal climb!
      [
        { s: 2, d: 0, acc: true },  { s: 3, d: th.rStabs[0], acc: false },
        { s: 4, d: pC, acc: false },{ s: 5, d: th.rStabs[1], acc: true }, { s: 6, d: pB, acc: false }, { s: 7, d: th.rStabs[2], acc: true, sl: true }
      ],
      // 3. Infected Syncopated Pocket Riff: Beat 1 stab + air pocket on step 1 -> 1/16 drive!
      [
        { s: 0, d: 0, acc: true },  /* s:1 pocket! */ { s: 2, d: th.rStabs[0], acc: true }, { s: 3, d: pA, acc: false },
        { s: 4, d: 0, acc: false }, { s: 5, d: th.rStabs[1], acc: true }, { s: 6, d: pB, acc: false }, { s: 7, d: th.rStabs[2], acc: true, sl: true }
      ],
      // 4. Astrix Driving Oblique 1/16s: 0 - Stab0 - 0 - Stab1 | 0 - Stab1 - Stab2 - (cut)
      [
        { s: 0, d: pC, acc: true }, { s: 1, d: th.rStabs[0], acc: true }, { s: 2, d: 0, acc: false }, { s: 3, d: th.rStabs[1], acc: true },
        { s: 4, d: pA, acc: false },{ s: 5, d: th.rStabs[1], acc: false },{ s: 6, d: th.rStabs[2], acc: true, sl: true }
      ]
    ];
    const chosenRiff8 = rng.pick(riffPatterns8);

    // 5 Hybrid 2-Bar (32-Step) Architectures that fuse `chosenRiff8` + `4-note Iconic Sung Hook` seamlessly!
    // Every single architecture keeps the riff and the melody locked in an unforgettable conversation:
    const hybridLayouts = [
      { id: 'thrust_into_anthem', label: 'Riff Punzante 1c → Canto Himno 2c' },     // Bar 1: 8-step Riff + 3+1 Sung Call + 4-step Riff | Bar 2: 3+3+2 Sung Hook -> 4-step Cadence + 4-step Riff Reload!
      { id: 'call_sing_riff_ans', label: 'Canto Firma → Metralleta Riff 1/16' },    // Bar 1: Beat 1-2 Iconic 3+3+2 Sing -> Beat 3-4 Piercing Riff | Bar 2: Beat 1-2 Answering Sing -> Beat 3-4 Piercing Riff!
      { id: 'interlocked_hook',   label: 'Riff 2p ↔ Canto Tresillo 3+3+2' },        // Bar 1: 8-step Piercing Riff -> 8-step Tresillo Sing (3+3+2) | Bar 2: 4-step Riff -> 6-step Soaring Sing + 2p Res -> 4-step Whip!
      { id: 'offbeat_whip_anthem',label: 'Láser Offbeat 1/16 → Arco Cantado' },     // Bar 1: Offbeat Riff (0..7) -> Dotted-8th Sigh (8..11) -> Riff (12..15) | Bar 2: Riff (16..19) -> Sung Arch (20..29) -> Reload!
      { id: 'fullon_power_hook',  label: 'Doble Riff Punzante → Clímax Cantado' }   // High-energy Full-On: 12 steps Piercing Riff (Bar 1.1-1.3) -> Syncopated Sung Hook (steps 12..25) -> 6-step Piercing Reload!
    ];
    const layout = singRatio >= 0.75
      ? rng.pick([hybridLayouts[0], hybridLayouts[1], hybridLayouts[2]])
      : (singRatio <= 0.32 ? rng.pick([hybridLayouts[3], hybridLayouts[4], hybridLayouts[2]]) : rng.pick(hybridLayouts));

    // Helper: emit the 8-step Piercing Riff at `baseStep` (with optional 1/32 double-whip on step+2 when `riffBite` is high!)
    function emitRiff8(out, baseStep) {
      for (const r of chosenRiff8) {
        if (riffBite < 0.42 && (r.s === 3 || r.s === 5)) continue;
        // Signature 1/32 razor double-tap on step +2 when riffBite >= 0.80!
        if (r.s === 2 && riffBite >= 0.80 && acidEdge >= 0.55) {
          out.push({ step: baseStep + 2,   dur: 0.46, deg: 0,   vel: 92,  slide: false, acc: false, sing: false, isRiff: true });
          out.push({ step: baseStep + 2.5, dur: 0.46, deg: r.d, vel: 120, slide: false, acc: true,  sing: false, isRiff: true });
          continue;
        }
        const doSl = Boolean(r.sl && acidEdge >= 0.35);
        const vel  = r.acc ? (r.d === 0 ? 112 : 120) : (r.d === 0 ? 84 : 96);
        out.push({ step: baseStep + r.s, dur: 1, deg: r.d, vel, slide: doSl, acc: r.acc, sing: false, isRiff: true });
      }
      if (riffBite >= 0.88 && !chosenRiff8.some(x => x.s === 7)) {
        out.push({ step: baseStep + 7, dur: 1, deg: 0, vel: 86, slide: false, acc: false, sing: false, isRiff: true });
      }
    }

    // Helper: emit a 4-step Piercing Riff Reload / Turnaround cell at `baseStep`
    function emitRiff4(out, baseStep, degs4, isTurnWhip) {
      for (let k = 0; k < 4; k++) {
        if (k === 3 && !isTurnWhip && riffBite < 0.65) continue; // Clean 1/16 breath pocket before Beat 1!
        const dg = (k % 2 === 0 && !isTurnWhip && pedalAnchor >= 0.65) ? 0 : degs4[k];
        const isAcc = (k === 0 || k === 2 || (isTurnWhip && k === 3));
        const sl = isTurnWhip ? (k === 0 || k === 2) : (k === 2 && acidEdge >= 0.50);
        out.push({
          step: baseStep + k, dur: 1, deg: dg,
          vel: isAcc ? 118 : 88,
          slide: sl, acc: isAcc, sing: false, isRiff: true
        });
      }
    }

    // Helper: emit the 4-note Iconic Sung Hook `[s0, s1, s2, s3]` in one of our memorable rhythmic meters!
    function emitSingHook(out, baseStep, sDegs, spanSteps) {
      const [s0, s1, s2, s3] = sDegs;
      const gl = (acidEdge >= 0.30);
      if (spanSteps === 12) {
        // 12-step (3-Beat) Iconic Goa/Full-On Hook: `3 + 3 + 2 + 4` (Tresillo into Quarter Cadence!)
        out.push({ step: baseStep,     dur: 3, deg: s0, vel: 122, slide: gl,    acc: true,  sing: true, isRiff: false });
        out.push({ step: baseStep + 3, dur: 3, deg: s1, vel: 118, slide: gl,    acc: true,  sing: true, isRiff: false });
        out.push({ step: baseStep + 6, dur: 2, deg: s2, vel: 112, slide: gl,    acc: false, sing: true, isRiff: false });
        out.push({ step: baseStep + 8, dur: 4, deg: s3, vel: 120, slide: false, acc: true,  sing: true, isRiff: false });
      } else if (spanSteps === 10) {
        // 10-step Soaring Arch: `4 + 2 + 2 + 2` (or `3 + 1 + 2 + 4`)
        out.push({ step: baseStep,     dur: 3, deg: s0, vel: 122, slide: gl,    acc: true,  sing: true,  isRiff: false });
        out.push({ step: baseStep + 3, dur: 1, deg: s1, vel: 106, slide: gl,    acc: false, sing: false, isRiff: false });
        out.push({ step: baseStep + 4, dur: 2, deg: s2, vel: 114, slide: gl,    acc: true,  sing: true,  isRiff: false });
        out.push({ step: baseStep + 6, dur: 4, deg: s3, vel: 120, slide: false, acc: true,  sing: true,  isRiff: false });
      } else {
        // 8-step (2-Beat) Compact Memorable Hook: `3 + 3 + 2` (using s0 -> s1 -> s3) or `3 + 1 + 2 + 2`!
        if (singRatio >= 0.55) {
          out.push({ step: baseStep,     dur: 3, deg: s0, vel: 122, slide: gl,    acc: true,  sing: true, isRiff: false });
          out.push({ step: baseStep + 3, dur: 3, deg: s1, vel: 118, slide: gl,    acc: true,  sing: true, isRiff: false });
          out.push({ step: baseStep + 6, dur: 2, deg: s3, vel: 116, slide: false, acc: true,  sing: true, isRiff: false });
        } else {
          out.push({ step: baseStep,     dur: 3, deg: s0, vel: 122, slide: gl,    acc: true,  sing: true,  isRiff: false });
          out.push({ step: baseStep + 3, dur: 1, deg: s1, vel: 104, slide: false, acc: false, sing: false, isRiff: false });
          out.push({ step: baseStep + 4, dur: 2, deg: s2, vel: 114, slide: gl,    acc: true,  sing: true,  isRiff: false });
          out.push({ step: baseStep + 6, dur: 2, deg: s3, vel: 116, slide: false, acc: true,  sing: true,  isRiff: false });
        }
      }
    }

    // Select Bars 3-4 Consequent Answer degrees from `bar3Dev` (`m3`):
    let ansDegs = th.callSing.slice(0, 3).concat([0]); // `0..0.34`: Parallel Symmetrical Rhyme (same notes, resolves last note to Root 0!)
    let formTag = 'Rima Simétrica';
    if (bar3Dev >= 0.70) {
      ansDegs = th.ansSingSeq;
      formTag = 'Secuencia → Raíz';
    } else if (bar3Dev >= 0.35) {
      ansDegs = th.ansSingPeak;
      formTag = 'Clímax → Raíz';
    }

    // Build deterministic 2-Bar Half (`halfIdx = 0` -> Bars 1-2 Antecedent; `halfIdx = 1` -> Bars 3-4 Consequent):
    // Notice: Bars 3-4 use the EXACT SAME rhythmic & riff architecture as Bars 1-2!
    function buildHybridTwoBars(baseOff, sDegs, isClosingHalf) {
      const evs = [];
      const tailReload = isClosingHalf ? th.whip4 : th.reload4;

      if (layout.id === 'thrust_into_anthem') {
        // Bar A: 8-step Piercing Riff (0..7) -> 3+1 Sung Teaser (8..11) -> 4-step Riff Thrust (12..15)
        // Bar B: Full 12-step Iconic Anthem Hook (16..27: 3+3+2+4!) -> 4-step Piercing Reload/Whip (28..31)!
        emitRiff8(evs, baseOff + 0);
        evs.push({ step: baseOff + 8,  dur: 3, deg: sDegs[0], vel: 120, slide: true,  acc: true,  sing: true,  isRiff: false });
        evs.push({ step: baseOff + 11, dur: 1, deg: sDegs[1], vel: 104, slide: false, acc: false, sing: false, isRiff: false });
        emitRiff4(evs, baseOff + 12, th.reload4, false);
        emitSingHook(evs, baseOff + 16, sDegs, 12);
        emitRiff4(evs, baseOff + 28, tailReload, isClosingHalf);

      } else if (layout.id === 'call_sing_riff_ans') {
        // Bar A: 8-step Iconic Sung Hook (0..7) -> 8-step Piercing Riff Answer (8..15)!
        // Bar B: 12-step Expanded Sung Hook (16..27) -> 4-step Piercing Reload/Whip (28..31)!
        emitSingHook(evs, baseOff + 0, th.callSing, 8);
        emitRiff8(evs, baseOff + 8);
        emitSingHook(evs, baseOff + 16, sDegs, 12);
        emitRiff4(evs, baseOff + 28, tailReload, isClosingHalf);

      } else if (layout.id === 'interlocked_hook') {
        // Bar A: 8-step Piercing Riff (0..7) -> 8-step Sung Hook (8..15)
        // Bar B: 4-step Riff Thrust (16..19) -> 8-step Answering Sung Cadence (20..27) -> 4-step Whip (28..31)!
        emitRiff8(evs, baseOff + 0);
        emitSingHook(evs, baseOff + 8, th.callSing, 8);
        emitRiff4(evs, baseOff + 16, [0, th.rStabs[0], 0, th.rStabs[2]], false);
        emitSingHook(evs, baseOff + 20, sDegs, 8);
        emitRiff4(evs, baseOff + 28, tailReload, isClosingHalf);

      } else if (layout.id === 'offbeat_whip_anthem') {
        // Bar A: Piercing Riff (0..7) -> 4-step Soaring Sing Peak (8..11) -> 4-step Riff (12..15)
        // Bar B: 4-step Riff Pickup (16..19) -> 10-step Sung Resolution Arch (20..29) -> 2-step Breath / Whip (30..31)!
        emitRiff8(evs, baseOff + 0);
        evs.push({ step: baseOff + 8, dur: 4, deg: sDegs[0], vel: 122, slide: (acidEdge >= 0.4), acc: true, sing: true, isRiff: false });
        emitRiff4(evs, baseOff + 12, th.reload4, false);
        emitRiff4(evs, baseOff + 16, [0, th.rStabs[0], th.rStabs[1], th.rStabs[2]], false);
        emitSingHook(evs, baseOff + 20, sDegs, 10);
        if (isClosingHalf && riffBite >= 0.55) {
          evs.push({ step: baseOff + 30, dur: 1, deg: 1,  vel: 112, slide: true,  acc: true,  sing: false, isRiff: true });
          evs.push({ step: baseOff + 31, dur: 1, deg: -1, vel: 118, slide: false, acc: true,  sing: false, isRiff: true });
        }

      } else {
        // `fullon_power_hook`: Maximum Xerox / Space Cat 1/16 Riff Drive + Unmistakable 10-step Melodic Climax!
        // Bar A: 8-step Riff (0..7) + 4-step Riff Climb (8..11) -> 4-step Sung Launch (12..15)
        // Bar B: 8-step Sung Hook Continuation (16..23) -> 8-step Piercing Machine-Gun Riff Reload (24..31)!
        emitRiff8(evs, baseOff + 0);
        emitRiff4(evs, baseOff + 8, [0, th.rStabs[1], 0, th.rStabs[2]], false);
        evs.push({ step: baseOff + 12, dur: 4, deg: sDegs[0], vel: 124, slide: true, acc: true, sing: true, isRiff: false });
        emitSingHook(evs, baseOff + 16, [sDegs[1], sDegs[2], sDegs[1], sDegs[3]], 8);
        if (isClosingHalf) {
          emitRiff4(evs, baseOff + 24, th.reload4, false);
          emitRiff4(evs, baseOff + 28, th.whip4, true);
        } else {
          emitRiff8(evs, baseOff + 24);
        }
      }

      return evs;
    }

    const fullFourBars = buildHybridTwoBars(0, th.callSing, false)
      .concat(buildHybridTwoBars(32, ansDegs, true))
      .sort((a, b) => a.step - b.step);

    const fourBarEvents = [];
    const fourBarCC = [];

    for (const ev of fullFourBars) {
      const startTick = Math.round(ev.step * S16);
      const rawDur    = Math.round(ev.dur * S16);
      // Razor-sharp staccato gates (`0.58` on Root pedal, `0.72` on modal riff stabs) vs full vocal sustain (`0.93`) on Sung Hook!
      const gateMul   = ev.sing ? 0.93 : (ev.deg === 0 ? 0.58 : 0.72);
      const durTicks  = ev.slide ? (rawDur + 18) : Math.max(22, Math.round(rawDur * gateMul));

      fourBarEvents.push({
        relTick: startTick, durTicks,
        deg: ev.deg, vel: ev.vel,
        isSlide: !!ev.slide, isAccent: !!ev.acc, isSing: !!ev.sing, isRiff: !!ev.isRiff
      });

      if (ev.sing && ev.dur >= 2) {
        const cPeak = clamp(Math.round(90 + acidEdge * 34), 82, 126);
        fourBarCC.push({ relTick: startTick, cc: 74, value: 72 });
        fourBarCC.push({ relTick: startTick + Math.round(rawDur * 0.52), cc: 74, value: cPeak });
        fourBarCC.push({ relTick: startTick + Math.max(10, rawDur - 12), cc: 74, value: 78 });
      } else {
        // Sharp percussive filter snap on accented riff stabs vs tight closed bite on pedal 16ths!
        fourBarCC.push({ relTick: startTick, cc: 74, value: ev.acc ? clamp(Math.round(84 + acidEdge * 28), 76, 118) : 56 });
      }
    }

    // Tile across cfg.bars (4, 8, or 16) with 8-Bar Summit Crown & A/B/C/D Variations
    const notes = [];
    const cc = [];
    const FOUR_BAR_TICKS = 4 * BAR;
    const numBlocks = Math.max(1, Math.ceil(cfg.bars / 4));

    for (let blk = 0; blk < numBlocks; blk++) {
      const offTick = blk * FOUR_BAR_TICKS;
      const isSecond4 = (blk % 2 === 1);

      for (const ev of fourBarEvents) {
        const absTick = offTick + ev.relTick;
        if (absTick >= cfg.bars * BAR) continue;
        const barIn4 = Math.floor(ev.relTick / BAR);

        // Variation D (Breakdown): strips the 1/16 riff in Bars 1-3 so ONLY the memorable sung hook floats in space, then drops the Bar 4 riff whip!
        if (cfg.variation === 'D' && ev.isRiff && !(barIn4 === 3 && (ev.relTick % BAR) >= 12 * S16)) continue;

        let deg = ev.deg;
        let octShift = 0;

        // In 8-bar loops, Bar 7-8 crowns the highest sung note by +1 step for a true 8-bar anthem arc
        if (isSecond4 && barIn4 >= 2 && ev.isSing && deg >= 4 && bar3Dev > 0.35) {
          deg = (deg === 4) ? 5 : ((deg === 5) ? 7 : deg);
        }
        if (cfg.variation === 'B') {
          // Variation B keeps the exact Sung Hook intact so you still recognize the song, permuting only the non-root riff stabs!
          if (ev.isRiff && deg > 0) {
            deg = (deg === th.rStabs[0]) ? th.rStabs[1] : ((deg === th.rStabs[1]) ? th.rStabs[2] : th.rStabs[0]);
          }
        }
        if (cfg.variation === 'C') {
          // Variation C (Climax): lifts the Sung Hook +1 octave (or +2 degrees if already high) while keeping the Root Riff anchored!
          if (ev.isSing) {
            if (deg <= 3) octShift = 1;
            else deg += 2;
          } else if (ev.isRiff && ev.isAccent && deg > 0 && (ev.relTick % (4 * S16) === 2 * S16)) {
            octShift = 1; // Signature offbeat octave laser stab!
          }
        }

        // Linear pitch realization clamped safely to [G#3..F#5] — zero destructive mid-phrase octave wrapping!
        const rawPitch = quantizeDegree(baseRoot, cfg.scale, deg, octShift);
        const pitch = clamp(rawPitch, R + 14, R + 36);

        notes.push({
          pitch,
          startTick: absTick,
          durationTicks: Math.min(ev.durTicks, cfg.bars * BAR - absTick),
          velocity: ev.vel,
          meta: {
            role: ev.isSing ? 'psy_hybrid_sing' : 'psy_piercing_riff',
            deg, oct: octShift,
            isSlide: ev.isSlide,
            isAccent: ev.isAccent,
            isSing: ev.isSing,
            isRiff: ev.isRiff
          }
        });
      }

      for (const c of fourBarCC) {
        const absT = offTick + c.relTick;
        if (absT < cfg.bars * BAR) {
          cc.push({ cc: c.cc, value: clamp(c.value + (cfg.variation === 'C' ? 12 : 0), 24, 127), tick: absT });
        }
      }
      cc.push({ cc: 71, value: clamp(Math.round(56 + acidEdge * 42), 32, 114), tick: offTick });
    }

    return {
      patternLabel: `${layout.label} • ${th.name} [${formTag}]`,
      notes,
      ccAutomation: cc
    };
  }

  // ==================== 3.14 SPECIALIST 14: GALACTIC ENIGMA VOYAGE (X-Dream / Pleiadians / Solar Fields / CBL) ====================
  /**
   * Deep-Space Mysterious & Enigmatic Sequence Composer (Zero-Random Motivic Discipline):
   *   Bridges the two classic pillars of Galactic Psy/Sci-Fi Trance via Macro `m1` (`voyageMode`):
   *   - `m1 < 0.38` (Oráculo / Señal en Órbita): Hypnotic 4-note crystalline alien telemetry cell orbiting in polymetric
   *     `3+3+2` / `6-step` or `5-step` grid cycles, answered by a long zero-gravity suspended hold + starry vacuum.
   *   - `0.38 <= m1 <= 0.70` (Híbrido Señal → Canto Cósmico): Bar 1 & Bar 3 transmit the unmistakable repeating 1/16–1/8
   *     telemetry beacon; Bar 2 & Bar 4 open into a soaring, gliding zero-gravity melodic phrase (`#4`, `5↔6`, `Maj7`).
   *   - `m1 > 0.70` (Viaje Melódico Gravedad Cero): Monumental, slow-motion cinematic sci-fi theme (`6`, `4`, and `8` step
   *     gliding holds with wide space silences) that stays 100% recognizable across decades.
   *   - `m5` (`suspendEnd`): Controls Zero-Gravity Suspension — instead of crashing obviously onto Tonic `0`, phrases
   *     hover enigmatically on the `5th` (`deg 4`), `#4` (`deg 3`), `Maj7/b7` (`deg 6`/`-1`), or `9th` (`deg 1`)!
   */
  function generateGalacticEnigmaVoyage(rng, cfg, refGrid) {
    const S16 = cfg.ppq / 4; // 120 ticks
    const BAR = 16 * S16;    // 1920 ticks
    const R = cfg.rootNote;
    const baseRoot = R + 24; // F#4 crystalline mid-high center

    const voyageMode = cfg.macros.m1; // 0.00..1.00 (0=Orbital Signal -> 0.5=Hybrid Beacon+Theme -> 1.0=Cinematic Voyage)
    const spaceVoid  = cfg.macros.m2; // 0.15..0.92 (Amount of zero-gravity silence / delay tail breathing room)
    const enigmaIntv = cfg.macros.m3; // 0.10..1.00 ( prominence of #4/tritone deg 3, upper 6th deg 5, and 7th deg 6/-1)
    const crystalExpr= cfg.macros.m4; // 0.10..0.98 (Theremin legato glides & slow glass/FM filter bloom CC74)
    const suspendEnd = clamp(cfg.macros.m5 !== undefined ? cfg.macros.m5 : 0.78, 0.00, 1.00);

    // 8 Enigmatic Galactic Pitch Constellations (deliberately avoiding happy/cliché 1-3-5 sing-along triads!):
    // In `dorian_sharp4`, `lydian_scifi`, `hungarian_minor`, `tritone_scifi`:
    //   deg 0 = Root, deg 1 = 9th/b2, deg 3 = Sci-Fi #4 (Lydian tritone!), deg 4 = Open 5th, deg 5 = 6th/b6, deg 6 = Maj7/b7, -1 = Low 7th!
    const constellations = enigmaIntv >= 0.45
      ? [
          {
            name: 'Órbita Lidia #4 (1 → 5 → #4 → 7)',
            beacon: [0, 4, 3, 4],           // Root -> 5th -> #4 -> 5th (pure Kubrick / X-Dream sci-fi!)
            voyageA: [0, 4, 3, 6, 4],       // Soars from 5th/#4 up to 7th, hovers on 5th
            voyageB: [4, 7, 6, 3, 4],       // Touches High Root (7) -> 7th -> #4 -> suspends on 5th!
            suspDeg: 3, altSusp: 4          // Suspends on #4 or 5th!
          },
          {
            name: 'Horizonte de Sucesos (5 ↔ b6/6 & Sensible)',
            beacon: [4, 5, 4, -1],          // 5th -> 6th -> 5th -> low Maj7/b7!
            voyageA: [0, 4, 5, 4, 3],       // Root -> 5th -> 6th -> 5th -> #4
            voyageB: [4, 5, 6, 4, 1],       // 5th -> 6th -> 7th -> 5th -> 9th suspension!
            suspDeg: 1, altSusp: 4          // Suspends on floating 9th (deg 1) or 5th!
          },
          {
            name: 'Señal Pleiadians (-1 → 1 → #4 → 5)',
            beacon: [-1, 0, 3, 4],          // Leading-tone 7th -> Root -> #4 -> 5th
            voyageA: [-1, 0, 4, 3, 4],      // Enters from below Root, leaps to 5th, sighs to #4
            voyageB: [3, 4, 7, 6, 4],       // Climbs #4 -> 5th -> High Octave -> 7th -> 5th
            suspDeg: 4, altSusp: 6          // Suspends on 5th or upper 7th!
          },
          {
            name: 'Nebulosa Blade Runner (1 → 7Maj → 5 → #4)',
            beacon: [0, -1, 4, 3],          // Root -> Low 7th -> 5th -> #4
            voyageA: [0, 6, 4, 5, 4],       // Wide mysterious 7th leap (`0 -> 6`) settling into `5 <-> 6`!
            voyageB: [6, 7, 4, 3, 1],       // High 7th -> Octave -> 5th -> #4 -> 9th
            suspDeg: 6, altSusp: 3
          },
          {
            name: 'Telemetría Zenon (1 → 9na → 5 → #4)',
            beacon: [0, 1, 4, 3],           // Root -> 2nd -> 5th -> #4 (quintal/quartal mystery)
            voyageA: [0, 1, 4, 3, 1],
            voyageB: [1, 4, 5, 3, 4],
            suspDeg: 3, altSusp: 1
          }
        ]
      : [
          {
            name: 'Cuartas en Gravedad Cero (1 → 4 → 5 → 9na)',
            beacon: [0, 3, 4, 1],           // Pure suspended quartal/quintal (`sus4` / `sus2` — zero 3rd!)
            voyageA: [0, 3, 4, 7, 4],
            voyageB: [4, 5, 4, 3, 1],
            suspDeg: 4, altSusp: 1
          },
          {
            name: 'Eco Estelar (5 → 1+8va → 7 → 5)',
            beacon: [4, 7, 6, 4],
            voyageA: [0, 4, 7, 6, 4],
            voyageB: [7, 6, 4, 3, 4],
            suspDeg: 4, altSusp: 6
          }
        ];

    const cst = rng.pick(constellations);
    // Deterministic final cadence note of the 4-bar cycle:
    // High `m5` (`suspendEnd`) leaves the 4th bar floating in zero-gravity (`suspDeg` or `altSusp`);
    // Low `m5` (< 0.25) gently docks back onto Tonic `0` at the end of Bar 4!
    const bar2EndDeg = cst.suspDeg;
    const bar4EndDeg = suspendEnd >= 0.62 ? cst.altSusp : (suspendEnd >= 0.25 ? 4 : 0);

    const fourBarRaw = [];
    let archLabel = '';

    if (voyageMode < 0.38) {
      // ==================== REGIME A: ORÁCULO / SEÑAL ALIENÍGENA EN ÓRBITA ====================
      // Deterministic polymetric cell (stride 3 = dotted-8th galaxy pulse, or asymmetric 3+2+3=8 / 3+3+3+3=12)
      // followed by a long suspended glow + deep space silence (`spaceVoid`)!
      const orbitStyles = [
        { name: 'Órbita 3/16 (Dotted Pulse)',   offsets: [0, 3, 6, 9, 12],       durs: [2, 2, 2, 2, 6] }, // 5-note dotted-8th constellation -> 6-step glow!
        { name: 'Señal 5/16 Asimétrica',        offsets: [0, 3, 5, 8, 11, 14],   durs: [2, 2, 2, 2, 2, 6] },
        { name: 'Pulso Satélite Offbeat (&)',   offsets: [2, 5, 8, 10, 14, 18],  durs: [2, 2, 2, 2, 3, 6] },
        { name: 'Código Binario Espacial',      offsets: [0, 2, 6, 8, 11, 14],   durs: [1, 3, 1, 2, 2, 7] }
      ];
      const orb = rng.pick(orbitStyles);
      archLabel = orb.name;

      // Active window shrinks as `spaceVoid` (`m2`) increases, leaving vast cosmic delay tails in Bar 2 & Bar 4!
      const maxNotes = spaceVoid >= 0.72 ? Math.max(4, orb.offsets.length - 1) : orb.offsets.length;

      for (let half = 0; half < 2; half++) {
        const baseStep = half * 32; // Half 0 = Bars 1-2, Half 1 = Bars 3-4 (100% rhythmic rhyme!)
        for (let i = 0; i < maxNotes; i++) {
          const isLast = (i === maxNotes - 1);
          const st = baseStep + orb.offsets[i];
          const dur = isLast ? clamp(Math.round(4 + spaceVoid * 6), 4, 10) : orb.durs[i];
          let deg = cst.beacon[i % cst.beacon.length];
          if (isLast) {
            deg = (half === 0) ? bar2EndDeg : bar4EndDeg;
          } else if (half === 1 && i === 1) {
            // Subtle deterministic answer inflection on note 2 of Bar 3 so Bars 3-4 feel like an intelligent reply!
            deg = cst.voyageB[1];
          }
          fourBarRaw.push({
            step: st, dur, deg,
            vel: isLast ? 116 : (i === 0 ? 112 : 92),
            slide: (isLast && crystalExpr >= 0.38),
            acc: (i === 0 || isLast),
            isLongGlow: isLast,
            isBeacon: !isLast
          });
        }
      }

    } else if (voyageMode <= 0.70) {
      // ==================== REGIME B: HÍBRIDO TELEMETRÍA → CANTO GRAVEDAD CERO ====================
      // Bar 1 (and Bar 3): Crystalline 4-note Telemetry Beacon (`steps 0..8`) + starry silence pocket!
      // Bar 2 (and Bar 4): Soaring 3-note Zero-Gravity Gliding Phrase (`steps 14/16..28`) hovering in deep space!
      const hybridTemplates = [
        {
          name: 'Telemetría → Vuelo Lento',
          beaconSlots: [[0, 2], [2, 1], [3, 2], [6, 3]],        // Crisp 4-note sci-fi signal in Bar 1 Beats 1-2 (leaves Beats 3-4 open!)
          songSlots:   [[16, 4], [20, 4], [24, 6]]              // Bar 2: 3 slow, majestic gliding notes + 2-step breath
        },
        {
          name: 'Señal Offbeat → Eco Galáctico',
          beaconSlots: [[2, 2], [4, 2], [7, 2], [10, 3]],       // Offbeat `&` launch signal across Bar 1
          songSlots:   [[16, 6], [22, 2], [24, 6]]              // Bar 2: 6-step soaring call + 2-step inflection + 6-step suspension!
        },
        {
          name: 'Oráculo 3+3+2 → Suspensión',
          beaconSlots: [[0, 3], [3, 3], [6, 2], [8, 2]],        // Polymetric 3+3+2+2 signal -> 6 steps of pure space silence (10..15)!
          songSlots:   [[16, 4], [20, 2], [22, 8]]              // Bar 2: Quarter -> 8th -> 8-step (Half-bar!) zero-gravity hang!
        }
      ];
      const hTpl = rng.pick(hybridTemplates);
      archLabel = hTpl.name;

      for (let half = 0; half < 2; half++) {
        const baseStep = half * 32;
        // 1. Emit identical recognizable Beacon in Bar 1 and Bar 3!
        hTpl.beaconSlots.forEach((sl, idx) => {
          if (spaceVoid >= 0.78 && idx === 3) return; // Extra vacuum when spaceVoid is very high
          fourBarRaw.push({
            step: baseStep + sl[0], dur: sl[1],
            deg: cst.beacon[idx % cst.beacon.length],
            vel: (idx === 0 || idx === 3) ? 108 : 88,
            slide: (idx === 2 && crystalExpr >= 0.50),
            acc: (idx === 0),
            isLongGlow: false,
            isBeacon: true
          });
        });

        // 2. Emit Answering Zero-Gravity Melodic Phrase in Bar 2 (voyageA) & Bar 4 (voyageB)!
        const vSrc = (half === 0) ? cst.voyageA : cst.voyageB;
        const songDegs = [vSrc[1], vSrc[2], (half === 0 ? bar2EndDeg : bar4EndDeg)];
        hTpl.songSlots.forEach((sl, idx) => {
          const isLast = (idx === hTpl.songSlots.length - 1);
          const adjDur = isLast ? clamp(sl[1] - Math.round(spaceVoid * 2), 4, 8) : sl[1];
          fourBarRaw.push({
            step: baseStep + sl[0], dur: adjDur,
            deg: songDegs[idx],
            vel: isLast ? 118 : 112,
            slide: (!isLast && crystalExpr >= 0.30),
            acc: (idx === 0 || isLast),
            isLongGlow: true,
            isBeacon: false
          });
        });
      }

    } else {
      // ==================== REGIME C: VIAJE MELÓDICO CÓSMICO CINÉTICO (Puro Gravedad Cero) ====================
      // Slow, unforgettable 4-Bar Sci-Fi Cinema Theme (Solar Fields / CBL / Blade Runner / Astral Deep Breakdown):
      // Long sustained notes (`4`, `6`, `8` steps) connected with silky theremin glides and framed by deep starry silence!
      const cinemaMolds = [
        {
          name: 'Planeo Gravedad Cero (6+2+6)',
          slots: [[0, 6], [6, 2], [8, 6], [18, 6], [24, 6]]     // Enters Beat 1, breathes steps 14-17 (4 steps vacuum!), enters Bar 2 Offbeat!
        },
        {
          name: 'Monolito Espacial (8+4 → 4+8)',
          slots: [[0, 8], [8, 4], [16, 4], [20, 8]]             // Monumental half-bar holds with 4-step vacuum pockets at 12..15 & 28..31!
        },
        {
          name: 'Deriva Interestelar (Offbeat 6+4+6)',
          slots: [[2, 6], [8, 4], [16, 4], [20, 2], [22, 6]]    // Floats in on Beat 1 `&` (step 2), weightless suspension!
        }
      ];
      const cMold = rng.pick(cinemaMolds);
      archLabel = cMold.name;

      for (let half = 0; half < 2; half++) {
        const baseStep = half * 32;
        const vSrc = (half === 0) ? cst.voyageA : cst.voyageB;
        const L = cMold.slots.length;

        cMold.slots.forEach((sl, idx) => {
          if (spaceVoid >= 0.82 && idx === 1 && L >= 5) return; // Carve extra cosmic silence at maximum void
          const isLast = (idx === L - 1);
          const deg = isLast ? (half === 0 ? bar2EndDeg : bar4EndDeg) : vSrc[idx % vSrc.length];
          const adjDur = isLast ? clamp(sl[1] - Math.round(spaceVoid * 2), 4, 8) : sl[1];
          const nxt = cMold.slots[idx + 1];
          const contiguous = Boolean(nxt && (sl[0] + sl[1] === nxt[0]));

          fourBarRaw.push({
            step: baseStep + sl[0], dur: adjDur, deg,
            vel: isLast ? 116 : (idx === 0 ? 114 : 104),
            slide: (contiguous && crystalExpr >= 0.28),
            acc: (idx === 0 || isLast),
            isLongGlow: (adjDur >= 3),
            isBeacon: false
          });
        });
      }
    }

    // Optional Context-Aware Interlock: if user pinned a Reference Lead/Riff, gently duck non-accented beacon hits that collide directly with ref attacks
    const filteredFourBar = fourBarRaw.filter(ev => {
      if (!refGrid || !refGrid.hasRef) return true;
      if (ev.isLongGlow || ev.acc) return true;
      const gs = ev.step % (cfg.bars * 16);
      return !refGrid.attackPitch[gs];
    });

    const fourBarEvents = [];
    const fourBarCC = [];

    for (const ev of filteredFourBar) {
      const startTick = Math.round(ev.step * S16);
      const rawDur    = Math.round(ev.dur * S16);
      const gateMul   = ev.isLongGlow ? 0.95 : 0.74; // Crystalline plucks vs floating legato pads/leads
      const durTicks  = ev.slide ? (rawDur + 22) : Math.max(28, Math.round(rawDur * gateMul));

      fourBarEvents.push({
        relTick: startTick, durTicks,
        deg: ev.deg, vel: ev.vel,
        isSlide: !!ev.slide, isAccent: !!ev.acc,
        isLongGlow: !!ev.isLongGlow, isBeacon: !!ev.isBeacon
      });

      if (ev.isLongGlow && ev.dur >= 3) {
        // Slow, mysterious filter opening & closing (cosmic breath!)
        const cStart = 48;
        const cPeak  = clamp(Math.round(78 + crystalExpr * 42), 70, 122);
        fourBarCC.push({ relTick: startTick, cc: 74, value: cStart });
        fourBarCC.push({ relTick: startTick + Math.round(rawDur * 0.58), cc: 74, value: cPeak });
        fourBarCC.push({ relTick: startTick + Math.max(12, rawDur - 14), cc: 74, value: 58 });
      } else {
        fourBarCC.push({ relTick: startTick, cc: 74, value: ev.acc ? clamp(Math.round(74 + crystalExpr * 28), 64, 112) : 56 });
      }
    }

    // Tile across cfg.bars (4, 8, or 16) with 8-Bar Outer-Orbit Expansion & Variations A/B/C/D
    const notes = [];
    const cc = [];
    const FOUR_BAR_TICKS = 4 * BAR;
    const numBlocks = Math.max(1, Math.ceil(cfg.bars / 4));

    for (let blk = 0; blk < numBlocks; blk++) {
      const offTick = blk * FOUR_BAR_TICKS;
      const isSecond4 = (blk % 2 === 1);

      for (const ev of fourBarEvents) {
        const absTick = offTick + ev.relTick;
        if (absTick >= cfg.bars * BAR) continue;
        const barIn4 = Math.floor(ev.relTick / BAR);

        // Variation D (Deep Void): leaves ONLY the floating long zero-gravity notes suspended in space!
        if (cfg.variation === 'D' && ev.isBeacon && (ev.relTick % BAR) >= 4 * S16) continue;

        let deg = ev.deg;
        let octShift = 0;

        // In 8-bar voyages, Bar 7-8 lifts the suspended peak into the upper crystalline octave (+7 scale degrees)
        if (isSecond4 && barIn4 === 2 && ev.isLongGlow && deg === cst.voyageB[1]) {
          deg += 2;
        }
        if (cfg.variation === 'B') {
          // Variation B (Orbital Inversion): mirrors the `#4 <-> 5` or `5 <-> 6` interval while preserving rhythmic identity!
          if (deg === 3) deg = 4;
          else if (deg === 4 && !ev.acc) deg = 5;
        }
        if (cfg.variation === 'C') {
          // Variation C (Supernova / High Orbit): lifts crystalline telemetry & climax holds +1 octave!
          if (ev.isLongGlow || ev.isAccent) octShift = 1;
        }

        // Linear pitch realization clamped to [A3..G5] — zero mid-line octave-folding breaks!
        const rawPitch = quantizeDegree(baseRoot, cfg.scale, deg, octShift);
        const pitch = clamp(rawPitch, R + 15, R + 37);

        notes.push({
          pitch,
          startTick: absTick,
          durationTicks: Math.min(ev.durTicks, cfg.bars * BAR - absTick),
          velocity: ev.vel,
          meta: {
            role: ev.isLongGlow ? 'galactic_zero_g_sing' : 'galactic_orbital_beacon',
            deg, oct: octShift,
            isSlide: ev.isSlide,
            isAccent: ev.isAccent,
            isSing: ev.isLongGlow,
            isBeacon: ev.isBeacon
          }
        });
      }

      for (const c of fourBarCC) {
        const absT = offTick + c.relTick;
        if (absT < cfg.bars * BAR) {
          cc.push({ cc: c.cc, value: clamp(c.value + (cfg.variation === 'C' ? 14 : 0), 20, 126), tick: absT });
        }
      }
      cc.push({ cc: 71, value: clamp(Math.round(50 + crystalExpr * 38), 30, 106), tick: offTick });
    }

    const endTag = suspendEnd >= 0.62 ? 'Cadencia Suspendida 0-G' : (suspendEnd >= 0.25 ? 'Flotando en 5ta' : 'Aterrizaje Tónica');
    return {
      patternLabel: `${archLabel} • ${cst.name} [${endTag}]`,
      notes,
      ccAutomation: cc
    };
  }

  // ==================== 4. UNIFIED SINGLE-TRACK ENTRY POINT & PI 4 PLUGIN API ====================
  function generateSequence(userConfig = {}) {
    // Backward-compat fallback if an old slot saved `shamanic_triplet_lead`
    const reqMode = userConfig.mode === 'shamanic_triplet_lead' ? 'psy_call_response_duet' : userConfig.mode;
    const modeId = (reqMode && MODES[reqMode]) ? reqMode : 'narrative_talking_lead';
    const modeObj = MODES[modeId];

    const cfg = Object.assign({
      mode: modeId,
      masterSeed: 'POSFORD-FLOW-01',
      linkParamsToSeed: true,
      paramLocks: { rootNote: true, bpm: true },
      bpm: modeObj.defaultBpm,
      ppq: 480,
      bars: 8,
      clockRate: 1.0,
      variation: 'A',
      rootNote: 42, // F#2
      scale: modeObj.defaultScale,
      referenceNotes: null
    }, userConfig, { mode: modeId });

    cfg.macros = Object.assign(getDefaultMacros(modeId), userConfig.macros || {});

    if (cfg.linkParamsToSeed) {
      const derived = deriveParamsFromSeed(cfg.masterSeed, modeId, cfg);
      cfg.scale = derived.scale;
      cfg.rootNote = derived.rootNote;
      cfg.bpm = derived.bpm;
      cfg.macros = derived.macros;
    }

    const S16 = cfg.ppq / 4;
    const totalSteps16 = cfg.bars * 16;
    const refGrid = buildReferenceGrid(cfg.referenceNotes, totalSteps16, S16, cfg.rootNote);
    const rng = createRng(`${cfg.masterSeed}::${modeId}::v39`);

    let result;
    switch (modeId) {
      case 'narrative_talking_lead':  result = generateNarrativeTalkingLead(rng, cfg); break;
      case 'newschool_goa_spiral':    result = generateNewSchoolGoaSpiral(rng, cfg); break;
      case 'classic_goa_lead':        result = generateClassicGoaLead(rng, cfg); break;
      case 'authentic_tb303':         result = generateAuthenticTB303(rng, cfg); break;
      case 'scifi_fullon_riff':       result = generateSciFiFullOnRiff(rng, cfg); break;
      case 'rolling_groovy_bass':     result = generateRollingGroovyBass(rng, cfg); break;
      case 'fm_squelch_grid':         result = generateFmSquelchGrid(rng, cfg, refGrid); break;
      case 'context_counterpoint':    result = generateContextCounterpoint(rng, cfg, refGrid); break;
      case 'trance_gate_pad_stabs':   result = generateTranceGatePadStabs(rng, cfg); break;
      case 'psy_call_response_duet':  result = generatePsyCallResponseDuet(rng, cfg); break;
      case 'hypnotic_drone_ostinato': result = generateHypnoticDroneOstinato(rng, cfg); break;
      case 'riser_transition_fill':   result = generateRiserTransitionFill(rng, cfg); break;
      case 'hommega_piercing_lead':   result = generateHommegaPiercingLead(rng, cfg); break;
      case 'galactic_enigma_voyage':  result = generateGalacticEnigmaVoyage(rng, cfg, refGrid); break;
      default:                        result = generateNarrativeTalkingLead(rng, cfg);
    }

    const totalTicks = cfg.bars * 4 * cfg.ppq;
    let finalNotes = result.notes;

    if (cfg.clockRate && cfg.clockRate !== 1.0) {
      const scaleMul = 1.0 / cfg.clockRate;
      finalNotes = finalNotes
        .map(n => Object.assign({}, n, {
          startTick: Math.round(n.startTick * scaleMul),
          durationTicks: Math.round(n.durationTicks * scaleMul)
        }))
        .filter(n => n.startTick < totalTicks);
    }

    finalNotes.sort((a, b) => (a.startTick - b.startTick) || (a.pitch - b.pitch));

    if (!modeObj.polyphonic) {
      for (let i = 0; i < finalNotes.length - 1; i++) {
        const cur = finalNotes[i];
        const nxt = finalNotes[i + 1];
        const gap = nxt.startTick - cur.startTick;
        if (gap <= 0) {
          finalNotes.splice(i + 1, 1);
          i--;
          continue;
        }
        const isSlide = !!(cur.meta && cur.meta.isSlide);
        if (!isSlide && cur.durationTicks >= gap) {
          cur.durationTicks = Math.max(18, gap - 6);
        } else if (isSlide && cur.durationTicks < gap + 12) {
          cur.durationTicks = gap + 20;
        }
      }
    }

    const track = {
      id: modeObj.id,
      name: modeObj.shortName,
      synthVoice: modeObj.synthVoice,
      polyphonic: !!modeObj.polyphonic,
      effectiveSeed: `${cfg.masterSeed}::${modeId}`,
      notes: finalNotes,
      ccAutomation: result.ccAutomation
    };

    return {
      pluginMeta: PLUGIN_META,
      configSnapshot: cfg,
      modeProfile: modeObj,
      patternLabel: result.patternLabel,
      totalBars: cfg.bars,
      totalSteps: totalSteps16,
      totalTicks,
      track,
      voices: [track]
    };
  }

  function generateClip(opts = {}) {
    const seq = generateSequence({
      mode: opts.mode || 'narrative_talking_lead',
      masterSeed: opts.seed || opts.masterSeed || 'GOA-PI4-01',
      linkParamsToSeed: opts.linkParamsToSeed !== undefined ? opts.linkParamsToSeed : false,
      rootNote: opts.rootNote || 42,
      scale: opts.scale || (MODES[opts.mode] && MODES[opts.mode].defaultScale) || 'phrygian_dominant',
      bpm: opts.bpm || 144,
      bars: opts.bars || 8,
      variation: opts.variation || 'A',
      clockRate: opts.clockRate || 1.0,
      macros: opts.params || opts.macros || {},
      referenceNotes: opts.referenceNotes || null
    });
    return {
      totalTicks: seq.totalTicks,
      patternLabel: seq.patternLabel,
      polyphonic: seq.track.polyphonic,
      notes: seq.track.notes.map(n => ({
        pitch: n.pitch,
        startTick: n.startTick,
        durationTicks: n.durationTicks,
        velocity: n.velocity,
        slide: !!(n.meta && n.meta.isSlide),
        accent: !!(n.meta && n.meta.isAccent)
      })),
      ccAutomation: seq.track.ccAutomation
    };
  }

  // ==================== 5. 32-BAR EVOLUTION & SMF (.MID) EXPORTER ====================
  function generateFullTrackArrangement(baseConfig) {
    const resolved = generateSequence(baseConfig).configSnapshot;
    resolved.linkParamsToSeed = false;
    const sections = [
      { bars: 8, variation: 'A' },
      { bars: 8, variation: 'B' },
      { bars: 4, variation: 'D' },
      { bars: 12, variation: 'C' }
    ];
    let tickOffset = 0;
    const allNotes = [];
    const allCC = [];
    let metaTrack = null;

    for (const sec of sections) {
      const sc = JSON.parse(JSON.stringify(resolved));
      sc.bars = sec.bars;
      sc.variation = sec.variation;
      const seq = generateSequence(sc);
      if (!metaTrack) metaTrack = seq.track;
      for (const n of seq.track.notes) allNotes.push(Object.assign({}, n, { startTick: n.startTick + tickOffset }));
      for (const c of seq.track.ccAutomation) allCC.push(Object.assign({}, c, { tick: c.tick + tickOffset }));
      tickOffset += seq.totalTicks;
    }

    const mergedTrack = Object.assign({}, metaTrack, { notes: allNotes, ccAutomation: allCC });
    return {
      pluginMeta: PLUGIN_META,
      configSnapshot: Object.assign({}, resolved, { bars: 32 }),
      totalTicks: tickOffset,
      track: mergedTrack,
      voices: [mergedTrack]
    };
  }

  function writeVarLen(value) { const b = [value & 0x7F]; while ((value >>= 7) > 0) b.unshift((value & 0x7F) | 0x80); return b; }
  function strBytes(str) { const o = []; for (let i = 0; i < str.length; i++) o.push(str.charCodeAt(i) & 0x7F); return o; }
  function u32Bytes(v) { return [(v >>> 24) & 0xFF, (v >>> 16) & 0xFF, (v >>> 8) & 0xFF, v & 0xFF]; }
  function u16Bytes(v) { return [(v >>> 8) & 0xFF, v & 0xFF]; }

  function exportToSMFBytes(sequence, midiChannel = 1, includeReferenceTrack = null) {
    const ppq = sequence.configSnapshot.ppq || 480;
    const bpm = sequence.configSnapshot.bpm || 144;
    const tracksToWrite = [
      { trk: sequence.track || sequence.voices[0], ch: clamp((typeof midiChannel === 'number' ? midiChannel : 1) - 1, 0, 15) }
    ];
    if (includeReferenceTrack && includeReferenceTrack.notes && includeReferenceTrack.notes.length > 0) {
      const refCh = (tracksToWrite[0].ch + 1) % 16;
      tracksToWrite.push({ trk: includeReferenceTrack, ch: refCh });
    }

    const chunks = [];
    chunks.push(...strBytes('MThd'), ...u32Bytes(6), ...u16Bytes(1), ...u16Bytes(tracksToWrite.length + 1), ...u16Bytes(ppq));

    const tempoTrack = [];
    const titleB = strBytes(`PsyGoa v3.9 [${sequence.configSnapshot.mode}] Seed: ${sequence.configSnapshot.masterSeed}`);
    tempoTrack.push(0x00, 0xFF, 0x03, ...writeVarLen(titleB.length), ...titleB);
    const mpqn = Math.round(60000000 / bpm);
    tempoTrack.push(0x00, 0xFF, 0x51, 0x03, (mpqn >>> 16) & 0xFF, (mpqn >>> 8) & 0xFF, mpqn & 0xFF, 0x00, 0xFF, 0x58, 0x04, 0x04, 0x02, 0x18, 0x08, 0x00, 0xFF, 0x2F, 0x00);
    chunks.push(...strBytes('MTrk'), ...u32Bytes(tempoTrack.length), ...tempoTrack);

    for (const item of tracksToWrite) {
      const events = [];
      const ch = item.ch;
      for (const cc of (item.trk.ccAutomation || [])) {
        events.push({ tick: cc.tick, order: 2, bytes: [0xB0 | ch, cc.cc & 0x7F, cc.value & 0x7F] });
      }
      for (const n of item.trk.notes) {
        events.push({ tick: n.startTick + n.durationTicks, order: 1, bytes: [0x80 | ch, n.pitch & 0x7F, 0x00] });
        events.push({ tick: n.startTick, order: 3, bytes: [0x90 | ch, n.pitch & 0x7F, n.velocity & 0x7F] });
      }
      events.sort((a, b) => (a.tick - b.tick) || (a.order - b.order));

      const trkBytes = [];
      const nameB = strBytes(item.trk.name || 'PsyGoa Track');
      trkBytes.push(0x00, 0xFF, 0x03, ...writeVarLen(nameB.length), ...nameB);
      let lastTick = 0;
      for (const ev of events) {
        trkBytes.push(...writeVarLen(Math.max(0, ev.tick - lastTick)), ...ev.bytes);
        lastTick = ev.tick;
      }
      trkBytes.push(0x00, 0xFF, 0x2F, 0x00);
      chunks.push(...strBytes('MTrk'), ...u32Bytes(trkBytes.length), ...trkBytes);
    }

    return new Uint8Array(chunks);
  }

  const PLUGIN_MANIFEST = {
    id: PLUGIN_META.id,
    name: PLUGIN_META.name,
    version: PLUGIN_META.version,
    ppq: PLUGIN_META.ppq,
    supportsReferenceContext: true,
    scales: Object.keys(SCALES).map(k => ({ id: k, label: SCALES[k].name, intervals: SCALES[k].intervals })),
    modes: Object.keys(MODES).map(k => {
      const m = MODES[k];
      return {
        id: m.id,
        category: m.category,
        label: m.shortName,
        description: m.subDesc,
        polyphonic: !!m.polyphonic,
        defaultBpm: m.defaultBpm,
        defaultScale: m.defaultScale,
        parameters: m.macroSchema.map(s => ({ id: s.key, label: s.label, min: s.min, max: s.max, step: 0.01, default: s.def }))
      };
    })
  };

  const PsyGoaEngine = {
    pluginMeta: PLUGIN_META,
    pluginManifest: PLUGIN_MANIFEST,
    SCALES, MODES, NARRATIVE_RESPONSES,
    createRng, quantizeDegree, foldToRegister, getDefaultMacros, deriveParamsFromSeed,
    generateSequence, generateClip, generateFullTrackArrangement, exportToSMFBytes
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = PsyGoaEngine;
  global.PsyGoaEngine = PsyGoaEngine;

})(typeof window !== 'undefined' ? window : globalThis);
