"""Tests de las reglas puras de la reparación: niveles, candidatos y presupuesto."""
import ast
import inspect
from datetime import datetime, timezone
from pathlib import Path

import pytest

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.execution.domain.services import repair
from coetus.execution.domain.services.repair import (
    INTERFACE_FAILURE_EXIT_CODE,
    budget_exhausted,
    is_interface_failure,
    next_best_agent,
    next_level,
    recompose_unit,
    retries_used,
    unit_level,
)
from coetus.execution.domain.value_objects.unit_attempt import (
    CHANGE_AGENT,
    ORIGINAL_ATTEMPT,
    RETRY_WITH_CONTEXT,
    UnitAttempt,
)
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.exceptions.team import UncoveredHardArchetypeError

REPAIR_MODULE = Path(inspect.getfile(repair))
FORBIDDEN_IMPORTS = ("sqlalchemy", "httpx", "structlog", "logging", "requests", "subprocess")
OWN_AFFINITY_NAMES = (
    "ARCHETYPE_PAIRS",
    "ARCHETYPE_RELATIONS",
    "AFFINITY_WEIGHTS",
    "RELATION_FACTOR",
    "EXACT_MATCH_SCORE",
    "def coverage",
    "def level_coverage",
    "def team_score",
    "def compose_team",
)


def _profile(hard: str, medium: str, soft: str) -> AgentProfile:
    """Perfil de un agente con sus tres arquetipos."""
    return AgentProfile(
        hard=Archetype(hard),
        medium=Archetype(medium),
        soft=Archetype(soft),
    )


def _required(hard: str, medium: str, soft: str) -> RequiredProfile:
    """Perfil requerido de una tarea con sus tres arquetipos."""
    return RequiredProfile(
        hard=Archetype(hard),
        medium=Archetype(medium),
        soft=Archetype(soft),
    )


def _agent(agent_id: str, hard: str, medium: str, soft: str) -> Agent:
    """Agente del catálogo con su perfil."""
    now = datetime.now(timezone.utc)
    return Agent(
        id=agent_id,
        name=f"agente {agent_id}",
        profile=_profile(hard, medium, soft),
        created_at=now,
        updated_at=now,
    )


def _attempt(level: str, passed: bool = False) -> UnitAttempt:
    """Intento de una unidad con su nivel y su veredicto."""
    return UnitAttempt(
        level=level,
        agent_id="a1",
        passed=passed,
        reason=None if passed else "el criterio de la unidad falló",
        criterion_log="1 failed",
    )


def _design_required() -> RequiredProfile:
    """El perfil requerido del ejemplo del §4.6 del design."""
    return _required("astronaut", "planner", "symbolist")


class TestInterfaceFailure:
    def test_the_reserved_code_means_a_broken_interface(self) -> None:
        """El código 2 es el fallo de interfaz y ningún otro."""
        assert INTERFACE_FAILURE_EXIT_CODE == 2
        assert is_interface_failure(2) is True
        for exit_code in (0, 1, 3, 127):
            assert is_interface_failure(exit_code) is False


class TestBudget:
    def test_retries_used_does_not_count_the_original(self) -> None:
        """Los reintentos gastados son los intentos que no son el original."""
        assert retries_used([]) == 0
        assert retries_used([_attempt(ORIGINAL_ATTEMPT)]) == 0
        assert retries_used([_attempt(ORIGINAL_ATTEMPT), _attempt(RETRY_WITH_CONTEXT)]) == 1
        assert (
            retries_used(
                [
                    _attempt(ORIGINAL_ATTEMPT),
                    _attempt(RETRY_WITH_CONTEXT),
                    _attempt(CHANGE_AGENT),
                ]
            )
            == 2
        )

    def test_budget_exhausted_with_two_retries(self) -> None:
        """Con presupuesto 2, el original más dos reintentos lo agotan."""
        attempts = [_attempt(ORIGINAL_ATTEMPT)]
        assert budget_exhausted(attempts, 2) is False

        attempts.append(_attempt(RETRY_WITH_CONTEXT))
        assert budget_exhausted(attempts, 2) is False

        attempts.append(_attempt(CHANGE_AGENT))
        assert budget_exhausted(attempts, 2) is True


class TestNextLevel:
    def test_the_first_retry_is_n1_and_the_second_is_n2(self) -> None:
        """Sin reintentos toca N1; con uno gastado, N2."""
        assert next_level([_attempt(ORIGINAL_ATTEMPT)]) == RETRY_WITH_CONTEXT
        assert (
            next_level([_attempt(ORIGINAL_ATTEMPT), _attempt(RETRY_WITH_CONTEXT)])
            == CHANGE_AGENT
        )

    def test_the_original_alone_asks_for_n1(self) -> None:
        """La decisión no depende del número de intentos, sino de los reintentos."""
        assert next_level([]) == RETRY_WITH_CONTEXT


class TestUnitLevel:
    def test_takes_the_level_the_agent_covers_best(self) -> None:
        """El agente philosopher/astronaut/planner cubre mejor el hard (0.75)."""
        required = _design_required()
        profile = _profile("philosopher", "astronaut", "planner")

        assert unit_level(required, profile) == "hard"

    def test_a_three_way_tie_is_resolved_hard_then_medium_then_soft(self) -> None:
        """Con los tres niveles empatados manda el hard."""
        required = _design_required()

        assert unit_level(required, _profile("astronaut", "planner", "symbolist")) == "hard"

    def test_a_tie_between_medium_and_soft_is_resolved_by_the_medium(self) -> None:
        """Con medium y soft empatados y el hard por debajo, manda el medium."""
        required = _design_required()

        assert unit_level(required, _profile("futurist", "planner", "symbolist")) == "medium"


class TestNextBestAgent:
    def test_takes_the_best_candidate_for_the_level(self) -> None:
        """El siguiente mejor candidato es el de mayor cobertura de ese nivel."""
        required = _design_required()
        weak = _agent("a1", "philosopher", "astronaut", "planner")
        strong = _agent("a2", "astronaut", "planner", "symbolist")

        chosen = next_best_agent(required, "hard", [weak, strong], set())

        assert chosen is not None
        assert chosen.id == "a2"

    def test_excludes_the_agents_already_tried(self) -> None:
        """Un agente ya probado en la unidad no vuelve a proponerse."""
        required = _design_required()
        weak = _agent("a1", "philosopher", "astronaut", "planner")
        strong = _agent("a2", "astronaut", "planner", "symbolist")

        chosen = next_best_agent(required, "hard", [weak, strong], {"a2"})

        assert chosen is not None
        assert chosen.id == "a1"
        assert next_best_agent(required, "hard", [weak, strong], {"a1", "a2"}) is None

    def test_breaks_a_tie_by_overall_coverage_and_then_by_id(self) -> None:
        """Con la misma cobertura del nivel manda la cobertura total y, después, el id."""
        required = _design_required()
        narrow = _agent("a1", "creative", "revolutionary", "planner")
        wide = _agent("a2", "philosopher", "planner", "symbolist")

        assert next_best_agent(required, "hard", [narrow, wide], set()).id == "a2"

        twin = _agent("a0", "philosopher", "planner", "symbolist")
        assert next_best_agent(required, "hard", [wide, twin], set()).id == "a0"

    def test_returns_none_when_nobody_covers_the_level(self) -> None:
        """Si el mejor del pool no cubre el nivel, no hay candidato."""
        required = _design_required()
        stranger = _agent("a1", "planner", "planner", "planner")

        assert next_best_agent(required, "hard", [stranger], set()) is None
        assert next_best_agent(required, "hard", [], set()) is None


class TestRecomposeUnit:
    def test_returns_the_agent_the_composition_assigns_to_that_level(self) -> None:
        """La recomposición la decide la composición pura del módulo teams."""
        required = _design_required()
        candidates = [
            _agent("a1", "astronaut", "planner", "symbolist"),
            _agent("a2", "creative", "planner", "symbolist"),
        ]

        assert recompose_unit(required, "hard", candidates).id == "a1"
        assert recompose_unit(required, "medium", candidates).id == "a2"

    def test_returns_none_when_the_composition_assigns_nobody_to_the_level(self) -> None:
        """Si la composición no asigna a nadie a ese nivel, no hay agente."""
        required = _design_required()
        only = [_agent("a1", "astronaut", "astronaut", "astronaut")]

        assert recompose_unit(required, "hard", only).id == "a1"
        assert recompose_unit(required, "medium", only) is None

    def test_propagates_the_uncovered_hard_error(self) -> None:
        """Si nadie cubre el hard, la composición lanza y aquí se deja propagar."""
        required = _design_required()
        stranger = [_agent("a1", "planner", "planner", "planner")]

        with pytest.raises(UncoveredHardArchetypeError):
            recompose_unit(required, "hard", stranger)

        with pytest.raises(UncoveredHardArchetypeError):
            recompose_unit(required, "hard", [])


class TestRepairPurity:
    def test_the_rules_are_synchronous(self) -> None:
        """Las reglas de la reparación son funciones puras y síncronas, sin IO."""
        for function in (
            is_interface_failure,
            retries_used,
            budget_exhausted,
            next_level,
            unit_level,
            next_best_agent,
            recompose_unit,
        ):
            assert inspect.iscoroutinefunction(function) is False

    def test_the_module_does_not_import_frameworks_network_or_logging(self) -> None:
        """El módulo de la reparación no importa frameworks, red ni logging."""
        tree = ast.parse(REPAIR_MODULE.read_text(encoding="utf-8"))
        imported: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)

        assert [name for name in imported if name.split(".")[0] in FORBIDDEN_IMPORTS] == []


class TestRepairReusesTeams:
    def test_it_imports_the_pure_functions_of_teams(self) -> None:
        """El cálculo de afinidad y la composición son los del módulo teams."""
        source = REPAIR_MODULE.read_text(encoding="utf-8")

        assert "from coetus.teams.domain.services.affinity import" in source
        assert "from coetus.teams.domain.services.composition import compose_team" in source
        for name in ("LEVELS", "NO_MATCH_SCORE", "coverage", "level_coverage"):
            assert name in source

    def test_it_does_not_define_its_own_weights_pairs_or_coverage(self) -> None:
        """La reparación no reimplementa pesos, pares de arquetipos ni cobertura."""
        source = REPAIR_MODULE.read_text(encoding="utf-8")

        for forbidden in OWN_AFFINITY_NAMES:
            assert forbidden not in source

    def test_it_uses_the_same_levels_as_teams(self) -> None:
        """Los niveles son los del módulo teams, no una lista propia."""
        from coetus.teams.domain.services.affinity import LEVELS

        assert LEVELS == ("hard", "medium", "soft")
        assert "LEVELS = " not in REPAIR_MODULE.read_text(encoding="utf-8")
