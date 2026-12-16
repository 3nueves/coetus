"""Migración de la ejecución: su plan, su estado y sus resultados por unidad.

Revision ID: 0003_ejecucion
Revises: 0002_contrato
Create Date: 2026-12-15
"""
import sqlalchemy as sa

from alembic import op

revision = "0003_ejecucion"
down_revision = "0002_contrato"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Crea las tablas de la ejecución y de sus resultados por unidad."""
    op.create_table(
        "executions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("contract_id", sa.String(length=36), nullable=False),
        sa.Column("workspace", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("unit_ids", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_executions_contract_id", "executions", ["contract_id"])
    op.create_table(
        "execution_outcomes",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("execution_id", sa.String(length=36), nullable=False),
        sa.Column("unit_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("criterion_log", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.UniqueConstraint("execution_id", "unit_id", name="uq_execution_outcomes_unit"),
    )
    op.create_index(
        "ix_execution_outcomes_execution_id",
        "execution_outcomes",
        ["execution_id"],
    )


def downgrade() -> None:
    """Elimina las tablas de la ejecución en orden inverso."""
    op.drop_index("ix_execution_outcomes_execution_id", table_name="execution_outcomes")
    op.drop_table("execution_outcomes")
    op.drop_index("ix_executions_contract_id", table_name="executions")
    op.drop_table("executions")
