"""Query que propone el borrador del contrato de una tarea con una sola llamada al modelo."""
from coetus.agents.domain.entities.agent import Agent
from coetus.execution.application.dtos.contract_draft_context import (
    ContractDraftContext,
    DraftMember,
    DraftProfile,
)
from coetus.execution.application.dtos.contract_draft_result import (
    ContractDraftResult,
    ProblemResult,
)
from coetus.execution.application.dtos.unit_draft import InterfaceDraft, UnitDraft
from coetus.execution.application.interfaces.agent_catalog import AgentCatalog
from coetus.execution.application.interfaces.contract_drafter import ContractDrafter
from coetus.execution.application.interfaces.task_reader import TaskReader
from coetus.execution.application.interfaces.team_reader import TeamReader
from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import TaskNotComposedError
from coetus.execution.domain.services.contract_draft import collect_contract_problems
from coetus.execution.domain.value_objects.artifact_status import FREE_STATUS, ArtifactStatus
from coetus.execution.domain.value_objects.contract_problem import (
    RULE_EMPTY_ARTIFACT,
    RULE_INVALID_INTERFACE,
    ContractProblem,
)
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import PENDING_UNIT_STATUS, UnitStatus
from coetus.shared.domain.exceptions import ValidationError
from coetus.tasks.domain.exceptions.task import TaskNotFoundError


class DraftContract:
    """Propone el borrador del contrato de una tarea con una sola llamada al modelo."""

    def __init__(
        self,
        task_reader: TaskReader | None = None,
        team_reader: TeamReader | None = None,
        agent_catalog: AgentCatalog | None = None,
        contract_drafter: ContractDrafter | None = None,
    ) -> None:
        self._task_reader = task_reader
        self._team_reader = team_reader
        self._agent_catalog = agent_catalog
        self._contract_drafter = contract_drafter

    async def execute(self, task_id: str, hints: str = "") -> ContractDraftResult:
        """Devuelve el borrador de la tarea y su equipo, con sus problemas; no persiste nada."""
        task = await self._task_reader.find_task(task_id)
        if task is None:
            raise TaskNotFoundError(task_id)
        team = await self._team_reader.find_team_for_task(task_id)
        if team is None:
            raise TaskNotComposedError(task_id)
        members = _team_members(await self._agent_catalog.list_agents(), list(team.member_ids))
        proposal = await self._contract_drafter.draft(
            ContractDraftContext(
                task_id=task.id,
                text=task.text,
                title=task.title,
                required_profile=DraftProfile(
                    hard=task.required_profile.hard.value,
                    medium=task.required_profile.medium.value,
                    soft=task.required_profile.soft.value,
                ),
                criticity=task.criticity.value,
                members=[
                    DraftMember(
                        agent_id=agent.id,
                        name=agent.name,
                        profile=DraftProfile(
                            hard=agent.profile.hard.value,
                            medium=agent.profile.medium.value,
                            soft=agent.profile.soft.value,
                        ),
                    )
                    for agent in members
                ],
                hints=hints,
            )
        )
        units, problems = _domain_units(proposal.units)
        interfaces, interface_problems = _domain_interfaces(proposal.interfaces)
        problems += interface_problems
        problems += collect_contract_problems(units, interfaces, list(team.member_ids))
        return ContractDraftResult(
            task_id=task.id,
            team_id=team.id,
            member_ids=list(team.member_ids),
            units=list(proposal.units),
            interfaces=list(proposal.interfaces),
            problems=[ProblemResult.from_problem(problem) for problem in problems],
        )


def _team_members(agents: list[Agent], member_ids: list[str]) -> list[Agent]:
    """Los miembros del equipo en su orden, omitiendo a quien no esté en el catálogo."""
    by_id = {agent.id: agent for agent in agents}
    return [by_id[member_id] for member_id in member_ids if member_id in by_id]


def _domain_units(drafts: list[UnitDraft]) -> tuple[list[Unit], list[ContractProblem]]:
    """Traduce los borradores de unidad a unidades de dominio, marcando los artefactos vacíos."""
    units: list[Unit] = []
    problems: list[ContractProblem] = []
    for draft in drafts:
        artifacts: list[Artifact] = []
        for path in draft.artifacts:
            try:
                artifact = Artifact(
                    path=path,
                    unit_id=draft.id,
                    status=ArtifactStatus(FREE_STATUS),
                )
            except ValidationError as exc:
                problems.append(
                    ContractProblem(
                        rule=RULE_EMPTY_ARTIFACT,
                        detail=str(exc),
                        unit_id=draft.id,
                        artifact=path,
                    )
                )
                continue
            artifacts.append(artifact)
        units.append(
            Unit(
                id=draft.id,
                title=draft.title,
                agent_id=draft.agent_id,
                artifacts=artifacts,
                depends_on=list(draft.depends_on),
                criterion=draft.criterion,
                status=UnitStatus(PENDING_UNIT_STATUS),
            )
        )
    return units, problems


def _domain_interfaces(
    drafts: list[InterfaceDraft],
) -> tuple[list[InterfaceDeclaration], list[ContractProblem]]:
    """Traduce los borradores de interfaz a value objects, marcando los que el VO rechaza."""
    interfaces: list[InterfaceDeclaration] = []
    problems: list[ContractProblem] = []
    for draft in drafts:
        try:
            interface = InterfaceDeclaration(
                signature=draft.signature,
                produces=draft.produces,
                consumes=draft.consumes,
                artifact=draft.artifact or "",
            )
        except ValidationError as exc:
            problems.append(
                ContractProblem(
                    rule=RULE_INVALID_INTERFACE,
                    detail=str(exc),
                    unit_id=draft.produces,
                )
            )
            continue
        interfaces.append(interface)
    return interfaces, problems
