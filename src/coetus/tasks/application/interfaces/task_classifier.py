"""Puerto del clasificador de frases en tareas."""
from abc import ABC, abstractmethod

from coetus.tasks.application.dtos.classified_task import ClassifiedTask


class TaskClassifier(ABC):
    """Convierte una frase en una o más tareas con su perfil requerido."""

    @abstractmethod
    async def classify(self, text: str) -> list[ClassifiedTask]: ...
