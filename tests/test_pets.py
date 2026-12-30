import re

import pytest

from superpet import pets
from superpet.mood import Mood
from superpet.ui.animation import PetRenderer

BUILTIN = pets.BUILTIN_DIR / "gato-ascii"


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "mascota.toml").write_text('nombre = "Test"\n', encoding="utf-8")
    (tmp_path / "normal.txt").write_text("a\n---\n\n bcd\n", encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("name", ["gato-ascii", "gato-puntos"])
def test_builtin_pets_animate_every_mood(name):
    folder = pets.BUILTIN_DIR / name
    pet = pets.load(folder)
    for mood in Mood:
        assert (folder / f"{mood}.txt").exists()
        animation = pet.animations[mood]
        assert len(set(animation.frames)) > 1, mood
        assert animation.phrase, mood
        drawn = "".join("".join(frame) for frame in animation.frames)
        assert all(char in drawn for char in animation.accents), mood


def test_frames_keep_leading_blank_lines(folder):
    pet = pets.load(folder)
    assert pet.animations[Mood.NORMAL].frames == (("a",), ("", " bcd"))
    assert (pet.columns, pet.rows) == (4, 2)


def test_missing_animations_fall_back(folder):
    (folder / "acalorada.txt").write_text("calor", encoding="utf-8")
    animations = pets.load(folder).animations
    assert animations[Mood.HOT_CRITICAL] is animations[Mood.HOT]
    assert animations[Mood.ANNOYED_CRITICAL] is animations[Mood.NORMAL]


@pytest.mark.parametrize(
    ("toml", "message"),
    [
        ("[estados.enojada]", "estado desconocido: enojada"),
        ("[estados.normal]\nvelocidad = 1", "clave desconocida: velocidad"),
        ("[estados.normal]\nms = 0", "ms tiene que ser"),
        ("[estados.normal]\ncolor = 'rojo'", "no es un color"),
        ("[estados.normal]\nacentos = { ab = '#ffffff' }", "acentos"),
        ("estados = 1", "sección"),
        ("[", "TOML válido"),
    ],
)
def test_invalid_settings(folder, toml, message):
    (folder / "mascota.toml").write_text(toml, encoding="utf-8")
    with pytest.raises(pets.PetError, match=message):
        pets.load(folder)


def test_content_is_required_and_not_empty(folder):
    (folder / "normal.txt").write_text("---\n", encoding="utf-8")
    with pytest.raises(pets.PetError, match="ningún cuadro"):
        pets.load(folder)
    (folder / "normal.txt").unlink()
    with pytest.raises(pets.PetError, match="obligatoria"):
        pets.load(folder)


def test_builtin_cat_shows_mouth_only_when_open():
    """La boca aparte se dibuja solo si está abierta."""
    pet = pets.load(BUILTIN)
    for mood, animation in pet.animations.items():
        mouths = {re.search(r"/ +([oOU]) +\\", f[-2]) is not None for f in animation.frames}
        assert (True in mouths) == (mood in {Mood.HOT, Mood.HOT_CRITICAL}), mood


def test_builtin_cat_faces():
    """Caras elegidas por el usuario."""
    faces = {
        Mood.NORMAL: {"o o"},
        Mood.NORMAL_MUSIC: {"o o"},
        Mood.OFFLINE: {"¬ ¬"},
        Mood.CONTENT: {"UwU"},
        Mood.CONTENT_CRITICAL: {"^w^"},
        Mood.THINKING: {"o O", "O o"},
        Mood.ASLEEP: {"- -"},
        Mood.OUT_OF_BREATH: {"ToT´"},
        Mood.ANNOYED: {"> <"},
        Mood.ANNOYED_CRITICAL: {">O<"},
        Mood.HOT: {"0.0"},
        Mood.HOT_CRITICAL: {"0.0"},
        Mood.OVERWHELMED: {"0 0"},
        Mood.FOCUS: {"ò ó"},
        Mood.BREAK: {"u u"},
    }
    text = {
        mood: {re.search(r"\( (.{3}[ ´])\)", "".join(frame))[1].strip() for frame in a.frames}
        for mood, a in pets.load(BUILTIN).animations.items()
    }
    assert text == faces


def test_random_frames_leave_at_least_one_fixed(app, folder):
    settings = folder / "mascota.toml"
    settings.write_text("[estados.normal]\nal_azar = 9\n", encoding="utf-8")
    clip = PetRenderer(pets.load(folder), 16).clip(Mood.NORMAL)
    assert [step.random for step in clip] == [False, True]
    settings.write_text("[estados.normal]\nal_azar = -1\n", encoding="utf-8")
    with pytest.raises(pets.PetError, match="al_azar"):
        pets.load(folder)


def test_neon_is_optional_and_has_to_be_a_color(folder):
    assert pets.load(folder).animations[Mood.NORMAL].neon == ""
    settings = folder / "mascota.toml"
    settings.write_text('[estados.normal]\nneon = "#ff2bd6"\n', encoding="utf-8")
    assert pets.load(folder).animations[Mood.NORMAL].neon == "#ff2bd6"
    settings.write_text('[estados.normal]\nneon = "rosa"\n', encoding="utf-8")
    with pytest.raises(pets.PetError, match="rosa"):
        pets.load(folder)
