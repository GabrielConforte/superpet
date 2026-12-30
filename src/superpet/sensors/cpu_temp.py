"""Temperatura de CPU desde el servidor web de LibreHardwareMonitor (/data.json)."""

import re

from . import http
from .readings import CpuTempReading

# Sensores que representan a toda la CPU, por orden de preferencia (Intel, AMD).
_PREFERRED = ("cpu package", "core (tctl/tdie)", "core (tctl)", "core (tdie)")
_VALUE = re.compile(r"^\s*(-?\d+(?:[.,]\d+)?)\s*°\s*([CF])\s*$")


def read_cpu_temp(base_url: str) -> CpuTempReading:
    try:
        data = http.get_json(base_url.rstrip("/") + "/data.json")
    except http.ERRORS:
        return CpuTempReading(error="LibreHardwareMonitor no responde")
    temp = find_cpu_temp(data)
    if temp is None:
        return CpuTempReading(
            error="LibreHardwareMonitor no informa la CPU (probá abrirlo como administrador)"
        )
    return CpuTempReading(temp_c=temp)


def find_cpu_temp(tree) -> float | None:
    temps = dict(_cpu_temps(tree, in_cpu=False))
    for name in _PREFERRED:
        if name in temps:
            return temps[name]
    return max(temps.values(), default=None)


def _is_cpu_sensor(node: dict) -> bool:
    # cpu.png también es el ícono del hardware sin categoría (por ejemplo, el controlador de
    # la placa madre). El identificador lo distingue: /intelcpu/0/..., /amdcpu/0/...
    # Las versiones viejas no lo incluyen; en ese caso alcanza con el ícono.
    sensor_id = node.get("SensorId")
    return not sensor_id or str(sensor_id).strip("/").split("/")[0].endswith("cpu")


def _cpu_temps(node, in_cpu: bool):
    if not isinstance(node, dict):
        return
    # El nodo de la CPU se reconoce por su ícono (images_icon/cpu.png).
    in_cpu = in_cpu or str(node.get("ImageURL", "")).endswith("/cpu.png")
    if in_cpu:
        name = str(node.get("Text", "")).lower()
        match = _VALUE.match(str(node.get("Value", "")))
        # "Distance to TjMax" está en grados pero es un margen, no una temperatura.
        if match and "distance" not in name and _is_cpu_sensor(node):
            value = float(match[1].replace(",", "."))
            if match[2] == "F":
                value = (value - 32) * 5 / 9
            if value > 0:  # 0 °C es lo que informa cuando no tiene permisos
                yield name, value
    for child in node.get("Children") or ():
        yield from _cpu_temps(child, in_cpu)
