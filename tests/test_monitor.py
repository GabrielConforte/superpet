from superpet.config import Capacidades, Config
from superpet.console import render
from superpet.sensors import DISABLED, Monitor


def test_disabled_sensors_are_not_read_nor_shown(monkeypatch):
    def forbidden(*args):
        raise AssertionError("no se tenía que leer")

    monkeypatch.setattr("superpet.sensors.monitor.read_ollama", forbidden)
    monkeypatch.setattr("superpet.sensors.monitor.read_cpu_temp", forbidden)
    monkeypatch.setattr("superpet.sensors.gpu.GpuSensor.read", forbidden)
    off = Capacidades(vigilar_gpu=False, vigilar_cpu_temp=False, vigilar_ollama=False)
    config = Config(capacidades=off)
    with Monitor(Config()) as monitor:
        monitor.configure(config)
        snapshot = monitor.read()
    assert snapshot.gpu.error == snapshot.ollama.error == DISABLED
    text = render(snapshot, config.umbrales)
    assert "RAM" in text and "GPU" not in text and "Ollama" not in text
