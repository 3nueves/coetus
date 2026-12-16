# Tasks — Feature #12 `auth-api`

> El `implementer` marca `[x]` cada task al completarla. El `reviewer` rechaza si queda alguna
> `[ ]` sin justificacion documentada.
> Orden sugerido: ajuste (T1–T2) → presentacion (T3–T5) → documentacion (T6) → tests (T7–T15) →
> verificacion (T16–T18).
>
> **Precondiciones**: ninguna. La feature solo añade una dependencia de presentacion, un ajuste y
> tests; no depende de ninguna feature `in_progress`.
>
> Regla de oro: **con `API_KEY` sin configurar, la API responde como hoy**. Si un test existente se
> pone rojo pidiendo clave, la dependencia esta enganchada donde no toca: quitala de ahi, **no**
> añadas la cabecera al test.

## Ajuste

- [x] T1 — Añadir a `src/coetus/config/settings.py` el campo `api_key: str = ""` en el bloque «app»
  (junto a `cors_origins`), con su docstring/porqué en el diseño. Sin tocar `llm_api_key` ni ningún
  otro ajuste. Cubre: R1, R2.
- [x] T2 — Documentar `API_KEY` en `.env.example`, en un bloque nuevo («Autenticación de la API»)
  después del bloque de CORS, con el valor por defecto vacío y el porqué: los `POST` de `/api/v1/...`
  la exigen, las lecturas siguen abiertas, vacía = uso local, y sin clave cualquiera que llegue al
  puerto puede crear contratos, escribir en el disco y gastar dinero en el modelo. Cubre: R5.

## Presentacion

- [x] T3 — Crear `src/coetus/shared/infrastructure/presentation/__init__.py` y
  `src/coetus/shared/infrastructure/presentation/api_key.py` con `API_KEY_HEADER = "X-API-Key"`,
  `API_KEY_INVALID_DETAIL = "falta la cabecera X-API-Key o su valor no es correcto"`, las funciones
  puras `api_key_configured(configured: str) -> bool` (falso si está vacía o solo espacios) y
  `api_key_matches(provided: str | None, configured: str) -> bool` (falso si no hay cabecera;
  `secrets.compare_digest` sobre las dos claves codificadas a **bytes UTF-8**), y la dependencia
  `async def require_api_key(request: Request, x_api_key: Annotated[str | None, Header(alias=API_KEY_HEADER)] = None) -> None`
  que lee `getattr(request.app.state, "api_key", "")`, no hace nada si no hay clave configurada y, si
  la hay y no coincide, lanza `HTTPException(401, detail=API_KEY_INVALID_DETAIL)`. Ni dominio ni
  aplicación: es el fichero de la capa de presentación del kernel. Cubre: R11, R13, R14.
- [x] T4 — Añadir a `src/coetus/main.py` (composition root, junto a `app.state.confidence_threshold`)
  la línea `app.state.api_key = settings.api_key`. No tocar routers, handlers, middleware ni el wiring
  de otros módulos. Cubre: R1.
- [x] T5 — Añadir `dependencies=[Depends(require_api_key)]` a los **ocho** decoradores `POST` (y solo a
  ellos), importando `require_api_key` desde
  `coetus.shared.infrastructure.presentation.api_key`: `agents/.../routes.py` (`POST ""`),
  `tasks/.../routes.py` (`POST ""`), `teams/.../routes.py` (`POST /compose`),
  `execution/.../routes.py` (`POST ""`, `POST /draft`,
  `POST /{contract_id}/units/{unit_id}/artifacts`, `POST /{contract_id}/units/{unit_id}/deliver`) y
  `execution/.../routes_executions.py` (`POST ""`). **No** tocar ningún `GET`, ni `/healthz`, ni `/`,
  ni las firmas de los endpoints, ni sus rutas, ni sus códigos de éxito, ni sus schemas. Cubre: R6,
  R7, R8, R9, R10, R12, R17.

## Documentacion

- [x] T6 — Añadir a `docs/architecture.md` el fichero nuevo al árbol del Shared Kernel
  (`shared/infrastructure/presentation/api_key.py`, junto a `database.py`, `event_bus.py`, `logger.py`,
  `llm_json.py` y `llm_usage.py`). Una línea; nada más del documento cambia. Cubre: R15.

## Tests

- [x] T7 — Ampliar `tests/conftest.py` con un fixture `autouse` que fije `app.state.api_key = ""` para
  cada test (import perezoso de `coetus.main` **dentro** del fixture, para no adelantarse a
  `pytest_configure`), de modo que un `.env` con `API_KEY` en la máquina de quien desarrolla no tumbe
  la suite existente. Cubre: R22.
- [x] T8 — Ampliar `tests/config/test_settings.py` con `test_reads_the_api_key_from_the_environment`
  (`API_KEY` del entorno define `Settings(_env_file=None).api_key`), `test_defaults_to_no_api_key`
  (sin la variable, `""`) y `test_env_example_documents_the_api_key` (`.env.example` declara
  `API_KEY=` y el porqué). Cubre: R1, R2, R5.
- [x] T9 — Crear `tests/shared/test_infrastructure/test_api_key.py` con las funciones puras:
  `test_a_key_with_content_is_configured`, `test_empty_and_blank_keys_are_not_configured`,
  `test_matches_accepts_the_same_key`, `test_matches_rejects_a_different_key`,
  `test_matches_rejects_a_missing_header`, `test_the_comparison_uses_secrets_compare_digest`
  (parchea `secrets.compare_digest` y comprueba que se llama),
  `test_a_non_ascii_key_does_not_raise` (clave con `ñ`: no lanza, devuelve `False`) y
  `test_the_configured_key_is_compared_verbatim` (sin recortar espacios). Cubre: R3, R4, R9, R10, R13,
  R14.
- [x] T10 — Crear `tests/shared/test_presentation/__init__.py` y
  `tests/shared/test_presentation/test_api_key_routes.py` contra la app real con casos de uso falsos y
  `app.dependency_overrides` (como los `test_presentation/` de los módulos): los tres casos de punta a
  punta —`test_without_a_configured_key_a_post_works_as_today` (201),
  `test_with_a_configured_key_a_post_without_the_header_is_rejected` (401),
  `test_with_a_configured_key_a_post_with_the_right_key_works` (201)—, más
  `test_the_app_starts_without_a_configured_key` (el defecto de la suite). Cubre: R3, R4, R9, R20,
  R22.
- [x] T11 — En el mismo fichero, cubrir las lecturas abiertas con clave configurada:
  `test_with_a_configured_key_the_reads_stay_open` (los `GET` de agents, tasks, tasks/{id},
  contracts/{id}, contracts/{id}/units y executions/{id} **no** responden 401),
  `test_with_a_configured_key_healthz_and_root_stay_open` y
  `test_without_a_configured_key_the_reads_work_as_today`. Cubre: R7, R8, R21.
- [x] T12 — En el mismo fichero, `test_with_a_configured_key_every_mutating_endpoint_rejects_the_missing_key`:
  **parametrizado sobre `app.routes`**, recorre todos los `POST` cuyo camino empiece por `/api/v1/`
  (sustituyendo los `{...}` por identificadores de relleno) y comprueba que cada uno responde **401**
  sin la cabecera. Es el test que impide que un `POST` futuro se cuele sin la dependencia. Cubre: R6.
- [x] T13 — En el mismo fichero, `test_the_rejection_names_the_header_and_is_the_same_with_or_without_the_header`
  (el `detail` del 401 nombra `X-API-Key` y es **idéntico** en los dos casos) y
  `test_a_rejected_post_does_not_execute_the_use_case` (el caso de uso falso no recibe **ninguna**
  llamada a `execute`). Cubre: R11, R12.
- [x] T14 — Crear `tests/layout/test_api_key_scope.py` con
  `test_the_check_lives_in_the_presentation_layer` (el módulo `api_key.py` vive bajo
  `shared/infrastructure/presentation/` y su AST importa `fastapi`) y
  `test_the_api_key_never_reaches_domain_or_application` (ningún fichero de ningún `domain/` ni
  `application/` menciona `api_key`, `API_KEY` ni `X-API-Key`). Cubre: R15, R16.
- [x] T15 — Crear `tests/layout/test_openapi.py` con `test_openapi_yaml_matches_the_app_schema`:
  regenera el esquema con `app.openapi()` y el mismo `yaml.dump` que `scripts/export_openapi.py` y lo
  compara con el `openapi.yaml` del repo. Es el pin de la idempotencia. Cubre: R18.

## Verificacion y cierre

- [x] T16 — Regenerar `openapi.yaml` con `python scripts/export_openapi.py` y comprobar la
  **idempotencia**: una segunda ejecución seguida no cambia el fichero. Comprobar que el único cambio
  del documento es el parámetro de cabecera `X-API-Key` en las ocho operaciones `POST`. Cubre: R18.
- [x] T17 — Comprobar que `alembic/versions/` no gana ningún fichero y que `alembic check` sale **0**
  (no hay migración). Comprobar que `tests/layout/test_http_contract.py` sigue verde **sin cambios** y
  que los `test_presentation/` de los cinco módulos siguen verdes sin cambios. Cubre: R17, R19.
- [x] T18 — Ejecutar la suite completa y `./init.sh` con todo verde y documentar el mapa `R<n> → test`
  en `progress/impl_auth-api.md`. Cubre: R1–R22 (trazabilidad).
