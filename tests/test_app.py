import subprocess
import sys

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtTest import QTest

from superpet import autostart, config
from superpet.__main__ import main
from superpet.config import Apariencia, Config, Ollama
from superpet.ui import app as app_module
from superpet.ui.icon import SIZES, draw
from superpet.ui.single import SingleInstance


def superpet(app, **look):
    cfg = Config(apariencia=Apariencia(**look), ollama=Ollama("http://127.0.0.1:9"))
    return app_module.SuperPet(cfg, config.default_path(), demo=True)


def close(pet):
    pet.stop()
    pet.window.hide()


def test_position_is_remembered(app):
    pet = superpet(app)
    pet.start()
    pet.window.move(120, 90)
    pet.window.moved.emit()
    close(pet)
    saved = config.load(config.default_path()).apariencia.posicion
    assert saved == "120,90"
    pet = superpet(app, posicion=saved)
    pet.start()
    assert pet.window.pos() == QPoint(120, 90)
    close(pet)


def test_position_on_a_missing_screen_goes_to_the_corner(app):
    pet = superpet(app, posicion="-90000,50")
    pet.start()
    assert pet.window.screen().availableGeometry().contains(pet.window.geometry())
    close(pet)


@pytest.mark.parametrize("value", ["1", "a,b", "1,2,3", "1, 2"])
def test_invalid_position(value):
    with pytest.raises(config.ConfigError, match="posicion"):
        config.parse({"apariencia": {"posicion": value}})


def test_second_instance_wakes_the_first(app):
    first, second = SingleInstance("SuperPet-test"), SingleInstance("SuperPet-test")
    woken = []
    first.woken.connect(lambda: woken.append(1))
    assert first.acquire()
    assert not second.acquire()
    QTest.qWait(100)
    assert woken == [1]
    first.release()
    assert second.acquire()
    second.release()


def test_tray_hides_and_shows(app, monkeypatch):
    monkeypatch.setattr(
        app_module.QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True)
    )
    pet = superpet(app)
    pet.start()
    texts = [action.text() for action in pet.tray._menu.actions()]
    assert texts == ["Ocultar", "Demo", "Panel de control", "Salir"]
    pet.tray.toggle_action.trigger()
    assert not pet.window.isVisible() and pet.tray.toggle_action.text() == "Mostrar"
    pet.tray.toggle_action.trigger()
    assert pet.window.isVisible() and pet.tray.toggle_action.text() == "Ocultar"
    close(pet)


def test_icon_is_visible_at_every_size(app):
    for size in SIZES:
        image = draw(size)
        colors = {image.pixelColor(x, y).name() for x in range(size) for y in range(size)}
        assert {"#ffffff", "#17495f"} <= colors, size


def test_without_console_errors_go_to_a_file_and_a_window(monkeypatch, user_data):
    messages = []
    monkeypatch.setattr(app_module, "show_error", messages.append)
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    assert main(["--config", "no-existe.toml"]) == 2
    sys.stderr.close()
    assert "No se pudo leer" in messages[0]
    assert "No se pudo leer" in (user_data / "superpet.log").read_text(encoding="utf-8")


def test_autostart_does_nothing_outside_windows(monkeypatch):
    if sys.platform == "win32":
        pytest.skip("es para los demás sistemas")
    assert not autostart.enabled()
    autostart.refresh()


@pytest.mark.skipif(sys.platform != "win32", reason="usa el registro de Windows")
def test_autostart_in_the_registry(monkeypatch):
    # Una clave propia de los tests, para no tocar el inicio real del usuario.
    monkeypatch.setattr(autostart, "_KEY", r"Software\SuperPet-tests")
    autostart.set_enabled(False)
    assert not autostart.enabled()
    autostart.set_enabled(True)
    assert autostart.enabled()
    assert autostart._registered().endswith("pythonw.exe -m superpet") or '"' in autostart.command()
    monkeypatch.setattr(autostart, "command", lambda: "otra ruta")
    autostart.refresh()
    assert autostart._registered() == "otra ruta"
    autostart.set_enabled(False)
    assert not autostart.enabled()


def test_autostart_command_quotes_spaces(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", r"C:\Mis cosas\SuperPet.exe")
    assert autostart.command() == r'"C:\Mis cosas\SuperPet.exe"'


def test_console_mode_does_not_load_qt():
    code = (
        "import sys; from superpet.__main__ import main; main(['--datos', '--una-vez']);"
        "sys.exit(any(m.startswith('PySide6') for m in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-c", code], capture_output=True).returncode == 0
