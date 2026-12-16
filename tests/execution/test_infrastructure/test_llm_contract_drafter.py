"""Tests del adaptador del redactor, con un transporte falso y sin salir a la red."""
import json
from collections.abc import Callable

import httpx
import pytest

from coetus.execution.application.dtos.contract_draft_context import (
    ContractDraftContext,
    DraftMember,
    DraftProfile,
)
from coetus.execution.application.exceptions import ContractDraftUnavailableError
from coetus.execution.infrastructure.adapters.llm_contract_drafter import (
    CONTRACT_DRAFT_RESPONSE_SCHEMA,
    CONTRACT_RULES,
    RESPONSE_SCHEMA_NAME,
    LlmContractDrafter,
)
from coetus.shared.domain.token_usage import TokenUsage
from coetus.shared.infrastructure.llm_usage import estimated_usage

Handler = Callable[[httpx.Request], httpx.Response]

BASE_URL = "https://api.test/v1"
MODES = ["json_schema", "json_object", "text", "none"]
MEASURED_EXTRA_DATA_ERROR = "Extra data: line 9 column 3"


def _context(hints: str = "") -> ContractDraftContext:
    """Contexto cerrado del plan: la tarea, el equipo y las pistas del humano."""
    return ContractDraftContext(
        task_id="t1",
        text="registro con Google",
        title="Registro de usuario",
        required_profile=DraftProfile(hard="astronaut", medium="planner", soft="symbolist"),
        criticity="must",
        members=[
            DraftMember(
                agent_id="a1",
                name="Grace",
                profile=DraftProfile(hard="astronaut", medium="planner", soft="creator"),
            ),
            DraftMember(
                agent_id="a2",
                name="Ada",
                profile=DraftProfile(hard="planner", medium="symbolist", soft="philosopher"),
            ),
        ],
        hints=hints,
    )


def _draft_json() -> str:
    """El JSON del borrador, tal y como lo devuelve el modelo."""
    return json.dumps(
        {
            "unidades": [
                {
                    "id": "u1",
                    "titulo": "Entidad User",
                    "agente": "a1",
                    "artefactos": ["src/auth/entities.py"],
                    "depende_de": [],
                    "criterio": "pytest tests/auth",
                },
                {
                    "id": "u2",
                    "titulo": "Tests de User",
                    "agente": "a2",
                    "artefactos": ["tests/auth/test_user.py"],
                    "depende_de": ["u1"],
                    "criterio": "pytest tests/auth",
                },
            ],
            "interfaces": [
                {
                    "firma": "create_user(email) -> UserId",
                    "produce": "u1",
                    "consume": "u2",
                    "artefacto": "src/auth/entities.py",
                }
            ],
        }
    )


def _measured_response() -> str:
    """El JSON real medido: el borrador válido y, detrás, la cola `]}` de más."""
    return f"{_draft_json()}\n  ]}}"


def _content_handler(content: str, calls: list[httpx.Request] | None = None) -> Handler:
    """Handler que devuelve el contenido indicado y apunta la petición."""

    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    return handler


def _drafter(handler: Handler, **overrides: object) -> LlmContractDrafter:
    """Construye el adaptador con un transporte que no usa red real."""
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url=BASE_URL)
    arguments: dict[str, object] = {
        "base_url": BASE_URL,
        "api_key": "clave-de-prueba",
        "model": "modelo-de-prueba",
        "timeout_seconds": 5,
        "client": client,
    }
    arguments.update(overrides)
    return LlmContractDrafter(**arguments)  # type: ignore[arg-type]


def _sent_context(request: httpx.Request) -> dict:
    """El contexto que el adaptador manda como mensaje de usuario."""
    return json.loads(json.loads(request.content)["messages"][1]["content"])


def _usage_handler(
    content: str,
    usage: object,
    calls: list[httpx.Request] | None = None,
) -> Handler:
    """Handler que devuelve el borrador con el bloque `usage` indicado."""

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


class TestLlmContractDrafterCall:
    async def test_makes_exactly_one_request(self) -> None:
        """Un borrador es una sola llamada al modelo."""
        calls: list[httpx.Request] = []
        drafter = _drafter(_content_handler(_draft_json(), calls))

        draft = await drafter.draft(_context())

        assert len(calls) == 1
        assert [unit.id for unit in draft.units] == ["u1", "u2"]
        assert [interface.produces for interface in draft.interfaces] == ["u1"]

    async def test_the_request_carries_the_task_the_team_and_the_rules(self) -> None:
        """El cuerpo lleva la tarea con su perfil, los miembros con su perfil y las reglas."""
        calls: list[httpx.Request] = []
        drafter = _drafter(_content_handler(_draft_json(), calls))

        await drafter.draft(_context())

        payload = json.loads(calls[0].content)
        sent = _sent_context(calls[0])
        assert payload["temperature"] == 0
        assert sent["tarea"] == {
            "id": "t1",
            "texto": "registro con Google",
            "titulo": "Registro de usuario",
            "perfil": {"hard": "astronaut", "medium": "planner", "soft": "symbolist"},
            "criticidad": "must",
        }
        assert sent["equipo"]["miembros"] == [
            {
                "id": "a1",
                "nombre": "Grace",
                "perfil": {"hard": "astronaut", "medium": "planner", "soft": "creator"},
            },
            {
                "id": "a2",
                "nombre": "Ada",
                "perfil": {"hard": "planner", "medium": "symbolist", "soft": "philosopher"},
            },
        ]
        assert sent["reglas"] == list(CONTRACT_RULES)

    async def test_the_request_does_not_carry_anything_else(self) -> None:
        """El cuerpo no lleva ningún otro dato del sistema: ni catálogo, ni workspace, ni tareas."""
        calls: list[httpx.Request] = []
        drafter = _drafter(_content_handler(_draft_json(), calls))

        await drafter.draft(_context())

        payload = json.loads(calls[0].content)
        sent = _sent_context(calls[0])
        assert set(payload) <= {"model", "messages", "temperature", "response_format"}
        assert set(sent) == {"tarea", "equipo", "reglas"}
        assert set(sent["tarea"]) == {"id", "texto", "titulo", "perfil", "criticidad"}
        assert set(sent["equipo"]) == {"miembros"}
        assert set(sent["equipo"]["miembros"][0]) == {"id", "nombre", "perfil"}

    async def test_carries_the_hints_only_when_there_are_any(self) -> None:
        """Las pistas del humano viajan al modelo solo cuando el humano las escribe."""
        calls: list[httpx.Request] = []
        drafter = _drafter(_content_handler(_draft_json(), calls))

        await drafter.draft(_context())
        await drafter.draft(_context(hints="   "))
        await drafter.draft(_context(hints="usa dos unidades"))

        assert "pistas" not in _sent_context(calls[0])
        assert "pistas" not in _sent_context(calls[1])
        assert _sent_context(calls[2])["pistas"] == "usa dos unidades"


class TestLlmContractDrafterResponseFormat:
    async def test_json_schema_sends_the_draft_schema(self) -> None:
        """Con json_schema el payload lleva el esquema del borrador de contrato."""
        calls: list[httpx.Request] = []
        drafter = _drafter(
            _content_handler(_draft_json(), calls),
            response_format="json_schema",
        )

        await drafter.draft(_context())

        response_format = json.loads(calls[0].content)["response_format"]
        assert response_format["type"] == "json_schema"
        assert response_format["json_schema"]["name"] == RESPONSE_SCHEMA_NAME
        assert response_format["json_schema"]["schema"] == CONTRACT_DRAFT_RESPONSE_SCHEMA
        unit_properties = response_format["json_schema"]["schema"]["properties"]["unidades"]
        assert set(unit_properties["items"]["properties"]) == {
            "id",
            "titulo",
            "agente",
            "artefactos",
            "depende_de",
            "criterio",
        }

    async def test_json_object_sends_the_plain_format(self) -> None:
        """Con json_object el payload lleva ese formato y ningún esquema."""
        calls: list[httpx.Request] = []
        drafter = _drafter(
            _content_handler(_draft_json(), calls),
            response_format="json_object",
        )

        await drafter.draft(_context())

        assert json.loads(calls[0].content)["response_format"] == {"type": "json_object"}

    @pytest.mark.parametrize("response_format", ["text", "none"])
    async def test_text_and_none_do_not_send_the_field(self, response_format: str) -> None:
        """Con text y con none el payload no incluye la clave response_format."""
        calls: list[httpx.Request] = []
        drafter = _drafter(
            _content_handler(_draft_json(), calls),
            response_format=response_format,
        )

        await drafter.draft(_context())

        assert "response_format" not in json.loads(calls[0].content)

    def test_an_unknown_format_fails_when_building_the_adapter(self) -> None:
        """Un valor no admitido falla al construir el adaptador y lista los admitidos."""
        with pytest.raises(ValueError) as exc_info:
            _drafter(_content_handler(_draft_json()), response_format="yaml")

        assert "yaml" in str(exc_info.value)
        assert "json_schema" in str(exc_info.value)


class TestLlmContractDrafterParsing:
    @pytest.mark.parametrize("response_format", MODES)
    async def test_parses_the_json_with_and_without_fences(self, response_format: str) -> None:
        """En los cuatro modos, el JSON con vallas y sin vallas se lee igual."""
        plain = _drafter(
            _content_handler(_draft_json()),
            response_format=response_format,
        )
        fenced = _drafter(
            _content_handler(f"```json\n{_draft_json()}\n```"),
            response_format=response_format,
        )

        plain_draft = await plain.draft(_context())
        fenced_draft = await fenced.draft(_context())

        assert plain_draft.units == fenced_draft.units
        assert plain_draft.interfaces == fenced_draft.interfaces
        assert [unit.id for unit in plain_draft.units] == ["u1", "u2"]

    async def test_a_json_with_extra_closing_brackets_is_parsed(self) -> None:
        """La cola medida (`]}` de más) no pierde el borrador: se coge el primer JSON."""
        drafter = _drafter(_content_handler(_measured_response()))

        draft = await drafter.draft(_context())

        assert [unit.id for unit in draft.units] == ["u1", "u2"]
        assert draft.interfaces[0].artifact == "src/auth/entities.py"

    async def test_a_broken_response_is_reported(self) -> None:
        """Una respuesta sin la forma del borrador se traduce en ContractDraftUnavailableError."""
        drafter = _drafter(_content_handler("esto no es JSON"))

        with pytest.raises(ContractDraftUnavailableError) as exc_info:
            await drafter.draft(_context())

        assert str(exc_info.value).strip()

    async def test_a_network_error_is_reported(self) -> None:
        """Un fallo de red se traduce en ContractDraftUnavailableError con su mensaje."""

        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("sin red", request=request)

        drafter = _drafter(handler)

        with pytest.raises(ContractDraftUnavailableError) as exc_info:
            await drafter.draft(_context())

        assert str(exc_info.value) == "sin red"

    async def test_a_timeout_without_a_message_reports_its_type(self) -> None:
        """Un timeout sin mensaje deja un motivo no vacío: el tipo de la excepción."""

        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("")

        drafter = _drafter(handler)

        with pytest.raises(ContractDraftUnavailableError) as exc_info:
            await drafter.draft(_context())

        assert str(exc_info.value).strip()
        assert "ReadTimeout" in str(exc_info.value)


class TestLlmContractDrafterUsage:
    async def test_the_draft_carries_the_usage_the_provider_reports(self) -> None:
        """Con bloque `usage`, el borrador lleva los tokens que reporta el proveedor."""
        calls: list[httpx.Request] = []
        drafter = _drafter(
            _usage_handler(
                _draft_json(),
                {"prompt_tokens": 1200, "completion_tokens": 300},
                calls,
            )
        )

        draft = await drafter.draft(_context())

        assert draft.usage == TokenUsage(input_tokens=1200, output_tokens=300)
        assert [unit.id for unit in draft.units] == ["u1", "u2"]
        assert len(calls) == 1

    async def test_estimates_the_usage_when_the_provider_does_not_report_it(self) -> None:
        """Sin bloque `usage`, el borrador lleva el uso estimado del prompt y de la respuesta."""
        calls: list[httpx.Request] = []
        drafter = _drafter(_content_handler(_draft_json(), calls))

        draft = await drafter.draft(_context())

        assert draft.usage == estimated_usage(_sent_prompt(calls[0]), _draft_json())
        assert draft.usage.input_tokens > 0
        assert draft.usage.output_tokens > 0

    @pytest.mark.parametrize(
        "usage",
        [
            {"prompt_tokens": "muchos", "completion_tokens": 300},
            {"prompt_tokens": 1200},
            {"prompt_tokens": True, "completion_tokens": 300},
        ],
    )
    async def test_estimates_when_the_usage_values_are_invalid(self, usage: dict) -> None:
        """Un bloque `usage` incompleto o inválido se estima."""
        calls: list[httpx.Request] = []
        drafter = _drafter(_usage_handler(_draft_json(), usage, calls))

        draft = await drafter.draft(_context())

        assert draft.usage == estimated_usage(_sent_prompt(calls[0]), _draft_json())

    async def test_the_parsing_and_the_hints_do_not_change(self) -> None:
        """El uso no toca el parseo, el esquema ni las pistas: solo añade un dato."""
        calls: list[httpx.Request] = []
        drafter = _drafter(_content_handler(_measured_response(), calls))

        draft = await drafter.draft(_context(hints="usa dos unidades"))

        assert [unit.id for unit in draft.units] == ["u1", "u2"]
        assert draft.interfaces[0].artifact == "src/auth/entities.py"
        assert _sent_context(calls[0])["pistas"] == "usa dos unidades"
        assert draft.usage == estimated_usage(_sent_prompt(calls[0]), _measured_response())


class TestLlmContractDrafterAuthorization:
    async def test_sends_the_header_only_when_there_is_an_api_key(self) -> None:
        """La cabecera Authorization solo viaja cuando hay clave."""
        calls: list[httpx.Request] = []
        handler = _content_handler(_draft_json(), calls)

        await _drafter(handler, api_key="secreta").draft(_context())
        await _drafter(handler, api_key="").draft(_context())

        assert calls[0].headers["Authorization"] == "Bearer secreta"
        assert "Authorization" not in calls[1].headers
