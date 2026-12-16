"""Tests de la comprobación de la clave de API de los endpoints que mutan."""
import secrets

import pytest

from coetus.shared.infrastructure.presentation.api_key import (
    api_key_configured,
    api_key_matches,
)


class TestApiKeyConfigured:
    def test_a_key_with_content_is_configured(self) -> None:
        """Una clave con contenido cuenta como configurada."""
        assert api_key_configured("secreta") is True

    def test_empty_and_blank_keys_are_not_configured(self) -> None:
        """Una clave vacía o solo con espacios es «sin clave»: el uso local de hoy."""
        assert api_key_configured("") is False
        assert api_key_configured("   ") is False
        assert api_key_configured("\t") is False


class TestApiKeyMatches:
    def test_matches_accepts_the_same_key(self) -> None:
        """La clave correcta coincide."""
        assert api_key_matches("secreta", "secreta") is True

    def test_matches_rejects_a_different_key(self) -> None:
        """Una clave distinta no coincide."""
        assert api_key_matches("otra", "secreta") is False

    def test_matches_rejects_a_missing_header(self) -> None:
        """Sin cabecera no hay coincidencia."""
        assert api_key_matches(None, "secreta") is False

    def test_the_comparison_uses_secrets_compare_digest(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """La comparación es en tiempo constante, con `secrets.compare_digest`."""
        calls: list[tuple[bytes, bytes]] = []
        original = secrets.compare_digest

        def spy(left: bytes, right: bytes) -> bool:
            calls.append((left, right))
            return original(left, right)

        monkeypatch.setattr(secrets, "compare_digest", spy)

        assert api_key_matches("secreta", "secreta") is True
        assert calls == [(b"secreta", b"secreta")]

    def test_a_non_ascii_key_does_not_raise(self) -> None:
        """Una clave con acentos se compara en bytes UTF-8 y no provoca un error."""
        assert api_key_matches("clave-con-ñ", "otra-clave") is False
        assert api_key_matches("clave-con-ñ", "clave-con-ñ") is True

    def test_the_configured_key_is_compared_verbatim(self) -> None:
        """La comparación es literal: no se recortan los espacios de las claves."""
        assert api_key_matches("secreta", " secreta ") is False
