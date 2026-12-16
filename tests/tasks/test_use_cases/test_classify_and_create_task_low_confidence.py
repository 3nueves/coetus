"""Tests del umbral de confianza del clasificador."""
from unittest.mock import AsyncMock

from coetus.tasks.application.commands.classify_and_create_task import ClassifyAndCreateTask

from tests.tasks.helpers import FakeClassifier, classified_task


class TestLowConfidence:
    async def test_low_confidence_marks_the_task_for_review_and_creates_it(self) -> None:
        """Por debajo del umbral la tarea se marca para revisión y se crea igualmente."""
        repository = AsyncMock()
        use_case = ClassifyAndCreateTask(
            classifier=FakeClassifier([classified_task(confidence=0.4)]),
            task_repository=repository,
            event_bus=AsyncMock(),
        )

        result = await use_case.execute("arregla el email del cliente")

        task = result.items[0]
        assert task.needs_review is True
        assert task.status == "needs_review"
        assert task.confidence == 0.4
        repository.save.assert_awaited_once()

    async def test_confidence_at_the_threshold_is_not_flagged(self) -> None:
        """Justo en el umbral la tarea no se marca para revisión."""
        use_case = ClassifyAndCreateTask(
            classifier=FakeClassifier([classified_task(confidence=0.6)]),
            task_repository=AsyncMock(),
            event_bus=AsyncMock(),
        )

        result = await use_case.execute("login con Google")

        assert result.items[0].needs_review is False
        assert result.items[0].status == "pending"

    async def test_high_confidence_is_not_flagged(self) -> None:
        """Con confianza alta la tarea queda pendiente sin revisión."""
        use_case = ClassifyAndCreateTask(
            classifier=FakeClassifier([classified_task(confidence=0.98)]),
            task_repository=AsyncMock(),
            event_bus=AsyncMock(),
        )

        result = await use_case.execute("login con Google")

        assert result.items[0].needs_review is False

    async def test_threshold_is_configurable(self) -> None:
        """El umbral se inyecta en el caso de uso."""
        use_case = ClassifyAndCreateTask(
            classifier=FakeClassifier([classified_task(confidence=0.7)]),
            task_repository=AsyncMock(),
            event_bus=AsyncMock(),
            confidence_threshold=0.8,
        )

        result = await use_case.execute("login con Google")

        assert result.items[0].needs_review is True
