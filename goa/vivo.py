"""Yantra Vivo (beta, etapa 6): toca en vivo los temas exportados desde el Estudio, con setlist y puentes.

Es el mismo reproductor del Estudio (`estudio.Estudio`) con lo del vivo encima:
- setlist (`vivo_setlist.json` junto al config): los temas en orden y, por cada paso de un tema al
  siguiente, el **puente**: qué dos voces del tema que termina lo sostienen (p. ej. pads + FM-1), cuántos
  compases de su final se repiten y cuántos dura.
- partes: saltar a una parte en el próximo compás o al terminar la parte que suena.
- mute por pista, pánico y disparar los samples de la pista de samples a mano.

Pasar de tema: «Siguiente» (o el final del tema) empieza el puente en el próximo cambio de parte. Solo
suenan las voces del puente, en loop sobre el final del tema; mientras tanto la Circuit recibe el cambio de
proyecto en cola (canal 16, 64 + n) y la MC-101 su escena (Program Change por su canal de control).
Al terminar el puente entra el tema nuevo desde el compás 1, con sus patches y su kit.
"""

import copy
import json
from pathlib import Path

from . import estudio, exportar
from .estudio import TICKS_POR_COMPAS

PUENTE_DEFECTO = {"voces": [], "material": 4, "compases": 8}


def _ruta():
    return estudio.ruta().parent / "vivo_setlist.json"


def validar_setlist(datos):
    res = []
    for x in (datos or [])[:64]:
        if isinstance(x, str):
            x = {"archivo": x}
        if not isinstance(x, dict) or not x.get("archivo"):
            continue
        p = x.get("puente") or {}
        res.append({"archivo": str(x["archivo"])[:60],
                    "puente": {"voces": [str(v)[:24] for v in (p.get("voces") or [])[:2]],
                               "material": max(1, min(16, int(p.get("material", 4) or 4))),
                               "compases": max(0, min(64, int(p.get("compases", 8) if p.get("compases") is not None else 8)))}})
    return res


def leer_setlist():
    try:
        return validar_setlist(json.loads(_ruta().read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return []


def guardar_setlist(lista):
    lista = validar_setlist(lista)
    _ruta().write_text(json.dumps(lista, ensure_ascii=False), encoding="utf-8")
    return lista


class Vivo(estudio.Estudio):
    """El reproductor del vivo. Todo se llama con el candado del motor."""

    def __init__(self, cfg=None):
        super().__init__(None)
        self.cfg = cfg or {}
        self.setlist = leer_setlist()
        self.archivo = ""           # el tema cargado (con o sin setlist)
        self.idx = -1               # tema del setlist que suena
        self.tema = None            # arreglo del tema (sin los mutes del vivo)
        self.estado_vivo = "parado"  # tema | puente
        self.salto = None           # {"paso": pulso destino, "cuando": "compas" | "parte"}
        self.siguiente = False      # pidió pasar al tema siguiente
        self.puente = None          # {"hasta": compases que faltan, "destino": idx}
        self.mutes = set()
        self.al_fin = "siguiente"   # al terminar el tema: «siguiente» (puente) o «repetir»

    # --- Cargar ---

    def cargar(self, idx):
        """Carga el tema `idx` del setlist para que suene desde el compás 1 (en el próximo Play o ya)."""
        if not 0 <= idx < len(self.setlist):
            raise ValueError("Ese tema no está en el setlist")
        return self._cargar(idx, self.setlist[idx]["archivo"])

    def cargar_suelto(self, archivo):
        """Un proyecto solo: si está en el setlist, desde su lugar; si no, suelto (al terminar vuelve a empezar)."""
        i = next((k for k, x in enumerate(self.setlist) if x["archivo"] == archivo), None)
        return self.cargar(i) if i is not None else self._cargar(-1, archivo)

    def _cargar(self, idx, archivo):
        a = exportar.abrir_vivo(archivo)
        self.archivo = archivo
        a["loop"] = dict(a.get("loop") or {}, activo=False)
        a["desde"] = 0
        self.idx, self.tema = idx, a
        self.estado_vivo, self.salto, self.siguiente, self.puente = "tema", None, False, None
        prendido = self.activo
        self._poner_tema()
        self.activo = prendido      # cargar no lo prende: eso es /api/vivo/modo (si no, quedaba «prendido» sin sonar)
        self.pos = 0
        self.dac_ult = -1
        self.preparar = True
        return a

    def _poner_tema(self):
        a = copy.deepcopy(self.tema)
        for p in a["pistas"]:
            if p["id"] in self.mutes:
                p["mute"] = True
        a["activo"] = True
        self.poner(a)

    # --- Controles ---

    def finales(self):
        res, x = [], 0
        for p in (self.tema or {}).get("partes", []):
            x += p["compases"] * TICKS_POR_COMPAS
            res.append(x)
        return res

    def parte_actual(self, pos=None):
        ini, pos = 0, self.pos if pos is None else pos
        for k, fin in enumerate(self.finales()):
            if pos < fin:
                return k, ini
            ini = fin
        return max(0, len(self.finales()) - 1), ini

    def ir_a_parte(self, k, cuando="parte"):
        fins = [0] + self.finales()
        if not 0 <= k < len(fins) - 1:
            raise ValueError("Esa parte no existe")
        self.salto = {"paso": fins[k], "cuando": "compas" if cuando == "compas" else "parte"}

    def pedir_siguiente(self, si=True):
        if si and self.idx + 1 >= len(self.setlist):
            raise ValueError("Es el último tema del setlist")
        self.siguiente = bool(si)

    def mute(self, pid, si=None):
        si = (pid not in self.mutes) if si is None else si
        if si:
            self.mutes.add(pid)
        else:
            self.mutes.discard(pid)
        if self.tema and self.estado_vivo == "tema":
            self._poner_tema()

    def disparar(self, pid, slot):
        p = next((x for x in (self.tema or {}).get("pistas", []) if x["id"] == pid and x.get("tipo") == "samples"), None)
        if p is None or self.sampler is None or not 0 <= slot < len(p.get("slots") or []):
            raise ValueError("Ese sample no está en el tema")
        s = p["slots"][slot]
        return self.sampler.disparar(s["muestra"], 115, s["lado"])

    # --- El puente ---

    def _empezar_puente(self, enviar):
        dest = self.idx + 1
        conf = self.setlist[self.idx]["puente"] if 0 <= self.idx < len(self.setlist) else dict(PUENTE_DEFECTO)
        total = self.finales()[-1] if self.finales() else self.largo
        material = conf["material"] * TICKS_POR_COMPAS
        a = copy.deepcopy(self.tema)
        voces = set(conf["voces"])
        for p in a["pistas"]:
            p["mute"] = p["id"] not in voces or p["id"] in self.mutes
            p["solo"] = False
        desde = max(0, total - material) // TICKS_POR_COMPAS
        a["loop"] = {"activo": True, "desde": desde, "hasta": max(desde + 1, total // TICKS_POR_COMPAS)}
        a["activo"] = True
        self.soltar(enviar)
        self.poner(a)
        self.pos = desde * TICKS_POR_COMPAS
        self.preparar = True
        self.dac_ult = self.pos - 1
        self.estado_vivo = "puente"
        self.siguiente = False
        self.puente = {"hasta": conf["compases"], "destino": dest, "empezo": True}
        # Las máquinas que no están en el puente cambian por detrás; las del puente, en el 1 del tema nuevo.
        en_puente = {p["salida"].lower() for p in a["pistas"] if p["id"] in voces}
        self.puente["cambios"] = self._cambios_maquinas(dest, enviar, en_puente, ahora=False)
        if conf["compases"] == 0:
            self._entrar(dest, enviar)

    def _cambios_maquinas(self, dest, enviar, en_puente, ahora, solo=("circuit", "mc")):
        """Proyecto de la Circuit (canal 16: en cola 64 + n, o ya n) y escena de la MC-101 del tema `dest`.
        Con `ahora` = False manda solo a las máquinas que no están en el puente y devuelve las que faltan."""
        try:
            t = exportar.abrir_vivo(self.setlist[dest]["archivo"])["tema"]
        except (ValueError, IndexError):
            return []
        cir = self.cfg.get("circuit") or {}
        lp = self.cfg.get("looper") or {}
        ob = self.cfg.get("obertura") or {}
        faltan = []
        if t.get("circuit_proyecto") and "circuit" in solo:
            sal = cir.get("salida", "Circuit")
            if ahora:
                enviar(sal, "program_change", int(cir.get("canal_control", 16)) - 1, t["circuit_proyecto"] - 1, 0)
            elif sal.lower() in en_puente:
                faltan.append("circuit")
            else:
                enviar(sal, "program_change", int(cir.get("canal_control", 16)) - 1, 63 + t["circuit_proyecto"], 0)
        if t.get("mc_escena") and "mc" in solo:
            sal = lp.get("salida", "MC-101")
            if ahora or sal.lower() not in en_puente:
                enviar(sal, "program_change", int(ob.get("canal_control", 16)) - 1, t["mc_escena"] - 1, 0)
            else:
                faltan.append("mc")
        return faltan

    def _entrar(self, dest, enviar):
        self.soltar(enviar)
        if self.puente and self.puente.get("cambios"):
            self._cambios_maquinas(dest, enviar, set(), ahora=True, solo=self.puente["cambios"])
        self.cargar(dest)

    # --- El pulso ---

    def tick(self, enviar):
        if not self.corriendo or self.tema is None:
            return super().tick(enviar)
        en_compas = self.pos % TICKS_POR_COMPAS == 0
        if en_compas and self.estado_vivo == "puente" and self.puente is not None:
            if self.puente.get("empezo"):
                self.puente["hasta"] -= 1
            self.puente["empezo"] = True
            if self.puente["hasta"] <= 0:
                self._entrar(self.puente["destino"], enviar)
        elif en_compas and self.estado_vivo == "tema":
            fins = self.finales()
            limite = fins[-1] if fins else self.largo
            cambio_parte = self.pos == 0 or self.pos in fins
            if self.siguiente and self.pos > 0 and cambio_parte:
                self._empezar_puente(enviar)
            elif self.salto and (self.salto["cuando"] == "compas" or cambio_parte):
                self.soltar(enviar)
                self.pos = self.salto["paso"]
                self.salto = None
                self.preparar = True
                self.dac_ult = self.pos - 1
            elif limite and self.pos >= limite:
                if self.al_fin == "siguiente" and 0 <= self.idx and self.idx + 1 < len(self.setlist):
                    self._empezar_puente(enviar)
                else:
                    self.soltar(enviar)
                    self.pos = 0
                    self.preparar = True
                    self.dac_ult = -1
        return super().tick(enviar)

    def estado(self):
        e = super().estado()
        k, ini = self.parte_actual(self.pos_viva())
        partes = (self.tema or {}).get("partes", [])
        e.update({"vivo": True, "idx": self.idx, "archivo": self.archivo, "estado": self.estado_vivo, "siguiente": self.siguiente,
                  "parte": k, "parte_nombre": partes[k]["nombre"] if partes else "",
                  "compas_parte": (self.pos_viva() - ini) // TICKS_POR_COMPAS + 1, "compases_parte": partes[k]["compases"] if partes else 0,
                  "salto": self.salto, "puente": {"faltan": self.puente["hasta"], "destino": self.puente["destino"]} if self.puente else None,
                  "mutes": sorted(self.mutes), "al_fin": self.al_fin})
        return e

    def lo_basico(self):
        """Lo que la app del vivo necesita del tema que suena."""
        if not self.tema:
            return None
        t = self.tema
        return {"nombre": t["tema"]["nombre"], "bpm": t["tema"]["bpm"],
                "partes": [{"nombre": p["nombre"], "compases": p["compases"]} for p in t["partes"]],
                "pistas": [{"id": p["id"], "nombre": p["nombre"], "tipo": p.get("tipo", "notas"), "color": p.get("color"),
                            "slots": [s["muestra"] for s in p.get("slots") or []]} for p in t["pistas"]]}


def ruta_setlist():
    return Path(_ruta())
