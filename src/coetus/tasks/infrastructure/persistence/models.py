"""Modelos SQLAlchemy del módulo tasks."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from coetus.shared.infrastructure.database import Base


class TaskModel(Base):
    """Tabla de tareas clasificadas."""

    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    hard: Mapped[str] = mapped_column(String(32), nullable=False)
    medium: Mapped[str] = mapped_column(String(32), nullable=False)
    soft: Mapped[str] = mapped_column(String(32), nullable=False)
    criticity: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    needs_review: Mapped[bool] = mapped_column(Boolean, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
