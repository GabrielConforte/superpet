"""Ícono en la bandeja del sistema."""

from PySide6.QtCore import QObject
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .icon import icon
from .pet_window import PetWindow


class Tray(QObject):
    def __init__(self, window: PetWindow):
        super().__init__(window)
        self._window = window
        self.toggle_action = QAction("Ocultar", self)
        self.toggle_action.triggered.connect(self.toggle)
        window.shown_changed.connect(self._show_state)
        window.mood_changed.connect(self._show_mood)
        # El mismo menú que la mascota, más la opción de mostrarla.
        window.add_action_first(self.toggle_action)
        self._menu = QMenu()
        self._menu.addActions(window.menu.actions())
        self._icon = QSystemTrayIcon(icon(), self)
        self._icon.setToolTip("SuperPet")
        self._icon.setContextMenu(self._menu)
        self._icon.activated.connect(self._activated)
        self._icon.show()

    def toggle(self) -> None:
        self._window.setVisible(not self._window.isVisible())

    def hide(self) -> None:
        """Saca el ícono; si no, Windows lo deja hasta que se le pasa el mouse por encima."""
        self._icon.hide()

    def _activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:  # clic izquierdo
            self.toggle()

    def _show_state(self, visible: bool) -> None:
        self.toggle_action.setText("Ocultar" if visible else "Mostrar")

    def _show_mood(self, text: str) -> None:
        self._icon.setToolTip(f"SuperPet: {text}")
