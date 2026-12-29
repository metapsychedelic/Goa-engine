"""Cómo sigue cada voz la armonía al sonar en «Una pantalla»: lo que en la app hacía el motor en vivo.

Las secuencias se componen en la tónica y se llevan a cada acorde al tocar. Llevarlas en bloque no basta: la app además
las apoyaba en el acorde, las conducía al que viene, en el viaje daba a cada una su papel y al cambiar de tonalidad
pasaba por un acorde común y volvía a empezar la progresión. Aquí está eso, nota por nota y sin tocar los clips.

- `cuentas`: por compás, en qué compás de su progresión va. Un clip de Tónica en modo «cambia» la hace partir en la i
  en cada tónica (o escala) nueva y, si tiene `puente`, el compás anterior va a un acorde que es de las dos (`armonia.puente`).
- `sobre_acorde`: fuera de la i, los tiempos fuertes van a una nota del acorde y las corcheas no chocan a medio tono; la
  última nota antes de un cambio lleva al acorde que viene. Sobre la i el riff suena tal cual.
- `voz_de_viaje`: papel, a quién sigue, desfase y movimiento contrario de cada secuencia (`conjunto.Viaje`).
"""
import functools

from . import armonia, conjunto

COMPAS, PASO = 96, 6


@functools.lru_cache(maxsize=256)
def viaje_de(viaje, cada, forma, voces):
    return conjunto.Viaje({"viaje": viaje, "viaje_cada": cada, "viaje_pads": forma, "voces": voces})


def cuentas(bloques, casas):
    """[(k, puente)] por compás: `k`, los compases que lleva su progresión; `puente`: True si va al acorde común."""
    def estado(c):
        x = casas[c] if c < len(casas) else None
        return (x[1], x[2]) if x and x[0]["modo"] == "cambia" else (0, "")
    res, origen, previo, k = [], None, None, 0
    for c, b in enumerate(bloques):
        if b is not previo:
            previo, k, origen = b, 0, None if estado(c) == (estado(c - 1) if c else (0, "")) else c
        elif c and estado(c) != estado(c - 1):
            origen = c
        ini = origen if origen is not None else None
        lleva = 0 if b is None else c - ini if ini is not None else k + b.get("fase", 0)
        cambia = c + 1 < len(bloques) and b is not None and bloques[c + 1] is not None and estado(c + 1) != estado(c)
        quien = [x[0] for x in (casas[c] if c < len(casas) else None, casas[c + 1] if c + 1 < len(casas) else None) if x and x[0]["modo"] == "cambia"]
        if cambia and estado(c + 1)[1] == estado(c)[1] and (estado(c + 1)[0] - estado(c)[0]) % 12 == 0:
            cambia = False                                   # la misma tonalidad en otra octava: no hay de dónde a dónde pasar
        firme = c > 1 and estado(c - 2) == estado(c - 1) == estado(c)   # una tónica de 1 o 2 compases no alcanza: primero se afirma
        res.append((lleva, bool(cambia and firme and any(x.get("puente", True) for x in quien))))
        k += 1
    return res


@functools.lru_cache(maxsize=1024)
def grado_puente(vieja, nueva):
    """El grado, en la tonalidad nueva, del acorde común con la vieja (o su v). Las dos son `Tonalidad`."""
    r = armonia.puente(vieja, nueva, 48 + nueva.tonica, 16).raiz
    return nueva.intervalos.index((r - nueva.tonica) % 12)


@functools.lru_cache(maxsize=4096)
def acorde(ton, g):
    """(raíz, clases) del acorde del grado `g`."""
    r = ton.nota(48 + ton.tonica, g, "escala")
    return r, frozenset(ton.nota(r, k, "escala") % 12 for k in (0, 2, 4))


def _a_la_escala(nota, ton, clases, raiz_bajo, fuerte):
    return conjunto.sin_choque(nota, clases, ton, raiz_bajo, fuerte)


def sobre_acorde(nota, t, ton, g, pega=0.0, azar=1.0):
    """La nota apoyada en el acorde del grado `g`. `pega`: cuántas de las débiles van también a una nota del acorde."""
    raiz, clases = acorde(ton, g)
    if t % 24 == 0 or azar < pega:
        return armonia.nota_del_acorde(nota, clases)
    return _a_la_escala(nota, ton, clases, raiz, False) if t % 12 == 0 else nota


def hacia(nota, ton, g):
    """La última nota antes del cambio: si ya es del acorde que viene se queda; si no, un paso de escala junto a él."""
    meta = armonia.nota_del_acorde(nota, acorde(ton, g)[1])
    if meta == nota:
        return nota
    return ton.nota(meta, 1 if nota > meta else -1, "escala")


def contraria(nota, ton):
    """El motivo al revés alrededor de la tónica más cercana por abajo: lo que subía baja."""
    base = nota - (nota - ton.tonica) % 12
    if (nota - base) not in ton.intervalos:
        return nota
    return ton.nota(base, -ton.intervalos.index(nota - base), "escala")


def voz_de_viaje(b, voz, paso, ton):
    """(grado al que se lleva el motivo, ¿al revés?) de la secuencia número `voz` en `paso` (desde que partió el viaje)."""
    v = viaje_de(b["viaje"], b["cada"], b["forma"], b.get("voces", ""))
    x = v.voz(voz)
    g, ancla = v.grado_voz(max(paso, x.desfase), 0, voz, ton)
    if not ancla:
        n = len(ton.intervalos)
        g = (g % n - n if g % n > n // 2 else g % n) + conjunto.PAPELES[x.papel]
    return g, x.contrario


def sin_choque_viaje(nota, b, paso, ton):
    """En las corcheas: a medio tono del pad o del bajo del viaje, va a la nota de la escala más cercana que no choca."""
    if paso % 2:
        return nota
    v = viaje_de(b["viaje"], b["cada"], b["forma"], b.get("voces", ""))
    bajo = ton.nota(36 + ton.tonica, v.grado(paso), "escala")
    base = 36 + ton.tonica if v.pads == "drone" else bajo
    return conjunto.sin_choque(nota, conjunto.estables(ton, base, v.forma) | {bajo % 12}, ton, bajo, fuerte=paso % 4 == 0)
