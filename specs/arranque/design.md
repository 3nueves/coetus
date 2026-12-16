# Design — Feature #1 `arranque`

> Documenta los puntos donde la feature roza la frontera de `docs/architecture.md`
> y `docs/conventions.md`. No es ingeniería desde primeros principios.

## Alcance

De una frase a un equipo compuesto, con la explicación del porqué.

**Dentro:** clasificar la frase, guardar tareas y agentes, componer el equipo (modo local),
puntuarlo y explicarlo.

**Fuera:** ejecución (contrato, registro de artefactos, runner), rectificación, modo global,
clonado de perfiles, embeddings locales, tablero.

## Qué se crea

### `shared/`

Sin cambios de negocio. Ya provisto por el arnés:

- `shared/domain/exceptions.py` — `DomainException`, `ValidationError`, `EntityNotFoundError`
- `shared/domain/events.py` — `DomainEvent`
- `shared/application/interfaces/event_bus.py` — `EventBus`, `EventHandler`
- `shared/infrastructure/{database,logger,event_bus}.py` — wiring técnico

### `agents/`

| Capa | Ficheros |
|---|---|
| `domain/value_objects/` | `archetype.py` (`Archetype`), `archetype_level.py` (`ArchetypeLevel`) |
| `domain/entities/` | `agent.py` (`Agent`), `agent_profile.py` (`AgentProfile`) |
| `domain/exceptions/` | `agent.py` (`AgentNotFoundError`, `InvalidProfileError`) |
| `domain/events/` | `agent_registered.py` (`AgentRegistered`) |
| `application/interfaces/` | `agent_repository.py` (`AgentRepository`) |
| `application/commands/` | `register_agent.py` (`RegisterAgent`) |
| `application/queries/` | `list_agents.py` (`ListAgents`) |
| `application/dtos/` | `agent_result.py`, `agent_list_result.py` |
| `infrastructure/repositories/` | `agent_repository.py` (`SQLAlchemyAgentRepository`) |
| `infrastructure/persistence/` | `models.py` (`AgentModel`) |
| `infrastructure/presentation/` | `routes.py`, `schemas.py`, `deps.py`, `exception_handlers.py` |

### `tasks/`

| Capa | Ficheros |
|---|---|
| `domain/value_objects/` | `required_profile.py` (`RequiredProfile`), `criticity.py` (`Criticity`) |
| `domain/entities/` | `task.py` (`Task`), `task_status.py` (`TaskStatus`) |
| `domain/exceptions/` | `task.py` (`TaskNotFoundError`, `InvalidCriticityError`, `EmptyTaskTextError`) |
| `domain/events/` | `task_classified.py` (`TaskClassified`) |
| `application/interfaces/` | `task_classifier.py` (`TaskClassifier`), `task_repository.py` (`TaskRepository`) |
| `application/commands/` | `classify_and_create_task.py` (`ClassifyAndCreateTask`) |
| `application/queries/` | `get_task.py`, `list_tasks.py` |
| `application/dtos/` | `task_result.py`, `task_list_result.py`, `classified_task.py` |
| `application/exceptions.py` | `ClassifierUnavailableError` |
| `infrastructure/adapters/` | `llm_task_classifier.py` (`LlmTaskClassifier`) |
| `infrastructure/repositories/` | `task_repository.py` (`SQLAlchemyTaskRepository`) |
| `infrastructure/persistence/` | `models.py` (`TaskModel`) |
| `infrastructure/presentation/` | `routes.py`, `schemas.py`, `deps.py`, `exception_handlers.py` |

### `teams/`

| Capa | Ficheros |
|---|---|
| `domain/value_objects/` | `affinity_weights.py` (`AFFINITY_WEIGHTS`, `ARCHETYPE_RELATIONS`) |
| `domain/services/` | `affinity.py` (funciones puras), `composition.py` (`compose_team`) |
| `domain/entities/` | `team.py` (`Team`), `team_score.py` (`TeamScore`) |
| `domain/exceptions/` | `team.py` (`UncoveredHardArchetypeError`) |
| `domain/events/` | `team_composed.py` (`TeamComposed`) |
| `application/interfaces/` | `team_repository.py` (`TeamRepository`) |
| `application/commands/` | `compose_team.py` (`ComposeTeam`) |
| `application/dtos/` | `team_result.py`, `team_explanation.py` |
| `infrastructure/repositories/` | `team_repository.py` (`SQLAlchemyTeamRepository`) |
| `infrastructure/persistence/` | `models.py` (`TeamModel`) |
| `infrastructure/presentation/` | `routes.py`, `schemas.py`, `deps.py`, `exception_handlers.py` |

### Raíz

- `src/coetus/main.py` — Composition Root (ya existe el esqueleto; aquí se cablean los puertos).
- `alembic/versions/0001_arranque.py` — tablas `agents`, `tasks`, `teams`.

## Firmas nuevas (las que importan)

```python
# teams/domain/value_objects/affinity_weights.py
ARCHETYPE_RELATIONS: dict[str, list[str]]
AFFINITY_WEIGHTS: dict[tuple[str, str], float]

# teams/domain/services/affinity.py — puras, sin IO
def has_affinity(archetype_a: str, archetype_b: str) -> bool: ...
def coverage(required: RequiredProfile, profile: AgentProfile) -> float: ...
def pair_conviviality(a: AgentProfile, b: AgentProfile) -> float: ...
def team_score(required: RequiredProfile, profiles: list[AgentProfile]) -> TeamScore: ...

# teams/domain/services/composition.py — pura, sin IO
def compose_team(required: RequiredProfile, candidates: list[Agent]) -> tuple[Team, list[CandidateScore]]: ...

# tasks/application/interfaces/task_classifier.py
class TaskClassifier(ABC):
    @abstractmethod
    async def classify(self, text: str) -> list[ClassifiedTask]: ...

# teams/application/commands/compose_team.py
class ComposeTeam:
    async def execute(self, task_id: str) -> TeamResult: ...
```

## Reglas de puntuación (fijadas aquí, viven en dominio)

- **Cobertura**: arquetipo exacto en el mismo nivel → `1.0`; arquetipo relacionado
  (según `ARCHETYPE_RELATIONS`) → peso menor (descuento por nivel); sin relación → `0.0`.
- **Pesos de nivel** (los de eklegein): `hard-hard 1.0`; `hard-medium`/`medium-hard 0.75`;
  `hard-soft`/`soft-hard`/`medium-medium 0.5`; `medium-soft`/`soft-medium`/`soft-soft 0.25`.
- **Puntuación del equipo** = cobertura de los tres niveles + convivencia media por pares.
- **Criticidad**: `must` / `should` / `could` (el multiplicador numérico se fija cuando
  exista el modo global, que es donde ordena el reparto).

## Alternativas descartadas

1. **Cobertura por identidad estricta** (solo vale el arquetipo exacto). Descartada: deja
   la tarea sin candidatos en cuanto falta ese arquetipo del catálogo.
2. **Componer el equipo con un LLM.** Descartada: no determinista, no auditable y no se
   puede explicar por qué eligió. La composición es aritmética.
3. **Guardar el grafo de afinidad en base de datos.** Descartada: es estático; en BD
   obligaría a un viaje por petición para un dato que no cambia. Vive como constante de
   dominio.
4. **Lanzar el clasificador con cada petición de lectura.** Descartada: se clasifica una
   vez al crear la tarea y se persiste el perfil. Coste cero en las lecturas.

## Excepciones y mapeo HTTP

| Excepción | HTTP |
|---|---|
| `EntityNotFoundError` / `TaskNotFoundError` / `AgentNotFoundError` | 404 |
| `ValidationError` / `InvalidProfileError` / `InvalidCriticityError` / `EmptyTaskTextError` | 422 |
| `UncoveredHardArchetypeError` | 409 |
| `ClassifierUnavailableError` (aplicación) | 502 |
| `InfrastructureException` | 500 |

## Riesgos

- **El clasificador es el único punto con red.** Si falla, la tarea no se crea: se
  devuelve `502` y no se inventa un perfil. Es preferible fallar a clasificar mal.
- **El catálogo de agentes está vacío al arrancar.** Por eso `POST /agents` entra en esta
  feature: sin catálogo no hay nada que componer.
