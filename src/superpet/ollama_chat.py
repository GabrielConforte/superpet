"""Cliente de chat de Ollama, con la respuesta en partes a medida que se genera."""

import http.client
import json
import socket
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from urllib.parse import urlsplit

from .sensors import http as local_http

CONNECT_TIMEOUT = 5


class ChatError(Exception):
    """El pedido falló; el mensaje es para mostrar al usuario."""


@dataclass(frozen=True)
class Piece:
    text: str = ""
    thinking: bool = False  # razonamiento interno: no forma parte de la respuesta


@dataclass(frozen=True)
class ChatStats:
    cut_off: bool  # se cortó por llegar al límite de salida o de contexto
    prompt_tokens: int | None = None
    answer_tokens: int | None = None
    tokens_per_second: float | None = None

    @property
    def context_tokens(self) -> int | None:
        if self.prompt_tokens is None or self.answer_tokens is None:
            return None
        return self.prompt_tokens + self.answer_tokens


def list_models(base_url: str) -> list[str]:
    """Los modelos con los que se puede conversar sin salir de esta PC."""
    try:
        data = local_http.get_json(base_url.rstrip("/") + "/api/tags", timeout=CONNECT_TIMEOUT)
        return [
            model["name"]
            for model in data["models"] or ()
            # Los modelos de embeddings no conversan. Las versiones viejas no traen el dato.
            if "completion" in (model.get("capabilities") or ["completion"])
            # Los "en la nube" figuran como locales, pero Ollama les manda el texto por internet.
            and not (model.get("remote_host") or model.get("remote_model"))
        ]
    except local_http.ERRORS as e:
        raise ChatError("Ollama no responde. ¿Está abierto?") from e
    except (KeyError, TypeError, AttributeError) as e:
        raise ChatError("Respuesta inesperada de Ollama") from e


class ChatRequest:
    """Un pedido. `stream()` bloquea; `cancel()` se puede llamar desde otro hilo."""

    def __init__(
        self,
        base_url: str,
        model: str,
        messages: list[dict],
        max_tokens: int = 0,
        options: dict | None = None,
        think: bool | None = None,  # None: lo que haga el modelo por su cuenta
    ):
        self._url = urlsplit(base_url)
        body = {"model": model, "messages": messages, "stream": True}
        options = dict(options or {})
        if max_tokens:
            options["num_predict"] = max_tokens
        if options:
            body["options"] = options
        if think is not None:
            body["think"] = think
        self._body = json.dumps(body).encode()
        self._lock = threading.Lock()
        self._socket: socket.socket | None = None
        self.cancelled = False

    def cancel(self) -> None:
        """Corta la conexión; Ollama deja de generar al notarlo."""
        with self._lock:
            self.cancelled = True
            if self._socket is not None:
                try:
                    # shutdown y no close: destraba la lectura que espera en el otro hilo.
                    self._socket.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def stream(self) -> Iterator[Piece | ChatStats]:
        """Entrega las partes y, al final, un ChatStats. Si se cancela, termina sin él."""
        secure = self._url.scheme == "https"
        connection_type = http.client.HTTPSConnection if secure else http.client.HTTPConnection
        connection = connection_type(
            self._url.hostname, self._url.port, timeout=CONNECT_TIMEOUT
        )
        try:
            connection.connect()
            with self._lock:
                if self.cancelled:
                    return
                self._socket = connection.sock
            # Sin límite para la respuesta: cargar un modelo grande puede llevar minutos.
            connection.sock.settimeout(None)
            path = self._url.path.rstrip("/") + "/api/chat"
            connection.request("POST", path, self._body, {"Content-Type": "application/json"})
            response = connection.getresponse()
            if response.status != 200:
                raise ChatError(_error_text(response.read()) or f"Ollama: error {response.status}")
            for line in response:
                if self.cancelled:
                    return
                if not line.strip():
                    continue
                item = _parse(json.loads(line))
                yield item
                if isinstance(item, ChatStats):
                    return
            if not self.cancelled:
                raise ChatError("Ollama cortó la conexión antes de terminar")
        except (OSError, http.client.HTTPException, ValueError) as e:
            if self.cancelled:
                return
            if self._socket is None:
                raise ChatError("Ollama no responde. ¿Está abierto?") from e
            raise ChatError("Se perdió la conexión con Ollama") from e
        finally:
            with self._lock:
                self._socket = None
                connection.close()


def _parse(data) -> Piece | ChatStats:
    try:
        if data.get("error"):
            raise ChatError(f"Ollama: {data['error']}")
        if data.get("done"):
            answer, nanoseconds = data.get("eval_count"), data.get("eval_duration")
            return ChatStats(
                cut_off=data.get("done_reason") == "length",
                prompt_tokens=data.get("prompt_eval_count"),
                answer_tokens=answer,
                tokens_per_second=answer / nanoseconds * 1e9 if answer and nanoseconds else None,
            )
        message = data["message"]
        if message.get("content"):
            return Piece(message["content"])
        return Piece(message.get("thinking") or "", thinking=True)
    except (KeyError, TypeError, AttributeError) as e:
        raise ChatError("Respuesta inesperada de Ollama") from e


def _error_text(body: bytes) -> str:
    try:
        error = json.loads(body)["error"]
    except (ValueError, KeyError, TypeError):
        return ""
    return f"Ollama: {error}"
