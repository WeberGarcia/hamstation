# SPDX-License-Identifier: GPL-3.0-or-later
"""Supervisor de módulos: isola falhas e reinicia com espera progressiva."""

from __future__ import annotations

import asyncio
import contextlib
import time
from enum import StrEnum

import structlog

from hamstation.core.alertas import Nivel
from hamstation.core.eventos import Mensagem
from hamstation.modules.base import Contexto, StationModule

log = structlog.get_logger("hamstation.supervisor")


class EstadoModulo(StrEnum):
    INICIANDO = "iniciando"
    OK = "ok"
    FALHA = "falha"
    ENCERRADO = "encerrado"


#: Um módulo que roda por pelo menos este tempo antes de falhar conta como uma falha nova.
TEMPO_ESTAVEL_S = 60.0


class Supervisor:
    def __init__(
        self,
        modulos: list[StationModule],
        contexto: Contexto,
        espera_inicial: float = 1.0,
        espera_maxima: float = 60.0,
    ) -> None:
        nomes = [m.nome for m in modulos]
        if len(nomes) != len(set(nomes)):
            raise ValueError(f"nomes de módulo repetidos: {nomes}")
        self.modulos = modulos
        self.contexto = contexto
        self.espera_inicial = espera_inicial
        self.espera_maxima = espera_maxima
        self.estados: dict[str, EstadoModulo] = {m.nome: EstadoModulo.INICIANDO for m in modulos}
        self.ultimos_erros: dict[str, str] = {}
        self.reinicios: dict[str, int] = {m.nome: 0 for m in modulos}
        self._tarefas: list[asyncio.Task[None]] = []

    def _mudar_estado(self, nome: str, estado: EstadoModulo) -> None:
        if self.estados.get(nome) == estado:
            return
        self.estados[nome] = estado
        self.contexto.barramento.publicar(
            Mensagem(
                topico="sistema.modulos",
                fonte="supervisor",
                dados={"modulos": dict(self.estados), "erros": dict(self.ultimos_erros)},
            )
        )

    async def _vigiar(self, modulo: StationModule) -> None:
        espera = self.espera_inicial
        while True:
            self._mudar_estado(modulo.nome, EstadoModulo.OK)
            inicio = time.monotonic()
            try:
                await modulo.executar(self.contexto)
            except asyncio.CancelledError:
                raise
            except Exception as erro:
                self.ultimos_erros[modulo.nome] = f"{type(erro).__name__}: {erro}"
                self.reinicios[modulo.nome] += 1
                log.exception("modulo_falhou", modulo=modulo.nome, nova_tentativa_em=espera)
                self._mudar_estado(modulo.nome, EstadoModulo.FALHA)
                self._alertar_falha(modulo, time.monotonic() - inicio)
                await asyncio.sleep(espera)
                espera = min(espera * 2, self.espera_maxima)
            else:
                self._mudar_estado(modulo.nome, EstadoModulo.ENCERRADO)
                return

    def _alertar_falha(self, modulo: StationModule, rodou_s: float) -> None:
        # Um alerta por sequência de falhas: as novas tentativas não repetem o aviso.
        chave = f"modulo.{modulo.nome}"
        if rodou_s >= TEMPO_ESTAVEL_S:
            self.contexto.alertas.condicao(
                chave, False, categoria="sistema", nivel=Nivel.ATENCAO, titulo="", mensagem=""
            )
        self.contexto.alertas.condicao(
            chave,
            True,
            categoria="sistema",
            nivel=Nivel.ATENCAO,
            titulo=f"Módulo {modulo.nome} com falha",
            mensagem=f"{self.ultimos_erros[modulo.nome]}. O sistema tenta de novo sozinho.",
        )

    def iniciar(self) -> None:
        for modulo in self.modulos:
            self._tarefas.append(
                asyncio.create_task(self._vigiar(modulo), name=f"modulo:{modulo.nome}")
            )

    async def parar(self) -> None:
        for tarefa in self._tarefas:
            tarefa.cancel()
        for tarefa in self._tarefas:
            with contextlib.suppress(asyncio.CancelledError):
                await tarefa
        self._tarefas.clear()
