"""Reglas del contrato devueltas como problemas: comprueba todo, no lanza nada."""
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import (
    CyclicDependencyError,
    DuplicateArtifactOwnerError,
    DuplicateUnitError,
    EmptyContractError,
    EmptyCriterionError,
    InterfaceArtifactNotOwnedError,
    UnitAgentNotInTeamError,
    UnknownDependencyError,
    UnknownInterfaceUnitError,
)
from coetus.execution.domain.services import contract_rules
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
    ContractProblem,
)
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration


def collect_contract_problems(
    units: list[Unit],
    interfaces: list[InterfaceDeclaration],
    member_ids: list[str],
) -> list[ContractProblem]:
    """Comprueba todas las reglas del contrato y devuelve los problemas, sin lanzar."""
    problems: list[ContractProblem] = []
    problems.extend(_empty_units_problems(units))
    problems.extend(_duplicate_unit_problems(units))
    problems.extend(_empty_criterion_problems(units))
    problems.extend(_unit_without_artifacts_problems(units))
    problems.extend(_agent_not_in_team_problems(units, member_ids))
    problems.extend(_artifact_owner_problems(units))
    dependency_problems = _dependency_problems(units)
    problems.extend(dependency_problems)
    if not dependency_problems:
        problems.extend(_cycle_problems(units))
    problems.extend(_interface_unit_problems(units, interfaces))
    problems.extend(_interface_artifact_problems(units, interfaces))
    return problems


def _empty_units_problems(units: list[Unit]) -> list[ContractProblem]:
    """El borrador no declara ninguna unidad."""
    if units:
        return []
    return [ContractProblem(rule=RULE_EMPTY_UNITS, detail=str(EmptyContractError()))]


def _duplicate_unit_problems(units: list[Unit]) -> list[ContractProblem]:
    """Dos unidades del borrador comparten identificador."""
    problems: list[ContractProblem] = []
    seen: set[str] = set()
    for unit in units:
        if unit.id in seen:
            problems.append(
                ContractProblem(
                    rule=RULE_DUPLICATE_UNIT,
                    detail=str(DuplicateUnitError(unit.id)),
                    unit_id=unit.id,
                )
            )
        seen.add(unit.id)
    return problems


def _empty_criterion_problems(units: list[Unit]) -> list[ContractProblem]:
    """El título o el criterio de una unidad están vacíos."""
    return [
        ContractProblem(
            rule=RULE_EMPTY_CRITERION,
            detail=str(EmptyCriterionError(unit.id)),
            unit_id=unit.id,
        )
        for unit in units
        if not unit.title.strip() or not unit.criterion.strip()
    ]


def _unit_without_artifacts_problems(units: list[Unit]) -> list[ContractProblem]:
    """Una unidad no declara ningún artefacto (lo aplica el schema del contrato)."""
    return [
        ContractProblem(
            rule=RULE_UNIT_WITHOUT_ARTIFACTS,
            detail=f"la unidad {unit.id} no declara ningún artefacto",
            unit_id=unit.id,
        )
        for unit in units
        if not unit.artifact_paths()
    ]


def _agent_not_in_team_problems(
    units: list[Unit],
    member_ids: list[str],
) -> list[ContractProblem]:
    """El agente de una unidad no pertenece al equipo de la tarea."""
    return [
        ContractProblem(
            rule=RULE_AGENT_NOT_IN_TEAM,
            detail=str(UnitAgentNotInTeamError(unit.id, unit.agent_id)),
            unit_id=unit.id,
        )
        for unit in units
        if unit.agent_id not in member_ids
    ]


def _artifact_owner_problems(units: list[Unit]) -> list[ContractProblem]:
    """Un artefacto del borrador está reclamado por más de una unidad."""
    try:
        contract_rules.assert_unique_artifact_owners(units)
    except DuplicateArtifactOwnerError as exc:
        return [
            ContractProblem(
                rule=RULE_DUPLICATE_ARTIFACT_OWNER,
                detail=str(exc),
                artifact=exc.path,
            )
        ]
    return []


def _dependency_problems(units: list[Unit]) -> list[ContractProblem]:
    """Una dependencia apunta a una unidad que no está o a sí misma."""
    try:
        contract_rules.assert_known_dependencies(units)
    except UnknownDependencyError as exc:
        return [
            ContractProblem(
                rule=RULE_UNKNOWN_DEPENDENCY,
                detail=str(exc),
                unit_id=exc.unit_id,
            )
        ]
    return []


def _cycle_problems(units: list[Unit]) -> list[ContractProblem]:
    """Las dependencias del borrador forman un ciclo."""
    try:
        contract_rules.assert_acyclic_dependencies(units)
    except CyclicDependencyError as exc:
        return [
            ContractProblem(
                rule=RULE_CYCLIC_DEPENDENCY,
                detail=str(exc),
                unit_id=exc.unit_id,
            )
        ]
    return []


def _interface_unit_problems(
    units: list[Unit],
    interfaces: list[InterfaceDeclaration],
) -> list[ContractProblem]:
    """Una interfaz referencia una unidad que no está en el borrador."""
    unit_ids = {unit.id for unit in units}
    problems: list[ContractProblem] = []
    for interface in interfaces:
        for unit_id in (interface.produces, interface.consumes):
            if unit_id not in unit_ids:
                problems.append(
                    ContractProblem(
                        rule=RULE_UNKNOWN_INTERFACE_UNIT,
                        detail=str(UnknownInterfaceUnitError(unit_id)),
                        unit_id=unit_id,
                    )
                )
    return problems


def _interface_artifact_problems(
    units: list[Unit],
    interfaces: list[InterfaceDeclaration],
) -> list[ContractProblem]:
    """El artefacto de una interfaz no pertenece a la unidad que la produce."""
    unit_ids = {unit.id for unit in units}
    problems: list[ContractProblem] = []
    for interface in interfaces:
        if interface.produces not in unit_ids or interface.consumes not in unit_ids:
            continue
        producing = _find_unit(units, interface.produces)
        paths = producing.artifact_paths() if producing is not None else []
        artifact = interface.artifact or (paths[0] if paths else "")
        if artifact not in paths:
            problems.append(
                ContractProblem(
                    rule=RULE_INTERFACE_ARTIFACT_NOT_OWNED,
                    detail=str(InterfaceArtifactNotOwnedError(interface.produces, artifact)),
                    unit_id=interface.produces,
                    artifact=artifact,
                )
            )
    return problems


def _find_unit(units: list[Unit], unit_id: str) -> Unit | None:
    """Devuelve la unidad con ese identificador, o None."""
    for unit in units:
        if unit.id == unit_id:
            return unit
    return None
