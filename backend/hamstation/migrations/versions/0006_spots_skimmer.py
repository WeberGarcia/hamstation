# SPDX-License-Identifier: GPL-3.0-or-later
"""Spots de skimmer (RBN): marca, sinal em dB e velocidade em WPM.

Revisão: 0006
Anterior: 0005
Criada em: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("spots") as tabela:
        tabela.add_column(
            sa.Column("skimmer", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        tabela.add_column(sa.Column("snr_db", sa.Integer(), nullable=True))
        tabela.add_column(sa.Column("wpm", sa.Integer(), nullable=True))
        tabela.create_index("ix_spots_indicativo", ["indicativo"])


def downgrade() -> None:
    with op.batch_alter_table("spots") as tabela:
        tabela.drop_index("ix_spots_indicativo")
        for coluna in ("wpm", "snr_db", "skimmer"):
            tabela.drop_column(coluna)
