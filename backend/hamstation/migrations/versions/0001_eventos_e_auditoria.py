# SPDX-License-Identifier: GPL-3.0-or-later
"""Tabelas de eventos e de auditoria (append-only).

Revisão: 0001
Anterior: nenhuma
Criada em: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from hamstation.core.db import DataHoraUTC

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "eventos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("criado_em", DataHoraUTC(), nullable=False),
        sa.Column("modulo", sa.String(length=40), nullable=False),
        sa.Column("tipo", sa.String(length=80), nullable=False),
        sa.Column("nivel", sa.String(length=10), nullable=False),
        sa.Column("mensagem", sa.Text(), nullable=False),
        sa.Column("dados", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_eventos_modulo_criado_em", "eventos", ["modulo", "criado_em"])

    op.create_table(
        "auditoria",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("criado_em", DataHoraUTC(), nullable=False),
        sa.Column("usuario", sa.String(length=80), nullable=True),
        sa.Column("origem", sa.String(length=64), nullable=True),
        sa.Column("acao", sa.String(length=80), nullable=False),
        sa.Column("resultado", sa.String(length=20), nullable=False),
        sa.Column("motivo", sa.Text(), nullable=True),
        sa.Column("detalhes", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_auditoria_criado_em", "auditoria", ["criado_em"])

    # Auditoria append-only (seção 16.5): o próprio banco recusa alterar ou apagar.
    op.execute(
        "CREATE TRIGGER auditoria_sem_update BEFORE UPDATE ON auditoria "
        "BEGIN SELECT RAISE(ABORT, 'auditoria e somente de insercao'); END"
    )
    op.execute(
        "CREATE TRIGGER auditoria_sem_delete BEFORE DELETE ON auditoria "
        "BEGIN SELECT RAISE(ABORT, 'auditoria e somente de insercao'); END"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS auditoria_sem_delete")
    op.execute("DROP TRIGGER IF EXISTS auditoria_sem_update")
    op.drop_index("ix_auditoria_criado_em", table_name="auditoria")
    op.drop_table("auditoria")
    op.drop_index("ix_eventos_modulo_criado_em", table_name="eventos")
    op.drop_table("eventos")
