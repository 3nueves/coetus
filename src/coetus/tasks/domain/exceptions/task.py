"""Excepciones de dominio del módulo tasks."""
from coetus.shared.domain.exceptions import EntityNotFoundError, ValidationError


class TaskNotFoundError(EntityNotFoundError):
    """Se lanza cuando se busca una tarea que no existe."""

    def __init__(self, task_id: str = "") -> None:
        super().__init__(f"no existe la tarea: {task_id}")
        self.task_id = task_id


class InvalidCriticityError(ValidationError):
    """Se lanza cuando la criticidad no es must, should ni could."""


class EmptyTaskTextError(ValidationError):
    """Se lanza cuando el texto de la tarea está vacío."""

    def __init__(self, text: str = "") -> None:
        super().__init__("el texto de la tarea no puede estar vacío")
        self.text = text
