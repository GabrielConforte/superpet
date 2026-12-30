import os
import sys

import pytest

# Los tests de interfaz corren sin pantalla, salvo en Windows: ahí se prueba la ventana real.
if sys.platform != "win32":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def user_data(monkeypatch, tmp_path_factory):
    """Ningún test lee ni escribe la configuración o las mascotas reales del usuario."""
    folder = tmp_path_factory.mktemp("appdata")
    monkeypatch.setenv("APPDATA", str(folder))
    return folder / "SuperPet"


@pytest.fixture(scope="session")
def app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])
