"""Carga de mascotas: una carpeta con mascota.toml y un .txt de cuadros por estado."""

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .mood import Mood

BUILTIN_DIR = Path(__file__).parent / "mascotas"
FRAME_SEPARATOR = "---"
_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
_MIN_FRAME_MS = 50

# Animación que se usa si la mascota no trae la del estado.
_FALLBACK = {Mood.ANNOYED_CRITICAL: Mood.ANNOYED, Mood.HOT_CRITICAL: Mood.HOT}

Frame = tuple[str, ...]  # líneas del dibujo


class PetError(Exception):
    """La mascota no se puede usar; el mensaje es para mostrar al usuario."""


@dataclass(frozen=True)
class Animation:
    frames: tuple[Frame, ...]
    color: str = "#ffffff"
    ms: int = 500
    phrase: str = ""
    accents: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Pet:
    name: str
    animations: dict[Mood, Animation]  # siempre tiene todos los estados
    columns: int  # medida que comparten todos los cuadros
    rows: int


def load(folder: Path) -> Pet:
    settings = _read_settings(folder / "mascota.toml")
    states = settings.get("estados", {})
    if not isinstance(states, dict):
        raise PetError(f"{folder.name}: [estados] tiene que ser una sección")
    for name in states:
        if name not in list(Mood):
            raise PetError(f"{folder.name}: estado desconocido: {name}")

    own = {}
    for mood in Mood:
        path = folder / f"{mood}.txt"
        if path.exists():
            own[mood] = _animation(path, states.get(mood, {}))
    if Mood.CONTENT not in own:
        raise PetError(f"{folder.name}: falta {Mood.CONTENT}.txt, que es obligatorio")

    # Todos los cuadros comparten medida para que la mascota no salte al cambiar de estado.
    frames = [frame for animation in own.values() for frame in animation.frames]
    return Pet(
        name=str(settings.get("nombre", folder.name)),
        animations={
            mood: own.get(mood) or own.get(_FALLBACK.get(mood)) or own[Mood.CONTENT]
            for mood in Mood
        },
        columns=max(len(line) for frame in frames for line in frame),
        rows=max(len(frame) for frame in frames),
    )


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except OSError as e:
        raise PetError(f"No se pudo leer {path}: {e.strerror or e}") from e
    except UnicodeDecodeError as e:
        raise PetError(f"{path} no está guardado como UTF-8") from e


def _read_settings(path: Path) -> dict:
    try:
        return tomllib.loads(_read(path))
    except tomllib.TOMLDecodeError as e:
        raise PetError(f"{path} no es un TOML válido: {e}") from e


def parse_frames(text: str) -> tuple[Frame, ...]:
    frames: list[list[str]] = [[]]
    for line in text.expandtabs(4).splitlines():
        if line.strip() == FRAME_SEPARATOR:
            frames.append([])
        else:
            frames[-1].append(line.rstrip())
    return tuple(tuple(frame) for frame in frames if any(frame))


def _animation(path: Path, settings) -> Animation:
    where = f"{path.parent.name}, estado {path.stem}"
    if not isinstance(settings, dict):
        raise PetError(f"{where}: tiene que ser una sección")
    frames = parse_frames(_read(path))
    if not frames:
        raise PetError(f"{where}: {path.name} no tiene ningún cuadro")
    unknown = settings.keys() - {"color", "ms", "frase", "acentos"}
    if unknown:
        raise PetError(f"{where}: clave desconocida: {', '.join(sorted(unknown))}")

    color, ms = settings.get("color", "#ffffff"), settings.get("ms", 500)
    accents, phrase = settings.get("acentos", {}), settings.get("frase", "")
    if type(ms) is not int or ms < _MIN_FRAME_MS:
        raise PetError(f"{where}: ms tiene que ser un entero de {_MIN_FRAME_MS} o más")
    if not isinstance(phrase, str):
        raise PetError(f"{where}: frase tiene que ser un texto")
    if not isinstance(accents, dict) or any(len(char) != 1 for char in accents):
        raise PetError(f'{where}: acentos tiene que ser como {{ "~" = "#cccccc" }}')
    for value in (color, *accents.values()):
        if not isinstance(value, str) or not _COLOR.fullmatch(value):
            raise PetError(f"{where}: {value!r} no es un color como #ffcc00")
    return Animation(frames, color, ms, phrase, accents)
