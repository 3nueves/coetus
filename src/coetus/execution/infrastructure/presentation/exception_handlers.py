"""Mapeo de excepciones del módulo execution a respuestas HTTP."""
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from coetus.execution.application.exceptions import ContractDraftUnavailableError
from coetus.execution.domain.exceptions.contract import (
    ArtifactAlreadyDeliveredError,
    ArtifactAlreadyReservedError,
    ArtifactNotOwnedError,
    ContractNotFoundError,
    CyclicDependencyError,
    DuplicateArtifactOwnerError,
    DuplicateUnitError,
    EmptyArtifactPathError,
    EmptyContractError,
    EmptyCriterionError,
    InterfaceArtifactNotOwnedError,
    TaskNotComposedError,
    UnitAgentNotInTeamError,
    UnitAlreadyDeliveredError,
    UnitNotFoundError,
    UnitNotReservedError,
    UnknownDependencyError,
    UnknownInterfaceUnitError,
)
from coetus.execution.domain.exceptions.execution import (
    ExecutionAlreadyStartedError,
    ExecutionNotFoundError,
    InvalidWorkspacePathError,
)
from coetus.shared.infrastructure.logger import get_logger

logger = get_logger(__name__)

NOT_FOUND_EXCEPTIONS = (
    ContractNotFoundError,
    UnitNotFoundError,
    ExecutionNotFoundError,
)
UNPROCESSABLE_EXCEPTIONS = (
    EmptyContractError,
    DuplicateUnitError,
    EmptyCriterionError,
    EmptyArtifactPathError,
    UnitAgentNotInTeamError,
    DuplicateArtifactOwnerError,
    UnknownDependencyError,
    CyclicDependencyError,
    UnknownInterfaceUnitError,
    InterfaceArtifactNotOwnedError,
    UnitNotReservedError,
    InvalidWorkspacePathError,
)
CONFLICT_EXCEPTIONS = (
    ArtifactNotOwnedError,
    ArtifactAlreadyReservedError,
    ArtifactAlreadyDeliveredError,
    UnitAlreadyDeliveredError,
    TaskNotComposedError,
    ExecutionAlreadyStartedError,
)
UNAVAILABLE_EXCEPTIONS = (ContractDraftUnavailableError,)


async def _not_found(request: Request, exc: Exception) -> JSONResponse:
    """Devuelve 404 cuando el contrato o la unidad no existen."""
    logger.info("execution_not_found", error=str(exc))
    return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})


async def _unprocessable(request: Request, exc: Exception) -> JSONResponse:
    """Devuelve 422 cuando el contrato o la entrega no son válidos."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": str(exc)},
    )


async def _conflict(request: Request, exc: Exception) -> JSONResponse:
    """Devuelve 409 cuando la propiedad o el estado impiden la operación."""
    logger.warning("execution_conflict", error=str(exc))
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)})


async def _unavailable(request: Request, exc: Exception) -> JSONResponse:
    """Devuelve 502 cuando el redactor no responde o devuelve basura."""
    logger.error("contract_drafter_unavailable", error=str(exc))
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"detail": "el redactor no está disponible"},
    )


def _register(app: FastAPI, exceptions: tuple[type[Exception], ...], handler) -> None:
    """Registra un mismo handler para un grupo de excepciones."""
    for exception in exceptions:
        app.add_exception_handler(exception, handler)


def register_exception_handlers(app: FastAPI) -> None:
    """Registra los handlers de excepciones del módulo execution."""
    _register(app, NOT_FOUND_EXCEPTIONS, _not_found)
    _register(app, UNPROCESSABLE_EXCEPTIONS, _unprocessable)
    _register(app, CONFLICT_EXCEPTIONS, _conflict)
    _register(app, UNAVAILABLE_EXCEPTIONS, _unavailable)
