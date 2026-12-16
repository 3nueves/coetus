"""Tests del texto vacío en el alta de tareas."""
from unittest.mock import AsyncMock

import pytest

from coetus.tasks.application.commands.classify_and_create_task import ClassifyAndCreateTask
from coetus.tasks.domain.exceptions.task import EmptyTaskTextError

from tests.tasks.helpers import FakeClassifier, classified_task


class TestEmptyTaskText:
    async def test_blank_text_creates_no_task(self) -> None:
        """Un texto con solo espacios no crea ninguna tarea."""
        repository = AsyncMock()
        classifier = FakeClassifier([classified_task()])
        use_case = ClassifyAndCreateTask(
            classifier=classifier,
            task_repository=repository,
            event_bus=AsyncMock(),
        )

        with pytest.raises(EmptyTaskTextError):
            await use_case.execute("   ")

        repository.save.assert_not_awaited()

    async def test_blank_text_does_not_call_the_classifier(self) -> None:
        """El texto vacío se rechaza antes de gastar una llamada al modelo."""
        classifier = FakeClassifier([classified_task()])
        use_case = ClassifyAndCreateTask(
            classifier=classifier,
            task_repository=AsyncMock(),
            event_bus=AsyncMock(),
        )

        with pytest.raises(EmptyTaskTextError):
            await use_case.execute("")

        assert classifier.calls == []

    async def test_blank_text_publishes_no_event(self) -> None:
        """Sin tarea no hay evento de dominio."""
        event_bus = AsyncMock()
        use_case = ClassifyAndCreateTask(
            classifier=FakeClassifier([classified_task()]),
            task_repository=AsyncMock(),
            event_bus=event_bus,
        )

        with pytest.raises(EmptyTaskTextError):
            await use_case.execute(" \n\t ")

        event_bus.publish.assert_not_awaited()
