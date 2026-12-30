"""Ventana flotante y transparente donde vive la mascota."""

import time

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from ..mood import Mood
from ..pets import Animation, Pet
from .strokes import StrokeDetector

FONT_SIZE = 20  # píxeles
MARGIN = 8
OUTLINE = QColor(20, 20, 28)
SPEECH_MS = 4000
PETTED_MS = 2500


class PetWindow(QWidget):
    clicked = Signal()

    def __init__(self, pet: Pet):
        super().__init__()
        self.setWindowTitle("SuperPet")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool  # sin botón en la barra de tareas
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        # Las ventanas Tool no terminan el programa al cerrarse, salvo que se pida.
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        self._pet = pet
        self._mood = Mood.NORMAL
        self._reason = ""
        self._frame = 0
        self._speech = ""
        self._strokes = StrokeDetector()
        self._press: QPoint | None = None  # posición global del clic
        self._grab = QPoint()  # del clic a la esquina de la ventana
        self._dragging = False

        self._font = QFont()
        self._font.setFamilies(["Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Courier New"])
        self._font.setStyleHint(QFont.StyleHint.Monospace)
        self._font.setPixelSize(FONT_SIZE)
        self._font.setBold(True)
        self._speech_font = QFont()
        self._speech_font.setPixelSize(14)
        metrics = QFontMetricsF(self._font)
        self._cell_w = metrics.horizontalAdvance("M")
        self._cell_h = metrics.height()
        self._ascent = metrics.ascent()
        self._speech_h = QFontMetricsF(self._speech_font).height() * 2 + 14
        self.setFixedSize(
            round(pet.columns * self._cell_w + 2 * MARGIN),
            round(pet.rows * self._cell_h + self._speech_h + 2 * MARGIN),
        )

        self._frame_timer = QTimer(self, timeout=self._next_frame)
        self._speech_timer = QTimer(self, singleShot=True, timeout=self._hush)
        self._petted_timer = QTimer(self, singleShot=True, timeout=self._start_animation)

        self.menu = QMenu(self)
        self._quit_action = self.menu.addAction("Salir", QApplication.quit)
        self._start_animation()

    # --- Estado ---

    @property
    def mood(self) -> Mood:
        """Estado de fondo, sin contar la reacción momentánea a una caricia."""
        return self._mood

    @property
    def shown_mood(self) -> Mood:
        return Mood.CONTENT if self._petted_timer.isActive() else self._mood

    def set_mood(self, mood: Mood, reason: str = "") -> None:
        """`reason`: el dato que explica el estado; se suma a la frase de la mascota."""
        self._reason = reason
        if mood == self._mood:
            return
        self._mood = mood
        if not self._petted_timer.isActive():
            self._start_animation()
            self.say_phrase()

    def pet_it(self) -> None:
        self._petted_timer.start(PETTED_MS)
        self._start_animation()
        self.say(self._animation.phrase)

    def say(self, text: str) -> None:
        self._speech = text
        self._speech_timer.start(SPEECH_MS)
        self.update()

    def say_phrase(self) -> None:
        reason = "" if self.shown_mood is Mood.CONTENT else self._reason
        self.say("\n".join(filter(None, (self._animation.phrase, reason))))

    def add_action(self, text: str, callback) -> None:
        action = QAction(text, self.menu)
        action.triggered.connect(lambda: callback())
        self.menu.insertAction(self._quit_action, action)

    def add_menu(self, menu: QMenu) -> None:
        self.menu.insertMenu(self._quit_action, menu)

    @property
    def _animation(self) -> Animation:
        return self._pet.animations[self.shown_mood]

    def _start_animation(self) -> None:
        self._frame = 0
        self._frame_timer.start(self._animation.ms)
        self.update()

    def _next_frame(self) -> None:
        self._frame = (self._frame + 1) % len(self._animation.frames)
        self.update()

    def _hush(self) -> None:
        self._speech = ""
        self.update()

    # --- Dibujo ---

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Casi invisible, pero no transparente del todo: Windows deja pasar los clics donde el
        # alfa es 0, y la mascota solo se podría agarrar justo sobre las letras.
        painter.fillRect(self._body_rect(), QColor(0, 0, 0, 1))
        if self._speech:
            self._paint_speech(painter)
        self._paint_frame(painter)

    def _body_rect(self) -> QRectF:
        top = MARGIN + self._speech_h
        return QRectF(0, top, self.width(), self.height() - top)

    def _paint_frame(self, painter: QPainter) -> None:
        animation = self._animation
        frame = animation.frames[self._frame]
        top = self._body_rect().top() + (self._pet.rows - len(frame)) * self._cell_h
        paths: dict[str, QPainterPath] = {}
        for row, line in enumerate(frame):
            for column, char in enumerate(line):
                if char == " ":
                    continue
                # Letra por letra: así la grilla no depende de la fuente instalada.
                origin = QPointF(
                    MARGIN + column * self._cell_w, top + row * self._cell_h + self._ascent
                )
                color = animation.accents.get(char, animation.color)
                paths.setdefault(color, QPainterPath()).addText(origin, self._font, char)
        # Contorno oscuro debajo de todo, para que se lea sobre cualquier fondo.
        pen = QPen(OUTLINE, 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        for path in paths.values():
            painter.strokePath(path, pen)
        for color, path in paths.items():
            painter.fillPath(path, QColor(color))

    def _paint_speech(self, painter: QPainter) -> None:
        painter.setFont(self._speech_font)
        flags = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap
        area = QRectF(MARGIN, MARGIN, self.width() - 2 * MARGIN, self._speech_h)
        text = painter.boundingRect(area.adjusted(10, 5, -10, -5), flags, self._speech)
        bubble = text.adjusted(-10, -5, 10, 5)
        painter.setPen(QPen(OUTLINE, 1.5))
        painter.setBrush(QColor("white"))
        painter.drawRoundedRect(bubble, 9, 9)
        painter.drawText(text, flags, self._speech)

    # --- Interacción ---

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = event.globalPosition().toPoint()
            self._grab = self._press - self.pos()
            self._dragging = False
            self._strokes.reset()

    def mouseMoveEvent(self, event) -> None:
        position = event.globalPosition().toPoint()
        if self._press is None:
            if self._strokes.move(position.x(), time.monotonic()):
                self.pet_it()
            return
        distance = (position - self._press).manhattanLength()
        if not self._dragging and distance >= QApplication.startDragDistance():
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        if self._dragging:
            self.move(position - self._grab)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self._press is None:
            return
        self._press = None
        if self._dragging:
            self._dragging = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self._keep_on_screen()
        else:
            self.clicked.emit()

    def leaveEvent(self, event) -> None:
        self._strokes.reset()

    def contextMenuEvent(self, event) -> None:
        self.menu.popup(event.globalPos())

    def move_to_corner(self) -> None:
        area = self.screen().availableGeometry()
        self.move(area.right() - self.width() - 24, area.bottom() - self.height())

    def _keep_on_screen(self) -> None:
        area = self.screen().availableGeometry()
        x = max(area.left(), min(self.x(), area.right() - self.width() + 1))
        y = max(area.top(), min(self.y(), area.bottom() - self.height() + 1))
        self.move(x, y)
