import pytest

from superpet.__main__ import main
from superpet.config import Umbrales
from superpet.console import render
from superpet.meters import GIB
from superpet.sensors import (
    CpuTempReading,
    GpuReading,
    OllamaModel,
    OllamaReading,
    RunnerReading,
    Snapshot,
    SystemReading,
)

SYSTEM = SystemReading(cpu_pct=12, ram_pct=95, ram_used=30 * GIB, ram_total=32 * GIB)


def test_render_everything_available():
    text = render(
        Snapshot(
            GpuReading("RTX", 88, 99, 7 * GIB, 8 * GIB),
            SYSTEM,
            CpuTempReading(86),
            OllamaReading((OllamaModel("llama3.2", 4 * GIB, 2 * GIB, 8192),)),
            RunnerReading(True, 7000, 8192),
        ),
        Umbrales(),
    )
    assert "88 °C  [CRÍTICO]" in text
    assert "86 °C  [ALTO]" in text
    assert "30.0 de 32.0 GiB, 95 %  [ALTO]" in text
    assert "7000 de 8192 tokens, 85 %  [ALTO]" in text
    assert "generando" in text
    assert "4.0 GiB, 50 % en GPU" in text


def test_render_nothing_available():
    text = render(
        Snapshot(
            GpuReading(error="sin driver"),
            SYSTEM,
            CpuTempReading(error="apagado"),
            OllamaReading(error="Ollama no responde"),
        ),
        Umbrales(),
    )
    assert text.count("no disponible") == 3


@pytest.fixture(autouse=True)
def _no_user_config(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))


def test_main_reads_once(capsys):
    assert main(["--datos", "--una-vez"]) == 0
    assert "RAM" in capsys.readouterr().out


def test_main_reports_bad_config(capsys):
    assert main(["--datos", "--config", "no-existe.toml"]) == 2
    assert "Error de configuración" in capsys.readouterr().err
