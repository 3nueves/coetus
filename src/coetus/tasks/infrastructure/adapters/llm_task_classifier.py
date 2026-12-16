"""Adaptador del clasificador: una llamada HTTP al modelo con salida JSON."""
from dataclasses import replace

import httpx

from coetus.agents.domain.value_objects.archetype import VALID_ARCHETYPES
from coetus.shared.domain.token_usage import TokenUsage
from coetus.shared.infrastructure.llm_json import error_message, first_json_value
from coetus.shared.infrastructure.llm_usage import estimated_usage, provider_usage
from coetus.shared.infrastructure.logger import get_logger
from coetus.tasks.application.dtos.classified_task import ClassifiedTask
from coetus.tasks.application.exceptions import ClassifierUnavailableError
from coetus.tasks.application.interfaces.task_classifier import TaskClassifier
from coetus.tasks.domain.value_objects.criticity import VALID_CRITICITIES

logger = get_logger(__name__)

DEFAULT_TIMEOUT_SECONDS = 20
VALID_RESPONSE_FORMATS = frozenset({"json_schema", "json_object", "text", "none"})
DEFAULT_RESPONSE_FORMAT = "json_schema"
RESPONSE_SCHEMA_NAME = "tareas_clasificadas"

TASKS_RESPONSE_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "tareas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "titulo": {"type": "string"},
                    "perfil": {
                        "type": "object",
                        "properties": {
                            "hard": {"type": "string", "enum": sorted(VALID_ARCHETYPES)},
                            "medium": {"type": "string", "enum": sorted(VALID_ARCHETYPES)},
                            "soft": {"type": "string", "enum": sorted(VALID_ARCHETYPES)},
                        },
                        "required": ["hard", "medium", "soft"],
                    },
                    "criticidad": {"type": "string", "enum": sorted(VALID_CRITICITIES)},
                    "confianza": {"type": "number"},
                },
                "required": ["titulo", "perfil", "criticidad", "confianza"],
            },
        }
    },
    "required": ["tareas"],
}

SYSTEM_PROMPT = (
    "Eres un clasificador de tareas. Recibes una frase en lenguaje natural y devuelves un "
    "JSON con las tareas que contiene. Cada tarea lleva un titulo, un perfil con los "
    "arquetipos hard, medium y soft (de la lista creative, symbolist, astronaut, "
    "revolutionary, planner, dreambuilder, philosopher, futurist), una criticidad (must, "
    "should o could) y una confianza entre 0 y 1. Responde solo con el JSON: "
    '{"tareas": [{"titulo": "Registro de usuario", "perfil": {"hard": "astronaut", '
    '"medium": "planner", "soft": "symbolist"}, "criticidad": "must", "confianza": 0.9}]}'
)


class LlmTaskClassifier(TaskClassifier):
    """Deduce el perfil de cada tarea con una única llamada al modelo."""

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

    async def classify(self, text: str) -> list[ClassifiedTask]:
        """Hace una única llamada al modelo y traduce su JSON a tareas clasificadas."""
        if self._client is not None:
            return await self._call(self._client, text)
        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            return await self._call(client, text)

    def _response_format_payload(self) -> dict[str, object] | None:
        """Devuelve el campo response_format del payload según el modo configurado."""
        if self._response_format == "json_schema":
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": RESPONSE_SCHEMA_NAME,
                    "schema": TASKS_RESPONSE_SCHEMA,
                },
            }
        if self._response_format == "json_object":
            return {"type": "json_object"}
        return None

    async def _call(self, client: httpx.AsyncClient, text: str) -> list[ClassifiedTask]:
        """Ejecuta la petición y traduce cualquier fallo a ClassifierUnavailableError."""
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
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
            logger.warning("classifier_call_failed", error=str(exc))
            raise ClassifierUnavailableError(error_message(exc)) from exc
        classified = self._parse(response)
        usage = self._usage(response, SYSTEM_PROMPT + text)
        logger.info("classifier_called", tasks=len(classified))
        return [replace(item, usage=usage) for item in classified]

    @staticmethod
    def _usage(response: httpx.Response, prompt: str) -> TokenUsage:
        """Uso de la llamada: el que reporta el proveedor o, si no viene, el estimado."""
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        return provider_usage(payload) or estimated_usage(prompt, content)

    @staticmethod
    def _parse(response: httpx.Response) -> list[ClassifiedTask]:
        """Convierte la respuesta del modelo en tareas clasificadas."""
        try:
            content = response.json()["choices"][0]["message"]["content"]
            raw_tasks = first_json_value(content)["tareas"]
            return [
                ClassifiedTask(
                    title=str(item["titulo"]),
                    hard=str(item["perfil"]["hard"]).lower(),
                    medium=str(item["perfil"]["medium"]).lower(),
                    soft=str(item["perfil"]["soft"]).lower(),
                    criticity=str(item["criticidad"]).lower(),
                    confidence=float(item["confianza"]),
                )
                for item in raw_tasks
            ]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ClassifierUnavailableError(
                f"respuesta inválida del clasificador: {exc}"
            ) from exc
