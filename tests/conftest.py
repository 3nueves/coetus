"""Fixtures compartidas de la suite de tests."""
import os

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from coetus.agents.infrastructure.persistence.models import AgentModel  # noqa: F401
from coetus.execution.infrastructure.persistence.models import (  # noqa: F401
    ContractArtifactModel,
    ContractModel,
    ContractUnitModel,
    ExecutionModel,
    ExecutionOutcomeModel,
)
from coetus.shared.infrastructure.database import Base
from coetus.tasks.infrastructure.persistence.models import TaskModel  # noqa: F401
from coetus.teams.infrastructure.persistence.models import TeamModel  # noqa: F401

SQLITE_URL = "sqlite+aiosqlite:///:memory:"


def pytest_configure() -> None:
    """Fuerza SQLite para que la app no dependa de PostgreSQL en los tests."""
    os.environ.setdefault("DB_URL", SQLITE_URL)


@pytest.fixture(autouse=True)
def _no_api_key() -> None:
    """Deja la API sin clave: un `.env` con API_KEY no puede tumbar la suite."""
    from coetus.main import app

    app.state.api_key = ""


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    """Crea una sesión SQLite in-memory con el esquema completo."""
    engine = create_async_engine(SQLITE_URL)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()
