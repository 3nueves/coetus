"""Repositorio SQLAlchemy de tareas."""
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.tasks.application.interfaces.task_repository import TaskRepository
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.entities.task_status import TaskStatus
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.tasks.infrastructure.persistence.models import TaskModel


class SQLAlchemyTaskRepository(TaskRepository):
    """Guarda y recupera tareas en la base de datos."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, task: Task) -> None:
        """Inserta la tarea."""
        self._session.add(self.entity_to_model(task))
        await self._session.flush()

    async def find_by_id(self, task_id: str) -> Task | None:
        """Busca una tarea por su identificador."""
        stmt = select(TaskModel).where(TaskModel.id == task_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self.model_to_entity(model) if model is not None else None

    async def find_all(self, limit: int | None = None, offset: int = 0) -> list[Task]:
        """Lista las tareas más recientes primero."""
        stmt = select(TaskModel).order_by(TaskModel.created_at.desc(), TaskModel.id)
        if limit is not None:
            stmt = stmt.limit(limit)
        if offset:
            stmt = stmt.offset(offset)
        result = await self._session.execute(stmt)
        return [self.model_to_entity(model) for model in result.scalars().all()]

    async def count(self) -> int:
        """Cuenta las tareas guardadas."""
        stmt = select(func.count()).select_from(TaskModel)
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    @staticmethod
    def entity_to_model(task: Task) -> TaskModel:
        """Convierte la entidad de dominio en modelo SQLAlchemy."""
        return TaskModel(
            id=task.id,
            text=task.text,
            title=task.title,
            hard=task.required_profile.hard.value,
            medium=task.required_profile.medium.value,
            soft=task.required_profile.soft.value,
            criticity=task.criticity.value,
            status=task.status.value,
            needs_review=task.needs_review,
            confidence=task.confidence,
            created_at=task.created_at,
            updated_at=task.updated_at,
        )

    @staticmethod
    def model_to_entity(model: TaskModel) -> Task:
        """Convierte el modelo SQLAlchemy en entidad de dominio."""
        return Task(
            id=model.id,
            text=model.text,
            title=model.title,
            required_profile=RequiredProfile(
                hard=Archetype(model.hard),
                medium=Archetype(model.medium),
                soft=Archetype(model.soft),
            ),
            criticity=Criticity(model.criticity),
            status=TaskStatus(model.status),
            needs_review=model.needs_review,
            confidence=model.confidence,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )
