"""Preparación de las consultas a Windows (paquetes `winrt-*`)."""

import threading

_local = threading.local()


def prepare() -> None:
    """Windows lo exige una vez por cada hilo que lo consulta."""
    if getattr(_local, "ready", False):
        return
    from winrt.runtime import ApartmentType, init_apartment

    init_apartment(ApartmentType.MULTI_THREADED)
    _local.ready = True
