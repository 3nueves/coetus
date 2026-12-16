# Review — feature #10 `presupuesto`

**Veredicto:** APPROVED

> Revisión independiente contra `specs/presupuesto/{requirements,design,tasks}.md` (R1–R34,
> T1–T45), `docs/{architecture,conventions,tech_stack,specs}.md`, `CHECKPOINTS.md` y
> `progress/impl_presupuesto.md`. Todo lo de abajo se ha **reproducido a mano** (comandos
> ejecutados y tests leídos), no copiado del informe del implementer.

## Verificación ejecutada (items 12 y 13)

| Comando | Resultado |
|---|---|
| `./init.sh` | Verde, `714 passed`, `[OK] Entorno listo` (exit 0) |
| `pytest tests/ -q` | `714 passed, 1 warning in 3.06s` (609 de partida + 105 nuevos) |
| `ruff check src tests alembic` | `All checks passed!` |
| `python3 scripts/export_openapi.py` | Falla en el intérprete global: `ModuleNotFoundError: No module named 'asyncpg'` (el `create_app()` abre el engine al importar) |
| `.venv/bin/python scripts/export_openapi.py` ×2 | Idempotente: md5 `0d601fcd…` antes, después de la 1.ª y después de la 2.ª corrida |
| `git diff --stat openapi.yaml` | `182 insertions(+)`, **0 deletions** (`git diff openapi.yaml \| grep -c '^-[^-]'` → `0`) |
| `.venv/bin/alembic upgrade head` | exit 0 (`0005_presupuesto` es head) |
| `.venv/bin/alembic check` | `No new upgrade operations detected.` (exit 0) |
| Columna en PostgreSQL | `tokens_spent \| json \| NO \| '{"input_tokens": 0, "output_tokens": 0}'::json` |
| Red en la suite | Ningún test sale a la red: los `httpx.AsyncClient` de tests usan `ASGITransport` (in-process) o `httpx.MockTransport`; el único `subprocess` es el verificador de comandos que ya existía |

## Trazabilidad requirements ↔ tests

- R1: [x] `tests/config/test_settings.py::TestExecutionMaxTokens::test_reads_the_ceiling_from_the_environment`; wiring en `main.py:92` (`max_tokens=settings.execution_max_tokens`)
- R2: [x] `test_token_budget.py::TestTokenBudgetExhausted::test_a_ceiling_of_zero_means_no_ceiling` y `::test_a_negative_ceiling_means_no_ceiling`; `test_run_execution.py::TestRunExecutionTokenBudget::test_the_ceiling_is_not_checked_when_it_is_zero`
- R3: [x] `test_settings.py::TestLlmPricePerMillionTokens::test_reads_the_price_from_the_environment`
- R4: [x] `test_settings.py::TestBudgetEnvExample::test_env_example_declares_the_ceiling_and_the_price` (asertos literales sobre `.env.example`)
- R5: [x] (NO DEBE) `test_token_budget.py::TestEstimatedCost::test_returns_none_without_a_price`; `test_get_execution.py::TestGetExecutionBudget::test_without_a_price_the_cost_is_null_and_the_tokens_are_still_reported`; `test_executions_routes.py::TestGetExecutionBudgetEndpoint::test_returns_a_null_cost_and_the_tokens_when_there_is_no_price` (`estimated_cost is None` en los dos niveles); `test_launch_execution.py::test_the_budget_carries_no_cost_without_a_price`
- R6: [x] `TestEstimatedCost::test_multiplies_the_tokens_by_the_price_over_a_million` (0.00045), `::test_rounds_to_six_decimals` (2.469134), `::test_a_zero_cost_with_a_price_and_no_spending`
- R7: [x] `test_llm_agent_runner.py::TestLlmAgentRunnerUsage::test_returns_the_usage_the_provider_reports`; `tests/tasks/.../test_llm_task_classifier.py::TestLlmTaskClassifierUsage::test_each_task_of_the_batch_carries_the_usage_the_provider_reports`; `test_llm_contract_drafter.py::TestLlmContractDrafterUsage::test_the_draft_carries_the_usage_the_provider_reports`
- R8: [x] `::test_estimates_when_the_provider_does_not_report_the_usage` y `::test_estimates_when_the_usage_values_are_invalid` (parametrizados: string, negativo, incompleto, `{}`) en los **tres** adaptadores
- R9: [x] `tests/shared/test_infrastructure/test_llm_usage.py::TestEstimatedUsage::test_estimates_the_least_integer_not_below_the_characters_over_three` (0→0, 1→1, 3→1, 4→2, 300→100), `::test_uses_the_conservative_ratio`
- R10: [x] `TestLlmAgentRunnerUsage::test_returns_the_usage_the_provider_reports` (+ `TestLlmAgentRunnerWrites::test_makes_exactly_one_request_per_unit`)
- R11: [x] `TestLlmTaskClassifierUsage::test_each_task_of_the_batch_carries_the_usage_the_provider_reports` (cada tarea del lote) y `::test_the_parsing_and_the_port_contract_do_not_change`
- R12: [x] `TestLlmContractDrafterUsage::test_the_draft_carries_the_usage_the_provider_reports` y `::test_the_parsing_and_the_hints_do_not_change`
- R13: [x] `test_unit_attempt.py::TestUnitAttemptUsage::test_an_attempt_carries_the_usage_of_its_call` y `::test_the_usage_defaults_to_zero`; `test_run_execution.py::TestRunExecutionUsage::test_the_original_attempt_and_the_retry_each_record_their_usage`
- R14: [x] `test_execution_entity.py::TestExecutionUsage::*` (arranca en cero, acumula, fuera de `en_curso` lanza); `TestRunExecutionUsage::test_a_roomy_execution_delivers_every_unit_and_accumulates_the_usage` (`tokens_spent == TokenUsage(300, 150)`)
- R15: [x] `test_unit_outcome.py::TestUnitOutcomeTokenSpending::test_the_spending_of_a_unit_is_the_sum_of_its_attempts`, `::test_the_spending_of_a_unit_without_attempts_is_zero`, `::test_the_spending_derives_from_the_attempts_and_is_not_a_field` (no es campo)
- R16: [x] `TestRunExecutionTokenBudget::test_the_ceiling_escalates_the_unit_in_course_and_stops_the_plan` (motivo `TOKEN_BUDGET_EXHAUSTED_REASON`, `!=` el de reintentos); `TestTokenBudgetExhausted::test_reaching_the_ceiling_exhausts_it`; `TestUnitOutcomeTokenSpending::test_the_exhausted_budget_reason_builds_a_valid_escalation`
- R17: [x] (NO DEBE) `test_the_ceiling_escalates_the_unit_in_course_and_stops_the_plan`: `runner.contexts == ["u1"]` (una sola llamada), `outcomes == ["u1"]`, `attempts == ["original"]`, `status == escalada`, `UnitRepaired == []`
- R18: [x] (NO DEBE) `test_the_ceiling_is_measured_on_the_execution_not_on_the_unit`: la 2.ª unidad escala con `attempts == []`, `tokens.total == 0` y `runner.contexts == ["u1"]`
- R19: [x] `TestRunExecutionTokenBudget::test_the_ceiling_does_not_stop_a_roomy_execution` (repara con `["original","n1"]`); `TestTokenBudgetExhausted::test_a_spending_below_the_ceiling_does_not_exhaust_it`
- R20: [x] `TestRunExecutionTokenBudget::test_a_unit_whose_criterion_passes_is_delivered_though_the_ceiling_is_spent` (uso 150 == techo 150 → agotado, y la unidad queda `entregada`)
- R21: [x] `test_the_ceiling_is_measured_on_the_execution_not_on_the_unit` (el gasto lo aporta la unidad anterior; la unidad en curso tiene gasto 0 y aun así escala)
- R22: [x] `test_execution_repository.py::TestSQLAlchemyExecutionRepositoryUsage::test_the_usage_of_each_attempt_is_persisted_with_its_outcome` y `::test_an_attempt_without_the_usage_key_is_read_with_zero_usage` (fila antigua sin `usage`)
- R23: [x] `::test_the_accumulator_travels_back_and_forth`, `::test_record_usage_updates_the_accumulator`, `::test_an_execution_without_usage_starts_at_zero`, `::test_the_accumulator_matches_the_sum_of_the_attempts`; `TestRunExecutionUsage::test_the_accumulator_is_persisted_after_every_attempt`
- R24: [x] `alembic/versions/0005_presupuesto.py` + `alembic upgrade head` + `alembic check` exit 0 + columna verificada en PostgreSQL; los tests del repositorio ejercitan el esquema nuevo sobre SQLite in-memory
- R25: [x] `TestGetExecutionBudget::test_reports_the_tokens_and_the_estimated_cost_with_a_price`; `TestGetExecutionBudgetEndpoint::test_returns_the_tokens_and_the_cost_of_the_execution_and_of_each_unit`; `test_launch_execution.py::test_the_budget_starts_at_zero_with_a_price`
- R26: [x] los dos anteriores + `TestGetExecutionBudgetEndpoint::test_returns_a_null_cost_and_the_tokens_when_there_is_no_price`
- R27: [x] `TestGetExecutionBudget::test_reports_the_tokens_and_the_cost_of_each_unit_and_attempt` (`[1500]`, `[150, 300]`); `TestGetExecutionEndpoint::test_returns_the_attempts_of_each_unit` (con `usage` por intento)
- R28: [x] `TestGetExecutionBudget::test_reports_the_tokens_and_the_cost_of_each_unit_and_attempt` (0.00045 / 0.000135) y `TestGetExecutionBudgetEndpoint::…_of_each_unit`
- R29: [x] (NO DEBE) `tests/layout/test_http_contract.py` **sin tocar** y verde; `TestExecutionsRouterScope::test_only_declares_get_and_post` / `::test_declares_exactly_the_two_execution_endpoints` / `::test_the_repair_does_not_add_any_route`; `TestGetExecutionBudgetEndpoint::test_the_existing_fields_keep_their_name_and_their_meaning`; `openapi.yaml` con **0 líneas eliminadas**
- R30: [x] `tests/layout/test_layer_dependencies.py` con `"shared"` en `MODULES` (verde); `TestTokenBudgetIsPure::test_the_two_rules_are_synchronous` y `::test_the_module_imports_no_frameworks_and_no_logging`
- R31: [x] (NO DEBE) `tests/layout/test_execution_scope.py` **sin cambios respecto a #10** y verde; `TestRunExecutionScope::test_does_not_import_network_or_processes`; `grep httpx|subprocess` en `execution/application` y `execution/domain` → vacío
- R32: [x] `tests/shared/test_domain/test_token_usage.py::TestTokenUsageIsTheSharedVocabulary::test_it_is_the_type_of_the_usage_of_a_classified_task` / `::test_it_is_the_type_of_the_usage_of_a_unit_attempt` (`get_type_hints(...)["usage"] is TokenUsage`); `::test_the_module_is_pure`; `grep -rn "class TokenUsage" src/` → **una sola** definición (`shared/domain/token_usage.py`)
- R33: [x] `TestRunExecutionTokenBudget::*` y `TestRunExecutionUsage::*` con fakes de `AgentRunner`, `CriterionVerifier`, `ExecutionRepository` y `EventBus`
- R34: [x] `TestLlmAgentRunnerUsage`, `TestLlmTaskClassifierUsage` y `TestLlmContractDrafterUsage`, los tres con `httpx.MockTransport`

## Tasks completas

T1–T45: [x] (leídas una a una en `specs/presupuesto/tasks.md`; ninguna en `[ ]`). Los nombres de
test que pide la spec existen (T25–T42), `T43`–`T45` reproducidas arriba.

## Checkpoints

- C1: [x] `pytest tests/ -q` → 714 passed, 0 fallos
- C2: [x] `./init.sh` → `[OK] Entorno listo` (exit 0)
- C3: [x] `grep -rn "^\s*print(" src/` → sin resultados
- C4: [x] `grep -rn "TODO|FIXME|XXX" src/ tests/ alembic/` → sin resultados
- C5: [x] Sin temporales: `git status --short` solo muestra los ficheros de la feature; no hay `*.tmp`/`*.bak`
- C6: [x] Dominio puro: `test_layer_dependencies.py` (con `shared`) + `TestTokenBudgetIsPure`
- C7: [x] `execution/application` no importa `infrastructure/` (mismo test de capas); los adaptadores entran por puertos
- C8: [x] El vocabulario compartido vive en el kernel (`TokenUsage`), no por importación cruzada `tasks`↔`execution` (R32)
- C9: [x] `Execution` `@dataclass`; `TokenUsage`, `UnitAttempt`, `UnitOutcome`, `AgentRunDTO` `@dataclass(frozen=True)`
- C10: [x] `TokenUsage` usa `ValidationError` del kernel; el corte reutiliza `ExecutionAlreadyStartedError`/`EmptyEscalationReasonError`
- C11: [x] `TokenUsageDTO` `@dataclass(frozen=True)` con primitivos
- C12: [x] `GetExecution.execute` no publica eventos (y `test_is_read_only`); `LaunchExecution.execute` tampoco
- C13: [x] `SQLAlchemyExecutionRepository` implementa el port ABC (incluido `record_usage`)
- C14: [x] `SQLAlchemy*`, `Llm*`; `token_budget_exhausted`/`estimated_cost` (reglas puras, sin colisión con `repair.py`)
- C15: [x] DTO nuevo con sufijo `DTO` (`TokenUsageDTO`)
- C16: [x] No hay handlers nuevos
- C17: [x] Los adaptadores usan `get_logger(__name__)`; no se añade logging nuevo
- C18: [x] `grep "import logging|structlog"` en `execution/{domain,application}` y `shared/{domain,application}` → vacío
- C19: [x] R1–R34 con al menos un test concreto (tabla de arriba)
- C20: [x] Todas las tasks `[x]`
- C21: [x] Mapa `R<n>` → test en `progress/impl_presupuesto.md` §2 (contrastado; sin discrepancias)
- C22: [x] `alembic/versions/0005_presupuesto.py` existe y aplica la columna
- C23: [x] `alembic upgrade head` exit 0; `alembic check` exit 0
- C24: [x] `openapi.yaml` regenerado e idempotente (md5 idéntico en dos corridas), solo campos nuevos

## Comprobación de los puntos finos pedidos

1. **El uso lo traen los tres adaptadores sin romper sus DTOs.** `AgentRunDTO.usage`,
   `ClassifiedTask.usage` y `ContractDraft.usage` se añaden **al final y con
   `field(default_factory=TokenUsage.zero)`** (`agent_run_dto.py:9`, `classified_task.py:17`,
   `contract_draft.py:14`): las construcciones previas siguen válidas. `_usage(response, prompt)`
   se llama **después** de `_parse` en los tres (`llm_agent_runner.py:152-153`,
   `llm_contract_drafter.py:189-192`, `llm_task_classifier.py:132-135`), de modo que una respuesta
   rota sigue dando el mismo error tolerante. Sin uso del proveedor → `estimated_usage` con
   `CONSERVATIVE_CHARS_PER_TOKEN = 3` (`llm_usage.py:7,36`), documentado en `.env.example` y §2.3.
2. **VO en el kernel, sin duplicar.** Una sola definición (`shared/domain/token_usage.py`); los
   dos módulos lo importan (grep de imports: 18 ficheros, ninguno redefine).
3. **Acumulación y corte puros.** `token_budget_exhausted`/`estimated_cost` síncronas y sin IO;
   `Execution.record_usage` y `UnitOutcome.tokens_spent` en dominio; la aplicación no importa
   `httpx` ni `subprocess` (grep + tests de layout).
4. **El corte sobre el gasto de la ejecución (R21).** `run_execution.py:178,236` consultan
   `execution.tokens_spent`, no los intentos de la unidad; el test lo fija con una 2.ª unidad de
   gasto 0 que escala.
5. **R20 (caso fino).** En `run_execution.py:224-225` la entrega por criterio superado va **antes**
   de la comprobación del techo: con techo 150 y uso 150 (agotado) la unidad queda `entregada`
   (`test_a_unit_whose_criterion_passes_is_delivered_though_the_ceiling_is_spent`, que además
   verifica que no se ejecuta ninguna unidad más).
6. **Al agotarse (R16/R17/R18).** Doble comprobación (antes del bucle y tras un intento fallido,
   `run_execution.py:178` y `:236`), mismo motivo, orden de escaladas intacto (interfaz → tokens →
   techo global → presupuesto por unidad) y `break` en `execute` (línea 130).
7. **`EXECUTION_MAX_TOKENS=0` sin techo** y **sin precio sin coste**; con precio
   `tokens × precio / 1e6` redondeado a 6 decimales.
8. **Migración** `0005_presupuesto` (`down_revision = "0004_rectificacion"`), aplicada y sin
   operaciones pendientes; `alembic/env.py` ya importaba los modelos de `execution` (línea 21).
9. **Respuesta**: `tokens` y `estimated_cost` por ejecución, por unidad y `usage` por intento;
   `openapi.yaml` con 0 líneas eliminadas.

## Hallazgos (no bloquean)

1. **`tests/layout/test_execution_scope.py` aparece modificado en `git status`**, pero el cambio
   (`assert network == ["llm_agent_runner.py", "llm_contract_drafter.py"]`) es de la **#9** y está
   documentado y aprobado en `progress/review_contrato-asistido.md:73-74` y
   `progress/impl_contrato-asistido.md:93-101`. Respecto a la #10 el fichero está **sin tocar**:
   T42 se cumple.
2. **Desviaciones del implementer (§4 del informe), todas razonables y documentadas:** los tests
   que fijaban conjuntos exactos crecen por diseño (parámetros de `RunExecution`,
   `GetExecution`, `LaunchExecution`, claves del JSON de intentos, diario de commits y la igualdad
   de DTOs completos de los adaptadores). He leído las dos "igualdades de DTO" ajustadas
   (`test_llm_task_classifier_fences.py:66-72` y
   `test_llm_contract_drafter.py:294-295`) y **siguen comparando los campos parseados**, que es lo
   que fijaban; no se ha debilitado ninguna aserción.
3. **La comprobación del techo al empezar la unidad ocurre después de reservar sus artefactos**
   (`_run_unit` → `_reserve` antes de `_run_with_repair`). No rompe R18 (no se le pide nada al
   agente) y no filtra reservas: el `finally` de `execute` libera los reservados colgados.
4. **`provider_usage` excluye los booleanos** (`llm_usage.py:32`): coherente con «un entero no
   negativo» y cubierto por `test_estimates_when_the_usage_values_are_invalid`
   (`{"prompt_tokens": True, …}` en el redactor).
5. **Entorno, no defecto:** `scripts/export_openapi.py` y `alembic` necesitan `.venv/bin/python`
   porque el intérprete global del arnés no tiene `asyncpg`. `./init.sh` y la suite corren en el
   global con SQLite y salen verdes; no afecta a la feature.

## Cambios requeridos

Ninguno.
