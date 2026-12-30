import re

import pytest

from superpet import pets
from superpet.mood import Mood

BUILTIN = pets.BUILTIN_DIR / "gato-ascii"


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "mascota.toml").write_text('nombre = "Test"\n', encoding="utf-8")
    (tmp_path / "contenta.txt").write_text("a\n---\n\n bcd\n", encoding="utf-8")
    return tmp_path


def test_builtin_cat_animates_every_mood():
    pet = pets.load(BUILTIN)
    for mood in Mood:
        assert (BUILTIN / f"{mood}.txt").exists()
        animation = pet.animations[mood]
        assert len(set(animation.frames)) > 1, mood
        assert animation.phrase, mood
        drawn = "".join("".join(frame) for frame in animation.frames)
        assert all(char in drawn for char in animation.accents), mood


def test_frames_keep_leading_blank_lines(folder):
    pet = pets.load(folder)
    assert pet.animations[Mood.CONTENT].frames == (("a",), ("", " bcd"))
    assert (pet.columns, pet.rows) == (4, 2)


def test_missing_animations_fall_back(folder):
    (folder / "acalorada.txt").write_text("calor", encoding="utf-8")
    animations = pets.load(folder).animations
    assert animations[Mood.HOT_CRITICAL] is animations[Mood.HOT]
    assert animations[Mood.ANNOYED_CRITICAL] is animations[Mood.CONTENT]


@pytest.mark.parametrize(
    ("toml", "message"),
    [
        ("[estados.enojada]", "estado desconocido: enojada"),
        ("[estados.contenta]\nvelocidad = 1", "clave desconocida: velocidad"),
        ("[estados.contenta]\nms = 0", "ms tiene que ser"),
        ("[estados.contenta]\ncolor = 'rojo'", "no es un color"),
        ("[estados.contenta]\nacentos = { ab = '#ffffff' }", "acentos"),
        ("estados = 1", "sección"),
        ("[", "TOML válido"),
    ],
)
def test_invalid_settings(folder, toml, message):
    (folder / "mascota.toml").write_text(toml, encoding="utf-8")
    with pytest.raises(pets.PetError, match=message):
        pets.load(folder)


def test_content_is_required_and_not_empty(folder):
    (folder / "contenta.txt").write_text("---\n", encoding="utf-8")
    with pytest.raises(pets.PetError, match="ningún cuadro"):
        pets.load(folder)
    (folder / "contenta.txt").unlink()
    with pytest.raises(pets.PetError, match="obligatorio"):
        pets.load(folder)


def test_builtin_cat_shows_mouth_only_when_open():
    """La cara no lleva boca aparte: se dibuja solo si está abierta."""
    pet = pets.load(BUILTIN)
    open_mouth = {Mood.OUT_OF_BREATH, Mood.ANNOYED_CRITICAL, Mood.HOT, Mood.HOT_CRITICAL}
    for mood, animation in pet.animations.items():
        mouths = {re.search(r"/ +([oOU]) +\\", f[-2]) is not None for f in animation.frames}
        assert (True in mouths) == (mood in open_mouth), mood
        if mood not in {Mood.ASLEEP, Mood.ANNOYED, Mood.ANNOYED_CRITICAL}:
            assert all("O.O" in f[-3] or "OwO" in f[-3] for f in animation.frames), mood
