"""Carga de mascotas: una carpeta con mascota.toml y, por cada estado, su animación.

La animación de un estado es <estado>.txt (cuadros ASCII) o una carpeta <estado>/ con imágenes,
que tiene prioridad. Las imágenes se muestran por orden de nombre.
"""

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .mood import Mood

BUILTIN_DIR = Path(__file__).parent / "mascotas"
FRAME_SEPARATOR = "---"
_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
MIN_FRAME_MS = 50
MAX_GLITCHES = 10
IMAGE_SUFFIXES = (".png", ".gif", ".webp")
_DEFAULT_SIZE = (21, 7)  # columnas y filas si la mascota no tiene ningún dibujo ASCII

# Animación que se usa si la mascota no trae la del estado.
_FALLBACK = {
    Mood.ANNOYED_CRITICAL: Mood.ANNOYED,
    Mood.HOT_CRITICAL: Mood.HOT,
    Mood.CONTENT_CRITICAL: Mood.CONTENT,
}

Frame = tuple[str, ...]  # líneas del dibujo


class PetError(Exception):
    """La mascota no se puede usar; el mensaje es para mostrar al usuario."""


@dataclass(frozen=True)
class Animation:
    frames: tuple[Frame, ...] = ()
    images: tuple[Path, ...] = ()  # si hay, se usan en lugar de `frames`
    color: str = "#ffffff"
    ms: int = 500
    phrase: str = ""
    accents: dict[str, str] = field(default_factory=dict)
    neon: str = ""  # segundo color: degradado, resplandor y cortes de señal; vacío, sin efecto
    glitches: int = 1  # cortes de señal por vuelta, con neón; de 2 en adelante, más fuertes
    random_frames: int = 0  # los últimos cuadros que salen solo cada tanto, de a uno


@dataclass(frozen=True)
class Pet:
    name: str
    animations: dict[Mood, Animation]  # siempre tiene todos los estados
    columns: int  # medida que comparten todos los cuadros
    rows: int
    head: int = 100  # % del alto del cuerpo, desde arriba, donde se la acaricia


def load(folder: Path) -> Pet:
    settings = _read_settings(folder / "mascota.toml")
    states = settings.get("estados", {})
    if not isinstance(states, dict):
        raise PetError(f"{folder.name}: [estados] tiene que ser una sección")
    for name in states:
        if name not in list(Mood):
            raise PetError(f"{folder.name}: estado desconocido: {name}")

    head = settings.get("cabeza", 100)
    if type(head) is not int or not 1 <= head <= 100:
        raise PetError(f"{folder.name}: cabeza tiene que ser un entero de 1 a 100")

    own = {}
    for mood in Mood:
        images = find_images(folder, mood)
        if images or (folder / f"{mood}.txt").exists():
            own[mood] = _animation(folder, mood, images, states.get(mood, {}))
    if Mood.NORMAL not in own:
        raise PetError(f"{folder.name}: falta la animación {Mood.NORMAL}, que es obligatoria")

    # Todos los cuadros comparten medida para que la mascota no salte al cambiar de estado.
    frames = [frame for animation in own.values() for frame in animation.frames]
    return Pet(
        name=str(settings.get("nombre", folder.name)),
        animations={
            mood: own.get(mood) or own.get(_FALLBACK.get(mood)) or own[Mood.NORMAL]
            for mood in Mood
        },
        columns=max((len(line) for frame in frames for line in frame), default=_DEFAULT_SIZE[0]),
        rows=max((len(frame) for frame in frames), default=_DEFAULT_SIZE[1]),
        head=head,
    )


def find_images(folder: Path, mood: Mood) -> tuple[Path, ...]:
    try:
        files = [f for f in (folder / mood).iterdir() if f.suffix.lower() in IMAGE_SUFFIXES]
    except (FileNotFoundError, NotADirectoryError):
        return ()
    except OSError as e:
        raise PetError(f"No se pudo leer {folder / mood}: {e.strerror or e}") from e
    return tuple(sorted(files, key=natural_order))


def natural_order(path: Path) -> list:
    """Ordena por nombre poniendo 2.png antes que 10.png."""
    parts = re.split(r"([0-9]+)", path.name.lower())
    return [int(part) if i % 2 else part for i, part in enumerate(parts)]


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


def _animation(folder: Path, mood: Mood, images: tuple[Path, ...], settings) -> Animation:
    where, path = f"{folder.name}, estado {mood}", folder / f"{mood}.txt"
    if not isinstance(settings, dict):
        raise PetError(f"{where}: tiene que ser una sección")
    frames = parse_frames(_read(path)) if path.exists() else ()
    if not frames and not images:
        raise PetError(f"{where}: {path.name} no tiene ningún cuadro")
    unknown = settings.keys() - {"color", "ms", "frase", "acentos", "neon", "cortes", "al_azar"}
    if unknown:
        raise PetError(f"{where}: clave desconocida: {', '.join(sorted(unknown))}")

    color, ms = settings.get("color", "#ffffff"), settings.get("ms", 500)
    accents, phrase = settings.get("acentos", {}), settings.get("frase", "")
    neon = settings.get("neon", "")
    if type(ms) is not int or ms < MIN_FRAME_MS:
        raise PetError(f"{where}: ms tiene que ser un entero de {MIN_FRAME_MS} o más")
    glitches = settings.get("cortes", 1)
    if type(glitches) is not int or not 0 <= glitches <= MAX_GLITCHES:
        raise PetError(f"{where}: cortes tiene que ser un entero de 0 a {MAX_GLITCHES}")
    random_frames = settings.get("al_azar", 0)
    if type(random_frames) is not int or random_frames < 0:
        raise PetError(f"{where}: al_azar tiene que ser un entero, de 0 en adelante")
    if not isinstance(phrase, str):
        raise PetError(f"{where}: frase tiene que ser un texto")
    if not isinstance(accents, dict) or any(len(char) != 1 for char in accents):
        raise PetError(f'{where}: acentos tiene que ser como {{ "~" = "#cccccc" }}')
    for value in (color, *accents.values(), *([] if neon == "" else [neon])):
        if not isinstance(value, str) or not _COLOR.fullmatch(value):
            raise PetError(f"{where}: {value!r} no es un color como #ffcc00")
    return Animation(frames, images, color, ms, phrase, accents, neon, glitches, random_frames)
