"""Tests del adaptador del clasificador, sin salir a la red."""
import json
import math
from collections.abc import Callable

import httpx
import pytest

from coetus.shared.domain.token_usage import TokenUsage
from coetus.shared.infrastructure.llm_usage import estimated_usage
from coetus.tasks.application.exceptions import ClassifierUnavailableError
from coetus.tasks.infrastructure.adapters.llm_task_classifier import LlmTaskClassifier

Handler = Callable[[httpx.Request], httpx.Response]

BASE_URL = "https://api.test/v1"


def _classifier(handler: Handler) -> LlmTaskClassifier:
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
    )


def _content(tasks: list[dict]) -> str:
    """Serializa la respuesta del modelo."""
    return json.dumps({"tareas": tasks})


def _ok(tasks: list[dict]) -> Handler:
    """Handler que devuelve una respuesta válida del modelo."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": _content(tasks)}}]})

    return handler


def _content_handler(content: str) -> Handler:
    """Handler que devuelve el contenido indicado tal cual."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    return handler


def _usage_handler(content: str, usage: object, calls: list[httpx.Request]) -> Handler:
    """Handler que devuelve el contenido con el bloque `usage` indicado."""

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": content}}], "usage": usage},
        )

    return handler


def _sent_prompt(request: httpx.Request) -> str:
    """El prompt exacto que el adaptador manda al modelo (sistema y usuario)."""
    payload = json.loads(request.content)
    return payload["messages"][0]["content"] + payload["messages"][1]["content"]


# Cola real medida en producción (gemma-4-e4b): el modelo emite el JSON completo
# y después `]}` de sobra. `json.loads` fallaba con "Extra data" y el clasificador
# se caía con ClassifierUnavailableError.
MEASURED_EXTRA_DATA_ERROR = "Extra data"


def _measured_content() -> str:
    """El JSON real medido: las tareas válidas y, detrás, la cola `]}` de más."""
    return (
        "{\n"
        '  "tareas": [\n'
        "    {\n"
        '      "titulo": "Registro de usuario",\n'
        '      "perfil": {"hard": "astronaut", "medium": "planner", "soft": "symbolist"},\n'
        '      "criticidad": "must",\n'
        '      "confianza": 0.9\n'
        "    }\n"
        "  ]\n"
        "}\n"
        "  ]}"
    )


def _one_task(**overrides: object) -> dict:
    """Tarea tal y como la devuelve el modelo."""
    task = {
        "titulo": "Registro de usuario",
        "perfil": {"hard": "astronaut", "medium": "planner", "soft": "symbolist"},
        "criticidad": "Must",
        "confianza": 0.9,
    }
    task.update(overrides)
    return task


class TestLlmTaskClassifier:
    async def test_classifies_with_a_single_call(self) -> None:
        """El adaptador hace una única llamada por frase y traduce el JSON a tareas."""
        calls: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": _content([_one_task()])}}]},
            )

        classified = await _classifier(handler).classify("login con Google")

        assert len(calls) == 1
        assert calls[0].url.path == "/v1/chat/completions"
        assert len(classified) == 1
        assert classified[0].title == "Registro de usuario"
        assert (classified[0].hard, classified[0].medium, classified[0].soft) == (
            "astronaut",
            "planner",
            "symbolist",
        )

    async def test_normalizes_the_criticity(self) -> None:
        """La criticidad se normaliza a minúsculas para que valide el dominio."""
        classified = await _classifier(_ok([_one_task()])).classify("login")

        assert classified[0].criticity == "must"
        assert classified[0].confidence == 0.9

    async def test_sends_the_text_and_the_model_in_the_payload(self) -> None:
        """La petición lleva el modelo configurado y la frase del usuario."""
        payloads: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            payloads.append(json.loads(request.content))
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": _content([_one_task()])}}]},
            )

        await _classifier(handler).classify("monta el login")

        assert payloads[0]["model"] == "modelo-de-prueba"
        assert payloads[0]["messages"][-1]["content"] == "monta el login"

    async def test_accepts_several_tasks_in_one_call(self) -> None:
        """Una frase con dos tareas devuelve dos tareas clasificadas."""
        tasks = [
            _one_task(titulo="Login con Google"),
            _one_task(titulo="Recuperar contraseña", criticidad="should"),
        ]

        text = "login con Google y recuperar contraseña"

        classified = await _classifier(_ok(tasks)).classify(text)

        assert [item.title for item in classified] == [
            "Login con Google",
            "Recuperar contraseña",
        ]
        assert classified[1].criticity == "should"

    async def test_accepts_json_wrapped_in_a_code_fence(self) -> None:
        """Algunos modelos envuelven el JSON en vallas markdown."""

        def handler(request: httpx.Request) -> httpx.Response:
            content = f"```json\n{_content([_one_task()])}\n```"
            return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

        classified = await _classifier(handler).classify("login")

        assert classified[0].hard == "astronaut"

    async def test_http_error_is_reported_as_classifier_unavailable(self) -> None:
        """Un error HTTP del modelo se traduce a ClassifierUnavailableError."""

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(500, json={"error": "boom"})

        with pytest.raises(ClassifierUnavailableError):
            await _classifier(handler).classify("login")

    async def test_timeout_is_reported_as_classifier_unavailable(self) -> None:
        """Un timeout se traduce a ClassifierUnavailableError."""

        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectTimeout("timeout")

        with pytest.raises(ClassifierUnavailableError):
            await _classifier(handler).classify("login")

    async def test_content_that_is_not_json_is_reported_as_classifier_unavailable(self) -> None:
        """Si el modelo no devuelve JSON, el error es de clasificador."""

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"choices": [{"message": {"content": "lo siento"}}]})

        with pytest.raises(ClassifierUnavailableError):
            await _classifier(handler).classify("login")

    async def test_missing_fields_are_reported_as_classifier_unavailable(self) -> None:
        """Si falta el perfil o la criticidad, el error es de clasificador."""

        def handler(request: httpx.Request) -> httpx.Response:
            content = _content([{"titulo": "sin perfil"}])
            return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

        with pytest.raises(ClassifierUnavailableError):
            await _classifier(handler).classify("login")


class TestLlmTaskClassifierTolerantParsing:
    async def test_a_json_with_extra_closing_brackets_is_parsed(self) -> None:
        """La cola medida (`]}` de más) ya no pierde la clasificación: se coge el primer JSON."""
        classified = await _classifier(_content_handler(_measured_content())).classify("login")

        assert [item.title for item in classified] == ["Registro de usuario"]
        assert classified[0].criticity == "must"
        assert classified[0].confidence == 0.9

    def test_the_measured_tail_is_what_broke_json_loads(self) -> None:
        """Evidencia del bug: esa misma cola rompía `json.loads` con 'Extra data'."""
        with pytest.raises(json.JSONDecodeError) as exc_info:
            json.loads(_measured_content())

        assert MEASURED_EXTRA_DATA_ERROR in str(exc_info.value)

    async def test_a_json_with_trailing_text_is_parsed(self) -> None:
        """Un JSON válido con una frase detrás también se parsea."""
        content = f"{_content([_one_task()])}\n\nEspero que te sirva."

        classified = await _classifier(_content_handler(content)).classify("login")

        assert [item.title for item in classified] == ["Registro de usuario"]

    async def test_a_truncated_json_is_reported_without_inventing_tasks(self) -> None:
        """Un JSON inválido de verdad sigue dando error y no inventa ninguna tarea."""
        truncated = '{"tareas": [{"titulo": "Login"'

        with pytest.raises(ClassifierUnavailableError):
            await _classifier(_content_handler(truncated)).classify("login")


class TestLlmTaskClassifierErrorMessages:
    async def test_a_timeout_without_a_message_reports_its_type(self) -> None:
        """Un timeout sin mensaje se traduce en ClassifierUnavailableError con su tipo (R11)."""

        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("")

        with pytest.raises(ClassifierUnavailableError) as exc_info:
            await _classifier(handler).classify("login")

        assert str(exc_info.value).strip()
        assert "ReadTimeout" in str(exc_info.value)

    async def test_a_failure_with_a_message_keeps_it(self) -> None:
        """Con mensaje, el error del clasificador conserva ese mensaje (R12)."""

        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("sin red")

        with pytest.raises(ClassifierUnavailableError) as exc_info:
            await _classifier(handler).classify("login")

        assert str(exc_info.value) == "sin red"

    async def test_an_http_status_failure_keeps_a_non_empty_message(self) -> None:
        """Un 500 se traduce en un motivo no vacío con el código de estado."""

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(500, json={"error": "boom"})

        with pytest.raises(ClassifierUnavailableError) as exc_info:
            await _classifier(handler).classify("login")

        assert str(exc_info.value).strip()


class TestLlmTaskClassifierUsage:
    async def test_each_task_of_the_batch_carries_the_usage_the_provider_reports(self) -> None:
        """Con bloque `usage`, cada tarea del lote lleva los tokens de la llamada."""
        calls: list[httpx.Request] = []
        content = _content([_one_task(), _one_task(titulo="Otra")])
        classifier = _classifier(
            _usage_handler(content, {"prompt_tokens": 1200, "completion_tokens": 300}, calls)
        )

        classified = await classifier.classify("login")

        assert [item.usage for item in classified] == [
            TokenUsage(input_tokens=1200, output_tokens=300),
            TokenUsage(input_tokens=1200, output_tokens=300),
        ]
        assert len(calls) == 1

    async def test_estimates_the_usage_when_the_provider_does_not_report_it(self) -> None:
        """Sin bloque `usage`, el lote lleva el uso estimado del prompt y de la respuesta."""
        calls: list[httpx.Request] = []
        content = _content([_one_task()])

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

        classified = await _classifier(handler).classify("login con Google")

        expected = estimated_usage(_sent_prompt(calls[0]), content)
        assert classified[0].usage == expected
        assert classified[0].usage.input_tokens > 0
        assert classified[0].usage.output_tokens > 0
        assert classified[0].usage.output_tokens == math.ceil(len(content) / 3)

    @pytest.mark.parametrize(
        "usage",
        [
            {"prompt_tokens": "muchos", "completion_tokens": 300},
            {"completion_tokens": 300},
            {"prompt_tokens": 1.5, "completion_tokens": 300},
        ],
    )
    async def test_estimates_when_the_usage_values_are_invalid(self, usage: dict) -> None:
        """Un bloque `usage` incompleto o inválido se estima."""
        calls: list[httpx.Request] = []
        content = _content([_one_task()])
        classifier = _classifier(_usage_handler(content, usage, calls))

        classified = await classifier.classify("login")

        assert classified[0].usage == estimated_usage(_sent_prompt(calls[0]), content)

    async def test_the_parsing_and_the_port_contract_do_not_change(self) -> None:
        """El uso no toca el parseo: las vallas se siguen tolerando y el lote sigue igual."""
        content = f"```json\n{_content([_one_task()])}\n```"
        calls: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

        classified = await _classifier(handler).classify("login")

        assert [item.title for item in classified] == ["Registro de usuario"]
        assert classified[0].usage == estimated_usage(_sent_prompt(calls[0]), content)
        assert len(calls) == 1
