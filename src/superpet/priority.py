"""Le da prioridad de CPU al modelo de Ollama por un rato, y después la deja como estaba.

Es lo único que SuperPet modifica fuera de sus archivos. Ollama ya lanza el modelo "por encima de
lo normal" en Windows, así que se sube a "alta". Nunca "tiempo real": puede trabar la PC.
"""

import psutil

from .sensors.runner import RunnerSensor

SECONDS = 10 * 60
if psutil.WINDOWS:
    HIGH = psutil.HIGH_PRIORITY_CLASS
    _ENOUGH = {psutil.HIGH_PRIORITY_CLASS, psutil.REALTIME_PRIORITY_CLASS}
else:
    HIGH = -5
    _ENOUGH = set(range(-20, HIGH + 1))


class Booster:
    """Se usa siempre desde el mismo hilo. `now` son segundos de un reloj monótono."""

    def __init__(self):
        self._sensor = RunnerSensor()
        self._until: float | None = None
        self._original: dict[psutil.Process, int] = {}  # los que se subieron
        self._seen: set[psutil.Process] = set()  # ya no se tocan: el usuario puede cambiarlos

    def start(self, now: float) -> None:
        """Empieza, o vuelve a contar el tiempo si ya había empezado."""
        self._until = now + SECONDS

    def update(self, now: float) -> bool | None:
        """Aplica lo que haga falta, también a un modelo que se cargó después de empezar.

        Devuelve True si le subió la prioridad a alguno, False si el sistema no lo permitió y
        None si no hubo cambios.
        """
        if self._until is None:
            return None
        if now >= self._until:
            self.stop()
            return None
        result = None
        for process in self._sensor.find():
            if process in self._seen:
                continue
            self._seen.add(process)
            try:
                original = process.nice()
                if original in _ENOUGH:
                    continue
                process.nice(HIGH)
            except psutil.AccessDenied:
                result = result or False
            except (psutil.Error, OSError):  # terminó recién
                continue
            else:
                self._original[process] = original
                result = True
        return result

    def stop(self) -> None:
        """Devuelve a cada uno la prioridad que tenía."""
        for process, original in self._original.items():
            try:
                if process.is_running() and process.nice() == HIGH:  # si no, la cambió otro
                    process.nice(original)
            except (psutil.Error, OSError):
                continue
        self._until = None
        self._original.clear()
        self._seen.clear()
