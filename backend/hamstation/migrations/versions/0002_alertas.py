# SPDX-License-Identifier: GPL-3.0-or-later
"""Histórico de alertas.

Revisão: 0002
Anterior: 0001
Criada em: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from hamstation.core.db import DataHoraUTC

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "alertas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("criado_em", DataHoraUTC(), nullable=False),
        sa.Column("categoria", sa.String(length=40), nullable=False),
        sa.Column("nivel", sa.String(length=10), nullable=False),
        sa.Column("titulo", sa.String(length=120), nullable=False),
        sa.Column("mensagem", sa.Text(), nullable=False),
        sa.Column("chave", sa.String(length=120), nullable=True),
        sa.Column("silencioso", sa.Boolean(), nullable=False),
        sa.Column("natureza", sa.String(length=10), nullable=False),
        sa.Column("lido_em", DataHoraUTC(), nullable=True),
        sa.Column("dados", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_alertas_criado_em", "alertas", ["criado_em"])


def downgrade() -> None:
    op.drop_index("ix_alertas_criado_em", table_name="alertas")
    op.drop_table("alertas")
