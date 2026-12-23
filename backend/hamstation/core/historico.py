# SPDX-License-Identifier: GPL-3.0-or-later
"""Histórico de medições (séries temporais) guardado no SQLite.

Cada módulo registra as séries que mede (nome, unidade, como agrupar pontos
e por quanto tempo guardar) e grava os pontos com o horário da medição da
própria fonte. Um mesmo horário de uma série só é gravado uma vez, então
reler um arquivo que se sobrepõe ao anterior não duplica nada.

Cuidados com o microSD do Raspberry Pi: os pontos chegam em lotes (uma
transação por consulta à fonte) e a limpeza do que passou da retenção roda
uma vez por dia.

Em modo DEMONSTRAÇÃO os pontos são gravados como ``simulado`` e, fora dele,
só os pontos ``medido`` aparecem nas consultas.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import sessionmaker

from hamstation.core.db import agora_utc
from hamstation.core.modelos import Medicao


class Agregacao(StrEnum):
    """Como juntar vários pontos num só quando o período pedido é longo."""

    MAXIMO = "max"  # picos importam (raios X, Kp)
    MINIMO = "min"  # vales importam (Bz para o sul)
    MEDIA = "media"


@dataclass(frozen=True)
class Serie:
    id: str
    nome: str
    unidade: str
    modulo: str
    fonte: str
    agregacao: Agregacao = Agregacao.MEDIA
    retencao_dias: int = 30
    #: Escala logarítmica no gráfico (raios X).
    logaritmica: bool = False


Ponto = tuple[datetime, float]

#: Limite de pontos devolvidos por série, suficiente para a largura da tela.
MAXIMO_PONTOS = 2000


class Historico:
    def __init__(
        self,
        sessoes: sessionmaker,
        demo: bool = False,
        relogio: Callable[[], datetime] = agora_utc,
    ) -> None:
        self._sessoes = sessoes
        self._demo = demo
        self._relogio = relogio
        self.series: dict[str, Serie] = {}

    @property
    def natureza(self) -> str:
        return "simulado" if self._demo else "medido"

    def registrar(self, serie: Serie) -> None:
        self.series[serie.id] = serie

    def gravar(self, serie: str, pontos: Iterable[Ponto]) -> int:
        """Grava os pontos novos de uma série. Devolve quantos eram inéditos."""
        if serie not in self.series:
            raise KeyError(f"série não registrada: {serie}")
        linhas = [
            {
                "serie": serie,
                "medido_em": quando.astimezone(UTC),
                "valor": float(valor),
                "natureza": self.natureza,
            }
            for quando, valor in pontos
        ]
        if not linhas:
            return 0
        with self._sessoes() as sessao:
            total = 0
            # Lotes de 500 para não estourar o limite de variáveis do SQLite.
            for inicio in range(0, len(linhas), 500):
                comando = (
                    insert(Medicao)
                    .values(linhas[inicio : inicio + 500])
                    .on_conflict_do_nothing(index_elements=["serie", "medido_em"])
                )
                total += sessao.execute(comando).rowcount or 0
            sessao.commit()
        return total

    def ultimo(self, serie: str) -> datetime | None:
        with self._sessoes() as sessao:
            return sessao.scalar(
                select(func.max(Medicao.medido_em)).where(
                    Medicao.serie == serie, *self._filtro_natureza()
                )
            )

    def _filtro_natureza(self) -> list[Any]:
        return [] if self._demo else [Medicao.natureza == "medido"]

    def consultar(
        self,
        serie: str,
        desde: datetime,
        ate: datetime | None = None,
        maximo_pontos: int = 600,
    ) -> list[tuple[int, float]]:
        """Pontos da série no período, como (segundos desde 1970, valor).

        Quando há mais pontos que ``maximo_pontos``, o período é dividido em
        faixas iguais e cada faixa vira um ponto pela agregação da série.
        """
        info = self.series[serie]
        ate = ate or self._relogio()
        maximo_pontos = max(1, min(maximo_pontos, MAXIMO_PONTOS))
        filtros = [
            Medicao.serie == serie,
            Medicao.medido_em >= desde,
            Medicao.medido_em <= ate,
            *self._filtro_natureza(),
        ]
        with self._sessoes() as sessao:
            linhas = sessao.execute(
                select(Medicao.medido_em, Medicao.valor).where(*filtros).order_by(Medicao.medido_em)
            ).all()
        pontos = [(int(m.timestamp()), v) for m, v in linhas]
        if len(pontos) <= maximo_pontos:
            return pontos
        return _agrupar(pontos, desde, ate, maximo_pontos, info.agregacao)

    def limpar(self) -> int:
        """Apaga o que passou da retenção de cada série."""
        agora = self._relogio()
        apagados = 0
        with self._sessoes() as sessao:
            for s in self.series.values():
                limite = agora - timedelta(days=s.retencao_dias)
                resultado = sessao.execute(
                    delete(Medicao).where(Medicao.serie == s.id, Medicao.medido_em < limite)
                )
                apagados += resultado.rowcount or 0
            sessao.commit()
        return apagados


def _agrupar(
    pontos: list[tuple[int, float]],
    desde: datetime,
    ate: datetime,
    maximo: int,
    agregacao: Agregacao,
) -> list[tuple[int, float]]:
    inicio = int(desde.timestamp())
    largura = max(1, -(-(int(ate.timestamp()) - inicio) // maximo))
    faixas: dict[int, list[tuple[int, float]]] = {}
    for t, v in pontos:
        faixas.setdefault((t - inicio) // largura, []).append((t, v))
    saida = []
    for _, grupo in sorted(faixas.items()):
        if agregacao is Agregacao.MAXIMO:
            saida.append(max(grupo, key=lambda p: p[1]))
        elif agregacao is Agregacao.MINIMO:
            saida.append(min(grupo, key=lambda p: p[1]))
        else:
            media = sum(v for _, v in grupo) / len(grupo)
            saida.append((grupo[len(grupo) // 2][0], round(media, 3)))
    return saida
