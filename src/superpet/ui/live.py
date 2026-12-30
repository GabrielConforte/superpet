"""Modo normal: la mascota y los medidores siguen a los sensores."""

import threading
import time
import traceback

from PySide6.QtCore import QObject, QThread, Signal

from .. import phrases
from ..alerts import GrowthWatcher, LowDiskWatcher, SplitModelWatcher
from ..config import Config
from ..mood import REACTIONS, HogWatcher, Mood, MoodEngine, OfflineWatcher
from ..ollama_chat import ChatStats
from ..priority import Booster
from ..projects import Commit, CommitWatcher
from ..sensors import Monitor, Snapshot
from .chat_window import ChatWindow
from .meters_panel import MetersPanel
from .pet_window import PetWindow
from .pomodoro_control import PomodoroControl
from .settings import Settings
from .speaker import Speaker


class MonitorThread(QThread):
    """Lee los sensores aparte, porque cada lectura puede bloquear hasta un par de segundos."""

    read = Signal(object)  # Snapshot
    failed = Signal(str)
    committed = Signal(object)  # Commit
    boosted = Signal(bool)  # si se pudo darle prioridad al modelo

    def __init__(self, config: Config, parent: QObject | None = None):
        super().__init__(parent)
        self._config = config
        self._stop = threading.Event()
        self._boost = threading.Event()  # pedido, a la espera de que este hilo lo atienda

    def configure(self, config: Config) -> None:
        self._config = config

    def boost(self) -> None:
        self._boost.set()

    def run(self) -> None:
        booster = Booster()
        try:
            self._loop(booster)
        finally:
            booster.stop()

    def _loop(self, booster: Booster) -> None:
        commits = CommitWatcher()
        with Monitor(self._config) as monitor:
            while not self._stop.is_set():
                monitor.configure(self._config)
                start = time.monotonic()
                try:
                    self._prioritize(booster)
                    self.read.emit(monitor.read())
                    on = self._config.capacidades.reaccion_logros
                    commits.configure(self._config.proyectos.carpeta if on else "")
                    if commit := commits.check():
                        self.committed.emit(commit)
                except Exception as e:  # un error imprevisto no tiene que dejar la mascota muda
                    traceback.print_exc()
                    self.failed.emit(f"No se pudieron leer los sensores: {e}")
                elapsed = time.monotonic() - start
                self._stop.wait(max(0.1, self._config.general.intervalo_segundos - elapsed))

    def _prioritize(self, booster: Booster) -> None:
        now = time.monotonic()
        if self._boost.is_set():
            self._boost.clear()
            booster.start(now)
        if not self._config.capacidades.caricia_prioridad:
            booster.stop()
        elif (done := booster.update(now)) is not None:
            self.boosted.emit(done)

    def stop(self) -> None:
        self._stop.set()
        self.wait()


class Live(QObject):
    def __init__(self, window: PetWindow, settings: Settings):
        super().__init__(window)
        config = settings.config
        self._last: Snapshot | None = None
        self._window = window
        self._engine = MoodEngine(config.umbrales, config.capacidades)
        self._offline = OfflineWatcher()
        self._hogs = HogWatcher()
        self._split_models = SplitModelWatcher()
        self._low_disk = LowDiskWatcher()
        self._growth = GrowthWatcher()
        self._warnings: list[str] = []  # esperan su turno para decirse
        self._answers: list[str] = []  # lo mismo, a algo que acaba de hacer el usuario
        self._can = config.capacidades
        self._thresholds = config.umbrales
        self.panel = MetersPanel(config.umbrales)
        self._thread = MonitorThread(config, self)
        self._thread.read.connect(self.on_read)
        self._thread.failed.connect(self.panel.show_error)
        self._thread.committed.connect(self._on_commit)
        self._thread.boosted.connect(self._on_boosted)
        window.petted.connect(self._thread.boost)
        window.clicked.connect(self.toggle_panel)
        self.chat = ChatWindow(settings)
        self.speaker = Speaker(window, self.chat, settings)
        self.chat.started.connect(self._chat_started)
        self.chat.finished.connect(self._chat_finished)
        self.pomodoro = PomodoroControl(window, config.pomodoro)
        self.pomodoro.changed.connect(self._pomodoro_changed)
        window.add_action("Medidores", self.toggle_panel)
        window.add_action("Chatear", self.chat.open)
        window.add_action("¡Terminé un proyecto!", self._project_finished)

    def configure(self, config: Config) -> None:
        self._engine.configure(config.umbrales, config.capacidades)
        self.pomodoro.configure(config.pomodoro)
        self._can = config.capacidades
        self._thresholds = config.umbrales
        self.panel.set_thresholds(config.umbrales)
        self._thread.configure(config)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self.speaker.stop()
        self.chat.stop()
        self._thread.stop()

    def _on_commit(self, commit: Commit) -> None:
        self._window.celebrate(phrases.achievement(commit))

    def _on_boosted(self, done: bool) -> None:
        self._answers.append(phrases.boosted(self._last) if done else phrases.NOT_BOOSTED)

    def _pomodoro_changed(self) -> None:
        self._engine.pomodoro = self.pomodoro.mood
        self._refresh()

    def _project_finished(self) -> None:
        self._window.celebrate("Proyecto terminado")

    def _chat_started(self) -> None:
        self._engine.chat_started()
        self._refresh()

    def _chat_finished(self, stats: ChatStats | None) -> None:
        self.speaker.chat_ending(stats)
        self._engine.chat_finished(stats is not None and stats.cut_off, time.monotonic())
        self._refresh()
        self.speaker.chat_finished(stats)

    def _refresh(self) -> None:
        """Reacciona ya, sin esperar a la próxima lectura."""
        if self._last is not None:
            self.on_read(self._last)

    def on_read(self, snapshot: Snapshot) -> None:
        self._last = snapshot = self.speaker.observe(snapshot)
        self.chat.on_snapshot(snapshot)
        now = time.monotonic()
        diagnosis = self._engine.update(snapshot, now)
        if not snapshot.music.playing or snapshot.music.song:
            self._window.set_song(snapshot.music.song or "")
        self._window.set_mood(diagnosis.mood, diagnosis.reason)
        self.panel.show_reading(snapshot, diagnosis, self.pomodoro.meters())
        if self._offline.update(snapshot.network.online, now):
            self._window.announce_offline()
        self._warnings += self._check(snapshot, now)
        # De a uno, y sin pisar lo que esté diciendo ni un festejo o un anuncio.
        window = self._window
        # Durante el focus los avisos se guardan para el descanso, pero las respuestas no.
        focusing = self.pomodoro.mood is Mood.FOCUS
        queue = self._answers or (self._warnings if not focusing else [])
        if queue and not window.speaking and window.shown_mood not in REACTIONS:
            window.say(queue.pop(0))

    def _check(self, s: Snapshot, now: float) -> list[str]:
        """Los avisos nuevos que haya que dar."""
        warnings = []
        if hog := self._hogs.update(s.apps.apps, self._thresholds, now):
            warnings.append(phrases.hog(hog))
        if self._can.reaccion_modelo and (split := self._split_models.update(s, now)):
            warnings.append(phrases.split_model(*split))
        if drive := self._low_disk.update(s.disk.drives, self._thresholds.disco_libre, now):
            warnings.append(phrases.low_disk(drive))
        if self._can.reaccion_crecimiento and (growth := self._growth.update(s, now)):
            warnings.append(phrases.growth(growth))
        return warnings

    def toggle_panel(self) -> None:
        if self.panel.isVisible():
            self.panel.hide()
        else:
            self.panel.show_beside(self._window)
