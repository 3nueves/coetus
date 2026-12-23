"""Tests del adaptador que lee el backlog para el reparto global."""
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.entities.task_status import PENDING_STATUS, TaskStatus
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.tasks.infrastructure.repositories.task_repository import SQLAlchemyTaskRepository
from coetus.teams.infrastructure.adapters.backlog_adapter import BacklogAdapter


def _task(task_id: str) -> Task:
    """Construye una tarea del backlog."""
    now = datetime.now(timezone.utc)
    return Task(
        id=task_id,
        text=f"texto de {task_id}",
        title=f"título de {task_id}",
        required_profile=RequiredProfile(
            Archetype("astronaut"),
            Archetype("planner"),
            Archetype("philosopher"),
        ),
        criticity=Criticity("must"),
        status=TaskStatus(PENDING_STATUS),
        needs_review=False,
        confidence=0.9,
        created_at=now,
        updated_at=now,
    )


class TestBacklogAdapter:
    async def test_reads_every_task_of_the_backlog(self, db_session: AsyncSession) -> None:
        """El adaptador devuelve todas las tareas del backlog."""
        repository = SQLAlchemyTaskRepository(db_session)
        await repository.save(_task("t1"))
        await repository.save(_task("t2"))

        backlog = await BacklogAdapter(db_session).list_backlog()

        assert sorted(entry.task.id for entry in backlog) == ["t1", "t2"]

    async def test_the_backlog_has_no_declared_dependencies_while_tasks_does_not_model_them(
        self, db_session: AsyncSession
    ) -> None:
        """Mientras `tasks` no declare dependencias, cada entrada trae una tupla vacía."""
        repository = SQLAlchemyTaskRepository(db_session)
        await repository.save(_task("t1"))

        backlog = await BacklogAdapter(db_session).list_backlog()

        assert backlog[0].dependencies == ()
