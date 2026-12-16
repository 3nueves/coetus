"""Tests del parseo de la respuesta del modelo con y sin vallas markdown."""
import json
from collections.abc import Callable

import httpx
import pytest

from coetus.tasks.infrastructure.adapters.llm_task_classifier import LlmTaskClassifier

Handler = Callable[[httpx.Request], httpx.Response]

BASE_URL = "https://api.test/v1"

MODES = ["json_schema", "json_object", "text", "none"]

TASKS = [
    {
        "titulo": "Registro de usuario",
        "perfil": {"hard": "astronaut", "medium": "planner", "soft": "symbolist"},
        "criticidad": "must",
        "confianza": 0.9,
    },
    {
        "titulo": "Recuperar contraseña",
        "perfil": {"hard": "planner", "medium": "symbolist", "soft": "creative"},
        "criticidad": "should",
        "confianza": 0.7,
    },
]


def _content() -> str:
    """JSON que devuelve el modelo dentro del mensaje."""
    return json.dumps({"tareas": TASKS})


def _classifier(content: str, response_format: str) -> LlmTaskClassifier:
    """Construye el adaptador con un transporte que devuelve el contenido indicado."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url=BASE_URL,
    )
    return LlmTaskClassifier(
        base_url=BASE_URL,
        api_key="clave-de-prueba",
        model="modelo-de-prueba",
        timeout_seconds=5,
        response_format=response_format,
        client=client,
    )


class TestResponseFences:
    @pytest.mark.parametrize("response_format", MODES)
    async def test_fenced_and_plain_json_are_parsed_the_same(self, response_format: str) -> None:
        """En los cuatro modos, el JSON con vallas y sin vallas da las mismas tareas."""
        plain = await _classifier(_content(), response_format).classify("login y contraseña")
        fenced = await _classifier(
            f"```json\n{_content()}\n```", response_format
        ).classify("login y contraseña")

        parsed = [
            (task.title, task.hard, task.medium, task.soft, task.criticity, task.confidence)
            for task in plain
        ]
        assert parsed == [
            (task.title, task.hard, task.medium, task.soft, task.criticity, task.confidence)
            for task in fenced
        ]
        assert [task.title for task in plain] == [
            "Registro de usuario",
            "Recuperar contraseña",
        ]
        assert plain[1].criticity == "should"

    @pytest.mark.parametrize("response_format", MODES)
    async def test_plain_json_is_parsed_in_every_mode(self, response_format: str) -> None:
        """En los cuatro modos, el JSON sin vallas se parsea a las tareas esperadas."""
        classified = await _classifier(_content(), response_format).classify("login")

        assert len(classified) == 2
        assert (classified[0].hard, classified[0].medium, classified[0].soft) == (
            "astronaut",
            "planner",
            "symbolist",
        )
