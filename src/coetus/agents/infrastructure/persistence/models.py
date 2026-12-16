"""Modelos SQLAlchemy del módulo agents."""
from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from coetus.shared.infrastructure.database import Base


class AgentModel(Base):
    """Tabla del catálogo de agentes."""

    __tablename__ = "agents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    hard: Mapped[str] = mapped_column(String(32), nullable=False)
    medium: Mapped[str] = mapped_column(String(32), nullable=False)
    soft: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
