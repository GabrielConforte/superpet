from dataclasses import replace
from pathlib import Path

import pytest

from superpet import config

EXAMPLE = Path(__file__).parent.parent / "config.example.toml"


def test_example_matches_defaults():
    assert config.load(EXAMPLE) == config.Config()


def test_missing_default_file_uses_defaults(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert config.load() == config.Config()


def test_partial_file_with_bom(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text("[umbrales]\ngpu_temp_alta = 70\n", encoding="utf-8-sig")
    cfg = config.load(path)
    assert cfg.umbrales.gpu_temp_alta == 70.0
    assert cfg.umbrales.gpu_temp_critica == 87.0


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"umbral": {}}, "sección desconocida: umbral"),
        ({"gpu": {"index": 1}}, "clave desconocida: gpu.index"),
        ({"gpu": 1}, "gpu tiene que ser una sección"),
        ({"gpu": {"indice": True}}, "número entero"),
        ({"gpu": {"indice": -1}}, "negativo"),
        ({"umbrales": {"gpu_temp_alta": 90}}, "menor que gpu_temp_critica"),
        ({"umbrales": {"carga_alta": float("nan")}}, "un número"),
        ({"umbrales": {"contexto_critico": 80}}, "menor que contexto_critico"),
        ({"umbrales": {"vram_alta": 0}}, "vram_alta tiene que ser mayor que 0"),
        ({"umbrales": {"cpu_sostenida_segundos": -1}}, "negativo"),
        ({"general": {"intervalo_segundos": 0}}, "0.5 o más"),
        ({"ollama": {"url": "127.0.0.1:11434"}}, "ollama.url"),
        ({"ollama": {"url": "http://127.0.0.1:abc"}}, "ollama.url"),
        ({"ollama": {"url": "https://ollama.com"}}, "de esta PC"),
        ({"ollama": {"url": "http://127.0.0.1@example.com"}}, "de esta PC"),
        ({"libre_hardware_monitor": {"url": "http://192.168.0.5:8085"}}, "de esta PC"),
    ],
)
def test_invalid(data, message):
    with pytest.raises(config.ConfigError, match=message):
        config.parse(data)


def test_unreadable_files(tmp_path):
    with pytest.raises(config.ConfigError, match="No se pudo leer"):
        config.load(tmp_path / "no-existe.toml")
    path = tmp_path / "config.toml"
    path.write_text("[gpu", encoding="utf-8")
    with pytest.raises(config.ConfigError, match="TOML válido"):
        config.load(path)


def test_save_writes_only_changes_and_keeps_comments(tmp_path):
    path = tmp_path / "nueva" / "config.toml"
    config.save(config.Config(), path)
    assert path.read_text(encoding="utf-8").strip() == ""

    path.write_text("# mío\n[umbrales]\ngpu_temp_alta = 70 # ojo\n", encoding="utf-8")
    cfg = config.load(path)
    cfg = replace(
        cfg,
        umbrales=replace(cfg.umbrales, gpu_temp_alta=80.0),
        apariencia=replace(cfg.apariencia, opacidad=0.5),
        capacidades=replace(cfg.capacidades, globos=False),
    )
    config.save(cfg, path)
    text = path.read_text(encoding="utf-8")
    assert "# mío" in text and "# ojo" in text and "carga_alta" not in text
    assert config.load(path) == cfg


def test_save_reports_failure(tmp_path):
    (tmp_path / "archivo").write_text("")
    with pytest.raises(config.ConfigError, match="No se pudo guardar"):
        config.save(config.Config(), tmp_path / "archivo" / "config.toml")
