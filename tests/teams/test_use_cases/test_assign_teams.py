"""Tests del reparto global: el orden del backlog, el bucle y el caso de uso."""
from datetime import datetime, timezone

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.entities.task_status import PENDING_STATUS, TaskStatus
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.application.commands.assign_teams import (
    AssignTeams,
    candidate_count,
    order_backlog,
    plan_assignments,
)
from coetus.teams.application.dtos.backlog_task import BacklogTask
from coetus.teams.domain.entities.team import Team

NOW = datetime(2026, 12, 22, tzinfo=timezone.utc)


class FakeBacklog:
    """Backlog de tareas de prueba."""

    def __init__(self, entries: list[BacklogTask]) -> None:
        self._entries = entries
        self.calls = 0

    async def list_backlog(self) -> list[BacklogTask]:
        """Devuelve el backlog prefijado."""
        self.calls += 1
        return list(self._entries)


class FakeAgentCatalog:
    """Catálogo de agentes de prueba."""

    def __init__(self, agents: list[Agent]) -> None:
        self._agents = agents

    async def list_agents(self) -> list[Agent]:
        """Devuelve los agentes prefijados."""
        return list(self._agents)


class FakeAgentCloner:
    """Clonador de prueba que registra los clones guardados."""

    def __init__(self) -> None:
        self.saved: list[Agent] = []

    async def save_clone(self, agent: Agent) -> None:
        """Registra el clon guardado."""
        self.saved.append(agent)


class RecordingTeamRepository:
    """Repositorio de equipos de prueba que recuerda lo guardado."""

    def __init__(self, assigned_task_ids: set[str] | None = None) -> None:
        self.assigned_task_ids = assigned_task_ids or set()
        self.saved: list[tuple[Team, str]] = []

    async def save(self, team: Team, task_id: str) -> None:
        """Registra el equipo asociado a su tarea."""
        self.saved.append((team, task_id))

    async def find_by_id(self, team_id: str) -> Team | None:
        """No se usa en el reparto global."""
        return None

    async def list_by_task(self, task_id: str) -> list[Team]:
        """No se usa en el reparto global."""
        return []

    async def list_assigned_task_ids(self) -> set[str]:
        """Devuelve las tareas que ya tienen equipo."""
        return set(self.assigned_task_ids)


class RecordingEventBus:
    """Bus de eventos de prueba que recuerda lo publicado."""

    def __init__(self) -> None:
        self.events: list[object] = []

    async def publish(self, event: object) -> None:
        """Registra el evento publicado."""
        self.events.append(event)


def _task(
    task_id: str,
    criticity: str = "must",
    hard: str = "astronaut",
    medium: str = "planner",
    soft: str = "philosopher",
) -> Task:
    """Construye una tarea del backlog con su perfil requerido y su criticidad."""
    return Task(
        id=task_id,
        text=f"texto de {task_id}",
        title=f"título de {task_id}",
        required_profile=RequiredProfile(
            Archetype(hard),
            Archetype(medium),
            Archetype(soft),
        ),
        criticity=Criticity(criticity),
        status=TaskStatus(PENDING_STATUS),
        needs_review=False,
        confidence=0.9,
        created_at=NOW,
        updated_at=NOW,
    )


def _agent(
    agent_id: str,
    hard: str,
    medium: str,
    soft: str,
    name: str | None = None,
) -> Agent:
    """Construye un agente del catálogo."""
    return Agent(
        id=agent_id,
        name=name or agent_id,
        profile=AgentProfile(Archetype(hard), Archetype(medium), Archetype(soft)),
        created_at=NOW,
        updated_at=NOW,
    )


def _backlog(task_id: str, dependencies: tuple[str, ...] = ()) -> BacklogTask:
    """Construye una entrada del backlog con sus dependencias declaradas."""
    return BacklogTask(task=_task(task_id), dependencies=dependencies)


def _use_case(
    entries: list[BacklogTask],
    agents: list[Agent],
    repository: RecordingTeamRepository | None = None,
    cloner: FakeAgentCloner | None = None,
    event_bus: RecordingEventBus | None = None,
) -> tuple[AssignTeams, RecordingTeamRepository, FakeAgentCloner, RecordingEventBus]:
    """Construye el caso de uso global con sus fakes."""
    repo = repository or RecordingTeamRepository()
    agent_cloner = cloner or FakeAgentCloner()
    bus = event_bus or RecordingEventBus()
    use_case = AssignTeams(
        task_backlog=FakeBacklog(entries),
        agent_catalog=FakeAgentCatalog(agents),
        agent_cloner=agent_cloner,
        team_repository=repo,
        event_bus=bus,
    )
    return use_case, repo, agent_cloner, bus


class TestOrderBacklog:
    def test_orders_by_criticity_must_should_could(self) -> None:
        """El reparto coloca antes must, después should y por último could."""
        backlog = [_backlog("t-could"), _backlog("t-must"), _backlog("t-should")]
        backlog[0].task.criticity = Criticity("could")
        backlog[1].task.criticity = Criticity("must")
        backlog[2].task.criticity = Criticity("should")
        counts = {"t-could": 0, "t-must": 0, "t-should": 0}

        ordered = order_backlog(backlog, counts)

        assert [entry.task.id for entry in ordered] == ["t-must", "t-should", "t-could"]

    def test_a_dependency_goes_before_the_task_that_depends_on_it(self) -> None:
        """Una tarea no entra al reparto hasta que ha entrado su bloqueador."""
        blocker = _backlog("t-blocker")
        blocker.task.criticity = Criticity("could")
        dependent = _backlog("t-dependent", dependencies=("t-blocker",))
        counts = {"t-blocker": 0, "t-dependent": 0}

        ordered = order_backlog([dependent, blocker], counts)

        assert [entry.task.id for entry in ordered] == ["t-blocker", "t-dependent"]

    def test_the_task_with_fewer_candidates_goes_first(self) -> None:
        """Entre tareas listas se coloca antes la de menos candidatos."""
        easy = _backlog("t-easy")
        hard = _backlog("t-hard")
        counts = {"t-easy": 3, "t-hard": 1}

        ordered = order_backlog([easy, hard], counts)

        assert [entry.task.id for entry in ordered] == ["t-hard", "t-easy"]

    def test_ties_are_broken_by_task_id(self) -> None:
        """Un empate en criticidad y candidatos se desempata por identificador."""
        first = _backlog("t-b")
        second = _backlog("t-a")
        counts = {"t-a": 2, "t-b": 2}

        ordered = order_backlog([first, second], counts)

        assert [entry.task.id for entry in ordered] == ["t-a", "t-b"]

    def test_a_cycle_does_not_stop_the_reparto_and_keeps_a_deterministic_order(self) -> None:
        """Un ciclo de dependencias no detiene el reparto: las tareas van al final."""
        cycle_a = _backlog("cyc-a", dependencies=("cyc-b",))
        cycle_b = _backlog("cyc-b", dependencies=("cyc-a",))
        free = _backlog("free-c")
        counts = {"cyc-a": 0, "cyc-b": 0, "free-c": 0}

        ordered = order_backlog([cycle_a, cycle_b, free], counts)

        assert [entry.task.id for entry in ordered] == ["free-c", "cyc-a", "cyc-b"]

    def test_the_candidate_count_uses_the_pure_hard_coverage(self) -> None:
        """Los candidatos se cuentan con la cobertura pura del hard, no por igualdad exacta."""
        required = RequiredProfile(
            Archetype("astronaut"),
            Archetype("planner"),
            Archetype("philosopher"),
        )
        agents = [
            _agent("exact", "astronaut", "planner", "philosopher"),
            _agent("related", "philosopher", "planner", "philosopher"),
            _agent("unrelated", "planner", "planner", "planner"),
        ]

        assert candidate_count(required, agents) == 2


class TestPlanAssignments:
    def test_an_agent_is_not_assigned_to_two_tasks(self) -> None:
        """Ningún agente aparece en el equipo de dos tareas del mismo reparto."""
        agents = [
            _agent("a1", "astronaut", "creative", "symbolist"),
            _agent("a2", "planner", "planner", "dreambuilder"),
            _agent("a3", "philosopher", "philosopher", "symbolist"),
            _agent("a4", "astronaut", "creative", "symbolist"),
        ]
        backlog = [
            BacklogTask(task=_task("t1", criticity="could")),
            BacklogTask(task=_task("t2", criticity="could")),
        ]

        plans = plan_assignments(backlog, agents, NOW)

        used: list[str] = []
        for plan in plans:
            assert plan.team is not None
            used.extend(plan.team.member_ids)
        assert len(used) == len(set(used))

    def test_the_assigned_agents_are_not_candidates_of_the_next_task(self) -> None:
        """Los agentes ya reservados no se proponen como candidatos de la tarea siguiente."""
        agents = [
            _agent("a1", "astronaut", "creative", "symbolist"),
            _agent("a2", "planner", "planner", "dreambuilder"),
            _agent("a3", "philosopher", "philosopher", "symbolist"),
            _agent("a4", "astronaut", "creative", "symbolist"),
        ]
        backlog = [
            BacklogTask(task=_task("t1", criticity="could")),
            BacklogTask(task=_task("t2", criticity="could")),
        ]

        plans = plan_assignments(backlog, agents, NOW)

        taken = set(plans[0].team.member_ids)
        candidates = {score.agent_id for score in plans[1].candidate_scores}
        assert taken == {"a1", "a2", "a3"}
        assert candidates == {"a4"}

    def test_a_must_task_without_a_free_agent_clones_the_best_covering_profile(self) -> None:
        """Una tarea must sin nadie libre clona el mejor perfil que cubre su hard."""
        agents = [_agent("a1", "astronaut", "creative", "symbolist")]
        backlog = [
            BacklogTask(task=_task("t1", hard="astronaut", medium="astronaut", soft="astronaut")),
            BacklogTask(task=_task("t2", hard="astronaut", medium="astronaut", soft="astronaut")),
        ]

        plans = plan_assignments(backlog, agents, NOW)

        clone = plans[1].clone
        assert clone is not None
        assert clone.id != "a1"
        assert clone.profile == agents[0].profile
        assert clone.name == "a1 (clon 1)"
        assert plans[1].clone_source_id == "a1"
        assert plans[1].team is not None
        assert plans[1].team.member_ids == [clone.id]

    def test_a_non_must_task_without_a_free_agent_is_not_placed_with_its_reason(self) -> None:
        """Una tarea no must cuyos agentes que cubren el hard están ocupados no se coloca ni clona."""
        agents = [_agent("a1", "astronaut", "creative", "symbolist")]
        backlog = [
            BacklogTask(task=_task("t1", hard="astronaut", medium="astronaut", soft="astronaut")),
            BacklogTask(
                task=_task(
                    "t2",
                    criticity="should",
                    hard="astronaut",
                    medium="astronaut",
                    soft="astronaut",
                )
            ),
        ]

        plans = plan_assignments(backlog, agents, NOW)

        assert plans[1].team is None
        assert plans[1].clone is None
        assert plans[1].reason == (
            "todos los agentes del catálogo que cubren el arquetipo hard: astronaut están ocupados"
        )

    def test_a_task_whose_hard_is_uncovered_is_returned_with_its_reason(self) -> None:
        """Una tarea cuyo hard no cubre nadie se devuelve con el arquetipo que falta."""
        agents = [_agent("a1", "planner", "planner", "planner")]
        backlog = [BacklogTask(task=_task("t1", criticity="could"))]

        plans = plan_assignments(backlog, agents, NOW)

        assert plans[0].team is None
        assert "astronaut" in plans[0].reason

    def test_a_must_task_whose_hard_is_uncovered_does_not_clone(self) -> None:
        """Una tarea must cuyo hard no cubre nadie no clona: no hay origen del clon."""
        agents = [_agent("a1", "planner", "planner", "planner")]
        backlog = [BacklogTask(task=_task("t1"))]

        plans = plan_assignments(backlog, agents, NOW)

        assert plans[0].clone is None
        assert plans[0].team is None
        assert "astronaut" in plans[0].reason

    def test_the_clone_is_a_different_agent_so_the_original_keeps_its_exclusivity(self) -> None:
        """El clon es otro agente: el original sigue reservado a su tarea."""
        agents = [_agent("a1", "astronaut", "creative", "symbolist")]
        backlog = [
            BacklogTask(task=_task("t1", hard="astronaut", medium="astronaut", soft="astronaut")),
            BacklogTask(task=_task("t2", hard="astronaut", medium="astronaut", soft="astronaut")),
        ]

        plans = plan_assignments(backlog, agents, NOW)

        assert plans[0].team.member_ids == ["a1"]
        assert plans[1].team.member_ids != ["a1"]
        assert "a1" not in plans[1].team.member_ids

    def test_clones_at_most_one_agent_per_task(self) -> None:
        """Como mucho un agente clonado por tarea."""
        agents = [_agent("a1", "astronaut", "creative", "symbolist")]
        backlog = [
            BacklogTask(task=_task("t1", hard="astronaut", medium="astronaut", soft="astronaut")),
            BacklogTask(task=_task("t2", hard="astronaut", medium="astronaut", soft="astronaut")),
        ]

        plans = plan_assignments(backlog, agents, NOW)

        clones = [plan.clone for plan in plans if plan.clone is not None]
        assert len(clones) == 1

    def test_a_second_clone_of_the_same_source_gets_the_next_ordinal(self) -> None:
        """Dos clones del mismo perfil reciben nombres distintos, con su ordinal."""
        agents = [_agent("a1", "astronaut", "creative", "symbolist")]
        backlog = [
            BacklogTask(task=_task("t1", hard="astronaut", medium="astronaut", soft="astronaut")),
            BacklogTask(task=_task("t2", hard="astronaut", medium="astronaut", soft="astronaut")),
            BacklogTask(task=_task("t3", hard="astronaut", medium="astronaut", soft="astronaut")),
        ]

        plans = plan_assignments(backlog, agents, NOW)

        names = [plan.clone.name for plan in plans if plan.clone is not None]
        assert names == ["a1 (clon 1)", "a1 (clon 2)"]


class TestUnplacedReason:
    def test_a_task_whose_covering_agents_are_all_taken_says_they_are_busy(self) -> None:
        """El catálogo cubre el hard pero está ocupado: el motivo dice ocupados, no que falte."""
        agents = [_agent("a1", "astronaut", "astronaut", "astronaut")]
        backlog = [
            BacklogTask(
                task=_task(
                    "t1",
                    criticity="could",
                    hard="astronaut",
                    medium="astronaut",
                    soft="astronaut",
                )
            ),
            BacklogTask(
                task=_task(
                    "t2",
                    criticity="could",
                    hard="astronaut",
                    medium="astronaut",
                    soft="astronaut",
                )
            ),
        ]

        plans = plan_assignments(backlog, agents, NOW)

        assert plans[0].team is not None
        assert plans[1].team is None
        assert plans[1].reason == (
            "todos los agentes del catálogo que cubren el arquetipo hard: astronaut están ocupados"
        )
        assert "astronaut" in plans[1].reason

    def test_a_task_whose_hard_is_uncovered_by_the_catalog_says_the_catalog_does_not_cover_it(
        self,
    ) -> None:
        """El catálogo no tiene a nadie para el hard: el motivo sigue hablando del catálogo."""
        agents = [_agent("a1", "planner", "planner", "planner")]
        backlog = [BacklogTask(task=_task("t1", criticity="could"))]

        plans = plan_assignments(backlog, agents, NOW)

        assert plans[0].team is None
        assert plans[0].reason == "ningún agente del catálogo cubre el arquetipo hard: astronaut"
        assert "astronaut" in plans[0].reason

    def test_more_tasks_than_agents_places_what_it_can_and_reports_the_rest_as_busy(self) -> None:
        """Con más tareas que agentes, el reparto coloca las que puede y las demás vuelven ocupadas."""
        agents = [
            _agent("a1", "astronaut", "astronaut", "astronaut"),
            _agent("a2", "astronaut", "astronaut", "astronaut"),
        ]
        backlog = [
            BacklogTask(
                task=_task(
                    "t1",
                    criticity="could",
                    hard="astronaut",
                    medium="astronaut",
                    soft="astronaut",
                )
            ),
            BacklogTask(
                task=_task(
                    "t2",
                    criticity="could",
                    hard="astronaut",
                    medium="astronaut",
                    soft="astronaut",
                )
            ),
            BacklogTask(
                task=_task(
                    "t3",
                    criticity="could",
                    hard="astronaut",
                    medium="astronaut",
                    soft="astronaut",
                )
            ),
        ]

        plans = plan_assignments(backlog, agents, NOW)

        assert plans[0].team is not None
        assert plans[1].team is None
        assert plans[2].team is None
        busy = (
            "todos los agentes del catálogo que cubren el arquetipo hard: astronaut están ocupados"
        )
        assert plans[1].reason == busy
        assert plans[2].reason == busy


class TestAssignTeams:
    async def test_assigns_every_task_without_a_team_in_one_operation(self) -> None:
        """Una sola operación reparte todas las tareas sin equipo."""
        agents = [
            _agent("a1", "astronaut", "creative", "symbolist"),
            _agent("a2", "planner", "planner", "dreambuilder"),
            _agent("a3", "philosopher", "philosopher", "symbolist"),
            _agent("a4", "astronaut", "creative", "symbolist"),
            _agent("a5", "planner", "planner", "dreambuilder"),
            _agent("a6", "philosopher", "philosopher", "symbolist"),
        ]
        backlog = [
            BacklogTask(task=_task("t1", criticity="must")),
            BacklogTask(task=_task("t2", criticity="could")),
        ]
        use_case, _, _, _ = _use_case(backlog, agents)

        result = await use_case.execute()

        assert [assignment.task_id for assignment in result.assignments] == ["t1", "t2"]
        assert all(assignment.team_id for assignment in result.assignments)

    async def test_tasks_that_already_have_a_team_are_left_out(self) -> None:
        """Las tareas que ya tienen equipo no vuelven a repartirse."""
        agents = [_agent("a1", "astronaut", "creative", "symbolist")]
        backlog = [
            BacklogTask(task=_task("t1")),
            BacklogTask(task=_task("t2")),
        ]
        use_case, _, _, _ = _use_case(
            backlog,
            agents,
            repository=RecordingTeamRepository(assigned_task_ids={"t1"}),
        )

        result = await use_case.execute()

        assert [assignment.task_id for assignment in result.assignments] == ["t2"]

    async def test_returns_the_team_its_members_its_score_and_its_explanation(self) -> None:
        """Cada tarea colocada trae equipo, miembros, puntuación y explicación."""
        agents = [
            _agent("a1", "astronaut", "creative", "symbolist"),
            _agent("a2", "planner", "planner", "dreambuilder"),
            _agent("a3", "philosopher", "philosopher", "symbolist"),
        ]
        backlog = [BacklogTask(task=_task("t1"))]
        use_case, _, _, _ = _use_case(backlog, agents)

        result = await use_case.execute()

        assignment = result.assignments[0]
        assert assignment.team_id
        assert [member.agent_id for member in assignment.members] == ["a1", "a2", "a3"]
        assert assignment.score is not None
        assert assignment.explanation is not None
        assert assignment.reason is None

    async def test_returns_the_unplaced_tasks_with_their_reason_and_keeps_assigning_the_rest(
        self,
    ) -> None:
        """Una tarea que no se coloca no detiene el reparto de las demás."""
        agents = [_agent("a1", "planner", "planner", "planner")]
        backlog = [
            BacklogTask(task=_task("t1")),
            BacklogTask(task=_task("t2", hard="planner", medium="planner", soft="planner")),
        ]
        use_case, _, _, _ = _use_case(backlog, agents)

        result = await use_case.execute()

        assert [assignment.task_id for assignment in result.assignments] == ["t1", "t2"]
        unplaced = {assignment.task_id: assignment for assignment in result.assignments}["t1"]
        placed = {assignment.task_id: assignment for assignment in result.assignments}["t2"]
        assert unplaced.team_id is None
        assert "astronaut" in unplaced.reason
        assert placed.team_id is not None

    async def test_more_tasks_than_agents_returns_every_task_and_keeps_the_operation_alive(
        self,
    ) -> None:
        """Con más tareas que agentes el reparto devuelve una entrada por tarea, sin tumbar la operación."""
        agents = [
            _agent("a1", "astronaut", "astronaut", "astronaut"),
            _agent("a2", "astronaut", "astronaut", "astronaut"),
        ]
        backlog = [
            BacklogTask(
                task=_task(
                    "t1",
                    criticity="could",
                    hard="astronaut",
                    medium="astronaut",
                    soft="astronaut",
                )
            ),
            BacklogTask(
                task=_task(
                    "t2",
                    criticity="could",
                    hard="astronaut",
                    medium="astronaut",
                    soft="astronaut",
                )
            ),
            BacklogTask(
                task=_task(
                    "t3",
                    criticity="could",
                    hard="astronaut",
                    medium="astronaut",
                    soft="astronaut",
                )
            ),
        ]
        use_case, _, _, _ = _use_case(backlog, agents)

        result = await use_case.execute()

        assert [assignment.task_id for assignment in result.assignments] == ["t1", "t2", "t3"]
        placed = [assignment for assignment in result.assignments if assignment.team_id is not None]
        unplaced = [assignment for assignment in result.assignments if assignment.team_id is None]
        assert len(placed) == 1
        assert len(unplaced) == 2
        assert all("ocupados" in assignment.reason for assignment in unplaced)

    async def test_returns_the_tasks_in_the_reparto_order(self) -> None:
        """El resultado va en el orden del reparto."""
        agents = [
            _agent("a1", "astronaut", "creative", "symbolist"),
            _agent("a2", "planner", "planner", "dreambuilder"),
            _agent("a3", "philosopher", "philosopher", "symbolist"),
        ]
        backlog = [
            BacklogTask(task=_task("t-could", criticity="could")),
            BacklogTask(task=_task("t-must", criticity="must")),
        ]
        use_case, _, _, _ = _use_case(backlog, agents)

        result = await use_case.execute()

        assert [assignment.task_id for assignment in result.assignments] == [
            "t-must",
            "t-could",
        ]

    async def test_saves_each_composed_team_linked_to_its_task(self) -> None:
        """Cada equipo compuesto se guarda asociado a su tarea."""
        agents = [
            _agent("a1", "astronaut", "creative", "symbolist"),
            _agent("a2", "planner", "planner", "dreambuilder"),
            _agent("a3", "philosopher", "philosopher", "symbolist"),
        ]
        backlog = [BacklogTask(task=_task("t1"))]
        use_case, repo, _, _ = _use_case(backlog, agents)

        result = await use_case.execute()

        assert len(repo.saved) == 1
        team, task_id = repo.saved[0]
        assert task_id == "t1"
        assert team.id == result.assignments[0].team_id

    async def test_does_not_save_any_team_for_an_unplaced_task(self) -> None:
        """Una tarea sin colocar no guarda ningún equipo."""
        agents = [_agent("a1", "planner", "planner", "planner")]
        backlog = [BacklogTask(task=_task("t1"))]
        use_case, repo, _, _ = _use_case(backlog, agents)

        result = await use_case.execute()

        assert result.assignments[0].team_id is None
        assert repo.saved == []

    async def test_publishes_team_composed_for_every_assigned_team(self) -> None:
        """Se publica TeamComposed por cada equipo compuesto."""
        agents = [
            _agent("a1", "astronaut", "creative", "symbolist"),
            _agent("a2", "planner", "planner", "dreambuilder"),
            _agent("a3", "philosopher", "philosopher", "symbolist"),
        ]
        backlog = [BacklogTask(task=_task("t1"))]
        use_case, _, _, bus = _use_case(backlog, agents)

        await use_case.execute()

        assert len(bus.events) == 1
        event = bus.events[0]
        assert event.event_type == "TeamComposed"
        assert event.payload["task_id"] == "t1"

    async def test_persists_the_clone_in_the_catalog(self) -> None:
        """El clon se registra en el catálogo con su nombre y su perfil."""
        agents = [_agent("a1", "astronaut", "creative", "symbolist")]
        backlog = [
            BacklogTask(task=_task("t1", hard="astronaut", medium="astronaut", soft="astronaut")),
            BacklogTask(task=_task("t2", hard="astronaut", medium="astronaut", soft="astronaut")),
        ]
        use_case, _, cloner, _ = _use_case(backlog, agents)

        await use_case.execute()

        assert len(cloner.saved) == 1
        assert cloner.saved[0].name == "a1 (clon 1)"
        assert cloner.saved[0].profile == agents[0].profile

    async def test_returns_the_clone_in_the_result_of_the_cloned_task(self) -> None:
        """El resultado de la tarea clonada dice qué agente se clonó y el id del clon."""
        agents = [_agent("a1", "astronaut", "creative", "symbolist")]
        backlog = [
            BacklogTask(task=_task("t1", hard="astronaut", medium="astronaut", soft="astronaut")),
            BacklogTask(task=_task("t2", hard="astronaut", medium="astronaut", soft="astronaut")),
        ]
        use_case, _, _, _ = _use_case(backlog, agents)

        result = await use_case.execute()

        clone = result.assignments[1].clone
        assert clone is not None
        assert clone.agent_name == "a1 (clon 1)"
        assert clone.cloned_from_agent_id == "a1"
        assert clone.agent_id != "a1"

    async def test_an_empty_backlog_returns_an_empty_result(self) -> None:
        """Sin tareas sin equipo el reparto es vacío."""
        use_case, _, _, _ = _use_case([], [])

        result = await use_case.execute()

        assert result.assignments == []

    async def test_the_order_is_computed_once_over_the_whole_catalog(self) -> None:
        """El orden sale del catálogo completo, no de los agentes libres que quedan."""
        agents = [
            _agent("x1", "astronaut", "astronaut", "astronaut"),
            _agent("x2", "planner", "planner", "planner"),
            _agent("x3", "creative", "creative", "creative"),
            _agent("x4", "symbolist", "symbolist", "symbolist"),
        ]
        backlog = [
            BacklogTask(
                task=_task(
                    "z-task",
                    criticity="could",
                    hard="astronaut",
                    medium="astronaut",
                    soft="astronaut",
                )
            ),
            BacklogTask(
                task=_task(
                    "a-task",
                    criticity="could",
                    hard="planner",
                    medium="planner",
                    soft="planner",
                )
            ),
        ]
        use_case, _, _, _ = _use_case(backlog, agents)

        result = await use_case.execute()

        assert [assignment.task_id for assignment in result.assignments] == [
            "z-task",
            "a-task",
        ]
