import pytest
from PySide6.QtTest import QTest
from test_chat import FakeOllama, end, say, wait

from superpet import pets, phrases
from superpet.config import Capacidades, Chat, Config, Ollama, default_path
from superpet.mood import Mood
from superpet.sensors import (
    CpuTempReading,
    GpuReading,
    OllamaModel,
    OllamaReading,
    RunnerReading,
    Snapshot,
    SystemReading,
)
from superpet.ui import live as live_module
from superpet.ui import speaker as speaker_module
from superpet.ui.pet_window import PetWindow
from superpet.ui.settings import Settings


def snapshot(generating=False, used=500, total=4096, temp=50, models=("nuevo",)):
    return Snapshot(
        GpuReading("RTX", temp, 10, 1, 8),
        SystemReading(10, 50, 5, 10),
        CpuTempReading(),
        OllamaReading(tuple(OllamaModel(name, context_length=total) for name in models)),
        RunnerReading(generating, used, total) if models else RunnerReading(),
    )


# --- Frases preparadas ---


@pytest.mark.parametrize(
    "question, expected",
    [
        ("¿Pan sin levadura?", "Pan sin levadura"),
        ("Hola, ¿cómo hago pan?", "cómo hago pan"),
        ("hola", "hola"),
        ("\n\n  dos   espacios \notra línea", "dos espacios"),
        ("explicame la teoría de la relatividad general", "explicame la teoría de la..."),
        ("a" * 80, "a" * phrases.TOPIC_LENGTH + "..."),
        ("", ""),
    ],
)
def test_topic(question, expected):
    assert phrases.topic(question) == expected


@pytest.mark.parametrize(
    "mood, reason, previous, s, question, expected",
    [
        (Mood.THINKING, "", Mood.NORMAL, snapshot(True), "¿Pan?", "«Pan»"),
        (Mood.THINKING, "", Mood.NORMAL, snapshot(True), "", "nuevo está en eso. Van 500 tokens"),
        (Mood.NORMAL, "", Mood.THINKING, snapshot(), "¿Pan?", "«Pan»"),
        (Mood.NORMAL, "", Mood.HOT, snapshot(), "", "refrescó"),
        (Mood.HOT, "GPU a 84 °C", Mood.NORMAL, snapshot(), "", "GPU a 84 °C"),
        (Mood.ANNOYED, "Contexto al 85 %", Mood.NORMAL, snapshot(used=3500), "", "quedan 596"),
        (Mood.CONTENT, "", Mood.NORMAL, snapshot(), "", "nuevo está libre"),
        (Mood.CONTENT, "", Mood.NORMAL, snapshot(models=()), "", "Ollama en pausa"),
        (Mood.ASLEEP, "Sin modelo cargado", Mood.NORMAL, snapshot(models=()), "", "Sin modelo"),
    ],
)
def test_prepared_phrases_use_real_data(mood, reason, previous, s, question, expected):
    for text in phrases._options(mood, reason, previous, s, phrases.topic(question)):
        assert expected in text


def test_unknown_data_is_never_invented():
    assert phrases.prepared(Mood.THINKING, "", Mood.NORMAL, None) is None
    assert phrases.prepared(Mood.NORMAL, "", Mood.NORMAL, snapshot()) is None
    two = snapshot(True, models=("a", "b"))
    assert phrases.prepared(Mood.THINKING, "", Mood.NORMAL, two) is None
    unknown = snapshot(True, used=None)
    assert "None" not in phrases.prepared(Mood.THINKING, "", Mood.NORMAL, unknown)
    assert "quedan" not in phrases.prepared(Mood.ANNOYED, "Contexto alto", Mood.NORMAL, unknown)


@pytest.mark.parametrize(
    "text, expected",
    [
        ('"Miau, qué rico pan."\n\nEspero que sirva.', "Miau, qué rico pan."),
        ("<think>mmm</think>\nMiau", "Miau"),
        ("<think>sin terminar", None),
        ("Son las 3", None),  # los números los pone el programa
        ("x" * 101, None),
        ("...", None),
        ("", None),
    ],
)
def test_clean(text, expected):
    assert phrases.clean(text) == expected


# --- Frases del modelo ---


@pytest.fixture
def ollama():
    fake = FakeOllama()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()


@pytest.fixture
def make(app, ollama):
    made = []

    def build(**abilities):
        window = PetWindow(pets.load(pets.BUILTIN_DIR / "gato-puntos"))
        window.show()
        window.said = []
        original = window.say
        window.say = lambda text: (window.said.append(text), original(text))
        config = Config(
            ollama=Ollama(ollama.url),
            capacidades=Capacidades(**abilities),
            chat=Chat(personalidad="un gato pirata"),
        )
        live = live_module.Live(window, Settings(config, default_path()))
        live.chat.open()
        wait(lambda: live.chat.models.count() == 2)
        live.on_read(snapshot())
        made.append(live)
        return live

    yield build
    for live in made:
        live.stop()
        live.chat.close()
        live._window.hide()


def ask(live, ollama, text="¿Cómo hago pan?"):
    # Una respuesta para el usuario y otra para el pedido de la mascota.
    ollama.queue = [ollama.lines, [say("¡Al abordaje, panadero!"), end()]]
    live.chat.input.setPlainText(text)
    live.chat.send()
    wait(lambda: not live.chat.busy)


def test_comments_on_the_conversation(make, ollama):
    live = make()
    ask(live, ollama)
    said = live._window.said
    wait(lambda: not live.speaker.busy)
    assert "«Cómo hago pan»" in said[-3] and "«Cómo hago pan»" in said[-2]
    assert said[-1] == "¡Al abordaje, panadero!"
    first, second = ollama.requests
    # Mismo comienzo, para que Ollama reutilice lo leído.
    assert second["messages"][: len(first["messages"])] == first["messages"]
    assert second["messages"][-2] == {"role": "assistant", "content": "Hola"}
    assert "un gato pirata" in second["messages"][-1]["content"]
    assert second["think"] is False and "num_ctx" not in second["options"]
    # El pedido de la mascota no queda en la conversación del usuario.
    assert len(live.chat.conversation()) == 2


def test_own_activity_is_not_shown_as_thinking(make, ollama):
    live = make()
    ask(live, ollama)
    live.on_read(snapshot(generating=True))
    assert live._window.mood == Mood.NORMAL
    wait(lambda: not live.speaker.busy)
    live.speaker._quiet_until = 0
    live.on_read(snapshot(generating=True))
    assert live._window.mood == Mood.THINKING


def test_user_goes_first(make, ollama):
    live = make()
    ask(live, ollama)
    wait(lambda: not live.speaker.busy)
    ollama.lines, ollama.hang = [say("tarde")], True
    live.speaker._petted_at = float("-inf")
    live.on_read(snapshot())
    live._window.pet_it()
    assert live.speaker.busy
    wait(lambda: len(ollama.requests) == 3)
    assert ollama.requests[-1]["options"]["num_ctx"] == 4096
    live.chat.input.setPlainText("otra")
    live.chat.send()
    wait(lambda: not live.speaker.busy)
    assert ollama.hung_up.wait(3)
    assert "tarde" not in live._window.said


@pytest.mark.parametrize("state", [snapshot(models=()), snapshot(True), snapshot(temp=84)])
def test_petting_does_not_bother_the_model(make, ollama, state):
    live = make()
    ask(live, ollama)
    wait(lambda: not live.speaker.busy)
    live.speaker._quiet_until = 0
    live.on_read(state)
    live._window.pet_it()
    assert not live.speaker.busy
    assert live._window.said[-1].startswith("Prrr...")


def test_no_room_in_the_context(make, ollama):
    live = make()
    live.on_read(snapshot(total=400))
    ask(live, ollama)
    QTest.qWait(50)
    assert len(ollama.requests) == 1


def test_stopped_answer_is_not_announced(make, ollama):
    live = make()
    ollama.lines, ollama.hang = [say("Ho")], True
    live.chat.input.setPlainText("¿Pan?")
    live.chat.send()
    wait(lambda: live.chat._answer)
    live.chat.send_button.click()
    wait(lambda: not live.chat.busy)
    assert live._window.said[-1] == "Todo tranquilo por acá."
    assert not live.speaker.busy


def test_slow_phrase_is_dropped(make, ollama, monkeypatch):
    monkeypatch.setattr(speaker_module, "TIMEOUT_MS", 50)
    live = make()
    ollama.queue, ollama.lines, ollama.hang = [ollama.lines], [say("tarde")], True
    live.chat.input.setPlainText("¿Pan?")
    live.chat.send()
    wait(lambda: len(ollama.requests) == 2)
    wait(lambda: not live.speaker.busy)
    assert "tarde" not in live._window.said


def test_can_be_turned_off(make, ollama):
    live = make(frases_contexto=False)
    ask(live, ollama)
    QTest.qWait(50)
    assert len(ollama.requests) == 1
    assert live._window.said[-2:] == ["Estoy pensando...", "Todo tranquilo por acá."]


def test_custom_phrases_are_respected(make):
    live = make()
    assert live.speaker.phrase(Mood.HOT, "GPU a 84 °C", "Mi propia frase") is None


def test_long_speech_fits_in_the_bubble(app):
    window = PetWindow(pets.load(pets.BUILTIN_DIR / "gato-ascii"))
    window.show()
    window.say("palabra " * 12)
    assert window._speech_timer.interval() > 5000
    image = window.grab().toImage()
    top = [image.pixelColor(x, 2).alpha() for x in range(image.width())]
    assert not any(top)  # el globo no se sale por arriba
    window.hide()
