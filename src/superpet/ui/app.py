"""Arranque de la interfaz gráfica."""

import signal
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from ..config import Config
from .control_panel import ControlPanel
from .demo import Demo
from .live import Live
from .pet_window import PetWindow
from .settings import Library, Settings


class SuperPet:
    """Une la mascota, los sensores (o la demo) y el panel de control."""

    def __init__(self, config: Config, path: Path, demo: bool):
        self.settings = Settings(config, path)
        self.library = Library(self.settings)
        self.window = PetWindow(self.library.pet)
        self.window.configure(config.apariencia, config.capacidades)
        self.live = None if demo else Live(self.window, self.settings)
        self.demo = Demo(self.window) if demo else None
        self.panel = ControlPanel(self.settings, self.library)
        self.window.add_action("Panel de control", self.panel.open)
        self.settings.changed.connect(self._apply)
        self.library.changed.connect(lambda: self.window.set_pet(self.library.pet))

    def start(self) -> None:
        self.window.move_to_corner()
        self.window.show()
        if self.library.startup_error:
            self.window.say(self.library.startup_error)
        elif self.demo:
            self.window.say("¡Hola! Clic derecho para elegir un estado.")
        else:
            self.window.say("¡Hola! Haceme clic para ver los medidores.")
        (self.demo or self.live).start()

    def stop(self) -> None:
        self.panel.animations.save_pending()
        self.settings.flush()
        if self.live:
            self.live.stop()

    def _apply(self, config: Config) -> None:
        self.window.configure(config.apariencia, config.capacidades)
        if self.live:
            self.live.configure(config)


def run(config: Config, path: Path, demo: bool) -> int:
    app = QApplication(sys.argv[:1])
    app.setApplicationName("SuperPet")
    # Qt no atiende Ctrl+C por su cuenta: que la consola pueda cerrar la mascota.
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    pet = SuperPet(config, path, demo)
    pet.start()
    try:
        return app.exec()
    finally:
        pet.stop()
