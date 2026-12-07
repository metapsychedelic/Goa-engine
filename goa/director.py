"""Director: variación de mediano y largo plazo.

Cada `periodo` compases (16 o 32, siempre en el borde de una frase) el director
deshace lo que hizo en el período anterior y, según la *variación*, elige uno o
dos cambios nuevos para el período que empieza:

- **Variante hermana:** una secuencia toca su patrón con un 20 % de notas
  cambiadas (misma forma, otras alturas).
- **Vuelve un motivo:** una secuencia retoma un patrón que tocó hace uno o más
  períodos, transformado (corrido, una tercera arriba o en espejo).
- **Una octava arriba:** una secuencia sube una octava.
- **Cambio de roles:** la llamada pasa al sinte de la respuesta y al revés.
- **Pads solo guían:** los pads se callan un período (siguen guiando la armonía). Solo con
  «El director los varía» prendido en los pads (de fábrica, apagado: callarlos 16 compases
  sonaba a falla).
- **Protagonista:** un motor queda adelante y los otros dejan espacio (tocan
  menos notas).

Con «un cambio a la vez» (zenonesque: frases largas donde se mueve una sola cosa)
hace a lo más un cambio por período y suma dos que tocan el bajo:

- **Arco del bajo:** las notas largas del bajo empiezan (o dejan) de arquear.
- **Bajo se abre:** el filtro automático del bajo sube un tramo.

Con «Rotación cada 4 compases» (`rotacion`, apagada de fábrica) suma un cambio chico que no
espera al período: cada 4 compases una secuencia se calla o se aliviana (la mitad de sus notas)
y a los 4 compases vuelve; a veces no pasa nada. En los temas analizados algo entra, sale o se
filtra cada ~4 compases, mientras el período mueve lo grande. Nunca deja callada a la única
secuencia que suena.

Una secuencia congelada, o con «El director la varía» apagado (las nuevas), queda fuera.

No toca la configuración: cambia los motores que suenan y todo vuelve solo al
terminar el período. Es determinista: la misma configuración da el mismo viaje.
"""

import copy
import random
from collections import deque

from . import generador

TIPOS = ("hermana", "recuerdo", "octava", "roles", "pads_guian", "protagonista", "bajo_arco", "bajo_abre")
TRANSFORMACIONES = ("corrido", "tercera", "espejo")


def firma(s):
    """Lo que define el patrón de base de una secuencia: si cambia (otro clip, estilo,
    seed o largo), un cambio pensado para el patrón anterior ya no le corresponde."""
    return s.firma()


def transformar(patron, como, giro=None):
    """Un motivo que vuelve, cambiado: corrido en el tiempo, una tercera arriba o en espejo.
    `giro`: cuántos pasos se corre (por defecto un cuarto del patrón; el Goa clásico
    se corre un compás entero, así la frase empieza por la respuesta)."""
    nuevo = [dict(p) for p in patron]
    if como == "corrido":
        giro = giro or max(1, len(nuevo) // 4)
        nuevo = nuevo[-giro:] + nuevo[:-giro]
        for i, p in enumerate(nuevo):
            p.pop("fuente", None)  # los matices (densidad, acentos) siguen al lugar, no a la nota
    elif como == "tercera":
        for p in nuevo:
            p["grado"] = p["grado"] + 2
    else:  # espejo: los saltos hacia arriba van hacia abajo
        for p in nuevo:
            p["grado"] = -p["grado"]
    return nuevo


class Director:
    def __init__(self):
        self.reiniciar()

    def reiniciar(self):
        self.rotacion = []  # [(clave, índice, cambios)]: el cambio chico de los 4 compases
        self.efectos = []   # [(tipo, objetivo, extra)]
        self.memoria = {}   # índice de secuencia -> últimos patrones (uno por período)

    # --- Marcas en los motores (para no aplicar dos veces y poder deshacer) ---

    @staticmethod
    def _poner(obj, clave, cambios):
        marcas = obj.__dict__.setdefault("_director", {})
        if clave in marcas:
            return
        marcas[clave] = {k: getattr(obj, k) for k in cambios}
        for k, v in cambios.items():
            setattr(obj, k, v)

    @staticmethod
    def _sacar(obj, clave):
        marcas = obj.__dict__.get("_director", {})
        for k, v in marcas.pop(clave, {}).items():
            setattr(obj, k, v)

    @staticmethod
    def _poner_patron(s, clave, nuevo):
        if getattr(s, "_director_patron", None) is not None:
            return
        s._director_patron = (clave, s.patron)
        s.patron = nuevo

    @staticmethod
    def _sacar_patron(s):
        guardado = getattr(s, "_director_patron", None)
        if guardado is not None:
            s.patron = guardado[1]
            s._director_patron = None

    # --- Aplicar y deshacer ---

    def aplicar(self, motor):
        """Pone los cambios del período en los motores (también en los recién armados)."""
        self._aplicar_periodo(motor)
        for clave, i, cambios in self.rotacion:   # después del período: guarda lo que el período dejó
            if i < len(motor.secuencias):
                s = motor.secuencias[i]
                self._poner(s, clave, {k: f(s) for k, f in cambios.items()})

    def _quitar_rotacion(self, motor):
        for clave, i, _ in self.rotacion:
            if i < len(motor.secuencias):
                self._sacar(motor.secuencias[i], clave)
        self.rotacion = []

    def _elegir_rotacion(self, motor, compas, semilla):
        r = random.Random(f"director-rotacion:{semilla}:{compas}")
        suenan = [i for i, s in enumerate(motor.secuencias) if s.activa and s.patron]
        posibles = [i for i in suenan if not motor.secuencias[i].bloqueada
                    and getattr(motor.secuencias[i], "director", True)]
        if len(suenan) < 2 or not posibles or r.random() < 0.25:
            return []   # a veces no pasa nada (el oído también necesita que algo se quede)
        i = r.choice(posibles)
        if r.random() < 0.5:
            cambios = {"densidad": lambda s: 0.0}
            que = "calla"
        else:
            cambios = {"densidad": lambda s: round(s.densidad * 0.5, 3)}
            que = "aliviana"
        return [(("rotacion", que), i, cambios)]

    def _aplicar_periodo(self, motor):
        for tipo, objetivo, extra in self.efectos:
            clave = (tipo, objetivo)
            if tipo in ("hermana", "recuerdo"):
                if objetivo < len(motor.secuencias):
                    s = motor.secuencias[objetivo]
                    base, patron = extra
                    # Si en la fila entró otro clip (u otro estilo, seed o largo), el patrón
                    # preparado era del anterior: no se pega encima del nuevo.
                    if base == firma(s) and len(patron) == len(s.patron):
                        self._poner_patron(s, clave, patron)
            elif tipo == "octava":
                if objetivo < len(motor.secuencias):
                    s = motor.secuencias[objetivo]
                    self._poner(s, clave, {"octava": s.octava + 1})
            elif tipo == "roles":
                ll, re = motor.dialogo.llamada, motor.dialogo.respuesta
                a, b = (ll.salida, ll.canal, ll.octava), (re.salida, re.canal, re.octava)
                if "_director" in ll.__dict__ and clave in ll._director:
                    continue
                self._poner(ll, clave, dict(zip(("salida", "canal", "octava"), b)))
                self._poner(re, clave, dict(zip(("salida", "canal", "octava"), a)))
            elif tipo == "pads_guian":
                self._poner(motor.pads, clave, {"suenan": False})
            elif tipo == "bajo_arco":
                b = motor.bajo
                self._poner(b, clave, {"arco": 0.0 if b.arco > 0 else 0.6})
            elif tipo == "bajo_abre":
                b = motor.bajo
                self._poner(b, clave, {"filtro_min": min(127, b.filtro_min + 20), "filtro_max": min(127, b.filtro_max + 20)})
            elif tipo == "protagonista":
                for i, s in enumerate(motor.secuencias):
                    if f"sec{i}" != objetivo and not s.bloqueada and getattr(s, "director", True):
                        self._poner(s, clave, {"densidad": round(s.densidad * 0.6, 3)})
                if objetivo != "dialogo":
                    for v in (motor.dialogo.llamada, motor.dialogo.respuesta):
                        self._poner(v, clave, {"golpes": max(1, v.golpes - 1)})

    def quitar(self, motor):
        self._quitar_rotacion(motor)
        for tipo, objetivo, _ in self.efectos:
            clave = (tipo, objetivo)
            for s in motor.secuencias:
                self._sacar(s, clave)
                if tipo in ("hermana", "recuerdo"):
                    self._sacar_patron(s)
            for obj in (motor.pads, motor.dialogo.llamada, motor.dialogo.respuesta, motor.bajo):
                self._sacar(obj, clave)
        self.efectos = []

    # --- Cada compás ---

    def compas(self, motor, compas, variacion, periodo, semilla, un_cambio=False, rotacion=False):
        """Al inicio de cada compás. En el borde de un período cambia lo que hace; con
        `rotacion`, cada 4 compases cambia también el cambio chico."""
        borde_rot = compas > 0 and compas % 4 == 0
        if borde_rot or not rotacion:
            self._quitar_rotacion(motor)   # primero lo chico: así deshace sobre lo del período
        if compas <= 0 or compas % periodo:
            if rotacion and borde_rot:
                self.rotacion = self._elegir_rotacion(motor, compas, semilla)
            self.aplicar(motor)
            return
        self.quitar(motor)
        for i, s in enumerate(motor.secuencias):
            self.memoria.setdefault(i, deque(maxlen=4)).append(copy.deepcopy(s.patron))
        if variacion > 0:
            self.efectos = self._elegir(motor, random.Random(f"director:{semilla}:{compas}"), variacion, compas, un_cambio)
        if rotacion:
            self.rotacion = self._elegir_rotacion(motor, compas, semilla)
        self.aplicar(motor)

    def _elegir(self, motor, rng, variacion, compas, un_cambio=False):
        secs = [i for i, s in enumerate(motor.secuencias) if s.activa]
        dialogo = motor.dialogo.activo and motor.dialogo.modo == "motor"
        otros = len(secs) + (1 if dialogo else 0) + (1 if motor.bajo.activo else 0)
        posibles = []
        for i in secs:
            s = motor.secuencias[i]
            if s.bloqueada or not getattr(s, "director", True):
                continue  # congelada o fuera del director: no la toca
            posibles.append(("hermana", i))
            viejos = [p for p in list(self.memoria.get(i, []))[:-1] if len(p) == len(s.patron) and p != s.patron]
            if viejos:
                posibles.append(("recuerdo", i))
            if s.octava < 2:
                posibles.append(("octava", i))
        if dialogo:
            posibles.append(("roles", None))
        if motor.pads.activo and motor.pads.suenan and otros >= 2 and getattr(motor.pads, "director", False):
            posibles.append(("pads_guian", None))
        candidatos = [f"sec{i}" for i in secs] + (["dialogo"] if dialogo else [])
        if len(candidatos) >= 2:
            posibles.append(("protagonista", None))
        if un_cambio and motor.bajo.activo and motor.bajo.estilo not in ("sub", "dub"):
            posibles.append(("bajo_arco", None))
            if motor.bajo.filtro:
                posibles.append(("bajo_abre", None))
        cuantos = (1 if rng.random() < variacion else 0) + (1 if rng.random() < variacion - 0.5 else 0)
        if un_cambio:
            cuantos = min(cuantos, 1)  # una sola cosa por período
        efectos = []
        for _ in range(cuantos):
            libres = [p for p in posibles if p[1] is None or all(e[1] != p[1] for e in efectos)]
            libres = [p for p in libres if all(e[0] != p[0] for e in efectos)]
            if not libres:
                break
            tipo, objetivo = rng.choice(libres)
            extra = None
            if tipo == "hermana":
                s = motor.secuencias[objetivo]
                if s.estilo in generador.FRASEADOS:  # sin tocar la raíz y con todas las repeticiones iguales
                    hermana = generador.mutar_clasico(s.patron, f"{s.seed}~hermana", compas, 0.6)
                else:
                    hermana = generador.mutar(s.patron, f"{s.seed}~hermana", compas, 0.2, s.pedal)
                extra = (firma(s), hermana)
            elif tipo == "recuerdo":
                s = motor.secuencias[objetivo]
                viejos = [p for p in list(self.memoria[objetivo])[:-1] if len(p) == len(s.patron) and p != s.patron]
                # En el Goa clásico el espejo lleva el ciclo dos octavas abajo: solo corrido o tercera.
                formas = TRANSFORMACIONES[:2] if s.estilo in generador.FRASEADOS else TRANSFORMACIONES
                extra = (firma(s), transformar(viejos[0], rng.choice(formas), 16 if s.estilo in generador.FRASEADOS else None))
            elif tipo == "protagonista":
                objetivo = rng.choice(candidatos)
            efectos.append((tipo, objetivo, extra))
        return efectos

    def descripcion(self, motor):
        textos = []
        for (_, que), i, _ in self.rotacion:
            if i < len(motor.secuencias):
                textos.append(f"{motor.secuencias[i].nombre}: se {que} 4 compases")
        nombre = lambda i: motor.secuencias[i].nombre if i < len(motor.secuencias) else "?"  # noqa: E731
        for tipo, objetivo, _ in self.efectos:
            if tipo == "hermana":
                textos.append(f"{nombre(objetivo)}: variante hermana")
            elif tipo == "recuerdo":
                textos.append(f"{nombre(objetivo)}: vuelve un motivo")
            elif tipo == "octava":
                textos.append(f"{nombre(objetivo)}: una octava arriba")
            elif tipo == "roles":
                textos.append("Diálogo: cambian de sinte")
            elif tipo == "pads_guian":
                textos.append("Pads: solo guían")
            elif tipo == "bajo_arco":
                textos.append("Bajo: " + ("deja de arquear" if motor.bajo.arco == 0 else "arquea"))
            elif tipo == "bajo_abre":
                textos.append("Bajo: se abre el filtro")
            elif tipo == "protagonista":
                textos.append("Adelante: " + ("diálogo" if objetivo == "dialogo" else nombre(int(objetivo[3:]))))
        return textos
