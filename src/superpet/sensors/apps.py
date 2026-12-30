"""Qué programas usan más RAM y CPU, sumando todos los procesos de cada uno."""

import time

import psutil

from .readings import AppsReading, AppUsage

EVERY_SECONDS = 10  # recorrer todos los procesos es más lento que las demás lecturas
_NAMES = {
    "chrome": "Google Chrome",
    "msedge": "Microsoft Edge",
    "firefox": "Firefox",
    "brave": "Brave",
    "opera": "Opera",
    "code": "VS Code",
    "discord": "Discord",
    "spotify": "Spotify",
    "steamwebhelper": "Steam",
    "teams": "Teams",
    "ms-teams": "Teams",
    "winword": "Word",
    "excel": "Excel",
    "powerpnt": "PowerPoint",
    "photoshop": "Photoshop",
    "obs64": "OBS",
    "vmmem": "WSL",
    "vmmemwsl": "WSL",
}
# Los de Windows no se pueden o no conviene cerrar. Ollama ocupa mucho a propósito, y de eso ya
# se ocupan otros estados.
_IGNORED = {
    "", "system idle process", "system", "registry", "memory compression", "memcompression",
    "secure system", "svchost", "csrss", "lsass", "lsaiso", "smss", "wininit", "winlogon",
    "services", "dwm", "explorer", "msmpeng", "trustedinstaller", "tiworker", "searchindexer",
    "wmiprvse", "ollama", "ollama app", "llama-server", "ollama_llama_server", "superpet",
}  # fmt: skip


class AppsSensor:
    def __init__(self):
        self._last: AppsReading | None = None
        self._read_at = 0.0
        self._own = psutil.Process().pid

    def read(self) -> AppsReading:
        now = time.monotonic()
        if self._last is None or now - self._read_at >= EVERY_SECONDS:
            # La primera vez todavía no hay con qué comparar la CPU.
            self._last = self._measure(with_cpu=self._last is not None)
            self._read_at = now
        return self._last

    def _measure(self, with_cpu: bool) -> AppsReading:
        memory: dict[str, int] = {}
        cpu: dict[str, float] = {}
        for process in psutil.process_iter(["name", "memory_info"]):
            key = _key(process.info["name"])
            if key in _IGNORED or process.pid == self._own:
                continue
            name = _NAMES.get(key) or key[0].upper() + key[1:]
            if process.info["memory_info"] is not None:  # None: sin permiso
                memory[name] = memory.get(name, 0) + _own_memory(process.info["memory_info"])
            try:
                cpu[name] = cpu.get(name, 0) + process.cpu_percent()
            except psutil.Error:  # terminó mientras lo leíamos, o sin permiso
                continue
        total, cores = psutil.virtual_memory().total, psutil.cpu_count() or 1
        return AppsReading(
            tuple(
                AppUsage(
                    name,
                    ram_pct=100 * used / total,
                    cpu_pct=min(100.0, cpu.get(name, 0) / cores) if with_cpu else None,
                )
                for name, used in memory.items()
            )
        )


def _key(name: str | None) -> str:
    return (name or "").lower().removesuffix(".exe").strip()


def _own_memory(info) -> int:
    """Sin lo que comparte con otros: sumado en cada proceso, un navegador daría de más."""
    if hasattr(info, "private"):  # Windows
        return min(info.private, info.rss)
    return max(0, info.rss - getattr(info, "shared", 0))
