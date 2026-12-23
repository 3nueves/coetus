# Tasks — Feature #16 `tablero`

> El `implementer` marca `[x]` cada task al completarla. El `reviewer` rechaza si queda alguna
> `[ ]` sin justificación documentada.
>
> **Precondiciones**: las features **#4–#12** tienen que estar mergeadas y verdes (esta feature
> reutiliza `Execution`, `ExecutionDTO`, `UnitOutcomeDTO`, `UnitAttemptDTO`, `TokenUsageDTO`,
> `ExecutionRepository`, `ContractRepository`, `SQLAlchemyExecutionRepository`,
> `SQLAlchemyContractRepository`, el `deps.py` de `execution` y el `price_per_million_tokens` que la
> #10 dejó en `app.state`). Si `src/coetus/execution/application/dtos/execution_dto.py` no tuviera
> `tokens`/`estimated_cost`, **para** y reporta: son de la #10 y no se escriben aquí.
>
> Regla de oro de esta feature: **todo lo nuevo es aditivo**. Ninguna firma existente cambia, ningún
> fichero del contrato se toca y `openapi.yaml` y `requirements.txt` no se mueven. Es una página que
> **lee**.
>
> **Cambio aprobado por el humano**: los **títulos** de las unidades entran en el alcance (R40–R43).
> Se leen aparte, con **una** consulta para todos los contratos de la página, y la presentación compone
> las dos lecturas. Todo lo demás del spec quedó aprobado tal cual.
>
> Orden sugerido: aplicación (T1–T7) → presentación (T8–T12) → wiring (T13–T14) → tests (T15–T32) →
> verificación (T33–T34).

## Aplicación — las dos lecturas

- [x] T1 — Añadir a `src/coetus/execution/application/interfaces/execution_repository.py` el método
  abstracto **de solo lectura** `async def find_recent(self, limit: int) -> list[Execution]` **al
  final** del puerto, con su docstring. No cambiar ninguna firma existente (`save`, `find_by_id`,
  `mark_running`, `record_outcome`, `record_usage`, `finish`) ni añadir ninguna forma de escribir.
  Cubre: R39.
- [x] T2 — Implementar `find_recent` en
  `src/coetus/execution/infrastructure/repositories/execution_repository.py`: `select(ExecutionModel)`
  con `order_by(created_at.desc(), id.desc())` y `limit(limit)`, y por cada fila reutilizar
  `_load_outcomes` + `_model_to_entity` para devolver agregados completos, la más nueva primero. No
  tocar ningún método existente ni los modelos de persistencia. Cubre: R9, R39.
- [x] T3 — Crear `src/coetus/execution/application/queries/list_executions.py` con las constantes
  `DEFAULT_LIMIT = 20`, `MIN_LIMIT = 1`, `MAX_LIMIT = 100`, el ayudante puro
  `_bounded_limit(limit: int | None) -> int` (sin valor → `DEFAULT_LIMIT`; si no, `max(MIN_LIMIT,
  min(limit, MAX_LIMIT))`) y la query `ListExecutions` (`execution_repository`,
  `price_per_million_tokens` por constructor, como `GetExecution`) con
  `async def execute(self, limit: int | None = None) -> list[ExecutionDTO]`, que acota el límite, llama
  a `find_recent` y convierte cada ejecución con `ExecutionDTO.from_entity(execution, price)` (así el
  DTO lleva su gasto y su coste, de la #10). Es una query: no muta nada ni publica eventos. Cubre:
  R10, R11, R23, R24, R36, R37.
- [x] T4 — Añadir a `src/coetus/execution/application/interfaces/contract_repository.py` el método
  abstracto `async def list_unit_titles(self, contract_ids: Sequence[str]) -> list[UnitTitleDTO]` **al
  final** del puerto, con su docstring: recibe **varios** contratos de una vez (es lo que impide un
  `N+1` por diseño). No cambiar ninguna firma existente (`save`, `find_by_id`, `find_unit`,
  `reserve_artifact`, `deliver_unit`, `release_reserved_artifacts`, `list_units`, `count_units`).
  Cubre: R43.
- [x] T5 — Crear `src/coetus/execution/application/dtos/unit_title_dto.py` con
  `UnitTitleDTO` (`@dataclass(frozen=True)`, `contract_id: str`, `unit_id: str`, `title: str`) y su
  docstring. Es un DTO **nuevo** (sufijo `DTO`, como `AgentRunDTO`), con solo primitivos. Cubre: R40.
- [x] T6 — Implementar `list_unit_titles` en
  `src/coetus/execution/infrastructure/repositories/contract_repository.py` con **una sola** consulta:
  `select(ContractUnitModel.contract_id, ContractUnitModel.unit_id, ContractUnitModel.title)` con
  `where(ContractUnitModel.contract_id.in_(list(contract_ids)))` y
  `order_by(contract_id, position)`, devolviendo `UnitTitleDTO` por fila. No cargar el agregado del
  contrato (nada de `find_by_id` por contrato) y no tocar los demás métodos del repositorio. Cubre:
  R40, R43.
- [x] T7 — Crear `src/coetus/execution/application/queries/list_unit_titles.py` con la query
  `ListUnitTitles` (`contract_repository` por constructor, como las demás queries) y
  `async def execute(self, contract_ids: Sequence[str]) -> list[UnitTitleDTO]`: deduplica y ordena con
  `sorted(set(contract_ids))`, devuelve `[]` **sin llamar** al repositorio si no hay contratos, y
  delega en `list_unit_titles` con **una** llamada. Query de solo lectura, sin eventos. Cubre: R40, R43.

## Presentación — el render

- [x] T8 — Crear `src/coetus/execution/infrastructure/presentation/tablero_view.py` (módulo **puro**:
  sin `Request`, sin sesión, sin IO) con `REFRESH_SECONDS = 3`, `PENDING_LABEL = "pendiente"`,
  `parse_limit(raw: str | None) -> int | None` (`"7"` → `7`; `"0"`/`"-3"` → el entero, que la query ya
  acota; `""`, `None`, `"abc"`, `"1.5"` → `None`), `index_titles(unit_titles: Sequence[UnitTitleDTO])
  -> dict[str, dict[str, str]]` (agrupa por contrato y unidad) y el armazón de
  `render_board(executions: list[ExecutionDTO], titles: Mapping[str, Mapping[str, str]]) -> str` con
  **una `<article>` por ejecución** (`data-execution-id`, `data-execution-status`,
  `data-execution-tokens` y `data-execution-cost` solo si el coste no es `None`) y **una `<li>` por
  cada `unit_id` del plan** en el orden del plan (no por cada `outcome`), con `data-unit-id`,
  `data-unit-status`, `data-unit-attempts` y `data-unit-tokens`, y `data-unit-cost` solo si el coste no
  es `None`. La unidad sin resultado sale `pendiente` con `data-unit-attempts="0"`, sin motivo, sin
  intentos y sin `<pre>` de log. Escribe los estados **tal cual** llegan (`entregada`, `fallida`,
  `escalada`). Todo valor dinámico con `html.escape(valor, quote=True)`. Cubre: R6, R12, R14, R15, R16,
  R17, R26, R27, R29.
- [x] T9 — En `tablero_view.py`, el **título**: cada unidad lleva su título del contrato como texto
  visible (`<span class="titulo">`) **y** en `data-unit-title`; si `titles.get(contract_id, {}).get(
  unit_id)` no devuelve nada, se enseña el `unit_id` en los dos sitios (nunca un relleno inventado ni
  el literal `None`). El título se escapa como cualquier otro valor dinámico. Cubre: R40, R41, R42.
- [x] T10 — En `tablero_view.py`, el detalle por unidad: el `<span class="motivo">` **solo** cuando
  `reason` no es `None`; el número de intentos; un `<li class="intento" data-level="…"
  data-passed="…">` por intento con su nivel, su agente y `pasa`/`falla`; un `<pre
  class="log-criterio">` con el log de la unidad (si tiene resultado) y otro con el de **cada** intento;
  los tokens de unidad y de ejecución y el coste estimado (mismos 6 decimales que `estimated_cost`,
  nunca recalculado), sin pintar ninguna cifra de coste cuando es `None`. Ningún valor ausente se
  escribe como `None`: se omite el elemento o se pinta `—`. Cubre: R18, R19, R20, R21, R22, R23, R24,
  R25, R28.
- [x] T11 — Completar la página en `tablero_view.py` con `render_page(executions, titles) -> str`: el
  documento completo (`<!DOCTYPE html>`, `<html lang="es">`, `<title>`), el **CSS inline** en
  `<style>`, el `<div id="tablero">` con **literalmente** la salida de `render_board(executions,
  titles)`, `<noscript><meta http-equiv="refresh" content="3"></noscript>` y el `<script>` inline con
  `setInterval` y `fetch("/tablero/parcial", { cache: "no-store" })` que reemplaza el contenido de
  `#tablero`. Ni un `<link>` a un CDN, ni un `src=` externo, ni un fichero suelto. Cubre: R6, R30, R31,
  R32.
- [x] T12 — Crear `src/coetus/execution/infrastructure/presentation/routes_tablero.py` con
  `APIRouter(tags=["tablero"])` (**sin prefijo**), el ayudante
  `async def _load_board(list_executions, list_unit_titles, limit) -> tuple[list[ExecutionDTO],
  dict[str, dict[str, str]]]` (ejecuciones → contratos de esas ejecuciones → **una** llamada a los
  títulos → `index_titles`) y dos handlers **solo `GET`**: `GET /tablero` →
  `HTMLResponse(render_page(...))` y `GET /tablero/parcial` → `HTMLResponse(render_board(...))`, los dos
  con `include_in_schema=False`, los dos casos de uso por `Annotated[Depends(...)]`, el `limit` como
  `str | None = None` (nunca `int`: un `limit=abc` no puede dar un `422` JSON) y las dos respuestas con
  la cabecera `Cache-Control: no-store`. Sin excepciones nuevas y sin manejo de errores propio: una
  lista vacía es 200 y un fallo de base de datos sigue subiendo al 500 de siempre. El módulo no importa
  repositorios, adaptadores ni comandos. Cubre: R1, R2, R3, R32, R33, R35, R38, R43.
- [x] T13 — Añadir a `src/coetus/execution/infrastructure/presentation/deps.py` las factories
  `get_list_executions(request: Request, repository: Annotated[SQLAlchemyExecutionRepository,
  Depends(get_execution_repository)]) -> ListExecutions` (con
  `price_per_million_tokens=request.app.state.price_per_million_tokens`, el de la #10) y
  `get_list_unit_titles(repository: Annotated[SQLAlchemyContractRepository,
  Depends(get_contract_repository)]) -> ListUnitTitles`. No tocar ninguna factory existente ni
  `get_execution_repository` ni `get_contract_repository`. Cubre: R37, R43.
- [x] T14 — En `src/coetus/main.py`: importar el router
  (`from coetus.execution.infrastructure.presentation.routes_tablero import router as tablero_router`)
  e incluirlo con `app.include_router(tablero_router)` junto a los demás. No tocar el wiring de otros
  módulos, ni `/`, ni `/healthz`, ni los handlers de excepciones. Cubre: R1, R2.

## Tests — aplicación e infraestructura

- [x] T15 — Crear `tests/execution/test_use_cases/test_list_executions.py` con un fake del puerto que
  apunta el límite pedido y devuelve ejecuciones (una entregada con intentos y uso, una `en_curso` con
  resultados parciales): devuelve un `ExecutionDTO` por ejecución, con sus `unit_ids`, sus `outcomes`,
  sus `tokens` y su `estimated_cost` (y `None` sin precio); sin `limit` el fake recibe `20`, con `7`
  recibe `7`, con `0` y `-3` recibe `1` y con `250` recibe `100`; el fake no recibe **ninguna** llamada
  de escritura (`save`, `mark_running`, `record_outcome`, `record_usage`, `finish`). Cubre: R9, R10,
  R11, R23, R24, R36.
- [x] T16 — Crear `tests/execution/test_use_cases/test_list_unit_titles.py` con un fake del puerto que
  apunta lo que recibe: devuelve un `UnitTitleDTO` por unidad de los contratos pedidos; con
  `["c2", "c1", "c2"]` el fake recibe **una sola** llamada con `["c1", "c2"]` (deduplicado y ordenado);
  con `[]` devuelve `[]` y **no** llama al repositorio. Cubre: R40, R43.
- [x] T17 — Ampliar `tests/execution/test_infrastructure/test_execution_repository.py` (SQLite
  in-memory) con `find_recent`: devuelve la más nueva primero, respeta el límite, devuelve la lista
  vacía sin filas y **reconstruye el agregado completo** de cada ejecución (estado, motivo, intentos
  con su nivel y su log, y el log de la unidad). Cubre: R9, R15, R17, R18, R20, R21, R22, R39.
- [x] T18 — Ampliar `tests/execution/test_infrastructure/test_contract_repository.py` (SQLite
  in-memory) con `list_unit_titles`: con **dos** contratos guardados devuelve los títulos de las
  unidades de los dos en **una** llamada, con el `contract_id` correcto y en orden de posición; un
  contrato sin unidades no aporta filas; un id inexistente no inventa títulos (y no falla). Cubre:
  R40, R43.

## Tests — el render (puros, sin HTTP)

- [x] T19 — Crear `tests/execution/test_presentation/test_tablero_view.py` con los casos de
  `parse_limit`: `"7"` → `7`, `"0"` → `0`, `"-3"` → `-3`, y `""`, `None`, `"abc"`, `"1.5"` → `None`.
  Cubre: R12.
- [x] T20 — En el mismo fichero, `index_titles`: agrupa por contrato y unidad (`{contract: {unit:
  title}}`), con la lista vacía devuelve un mapa vacío, y con unidades de dos contratos no las mezcla.
  Cubre: R40.
- [x] T21 — En el mismo fichero, el plan completo: la cabecera de la ejecución trae su identificador,
  su contrato, su workspace, su estado y su fecha de creación (y su fecha de fin cuando la tiene); una
  ejecución `en_curso` con `unit_ids=["u1","u2"]` y un solo `outcome` pinta **las dos** unidades, la
  primera con su estado real y la segunda `data-unit-status="pendiente"`, `data-unit-attempts="0"`, sin
  `<span class="motivo">` y sin `<pre class="log-criterio">`; el orden de las unidades es el del plan;
  el estado se pinta sin traducir. Cubre: R14, R15, R16, R17, R19, R27.
- [x] T22 — En el mismo fichero, el **título**: cada unidad pinta el título que le da el mapa en
  `<span class="titulo">` y en `data-unit-title`; una unidad cuyo contrato no está en el mapa (o cuya
  unidad no está en ese contrato) pinta su `unit_id` en los dos sitios; no aparece ningún relleno
  inventado. Cubre: R40, R41, R42.
- [x] T23 — En el mismo fichero, el detalle: la unidad fallida pinta su motivo, el número de intentos
  en `data-unit-attempts` coincide con `len(attempts)`, cada intento sale con `data-level`, su agente y
  `pasa`/`falla`, y hay un `<pre class="log-criterio">` con el log de la unidad y uno por intento.
  Cubre: R18, R20, R21, R22, R28.
- [x] T24 — En el mismo fichero, el gasto: la ejecución y la unidad llevan `data-execution-tokens` /
  `data-unit-tokens` con su total y `data-execution-cost` / `data-unit-cost` con el coste estimado; con
  precio `0.0` (coste `None`) **no** aparece ningún `data-*-cost` ni ninguna cifra de coste. Cubre:
  R23, R24, R25, R26, R27.
- [x] T25 — En el mismo fichero, el escapado y el `None`: un motivo, un log **y un título** con
  `<script>alert(1)</script>` salen como `&lt;script&gt;` y **no** aparece la etiqueta cruda; una
  ejecución sin motivo, sin coste y sin `finished_at` no escribe el literal `None` en ninguna parte.
  Cubre: R19, R29.
- [x] T26 — En el mismo fichero, la coherencia página/fragmento: la salida de `render_board(executions,
  titles)` es un fragmento **literal** de `render_page(executions, titles)`. Cubre: R32.

## Tests — las rutas (con fakes, sin base de datos)

- [x] T27 — Crear `tests/execution/test_presentation/test_tablero_routes.py` con
  `app.dependency_overrides` de `get_list_executions` y de `get_list_unit_titles` sobre dos fakes:
  `GET /tablero` → `200`, `content-type` `text/html`, con las ejecuciones (id, contrato, workspace,
  estado y fechas), sus unidades y el **título** de cada una en `data-unit-title`; los fakes solo
  reciben llamadas de lectura (el tablero no llama a ningún comando ni escribe nada). Cubre: R1, R14,
  R26, R27, R36, R40, R42.
- [x] T28 — En el mismo fichero, el tablero vacío: `GET /tablero` sin ejecuciones → `200` con el aviso
  de que no hay ejecuciones (ni un error ni un `500`), y el fake de títulos **no** recibe ninguna
  llamada. Cubre: R13, R43.
- [x] T29 — En el mismo fichero, el auto-refresco: la página trae el `fetch("/tablero/parcial")` con su
  `setInterval` y el `<noscript>` con el `meta` de refresco; `GET /tablero/parcial` → `200` `text/html`
  con el mismo contenido de tablero que la página y **sin** la página completa. Cubre: R30, R31, R32.
- [x] T30 — En el mismo fichero, la frescura: las dos respuestas llevan `Cache-Control: no-store`; y
  con un fake que devuelve `en_curso` en la primera llamada y `completada` en la segunda, la segunda
  respuesta del tablero enseña el estado nuevo. Cubre: R33, R34.
- [x] T31 — En el mismo fichero, el `limit`: `GET /tablero?limit=250` llega al caso de uso acotado y
  `GET /tablero?limit=abc` llega con el valor por defecto (nunca un `422`). Cubre: R11, R12.
- [x] T32 — En el mismo fichero, la lectura única de títulos: con **dos** ejecuciones del **mismo**
  contrato y una de otro, el fake de títulos recibe **una sola** llamada, con los ids de los tres
  contratos implicados una vez cada uno. Cubre: R43.

## Tests — layout y suite existente

- [x] T33 — Crear `tests/layout/test_tablero_scope.py`: los pares `(método, ruta)` del tablero son
  exactamente `{("GET", "/tablero"), ("GET", "/tablero/parcial")}`, ninguno empieza por `/api/v1` y
  ninguno aparece en `app.openapi()["paths"]`; `routes_tablero.py` no importa ningún módulo de
  `...infrastructure.repositories`, ni `...infrastructure.adapters`, ni `...application.commands`; los
  dos ficheros nuevos no importan más terceros que `fastapi` (ni `jinja2`, ni `httpx`, ni `subprocess`,
  ni nada que contenga `llm`/`classifier`/`openai`/`anthropic`); y el HTML que produce `render_page` no
  contiene `http://`, `https://` ni un `<link rel="stylesheet" href=`. Cubre: R2, R3, R5, R6, R7, R8,
  R35, R38.
- [x] T34 — Ampliar `tests/execution/test_use_cases/test_run_execution.py`:
  `InMemoryExecutionRepository.find_recent` (devuelve su ejecución si el límite es ≥ 1, o la lista
  vacía si no hay ejecución) e `InMemoryContractRepository.list_unit_titles` (devuelve un
  `UnitTitleDTO` por cada unidad declarada de los contratos pedidos). Son obligaciones de los puertos:
  **sin aserciones nuevas** y sin tocar ningún test de ese fichero más allá de lo necesario para que
  siga verde. Cubre: R39, R40, R43.
- [x] T35 — Comprobar que `tests/layout/test_http_contract.py` y `tests/layout/test_openapi.py` siguen
  verdes **sin cambios** (los conjuntos de pares congelados y el `openapi.yaml` del repo == el que
  genera la app). Si alguno se pone rojo, lo más probable es que falte un `include_in_schema=False` o
  que se haya tocado el contrato: documenta y **no** regeneres `openapi.yaml` para taparlo. Cubre: R4,
  R5.

## Verificación y cierre

- [x] T36 — Comprobar que `openapi.yaml`, `requirements.txt`, `.env.example`, `docs/` y `alembic/`
  **no cambian** (`git diff --stat` sin esas rutas), que `git diff openapi.yaml` está vacío y que
  `alembic check` sigue saliendo 0 (esta feature no añade ninguna columna). Cubre: R5, R7.
- [x] T37 — Ejecutar la suite completa y `./init.sh` con todo verde y documentar el mapa
  `R<n> → test` en `progress/impl_tablero.md` (incluidos los tests existentes que se declaran
  intocados). Cubre: R1–R43 (trazabilidad).
