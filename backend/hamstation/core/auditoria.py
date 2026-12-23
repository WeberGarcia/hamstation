# SPDX-License-Identifier: GPL-3.0-or-later
"""Registro de auditoria (seção 16.3).

Toda alteração que afete a transmissão do hotspot, e toda recusa, vira uma
linha na tabela ``auditoria``: data e hora em UTC, usuário, endereço de
origem, ação, resultado, motivo e detalhes (frequências, modo). A tabela é
append-only no próprio banco (gatilhos da migração 0001) e não há rota nem
opção na interface para desligar o registro.

Retenção (LGPD, S5; ADR 0009): as linhas guardam usuário e IP, então não ficam
para sempre. ``limpar`` apaga só as mais antigas que o prazo configurado
(``HAMSTATION_AUDITORIA_DIAS``). O gatilho que impede apagar é retirado e recriado
dentro da mesma transação: se algo falhar no meio, tudo volta, gatilho
incluído. Fora da limpeza, a tabela continua só de inserção.

Os detalhes nunca levam senhas: quem chama passa só o que pode aparecer.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import delete, select
from sqlalchemy.orm import sessionmaker

from hamstation.core.db import agora_utc
from hamstation.core.modelos import Auditoria, SessaoLogin

log = structlog.get_logger("hamstation.auditoria")

#: Chaves que nunca podem ir para a auditoria, mesmo por engano de quem chama.
PROIBIDAS = ("senha", "password", "token", "csrf", "segredo")

#: Mesmo gatilho da migração 0001 (o teste confere que é igual ao do banco novo).
GATILHO_SEM_DELETE = (
    "CREATE TRIGGER auditoria_sem_delete BEFORE DELETE ON auditoria "
    "BEGIN SELECT RAISE(ABORT, 'auditoria e somente de insercao'); END"
)


def _limpar(detalhes: dict[str, Any] | None) -> dict[str, Any] | None:
    if not detalhes:
        return None
    return {k: v for k, v in detalhes.items() if not any(p in k.lower() for p in PROIBIDAS)}


class RegistroAuditoria:
    def __init__(self, sessoes: sessionmaker) -> None:
        self.sessoes = sessoes

    def registrar(
        self,
        acao: str,
        resultado: str,
        *,
        usuario: str | None,
        origem: str | None,
        motivo: str | None = None,
        detalhes: dict[str, Any] | None = None,
    ) -> int:
        """Grava uma linha e devolve o número dela. ``resultado``: ok, recusado ou erro."""
        linha = Auditoria(
            usuario=usuario,
            origem=origem,
            acao=acao,
            resultado=resultado,
            motivo=motivo,
            detalhes=_limpar(detalhes),
        )
        with self.sessoes.begin() as s:
            s.add(linha)
            s.flush()
            numero = linha.id
        log.info("auditoria", acao=acao, resultado=resultado, usuario=usuario, origem=origem)
        return numero

    def limpar(self, dias: int, agora: datetime | None = None) -> int:
        """Apaga as linhas com mais de ``dias`` dias e as sessões vencidas. ``dias=0``: guarda tudo.

        Devolve quantas linhas da auditoria saíram. A limpeza, quando apaga algo,
        vira ela mesma uma linha da auditoria (sem usuário nem IP).
        """
        agora = agora or agora_utc()
        with self.sessoes.begin() as s:
            # Sessões de login vencidas também guardam o IP: saem sempre.
            s.execute(delete(SessaoLogin).where(SessaoLogin.expira_em <= agora))
        if dias <= 0:
            return 0
        limite = agora - timedelta(days=dias)
        # Mesmo formato em que o SQLAlchemy grava DateTime no SQLite (UTC, sem fuso).
        limite_txt = limite.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
        # Transação explícita na conexão do SQLite: o driver do Python roda DDL
        # fora de transação se nenhuma estiver aberta, e o DROP TRIGGER não
        # voltaria num erro. Com BEGIN IMMEDIATE, gatilho e linhas voltam juntos.
        conexao = self.sessoes.kw["bind"].raw_connection()
        try:
            cursor = conexao.cursor()
            cursor.execute("BEGIN IMMEDIATE")
            try:
                total = cursor.execute(
                    "SELECT COUNT(*) FROM auditoria WHERE criado_em < ?", (limite_txt,)
                ).fetchone()[0]
                if total:
                    cursor.execute("DROP TRIGGER auditoria_sem_delete")
                    cursor.execute("DELETE FROM auditoria WHERE criado_em < ?", (limite_txt,))
                    cursor.execute(GATILHO_SEM_DELETE)
                cursor.execute("COMMIT")
            except BaseException:
                cursor.execute("ROLLBACK")
                raise
        finally:
            conexao.close()
        if not total:
            return 0
        self.registrar(
            "limpeza_auditoria",
            "ok",
            usuario=None,
            origem=None,
            detalhes={"apagadas": total, "dias": dias},
        )
        log.info("auditoria_limpa", apagadas=total, dias=dias)
        return int(total)

    def listar(self, limite: int = 200) -> list[dict[str, Any]]:
        with self.sessoes() as s:
            linhas = s.scalars(select(Auditoria).order_by(Auditoria.id.desc()).limit(limite))
            return [
                {
                    "id": a.id,
                    "criado_em": a.criado_em.isoformat(),
                    "usuario": a.usuario,
                    "origem": a.origem,
                    "acao": a.acao,
                    "resultado": a.resultado,
                    "motivo": a.motivo,
                    "detalhes": a.detalhes,
                }
                for a in linhas
            ]
