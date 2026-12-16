# Implementación — feature #8 `parseo-json-tolerante`

- **Tipo:** bugfix (`sdd: false` → **no hay `specs/`**, no hay `R<n>`).
- **Fuente de requisitos:** los 5 criterios de `acceptance` de la feature #8 en
  `feature_list.json` (abajo se citan como **A1..A5**).
- **Estado:** implementada y verificada. **No** marcada como `done` (lo decide el
  leader tras el reviewer).

## 1. Qué se cambió

El modelo (`gemma-4-e4b`) cierra de más cuando el contenido es largo: emite un
JSON completo y **después** corchetes/llaves de sobra. `json.loads` falla con
`Extra data` y la unidad se pierde. El arreglo se queda con el **primer valor
JSON válido** e ignora lo que venga detrás.

### 1.1 `src/coetus/execution/infrastructure/adapters/llm_agent_runner.py`

Ayudante nuevo y cableado en `LlmAgentRunner._parse` (línea 188):

```python
def _first_json_value(content: str) -> Any:
    """Devuelve el primer valor JSON del texto y descarta lo que venga detrás."""
    value, _ = json.JSONDecoder().raw_decode(_strip_code_fence(content))
    return value
```

```python
raw_files = _first_json_value(content)["ficheros"]   # antes: json.loads(...)["ficheros"]
```

### 1.2 `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py`

El ayudante `_first_json_value` **ya estaba definido** (lo dejó la sesión que
murió), pero **no estaba cableado**: `_parse` seguía llamando a `json.loads`.
Se ha cableado (línea 159):

```python
raw_tasks = _first_json_value(content)["tareas"]     # antes: json.loads(_strip_code_fence(content))["tareas"]
```

> Nota de la sesión: el subagente anterior murió con un `ENOTFOUND` de DNS tras
> escribir el ayudante en el clasificador pero **antes de usarlo**. El agente
> (`llm_agent_runner`) sí quedó completamente arreglado. Esta sesión solo ha
> completado el cableado del clasificador y ha escrito los tests.

## 2. Evidencia

### 2.1 La cola real medida y `json.loads` vs `raw_decode`

Payload real medido (JSON bonito de 8 líneas + la cola `"\n  ]}"` de más):

```
{
  "ficheros": [
    {
      "path": "src/u1.py",
      "contenido": "uno"
    }
  ]
}
  ]}
```

| Entrada | `json.loads` (antes) | `raw_decode` (ahora) |
|---|---|---|
| Cola medida del agente | ❌ `Extra data: line 9 column 3 (char 90)` | ✅ `{'ficheros': [{'path': 'src/u1.py', 'contenido': 'uno'}]}` |
| Cola medida del clasificador | ❌ `Extra data: line 11 column 3 (char 207)` | ✅ tarea `"Registro de usuario"` |
| Texto de más detrás | ❌ `Extra data: line 3 column 1 (char 59)` | ✅ `{'ficheros': [{'path': 'src/u1.py', 'contenido': 'uno'}]}` |
| JSON truncado de verdad | ❌ `Expecting ',' delimiter: line 1 column 55` | ❌ `Expecting ',' delimiter: line 1 column 55` (sigue fallando) |

El mensaje del agente reproduce **exactamente** el error medido en producción:
`Extra data: line 9 column 3`. Lo que `raw_decode` descarta es, literalmente,
`'\n  ]}'`.

### 2.2 Prueba de que los tests atrapan el bug

Con el comportamiento **viejo** restaurado temporalmente (`json.loads` en los dos
adaptadores), los 4 tests de parseo fallan:

```
FAILED tests/execution/.../test_llm_agent_runner.py::TestLlmAgentRunnerTolerantParsing::test_a_json_with_extra_closing_brackets_is_parsed
FAILED tests/execution/.../test_llm_agent_runner.py::TestLlmAgentRunnerTolerantParsing::test_a_json_with_trailing_text_is_parsed
FAILED tests/tasks/.../test_llm_task_classifier.py::TestLlmTaskClassifierTolerantParsing::test_a_json_with_extra_closing_brackets_is_parsed
FAILED tests/tasks/.../test_llm_task_classifier.py::TestLlmTaskClassifierTolerantParsing::test_a_json_with_trailing_text_is_parsed
```

Con el arreglo, los 4 pasan. Los tests de "JSON inválido" pasan en ambos casos:
confirman que un JSON roto de verdad **sigue** dando error (no se relaja la
validación).

### 2.3 Verificación de cierre

- `./init.sh` → **verde**. `535 passed` (527 de base + 8 nuevos).
- `ruff check src tests alembic` → **`All checks passed!`**.
- No hay cambios en la capa de presentación (`routes.py` / `schemas.py`), así que
  **no** se regenera `openapi.yaml`.
- Sin `git commit` (lo decide el leader).

## 3. Tests añadidos (con `httpx.MockTransport`, sin red)

Ambos ficheros usan `httpx.MockTransport` con un handler local: **cero red**.

### `tests/execution/test_infrastructure/test_llm_agent_runner.py`

Clase `TestLlmAgentRunnerTolerantParsing` (+ helpers `_measured_response()` y
constante `MEASURED_EXTRA_DATA_ERROR`):

| Test | Qué fija |
|---|---|
| `test_a_json_with_extra_closing_brackets_is_parsed` | La cola medida (`]}` de más) se parsea y escribe `src/u1.py` con su contenido. |
| `test_the_measured_tail_is_what_broke_json_loads` | Evidencia del bug: ese payload rompe `json.loads` con `Extra data: line 9 column 3`. |
| `test_a_json_with_trailing_text_is_parsed` | JSON válido + frase detrás → se parsea igual. |
| `test_a_truncated_json_is_reported_without_writing` | JSON truncado → `AgentRunError` y no se escribe nada. |

### `tests/tasks/test_infrastructure/test_llm_task_classifier.py`

Clase `TestLlmTaskClassifierTolerantParsing` (+ helper `_content_handler()` y
`_measured_content()`):

| Test | Qué fija |
|---|---|
| `test_a_json_with_extra_closing_brackets_is_parsed` | La cola medida se parsea y devuelve la tarea correcta (`must`, `0.9`). |
| `test_the_measured_tail_is_what_broke_json_loads` | Evidencia del bug: ese payload rompe `json.loads` con `Extra data`. |
| `test_a_json_with_trailing_text_is_parsed` | JSON válido + frase detrás → se parsea igual. |
| `test_a_truncated_json_is_reported_without_inventing_tasks` | JSON truncado → `ClassifierUnavailableError` y ninguna tarea inventada. |

## 4. Trazabilidad a los criterios de aceptación (feature #8)

No hay spec (`sdd: false`), así que los "requirements" son los 5 `acceptance` de
`feature_list.json`. Mapa criterio → test:

| # | Criterio de `acceptance` | Test que lo cubre | Resultado |
|---|---|---|---|
| **A1** | "Un JSON con corchetes o llaves de mas al final se parsea quedandose con el primer valor" | `test_llm_agent_runner.py::TestLlmAgentRunnerTolerantParsing::test_a_json_with_extra_closing_brackets_is_parsed`<br>`test_llm_task_classifier.py::TestLlmTaskClassifierTolerantParsing::test_a_json_with_extra_closing_brackets_is_parsed` | ✅ |
| **A2** | "Un JSON con texto de mas detras tambien se parsea" | `test_llm_agent_runner.py::…::test_a_json_with_trailing_text_is_parsed`<br>`test_llm_task_classifier.py::…::test_a_json_with_trailing_text_is_parsed` | ✅ |
| **A3** | "Un JSON invalido de verdad sigue dando error (no se inventa nada)" | `test_llm_agent_runner.py::…::test_a_truncated_json_is_reported_without_writing` → `AgentRunError`<br>`test_llm_task_classifier.py::…::test_a_truncated_json_is_reported_without_inventing_tasks` → `ClassifierUnavailableError` | ✅ |
| **A4** | "Vale para los dos adaptadores: el del agente y el del clasificador" | `_first_json_value` en `llm_agent_runner.py` (L58-61, usado en L188) y en `llm_task_classifier.py` (L69-72, usado en L159) + las 8 pruebas de las dos clases `…TolerantParsing` | ✅ |
| **A5** | "Los tests fijan el payload real medido (la cola con `]}` de mas)" | `_measured_response()` / `_measured_content()` + `test_the_measured_tail_is_what_broke_json_loads` en **los dos** ficheros (reproduce `Extra data: line 9 column 3`) | ✅ |

## 5. Plan de tasks (no hay `tasks.md`; bugfix directo)

- [x] T1 — `LlmAgentRunner._parse`: quedarse con el primer valor JSON válido.
- [x] T2 — `LlmTaskClassifier._parse`: quedarse con el primer valor JSON válido
      (ayudante ya definido; cableado en esta sesión).
- [x] T3 — Tests en los dos ficheros: cola medida, texto detrás y JSON inválido.
- [x] T4 — `./init.sh` verde + `ruff` limpio + este informe.

## 6. Ficheros tocados

- `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py` (cableado)
- `tests/execution/test_infrastructure/test_llm_agent_runner.py` (4 tests)
- `tests/tasks/test_infrastructure/test_llm_task_classifier.py` (4 tests)
- `progress/current.md` (nota de reanudación)
- `progress/impl_parseo-json-tolerante.md` (este informe)

> `src/coetus/execution/infrastructure/adapters/llm_agent_runner.py` ya venía
> arreglado de la sesión anterior; no se ha vuelto a tocar.
