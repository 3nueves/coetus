"""Tests de la composición con la cobertura por slots y de la coherencia del titular."""
import ast
import inspect
from datetime import datetime, timezone
from pathlib import Path

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.application.dtos.team_explanation import TeamExplanation
from coetus.teams.domain.services.composition import compose_team

MODULE_PATH = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "coetus"
    / "teams"
    / "domain"
    / "services"
    / "composition.py"
)

FORBIDDEN_IMPORTS = ("sqlalchemy", "httpx", "structlog", "logging")

LEVELS = ("hard", "medium", "soft")


def _agent(agent_id: str, hard: str, medium: str, soft: str) -> Agent:
    """Construye un agente del catálogo con su perfil."""
    now = datetime.now(timezone.utc)
    return Agent(
        id=agent_id,
        name=agent_id,
        profile=AgentProfile(Archetype(hard), Archetype(medium), Archetype(soft)),
        created_at=now,
        updated_at=now,
    )


def _required(hard: str, medium: str, soft: str) -> RequiredProfile:
    """Construye el perfil requerido por la tarea."""
    return RequiredProfile(Archetype(hard), Archetype(medium), Archetype(soft))


def _measured_required() -> RequiredProfile:
    """Perfil requerido del caso medido en la aplicación en marcha."""
    return _required("astronaut", "planner", "symbolist")


def _measured_catalog() -> list[Agent]:
    """Catálogo del caso medido: un agente por slot del equipo esperado."""
    return [
        _agent("astronauta", "astronaut", "planner", "symbolist"),
        _agent("planificador", "planner", "dreambuilder", "futurist"),
        _agent("constructor", "revolutionary", "symbolist", "futurist"),
    ]


def _explanation(required: RequiredProfile, team, candidates) -> TeamExplanation:
    """Construye la explicación igual que el DTO del equipo."""
    selected = [candidate for candidate in candidates if candidate.selected]
    return TeamExplanation.build(
        task_title="tarea medida",
        required=required,
        criticity="should",
        selected=selected,
        score=team.score,
    )


def _imports() -> list[str]:
    """Módulos importados por el fichero de composición."""
    tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


class TestSlotCoverageComposition:
    def test_the_team_is_the_three_measured_members(self) -> None:
        """El greedy asigna los tres agentes medidos, uno por nivel requerido."""
        team, _ = compose_team(_measured_required(), _measured_catalog())
        assert team.member_ids == ["astronauta", "planificador", "constructor"]

    def test_the_headline_shows_the_slot_coverage_of_each_member(self) -> None:
        """El titular lleva la cobertura por slots y no el soft inflado del astronauta."""
        required = _measured_required()
        team, candidates = compose_team(required, _measured_catalog())
        explanation = _explanation(required, team, candidates)
        assert "cobertura 0.67 (hard 1.00, medium 0.75, soft 0.25)" in explanation.headline
        assert "soft 1.00" not in explanation.headline

    def test_the_lines_are_the_score_of_the_member_of_each_level(self) -> None:
        """Cada línea es el nivel del agente, su nivel de encaje y su puntuación."""
        required = _measured_required()
        team, candidates = compose_team(required, _measured_catalog())
        explanation = _explanation(required, team, candidates)
        assert explanation.lines[:3] == [
            "hard-hard con astronauta: 1.00",
            "medium-hard con planificador: 0.75",
            "soft-hard con constructor: 0.25",
        ]

    def test_headline_and_lines_agree_on_every_level(self) -> None:
        """Cada número del titular coincide con la puntuación del miembro de ese nivel."""
        required = _measured_required()
        team, candidates = compose_team(required, _measured_catalog())
        explanation = _explanation(required, team, candidates)
        headline_by_level = {
            level: f"{getattr(team.score, f'coverage_{level}'):.2f}" for level in LEVELS
        }
        lines_by_level = {
            line.split()[0].split("-")[0]: line.rsplit(" ", 1)[1]
            for line in explanation.lines[:3]
        }
        assert lines_by_level == headline_by_level
        for level, value in headline_by_level.items():
            assert f"{level} {value}" in explanation.headline


class TestRelatedFallbackComposition:
    def test_related_archetypes_fill_the_three_levels(self) -> None:
        """Sin arquetipo exacto, el greedy asigna un agente afín a cada nivel."""
        required = _required("astronaut", "planner", "philosopher")
        catalog = [
            _agent("r1", "creative", "dreambuilder", "futurist"),
            _agent("r2", "symbolist", "dreambuilder", "futurist"),
            _agent("r3", "futurist", "dreambuilder", "symbolist"),
        ]
        team, _ = compose_team(required, catalog)
        assert len(team.member_ids) == 3
        assert team.score.coverage_hard == 0.5
        assert team.score.coverage_medium == 0.375
        assert team.score.coverage_soft == 0.25
        assert team.score.coverage > 0.0


class TestCompositionPurity:
    def test_no_agent_is_assigned_to_two_levels(self) -> None:
        """Un mismo agente no se asigna a dos niveles de la misma tarea."""
        required = _required("astronaut", "planner", "philosopher")
        catalog = [
            _agent("perfect", "astronaut", "planner", "philosopher"),
            _agent("o1", "symbolist", "dreambuilder", "futurist"),
            _agent("o2", "astronaut", "philosopher", "philosopher"),
        ]
        team, _ = compose_team(required, catalog)
        assert len(set(team.member_ids)) == len(team.member_ids)
        assert team.member_ids.count("perfect") == 1

    def test_compose_team_is_sync_and_io_free(self) -> None:
        """La composición es síncrona: no usa base de datos, red ni logger."""
        assert inspect.iscoroutinefunction(compose_team) is False

    def test_composition_module_imports_no_io_or_logging(self) -> None:
        """El módulo de composición no importa frameworks, red ni logging."""
        offenders = [
            name for name in _imports() if name.split(".")[0] in FORBIDDEN_IMPORTS
        ]
        assert offenders == []
