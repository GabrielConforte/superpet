"""Modelos cargados en Ollama (/api/ps).

Ollama solo informa los tokens usados a quien hizo cada pedido, así que no están acá.
"""

from . import http
from .readings import OllamaModel, OllamaReading


def read_ollama(base_url: str) -> OllamaReading:
    try:
        data = http.get_json(base_url.rstrip("/") + "/api/ps")
    except http.ERRORS:
        return OllamaReading(error="Ollama no responde")
    try:
        models = tuple(
            OllamaModel(
                name=m["name"],
                size=m.get("size"),
                size_vram=m.get("size_vram"),
                context_length=m.get("context_length"),
            )
            for m in data["models"] or ()
        )
    except (KeyError, TypeError, AttributeError):
        return OllamaReading(error="respuesta inesperada: ¿esa dirección es la de Ollama?")
    return OllamaReading(models=models)
