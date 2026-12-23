# SPDX-License-Identifier: GPL-3.0-or-later
"""Banco de dados: pragmas, migrações e auditoria append-only."""

from datetime import UTC, datetime

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import exc, inspect, select, text

from hamstation.core.db import Base, criar_engine, criar_sessoes, migrar, reverter
from hamstation.core.modelos import Auditoria, Evento
from hamstation.main import create_app

TABELAS = {"eventos", "auditoria", "alertas", "medicoes", "spots", "usuarios", "sessoes_login"}


@pytest.fixture
def engine(tmp_path):
    engine = criar_engine(tmp_path)
    migrar(engine)
    yield engine
    engine.dispose()


def _tabelas(engine):
    return set(inspect(engine).get_table_names()) - {"alembic_version"}


def test_pragmas_para_o_microsd(engine):
    with engine.connect() as con:
        assert con.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert con.execute(text("PRAGMA synchronous")).scalar() == 1  # NORMAL
        assert con.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_upgrade_cria_e_downgrade_remove_as_tabelas(engine):
    assert _tabelas(engine) == TABELAS
    reverter(engine, "base")
    assert _tabelas(engine) == set()
    migrar(engine)
    assert _tabelas(engine) == TABELAS


def test_modelos_e_migracoes_estao_sincronizados(engine):
    with engine.connect() as con:
        diferencas = compare_metadata(MigrationContext.configure(con), Base.metadata)
    assert diferencas == []


def test_datas_gravadas_e_lidas_em_utc(engine):
    sessoes = criar_sessoes(engine)
    with sessoes.begin() as s:
        s.add(Evento(modulo="system", tipo="teste", mensagem="olá"))
    with sessoes() as s:
        evento = s.scalars(select(Evento)).one()
    assert evento.criado_em.tzinfo is UTC
    assert abs((datetime.now(UTC) - evento.criado_em).total_seconds()) < 5


def test_data_sem_fuso_e_recusada(engine):
    sessoes = criar_sessoes(engine)
    with pytest.raises(exc.StatementError), sessoes.begin() as s:
        s.add(Evento(modulo="x", tipo="y", mensagem="z", criado_em=datetime(2026, 1, 1)))
        s.flush()


def test_auditoria_nao_pode_ser_alterada_nem_apagada(engine):
    sessoes = criar_sessoes(engine)
    with sessoes.begin() as s:
        s.add(Auditoria(acao="cat.nivel", resultado="recusado", motivo="teste"))

    with pytest.raises(exc.IntegrityError, match="somente de insercao"), engine.begin() as con:
        con.execute(text("UPDATE auditoria SET resultado = 'ok'"))
    with pytest.raises(exc.IntegrityError, match="somente de insercao"), engine.begin() as con:
        con.execute(text("DELETE FROM auditoria"))

    with sessoes() as s:
        assert s.scalars(select(Auditoria.resultado)).all() == ["recusado"]


def test_app_cria_o_banco_ao_iniciar(settings):
    app = create_app(settings)
    with TestClient(app):
        assert (settings.data_dir / "hamstation.db").exists()
        assert _tabelas(app.state.engine) == TABELAS
    app.state.engine.dispose()
