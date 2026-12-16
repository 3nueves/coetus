# Review — feature #17 `deuda-menor`

**Veredicto:** APPROVED

> Bugfix (`sdd: false`, sin `specs/deuda-menor/`). Los criterios de aceptación viven en
> `feature_list.json` (feature 17, C1–C4). No hay `R<n>` ni `tasks.md` que revisar: la
> trazabilidad se hace contra los cuatro criterios de aceptación.

## Trazabilidad criterios ↔ tests (sustituye a `R<n>`)

- **C1** [x] «Un test de layout comprueba que ninguna capa `application/` importa `infrastructure/`»
  → `tests/layout/test_layer_dependencies.py::test_application_does_not_import_infrastructure` (L53) + helper `_application_files()` (L18).
  **Verificado por el reviewer, no solo leído.** Reproduje el test en una copia del repo fuera del árbol (`$TMPDIR`, sin tocar el repositorio) inyectando sondas:
  - `from coetus.tasks.infrastructure.repositories.task_repository import SQLAlchemyTaskRepository` en `src/coetus/tasks/application/` → **`1 failed, 4 passed`** (`Left contains one more item: '_sonda_abs.py: coetus.tasks.infrastructure.repositories.task_repository'`).
  - `from coetus.shared.infrastructure.llm_json import first_json_value` en `src/coetus/tasks/application/` → **rojo** igual.
  - Sin sonda → `5 passed`. El test es real, no decorativo.
  - **Límite detectado (no bloqueante, ver Hallazgos):** un import **relativo** (`from ..infrastructure... import X`) **no** lo detecta: `ast.ImportFrom.module` vale `infrastructure`, sin punto. Comprobado: con esa sonda el test sigue en verde. El repositorio usa imports absolutos en el 100 % de `application/` (`grep` → 0 relativos) y el test hermano del dominio (C6) arrastra la misma limitación desde antes, así que no lo trato como defecto nuevo de esta feature.
- **C2** [x] «`InfrastructureException` existe en el shared kernel y se usa donde corresponde, **o** desaparece de `conventions.md` (decisión documentada)» → salida (a), documento alineado con el código. Verificado punto por punto:
  - `grep -rn "InfrastructureException\|DatabaseQueryError" docs/ src/ tests/ alembic/ scripts/` → **sin resultados**. Doc y código dicen lo mismo.
  - `docs/conventions.md` L173–184: «Dos capas de excepciones propias» + párrafo de que infraestructura no define base propia.
  - `docs/conventions.md` L292–293 (repos): dice que el repositorio **no** envuelve el error del driver. Comprobado en el código: `grep -rn "except " src/coetus/*/infrastructure/repositories/*.py` → **ninguno**; y `IntegrityError` sube tal cual en `tests/execution/test_infrastructure/test_contract_repository.py:157` y `test_execution_repository.py:152` y `:251` (3 tests, como dice el informe).
  - `docs/conventions.md` L482–485: la fila `InfrastructureException → 500` pasa a «Cualquier otra excepción no capturada (p. ej. un `SQLAlchemyError`) → 500» + nota de que no hay handler de infraestructura. Coincide con el código: `grep "class .*Exception|class .*Error" src/coetus/*/infrastructure/ src/coetus/shared/infrastructure/` → **0 tipos propios** de infraestructura.
  - **Mapeo HTTP intacto:** no se tocó ningún `exception_handlers.py` ni `main.py` (`git status`); `ClassifierUnavailableError → 502` sigue en `src/coetus/tasks/infrastructure/presentation/exception_handlers.py:44-52`; los dos adaptadores siguen lanzando `ClassifierUnavailableError` / `AgentRunError` (errores de puerto) desde su `except httpx.HTTPError`. Los tests de presentación y `test_http_contract` pasan.
  - `docs/architecture.md` L112–116 y L369–373: el árbol del kernel ya no anuncia `exceptions.py` (ni `cache.py`) y sí lista `llm_json.py`. Las dos copias coinciden con `ls src/coetus/shared/infrastructure/`.
- **C3** [x] «Los ayudantes duplicados se unifican en el shared kernel o se justifica por qué se quedan duplicados» → unificados **los tres** en `src/coetus/shared/infrastructure/llm_json.py`; `grep -rn "_first_json_value\|_strip_code_fence\|_error_message" src/ tests/` → **sin resultados** (ninguna copia privada). Importados en `llm_task_classifier.py:5` y `llm_agent_runner.py:12` y usados en L124/L137 y L149/L168 respectivamente. El cuerpo movido es idéntico al borrado (lo comparé en el `git diff`).
  **Tests de ambos adaptadores verdes y sin cambios:** `git status` no muestra ningún fichero de `tests/` modificado; `pytest tests/execution/test_infrastructure/test_llm_agent_runner.py tests/tasks/test_infrastructure/ -q` → **76 passed**. Casos exigidos, presentes en los dos adaptadores:
  - vallas markdown → `test_accepts_json_wrapped_in_a_code_fence` (classifier) y `test_parses_the_json_with_and_without_fences` (runner, parametrizado en los cuatro modos).
  - JSON con basura detrás → `test_a_json_with_extra_closing_brackets_is_parsed`, `test_a_json_with_trailing_text_is_parsed` y `test_the_measured_tail_is_what_broke_json_loads` (en los dos).
  - JSON inválido → `test_a_truncated_json_is_reported_without_inventing_tasks` (classifier) y `test_a_truncated_json_is_reported_without_writing` (runner).
  - mensaje vacío → `test_a_timeout_without_a_message_reports_its_type` (en los dos).
- **C4** [x] «La suite sigue verde» → `./init.sh` → **`536 passed, 1 warning`**, `[OK] Entorno listo` (exit 0). `ruff check src tests alembic` → `All checks passed!`. 535 de partida + 1 nuevo (`tests/layout` pasa de 4 a 5 tests). El informe no exagera: el conteo cuadra.

## Tasks completas

- No hay `specs/deuda-menor/tasks.md` (feature `sdd: false`) → **C20 N/A**. Las tres tasks que el leader asignó (T1 capas, T2 `InfrastructureException`, T3 ayudantes) están hechas y documentadas en `progress/impl_deuda-menor.md` §2–§4 y `progress/current.md`.

## Checkpoints

- C1: [x] `pytest tests/` → 536 passed, 0 fallos.
- C2: [x] `./init.sh` → exit 0, `[OK] Entorno listo`.
- C3: [x] Sin `print()` de debug en `src/` ni en los ficheros tocados.
- C4: [x] Sin TODO/FIXME en los ficheros tocados.
- C5: [x] Sin temporales: `find . -name "*sonda*" -o -name "*_temporal*"` → nada; la sonda del implementer se borró.
- C6: [x] Dominio no importa `infrastructure/` ni `application/` (`test_domain_does_not_import_outer_layers`, verde).
- C7: [x] Aplicación no importa `infrastructure/` → **ahora con test propio** (`test_application_does_not_import_infrastructure`, verificado rojo con sonda).
- C8: [x] Sin cambios en la comunicación cross-module; los únicos imports nuevos son de `shared.infrastructure` desde `infrastructure/` (adaptadores), que es la dirección permitida por `docs/architecture.md` §Shared Kernel.
- C9–C13: [x] N/A (no se tocan entidades, DTOs, commands ni repositorios).
- C14: [x] Nombres: `llm_json` + funciones sin `_` porque pasan a ser API del kernel; coherente con `logger.py`/`database.py`. Adaptadores siguen `Llm*`.
- C15–C16: [x] N/A (ni DTOs ni handlers nuevos).
- C17: [x] `get_logger(__name__)` intacto en los dos adaptadores.
- C18: [x] `domain/` y `application/` siguen sin `structlog`/`logging`.
- C19–C21: [x] N/A sin spec; el mapa C1–C4 → evidencia está en `progress/impl_deuda-menor.md` §5.
- C22–C23: [x] Sin modelos ni columnas nuevas → sin migración (no se tocó `alembic/`).
- C24: [x] `openapi.yaml` **no cambia** (`git status` no lo lista) y no se tocaron `routes.py`/`schemas.py`; `tests/layout/test_http_contract.py` → 2 passed. `tests/layout` completo → 13 passed.

## Alcance

Diff del implementer, exactamente lo declarado: `docs/architecture.md`, `docs/conventions.md`, `src/coetus/{tasks,execution}/infrastructure/adapters/llm_*.py`, `src/coetus/shared/infrastructure/llm_json.py` (nuevo), `tests/layout/test_layer_dependencies.py`, `progress/current.md` + informe. **Nada más.** Sin red en ningún test (el nuevo solo usa `ast` y `pathlib`; los adaptadores usan `httpx.MockTransport`; `grep` de `socket`/`requests`/`urllib` en `tests/` → nada).

## Hallazgos (observaciones, ninguna bloqueante)

1. **Import relativo no detectado por el test de capas (menor).** `_imports()` recoge `node.module`, y en `from ..infrastructure.x import Y` ese valor es `infrastructure` (sin punto), así que no casa con `.infrastructure`. Recomendación (no exigida en esta feature): comparar por componentes (`"infrastructure" in name.split(".")`) o mirar también `node.level`. Afecta igual al test preexistente del dominio.
2. **`docs/architecture.md:123` conserva una mención a `cache`.** La regla del Shared Kernel sigue diciendo «wiring técnico (DB, cache, logging)» aunque el árbol ya no lista `cache.py` y `grep` confirma que Valkey/cache no existe en `src/` ni en `docs/tech_stack.md`. Es la única frase del documento que aún no dice la verdad; fuera del alcance estricto de C2, pero está en un fichero que el implementer sí editó.
3. **Estado de git a confirmar con el leader (no del implementador).** `git reflog` muestra un commit `2381ffa` («update», 15 dic 21:13:43) **dentro de la ventana de implementación**: contiene ya el cambio de T1 en `tests/layout/test_layer_dependencies.py` (mtime 21:13:30) mientras `llm_json.py` (mtime 21:13:40) sigue **untracked** y los adaptadores siguen **modificados sin commitear**. El informe afirma «no se ha hecho `git commit`». Lo atribuyo al arnés/humano (el commit es un volcado masivo de features previas), no al implementer, pero conviene confirmarlo.
4. **`specs/contrato-asistido/` (feature #9) aparece en el árbol de trabajo** sin estar commiteado (mtimes 21:15–21:16, en paralelo a esta sesión; sigue `pending` en `feature_list.json`). Es trabajo de `spec_author`, fuera del alcance de la #17; lo anoto para que no se confunda con cambios de este implementer.

## Cambios requeridos

Ninguno. Los tres restos están cerrados y verificados de forma independiente; el único margen real (hallazgo 1) es una limitación heredada del test hermano y no deja pasar ninguna violación que hoy exista en el código.
