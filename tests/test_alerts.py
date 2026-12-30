from types import SimpleNamespace

import pytest

from superpet import phrases
from superpet.alerts import DAY, GIB, Growth, GrowthWatcher, LowDiskWatcher, SplitModelWatcher
from superpet.config import Capacidades, Config, Umbrales
from superpet.console import render
from superpet.sensors import (
    DISABLED,
    AppsReading,
    AppUsage,
    CpuTempReading,
    DriveSpace,
    GpuReading,
    Monitor,
    OllamaModel,
    OllamaReading,
    Snapshot,
    SystemReading,
    disk,
)


def snap(models=(), gpu=True, **apps):
    """`apps`: GiB que ocupa cada uno, en una PC de 100 GiB."""
    return Snapshot(
        GpuReading("RTX", 50, 0, 1, 8 * GIB) if gpu else GpuReading(error="x"),
        SystemReading(1, 1, 1, 100 * GIB),
        CpuTempReading(),
        OllamaReading(tuple(models)),
        apps=AppsReading(tuple(AppUsage(name, gib) for name, gib in apps.items())),
    )


@pytest.mark.parametrize(
    ("size", "in_vram", "gpu", "pct"),
    [
        (10, 7, True, 30),
        (10, 10, True, None),
        (100, 98, True, None),  # diferencia insignificante
        (10, 0, True, 100),
        (10, 0, False, None),  # sin GPU no hay nada que explicar
        (None, None, True, None),
        (10, None, True, None),
    ],
)
def test_split_model(size, in_vram, gpu, pct):
    found = SplitModelWatcher().update(snap([OllamaModel("m", size, in_vram)], gpu), 0)
    assert (found and found[1]) == pct


def test_split_model_is_said_once_a_day_even_if_reloaded():
    watcher, split = SplitModelWatcher(), snap([OllamaModel("m", 10, 7)])
    readings = ((0, split), (2, split), (600, snap()), (900, split), (DAY + 1, split))
    assert [now for now, s in readings if watcher.update(s, now)] == [0, DAY + 1]


def test_low_disk():
    watcher = LowDiskWatcher()
    readings = ((0, 40), (1, 14), (2, 14), (3, 16), (4, 14), (5, 20), (6, 14), (DAY + 7, 14))
    said = [
        now
        for now, free in readings
        if watcher.update((DriveSpace("C:", free * GIB, 500 * GIB),), 15, now)
    ]
    assert said == [1, 6, DAY + 7]


def growths(watcher, values, step=GrowthWatcher.EVERY):
    found = [watcher.update(snap(X=gib), i * step) for i, gib in enumerate(values)]
    return [growth for growth in found if growth]


def test_steady_growth():
    assert growths(GrowthWatcher(), [1, 1.5, 2, 2.5, 3, 3.5, 4]) == [Growth("X", 1, 4, 30)]


@pytest.mark.parametrize(
    "values",
    [
        [1, 1, 1, 4, 4, 4, 4, 4, 4],  # de golpe: abrió algo
        [1, 2, 3, 1, 2, 3, 4],  # sube y baja: es su uso normal
        [1, 1.2, 1.4, 1.6, 1.8, 2, 2.2],  # poco
        [10, 10.5, 11, 11.5, 12, 12.5, 13],  # poco para lo que ya ocupaba
        [1, 1.5, 2, 2.5, 3, 3.5],  # todavía es pronto
    ],
)
def test_other_growths_are_normal(values):
    assert growths(GrowthWatcher(), values) == []


def test_growth_forgets_after_a_sleep_and_ignores_early_readings():
    watcher = GrowthWatcher()
    assert growths(watcher, [1, 1.5, 2, 2.5, 3, 3.5]) == []
    assert watcher.update(snap(X=4), 10 * watcher.EVERY) is None
    assert growths(GrowthWatcher(), [1, 1.5, 2, 2.5, 3, 3.5, 4], step=2) == []


def test_phrases():
    assert "El 30 % de llama3 " in phrases.split_model(OllamaModel("x/llama3:latest", 10, 7), 30)
    assert "sin usar la GPU" in phrases.split_model(OllamaModel("m", 10, 0), 100)
    assert "Quedan 12 GB en C:" in phrases.low_disk(DriveSpace("C:", 12 * GIB, 500 * GIB))
    assert "Discord pasó de 1,0 a 4,2 GB en una hora" in phrases.growth(
        Growth("Discord", 1, 4.2, 60)
    )
    assert "en 35 minutos" in phrases.growth(Growth("X", 1, 4, 35))


def test_only_internal_drives(monkeypatch):
    def usage(path):
        if path == "F:\\":
            raise PermissionError
        return SimpleNamespace(free=9 * GIB, total=(1 if path == "D:\\" else 500) * GIB)

    kinds = {"C:": "rw,fixed", "D:": "rw,fixed", "E:": "rw,removable", "F:": "rw,fixed",
             "G:": "ro,cdrom", "Z:": "rw,remote"}  # fmt: skip
    parts = [SimpleNamespace(mountpoint=f"{name}\\", opts=opts) for name, opts in kinds.items()]
    monkeypatch.setattr(disk.psutil, "disk_partitions", lambda: parts)
    monkeypatch.setattr(disk.psutil, "disk_usage", usage)
    assert disk.DiskSensor().read().drives == (DriveSpace("C:", 9 * GIB, 500 * GIB),)


def test_disk_is_measured_for_real_and_can_be_turned_off(monkeypatch):
    others = {"vigilar_gpu": False, "vigilar_ollama": False, "vigilar_programas": False}
    with Monitor(Config(capacidades=Capacidades(**others))) as monitor:
        snapshot = monitor.read()
        assert all(0 <= d.free <= d.total for d in snapshot.disk.drives)
        assert render(snapshot, Umbrales()).count("GB libres") == len(snapshot.disk.drives)
        monitor.configure(Config(capacidades=Capacidades(vigilar_disco=False, **others)))
        snapshot = monitor.read()
    assert snapshot.disk.error == DISABLED and "Disco" not in render(snapshot, Umbrales())
