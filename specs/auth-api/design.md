# Design — Feature #12 `auth-api`

> Feature pequeña y de transporte: **una dependencia de FastAPI**, un ajuste nuevo y los tests. No
> toca el dominio, no toca la aplicación, no toca la base de datos. Lo único que hay que decidir bien
> es **dónde** vive la comprobación y **qué endpoints** entran.
>
> Regla de oro: **todo lo nuevo es opcional en tiempo de ejecución**. Con `API_KEY` sin configurar, la
> API responde exactamente como hoy; el único cambio observable del contrato HTTP es la cabecera nueva
> documentada en las operaciones que mutan (R18).

## 1. El problema, en una frase

`create_app()` monta los routers y sirve `POST /api/v1/...` a quien pregunte. Un `POST
/api/v1/executions` escribe ficheros en el disco del usuario y llama al modelo (dinero). El puerto es
hoy `localhost:8089`, pero la feature existe justo para poder dejarlo corriendo sin miedo. Falta la
pieza: **un filtro en la puerta**.

## 2. Qué endpoints entran, exactamente

La regla: **todos los `POST` bajo `/api/v1/`**. Ocho operaciones, en cinco ficheros de rutas.

| Método | Ruta | Fichero | Por qué entra |
|---|---|---|---|
| `POST` | `/api/v1/agents` | `agents/infrastructure/presentation/routes.py` | Escribe en la BD |
| `POST` | `/api/v1/tasks` | `tasks/infrastructure/presentation/routes.py` | Escribe en la BD **y gasta tokens** (clasificador) |
| `POST` | `/api/v1/teams/compose` | `teams/infrastructure/presentation/routes.py` | Escribe en la BD |
| `POST` | `/api/v1/contracts` | `execution/infrastructure/presentation/routes.py` | Escribe en la BD |
| `POST` | `/api/v1/contracts/draft` | `execution/infrastructure/presentation/routes.py` | No persiste, pero **gasta tokens** (redactor) |
| `POST` | `/api/v1/contracts/{contract_id}/units/{unit_id}/artifacts` | `execution/infrastructure/presentation/routes.py` | Muta el contrato |
| `POST` | `/api/v1/contracts/{contract_id}/units/{unit_id}/deliver` | `execution/infrastructure/presentation/routes.py` | Muta el contrato |
| `POST` | `/api/v1/executions` | `execution/infrastructure/presentation/routes_executions.py` | **Escribe en disco y gasta dinero** |

**Quedan fuera** (y hay un test que lo fija, R7 y R8):

- Todos los `GET`: `/api/v1/agents`, `/api/v1/tasks`, `/api/v1/tasks/{task_id}`,
  `/api/v1/contracts/{contract_id}`, `/api/v1/contracts/{contract_id}/units`,
  `/api/v1/executions/{execution_id}`. Son lecturas: el uso local (mirar el tablero, consultar una
  ejecución) sigue sin fricción.
- `/healthz` y `/`: los sondea Docker y un monitor. Pedirles una clave rompería el arranque sin
  proteger nada.
- Cualquier `GET` futuro: la regla es «mutar ⇒ clave», no «todo ⇒ clave».

El criterio es **el método**, no la lista: `POST` = muta. Si mañana aparece un `PUT` o un `DELETE`
habrá que decidirlo entonces; no se inventa hoy una lista de excepciones que nadie ha pedido.

## 3. El ajuste: `API_KEY`

```python
# src/coetus/config/settings.py — bloque «app», junto a cors_origins
    app_base_url: str = "http://localhost:8089"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:3000"]
    api_key: str = ""                      # NUEVO
```

`pydantic-settings` mapea el campo `api_key` a la variable `API_KEY` (case-insensitive) y el fichero
`.env` la puede sobrescribir. **Por defecto vacía**: sin clave, la API es la de hoy (R2, R3).

```bash
# .env.example — bloque nuevo, después del bloque de CORS
# ============================================================
# Autenticación de la API (endpoints que mutan)
# ============================================================
# Clave que exigen los endpoints que MUTAN (los POST de /api/v1/...): sin ella
# (o con una incorrecta) responden 401. Las lecturas (GET) siguen abiertas.
#
# VACÍA = sin clave: la API funciona como siempre. Es el uso local de hoy.
# Rellénala antes de dejar la API corriendo en un puerto alcanzable por otros:
# sin clave, cualquiera que llegue al puerto puede crear contratos, lanzar
# ejecuciones que escriben en tu disco y gastar tu dinero en el modelo.
API_KEY=
```

El texto del porqué es parte del requisito (R5), no decoración: quien lea `.env.example` tiene que
entender **qué se juega** si lo deja vacío.

## 4. La dependencia

Fichero nuevo, en el kernel compartido y en su capa de presentación:

```bash
src/coetus/shared/infrastructure/presentation/__init__.py      # NUEVO
src/coetus/shared/infrastructure/presentation/api_key.py       # NUEVO
```

Es el mismo sitio donde ya viven `database.py`, `event_bus.py`, `logger.py` y `llm_json.py`: wiring
técnico que no es de ningún módulo. Y `infrastructure/presentation/` replica la estructura que todos
los módulos ya usan (`{modulo}/infrastructure/presentation/`).

```python
# src/coetus/shared/infrastructure/presentation/api_key.py
"""Comprobación de la clave de API de los endpoints que mutan."""
import secrets
from typing import Annotated

from fastapi import Header, HTTPException, Request, status

API_KEY_HEADER = "X-API-Key"
API_KEY_INVALID_DETAIL = "falta la cabecera X-API-Key o su valor no es correcto"


def api_key_configured(configured: str) -> bool:
    """Indica si hay una clave configurada (no vacía ni solo espacios)."""
    return bool(configured.strip())


def api_key_matches(provided: str | None, configured: str) -> bool:
    """Compara la clave recibida con la configurada en tiempo constante."""
    if provided is None:
        return False
    return secrets.compare_digest(provided.encode("utf-8"), configured.encode("utf-8"))


async def require_api_key(
    request: Request,
    x_api_key: Annotated[str | None, Header(alias=API_KEY_HEADER)] = None,
) -> None:
    """Exige la cabecera X-API-Key cuando hay una clave configurada."""
    configured: str = getattr(request.app.state, "api_key", "")
    if not api_key_configured(configured):
        return
    if not api_key_matches(x_api_key, configured):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=API_KEY_INVALID_DETAIL,
        )
```

Decisiones que van dentro de ese fichero:

1. **`secrets.compare_digest`, no `==`** (R13). Un `==` corta en el primer byte distinto: el tiempo de
   respuesta filtra cuántos caracteres ha acertado quien prueba. `compare_digest` compara en tiempo
   constante y no cuesta nada. Hay un test que lo fija (parchea `secrets.compare_digest` y comprueba
   que se llama).
2. **Comparar en bytes UTF-8** (R14). `compare_digest` con `str` **solo acepta ASCII**: una clave con
   una `ñ` lanzaría `TypeError` y el cliente vería un 500. Codificar antes lo cierra.
3. **El ajuste se lee del `app.state`, no del singleton `settings`** (R15). El composition root lo
   escribe una vez (`app.state.api_key = settings.api_key`), como `app.state.confidence_threshold`.
   Así la comprobación es una función del request, y los tests pueden cambiarla sin tocar el entorno.
   El `getattr(..., "")` es la red de seguridad: una app que no declare el ajuste se comporta como
   hoy (sin clave).
4. **El mensaje del 401 es el mismo para ausente y para incorrecta** (R11) y nombra la cabecera. No se
   distingue el caso: quien prueba claves no necesita saber si ha acertado el nombre de la cabecera.
5. **La clave se compara tal cual** (sin `strip`). El `strip()` solo decide **si hay** clave
   configurada (una `API_KEY` de espacios es «sin clave»). Una vez configurada, la comparación es
   literal.

`api_key_configured` y `api_key_matches` son funciones puras y sincrónicas: se prueban sin levantar
una app. La dependencia es la única pieza que habla HTTP.

## 5. El registro: dónde se engancha

Cada decorador `POST` declara la dependencia. Ocho líneas, una por endpoint:

```python
# en los cinco ficheros de rutas
from coetus.shared.infrastructure.presentation.api_key import require_api_key

@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_api_key)])
async def register_agent(...) -> AgentResponse:
    ...
```

Y en el composition root, el ajuste entra en `app.state`:

```python
# src/coetus/main.py — junto a app.state.confidence_threshold
    app.state.api_key = settings.api_key
```

**Por qué por endpoint y no en `main.py` a nivel de router.** `app.include_router(router,
dependencies=[...])` aplica la dependencia a **todas** las rutas del router, incluidas las lecturas:
`GET /api/v1/tasks` empezaría a pedir clave y el requisito de que las lecturas sigan abiertas (R7) se
rompería. Declararla en el decorador es la única forma con la API de FastAPI de exigirla **solo** en
los `POST`, y además deja la decisión **visible donde se lee**: al lado del `@router.post` se ve que
ese endpoint está protegido.

**Por qué la comprobación corre antes del cuerpo.** La dependencia es un sub-dependiente de la ruta y
FastAPI resuelve los sub-dependientes antes de validar los parámetros del endpoint, así que un `POST`
sin clave con un cuerpo inválido responde **401**, no 422, y el caso de uso **no se ejecuta** (R12).
Hay un test que lo fija contando llamadas a un caso de uso falso.

## 6. El contrato HTTP y `openapi.yaml`

- **Para quien manda la clave, nada cambia** (R17): mismas rutas, mismos métodos, mismos campos,
  mismos códigos de éxito. `tests/layout/test_http_contract.py` sigue verde **sin tocarlo**, igual que
  los tests de presentación de los cinco módulos.
- **Lo único nuevo es la cabecera documentada.** Al declarar `Header(alias="X-API-Key")`, FastAPI añade
  el parámetro `X-API-Key` (opcional) a las ocho operaciones `POST` del esquema. Es honesto: el cliente
  ve en la documentación qué tiene que mandar. `openapi.yaml` se **regenera** con
  `python scripts/export_openapi.py` y queda **idempotente** (R18): una segunda generación seguida no
  cambia el fichero. Un test de layout (`tests/layout/test_openapi.py`) fija esa equivalencia
  (el `openapi.yaml` del repo == el que genera la app), así que «idempotente» deja de ser una promesa y
  pasa a ser algo que la suite comprueba.
- **No hay migración** (R19): no se persiste nada nuevo. `alembic check` sale 0 y `alembic/versions/`
  no gana ningún fichero.

## 7. Capas y pureza

| Capa | Qué cambia |
|---|---|
| `config/` | El ajuste `api_key` |
| `shared/infrastructure/presentation/` | La dependencia (nueva) |
| `{modulo}/infrastructure/presentation/` | El `dependencies=[...]` de cada `POST` |
| `main.py` (composition root) | `app.state.api_key` |
| `domain/` y `application/` | **Nada** (R16) |

La clave de API es un asunto de **transporte**: quién puede hablar con el puerto, no qué se puede
hacer con los datos. Por eso vive en presentación y no en un caso de uso ni en una entidad
(`docs/architecture.md`, principio 1: el dominio no sabe que existe FastAPI). Un test de layout
comprueba que ninguna capa `domain/` ni `application/` de ningún módulo menciona `api_key` ni
`X-API-Key`.

## 8. Tests (por fichero)

| Fichero | Qué fija | Requirements |
|---|---|---|
| `tests/config/test_settings.py` (**ampliar**) | `API_KEY` se lee del entorno; su valor por defecto es la cadena vacía; `.env.example` la documenta | R1, R2, R5 |
| `tests/shared/test_infrastructure/test_api_key.py` (**nuevo**) | Las dos funciones puras: qué es «configurada», coincidencia exacta, ausencia, clave distinta, comparación en tiempo constante (`secrets.compare_digest`), clave no ASCII sin excepción, y comparación literal (sin recortar espacios) | R3, R4, R9, R10, R13, R14 |
| `tests/shared/test_presentation/test_api_key_routes.py` (**nuevo**) | Los tres casos de punta a punta contra la app real, con casos de uso falsos: sin clave todo funciona; con clave, sin cabecera → 401; con la cabecera correcta → 201/202; las lecturas y `/healthz` y `/` siguen abiertas; **todos** los `POST` de `/api/v1/` rechazan la petición sin clave; el 401 nombra la cabecera y es idéntico con y sin ella; un `POST` rechazado **no ejecuta** el caso de uso | R3, R4, R6, R7, R8, R9, R10, R11, R12, R20, R21, R22 |
| `tests/layout/test_api_key_scope.py` (**nuevo**) | La comprobación vive en `shared/infrastructure/presentation/` y su módulo importa `fastapi`; ninguna capa `domain/` ni `application/` menciona la clave ni la cabecera | R15, R16 |
| `tests/layout/test_openapi.py` (**nuevo**) | `openapi.yaml` es exactamente el esquema que genera la app: regenerarlo no cambia nada (idempotencia) | R18 |
| `tests/layout/test_http_contract.py` y los `test_presentation/` de los cinco módulos (**sin cambios**) | El contrato HTTP existente sigue congelado y los endpoints siguen respondiendo igual | R17, R22 |
| `tests/conftest.py` (**ampliar**: un fixture `autouse`) | La suite corre **sin clave configurada**: un `.env` con `API_KEY` en la máquina de quien desarrolla no puede tumbar los tests existentes | R22 |

El fixture de `tests/conftest.py` fija `app.state.api_key = ""` para cada test (con import perezoso de
`coetus.main` dentro del fixture, para no adelantarse a `pytest_configure`). Los tests de la clave
configurada lo sobrescriben dentro del propio test.

## 9. Trazabilidad con los criterios de aceptación de `feature_list.json`

| Criterio de aceptación | Requirements |
|---|---|
| Con `API_KEY` configurada, los endpoints que mutan (POST) exigen la cabecera `X-API-Key` y devuelven 401 sin ella o con una incorrecta | R1, R4, R6, R9, R10, R11, R13, R14, R20 |
| Las lecturas (GET) siguen abiertas | R7, R8, R21 |
| Sin `API_KEY` configurada (uso local) la API funciona como hoy | R2, R3, R12, R20, R22 |
| La comprobación vive en la capa de presentación, no en el dominio | R15, R16 |
| Hay tests de los tres casos y el contrato HTTP existente no cambia | R17, R18, R19, R20, R21, R22 |

## 10. Alternativas descartadas

1. **Un middleware (`BaseHTTPMiddleware`) que filtre por método.** Descartada: no es una dependencia de
   FastAPI (lo pide el encargo), la cabecera no aparecería en el esquema OpenAPI, el 401 habría que
   construirlo a mano y la decisión de qué endpoints mutan viviría lejos de los routers. Además un
   middleware se ejecuta antes de resolver las dependencias, así que tocaría reimplementar el mapeo de
   errores.
2. **`app.include_router(router, dependencies=[Depends(require_api_key)])`.** Descartada: se aplica a
   **todas** las rutas del router, incluidas las lecturas, y rompería R7 (`GET /api/v1/tasks` pediría
   clave). Es la opción que menos código tiene y por eso se documenta aquí: es la trampa evidente.
3. **Comprobar la clave en cada caso de uso, o en el dominio.** Descartada: es transporte, no negocio.
   El dominio no sabe que existe HTTP (`architecture.md`, principio 1) y los casos de uso tendrían que
   conocer la configuración de la API, que es exactamente lo que la capa de presentación existe para
   evitar.
4. **Comparar con `==`.** Descartada: filtra la clave por tiempo de respuesta. `secrets.compare_digest`
   es la forma correcta, es de la biblioteca estándar y no añade dependencias. Es un detalle pequeño y
   es la diferencia entre hacerlo y hacerlo bien.
5. **Responder `403` en vez de `401`.** Descartada: `403` significa «te conozco y no puedes»; aquí no
   hay identidad, hay una puerta cerrada. El encargo y el criterio de aceptación piden `401`.
6. **Leer la cabecera con `request.headers.get("X-API-Key")` sin declararla** (para que `openapi.yaml`
   no cambie). Descartada: la cabecera quedaría **invisible** en la documentación, que es justo lo que
   un cliente necesita saber. El cambio de `openapi.yaml` es un parámetro nuevo y opcional en ocho
   operaciones, y queda cubierto por un test de idempotencia (R18).
7. **Un flag `AUTH_ENABLED` aparte de `API_KEY`.** Descartada: dos ajustes para una sola decisión, con
   cuatro combinaciones y una de ellas incoherente (activado y sin clave). La clave vacía ya significa
   «sin clave» y no rompe nada (R3).
8. **Una lista configurable de rutas exentas.** Descartada (YAGNI): la regla «todo `POST` bajo
   `/api/v1/`» es la que pide el encargo, es la que se puede explicar en una frase y se puede relajar
   cuando haga falta. Una lista de excepciones sin necesidad es una lista de agujeros.
9. **Guardar el hash de la clave (bcrypt/argon2) en vez de la clave.** Descartada: aquí no se almacena
   la contraseña de un usuario, se compara una clave compartida que viene del entorno. El hash añadiría
   una dependencia y una complicación de configuración (¿cómo se genera?) sin ganancia: la comparación
   en tiempo constante ya cierra el canal de tiempo.
10. **Un `401` distinto para «falta la cabecera» y para «clave incorrecta».** Descartada: no aporta
    nada a quien tiene la clave y da una pista de más a quien la prueba. Un solo mensaje que nombra la
    cabecera (R11).

## 11. Riesgos y notas para el implementer

1. **`secrets.compare_digest` con `str` solo acepta ASCII.** Codifica las dos claves a UTF-8 antes de
   comparar o una clave con una `ñ` será un `TypeError` → 500. Hay un test que lo fija (R14).
2. **No pongas la dependencia en un `GET` ni a nivel de router.** Si un test existente de
   presentación se pone rojo pidiendo clave, has enganchado la dependencia donde no toca; quítala de
   ahí, **no** añadas la cabecera al test.
3. **El `dependencies=[...]` del decorador corre antes de validar el cuerpo.** Un `POST` sin clave y
   con un cuerpo inválido da **401**, no 422. Es lo que se quiere (R12) y hay un test que lo fija: no
   lo «arregles».
4. **El ajuste entra por `app.state.api_key`**, escrito una sola vez en `main.py`. No importes el
   singleton `settings` desde la dependencia: rompería el patrón del composition root y haría los tests
   dependientes del entorno.
5. **La suite corre sin clave.** El fixture `autouse` de `tests/conftest.py` es lo que garantiza que un
   `.env` con `API_KEY` en la máquina de quien desarrolla no tumbe los tests existentes (R22). No lo
   borres para «simplificar».
6. **`openapi.yaml` se regenera, no se edita a mano**, y se comprueba la idempotencia (R18). El test
   `tests/layout/test_openapi.py` compara el fichero del repo con el que genera la app: si falla, es que
   falta regenerarlo.
7. **`alembic check` = 0 y ninguna migración nueva** (R19). Si `alembic check` se queja, es que algo se
   ha tocado en `persistence/models.py`: esta feature no lo necesita.
8. **Una sola línea en `docs/architecture.md`**: el fichero nuevo en el árbol del Shared Kernel
   (`shared/infrastructure/presentation/api_key.py`). Nada más del documento cambia.
9. **No inventes endpoints exentos.** La lista de los ocho `POST` está en §2 y el test parametrizado
   sobre `app.routes` la vuelve a comprobar: si mañana alguien añade un `POST` bajo `/api/v1/` sin la
   dependencia, ese test se pone rojo, que es justo lo que se quiere.
10. **No toques `llm_api_key`.** La clave del modelo (`LLM_API_KEY`) es otra cosa, vive en otro bloque
    de ajustes y no tiene nada que ver con la puerta de la API. Que los dos nombres se parezcan no es
    una razón para unificarlos.
