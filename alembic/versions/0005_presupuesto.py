"""Migración del presupuesto: el gasto acumulado de una ejecución.

Revision ID: 0005_presupuesto
Revises: 0004_rectificacion
Create Date: 2026-12-15
"""
import sqlalchemy as sa

from alembic import op

revision = "0005_presupuesto"
down_revision = "0004_rectificacion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Añade el gasto acumulado de la ejecución, con uso nulo por defecto."""
    op.add_column(
        "executions",
        sa.Column(
            "tokens_spent",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{\"input_tokens\": 0, \"output_tokens\": 0}'"),
        ),
    )


def downgrade() -> None:
    """Elimina la columna del gasto acumulado."""
    op.drop_column("executions", "tokens_spent")
