"""El Tocado dentro del Estudio (el Taller): lo que tocas en la MicroFreak mientras suena la escena.

Al tocar: cada tecla suena al instante con el estilo y la seed del instrumento del Taller (la misma
lógica del Tocado de la app en vivo: «una tecla» toma la nota N de la secuencia del estilo; «contorno»
sigue la tecla), en la escala y el acorde de la parte del tema que está sonando (la armonía del arreglo
en ese compás, no la de los pads en vivo).

Al grabar: guarda tus golpes (cuándo, cuánto, con qué fuerza, qué tecla) desde el próximo inicio del
loop, los pasos pedidos. No guarda alturas: con `clip` los golpes se vuelven notas para la escena con el
estilo, la seed y la cuantización que elijas (estricta, suave, swing o libre), y se puede cambiar todo
eso después sin volver a tocar. El Tocado de la app en vivo no se toca (este es otro, del motor).
"""

from .armonia import Momento, triada
from .escalas import Tonalidad
from .tocado import ANTES, CUANTIZAR, PULSOS_POR_COMPAS, PULSOS_POR_PASO, Tocado

NOMBRES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_tons = {}


def tonalidad(tonica, escala, tono=0):
    """La tonalidad (con el tono del bloque sumado a la tónica)."""
    from .escalas import nombre_a_clase
    pc = (nombre_a_clase(tonica) + int(tono or 0)) % 12 if isinstance(tonica, str) else int(tonica) % 12
    clave = (pc, escala)
    if clave not in _tons:
        _tons[clave] = Tonalidad(NOMBRES[pc], escala)
    return _tons[clave]


def momento(t, grado=0):
    """El acorde sobre el grado `grado` de la tonalidad `t` (raíz en la octava del bajo)."""
    raiz = t.nota(48 + t.tonica, int(grado or 0), "escala")
    return Momento(raiz, triada(t, raiz))


def armonia_en(arreglo, compas, cache=None):
    """(tonalidad, momento) del compás `compas` del tema (o la tónica del tema si no hay bloque)."""
    from .estudio import armonia_por_compas
    arm = cache if cache is not None else armonia_por_compas(arreglo or {})
    d = arm[compas] if 0 <= compas < len(arm) else None
    if d is None:
        tema = (arreglo or {}).get("tema") or {}
        t = tonalidad(tema.get("tonica", "F"), tema.get("escala", "frigio"))
        return t, momento(t)
    tonica, escala, g, tono = d
    t = tonalidad(tonica, escala, tono)
    return t, momento(t, g)


def _viva(estudio):
    """El pulso que suena ahora (el reproductor puede ir preparando más adelante)."""
    return estudio.pos_viva() if hasattr(estudio, "pos_viva") else estudio.pos


class TocadoEstudio:
    """Vive en el motor (sobrevive a que el Estudio se rearme en cada escucha)."""

    def __init__(self):
        self.tocado = Tocado()
        self.cfg = None          # lo del instrumento del Taller: estilo, seed, modo, octava, salida, canal…
        self.toma = None         # {estado: armado|grabando|lista, largo, transcurrido, golpes, abiertas, anticipadas}
        self._arm = None
        self._arm_de = None

    @property
    def vivo(self):
        return bool(self.cfg and self.cfg.get("activo"))

    def configurar(self, cfg, enviar):
        """cfg None (o activo falso): deja de escuchar las teclas en el Estudio."""
        if not cfg or not cfg.get("activo"):
            self.tocado.apagar(enviar)
            self.cfg = None
            return
        self.cfg = dict(cfg, loop="")
        self.tocado.tonalidad = None   # se configura con la armonía del compás al tocar

    def _armonia(self, estudio):
        arreglo = estudio.arreglo or {}
        if self._arm_de is not arreglo:
            from .estudio import armonia_por_compas
            self._arm, self._arm_de = armonia_por_compas(arreglo), arreglo
        return armonia_en(arreglo, _viva(estudio) // PULSOS_POR_COMPAS, self._arm)

    def tecla_on(self, estudio, tecla, velocidad, enviar):
        if not self.vivo:
            return False
        t, m = self._armonia(estudio)
        if self.tocado.tonalidad is not t:
            self.tocado.configurar(dict(self.cfg, activo=True), t, enviar, guiada=True)
        self.tocado.tecla_on(tecla, velocidad, _viva(estudio), m, enviar, True)
        toma = self.toma
        if toma and toma["estado"] == "grabando":
            toma["abiertas"][tecla] = (toma["transcurrido"], velocidad)
        elif toma and toma["estado"] == "armado" and toma.get("falta", 99) <= ANTES:
            toma["anticipadas"][tecla] = velocidad   # justo antes del uno: cuenta desde el uno
        return True

    def tecla_off(self, estudio, tecla, enviar):
        if not self.vivo:
            return False
        self.tocado.tecla_off(tecla, _viva(estudio), enviar)
        toma = self.toma
        if toma and toma["estado"] == "grabando" and tecla in toma["abiertas"]:
            inicio, vel = toma["abiertas"].pop(tecla)
            toma["golpes"].append([inicio, max(1, toma["transcurrido"] - inicio), vel, tecla])
        return True

    def grabar(self, pasos):
        self.toma = {"estado": "armado", "largo": max(1, int(pasos)) * PULSOS_POR_PASO, "transcurrido": 0,
                     "golpes": [], "abiertas": {}, "anticipadas": {}}

    def cancelar(self):
        self.toma = None

    def pulso(self, estudio, pos=None):
        """Un pulso del Estudio (antes de que avance): arranca la grabación en el inicio del loop
        (o en el próximo compás si no hay loop) y la cierra al cumplir su largo."""
        toma, pos = self.toma, estudio.pos if pos is None else pos
        if not toma or toma["estado"] == "lista" or not estudio.corriendo:
            return
        if toma["estado"] == "armado":
            lp = estudio._loop()
            inicio = lp[0] if lp else None
            if inicio is not None:
                largo_lp = lp[1] - lp[0]
                toma["falta"] = (inicio - pos) % largo_lp if largo_lp else 99
                empieza = pos == inicio
            else:
                toma["falta"] = (-pos) % PULSOS_POR_COMPAS
                empieza = pos % PULSOS_POR_COMPAS == 0
            if not empieza:
                return
            toma["estado"], toma["transcurrido"] = "grabando", 0
            toma["abiertas"] = {k: (0, self.tocado.fuerzas.get(k, 100)) for k in self.tocado.vivas}
            for tecla, vel in toma["anticipadas"].items():
                if tecla not in self.tocado.vivas:
                    toma["golpes"].append([0, PULSOS_POR_PASO, vel, tecla])
            toma["anticipadas"] = {}
            return   # este pulso es el 0 de la toma: lo que se toque ahora cae en el 0
        if toma["estado"] == "grabando":
            toma["transcurrido"] += 1   # el pulso que empieza: lo que se toque ahora cae aquí
            if toma["transcurrido"] >= toma["largo"]:
                for tecla, (inicio, vel) in toma["abiertas"].items():
                    toma["golpes"].append([inicio, max(1, toma["largo"] - inicio), vel, tecla])
                toma["abiertas"] = {}
                toma["golpes"].sort()
                toma["estado"] = "lista"

    def estado(self):
        t = self.toma
        if not t:
            return {"estado": "libre", "vivo": self.vivo}
        return {"estado": t["estado"], "vivo": self.vivo, "largo": t["largo"], "transcurrido": t["transcurrido"],
                "golpes": t["golpes"] if t["estado"] == "lista" else [], "tocadas": len(t["golpes"]) + len(t["abiertas"])}


def clip(cfg, golpes, largo, compases, tonica, escala, tono=0, raices=None, cuantizar=None):
    """Los golpes grabados hechos notas para una escena de `compases`: el estilo y la seed eligen las
    alturas (como en vivo), la cuantización ordena el ritmo (o no, en «libre»). Si la toma es más corta
    que la escena, se repite y la melodía sigue avanzando (como el loop del Tocado). `raices`: el grado
    del acorde de cada compás (None: la tónica). Devuelve [[tick, nota, vel, dur]]."""
    t = Tocado()
    ton = tonalidad(tonica, escala, tono)
    modo = cuantizar if cuantizar in CUANTIZAR else cfg.get("cuantizar", "estricta")
    t.configurar(dict(cfg, activo=True, salida=None, loop="", cuantizar=modo), ton, lambda *a: None, guiada=True)
    t.largo = max(1, int(largo))
    t.grabadas = [tuple(int(x) for x in g[:4]) for g in golpes if len(g) >= 4]
    if not t.grabadas:
        return []
    t._cuantizar()
    grab, n, total = t.grabadas, len(t.grabadas), max(1, int(compases)) * PULSOS_POR_COMPAS
    notas, previa, vuelta, base = [], None, 0, 0
    while base < total:
        for i, (ini, dur, vel, tecla) in enumerate(grab):
            tt = base + ini
            if tt >= total:
                break
            compas = tt // PULSOS_POR_COMPAS
            g = raices[compas % len(raices)] if raices else 0
            nota = t.elegir(tecla, vel, tt % PULSOS_POR_COMPAS, momento(ton, g), vuelta * n + i, previa, tt // PULSOS_POR_PASO)
            fuerza = t._fuerza(vel, vuelta * n + i)
            notas.append([tt, nota, fuerza, max(1, min(dur, total - tt))])
            previa = nota
        base += t.largo
        vuelta += 1
    return notas
