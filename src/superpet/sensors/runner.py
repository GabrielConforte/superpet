"""Qué está haciendo el modelo: si genera y cuánto contexto lleva usado.

La API de Ollama no lo informa. Se lo preguntamos al proceso que lanza para cada modelo
(`llama-server`, que escucha en un puerto local variable) en /slots: sirve para cualquier
programa que use Ollama y no expone el texto de las conversaciones. Es un detalle interno de
Ollama, así que puede faltar: en ese caso se deduce si genera por el uso de CPU del proceso,
y el contexto queda como no disponible.
"""

import psutil

from . import http
from .readings import RunnerReading

# % de un núcleo. En reposo el proceso está en 0; generando, usa al menos parte de uno
# aunque el modelo esté entero en la GPU.
_BUSY_CPU_PCT = 20


class RunnerSensor:
    def __init__(self):
        self._runners: dict[psutil.Process, bool] = {}  # proceso visto -> ¿lo lanzó Ollama?

    def read(self) -> RunnerReading:
        readings = []
        for process in self.find():
            try:
                readings.append(self._read_slots(process) or self._read_cpu(process))
            except psutil.Error:  # terminó mientras lo leíamos, o sin permiso
                continue
        return _merge(readings)

    def find(self) -> list[psutil.Process]:
        """Los procesos de los modelos cargados en Ollama."""
        seen = {}
        for process in psutil.process_iter(["name"]):
            name = (process.info["name"] or "").lower()
            if name.startswith(("ollama", "llama-server")):
                # Se recuerda porque en Windows averiguar el proceso padre es lento.
                known = self._runners.get(process)
                seen[process] = _is_runner(process, name) if known is None else known
        self._runners = seen
        return [process for process, is_runner in seen.items() if is_runner]

    @staticmethod
    def _read_slots(process: psutil.Process) -> RunnerReading | None:
        port = _argument(process.cmdline(), "--port")
        if port is None or not port.isdecimal():
            return None
        try:
            slots = http.get_json(f"http://127.0.0.1:{port}/slots", timeout=1)
            return _merge(
                [
                    RunnerReading(
                        generating=bool(slot["is_processing"]),
                        context_used=slot.get("n_prompt_tokens"),
                        context_total=slot.get("n_ctx"),
                    )
                    for slot in slots
                ]
            )
        except (*http.ERRORS, KeyError, TypeError, AttributeError):
            return None

    @staticmethod
    def _read_cpu(process: psutil.Process) -> RunnerReading:
        # Mide desde la lectura anterior; en la primera devuelve 0.
        return RunnerReading(generating=process.cpu_percent() >= _BUSY_CPU_PCT)


def _is_runner(process: psutil.Process, name: str) -> bool:
    try:
        if name.startswith("ollama"):
            return "runner" in process.cmdline()[1:2]  # versiones anteriores: "ollama runner"
        # llama-server también se puede usar sin Ollama: solo cuentan los que lanzó él.
        parent = process.parent()
        return parent is not None and parent.name().lower().startswith("ollama")
    except psutil.Error:
        return False


def _argument(cmdline: list[str], name: str) -> str | None:
    for current, following in zip(cmdline, cmdline[1:], strict=False):
        if current == name:
            return following
    return None


def _merge(readings: list[RunnerReading]) -> RunnerReading:
    """Con varios modelos o conversaciones cuenta la que tiene el contexto más lleno."""
    if not readings:
        return RunnerReading()
    fullest = max(readings, key=lambda r: r.context_pct or 0)
    return RunnerReading(
        generating=any(r.generating for r in readings),
        context_used=fullest.context_used,
        context_total=fullest.context_total,
    )
