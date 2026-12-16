"""Fakes y factorías compartidas por los tests del módulo tasks."""
from coetus.tasks.application.dtos.classified_task import ClassifiedTask


class FakeClassifier:
    """Clasificador de prueba: devuelve las tareas que se le indican."""

    def __init__(self, classified: list[ClassifiedTask]) -> None:
        self._classified = classified
        self.calls: list[str] = []

    async def classify(self, text: str) -> list[ClassifiedTask]:
        """Registra la frase y devuelve las tareas prefijadas."""
        self.calls.append(text)
        return list(self._classified)


class BrokenClassifier:
    """Clasificador de prueba que siempre falla."""

    async def classify(self, text: str) -> list[ClassifiedTask]:
        """Simula un fallo de red del modelo."""
        raise ConnectionError("el modelo no responde")


def classified_task(
    hard: str = "astronaut",
    medium: str = "planner",
    soft: str = "symbolist",
    criticity: str = "must",
    confidence: float = 0.9,
    title: str = "Registro de usuario",
) -> ClassifiedTask:
    """Construye la salida del clasificador para una tarea."""
    return ClassifiedTask(
        title=title,
        hard=hard,
        medium=medium,
        soft=soft,
        criticity=criticity,
        confidence=confidence,
    )
