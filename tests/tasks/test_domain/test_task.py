"""Tests de los value objects y la entidad del módulo tasks."""
from datetime import datetime, timezone

import pytest

from coetus.agents.domain.exceptions.agent import InvalidProfileError
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.shared.domain.exceptions import ValidationError
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.entities.task_status import NEEDS_REVIEW_STATUS, PENDING_STATUS, TaskStatus
from coetus.tasks.domain.exceptions.task import EmptyTaskTextError, InvalidCriticityError
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile


def _required_profile() -> RequiredProfile:
    """Construye el perfil requerido por una tarea."""
    return RequiredProfile(
        Archetype("astronaut"),
        Archetype("planner"),
        Archetype("symbolist"),
    )


def _task(text: str = "login con Google") -> Task:
    """Construye una tarea clasificada."""
    now = datetime.now(timezone.utc)
    return Task(
        id="t1",
        text=text,
        title="Registro de usuario",
        required_profile=_required_profile(),
        criticity=Criticity("must"),
        status=TaskStatus(PENDING_STATUS),
        needs_review=False,
        confidence=0.9,
        created_at=now,
        updated_at=now,
    )


class TestRequiredProfile:
    def test_returns_the_archetype_of_each_level(self) -> None:
        """El perfil requerido devuelve el arquetipo del nivel pedido."""
        profile = _required_profile()
        assert profile.archetype_at("hard").value == "astronaut"
        assert profile.archetype_at("soft").value == "symbolist"

    def test_rejects_an_unknown_archetype(self) -> None:
        """Un arquetipo fuera del catálogo no es válido."""
        with pytest.raises(InvalidProfileError):
            RequiredProfile(Archetype("wizard"), Archetype("planner"), Archetype("symbolist"))

    def test_rejects_an_unknown_level(self) -> None:
        """Pedir un nivel que no existe es un error de perfil."""
        with pytest.raises(InvalidProfileError):
            _required_profile().archetype_at("urgent")


class TestCriticity:
    def test_accepts_must_should_and_could(self) -> None:
        """Las tres criticidades del catálogo son válidas."""
        assert [Criticity(value).value for value in ("must", "should", "could")] == [
            "must",
            "should",
            "could",
        ]

    def test_rejects_an_unknown_criticity(self) -> None:
        """Una criticidad fuera del catálogo no es válida."""
        with pytest.raises(InvalidCriticityError):
            Criticity("urgent")


class TestTaskStatus:
    def test_accepts_pending_and_needs_review(self) -> None:
        """Los dos estados del arranque son válidos."""
        assert TaskStatus(PENDING_STATUS).value == "pending"
        assert TaskStatus(NEEDS_REVIEW_STATUS).value == "needs_review"

    def test_rejects_an_unknown_status(self) -> None:
        """Un estado fuera del catálogo no es válido."""
        with pytest.raises(ValidationError):
            TaskStatus("finished")


class TestTask:
    def test_two_tasks_with_the_same_id_are_equal(self) -> None:
        """La identidad de una tarea es su identificador."""
        assert _task() == _task()
        assert hash(_task()) == hash(_task())

    def test_rejects_an_empty_text(self) -> None:
        """Una tarea sin texto no es válida."""
        with pytest.raises(EmptyTaskTextError):
            _task("   ")

    def test_mark_for_review_changes_status_and_flag(self) -> None:
        """Marcar para revisión cambia el estado y la marca."""
        task = _task()
        task.mark_for_review()
        assert task.needs_review is True
        assert task.status.value == "needs_review"
