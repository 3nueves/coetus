"""Tests HTTP del endpoint del borrador de contrato."""
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from coetus.execution.application.commands.create_contract import CreateContract
from coetus.execution.application.dtos.contract_draft_result import (
    ContractDraftResult,
    ProblemResult,
)
from coetus.execution.application.dtos.unit_draft import InterfaceDraft, UnitDraft
from coetus.execution.application.exceptions import ContractDraftUnavailableError
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.exceptions.contract import TaskNotComposedError
from coetus.execution.domain.value_objects.contract_problem import RULE_UNIT_WITHOUT_ARTIFACTS
from coetus.execution.infrastructure.presentation.deps import (
    get_create_contract,
    get_draft_contract,
)
from coetus.execution.infrastructure.presentation.routes import router
from coetus.main import app
from coetus.tasks.domain.exceptions.task import TaskNotFoundError

ALLOWED_METHODS = {"GET", "POST"}
DRAFT_PATH = "/api/v1/contracts/draft"
DRAFT_ONLY_FIELDS = {"team_id", "member_ids", "valid", "problems"}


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


def _valid_result() -> ContractDraftResult:
    """El borrador válido que propone el modelo: dos unidades y una interfaz."""
    return ContractDraftResult(
        task_id="t1",
        team_id="team-1",
        member_ids=["a1", "a2"],
        units=[
            UnitDraft(
                id="u1",
                title="dominio",
                agent_id="a1",
                artifacts=["src/a.py"],
                depends_on=[],
                criterion="pytest tests",
            ),
            UnitDraft(
                id="u2",
                title="tests",
                agent_id="a2",
                artifacts=["src/b.py"],
                depends_on=["u1"],
                criterion="pytest tests",
            ),
        ],
        interfaces=[
            InterfaceDraft(
                signature="create_user(email) -> UserId",
                produces="u1",
                consumes="u2",
                artifact="src/a.py",
            )
        ],
        problems=[],
    )


def _invalid_result() -> ContractDraftResult:
    """El borrador que incumple una regla: una unidad sin artefactos."""
    return ContractDraftResult(
        task_id="t1",
        team_id="team-1",
        member_ids=["a1", "a2"],
        units=[
            UnitDraft(
                id="u1",
                title="dominio",
                agent_id="a1",
                artifacts=[],
                depends_on=[],
                criterion="pytest tests",
            )
        ],
        interfaces=[],
        problems=[
            ProblemResult(
                rule=RULE_UNIT_WITHOUT_ARTIFACTS,
                unit_id="u1",
                artifact="",
                detail="la unidad u1 no declara ningún artefacto",
            )
        ],
    )


class FakeDraftContract:
    """Query del borrador de prueba."""

    def __init__(
        self,
        result: ContractDraftResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self.result = result if result is not None else _valid_result()
        self.error = error
        self.calls: list[tuple[str, str]] = []

    async def execute(self, task_id: str, hints: str = "") -> ContractDraftResult:
        """Registra la llamada y devuelve el borrador prefijado o lanza el error indicado."""
        self.calls.append((task_id, hints))
        if self.error is not None:
            raise self.error
        return self.result


class _StubTaskReader:
    """Lector de tareas mínimo: el caso de uso real solo comprueba que la tarea existe."""

    async def find_task(self, task_id: str) -> object:
        """Devuelve una tarea existente."""
        return object()


class _StubTeamReader:
    """Lector de equipos mínimo: devuelve el equipo de la tarea."""

    async def find_team_for_task(self, task_id: str) -> object:
        """Devuelve un equipo con los dos miembros del borrador."""
        return type("Team", (), {"id": "team-1", "member_ids": ["a1", "a2"]})()


class _CapturingContractRepository:
    """Repositorio de contrato mínimo: guarda lo que el dominio normalizó."""

    def __init__(self) -> None:
        self.saved: Contract | None = None

    async def save(self, contract: Contract) -> None:
        """Registra el contrato ya normalizado."""
        self.saved = contract


def _real_create_contract() -> tuple[CreateContract, _CapturingContractRepository]:
    """El caso de uso real de creación, cableado con lectores y repositorio mínimos."""
    repository = _CapturingContractRepository()
    return (
        CreateContract(
            task_reader=_StubTaskReader(),
            team_reader=_StubTeamReader(),
            contract_repository=repository,
        ),
        repository,
    )


def _draft_route():
    """La ruta del borrador dentro del router del contrato."""
    return next(
        route for route in router.routes if getattr(route, "path", "") == DRAFT_PATH
    )


def _dependency_names(dependant) -> set[str]:
    """Los nombres de todas las dependencias de una ruta, recursivamente."""
    names: set[str] = set()
    for sub in dependant.dependencies:
        names.add(getattr(sub.call, "__name__", ""))
        names |= _dependency_names(sub)
    return names


class TestDraftContractEndpoint:
    async def test_returns_200_with_the_draft(self, client: AsyncClient) -> None:
        """POST /draft devuelve 200 con el borrador de la tarea y su equipo."""
        use_case = FakeDraftContract()
        app.dependency_overrides[get_draft_contract] = lambda: use_case

        response = await client.post(DRAFT_PATH, json={"task_id": "t1"})

        assert response.status_code == 200
        body = response.json()
        assert body["task_id"] == "t1"
        assert [unit["id"] for unit in body["units"]] == ["u1", "u2"]
        assert [interface["signature"] for interface in body["interfaces"]] == [
            "create_user(email) -> UserId"
        ]
        assert use_case.calls == [("t1", "")]

    async def test_the_units_have_the_shape_of_the_contract_body(
        self,
        client: AsyncClient,
    ) -> None:
        """Cada unidad lleva id, title, agent_id, artifacts como rutas, depends_on y criterion."""
        app.dependency_overrides[get_draft_contract] = lambda: FakeDraftContract()

        response = await client.post(DRAFT_PATH, json={"task_id": "t1"})

        body = response.json()
        assert body["units"][0] == {
            "id": "u1",
            "title": "dominio",
            "agent_id": "a1",
            "artifacts": ["src/a.py"],
            "depends_on": [],
            "criterion": "pytest tests",
        }
        assert body["units"][1]["depends_on"] == ["u1"]
        assert body["interfaces"][0] == {
            "signature": "create_user(email) -> UserId",
            "produces": "u1",
            "consumes": "u2",
            "artifact": "src/a.py",
        }

    async def test_returns_the_team_of_the_task(self, client: AsyncClient) -> None:
        """El borrador devuelve el identificador del equipo compuesto y el de sus miembros."""
        app.dependency_overrides[get_draft_contract] = lambda: FakeDraftContract()

        response = await client.post(DRAFT_PATH, json={"task_id": "t1"})

        body = response.json()
        assert body["team_id"] == "team-1"
        assert body["member_ids"] == ["a1", "a2"]

    async def test_returns_valid_true_without_problems(self, client: AsyncClient) -> None:
        """Un borrador sin problemas sale válido y con la lista de problemas vacía."""
        app.dependency_overrides[get_draft_contract] = lambda: FakeDraftContract()

        response = await client.post(DRAFT_PATH, json={"task_id": "t1"})

        assert response.status_code == 200
        assert response.json()["valid"] is True
        assert response.json()["problems"] == []

    async def test_returns_200_with_the_problems_when_the_draft_is_invalid(
        self,
        client: AsyncClient,
    ) -> None:
        """Un borrador con problemas se devuelve con 200 y marcado, no como error opaco."""
        app.dependency_overrides[get_draft_contract] = lambda: FakeDraftContract(
            _invalid_result()
        )

        response = await client.post(DRAFT_PATH, json={"task_id": "t1"})

        assert response.status_code == 200
        body = response.json()
        assert body["valid"] is False
        assert body["problems"] == [
            {
                "rule": RULE_UNIT_WITHOUT_ARTIFACTS,
                "unit_id": "u1",
                "artifact": "",
                "detail": "la unidad u1 no declara ningún artefacto",
            }
        ]

    async def test_passes_the_hints_of_the_human(self, client: AsyncClient) -> None:
        """Las pistas del humano viajan al caso de uso del borrador."""
        use_case = FakeDraftContract()
        app.dependency_overrides[get_draft_contract] = lambda: use_case

        await client.post(DRAFT_PATH, json={"task_id": "t1", "hints": "dos unidades"})

        assert use_case.calls == [("t1", "dos unidades")]


class TestDraftContractEndpointErrors:
    async def test_returns_404_when_the_task_does_not_exist(self, client: AsyncClient) -> None:
        """Una tarea inexistente devuelve 404."""
        app.dependency_overrides[get_draft_contract] = lambda: FakeDraftContract(
            error=TaskNotFoundError("missing")
        )

        response = await client.post(DRAFT_PATH, json={"task_id": "missing"})

        assert response.status_code == 404

    async def test_returns_409_when_the_task_has_no_team(self, client: AsyncClient) -> None:
        """Una tarea sin equipo compuesto devuelve 409."""
        app.dependency_overrides[get_draft_contract] = lambda: FakeDraftContract(
            error=TaskNotComposedError("t1")
        )

        response = await client.post(DRAFT_PATH, json={"task_id": "t1"})

        assert response.status_code == 409

    async def test_returns_502_when_the_model_is_unavailable(self, client: AsyncClient) -> None:
        """Un redactor que no responde devuelve 502 con un mensaje, sin el crudo del modelo."""
        app.dependency_overrides[get_draft_contract] = lambda: FakeDraftContract(
            error=ContractDraftUnavailableError("respuesta inválida del redactor: 'choices'")
        )

        response = await client.post(DRAFT_PATH, json={"task_id": "t1"})

        assert response.status_code == 502
        assert response.json()["detail"].strip()
        assert "choices" not in response.text


class TestDraftContractEndpointNoPersistence:
    async def test_does_not_persist_the_draft(self, client: AsyncClient) -> None:
        """El borrador no se persiste: la ruta no depende del repositorio de contratos."""
        names = _dependency_names(_draft_route().dependant)
        app.dependency_overrides[get_draft_contract] = lambda: FakeDraftContract()

        response = await client.post(DRAFT_PATH, json={"task_id": "t1"})

        assert "get_contract_repository" not in names
        assert "get_db_session" in names
        assert response.status_code == 200
        assert "contract_id" not in response.json()


class TestTheDraftCanBeCreatedAsAContract:
    async def test_the_draft_can_be_posted_to_the_contract_endpoint(
        self,
        client: AsyncClient,
    ) -> None:
        """Un borrador sin problemas se puede postear tal cual al endpoint del contrato (201)."""
        app.dependency_overrides[get_draft_contract] = lambda: FakeDraftContract()
        draft = (await client.post(DRAFT_PATH, json={"task_id": "t1"})).json()
        body = {
            key: value for key, value in draft.items() if key not in DRAFT_ONLY_FIELDS
        }
        use_case, repository = _real_create_contract()
        app.dependency_overrides[get_create_contract] = lambda: use_case

        response = await client.post("/api/v1/contracts", json=body)

        assert response.status_code == 201
        assert repository.saved is not None
        assert [unit.id for unit in repository.saved.units] == ["u1", "u2"]
        assert repository.saved.interfaces[0].artifact == "src/a.py"


class TestContractsDraftRouterScope:
    def test_the_router_still_only_declares_get_and_post(self) -> None:
        """El router del contrato sigue sin exponer PUT, PATCH ni DELETE."""
        methods = set()
        for route in router.routes:
            methods.update(getattr(route, "methods", set()) or set())

        assert methods <= ALLOWED_METHODS

    def test_the_draft_route_is_declared_before_the_parameterised_ones(self) -> None:
        """La ruta del borrador se declara antes que las rutas con parámetros."""
        paths = [getattr(route, "path", "") for route in router.routes]

        assert paths.index(DRAFT_PATH) < paths.index("/api/v1/contracts/{contract_id}")
