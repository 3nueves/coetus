"""Tests de estructura: openapi.yaml es exactamente el esquema que genera la app."""
from pathlib import Path

import yaml

from coetus.main import app

OPENAPI_YAML = Path(__file__).resolve().parents[2] / "openapi.yaml"


def test_openapi_yaml_matches_the_app_schema() -> None:
    """El `openapi.yaml` del repo es el de la app: regenerarlo no cambia nada."""
    generated = yaml.dump(
        app.openapi(),
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=False,
    )

    assert OPENAPI_YAML.read_text(encoding="utf-8") == generated


def test_openapi_includes_the_assign_operation() -> None:
    """El esquema exportado incluye la operación nueva del reparto global."""
    schema = yaml.safe_load(OPENAPI_YAML.read_text(encoding="utf-8"))

    assert "/api/v1/teams/assign" in schema["paths"]
    assert "post" in schema["paths"]["/api/v1/teams/assign"]
