# SPDX-License-Identifier: GPL-3.0-or-later
"""Rotas da central de alertas."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from hamstation.api.acesso import ajuste_da_estacao
from hamstation.core.alertas import CATEGORIAS, Alerta, MotorAlertas, Nivel, PreferenciasAlertas

router = APIRouter(prefix="/api/v1/alertas", tags=["alertas"])


class CategoriaSaida(BaseModel):
    id: str
    nome: str
    descricao: str
    seguranca: bool


class Resumo(BaseModel):
    nao_lidos: int
    em_silencio: bool


class Marcacao(BaseModel):
    ids: list[int] | None = None


class Marcados(BaseModel):
    marcados: int


def _motor(request: Request) -> MotorAlertas:
    return request.app.state.alertas


@router.get("", response_model=list[Alerta], summary="Histórico de alertas, do mais novo")
def listar(
    request: Request,
    limite: int = Query(100, ge=1, le=500),
    nao_lidos: bool = False,
) -> list[Alerta]:
    return _motor(request).listar(limite, so_nao_lidos=nao_lidos)


@router.get("/resumo", response_model=Resumo, summary="Quantos alertas não foram lidos")
def resumo(request: Request) -> Resumo:
    motor = _motor(request)
    return Resumo(nao_lidos=motor.nao_lidos(), em_silencio=motor.em_silencio())


@router.post(
    "/lidos",
    response_model=Marcados,
    summary="Marcar alertas como lidos",
    dependencies=[Depends(ajuste_da_estacao)],
)
def marcar_lidos(request: Request, marcacao: Marcacao) -> Marcados:
    return Marcados(marcados=_motor(request).marcar_lidos(marcacao.ids))


@router.get("/categorias", response_model=list[CategoriaSaida], summary="Categorias de alerta")
def categorias() -> list[CategoriaSaida]:
    return [CategoriaSaida(**vars(c)) for c in CATEGORIAS.values()]


@router.get("/preferencias", response_model=PreferenciasAlertas)
def obter_preferencias(request: Request) -> PreferenciasAlertas:
    return _motor(request).preferencias


@router.put(
    "/preferencias", response_model=PreferenciasAlertas, dependencies=[Depends(ajuste_da_estacao)]
)
def salvar_preferencias(request: Request, preferencias: PreferenciasAlertas) -> PreferenciasAlertas:
    _motor(request).salvar_preferencias(preferencias)
    return preferencias


@router.post(
    "/teste",
    response_model=Alerta,
    summary="Enviar um alerta de teste",
    dependencies=[Depends(ajuste_da_estacao)],
)
def alerta_de_teste(request: Request) -> Alerta:
    alerta = _motor(request).disparar(
        categoria="sistema",
        nivel=Nivel.INFO,
        titulo="Alerta de teste",
        mensagem="Se você está vendo isto, a central de alertas está funcionando.",
    )
    if alerta is None:
        raise HTTPException(409, "A categoria Sistema está desativada nas preferências.")
    return alerta
