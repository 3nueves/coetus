# Tasks — Feature #2 `clasificador-portable`

> El `implementer` marca `[x]` cada task al completarla. El `reviewer` rechaza si queda
> alguna `[ ]` sin justificación documentada.

## Configuración

- [x] T1 — Añadir `llm_response_format: str = "json_schema"` en `src/coetus/config/settings.py`, tras `llm_timeout_seconds`. Cubre: R1, R2.
- [x] T2 — Documentar la variable en `.env.example`: `LLM_RESPONSE_FORMAT=json_schema` y, en las dos líneas de comentario, los cuatro valores admitidos (`json_schema | json_object | text | none`). Cubre: R17.

## Adaptador

- [x] T3 — Declarar en `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py` las constantes `VALID_RESPONSE_FORMATS`, `DEFAULT_RESPONSE_FORMAT` y `RESPONSE_SCHEMA_NAME`. Cubre: R1, R2, R8.
- [x] T4 — Declarar `TASKS_RESPONSE_SCHEMA` con `titulo`, `perfil{hard,medium,soft}`, `criticidad` y `confianza`, con los `enum` derivados de `VALID_ARCHETYPES` y `VALID_CRITICITIES`. Cubre: R3.
- [x] T5 — Añadir el parámetro `response_format: str = DEFAULT_RESPONSE_FORMAT` al constructor de `LlmTaskClassifier` (entre `timeout_seconds` y `client`) y validar el valor con `ValueError` que nombre el valor rechazado y los cuatro admitidos. Cubre: R8.
- [x] T6 — Añadir `_response_format_payload()` con los cuatro modos (`json_schema` con el esquema, `json_object`, y `None` para `text` y `none`). Cubre: R3, R4, R5, R6, R7.
- [x] T7 — En `_call`, construir el payload base y añadir `response_format` solo cuando `_response_format_payload()` no devuelva `None`, sin tocar `_strip_code_fence` ni `_parse`. Cubre: R3, R5, R7, R10, R11.
- [x] T8 — Cablear en `src/coetus/main.py`: `response_format=settings.llm_response_format` al construir `LlmTaskClassifier`. Cubre: R1, R2.
- [x] T9 — Añadir una línea en `docs/tech_stack.md` (punto «SDKs de LLM»): el formato de respuesta es configurable porque OpenAI usa `json_object` y LM Studio exige `json_schema` o `text`. Cubre: (documentación del porqué).

## Tests

- [x] T10 — `tests/config/__init__.py` y `tests/config/test_settings.py`: `Settings(_env_file=None)` con `monkeypatch.setenv("LLM_RESPONSE_FORMAT", ...)` lee el valor, y sin la variable el valor por defecto es `json_schema`. Cubre: R1, R2.
- [x] T11 — `tests/config/test_settings.py`: `.env.example` declara `LLM_RESPONSE_FORMAT=json_schema`. Cubre: R17.
- [x] T12 — `tests/tasks/test_infrastructure/test_llm_task_classifier_response_format.py`: con `httpx.MockTransport`, el payload de `json_schema` lleva `response_format.type == "json_schema"` y el esquema con `titulo`, `perfil.hard/medium/soft`, `criticidad` y `confianza`; y no lleva `json_object`. Cubre: R3, R4.
- [x] T13 — Mismo fichero: el payload de `json_object` lleva `{"type": "json_object"}` y no lleva ningún `json_schema`. Cubre: R5, R6.
- [x] T14 — Mismo fichero: con `text` y con `none` el payload no incluye la clave `response_format`. Cubre: R7.
- [x] T15 — Mismo fichero: un valor no admitido (p. ej. `"yaml"`) lanza `ValueError` en el constructor y no registra ninguna petición en el transporte. Cubre: R8, R9.
- [x] T16 — Mismo fichero: el adaptador sin `response_format` explícito usa el modo por defecto (`json_schema`). Cubre: R2.
- [x] T17 — Mismo fichero: un `400` del servidor (el que devuelve LM Studio con `json_object`) lanza `ClassifierUnavailableError` y no devuelve tareas. Cubre: R12, R13.
- [x] T18 — `tests/tasks/test_infrastructure/test_llm_task_classifier_fences.py`: para los cuatro modos, la respuesta con vallas markdown y sin vallas se parsea a las mismas tareas. Cubre: R10, R11.
- [x] T19 — Confirmar que `tests/tasks/test_infrastructure/test_llm_task_classifier.py` sigue verde sin cambios (una llamada, campos, timeout, JSON inválido). Cubre: R14.
- [x] T20 — Confirmar que `tests/tasks/test_presentation/test_tasks_routes.py::TestCreateTaskEndpoint::test_returns_502_when_the_classifier_is_unavailable` sigue verde sin cambios. Cubre: R16.
- [x] T21 — Confirmar que los tests de presentación de `tasks`, `agents` y `teams`, y los de dominio de afinidad y composición, siguen verdes sin cambios. Cubre: R14, R15.

## Cierre

- [x] T22 — Ejecutar `./init.sh` con todo verde y documentar el mapa `R<n> → test` en `progress/impl_clasificador-portable.md`. Cubre: (trazabilidad).

## Cambios requeridos por el reviewer

- [x] T23 — Omitir la cabecera `Authorization` en `_call` cuando `api_key` está vacía (con valor, seguir enviando `Authorization: Bearer <clave>`), con tests que la inspeccionan con `httpx.MockTransport` y un guard que valide la petición real con `h11`, y documentarlo en `docs/tech_stack.md`. Cubre: R18.
