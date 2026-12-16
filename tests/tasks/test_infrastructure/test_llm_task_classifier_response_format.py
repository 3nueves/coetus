"""Tests del `response_format` configurable del clasificador, sin salir a la red."""
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from coetus.agents.domain.value_objects.archetype import VALID_ARCHETYPES
from coetus.tasks.application.exceptions import ClassifierUnavailableError
from coetus.tasks.domain.value_objects.criticity import VALID_CRITICITIES
from coetus.tasks.infrastructure.adapters.llm_task_classifier import (
    RESPONSE_SCHEMA_NAME,
    LlmTaskClassifier,
)

Handler = Callable[[httpx.Request], httpx.Response]

BASE_URL = "https://api.test/v1"

ONE_TASK: dict[str, Any] = {
    "titulo": "Registro de usuario",
    "perfil": {"hard": "astronaut", "medium": "planner", "soft": "symbolist"},
    "criticidad": "must",
    "confianza": 0.9,
}

LM_STUDIO_REJECTION = {"error": "'response_format.type' must be 'json_schema' or 'text'"}


def _classifier(handler: Handler, **overrides: Any) -> LlmTaskClassifier:
    """Construye el adaptador con un transporte que no usa red real."""
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url=BASE_URL,
    )
    return LlmTaskClassifier(
        base_url=BASE_URL,
        api_key="clave-de-prueba",
        model="modelo-de-prueba",
        timeout_seconds=5,
        client=client,
        **overrides,
    )


def _recording_handler(payloads: list[dict], calls: list[httpx.Request]) -> Handler:
    """Handler que registra el payload de cada petición y responde con una tarea."""

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        payloads.append(json.loads(request.content))
        content = json.dumps({"tareas": [ONE_TASK]})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    return handler


def _schema_properties(response_format: dict) -> dict:
    """Propiedades del esquema de tareas enviado en el payload."""
    return response_format["json_schema"]["schema"]["properties"]["tareas"]["items"]["properties"]


class TestResponseFormatPayload:
    async def test_json_schema_sends_the_tasks_schema(self) -> None:
        """Con json_schema el payload lleva el esquema de tareas, no un json_object."""
        payloads: list[dict] = []
        calls: list[httpx.Request] = []

        await _classifier(
            _recording_handler(payloads, calls), response_format="json_schema"
        ).classify("login")

        response_format = payloads[0]["response_format"]
        assert response_format["type"] == "json_schema"
        assert response_format["json_schema"]["name"] == RESPONSE_SCHEMA_NAME
        properties = _schema_properties(response_format)
        assert "titulo" in properties
        assert set(properties["perfil"]["properties"]) == {"hard", "medium", "soft"}
        assert "criticidad" in properties
        assert "confianza" in properties
        assert "json_object" not in json.dumps(response_format)

    async def test_json_schema_enumerates_the_domain_values(self) -> None:
        """Los enum del esquema salen de los arquetipos y criticidades del dominio."""
        payloads: list[dict] = []
        calls: list[httpx.Request] = []

        await _classifier(
            _recording_handler(payloads, calls), response_format="json_schema"
        ).classify("login")

        properties = _schema_properties(payloads[0]["response_format"])
        assert set(properties["perfil"]["properties"]["hard"]["enum"]) == set(VALID_ARCHETYPES)
        assert set(properties["criticidad"]["enum"]) == set(VALID_CRITICITIES)

    async def test_json_object_sends_the_plain_format(self) -> None:
        """Con json_object el payload lleva ese formato y ningún esquema."""
        payloads: list[dict] = []
        calls: list[httpx.Request] = []

        await _classifier(
            _recording_handler(payloads, calls), response_format="json_object"
        ).classify("login")

        assert payloads[0]["response_format"] == {"type": "json_object"}
        assert "json_schema" not in json.dumps(payloads[0])

    @pytest.mark.parametrize("response_format", ["text", "none"])
    async def test_text_and_none_do_not_send_the_field(self, response_format: str) -> None:
        """Con text y con none el payload no incluye la clave response_format."""
        payloads: list[dict] = []
        calls: list[httpx.Request] = []

        await _classifier(
            _recording_handler(payloads, calls), response_format=response_format
        ).classify("login")

        assert "response_format" not in payloads[0]

    async def test_default_format_is_json_schema(self) -> None:
        """Sin response_format explícito, el adaptador usa json_schema."""
        payloads: list[dict] = []
        calls: list[httpx.Request] = []

        await _classifier(_recording_handler(payloads, calls)).classify("login")

        assert payloads[0]["response_format"]["type"] == "json_schema"

    async def test_unknown_format_fails_when_building_the_classifier(self) -> None:
        """Un valor no admitido falla al construir el adaptador, sin llamar al modelo."""
        calls: list[httpx.Request] = []

        with pytest.raises(ValueError) as error:
            _classifier(_recording_handler([], calls), response_format="yaml")

        message = str(error.value)
        assert "yaml" in message
        for admitted in ("json_schema", "json_object", "text", "none"):
            assert admitted in message
        assert calls == []

    async def test_http_400_is_reported_without_returning_tasks(self) -> None:
        """El 400 de LM Studio con json_object se traduce en error y en ninguna tarea."""
        payloads: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            payloads.append(json.loads(request.content))
            return httpx.Response(400, json=LM_STUDIO_REJECTION)

        classified: list | None = None
        with pytest.raises(ClassifierUnavailableError):
            classified = await _classifier(
                handler, response_format="json_object"
            ).classify("login")

        assert payloads[0]["response_format"] == {"type": "json_object"}
        assert classified is None
