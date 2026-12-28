"""Lo pesado del Estudio (generar, mutar) en procesos aparte.

El reloj MIDI y la app viven en un solo proceso de Python: mientras un hilo genera, el del reloj puede quedar
esperando el intérprete aunque tenga prioridad de tiempo real y sobren núcleos (se oía como micro paradas al
generar). Aquí los cálculos van a procesos propios, de baja prioridad, dejando un núcleo libre para el reloj.
Las funciones que se mandan son puras (reciben la config y devuelven datos). Si los procesos no se pueden
usar, se calcula en el mismo proceso, como antes. `GOA_CALCULO=0` los apaga."""

import logging
import multiprocessing
import os
import threading
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

log = logging.getLogger("goa.calculo")

_carpeta = None          # donde viven config.toml, biblioteca.json, etc.
_pool = None
_candado = threading.Lock()


def procesos():
    """Cuántos procesos de cálculo: los núcleos menos uno (el del reloj), a lo más 3. 0 = apagado."""
    if os.environ.get("GOA_CALCULO") == "0":
        return 0
    return max(1, min(3, (os.cpu_count() or 2) - 1))


def ubicar(carpeta):
    global _carpeta
    _carpeta = str(carpeta)


def _baja_prioridad():
    """Fuera del tiempo real que hereda del servicio, y por debajo de todo lo demás."""
    try:
        os.sched_setscheduler(0, os.SCHED_OTHER, os.sched_param(0))
    except (AttributeError, OSError):
        pass
    try:
        os.setpriority(os.PRIO_PROCESS, 0, 10)
    except (AttributeError, OSError):
        pass


def _preparar_proceso(carpeta):
    _baja_prioridad()
    if carpeta:
        from . import banco_circuit, biblioteca, estudio, libreria_beats, plantillas
        for modulo in (biblioteca, plantillas, estudio, libreria_beats, banco_circuit):
            modulo.ubicar(carpeta)


def _obtener():
    global _pool
    with _candado:
        if _pool is None:
            metodos = multiprocessing.get_all_start_methods()
            # Nunca «fork»: copiar un proceso con hilos y puertos MIDI abiertos no es seguro.
            contexto = multiprocessing.get_context("forkserver" if "forkserver" in metodos else "spawn")
            _pool = ProcessPoolExecutor(procesos(), mp_context=contexto, initializer=_preparar_proceso,
                                        initargs=(_carpeta,))
        return _pool


def _descartar():
    global _pool
    with _candado:
        if _pool is not None:
            _pool.shutdown(wait=False, cancel_futures=True)
            _pool = None


def mapear(funcion, llamadas):
    """`funcion(*a)` por cada `a` de `llamadas`, repartido entre los procesos; devuelve en el mismo orden.
    Los errores de la función (un ValueError, p. ej.) salen igual que llamándola directo."""
    llamadas = [tuple(a) for a in llamadas]
    if procesos():
        try:
            pool = _obtener()
            return [f.result() for f in [pool.submit(funcion, *a) for a in llamadas]]
        except (BrokenProcessPool, OSError, RuntimeError) as e:
            log.warning("No pude calcular en un proceso aparte (%s): calculo aquí", e)
            _descartar()
    return [funcion(*a) for a in llamadas]


def ejecutar(funcion, *args):
    return mapear(funcion, [args])[0]


def calentar():
    """Deja los procesos andando al arrancar, para que la primera generación no espere."""
    def partir():
        _baja_prioridad()      # el servidor de procesos hereda la prioridad de quien lo lanza
        try:
            from . import estudio  # noqa: F401
            pool = _obtener()
            for f in [pool.submit(_listo) for _ in range(procesos())]:
                f.result()
        except Exception as e:  # noqa: BLE001 — sin procesos igual se calcula
            log.warning("No pude preparar los procesos de cálculo: %s", e)
    if procesos():
        threading.Thread(target=partir, daemon=True, name="calentar-calculo").start()


def _listo():
    from . import estudio, motor  # noqa: F401 — se cargan de una vez
    return True
