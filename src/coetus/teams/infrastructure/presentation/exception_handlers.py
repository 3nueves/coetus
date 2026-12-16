"""Mapeo de excepciones del módulo teams a respuestas HTTP."""
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from coetus.shared.infrastructure.logger import get_logger
from coetus.teams.domain.exceptions.team import UncoveredHardArchetypeError

logger = get_logger(__name__)


def register_exception_handlers(app: FastAPI) -> None:
    """Registra los handlers de excepciones del módulo teams."""

    @app.exception_handler(UncoveredHardArchetypeError)
    async def _uncovered_hard_archetype(
        request: Request,
        exc: UncoveredHardArchetypeError,
    ) -> JSONResponse:
        """Devuelve 409 cuando ningún agente cubre el arquetipo hard."""
        logger.warning("uncovered_hard_archetype", archetype=exc.archetype)
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": str(exc), "archetype": exc.archetype},
        )
