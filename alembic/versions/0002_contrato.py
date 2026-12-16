"""Migración del contrato: unidades, artefactos e interfaces.

Revision ID: 0002_contrato
Revises: 0001_arranque
Create Date: 2026-12-15
"""
import sqlalchemy as sa

from alembic import op

revision = "0002_contrato"
down_revision = "0001_arranque"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Crea las tablas del contrato, sus unidades y sus artefactos."""
    op.create_table(
        "contracts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("task_id", sa.String(length=36), nullable=False),
        sa.Column("team_id", sa.String(length=36), nullable=False),
        sa.Column("member_ids", sa.JSON(), nullable=False),
        sa.Column("interfaces", sa.JSON(), nullable=False),
        sa.Column("handoff_log", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_contracts_task_id", "contracts", ["task_id"])
    op.create_table(
        "contract_units",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("contract_id", sa.String(length=36), nullable=False),
        sa.Column("unit_id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=False),
        sa.Column("depends_on", sa.JSON(), nullable=False),
        sa.Column("criterion", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.UniqueConstraint("contract_id", "unit_id", name="uq_contract_units_unit"),
    )
    op.create_index("ix_contract_units_contract_id", "contract_units", ["contract_id"])
    op.create_table(
        "contract_artifacts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("contract_id", sa.String(length=36), nullable=False),
        sa.Column("unit_id", sa.String(length=64), nullable=False),
        sa.Column("path", sa.String(length=512), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.UniqueConstraint("contract_id", "path", name="uq_contract_artifacts_path"),
    )
    op.create_index(
        "ix_contract_artifacts_contract_id",
        "contract_artifacts",
        ["contract_id"],
    )


def downgrade() -> None:
    """Elimina las tablas del contrato en orden inverso."""
    op.drop_index("ix_contract_artifacts_contract_id", table_name="contract_artifacts")
    op.drop_table("contract_artifacts")
    op.drop_index("ix_contract_units_contract_id", table_name="contract_units")
    op.drop_table("contract_units")
    op.drop_index("ix_contracts_task_id", table_name="contracts")
    op.drop_table("contracts")
