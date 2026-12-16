"""Tests HTTP de los endpoints de la ejecución, con fakes y sin tareas reales."""
from collections.abc import AsyncIterator
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from coetus.execution.application.dtos.execution_dto import (
    ExecutionDTO,
    TokenUsageDTO,
    UnitAttemptDTO,
    UnitOutcomeDTO,
)
from coetus.execution.domain.exceptions.contract import ContractNotFoundError
from coetus.execution.domain.exceptions.execution import (
    ExecutionNotFoundError,
    InvalidWorkspacePathError,
)
from coetus.execution.infrastructure.presentation.deps import (
    get_db_session,
    get_get_execution,
    get_launch_execution,
    get_schedule_execution,
)
from coetus.execution.infrastructure.presentation.routes_executions import router
from coetus.main import app

ALLOWED_METHODS = {"GET", "POST"}
EXPECTED_PAIRS = {("POST", "/api/v1/executions"), ("GET", "/api/v1/executions/{execution_id}")}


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


@pytest.fixture
def real_background_calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Sustituye la tarea de fondo real por un apuntador, para probar que no corre."""
    calls: list[str] = []

    async def _recorder(execution_id: str) -> None:
        calls.append(execution_id)

    monkeypatch.setattr(app.state, "run_execution_fn", _recorder)
    return calls


class FakeSession:
    """Sesión de base de datos de prueba."""

    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        """Apunta el commit explícito de la ruta."""
        self.commits += 1


def _use_session(session: FakeSession) -> None:
    """Sustituye la sesión por una de prueba."""

    async def _session() -> AsyncIterator[FakeSession]:
        yield session

    app.dependency_overrides[get_db_session] = _session


def _usage(input_tokens: int, output_tokens: int) -> TokenUsageDTO:
    """Uso de tokens tal y como lo devuelve la consulta."""
    return TokenUsageDTO(input_tokens=input_tokens, output_tokens=output_tokens)


def _execution_dto() -> ExecutionDTO:
    """Vista de una ejecución cerrada con una unidad entregada y otra fallida."""
    return ExecutionDTO(
        execution_id="e1",
        contract_id="c1",
        workspace="demo",
        status="completada",
        unit_ids=["u1", "u2"],
        outcomes=[
            UnitOutcomeDTO(
                unit_id="u1",
                status="entregada",
                reason=None,
                criterion_log="todo verde",
                tokens=_usage(1200, 300),
                estimated_cost=0.00045,
            ),
            UnitOutcomeDTO(
                unit_id="u2",
                status="fallida",
                reason="el criterio de la unidad falló",
                criterion_log="1 failed",
                tokens=_usage(100, 50),
                estimated_cost=0.000045,
            ),
        ],
        created_at=datetime.now(timezone.utc),
        finished_at=datetime.now(timezone.utc),
        tokens=_usage(1300, 350),
        estimated_cost=0.000495,
    )


def _budgetless_execution_dto() -> ExecutionDTO:
    """Vista de una ejecución que gastó tokens pero sin precio configurado."""
    return ExecutionDTO(
        execution_id="e1",
        contract_id="c1",
        workspace="demo",
        status="completada",
        unit_ids=["u1"],
        outcomes=[
            UnitOutcomeDTO(
                unit_id="u1",
                status="entregada",
                reason=None,
                criterion_log="todo verde",
                tokens=_usage(1200, 300),
                estimated_cost=None,
            )
        ],
        created_at=datetime.now(timezone.utc),
        finished_at=datetime.now(timezone.utc),
        tokens=_usage(1200, 300),
        estimated_cost=None,
    )


def _attempt(
    level: str,
    agent_id: str,
    passed: bool,
    log: str,
    usage: TokenUsageDTO | None = None,
) -> UnitAttemptDTO:
    """Intento de una unidad, tal y como lo devuelve la consulta."""
    return UnitAttemptDTO(
        level=level,
        agent_id=agent_id,
        passed=passed,
        reason=None if passed else "el criterio de la unidad falló",
        criterion_log=log,
        usage=usage if usage is not None else _usage(0, 0),
    )


def _escalated_execution_dto() -> ExecutionDTO:
    """Vista de una ejecución escalada con los intentos de cada unidad."""
    return ExecutionDTO(
        execution_id="e1",
        contract_id="c1",
        workspace="demo",
        status="escalada",
        unit_ids=["u1", "u2"],
        outcomes=[
            UnitOutcomeDTO(
                unit_id="u1",
                status="entregada",
                reason=None,
                criterion_log="todo verde",
                attempts=[
                    _attempt("original", "a-u1", False, "1 failed", _usage(100, 50)),
                    _attempt("n1", "a-u1", True, "todo verde", _usage(120, 60)),
                ],
                tokens=_usage(220, 110),
                estimated_cost=0.000099,
            ),
            UnitOutcomeDTO(
                unit_id="u2",
                status="escalada",
                reason="la unidad agotó sus reintentos",
                criterion_log="1 failed",
                attempts=[
                    _attempt("original", "a-u2", False, "1 failed", _usage(10, 5)),
                    _attempt("n1", "a-u2", False, "1 failed", _usage(20, 10)),
                    _attempt("n2", "a-u3", False, "1 failed", _usage(30, 15)),
                ],
                tokens=_usage(60, 30),
                estimated_cost=0.000027,
            ),
        ],
        created_at=datetime.now(timezone.utc),
        finished_at=datetime.now(timezone.utc),
        tokens=_usage(280, 140),
        estimated_cost=0.000126,
    )


class FakeLaunchExecution:
    """Caso de uso de lanzamiento de prueba."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[str, str]] = []

    async def execute(self, contract_id: str, workspace: str) -> ExecutionDTO:
        """Registra la llamada y devuelve la ejecución prefijada."""
        self.calls.append((contract_id, workspace))
        if self.error is not None:
            raise self.error
        return _execution_dto()


class FakeGetExecution:
    """Query de lectura de prueba."""

    def __init__(self, error: Exception | None = None, dto: ExecutionDTO | None = None) -> None:
        self.error = error
        self.dto = dto

    async def execute(self, execution_id: str) -> ExecutionDTO:
        """Devuelve la ejecución prefijada o lanza el error indicado."""
        if self.error is not None:
            raise self.error
        return self.dto if self.dto is not None else _execution_dto()


class TestLaunchExecutionEndpoint:
    async def test_creates_the_execution_and_schedules_it(
        self,
        client: AsyncClient,
        real_background_calls: list[str],
    ) -> None:
        """POST devuelve 202 con el id y encola la tarea sin ejecutarla."""
        use_case = FakeLaunchExecution()
        scheduled: list[str] = []
        session = FakeSession()
        app.dependency_overrides[get_launch_execution] = lambda: use_case
        app.dependency_overrides[get_schedule_execution] = lambda: scheduled.append
        _use_session(session)

        response = await client.post(
            "/api/v1/executions",
            json={"contract_id": "c1", "workspace": "demo"},
        )

        assert response.status_code == 202
        body = response.json()
        assert body["execution_id"] == "e1"
        assert body["contract_id"] == "c1"
        assert body["workspace"] == "demo"
        assert body["unit_ids"] == ["u1", "u2"]
        assert use_case.calls == [("c1", "demo")]
        assert session.commits == 1
        assert scheduled == ["e1"]
        assert real_background_calls == []

    async def test_returns_404_when_the_contract_does_not_exist(
        self,
        client: AsyncClient,
    ) -> None:
        """Un contrato inexistente devuelve 404 y no encola nada."""
        scheduled: list[str] = []
        app.dependency_overrides[get_launch_execution] = lambda: FakeLaunchExecution(
            error=ContractNotFoundError("missing")
        )
        app.dependency_overrides[get_schedule_execution] = lambda: scheduled.append
        _use_session(FakeSession())

        response = await client.post(
            "/api/v1/executions",
            json={"contract_id": "missing", "workspace": "demo"},
        )

        assert response.status_code == 404
        assert scheduled == []

    async def test_returns_422_when_the_workspace_is_invalid(self, client: AsyncClient) -> None:
        """Un workspace que sale de la raíz devuelve 422."""
        app.dependency_overrides[get_launch_execution] = lambda: FakeLaunchExecution(
            error=InvalidWorkspacePathError("../fuera")
        )
        app.dependency_overrides[get_schedule_execution] = lambda: None
        _use_session(FakeSession())

        response = await client.post(
            "/api/v1/executions",
            json={"contract_id": "c1", "workspace": "../fuera"},
        )

        assert response.status_code == 422

    async def test_rejects_an_empty_body(self, client: AsyncClient) -> None:
        """Sin contrato ni workspace el schema no pasa."""
        response = await client.post("/api/v1/executions", json={})

        assert response.status_code == 422


class TestGetExecutionEndpoint:
    async def test_returns_the_status_and_the_outcome_of_each_unit(
        self,
        client: AsyncClient,
    ) -> None:
        """GET devuelve 200 con el estado y el resultado de cada unidad."""
        app.dependency_overrides[get_get_execution] = lambda: FakeGetExecution()

        response = await client.get("/api/v1/executions/e1")

        assert response.status_code == 200
        body = response.json()
        assert body["execution_id"] == "e1"
        assert body["status"] == "completada"
        assert body["unit_ids"] == ["u1", "u2"]
        assert body["units"][0]["status"] == "entregada"
        assert body["units"][0]["criterion_log"] == "todo verde"
        assert body["units"][1]["status"] == "fallida"
        assert body["units"][1]["reason"] == "el criterio de la unidad falló"
        assert body["units"][1]["criterion_log"] == "1 failed"

    async def test_returns_the_attempts_of_each_unit(self, client: AsyncClient) -> None:
        """GET devuelve los intentos de cada unidad con su nivel, su agente y su motivo."""
        app.dependency_overrides[get_get_execution] = lambda: FakeGetExecution(
            dto=_escalated_execution_dto()
        )

        response = await client.get("/api/v1/executions/e1")

        assert response.status_code == 200
        body = response.json()
        assert body["units"][0]["attempts"] == [
            {
                "level": "original",
                "agent_id": "a-u1",
                "passed": False,
                "reason": "el criterio de la unidad falló",
                "criterion_log": "1 failed",
                "usage": {"input_tokens": 100, "output_tokens": 50, "total": 150},
            },
            {
                "level": "n1",
                "agent_id": "a-u1",
                "passed": True,
                "reason": None,
                "criterion_log": "todo verde",
                "usage": {"input_tokens": 120, "output_tokens": 60, "total": 180},
            },
        ]
        assert [attempt["level"] for attempt in body["units"][1]["attempts"]] == [
            "original",
            "n1",
            "n2",
        ]
        assert [attempt["agent_id"] for attempt in body["units"][1]["attempts"]] == [
            "a-u2",
            "a-u2",
            "a-u3",
        ]
        assert [attempt["passed"] for attempt in body["units"][1]["attempts"]] == [
            False,
            False,
            False,
        ]
        assert body["units"][1]["attempts"][2]["reason"] == "el criterio de la unidad falló"

    async def test_returns_the_escalated_status_of_the_execution_and_of_the_unit(
        self,
        client: AsyncClient,
    ) -> None:
        """La escalada se informa en el estado de la ejecución y de la unidad escalada."""
        app.dependency_overrides[get_get_execution] = lambda: FakeGetExecution(
            dto=_escalated_execution_dto()
        )

        response = await client.get("/api/v1/executions/e1")

        body = response.json()
        assert body["status"] == "escalada"
        assert body["units"][0]["status"] == "entregada"
        assert body["units"][1]["status"] == "escalada"
        assert body["units"][1]["reason"] == "la unidad agotó sus reintentos"

    async def test_returns_an_empty_attempts_list_when_there_were_none(
        self,
        client: AsyncClient,
    ) -> None:
        """Una ejecución sin intentos responde con la lista vacía, como la de la #5."""
        app.dependency_overrides[get_get_execution] = lambda: FakeGetExecution()

        response = await client.get("/api/v1/executions/e1")

        body = response.json()
        assert body["units"][0]["attempts"] == []
        assert body["units"][1]["attempts"] == []

    async def test_returns_404_when_the_execution_does_not_exist(
        self,
        client: AsyncClient,
    ) -> None:
        """Una ejecución inexistente devuelve 404."""
        app.dependency_overrides[get_get_execution] = lambda: FakeGetExecution(
            error=ExecutionNotFoundError("missing")
        )

        response = await client.get("/api/v1/executions/missing")

        assert response.status_code == 404


class TestGetExecutionBudgetEndpoint:
    async def test_returns_the_tokens_and_the_cost_of_the_execution_and_of_each_unit(
        self,
        client: AsyncClient,
    ) -> None:
        """GET informa del gasto y del coste de la ejecución, de cada unidad y de cada intento."""
        app.dependency_overrides[get_get_execution] = lambda: FakeGetExecution(
            dto=_escalated_execution_dto()
        )

        response = await client.get("/api/v1/executions/e1")

        assert response.status_code == 200
        body = response.json()
        assert body["tokens"] == {"input_tokens": 280, "output_tokens": 140, "total": 420}
        assert body["estimated_cost"] == 0.000126
        first, second = body["units"]
        assert first["tokens"] == {"input_tokens": 220, "output_tokens": 110, "total": 330}
        assert first["estimated_cost"] == 0.000099
        assert first["attempts"][0]["usage"] == {
            "input_tokens": 100,
            "output_tokens": 50,
            "total": 150,
        }
        assert second["tokens"] == {"input_tokens": 60, "output_tokens": 30, "total": 90}
        assert second["estimated_cost"] == 0.000027
        assert [attempt["usage"]["total"] for attempt in second["attempts"]] == [15, 30, 45]

    async def test_returns_a_null_cost_and_the_tokens_when_there_is_no_price(
        self,
        client: AsyncClient,
    ) -> None:
        """Sin precio configurado el coste es null en los dos niveles y los tokens siguen."""
        app.dependency_overrides[get_get_execution] = lambda: FakeGetExecution(
            dto=_budgetless_execution_dto()
        )

        response = await client.get("/api/v1/executions/e1")

        body = response.json()
        assert body["estimated_cost"] is None
        assert body["tokens"]["total"] == 1500
        assert body["units"][0]["estimated_cost"] is None
        assert body["units"][0]["tokens"]["total"] == 1500

    async def test_the_existing_fields_keep_their_name_and_their_meaning(
        self,
        client: AsyncClient,
    ) -> None:
        """Los campos existentes siguen con el mismo nombre y el mismo significado."""
        app.dependency_overrides[get_get_execution] = lambda: FakeGetExecution(
            dto=_escalated_execution_dto()
        )

        response = await client.get("/api/v1/executions/e1")

        body = response.json()
        assert set(body) == {
            "execution_id",
            "contract_id",
            "workspace",
            "status",
            "unit_ids",
            "units",
            "created_at",
            "finished_at",
            "tokens",
            "estimated_cost",
        }
        assert set(body["units"][0]) == {
            "unit_id",
            "status",
            "reason",
            "criterion_log",
            "attempts",
            "tokens",
            "estimated_cost",
        }
        assert set(body["units"][0]["attempts"][0]) == {
            "level",
            "agent_id",
            "passed",
            "reason",
            "criterion_log",
            "usage",
        }


class TestExecutionsRouterScope:
    def test_only_declares_get_and_post(self) -> None:
        """El router de la ejecución no expone PUT, PATCH ni DELETE."""
        methods: set[str] = set()
        for route in router.routes:
            methods.update(getattr(route, "methods", set()) or set())

        assert methods <= ALLOWED_METHODS

    def test_declares_exactly_the_two_execution_endpoints(self) -> None:
        """El router solo declara el lanzamiento y la consulta de la ejecución."""
        pairs = {
            (method, route.path)
            for route in router.routes
            for method in getattr(route, "methods", set()) or set()
        }

        assert pairs == EXPECTED_PAIRS

    def test_the_repair_does_not_add_any_route(self) -> None:
        """La rectificación no añade rutas: los intentos viajan en la consulta."""
        paths = {route.path for route in router.routes}

        assert paths == {"/api/v1/executions", "/api/v1/executions/{execution_id}"}
