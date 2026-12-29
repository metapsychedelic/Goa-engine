"""Densidad = sacar notas (0.304.0, regla del usuario). Al 100 % suena la línea completa; al bajarla se van notas
sueltas, repartidas por toda la frase. Nunca dibuja un ritmo de silencios: no calla el mismo lugar compás tras compás,
no junta huecos mientras haya otra nota que sacar, y no vacía tiempos enteros. (De la 0.280 a la 0.302 callaba grupos.)

«Silencios», en los bajos, es otra cosa y se pide aparte: calla tiempos completos (`cortes_grupos`)."""

from functools import lru_cache

from .azar import azar

PASOS = 128                      # la frase de 8 compases


def raleo(notas, seed, total=PASOS):
    """{paso: número 0-1} para las `notas` [(paso, cede)]: suena si la densidad supera el número. Quedan repartidos
    parejo, así la densidad es la parte de las notas que suena, y subirla solo agrega.
    `cede` (0-1): lo que el estilo puede perder primero (los rellenos)."""
    return dict(_raleo(tuple(sorted(dict(notas).items())), seed, total))


@lru_cache(maxsize=256)
def _raleo(notas, seed, total):
    pasos, n = [k for k, _ in notas], len(notas)
    primeras = {}                # la primera nota de cada compás es el piso: se va al final
    for i, k in enumerate(pasos):
        if k % 16 < 4:
            primeras.setdefault(k // 16, i)
    piso = set(primeras.values())
    fuera, por_lugar, por_compas, sale = [False] * n, {}, {}, []
    suerte = [1.2 * azar(f"{seed}:raleo:{k}") - 2 * cede for k, cede in notas]

    def costo(i):
        a = b = 1
        while a < n and fuera[(i - a) % n]:
            a += 1
        while b < n and fuera[(i + b) % n]:
            b += 1
        juntas = a + b - 1                                          # cuántas notas seguidas faltarían
        hueco = (pasos[(i + b) % n] - pasos[(i - a) % n]) % total or total
        c, lugar = divmod(pasos[i], 16)
        alterna = juntas == 1 and n > 4 and fuera[(i - 2) % n] + fuera[(i + 2) % n]     # una sí, una no: también es un ritmo
        return (0.9 * (juntas - 1) ** 2 + 0.7 * alterna + 3 * max(0, hueco - 5)     # ni huecos juntos ni más de un tiempo de aire
                + 0.9 * por_lugar.get(lugar, 0)                     # ni el mismo lugar en todos los compases
                + 0.35 * por_lugar.get((c, lugar % 4), 0)           # ni el mismo lugar en cada tiempo del compás
                + 0.5 * por_compas.get(c, 0) + suerte[i])
    for grupo in ([i for i in range(n) if i not in piso], sorted(piso)):
        while grupo:
            i = min(grupo, key=costo)
            grupo.remove(i)
            c, lugar = divmod(pasos[i], 16)
            fuera[i] = True
            por_lugar[lugar] = por_lugar.get(lugar, 0) + 1
            por_lugar[(c, lugar % 4)] = por_lugar.get((c, lugar % 4), 0) + 1
            por_compas[c] = por_compas.get(c, 0) + 1
            sale.append(pasos[i])
    return tuple((k, (n - x - 0.5) / n) for x, k in enumerate(sale))


# --- «Silencios» de los bajos: tiempos completos, solo si el usuario los pide ---
# Nunca dos tiempos seguidos mientras quede otro por callar: medio compás vacío suena a falla (regla del usuario).

def cortes_grupos(notas, seed):
    """Como `raleo`, pero todas las notas de un mismo tiempo (4 pasos) comparten número: se van juntas."""
    impar = azar(f"{seed}:grupo:impar") < 0.5                    # respira en la pregunta o en la respuesta
    favorito = 1 if azar(f"{seed}:grupo:favorito") < 0.5 else 3  # el tiempo donde esta seed suele respirar: el 2 o el 4
    peso, cuantas = {}, {}
    for k, _cede in notas:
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
    """Qué parte de las notas deja «Silencios»: cada seed respira más o menos."""
    return 1 - max(0.0, min(1.0, aires)) * (0.2 + 0.3 * azar(f"{seed}:grupo:cuanto"))
