"""Tests de la cabecera Authorization del clasificador, sin salir a la red."""
import json
from collections.abc import Callable

import h11
import httpx

from coetus.tasks.infrastructure.adapters.llm_task_classifier import LlmTaskClassifier

Handler = Callable[[httpx.Request], httpx.Response]

BASE_URL = "https://api.test/v1"

ONE_TASK = {
    "titulo": "Registro de usuario",
    "perfil": {"hard": "astronaut", "medium": "planner", "soft": "symbolist"},
    "criticidad": "must",
    "confianza": 0.9,
}


def _recording_handler(requests: list[httpx.Request]) -> Handler:
    """Handler que registra la petición y responde con una tarea."""

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        content = json.dumps({"tareas": [ONE_TASK]})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    return handler


def _classifier(handler: Handler, api_key: str) -> LlmTaskClassifier:
    """Construye el adaptador con un transporte que no usa red real."""
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url=BASE_URL,
    )
    return LlmTaskClassifier(
        base_url=BASE_URL,
        api_key=api_key,
        model="modelo-de-prueba",
        timeout_seconds=5,
        client=client,
    )


def _h11_accepts(request: httpx.Request) -> bool:
    """Indica si h11 acepta la petición como mensaje HTTP válido."""
    connection = h11.Connection(h11.CLIENT)
    headers = [(name.decode(), value.decode()) for name, value in request.headers.raw]
    try:
        connection.send(
            h11.Request(
                method=request.method,
                target=request.url.raw_path.decode(),
                headers=headers,
            )
        )
    except h11.LocalProtocolError:
        return False
    return True


class TestAuthorizationHeader:
    async def test_omits_the_header_without_api_key(self) -> None:
        """Sin clave de API no se envía la cabecera Authorization."""
        requests: list[httpx.Request] = []

        await _classifier(_recording_handler(requests), api_key="").classify("login")

        assert "authorization" not in requests[0].headers

    async def test_sends_the_bearer_header_with_api_key(self) -> None:
        """Con clave de API se envía Authorization: Bearer <clave>."""
        requests: list[httpx.Request] = []

        await _classifier(_recording_handler(requests), api_key="sk-abc").classify("login")

        assert requests[0].headers["authorization"] == "Bearer sk-abc"


class TestH11Guard:
    def test_h11_rejects_a_bearer_header_without_key(self) -> None:
        """El guard tiene sentido: h11 rechaza 'Bearer ' (espacio final, sin clave)."""
        request = httpx.Request(
            "POST", f"{BASE_URL}/chat/completions", headers={"Authorization": "Bearer "}
        )

        assert _h11_accepts(request) is False

    async def test_the_request_without_api_key_is_a_valid_h11_message(self) -> None:
        """La petición real del adaptador sin clave pasa el transporte de h11."""
        requests: list[httpx.Request] = []

        await _classifier(_recording_handler(requests), api_key="").classify("login")

        assert _h11_accepts(requests[0]) is True

    async def test_the_request_with_api_key_is_a_valid_h11_message(self) -> None:
        """La petición real del adaptador con clave también pasa el transporte de h11."""
        requests: list[httpx.Request] = []

        await _classifier(_recording_handler(requests), api_key="sk-abc").classify("login")

        assert _h11_accepts(requests[0]) is True
