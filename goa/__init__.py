"""Motor generativo Goa para Raspberry Pi."""

__version__ = "0.159.8"


def _red_de_seguridad():
    """Al arrancar como servicio (python -m goa.main bajo systemd), antes de cargar nada más:
    si una actualización no logra arrancar, vuelve sola a la versión de antes (goa/arranque.py)."""
    import os
    import sys
    if not os.environ.get("INVOCATION_ID") or not sys.argv or sys.argv[0] != "-m":
        return
    try:
        from . import arranque
        arranque.revisar(lambda texto: sys.stderr.write(texto + "\n"))
    except Exception as e:  # noqa: BLE001 — la red de seguridad nunca debe impedir el arranque
        sys.stderr.write(f"Red de seguridad de la actualización: {e}\n")


_red_de_seguridad()
