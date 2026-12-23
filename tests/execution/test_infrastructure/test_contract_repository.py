"""Tests del repositorio SQLAlchemy del contrato contra SQLite in-memory."""
from datetime import datetime, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.value_objects.artifact_status import (
    FREE_STATUS,
    ArtifactStatus,
)
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import (
    PENDING_UNIT_STATUS,
    UnitStatus,
)
from coetus.execution.infrastructure.persistence.models import (
    ContractArtifactModel,
    ContractModel,
)
from coetus.execution.infrastructure.repositories.contract_repository import (
    SQLAlchemyContractRepository,
)


def _unit(unit_id: str, paths: list[str], agent_id: str = "a1") -> Unit:
    """Construye una unidad con sus artefactos libres."""
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id=agent_id,
        artifacts=[
            Artifact(path=path, unit_id=unit_id, status=ArtifactStatus(FREE_STATUS))
            for path in paths
        ],
        depends_on=[],
        criterion="pasa el test",
        status=UnitStatus(PENDING_UNIT_STATUS),
    )


def _contract(contract_id: str = "c1") -> Contract:
    """Construye un contrato de dos unidades y una interfaz."""
    now = datetime.now(timezone.utc)
    return Contract(
        id=contract_id,
        task_id="t1",
        team_id="team-1",
        member_ids=["a1", "a2"],
        units=[
            _unit("u1", ["src/a.py", "tests/test_a.py"], agent_id="a1"),
            _unit("u2", ["src/b.py"], agent_id="a2"),
        ],
        interfaces=[
            InterfaceDeclaration(
                signature="create_user(email) -> UserId",
                produces="u1",
                consumes="u2",
            )
        ],
        handoff_log=[],
        created_at=now,
        updated_at=now,
    )


class TestSQLAlchemyContractRepository:
    async def test_saves_and_reconstructs_the_aggregate(self, db_session: AsyncSession) -> None:
        """El contrato guardado se recupera con sus unidades, artefactos e interfaces."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())

        found = await repository.find_by_id("c1")

        assert found is not None
        assert [unit.id for unit in found.units] == ["u1", "u2"]
        assert found.units[0].artifacts[0].path == "src/a.py"
        assert found.units[0].artifacts[0].status.value == FREE_STATUS
        assert found.units[0].status.value == PENDING_UNIT_STATUS
        assert found.interfaces[0].produces == "u1"
        assert found.handoff_log == []
        assert found.member_ids == ["a1", "a2"]

    async def test_returns_none_for_an_unknown_contract(self, db_session: AsyncSession) -> None:
        """Un contrato desconocido no devuelve nada."""
        repository = SQLAlchemyContractRepository(db_session)

        assert await repository.find_by_id("missing") is None

    async def test_finds_a_unit(self, db_session: AsyncSession) -> None:
        """find_unit devuelve la unidad con sus artefactos."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())

        unit = await repository.find_unit("c1", "u2")

        assert unit is not None
        assert unit.id == "u2"
        assert unit.agent_id == "a2"
        assert [artifact.path for artifact in unit.artifacts] == ["src/b.py"]

    async def test_reserves_only_while_the_artifact_is_free(self, db_session: AsyncSession) -> None:
        """La reserva guardada gana la primera vez y pierde la segunda."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())

        first = await repository.reserve_artifact("c1", "u1", "src/a.py")
        second = await repository.reserve_artifact("c1", "u1", "src/a.py")

        assert first is True
        assert second is False
        found = await repository.find_by_id("c1")
        assert found.units[0].artifact("src/a.py").status.value == "reservado"

    async def test_delivers_only_when_every_artifact_is_reserved(
        self, db_session: AsyncSession
    ) -> None:
        """La entrega exige todos los artefactos reservados."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())

        refused = await repository.deliver_unit("c1", "u1", "u1 entregada por a1: src/a.py")
        assert refused is False

        await repository.reserve_artifact("c1", "u1", "src/a.py")
        await repository.reserve_artifact("c1", "u1", "tests/test_a.py")
        line = "u1 entregada por a1: src/a.py, tests/test_a.py"
        delivered = await repository.deliver_unit("c1", "u1", line)

        assert delivered is True
        found = await repository.find_by_id("c1")
        unit = found.find_unit("u1")
        assert unit.status.value == "entregada"
        assert all(artifact.status.value == "entregado" for artifact in unit.artifacts)
        assert found.handoff_log == [line]

    async def test_rejects_a_second_artifact_with_the_same_path(
        self, db_session: AsyncSession
    ) -> None:
        """El UNIQUE (contract_id, path) impide dos dueños del mismo artefacto."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())
        db_session.add(
            ContractArtifactModel(
                id="dup",
                contract_id="c1",
                unit_id="u2",
                path="src/a.py",
                status=FREE_STATUS,
            )
        )

        with pytest.raises(IntegrityError):
            await db_session.flush()

    async def test_paginates_units(self, db_session: AsyncSession) -> None:
        """list_units y count_units respetan el orden y la paginación."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())

        assert await repository.count_units("c1") == 2
        first_page = await repository.list_units("c1", limit=1, offset=0)
        second_page = await repository.list_units("c1", limit=1, offset=1)

        assert [unit.id for unit in first_page] == ["u1"]
        assert [unit.id for unit in second_page] == ["u2"]


class TestSQLAlchemyContractRepositoryInterfaceArtifact:
    async def test_the_interface_artifact_survives_the_round_trip(
        self, db_session: AsyncSession
    ) -> None:
        """El artefacto de la interfaz se guarda y se reconstruye con el contrato."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())

        found = await repository.find_by_id("c1")

        assert found is not None
        assert found.interfaces[0].artifact == "src/a.py"

    async def test_reads_a_contract_saved_without_the_artifact_key(
        self, db_session: AsyncSession
    ) -> None:
        """Un contrato guardado antes de esta feature se lee y resuelve su artefacto."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())
        model = (
            await db_session.execute(
                select(ContractModel).where(ContractModel.id == "c1")
            )
        ).scalar_one()
        model.interfaces = [
            {
                "signature": "create_user(email) -> UserId",
                "produces": "u1",
                "consumes": "u2",
            }
        ]
        await db_session.flush()

        found = await repository.find_by_id("c1")

        assert found is not None
        assert found.interfaces[0].artifact == "src/a.py"


class TestSQLAlchemyContractRepositoryRelease:
    async def test_releases_the_reserved_artifacts_and_writes_the_line(
        self, db_session: AsyncSession
    ) -> None:
        """La liberación pasa los reservados a libre y añade la línea al handoff."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())
        await repository.reserve_artifact("c1", "u1", "src/a.py")
        await repository.reserve_artifact("c1", "u1", "tests/test_a.py")

        lines = await repository.release_reserved_artifacts("c1")

        assert lines == ["u1 liberada: src/a.py, tests/test_a.py"]
        found = await repository.find_by_id("c1")
        unit = found.find_unit("u1")
        assert all(artifact.status.value == FREE_STATUS for artifact in unit.artifacts)
        assert unit.status.value == PENDING_UNIT_STATUS
        assert found.handoff_log == ["u1 liberada: src/a.py, tests/test_a.py"]

    async def test_does_not_touch_a_delivered_unit(self, db_session: AsyncSession) -> None:
        """Los artefactos de una unidad entregada siguen entregados."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())
        await repository.reserve_artifact("c1", "u2", "src/b.py")
        await repository.deliver_unit("c1", "u2", "u2 entregada por a2: src/b.py")
        await repository.reserve_artifact("c1", "u1", "src/a.py")

        lines = await repository.release_reserved_artifacts("c1")

        assert lines == ["u1 liberada: src/a.py"]
        found = await repository.find_by_id("c1")
        assert found.find_unit("u2").artifacts[0].status.value == "entregado"
        assert found.handoff_log == [
            "u2 entregada por a2: src/b.py",
            "u1 liberada: src/a.py",
        ]

    async def test_returns_nothing_when_there_is_nothing_reserved(
        self, db_session: AsyncSession
    ) -> None:
        """Sin reservas no hay líneas ni cambios en el handoff."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())

        assert await repository.release_reserved_artifacts("c1") == []
        found = await repository.find_by_id("c1")
        assert found.handoff_log == []
        assert found.units[0].artifacts[0].status.value == FREE_STATUS

    async def test_returns_nothing_for_an_unknown_contract(self, db_session: AsyncSession) -> None:
        """Un contrato desconocido no libera nada."""
        repository = SQLAlchemyContractRepository(db_session)

        assert await repository.release_reserved_artifacts("missing") == []


class TestSQLAlchemyContractRepositoryUnitTitles:
    async def test_lists_the_titles_of_several_contracts_in_one_call(
        self, db_session: AsyncSession
    ) -> None:
        """Los títulos de las unidades de dos contratos llegan en una sola llamada, en orden."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())
        await repository.save(_contract(contract_id="c2"))

        titles = await repository.list_unit_titles(["c1", "c2"])

        assert [(title.contract_id, title.unit_id) for title in titles] == [
            ("c1", "u1"),
            ("c1", "u2"),
            ("c2", "u1"),
            ("c2", "u2"),
        ]
        assert [title.title for title in titles] == [
            "unidad u1",
            "unidad u2",
            "unidad u1",
            "unidad u2",
        ]

    async def test_a_contract_without_units_contributes_no_rows(
        self, db_session: AsyncSession
    ) -> None:
        """Un contrato guardado sin unidades no aporta ninguna fila."""
        repository = SQLAlchemyContractRepository(db_session)
        empty = _contract(contract_id="c2")
        empty.units = []
        empty.interfaces = []
        await repository.save(_contract())
        await repository.save(empty)

        titles = await repository.list_unit_titles(["c2"])

        assert titles == []

    async def test_an_unknown_contract_invents_no_title(self, db_session: AsyncSession) -> None:
        """Un identificador inexistente no inventa títulos y no falla."""
        repository = SQLAlchemyContractRepository(db_session)
        await repository.save(_contract())

        assert await repository.list_unit_titles(["missing"]) == []
