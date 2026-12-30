"""Letrero LED con texto que se desliza."""

from math import ceil

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPen, QPixmap

ROWS = 13  # luces de alto
STEP_MS = 55
START_STEPS = 25  # pausa al principio, para llegar a leer
GAP = 14  # luces apagadas entre una vuelta y la siguiente
_FONT_PIXELS = 11
_ON = QColor("#fcee0a")
_OFF = QColor("#262a3d")
_BACK = QColor("#0b0e1a")
_FRAME = QColor("#ff2bd6")


class LedSign(QObject):
    changed = Signal()  # hay que volver a dibujarlo

    def __init__(self, parent: QObject):
        super().__init__(parent)
        self.text = ""
        self._color = _ON
        self.pitch = 3.0  # de luz a luz, en píxeles
        self._lights: QImage | None = None
        self._strip: QPixmap | None = None
        self._scale = 0.0
        self._step = 0
        self._room = 1  # luces de ancho que entran
        self._timer = QTimer(self, interval=STEP_MS, timeout=self._advance)

    @property
    def height(self) -> float:
        return (ROWS + 2) * self.pitch

    def show_text(self, text: str, color: str = "") -> None:
        color = QColor(color) if color else _ON
        if text == self.text and color == self._color:
            return
        self.text, self._color = text, color
        self._lights = _lights(text) if text else None
        self._strip = None
        self._step = 0
        self.changed.emit()

    def set_font_size(self, pixels: int) -> None:
        self.pitch = max(2.0, pixels * 0.15)
        self._strip = None

    def set_running(self, on: bool) -> None:
        if on != self._timer.isActive():
            self._timer.start() if on else self._timer.stop()

    @property
    def offset(self) -> int:
        """Cuántas luces está corrido el texto."""
        if self._lights is None or self._lights.width() <= self._room:
            return 0  # entra completo: queda quieto
        lap = self._lights.width() + GAP
        return max(0, self._step - START_STEPS) % lap

    def _advance(self) -> None:
        before = self.offset
        self._step += 1
        if self.offset != before:
            self.changed.emit()

    def paint(self, painter: QPainter, area: QRectF) -> None:
        if self._lights is None:
            return
        pitch, scale = self.pitch, painter.device().devicePixelRatioF()
        if self._strip is None or scale != self._scale:
            self._scale = scale
            self._strip = self._draw_strip(scale)
        self._room = int((area.width() - 2 * pitch) / pitch)
        width = self._lights.width()
        painter.save()
        painter.setPen(QPen(_FRAME, 1.5))
        painter.setBrush(_BACK)
        painter.drawRoundedRect(area.adjusted(1, 1, -1, -1), 5, 5)
        left = area.center().x() - self._room * pitch / 2
        inside = QRectF(left, area.top() + pitch, self._room * pitch, ROWS * pitch)
        painter.setClipRect(inside)
        painter.setPen(QPen(_OFF, pitch * 0.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPoints(
            [
                QPointF(left + (x + 0.5) * pitch, inside.top() + (y + 0.5) * pitch)
                for x in range(self._room)
                for y in range(ROWS)
            ]
        )
        start = (self._room - width) // 2 if width <= self._room else -self.offset
        for x in (start, start + width + GAP):
            if x < self._room and (x == start or width > self._room):
                painter.drawPixmap(QPointF(left + x * pitch, inside.top()), self._strip)
        painter.restore()

    def _draw_strip(self, scale: float) -> QPixmap:
        """Todas las luces encendidas del texto, para no dibujarlas de a una en cada paso."""
        lights, pitch = self._lights, self.pitch
        strip = QPixmap(ceil(lights.width() * pitch * scale), ceil(ROWS * pitch * scale))
        strip.setDevicePixelRatio(scale)
        strip.fill(Qt.GlobalColor.transparent)
        points = [
            QPointF((x + 0.5) * pitch, (y + 0.5) * pitch)
            for x in range(lights.width())
            for y in range(ROWS)
            if lights.pixelColor(x, y).alpha() > 127
        ]
        painter = QPainter(strip)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for size, opacity in ((1.7, 0.25), (0.9, 1.0)):  # resplandor y luz
            painter.setOpacity(opacity)
            line, cap = Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap
            painter.setPen(QPen(self._color, pitch * size, line, cap))
            painter.drawPoints(points)
        painter.end()
        return strip


def _lights(text: str) -> QImage:
    """El texto en una imagen donde cada píxel es una luz.

    Se usa la letra del sistema, y no un alfabeto propio, para que sirva en cualquier idioma.
    """
    font = QFont()
    font.setFamilies(["Verdana", "DejaVu Sans"])  # se leen bien así de chicas
    font.setPixelSize(_FONT_PIXELS)
    font.setStyleStrategy(QFont.StyleStrategy.NoAntialias)
    metrics = QFontMetrics(font)
    image = QImage(max(1, metrics.horizontalAdvance(text)), ROWS, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setFont(font)
    painter.setPen(QColor("white"))
    painter.drawText(0, (ROWS + metrics.capHeight()) // 2, text)
    painter.end()
    return image
