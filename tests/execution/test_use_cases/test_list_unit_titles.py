"""Tests de la query que lee los títulos de las unidades de varios contratos."""
from coetus.execution.application.dtos.unit_title_dto import UnitTitleDTO
from coetus.execution.application.interfaces.contract_repository import ContractRepository
from coetus.execution.application.queries.list_unit_titles import ListUnitTitles


class FakeContractRepository(ContractRepository):
    """Repositorio de contratos de prueba: apunta lo que recibe y devuelve sus títulos."""

    def __init__(self, titles: list[UnitTitleDTO] | None = None) -> None:
        self.titles = list(titles or [])
        self.calls: list[list[str]] = []

    async def list_unit_titles(self, contract_ids) -> list[UnitTitleDTO]:
        """Registra la llamada y devuelve los títulos de los contratos pedidos."""
        self.calls.append(list(contract_ids))
        wanted = set(contract_ids)
        return [title for title in self.titles if title.contract_id in wanted]

    async def save(self, contract) -> None:
        """No se usa: la query solo lee."""

    async def find_by_id(self, contract_id: str):
        """No se usa en esta query."""
        return None

    async def find_unit(self, contract_id: str, unit_id: str):
        """No se usa en esta query."""
        return None

    async def reserve_artifact(self, contract_id: str, unit_id: str, path: str) -> bool:
        """No se usa: la query solo lee."""
        return False

    async def deliver_unit(self, contract_id: str, unit_id: str, handoff_line: str) -> bool:
        """No se usa: la query solo lee."""
        return False

    async def release_reserved_artifacts(self, contract_id: str) -> list[str]:
        """No se usa: la query solo lee."""
        return []

    async def list_units(self, contract_id: str, limit: int, offset: int) -> list:
        """No se usa en esta query."""
        return []

    async def count_units(self, contract_id: str) -> int:
        """No se usa en esta query."""
        return 0


class TestListUnitTitles:
    async def test_deduplicates_and_sorts_before_a_single_call(self) -> None:
        """Dos veces el mismo contrato viaja una sola vez, ordenado, en UNA llamada."""
        titles = [
            UnitTitleDTO(contract_id="c1", unit_id="u1", title="Sumar"),
            UnitTitleDTO(contract_id="c2", unit_id="u9", title="Restar"),
        ]
        fake = FakeContractRepository(titles)

        result = await ListUnitTitles(contract_repository=fake).execute(["c2", "c1", "c2"])

        assert fake.calls == [["c1", "c2"]]
        assert [(title.contract_id, title.unit_id) for title in result] == [
            ("c1", "u1"),
            ("c2", "u9"),
        ]

    async def test_returns_one_title_per_unit_of_the_requested_contracts(self) -> None:
        """Devuelve un título por unidad de los contratos pedidos."""
        titles = [
            UnitTitleDTO(contract_id="c1", unit_id="u1", title="Sumar"),
            UnitTitleDTO(contract_id="c1", unit_id="u2", title="Restar"),
            UnitTitleDTO(contract_id="c2", unit_id="u3", title="Multiplicar"),
        ]
        fake = FakeContractRepository(titles)

        result = await ListUnitTitles(contract_repository=fake).execute(["c1"])

        assert [title.title for title in result] == ["Sumar", "Restar"]

    async def test_without_contracts_it_does_not_call_the_repository(self) -> None:
        """Sin contratos devuelve la lista vacía sin tocar el repositorio."""
        fake = FakeContractRepository()

        result = await ListUnitTitles(contract_repository=fake).execute([])

        assert result == []
        assert fake.calls == []
