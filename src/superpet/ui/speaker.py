"""Decide qué dice la mascota: una frase preparada al instante y, si se puede, una del modelo."""

import time
from dataclasses import replace

from PySide6.QtCore import QObject, QTimer

from .. import pets, phrases
from ..mood import REACTIONS, Mood
from ..ollama_chat import ChatRequest, ChatStats, Piece
from ..sensors import Snapshot
from .chat_window import ChatThread, ChatWindow
from .pet_window import PetWindow
from .settings import Settings

TIMEOUT_MS = 15_000  # más tarde, el comentario ya no viene al caso
MAX_TOKENS = 60
ROOM = 400  # tokens libres que tiene que haber para no desplazar la conversación
PETTED_EVERY = 20  # segundos entre dos frases del modelo por caricias
SETTLE = 3  # segundos en que una lectura todavía puede mostrar la actividad propia


class Speaker(QObject):
    def __init__(self, window: PetWindow, chat: ChatWindow, settings: Settings):
        super().__init__(window)
        self._window = window
        self._chat = chat
        self._settings = settings
        self._snapshot: Snapshot | None = None
        self._last_mood = window.mood
        self._chat_is_the_topic = False
        self._thread: ChatThread | None = None
        self._text = ""
        self._quiet_until = 0.0
        self._petted_at = float("-inf")
        self._timeout = QTimer(self, singleShot=True, interval=TIMEOUT_MS, timeout=self.cancel)
        # Una frase cambiada por el usuario se respeta; las de fábrica se pueden reemplazar.
        factory = pets.load(pets.BUILTIN_DIR / "gato-puntos")
        self._factory = {mood: a.phrase for mood, a in factory.animations.items()}
        window.phrase_source = self.phrase
        window.petted.connect(self._on_petted)
        chat.started.connect(self._on_chat_started)

    @property
    def busy(self) -> bool:
        return self._thread is not None

    @property
    def _calm(self) -> bool:
        window = self._window
        announcing = window.shown_mood in (Mood.CONTENT_CRITICAL, Mood.OFFLINE)
        return window.mood in phrases.CALM and not announcing

    def observe(self, snapshot: Snapshot) -> Snapshot:
        """Recuerda la lectura y le quita la actividad que causa la propia mascota: si no,
        parecería que está pensando cada vez que habla."""
        if self.busy or time.monotonic() < self._quiet_until:
            snapshot = replace(snapshot, runner=replace(snapshot.runner, generating=False))
        self._snapshot = snapshot
        return snapshot

    def phrase(self, mood: Mood, reason: str, default: str) -> str | None:
        previous = self._last_mood
        if mood not in REACTIONS:
            self._last_mood = mood
        if not self._settings.config.capacidades.frases_contexto:
            return None
        if default != self._factory[mood]:
            return None
        question = self._chat.question if self._chat_is_the_topic else ""
        return phrases.prepared(mood, reason, previous, self._snapshot, question)

    # --- Momentos en que habla el modelo ---

    def _on_chat_started(self) -> None:
        self.cancel()  # la respuesta del usuario va primero
        self._chat_is_the_topic = True

    def chat_ending(self, stats: ChatStats | None) -> None:
        """Se llama antes de que la mascota reaccione al final de la respuesta."""
        # La última lectura es de cuando todavía estaba respondiendo.
        self._quiet_until = time.monotonic() + SETTLE
        if stats is None:  # detenida o fallida: no hay nada que dar por terminado
            self._chat_is_the_topic = False
            self._last_mood = Mood.NORMAL

    def chat_finished(self, stats: ChatStats | None) -> None:
        """Se llama cuando la mascota ya reaccionó al final de la respuesta."""
        self._chat_is_the_topic = False
        if stats is None:
            return
        total = self._chat.context_total
        if total and stats.context_tokens and total - stats.context_tokens < ROOM:
            return
        self._ask(phrases.CUT if stats.cut_off else phrases.FINISHED)

    def _on_petted(self) -> None:
        s, now = self._snapshot, time.monotonic()
        if s is None or s.runner.generating or now - self._petted_at < PETTED_EVERY:
            return
        # Solo con el modelo ya cargado: una caricia no justifica ocupar la VRAM.
        model = next((m for m in s.ollama.models if m.name == self._chat.last_model), None)
        if model is None:
            return
        used, total = s.runner.context_used, s.runner.context_total
        if used is not None and total and total - used < ROOM:
            return
        self._petted_at = now
        # Con otro tamaño de contexto, Ollama volvería a cargar el modelo.
        options = {"num_ctx": model.context_length} if model.context_length else {}
        self._ask(phrases.PETTED, options)

    def _ask(self, situation: str, options: dict | None = None) -> None:
        config, conversation = self._settings.config, self._chat.conversation()
        can = config.capacidades
        if (
            not (can.frases_contexto and can.globos and self._window.isVisible())
            or self.busy
            or self._chat.busy
            or not conversation
            or not self._calm
        ):
            return
        # Sigue la misma conversación, sin agregarle nada: Ollama reutiliza lo que ya leyó, y el
        # próximo mensaje del usuario no espera de más.
        ask = {"role": "user", "content": phrases.request(situation, config.chat.personalidad)}
        self._text = ""
        self._thread = ChatThread(
            ChatRequest(
                config.ollama.url,
                self._chat.last_model,
                [*conversation, ask],
                MAX_TOKENS,
                options=options,
                think=False,
            ),
            self,
        )
        self._thread.piece.connect(self._on_piece)
        self._thread.done.connect(self._on_done)
        self._thread.failed.connect(lambda _: self._on_done(None))  # queda la frase preparada
        self._thread.start()
        self._timeout.start()

    def cancel(self) -> None:
        if self._thread is not None:
            self._thread.request.cancel()

    def stop(self) -> None:
        self.cancel()
        if self._thread is not None:
            self._thread.wait()

    def _on_piece(self, piece: Piece) -> None:
        if not piece.thinking:
            self._text += piece.text

    def _on_done(self, stats: ChatStats | None) -> None:
        thread, self._thread = self._thread, None
        cancelled = thread.request.cancelled
        thread.wait()
        thread.deleteLater()
        self._timeout.stop()
        self._quiet_until = time.monotonic() + SETTLE
        text = phrases.clean(self._text)
        if cancelled or stats is None or stats.cut_off or text is None:
            return
        if self._settings.config.capacidades.frases_contexto and self._calm:
            self._window.say(text)
