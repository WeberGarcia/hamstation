# SPDX-License-Identifier: GPL-3.0-or-later
"""Histórico de medições (séries temporais).

Revisão: 0003
Anterior: 0002
Criada em: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from hamstation.core.db import DataHoraUTC

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "medicoes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("serie", sa.String(length=40), nullable=False),
        sa.Column("medido_em", DataHoraUTC(), nullable=False),
        sa.Column("valor", sa.Float(), nullable=False),
        sa.Column("natureza", sa.String(length=10), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        # O índice da restrição também serve às consultas por série e período.
        sa.UniqueConstraint("serie", "medido_em", name="uq_medicoes_serie_medido_em"),
    )


def downgrade() -> None:
    op.drop_table("medicoes")
