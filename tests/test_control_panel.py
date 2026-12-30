import pytest
from PIL import Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from superpet import config, pet_store, pets
from superpet.config import Config
from superpet.mood import Mood
from superpet.ui import control_panel
from superpet.ui.animation import load_images
from superpet.ui.app import SuperPet


def own_pets():
    return [pet for pet in pet_store.available() if not pet.builtin]


@pytest.fixture
def superpet(app):
    pet = SuperPet(Config(), config.default_path(), demo=True)
    pet.window.show()
    yield pet
    pet.stop()
    pet.panel.close()
    pet.window.hide()


@pytest.fixture
def gif(tmp_path):
    frames = [Image.new("RGBA", (40, 20), color) for color in ("red", "lime", "blue")]
    path = tmp_path / "baile.gif"
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=[70, 200, 70], loop=0)
    return path


def saved():
    return config.load(config.default_path())


def open_mood(superpet, mood):
    superpet.panel.animations.moods.setCurrentRow(list(Mood).index(mood))
    return superpet.panel.animations


# --- Imágenes ---


def test_gif_and_webp_keep_their_timing(app, gif, tmp_path):
    clip = load_images([gif], 500)
    assert [step.ms for step in clip] == [70, 200, 70]
    assert isinstance(clip[0].frame, QPixmap)
    webp = tmp_path / "a.webp"
    Image.open(gif).save(webp, save_all=True, duration=[70, 200, 70])
    assert [step.ms for step in load_images([webp], 500)] == [70, 200, 70]


def test_png_sequence_uses_state_timing_and_shrinks(app, tmp_path):
    paths = []
    for i in range(2):
        paths.append(tmp_path / f"{i}.png")
        Image.new("RGBA", (2000, 1000), "red").save(paths[-1])
    clip = load_images(paths, 500)
    assert [step.ms for step in clip] == [500, 500]
    assert (clip[0].frame.width(), clip[0].frame.height()) == (640, 320)


# --- Apariencia ---


def test_size_keeps_the_pet_standing_in_place(superpet):
    window = superpet.window
    window.move(300, 300)
    before = window.geometry()
    superpet.panel.appearance.size[0].setValue(30)
    after = window.geometry()
    assert after.height() > before.height()
    assert after.bottom() == before.bottom()
    assert abs(after.center().x() - before.center().x()) <= 1
    superpet.settings.flush()
    assert saved().apariencia.tamano == 30


def test_opacity_leaves_the_pet_clickable(superpet):
    superpet.panel.appearance.opacity[0].setValue(20)
    image = superpet.window.grab().toImage()
    assert image.pixelColor(3, image.height() - 20).alpha() > 0


def test_changes_are_saved_on_exit(superpet):
    superpet.panel.appearance.speed[0].setValue(200)
    superpet.stop()
    assert saved().apariencia.velocidad == 2


def test_broken_pet_is_reported_and_not_selected(superpet, user_data):
    folder = user_data / "mascotas" / "rota"
    folder.mkdir(parents=True)
    (folder / "mascota.toml").write_text("[", encoding="utf-8")
    superpet.library.select("rota")
    assert superpet.library.ref.builtin
    assert "TOML" in superpet.panel.status.text()


def test_missing_pet_at_startup_falls_back(app):
    cfg = Config(apariencia=config.Apariencia(mascota="borrada"))
    pet = SuperPet(cfg, config.default_path(), demo=True)
    pet.start()
    assert pet.library.ref.builtin and "borrada" in pet.window._speech
    pet.stop()
    pet.window.hide()


# --- Animaciones ---


def test_typing_edits_a_copy_and_updates_the_pet(superpet):
    tab = open_mood(superpet, Mood.NORMAL)
    tab.editor.setPlainText("hola\n---\nchau")
    assert superpet.library.ref.builtin
    tab.save_pending()
    assert not superpet.library.ref.builtin
    assert superpet.window._player.frame == ("hola",)
    assert "original no se modifica" in superpet.panel.status.text()
    assert "o o" in pet_store.read_ascii(pets.BUILTIN_DIR / "gato-ascii", Mood.NORMAL)
    superpet.settings.flush()
    assert saved().apariencia.mascota == superpet.library.ref.id
    # La segunda edición usa la misma copia
    tab.phrase.setText("Nueva")
    tab._typing.start()
    tab.save_pending()
    assert superpet.library.pet.animations[Mood.NORMAL].phrase == "Nueva"
    assert len(own_pets()) == 1


def test_typed_text_goes_to_the_state_and_pet_it_was_written_for(superpet):
    tab = open_mood(superpet, Mood.HOT)
    tab.editor.setPlainText("calor")
    open_mood(superpet, Mood.ASLEEP)  # sin esperar la pausa
    mine = superpet.library.ref
    assert superpet.library.pet.animations[Mood.HOT].frames == (("calor",),)
    superpet.panel.tabs.setCurrentWidget(tab)
    tab.editor.setPlainText("sueño")
    superpet.panel.tabs.setCurrentWidget(superpet.panel.appearance)
    superpet.library.select("gato-ascii")
    assert pets.load(mine.folder).animations[Mood.ASLEEP].frames == (("sueño",),)
    assert superpet.library.ref.builtin


def test_empty_drawing_is_reported_without_leaving_a_copy(superpet):
    tab = open_mood(superpet, Mood.HOT)
    tab.editor.setPlainText("")
    tab.save_pending()
    assert "al menos un cuadro" in superpet.panel.status.text()
    assert superpet.library.ref.builtin and not own_pets()


def test_images_and_back_to_ascii(superpet, gif):
    tab = open_mood(superpet, Mood.NORMAL)
    tab.use_images([gif])
    assert isinstance(superpet.window._player.frame, QPixmap)
    assert tab.editor.isReadOnly() and "1 imagen" in tab.source.text()
    gif.unlink()  # se trabaja sobre una copia
    superpet.library.select(superpet.library.ref.id)
    image = superpet.window.grab().toImage()
    center = image.pixelColor(image.width() // 2, image.height() - 30)
    assert center.red() > 200 and center.blue() < 60
    QTest.mouseClick(tab.ascii_button, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
    assert superpet.window._player.frame[-1].strip()
    assert not tab.editor.isReadOnly()


def test_bad_image_changes_nothing(superpet, tmp_path):
    path = tmp_path / "trucha.png"
    path.write_text("no soy una imagen")
    open_mood(superpet, Mood.HOT).use_images([path])
    assert "trucha.png no es una imagen" in superpet.panel.status.text()
    assert superpet.library.ref.builtin


def test_restore_and_delete_ask_first(superpet, monkeypatch):
    answers = []
    monkeypatch.setattr(
        control_panel.QMessageBox, "question", lambda *args: answers.pop(0)
    )
    yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
    tab = open_mood(superpet, Mood.HOT)
    original = superpet.library.pet.animations[Mood.HOT]
    tab.editor.setPlainText("calor")
    tab.save_pending()
    answers[:] = [no, yes]
    tab._restore()
    assert superpet.library.pet.animations[Mood.HOT].frames == (("calor",),)
    tab._restore()
    assert superpet.library.pet.animations[Mood.HOT] == original
    answers[:] = [no, yes]
    superpet.panel.appearance._delete()
    assert not superpet.library.ref.builtin
    superpet.panel.appearance._delete()
    assert superpet.library.ref.builtin and not own_pets()


# --- Capacidades y umbrales ---


def test_abilities(superpet):
    boxes, window = superpet.panel.abilities.boxes, superpet.window
    window.say("hola")
    boxes["globos"].setChecked(False)
    window.say("chau")
    assert window._speech == ""
    position = window.pos()
    boxes["siempre_visible"].setChecked(False)
    assert window.isVisible() and window.pos() == position
    assert not window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    superpet.settings.flush()
    assert not saved().capacidades.globos


def test_every_ability_and_threshold_is_editable(superpet):
    assert set(superpet.panel.abilities.boxes) == set(vars(config.Capacidades()))
    assert set(superpet.panel.thresholds.boxes) == set(vars(config.Umbrales()))


def test_thresholds_cannot_cross(superpet):
    boxes = superpet.panel.thresholds.boxes
    boxes["gpu_temp_alta"].setValue(200)
    assert superpet.settings.config.umbrales.gpu_temp_alta == 86
    boxes["gpu_temp_critica"].setValue(95)
    boxes["gpu_temp_alta"].setValue(92)
    assert superpet.settings.config.umbrales.gpu_temp_alta == 92
    superpet.settings.reset("umbrales")
    assert boxes["gpu_temp_alta"].value() == 80


def test_switching_between_builtin_pets(superpet):
    assert superpet.library.ref.name == "Gato de puntitos"
    superpet.library.select("gato-ascii")
    assert superpet.library.ref.name == "Gato"
    superpet.settings.flush()
    assert saved().apariencia.mascota == "gato-ascii"
    assert not own_pets()
    superpet.library.select("gato-puntos")
    superpet.settings.flush()
    assert saved().apariencia.mascota == "gato-puntos"


def test_projects_folder(superpet, monkeypatch, tmp_path):
    tab, picked = superpet.panel.abilities, [str(tmp_path), ""]
    monkeypatch.setattr(
        control_panel.QFileDialog, "getExistingDirectory", lambda *args: picked.pop(0)
    )
    tab._pick_projects()
    tab._pick_projects()  # cancelar no cambia nada
    assert superpet.settings.config.proyectos.carpeta == tab.projects.text() == str(tmp_path)
    tab.clear_projects.click()
    assert superpet.settings.config.proyectos.carpeta == ""
