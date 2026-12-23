# SPDX-License-Identifier: GPL-3.0-or-later
"""País, continente e zonas de cada spot de DX (cty.dat).

Revisão: 0005
Anterior: 0004
Criada em: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("spots") as tabela:
        tabela.add_column(sa.Column("pais", sa.String(length=40), nullable=True))
        tabela.add_column(sa.Column("continente", sa.String(length=2), nullable=True))
        tabela.add_column(sa.Column("zona_cq", sa.Integer(), nullable=True))
        tabela.add_column(sa.Column("zona_itu", sa.Integer(), nullable=True))
        tabela.add_column(sa.Column("continente_spotter", sa.String(length=2), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("spots") as tabela:
        for coluna in ("continente_spotter", "zona_itu", "zona_cq", "continente", "pais"):
            tabela.drop_column(coluna)
