"""Arranque de la interfaz gráfica."""

import signal
import sys

from PySide6.QtWidgets import QApplication

from .. import pets
from .demo import Demo
from .pet_window import PetWindow


def run_demo() -> int:
    pet = pets.load(pets.BUILTIN_DIR / "gato-ascii")
    app = QApplication(sys.argv[:1])
    app.setApplicationName("SuperPet")
    # Qt no atiende Ctrl+C por su cuenta: que la consola pueda cerrar la mascota.
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    window = PetWindow(pet)
    window.move_to_corner()
    window.show()
    window.say("¡Hola! Clic derecho para elegir un estado.")
    Demo(window).start()
    return app.exec()
