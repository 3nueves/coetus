"""Tests de las reglas del borrador de contrato, devueltas como problemas."""
import ast
import inspect
from datetime import datetime, timezone
from pathlib import Path

import pytest

from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.services import contract_draft, contract_rules
from coetus.execution.domain.services.contract_draft import collect_contract_problems
from coetus.execution.domain.value_objects.artifact_status import FREE_STATUS, ArtifactStatus
from coetus.execution.domain.value_objects.contract_problem import (
    RULE_AGENT_NOT_IN_TEAM,
    RULE_CYCLIC_DEPENDENCY,
    RULE_DUPLICATE_ARTIFACT_OWNER,
    RULE_DUPLICATE_UNIT,
    RULE_EMPTY_CRITERION,
    RULE_EMPTY_UNITS,
    RULE_INTERFACE_ARTIFACT_NOT_OWNED,
    RULE_UNIT_WITHOUT_ARTIFACTS,
    RULE_UNKNOWN_DEPENDENCY,
    RULE_UNKNOWN_INTERFACE_UNIT,
)
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import (
    PENDING_UNIT_STATUS,
    UnitStatus,
)

FORBIDDEN_IMPORTS = ("sqlalchemy", "httpx", "structlog", "logging", "fastapi")
MEMBER_IDS = ["a1", "a2"]
DELEGATED_RULES = (
    "assert_unique_artifact_owners",
    "assert_known_dependencies",
    "assert_acyclic_dependencies",
)


def _unit(
    unit_id: str,
    paths: list[str],
    agent_id: str = "a1",
    depends_on: list[str] | None = None,
    title: str | None = None,
    criterion: str = "pytest tests",
) -> Unit:
    """Construye una unidad del borrador con sus artefactos y dependencias."""
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}" if title is None else title,
        agent_id=agent_id,
        artifacts=[
            Artifact(path=path, unit_id=unit_id, status=ArtifactStatus(FREE_STATUS))
            for path in paths
        ],
        depends_on=list(depends_on or []),
        criterion=criterion,
        status=UnitStatus(PENDING_UNIT_STATUS),
    )


def _interface(
    produces: str = "u1",
    consumes: str = "u2",
    artifact: str = "",
    signature: str = "create_user(email) -> UserId",
) -> InterfaceDeclaration:
    """Construye una interfaz declarada en el borrador."""
    return InterfaceDeclaration(
        signature=signature,
        produces=produces,
        consumes=consumes,
        artifact=artifact,
    )


def _rules(problems: list) -> list[str]:
    """Las reglas incumplidas, en orden."""
    return [problem.rule for problem in problems]


class TestContractDraftProblems:
    def test_reports_an_empty_draft(self) -> None:
        """Un borrador sin unidades devuelve el problema de contrato vacío, sin lanzar."""
        problems = collect_contract_problems([], [], MEMBER_IDS)

        assert _rules(problems) == [RULE_EMPTY_UNITS]
        assert problems[0].detail
        assert problems[0].unit_id == ""
        assert problems[0].artifact == ""

    def test_reports_a_repeated_unit_id(self) -> None:
        """Dos unidades con el mismo identificador devuelven un problema con ese id."""
        units = [_unit("u1", ["src/a.py"]), _unit("u1", ["src/b.py"])]

        problems = collect_contract_problems(units, [], MEMBER_IDS)

        assert _rules(problems) == [RULE_DUPLICATE_UNIT]
        assert problems[0].unit_id == "u1"
        assert "u1" in problems[0].detail

    @pytest.mark.parametrize(
        "unit",
        [_unit("u1", ["src/a.py"], title="   "), _unit("u1", ["src/a.py"], criterion=" ")],
    )
    def test_reports_a_unit_without_a_title_or_a_criterion(self, unit: Unit) -> None:
        """Una unidad sin título o sin criterio devuelve un problema con esa unidad."""
        problems = collect_contract_problems([unit], [], MEMBER_IDS)

        assert _rules(problems) == [RULE_EMPTY_CRITERION]
        assert problems[0].unit_id == "u1"
        assert "u1" in problems[0].detail

    def test_reports_a_unit_without_artifacts(self) -> None:
        """Una unidad sin ningún artefacto devuelve un problema con esa unidad."""
        problems = collect_contract_problems([_unit("u1", [])], [], MEMBER_IDS)

        assert _rules(problems) == [RULE_UNIT_WITHOUT_ARTIFACTS]
        assert problems[0].unit_id == "u1"

    def test_reports_an_artifact_with_two_owners(self) -> None:
        """Un artefacto reclamado por dos unidades devuelve un problema con ese artefacto."""
        units = [_unit("u1", ["src/a.py"]), _unit("u2", ["src/a.py"], agent_id="a2")]

        problems = collect_contract_problems(units, [], MEMBER_IDS)

        assert _rules(problems) == [RULE_DUPLICATE_ARTIFACT_OWNER]
        assert problems[0].artifact == "src/a.py"
        assert "src/a.py" in problems[0].detail

    def test_reports_a_unit_assigned_to_an_agent_outside_the_team(self) -> None:
        """Una unidad asignada a un agente ajeno al equipo devuelve un problema con ese agente."""
        problems = collect_contract_problems(
            [_unit("u1", ["src/a.py"], agent_id="ajeno")], [], MEMBER_IDS
        )

        assert _rules(problems) == [RULE_AGENT_NOT_IN_TEAM]
        assert problems[0].unit_id == "u1"
        assert "ajeno" in problems[0].detail

    def test_reports_an_unknown_dependency(self) -> None:
        """Depender de una unidad que no está en el borrador devuelve un problema con esa unidad."""
        problems = collect_contract_problems(
            [_unit("u1", ["src/a.py"], depends_on=["fantasma"])], [], MEMBER_IDS
        )

        assert _rules(problems) == [RULE_UNKNOWN_DEPENDENCY]
        assert problems[0].unit_id == "u1"
        assert "fantasma" in problems[0].detail

    def test_reports_a_self_dependency(self) -> None:
        """Depender de sí misma devuelve un problema con esa unidad, sin lanzar."""
        problems = collect_contract_problems(
            [_unit("u1", ["src/a.py"], depends_on=["u1"])], [], MEMBER_IDS
        )

        assert _rules(problems) == [RULE_UNKNOWN_DEPENDENCY]
        assert problems[0].unit_id == "u1"

    def test_reports_a_cycle(self) -> None:
        """Un ciclo de dependencias devuelve un problema con una de las unidades del ciclo."""
        units = [
            _unit("u1", ["src/a.py"], depends_on=["u2"]),
            _unit("u2", ["src/b.py"], agent_id="a2", depends_on=["u1"]),
        ]

        problems = collect_contract_problems(units, [], MEMBER_IDS)

        assert _rules(problems) == [RULE_CYCLIC_DEPENDENCY]
        assert problems[0].unit_id in {"u1", "u2"}
        assert problems[0].detail

    def test_reports_an_interface_to_an_unknown_unit(self) -> None:
        """Una interfaz que referencia una unidad que no está devuelve un problema con esa unidad."""
        units = [_unit("u1", ["src/a.py"]), _unit("u2", ["src/b.py"], agent_id="a2")]
        interfaces = [_interface(produces="u1", consumes="u9")]

        problems = collect_contract_problems(units, interfaces, MEMBER_IDS)

        assert _rules(problems) == [RULE_UNKNOWN_INTERFACE_UNIT]
        assert problems[0].unit_id == "u9"

    def test_reports_an_interface_artifact_of_another_unit(self) -> None:
        """Una interfaz con artefacto ajeno a la productora devuelve un problema con ambos."""
        units = [_unit("u1", ["src/a.py"]), _unit("u2", ["src/b.py"], agent_id="a2")]
        interfaces = [_interface(produces="u1", consumes="u2", artifact="src/b.py")]

        problems = collect_contract_problems(units, interfaces, MEMBER_IDS)

        assert _rules(problems) == [RULE_INTERFACE_ARTIFACT_NOT_OWNED]
        assert problems[0].unit_id == "u1"
        assert problems[0].artifact == "src/b.py"

    def test_returns_no_problems_for_a_valid_draft(self) -> None:
        """Un borrador que cumple todas las reglas no devuelve ningún problema."""
        units = [
            _unit("u1", ["src/a.py"]),
            _unit("u2", ["src/b.py"], agent_id="a2", depends_on=["u1"]),
        ]

        problems = collect_contract_problems(units, [_interface()], MEMBER_IDS)

        assert problems == []

    def test_returns_every_broken_rule_not_only_the_first(self) -> None:
        """Un borrador con tres reglas rotas devuelve los tres problemas, no solo el primero."""
        units = [
            _unit("u1", []),
            _unit("u2", ["src/b.py"], agent_id="ajeno"),
            _unit("u3", ["src/c.py"], depends_on=["fantasma"]),
        ]

        problems = collect_contract_problems(units, [], MEMBER_IDS)

        assert _rules(problems) == [
            RULE_UNIT_WITHOUT_ARTIFACTS,
            RULE_AGENT_NOT_IN_TEAM,
            RULE_UNKNOWN_DEPENDENCY,
        ]
        assert len(problems) == 3


def _drafts() -> dict[str, tuple[list[Unit], list[InterfaceDeclaration]]]:
    """Tabla de borradores: uno válido y uno por cada regla que puede romperse."""
    valid_units = [
        _unit("u1", ["src/a.py"]),
        _unit("u2", ["src/b.py"], agent_id="a2", depends_on=["u1"]),
    ]
    valid_interfaces = [_interface(produces="u1", consumes="u2", artifact="src/a.py")]
    return {
        "valid": (valid_units, valid_interfaces),
        "empty": ([], []),
        "repeated_unit": ([_unit("u1", ["src/a.py"]), _unit("u1", ["src/b.py"])], []),
        "empty_criterion": ([_unit("u1", ["src/a.py"], criterion="")], []),
        "without_artifacts": ([_unit("u1", [])], []),
        "shared_artifact": (
            [_unit("u1", ["src/a.py"]), _unit("u2", ["src/a.py"], agent_id="a2")],
            [],
        ),
        "agent_outside_team": ([_unit("u1", ["src/a.py"], agent_id="ajeno")], []),
        "unknown_dependency": ([_unit("u1", ["src/a.py"], depends_on=["fantasma"])], []),
        "cycle": (
            [
                _unit("u1", ["src/a.py"], depends_on=["u2"]),
                _unit("u2", ["src/b.py"], agent_id="a2", depends_on=["u1"]),
            ],
            [],
        ),
        "unknown_interface_unit": (
            valid_units,
            [_interface(produces="u1", consumes="u9")],
        ),
        "interface_artifact_of_another_unit": (
            valid_units,
            [_interface(produces="u1", consumes="u2", artifact="src/b.py")],
        ),
    }


def _can_be_built(
    units: list[Unit],
    interfaces: list[InterfaceDeclaration],
) -> bool:
    """Intenta construir el contrato con ese borrador: True si el agregado lo acepta."""
    now = datetime.now(timezone.utc)
    try:
        Contract(
            id="c1",
            task_id="t1",
            team_id="team-1",
            member_ids=list(MEMBER_IDS),
            units=list(units),
            interfaces=list(interfaces),
            handoff_log=[],
            created_at=now,
            updated_at=now,
        )
    except Exception:
        return False
    return True


class TestContractDraftEquivalence:
    @pytest.mark.parametrize("name", sorted(_drafts()))
    def test_the_problems_are_empty_if_and_only_if_the_contract_can_be_built(
        self,
        name: str,
    ) -> None:
        """Los problemas están vacíos si y solo si el contrato se construye y toda unidad tiene artefacto."""
        units, interfaces = _drafts()[name]

        problems = collect_contract_problems(units, interfaces, MEMBER_IDS)
        buildable = _can_be_built(units, interfaces) and all(
            unit.artifact_paths() for unit in units
        )

        assert (problems == []) is buildable


class TestContractDraftRulesPurity:
    def test_the_collector_is_not_a_coroutine(self) -> None:
        """El colector es una función síncrona, no una corrutina."""
        assert inspect.iscoroutinefunction(collect_contract_problems) is False

    def test_the_module_does_not_import_frameworks_or_logging(self) -> None:
        """El módulo del colector no importa frameworks, drivers ni logging."""
        source = Path(contract_draft.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        names: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
        assert [name for name in names if name.split(".")[0] in FORBIDDEN_IMPORTS] == []

    def test_the_collector_delegates_to_the_existing_contract_rules(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """El colector llama a las tres funciones puras del contrato, no las reimplementa."""
        calls: list[str] = []

        def _spy_on(name: str) -> None:
            original = getattr(contract_rules, name)

            def spy(units: list[Unit]) -> None:
                calls.append(name)
                original(units)

            monkeypatch.setattr(contract_rules, name, spy)

        for name in DELEGATED_RULES:
            _spy_on(name)

        units = [_unit("u1", ["src/a.py"]), _unit("u2", ["src/b.py"], agent_id="a2")]

        assert collect_contract_problems(units, [], MEMBER_IDS) == []
        assert calls == list(DELEGATED_RULES)
