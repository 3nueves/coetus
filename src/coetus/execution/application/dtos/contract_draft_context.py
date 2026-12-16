"""Contexto cerrado que recibe el redactor del borrador: la tarea, el equipo y nada más."""
from dataclasses import dataclass


@dataclass(frozen=True)
class DraftProfile:
    """Perfil de tres arquetipos: el de la tarea o el de un miembro del equipo."""

    hard: str
    medium: str
    soft: str


@dataclass(frozen=True)
class DraftMember:
    """Miembro del equipo, con su nombre y su perfil, para repartir las unidades."""

    agent_id: str
    name: str
    profile: DraftProfile


@dataclass(frozen=True)
class ContractDraftContext:
    """Contexto cerrado que recibe el redactor: la tarea, el equipo y nada más."""

    task_id: str
    text: str
    title: str
    required_profile: DraftProfile
    criticity: str
    members: list[DraftMember]
    hints: str = ""
