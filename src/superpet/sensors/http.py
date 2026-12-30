"""GET de JSON a servicios locales."""

import http.client
import json
import urllib.request

# Sin proxy: el del sistema podría interceptar consultas que son a esta misma PC.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

# Lo que puede fallar en get_json: conexión, protocolo o JSON inválido.
ERRORS = (OSError, http.client.HTTPException, ValueError)


def get_json(url: str, timeout: float = 1.5):
    with _opener.open(url, timeout=timeout) as response:
        return json.load(response)
