"""Tests del adaptador del agente, con un transporte falso y sin salir a la red."""
import json
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

from coetus.execution.application.exceptions import AgentRunError
from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.services.agent_context_builder import build_agent_context
from coetus.execution.domain.value_objects.agent_context import AgentContext
from coetus.execution.domain.value_objects.artifact_status import (
    FREE_STATUS,
    ArtifactStatus,
)
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import (
    PENDING_UNIT_STATUS,
    UnitStatus,
)
from coetus.execution.infrastructure.adapters.llm_agent_runner import (
    RESPONSE_SCHEMA_NAME,
    LlmAgentRunner,
)
from coetus.shared.domain.token_usage import TokenUsage
from coetus.shared.infrastructure.llm_usage import estimated_usage

Handler = Callable[[httpx.Request], httpx.Response]

BASE_URL = "https://api.test/v1"
WORKSPACE = "demo"
MODES = ["json_schema", "json_object", "text", "none"]


def _unit(unit_id: str, artifacts: list[str] | None = None) -> Unit:
    """Construye una unidad con sus artefactos y su criterio."""
    paths = artifacts if artifacts is not None else [f"src/{unit_id}.py"]
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id=f"a-{unit_id}",
        artifacts=[
            Artifact(path=path, unit_id=unit_id, status=ArtifactStatus(FREE_STATUS))
            for path in paths
        ],
        depends_on=[],
        criterion=f"criterio de {unit_id}",
        status=UnitStatus(PENDING_UNIT_STATUS),
    )


def _context(
    unit_id: str = "u1",
    artifacts: list[str] | None = None,
    previous_error: str | None = None,
    interface_artifact: str = "",
) -> AgentContext:
    """Contexto cerrado de una unidad, con la interfaz que toca."""
    return build_agent_context(
        _unit(unit_id, artifacts),
        [
            InterfaceDeclaration(
                signature="saluda(nombre)",
                produces="u1",
                consumes="u2",
                artifact=interface_artifact,
            )
        ],
        previous_error=previous_error,
    )


def _files(*pairs: tuple[str, str]) -> str:
    """JSON de ficheros, tal y como lo devuelve el modelo."""
    return json.dumps(
        {"ficheros": [{"path": path, "contenido": content} for path, content in pairs]}
    )


# Cola real medida en producción (gemma-4-e4b): cuando el contenido es largo el
# modelo emite el JSON completo y después `]}` de sobra. `json.loads` fallaba con
# este mensaje y la unidad se perdía ("respuesta inválida del agente").
MEASURED_EXTRA_DATA_ERROR = "Extra data: line 9 column 3"


def _measured_response(path: str = "src/u1.py", content: str = "uno") -> str:
    """El JSON real medido: los ficheros válidos y, detrás, la cola `]}` de más."""
    return (
        "{\n"
        '  "ficheros": [\n'
        "    {\n"
        f'      "path": "{path}",\n'
        f'      "contenido": "{content}"\n'
        "    }\n"
        "  ]\n"
        "}\n"
        "  ]}"
    )


def _runner(
    workspace_root: Path,
    handler: Handler,
    **overrides: Any,
) -> LlmAgentRunner:
    """Construye el adaptador con un transporte que no usa red real."""
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url=BASE_URL)
    arguments: dict[str, Any] = {
        "base_url": BASE_URL,
        "api_key": "clave-de-prueba",
        "model": "modelo-de-prueba",
        "workspace_root": str(workspace_root),
        "timeout_seconds": 5,
        "client": client,
    }
    arguments.update(overrides)
    return LlmAgentRunner(**arguments)


def _content_handler(content: str, calls: list[httpx.Request] | None = None) -> Handler:
    """Handler que devuelve el contenido indicado y apunta la petición."""

    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    return handler


def _usage_handler(
    content: str,
    usage: object,
    calls: list[httpx.Request] | None = None,
) -> Handler:
    """Handler que devuelve el contenido con el bloque `usage` indicado."""

    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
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


class TestLlmAgentRunnerWrites:
    async def test_writes_the_files_of_the_unit_under_the_workspace(self, tmp_path: Path) -> None:
        """Los ficheros se escriben en `workspace_root / workspace` en UTF-8."""
        calls: list[httpx.Request] = []
        runner = _runner(
            tmp_path,
            _content_handler(_files(("src/u1.py", "print('hola')\n")), calls),
        )

        result = await runner.run(_context(), WORKSPACE)

        assert len(calls) == 1
        assert result.written_paths == ["src/u1.py"]
        written = tmp_path / WORKSPACE / "src" / "u1.py"
        assert written.read_text(encoding="utf-8") == "print('hola')\n"

    async def test_makes_exactly_one_request_per_unit(self, tmp_path: Path) -> None:
        """Una unidad es una sola llamada al modelo."""
        calls: list[httpx.Request] = []
        artifacts = ["src/u1.py", "tests/test_u1.py"]
        runner = _runner(
            tmp_path,
            _content_handler(_files(("src/u1.py", "uno"), ("tests/test_u1.py", "dos")), calls),
        )

        result = await runner.run(_context(artifacts=artifacts), WORKSPACE)

        assert len(calls) == 1
        assert result.written_paths == ["src/u1.py", "tests/test_u1.py"]

    async def test_the_request_carries_only_the_context_of_that_unit(self, tmp_path: Path) -> None:
        """El cuerpo lleva los artefactos y las interfaces de la unidad, y nada de las demás."""
        calls: list[httpx.Request] = []
        runner = _runner(tmp_path, _content_handler(_files(("src/u1.py", "uno")), calls))

        await runner.run(_context(), WORKSPACE)

        payload = json.loads(calls[0].content)
        body = json.dumps(payload)
        assert payload["temperature"] == 0
        assert "src/u1.py" in body
        assert "criterio de u1" in body
        assert "saluda(nombre)" in body
        assert "src/u2.py" not in body
        assert "unidad u2" not in body

    @pytest.mark.parametrize("response_format", MODES)
    async def test_parses_the_json_with_and_without_fences(
        self,
        tmp_path: Path,
        response_format: str,
    ) -> None:
        """En los cuatro modos, el JSON con vallas y sin vallas se escribe igual."""
        content = _files(("src/u1.py", "uno"))
        plain = _runner(
            tmp_path,
            _content_handler(content),
            response_format=response_format,
        )
        fenced = _runner(
            tmp_path,
            _content_handler(f"```json\n{content}\n```"),
            response_format=response_format,
        )

        plain_result = await plain.run(_context(), WORKSPACE)
        fenced_result = await fenced.run(_context(), WORKSPACE)

        assert plain_result.written_paths == fenced_result.written_paths == ["src/u1.py"]


class TestLlmAgentRunnerTolerantParsing:
    async def test_a_json_with_extra_closing_brackets_is_parsed(self, tmp_path: Path) -> None:
        """La cola medida (`]}` de más) ya no pierde la unidad: se coge el primer JSON."""
        runner = _runner(tmp_path, _content_handler(_measured_response()))

        result = await runner.run(_context(), WORKSPACE)

        assert result.written_paths == ["src/u1.py"]
        written = tmp_path / WORKSPACE / "src" / "u1.py"
        assert written.read_text(encoding="utf-8") == "uno"

    def test_the_measured_tail_is_what_broke_json_loads(self) -> None:
        """Evidencia del bug: esa misma cola rompía `json.loads` con 'Extra data'."""
        with pytest.raises(json.JSONDecodeError) as exc_info:
            json.loads(_measured_response())

        assert MEASURED_EXTRA_DATA_ERROR in str(exc_info.value)

    async def test_a_json_with_trailing_text_is_parsed(self, tmp_path: Path) -> None:
        """Un JSON válido con una frase detrás también se parsea."""
        content = f"{_files(('src/u1.py', 'uno'))}\n\nEspero que te sirva."
        runner = _runner(tmp_path, _content_handler(content))

        result = await runner.run(_context(), WORKSPACE)

        assert result.written_paths == ["src/u1.py"]
        written = tmp_path / WORKSPACE / "src" / "u1.py"
        assert written.read_text(encoding="utf-8") == "uno"

    async def test_a_truncated_json_is_reported_without_writing(self, tmp_path: Path) -> None:
        """Un JSON inválido de verdad sigue dando error y no inventa ningún fichero."""
        truncated = '{"ficheros": [{"path": "src/u1.py", "contenido": "uno"'
        runner = _runner(tmp_path, _content_handler(truncated))

        with pytest.raises(AgentRunError):
            await runner.run(_context(), WORKSPACE)

        assert not (tmp_path / WORKSPACE).exists()


class TestLlmAgentRunnerOwnership:
    async def test_a_foreign_file_writes_nothing(self, tmp_path: Path) -> None:
        """Si la respuesta trae un fichero ajeno, no se escribe ninguno."""
        runner = _runner(
            tmp_path,
            _content_handler(_files(("src/u1.py", "mío"), ("src/u2.py", "ajeno"))),
        )

        with pytest.raises(AgentRunError) as exc_info:
            await runner.run(_context(), WORKSPACE)

        assert "src/u2.py" in str(exc_info.value)
        assert not (tmp_path / WORKSPACE).exists()

    async def test_a_path_that_escapes_writes_nothing(self, tmp_path: Path) -> None:
        """Una ruta que sale del workspace no escribe ningún fichero."""
        escaping = "../../fuera.py"
        runner = _runner(
            tmp_path,
            _content_handler(_files(("src/u1.py", "mío"), (escaping, "fuera"))),
        )

        with pytest.raises(AgentRunError) as exc_info:
            await runner.run(_context(artifacts=["src/u1.py", escaping]), WORKSPACE)

        assert "fuera.py" in str(exc_info.value)
        assert not (tmp_path / WORKSPACE).exists()

    async def test_an_absolute_path_writes_nothing(self, tmp_path: Path) -> None:
        """Una ruta absoluta no escribe ningún fichero."""
        absolute = "/tmp/fuera.py"
        runner = _runner(tmp_path, _content_handler(_files((absolute, "fuera"))))

        with pytest.raises(AgentRunError):
            await runner.run(_context(artifacts=[absolute]), WORKSPACE)

        assert not (tmp_path / WORKSPACE).exists()


class TestLlmAgentRunnerFailures:
    async def test_an_http_failure_is_reported_without_writing(self, tmp_path: Path) -> None:
        """Un fallo HTTP se traduce en AgentRunError y no deja ningún fichero."""

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(400, json={"error": "modelo no disponible"})

        runner = _runner(tmp_path, handler)

        with pytest.raises(AgentRunError):
            await runner.run(_context(), WORKSPACE)

        assert not (tmp_path / WORKSPACE).exists()

    async def test_a_broken_response_is_reported_without_writing(self, tmp_path: Path) -> None:
        """Una respuesta sin el JSON esperado se traduce en AgentRunError."""
        runner = _runner(tmp_path, _content_handler("esto no es JSON"))

        with pytest.raises(AgentRunError):
            await runner.run(_context(), WORKSPACE)

        assert not (tmp_path / WORKSPACE).exists()

    async def test_a_network_error_is_reported(self, tmp_path: Path) -> None:
        """Un fallo de red se traduce en AgentRunError."""

        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("sin red", request=request)

        runner = _runner(tmp_path, handler)

        with pytest.raises(AgentRunError):
            await runner.run(_context(), WORKSPACE)


class TestLlmAgentRunnerInterfaceArtifact:
    async def test_the_request_carries_the_artifact_of_each_interface(self, tmp_path: Path) -> None:
        """El cuerpo lleva el artefacto de cada interfaz: de ahí importa el agente (R7)."""
        calls: list[httpx.Request] = []
        runner = _runner(tmp_path, _content_handler(_files(("src/u1.py", "uno")), calls))

        await runner.run(_context(interface_artifact="src/u1.py"), WORKSPACE)

        payload = json.loads(calls[0].content)
        sent = json.loads(payload["messages"][1]["content"])
        assert sent["interfaces"] == [
            {
                "firma": "saluda(nombre)",
                "produce": "u1",
                "consume": "u2",
                "artefacto": "src/u1.py",
            }
        ]
        assert len(calls) == 1

    async def test_an_interface_without_an_artifact_sends_an_empty_one(
        self, tmp_path: Path
    ) -> None:
        """Una interfaz sin artefacto declarado viaja con la cadena vacía."""
        calls: list[httpx.Request] = []
        runner = _runner(tmp_path, _content_handler(_files(("src/u1.py", "uno")), calls))

        await runner.run(_context(), WORKSPACE)

        payload = json.loads(calls[0].content)
        sent = json.loads(payload["messages"][1]["content"])
        assert sent["interfaces"][0]["artefacto"] == ""

    async def test_it_is_still_one_request_per_attempt_with_the_artifact(
        self, tmp_path: Path
    ) -> None:
        """Añadir el artefacto no cambia el número de llamadas: una por intento."""
        calls: list[httpx.Request] = []
        runner = _runner(tmp_path, _content_handler(_files(("src/u1.py", "uno")), calls))

        await runner.run(_context(interface_artifact="src/u1.py"), WORKSPACE)
        await runner.run(
            _context(interface_artifact="src/u1.py", previous_error="1 failed"),
            WORKSPACE,
        )

        assert len(calls) == 2


class TestLlmAgentRunnerErrorMessages:
    async def test_a_timeout_without_a_message_reports_its_type(self, tmp_path: Path) -> None:
        """Un timeout sin mensaje se traduce en AgentRunError con el tipo de la excepción (R10)."""

        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("")

        runner = _runner(tmp_path, handler)

        with pytest.raises(AgentRunError) as exc_info:
            await runner.run(_context(), WORKSPACE)

        assert str(exc_info.value).strip()
        assert "ReadTimeout" in str(exc_info.value)

    async def test_a_failure_with_a_message_keeps_it(self, tmp_path: Path) -> None:
        """Con mensaje, el error del agente conserva ese mensaje (R12)."""

        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("sin red")

        runner = _runner(tmp_path, handler)

        with pytest.raises(AgentRunError) as exc_info:
            await runner.run(_context(), WORKSPACE)

        assert str(exc_info.value) == "sin red"


class TestLlmAgentRunnerResponseFormat:
    async def test_json_schema_sends_the_files_schema(self, tmp_path: Path) -> None:
        """Con json_schema el payload lleva el esquema de ficheros."""
        calls: list[httpx.Request] = []
        runner = _runner(
            tmp_path,
            _content_handler(_files(("src/u1.py", "uno")), calls),
            response_format="json_schema",
        )

        await runner.run(_context(), WORKSPACE)

        response_format = json.loads(calls[0].content)["response_format"]
        assert response_format["type"] == "json_schema"
        assert response_format["json_schema"]["name"] == RESPONSE_SCHEMA_NAME
        properties = response_format["json_schema"]["schema"]["properties"]["ficheros"]
        assert set(properties["items"]["properties"]) == {"path", "contenido"}

    async def test_json_object_sends_the_plain_format(self, tmp_path: Path) -> None:
        """Con json_object el payload lleva ese formato y ningún esquema."""
        calls: list[httpx.Request] = []
        runner = _runner(
            tmp_path,
            _content_handler(_files(("src/u1.py", "uno")), calls),
            response_format="json_object",
        )

        await runner.run(_context(), WORKSPACE)

        assert json.loads(calls[0].content)["response_format"] == {"type": "json_object"}

    @pytest.mark.parametrize("response_format", ["text", "none"])
    async def test_text_and_none_do_not_send_the_field(
        self,
        tmp_path: Path,
        response_format: str,
    ) -> None:
        """Con text y con none el payload no incluye la clave response_format."""
        calls: list[httpx.Request] = []
        runner = _runner(
            tmp_path,
            _content_handler(_files(("src/u1.py", "uno")), calls),
            response_format=response_format,
        )

        await runner.run(_context(), WORKSPACE)

        assert "response_format" not in json.loads(calls[0].content)

    async def test_an_unknown_format_fails_when_building_the_runner(self, tmp_path: Path) -> None:
        """Un valor no admitido falla al construir el adaptador."""
        with pytest.raises(ValueError):
            _runner(
                tmp_path,
                _content_handler(_files(("src/u1.py", "uno"))),
                response_format="yaml",
            )


class TestLlmAgentRunnerAuthorization:
    async def test_sends_the_header_only_when_there_is_an_api_key(self, tmp_path: Path) -> None:
        """La cabecera Authorization solo viaja cuando hay clave."""
        calls: list[httpx.Request] = []
        handler = _content_handler(_files(("src/u1.py", "uno")), calls)

        await _runner(tmp_path, handler, api_key="secreta").run(_context(), WORKSPACE)
        await _runner(tmp_path, handler, api_key="").run(_context(), WORKSPACE)

        assert calls[0].headers["Authorization"] == "Bearer secreta"
        assert "Authorization" not in calls[1].headers


class TestLlmAgentRunnerRetryContext:
    async def test_the_retry_carries_the_previous_error(self, tmp_path: Path) -> None:
        """El reintento manda el log del criterio del intento anterior."""
        calls: list[httpx.Request] = []
        runner = _runner(tmp_path, _content_handler(_files(("src/u1.py", "uno")), calls))

        result = await runner.run(_context(previous_error="1 failed"), WORKSPACE)

        payload = json.loads(calls[0].content)
        sent = json.loads(payload["messages"][1]["content"])
        assert sent["intento_anterior"] == {"error": "1 failed"}
        assert "1 failed" in json.dumps(payload)
        assert len(calls) == 1
        assert result.written_paths == ["src/u1.py"]
        written = tmp_path / WORKSPACE / "src" / "u1.py"
        assert written.read_text(encoding="utf-8") == "uno"

    async def test_the_first_attempt_does_not_carry_the_key(self, tmp_path: Path) -> None:
        """Sin error anterior la clave no aparece en el cuerpo."""
        calls: list[httpx.Request] = []
        runner = _runner(tmp_path, _content_handler(_files(("src/u1.py", "uno")), calls))

        await runner.run(_context(), WORKSPACE)

        payload = json.loads(calls[0].content)
        sent = json.loads(payload["messages"][1]["content"])
        assert "intento_anterior" not in sent
        assert "intento_anterior" not in json.dumps(payload)

    async def test_it_is_still_one_request_per_attempt(self, tmp_path: Path) -> None:
        """Cada intento es una llamada: el reintento no añade ninguna más."""
        calls: list[httpx.Request] = []
        runner = _runner(tmp_path, _content_handler(_files(("src/u1.py", "uno")), calls))

        await runner.run(_context(), WORKSPACE)
        await runner.run(_context(previous_error="1 failed"), WORKSPACE)

        assert len(calls) == 2

    async def test_a_foreign_file_is_still_rejected_in_a_retry(self, tmp_path: Path) -> None:
        """El reintento no relaja la propiedad: un fichero ajeno no se escribe."""
        runner = _runner(
            tmp_path,
            _content_handler(_files(("src/u1.py", "mío"), ("src/u2.py", "ajeno"))),
        )

        with pytest.raises(AgentRunError):
            await runner.run(_context(previous_error="1 failed"), WORKSPACE)

        assert not (tmp_path / WORKSPACE).exists()

    async def test_a_path_that_escapes_is_still_rejected_in_a_retry(self, tmp_path: Path) -> None:
        """La validación de rutas del reintento es la misma."""
        escaping = "../../fuera.py"
        runner = _runner(
            tmp_path,
            _content_handler(_files(("src/u1.py", "mío"), (escaping, "fuera"))),
        )

        with pytest.raises(AgentRunError):
            await runner.run(
                _context(artifacts=["src/u1.py", escaping], previous_error="1 failed"),
                WORKSPACE,
            )

        assert not (tmp_path / WORKSPACE).exists()


class TestLlmAgentRunnerUsage:
    async def test_returns_the_usage_the_provider_reports(self, tmp_path: Path) -> None:
        """Con bloque `usage`, el resultado lleva los tokens que reporta el proveedor."""
        content = _files(("src/u1.py", "uno"))
        calls: list[httpx.Request] = []
        runner = _runner(
            tmp_path,
            _usage_handler(content, {"prompt_tokens": 1200, "completion_tokens": 300}, calls),
        )

        result = await runner.run(_context(), WORKSPACE)

        assert result.usage == TokenUsage(input_tokens=1200, output_tokens=300)
        assert result.usage.total == 1500
        assert len(calls) == 1
        assert result.written_paths == ["src/u1.py"]

    async def test_estimates_when_the_provider_does_not_report_the_usage(
        self,
        tmp_path: Path,
    ) -> None:
        """Sin bloque `usage`, estima el uso a partir del prompt y de la respuesta."""
        content = _files(("src/u1.py", "uno"))
        calls: list[httpx.Request] = []
        runner = _runner(tmp_path, _content_handler(content, calls))

        result = await runner.run(_context(), WORKSPACE)

        assert result.usage == estimated_usage(_sent_prompt(calls[0]), content)
        assert result.usage.input_tokens > 0
        assert result.usage.output_tokens > 0
        assert len(calls) == 1

    @pytest.mark.parametrize(
        "usage",
        [
            {"prompt_tokens": "muchos", "completion_tokens": 300},
            {"prompt_tokens": -1, "completion_tokens": 300},
            {"prompt_tokens": 1200},
            {},
        ],
    )
    async def test_estimates_when_the_usage_values_are_invalid(
        self,
        tmp_path: Path,
        usage: dict,
    ) -> None:
        """Un bloque `usage` incompleto o con valores inválidos se estima."""
        content = _files(("src/u1.py", "uno"))
        calls: list[httpx.Request] = []
        runner = _runner(tmp_path, _usage_handler(content, usage, calls))

        result = await runner.run(_context(), WORKSPACE)

        assert result.usage == estimated_usage(_sent_prompt(calls[0]), content)

    async def test_the_estimation_uses_the_prompt_and_the_response(self, tmp_path: Path) -> None:
        """La estimación cuenta el prompt enviado y el contenido devuelto."""
        content = _files(("src/u1.py", "uno"))
        calls: list[httpx.Request] = []
        runner = _runner(tmp_path, _content_handler(content, calls))

        result = await runner.run(_context(), WORKSPACE)

        prompt = _sent_prompt(calls[0])
        assert result.usage.input_tokens == math.ceil(len(prompt) / 3)
        assert result.usage.output_tokens == math.ceil(len(content) / 3)


class TestLlmAgentRunnerUsageOnRejection:
    async def test_a_rejected_write_reports_the_known_usage(self, tmp_path: Path) -> None:
        """Un fichero ajeno se rechaza, pero el uso conocido del turno viaja en el error (C1)."""
        usage = {"prompt_tokens": 1200, "completion_tokens": 300}
        runner = _runner(
            tmp_path,
            _usage_handler(_files(("src/u1.py", "mío"), ("src/u2.py", "ajeno")), usage),
        )

        with pytest.raises(AgentRunError) as exc_info:
            await runner.run(_context(), WORKSPACE)

        assert exc_info.value.usage == TokenUsage(input_tokens=1200, output_tokens=300)
        assert not (tmp_path / WORKSPACE).exists()

    async def test_an_unparseable_response_reports_the_known_usage(self, tmp_path: Path) -> None:
        """Una respuesta ilegible se rechaza, pero el uso conocido del turno viaja en el error (C2)."""
        usage = {"prompt_tokens": 800, "completion_tokens": 200}
        runner = _runner(tmp_path, _usage_handler("esto no es JSON", usage))

        with pytest.raises(AgentRunError) as exc_info:
            await runner.run(_context(), WORKSPACE)

        assert exc_info.value.usage == TokenUsage(input_tokens=800, output_tokens=200)
        assert not (tmp_path / WORKSPACE).exists()

    async def test_a_rejected_write_estimates_when_the_provider_does_not_report_it(
        self,
        tmp_path: Path,
    ) -> None:
        """Sin bloque `usage`, el rechazo estima el uso a partir del prompt y la respuesta."""
        calls: list[httpx.Request] = []
        content = _files(("src/u1.py", "mío"), ("src/u2.py", "ajeno"))
        runner = _runner(tmp_path, _content_handler(content, calls))

        with pytest.raises(AgentRunError) as exc_info:
            await runner.run(_context(), WORKSPACE)

        assert exc_info.value.usage == estimated_usage(_sent_prompt(calls[0]), content)

    async def test_a_response_without_readable_usage_reports_none(self, tmp_path: Path) -> None:
        """Si el cuerpo no es JSON no hay uso que leer: el error no inventa ninguna cifra (C4)."""

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=b"<html>no es json</html>")

        runner = _runner(tmp_path, handler)

        with pytest.raises(AgentRunError) as exc_info:
            await runner.run(_context(), WORKSPACE)

        assert exc_info.value.usage is None
        assert not (tmp_path / WORKSPACE).exists()
