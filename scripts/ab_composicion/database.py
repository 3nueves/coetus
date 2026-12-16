"""La base del experimento: SQLite en memoria, su esquema y la siembra de las fixtures.

Sin PostgreSQL y sin la API (R5): el equipo, el contrato y la ejecución se guardan con los
repositorios reales del producto sobre un motor SQLite en memoria.
"""
from collections.abc import Sequence
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from coetus.agents.infrastructure.persistence.models import AgentModel  # noqa: F401
from coetus.agents.infrastructure.repositories.agent_repository import (
    SQLAlchemyAgentRepository,
)
from coetus.execution.infrastructure.persistence.models import (  # noqa: F401
    ContractArtifactModel,
    ContractModel,
    ContractUnitModel,
    ExecutionModel,
    ExecutionOutcomeModel,
)
from coetus.shared.infrastructure.database import Base, create_session_factory
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.entities.task_status import PENDING_STATUS, TaskStatus
from coetus.tasks.infrastructure.persistence.models import TaskModel  # noqa: F401
from coetus.tasks.infrastructure.repositories.task_repository import (
    SQLAlchemyTaskRepository,
)
from coetus.teams.infrastructure.persistence.models import TeamModel  # noqa: F401
from scripts.ab_composicion.fixtures import CATALOG, TaskFixture

SQLITE_URL = "sqlite+aiosqlite:///:memory:"


async def create_in_memory_database() -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """Crea el motor SQLite en memoria con su esquema y la factoría de sesiones."""
    engine = create_async_engine(SQLITE_URL)
    await create_schema(engine)
    return engine, create_session_factory(engine)


async def create_schema(engine: AsyncEngine) -> None:
    """Crea el esquema del producto (los cuatro módulos) sobre el motor dado."""
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


async def seed_catalog_and_task(
    session_factory: async_sessionmaker[AsyncSession],
    fixtures: Sequence[TaskFixture],
) -> None:
    """Siembra el catálogo de agentes y las tareas del experimento."""
    now = datetime.now(timezone.utc)
    async with session_factory() as session:
        agent_repository = SQLAlchemyAgentRepository(session)
        for agent in CATALOG:
            await agent_repository.save(agent)
        task_repository = SQLAlchemyTaskRepository(session)
        for fixture in fixtures:
            await task_repository.save(
                Task(
                    id=fixture.id,
                    text=fixture.statement,
                    title=fixture.title,
                    required_profile=fixture.required_profile,
                    criticity=fixture.criticity,
                    status=TaskStatus(PENDING_STATUS),
                    needs_review=False,
                    confidence=1.0,
                    created_at=now,
                    updated_at=now,
                )
            )
        await session.commit()
