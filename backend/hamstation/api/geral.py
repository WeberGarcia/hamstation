# SPDX-License-Identifier: GPL-3.0-or-later
"""Rotas gerais: saúde do sistema e cadastro da estação (leitura)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Request
from pydantic import BaseModel

from hamstation import __version__
from hamstation.core.config import StationConfig, estacao_configurada
from hamstation.core.fontes import Fonte

router = APIRouter(prefix="/api/v1", tags=["geral"])


class Saude(BaseModel):
    status: str
    versao: str
    demo: bool
    horario_utc: datetime
    modulos: dict[str, str]


@router.get("/health", response_model=Saude, summary="Estado do servidor")
def saude(request: Request) -> Saude:
    return Saude(
        status="ok",
        versao=__version__,
        demo=request.app.state.settings.demo,
        horario_utc=datetime.now(UTC),
        modulos=dict(request.app.state.supervisor.estados),
    )


class CadastroEstacao(StationConfig):
    #: False até a primeira configuração (assistente na tela da estação, R13).
    configurada: bool


@router.get("/config", response_model=CadastroEstacao, summary="Cadastro da estação")
def config_estacao(request: Request) -> CadastroEstacao:
    # Só o cadastro da estação: parâmetros do servidor e segredos nunca saem daqui.
    estacao: StationConfig = request.app.state.estacao
    return CadastroEstacao(
        **estacao.model_dump(),
        configurada=estacao_configurada(request.app.state.settings.data_dir),
    )


@router.get("/fontes", response_model=list[Fonte], summary="Estado das fontes de dados")
def fontes(request: Request) -> list[Fonte]:
    return request.app.state.fontes.listar()
