"""Una secuencia del motor: su patrón, su molde y cómo evoluciona.

Separada de motor.py; el motor la toca paso a paso en Motor._tocar_paso.
"""

import json
import math
import random

from . import acidotd3, biblioteca, flautas, fraseo, generador, goapsy
from .psygoa import opciones as psygoa_opciones
from .azar import azar as azar_fijo
from .dejavu import de_config as dejavu_de

TICKS_POR_PASO = 6  # 24 pulsos por negra -> 6 por semicorchea
PASOS_POR_COMPAS = 16


def limpiar_molde(molde):
    """El molde es un filtro de notas de 16 pasos: x = pasa, ? = a veces, - = bloquea.
    Vacío = todo bloqueado (al prender el filtro no suena nada hasta abrir pasos).
    Un . de los moldes de antes (libre) pasa."""
    molde = "".join(c if c in "x?-" else "x" for c in str(molde or ""))[:16]
    return molde.ljust(16, "-")


def celda_molde(molde, prob, seed, paso, filtro=True):
    """Si el filtro deja pasar la nota de este paso: "x" pasa, "-" no. Las «a veces»
    se deciden en cada compás. Con el filtro apagado pasa todo."""
    if not filtro:
        return "x"
    celda = molde[paso % 16]
    if celda == "?":
        celda = "x" if azar_fijo(f"{seed}:molde:{paso}") < prob else "-"
    return celda


PIANO = ("piano_forma", "piano_ritmo", "piano_notas", "piano_golpes", "piano_separacion", "piano_desplazar",
         "piano_ajuste", "piano_suena", "piano_inicio", "piano_melancolia", "piano_psy", "piano_rango")
LEAD = ("lead_tipo", "lead_tension", "lead_resolucion", "lead_remate", "lead_adornos", "lead_tonica",
        "lead90_celula", "lead90_ciclo", "lead90_pedal", "lead90_saltos", "lead90_silencio", "lead90_slides",
        "lead90_fusas", "lead90_largo", "lead90_fase", "lead90_filtro", "lead90_ritmo", "lead90_respiros", "lead90_tonica",
        "leadpsy_ritmo", "leadpsy_rol", "leadpsy_ancla", "leadpsy_raiz", "leadpsy_silencio", "leadpsy_disparos",
        "leadpsy_rafagas", "leadpsy_tipo_rafaga", "leadpsy_caidas", "leadpsy_largo", "leadpsy_fase", "leadpsy_filtro",
        "leadpsy_respiros", "leadpsy_cortas", "leadpsy_largas", "leadpsy_variacion")


class Secuencia:
    def __init__(self, cfg):
        if cfg.get("estilo") == "roll" and cfg.get("roll_seed") and cfg.get("roll_gen") != cfg.get("seed"):
            # La seed escribe el patrón y cambió (p. ej. una escena guardada sin normalizar):
            # se escribe aquí mismo, igual que al guardar (goa/roll_seed.py).
            from . import roll_seed
            cfg = dict(cfg)
            roll_seed.al_dia(cfg)
        self.nombre = cfg.get("nombre", "?")
        self.activa = cfg.get("activa", True)
        self.salida = cfg["salida"]
        self.canal = int(cfg.get("canal", 1)) - 1
        self.estilo = cfg.get("estilo", "rolling")
        self.posicion = cfg.get("posicion", "offbeat")
        if cfg.get("estilo") in ("roll", "biblioteca", "psygoa", "goapsy", "acidotd3", "flauta"):
            self.posicion = "todos"   # el piano roll y los loops de la biblioteca ya dicen en qué paso va cada nota
        # Biblioteca: qué loop de tus MIDIs toca y cómo (goa/biblioteca.py).
        self.bib = biblioteca.opciones(cfg)
        self.psygoa = psygoa_opciones(cfg) if self.estilo == "psygoa" else None   # modo, compases, variación y macros del PsyGoaEngine
        self.psygoa_clip = None   # lo que dio el original (etiqueta, escala, macros), lo pone reiniciar
        self.goapsy = goapsy.opciones(cfg) if self.estilo == "goapsy" else None   # Goa to Psytrance: tipo, molde, cambio, filtro
        self.acidotd3 = acidotd3.opciones(cfg) if self.estilo == "acidotd3" else None   # Ácido TD-3: madre, slides, acentos, locura
        self.goapsy_molde = None  # el molde que suena (lo pone reiniciar)
        self.bib_clip = None      # el clip que suena (lo pone reiniciar)
        self.escala_clip = None   # los intervalos del modo del clip, para «notas exactas»
        self.bib_exactas = self.estilo == "biblioteca" and self.bib["notas"] == "exactas"
        self.flauta = flautas.opciones(cfg) if self.estilo == "flauta" else None         # Flautas: manera, escala, adornos y deslices
        self.tal_cual = self.estilo in ("psygoa", "goapsy", "acidotd3", "flauta") or (self.estilo == "biblioteca" and self.bib["tal_cual"])   # psygoa: el original no se muta
        self.relacion = generador.RELACIONES[cfg.get("relacion", "unisono")]
        self.octava = int(cfg.get("octava", 0)) + int(cfg.get("octava_mano", 0))   # la de la seed + la tuya
        self.techo = int(cfg.get("techo", 127))   # nota más alta (127 = sin techo)
        self.doble = cfg.get("doble", "")          # voz doble paralela: tercera, cuarta, quinta, sexta, octava
        # Deslices (opcional, 0 = apagado): notas de gracia, ligados y notas que respiran
        # en vez de la raíz martillada. No cambia la escala.
        self.deslices = float(cfg.get("deslices", 0.0))
        # Raga (opcional): su escala desde la tónica y sus ornamentos (kan, meend con
        # pitch bend, gamak, andolan) en la cantidad de «ornamentos». Ver goa/raga.py.
        self.raga = cfg.get("raga", "")
        self.raga_escala = bool(cfg.get("raga_escala", True))
        self.ornamentos = float(cfg.get("ornamentos", 0.5))
        self.bend_rango = int(cfg.get("bend_rango", 2))   # semitonos del pitch bend del sinte (0 = sin bend)
        self.bends = []          # (tick, valor) de pitch bend programados
        self.bend_movido = False
        # Con otras voces (opcionales; miran a la primera secuencia activa de la lista):
        # corrimiento = el patrón entra N pasos tarde; complementar = calla donde la otra
        # ataca (50 % sus acentos, 100 % hocket); separar = evita segundas, séptimas y tritonos.
        self.corrimiento = int(cfg.get("corrimiento", 0))
        self.complementar = float(cfg.get("complementar", 0.0))
        self.complementa = str(cfg.get("complementa", "") or "")   # nombre de la referencia (vacío: la primera activa)
        self.separar = bool(cfg.get("separar", False))
        self.toco = None         # (paso, nota, fuerte, retraso) de lo que atacó en el paso actual
        self.toco_previo = None  # lo mismo, del paso anterior
        self.largo = int(cfg.get("largo", 16))
        self.gate = float(cfg.get("gate", 0.55))
        self.pedal = float(cfg.get("pedal", 0.5))
        # Goa clásico: su patrón dura la frase (2 o 4 compases), no `largo`.
        self.clasico = {"figura": cfg.get("figura", "auto"), "frase": int(cfg.get("frase", 2)),
                        "remate": float(cfg.get("remate", 0.5)), "ciclo": int(cfg.get("ciclo", 0)),
                        "registro": int(cfg.get("registro", 2)), "huecos": float(cfg.get("huecos", 0.0)),
                        # Figura «piano» (psytrance): ver generador.piano_psy.
                        "piano": {k[6:]: cfg[k] for k in PIANO if k in cfg},
                        # Figura «melodía» (psytrance): el lead (goa/lead.py); el remate usa «remate» como fuerza.
                        "lead": {(k[5:] if k.startswith("lead_") else "90_" + k[7:] if k.startswith("lead90_") else "psy_" + k[8:]): cfg[k]
                                 for k in LEAD if k in cfg},
                        # Con raga y ornamentos desde 30 %, la respuesta cierra con su frase típica.
                        "raga": cfg.get("raga", "") if self.raga_escala and float(cfg.get("ornamentos", 0.5)) >= 0.3 else ""}
        # Respuestas distintas: cada vuelta de la frase toca otra respuesta (B, C) y
        # vuelve a la primera después de 1 + round(variar * 3) vueltas. El A no cambia.
        self.variar = float(cfg.get("variar", 0.0))
        self.seed = str(cfg.get("seed", "goa"))
        self.roll = cfg.get("roll", "") or ""   # piano roll: sus notas (JSON)
        self.roll_variantes, self.roll_cada, self.roll_vuelta = [], 0, 0
        self.roll_pulso = 1   # semicorcheas por paso del editor (2 a media velocidad)
        self.mutacion = float(cfg.get("mutacion", 0.0))
        self.mutar_cada = max(1, int(cfg.get("mutar_cada", 8)))
        # Respuesta en el compás par (de los packs: la variación cae en el 2.º compás de cada
        # par y sobre todo en el tiempo 4): esa proporción de notas del último tiempo cambia.
        self.respuesta_par = max(0.0, min(1.0, float(cfg.get("respuesta_par", 0.0))))
        self.turno = str(cfg.get("turno", "") or "")   # "" | "impares" | "pares": pregunta y respuesta por compás
        self.mutacion_ritmo = float(cfg.get("mutacion_ritmo", 0.0))
        # Variación del motivo al final de la frase (opcional): proporción de frases cuyo último
        # compás lleva un operador (corrido, abierto u octavas) y largo de la frase.
        self.gestos = max(0.0, min(1.0, float(cfg.get("gestos", 0.0))))
        self.operadores = max(0.0, min(1.0, float(cfg.get("operadores", 0.0))))
        self.operador_frase = max(1, int(cfg.get("operador_frase", 4)))
        # Eco MIDI (3/16, 1/8…): repeticiones más suaves, en los huecos del patrón.
        self.eco = {"3/16": 18, "1/8": 12, "1/4": 24, "3/8": 36}.get(cfg.get("eco", "no"), 0)
        self.eco_repeticiones = max(1, min(4, int(cfg.get("eco_repeticiones", 2))))
        self.eco_caida = max(0.1, min(0.9, float(cfg.get("eco_caida", 0.4))))
        self.eco_huecos = bool(cfg.get("eco_huecos", True))
        # Tresillo: 3 notas por tiempo, de tresillos (1) a semicorcheas (0); en la subida, morph solo.
        self.tresillo = max(0.0, min(1.0, float(cfg.get("tresillo", 0.0))))
        self.tresillo_subida = bool(cfg.get("tresillo_subida", False))
        # Carácter de la melodía (rolling, galope, psy chill, euclidiano): "" = el de siempre.
        self.caracter = cfg.get("caracter", "") or ""
        # Inercia melódica (Narmour, opcional): después de un salto vuelve en contra; después de
        # un paso sigue para el mismo lado.
        self.inercia = max(0.0, min(1.0, float(cfg.get("inercia", 0.0))))
        self.arpegio = str(cfg.get("arpegio") or "tres")              # el ciclo del Arpegio: de tres notas, o variado
        self.acido_estricto = bool(cfg.get("acido_estricto", False))   # Ácido 303 con las reglas del género
        self.marbles = generador.marbles_opciones(cfg)   # estilo Marbles: dispersión, sesgo, pasos, notas
        # Canon (opcional): en vez de su propio patrón, lee el de otra secuencia (índice
        # `canon_de`) con retraso, velocidad, dirección, transporte en grados e inversión.
        self.canon = bool(cfg.get("canon", False))
        self.canon_de = int(cfg.get("canon_de", 0))
        self.canon_retraso = max(0, int(cfg.get("canon_retraso", 4)))
        self.canon_velocidad = cfg.get("canon_velocidad", "igual")
        self.canon_atras = cfg.get("canon_direccion", "adelante") == "atras"
        self.canon_transporte = int(cfg.get("canon_transporte", 0))
        self.canon_inversion = bool(cfg.get("canon_inversion", False))
        # Polimetría (opcional): el ritmo y la melodía del patrón con largos propios.
        self.poli = bool(cfg.get("poli", False))
        self.poli_ritmo = max(1, int(cfg.get("poli_ritmo", 16)))
        self.poli_notas = max(1, int(cfg.get("poli_notas", 5)))
        self.poli_avance = cfg.get("poli_avance", "nota")
        self.bloqueada = bool(cfg.get("bloqueada", False))
        self.director = bool(cfg.get("director", True))   # False: el director no la toca (como congelada)
        # Déjà vu (opcional, ver goa/dejavu.py): en cada vuelta del patrón, repetir lo que ya
        # sonó o tocar una variante nueva; `dejavu_que` traba el ritmo o las notas.
        self.dejavu = dejavu_de(cfg, f"{cfg.get('seed', 'goa')}:sec")
        if self.tal_cual:
            # «Como viene»: el loop tal cual, sin mutación ni variaciones (la armonía lo sigue moviendo).
            self.mutacion = self.mutacion_ritmo = self.respuesta_par = self.operadores = 0.0
            self.dejavu = None
        self.dejavu_cambio = max(0.0, min(1.0, float(cfg.get("dejavu_cambio", 0.4))))
        self.dejavu_que = cfg.get("dejavu_que", "ambos")
        self.velocidad = int(cfg.get("velocidad", 100))
        self.acento = int(cfg.get("acento", 120))
        # Afinación
        self.densidad = float(cfg.get("densidad", 1.0))
        self.gate_random = float(cfg.get("gate_random", 0.0))
        self.vel_random = float(cfg.get("vel_random", 0.0))
        self.swing = float(cfg.get("swing", 0.0))
        self.slide = float(cfg.get("slide", 0.0))
        self.acentos = float(cfg.get("acentos", 0.0))
        ciclo = int(cfg.get("acentos_ciclo", 0))
        self.acentos_ciclo = ciclo if ciclo >= 2 else 0
        self.acentos_desfase = int(cfg.get("acentos_desfase", 0))
        self.acentos_octava = float(cfg.get("acentos_octava", 0.0))
        self.fusas = float(cfg.get("fusas", 0.0))
        self.fusas_frase = max(1, int(cfg.get("fusas_frase", 4)))
        self.saltos = float(cfg.get("saltos", 0.0))
        self.repeticion = float(cfg.get("repeticion", 0.0))
        self.largas = float(cfg.get("largas", 0.0))
        self.armonia = cfg.get("armonia", "general")  # general, guiada o libre
        self.escala_color = cfg.get("escala_color", "")
        self.filtro = bool(cfg.get("filtro", False))
        self.molde = limpiar_molde(cfg.get("molde", ""))
        self.molde_prob = float(cfg.get("molde_prob", 0.5))
        self.recorrido = cfg.get("recorrido", "adelante")
        # Velocidad: cada paso del patrón dura 1, 2, 4 u 8 semicorcheas (normal, ½, ¼, ⅛).
        self.pulso = max(p for p in (1, 2, 4, 8) if p <= int(cfg.get("pulso", 1) or 1))
        self.molde_muta = float(cfg.get("molde_muta", 0.0))
        self.molde_estilo = cfg.get("molde_estilo", "goa")
        if self.tal_cual:
            self.molde_muta = 0.0
        self.molde_vivo = self.molde   # el que suena: la mutación del molde lo va cambiando
        self.semitono = float(cfg.get("semitono", 0.0))
        self.semitono_vecina = bool(cfg.get("semitono_vecina", False))   # la ♭2 solo como nota vecina
        self.fx = bool(cfg.get("fx", False))            # el motor de FX la interviene
        self.cc_filtro = int(cfg.get("cc_filtro", 74))
        # Filtro en las subidas (opcional, sin el motor de FX): se abre de «desde» a «hasta»
        # a lo largo del rise; después del drop vuelve al reposo o se queda donde llegó.
        self.subida_filtro = bool(cfg.get("subida_filtro", False))
        self.subida_desde = max(0, min(127, int(cfg.get("subida_desde", 20))))
        self.subida_hasta = max(0, min(127, int(cfg.get("subida_hasta", 127))))
        self.subida_despues = cfg.get("subida_despues", "vuelve")
        # Dos LFO de filtro (opcionales): cada uno mueve un CC del sinte de la secuencia,
        # sincronizados al compás. Así se pueden mover, por ejemplo, corte y resonancia a la vez.
        self.lfos = [Lfo(cfg, p, self.seed) for p in PREFIJOS_LFO]
        self.lfo = self.lfos[0].activo
        self.lfo_cc = self.lfos[0].cc
        self.filtro_reposo = int(cfg.get("filtro_reposo", 110))
        self.tonalidad = None   # su escala de color (None = la de Música); la arma el motor con la tónica
        self.sonando = {}       # nota -> tick en que se apaga
        self.pendientes = []    # (tick, nota, velocidad, duración) por swing y repeticiones
        self.slide_previo = False
        self.clip = None        # nombre del clip que suena en esta fila, si vino del disparador
        self.reiniciar()

    def reiniciar(self):
        if self.posicion not in generador.POSICIONES:
            raise ValueError(f"Posición desconocida: {self.posicion!r}. Opciones: {', '.join(generador.POSICIONES)}")
        if self.estilo == "roll":
            self.patron, self.roll_variantes, self.roll_cada = generador.roll_patron(self.roll)
            self.roll_vuelta = 0
            self.largo = len(self.patron)
            # A media velocidad cada paso del editor ocupa 2 semicorcheas: los recorridos (atrás,
            # péndulo, al azar…) se mueven entre los pasos del editor, no entre las semicorcheas.
            self.roll_pulso = generador.roll_pulso(self.roll)
            # Lo escrito en el step sequencer / piano roll suena donde se escribió: el corrimiento
            # (que puede quedar de otro estilo o ponerlo la seed con «Groove») no lo mueve.
            # Para correrlo está «Rotar» en el editor.
            self.corrimiento = 0
        elif self.estilo == "psygoa":
            from . import psygoa   # los 14 especialistas del PsyGoaEngine v3.9 (goa/psygoa/)
            try:
                self.patron, self.psygoa_clip = psygoa.patron(self.seed, self.psygoa)
            except (RuntimeError, OSError, ValueError, KeyError) as e:   # sin Node o el original falló: un compás en silencio
                print(f"psygoa: {e}")
                self.patron, self.psygoa_clip = [psygoa._silencio() for _ in range(16)], {"error": str(e)}
            self.largo = len(self.patron)
        elif self.estilo == "goapsy":
            self.patron, self.goapsy_molde = goapsy.patron(self.seed, self.goapsy)
            self.largo = len(self.patron)
        elif self.estilo == "acidotd3":
            self.patron = acidotd3.patron(self.seed, self.acidotd3)
            self.largo = len(self.patron)
        elif self.estilo == "flauta":
            self.patron = flautas.patron(self.seed, self.flauta)
            self.largo = len(self.patron)
        elif self.estilo == "biblioteca":
            self.patron, self.bib_clip = biblioteca.patron(self.seed, self.bib)
            self.largo = len(self.patron)
            self.escala_clip = biblioteca.ESCALAS_CLIP[self.bib_clip["escala"]] if self.bib_clip else None
            self.bib_exactas = self.bib_exactas and self.escala_clip is not None
        else:
            self.patron = generador.generar(self.seed, self.estilo, self.largo, self.pedal, self.clasico,
                                             self.caracter, self.inercia, self.acido_estricto, self.marbles, self.arpegio)
        if self.estilo in generador.FRASEADOS:
            self.largo = len(self.patron)
        self.ritmo_base = [bool(p["suena"]) for p in self.patron]
        self.extra = generador.extras(self.seed, self.largo, self.estilo)
        self.dejavu_base = None   # con Déjà vu: el patrón propio (el que muta); self.patron es su variante

    def gesto(self, compas, paso):
        """Lo que la frase de 8 compases cambia en este paso ({} si nada). Se arma sobre el patrón vivo:
        si muta, los gestos siguen a las notas nuevas."""
        if self.gestos <= 0:
            return None
        if getattr(self, "_gestos_de", None) is not self.patron:
            self._gestos_de = self.patron
            self._gestos = generador.gestos(self.patron, self.seed, self.estilo, self.gestos)
        return self._gestos.get((compas % generador.COMPASES_GESTOS, paso))

    def corte(self, k, i):
        """El número contra el que se mide la densidad en el paso `i` del patrón (`k`: pasos desde que
        parte la frase de 8 compases): si es menor que la densidad, la nota suena (goa/fraseo.py). El
        step sequencer usa el número de cada nota."""
        if self.estilo == "roll":
            return self.extra[self.patron[i].get("fuente", i) % len(self.extra)]["densidad"]
        clave = self.posicion
        if getattr(self, "_corte_de", None) is not self.patron or self._corte_clave != clave:
            self._corte_de, self._corte_clave = self.patron, clave
            # Los leads y los loops duran más de 8 compases: cada bloque de 8 ralea sus propias notas.
            n, self._cortes = len(self.patron), {}
            self._bloques = max(1, -(-n // fraseo.PASOS))
            bloques = [[] for _ in range(self._bloques)]
            for q in range(fraseo.PASOS * self._bloques):
                p = self.patron[(q - self.corrimiento) % n]
                if p["suena"] and (p.get("libre") or generador.pasa_posicion(self.posicion, q)):
                    bloques[q // fraseo.PASOS].append((q % fraseo.PASOS, p.get("cede", 0)))
            for b, notas in enumerate(bloques):
                semilla = f"{self.estilo}:{self.seed}" + (f":{b}" if b else "")
                self._cortes.update({b * fraseo.PASOS + q: v for q, v in fraseo.raleo(notas, semilla).items()})
        return self._cortes.get(k % (fraseo.PASOS * self._bloques), 0.9)

    def firma(self):
        """Lo que define el patrón de base: si cambia, el patrón se vuelve a generar."""
        extra = tuple(sorted((k, tuple(sorted(v.items())) if isinstance(v, dict) else v)
                             for k, v in self.clasico.items())) if self.estilo in generador.FRASEADOS else ()
        if self.estilo == "roll":
            return (self.seed, self.estilo, self.roll)
        if self.estilo == "psygoa":
            return (self.seed, self.estilo, json.dumps(self.psygoa, sort_keys=True))
        if self.estilo == "goapsy":
            return (self.seed, self.estilo, tuple(sorted(self.goapsy.items())), biblioteca.version())
        if self.estilo == "acidotd3":
            return (self.seed, self.estilo, tuple(sorted(self.acidotd3.items())))
        if self.estilo == "flauta":
            return (self.seed, self.estilo, tuple(sorted(self.flauta.items())))
        if self.estilo == "biblioteca":
            return (self.seed, self.estilo, tuple(sorted(self.bib.items())), biblioteca.version())
        if self.estilo == "marbles":
            extra = tuple(sorted(self.marbles.items()))
        return (self.seed, self.estilo, self.largo, self.pedal, self.caracter, self.inercia,
                self.acido_estricto, self.arpegio) + extra

    def vueltas_respuesta(self):
        return 1 + round(self.variar * 3) if self.estilo in generador.FRASEADOS and self.variar > 0 else 1

    def _variar_respuesta(self, compas):
        """Al empezar cada frase, el Goa clásico cambia de respuesta (si «variar» > 0)."""
        frase = self.clasico["frase"]
        n = self.vueltas_respuesta()
        if n <= 1 or compas % frase:
            return
        vuelta = (compas // frase) % n
        otra = generador.clasico(self.seed, pedal=self.pedal, vuelta=vuelta, familia=self.estilo, **self.clasico)
        otra = generador.completar(otra, self.estilo, generador.figura_de(self.seed, self.clasico.get("figura", "auto"), self.estilo))
        self.patron = generador.con_respuesta(self.patron, otra, frase)
        guardado = getattr(self, "_director_patron", None)
        if guardado is not None:
            clave, propio = guardado
            self._director_patron = (clave, generador.con_respuesta(propio, otra, frase))

    def _variar_roll(self, compas):
        """Piano roll con evolución: cada `roll_cada` vueltas toca la variante siguiente
        (la vuelta 0 es la original). Cambia en el compás donde empieza una vuelta."""
        if self.estilo != "roll" or not self.roll_variantes or self.roll_cada <= 0:
            return
        pasos = compas * PASOS_POR_COMPAS
        if pasos % self.largo:
            return
        todas = [None] + self.roll_variantes
        k = (pasos // self.largo // self.roll_cada) % len(todas)
        if k != self.roll_vuelta:
            self.roll_vuelta = k
            self.patron = generador.roll_patron(self.roll)[0] if k == 0 else [dict(p) for p in todas[k]]

    avance = 0      # al generar un clip: compases que el patrón ya lleva repitiéndose en su escena

    def evolucionar(self, compas):
        """Al empezar cada compás. Un patrón corto que se repite en una escena se genera vuelta por vuelta: con `avance`,
        cada una parte con todo lo que la secuencia ya cambió antes (mutación, respuestas, Déjà vu)."""
        if self.avance and compas == 0:
            for c in range(self.avance):
                self._al_compas(c)
        self._al_compas(compas + self.avance)

    def _al_compas(self, compas):
        """Con Déjà vu, la evolución de siempre trabaja sobre el patrón propio y lo que suena es su variante
        para esta vuelta."""
        dv = self.dejavu if self.estilo != "roll" and not self.bloqueada else None
        if dv is None or getattr(self, "_director_patron", None) is not None:
            if dv is None and self.dejavu_base is not None:
                self.patron, self.dejavu_base = self.dejavu_base, None   # se apagó: vuelve el propio
            return self._evolucionar(compas)
        if self.dejavu_base is not None:
            self.patron = self.dejavu_base
        self._evolucionar(compas)
        self.dejavu_base = self.patron
        compases = max(1, -(-self.largo // PASOS_POR_COMPAS))   # compases que dura una vuelta
        vuelta = max(0, compas) // compases
        k = dv.variante(vuelta)
        clave = (id(self.dejavu_base), k)
        if getattr(self, "_dejavu_cache", (None,))[0] != clave:
            variante = generador.variante_dejavu(
                self.dejavu_base, self.seed, k, self.dejavu_cambio, self.dejavu_que, self.pedal,
                self.estilo in generador.FRASEADOS, self.posicion, self.ritmo_base, self.caracter, self.inercia,
                self.marbles if self.estilo == "marbles" else None)
            self._dejavu_cache = (clave, variante)
        self.patron = self._dejavu_cache[1]

    def continuar_dejavu(self, vieja):
        """Al cambiar la config en vivo con el mismo patrón: sigue con el patrón propio de antes."""
        if vieja.dejavu_base is not None and self.firma() == vieja.firma():
            self.dejavu_base = vieja.dejavu_base

    def _evolucionar(self, compas):
        if compas > 0:
            self._variar_roll(compas)
        if self.bloqueada or compas <= 0:
            return
        self._variar_respuesta(compas)
        if compas % self.mutar_cada:
            return
        if self.filtro and self.molde_muta > 0:
            rng = random.Random(f"{self.seed}:molde:{compas}")
            self.molde_vivo = limpiar_molde(generador.mutar_molde(self.molde, rng, self.molde_muta, self.molde_estilo))
        if self.mutacion <= 0 and self.mutacion_ritmo <= 0:
            return
        self.patron = self._mutado(self.patron, compas)
        guardado = getattr(self, "_director_patron", None)
        if guardado is not None:
            # Mientras suena una variante del director, el patrón propio sigue mutando
            # por debajo: al terminar el período vuelve evolucionado, no al de antes.
            clave, propio = guardado
            self._director_patron = (clave, self._mutado(propio, compas))

    def _mutado(self, patron, compas):
        audibles = None
        if self.filtro:  # que la mutación caiga donde el filtro deja oír
            molde = self.molde_vivo
            audibles = {generador.recorrer(self.recorrido, compas * 16 + p, len(patron), self.seed)
                        for p in range(16) if molde[p] != "-"}
        if self.estilo in generador.FRASEADOS:
            nuevo = generador.mutar_clasico(patron, self.seed, compas, self.mutacion, audibles)
        elif self.estilo == "marbles":
            nuevo = generador.mutar_marbles(patron, self.seed, compas, self.mutacion, self.marbles, audibles)
        else:
            nuevo = generador.mutar(patron, self.seed, compas, self.mutacion, self.pedal, audibles,
                                    self.caracter, self.inercia)
        if self.mutacion_ritmo > 0 and len(nuevo) == len(self.ritmo_base):
            nuevo = generador.mutar_ritmo(nuevo, self.seed, compas, self.mutacion_ritmo, self.posicion, self.ritmo_base)
        return nuevo

    def valor_lfo(self, tick):
        """El valor del primer LFO en este pulso (ver Lfo.valor)."""
        return self.lfos[0].valor(tick)


PREFIJOS_LFO = ("lfo", "lfo2")


class Lfo:
    def __init__(self, cfg, prefijo, seed):
        g = lambda k, d: cfg.get(f"{prefijo}{k}", d)  # noqa: E731
        self.prefijo = prefijo
        self.seed = seed
        self.activo = bool(g("", False))
        self.cc = max(0, min(127, int(g("_cc", 74 if prefijo == "lfo" else 71))))
        self.forma = g("_forma", "seno")
        self.compases = max(0.25, min(32.0, float(g("_compases", 4))))
        self.minimo = max(0, min(127, int(g("_min", 30))))
        self.maximo = max(0, min(127, int(g("_max", 100))))
        self.ultimo = None

    def valor(self, tick):
        """El valor del CC en este pulso (24 por negra): seno, triángulo, sube, baja o
        azar (valores al azar que se unen suave, repetibles con la seed)."""
        periodo = self.compases * 96
        f = (tick % periodo) / periodo
        forma = self.forma
        if forma == "triangulo":
            y = 1 - abs(2 * f - 1)
        elif forma == "sube":
            y = f
        elif forma == "baja":
            y = 1 - f
        elif forma == "azar":
            pasos = 8
            k, r = divmod(f * pasos, 1)
            vuelta = int(tick // periodo)
            clave = f"{self.seed}:{self.prefijo}"
            a = azar_fijo(f"{clave}:{vuelta}:{int(k)}")
            b = azar_fijo(f"{clave}:{vuelta + (int(k) + 1) // pasos}:{(int(k) + 1) % pasos}")
            y = a + (b - a) * (0.5 - 0.5 * math.cos(math.pi * r))
        else:  # seno: parte abajo, sube y vuelve
            y = 0.5 - 0.5 * math.cos(2 * math.pi * f)
        return round(self.minimo + (self.maximo - self.minimo) * y)
