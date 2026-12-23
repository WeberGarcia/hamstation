# SPDX-License-Identifier: GPL-3.0-or-later
"""Banco de dados SQLite com SQLAlchemy 2 e migrações Alembic.

Ajustes para o microSD do Raspberry Pi (seção 4.1 do Prompt Mestre):

* ``journal_mode=WAL``: escritas sequenciais no arquivo de log, menos
  regravações espalhadas e leitores que não bloqueiam o escritor.
* ``synchronous=NORMAL``: com WAL, mantém o banco íntegro após queda de
  energia, com bem menos sincronizações que o modo FULL.
* ``foreign_keys=ON`` e ``busy_timeout`` para integridade e concorrência.
"""

from __future__ import annotations

from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import DateTime, Engine, TypeDecorator, create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

NOME_ARQUIVO_BANCO = "hamstation.db"


class Base(DeclarativeBase):
    """Base de todos os modelos do HamStation Hub."""


class DataHoraUTC(TypeDecorator[datetime]):
    """Data e hora sempre em UTC.

    O SQLite não guarda fuso horário: gravamos em UTC sem fuso e devolvemos
    com ``tzinfo=UTC``. Datas sem fuso são recusadas para evitar ambiguidade.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("data/hora sem fuso horário; use UTC")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        return None if value is None else value.replace(tzinfo=UTC)


def agora_utc() -> datetime:
    return datetime.now(UTC)


def url_do_banco(data_dir: Path) -> str:
    return f"sqlite:///{(Path(data_dir) / NOME_ARQUIVO_BANCO).as_posix()}"


def criar_engine(data_dir: Path) -> Engine:
    """Cria a engine do SQLite na pasta de dados, aplicando os pragmas."""
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    engine = create_engine(url_do_banco(data_dir))

    @event.listens_for(engine, "connect")
    def _pragmas(conexao_dbapi: Any, _registro: Any) -> None:
        cursor = conexao_dbapi.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    return engine


def criar_sessoes(engine: Engine) -> sessionmaker:
    return sessionmaker(bind=engine, expire_on_commit=False)


def config_alembic(engine: Engine) -> Config:
    """Configuração do Alembic sem depender do alembic.ini nem da pasta atual."""
    cfg = Config()
    cfg.set_main_option("script_location", str(files("hamstation") / "migrations"))
    cfg.attributes["engine"] = engine
    return cfg


def migrar(engine: Engine, revisao: str = "head") -> None:
    """Leva o banco até a revisão pedida (por padrão, a mais nova)."""
    command.upgrade(config_alembic(engine), revisao)


def reverter(engine: Engine, revisao: str) -> None:
    command.downgrade(config_alembic(engine), revisao)
