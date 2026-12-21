"""Presets versionados del compositor, independientes de los clips del tema."""
import json
import os
import tempfile
import threading

from . import compositor, estudio

VERSION = 1
TIPOS = ("instrumento", "formacion", "proyecto")
FORMACION = ("adaptar", "reparto", "rutas_base", "patches_roles", "afinacion",
             "curvas_desarrollo", "junto", "kit_fills", "kit_salida", "kit_canal",
             "kit_caja", "kit_tom", "impacto_nota", "usar_kit_impacto",
             "remates", "nivel_ride", "nivel_caja", "nivel_bombo", "nivel_redoble",
             "nivel_crash", "acompanamiento", "complejidad", "ambientacion",
             "registro_cuidado", "lead_hibrido", "bajo_definido", "dialogo")
MAX_PRESETS = 200
MAX_BYTES = 256_000
_LOCK = threading.RLock()


def ruta():
    return estudio.ruta().with_name("estudio_presets.json")


def _normalizar(tipo, datos, pista=None):
    if not isinstance(datos, dict):
        raise ValueError("El preset debe contener ajustes")
    if tipo == "instrumento":
        if pista not in compositor.IDS + compositor.AUX:
            raise ValueError("Rol de instrumento desconocido")
        # Validar en aislamiento: los programas compartidos se comprueban al planificar.
        r = datos.get("ruta")
        if not isinstance(r, dict) or not isinstance(r.get("salida"), str):
            raise ValueError("Ruta MIDI inválida")
        canal, afinacion, patch = r.get("canal"), datos.get("afinacion", 0), datos.get("patch")
        if type(canal) is not int or not 1 <= canal <= 16:
            raise ValueError("Canal MIDI fuera de rango")
        if type(afinacion) is not int or not -48 <= afinacion <= 48:
            raise ValueError("Afinación fuera de rango")
        if patch is not None and (type(patch) is not int or not 1 <= patch <= 128 or pista not in compositor.IDS):
            raise ValueError("Programa MIDI fuera de rango")
        rol = compositor.ROLES[compositor.IDS.index(pista)] if pista in compositor.IDS else pista
        curva = compositor.opciones({"seed": "preset", "inspiracion_biblioteca": False,
                                    "curvas_desarrollo": {rol: datos.get("curva")}})["curvas_desarrollo"].get(rol)
        return {"ruta": {"salida": r["salida"][:40], "canal": canal},
                "afinacion": afinacion, "patch": patch, "curva": curva}
    if tipo == "formacion":
        # No consultar biblioteca, crear semillas ni incluir estructura/tonalidad.
        limpios = compositor.opciones(dict(datos, seed="preset", inspiracion_biblioteca=False))
        return {k: limpios[k] for k in FORMACION if k in limpios}
    return compositor.opciones(datos)


def validar(p):
    if not isinstance(p, dict) or p.get("version") != VERSION or p.get("tipo") not in TIPOS:
        raise ValueError("Formato de preset no compatible")
    nombre = p.get("nombre")
    if not isinstance(nombre, str) or not nombre.strip() or len(nombre.strip()) > 64:
        raise ValueError("Nombre de preset obligatorio (1–64 caracteres)")
    tipo = p["tipo"]
    pista = p.get("pista") if tipo == "instrumento" else None
    return dict(version=VERSION, tipo=tipo, nombre=nombre.strip(),
                **({"pista": pista} if pista is not None else {}),
                datos=_normalizar(tipo, p.get("datos"), pista))


def _clave(p):
    return (p["tipo"], p.get("pista"), p["nombre"].casefold())


def _leer():
    try:
        raw = ruta().read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    d = json.loads(raw)
    if not isinstance(d, dict) or d.get("version") != VERSION or not isinstance(d.get("presets"), list):
        raise ValueError("Archivo de presets incompatible; no se sobrescribió")
    return d["presets"]


def _escribir(lista):
    destino = ruta()
    # El fichero anterior permanece intacto si falla la escritura.
    fd, temp = tempfile.mkstemp(prefix=".presets-", suffix=".tmp", dir=destino.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(dict(version=VERSION, presets=lista), f, ensure_ascii=False, allow_nan=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, destino)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def operar(d):
    if not isinstance(d, dict):
        raise ValueError("Solicitud de preset inválida")
    accion = d.get("accion", "listar")
    with _LOCK:
        lista = _leer()
        if accion == "listar":
            return {"ok": True, "presets": lista}
        entrada = d.get("preset")
        if not isinstance(entrada, dict):
            raise ValueError("Falta el preset")
        if len(json.dumps(entrada, ensure_ascii=False).encode("utf-8")) > MAX_BYTES:
            raise ValueError("Preset demasiado grande")
        if accion == "borrar":
            clave = _clave(entrada)
            nueva = [p for p in lista if _clave(p) != clave]
            if len(nueva) == len(lista):
                raise ValueError("No existe ese preset")
        elif accion == "guardar":
            p = validar(entrada)
            clave = _clave(p)
            existe = any(_clave(x) == clave for x in lista)
            if existe and d.get("reemplazar") is not True:
                raise ValueError("Ya existe un preset con ese nombre; usa reemplazar o Guardar como")
            nueva = [x for x in lista if _clave(x) != clave] + [p]
            if len(nueva) > MAX_PRESETS:
                raise ValueError("Límite de presets alcanzado")
        else:
            raise ValueError("Acción de presets desconocida")
        _escribir(nueva)
        return {"ok": True, "presets": nueva}
