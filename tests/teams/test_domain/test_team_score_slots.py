"""Tests de la puntuación del equipo por slots: la cobertura la aporta el miembro de cada nivel."""
import ast
import inspect
from pathlib import Path

import pytest

from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.shared.domain.exceptions import ValidationError
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.services.affinity import team_score

MODULE_PATH = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "coetus"
    / "teams"
    / "domain"
    / "services"
    / "affinity.py"
)

FORBIDDEN_IMPORTS = ("sqlalchemy", "httpx", "structlog", "logging")


def _required(hard: str, medium: str, soft: str) -> RequiredProfile:
    """Construye el perfil requerido por una tarea."""
    return RequiredProfile(Archetype(hard), Archetype(medium), Archetype(soft))


def _profile(hard: str, medium: str, soft: str) -> AgentProfile:
    """Construye el perfil de un agente."""
    return AgentProfile(Archetype(hard), Archetype(medium), Archetype(soft))


def _required_measured() -> RequiredProfile:
    """Perfil requerido del caso medido en la aplicación en marcha."""
    return _required("astronaut", "planner", "symbolist")


def _astronauta() -> AgentProfile:
    """Miembro asignado al nivel hard del caso medido."""
    return _profile("astronaut", "planner", "symbolist")


def _planificador() -> AgentProfile:
    """Miembro asignado al nivel medium del caso medido."""
    return _profile("planner", "dreambuilder", "futurist")


def _constructor() -> AgentProfile:
    """Miembro asignado al nivel soft del caso medido."""
    return _profile("revolutionary", "symbolist", "futurist")


def _imports() -> list[str]:
    """Módulos importados por el fichero de afinidad."""
    tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


class TestTeamScoreBySlots:
    def test_each_level_scores_with_the_profile_assigned_to_it(self) -> None:
        """La cobertura de cada nivel es la del miembro asignado a ese nivel."""
        assignment = {
            "hard": _astronauta(),
            "medium": _planificador(),
            "soft": _constructor(),
        }
        score = team_score(_required_measured(), assignment)
        assert score.coverage_hard == 1.0
        assert score.coverage_medium == 0.75
        assert score.coverage_soft == 0.25
        assert score.coverage == pytest.approx(2 / 3)

    def test_a_member_does_not_inflate_the_level_it_is_not_assigned_to(self) -> None:
        """El soft exacto del astronauta no cuenta en el nivel soft: nadie cubre ese slot."""
        required = _required_measured()
        score = team_score(required, {"hard": _astronauta()})
        assert score.coverage_hard == 1.0
        assert score.coverage_soft == 0.0
        assert score.coverage == pytest.approx(1 / 3)

    def test_a_level_without_member_scores_zero_and_coverage_is_the_mean(self) -> None:
        """Un nivel sin miembro vale 0.0 y la cobertura es la media de los tres niveles."""
        required = _required_measured()
        score = team_score(required, {"hard": _astronauta(), "soft": _constructor()})
        assert score.coverage_medium == 0.0
        assert score.coverage == pytest.approx((1.0 + 0.0 + 0.25) / 3)

    def test_one_member_has_no_conviviality(self) -> None:
        """Con un solo miembro no hay pares y la convivencia es 0.0."""
        score = team_score(_required_measured(), {"hard": _astronauta()})
        assert score.conviviality == 0.0

    def test_without_members_is_invalid(self) -> None:
        """Un equipo sin miembros no se puede puntuar."""
        with pytest.raises(ValidationError):
            team_score(_required_measured(), {})

    def test_unknown_level_is_invalid(self) -> None:
        """Un nivel fuera de hard, medium y soft no es una asignación válida."""
        profile = _astronauta()
        with pytest.raises(ValidationError):
            team_score(_required_measured(), {"hard": profile, "expert": profile})


class TestTeamScorePurity:
    def test_team_score_is_sync_and_io_free(self) -> None:
        """La puntuación del equipo es síncrona: no usa base de datos, red ni logger."""
        assert inspect.iscoroutinefunction(team_score) is False

    def test_affinity_module_imports_no_io_or_logging(self) -> None:
        """El módulo de afinidad no importa frameworks, red ni logging."""
        offenders = [
            name for name in _imports() if name.split(".")[0] in FORBIDDEN_IMPORTS
        ]
        assert offenders == []
