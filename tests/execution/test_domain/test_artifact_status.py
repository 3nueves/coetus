"""Tests del estado del artefacto y de sus transiciones."""
import pytest

from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.exceptions.contract import EmptyArtifactPathError
from coetus.execution.domain.value_objects.artifact_status import (
    DELIVERED_STATUS,
    FREE_STATUS,
    RESERVED_STATUS,
    ArtifactStatus,
)
from coetus.shared.domain.exceptions import ValidationError


class TestArtifactStatus:
    def test_accepts_the_three_valid_states(self) -> None:
        """Los tres estados del catálogo son válidos."""
        assert ArtifactStatus(FREE_STATUS).value == "libre"
        assert ArtifactStatus(RESERVED_STATUS).value == "reservado"
        assert ArtifactStatus(DELIVERED_STATUS).value == "entregado"

    def test_rejects_any_other_value(self) -> None:
        """Un estado fuera del catálogo es un error de validación."""
        with pytest.raises(ValidationError):
            ArtifactStatus("volando")


class TestArtifact:
    def test_rejects_an_empty_path(self) -> None:
        """Un artefacto sin ruta no existe."""
        with pytest.raises(EmptyArtifactPathError):
            Artifact(path="   ", unit_id="u1", status=ArtifactStatus(FREE_STATUS))

    def test_reserve_returns_a_new_artifact_without_mutating_the_original(self) -> None:
        """Reservar devuelve un artefacto nuevo y deja intacto el original."""
        original = Artifact(path="a.py", unit_id="u1", status=ArtifactStatus(FREE_STATUS))

        reserved = original.reserve()

        assert reserved.status.value == RESERVED_STATUS
        assert original.status.value == FREE_STATUS
        assert reserved is not original

    def test_deliver_returns_a_new_artifact_without_mutating_the_original(self) -> None:
        """Entregar devuelve un artefacto nuevo y deja intacto el original."""
        original = Artifact(path="a.py", unit_id="u1", status=ArtifactStatus(RESERVED_STATUS))

        delivered = original.deliver()

        assert delivered.status.value == DELIVERED_STATUS
        assert original.status.value == RESERVED_STATUS
        assert delivered is not original
