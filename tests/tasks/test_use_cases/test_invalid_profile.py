"""Tests de los perfiles y criticidades fuera del catálogo."""
from unittest.mock import AsyncMock

import pytest

from coetus.agents.domain.exceptions.agent import InvalidProfileError
from coetus.agents.domain.value_objects.archetype_level import ArchetypeLevel
from coetus.tasks.application.commands.classify_and_create_task import ClassifyAndCreateTask
from coetus.tasks.application.exceptions import ClassifierUnavailableError
from coetus.tasks.domain.exceptions.task import InvalidCriticityError

from tests.tasks.helpers import BrokenClassifier, FakeClassifier, classified_task


class TestInvalidProfile:
    async def test_unknown_archetype_is_rejected(self) -> None:
        """Un arquetipo fuera de los ocho no es válido."""
        use_case = ClassifyAndCreateTask(
            classifier=FakeClassifier([classified_task(hard="wizard")]),
            task_repository=AsyncMock(),
            event_bus=AsyncMock(),
        )

        with pytest.raises(InvalidProfileError):
            await use_case.execute("monta el login")

    async def test_unknown_level_is_rejected(self) -> None:
        """Un nivel distinto de hard, medium o soft no es válido."""
        with pytest.raises(InvalidProfileError):
            ArchetypeLevel("urgent")

    async def test_unknown_criticity_is_rejected(self) -> None:
        """Una criticidad distinta de must, should o could no es válida."""
        use_case = ClassifyAndCreateTask(
            classifier=FakeClassifier([classified_task(criticity="urgent")]),
            task_repository=AsyncMock(),
            event_bus=AsyncMock(),
        )

        with pytest.raises(InvalidCriticityError):
            await use_case.execute("monta el login")

    async def test_nothing_is_saved_when_the_profile_is_invalid(self) -> None:
        """Con el perfil fuera del catálogo no se guarda ninguna tarea."""
        repository = AsyncMock()
        use_case = ClassifyAndCreateTask(
            classifier=FakeClassifier([classified_task(soft="wizard")]),
            task_repository=repository,
            event_bus=AsyncMock(),
        )

        with pytest.raises(InvalidProfileError):
            await use_case.execute("monta el login")

        repository.save.assert_not_awaited()


class TestClassifierFailure:
    async def test_classifier_failure_is_reported_as_application_error(self) -> None:
        """Si el clasificador falla, la tarea no se crea y el error es de aplicación."""
        repository = AsyncMock()
        use_case = ClassifyAndCreateTask(
            classifier=BrokenClassifier(),
            task_repository=repository,
            event_bus=AsyncMock(),
        )

        with pytest.raises(ClassifierUnavailableError):
            await use_case.execute("monta el login")

        repository.save.assert_not_awaited()

    async def test_empty_classification_is_reported_as_application_error(self) -> None:
        """Si el clasificador no devuelve ninguna tarea, se reporta error."""
        use_case = ClassifyAndCreateTask(
            classifier=FakeClassifier([]),
            task_repository=AsyncMock(),
            event_bus=AsyncMock(),
        )

        with pytest.raises(ClassifierUnavailableError):
            await use_case.execute("monta el login")
