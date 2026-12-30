import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pynvml
import pytest

from superpet.sensors.cpu_temp import find_cpu_temp, read_cpu_temp
from superpet.sensors.gpu import GpuSensor
from superpet.sensors.ollama import read_ollama


@pytest.fixture
def serve():
    """Levanta un servidor HTTP real que responde `body` en `path`."""
    servers = []

    def start(path, body):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200 if self.path == path else 404)
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        servers.append(server)
        return f"http://127.0.0.1:{server.server_port}"

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


# --- Ollama ---


def test_ollama_loaded_model(serve):
    url = serve("/api/ps", {"models": [
        {"name": "llama3.2:3b", "size": 4000, "size_vram": 3000, "context_length": 8192}
    ]})
    (model,) = read_ollama(url + "/").models
    assert (model.name, model.size_vram, model.context_length) == ("llama3.2:3b", 3000, 8192)


def test_ollama_old_version_without_context(serve):
    (model,) = read_ollama(serve("/api/ps", {"models": [{"name": "a"}]})).models
    assert model.context_length is None


def test_ollama_idle(serve):
    reading = read_ollama(serve("/api/ps", {"models": []}))
    assert reading.models == () and reading.error is None


def test_ollama_off():
    assert read_ollama("http://127.0.0.1:9").error == "Ollama no responde"


@pytest.mark.parametrize("body", [[], {}, {"models": [1]}, {"models": 5}])
def test_ollama_unexpected_json(serve, body):
    assert "inesperada" in read_ollama(serve("/api/ps", body)).error


def test_ollama_not_json(serve):
    assert read_ollama(serve("/api/ps", b"<html>")).error


# --- Temperatura de CPU ---


def lhm(*sensors, icon="images_icon/cpu.png"):
    temps = [{"Text": t, "Value": v, "Children": []} for t, v in sensors]
    group = {"Text": "Temperatures", "Value": "", "Children": temps}
    device = {"Text": "Chip", "Value": "", "ImageURL": icon, "Children": [group]}
    return {"Text": "Sensor", "Children": [{"Text": "PC", "Children": [device]}]}


def test_cpu_temp_prefers_package_and_accepts_decimal_comma(serve):
    tree = lhm(("CPU Core #1", "70,0 °C"), ("CPU Package", "65,5 °C"))
    assert read_cpu_temp(serve("/data.json", tree)).temp_c == 65.5


def test_cpu_temp_ignores_tjmax_distance():
    tree = lhm(("Core #1 Distance to TjMax", "55.0 °C"), ("Core #1", "45.0 °C"))
    assert find_cpu_temp(tree) == 45


def test_cpu_temp_fahrenheit():
    assert find_cpu_temp(lhm(("CPU Package", "212.0 °F"))) == 100


def test_cpu_temp_ignores_other_devices():
    assert find_cpu_temp(lhm(("GPU Core", "60.0 °C"), icon="images_icon/nvidia.png")) is None


def test_cpu_temp_ignores_uncategorized_hardware_with_cpu_icon():
    tree = lhm(("CPU Package", "90.0 °C"), ("Core #1", "50.0 °C"))
    board, core = tree["Children"][0]["Children"][0]["Children"][0]["Children"]
    board["SensorId"] = "/lpc/ec/0/temperature/0"
    core["SensorId"] = "/intelcpu/0/temperature/0"
    assert find_cpu_temp(tree) == 50


def test_cpu_temp_without_permissions(serve):
    reading = read_cpu_temp(serve("/data.json", lhm(("CPU Package", "0.0 °C"))))
    assert reading.temp_c is None and "administrador" in reading.error


def test_cpu_temp_off():
    assert "no responde" in read_cpu_temp("http://127.0.0.1:9").error


# --- GPU ---


@pytest.fixture
def nvml(monkeypatch):
    """NVML simulada con una placa sana; cada test cambia lo que necesita."""
    calls = SimpleNamespace(init=0, shutdown=0)

    def count(name):
        return lambda: setattr(calls, name, getattr(calls, name) + 1)

    monkeypatch.setattr(pynvml, "nvmlInit", count("init"))
    monkeypatch.setattr(pynvml, "nvmlShutdown", count("shutdown"))
    monkeypatch.setattr(pynvml, "nvmlDeviceGetHandleByIndex", lambda i: "handle")
    monkeypatch.setattr(pynvml, "nvmlDeviceGetName", lambda h: "RTX")
    monkeypatch.setattr(pynvml, "nvmlDeviceGetTemperature", lambda h, kind: 71)
    monkeypatch.setattr(
        pynvml, "nvmlDeviceGetUtilizationRates", lambda h: SimpleNamespace(gpu=50)
    )
    monkeypatch.setattr(
        pynvml, "nvmlDeviceGetMemoryInfo", lambda h: SimpleNamespace(used=6, total=8)
    )
    return calls


def fail(code):
    def raiser(*args):
        raise pynvml.NVMLError(code)

    return raiser


def test_gpu_reading(nvml):
    reading = GpuSensor().read()
    assert (reading.temp_c, reading.load_pct, reading.vram_pct) == (71, 50, 75)


def test_gpu_unsupported_metric_keeps_the_rest(nvml, monkeypatch):
    monkeypatch.setattr(
        pynvml, "nvmlDeviceGetUtilizationRates", fail(pynvml.NVML_ERROR_NOT_SUPPORTED)
    )
    reading = GpuSensor().read()
    assert reading.load_pct is None and reading.temp_c == 71 and reading.error is None


def test_gpu_without_driver(nvml, monkeypatch):
    monkeypatch.setattr(pynvml, "nvmlInit", fail(pynvml.NVML_ERROR_LIBRARY_NOT_FOUND))
    assert "driver" in GpuSensor().read().error


def test_gpu_wrong_index_releases_nvml(nvml, monkeypatch):
    monkeypatch.setattr(
        pynvml, "nvmlDeviceGetHandleByIndex", fail(pynvml.NVML_ERROR_INVALID_ARGUMENT)
    )
    assert "índice 3" in GpuSensor(3).read().error
    assert nvml.init == nvml.shutdown == 1


def test_gpu_recovers_after_failure(nvml, monkeypatch):
    sensor = GpuSensor()
    with monkeypatch.context() as m:
        m.setattr(pynvml, "nvmlDeviceGetTemperature", fail(pynvml.NVML_ERROR_GPU_IS_LOST))
        assert sensor.read().error
    assert sensor.read().temp_c == 71
    assert nvml.init == 2
