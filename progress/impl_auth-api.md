# Implementación — Feature #12 `auth-api`

> Estado: **implementada y verificada**, pendiente de revisión. La feature **no** se marca `done`
> (lo decide el reviewer).

## Qué se ha hecho

Los endpoints que **mutan** (`POST` bajo `/api/v1/`) exigen la cabecera `X-API-Key` **solo si**
`API_KEY` está configurada. Sin clave, la API responde exactamente como hoy.

| Task | Qué | Fichero |
|---|---|---|
| T1 | Ajuste `api_key: str = ""` | `src/coetus/config/settings.py` |
| T2 | Bloque «Autenticación de la API» | `.env.example` |
| T3 | Dependencia de presentación | `src/coetus/shared/infrastructure/presentation/{__init__.py,api_key.py}` |
| T4 | `app.state.api_key = settings.api_key` | `src/coetus/main.py` |
| T5 | `dependencies=[Depends(require_api_key)]` en los ocho `POST` | 5 ficheros de rutas |
| T6 | Árbol del Shared Kernel | `docs/architecture.md` |
| T7 | Fixture `autouse` sin clave | `tests/conftest.py` |
| T8–T15 | Tests | ver el mapa de abajo |
| T16 | `openapi.yaml` regenerado e idempotente | `openapi.yaml` |
| T17 | Sin migración; contrato y presentación intactos | — |
| T18 | Suite completa + `./init.sh` + este informe | — |

### Los ocho `POST` protegidos

`POST /api/v1/agents`, `POST /api/v1/tasks`, `POST /api/v1/teams/compose`, `POST /api/v1/contracts`,
`POST /api/v1/contracts/draft`, `POST /api/v1/contracts/{contract_id}/units/{unit_id}/artifacts`,
`POST /api/v1/contracts/{contract_id}/units/{unit_id}/deliver`, `POST /api/v1/executions`.

Ningún `GET`, ni `/healthz`, ni `/` declaran la dependencia (comprobado con `grep` y con el test
parametrizado sobre `app.routes`).

## Trazabilidad `R<n>` → test

| R | Test |
|---|---|
| R1 | `tests/config/test_settings.py::TestApiKey::test_reads_the_api_key_from_the_environment` |
| R2 | `tests/config/test_settings.py::TestApiKey::test_defaults_to_no_api_key` |
| R3 | `tests/shared/test_infrastructure/test_api_key.py::TestApiKeyConfigured::test_empty_and_blank_keys_are_not_configured` · `tests/shared/test_presentation/test_api_key_routes.py::TestTheThreeCases::test_without_a_configured_key_a_post_works_as_today` |
| R4 | `tests/shared/test_presentation/test_api_key_routes.py::TestTheThreeCases::test_with_a_configured_key_a_post_without_the_header_is_rejected` |
| R5 | `tests/config/test_settings.py::TestApiKey::test_env_example_documents_the_api_key` |
| R6 | `tests/shared/test_presentation/test_api_key_routes.py::TestEveryMutatingEndpoint::test_with_a_configured_key_every_mutating_endpoint_rejects_the_missing_key` (parametrizado sobre `app.routes`: 8 casos) |
| R7 | `tests/shared/test_presentation/test_api_key_routes.py::TestTheReadsStayOpen::test_with_a_configured_key_the_reads_stay_open` |
| R8 | `tests/shared/test_presentation/test_api_key_routes.py::TestTheReadsStayOpen::test_with_a_configured_key_healthz_and_root_stay_open` |
| R9 | `...::TestTheThreeCases::test_with_a_configured_key_a_post_without_the_header_is_rejected` · `tests/shared/test_infrastructure/test_api_key.py::TestApiKeyMatches::test_matches_rejects_a_missing_header` |
| R10 | `...::TestEveryMutatingEndpoint::test_the_rejection_names_the_header_and_is_the_same_with_or_without_the_header` · `...::TestApiKeyMatches::test_matches_rejects_a_different_key` |
| R11 | `...::TestEveryMutatingEndpoint::test_the_rejection_names_the_header_and_is_the_same_with_or_without_the_header` |
| R12 | `...::TestEveryMutatingEndpoint::test_a_rejected_post_does_not_execute_the_use_case` |
| R13 | `...::TestApiKeyMatches::test_the_comparison_uses_secrets_compare_digest` |
| R14 | `...::TestApiKeyMatches::test_a_non_ascii_key_does_not_raise` |
| R15 | `tests/layout/test_api_key_scope.py::test_the_check_lives_in_the_presentation_layer` |
| R16 | `tests/layout/test_api_key_scope.py::test_the_api_key_never_reaches_domain_or_application` |
| R17 | `tests/layout/test_http_contract.py::test_the_existing_http_contract_is_frozen` (sin cambios) y los `test_presentation/` de agents, tasks, teams y execution (sin cambios) |
| R18 | `tests/layout/test_openapi.py::test_openapi_yaml_matches_the_app_schema` + regeneración manual idempotente (T16) |
| R19 | Verificación manual: `alembic check` sale **0** y `alembic/versions/` no gana ningún fichero (no hay test de suite para ello; `alembic check` necesita base de datos) |
| R20 | `tests/shared/test_presentation/test_api_key_routes.py::TestTheThreeCases` (los tres casos) |
| R21 | `...::TestTheReadsStayOpen::test_with_a_configured_key_the_reads_stay_open` y `..._healthz_and_root_stay_open` |
| R22 | `tests/conftest.py::_no_api_key` (fixture `autouse`) + la suite entera ejecutada con `API_KEY` en el entorno y en `.env` (ver evidencia) |

## Evidencia de verificación

```bash
python -m pytest tests/ -q                 # 788 passed  (757 antes: +31 tests nuevos)
./init.sh                                  # [OK] Entorno listo
ruff check src tests alembic               # All checks passed!
alembic check                              # No new upgrade operations detected. (exit 0)
python scripts/export_openapi.py           # idempotente: la segunda ejecución no cambia el fichero

API_KEY="clave-del-entorno" python -m pytest tests/ -q   # 788 passed
# con API_KEY en .env                                     # 788 passed
```

## Notas y hallazgos

1. **`openapi.yaml`: el diff no es solo la cabecera nueva.** Además del parámetro `X-API-Key` en las
   ocho operaciones `POST` (que es lo que pide R18), la regeneración **reordena las claves
   `required`/`content` del `requestBody`** en cuatro operaciones (`teams/compose`, `contracts`,
   `contracts/draft`, `executions`). Es un artefacto de la propia generación: el fichero anterior
   **no** era lo que genera la app en este entorno. Comprobado de forma reproducible: partiendo de
   las mismas fuentes **sin** la dependencia, `python scripts/export_openapi.py` reproduce el fichero
   anterior **byte a byte**; con la dependencia, `app.openapi()` devuelve `('content', 'required')`
   en esas cuatro operaciones y `('required', 'content')` en las otras tres. No cambia ninguna ruta,
   ningún método, ningún campo ni ningún código de éxito (R17 se mantiene; el orden de claves de un
   YAML no es parte del contrato HTTP), y el fichero queda idempotente (R18) con el test de layout
   como pin. **No se ha editado a mano**: se ha regenerado, como manda el diseño.
2. **El `dependencies=[...]` del decorador corre antes de validar el cuerpo** (R12): un `POST` sin
   clave con un cuerpo inválido responde **401**, no 422. Es lo que se quiere y está fijado por el
   test parametrizado (manda `json={}`).
3. **`secrets.compare_digest` sobre bytes UTF-8** (R13, R14): una clave con `ñ` compara sin
   `TypeError`. El test lo fija y además espía la llamada a `secrets.compare_digest`.
4. **La clave se compara literal** (sin `strip`): el `strip()` solo decide *si hay* clave
   configurada. Fijado por `test_the_configured_key_is_compared_verbatim`.
5. **El ajuste se lee de `app.state.api_key`**, no del singleton `settings` (R15): los tests lo
   cambian sin tocar el entorno y el `getattr(..., "")` deja una app sin el ajuste comportándose como
   hoy.
6. **Nada de `domain/` ni `application/` nombra la clave ni la cabecera** (R16), comprobado por el
   test de layout sobre las cinco capas puras de los cinco módulos.
7. **No hay migración** (R19) y no se ha tocado `llm_api_key` (la clave del modelo es otra cosa).
8. **No se ha marcado la feature como `done` ni se ha hecho `git commit`** (lo decide el reviewer).

## Ficheros tocados

Nuevos: `src/coetus/shared/infrastructure/presentation/{__init__.py,api_key.py}`,
`tests/shared/test_presentation/{__init__.py,test_api_key_routes.py}`,
`tests/shared/test_infrastructure/test_api_key.py`, `tests/layout/test_api_key_scope.py`,
`tests/layout/test_openapi.py`.

Modificados: `src/coetus/config/settings.py`, `src/coetus/main.py`, `.env.example`,
`docs/architecture.md`, `openapi.yaml`, `tests/conftest.py`, `tests/config/test_settings.py`,
`specs/auth-api/tasks.md` y los cinco ficheros de rutas de presentación.
