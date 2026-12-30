import subprocess
import sys
from types import SimpleNamespace

import psutil
import pytest

from superpet import phrases
from superpet.config import Capacidades, Config, Umbrales
from superpet.console import render
from superpet.mood import Hog, HogWatcher
from superpet.sensors import DISABLED, AppUsage, Monitor, apps
from superpet.sensors.apps import AppsSensor

GIB = 1024**3


def process(name, memory=None, cpu=0.0, pid=-1):
    def cpu_percent():
        if cpu is None:
            raise psutil.AccessDenied(pid)
        return cpu

    return SimpleNamespace(
        pid=pid, info={"name": name, "memory_info": memory}, cpu_percent=cpu_percent
    )


def used(private, rss=99 * GIB):
    return SimpleNamespace(private=private, rss=rss)


@pytest.fixture
def pc(monkeypatch):
    """Una PC de mentira con 10 GiB y 4 núcleos."""
    fake = SimpleNamespace(processes=[], reads=0)

    def process_iter(attrs):
        fake.reads += 1
        return fake.processes

    monkeypatch.setattr(apps.psutil, "process_iter", process_iter)
    monkeypatch.setattr(
        apps.psutil, "virtual_memory", lambda: SimpleNamespace(total=10 * GIB)
    )
    monkeypatch.setattr(apps.psutil, "cpu_count", lambda: 4)
    return fake


def test_adds_up_the_processes_of_each_program(pc, monkeypatch):
    monkeypatch.setattr(apps, "EVERY_SECONDS", 0)
    pc.processes = [
        process("chrome.exe", used(2 * GIB), 100),
        process("Chrome.exe", used(3 * GIB, rss=1 * GIB), 60),
        process("mitool.exe", used(GIB), None),
        process("svchost.exe", used(9 * GIB), 400),
        process("ollama.exe", used(9 * GIB), 400),
        process(None),
        process("secreto.exe"),
    ]
    sensor = AppsSensor()
    assert sensor.read().apps == (AppUsage("Google Chrome", 30), AppUsage("Mitool", 10))
    chrome, tool = sensor.read().apps
    assert (chrome.cpu_pct, tool.cpu_pct) == (40, 0)


def test_does_not_measure_every_time(pc):
    sensor = AppsSensor()
    sensor.read()
    sensor.read()
    assert pc.reads == 1


def test_sees_a_real_program(monkeypatch):
    monkeypatch.setattr(apps, "EVERY_SECONDS", 0)
    size = 300 * 1024**2
    code = f"x = bytearray(b'x' * {size}); print('listo', flush=True); input()"
    child = subprocess.Popen(
        [sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )
    try:
        child.stdout.readline()
        name = apps._key(psutil.Process(child.pid).name())
        found = {app.name.lower(): app for app in AppsSensor().read().apps}
        assert found[name].ram_pct >= 90 * size / psutil.virtual_memory().total
    finally:
        child.communicate(b"\n")


def warnings(watcher, readings):
    """`readings`: (segundo, % de RAM, % de CPU). Devuelve cuándo avisó y por qué."""
    result = []
    for now, ram, cpu in readings:
        if hog := watcher.update((AppUsage("X", ram, cpu),), Umbrales(), now):
            result.append((now, hog.resource))
    return result


def test_warns_once_when_it_lasts():
    readings = [(0, 40, None), (10, 10, 0), (20, 40, 0), (40, 27, 0), (50, 40, 0)]
    assert warnings(HogWatcher(), readings) == [(40, "RAM")]


def test_insists_later_or_if_it_comes_back():
    readings = [(0, 40, 0), (20, 40, 0), (1700, 40, 0), (1830, 40, 0)]
    assert warnings(HogWatcher(), readings) == [(20, "RAM"), (1830, "RAM")]
    readings = [(0, 40, 0), (20, 40, 0), (30, 10, 0), (40, 40, 0), (60, 40, 0)]
    assert warnings(HogWatcher(), readings) == [(20, "RAM"), (60, "RAM")]


def test_the_worst_goes_first():
    watcher = HogWatcher()
    busy = (AppUsage("A", 35, 10), AppUsage("B", 50, 90))
    assert watcher.update(busy, Umbrales(), 0) is None
    said = [watcher.update(busy, Umbrales(), 20 + i) for i in range(4)]
    assert [(h.name, h.resource) for h in said if h] == [("B", "CPU"), ("B", "RAM"), ("A", "RAM")]


def test_phrase():
    text = phrases.hog(Hog("Google Chrome", "RAM", 79.6))
    assert text.startswith("Google Chrome está ocupando el 80 % de la RAM. ")
    assert "usando el 60 % de la CPU" in phrases.hog(Hog("X", "CPU", 60))


def test_can_be_turned_off(monkeypatch):
    monkeypatch.setattr(AppsSensor, "read", lambda self: pytest.fail("no se tenía que leer"))
    config = Config(
        capacidades=Capacidades(vigilar_gpu=False, vigilar_ollama=False, vigilar_programas=False)
    )
    with Monitor(config) as monitor:
        snapshot = monitor.read()
    assert snapshot.apps.error == DISABLED
    assert "Más RAM" not in render(snapshot, config.umbrales)
