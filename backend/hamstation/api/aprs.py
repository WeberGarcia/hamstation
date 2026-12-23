# SPDX-License-Identifier: GPL-3.0-or-later
"""Rotas das do APRS: raio em volta da estação e o que mostrar."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from hamstation.api.acesso import ajuste_da_estacao
from hamstation.modules.aprs.preferencias import PreferenciasAprs, carregar, salvar

router = APIRouter(prefix="/api/v1/aprs", tags=["aprs"])


@router.get("/preferencias", response_model=PreferenciasAprs, summary="Preferências do APRS")
def obter_preferencias(request: Request) -> PreferenciasAprs:
    return carregar(request.app.state.settings.data_dir)


@router.put(
    "/preferencias",
    response_model=PreferenciasAprs,
    summary="Salvar as preferências do APRS",
    dependencies=[Depends(ajuste_da_estacao)],
)
def gravar_preferencias(request: Request, preferencias: PreferenciasAprs) -> PreferenciasAprs:
    salvar(request.app.state.settings.data_dir, preferencias)
    return preferencias
