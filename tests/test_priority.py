import subprocess
import sys

import psutil
import pytest

from superpet import priority
from superpet.config import Capacidades
from superpet.priority import HIGH, SECONDS, Booster

NORMAL = psutil.NORMAL_PRIORITY_CLASS if psutil.WINDOWS else 0


class Process:
    def __init__(self, nice=NORMAL, denied=False):
        self.value, self.denied, self.alive = nice, denied, True

    def nice(self, value=None):
        if not self.alive:
            raise psutil.NoSuchProcess(1)
        if value is None:
            return self.value
        if self.denied:
            raise psutil.AccessDenied(1)
        self.value = value

    def is_running(self):
        return self.alive


@pytest.fixture
def booster(monkeypatch):
    """Un Booster que ve los procesos de `booster.running`."""
    result = Booster()
    result.running = []
    monkeypatch.setattr(result._sensor, "find", lambda: result.running)
    return result


def test_does_nothing_until_asked(booster):
    booster.running = [Process()]
    assert booster.update(0) is None and booster.running[0].value == NORMAL
    assert Capacidades().caricia_prioridad is False


def test_raises_and_restores(booster):
    process, late = Process(), Process()
    booster.running = [process]
    booster.start(0)
    assert booster.update(0) is True and process.value == HIGH
    assert booster.update(2) is None  # avisa una sola vez
    booster.running.append(late)  # un modelo cargado mientras dura
    assert booster.update(4) is True and late.value == HIGH
    booster.start(100)  # otra caricia
    assert booster.update(SECONDS + 50) is None and process.value == HIGH
    booster.update(SECONDS + 100)
    assert process.value == late.value == NORMAL
    assert booster.update(SECONDS + 200) is None and process.value == NORMAL


def test_respects_other_changes(booster):
    changed, gone = Process(), Process()
    already = Process(HIGH)
    booster.running = [changed, gone, already]
    booster.start(0)
    booster.update(0)
    changed.value = 7  # lo cambió el usuario
    gone.alive = False
    booster.update(2)
    booster.stop()
    assert changed.value == 7 and already.value == HIGH


def test_reports_when_not_allowed(booster):
    booster.running = [Process(denied=True)]
    booster.start(0)
    assert booster.update(0) is False
    assert booster.update(2) is None


def test_with_a_real_process(booster):
    child = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    try:
        process = psutil.Process(child.pid)
        original = process.nice()
        booster.running = [process]
        booster.start(0)
        if booster.update(0) is False:
            pytest.skip("en Linux hace falta ser administrador")
        assert process.nice() == priority.HIGH
        booster.stop()
        assert process.nice() == original
    finally:
        child.communicate(b"\n")
