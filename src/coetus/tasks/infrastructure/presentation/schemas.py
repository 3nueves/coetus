"""Schemas Pydantic del módulo tasks."""
from datetime import datetime

from pydantic import BaseModel, Field

from coetus.tasks.application.dtos.task_list_result import TaskListResult
from coetus.tasks.application.dtos.task_result import TaskResult


class CreateTaskRequest(BaseModel):
    """Frase que el clasificador convierte en una o más tareas."""

    text: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        examples=["login con Google y recuperar contraseña"],
    )


class TaskResponse(BaseModel):
    """Tarea clasificada con su perfil requerido y su criticidad."""

    id: str
    text: str
    title: str
    hard: str
    medium: str
    soft: str
    criticity: str
    status: str
    needs_review: bool
    confidence: float
    created_at: datetime

    @classmethod
    def from_dto(cls, dto: TaskResult) -> "TaskResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            id=dto.id,
            text=dto.text,
            title=dto.title,
            hard=dto.hard,
            medium=dto.medium,
            soft=dto.soft,
            criticity=dto.criticity,
            status=dto.status,
            needs_review=dto.needs_review,
            confidence=dto.confidence,
            created_at=dto.created_at,
        )


class TaskListResponse(BaseModel):
    """Página de tareas."""

    items: list[TaskResponse]
    total: int
    page: int
    per_page: int

    @classmethod
    def from_dto(cls, dto: TaskListResult) -> "TaskListResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            items=[TaskResponse.from_dto(item) for item in dto.items],
            total=dto.total,
            page=dto.page,
            per_page=dto.per_page,
        )
