"""Migración de la rectificación: los intentos de cada unidad en su resultado.

Revision ID: 0004_rectificacion
Revises: 0003_ejecucion
Create Date: 2026-12-15
"""
import sqlalchemy as sa

from alembic import op

revision = "0004_rectificacion"
down_revision = "0003_ejecucion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Añade los intentos de la unidad a su resultado, con lista vacía por defecto."""
    op.add_column(
        "execution_outcomes",
        sa.Column("attempts", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
    )


def downgrade() -> None:
    """Elimina la columna de los intentos."""
    op.drop_column("execution_outcomes", "attempts")
