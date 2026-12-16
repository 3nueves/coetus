"""Tests HTTP de los endpoints de tareas."""
from collections.abc import AsyncIterator
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from coetus.agents.domain.exceptions.agent import InvalidProfileError
from coetus.main import app
from coetus.tasks.application.dtos.task_list_result import TaskListResult
from coetus.tasks.application.dtos.task_result import TaskResult
from coetus.tasks.application.exceptions import ClassifierUnavailableError
from coetus.tasks.domain.exceptions.task import EmptyTaskTextError, TaskNotFoundError
from coetus.tasks.infrastructure.presentation.deps import (
    get_classify_and_create_task,
    get_get_task,
    get_list_tasks,
)


@pytest.fixture(autouse=True)
def _clear_dependency_overrides() -> None:
    """Limpia los overrides de dependencias al terminar cada test."""
    yield
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Cliente HTTP contra la app real."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http_client:
        yield http_client


def _task_result(task_id: str = "t1") -> TaskResult:
    """Construye la vista de una tarea clasificada."""
    return TaskResult(
        id=task_id,
        text="login con Google",
        title="Registro de usuario",
        hard="astronaut",
        medium="planner",
        soft="symbolist",
        criticity="must",
        status="pending",
        needs_review=False,
        confidence=0.9,
        created_at=datetime.now(timezone.utc),
    )


def _task_list_result() -> TaskListResult:
    """Construye la página de tareas que devuelve el caso de uso."""
    return TaskListResult(items=[_task_result()], total=1, page=1, per_page=1)


class FakeCreateTask:
    """Caso de uso de alta de tareas de prueba."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.texts: list[str] = []

    async def execute(self, text: str) -> TaskListResult:
        """Devuelve la tarea prefijada o lanza el error indicado."""
        self.texts.append(text)
        if self.error is not None:
            raise self.error
        return _task_list_result()


class FakeListTasks:
    """Query de listado de tareas de prueba."""

    def __init__(self, total: int = 1) -> None:
        self.total = total
        self.calls: list[tuple[int, int]] = []

    async def execute(self, page: int = 1, per_page: int = 20) -> TaskListResult:
        """Registra la paginación y devuelve la página pedida."""
        self.calls.append((page, per_page))
        return TaskListResult(
            items=[_task_result()],
            total=self.total,
            page=page,
            per_page=per_page,
        )


class FakeGetTask:
    """Query de lectura de una tarea de prueba."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.ids: list[str] = []

    async def execute(self, task_id: str) -> TaskResult:
        """Devuelve la tarea prefijada o lanza el error indicado."""
        self.ids.append(task_id)
        if self.error is not None:
            raise self.error
        return _task_result(task_id)


class TestCreateTaskEndpoint:
    async def test_returns_201_with_the_created_tasks(self, client: AsyncClient) -> None:
        """El alta devuelve 201 con el identificador, el perfil y la criticidad."""
        use_case = FakeCreateTask()
        app.dependency_overrides[get_classify_and_create_task] = lambda: use_case

        response = await client.post("/api/v1/tasks", json={"text": "login con Google"})

        assert response.status_code == 201
        body = response.json()
        assert body["total"] == 1
        assert body["items"][0]["id"] == "t1"
        assert body["items"][0]["hard"] == "astronaut"
        assert body["items"][0]["medium"] == "planner"
        assert body["items"][0]["soft"] == "symbolist"
        assert body["items"][0]["criticity"] == "must"
        assert use_case.texts == ["login con Google"]

    async def test_returns_422_when_the_text_is_blank(self, client: AsyncClient) -> None:
        """Un texto con solo espacios devuelve 422."""
        app.dependency_overrides[get_classify_and_create_task] = lambda: FakeCreateTask(
            error=EmptyTaskTextError("   ")
        )

        response = await client.post("/api/v1/tasks", json={"text": "   "})

        assert response.status_code == 422

    async def test_returns_422_when_the_body_has_no_text(self, client: AsyncClient) -> None:
        """Un cuerpo sin texto no pasa la validación del schema."""
        response = await client.post("/api/v1/tasks", json={})

        assert response.status_code == 422

    async def test_returns_422_when_the_profile_is_out_of_catalog(
        self, client: AsyncClient
    ) -> None:
        """Un perfil fuera del catálogo devuelve 422."""
        app.dependency_overrides[get_classify_and_create_task] = lambda: FakeCreateTask(
            error=InvalidProfileError("arquetipo desconocido: wizard")
        )

        response = await client.post("/api/v1/tasks", json={"text": "monta el login"})

        assert response.status_code == 422

    async def test_returns_502_when_the_classifier_is_unavailable(
        self, client: AsyncClient
    ) -> None:
        """Si el clasificador no responde se devuelve 502 y no se inventa un perfil."""
        app.dependency_overrides[get_classify_and_create_task] = lambda: FakeCreateTask(
            error=ClassifierUnavailableError("sin conexión")
        )

        response = await client.post("/api/v1/tasks", json={"text": "monta el login"})

        assert response.status_code == 502


class TestListTasksEndpoint:
    async def test_returns_the_tasks(self, client: AsyncClient) -> None:
        """El listado devuelve 200 con las tareas."""
        app.dependency_overrides[get_list_tasks] = lambda: FakeListTasks()

        response = await client.get("/api/v1/tasks")

        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 1
        assert body["items"][0]["id"] == "t1"

    async def test_passes_the_pagination_to_the_use_case(self, client: AsyncClient) -> None:
        """La paginación de la query llega al caso de uso."""
        use_case = FakeListTasks(total=30)
        app.dependency_overrides[get_list_tasks] = lambda: use_case

        response = await client.get("/api/v1/tasks", params={"page": 3, "per_page": 10})

        assert response.status_code == 200
        assert use_case.calls == [(3, 10)]
        assert response.json()["page"] == 3

    async def test_rejects_invalid_pagination(self, client: AsyncClient) -> None:
        """Una página fuera de rango no pasa la validación."""
        app.dependency_overrides[get_list_tasks] = lambda: FakeListTasks()

        response = await client.get("/api/v1/tasks", params={"page": 0})

        assert response.status_code == 422


class TestGetTaskEndpoint:
    async def test_returns_the_task(self, client: AsyncClient) -> None:
        """La lectura devuelve 200 con el perfil y la criticidad."""
        use_case = FakeGetTask()
        app.dependency_overrides[get_get_task] = lambda: use_case

        response = await client.get("/api/v1/tasks/t1")

        assert response.status_code == 200
        assert response.json()["hard"] == "astronaut"
        assert response.json()["criticity"] == "must"
        assert use_case.ids == ["t1"]

    async def test_returns_404_when_the_task_does_not_exist(self, client: AsyncClient) -> None:
        """Un identificador desconocido devuelve 404."""
        app.dependency_overrides[get_get_task] = lambda: FakeGetTask(
            error=TaskNotFoundError("missing")
        )

        response = await client.get("/api/v1/tasks/missing")

        assert response.status_code == 404
