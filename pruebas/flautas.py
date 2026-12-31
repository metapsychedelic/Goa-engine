"""Flautas (goa/flautas.py): las frases, y lo que tocan el motor, el Estudio y «Una pantalla».

  python3 -m pruebas.flautas
"""
import copy
import tomllib
from pathlib import Path

from goa import estudio, flautas, obra
from goa.config import normalizar

from .acidotd3 import tocar

RAIZ = Path(__file__).resolve().parent.parent


def config(**extra):
    with open(RAIZ / "config.ejemplo.toml", "rb") as f:
        cfg = tomllib.load(f)
    cfg["musica"]["tonica"] = "F"
    for s in cfg["secuencia"][1:]:
        s["activa"] = False
    cfg["secuencia"][0].update({"estilo": "flauta", "seed": "A", "activa": True, "densidad": 1.0, "armonia": "libre", "octava": 0, "salida": "TD-3", "canal": 1,
                                "mutacion": 0.0, "swing": 0.0, "gate_random": 0.0, "vel_random": 0.0, **extra})
    for k in ("bajo", "pads", "dialogo", "fx", "texturas"):
        cfg[k]["activo"] = False
    cfg["entrada"]["nota_maxima"] = 0
    return normalizar(cfg)


def frases():
    for tipo in flautas.TIPOS:
        vistas, aire = set(), 99
        for k in range(200):
            for ad, de in ((0, 0), (.5, .4), (1, 1)):
                op = flautas.opciones({"flauta_tipo": tipo, "flauta_adornos": ad, "flauta_deslices": de})
                n = flautas.notas(f"s{k}", op)
                assert n == flautas.notas(f"s{k}", op) and all(d > 0 and 0 <= t < 768 and t + d <= 768 and -7 <= g <= 16 for t, d, g, _v, _s in n), (tipo, k)
                for a, b in zip(n, n[1:]):
                    assert a[0] < b[0] and a[0] + a[1] <= b[0] + 2 and (a[4] or a[0] + a[1] <= b[0]), ("una sola voz; solo se pisan las que deslizan", tipo, k, a, b)
                if not de:
                    assert sum(x[4] for x in n) == 0 or ad, "sin deslices no hay slides"
            base = flautas.frase(f"s{k}", tipo)
            vistas.add(base)
            assert base[-1][2] % 7 == 0 or tipo == "semis", ("la frase vuelve a la casa", tipo, k)
            # respira: en cada mitad de la frase hay al menos un hueco de una negra (en semicorcheas, de tres pasos)
            ocupado = {p + i for p, largo, _g in base for i in range(largo)}
            hueco = [max(len(x) for x in "".join("x" if p in ocupado else "." for p in range(a, a + 64)).split("x")) for a in (0, 64)]
            aire = min(aire, *hueco)
        assert len(vistas) >= (120 if tipo in ("bansuri", "danza") else 190), (tipo, len(vistas))
        assert aire >= (3 if tipo in ("semis", "llamado") else 4), (tipo, aire)
        print(f"ok   {flautas.NOMBRES[tipo]}: {len(vistas)} frases distintas en 200 seeds, una sola voz, respira {aire} pasos")
    cuenta = lambda **o: len(flautas.notas("x", flautas.opciones(o)))   # noqa: E731
    v = [cuenta(flauta_adornos=x) for x in (0, .5, 1)]
    s = [sum(n[4] for n in flautas.notas("x", flautas.opciones({"flauta_tipo": "bansuri", "flauta_adornos": 0, "flauta_deslices": x}))) for x in (0, .5, 1)]
    assert v[0] < v[1] <= v[2] and s[0] == 0 and s[0] < s[2] and s == sorted(s), (v, s)
    print("ok   Adornos y Deslices: en 0 no hay, y más suma")


def motor():
    on = [(t, n) for t, x, n, _ in tocar(config()) if x == "note_on"]
    n = flautas.notas("A", flautas.opciones({}))
    casa = min(m for (t, m), y in zip(on, n) if y[2] == 0)
    assert [t for t, _ in on] == [x[0] for x in n] and casa % 12 == 5
    assert [m - casa for _, m in on] == [flautas._semis(x[2], flautas.HIJAZ) for x in n], "Hijaz sobre la tónica del tema"
    quinta = [m for t, x, m, _ in tocar(config(relacion="quinta")) if x == "note_on"]
    assert [m - casa for m in quinta] == [flautas._semis(x[2] + 4, flautas.HIJAZ) for x in n], "«Parte desde la quinta» sube cuatro grados de Hijaz"
    menor = copy.deepcopy(config(flauta_escala="tema"))
    menor["musica"]["escala"] = "menor"
    assert {(m - casa) % 12 for t, x, m, _ in tocar(menor) if x == "note_on"} <= {0, 2, 3, 5, 7, 8, 10}, "con «La del tema», no se sale de su escala"
    clip = estudio.capturar(config(), "sec0", 8, ajustes={"estilo": "flauta", "seed": "A"})
    pisan = lambda ns: sum(b[0] < a[0] + a[3] for a, b in zip(ns, ns[1:]))   # noqa: E731
    assert len(clip["notas"]) == len(on) and pisan(sorted(clip["notas"])) == sum(x[4] for x in n)
    for largo in (.2, .9):
        assert pisan(sorted(estudio.exacto(clip["notas"], 8, None, largo, "A", 0, True))) == pisan(sorted(clip["notas"])), "mover «Largo» no borra deslices"
    print("ok   el motor y el Estudio tocan la frase: alturas, ritmo, adornos y deslices")


def escena():
    cfg = config()
    base = obra.con_kit(estudio.validar(estudio.nuevo(cfg)), cfg)
    o = obra.validar(obra.nueva(base["tema"], base["pistas"], [("A", 8, "groove", .6)]), base["pistas"])
    for tipo in flautas.TIPOS:
        r = {**obra.receta_nueva("sec", "flauta"), "seed": "S1", "comp": 8}
        r["extra"] = {**(r.get("extra") or {}), "flauta_tipo": tipo}
        o["secs"]["f"] = {"r": r}
        o["escenas"][0]["q"]["sec0"], o["escenas"][0]["on"]["sec0"] = "f", True
        o2 = obra.validar(o, base["pistas"])
        assert o2["secs"]["f"]["r"]["estilo"] == "flauta"
        listo, _ = obra.compilar(o2, base, cfg)
        clips = [c for r in listo["regiones"] if r["pista"] == "sec0" for c in [listo["clips"][r["clip"]]]]
        assert clips and len(clips[0]["notas"]) > 20, tipo
    print("ok   en «Una pantalla» suenan las cinco")


if __name__ == "__main__":
    frases()
    motor()
    escena()
    print("TODO OK")
