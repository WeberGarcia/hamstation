# SPDX-License-Identifier: GPL-3.0-or-later
"""Retenção da auditoria (LGPD, S5; ADR 0009)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from hamstation.core import auditoria as modulo_auditoria
from hamstation.core.auditoria import RegistroAuditoria
from hamstation.core.config import Settings
from hamstation.core.db import criar_engine, criar_sessoes, migrar
from hamstation.core.modelos import Auditoria, SessaoLogin, Usuario

AGORA = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)


@pytest.fixture
def banco(tmp_path):
    engine = criar_engine(tmp_path)
    migrar(engine)
    return engine, criar_sessoes(engine)


def _linha(sessoes, dias_atras: int, acao: str = "login") -> None:
    with sessoes.begin() as s:
        s.add(
            Auditoria(
                criado_em=AGORA - timedelta(days=dias_atras),
                usuario="maria",
                origem="192.168.0.20",
                acao=acao,
                resultado="ok",
            )
        )


def _gatilho(engine) -> str | None:
    with engine.connect() as c:
        return c.scalar(
            text(
                "SELECT sql FROM sqlite_master WHERE type='trigger' AND name='auditoria_sem_delete'"
            )
        )


def test_apaga_so_as_linhas_mais_antigas_que_o_prazo(banco):
    _engine, sessoes = banco
    for dias in (400, 366, 364, 10):
        _linha(sessoes, dias)
    registro = RegistroAuditoria(sessoes)
    assert registro.limpar(365, agora=AGORA) == 2
    linhas = registro.listar()
    # Ficam as duas recentes e a própria limpeza, sem usuário nem IP.
    assert len(linhas) == 3
    limpeza = linhas[0]
    assert limpeza["acao"] == "limpeza_auditoria"
    assert limpeza["detalhes"] == {"apagadas": 2, "dias": 365}
    assert limpeza["usuario"] is None and limpeza["origem"] is None


def test_gatilho_volta_igual_ao_da_migracao(banco, tmp_path_factory):
    engine, sessoes = banco
    original = _gatilho(engine)
    assert original == modulo_auditoria.GATILHO_SEM_DELETE
    _linha(sessoes, 500)
    RegistroAuditoria(sessoes).limpar(365, agora=AGORA)
    assert _gatilho(engine) == original


def test_fora_da_limpeza_continua_sem_apagar_nem_alterar(banco):
    engine, sessoes = banco
    _linha(sessoes, 500)
    RegistroAuditoria(sessoes).limpar(365, agora=AGORA)
    _linha(sessoes, 1)
    with pytest.raises(DatabaseError, match="somente de insercao"), engine.begin() as c:
        c.execute(text("DELETE FROM auditoria"))
    with pytest.raises(DatabaseError, match="somente de insercao"), engine.begin() as c:
        c.execute(text("UPDATE auditoria SET usuario = 'outro'"))


def test_falha_no_meio_desfaz_tudo_e_mantem_o_gatilho(banco, monkeypatch):
    engine, sessoes = banco
    _linha(sessoes, 500)
    monkeypatch.setattr(modulo_auditoria, "GATILHO_SEM_DELETE", "CREATE TRIGGER quebrado")
    with pytest.raises(sqlite3.Error):
        RegistroAuditoria(sessoes).limpar(365, agora=AGORA)
    assert _gatilho(engine) is not None
    assert len(RegistroAuditoria(sessoes).listar()) == 1


def test_zero_guarda_tudo(banco):
    _engine, sessoes = banco
    _linha(sessoes, 5000)
    assert RegistroAuditoria(sessoes).limpar(0, agora=AGORA) == 0
    assert len(RegistroAuditoria(sessoes).listar()) == 1


def test_nada_para_apagar_nao_registra_limpeza(banco):
    _engine, sessoes = banco
    _linha(sessoes, 1)
    assert RegistroAuditoria(sessoes).limpar(365, agora=AGORA) == 0
    assert [a["acao"] for a in RegistroAuditoria(sessoes).listar()] == ["login"]


def test_sessoes_vencidas_saem_com_o_ip(banco):
    _engine, sessoes = banco
    with sessoes.begin() as s:
        usuario = Usuario(nome="maria", perfil="administrador", senha_hash="x", criado_em=AGORA)
        s.add(usuario)
        s.flush()
        for nome, expira in (
            ("vencida", AGORA - timedelta(hours=1)),
            ("valida", AGORA + timedelta(hours=1)),
        ):
            s.add(
                SessaoLogin(
                    token_hash=nome,
                    usuario_id=usuario.id,
                    csrf="c",
                    origem="192.168.0.20",
                    criado_em=AGORA - timedelta(days=1),
                    ultimo_uso=AGORA - timedelta(hours=2),
                    expira_em=expira,
                )
            )
    RegistroAuditoria(sessoes).limpar(0, agora=AGORA)
    with sessoes() as s:
        assert [x.token_hash for x in s.query(SessaoLogin).all()] == ["valida"]


@pytest.mark.parametrize(
    ("dias", "aceito"), [(0, True), (30, True), (365, True), (10, False), (-1, False)]
)
def test_prazo_minimo_de_30_dias(dias, aceito):
    if aceito:
        assert Settings(_env_file=None, auditoria_dias=dias).auditoria_dias == dias
    else:
        with pytest.raises(ValidationError):
            Settings(_env_file=None, auditoria_dias=dias)


def test_padrao_e_um_ano():
    assert Settings(_env_file=None).auditoria_dias == 365
