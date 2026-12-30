"""Pomodoro en la mascota: triple clic, menú, letrero y frases."""

import time

from PySide6.QtCore import QObject, QTimer, Signal

from ..config import Pomodoro as Times
from ..meters import Meter
from ..mood import Mood
from ..pomodoro import Phase, Pomodoro, clock
from .pet_window import PetWindow

TICK_MS = 200  # menos que un segundo, para que el reloj no se saltee ninguno
NOTICE_MS = 15_000  # los cambios de etapa quedan un rato: el usuario puede estar en otra cosa
RED, GREEN, YELLOW = "#ff6b57", "#7dffcb", "#fcee0a"
HINT = " Triple clic para seguir."


class PomodoroControl(QObject):
    changed = Signal()  # cambió el estado que corresponde mostrar

    def __init__(self, window: PetWindow, times: Times):
        super().__init__(window)
        self._window = window
        self._pomodoro = Pomodoro(times.focus_minutos, times.descanso_minutos)
        self._timer = QTimer(self, interval=TICK_MS, timeout=self._tick)
        window.triple_clicked.connect(self.toggle)
        self._toggle_action = window.add_action("", self.toggle)
        self._stop_action = window.add_action("Terminar pomodoro", self.stop)
        self._show()

    def configure(self, times: Times) -> None:
        self._pomodoro.configure(times.focus_minutos, times.descanso_minutos)

    @property
    def mood(self) -> Mood | None:
        """En pausa no hay: la mascota vuelve a lo suyo."""
        if self._pomodoro.paused:
            return None
        return {Phase.FOCUS: Mood.FOCUS, Phase.BREAK: Mood.BREAK}.get(self._pomodoro.phase)

    def toggle(self) -> None:
        self._pomodoro.toggle(time.monotonic())
        self._timer.start()
        if self._pomodoro.paused:
            self._announce("En pausa." + HINT)
        elif self._pomodoro.phase is Phase.FOCUS:
            self._announce("A concentrarse. Yo te cuido.")
        else:
            self._announce("Seguimos descansando.")

    def stop(self) -> None:
        self._pomodoro.stop()
        self._announce("Pomodoro terminado.")

    def meters(self) -> list[Meter]:
        pomodoro, now = self._pomodoro, time.monotonic()
        if not pomodoro.counting:
            return []
        name = "Focus" if pomodoro.phase is Phase.FOCUS else "Descanso"
        text = f"{name}, quedan {clock(pomodoro.left(now))}"
        if pomodoro.paused:
            text += " (en pausa)"
        if pomodoro.done:
            text += f". Completados: {pomodoro.done}"
        return [Meter("Pomodoro", text, 100 * pomodoro.progress(now))]

    def _tick(self) -> None:
        if not self._pomodoro.update(time.monotonic()):
            self._show()
            return
        match self._pomodoro.phase:
            case Phase.BREAK:
                self._announce("¡Bien ahí! Estirá las patas.", NOTICE_MS)
            case Phase.READY:
                self._announce("Terminó el descanso." + HINT, NOTICE_MS)
            case _:  # nadie siguió
                self._show()

    def _announce(self, text: str, ms: int = 0) -> None:
        self._show()
        # Antes, para que nadie más empiece a hablar; y después, porque al cambiar de estado la
        # mascota dice la frase de ese estado.
        self._window.say(text, ms)
        self.changed.emit()
        self._window.say(text, ms)

    def _show(self) -> None:
        pomodoro = self._pomodoro
        time_left = clock(pomodoro.left(time.monotonic()))
        match pomodoro.phase:
            case Phase.OFF:
                sign, color, action = "", "", "Iniciar pomodoro (triple clic)"
                hint = "¡Un clic más y arranca el pomodoro!"
                self._timer.stop()
            case Phase.READY:
                sign, color, action = "¿SEGUIMOS?", YELLOW, "Seguir con otro focus (triple clic)"
                hint = "¡Un clic más y seguimos!"
            case _ if pomodoro.paused:
                sign, color, action = f"PAUSA {time_left}", YELLOW, "Seguir (triple clic)"
                hint = "¡Un clic más y seguimos!"
            case phase:
                focus = phase is Phase.FOCUS
                sign = f"{'FOCUS' if focus else 'RELAX'} {time_left}"
                color, action = RED if focus else GREEN, "Pausar pomodoro (triple clic)"
                hint = "Un clic más y pausamos."
        self._window.set_countdown(sign, color)
        self._window.second_click_hint = hint
        self._toggle_action.setText(action)
        self._stop_action.setVisible(pomodoro.phase is not Phase.OFF)
