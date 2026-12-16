"""Mapeo de excepciones del módulo agents a respuestas HTTP."""
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from coetus.agents.domain.exceptions.agent import AgentNotFoundError, InvalidProfileError
from coetus.shared.infrastructure.logger import get_logger

logger = get_logger(__name__)


def register_exception_handlers(app: FastAPI) -> None:
    """Registra los handlers de excepciones del módulo agents."""

    @app.exception_handler(AgentNotFoundError)
    async def _agent_not_found(request: Request, exc: AgentNotFoundError) -> JSONResponse:
        """Devuelve 404 cuando el agente no existe."""
        logger.info("agent_not_found", error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app.exception_handler(InvalidProfileError)
    async def _invalid_profile(request: Request, exc: InvalidProfileError) -> JSONResponse:
        """Devuelve 422 cuando el arquetipo o el nivel están fuera del catálogo."""
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": str(exc)},
        )
