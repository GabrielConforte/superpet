"""Pomodoro: un rato de focus y uno de descanso. Solo lleva la cuenta; no sabe de la interfaz.

`now` son segundos de un reloj monótono.
"""

from enum import Enum
from math import ceil

READY_SECONDS = 10 * 60  # cuánto se espera, después del descanso, a que el usuario siga


class Phase(Enum):
    OFF = 0
    FOCUS = 1
    BREAK = 2
    READY = 3  # terminó el descanso: el focus siguiente lo arranca el usuario


class Pomodoro:
    def __init__(self, focus_minutes: int, break_minutes: int):
        self.configure(focus_minutes, break_minutes)
        self.done = 0  # focus completados desde que se inició
        self._enter(Phase.OFF, 0, 0)

    def configure(self, focus_minutes: int, break_minutes: int) -> None:
        """Vale desde la próxima etapa: la que está en curso no cambia de largo."""
        self._focus, self._break = focus_minutes * 60, break_minutes * 60

    @property
    def paused(self) -> bool:
        return self._left is not None

    @property
    def counting(self) -> bool:
        return self.phase in (Phase.FOCUS, Phase.BREAK)

    def toggle(self, now: float) -> None:
        """Inicia, pausa o sigue, según corresponda."""
        if not self.counting:
            if self.phase is Phase.OFF:
                self.done = 0
            self._enter(Phase.FOCUS, self._focus, now)
        elif self._left is None:
            self._left = max(0.0, self._end - now)
        else:
            self._end, self._left = now + self._left, None

    def stop(self) -> None:
        self._enter(Phase.OFF, 0, 0)

    def update(self, now: float) -> bool:
        """Pasa a la etapa que sigue si terminó la actual. Devuelve True si cambió."""
        if self.phase is Phase.OFF or self.paused or now < self._end:
            return False
        if self.phase is Phase.FOCUS:
            self.done += 1
            self._enter(Phase.BREAK, self._break, now)
        elif self.phase is Phase.BREAK:
            self._enter(Phase.READY, READY_SECONDS, now)
        else:
            self.stop()
        return True

    def left(self, now: float) -> int:
        """Segundos que faltan de la etapa."""
        return ceil(self._left if self._left is not None else max(0.0, self._end - now))

    def progress(self, now: float) -> float:
        """Qué parte de la etapa ya pasó, de 0 a 1."""
        return 1 - self.left(now) / self._length if self._length else 0.0

    def _enter(self, phase: Phase, seconds: float, now: float) -> None:
        self.phase = phase
        self._length = seconds
        self._end = now + seconds
        self._left: float | None = None  # segundos que faltaban al pausar


def clock(seconds: int) -> str:
    return f"{seconds // 60}:{seconds % 60:02}"
