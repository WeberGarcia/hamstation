# SPDX-License-Identifier: GPL-3.0-or-later
"""Posição aproximada do DX (centro da entidade DXCC), para o mapa.

Revisão: 0007
Anterior: 0006
Criada em: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("spots") as tabela:
        tabela.add_column(sa.Column("lat", sa.Float(), nullable=True))
        tabela.add_column(sa.Column("lon", sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("spots") as tabela:
        tabela.drop_column("lon")
        tabela.drop_column("lat")
