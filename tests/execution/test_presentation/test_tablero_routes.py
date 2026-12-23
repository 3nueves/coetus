"""Tests HTTP del tablero: las dos rutas con fakes de los dos casos de uso."""
from collections.abc import AsyncIterator
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from coetus.execution.application.dtos.unit_title_dto import UnitTitleDTO
from coetus.execution.application.interfaces.contract_repository import ContractRepository
from coetus.execution.application.interfaces.execution_repository import ExecutionRepository
from coetus.execution.application.queries.list_executions import ListExecutions
from coetus.execution.application.queries.list_unit_titles import ListUnitTitles
from coetus.execution.domain.entities.execution import Execution
from coetus.execution.domain.entities.unit_outcome import UnitOutcome
from coetus.execution.domain.value_objects.execution_status import ExecutionStatus
from coetus.execution.domain.value_objects.workspace_path import WorkspacePath
from coetus.execution.infrastructure.presentation.deps import (
    get_list_executions,
    get_list_unit_titles,
)
from coetus.main import app
from coetus.shared.domain.token_usage import TokenUsage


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


def _execution(
    execution_id: str = "e1",
    contract_id: str = "c1",
    status: str = "en_curso",
) -> Execution:
    """Construye una ejecución con una unidad entregada."""
    now = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
    return Execution(
        id=execution_id,
        contract_id=contract_id,
        workspace=WorkspacePath("demo"),
        status=ExecutionStatus(status),
        unit_ids=["u1"],
        outcomes=[UnitOutcome.delivered("u1", "todo verde")],
        created_at=now,
        updated_at=now,
        finished_at=None,
        tokens_spent=TokenUsage(1200, 300),
    )


class FakeExecutionRepository(ExecutionRepository):
    """Repositorio de ejecuciones de prueba: solo lee y apunta las escrituras."""

    def __init__(self, executions: list[Execution] | None = None) -> None:
        self.executions = list(executions or [])
        self.requested_limits: list[int] = []
        self.writes: list[str] = []

    async def find_recent(self, limit: int) -> list[Execution]:
        """Registra el límite pedido y devuelve las ejecuciones hasta ese tope."""
        self.requested_limits.append(limit)
        return list(self.executions)[:limit]

    async def save(self, execution: Execution) -> None:
        """No se usa: el tablero no escribe."""
        self.writes.append("save")

    async def find_by_id(self, execution_id: str) -> Execution | None:
        """No se usa en el tablero."""
        return None

    async def mark_running(self, execution_id: str, started_at: datetime) -> bool:
        """No se usa: el tablero no escribe."""
        self.writes.append("mark_running")
        return False

    async def record_outcome(self, execution_id: str, outcome, position: int) -> None:
        """No se usa: el tablero no escribe."""
        self.writes.append("record_outcome")

    async def record_usage(self, execution_id: str, tokens_spent: TokenUsage) -> None:
        """No se usa: el tablero no escribe."""
        self.writes.append("record_usage")

    async def finish(self, execution_id: str, status: str, finished_at: datetime) -> bool:
        """No se usa: el tablero no escribe."""
        self.writes.append("finish")
        return False


class FakeContractRepository(ContractRepository):
    """Repositorio de contratos de prueba: apunta lo que recibe y devuelve sus títulos."""

    def __init__(self, titles: list[UnitTitleDTO] | None = None) -> None:
        self.titles = list(titles or [])
        self.calls: list[list[str]] = []
        self.writes: list[str] = []

    async def list_unit_titles(self, contract_ids) -> list[UnitTitleDTO]:
        """Registra la llamada y devuelve los títulos de los contratos pedidos."""
        self.calls.append(list(contract_ids))
        wanted = set(contract_ids)
        return [title for title in self.titles if title.contract_id in wanted]

    async def save(self, contract) -> None:
        """No se usa: el tablero no escribe."""
        self.writes.append("save")

    async def find_by_id(self, contract_id: str):
        """No se usa en el tablero."""
        return None

    async def find_unit(self, contract_id: str, unit_id: str):
        """No se usa en el tablero."""
        return None

    async def reserve_artifact(self, contract_id: str, unit_id: str, path: str) -> bool:
        """No se usa: el tablero no escribe."""
        self.writes.append("reserve_artifact")
        return False

    async def deliver_unit(self, contract_id: str, unit_id: str, handoff_line: str) -> bool:
        """No se usa: el tablero no escribe."""
        self.writes.append("deliver_unit")
        return False

    async def release_reserved_artifacts(self, contract_id: str) -> list[str]:
        """No se usa: el tablero no escribe."""
        self.writes.append("release_reserved_artifacts")
        return []

    async def list_units(self, contract_id: str, limit: int, offset: int) -> list:
        """No se usa en el tablero."""
        return []

    async def count_units(self, contract_id: str) -> int:
        """No se usa en el tablero."""
        return 0


def _override(
    executions: FakeExecutionRepository,
    contracts: FakeContractRepository,
    price: float = 1.0,
) -> None:
    """Sustituye las dos dependencias del tablero por queries reales con fakes."""
    app.dependency_overrides[get_list_executions] = lambda: ListExecutions(
        execution_repository=executions,
        price_per_million_tokens=price,
    )
    app.dependency_overrides[get_list_unit_titles] = lambda: ListUnitTitles(
        contract_repository=contracts
    )


class TestTableroPage:
    async def test_serves_the_page_with_the_executions_their_units_and_titles(
        self,
        client: AsyncClient,
    ) -> None:
        """GET /tablero devuelve 200 text/html con las ejecuciones, sus unidades y sus títulos."""
        executions = FakeExecutionRepository([_execution()])
        contracts = FakeContractRepository(
            [UnitTitleDTO(contract_id="c1", unit_id="u1", title="Sumar y restar")]
        )
        _override(executions, contracts)

        response = await client.get("/tablero")

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")
        html = response.text
        assert 'data-execution-id="e1"' in html
        assert "contrato c1" in html
        assert "workspace demo" in html
        assert 'data-execution-status="en_curso"' in html
        assert "2026-01-01 10:00:00" in html
        assert 'data-unit-id="u1"' in html
        assert 'data-unit-title="Sumar y restar"' in html
        assert executions.writes == []
        assert contracts.writes == []

    async def test_an_empty_board_answers_200_with_a_notice(self, client: AsyncClient) -> None:
        """Sin ejecuciones la página responde 200 con el aviso y no pide títulos."""
        executions = FakeExecutionRepository()
        contracts = FakeContractRepository()
        _override(executions, contracts)

        response = await client.get("/tablero")

        assert response.status_code == 200
        assert "no hay ejecuciones" in response.text.lower()
        assert contracts.calls == []


class TestTableroRefresh:
    async def test_the_page_brings_the_polling_and_the_fallback(self, client: AsyncClient) -> None:
        """La página trae el sondeo del fragmento y el respaldo sin JavaScript."""
        _override(FakeExecutionRepository([_execution()]), FakeContractRepository())

        response = await client.get("/tablero")

        assert 'fetch("/tablero/parcial"' in response.text
        assert "setInterval" in response.text
        assert "<noscript>" in response.text
        assert 'http-equiv="refresh"' in response.text

    async def test_the_partial_returns_the_board_without_the_full_page(
        self,
        client: AsyncClient,
    ) -> None:
        """GET /tablero/parcial devuelve 200 con el tablero y sin la página completa."""
        _override(FakeExecutionRepository([_execution()]), FakeContractRepository())

        page = await client.get("/tablero")
        fragment = await client.get("/tablero/parcial")

        assert fragment.status_code == 200
        assert fragment.headers["content-type"].startswith("text/html")
        assert "<!DOCTYPE html>" in page.text
        assert "<!DOCTYPE html>" not in fragment.text
        assert "<title>" not in fragment.text
        assert 'data-execution-id="e1"' in fragment.text

    async def test_both_answers_forbid_the_cache(self, client: AsyncClient) -> None:
        """Las dos respuestas llevan Cache-Control: no-store."""
        _override(FakeExecutionRepository([_execution()]), FakeContractRepository())

        page = await client.get("/tablero")
        fragment = await client.get("/tablero/parcial")

        assert page.headers["cache-control"] == "no-store"
        assert fragment.headers["cache-control"] == "no-store"

    async def test_a_changed_status_shows_in_the_next_answer(self, client: AsyncClient) -> None:
        """El estado nuevo de una ejecución se refleja en la siguiente respuesta."""
        executions = FakeExecutionRepository([_execution(status="en_curso")])
        _override(executions, FakeContractRepository())

        first = await client.get("/tablero")
        executions.executions = [_execution(status="completada")]
        second = await client.get("/tablero")

        assert 'data-execution-status="en_curso"' in first.text
        assert 'data-execution-status="completada"' in second.text


class TestTableroLimit:
    async def test_the_limit_arrives_bounded_to_the_use_case(self, client: AsyncClient) -> None:
        """?limit=250 llega acotado al tope y ?limit=abc al valor por defecto."""
        executions = FakeExecutionRepository([_execution()])
        _override(executions, FakeContractRepository())

        await client.get("/tablero?limit=250")
        bounded = list(executions.requested_limits)
        executions.requested_limits.clear()
        await client.get("/tablero?limit=abc")

        assert bounded == [100]
        assert executions.requested_limits == [20]

    async def test_a_bad_limit_is_never_a_validation_error(self, client: AsyncClient) -> None:
        """Un limit no numérico no produce un 422: cae al valor por defecto."""
        executions = FakeExecutionRepository([_execution()])
        _override(executions, FakeContractRepository())

        response = await client.get("/tablero?limit=abc")

        assert response.status_code == 200
        assert executions.requested_limits == [20]


class TestTableroTitlesReadOnce:
    async def test_the_titles_are_read_once_for_every_contract(self, client: AsyncClient) -> None:
        """Con dos ejecuciones del mismo contrato y una de otro, los títulos se leen una vez."""
        executions = FakeExecutionRepository(
            [
                _execution(execution_id="e1", contract_id="c1"),
                _execution(execution_id="e2", contract_id="c1"),
                _execution(execution_id="e3", contract_id="c2"),
            ]
        )
        contracts = FakeContractRepository()
        _override(executions, contracts)

        await client.get("/tablero")

        assert contracts.calls == [["c1", "c2"]]
