import pytest

from superpet.config import Capacidades, Umbrales
from superpet.mood import Mood, MoodEngine, OfflineWatcher
from superpet.sensors import (
    DISABLED,
    CpuTempReading,
    GpuReading,
    MusicReading,
    NetworkReading,
    OllamaModel,
    OllamaReading,
    RunnerReading,
    Snapshot,
    SystemReading,
)

LOADED = OllamaReading((OllamaModel("m"),))


def snap(
    gpu=50,
    cpu_temp=50,
    vram=50,
    cpu=10,
    ram=50,
    ollama=LOADED,
    generating=False,
    context=10,
    playing=None,
    online=None,
):
    return Snapshot(
        GpuReading("RTX", gpu, 0, vram, 100),
        SystemReading(cpu, ram, ram, 100),
        CpuTempReading(cpu_temp),
        ollama,
        RunnerReading(generating, context, 100),
        MusicReading(playing),
        NetworkReading(online),
    )


@pytest.fixture
def engine():
    return MoodEngine(Umbrales())


@pytest.mark.parametrize(
    ("changes", "mood", "reason"),
    [
        ({}, Mood.NORMAL, ""),
        ({"generating": True}, Mood.THINKING, ""),
        ({"ollama": OllamaReading()}, Mood.ASLEEP, "Sin modelo cargado"),
        ({"ollama": OllamaReading(error="Ollama no responde")}, Mood.ASLEEP, "Ollama no responde"),
        ({"context": 80}, Mood.ANNOYED, "Contexto al 80 %"),
        ({"context": 95}, Mood.ANNOYED_CRITICAL, "Contexto al 95 %"),
        ({"ram": 90}, Mood.OVERWHELMED, "RAM al 90 %"),
        ({"vram": 94}, Mood.NORMAL, ""),
        ({"vram": 95}, Mood.OVERWHELMED, "VRAM al 95 %"),
        ({"gpu": 80}, Mood.HOT, "GPU a 80 °C"),
        ({"cpu_temp": 85}, Mood.HOT, "CPU a 85 °C"),
        ({"gpu": 87}, Mood.HOT_CRITICAL, "GPU a 87 °C"),
        ({"playing": True}, Mood.NORMAL_MUSIC, "Suena música"),
        ({"playing": False}, Mood.NORMAL, ""),
        # Prioridades
        ({"playing": True, "ollama": OllamaReading()}, Mood.NORMAL_MUSIC, "Suena música"),
        ({"playing": True, "generating": True}, Mood.THINKING, ""),
        ({"playing": True, "gpu": 80}, Mood.HOT, "GPU a 80 °C"),
        ({"gpu": 80, "cpu_temp": 95}, Mood.HOT_CRITICAL, "CPU a 95 °C"),
        ({"gpu": 80, "ram": 99, "context": 99, "generating": True}, Mood.HOT, "GPU a 80 °C"),
        ({"ram": 99, "context": 99}, Mood.OVERWHELMED, "RAM al 99 %"),
        ({"context": 80, "generating": True}, Mood.ANNOYED, "Contexto al 80 %"),
        # Sin modelo, el contexto que haya quedado no cuenta
        ({"context": 99, "ollama": OllamaReading()}, Mood.ASLEEP, "Sin modelo cargado"),
    ],
)
def test_decides(engine, changes, mood, reason):
    diagnosis = engine.update(snap(**changes), 0)
    assert (diagnosis.mood, diagnosis.reason) == (mood, reason)


def test_missing_data_is_not_an_alarm(engine):
    blind = Snapshot(
        GpuReading(error="x"), SystemReading(1, 1, 1, 100), CpuTempReading(error="x"), LOADED
    )
    assert engine.update(blind, 0).mood is Mood.NORMAL


def test_does_not_flicker_around_a_threshold(engine):
    moods = [engine.update(snap(gpu=t), 0).mood for t in (79, 80, 78, 79, 76, 79)]
    assert moods == [Mood.NORMAL, Mood.HOT, Mood.HOT, Mood.HOT, Mood.NORMAL, Mood.NORMAL]


def test_cpu_has_to_be_sustained(engine):
    readings = [(0, 95), (8, 95), (9, 20), (10, 95), (19, 95), (20, 95)]
    moods = [engine.update(snap(cpu=pct), now).mood for now, pct in readings]
    assert moods == [Mood.NORMAL] * 5 + [Mood.OVERWHELMED]


@pytest.mark.parametrize(
    ("ability", "changes"),
    [
        ("reaccion_calor", {"gpu": 90}),
        ("reaccion_sobrecarga", {"ram": 95}),
        ("reaccion_contexto", {"context": 99}),
        ("reaccion_pensar", {"generating": True}),
        ("reaccion_dormir", {"ollama": OllamaReading()}),
    ],
)
def test_reactions_can_be_turned_off(ability, changes):
    engine = MoodEngine(Umbrales(), Capacidades(**{ability: False}))
    assert engine.update(snap(**changes), 0).mood is Mood.NORMAL


def test_ignoring_ollama_does_not_put_it_to_sleep(engine):
    assert engine.update(snap(ollama=OllamaReading(error=DISABLED)), 0).mood is Mood.NORMAL


def test_cut_answer_lasts_a_while(engine):
    engine.chat_started()
    assert engine.update(snap(), 0).mood is Mood.THINKING
    # Mientras carga el modelo, Ollama todavía no lo lista
    assert engine.update(snap(ollama=OllamaReading()), 1).mood is Mood.THINKING
    engine.chat_finished(True, now=2)
    assert engine.update(snap(generating=True), 2).mood is Mood.OUT_OF_BREATH
    assert engine.update(snap(), 16).mood is Mood.OUT_OF_BREATH
    assert engine.update(snap(), 17).mood is Mood.NORMAL
    engine.chat_finished(True, now=20)
    engine.chat_started()
    assert engine.update(snap(), 21).mood is Mood.THINKING
    engine.chat_finished(False, now=22)
    assert engine.update(snap(), 22).mood is Mood.NORMAL


def test_music_survives_the_gap_between_songs():
    engine = MoodEngine(Umbrales())
    seen = [
        engine.update(snap(playing=playing), now).mood
        for now, playing in ((0, True), (4, False), (6, True), (10, False), (11, False))
    ]
    assert seen == [Mood.NORMAL_MUSIC] * 4 + [Mood.NORMAL]


def test_music_off_is_immediate():
    engine = MoodEngine(Umbrales())
    engine.update(snap(playing=True), 0)
    assert engine.update(snap(playing=None), 1).mood is Mood.NORMAL
    engine.configure(Umbrales(), Capacidades(vigilar_musica=False))
    assert engine.update(snap(playing=True), 2).mood is Mood.NORMAL
    engine.configure(Umbrales(), Capacidades(reaccion_pensar=False))
    assert engine.update(snap(playing=True, generating=True), 3).mood is Mood.NORMAL_MUSIC


def test_labels():
    assert Mood.NORMAL_MUSIC.label == "Normal (música)"
    assert Mood.HOT_CRITICAL.label == "Acalorada (crítica)"


def test_offline_is_announced_once_per_outage():
    watcher = OfflineWatcher()
    readings = (
        (0, False), (3, True),  # microcorte
        (4, False), (8, False), (9, False), (60, False), (61, None), (62, False), (90, False),
        (91, True), (92, False), (97, False),
    )  # fmt: skip
    assert [now for now, online in readings if watcher.update(online, now)] == [9, 97]


def test_offline_does_not_change_the_mood(engine):
    assert engine.update(snap(online=False), 100).mood is Mood.NORMAL
