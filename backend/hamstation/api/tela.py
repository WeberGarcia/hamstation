# SPDX-License-Identifier: GPL-3.0-or-later
"""Rotas da tela da estação (brilho)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from hamstation.api.acesso import ajuste_da_estacao
from hamstation.core.tela import BRILHO_MINIMO, EstadoTela, SemPermissao, Tela

router = APIRouter(prefix="/api/v1/tela", tags=["tela"])


class PedidoBrilho(BaseModel):
    brilho: int = Field(ge=BRILHO_MINIMO, le=100)


def _tela(request: Request) -> Tela:
    return request.app.state.tela


@router.get("", response_model=EstadoTela, summary="Brilho da tela, quando o sistema permite")
def estado(request: Request) -> EstadoTela:
    return _tela(request).estado()


@router.put(
    "/brilho",
    response_model=EstadoTela,
    summary="Mudar o brilho da tela",
    dependencies=[Depends(ajuste_da_estacao)],
)
def definir_brilho(request: Request, pedido: PedidoBrilho) -> EstadoTela:
    tela = _tela(request)
    if not tela.estado().disponivel:
        raise HTTPException(409, "Esta tela não tem controle de brilho pelo sistema.")
    try:
        return tela.definir_brilho(pedido.brilho)
    except SemPermissao as erro:
        raise HTTPException(503, str(erro)) from erro
