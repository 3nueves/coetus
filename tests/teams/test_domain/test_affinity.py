"""Tests de las funciones puras de afinidad."""
import inspect

import pytest

from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.shared.domain.exceptions import ValidationError
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.services.affinity import (
    coverage,
    has_affinity,
    level_coverage,
    pair_conviviality,
    team_score,
)
from coetus.teams.domain.value_objects.affinity_weights import ARCHETYPE_PAIRS


def _required(hard: str, medium: str, soft: str) -> RequiredProfile:
    """Construye el perfil requerido por una tarea."""
    return RequiredProfile(Archetype(hard), Archetype(medium), Archetype(soft))


def _profile(hard: str, medium: str, soft: str) -> AgentProfile:
    """Construye el perfil de un agente."""
    return AgentProfile(Archetype(hard), Archetype(medium), Archetype(soft))


def _team_profiles() -> list[AgentProfile]:
    """Perfiles de un equipo que cubre los tres niveles requeridos."""
    return [
        _profile("astronaut", "creative", "symbolist"),
        _profile("planner", "planner", "dreambuilder"),
        _profile("philosopher", "philosopher", "symbolist"),
    ]


def _assignment() -> dict[str, AgentProfile]:
    """Asignación de un miembro del equipo a cada nivel requerido."""
    hard, medium, soft = _team_profiles()
    return {"hard": hard, "medium": medium, "soft": soft}


class TestHasAffinity:
    def test_related_archetypes_have_affinity(self) -> None:
        """Dos arquetipos del grafo de complementariedad se reconocen como afines."""
        assert has_affinity("creative", "astronaut") is True
        assert has_affinity("astronaut", "creative") is True

    def test_unrelated_archetypes_have_no_affinity(self) -> None:
        """Dos arquetipos fuera del grafo no tienen afinidad."""
        assert has_affinity("astronaut", "planner") is False
        assert has_affinity("creative", "dreambuilder") is False

    def test_every_eklegein_pair_has_affinity_in_both_orders(self) -> None:
        """Los ocho pares del grafo se reconocen afines en los dos órdenes."""
        for left, right in ARCHETYPE_PAIRS:
            assert has_affinity(left, right) is True
            assert has_affinity(right, left) is True

    def test_same_archetype_is_not_affinity(self) -> None:
        """Un arquetipo no está relacionado consigo mismo: la coincidencia se mide aparte."""
        assert has_affinity("planner", "planner") is False


class TestPurity:
    def test_affinity_functions_are_sync_and_io_free(self) -> None:
        """Las funciones de afinidad son síncronas: no usan base de datos ni red."""
        functions = (has_affinity, coverage, level_coverage, pair_conviviality, team_score)
        for function in functions:
            assert not inspect.iscoroutinefunction(function)

    def test_affinity_results_are_deterministic(self) -> None:
        """El mismo par de perfiles devuelve siempre el mismo número."""
        required = _required("astronaut", "planner", "philosopher")
        profile = _profile("revolutionary", "dreambuilder", "symbolist")
        assert coverage(required, profile) == coverage(required, profile)
        assert pair_conviviality(profile, profile) == pair_conviviality(profile, profile)


class TestCoverage:
    def test_coverage_exact_archetypes_is_one(self) -> None:
        """Cubrir los tres arquetipos exactos en el mismo nivel puntúa 1.0."""
        required = _required("astronaut", "planner", "philosopher")
        assert coverage(required, _profile("astronaut", "planner", "philosopher")) == 1.0

    def test_level_coverage_exact_archetype_is_one(self) -> None:
        """El arquetipo exacto en el mismo nivel cubre ese nivel con 1.0."""
        required = _required("astronaut", "planner", "philosopher")
        profile = _profile("astronaut", "creative", "futurist")

        assert level_coverage(required, profile, "hard") == 1.0

    def test_coverage_related_archetype_is_between_zero_and_one(self) -> None:
        """Cubrir con arquetipos relacionados puntúa estrictamente entre 0.0 y 1.0."""
        required = _required("astronaut", "planner", "philosopher")
        score = coverage(required, _profile("creative", "symbolist", "futurist"))
        assert 0.0 < score < 1.0

    def test_level_coverage_related_archetype_is_between_zero_and_one(self) -> None:
        """Un arquetipo relacionado cubre su nivel con un peso menor que 1.0."""
        required = _required("astronaut", "planner", "philosopher")
        score = level_coverage(required, _profile("creative", "creative", "futurist"), "hard")
        assert 0.0 < score < 1.0

    def test_level_coverage_related_archetype_in_soft_is_discounted(self) -> None:
        """Un arquetipo afín en otro nivel cubre con el peso del nivel multiplicado por 0.5."""
        required = _required("astronaut", "planner", "symbolist")
        constructor = _profile("revolutionary", "symbolist", "futurist")
        assert level_coverage(required, constructor, "soft") == 0.25

    def test_level_coverage_exact_archetype_in_its_own_level_is_one(self) -> None:
        """El arquetipo exacto en el nivel requerido sigue puntuando 1.0."""
        required = _required("astronaut", "planner", "symbolist")
        astronauta = _profile("astronaut", "planner", "symbolist")
        assert level_coverage(required, astronauta, "soft") == 1.0

    def test_level_coverage_unrelated_archetype_is_zero(self) -> None:
        """Un arquetipo sin relación con el requerido no cubre nada."""
        required = _required("astronaut", "planner", "philosopher")
        profile = _profile("planner", "dreambuilder", "futurist")
        assert level_coverage(required, profile, "hard") == 0.0

    def test_coverage_unrelated_profiles_is_zero(self) -> None:
        """Sin ninguna relación entre perfiles la cobertura es 0.0."""
        required = _required("astronaut", "planner", "philosopher")
        assert coverage(required, _profile("revolutionary", "dreambuilder", "dreambuilder")) == 0.0

    def test_exact_archetype_in_another_level_is_discounted(self) -> None:
        """El arquetipo exacto fuera de su nivel vale menos que 1.0."""
        required = _required("astronaut", "planner", "philosopher")
        profile = _profile("creative", "astronaut", "futurist")
        assert level_coverage(required, profile, "hard") == 0.75


class TestPairConviviality:
    def test_related_profiles_are_more_convivial_than_clones(self) -> None:
        """Dos perfiles complementarios conviven mejor que dos clones."""
        profile_a = _profile("astronaut", "creative", "symbolist")
        profile_b = _profile("creative", "planner", "revolutionary")
        assert pair_conviviality(profile_a, profile_b) > pair_conviviality(profile_a, profile_a)

    def test_clones_have_no_conviviality(self) -> None:
        """Dos perfiles idénticos no aportan convivencia."""
        profile = _profile("astronaut", "creative", "symbolist")
        assert pair_conviviality(profile, profile) == 0.0


class TestTeamScore:
    def test_team_score_combines_coverage_and_conviviality(self) -> None:
        """La puntuación suma la cobertura de los tres niveles y la convivencia por pares."""
        required = _required("astronaut", "planner", "philosopher")
        score = team_score(required, _assignment())
        assert score.coverage_hard == 1.0
        assert score.coverage_medium == 1.0
        assert score.coverage_soft == 0.5
        assert score.coverage == pytest.approx(2.5 / 3)
        assert score.total == pytest.approx(score.coverage + score.conviviality)

    def test_team_score_conviviality_is_the_mean_of_pairs(self) -> None:
        """La convivencia del equipo es la media de la convivencia de cada par."""
        required = _required("astronaut", "planner", "philosopher")
        assignment = _assignment()
        profiles = list(assignment.values())
        expected = (
            pair_conviviality(profiles[0], profiles[1])
            + pair_conviviality(profiles[0], profiles[2])
            + pair_conviviality(profiles[1], profiles[2])
        ) / 3
        score = team_score(required, assignment)
        assert score.conviviality == pytest.approx(expected)
        assert score.conviviality > 0.0

    def test_team_score_with_one_member_has_no_conviviality(self) -> None:
        """Con un solo miembro no hay pares y los niveles sin miembro valen 0.0."""
        required = _required("astronaut", "planner", "philosopher")
        assignment = {"hard": _profile("astronaut", "planner", "philosopher")}
        score = team_score(required, assignment)
        assert score.conviviality == 0.0
        assert score.coverage == pytest.approx(1 / 3)

    def test_team_score_without_members_is_invalid(self) -> None:
        """Un equipo sin miembros no se puede puntuar."""
        required = _required("astronaut", "planner", "philosopher")
        with pytest.raises(ValidationError):
            team_score(required, {})
