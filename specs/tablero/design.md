# Design — Feature #16 `tablero`

> Módulo `execution/` (**ya existe** desde las features #4–#11: contrato, artefactos, propiedad,
> unidades, interfaces, ejecución, criterio, reparación, escalada, borrador asistido y presupuesto) y
> `src/coetus/main.py`. **No se toca ningún otro módulo** ni ninguna dependencia.
>
> Esta feature **no añade capacidades de negocio**: añade **una ventana**. Hasta hoy el único modo de
> mirar una ejecución es pegar su `uuid` en un cliente HTTP (`GET /api/v1/executions/{id}`); no hay
> forma de ver **el conjunto** ni de seguirlo mientras corre. El tablero es la pantalla 2 del diseño
> (`docs/proyecto-coetus.md` §4.1) y se sirve desde la propia API: **una página HTML**, sin frontend
> aparte, sin build y sin dependencias nuevas.
>
> **El tablero lee, no muta** (§2.2). **El contrato HTTP existente no cambia en absoluto**: las rutas
> del tablero viven fuera de `/api/v1` y fuera del esquema OpenAPI, así que `openapi.yaml` queda byte a
> byte igual y `tests/layout/test_openapi.py` sigue verde **sin tocarlo** (§9).

## 1. Lo que ya estaba decidido (y este spec respeta)

| Decisión (documento) | Consecuencia en el código |
|---|---|
| «El tablero de equipos es **la pantalla 2**» (`docs/proyecto-coetus.md` §4.1) | El tablero es **presentación**: una página que se sirve, no una capacidad de negocio nueva |
| «**HTML servido por FastAPI**» (descripción de la feature #16) | Router FastAPI que devuelve `HTMLResponse`; nada de SPA, nada de `node` |
| «El sistema deduce, el usuario no declara nada» (§3.2) | No hay formularios ni botones: la página solo **muestra**; si quieres lanzar una ejecución, sigue siendo `POST /api/v1/executions` |
| «El modelo decide **el qué**; el software decide **el cómo**» (§3.3) | El texto de la página es una **plantilla de código**, sin ninguna llamada a modelo (R8) |
| «El tablero muestra … sus estados, sus intentos y **el gasto**» (descripción de la #16) | Los tokens y el coste estimado de la **#10** se pintan en la ejecución y en cada unidad |
| «El dominio no sabe que existe FastAPI, SQLAlchemy ni `structlog`» (`docs/architecture.md`, principio 1) | La presentación (HTML incluido) vive en `infrastructure/presentation/`; el dominio y la aplicación no se enteran de esta feature |
| «**No** poner lógica de negocio en los routers» (`docs/architecture.md`, «Qué NO hacer») | El router no calcula nada: pide los DTOs a los casos de uso (las ejecuciones y los títulos) y los pinta con funciones puras |
| «La presentación puede importar `application/` y `infrastructure/` **solo para wiring en `deps.py`**» | El router depende del caso de uso por `Depends()`; el repositorio solo se nombra en `deps.py` (R38) |
| «Los `GET` siguen abiertos» (#12) y «un solo escritor: el orquestador» (#4) | El tablero es **solo lectura**: dos rutas `GET`, ningún comando, ninguna escritura (R35, R36) |
| Catálogo de eventos de `execution`: lista **cerrada** (`ArtifactReserved`, `UnitDelivered`, `CriterionFailed`, `UnitRepaired`, `UnitEscalated`, `ExecutionFinished`) | Esta feature **no añade eventos**: no muta nada, no publica nada |
| `tests/layout/test_http_contract.py` congela los pares `/api/v1/*` y `tests/layout/test_openapi.py` congela `openapi.yaml` | Ninguno de los dos se toca; el tablero se registra **fuera** de esas rutas y del esquema (§9) |
| «Sin build ni dependencias de frontend» (R7) | CSS y JavaScript **inline**; `requirements.txt` no gana ni una línea |
| «Los títulos de las unidades entran en el alcance» (**aprobación del humano**) | El tablero hace una segunda lectura —una sola para todos los contratos de la página— además de la de las ejecuciones (R40–R43, §2.15). Es el único punto del spec que cambió tras la lectura humana |

## 2. Decisiones derivadas (no inventadas) que conviene fijar

Son los puntos donde el encargo fija **qué** debe quedar verdadero pero no **cómo**. El humano puede
corregir cualquiera antes de aprobar.

1. **La ruta vive en `execution/infrastructure/presentation/`, en la raíz y fuera del esquema
   OpenAPI.** `GET /tablero` y `GET /tablero/parcial` se registran con `include_in_schema=False` en un
   router propio, sin prefijo. Consecuencia buscada: `app.openapi()` no las ve, así que `openapi.yaml`
   —que documenta la **API JSON**— queda **igual** y la promesa «el contrato HTTP existente no cambia»
   deja de ser una interpretación: es un fichero que no se mueve (§9).
2. **El tablero es presentación de `execution`, no un módulo nuevo.** `docs/architecture.md` define
   los módulos como **bounded contexts** (`agents`, `tasks`, `teams`, `execution`). Un módulo
   `tablero/` sería un contexto falso: no tiene dominio, ni casos de uso propios, ni estado. Lo que
   pinta son ejecuciones, y su DTO ya existe (`ExecutionDTO`, #10).
3. **El listado de ejecuciones no existe hoy y es lo único que hay que construir de verdad.** No hay
   `GET /api/v1/executions` (el router de la #5 solo declara `POST ""` y `GET /{execution_id}`) y el
   puerto `ExecutionRepository` no tiene ningún método de listado: solo `find_by_id`. La página
   necesita **todas** las ejecuciones recientes, así que esta feature añade un método de lectura
   (`find_recent`) y una query (`ListExecutions`). Nada más del modelo cambia (§4, §10).
4. **El tablero pinta el plan completo, no solo los resultados que ya existen.** Una ejecución
   `en_curso` solo tiene fila de resultado para las unidades **ya terminadas** (el runner registra un
   `UnitOutcome` por unidad y hace `commit` después de cada una). Si la página pintase solo
   `outcomes`, una ejecución en curso parecería tener menos unidades de las que tiene. Por eso la
   vista recorre `ExecutionDTO.unit_ids` (**el plan, en orden de dependencias**, como lo generó
   `LaunchExecution`) y busca el resultado de cada unidad; la unidad sin resultado se pinta
   `pendiente`, que es además la palabra que el contrato usa para su propio estado de unidad
   (`PENDING_UNIT_STATUS`) y la que ya usa `ArtifactStatus` para `libre` (R15, R16).
5. **El estado que se pinta es el del resultado (`OutcomeStatus`: `entregada` / `fallida` /
   `escalada`), no el del contrato.** `UnitStatus` (`pendiente`/`entregada`) y `ArtifactStatus`
   (`libre`/`reservado`/`entregado`) son datos del **contrato**, no de la ejecución: pintarlos
   exigiría leer el contrato entero por cada ejecución listada (~`2 + U` `SELECT` de más por fila, §12.9)
   y no lo pide la aceptación. Queda **fuera de alcance** y documentado aquí para que no se descubra a
   mitad de la implementación. El **título** sí entra desde la aprobación, pero por otra puerta: una
   sola lectura para todos los contratos de la página (§2.15).
6. **Los estados no se traducen ni se reformatean.** El valor que se enseña es el mismo string que
   devuelve la API (`en_curso`, `entregada`, …): si el tablero inventara etiquetas propias, la página
   y el JSON dejarían de contar lo mismo (R17).
7. **El texto se escapa siempre.** El motivo y el log del criterio llevan dentro la salida de un
   comando y lo que dijo un modelo (`TOKEN_BUDGET_EXHAUSTED_REASON`, `criterion_log`): son texto **no
   confiable**. Todo valor dinámico se escribe con `html.escape(..., quote=True)` (R29).
8. **El auto-refresco es un sondeo de un fragmento, con respaldo sin JavaScript.** La página se
   renderiza **entera en el servidor** (un snapshot completo que funciona sin JavaScript, y que es lo
   que se testea), y encima un `setInterval` de un par de líneas pide `GET /tablero/parcial` y
   reemplaza `#tablero`. El fragmento es **el mismo render** que el cuerpo de la página, así que no
   hay dos plantillas que se puedan desincronizar (R30, R32). En `noscript` va un `meta` de refresco
   para el caso sin JavaScript (R31). La alternativa de recargar la página entera se descarta porque
   pierde el scroll y el `<details>` del log que el humano esté leyendo (§12.5).
9. **Nada se cachea.** El tablero enseña estado que cambia: las dos respuestas llevan
   `Cache-Control: no-store` (R33). Es la diferencia entre «se refresca» y «enseña la primera foto».
10. **El `limit` de la URL es el único mando.** Por defecto 20 ejecuciones, tope 100, y un valor no
    numérico cae al defecto sin error (R10–R12): la página nunca devuelve un `422` JSON por una
    errata en la barra de direcciones. El parseo del texto es de la **presentación** (`parse_limit`),
    el acotado es de la **aplicación** (`ListExecutions.execute`): son dos responsabilidades
    distintas y se prueban por separado.
11. **No hay ajustes nuevos de entorno y no se toca `.env.example`.** El intervalo de refresco y el
    tope del listado son constantes del módulo (`REFRESH_SECONDS`, `MAX_LIMIT`), no variables de
    configuración: son detalles de una página, no del comportamiento del orquestador. Si el humano
    los quiere configurables, son una línea en `config/settings.py` y otra en el wiring.
12. **No hay migración Alembic.** La feature **no añade ninguna columna**: lee `executions.created_at`
    y `execution_outcomes`, que existen desde la #5. Tampoco se añade índice: con el tope de 100
    filas y el tamaño de un MVP local, un `ORDER BY created_at DESC LIMIT n` no necesita DDL nuevo.
13. **Los datos de la ejecución se leen tal cual están: no se inventa ningún campo suyo.** Los tokens y
    el coste ya están en `ExecutionDTO` y en `UnitOutcomeDTO` (los añadió la #10 justo para esto), el
    motivo, los intentos y el log ya están en `UnitOutcomeDTO`/`UnitAttemptDTO` (§10). Lo único que se
    pide a otro agregado es el **título** de la unidad, y no se mete dentro del DTO de la ejecución: se
    lee aparte, con su propio DTO (§2.15).
14. **No se toca `docs/`.** La tabla de presentación de `docs/conventions.md` («cuatro archivos por
    módulo») describe los módulos con **API JSON** (`routes.py`, `schemas.py`, `deps.py`,
    `exception_handlers.py`). El tablero no es un módulo JSON y sus dos ficheros (`routes_tablero.py`
    y `tablero_view.py`) se justifican aquí; añadir una excepción al documento de convenciones por una
    feature que no cambia ninguna convención de código (mismo estilo, mismos nombres, mismas capas)
    sería ruido.
15. **Los títulos se leen aparte, en una sola consulta y a través de un caso de uso de contratos.**
    Primero lo que **no** se hace, porque el encargo lo pedía explícito: la query de ejecuciones **no**
    importa el repositorio de contratos. `docs/architecture.md` prohíbe importar el `application/` o el
    `infrastructure/` de **otro módulo**, pero el contrato y la ejecución viven en el **mismo** módulo
    (`src/coetus/execution/`), así que aquí no habría una violación de capas que impida hacerlo; el
    motivo de separarlo es otro y es real: cada query se queda con **una** dependencia y con **un**
    fake en sus tests (`ListExecutions` no tiene por qué saber que existe un contrato), y la
    presentación compone las dos lecturas —que es exactamente lo que pedía la aprobación—. Con esto, la
    página hace **una** lectura de títulos para todos los contratos que enseña (`WHERE contract_id IN
    (…)`), nunca una por fila, y el `SELECT` extra es **uno**, no `N` (§5.2, §10). El caso de uso
    devuelve `UnitTitleDTO`s y la vista los indexa con una función pura (`index_titles`). Cuando un
    título no llegue —contrato inexistente o unidad no declarada— se enseña el **identificador** de la
    unidad (R41): no se inventa un texto de relleno del tipo «(sin título)», porque el `unit_id` es un
    dato real —el mismo que usa toda la API— y un relleno sería un valor que el contrato no ha dicho.

## 3. Alcance — ficheros

| Fichero | Acción |
|---|---|
| `src/coetus/execution/application/interfaces/execution_repository.py` | **modificar** — método `find_recent` |
| `src/coetus/execution/infrastructure/repositories/execution_repository.py` | **modificar** — implementar `find_recent` |
| `src/coetus/execution/application/queries/list_executions.py` | **crear** — la query y los topes del listado |
| `src/coetus/execution/application/interfaces/contract_repository.py` | **modificar** — método `list_unit_titles` |
| `src/coetus/execution/infrastructure/repositories/contract_repository.py` | **modificar** — implementar `list_unit_titles` (una sola consulta) |
| `src/coetus/execution/application/dtos/unit_title_dto.py` | **crear** — `UnitTitleDTO` (`contract_id`, `unit_id`, `title`) |
| `src/coetus/execution/application/queries/list_unit_titles.py` | **crear** — la query de los títulos |
| `src/coetus/execution/infrastructure/presentation/tablero_view.py` | **crear** — render puro (HTML), `parse_limit` e `index_titles` |
| `src/coetus/execution/infrastructure/presentation/routes_tablero.py` | **crear** — `GET /tablero` y `GET /tablero/parcial` |
| `src/coetus/execution/infrastructure/presentation/deps.py` | **modificar** — factories `get_list_executions` y `get_list_unit_titles` |
| `src/coetus/main.py` | **modificar** — incluir el router del tablero |
| `tests/execution/test_use_cases/test_list_executions.py` | **crear** — la query con un fake |
| `tests/execution/test_use_cases/test_list_unit_titles.py` | **crear** — la query de títulos con un fake |
| `tests/execution/test_presentation/test_tablero_view.py` | **crear** — el render, puro, sin HTTP |
| `tests/execution/test_presentation/test_tablero_routes.py` | **crear** — las dos rutas con fakes |
| `tests/layout/test_tablero_scope.py` | **crear** — fuera de la API, `GET` solo, sin infraestructura, sin red |
| `tests/execution/test_infrastructure/test_execution_repository.py` | **modificar** — `find_recent` en SQLite |
| `tests/execution/test_infrastructure/test_contract_repository.py` | **modificar** — `list_unit_titles` en SQLite |
| `tests/execution/test_use_cases/test_run_execution.py` | **modificar** — `find_recent` y `list_unit_titles` en los repositorios en memoria (dos obligaciones de sus puertos, sin aserciones nuevas) |

**No se toca** `src/coetus/agents/`, `src/coetus/tasks/`, `src/coetus/teams/`,
`src/coetus/execution/domain/**` (esta feature no tiene una sola línea de dominio: no hay regla de
negocio nueva), `src/coetus/execution/application/commands/**`,
`src/coetus/execution/infrastructure/presentation/{routes.py,routes_executions.py,schemas.py}`,
`src/coetus/execution/infrastructure/persistence/models.py`, `alembic/`, `requirements.txt`,
`.env.example`, `docs/`, `openapi.yaml`, `tests/layout/test_http_contract.py` y
`tests/layout/test_openapi.py`.

## 4. Aplicación

### 4.1 El puerto: leer las recientes

```python
# application/interfaces/execution_repository.py — método NUEVO
class ExecutionRepository(ABC):
    ...
    @abstractmethod
    async def find_recent(self, limit: int) -> list[Execution]: ...
```

Un método **nuevo** y **de solo lectura** (R39): no cambia ninguna firma existente (`save`,
`find_by_id`, `mark_running`, `record_outcome`, `record_usage`, `finish`) y no añade ninguna forma de
escribir. Que sea el repositorio de la ejecución el que lista ejecuciones es lo esperable —es su
agregado y su tabla—; el precio es tener que implementarlo en el único fake que hereda el puerto
(§13.1).

### 4.2 La query

```python
# application/queries/list_executions.py
DEFAULT_LIMIT = 20
MIN_LIMIT = 1
MAX_LIMIT = 100


class ListExecutions:
    """Lee las ejecuciones más recientes con el resultado de cada una de sus unidades."""

    def __init__(
        self,
        execution_repository: ExecutionRepository | None = None,
        price_per_million_tokens: float = 0.0,
    ) -> None:
        self._execution_repo = execution_repository
        self._price_per_million_tokens = price_per_million_tokens

    async def execute(self, limit: int | None = None) -> list[ExecutionDTO]:
        """Devuelve las recientes (la más nueva primero), acotadas al rango del listado."""
        bounded = _bounded_limit(limit)
        executions = await self._execution_repo.find_recent(bounded)
        return [
            ExecutionDTO.from_entity(execution, self._price_per_million_tokens)
            for execution in executions
        ]


def _bounded_limit(limit: int | None) -> int:
    """Acota el límite al rango [MIN_LIMIT, MAX_LIMIT]; sin valor, el de por defecto."""
    if limit is None:
        return DEFAULT_LIMIT
    return max(MIN_LIMIT, min(limit, MAX_LIMIT))
```

- Es una **query** (`docs/architecture.md`, CQRS): solo lee, no publica eventos, no muta (R36).
- Devuelve **DTOs** ya montados (`ExecutionDTO`, con `outcomes`, `tokens` y `estimated_cost`): la
  presentación no traduce entidades, pinta DTOs (lo mismo que hace `GetExecution`).
- El precio entra por constructor, como en `GetExecution` (wiring en `deps.py`, nunca leído del
  entorno por la capa de aplicación).
- El resultado es `list[ExecutionDTO]`, **no** un `…ListResult` paginado: el tablero no pagina, pinta
  las N más recientes, y decir `total` aquí sería mentira (no se ha contado el universo de
  ejecuciones). La convención de `items/total/page/per_page` es para las respuestas HTTP de lista, y
  esta query no tiene respuesta HTTP JSON.

### 4.3 La query de títulos

```python
# application/dtos/unit_title_dto.py
@dataclass(frozen=True)
class UnitTitleDTO:
    """Título de una unidad de un contrato: lo justo para pintarla."""

    contract_id: str
    unit_id: str
    title: str
```

```python
# application/queries/list_unit_titles.py
class ListUnitTitles:
    """Lee los títulos de las unidades de varios contratos de una sola vez."""

    def __init__(self, contract_repository: ContractRepository | None = None) -> None:
        self._contract_repo = contract_repository

    async def execute(self, contract_ids: Sequence[str]) -> list[UnitTitleDTO]:
        """Devuelve el título de cada unidad de esos contratos; sin contratos, nada."""
        ids = sorted(set(contract_ids))
        if not ids:
            return []
        return await self._contract_repo.list_unit_titles(ids)
```

- **Una sola llamada al repositorio para todos los contratos** (R43): recibe una colección, no un id. Con
  esa firma, un `N+1` no se puede ni escribir, y `sorted(set(…))` hace que dos ejecuciones del **mismo**
  contrato viajen una sola vez.
- Sin contratos (tablero vacío) **no se llama al repositorio**: no hay `SELECT … IN ()` que valga.
- Es la segunda query de la feature y también es de **solo lectura**, como `ListExecutions`: el tablero
  son dos lecturas y ninguna escritura (§7).
- El caso de uso no conoce al tablero: devuelve títulos de unidades de los contratos que le pidan. El
  que los quiere en forma de índice es la vista (`index_titles`, §6).

## 5. Infraestructura

### 5.1 El listado de ejecuciones

```python
# infrastructure/repositories/execution_repository.py — método NUEVO
async def find_recent(self, limit: int) -> list[Execution]:
    """Devuelve las ejecuciones más recientes, con su plan y sus resultados."""
    stmt = (
        select(ExecutionModel)
        .order_by(ExecutionModel.created_at.desc(), ExecutionModel.id.desc())
        .limit(limit)
    )
    result = await self._session.execute(stmt)
    executions = []
    for model in result.scalars().all():
        outcomes = await self._load_outcomes(model.id)
        executions.append(self._model_to_entity(model, outcomes))
    return executions
```

- Reutiliza los dos ayudantes que ya existen (`_load_outcomes` y `_model_to_entity`): no hay mapeo
  nuevo, y el orden y la forma de las unidades son **los mismos** que en `GET /api/v1/executions/{id}`.
- Desempate por `id` para que el orden sea **determinista** cuando dos ejecuciones comparten
  `created_at` (en los tests pasan segundos entre una y otra, pero el orden no puede depender de eso).
- Coste: `1 + N` `SELECT` para `N` ejecuciones (una por ejecución para sus resultados), con
  `N ≤ limit ≤ MAX_LIMIT`. Es el precio de leer agregados completos y es aceptable en un tablero
  local; si algún día molesta, se resuelve con un `JOIN` y un único mapeo (nota §13.8).
- **Sin cambios** en `save`, `mark_running`, `record_outcome`, `record_usage`, `finish`, ni en los
  modelos (§3: ninguna migración). El coste total del tablero, sumando los títulos, está en §10.

### 5.2 Los títulos, en una sola consulta

```python
# application/interfaces/contract_repository.py — método NUEVO
class ContractRepository(ABC):
    ...
    @abstractmethod
    async def list_unit_titles(
        self,
        contract_ids: Sequence[str],
    ) -> list[UnitTitleDTO]: ...
```

```python
# infrastructure/repositories/contract_repository.py — método NUEVO
async def list_unit_titles(self, contract_ids: Sequence[str]) -> list[UnitTitleDTO]:
    """Títulos de las unidades de esos contratos, en UNA consulta."""
    stmt = (
        select(
            ContractUnitModel.contract_id,
            ContractUnitModel.unit_id,
            ContractUnitModel.title,
        )
        .where(ContractUnitModel.contract_id.in_(list(contract_ids)))
        .order_by(ContractUnitModel.contract_id, ContractUnitModel.position)
    )
    result = await self._session.execute(stmt)
    return [
        UnitTitleDTO(contract_id=row.contract_id, unit_id=row.unit_id, title=row.title)
        for row in result
    ]
```

- **Un solo `SELECT`** sobre `contract_units` (la columna `title` existe y la escribe `save` desde la
  #4): la consulta lee tres columnas de la tabla de unidades, no el agregado del contrato. Da igual que
  el tablero enseñe 1 contrato o 100: **una** consulta (R40, R43).
- Precedente de «método de repositorio que devuelve una proyección barata y no una entidad»:
  `count_units` de este mismo puerto devuelve un `int`.
- **Sin cambios** en el resto del puerto ni en `SQLAlchemyContractRepository`: `save`, `find_by_id`,
  `find_unit`, `reserve_artifact`, `deliver_unit`, `release_reserved_artifacts`, `list_units` y
  `count_units` se quedan como están.

## 6. Presentación — el render (puro)

El render vive aparte del router y es **puro** (`list[ExecutionDTO]` + los títulos → `str`), sin
`Request`, sin sesión y sin IO. Eso lo hace testeable sin levantar HTTP y sin base de datos, igual que
las funciones puras de `domain/services/` — pero en la capa de presentación, que es donde vive el HTML.

```python
# infrastructure/presentation/tablero_view.py
REFRESH_SECONDS = 3
DAYS = "%Y-%m-%d %H:%M:%S"
PENDING_LABEL = "pendiente"


def parse_limit(raw: str | None) -> int | None:
    """Convierte el parámetro `limit` de la URL en un entero; sin número válido, None."""


def index_titles(unit_titles: Sequence[UnitTitleDTO]) -> dict[str, dict[str, str]]:
    """Agrupa los títulos por contrato y unidad: {contract_id: {unit_id: title}}."""


def render_board(
    executions: list[ExecutionDTO],
    titles: Mapping[str, Mapping[str, str]],
) -> str:
    """Devuelve el fragmento HTML del tablero: las ejecuciones y todas sus unidades."""


def render_page(
    executions: list[ExecutionDTO],
    titles: Mapping[str, Mapping[str, str]],
) -> str:
    """Devuelve la página completa: el tablero, su CSS, su JS y el respaldo sin JavaScript."""
```

`render_page` **contiene literalmente** la salida de `render_board(executions, titles)`: es lo que hace
que la página y el fragmento no puedan divergir (R32).

`index_titles` es la única «unión» entre las dos lecturas y vive en la vista, que es quien necesita esa
forma: las ejecuciones dicen **qué** contrato tienen y los títulos dicen **cómo se llama** cada unidad
de ese contrato (`titles.get(contract_id, {}).get(unit_id)`).

`parse_limit` acota el **parseo** (no el rango): `"7"` → `7`, `"0"`/`"-3"` → el entero (el acotado es
de la query, §4.2), `"abc"`/`""`/`None`/`"1.5"` → `None` (R12).

### 6.1 El contrato del HTML

Los `data-*` **no son decoración**: son lo que hace que cada requirement del §2 de `requirements.md`
sea verificable por un test sin depender del diseño visual. El render produce exactamente esta forma:

```html
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Tablero — coetus</title>
  <style>…CSS propio, inline…</style>
</head>
<body>
  <h1>Tablero</h1>
  <div id="tablero">
    <section class="ejecuciones">
      <article class="ejecucion" data-execution-id="e1" data-execution-status="en_curso"
               data-execution-tokens="1500" data-execution-cost="0.000450">
        <h2>e1 <small>en_curso</small></h2>
        <p class="meta">contrato c1 · workspace demo-calculadora · creada 2026-01-01 10:00:00 · fin —</p>
        <p class="gasto">1500 tokens · 0.000450 $</p>
        <ol class="unidades">
          <li class="unidad" data-unit-id="u1" data-unit-title="Sumar y restar"
              data-unit-status="entregada" data-unit-attempts="1"
              data-unit-tokens="1500" data-unit-cost="0.000450">
            <span class="titulo">Sumar y restar</span>
            <span class="estado">entregada</span>
            <span class="intentos">1 intento</span>
            <span class="gasto-unidad">1500 tokens · 0.000450 $</span>
            <ul class="intentos">
              <li class="intento" data-level="original" data-passed="true">
                original · agente a1 · pasa
                <pre class="log-criterio">todo verde</pre>
              </li>
            </ul>
            <pre class="log-criterio">todo verde</pre>
          </li>
          <li class="unidad" data-unit-id="u2" data-unit-title="Dividir con resto"
              data-unit-status="pendiente" data-unit-attempts="0"
              data-unit-tokens="0">
            <span class="titulo">Dividir con resto</span>
            <span class="estado">pendiente</span>
          </li>
          <li class="unidad" data-unit-id="u3" data-unit-title="Validar la entrada"
              data-unit-status="escalada" data-unit-attempts="2"
              data-unit-tokens="900" data-unit-cost="0.000270">
            <span class="titulo">Validar la entrada</span>
            <span class="estado">escalada</span>
            <span class="motivo">la unidad agotó sus reintentos</span>
            …
          </li>
        </ol>
      </article>
    </section>
  </div>
  <noscript><meta http-equiv="refresh" content="3"></noscript>
  <script>
    const REFRESCO_MS = 3000;
    async function refrescar() {
      const respuesta = await fetch("/tablero/parcial", { cache: "no-store" });
      document.getElementById("tablero").innerHTML = await respuesta.text();
    }
    setInterval(refrescar, REFRESCO_MS);
  </script>
</body>
</html>
```

Reglas del render (cada una corresponde a un `R<n>`):

| Regla | Detalle | R |
|---|---|---|
| Cabecera de cada ejecución | `data-execution-id`, `data-execution-status`, `data-execution-tokens`; `data-execution-cost` **solo** si `estimated_cost is not None` | R14, R23, R26 |
| Título de la unidad | `<span class="titulo">` con el título que el contrato declara **y** el mismo valor en `data-unit-title`; si el título no llega (contrato o unidad ausentes), el `unit_id` en los dos sitios | R40, R41, R42 |
| Unidades | Una por cada `unit_id` del plan, **en el orden del plan**; no solo las que tienen resultado | R15 |
| Unidad sin resultado | `data-unit-status="pendiente"`, `data-unit-attempts="0"`, `data-unit-tokens="0"`, sin motivo, sin intentos y sin `<pre>` de log | R16, R27 |
| Unidad con resultado | `data-unit-status` = `outcome.status` tal cual; `data-unit-attempts` = `len(attempts)` | R17, R20, R27 |
| Motivo | `<span class="motivo">` **solo** cuando `reason` no es `None` | R18 |
| Intentos | Un `<li class="intento" data-level="…" data-passed="…">` por intento, con su nivel, su agente y `pasa`/`falla` | R21, R28 |
| Logs | `<pre class="log-criterio">` con el log de la unidad (si tiene resultado) y el de **cada** intento | R22 |
| Gasto | `data-unit-tokens`/`data-unit-cost` y `data-execution-tokens`/`data-execution-cost`; el coste con `data-*-cost` **solo** si no es `None` | R23, R24, R25 |
| Sin `None` | Ningún valor ausente se escribe como `None`: se omite el elemento o se pinta `—` | R19 |
| Escapado | Todo valor dinámico pasa por `html.escape(valor, quote=True)`, el título incluido (viene del contrato, que lo declaró un modelo o un humano) | R29 |
| Sin recursos | Ni `<link>` a un CDN, ni `src=` externo, ni fichero suelto: `<style>` y `<script>` propios | R6 |

## 7. Presentación — las rutas

```python
# infrastructure/presentation/routes_tablero.py
router = APIRouter(tags=["tablero"])

CACHE = {"Cache-Control": "no-store"}


async def _load_board(
    list_executions: ListExecutions,
    list_unit_titles: ListUnitTitles,
    limit: str | None,
) -> tuple[list[ExecutionDTO], dict[str, dict[str, str]]]:
    """Lee las ejecuciones y, con ellas, los títulos de sus unidades: DOS lecturas, una por consulta."""
    executions = await list_executions.execute(parse_limit(limit))
    unit_titles = await list_unit_titles.execute([item.contract_id for item in executions])
    return executions, index_titles(unit_titles)


@router.get("/tablero", include_in_schema=False)
async def tablero(
    executions_use_case: Annotated[ListExecutions, Depends(get_list_executions)],
    titles_use_case: Annotated[ListUnitTitles, Depends(get_list_unit_titles)],
    limit: str | None = None,
) -> HTMLResponse:
    """Sirve la página del tablero con las ejecuciones recientes y sus unidades."""
    executions, titles = await _load_board(executions_use_case, titles_use_case, limit)
    return HTMLResponse(render_page(executions, titles), headers=CACHE)


@router.get("/tablero/parcial", include_in_schema=False)
async def tablero_parcial(
    executions_use_case: Annotated[ListExecutions, Depends(get_list_executions)],
    titles_use_case: Annotated[ListUnitTitles, Depends(get_list_unit_titles)],
    limit: str | None = None,
) -> HTMLResponse:
    """Sirve solo el contenido del tablero, para el auto-refresco."""
    executions, titles = await _load_board(executions_use_case, titles_use_case, limit)
    return HTMLResponse(render_board(executions, titles), headers=CACHE)
```

- **La presentación compone las dos lecturas** (`_load_board`) y no hay una tercera pieza que las junte:
  ejecuciones → los contratos de esas ejecuciones → sus títulos. El orden importa: los contratos que se
  piden son **exactamente** los de las ejecuciones que se van a pintar, así que no se leen títulos que
  no se usen, y la petición de títulos es **una** por render (R43).
- **Un router sin prefijo**, con `APIRouter(tags=["tablero"])` y dos rutas absolutas: así queda claro
  en el código que estas rutas **no** pertenecen a `/api/v1` (R2).
- `include_in_schema=False` **en cada decorador**: es lo que deja `app.openapi()` intacto (R3, §9).
- `limit: str | None = None` (texto, no `int`): un `limit=abc` no puede acabar en el `422` JSON de la
  validación de FastAPI. El parseo es `parse_limit` y el defecto lo pone la query (R12).
- `Cache-Control: no-store` en **las dos** respuestas (R33).
- El router no importa nada de `infrastructure/repositories` ni de `application/commands`: solo los dos
  casos de uso, las factories de dependencias y el render (R38). El repositorio de contratos se nombra
  en `deps.py`, no aquí.
- **Sin manejo de errores propio y sin excepciones nuevas**: no hay caso «no encontrado» (una lista
  vacía es una respuesta válida, R13; y sin contratos, la query de títulos no consulta nada) y un fallo
  de la base de datos sigue subiendo como `SQLAlchemyError` hasta el `500` de FastAPI, como en el resto
  de la API (`docs/conventions.md`, «Manejo de errores»). No se añade ninguna excepción de dominio ni de
  aplicación.

## 8. Wiring

```python
# infrastructure/presentation/deps.py — las DOS factories nuevas
def get_list_executions(
    request: Request,
    repository: Annotated[SQLAlchemyExecutionRepository, Depends(get_execution_repository)],
) -> ListExecutions:
    """Construye la query que lee las ejecuciones recientes."""
    return ListExecutions(
        execution_repository=repository,
        price_per_million_tokens=request.app.state.price_per_million_tokens,
    )


def get_list_unit_titles(
    repository: Annotated[SQLAlchemyContractRepository, Depends(get_contract_repository)],
) -> ListUnitTitles:
    """Construye la query que lee los títulos de las unidades de varios contratos."""
    return ListUnitTitles(contract_repository=repository)
```

```python
# main.py
from coetus.execution.infrastructure.presentation.routes_tablero import (
    router as tablero_router,
)
...
app.include_router(tablero_router)   # junto a los demás include_router
```

`get_execution_repository` y `get_db_session` **ya existen**: no se duplican ni se cambian. El precio
llega por `app.state.price_per_million_tokens`, que la #10 ya deja en el composition root: el tablero
enseña el mismo coste que `GET /api/v1/executions/{id}`, ni uno distinto ni uno recalculado aparte.

## 9. El contrato HTTP (y por qué no cambia)

`openapi.yaml` documenta la **API JSON** y `tests/layout/test_openapi.py` exige que el fichero del
repositorio sea **exactamente** lo que genera `app.openapi()`. Las dos rutas del tablero se declaran
con `include_in_schema=False`, así que:

1. `app.openapi()["paths"]` **no contiene** `/tablero` ni `/tablero/parcial`;
2. `openapi.yaml` **no se regenera y no se modifica** (ni una línea);
3. `tests/layout/test_openapi.py` sigue verde **sin tocarlo** (R5);
4. `tests/layout/test_http_contract.py` sigue verde sin tocarlo: sus conjuntos filtran por los
   prefijos `/api/v1/agents`, `/api/v1/tasks`, `/api/v1/teams`, `/api/v1/contracts` y
   `/api/v1/executions`, y `/tablero` no cae en ninguno (R4).

Cómo se **comprueba** que no se rompe (queda en `tests/layout/test_tablero_scope.py`, §11):

```python
def test_the_tablero_routes_are_outside_the_api_prefix_and_the_openapi_schema() -> None:
    """El tablero no entra en la API versionada ni en el esquema OpenAPI."""
    pairs = _pairs()                                   # (método, ruta) de app.routes
    assert pairs == {("GET", "/tablero"), ("GET", "/tablero/parcial")}
    paths = app.openapi()["paths"]
    assert "/tablero" not in paths
    assert "/tablero/parcial" not in paths
```

La alternativa *documentar* `/tablero` en `openapi.yaml` (con `text/html`) es defendible —el módulo
`modo-global` (#13) **añade** `POST /api/v1/teams/assign` y regenera el fichero— pero aquí es peor: la
aceptación pide que el contrato **no cambie**, y un fichero que no se mueve es la única forma de que
eso se pueda afirmar sin interpretación (§12.1).

## 10. Qué datos pide la aceptación y cuáles existen hoy

Comprobado sobre el código real (no sobre lo que promete la documentación):

| Lo que hay que pintar | ¿Existe hoy? | De dónde sale | Coste de conseguirlo |
|---|---|---|---|
| **Las ejecuciones** (varias) | **No** | No existe `GET /api/v1/executions` (el router de la #5 declara solo `POST ""` y `GET /{execution_id}`) y `ExecutionRepository` no tiene ningún método de listado | **Nuevo**: `find_recent` + `ListExecutions` (§4, §5.1) |
| Las unidades de cada ejecución | **Sí** | `ExecutionDTO.unit_ids` (el plan completo, en orden de dependencias) | 0 |
| El resultado de cada unidad (solo las terminadas) | **Sí** | `ExecutionDTO.outcomes` (`UnitOutcomeDTO`) | 0 |
| Estado por unidad | **Sí** | `UnitOutcomeDTO.status` = `OutcomeStatus` → `entregada` / `fallida` / `escalada` | 0 |
| Motivo | **Sí** | `UnitOutcomeDTO.reason` (obligatorio si falla o escala, `None` si se entrega) | 0 |
| Intentos | **Sí** | `UnitOutcomeDTO.attempts` → `UnitAttemptDTO` (`level`, `agent_id`, `passed`, `reason`, `criterion_log`, `usage`) | 0 |
| Log del criterio | **Sí** | `UnitOutcomeDTO.criterion_log` y `UnitAttemptDTO.criterion_log` | 0 |
| Gasto | **Sí** (lo añadió la #10) | `ExecutionDTO.tokens`/`estimated_cost`, `UnitOutcomeDTO.tokens`/`estimated_cost`, `TokenUsageDTO.total` | 0 |
| **El título de cada unidad** | **Sí**, pero **fuera de la ejecución** | `UnitResult.title`, que sale de `contract_units.title` (columna que escribe `save` desde la #4). No está en `ExecutionDTO`: la ejecución guarda `unit_ids`, no los títulos | **Nuevo**, pero **una sola consulta para todo el tablero**: `list_unit_titles` + `ListUnitTitles` (§4.3, §5.2). `SELECT contract_id, unit_id, title FROM contract_units WHERE contract_id IN (…)` |
| Estado de las unidades **del contrato** (`pendiente`/`entregada`) y de los **artefactos** (`libre`/`reservado`/`entregado`) | Sí, pero **no se pinta** | `UnitStatus` y `ArtifactStatus` son datos del **contrato** (`UnitResult`/`ArtifactResult`) | **Fuera de alcance**: exigiría leer el contrato **entero** por cada fila (`2 + U` `SELECT` de más por ejecución: la fila, sus unidades y los artefactos de cada unidad) y la aceptación no lo pide |

**El coste del tablero, con números** (una ejecución con 3 unidades, tablero por defecto, `limit = 20`):

| Versión | Consultas por render | Detalle |
|---|---|---|
| Solo ejecuciones (spec original) | **1 + N = 21** | 1 para las 20 ejecuciones + 1 por ejecución para sus resultados |
| **Esta spec** (títulos en una sola consulta) | **2 + N = 22** | + **1** para los títulos de todos los contratos de la página |
| Alternativa descartada: leer cada contrato entero (§12.9) | **2 + N + (2 + U)·contratos ≈ 21 + 100 = 121** | `find_by_id` por contrato: 1 fila + 1 de unidades + 1 por unidad para sus artefactos (`_load_units` → `_load_artifacts`) |

Es decir: los títulos cuestan **una consulta constante**, no una por fila, y con un contrato repetido en
varias ejecuciones (lo normal cuando se relanza) se pide **una vez**: `ListUnitTitles` deduplica con
`sorted(set(...))` antes de tocar el repositorio.

Ninguna otra cosa falta: el tablero **no inventa** un solo campo. Lo que el modelo no tenía era «dame
las ejecuciones» y «dame los títulos de estos contratos», y son exactamente los dos métodos que añaden
§4.1 y §5.2.

## 11. Trazabilidad y tests

### Trazabilidad con los criterios de aceptación de `feature_list.json`

| Criterio de aceptación | Requirements |
|---|---|
| `GET /tablero` sirve una página HTML con las ejecuciones y sus unidades | R1, R2, R3, R9, R13, R14, R15, R26, R27, R37, R38, R39, R40, R41, R42, R43 |
| Muestra por unidad: estado, motivo, intentos y el log del criterio | R16, R17, R18, R20, R21, R22, R27, R28 |
| Se auto-refresca sin recargar a mano | R30, R31, R32, R33, R34 |
| No necesita build ni dependencias de frontend | R6, R7 |
| No cambia el contrato HTTP existente de la API | R3, R4, R5 |

Criterios derivados del encargo que van más allá de `feature_list.json` (y su cobertura): que la
página **lea y no mute** (R35, R36), que el texto se **escape** (R29) y que no haya ni modelo ni
procesos de por medio (R8), el `limit` (R10, R11, R12) y los **títulos** con su lectura única
(R40–R43, la ampliación aprobada).

### Tests (por fichero)

| Fichero | Qué fija | Requirements |
|---|---|---|
| `tests/execution/test_use_cases/test_list_executions.py` (**nuevo**) | Con un fake del puerto: devuelve una lista de `ExecutionDTO` (uno por ejecución, con su gasto y su coste cuando hay precio); sin `limit` pide 20; `0`, `-3` → 1; `250` → 100; `7` → 7; no llama a ningún método de escritura del repositorio | R9, R10, R11, R23, R24, R36 |
| `tests/execution/test_use_cases/test_list_unit_titles.py` (**nuevo**) | Con un fake del puerto: devuelve un `UnitTitleDTO` por unidad de los contratos pedidos; **una sola** llamada al repositorio con los ids **deduplicados** y ordenados (dos ejecuciones del mismo contrato → un id); sin contratos devuelve `[]` **sin llamar** al repositorio | R40, R43 |
| `tests/execution/test_infrastructure/test_execution_repository.py` (**ampliar**) | SQLite in-memory: `find_recent` devuelve la más nueva primero, respeta el límite y reconstruye los resultados de cada ejecución (estado, motivo, intentos y log) | R9, R15, R17, R18, R20, R21, R22, R39 |
| `tests/execution/test_infrastructure/test_contract_repository.py` (**ampliar**) | SQLite in-memory: `list_unit_titles` devuelve los títulos de las unidades de **varios** contratos en una sola llamada, en orden de contrato y de posición; sin unidades de un contrato, no las inventa | R40, R43 |
| `tests/execution/test_presentation/test_tablero_view.py` (**nuevo**, sin HTTP) | `parse_limit`: `"7"` → `7`, `"0"` → `0`, `"abc"`/`""`/`None` → `None`. `index_titles` agrupa por contrato y unidad. El render: una unidad por cada `unit_id` del plan; cada unidad con su **título** visible y en `data-unit-title`; sin título, el `unit_id` en los dos sitios; la unidad sin resultado sale `pendiente` con 0 intentos y sin motivo ni log; la unidad con resultado sale con su estado, su motivo, el número de intentos y el log; cada intento con su nivel, su agente y `pasa`/`falla`; los tokens y el coste con sus `data-*` y **sin** `data-*-cost` cuando el coste es `None`; el motivo, el log y el **título** con `<script>` salen escapados (`&lt;script&gt;` y ninguna etiqueta cruda); el literal `None` no aparece; `render_board(...)` es un fragmento de `render_page(...)` | R12, R14, R15, R16, R17, R18, R19, R20, R21, R22, R23, R24, R25, R26, R27, R28, R29, R32, R40, R41, R42 |
| `tests/execution/test_presentation/test_tablero_routes.py` (**nuevo**, con fakes) | `GET /tablero` → 200 `text/html` con las ejecuciones y sus unidades (títulos incluidos); sin ejecuciones → 200 con el aviso; la página trae el sondeo del fragmento y el respaldo `noscript`; `GET /tablero/parcial` → 200 con el mismo contenido y sin la página completa; las dos respuestas con `Cache-Control: no-store`; dos peticiones seguidas reflejan el estado nuevo de una ejecución que cambia; `?limit=` acotado y `?limit=abc` al defecto; el fake de títulos recibe **una sola** llamada con los contratos de todas las ejecuciones (una vez cada uno); `GET /tablero` no llama a ningún comando | R1, R11, R12, R13, R14, R26, R27, R30, R31, R32, R33, R34, R36, R40, R42, R43 |
| `tests/layout/test_tablero_scope.py` (**nuevo**) | Las rutas del tablero son exactamente `GET /tablero` y `GET /tablero/parcial`, fuera de `/api/v1` y fuera de `app.openapi()["paths"]`; `routes_tablero.py` no importa repositorios, adaptadores ni comandos; los dos ficheros nuevos no importan más terceros que `fastapi` (ni `jinja2`, ni `httpx`, ni `subprocess`); el HTML servido no referencia ningún recurso externo (`http://`, `https://`, `<link>` a un fichero) | R2, R3, R5, R6, R7, R8, R35, R38 |
| `tests/execution/test_use_cases/test_run_execution.py` (**ampliar**, obligaciones de los puertos) | `InMemoryExecutionRepository.find_recent` (devuelve su ejecución si el límite es ≥ 1) e `InMemoryContractRepository.list_unit_titles` (devuelve los títulos de sus unidades declaradas). Sin aserciones nuevas | R39, R40, R43 |
| `tests/layout/test_http_contract.py` y `tests/layout/test_openapi.py` (**sin cambios, deben seguir verdes**) | El contrato HTTP existente sigue congelado y `openapi.yaml` sigue siendo el que genera la app | R4, R5 |

## 12. Alternativas descartadas

1. **Documentar `/tablero` en `openapi.yaml`** (declarar la ruta sin `include_in_schema=False` y
   regenerar el fichero con una respuesta `text/html`). Descartada: la aceptación pide que el
   contrato **no cambie**, `openapi.yaml` documenta la API JSON —y una página HTML no es una operación
   de esa API— y con `include_in_schema=False` «no cambia» se convierte en un hecho comprobable (el
   fichero no aparece en el diff y `test_openapi.py` sigue verde sin tocarlo). Precedente en contra:
   la #13 sí regenera `openapi.yaml` porque **añade** una operación JSON de verdad; aquí no hay
   operación JSON que añadir.
2. **Un `GET /api/v1/executions` (listado JSON) y una página que lo consuma con `fetch`.** Descartada
   por tres motivos: añadiría una operación a la API que la aceptación no pide, obligaría a regenerar
   `openapi.yaml` y a duplicar la forma de la respuesta en el navegador (JavaScript formateando lo que
   el servidor puede formatear mejor), y dejaría la página **vacía** sin JavaScript.
3. **`include_in_schema=False` pero una ruta dentro de `/api/v1`** (`/api/v1/tablero`). Descartada: la
   aceptación dice `GET /tablero`; y una ruta fuera del prefijo versionado comunica en la propia URL
   que no es API.
4. **Plantillas con Jinja2 (`Jinja2Templates` de FastAPI).** Descartada: es una **dependencia nueva**
   (hoy `requirements.txt` no la tiene) para pintar dos listas anidadas con un `for` y un escape. El
   render con funciones puras + `html.escape` no añade una sola línea a `requirements.txt` (R7) y se
   testea igual de bien.
5. **Recargar la página entera** con `<meta http-equiv="refresh">` en lugar del sondeo del fragmento.
   Descartada como mecanismo principal: cada refresco tira el scroll y cierra el `<details>` del log
   que el humano esté leyendo —en un tablero de logs eso es justo lo que no se quiere—. Se **conserva**
   como respaldo sin JavaScript (R31), que es donde no hay nada mejor.
6. **Server-Sent Events o WebSocket** para empujar los cambios. Descartado: exige una dependencia (o
   montar ASGI a mano) y un ciclo de vida de conexión que no aporta nada frente a un sondeo cada 3 s en
   un tablero local, y hace más difícil el test (un test de un `GET` es trivial; el de un flujo, no).
7. **Leer la base de datos directamente desde el router** (un `SQLAlchemyExecutionRepository` dentro de
   `routes_tablero.py`, o una consulta con `select()` en el propio fichero). Descartada: rompe la regla
   de dependencia entre capas (`docs/architecture.md`: la presentación solo toca la infraestructura
   para el wiring de `deps.py`) y R37/R38 la prohíben explícitamente. El router depende del **caso de
   uso**.
8. **Un puerto nuevo `ExecutionLister` en vez de tocar `ExecutionRepository`.** Descartada: son el
   mismo agregado y la misma tabla; partir el puerto en dos para ahorrarse implementar un método en un
   fake de test es peor negocio que asumir esa línea (§13.1). Un repositorio que lista su agregado es
   lo esperable; un puerto «de listar» y un puerto «de guardar» del mismo agregado se acaban
   solapando.
9. **Pintar los títulos leyendo el contrato entero por cada ejecución** (`ContractRepository.find_by_id`
   fila a fila, con sus unidades y sus artefactos). Descartada **hasta la aprobación**: costaba
   `2 + U` `SELECT` por contrato (~100 consultas para un tablero de 20 filas, §10) para sacar tres
   columnas. **Lo que la cambió:** el humano metió los títulos en el alcance al aprobar el spec (R40).
   En vez de pagar aquel precio, los títulos se leen con **una** consulta para todos los contratos de la
   página (`list_unit_titles`, §5.2) y la presentación compone las dos lecturas (§2.15, §7). La parte de
   la alternativa que **sigue descartada** es la de los **estados** del contrato
   (`UnitStatus`/`ArtifactStatus`): eso sí exigiría el agregado entero y sigue fuera de alcance.
10. **Meter los títulos dentro de `ListExecutions`** (que la query de ejecuciones dependiera también del
    `ContractRepository` y devolviera el título ya pegado). Descartada: **no** rompería la regla de
    capas —el contrato y la ejecución viven en el **mismo** módulo, `src/coetus/execution/`, así que no
    hay importación entre módulos— pero sí acopla dos agregados en una query que hoy tiene una sola
    dependencia, obliga a **todos** los tests de `ListExecutions` a traer un segundo fake y convierte
    «dame las ejecuciones recientes» en «dame las ejecuciones recientes **con títulos de contrato**»,
    que es una necesidad del tablero, no de la lectura. Con la composición en la presentación, cada
    query se prueba sola y el tablero decide qué pide (§2.15).
11. **Un módulo `tablero/` propio.** Descartada: `docs/architecture.md` define los módulos como
    bounded contexts con dominio, aplicación, infraestructura y presentación. El tablero no tiene
    dominio (no hay reglas de negocio) ni casos de uso propios: es **presentación de `execution`**, que
    es donde ya viven las ejecuciones que pinta.
12. **Pintar un texto de relleno cuando falte el título** («(sin título)», «(desconocido)»).
    Descartada: sería un valor que el contrato no ha declarado. El `unit_id` sí es un dato real —el
    mismo identificador que usa toda la API— y por eso es el respaldo (R41).
13. **Cachear el render (o el listado) unos segundos** para no consultar la base de datos en cada
    sondeo. Descartada: el sentido del tablero es ver **el estado de ahora** (R34); un caché de 3 s
    introduce justo el retardo que se quería quitar, y con el tope de 100 filas el coste es un puñado
    de `SELECT` locales.
14. **Ajustes de entorno para el intervalo de refresco y el tope del listado**
    (`TABLERO_REFRESH_SECONDS`, `TABLERO_MAX_EXECUTIONS`). Descartada: duplicaría en `.env.example` y
    en `config/settings.py` dos números que son detalles de una página, no comportamiento del
    orquestador. El `limit` de la URL ya da el mando por petición (§2.10).

## 13. Riesgos y notas para el implementer

1. **Los dos métodos de puerto son abstractos y nuevos: hay que implementarlos en los fakes.** Los
   **únicos** fakes que heredan de un puerto son `InMemoryExecutionRepository` (para `find_recent`) e
   `InMemoryContractRepository` (para `list_unit_titles`), los dos en
   `tests/execution/test_use_cases/test_run_execution.py` (los `Fake…` de `test_get_execution.py` y
   `test_launch_execution.py` son clases sueltas, con tipado pato, y **no** se enteran). Sin esos dos
   métodos los tests no podrán ni instanciarse: es la **única** línea de test existente que cambia por
   esta razón, y no lleva aserciones nuevas.
2. **No cambies ninguna firma existente** de `ExecutionRepository`, `ContractRepository`,
   `ExecutionDTO`, `UnitOutcomeDTO`, `UnitAttemptDTO`, `TokenUsageDTO` ni de los schemas. Todo lo nuevo
   es **aditivo**: dos métodos de puerto, un DTO nuevo, dos queries nuevas y dos ficheros de
   presentación.
3. **No toques `openapi.yaml`, `routes.py`, `routes_executions.py` ni `schemas.py`.** Si
   `tests/layout/test_openapi.py` se pone rojo, lo más probable es que se haya olvidado el
   `include_in_schema=False` de un decorador: eso es exactamente la alarma que se busca. No se
   «arregla» regenerando el fichero.
4. **Escapa todo, siempre.** El motivo, el log **y el título** llevan salida de comandos, de modelos y
   de contratos declarados por un modelo: usa `html.escape(valor, quote=True)` para cada valor
   dinámico, incluidos los del `data-*`. Un test mete un `<script>` en el log y otro en el título, y
   comprueba que salen escapados.
5. **Los `data-*` son el contrato de los tests.** No renombres ni muevas
   `data-execution-id/status/tokens/cost`, ni `data-unit-id/title/status/attempts/tokens/cost`, ni
   `data-level`/`data-passed`: cada uno sostiene un `R<n>` del §11.
6. **Unidad sin resultado = `pendiente`, 0 intentos, sin motivo, sin log.** No pintes `None`, ni una
   fila por resultado en vez de por unidad del plan: una ejecución `en_curso` tiene que enseñar
   **todas** sus unidades.
7. **El coste solo se pinta si no es `None`** (#10: sin precio configurado, `estimated_cost` es
   `None`). Fórmula de la cifra: la que ya trae el DTO, formateada con los mismos 6 decimales del
   `estimated_cost` (`0.000450`), nunca recalculada en la página.
8. **El coste del listado es `2 + N` `SELECT`** (§5.1, §5.2): `1 + N` de las ejecuciones y **una** de
   los títulos, haga falta un contrato o veinte. No lo conviertas en una por fila.
9. **Sin migración: no añadas ninguna.** La feature no tiene columnas nuevas. Al terminar, `alembic
   check` debe seguir saliendo 0 (no toques `alembic/`).
10. **Sin dependencias nuevas.** Nada de `jinja2`, nada de `markdown`, nada de `node`. `requirements.txt`
    no se toca; el único tercero que importan los dos ficheros nuevos es `fastapi`.
11. **El `?limit=` no debe poder dar `422`.** Por eso entra como `str | None` y lo parsea
    `parse_limit`: la página nunca responde un JSON de error de validación a un humano que escribió
    mal la URL.
12. **La ruta va en la raíz**, junto a `/` y `/healthz` (que **no** se tocan): comprueba que no
    colisiona con nada y que `GET /tablero` y `GET /tablero/parcial` conviven (el segundo no lo come
    el primero: son rutas exactas).
13. **`render_page` debe contener literalmente `render_board`**: es lo que hace verificable que la
    página y el fragmento enseñan lo mismo (R32). No escribas dos renders.
14. **`parse_limit` es de presentación, el acotado es de la aplicación.** No muevas el `max/min` al
    router (R11 se cubre con tests de la query) ni el `int()` a la query (que recibe un `int | None`).
15. **La unión de las dos lecturas es de la presentación** (`_load_board` + `index_titles`), no de la
    query de ejecuciones: no metas el `ContractRepository` en `ListExecutions` (§12.10). Y pide los
    títulos **una vez** por render, con los contratos de las ejecuciones que vas a pintar.
16. **Si el título no llega, se enseña el `unit_id`** (R41) en el texto **y** en `data-unit-title`: el
    mismo valor en los dos sitios, nunca un relleno inventado. Es el camino defensivo —hoy un contrato
    no se borra y las unidades del plan salen del contrato al lanzar— y se prueba con un fake que
    devuelva un mapa de títulos incompleto, sin corromper la base de datos.
