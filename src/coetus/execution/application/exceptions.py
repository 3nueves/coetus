"""Excepciones de aplicación del módulo execution (la ejecución)."""


class UseCaseException(Exception):
    """Base para errores de casos de uso."""


class AgentRunError(UseCaseException):
    """El agente no pudo escribir los ficheros de su unidad."""


class ContractDraftUnavailableError(UseCaseException):
    """El redactor no respondió o devolvió algo que no es un borrador."""
