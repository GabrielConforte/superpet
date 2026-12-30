"""Carga y validación de config.toml. Las claves están en español porque las edita el usuario."""

import math
import os
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path
from urllib.parse import urlsplit


class ConfigError(Exception):
    """La configuración no se puede usar; el mensaje es para mostrar al usuario."""


@dataclass(frozen=True)
class General:
    intervalo_segundos: float = 2.0


@dataclass(frozen=True)
class Gpu:
    indice: int = 0


@dataclass(frozen=True)
class Ollama:
    url: str = "http://127.0.0.1:11434"


@dataclass(frozen=True)
class LibreHardwareMonitor:
    url: str = "http://127.0.0.1:8085"


@dataclass(frozen=True)
class Umbrales:
    gpu_temp_alta: float = 80.0
    gpu_temp_critica: float = 87.0
    cpu_temp_alta: float = 85.0
    cpu_temp_critica: float = 95.0
    carga_alta: float = 90.0
    vram_alta: float = 95.0
    cpu_sostenida_segundos: float = 10.0
    contexto_alto: float = 80.0
    contexto_critico: float = 95.0


@dataclass(frozen=True)
class Config:
    general: General = field(default_factory=General)
    gpu: Gpu = field(default_factory=Gpu)
    ollama: Ollama = field(default_factory=Ollama)
    libre_hardware_monitor: LibreHardwareMonitor = field(default_factory=LibreHardwareMonitor)
    umbrales: Umbrales = field(default_factory=Umbrales)


def default_path() -> Path:
    base = os.environ.get("APPDATA") or Path.home() / ".config"
    return Path(base) / "SuperPet" / "config.toml"


def load(path: Path | None = None) -> Config:
    """Lee `path`. Sin `path`, usa el archivo por defecto si existe, o los valores de fábrica."""
    if path is None:
        path = default_path()
        if not path.exists():
            return Config()
    try:
        # utf-8-sig: algunos editores de Windows agregan un BOM que tomllib rechaza.
        data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as e:
        raise ConfigError(f"No se pudo leer {path}: {e.strerror or e}") from e
    except ValueError as e:  # TOML inválido o archivo que no es UTF-8
        raise ConfigError(f"{path} no es un TOML válido: {e}") from e
    return parse(data)


def parse(data: dict) -> Config:
    sections = {f.name: f.default_factory for f in fields(Config)}
    _reject_unknown(data, sections, "sección")
    config = Config(**{name: _section(cls, name, data.get(name, {}))
                       for name, cls in sections.items()})
    _validate(config)
    return config


def _reject_unknown(data: dict, known: dict, kind: str, prefix: str = "") -> None:
    for key in data:
        if key not in known:
            raise ConfigError(f"{kind} desconocida: {prefix}{key}. Válidas: {', '.join(known)}")


def _section(cls, name: str, data):
    if not isinstance(data, dict):
        raise ConfigError(f"{name} tiene que ser una sección: [{name}]")
    known = {f.name: f.type for f in fields(cls)}
    _reject_unknown(data, known, "clave", f"{name}.")
    values = {}
    for key, value in data.items():
        expected = known[key]
        if expected is float and type(value) is int:
            value = float(value)
        if type(value) is not expected or (expected is float and not math.isfinite(value)):
            label = {float: "un número", int: "un número entero", str: "un texto"}[expected]
            raise ConfigError(f"{name}.{key} tiene que ser {label}")
        values[key] = value
    return cls(**values)


def _validate(c: Config) -> None:
    u = c.umbrales
    for name in ("ollama", "libre_hardware_monitor"):
        try:
            parts = urlsplit(getattr(c, name).url)
            valid = parts.scheme in ("http", "https") and parts.hostname and parts.port != 0
        except ValueError:
            valid = False
        if not valid:
            raise ConfigError(f"{name}.url tiene que ser una dirección como http://127.0.0.1:11434")
    if c.general.intervalo_segundos < 0.5:
        raise ConfigError("general.intervalo_segundos tiene que ser 0.5 o más")
    if c.gpu.indice < 0:
        raise ConfigError("gpu.indice no puede ser negativo")
    if u.gpu_temp_alta >= u.gpu_temp_critica:
        raise ConfigError("umbrales.gpu_temp_alta tiene que ser menor que gpu_temp_critica")
    if u.cpu_temp_alta >= u.cpu_temp_critica:
        raise ConfigError("umbrales.cpu_temp_alta tiene que ser menor que cpu_temp_critica")
    if u.contexto_alto >= u.contexto_critico:
        raise ConfigError("umbrales.contexto_alto tiene que ser menor que contexto_critico")
    for name in ("carga_alta", "vram_alta", "contexto_alto", "contexto_critico"):
        if not 0 < getattr(u, name) <= 100:
            raise ConfigError(f"umbrales.{name} tiene que ser mayor que 0 y no pasar de 100")
    if u.cpu_sostenida_segundos < 0:
        raise ConfigError("umbrales.cpu_sostenida_segundos no puede ser negativo")
