# SPDX-License-Identifier: GPL-3.0-or-later
"""Tabelas do banco.

* ``eventos``: histórico de eventos e alertas de todos os módulos.
* ``alertas``: histórico de alertas, com a confirmação de leitura.
* ``medicoes``: séries temporais dos módulos (índices solares etc.).
* ``spots``: spots de DX recebidos dos clusters (Fase 4).
* ``usuarios`` e ``sessoes_login``: controle de acesso (seção 16.2). Senhas
  só como hash scrypt; sessões só pelo hash do token.
* ``auditoria``: registro append-only de ações sensíveis (seção 16.5). A
  migração cria gatilhos no SQLite que recusam UPDATE e DELETE nessa tabela.

O cadastro da estação continua em ``estacao.json`` (gravação atômica), que é
fácil de copiar no backup e de editar à mão em caso de emergência.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Float, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from hamstation.core.db import Base, DataHoraUTC, agora_utc


class Evento(Base):
    __tablename__ = "eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)
    modulo: Mapped[str] = mapped_column(String(40))
    tipo: Mapped[str] = mapped_column(String(80))
    nivel: Mapped[str] = mapped_column(String(10), default="info")
    mensagem: Mapped[str] = mapped_column(Text)
    dados: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=None)

    __table_args__ = (Index("ix_eventos_modulo_criado_em", "modulo", "criado_em"),)


class Auditoria(Base):
    __tablename__ = "auditoria"

    id: Mapped[int] = mapped_column(primary_key=True)
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc, index=True)
    usuario: Mapped[str | None] = mapped_column(String(80))
    origem: Mapped[str | None] = mapped_column(String(64))
    acao: Mapped[str] = mapped_column(String(80))
    resultado: Mapped[str] = mapped_column(String(20))
    motivo: Mapped[str | None] = mapped_column(Text)
    detalhes: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=None)


class AlertaRegistro(Base):
    """Histórico de alertas (seção 17). ``lido_em`` marca a confirmação do operador."""

    __tablename__ = "alertas"

    id: Mapped[int] = mapped_column(primary_key=True)
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc, index=True)
    categoria: Mapped[str] = mapped_column(String(40))
    nivel: Mapped[str] = mapped_column(String(10))
    titulo: Mapped[str] = mapped_column(String(120))
    mensagem: Mapped[str] = mapped_column(Text)
    chave: Mapped[str | None] = mapped_column(String(120))
    silencioso: Mapped[bool] = mapped_column(default=False)
    natureza: Mapped[str] = mapped_column(String(10), default="medido")
    lido_em: Mapped[datetime | None] = mapped_column(DataHoraUTC, default=None)
    dados: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=None)


class Medicao(Base):
    """Um ponto de uma série temporal, com o horário da medição na fonte."""

    __tablename__ = "medicoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    serie: Mapped[str] = mapped_column(String(40))
    medido_em: Mapped[datetime] = mapped_column(DataHoraUTC)
    valor: Mapped[float] = mapped_column(Float)
    natureza: Mapped[str] = mapped_column(String(10), default="medido")

    __table_args__ = (UniqueConstraint("serie", "medido_em", name="uq_medicoes_serie_medido_em"),)


class SpotDx(Base):
    """Um spot de DX como chegou do cluster, já classificado por banda e modo."""

    __tablename__ = "spots"

    id: Mapped[int] = mapped_column(primary_key=True)
    hora: Mapped[datetime] = mapped_column(DataHoraUTC)
    recebido_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)
    khz: Mapped[float] = mapped_column(Float)
    indicativo: Mapped[str] = mapped_column(String(20))
    spotter: Mapped[str] = mapped_column(String(20))
    comentario: Mapped[str] = mapped_column(String(80), default="")
    faixa: Mapped[str | None] = mapped_column(String(8))
    modo: Mapped[str | None] = mapped_column(String(10))
    modo_estimado: Mapped[bool] = mapped_column(default=True)
    locator_spotter: Mapped[str | None] = mapped_column(String(6))
    pais: Mapped[str | None] = mapped_column(String(40))
    continente: Mapped[str | None] = mapped_column(String(2))
    zona_cq: Mapped[int | None] = mapped_column()
    zona_itu: Mapped[int | None] = mapped_column()
    continente_spotter: Mapped[str | None] = mapped_column(String(2))
    skimmer: Mapped[bool] = mapped_column(default=False)
    snr_db: Mapped[int | None] = mapped_column()
    wpm: Mapped[int | None] = mapped_column()
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    origem: Mapped[str] = mapped_column(String(40))
    natureza: Mapped[str] = mapped_column(String(10), default="medido")

    __table_args__ = (
        UniqueConstraint("hora", "indicativo", "spotter", name="uq_spots_hora_indicativo_spotter"),
        Index("ix_spots_recebido_em", "recebido_em"),
        Index("ix_spots_indicativo", "indicativo"),
    )


class Usuario(Base):
    """Quem pode entrar: operador (leitura) ou administrador (hotspot e transmissão)."""

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(40), unique=True)
    perfil: Mapped[str] = mapped_column(String(20))
    senha_hash: Mapped[str] = mapped_column(String(200))
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)
    ativo: Mapped[bool] = mapped_column(default=True)


class SessaoLogin(Base):
    """Uma sessão aberta. O token fica só no cookie do navegador; aqui, o hash."""

    __tablename__ = "sessoes_login"

    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"))
    csrf: Mapped[str] = mapped_column(String(64))
    origem: Mapped[str | None] = mapped_column(String(64))
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)
    ultimo_uso: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)
    expira_em: Mapped[datetime] = mapped_column(DataHoraUTC)
