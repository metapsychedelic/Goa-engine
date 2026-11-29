"""Déjà vu: repetir lo que ya sonó o sacar material nuevo (idea de Marbles, Mutable Instruments).

Cada ciclo (un compás, una vuelta del patrón o de la progresión, según el motor) toca una
variante, que se identifica con un número. La variante 0 es el material de siempre; un número
nuevo es material nuevo (cada motor sabe cómo variar el suyo, siempre repetible con la seed).

La perilla, como en Marbles:
- 0 % ........ cada ciclo es nuevo (nunca repite).
- hasta 50 % . cada vez más seguido repite lo que sonó hace `largo` ciclos (un loop que se
               va renovando de a poco).
- 50 % ....... loop fijo de `largo` ciclos: lo mismo una y otra vez.
- sobre 50 % . sigue en el loop, pero salta cada vez más seguido a otro ciclo del loop
               (las mismas ideas, en otro orden).

Todo es determinista: la misma seed y la misma perilla dan la misma historia, aunque se
pida un ciclo cualquiera (se calcula desde el principio y se guarda en caché).
"""

from .azar import azar as azar_fijo

LARGO_MAX = 16


class DejaVu:
    def __init__(self, seed, valor=0.5, largo=4):
        self.seed = str(seed)
        self.valor = max(0.0, min(1.0, float(valor)))
        self.largo = max(1, min(LARGO_MAX, int(largo)))
        self._ids = []

    def firma(self):
        return (self.seed, self.valor, self.largo)

    def _decidir(self, n):
        if n < self.largo:
            # El primer loop: el material de siempre y después variantes nuevas; desde
            # ahí se empieza a repetir (o no, según la perilla).
            return n
        v = self.valor
        p = (2 * v - 1) ** 2
        r = azar_fijo(f"{self.seed}:dejavu:{v}:{self.largo}:{n}")
        if v < 0.5:
            return n if r < p else self._ids[n - self.largo]
        if v > 0.5 and r < p:
            atras = 1 + int(azar_fijo(f"{self.seed}:dejavu-salto:{v}:{self.largo}:{n}") * self.largo)
            return self._ids[n - atras]
        return self._ids[n - self.largo]

    def variante(self, n):
        """El número de variante que toca el ciclo n (0 = el material de siempre)."""
        if n < 0:
            return 0
        while len(self._ids) <= n:
            self._ids.append(self._decidir(len(self._ids)))
        return self._ids[n]


def de_config(cfg, seed):
    """El Déjà vu de una sección de la config, o None si está apagado."""
    if not cfg.get("dejavu", False):
        return None
    return DejaVu(seed, cfg.get("dejavu_valor", 0.5), cfg.get("dejavu_largo", 4))
