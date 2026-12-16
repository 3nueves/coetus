# Tasks — Feature #7 `ajustes-ejecucion-real`

> Pasos discretos en orden. El `implementer` marca `[x]` cada task al completarla. El `reviewer`
> rechaza si queda alguna `[ ]` sin justificación documentada.
>
> Trazabilidad `R<n>` ↔ test en `progress/impl_ajustes-ejecucion-real.md`. Las tres correcciones se
> implementan en este orden: **dominio → aplicación → infraestructura → presentación → tests de capa**.

## Corrección 1 — El artefacto de la interfaz

- [x] T1 — Añadir `artifact: str = ""` (al final y con defecto) a `InterfaceDeclaration` en `src/coetus/execution/domain/value_objects/interface_declaration.py`, sin cambiar sus invariantes actuales. Cubre: R1, R9.
- [x] T2 — Añadir `release()` (`reservado → libre`) a `Artifact` en `src/coetus/execution/domain/entities/artifact.py`. Cubre: R14, R19.
- [x] T3 — Añadir `InterfaceArtifactNotOwnedError(ValidationError)` a `src/coetus/execution/domain/exceptions/contract.py`, con `unit_id` y `path`. Cubre: R3.
- [x] T4 — En `Contract.__post_init__` (`src/coetus/execution/domain/entities/contract.py`), tras las validaciones actuales de `produces`/`consumes`: resolver el artefacto vacío al **primero** de la unidad productora, validar que pertenece a esa unidad y reconstruir `self.interfaces` con `dataclasses.replace`. Cubre: R1, R2, R3, R9.
- [x] T5 — Añadir `Contract.release_reserved_artifacts() -> list[str]` en `contract.py`: devuelve a `libre` los artefactos `reservado` de las unidades no entregadas y añade **una línea por unidad** al handoff. Cubre: R14, R15, R16, R19.
- [x] T6 — Añadir `tests/execution/test_domain/test_interface_declaration.py`: el VO guarda el artefacto; sin artefacto el defecto es `""`; la firma vacía y `produces == consumes` siguen rechazándose; es inmutable. Cubre: R1, R9.
- [x] T7 — Ampliar `tests/execution/test_domain/test_contract_creation.py`: artefacto vacío → el primero de la unidad productora; artefacto explícito válido → se conserva; artefacto de otra unidad → `InterfaceArtifactNotOwnedError`; `produces` desconocido → sigue `UnknownInterfaceUnitError`; la resolución es idempotente. Cubre: R1, R2, R3, R9.
- [x] T8 — Ampliar `tests/execution/test_domain/test_contract_registry.py`: `release_reserved_artifacts` libera los reservados de la unidad no entregada, deja intactos los de una entregada, añade una línea por unidad, devuelve `[]` sin reservas y no cambia la estructura declarada. Cubre: R14, R15, R16, R19.
- [x] T9 — Ampliar `tests/execution/test_domain/test_agent_context.py`: el contexto (construido desde un `Contract`) lleva el artefacto de cada interfaz; sigue sin llevar título, agente ni criterio de las otras unidades; el artefacto de la interfaz es la única ruta ajena. Cubre: R6, R8.
- [x] T10 — Añadir `artifact: str | None = None` a `InterfaceDraft` en `src/coetus/execution/application/dtos/unit_draft.py`. Cubre: R2, R4.
- [x] T11 — Añadir `artifact: str` a `InterfaceResult` y pasarlo en `ContractResult.from_entity` (`src/coetus/execution/application/dtos/contract_result.py`). Cubre: R1, R20.
- [x] T12 — En `CreateContract.execute` (`src/coetus/execution/application/commands/create_contract.py`), pasar `artifact=interface.artifact or ""` al construir cada `InterfaceDeclaration`. Cubre: R2, R4.
- [x] T13 — Añadir el método abstracto `release_reserved_artifacts(contract_id) -> list[str]` a `ContractRepository` (`src/coetus/execution/application/interfaces/contract_repository.py`). Cubre: R18, R19, R21.
- [x] T14 — En `RunExecution.execute` (`src/coetus/execution/application/tasks/run_execution.py`), llamar a `self._contract_repo.release_reserved_artifacts(contract.id)` en el `finally`, tras `finish()` y antes del `commit` y de `_publish_execution_finished`. Cubre: R14, R18.
- [x] T15 — Ampliar `tests/execution/test_use_cases/test_create_contract.py`: sin artefacto → el primero de la unidad productora; con artefacto → se respeta; el DTO de salida lleva el artefacto. Cubre: R1, R2, R4.
- [x] T16 — Ampliar `tests/execution/test_use_cases/test_run_execution.py`: (a) implementar `release_reserved_artifacts` en `InMemoryContractRepository`; (b) una ejecución con unidad fallida/escalada deja sus artefactos en `libre` y añade la línea; (c) una ejecución **posterior** vuelve a reservar y entregar; (d) una ejecución completa no escribe ninguna línea de liberación; (e) los artefactos de una unidad ya entregada no se tocan; (f) el número de commits no cambia; (g) actualizar las aserciones listadas en `design.md` §10.1. Cubre: R13, R14, R15, R16, R17, R18, R23, R24.
- [x] T17 — En `SQLAlchemyContractRepository` (`src/coetus/execution/infrastructure/repositories/contract_repository.py`): guardar `"artifact"` en el JSON de interfaces, leerlo con `item.get("artifact", "")` e implementar `release_reserved_artifacts` (cargar el contrato, aplicar la transición de dominio y persistir artefactos + handoff en la misma transacción). Cubre: R5, R14, R16, R18, R19.
- [x] T18 — En `tests/execution/test_infrastructure/test_contract_repository.py`: el artefacto de la interfaz sobrevive al viaje de ida y vuelta; un contrato sin la clave `artifact` se lee y el `Contract` lo resuelve; `release_reserved_artifacts` pasa los reservados a `libre`, escribe la línea y devuelve `[]` cuando no hay nada que liberar. Cubre: R5, R14, R16, R19.
- [x] T19 — En `LlmAgentRunner._context_payload` (`src/coetus/execution/infrastructure/adapters/llm_agent_runner.py`), añadir `"artefacto": interface.artifact` a cada interfaz del payload. Cubre: R7.
- [x] T20 — Ampliar `tests/execution/test_infrastructure/test_llm_agent_runner.py`: el cuerpo de la petición lleva `artefacto` en cada interfaz; sigue siendo una petición por intento. Cubre: R7, R23.
- [x] T21 — En `InterfaceRequest` (`src/coetus/execution/infrastructure/presentation/schemas.py`) añadir `artifact: str | None = Field(default=None, max_length=512)` y en `InterfaceResponse` añadir `artifact: str`; pasarlo en `ContractResponse.from_dto`. Cubre: R4, R20.
- [x] T22 — En `routes.py` (`POST /api/v1/contracts`), pasar `artifact=interface.artifact` al `InterfaceDraft`. Cubre: R4.
- [x] T23 — Ampliar `tests/execution/test_presentation/test_contracts_routes.py`: sin `artifact` → 201 con el artefacto resuelto; con `artifact` → se respeta; `GET` devuelve el artefacto; el router sigue con `GET` y `POST`; actualizar el constructor `_contract_result` (`design.md` §10.1). Cubre: R4, R20.

## Corrección 2 — Mensajes no vacíos

- [x] T24 — Añadir el ayudante de módulo `_error_message(exc)` (`str(exc) or type(exc).__name__`) y usarlo en el `except httpx.HTTPError` de `LlmAgentRunner` (`src/coetus/execution/infrastructure/adapters/llm_agent_runner.py`). Cubre: R10, R12.
- [x] T25 — Añadir el mismo ayudante y usarlo en el `except httpx.HTTPError` de `LlmTaskClassifier` (`src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py`). Cubre: R11, R12.
- [x] T26 — Ampliar `tests/execution/test_infrastructure/test_llm_agent_runner.py`: un `httpx.ReadTimeout()` sin mensaje → `AgentRunError` cuyo mensaje contiene `ReadTimeout`; con mensaje → se conserva. Cubre: R10, R12.
- [x] T27 — Ampliar `tests/tasks/test_infrastructure/test_llm_task_classifier.py`: un `httpx.ReadTimeout()` sin mensaje → `ClassifierUnavailableError` cuyo mensaje contiene `ReadTimeout`; con mensaje → se conserva. Cubre: R11, R12.
- [x] T28 — En `tests/execution/test_use_cases/test_run_execution.py`, añadir que el motivo de una unidad `fallida` por fallo del agente incluye el mensaje del adaptador y nunca queda vacío tras el prefijo. Cubre: R13.

## Verificación y cierre

- [x] T29 — Ejecutar `alembic check` (debe salir 0) y comprobar que `alembic/env.py` sigue importando los modelos de `execution`: esta feature **no** añade migración. Cubre: R22.
- [x] T30 — Regenerar `openapi.yaml` con `python scripts/export_openapi.py` y comprobar que el campo `artifact` aparece en el schema de la interfaz (opcional en la petición, presente en la respuesta). Cubre: R20.
- [x] T31 — Ejecutar `pytest tests/ -v` (sin red, sin procesos salvo el del verificador) y comprobar que la suite de #4, #5 y #6 sigue verde salvo las aserciones documentadas en `design.md` §10.1; comprobar que `tests/layout/test_http_contract.py`, `tests/layout/test_execution_scope.py` y `tests/layout/test_layer_dependencies.py` pasan **sin cambios**. Cubre: R20, R21, R22, R23, R24.
- [x] T32 — Escribir el mapa de trazabilidad `R<n> → test` en `progress/impl_ajustes-ejecucion-real.md`, incluidas las aserciones existentes actualizadas. Cubre: R24.
