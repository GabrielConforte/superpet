"""Vista de los datos en texto, para comprobar los sensores."""

from .config import Umbrales
from .sensors import Snapshot

GIB = 1024**3


def render(s: Snapshot, u: Umbrales) -> str:
    gpu, system = s.gpu, s.system
    if gpu.error:
        lines = [_line("GPU", _missing(gpu.error))]
    else:
        lines = [
            _line("GPU", gpu.name),
            _line("  Temperatura", _temp(gpu.temp_c, u.gpu_temp_alta, u.gpu_temp_critica)),
            _line("  Uso", _pct(gpu.load_pct)),
            _line("  VRAM", _memory(gpu.vram_pct, gpu.vram_used, gpu.vram_total, u.carga_alta)),
        ]
    cpu_temp = (
        _missing(s.cpu_temp.error)
        if s.cpu_temp.error
        else _temp(s.cpu_temp.temp_c, u.cpu_temp_alta, u.cpu_temp_critica)
    )
    lines += [
        _line("CPU", ""),
        _line("  Temperatura", cpu_temp),
        _line("  Uso", _pct(system.cpu_pct, u.carga_alta)),
        _line("RAM", _memory(system.ram_pct, system.ram_used, system.ram_total, u.carga_alta)),
    ]
    if s.ollama.error:
        lines.append(_line("Ollama", _missing(s.ollama.error)))
    elif not s.ollama.models:
        lines.append(_line("Ollama", "encendido, sin modelo cargado"))
    for model in s.ollama.models:
        lines.append(_line("Ollama", model.name))
        context = f"{model.context_length} tokens" if model.context_length else _missing()
        lines.append(_line("  Contexto máx.", context))
        if model.size and model.size_vram is not None:
            on_gpu = 100 * model.size_vram / model.size
            lines.append(_line("  Memoria", f"{model.size / GIB:.1f} GiB, {on_gpu:.0f} % en GPU"))
    return "\n".join(lines)


def _line(label: str, value: str) -> str:
    return f"{label:<16}{value}".rstrip()


def _missing(reason: str | None = None) -> str:
    return f"no disponible ({reason})" if reason else "no disponible"


def _pct(value: float | None, high: float | None = None) -> str:
    if value is None:
        return _missing()
    return f"{value:.0f} %" + ("  [ALTO]" if high is not None and value >= high else "")


def _temp(value: float | None, high: float, critical: float) -> str:
    if value is None:
        return _missing()
    level = "  [CRÍTICO]" if value >= critical else "  [ALTO]" if value >= high else ""
    return f"{value:.0f} °C{level}"


def _memory(pct: float | None, used: int | None, total: int | None, high: float) -> str:
    if pct is None:
        return _missing()
    return f"{used / GIB:.1f} de {total / GIB:.1f} GiB, {_pct(pct, high)}"
