# SPDX-License-Identifier: GPL-3.0-or-later
"""Rotas das redes digitais: o que a estação acompanha nos últimos ouvidos."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from hamstation.api.acesso import ajuste_da_estacao
from hamstation.modules.redes.preferencias import PreferenciasRedes, carregar, salvar

router = APIRouter(prefix="/api/v1/redes", tags=["redes"])


@router.get("/preferencias", response_model=PreferenciasRedes, summary="Filtro dos últimos ouvidos")
def obter_preferencias(request: Request) -> PreferenciasRedes:
    return carregar(request.app.state.settings.data_dir)


@router.put(
    "/preferencias",
    response_model=PreferenciasRedes,
    summary="Salvar o filtro dos últimos ouvidos",
    dependencies=[Depends(ajuste_da_estacao)],
)
def gravar_preferencias(request: Request, preferencias: PreferenciasRedes) -> PreferenciasRedes:
    salvar(request.app.state.settings.data_dir, preferencias)
    return preferencias
