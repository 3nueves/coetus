"""Tests de la composición del equipo con el algoritmo greedy."""
from datetime import datetime, timezone

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.services.composition import compose_team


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


def _catalog() -> list[Agent]:
    """Catálogo de tres agentes que cubren un nivel requerido cada uno."""
    return [
        _agent("a1", "astronaut", "creative", "symbolist"),
        _agent("a2", "planner", "planner", "dreambuilder"),
        _agent("a3", "philosopher", "philosopher", "symbolist"),
    ]


class TestComposeTeam:
    def test_compose_team_covers_the_three_levels(self) -> None:
        """El equipo elegido cubre los niveles hard, medium y soft."""
        required = _required("astronaut", "planner", "philosopher")
        team, _ = compose_team(required, _catalog())
        assert len(team.member_ids) == 3
        assert team.score.coverage_hard == 1.0
        assert team.score.coverage_medium == 1.0
        assert team.score.coverage_soft > 0.0

    def test_compose_team_greedy_prefers_the_best_candidate_per_level(self) -> None:
        """El greedy asigna a cada nivel el candidato con mejor cobertura."""
        required = _required("astronaut", "planner", "philosopher")
        team, _ = compose_team(required, _catalog())
        assert team.member_ids == ["a1", "a2", "a3"]

    def test_compose_team_does_not_repeat_agent(self) -> None:
        """Un mismo agente no se asigna a dos niveles de la misma tarea."""
        required = _required("astronaut", "planner", "philosopher")
        perfect = _agent("perfect", "astronaut", "planner", "philosopher")
        team, candidates = compose_team(required, [perfect])
        assert team.member_ids == ["perfect"]
        assert [candidate.selected for candidate in candidates] == [True]

    def test_compose_team_leaves_out_an_already_chosen_agent(self) -> None:
        """El mejor candidato del hard no vuelve a entrar en los niveles siguientes."""
        required = _required("astronaut", "planner", "philosopher")
        catalog = [
            _agent("perfect", "astronaut", "planner", "philosopher"),
            _agent("o1", "symbolist", "dreambuilder", "futurist"),
            _agent("o2", "astronaut", "philosopher", "philosopher"),
        ]
        team, _ = compose_team(required, catalog)
        assert team.member_ids[0] == "perfect"
        assert team.member_ids.count("perfect") == 1
        assert len(set(team.member_ids)) == 3

    def test_compose_team_returns_the_score_of_every_evaluated_candidate(self) -> None:
        """Cada candidato evaluado queda con su nivel, su puntuación y si fue elegido."""
        required = _required("astronaut", "planner", "philosopher")
        _, candidates = compose_team(required, _catalog())
        assert {candidate.agent_id for candidate in candidates} == {"a1", "a2", "a3"}
        assert {candidate.level for candidate in candidates} == {"hard", "medium", "soft"}
        assert all(0.0 <= candidate.score <= 1.0 for candidate in candidates)
        selected = [candidate.agent_id for candidate in candidates if candidate.selected]
        assert selected == ["a1", "a2", "a3"]

    def test_compose_team_scores_each_selected_candidate(self) -> None:
        """La puntuación de cada nivel elegido es la que aporta el agente asignado."""
        required = _required("astronaut", "planner", "philosopher")
        _, candidates = compose_team(required, _catalog())
        selected = [candidate for candidate in candidates if candidate.selected]
        assert [(item.level, item.agent_level, item.score) for item in selected] == [
            ("hard", "hard", 1.0),
            ("medium", "medium", 1.0),
            ("soft", "hard", 0.5),
        ]

    def test_compose_team_falls_back_to_related_archetypes(self) -> None:
        """Si falta el arquetipo exacto, vale uno relacionado con descuento."""
        required = _required("astronaut", "planner", "philosopher")
        related = [
            _agent("r1", "creative", "dreambuilder", "futurist"),
            _agent("r2", "symbolist", "dreambuilder", "futurist"),
            _agent("r3", "futurist", "dreambuilder", "symbolist"),
        ]
        team, _ = compose_team(required, related)
        assert len(team.member_ids) == 3
        assert 0.0 < team.score.coverage_hard < 1.0
