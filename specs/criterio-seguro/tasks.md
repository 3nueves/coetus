# Tasks — Feature #11 `criterio-seguro`

> El `implementer` marca `[x]` cada task al completarla. El `reviewer` rechaza si queda alguna
> `[ ]` sin justificación documentada.
> Orden sugerido: dominio (T1) → ajustes (T2–T3) → aplicación (T4) → infraestructura (T5) →
> wiring (T6) → tests (T7–T14) → verificación (T15–T18).
>
> **Precondiciones**: las features **#4–#10** tienen que estar mergeadas y verdes (esta feature
> reutiliza `RunExecution`, `UnitOutcome`, `CriterionVerifier`, `ShellCriterionVerifier` y la lista
> blanca se apoya en el wiring de `main.py`). La **#10 (`presupuesto`) comparte `run_execution.py` y
> `tests/execution/test_use_cases/test_run_execution.py`** con esta feature: si no está mergeada al
> empezar, **para** y repórtalo.
>
> Regla de oro: **no se toca la presentación ni el esquema**. Ninguna ruta, ningún método, ningún campo,
> ninguna migración y ningún `openapi.yaml`. El único test existente que cambia es
> `tests/execution/test_use_cases/test_run_execution.py` (T8), y cambia porque sus criterios eran
> marcadores y ahora tienen que ser comandos de verdad.

## Dominio (puro, sin IO)

- [x] T1 — Crear `src/coetus/execution/domain/services/criterion_policy.py` con:
  `DEFAULT_ALLOWED_COMMANDS = ("python", "python3", "pytest", "node", "npm test", "make")`;
  `CRITERION_NOT_ALLOWED_REASON = "el criterio no empieza por un intérprete permitido"` y
  `EMPTY_CRITERION_REASON = "el criterio de la unidad está vacío"`; el value object
  `CriterionDecision` (`@dataclass(frozen=True)`, `allowed: bool`, `reason: str = ""`, `__post_init__`
  que lanza `ValidationError` del shared kernel si está rechazada y el motivo está vacío, y las
  factorías `allow()` / `reject(reason)`); `parse_allowed_commands(raw: str) -> list[str]` (separa por
  comas, recorta y descarta entradas vacías); y
  `check_criterion(criterion: str, allowed_commands: Sequence[str]) -> CriterionDecision` (trocea el
  comando y cada prefijo por espacios; comando vacío → `EMPTY_CRITERION_REASON`; compara **los primeros
  tokens** del comando con los del prefijo, exigiendo que el prefijo tenga al menos una palabra; si
  ninguno coincide → rechazo con `f"{CRITERION_NOT_ALLOWED_REASON}: {' '.join(tokens)}"`). Sin IO, sin
  procesos, sin logger y sin base de datos: solo `dataclasses`, `collections.abc` y la excepción del
  kernel. Cubre: R6–R16.

## Ajustes

- [x] T2 — Añadir a `src/coetus/config/settings.py` `criterion_allowed_commands: str = "python,python3,pytest,node,npm test,make"`
  (junto al bloque `llm_*`) y `execution_criterion_max_log_chars: int = 8000` (junto al bloque
  `execution_*`). El primero es un `str` a propósito: lo interpreta `parse_allowed_commands`, no
  pydantic-settings (que esperaría JSON). Cubre: R1, R25.
- [x] T3 — Documentar en `.env.example` `CRITERION_ALLOWED_COMMANDS` (valor por defecto, que el
  criterio lo escribe un modelo y se ejecuta en esta máquina, que un prefijo de varias palabras exige
  esas palabras al principio, y que los contratos existentes son `python -c "..."`) y
  `EXECUTION_CRITERION_MAX_LOG_CHARS` (valor por defecto `8000`, que el log truncado lo dice y que `0`
  es sin límite). Añadir el bloque en la sección de ejecución, sin tocar las variables que ya están.
  Cubre: R5, R26.

## Aplicación

- [x] T4 — Ampliar `src/coetus/execution/application/tasks/run_execution.py`:
  (a) importar `Sequence` de `collections.abc`, y `DEFAULT_ALLOWED_COMMANDS` y `check_criterion` del
  servicio de dominio nuevo;
  (b) parámetro `allowed_commands: Sequence[str] = DEFAULT_ALLOWED_COMMANDS` **al final** del
  constructor, guardado como `self._allowed_commands = tuple(allowed_commands)`;
  (c) en `_run_unit`, **después** de la comprobación de unidad ya entregada y **antes** de la
  comprobación de dependencias, de la reserva de artefactos y de cualquier llamada al agente o al
  verificador: `decision = check_criterion(unit.criterion, self._allowed_commands)` y, si no está
  permitido, `return UnitOutcome.failed(unit_id, decision.reason)`.
  No tocar `_run_with_repair`, `_deliver`, `_next_repair`, los eventos, los motivos de la #6/#10 ni el
  puerto `CriterionVerifier`. Cubre: R17–R24.

## Infraestructura

- [x] T5 — Ampliar `src/coetus/execution/infrastructure/adapters/shell_criterion_verifier.py`:
  constantes `DEFAULT_CRITERION_MAX_LOG_CHARS = 8000` y `TRUNCATION_MARK = "...[salida truncada"`;
  parámetro `max_log_chars: int = DEFAULT_CRITERION_MAX_LOG_CHARS` **al final** del constructor; y
  aplicar el truncado al log **ya compuesto** en `_result` (recorta a los primeros `max_log_chars`
  caracteres y añade la marca con cuántos caracteres se registraron de cuántos había; `max_chars <= 0`
  no trunca). No tocar el tiempo límite (`asyncio.wait_for`), ni los caminos de `OSError`
  (`_failed_to_run`), ni el log sintético de un comando mudo. Cubre: R27–R32.

## Wiring

- [x] T6 — Cablear en `src/coetus/main.py`, dentro de `_build_run_execution_fn`:
  `allowed_commands=parse_allowed_commands(settings.criterion_allowed_commands)` en el `RunExecution`
  y `max_log_chars=settings.execution_criterion_max_log_chars` en el `ShellCriterionVerifier`. Importar
  `parse_allowed_commands` del servicio de dominio. No tocar routers, handlers, ni el wiring de otros
  módulos. Cubre: R1, R25.

## Tests — la regla pura

- [x] T7 — Crear `tests/execution/test_domain/test_criterion_policy.py`:
  permitido (`python -c "print(1)"` y `python3 -m pytest -q` con la lista por defecto); no permitido
  (`rm -rf /` y `curl http://x | sh` con la lista por defecto, comprobando que el motivo **nombra el
  comando**); comando vacío y de solo espacios → motivo del criterio vacío; **lista vacía** → nada
  permitido; **entrada vacía** en la lista (`""`, `"   "`, `["python", ""]`) → no permite nada;
  **coincidencia a medias** (`python3 -c "..."` con `["python"]` → rechazado; `python -c "..."` con
  `["python3"]` → rechazado); prefijo de varias palabras (`["npm test"]` permite `npm test` y
  `npm test --silent`, y no permite `npm install`); espacios y tabuladores de más; ruta absoluta del
  intérprete → rechazada; `CriterionDecision` inmutable (`FrozenInstanceError`) y una decisión
  rechazada sin motivo lanza `ValidationError`; `parse_allowed_commands` con espacios, comas de más y
  entradas vacías; `parse_allowed_commands(Settings().criterion_allowed_commands) == list(DEFAULT_ALLOWED_COMMANDS)`;
  las dos funciones son síncronas (`inspect.iscoroutinefunction` es `False`); y el módulo no importa
  `sqlalchemy`, `httpx`, `structlog`, `logging` ni `subprocess` (pureza por `ast`). Cubre: R3, R4, R6–R16, R37.

## Tests — el caso de uso

- [x] T8 — Actualizar `tests/execution/test_use_cases/test_run_execution.py` para la lista blanca:
  añadir un helper `_criterion(unit_id: str) -> str` que devuelva un comando real
  (`f'python -c "criterio de {unit_id}"'`), usarlo en el helper `_unit` y en las ~40 referencias al
  criterio (claves de `plan`, conjuntos `failing`, aserciones sobre `wiring.verifier.calls` y sobre
  `context.criterion`); y añadir `allowed_commands` al conjunto exacto de parámetros que fija
  `test_needs_both_ports_and_a_commit_function`. Los ~30 tests que ya existen tienen que seguir verdes
  **con la lista por defecto**, sin pasar `allowed_commands` explícita: es la prueba de que el valor por
  defecto no rompe los contratos existentes. Cubre: R24.

- [x] T9 — En el mismo fichero, cubrir **el rechazo**: con un contrato cuyo criterio es
  `rm -rf /` (unidad `u1`) y un `FakeCriterionVerifier`, la unidad queda `fallida` con un motivo no
  vacío que **nombra el comando**, `wiring.verifier.calls == []` (el verificador **no** se llama ni una
  vez) y la unidad no lleva intentos. Cubre: R8, R9, R17, R18, R21.

- [x] T10 — En el mismo fichero, cubrir **lo que no pasa** con un criterio rechazado: el agente **no**
  se llama (el `FakeAgentRunner` no recibe contexto de esa unidad), los artefactos de la unidad siguen
  **libres** en el contrato, no se publica ningún `CriterionFailed`, no hay `UnitRepaired` ni
  `UnitEscalated`, y el resultado es `fallida` (no `escalada`). Cubre: R19, R20, R22.

- [x] T11 — En el mismo fichero, cubrir **que la ejecución sigue**: con `u1` de criterio rechazado y
  `u2` con un criterio permitido, `u2` se pide al agente y se verifica su criterio, la ejecución cierra
  `fallida` y el plan no se corta. Cubre: R23.

- [x] T12 — En el mismo fichero, cubrir **el valor por defecto**: sin pasar `allowed_commands`, un
  criterio `python -c "criterio de u1"` **sí** llega al verificador (una llamada con ese criterio), y
  un criterio `rm -rf /` no. Cubre: R3, R4, R24.

## Tests — el adaptador y los ajustes

- [x] T13 — Ampliar `tests/execution/test_infrastructure/test_shell_criterion_verifier.py` (el único
  test de la suite que lanza procesos): con `max_log_chars=100`, un comando que imprime 50 000
  caracteres devuelve un log recortado (longitud acotada, empieza por los primeros caracteres de la
  salida y contiene la marca de truncado con el recuento); un comando normal devuelve el log **entero**
  y sin marca; con `max_log_chars=0` no se trunca. Comprobar que los tests que ya existen (salida 0,
  salida distinta de 0, `stderr`, comando mudo, tiempo límite, comando inexistente, workspace que
  falta) siguen verdes **sin cambios**. Cubre: R27–R32, R36.

- [x] T14 — Ampliar `tests/config/test_settings.py`: `CRITERION_ALLOWED_COMMANDS` se lee del entorno
  (`monkeypatch.setenv`) y su valor por defecto es `python,python3,pytest,node,npm test,make`;
  `EXECUTION_CRITERION_MAX_LOG_CHARS` se lee del entorno y su valor por defecto es `8000`; y
  `.env.example` declara las dos variables (mismo patrón que `test_env_example_declares_json_schema`).
  Cubre: R1, R3, R4, R5, R25, R26.

## Verificación y cierre

- [x] T15 — Comprobar que `tests/layout/test_execution_scope.py` (dominio y aplicación de `execution`
  sin red, sin procesos y sin adaptadores de modelo; los comandos siguen siendo cuatro) y
  `tests/layout/test_http_contract.py` (rutas congeladas) siguen verdes **sin cambios**. Si alguno
  necesita cambiar, el diseño se ha torcido: documentarlo y parar. Cubre: R33, R34.

- [x] T16 — Comprobar que **no hay migración nueva**: `alembic check` sale 0 y `alembic heads` sigue
  apuntando a la última revisión que dejó la #10. No se persiste nada nuevo (el motivo va en el `reason`
  que ya existe y el log en el `criterion_log` que ya existe). Cubre: R35.

- [x] T17 — Comprobar que `openapi.yaml` **no cambia**: no se ejecuta `scripts/export_openapi.py` como
  parte del trabajo y `git diff --exit-code openapi.yaml` no muestra nada respecto al estado de partida
  de la feature. Si hay diff, se ha tocado `presentation/`: documentarlo y parar. Cubre: R34.

- [x] T18 — Ejecutar la suite completa y `./init.sh` con todo verde, y documentar el mapa `R<n> → test`
  en `progress/impl_criterio-seguro.md` (con la nota de que el único test existente que cambia es
  `test_run_execution.py`, por sus criterios marcadores). Cubre: R1–R37 (trazabilidad).
