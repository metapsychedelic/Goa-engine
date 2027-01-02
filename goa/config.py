"""Leer, validar y guardar la configuración (config.toml)."""

import os
import tempfile
import tomllib

import json

from . import fx_circuit
from . import acidotd3, armonia, bajo, biblioteca, conjunto, dialogo, flautas, forma, fx, generador, generos, goapsy, lead, lead90, leadpsy, pads, raga
from .escalas import ESCALAS, ESCALAS_COLOR, nombre_a_clase

MAX_SECUENCIAS = 8
MAX_CLIPS = 64

# clave: (tipo, valor por defecto, mínimo, máximo u opciones)
ESQUEMA_SECCIONES = {
    "app": {"puerto": (int, 8080, 1024, 65535), "proyecto": (str, "", None, None),
            # Con un proyecto abierto, cada cambio queda también en su archivo.
            "autoguardar": (bool, True, None, None),
            "orden": (str, "", None, 600)},   # orden de la lista de motores en la app («pads,sec:A,bajo…»); no cambia el sonido
    "entrada": {
        "puerto": (str, "Circuit", None, None),
        "canal_disparo": (int, 4, 1, 16),
        "nota_maxima": (int, 4, 0, 64),
        # Raíz propia (opcional): la Circuit sigue diciendo cuándo suena (su nota larga es el
        # disparo), pero la nota la eliges aquí, aunque la Circuit mande otra.
        "raiz_fija": (bool, False, None, None),
        "raiz_nota": (int, 41, 24, 72),   # MIDI: 41 = F2
    },
    # Ruteo de la cadena MIDI (goa/ruteo.py). «dongle»: como siempre, todo lo que apunta al
    # dongle sale por su cable (Circuit → dongle → MicroFreak → thru → MC-101). «usb»: lo que
    # apunta al dongle se reparte por canal a cada máquina por USB (los canales de la
    # MicroFreak a la MicroFreak, el resto a la MC-101) y la entrada pasa a `entrada_usb`.
    "ruteo": {
        "modo": (str, "dongle", None, ("dongle", "usb")),
        "dongle": (str, "CH345", None, None),
        "entrada_usb": (str, "Circuit Tracks", None, None),
        "mc101": (str, "MC-101", None, None),
        "microfreak": (str, "MicroFreak", None, None),
        "microfreak_canales": (str, "3", None, None),   # «3» o «3,5»
        # Octava por máquina (salida y canal de los motores, antes del ruteo): «FM-1@4:1;CH345@3:-1».
        # Sube o baja todo lo melódico que va a esa máquina, en cualquier tema y escena.
        "octavas": (str, "", None, None),
    },
    # La TD-3 (goa/td3.py): lo que va a esta salida y canal se adapta a ella (acento por fuerza, silencio entre notas,
    # rango). Con «salida» en el dongle y el ruteo por USB, la TD-3 se queda con el cable del dongle.
    "td3": {
        "activo": (bool, False, None, None),
        "salida": (str, "TD-3", None, None),
        "canal": (int, 1, 1, 16),
        "acento_desde": (int, 110, 1, 127),      # fuerza de Yantra desde la que la TD-3 acentúa
        "corta": (bool, True, None, None),       # notas de media semicorchea, como las de su secuenciador
    },
    "thru": {
        "activo": (bool, False, None, None),
        "salida": (str, "USB MIDI", None, None),
        # Con la MC-101 (u otra máquina de la cadena) como reloj maestro: el reloj y el
        # Start/Stop no se reenvían, así no vuelven a la maestra.
        "reloj": (bool, True, None, None),
    },
    "musica": {
        "tonica": (str, "F", None, None),
        "escala": (str, "frigio", None, tuple(ESCALAS)),
        "cambio_de_nota": (str, "paso", None, ("paso", "compas")),
        "adaptacion": (str, "escala", None, ("escala", "transponer")),
        "seguir_pads": (bool, False, None, None),
        "genero": (str, "goa", None, generos.ORDEN),
        "desplazamiento": (float, 0.0, 0.0, 1.0),
        "armonia": (str, "guiada", None, armonia.MODOS),
        "tension": (float, 0.3, 0.0, 1.0),
        "anticipar": (bool, True, None, None),
        # Conjunto armónico (goa/conjunto.py): cómo se mueven juntos bajo, pads y secuencias.
        "conjunto": (str, "motores", None, conjunto.MODOS),
        "viaje": (str, "0 2 3 4", None, None),          # grados del camino del bajo
        "viaje_cada": (int, 1, 1, 16),                  # compases por acorde
        "viaje_pads": (str, "quintas", None, conjunto.PADS),
        "voces": (str, "", None, None),                  # papel:sigue:desfase:contrario por secuencia
        "viaje_preset": (str, "", None, None),           # nombre del preset (solo para mostrar)
        "viaje_cromatico": (bool, False, None, None),    # el bajo llega a cada acorde por semitono
    },
    "pads": {
        "ancla": (str, "", None, 200),   # módulos que decide la seed (goa/anclas.py)
        "director": (bool, False, None, None),   # el director (variación) puede callarlos un período («solo guían»); de fábrica, no
        "activo": (bool, False, None, None),
        "salida": (str, "CH345", None, None),
        "canal": (int, 3, 1, 16),
        "programa": (int, 0, 0, 128),           # Program Change del sinte (1-128); 0 = no lo cambia
        "base": (str, "nota", None, pads.BASES),
        "progresion": (str, "i_bII", None, tuple(pads.PROGRESIONES)),
        "azar": (bool, False, None, None),      # parte de la progresión elegida y la va variando
        "azar_cada": (int, 2, 1, 8),             # vueltas de la progresión entre una variación y otra
        "azar_modo": (str, "cambiar", None, pads.MODOS_AZAR),   # cambiar 1-2 acordes o caminar por el grafo
        "atraccion": (float, 0.5, 0.0, 1.0),     # caminar: cuánto vuelve a la i al final de la vuelta
        "acorde": (str, "menor_add9", None, tuple(pads.ACORDES)),
        "cambia_cada": (int, 16, 1, 64),
        "voces": (int, 4, 2, 6),
        "octava": (int, 0, -4, 4),
        "apertura": (str, "abierta", None, pads.APERTURAS),
        "variacion": (float, 0.15, 0.0, 1.0),
        "ataque": (str, "ligado", None, pads.ATAQUES),
        "drone": (bool, False, None, None),
        "textura": (str, "acordes", None, pads.TEXTURAS),
        "rasgueo": (int, 1, 0, 24),
        "pulso": (int, 0, 0, 8),
        "ritmo": (str, "euclides", None, ("euclides", "stabs")),   # stabs: ritmos de stabs de acordes psy
        "golpe": (float, 0.35, 0.1, 1.0),   # largo de cada golpe del pulso (1 = hasta el siguiente)
        "suenan": (bool, True, None, None),
        "suspensiones": (float, 0.3, 0.0, 1.0),
        "genero": (str, "goa", None, generos.ORDEN),
        "velocidad": (int, 80, 1, 127),
        "seed": (str, "P-1C88", None, None),
        "disparo": (int, 0, 0, 16),
    },
    "dialogo": {
        "ancla": (str, "", None, 200),   # módulos que decide la seed (goa/anclas.py)
        "activo": (bool, False, None, None),
        "modo": (str, "motor", None, dialogo.MODOS),
        "forma": (str, "entrelazado", None, dialogo.FORMAS),
        "rejilla": (str, "corcheas", None, tuple(dialogo.REJILLAS)),
        "espacio": (int, 1, 0, 3),
        "densidad": (float, 1.0, 0.0, 1.0),      # cuántas notas de las frases suenan (el fader del nano)
        "compases_turno": (int, 2, 1, 8),
        "disparo": (int, 0, 0, 16),
        "escucha": (int, 4, 1, 16),
        "seguir_pads": (bool, True, None, None),
        "evolucion": (float, 0.5, 0.0, 1.0),
        "mutar_cada": (int, 4, 1, 64),
        "seed": (str, "CR-0001", None, None),
        "responde": (str, "contraste", None, dialogo.RESPONDE),
        "genero": (str, "goa", None, generos.ORDEN),
        "armonia": (str, "general", None, armonia.MODOS_MOTOR),
    },
}


def _esquema_voz(salida, canal, golpes, gate, velocidad):
    return {
        "salida": (str, salida, None, None),
        "canal": (int, canal, 1, 16),
        "programa": (int, 0, 0, 128),
        "golpes": (int, golpes, 1, 16),
        "octava": (int, 1, -4, 4),
        "oscuridad": (float, 0.7, 0.0, 1.0),
        "gate": (float, gate, 0.05, 1.0),
        "velocidad": (int, velocidad, 1, 127),
        "vel_random": (float, 0.15, 0.0, 1.0),
        "desplazamiento": (float, -1.0, -1.0, 1.0),  # menos de 0 = usa el general
        "filtro": (bool, False, None, None),  # el molde filtra sus notas (apagado: suena todo)
        "molde": (str, "", None, None),     # filtro de 16 pasos: x = pasa, ? = a veces, - = bloquea
        "molde_prob": (float, 0.5, 0.0, 1.0),  # probabilidad de los «a veces»
        "recorrido": (str, "adelante", None, generador.RECORRIDOS),  # orden de sus notas
        "molde_muta": (float, 0.0, 0.0, 1.0),   # el molde muta solo (cada «mutar cada» compases)
        "molde_estilo": (str, "goa", None, generador.ESTILOS_MOLDE),
        "variante": (int, 0, 0, 999),       # «Otra» / «Volver»: otra frase sin cambiar la seed
        "fija": (bool, False, None, None),  # «Fijar»: la mutación no la cambia
    }


ESQUEMA_SECCIONES["llamada"] = _esquema_voz("FM-1", 4, 3, 0.5, 100)
ESQUEMA_SECCIONES["respuesta"] = _esquema_voz("MicroFreak", 3, 2, 0.6, 92)
ESQUEMA_SECCIONES["bajo"] = {
    "ancla": (str, "", None, 200),   # módulos que decide la seed (goa/anclas.py)
    "activo": (bool, False, None, None),
    "salida": (str, "CH345", None, None),
    "canal": (int, 4, 1, 16),
    "programa": (int, 0, 0, 128),
    "disparo": (int, 0, 0, 16),            # canal de su nota larga; 0 = el general
    "genero": (str, "goa", None, generos.ORDEN),
    "estilo": (str, "rolling", None, bajo.ESTILOS),
    "armonia": (str, "general", None, armonia.MODOS_MOTOR),
    "movimiento": (float, 0.3, 0.0, 1.0),
    "sube": (float, 0.0, 0.0, 1.0),        # notas que suben desde la raíz (bajo full-on)
    "filtro": (bool, False, None, None),   # filtro automático por CC (se abre de a poco)
    "filtro_cc": (int, 74, 0, 127),        # MC-101: 74 = corte, 71 = resonancia
    "filtro_min": (int, 25, 0, 127),
    "filtro_max": (int, 100, 0, 127),
    "filtro_ciclo": (int, 32, 4, 128),     # compases en abrirse
    "filtro_forma": (str, "sube", None, ("sube", "ola")),
    "filtro_nota": (float, 0.5, 0.0, 1.0), # golpe de filtro en el ataque de cada nota (0 = no)
    "porta": (bool, False, None, None),    # prende el portamento del sinte (CC 65) para los slides
    "porta_tiempo": (int, 30, 0, 127),     # tiempo del portamento (CC 5)
    "evolucion": (float, 0.0, 0.0, 1.0),
    "mutar_cada": (int, 4, 1, 64),
    "transponer": (int, 0, -7, 7),       # grados de escala
    "densidad": (float, 1.0, 0.0, 1.0),
    "swing": (float, 0.0, 0.0, 0.5),
    "slide": (float, 0.0, 0.0, 1.0),
    "acentos": (float, 0.2, 0.0, 1.0),
    "fantasmas": (float, 0.0, 0.0, 1.0),
    "remates": (bool, True, None, None),
    "remate_var": (float, 0.3, 0.0, 1.0),     # cuánto cambia el remate en cada frase
    "remate_rango": (str, "octava", None, ("quinta", "octava")),
    "remate_largas": (float, 0.0, 0.0, 1.0),  # frases cuyo remate alarga una nota
    "remate_largo": (float, 0.75, 0.3, 1.0),  # cuánto del hueco hasta la siguiente ocupa
    "remate_marca": (float, 1.0, 0.0, 1.0),   # 0 = como el resto, 1 = acentuado y sin slide
    "fusas": (float, 0.0, 0.0, 1.0),          # remate en fusas: proporción de frases que cierran con un redoble
    "remates_pack": (float, 0.0, 0.0, 1.0),   # frases cuyo remate sale de los bajos de los packs (rolling, full-on, chillgressive)
    "zenon": (float, 0.0, 0.0, 1.0),          # frases con la nota larga zenon (justo después del bombo)
    "caida": (int, 0, 0, 24),                 # semitonos que cae la nota larga con el pitch bend (0 = no cae)
    "bend_rango": (int, 12, 1, 24),           # rango de pitch bend del sinte del bajo
    "arco": (float, 0.0, 0.0, 1.0),           # notas largas que suben y vuelven con el pitch bend
    "arco_alto": (int, 12, 1, 24),            # cuánto sube el arco (semitonos)
    "ciclo": (int, 0, 0, 7),                  # ciclo de alturas: 0 = sin ciclo, 5 o 7 notas (otro valor = sin ciclo)
    "frase": (int, 4, 1, 8),
    "octava": (int, 0, -4, 4),
    "gate": (float, 0.6, 0.05, 1.0),
    "velocidad": (int, 100, 1, 127),
    "vel_random": (float, 0.1, 0.0, 1.0),
    # Del hilo de Gearspace (X-Dream): el bajo en semicorcheas con acentos que siguen el ritmo del
    # lead (la primera secuencia activa): más fuerte donde ella ataca, más suave donde calla.
    "sigue_lead": (float, 0.0, 0.0, 1.0),
    "en_armonia": (bool, False, None, None),   # si choca con los sintes, va a la raíz o a la quinta del acorde
    "nota_uno": (bool, False, None, None),   # Goa 90: una nota en cada bombo (apagado = como lo escribe el estilo)
    "nota_uno_vel": (int, 90, 1, 127),       # su velocidad
    "tras_bombo": (bool, False, None, None),  # Goa 90, dub y sub: las notas que parten en el bombo se corren un paso
    "alto_max": (int, 24, 0, 24),            # hasta dónde sube, en semitonos sobre la raíz (24 = como el estilo)
    "aires": (float, 0.0, 0.0, 1.0),      # silencios propios de cada seed, por tiempos completos (0 = el estilo tal cual)
    "conversa": (float, 0.0, 0.0, 1.0),   # contesta donde el lead calla y adelanta su próxima nota (0 = no)
    "capa_canal": (int, 0, 0, 16),        # estilo «dos capas»: canal de la capa alta (0 = las dos por el del bajo)
    "seed": (str, "B-0001", None, None),
    "calla_antes": (int, 0, 0, 16),   # calla los últimos N pasos antes del cambio de parte/escena (0 = no)
}

ESQUEMA_SECCIONES["forma"] = {
    "energia": (float, 0.5, 0.0, 1.0),       # 0,5 = cada motor tal como lo dejaste
    "transicion": (int, 8, 1, 16),           # compases para pasar de una escena a otra
    "escena": (int, -1, -1, forma.MAX_ESCENAS - 1),  # la última escena lanzada (-1 = ninguna)
    "variacion": (float, 0.4, 0.0, 1.0),     # cuánto cambia el director en cada período
    "periodo": (int, 16, 8, 32),             # compases de cada período del director
    "un_cambio": (bool, False, None, None),  # el director cambia una sola cosa por período (zenonesque)
    "rotacion": (bool, False, None, None),   # cada 4 compases una secuencia se calla o se aliviana y vuelve
    "pads_por_energia": (bool, False, None, None),  # con mucha energía los pads solo guían; con poca suenan
    # Modo según la energía: la melodía cambia de escala (el bajo no): calma ≤ 35 %, pico ≥ 75 %.
    "modo_energia": (bool, False, None, None),
    "modo_calma": (str, "", None, ("",) + tuple(ESCALAS)),
    "modo_medio": (str, "", None, ("",) + tuple(ESCALAS)),
    "modo_pico": (str, "frigio_dominante", None, ("",) + tuple(ESCALAS)),
    "espacio_bombo": (float, 0.0, 0.0, 1.0), # bajo y secuencias se cortan antes de cada bombo (0 = no)
    "piloto": (bool, False, None, None),     # piloto automático: intro, build, clímax, break, drop
    "duracion": (str, "normal", None, tuple(forma.DURACIONES)),
}

# FX: un sinte propio (por defecto un canal de la MC-101) con zaps, burbujas, ácido,
# glitch, el riser de las subidas y la caída del drop. Ver fx.py.
ESQUEMA_SECCIONES["fx"] = {
    "ancla": (str, "", None, 200),   # módulos que decide la seed (goa/anclas.py)
    "activo": (bool, False, None, None),
    "salida": (str, "MC-101", None, None),
    "canal": (int, 1, 1, 16),
    "programa": (int, 0, 0, 128),
    "disparo": (int, 0, 0, 16),              # canal de su nota larga; 0 = el general
    "genero": (str, "goa", None, generos.ORDEN),
    "locura": (float, 0.4, 0.0, 1.0),        # cuántos gestos (la energía la sube y la baja)
    **{g: (bool, True, None, None) for g in fx.GESTOS},  # qué gestos puede tocar
    "riser": (bool, True, None, None),       # en las subidas toca el riser
    "caida": (bool, True, None, None),       # en el drop, la caída
    "octava": (int, 1, -4, 4),
    "velocidad": (int, 100, 1, 127),
    # Baterías de la Circuit: cada nota va a uno de sus 4 golpes (60, 62, 64, 65; canal 10)
    # según su altura, y no manda filtro ni pitch (la batería no los usa).
    "kit_circuit": (bool, False, None, None),
    "cc_corte": (int, 74, 0, 127),           # CC del filtro del sinte de FX
    "filtro_reposo": (int, 100, 0, 127),     # dónde queda el filtro cuando no hay gestos
    "seed": (str, "FX-0001", None, None),
    # Dónde caen los gestos y cuánto se repiten (ver fx._gesto).
    "donde": (str, "frase", None, fx.DONDE),
    "repetir": (int, 8, 1, 32),              # compases: qué gesto va en cada lugar se repite
    "caos": (float, 0.2, 0.0, 1.0),          # cuánto cambia en cada vuelta (gestos y filtro)
    # Fondo: notas largas con el filtro en ritmo (ver fx._fondo).
    "fondo": (bool, False, None, None),
    "fondo_notas": (str, "raiz", None, fx.FONDO_NOTAS),
    "fondo_largo": (int, 2, 1, 8),           # compases: cada cuánto se vuelven a atacar
    "fondo_octava": (int, 0, -2, 2),
    "fondo_fuerza": (int, 90, 1, 127),
    "filtro_modo": (str, "pluck", None, fx.FILTRO_MODOS),
    "filtro_division": (str, "16", None, tuple(fx.DIVISIONES)),
    "filtro_golpes": (int, 5, 1, 16),        # pluck: golpes euclidianos en 16 semicorcheas
    "filtro_rotar": (int, 0, 0, 15),
    "filtro_caida": (int, 9, 1, 48),         # pluck: pulsos que tarda en cerrarse (6 = una semicorchea)
    "filtro_min": (int, 25, 0, 127),
    "filtro_max": (int, 115, 0, 127),
    "movimiento": (float, 1.0, 0.0, 1.0),    # cuánto del rango usa (macro para el nanoKONTROL2)
    "resonancia": (bool, False, None, None),
    "cc_resonancia": (int, 71, 0, 127),
    "reso_min": (int, 20, 0, 127),
    "reso_max": (int, 90, 0, 127),
    "reso_ciclo": (int, 6, 1, 64),           # semicorcheas de una vuelta (6 = desfasada contra el compás)
}

# Texturas: notas largas que respiran (un CC que sube y vuelve en cada una) mezcladas
# con notas cortas, en un canal propio de la MC-101. Ver texturas.py.
# Formación: una seed para los motores marcados, con roles que se complementan (goa/formacion.py).
ESQUEMA_SECCIONES["formacion"] = {
    "seed": (str, "", None, None),
    "motores": (str, "", None, 200),   # «sec0,sec1,bajo,pads»
    "nombre": (str, "", None, None),    # la formación que salió (para mostrarla)
    "roles": (str, "", None, 300),      # «sec0:lead,sec1:contra,bajo:bajo» (para mostrarlos)
}

# Relación entre secuencias (goa/vinculo.py): vale para todo el tema (no es de una escena).
# Con «activo» apagado, todo suena como siempre. `roles`: el papel de cada secuencia por su
# nombre («A:protagonista,B:pulso»; las que no están, libres), igual en todas las partes.
ESQUEMA_SECCIONES["vinculo"] = {
    "activo": (bool, False, None, None),
    "roles": (str, "", None, 600),
    "anclada": (bool, False, None, None),    # el 🎲 de la Relación también cambia las secuencias activas
    "seed": (str, "", None, None),
    "decide": (str, "encuentro,hocket,desfase,contrario,turnos,parentesco,entrelazado", None, 200),
    "densidad": (float, 0.0, -1.0, 1.0),     # a la vista: 0 = como viene
    "registro": (float, 0.0, 0.0, 1.0),      # a la vista: cuánto se separan las voces en altura
    "estilo": (str, "", None, ("", "goa", "psy", "hipnotico")),   # carriles de registro por estilo ("" = no)
    "encuentro": (float, 0.0, 0.0, 1.0),
    "hocket": (float, 0.0, 0.0, 1.0),
    "desfase": (float, 0.0, 0.0, 1.0),
    "contrario": (float, 0.0, 0.0, 1.0),
    "turnos": (float, 0.0, 0.0, 1.0),
    "parentesco": (float, 0.0, 0.0, 1.0),
    "entrelazado": (float, 0.0, 0.0, 1.0),
}

ESQUEMA_SECCIONES["texturas"] = {
    "ancla": (str, "", None, 200),   # módulos que decide la seed (goa/anclas.py)
    "activo": (bool, False, None, None),
    "salida": (str, "MC-101", None, None),
    "canal": (int, 2, 1, 16),
    "programa": (int, 0, 0, 128),
    "disparo": (int, 0, 0, 16),              # canal de su nota larga; 0 = el general
    "densidad": (float, 0.5, 0.0, 1.0),      # cuántas notas (la energía la sube y la baja)
    "largas": (float, 0.6, 0.0, 1.0),        # 0 = solo cortas, 1 = solo largas
    "largo": (int, 2, 1, 4),                 # largo típico de las largas, en compases (1, 2 o 4)
    "octava": (int, 0, -4, 4),
    "registro": (int, 2, 1, 3),              # en cuántas octavas se reparten las notas
    "velocidad": (int, 90, 1, 127),
    "cc": (int, 74, 0, 127),                 # qué respira: 74 corte, 71 resonancia (MC-101)
    "reposo": (int, 40, 0, 127),             # dónde queda ese CC entre notas largas
    "profundidad": (float, 0.6, 0.0, 1.0),   # cuánto se abre en cada nota larga
    "seed": (str, "TX-0001", None, None),
}

# Obertura: preludio orquestal de batalla por capas que desemboca en el drop (ver obertura.py
# y docs/molde-obertura.md). Cada capa a un canal de la escena «orquesta» de la MC-101.
ESQUEMA_SECCIONES["obertura"] = {
    "activo": (bool, False, None, None),
    "salida": (str, "MC-101", None, None),
    "modo": (str, "epico", None, ("epico", "chill", "cine", "espacial", "fantasia")),
    "caracter": (str, "batalla", None, ("batalla", "frigia", "tragica", "etereo", "lamento", "ritual",
                                        "neon", "titulos", "cosmos", "galaxia", "interestelar", "nebulosa",
                                        "mazmorra", "castillo", "bosque")),
    "forma": (str, "crece", None, ("crece", "golpe", "ola", "respiro")),
    "tema_track": (bool, False, None, None),  # llamada, tema y melodía siguen el motivo de la 1.ª secuencia
    "bend_rango": (int, 2, 0, 24),            # cine: semitonos del pitch bend del lead (0 = sin bends)
    # Forma larga
    "largo_parte": (bool, False, None, None), # en canción: el arco dura lo que su parte
    "enlazar": (bool, False, None, None),     # partes seguidas con la obertura: un solo arco, sin final ni intro entre ellas
    "secciones": (bool, True, None, None),    # más de 32 compases o en loop: secciones A/B/C
    "neo_riemann": (float, 0.0, 0.0, 1.0),   # sección B por P, L, R desde la i (0 = apagado; más = más audaz)
    "viva": (float, 0.0, 0.0, 1.0),           # orquestación viva: capas que entran y salen cada 16 compases
    # Respiración por CC (en la MC-101 74 = cutoff, 71 = resonancia; relativos: 64 = sin cambio)
    "respira_cc": (int, 0, 0, 119),           # 0 = no respira
    "respira_compases": (int, 16, 2, 64),
    "respira_rango": (float, 0.4, 0.0, 1.0),
    # Acordes del colchón o brass (chill y cine)
    "voces": (int, 0, 0, 5),                  # 0 = las del carácter
    "abierto": (bool, False, None, None),
    "inversion": (int, 0, 0, 2),
    "pedal": (bool, False, None, None),
    # Feel
    "swing": (float, 0.0, 0.0, 0.5),
    "humanizar": (float, 0.0, 0.0, 1.0),
    "seed_cuerdas": (str, "", None, None),     # vacía = la seed general
    "nivel_cuerdas": (float, 1.0, 0.0, 1.5),
    "densidad_cuerdas": (float, 0.5, 0.0, 1.0),
    "legato_cuerdas": (float, 1.0, 0.2, 1.5),
    "octava_cuerdas": (int, 0, -2, 2),
    "seed_cuernos": (str, "", None, None),     # vacía = la seed general
    "nivel_cuernos": (float, 1.0, 0.0, 1.5),
    "densidad_cuernos": (float, 0.5, 0.0, 1.0),
    "legato_cuernos": (float, 1.0, 0.2, 1.5),
    "octava_cuernos": (int, 0, -2, 2),
    "seed_coro": (str, "", None, None),     # vacía = la seed general
    "nivel_coro": (float, 1.0, 0.0, 1.5),
    "densidad_coro": (float, 0.5, 0.0, 1.0),
    "legato_coro": (float, 1.0, 0.2, 1.5),
    "octava_coro": (int, 0, -2, 2),
    "seed_percusion": (str, "", None, None),     # vacía = la seed general
    "nivel_percusion": (float, 1.0, 0.0, 1.5),
    "densidad_percusion": (float, 0.5, 0.0, 1.0),
    "legato_percusion": (float, 1.0, 0.2, 1.5),
    "repetir": (bool, False, None, None),     # en loop (sin final): vuelve a la etapa 2 cada vez distinta
    "frases": (int, 4, 1, 8),                 # frases de 8 compases (4 = 32 compases)
    "velocidad": (int, 115, 1, 127),          # la fuerza del final (crece hasta ahí)
    "expresion": (bool, True, None, None),    # crescendo también por CC 11
    "canal_cuerdas": (int, 1, 0, 16),         # 0 = esa capa no suena
    "canal_cuernos": (int, 2, 0, 16),
    "canal_coro": (int, 3, 0, 16),
    "canal_percusion": (int, 4, 0, 16),
    "nota_taiko": (int, 36, 0, 127),
    "nota_tambor": (int, 38, 0, 127),
    "nota_golpe": (int, 49, 0, 127),
    "escena": (int, 0, 0, 128),               # escena «orquesta» de la MC-101 (1-128; 0 = no cambia)
    "escena_vuelta": (int, 0, 0, 128),        # escena a la que vuelve antes del drop (0 = no cambia)
    "canal_control": (int, 16, 1, 16),        # canal de control de la MC-101 (el de las escenas)
    "preparar": (bool, True, None, None),     # con escena: un compás antes para que la MC cambie (cambia en el uno)
    "seed": (str, "OB-0001", None, None),
}

# Looper: loops de samples en una pista Looper de la MC-101. Cada escena elige qué slot
# (1-16) suena; el motor manda el Program Change del slot (PC 0-15 = clip 1-16 en el
# canal de la pista) un compás antes de que llegue la escena, y la MC-101 lo cambia en
# su cuantización (Master Step Length; con 16 pasos cae justo en el uno).
ESQUEMA_SECCIONES["looper"] = {
    "activo": (bool, False, None, None),
    "salida": (str, "MC-101", None, None),
    "canal": (int, 4, 1, 16),
    "clip": (int, 0, 0, 16),                 # 0 = ningún loop (callado)
    "parar": (int, 0, 0, 16),                # slot vacío que se lanza para callar (0 = no calla)
    "cada": (int, 1, 1, 16),                 # compases: el loop entra en múltiplos de esto desde el Start
    "nivel": (int, 100, 1, 127),             # volumen de la pista al volver a sonar (callado sin slot vacío = CC 7 a 0)
}

# Scatter de la MC-101 en las subidas: cada pad de Scatter (1-16) es una nota 60-75 en el
# canal de control de la MC-101 (RX Scatter en ON). Suena mientras la nota está apretada.
# Es de la máquina, no de la escena: cada parte elige si lo usa y qué pads.
# Armonía del tema: la base que siguen las escenas (partes) que no tienen armonía propia.
# Cambiarla cambia todas esas partes; una parte con armonía propia (otra tonalidad) no se mueve.
ESQUEMA_SECCIONES["armonia_tema"] = dict(ESQUEMA_SECCIONES["musica"])

# Circuit Tracks por USB (programmer's reference v3): mezcla de sus sintes y filtro maestro.
# Va en las escenas (activo, envíos, filtro); la salida y el canal de proyecto son de la máquina.
# Envíos: CC 88/89 reverb y 111/112 delay de Synth 1/2 en el canal de proyecto (16); -1 = no lo
# toca. Al cambiar de escena van de a poco (`envios_compases`; 0 = de golpe).
# Filtro maestro: CC 74 en el canal de proyecto, 64 = apagado, menos = pasa bajos, más = pasa
# altos. En cada subida va de 64 a 64 ± `filtro_hasta` y vuelve a 64 en el drop (y en Stop).
ESQUEMA_SECCIONES["circuit"] = {
    "activo": (bool, False, None, None),
    "salida": (str, "Circuit", None, None),
    "canal_control": (int, 16, 1, 16),       # canal de proyecto de la Circuit
    "reverb_s1": (int, -1, -1, 127),
    "reverb_s2": (int, -1, -1, 127),
    "delay_s1": (int, -1, -1, 127),
    "delay_s2": (int, -1, -1, 127),
    "envios_compases": (int, 4, 0, 32),
    "subida_filtro": (bool, False, None, None),
    "filtro_tipo": (str, "pasa_altos", None, ("pasa_altos", "pasa_bajos")),
    "filtro_hasta": (int, 40, 1, 63),
    # Delay propio (goa/delay_circuit.py), va en las escenas. Vacío o -1 = no lo toca.
    "delay_figura": (str, "", None, ("", "n1_16", "n1_16p", "n1_8", "n1_8p", "n1_4")),
    "delay_feedback": (int, -1, -1, 127),
    "delay_width": (int, -1, -1, 127),
    "delay_ratio": (int, -1, -1, 12),
    "delay_slew": (int, -1, -1, 127),
}

# Qué número de sync del delay (0-35) es cada figura en la Circuit: de la máquina, no va en las
# escenas. -1 = todavía no lo buscaste (el sync no se manda).
ESQUEMA_SECCIONES["delay_sync"] = {k: (int, -1, -1, 35) for k in ("n1_16", "n1_16p", "n1_8", "n1_8p", "n1_4")}

# Delay para todo el tema (panel «Delay» de Vivo): prendido, manda sobre el de las escenas.
# No va en las escenas. Vacío o -1 = queda lo de la escena.
ESQUEMA_SECCIONES["delay_tema"] = {
    "activo": (bool, False, None, None),
    **{k: ESQUEMA_SECCIONES["circuit"][k] for k in ("delay_figura", "delay_feedback", "delay_width",
                                                     "delay_ratio", "delay_slew", "delay_s1", "delay_s2")},
}

# Efectos de cada sinte de la Circuit para todo el vivo (goa/fx_circuit.py). No va en las escenas. -1 = no se toca.
ESQUEMA_SECCIONES["fx_circuit"] = {k: (int, -1, -1, m) for k, m in fx_circuit.CLAVES.items()}

# Batería de la Circuit en los rises y fills (goa/bateria.py). Es de la máquina, no va en las
# escenas. `sample_d1..4`: el sample que tienes normalmente en cada Drum (-1 = no lo sé): solo
# si lo sabe, Yantra cambia el sample de ese Drum durante la transición y lo devuelve al final.
# `rise_libre`: el rise (por nombre) que usa la subida del botón o del nano en modo libre.
ESQUEMA_SECCIONES["bateria"] = {
    "salida": (str, "Circuit", None, None),
    "canal": (int, 10, 1, 16),
    "sample_d1": (int, -1, -1, 63),
    "sample_d2": (int, -1, -1, 63),
    "sample_d3": (int, -1, -1, 63),
    "sample_d4": (int, -1, -1, 63),
    "rise_libre": (str, "", None, None),
}

# Kit de la MC-101 (pista Drum: baterías extra y FX): las notas de cada pad para los apoyos de
# entrada de las partes. Por defecto pad 1 = nota 36 … pad 16 = nota 51 (kit «Kit_MC101_Final»:
# 1 caja de redoble, 3 bombo de fill, 7 crash, 8 impacto, 11 crash al revés).
ESQUEMA_SECCIONES["kit"] = {
    "activo": (bool, False, None, None),
    "salida": (str, "MC-101", None, None),
    "canal": (int, 3, 1, 16),
    "nota_redoble": (int, 36, 0, 127),
    "nota_bombo": (int, 38, 0, 127),
    "nota_crash": (int, 42, 0, 127),
    "nota_impacto": (int, 43, 0, 127),
    "nota_reverso": (int, 46, 0, 127),
    "reverso_pasos": (int, 16, 1, 64),   # cuánto antes del uno empieza el crash al revés (su largo en semicorcheas)
    "fuerza": (int, 110, 1, 127),
}

ESQUEMA_SECCIONES["scatter"] = {
    "salida": (str, "MC-101", None, None),
    "canal": (int, 16, 1, 16),               # canal de control de la MC-101
    "fuerza": (int, 100, 1, 127),
}

# Controlador (Korg nanoKONTROL2 en modo CC): cada canal maneja un motor y el transporte
# las escenas. Ver goa/control.py.
ESQUEMA_SECCIONES["control"] = {
    "activo": (bool, False, None, None),
    "puerto": (str, "nanoKONTROL2", None, None),
    "canal": (int, 1, 1, 16),                # canal MIDI global del nanoKONTROL2
    "luces": (bool, True, None, None),       # prende sus botones (LED Mode External)
    "subida": (int, 8, 1, 32),               # compases de la subida del botón REC
}
# Qué motor maneja cada canal del nano (goa/control.py): "pads", "bajo", "sec:<nombre>",
# "dialogo", "fx", "texturas", "looper", "obertura", "tocado", "circuit" o "" (nada). Y qué
# mueven su fader y su perilla ("" = lo de fábrica de ese motor; ver control.OPCIONES).
for _n, _motor in enumerate(("pads", "bajo", "sec:A", "sec:B", "dialogo", "fx", "texturas", "looper"), 1):
    ESQUEMA_SECCIONES["control"][f"canal{_n}"] = (str, _motor, None, None)
    ESQUEMA_SECCIONES["control"][f"fader{_n}"] = (str, "", None, None)
    ESQUEMA_SECCIONES["control"][f"perilla{_n}"] = (str, "", None, None)

# Tocado: el secuenciador que se toca con el teclado de la MicroFreak (goa/tocado.py).
ESQUEMA_SECCIONES["tocado"] = {
    "activo": (bool, False, None, None),
    "salida": (str, "FM-1", None, None),
    "canal": (int, 4, 1, 16),
    "programa": (int, 0, 0, 128),
    "modo": (str, "una_tecla", None, ("una_tecla", "contorno")),
    "estilo": (str, "rolling", None, ("rolling", "galope", "arpegio3", "acido", "psy_chill", "euclidiano",
                                      "largas", "ambient", "clasico", "psytrance", "marbles")),   # los de las secuencias
    "octava": (int, 0, -4, 4),
    "pasos": (int, 16, 1, 128),              # largo de la grabación que queda en loop (semicorcheas, hasta 8 compases)
    "cuantizar": (str, "estricta", None, ("estricta", "suave", "swing", "libre")),
    "grilla": (int, 16, 8, 16),              # cuantizar a semicorcheas (16) o a corcheas (8)
    "seed": (str, "TC-0001", None, None),
    "loop": (str, "", None, 60000),          # lo grabado (JSON, lo escribe el motor): va en escenas y proyecto
}

# Teclado de la MicroFreak por USB, para tocar en vivo a través del motor (goa/teclado.py).
# Con Local Off en la MicroFreak sus perillas no le cambian el sonido: el motor recibe
# sus CC (Knob send CCs = On) y se los devuelve por USB en el canal en que suena.
ESQUEMA_SECCIONES["teclado"] = {
    "activo": (bool, False, None, None),
    "puerto": (str, "MicroFreak", None, None),
    "canal": (int, 10, 1, 16),               # Output chan de la MicroFreak
    "perillas": (bool, True, None, None),    # devolverle sus perillas (con Local Off)
    "canal_sinte": (int, 3, 1, 16),          # canal en que suena la MicroFreak (el del pad)
}

# Stomp: el pedal Zoom MultiStomp con MIDISTOMP por USB (goa/stomp.py). «cadena» (JSON) son los
# efectos de cada posición del pedal con sus perillas: Yantra la escribe en el patch borrador. Con
# modo «patch» carga un patch guardado en el pedal. Va en las escenas (menos puerto, borrador,
# reloj y presets); «presets» (JSON) son los presets guardados en Yantra.
ESQUEMA_SECCIONES["stomp"] = {
    "activo": (bool, False, None, None),
    "puerto": (str, "ZOOM MS", None, None),
    "borrador": (int, 49, 1, 50),
    "reloj": (bool, True, None, None),
    "modo": (str, "cadena", None, ("cadena", "patch")),
    "patch": (int, 1, 1, 50),
    "cadena": (str, "[]", None, 3000),
    "presets": (str, "[]", None, 30000),
    # False: la escena usa el Stomp del tema (stomp_tema). True: tiene el suyo.
    "propio": (bool, False, None, None),
}
MAX_PRESETS_STOMP = 48
# Stomp del tema: lo que suena en las partes sin Stomp propio. Cambiarlo cambia todas esas partes.
CLAVES_STOMP_TEMA = ("activo", "modo", "patch", "cadena")
ESQUEMA_SECCIONES["stomp_tema"] = {k: ESQUEMA_SECCIONES["stomp"][k] for k in CLAVES_STOMP_TEMA}


def _limpiar_stomp(st):
    from . import stomp
    st["cadena"] = stomp.validar_cadena(st["cadena"])
    try:
        lista = json.loads(st["presets"] or "[]")
    except ValueError:
        lista = []
    limpios = []
    for p in (lista if isinstance(lista, list) else [])[:MAX_PRESETS_STOMP]:
        if not isinstance(p, dict):
            continue
        modo = p.get("modo") if p.get("modo") in ("cadena", "patch") else "cadena"
        try:
            patch = max(1, min(50, int(p.get("patch", 1))))
        except (TypeError, ValueError):
            patch = 1
        cadena = p.get("cadena")
        cadena = stomp.cadena_de(cadena if isinstance(cadena, str) else json.dumps(cadena or []))
        limpios.append({"nombre": str(p.get("nombre") or "Preset").strip()[:24] or "Preset", "modo": modo,
                        "patch": patch, "cadena": cadena})
    texto = json.dumps(limpios, ensure_ascii=False, separators=(",", ":"))
    if len(texto) > 30000:
        raise ConfigError("Demasiados presets del Stomp")
    st["presets"] = texto


# Modo canción: la canción es una lista de partes (intro, build, groove...), cada una
# con sus compases, la escena que suena y su curva de energía. Ver forma.py.
ESQUEMA_SECCIONES["cancion"] = {
    "activa": (bool, False, None, None),     # False = modo libre (como siempre)
    "nombre": (str, "Mi canción", None, None),
    "al_final": (str, "repetir", None, ("repetir", "quedarse")),  # como la cadena de escenas de la Circuit
    # Loop de partes (como una cadena de escenas en la Circuit): al dar Play parte en
    # «loop_desde» y repite hasta «loop_hasta» (índices de partes; -1 = sin loop).
    "loop_desde": (int, -1, -1, 31),
    "loop_hasta": (int, -1, -1, 31),
}
ESQUEMA_PARTE = {
    "nombre": (str, "Parte", None, None),
    "compases": (int, 16, 1, 256),
    "escena": (int, -1, -1, forma.MAX_ESCENAS - 1),  # -1 = sigue lo que suena
    "energia": (float, 0.5, 0.0, 1.0),               # energía al empezar la parte
    "energia_fin": (float, 0.5, 0.0, 1.0),           # y al terminarla
    "entrada": (str, "suave", None, ("suave", "golpe")),
    # Yantra 2: el tipo de la parte (lo trae la estructura del editor; vacío = se deduce del nombre)
    # y el apoyo con que entra, desde el kit de la MC-101 (sección «kit»; vacío = ninguno).
    "tipo": (str, "", None, ("", "intro", "intro_bombo", "groove", "build", "break", "rise", "climax", "bajada", "outro")),
    "apoyo": (str, "", None, ("", "auto", "crash", "impacto", "reverso", "redoble", "redoble_crash")),
    # Yantra 2: las voces que prendiste o apagaste a mano en la parte, en JSON ({"bajo": true,
    # "sec2": false}); el dado del tema las respeta. `dado_voces`: cómo las dejó el último dado
    # (para darse cuenta de lo que cambiaste después).
    "a_mano": (str, "", None, 2000),
    "dado_voces": (str, "", None, 2000),
    # Yantra 2 (opcional): en el paso 11 del último compás de la parte ANTERIOR, cada sinte que entra
    # en esta parte anticipa una nota suave (como en el ejemplo «B - con frases y entradas»).
    "anticipa": (bool, False, None, None),
    # Yantra 2 (opcional): la frase remata y resuelve: en la 2.ª mitad del último compás de esta
    # parte, la última nota de cada secuencia cae en la tónica (más cercana).
    "resolver": (bool, False, None, None),
    # Yantra 2 (opcional): cambios dentro de la parte, en JSON: [{"desde": compás, "hasta": compás
    # (sin incluir; omitido = hasta el final), "datos": {sección: {ajuste: valor}, "secuencia":
    # [{…}, …]}}]. Vacío = la escena de la parte suena igual los N compases.
    "cambios": (str, "", None, 8000),
    "pads_suben": (bool, False, None, None),         # los pads acompañan la subida (opcional)
    "roll": (bool, False, None, None),               # las secuencias hacen un roll al final
    "corte_bajo": (bool, False, None, None),         # el bajo se calla al final
    "tension": (bool, False, None, None),            # el último compás va a un acorde de tensión
    "hueco": (bool, False, None, None),              # el último tiempo, el motor en silencio
    "respiro": (int, 0, 0, 8),                       # los últimos N compases, el motor en silencio (0 = no)
    "riser": (bool, False, None, None),              # subida de FX en la parte (riser, filtros, stutter) y drop al terminar
    # Scatter de la MC-101 al final de la parte: suave desde `scatter_compases` antes del
    # final, intenso en los 2 últimos compases y extremo en el último tiempo (pad 0 = esa
    # etapa no suena). Se suelta justo en el uno de la parte siguiente.
    "scatter": (bool, False, None, None),
    "scatter_compases": (int, 4, 1, 32),
    "scatter_suave": (int, 1, 0, 16),
    "scatter_intenso": (int, 8, 0, 16),
    "scatter_extremo": (int, 16, 0, 16),
    # Cómo termina la parte (módulo «Rises y fills»): el tipo y la transición de cada clase.
    "final": (str, "nada", None, ("nada", "rise", "fill", "break", "fill_break")),
    "final_rise": (str, "", None, None),
    "final_fill": (str, "", None, None),
    "final_break": (str, "", None, None),
}
MAX_PARTES = 32

# --- Rises y fills: transiciones con nombre que eligen las partes («Final») ---
# Cada parte termina con nada, un rise, un fill, un break o fill + break. Lo que hace cada
# transición se edita una vez en el módulo «Rises y fills» y lo usan todas las partes que la
# eligen. Al normalizar, los apoyos de cada parte (riser, roll, hueco...) se copian desde su
# transición: el motor sigue leyendo los de la parte (ver _aplicar_transiciones).
ESQUEMA_RISE = {
    "nombre": (str, "Subida", None, None),
    "riser": (bool, True, None, None),               # subida de FX (riser, filtros, stutter) y drop
    "pads_suben": (bool, False, None, None),
    "roll": (bool, False, None, None),
    "corte_bajo": (bool, False, None, None),
    "tension": (bool, False, None, None),
    "hueco": (bool, False, None, None),
    "scatter": (bool, False, None, None),
    "scatter_compases": (int, 4, 1, 32),
    "scatter_suave": (int, 1, 0, 16),
    "scatter_intenso": (int, 8, 0, 16),
    "scatter_extremo": (int, 16, 0, 16),
}
# Batería de la Circuit (goa/bateria.py). Voces: «golpe» (redoble, claps) y «fx» (riser,
# reversa, toms, glitch), cada una con su Drum y sample (-1 = el que tenga el Drum; en fx,
# -2 = el que corresponde al tipo: riser, reversa, toms, zap/blip).
_BATERIA_COMUN = {
    "bateria_seed": (str, "lluvia", None, None),
    "bateria_variar": (bool, True, None, None),    # con la misma seed, cada vez cambia un poco
    "golpe_drum": (int, 2, 1, 4),
    "golpe_sample": (int, 22, -1, 63),             # snare roll
    "fx_drum": (int, 4, 1, 4),
    "fx_sample": (int, -2, -2, 63),
    "bateria_vel_desde": (int, 70, 1, 127),        # fuerza de los primeros golpes
    "bateria_vel_hasta": (int, 127, 1, 127),       # fuerza al final (justo antes del drop)
    # Entrada con crash: en el uno de la parte siguiente, un golpe en `crash_drum` con
    # `crash_sample` (40 = Crash). Cambia el sample solo si sabes el normal de ese Drum.
    "crash": (bool, False, None, None),
    "crash_drum": (int, 4, 1, 4),
    "crash_sample": (int, 40, -1, 63),
    "crash_vuelve": (int, 4, 1, 16),               # pasos hasta que el Drum vuelve a su sample (4 = un tiempo)
}
ESQUEMA_RISE.update({
    # Filtro compartido (goa/motor_filtro.py): los filtros de los que elijas parten cerrados
    # y se abren juntos hasta el drop. `filtro_quienes`: ids separados por coma: "circuit"
    # (filtro maestro), "circuit_s1", "circuit_s2", "bajo", "pads", "tocado", "sec:<nombre>".
    "filtro": (bool, False, None, None),
    "filtro_quienes": (str, "", None, 400),
    "filtro_compases": (int, 8, 1, 32),
    "filtro_desde": (int, 15, 0, 127),       # cerrado al empezar
    "filtro_hasta": (int, 127, 0, 127),      # en el drop (los que no tienen reposo propio se quedan ahí)
    "bateria": (str, "", None, ("", "seed", "redoble", "riser", "toms", "reversa", "glitch", "bombo")),
    "bateria_compases": (int, 4, 1, 32),            # los últimos N compases de la parte
    "bateria_intensidad": (float, 0.6, 0.0, 1.0),
    "bateria_pitch": (float, 0.5, 0.0, 1.0),
    "bateria_silencio": (int, 2, 0, 8),             # pasos sin sonido antes del drop
    **_BATERIA_COMUN,
})
ESQUEMA_FILL = {
    "nombre": (str, "Fill", None, None),
    "roll": (bool, True, None, None),
    "tension": (bool, False, None, None),
    "bateria": (str, "", None, ("", "seed", "redoble", "toms", "glitch", "claps", "bombo")),
    "bateria_largo": (int, 8, 2, 16),               # pasos al final de la parte (4 = un tiempo)
    **_BATERIA_COMUN,
}
ESQUEMA_BREAK = {
    "nombre": (str, "Break", None, None),
    "corte_bajo": (bool, False, None, None),
    "hueco": (bool, True, None, None),
    # Respiro: los últimos N compases el motor calla entero (la batería de la Circuit sigue lo
    # que diga su escena). En los temas analizados, 1 o 2 cortes de 4–8 compases antes de entradas.
    "respiro": (int, 0, 0, 8),
}
TRANSICIONES = {"rise": ESQUEMA_RISE, "fill": ESQUEMA_FILL, "break": ESQUEMA_BREAK}
FINALES = ("nada", "rise", "fill", "break", "fill_break")
MAX_TRANSICIONES = 32
# Los apoyos de la parte que vienen de su transición (todos se recalculan al normalizar).
APOYOS = ("riser", "pads_suben", "roll", "corte_bajo", "tension", "hueco", "scatter",
          "scatter_compases", "scatter_suave", "scatter_intenso", "scatter_extremo", "respiro")

ESQUEMA_ESCENA = {
    "nombre": (str, "Escena", None, None),
    "energia": (float, 0.5, 0.0, 1.0),
    # False: su armonía es la del tema (armonia_tema). True: tiene la suya (la de sus datos).
    # Sin la clave (escenas de antes) es True: suena igual que siempre.
    "armonia_propia": (bool, True, None, None),
}
MAX_DATOS_ESCENA = 60000

# Un clip de diálogo guarda la conversación completa, con quién llama y los destinos,
# para que al lanzarlo entre tal como se armó. Las voces van con prefijo para que
# quede plano en el archivo: llamada_salida, respuesta_escala...
VOCES = ("llamada", "respuesta")
ESQUEMA_CLIP_DIALOGO = dict(
    {"nombre": (str, "Diálogo", None, None)},
    **{k: v for k, v in ESQUEMA_SECCIONES["dialogo"].items() if k != "activo"},
    **{f"{voz}_{k}": v for voz in VOCES for k, v in ESQUEMA_SECCIONES[voz].items()},
    con_variante=(bool, True, None, None),
)

# Déjà vu (goa/dejavu.py), igual en secuencias, bajo, pads y Tocado: apagado, la perilla
# (0 = siempre nuevo, 50 % = loop fijo, más = saltos dentro del loop) y el largo del loop.
ESQUEMA_DEJAVU = {
    "dejavu": (bool, False, None, None),
    "dejavu_valor": (float, 0.5, 0.0, 1.0),
    "dejavu_largo": (int, 4, 1, 16),
}

ESQUEMA_SECUENCIA = {
    "nombre": (str, "A", None, None),
    "disparo": (int, 0, 0, 16),
    "activa": (bool, True, None, None),
    "salida": (str, "FM-1", None, None),
    "canal": (int, 1, 1, 16),
    "programa": (int, 0, 0, 128),
    # Cómo viene el parche: al cargarlo (y cada vez que cambian) se mandan el corte y la
    # resonancia del filtro por CC (cc_filtro y cc_resonancia). -1 = no los toca.
    "parche_corte": (int, -1, -1, 127),
    "parche_resonancia": (int, -1, -1, 127),
    "cc_resonancia": (int, 71, 0, 127),
    "genero": (str, "goa", None, generos.ORDEN),
    "armonia": (str, "general", None, armonia.MODOS_MOTOR),
    "estilo": (str, "rolling", None, generador.ESTILOS),
    "posicion": (str, "offbeat", None, generador.POSICIONES),
    "relacion": (str, "unisono", None, tuple(generador.RELACIONES)),
    "octava": (int, 0, -4, 4),
    "octava_mano": (int, 0, -3, 3),   # tu ajuste de octava: se suma y ninguna seed lo toca
    "techo": (int, 127, 36, 127),           # nota más alta: lo que pasa baja de octava (127 = sin techo)
    "doble": (str, "", None, ("", "tercera", "cuarta", "quinta", "sexta", "octava")),  # voz paralela
    "deslices": (float, 0.0, 0.0, 1.0),       # notas de gracia, ligados y notas que respiran (0 = apagado)
    "corrimiento": (int, 0, 0, 15),           # el patrón entra N semicorcheas tarde
    "complementar": (float, 0.0, 0.0, 1.0),   # calla donde ataca la primera secuencia (100 % = hocket)
    "complementa": (str, "", None, None),   # a cuál secuencia complementa (nombre; vacío = la primera activa)
    "separar": (bool, False, None, None),     # evita segundas, séptimas y tritonos con la primera secuencia
    "raga": (str, "", None, raga.NOMBRES),     # "" = sin raga · bhairav, bhairavi, todi, marwa, hijaz
    "raga_escala": (bool, True, None, None),   # la raga cambia también la escala y cierra con su frase; False: solo adorna, en la escala que haya
    "ornamentos": (float, 0.5, 0.0, 1.0),     # cuánto adorna la raga: kan, meend, gamak, andolan
    "bend_rango": (int, 12, 0, 24),           # semitonos del pitch bend del sinte (0 = no usa pitch bend)
    "largo": (int, 16, 2, 64),
    "gate": (float, 0.55, 0.05, 1.0),
    "pedal": (float, 0.5, 0.0, 1.0),
    # Goa clásico (solo ese estilo): figura, frase de 2 o 4 compases, cuánto cambia la
    # respuesta, largo del ciclo (0 = lo elige la seed) y octavas que abarca el ciclo.
    "figura": (str, "auto", None, generador.FIGURAS_CON_AUTO),
    "frase": (int, 2, 2, 4),
    "remate": (float, 0.5, 0.0, 1.0),
    "zenon": (float, 0.0, 0.0, 1.0),          # frases con la nota larga zenon (justo después del bombo)
    "caida": (int, 0, 0, 24),                 # semitonos que cae la nota larga con el pitch bend (0 = no cae)
    "arco": (float, 0.0, 0.0, 1.0),           # notas largas que suben y vuelven con el pitch bend
    "arco_alto": (int, 12, 1, 24),            # cuánto sube el arco (semitonos)
    "ciclo": (int, 0, 0, 7),
    "registro": (int, 2, 1, 3),
    "variar": (float, 0.0, 0.0, 1.0),       # respuestas distintas en cada vuelta de la frase (0 = siempre la misma)
    "huecos": (float, 0.0, 0.0, 1.0),       # psytrance: de la máscara de riff más llena a la más vacía
    # Psytrance «piano» (generador.piano_psy): golpes de notas del acorde en un ciclo de 4 compases.
    "piano_forma": (str, "seed", None, ("seed",) + generador.FORMAS_PIANO),
    "piano_ritmo": (str, "seed", None, ("seed",) + generador.RITMOS_PIANO),
    "piano_notas": (int, 4, 2, 5),
    "piano_golpes": (int, 1, 1, 4),
    "piano_separacion": (int, 1, 1, 4),        # semicorcheas entre nota y nota (1 = pegadas)
    "piano_desplazar": (int, 0, -8, 7),        # desde el centro de su espacio
    "piano_ajuste": (str, "tiempo", None, tuple(generador.AJUSTES_PIANO)),
    "piano_suena": (str, "medio", None, tuple(generador.SUENA_PIANO)),
    "piano_inicio": (int, 0, 0, 3),            # en qué compás del ciclo de 4 empieza
    "piano_melancolia": (float, 0.6, 0.0, 1.0),
    "piano_psy": (float, 0.5, 0.0, 1.0),
    "piano_rango": (str, "compacto", None, generador.RANGOS_PIANO),
    # Figura «melodía» (psytrance): el lead, la voz cantante (goa/lead.py). El remate usa «remate» como fuerza.
    "lead_tipo": (str, "auto", None, ("auto",) + lead.TIPOS + ("noventa", "psy")),
    "lead_tension": (float, 0.3, 0.0, 1.0),
    "lead_resolucion": (str, "tonica", None, lead.RESOLUCIONES),
    "lead_remate": (str, "auto", None, ("auto", "") + lead.REMATES),
    "lead_adornos": (float, 0.5, 0.0, 1.0),
    "lead_tonica": (float, 0.5, 0.0, 1.0),        # largas y fuertes que caen en la tónica (sin tocar tensiones ni cierres)
    # Lead 90s (goa/lead90.py): célula impar, A A' A B, pedal y saltos, contra el bombo, aire para el delay, evolución.
    "lead90_celula": (str, "auto", None, lead90.CELULAS),
    "lead90_ciclo": (int, 1, 1, 4),
    "lead90_pedal": (float, 0.4, 0.2, 0.6),
    "lead90_saltos": (float, 0.6, 0.0, 1.0),
    "lead90_silencio": (float, 0.25, 0.1, 0.45),
    "lead90_slides": (float, 0.25, 0.0, 0.5),
    "lead90_fusas": (float, 0.12, 0.0, 0.4),
    "lead90_largo": (int, 32, 16, 32),
    "lead90_fase": (str, "evoluciona", None, lead90.FASES),
    "lead90_filtro": (bool, True, None, None),
    "lead90_ritmo": (str, "sincopado", None, lead90.RITMOS),
    "lead90_respiros": (str, "auto", None, lead90.RESPIROS),
    "lead90_tonica": (float, 0.75, 0.0, 1.0),     # largas y fuertes que caen en la tónica
    # Lead Psy (goa/leadpsy.py): silencio activo, golpe ancla, pregunta y respuesta, raíz, ráfagas, corte del 16.
    "leadpsy_ritmo": (str, "sincopado", None, leadpsy.RITMOS),
    "leadpsy_rol": (str, "ambos", None, leadpsy.ROLES),
    "leadpsy_ancla": (str, "15", None, leadpsy.ANCLAS),
    "leadpsy_raiz": (float, 0.6, 0.55, 0.9),
    "leadpsy_silencio": (float, 0.52, 0.45, 0.6),
    "leadpsy_disparos": (float, 0.4, 0.0, 1.0),
    "leadpsy_rafagas": (float, 0.6, 0.0, 1.0),
    "leadpsy_tipo_rafaga": (str, "auto", None, leadpsy.RAFAGAS),
    "leadpsy_caidas": (float, 0.5, 0.0, 1.0),
    "leadpsy_largo": (int, 16, 16, 32),
    "leadpsy_fase": (str, "evoluciona", None, leadpsy.FASES),
    "leadpsy_filtro": (bool, True, None, None),
    "leadpsy_respiros": (str, "auto", None, leadpsy.RESPIROS),
    "leadpsy_cortas": (float, 0.55, 0.25, 0.8),   # largo de las cortas (fracción de la semicorchea)
    "leadpsy_largas": (float, 0.5, 0.0, 1.0),     # cuántas ligadas (nunca dos pegadas; 0 = ninguna)
    "leadpsy_variacion": (float, 0.5, 0.0, 1.0),  # hipnosis (todo se repite) ↔ creatividad (respuestas y preguntas cambian)
    "seed": (str, "goa", None, None),
    "ancla": (str, "", None, 200),   # módulos que decide la seed (goa/anclas.py)
    # Biblioteca (estilo «biblioteca», goa/biblioteca.py): un loop de tus MIDIs en grados.
    "bib_clip": (str, "", None, None),        # id del clip fijado ("" = lo elige la seed entre los del tipo y pack)
    "bib_tipo": (str, "", None, ("",) + biblioteca.TIPOS),
    "bib_pack": (str, "", None, None),        # "" = todos los packs
    "bib_voz": (str, "alta", None, biblioteca.VOCES),   # en los acordes: la voz de arriba o la de abajo
    "bib_notas": (str, "escala", None, biblioteca.NOTAS),   # escala del tema o intervalos exactos del MIDI
    "bib_tal_cual": (bool, False, None, None),  # «como viene»: sin mutación ni variaciones (la armonía sí lo mueve)
    "bib_desde": (int, 0, 0, 7),              # compás del clip donde empieza el tramo
    "bib_compases": (int, 0, 0, 8),           # compases del tramo (0 = el clip entero)
    # Flautas (estilo «flauta», goa/flautas.py): frases de 8 compases que respiran.
    "flauta_tipo": (str, flautas.TIPOS[0], None, flautas.TIPOS),
    "flauta_escala": (str, flautas.ESCALAS[0], None, flautas.ESCALAS),      # Hijaz, o la escala del tema
    "flauta_adornos": (float, 0.5, 0.0, 1.0),                    # notas de gracia y trinos
    "flauta_deslices": (float, 0.4, 0.0, 1.0),                   # notas ligadas (el sinte desliza si tiene glide)
    # Ácido TD-3 (estilo «acidotd3», goa/acidotd3.py): línea de 303 por seed, o una madre que la seed varía.
    "atd3_madre": (str, "", None, ("", "maros") + tuple(m[0] for m in acidotd3.MADRES)),   # "" = línea nueva por seed
    "atd3_cambia": (float, 0.3, 0.0, 1.0),                       # con madre: cuánto se aleja (0 = tal cual)
    "atd3_slides": (float, 0.5, 0.0, 1.0),                       # 0.5 = como se escribió
    "atd3_acentos": (float, 0.5, 0.0, 1.0),
    "atd3_locura": (float, 0.5, 0.0, 1.0),                       # línea nueva: hipnótica ↔ desatada
    "atd3_pulso": (str, "recto", None, acidotd3.PULSOS),         # recto: 16 semicorcheas, corto y sin silencios; aire: como se votó
    "atd3_octavas": (float, 0.3, 0.0, 1.0),                      # estilo MarOS: saltos de octava (1 = como en el x0xb0x)
    "atd3_guia": (str, "yantra", None, acidotd3.GUIAS),          # la escala del tema o los semitonos escritos
    # Goa to Psytrance (estilo «goapsy», goa/goapsy.py): una línea de molde y su variación según el tipo.
    "goapsy_tipo": (str, "", None, ("",) + goapsy.TIPOS),        # "" = lo elige la seed
    "goapsy_molde": (str, "", None, 24),                         # id del molde fijado ("" = la seed)
    "goapsy_cambio": (str, "todo", None, goapsy.CAMBIOS),        # nada (el molde) · final · medio · todo
    "goapsy_filtro": (str, "molde", None, goapsy.FILTROS),       # la curva del molde, una rampa o ninguna
    "goapsy_filtro_min": (int, 35, 0, 127),
    "goapsy_filtro_max": (int, 100, 0, 127),
    "goapsy_techo": (int, 24, 7, 48),                            # la nota más alta, en semitonos sobre la raíz
    "goapsy_guia": (str, "yantra", None, goapsy.GUIAS),          # la escala del tema o los intervalos del molde
    # PsyGoaEngine (estilo «psygoa», goa/psygoa/): los 14 especialistas de Gemini, tal como suenan en el original.
    "psygoa_modo": (str, "narrative_talking_lead", None, None),   # id del especialista (goa.psygoa.modos())
    "psygoa_compases": (int, 8, 1, 32),
    "psygoa_variacion": (str, "A", None, ("A", "B", "C", "D")),
    "psygoa_escala": (str, "", None, None),            # "" = la que elige el modo con la seed
    "psygoa_macros": (str, "", None, None),            # JSON {"m1": 0.5, ...}; "" = los de la seed
    "psygoa_vincular": (bool, True, None, None),
    "psygoa_guia": (str, "yantra", None, ("yantra", "original")),   # yantra: escala y armonía del tema; original: alturas tal cual       # la seed también decide escala y macros, como en el original
    "mutacion": (float, 0.0, 0.0, 1.0),
    "mutar_cada": (int, 8, 1, 64),
    "turno": (str, "", None, ("", "impares", "pares", "frase", "remate", "dos", "dos_b")),   # Yantra 2 (opcional): toca solo en los compases impares (pregunta) o pares (respuesta)
    "respuesta_par": (float, 0.0, 0.0, 1.0),  # en el 2.º compás de cada par, el último tiempo cambia de notas
    "gestos": (float, 0.0, 0.0, 1.0),         # frase de 8 compases: algo distinto en cada uno y los silencios de la densidad en otro lugar (0 = el compás se repite tal cual)
    "operadores": (float, 0.0, 0.0, 1.0),     # variación del motivo al final de la frase (0 = apagada)
    "operador_frase": (int, 4, 1, 16),        # compases de la frase (el último lleva la variación)
    # Eco MIDI (del hilo de Gearspace: el delay de 3/16 es el efecto n.º 1 del Goa): repite cada
    # nota más suave, en los huecos del patrón. Sirve para los sintes sin delay propio.
    "eco": (str, "no", None, ("no", "3/16", "1/8", "1/4", "3/8")),
    "eco_repeticiones": (int, 2, 1, 4),
    "eco_caida": (float, 0.4, 0.1, 0.9),      # cuánto baja la velocidad en cada repetición
    "eco_huecos": (bool, True, None, None),   # solo donde el patrón no toca (como se oye un delay en el mix)
    # Tresillo (el truco de Posford): 3 notas por tiempo que van de tresillos (1) a semicorcheas (0);
    # con «en la subida», el morph se hace solo: tresillos al empezar la subida, semicorcheas en el drop.
    "tresillo": (float, 0.0, 0.0, 1.0),
    "tresillo_subida": (bool, False, None, None),
    "mutacion_ritmo": (float, 0.0, 0.0, 1.0),
    **ESQUEMA_DEJAVU,
    "dejavu_cambio": (float, 0.4, 0.0, 1.0),  # Déjà vu: cuánto se aleja el material nuevo
    "dejavu_que": (str, "ambos", None, generador.QUE_DEJAVU),   # qué cambia en lo nuevo (lo otro queda trabado)
    "caracter": (str, "", None, generador.CARACTERES),   # carácter de la melodía ("" = el de siempre)
    "inercia": (float, 0.0, 0.0, 1.0),        # Narmour: tras un salto vuelve en contra (0 = apagada)
    "acido_estricto": (bool, False, None, None),  # Ácido 303 con las reglas del género (13-14 notas, 1-5-♭3-♭7)
    # Estilo Marbles (sección X de Marbles): forma de la nube de notas y cuántas suenan.
    "marbles_dispersion": (float, 0.5, 0.0, 1.0),
    "marbles_sesgo": (float, 0.5, 0.0, 1.0),
    "marbles_pasos": (float, 0.6, 0.0, 1.0),
    "marbles_notas": (float, 1.0, 0.0, 1.0),
    "arpegio": (str, "tres", None, ("tres", "variado")),   # Arpegio: ciclo de 3 notas, o ciclos de 3, 4 y 6
    # Canon: la secuencia lee a otra (idea de Fugue Machine).
    "canon": (bool, False, None, None),
    "canon_de": (int, 0, 0, 7),               # índice de la secuencia que lee (0 = A)
    "canon_retraso": (int, 4, 0, 64),         # semicorcheas de atraso
    "canon_velocidad": (str, "igual", None, generador.VELOCIDADES_CANON),
    "canon_direccion": (str, "adelante", None, ("adelante", "atras")),
    "canon_transporte": (int, 0, -14, 14),    # grados de la escala (7 = una octava)
    "canon_inversion": (bool, False, None, None),
    # Polimetría por parámetro (idea de Kria): ritmo y melodía con largos propios.
    "poli": (bool, False, None, None),
    "poli_ritmo": (int, 16, 1, 64),
    "poli_notas": (int, 5, 1, 32),
    "poli_avance": (str, "nota", None, generador.AVANCES_POLI),
    "semitono_vecina": (bool, False, None, None),  # la ♭2 solo como nota vecina que vuelve a la raíz
    "bloqueada": (bool, False, None, None),
    "director": (bool, True, None, None),   # el director (variación de Ajustes) la puede variar; las nuevas, no
    "sigue_energia": (bool, True, None, None),   # la energía de la parte le cambia densidad, acentos y fuerza; las nuevas, no
    "velocidad": (int, 96, 1, 127),
    "acento": (int, 124, 1, 127),
    "densidad": (float, 1.0, 0.0, 1.0),
    "gate_random": (float, 0.0, 0.0, 1.0),
    "vel_random": (float, 0.0, 0.0, 1.0),
    "swing": (float, 0.0, 0.0, 0.5),
    "slide": (float, 0.0, 0.0, 1.0),
    "acentos": (float, 0.0, 0.0, 1.0),
    # Acentos en ciclo (Beatnik Modular 001 «Trance & Goa»: redobles y pedales acentuados de a 3):
    # el acento cae cada N semicorcheas, contadas desde el inicio del tema y no desde el patrón,
    # así un ciclo de 3 cruza la barra y se realinea cada 3 compases. 0 = al azar (como siempre).
    "acentos_ciclo": (int, 0, 0, 16),
    "acentos_desfase": (int, 0, 0, 15),
    "acentos_octava": (float, 0.0, 0.0, 1.0),  # cuántas notas acentuadas del ciclo saltan a la octava
    "saltos": (float, 0.0, 0.0, 1.0),
    "repeticion": (float, 0.0, 0.0, 1.0),
    # Remate en fusas (igual que el del bajo): en el compás que cierra la frase, las notas del
    # último tiempo (y con más de 60 %, desde el tiempo 3) se parten en dos fusas, en crescendo.
    "fusas": (float, 0.0, 0.0, 1.0),
    "fusas_frase": (int, 4, 1, 16),
    "largas": (float, 0.0, 0.0, 1.0),
    "escala_color": (str, "", None, ("",) + tuple(ESCALAS_COLOR)),  # "" = la de Música
    "filtro": (bool, False, None, None),  # el molde filtra sus notas (apagado: suena todo)
    "molde": (str, "", None, None),  # filtro de 16 pasos: x = pasa, ? = a veces, - = bloquea
    "molde_prob": (float, 0.5, 0.0, 1.0),  # probabilidad de los «a veces»
    "recorrido": (str, "adelante", None, generador.RECORRIDOS),  # orden de los pasos: adelante, atrás, péndulo, al azar
    "pulso": (int, 1, 1, 8),   # semicorcheas por paso: 1 normal, 2 = ½, 4 = ¼, 8 = ⅛ (más lento)
    "molde_muta": (float, 0.0, 0.0, 1.0),   # el molde muta solo (cada «mutar cada» compases)
    "molde_estilo": (str, "goa", None, generador.ESTILOS_MOLDE),  # cómo arma y muta: goa o psy
    "semitono": (float, 0.0, 0.0, 1.0),  # cuánto aparece el ♭2 sobre la raíz en los pasos débiles
    "fx": (bool, False, None, None),         # el motor de FX la interviene: filtro y stutter en las subidas, glitches
    "cc_filtro": (int, 74, 0, 127),          # CC del filtro de su sinte
    "subida_filtro": (bool, False, None, None),  # el filtro se abre durante la subida (sin el FX)
    "subida_desde": (int, 20, 0, 127),       # dónde parte al empezar la subida
    "subida_hasta": (int, 127, 0, 127),      # cuánto queda abierto justo en el drop
    "subida_despues": (str, "vuelve", None, ("vuelve", "queda")),  # después del drop: al reposo o se queda
    "lfo": (bool, False, None, None),        # LFO de filtro por CC (opcional)
    "lfo_cc": (int, 74, 0, 127),             # 74 = corte, 71 = resonancia; 20 y 21 = wavetable A y B (FM-1 con Shrub)
    "lfo_forma": (str, "seno", None, ("seno", "triangulo", "sube", "baja", "azar")),
    "lfo_compases": (float, 4.0, 0.25, 32.0),  # una vuelta del LFO, en compases
    "lfo_min": (int, 30, 0, 127),
    "lfo_max": (int, 100, 0, 127),
    "lfo2": (bool, False, None, None),       # un segundo LFO (p. ej. resonancia junto al corte)
    "lfo2_cc": (int, 71, 0, 127),
    "lfo2_forma": (str, "triangulo", None, ("seno", "triangulo", "sube", "baja", "azar")),
    "lfo2_compases": (float, 8.0, 0.25, 32.0),
    "lfo2_min": (int, 20, 0, 127),
    "lfo2_max": (int, 80, 0, 127),
    "filtro_reposo": (int, 110, 0, 127),     # dónde vuelve el filtro después de la subida
    # Piano roll (estilo «roll»): las notas que toca (JSON, ver generador.roll_patron) y el
    # estado del editor (macros, notas fijas, pinceles) para volver a abrirlo igual.
    "roll": (str, "", None, 60000),
    "roll_estado": (str, "", None, 120000),
    # La seed escribe el step sequencer / piano roll (goa/roll_seed.py): `roll_gen` es la seed
    # que escribió lo que hay (si la seed cambia, se vuelve a escribir) y `roll_decide` lo que decide.
    "roll_seed": (bool, False, None, None),
    "roll_gen": (str, "", None, None),
    "roll_decide": (str, "ritmo,alturas,largos,articulacion,azar,adornos,filtro,variantes", None, 200),
    # «Desde un clip»: un clip tuyo que la seed respeta (su ritmo, largos y articulación); la
    # seed solo escribe otras alturas. Vacío = la seed escribe todo (lo de siempre).
    "roll_molde": (str, "", None, 60000),
    "bib_molde": (str, "", None, 24),   # id del clip de la biblioteca que dio el molde (para mostrarlo)
}

# El Tocado arma su melodía con una secuencia del estilo elegido: lleva los mismos
# ajustes de patrón que una secuencia (figura, frase, respuesta, raga…).
TOCADO_PATRON = ("genero", "figura", "frase", "remate", "variar", "ciclo", "registro", "huecos", "pedal",
                 "piano_forma", "piano_ritmo", "piano_notas", "piano_golpes", "piano_separacion", "piano_desplazar",
                 "piano_ajuste", "piano_suena", "piano_inicio", "piano_melancolia", "piano_psy", "piano_rango",
                 "lead_tipo", "lead_tension", "lead_resolucion", "lead_remate", "lead_adornos", "lead_tonica",
                 "lead90_celula", "lead90_ciclo", "lead90_pedal", "lead90_saltos", "lead90_silencio", "lead90_slides",
                 "lead90_fusas", "lead90_largo", "lead90_fase", "lead90_filtro", "lead90_ritmo", "lead90_respiros", "lead90_tonica",
                 "leadpsy_ritmo", "leadpsy_rol", "leadpsy_ancla", "leadpsy_raiz", "leadpsy_silencio", "leadpsy_disparos",
                 "leadpsy_rafagas", "leadpsy_tipo_rafaga", "leadpsy_caidas", "leadpsy_largo", "leadpsy_fase", "leadpsy_filtro",
                 "leadpsy_respiros", "leadpsy_cortas", "leadpsy_largas", "leadpsy_variacion",
                 "saltos", "raga", "raga_escala", "ornamentos", "escala_color", "semitono", "relacion", "acentos", "acento", "largo",
                 "acentos_ciclo", "acentos_desfase", "acentos_octava",
                 "caracter", "inercia", "semitono_vecina", "acido_estricto",
                 "marbles_dispersion", "marbles_sesgo", "marbles_pasos", "marbles_notas", "arpegio")
# Ajustes de una secuencia que el Tocado usa sin tocar el ritmo que grabaste: cómo toma
# la armonía, techo, voz doble, slide, mutación de notas, recorrido, fuerza al azar,
# filtro en la subida, FX y los dos LFO de filtro. Más los adaptados al loop (gate,
# densidad, repetición). No van los que deciden el ritmo (posición, corrimiento, molde,
# mutación de ritmo, swing): el ritmo es el tuyo.
TOCADO_EXTRA = ("armonia", "techo", "doble", "slide", "mutacion", "mutar_cada", "bloqueada", "recorrido",
                "vel_random", "gate", "gate_random", "densidad", "repeticion",
                "fx", "cc_filtro", "subida_filtro", "subida_desde", "subida_hasta", "subida_despues", "filtro_reposo",
                "lfo", "lfo_cc", "lfo_forma", "lfo_compases", "lfo_min", "lfo_max",
                "lfo2", "lfo2_cc", "lfo2_forma", "lfo2_compases", "lfo2_min", "lfo2_max")
for _clave in TOCADO_PATRON + TOCADO_EXTRA:
    ESQUEMA_SECCIONES["tocado"][_clave] = ESQUEMA_SECUENCIA[_clave]
# Los pads también tienen los dos LFO por CC (filtro u otro parámetro de su sinte).
for _clave in ("lfo", "lfo_cc", "lfo_forma", "lfo_compases", "lfo_min", "lfo_max",
               "lfo2", "lfo2_cc", "lfo2_forma", "lfo2_compases", "lfo2_min", "lfo2_max"):
    ESQUEMA_SECCIONES["pads"][_clave] = ESQUEMA_SECUENCIA[_clave]
# Largo de cada nota del loop: el tuyo (como lo tocaste) o el del estilo (su gate).
ESQUEMA_SECCIONES["tocado"]["largo_nota"] = (str, "tuyo", None, ("tuyo", "estilo"))
# Déjà vu, igual en todos: el bajo también elige cuánto cambia lo nuevo y qué queda trabado;
# en los pads (variación de la progresión) y el Tocado (tu ritmo) solo perilla y largo.
for _m in ("bajo", "pads", "tocado"):
    ESQUEMA_SECCIONES[_m].update(ESQUEMA_DEJAVU)
ESQUEMA_SECCIONES["bajo"]["dejavu_cambio"] = ESQUEMA_SECUENCIA["dejavu_cambio"]
ESQUEMA_SECCIONES["bajo"]["dejavu_que"] = ESQUEMA_SECUENCIA["dejavu_que"]


# Un clip guarda el carácter musical de una secuencia; el destino lo pone la fila
# del disparador donde se lanza.
CLAVES_DESTINO = ("disparo", "activa", "salida", "canal", "cc_filtro", "filtro_reposo")
ESQUEMA_CLIP = dict({k: v for k, v in ESQUEMA_SECUENCIA.items() if k not in CLAVES_DESTINO},
                    con_variante=(bool, True, None, None))  # False: al tocarlo, la secuencia conserva su seed

# Clips del bajo y de los pads: sus valores musicales (sin salida, canal ni nota larga), un
# nombre y si traen la variante (seed). Viven en clip_bajo y clip_pads.
RUTEO_MOTOR = ("activo", "salida", "canal", "disparo", "filtro_cc", "capa_canal")
LISTA_CLIPS = {"bajo": "clip_bajo", "pads": "clip_pads"}
ESQUEMA_CLIP_MOTOR = {m: dict({"nombre": (str, "Clip", None, None)},
                              **{k: v for k, v in ESQUEMA_SECCIONES[m].items() if k not in RUTEO_MOTOR},
                              con_variante=(bool, True, None, None))
                      for m in LISTA_CLIPS}


class ConfigError(ValueError):
    pass


def _valor(clave, valor, esquema):
    tipo, defecto, minimo, extra = esquema
    if valor is None:
        return defecto
    try:
        if tipo is bool:
            if isinstance(valor, str):
                valor = valor.lower() in ("true", "1", "si", "sí")
            return bool(valor)
        valor = tipo(valor)
    except (TypeError, ValueError):
        raise ConfigError(f"Valor inválido para {clave}: {valor!r}")
    if tipo is str:
        # Los textos se cortan a 40 caracteres; un número como máximo pide otro largo
        # (el loop del Tocado guarda sus notas en JSON).
        valor = valor.strip()[:extra if isinstance(extra, int) and not isinstance(extra, bool) else 40]
        if isinstance(extra, tuple) and valor not in extra:
            raise ConfigError(f"{clave} debe ser una de: {', '.join(extra)}")
        return valor
    if minimo is not None and extra is not None:
        valor = max(minimo, min(extra, valor))
    return valor


TOCADO_ESTILOS_0_64 = {"goa": "rolling", "mantra": "arpegio3", "raga": "clasico", "bajo": "galope"}


def normalizar(cfg):
    """Devuelve una configuración limpia y completa, o lanza ConfigError."""
    if not isinstance(cfg, dict):
        raise ConfigError("La configuración debe ser un objeto")
    limpia = {}
    if isinstance(cfg.get("pads"), dict) and cfg["pads"].get("progresion") == "aleatoria":
        # «Al azar» ya no es una progresión del menú: es una casilla que varía la elegida.
        cfg = dict(cfg, pads=dict(cfg["pads"], progresion="i_bII", azar=True))
    if isinstance(cfg.get("bajo"), dict) and cfg["bajo"].get("estilo") in bajo.ALIAS:
        cfg = dict(cfg, bajo=dict(cfg["bajo"], estilo=bajo.ALIAS[cfg["bajo"]["estilo"]]))
    cfg = _migrar_moldes(cfg)
    if isinstance(cfg.get("tocado"), dict) and cfg["tocado"].get("estilo") in TOCADO_ESTILOS_0_64:
        # Los estilos propios del Tocado (0.64-0.65) pasan a los de las secuencias.
        cfg = dict(cfg, tocado=dict(cfg["tocado"], estilo=TOCADO_ESTILOS_0_64[cfg["tocado"]["estilo"]]))
    if isinstance(cfg.get("bajo"), dict) and cfg["bajo"].get("estilo") in ESTILOS_BAJO_RETIRADOS:
        # Un estilo de bajo que se sacó (deepnotic, 0.45): sigue con el más parecido.
        cfg["bajo"] = dict(cfg["bajo"], estilo=ESTILOS_BAJO_RETIRADOS[cfg["bajo"]["estilo"]])
    for seccion, esquema in ESQUEMA_SECCIONES.items():
        datos = cfg.get(seccion) or {}
        limpia[seccion] = {k: _valor(k, datos.get(k), e) for k, e in esquema.items()}
    for seccion in ("musica", "armonia_tema"):
        conjunto.limpiar(limpia[seccion])
    _limpiar_stomp(limpia["stomp"])
    if not isinstance(cfg.get("stomp_tema"), dict):
        # Configuraciones de antes: el Stomp del tema es el que suena.
        limpia["stomp_tema"] = {k: limpia["stomp"][k] for k in CLAVES_STOMP_TEMA}
    from . import stomp as _stomp
    limpia["stomp_tema"]["cadena"] = _stomp.validar_cadena(limpia["stomp_tema"]["cadena"])
    try:
        nombre_a_clase(limpia["musica"]["tonica"])
    except ValueError as e:
        raise ConfigError(str(e))
    secuencias = cfg.get("secuencia") or []
    if not isinstance(secuencias, list):
        raise ConfigError("secuencia debe ser una lista")
    limpia["secuencia"] = [
        {k: _valor(k, (s or {}).get(k), e) for k, e in ESQUEMA_SECUENCIA.items()}
        for s in secuencias[:MAX_SECUENCIAS]
    ]
    from . import roll_seed
    for s in limpia["secuencia"]:
        roll_seed.al_dia(s)   # la seed escribe el step sequencer: si cambió, queda escrito
    clips = cfg.get("clip") or []
    if not isinstance(clips, list):
        raise ConfigError("clip debe ser una lista")
    limpia["clip"] = [{k: _valor(k, (s or {}).get(k), e) for k, e in ESQUEMA_CLIP.items()}
                      for s in clips[:MAX_CLIPS]]
    clips = cfg.get("clip_dialogo") or []
    if not isinstance(clips, list):
        raise ConfigError("clip_dialogo debe ser una lista")
    limpia["clip_dialogo"] = [{k: _valor(k, (s or {}).get(k), e) for k, e in ESQUEMA_CLIP_DIALOGO.items()}
                              for s in clips[:MAX_CLIPS]]
    for motor, lista in LISTA_CLIPS.items():
        clips = cfg.get(lista) or []
        if not isinstance(clips, list):
            raise ConfigError(f"{lista} debe ser una lista")
        limpia[lista] = [{k: _valor(k, (s or {}).get(k), e) for k, e in ESQUEMA_CLIP_MOTOR[motor].items()}
                         for s in clips[:MAX_CLIPS]]
    escenas = cfg.get("escena") or []
    if not isinstance(escenas, list):
        raise ConfigError("escena debe ser una lista")
    limpia["escena"] = [_escena(e) for e in escenas[:forma.MAX_ESCENAS]]
    if limpia["forma"]["escena"] >= len(limpia["escena"]):
        limpia["forma"]["escena"] = -1
    partes = cfg.get("parte") or []
    if not isinstance(partes, list):
        raise ConfigError("parte debe ser una lista")
    limpia["parte"] = [{k: _valor(k, (p or {}).get(k), e) for k, e in ESQUEMA_PARTE.items()}
                       for p in partes[:MAX_PARTES]]
    for clase, esquema in TRANSICIONES.items():
        lista = cfg.get(clase) or []
        if not isinstance(lista, list):
            raise ConfigError(f"{clase} debe ser una lista")
        limpia[clase] = [{k: _valor(k, (t or {}).get(k), e) for k, e in esquema.items()}
                         for t in lista[:MAX_TRANSICIONES]]
    _migrar_finales(limpia, partes[:MAX_PARTES])
    _aplicar_transiciones(limpia)
    for p in limpia["parte"]:
        if p["escena"] >= len(limpia["escena"]):
            p["escena"] = -1
    if not isinstance(cfg.get("armonia_tema"), dict):
        _migrar_armonia_tema(limpia)
    from . import anclas   # aquí: anclas importa pads, bajo… que no deben importarse antes que config
    anclas.anclar_config(limpia)   # «La seed también decide» de cada motor
    return limpia


def _migrar_finales(cfg, crudas):
    """Partes de antes (sin «final»): sus apoyos pasan a transiciones con nombre. Las que
    tienen riser, scatter o pads que suben, a un rise; el roll y la tensión, a un fill; el
    corte de bajo y el hueco, a un break. Iguales comparten la misma. Suena igual que antes."""
    def buscar_o_crear(clase, valores, base):
        esquema = TRANSICIONES[clase]
        de_fabrica = {k: e[1] for k, e in esquema.items()}
        for t in cfg[clase]:
            if all(t[k] == v for k, v in valores.items()) and all(
                    t[k] == de_fabrica[k] for k in esquema if k not in valores and k != "nombre"):
                return t["nombre"]
        usados = {t["nombre"] for t in cfg[clase]}
        n = 1
        while f"{base} {n}" in usados:
            n += 1
        nueva = dict(de_fabrica, **valores, nombre=f"{base} {n}")
        cfg[clase].append(nueva)
        return nueva["nombre"]

    for parte, cruda in zip(cfg["parte"], crudas):
        # Con un final elegido manda su transición (también «nada»: los apoyos que traiga la
        # parte son copias de antes y se recalculan).
        if isinstance(cruda, dict) and "final" in cruda:
            continue
        if parte["riser"] or parte["scatter"] or parte["pads_suben"]:
            parte["final"] = "rise"
            parte["final_rise"] = buscar_o_crear("rise", {k: parte[k] for k in ESQUEMA_RISE if k in APOYOS}, "Subida")
            continue
        fill = parte["roll"] or parte["tension"]
        corte = parte["corte_bajo"] or parte["hueco"] or parte["respiro"]
        if fill:
            parte["final_fill"] = buscar_o_crear("fill", {k: parte[k] for k in ESQUEMA_FILL if k in APOYOS}, "Fill")
        if corte:
            parte["final_break"] = buscar_o_crear("break", {k: parte[k] for k in ESQUEMA_BREAK if k in APOYOS}, "Break")
        parte["final"] = "fill_break" if fill and corte else "fill" if fill else "break" if corte else "nada"


def _aplicar_transiciones(cfg):
    """Copia a cada parte los apoyos de su transición (el motor lee los de la parte). Si la
    transición elegida ya no existe, esa parte de su final queda sin apoyos."""
    por_nombre = {clase: {t["nombre"]: t for t in cfg[clase]} for clase in TRANSICIONES}
    for parte in cfg["parte"]:
        for k in APOYOS:
            parte[k] = ESQUEMA_PARTE[k][1]
        final = parte["final"]
        usar = []
        if final == "rise":
            usar.append(por_nombre["rise"].get(parte["final_rise"]))
        if final in ("fill", "fill_break"):
            usar.append(por_nombre["fill"].get(parte["final_fill"]))
        if final in ("break", "fill_break"):
            usar.append(por_nombre["break"].get(parte["final_break"]))
        for t in usar:
            if t:
                for k, v in t.items():
                    if k in APOYOS:
                        parte[k] = v


def _musica_de_escena(escena):
    datos = escena["datos"]
    datos = json.loads(datos) if isinstance(datos, str) else datos
    return {k: v for k, v in (datos.get("musica") or {}).items() if k in ESQUEMA_SECCIONES["musica"]}


def _migrar_armonia_tema(limpia):
    """Tema de antes de la armonía del tema (0.91): la base es la armonía que más se repite
    entre las escenas de sus partes (o la que suena, si no hay); las escenas con esa misma
    armonía la siguen y las demás quedan con la suya. Todo suena igual que antes."""
    usadas = [p["escena"] for p in limpia["parte"] if p["escena"] >= 0] or list(range(len(limpia["escena"])))
    completas = []
    for i in usadas:
        m = dict(limpia["musica"], **_musica_de_escena(limpia["escena"][i]))
        completas.append(json.dumps(m, sort_keys=True))
    if completas:
        base = json.loads(max(set(completas), key=lambda x: (completas.count(x), -completas.index(x))))
    else:
        base = dict(limpia["musica"])
    limpia["armonia_tema"] = {k: base[k] for k in ESQUEMA_SECCIONES["armonia_tema"]}
    for e in limpia["escena"]:
        e["armonia_propia"] = dict(limpia["musica"], **_musica_de_escena(e)) != limpia["armonia_tema"]


ESTILOS_BAJO_RETIRADOS = {"deepnotic": "offbeat"}


def _migrar_molde(d, prefijo=""):
    """Antes el molde era una guía (x = siempre nota, . = libre); ahora es un filtro que
    se prende y se apaga. Un molde pintado de antes queda prendido, y sus . pasan."""
    if not isinstance(d, dict) or prefijo + "filtro" in d:
        return d
    molde = str(d.get(prefijo + "molde") or "")
    if not set(molde) - {"."}:
        return d
    return dict(d, **{prefijo + "filtro": True, prefijo + "molde": molde.replace(".", "x")})


def _migrar_moldes(cfg):
    cfg = dict(cfg)
    for voz in VOCES:
        cfg[voz] = _migrar_molde(cfg.get(voz))
    for lista in ("secuencia", "clip"):
        if isinstance(cfg.get(lista), list):
            cfg[lista] = [_migrar_molde(x) for x in cfg[lista]]
    if isinstance(cfg.get("clip_dialogo"), list):
        clips = []
        for c in cfg["clip_dialogo"]:
            for voz in VOCES:
                c = _migrar_molde(c, voz + "_")
            clips.append(c)
        cfg["clip_dialogo"] = clips
    return cfg


def _escena(e):
    """Una escena: nombre, energía y su foto (JSON, ver forma.foto)."""
    if not isinstance(e, dict):
        raise ConfigError("Escena inválida")
    limpia = {k: _valor(k, e.get(k), esq) for k, esq in ESQUEMA_ESCENA.items()}
    datos = e.get("datos", "{}")
    if not isinstance(datos, str):
        datos = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    if len(datos) > MAX_DATOS_ESCENA:
        raise ConfigError("Escena demasiado grande")
    try:
        if not isinstance(json.loads(datos), dict):
            raise ValueError
    except ValueError:
        raise ConfigError(f"La escena {limpia['nombre']} está dañada")
    limpia["datos"] = datos
    return limpia


def clip_de(secuencia, nombre, variante=True):
    """El carácter musical de una secuencia, listo para guardarse como clip.
    variante=False: guarda todo menos la seed (al tocarlo, la secuencia sigue con la suya)."""
    clip = {k: secuencia[k] for k in ESQUEMA_CLIP if k in secuencia}
    clip["nombre"] = nombre.strip()[:40] or secuencia.get("nombre", "Clip")
    clip["con_variante"] = bool(variante)
    return clip


def clip_de_motor(cfg, motor, nombre, variante=True):
    """Lo que suena en el bajo o los pads, listo para guardarse como clip."""
    seccion = cfg[motor]
    clip = {k: seccion[k] for k in ESQUEMA_CLIP_MOTOR[motor] if k in seccion}
    clip["nombre"] = nombre.strip()[:40] or "Clip"
    clip["con_variante"] = bool(variante)
    return clip


def con_clip_de_motor(seccion, clip):
    """La sección del bajo o los pads con el clip puesto: su salida, canal y si suena se quedan."""
    fuera = {"nombre", "con_variante"} | (set() if clip.get("con_variante", True) else {"seed"})
    return dict(seccion, **{k: v for k, v in clip.items() if k not in fuera})


def clip_aplicado(fila, clip):
    """La secuencia de la fila con el clip puesto (lo que suena al lanzarlo)."""
    fuera = {"nombre", "con_variante"} | (set() if clip.get("con_variante", True) else {"seed"})
    return dict(fila, **{k: v for k, v in clip.items() if k not in fuera}, activa=True)


def clip_de_dialogo(cfg, nombre, variante=True):
    """La conversación que está armada, lista para guardarse como clip."""
    clip = {"nombre": nombre.strip()[:40] or "Diálogo"}
    clip.update({k: v for k, v in cfg["dialogo"].items() if k != "activo"})
    for voz in VOCES:
        clip.update({f"{voz}_{k}": v for k, v in cfg[voz].items()})
    clip["con_variante"] = bool(variante)
    return clip


RUTEO_DIALOGO = ("disparo",) + tuple(f"{voz}_{k}" for voz in VOCES for k in ("salida", "canal"))


def dialogo_con_clip(cfg, clip):
    """Las secciones dialogo, llamada y respuesta con el clip puesto. Igual que en las secuencias,
    el bajo y los pads: salidas, canales y nota larga se quedan como están; sin variante, la seed también."""
    actual = clip_de_dialogo(cfg, "")
    fuera = {"nombre", "con_variante"} | set(RUTEO_DIALOGO) | (set() if clip.get("con_variante", True) else {"seed"})
    actual.update({k: v for k, v in clip.items() if k not in fuera and k in actual})
    return secciones_de_clip(actual)


def secciones_de_clip(clip):
    """De un clip de diálogo a las secciones dialogo, llamada y respuesta."""
    dialogo = {k: clip[k] for k in ESQUEMA_SECCIONES["dialogo"] if k in clip}
    dialogo["activo"] = True
    voces = {voz: {k: clip[f"{voz}_{k}"] for k in ESQUEMA_SECCIONES[voz]} for voz in VOCES}
    return dialogo, voces["llamada"], voces["respuesta"]


def _suenan_en_cancion(cfg):
    """Modo canción: qué motores (pads, bajo, diálogo) suenan en alguna parte, para
    abrir sus puertos desde el principio y no perder las primeras notas de la parte."""
    suenan = set()
    if not cfg.get("cancion", {}).get("activa"):
        return suenan
    for p in cfg.get("parte", []):
        if 0 <= p["escena"] < len(cfg["escena"]):
            try:
                datos = json.loads(cfg["escena"][p["escena"]]["datos"])
            except ValueError:
                continue
            for motor in ("pads", "bajo", "dialogo", "fx", "texturas", "looper", "obertura", "circuit"):
                if (datos.get(motor) or {}).get("activo"):
                    suenan.add(motor)
    return suenan


def salidas(cfg):
    """Todos los puertos de salida que usa la configuración (con el ruteo USB, las
    máquinas en vez del dongle)."""
    from .ruteo import salidas_ruteadas
    return salidas_ruteadas(cfg, _salidas(cfg))


def entrada_puerto(cfg):
    """El puerto de entrada según el ruteo."""
    r = cfg.get("ruteo") or {}
    return r.get("entrada_usb") or cfg["entrada"]["puerto"] if r.get("modo") == "usb" else cfg["entrada"]["puerto"]


def _salidas(cfg):
    claves = [s["salida"] for s in cfg["secuencia"]]
    cancion = _suenan_en_cancion(cfg)
    if (cfg.get("td3") or {}).get("activo"):
        claves.append(cfg["td3"]["salida"])
    if cfg["thru"]["activo"]:
        claves.append(cfg["thru"]["salida"])
    if cfg["pads"]["activo"] or "pads" in cancion:
        claves.append(cfg["pads"]["salida"])
    if cfg["bajo"]["activo"] or "bajo" in cancion:
        claves.append(cfg["bajo"]["salida"])
    if cfg["fx"]["activo"] or "fx" in cancion:
        claves.append(cfg["fx"]["salida"])
    if cfg["texturas"]["activo"] or "texturas" in cancion:
        claves.append(cfg["texturas"]["salida"])
    if cfg["obertura"]["activo"] or "obertura" in cancion:
        claves.append(cfg["obertura"]["salida"])
    if cfg["delay_tema"]["activo"] or fx_circuit.activo(cfg["fx_circuit"]):
        claves.append(cfg["circuit"]["salida"])
    if cfg["looper"]["activo"] or cfg["looper"]["clip"] or "looper" in cancion:   # apagado, sigue abierta para callarlo
        claves.append(cfg["looper"]["salida"])
    if cfg["tocado"]["activo"]:
        claves.append(cfg["tocado"]["salida"])
    if cfg["circuit"]["activo"] or "circuit" in cancion:
        claves.append(cfg["circuit"]["salida"])
    if any(t.get("bateria") for clase in ("rise", "fill") for t in cfg.get(clase, [])):
        claves.append(cfg["bateria"]["salida"])
    if any(t.get("filtro") and "circuit" in t.get("filtro_quienes", "") for t in cfg.get("rise", [])):
        claves.append(cfg["circuit"]["salida"])
    # Un canal del nano con el looper o la Circuit manda CC directo a su sinte: su salida
    # tiene que estar abierta aunque el motor esté apagado.
    if cfg["control"]["activo"]:
        for n in range(1, 9):
            ref = cfg["control"].get(f"canal{n}", "")
            if ref in ("looper", "circuit"):
                claves.append(cfg[ref]["salida"])
            elif ref in ("circuit_s1", "circuit_s2"):   # filtro y resonancia de los sintes de la Circuit
                claves.append(cfg["circuit"]["salida"])
    if any(p.get("scatter") for p in cfg.get("parte", [])) and cfg.get("cancion", {}).get("activa"):
        claves.append(cfg["scatter"]["salida"])
    if cfg["teclado"]["activo"] and cfg["teclado"]["perillas"]:
        claves.append(cfg["teclado"]["puerto"])  # para devolverle sus perillas
    if cfg["control"]["activo"] and cfg["control"]["luces"]:
        claves.append(cfg["control"]["puerto"])  # para prender sus botones
    if cfg["dialogo"]["activo"] or "dialogo" in cancion:
        if cfg["dialogo"]["modo"] == "motor":
            claves.append(cfg["llamada"]["salida"])
        claves.append(cfg["respuesta"]["salida"])
    return claves


def cargar(ruta):
    with open(ruta, "rb") as f:
        return normalizar(tomllib.load(f))


def _toml(valor):
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, (int, float)):
        return repr(valor)
    return json.dumps(valor, ensure_ascii=False)


def a_toml(cfg):
    lineas = ["# Configuración del motor Goa (guardada por la app).",
              "# Las opciones están explicadas en config.ejemplo.toml.", ""]
    for seccion in ESQUEMA_SECCIONES:
        lineas.append(f"[{seccion}]")
        lineas += [f"{k} = {_toml(v)}" for k, v in cfg[seccion].items()]
        lineas.append("")
    for s in cfg["secuencia"]:
        lineas.append("[[secuencia]]")
        lineas += [f"{k} = {_toml(v)}" for k, v in s.items()]
        lineas.append("")
    for s in cfg.get("clip", []):
        lineas.append("[[clip]]")
        lineas += [f"{k} = {_toml(v)}" for k, v in s.items()]
        lineas.append("")
    for lista in LISTA_CLIPS.values():
        for s in cfg.get(lista, []):
            lineas.append(f"[[{lista}]]")
            lineas += [f"{k} = {_toml(v)}" for k, v in s.items()]
            lineas.append("")
    for s in cfg.get("clip_dialogo", []):
        lineas.append("[[clip_dialogo]]")
        lineas += [f"{k} = {_toml(v)}" for k, v in s.items()]
        lineas.append("")
    for s in cfg.get("escena", []):
        lineas.append("[[escena]]")
        lineas += [f"{k} = {_toml(v)}" for k, v in s.items()]
        lineas.append("")
    for s in cfg.get("parte", []):
        lineas.append("[[parte]]")
        lineas += [f"{k} = {_toml(v)}" for k, v in s.items()]
        lineas.append("")
    for clase in TRANSICIONES:
        for s in cfg.get(clase, []):
            lineas.append(f"[[{clase}]]")
            lineas += [f"{k} = {_toml(v)}" for k, v in s.items()]
            lineas.append("")
    return "\n".join(lineas)


def guardar(ruta, cfg, texto=None):
    """Escritura atómica: nunca deja el archivo a medias, ni vacío si se corta la luz
    justo después (fsync antes de reemplazarlo). La versión anterior queda como
    `.respaldo`: si el archivo se daña, el motor arranca con ella (ver main.cargar_seguro)."""
    ruta = os.fspath(ruta)   # también una Path (los proyectos): antes, al sobrescribir, fallaba
    carpeta = os.path.dirname(os.path.abspath(ruta))
    fd, temporal = tempfile.mkstemp(dir=carpeta, prefix=".config-", suffix=".toml")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(a_toml(cfg) if texto is None else texto)   # `texto`: ya convertido (no dos veces)
        f.flush()
        os.fsync(f.fileno())
    if os.path.exists(ruta):
        try:
            os.replace(ruta, ruta + ".respaldo")
        except OSError:
            pass
    os.replace(temporal, ruta)
    try:
        d = os.open(carpeta, os.O_RDONLY)
        try:
            os.fsync(d)
        finally:
            os.close(d)
    except OSError:
        pass


# Lo que «Restaurar ajustes de fábrica» no toca: a dónde y cómo suena (salida, canal,
# programa, CCs del sinte), su nota larga, si está prendida, su nombre, el género del
# proyecto y la seed (el patrón propio de esa secuencia).
CONSERVAR_EN_FABRICA = ("nombre", "disparo", "activa", "salida", "canal", "programa", "genero", "seed",
                        "cc_filtro", "lfo_cc", "lfo2_cc")


# Una secuencia nueva o restaurada suena «pura»: el patrón de su seed tal cual, en las 16
# semicorcheas. Sin esto la armonía guiada (la de fábrica de la pestaña Armonía) cambiaba
# un tercio de las notas (casi todas las ♭7 pasaban a la raíz) y en offbeat callaba el uno.
# Lo demás de fábrica ya no toca las notas (medido: pads, bajo, seguir pads, modo según
# energía). Las secuencias que ya existen no cambian: esto es solo para las nuevas y al
# restaurar.
PURA_SECUENCIA = {"armonia": "libre", "posicion": "todos", "director": False, "sigue_energia": False}


def fabrica_secuencia(secuencia):
    """La secuencia con todos sus ajustes musicales en los valores de fábrica (pura)."""
    nueva = {clave: valor for clave, (_, valor, _, _) in ESQUEMA_SECUENCIA.items()}
    nueva.update(PURA_SECUENCIA)
    nueva.update({k: secuencia[k] for k in CONSERVAR_EN_FABRICA if k in secuencia})
    return nueva


def secuencia_nueva(anterior=None):
    """Una secuencia nueva, pura: de fábrica, con la salida MIDI, el canal, el programa y la
    nota larga de la última (para que suene en el mismo sinte sin configurar nada)."""
    anterior = anterior or {}
    nueva = fabrica_secuencia({k: anterior[k] for k in ("salida", "canal", "programa", "disparo", "genero") if k in anterior})
    nueva["activa"] = True
    return nueva


# Lo que «Restaurar ajustes de fábrica» no toca en los otros motores: si está prendido,
# a dónde y cómo suena (salida, canal, programa y los CC de su sinte), su nota larga o la
# entrada que escucha, el género y la seed.
CONSERVAR_EN_FABRICA_MOTOR = ("activo", "suenan", "salida", "canal", "programa", "disparo", "escucha", "genero", "seed",
                              "filtro_cc", "cc_corte", "cc", "parar", "loop")
MOTORES_FABRICA = {"pads": ("pads",), "bajo": ("bajo",), "dialogo": ("dialogo", "llamada", "respuesta"),
                   "fx": ("fx",), "texturas": ("texturas",), "looper": ("looper",), "tocado": ("tocado",),
                   "obertura": ("obertura",), "circuit": ("circuit",)}


def _fabrica_seccion(seccion, datos):
    nueva = {clave: valor for clave, (_, valor, _, _) in ESQUEMA_SECCIONES[seccion].items()}
    nueva.update({k: datos[k] for k in CONSERVAR_EN_FABRICA_MOTOR if k in datos and k in nueva})
    return nueva


def fabrica_bajo(bajo):
    """El bajo con todos sus ajustes musicales en los valores de fábrica."""
    return _fabrica_seccion("bajo", bajo)


def fabrica_motor(cfg, motor, fila=0):
    """Copia de `cfg` con un motor en sus ajustes de fábrica: "secuencia" (con su fila),
    "pads", "bajo", "dialogo" (con sus voces de llamada y respuesta), "fx" o "texturas"."""
    nueva = dict(cfg)
    if motor == "secuencia":
        filas = list(cfg["secuencia"])
        if not 0 <= fila < len(filas):
            raise IndexError("No existe esa secuencia")
        filas[fila] = fabrica_secuencia(filas[fila])
        nueva["secuencia"] = filas
    elif motor in MOTORES_FABRICA:
        for seccion in MOTORES_FABRICA[motor]:
            nueva[seccion] = _fabrica_seccion(seccion, cfg.get(seccion) or {})
    else:
        raise ValueError(f"Motor desconocido: {motor!r}")
    return nueva
