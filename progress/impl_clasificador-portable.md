# Implementación — Feature #2 `clasificador-portable`

**Estado:** implementada (incluida la ronda de cambios del reviewer, T23/R18), `./init.sh` en
verde (**148 tests**, los 124 previos intactos).
Feature en `in_progress` — la marca `done` la decide el leader tras el reviewer.

## Qué se hizo

El `response_format` que manda `LlmTaskClassifier` es configurable por entorno
(`LLM_RESPONSE_FORMAT`), con `json_schema` por defecto y el esquema de tareas incluido, y la
cabecera `Authorization` solo se envía cuando hay clave de API.
El puerto `TaskClassifier`, el dominio, `application/` y `presentation/` no se tocan;
`openapi.yaml` no cambia porque el contrato HTTP es el mismo.

| Fichero | Cambio |
|---|---|
| `src/coetus/config/settings.py` | `llm_response_format: str = "json_schema"` tras `llm_timeout_seconds` |
| `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py` | `VALID_RESPONSE_FORMATS`, `DEFAULT_RESPONSE_FORMAT`, `RESPONSE_SCHEMA_NAME`, `TASKS_RESPONSE_SCHEMA`, validación en el constructor, `_response_format_payload()` y payload de `_call` por modo; `_call` **omite** `Authorization` cuando `api_key` está vacía |
| `src/coetus/main.py` | Una línea de wiring: `response_format=settings.llm_response_format` |
| `.env.example` | `LLM_RESPONSE_FORMAT=json_schema` + los cuatro valores admitidos en el comentario |
| `docs/tech_stack.md` | Una línea en «SDKs de LLM» con el porqué del formato configurable y de omitir `Authorization` sin clave |
| `tests/config/__init__.py`, `tests/config/test_settings.py` | Nuevos |
| `tests/tasks/test_infrastructure/test_llm_task_classifier_response_format.py` | Nuevo |
| `tests/tasks/test_infrastructure/test_llm_task_classifier_fences.py` | Nuevo |
| `tests/tasks/test_infrastructure/test_llm_task_classifier_authorization.py` | Nuevo (ronda del reviewer, R18) |

`_strip_code_fence` y `_parse` quedan **sin cambios** (red de seguridad de los modos `text` y
`none`). No hay `print()`, ni TODOs, ni logging nuevo.

## Trazabilidad `R<n>` → test

| R<n> | Test |
|---|---|
| R1 | `tests/config/test_settings.py::TestLlmResponseFormat::test_reads_the_response_format_from_the_environment` |
| R2 | `tests/config/test_settings.py::TestLlmResponseFormat::test_defaults_to_json_schema_without_the_variable`; `tests/tasks/test_infrastructure/test_llm_task_classifier_response_format.py::TestResponseFormatPayload::test_default_format_is_json_schema` |
| R3 | `...test_llm_task_classifier_response_format.py::TestResponseFormatPayload::test_json_schema_sends_the_tasks_schema`; `...::test_json_schema_enumerates_the_domain_values` |
| R4 | `...::test_json_schema_sends_the_tasks_schema` (assert `"json_object" not in json.dumps(response_format)`) |
| R5 | `...::test_json_object_sends_the_plain_format` |
| R6 | `...::test_json_object_sends_the_plain_format` (assert `"json_schema" not in json.dumps(payload)`) |
| R7 | `...::test_text_and_none_do_not_send_the_field[text]` y `[none]` |
| R8 | `...::test_unknown_format_fails_when_building_the_classifier` (el mensaje nombra `yaml` y los cuatro admitidos) |
| R9 | `...::test_unknown_format_fails_when_building_the_classifier` (assert `calls == []`: ninguna petición en el transporte) |
| R10 | `tests/tasks/test_infrastructure/test_llm_task_classifier_fences.py::TestResponseFences::test_fenced_and_plain_json_are_parsed_the_same[json_schema|json_object|text|none]` |
| R11 | `...::test_plain_json_is_parsed_in_every_mode[json_schema|json_object|text|none]`; `...::test_fenced_and_plain_json_are_parsed_the_same` |
| R12 | `...test_llm_task_classifier_response_format.py::TestResponseFormatPayload::test_http_400_is_reported_without_returning_tasks` |
| R13 | `...::test_http_400_is_reported_without_returning_tasks` (assert `classified is None`) |
| R14 | `tests/tasks/test_infrastructure/test_llm_task_classifier.py` (9 tests, sin cambios); `tests/tasks/test_use_cases/` (5 ficheros, sin cambios) |
| R15 | `tests/tasks/test_presentation/test_tasks_routes.py`, `tests/agents/test_presentation/test_agents_routes.py`, `tests/teams/test_presentation/test_teams_routes.py`, `tests/teams/test_domain/test_affinity.py`, `tests/teams/test_domain/test_composition.py`, `tests/teams/test_domain/test_composition_uncovered_hard.py` (sin cambios) |
| R16 | `tests/tasks/test_presentation/test_tasks_routes.py::TestCreateTaskEndpoint::test_returns_502_when_the_classifier_is_unavailable` (sin cambios) |
| R17 | `tests/config/test_settings.py::TestLlmResponseFormat::test_env_example_declares_json_schema` |
| R18 | `tests/tasks/test_infrastructure/test_llm_task_classifier_authorization.py::TestAuthorizationHeader::test_omits_the_header_without_api_key` (`api_key=""` → `"authorization" not in request.headers`); `...::test_sends_the_bearer_header_with_api_key` (`api_key="sk-abc"` → `request.headers["authorization"] == "Bearer sk-abc"`); `...::TestH11Guard::test_the_request_without_api_key_is_a_valid_h11_message` y `...::test_the_request_with_api_key_is_a_valid_h11_message` (guard del camino real de `h11` sobre la petición que construye el adaptador); `...::TestH11Guard::test_h11_rejects_a_bearer_header_without_key` (control negativo: `h11` rechaza `Bearer `) |

## Tareas

T1..T23 de `specs/clasificador-portable/tasks.md`, todas `[x]`.

- **T19** — `tests/tasks/test_infrastructure/test_llm_task_classifier.py` sin cambios: 9 tests verdes.
- **T20** — `test_returns_502_when_the_classifier_is_unavailable` sin cambios: verde.
- **T21** — presentación de `tasks`/`agents`/`teams` y dominio de afinidad y composición:
  45 tests verdes sin cambios.
- **T22** — `./init.sh` termina en verde: `148 passed`, entorno listo.
- **T23** (ronda del reviewer) — `Authorization` omitida sin clave + `R18` en `requirements.md` y
  `feature_list.json` + tests de R18 + línea en `docs/tech_stack.md`.

## Verificación

```bash
./init.sh                  # 148 passed, entorno listo
.venv/bin/python -m ruff check src tests alembic   # All checks passed!
```

Los tests del adaptador usan `httpx.MockTransport` y el guard de `h11` sobre la petición ya
construida: **ninguna prueba sale a la red** (sin loopback, sin DNS, sin sockets).

### Comprobación del arreglo de R18 (control de regresión)

Reintroducido el defecto a mano (`headers={"Authorization": f"Bearer {self._api_key}"}`) y
ejecutados los tests de R18:

```
FAILED TestAuthorizationHeader::test_omits_the_header_without_api_key
FAILED TestH11Guard::test_the_request_without_api_key_is_a_valid_h11_message
2 failed, 3 passed
```

Con el arreglo restaurado: `5 passed`. El guard **sí** caza la regresión (el
`MockTransport` solo, no: de ahí el control negativo `test_h11_rejects_a_bearer_header_without_key`,
que demuestra que `h11` rechaza `Bearer ` y que el guard tiene dientes).

## Nota para el reviewer

- **R1**: el test cubre la lectura de `LLM_RESPONSE_FORMAT` por `Settings` y el adaptador cubre
  que el payload depende del modo recibido; el cableado entre ambos es la única línea de `main.py`
  (T8). `tasks.md` no pide test para esa línea (el Composition Root no tiene test de arranque en
  el repositorio) y `design.md` la describe como wiring sin lógica.
- **R8**: el `ValueError` lista los cuatro valores con `sorted()`
  (`json_object, json_schema, none, text`), por lo que el mensaje es determinista.
- No se ha ejecutado `scripts/export_openapi.py`: `routes.py` y `schemas.py` no se han tocado.
- **`git commit` `58e04fa` (`update`): NO lo hice yo.** Respuesta explícita a la pregunta del
  leader: **no**. En esta sesión solo ejecuté comandos de git de lectura (`git status`,
  `git log`, `git diff`, `git show`); nunca `git add`, `git commit` ni `git stash`. El commit
  apareció desde fuera de mi sesión (lo haría el leader, el arnés o el humano) 11 s después de
  mi último fichero. Mi informe anterior decía «no se ha hecho `git commit`» refiriéndose a que
  **yo** no lo hice; redactado así se leía como una afirmación sobre el repositorio y era
  ambigua: queda corregido. Tampoco he modificado `feature_list.json` en aquel momento; ahora sí
  toqué su array `acceptance` (lo pedía el reviewer) y **sigo sin hacer ningún commit**.
- Los cambios de esta ronda son: `llm_task_classifier.py` (una línea + su uso),
  `requirements.md` (R18), `feature_list.json` (acceptance), `tasks.md` (T23),
  `docs/tech_stack.md` (documentación) y el fichero de test nuevo. `openapi.yaml` sigue intacto.
- Para que el informe cuadre con el repositorio: `git status` muestra también
  `docs/architecture.md` como modificado, y **no lo he tocado yo** (ninguna de mis rondas lo
  editó); igual que el commit `58e04fa`, viene de fuera de mi sesión.
