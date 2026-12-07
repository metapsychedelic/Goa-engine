"""Relación entre secuencias: cómo se relacionan las ideas que suenan juntas.

Cada secuencia sigue armando sus notas con su propia seed (lo de siempre); la Relación decide
cómo conviven, paso a paso, según el papel de cada una (lo eliges tú) y unos pocos ajustes
globales que valen para todo el tema:

- densidad (−1 a 1, 0 = como viene): hacia abajo, menos cosas atacando a la vez (un cupo) y aire
  dentro de cada voz con papel (sin notas pegadas); hacia arriba, más notas de las que su
  densidad dejaba pasar.
- registro: cuánto se separan en altura (cada voz en su franja: pulso y textura abajo, el
  contrapunto al medio, el melódico arriba y el protagonista encima).
- entrelazado: cada voz busca los huecos de las que van antes (no ataca donde ellas atacan).
- encuentro: las voces van separadas pero convergen cada 2, 4 u 8 compases: respiran justo
  antes y atacan juntas en el uno.
- hocket: el protagonista y su pareja (contrapunto, melódico o la siguiente) se reparten los
  pasos: una figura que viaja entre dos máquinas.
- desfase: ciclos de distinto largo (12 o 14 contra 16…): se desfasan y vuelven a calzar.
- contrario: cuando el protagonista sube, el contrapunto baja (y al revés).
- turnos: cada 4 u 8 compases el foco pasa a otra voz; las demás se alivianan.
- parentesco: acentos compartidos con el protagonista y, más arriba, frases que son una
  variación de su motivo (retrasado, transportado o invertido).

Papeles (con nombres de producción psy en la app; las claves internas no cambian): libre,
Lead (protagonista), Riff (melódico: la capa principal que sostiene el trance), Respuesta
(contrapunto), Atmósfera (textura) y Pulso.

Estilo (`estilo`, opcional): carriles de registro sacados de la colección analizada. Con un estilo,
el registro ya no solo separa: lleva cada voz con papel a la octava más cercana a su carril (en
Goa el Lead canta más arriba; en psy moderno e hipnótico, Riff y Lead van al medio). Las Libres
no se mueven. Sin estilo, como siempre.

Regla de oro: **la Relación solo cambia las secuencias que tienen papel**. Una Libre suena
exactamente como siempre (ni densidad ni registro la tocan); las que tienen papel la escuchan
como referencia (sus huecos, su altura, su movimiento). Así, darle papel solo al FM-1 cambia
solo al FM-1. Líder (la guía): el protagonista; si no hay, el melódico; si tampoco, la primera
secuencia que suena (aunque sea Libre: se la escucha, no se la toca).

La seed de la Relación elige los ajustes que tienen su casilla (`decide`) y, siempre, los
detalles (cada cuánto se encuentran, el largo de los ciclos, cada cuánto rotan los turnos…).
Todo es determinista: la misma seed y los mismos papeles suenan igual.
"""

import random

from .azar import azar as azar_fijo

ROLES = ("libre", "protagonista", "melodico", "contrapunto", "textura", "pulso")
NOMBRES_ROLES = {"libre": "Libre", "protagonista": "Lead", "melodico": "Riff",
                 "contrapunto": "Respuesta", "textura": "Atmósfera", "pulso": "Pulso"}
# Carril de cada papel por estilo: el centro (nota MIDI) hacia el que se lleva la voz, de a octava.
# Medido en 68 temas de la colección y los kits MIDI: la voz aguda ronda C5 en Goa y A4 en psy
# moderno; los riffs y arpegios, G#3–C4.
ESTILOS = ("", "goa", "psy", "hipnotico")
CARRILES = {
    "goa": {"protagonista": 74, "melodico": 60, "contrapunto": 67, "textura": 62, "pulso": 52},
    "psy": {"protagonista": 69, "melodico": 57, "contrapunto": 64, "textura": 60, "pulso": 50},
    "hipnotico": {"protagonista": 67, "melodico": 55, "contrapunto": 62, "textura": 58, "pulso": 48},
}
AJUSTES = ("encuentro", "hocket", "desfase", "contrario", "turnos", "parentesco", "entrelazado")
PRIORIDAD = {"protagonista": 0, "melodico": 1, "contrapunto": 2, "libre": 3, "textura": 4, "pulso": 5}
# Franja de cada papel, de abajo hacia arriba (registro).
ALTURA = {"pulso": 0, "textura": 1, "contrapunto": 2, "libre": 2, "melodico": 3, "protagonista": 4}
# Cuánto cede cada papel ante el resto (entrelazado, densidad negativa).
CEDE = {"protagonista": 0.0, "melodico": 0.5, "contrapunto": 1.0, "libre": 0.8, "textura": 1.0, "pulso": 0.5}


def roles_de(texto):
    """«A:protagonista,B:pulso» → {"A": "protagonista", "B": "pulso"}."""
    res = {}
    for parte in str(texto or "").split(","):
        nombre, _, rol = parte.rpartition(":")
        if nombre and rol in ROLES and rol != "libre":
            res[nombre] = rol
    return res


def roles_a_texto(roles):
    return ",".join(f"{n}:{r}" for n, r in roles.items() if r in ROLES and r != "libre")


def de_la_seed(seed, actual=None, decide=None):
    """Los ajustes que elige la seed (solo los de `decide`). Cada seed es una forma de
    relacionarse: prende de 2 a 4 ajustes con fuerzas distintas y deja el resto en 0."""
    actual = dict(actual or {})
    decide = set(AJUSTES) if decide is None else {d for d in decide if d in AJUSTES}
    r = random.Random(f"vinculo:{seed}")
    prendidos = set(r.sample(AJUSTES, r.choice((2, 3, 3, 4))))
    res = {}
    for a in AJUSTES:
        valor = round(r.uniform(0.3, 0.9) * 20) / 20 if a in prendidos else 0.0
        if a in decide:
            res[a] = valor
    return res


class Vinculo:
    """La Relación que suena: se arma con la sección «vinculo» y se consulta paso a paso."""

    def __init__(self, cfg):
        cfg = cfg or {}
        self.activo = bool(cfg.get("activo"))
        self.roles = roles_de(cfg.get("roles", ""))
        self.seed = str(cfg.get("seed") or "vinculo")
        self.densidad = float(cfg.get("densidad", 0.0))
        self.registro = float(cfg.get("registro", 0.0))
        self.estilo = cfg.get("estilo", "") if cfg.get("estilo", "") in CARRILES else ""
        for a in AJUSTES:
            setattr(self, a, float(cfg.get(a, 0.0)))
        r = random.Random(f"vinculo-detalle:{self.seed}")
        self.encuentro_cada = r.choice((2, 4, 4, 8))      # compases
        self.turnos_cada = r.choice((4, 8, 8))            # compases
        self.hocket_bloque = r.choice((1, 2, 2))          # pasos
        self.parentesco_retraso = r.choice((2, 4, 4, 6, 8))
        self.parentesco_transporte = r.choice((0, 2, 4, 4, 7))
        self.ciclo_factor = r.choice((0.75, 0.875, 0.625))
        self._octavas = {}
        self._activas = []
        self._paso_actual = 0
        self._paso_octavas = None
        self.lider = None          # la secuencia que manda (protagonista, melódico o la primera)
        self.pareja = None         # con quién hace el hocket
        self.dir_lider = 0         # hacia dónde se movió el líder la última vez (+1, -1, 0)
        self._ultima_lider = None

    # --- papeles y orden -------------------------------------------------------------------

    def rol(self, s):
        return self.roles.get(s.nombre, "libre")

    def orden(self, secuencias):
        """Las secuencias en el orden en que deciden (el protagonista primero)."""
        return sorted(secuencias, key=lambda s: -1 if self.rol(s) == "libre" else PRIORIDAD[self.rol(s)])

    def preparar(self, secuencias, paso=0):
        """Al comienzo de cada paso: quién manda, su pareja y las octavas del registro."""
        activas = [s for s in secuencias if s.activa and s.patron]
        self._activas = activas
        por_rol = lambda *rs: next((s for s in activas if self.rol(s) in rs), None)  # noqa: E731
        # La guía: protagonista, melódico o la primera que suena (si es Libre, solo se la escucha).
        lider = por_rol("protagonista") or por_rol("melodico") or (activas[0] if activas else None)
        if lider is not self.lider:
            self.lider, self._ultima_lider, self.dir_lider = lider, None, 0
        resto = [s for s in activas if s is not lider and self.rol(s) not in ("pulso", "textura", "libre")]
        self.pareja = next((s for s in resto if self.rol(s) == "contrapunto"), None) or \
            next((s for s in resto if self.rol(s) == "melodico"), None)
        self._con_papel = any(self.participa(s) for s in activas)
        self._paso_actual = paso
        if (self.registro > 0 or self.estilo) and (self._paso_octavas is None or paso - self._paso_octavas >= 16 or paso < self._paso_octavas):
            # Una vez por compás, con lo que de verdad sonó (antes del registro).
            self._paso_octavas = paso
            self._octavas = self._calcular_octavas(activas)

    def _calcular_octavas(self, activas):
        """Registro: cada voz con papel en su franja (pulso y textura abajo, el contrapunto al
        medio, el melódico arriba y el protagonista encima), separada de todo lo que suena. Las
        Libres no se mueven: son referencia. Cada voz con papel se corre de a octava lo justo
        (primero hacia arriba; hasta 3, sin pasar su techo ni bajar de C2). Con lo que de verdad
        sonó, antes del registro."""
        medidas = [(s, s.vinc_centro) for s in activas if getattr(s, "vinc_centro", None) is not None]
        if self.estilo:
            return self._por_carril(medidas)
        sep = 3 + round(6 * self.registro)    # semitonos entre los centros (3 a 9)
        fijas = [c for s, c in medidas if not self.participa(s)]
        con_papel = sorted(((ALTURA[self.rol(s)], c, s) for s, c in medidas if self.participa(s)),
                           key=lambda x: (x[0], x[1]))
        res, previo = {}, None
        for _, c, s in con_papel:
            techo = min(96, getattr(s, "techo", 127) - 5)
            elegido = 0
            for k in (0, 1, -1, 2, 3):
                nuevo = c + 12 * k
                if nuevo > techo or nuevo < 36:
                    continue
                lejos = all(abs(nuevo - f) >= sep for f in fijas)
                arriba = previo is None or nuevo >= previo + sep
                if lejos and arriba:
                    elegido = k
                    break
            res[id(s)] = elegido
            previo = c + 12 * elegido
            fijas.append(previo)
        return res

    def _por_carril(self, medidas):
        """Estilo: cada voz con papel a la octava que deja su centro más cerca de su carril
        (sin pasar su techo ni bajar de C2). Las Libres no se mueven."""
        carriles = CARRILES[self.estilo]
        res = {}
        for s, c in medidas:
            if not self.participa(s):
                continue
            meta = carriles.get(self.rol(s), 60)
            techo = min(96, getattr(s, "techo", 127) - 5)
            opciones = [k for k in (0, 1, -1, 2, -2, 3, -3) if 36 <= c + 12 * k <= techo] or [0]
            res[id(s)] = min(opciones, key=lambda k: (abs(c + 12 * k - meta), abs(k)))
        return res

    # --- paso a paso -----------------------------------------------------------------------

    def participa(self, s):
        """Las libres no participan de la relación (solo de la densidad y el registro globales)."""
        return self.rol(s) != "libre"

    def _azar(self, s, que, k):
        return azar_fijo(f"{self.seed}:{s.nombre}:{que}:{k}")

    def ciclo(self, s):
        """Desfase: el largo de ciclo propio de esta voz (None = el suyo)."""
        if self.desfase <= 0 or s is self.lider or s.largo < 4 or not self.participa(s):
            return None
        if self._azar(s, "desfase", 0) >= self.desfase:
            return None
        n = max(3, round(s.largo * self.ciclo_factor))
        return n if n < s.largo else None

    def encuentro_en(self, paso):
        """0 en el uno de un encuentro, k>0 = faltan k pasos para el próximo, None = lejos."""
        if self.encuentro <= 0:
            return None
        largo = 16 * self.encuentro_cada
        k = (-paso) % largo
        return k if k <= 2 else None

    def parentesco_de(self, s, paso):
        """Si esta voz toca en esta frase una variación del motivo del líder: (retraso, transporte,
        invertido); None si no."""
        lider = self.lider
        if lider is None or s is lider or self.parentesco <= 0.3 or self.rol(s) in ("pulso", "libre"):
            return None
        frase = paso // 64
        if self._azar(s, "parentesco", frase) >= (self.parentesco - 0.3) / 0.7:
            return None
        invertido = self.rol(s) == "contrapunto"
        transporte = 0 if self.rol(s) == "textura" else self.parentesco_transporte
        return self.parentesco_retraso, transporte, invertido

    def calla(self, s, paso, i, tocadas, forzado):
        """¿Esta voz calla en este paso? (entrelazado, encuentro, hocket, turnos, densidad)."""
        if forzado:
            return False
        rol = self.rol(s)
        lider = self.lider
        if rol == "libre":   # una Libre suena como siempre
            return False
        enc = self.encuentro_en(paso)
        if enc is not None and enc > 0 and s is not lider and self._azar(s, "respira", paso // 16) < self.encuentro:
            return True   # respira justo antes del encuentro
        if self.entrelazado > 0 and CEDE[rol] > 0:
            antes = [r for r in tocadas if r is not s and (not self.participa(r) or PRIORIDAD[self.rol(r)] <= PRIORIDAD[rol])]
            if any(r.toco is not None and r.toco[0] == paso for r in antes):
                if self._azar(s, "entrelazado", i) < self.entrelazado * CEDE[rol]:
                    return True
        if self.hocket > 0 and self.pareja is not None and s in (lider, self.pareja) and self.participa(s):
            bloque = paso // self.hocket_bloque
            de_lider = azar_fijo(f"{self.seed}:hocket:{bloque % 64}") < 0.5
            mio = de_lider if s is lider else not de_lider
            if not mio and self._azar(s, "hocket", bloque % 64) < self.hocket:
                otra = self.pareja if s is lider else lider
                if s is not lider or _suena(otra, paso):
                    return True
        if self.turnos > 0 and rol not in ("pulso", "textura") and paso % 4:
            foco = self.foco(paso)
            if foco is not None and foco is not s and self._azar(s, "turno", i) < 0.6 * self.turnos:
                return True
        if self.densidad < 0 and self._menos(s, rol, paso, tocadas):
            return True
        return False

    def _menos(self, s, rol, paso, tocadas):
        """Densidad hacia abajo, con estructura (no al azar): el conjunto queda menos lleno y con
        espacio para cada sonido.
        1) Cupo: cuántas cosas atacan a la vez. Con −100 % una sola; con −50 % la mitad de las que
           suenan. Las Libres y las de papel más alto ya ocuparon su lugar; el protagonista no cede.
        2) Aire en cada voz: desde −35 % una voz con papel no repite en el paso siguiente a su nota
           (nada de semicorcheas seguidas) y desde −70 % deja al menos dos pasos entre notas. La
           textura cede un escalón antes. El protagonista y el uno del compás no se tocan."""
        d = -self.densidad
        if rol != "protagonista":
            cupo = max(1, round(len(self._activas) * (1 - d)))
            atacan = sum(1 for r in tocadas if r is not s and r.toco is not None and r.toco[0] == paso)
            if atacan >= cupo:
                return True
        if rol == "protagonista" or paso % 16 == 0:
            return False
        nivel = d + (0.2 if rol == "textura" else 0.0)
        ultima = getattr(s, "vinc_ult_paso", None)
        if ultima is None or ultima >= paso:
            return False
        hueco = 3 if nivel >= 0.7 else 2 if nivel >= 0.35 else 1
        return paso - ultima < hueco

    def foco(self, paso):
        """La voz que tiene el foco en este tramo (turnos)."""
        voces = [s for s in self._activas if self.rol(s) not in ("pulso", "textura", "libre")]
        if not voces:
            return None
        voces.sort(key=lambda s: PRIORIDAD[self.rol(s)])
        return voces[(paso // (16 * self.turnos_cada)) % len(voces)]

    def umbral_densidad(self, s, densidad):
        """Densidad positiva: deja pasar notas que la densidad de la secuencia callaba."""
        if self.densidad <= 0 or not self.participa(s):
            return densidad
        peso = 1.0 if s is self.lider else 0.7
        return densidad + self.densidad * peso * (1.0 - densidad)

    def nota(self, s, paso, nota, tonalidad):
        """Contrario, línea del melódico y registro sobre la nota que iba a sonar."""
        rol = self.rol(s)
        previa = getattr(s, "vinc_ultima", None)
        if (self.contrario > 0 and s is not self.lider and previa is not None and self.dir_lider
                and rol in ("contrapunto", "melodico", "textura")):
            peso = {"contrapunto": 1.0, "melodico": 0.5, "textura": 0.4}[rol]
            mov = nota - previa
            if mov and (mov > 0) == (self.dir_lider > 0) and self._azar(s, "contrario", paso) < self.contrario * peso:
                espejo = _a_escala(tonalidad, previa - mov)
                if abs(espejo - nota) <= 12:
                    nota = espejo
        if rol == "melodico" and previa is not None and abs(nota - previa) > 7:
            # La voz que canta no salta: el salto grande se pliega a la octava más cercana.
            while nota - previa > 7:
                nota -= 12
            while previa - nota > 7:
                nota += 12
        c = getattr(s, "vinc_centro", None)
        s.vinc_centro = nota if c is None else c + 0.08 * (nota - c)   # su altura (antes del registro)
        s.vinc_cruda = nota
        return nota + 12 * self._octavas.get(id(s), 0)

    def acento(self, s, paso, acento, forzado, tocadas):
        if forzado:
            return True
        if self.parentesco > 0 and self.lider is not None and s is not self.lider and self.participa(s):
            t = self.lider.toco
            if t is not None and t[0] == paso and t[2] and self._azar(s, "acento", paso % 64) < self.parentesco:
                return True
        return acento

    def velocidad(self, s, paso, tocadas):
        """Ajuste de fuerza: con turnos, la voz sin foco va más suave."""
        if self.turnos <= 0 or self.rol(s) in ("pulso", "textura", "libre"):
            return 0
        foco = self.foco(paso)
        return 0 if foco is None or foco is s else -round(14 * self.turnos)

    def toco(self, s, nota):
        """Después de tocar: la última nota de cada voz y hacia dónde va el líder."""
        nota = getattr(s, "vinc_cruda", nota)
        if s is self.lider:
            if self._ultima_lider is not None and nota != self._ultima_lider:
                self.dir_lider = 1 if nota > self._ultima_lider else -1
            self._ultima_lider = nota
        s.vinc_ultima = getattr(s, "vinc_cruda", nota)   # sin el registro: la línea propia
        s.vinc_ult_paso = self._paso_actual


def _suena(s, paso):
    """¿El patrón de `s` tiene nota en este paso? (para el hocket: no dejar un hueco mudo)."""
    from .motor import _indice
    try:
        return bool(s.patron[_indice(s, paso)].get("suena"))
    except (IndexError, ZeroDivisionError):
        return False


def _a_escala(tonalidad, nota):
    """La nota de la escala más cercana (ante un empate, la de abajo)."""
    notas = getattr(tonalidad, "notas", None)
    if not notas or nota in notas:
        return nota
    return min(notas, key=lambda n: (abs(n - nota), n))
