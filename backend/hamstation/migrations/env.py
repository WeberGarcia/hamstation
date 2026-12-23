# SPDX-License-Identifier: GPL-3.0-or-later
"""Ambiente do Alembic do HamStation Hub.

A engine vem de ``config.attributes["engine"]`` (quando chamada pelo app ou
pelos testes) ou é criada a partir das configurações do ``.env``.
"""

from alembic import context

from hamstation.core import modelos  # noqa: F401  (registra as tabelas)
from hamstation.core.config import Settings
from hamstation.core.db import Base, criar_engine

config = context.config
engine = config.attributes.get("engine") or criar_engine(Settings().data_dir)

with engine.connect() as conexao:
    context.configure(
        connection=conexao,
        target_metadata=Base.metadata,
        render_as_batch=True,  # o SQLite precisa de "batch" para alterar tabelas
    )
    with context.begin_transaction():
        context.run_migrations()
