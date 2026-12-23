# SPDX-License-Identifier: GPL-3.0-or-later
"""Barramento de eventos.

Os módulos não se chamam diretamente: publicam mensagens em tópicos
(por exemplo ``system.status`` ou ``dx.spot``) e quem tem interesse assina.
Assim um módulo com falha nunca derruba outro, e o WebSocket e o motor de
alertas recebem tudo pelo mesmo caminho.

Toda mensagem carrega a fonte, o horário em UTC e a natureza do dado
(medido, previsto ou simulado), como exige a seção 3.5 do Prompt Mestre.
"""

from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class Natureza(StrEnum):
    MEDIDO = "medido"
    PREVISTO = "previsto"
    SIMULADO = "simulado"


class Mensagem(BaseModel):
    topico: str
    fonte: str
    natureza: Natureza = Natureza.MEDIDO
    obtido_em: datetime = Field(default_factory=lambda: datetime.now(UTC))
    dados: dict[str, Any] = Field(default_factory=dict)


def topico_combina(padrao: str, topico: str) -> bool:
    """``*`` combina com tudo; ``dx.*`` combina com ``dx.spot``; o resto é exato."""
    if padrao == "*":
        return True
    if padrao.endswith(".*"):
        return topico.startswith(padrao[:-1])
    return padrao == topico


class Assinatura:
    def __init__(self, padroes: list[str], tamanho_fila: int) -> None:
        self.padroes = padroes
        self.fila: asyncio.Queue[Mensagem] = asyncio.Queue(maxsize=tamanho_fila)
        self.descartadas = 0

    def quer(self, topico: str) -> bool:
        return any(topico_combina(p, topico) for p in self.padroes)

    def entregar(self, mensagem: Mensagem) -> None:
        # Cliente lento não trava ninguém: descarta a mensagem mais antiga.
        if self.fila.full():
            with contextlib.suppress(asyncio.QueueEmpty):
                self.fila.get_nowait()
                self.descartadas += 1
        self.fila.put_nowait(mensagem)


class Barramento:
    def __init__(self, demo: bool = False, tamanho_fila: int = 200) -> None:
        self.demo = demo
        self.tamanho_fila = tamanho_fila
        self._assinaturas: set[Assinatura] = set()
        self._ultimas: dict[str, Mensagem] = {}

    def publicar(self, mensagem: Mensagem) -> None:
        if self.demo:
            # Em modo DEMONSTRAÇÃO nenhum dado pode parecer real.
            mensagem = mensagem.model_copy(update={"natureza": Natureza.SIMULADO})
        self._ultimas[mensagem.topico] = mensagem
        for assinatura in list(self._assinaturas):
            if assinatura.quer(mensagem.topico):
                assinatura.entregar(mensagem)

    def assinar(self, padroes: list[str]) -> Assinatura:
        assinatura = Assinatura(padroes, self.tamanho_fila)
        self._assinaturas.add(assinatura)
        return assinatura

    def cancelar(self, assinatura: Assinatura) -> None:
        self._assinaturas.discard(assinatura)

    def ultimas(self, padroes: list[str]) -> list[Mensagem]:
        """Última mensagem de cada tópico, para quem acabou de se conectar."""
        return [
            m
            for t, m in sorted(self._ultimas.items())
            if any(topico_combina(p, t) for p in padroes)
        ]
