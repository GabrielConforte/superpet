"""Reproducción y dibujo de animaciones, para la mascota y para la vista previa."""

import random
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from math import ceil
from pathlib import Path

from PySide6.QtCore import QBuffer, QObject, QPointF, QRectF, QSizeF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QImageReader,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

from ..mood import Mood
from ..pets import Animation, Frame, Pet, PetError

OUTLINE = QColor(20, 20, 28)
# Columna y fila de cada punto, según el orden de sus bits en Unicode.
_BRAILLE = ((0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2), (0, 3), (1, 3))
GLITCH_MS = 90
_BLANK = " \u2800"  # espacio común y Braille
RANDOM_CHANCE = 0.4  # de que, al completar una vuelta, salga un cuadro al azar
GHOSTS = ("#00f0ff", "#ff2bd6")
MAX_IMAGE_FRAMES = 300
MAX_IMAGE_SIDE = 640  # píxeles; más grande solo gasta memoria


@dataclass(frozen=True)
class Step:
    frame: Frame | QPixmap
    ms: int
    random: bool = False  # sale solo cada tanto


Clip = tuple[Step, ...]


def load_images(files: Sequence[Path], ms: int) -> Clip:
    """Una secuencia de imágenes, animadas o no. `ms` vale para las que no traen duración."""
    steps: list[Step] = []
    for file in files:
        try:
            data = file.read_bytes()
        except OSError as e:
            raise PetError(f"No se pudo leer {file.name}: {e.strerror or e}") from e
        # Desde memoria: en Windows, tener el archivo abierto impediría reemplazarlo.
        buffer = QBuffer()
        buffer.setData(data)
        buffer.open(QBuffer.OpenModeFlag.ReadOnly)
        reader = QImageReader(buffer)
        reader.setDecideFormatFromContent(True)
        animated = reader.supportsAnimation() and reader.imageCount() != 1
        first = len(steps)
        while len(steps) < MAX_IMAGE_FRAMES:
            image = reader.read()
            if image.isNull():
                break
            if max(image.width(), image.height()) > MAX_IMAGE_SIDE:
                image = image.scaled(
                    MAX_IMAGE_SIDE,
                    MAX_IMAGE_SIDE,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            # Muchos GIF declaran 0 ms; como los navegadores, se usa 100.
            delay = (reader.nextImageDelay() or 100) if animated else ms
            steps.append(Step(QPixmap.fromImage(image), delay))
            if not animated:
                break
        if len(steps) >= MAX_IMAGE_FRAMES:
            break
        if len(steps) == first:
            raise PetError(f"{file.name} no es una imagen que se pueda abrir")
    return tuple(steps)


class Glitched(tuple):
    """Un cuadro con la señal cortada: se dibuja con los colores corridos."""

    spread = 1.0  # cuánto se separan los colores


def glitch(frame: Frame, columns: int, bursts: int = 1) -> list[Glitched]:
    """Los cortes de señal de una vuelta: franjas del dibujo corridas de costado.

    Con más de uno, además de seguidos son más fuertes: más franjas y más corridas.
    """
    drawn = [i for i, line in enumerate(frame) if line.strip(_BLANK)]
    result = []
    for burst in range(bursts):
        lines = list(frame)
        if bursts == 1:
            moves = {len(drawn) // 4: 1, len(drawn) * 2 // 3: -1}
        else:
            # Una franja de cada dos, con lado y distancia distintos en cada corte.
            moves = {
                i: (3 if (i + burst) % 3 else 2) * (1 if (i // 2 + burst) % 2 else -1)
                for i in range(burst % 2, len(drawn), 2)
            }
        for position, move in moves.items():
            if position < len(drawn):
                row = drawn[position]
                lines[row] = _shift(lines[row], move, columns)
        broken = Glitched(lines)
        broken.spread = 1.0 if bursts == 1 else 2.5
        result.append(broken)
    return result


def _body_rows(animation: Animation) -> tuple[int, int]:
    """Entre qué filas está el cuerpo, contadas desde abajo y sin los adornos de otro color.

    Se mira toda la animación, para que el degradado no salte de un cuadro a otro.
    """
    rows = [
        len(frame) - i
        for frame in animation.frames
        for i, line in enumerate(frame)
        if any(char not in _BLANK and char not in animation.accents for char in line)
    ]
    return (max(rows), min(rows) - 1) if rows else (1, 0)


def _shift(line: str, move: int, columns: int) -> str:
    """Corre la línea hasta donde haya lugar, sin perder nada del dibujo."""
    line = line.rstrip(_BLANK)
    if move > 0:
        return " " * min(move, columns - len(line)) + line
    return line[min(-move, len(line) - len(line.lstrip(_BLANK))) :]


class PetRenderer:
    def __init__(self, pet: Pet, font_size: int):
        self._pet = pet
        self._clips: dict[Mood, Clip] = {}
        # Cuadros ASCII ya dibujados, solo del estado actual para no ocupar memoria de más.
        self._drawn: dict[tuple, QPixmap] = {}
        self._drawn_mood: Mood | None = None
        self._font = QFont()
        self._font.setFamilies(["Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Courier New"])
        self._font.setStyleHint(QFont.StyleHint.Monospace)
        self._font.setBold(True)
        self.set_font_size(font_size)

    def set_font_size(self, pixels: int) -> None:
        self._font.setPixelSize(pixels)
        metrics = QFontMetricsF(self._font)
        self._cell_w = metrics.horizontalAdvance("M")
        self._cell_h = metrics.height()
        self._ascent = metrics.ascent()
        self._outline_width = pixels / 4
        self._drawn.clear()

    @property
    def size(self) -> QSizeF:
        return QSizeF(self._pet.columns * self._cell_w, self._pet.rows * self._cell_h)

    def free_below(self, mood: Mood) -> float:
        """Alto que queda libre debajo del cuerpo, en píxeles."""
        animation = self._pet.animations[mood]
        return 0 if animation.images else _body_rows(animation)[1] * self._cell_h

    def head(self, area: QRectF, mood: Mood) -> QRectF:
        """Dónde está la cabeza al dibujarla en `area`, con un poco de margen."""
        box = self._box(area)
        animation = self._pet.animations[mood]
        share = self._pet.head / 100
        if animation.images:
            return QRectF(box.topLeft(), QSizeF(box.width(), box.height() * share))
        first, last = _body_rows(animation)
        last = first - (first - last) * share
        columns = [
            column
            for frame in animation.frames
            for i, line in enumerate(frame)
            if last < len(frame) - i - 0.5 < first  # las filas que son cabeza en su mayor parte
            for column, char in enumerate(line)
            if char not in _BLANK and char not in animation.accents
        ]
        left, right = min(columns, default=0), max(columns, default=-1) + 1
        rect = QRectF(
            box.left() + left * self._cell_w,
            box.bottom() - first * self._cell_h,
            (right - left) * self._cell_w,
            (first - last) * self._cell_h,
        )
        return rect.adjusted(-self._cell_w, -self._cell_h / 2, self._cell_w, 0)

    def _box(self, area: QRectF) -> QRectF:
        """El dibujo va centrado y apoyado en el borde inferior de `area`."""
        box = QRectF(QPointF(0, 0), self.size)
        box.moveCenter(area.center())
        box.moveBottom(area.bottom())
        return box

    def clip(self, mood: Mood) -> Clip:
        if mood not in self._clips:
            self._clips[mood] = self._load(self._pet.animations[mood])
        return self._clips[mood]

    def _load(self, animation: Animation) -> Clip:
        if animation.images:
            try:
                return load_images(animation.images, animation.ms)
            except PetError as e:  # se arruinó después de cargarla: queda el dibujo ASCII
                print(f"Error en la mascota: {e}", file=sys.stderr)
        frames = animation.frames
        # Tiene que quedar al menos un cuadro fijo, aunque el usuario haya borrado los demás.
        fixed = max(1, len(frames) - animation.random_frames)
        steps = [Step(frame, animation.ms) for frame in frames[:fixed]]
        if animation.neon:
            broken = glitch(frames[fixed - 1], self._pet.columns, animation.glitches)
            steps += [Step(frame, GLITCH_MS) for frame in broken]
        steps += [Step(frame, animation.ms, random=True) for frame in frames[fixed:]]
        return tuple(steps)

    def paint(self, painter: QPainter, area: QRectF, mood: Mood, frame: Frame | QPixmap) -> None:
        box = self._box(area)
        if isinstance(frame, QPixmap):
            size = QSizeF(frame.size()).scaled(box.size(), Qt.AspectRatioMode.KeepAspectRatio)
            target = QRectF(QPointF(box.center().x() - size.width() / 2, 0), size)
            target.moveBottom(box.bottom())
            painter.drawPixmap(target, frame, QRectF(frame.rect()))
        else:
            scale = painter.device().devicePixelRatioF()
            pad = 4 * self._outline_width  # lo que se salen el resplandor y los colores corridos
            corner = box.topLeft() - QPointF(pad, pad)
            # En un píxel entero de la pantalla, para que no se vea borroso.
            corner = QPointF(round(corner.x() * scale) / scale, round(corner.y() * scale) / scale)
            painter.drawPixmap(corner, self._draw_ascii(mood, frame, pad, scale))

    def _draw_ascii(self, mood: Mood, frame: Frame, pad: float, scale: float) -> QPixmap:
        if mood != self._drawn_mood:
            self._drawn_mood = mood
            self._drawn.clear()
        key = (frame, isinstance(frame, Glitched), scale)
        if key not in self._drawn:
            box = QRectF(QPointF(pad, pad), self.size)
            whole = box.adjusted(-pad, -pad, pad, pad)
            image = QPixmap(ceil(whole.width() * scale), ceil(whole.height() * scale))
            image.setDevicePixelRatio(scale)
            image.fill(Qt.GlobalColor.transparent)
            painter = QPainter(image)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._paint_ascii(painter, box, self._pet.animations[mood], frame)
            painter.end()
            self._drawn[key] = image
        return self._drawn[key]

    def _paint_ascii(
        self, painter: QPainter, box: QRectF, animation: Animation, frame: Frame
    ) -> None:
        top = box.bottom() - len(frame) * self._cell_h
        letters: dict[str, QPainterPath] = {}  # por color
        dots: dict[str, list[QPointF]] = {}
        for row, line in enumerate(frame):
            for column, char in enumerate(line):
                if char in _BLANK:  # espacio común o Braille
                    continue
                # Letra por letra: así la grilla no depende de la fuente instalada.
                corner = QPointF(box.left() + column * self._cell_w, top + row * self._cell_h)
                color = animation.accents.get(char, animation.color)
                if "\u2800" < char <= "\u28ff":
                    dots.setdefault(color, []).extend(self._braille_dots(corner, char))
                else:
                    path = letters.setdefault(color, QPainterPath())
                    path.addText(corner + QPointF(0, self._ascent), self._font, char)
        diameter = 0.9 * min(self._cell_w / 2, self._cell_h / 4)
        body = QBrush(QColor(animation.color))
        if animation.neon:
            first, last = _body_rows(animation)
            start = box.bottom() - first * self._cell_h
            gradient = QLinearGradient(0, start, 0, box.bottom() - last * self._cell_h)
            gradient.setColorAt(0.2, QColor(animation.color))
            gradient.setColorAt(0.95, QColor(animation.neon))
            body = QBrush(gradient)
            self._paint_glow(
                painter,
                dots.get(animation.color, []),
                letters.get(animation.color, QPainterPath()),
                body,
                diameter,
            )
        if isinstance(frame, Glitched):
            for side, color in ((-1, GHOSTS[0]), (1, GHOSTS[1])):
                shift = QPointF(side * frame.spread * self._outline_width, 0)
                ghost = [point + shift for points in dots.values() for point in points]
                self._paint_dots(painter, ghost, QColor(color), diameter + self._outline_width)
                if path := letters.get(animation.color):
                    pen = self._line(QColor(color), self._outline_width)
                    painter.strokePath(path.translated(shift), pen)
        # Contorno oscuro debajo de todo, para que se lea sobre cualquier fondo.
        pen = self._line(OUTLINE, self._outline_width)
        for points in dots.values():
            self._paint_dots(painter, points, OUTLINE, diameter + self._outline_width)
        for path in letters.values():
            painter.strokePath(path, pen)
        for color, points in dots.items():
            brush = body if color == animation.color else QColor(color)
            self._paint_dots(painter, points, brush, diameter)
        for color, path in letters.items():
            painter.fillPath(path, body if color == animation.color else QColor(color))

    @staticmethod
    def _line(brush: QBrush | QColor, width: float) -> QPen:
        cap, join = Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin
        return QPen(brush, width, Qt.PenStyle.SolidLine, cap, join)

    def _paint_glow(
        self,
        painter: QPainter,
        points: list[QPointF],
        letters: QPainterPath,
        brush: QBrush,
        diameter: float,
    ) -> None:
        opacity = painter.opacity()
        for width, strength in ((2.6, 0.1), (1.8, 0.45)):
            painter.setOpacity(opacity * strength)
            self._paint_dots(painter, points, brush, diameter + width * self._outline_width)
            painter.strokePath(letters, self._line(brush, width * self._outline_width))
        painter.setOpacity(opacity)

    def _braille_dots(self, corner: QPointF, char: str) -> list[QPointF]:
        """Centros de los puntos. Se dibujan a mano porque muchas fuentes no traen Braille, o lo
        traen con otra medida y los puntos de letras vecinas no quedarían alineados."""
        bits = ord(char) - 0x2800
        return [
            corner + QPointF((x + 0.5) * self._cell_w / 2, (y + 0.5) * self._cell_h / 4)
            for bit, (x, y) in enumerate(_BRAILLE)
            if bits >> bit & 1
        ]

    @staticmethod
    def _paint_dots(
        painter: QPainter, points: list[QPointF], brush: QBrush | QColor, diameter: float
    ) -> None:
        painter.setPen(QPen(brush, diameter, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPoints(points)


class Player(QObject):
    """Recorre los cuadros de un Clip respetando la duración de cada uno."""

    frame_changed = Signal()

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self.speed = 1.0
        self.index = 0
        self._clip: Clip = ()
        self._timer = QTimer(self, singleShot=True, timeout=self._advance)

    @property
    def frame(self) -> Frame | QPixmap | None:
        return self._clip[self.index].frame if self._clip else None

    def play(self, clip: Clip, speed: float) -> None:
        self._clip, self.speed, self.index = clip, speed, 0
        self._schedule()
        self.frame_changed.emit()

    def _advance(self) -> None:
        fixed = sum(not step.random for step in self._clip)
        following = self.index + 1
        if following >= fixed:
            lucky = following == fixed < len(self._clip) and random.random() < RANDOM_CHANCE
            following = random.randrange(fixed, len(self._clip)) if lucky else 0
        self.index = following
        self._schedule()
        self.frame_changed.emit()

    def _schedule(self) -> None:
        if len(self._clip) > 1:
            self._timer.start(max(16, round(self._clip[self.index].ms / self.speed)))
        else:
            self._timer.stop()
