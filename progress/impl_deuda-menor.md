# Implementación — Feature #17 `deuda-menor` (bugfix, `sdd: false`, sin spec)

> Los criterios de aceptación viven en `feature_list.json` (feature 17); no hay `specs/deuda-menor/`
> porque es un bugfix. Este informe mapea **C1–C4** (los cuatro criterios) → evidencia.
> Suite: **536 tests verdes** (535 de partida + 1 nuevo) y `./init.sh` en verde.
> `ruff check src tests alembic` limpio. Sin cambios en la capa de presentación ⇒ `openapi.yaml` no se toca.

## 1. Ficheros tocados

| Fichero | Qué cambia |
|---|---|
| `tests/layout/test_layer_dependencies.py` | Nuevo `_application_files()` (L18) y nuevo test `test_application_does_not_import_infrastructure` (L53) |
| `src/coetus/shared/infrastructure/llm_json.py` | **Nuevo.** `strip_code_fence`, `first_json_value`, `error_message` (los tres ayudantes, una sola vez) |
| `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py` | Borra los tres ayudantes duplicados; los importa de `shared.infrastructure.llm_json` (L5) y los usa en L127 y L137 |
| `src/coetus/execution/infrastructure/adapters/llm_agent_runner.py` | Igual: borra los tres ayudantes duplicados; los importa (L12) y los usa en L149 y L168 |
| `docs/conventions.md` | Tabla de capas de excepciones (L173–184), manejo de errores en repositorios (L292–293) y tabla de mapeo a HTTP (L482–485) dicen la verdad |
| `docs/architecture.md` | El árbol del Shared Kernel (L112–116 y L369–373) lista lo que existe: `database.py`, `event_bus.py`, `llm_json.py`, `logger.py` |

## 2. T1 — Test de capas (`application/` no importa `infrastructure/`)

Añadido a `tests/layout/test_layer_dependencies.py`, que es el fichero que ya vigila la regla de
dependencia (el dominio). Recorre `src/coetus/{agents,tasks,teams,execution}/application/**/*.py`,
parsea sus imports con `ast` y afirma que **ninguno** contiene `.infrastructure` (vale para el
`infrastructure/` del propio módulo, el de otro y `shared.infrastructure`, que
`docs/architecture.md` §Shared Kernel también prohíbe en `domain/` y `application/`).

**Es un test real, no decorativo.** Comprobado con una sonda temporal
(`src/coetus/tasks/application/_sonda_temporal.py` con `from coetus.tasks.infrastructure.repositories.task_repository import SQLAlchemyTaskRepository`):

```
E       AssertionError: assert ['_sonda_temp...k_repository'] == []
E         Left contains one more item: '_sonda_temporal.py: coetus.tasks.infrastructure.repositories.task_repository'
1 failed, 4 passed
```

La sonda se borró después (`rm`) y el fichero volvió a verde. Hoy el test pasa porque **no hay
ninguna violación**: verificado con un grep sobre `src/coetus/**` (los únicos `.infrastructure`
están en `main.py`, en `infrastructure/**` y en `presentation/deps.py`, que sí pueden importarlos).

## 3. T2 — `InfrastructureException`: decisión y por qué

### Lo que hay hoy (investigado antes de decidir)

Búsqueda sobre `src/`, `tests/`, `alembic/` y `scripts/`:

- `InfrastructureException` **no existe**: 0 apariciones fuera de `docs/`, `specs/` y `progress/`.
- `DatabaseQueryError` **tampoco existe**.
- `shared/infrastructure/` tenía solo `database.py`, `event_bus.py` y `logger.py` (sin `exceptions.py`).
- **Errores de red:** los dos adaptadores de modelo los envuelven en el error **de su puerto**:
  `llm_task_classifier.py:127` → `ClassifierUnavailableError` y `llm_agent_runner.py:149` → `AgentRunError`,
  ambos `UseCaseException` de la capa de aplicación. Es el patrón correcto de inversión de dependencia:
  el adaptador implementa un puerto y respeta el contrato de error del puerto.
- **Errores de BD:** los repositorios **no** los envuelven. `SQLAlchemyError` (p. ej. `IntegrityError`)
  sube tal cual; tres tests lo fijan así (`test_contract_repository.py:157`,
  `test_execution_repository.py:152` y `:251`), y la #5 lo dejó documentado como decisión deliberada
  (`progress/impl_ejecucion.md` §3.3).

### Salida elegida: **(a) alinear el documento**

Elegí la salida **a**: `docs/conventions.md` es lo que mentía, no el código. Por qué **no** la b:

1. **`InfrastructureException` no se puede usar sin romper el mapeo HTTP que ya funciona.** Un tipo de
   infraestructura solo lo puede importar la capa `infrastructure/` (la regla de dependencia, y ahora
   el test de T1). El único punto donde infraestructura envuelve un fallo de red es el `except
   httpx.HTTPError` de los dos adaptadores, y ahí el error **tiene** que ser el del puerto
   (`ClassifierUnavailableError` → 502, registrado en `tasks/infrastructure/presentation/exception_handlers.py`).
   Cambiarlo por un tipo de infraestructura cambiaría el mapeo a HTTP — justo lo que la tarea prohíbe.
2. **Tampoco en los repositorios, sin un refactor que la tarea prohíbe** («no inventes un refactor
   grande»). Envolver `SQLAlchemyError` en los cinco repositorios obligaría a añadir `try/except` y
   tests nuevos, cambiaría una decisión ya documentada en la #5 y movería el conteo de la suite.
3. **Crear la clase sin usarla sería peor**: dejaría un tipo muerto y el documento seguiría sin ser
   verdad («se usa donde corresponde» no se cumpliría). El criterio de aceptación C2 admite
   expresamente la otra mitad: *«o desaparece de `conventions.md` (decisión documentada)»*.

### Qué dicen ahora los documentos

- `docs/conventions.md` L173–184: «Dos capas de excepciones propias» (dominio y aplicación) + un
  párrafo que explica que **la capa de infraestructura no define una excepción base propia**: el
  adaptador traduce al error de su puerto y el repositorio deja subir el error del driver; el estado
  HTTP lo decide siempre un error de dominio o de aplicación.
- `docs/conventions.md` L292–293: el repositorio **no** envuelve el error del driver (antes prometía
  `try/except` con un `DatabaseQueryError` inexistente).
- `docs/conventions.md` L482–485: la fila `InfrastructureException → 500` pasa a
  «Cualquier otra excepción no capturada (p. ej. un `SQLAlchemyError`) → 500», que es lo que de verdad
  ocurre, más una línea que dice que no hay handler de infraestructura porque no hay tipo propio.
- `docs/architecture.md` L112–116: el árbol del kernel ya no anuncia `exceptions.py` (ni `cache.py`,
  que tampoco existe: Valkey está fuera del MVP según `docs/tech_stack.md`) y sí lista `llm_json.py`.
  Las dos copias del árbol (L112 y L369) coinciden ahora con el código.

`specs/arranque/design.md` L138 también nombra `InfrastructureException`, pero **no se toca**: un spec
es el registro histórico de un diseño aprobado, no documentación viva.

## 4. T3 — Ayudantes duplicados, unificados en el kernel

Los **tres** ayudantes (la tarea menciona dos, `_first_json_value` y `_error_message`; el tercero,
`_strip_code_fence`, era el mismo problema) estaban **byte a byte** duplicados en los dos adaptadores.
Viven ahora una sola vez en `src/coetus/shared/infrastructure/llm_json.py`:

| Antes (×2) | Ahora |
|---|---|
| `_strip_code_fence(content)` | `llm_json.strip_code_fence(content)` |
| `_first_json_value(content)` | `llm_json.first_json_value(content)` |
| `_error_message(exc)` | `llm_json.error_message(exc)` |

Sin prefijo `_` porque ya no son privados de un módulo: son API del kernel compartido. El
comportamiento es idéntico (mismo cuerpo, movido tal cual), así que el adaptador de la **feature #9**
puede importarlos en vez de duplicarlos una tercera vez. La regla de dependencia lo permite:
`shared.infrastructure` se importa **desde** infraestructura, que es donde están los dos adaptadores
(y ahora lo garantiza el test de T1: si alguien intentara importarlo desde `application/`, se pone rojo).

## 5. Trazabilidad `C<n>` → evidencia

| Criterio de la feature #17 | Evidencia |
|---|---|
| **C1** «Un test de layout comprueba que ninguna capa `application/` importa `infrastructure/`» | `tests/layout/test_layer_dependencies.py::test_application_does_not_import_infrastructure` (L53) + el helper `_application_files()` (L18). **Verificado que se pone rojo** con la sonda temporal (§2) |
| **C2** «`InfrastructureException` existe en el shared kernel y se usa donde corresponde, **o** desaparece de `conventions.md` (decisión documentada)» | Salida (a): `grep -rn "InfrastructureException\|DatabaseQueryError" docs/ src/ tests/ alembic/ scripts/` → **sin resultados**. Decisión y por qué en §3; cambios en `docs/conventions.md` L173–184, L292–293, L482–485 y `docs/architecture.md` L112–116/L369–373 |
| **C3** «Los dos ayudantes duplicados se unifican en el shared kernel o se justifica por qué se quedan duplicados» | Unificados los **tres** en `src/coetus/shared/infrastructure/llm_json.py`, importados desde `llm_task_classifier.py:5` y `llm_agent_runner.py:12`; `grep -rn "_first_json_value\|_strip_code_fence\|_error_message" src/` → sin resultados. Las copias privadas ya no existen (§4) |
| **C4** «La suite sigue verde» | `./init.sh` → `536 passed`, `[OK] Entorno listo`. `ruff check src tests alembic` → `All checks passed!` (§6) |

Los tests de los dos adaptadores siguen **sin cambios** y siguen cubriendo los mismos casos:
vallas markdown (`test_accepts_json_wrapped_in_a_code_fence`, `test_parses_the_json_with_and_without_fences`
parametrizado en los cuatro modos), JSON con basura detrás (`test_a_json_with_extra_closing_brackets_is_parsed`,
`test_a_json_with_trailing_text_is_parsed`, y la evidencia `test_the_measured_tail_is_what_broke_json_loads`),
JSON inválido de verdad (`test_a_truncated_json_is_reported_without_writing`,
`test_a_truncated_json_is_reported_without_inventing_tasks`) y mensaje vacío
(`test_a_timeout_without_a_message_reports_its_type` en los dos). Los **54** tests de los tres
ficheros de adaptador (`test_llm_agent_runner.py`, `test_llm_task_classifier.py` y
`test_llm_task_classifier_authorization.py`) pasan sin haberlos tocado.

## 6. Verificación

```bash
python -m pytest tests/layout/test_layer_dependencies.py -q                       # 5 passed (antes 4)
python -m pytest tests/execution/test_infrastructure/test_llm_agent_runner.py \
                 tests/tasks/test_infrastructure/ -q                              # 76 passed (sin cambios)
ruff check src tests alembic                                                      # All checks passed!
./init.sh                                                                         # 536 passed, entorno listo
```

- **Sin red y sin procesos:** no se ha añadido ningún test que salga a la red (el nuevo es `ast` + `pathlib`).
- **Sin tocar `routes.py` ni `schemas.py`** ⇒ `openapi.yaml` no se regenera (no hay cambio de contrato).
- **Sin migraciones nuevas** ⇒ `alembic` no se toca.
- No se ha marcado la feature como `done` (espera al reviewer) y no se ha hecho `git commit`.
