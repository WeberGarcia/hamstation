# SPDX-License-Identifier: GPL-3.0-or-later
"""Spots de DX guardados no SQLite.

Os spots chegam um a um, mas são gravados em lotes (no máximo a cada poucos
segundos) para poupar o microSD do Raspberry Pi. Em modo DEMONSTRAÇÃO ficam
marcados como ``simulado`` e, fora dele, só os ``medido`` aparecem.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime, timedelta

from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import sessionmaker

from hamstation.core.db import agora_utc
from hamstation.core.modelos import SpotDx
from hamstation.modules.dx.spots import Spot

RETENCAO_DIAS = 30
LIMITE_CONSULTA = 500


class ArquivoSpots:
    def __init__(
        self,
        sessoes: sessionmaker,
        demo: bool = False,
        relogio: Callable[[], datetime] = agora_utc,
    ) -> None:
        self._sessoes = sessoes
        self._relogio = relogio
        self.natureza = "simulado" if demo else "medido"

    def gravar(self, spots: Iterable[tuple[Spot, str]]) -> int:
        """Grava (spot, origem); o mesmo spot repetido é ignorado."""
        agora = self._relogio()
        linhas = [
            {
                "hora": s.hora,
                "recebido_em": agora,
                "khz": s.khz,
                "indicativo": s.indicativo,
                "spotter": s.spotter,
                "comentario": s.comentario,
                "faixa": s.faixa,
                "modo": s.modo,
                "modo_estimado": s.modo_estimado,
                "locator_spotter": s.locator_spotter,
                "pais": s.pais,
                "continente": s.continente,
                "zona_cq": s.zona_cq,
                "zona_itu": s.zona_itu,
                "continente_spotter": s.continente_spotter,
                "skimmer": s.skimmer,
                "snr_db": s.snr_db,
                "wpm": s.wpm,
                "lat": s.lat,
                "lon": s.lon,
                "origem": origem,
                "natureza": self.natureza,
            }
            for s, origem in spots
        ]
        if not linhas:
            return 0
        with self._sessoes() as sessao:
            total = 0
            for inicio in range(0, len(linhas), 200):
                comando = (
                    insert(SpotDx)
                    .values(linhas[inicio : inicio + 200])
                    .on_conflict_do_nothing(index_elements=["hora", "indicativo", "spotter"])
                )
                total += sessao.execute(comando).rowcount or 0
            sessao.commit()
        return total

    def recentes(
        self, limite: int = 100, horas: float = 24, faixa: str | None = None
    ) -> list[SpotDx]:
        """Spots mais novos primeiro."""
        desde = self._relogio() - timedelta(hours=horas)
        consulta = (
            select(SpotDx)
            .where(SpotDx.natureza == self.natureza, SpotDx.recebido_em >= desde)
            .order_by(SpotDx.recebido_em.desc(), SpotDx.id.desc())
            .limit(min(limite, LIMITE_CONSULTA))
        )
        if faixa:
            consulta = consulta.where(SpotDx.faixa == faixa)
        with self._sessoes() as sessao:
            return list(sessao.scalars(consulta))

    def do_indicativo(self, indicativo: str, horas: float = 24, limite: int = 200) -> list[SpotDx]:
        """Spots do indicativo (com ou sem /P, DL/...), mais novos primeiro: quem ouviu."""
        call = indicativo.upper()
        desde = self._relogio() - timedelta(hours=horas)
        consulta = (
            select(SpotDx)
            .where(
                SpotDx.natureza == self.natureza,
                SpotDx.recebido_em >= desde,
                or_(
                    SpotDx.indicativo == call,
                    SpotDx.indicativo.like(f"{call}/%"),
                    SpotDx.indicativo.like(f"%/{call}"),
                ),
            )
            .order_by(SpotDx.recebido_em.desc(), SpotDx.id.desc())
            .limit(min(limite, LIMITE_CONSULTA))
        )
        with self._sessoes() as sessao:
            return list(sessao.scalars(consulta))

    def atividade(
        self, horas: float = 6, passo_min: int = 15
    ) -> tuple[datetime, dict[str, list[int]]]:
        """Spots por banda em fatias de `passo_min` minutos, da mais antiga à mais nova.

        Devolve o início da primeira fatia e a contagem de cada banda.
        """
        agora = self._relogio()
        passo = passo_min * 60
        fatias = max(1, int(horas * 60 / passo_min))
        fim = int(agora.timestamp()) // passo * passo + passo
        inicio = fim - fatias * passo
        consulta = select(SpotDx.faixa, SpotDx.recebido_em).where(
            SpotDx.natureza == self.natureza,
            SpotDx.faixa.is_not(None),
            SpotDx.recebido_em >= datetime.fromtimestamp(inicio, agora.tzinfo),
        )
        resultado: dict[str, list[int]] = {}
        with self._sessoes() as sessao:
            for faixa, quando in sessao.execute(consulta):
                indice = (int(quando.timestamp()) - inicio) // passo
                if 0 <= indice < fatias:
                    resultado.setdefault(faixa, [0] * fatias)[indice] += 1
        return datetime.fromtimestamp(inicio, agora.tzinfo), resultado

    def limpar(self) -> int:
        limite = self._relogio() - timedelta(days=RETENCAO_DIAS)
        with self._sessoes() as sessao:
            apagados = sessao.execute(delete(SpotDx).where(SpotDx.recebido_em < limite)).rowcount
            sessao.commit()
        return apagados or 0
