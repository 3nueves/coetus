"""Caso de uso que clasifica una frase y crea sus tareas."""
from datetime import datetime, timezone
from uuid import uuid4

from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.shared.application.interfaces.event_bus import EventBus
from coetus.tasks.application.dtos.classified_task import ClassifiedTask
from coetus.tasks.application.dtos.task_list_result import TaskListResult
from coetus.tasks.application.dtos.task_result import TaskResult
from coetus.tasks.application.exceptions import ClassifierUnavailableError
from coetus.tasks.application.interfaces.task_classifier import TaskClassifier
from coetus.tasks.application.interfaces.task_repository import TaskRepository
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.entities.task_status import (
    NEEDS_REVIEW_STATUS,
    PENDING_STATUS,
    TaskStatus,
)
from coetus.tasks.domain.events.task_classified import TaskClassified
from coetus.tasks.domain.exceptions.task import EmptyTaskTextError
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile

DEFAULT_CONFIDENCE_THRESHOLD = 0.6


class ClassifyAndCreateTask:
    """Pide el perfil al clasificador y guarda una tarea por cada unidad de la frase."""

    def __init__(
        self,
        classifier: TaskClassifier | None = None,
        task_repository: TaskRepository | None = None,
        event_bus: EventBus | None = None,
        confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
    ) -> None:
        self._classifier = classifier
        self._task_repo = task_repository
        self._event_bus = event_bus
        self._confidence_threshold = confidence_threshold

    async def execute(self, text: str) -> TaskListResult:
        """Clasifica el texto y devuelve las tareas creadas."""
        if not text.strip():
            raise EmptyTaskTextError(text)
        classified = await self._classify(text)
        tasks = [await self._create_task(text, item) for item in classified]
        return TaskListResult(
            items=[TaskResult.from_entity(task) for task in tasks],
            total=len(tasks),
            page=1,
            per_page=len(tasks),
        )

    async def _classify(self, text: str) -> list[ClassifiedTask]:
        """Obtiene el perfil del clasificador traduciendo sus fallos a la capa de aplicación."""
        try:
            classified = await self._classifier.classify(text)
        except ClassifierUnavailableError:
            raise
        except Exception as exc:
            raise ClassifierUnavailableError(str(exc)) from exc
        if not classified:
            raise ClassifierUnavailableError("el clasificador no devolvió ninguna tarea")
        return classified

    async def _create_task(self, text: str, item: ClassifiedTask) -> Task:
        """Construye, guarda y publica la tarea deducida de la frase."""
        task = self._build_task(text, item)
        await self._task_repo.save(task)
        if self._event_bus is not None:
            await self._event_bus.publish(
                TaskClassified.for_task(
                    task_id=task.id,
                    criticity=task.criticity.value,
                    needs_review=task.needs_review,
                    confidence=task.confidence,
                )
            )
        return task

    def _build_task(self, text: str, item: ClassifiedTask) -> Task:
        """Valida el perfil y marca para revisión si la confianza no llega al umbral."""
        needs_review = item.confidence < self._confidence_threshold
        now = datetime.now(timezone.utc)
        return Task(
            id=str(uuid4()),
            text=text,
            title=item.title,
            required_profile=RequiredProfile(
                hard=Archetype(item.hard),
                medium=Archetype(item.medium),
                soft=Archetype(item.soft),
            ),
            criticity=Criticity(item.criticity),
            status=TaskStatus(NEEDS_REVIEW_STATUS if needs_review else PENDING_STATUS),
            needs_review=needs_review,
            confidence=item.confidence,
            created_at=now,
            updated_at=now,
        )
