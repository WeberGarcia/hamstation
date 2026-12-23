# SPDX-License-Identifier: GPL-3.0-or-later
"""Histórico das séries medidas pelos módulos, para os gráficos."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from hamstation.core.historico import Historico

router = APIRouter(prefix="/api/v1/historico", tags=["histórico"])

#: Período máximo de uma consulta (as séries lentas guardam anos).
HORAS_MAXIMAS = 24 * 3650


class SerieInfo(BaseModel):
    id: str
    nome: str
    unidade: str
    modulo: str
    fonte: str
    agregacao: str
    retencao_dias: int
    logaritmica: bool


class SerieDados(SerieInfo):
    #: Pares [segundos desde 1970 (UTC), valor], em ordem de tempo.
    pontos: list[tuple[int, float]]
    ultimo_em: datetime | None


class Consulta(BaseModel):
    desde: datetime
    ate: datetime
    natureza: str
    series: dict[str, SerieDados]


def _info(historico: Historico, serie: str) -> SerieInfo:
    s = historico.series[serie]
    return SerieInfo(
        id=s.id,
        nome=s.nome,
        unidade=s.unidade,
        modulo=s.modulo,
        fonte=s.fonte,
        agregacao=s.agregacao.value,
        retencao_dias=s.retencao_dias,
        logaritmica=s.logaritmica,
    )


@router.get("/series", response_model=list[SerieInfo], summary="Séries disponíveis")
def series(request: Request) -> list[SerieInfo]:
    historico: Historico = request.app.state.historico
    return [_info(historico, s) for s in sorted(historico.series)]


@router.get("", response_model=Consulta, summary="Pontos de uma ou mais séries")
def consultar(
    request: Request,
    series: str = Query(description="Ids separados por vírgula, por exemplo kp,raiosx"),
    horas: float = Query(24, gt=0, le=HORAS_MAXIMAS, description="Período até agora"),
    pontos: int = Query(600, ge=10, le=2000, description="Máximo de pontos por série"),
) -> Consulta:
    historico: Historico = request.app.state.historico
    pedidas = [s.strip() for s in series.split(",") if s.strip()]
    desconhecidas = [s for s in pedidas if s not in historico.series]
    if not pedidas or desconhecidas:
        raise HTTPException(404, f"série desconhecida: {', '.join(desconhecidas) or '(nenhuma)'}")
    ate = datetime.now(UTC)
    desde = ate - timedelta(hours=horas)
    return Consulta(
        desde=desde,
        ate=ate,
        natureza=historico.natureza,
        series={
            s: SerieDados(
                **_info(historico, s).model_dump(),
                pontos=historico.consultar(s, desde, ate, pontos),
                ultimo_em=historico.ultimo(s),
            )
            for s in pedidas
        },
    )
