"""Ayudantes compartidos por los adaptadores que parsean JSON de un modelo."""
import json
from typing import Any


def strip_code_fence(content: str) -> str:
    """Quita las vallas markdown que algunos modelos añaden alrededor del JSON."""
    text = content.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        text = text.rsplit("```", 1)[0]
    return text.strip()


def first_json_value(content: str) -> Any:
    """Devuelve el primer valor JSON del texto y descarta lo que venga detrás."""
    value, _ = json.JSONDecoder().raw_decode(strip_code_fence(content))
    return value


def error_message(exc: Exception) -> str:
    """Mensaje del error; si la excepción no trae ninguno, al menos su tipo."""
    return str(exc) or type(exc).__name__
