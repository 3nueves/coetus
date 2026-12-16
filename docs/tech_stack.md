# Stack tecnológico — coetus

> Herramientas y versiones. La arquitectura vive en `architecture.md` y las
> convenciones de código en `conventions.md`.

## Lenguaje y runtime

| Herramienta | Versión | Uso |
|-------------|---------|-----|
| Python | 3.13+ | Sintaxis moderna (`list[str]`, `str \| None`, `type X = ...`) |

## Aplicación

| Herramienta | Versión | Uso |
|-------------|---------|-----|
| FastAPI | 0.115+ | Framework web asíncrono |
| Uvicorn | 0.31+ | Servidor ASGI |
| Pydantic | 2.9+ | Validación y schemas de presentación |
| pydantic-settings | 2.6+ | Configuración desde entorno |
| httpx | 0.27+ | Cliente HTTP (adaptador del clasificador y tests de endpoints) |
| structlog | 24.x | Logging estructurado |

## Datos

| Herramienta | Versión | Uso |
|-------------|---------|-----|
| PostgreSQL | 16 | Base de datos |
| SQLAlchemy | 2.x | ORM asíncrono (`AsyncSession`, `select()` style) |
| asyncpg | 0.30+ | Driver async de PostgreSQL |
| Alembic | 1.13+ | Migraciones de esquema |
| aiosqlite | 0.20+ | SQLite in-memory para tests de repositorios |

## Calidad

| Herramienta | Versión | Uso |
|-------------|---------|-----|
| pytest | 8.x | Tests |
| pytest-asyncio | 0.24+ | Tests asíncronos (`asyncio_mode = auto`) |
| pytest-cov | 7.x | Cobertura |
| Ruff | 0.4+ | Linting y formato (reemplaza flake8, isort y black) |

## Contenedores

| Herramienta | Uso |
|-------------|-----|
| Docker / docker compose | API + PostgreSQL + Adminer |
| Adminer | Cliente SQL web en desarrollo |

## Lo que NO se usa (y por qué)

- **Valkey / Redis**: fuera del MVP. El registro de artefactos (feature posterior) se
  resuelve con una fila y una restricción `UNIQUE` en PostgreSQL.
- **Celery / colas externas**: la ejecución usa background tasks del propio proceso.
- **SDKs de LLM**: el clasificador habla por HTTP con `httpx` detrás de un puerto
  (`TaskClassifier`), para no atar el proyecto a un proveedor. El `response_format` del
  payload es configurable (`LLM_RESPONSE_FORMAT`, por defecto `json_schema`) porque OpenAI
  usa `json_object` y LM Studio solo acepta `json_schema` o `text`. Con `LLM_API_KEY` vacía el
  adaptador **omite** la cabecera `Authorization`, que es lo que espera un servidor local sin
  clave: `Bearer ` con espacio final es una cabecera ilegal para `h11` y la petición no llega a
  salir.
