# Implementación — Feature #10 `presupuesto`

> Mapa `R<n>` → test. Spec: `specs/presupuesto/{requirements,design,tasks}.md` (R1–R34, T1–T45).
> Suite: **714 tests verdes** (609 de partida + 105 nuevos) y `./init.sh` en verde.
> `ruff check src tests alembic` limpio. `openapi.yaml` regenerado e **idempotente**.
> `alembic upgrade head` (0004 → 0005_presupuesto) + `alembic check` (**exit 0**, «No new
> upgrade operations detected»).

## 1. Ficheros

**Nuevos (shared kernel):**

| Fichero | Qué aporta |
|---|---|
| `shared/domain/token_usage.py` | `TokenUsage` (VO puro: `input_tokens`, `output_tokens`, `total`, `__add__`, `zero()`) |
| `shared/infrastructure/llm_usage.py` | `provider_usage` (lee el bloque `usage`), `estimated_usage` (3 caracteres por token), `CONSERVATIVE_CHARS_PER_TOKEN` |

**Nuevos (dominio de `execution`):** `execution/domain/services/token_budget.py`
(`token_budget_exhausted`, `estimated_cost`, `NO_CEILING`, `TOKENS_PER_MILLION`,
`PRICE_DECIMALS`).

**Nuevos (migración):** `alembic/versions/0005_presupuesto.py`.

**Nuevos (tests):** `tests/shared/{__init__,test_domain/__init__,test_domain/test_token_usage,
test_infrastructure/__init__,test_infrastructure/test_llm_usage}.py`,
`tests/execution/test_domain/test_token_budget.py`.

**Modificados (siempre al final y con valor por defecto):**
`shared/domain/token_usage.py` (nuevo), `execution/domain/value_objects/unit_attempt.py` (`usage`),
`execution/domain/entities/unit_outcome.py` (`TOKEN_BUDGET_EXHAUSTED_REASON` + propiedad
`tokens_spent`), `execution/domain/entities/execution.py` (`tokens_spent` + `record_usage`),
`execution/application/interfaces/execution_repository.py` (`record_usage`),
`execution/application/dtos/agent_run_dto.py`, `execution/application/dtos/execution_dto.py`,
`execution/application/dtos/contract_draft.py` (fichero de la #9),
`execution/application/queries/get_execution.py`, `execution/application/commands/launch_execution.py`,
`execution/application/tasks/run_execution.py` (`max_tokens`, acumulación y corte),
`execution/infrastructure/adapters/{llm_agent_runner,llm_contract_drafter}.py`,
`execution/infrastructure/persistence/models.py`, `execution/infrastructure/repositories/execution_repository.py`,
`execution/infrastructure/presentation/{schemas,deps}.py`,
`tasks/application/dtos/classified_task.py`, `tasks/infrastructure/adapters/llm_task_classifier.py`,
`config/settings.py`, `.env.example`, `main.py`, `docs/architecture.md` (dos líneas en cada árbol),
`openapi.yaml` y los tests que la spec marca como **ampliar**.

**Sin tocar** (la spec lo prohíbe): `src/coetus/agents/`, `src/coetus/teams/`, el resto de
`src/coetus/shared/`, `alembic/env.py` (ya importaba los modelos de `execution`: **verificado**),
`docs/` salvo las cuatro líneas de `docs/architecture.md`,
`tests/layout/test_execution_scope.py` y `tests/layout/test_http_contract.py` (los dos siguen
**verdes sin cambios**, T42).

## 2. Mapa `R<n>` → test

| R | Qué exige | Test |
|---|---|---|
| R1 | Leer `EXECUTION_MAX_TOKENS` del entorno | `tests/config/test_settings.py::TestExecutionMaxTokens::test_reads_the_ceiling_from_the_environment`; `main.py` pasa `max_tokens=settings.execution_max_tokens` a `RunExecution` |
| R2 | `0` significa sin techo | `::TestExecutionMaxTokens::test_defaults_to_a_generous_ceiling` (200000 por defecto); `tests/execution/test_domain/test_token_budget.py::TestTokenBudgetExhausted::test_a_ceiling_of_zero_means_no_ceiling`, `::test_a_negative_ceiling_means_no_ceiling`; `tests/execution/test_use_cases/test_run_execution.py::TestRunExecutionTokenBudget::test_the_ceiling_is_not_checked_when_it_is_zero` |
| R3 | Leer `LLM_PRICE_PER_MILLION_TOKENS` del entorno | `tests/config/test_settings.py::TestLlmPricePerMillionTokens::test_reads_the_price_from_the_environment`, `::test_defaults_to_no_price` |
| R4 | Documentar las dos variables en `.env.example` | `tests/config/test_settings.py::TestBudgetEnvExample::test_env_example_declares_the_ceiling_and_the_price` |
| R5 | Sin precio no se informa coste | `test_token_budget.py::TestEstimatedCost::test_returns_none_without_a_price`; `test_use_cases/test_get_execution.py::TestGetExecutionBudget::test_without_a_price_the_cost_is_null_and_the_tokens_are_still_reported`; `test_presentation/test_executions_routes.py::TestGetExecutionBudgetEndpoint::test_returns_a_null_cost_and_the_tokens_when_there_is_no_price`; `test_use_cases/test_launch_execution.py::TestLaunchExecution::test_the_budget_carries_no_cost_without_a_price` |
| R6 | Coste = tokens × precio / 1 000 000 | `test_token_budget.py::TestEstimatedCost::test_multiplies_the_tokens_by_the_price_over_a_million`, `::test_rounds_to_six_decimals`, `::test_a_zero_cost_with_a_price_and_no_spending`; `TestGetExecutionBudget::test_reports_the_tokens_and_the_estimated_cost_with_a_price` |
| R7 | El adaptador devuelve el uso que reporta el proveedor | `test_infrastructure/test_llm_agent_runner.py::TestLlmAgentRunnerUsage::test_returns_the_usage_the_provider_reports`; `tests/tasks/test_infrastructure/test_llm_task_classifier.py::TestLlmTaskClassifierUsage::test_each_task_of_the_batch_carries_the_usage_the_provider_reports`; `test_infrastructure/test_llm_contract_drafter.py::TestLlmContractDrafterUsage::test_the_draft_carries_the_usage_the_provider_reports` |
| R8 | Si no informa, estima de forma conservadora | `::TestLlmAgentRunnerUsage::test_estimates_when_the_provider_does_not_report_the_usage`, `::test_estimates_when_the_usage_values_are_invalid`, `::test_the_estimation_uses_the_prompt_and_the_response`; `::TestLlmTaskClassifierUsage::test_estimates_the_usage_when_the_provider_does_not_report_it`, `::test_estimates_when_the_usage_values_are_invalid`; `::TestLlmContractDrafterUsage::test_estimates_the_usage_when_the_provider_does_not_report_it`, `::test_estimates_when_the_usage_values_are_invalid` |
| R9 | Estimar como `ceil(caracteres / 3)` | `tests/shared/test_infrastructure/test_llm_usage.py::TestEstimatedUsage::test_estimates_the_least_integer_not_below_the_characters_over_three` (0, 1, 3, 4, 300), `::test_estimates_the_prompt_and_the_response_separately`, `::test_estimates_zero_for_an_empty_text`, `::test_uses_the_conservative_ratio` |
| R10 | El uso viaja en `AgentRunDTO` | `::TestLlmAgentRunnerUsage::test_returns_the_usage_the_provider_reports`, `::test_estimates_when_the_provider_does_not_report_the_usage`; `test_infrastructure/test_llm_agent_runner.py::TestLlmAgentRunnerWrites::test_makes_exactly_one_request_per_unit` (sigue siendo una petición) |
| R11 | El uso viaja en cada `ClassifiedTask` del lote | `::TestLlmTaskClassifierUsage::test_each_task_of_the_batch_carries_the_usage_the_provider_reports`, `::test_the_parsing_and_the_port_contract_do_not_change` |
| R12 | El uso viaja en el `ContractDraft` | `::TestLlmContractDrafterUsage::test_the_draft_carries_the_usage_the_provider_reports`, `::test_the_parsing_and_the_hints_do_not_change` |
| R13 | El uso de cada intento se registra en el intento | `tests/execution/test_domain/test_unit_attempt.py::TestUnitAttemptUsage::test_an_attempt_carries_the_usage_of_its_call`, `::test_the_usage_defaults_to_zero`; `tests/execution/test_use_cases/test_run_execution.py::TestRunExecutionUsage::test_the_original_attempt_and_the_retry_each_record_their_usage` |
| R14 | El gasto de la ejecución suma el uso de sus intentos | `tests/execution/test_domain/test_execution_entity.py::TestExecutionUsage::test_an_execution_starts_with_no_spending`, `::test_recording_usage_accumulates_the_spending`, `::test_recording_usage_refreshes_the_timestamp`; `::TestRunExecutionUsage::test_a_roomy_execution_delivers_every_unit_and_accumulates_the_usage` |
| R15 | El gasto de una unidad es la suma de sus intentos | `tests/execution/test_domain/test_unit_outcome.py::TestUnitOutcomeTokenSpending::test_the_spending_of_a_unit_is_the_sum_of_its_attempts`, `::test_the_spending_of_a_unit_without_attempts_is_zero`, `::test_the_spending_derives_from_the_attempts_and_is_not_a_field` |
| R16 | Al alcanzar el techo, la unidad en curso escala con el motivo | `::TestRunExecutionTokenBudget::test_the_ceiling_escalates_the_unit_in_course_and_stops_the_plan`; `test_token_budget.py::TestTokenBudgetExhausted::test_reaching_the_ceiling_exhausts_it`, `::test_a_spending_above_the_ceiling_exhausts_it`; `test_unit_outcome.py::TestUnitOutcomeTokenSpending::test_the_exhausted_budget_reason_builds_a_valid_escalation`, `::test_the_exhausted_budget_reason_still_needs_a_non_empty_text` |
| R17 | Una unidad escalada por presupuesto para el plan | `::TestRunExecutionTokenBudget::test_the_ceiling_escalates_the_unit_in_course_and_stops_the_plan` (una sola llamada al agente, un solo resultado, ejecución `escalada`) |
| R18 | Con el techo ya agotado, la unidad escala sin pedir nada al agente | `::TestRunExecutionTokenBudget::test_the_ceiling_is_measured_on_the_execution_not_on_the_unit` (la segunda unidad escala con `attempts == []` y sin llamada) |
| R19 | Por debajo del techo, las mismas reglas que sin techo | `::TestRunExecutionTokenBudget::test_the_ceiling_does_not_stop_a_roomy_execution`; `test_token_budget.py::TestTokenBudgetExhausted::test_a_spending_below_the_ceiling_does_not_exhaust_it` |
| R20 | Una unidad que pasa se entrega aunque el techo esté agotado | `::TestRunExecutionTokenBudget::test_a_unit_whose_criterion_passes_is_delivered_though_the_ceiling_is_spent` |
| R21 | El techo se mide sobre el gasto de la ejecución | `::TestRunExecutionTokenBudget::test_the_ceiling_is_measured_on_the_execution_not_on_the_unit` (el gasto lo aporta la unidad anterior) |
| R22 | Persistir el uso de cada intento con su resultado | `test_infrastructure/test_execution_repository.py::TestSQLAlchemyExecutionRepositoryUsage::test_the_usage_of_each_attempt_is_persisted_with_its_outcome`, `::test_an_attempt_without_the_usage_key_is_read_with_zero_usage` |
| R23 | Persistir y reconstruir el gasto acumulado | `::test_the_accumulator_travels_back_and_forth`, `::test_record_usage_updates_the_accumulator`, `::test_an_execution_without_usage_starts_at_zero`, `::test_the_accumulator_matches_the_sum_of_the_attempts`; `::TestRunExecutionUsage::test_the_accumulator_is_persisted_after_every_attempt` |
| R24 | El gasto acumulado llega a la base de datos con su migración | `alembic/versions/0005_presupuesto.py`; `alembic upgrade head` (0004 → 0005) + `alembic check` **exit 0**; `tests/execution/test_infrastructure/test_execution_repository.py::TestSQLAlchemyExecutionRepositoryUsage::*` (esquema nuevo sobre SQLite in-memory) |
| R25 | `GET /executions/{id}` informa de los tokens de la ejecución | `test_use_cases/test_get_execution.py::TestGetExecutionBudget::test_reports_the_tokens_and_the_estimated_cost_with_a_price`; `test_presentation/test_executions_routes.py::TestGetExecutionBudgetEndpoint::test_returns_the_tokens_and_the_cost_of_the_execution_and_of_each_unit`; `test_use_cases/test_launch_execution.py::TestLaunchExecution::test_the_budget_starts_at_zero_with_a_price` (la misma forma al lanzar) |
| R26 | `GET /executions/{id}` informa del coste estimado de la ejecución | `::TestGetExecutionBudget::test_reports_the_tokens_and_the_estimated_cost_with_a_price`; `::TestGetExecutionBudgetEndpoint::test_returns_the_tokens_and_the_cost_of_the_execution_and_of_each_unit`, `::test_returns_a_null_cost_and_the_tokens_when_there_is_no_price` |
| R27 | Informa de los tokens de cada unidad y del uso de cada intento | `::TestGetExecutionBudget::test_reports_the_tokens_and_the_cost_of_each_unit_and_attempt`; `::TestGetExecutionBudgetEndpoint::test_returns_the_tokens_and_the_cost_of_the_execution_and_of_each_unit`; `test_presentation/test_executions_routes.py::TestGetExecutionEndpoint::test_returns_the_attempts_of_each_unit` |
| R28 | Informa del coste estimado de cada unidad | `::TestGetExecutionBudget::test_reports_the_tokens_and_the_cost_of_each_unit_and_attempt`; `::TestGetExecutionBudgetEndpoint::test_returns_the_tokens_and_the_cost_of_the_execution_and_of_each_unit` |
| R29 | Ninguna ruta, método ni campo existente cambia | `tests/layout/test_http_contract.py` (**sin cambios**); `test_executions_routes.py::TestExecutionsRouterScope::test_only_declares_get_and_post`, `::test_declares_exactly_the_two_execution_endpoints`, `::test_the_repair_does_not_add_any_route`; `::TestGetExecutionBudgetEndpoint::test_the_existing_fields_keep_their_name_and_their_meaning`; `openapi.yaml` regenerado dos veces sin cambios (T44) |
| R30 | El dominio de `execution` es puro | `tests/layout/test_layer_dependencies.py` (con `shared` en `MODULES`, T41); `test_token_budget.py::TestTokenBudgetIsPure::test_the_module_imports_no_frameworks_and_no_logging`, `::test_the_two_rules_are_synchronous` |
| R31 | La aplicación de `execution` no importa `httpx` ni `subprocess` | `tests/layout/test_execution_scope.py` (**sin cambios**); `test_use_cases/test_run_execution.py::TestRunExecutionScope::test_does_not_import_network_or_processes` |
| R32 | El VO del uso vive en el shared kernel | `tests/shared/test_domain/test_token_usage.py::TestTokenUsageIsTheSharedVocabulary::test_it_is_the_type_of_the_usage_of_a_classified_task`, `::test_it_is_the_type_of_the_usage_of_a_unit_attempt`, `::test_the_default_of_both_fields_is_the_neutral`; `::TestTokenUsage::test_the_module_is_pure`; `tests/layout/test_layer_dependencies.py` (kernel vigilado) |
| R33 | El corte verificado con fakes, sin red y sin procesos | `test_use_cases/test_run_execution.py::TestRunExecutionTokenBudget::*` y `::TestRunExecutionUsage::*` (fakes de `AgentRunner`, `CriterionVerifier`, `ExecutionRepository` y `EventBus`) |
| R34 | Los tres adaptadores probados con `httpx.MockTransport`, sin red | `::TestLlmAgentRunnerUsage::*` (`test_infrastructure/test_llm_agent_runner.py`), `::TestLlmTaskClassifierUsage::*` (`tests/tasks/test_infrastructure/test_llm_task_classifier.py`), `::TestLlmContractDrafterUsage::*` (`test_infrastructure/test_llm_contract_drafter.py`) |

## 3. Verificación (T43–T45)

```bash
./init.sh                                  # [OK] Entorno listo (714 tests verdes)
ruff check src tests alembic               # All checks passed!
.venv/bin/alembic upgrade head             # 0004_rectificacion → 0005_presupuesto
.venv/bin/alembic check                    # exit 0, «No new upgrade operations detected»
.venv/bin/python scripts/export_openapi.py # idempotente (dos ejecuciones, mismo fichero)
```

- `alembic/env.py` **no se toca**: ya importa `coetus.execution.infrastructure.persistence.models`
  (verificado en T43); `alembic check` sale 0 porque el `server_default` de la migración no se
  declara en el modelo (misma convención que la #4 y la #5).
- `alembic upgrade head` se ejecutó contra el PostgreSQL del entorno (`localhost:5432`): la columna
  `tokens_spent` (JSON, `NOT NULL`) queda aplicada sobre la cadena de la #6.
- `openapi.yaml` cambia **solo** con campos nuevos: `TokenUsageResponse` y los campos `tokens`,
  `estimated_cost` y `usage` de `ExecutionResponse`, `UnitOutcomeResponse` y `UnitAttemptResponse`.
  El `diff` no muestra **ninguna** línea eliminada: ninguna ruta, método ni campo existente cambia.
- `alembic` y `scripts/export_openapi.py` se ejecutan con `.venv/bin/python` porque el intérprete
  global del arnés no tiene `asyncpg` (la suite de tests sí corre en el global, con SQLite).

## 4. Desviaciones (ajustes documentados, sin cambiar el diseño)

1. **Tests existentes que afirmaban formas exhaustivas y que la spec manda ampliar.** El diseño
   dice que la única línea de test que cambia es `MODULES`; en la práctica hay varios tests que
   fijaban un **conjunto exacto** (de parámetros o de claves JSON) y que crecen por diseño. Ninguno
   pierde su intención: se les añade lo nuevo.
   - `tests/execution/test_use_cases/test_run_execution.py`:
     `InMemoryExecutionRepository` implementa `record_usage` (T32 y §13.1 del design);
     `TestRunExecutionScope::test_needs_both_ports_and_a_commit_function` suma `max_tokens`;
     `TestRunExecutionHappyPath::test_commits_after_every_unit` refleja el commit nuevo que
     `_record_usage` hace **después de cada intento** (T13: «persistirlo con
     `execution_repository.record_usage(...)` y confirmar con `_commit()`»).
   - `tests/execution/test_use_cases/test_launch_execution.py::TestLaunchExecutionScope::test_does_not_need_an_event_bus`
     suma `price_per_million_tokens` (T12).
   - `tests/execution/test_use_cases/test_get_execution.py::TestGetExecution::test_is_read_only`
     suma `price_per_million_tokens` (T11/T39).
   - `tests/execution/test_presentation/test_executions_routes.py::TestGetExecutionEndpoint::test_returns_the_attempts_of_each_unit`
     suma el `usage` de cada intento (T20/T40).
2. **Dos tests comparaban DTOs completos y ahora difieren en el uso (no en el parseo).** El
   contenido con vallas markdown es más largo que el plano, así que su **estimación** de tokens de
   salida es mayor: el uso es un dato distinto por diseño. Se comparan los campos parseados, que es
   lo que esos tests fijan.
   - `tests/tasks/test_infrastructure/test_llm_task_classifier_fences.py::TestResponseFences::test_fenced_and_plain_json_are_parsed_the_same`
     (fichero no listado en `tasks.md`; cambio mínimo y justificado).
   - `tests/execution/test_infrastructure/test_llm_contract_drafter.py::TestLlmContractDrafterParsing::test_parses_the_json_with_and_without_fences`
     (T38).
3. **El ayudante de serialización del repositorio (`_usage_dict` / `_usage_from_dict`) es
   `@staticmethod` y se referencia por la clase desde los otros `@staticmethod`.** El design escribe
   `self._usage_dict(tokens_spent)` dentro de métodos de instancia (que es como se usa en `save` y
   en `record_usage`); `_outcome_model` y `_model_to_entity` son estáticos y no tienen `self`, así
   que llaman `SQLAlchemyExecutionRepository._usage_dict(...)`. Mismo comportamiento, sin duplicar.
4. **`provider_usage` rechaza los booleanos.** En JSON `true` llega como `bool`, que en Python es
   `int`: sin excluirlo, un `"prompt_tokens": true` contaría como 1 token. La spec pide «un entero
   no negativo», y un booleano no lo es: se estima.
5. **Un fallo del agente registra uso cero y no dispara `_record_usage`** (§2.7 del design): el
   acumulador se queda como estaba y el commit del intento no ocurre. Lo fija
   `TestRunExecutionUsage::test_a_failed_agent_records_no_usage`.
