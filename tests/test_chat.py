"""Chat contra un servidor que imita a Ollama (respuestas copiadas de la versión 0.40)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from superpet.config import Chat, Config, Ollama, default_path, load
from superpet.ollama_chat import ChatError, ChatRequest, ChatStats, Piece, list_models
from superpet.ui.chat_window import ChatWindow
from superpet.ui.settings import Settings


class FakeOllama:
    def __init__(self):
        self.requests = []
        self.status = 200
        self.lines = [say("Ho"), say("la"), end()]
        self.queue = []  # respuestas para los próximos pedidos; después, `lines`
        self.models = [{"name": "nuevo"}, {"name": "viejo"}]
        self.hang = False  # deja la respuesta abierta después de las líneas
        self.hung_up = threading.Event()  # el cliente cortó
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"models": fake.models}).encode())

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                fake.requests.append(json.loads(body))
                self.send_response(fake.status)
                self.end_headers()
                for line in fake.queue.pop(0) if fake.queue else fake.lines:
                    self.wfile.write(json.dumps(line).encode() + b"\n")
                self.wfile.flush()
                if fake.hang and self.rfile.read(1) == b"":
                    fake.hung_up.set()

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()


def say(text, **extra):
    return {"message": {"role": "assistant", "content": text, **extra}, "done": False}


def end(reason="stop"):
    return {
        "message": {"role": "assistant", "content": ""},
        "done": True,
        "done_reason": reason,
        "prompt_eval_count": 10,
        "eval_count": 20,
        "eval_duration": 500_000_000,
    }


@pytest.fixture
def ollama():
    fake = FakeOllama()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()


@pytest.fixture
def chat(app, ollama):
    window = ChatWindow(Settings(Config(ollama=Ollama(ollama.url)), default_path()))
    window.results = []
    window.finished.connect(window.results.append)
    window.open()
    wait(lambda: window.models.count() == 2)
    yield window
    window.stop()
    window.close()


def wait(condition, seconds=3):
    for _ in range(int(seconds / 0.02)):
        if condition():
            return
        QTest.qWait(20)
    raise AssertionError("no ocurrió a tiempo")


def ask(chat, text):
    chat.input.setPlainText(text)
    QTest.keyClick(chat.input, Qt.Key.Key_Return)
    assert chat.busy


# --- Cliente ---


def test_stream(ollama):
    ollama.lines.insert(0, say("", thinking="mmm"))
    items = list(ChatRequest(ollama.url + "/", "m", [], max_tokens=5).stream())
    assert items[:3] == [Piece("mmm", thinking=True), Piece("Ho"), Piece("la")]
    assert items[3] == ChatStats(False, 10, 20, 40.0) and items[3].context_tokens == 30
    assert ollama.requests[0]["options"] == {"num_predict": 5}


def test_no_limit_leaves_ollama_defaults(ollama):
    list(ChatRequest(ollama.url, "m", []).stream())
    assert "options" not in ollama.requests[0]


@pytest.mark.parametrize(
    ("status", "lines", "message"),
    [
        (404, [{"error": "model 'x' not found"}], "model 'x' not found"),
        (500, [], "error 500"),
        (200, [say("a"), {"error": "sin memoria"}], "sin memoria"),
        (200, [say("a")], "antes de terminar"),
        (200, [["x"]], "inesperada"),
    ],
)
def test_errors(ollama, status, lines, message):
    ollama.status, ollama.lines = status, lines
    with pytest.raises(ChatError, match=message):
        list(ChatRequest(ollama.url, "x", []).stream())


def test_ollama_off():
    with pytest.raises(ChatError, match="no responde"):
        list(ChatRequest("http://127.0.0.1:9", "x", []).stream())
    with pytest.raises(ChatError, match="no responde"):
        list_models("http://127.0.0.1:9")


def test_cloud_models_are_hidden(ollama):
    cloud = {"name": "x:cloud", "remote_host": "https://ollama.com:443", "remote_model": "x"}
    ollama.models = [cloud, {"name": "c", "remote_host": ""}]
    assert list_models(ollama.url) == ["c"]


def test_embedding_models_are_hidden(ollama):
    ollama.models = [{"name": "e", "capabilities": ["embedding"]}, {"name": "c"}]
    assert list_models(ollama.url) == ["c"]


# --- Ventana ---


def test_conversation_keeps_history(chat, ollama):
    ask(chat, "uno")
    wait(lambda: not chat.busy)
    assert "Vos\nuno\n\nnuevo\nHola" in chat.transcript.toPlainText()
    assert "Contexto: 30 tokens" in chat.status.text() and "40 por segundo" in chat.status.text()
    ask(chat, "dos")
    wait(lambda: not chat.busy)
    sent = [(m["role"], m["content"]) for m in ollama.requests[1]["messages"]]
    assert sent == [("user", "uno"), ("assistant", "Hola"), ("user", "dos")]
    chat.clear()
    ask(chat, "tres")
    wait(lambda: not chat.busy)
    assert len(ollama.requests[2]["messages"]) == 1


def test_instructions_and_limit_come_from_settings(chat, ollama):
    chat._settings.update("chat", instrucciones="Sos un gato", limite_respuesta=7)
    ask(chat, "hola")
    wait(lambda: not chat.busy)
    assert ollama.requests[0]["messages"][0] == {"role": "system", "content": "Sos un gato"}
    assert ollama.requests[0]["options"] == {"num_predict": 7}


def test_cut_answer_is_marked(chat, ollama):
    ollama.lines[-1] = end("length")
    ask(chat, "hola")
    wait(lambda: not chat.busy)
    assert chat.results[0].cut_off
    assert "[cortada por el límite]" in chat.transcript.toPlainText()


def test_stop_keeps_the_partial_answer(chat, ollama):
    ollama.lines, ollama.hang = [say("Había una vez")], True
    ask(chat, "contame")
    wait(lambda: "Había" in chat.transcript.toPlainText())
    chat.send_button.click()
    wait(lambda: not chat.busy)
    assert ollama.hung_up.wait(2)  # Ollama se entera y deja de generar
    assert chat.results == [None]
    assert chat._messages[-1]["content"] == "Había una vez"


def test_quit_while_the_model_is_loading(chat, ollama):
    ollama.lines, ollama.hang = [], True
    ask(chat, "hola")
    wait(lambda: ollama.requests)
    chat.stop()  # no tiene que quedarse esperando


def test_failure_gives_the_message_back(chat, ollama):
    ollama.status, ollama.lines = 500, [{"error": "sin memoria"}]
    ask(chat, "un mensaje largo")
    wait(lambda: not chat.busy)
    assert chat.input.toPlainText() == "un mensaje largo"
    assert "sin memoria" in chat.status.text() and chat._messages == []


def test_model_text_is_never_interpreted(chat, ollama):
    hostile = '<img src="file://servidor/x.png"> ![a](file://servidor/x)'
    ollama.lines[:2] = [say(hostile)]
    ask(chat, "hola")
    wait(lambda: not chat.busy)
    assert hostile in chat.transcript.toPlainText()


def test_remembers_the_model(chat, app, ollama):
    chat.models.setCurrentIndex(1)
    chat.models.activated.emit(1)
    chat._settings.flush()
    assert load(default_path()).chat == Chat(modelo="viejo")
