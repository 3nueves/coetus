"""Excepciones base del shared kernel."""


class DomainException(Exception):
    """Base para todas las excepciones de dominio."""


class ValidationError(DomainException):
    """Un valor no cumple las reglas del dominio."""


class EntityNotFoundError(DomainException):
    """Se busca una entidad que no existe."""


class EntityAlreadyExistsError(DomainException):
    """Se intenta crear una entidad que ya existe."""


class InvalidStateError(DomainException):
    """La entidad no está en un estado válido para la operación."""


class BusinessRuleViolationError(DomainException):
    """Se viola una regla de negocio."""
