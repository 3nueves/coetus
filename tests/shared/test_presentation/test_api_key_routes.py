"""Tests HTTP de la clave de API: los tres casos contra la app real."""
import re
from collections.abc import AsyncIterator, Iterator
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from coetus.agents.application.dtos.agent_list_result import AgentListResult
from coetus.agents.application.dtos.agent_result import AgentResult
from coetus.agents.infrastructure.presentation.deps import get_list_agents, get_register_agent
from coetus.execution.application.dtos.contract_result import ContractResult, UnitListResult
from coetus.execution.application.dtos.execution_dto import ExecutionDTO
from coetus.execution.infrastructure.presentation.deps import (
    get_get_contract,
    get_get_execution,
    get_list_units,
)
from coetus.main import app
from coetus.shared.infrastructure.presentation.api_key import API_KEY_HEADER
from coetus.tasks.application.dtos.task_list_result import TaskListResult
from coetus.tasks.application.dtos.task_result import TaskResult
from coetus.tasks.infrastructure.presentation.deps import get_get_task, get_list_tasks

CONFIGURED_KEY = "clave-de-prueba"
CREATED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)
AGENT_BODY = {
    "name": "Astronauta de backend",
    "hard": "astronaut",
    "medium": "creative",
    "soft": "symbolist",
}
MUTATING_PATHS = sorted(
    route.path
    for route in app.routes
    if "POST" in (getattr(route, "methods", None) or set())
    and getattr(route, "path", "").startswith("/api/v1/")
)
READ_PATHS = (
    "/api/v1/agents",
    "/api/v1/tasks",
    "/api/v1/tasks/t1",
    "/api/v1/contracts/c1",
    "/api/v1/contracts/c1/units",
    "/api/v1/executions/e1",
)


def _fill(path: str) -> str:
    """Sustituye los parámetros de camino por identificadores de relleno."""
    return re.sub(r"\{[^}]+\}", "x", path)


@pytest.fixture(autouse=True)
def _clear_dependency_overrides() -> Iterator[None]:
    """Limpia los overrides de dependencias al terminar cada test."""
    yield
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Cliente HTTP contra la app real."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http_client:
        yield http_client


@pytest.fixture
def configured_key() -> Iterator[str]:
    """Configura una clave en la app durante el test."""
    app.state.api_key = CONFIGURED_KEY
    yield CONFIGURED_KEY
    app.state.api_key = ""


class FakeRegisterAgent:
    """Caso de uso de registro de prueba que cuenta sus llamadas."""

    def __init__(self) -> None:
        self.names: list[str] = []

    async def execute(self, name: str, hard: str, medium: str, soft: str) -> AgentResult:
        """Devuelve el agente registrado."""
        self.names.append(name)
        return AgentResult(
            id="agent-1",
            name=name,
            hard=hard,
            medium=medium,
            soft=soft,
            created_at=CREATED_AT,
        )


class FakeListAgents:
    """Query de prueba que lista el catálogo vacío."""

    async def execute(self, page: int = 1, per_page: int = 20) -> AgentListResult:
        """Devuelve una página vacía."""
        return AgentListResult(items=[], total=0, page=page, per_page=per_page)


class FakeListTasks:
    """Query de prueba que lista las tareas vacías."""

    async def execute(self, page: int = 1, per_page: int = 20) -> TaskListResult:
        """Devuelve una página vacía."""
        return TaskListResult(items=[], total=0, page=page, per_page=per_page)


class FakeGetTask:
    """Query de prueba que lee una tarea."""

    async def execute(self, task_id: str) -> TaskResult:
        """Devuelve una tarea prefijada."""
        return TaskResult(
            id=task_id,
            text="Registro de usuario",
            title="Registro",
            hard="astronaut",
            medium="creative",
            soft="symbolist",
            criticity="must",
            status="pending",
            needs_review=False,
            confidence=0.9,
            created_at=CREATED_AT,
        )


class FakeGetContract:
    """Query de prueba que lee un contrato."""

    async def execute(self, contract_id: str) -> ContractResult:
        """Devuelve un contrato prefijado."""
        return ContractResult(
            contract_id=contract_id,
            task_id="t1",
            team_id="team-1",
            member_ids=[],
            units=[],
            interfaces=[],
            handoff=[],
            created_at=CREATED_AT,
        )


class FakeListUnits:
    """Query de prueba que lista las unidades de un contrato."""

    async def execute(self, contract_id: str, page: int = 1, per_page: int = 20) -> UnitListResult:
        """Devuelve una página vacía."""
        return UnitListResult(items=[], total=0, page=page, per_page=per_page)


class FakeGetExecution:
    """Query de prueba que lee una ejecución."""

    async def execute(self, execution_id: str) -> ExecutionDTO:
        """Devuelve una ejecución prefijada."""
        return ExecutionDTO(
            execution_id=execution_id,
            contract_id="c1",
            workspace="demo",
            status="running",
            unit_ids=[],
            outcomes=[],
            created_at=CREATED_AT,
            finished_at=None,
        )


def _override_reads() -> None:
    """Sustituye las queries de lectura por fakes, para no depender de la base de datos."""
    app.dependency_overrides[get_list_agents] = lambda: FakeListAgents()
    app.dependency_overrides[get_list_tasks] = lambda: FakeListTasks()
    app.dependency_overrides[get_get_task] = lambda: FakeGetTask()
    app.dependency_overrides[get_get_contract] = lambda: FakeGetContract()
    app.dependency_overrides[get_list_units] = lambda: FakeListUnits()
    app.dependency_overrides[get_get_execution] = lambda: FakeGetExecution()


class TestTheThreeCases:
    async def test_without_a_configured_key_a_post_works_as_today(
        self, client: AsyncClient
    ) -> None:
        """Sin clave configurada, un POST funciona exactamente como hoy."""
        use_case = FakeRegisterAgent()
        app.dependency_overrides[get_register_agent] = lambda: use_case

        response = await client.post("/api/v1/agents", json=AGENT_BODY)

        assert response.status_code == 201
        assert use_case.names == ["Astronauta de backend"]

    async def test_with_a_configured_key_a_post_without_the_header_is_rejected(
        self, client: AsyncClient, configured_key: str
    ) -> None:
        """Con clave configurada, un POST sin cabecera responde 401."""
        use_case = FakeRegisterAgent()
        app.dependency_overrides[get_register_agent] = lambda: use_case

        response = await client.post("/api/v1/agents", json=AGENT_BODY)

        assert response.status_code == 401
        assert use_case.names == []

    async def test_with_a_configured_key_a_post_with_the_right_key_works(
        self, client: AsyncClient, configured_key: str
    ) -> None:
        """Con la cabecera correcta, un POST funciona como antes."""
        use_case = FakeRegisterAgent()
        app.dependency_overrides[get_register_agent] = lambda: use_case

        response = await client.post(
            "/api/v1/agents",
            json=AGENT_BODY,
            headers={API_KEY_HEADER: configured_key},
        )

        assert response.status_code == 201
        assert use_case.names == ["Astronauta de backend"]

    async def test_the_app_starts_without_a_configured_key(self, client: AsyncClient) -> None:
        """El defecto de la suite: la app arranca sin clave y el POST pasa."""
        use_case = FakeRegisterAgent()
        app.dependency_overrides[get_register_agent] = lambda: use_case

        assert app.state.api_key == ""
        response = await client.post("/api/v1/agents", json=AGENT_BODY)

        assert response.status_code == 201


class TestTheReadsStayOpen:
    async def test_with_a_configured_key_the_reads_stay_open(
        self, client: AsyncClient, configured_key: str
    ) -> None:
        """Con clave configurada, las lecturas no piden la cabecera."""
        _override_reads()

        for path in READ_PATHS:
            response = await client.get(path)
            assert response.status_code == 200, path

    async def test_with_a_configured_key_healthz_and_root_stay_open(
        self, client: AsyncClient, configured_key: str
    ) -> None:
        """Con clave configurada, el health check y la raíz siguen abiertos."""
        for path in ("/healthz", "/"):
            response = await client.get(path)
            assert response.status_code == 200, path

    async def test_without_a_configured_key_the_reads_work_as_today(
        self, client: AsyncClient
    ) -> None:
        """Sin clave configurada, las lecturas funcionan como hoy."""
        _override_reads()

        for path in READ_PATHS:
            response = await client.get(path)
            assert response.status_code == 200, path


class TestEveryMutatingEndpoint:
    @pytest.mark.parametrize("path", MUTATING_PATHS)
    async def test_with_a_configured_key_every_mutating_endpoint_rejects_the_missing_key(
        self, client: AsyncClient, configured_key: str, path: str
    ) -> None:
        """Todos los POST de /api/v1/ rechazan la petición sin la cabecera."""
        response = await client.post(_fill(path), json={})

        assert response.status_code == 401, path

    async def test_the_rejection_names_the_header_and_is_the_same_with_or_without_the_header(
        self, client: AsyncClient, configured_key: str
    ) -> None:
        """El 401 es idéntico con la cabecera ausente y con una incorrecta, y la nombra."""
        app.dependency_overrides[get_register_agent] = lambda: FakeRegisterAgent()

        without = await client.post("/api/v1/agents", json=AGENT_BODY)
        wrong = await client.post(
            "/api/v1/agents",
            json=AGENT_BODY,
            headers={API_KEY_HEADER: "clave-incorrecta"},
        )

        assert without.status_code == 401
        assert wrong.status_code == 401
        assert without.json() == wrong.json()
        assert API_KEY_HEADER in without.json()["detail"]

    async def test_a_rejected_post_does_not_execute_the_use_case(
        self, client: AsyncClient, configured_key: str
    ) -> None:
        """Un POST rechazado no llega a ejecutar el caso de uso."""
        use_case = FakeRegisterAgent()
        app.dependency_overrides[get_register_agent] = lambda: use_case

        response = await client.post("/api/v1/agents", json=AGENT_BODY)

        assert response.status_code == 401
        assert use_case.names == []
