"""Adaptador del redactor: una llamada HTTP al modelo que propone el borrador del contrato."""
import json
from dataclasses import replace

import httpx

from coetus.execution.application.dtos.contract_draft import ContractDraft
from coetus.execution.application.dtos.contract_draft_context import ContractDraftContext
from coetus.execution.application.dtos.unit_draft import InterfaceDraft, UnitDraft
from coetus.execution.application.exceptions import ContractDraftUnavailableError
from coetus.execution.application.interfaces.contract_drafter import ContractDrafter
from coetus.shared.domain.token_usage import TokenUsage
from coetus.shared.infrastructure.llm_json import error_message, first_json_value
from coetus.shared.infrastructure.llm_usage import estimated_usage, provider_usage
from coetus.shared.infrastructure.logger import get_logger

logger = get_logger(__name__)

DEFAULT_TIMEOUT_SECONDS = 20
VALID_RESPONSE_FORMATS = frozenset({"json_schema", "json_object", "text", "none"})
DEFAULT_RESPONSE_FORMAT = "json_schema"
RESPONSE_SCHEMA_NAME = "borrador_de_contrato"

CONTRACT_RULES = (
    "cada unidad declara al menos un artefacto, y cada artefacto tiene un solo dueño",
    "el agente de cada unidad es uno de los identificadores del equipo",
    "el titulo y el criterio de cada unidad no pueden estar vacios",
    "el criterio es un comando ejecutable",
    "cada dependencia apunta a otra unidad del borrador y no hay ciclos",
    "cada interfaz referencia unidades del borrador y vive en un artefacto de la unidad que la produce",
)

CONTRACT_DRAFT_RESPONSE_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "unidades": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "titulo": {"type": "string"},
                    "agente": {"type": "string"},
                    "artefactos": {"type": "array", "items": {"type": "string"}},
                    "depende_de": {"type": "array", "items": {"type": "string"}},
                    "criterio": {"type": "string"},
                },
                "required": ["id", "titulo", "agente", "artefactos", "depende_de", "criterio"],
            },
        },
        "interfaces": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "firma": {"type": "string"},
                    "produce": {"type": "string"},
                    "consume": {"type": "string"},
                    "artefacto": {"type": "string"},
                },
                "required": ["firma", "produce", "consume"],
            },
        },
    },
    "required": ["unidades"],
}

SYSTEM_PROMPT = (
    "Eres el planificador que propone el contrato de una tarea. Recibes la tarea y el equipo, "
    "con el perfil de tres arquetipos (hard, medium, soft) de cada miembro, y devuelves un JSON "
    "con las unidades del trabajo y las interfaces entre ellas. Cada unidad lleva un id corto, "
    "un titulo, el agente del equipo que la hace, los artefactos que solo el toca, las unidades "
    "de las que depende y un criterio ejecutable. Responde solo con el JSON: "
    '{"unidades": [{"id": "u1", "titulo": "Entidad User", "agente": "<id del equipo>", '
    '"artefactos": ["src/auth/entities.py"], "depende_de": [], "criterio": "pytest tests/auth"}], '
    '"interfaces": [{"firma": "create_user(email) -> UserId", "produce": "u1", "consume": "u2", '
    '"artefacto": "src/auth/entities.py"}]}'
)


class LlmContractDrafter(ContractDrafter):
    """Propone el borrador del contrato con una única llamada al modelo."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
        response_format: str = DEFAULT_RESPONSE_FORMAT,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if response_format not in VALID_RESPONSE_FORMATS:
            raise ValueError(
                f"formato de respuesta no admitido: {response_format}. "
                f"Admitidos: {', '.join(sorted(VALID_RESPONSE_FORMATS))}"
            )
        self._endpoint = f"{base_url.rstrip('/')}/chat/completions"
        self._api_key = api_key
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._response_format = response_format
        self._client = client

    async def draft(self, context: ContractDraftContext) -> ContractDraft:
        """Hace una única llamada al modelo y traduce su JSON al borrador del contrato."""
        if self._client is not None:
            return await self._call(self._client, context)
        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            return await self._call(client, context)

    def _response_format_payload(self) -> dict[str, object] | None:
        """Devuelve el campo response_format del payload según el modo configurado."""
        if self._response_format == "json_schema":
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": RESPONSE_SCHEMA_NAME,
                    "schema": CONTRACT_DRAFT_RESPONSE_SCHEMA,
                },
            }
        if self._response_format == "json_object":
            return {"type": "json_object"}
        return None

    def _context_payload(self, context: ContractDraftContext) -> str:
        """Serializa el contexto cerrado del plan para el modelo."""
        payload: dict[str, object] = {
            "tarea": {
                "id": context.task_id,
                "texto": context.text,
                "titulo": context.title,
                "perfil": {
                    "hard": context.required_profile.hard,
                    "medium": context.required_profile.medium,
                    "soft": context.required_profile.soft,
                },
                "criticidad": context.criticity,
            },
            "equipo": {
                "miembros": [
                    {
                        "id": member.agent_id,
                        "nombre": member.name,
                        "perfil": {
                            "hard": member.profile.hard,
                            "medium": member.profile.medium,
                            "soft": member.profile.soft,
                        },
                    }
                    for member in context.members
                ],
            },
            "reglas": list(CONTRACT_RULES),
        }
        if context.hints.strip():
            payload["pistas"] = context.hints
        return json.dumps(payload, ensure_ascii=False)

    async def _call(
        self,
        client: httpx.AsyncClient,
        context: ContractDraftContext,
    ) -> ContractDraft:
        """Ejecuta la petición y traduce cualquier fallo a ContractDraftUnavailableError."""
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": self._context_payload(context)},
            ],
            "temperature": 0,
        }
        response_format = self._response_format_payload()
        if response_format is not None:
            payload["response_format"] = response_format
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
        try:
            response = await client.post(
                self._endpoint,
                json=payload,
                headers=headers,
                timeout=self._timeout_seconds,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("contract_drafter_call_failed", task_id=context.task_id, error=str(exc))
            raise ContractDraftUnavailableError(error_message(exc)) from exc
        draft = self._parse(response)
        usage = self._usage(response, SYSTEM_PROMPT + self._context_payload(context))
        logger.info("contract_drafter_called", task_id=context.task_id, units=len(draft.units))
        return replace(draft, usage=usage)

    @staticmethod
    def _usage(response: httpx.Response, prompt: str) -> TokenUsage:
        """Uso de la llamada: el que reporta el proveedor o, si no viene, el estimado."""
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        return provider_usage(payload) or estimated_usage(prompt, content)

    @staticmethod
    def _parse(response: httpx.Response) -> ContractDraft:
        """Convierte la respuesta del modelo en el borrador, o lanza ContractDraftUnavailableError."""
        try:
            content = response.json()["choices"][0]["message"]["content"]
            raw = first_json_value(content)
            return ContractDraft(
                units=[
                    UnitDraft(
                        id=str(item["id"]),
                        title=str(item["titulo"]),
                        agent_id=str(item["agente"]),
                        artifacts=[str(path) for path in item["artefactos"]],
                        depends_on=[str(dependency) for dependency in item["depende_de"]],
                        criterion=str(item["criterio"]),
                    )
                    for item in raw["unidades"]
                ],
                interfaces=[
                    InterfaceDraft(
                        signature=str(item["firma"]),
                        produces=str(item["produce"]),
                        consumes=str(item["consume"]),
                        artifact=str(item.get("artefacto", "")),
                    )
                    for item in raw.get("interfaces", [])
                ],
            )
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ContractDraftUnavailableError(f"respuesta inválida del redactor: {exc}") from exc
