"""Excepciones de aplicación del módulo execution (la ejecución)."""
from coetus.shared.domain.token_usage import TokenUsage


class UseCaseException(Exception):
    """Base para errores de casos de uso."""


class AgentRunError(UseCaseException):
    """El agente no pudo escribir los ficheros de su unidad.

    Si el modelo llegó a responder, lleva en `usage` el uso conocido de ese turno: un turno que se
    pagó no se pierde aunque su escritura se rechace.
    """

    def __init__(self, message: str, usage: TokenUsage | None = None) -> None:
        super().__init__(message)
        self.usage = usage


class ContractDraftUnavailableError(UseCaseException):
    """El redactor no respondió o devolvió algo que no es un borrador."""
