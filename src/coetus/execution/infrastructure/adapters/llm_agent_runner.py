"""Adaptador del agente: una llamada HTTP al modelo que devuelve sus ficheros."""
import json
from pathlib import Path

import httpx

from coetus.execution.application.dtos.agent_run_dto import AgentRunDTO
from coetus.execution.application.exceptions import AgentRunError
from coetus.execution.application.interfaces.agent_runner import AgentRunner
from coetus.execution.domain.services.workspace_paths import resolve_artifact_path
from coetus.execution.domain.value_objects.agent_context import AgentContext
from coetus.shared.domain.exceptions import DomainException
from coetus.shared.domain.token_usage import TokenUsage
from coetus.shared.infrastructure.llm_json import error_message, first_json_value
from coetus.shared.infrastructure.llm_usage import estimated_usage, provider_usage
from coetus.shared.infrastructure.logger import get_logger

logger = get_logger(__name__)

DEFAULT_TIMEOUT_SECONDS = 20
VALID_RESPONSE_FORMATS = frozenset({"json_schema", "json_object", "text", "none"})
DEFAULT_RESPONSE_FORMAT = "json_schema"
RESPONSE_SCHEMA_NAME = "ficheros_de_la_unidad"

FILES_RESPONSE_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "ficheros": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "contenido": {"type": "string"},
                },
                "required": ["path", "contenido"],
            },
        }
    },
    "required": ["ficheros"],
}

SYSTEM_PROMPT = (
    "Eres el agente que escribe el código de UNA unidad de trabajo. Recibes su unidad, "
    "sus artefactos, su criterio y las interfaces que produce o consume, y devuelves un "
    "JSON con el contenido de sus ficheros. Escribe solo los artefactos declarados de esa "
    "unidad: cualquier otra ruta se rechaza y no se escribe nada. Responde solo con el "
    'JSON: {"ficheros": [{"path": "src/app.py", "contenido": "..."}]}'
)


class LlmAgentRunner(AgentRunner):
    """Pide a la unidad sus ficheros con una única llamada al modelo y los escribe."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        workspace_root: str,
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
        self._workspace_root = workspace_root
        self._timeout_seconds = timeout_seconds
        self._response_format = response_format
        self._client = client

    async def run(self, context: AgentContext, workspace: str) -> AgentRunDTO:
        """Hace una única llamada al modelo y escribe los ficheros de la unidad."""
        if self._client is not None:
            return await self._call(self._client, context, workspace)
        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            return await self._call(client, context, workspace)

    def _response_format_payload(self) -> dict[str, object] | None:
        """Devuelve el campo response_format del payload según el modo configurado."""
        if self._response_format == "json_schema":
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": RESPONSE_SCHEMA_NAME,
                    "schema": FILES_RESPONSE_SCHEMA,
                },
            }
        if self._response_format == "json_object":
            return {"type": "json_object"}
        return None

    def _context_payload(self, context: AgentContext) -> str:
        """Serializa el contexto cerrado de la unidad para el modelo."""
        payload: dict[str, object] = {
            "unidad": {
                "id": context.unit_id,
                "titulo": context.title,
                "agente": context.agent_id,
                "artefactos": list(context.artifacts),
                "criterio": context.criterion,
            },
            "interfaces": [
                {
                    "firma": interface.signature,
                    "produce": interface.produces,
                    "consume": interface.consumes,
                    "artefacto": interface.artifact,
                }
                for interface in context.interfaces
            ],
        }
        if context.previous_error is not None:
            payload["intento_anterior"] = {"error": context.previous_error}
        return json.dumps(payload, ensure_ascii=False)

    async def _call(
        self,
        client: httpx.AsyncClient,
        context: AgentContext,
        workspace: str,
    ) -> AgentRunDTO:
        """Ejecuta la petición y escribe los ficheros solo si todas las rutas son suyas."""
        context_payload = self._context_payload(context)
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": context_payload},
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
            logger.warning("agent_runner_call_failed", unit_id=context.unit_id, error=str(exc))
            raise AgentRunError(error_message(exc)) from exc
        usage = self._usage(response, SYSTEM_PROMPT + context_payload)
        try:
            written = self._write(response, context, workspace)
        except (AgentRunError, DomainException, OSError) as exc:
            raise AgentRunError(str(exc), usage=usage) from exc
        logger.info("agent_runner_wrote", unit_id=context.unit_id, files=len(written))
        return AgentRunDTO(written_paths=written, usage=usage or TokenUsage.zero())

    def _write(
        self,
        response: httpx.Response,
        context: AgentContext,
        workspace: str,
    ) -> list[str]:
        """Parsea la respuesta, comprueba la propiedad y escribe los ficheros de la unidad."""
        files = self._parse(response)
        for file in files:
            context.assert_can_write(file["path"])
            resolve_artifact_path(workspace, file["path"])
        written: list[str] = []
        for file in files:
            target = Path(self._workspace_root) / resolve_artifact_path(workspace, file["path"])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(file["contenido"], encoding="utf-8")
            written.append(file["path"])
        return written

    @staticmethod
    def _usage(response: httpx.Response, prompt: str) -> TokenUsage | None:
        """Uso conocido de la llamada: el del proveedor, el estimado, o None si no se puede leer."""
        try:
            payload = response.json()
        except ValueError:
            return None
        if not isinstance(payload, dict):
            return None
        reported = provider_usage(payload)
        if reported is not None:
            return reported
        try:
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            return None
        if not isinstance(content, str):
            return None
        return estimated_usage(prompt, content)

    @staticmethod
    def _parse(response: httpx.Response) -> list[dict[str, str]]:
        """Convierte la respuesta del modelo en la lista de ficheros de la unidad."""
        try:
            content = response.json()["choices"][0]["message"]["content"]
            raw_files = first_json_value(content)["ficheros"]
            return [
                {"path": str(item["path"]), "contenido": str(item["contenido"])}
                for item in raw_files
            ]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise AgentRunError(f"respuesta inválida del agente: {exc}") from exc
