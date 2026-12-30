import hashlib

import pytest

from superpet import pet_store, pets
from superpet.mood import Mood
from superpet.pets import PetError


def cat():
    return next(p for p in pet_store.available() if p.builtin)


@pytest.fixture
def mine():
    return pet_store.duplicate(cat(), "Ñandú 1")


def digest(folder):
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    return [(p.relative_to(folder), hashlib.sha256(p.read_bytes()).digest()) for p in files]


def files(folder, *names):
    folder.mkdir(exist_ok=True)
    for name in names:
        (folder / name).write_bytes(name.encode())
    return [folder / name for name in names]


def test_duplicate_is_independent_and_unique(mine, user_data):
    assert mine.id == "mi-nandu-1" and mine.folder == user_data / "mascotas" / mine.id
    assert pets.load(mine.folder).name == "Ñandú 1"
    assert pet_store.duplicate(mine, "Ñandú 1").id == "mi-nandu-1-2"
    assert [p.name for p in pet_store.available() if not p.builtin] == ["Ñandú 1", "Ñandú 1"]
    with pytest.raises(PetError, match="nombre"):
        pet_store.duplicate(mine, "  ")


def test_builtin_cannot_be_deleted(mine):
    with pytest.raises(PetError):
        pet_store.delete(cat())
    pet_store.delete(mine)
    assert not mine.folder.exists()


def test_edit_and_restore_a_state(mine):
    original = pets.load(cat().folder).animations[Mood.HOT]
    before = digest(cat().folder)
    pet_store.save_ascii(mine.folder, Mood.HOT, "uno\n---\ndos")
    pet_store.save_state(mine.folder, Mood.HOT, color="#123456", ms=90, frase='Con "comillas"')
    edited = pets.load(mine.folder).animations[Mood.HOT]
    assert edited.frames == (("uno",), ("dos",))
    assert (edited.color, edited.ms, edited.phrase) == ("#123456", 90, 'Con "comillas"')
    assert edited.accents == original.accents

    pet_store.restore_state(mine.folder, Mood.HOT)
    assert pets.load(mine.folder).animations[Mood.HOT] == original
    assert digest(cat().folder) == before


def test_empty_drawing_is_rejected(mine):
    with pytest.raises(PetError, match="al menos un cuadro"):
        pet_store.save_ascii(mine.folder, Mood.HOT, "\n---\n")
    assert pets.load(mine.folder).animations[Mood.HOT].frames


def test_images_replace_ascii_in_natural_order(mine, tmp_path):
    pet_store.set_images(mine.folder, Mood.HOT, files(tmp_path / "a", "10.png", "2.PNG", "1.gif"))
    images = pets.load(mine.folder).animations[Mood.HOT].images
    assert [i.read_bytes() for i in images] == [b"1.gif", b"2.PNG", b"10.png"]

    # Elegir como nuevas las mismas que ya usa
    pet_store.set_images(mine.folder, Mood.HOT, images[1:])
    images = pets.load(mine.folder).animations[Mood.HOT].images
    assert [i.read_bytes() for i in images] == [b"2.PNG", b"10.png"]

    pet_store.clear_images(mine.folder, Mood.HOT)
    animation = pets.load(mine.folder).animations[Mood.HOT]
    assert not animation.images and animation.frames
    assert not (mine.folder / "acalorada").exists()


def test_failed_copy_keeps_previous_images(mine, tmp_path):
    pet_store.set_images(mine.folder, Mood.HOT, files(tmp_path / "a", "1.png"))
    before = digest(mine.folder)
    with pytest.raises(PetError):
        pet_store.set_images(mine.folder, Mood.HOT, [tmp_path / "a" / "1.png", tmp_path / "no.png"])
    assert digest(mine.folder) == before
    assert not [p for p in mine.folder.iterdir() if p.name.startswith(".")]


def test_pet_made_only_of_images(user_data, tmp_path):
    folder = user_data / "mascotas" / "foto"
    folder.mkdir(parents=True)
    (folder / "mascota.toml").write_text("", encoding="utf-8")
    files(folder / "normal", "1.png")
    pet = pets.load(folder)
    assert pet.name == "foto" and pet.columns > 0 and pet.animations[Mood.HOT].images
