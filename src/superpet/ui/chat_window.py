"""Chat con un modelo de Ollama. La conversación vive solo en memoria."""

from PySide6.QtCore import QObject, QSignalBlocker, Qt, QThread, Signal
from PySide6.QtGui import QColor, QFont, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..ollama_chat import ChatError, ChatRequest, ChatStats, Piece, list_models
from ..sensors import Snapshot
from .settings import Settings


class ModelsThread(QThread):
    loaded = Signal(list)
    failed = Signal(str)

    def __init__(self, url: str, parent: QObject):
        super().__init__(parent)
        self._url = url

    def run(self) -> None:
        try:
            self.loaded.emit(list_models(self._url))
        except ChatError as e:
            self.failed.emit(str(e))


class ChatThread(QThread):
    piece = Signal(object)  # Piece
    done = Signal(object)  # ChatStats, o None si se canceló
    failed = Signal(str)

    def __init__(self, request: ChatRequest, parent: QObject):
        super().__init__(parent)
        self.request = request

    def run(self) -> None:
        stats = None
        try:
            for item in self.request.stream():
                if isinstance(item, ChatStats):
                    stats = item
                else:
                    self.piece.emit(item)
        except ChatError as e:
            self.failed.emit(str(e))
            return
        self.done.emit(stats)


class ChatInput(QPlainTextEdit):
    submitted = Signal()

    def keyPressEvent(self, event) -> None:
        enter = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        if enter and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.submitted.emit()
        else:
            super().keyPressEvent(event)


class ChatWindow(QWidget):
    started = Signal()  # empezó un pedido
    finished = Signal(object)  # ChatStats, o None si se canceló o falló

    def __init__(self, settings: Settings):
        super().__init__()
        self._settings = settings
        self._messages: list[dict] = []
        self._answer = ""
        self._thread: ChatThread | None = None
        self._models_thread: ModelsThread | None = None
        self.context_total: int | None = None
        self.last_model = ""  # el que respondió la conversación actual
        self.setWindowTitle("SuperPet: chat")
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)

        self.models = QComboBox()
        self.models.setPlaceholderText("Elegí un modelo")
        self.models.activated.connect(self._choose_model)
        self.new_button = QPushButton("Conversación nueva", clicked=self.clear)
        # Texto plano a propósito: lo que escribe el modelo no se interpreta como HTML ni
        # puede cargar archivos o direcciones.
        self.transcript = QTextEdit(readOnly=True, acceptRichText=False)
        self.input = ChatInput(placeholderText="Enter envía; Mayús+Enter baja de línea.")
        self.input.setTabChangesFocus(True)
        self.input.setFixedHeight(80)
        self.input.submitted.connect(self.send)
        self.send_button = QPushButton("Enviar", clicked=self._send_or_stop)
        self.status = QLabel(wordWrap=True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)

        top = QHBoxLayout()
        top.addWidget(self.models, 1)
        top.addWidget(self.new_button)
        bottom = QHBoxLayout()
        bottom.addWidget(self.input, 1)
        bottom.addWidget(self.send_button, 0, Qt.AlignmentFlag.AlignBottom)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.transcript, 1)
        layout.addWidget(self.status)
        layout.addLayout(bottom)
        self.resize(480, 600)

    @property
    def busy(self) -> bool:
        return self._thread is not None

    @property
    def question(self) -> str:
        """El último mensaje del usuario."""
        return next((m["content"] for m in reversed(self._messages) if m["role"] == "user"), "")

    def conversation(self) -> list[dict]:
        """Los mensajes como los recibe el modelo; vacía si todavía no hay ninguno."""
        system = self._settings.config.chat.instrucciones.strip()
        if not system or not self._messages:
            return list(self._messages)
        return [{"role": "system", "content": system}, *self._messages]

    def open(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()
        self.refresh_models()

    # --- Modelos ---

    def refresh_models(self) -> None:
        if self._models_thread is not None:
            return
        self._models_thread = ModelsThread(self._settings.config.ollama.url, self)
        self._models_thread.loaded.connect(self._show_models)
        self._models_thread.failed.connect(self.status.setText)
        self._models_thread.finished.connect(self._models_done)
        self._models_thread.start()

    def _models_done(self) -> None:
        self._models_thread.deleteLater()
        self._models_thread = None

    def _show_models(self, names: list[str]) -> None:
        wanted = self.models.currentText() or self._settings.config.chat.modelo
        with QSignalBlocker(self.models):
            self.models.clear()
            self.models.addItems(names)
            index = self.models.findText(wanted)
            # Sin elección previa se toma el primero: Ollama los da del más nuevo al más viejo.
            self.models.setCurrentIndex(index if index >= 0 else 0)
        if not names:
            self.status.setText("Ollama no tiene ningún modelo descargado en esta PC.")
        elif not self.busy and not self._messages:
            self.status.setText("La conversación no se guarda: se borra al cerrar SuperPet.")

    def _choose_model(self) -> None:
        self._settings.update("chat", modelo=self.models.currentText())

    # --- Conversación ---

    def _send_or_stop(self) -> None:
        if self.busy:
            self._thread.request.cancel()
        else:
            self.send()

    def send(self) -> None:
        text, model = self.input.toPlainText().strip(), self.models.currentText()
        if self.busy or not text:
            return
        if not model:
            self.status.setText("Falta elegir un modelo. ¿Ollama está abierto?")
            self.refresh_models()
            return
        self._messages.append({"role": "user", "content": text})
        self._answer = ""
        self.input.clear()
        self._write_speaker("Vos")
        self._write(text)
        self._write_speaker(model)

        self.last_model = model
        config = self._settings.config
        request = ChatRequest(
            config.ollama.url, model, self.conversation(), config.chat.limite_respuesta
        )
        self._thread = ChatThread(request, self)
        self._thread.piece.connect(self._on_piece)
        self._thread.done.connect(self._on_done)
        self._thread.failed.connect(self._on_failed)
        self._show_busy("Esperando al modelo...")
        self._thread.start()
        self.started.emit()

    def clear(self) -> None:
        if self.busy:
            return
        self._messages.clear()
        self.transcript.clear()
        self.status.setText("Conversación nueva.")

    def stop(self) -> None:
        """Termina lo que esté en curso, para poder cerrar el programa."""
        if self._thread is not None:
            self._thread.request.cancel()
            self._thread.wait()
        if self._models_thread is not None:
            self._models_thread.wait()

    def on_snapshot(self, snapshot: Snapshot) -> None:
        """Toma el tamaño del contexto del modelo elegido, que el chat no informa."""
        self.context_total = next(
            (
                model.context_length
                for model in snapshot.ollama.models
                if model.name == self.models.currentText()
            ),
            self.context_total,
        )

    def _on_piece(self, piece: Piece) -> None:
        if piece.thinking:
            self.status.setText("Razonando...")
            return
        self.status.setText("Respondiendo...")
        self._answer += piece.text
        self._write(piece.text)

    def _on_done(self, stats: ChatStats | None) -> None:
        if self._answer:
            self._messages.append({"role": "assistant", "content": self._answer})
        else:
            self._messages.pop()  # sin respuesta, el mensaje no queda en la conversación
        if stats is None:
            self._write(" [detenida]", muted=True)
            self._end("Respuesta detenida.", None)
            return
        if stats.cut_off:
            self._write(" [cortada por el límite]", muted=True)
        self._end(self._describe(stats), stats)

    def _on_failed(self, message: str) -> None:
        # El mensaje vuelve a la caja para poder reintentarlo.
        text = self._messages.pop()["content"]
        if not self.input.toPlainText():
            self.input.setPlainText(text)
        self._write(" [falló]", muted=True)
        self._end(message, None)

    def _end(self, status: str, stats: ChatStats | None) -> None:
        thread, self._thread = self._thread, None
        thread.wait()
        thread.deleteLater()
        self._show_busy(None)
        self.status.setText(status)
        self.finished.emit(stats)

    def _describe(self, stats: ChatStats) -> str:
        parts = []
        if stats.cut_off:
            parts.append("Se cortó por el límite de tokens: escribí «seguí» para continuar.")
        if stats.context_tokens is not None:
            total = f" de {self.context_total}" if self.context_total else ""
            parts.append(f"Contexto: {stats.context_tokens}{total} tokens.")
        if stats.answer_tokens is not None:
            parts.append(f"Respuesta: {stats.answer_tokens} tokens.")
        if stats.tokens_per_second:
            parts.append(f"{stats.tokens_per_second:.0f} por segundo.")
        return " ".join(parts)

    def _show_busy(self, status: str | None) -> None:
        self.send_button.setText("Enviar" if status is None else "Detener")
        self.new_button.setEnabled(status is None)
        self.models.setEnabled(status is None)
        if status is not None:
            self.status.setText(status)

    # --- Texto ---

    def _write_speaker(self, name: str) -> None:
        gap = "" if self.transcript.document().isEmpty() else "\n\n"
        self._write(f"{gap}{name}\n", bold=True)

    def _write(self, text: str, bold: bool = False, muted: bool = False) -> None:
        style = QTextCharFormat()
        style.setFontWeight(QFont.Weight.Bold if bold else QFont.Weight.Normal)
        if muted:
            style.setForeground(QColor("#888888"))
        bar = self.transcript.verticalScrollBar()
        at_end = bar.value() >= bar.maximum() - 4
        cursor = QTextCursor(self.transcript.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(text, style)
        if at_end:  # si el usuario subió a releer, no se lo mueve
            bar.setValue(bar.maximum())
