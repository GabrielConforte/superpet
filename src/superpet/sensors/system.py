"""Uso de CPU y RAM."""

import psutil

from .readings import SystemReading


def read_system() -> SystemReading:
    # Con intervalo explícito la medición no depende de llamadas previas ni del hilo.
    cpu = psutil.cpu_percent(interval=0.5)
    ram = psutil.virtual_memory()
    return SystemReading(
        cpu_pct=cpu, ram_pct=ram.percent, ram_used=ram.total - ram.available, ram_total=ram.total
    )
