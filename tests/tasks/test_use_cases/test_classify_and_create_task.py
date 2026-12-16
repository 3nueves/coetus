"""Tests del caso de uso que clasifica una frase y crea sus tareas."""
from unittest.mock import AsyncMock

from coetus.tasks.application.commands.classify_and_create_task import ClassifyAndCreateTask

from tests.tasks.helpers import FakeClassifier, classified_task


class TestClassifyAndCreateTask:
    async def test_creates_one_task_from_one_classified_item(self) -> None:
        """Una frase con una tarea devuelve una tarea con su perfil y su criticidad."""
        repository = AsyncMock()
        use_case = ClassifyAndCreateTask(
            classifier=FakeClassifier([classified_task()]),
            task_repository=repository,
            event_bus=AsyncMock(),
        )

        result = await use_case.execute("login con Google")

        assert result.total == 1
        task = result.items[0]
        assert task.hard == "astronaut"
        assert task.medium == "planner"
        assert task.soft == "symbolist"
        assert task.criticity == "must"
        assert task.title == "Registro de usuario"
        assert task.id
        repository.save.assert_awaited_once()

    async def test_creates_one_task_per_classified_item(self) -> None:
        """Una frase con dos tareas devuelve dos tareas."""
        repository = AsyncMock()
        use_case = ClassifyAndCreateTask(
            classifier=FakeClassifier(
                [
                    classified_task(title="Login con Google"),
                    classified_task(title="Recuperar contraseña", criticity="should"),
                ]
            ),
            task_repository=repository,
            event_bus=AsyncMock(),
        )

        result = await use_case.execute("login con Google y recuperar contraseña")

        assert result.total == 2
        assert [item.title for item in result.items] == [
            "Login con Google",
            "Recuperar contraseña",
        ]
        assert repository.save.await_count == 2

    async def test_profile_comes_from_the_classifier_port(self) -> None:
        """El perfil lo produce el puerto TaskClassifier, no la frase."""
        classifier = FakeClassifier(
            [
                classified_task(
                    hard="planner",
                    medium="creative",
                    soft="futurist",
                    criticity="could",
                    confidence=0.95,
                )
            ]
        )
        use_case = ClassifyAndCreateTask(
            classifier=classifier,
            task_repository=AsyncMock(),
            event_bus=AsyncMock(),
        )

        result = await use_case.execute("monta el login")

        assert classifier.calls == ["monta el login"]
        assert result.items[0].hard == "planner"
        assert result.items[0].criticity == "could"

    async def test_publishes_task_classified_event(self) -> None:
        """Cada tarea creada publica su evento TaskClassified."""
        event_bus = AsyncMock()
        use_case = ClassifyAndCreateTask(
            classifier=FakeClassifier([classified_task()]),
            task_repository=AsyncMock(),
            event_bus=event_bus,
        )

        await use_case.execute("login con Google")

        event_bus.publish.assert_awaited_once()
        event = event_bus.publish.await_args.args[0]
        assert event.event_type == "TaskClassified"
        assert event.payload["criticity"] == "must"
        assert event.payload["needs_review"] is False
