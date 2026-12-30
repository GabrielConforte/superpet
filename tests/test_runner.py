"""Las respuestas de /slots están copiadas de un Ollama 0.40 real."""

import psutil
import pytest

from superpet.sensors import http, runner
from superpet.sensors.runner import RunnerSensor


class FakeProcess:
    def __init__(self, name, cmdline=(), parent=None, cpu=0.0):
        self.info = {"name": name}
        self._name, self._cmdline, self._parent, self._cpu = name, list(cmdline), parent, cpu
        self.parent_lookups = 0

    def name(self):
        return self._name

    def cmdline(self):
        return self._cmdline

    def parent(self):
        self.parent_lookups += 1
        return self._parent

    def cpu_percent(self):
        if self._cpu is None:
            raise psutil.NoSuchProcess(1)
        return self._cpu


OLLAMA = FakeProcess("ollama.exe", ["ollama", "serve"])


def llama_server(parent=OLLAMA, port="41037", **kwargs):
    return FakeProcess("llama-server.exe", ["llama-server", "--port", port], parent, **kwargs)


def slot(processing, used, total=2048):
    return {"id": 0, "n_ctx": total, "is_processing": processing, "n_prompt_tokens": used}


@pytest.fixture
def world(monkeypatch):
    """Define los procesos que existen y qué responde /slots en cada puerto."""

    def setup(processes, slots=None):
        def get_json(url, timeout):
            try:
                return (slots or {})[url]
            except KeyError:
                raise OSError from None

        monkeypatch.setattr(runner.psutil, "process_iter", lambda attrs: processes)
        monkeypatch.setattr(http, "get_json", get_json)
        return RunnerSensor()

    return setup


URL = "http://127.0.0.1:{}/slots"


def test_reads_slots(world):
    sensor = world([OLLAMA, llama_server()], {URL.format(41037): [slot(True, 511)]})
    reading = sensor.read()
    assert (reading.generating, reading.context_used, reading.context_total) == (True, 511, 2048)


def test_several_models_report_the_fullest(world):
    sensor = world(
        [llama_server(port="1"), llama_server(port="2")],
        {
            URL.format(1): [slot(True, 100), slot(False, 1900)],
            URL.format(2): [slot(False, 1000)],
        },
    )
    reading = sensor.read()
    assert reading.generating and reading.context_used == 1900


def test_nothing_loaded(world):
    reading = world([OLLAMA, FakeProcess("otro.exe")]).read()
    assert reading.generating is None and reading.context_pct is None


def test_ignores_llama_server_from_other_programs(world):
    foreign = llama_server(parent=FakeProcess("LM Studio.exe"))
    sensor = world([foreign], {URL.format(41037): [slot(True, 5)]})
    assert sensor.read().generating is None
    sensor.read()
    assert foreign.parent_lookups == 1


@pytest.mark.parametrize(("cpu", "generating"), [(100.0, True), (0.0, False)])
@pytest.mark.parametrize("answer", [None, {"error": "x"}, [{}], ["x"]])
def test_falls_back_to_cpu_without_slots(world, cpu, generating, answer):
    slots = {} if answer is None else {URL.format(41037): answer}
    reading = world([llama_server(cpu=cpu)], slots).read()
    assert reading.generating is generating and reading.context_pct is None


def test_old_ollama_runner(world):
    old = FakeProcess("ollama", ["ollama", "runner", "--port", "9"], cpu=80.0)
    assert world([OLLAMA, old]).read().generating is True


def test_process_that_ends_meanwhile(world):
    assert world([llama_server(cpu=None)]).read().generating is None
