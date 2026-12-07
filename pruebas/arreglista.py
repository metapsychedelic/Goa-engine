"""Prueba lo de 0.162: «Desde un clip» (molde de la seed), carriles de registro por estilo en la
Relación, rotación del director cada 4 compases, respiro en la forma y los géneros nuevos.

  python3 -m pruebas.arreglista            desde la carpeta goa-engine
"""

import json

from goa import generos, roll_seed, vinculo
from goa.config import normalizar
from goa.motor import Motor
from goa.pads import PROGRESIONES

from .cancion import armar as armar_cancion
from .dialogo import base, ok


MOLDE = {"largo": 16, "notas": [
    {"p": 0, "g": 0, "l": 2}, {"p": 3, "g": 2, "l": 1, "art": "A"}, {"p": 6, "g": 3, "l": 3},
    {"p": 10, "g": 2, "l": 1, "art": "S"}, {"p": 12, "g": 4, "l": 2}, {"p": 14, "g": 2, "l": 1}]}


def prueba_molde():
    todo = True
    print("«Desde un clip»: la seed respeta el ritmo del molde y solo cambia alturas")
    ritmo = [(n["p"], n["l"], n.get("art")) for n in MOLDE["notas"]]
    vistas = set()
    for s in range(30):
        r = roll_seed.desde_molde(MOLDE, f"S{s}")
        todo &= ok([(n["p"], n["l"], n.get("art")) for n in r["notas"]] == ritmo, f"seed S{s}: mismo ritmo, largos y articulación") if s < 3 else True
        if [(n["p"], n["l"], n.get("art")) for n in r["notas"]] != ritmo:
            todo &= ok(False, f"seed S{s} cambió el ritmo")
        gs = [n["g"] for n in r["notas"]]
        if not all(-2 <= g <= 6 for g in gs):
            todo &= ok(False, f"seed S{s} se sale del rango del molde ± 2 grados ({gs})")
        vistas.add(tuple(gs))
    todo &= ok(len(vistas) >= 12, f"las seeds dan alturas distintas ({len(vistas)} de 30)")
    todo &= ok(roll_seed.desde_molde(MOLDE, "X") == roll_seed.desde_molde(MOLDE, "X"), "la misma seed da lo mismo")

    cfg = normalizar(base())
    sec = dict(cfg["secuencia"][0], estilo="roll", roll_seed=True, seed="A-1", roll_molde=json.dumps(MOLDE))
    out, _ = roll_seed.generar(sec, "A-1")
    todo &= ok([(n["p"], n["l"]) for n in out["notas"]] == [(n["p"], n["l"]) for n in MOLDE["notas"]],
               "generar con molde: el patrón escrito tiene el ritmo del molde")
    sec2 = dict(sec, roll_molde="")
    out2, _ = roll_seed.generar(sec2, "A-1")
    todo &= ok([(n["p"], n["l"]) for n in out2["notas"]] != [(n["p"], n["l"]) for n in MOLDE["notas"]],
               "sin molde, la seed escribe todo (lo de siempre)")
    c2 = normalizar(dict(cfg, secuencia=[dict(sec, roll_gen="")] + cfg["secuencia"][1:]))
    escrito = json.loads(c2["secuencia"][0]["roll"])
    todo &= ok([n["p"] for n in escrito["notas"]] == [n["p"] for n in MOLDE["notas"]],
               "al normalizar (seed nueva) se vuelve a escribir sobre el molde")
    return todo


CLIP = {"id": "c1", "n": "Lead psy 1", "pk": "Kit", "tipo": "melodia", "tags": [], "tonica": "F", "escala": "frigio",
        "compases": 8, "voces": {"alta": [[k * 4 + 2, 2, (k % 3), 1, 0, 90 + (k % 2) * 20] for k in range(32)]}}


def prueba_molde_biblioteca():
    todo = True
    print("\nMolde desde la biblioteca de MIDIs")
    m = roll_seed.molde_de_clip(CLIP, "alta", 2, 4)
    todo &= ok(m["largo"] == 64 and len(m["notas"]) == 16, "4 compases desde el compás 3: 16 notas en 64 pasos")
    todo &= ok(m["notas"][0] == {"p": 2, "g": 9, "l": 2, "v": 90} and m["notas"][1].get("art") == "A",
               "paso, grado con su octava, largo y fuerza del MIDI; las más fuertes con acento")
    corto = dict(CLIP, compases=1)
    todo &= ok(roll_seed.molde_de_clip(corto, "alta", 5, 4)["largo"] == 16, "un clip de 1 compás: 1 compás")
    from goa import anclas
    con = dict(normalizar(base())["secuencia"][0], roll_molde=json.dumps(m))
    cambios = anclas.todo_nuevo(con, "Z-1")
    todo &= ok(cambios["estilo"] == "roll" and cambios["roll_seed"] and "roll_molde" not in cambios,
               "«Todo nuevo» con molde: sigue escrito y respeta el molde (solo cambia la seed)")
    v = roll_seed.desde_molde(m, "Q")
    todo &= ok([(n["p"], n["l"]) for n in v["notas"]] == [(n["p"], n["l"]) for n in m["notas"]],
               "y la seed toca su ritmo con otras alturas")
    return todo


def prueba_carriles():
    todo = True
    print("\nRelación: carriles de registro por estilo")
    v = vinculo.Vinculo({"activo": True, "roles": "A:protagonista,B:melodico,C:pulso", "estilo": "psy"})

    class S:
        def __init__(self, nombre, centro):
            self.nombre, self.vinc_centro, self.techo, self.activa, self.patron = nombre, centro, 127, True, [1]
    a, b, c, d = S("A", 81), S("B", 69), S("C", 62), S("D", 84)
    oct_ = v._calcular_octavas([a, b, c, d])
    todo &= ok(abs(81 + 12 * oct_[id(a)] - 69) <= 6, f"psy: el Lead (en C6) baja a su carril A4 ({81 + 12 * oct_[id(a)]})")
    todo &= ok(abs(69 + 12 * oct_[id(b)] - 57) <= 6, f"psy: el Riff va a su carril A3 ({69 + 12 * oct_[id(b)]})")
    todo &= ok(abs(62 + 12 * oct_[id(c)] - 50) <= 6, f"psy: el Pulso abajo ({62 + 12 * oct_[id(c)]})")
    todo &= ok(id(d) not in oct_, "las Libres no se mueven")
    g = vinculo.Vinculo({"activo": True, "roles": "A:protagonista", "estilo": "goa"})
    la = S("A", 69)
    todo &= ok(abs(69 + 12 * g._calcular_octavas([la])[id(la)] - 74) <= 6, "goa: el Lead se queda arriba (~D5)")
    sin = vinculo.Vinculo({"activo": True, "roles": "A:protagonista"})
    sin.preparar([a], 0)
    todo &= ok(sin._octavas == {}, "sin estilo ni registro, nada se mueve (como siempre)")
    todo &= ok(vinculo.NOMBRES_ROLES["protagonista"] == "Lead" and vinculo.NOMBRES_ROLES["melodico"] == "Riff",
               "los papeles con nombres de producción psy (las claves no cambian)")
    return todo


def correr(cfg, compases):
    dens = {}
    m = Motor(cfg, lambda *a: None)
    m.start()
    for tick in range(compases * 96):
        m.reloj()
        p, r = divmod(tick, 6)
        if r == 1 and p % 16 == 0:
            m.nota_on(1, 41)
        if r == 3 and p % 16 == 0:
            dens[p // 16] = [s.densidad for s in m.secuencias[:2]]
    m.stop()
    return dens, m


def prueba_rotacion():
    todo = True
    print("\nDirector: rotación cada 4 compases")
    cfg = normalizar(base())
    for i in (0, 1):
        cfg["secuencia"][i].update(activa=True, disparo=2, mutacion=0.0, densidad=0.8)
    cfg["forma"].update(variacion=0.0, rotacion=True)
    dens, m = correr(normalizar(cfg), 64)
    cambios = [c for c in range(1, 64) if dens[c] != dens[c - 1]]
    todo &= ok(cambios and all(c % 4 == 0 for c in cambios), f"solo cambia en el borde de 4 compases ({cambios[:8]}…)")
    todo &= ok(any(0.0 in d for d in dens.values()) or any(0.4 in d for d in dens.values()),
               "una secuencia se calla o se aliviana")
    todo &= ok(all(max(d) > 0 for d in dens.values()), "nunca quedan todas calladas")
    todo &= ok(sum(1 for d in dens.values() if d == [0.8, 0.8]) >= 4, "y vuelve: hay tramos con todo como estaba")
    cfg["forma"]["rotacion"] = False
    dens2, _ = correr(normalizar(cfg), 32)
    todo &= ok(all(d == [0.8, 0.8] for d in dens2.values()), "apagada (de fábrica), no cambia nada")
    cfg["forma"].update(variacion=1.0, rotacion=True)
    dens3, m3 = correr(normalizar(cfg), 64)
    m3.director.quitar(m3)
    todo &= ok([s.densidad for s in m3.secuencias[:2]] == [0.8, 0.8],
               "con el período y la rotación juntos, al quitar todo vuelve a su densidad")
    solo = normalizar(base())
    solo["secuencia"][0].update(activa=True, disparo=2, mutacion=0.0)
    for s in solo["secuencia"][1:]:
        s["activa"] = False
    solo["forma"].update(variacion=0.0, rotacion=True)
    d4, _ = correr(normalizar(solo), 32)
    todo &= ok(all(d[0] == 1.0 for d in d4.values()), "con una sola secuencia, no la calla")
    return todo


def prueba_respiro():
    todo = True
    print("\nForma: respiro de N compases antes de la parte siguiente")
    def correr_c(respiro):
        cfg = armar_cancion()
        cfg["bajo"].update(activo=True, disparo=2, salida="BAJO")
        for s in cfg["secuencia"]:
            s.update(activa=True, salida="SEC", posicion="todos", densidad=1.0)
        for p in cfg["parte"]:
            p["escena"] = -1
        cfg["parte"][1].pop("final", None)
        cfg["parte"][1]["respiro"] = respiro
        ev = []
        m = Motor(normalizar(cfg), lambda sal, tipo, canal, n, v: ev.append((m.tick, sal, tipo, n, v)))
        m.start()
        for tick in range(96 * 20):
            m.reloj()
            if tick % 96 == 1:
                m.nota_on(1, 41)
        return lambda c, sal: [e for e in ev if e[1] == sal and e[2] == "note_on" and e[4] > 0 and (c - 1) * 96 <= e[0] < c * 96]
    sin, con = correr_c(0), correr_c(4)
    todo &= ok(all(con(c, "BAJO") == [] and con(c, "SEC") == [] for c in (13, 14, 15, 16)),
               "respiro 4: los 4 últimos compases de la parte, el motor calla")
    todo &= ok(len(con(12, "SEC")) > 0 and len(con(17, "SEC")) > 0 and len(con(17, "BAJO")) > 0,
               "antes suena y en la parte siguiente vuelve todo")
    todo &= ok(con(10, "SEC") == sin(10, "SEC"), "fuera del respiro suena igual que sin él")
    cfg = normalizar(dict(armar_cancion()))
    cfg["parte"][1].update(final="break")
    cfg["break"] = [{"nombre": "Break 1", "corte_bajo": False, "hueco": True, "respiro": 4}]
    cfg["parte"][1]["final_break"] = "Break 1"
    cfg = normalizar(cfg)
    todo &= ok(cfg["parte"][1]["respiro"] == 4, "el respiro viene del Break que elige la parte")
    return todo


def prueba_generos():
    todo = True
    print("\nGéneros nuevos: Full-on y UK psy / hipnótico")
    cfg = normalizar(base())
    for g in ("fullon", "uk_psy"):
        n = normalizar(generos.aplicar(cfg, g))
        todo &= ok(n["musica"]["genero"] == g and n["pads"]["progresion"] in PROGRESIONES, f"{g}: se aplica y normaliza")
    todo &= ok(normalizar(generos.aplicar(cfg, "uk_psy"))["forma"]["rotacion"] is True, "UK psy prende la rotación del director")
    vuelta = normalizar(generos.aplicar(normalizar(generos.aplicar(cfg, "uk_psy")), "goa"))
    todo &= ok(vuelta["forma"]["rotacion"] is False, "y otro género la apaga")
    todo &= ok(PROGRESIONES["pedal_iv"] == [0, 0, 0, 3] and PROGRESIONES["pedal_VII"] == [0, 0, 0, 6],
               "progresiones casi pedal (i, i, i, iv / ♭VII)")
    todo &= ok(normalizar(cfg)["forma"]["rotacion"] is False and cfg["vinculo"]["estilo"] == ""
               and cfg["secuencia"][0]["roll_molde"] == "", "de fábrica todo apagado")
    return todo


if __name__ == "__main__":
    todo = prueba_molde()
    todo &= prueba_molde_biblioteca()
    todo &= prueba_carriles()
    todo &= prueba_rotacion()
    todo &= prueba_respiro()
    todo &= prueba_generos()
    print("\nTODO BIEN" if todo else "\nHAY FALLAS")
    raise SystemExit(0 if todo else 1)
