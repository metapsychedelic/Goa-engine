"""Densidad como fraseo (0.280.0): al 100 % suena la línea completa; al bajarla no caen notas sueltas,
se abren aires. Cada compás tiene uno o dos grupos de notas que se vacían desde su final, así lo que
queda siempre son frases seguidas:

  90 %  respiros cortos al final de algunas frases
  75 %  pregunta y respuesta: un compás más lleno y otro que deja espacio
  50 %  frases cortas con silencios largos entre medio
  30 %  solo motivos

La frase dura 8 compases. `vida` («Vida de la frase», 0-1) dice cuánto cambia el dibujo de un compás a
otro; en 0 todos los compases respiran igual."""

from .azar import azar

PASOS = 128                      # la frase de 8 compases
GRUPOS = (((0, 16),), ((0, 16),), ((0, 8), (8, 8)), ((0, 6), (6, 10)), ((0, 10), (10, 6)), ((0, 12), (12, 4)))
# Quién pregunta (más lleno, negativo) y quién contesta (deja espacio, positivo).
ROLES = ((-1, 1, -1, 1, -1, 1, -1, 1), (-1, -0.4, -0.6, 1, -1, 0.2, -0.6, 1), (-0.6, 0.8, -1, 0.4, -0.6, 0.8, -1, 1),
         (-1, 0.5, 0.5, -0.4, -1, 0.5, 0.2, 1), (0.6, -1, 0.8, -0.6, 0.6, -1, 1, -0.6))
ENTRADAS = (0, 0, 0, 0, 2, 3, 4)   # en qué paso parte la frase del compás (después del uno)


def cortes(notas, seed, vida):
    """{paso 0-127: número 0-1} para las `notas` [(paso, cede)]: suena si la densidad supera el número.
    Quedan repartidos parejo, así la densidad es la parte de las notas que suena, y subirla solo agrega.
    `cede` (0-1): lo que el estilo puede perder primero (los rellenos)."""
    m = min(1.0, max(0.0, 1.5 * vida))

    def saca(lista, clave):
        return lista[int(azar(f"{seed}:aire:{clave}") * len(lista))]
    roles = saca(ROLES, "roles")
    peso = {}
    for k, cede in notas:
        c, paso = divmod(k, 16)
        quien = c if azar(f"{seed}:aire:propio:{c}") < m else "base"
        grupos, entrada = saca(GRUPOS, f"grupos:{quien}"), saca(ENTRADAS, f"entrada:{quien}")
        lugar = paso - entrada
        x = 0.42             # antes de la entrada: aguantan hasta media densidad (si no, quedaba un hueco suelto tras el uno)
        for g, (desde, largo) in enumerate(grupos):
            if desde <= lugar < desde + largo:
                x = (lugar - desde + 0.5) / largo + (0.12 if g else 0)
        x += 0.24 * m * roles[c] + 0.9 * cede + 0.04 * azar(f"{seed}:aire:{quien}:{paso}")
        peso[k] = min(x, 0.12 + 0.02 * x) if paso == 0 else x      # el uno es el piso: se va al final
    orden = sorted(peso, key=lambda k: (peso[k], k))
    return {k: (n + 0.5) / len(orden) for n, k in enumerate(orden)}


# --- Aires por grupos enteros: los bajos y las figuras de célula fija ---
# Un Goa 90 es su grupo de tres; un rolling de bajo, sus tres notas entre bombos. Quitarles una nota rompe
# la célula, así que aquí calla el tiempo completo. Dónde calla lo pone la seed: una vuelta de 4 compases que
# se repite (el ritmo de esa seed) y cambia un poco en la segunda. Sin esto todas las seeds tenían el mismo ritmo.

def cortes_grupos(notas, seed):
    """Como `cortes`, pero todas las notas de un mismo tiempo (4 pasos) comparten número: se van juntas."""
    favorito = 1 + int(azar(f"{seed}:grupo:favorito") * 3)       # el tiempo donde esta seed suele respirar
    juntos = azar(f"{seed}:grupo:juntos") < 0.5                  # medio compás de aire, o tiempos sueltos
    impar = azar(f"{seed}:grupo:impar") < 0.5                    # respira en la pregunta o en la respuesta
    peso, cuantas = {}, {}
    for k, cede in notas:
        c, t = k // 16, k % 16 // 4
        cuantas[(c, t)] = cuantas.get((c, t), 0) + 1
        vuelta = c % 4 if c < 4 or azar(f"{seed}:grupo:cambia:{c}") < 0.65 else c
        x = azar(f"{seed}:grupo:{vuelta}:{t}")
        if (vuelta % 2 == 1) == impar:
            x += 0.35 if t == favorito else 0.25 if juntos and t == favorito + 1 else 0
        peso[(c, t)] = x - (2 if t == 0 else 0)                  # el tiempo 1 es el piso: se va al final
    total, llevo, valor = sum(cuantas.values()), 0, {}
    for g in sorted(peso, key=lambda g: (peso[g], g)):
        valor[g] = (llevo + cuantas[g] / 2) / total
        llevo += cuantas[g]
    return {k: valor[(k // 16, k % 16 // 4)] for k, _ in notas}


def suena_parte(seed, aires):
    """Qué parte de las notas deja la seed con la densidad al 100 %: cada una respira más o menos."""
    return 1 - max(0.0, min(1.0, aires)) * (0.2 + 0.3 * azar(f"{seed}:grupo:cuanto"))
