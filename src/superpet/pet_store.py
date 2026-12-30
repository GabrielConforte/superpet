"""Mascotas del usuario: listarlas, copiarlas y editarlas.

La que viene con el programa no se modifica nunca: para editarla se trabaja sobre una copia.
"""

import re
import shutil
import tempfile
import tomllib
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import tomlkit
import tomlkit.exceptions

from . import config, pets
from .mood import Mood
from .pets import PetError

SETTINGS = "mascota.toml"


@dataclass(frozen=True)
class PetRef:
    id: str  # nombre de la carpeta
    name: str
    folder: Path
    builtin: bool


def user_dir() -> Path:
    return config.default_path().parent / "mascotas"


def available() -> list[PetRef]:
    found = []
    for base, builtin in ((pets.BUILTIN_DIR, True), (user_dir(), False)):
        if not base.is_dir():
            continue
        for folder in sorted(base.iterdir()):
            repeated = any(pet.id == folder.name for pet in found)
            if (folder / SETTINGS).is_file() and not repeated:
                found.append(PetRef(folder.name, _name(folder), folder, builtin))
    return found


def _name(folder: Path) -> str:
    try:
        name = tomllib.loads((folder / SETTINGS).read_text(encoding="utf-8-sig")).get("nombre")
    except (OSError, ValueError):  # si está rota, el error se explica al elegirla
        name = None
    return str(name or folder.name)


def duplicate(source: PetRef, name: str) -> PetRef:
    name = name.strip()
    if not name:
        raise PetError("La mascota necesita un nombre")
    taken = {pet.id for pet in available()}
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", plain).strip("-") or "mascota"
    # Prefijo: evita los nombres que Windows reserva, como "con" o "aux".
    slug = pet_id = f"mi-{slug[:40]}"
    number = 2
    while pet_id in taken or (user_dir() / pet_id).exists():
        pet_id, number = f"{slug}-{number}", number + 1
    folder = user_dir() / pet_id
    try:
        shutil.copytree(source.folder, folder)
    except OSError as e:  # incluye shutil.Error
        shutil.rmtree(folder, ignore_errors=True)
        raise PetError(f"No se pudo copiar la mascota: {e}") from e

    def rename(document):
        document["nombre"] = name
        if source.builtin:
            document["base"] = source.id  # de dónde sale "Restaurar original"

    _edit_settings(folder, rename)
    return PetRef(pet_id, name, folder, builtin=False)


def delete(pet: PetRef) -> None:
    if pet.builtin or pet.folder.parent != user_dir():
        raise PetError("Solo se pueden borrar tus mascotas")
    try:
        shutil.rmtree(pet.folder)
    except OSError as e:
        raise PetError(f"No se pudo borrar {pet.folder}: {e.strerror or e}") from e


def base_of(folder: Path) -> Path | None:
    """La mascota original de la que se copió `folder`, si vino con el programa."""
    try:
        base = tomllib.loads((folder / SETTINGS).read_text(encoding="utf-8-sig")).get("base")
    except (OSError, ValueError):
        return None
    return next((p.folder for p in available() if p.builtin and p.id == base), None)


# --- Edición. `folder` es siempre la carpeta de una mascota del usuario. ---


def read_ascii(folder: Path, mood: Mood) -> str:
    try:
        return (folder / f"{mood}.txt").read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return ""


def save_ascii(folder: Path, mood: Mood, text: str) -> None:
    if not pets.parse_frames(text):
        raise PetError("Hace falta al menos un cuadro con algo dibujado")
    _write(folder / f"{mood}.txt", text.rstrip("\n") + "\n")


def save_state(folder: Path, mood: Mood, **values) -> None:
    """Cambia color, ms o frase de un estado."""

    def change(document):
        states = document.setdefault("estados", tomlkit.table(is_super_table=True))
        states.setdefault(mood.value, tomlkit.table()).update(values)

    _edit_settings(folder, change)


def set_images(folder: Path, mood: Mood, files: Sequence[Path]) -> None:
    """Copia `files` como animación del estado, ordenados por nombre."""
    target = folder / mood
    try:
        temporary = Path(tempfile.mkdtemp(prefix=f".{mood}-", dir=folder))
        try:
            for i, file in enumerate(sorted(files, key=pets.natural_order), start=1):
                shutil.copyfile(file, temporary / f"{i:03}{file.suffix.lower()}")
            # Recién ahora se tocan las anteriores: si la copia falla, siguen ahí. Los archivos
            # elegidos pueden ser esas mismas imágenes.
            _remove_images(folder, mood)
            target.mkdir(exist_ok=True)
            for file in temporary.iterdir():
                file.replace(target / file.name)
        finally:
            shutil.rmtree(temporary, ignore_errors=True)
    except OSError as e:
        raise PetError(f"No se pudieron copiar las imágenes: {e}") from e


def clear_images(folder: Path, mood: Mood) -> None:
    """Vuelve al dibujo ASCII, que nunca se borra."""
    try:
        _remove_images(folder, mood)
    except OSError as e:
        raise PetError(f"No se pudieron quitar las imágenes: {e}") from e


def restore_state(folder: Path, mood: Mood) -> None:
    base = base_of(folder)
    if base is None:
        raise PetError("Esta mascota no tiene una original para restaurar")
    clear_images(folder, mood)
    _write(folder / f"{mood}.txt", read_ascii(base, mood))
    original = tomlkit.parse((base / SETTINGS).read_text(encoding="utf-8"))["estados"][mood.value]

    def change(document):
        states = document.setdefault("estados", tomlkit.table(is_super_table=True))
        states[mood.value] = original

    _edit_settings(folder, change)


def _remove_images(folder: Path, mood: Mood) -> None:
    for image in pets.find_images(folder, mood):
        image.unlink()
    target = folder / mood
    if target.is_dir() and not any(target.iterdir()):
        target.rmdir()


def _edit_settings(folder: Path, change) -> None:
    path = folder / SETTINGS
    try:
        document = tomlkit.parse(path.read_text(encoding="utf-8-sig"))
        change(document)
        text = tomlkit.dumps(document)
    except (OSError, ValueError, AttributeError, tomlkit.exceptions.TOMLKitError) as e:
        raise PetError(f"No se pudo modificar {path}: {e}") from e
    _write(path, text)


def _write(path: Path, text: str) -> None:
    try:
        config.write_text(path, text)
    except OSError as e:
        raise PetError(f"No se pudo guardar {path}: {e.strerror or e}") from e
