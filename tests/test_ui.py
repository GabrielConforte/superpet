import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from superpet import pets
from superpet.mood import Mood
from superpet.ui import pet_window
from superpet.ui.demo import Demo
from superpet.ui.strokes import StrokeDetector


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app):
    w = pet_window.PetWindow(pets.load(pets.BUILTIN_DIR / "gato-ascii"))
    w.move(100, 100)
    w.show()
    yield w
    w.hide()
    w.deleteLater()


def feed(detector, xs, step=0.1):
    return any([detector.move(x, i * step) for i, x in enumerate(xs)])


def test_stroke_needs_back_and_forth():
    assert feed(StrokeDetector(), [0, 30, 0, 30, 0])
    assert not feed(StrokeDetector(), [0, 30, 60, 90, 120])  # solo pasar por encima
    assert not feed(StrokeDetector(), [0, 5, 0, 5, 0, 5, 0])  # temblor de la mano
    assert not feed(StrokeDetector(), [0, 30, 0, 30, 0], step=1)  # demasiado lento


def test_changes_mood_and_speaks(window):
    window.set_mood(Mood.HOT)
    assert window.shown_mood == Mood.HOT
    assert "calor" in window._speech


def test_petting_is_momentary_and_keeps_new_mood(window, monkeypatch):
    monkeypatch.setattr(pet_window, "PETTED_MS", 30)
    window.pet_it()
    window.set_mood(Mood.HOT)
    assert window.shown_mood == Mood.PETTED
    QTest.qWait(80)
    assert window.shown_mood == Mood.HOT


def test_animation_advances(window):
    window.set_mood(Mood.OVERWHELMED)  # 120 ms por cuadro
    QTest.qWait(180)
    assert window._frame > 0


def test_drag_moves_and_click_does_not(window):
    start = window.pos()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=QPoint(50, 100))
    assert window.pos() == start and window._speech
    QTest.mousePress(window, Qt.MouseButton.LeftButton, pos=QPoint(50, 100))
    QTest.mouseMove(window, QPoint(90, 130))
    QTest.mouseRelease(window, Qt.MouseButton.LeftButton, pos=QPoint(50, 100))
    assert window.pos() == start + QPoint(40, 30)


def test_dropped_outside_comes_back(window):
    window.move(-5000, 5000)
    window._keep_on_screen()
    assert window.screen().availableGeometry().contains(window.geometry())


def test_demo_cycles_and_holds(window):
    demo = Demo(window)
    demo.start()
    seen = []
    for _ in Mood:
        demo._advance()
        seen.append(window.mood)
    assert set(seen) == set(Mood)
    demo.mood_actions[Mood.HOT].trigger()
    assert window.mood == Mood.HOT and not demo._timer.isActive()
    assert not demo.cycle_action.isChecked()
