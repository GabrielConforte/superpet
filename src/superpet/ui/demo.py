"""Modo demo: recorre los estados sin leer ningún sensor."""

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QMenu

from ..mood import Mood
from .pet_window import PetWindow

STEP_MS = 5000
SONG = "Canción de ejemplo – Tu artista preferido"


class Demo(QObject):
    def __init__(self, window: PetWindow):
        super().__init__(window)
        self._window = window
        self._order = list(Mood)
        self._timer = QTimer(self, interval=STEP_MS, timeout=self._advance)

        menu = QMenu("Demo", window)
        group = QActionGroup(menu)  # una sola opción marcada a la vez
        self.cycle_action = menu.addAction("Recorrer todos", self.start)
        menu.addSeparator()
        self.mood_actions = {
            mood: menu.addAction(mood.label, lambda mood=mood: self.hold(mood)) for mood in Mood
        }
        for action in (self.cycle_action, *self.mood_actions.values()):
            action.setCheckable(True)
            group.addAction(action)
        window.add_menu(menu)
        window.set_song(SONG)
        window.clicked.connect(window.say_phrase)

    def start(self) -> None:
        self.cycle_action.setChecked(True)
        self._timer.start()

    def hold(self, mood: Mood) -> None:
        """Se queda en un estado hasta elegir otra opción."""
        self.mood_actions[mood].setChecked(True)
        self._timer.stop()
        self._window.set_mood(mood)

    def _advance(self) -> None:
        current = self._order.index(self._window.mood)
        self._window.set_mood(self._order[(current + 1) % len(self._order)])
