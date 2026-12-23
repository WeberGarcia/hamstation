# SPDX-License-Identifier: GPL-3.0-or-later
"""Usuários e sessões de login (seção 16.2).

Revisão: 0008
Anterior: 0007
Criada em: 2026-12-21
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "usuarios",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nome", sa.String(40), nullable=False, unique=True),
        sa.Column("perfil", sa.String(20), nullable=False),
        sa.Column("senha_hash", sa.String(200), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "sessoes_login",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column(
            "usuario_id",
            sa.Integer(),
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("csrf", sa.String(64), nullable=False),
        sa.Column("origem", sa.String(64), nullable=True),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("ultimo_uso", sa.DateTime(), nullable=False),
        sa.Column("expira_em", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("sessoes_login")
    op.drop_table("usuarios")
