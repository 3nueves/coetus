"""Modelos SQLAlchemy del módulo teams."""
from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, String
from sqlalchemy.orm import Mapped, mapped_column

from coetus.shared.infrastructure.database import Base


class TeamModel(Base):
    """Tabla de equipos compuestos, asociados a su tarea."""

    __tablename__ = "teams"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    member_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    coverage_hard: Mapped[float] = mapped_column(Float, nullable=False)
    coverage_medium: Mapped[float] = mapped_column(Float, nullable=False)
    coverage_soft: Mapped[float] = mapped_column(Float, nullable=False)
    coverage: Mapped[float] = mapped_column(Float, nullable=False)
    conviviality: Mapped[float] = mapped_column(Float, nullable=False)
    total: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
