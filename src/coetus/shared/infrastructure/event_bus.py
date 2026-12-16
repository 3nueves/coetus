"""Implementación en memoria del bus de eventos."""
from collections import defaultdict

from coetus.shared.application.interfaces.event_bus import EventBus, EventHandler
from coetus.shared.domain.events import DomainEvent
from coetus.shared.infrastructure.logger import get_logger

logger = get_logger(__name__)


class InMemoryEventBus(EventBus):
    """Bus de eventos en memoria, para un solo proceso."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """Suscribe un handler a un tipo de evento."""
        self._handlers[event_type].append(handler)

    async def publish(self, event: DomainEvent) -> None:
        """Entrega el evento a todos los suscriptores de su tipo."""
        for handler in self._handlers.get(event.event_type, []):
            await handler.handle(event)
        logger.debug("event_published", event_type=event.event_type)
