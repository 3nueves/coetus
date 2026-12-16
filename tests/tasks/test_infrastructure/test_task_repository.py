"""Tests del repositorio SQLAlchemy de tareas contra SQLite in-memory."""
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.entities.task_status import PENDING_STATUS, TaskStatus
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.tasks.infrastructure.repositories.task_repository import SQLAlchemyTaskRepository


def _task(task_id: str, created_at: datetime) -> Task:
    """Construye una tarea con su fecha de creación."""
    return Task(
        id=task_id,
        text="login con Google",
        title="Registro de usuario",
        required_profile=RequiredProfile(
            Archetype("astronaut"),
            Archetype("planner"),
            Archetype("symbolist"),
        ),
        criticity=Criticity("must"),
        status=TaskStatus(PENDING_STATUS),
        needs_review=False,
        confidence=0.9,
        created_at=created_at,
        updated_at=created_at,
    )


class TestSQLAlchemyTaskRepository:
    async def test_saves_and_finds_a_task_by_id(self, db_session: AsyncSession) -> None:
        """La tarea guardada se recupera por su identificador con su perfil intacto."""
        repository = SQLAlchemyTaskRepository(db_session)
        await repository.save(_task("t1", datetime.now(timezone.utc)))

        found = await repository.find_by_id("t1")

        assert found is not None
        assert found.id == "t1"
        assert found.required_profile.hard.value == "astronaut"
        assert found.required_profile.medium.value == "planner"
        assert found.criticity.value == "must"
        assert found.confidence == 0.9

    async def test_returns_none_for_an_unknown_id(self, db_session: AsyncSession) -> None:
        """Un identificador desconocido no devuelve ninguna tarea."""
        repository = SQLAlchemyTaskRepository(db_session)

        assert await repository.find_by_id("missing") is None

    async def test_lists_tasks_most_recent_first(self, db_session: AsyncSession) -> None:
        """El listado ordena por fecha de creación descendente."""
        repository = SQLAlchemyTaskRepository(db_session)
        now = datetime.now(timezone.utc)
        await repository.save(_task("old", now - timedelta(days=1)))
        await repository.save(_task("new", now))

        tasks = await repository.find_all()

        assert [task.id for task in tasks] == ["new", "old"]

    async def test_paginates_the_listing(self, db_session: AsyncSession) -> None:
        """La paginación se aplica en la consulta."""
        repository = SQLAlchemyTaskRepository(db_session)
        now = datetime.now(timezone.utc)
        for index in range(3):
            await repository.save(_task(f"t{index}", now + timedelta(minutes=index)))

        page = await repository.find_all(limit=1, offset=1)

        assert [task.id for task in page] == ["t1"]

    async def test_counts_the_tasks(self, db_session: AsyncSession) -> None:
        """El contador devuelve el total guardado."""
        repository = SQLAlchemyTaskRepository(db_session)
        now = datetime.now(timezone.utc)
        await repository.save(_task("t1", now))
        await repository.save(_task("t2", now))

        assert await repository.count() == 2

    async def test_round_trips_a_task_marked_for_review(self, db_session: AsyncSession) -> None:
        """El estado de revisión sobrevive al viaje a la base de datos."""
        repository = SQLAlchemyTaskRepository(db_session)
        task = _task("t1", datetime.now(timezone.utc))
        task.mark_for_review()
        await repository.save(task)

        found = await repository.find_by_id("t1")

        assert found is not None
        assert found.needs_review is True
        assert found.status.value == "needs_review"
