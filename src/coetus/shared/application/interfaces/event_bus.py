"""Puertos del bus de eventos."""
from abc import ABC, abstractmethod

from coetus.shared.domain.events import DomainEvent


class EventHandler(ABC):
    """Reacciona a un evento de dominio."""

    @abstractmethod
    async def handle(self, event: DomainEvent) -> None: ...


class EventBus(ABC):
    """Publica eventos y reparte a los suscriptores."""

    @abstractmethod
    async def publish(self, event: DomainEvent) -> None: ...

    @abstractmethod
    def subscribe(self, event_type: str, handler: EventHandler) -> None: ...
