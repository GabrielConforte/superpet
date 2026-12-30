"""Ventana flotante y transparente donde vive la mascota."""

import time
from collections.abc import Callable

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QFontMetricsF, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from ..config import Apariencia, Capacidades
from ..mood import REACTIONS, Mood
from ..pets import Animation, Pet
from .animation import OUTLINE, PetRenderer, Player
from .led_sign import LedSign
from .strokes import StrokeDetector

MARGIN = 8
MIN_WIDTH = 240  # para que las frases entren aunque la mascota sea chica
SPEECH_MS = 4000
SPEECH_MS_PER_CHAR = 70  # las frases largas necesitan más tiempo de lectura
SPEECH_SIZES = (14, 13, 12, 11, 10)
PETTED_MS = 2500
CELEBRATION_MS = 7000
OFFLINE_MS = 8000
# Cuánto se espera otro clic. Tras el segundo, más: ya es casi seguro que viene el tercero.
CLICK_WAIT_MS = 300
THIRD_CLICK_WAIT_MS = 500
SIGN_GAP = 3


class PetWindow(QWidget):
    clicked = Signal()
    triple_clicked = Signal()
    moved = Signal()  # el usuario la dejó en otro lugar
    mood_changed = Signal(str)  # estado y motivo, para mostrar
    shown_changed = Signal(bool)
    petted = Signal()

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
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        self._look = Apariencia()
        self._can = Capacidades()
        self._mood = Mood.NORMAL
        self._reason = ""
        self._speech = ""
        # (estado, motivo, frase de la mascota) -> qué decir en su lugar, o None.
        self.phrase_source: Callable[[Mood, str, str], str | None] | None = None
        self._strokes = StrokeDetector()
        self._press: QPoint | None = None  # posición global del clic
        self._grab = QPoint()  # del clic a la esquina de la ventana
        self._dragging = False
        self._clicks = 0  # seguidos
        self._click_timer = QTimer(self, singleShot=True, timeout=self._end_clicks)
        self.second_click_hint = ""  # qué decir al segundo; vacío, nada

        self._speech_font = QFont()
        self._speech_font.setPixelSize(14)
        self._speech_h = QFontMetricsF(self._speech_font).height() * 2 + 14

        self._speech_timer = QTimer(self, singleShot=True, timeout=self._hush)
        self._reaction = Mood.CONTENT
        self._reaction_timer = QTimer(self, singleShot=True, timeout=self._start_animation)
        self._song = ""
        self._countdown = ("", "")  # texto y color
        self._sign = LedSign(self)
        self._sign.changed.connect(self.update)
        self._player = Player(self)
        self._player.frame_changed.connect(self.update)

        self.menu = QMenu(self)
        self._quit_action = self.menu.addAction("Salir", QApplication.quit)
        self.set_pet(pet)

    # --- Apariencia ---

    def set_pet(self, pet: Pet) -> None:
        self._pet = pet
        self._renderer = PetRenderer(pet, self._look.tamano)
        self._fit()
        self._start_animation()

    def configure(self, look: Apariencia, abilities: Capacidades) -> None:
        old_look, old_abilities = self._look, self._can
        self._look, self._can = look, abilities
        if look.tamano != old_look.tamano:
            self._renderer.set_font_size(look.tamano)
        if look.tamano != old_look.tamano or _uses_sign(abilities) != _uses_sign(old_abilities):
            self._fit()
        self._update_sign()
        if look.velocidad != old_look.velocidad:
            self._player.speed = look.velocidad
        if not abilities.globos:
            self._hush()
        if abilities.siempre_visible != old_abilities.siempre_visible:
            shown = self.isVisible()
            # Cambiar esto oculta la ventana: hay que volver a mostrarla.
            self.setWindowFlag(
                Qt.WindowType.WindowStaysOnTopHint, abilities.siempre_visible
            )
            if shown:
                self.show()
        self.update()

    def _fit(self) -> None:
        """Ajusta la ventana al tamaño de la mascota sin moverla de donde está apoyada."""
        size, old = self._renderer.size, self.geometry()
        self._sign.set_font_size(self._look.tamano)
        # El letrero va pegado al cuerpo: usa el lugar libre de abajo y, si falta, se agrega.
        # Se reserva aunque no suene nada, para que la mascota no salte al empezar la música.
        self._sign_drop = self._renderer.free_below(Mood.NORMAL_MUSIC)
        uses_sign = _uses_sign(self._can) or bool(self._countdown[0])
        needed = self._sign.height + SIGN_GAP if uses_sign else 0
        self._sign_room = max(0, needed - self._sign_drop)
        self.setFixedSize(
            max(MIN_WIDTH, round(size.width() + 2 * MARGIN)),
            round(size.height() + self._sign_room + self._speech_h + 2 * MARGIN),
        )
        if self.isVisible():
            bottom = old.y() + old.height() - self.height()
            self.move(old.center().x() - self.width() // 2, bottom)
            self._keep_on_screen()
            self.moved.emit()

    # --- Estado ---

    @property
    def mood(self) -> Mood:
        """Estado de fondo, sin contar las reacciones momentáneas."""
        return self._mood

    @property
    def shown_mood(self) -> Mood:
        return self._reaction if self._reaction_timer.isActive() else self._mood

    def set_mood(self, mood: Mood, reason: str = "") -> None:
        """`reason`: el dato que explica el estado; se suma a la frase de la mascota."""
        if (mood, reason) != (self._mood, self._reason):
            self.mood_changed.emit(f"{mood.label}. {reason}" if reason else mood.label)
        self._reason = reason
        if mood == self._mood:
            return
        self._mood = mood
        if not self._reaction_timer.isActive():
            self._start_animation()
            self.say_phrase()

    def set_song(self, song: str) -> None:
        """Lo que muestra el letrero mientras suena música; vacío, no hay letrero."""
        self._song = song
        self._update_sign()

    def set_countdown(self, text: str, color: str) -> None:
        """La cuenta regresiva del letrero, que va antes que la canción; vacío, no hay."""
        appears = bool(text) != bool(self._countdown[0])
        self._countdown = (text, color)
        if appears and not _uses_sign(self._can):
            self._fit()  # no tenía lugar reservado
        self._update_sign()

    def _update_sign(self) -> None:
        text = color = ""
        if self.shown_mood is Mood.OFFLINE:
            text = "SIN INTERNET"
        elif self.shown_mood is Mood.CONTENT_CRITICAL:
            pass  # sus papelitos usan ese lugar
        elif self._countdown[0]:
            text, color = self._countdown
        elif self._mood is Mood.NORMAL_MUSIC and self._can.letrero_musica:
            text = self._song
        self._sign.show_text(text, color)

    def pet_it(self) -> None:
        if self.shown_mood in (Mood.CONTENT_CRITICAL, Mood.OFFLINE):
            return  # no le corta el festejo ni el anuncio
        self._react(Mood.CONTENT, PETTED_MS)
        self.petted.emit()

    def celebrate(self, achievement: str) -> None:
        """`achievement`: qué se festeja, para contarlo en el globo."""
        self._react(Mood.CONTENT_CRITICAL, CELEBRATION_MS, achievement)

    def announce_offline(self) -> None:
        self._react(Mood.OFFLINE, OFFLINE_MS, "Sin internet")

    def _react(self, mood: Mood, ms: int, reason: str = "") -> None:
        self._reaction = mood
        self._reaction_timer.start(ms)
        self._start_animation()
        self.say_phrase(reason)

    @property
    def speaking(self) -> bool:
        return bool(self._speech)

    def say(self, text: str, ms: int = 0) -> None:
        """`ms`: cuánto dura como mínimo; si no se indica, lo que lleva leerla."""
        if not self._can.globos:
            return
        self._speech = text
        self._speech_timer.start(max(ms, SPEECH_MS, len(text) * SPEECH_MS_PER_CHAR))
        self.update()

    def say_phrase(self, reason: str = "") -> None:
        if self.shown_mood not in REACTIONS:
            reason = self._reason
        phrase = self._animation.phrase
        text = self.phrase_source and self.phrase_source(self.shown_mood, reason, phrase)
        self.say(text or "\n".join(filter(None, (phrase, reason))))

    def add_action(self, text: str, callback) -> QAction:
        action = QAction(text, self.menu)
        action.triggered.connect(lambda: callback())
        self.menu.insertAction(self._quit_action, action)
        return action

    def add_action_first(self, action: QAction) -> None:
        self.menu.insertAction(self.menu.actions()[0], action)

    def add_menu(self, menu: QMenu) -> None:
        self.menu.insertMenu(self._quit_action, menu)

    @property
    def _animation(self) -> Animation:
        return self._pet.animations[self.shown_mood]

    def _start_animation(self) -> None:
        self._player.play(self._renderer.clip(self.shown_mood), self._look.velocidad)
        self._update_sign()
        self.update()

    def _hush(self) -> None:
        self._speech = ""
        self.update()

    # --- Dibujo ---

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        # Casi invisible, pero no transparente del todo: Windows deja pasar los clics donde el
        # alfa es 0, y la mascota solo se podría agarrar justo sobre las letras.
        painter.fillRect(self._body_rect(), QColor(0, 0, 0, 1))
        # La opacidad se aplica acá y no a la ventana, para no perder ese fondo.
        painter.setOpacity(self._look.opacidad)
        if self._speech:
            self._paint_speech(painter)
        if self._player.frame is not None:
            self._renderer.paint(painter, self._pet_area(), self.shown_mood, self._player.frame)
        self._sign.set_running(bool(self._sign.text))
        if self._sign.text:
            top = self.height() - MARGIN - self._sign_room - self._sign_drop + SIGN_GAP
            area = QRectF(MARGIN, top, self.width() - 2 * MARGIN, self._sign.height)
            self._sign.paint(painter, area)

    def _body_rect(self) -> QRectF:
        top = MARGIN + self._speech_h
        return QRectF(0, top, self.width(), self.height() - top)

    def _pet_area(self) -> QRectF:
        return self._body_rect().adjusted(MARGIN, 0, -MARGIN, -MARGIN - self._sign_room)

    def _paint_speech(self, painter: QPainter) -> None:
        flags = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap
        area = QRectF(MARGIN, MARGIN, self.width() - 2 * MARGIN, self._speech_h)
        room = area.adjusted(10, 5, -10, -5)
        font = QFont(self._speech_font)
        for size in SPEECH_SIZES:  # la letra más grande con la que entre
            font.setPixelSize(size)
            painter.setFont(font)
            text = painter.boundingRect(room, flags, self._speech)
            if text.height() <= room.height() and text.width() <= room.width():
                break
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
            head = self._renderer.head(self._pet_area(), self.shown_mood)
            if not self._can.caricias or not head.contains(event.position()):
                self._strokes.reset()
            elif self._strokes.move(position.x(), time.monotonic()):
                self.pet_it()
            return
        distance = (position - self._press).manhattanLength()
        if not self._dragging and distance >= QApplication.startDragDistance():
            self._dragging = True
            self._forget_clicks()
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
            self.moved.emit()
        else:
            self._count_click()

    def _count_click(self) -> None:
        self._clicks += 1
        if self._clicks >= 3:
            self._forget_clicks()
            self.triple_clicked.emit()
        elif self._clicks == 2:
            self._click_timer.start(THIRD_CLICK_WAIT_MS)
            if self.second_click_hint:
                self.say(self.second_click_hint)
        else:
            self._click_timer.start(CLICK_WAIT_MS)

    def _end_clicks(self) -> None:
        self._clicks = 0
        self.clicked.emit()

    def _forget_clicks(self) -> None:
        self._clicks = 0
        self._click_timer.stop()

    def leaveEvent(self, event) -> None:
        self._strokes.reset()

    def contextMenuEvent(self, event) -> None:
        self.menu.popup(event.globalPos())

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.shown_changed.emit(True)

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._sign.set_running(False)  # se reanuda al volver a dibujarse
        self.shown_changed.emit(False)

    def closeEvent(self, event) -> None:
        super().closeEvent(event)
        QApplication.quit()

    def move_to(self, position: QPoint) -> None:
        """Vuelve a una posición guardada, si esa pantalla sigue conectada."""
        center = QRect(position, self.size()).center()
        screen = QGuiApplication.screenAt(center)
        if screen is None:
            self.move_to_corner()
        else:
            self.move(self._inside(screen.availableGeometry(), position))

    def move_to_corner(self) -> None:
        area = self.screen().availableGeometry()
        self.move(area.right() - self.width() - 24, area.bottom() - self.height())

    def _keep_on_screen(self) -> None:
        self.move(self._inside(self.screen().availableGeometry(), self.pos()))

    def _inside(self, area: QRect, position: QPoint) -> QPoint:
        x = max(area.left(), min(position.x(), area.right() - self.width() + 1))
        y = max(area.top(), min(position.y(), area.bottom() - self.height() + 1))
        return QPoint(x, y)


def _uses_sign(abilities: Capacidades) -> bool:
    return abilities.letrero_musica or abilities.vigilar_internet
