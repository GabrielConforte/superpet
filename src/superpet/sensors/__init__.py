"""Lectura del estado de la PC y de Ollama."""

from .monitor import Monitor
from .readings import (
    DISABLED,
    AppsReading,
    AppUsage,
    CpuTempReading,
    GpuReading,
    MusicReading,
    NetworkReading,
    OllamaModel,
    OllamaReading,
    RunnerReading,
    Snapshot,
    SystemReading,
)

__all__ = [
    "DISABLED",
    "AppUsage",
    "AppsReading",
    "CpuTempReading",
    "GpuReading",
    "Monitor",
    "MusicReading",
    "NetworkReading",
    "OllamaModel",
    "OllamaReading",
    "RunnerReading",
    "Snapshot",
    "SystemReading",
]
