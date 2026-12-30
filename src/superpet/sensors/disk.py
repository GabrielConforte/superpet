"""Espacio libre en los discos fijos de esta PC."""

import time

import psutil

from .readings import DiskReading, DriveSpace

EVERY_SECONDS = 300  # cambia despacio, y así no se despierta a un disco en reposo a cada rato
MIN_TOTAL = 32 * 1024**3  # los más chicos son particiones de recuperación y parecidos


class DiskSensor:
    def __init__(self):
        self._last: DiskReading | None = None
        self._read_at = 0.0

    def read(self) -> DiskReading:
        now = time.monotonic()
        if self._last is None or now - self._read_at >= EVERY_SECONDS:
            self._last, self._read_at = _measure(), now
        return self._last


def _measure() -> DiskReading:
    drives = []
    try:
        partitions = psutil.disk_partitions()
    except OSError:
        return DiskReading(error="el sistema no lo informa")
    for partition in partitions:
        # En Windows dice de qué tipo es: no interesan los pendrives, los CD ni los de red.
        kinds = partition.opts.split(",")
        if {"removable", "cdrom", "remote", "ro"} & set(kinds):
            continue
        try:
            usage = psutil.disk_usage(partition.mountpoint)
        except OSError:  # bloqueado con BitLocker, por ejemplo
            continue
        if usage.total >= MIN_TOTAL:
            name = partition.mountpoint.rstrip("\\") or partition.mountpoint
            drives.append(DriveSpace(name, usage.free, usage.total))
    return DiskReading(tuple(drives))
