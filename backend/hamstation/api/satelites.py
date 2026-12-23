# SPDX-License-Identifier: GPL-3.0-or-later
"""Rotas dos satélites: preferências e trajeto de uma passagem (gráfico polar)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from hamstation.api.acesso import ajuste_da_estacao
from hamstation.modules.satelites.modulo import SatelitesModule
from hamstation.modules.satelites.preferencias import PreferenciasSatelites, carregar, salvar

router = APIRouter(prefix="/api/v1/satelites", tags=["satelites"])

#: Nenhuma passagem real passa disto (órbitas altas chegam a algumas horas).
DURACAO_MAXIMA = timedelta(hours=12)


class Transmissor(BaseModel):
    descricao: str
    tipo: str
    subida_min: int | None
    subida_max: int | None
    descida_min: int
    descida_max: int | None
    modo: str | None
    modo_subida: str | None
    invertido: bool
    nao_confirmado: bool
    sem_coordenacao: bool


class PontoRastro(BaseModel):
    hora: datetime
    latitude: float
    longitude: float


class PontoTrajeto(BaseModel):
    hora: datetime
    azimute: float
    elevacao: float


def _modulo(request: Request) -> SatelitesModule | None:
    for modulo in request.app.state.supervisor.modulos:
        if isinstance(modulo, SatelitesModule):
            return modulo
    return None


@router.get("/preferencias", response_model=PreferenciasSatelites, summary="Favoritos e avisos")
def obter_preferencias(request: Request) -> PreferenciasSatelites:
    return carregar(request.app.state.settings.data_dir)


@router.put(
    "/preferencias",
    response_model=PreferenciasSatelites,
    summary="Salvar favoritos e avisos",
    dependencies=[Depends(ajuste_da_estacao)],
)
def gravar_preferencias(
    request: Request, preferencias: PreferenciasSatelites
) -> PreferenciasSatelites:
    salvar(request.app.state.settings.data_dir, preferencias)
    return preferencias


@router.get(
    "/{norad}/trajeto",
    response_model=list[PontoTrajeto],
    summary="Azimute e elevação ao longo de uma passagem",
)
def trajeto(
    request: Request,
    norad: int,
    aos: Annotated[datetime, Query(description="Início da passagem (ISO 8601 com fuso)")],
    los: Annotated[datetime, Query(description="Fim da passagem (ISO 8601 com fuso)")],
) -> list[dict[str, float | str]]:
    if aos.tzinfo is None or los.tzinfo is None:
        raise HTTPException(422, "informe aos e los com fuso horário")
    if not timedelta(0) < los - aos <= DURACAO_MAXIMA:
        raise HTTPException(422, "intervalo de passagem inválido")
    modulo = _modulo(request)
    if modulo is None or norad not in modulo.satelites:
        raise HTTPException(404, "satélite desconhecido ou órbitas ainda não carregadas")
    return modulo.trajeto(norad, aos, los)


@router.get(
    "/{norad}/transmissores",
    response_model=list[Transmissor],
    summary="Frequências ativas do satélite (SatNOGS DB)",
)
def listar_transmissores(request: Request, norad: int) -> list[dict[str, object]]:
    """Vazio quando o SatNOGS ainda não foi consultado ou não conhece o satélite."""
    modulo = _modulo(request)
    return modulo.transmissores.get(norad, []) if modulo else []


@router.get(
    "/{norad}/rastro",
    response_model=list[PontoRastro],
    summary="Ponto sob o satélite a cada 30 s, a partir de agora",
)
def rastro(
    request: Request,
    norad: int,
    minutos: Annotated[int, Query(ge=1, le=240)] = 100,
) -> list[dict[str, float | str]]:
    modulo = _modulo(request)
    if modulo is None or norad not in modulo.satelites:
        raise HTTPException(404, "satélite desconhecido ou órbitas ainda não carregadas")
    return modulo.rastro(norad, modulo.relogio(), minutos)
