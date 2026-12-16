"""Modelos SQLAlchemy del módulo execution (el contrato)."""
from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from coetus.shared.infrastructure.database import Base


class ContractModel(Base):
    """Tabla de contratos: lo declarativo y el registro de handoff."""

    __tablename__ = "contracts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    team_id: Mapped[str] = mapped_column(String(36), nullable=False)
    member_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    interfaces: Mapped[list[dict]] = mapped_column(JSON, nullable=False)
    handoff_log: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ContractUnitModel(Base):
    """Tabla de unidades del contrato, con su estado mutable y su orden."""

    __tablename__ = "contract_units"
    __table_args__ = (
        UniqueConstraint("contract_id", "unit_id", name="uq_contract_units_unit"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    contract_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    unit_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    agent_id: Mapped[str] = mapped_column(String(36), nullable=False)
    depends_on: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    criterion: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)


class ContractArtifactModel(Base):
    """Tabla de artefactos: el artefacto es la unidad de propiedad."""

    __tablename__ = "contract_artifacts"
    __table_args__ = (
        UniqueConstraint("contract_id", "path", name="uq_contract_artifacts_path"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    contract_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    unit_id: Mapped[str] = mapped_column(String(64), nullable=False)
    path: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)


class ExecutionModel(Base):
    """Tabla de ejecuciones: su estado, su plan y su workspace."""

    __tablename__ = "executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    contract_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    workspace: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    unit_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    tokens_spent: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class ExecutionOutcomeModel(Base):
    """Tabla de resultados por unidad, uno por unidad y ejecución."""

    __tablename__ = "execution_outcomes"
    __table_args__ = (
        UniqueConstraint("execution_id", "unit_id", name="uq_execution_outcomes_unit"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    execution_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    unit_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    criterion_log: Mapped[str] = mapped_column(Text, nullable=False)
    attempts: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
