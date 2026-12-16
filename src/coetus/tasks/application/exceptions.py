"""Excepciones de la capa de aplicación del módulo tasks."""


class UseCaseException(Exception):
    """Base para errores de casos de uso."""


class ClassifierUnavailableError(UseCaseException):
    """El clasificador no está disponible o devolvió una respuesta inválida."""
