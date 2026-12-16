# Review — feature 8 `parseo-json-tolerante`

**Veredicto:** APPROVED

- **Tipo:** bugfix (`sdd: false` → **no hay `specs/`**, por tanto **no hay `R<n>`**).
- **Fuente de requisitos:** los 5 criterios de `acceptance` de la feature #8 en
  `feature_list.json` (citados como **A1..A5**).
- **Verificado por el reviewer**, no a partir del informe: arreglo, casos, sensibilidad
  de los tests, regresión, trazabilidad y red.

---

## 1. El arreglo (verificado leyendo el código)

Los **dos** adaptadores usan el mismo ayudante y descartan lo que venga detrás del
primer valor JSON:

| Adaptador | Ayudante | Cableado |
|---|---|---|
| `src/coetus/execution/infrastructure/adapters/llm_agent_runner.py` | `_first_json_value` (L58-61) | `_parse` L188: `raw_files = _first_json_value(content)["ficheros"]` |
| `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py` | `_first_json_value` (L69-72) | `_parse` L159: `raw_tasks = _first_json_value(content)["tareas"]` |

```python
def _first_json_value(content: str) -> Any:
    """Devuelve el primer valor JSON del texto y descarta lo que venga detrás."""
    value, _ = json.JSONDecoder().raw_decode(_strip_code_fence(content))
    return value
```

`raw_decode` se lleva el **primer valor** y devuelve el índice donde acabó (descartado
con `_`), que es exactamente "quedarse con el primer JSON válido". Las vallas markdown
siguen pasando por `_strip_code_fence`, así que no se pierde el comportamiento previo.
Ningún `json.loads` queda en la ruta de parseo (comprobado: `grep json\.` en el
clasificador solo devuelve `json.JSONDecoder()`).

## 2. Los tres casos por adaptador (ejecutados por mí, sin red)

Los dos ficheros de test construyen el cliente con `httpx.MockTransport` (1 uso cada
uno; el cliente real de producción no se usa porque se inyecta `client=`).
**Comprobado además que todos los `httpx.AsyncClient(` de la suite llevan
`transport=httpx.MockTransport`** (incluidos `test_run_execution.py`,
`test_llm_task_classifier_*`): **ningún test sale a la red.**

| Caso | Agente | Clasificador |
|---|---|---|
| JSON válido + `]}` de más | `test_a_json_with_extra_closing_brackets_is_parsed` → escribe `src/u1.py` con `"uno"` ✅ | `test_a_json_with_extra_closing_brackets_is_parsed` → tarea `"Registro de usuario"`, `must`, `0.9` ✅ |
| JSON válido + texto detrás | `test_a_json_with_trailing_text_is_parsed` ✅ | `test_a_json_with_trailing_text_is_parsed` ✅ |
| JSON inválido de verdad | `test_a_truncated_json_is_reported_without_writing` → `AgentRunError` y **no existe** `tmp_path/WORKSPACE` ✅ | `test_a_truncated_json_is_reported_without_inventing_tasks` → `ClassifierUnavailableError` ✅ |

**El payload medido es el real.** Lo reproduje fuera de pytest:

```
agent:      json.loads -> Extra data: line 9 column 3 (char 90)   tail: '}\n  ]}'
classifier: json.loads -> Extra data: line 11 column 3 (char 207) tail: '}\n  ]}'
```

`Extra data: line 9 column 3` es **exactamente** la línea y columna del error medido en
producción (`char 2202` allí porque el contenido real era más largo). El caso que
rompía está fijado.

## 3. Los tests no son vacíos (comprobado revirtiendo, sin tocar el código)

No he editado nada del implementador. Cargué un **plugin temporal fuera del repo**
que sustituye en memoria `_first_json_value` por el comportamiento viejo
(`json.loads(_strip_code_fence(...))`) en los dos módulos, y ejecuté solo las dos
clases nuevas:

```
FAILED .../test_llm_agent_runner.py::TestLlmAgentRunnerTolerantParsing::test_a_json_with_extra_closing_brackets_is_parsed
FAILED .../test_llm_agent_runner.py::TestLlmAgentRunnerTolerantParsing::test_a_json_with_trailing_text_is_parsed
FAILED .../test_llm_task_classifier.py::TestLlmTaskClassifierTolerantParsing::test_a_json_with_extra_closing_brackets_is_parsed
FAILED .../test_llm_task_classifier.py::TestLlmTaskClassifierTolerantParsing::test_a_json_with_trailing_text_is_parsed
4 failed, 4 passed in 0.09s
```

Caen **exactamente los 4 tests de parseo** (2 por adaptador) y **siguen pasando** los 4
de "JSON inválido" (que afirman que el error se mantiene). Con el arreglo, los 8 pasan.
No son tests de adorno: detectan la regresión de verdad.

## 4. Sin regresión

| Comprobación | Resultado |
|---|---|
| `./init.sh` | ✅ verde — `535 passed` (527 de base + 8 nuevos) |
| `ruff check src tests alembic` | ✅ `All checks passed!` |
| Tests de layout | ✅ `12 passed` y **sin cambios** (`tests/layout/*` con mtime 01:50/00:12, anterior a la sesión) |
| `openapi.yaml` | ✅ **sin cambios** (mtime `07:26:13`, anterior a la sesión de las 20:43+); no se tocó `routes.py` ni `schemas.py` |
| Ficheros tocados en la ventana de la sesión | ✅ solo los **2 adaptadores** + los **2 ficheros de test** + `progress/current.md` y el informe (verificado por mtime: `20:43:57`–`20:44:54`) |

Diff del test del clasificador: **+100 líneas, 0 borradas** (no se eliminó cobertura).

## 5. Trazabilidad a los criterios de aceptación (A1..A5)

| # | Criterio (`feature_list.json`) | Test que lo cubre | |
|---|---|---|---|
| **A1** | "Un JSON con corchetes o llaves de mas al final se parsea quedandose con el primer valor" | `test_llm_agent_runner.py::TestLlmAgentRunnerTolerantParsing::test_a_json_with_extra_closing_brackets_is_parsed`<br>`test_llm_task_classifier.py::TestLlmTaskClassifierTolerantParsing::test_a_json_with_extra_closing_brackets_is_parsed` | [x] |
| **A2** | "Un JSON con texto de mas detras tambien se parsea" | `…::test_a_json_with_trailing_text_is_parsed` en **los dos** ficheros | [x] |
| **A3** | "Un JSON invalido de verdad sigue dando error (no se inventa nada)" | `…::test_a_truncated_json_is_reported_without_writing` → `AgentRunError`<br>`…::test_a_truncated_json_is_reported_without_inventing_tasks` → `ClassifierUnavailableError` | [x] |
| **A4** | "Vale para los dos adaptadores: el del agente y el del clasificador" | `_first_json_value` cableado en `llm_agent_runner.py` (L58-61 → L188) y `llm_task_classifier.py` (L69-72 → L159) + las 8 pruebas de las dos clases | [x] |
| **A5** | "Los tests fijan el payload real medido (la cola con ]} de mas)" | `_measured_response()` / `_measured_content()` (cola literal `"}\n  ]}"`) + `test_the_measured_tail_is_what_broke_json_loads` en los dos ficheros | [x] |

Sin `specs/` no hay `tasks.md`: el plan T1..T4 vive en `progress/impl_parseo-json-tolerante.md` §5
y está **todo en `[x]`**, con el mapa criterio → test en su §4.

## 6. Checkpoints (`CHECKPOINTS.md`)

- C1: [x] Todos los tests pasan (`535 passed`).
- C2: [x] `./init.sh` termina sin errores.
- C3: [x] Sin `print()` de debug (el único `print(` es un literal `"print('hola')"` de un fixture).
- C4: [x] Sin TODOs.
- C5: [x] Sin ficheros temporales.
- C6: [x] Sin cambios en dominio.
- C7: [x] Sin cambios en aplicación; los adaptadores usan sus puertos.
- C8: [x] Cada adaptador vive en su módulo; no hay import cross-module nuevo.
- C9: [x] N/A — no se tocan entidades ni VOs.
- C10: [x] N/A — no se añaden excepciones de dominio.
- C11: [x] N/A — no se añaden DTOs.
- C12: [x] N/A — no se tocan commands/queries.
- C13: [x] N/A — no se tocan repositorios.
- C14: [x] Nombres según `conventions.md` (`_first_json_value`, adaptadores ya existentes).
- C15: [x] N/A — sin DTOs nuevos.
- C16: [x] N/A — sin handlers nuevos.
- C17: [x] `get_logger(__name__)` de `shared.infrastructure.logger` en los dos adaptadores.
- C18: [x] N/A — no se toca `domain/` ni `application/`.
- C19: [x] A1..A5 (los "requirements" de este bugfix) tienen test concreto cada uno.
- C20: [x] No hay `tasks.md` (`sdd: false`); el plan del informe está todo `[x]`.
- C21: [x] El mapa criterio → test está documentado en `progress/impl_parseo-json-tolerante.md` §4.
- C22: [x] N/A — sin modelos ni columnas.
- C23: [x] N/A — sin migraciones.
- C24: [x] N/A — sin endpoints nuevos ni modificados; `openapi.yaml` intacto.

## 7. Hallazgos (ninguno bloquea)

1. **`ruff format --check`** reformatearía los 4 ficheros (y 189 de 289 en todo el repo;
   no hay `[tool.ruff]` en `pyproject.toml`). Es el **estado de base del repo**, no una
   regresión de esta feature: el criterio acordado (`ruff check`) está limpio y las
   líneas de los 4 ficheros respetan el máximo de 100 de `conventions.md` (96/91/100/99).
2. **`scripts/export_openapi.py` no arranca en este entorno** (`ModuleNotFoundError:
   asyncpg`). Es una limitación previa del entorno, ajena a la feature; no impide
   concluir sobre C24, porque `openapi.yaml` no se ha tocado y no hay cambio de
   presentación.
3. **El test del clasificador fija menos el payload que el del agente**: usa
   `MEASURED_EXTRA_DATA_ERROR = "Extra data"` mientras el del agente fija
   `"Extra data: line 9 column 3"`. Sigue siendo un test de regresión válido (si
   `json.loads` no falla, `pytest.raises` revienta) y A5 se cumple (el payload con la
   cola `]}` está fijado en los dos). Se deja como observación, no como cambio requerido.
4. **Detalle del informe**: dice que `llm_agent_runner.py` "no se ha vuelto a tocar",
   pero su mtime (`20:44:28`) está en esta sesión, en el mismo segundo que el
   clasificador — compatible con el revert/restore temporal para probar la sensibilidad
   (§2.2 del informe). El contenido final es el correcto. Solo es una imprecisión de
   redacción, sin efecto en el código.

## Cambios requeridos

Ninguno.
