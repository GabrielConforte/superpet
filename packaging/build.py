"""Arma dist/SuperPet.exe. Uso, en Windows: python packaging/build.py"""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import PyInstaller.__main__
from PIL import Image
from PySide6.QtGui import QGuiApplication, QImage

from superpet.ui import icon

ROOT = Path(__file__).parent.parent
BUILD = ROOT / "build"


def make_icon() -> Path:
    app = QGuiApplication([])  # noqa: F841 - Qt lo necesita para dibujar
    images = []
    for size in icon.SIZES:
        image = icon.draw(size).convertToFormat(QImage.Format.Format_RGBA8888)
        images.append(Image.frombytes("RGBA", (size, size), bytes(image.constBits())))
    path = BUILD / "superpet.ico"
    path.parent.mkdir(exist_ok=True)
    images[-1].save(path, sizes=[i.size for i in images], append_images=images[:-1])
    return path


if __name__ == "__main__":
    PyInstaller.__main__.run(
        [
            str(ROOT / "packaging" / "launcher.py"),
            "--name=SuperPet",
            "--onefile",
            "--windowed",
            f"--icon={make_icon()}",
            "--collect-data=superpet",  # las mascotas
            "--exclude-module=PIL",
            "--noconfirm",
            f"--distpath={ROOT / 'dist'}",
            f"--workpath={BUILD}",
            f"--specpath={BUILD}",
            *sys.argv[1:],
        ]
    )
