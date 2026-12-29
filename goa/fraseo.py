"""Densidad como fraseo (0.280.0): al 100 % suena la línea completa; al bajarla no caen notas sueltas,
se abren aires. Cada compás tiene uno o dos grupos de notas que se vacían desde su final, así lo que
queda siempre son frases seguidas, y ningún silencio pasa de un tiempo mientras se pueda:

  90 %  respiros cortos al final de algunas frases
  75 %  pregunta y respuesta: un compás más lleno y otro que respira
  50 %  frases cortas con un tiempo de aire entre medio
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
    orden = _sin_medios_compases(sorted(peso, key=lambda k: (-peso[k], -k)))
    return {k: (len(orden) - n - 0.5) / len(orden) for n, k in enumerate(orden)}


HUECO = 4                        # pasos: un tiempo


def _sin_medios_compases(orden):
    """En qué orden se van las notas al bajar la densidad, siguiendo `orden` pero sin abrir más de un tiempo de silencio
    mientras quede otra que sacar: medio compás vacío suena a falla (regla del usuario). Cuando ya no se puede, el hueco
    permitido crece de a un paso. El uno de cada compás se va al final."""
    quedan, sale, maximo = set(orden), [], HUECO
    faltan = [k for k in orden if k % 16]

    def hueco(k):
        a = next(d for d in range(1, PASOS + 1) if (k - d) % PASOS in quedan)
        b = next(d for d in range(1, PASOS + 1) if (k + d) % PASOS in quedan)
        return a + b - 1
    while faltan:
        k = next((k for k in faltan if hueco(k) <= maximo), None)
        if k is None:
            maximo += 1
            continue
        faltan.remove(k)
        quedan.discard(k)
        sale.append(k)
    return sale + [k for k in orden if k % 16 == 0]


# --- Aires por grupos enteros: los bajos y las figuras de célula fija ---
# Un Goa 90 es su grupo de tres; un rolling de bajo, sus tres notas entre bombos. Quitarles una nota rompe
# la célula, así que aquí calla el tiempo completo, y solo si el usuario baja la densidad o sube «Silencios».
# Nunca dos tiempos seguidos mientras quede otro por callar: medio compás vacío suena a falla (regla del usuario).

def cortes_grupos(notas, seed):
    """Como `cortes`, pero todas las notas de un mismo tiempo (4 pasos) comparten número: se van juntas."""
    impar = azar(f"{seed}:grupo:impar") < 0.5                    # respira en la pregunta o en la respuesta
    favorito = 1 if azar(f"{seed}:grupo:favorito") < 0.5 else 3  # el tiempo donde esta seed suele respirar: el 2 o el 4
    peso, cuantas = {}, {}
    for k, cede in notas:
        c, t = k // 16, k % 16 // 4
        cuantas[(c, t)] = cuantas.get((c, t), 0) + 1
        vuelta = c % 4 if c < 4 or azar(f"{seed}:grupo:cambia:{c}") < 0.65 else c
        # Primero calla el 2 o el 4 de cada compás, después el otro (nunca pegados); el 3 y el 1 aguantan hasta el final.
        primero = favorito if azar(f"{seed}:grupo:{vuelta}") < 0.6 else 4 - favorito
        orden = 3 if t == primero else 2 if t in (1, 3) else 1 if t else 0
        peso[(c, t)] = 2 * orden + 0.6 * ((vuelta % 2 == 1) == impar) + 1.3 * azar(f"{seed}:grupo:{vuelta}:{t}")
    total, llevo, valor = sum(cuantas.values()), 0, {}
    for g in sorted(peso, key=lambda g: (peso[g], g)):
        valor[g] = (llevo + cuantas[g] / 2) / total
        llevo += cuantas[g]
    return {k: valor[(k // 16, k % 16 // 4)] for k, _ in notas}


def suena_parte(seed, aires):
    """Qué parte de las notas deja la seed con la densidad al 100 %: cada una respira más o menos."""
    return 1 - max(0.0, min(1.0, aires)) * (0.2 + 0.3 * azar(f"{seed}:grupo:cuanto"))
