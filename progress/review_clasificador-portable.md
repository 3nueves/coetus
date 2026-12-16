# Review — feature #2 `clasificador-portable` (segunda pasada)

**Veredicto:** APPROVED

> **Qué cambió respecto a la primera pasada.** La primera pasada terminó en
> `CHANGES_REQUESTED` por un único defecto bloqueante: con `LLM_API_KEY` vacía (el valor por
> defecto y el caso normal de LM Studio) el adaptador enviaba `Authorization: Bearer ` y `h11`
> rechazaba el valor antes de emitir la petición → `POST /api/v1/tasks` devolvía `502`.
> Los cuatro cambios que pedí están aplicados y **verificados por mí**:
>
> | Cambio pedido | Estado |
> |---|---|
> | 1. Omitir `Authorization` con clave vacía | [x] `llm_task_classifier.py:126` |
> | 2. `R18` en `requirements.md` + `acceptance` en `feature_list.json` + task en `tasks.md` | [x] R18, línea de acceptance (9 en la #2), T23 con `Cubre: R18` |
> | 3. Tests de R18: cabeceras con `MockTransport` **y** guard del camino real de `h11` | [x] 5 tests nuevos; el guard **falla de verdad** sin el arreglo (reproducido por mí) |
> | 4. Nota en `docs/tech_stack.md` | [x] `docs/tech_stack.md:56-61` |
>
> No se ha editado `src/`, `tests/`, `specs/` ni `feature_list.json`. No se ha hecho
> `git commit`. No se ha tocado `openapi.yaml`. No me he fiado de
> `progress/impl_clasificador-portable.md`: he reproducido el caso real.

## Comandos ejecutados (salida real)

| Comando | Resultado |
|---|---|
| `./init.sh` | `[OK] Tests Python pasan` → `148 passed, 1 warning in 0.55s`; `[OK] Entorno listo. Puedes empezar a trabajar.` (exit 0) |
| `pytest tests/ -q` | `148 passed in 0.53s` |
| `pytest tests/ -q --ignore=tests/config --deselect <3 ficheros nuevos del adaptador>` | `124 passed, 21 deselected` ⇒ **los 124 tests de la feature #1 siguen verdes** |
| `pytest tests/config <3 ficheros del adaptador> -q` | `24 passed` ⇒ 124 + 24 = 148, sin borrados ni renombrados |
| `ruff check src tests alembic` | `All checks passed!` |
| `.venv/bin/python scripts/export_openapi.py` + `git status --short openapi.yaml` | md5 `37f4cb4a54e7a24afc5b7614152f4636` **idéntico** antes y después y `git status` vacío ⇒ **contrato HTTP sin cambios** |
| `alembic upgrade head` (SQLite) + `alembic check` | exit 0; `No new upgrade operations detected.` |
| `h11.Connection(h11.CLIENT).send(...)` + **servidor loopback en `127.0.0.1` efímero con transporte real** | el caso real ahora funciona (ver *Verificación del arreglo*) |
| Simulación en memoria del defecto reintroducido sobre el fichero de test real | el guard se pone rojo (ver *¿El guard tiene dientes?*) |
| `grep` de `print(`/`TODO`/`FIXME`/`XXX` en `src tests alembic` | sin resultados (salvo el literal de detección de `test_layer_dependencies.py:62`) |

## Trazabilidad requirements ↔ tests

Tests abiertos y leídos; el aserto comprueba lo que dice el `R<n>`.

- R1: [x] `tests/config/test_settings.py::TestLlmResponseFormat::test_reads_the_response_format_from_the_environment` (`monkeypatch.setenv("LLM_RESPONSE_FORMAT","json_object")` → `Settings(_env_file=None).llm_response_format == "json_object"`). **Ver hallazgo 1**: el cableado `main.py:46` no tiene test.
- R2: [x] `...::test_defaults_to_json_schema_without_the_variable` (`delenv` → `"json_schema"`) + `.../test_llm_task_classifier_response_format.py::TestResponseFormatPayload::test_default_format_is_json_schema`
- R3: [x] `...::test_json_schema_sends_the_tasks_schema` (`type == "json_schema"`, `json_schema.name == RESPONSE_SCHEMA_NAME`, `titulo`, `set(perfil.properties) == {hard, medium, soft}`, `criticidad`, `confianza`) + `...::test_json_schema_enumerates_the_domain_values` (los `enum` salen de `VALID_ARCHETYPES`/`VALID_CRITICITIES`)
- R4: [x] `...::test_json_schema_sends_the_tasks_schema`, aserto `"json_object" not in json.dumps(response_format)`
- R5: [x] `...::test_json_object_sends_the_plain_format`, aserto `payloads[0]["response_format"] == {"type": "json_object"}`
- R6: [x] `...::test_json_object_sends_the_plain_format`, aserto `"json_schema" not in json.dumps(payloads[0])` (payload completo)
- R7: [x] `...::test_text_and_none_do_not_send_the_field[text]` y `[none]`, aserto `"response_format" not in payloads[0]`
- R8: [x] `...::test_unknown_format_fails_when_building_the_classifier` (`pytest.raises(ValueError)`, `"yaml" in message` y los cuatro admitidos en el mensaje)
- R9: [x] `...::test_unknown_format_fails_when_building_the_classifier`, aserto `calls == []`
- R10: [x] `.../test_llm_task_classifier_fences.py::TestResponseFences::test_fenced_and_plain_json_are_parsed_the_same[json_schema|json_object|text|none]`
- R11: [x] `...::test_plain_json_is_parsed_in_every_mode[json_schema|json_object|text|none]` + `...::test_fenced_and_plain_json_are_parsed_the_same` (aserto `plain == fenced`)
- R12: [x] `.../test_llm_task_classifier_response_format.py::TestResponseFormatPayload::test_http_400_is_reported_without_returning_tasks` (cuerpo real de LM Studio) y `.../test_llm_task_classifier.py::TestLlmTaskClassifier::test_http_error_is_reported_as_classifier_unavailable` (500) y `::test_timeout_is_reported_as_classifier_unavailable`
- R13: [x] `...::test_http_400_is_reported_without_returning_tasks`, aserto `classified is None`
- R14: [x] `tests/tasks/test_infrastructure/test_llm_task_classifier.py` (9 tests, **sin cambios**) + `tests/tasks/test_use_cases/` (5 ficheros). El puerto no se ha tocado (ver *Alcance*)
- R15: [x] `tests/tasks/test_presentation/test_tasks_routes.py`, `tests/agents/test_presentation/test_agents_routes.py`, `tests/teams/test_presentation/test_teams_routes.py` (los 6 endpoints del requisito) + refuerzo objetivo: `openapi.yaml` se regenera **byte a byte idéntico**
- R16: [x] `tests/tasks/test_presentation/test_tasks_routes.py::TestCreateTaskEndpoint::test_returns_502_when_the_classifier_is_unavailable` (aserto `status_code == 502`, sin cambios)
- R17: [x] `tests/config/test_settings.py::TestLlmResponseFormat::test_env_example_declares_json_schema` + verificado a mano: `.env.example:48`
- R18: [x] **nuevo** — `tests/tasks/test_infrastructure/test_llm_task_classifier_authorization.py`:
  - `TestAuthorizationHeader::test_omits_the_header_without_api_key` (`api_key=""` → `"authorization" not in requests[0].headers`)
  - `TestAuthorizationHeader::test_sends_the_bearer_header_with_api_key` (`api_key="sk-abc"` → `requests[0].headers["authorization"] == "Bearer sk-abc"`)
  - `TestH11Guard::test_the_request_without_api_key_is_a_valid_h11_message` (la petición real que construye el adaptador sin clave es un mensaje `h11` válido)
  - `TestH11Guard::test_the_request_with_api_key_is_a_valid_h11_message`
  - `TestH11Guard::test_h11_rejects_a_bearer_header_without_key` (control negativo: `h11` **sí** rechaza `Bearer `)

**Ningún `R1`…`R18` queda sin test.** El mapa de `progress/impl_clasificador-portable.md` es correcto: los 24 node-ids nuevos existen con esos nombres exactos.

## Tasks completas

Las 23 tasks de `specs/clasificador-portable/tasks.md` están `[x]` y el trabajo existe (verificado fichero a fichero):

- T1–T9: [x] — `settings.py:20`, `.env.example:47-48`, `llm_task_classifier.py:16-46` (constantes + esquema), `:71-90` (parámetro + `ValueError`), `:99-111` (`_response_format_payload`), `:113-133` (payload + cabecera), `main.py:46`, `docs/tech_stack.md:54-61`. `_strip_code_fence` y `_parse` **sin cambios**
- T10–T18: [x] — `tests/config/` (3 tests) y los dos ficheros del adaptador (16 node-ids), con `httpx.MockTransport`
- T19–T21: [x] — confirmado por conteo: `124 passed` al deseleccionar los 24 nuevos
- T22: [x] — `./init.sh` en verde (148) y mapa `R<n> → test` en el informe
- T23: [x] — (ronda del reviewer) cabecera omitida sin clave, `R18` en `requirements.md` + `feature_list.json` + `tasks.md` (con `Cubre: R18`), 5 tests nuevos y la nota en `docs/tech_stack.md`. La task está en una sección propia «Cambios requeridos por el reviewer», que es correcta

`feature_list.json` mantiene la #2 en `in_progress` (la marca `done` es del leader) y añade la línea
de acceptance de R18 (la #2 pasa de 8 a 9 criterios). La #1 sigue `done`.

## Checkpoints

- C1: [x] — `pytest tests/ -q` → `148 passed`, 0 fallos
- C2: [x] — `./init.sh` → `[OK] Entorno listo` (exit 0)
- C3: [x] — sin `print()` de debug en `src`/`tests`/`alembic` (solo el literal de detección de `tests/layout/test_layer_dependencies.py:62`)
- C4: [x] — sin `TODO`/`FIXME`/`XXX` en `src tests`
- C5: [x] — sin `.db`/`.sqlite`/`.log`/`.tmp`/`.bak`; borré el `.rev2.db` de mi verificación de Alembic. `git status` solo muestra los ficheros de la feature (+ `docs/architecture.md`, ver hallazgo 2)
- C6: [x] — cero imports de `.infrastructure`/`.application` desde `domain/` (grep + `tests/layout/test_layer_dependencies.py`); esta feature no toca ningún `domain/`
- C7: [x] — `grep -rn "infrastructure" src/coetus/*/application/` sin resultados
- C8: [x] — `teams` sigue usando `AgentCatalog`/`TaskReader` + adaptadores; sin imports cross-module nuevos (y `docs/architecture.md` ahora documenta el vocabulario de dominio compartido)
- C9: [x] — N/A: no se añaden entidades ni VOs
- C10: [x] — N/A: no se añaden excepciones de dominio (el `ValueError` es de configuración, documentado en `design.md` §Excepciones)
- C11: [x] — N/A: no se añaden DTOs
- C12: [x] — N/A: no se añaden commands ni queries
- C13: [x] — N/A: no se añaden repositorios
- C14: [x] — nombres conformes a `conventions.md`; nada nuevo que renombrar
- C15: [x] — N/A: sin DTOs nuevos
- C16: [x] — N/A: sin handlers de eventos nuevos
- C17: [x] — el logging sigue con `get_logger(__name__)` (`llm_task_classifier.py:13`); cero `logging.getLogger`/`structlog.get_logger` directos
- C18: [x] — grep de `logging`/`structlog` en `domain/` y `application/`: sin resultados
- C19: [x] — R1…R18 con al menos un test concreto (ver arriba)
- C20: [x] — 23/23 tasks en `[x]`
- C21: [x] — mapa `R<n> → test` documentado en `progress/impl_clasificador-portable.md` y verificado como correcto (los 24 node-ids nuevos coinciden)
- C22: [x] — N/A: no se añaden modelos ni columnas
- C23: [x] — `alembic upgrade head` exit 0 y `alembic check` → `No new upgrade operations detected.`
- C24: [x] — **`openapi.yaml` no cambia**: exportador ejecutado por mí, `git status --short openapi.yaml` **vacío** y md5 idéntico

## Verificación del arreglo (defecto de la primera pasada)

**El código** (`llm_task_classifier.py:126`):

```python
headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
```

**Caso real, extremo a extremo, con el transporte de verdad** (`h11`/`httpcore`, servidor
`asyncio` en `127.0.0.1` efímero, sin red externa, sin `MockTransport`):

```
== D) caso real (loopback http://127.0.0.1:52162/v1, sin red externa), transporte REAL ==
   api_key=''        -> OK, 1 tarea(s): Registro
   api_key='sk-abc'  -> OK, 1 tarea(s): Registro
```

Antes del arreglo, esa misma prueba daba
`ClassifierUnavailableError: Illegal header value b'Bearer '` con `api_key=""` (lo reproduje en la
primera pasada). Ahora pasa: **el defecto está arreglado de verdad, no solo enmascarado**, y con
clave se sigue enviando `Authorization: Bearer sk-abc`.

## ¿El guard de `h11` tiene dientes?

Era el requisito explícito: un test que recorra el camino real, porque `MockTransport` no valida
cabeceras. Comprobado **simulando la regresión en memoria** (parcheando `AsyncClient.post` para que
vuelva a mandar `Bearer <clave>`, sin editar ningún fichero del repositorio) y ejecutando el
predicado del guard tal cual está en el fichero de test:

```
== B) ¿el guard caza la regresión? (simulado en memoria, sin tocar ficheros) ==
   api_key='' | arreglo presente     | test_omits=True  guard_h11=True  cabecera=None      -> PASA
   api_key='' | defecto reintroducido | test_omits=False guard_h11=False cabecera='Bearer ' -> FALLA
== C) con clave, el arreglo no cambia nada ==
   api_key='sk-abc' | cabecera='Bearer sk-abc' guard_h11=True -> PASA
```

Y el control negativo dentro del propio test (`test_h11_rejects_a_bearer_header_without_key`)
demuestra que el predicado devuelve `False` para `Bearer `:

```
_h11_accepts('Bearer ')      -> False   (debe ser False)
_h11_accepts('Bearer sk-abc') -> True    (debe ser True)
```

Conclusión: si alguien revierte el arreglo, **se ponen rojos dos tests** (el de cabeceras y el
guard). El hueco de la primera pasada está cerrado.

## Sin regresión: alcance respetado

Ventana de trabajo de esta ronda: `00:31:13`–`00:32:26`. Ficheros tocados en ella:

| Fichero (mtime) | ¿Pedido? |
|---|---|
| `docs/architecture.md` (00:31:13) | **no** — ver hallazgo 2 |
| `specs/clasificador-portable/requirements.md` (00:31:26) | sí (R18) |
| `feature_list.json` (00:31:28) | sí (acceptance de R18) |
| `specs/clasificador-portable/tasks.md` (00:31:30) | sí (T23) |
| `docs/tech_stack.md` (00:31:34) | sí |
| `tests/tasks/test_infrastructure/test_llm_task_classifier_authorization.py` (00:31:50) | sí (nuevo) |
| `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py` (00:31:56) | sí (una línea) |

**Ningún** fichero de `domain/`, de `application/` (incluido el puerto `TaskClassifier`) ni de
`infrastructure/presentation/` tiene mtime en esa ventana (`find src/coetus/*/domain src/coetus/*/application
src/coetus/*/infrastructure/presentation -newermt "00:28"` → sin resultados). Los ficheros de la
feature #1 conservan su mtime de `00:12:45`. Refuerzo independiente: `openapi.yaml` se regenera
idéntico, así que `routes.py`/`schemas.py` no han cambiado.

## Ningún test sale a la red

- El fichero nuevo usa `httpx.AsyncClient(transport=httpx.MockTransport(handler))` (`:35-36`) para
  construir la petición y **solo** valida esa petición ya construida con
  `h11.Connection(h11.CLIENT).send(h11.Request(...))` (`:48-62`). `h11` es «bring-your-own-I/O»: no
  abre sockets, no resuelve DNS y no envía nada.
- `grep -rn "import requests|import aiohttp|urlopen|socket\." tests/` → sin resultados.
- Las URLs de prueba son `https://api.test/v1`. El único loopback lo levanté yo, fuera de la
  suite, para la verificación manual.

## Cambios requeridos

Ninguno.

## Hallazgos (no bloquean)

1. **`R1`: el cableado `main.py:46` sigue sin test.** Nada se pone rojo si alguien borra
   `response_format=settings.llm_response_format`. No lo cuento como fallo: `tasks.md` T8 pide el
   cableado sin test, `design.md:56-58` lo describe como wiring sin lógica y el repositorio **no
   tiene ningún test de arranque** (`grep -rn create_app tests/` → sin resultados), así que
   exigirlo sería ampliar el alcance aprobado. Si el leader quiere cerrarlo: un test de
   `create_app()` que asierte `app.state.task_classifier._response_format == settings.llm_response_format`.
2. **`docs/architecture.md` está modificado y no lo pidió esta feature.** El diff añade una
   sección «Vocabulario de dominio compartido» que legitima que el `domain/` de un módulo importe
   el `domain/` de otro (y ajusta la tabla de capas). Resuelve la observación 1 de la review de la
   #1 y **no rompe nada** (docs, sin efecto en el código ni en el contrato), pero aparece en
   `git status` fuera del alcance de la #2. El implementador afirma que no lo tocó y el mtime
   (`00:31:13`) es anterior a su primer fichero de esta ronda (`00:31:26`); no puedo determinar el
   autor. Lo reporto para que el leader decida si lo quiere en el commit de la feature o aparte.
   Si es deliberado, conviene citarlo también en `progress/impl_clasificador-portable.md`.
3. **El test importa `h11` directamente y `h11` no está en `requirements.txt`.** `h11==0.16.0`
   entra como dependencia transitiva de `httpx` (`httpcore>=1.0.9` → `h11>=0.16`). Hoy funciona y
   un cambio de backend daría `ImportError` (fallo ruidoso, no un falso verde), pero para un guard
   que debe durar conviene declararlo explícitamente en `requirements.txt` como dependencia de
   desarrollo.
4. **`R4` se comprueba sobre el campo, no sobre el payload entero** (`"json_object" not in
   json.dumps(response_format)`), mientras `R6` sí usa el payload completo. Es suficiente (solo hay
   una clave `response_format`), pero unificar el criterio sería más consistente.
5. **`R14` se cumple en la letra.** El puerto `TaskClassifier` y su contrato de errores siguen
   intactos y el fallo de configuración salía como `ClassifierUnavailableError`, que es el
   contrato documentado; aun así el comportamiento era inaceptable. Es la lección de la primera
   pasada: «tiene test» no equivale a «funciona», y por eso el guard de `h11` importa.
6. **`git commit` `58e04fa`.** En la primera pasada señalé que el informe decía «no se ha hecho
   `git commit`» mientras el árbol contenía ese commit con toda la feature. El implementador lo
   ha aclarado (no lo hizo él; solo usó comandos de git de lectura) y el informe queda corregido.
   Lo doy por cerrado; sigue sin haber commit de esta ronda.
7. **C14/C15/C16/C9-C13 son N/A**, no `[x]` por mérito propio: esta feature no añade entidades,
   DTOs, commands, repositorios ni handlers. Los marco `[x]` porque no hay nada que incumplan.
