# Review — feature #12 `auth-api`

**Veredicto:** APPROVED

Revisión hecha sobre el árbol de trabajo (nada commiteado): `feature_list.json` tiene **una sola**
feature en `in_progress` (#12) y la suite tiene **788 tests**. No he tocado código ni he hecho commit.

## Comandos ejecutados (los he corrido yo)

| Comando | Resultado |
|---|---|
| `python -m pytest tests/ -q` | **788 passed** (1 warning preexistente de starlette) |
| `API_KEY="clave-del-entorno" python -m pytest tests/ -q` | **788 passed** |
| `./init.sh` | `[OK] Entorno listo. Puedes empezar a trabajar.` (exit 0) |
| `python -m ruff check src tests alembic` | `All checks passed!` |
| `.venv/bin/python -m alembic check` | `No new upgrade operations detected.` (exit 0) |
| `.venv/bin/python -m alembic upgrade head` | exit 0 · `alembic current` → `0005_presupuesto (head)` |
| `.venv/bin/python scripts/export_openapi.py` ×2 | `sha256 = 383624d3c438251242b65eab383330ec9aacf734fc0be9b185c4129bcc44ced8` **idéntico** las dos veces |
| `grep -rniE "api_key\|API_KEY\|X-API-Key" src/coetus/*/domain src/coetus/*/application src/coetus/shared/{domain,application}` | **sin coincidencias** (exit 1) |

### Comprobación manual propia (fuera del fixture de la suite)

Script en `/private/var/folders/.../opencode/review_check.py` (fuera del repo, con
`ASGITransport(app=app)` y un caso de uso falso que registra llamadas), ejecutado con `API_KEY`
**sin** definir en el entorno. **16/17** comprobaciones OK:

- `app.state.api_key == ""` por defecto y `POST /api/v1/agents` sin cabecera → **201** con el caso de uso ejecutado.
- `API_KEY` en blanco (`"   "`) → **201** (modo local intacto).
- Con clave: sin cabecera → **401** y caso de uso **no** ejecutado; cabecera incorrecta → **401**;
  cabecera correcta → **201**.
- Los dos 401 devuelven **el mismo cuerpo**: `{"detail": "falta la cabecera X-API-Key o su valor no es correcto"}`.
- `GET /api/v1/agents`, `GET /healthz`, `GET /` → abiertos con clave configurada.
- **Los 8 `POST`** de `/api/v1/` → 401 sin cabecera: `agents`, `tasks`, `teams/compose`, `contracts`,
  `contracts/draft`, `contracts/{id}/units/{id}/artifacts`, `.../deliver`, `executions`.
- Clave con `ñ`/`ü` enviada en bytes UTF-8 → **401, nunca 500** (ver hallazgo 1).

## Trazabilidad requirements ↔ tests

- R1: [x] `tests/config/test_settings.py::TestApiKey::test_reads_the_api_key_from_the_environment` (`Settings(_env_file=None).api_key == "secreta-123"` con `API_KEY` en el entorno)
- R2: [x] `...::test_defaults_to_no_api_key` (`monkeypatch.delenv` + `== ""`)
- R3: [x] `tests/shared/test_infrastructure/test_api_key.py::TestApiKeyConfigured::test_empty_and_blank_keys_are_not_configured` (`""`, `"   "`, `"\t"` → `False`) + `tests/shared/test_presentation/test_api_key_routes.py::TestTheThreeCases::test_without_a_configured_key_a_post_works_as_today` (201 + caso de uso llamado) + mi comprobación manual con `"   "`
- R4: [x] `...::TestTheThreeCases::test_with_a_configured_key_a_post_without_the_header_is_rejected` (401) + `TestEveryMutatingEndpoint` parametrizado
- R5: [x] `tests/config/test_settings.py::TestApiKey::test_env_example_documents_the_api_key` (`.env.example` con `API_KEY=` y `"puede crear contratos"`; leído también a mano, `.env.example:37-46`)
- R6: [x] `...::TestEveryMutatingEndpoint::test_with_a_configured_key_every_mutating_endpoint_rejects_the_missing_key` — parametrizado **sobre `app.routes`**, 8 casos, 401 en cada uno
- R7: [x] `...::TestTheReadsStayOpen::test_with_a_configured_key_the_reads_stay_open` (los 6 `GET` de `/api/v1/`: agents, tasks, tasks/{id}, contracts/{id}, contracts/{id}/units, executions/{id} → 200). Comprobé con `app.routes` que **no hay ningún otro `GET`** de `/api/v1/` sin cubrir
- R8: [x] `...::TestTheReadsStayOpen::test_with_a_configured_key_healthz_and_root_stay_open` (`/healthz`, `/` → 200)
- R9: [x] `...::TestTheThreeCases::test_with_a_configured_key_a_post_without_the_header_is_rejected` (401) + `TestApiKeyMatches::test_matches_rejects_a_missing_header`
- R10: [x] `TestApiKeyMatches::test_matches_rejects_a_different_key` + `...::test_the_rejection_names_the_header_and_is_the_same_with_or_without_the_header` (401 con `"clave-incorrecta"`)
- R11: [x] `...::test_the_rejection_names_the_header_and_is_the_same_with_or_without_the_header` — `without.json() == wrong.json()` y `API_KEY_HEADER in detail`
- R12: [x] `...::test_a_rejected_post_does_not_execute_the_use_case` — `use_case.names == []` tras el 401 (fake que registra llamadas)
- R13: [x] `TestApiKeyMatches::test_the_comparison_uses_secrets_compare_digest` — espía `secrets.compare_digest` y afirma `calls == [(b"secreta", b"secreta")]`
- R14: [x] `TestApiKeyMatches::test_a_non_ascii_key_does_not_raise` (`"clave-con-ñ"` → `False`/`True` sin excepción)
- R15: [x] `tests/layout/test_api_key_scope.py::test_the_check_lives_in_the_presentation_layer` (ruta bajo `shared/infrastructure/presentation/` y el AST importa `fastapi`)
- R16: [x] `...::test_the_api_key_never_reaches_domain_or_application` + **mi grep** sobre las cinco capas puras: sin coincidencias
- R17: [x] `tests/layout/test_http_contract.py::test_the_existing_http_contract_is_frozen` (fichero **sin cambios**, mtime 15-dic 01:50) y los `test_presentation/` de los cinco módulos verdes. Comprobé además que el diff de los 5 ficheros de rutas solo añade `dependencies=[Depends(require_api_key)]` y el import, sin tocar rutas, métodos, schemas ni códigos de éxito
- R18: [x] `tests/layout/test_openapi.py::test_openapi_yaml_matches_the_app_schema` + **idempotencia verificada por mí** (dos generaciones, mismo sha256)
- R19: [x] `.venv/bin/python -m alembic check` → exit 0; `alembic/versions/` no gana ningún fichero de esta feature (`0005_presupuesto.py` es de la #10: revisión `0005_presupuesto`, mtime 21:30, `down_revision = 0004_rectificacion`)
- R20: [x] `TestTheThreeCases` (los tres casos: sin clave 201, con clave sin cabecera 401, con la clave correcta 201)
- R21: [x] `TestTheReadsStayOpen` (lecturas + `/healthz` + `/` con clave configurada)
- R22: [x] `tests/conftest.py::_no_api_key` (fixture `autouse`, import perezoso dentro del fixture) + **788 passed** con `API_KEY` en el entorno. Sin el fixture, un `.env` con `API_KEY` tumbaría los tests existentes

**Ningún `R<n>` queda sin cobertura.**

## Tasks completas

- T1–T18: [x] todas (leído `specs/auth-api/tasks.md`; no queda ninguna `[ ]`). Los nombres de test que pide la spec existen uno a uno (verificado con `pytest -v`: los 8 casos parametrizados, los 6 de `TestApiKeyMatches`, los 4 de `TestTheThreeCases`, los 3 de `TestTheReadsStayOpen`, los 2 de layout).

## Checkpoints

- C1: [x] 788 passed
- C2: [x] `./init.sh` exit 0, `[OK] Entorno listo`
- C3: [x] `grep "print(" src/ --include=*.py` → sin coincidencias
- C4: [x] `grep "TODO\|FIXME" src/ --include=*.py` → sin coincidencias
- C5: [x] `git status` sin `.tmp/.bak/.orig/.swp/.log` ni `~`
- C6: [x] la feature no añade dominio; `tests/layout/test_layer_dependencies.py` verde
- C7: [x] sin imports de `infrastructure/` en `application/` (test de layout verde)
- C8: [x] sin comunicación nueva entre módulos
- C9: [x] N/A (no hay entidades nuevas)
- C10: [x] N/A (no hay excepciones nuevas)
- C11: [x] N/A (no hay DTOs nuevos)
- C12: [x] N/A (no hay commands/queries nuevos)
- C13: [x] N/A (no hay repositorios nuevos)
- C14: [x] N/A (sin nombres nuevos de commands/queries/repos/adapters)
- C15: [x] N/A
- C16: [x] N/A
- C17: [x] el código nuevo no usa logging (`grep` en `shared/infrastructure/presentation/`)
- C18: [x] N/A (nada nuevo en `domain/` ni `application/`)
- C19: [x] R1–R22 trazados arriba
- C20: [x] las 18 tasks en `[x]`
- C21: [x] mapa `R<n> → test` en `progress/impl_auth-api.md`
- C22: [x] N/A: la feature no añade modelos ni columnas
- C23: [x] `.venv/bin/python -m alembic upgrade head` exit 0, en head `0005_presupuesto`
- C24: [x] `openapi.yaml` regenerado y **igual** al que genera la app (test de layout + sha256 estable)

## Hallazgos (ninguno bloquea)

1. **Una `API_KEY` con caracteres no ASCII no se puede usar por HTTP** (observación, no incumple R14).
   Starlette decodifica los bytes de la cabecera como **latin-1**, así que `provided.encode("utf-8")`
   nunca reproduce los bytes UTF-8 de la clave configurada: mandando la clave correcta en bytes UTF-8
   la respuesta es **401**, no 201. Lo he reproducido: `app.state.api_key = "clave-ñ-ü"` y cabecera
   `b"clave-\xc3\xb1-\xc3\xbc"` → 401 (nunca 500). R14 solo exige que **no haya error de servidor**
   —y no lo hay— y `design.md` §4.2 manda esta implementación **literal** (`compare_digest` sobre las
   dos claves codificadas a UTF-8), así que la implementación es fiel a la spec aprobada. Si en el
   futuro se quiere que una clave no ASCII funcione de verdad, hace falta un requirement nuevo
   (p. ej. comparar en latin-1 o documentar en `.env.example` que la clave sea ASCII). No lo he
   contado como R incumplido.
2. **`alembic` y `export_openapi.py` necesitan el `.venv` del proyecto.** Con el intérprete de `pyenv`
   (`python`, sin `asyncpg`) fallan con `ModuleNotFoundError: No module named 'asyncpg'`; con
   `.venv/bin/python` salen 0. Es un detalle de entorno, no del código. El informe no lo menciona.
3. **El diff de `openapi.yaml` frente a HEAD no es solo la cabecera.** Además del parámetro
   `X-API-Key` en las ocho operaciones `POST`, el fichero gana las rutas y schemas de las features
   #9–#11 (p. ej. `/api/v1/contracts/draft`, `ContractDraftResponse`) que **nunca se regeneraron**
   antes. La nota 1 del informe dice que el diff es la cabecera más un reordenado; respecto a HEAD
   hay más. Lo que importa para R17/R18 sí se cumple: el fichero es exactamente lo que genera la app,
   es idempotente, y no cambia ninguna ruta, método, campo ni código de éxito de los endpoints
   existentes (el cambio de la #12 en las rutas es solo `dependencies=[...]`).
4. **`docs/architecture.md`**: la contribución de la #12 es la línea
   `presentation/api_key.py` del árbol del Shared Kernel; el resto del diff frente a HEAD viene de
   las features #10 y #17 sin commitear (`token_usage.py`, `llm_json.py`, `llm_usage.py`, retirada de
   `cache.py`/`exceptions.py`). Nada imputable a esta feature.

## Cambios requeridos

Ninguno.
