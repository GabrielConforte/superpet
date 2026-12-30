"""Panel con los medidores, que se abre al hacer clic en la mascota."""

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QProgressBar, QWidget

from ..config import Umbrales
from ..meters import Level, Meter, build
from ..mood import Diagnosis
from ..sensors import Snapshot

_COLORS = {
    Level.NORMAL: "#5cc8ff",
    Level.HIGH: "#ffc53d",
    Level.LOW: "#ffc53d",
    Level.CRITICAL: "#ff5b4a",
}
_STYLE = """
QWidget { background: #17303c; color: #f2f7f9; font-size: 14px; }
QLabel#title { font-size: 17px; font-weight: bold; }
QProgressBar { background: #0d1f28; border: none; border-radius: 4px; }
"""


class MetersPanel(QWidget):
    def __init__(self, thresholds: Umbrales):
        super().__init__()
        self._thresholds = thresholds
        self.setWindowTitle("SuperPet: medidores")
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setStyleSheet(_STYLE)
        self.setFixedWidth(420)
        self._title = QLabel("Leyendo los sensores...", objectName="title", wordWrap=True)
        self._title.setTextFormat(Qt.TextFormat.PlainText)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(16, 14, 16, 16)
        self._grid.setColumnStretch(1, 1)
        self._grid.setVerticalSpacing(4)
        self._grid.addWidget(self._title, 0, 0, 1, 2)
        self._rows: list[tuple[QLabel, QLabel, QProgressBar]] = []

    def show_reading(
        self, snapshot: Snapshot, diagnosis: Diagnosis, first: Sequence[Meter] = ()
    ) -> None:
        """`first`: medidores que van antes que los de los sensores."""
        mood = diagnosis.mood.label
        self._title.setText(f"{mood}: {diagnosis.reason}" if diagnosis.reason else mood)
        meters = [*first, *build(snapshot, self._thresholds)]
        while len(self._rows) < len(meters):
            self._rows.append(self._add_row(len(self._rows)))
        for i, (label, text, bar) in enumerate(self._rows):
            used = i < len(meters)
            label.setVisible(used)
            text.setVisible(used)
            bar.setVisible(used and meters[i].pct is not None)
            if not used:
                continue
            meter = meters[i]
            label.setText(meter.label)
            mark = "" if meter.level is Level.NORMAL else f"  ({meter.level.value.lower()})"
            text.setText(meter.text + mark)
            if meter.pct is not None:
                bar.setValue(max(0, min(100, round(meter.pct))))
                color = _COLORS[meter.level]
                bar.setStyleSheet(
                    f"QProgressBar::chunk {{ background: {color}; border-radius: 4px; }}"
                )
        self.adjustSize()

    def set_thresholds(self, thresholds: Umbrales) -> None:
        self._thresholds = thresholds

    def show_error(self, message: str) -> None:
        self._title.setText(message)

    def show_beside(self, window: QWidget) -> None:
        """Se abre al lado de la mascota, del lado que tenga lugar."""
        self.adjustSize()
        area = window.screen().availableGeometry()
        x = window.x() - self.width() - 12
        if x < area.left():
            x = window.x() + window.width() + 12
        # 40: lugar para la barra de título, que no entra en height().
        y = min(window.y() + window.height(), area.bottom()) - self.height() - 40
        self.move(x, max(area.top(), y))
        self.show()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()

    def _add_row(self, index: int) -> tuple[QLabel, QLabel, QProgressBar]:
        label, text, bar = QLabel(), QLabel(wordWrap=True), QProgressBar()
        text.setTextFormat(Qt.TextFormat.PlainText)
        text.setAlignment(Qt.AlignmentFlag.AlignRight)
        bar.setTextVisible(False)
        bar.setFixedHeight(8)
        row = 1 + 2 * index
        self._grid.addWidget(label, row, 0, Qt.AlignmentFlag.AlignTop)
        self._grid.addWidget(text, row, 1)
        self._grid.addWidget(bar, row + 1, 0, 1, 2)
        return label, text, bar
