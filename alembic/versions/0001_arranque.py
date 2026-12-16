"""Migración inicial: tablas de agentes, tareas y equipos.

Revision ID: 0001_arranque
Revises:
Create Date: 2026-12-15
"""
import sqlalchemy as sa

from alembic import op

revision = "0001_arranque"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Crea las tablas del arranque."""
    op.create_table(
        "agents",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("hard", sa.String(length=32), nullable=False),
        sa.Column("medium", sa.String(length=32), nullable=False),
        sa.Column("soft", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "tasks",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("hard", sa.String(length=32), nullable=False),
        sa.Column("medium", sa.String(length=32), nullable=False),
        sa.Column("soft", sa.String(length=32), nullable=False),
        sa.Column("criticity", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("needs_review", sa.Boolean(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "teams",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("task_id", sa.String(length=36), nullable=False),
        sa.Column("member_ids", sa.JSON(), nullable=False),
        sa.Column("coverage_hard", sa.Float(), nullable=False),
        sa.Column("coverage_medium", sa.Float(), nullable=False),
        sa.Column("coverage_soft", sa.Float(), nullable=False),
        sa.Column("coverage", sa.Float(), nullable=False),
        sa.Column("conviviality", sa.Float(), nullable=False),
        sa.Column("total", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_teams_task_id", "teams", ["task_id"])


def downgrade() -> None:
    """Elimina las tablas del arranque."""
    op.drop_index("ix_teams_task_id", table_name="teams")
    op.drop_table("teams")
    op.drop_table("tasks")
    op.drop_table("agents")
