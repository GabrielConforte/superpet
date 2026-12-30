"""Estado que comparten la mascota y el panel de control."""

from collections.abc import Callable
from dataclasses import fields, replace
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from .. import config, pet_store, pets
from ..config import Config
from ..pet_store import PetRef
from ..pets import Pet, PetError

SAVE_DELAY_MS = 400  # para no escribir el disco con cada paso de un control deslizante


class Settings(QObject):
    """La configuración vigente. Cada cambio se aplica al instante y se guarda enseguida."""

    changed = Signal(object)  # Config
    failed = Signal(str)

    def __init__(self, current: Config, path: Path, parent: QObject | None = None):
        super().__init__(parent)
        self.config = current
        self._path = path
        self._timer = QTimer(self, singleShot=True, interval=SAVE_DELAY_MS, timeout=self._save)

    def update(self, section: str, **values) -> None:
        new_section = replace(getattr(self.config, section), **values)
        changed = replace(self.config, **{section: new_section})
        if changed == self.config:
            return
        try:
            config.validate(changed)
        except config.ConfigError as e:
            self.failed.emit(str(e))
            return
        self.config = changed
        self._timer.start()
        self.changed.emit(changed)

    def reset(self, section: str) -> None:
        default = getattr(Config(), section)
        self.update(section, **{f.name: getattr(default, f.name) for f in fields(default)})

    def flush(self) -> None:
        """Guarda ya lo que esté pendiente."""
        if self._timer.isActive():
            self._timer.stop()
            self._save()

    def _save(self) -> None:
        try:
            config.save(self.config, self._path)
        except config.ConfigError as e:
            self.failed.emit(str(e))


class Library(QObject):
    """La mascota elegida y sus cambios."""

    changed = Signal()  # otra mascota, o la misma editada
    listed = Signal()  # cambió la lista de mascotas
    notice = Signal(str)

    def __init__(self, settings: Settings, parent: QObject | None = None):
        super().__init__(parent)
        self._settings = settings
        self.startup_error = ""
        self.ref: PetRef
        self.pet: Pet
        wanted = settings.config.apariencia.mascota
        options = pet_store.available()
        default = next(p for p in options if p.id == config.Apariencia().mascota)
        chosen = next((p for p in options if p.id == wanted), None)
        try:
            if chosen is None:
                raise PetError(f"No encontré la mascota {wanted}")
            self.ref, self.pet = chosen, pets.load(chosen.folder)
        except PetError as e:
            # La elección guardada no se toca: quizás el usuario la arregla y vuelve a abrir.
            self.startup_error = str(e)
            self.ref, self.pet = default, pets.load(default.folder)

    def select(self, pet_id: str) -> None:
        ref = next((p for p in pet_store.available() if p.id == pet_id), None)
        try:
            if ref is None:
                raise PetError("Esa mascota ya no está")
            pet = pets.load(ref.folder)
        except PetError as e:
            self.notice.emit(str(e))
            self.listed.emit()  # para que la lista vuelva a marcar la vigente
            return
        self._use(ref, pet)

    def edit(self, action: Callable[[Path], None]) -> bool:
        """Aplica `action` a la carpeta de la mascota. Si es la original, a una copia nueva."""
        ref = self.ref
        copied = None
        try:
            if ref.builtin:
                ref = copied = pet_store.duplicate(ref, f"{ref.name} (mi versión)")
            action(ref.folder)
            pet = pets.load(ref.folder)
        except PetError as e:
            if copied:
                pet_store.delete(copied)
            self.notice.emit(str(e))
            return False
        self._use(ref, pet)
        if copied:
            self.listed.emit()
            self.notice.emit(f"La original no se modifica: ahora usás «{ref.name}».")
        return True

    def duplicate(self, name: str) -> None:
        try:
            ref = pet_store.duplicate(self.ref, name)
            pet = pets.load(ref.folder)
        except PetError as e:
            self.notice.emit(str(e))
            return
        self._use(ref, pet)
        self.listed.emit()

    def delete(self) -> None:
        ref = self.ref
        # Primero se deja de usar.
        self.select(config.Apariencia().mascota)
        try:
            pet_store.delete(ref)
        except PetError as e:
            self.notice.emit(str(e))
        self.listed.emit()

    def _use(self, ref: PetRef, pet: Pet) -> None:
        self.ref, self.pet = ref, pet
        self._settings.update("apariencia", mascota=ref.id)
        self.changed.emit()
