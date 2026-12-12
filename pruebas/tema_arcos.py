"""Yantra 2: el tema por arcos, la anti-repetición y las entradas con apoyo de la MC-101.

  python3 -m pruebas.tema_arcos            desde la carpeta goa-engine
"""
import copy
import json

from goa import arcos, forma, formacion
from goa.config import normalizar
from goa.motor import Motor

from .dialogo import ok
from .huella_sonora import ejemplo

TIPOS16 = ["intro", "intro_bombo", "groove", "groove", "build", "break", "rise", "climax", "bajada",
           "groove", "build", "break", "rise", "climax", "climax", "outro"]


def tema():
    cfg = normalizar(ejemplo(True))
    cfg["parte"] = [{"nombre": f"P{i + 1} {t}", "compases": 8 if t == "rise" else 16, "escena": -1, "energia": 0.5,
                     "energia_fin": 0.5, "entrada": "suave", "tipo": t} for i, t in enumerate(TIPOS16)]
    for s in cfg["secuencia"][:3]:
        s["activa"] = True
    cfg["bajo"]["activo"] = True
    return normalizar(cfg)


def suena(c, rol, roles):
    for mid, r in roles.items():
        if r == rol:
            return c["secuencia"][int(mid[3:])]["activa"] if mid.startswith("sec") else c[mid]["activo"]
    return None


if __name__ == "__main__":
    todo = True
    base = tema()
    print("Arcos")
    ts = arcos.tipos(base["parte"])
    lista = arcos.arcos(ts)
    todo &= ok(len(lista) == 2 and lista[0][-1] == 8 and lista[1][-1] == 15, f"dos arcos: {lista}")
    motores = arcos.motores_activos(base)
    cfg, roles, nombre, _, _ = formacion.armar(base, "ARCO-1", motores)
    plan, _, _ = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", semitono=True)
    todo &= ok(len(plan) == 16 and all(c is not None for c, _ in plan), f"{nombre}: una configuración por parte")
    brk = plan[5][0]
    todo &= ok(not suena(brk, "bajo", roles) and (suena(brk, "pulso", roles) in (None, False)), "el break va sin bajo ni pulso")
    cl = plan[7][0]
    todo &= ok(all(suena(cl, r, roles) in (True, None) for r in set(roles.values()) if r != "pads"), "en el clímax suenan todos")
    todo &= ok(plan[2][0]["secuencia"] != plan[10][0]["secuencia"], "el 2.º arco no repite al 1.º (otro orden y relevo)")
    t13, t14 = plan[13][0]["musica"]["tonica"], plan[14][0]["musica"]["tonica"]
    todo &= ok(t13 != t14, f"el último clímax sube un semitono ({t13} → {t14})")
    todo &= ok(all(s["swing"] == 0 and not s["tresillo"] for c, _ in plan for s in c["secuencia"] if s.get("activa")), "todo en la rejilla")
    sin = arcos.evolucion_arcos(cfg, roles, base["parte"], "ARCO-1", semitono=False)[0]
    todo &= ok(sin[14][0]["musica"]["tonica"] == t13, "sin semitono, el tono no cambia")

    cuantas = lambda c: sum(1 for m in roles if suena(c, roles[m], roles))
    def voces(c):
        return {m for m in roles if (c["secuencia"][int(m[3:])]["activa"] if m.startswith("sec") else c[m]["activo"])}
    n = [len(voces(c)) for c, _ in plan]
    todo &= ok(n[0] < n[2] < n[7] and n[5] < n[4], f"las voces entran y salen: {n}")
    todo &= ok("bajo" not in voces(plan[0][0]) and "bajo" not in voces(plan[6][0]) and "bajo" in voces(plan[7][0]), "sin bajo en la intro ni en el rise; vuelve en el clímax")
    todo &= ok(n[15] < n[14] and n[8] < n[7], "la bajada y el outro sacan voces")
    for clave in formacion.FORMACIONES:
        _, _, nom, _, _ = formacion.armar(base, "ARCO-1", motores, clave)
        todo &= ok(nom == formacion.FORMACIONES[clave]["nombre"], f"estilo elegido: {nom}")
    print("\nAnti-repetición")
    c2 = copy.deepcopy(base)
    c2["escena"] = [forma.escena_de(c, f"E{j}") for j, (c, _) in enumerate(plan)]
    for j, p in enumerate(c2["parte"]):
        p["escena"] = j
    c2["escena"][10] = dict(c2["escena"][3])   # la parte 11 igual a la 4
    par = arcos.parecidas(c2)
    todo &= ok(any(a == 3 and b == 10 for a, b, _ in par), f"detecta las partes 4 y 11 iguales ({par[:4]})")
    cfg11 = forma.mezclar(c2, c2["escena"][10])
    nueva, texto = arcos.variar(cfg11, "V1")
    h0, h1 = arcos.huella(forma.foto(cfg11)), arcos.huella(forma.foto(nueva))
    todo &= ok(h0 != h1 and len(h0 & h1) / len(h0 | h1) < 0.88, f"variar la aleja: {texto}")

    print("\nEntradas con apoyo (kit de la MC-101)")
    c3 = copy.deepcopy(base)
    c3["kit"]["activo"] = True
    c3["cancion"]["activa"] = True
    c3["parte"][7]["apoyo"] = "redoble_crash"   # clímax
    c3["parte"][5]["apoyo"] = "reverso"         # break
    c3["parte"][1]["apoyo"] = "auto"
    c3 = normalizar(c3)
    m = Motor(c3, lambda *a: None)
    m.conductor.cancion = {"origen": 0, "lanzada": None, "loop": None}
    inicio = lambda k: forma.inicio_parte(c3["parte"], k) * 16
    pedidos = {p: m._apoyos_pedidos(p) for p in range(inicio(8))}
    ini7 = inicio(7)
    todo &= ok([k for k, _ in pedidos[ini7]] == ["nota_crash"], "crash en el uno del clímax")
    red = [p for p in range(ini7 - 4, ini7) if any(k == "nota_redoble" for k, _ in pedidos[p])]
    fuerzas = [x for p in red for k, x in pedidos[p] if k == "nota_redoble"]
    todo &= ok(red == list(range(ini7 - 4, ini7)) and fuerzas == sorted(fuerzas), "redoble en los 4 pasos de antes, creciendo")
    rev = [p for p, v in pedidos.items() if any(k == "nota_reverso" for k, _ in v)]
    todo &= ok(rev == [inicio(5) - 16], "el crash al revés empieza 16 pasos antes del break")
    todo &= ok([k for k, _ in pedidos[inicio(1)]] == ["nota_crash"], "auto: crash al entrar")
    salidas = []
    m.enviar = lambda *a: salidas.append(a)
    m._paso_apoyo(ini7)
    todo &= ok(salidas and salidas[0][1] == "note_on" and salidas[0][2] == c3["kit"]["canal"] - 1 and salidas[0][3] == c3["kit"]["nota_crash"],
               "manda la nota del crash por el canal del kit")
    c4 = copy.deepcopy(c3); c4["kit"]["activo"] = False
    m4 = Motor(normalizar(c4), lambda *a: None); m4.conductor.cancion = {"origen": 0, "lanzada": None, "loop": None}
    todo &= ok(not any(m4._apoyos_pedidos(p) for p in range(inicio(8))), "con el kit apagado no suena nada (huella intacta)")
    print("\nTODO BIEN" if todo else "\nHAY FALLAS")
