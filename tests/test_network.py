import enum
import sys
from types import ModuleType, SimpleNamespace

import pytest

from superpet.config import Capacidades, Config
from superpet.console import render
from superpet.sensors import DISABLED, Monitor, network, winrt_thread
from superpet.sensors.network import read_network


class Level(enum.IntEnum):
    NONE = 0
    LOCAL_ACCESS = 1
    CONSTRAINED_INTERNET_ACCESS = 2
    INTERNET_ACCESS = 3


@pytest.fixture
def windows(monkeypatch):
    """El estado de la red según Windows, simulado. `level` en None: sin ninguna red."""
    fake = SimpleNamespace(level=None)

    def profile():
        level = fake.level
        return level and SimpleNamespace(get_network_connectivity_level=lambda: level[0])

    module = ModuleType("winrt.windows.networking.connectivity")
    module.NetworkConnectivityLevel = Level
    module.NetworkInformation = SimpleNamespace(get_internet_connection_profile=profile)
    for name in ("winrt", "winrt.windows", "winrt.windows.networking"):
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    monkeypatch.setitem(sys.modules, module.__name__, module)
    monkeypatch.setattr(winrt_thread, "prepare", lambda: None)
    monkeypatch.setattr(network.sys, "platform", "win32")
    return fake


@pytest.mark.parametrize(
    ("level", "online"),
    [
        (None, False),
        ((Level.NONE,), False),
        ((Level.LOCAL_ACCESS,), False),
        ((Level.CONSTRAINED_INTERNET_ACCESS,), True),
        ((Level.INTERNET_ACCESS,), True),
    ],
)
def test_online(windows, level, online):
    windows.level = level
    assert read_network().online is online


def test_failures_are_not_reported_as_offline(windows, monkeypatch):
    windows.level = (None, "x")
    monkeypatch.setattr(network, "_online", lambda: 1 / 0)
    reading = read_network()
    assert reading.online is None and "Windows" in reading.error


def test_can_be_turned_off(monkeypatch):
    monkeypatch.setattr("superpet.sensors.monitor.read_network", lambda: pytest.fail("apagado"))
    config = Config(
        capacidades=Capacidades(vigilar_gpu=False, vigilar_ollama=False, vigilar_internet=False)
    )
    with Monitor(config) as monitor:
        snapshot = monitor.read()
    assert snapshot.network.error == DISABLED
    assert "Internet" not in render(snapshot, config.umbrales)


@pytest.mark.skipif(sys.platform != "win32", reason="le pregunta a Windows")
def test_real_windows():
    reading = read_network()
    assert reading.error is None and reading.online in (True, False)
