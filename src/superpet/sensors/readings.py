"""Datos que entregan los sensores.

Un valor None significa "no disponible": nunca se reemplaza por 0 ni por una estimación.
`error` explica al usuario por qué falta la lectura completa.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class GpuReading:
    name: str | None = None
    temp_c: float | None = None
    load_pct: float | None = None
    vram_used: int | None = None  # bytes
    vram_total: int | None = None
    error: str | None = None

    @property
    def vram_pct(self) -> float | None:
        if self.vram_used is None or not self.vram_total:
            return None
        return 100 * self.vram_used / self.vram_total


@dataclass(frozen=True)
class SystemReading:
    cpu_pct: float
    ram_pct: float
    ram_used: int
    ram_total: int


@dataclass(frozen=True)
class CpuTempReading:
    temp_c: float | None = None
    error: str | None = None


@dataclass(frozen=True)
class OllamaModel:
    name: str
    size: int | None = None  # bytes en memoria
    size_vram: int | None = None
    context_length: int | None = None  # las versiones viejas de Ollama no lo informan


@dataclass(frozen=True)
class OllamaReading:
    models: tuple[OllamaModel, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class Snapshot:
    gpu: GpuReading
    system: SystemReading
    cpu_temp: CpuTempReading
    ollama: OllamaReading
