# SPDX-License-Identifier: GPL-3.0-or-later
"""Passagens dos satélites sobre a estação.

A busca anda em passos de 30 s (60 s para órbitas altas) procurando a subida
acima do horizonte. Cada cruzamento é refinado por bisseção até 1 s, e a
elevação máxima por busca de seção áurea. Passagens que não chegam à
elevação mínima escolhida pelo operador ficam de fora.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import Any

from hamstation.modules.satelites.orbitas import Observador, Satelite

PASSO_LEO = timedelta(seconds=30)
PASSO_ALTO = timedelta(seconds=60)
#: Satélites com período acima disto (minutos) usam o passo maior.
PERIODO_ALTO_MIN = 200.0
PRECISAO = timedelta(seconds=1)


@dataclass(frozen=True)
class Passagem:
    norad: int
    nome: str
    aos: datetime
    tca: datetime
    los: datetime
    elevacao_max: float
    azimute_aos: float
    azimute_tca: float
    azimute_los: float
    #: True quando a passagem já tinha começado no início da busca (o AOS é o real).
    em_andamento: bool

    @property
    def duracao_s(self) -> int:
        return round((self.los - self.aos).total_seconds())

    def como_dict(self) -> dict[str, Any]:
        d = asdict(self)
        for campo in ("aos", "tca", "los"):
            d[campo] = d[campo].isoformat()
        for campo in ("elevacao_max", "azimute_aos", "azimute_tca", "azimute_los"):
            d[campo] = round(d[campo], 1)
        d["duracao_s"] = self.duracao_s
        return d


def _elevacao(obs: Observador, sat: Satelite, t: datetime) -> float:
    v = obs.visada(sat, t)
    return -90.0 if v is None else v.elevacao


def _cruzamento(obs: Observador, sat: Satelite, a: datetime, b: datetime) -> datetime:
    """Instante entre a e b em que a elevação cruza o horizonte (bisseção)."""
    acima_a = _elevacao(obs, sat, a) >= 0
    while b - a > PRECISAO:
        meio = a + (b - a) / 2
        if (_elevacao(obs, sat, meio) >= 0) == acima_a:
            a = meio
        else:
            b = meio
    return b if not acima_a else a


def _maximo(obs: Observador, sat: Satelite, a: datetime, b: datetime) -> datetime:
    """Instante de elevação máxima entre a e b (seção áurea)."""
    r = (math.sqrt(5) - 1) / 2
    while b - a > PRECISAO:
        c = b - (b - a) * r
        d = a + (b - a) * r
        if _elevacao(obs, sat, c) > _elevacao(obs, sat, d):
            b = d
        else:
            a = c
    return a + (b - a) / 2


def calcular(
    obs: Observador,
    sat: Satelite,
    inicio: datetime,
    horas: float = 24.0,
    elevacao_minima: float = 0.0,
) -> list[Passagem]:
    """Passagens que terminam depois de ``inicio`` e começam antes do fim da janela."""
    passo = PASSO_ALTO if sat.periodo_min > PERIODO_ALTO_MIN else PASSO_LEO
    fim = inicio + timedelta(hours=horas)
    passagens: list[Passagem] = []
    t = inicio
    elev = _elevacao(obs, sat, t)
    aos: datetime | None = None
    em_andamento = elev >= 0
    if em_andamento:
        # Já no céu: procura para trás o início real (no máximo meia volta).
        # A elevação máxima pode ter ficado antes do início da busca.
        antes, melhor_t, melhor_e = inicio, inicio, elev
        recuo = inicio - timedelta(minutes=sat.periodo_min / 2)
        while antes > recuo:
            e_antes = _elevacao(obs, sat, antes - passo)
            if e_antes < 0:
                break
            antes -= passo
            if e_antes > melhor_e:
                melhor_t, melhor_e = antes, e_antes
        aos = (
            _cruzamento(obs, sat, antes - passo, antes)
            if _elevacao(obs, sat, antes - passo) < 0
            else antes
        )
    else:
        melhor_t, melhor_e = None, -90.0
    # Depois do fim da janela, só continua para fechar uma passagem aberta.
    limite = fim + timedelta(hours=12)
    while t < limite and (t < fim or aos is not None):
        proximo = t + passo
        e = _elevacao(obs, sat, proximo)
        if aos is None and e >= 0:
            aos = _cruzamento(obs, sat, t, proximo)
            melhor_t, melhor_e = proximo, e
        elif aos is not None and e >= 0:
            if e > melhor_e:
                melhor_t, melhor_e = proximo, e
        elif aos is not None and e < 0:
            los = _cruzamento(obs, sat, t, proximo)
            assert melhor_t is not None  # noqa: S101 - definido junto com aos
            tca = _maximo(obs, sat, max(aos, melhor_t - passo), min(los, melhor_t + passo))
            v_tca = obs.visada(sat, tca)
            v_aos = obs.visada(sat, aos)
            v_los = obs.visada(sat, los)
            if v_tca and v_aos and v_los and v_tca.elevacao >= elevacao_minima:
                passagens.append(
                    Passagem(
                        norad=sat.norad,
                        nome=sat.nome,
                        aos=aos,
                        tca=tca,
                        los=los,
                        elevacao_max=v_tca.elevacao,
                        azimute_aos=v_aos.azimute,
                        azimute_tca=v_tca.azimute,
                        azimute_los=v_los.azimute,
                        em_andamento=em_andamento,
                    )
                )
            aos = None
            em_andamento = False
            melhor_t, melhor_e = None, -90.0
        t = proximo
    return passagens


def trajeto(
    obs: Observador, sat: Satelite, aos: datetime, los: datetime, pontos: int = 60
) -> list[dict[str, float | str]]:
    """Azimute e elevação ao longo de uma passagem (para o gráfico polar)."""
    total = max((los - aos).total_seconds(), 1.0)
    saida: list[dict[str, float | str]] = []
    for i in range(pontos + 1):
        t = aos + timedelta(seconds=total * i / pontos)
        v = obs.visada(sat, t)
        if v is None:
            continue
        saida.append(
            {
                "hora": t.isoformat(),
                "azimute": round(v.azimute, 1),
                "elevacao": round(max(v.elevacao, 0.0), 1),
            }
        )
    return saida
