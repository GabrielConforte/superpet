from dataclasses import replace

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from superpet import pets
from superpet import pomodoro as module
from superpet.config import Config, ConfigError, Umbrales, default_path, parse
from superpet.mood import Mood, MoodEngine
from superpet.pomodoro import READY_SECONDS, Phase, Pomodoro, clock
from superpet.sensors import (
    CpuTempReading,
    GpuReading,
    OllamaModel,
    OllamaReading,
    Snapshot,
    SystemReading,
)
from superpet.ui import pet_window, pomodoro_control
from superpet.ui.app import SuperPet

GIB = 1024**3
CALM = Snapshot(
    GpuReading("RTX", 50, 0, GIB, 8 * GIB),
    SystemReading(1, 1, GIB, 16 * GIB),
    CpuTempReading(),
    OllamaReading((OllamaModel("m", GIB, GIB),)),
)
HOT = replace(CALM, gpu=replace(CALM.gpu, temp_c=82))


def test_goes_through_the_phases():
    p = Pomodoro(25, 5)
    assert not p.update(0) and p.phase is Phase.OFF
    p.toggle(0)
    assert p.phase is Phase.FOCUS and clock(p.left(0.5)) == "25:00" and clock(p.left(1)) == "24:59"
    assert not p.update(1499) and p.update(1500)
    assert p.phase is Phase.BREAK and p.done == 1 and p.left(1500) == 300
    assert p.update(1800) and p.phase is Phase.READY  # el focus siguiente no arranca solo
    p.toggle(1900)
    assert p.phase is Phase.FOCUS and p.left(1900) == 1500 and p.done == 1
    p.stop()
    p.toggle(5000)
    assert p.done == 0


def test_pause_keeps_the_time_left():
    p = Pomodoro(25, 5)
    p.toggle(0)
    p.toggle(600)
    assert p.paused and not p.update(9000) and p.left(9000) == 900
    p.toggle(10_000)
    assert not p.paused and p.left(10_100) == 800
    assert p.progress(10_000) == pytest.approx(0.4)


def test_stops_waiting_and_new_times_apply_to_the_next_phase():
    p = Pomodoro(1, 1)
    p.toggle(0)
    p.configure(50, 10)
    assert p.left(0) == 60
    p.update(60)
    assert p.left(60) == 600
    p.update(660)
    assert p.update(660 + READY_SECONDS) and p.phase is Phase.OFF


def test_important_states_go_first():
    engine = MoodEngine(Umbrales())
    engine.pomodoro = Mood.FOCUS
    assert engine.update(HOT, 0).mood is Mood.HOT
    assert engine.update(CALM, 1).mood is Mood.FOCUS
    engine.pomodoro = None
    assert engine.update(CALM, 2).mood is not Mood.FOCUS


@pytest.mark.parametrize("minutes", [0, 181])
def test_minutes_have_limits(minutes):
    with pytest.raises(ConfigError, match="focus_minutos"):
        parse({"pomodoro": {"focus_minutos": minutes}})


@pytest.fixture
def pet(app, monkeypatch, tmp_path):
    """La mascota con sensores de mentira y un reloj que se adelanta con `pet.skip()`."""
    monkeypatch.setenv("APPDATA", str(tmp_path))
    clock_now = [1000.0]
    monkeypatch.setattr(pomodoro_control.time, "monotonic", lambda: clock_now[0])
    result = SuperPet(Config(), default_path(), demo=False)
    result.window.show()
    result.live.on_read(CALM)
    control = result.live.pomodoro

    def skip(seconds):
        clock_now[0] += seconds
        control._tick()

    result.skip = skip
    yield result
    control.stop()
    result.stop()
    result.window.hide()


def click(window, times):
    for _ in range(times):
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=QPoint(100, 150))


def test_triple_click_starts_pauses_and_resumes(pet):
    window = pet.window
    click(window, 3)
    assert window.mood is Mood.FOCUS and window._sign.text == "FOCUS 25:00"
    assert "concentrarse" in window._speech
    QTest.qWait(pet_window.THIRD_CLICK_WAIT_MS + 60)
    assert not pet.live.panel.isVisible()  # no abrió los medidores
    pet.skip(61)
    assert window._sign.text == "FOCUS 23:59"
    click(window, 3)
    assert window._sign.text == "PAUSA 23:59" and window.mood is not Mood.FOCUS
    click(window, 3)
    assert window.mood is Mood.FOCUS


def test_fewer_clicks_open_the_meters(pet):
    click(pet.window, 2)
    assert "Un clic más" in pet.window._speech and not pet.live.panel.isVisible()
    QTest.qWait(pet_window.THIRD_CLICK_WAIT_MS + 60)
    assert pet.live.panel.isVisible()
    assert pet.window.mood is not Mood.FOCUS


def test_full_cycle(pet):
    window, control = pet.window, pet.live.pomodoro
    window.set_song("Tema")
    control.toggle()
    pet.skip(25 * 60)
    assert window.mood is Mood.BREAK and window._sign.text == "RELAX 5:00"
    assert "Estirá las patas" in window._speech
    assert "Completados: 1" in control.meters()[0].text
    pet.skip(5 * 60)
    assert window._sign.text == "¿SEGUIMOS?" and "Terminó el descanso" in window._speech
    pet.skip(module.READY_SECONDS)
    assert window._sign.text == "" and control.meters() == []


def test_focus_keeps_the_minor_warnings_for_the_break(pet):
    live, window = pet.live, pet.window
    live.pomodoro.toggle()
    window._hush()
    live._warnings.append("Queda poco disco")
    live.on_read(CALM)
    assert window._speech == ""
    live.on_read(HOT)
    assert window.mood is Mood.HOT and window._sign.text.startswith("FOCUS")
    live.on_read(CALM)
    pet.skip(25 * 60)
    window._hush()
    live.on_read(CALM)
    assert window._speech == "Queda poco disco"


def test_menu_and_panel(pet):
    control = pet.live.pomodoro
    assert "Iniciar" in control._toggle_action.text() and not control._stop_action.isVisible()
    pet.panel.pomodoro.boxes["focus_minutos"].setValue(50)
    control._toggle_action.trigger()
    assert pet.window._sign.text == "FOCUS 50:00" and "Pausar" in control._toggle_action.text()
    control._stop_action.trigger()
    assert pet.window._sign.text == "" and not control._stop_action.isVisible()


def test_makes_room_for_the_sign_if_it_had_none(pet):
    pet.window.set_pet(pets.load(pets.BUILTIN_DIR / "gato-ascii"))  # no le sobra lugar abajo
    pet.settings.update("capacidades", letrero_musica=False, vigilar_internet=False)
    height = pet.window.height()
    pet.live.pomodoro.toggle()
    assert pet.window.height() > height
    pet.live.pomodoro.stop()
    assert pet.window.height() == height
