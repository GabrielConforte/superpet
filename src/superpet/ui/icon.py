"""Ícono de SuperPet: la cara del gato, dibujada para que se lea aun en 16 píxeles."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPixmap, QPolygonF

SIZES = (16, 20, 24, 32, 48, 64, 128, 256)


def draw(size: int) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 32, size / 32)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#17495f"))
    painter.drawRoundedRect(QRectF(0, 0, 32, 32), 7, 7)

    head = QPainterPath()
    head.addRoundedRect(QRectF(5, 10, 22, 17), 8, 8)
    for ear in (((5, 17), (6, 4), (15, 11)), ((27, 17), (26, 4), (17, 11))):
        triangle = QPainterPath()
        triangle.addPolygon(QPolygonF([QPointF(*point) for point in ear]))
        triangle.closeSubpath()
        head = head.united(triangle)
    painter.fillPath(head, QColor("#ffffff"))

    painter.setBrush(QColor("#17495f"))
    for x in (11.5, 20.5):
        painter.drawEllipse(QPointF(x, 18), 2.4, 2.4)
    painter.end()
    return image


def icon() -> QIcon:
    result = QIcon()
    for size in SIZES:
        result.addPixmap(QPixmap.fromImage(draw(size)))
    return result
