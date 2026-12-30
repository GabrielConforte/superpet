"""Lectura del estado de la PC y de Ollama."""

from .monitor import Monitor
from .readings import (
    DISABLED,
    AppsReading,
    AppUsage,
    CpuTempReading,
    DiskReading,
    DriveSpace,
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
    "DiskReading",
    "DriveSpace",
    "Monitor",
    "MusicReading",
    "NetworkReading",
    "OllamaModel",
    "OllamaReading",
    "RunnerReading",
    "Snapshot",
    "SystemReading",
]
