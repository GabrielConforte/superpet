"""Lectura del estado de la PC y de Ollama."""

from .monitor import Monitor
from .readings import (
    CpuTempReading,
    GpuReading,
    OllamaModel,
    OllamaReading,
    RunnerReading,
    Snapshot,
    SystemReading,
)

__all__ = [
    "CpuTempReading",
    "GpuReading",
    "Monitor",
    "OllamaModel",
    "OllamaReading",
    "RunnerReading",
    "Snapshot",
    "SystemReading",
]
