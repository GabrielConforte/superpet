import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest

from superpet import pets
from superpet.config import Config, General, default_path
from superpet.mood import Mood
from superpet.projects import Commit
from superpet.sensors import (
    CpuTempReading,
    GpuReading,
    OllamaReading,
    Snapshot,
    SystemReading,
)
from superpet.ui import animation, pet_window
from superpet.ui import live as live_module
from superpet.ui.animation import GLITCH_MS, Glitched, PetRenderer, Player, Step
from superpet.ui.demo import Demo
from superpet.ui.settings import Settings
from superpet.ui.strokes import StrokeDetector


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
    assert window.shown_mood == Mood.CONTENT
    QTest.qWait(80)
    assert window.shown_mood == Mood.HOT


def test_animation_advances(window):
    window.set_mood(Mood.OVERWHELMED)  # 120 ms por cuadro
    QTest.qWait(180)
    assert window._player.index > 0


def test_drag_moves_and_click_does_not(window):
    start, clicks = window.pos(), []
    window.clicked.connect(lambda: clicks.append(1))
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=QPoint(50, 100))
    assert window.pos() == start and clicks == [1]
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


HOT = Snapshot(
    GpuReading("RTX", 84, 99, 7, 8),
    SystemReading(10, 50, 5, 10),
    CpuTempReading(error="LibreHardwareMonitor no responde"),
    OllamaReading(error="Ollama no responde"),
)


@pytest.fixture
def live(window, monkeypatch):
    """Modo normal con lecturas de mentira; una lectura None simula un error imprevisto."""
    readings = [None, HOT]

    class FakeMonitor:
        def __init__(self, config):
            pass

        def configure(self, config):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def read(self):
            reading = readings.pop(0) if len(readings) > 1 else readings[0]
            if reading is None:
                raise RuntimeError("falla de prueba")
            return reading

    monkeypatch.setattr(live_module, "Monitor", FakeMonitor)
    live = live_module.Live(
        window, Settings(Config(general=General(intervalo_segundos=0.05)), default_path())
    )
    yield live
    live.stop()
    live.panel.hide()


def test_live_survives_an_error_and_follows_the_sensors(window, live, capsys):
    live.start()
    for _ in range(60):
        if window.mood == Mood.HOT:
            break
        QTest.qWait(50)
    assert window.mood == Mood.HOT
    assert "GPU a 84 °C" in window._speech
    assert live.panel._title.text() == "Acalorada: GPU a 84 °C"
    texts = [text.text() for _, text, _ in live.panel._rows]
    assert "84 °C  (alto)" in texts
    assert "no disponible (Ollama no responde)" in texts


def test_click_toggles_panel_inside_the_screen(window, live):
    live.on_read(HOT)
    window.clicked.emit()
    assert live.panel.isVisible()
    assert live.panel.screen().availableGeometry().contains(live.panel.geometry())
    assert not live.panel.geometry().intersects(window.geometry())
    window.clicked.emit()
    assert not live.panel.isVisible()


def test_braille_dots_are_drawn_in_place(app):
    """Cada punto va en su lugar de la grilla, sin depender de la fuente instalada."""
    pet = pets.load(pets.BUILTIN_DIR / "gato-puntos")
    renderer = PetRenderer(pet, 16)
    corner = QPointF(0, 0)
    assert renderer._braille_dots(corner, "\u2800") == []
    dots = renderer._braille_dots(corner, "\u28ff")
    assert len({(d.x(), d.y()) for d in dots}) == 8
    top_left, bottom_right = (renderer._braille_dots(corner, c)[0] for c in "\u2801\u2880")
    assert top_left.x() < bottom_right.x() and top_left.y() < bottom_right.y()


@pytest.mark.parametrize("name", ["gato-ascii", "gato-puntos"])
def test_neon_adds_a_brief_glitch_that_fits(app, name):
    pet = pets.load(pets.BUILTIN_DIR / name)
    renderer = PetRenderer(pet, 16)
    for mood in Mood:
        clip = renderer.clip(mood)
        broken = [step for step in clip if isinstance(step.frame, Glitched)]
        whole = [step.frame for step in clip if step not in broken]
        assert whole == list(pet.animations[mood].frames)
        critical = mood.endswith("_critica")
        assert len(broken) == (4 if critical else 1)
        original = clip[clip.index(broken[0]) - 1].frame
        total = 0
        for step in broken:
            moved = sum(a.rstrip() != b.rstrip() for a, b in zip(step.frame, original, strict=True))
            assert moved >= 2, mood
            total += moved
            assert step.ms == GLITCH_MS and max(map(len, step.frame)) <= pet.columns
            # Solo se corre: no se pierde ningún trazo.
            for a, b in zip(step.frame, original, strict=True):
                assert a.strip(" \u2800") == b.strip(" \u2800")
        assert total >= (10 if critical else 2), mood
        assert (broken[0].frame.spread > 1) == critical


def test_without_neon_there_is_no_glitch(app, tmp_path):
    (tmp_path / "mascota.toml").write_text("", encoding="utf-8")
    (tmp_path / "normal.txt").write_text("a\n---\nb\n", encoding="utf-8")
    clip = PetRenderer(pets.load(tmp_path), 16).clip(Mood.NORMAL)
    assert [step.frame for step in clip] == [("a",), ("b",)]


def test_drawn_frames_are_reused_and_follow_the_size(window):
    window.set_mood(Mood.THINKING)
    window.grab()
    renderer = window._renderer
    first = dict(renderer._drawn)
    window.grab()
    assert first and renderer._drawn.keys() == first.keys()
    assert all(renderer._drawn[key] is image for key, image in first.items())
    renderer.set_font_size(30)
    assert not renderer._drawn
    window.grab()
    window.set_mood(Mood.ASLEEP)
    window.grab()
    assert len(renderer._drawn) == 1  # solo el estado actual


def play(clip, steps):
    player = Player()
    player.play(clip, 1)
    seen = []
    for _ in range(steps):
        seen.append(player.frame[0])
        player._advance()
    player._timer.stop()
    return "".join(seen)


def test_random_frames_appear_alone_and_only_sometimes(app, monkeypatch):
    clip = (Step(("a",), 50), Step(("b",), 50), Step(("x",), 50, True), Step(("y",), 50, True))
    monkeypatch.setattr(animation, "RANDOM_CHANCE", 0)
    assert play(clip, 6) == "ababab"
    monkeypatch.setattr(animation, "RANDOM_CHANCE", 1)
    seen = play(clip, 60)
    assert set(seen[2::3]) == {"x", "y"} and seen[::3] == "a" * 20 and seen[1::3] == "b" * 20


def test_normal_cat_winks_with_either_eye(window):
    pet = pets.load(pets.BUILTIN_DIR / "gato-puntos")
    winks = [s.frame for s in PetRenderer(pet, 16).clip(Mood.NORMAL) if s.random]
    assert len(set(winks)) == 2


def test_celebration_wins_over_petting_and_ends(window, monkeypatch):
    monkeypatch.setattr(pet_window, "CELEBRATION_MS", 40)
    window.set_mood(Mood.HOT, "GPU a 84 °C")
    window.celebrate("Proyecto terminado")
    window.pet_it()
    assert window.shown_mood == Mood.CONTENT_CRITICAL
    assert "Proyecto terminado" in window._speech and "GPU" not in window._speech
    QTest.qWait(90)
    assert window.shown_mood == Mood.HOT


def test_commit_and_finished_project_are_celebrated(window, live):
    live.on_read(HOT)
    live._thread.committed.emit(Commit("tienda", "Agrega pagos"))
    assert window.shown_mood == Mood.CONTENT_CRITICAL
    assert "Commit en tienda: «Agrega pagos»" in window._speech
    next(a for a in window.menu.actions() if "Terminé" in a.text()).trigger()
    assert "Proyecto terminado" in window._speech
