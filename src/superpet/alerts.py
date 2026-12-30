"""Avisos sueltos: frases sobre algo que conviene saber, sin cambiar el estado de la mascota.

Cada uno recuerda qué avisó para no repetirse. `now` son segundos de un reloj monótono.
"""

from collections import deque
from dataclasses import dataclass

from .sensors import DriveSpace, OllamaModel, Snapshot

GIB = 1024**3
DAY = 24 * 60 * 60


class SplitModelWatcher:
    """Modelos que no entraron enteros en la GPU. Avisa una vez por día de cada uno."""

    MIN_PCT = 5

    def __init__(self):
        self._warned: dict[str, float] = {}

    def update(self, s: Snapshot, now: float) -> tuple[OllamaModel, float] | None:
        """El modelo y qué porcentaje quedó en la RAM."""
        for model in s.ollama.models:
            if not model.size or model.size_vram is None:
                continue
            if not model.size_vram and s.gpu.vram_total is None:
                continue  # sin una GPU a la vista, es lo esperable
            pct = 100 * (model.size - model.size_vram) / model.size
            if pct >= self.MIN_PCT and now - self._warned.get(model.name, -DAY) >= DAY:
                self._warned[model.name] = now
                return model, pct
        return None


class LowDiskWatcher:
    """Discos casi llenos. Avisa una vez por día, o antes si se liberó y se volvió a llenar."""

    MARGIN = 2  # GB

    def __init__(self):
        self._warned: dict[str, float] = {}

    def update(
        self, drives: tuple[DriveSpace, ...], limit_gb: float, now: float
    ) -> DriveSpace | None:
        for drive in drives:
            free = drive.free / GIB
            if free >= limit_gb + self.MARGIN:
                self._warned.pop(drive.name, None)
            elif free < limit_gb and now - self._warned.get(drive.name, -DAY) >= DAY:
                self._warned[drive.name] = now
                return drive
        return None


@dataclass(frozen=True)
class Growth:
    name: str
    before: float  # GiB
    after: float
    minutes: int


class GrowthWatcher:
    """Programas cuya memoria crece de a poco y sin parar, como en una fuga de memoria.

    Abrir algo pesado también la hace crecer, pero de golpe: por eso se pide que suba en las dos
    mitades del período y que nunca baje.
    """

    EVERY = 5 * 60
    SAMPLES = 13  # con EVERY, una hora
    MIN_SAMPLES = 7  # media hora
    MIN_GROWTH = 1.5  # GiB
    MIN_RATIO = 2  # veces lo que ocupaba

    def __init__(self):
        self._history: dict[str, deque[float]] = {}
        self._sampled_at: float | None = None

    def update(self, s: Snapshot, now: float) -> Growth | None:
        if not s.apps.apps:
            self._history.clear()
            return None
        if self._sampled_at is not None:
            elapsed = now - self._sampled_at
            if elapsed < self.EVERY:
                return None
            if elapsed > 3 * self.EVERY:  # la PC estuvo suspendida: no se sabe qué pasó
                self._history.clear()
        self._sampled_at = now
        found = []
        old, self._history = self._history, {}
        for app in s.apps.apps:
            samples = old.get(app.name) or deque(maxlen=self.SAMPLES)
            samples.append(app.ram_pct * s.system.ram_total / 100 / GIB)
            self._history[app.name] = samples
            if self._keeps_growing(samples):
                minutes = round((len(samples) - 1) * self.EVERY / 60)
                found.append(Growth(app.name, samples[0], samples[-1], minutes))
        if not found:
            return None
        worst = max(found, key=lambda growth: growth.after - growth.before)
        del self._history[worst.name]  # para volver a avisar tiene que seguir creciendo
        return worst

    def _keeps_growing(self, samples: deque[float]) -> bool:
        first, middle, last = samples[0], samples[len(samples) // 2], samples[-1]
        growth = last - first
        return (
            len(samples) >= self.MIN_SAMPLES
            and growth >= self.MIN_GROWTH
            and last >= self.MIN_RATIO * first
            and min(middle - first, last - middle) >= growth / 4
            and all(b >= a * 0.97 for a, b in zip(samples, list(samples)[1:], strict=False))
        )
