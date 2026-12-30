"""Carga, validación y guardado de config.toml.

Las claves están en español porque las edita el usuario.
"""

import math
import os
import re
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path
from urllib.parse import urlsplit

import tomlkit
import tomlkit.exceptions

from .offline import is_local

_TYPE_NAMES = {
    float: "un número",
    int: "un número entero",
    str: "un texto",
    bool: "true o false",
}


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
    programa_ram: float = 30.0
    programa_cpu: float = 50.0
    disco_libre: float = 15.0


@dataclass(frozen=True)
class Apariencia:
    mascota: str = "gato-puntos"  # nombre de la carpeta
    tamano: int = 20  # alto de la letra, en píxeles; las imágenes acompañan
    opacidad: float = 1.0
    velocidad: float = 1.0
    posicion: str = ""  # "x,y" de la ventana; vacío es la esquina


@dataclass(frozen=True)
class Capacidades:
    vigilar_gpu: bool = True
    vigilar_cpu_temp: bool = True
    vigilar_ollama: bool = True
    vigilar_musica: bool = True
    vigilar_internet: bool = True
    vigilar_programas: bool = True
    vigilar_disco: bool = True
    reaccion_calor: bool = True
    reaccion_sobrecarga: bool = True
    reaccion_contexto: bool = True
    reaccion_corte: bool = True
    reaccion_pensar: bool = True
    reaccion_dormir: bool = True
    reaccion_modelo: bool = True
    reaccion_crecimiento: bool = True
    reaccion_logros: bool = True
    caricias: bool = True
    caricia_prioridad: bool = False  # cambia algo fuera de SuperPet: lo decide el usuario
    frases_contexto: bool = True
    globos: bool = True
    letrero_musica: bool = True
    siempre_visible: bool = True


@dataclass(frozen=True)
class Chat:
    modelo: str = ""  # el último elegido
    instrucciones: str = ""  # mensaje de sistema, para darle una personalidad
    limite_respuesta: int = 0  # tokens; 0 es sin límite
    personalidad: str = ""  # de la mascota, para las frases que escribe el modelo


@dataclass(frozen=True)
class Pomodoro:
    focus_minutos: int = 25
    descanso_minutos: int = 5


@dataclass(frozen=True)
class Proyectos:
    carpeta: str = ""  # donde se buscan commits nuevos; vacía, no se busca


@dataclass(frozen=True)
class Config:
    general: General = field(default_factory=General)
    gpu: Gpu = field(default_factory=Gpu)
    ollama: Ollama = field(default_factory=Ollama)
    libre_hardware_monitor: LibreHardwareMonitor = field(default_factory=LibreHardwareMonitor)
    umbrales: Umbrales = field(default_factory=Umbrales)
    apariencia: Apariencia = field(default_factory=Apariencia)
    capacidades: Capacidades = field(default_factory=Capacidades)
    chat: Chat = field(default_factory=Chat)
    proyectos: Proyectos = field(default_factory=Proyectos)
    pomodoro: Pomodoro = field(default_factory=Pomodoro)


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
    validate(config)
    return config


def save(config: Config, path: Path) -> None:
    """Actualiza `path` sin perder los comentarios ni el orden que tenga."""
    try:
        text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
        document = tomlkit.parse(text)
        default = Config()
        for section in fields(Config):
            values, defaults = getattr(config, section.name), getattr(default, section.name)
            for key in fields(values):
                value = getattr(values, key.name)
                present = section.name in document and key.name in document[section.name]
                # Lo que nunca se cambió no se escribe: sigue al valor de fábrica.
                if present or value != getattr(defaults, key.name):
                    if section.name not in document:
                        document[section.name] = tomlkit.table()
                    if not present or document[section.name][key.name] != value:
                        document[section.name][key.name] = value
        write_text(path, tomlkit.dumps(document))
    except (OSError, ValueError, tomlkit.exceptions.TOMLKitError) as e:
        raise ConfigError(f"No se pudo guardar {path}: {e}") from e


def write_text(path: Path, text: str) -> None:
    """Escribe todo o nada: un corte a mitad de camino no deja el archivo roto."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temporary, path)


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
            raise ConfigError(f"{name}.{key} tiene que ser {_TYPE_NAMES[expected]}")
        values[key] = value
    return cls(**values)


def validate(c: Config) -> None:
    u = c.umbrales
    for name in ("ollama", "libre_hardware_monitor"):
        try:
            parts = urlsplit(getattr(c, name).url)
            valid = parts.scheme in ("http", "https") and parts.hostname and parts.port != 0
        except ValueError:
            valid = False
        if not valid:
            raise ConfigError(f"{name}.url tiene que ser una dirección como http://127.0.0.1:11434")
        if not is_local(parts.hostname):
            raise ConfigError(f"{name}.url tiene que ser de esta PC (127.0.0.1)")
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
    percentages = (
        "carga_alta",
        "vram_alta",
        "contexto_alto",
        "contexto_critico",
        "programa_ram",
        "programa_cpu",
    )
    for name in percentages:
        if not 0 < getattr(u, name) <= 100:
            raise ConfigError(f"umbrales.{name} tiene que ser mayor que 0 y no pasar de 100")
    for name in ("focus_minutos", "descanso_minutos"):
        if not 1 <= getattr(c.pomodoro, name) <= 180:
            raise ConfigError(f"pomodoro.{name} tiene que estar entre 1 y 180")
    if c.chat.limite_respuesta < 0:
        raise ConfigError("chat.limite_respuesta no puede ser negativo")
    a = c.apariencia
    if not 8 <= a.tamano <= 60:
        raise ConfigError("apariencia.tamano tiene que estar entre 8 y 60")
    if not 0.2 <= a.opacidad <= 1:
        raise ConfigError("apariencia.opacidad tiene que estar entre 0.2 y 1")
    if not 0.25 <= a.velocidad <= 4:
        raise ConfigError("apariencia.velocidad tiene que estar entre 0.25 y 4")
    if not re.fullmatch(r"(-?\d{1,6},-?\d{1,6})?", a.posicion, re.ASCII):
        raise ConfigError('apariencia.posicion tiene que ser como "100,200", o vacía')
    if u.disco_libre < 0:
        raise ConfigError("umbrales.disco_libre no puede ser negativo")
    if u.cpu_sostenida_segundos < 0:
        raise ConfigError("umbrales.cpu_sostenida_segundos no puede ser negativo")
