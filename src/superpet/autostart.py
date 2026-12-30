"""Inicio automático con Windows, en el registro del usuario (no pide administrador)."""

import subprocess
import sys
from pathlib import Path

if sys.platform == "win32":
    import winreg

_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_NAME = "SuperPet"

available = sys.platform == "win32"


def command() -> str:
    if getattr(sys, "frozen", False):  # el .exe
        return subprocess.list2cmdline([sys.executable])
    # pythonw no abre una ventana de consola.
    python = Path(sys.executable).with_name("pythonw.exe")
    return subprocess.list2cmdline([str(python), "-m", "superpet"])


def enabled() -> bool:
    return _registered() is not None


def set_enabled(on: bool) -> None:
    """Puede lanzar OSError, por ejemplo si una política de Windows lo impide."""
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _KEY) as key:
        if on:
            winreg.SetValueEx(key, _NAME, 0, winreg.REG_SZ, command())
        elif enabled():
            winreg.DeleteValue(key, _NAME)


def refresh() -> None:
    """Si está activado pero el programa cambió de lugar, corrige la ruta."""
    try:
        if available and _registered() not in (None, command()):
            set_enabled(True)
    except OSError:
        pass  # no impide usar la mascota


def _registered() -> str | None:
    if not available:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _KEY) as key:
            return winreg.QueryValueEx(key, _NAME)[0]
    except OSError:
        return None
