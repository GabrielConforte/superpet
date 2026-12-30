import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

import superpet
from superpet.offline import is_local


@pytest.mark.parametrize("host", ["127.0.0.1", "127.9.9.9", "localhost", "::1", b"127.0.0.1", None])
def test_local(host):
    assert is_local(host)


@pytest.mark.parametrize(
    "host", ["example.com", "192.168.0.5", "0.0.0.0", "8.8.8.8", "::", "localhost.example.com", ""]
)
def test_not_local(host):
    assert not is_local(host)


# En otro proceso, porque el bloqueo no se puede quitar. 192.0.2.1 es una dirección reservada para
# ejemplos: si el bloqueo fallara, no molestaría a nadie.
SCRIPT = """
import socket, sys
from superpet import offline
from superpet.sensors import http
offline.block_internet()
def blocked(action):
    try:
        action()
    except OSError as e:
        e = getattr(e, "reason", e)
        return isinstance(e, offline.BlockedConnection)
    return False
url = sys.argv[1]
assert http.get_json(url + "/ok") == {}
assert blocked(lambda: http.get_json(url + "/redirect"))
assert blocked(lambda: http.get_json("http://example.com"))
assert blocked(lambda: socket.create_connection(("192.0.2.1", 80), timeout=1))
assert blocked(lambda: socket.gethostbyname("example.com"))
udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
assert blocked(lambda: udp.sendto(b"x", ("192.0.2.1", 53)))
print("todo bloqueado")
"""


def test_only_this_pc_is_reachable():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(302 if self.path == "/redirect" else 200)
            self.send_header("Location", "http://192.0.2.1/")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        result = subprocess.run(
            [sys.executable, "-c", SCRIPT, f"http://127.0.0.1:{server.server_port}"],
            cwd=Path(superpet.__file__).parents[1],
            capture_output=True,
            text=True,
            timeout=30,
        )
        server.shutdown()
    assert result.stdout.strip() == "todo bloqueado", result.stderr


def test_the_program_turns_the_block_on(monkeypatch, tmp_path):
    from superpet import __main__

    calls = []
    monkeypatch.setattr(__main__.offline, "block_internet", lambda: calls.append(1))
    config = tmp_path / "config.toml"
    config.write_text("[mal]", encoding="utf-8")
    assert __main__.main(["--config", str(config)]) == 2 and calls == [1]
