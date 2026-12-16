"""Alembic environment — async SQLAlchemy con autogenerate desde modelos."""
import asyncio
import os
import sys
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import pool

from alembic import context

# Añadir src/ al path para importar el paquete coetus
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

# Importar metadata de todos los modelos para autogenerate
from coetus.shared.infrastructure.database import Base  # noqa: F401, E402
from coetus.agents.infrastructure.persistence import models as agents_models  # noqa: F401, E402
from coetus.tasks.infrastructure.persistence import models as tasks_models  # noqa: F401, E402
from coetus.teams.infrastructure.persistence import models as teams_models  # noqa: F401, E402
from coetus.execution.infrastructure.persistence import models as execution_models  # noqa: F401, E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# Sobreescribir URL desde variable de entorno si está definida
db_url = os.getenv("DB_URL") or config.get_main_option("sqlalchemy.url")
config.set_main_option("sqlalchemy.url", db_url)


def run_migrations_offline() -> None:
    """Ejecuta migraciones en modo offline (solo genera SQL, sin conexión)."""
    context.configure(
        url=db_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):
    """Ejecuta migraciones sobre una conexión existente."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Ejecuta migraciones en modo online con motor async."""
    connectable = create_async_engine(db_url, poolclass=pool.NullPool)

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
