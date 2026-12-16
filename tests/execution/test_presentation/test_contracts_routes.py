"""Tests HTTP de los endpoints del contrato."""
from collections.abc import AsyncIterator
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from coetus.execution.application.commands.create_contract import CreateContract
from coetus.execution.application.dtos.contract_result import (
    ArtifactResult,
    ContractResult,
    InterfaceResult,
    UnitListResult,
    UnitResult,
)
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.exceptions.contract import (
    ArtifactAlreadyReservedError,
    ArtifactNotOwnedError,
    ContractNotFoundError,
    InterfaceArtifactNotOwnedError,
    UnitAlreadyDeliveredError,
    UnitNotReservedError,
)
from coetus.execution.infrastructure.presentation.deps import (
    get_create_contract,
    get_deliver_unit,
    get_get_contract,
    get_list_units,
    get_reserve_artifact,
)
from coetus.execution.infrastructure.presentation.routes import router
from coetus.main import app

ALLOWED_METHODS = {"GET", "POST"}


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


def _artifact(path: str, unit_id: str, status: str = "libre") -> ArtifactResult:
    """Construye la vista de un artefacto."""
    return ArtifactResult(path=path, unit_id=unit_id, status=status)


def _unit(unit_id: str) -> UnitResult:
    """Construye la vista de una unidad con sus artefactos y su criterio."""
    return UnitResult(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id="a1",
        artifacts=[_artifact(f"src/{unit_id}.py", unit_id)],
        depends_on=[],
        criterion="pytest tests",
        status="pendiente",
    )


def _contract_result(artifact: str = "src/u1.py") -> ContractResult:
    """Construye la vista completa de un contrato."""
    return ContractResult(
        contract_id="c1",
        task_id="t1",
        team_id="team-1",
        member_ids=["a1"],
        units=[_unit("u1")],
        interfaces=[
            InterfaceResult(
                signature="create_user(email) -> UserId",
                produces="u1",
                consumes="u2",
                artifact=artifact,
            )
        ],
        handoff=[],
        created_at=datetime.now(timezone.utc),
    )


def _unit_list_result() -> UnitListResult:
    """Construye la vista paginada de las unidades."""
    return UnitListResult(items=[_unit("u1")], total=1, page=1, per_page=20)


class FakeCreateContract:
    """Caso de uso de creación de prueba."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple] = []

    async def execute(self, task_id, units, interfaces) -> ContractResult:
        """Registra la llamada y devuelve el contrato prefijado."""
        self.calls.append((task_id, units, interfaces))
        if self.error is not None:
            raise self.error
        return _contract_result()


class FakeGetContract:
    """Query de lectura de prueba."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error

    async def execute(self, contract_id: str) -> ContractResult:
        """Devuelve el contrato prefijado o lanza el error indicado."""
        if self.error is not None:
            raise self.error
        return _contract_result()


class FakeListUnits:
    """Query de listado de prueba."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error

    async def execute(self, contract_id: str) -> UnitListResult:
        """Devuelve las unidades prefijadas o lanza el error indicado."""
        if self.error is not None:
            raise self.error
        return _unit_list_result()


class FakeReserveArtifact:
    """Caso de uso de reserva de prueba."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error

    async def execute(self, contract_id: str, unit_id: str, path: str) -> ArtifactResult:
        """Devuelve el artefacto reservado o lanza el error indicado."""
        if self.error is not None:
            raise self.error
        return _artifact(path, unit_id, "reservado")


class FakeDeliverUnit:
    """Caso de uso de entrega de prueba."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error

    async def execute(self, contract_id: str, unit_id: str) -> UnitResult:
        """Devuelve la unidad entregada o lanza el error indicado."""
        if self.error is not None:
            raise self.error
        return _unit(unit_id)


def _body() -> dict:
    """Cuerpo de creación de un contrato, válido para el dominio real."""
    return {
        "task_id": "t1",
        "units": [
            {
                "id": "u1",
                "title": "dominio",
                "agent_id": "a1",
                "artifacts": ["src/a.py"],
                "depends_on": [],
                "criterion": "pytest tests",
            },
            {
                "id": "u2",
                "title": "tests",
                "agent_id": "a1",
                "artifacts": ["src/b.py"],
                "depends_on": ["u1"],
                "criterion": "pytest tests",
            },
        ],
        "interfaces": [
            {"signature": "create_user(email) -> UserId", "produces": "u1", "consumes": "u2"}
        ],
    }


class _StubTaskReader:
    """Lector de tareas mínimo: el caso de uso real solo comprueba que la tarea existe."""

    async def find_task(self, task_id: str) -> object:
        """Devuelve una tarea existente."""
        return object()


class _StubTeamReader:
    """Lector de equipos mínimo: devuelve el equipo de la tarea."""

    async def find_team_for_task(self, task_id: str) -> object:
        """Devuelve un equipo con un solo miembro."""
        return type("Team", (), {"id": "team-1", "member_ids": ["a1"]})()


class _CapturingContractRepository:
    """Repositorio de contrato mínimo: guarda lo que el dominio normalizó."""

    def __init__(self) -> None:
        self.saved: Contract | None = None

    async def save(self, contract: Contract) -> None:
        """Registra el contrato ya normalizado."""
        self.saved = contract


def _real_create_contract() -> tuple[CreateContract, _CapturingContractRepository]:
    """El caso de uso real, cableado con lectores mínimos: resuelve el artefacto de verdad."""
    repository = _CapturingContractRepository()
    return (
        CreateContract(
            task_reader=_StubTaskReader(),
            team_reader=_StubTeamReader(),
            contract_repository=repository,
        ),
        repository,
    )


class TestCreateContractEndpoint:
    async def test_creates_the_contract(self, client: AsyncClient) -> None:
        """POST devuelve 201 con unidades, artefactos, criterio e interfaces."""
        use_case = FakeCreateContract()
        app.dependency_overrides[get_create_contract] = lambda: use_case

        response = await client.post("/api/v1/contracts", json=_body())

        assert response.status_code == 201
        body = response.json()
        assert body["contract_id"] == "c1"
        assert body["task_id"] == "t1"
        assert body["team_id"] == "team-1"
        assert body["units"][0]["artifacts"][0]["path"] == "src/u1.py"
        assert body["units"][0]["criterion"] == "pytest tests"
        assert body["interfaces"][0]["signature"] == "create_user(email) -> UserId"
        assert use_case.calls[0][0] == "t1"

    async def test_returns_404_when_the_task_does_not_exist(self, client: AsyncClient) -> None:
        """Una tarea inexistente devuelve 404."""
        from coetus.tasks.domain.exceptions.task import TaskNotFoundError

        app.dependency_overrides[get_create_contract] = lambda: FakeCreateContract(
            error=TaskNotFoundError("missing")
        )

        response = await client.post("/api/v1/contracts", json=_body())

        assert response.status_code == 404

    async def test_returns_422_when_a_unit_has_no_artifacts(self, client: AsyncClient) -> None:
        """Una unidad sin artefactos no pasa la validación del schema."""
        body = _body()
        body["units"][0]["artifacts"] = []

        response = await client.post("/api/v1/contracts", json=body)

        assert response.status_code == 422

    async def test_returns_201_without_the_artifact_and_the_resolved_one(
        self, client: AsyncClient
    ) -> None:
        """Un cuerpo sin `artifact` se acepta y la respuesta trae el artefacto resuelto."""
        use_case = FakeCreateContract()
        app.dependency_overrides[get_create_contract] = lambda: use_case

        response = await client.post("/api/v1/contracts", json=_body())

        assert response.status_code == 201
        assert response.json()["interfaces"][0]["artifact"] == "src/u1.py"

    async def test_passes_an_explicit_artifact_to_the_draft(self, client: AsyncClient) -> None:
        """Un `artifact` en el cuerpo viaja al borrador de la interfaz."""
        use_case = FakeCreateContract()
        app.dependency_overrides[get_create_contract] = lambda: use_case
        body = _body()
        body["interfaces"][0]["artifact"] = "src/a.py"

        response = await client.post("/api/v1/contracts", json=body)

        assert response.status_code == 201
        draft = use_case.calls[0][2][0]
        assert draft.artifact == "src/a.py"

    async def test_leaves_the_artifact_of_the_draft_empty_when_it_is_missing(
        self, client: AsyncClient
    ) -> None:
        """Sin `artifact` el borrador viaja con None: lo resuelve el contrato."""
        use_case = FakeCreateContract()
        app.dependency_overrides[get_create_contract] = lambda: use_case

        await client.post("/api/v1/contracts", json=_body())

        assert use_case.calls[0][2][0].artifact is None

    async def test_returns_422_when_the_artifact_is_not_owned_by_the_producing_unit(
        self, client: AsyncClient
    ) -> None:
        """Un artefacto ajeno a la unidad productora devuelve 422, no 500."""
        app.dependency_overrides[get_create_contract] = lambda: FakeCreateContract(
            error=InterfaceArtifactNotOwnedError("u1", "src/ajeno.py")
        )

        response = await client.post("/api/v1/contracts", json=_body())

        assert response.status_code == 422


class TestCreateContractEndpointWithTheRealUseCase:
    async def test_resolves_the_artifact_with_the_real_use_case(self, client: AsyncClient) -> None:
        """La resolución real del artefacto es observable por HTTP (R4)."""
        use_case, repository = _real_create_contract()
        app.dependency_overrides[get_create_contract] = lambda: use_case

        response = await client.post("/api/v1/contracts", json=_body())

        assert response.status_code == 201
        assert response.json()["interfaces"][0]["artifact"] == "src/a.py"
        assert repository.saved is not None
        assert repository.saved.interfaces[0].artifact == "src/a.py"

    async def test_keeps_an_explicit_artifact_with_the_real_use_case(
        self, client: AsyncClient
    ) -> None:
        """Un `artifact` explícito y propio se conserva por HTTP (R4)."""
        use_case, _ = _real_create_contract()
        app.dependency_overrides[get_create_contract] = lambda: use_case
        body = _body()
        body["interfaces"][0]["artifact"] = "src/a.py"

        response = await client.post("/api/v1/contracts", json=body)

        assert response.status_code == 201
        assert response.json()["interfaces"][0]["artifact"] == "src/a.py"

    async def test_rejects_a_foreign_artifact_with_the_real_use_case(
        self, client: AsyncClient
    ) -> None:
        """Un artefacto ajeno rechaza el contrato por HTTP con 422 (R3, R20)."""
        use_case, repository = _real_create_contract()
        app.dependency_overrides[get_create_contract] = lambda: use_case
        body = _body()
        body["interfaces"][0]["artifact"] = "src/b.py"

        response = await client.post("/api/v1/contracts", json=body)

        assert response.status_code == 422
        assert repository.saved is None


class TestGetContractEndpoint:
    async def test_returns_the_contract(self, client: AsyncClient) -> None:
        """GET devuelve 200 con el contrato entero."""
        app.dependency_overrides[get_get_contract] = lambda: FakeGetContract()

        response = await client.get("/api/v1/contracts/c1")

        assert response.status_code == 200
        assert response.json()["contract_id"] == "c1"

    async def test_returns_the_artifact_of_each_interface(self, client: AsyncClient) -> None:
        """GET devuelve el artefacto declarado en cada interfaz del contrato."""
        app.dependency_overrides[get_get_contract] = lambda: FakeGetContract()

        response = await client.get("/api/v1/contracts/c1")

        assert response.json()["interfaces"][0]["artifact"] == "src/u1.py"

    async def test_returns_404_when_the_contract_does_not_exist(
        self, client: AsyncClient
    ) -> None:
        """Un contrato inexistente devuelve 404."""
        app.dependency_overrides[get_get_contract] = lambda: FakeGetContract(
            error=ContractNotFoundError("missing")
        )

        response = await client.get("/api/v1/contracts/missing")

        assert response.status_code == 404


class TestListUnitsEndpoint:
    async def test_returns_the_units_container(self, client: AsyncClient) -> None:
        """GET units devuelve el contenedor con items, total, page y per_page."""
        app.dependency_overrides[get_list_units] = lambda: FakeListUnits()

        response = await client.get("/api/v1/contracts/c1/units")

        assert response.status_code == 200
        body = response.json()
        assert [item["id"] for item in body["items"]] == ["u1"]
        assert body["total"] == 1
        assert body["page"] == 1
        assert body["per_page"] == 20

    async def test_returns_404_when_the_contract_does_not_exist(
        self, client: AsyncClient
    ) -> None:
        """Un contrato inexistente devuelve 404."""
        app.dependency_overrides[get_list_units] = lambda: FakeListUnits(
            error=ContractNotFoundError("missing")
        )

        response = await client.get("/api/v1/contracts/missing/units")

        assert response.status_code == 404


class TestReserveArtifactEndpoint:
    async def test_reserves_an_artifact(self, client: AsyncClient) -> None:
        """Reservar lo propio devuelve 200 con el artefacto reservado."""
        app.dependency_overrides[get_reserve_artifact] = lambda: FakeReserveArtifact()

        response = await client.post(
            "/api/v1/contracts/c1/units/u1/artifacts",
            json={"path": "src/a.py"},
        )

        assert response.status_code == 200
        assert response.json()["status"] == "reservado"

    async def test_returns_409_when_the_artifact_is_owned_by_another_unit(
        self, client: AsyncClient
    ) -> None:
        """Reservar un artefacto ajeno devuelve 409."""
        app.dependency_overrides[get_reserve_artifact] = lambda: FakeReserveArtifact(
            error=ArtifactNotOwnedError("u2", "src/a.py")
        )

        response = await client.post(
            "/api/v1/contracts/c1/units/u2/artifacts",
            json={"path": "src/a.py"},
        )

        assert response.status_code == 409

    async def test_returns_409_when_the_artifact_is_already_reserved(
        self, client: AsyncClient
    ) -> None:
        """Reservar un artefacto ya reservado devuelve 409."""
        app.dependency_overrides[get_reserve_artifact] = lambda: FakeReserveArtifact(
            error=ArtifactAlreadyReservedError("src/a.py")
        )

        response = await client.post(
            "/api/v1/contracts/c1/units/u1/artifacts",
            json={"path": "src/a.py"},
        )

        assert response.status_code == 409


class TestDeliverUnitEndpoint:
    async def test_delivers_a_unit(self, client: AsyncClient) -> None:
        """Entregar una unidad reservada devuelve 200."""
        app.dependency_overrides[get_deliver_unit] = lambda: FakeDeliverUnit()

        response = await client.post("/api/v1/contracts/c1/units/u1/deliver")

        assert response.status_code == 200

    async def test_returns_422_when_the_unit_is_not_reserved(self, client: AsyncClient) -> None:
        """Entregar sin reservar devuelve 422."""
        app.dependency_overrides[get_deliver_unit] = lambda: FakeDeliverUnit(
            error=UnitNotReservedError("u1")
        )

        response = await client.post("/api/v1/contracts/c1/units/u1/deliver")

        assert response.status_code == 422

    async def test_returns_409_when_the_unit_is_already_delivered(
        self, client: AsyncClient
    ) -> None:
        """Entregar dos veces devuelve 409."""
        app.dependency_overrides[get_deliver_unit] = lambda: FakeDeliverUnit(
            error=UnitAlreadyDeliveredError("u1")
        )

        response = await client.post("/api/v1/contracts/c1/units/u1/deliver")

        assert response.status_code == 409


class TestContractsRouterScope:
    def test_only_declares_get_and_post(self) -> None:
        """El router del contrato no expone PUT, PATCH ni DELETE."""
        methods = set()
        for route in router.routes:
            methods.update(getattr(route, "methods", set()) or set())

        assert methods <= ALLOWED_METHODS
