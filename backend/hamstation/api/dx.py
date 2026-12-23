# SPDX-License-Identifier: GPL-3.0-or-later
"""Spots de DX guardados pela estação (Fase 4)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict

from hamstation.api.acesso import ajuste_da_estacao
from hamstation.modules.dx.arquivo import LIMITE_CONSULTA, ArquivoSpots
from hamstation.modules.dx.modulo import DxModule
from hamstation.modules.dx.procurados import Procurados, carregar_procurados, salvar_procurados

router = APIRouter(prefix="/api/v1/dx", tags=["dx"])


class SpotSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    hora: datetime
    recebido_em: datetime
    khz: float
    indicativo: str
    spotter: str
    comentario: str
    faixa: str | None
    modo: str | None
    modo_estimado: bool
    locator_spotter: str | None
    pais: str | None
    continente: str | None
    zona_cq: int | None
    zona_itu: int | None
    continente_spotter: str | None
    skimmer: bool
    snr_db: int | None
    wpm: int | None
    lat: float | None
    lon: float | None
    origem: str
    natureza: str


@router.get("/spots", response_model=list[SpotSaida])
def listar_spots(
    request: Request,
    limite: int = Query(100, ge=1, le=LIMITE_CONSULTA),
    horas: float = Query(24, gt=0, le=24 * 30),
    faixa: str | None = Query(None, max_length=8),
) -> list[SpotSaida]:
    arquivo: ArquivoSpots = request.app.state.spots
    return [SpotSaida.model_validate(s) for s in arquivo.recentes(limite, horas, faixa)]


@router.get("/ouvido", response_model=list[SpotSaida])
def quem_me_ouviu(
    request: Request,
    horas: float = Query(24, gt=0, le=24 * 30),
    limite: int = Query(200, ge=1, le=LIMITE_CONSULTA),
) -> list[SpotSaida]:
    """Spots do indicativo da estação: quem ouviu você (skimmers e operadores)."""
    arquivo: ArquivoSpots = request.app.state.spots
    indicativo = request.app.state.estacao.indicativo
    if not indicativo:
        return []
    return [SpotSaida.model_validate(s) for s in arquivo.do_indicativo(indicativo, horas, limite)]


class Atividade(BaseModel):
    inicio: datetime
    passo_min: int
    #: Spots por banda em cada fatia de tempo, da mais antiga à mais nova.
    faixas: dict[str, list[int]]


@router.get("/atividade", response_model=Atividade)
def atividade_por_banda(
    request: Request,
    horas: float = Query(6, gt=0, le=48),
    passo_min: int = Query(15, ge=5, le=120),
) -> Atividade:
    arquivo: ArquivoSpots = request.app.state.spots
    inicio, faixas = arquivo.atividade(horas, passo_min)
    return Atividade(inicio=inicio, passo_min=passo_min, faixas=faixas)


@router.get("/procurados", response_model=Procurados, summary="Indicativos e países procurados")
def obter_procurados(request: Request) -> Procurados:
    return carregar_procurados(request.app.state.settings.data_dir)


@router.put(
    "/procurados",
    response_model=Procurados,
    summary="Salvar os procurados",
    dependencies=[Depends(ajuste_da_estacao)],
)
def gravar_procurados(request: Request, procurados: Procurados) -> Procurados:
    salvar_procurados(request.app.state.settings.data_dir, procurados)
    return procurados


@router.get("/paises", response_model=list[str], summary="Entidades DXCC do cty.dat carregado")
def listar_paises(request: Request) -> list[str]:
    """Vazio enquanto o módulo DX não tiver carregado o cty.dat."""
    for modulo in request.app.state.supervisor.modulos:
        if isinstance(modulo, DxModule) and modulo.paises is not None:
            return modulo.paises.nomes()
    return []
