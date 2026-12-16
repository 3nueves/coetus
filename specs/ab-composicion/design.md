# Design — Feature #15 `ab-composicion`

> El experimento es **una herramienta de medida, no una parte del producto**. Vive en `scripts/` y
> escribe su informe en `progress/`. El producto no se toca: cero endpoints nuevos, cero cambios de
> dominio, `openapi.yaml` idéntico y ninguna migración (`alembic check` = 0).
>
> Tres decisiones mandan en todo el diseño:
>
> 1. **Se reutiliza el producto, no se reimplementa.** Los dos modos se ejecutan con los adaptadores y
>    los casos de uso reales (`compose_team`, `CreateContract`, `LaunchExecution`, `RunExecution`,
>    `GetExecution`, `LlmAgentRunner`, `ShellCriterionVerifier`, los repositorios SQLAlchemy). El
>    script solo aporta lo que no existe: las fixtures, el bucle del modo de un solo agente, la
>    medida y el informe.
> 2. **La barra es la misma para los dos modos.** Los dos se juzgan con los **mismos comandos** de
>    criterio de la tarea, ejecutados con el verificador real en el workspace de cada modo. Sin eso no
>    hay comparación posible, solo anécdota.
> 3. **El veredicto se deriva de los números.** El informe no lo escribe una mano: lo compone una
>    función a partir de la regla declarada. Si el equipo no gana, el informe lo dice; si empata,
>    también.

## 1. El problema, en una frase

Hoy el producto promete que **un equipo compuesto por encaje hace el trabajo mejor que un solo agente**,
y nadie lo ha medido: sin la medida, componer por encaje es una opinión. Esta feature construye la
medida —la misma tarea, el mismo modelo y los mismos criterios en los dos modos— y deja los números
por tarea y el agregado, con un veredicto que no se puede adornar.

## 2. Qué es exactamente cada modo

| | **(a) Un solo agente, sin contrato** | **(b) Equipo con contrato** |
|---|---|---|
| Quién escribe | Un agente: el que la composición asigna al nivel `hard` de la tarea (el titular del equipo) | Los miembros del equipo compuesto, uno por unidad |
| Qué recibe | La tarea entera (`statement`) y **todos** los ficheros de la tarea | Su unidad, **sus** artefactos, las interfaces que produce o consume y **su** criterio |
| Reparto por unidades | No | Sí (unidades con dependencias) |
| Propiedad de artefactos | No (el conjunto de ficheros de la tarea es suyo entero) | Sí (cada unidad es dueña solo de los suyos) |
| Interfaces declaradas | Ninguna | Las del contrato |
| Criterios por unidad | No | Sí, uno por unidad |
| Reparación | Solo N1 (mismo agente, con el log del criterio). Donde el producto cambiaría de agente, para | N1 → N2 → N3, con presupuesto por unidad |
| Juez (la barra) | Los criterios de la tarea | Los criterios de la tarea (**los mismos**) |

**Cómo se le da "la tarea entera" a (a) sin duplicar el adaptador.** El modo (a) usa el **mismo**
`LlmAgentRunner` con un único `AgentContext`:

```python
AgentContext(
    unit_id=f"{task.id}-completa",
    title=task.statement,          # la tarea entera, sin trocear
    agent_id=agent.id,
    artifacts=list(task.files),    # TODOS los ficheros de la tarea: no hay reparto
    criterion=task.criterion_text, # " && ".join(criterios): la barra común, en texto
    interfaces=[],                 # sin contrato no hay interfaces declaradas
)
```

Consecuencias, dichas en voz alta (son limitaciones del experimento, §13):

- El prompt del sistema es el del producto (`LlmAgentRunner.SYSTEM_PROMPT`) y dice «escribe solo los
  artefactos declarados». El modo (a) hereda esa regla con **todo** el conjunto de ficheros de la
  tarea; el modo (b) la hereda **troceada** (cada unidad solo lo suyo). La restricción es más laxa
  para (a), nunca más dura: si (a) pierde, no es por esto.
- El modo (a) recibe la barra común como `criterio` (el `AgentContext` exige un criterio no vacío:
  `AgentContext.__post_init__`). Eso le da a (a) un **mejor** contexto de reparación que el que
  reciben las unidades de (b), que solo ven su propio criterio. También va a favor de (a).
- La temperatura es la del producto (`temperature: 0`, fija en `LlmAgentRunner`): no hay nada que
  configurar y los dos modos la comparten.

## 3. Flujo de datos

```bash
$ python -m scripts.ab_composicion            # (o --tasks calculadora --repeats 2)
   │
   ▼
scripts/ab_composicion/__main__.py
   │  Settings(_env_file=<raíz>/.env)  →  modelo, formato, precio, timeouts
   │  motor SQLite en memoria + esquema + siembra del catálogo y de la tarea
   │  adaptadores REALES: LlmAgentRunner, ShellCriterionVerifier, InMemoryEventBus
   ▼
scripts/ab_composicion/experiment.py   (Experiment.run)
   │  por tarea × por repetición:
   │    ├── modo (b): compose_team → SQLAlchemyTeamRepository.save → CreateContract
   │    │            → LaunchExecution → RunExecution → GetExecution
   │    └── modo (a): AgentContext(tarea entera) → LlmAgentRunner → N1 con el error
   │    └── juicio común: ShellCriterionVerifier con los criterios de la tarea
   ▼
scripts/ab_composicion/report.py
   │  verdict() → frase derivada · render_markdown() · write_report()
   ▼
progress/ab_composicion.md   +   progress/ab_composicion.json
```

## 4. Archivos

### Nuevos (todos dentro de `scripts/ab_composicion/`)

| Fichero | Qué es |
|---|---|
| `scripts/ab_composicion/__init__.py` | Docstring del paquete. Sin lógica |
| `scripts/ab_composicion/fixtures.py` | Los datos del experimento: `CATALOG`, `TASKS`, `FIXTURES_VERSION`, los tipos `TaskFixture` / `UnitFixture` / `InterfaceFixture` y los dos errores del experimento (`UnknownTaskError`, `MissingLevelError`). Puro, sin IO |
| `scripts/ab_composicion/measurement.py` | La barra común y las medidas: los nombres de los modos, los DTOs de la medida y `judge()` |
| `scripts/ab_composicion/database.py` | Motor SQLite en memoria, esquema y siembra del catálogo y de la tarea |
| `scripts/ab_composicion/single_agent.py` | El modo (a): un contexto, un agente y el bucle de intentos |
| `scripts/ab_composicion/team_contract.py` | El modo (b): composición, contrato, lanzamiento y ejecución reales |
| `scripts/ab_composicion/experiment.py` | `Experiment`: los dos modos por tarea, las repeticiones y el agregado |
| `scripts/ab_composicion/report.py` | `verdict()`, `render_markdown()`, `write_report()` y el texto fijo de lo que no se puede concluir |
| `scripts/ab_composicion/__main__.py` | La línea de comandos y el cableado real (Settings, SQLite, adaptadores) |

**Por qué `measurement.py` existe** (y no vive dentro de `experiment.py`): los dos modos y el informe
comparten los mismos tipos de medida y el mismo juez, pero `experiment.py` importa los dos modos. Si
`judge` y los DTOs vivieran en `experiment.py`, los modos tendrían que importarlo y habría un ciclo
(`experiment` → `single_agent` → `experiment`). Un módulo de medida sin dependencias rompe el ciclo:
los modos y el informe importan de ahí, y solo `experiment.py` importa los modos.

**Por qué los errores viven en `fixtures.py`**: `UnknownTaskError` lo lanza `find_tasks` y
`MissingLevelError` lo lanzan los dos modos cuando una tarea declara un nivel que su composición no
cubre. Los dos son errores **de las fixtures** (de los datos del experimento), no del producto, y por
eso viven con los datos que los provocan. El modo (a) y el modo (b) los importan de ahí.

**Por qué un paquete y no un fichero suelto** (como `scripts/export_openapi.py`): el experimento tiene
tres cosas separables —los datos (fixtures), la ejecución (los dos modos) y el informe— y sus tests
tienen que importarlas **sin ejecutar la CLI ni tocar la red**. Un paquete con `__main__` permite
`python -m scripts.ab_composicion` para ejecutarlo y `import scripts.ab_composicion.experiment` para
probarlo. Un fichero único obligaría a los tests a cargarlo por ruta y a la CLI a convivir con el
`if __name__ == "__main__"`.

### Modificados

| Fichero | Qué cambia |
|---|---|
| `progress/ab_composicion.md` | El informe (lo escribe el comando) |
| `progress/ab_composicion.json` | Las medidas en crudo (lo escribe el comando) |
| `progress/impl_ab-composicion.md` | El mapa de trazabilidad del `implementer` |
| `feature_list.json` | Esta feature: `pending` → `spec_ready` (ya hecho) → `in_progress` → `done` |

### NO se toca (regla dura, R37)

`src/coetus/**` (ni `domain/`, ni `application/`, ni `infrastructure/`, ni `presentation/`, ni
`main.py`), `tests/**` de los módulos existentes, `alembic/**`, `openapi.yaml`, `pytest.ini`,
`requirements.txt`, `AGENTS.md`, `docs/**`.

Los tests del experimento viven en `tests/scripts/` (carpeta nueva) y **no modifican** ningún test
existente.

## 5. Las fixtures (los datos del experimento)

```python
# scripts/ab_composicion/fixtures.py
FIXTURES_VERSION = "1"


@dataclass(frozen=True)
class UnitFixture:
    """Una unidad del contrato del experimento: su nivel, sus ficheros y su criterio."""

    id: str
    title: str
    level: str                      # hard | medium | soft → qué miembro del equipo la ejecuta
    artifacts: tuple[str, ...]
    depends_on: tuple[str, ...]
    criterion: str


@dataclass(frozen=True)
class InterfaceFixture:
    """Una interfaz declarada entre dos unidades del experimento."""

    signature: str
    produces: str
    consumes: str
    artifact: str


@dataclass(frozen=True)
class TaskFixture:
    """Una tarea del experimento: lo que se le pide, su equipo esperado y su barra común."""

    id: str
    title: str
    difficulty: str                 # trivial | facil | media | dificil
    statement: str                  # el enunciado que se le da al modelo en los DOS modos
    required_profile: RequiredProfile
    criticity: Criticity
    units: tuple[UnitFixture, ...]
    interfaces: tuple[InterfaceFixture, ...]
    criteria: tuple[str, ...]       # la barra común: los mismos comandos para los dos modos

    @property
    def files(self) -> tuple[str, ...]:
        """Todos los ficheros de la tarea: la unión de los artefactos de sus unidades."""

    @property
    def criterion_text(self) -> str:
        """La barra común en texto, que es lo que el modo de un solo agente ve como criterio."""


CATALOG: tuple[Agent, ...] = (...)   # los agentes del experimento, con perfiles fijos
TASKS: tuple[TaskFixture, ...] = (...)  # las seis tareas
```

### Las seis tareas (R35)

| id | dificultad | unidades | qué se le pide (enunciado) | barra común |
|---|---|---|---|---|
| `suma` | trivial | 1 (`hard`) | «Escribe `sumar.py` con una función `sumar(a, b)` que devuelva la suma de dos números.» | `python3 -c "from sumar import sumar; assert sumar(2, 3) == 5; assert sumar(-1, 1) == 0"` |
| `calculadora` | facil | 3 (`hard`, `medium`, `soft`, con 2 dependencias y 2 interfaces) | «Escribe una calculadora en tres ficheros: `sumar_restar.py` (sumar, restar), `multiplicar_dividir.py` (multiplicar, dividir) y `calculadora.py`, que reexporte las cuatro funciones.» | `python3 -c "from calculadora import sumar, restar, multiplicar, dividir; assert sumar(2,3)==5; assert restar(5,2)==3; assert multiplicar(3,4)==12; assert dividir(8,2)==4"` |
| `iban` | media | 1 (`hard`) | «Escribe `iban.py` con `normalizar_iban(iban)` (quita espacios y pasa a mayúsculas) e `iban_valido(iban)` (valida el dígito de control con el módulo 97).» | `python3 -c "from iban import normalizar_iban; assert normalizar_iban('es91 2100 0418 4502 0005 1332') == 'ES9121000418450200051332'"` y `python3 -c "from iban import iban_valido; assert iban_valido('ES9121000418450200051332'); assert not iban_valido('ES9121000418450200051333')"` |
| `notas` | media | 2 (`hard`, `medium`, con 1 dependencia y 1 interfaz) | «Escribe `estadisticas.py` con `media(notas)` y `mediana(notas)`, e `informe.py` con `resumen(notas)`, que devuelva un texto con la media y la mediana.» | `python3 -c "from informe import resumen; texto = resumen([5, 7, 9]); assert '7' in texto and '7.0' in texto"` |
| `login` | dificil | 1 (`hard`) | «Escribe `auth.py` con `hash_password(password)` (hash con sal), `verify_password(password, hash)` y `register(usuarios, email, password)`, que rechace contraseñas de menos de 8 caracteres y correos repetidos.» | `python3 -c "from auth import hash_password, verify_password, register; h = hash_password('secreta123'); assert h != 'secreta123'; assert verify_password('secreta123', h); assert not verify_password('otra', h); usuarios = {}; assert register(usuarios, 'a@b.c', 'corta') is False"` |
| `csv` | dificil | 3 (`hard`, `medium`, `soft`, con 2 dependencias y 2 interfaces) | «Escribe `parser.py` con `leer_csv(texto)` (cabecera y filas como diccionarios), `agregado.py` con `sumar_por(filas, columna)` y `render.py` con `render(agregado)`, que devuelva el agregado ordenado de mayor a menor.» | `python3 -c "from parser import leer_csv; from agregado import sumar_por; from render import render; filas = leer_csv('ciudad,ventas\nmadrid,10\nlugo,5\nmadrid,7\n'); assert sumar_por(filas, 'ventas') == {'madrid': 17, 'lugo': 5}; assert render({'lugo': 5, 'madrid': 17}).splitlines()[0].endswith('17')"` |

Detalles decididos:

- **Seis tareas, no una.** Con una sola, el resultado es anecdótico (y el informe lo dice, §13). Se
  cubren los cuatro niveles de dificultad y los tres casos que importan: una unidad sola (donde el
  equipo **no** puede aportar reparto y compite con el agente solo casi en igualdad: `suma`, `iban`,
  `login`), dos o tres unidades encadenadas (`notas`, `calculadora`, `csv`).
- **Criterios con `python3`** (R36): está en la lista blanca por defecto
  (`criterion_allowed_commands` = `python,python3,pytest,node,npm test,make`) y existe en macOS y en
  Linux. Ningún criterio necesita dependencias del proyecto ni de terceros: el código que escriba el
  modelo es Python de biblioteca estándar.
- **Los ficheros de la tarea son la unión de los artefactos de sus unidades**, y cada artefacto tiene
  un dueño único (lo exige `Contract.__post_init__`). No se declaran a mano: se derivan.
- **La fixture declara el nivel (`hard`/`medium`/`soft`) de cada unidad**, no el agente. El agente lo
  pone la composición real (§7): así el experimento no elige a mano quién hace qué.
- **El catálogo y los perfiles requeridos se eligen para que cada tarea componga un equipo que cubra
  los niveles que sus unidades declaran.** Eso no se confía a la vista: lo comprueba un test con la
  composición real, sin red (§15, `test_every_task_composes_a_team_that_covers_its_units`), y el
  comando falla en voz alta si no se cumple (R16).

## 6. La base en memoria (R5)

```python
# scripts/ab_composicion/database.py
SQLITE_URL = "sqlite+aiosqlite:///:memory:"


async def create_in_memory_database() -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """Crea el motor SQLite en memoria y su esquema (el mismo que los tests)."""


async def seed_catalog_and_task(
    session_factory: async_sessionmaker[AsyncSession],
    fixtures: Sequence[TaskFixture],
) -> None:
    """Siembra el catálogo de agentes y las tareas del experimento."""
```

- **El motor se crea como en `tests/conftest.py`** (`create_async_engine(SQLITE_URL)`), y la factoría
  de sesiones con la del producto (`shared.infrastructure.database.create_session_factory`). El
  esquema se crea con `Base.metadata.create_all`, que ya conoce los modelos de los cuatro módulos
  (`tests/conftest.py` los importa por el mismo motivo: registrar las tablas).
- **La siembra usa los repositorios reales**: `SQLAlchemyAgentRepository.save` para el catálogo y
  `SQLAlchemyTaskRepository.save` para cada tarea. No hay repositorios de mentira en el script.
- **Por qué hace falta la tarea en la base**: `RunExecution` la lee por el puerto `TaskReader` para la
  reparación N2/N3 (`_required_profile`), y `CreateContract` la lee para validar que existe. Sin la
  fila, la reparación no funcionaría y el modo (b) no sería el del producto.
- **Por qué SQLite y no PostgreSQL**: el experimento no mide la base de datos; mide al modelo. SQLite
  en memoria ya es dependencia del proyecto (`aiosqlite`), no necesita servicio, no deja estado y hace
  que el comando sea reproducible en cualquier máquina (R5).

## 7. El modo de equipo con contrato (R13–R17)

Se usa **el flujo real del producto**, sin HTTP:

```python
# scripts/ab_composicion/team_contract.py
async def run_team_contract(
    task: TaskFixture,
    session_factory: async_sessionmaker[AsyncSession],
    runner: AgentRunner,
    verifier: CriterionVerifier,
    workspace_root: str,
    workspace: str,
    price_per_million_tokens: float,
    repair_budget: int,
    allowed_commands: Sequence[str],
) -> ArmMeasurement:
    """Ejecuta la tarea con el equipo compuesto y su contrato, y devuelve la medida."""
```

Pasos, con el producto en cada uno:

1. **Composición** (R13): `compose_team(task.required_profile, list(CATALOG))` → `(team, evaluated)`.
   Es la función pura del producto; el script no calcula afinidad ni cobertura.
2. **Asignación de unidades** (R15): el nivel → agente elegido por la composición, leído de los
   `CandidateScore` (`{score.level: score.agent_id for score in evaluated if score.selected}`). Si un
   nivel que una unidad declara no aparece, se para con `MissingLevelError(task.id, level)` (R16), que
   vive en `fixtures.py`.
3. **El equipo se guarda** (lo necesita `CreateContract` para leerlo): `SQLAlchemyTeamRepository(session).save(team, task.id)`.
4. **El contrato se crea con el caso de uso real** (R14): `CreateContract(task_reader=TaskReadAdapter(session), team_reader=TeamReadAdapter(session), contract_repository=SQLAlchemyContractRepository(session), event_bus=InMemoryEventBus()).execute(task.id, units, interfaces)`,
   con las unidades y las interfaces de la fixture convertidas a `UnitDraft` / `InterfaceDraft`.
   El contrato es **el mismo en cada ejecución** (mismo reparto, mismos artefactos, mismos criterios,
   mismas dependencias): eso es la parte «mismo contrato» de R14 y del criterio de aceptación 4.
5. **Se lanza**: `LaunchExecution(contract_repository, execution_repository, price_per_million_tokens).execute(contract_id, workspace)`.
6. **Se ejecuta con la tarea de fondo real** (R17):

   ```python
   RunExecution(
       contract_repository=contract_repository,
       execution_repository=SQLAlchemyExecutionRepository(session),
       reserve_artifact=ReserveArtifact(contract_repository=contract_repository, event_bus=event_bus),
       deliver_unit=DeliverUnit(contract_repository=contract_repository, event_bus=event_bus),
       agent_runner=runner,                 # el adaptador real que le pasa el experimento
       criterion_verifier=verifier,         # idem
       event_bus=event_bus,
       commit_fn=session.commit,
       task_reader=TaskReadAdapter(session),
       agent_catalog=AgentCatalogAdapter(session),
       repair_budget=repair_budget,
       repair_global_budget=repair_budget,
       max_tokens=0,                        # sin techo: el experimento mide el gasto, no lo limita
       allowed_commands=allowed_commands,
   )
   ```

7. **Se lee el resultado** con la query real: `GetExecution(execution_repository, price_per_million_tokens).execute(execution_id)`
   → `ExecutionDTO` con `outcomes` (estado, motivo, intentos y uso por unidad), `tokens` y
   `estimated_cost`.
8. **Se juzga la barra común** (§8) y se compone el `RunMeasurement`.

Detalles decididos:

- **`repair_global_budget = repair_budget`** (2 y 2): el presupuesto global de la ejecución es un
  techo de seguridad del producto para una ejecución de muchas unidades; en el experimento, con una
  ejecución por tarea y tres unidades como mucho, el presupuesto por unidad es el que manda. Se fija
  al mismo valor para que una ejecución no se corte a mitad por el techo global y la medida sea
  comparable.
- **`max_tokens = 0`** (sin techo): el producto tiene un techo configurable (`EXECUTION_MAX_TOKENS`),
  pero el experimento mide el gasto. Un techo convertiría la medida en un recorte y añadiría una
  escalada que no es del experimento.
- **Los eventos se publican de verdad** (`InMemoryEventBus`), aunque no haya suscriptores: es el
  mismo bus del producto y no cuesta nada.
- **El modo (b) no recibe ninguna ventaja de contexto**: cada unidad ve solo su unidad, sus artefactos,
  sus interfaces y su criterio (así lo construye `build_agent_context`), y **no** ve la barra común.
  Es la asimetría de §2 y se declara en el informe.

## 8. La barra común y el modo de un solo agente

```python
# scripts/ab_composicion/measurement.py
SINGLE_AGENT_MODE = "single_agent"
TEAM_CONTRACT_MODE = "team_contract"


async def judge(
    verifier: CriterionVerifier,
    workspace: str,
    criteria: Sequence[str],
) -> list[CriterionMeasurement]:
    """Ejecuta TODOS los criterios de la tarea en ese workspace y devuelve su resultado."""
```

`judge` es **el único** camino de juicio: lo usan los dos modos (R18, R19). Ejecuta cada criterio con
el verificador real (que en producción es `ShellCriterionVerifier` y en los tests un doble) y devuelve
una entrada por criterio, con su log. Una tarea pasa cuando **todos** sus criterios pasan.

```python
# scripts/ab_composicion/single_agent.py
NO_SECOND_AGENT_REASON = "el modo de un solo agente no tiene un segundo agente a quien cambiar"


async def run_single_agent(
    task: TaskFixture,
    agent: Agent,
    runner: AgentRunner,
    verifier: CriterionVerifier,
    workspace_root: str,
    workspace: str,
    repair_budget: int,
) -> ArmMeasurement:
    """Ejecuta la tarea con un solo agente y devuelve la medida de sus intentos."""
```

El bucle de intentos (R7–R12), reutilizando las reglas puras de reparación del producto
(`budget_exhausted`, `next_level`, `UnitAttempt`, `ORIGINAL_ATTEMPT`, `RETRY_WITH_CONTEXT`,
`AGENT_FAILED_REASON`, `CRITERION_FAILED_REASON`, `BUDGET_EXHAUSTED_REASON`):

1. Contexto único (el de §2). Primer intento con `level=ORIGINAL_ATTEMPT` y `previous_error=None`.
2. `runner.run(context, workspace)`, con `previous_error` ya puesto en el contexto del intento; si
   lanza, el intento se registra fallido con `f"{AGENT_FAILED_REASON}: {exc}"` y **se para** (R12): es
   la misma política que el producto, que no reintenta cuando el agente falla.
3. Se suma el uso del intento y se juzga con `judge`.
4. Si pasa, se para y **ese juicio es el resultado final** de la tarea en este modo (no se vuelve a
   ejecutar los criterios).
5. Si no pasa: `budget_exhausted(attempts, repair_budget)` → parar con `BUDGET_EXHAUSTED_REASON` (R11);
   `next_level(attempts) != RETRY_WITH_CONTEXT` → parar con `NO_SECOND_AGENT_REASON` (R10); si no,
   el siguiente intento es `RETRY_WITH_CONTEXT` con el log del criterio en `previous_error` (R9).

**Por qué el modo (a) se para donde el producto cambiaría de agente.** La política de reparación del
producto es: original → N1 (mismo agente, con el error real) → N2 (otro agente del equipo) → N3
(recomponer). Un solo agente **no tiene** N2 ni N3: no hay equipo del que sacar otro candidato. Darle
más reintentos con el mismo agente sería inventarle una política que el producto no tiene y regalarle
trabajo. Por eso (a) hace exactamente los mismos intentos que haría el producto si no pudiera cambiar
de agente, y **lo dice en el motivo de la parada**. En el informe, el retrabajo se compara con eso a
la vista.

## 9. Las medidas

```python
# scripts/ab_composicion/measurement.py
@dataclass(frozen=True)
class CriterionMeasurement:
    """Resultado de un criterio de la barra común."""

    criterion: str
    passed: bool
    log: str


@dataclass(frozen=True)
class UnitMeasurement:
    """Resultado de una unidad del modo de equipo."""

    unit_id: str
    agent_id: str               # quién la escribió: el reparto se ve en el informe
    status: str                 # entregada | fallida | escalada
    attempts: int
    reason: str | None


@dataclass(frozen=True)
class RunMeasurement:
    """Una ejecución de una tarea en un modo, con todo lo que costó."""

    criteria: list[CriterionMeasurement]
    attempts: int
    retries: int
    tokens: TokenUsage
    cost: float | None
    duration_seconds: float
    files: list[str]
    units: list[UnitMeasurement]
    reason: str | None

    @property
    def passed(self) -> bool:
        """La tarea pasa si pasan todos los criterios de la barra común."""


@dataclass(frozen=True)
class ArmMeasurement:
    """Un modo sobre una tarea: sus ejecuciones (repeticiones) y quién trabajó."""

    mode: str
    members: list[str]
    runs: list[RunMeasurement]


@dataclass(frozen=True)
class TaskMeasurement:
    """Una tarea del experimento: su fixture y la medida de los dos modos."""

    task_id: str
    title: str
    difficulty: str
    units: int
    criteria: list[str]
    modes: dict[str, ArmMeasurement]


@dataclass(frozen=True)
class ExperimentMeasurement:
    """Todo el experimento: su cabecera, sus tareas y su veredicto."""

    fixtures_version: str
    generated_at: datetime
    workspaces_dir: str
    model: str
    base_url: str
    response_format: str
    price_per_million_tokens: float
    repair_budget: int
    repeats: int
    tasks: list[TaskMeasurement]
```

```python
# scripts/ab_composicion/experiment.py
class Experiment:
    """Ejecuta cada tarea en los dos modos y mide lo que cuesta cada uno."""

    def __init__(
        self,
        runner: AgentRunner,
        verifier: CriterionVerifier,
        session_factory: async_sessionmaker[AsyncSession],
        workspace_root: str,
        model: str = "",
        base_url: str = "",
        response_format: str = "",
        price_per_million_tokens: float = 0.0,
        repair_budget: int = DEFAULT_REPAIR_BUDGET,
        allowed_commands: Sequence[str] = DEFAULT_ALLOWED_COMMANDS,
        fixtures_version: str = FIXTURES_VERSION,
        clock: Callable[[], datetime] = _utc_now,
        timer: Callable[[], float] = time.monotonic,
    ) -> None: ...

    async def run(
        self,
        tasks: Sequence[TaskFixture] = TASKS,
        repeats: int = 1,
    ) -> ExperimentMeasurement:
        """Ejecuta las tareas en los dos modos, repite y agrega."""
```

Detalles decididos:

- **`intentos` = llamadas al modelo; `reintentos` = intentos que no son el original.** Son las dos
  cifras del retrabajo. La comparación honesta es `reintentos` (los intentos mínimos no son
  comparables: (b) hace **una llamada por unidad** y (a) una por tarea). El informe lo dice con las
  dos columnas a la vista.
- **Los tokens salen del proveedor**, no de una estimación propia: `LlmAgentRunner` devuelve
  `provider_usage(payload) or estimated_usage(...)`, y el modo (b) los acumula por intento y por
  unidad (`Execution.tokens_spent`). El coste se calcula con la función pura del producto
  (`estimated_cost`, precio de `LLM_PRICE_PER_MILLION_TOKENS`).
- **El tiempo es de pared** (`time.monotonic`), del modo entero: desde el primer intento hasta
  después del juicio final. Incluye los criterios y las reparaciones. `timer` es inyectable para que
  los tests no dependan del reloj.
- **`members` es el equipo que la composición eligió**, no solo quien escribió: una tarea con una sola
  unidad usa un solo miembro (el del nivel `hard`) y el resto del equipo no trabaja. Para que el
  reparto se vea sin adornos, cada `UnitMeasurement` lleva su `agent_id`: el informe dice quién
  escribió cada unidad y cuántos miembros trabajaron de verdad.
- **`files`** son los ficheros que el agente dijo haber escrito (`AgentRunDTO.written_paths` en (a);
  los `written_paths` de los intentos en (b)). Es la evidencia de qué se escribió, sin volcar el
  código al informe.
- **Una llamada que falla no aporta uso** (ni en (a) ni en (b): `RunExecution` tampoco lo cuenta,
  porque el adaptador lanza antes de devolver `AgentRunDTO`). Limitación declarada en el informe.
- **`repeats`**: con `--repeats N` cada modo se ejecuta N veces por tarea y el agregado da la **media**
  de intentos, tokens, coste y tiempo, además de cuántas ejecuciones pasaron. Una tarea cuenta como
  pasada por un modo solo si pasó en **todas** sus repeticiones (R32).

## 10. El informe y el veredicto

```python
# scripts/ab_composicion/report.py
WINNER_TEAM = "team_contract"
WINNER_SINGLE = "single_agent"
WINNER_TIE = "tie"

VERDICT_RULE = (
    "gana el modo que pasa los criterios en más tareas; si los dos pasan en las mismas, empatan"
)

NOT_CONCLUDED: tuple[str, ...] = (...)   # §13, en texto fijo

@dataclass(frozen=True)
class Verdict:
    """El veredicto derivado de los números, con la frase que lo dice."""

    winner: str
    tasks_passed: dict[str, int]
    tasks_total: int
    sentence: str


def verdict(measurement: ExperimentMeasurement) -> Verdict:
    """Deriva el veredicto de las tareas que pasan los criterios en cada modo."""


def render_markdown(measurement: ExperimentMeasurement, verdict: Verdict) -> str:
    """Compone el informe legible: cabecera, por tarea, agregado, veredicto y límites."""


def write_report(
    measurement: ExperimentMeasurement,
    report_dir: Path,
    verdict: Verdict,
) -> tuple[Path, Path]:
    """Escribe `ab_composicion.md` y `ab_composicion.json` y devuelve sus rutas."""
```

- **`verdict()` es una función pura y derivada.** Recibe la medida y devuelve el ganador y la frase;
  no hay ningún texto de conclusión escrito a mano en el informe. Las tres frases son plantillas
  fijas con los números dentro:

  | Caso | Frase |
  |---|---|
  | Gana el equipo | `Gana el equipo con contrato: pasa los criterios en {t} de {n} tareas, frente a {s} de {n} del agente solo.` |
  | Gana el agente solo | `Gana el agente solo: pasa los criterios en {s} de {n} tareas, frente a {t} de {n} del equipo con contrato.` |
  | Empate | `Empatan: los dos modos pasan los criterios en {t} de {n} tareas.` |

- **El empate no se rompe con el coste.** Si los dos pasan los mismos criterios, el informe dice
  «empatan» y a continuación **muestra** los números de coste, retrabajo y tiempo, sin nombrar
  ganador por ellos: el veredicto es sobre pasar los criterios, y el resto se lee, no se juzga. Así no
  hay forma de adornar un empate como victoria.
- **El informe legible lleva**: la cabecera (R28), «Qué se mide y con qué regla», la tabla por tarea
  (una fila por tarea y modo, con criterios pasados, intentos, reintentos, tokens, coste y tiempo), el
  agregado (R33), el veredicto, «Lo que este experimento NO puede concluir» (R34) y la trazabilidad
  (rutas del JSON y de los workspaces, y los criterios usados).
- **El fichero de datos lleva lo mismo, en JSON** (R27): cabecera, por tarea y modo con **cada
  ejecución** (criterios con su log, intentos, tokens, coste, tiempo, ficheros, motivo y, en (b), las
  unidades con su estado y sus intentos), el agregado y el veredicto. Es la traza que permite auditar
  el informe sin volver a llamar al modelo.
- **El texto de los límites vive en `NOT_CONCLUDED`** (una sola fuente): se escribe en el JSON y en el
  Markdown, así que el informe no puede «olvidarse» de lo que no puede concluir.

### Estructura del JSON

```json
{
  "experiment": "ab-composicion",
  "fixtures_version": "1",
  "generated_at": "2026-12-15T21:00:00+00:00",
  "workspaces_dir": "/tmp/ab-composicion-xxxx",
  "model": "openai/gpt-4o-mini",
  "base_url": "https://openrouter.ai/api/v1",
  "response_format": "json_schema",
  "price_per_million_tokens": 0.15,
  "repair_budget": 2,
  "repeats": 1,
  "verdict": {
    "rule": "gana el modo que pasa los criterios en más tareas; si los dos pasan en las mismas, empatan",
    "winner": "team_contract",
    "tasks_passed": {"single_agent": 2, "team_contract": 4},
    "tasks_total": 6,
    "sentence": "Gana el equipo con contrato: pasa los criterios en 4 de 6 tareas, frente a 2 de 6 del agente solo."
  },
  "tasks": [
    {
      "task_id": "calculadora",
      "title": "Calculadora",
      "difficulty": "facil",
      "units": 3,
      "criteria": ["python3 -c ..."],
      "modes": {
        "single_agent": {
          "members": ["ag-1"],
          "runs": [
            {
              "passed": true,
              "attempts": 2,
              "retries": 1,
              "tokens": {"input": 900, "output": 400, "total": 1300},
              "cost": 0.000195,
              "duration_seconds": 14.2,
              "files": ["calculadora.py", "sumar_restar.py"],
              "reason": null,
              "criteria": [{"criterion": "python3 -c ...", "passed": true, "log": ""}],
              "units": []
            }
          ]
        },
        "team_contract": {
          "members": ["ag-1", "ag-2", "ag-4"],
          "runs": [
            {
              "passed": false,
              "attempts": 5,
              "retries": 2,
              "tokens": {"input": 3100, "output": 1900, "total": 5000},
              "cost": 0.00075,
              "duration_seconds": 41.8,
              "files": [],
              "reason": null,
              "criteria": [{"criterion": "python3 -c ...", "passed": false, "log": "AssertionError"}],
              "units": [
                {"unit_id": "u1", "agent_id": "ag-1", "status": "entregada", "attempts": 1, "reason": null},
                {"unit_id": "u3", "agent_id": "ag-4", "status": "escalada", "attempts": 3, "reason": "el criterio de la unidad falló"}
              ]
            }
          ]
        }
      },
      "aggregate": {
        "single_agent": {"runs": 1, "runs_passed": 1, "passed": true, "attempts": 2.0, "retries": 1.0, "tokens": 1300.0, "cost": 0.000195, "duration_seconds": 14.2},
        "team_contract": {"runs": 1, "runs_passed": 0, "passed": false, "attempts": 5.0, "retries": 2.0, "tokens": 5000.0, "cost": 0.00075, "duration_seconds": 41.8}
      }
    }
  ],
  "totals": {
    "single_agent": {"tasks": 6, "tasks_passed": 2, "runs": 6, "runs_passed": 2, "attempts": 9.0, "retries": 3.0, "tokens": 12000.0, "cost": 0.0018, "duration_seconds": 95.0},
    "team_contract": {"tasks": 6, "tasks_passed": 4, "runs": 6, "runs_passed": 4, "attempts": 21.0, "retries": 7.0, "tokens": 31000.0, "cost": 0.00465, "duration_seconds": 260.0}
  },
  "not_concluded": ["..."]
}
```

## 11. La línea de comandos y el cableado real

```bash
# Todo el experimento (las seis tareas, una vez cada una) → progress/ab_composicion.{md,json}
python -m scripts.ab_composicion

# Solo dos tareas y dos repeticiones de cada una
python -m scripts.ab_composicion --tasks suma,calculadora --repeats 2

# Guardando los workspaces para inspeccionarlos
python -m scripts.ab_composicion --workspaces-dir /tmp/ab-composicion-workspaces
```

```python
# scripts/ab_composicion/__main__.py
DEFAULT_REPORT_DIR = Path("progress")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Lee `--tasks`, `--repeats`, `--report-dir` y `--workspaces-dir`."""


def build_experiment(settings: Settings, workspaces_dir: str) -> Experiment:
    """Cablea los adaptadores REALES del producto y devuelve el experimento."""


async def main(
    argv: Sequence[str] | None = None,
    experiment: Experiment | None = None,
) -> Path:
    """Ejecuta el experimento y escribe el informe; devuelve la ruta del informe legible."""
```

- **`python -m scripts.ab_composicion`** (con `scripts/` como paquete de espacio de nombres desde la
  raíz del repositorio). `__main__.py` añade `src/` a `sys.path` como hace
  `scripts/export_openapi.py`, para que el comando funcione desde cualquier directorio de trabajo.
- **`--tasks`** valida los identificadores contra las fixtures: un id desconocido es un error claro
  (`el id desconocido: 'x'. Hay: suma, calculadora, ...`), no una ejecución vacía.
- **`--repeats`** por defecto **1** (una ejecución por tarea y modo): más repeticiones dan rango, pero
  cuestan dinero. El informe declara cuántas se hicieron.
- **`--report-dir`** por defecto `progress/` (R4); **`--workspaces-dir`**: si no se indica, se usa un
  directorio temporal (`tempfile.mkdtemp(prefix="ab-composicion-")`) que el comando **borra** al
  terminar, para no dejar basura en el repositorio; si se indica, se usa ese y se conserva.
- **`build_experiment`** es el único sitio con los adaptadores reales:

```python
runner = LlmAgentRunner(
    base_url=settings.llm_base_url,
    api_key=settings.llm_api_key,
    model=settings.llm_model,
    workspace_root=workspaces_dir,
    timeout_seconds=settings.llm_timeout_seconds,
    response_format=settings.llm_response_format,
)
verifier = ShellCriterionVerifier(
    workspace_root=workspaces_dir,
    timeout_seconds=settings.execution_criterion_timeout_seconds,
    max_log_chars=settings.execution_criterion_max_log_chars,
)
```

- **Los dos adaptadores comparten `workspace_root`**: el runner escribe dentro de
  `<workspaces_dir>/<tarea>/<modo>/r<n>` y el verificador ejecuta el criterio con ese directorio como
  `cwd`. El workspace es **relativo** (`WorkspacePath` lo exige) y distinto por modo (R6).
- **`main(experiment=...)` permite inyectar el experimento**: los tests de la CLI ejecutan el comando
  entero con dobles, sin red y sin procesos (R38).
- **`Settings(_env_file=<raíz del repositorio>/.env)`**: el comando lee el `.env` del repositorio
  aunque se lance desde otro directorio (el `.env` de este proyecto tiene el modelo y el precio
  reales).

## 12. Alternativas descartadas

1. **Un endpoint del producto (`POST /api/v1/experiments/ab`) o un botón en el tablero.** Descartada:
   el criterio de aceptación de la feature dice «un comando», el encargo prohíbe tocar el contrato
   HTTP, y un endpoint de experimento necesitaría autenticación (feature #12), persistencia y una
   migración para medir algo que se mira una vez. Es una herramienta, no una capacidad del producto.
2. **Hacer el experimento con pytest (`@pytest.mark.experiment`).** Descartada: el experimento llama
   al modelo y tarda minutos; la suite tiene que seguir siendo hermética y rápida (`./init.sh`). Los
   tests del experimento **doblan** los adaptadores; el comando real es un script.
3. **Reimplementar la llamada al modelo en el modo (a)** (un `httpx.AsyncClient` propio con su prompt
   y su parseo). Descartada: duplicaría el prompt, el protocolo JSON y la lectura del uso, y los dos
   modos dejarían de usar el mismo adaptador, que es justo lo que hace honesta la comparación (R20).
4. **Ejecutar el modo (a) con `RunExecution` y un contrato degenerado** (una unidad, un agente, todos
   los ficheros). Descartada: le daría al modo (a) la maquinaria que se define que **no** tiene
   (reserva y entrega de artefactos, propiedad) y, peor, en la reparación N3 `recompose_unit` saca un
   agente del **catálogo completo**: el «un solo agente» dejaría de ser un solo agente sin que se
   notara. El modo (a) tiene su propio bucle porque es otra cosa, no porque se duplique el producto:
   las decisiones (presupuesto, nivel, contexto, uso, motivos) las pone el producto.
5. **Repositorios de mentira en el script** (implementaciones en memoria de `ContractRepository` y
   `ExecutionRepository`). Descartada: `aiosqlite` ya es dependencia, los tests del proyecto ya usan
   SQLite en memoria y los repositorios reales están escritos y probados. Un doble de persistencia en
   el script sería código nuevo para medir peor (R5, R39).
6. **Dejar que el modelo redacte el contrato (`LlmContractDrafter`, feature #9).** Descartada: el
   contrato tiene que ser **el mismo** en cada ejecución (criterio de aceptación 4) y el borrador
   añadiría llamadas, coste y no determinismo justo en la variable que queremos controlar. El
   experimento mide **ejecutar**, no planificar. Consecuencia declarada: el coste del modo (b) **no**
   incluye esa llamada, que en producción sí existe y la paga el equipo (§13).
7. **Escribir la conclusión a mano después de leer los números.** Descartada: es exactamente lo que el
   criterio de aceptación prohíbe («no se inventan conclusiones»). El veredicto lo deriva `verdict()`
   de la regla declarada, y las tres frases posibles están en el diseño (§10).
8. **Comparar los intentos totales de los dos modos sin más.** Descartada: el modo (b) hace **una
   llamada por unidad** y el modo (a) una por tarea, así que los intentos totales no son comparables
   (una tarea de tres unidades arranca con 3 llamadas frente a 1). El informe da intentos **y**
   reintentos, y explica cuál es comparable.
9. **Ejecutar los dos modos en paralelo** para acortar el experimento. Descartada: competirían por el
   mismo servidor de modelo y el tiempo de pared —una de las cuatro medidas— dejaría de significar
   nada.
10. **Guardar los workspaces dentro de `progress/`.** Descartada: son código que escribe el modelo,
    útil para inspeccionar un caso concreto y ruido para el repositorio. Por defecto van a un
    directorio temporal que se borra, y `--workspaces-dir` los conserva donde el humano diga. Lo que
    se guarda en `progress/` es la medida (el informe y el JSON), que es lo que pide el criterio.

## 13. Qué NO puede concluir el experimento (R34)

Esta sección se escribe **también en el informe**, palabra por palabra, desde `NOT_CONCLUDED`:

1. **La muestra es pequeña y la elegimos nosotros.** Seis tareas de juguete escritas por las mismas
   personas que creen en el producto: no son una muestra representativa de trabajo real y el sesgo de
   selección es inevitable. Un resultado favorable no demuestra que el producto sirva para trabajo de
   verdad; uno desfavorable sí es una señal en contra.
2. **Un solo modelo y una sola temperatura.** Todo se mide con el modelo de `LLM_MODEL` (hoy
   `openai/gpt-4o-mini` vía OpenRouter) a `temperature: 0`. Otro modelo (más grande, más pequeño o
   local) puede repartirse el trabajo de otra manera: el resultado **no** se extrapola.
3. **Una sola ejecución por tarea por defecto.** El modelo no es determinista ni a temperatura 0; con
   `--repeats 1` cada celda de la tabla es una anécdota, no una distribución. `--repeats N` existe
   para ampliarla, y el informe dice cuántas repeticiones se hicieron.
4. **El experimento no mide la calidad del código**, solo si pasa los criterios. Un modo puede pasar
   con un código peor y otro fallar con un código mejor: la barra son los comandos de la tarea, no una
   revisión.
5. **No aísla qué parte del modo (b) gana.** El modo (b) es composición + reparto por unidades +
   propiedad + interfaces + criterios por unidad + reparación por niveles, todo junto. Si gana, este
   experimento **no** dice que lo que gana sea el grafo de afinidad: podría ser el reparto, o los
   criterios, o la reparación. Aislarlo pide una ablación (un contrato de una sola unidad, o un equipo
   compuesto al azar) que **no** está en esta feature.
6. **El coste del modo (b) está subestimado.** No incluye la llamada al modelo que redacta el contrato
   (feature #9) ni la del clasificador (la tarea llega ya clasificada en la fixture). En producción
   las dos existen y las paga el equipo, así que la ventaja de coste de (b) —si la hay— es menor en la
   realidad.
7. **El modo (a) está medido en su mejor versión.** Recibe al mejor agente para el nivel `hard`, todos
   los ficheros de la tarea y la barra común como contexto de reparación. Si el equipo gana **aun
   así**, la victoria es creíble; si el equipo pierde, hay que mirar si es por el reparto o por el
   contexto que le falta.
8. **El coste es una estimación, no una factura.** Son los tokens que reporta el proveedor (o su
   estimación conservadora) multiplicados por `LLM_PRICE_PER_MILLION_TOKENS`. Una llamada que falla no
   aporta uso y por tanto no suma gasto, ni en (a) ni en (b).
9. **No se mide el tiempo humano** (escribir la tarea, validar el borrador del contrato, leer el
   informe) ni el tiempo de espera percibido: el tiempo es el de pared del modo, con el modelo
   respondiendo en serie.

## 14. Capas, alcance y contrato (R37)

| Dónde | Qué cambia |
|---|---|
| `scripts/ab_composicion/` | **Todo** lo nuevo del experimento |
| `progress/ab_composicion.{md,json}` | El informe y sus datos (los escribe el comando) |
| `tests/scripts/` | Los tests del experimento (carpeta nueva) |
| `src/coetus/**`, `tests/{agents,tasks,teams,execution,layout,shared,config}/**`, `alembic/**`, `openapi.yaml`, `main.py`, `pytest.ini`, `requirements.txt` | **Nada** |

- **El contrato HTTP no cambia** (R37): no se añade ni se toca ningún endpoint, así que
  `tests/layout/test_http_contract.py` sigue verde tal cual y `openapi.yaml` **no se regenera**:
  exportarlo otra vez produce el mismo fichero (lo comprueba `tests/layout/test_openapi.py`, que ya
  existe).
- **Sin migración** (R37): el experimento crea su esquema con `Base.metadata.create_all` sobre SQLite
  en memoria; no toca `persistence/models.py`, así que `alembic check` sale 0 y
  `git status --short alembic/versions/` queda vacío.
- **El script sí sale a la red y sí lanza procesos**: es su trabajo (llama al modelo y ejecuta los
  criterios con el verificador real). Lo que **no** sale a la red es su suite de tests (R38): los
  tests inyectan dobles de `AgentRunner` y `CriterionVerifier` y usan SQLite en memoria. Los
  adaptadores reales solo los construye `build_experiment`, y el único test que lo mira comprueba los
  **tipos** construidos, sin ejecutarlos.
- **La regla de dependencia del producto no aplica a `scripts/`** (no es una capa del producto): el
  script es un punto de composición, como `main.py` o un test, y por eso puede cablear adaptadores de
  infraestructura. Lo que sí se respeta es que **no** importa `presentation/` (no arranca la API) y
  que no reimplementa ninguna regla de negocio (R39).

## 15. Tests (por fichero)

| Fichero | Qué fija | Requirements |
|---|---|---|
| `tests/scripts/test_ab_composicion_fixtures.py` (**nuevo**) | Las seis tareas con dificultad variada, cada una con unidades, artefactos, dependencias, interfaces y criterios; que los ficheros de la tarea son la unión de sus artefactos; que cada tarea **compone** con la composición real un equipo que cubre los niveles que sus unidades declaran; que un nivel sin cubrir detiene el experimento nombrando la tarea y el nivel; que cada tarea construye un `Contract` válido (dueño único, dependencias conocidas y sin ciclos, interfaces con artefacto propio); y que todo criterio empieza por un intérprete de la lista blanca | R13, R14, R15, R16, R35, R36, R39 |
| `tests/scripts/test_ab_composicion_single_agent.py` (**nuevo**) | El modo (a) con dobles: la tarea entera y todos los ficheros en el contexto, sin interfaces; el agente es el titular del `hard`; reintento N1 con el log del criterio en el contexto; parada por presupuesto; parada cuando la política pediría otro agente; parada cuando la llamada al agente falla; el juicio con los mismos comandos; y la medida de intentos, tokens, coste y tiempo | R6, R7, R8, R9, R10, R11, R12, R18, R19, R20, R21, R22, R23, R24, R25 |
| `tests/scripts/test_ab_composicion_team_contract.py` (**nuevo**) | El modo (b) con dobles y SQLite en memoria: el equipo sale de `compose_team`; cada unidad va al miembro de su nivel; el contrato es el de la fixture; la ejecución es la del producto (repositorios, reserva, entrega, reparación); el resultado por unidad con estado, intentos y motivo; el gasto y el tiempo; y que la tarea y el contrato viven en la base en memoria | R5, R6, R13, R14, R15, R17, R18, R19, R22, R23, R24, R25, R26, R39 |
| `tests/scripts/test_ab_composicion_report.py` (**nuevo**) | El veredicto derivado en los tres casos (gana el equipo, empate, gana el agente solo), que una tarea solo cuenta como pasada si pasa en todas las repeticiones, el detalle por tarea y el agregado, la cabecera con modelo, formato, versión de las fixtures, precio, presupuesto, marca de tiempo, workspaces y criterios, el JSON con los números de cada ejecución y la sección de lo que no se puede concluir | R22, R23, R24, R25, R26, R27, R28, R29, R30, R31, R32, R33, R34 |
| `tests/scripts/test_ab_composicion_cli.py` (**nuevo**) | El comando con el experimento inyectado (dobles): corre todas las tareas de la fixture en los dos modos, `--tasks` limita y valida, `--repeats` repite, `--report-dir` decide dónde se escribe, los dos modos usan workspaces distintos, el cableado real construye `LlmAgentRunner` y `ShellCriterionVerifier` con el modelo de la configuración (solo tipos, sin ejecutar) y el motor por defecto es SQLite en memoria | R1, R2, R3, R4, R5, R6, R19, R20, R28 |
| `tests/scripts/test_ab_composicion_scope.py` (**nuevo**) | El alcance del experimento: reutiliza las piezas del producto (`compose_team`, `CreateContract`, `LaunchExecution`, `RunExecution`, `GetExecution`, `budget_exhausted`, `next_level`) y no reimplementa afinidad (sin `ARCHETYPE_RELATIONS` ni `AFFINITY_WEIGHTS` ni `ARCHETYPE_PAIRS` en `scripts/`); no llama al clasificador ni importa `presentation/`; los tests del experimento no importan `httpx`, ni `subprocess`, ni los adaptadores de red/procesos | R21, R37, R38, R39 |
| `tests/layout/test_http_contract.py`, `tests/layout/test_openapi.py`, `tests/layout/test_layer_dependencies.py` (**sin cambios**) | El contrato HTTP existente sigue congelado y `openapi.yaml` sigue coincidiendo con el esquema de la app: el experimento no toca el producto | R37 |

Ningún test del experimento sale a la red ni lanza procesos: los dos puertos que sí lo hacen
(`AgentRunner`, `CriterionVerifier`) se doblan en todos los tests, y la persistencia es SQLite en
memoria.

## 16. Trazabilidad con los criterios de aceptación de `feature_list.json`

| Criterio de aceptación | Requirements |
|---|---|
| Un comando que ejecuta la misma tarea en los dos modos y deja los resultados medidos | R1–R28 |
| Las métricas son el número de intentos por unidad, los tokens y el tiempo | R22, R23, R24, R26 |
| El informe compara los dos modos y dice si el equipo gana, empata o pierde | R29–R34 |
| El experimento es reproducible con el mismo modelo y el mismo contrato | R13, R14, R20, R28, R35, R36 |
| El informe queda en `progress/` y no se inventan conclusiones: si no hay diferencia, se dice | R1, R4, R29–R34 |

## 17. Riesgos y notas para el `implementer`

1. **El modo (a) no reintenta cuando la llamada al agente falla** (R12): es la política del producto
   (`RunExecution` devuelve `UnitOutcome.failed` sin reintentar). No lo «arregles» con un reintento de
   más: le darías a (a) una ventaja que (b) no tiene.
2. **El modo (a) para donde el producto cambiaría de agente** (R10), y el motivo es
   `NO_SECOND_AGENT_REASON`. Si te tienta dejarle seguir con el mismo agente hasta agotar el
   presupuesto, estás midiendo otro producto.
3. **El modo (b) se para si un nivel declarado no está cubierto** (R16) con
   `MissingLevelError(task_id, level)`. Es un fallo de las fixtures, no del producto: si salta, ajusta
   el perfil requerido de esa tarea o el catálogo, y deja el test de coherencia en verde.
4. **No toques `src/coetus/`.** Ni siquiera para «exponer» algo: todo lo que el experimento necesita
   ya está expuesto (adaptadores, casos de uso, puertos, servicios puros). Si crees que falta una
   costura, para y avisa: es una decisión de diseño, no de implementación.
5. **Los criterios se ejecutan con el `cwd` del workspace** y el verificador resuelve el workspace
   contra **su** `workspace_root`: el runner y el verificador tienen que compartir el mismo
   `workspaces_dir`, o los ficheros se escribirán en un sitio y los criterios se ejecutarán en otro.
6. **El workspace es relativo** (`WorkspacePath` rechaza rutas absolutas y `..`): usa
   `<tarea>/<modo>/r<n>` y deja que el runner y el verificador lo resuelvan.
7. **`main.py` no se toca** y `openapi.yaml` no se regenera: si `git diff openapi.yaml` no está vacío
   al terminar, es que has tocado un endpoint.
8. **`alembic check` = 0** y `git status --short alembic/versions/` vacío: el esquema del experimento
   es SQLite en memoria con `Base.metadata.create_all`, no una migración.
9. **No commitees los workspaces**: por defecto van a un directorio temporal y se borran. Si usas
   `--workspaces-dir`, apúntalo fuera del repositorio.
10. **El informe se escribe con `verdict()`**, no a mano. Si el resultado es un empate, el informe dice
    «empatan» y muestra los números; añadir una frase de consuelo («el equipo gasta más pero…») es
    justo lo que el criterio de aceptación prohíbe.
