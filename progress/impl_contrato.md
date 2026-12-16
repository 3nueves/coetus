# Implementación — Feature #4 `contrato`

> Módulo nuevo `execution/` con las cuatro capas de `docs/architecture.md`. Sin ejecución:
> no hay runner, no se llama a ningún modelo y el `criterio` se guarda como texto.
> Las 39 tasks de `specs/contrato/tasks.md` están marcadas `[x]`.
> Verificación: `./init.sh` en verde (252 tests, 174 previos intactos).

## Trazabilidad `R<n>` → test

| R | Test(s) |
|---|---|
| R1 | `tests/execution/test_use_cases/test_create_contract.py::TestCreateContract::test_creates_the_contract_from_the_composed_team`; `tests/execution/test_presentation/test_contracts_routes.py::TestCreateContractEndpoint::test_creates_the_contract` |
| R2 | `test_create_contract.py::TestCreateContract::test_creates_the_contract_from_the_composed_team` |
| R3 | `tests/execution/test_domain/test_contract_creation.py::TestContractCreation::test_rejects_an_agent_outside_the_team` |
| R4 | `test_contract_creation.py::TestContractCreation::test_builds_a_valid_contract_with_free_artifacts_and_pending_units`; `tests/execution/test_infrastructure/test_contract_repository.py::TestSQLAlchemyContractRepository::test_rejects_a_second_artifact_with_the_same_path` |
| R5 | `test_contract_creation.py::TestContractCreation::test_rejects_an_artifact_with_more_than_one_owner` |
| R6 | `tests/execution/test_domain/test_artifact_status.py::TestArtifactStatus::test_accepts_the_three_valid_states`; `test_contract_creation.py::TestContractCreation::test_builds_a_valid_contract_with_free_artifacts_and_pending_units` |
| R7 | `test_create_contract.py::TestCreateContract::test_rejects_an_unknown_task_without_persisting`; `test_contracts_routes.py::TestCreateContractEndpoint::test_returns_404_when_the_task_does_not_exist` |
| R8 | `test_create_contract.py::TestCreateContract::test_rejects_a_task_without_a_composed_team` |
| R9 | `test_contract_creation.py::TestContractCreation::test_rejects_an_unknown_dependency`; `...::test_rejects_a_self_reference` |
| R10 | `test_contract_creation.py::TestContractCreation::test_rejects_a_cycle`; `tests/execution/test_domain/test_contract_rules.py::TestContractRules::test_rejects_a_cycle` |
| R11 | `test_contract_creation.py::TestContractCreation::test_rejects_an_interface_to_an_unknown_unit`; `...::test_rejects_an_interface_that_produces_and_consumes_the_same_unit` |
| R12 | `test_contract_creation.py::TestContractCreation::test_rejects_an_empty_criterion` |
| R13 | `tests/execution/test_domain/test_contract_registry.py::TestReserveArtifact::test_reserves_an_owned_artifact`; `tests/execution/test_use_cases/test_reserve_artifact.py::TestReserveArtifact::test_reserves_an_artifact_and_publishes_the_event` |
| R14 | `test_contract_registry.py::TestReserveArtifact::test_rejects_an_artifact_owned_by_another_unit`; `test_reserve_artifact.py::TestReserveArtifact::test_rejects_an_artifact_owned_by_another_unit`; `test_contracts_routes.py::TestReserveArtifactEndpoint::test_returns_409_when_the_artifact_is_owned_by_another_unit` |
| R15 | `test_contract_registry.py::TestReserveArtifact::test_rejects_reserving_the_same_artifact_twice`; `test_reserve_artifact.py::TestReserveArtifact::test_rejects_an_artifact_already_reserved`; `test_contracts_routes.py::TestReserveArtifactEndpoint::test_returns_409_when_the_artifact_is_already_reserved` |
| R16 | `test_reserve_artifact.py::TestReserveArtifact::test_loses_the_race_when_the_repository_refuses`; `test_contract_repository.py::TestSQLAlchemyContractRepository::test_reserves_only_while_the_artifact_is_free` |
| R17 | `test_contract_registry.py::TestReserveArtifact::test_assert_can_write_accepts_the_owner_and_rejects_the_rest` |
| R18 | `test_contract_registry.py::TestDeliverUnit::test_delivers_a_reserved_unit`; `test_contract_repository.py::...::test_delivers_only_when_every_artifact_is_reserved` |
| R19 | `test_contract_registry.py::TestDeliverUnit::test_delivers_a_reserved_unit`; `test_deliver_unit.py::TestDeliverUnit::test_delivers_a_reserved_unit_and_publishes_the_event` |
| R20 | `test_deliver_unit.py::TestDeliverUnit::test_has_no_messaging_port_between_agents` |
| R21 | `test_contract_registry.py::TestDeliverUnit::test_rejects_delivering_a_unit_without_reserving`; `test_deliver_unit.py::...::test_rejects_delivering_a_unit_without_reserving`; `test_contracts_routes.py::TestDeliverUnitEndpoint::test_returns_422_when_the_unit_is_not_reserved` |
| R22 | `test_contract_registry.py::TestDeliverUnit::test_rejects_delivering_a_unit_twice`; `test_deliver_unit.py::...::test_rejects_delivering_a_unit_twice`; `test_contracts_routes.py::TestDeliverUnitEndpoint::test_returns_409_when_the_unit_is_already_delivered` |
| R23 | `test_contract_registry.py::TestDeliverUnit::test_keeps_the_declared_structure_after_transitions`; `tests/layout/test_execution_scope.py::test_creation_is_the_only_writer_of_the_structure`; `test_contracts_routes.py::TestContractsRouterScope::test_only_declares_get_and_post` |
| R24 | `TestContractsRouterScope::test_only_declares_get_and_post`; `tests/layout/test_execution_scope.py::test_creation_is_the_only_writer_of_the_structure` |
| R25 | `tests/execution/test_use_cases/test_get_contract.py::TestGetContract`; `test_contracts_routes.py::TestGetContractEndpoint`; `test_contract_repository.py::TestSQLAlchemyContractRepository::test_saves_and_reconstructs_the_aggregate` |
| R26 | `tests/execution/test_use_cases/test_list_units.py::TestListUnits`; `test_contracts_routes.py::TestListUnitsEndpoint`; `test_contract_repository.py::...::test_paginates_units` |
| R27 | `test_create_contract.py::TestCreateContract::test_has_no_classifier_dependency`; `test_execution_scope.py::test_execution_does_not_shell_out_or_call_a_model` |
| R28 | `test_execution_scope.py::test_execution_does_not_import_network_or_processes`; `...::test_execution_does_not_shell_out_or_call_a_model` |
| R29 | `tests/layout/test_http_contract.py::test_the_existing_http_contract_is_frozen`; `...::test_the_execution_routes_do_not_collide_with_the_existing_ones` |
| R30 | `tests/execution/test_domain/test_contract_rules.py::TestContractRulesPurity`; `tests/layout/test_layer_dependencies.py` (ya cubría `execution`) |
| R31 | `test_reserve_artifact.py::...::test_reserves_an_artifact_and_publishes_the_event`; `test_deliver_unit.py::...::test_delivers_a_reserved_unit_and_publishes_the_event` |
| R32 | Toda la suite `tests/execution/**` (SQLite in-memory + fakes, sin red) y `tests/layout/**` |

## Desviación documentada respecto a `tasks.md` (T36)

`T36` enumera el contrato HTTP existente **sin** `POST /api/v1/agents`, pero esa ruta
existe en el repositorio (feature #1, `agents/infrastructure/presentation/routes.py`)
y forma parte del contrato que `R29` pide congelar. Congelar un conjunto incompleto no
congelaría nada. El test `tests/layout/test_http_contract.py` fija por eso el conjunto
**completo** de pares `(método, ruta)` de `agents`, `tasks` y `teams` (6 pares, incluido
`("POST", "/api/v1/agents")`) y comprueba además que las rutas de `execution` no pisan
ninguna. Si el spec debe decir literalmente 5 pares, hay que corregir `R29`/`T36` antes
de tocar el test.

## Notas

- `alembic/versions/0002_contrato.py` encadena con `down_revision = "0001_arranque"`
  (`alembic upgrade head --sql` genera las tres tablas, índices y los dos `UNIQUE`).
- `alembic/env.py` importa también los modelos de `execution`, para que `Base.metadata`
  conozca las tres tablas del contrato: con la migración aplicada, `alembic check` →
  `No new upgrade operations detected.` (exit 0). Sin esa línea, un `revision --autogenerate`
  futuro generaría los `DROP TABLE` de `contracts`, `contract_units` y `contract_artifacts`.
- `R5`: `test_rejects_an_artifact_with_more_than_one_owner` asierta además que la excepción
  **indica el artefacto** (`exc_info.value.path == "src/a.py"`).
- `openapi.yaml` regenerado con `python scripts/export_openapi.py` (solo añade las rutas
  `/api/v1/contracts*`).
- No se toca `tasks/`, `agents/`, `teams/` ni `docs/`.
