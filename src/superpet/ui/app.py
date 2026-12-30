"""Arranque de la interfaz gráfica."""

import signal
import sys
from pathlib import Path

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from .. import autostart
from ..config import Config
from .control_panel import ControlPanel
from .demo import Demo
from .icon import icon
from .live import Live
from .pet_window import PetWindow
from .settings import Library, Settings
from .single import SingleInstance, default_name
from .tray import Tray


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
        # Al final, cuando el menú ya está completo.
        self.tray = Tray(self.window) if QSystemTrayIcon.isSystemTrayAvailable() else None
        self.window.moved.connect(self._remember_position)
        self.settings.changed.connect(self._apply)
        self.library.changed.connect(lambda: self.window.set_pet(self.library.pet))

    def start(self) -> None:
        position = self.settings.config.apariencia.posicion
        if position:
            self.window.move_to(QPoint(*map(int, position.split(","))))
        else:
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
        if self.tray:
            self.tray.hide()

    def _remember_position(self) -> None:
        position = self.window.pos()
        self.settings.update("apariencia", posicion=f"{position.x()},{position.y()}")

    def _apply(self, config: Config) -> None:
        self.window.configure(config.apariencia, config.capacidades)
        if self.live:
            self.live.configure(config)


def run(config: Config, path: Path, demo: bool) -> int:
    app = _create_app()
    single = SingleInstance(default_name(), app)
    if not demo:
        if not single.acquire():
            return 0
        autostart.refresh()
    pet = SuperPet(config, path, demo)
    single.woken.connect(pet.window.show)
    pet.start()
    try:
        return app.exec()
    finally:
        pet.stop()
        single.release()


def show_error(message: str) -> None:
    """Para errores antes de abrir la mascota: el .exe no tiene consola donde mostrarlos."""
    app = _create_app()  # noqa: F841 - tiene que existir mientras se ve el mensaje
    QMessageBox.critical(None, "SuperPet", message)


def _create_app() -> QApplication:
    app = QApplication(sys.argv[:1])
    app.setApplicationName("SuperPet")
    app.setWindowIcon(icon())
    # Con la mascota oculta, cerrar otra ventana no tiene que terminar el programa.
    app.setQuitOnLastWindowClosed(False)
    # Qt no atiende Ctrl+C por su cuenta: que la consola pueda cerrar la mascota.
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    return app
