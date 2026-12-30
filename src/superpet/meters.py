"""Medidores: un Snapshot traducido a lo que ve el usuario, en la consola y en el panel."""

from dataclasses import dataclass
from enum import Enum

from .config import Umbrales
from .sensors import DISABLED, Snapshot

GIB = 1024**3


class Level(Enum):
    NORMAL = ""
    HIGH = "ALTO"
    LOW = "POCO"
    CRITICAL = "CRÍTICO"


@dataclass(frozen=True)
class Meter:
    label: str
    text: str
    pct: float | None = None  # largo de la barra, de 0 a 100; None si no lleva barra
    level: Level = Level.NORMAL


def build(s: Snapshot, u: Umbrales) -> list[Meter]:
    gpu, system = s.gpu, s.system
    meters = []
    if gpu.error == DISABLED:
        pass
    elif gpu.error:
        meters.append(_missing("GPU", gpu.error))
    else:
        meters += [
            Meter("GPU", gpu.name or "NVIDIA"),
            _temp("GPU temperatura", gpu.temp_c, u.gpu_temp_alta, u.gpu_temp_critica),
            _pct("GPU uso", gpu.load_pct),
            _memory("VRAM", gpu.vram_pct, gpu.vram_used, gpu.vram_total, u.vram_alta),
        ]
    if s.cpu_temp.error == DISABLED:
        pass
    elif s.cpu_temp.error:
        meters.append(_missing("CPU temperatura", s.cpu_temp.error))
    else:
        meters.append(
            _temp("CPU temperatura", s.cpu_temp.temp_c, u.cpu_temp_alta, u.cpu_temp_critica)
        )
    meters += [
        _pct("CPU uso", system.cpu_pct, u.carga_alta),
        _memory("RAM", system.ram_pct, system.ram_used, system.ram_total, u.carga_alta),
    ]
    return meters + _ollama(s, u) + _disk(s, u) + _apps(s) + _music(s) + _network(s)


def _disk(s: Snapshot, u: Umbrales) -> list[Meter]:
    if s.disk.error == DISABLED:
        return []
    if s.disk.error:
        return [_missing("Disco", s.disk.error)]
    return [
        Meter(
            f"Disco {drive.name}",
            f"{drive.free / GIB:.0f} GB libres de {drive.total / GIB:.0f}",
            level=Level.LOW if drive.free / GIB < u.disco_libre else Level.NORMAL,
        )
        for drive in s.disk.drives
    ]


def _apps(s: Snapshot) -> list[Meter]:
    if s.apps.error == DISABLED or not s.apps.apps:
        return []
    top = max(s.apps.apps, key=lambda app: app.ram_pct)
    meters = [Meter("Más RAM", f"{top.name}, {top.ram_pct:.0f} %")]
    busy = [app for app in s.apps.apps if app.cpu_pct is not None]
    if busy:
        top = max(busy, key=lambda app: app.cpu_pct)
        meters.append(Meter("Más CPU", f"{top.name}, {top.cpu_pct:.0f} %"))
    return meters


def _music(s: Snapshot) -> list[Meter]:
    if s.music.error == DISABLED:
        return []
    if s.music.playing is None:
        return [_missing("Música", s.music.error)]
    if not s.music.playing:
        return [Meter("Música", "en silencio")]
    return [Meter("Música", f"sonando: {s.music.song}" if s.music.song else "sonando")]


def _network(s: Snapshot) -> list[Meter]:
    if s.network.error == DISABLED:
        return []
    if s.network.online is None:
        return [_missing("Internet", s.network.error)]
    return [Meter("Internet", "con conexión" if s.network.online else "sin conexión")]


def _ollama(s: Snapshot, u: Umbrales) -> list[Meter]:
    if s.ollama.error == DISABLED:
        return []
    if s.ollama.error:
        return [_missing("Ollama", s.ollama.error)]
    if not s.ollama.models:
        return [Meter("Ollama", "encendido, sin modelo cargado")]
    activity = {True: "generando", False: "en espera", None: "actividad no disponible"}
    meters = [Meter("Ollama", activity[s.runner.generating])]
    for model in s.ollama.models:
        details = [model.name]
        if model.size and model.size_vram is not None:
            on_gpu = 100 * model.size_vram / model.size
            details.append(f"{model.size / GIB:.1f} GiB, {on_gpu:.0f} % en GPU")
        if model.context_length:
            details.append(f"contexto de {model.context_length} tokens")
        meters.append(Meter("Modelo", ", ".join(details)))
    used, total, pct = s.runner.context_used, s.runner.context_total, s.runner.context_pct
    if pct is None:
        meters.append(_missing("Contexto usado"))
    else:
        level = _level(pct, u.contexto_alto, u.contexto_critico)
        text = f"{used} de {total} tokens, {pct:.0f} %"
        meters.append(Meter("Contexto usado", text, pct, level))
    return meters


def _level(value: float, high: float | None, critical: float | None = None) -> Level:
    if critical is not None and value >= critical:
        return Level.CRITICAL
    if high is not None and value >= high:
        return Level.HIGH
    return Level.NORMAL


def _missing(label: str, reason: str | None = None) -> Meter:
    return Meter(label, f"no disponible ({reason})" if reason else "no disponible")


def _pct(label: str, value: float | None, high: float | None = None) -> Meter:
    if value is None:
        return _missing(label)
    return Meter(label, f"{value:.0f} %", value, _level(value, high))


def _temp(label: str, value: float | None, high: float, critical: float) -> Meter:
    if value is None:
        return _missing(label)
    return Meter(label, f"{value:.0f} °C", value, _level(value, high, critical))


def _memory(
    label: str, pct: float | None, used: int | None, total: int | None, high: float
) -> Meter:
    if pct is None:
        return _missing(label)
    text = f"{used / GIB:.1f} de {total / GIB:.1f} GiB, {pct:.0f} %"
    return Meter(label, text, pct, _level(pct, high))
