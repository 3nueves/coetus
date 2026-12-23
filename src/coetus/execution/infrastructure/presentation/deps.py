"""Inyección de dependencias del módulo execution (el contrato y la ejecución)."""
from collections.abc import AsyncGenerator, Callable
from typing import Annotated

from fastapi import BackgroundTasks, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.execution.application.commands.create_contract import CreateContract
from coetus.execution.application.commands.deliver_unit import DeliverUnit
from coetus.execution.application.commands.launch_execution import LaunchExecution
from coetus.execution.application.commands.reserve_artifact import ReserveArtifact
from coetus.execution.application.queries.draft_contract import DraftContract
from coetus.execution.application.queries.get_contract import GetContract
from coetus.execution.application.queries.get_execution import GetExecution
from coetus.execution.application.queries.list_executions import ListExecutions
from coetus.execution.application.queries.list_unit_titles import ListUnitTitles
from coetus.execution.application.queries.list_units import ListUnits
from coetus.execution.infrastructure.adapters.agent_catalog_adapter import AgentCatalogAdapter
from coetus.execution.infrastructure.adapters.task_read_adapter import TaskReadAdapter
from coetus.execution.infrastructure.adapters.team_read_adapter import TeamReadAdapter
from coetus.execution.infrastructure.repositories.contract_repository import (
    SQLAlchemyContractRepository,
)
from coetus.execution.infrastructure.repositories.execution_repository import (
    SQLAlchemyExecutionRepository,
)
from coetus.shared.infrastructure.database import get_db_session as _get_db_session


async def get_db_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """Entrega una sesión por petición y confirma la transacción al terminar."""
    async for session in _get_db_session(request.app.state.session_factory):
        yield session
        await session.commit()


def get_contract_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SQLAlchemyContractRepository:
    """Construye el repositorio de contratos de la petición."""
    return SQLAlchemyContractRepository(session)


def get_create_contract(
    request: Request,
    repository: Annotated[SQLAlchemyContractRepository, Depends(get_contract_repository)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CreateContract:
    """Construye el caso de uso que crea el contrato."""
    return CreateContract(
        task_reader=TaskReadAdapter(session),
        team_reader=TeamReadAdapter(session),
        contract_repository=repository,
        event_bus=request.app.state.event_bus,
    )


def get_draft_contract(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DraftContract:
    """Construye el caso de uso que propone el borrador del contrato."""
    return DraftContract(
        task_reader=TaskReadAdapter(session),
        team_reader=TeamReadAdapter(session),
        agent_catalog=AgentCatalogAdapter(session),
        contract_drafter=request.app.state.contract_drafter,
    )


def get_get_contract(
    repository: Annotated[SQLAlchemyContractRepository, Depends(get_contract_repository)],
) -> GetContract:
    """Construye la query que lee el contrato."""
    return GetContract(contract_repository=repository)


def get_list_units(
    repository: Annotated[SQLAlchemyContractRepository, Depends(get_contract_repository)],
) -> ListUnits:
    """Construye la query que lista las unidades del contrato."""
    return ListUnits(contract_repository=repository)


def get_reserve_artifact(
    request: Request,
    repository: Annotated[SQLAlchemyContractRepository, Depends(get_contract_repository)],
) -> ReserveArtifact:
    """Construye el caso de uso que reserva un artefacto."""
    return ReserveArtifact(
        contract_repository=repository,
        event_bus=request.app.state.event_bus,
    )


def get_deliver_unit(
    request: Request,
    repository: Annotated[SQLAlchemyContractRepository, Depends(get_contract_repository)],
) -> DeliverUnit:
    """Construye el caso de uso que entrega una unidad."""
    return DeliverUnit(
        contract_repository=repository,
        event_bus=request.app.state.event_bus,
    )


def get_execution_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SQLAlchemyExecutionRepository:
    """Construye el repositorio de ejecuciones de la petición."""
    return SQLAlchemyExecutionRepository(session)


def get_launch_execution(
    request: Request,
    contract_repository: Annotated[
        SQLAlchemyContractRepository, Depends(get_contract_repository)
    ],
    execution_repository: Annotated[
        SQLAlchemyExecutionRepository, Depends(get_execution_repository)
    ],
) -> LaunchExecution:
    """Construye el caso de uso que lanza la ejecución."""
    return LaunchExecution(
        contract_repository=contract_repository,
        execution_repository=execution_repository,
        price_per_million_tokens=request.app.state.price_per_million_tokens,
    )


def get_get_execution(
    request: Request,
    repository: Annotated[SQLAlchemyExecutionRepository, Depends(get_execution_repository)],
) -> GetExecution:
    """Construye la query que lee la ejecución."""
    return GetExecution(
        execution_repository=repository,
        price_per_million_tokens=request.app.state.price_per_million_tokens,
    )


def get_list_executions(
    request: Request,
    repository: Annotated[SQLAlchemyExecutionRepository, Depends(get_execution_repository)],
) -> ListExecutions:
    """Construye la query que lee las ejecuciones recientes."""
    return ListExecutions(
        execution_repository=repository,
        price_per_million_tokens=request.app.state.price_per_million_tokens,
    )


def get_list_unit_titles(
    repository: Annotated[SQLAlchemyContractRepository, Depends(get_contract_repository)],
) -> ListUnitTitles:
    """Construye la query que lee los títulos de las unidades de varios contratos."""
    return ListUnitTitles(contract_repository=repository)


def get_schedule_execution(
    request: Request,
    background: BackgroundTasks,
) -> Callable[[str], None]:
    """Devuelve la función que encola la tarea de fondo de la ejecución."""
    return lambda execution_id: background.add_task(request.app.state.run_execution_fn, execution_id)
