"""Comprobación de la clave de API de los endpoints que mutan."""
import secrets
from typing import Annotated

from fastapi import Header, HTTPException, Request, status

API_KEY_HEADER = "X-API-Key"
API_KEY_INVALID_DETAIL = "falta la cabecera X-API-Key o su valor no es correcto"


def api_key_configured(configured: str) -> bool:
    """Indica si hay una clave configurada (no vacía ni solo espacios)."""
    return bool(configured.strip())


def api_key_matches(provided: str | None, configured: str) -> bool:
    """Compara la clave recibida con la configurada en tiempo constante."""
    if provided is None:
        return False
    return secrets.compare_digest(provided.encode("utf-8"), configured.encode("utf-8"))


async def require_api_key(
    request: Request,
    x_api_key: Annotated[str | None, Header(alias=API_KEY_HEADER)] = None,
) -> None:
    """Exige la cabecera X-API-Key cuando hay una clave configurada."""
    configured: str = getattr(request.app.state, "api_key", "")
    if not api_key_configured(configured):
        return
    if not api_key_matches(x_api_key, configured):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=API_KEY_INVALID_DETAIL,
        )
