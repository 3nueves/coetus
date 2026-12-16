# Design — Feature #2 `clasificador-portable`

> Documenta los puntos donde la feature roza la frontera de `docs/architecture.md` y
> `docs/conventions.md`. No es ingeniería desde primeros principios.

## Alcance

Hacer configurable el `response_format` que manda `LlmTaskClassifier`, con `json_schema` por
defecto y el esquema de tareas incluido, sin tocar el puerto ni el resto del sistema.

**Dentro:** adaptador del clasificador, `Settings`, wiring en el Composition Root,
`.env.example`, una línea de `docs/tech_stack.md` y los tests de los cuatro modos.

**Fuera (feature 3 o nunca):** la calidad y el ruido del modelo, la elección de modelo, y los
otros dos hallazgos de afinidad (el grafo de relaciones y el doble conteo de la cobertura).

## Evidencia que motiva el diseño

`src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py` línea 67 manda
`"response_format": {"type": "json_object"}`. LM Studio (`http://127.0.0.1:1234/v1`) lo rechaza:

```
{"error":"'response_format.type' must be 'json_schema' or 'text'"}
```

Consecuencia: `POST /api/v1/tasks` devuelve `502` aunque el modelo funcione. Probado a mano
contra `google/gemma-4-e4b`:

| `response_format` enviado | Resultado |
|---|---|
| `{"type":"json_object"}` | **400** (rechazado) |
| `{"type":"json_schema","json_schema":{...}}` | OK, **11 s**, JSON limpio sin vallas |
| `{"type":"text"}` | OK, 24 s, JSON **con** vallas markdown |
| (sin el campo) | OK, 45 s, JSON con vallas |

`json_schema` no es solo el que funciona en local: es además el más rápido y el único que
garantiza el esquema. Por eso es el valor por defecto.

## Archivos que se modifican

| Archivo | Cambio |
|---|---|
| `src/coetus/config/settings.py` | Campo nuevo `llm_response_format: str = "json_schema"` |
| `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py` | Constantes del formato, esquema de tareas, validación en el constructor y payload según modo |
| `src/coetus/main.py` | Una línea: `response_format=settings.llm_response_format` al construir el adaptador |
| `.env.example` | Bloque del clasificador: `LLM_RESPONSE_FORMAT=json_schema` con los cuatro valores |
| `docs/tech_stack.md` | Una línea en el punto «SDKs de LLM» explicando por qué el formato es configurable |
| `tests/tasks/test_infrastructure/test_llm_task_classifier_response_format.py` | Nuevo: payload de cada modo, validación y `400` |
| `tests/tasks/test_infrastructure/test_llm_task_classifier_fences.py` | Nuevo: parseo con y sin vallas en los cuatro modos |
| `tests/config/__init__.py`, `tests/config/test_settings.py` | Nuevo: lectura de la variable, valor por defecto y `.env.example` |

**No se toca:** `domain/` de ningún módulo, `application/` (ni el puerto `TaskClassifier` ni
`ClassifiedTask`), `infrastructure/presentation/`, repositorios, migraciones ni `openapi.yaml`
(el contrato HTTP no cambia).

`main.py` es el único fichero fuera de la lista de alcance estricta, y es obligatorio: el
Composition Root es el único punto donde se leen los `Settings` y se construye el adaptador
(§ Composition Root de `docs/architecture.md`). Es una línea de wiring, sin lógica.

## Firmas nuevas

```python
# config/settings.py
llm_response_format: str = "json_schema"

# tasks/infrastructure/adapters/llm_task_classifier.py
VALID_RESPONSE_FORMATS = frozenset({"json_schema", "json_object", "text", "none"})
DEFAULT_RESPONSE_FORMAT = "json_schema"
RESPONSE_SCHEMA_NAME = "tareas_clasificadas"
TASKS_RESPONSE_SCHEMA: dict[str, object]

class LlmTaskClassifier(TaskClassifier):
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
        response_format: str = DEFAULT_RESPONSE_FORMAT,
        client: httpx.AsyncClient | None = None,
    ) -> None: ...

    def _response_format_payload(self) -> dict[str, object] | None:
        """Devuelve el campo response_format del payload según el modo configurado."""
```

`response_format` se añade **después** de `timeout_seconds` y antes de `client`, para no romper
el paso de `client` por palabra clave que ya usan los tests existentes.

## Payload por modo

| `LLM_RESPONSE_FORMAT` | Campo `response_format` del payload |
|---|---|
| `json_schema` (defecto) | `{"type": "json_schema", "json_schema": {"name": RESPONSE_SCHEMA_NAME, "schema": TASKS_RESPONSE_SCHEMA}}` |
| `json_object` | `{"type": "json_object"}` |
| `text` | *(el campo no se envía)* |
| `none` | *(el campo no se envía)* |

`_call` construye el payload base (`model`, `messages`, `temperature`) y añade el campo solo
cuando `_response_format_payload()` devuelve algo distinto de `None`.

## Esquema de tareas (`TASKS_RESPONSE_SCHEMA`)

Mismo contrato que ya parsea `_parse`: `titulo`, `perfil{hard, medium, soft}`, `criticidad`,
`confianza`. Los `enum` se derivan de las constantes de dominio existentes
(`VALID_ARCHETYPES` de `coetus.agents.domain.value_objects.archetype` y `VALID_CRITICITIES` de
`coetus.tasks.domain.value_objects.criticity`), ordenadas para que el payload sea determinista.

```python
TASKS_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "tareas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "titulo": {"type": "string"},
                    "perfil": {
                        "type": "object",
                        "properties": {
                            "hard": {"type": "string", "enum": sorted(VALID_ARCHETYPES)},
                            "medium": {"type": "string", "enum": sorted(VALID_ARCHETYPES)},
                            "soft": {"type": "string", "enum": sorted(VALID_ARCHETYPES)},
                        },
                        "required": ["hard", "medium", "soft"],
                    },
                    "criticidad": {"type": "string", "enum": sorted(VALID_CRITICITIES)},
                    "confianza": {"type": "number"},
                },
                "required": ["titulo", "perfil", "criticidad", "confianza"],
            },
        }
    },
    "required": ["tareas"],
}
```

Sin `additionalProperties: false` ni `strict: true`: el servidor local no garantiza soportarlos
y una respuesta con una clave extra no debe romper la clasificación.

## Puntos que rozan las reglas del repositorio

1. **Import cross-module en infrastructure.** El esquema importa `VALID_ARCHETYPES` de
   `agents.domain`. Es el mismo movimiento que ya hace
   `tasks/application/commands/classify_and_create_task.py` (línea 5); la alternativa sería
   duplicar la lista de ocho arquetipos en el adaptador, que es peor. No se importa
   `application/` ni `infrastructure/` de otro módulo, que es lo prohibido.
2. **El logger sigue viviendo en el adaptador.** No se añade logging nuevo; el `warning` de
   `classifier_call_failed` ya cubre el `400` (R12).
3. **`_strip_code_fence` no se toca.** Sigue siendo la red de seguridad de los modos `text` y
   `none`, que no llevan esquema y devuelven JSON con vallas (evidencia: 24 s y 45 s con vallas).
4. **Docstrings de una línea en español** en todo lo nuevo; sin `print()`, sin TODOs.

## Excepciones

| Situación | Excepción | HTTP |
|---|---|---|
| Formato de respuesta no admitido | `ValueError` en el constructor del adaptador | — (falla el arranque) |
| `400`/`500` del servidor del modelo | `ClassifierUnavailableError` (sin cambios) | `502` |

No se crea excepción nueva: `docs/conventions.md` nombra `InfrastructureException` como base de
infraestructura, pero esa clase **no existe en el código** (no hay
`shared/infrastructure/exceptions.py`) y crearla en el shared kernel queda fuera del alcance de
esta feature. Un `ValueError` con el valor rechazado y los cuatro admitidos es un fallo claro,
ocurre al construir el adaptador (arranque) y no llega nunca a HTTP, así que no necesita mapeo.

## Alternativas descartadas

1. **`Literal["json_schema", "json_object", "text", "none"]` en `Settings`.** Descartada: la
   validación ocurriría al importar el singleton `coetus.config.settings`, de modo que un typo
   en una variable del clasificador rompería cualquier proceso que importe la configuración
   (incluidos tests que no usan el modelo), con un volcado de pydantic como mensaje. Además el
   criterio de aceptación pide que la falla sea **al construir el adaptador**.
2. **Reintento automático con otro formato cuando el servidor devuelve `400`.** Descartada:
   esconde una configuración errónea, hace el comportamiento dependiente del proveedor en
   runtime y multiplica las llamadas al modelo (la evidencia mide 11 s con `json_schema` frente
   a 45 s sin el campo). El error debe verse, no compensarse.
3. **Reutilizar `ClassifierUnavailableError` para un formato no reconocido.** Descartada: el
   clasificador no está indisponible, la configuración está mal. Mapearía a `502` un error de
   arranque que no llega a HTTP y ensuciaría la causa en los logs.
4. **Enviar siempre `json_schema`, sin variable de entorno.** Descartada: ata el proyecto a
   LM Studio. OpenAI-compatible y otros servidores usan `json_object`, y algunos solo aceptan
   `text`; el objetivo de la feature es justamente ser portable.
5. **Esquema en un fichero JSON aparte leído en runtime.** Descartada: añade IO y una ruta
   configurable para una constante que es parte del contrato del adaptador; si el fichero falta,
   el clasificador deja de funcionar.

## Trazabilidad acceptance → requirements

| Criterio de aceptación de `feature_list.json` | Requirements |
|---|---|
| `LLM_RESPONSE_FORMAT` acepta los cuatro valores; otro valor falla al construir el adaptador | R1, R8, R9 |
| Por defecto `json_schema`, y el payload incluye el esquema de tareas | R2, R3 |
| Con `json_schema` el payload no lleva `json_object`, y viceversa | R4, R5, R6 |
| Con `text` y `none` el payload no lleva `response_format` | R7 |
| El parseo acepta JSON con o sin vallas en los cuatro modos | R10, R11 |
| Un `400` se traduce en `ClassifierUnavailableError` (`502`), nunca en un perfil inventado | R12, R13, R16 |
| Los tests cubren los cuatro modos con `httpx.MockTransport`, sin red | R1–R13 (ver `tasks.md`) |
| El resto del sistema no cambia | R14, R15 |

## Riesgos

- **Servidores que rechacen `json_schema`.** Mitigado por la variable: se cambia a `json_object`,
  `text` o `none` sin tocar código. El modo `none` degrada la garantía del esquema, no el parseo.
- **`json_schema` con `name` obligatorio.** Se envía `name` porque OpenAI lo exige; el esquema
  va anidado en `json_schema.schema`, que es la forma que ya se probó contra LM Studio.
- **Regresión silenciosa del parseo.** `_strip_code_fence` y `_parse` no se modifican; los tests
  de los cuatro modos con y sin vallas lo demuestran.
