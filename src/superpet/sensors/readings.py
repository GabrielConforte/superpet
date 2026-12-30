"""Datos que entregan los sensores.

Un valor None significa "no disponible": nunca se reemplaza por 0 ni por una estimación.
`error` explica al usuario por qué falta la lectura completa.
"""

from dataclasses import dataclass

# Valor de `error` cuando el usuario apagó el sensor: no se muestra ni cuenta como falla.
DISABLED = "desactivado"
MISSING_COMPONENT = "falta un componente: volvé a instalar SuperPet"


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
class RunnerReading:
    """Actividad del modelo. Todo en None si no hay ninguno cargado."""

    generating: bool | None = None
    context_used: int | None = None  # tokens
    context_total: int | None = None

    @property
    def context_pct(self) -> float | None:
        if self.context_used is None or not self.context_total:
            return None
        return min(100.0, 100 * self.context_used / self.context_total)


@dataclass(frozen=True)
class MusicReading:
    playing: bool | None = None
    song: str | None = None  # solo con el letrero activado
    error: str | None = None


@dataclass(frozen=True)
class NetworkReading:
    online: bool | None = None
    error: str | None = None


@dataclass(frozen=True)
class AppUsage:
    name: str
    ram_pct: float
    cpu_pct: float | None = None  # % de toda la CPU, no de un núcleo


@dataclass(frozen=True)
class AppsReading:
    apps: tuple[AppUsage, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class DriveSpace:
    name: str
    free: int  # bytes
    total: int


@dataclass(frozen=True)
class DiskReading:
    drives: tuple[DriveSpace, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class Snapshot:
    gpu: GpuReading
    system: SystemReading
    cpu_temp: CpuTempReading
    ollama: OllamaReading
    runner: RunnerReading = RunnerReading()
    music: MusicReading = MusicReading(error=DISABLED)
    network: NetworkReading = NetworkReading(error=DISABLED)
    apps: AppsReading = AppsReading(error=DISABLED)
    disk: DiskReading = DiskReading(error=DISABLED)
