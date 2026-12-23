# SPDX-License-Identifier: GPL-3.0-or-later
"""Spots de DX (Fase 4).

Revisão: 0004
Anterior: 0003
Criada em: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from hamstation.core.db import DataHoraUTC

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "spots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hora", DataHoraUTC(), nullable=False),
        sa.Column("recebido_em", DataHoraUTC(), nullable=False),
        sa.Column("khz", sa.Float(), nullable=False),
        sa.Column("indicativo", sa.String(length=20), nullable=False),
        sa.Column("spotter", sa.String(length=20), nullable=False),
        sa.Column("comentario", sa.String(length=80), nullable=False),
        sa.Column("faixa", sa.String(length=8), nullable=True),
        sa.Column("modo", sa.String(length=10), nullable=True),
        sa.Column("modo_estimado", sa.Boolean(), nullable=False),
        sa.Column("locator_spotter", sa.String(length=6), nullable=True),
        sa.Column("origem", sa.String(length=40), nullable=False),
        sa.Column("natureza", sa.String(length=10), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "hora", "indicativo", "spotter", name="uq_spots_hora_indicativo_spotter"
        ),
    )
    op.create_index("ix_spots_recebido_em", "spots", ["recebido_em"])


def downgrade() -> None:
    op.drop_index("ix_spots_recebido_em", table_name="spots")
    op.drop_table("spots")
