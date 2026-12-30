import enum
import sys
from concurrent.futures import ThreadPoolExecutor
from types import ModuleType, SimpleNamespace

import pytest

from superpet.config import Capacidades, Config
from superpet.console import render
from superpet.sensors import DISABLED, Monitor, music
from superpet.sensors.music import MusicSensor


class Status(enum.IntEnum):
    PLAYING = 4
    PAUSED = 5


class Type(enum.IntEnum):
    MUSIC = 1
    VIDEO = 2


@pytest.fixture
def windows(monkeypatch):
    """Los controles multimedia de Windows, simulados. `sessions` es lo que hay abierto."""
    fake = SimpleNamespace(sessions=[], requests=0, fail=False, properties=None)

    class Manager:
        @staticmethod
        def request_async():
            fake.requests += 1
            return SimpleNamespace(wait=lambda seconds: None, get_results=Manager)

        def get_sessions(self):
            if fake.fail:
                raise OSError("RPC")
            return [
                SimpleNamespace(
                    get_playback_info=lambda info=info: info
                    and SimpleNamespace(playback_status=info[0], playback_type=info[1]),
                    try_get_media_properties_async=lambda: SimpleNamespace(
                        wait=lambda seconds: None, get_results=lambda: fake.properties
                    ),
                )
                for info in fake.sessions
            ]

    prefix = "GlobalSystemMediaTransportControlsSession"
    modules = {
        "winrt": {},
        "winrt.runtime": {
            "ApartmentType": SimpleNamespace(MULTI_THREADED=1),
            "init_apartment": lambda kind: None,
        },
        "winrt.windows": {},
        "winrt.windows.media": {"MediaPlaybackType": Type},
        "winrt.windows.media.control": {
            prefix + "Manager": Manager,
            prefix + "PlaybackStatus": Status,
        },
    }
    for name, content in modules.items():
        module = ModuleType(name)
        module.__dict__.update(content)
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.setattr(music.sys, "platform", "win32")
    return fake


@pytest.mark.parametrize(
    ("sessions", "playing"),
    [
        ([], False),
        ([(Status.PLAYING, Type.MUSIC)], True),
        ([(Status.PLAYING, None)], True),  # no todos los programas dicen qué es
        ([(Status.PAUSED, Type.MUSIC)], False),
        ([(Status.PLAYING, Type.VIDEO)], False),
        ([None, (Status.PAUSED, None), (Status.PLAYING, Type.MUSIC)], True),
    ],
)
def test_playing(windows, sessions, playing):
    windows.sessions = sessions
    reading = MusicSensor().read()
    assert (reading.playing, reading.error) == (playing, None)


def test_recovers_from_a_failure(windows):
    sensor = MusicSensor()
    sensor.read()
    sensor.read()
    assert windows.requests == 1
    windows.fail = True
    reading = sensor.read()
    assert reading.playing is None and "Windows" in reading.error
    windows.fail = False
    assert sensor.read().playing is False and windows.requests == 2


def test_missing_component(windows, monkeypatch):
    monkeypatch.setitem(sys.modules, "winrt.windows.media", None)
    assert "volvé a instalar" in MusicSensor().read().error


def test_can_be_turned_off(monkeypatch):
    monkeypatch.setattr(MusicSensor, "read", lambda self: pytest.fail("no se tenía que leer"))
    config = Config(
        capacidades=Capacidades(vigilar_gpu=False, vigilar_ollama=False, vigilar_musica=False)
    )
    with Monitor(config) as monitor:
        snapshot = monitor.read()
    assert snapshot.music.error == DISABLED
    assert "Música" not in render(snapshot, config.umbrales)


@pytest.mark.skipif(sys.platform != "win32", reason="usa los controles multimedia de Windows")
def test_real_windows():
    # En otro hilo, como en el programa: en el de la ventana, Windows no permite esperar.
    with ThreadPoolExecutor(1) as pool:
        reading = pool.submit(MusicSensor().read).result()
    assert reading.error is None and reading.playing in (True, False), reading


@pytest.mark.parametrize(
    ("title", "artist", "song"),
    [
        ("Persiana Americana", "Soda Stereo", "Persiana Americana – Soda Stereo"),
        ("Un\n<b>tema</b>\u202e", "", "Un <b>tema</b>"),
        ("", "Alguien", None),
        (None, None, None),
        ("a" * 300, "b", "a" * 120),
    ],
)
def test_song(windows, title, artist, song):
    windows.sessions = [(Status.PLAYING, Type.MUSIC)]
    windows.properties = SimpleNamespace(title=title, artist=artist)
    assert MusicSensor().read(with_song=True).song == song
    assert MusicSensor().read().song is None  # con el letrero apagado no se pide


def test_song_that_cannot_be_read_still_counts_as_music(windows):
    windows.sessions = [(Status.PLAYING, Type.MUSIC)]
    reading = MusicSensor().read(with_song=True)
    assert reading.playing and reading.song is None and reading.error is None
