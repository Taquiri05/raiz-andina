"""Admisión local sin espera y circuito del proveedor por proceso."""
from contextlib import contextmanager
from threading import BoundedSemaphore, Lock
from time import monotonic

from ..application.ports import CuotaAgotada, ProveedorNoDisponible


_cupos_locales = BoundedSemaphore(2)


@contextmanager
def cupo_local():
    if not _cupos_locales.acquire(blocking=False):
        raise CuotaAgotada
    try:
        yield
    finally:
        _cupos_locales.release()


class CircuitoGroq:
    def __init__(self, reloj=monotonic, umbral=3, pausa=20):
        self._reloj = reloj
        self._umbral = umbral
        self._pausa = pausa
        self._lock = Lock()
        self._fallos = 0
        self._hasta = None
        self._sonda = False
        self._generacion = 0

    @contextmanager
    def intento(self):
        with self._lock:
            sonda = self._hasta is not None
            if sonda and (self._reloj() < self._hasta or self._sonda):
                raise ProveedorNoDisponible("groq_circuito_abierto")
            self._sonda = sonda
            generacion = self._generacion
        fallo = None
        terminado = False
        try:
            yield
            terminado = True
        except ProveedorNoDisponible as error:
            fallo = error.estado_http is None or error.estado_http >= 500
            raise
        finally:
            with self._lock:
                if self._generacion == generacion:
                    if fallo:
                        self._fallos += 1
                        if sonda or self._fallos >= self._umbral:
                            self._hasta = self._reloj() + self._pausa
                            self._generacion += 1
                    elif terminado:
                        self._fallos = 0
                        self._hasta = None
                    if sonda:
                        self._sonda = False
