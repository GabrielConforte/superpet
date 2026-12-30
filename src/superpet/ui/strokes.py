"""Detección de caricias: mover el mouse de un lado a otro sobre la mascota."""


class StrokeDetector:
    MIN_TRAVEL = 15  # píxeles en un sentido para que cuente como pasada
    TURNS = 3
    WINDOW = 1.5  # segundos en los que tienen que ocurrir las TURNS vueltas

    def __init__(self):
        self.reset()

    def reset(self) -> None:
        self._extreme: float | None = None  # punto más lejano alcanzado en el sentido actual
        self._direction = 0
        self._turns: list[float] = []

    def move(self, x: float, now: float) -> bool:
        """Registra la posición del mouse. Devuelve True cuando se completa una caricia."""
        if self._extreme is None:
            self._extreme = x
            return False
        delta = x - self._extreme
        if delta * self._direction > 0:
            self._extreme = x
        elif abs(delta) >= self.MIN_TRAVEL:
            if self._direction:
                self._turns.append(now)
            self._direction = 1 if delta > 0 else -1
            self._extreme = x
        self._turns = [t for t in self._turns if now - t <= self.WINDOW]
        if len(self._turns) < self.TURNS:
            return False
        self.reset()
        return True
