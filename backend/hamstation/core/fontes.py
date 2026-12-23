# SPDX-License-Identifier: GPL-3.0-or-later
"""Registro do estado das fontes de dados (seções 18 e 19 do Prompt Mestre).

Cada módulo registra as fontes que usa (um serviço na internet, um arquivo,
o próprio computador) e informa cada sucesso ou falha. A página "Fontes de
dados" mostra a última atualização, o último erro e o próximo ciclo de cada uma.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from enum import StrEnum

from pydantic import BaseModel

from hamstation.core.eventos import Barramento, Mensagem


class EstadoFonte(StrEnum):
    AGUARDANDO = "aguardando"
    OK = "ok"
    ERRO = "erro"


class Fonte(BaseModel):
    id: str
    nome: str
    modulo: str
    descricao: str = ""
    endereco: str | None = None
    intervalo_s: float | None = None
    estado: EstadoFonte = EstadoFonte.AGUARDANDO
    ultima_atualizacao: datetime | None = None
    ultimo_erro: str | None = None
    ultimo_erro_em: datetime | None = None
    falhas_seguidas: int = 0
    proxima_atualizacao: datetime | None = None


class RegistroFontes:
    def __init__(self, barramento: Barramento | None = None) -> None:
        self._fontes: dict[str, Fonte] = {}
        self._barramento = barramento

    def registrar(self, fonte: Fonte) -> None:
        self._fontes.setdefault(fonte.id, fonte)

    def _publicar(self, fonte: Fonte) -> None:
        if self._barramento is not None:
            self._barramento.publicar(
                Mensagem(
                    topico=f"sistema.fontes.{fonte.id}",
                    fonte="registro de fontes",
                    dados=fonte.model_dump(mode="json"),
                )
            )

    def _proxima(self, fonte: Fonte, agora: datetime) -> datetime | None:
        return None if fonte.intervalo_s is None else agora + timedelta(seconds=fonte.intervalo_s)

    def sucesso(self, id_fonte: str) -> None:
        fonte = self._fontes[id_fonte]
        agora = datetime.now(UTC)
        fonte.estado = EstadoFonte.OK
        fonte.ultima_atualizacao = agora
        fonte.falhas_seguidas = 0
        fonte.proxima_atualizacao = self._proxima(fonte, agora)
        self._publicar(fonte)

    def falha(self, id_fonte: str, erro: str) -> None:
        fonte = self._fontes[id_fonte]
        agora = datetime.now(UTC)
        fonte.estado = EstadoFonte.ERRO
        fonte.ultimo_erro = erro[:300]
        fonte.ultimo_erro_em = agora
        fonte.falhas_seguidas += 1
        fonte.proxima_atualizacao = self._proxima(fonte, agora)
        self._publicar(fonte)

    def listar(self) -> list[Fonte]:
        return sorted(self._fontes.values(), key=lambda f: (f.modulo, f.nome))
