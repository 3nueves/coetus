# Design — Feature #11 `criterio-seguro`

> Módulo `execution/` (**ya existe** desde las features #4–#10), `config/settings.py`, `.env.example` y
> `main.py`. No hay fichero nuevo de infraestructura, ni de presentación, ni migración.
>
> El **criterio** de una unidad es un comando que se ejecuta en la máquina del usuario. Hoy lo único
> que lo protege es un tiempo límite: lo que el modelo escriba en el borrador (o una persona en el
> contrato) se ejecuta tal cual. Esta feature añade **una puerta antes del shell**: una **lista blanca
> configurable de intérpretes** y un **límite de la salida registrada**.
>
> **El contrato HTTP existente no cambia**: ninguna ruta, ningún método y ningún campo.
> `openapi.yaml` **no se regenera** (esta feature no toca `presentation/`): se comprueba que el fichero
> no cambia (§10).

## 1. Lo que ya estaba decidido (y este spec respeta)

| Decisión (documento) | Consecuencia en el código |
|---|---|
| «El `criterio` se escribe como algo **ejecutable**: un comando que sale 0 o no» (`specs/ejecucion/design.md` §1) | La lista blanca valida **el comando**, no la intención: se compara el principio del comando con los prefijos permitidos |
| «El puerto `CriterionVerifier` tiene implementaciones sustituibles; en los tests se usan fakes, sin red y sin procesos» (#5, R38) | La comprobación **no** puede vivir en el adaptador: con el fake no se ejecutaría y la regla quedaría sin probar en el caso de uso |
| «La capa de **infraestructura no define una excepción base propia**» y «el verificador **nunca lanza**» (`specs/ejecucion/design.md` §5.4, `conventions.md`) | Un criterio rechazado es un **resultado con su motivo**, no una excepción |
| «El dominio no sabe que existe FastAPI, SQLAlchemy ni `structlog`» (`architecture.md`, principio 1) | La regla de la lista blanca es una **función pura** en `domain/services/`; el ajuste entra por constructor |
| «El logger vive en infraestructura» (principio 4) | El truncado del log (que es técnico: tamaño de lo que se persiste y se responde) vive en el **adaptador** |
| «Los ajustes se leen **una vez** en el composition root» (#10, `specs/presupuesto/design.md` §8.3) | `main.py` traduce `CRITERION_ALLOWED_COMMANDS` a la lista y se la pasa a `RunExecution` |
| `tests/layout/test_http_contract.py` congela las rutas y `tests/layout/test_execution_scope.py` vigila el módulo | Esta feature **no toca** ninguno de los dos: siguen verdes sin cambios (R33, R34) |
| `docs/architecture.md`: `execution/domain/services/` es donde viven las funciones puras (`affinity.py`, `composition.py`, `contract_rules.py`, `repair.py`) | La regla nueva es un servicio de dominio más |

## 2. Decisiones derivadas (no inventadas) que conviene fijar

Son los puntos donde el encargo fija **qué** debe quedar verdadero pero no **cómo**. El humano puede
corregir cualquiera antes de aprobar.

1. **La comprobación vive en `RunExecution`, al empezar la unidad** — antes de reservar artefactos, de
   llamar al agente y, por supuesto, antes de llamar al verificador. El encargo recomienda «en el caso
   de uso, antes de llamar al verificador»; este diseño es **estrictamente más estricto** y lo
   justifica en §5.2: la lista blanca es una propiedad del criterio **conocida de antemano**, y una
   unidad que no puede ejecutar su criterio no debe costar una llamada al modelo ni escribir nada en
   el workspace. Como la reparación cambia el **agente**, nunca el **criterio**, ningún reintento
   podría arreglar el rechazo.
2. **Un criterio rechazado es `fallida`, no `escalada`, y no se reintenta.** El criterio de aceptación
   dice «la unidad falla con un motivo claro». Escalar pararía la ejecución entera por un criterio mal
   escrito y dejaría sin ejecutar unidades que están bien. Es el mismo camino que ya usan la
   dependencia bloqueada y el artefacto no libre: `UnitOutcome.failed` con motivo, sin intentos.
3. **La lista blanca es un ajuste del entorno, no un campo de la petición ni del contrato.** El
   contrato es un dato (se puede crear en una máquina y ejecutar en otra) y la lista blanca es política
   del entorno donde se ejecuta. Validar al **crear** el contrato congelaría la política dentro del
   dato y cambiaría un contrato HTTP congelado (§12.2).
4. **La comparación es por palabras completas del principio del comando, no por prefijo de texto.**
   `python` **no** permite `python3`; `npm test` permite `npm test` y `npm test --silent`. Es la única
   regla que no se deja engañar por el caso que el encargo señala (`python3` vs `python`) y la que hace
   útil un prefijo de varias palabras (§4.2).
5. **Una lista vacía no permite nada** (fail closed), y **una entrada vacía no permite nada**: la
   normalización descarta entradas vacías y la comparación exige un prefijo con al menos una palabra.
   Un `CRITERION_ALLOWED_COMMANDS=python,` (coma final) no puede abrir la puerta a todo.
6. **El valor por defecto de la lista blanca es el mismo en la configuración y en el código**
   (`python,python3,pytest,node,npm test,make`), y hay un test que lo fija (§11): el ajuste por defecto
   **no rompe los contratos que ya existen** (sus criterios son `python -c "..."`, R24) y el
   constructor del caso de uso **también** es seguro por defecto (un wiring que se olvide del ajuste no
   deja la puerta abierta).
7. **La comprobación es explícita y síncrona**, sin puerto nuevo ni colaborador nuevo: es una función
   pura llamada desde el caso de uso. Un puerto «validador» con su adaptador sería ceremonia para una
   regla que no tiene implementaciones alternativas.
8. **El motivo del rechazo nombra el comando** (`"el criterio no empieza por un intérprete permitido:
   rm -rf /"`): quien lee el resultado de la unidad tiene que saber **qué** comando se rechazó, que es
   exactamente lo que hoy no se ve.
9. **El rechazo no publica ningún evento de dominio.** `CriterionFailed` es el evento de un criterio
   que **se ejecutó y falló**; el fallo del agente tampoco publica nada y su motivo queda en el
   resultado. El catálogo de eventos de `execution` es una lista cerrada (`architecture.md`) y esta
   feature no añade ninguno.
10. **El límite del log es de caracteres y se aplica a la salida ya compuesta** (stdout + stderr
    decodificados). Por defecto `8000`: cabe un traceback con su resumen de pytest y no cabe un volcado
    de megabytes. `0` significa **sin límite**, igual que `EXECUTION_MAX_TOKENS` en la #10.
11. **El truncado vive en el adaptador, no en el dominio.** El dominio decide **si** un comando se
    ejecuta; cuánto de su salida se persiste y se responde es un detalle técnico del adaptador que ya
    compone el log (`ShellCriterionVerifier._result`).
12. **La lista blanca es un guardarraíl, no un sandbox** (§9). Reduce la superficie (un modelo ya no
    puede emitir un `rm -rf /` como criterio) pero un intérprete permitido puede hacer todo lo que ese
    intérprete sabe hacer. Se documenta explícitamente para que nadie crea que esta feature encierra el
    comando.

## 3. Alcance — ficheros

| Fichero | Acción |
|---|---|
| `src/coetus/execution/domain/services/criterion_policy.py` | **crear** — `DEFAULT_ALLOWED_COMMANDS`, los motivos, `CriterionDecision`, `parse_allowed_commands`, `check_criterion` (puras) |
| `src/coetus/execution/application/tasks/run_execution.py` | **modificar** — parámetro `allowed_commands` y la comprobación previa en `_run_unit` |
| `src/coetus/execution/infrastructure/adapters/shell_criterion_verifier.py` | **modificar** — `max_log_chars` y el truncado del log |
| `src/coetus/config/settings.py` | **modificar** — dos ajustes |
| `.env.example` | **modificar** — dos variables documentadas |
| `src/coetus/main.py` | **modificar** — cablear los dos ajustes |
| `tests/execution/test_domain/test_criterion_policy.py` | **crear** — la regla pura |
| `tests/execution/test_use_cases/test_run_execution.py` | **modificar** — criterios del helper de test y los casos del rechazo |
| `tests/execution/test_infrastructure/test_shell_criterion_verifier.py` | **modificar** — el truncado |
| `tests/config/test_settings.py` | **modificar** — los dos ajustes y `.env.example` |

**No se toca** `src/coetus/execution/application/interfaces/criterion_verifier.py` (el puerto **no**
cambia de firma), `src/coetus/execution/application/dtos/criterion_result_dto.py`,
`src/coetus/execution/domain/entities/unit_outcome.py` (los motivos del rechazo viven en el servicio de
dominio nuevo, junto a la regla que los produce), `src/coetus/execution/infrastructure/presentation/`
(ni rutas, ni schemas, ni deps, ni handlers), `alembic/` (no hay migración), `openapi.yaml`,
`tests/layout/test_http_contract.py`, `tests/layout/test_execution_scope.py` ni
`tests/execution/test_use_cases/test_launch_execution.py`.

## 4. Dominio de `execution` (puro, sin IO)

### 4.1 `criterion_policy` — la decisión

```python
# domain/services/criterion_policy.py
DEFAULT_ALLOWED_COMMANDS: tuple[str, ...] = (
    "python",
    "python3",
    "pytest",
    "node",
    "npm test",
    "make",
)
CRITERION_NOT_ALLOWED_REASON = "el criterio no empieza por un intérprete permitido"
EMPTY_CRITERION_REASON = "el criterio de la unidad está vacío"


@dataclass(frozen=True)
class CriterionDecision:
    """Decisión sobre el criterio de una unidad: si se puede ejecutar y, si no, por qué no."""

    allowed: bool
    reason: str = ""

    def __post_init__(self) -> None:
        if not self.allowed and not self.reason.strip():
            raise ValidationError("una decisión rechazada necesita un motivo")

    @classmethod
    def allow(cls) -> "CriterionDecision":
        """Decisión de un criterio que sí se puede ejecutar."""
        return cls(allowed=True)

    @classmethod
    def reject(cls, reason: str) -> "CriterionDecision":
        """Decisión de un criterio que no se puede ejecutar, con su motivo."""
        return cls(allowed=False, reason=reason)
```

`ValidationError` es la del shared kernel (`coetus.shared.domain.exceptions`), como en el resto del
módulo: es la única excepción de esta feature y **no se añade ninguna clase nueva** (R16). El motivo es
`str` (vacío cuando está permitido) para que quien llama no tenga que tratar un `None` que la propia
invariante prohíbe en el caso rechazado.

### 4.2 Las dos funciones puras

```python
def parse_allowed_commands(raw: str) -> list[str]:
    """Interpreta el ajuste (entradas separadas por comas) y descarta las entradas vacías."""
    return [entry.strip() for entry in raw.split(",") if entry.strip()]


def check_criterion(criterion: str, allowed_commands: Sequence[str]) -> CriterionDecision:
    """Decide si un criterio se puede ejecutar comparando su primer intérprete."""
    tokens = criterion.split()
    if not tokens:
        return CriterionDecision.reject(EMPTY_CRITERION_REASON)
    for entry in allowed_commands:
        prefix = entry.split()
        if prefix and tokens[: len(prefix)] == prefix:
            return CriterionDecision.allow()
    return CriterionDecision.reject(
        f"{CRITERION_NOT_ALLOWED_REASON}: {' '.join(tokens)}"
    )
```

- **Palabras completas.** Se trocea el comando por espacios y se compara **la lista de tokens** del
  prefijo con los primeros tokens del comando. `python3 -c "..."` con el prefijo `python` no coincide
  (`["python3", ...] != ["python"]`) → rechazado (R12); `npm test --silent` con el prefijo `npm test`
  coincide (R13). Trocear también normaliza espacios y tabuladores de más.
- **Sin prefijo vacío.** `if prefix` es lo que impide que una entrada vacía (`""`, `"   "`, una coma
  final en el ajuste) coincida con **todo** (`tokens[:0] == []` es cierto para cualquier comando). Es
  la trampa clásica de este tipo de validación y está cubierta por un test (R11, R14).
- **Comando vacío o solo espacios** → `EMPTY_CRITERION_REASON` (R10). Se comprueba **antes** que la
  lista: el motivo del criterio vacío es el más específico.
- **El motivo nombra el comando** con los tokens normalizados (R9).
- Síncronas, puras, sin logger, sin IO y sin base de datos (R6, R15): el módulo solo importa
  `dataclasses`, `collections.abc` y la excepción del shared kernel.

## 5. Aplicación

### 5.1 `RunExecution` — el ajuste

```python
# application/tasks/run_execution.py
from collections.abc import Awaitable, Callable, Sequence

from coetus.execution.domain.services.criterion_policy import (
    DEFAULT_ALLOWED_COMMANDS,
    check_criterion,
)


class RunExecution:
    def __init__(
        self,
        ...,
        allowed_commands: Sequence[str] = DEFAULT_ALLOWED_COMMANDS,   # NUEVO
    ) -> None:
        ...
        self._allowed_commands = tuple(allowed_commands)
```

El valor por defecto **es la lista sensata** (no vacía, no `None`): un wiring que se olvide del ajuste
no deja la puerta abierta, y los criterios existentes (`python -c "..."`) siguen funcionando (R24,
§2.6). El parámetro va **al final** y con valor por defecto, así que ninguna construcción que ya
existe se rompe por firma.

### 5.2 La comprobación previa — dónde y por qué

```python
async def _run_unit(self, execution, contract, unit_id) -> UnitOutcome:
    unit = contract.find_unit(unit_id)
    if unit.status.value == DELIVERED_UNIT_STATUS:
        return UnitOutcome.delivered(unit_id)
    decision = check_criterion(unit.criterion, self._allowed_commands)     # NUEVO
    if not decision.allowed:
        return UnitOutcome.failed(unit_id, decision.reason)                # NUEVO
    missing = [...]
    ...
```

**Dónde.** En el caso de uso `RunExecution`, al empezar la unidad: **antes** de comprobar las
dependencias, de reservar artefactos, de llamar al agente y de llamar al verificador. Es la
recomendación del encargo («en el caso de uso, antes de llamar al verificador») llevada a su forma más
estricta, y por tres razones:

1. **El adaptador sigue tonto.** `ShellCriterionVerifier` ejecuta lo que le dan; la política es una
   regla de negocio del módulo y no un detalle del shell.
2. **La comprobación se prueba en el caso de uso.** Si viviera en el adaptador, el fake de los tests
   (que no ejecuta nada) se saltaría la regla y la feature no tendría la prueba que pide el encargo
   («un criterio no permitido no llama al verificador»).
3. **No se paga por una unidad imposible.** El criterio se conoce antes de pedir nada: llamar al agente
   sería gastar tokens (#10) y escribir ficheros en el workspace por un criterio que **nunca** se va a
   poder ejecutar. Y como la reparación cambia el **agente** (N1/N2/N3), nunca el **criterio**, ningún
   reintento podría arreglarlo.

**Qué pasa después del rechazo.** `UnitOutcome.failed(unit_id, reason)`: la unidad queda **fallida**
con su motivo, **sin intentos** (no hubo ninguno), la ejecución **sigue con las siguientes unidades**
(`execute` solo corta cuando una unidad escala) y al final cierra `fallida` como cualquier otra
ejecución con unidades fallidas. No se publica `CriterionFailed` (§2.9). El orden respecto a las
dependencias es deliberado: el defecto del criterio es **intrínseco** a la unidad y su motivo nombra el
comando, que es lo que hay que arreglar en el contrato; una dependencia bloqueada es una consecuencia
de otra unidad y se sigue informando igual cuando el criterio sí está permitido.

### 5.3 Lo que **no** cambia en la aplicación

- El puerto `CriterionVerifier` **no cambia de firma** (`verify(workspace, criterion) -> CriterionResultDTO`).
- `_run_with_repair`, `_deliver`, `_next_repair`, los eventos y los motivos de la #5/#6/#10 no se
  tocan: la comprobación previa ocurre **fuera** del bucle de reparación.
- El DTO `CriterionResultDTO` no cambia: un rechazo no fabrica un `CriterionResultDTO` falso (no hubo
  código de salida ni log), es un `UnitOutcome` fallido.

## 6. Infraestructura

### 6.1 `ShellCriterionVerifier` — el límite del log

```python
# infrastructure/adapters/shell_criterion_verifier.py
DEFAULT_CRITERION_MAX_LOG_CHARS = 8000
TRUNCATION_MARK = "...[salida truncada"


class ShellCriterionVerifier(CriterionVerifier):
    def __init__(
        self,
        workspace_root: str,
        timeout_seconds: int = DEFAULT_CRITERION_TIMEOUT_SECONDS,
        max_log_chars: int = DEFAULT_CRITERION_MAX_LOG_CHARS,   # NUEVO
    ) -> None:
        ...
        self._max_log_chars = max_log_chars

    @classmethod
    def _result(cls, returncode: int, stdout: bytes, stderr: bytes, max_log_chars: int) -> CriterionResultDTO:
        output = (stdout + stderr).decode("utf-8", errors="replace").strip()
        log = output or f"el criterio salió con código {returncode}"
        return CriterionResultDTO(
            passed=returncode == 0,
            exit_code=returncode,
            log=_truncated(log, max_log_chars),
        )


def _truncated(text: str, max_chars: int) -> str:
    """Recorta el log registrado para que la salida de un criterio no crezca sin control."""
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    return f"{text[:max_chars]}\n{TRUNCATION_MARK}: {len(text)} caracteres, se registran {max_chars}]"
```

- El log truncado **dice que se truncó** y cuánto se registró de cuánto había (R27, R28). El límite
  `0` significa sin límite (R30), igual que `EXECUTION_MAX_TOKENS` en la #10.
- `_truncated` se aplica al log **ya compuesto** (incluido el sintético de un comando mudo), así que
  ninguna rama del adaptador puede escribir un log sin acotar (R29).
- El tiempo límite (`asyncio.wait_for`) y el «nunca lanza» (`OSError` de un comando que no existe, un
  `cwd` que falta) **no se tocan**: siguen siendo los mismos caminos y los mismos tests (R31, R32).

## 7. Ajustes y wiring

```python
# config/settings.py
criterion_allowed_commands: str = "python,python3,pytest,node,npm test,make"   # junto al bloque llm_*
execution_criterion_max_log_chars: int = 8000                                  # junto al bloque execution_*
```

El ajuste es un `str` (no un `list[str]`): la variable es una lista **separada por comas** y quien la
interpreta es la función pura `parse_allowed_commands` (con sus tests), no pydantic-settings (que
esperaría JSON, como en `CORS_ORIGINS`).

```bash
# .env.example
# ============================================================
# Seguridad del criterio de una unidad (lista blanca y límites)
# ============================================================
# Lista blanca de intérpretes que pueden ejecutar el criterio de una unidad, separada por
# comas. El criterio lo escribe un modelo (o una persona) y se ejecuta en esta máquina: si
# no empieza por uno de estos intérpretes, NO se ejecuta y la unidad falla con el motivo.
# Un prefijo de varias palabras ("npm test") exige esas palabras al principio del comando.
# Por defecto: python, python3, pytest, node, npm test y make (los criterios de los
# contratos que ya existen son del estilo `python -c "..."`, así que siguen funcionando).
CRITERION_ALLOWED_COMMANDS=python,python3,pytest,node,npm test,make

# Límite de caracteres del log del criterio que se registra (y que viaja en la respuesta).
# Si el comando escupe más, se guardan los primeros caracteres y el log lo dice.
# 0 = sin límite. Por defecto 8000: cabe un traceback con su resumen y no un volcado.
EXECUTION_CRITERION_MAX_LOG_CHARS=8000
```

```python
# main.py — dentro de _build_run_execution_fn
task = RunExecution(
    ...,
    allowed_commands=parse_allowed_commands(settings.criterion_allowed_commands),   # NUEVO
)
...
criterion_verifier=ShellCriterionVerifier(
    workspace_root=settings.execution_workspace_root,
    timeout_seconds=settings.execution_criterion_timeout_seconds,
    max_log_chars=settings.execution_criterion_max_log_chars,                      # NUEVO
),
```

Los dos ajustes se leen **una vez** en el composition root, como el resto. Ni `domain/` ni
`application/` leen el entorno: la lista llega por constructor (R1, R25).

## 8. El contrato HTTP

**No cambia nada.** No se toca `presentation/` (ni `routes.py`, ni `routes_executions.py`, ni
`schemas.py`, ni `deps.py`, ni `exception_handlers.py`), así que:

- Ninguna ruta, ningún método y ningún campo existente cambia (R34).
- `tests/layout/test_http_contract.py` sigue verde **sin cambios**.
- `openapi.yaml` **no se regenera** y `git diff --exit-code openapi.yaml` no debe mostrar nada: si el
  fichero cambia, es que se ha tocado la presentación (§10, §13.6).

La consecuencia de un criterio rechazado **sí se ve** en la respuesta de `GET /api/v1/executions/{id}`,
pero **con los campos que ya existen**: la unidad aparece `fallida`, con `reason` (el motivo del
rechazo, que nombra el comando) y `criterion_log` vacío, porque el comando no llegó a ejecutarse.

## 9. Límites conocidos (lo que esta feature **no** garantiza)

Se documentan aquí a propósito: el humano tiene que aprobar la feature sabiendo qué protege y qué no.

1. **Es un guardarraíl, no un sandbox.** La lista blanca mira el **principio** del comando. Un
   intérprete permitido puede hacer todo lo que ese intérprete sabe hacer:
   `python -c "import shutil; shutil.rmtree('/')"` **pasa** la lista blanca y se ejecuta. Lo que la
   feature cierra es el comando **desnudo** que un modelo emite cuando alucina (`rm -rf /`, `curl … |
   sh`): eso ya no se ejecuta.
2. **No analiza la sintaxis del shell.** El criterio se lanza con `create_subprocess_shell`, así que un
   comando permitido puede encadenar otros (`python -c "…" ; rm -rf /`). Analizar el shell para
   prohibirlo invitaría a una lista negra de metacaracteres que siempre se queda corta y rompería
   criterios legítimos; y con `python` permitido, el encadenado es irrelevante (el punto 1).
3. **No acota la memoria del proceso mientras corre.** El límite es de la salida **registrada** (lo que
   se persiste y lo que viaja en la respuesta). Leer por streaming con tope y matar el proceso es otra
   feature (§12.7).
4. **Un intérprete con ruta absoluta no está permitido** salvo que se añada su ruta exacta al ajuste
   (`/usr/bin/python3`): la comparación es por palabras completas. Es el lado seguro del error y se
   arregla con una línea de configuración.

El siguiente paso de verdad es un **sandbox** (contenedor, `seccomp`, límites de CPU y memoria, usuario
sin privilegios), que es una feature propia y no cabe aquí.

## 10. Trazabilidad con los criterios de aceptación de `feature_list.json`

| Criterio de aceptación | Requirements |
|---|---|
| El criterio se valida contra una lista blanca configurable (`python`, `python3`, `pytest`, `node`, `npm test`, `make`…) antes de lanzarlo | R1, R2, R4, R6, R7, R8, R17, R18 |
| Un criterio que no empieza por un intérprete permitido NO se ejecuta: la unidad falla con un motivo claro | R8, R9, R12, R18, R19, R21, R22 |
| El comando corre con límite de tiempo (ya existe) y con límite de tamaño de salida registrada | R25, R27, R28, R29, R30, R31 |
| La validación es una función pura de dominio, con sus tests | R6, R10, R11, R13, R14, R15, R16, R37 |
| Los criterios de los contratos existentes (`python -c ...`) siguen funcionando | R3, R24 |
| El contrato HTTP existente no cambia | R34 |

Criterios derivados del encargo que van más allá de `feature_list.json` (y su cobertura): la
comprobación previa en el caso de uso con su prueba de que **no se llama al verificador** (R17, R18,
R36), que no se pague ni una llamada al agente ni una reserva por una unidad imposible (R19, R20), que
la ejecución siga con las demás unidades (R23), la pureza de las capas (R33) y la no regresión de
esquema (`alembic check` = 0) y de contrato (R34, R35).

## 11. Tests (por capa)

| Fichero | Qué fija | Requirements |
|---|---|---|
| `tests/execution/test_domain/test_criterion_policy.py` (**nuevo**) | `check_criterion`: permitido con `python -c "..."`; no permitido con `rm -rf /` y con `curl … \| sh`; comando vacío y comando de solo espacios; **lista vacía** → nada permitido; **entrada vacía** (`""`, `"   "`, coma final) → nada permitido; **coincidencia a medias** (`python3 -c` con el prefijo `python` → rechazado, y `python -c` con el prefijo `python3` → rechazado); prefijo de varias palabras (`npm test`, `npm test --silent` permitidos; `npm install` rechazado); espacios y tabuladores de más; ruta absoluta del intérprete → rechazada; el motivo nombra el comando; `CriterionDecision` es inmutable y una decisión rechazada sin motivo lanza `ValidationError`; `parse_allowed_commands` (espacios, entradas vacías, coma final) y el valor por defecto del ajuste interpretado **es** `DEFAULT_ALLOWED_COMMANDS`; las dos funciones son síncronas (`inspect.iscoroutinefunction` es `False`) y el módulo no importa `sqlalchemy`, `httpx`, `structlog` ni `logging` | R3, R4, R6–R16, R37 |
| `tests/execution/test_use_cases/test_run_execution.py` (**modificar**) | El helper `_unit` pasa a usar un criterio **real** (`python -c "criterio de uX"`) y el conjunto esperado de parámetros de `RunExecution` gana `allowed_commands`: la suite entera del fichero sigue verde con la lista por defecto (**R24** en los ~30 casos que ya existen). Casos nuevos: un criterio fuera de la lista blanca **no llama al verificador** (0 llamadas) y deja la unidad `fallida` con el motivo que nombra el comando; tampoco llama al agente, ni reserva el artefacto (sigue libre), ni deja intentos, ni reintenta, ni escala, ni publica `CriterionFailed`; la ejecución **sigue** con la unidad siguiente y cierra `fallida`; con la lista por defecto un criterio `python -c "..."` **sí** se verifica | R17–R24, R36 |
| `tests/execution/test_infrastructure/test_shell_criterion_verifier.py` (**modificar**) | Un comando que imprime más que el límite devuelve un log recortado al límite, con la marca de truncado y el recuento; un comando normal devuelve el log **entero** y sin marca; `max_log_chars=0` no trunca; los tests del tiempo límite, del comando inexistente y del workspace que falta siguen verdes **sin cambios**. Sigue siendo el **único** test de la suite que lanza procesos | R27–R32, R36 |
| `tests/config/test_settings.py` (**ampliar**) | `CRITERION_ALLOWED_COMMANDS` se lee del entorno y su valor por defecto es la lista sensata; `EXECUTION_CRITERION_MAX_LOG_CHARS` se lee del entorno y su valor por defecto es `8000`; `.env.example` documenta las dos variables (mismo patrón que `test_env_example_declares_json_schema`) | R1, R3, R4, R5, R25, R26 |
| `tests/layout/test_execution_scope.py` y `tests/layout/test_http_contract.py` (**sin cambios**) | El dominio y la aplicación de `execution` siguen sin red, sin procesos y sin adaptadores de modelo; los comandos siguen siendo cuatro; las rutas siguen congeladas. Si alguno se pone rojo, es que el diseño se ha torcido: documentarlo y parar | R33, R34 |

## 12. Alternativas descartadas

1. **Validar dentro del adaptador (`ShellCriterionVerifier`).** Descartada: el adaptador pasaría a
   tener política de negocio y configuración, y con el fake del puerto (que es como se prueban los
   casos de uso, #5) la regla **no se ejecutaría nunca** en los tests. Además el encargo pide
   explícitamente que el adaptador siga siendo tonto.
2. **Validar al crear el contrato** (`CreateContract`, y por tanto en el borrador de la #9).
   Descartada por tres motivos: el contrato es un **dato** que puede crearse en una máquina y
   ejecutarse en otra (la lista blanca es política del entorno de ejecución); convertiría el rechazo
   en un `422` de un contrato HTTP **congelado** (R34); y el criterio de aceptación dice que la
   **unidad falla** al ejecutarse, no que el contrato no se pueda crear.
3. **Comprobar la lista blanca justo antes de llamar al verificador** (la recomendación literal del
   encargo, dentro del bucle de reparación). Descartada por coste y por semántica: la unidad ya
   habría pagado una llamada al modelo y habría escrito en el workspace por un criterio que no se
   puede ejecutar nunca, y como la reparación cambia el agente y **no** el criterio, ningún reintento
   podría arreglarlo. Comprobar al empezar la unidad sigue cumpliendo «antes de llamar al verificador»
   y añade «antes de gastar».
4. **Lanzar una excepción (`CriterionNotAllowedError`) en vez de devolver un resultado.** Descartada:
   rompería el contrato de «el verificador nunca lanza» y el camino de `_run_unit`, que **siempre**
   devuelve un `UnitOutcome`; obligaría a un handler nuevo en presentación y a un camino de error más
   para un hecho que se describe perfectamente con un motivo en el resultado, como las otras causas
   (dependencia bloqueada, artefacto no libre).
5. **Escalar al humano en vez de fallar.** Descartada: pararía la ejecución entera por un criterio mal
   escrito y dejaría sin ejecutar unidades correctas; el criterio de aceptación pide que la unidad
   **falle**.
6. **Publicar `CriterionFailed` en el rechazo.** Descartada: el evento describe un criterio que se
   ejecutó y falló; el fallo del agente tampoco publica nada y el catálogo de eventos del módulo es una
   lista cerrada. El motivo queda en el resultado de la unidad, que es lo que lee el humano.
7. **Leer la salida por streaming con un tope y matar el proceso.** Descartada: el encargo pide acotar
   el log **registrado**, no el consumo del proceso; el streaming cambia el ciclo de vida (lectura
   parcial, `kill`, riesgo de bloqueo con dos flujos) y el valor por defecto ya acota lo que se
   persiste y lo que viaja en la respuesta. Queda como límite conocido (§9.3).
8. **Analizar el comando con `shlex` o con una expresión regular.** Descartada: el comando se ejecuta
   con el shell, así que entender su sintaxis (tuberías, `;`, sustituciones) es un problema sin fondo
   que da falsa seguridad; la regla conservadora (el comando **empieza** por un intérprete permitido,
   por palabras completas) es la que se puede explicar, probar y no se deja engañar por `python3` vs
   `python`. Sus límites se documentan en §9.
9. **Una lista negra de comandos peligrosos** (`rm`, `curl`, `dd`…). Descartada: las listas negras se
   burlan con una ruta, un alias o un intérprete permitido (`python -c "import os; os.system('rm …')"`).
   La lista blanca invierte la carga de la prueba, que es lo que pide el encargo.
10. **Un puerto `CriterionPolicy` con su adaptador** para poder sustituir la política. Descartada: la
    regla no tiene implementaciones alternativas (es una función pura) y el único uso del puerto sería
    doblarla en los tests, que es exactamente lo que se evita probando la función pura de verdad.

## 13. Riesgos y notas para el implementer

1. **El criterio de los tests de la #5/#6 es un marcador, no un comando.**
   `tests/execution/test_use_cases/test_run_execution.py` construye unidades con
   `criterion=f"criterio de {unit_id}"`. Con la lista blanca activa ese criterio **no está permitido**,
   así que hay que cambiar el helper `_unit` a un comando real (`python -c "criterio de uX"`) y
   actualizar las ~40 referencias (claves de `plan`, `failing`, aserciones sobre `verifier.calls` y
   sobre `context.criterion`). Es el **único** fichero de test existente que cambia, y cambia para
   mejor: los criterios del test pasan a tener la forma de los de verdad. Un helper
   `_criterion(unit_id) -> str` deja el diff legible.
2. **`test_needs_both_ports_and_a_commit_function` compara el conjunto exacto de parámetros** de
   `RunExecution.__init__`: hay que añadir `allowed_commands` a ese conjunto (y `max_tokens` si la #10
   ya está mergeada). No cambies la aserción a un subconjunto: el test existe para congelar el grafo.
3. **No cambies el puerto `CriterionVerifier` ni `CriterionResultDTO`.** El rechazo no es un resultado
   de verificación: no hay código de salida ni log.
4. **`allowed_commands` va al final y con valor por defecto `DEFAULT_ALLOWED_COMMANDS`** (nunca vacío,
   nunca `None`): un valor por defecto vacío dejaría la aplicación sin lista blanca y rompería R24.
5. **La comprobación va antes de reservar artefactos y de llamar al agente**, no dentro de
   `_run_with_repair`. Si se mete en el bucle, R19/R20 (no llamar al agente, no reservar) se rompen.
6. **`openapi.yaml` no se toca.** No ejecutes `scripts/export_openapi.py` como parte del trabajo: el
   fichero tiene que quedar **idéntico**. Si al ejecutarlo aparece un diff, es que has tocado
   `presentation/` (o que el `openapi.yaml` de partida estaba desactualizado): párate y repórtalo.
7. **`alembic check` = 0 y ninguna migración nueva.** No se persiste nada nuevo: el motivo del rechazo
   viaja en el `reason` que ya existe y el log en el `criterion_log` que ya existe.
8. **El truncado se aplica al log ya compuesto**, incluido el sintético de un comando mudo
   (`"el criterio salió con código N"`). No añadas ramas de truncado por flujo (`stdout`/`stderr`).
9. **`max_log_chars=0` significa sin límite** (coherente con `EXECUTION_MAX_TOKENS` de la #10): no lo
   interpretes como «log vacío».
10. **El valor por defecto del ajuste y `DEFAULT_ALLOWED_COMMANDS` tienen que seguir siendo la misma
    lista.** Hay un test que los compara (§11): si cambias uno, cambia el otro.
11. **No toques `tests/layout/test_execution_scope.py` ni `tests/layout/test_http_contract.py`.** Si
    alguno se pone rojo, el diseño se ha torcido: documéntalo y para.
12. **Precondición:** la #10 (`presupuesto`, `in_progress` al escribir este spec) comparte
    `run_execution.py` y `test_run_execution.py`. Empieza con la #10 mergeada y verde; si no lo está,
    **para** y repórtalo.
